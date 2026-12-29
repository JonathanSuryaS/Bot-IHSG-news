"""Tests for the walk-forward backtest (Phase 2c). Made-up prices, no database."""

from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest

import quant.rebalance as rb
from quant.rebalance import (LOOKBACK, METHODS, Run, by_year, equal, month_ends, per_year, run,
                             trade, trading)

DAYS = pd.bdate_range("2020-01-01", periods=400)


def flat(codes=("A", "B"), days=DAYS) -> pd.DataFrame:
    """Every stock at Rp1.000 every day."""
    return pd.DataFrame(1000.0, index=days, columns=list(codes))


@pytest.fixture
def flat_ok(monkeypatch):
    """Flat prices make the sums easy to do by hand; the stuck-price rule would reject them."""
    monkeypatch.setattr(rb, "MIN_MOVING", 0)


def wiggly(n=4, days=DAYS, seed=5) -> pd.DataFrame:
    """Made-up prices that move every day, each stock bumpier than the one before."""
    rng = np.random.default_rng(seed)
    moves = rng.normal(0, 1, (len(days), n)) * np.linspace(0.01, 0.03, n)
    return pd.DataFrame(1000 * np.exp(moves.cumsum(axis=0)), index=days, columns=list("ABCDEFGH")[:n])


def first_choice_index(days=DAYS) -> int:
    """Position of the first month-end with a full year behind it."""
    ends = set(month_ends(days))
    return next(i for i in range(LOOKBACK, len(days)) if days[i] in ends)


# Test 1: the last trading day of each month
def test_month_ends():
    days = pd.DatetimeIndex(["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-28", "2024-03-01"])
    assert list(month_ends(days)) == list(pd.DatetimeIndex(["2024-01-31", "2024-02-28", "2024-03-01"]))


# Test 2: drift by hand. Rp10 juta split 50/50, then A rises 10%:
#   A Rp5 juta -> Rp5,5 juta, B stays Rp5 juta, total Rp10,5 juta
#   weights drift to 5,5 / 10,5 = 52,4% and 5 / 10,5 = 47,6%
#   at the next month-end it's split 50/50 again: Rp5,25 juta each
def test_drift_and_rebalance_by_hand(flat_ok):
    prices = flat()
    i = first_choice_index()
    prices.iloc[i + 3:, 0] = 1100.0                   # A +10%, three days into the month
    r = run(prices)
    assert r.value.iloc[0] == pytest.approx(10_000_000)
    assert r.value.loc[DAYS[i + 3]] == pytest.approx(10_500_000)
    second = r.choices[1]
    assert second.before.to_dict() == pytest.approx({"A": 5.5 / 10.5, "B": 5 / 10.5})
    assert second.weights.to_dict() == pytest.approx({"A": 0.5, "B": 0.5})


# Test 3: no look-ahead. Scramble every price after a cutoff: the choices made
#   before the cutoff, and the money up to it, must not change at all.
def test_no_look_ahead():
    rng = np.random.default_rng(3)
    prices = pd.DataFrame(1000 * np.exp(np.cumsum(rng.normal(0, 0.02, (400, 3)), axis=0)),
                          index=DAYS, columns=["A", "B", "C"])

    def calm_first(window):                        # a rule that really uses the data
        w = 1 / window.std()
        return w / w.sum()

    before = run(prices, calm_first)
    cutoff = before.choices[2].date
    changed = prices.copy()
    changed.loc[changed.index > cutoff] *= rng.uniform(0.5, 2, (int((DAYS > cutoff).sum()), 3))
    after = run(changed, calm_first)

    for a, b in zip(before.choices[:3], after.choices[:3]):
        assert a.date == b.date
        pd.testing.assert_series_equal(a.weights, b.weights)
    pd.testing.assert_series_equal(before.value.loc[:cutoff], after.value.loc[:cutoff])
    assert not before.value.equals(after.value)       # the future did change


