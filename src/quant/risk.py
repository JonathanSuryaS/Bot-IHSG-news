"""Risk numbers for one stock, from prices_clean (Phase 1, docs/plan.md).

    uv run quant-risk BBRI        # last 5 years
    uv run quant-risk BBRI 10     # last 10 years

So far: returns, volatility (1a), drawdown and beta (1b), Sharpe and Sortino
against the BI rate (1c), Value at Risk and Expected Shortfall (1d).
Formulas explained: docs/formulas.md.

Two rules that every number here follows:
- Prices come from prices_clean (bad days already left out), never raw prices.
- A return must cover exactly ONE trading day. IHSG's days are the market
  calendar. If a stock skipped trading days (suspension, no buyers), the jump
  across that gap is not one day's move, so that return is dropped.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from statistics import NormalDist

import pandas as pd

BENCHMARK = "IHSG"
TRADING_DAYS = 241   # IDX trading days per year, measured: IHSG has 2.411 days in 10 years
ROLLING_DAYS = 60    # window for rolling volatility (~3 months)


# ---------- loading ----------

def load_prices(code: str, years: int = 5, engine=None) -> tuple[pd.Series, pd.DatetimeIndex]:
    """(adjusted prices of `code`, the market calendar) for the last `years` years."""
    from sqlalchemy import text

    from quant import db

    engine = engine or db.engine()
    start = (pd.Timestamp.today() - pd.DateOffset(years=years)).date()
    prices = pd.read_sql(
        text("SELECT date, COALESCE(adj_close, close) AS price FROM prices_clean"
             " WHERE code = :code AND date >= :start ORDER BY date"),
        engine, params={"code": code, "start": start}, index_col="date")["price"].astype(float)
    # The calendar comes from raw prices: it's about which days the market was
    # open, not about price quality.
    calendar = pd.read_sql(
        text("SELECT date FROM prices WHERE code = :bench AND date >= :start ORDER BY date"),
        engine, params={"bench": BENCHMARK, "start": start})["date"]
    prices.index = pd.to_datetime(prices.index)
    return prices, pd.DatetimeIndex(pd.to_datetime(calendar))


# ---------- the math ----------

def daily_returns(prices: pd.Series, calendar: pd.DatetimeIndex) -> pd.Series:
    """Return = today's price / previous price - 1, for each day.

    Kept only when the previous price is from the trading day right before
    (positions n-1 and n in the calendar). Dropped: returns across skipped
    trading days, and days missing from the calendar."""
    ret = prices / prices.shift(1) - 1
    pos = pd.Series(calendar.get_indexer(prices.index), index=prices.index)  # -1 = not in calendar
    prev = pos.shift(1)
    one_day_apart = (pos >= 0) & (prev >= 0) & (pos - prev == 1)
    return ret[one_day_apart]


def volatility(returns: pd.Series) -> tuple[float, float]:
    """(per day, per year). Per day = standard deviation of the daily returns.
    Per year = per day x sqrt(TRADING_DAYS): daily ups and downs partly cancel
    out, so swings grow with the square root of time, not in a straight line."""
    daily = float(returns.std(ddof=1))
    return daily, daily * math.sqrt(TRADING_DAYS)


def rolling_volatility(returns: pd.Series, days: int = ROLLING_DAYS) -> pd.Series:
    """Yearly volatility measured over each window of the last `days` returns."""
    return (returns.rolling(days).std(ddof=1) * math.sqrt(TRADING_DAYS)).dropna()


@dataclass
class Drawdown:
    depth: float                    # the deepest fall from a peak, e.g. -0.513 = -51.3%
    peak: pd.Timestamp              # the top before that fall
    bottom: pd.Timestamp            # the lowest point of that fall
    recovered: pd.Timestamp | None  # first day back at or above the peak; None = not yet
    current: float                  # how far below its highest price the stock is today


def drawdown(prices: pd.Series) -> Drawdown:
    """For each day: price / highest price so far - 1. The worst one is the
    maximum drawdown. Gaps don't matter here: it compares price levels."""
    highest_so_far = prices.cummax()           # running maximum
    below_peak = prices / highest_so_far - 1   # 0 at a new high, negative below it
    bottom = below_peak.idxmin()
    peak = prices.loc[:bottom].idxmax()
    later = prices.loc[bottom:].iloc[1:]
    back = later[later >= prices[peak]]
    depth = float(below_peak.min())
    return Drawdown(depth, peak, bottom,
                    back.index[0] if depth < 0 and len(back) else None,
                    float(below_peak.iloc[-1]))


