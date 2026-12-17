"""Checks for quant.risk against numbers worked out by hand (no database).

The example: a stock over 6 trading days
    price   100   102   99   103   101   95
    return     +2,00% −2,94% +4,04% −1,94% −5,94%
"""

import math

import pandas as pd
import pytest

from quant.risk import TRADING_DAYS, daily_returns, rolling_volatility, volatility

CALENDAR = pd.DatetimeIndex(pd.bdate_range("2026-01-05", periods=6))   # 6 market days
PRICES = pd.Series([100, 102, 99, 103, 101, 95], index=CALENDAR, dtype=float)


# Test 1: returns are today / yesterday - 1
def test_daily_returns():
    r = daily_returns(PRICES, CALENDAR)
    assert [round(x * 100, 2) for x in r] == [2.00, -2.94, 4.04, -1.94, -5.94]
    assert list(r.index) == list(CALENDAR[1:])   # day 0 has no "yesterday"


# Test 2: volatility = the 3,98% per day worked out by hand, x sqrt(241) per year
def test_volatility_matches_the_hand_calculation():
    daily, yearly = volatility(daily_returns(PRICES, CALENDAR))
    assert daily == pytest.approx(0.0398, abs=0.0001)
    assert yearly == pytest.approx(daily * math.sqrt(TRADING_DAYS))


# Test 3: a return across a skipped trading day is dropped
def test_return_across_a_gap_is_dropped():
    skipped = PRICES.drop(CALENDAR[2])            # the stock didn't trade on day 2
    r = daily_returns(skipped, CALENDAR)
    assert CALENDAR[3] not in r.index             # day 1 -> day 3 spans the gap: dropped
    assert len(r) == 3                            # days 1, 4, 5 remain
    assert r[CALENDAR[4]] == pytest.approx(101 / 103 - 1)


# Test 4: rolling volatility only looks at the last N returns
def test_rolling_volatility_uses_the_last_n_returns():
    r = daily_returns(PRICES, CALENDAR)
    roll = rolling_volatility(r, days=3)
    assert len(roll) == 3                         # windows end on returns 3, 4 and 5
    assert roll.iloc[0] == pytest.approx(r.iloc[:3].std() * math.sqrt(TRADING_DAYS))
    assert roll.iloc[-1] == pytest.approx(r.iloc[-3:].std() * math.sqrt(TRADING_DAYS))


# ---------- step 1b: drawdown and beta ----------

from quant.risk import beta, drawdown

IHSG_MOVES = pd.Series([0.01, -0.015, 0.02, -0.01, -0.03], index=CALENDAR[1:])


# Test 5: drawdown of the hand example = 103 -> 95 = -7,8%, not recovered
def test_drawdown_matches_the_hand_calculation():
    dd = drawdown(PRICES)
    assert dd.depth == pytest.approx(95 / 103 - 1)          # -7,77%
    assert (dd.peak, dd.bottom) == (CALENDAR[3], CALENDAR[5])
    assert dd.recovered is None
    assert dd.current == pytest.approx(95 / 103 - 1)        # still at the bottom today


# Test 6: going back above the old peak counts as recovered, on the right day
def test_drawdown_recovery():
    prices = pd.Series([100, 120, 90, 110, 125, 118], index=CALENDAR, dtype=float)
    dd = drawdown(prices)
    assert dd.depth == pytest.approx(90 / 120 - 1)          # -25%
    assert (dd.peak, dd.bottom, dd.recovered) == (CALENDAR[1], CALENDAR[2], CALENDAR[4])
    assert dd.current == pytest.approx(118 / 125 - 1)       # -5,6% below the new high of 125


# Test 7: beta = 1,99 with the IHSG moves used by hand; the market vs itself = 1
def test_beta_matches_the_hand_calculation():
    b, corr = beta(daily_returns(PRICES, CALENDAR), IHSG_MOVES)
    assert b == pytest.approx(1.99, abs=0.01)
    assert -1 <= corr <= 1
    assert beta(IHSG_MOVES, IHSG_MOVES) == pytest.approx((1.0, 1.0))


# ---------- step 1c: risk-free rate, Sharpe and Sortino ----------

from quant.risk import load_bi_rate, risk_free_daily, sharpe, sortino

NO_RATE = pd.Series(0.0, index=CALENDAR)   # risk-free rate 0, to check the core formula


# Test 8: each day gets the BI rate in force that day; nothing before the first change
def test_risk_free_rate_in_force_on_each_day():
    changes = pd.Series({pd.Timestamp("2026-01-06"): 0.05, pd.Timestamp("2026-01-08"): 0.06})
    rf = risk_free_daily(CALENDAR, changes) * TRADING_DAYS     # back to a yearly rate
    assert pd.isna(rf.iloc[0])                                 # 5 Jan: before the first change
    assert list(rf.iloc[1:]) == pytest.approx([0.05, 0.05, 0.06, 0.06, 0.06])
    real = load_bi_rate()                                      # config/bi_rate.yaml
    assert real[pd.Timestamp("2026-12-16")] == pytest.approx(0.0625)
    assert real.index.is_monotonic_increasing


# Test 9: Sharpe of the hand example = -0,96% / 3,98% x sqrt(241) = -3,73
def test_sharpe_matches_the_hand_calculation():
    r = daily_returns(PRICES, CALENDAR)
    assert sharpe(r, NO_RATE) == pytest.approx(-3.73, abs=0.01)
    six_percent = pd.Series(0.06 / TRADING_DAYS, index=CALENDAR)
    assert sharpe(r, six_percent) == pytest.approx(-3.83, abs=0.01)   # a safe 6% makes it worse


# Test 10: Sortino counts only the down days: downside deviation 3,09% -> -4,81
def test_sortino_matches_the_hand_calculation():
    r = daily_returns(PRICES, CALENDAR)
    assert sortino(r, NO_RATE) == pytest.approx(-4.81, abs=0.01)


