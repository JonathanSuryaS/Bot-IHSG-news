"""Risk of several stocks held together (Phase 2, docs/plan.md).

    uv run quant-portfolio                          # your watchlist, equal split, last 5 years
    uv run quant-portfolio BBCA BBRI TLKM ASII ADRO
    uv run quant-portfolio BBCA ADRO --weights 70,30 --years 10
    uv run quant-portfolio bank                     # a list saved with quant-list
    uv run quant-portfolio BBCA BBRI TLKM ASII ADRO --frontier   # + the curve, saved as data/frontier.png

So far (2a): portfolio volatility from the covariance matrix, how much
diversification saves, each stock's share of the risk (risk contribution),
and turning weights into real IDX lots of 100 shares.
2b, piece by piece: other ways to split the money, compared side by side
(1. inverse volatility, 2. risk parity, 3. minimum-variance), and
4. the efficient frontier with --frontier (and the trap of trusting past returns).
Formulas explained: docs/formulas.md, section "Portfolios".

Simplification: the weights are held constant every day (as if you topped up
to the split each day). Real holdings drift between rebalances; Phase 2c deals
with rebalancing.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from quant.risk import (INVEST, TRADING_DAYS, UnknownCode, daily_returns, day,
                        expected_shortfall, load_prices, num, pct, rupiah, var_historical)

LOT = 100          # IDX: you buy in lots of 100 shares
MIN_DAYS = 241     # fewer common days than a year: too little data for a covariance


class NotEnoughStocks(UnknownCode):
    """Fewer than 2 of the codes have prices, or a code in a custom split has none."""

    def __init__(self, message: str, missing: list[str]):
        super().__init__(message)
        self.missing = missing


class ShortHistory(ValueError):
    """The stocks share fewer than MIN_DAYS trading days."""

    def __init__(self, days: int):
        super().__init__(f"only {days} common trading days; need at least {MIN_DAYS}")
        self.days = days


# ---------- the math (no database) ----------

def align(returns: dict[str, pd.Series]) -> pd.DataFrame:
    """One column per stock, only the days where EVERY stock has a return.
    A covariance needs the stocks measured on the same days."""
    return pd.concat(returns, axis=1, join="inner").dropna()


def covariance(returns: pd.DataFrame) -> pd.DataFrame:
    """Covariance matrix per year (daily covariance x 241). The diagonal is each
    stock's variance; the rest is how each pair moves together."""
    return returns.cov(ddof=1) * TRADING_DAYS


def constant_correlation(cov) -> np.ndarray:
    """A simpler picture of the same stocks: each keeps its own swing, but every
    pair gets the same correlation, the average of all pairs."""
    s = np.asarray(cov, float)
    vol = np.sqrt(np.diag(s))
    n = len(s)
    corr = s / np.outer(vol, vol)
    average = (corr.sum() - n) / (n * (n - 1))
    out = average * np.outer(vol, vol)
    np.fill_diagonal(out, vol ** 2)
    return out


