"""Risk numbers for one stock, from prices_clean (Phase 1, docs/plan.md).

    uv run quant-risk BBRI        # last 5 years
    uv run quant-risk BBRI 10     # last 10 years

So far: returns, volatility (1a), drawdown and beta (1b), Sharpe and Sortino
against the BI rate (1c), Value at Risk and Expected Shortfall (1d), the VaR
backtest (Kupiec test) and tail statistics (1f). Formulas explained: docs/formulas.md.

Two rules that every number here follows:
- Prices come from prices_clean (bad days already left out), never raw prices.
- A return must cover exactly ONE trading day. IHSG's days are the market
  calendar. If a stock skipped trading days (suspension, no buyers), the jump
  across that gap is not one day's move, so that return is dropped.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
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


# ---------- is the VaR honest? backtest + Kupiec test ----------
# Walk forward: each day's VaR is computed ONLY from the year before that day, then
# we check whether that day's loss crossed it (a "breach"). VaR 99% promises breaches
# on ~1% of days; the Kupiec test says whether the count is too far off to be luck.

BACKTEST_WINDOW = TRADING_DAYS   # the past year
KUPIEC_CRITICAL = 3.841          # chi-square, 1 degree of freedom, 95% confidence


def rolling_var(returns: pd.Series, level: float = 0.99, window: int = BACKTEST_WINDOW,
                method: str = "history") -> pd.Series:
    """For each day t: the VaR computed from days t-window ... t-1 only (no peeking).
    method "history" = the k-th worst of those days; "bell" = the bell-curve formula."""
    import numpy as np

    if method == "history":
        k = _worst_count(window, level)
        v = returns.rolling(window).apply(lambda w: -np.sort(w)[k - 1], raw=True)
    elif method == "bell":
        z = NormalDist().inv_cdf(level)
        v = z * returns.rolling(window).std() - returns.rolling(window).mean()
    else:
        raise ValueError(method)
    return v.shift(1).dropna()   # shift: the window ending YESTERDAY is used for today


def kupiec(breaches: int, days: int, level: float = 0.99) -> tuple[float, float]:
    """Kupiec's proportion-of-failures test -> (LR, p-value).
    LR = -2 x ln( likelihood if the true breach rate is 1 - level
                  / likelihood at the observed rate breaches / days ).
    LR above 3,841 (p below 5%): the breach count is too far from the promise."""
    p, x, n = 1 - level, breaches, days

    def loglik(q: float) -> float:   # with 0 x ln(0) = 0
        return (n - x) * (math.log(1 - q) if n > x else 0.0) + (x * math.log(q) if x > 0 else 0.0)

    lr = max(0.0, -2 * (loglik(p) - loglik(x / n)))
    return lr, math.erfc(math.sqrt(lr / 2))   # chi-square(1) tail probability


@dataclass
class Backtest:
    method: str          # "history" or "bell"
    level: float
    days: int            # test days
    breaches: int
    lr: float
    p_value: float
    breach_dates: list

    @property
    def expected(self) -> float:
        return self.days * (1 - self.level)

    @property
    def passed(self) -> bool:
        return self.lr <= KUPIEC_CRITICAL


def backtest_var(returns: pd.Series, level: float = 0.99, method: str = "history",
                 window: int = BACKTEST_WINDOW) -> Backtest | None:
    """None when there are no test days (fewer returns than the window)."""
    var = rolling_var(returns, level, window, method)
    if var.empty:
        return None
    actual = returns.loc[var.index]
    hit = actual < -var                                   # the loss was bigger than the VaR
    lr, pv = kupiec(int(hit.sum()), len(var), level)
    return Backtest(method, level, len(var), int(hit.sum()), lr, pv, list(var.index[hit]))


# ---------- how fat are the tails? ----------

def tail_stats(returns: pd.Series) -> dict:
    """Skew, excess kurtosis, and days beyond 3 / 4 standard deviations: real vs a bell curve."""
    z = (returns - returns.mean()) / returns.std(ddof=1)
    n, nd = len(returns), NormalDist()
    return {
        "skew": float(returns.skew()),          # < 0: the big moves are mostly DOWN
        "kurtosis": float(returns.kurt()),      # excess kurtosis: bell curve = 0, > 0 = fat tails
        "beyond_3": int((z.abs() > 3).sum()), "bell_3": n * 2 * nd.cdf(-3),
        "beyond_4": int((z.abs() > 4).sum()), "bell_4": n * 2 * nd.cdf(-4),
        "worst_sigma": float(z.min()),
    }


# ---------- everything for one stock, calculated once ----------
# quant-risk (terminal, English) and /risiko (Telegram, Indonesian, src/brief/risiko.py)
# both print a RiskReport, so the math lives in one place.

LEVELS = (0.95, 0.99)


class UnknownCode(LookupError):
    """No (or too few) prices for this code in prices_clean."""


@dataclass
class RiskReport:
    code: str
    years: int
    start: pd.Timestamp            # first and last price in the period
    end: pd.Timestamp
    days: int                      # one-day returns used
    dropped: int                   # returns skipped (they span a missing/flagged price)
    day_vol: float
    year_vol: float
    bench_vol: float               # IHSG's yearly volatility, same period
    rolling_now: float | None      # last 60 days, per year
    rolling_min: float | None
    rolling_max: float | None
    dd: Drawdown
    beta: float | None             # None for IHSG itself
    corr: float | None
    var: dict[float, float]        # level -> loss, real history
    es: dict[float, float]
    var_bell: dict[float, float]   # bell curve (parametric)
    es_bell: dict[float, float]
    var_mc: dict[float, float]     # Monte Carlo (bell-curve days)
    es_mc: dict[float, float]
    rf_avg: float | None           # average BI rate per year over the days used
    rf_since: pd.Timestamp | None  # set when the BI rate history starts later than the period
    sharpe: float | None
    sortino: float | None
    backtests: list = field(default_factory=list)   # [Backtest], 99% and 95%, history and bell

    @property
    def is_benchmark(self) -> bool:
        return self.code == BENCHMARK

    @property
    def fat_tail_ratio(self) -> float:
        """Real ES 99% / bell-curve ES 99%: above ~1,2 the crashes are worse than a bell says."""
        return self.es[0.99] / self.es_bell[0.99]


def analyze(code: str, years: int = 5, engine=None) -> RiskReport:
    from quant import db

    code = code.upper()
    engine = engine or db.engine()
    prices, calendar = load_prices(code, years, engine)
    if len(prices) < 2:
        raise UnknownCode(code)
    returns = daily_returns(prices, calendar)
    day_vol, year_vol = volatility(returns)

    bench_prices, _ = load_prices(BENCHMARK, years, engine)
    _, bench_vol = volatility(daily_returns(bench_prices, calendar))
    b, corr = (None, None) if code == BENCHMARK else \
        beta(returns, daily_returns(bench_prices, calendar))

    rolling = rolling_volatility(returns)
    sim = simulate_days(returns)

    rf = risk_free_daily(pd.DatetimeIndex(returns.index), load_bi_rate())
    known = rf.dropna()
    has_rf = len(known) > 1

    return RiskReport(
        code=code, years=years, start=prices.index[0], end=prices.index[-1],
        days=len(returns), dropped=len(prices) - 1 - len(returns),
        day_vol=day_vol, year_vol=year_vol, bench_vol=bench_vol,
        rolling_now=float(rolling.iloc[-1]) if len(rolling) else None,
        rolling_min=float(rolling.min()) if len(rolling) else None,
        rolling_max=float(rolling.max()) if len(rolling) else None,
        dd=drawdown(prices), beta=b, corr=corr,
        var={lv: var_historical(returns, lv) for lv in LEVELS},
        es={lv: expected_shortfall(returns, lv) for lv in LEVELS},
        var_bell={lv: var_parametric(returns, lv) for lv in LEVELS},
        es_bell={lv: es_parametric(returns, lv) for lv in LEVELS},
        var_mc={lv: var_historical(sim, lv) for lv in LEVELS},
        es_mc={lv: expected_shortfall(sim, lv) for lv in LEVELS},
        rf_avg=float(known.mean() * TRADING_DAYS) if has_rf else None,
        rf_since=known.index[0] if has_rf and len(known) < len(rf) else None,
        sharpe=sharpe(returns, rf) if has_rf else None,
        sortino=sortino(returns, rf) if has_rf else None,
        backtests=[b for lv in (0.99, 0.95) for m in ("history", "bell")
                   if (b := backtest_var(returns, lv, m)) is not None],
    )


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
    try:
        r = analyze(code, years)
    except UnknownCode:
        print(f"no prices for {code} (run: uv run quant-data update {code})", file=sys.stderr)
        return 1
    print_report(r)
    return 0


def print_report(r: RiskReport) -> None:
    """The terminal version (English)."""
    code, years = r.code, r.years
    print(f"{code} · last {years} years ({day(r.start)} → {day(r.end)})"
          f" · {num(r.days, 0)} trading days")
    if r.dropped:
        print(f"  ({r.dropped} days skipped: their return would span a missing or flagged price)")

    print("\nHOW MUCH IT SWINGS")
    row("Normal day", f"±{pct(r.day_vol, 2)}", f"≈ ±{rupiah(r.day_vol * INVEST)} on {rupiah(INVEST)}")
    ratio = r.year_vol / r.bench_vol
    if r.is_benchmark:
        vs = "the market itself"
    elif ratio >= 1.1:
        vs = f"{num(ratio)}× bumpier than {BENCHMARK} ({pct(r.bench_vol)})"
    elif ratio <= 0.9:
        vs = f"calmer than {BENCHMARK} ({pct(r.bench_vol)})"
    else:
        vs = f"about as bumpy as {BENCHMARK} ({pct(r.bench_vol)})"
    row("Per year", pct(r.year_vol), vs)
    if r.rolling_now is not None:
        now, now_ratio = r.rolling_now, r.rolling_now / r.year_vol
        if now_ratio >= 1.5:
            note = f"⚠ storm: {num(now_ratio)}× its normal swing"
        elif now_ratio <= 0.67:
            note = f"calm: {num(now_ratio)}× its normal swing"
        else:
            note = f"about normal ({num(now_ratio)}× its usual swing)"
        if now >= 0.95 * r.rolling_max:
            note += f", near its {years}-year high ({pct(r.rolling_max)})"
        elif now <= 1.05 * r.rolling_min:
            note += f", near its {years}-year low ({pct(r.rolling_min)})"
        row(f"Last {ROLLING_DAYS} days", pct(now), note)

    dd = r.dd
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

    if not r.is_benchmark:
        print(f"\nLINK TO THE MARKET ({BENCHMARK})")
        row("Beta", num(r.beta, 2), f"{BENCHMARK} −10% → {code} about {pct(-0.1 * r.beta)}")
        row("Correlation", num(r.corr, 2), f"~{round(r.corr * r.corr * 100)}% of its daily moves are just \"the market moving\"")

    print(f"\nA BAD DAY  (one day, on {rupiah(INVEST)}, from real history)")
    for level, label in ((0.95, "1 day in 20"), (0.99, "1 day in 100")):
        v, es = r.var[level], r.es[level]
        row(label, pct(-v), f"lose at least {rupiah(v * INVEST)}   (VaR {level:.0%})")
        row("", pct(-es), f"on those days, average loss {rupiah(es * INVEST)}   (Expected Shortfall)")
    print(f"  {'By method':<16}{'VaR 95%':>8}  {'VaR 99%':>8}  {'ES 99%':>8}")
    for name, var, es, note in (
        ("  history", r.var, r.es, "the real days"),
        ("  bell curve", r.var_bell, r.es_bell, "assumes no extreme days"),
        ("  Monte Carlo", r.var_mc, r.es_mc, f"{num(MC_DAYS, 0)} simulated bell-curve days"),
    ):
        print(f"  {name:<16}{pct(-var[0.95]):>8}  {pct(-var[0.99]):>8}  {pct(-es[0.99]):>8}    {note}")
    if r.fat_tail_ratio >= 1.2:
        print(f"  ⚠ fat tails: its real worst days averaged {num(r.fat_tail_ratio)}× worse than a bell curve says")

    if r.sharpe is not None:
        since = "" if r.rf_since is None else f", from {day(r.rf_since)} when our BI rate history starts"
        print(f"\nWAS THE RISK WORTH IT?  (vs BI rate, avg {pct(r.rf_avg)} per year{since})")
        row("Sharpe", num(r.sharpe, 2), sharpe_verdict(r.sharpe))
        row("Sortino", num(r.sortino, 2), sortino_note(r.sharpe, r.sortino))

    if r.backtests:
        print(f"\nIS THE VaR HONEST?  (backtest: each day's VaR from the year before it only, "
              f"{num(r.backtests[0].days, 0)} test days)")
        print(f"  {'':<16}{'breaches':>8}  {'expected':>8}  {'Kupiec LR':>9}")
        for b in r.backtests:
            name = f"{'history' if b.method == 'history' else 'bell curve'} {b.level:.0%}"
            if b.passed:
                verdict = "✓ pass"
            else:
                verdict = "✗ fail: " + ("too many breaches" if b.breaches > b.expected else "too few (too cautious)")
            print(f"  {name:<16}{b.breaches:>8}  {num(b.expected):>8}  {num(b.lr, 1):>9}    {verdict}")
        print(f"  (fail = LR above {num(KUPIEC_CRITICAL, 2)}: too far from the promise to be bad luck)")


if __name__ == "__main__":
    sys.exit(main())
