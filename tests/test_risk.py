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
