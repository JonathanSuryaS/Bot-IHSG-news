"""Risk of several stocks held together (Phase 2, docs/plan.md).

    uv run quant-portfolio                          # your watchlist, equal split, last 5 years
    uv run quant-portfolio BBCA BBRI TLKM ASII ADRO
    uv run quant-portfolio BBCA ADRO --weights 70,30 --years 10

So far (2a): portfolio volatility from the covariance matrix, how much
diversification saves, each stock's share of the risk (risk contribution),
and turning weights into real IDX lots of 100 shares.
2b, piece by piece: other ways to split the money, compared side by side
(1. inverse volatility, 2. risk parity).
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


def risk_parity(cov, tol: float = 1e-4, max_rounds: int = 1000) -> np.ndarray:
    """Every stock causes the same share of the risk (1/N each), counting how
    the stocks move together. No formula: fix and repeat.
        start equal; each round: new w = w x sqrt(target share / share now),
        rescale to add up to 1; stop when every share is within `tol` of 1/N."""
    s = np.asarray(cov, float)
    n = len(s)
    target = 1 / n
    w = np.full(n, target)
    for _ in range(max_rounds):
        share = risk_contributions(w, s) / portfolio_vol(w, s)
        if np.abs(share - target).max() < tol:
            break
        w = w * np.sqrt(target / share)
        w = w / w.sum()
    return w


def min_variance(cov) -> np.ndarray:
    """The split that swings the least, with no short-selling.
    The plain formula (w ∝ Σ⁻¹·1) can give NEGATIVE weights when two stocks are
    near-twins, so an optimizer searches instead, under two rules:
        every weight between 0 and 1;  all weights add up to 1."""
    from scipy.optimize import minimize

    s = np.asarray(cov, float)
    n = len(s)
    scale = 1 / np.diag(s).mean()          # daily-sized numbers make the optimizer stop too early
    found = minimize(
        lambda w: w @ s @ w * scale,
        np.full(n, 1 / n),
        jac=lambda w: 2 * s @ w * scale,
        method="SLSQP",
        bounds=[(0, 1)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        options={"ftol": 1e-12, "maxiter": 500},
    )
    w = np.clip(found.x, 0, None)          # wipe tiny -0.0000001 leftovers
    return w / w.sum()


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
        splits=ways_to_split(w, weights is not None, cov),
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

USAGE = ("usage: uv run quant-portfolio [CODES...] [--weights 40,30,30] [--years N]\n"
         "  no codes = your watchlist; no weights = an equal split")


def parse(args: list[str]) -> tuple[list[str], list[float] | None, int]:
    codes, weights, years, i = [], None, 5, 0
    while i < len(args):
        a = args[i]
        if a in ("--weights", "--years"):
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
        if len(weights) != len(codes):
            raise ValueError(f"{len(weights)} weights for {len(codes)} codes: give one per code")
        if any(x < 0 for x in weights) or abs(sum(weights) - 100) > 0.5:
            raise ValueError("weights are percentages that add up to 100, e.g. 40,30,30")
    return codes, weights, years


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        codes, weights, years = parse(args)
    except ValueError as e:
        print(f"{e}\n{USAGE}", file=sys.stderr)
        return 2
    codes = codes or watchlist_codes()
    try:
        r = analyze(codes, weights, years)
    except UnknownCode as e:
        print(f"{e}. Only stocks in the price database work (IHSG + IDX80).", file=sys.stderr)
        return 1
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    print_report(r)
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
