# Case study: BBCA through all of Phase 1, with Rp10 juta

Every Phase 1 step on one stock: the formula, BBCA's real numbers plugged in, and what it
means for your money. Written 18 Dec 2026. More examples and the theory behind each formula:
[formulas.md](formulas.md). Terms: [glossary.md](glossary.md).

**The story:** you put **Rp10.000.000 into BBCA on 20 Dec 2021** and held it until
16 Dec 2026. That's 5 years: 1.198 prices, **1.197 daily returns** (n = 1.197).

**Data:** adjusted close from `prices_clean` (dividends and splits counted back in). A return
only counts between two consecutive IHSG trading days. Reproduce everything with
`uv run quant-risk BBCA` and `uv run quant-tails`.

- [1a. How much does it swing?](#1a-how-much-does-it-swing-volatility)
- [1b. Worst fall, and the link to the market](#1b-worst-fall-and-the-link-to-the-market)
- [1c. Was the risk worth it?](#1c-was-the-risk-worth-it-sharpe-and-sortino)
- [1d. How bad can one day get?](#1d-how-bad-can-one-day-get-var-and-expected-shortfall)
- [1f. How fat are the tails?](#1f-how-fat-are-the-tails-skew-and-kurtosis)
- [1f. Does the VaR keep its promise?](#1f-does-the-var-keep-its-promise-backtest-and-kupiec)
- [Summary in 6 lines](#summary-in-6-lines)

---

## 0. The starting point: daily return

```
return(today) = price(today) / price(yesterday) − 1
```

BBCA on 16 Dec 2026: 5.700 / 5.675 − 1 = **+0,44%** → Rp10 juta became Rp10.044.000 that day.

Two numbers from the 1.197 returns are used everywhere below:

| | Formula | BBCA |
|---|---|---|
| Average day (mean, μ) | `μ = (r₁ + r₂ + … + rₙ) / n` | **+0,0071%** |
| Standard deviation (σ) | `σ = √( Σ (rᵢ − μ)² / (n − 1) )` | **1,7246%** (variance σ² = 0,00029741) |

---

## 1a. How much does it swing? (volatility)

### Formula

```
volatility per day  = σ
volatility per year = σ × √241          (241 IDX trading days a year)
rolling volatility  = σ of only the last 60 days × √241
```

### BBCA

```
per day  = 1,7246%
per year = 1,7246% × 15,524 = 26,8%
last 60 days: σ = 3,2341%  →  3,2341% × 15,524 = 50,2%
```

IHSG for comparison: 1,1548% × 15,524 = 17,9% → BBCA is 26,8 / 17,9 = **1,5× bumpier**.

### With Rp10 juta

| | Number | With Rp10 juta |
|---|---|---|
| Normal day | ±1,72% | moves about **±Rp172.000** |
| Normal year | ±26,8% | a normal year ends roughly between **Rp7,3 juta and Rp12,7 juta** |
| Last 60 days | 50,2% | **double** its normal swing: BBCA is in a storm right now (its 5-year high is 50,3%) |

**How to read it:** volatility measures how bumpy the ride is, not whether you win or lose.
Why √241 and not × 241: up days and down days partly cancel, so swings grow with the
square root of time. The 60-day number shows that bumpiness itself changes over time;
that comes back in 1f.

---

## 1b. Worst fall, and the link to the market

### Maximum drawdown

**Formula**

```
below peak(day) = price(day) / highest price so far − 1
max drawdown    = the most negative "below peak"
to recover      = 1 / (1 + drawdown) − 1
```

**BBCA**

```
peak   23 Sep 2024: 9.931,52
bottom  8 Jun 2026: 4.787,78
max drawdown = 4.787,78 / 9.931,52 − 1 = −51,8%
today        = 5.700 / 9.931,52 − 1   = −42,6%
to get back  = 9.931,52 / 5.700 − 1   = +74%
```

(Prices are adjusted for dividends, so they differ from the prices you saw on screen back then.)

**With Rp10 juta:**
- Bought at the peak, your money fell to **Rp4,82 juta**. From that bottom it needed
  1 / 0,482 − 1 = **+107%** to get back.
- Today it's **Rp5,74 juta**, still needing **+74%**.

**Lesson:** losses and gains aren't symmetric. −50% needs +100%.

### Beta

**Formula**

```
cov(stock, IHSG) = Σ (rᵢ − μ_stock)(mᵢ − μ_IHSG) / (n − 1)
beta             = cov(stock, IHSG) / var(IHSG)
```

**BBCA** (1.197 days where both have a return)

```
cov(BBCA, IHSG) = 0,00012943
var(IHSG)       = 0,00013336   (σ_IHSG = 1,1548%)
beta = 0,00012943 / 0,00013336 = 0,97
```

**With Rp10 juta:** IHSG falls 10% → BBCA falls about 9,7% → you lose about **Rp970.000**.
BBCA moves almost one-for-one with the market.

### Correlation and R²

**Formula**

```
correlation r = cov(stock, IHSG) / (σ_stock × σ_IHSG)      (between −1 and +1)
R²            = r²                                         (share of moves explained by the market)
```

**BBCA**

```
r  = 0,00012943 / (0,017246 × 0,011548) = 0,00012943 / 0,00019915 = 0,65
R² = 0,65² = 0,42
```

**How to read it:** 42% of BBCA's daily wiggle is just "the whole market moving". The other
**58% is BBCA's own story** (its news, its earnings). That 58% is what Phase 2 uses: mix BBCA
with stocks that have *different* own stories, and part of that risk cancels out.

---

## 1c. Was the risk worth it? (Sharpe and Sortino)

### Formula

```
rf(day)   = BI rate in force that day / 241           (the risk-free return for one day)
excess(day) = return(day) − rf(day)

Sharpe  = mean(excess) / σ(excess) × √241
Sortino = mean(excess) / downside deviation × √241
downside deviation = √( mean of (min(excess, 0))² )    over ALL days, up days count as 0
```

### BBCA

```
BI rate, average over the 5 years = 5,27% per year  →  0,0219% per day
mean(excess) = 0,0071% − 0,0219% = −0,0148% per day

Sharpe  = −0,000148 / 0,017246 × 15,524 = −0,0086 × 15,524 = −0,13
Sortino = −0,000148 / 0,012264 × 15,524 = −0,0120 × 15,524 = −0,19
```

### With Rp10 juta

| | After 5 years |
|---|---|
| Rp10 juta in BBCA (dividends included) | **Rp9,11 juta** (5.700 / 6.259,07 = 0,911 → −8,9%, about −1,9% a year) |
| Rp10 juta at the BI rate, day by day | **Rp13,0 juta** (×1,299) |

**How to read it:** both ratios are negative: you took a 26,8% swing and earned **less than
risk-free**. A Sharpe above 0,5 is decent and above 1 is good; below 0 means the BI rate won.

### Hidden lesson: volatility drag

```
average day × 241      = 0,0071% × 241  = +1,7% a year     ("arithmetic" return)
real growth per year   =                  −1,9% a year     ("compound" return)
gap                    ≈ ½ × σ²_year = ½ × 0,268² = 3,6%
```

BBCA's average day was positive, yet the money shrank. Big swings eat returns:
+10% then −10% leaves you at 1,1 × 0,9 = 0,99 → −1%.

---

## 1d. How bad can one day get? (VaR and Expected Shortfall)

### From real history (the main method)

**Formula**

```
k       = ⌈ n × (1 − level) ⌉           how many "worst days" make up the bad tail
VaR     = the k-th worst day            "lose at least this"
ES      = the average of the k worst    "on those days, lose this on average"
```

**BBCA, 95%:** k = ⌈1.197 × 0,05⌉ = ⌈59,85⌉ = **60** → the 60th worst day = −2,52%,
the average of the 60 worst = −3,84%.

**BBCA, 99%:** k = ⌈1.197 × 0,01⌉ = ⌈11,97⌉ = **12**. The 12 worst days:

| # | Date | Return | | # | Date | Return |
|---|---|---|---|---|---|---|
| 1 | 16 Oct 2026 | −14,81% | | 7 | 28 Jan 2026 | −6,33% |
| 2 | 08 Apr 2025 | −8,53% | | 8 | 30 Jun 2026 | −6,33% |
| 3 | 19 Oct 2026 | −6,86% | | 9 | 24 Apr 2026 | −5,84% |
| 4 | 09 May 2022 | −6,46% | | 10 | 03 Jun 2026 | −5,15% |
| 5 | 05 Jun 2026 | −6,45% | | 11 | 12 May 2022 | −4,90% |
| 6 | 29 Oct 2026 | −6,35% | | **12** | **29 May 2026** | **−4,60%** ← VaR 99% |

```
VaR 99% = the 12th worst = 4,60%
ES 99%  = (14,81 + 8,53 + 6,86 + 6,46 + 6,45 + 6,35 + 6,33 + 6,33 + 5,84 + 5,15 + 4,90 + 4,60) / 12
        = 82,61 / 12 = 6,88%
```

Notice 8 of the 12 worst days are in 2026: the storm year.

**With Rp10 juta**

| | Promise | With Rp10 juta | Over a year (241 days) |
|---|---|---|---|
| **VaR 95%** | 1 day in 20, lose **at least** 2,5% | ≥ **Rp252.000** | about 12 such days |
| **ES 95%** | on those days, the **average** loss | **Rp384.000** | |
| **VaR 99%** | 1 day in 100, lose **at least** 4,6% | ≥ **Rp460.000** | about 2–3 such days |
| **ES 99%** | on those days, the **average** loss | **Rp689.000** | |

### From the bell curve (for comparison)

**Formula**

```
VaR = z × σ − μ                         z = 1,645 (95%) or 2,326 (99%)
ES  = σ × φ(z) / (1 − level) − μ        φ(z) = height of the bell curve at z
                                        φ(1,645) = 0,1031,  φ(2,326) = 0,0267
```

**BBCA**

```
VaR 95% = 1,645 × 1,7246% − 0,0071%              = 2,83%
VaR 99% = 2,326 × 1,7246% − 0,0071%              = 4,00%
ES 95%  = 1,7246% × 0,1031 / 0,05 − 0,0071%      = 1,7246% × 2,063 − 0,0071% = 3,55%
ES 99%  = 1,7246% × 0,0267 / 0,01 − 0,0071%      = 1,7246% × 2,665 − 0,0071% = 4,59%
```

### From Monte Carlo (10.000 fake bell-curve days, seed 42)

Draw 10.000 days from a bell curve with BBCA's μ and σ, then apply the history formula to
them: VaR 99% = 4,09%, ES 99% = 4,69%. Close to the bell-curve formula, as it should be: it's
the same bell curve, just counted instead of calculated.

### The three side by side

| Method | VaR 95% | VaR 99% | ES 99% | ES 99% on Rp10 juta |
|---|---|---|---|---|
| History (real days) | 2,52% | 4,60% | **6,88%** | **Rp689.000** |
| Bell curve | 2,83% | 4,00% | 4,59% | Rp459.000 |
| Monte Carlo | 2,88% | 4,09% | 4,69% | Rp469.000 |

```
fat-tail ratio = ES 99% real / ES 99% bell = 6,88 / 4,59 = 1,5
```

**How to read it:** at 95% the bell curve is even a bit *too careful* (2,83% vs 2,52%). At
99% it's *too optimistic*: it **underestimates the average bad day by about Rp230.000**. The
worst day, −14,8% on 16 Oct 2026, took **Rp1,48 juta in one day**.

---

## 1f. How fat are the tails? (skew and kurtosis)

### Formula

```
z-score of a day = (rᵢ − μ) / σ         "how many standard deviations away"

skew     ≈ average of z³                 < 0: the extreme days lean toward crashes
kurtosis ≈ average of z⁴ − 3             0 for a bell curve; > 0 = fatter tails

bell-curve days beyond k σ = n × 2 × Φ(−k)     (Φ = area under the bell curve)
```

(pandas, which the code uses, adds small corrections for sample size; with 1.197 days they
barely change the numbers.)

### BBCA

```
3σ = 3 × 1,7246% = 5,17%       4σ = 4 × 1,7246% = 6,90%

bell expects beyond 3σ: 1.197 × 2 × 0,00135   = 3,2 days
bell expects beyond 4σ: 1.197 × 2 × 0,0000317 = 0,08 days  (once in ~65 years)

worst day z = (−14,81% − 0,0071%) / 1,7246% = −8,6σ
best day  z = (+9,71% − 0,0071%) / 1,7246%  = +5,6σ
```

| | BBCA | A bell curve expects |
|---|---|---|
| Days beyond 3σ (±5,2%, about ±Rp520.000) | **16** | 3,2 |
| Days beyond 4σ (±6,9%, about ±Rp690.000) | **6** | 0,08 |
| Worst day | **−8,6σ** | practically never |
| Kurtosis | **7,4** | 0 |
| Skew | **−0,31** | 0 |

**How to read it:**
- **Kurtosis 7,4:** most days are *calmer* than a bell curve, but the extreme days are
  *far more* extreme. That's why the bell curve is fine at 95% and wrong at 99%.
- **Skew −0,31:** the extreme days lean toward crashes (worst −14,8%, best +9,7%).

---

## 1f. Does the VaR keep its promise? (backtest and Kupiec)

### The walk-forward test

```
for each day t (from 14 Dec 2022, after the first 241 days):
    VaR(t) = VaR 99% from ONLY the 241 days before t     (k = ⌈241 × 0,01⌉ = 3 → the 3rd worst)
    breach if return(t) < −VaR(t)

expected breaches = test days × (1 − level) = 956 × 0,01 = 9,6
```

### The Kupiec test: bad luck, or a broken model?

**Formula**

```
T = test days, x = breaches, p = 1 − level (the promise), p̂ = x / T (what happened)

lnL(q) = (T − x) × ln(1 − q) + x × ln(q)
LR     = −2 × ( lnL(p) − lnL(p̂) )
fail if LR > 3,841          (p-value below 5%: too far from the promise to be bad luck)
```

**BBCA, history 99%:** T = 956, x = 18, p = 0,01, p̂ = 18 / 956 = 0,0188

```
lnL(0,01)   = 938 × ln(0,99)   + 18 × ln(0,01)   = 938 × (−0,01005) + 18 × (−4,6052) = −9,43 − 82,89 = −92,32
lnL(0,0188) = 938 × ln(0,9812) + 18 × ln(0,0188) = 938 × (−0,01901) + 18 × (−3,9723) = −17,83 − 71,50 = −89,33
LR = −2 × (−92,32 − (−89,33)) = −2 × (−2,99) = 5,98   > 3,841  → ✗ fail   (p-value 1,5%)
```

**All four**

| | Breaches | Expected | Kupiec LR | Verdict |
|---|---|---|---|---|
| History 99% | **18** | 9,6 | 6,0 | ✗ the promise broke almost **twice** as often |
| Bell curve 99% | 17 | 9,6 | 4,7 | ✗ |
| History 95% | 62 | 47,8 | 4,1 | ✗ (just) |
| Bell curve 95% | 47 | 47,8 | 0,0 | ✓ fine for ordinary bad days |

### Why it broke: volatility clustering

| When | What the model said | What happened |
|---|---|---|
| 22 Mar 2024, after a calm year | VaR 99% at its **lowest: 1,94%** → "your bad day is about **Rp194.000**" | **5 breaches** in April–May 2024 |
| 2025 | | 3 breaches |
| 2026, the storm year | | **10 breaches** |
| Today | VaR 99% at its **highest: 6,45%** (Rp645.000) | it learned, but **after** the storm |

Storms come in bunches. A VaR built from last year is always one storm late. The fix
(volatility that reacts to storms: EWMA, GARCH, filtered historical simulation) is in
[research/fat-tails.md](research/fat-tails.md).

---

## Summary in 6 lines

| # | Step | BBCA, Rp10 juta |
|---|---|---|
| 1 | **It's bumpy** (1a) | about ±Rp172.000 a day; right now twice that |
| 2 | **It can halve** (1b) | from the peak, Rp10 juta became Rp4,82 juta; still not recovered |
| 3 | **It's mostly the market** (1b) | beta 0,97, but 58% of its daily moves are BBCA's own |
| 4 | **It didn't pay** (1c) | Rp9,11 juta vs Rp13,0 juta at the BI rate; Sharpe −0,13 |
| 5 | **Bad days are worse than a bell curve says** (1d, 1f) | average bad day Rp689.000, not Rp459.000 |
| 6 | **Even the honest VaR is late in storms** (1f) | 18 breaches instead of about 10 |

**→ Phase 2:** line 3 is the opening. If 58% of BBCA's risk is its own, holding it *together
with other stocks* cancels part of that risk. Step 2a measures how much.