def ledoit_wolf(returns: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Shrinkage: trust the measured covariance only partly -> (covariance per year, pull).
        shrunk = (1 − pull) × measured + pull × constant_correlation(measured)
    The pull (0 to 1) comes from the data (Ledoit & Wolf 2004, "Honey, I Shrunk the
    Sample Covariance Matrix"):
        pull = (noise − noise the simple picture shares) / distance² / number of days
        noise    = how much each covariance jumps around from day to day (pi)
        shared   = the part of that noise the simple picture has too (rho)
        distance = how far the measured numbers are from the simple picture (gamma)
    Noisy data or a good simple picture -> a bigger pull.
    Each stock's own swing is left as measured; only the togetherness changes."""
    x = (returns - returns.mean()).to_numpy()
    days, n = x.shape
    s = x.T @ x / days
    var, vol = np.diag(s).copy(), np.sqrt(np.diag(s))
    target = constant_correlation(s)
    average = (target[0, 1] / (vol[0] * vol[1])) if n > 1 else 0.0

    pi = (x ** 2).T @ (x ** 2) / days - s ** 2
    theta = (x ** 3).T @ x / days - var[:, None] * s     # how var_i and cov_ij jump together
    np.fill_diagonal(theta, 0)
    rho = np.trace(pi) + average * (np.outer(1 / vol, vol) * theta).sum()
    gamma = ((target - s) ** 2).sum()
    pull = 0.0 if gamma < 1e-12 * (s ** 2).sum() else \
        float(np.clip((pi.sum() - rho) / gamma / days, 0, 1))

    measured = covariance(returns)
    return (1 - pull) * measured + pull * constant_correlation(measured), pull


def portfolio_vol(weights, cov) -> float:
    """sigma_p = sqrt(w' Σ w). With 2 stocks this is
    sqrt(w1² σ1² + w2² σ2² + 2 w1 w2 ρ σ1 σ2)."""
    w, s = np.asarray(weights, float), np.asarray(cov, float)
    return float(math.sqrt(w @ s @ w))


def risk_contributions(weights, cov) -> np.ndarray:
    """Each stock's part of the portfolio's volatility: w_i x (Σ w)_i / sigma_p.
    They add up to sigma_p exactly. Divide by sigma_p for the share of the risk."""
    w, s = np.asarray(weights, float), np.asarray(cov, float)
    return w * (s @ w) / portfolio_vol(w, s)


def weighted_avg_vol(weights, cov) -> float:
    """sum of w_i x sigma_i: the portfolio's volatility IF all stocks moved in
    perfect lockstep (correlation 1). The gap to portfolio_vol is diversification."""
    w, s = np.asarray(weights, float), np.asarray(cov, float)
    return float(w @ np.sqrt(np.diag(s)))


# ---------- ways to split (2b) ----------

def inverse_vol(cov) -> np.ndarray:
    """Calmer stocks get more money: weight_i = (1 / sigma_i) / sum of (1 / sigma_j).
    Each stock then shakes the portfolio by the same amount ON ITS OWN
    (w_i x sigma_i is equal). Ignores how the stocks move together."""
    calm = 1 / np.sqrt(np.diag(np.asarray(cov, float)))
    return calm / calm.sum()


def risk_parity(cov, tol: float = 1e-6, max_rounds: int = 1000) -> np.ndarray:
    """Every stock causes the same share of the risk (1/N each), counting how
    the stocks move together. No one-line formula: fix and repeat.
        One stock at a time, with the others held still, set its amount x so that
        x × (its covariance with the whole mix) = 1/N:
            σ² x² + c x − 1/N = 0,  c = its covariance with the OTHER holdings
        Take the positive answer, go round all the stocks until nothing changes,
        then rescale to add up to 1.
    The positive answer always exists, so weights never go negative, even for a
    stock that moves against the rest. (The simpler loop w × √(target / share)
    broke on those: a negative share has no square root.)"""
    s = np.asarray(cov, float)
    s = s / np.diag(s).mean()              # same answer for daily or yearly numbers
    n = len(s)
    x = 1 / np.sqrt(np.diag(s) * n)
    for _ in range(max_rounds):
        old = x.copy()
        for i in range(n):
            c = s[i] @ x - s[i, i] * x[i]
            x[i] = (-c + math.sqrt(c * c + 4 * s[i, i] / n)) / (2 * s[i, i])
        if np.abs(x / old - 1).max() < tol:
            break
    return x / x.sum()


def lowest_swing(cov, mean_returns=None, target=None, cap: float = 1.0) -> np.ndarray:
    """The split with the smallest wᵀΣw, with no short-selling, found by an
    optimizer (scipy SLSQP) under these rules:
        every weight between 0 and `cap`;  all weights add up to 1;
        and, if a target is given, the split's average return = target."""
    from scipy.optimize import minimize

    s = np.asarray(cov, float)
    n = len(s)
    scale = 1 / np.diag(s).mean()          # daily-sized numbers make the optimizer stop too early
    rules = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    if target is not None:
        mu = np.asarray(mean_returns, float)
        rules.append({"type": "eq", "fun": lambda w: (w @ mu - target) * 10})
    found = minimize(
        lambda w: w @ s @ w * scale,
        np.full(n, 1 / n),
        jac=lambda w: 2 * s @ w * scale,
        method="SLSQP",
        bounds=[(0, max(cap, 1 / n))] * n,   # 4 stocks can't all stay under 20%: then 25%
        constraints=rules,
        options={"ftol": 1e-12, "maxiter": 500},
    )
    w = np.clip(found.x, 0, None)          # wipe tiny -0.0000001 leftovers
    return w / w.sum()


def min_variance(cov, cap: float = 1.0) -> np.ndarray:
    """The split that swings the least, with no short-selling, and at most `cap`
    of the money in one stock (1.0 = no maximum).
    The plain formula (w ∝ Σ⁻¹·1) can give NEGATIVE weights when two stocks are
    near-twins, so the optimizer searches instead (see lowest_swing)."""
    return lowest_swing(cov, cap=cap)


# ---------- 4. efficient frontier: adds the PAST average return ----------

def yearly_returns(returns: pd.DataFrame) -> np.ndarray:
    """Each stock's average daily return x 241: its past average return per year.
    Simple average (not compounded), the number Markowitz's method uses."""
    return returns.mean().to_numpy() * TRADING_DAYS


@dataclass
class FrontierPoint:
    weights: np.ndarray
    vol: float                     # swing per year
    ret: float                     # past average return per year


def frontier(cov, mean_returns, points: int = 15) -> list[FrontierPoint]:
    """For evenly spaced return targets, from the minimum-variance split's return
    (the left tip) up to the best single stock's return (the top tip: all money in
    it), the split with the lowest swing that reaches the target."""
    s, mu = np.asarray(cov, float), np.asarray(mean_returns, float)
    low = min_variance(s)
    start, end = float(low @ mu), float(mu.max())
    if end - start < 1e-6:                 # min-variance already earns the most: one point
        return [FrontierPoint(low, portfolio_vol(low, s), start)]
    out = []
    for i, target in enumerate(np.linspace(start, end, points)):
        w = low if i == 0 else lowest_swing(s, mu, target)
        out.append(FrontierPoint(w, portfolio_vol(w, s), float(w @ mu)))
    return out


@dataclass
class TrapRow:
    name: str
    weights: np.ndarray
    promised_ret: float            # first half: what the curve showed
    promised_vol: float
    got_ret: float                 # second half: what really happened
    got_vol: float


@dataclass
class Trap:
    first: tuple[pd.Timestamp, pd.Timestamp]
    second: tuple[pd.Timestamp, pd.Timestamp]
    mu_first: np.ndarray           # each stock's average return per year, first half
    mu_second: np.ndarray
    rows: list[TrapRow]


def frontier_trap(returns: pd.DataFrame) -> Trap | None:
    """Build the frontier on the FIRST half of the days, then hold those splits
    through the SECOND half: did they earn what the curve promised?
    None when a half has less than a year of days."""
    half = len(returns) // 2
    a, b = returns.iloc[:half], returns.iloc[half:]
    if len(a) < MIN_DAYS:
        return None
    cov_a, cov_b = covariance(a).to_numpy(), covariance(b).to_numpy()
    mu_a, mu_b = yearly_returns(a), yearly_returns(b)
    curve = frontier(cov_a, mu_a, points=5)
    picks = [("minimum-variance", curve[0].weights)]
    if len(curve) > 1:
        picks += [("middle of the curve", curve[len(curve) // 2].weights),
                  ("top of the curve", curve[-1].weights)]
    picks.append(("equal", np.full(len(mu_a), 1 / len(mu_a))))
    rows = [TrapRow(name, w, float(w @ mu_a), portfolio_vol(w, cov_a),
                    float(w @ mu_b), portfolio_vol(w, cov_b)) for name, w in picks]
    return Trap((a.index[0], a.index[-1]), (b.index[0], b.index[-1]), mu_a, mu_b, rows)


@dataclass
class Split:
    name: str
    weights: np.ndarray
    vol: float                     # the mix's swing per year with these weights
    risk_share: np.ndarray         # each stock's share of that swing


def make_split(name: str, weights, cov) -> Split:
    w = np.asarray(weights, float)
    vol = portfolio_vol(w, cov)
    return Split(name, w, vol, risk_contributions(w, cov) / vol)


def to_lots(weights, prices, budget: float = INVEST, lot: int = LOT) -> tuple[np.ndarray, float]:
    """Turn target weights into whole lots -> (lots per stock, cash left).

    1. Round DOWN: as many whole lots as fit in each stock's share of the budget.
    2. With the leftover cash, add one lot at a time to the stock furthest below
       its target, but only when that gets it closer to the target (it is more
       than half a lot short) and the cash covers it.
    Never spends more than the budget."""
    w, p = np.asarray(weights, float), np.asarray(prices, float)
    lot_cost = p * lot
    target = budget * w
    lots = np.floor(target / lot_cost)
    cash = budget - float(lots @ lot_cost)
    while True:
        short = target - lots * lot_cost              # rupiah still missing per stock
        ok = (lot_cost <= cash + 1e-9) & (short > lot_cost / 2)
        if not ok.any():
            return lots.astype(int), cash
        i = int(np.argmax(np.where(ok, short, -np.inf)))
        lots[i] += 1
        cash -= float(lot_cost[i])


# ---------- loading ----------

def watchlist_codes(path=None) -> list[str]:
    """Stock codes from config/watchlist.yaml (BBCA.JK -> BBCA), index left out."""
    import yaml

    from quant import CONFIG_DIR

    data = yaml.safe_load((path or CONFIG_DIR / "watchlist.yaml").read_text())
    return [t["symbol"].removesuffix(".JK").upper() for t in data.get("tickers", [])]


def last_close(code: str, engine) -> tuple[float, pd.Timestamp]:
    """The real (not adjusted) last closing price: what a lot costs today."""
    from sqlalchemy import text

    with engine.connect() as c:
        row = c.execute(text("SELECT close, date FROM prices_clean WHERE code = :c"
                             " ORDER BY date DESC LIMIT 1"), {"c": code}).fetchone()
    return float(row[0]), pd.Timestamp(row[1])


# ---------- everything for one portfolio, calculated once ----------

@dataclass
class PortfolioReport:
    codes: list[str]
    weights: np.ndarray            # target split, adds up to 1
    years: int
    start: pd.Timestamp            # first and last common day
    end: pd.Timestamp
    days: int
    first_day: dict                # code -> first return; shows who shortened the period
    vols: np.ndarray               # each stock alone, per year
    corr: pd.DataFrame
    port_vol: float                # the mix, per year
    avg_vol: float                 # weighted average of the stocks' vols
    contrib: np.ndarray            # risk contributions (add up to port_vol)
    var99: np.ndarray              # each stock alone, VaR 99%, one day, real history
    port_var99: float
    port_es99: float
    prices: np.ndarray             # last real close, for the lots
    price_date: pd.Timestamp
    lots: np.ndarray
    cash: float
    held_vol: float                # volatility of what you actually bought (cash = 0 risk)
    skipped: list[str] = field(default_factory=list)   # codes without prices
    splits: list[Split] = field(default_factory=list)  # ways to split, compared (2b)
    returns: pd.DataFrame | None = None                 # the common daily returns (for --frontier)

    @property
    def saved(self) -> float:
        """How much smaller the swing is thanks to mixing: 1 - port_vol / avg_vol."""
        return 1 - self.port_vol / self.avg_vol

    @property
    def risk_share(self) -> np.ndarray:
        return self.contrib / self.port_vol

    @property
    def cost(self) -> np.ndarray:
        return self.lots * self.prices * LOT


def analyze(codes: list[str], weights=None, years: int = 5, engine=None) -> PortfolioReport:
    from quant import db

    engine = engine or db.engine()
    rets, skipped = {}, []
    for code in dict.fromkeys(c.upper() for c in codes):      # dedupe, keep order
        prices, calendar = load_prices(code, years, engine)
        if len(prices) < 2:
            skipped.append(code)
            continue
        rets[code] = daily_returns(prices, calendar)
    if skipped and weights is not None:       # your split can't be kept without them
        raise NotEnoughStocks(f"no prices for {', '.join(skipped)}", skipped)
    if len(rets) < 2:
        raise NotEnoughStocks(f"need at least 2 stocks with prices (none for {', '.join(skipped)})"
                              if skipped else "need at least 2 stocks", skipped)

    codes = list(rets)
    w = np.full(len(codes), 1 / len(codes)) if weights is None else \
        np.asarray(weights, float) / sum(weights)

    table = align(rets)
    if len(table) < MIN_DAYS:
        raise ShortHistory(len(table))
    cov = covariance(table)
    port = table @ w

    closes = [last_close(c, engine) for c in codes]
    prices = np.array([p for p, _ in closes])
    lots, cash = to_lots(w, prices)
    held = lots * prices * LOT / INVEST                   # real weights; the cash part has no risk

    return PortfolioReport(
        codes=codes, weights=w, years=years, start=table.index[0], end=table.index[-1],
        days=len(table), first_day={c: r.index[0] for c, r in rets.items()},
        vols=np.sqrt(np.diag(cov)), corr=table.corr(),
        port_vol=portfolio_vol(w, cov), avg_vol=weighted_avg_vol(w, cov),
        contrib=risk_contributions(w, cov),
        var99=np.array([var_historical(table[c], 0.99) for c in codes]),
        port_var99=var_historical(port, 0.99), port_es99=expected_shortfall(port, 0.99),
        prices=prices, price_date=max(d for _, d in closes), lots=lots, cash=cash,
        held_vol=portfolio_vol(held, cov), skipped=skipped,
        splits=ways_to_split(w, weights is not None, cov), returns=table,
    )


def ways_to_split(w, custom: bool, cov) -> list[Split]:
    """Your split (if you gave one), the equal split, then each 2b method."""
    n = len(w)
    rows = [make_split("your split", w, cov)] if custom else []
    rows.append(make_split("equal", np.full(n, 1 / n), cov))
    rows.append(make_split("inverse volatility", inverse_vol(cov), cov))
    rows.append(make_split("risk parity", risk_parity(cov), cov))
    rows.append(make_split("minimum-variance", min_variance(cov), cov))
    return rows


# ---------- command ----------

USAGE = ("usage: uv run quant-portfolio [CODES... or LIST] [--weights 40,30,30] [--years N] [--frontier]\n"
         "  no codes = your watchlist; one word = a list saved with quant-list;\n"
         "  no weights = an equal split;\n"
         "  --frontier adds the efficient frontier and saves the chart to data/frontier.png")


def parse(args: list[str]) -> tuple[list[str], list[float] | None, int, bool]:
    codes, weights, years, show_frontier, i = [], None, 5, False, 0
    while i < len(args):
        a = args[i]
        if a == "--frontier":
            show_frontier = True
            i += 1
        elif a in ("--weights", "--years"):
            if i + 1 >= len(args):
                raise ValueError(f"{a} needs a value")
            val = args[i + 1]
            if a == "--years":
                if not val.isdigit() or not 1 <= int(val) <= 10:
                    raise ValueError("--years must be 1 to 10")
                years = int(val)
            else:
                try:
                    weights = [float(x) for x in val.split(",")]
                except ValueError:
                    raise ValueError("--weights must be numbers, e.g. 40,30,30") from None
            i += 2
        else:
            codes.append(a.upper().removesuffix(".JK"))
            i += 1
    if weights is not None:
        if len(codes) != 1:       # one word is a list: checked once we know what's in it
            check_count(weights, codes)
        if any(x < 0 for x in weights) or abs(sum(weights) - 100) > 0.5:
            raise ValueError("weights are percentages that add up to 100, e.g. 40,30,30")
    return codes, weights, years, show_frontier


def check_count(weights: list[float] | None, codes: list[str]) -> None:
    if weights is not None and len(weights) != len(codes):
        raise ValueError(f"{len(weights)} weights for {len(codes)} stocks: give one per stock"
                         + (f" ({' '.join(codes)})" if codes else ""))


def main(argv: list[str] | None = None) -> int:
    from quant import lists

    args = sys.argv[1:] if argv is None else argv
    try:
        codes, weights, years, show_frontier = parse(args)
    except ValueError as e:
        print(f"{e}\n{USAGE}", file=sys.stderr)
        return 2
    try:
        codes = lists.resolve(codes) if codes else watchlist_codes()
        check_count(weights, codes)
    except Exception as e:
        why = lists.explain(e) or (str(e) if isinstance(e, ValueError) else None)
        if why is None:
            raise
        print(why, file=sys.stderr)
        return 1
    try:
        r = analyze(codes, weights, years)
    except UnknownCode as e:
        print(f"{e}. Only stocks in the price database work (IHSG + IDX80).", file=sys.stderr)
        return 1
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    print_report(r)
    if show_frontier:
        print_frontier(r)
    return 0


def bar(share: float, width: int = 20) -> str:
    return "█" * round(share * width)


def print_report(r: PortfolioReport) -> None:
    """The terminal version (English)."""
    names = " ".join(r.codes)
    print(f"PORTFOLIO {names} · last {r.years} years ({day(r.start)} → {day(r.end)})"
          f" · {num(r.days, 0)} common trading days")
    if r.skipped:
        print(f"  skipped {', '.join(r.skipped)}: no prices in the database (not IDX80?)")
    late = {c: d for c, d in r.first_day.items() if d > min(r.first_day.values()) + pd.Timedelta(days=30)}
    if late:
        print("  ⚠ short history: " + ", ".join(f"{c} starts {day(d)}" for c, d in late.items())
              + "; every stock is compared from then on")

    print("\nEACH STOCK ALONE")
    print(f"  {'':<8}{'weight':>8}{'swing/yr':>10}{'VaR 99%':>10}")
    for c, w, v, var in zip(r.codes, r.weights, r.vols, r.var99):
        print(f"  {c:<8}{pct(w):>8}{pct(v):>10}{pct(-var):>10}")

    print("\nTOGETHER")
    print(f"  {'If they moved as one':<24}{pct(r.avg_vol):>7}  per year (weighted average of the swings)")
    print(f"  {'The mix really swings':<24}{pct(r.port_vol):>7}  per year → diversification cut "
          f"the swing by {pct(r.saved, 0)}")
    avg_var = float(r.weights @ r.var99)
    print(f"  {'VaR 99% of the mix':<24}{pct(-r.port_var99):>7}  1 day in 100, lose at least "
          f"{rupiah(r.port_var99 * INVEST)} on Rp10 juta (each alone, weighted: "
          f"{rupiah(avg_var * INVEST)})")
    print(f"  {'ES 99% of the mix':<24}{pct(-r.port_es99):>7}  on those days, average loss "
          f"{rupiah(r.port_es99 * INVEST)}")

    print("\nWHO CARRIES THE RISK  (share of the money vs share of the swing)")
    print(f"  {'':<8}{'money':>7}{'risk':>8}")
    for c, w, s in zip(r.codes, r.weights, r.risk_share):
        note = "▲ more risk than money" if s > w * 1.1 else "▼ less risk than money" if s < w * 0.9 else ""
        print(f"  {c:<8}{pct(w, 0):>7}{pct(s, 0):>8}  {bar(s):<20} {note}".rstrip())

    print("\nHOW THEY MOVE TOGETHER  (correlation: 1 = always together, 0 = unrelated)")
    print("  " + " " * 6 + "".join(f"{c:>7}" for c in r.codes))
    for c in r.codes:
        print(f"  {c:<6}" + "".join(f"{num(r.corr.loc[c, d], 2) if c != d else '–':>7}"
                                     for d in r.codes))
    pairs = [(r.corr.loc[a, b], a, b) for i, a in enumerate(r.codes) for b in r.codes[i + 1:]]
    hi, lo = max(pairs), min(pairs)
    print(f"  most linked {hi[1]}–{hi[2]} {num(hi[0], 2)} · least linked {lo[1]}–{lo[2]} {num(lo[0], 2)}"
          "  (lower = more risk cancels out)")

    print_splits(r)

    print(f"\nBUYING IT FOR REAL  (Rp10 juta, 1 lot = {LOT} shares, prices of {day(r.price_date)})")
    print(f"  {'':<8}{'price':>9}{'lots':>6}{'cost':>15}{'weight':>9}{'target':>9}")
    for c, p, n, cost, w in zip(r.codes, r.prices, r.lots, r.cost, r.weights):
        print(f"  {c:<8}{'Rp' + num(p, 0):>9}{n:>6}{rupiah(cost):>15}{pct(cost / INVEST):>9}{pct(w):>9}")
    print(f"  {'cash left':<23}{rupiah(r.cash):>15}{pct(r.cash / INVEST):>9}")
    print(f"  What you hold swings {pct(r.held_vol)} per year (the cash doesn't swing).")


SPLIT_NOTES = {
    "equal": "the same money in each",
    "inverse volatility": "calmer stocks get more: weight = (1 ÷ swing) ÷ total",
    "risk parity": "every stock causes the same share of the risk (counts how they move together)",
    "minimum-variance": "the split that swings the least (no short-selling); weights jump around with the data",
}


def print_splits(r: PortfolioReport) -> None:
    print("\nWAYS TO SPLIT  (same stocks, different weights)")
    print(f"  {'':<20}" + "".join(f"{c:>6}" for c in r.codes) + f"{'mix swings':>12}  biggest risk")
    for sp in r.splits:
        top = int(np.argmax(sp.risk_share))
        biggest = (f"all equal ({pct(sp.risk_share[top], 0)})"
                   if np.ptp(sp.risk_share) < 0.005 else f"{r.codes[top]} {pct(sp.risk_share[top], 0)}")
        print(f"  {sp.name:<20}" + "".join(f"{pct(x, 0):>6}" for x in sp.weights)
              + f"{pct(sp.vol):>12}  {biggest}")
    for sp in r.splits:
        if sp.name in SPLIT_NOTES:
            print(f"  · {sp.name}: {SPLIT_NOTES[sp.name]}")


# ---------- --frontier ----------

FRONTIER_PNG = "frontier.png"


def print_frontier(r: PortfolioReport, path=None) -> None:
    from quant import DATA_DIR

    cov = covariance(r.returns).to_numpy()
    mu = yearly_returns(r.returns)
    curve = frontier(cov, mu)

    print("\nEFFICIENT FRONTIER  (lowest swing for each PAST average return)")
    print(f"  {'':<10}" + "".join(f"{c:>6}" for c in r.codes) + f"{'swings':>9}{'return/yr':>11}")
    print(f"  {'alone':<10}" + "".join(f"{pct(x, 0):>6}" for x in r.vols) + "   (each stock's swing)")
    print(f"  {'':<10}" + "".join(f"{pct(x, 0):>6}" for x in mu) + "   (each stock's past return/yr)")
    shown = sorted({round(i) for i in np.linspace(0, len(curve) - 1, min(6, len(curve)))})
    for k, i in enumerate(shown):
        p = curve[i]
        label = "left tip" if i == 0 else "top tip" if i == len(curve) - 1 else ""
        print(f"  {label:<10}" + "".join(f"{pct(x, 0):>6}" for x in p.weights)
              + f"{pct(p.vol):>9}{pct(p.ret):>11}")
    print("  · left tip = the minimum-variance split; top tip = all money in the best past stock")
    print("  · return/yr is the simple past average (daily average x 241), not a forecast")

    trap = frontier_trap(r.returns)
    if trap is None:
        print("\nTHE TRAP: skipped, each half needs at least a year of common days (try --years 3 or more)")
    else:
        print(f"\nTHE TRAP  (curve built on {day(trap.first[0])} → {day(trap.first[1])},"
              f" then held {day(trap.second[0])} → {day(trap.second[1])})")
        print(f"  {'past return/yr':<20}" + "".join(f"{c:>7}" for c in r.codes))
        print(f"  {'  first half':<20}" + "".join(f"{pct(x, 0):>7}" for x in trap.mu_first))
        print(f"  {'  second half':<20}" + "".join(f"{pct(x, 0):>7}" for x in trap.mu_second))
        print(f"\n  {'':<20}" + "".join(f"{c:>6}" for c in r.codes)
              + f"{'promised':>18}{'got':>16}")
        print(f"  {'':<20}" + " " * 6 * len(r.codes) + f"{'return':>9}{'swing':>9}{'return':>8}{'swing':>8}")
        for row in trap.rows:
            print(f"  {row.name:<20}" + "".join(f"{pct(x, 0):>6}" for x in row.weights)
                  + f"{pct(row.promised_ret):>9}{pct(row.promised_vol):>9}"
                  + f"{pct(row.got_ret):>8}{pct(row.got_vol):>8}")
        print("  · the curve trusts past returns; when the winners change, its 'best' splits miss")

    path = path or DATA_DIR / FRONTIER_PNG
    draw_frontier(r, curve, mu, path)
    print(f"\nChart saved: {path}")


def draw_frontier(r: PortfolioReport, curve: list[FrontierPoint], mu, path) -> None:
    """Swing (x) vs past return (y): the curve, each stock alone, and the ways to split."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 6), dpi=130)
    ax.plot([p.vol * 100 for p in curve], [p.ret * 100 for p in curve],
            color="#2563eb", linewidth=2, label="efficient frontier (past returns)")
    ax.scatter(r.vols * 100, mu * 100, color="#6b7280", s=40, zorder=3, label="each stock alone")
    for c, x, y in zip(r.codes, r.vols, mu):
        ax.annotate(c, (x * 100, y * 100), textcoords="offset points", xytext=(6, -3), fontsize=9)
    markers = {"your split": ("*", "#111827"), "equal": ("o", "#16a34a"),
               "inverse volatility": ("s", "#f59e0b"), "risk parity": ("D", "#9333ea"),
               "minimum-variance": ("^", "#dc2626")}
    for sp in r.splits:
        m, col = markers.get(sp.name, ("x", "#000000"))
        ax.scatter(sp.vol * 100, sp.weights @ mu * 100, marker=m, color=col, s=70, zorder=4,
                   label=sp.name)
    ax.set_xlabel("swing per year (%)")
    ax.set_ylabel("past average return per year (%)")
    ax.set_title(f"{' '.join(r.codes)} · {day(r.start)} → {day(r.end)}", loc="left", fontsize=11)
    ax.axhline(0, color="#9ca3af", linewidth=0.8)
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8, frameon=False, loc="best")
    fig.text(0.01, 0.01, "Past returns, not a forecast. Not investment advice.", fontsize=7,
             color="#6b7280")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