def beta(stock_returns: pd.Series, market_returns: pd.Series) -> tuple[float, float]:
    """(beta, correlation) against the market, on days where BOTH have a return.

    beta = covariance(stock, market) / variance(market)
           "the market moves 1% -> the stock tends to move beta %"
    correlation (-1 to 1): how consistently the stock follows the market.
    Caution: a thinly traded stock whose price doesn't update every day looks
    like it ignores the market, so its beta comes out too low."""
    both = pd.concat([stock_returns, market_returns], axis=1, join="inner").dropna()
    stock, market = both.iloc[:, 0], both.iloc[:, 1]
    return float(stock.cov(market) / market.var()), float(stock.corr(market))


# ---------- risk-free rate, Sharpe, Sortino ----------

def load_bi_rate(path=None) -> pd.Series:
    """BI rate history from config/bi_rate.yaml: date of each change -> rate per
    year as a fraction (6.25% -> 0.0625)."""
    import yaml

    from quant import CONFIG_DIR

    raw = yaml.safe_load((path or CONFIG_DIR / "bi_rate.yaml").read_text())["changes"]
    rates = pd.Series({pd.Timestamp(c["date"]): c["rate"] / 100 for c in raw})
    return rates.sort_index()


def risk_free_daily(dates: pd.DatetimeIndex, rate_changes: pd.Series) -> pd.Series:
    """The risk-free return for each trading day: the BI rate in force that day
    (the last change on or before it) / TRADING_DAYS. NaN before the first change."""
    in_force = rate_changes.reindex(rate_changes.index.union(dates)).ffill().reindex(dates)
    return in_force / TRADING_DAYS


def sharpe(returns: pd.Series, rf_daily: pd.Series) -> float:
    """Extra return over the risk-free rate, per unit of ALL swings, per year:
    mean(return - rf) / std(return - rf) x sqrt(TRADING_DAYS)."""
    excess = (returns - rf_daily.reindex(returns.index)).dropna()
    return float(excess.mean() / excess.std(ddof=1) * math.sqrt(TRADING_DAYS))


def sortino(returns: pd.Series, rf_daily: pd.Series) -> float:
    """Like Sharpe, but only the DOWN swings count as risk:
    mean(excess) / downside deviation x sqrt(TRADING_DAYS),
    downside deviation = sqrt(mean of (min(excess, 0))^2) over all days."""
    excess = (returns - rf_daily.reindex(returns.index)).dropna()
    downside = math.sqrt((excess.clip(upper=0) ** 2).mean())
    return float(excess.mean() / downside * math.sqrt(TRADING_DAYS))


# ---------- Value at Risk and Expected Shortfall ----------
# All four return a LOSS as a positive fraction: 0.026 = "lose 2,6% of the money".
# level 0.95 = "1 day in 20", 0.99 = "1 day in 100". One-day horizon.

MC_DAYS = 10_000   # simulated days for Monte Carlo
MC_SEED = 42       # fixed, so the same data always gives the same result


def _worst_count(n: int, level: float) -> int:
    """How many days make up the worst (1 - level) share: 5% of 1.198 days -> 60."""
    return max(1, math.ceil(round(n * (1 - level), 9)))


def var_historical(returns: pd.Series, level: float = 0.95) -> float:
    """Real history: sort the days from worst; VaR is the loss on the k-th worst day,
    k = n x (1 - level). "On 1 day in 20 you lose at least this much"."""
    worst = returns.sort_values().iloc[: _worst_count(len(returns), level)]
    return float(-worst.iloc[-1])


def expected_shortfall(returns: pd.Series, level: float = 0.95) -> float:
    """The AVERAGE loss over those k worst days: "and when it happens, this is how bad"."""
    worst = returns.sort_values().iloc[: _worst_count(len(returns), level)]
    return float(-worst.mean())


def var_parametric(returns: pd.Series, level: float = 0.95) -> float:
    """Bell-curve assumption: VaR = z x volatility - average day, with z = 1,645 (95%)
    or 2,326 (99%) from the normal distribution."""
    z = NormalDist().inv_cdf(level)
    return float(z * returns.std(ddof=1) - returns.mean())


