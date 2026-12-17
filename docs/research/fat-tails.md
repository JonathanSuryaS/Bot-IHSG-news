# How fat are IDX tails?

Phase 1 research note ([plan.md](../plan.md)), 17 Dec 2026. Formulas with worked examples:
[formulas.md](../formulas.md). Progress: [progress.md](../progress.md).

**Question:** do IDX daily returns follow a bell curve (normal distribution), as many risk
formulas assume? And does our Value at Risk keep its promise?

**Data:** IHSG and 5 large stocks (BBCA, BBRI, TLKM, ASII, ADRO), daily adjusted prices from
`prices_clean`, last 5 and 10 years (to 16 Dec 2026). A return only counts between two
consecutive IHSG trading days.

## Short answer

1. **No, the tails are much fatter than a bell curve.** Days beyond 4 standard deviations
   should happen about once in 65 years; IHSG had **20 in 10 years**. Its worst day was 10,5
   standard deviations.
2. **A bell-curve VaR fails.** For IHSG over 10 years it was broken **68 times instead of ~22**.
3. **Even a VaR from real history fails over 10 years** (39 instead of ~22), because the
   breaches **cluster**: a VaR learned in a calm year is too low when the next storm comes.
4. **Rescaling history to today's volatility fixes it** (filtered historical simulation):
   it passes for IHSG and 4 of the 5 stocks.

**Plan check:** "Done when the VaR backtest passes for IHSG, or you can explain why it fails."
The 1-year history VaR passes for IHSG over 5 years (just: LR 3,63) and fails over 10 years;
section 3 explains why, and section 4 shows a version that passes.

---

## 1. The shape: real days vs a bell curve

`uv run quant-tails` and `uv run quant-tails 10`. Bell curve = what a normal distribution
with the same average and volatility would predict.

**Last 10 years** (~2.400 days):

| | Vol / yr | Skew | Kurtosis | Days > 3σ (real / bell) | Days > 4σ (real / bell) | Worst day | ES 99% real ÷ bell |
|---|---|---|---|---|---|---|---|
| IHSG | 17,1% | −0,71 | 13,5 | 41 / 6,5 | **20 / 0,2** | −10,5σ | **1,67×** |
| BBCA | 25,6% | 0,36 | 10,4 | 31 / 6,5 | 13 / 0,2 | −9,0σ | 1,39× |
| BBRI | 31,7% | 0,44 | 7,4 | 34 / 6,5 | 9 / 0,2 | −7,3σ | 1,30× |
| TLKM | 31,4% | 0,31 | 7,5 | 33 / 6,5 | 11 / 0,2 | −7,3σ | 1,33× |
| ASII | 31,6% | 0,30 | 4,3 | 34 / 6,5 | 13 / 0,2 | −6,1σ | 1,31× |
| ADRO | 43,0% | 0,35 | 6,7 | 24 / 6,5 | 13 / 0,2 | −8,9σ | 1,20× |

**Last 5 years** (1.198 days):

| | Vol / yr | Skew | Kurtosis | Days > 3σ | Days > 4σ | Worst day | ES 99% ÷ bell |
|---|---|---|---|---|---|---|---|
| IHSG | 17,9% | **−1,33** | **14,6** | 22 / 3,2 | 7 / 0,1 | −10,0σ | **1,75×** |
| BBCA | 26,8% | −0,30 | 7,4 | 16 / 3,2 | 6 / 0,1 | −8,6σ | 1,50× |
| BBRI | 29,6% | −0,15 | 5,5 | 14 / 3,2 | 5 / 0,1 | −7,8σ | 1,38× |
| TLKM | 32,9% | −0,00 | 9,2 | 15 / 3,2 | 6 / 0,1 | −7,0σ | 1,46× |
| ASII | 30,6% | 0,35 | 5,7 | 17 / 3,2 | 10 / 0,1 | −6,3σ | 1,36× |
| ADRO | 42,0% | 0,31 | 11,0 | 13 / 3,2 | 8 / 0,1 | −9,2σ | 1,25× |

**Findings:**