# ---------- quant-risk output helpers ----------

from quant.risk import num, pct, sharpe_verdict


# Test 11: numbers print Indonesian style, like docs/formulas.md
def test_indonesian_number_format():
    assert num(1198, 0) == "1.198"
    assert pct(0.268) == "26,8%"
    assert pct(0.0001, 2, sign=True) == "+0,01%"


# Test 12: the Sharpe verdict thresholds (below 0 / 0-0,5 / 0,5-1 / 1+)
def test_sharpe_verdicts():
    assert sharpe_verdict(-0.15).startswith("✗")
    assert sharpe_verdict(0.3).startswith("weak")
    assert sharpe_verdict(0.7).startswith("decent")
    assert sharpe_verdict(1.2).startswith("very good")


# ---------- step 1d: Value at Risk and Expected Shortfall ----------

from quant.risk import (es_parametric, expected_shortfall, var_historical,
                        var_monte_carlo, var_parametric)

# 100 made-up days: -5,0%, -4,9%, ..., +4,9% (sorted, so the worst are easy to see)
HUNDRED_DAYS = pd.Series([(i - 50) / 1000 for i in range(100)])


# Test 13: 5% of 100 days = the 5 worst: -5,0 -4,9 -4,8 -4,7 -4,6
def test_historical_var_and_expected_shortfall():
    assert var_historical(HUNDRED_DAYS, 0.95) == pytest.approx(0.046)        # 5th worst day
    assert expected_shortfall(HUNDRED_DAYS, 0.95) == pytest.approx(0.048)    # average of the 5
    assert var_historical(HUNDRED_DAYS, 0.99) == pytest.approx(0.050)        # 1% = the worst day
    assert expected_shortfall(HUNDRED_DAYS, 0.99) == pytest.approx(0.050)


# Test 14: bell curve: average 0, volatility 2,01% -> VaR 1,645 x 2,01% = 3,31%, ES 2,063 x 2,01% = 4,15%
def test_parametric_var_and_es():
    swings = pd.Series([0.02, -0.02] * 50)                 # std (n - 1) = 2,01%
    assert var_parametric(swings, 0.95) == pytest.approx(0.0331, abs=1e-4)
    assert es_parametric(swings, 0.95) == pytest.approx(0.0415, abs=1e-4)


# Test 15: Monte Carlo draws from the same bell curve, so it lands near the parametric answer,
# and the fixed seed makes it repeatable
def test_monte_carlo_close_to_bell_curve_and_repeatable():
    r = daily_returns(PRICES, CALENDAR)
    assert var_monte_carlo(r, 0.95) == pytest.approx(var_parametric(r, 0.95), rel=0.05)
    assert var_monte_carlo(r, 0.95) == var_monte_carlo(r, 0.95)


# Test 16: the average of the worst days can never be smaller than the cut-off
def test_expected_shortfall_at_least_var():
    for level in (0.90, 0.95, 0.99):
        assert expected_shortfall(HUNDRED_DAYS, level) >= var_historical(HUNDRED_DAYS, level)
        assert es_parametric(HUNDRED_DAYS, level) >= var_parametric(HUNDRED_DAYS, level)


# ---------- step 1f: VaR backtest (Kupiec) and tail statistics ----------

from quant.risk import backtest_var, kupiec, rolling_var, tail_stats


# Test 17: Kupiec on known numbers (1.000 test days, VaR 99% -> 10 breaches expected)
def test_kupiec_known_values():
    lr, p = kupiec(10, 1000, 0.99)
    assert lr == pytest.approx(0.0) and p == pytest.approx(1.0)      # exactly as promised
    lr, _ = kupiec(0, 1000, 0.99)
    assert lr == pytest.approx(-2 * 1000 * math.log(0.99), abs=0.01)  # 20,10: never broken = too cautious
    assert kupiec(14, 1000, 0.99)[0] < 3.841                         # 14: could be bad luck -> pass
    assert kupiec(20, 1000, 0.99)[0] > 3.841                         # 20: twice the promise -> fail


# Test 18: no peeking: day t's VaR only uses the days BEFORE t
def test_rolling_var_uses_only_the_past():
    r = pd.Series([0.01, -0.01] * 10 + [-0.50, 0.01, -0.01, 0.01],
                  index=pd.bdate_range("2026-01-05", periods=24))
    var = rolling_var(r, level=0.9, window=10)
    crash_day = r.index[20]
    assert var[crash_day] == pytest.approx(0.01)        # the crash isn't in its own VaR
    assert var[r.index[21]] == pytest.approx(0.50)      # ...but is in the next day's


# Test 19: a breach = a day whose loss is bigger than that day's VaR
def test_backtest_counts_breaches():
    r = pd.Series([0.01, -0.01] * 10 + [-0.50, 0.01, -0.01, 0.01],
                  index=pd.bdate_range("2026-01-05", periods=24))
    bt = backtest_var(r, level=0.9, window=10)
    assert bt.days == 14 and bt.breaches == 1
    assert bt.breach_dates == [r.index[20]]
    assert backtest_var(r.iloc[:5], window=10) is None     # too short to test


# Test 20: tail statistics: a symmetric series has no skew; one crash shows up beyond 4 sigma
def test_tail_stats():
    calm = pd.Series([0.01, -0.01] * 50)
    assert tail_stats(calm)["skew"] == pytest.approx(0, abs=1e-9)
    assert tail_stats(calm)["beyond_3"] == 0
    crash = pd.Series([0.01, -0.01] * 50 + [-0.20])
    t = tail_stats(crash)
    assert t["skew"] < 0 and t["kurtosis"] > 0 and t["beyond_4"] == 1