def es_parametric(returns: pd.Series, level: float = 0.95) -> float:
    """Bell-curve Expected Shortfall: volatility x pdf(z) / (1 - level) - average day
    (2,063 x volatility at 95%, 2,665 x at 99%)."""
    nd = NormalDist()
    z = nd.inv_cdf(level)
    return float(returns.std(ddof=1) * nd.pdf(z) / (1 - level) - returns.mean())


def simulate_days(returns: pd.Series, days: int = MC_DAYS, seed: int = MC_SEED) -> pd.Series:
    """Monte Carlo: `days` random bell-curve days with the stock's average and volatility.
    Read VaR / ES off them like history. Only as good as the assumed curve."""
    import numpy as np

    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(returns.mean(), returns.std(ddof=1), days))


def var_monte_carlo(returns: pd.Series, level: float = 0.95,
                    days: int = MC_DAYS, seed: int = MC_SEED) -> float:
    return var_historical(simulate_days(returns, days, seed), level)


# ---------- command ----------

USAGE = "usage: uv run quant-risk CODE [YEARS]   e.g. quant-risk BBRI   or   quant-risk BBRI 10"


INVEST = 10_000_000   # the example amount in the explanations (Rp10 juta), as in docs/formulas.md
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def num(x: float, decimals: int = 1, sign: bool = False) -> str:
    """Indonesian style: 1.198 (thousands) and 26,8 (decimals)."""
    s = f"{x:{'+' if sign else ''},.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−")


def pct(x: float, decimals: int = 1, sign: bool = False) -> str:
    return num(x * 100, decimals, sign) + "%"


def rupiah(x: float) -> str:
    if abs(x) >= 1_000_000:
        return f"Rp{num(x / 1_000_000, 2).removesuffix(',00')} juta"
    return f"Rp{num(round(x, -3), 0)}"


def day(ts) -> str:
    return f"{ts.day} {MONTHS[ts.month - 1]} {ts.year}"


def sharpe_verdict(s: float) -> str:
    if s < 0:
        return "✗ a risk-free BI-rate investment did better"
    if s < 0.5:
        return "weak: only a little extra return for the risk"
    if s < 1:
        return "decent: the risk paid off"
    return "very good: the risk paid off well"


def sortino_note(sh: float, so: float) -> str:
    if sh > 0 and so > 1.3 * sh:
        return "higher than Sharpe: many of its big swings were UP"
    return "same story, counting only the down days"