- **Every series is fat-tailed.** Kurtosis 4–15 (a bell curve: 0). Days beyond 3σ: 4–7× more
  than a bell curve predicts; beyond 4σ: roughly 50–100× more.
- **The index is the most extreme.** IHSG has the highest kurtosis and the clearly negative
  skew (−0,71 over 10 years, −1,33 over 5): its extreme days are mostly **crashes**. Single
  stocks have skew near 0 or positive: they also have big up days (good news on one company),
  while the index's big days are market-wide panics.
- **The worst crashes are 1,2–1,75× worse than a bell curve says** (Expected Shortfall 99%),
  again most of all for IHSG.

---

## 2. Does the VaR keep its promise? (backtest)

Each day, VaR 99% is computed **only from the 241 trading days before it**, then we check if
that day's loss was bigger (a breach). The promise: breaches on ~1% of days. Kupiec test:
fail if LR > 3,84 (too far from 1% to be bad luck). Worked example in
[formulas.md](../formulas.md#var-backtest-and-the-kupiec-test).

| VaR 99% | 5 years: history | 5 years: bell curve | 10 years: history | 10 years: bell curve |
|---|---|---|---|---|
| IHSG | 16 / 9,6 ✓ | 33 / 9,6 ✗ | 39 / 21,7 ✗ | **68 / 21,7 ✗** |
| BBCA | 18 / 9,6 ✗ | 17 / 9,6 ✗ | 36 / 21,5 ✗ | 41 / 21,5 ✗ |
| BBRI | 17 / 9,6 ✗ | 18 / 9,6 ✗ | 38 / 21,6 ✗ | 45 / 21,6 ✗ |
| TLKM | 14 / 9,6 ✓ | 22 / 9,6 ✗ | 33 / 21,5 ✗ | 44 / 21,5 ✗ |
| ASII | 18 / 9,6 ✗ | 12 / 9,6 ✓ | 35 / 21,5 ✗ | 33 / 21,5 ✗ |
| ADRO | 9 / 9,6 ✓ | 10 / 9,6 ✓ | 25 / 21,5 ✓ | 22 / 21,5 ✓ |

(breaches / expected; ✓ pass, ✗ fail)

- **The bell curve fails almost everywhere,** worst for IHSG (3× too many breaches): it can't
  see fat tails.
- **History does better but still fails over 10 years** for 5 of 6. Always "too many", never
  "too few": the VaR was too **low**, the dangerous direction.
- **ADRO passes everything.** It's the most volatile stock, so its VaR line is already wide,
  and it follows its own cycle (coal prices) more than market-wide panics (correlation with
  IHSG only 0,37).

---

## 3. Why history fails: volatility clustering

**Breaches don't arrive evenly; they come in bunches.** History-VaR breaches per year
(10 years):

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|
| IHSG | **9** | 1 | **9** | 1 | 3 | 3 | 6 | 4 | 3 |
| BBCA | 6 | 0 | 8 | 1 | 3 | 0 | 5 | 3 | **10** |
| BBRI | **10** | 0 | **10** | 0 | 1 | 2 | 6 | 3 | 6 |

(~2–3 a year expected.) The bunches are the stress years: 2018 (emerging-market sell-off),
2020 (COVID crash), 2024 and 2026 (the October 2026 crash).

**Big days follow big days.** Correlation of each day with the day before (10 years):

| | Size of the move (│return│) | Direction of the move (return) |
|---|---|---|
| IHSG | **0,27** | 0,04 |
| BBCA | 0,22 | −0,06 |
| BBRI | 0,25 | −0,00 |
| TLKM | 0,23 | −0,03 |
| ASII | 0,17 | −0,09 |
| ADRO | 0,15 | −0,05 |

The **direction** of tomorrow can't be predicted from today (≈ 0), but the **size** can (0,15–0,27):
after a wild day, another wild day is more likely, in either direction. That's **volatility
clustering**: calm periods and storm periods.

**Why that breaks a 1-year history VaR:** after a calm year, the past 241 days contain few bad
days, so the VaR line sits low. Then a storm starts, and for weeks the losses cross a line
that was drawn in calm weather. The VaR adapts only slowly, as storm days enter the window.

---

## 4. What fixes it (experiment)

Tested on 10 years, VaR 99%, the same test days (breaches / expected, Kupiec):

| | 1-year history | React faster only (EWMA, bell curve) | **Filtered history** |
|---|---|---|---|
| IHSG | 39 / 21,7 ✗ | 51 / 21,7 ✗ | **30 / 21,7 ✓** (LR 2,9) |
| BBCA | 36 / 21,5 ✗ | 27 / 21,5 ✓ | **26 / 21,5 ✓** (LR 0,9) |
| BBRI | 38 / 21,6 ✗ | | **28 / 21,5 ✓** (LR 1,8) |
| TLKM | 33 / 21,5 ✗ | | **23 / 21,5 ✓** (LR 0,1) |
| ASII | 35 / 21,5 ✗ | | **28 / 21,5 ✓** (LR 1,8) |
| ADRO | 25 / 21,5 ✓ | | 33 / 21,5 ✗ (LR 5,3) |

- **Reacting faster alone isn't enough for IHSG.** EWMA volatility (each day weighs more than
  the one before, λ = 0,94 as in RiskMetrics) follows the storms, but with a bell curve it still
  misses the fat tails: 51 breaches.
