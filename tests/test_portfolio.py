"""Checks for quant.portfolio against numbers worked out by hand (no database).

The example (docs/formulas.md, "Portfolios"): two stocks, Rp10 juta split 50/50
    stock A swings 20% a year, stock B 30%, correlation 0,5
    covariance = 0,5 x 0,20 x 0,30 = 0,03
"""

import math

import numpy as np
import pandas as pd
import pytest

from quant.portfolio import (align, constant_correlation, covariance, frontier, frontier_trap,
                             inverse_vol, ledoit_wolf, make_split,
                             min_variance, parse, portfolio_vol, risk_contributions,
                             risk_parity, to_lots, weighted_avg_vol)


def cov2(s1: float, s2: float, rho: float) -> np.ndarray:
    return np.array([[s1 * s1, rho * s1 * s2], [rho * s1 * s2, s2 * s2]])


HAND = cov2(0.20, 0.30, 0.5)
HALF = [0.5, 0.5]


# Test 1: sigma_p² = 0,25 x 0,04 + 0,25 x 0,09 + 2 x 0,25 x 0,03 = 0,0475 -> sigma_p = 21,79%
def test_portfolio_vol_matches_the_hand_calculation():
    assert portfolio_vol(HALF, HAND) == pytest.approx(math.sqrt(0.0475))
    assert portfolio_vol(HALF, HAND) == pytest.approx(0.2179, abs=0.0001)


# Test 2: diversification: 25% if they moved as one, 21,79% really -> 12,8% saved
def test_weighted_average_and_saving():
    avg = weighted_avg_vol(HALF, HAND)
    assert avg == pytest.approx(0.25)
    assert 1 - portfolio_vol(HALF, HAND) / avg == pytest.approx(0.128, abs=0.001)


# Test 3: correlation 1 = no saving at all; correlation 0 with equal swings = sigma / sqrt(2)
def test_extreme_correlations():
    lockstep = cov2(0.20, 0.30, 1.0)
    assert portfolio_vol(HALF, lockstep) == pytest.approx(weighted_avg_vol(HALF, lockstep))
    assert portfolio_vol(HALF, cov2(0.20, 0.20, 0.0)) == pytest.approx(0.20 / math.sqrt(2))


# Test 4: risk contributions: Σw = (0,035, 0,06); w x Σw / sigma_p = (8,03%, 13,77%)
#         they add up to sigma_p; B is 50% of the money but 63% of the risk
def test_risk_contributions():
    rc = risk_contributions(HALF, HAND)
    assert rc.sum() == pytest.approx(portfolio_vol(HALF, HAND))
    assert rc == pytest.approx([0.0803, 0.1377], abs=0.0001)
    assert rc / rc.sum() == pytest.approx([0.368, 0.632], abs=0.001)


# Test 5: whole lots, never more than the budget
#   Rp1 juta in one stock at Rp3.000: a lot is Rp300.000 -> 3 lots, Rp100.000 cash
#   Rp10 juta in 5 stocks: round down, then add lots to whoever is furthest short
def test_to_lots():
    lots, cash = to_lots([1.0], [3000], budget=1_000_000)
    assert list(lots) == [3] and cash == pytest.approx(100_000)

    prices = [5700, 2880, 2140, 5525, 2320]
    lots, cash = to_lots([0.2] * 5, prices, budget=10_000_000)
    spent = sum(n * p * 100 for n, p in zip(lots, prices))
    assert cash >= 0 and spent + cash == pytest.approx(10_000_000)
    for n, p in zip(lots, prices):   # each stock within one lot of its Rp2 juta target
        assert abs(n * p * 100 - 2_000_000) < p * 100
    assert list(lots) == [4, 6, 9, 4, 8] and cash == pytest.approx(0)   # worked out in docs/formulas.md


# Test 6: only days where EVERY stock has a return are kept
def test_align_keeps_common_days():
    d = pd.bdate_range("2026-01-05", periods=4)
    a = pd.Series([0.01, 0.02, 0.03, 0.04], index=d)
    b = pd.Series([0.05, 0.06], index=d[[1, 3]])      # missing two days
    table = align({"A": a, "B": b})
    assert list(table.index) == [d[1], d[3]]
    assert list(table.columns) == ["A", "B"]