# Test 4: a new listing is used only once it has (almost) a year of prices
def test_new_listing_waits_a_year(flat_ok):
    prices = flat(("A", "B", "C"))
    listed = 100
    prices.iloc[:listed, 2] = np.nan                 # C starts trading on day 100
    r = run(prices)
    for c in r.choices:
        i = DAYS.get_loc(c.date)
        has_c = "C" in c.weights.index
        assert has_c == (i - listed >= 0.9 * LOOKBACK)
    assert "C" not in r.choices[0].weights.index
    assert "C" in r.choices[-1].weights.index
    assert r.choices[-1].date < DAYS[-1]             # no trade on the last day: nothing follows it


# Test 5: a suspension doesn't hide a loss. B stops trading for 5 days and
#   comes back 20% lower: you lose Rp1 juta of your Rp5 juta in B.
def test_suspension_loss_counts(flat_ok):
    prices = flat()
    i = first_choice_index()
    prices.iloc[i + 2: i + 7, 1] = np.nan            # suspended
    prices.iloc[i + 7:, 1] = 800.0                   # back 20% lower
    r = run(prices)
    assert r.value.loc[DAYS[i + 7]] == pytest.approx(9_000_000)


# Test 6: equal = 1 / N
def test_equal():
    w = equal(pd.DataFrame(columns=["A", "B", "C", "D"]))
    assert w.to_dict() == {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25}


# Test 7: per year by hand. Rp10 juta -> Rp12,1 juta in 2 years (482 trading days):
#   (12,1 / 10) ^ (1/2) - 1 = 10% per year
def test_per_year():
    v = pd.Series(np.linspace(10, 12.1, 483), index=pd.bdate_range("2020-01-01", periods=483))
    assert per_year(v) == pytest.approx(0.10)


# Test 8: a year that only holds the starting day is left out of BY YEAR
def test_by_year_skips_a_one_day_year():
    idx = pd.DatetimeIndex(["2017-12-29", "2018-06-29", "2018-12-28", "2019-12-30"])
    r = Run("x", pd.Series([10.0, 11.0, 12.0, 9.0], index=idx), [])
    yearly = by_year(r)
    assert list(yearly.index) == [2018, 2019]
    assert yearly.to_list() == pytest.approx([0.2, -0.25])


# ---------- piece 2: four methods and trading fees ----------

# Test 9: fees by hand. A has Rp5,5 juta and B Rp5 juta, back to 50/50:
#   sell about Rp250.000 of A x 0,25% = Rp625, buy about Rp250.000 of B x 0,15% = Rp375
#   = Rp1.000. The fee itself leaves the pot, so each ends with (10,5 juta - fee) / 2.
def test_fees_by_hand():
    held, fee = trade(np.array([5_500_000.0, 5_000_000.0]), 0, np.array([0.5, 0.5]), 0.0015, 0.0025)
    assert fee == pytest.approx(1000, abs=1)
    assert held == pytest.approx([(10_500_000 - fee) / 2] * 2)
    # nothing to change, nothing to pay
    assert trade(np.array([5e6, 5e6]), 0, np.array([0.5, 0.5]), 0.0015, 0.0025)[1] == 0


# Test 10: prices that never move: one purchase (about Rp10 juta x 0,15% = Rp15.000),
#   then every rebalance is free because nothing drifted
def test_only_the_first_purchase_costs(flat_ok):
    r = run(flat(), buy_fee=0.0015, sell_fee=0.0025)
    assert r.choices[0].fee == pytest.approx(15_000, rel=0.002)
    assert sum(c.fee for c in r.choices[1:]) == pytest.approx(0, abs=0.01)
    assert r.value.iloc[-1] == pytest.approx(10_000_000 - r.choices[0].fee)


# Test 11: fees and turnover. Money with fees = money without fees x product of (1 - fee share)
def test_fees_explain_the_whole_gap():
    prices = wiggly()
    free = run(prices, METHODS["minimum-variance"])
    paid = run(prices, METHODS["minimum-variance"], buy_fee=0.0015, sell_fee=0.0025)
    kept = np.prod([1 - c.fee_share for c in paid.choices])
    assert paid.value.iloc[-1] == pytest.approx(free.value.iloc[-1] * kept)
    assert trading(paid).drag > 0 and trading(free).drag == 0