- **Filtered historical simulation handles both problems.** Divide each past day by the
  volatility at that time ("how many typical moves was it?"), take the past year's 3rd worst
  in those units, and multiply by **today's** volatility. Real tail shape (fat tails) +
  today's weather (clustering). Passes for IHSG, BBCA, BBRI, TLKM, ASII.
- **ADRO goes from pass to fail** with filtering (33 vs 21,5): its own 1-year history was
  already wide enough, and rescaling over-reacts for a stock that follows coal cycles. One
  method doesn't fit every stock.

This is an experiment (code below), not yet in `quant-risk`. EWMA and GARCH volatility are
still open in the plan; filtered history would build on them.

---

## 5. What it means for your money

- **Expect the rare bad day to be worse, and more frequent, than a bell curve says.** On
  Rp10 juta in IHSG, the bell curve's 1-in-100 day averages Rp310.000; the real one averaged
  Rp540.000 (5 years).
- **Bad days come in bunches.** After a crash day, the next days are likely to be wild too.
  A risk number from a calm year understates a storm; look at the last 60 days' volatility
  (`/risiko` shows it) next to the long-term number.
- **A risk number is a promise. Check it.** The same VaR can be honest in one period and not in
  another (IHSG: passes over 5 years, fails over 10).

## Limits

- 6 series only, all large and liquid. Small caps likely have fatter tails (and more
  suspended days, see BKSL).
- One window length (241 days) and one confidence level (99%) for the main test. 95% results
  are in `quant-risk CODE` ("IS THE VaR HONEST?").
- The Kupiec test only counts breaches. It doesn't check that they **cluster** (Christoffersen's
  test does); section 3 shows they do.
- Adjusted prices from Yahoo (see [progress.md](../progress.md) for the data problems found).

## Reproduce

```bash
uv run quant-tails          # sections 1–3, 5 years
uv run quant-tails 10       # ... 10 years
uv run quant-risk IHSG 10   # one code, incl. the 95% backtest
```

Section 4 (filtered historical simulation), as run for this note:

```python
import numpy as np
from quant.risk import daily_returns, kupiec, load_prices, rolling_var

p, cal = load_prices("IHSG", 10); r = daily_returns(p, cal)
test_days = rolling_var(r, 0.99).index                          # same days as the 1-year test
sig = np.sqrt((r**2).ewm(alpha=0.06, adjust=False).mean())      # EWMA volatility (λ = 0,94)
std = (r / sig.shift(1)).dropna()                               # each day in "typical moves"
q = std.rolling(241).apply(lambda w: -np.sort(w)[2], raw=True)  # past year's 3rd worst
var = (q * sig).shift(1).reindex(test_days).dropna()            # × today's volatility, used tomorrow
x = int((r.loc[var.index] < -var).sum())
print(x, len(var) * 0.01, kupiec(x, len(var), 0.99))            # 30 21.68 (2.88..., 0.0896...)
```