# Test 7: the command's arguments
def test_parse():
    assert parse([]) == ([], None, 5, False)
    assert parse(["bbca.jk", "ADRO", "--weights", "70,30", "--years", "10"]) == \
        (["BBCA", "ADRO"], [70.0, 30.0], 10, False)
    assert parse(["BBCA", "--frontier", "ADRO"]) == (["BBCA", "ADRO"], None, 5, True)
    for bad in (["BBCA", "BBRI", "--weights", "50,40"],      # doesn't add up to 100
                ["BBCA", "BBRI", "--weights", "100"],        # one weight for two codes
                ["BBCA", "BBRI", "--years", "0"],
                ["BBCA", "BBRI", "--weights", "x,y"],
                ["BBCA", "BBRI", "--weights"]):
        with pytest.raises(ValueError):
            parse(bad)


# Test 7b: one word is a saved list; its weights are counted once we know what's in it
def test_command_with_a_list(monkeypatch, capsys):
    import quant.portfolio as qp
    from quant import lists

    seen = []
    monkeypatch.setattr(lists, "resolve", lambda words: ["BBCA", "BBRI", "ASII"] if words == ["BANK"] else words)
    monkeypatch.setattr(qp, "analyze", lambda codes, weights, years: seen.append((codes, weights)))
    monkeypatch.setattr(qp, "print_report", lambda r: None)
    assert qp.main(["bank", "--weights", "50,30,20"]) == 0
    assert seen == [(["BBCA", "BBRI", "ASII"], [50.0, 30.0, 20.0])]
    assert qp.main(["bank", "--weights", "50,50"]) == 1
    assert "2 weights for 3 stocks" in capsys.readouterr().err


# ---------- 2b: ways to split ----------

# Test 8: inverse volatility by hand: swings 20% and 40%
#   calmness 1/0,20 = 5 and 1/0,40 = 2,5, total 7,5 -> weights 5/7,5 = 2/3 and 2,5/7,5 = 1/3
#   each then shakes the portfolio the same on its own: 2/3 x 20% = 1/3 x 40% = 13,3%
def test_inverse_vol_by_hand():
    w = inverse_vol(cov2(0.20, 0.40, 0.3))
    assert w == pytest.approx([2 / 3, 1 / 3])
    assert w[0] * 0.20 == pytest.approx(w[1] * 0.40)


# Test 9: equal swings -> equal weights; the weights always add up to 1, none negative
#   (5 stocks with the real swings of BBCA BBRI TLKM ASII ADRO -> 23,6 21,4 19,3 20,7 15,0%)
def test_inverse_vol_real_swings():
    assert inverse_vol(cov2(0.30, 0.30, 0.5)) == pytest.approx([0.5, 0.5])
    vols = np.array([0.268, 0.296, 0.329, 0.306, 0.421])
    w = inverse_vol(np.diag(vols ** 2))
    assert w.sum() == pytest.approx(1) and (w > 0).all()
    assert w == pytest.approx([0.236, 0.214, 0.193, 0.207, 0.150], abs=0.001)


# Test 10: with 2 stocks, inverse volatility splits the RISK exactly 50/50
#   (whatever the correlation: both stocks have the same w x sigma)
def test_two_stocks_inverse_vol_equal_risk():
    sp = make_split("inverse volatility", inverse_vol(HAND), HAND)
    assert sp.risk_share == pytest.approx([0.5, 0.5])
    assert sp.vol == pytest.approx(portfolio_vol(sp.weights, HAND))


# Test 11: risk parity, "twins and a loner": 3 stocks, each swinging 20%
#   A and B move together (correlation 0,8), C is unrelated (0)
#   equal / inverse vol: 1/3 each, but the risk is 39% / 39% / 22%
#   risk parity: A, B get a and C gets c with 1,8 x a² = c² -> c = √1,8 x a
#                2a + 1,342a = 1 -> a = 29,9%, c = 40,2%; risk 1/3 each
TWINS = 0.04 * np.array([[1, 0.8, 0], [0.8, 1, 0], [0, 0, 1]])


