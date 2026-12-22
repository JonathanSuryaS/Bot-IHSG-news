"""Testing the ways to split on data they never saw (Phase 2c, docs/plan.md).

    uv run quant-rebalance

A walk-forward backtest: at the close of the last trading day of each month,
choose the weights using ONLY the year of data before that moment, hold them
for a month (they drift as prices move), then choose again. Rp10 juta, from
the first month with a full year of history to the last price in the database.

Piece 1: the engine, with the equal split, next to IHSG as a yardstick.
Formulas explained: docs/formulas.md, section "Testing the splits".

Honesty rules:
- No look-ahead: weights on day t only see returns up to and including day t.
- A stock is used only once it has (almost) a full year of prices, so a new
  listing can't be bought before it existed.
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

from quant.risk import (BENCHMARK, INVEST, TRADING_DAYS, day, drawdown, load_bi_rate, num, pct,
                        risk_free_daily, rupiah, sharpe)

LOOKBACK = 241        # one year of trading days, the window each choice may look at
MIN_COVERAGE = 0.9    # a stock needs returns on at least 90% of those days to be used
CHART = "rebalance.png"

# A rule turns the lookback window (daily returns, one column per allowed stock)
# into weights that add up to 1.
Rule = Callable[[pd.DataFrame], pd.Series]


def equal(window: pd.DataFrame) -> pd.Series:
    """The same money in each allowed stock: 1 / N."""
    n = window.shape[1]
    return pd.Series(1 / n, index=window.columns)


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
    returns on at least MIN_COVERAGE of the LOOKBACK days ending that day."""
    window = est.iloc[i - LOOKBACK + 1: i + 1]
    enough = window.notna().sum() >= MIN_COVERAGE * LOOKBACK
    priced = prices.iloc[i].notna()
    return list(prices.columns[enough & priced])


def run(prices: pd.DataFrame, rule: Rule = equal, name: str = "equal",
        invest: float = INVEST) -> Run:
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
        total = invest if held is None else held.sum()
        before = None if held is None else pd.Series(held / total, index=codes)
        if held is None:
            values.append((dates[i], total))
        held = (w.reindex(codes).fillna(0) * total).to_numpy()
        choices.append(Choice(dates[i], w, before))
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

def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args:
        print("usage: uv run quant-rebalance", file=sys.stderr)
        return 2
    prices, index = load_all()
    split = run(prices, equal, "equal")
    bench = hold_index(index, split.value.index[0])
    bench.value = bench.value.reindex(split.value.index).ffill()
    rates = load_bi_rate()
    rf = risk_free_daily(split.value.index, rates)
    print_results([bench, split], rf, rates.index[0])
    from quant import DATA_DIR
    path = DATA_DIR / CHART
    draw([bench, split], path)
    print(f"\nChart saved: {path}")
    return 0


def print_results(runs: list[Run], rf: pd.Series, rf_from: pd.Timestamp) -> None:
    first = runs[-1]
    v = first.value
    held = [len(c.weights) for c in first.choices]
    print(f"OUT OF SAMPLE  {day(v.index[0])} → {day(v.index[-1])} · {num((len(v) - 1) / TRADING_DAYS)} years"
          f" · rebalanced at each month's last close ({len(first.choices)} times)")
    print(f"  each choice sees only the year before it · a stock is used once it has a year of prices")
    print(f"  stocks held: {held[0]} at the start → {held[-1]} at the end")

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

    years = pd.concat({r.name: by_year(r) for r in runs}, axis=1)
    print(f"\n  BY YEAR  {'':<2}" + "".join(f"{r.name:>10}" for r in runs) + "   better")
    for y, row in years.iterrows():
        best = row.idxmax()
        print(f"  {y:<11}" + "".join(f"{pct(x, 1, True):>10}" for x in row) + f"   {best}")
    print("\n  ⚠ survivorship bias: only today's IDX80 + 8 former members are in the database.")
    print("    Stocks that crashed out earlier are missing, so these results look better than reality.")
    print("  ⚠ dividends: the splits include them (adjusted prices), IHSG doesn't. Also favours the splits.")


def draw(runs: list[Run], path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {BENCHMARK: "#6b7280", "equal": "#16a34a"}
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=130)
    for r in runs:
        ax.plot(r.value.index, r.value / 1e6, label=r.name, linewidth=1.6,
                color=colors.get(r.name))
    ax.axhline(INVEST / 1e6, color="#9ca3af", linewidth=0.8, linestyle="--")
    ax.set_ylabel("Rp juta")
    ax.set_title("Rp10 juta, rebalanced monthly, out of sample", loc="left", fontsize=11)
    ax.grid(alpha=0.2)
    ax.legend(frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "Past results, survivorship bias not removed. Not investment advice.",
             fontsize=7, color="#6b7280")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
