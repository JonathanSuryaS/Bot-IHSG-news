"""Risk numbers for one stock, from prices_clean (Phase 1, docs/plan.md).

    uv run quant-risk BBRI        # last 5 years
    uv run quant-risk BBRI 10     # last 10 years

Step 1a: returns and volatility. Drawdown, beta, Sharpe, VaR come next.

Two rules that every number here follows:
- Prices come from prices_clean (bad days already left out), never raw prices.
- A return must cover exactly ONE trading day. IHSG's days are the market
  calendar. If a stock skipped trading days (suspension, no buyers), the jump
  across that gap is not one day's move, so that return is dropped.
"""

from __future__ import annotations

import math
import sys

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


# ---------- command ----------

USAGE = "usage: uv run quant-risk CODE [YEARS]   e.g. quant-risk BBRI   or   quant-risk BBRI 10"


def pct(x: float, decimals: int = 1, sign: bool = False) -> str:
    return f"{x * 100:{'+' if sign else ''}.{decimals}f}%"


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
    _, bench_vol = volatility(daily_returns(bench_prices, calendar))

    print(f"{code} · {years} years ({prices.index[0].date()} → {prices.index[-1].date()}) · from prices_clean")
    print(f"daily returns   {len(returns):,} used, {dropped} dropped (they span skipped trading days)")
    print(f"average day     {pct(returns.mean(), 2, sign=True)}")
    print(f"volatility      {pct(day_vol, 2)} per day · {pct(year_vol)} per year   ({BENCHMARK} {pct(bench_vol)})")
    rolling = rolling_volatility(returns)
    if len(rolling):
        lo, hi = rolling.idxmin(), rolling.idxmax()
        print(f"last {ROLLING_DAYS} days    {pct(rolling.iloc[-1])} per year   "
              f"(lowest {pct(rolling[lo])} in {lo:%Y-%m}, highest {pct(rolling[hi])} in {hi:%Y-%m})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