def test_risk_parity_twins_and_a_loner():
    eq = make_split("equal", np.full(3, 1 / 3), TWINS)
    assert eq.risk_share == pytest.approx([0.391, 0.391, 0.217], abs=0.001)
    assert inverse_vol(TWINS) == pytest.approx(np.full(3, 1 / 3))    # can't see the twins

    w = risk_parity(TWINS)
    assert w == pytest.approx([0.299, 0.299, 0.402], abs=0.001)
    rp = make_split("risk parity", w, TWINS)
    assert rp.risk_share == pytest.approx(np.full(3, 1 / 3), abs=1e-4)
    assert rp.vol < eq.vol                                            # 13,9% vs 14,3%


# Test 12: with 2 stocks, risk parity = inverse volatility (both give 50/50 risk)
def test_risk_parity_two_stocks():
    assert risk_parity(HAND) == pytest.approx(inverse_vol(HAND), abs=1e-4)


REAL_VOLS = np.array([0.268, 0.296, 0.329, 0.306, 0.421])
REAL_CORR = np.array([[1, .60, .41, .40, .21], [.60, 1, .38, .39, .23], [.41, .38, 1, .31, .17],
                      [.40, .39, .31, 1, .21], [.21, .23, .17, .21, 1]])
REAL = REAL_CORR * np.outer(REAL_VOLS, REAL_VOLS)


# Test 13: always positive weights that add up to 1, and equal risk shares
#   (a 5-stock matrix built from the real swings and correlations of BBCA BBRI TLKM ASII ADRO)
def test_risk_parity_real_shape():
    cov = REAL
    w = risk_parity(cov)
    assert w.sum() == pytest.approx(1) and (w > 0).all()
    share = risk_contributions(w, cov) / portfolio_vol(w, cov)
    assert share == pytest.approx(np.full(5, 0.2), abs=1e-4)
    assert w == pytest.approx([0.217, 0.198, 0.198, 0.210, 0.178], abs=0.002)


# Test 14: two unrelated stocks swinging 20% and 40%
#   w_A = (σ_B² − ρσ_Aσ_B) / (σ_A² + σ_B² − 2ρσ_Aσ_B) = 0,16 / (0,04 + 0,16) = 80%
#   mix swings √(0,64 x 0,04 + 0,04 x 0,16) = 17,9%: calmer than A alone (20%)
def test_min_variance_by_hand():
    cov = cov2(0.20, 0.40, 0)
    w = min_variance(cov)
    assert w == pytest.approx([0.8, 0.2], abs=1e-4)
    assert portfolio_vol(w, cov) == pytest.approx(0.1789, abs=1e-4)


# Test 15: near-twins (ρ 0,9) swinging 20% and 30%
#   the plain formula says 0,036 / 0,022 = 164% A and −64% B (short-selling B)
#   with no shorting allowed, the calmest allowed split is all in A
def test_min_variance_never_shorts():
    cov = cov2(0.20, 0.30, 0.9)
    plain = np.linalg.solve(cov, np.ones(2))
    assert plain / plain.sum() == pytest.approx([1.636, -0.636], abs=0.001)

    assert min_variance(cov) == pytest.approx([1, 0], abs=1e-4)
    assert min_variance(cov / 241) == pytest.approx([1, 0], abs=1e-4)   # daily-sized numbers too


# Test 16: on the real shape, no other split swings less, and at the minimum
#   each stock's risk share equals its money share
def test_min_variance_is_the_calmest():
    w = min_variance(REAL)
    assert w == pytest.approx([0.305, 0.151, 0.176, 0.232, 0.136], abs=0.003)
    vol = portfolio_vol(w, REAL)
    for other in (np.full(5, 0.2), inverse_vol(REAL), risk_parity(REAL)):
        assert vol <= portfolio_vol(other, REAL)
    assert risk_contributions(w, REAL) / vol == pytest.approx(w, abs=0.002)


# Test 17: weights are never negative and add up to 1, even when the plain formula
#   would short (two bank-like twins plus a loner)
def test_min_variance_weights_are_valid():
    corr = np.array([[1, .95, .2], [.95, 1, .2], [.2, .2, 1]])
    cov = corr * np.outer([0.25, 0.30, 0.40], [0.25, 0.30, 0.40])
    plain = np.linalg.solve(cov, np.ones(3))
    assert (plain / plain.sum()).min() < 0                     # the formula wants to short one
    w = min_variance(cov)
    assert w.sum() == pytest.approx(1) and (w >= 0).all()
    assert w[1] == pytest.approx(0, abs=1e-4)                  # the bumpier twin is dropped