# Test 12: turnover by hand: 52,4% / 47,6% back to 50/50 moves 2,4% of the money
def test_turnover(flat_ok):
    prices = flat()
    prices.iloc[first_choice_index() + 3:, 0] = 1100.0
    assert run(prices).choices[1].turnover == pytest.approx(5.5 / 10.5 - 0.5)


# Test 13: every method gives valid weights each month, and the calmer stock gets more
def test_methods_give_valid_weights():
    for name, rule in METHODS.items():
        for c in run(wiggly(8), rule, name).choices:
            assert c.weights.sum() == pytest.approx(1) and (c.weights >= 0).all(), name
            if name != "equal":
                assert c.weights["A"] > c.weights["H"], name


# Test 13b: the maximum holds at every rebalance, where plain minimum-variance breaks it
def test_maximum_per_stock():
    top = {name: max(c.weights.max() for c in run(wiggly(8), METHODS[name]).choices)
           for name in ("minimum-variance", "min-var, max 20%")}
    assert top["minimum-variance"] > 0.25
    assert top["min-var, max 20%"] == pytest.approx(0.20, abs=1e-6)


# Test 14: a stock stuck at one price is never bought, though its swing of 0 looks calm
def test_stuck_price_is_left_out():
    prices = wiggly()
    prices["D"] = 50.0
    for c in run(prices, METHODS["inverse volatility"]).choices:
        assert "D" not in c.weights.index


# Test 15: the command: --without leaves stocks out, bad input is refused
def test_command_without(monkeypatch, capsys, tmp_path):
    prices = wiggly()
    monkeypatch.setattr(rb, "load_all", lambda: (prices, prices["A"].rename("IHSG")))
    monkeypatch.setattr("quant.DATA_DIR", tmp_path)
    assert rb.main(["--without", "d"]) == 0
    out = capsys.readouterr().out
    assert "LEFT OUT: D" in out and "3 at the start → 3 at the end" in out
    assert "min-var, max 20%" in out and "min-var, shrunk" in out
    assert "with 3 stocks, 'max 20%' has no room" in out
    assert "minimum-variance" in out and (tmp_path / "rebalance-without.png").exists()
    assert rb.main(["--without", "NOPE"]) == 1
    for bad in (["--without"], ["--oops"], ["A", "--without", ","]):
        assert rb.main(bad) == 2


# Test 16: the command with your own stocks, or one word for a saved list
def test_command_own_stocks(monkeypatch, capsys, tmp_path):
    prices = wiggly()
    monkeypatch.setattr(rb, "load_all", lambda: (prices, prices["A"].rename("IHSG")))
    monkeypatch.setattr("quant.DATA_DIR", tmp_path)
    monkeypatch.setattr("quant.lists.read", lambda conn, name: {"mine": ["B", "D", "A"]}[name])
    monkeypatch.setattr("quant.db.connect", lambda: nullcontext())
    assert rb.main(["b", "C"]) == 0
    out = capsys.readouterr().out
    assert "ONLY: B, C\n" in out and "2 at the start → 2 at the end" in out
    assert "hindsight" in out and "survivorship" not in out
    assert (tmp_path / "rebalance-chosen.png").exists()
    assert rb.main(["mine", "--without", "D"]) == 0
    assert "ONLY: B, A\nLEFT OUT: D" in capsys.readouterr().out
    assert rb.main(["A", "NOPE"]) == 1 and "NOPE" in capsys.readouterr().err
    assert rb.main(["A", "B", "--without", "B"]) == 1


# Test 17: the chart starts at the first day and ends at the last price
def test_chart_ends_at_the_last_price(monkeypatch, tmp_path):
    import matplotlib.dates as md
    import matplotlib.pyplot as plt

    seen = []
    monkeypatch.setattr(plt, "close", lambda fig: seen.append(fig.axes[0].get_xlim()))
    r = run(wiggly())
    rb.draw([r], tmp_path / "c.png")
    assert seen == [tuple(md.date2num(r.value.index[[0, -1]]))]