def row(label: str, value: str, note: str = "") -> None:
    print(f"  {label:<16}{value:>8}    {note}".rstrip())


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not 1 <= len(args) <= 2 or (len(args) == 2 and not args[1].isdigit()):
        print(USAGE, file=sys.stderr)
        return 2
    code, years = args[0].upper(), int(args[1]) if len(args) == 2 else 5

    from quant import db

    engine = db.engine()
    prices, calendar = load_prices(code, years, engine)
    if len(prices) < 2:
        print(f"no prices for {code} (run: uv run quant-data update {code})", file=sys.stderr)
        return 1
    returns = daily_returns(prices, calendar)
    dropped = len(prices) - 1 - len(returns)
    day_vol, year_vol = volatility(returns)

    bench_prices, _ = load_prices(BENCHMARK, years, engine)
    bench_returns = daily_returns(bench_prices, calendar)
    _, bench_vol = volatility(bench_returns)
    is_bench = code == BENCHMARK

    print(f"{code} · last {years} years ({day(prices.index[0])} → {day(prices.index[-1])})"
          f" · {num(len(returns), 0)} trading days")
    if dropped:
        print(f"  ({dropped} days skipped: their return would span a missing or flagged price)")

    print("\nHOW MUCH IT SWINGS")
    row("Normal day", f"±{pct(day_vol, 2)}", f"≈ ±{rupiah(day_vol * INVEST)} on {rupiah(INVEST)}")
    ratio = year_vol / bench_vol
    if is_bench:
        vs = "the market itself"
    elif ratio >= 1.1:
        vs = f"{num(ratio)}× bumpier than {BENCHMARK} ({pct(bench_vol)})"
    elif ratio <= 0.9:
        vs = f"calmer than {BENCHMARK} ({pct(bench_vol)})"
    else:
        vs = f"about as bumpy as {BENCHMARK} ({pct(bench_vol)})"
    row("Per year", pct(year_vol), vs)
    rolling = rolling_volatility(returns)
    if len(rolling):
        now, now_ratio = rolling.iloc[-1], rolling.iloc[-1] / year_vol
        if now_ratio >= 1.5:
            note = f"⚠ storm: {num(now_ratio)}× its normal swing"
        elif now_ratio <= 0.67:
            note = f"calm: {num(now_ratio)}× its normal swing"
        else:
            note = f"about normal ({num(now_ratio)}× its usual swing)"
        if now >= 0.95 * rolling.max():
            note += f", near its {years}-year high ({pct(rolling.max())})"
        elif now <= 1.05 * rolling.min():
            note += f", near its {years}-year low ({pct(rolling.min())})"
        row(f"Last {ROLLING_DAYS} days", pct(now), note)

    dd = drawdown(prices)
    print("\nWORST FALL")
    status = f"recovered {day(dd.recovered)}" if dd.recovered is not None else "not recovered"
    row("Max drawdown", pct(dd.depth), f"peak {day(dd.peak)} → bottom {day(dd.bottom)}, {status}")
    row("", "", f"{rupiah(INVEST)} at the peak → {rupiah(INVEST * (1 + dd.depth))} at the bottom")
    if dd.current < 0:
        needed = 1 / (1 + dd.current) - 1
        row("Below peak now", pct(dd.current),
            f"bought at the peak = {rupiah(INVEST * (1 + dd.current))} today (needs {pct(needed, 0, sign=True)} to get back)")
    else:
        row("Below peak now", pct(0), "at its highest price of the period")

    if not is_bench:
        b, corr = beta(returns, bench_returns)
        print(f"\nLINK TO THE MARKET ({BENCHMARK})")
        row("Beta", num(b, 2), f"{BENCHMARK} −10% → {code} about {pct(-0.1 * b)}")
        row("Correlation", num(corr, 2), f"~{round(corr * corr * 100)}% of its daily moves are just \"the market moving\"")

    print(f"\nA BAD DAY  (one day, on {rupiah(INVEST)}, from real history)")
    for level, label in ((0.95, "1 day in 20"), (0.99, "1 day in 100")):
        v, es = var_historical(returns, level), expected_shortfall(returns, level)
        row(label, pct(-v), f"lose at least {rupiah(v * INVEST)}   (VaR {level:.0%})")
        row("", pct(-es), f"on those days, average loss {rupiah(es * INVEST)}   (Expected Shortfall)")
    sim = simulate_days(returns)
    print(f"  {'By method':<16}{'VaR 95%':>8}  {'VaR 99%':>8}  {'ES 99%':>8}")
    for name, v95, v99, es99, note in (
        ("  history", var_historical(returns), var_historical(returns, 0.99),
         expected_shortfall(returns, 0.99), "the real days"),
        ("  bell curve", var_parametric(returns), var_parametric(returns, 0.99),
         es_parametric(returns, 0.99), "assumes no extreme days"),
        ("  Monte Carlo", var_historical(sim), var_historical(sim, 0.99),
         expected_shortfall(sim, 0.99), f"{num(MC_DAYS, 0)} simulated bell-curve days"),
    ):
        print(f"  {name:<16}{pct(-v95):>8}  {pct(-v99):>8}  {pct(-es99):>8}    {note}")
    ratio = expected_shortfall(returns, 0.99) / es_parametric(returns, 0.99)
    if ratio >= 1.2:
        print(f"  ⚠ fat tails: its real worst days averaged {num(ratio)}× worse than a bell curve says")

    rf = risk_free_daily(pd.DatetimeIndex(returns.index), load_bi_rate())
    known = rf.dropna()
    if len(known) > 1:
        since = "" if len(known) == len(rf) else f", from {day(known.index[0])} when our BI rate history starts"
        print(f"\nWAS THE RISK WORTH IT?  (vs BI rate, avg {pct(known.mean() * TRADING_DAYS)} per year{since})")
        sh, so = sharpe(returns, rf), sortino(returns, rf)
        row("Sharpe", num(sh, 2), sharpe_verdict(sh))
        row("Sortino", num(so, 2), sortino_note(sh, so))
    return 0


if __name__ == "__main__":
    sys.exit(main())