# Test 17c: a maximum per stock. Three independent stocks swinging 10%, 20%, 20%:
#   free: 1/0,01 : 1/0,04 : 1/0,04 = 100 : 25 : 25 -> 66,7 / 16,7 / 16,7%
#   at most 50%: A stops at 50%, the twins share the rest -> 50 / 25 / 25%
def test_min_variance_with_a_maximum():
    cov = np.diag([0.01, 0.04, 0.04])
    assert min_variance(cov) == pytest.approx([2 / 3, 1 / 6, 1 / 6], abs=1e-4)
    assert min_variance(cov, cap=0.5) == pytest.approx([0.5, 0.25, 0.25], abs=1e-4)
    # a maximum that can't add up to 100% (3 x 20%) becomes the equal split
    assert min_variance(cov, cap=0.2) == pytest.approx([1 / 3] * 3, abs=1e-6)


# Test 17d: the simple picture: own swings stay, every pair gets the average
#   correlation (0,8 + 0,2 + 0,2) / 3 = 0,4 -> covariance A,B = 0,4 x 0,2 x 0,3 = 0,024
def test_constant_correlation():
    vol = np.array([0.2, 0.3, 0.4])
    corr = np.array([[1, .8, .2], [.8, 1, .2], [.2, .2, 1]])
    simple = constant_correlation(corr * np.outer(vol, vol))
    assert np.sqrt(np.diag(simple)) == pytest.approx(vol)
    assert simple[0, 1] == pytest.approx(0.024)
    assert (simple / np.outer(vol, vol))[np.triu_indices(3, 1)] == pytest.approx([0.4] * 3)


def fake_returns(corr, vol, days, seed) -> pd.DataFrame:
    true = np.asarray(corr) * np.outer(vol, vol)
    return pd.DataFrame(np.random.default_rng(seed).multivariate_normal(np.zeros(len(vol)), true, days))


# Test 17e: the pull, against the paper's formula written out one pair at a time
def test_ledoit_wolf_matches_the_paper():
    r = fake_returns([[1, .7, .1], [.7, 1, .3], [.1, .3, 1]], [.01, .02, .03], 60, seed=1)
    x = (r - r.mean()).to_numpy()
    days, n = x.shape
    s = [[sum(x[t, i] * x[t, j] for t in range(days)) / days for j in range(n)] for i in range(n)]
    c = [[s[i][j] / math.sqrt(s[i][i] * s[j][j]) for j in range(n)] for i in range(n)]
    avg = (c[0][1] + c[0][2] + c[1][2]) / 3
    pi = rho = gamma = 0.0
    for i in range(n):
        for j in range(n):
            jump = [x[t, i] * x[t, j] - s[i][j] for t in range(days)]
            pij = sum(v * v for v in jump) / days
            pi += pij
            if i == j:
                rho += pij
                continue
            ti = sum((x[t, i] ** 2 - s[i][i]) * jump[t] for t in range(days)) / days
            tj = sum((x[t, j] ** 2 - s[j][j]) * jump[t] for t in range(days)) / days
            rho += avg / 2 * (math.sqrt(s[j][j] / s[i][i]) * ti + math.sqrt(s[i][i] / s[j][j]) * tj)
            gamma += (avg * math.sqrt(s[i][i] * s[j][j]) - s[i][j]) ** 2
    cov, pull = ledoit_wolf(r)
    assert 0 < pull < 1 and pull == pytest.approx((pi - rho) / gamma / days)
    # own swings unchanged, every pair moved toward the average
    measured = covariance(r)
    assert np.diag(cov) == pytest.approx(np.diag(measured))
    assert cov.to_numpy() == pytest.approx(
        (1 - pull) * measured.to_numpy() + pull * constant_correlation(measured))


