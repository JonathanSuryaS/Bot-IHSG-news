"""Testing the ways to split on data they never saw (Phase 2c, docs/plan.md).

    uv run quant-rebalance
    uv run quant-rebalance BBCA BBRI TLKM ASII ADRO   # only these stocks
    uv run quant-rebalance bank                       # a list saved with quant-list
    uv run quant-rebalance --without IMPC,RMKE,HRTA   # was it the method, or a few lucky stocks?

A walk-forward backtest: at the close of the last trading day of each month,
choose the weights using ONLY the year of data before that moment, hold them
for a month (they drift as prices move), then choose again. Rp10 juta, from
the first month with a full year of history to the last price in the database.

Piece 1: the engine, with the equal split, next to IHSG as a yardstick.
Piece 2: inverse volatility, risk parity and minimum-variance in the same race,
with trading fees and the sales tax taken out at every rebalance.
Piece 3: two tries at fixing minimum-variance, which once put 87% in one stock:
a maximum of 20% per stock, and Ledoit-Wolf shrinkage of the covariance.
Formulas explained: docs/formulas.md, section "Testing the splits".

Honesty rules:
- No look-ahead: weights on day t only see returns up to and including day t.
- A stock is used only once it has (almost) a full year of prices, so a new
  listing can't be bought before it existed.
- A stock whose price is stuck (e.g. at the Rp50 floor) is left out: its swing
  is near zero, so "calmer gets more" would pour money into a stock nobody trades.
- Survivorship bias is NOT removed: the database only has today's IDX80 plus
  8 former members. Stocks that crashed out before 2026 are missing, so every
  result looks better than reality would have been.
- IHSG is only an index number: it can't be bought, and it leaves out dividends,
  while the stocks' adjusted prices include them. That also favours the splits.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from quant.portfolio import covariance, inverse_vol, ledoit_wolf, min_variance, risk_parity
from quant.risk import (BENCHMARK, INVEST, TRADING_DAYS, day, drawdown, load_bi_rate, num, pct,
                        risk_free_daily, rupiah, sharpe)

LOOKBACK = 241        # one year of trading days, the window each choice may look at
MIN_COVERAGE = 0.9    # a stock needs returns on at least 90% of those days to be used
MIN_MOVING = 0.5      # and a price that changed on at least half of them (not stuck)
MAX_SHARE = 0.20      # the capped split's maximum per stock. Chosen before seeing any result
                      # (at least 5 stocks); trying many values and keeping the best is cheating
CHART = "rebalance.png"

# What trading costs, as a share of the amount traded. All-in retail online rates
# (Stockbit, and Ajaib below Rp150 juta a day; checked 22 Dec 2026): broker fee,
# exchange levy 0,043% and VAT. Selling adds the 0,1% final income tax.
BUY_FEE = 0.0015
SELL_FEE = 0.0025

# A rule turns the lookback window (daily returns, one column per allowed stock)
# into weights that add up to 1.
Rule = Callable[[pd.DataFrame], pd.Series]


def equal(window: pd.DataFrame) -> pd.Series:
    """The same money in each allowed stock: 1 / N."""
    n = window.shape[1]
    return pd.Series(1 / n, index=window.columns)


def by_covariance(method: Callable) -> Rule:
    """Turn a method from quant.portfolio (covariance -> weights) into a Rule.
    A missing day (about 1% of them) counts as "didn't move": dropping every day on
    which ANY of 60+ stocks has a gap would throw away most of the year."""
    def rule(window: pd.DataFrame) -> pd.Series:
        return pd.Series(method(covariance(window.fillna(0))), index=window.columns)
    return rule


def capped(window: pd.DataFrame) -> pd.Series:
    """Minimum-variance with at most MAX_SHARE in one stock."""
    return by_covariance(lambda cov: min_variance(cov, cap=MAX_SHARE))(window)


def shrunk(window: pd.DataFrame) -> pd.Series:
    """Minimum-variance on the Ledoit-Wolf covariance instead of the measured one."""
    return pd.Series(min_variance(ledoit_wolf(window.fillna(0))[0]), index=window.columns)


METHODS: dict[str, Rule] = {
    "equal": equal,
    "inverse volatility": by_covariance(inverse_vol),
    "risk parity": by_covariance(risk_parity),
    "minimum-variance": by_covariance(min_variance),
    "min-var, max 20%": capped,
    "min-var, shrunk": shrunk,
}


# ---------- data ----------

def load_all(engine=None) -> tuple[pd.DataFrame, pd.Series]:
    """(prices of every stock, IHSG), both on the market calendar (IHSG's days).
    A stock has NaN on days it has no clean price."""
    from sqlalchemy import text

    from quant import db

    engine = engine or db.engine()
    raw = pd.read_sql(text("SELECT code, date, COALESCE(adj_close, close) AS price FROM prices_clean"),
                      engine, parse_dates=["date"])
    calendar = pd.DatetimeIndex(pd.read_sql(
        text("SELECT date FROM prices WHERE code = :b ORDER BY date"), engine,
        params={"b": BENCHMARK}, parse_dates=["date"])["date"])
    table = raw.pivot(index="date", columns="code", values="price").reindex(calendar).astype(float)
    return table.drop(columns=BENCHMARK), table[BENCHMARK]


def month_ends(dates: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last trading day of each month."""
    s = pd.Series(dates, index=dates)
    return pd.DatetimeIndex(s.groupby([dates.year, dates.month]).max().to_numpy())


# ---------- the engine ----------

@dataclass
class Choice:
    date: pd.Timestamp
    weights: pd.Series             # target weights chosen at this close (allowed stocks only)
    before: pd.Series | None       # what you held just before trading, after a month of drift
    fee: float = 0.0               # Rp paid to trade
    fee_share: float = 0.0         # the same, as a share of the money before trading

    @property
    def turnover(self) -> float | None:
        """Share of the money moved from one stock to another: half of all the
        weight changes (every sale pays for a purchase). None for the first buy."""
        if self.before is None:
            return None
        return float((self.weights.reindex(self.before.index).fillna(0) - self.before).abs().sum() / 2)


@dataclass
class Run:
    name: str
    value: pd.Series               # Rp, every trading day, starting at INVEST
    choices: list[Choice]

    @property
    def returns(self) -> pd.Series:
        return self.value.pct_change().dropna()


def allowed(est: pd.DataFrame, prices: pd.DataFrame, i: int) -> list[str]:
    """Stocks that may be bought at the close of day i: a price that day, and
    returns on at least MIN_COVERAGE of the LOOKBACK days ending that day, and a
    price that moved on at least MIN_MOVING of them."""
    window = est.iloc[i - LOOKBACK + 1: i + 1]
    enough = window.notna().sum() >= MIN_COVERAGE * LOOKBACK
    moving = (window.fillna(0) != 0).sum() >= MIN_MOVING * LOOKBACK
    priced = prices.iloc[i].notna()
    return list(prices.columns[enough & moving & priced])


def trade(held: np.ndarray, cash: float, w: np.ndarray, buy_fee: float,
          sell_fee: float) -> tuple[np.ndarray, float]:
    """Move to weights `w` -> (Rp in each stock afterwards, Rp paid in fees).
    The fees come out of the same money, so what's left to split depends on the
    fees and the fees on the split: repeat until it settles (a few rounds)."""
    total = held.sum() + cash
    fee = 0.0
    for _ in range(50):
        change = w * (total - fee) - held
        new = buy_fee * change.clip(min=0).sum() + sell_fee * (-change).clip(min=0).sum()
        if abs(new - fee) < 1e-6:
            break
        fee = new
    return w * (total - fee), fee


def run(prices: pd.DataFrame, rule: Rule = equal, name: str = "equal",
        invest: float = INVEST, buy_fee: float = 0.0, sell_fee: float = 0.0) -> Run:
    """Walk forward through `prices` (one column per stock, NaN = no price).

    est  = one-day returns (NaN across gaps): what the rules may look at.
    hold = returns of the price carried forward: what you really earn. A stock
           that was suspended and comes back 20% lower costs you that 20%."""
    est = prices.pct_change(fill_method=None)
    hold = prices.ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    dates = prices.index
    rebalance = set(month_ends(dates)) - {dates[-1]}   # nothing is held after the last day
    codes = prices.columns

    held = None                    # Rp in each stock
    values, choices = [], []
    for i in range(LOOKBACK, len(dates)):
        if held is not None:
            held = held * (1 + hold[i])            # the day's move: weights drift
            values.append((dates[i], held.sum()))
        if dates[i] not in rebalance:
            continue
        ok = allowed(est, prices, i)
        if len(ok) < 2:
            continue
        w = rule(est.iloc[i - LOOKBACK + 1: i + 1][ok])
        target = w.reindex(codes).fillna(0).to_numpy()
        if held is None:
            before, total = None, invest
            values.append((dates[i], invest))      # the first purchase's fee shows from the next day
            held, fee = trade(np.zeros(len(codes)), invest, target, buy_fee, sell_fee)
        else:
            total = held.sum()
            before = pd.Series(held / total, index=codes)
            held, fee = trade(held, 0.0, target, buy_fee, sell_fee)
            values[-1] = (dates[i], held.sum())
        choices.append(Choice(dates[i], w, before, fee, fee / total))
    if not choices:
        raise ValueError("not enough history: need a year of prices for at least 2 stocks")
    value = pd.Series(dict(values), name=name)
    return Run(name, value, choices)


def hold_index(index: pd.Series, start: pd.Timestamp, invest: float = INVEST) -> Run:
    """The yardstick: what if the money had moved exactly like the index number?
    Price only: the index leaves out dividends."""
    p = index.loc[start:].ffill()
    return Run(BENCHMARK, p / p.iloc[0] * invest, [])


# ---------- the numbers ----------

@dataclass
class Summary:
    end_value: float
    per_year: float                # compounded growth per year
    vol: float                     # swing per year
    sharpe: float | None           # vs the BI rate, on the days it covers
    worst: float                   # deepest fall from a peak
    worst_peak: pd.Timestamp
    worst_bottom: pd.Timestamp


@dataclass
class Trading:
    turnover: float                # share of the money moved in an average month
    fees: float                    # Rp paid over the whole period
    drag: float                    # growth per year lost to fees
    stocks: float                  # stocks held in an average month (weight above 0,5%)
    biggest: float                 # the largest share ever put into ONE stock ...
    biggest_code: str              # ... and which one


def trading(r: Run) -> Trading:
    """What the rebalancing cost. Fees shrink every holding by the same share, so
    the value without fees is simply the value / product of (1 - fee share)."""
    kept = np.prod([1 - c.fee_share for c in r.choices])
    years = (len(r.value) - 1) / TRADING_DAYS
    growth = r.value.iloc[-1] / r.value.iloc[0]
    top = max(r.choices, key=lambda c: c.weights.max()).weights
    return Trading(
        biggest=float(top.max()), biggest_code=str(top.idxmax()),
        turnover=float(np.mean([c.turnover for c in r.choices if c.before is not None] or [0.0])),
        fees=sum(c.fee for c in r.choices),
        drag=float((growth / kept) ** (1 / years) - growth ** (1 / years)),
        stocks=float(np.mean([(c.weights > 0.005).sum() for c in r.choices])))


def per_year(value: pd.Series) -> float:
    """Compounded growth per year: (end / start) ^ (1 / years) - 1,
    years = trading days / 241."""
    years = (len(value) - 1) / TRADING_DAYS
    return (value.iloc[-1] / value.iloc[0]) ** (1 / years) - 1


def summarize(r: Run, rf_daily: pd.Series | None) -> Summary:
    ret = r.returns
    dd = drawdown(r.value)
    s = None
    if rf_daily is not None and rf_daily.reindex(ret.index).notna().sum() > TRADING_DAYS:
        s = sharpe(ret, rf_daily)
    return Summary(r.value.iloc[-1], per_year(r.value), float(ret.std(ddof=1) * math.sqrt(TRADING_DAYS)),
                   s, dd.depth, dd.peak, dd.bottom)


def by_year(r: Run) -> pd.Series:
    """Growth in each calendar year (the first and last may be partial). A year
    holding only the starting day (e.g. a start on 29 Dec) is left out."""
    v = r.value
    ends = v.groupby(v.index.year).last()
    starts = ends.shift(1).fillna(v.iloc[0])
    out = ends / starts - 1
    if (v.index.year == v.index[0].year).sum() == 1:
        out = out.iloc[1:]
    return out


# ---------- command ----------

USAGE = ("usage: uv run quant-rebalance [CODES... or LIST] [--without IMPC,RMKE]\n"
         "  no codes = every stock in the database; one word = a list saved with quant-list")


def parse(args: list[str]) -> tuple[list[str], list[str]]:
    """-> (the words before the options: codes or one list name, codes to leave out)"""
    from quant.lists import clean_codes

    words, leave_out, i = [], [], 0
    while i < len(args):
        if args[i] == "--without":
            leave_out = clean_codes(args[i + 1: i + 2])
            if not leave_out or args[i + 1].startswith("-"):
                raise ValueError("--without needs stock codes, e.g. IMPC,RMKE")
            i += 2
        elif args[i].startswith("-"):
            raise ValueError(f"unknown option {args[i]}")
        else:
            words.append(args[i])
            i += 1
    return words, leave_out


def main(argv: list[str] | None = None) -> int:
    from quant import DATA_DIR, lists

    args = sys.argv[1:] if argv is None else argv
    try:
        words, leave_out = parse(args)
    except ValueError as e:
        print(f"{e}\n{USAGE}", file=sys.stderr)
        return 2
    try:
        chosen = lists.resolve(words) if words else []
    except Exception as e:
        if (why := lists.explain(e)) is None:
            raise
        print(why, file=sys.stderr)
        return 1
    prices, index = load_all()
    unknown = [c for c in chosen + leave_out if c not in prices.columns]
    if unknown:
        print(f"not in the database: {', '.join(unknown)}", file=sys.stderr)
        return 1
    if chosen:
        prices = prices[chosen]
    prices = prices.drop(columns=leave_out, errors="ignore")
    if prices.shape[1] < 2:
        print("need at least 2 stocks to split the money", file=sys.stderr)
        return 1
    if chosen:
        print(f"ONLY: {', '.join(prices.columns)}")
    if leave_out:
        print(f"LEFT OUT: {', '.join(leave_out)}")
    try:
        splits = [run(prices, rule, name, buy_fee=BUY_FEE, sell_fee=SELL_FEE)
                  for name, rule in METHODS.items()]
    except ValueError as e:        # e.g. two stocks that listed a few months ago
        print(e, file=sys.stderr)
        return 1
    days = splits[0].value.index
    bench = hold_index(index, days[0])
    bench.value = bench.value.reindex(days).ffill()
    rates = load_bi_rate()
    print_results([bench, *splits], risk_free_daily(days, rates), rates.index[0], bool(chosen))
    path = DATA_DIR / ("rebalance-chosen.png" if chosen else
                       "rebalance-without.png" if leave_out else CHART)
    draw([bench, *splits], path)
    print(f"\nChart saved: {path}")
    return 0


def print_results(runs: list[Run], rf: pd.Series, rf_from: pd.Timestamp,
                  chosen: bool = False) -> None:
    first = runs[-1]
    v = first.value
    held = [len(c.weights) for c in first.choices]
    print(f"OUT OF SAMPLE  {day(v.index[0])} → {day(v.index[-1])} · {num((len(v) - 1) / TRADING_DAYS)} years"
          f" · rebalanced at each month's last close ({len(first.choices)} times)")
    print(f"  each choice sees only the year before it · a stock is used once it has a year of prices")
    print(f"  stocks to choose from: {held[0]} at the start → {held[-1]} at the end")
    print(f"  fees taken out: buy {pct(BUY_FEE, 2)}, sell {pct(SELL_FEE, 2)} (includes the 0,1% sales tax)")

    rows = [(r, summarize(r, rf)) for r in runs]
    print(f"\n  {'':<19}{'Rp10 juta →':>15}{'per year':>10}{'swings':>9}{'Sharpe':>8}   worst fall")
    for r, s in rows:
        sh = num(s.sharpe, 2) if s.sharpe is not None else "–"
        label = f"{r.name} (price only)" if r.name == BENCHMARK else r.name
        print(f"  {label:<19}{rupiah(s.end_value):>15}{pct(s.per_year, 1, True):>10}{pct(s.vol):>9}{sh:>8}"
              f"   {pct(s.worst)} ({day(s.worst_peak)} → {day(s.worst_bottom)})")
    print(f"  · per year = compounded growth; Sharpe vs the BI rate, from {day(rf_from)}"
          " (BI rate history starts there)")
    print("  · IHSG is a yardstick, not something you can buy: 'what if Rp10 juta moved like the index?'")

    print(f"\n  WHAT THE TRADING COST{'':<2}{'moved/month':>12}{'fees paid':>15}{'growth lost':>13}{'stocks held':>13}   biggest position")
    for r in runs:
        if r.choices:
            c = trading(r)
            print(f"  {r.name:<21}{pct(c.turnover):>14}{rupiah(c.fees):>15}{pct(c.drag, 2) + '/yr':>13}"
                  f"{num(c.stocks, 0):>13}   {pct(c.biggest, 0)} in {c.biggest_code}")
    print("  · moved/month = share of the money moved to other stocks in an average month")
    print("  · biggest position = the most it ever put into one stock at a rebalance")
    print("  · max 20% = never more than 20% in one stock; shrunk = Ledoit-Wolf: extreme"
          " correlations pulled toward the average")
    if held[-1] <= 1 / MAX_SHARE:
        print(f"  · with {held[-1]} stocks, 'max 20%' has no room to choose: it's the equal split")

    years = pd.concat({r.name: by_year(r) for r in runs}, axis=1)
    short = {"inverse volatility": "inv. vol", "minimum-variance": "min-var", "risk parity": "risk par.",
             "min-var, max 20%": "mv max20", "min-var, shrunk": "mv shrunk"}
    print(f"\n  BY YEAR    " + "".join(f"{short.get(r.name, r.name):>10}" for r in runs) + "   best method")
    for y, row in years.iterrows():
        best = row.drop(BENCHMARK).idxmax()
        print(f"  {y:<11}" + "".join(f"{pct(x, 1, True):>10}" for x in row) + f"   {best}")
    if chosen:
        print("\n  ⚠ hindsight: you picked these stocks today, already knowing how they turned out.")
        print("    Nobody could have known that at the start, so don't read this as what you'd have earned.")
    else:
        print("\n  ⚠ survivorship bias: only today's IDX80 + 8 former members are in the database.")
        print("    Stocks that crashed out earlier are missing, so these results look better than reality.")
    print("  ⚠ dividends: the splits include them (adjusted prices), IHSG doesn't. Also favours the splits.")


def draw(runs: list[Run], path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {BENCHMARK: "#6b7280", "equal": "#16a34a", "inverse volatility": "#f59e0b",
              "risk parity": "#9333ea", "minimum-variance": "#dc2626",
              "min-var, max 20%": "#0891b2", "min-var, shrunk": "#f9a8d4"}
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=130)
    for r in runs:
        ax.plot(r.value.index, r.value / 1e6, label=r.name, linewidth=1.6,
                color=colors.get(r.name))
    ax.axhline(INVEST / 1e6, color="#9ca3af", linewidth=0.8, linestyle="--")
    first, last = runs[-1].value.index[[0, -1]]
    ax.set_xlim(first, last)       # end at the last price: no empty space up to a year that isn't there
    ax.set_ylabel("Rp juta")
    ax.set_title(f"Rp10 juta, rebalanced monthly, after fees · {day(first)} → {day(last)}",
                 loc="left", fontsize=11)
    ax.grid(alpha=0.2)
    ax.legend(frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "Past results, survivorship bias not removed. Not investment advice.",
             fontsize=7, color="#6b7280")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