# Test 17f: what it's for: with 30 stocks and only 60 days, the shrunk covariance is
#   closer to the truth than the measured one; with far more days it's pulled less
def test_ledoit_wolf_is_closer_to_the_truth():
    n = 30
    vol = np.linspace(0.01, 0.03, n)
    corr = np.full((n, n), 0.3) + 0.7 * np.eye(n)
    corr[:10, :10] += 0.2 * (1 - np.eye(10))                   # ten "banks" are closer
    true = corr * np.outer(vol, vol) * 241
    for seed in range(5):
        r = fake_returns(corr, vol, 60, seed)
        cov, pull = ledoit_wolf(r)
        assert np.linalg.norm(cov - true) < np.linalg.norm(covariance(r) - true)
        assert ledoit_wolf(fake_returns(corr, vol, 3000, seed))[1] < pull


# Test 17b: a stock that moves AGAINST the rest starts with a negative risk share;
#   the loop still ends with equal shares (it used to give NaN)
def test_risk_parity_with_a_stock_that_moves_against_the_rest():
    corr = np.array([[1, .8, .8, -.6], [.8, 1, .8, -.6], [.8, .8, 1, -.6], [-.6, -.6, -.6, 1]])
    cov = 0.09 * corr
    assert risk_contributions(np.full(4, 0.25), cov)[3] < 0
    w = risk_parity(cov)
    share = risk_contributions(w, cov) / portfolio_vol(w, cov)
    assert share == pytest.approx(np.full(4, 0.25), abs=1e-3) and (w > 0).all()


# ---------- 2b piece 4: efficient frontier ----------

# past returns per year for the REAL shape: BBCA 2%, BBRI 4%, TLKM −2%, ASII 12%, ADRO 34%
REAL_MU = np.array([0.019, 0.044, -0.019, 0.124, 0.337])


# Test 18: the left tip is the minimum-variance split, the top tip is all money in
#   the best past stock (ADRO), and nothing on the curve is shorted
def test_frontier_tips():
    curve = frontier(REAL, REAL_MU)
    assert curve[0].weights == pytest.approx(min_variance(REAL))
    assert curve[-1].weights == pytest.approx([0, 0, 0, 0, 1], abs=1e-3)
    assert curve[-1].ret == pytest.approx(0.337, abs=1e-4)
    for p in curve:
        assert p.weights.sum() == pytest.approx(1) and (p.weights >= 0).all()


# Test 19: along the curve, more return always costs more swing, and each point
#   is the calmest way to reach its return (no other split beats it)
def test_frontier_return_costs_swing():
    curve = frontier(REAL, REAL_MU)
    rets, vols = [p.ret for p in curve], [p.vol for p in curve]
    assert rets == sorted(rets) and vols == sorted(vols)
    eq = np.full(5, 0.2)
    same_return = min(curve, key=lambda p: abs(p.ret - eq @ REAL_MU))
    assert same_return.vol <= portfolio_vol(eq, REAL) + 0.002     # equal sits below the curve


# Test 20: if the calmest split already earns the most, the curve is a single point
#   (near-twins: minimum-variance is 100% A, and A also has the better past return)
def test_frontier_single_point():
    curve = frontier(cov2(0.20, 0.30, 0.9), [0.10, 0.05])
    assert len(curve) == 1
    assert curve[0].weights == pytest.approx([1, 0], abs=1e-4)


# Test 21: the trap. A wins in the first half and loses in the second; B the other way.
#   The curve built on the first half promises a lot and gets much less.
def test_frontier_trap():
    rng = np.random.default_rng(7)
    days = pd.bdate_range("2020-01-01", periods=600)
    noise = rng.normal(0, 0.01, (600, 2))
    drift = np.where(np.arange(600)[:, None] < 300, [0.002, -0.001], [-0.002, 0.001])
    returns = pd.DataFrame(noise + drift, index=days, columns=["A", "B"])
    trap = frontier_trap(returns)
    top = next(r for r in trap.rows if r.name == "top of the curve")
    assert top.weights == pytest.approx([1, 0], abs=1e-3)          # all in last half's winner
    assert top.promised_ret > 0.2 and top.got_ret < -0.2            # promised big, lost big
    assert trap.rows[-1].name == "equal"

    assert frontier_trap(returns.iloc[:400]) is None                # halves under a year
