# Formulas

The calculations behind the quant lab, each with the formula, a worked example you can redo
by hand, real numbers from the database, how to read it, and where it lives in the code.
Words and terms: [glossary.md](glossary.md). Progress: [progress.md](progress.md).
Ratio formulas (ROE, PBV, ...) are in the bot: `/formula ROE`.
One stock through every step, formulas with its real numbers plugged in:
[case-study-bbca.md](case-study-bbca.md).

Real numbers: last 5 years (Dec 2021 → Dec 2026), from `prices_clean`, via `uv run quant-risk CODE`.
Numbers use Indonesian style: 29,6% = twenty-nine point six percent.

`quant-risk` prints these in 6 sections: **How much it swings** (volatility, rolling
volatility), **Worst fall** (drawdown), **Link to the market** (beta, correlation),
**A bad day** (VaR, Expected Shortfall), **Was the risk worth it?** (Sharpe, Sortino) and
**Is the VaR honest?** (backtest),
each with a plain-language note.

Every section ends with **What it means for your money**, using one story: you put
**Rp10.000.000 into BBRI**.

- [The example used everywhere](#the-example-used-everywhere)
- [Daily return](#daily-return)
- [Building blocks: average, variance, standard deviation, covariance](#building-blocks)
- [Volatility](#volatility)
- [Why √241](#why-241)
- [Rolling volatility](#rolling-volatility)
- [Maximum drawdown](#maximum-drawdown)
- [Beta](#beta)
- [Correlation](#correlation)
- [Risk-free rate](#risk-free-rate)
- [Sharpe ratio](#sharpe-ratio)
- [Sortino ratio](#sortino-ratio)
- [VaR and Expected Shortfall](#var-and-expected-shortfall)
- [Three ways to get them: notebook, summary, fake notebook](#three-ways-to-get-them-notebook-summary-fake-notebook)
- [VaR backtest and the Kupiec test](#var-backtest-and-the-kupiec-test)
- [Skew and kurtosis](#skew-and-kurtosis)
- [Portfolios](#portfolios)
- [Ways to split](#ways-to-split)
- [Testing the splits](#testing-the-splits)
- [Coming next](#coming-next)

---

## The example used everywhere

A made-up stock over 6 trading days, and IHSG's moves on the same days. The tests in
[tests/test_risk.py](../tests/test_risk.py) check the code against exactly these numbers.

| Day         | 0   | 1     | 2      | 3     | 4      | 5      |
| ----------- | --- | ----- | ------ | ----- | ------ | ------ |
| Stock price | 100 | 102   | 99     | 103   | 101    | 95     |
| IHSG move   | –  | +1,0% | −1,5% | +2,0% | −1,0% | −3,0% |

---

## Daily return

**Answers:** how much did the price change from one trading day to the next?

```
return = today's price ÷ previous day's price − 1
```

**Example:**

| Day | Calculation     | Return  |
| --- | --------------- | ------- |
| 1   | 102 ÷ 100 − 1 | +2,00%  |
| 2   | 99 ÷ 102 − 1  | −2,94% |
| 3   | 103 ÷ 99 − 1  | +4,04%  |
| 4   | 101 ÷ 103 − 1 | −1,94% |
| 5   | 95 ÷ 101 − 1  | −5,94% |

Average day = (2,00 − 2,94 + 4,04 − 1,94 − 5,94) ÷ 5 = **−0,96%**

**Rules in this project:**

- Use the **adjusted** close, so dividends and splits don't look like losses.
- A return must cover **exactly one trading day** (IHSG's days are the calendar). If the
  stock skipped days (suspension, no trades), the jump across that gap is not one day's move,
  so it's **dropped**. Example: ARTO over 10 years, 83 returns dropped.

**Real:** BBRI average day +0,02%, IHSG −0,02%.

**What it means for your money:**

- **+2%** = your Rp10.000.000 became **Rp10.200.000**: Rp200.000 gained today, on paper.
  −2% = Rp9.800.000.
- **Why %, not Rupiah:** it compares a Rp2.900 stock with a Rp9.000 one, and Rp10 juta with
  Rp1 miliar. +2% means the same for everyone.
- **Why the adjusted price:** when BBRI pays a dividend the price drops by about that amount,
  but you received the cash, so you didn't lose anything. The adjusted price counts it back in.
- **BBRI's average day, +0,02%,** is about Rp2.000 a day on Rp10 juta. Tiny: the swings
  around the average matter far more (next section).

**Code:** `daily_returns()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Building blocks

Four calculations that volatility, beta, correlation and Sharpe are made of.

**Symbols:**

| Symbol | Means                                                  |
| ------ | ------------------------------------------------------ |
| n      | number of days (returns). In the example, n = 5        |
| rₜ    | the return on day t (r₁ = +2,00%, r₂ = −2,94%, ...) |
| Σ     | "sigma": add up over all days                          |
| r̄    | "r-bar": the average of r                              |

### Average (mean)

```
r̄ = Σ rₜ ÷ n          "add up all returns, divide by how many there are"
```

**Example:** (2,00 − 2,94 + 4,04 − 1,94 − 5,94) ÷ 5 = −4,78 ÷ 5 = **−0,96%**.
IHSG: (1,0 − 1,5 + 2,0 − 1,0 − 3,0) ÷ 5 = **−0,50%**.

### Variance

```
variance(r) = Σ (rₜ − r̄)² ÷ (n − 1)     "the average squared distance from the average"
```

**Example:**

| Day            | 1     | 2      | 3     | 4      | 5      | Sum   | ÷ (n − 1) = ÷ 4 |
| -------------- | ----- | ------ | ----- | ------ | ------ | ----- | ------------------ |
| rₜ − r̄     | +2,96 | −1,98 | +4,99 | −0,98 | −4,98 |       |                    |
| (rₜ − r̄)² | 8,74  | 3,94   | 24,97 | 0,97   | 24,84  | 63,46 | **15,87**    |

- **Why square?** Distances above (+) and below (−) the average would cancel to 0 if you
  just added them. Squaring makes them all positive, and makes big moves count extra.
- **Why ÷ (n − 1), not n?** The average r̄ was computed from the same 5 days, which makes the
  distances look slightly smaller than they really are. Dividing by 4 instead of 5 corrects
  that (it's called the sample variance; pandas' `.var()` does it by default).
- **The catch:** the unit is "%²" (percent squared), which has no everyday meaning. Hence:

### Standard deviation

```
standard deviation(r) = √ variance(r)     "the typical distance from the average"
```

**Example:** √15,87 = **3,98%**. Back in plain percent: on a typical day the return is about
3,98 points away from the average day. This **is** the daily volatility.

### Covariance

```
covariance(a, b) = Σ (aₜ − ā) × (bₜ − b̄) ÷ (n − 1)
                   "do a and b tend to be above / below their averages on the same days?"
```

**Example** (a = the stock, b = IHSG):

| Day                           | 1     | 2      | 3     | 4      | 5      | Sum   | ÷ 4           |
| ----------------------------- | ----- | ------ | ----- | ------ | ------ | ----- | -------------- |
| stock − its average (−0,96) | +2,96 | −1,98 | +4,99 | −0,98 | −4,98 |       |                |
| IHSG − its average (−0,50)  | +1,5  | −1,0  | +2,5  | −0,5  | −2,5  |       |                |
| multiplied                    | 4,44  | 1,98   | 12,49 | 0,49   | 12,46  | 31,86 | **7,97** |

**How to read each day's product:**

- Both above average (+ × +) or both below (− × −) → **positive**: they moved together.
- One above, one below (+ × −) → **negative**: they moved opposite.
- Here every day is positive: the stock and IHSG always moved the same way → covariance
  **+7,97**.

**The catch:** the size of the number depends on how big the moves are (unit again "%²"), so
"7,97" alone doesn't tell you if the link is strong. Two fixes use it:

- **Beta** divides it by IHSG's variance → "how much the stock moves per 1% of IHSG".
- **Correlation** divides it by both standard deviations → a score from −1 to +1.

**Neat fact:** variance is covariance with itself: variance(a) = covariance(a, a).

**Code:** pandas `.mean()`, `.var()`, `.std()`, `.cov()`, used inside
[src/quant/risk.py](../src/quant/risk.py)

---

## Volatility

**Answers:** how much does the price swing? Higher = a bumpier ride.

```
daily volatility  = standard deviation of the daily returns
                  = √( Σ (rₜ − r̄)² ÷ (n − 1) )
yearly volatility = daily volatility × √241
```

The building blocks are explained [above](#building-blocks).

**Standard deviation, step by step** (the typical distance from the average):

| Step                       | Day 1 | Day 2  | Day 3 | Day 4  | Day 5  |
| -------------------------- | ----- | ------ | ----- | ------ | ------ |
| Return                     | +2,00 | −2,94 | +4,04 | −1,94 | −5,94 |
| Minus the average (−0,96) | +2,96 | −1,98 | +4,99 | −0,98 | −4,98 |
| Squared                    | 8,74  | 3,94   | 24,97 | 0,97   | 24,84  |

1. Add the squares: 63,46
2. Divide by (number of returns − 1) = 4 → 15,87 (this is the **variance**)
3. Square root → **3,98% per day**
4. × √241 (= 15,52) → **61,8% per year**

Why divide by 4 and not 5: with a sample, dividing by n − 1 corrects for using the sample's
own average. pandas' `.std()` does this by default.

**Real:** IHSG 17,9% · BBRI 29,6% · ADRO 42,0% · BKSL 60,1% per year.

**Read it:**

- ADRO swings about 2,3× as much as the market.
- **0% does not mean safe.** BKSL's volatility hit 0% in May 2023: it traded 72 days at
  exactly Rp50, IDX's minimum price, so it couldn't go lower. Its drawdown later reached −81%.

**What it means for your money** (BBRI, 1,91% per day, 29,6% per year):

- On a normal day your Rp10 juta moves about **Rp191.000**, up or down.
- In BBRI's real 5 years: **77% of days** stayed within ±1,91% (±Rp191.000), **95%** within
  ±3,82% (±Rp382.000). But **14 days** moved more than ±5,7% (±Rp573.000). A bell curve
  predicts only ~3 such days: crash days happen more often than textbooks assume (fat tails).
- **Per year:** a typical year ends roughly between **Rp7 juta and Rp13 juta**. BBRI's actual
  years: 2022 +25%, 2023 +23%, 2024 −22%, 2025 −2%, 2026 −16%.
- **Why it matters:** can you sleep at night? IHSG (17,9%) is a calm ride, BBRI (29,6%)
  bumpy, ADRO (42,0%) a roller coaster. If you need the money next year, a volatile stock
  may be down 30% exactly then.

**Code:** `volatility()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Why √241

**241** = IDX trading days per year (IHSG has 2.411 days in 10 years). US markets use 252.

Daily swings **partly cancel out**, so they grow with the **square root** of time, not in a
straight line. Coin-flip example, each day ±1%:

| Day 1 | Day 2 | Total over 2 days |
| ----- | ----- | ----------------- |
| +1%   | +1%   | +2%               |
| +1%   | −1%  | 0%                |
| −1%  | +1%   | 0%                |
| −1%  | −1%  | −2%              |

The typical 2-day swing is √2 × 1% ≈ 1,41%, not 2 × 1% = 2%. In general:

```
swing over N days = daily swing × √N
```

**Check on BBRI:** 1,91% × √241 = 29,6% per year ✅. With × 241 it would be 460% ❌.

**Where else:** the yearly return grows in a straight line (× 241) but volatility with √241,
so a yearly Sharpe ratio = daily Sharpe × 241 ÷ √241 = daily Sharpe × √241.

**What it means for your money:** a stock that swings ±Rp191.000 on a normal day does **not**
swing ±Rp46 juta (241 × Rp191.000) in a year, because good and bad days partly cancel. It
swings about ±Rp2,96 juta (√241 × Rp191.000), which is the 29,6% per year above.

**Code:** `TRADING_DAYS = 241` in [src/quant/risk.py](../src/quant/risk.py)

---

## Rolling volatility

**Answers:** how did the swings change over time?

```
rolling volatility on day t = yearly volatility of the last 60 returns up to day t
```

Same formula as volatility, recalculated every day on a moving 60-day window (~3 months).

**Example** (window of 3 instead of 60): the first value uses returns 1–3, the next 2–4,
the last 3–5.

**Real:** BBRI's last 60 days 45,5% per year vs 29,6% over 5 years: it swings much more now
(the October 2026 crash). Lowest 14,8% (Sep 2023), highest 51,6% (Apr 2025).

**What it means for your money:**

- 5-year volatility is the **climate** ("this city usually gets 30 mm of rain a month");
  the last 60 days is the **current weather** ("it's been pouring for 3 months").
- BBRI now 45,5% vs 29,6% normally: it's in a **storm**, swinging about 1,5× more than usual.
  Your Rp10 juta is jumping around more than BBRI's history alone would suggest.

**Code:** `rolling_volatility()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Maximum drawdown

**Answers:** what was the deepest fall from a peak, and did it recover?

```
drawdown on day t = price on day t ÷ highest price so far − 1
maximum drawdown  = the most negative drawdown
```

**Example:**

| Day            | 0   | 1   | 2      | 3   | 4      | 5                |
| -------------- | --- | --- | ------ | --- | ------ | ---------------- |
| Price          | 100 | 102 | 99     | 103 | 101    | 95               |
| Highest so far | 100 | 102 | 102    | 103 | 103    | 103              |
| Drawdown       | 0%  | 0%  | −2,9% | 0%  | −1,9% | **−7,8%** |

Maximum drawdown = **−7,8%** (peak 103 on day 3 → bottom 95 on day 5), not recovered.

- **Recovered** = the first day after the bottom when the price is back at or above the old peak.
- **Below peak now** = today's drawdown.

"Highest so far" is a **running maximum** (`cummax` in pandas).

**Real:**

|      | Max drawdown | Peak → bottom       | Recovered             |
| ---- | ------------ | -------------------- | --------------------- |
| BBRI | −51,3%      | Mar 2024 → Oct 2026 | not yet (now −44,8%) |
| ADRO | −41,6%      | Oct 2022 → May 2023 | Jul 2024              |
| BKSL | −80,9%      | Dec 2025 → Dec 2026 | not yet               |

**Read it:** volatility says "bumpy"; drawdown says how deep the hole got and how long it took
to climb out. A −50% fall needs +100% to recover.

**What it means for your money:**

- Bought at the March 2024 peak: your **Rp10 juta became Rp4,87 juta** at the October 2026
  bottom (−51,3%).
- To get back to Rp10 juta from Rp4,87 juta, BBRI must rise **+105%**. Losses are harder to
  undo than they look: −50% needs +100%.
- **Below peak now −44,8%:** whoever bought at the 2024 top still has only **Rp5,52 juta**,
  more than 2½ years later.
- **Why it matters:** most investors don't sell on a bumpy day; they sell in panic halfway
  down a −50% hole. Ask yourself: could I hold on through that?

**Code:** `drawdown()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Beta

**Answers:** when the market (IHSG) moves 1%, how much does the stock tend to move?

```
beta = covariance(stock, IHSG) ÷ variance(IHSG)

     = Σ (stockₜ − stock average) × (IHSGₜ − IHSG average) ÷ (n − 1)
       ─────────────────────────────────────────────────────────────
                 Σ (IHSGₜ − IHSG average)² ÷ (n − 1)

     = Σ (stockₜ − stock average) × (IHSGₜ − IHSG average)
       ───────────────────────────────────────────────────     (the "÷ (n − 1)" cancels out)
                 Σ (IHSGₜ − IHSG average)²
```

Covariance and variance: see [Building blocks](#building-blocks).
Only days where **both** have a valid one-day return are used.

**Example** (stock average −0,96%, IHSG average −0,50%):

| Step                    | Day 1 | Day 2  | Day 3 | Day 4  | Day 5  | Sum   | ÷ 4                        |
| ----------------------- | ----- | ------ | ----- | ------ | ------ | ----- | --------------------------- |
| Stock minus its average | +2,96 | −1,98 | +4,99 | −0,98 | −4,98 |       |                             |
| IHSG minus its average  | +1,5  | −1,0  | +2,5  | −0,5  | −2,5  |       |                             |
| Multiplied              | 4,44  | 1,98   | 12,49 | 0,49   | 12,46  | 31,86 | **7,97** (covariance) |
| IHSG squared            | 2,25  | 1,00   | 6,25  | 0,25   | 6,25   | 16,00 | **4,00** (variance)   |

beta = 7,97 ÷ 4,00 = **1,99**: the stock moves about 2% when IHSG moves 1%.

**Real:** BBRI 1,12 · ADRO 0,87 · BKSL 1,44. IHSG against itself = exactly 1.

**Read it:**

- Above 1: amplifies market moves (falls harder in a crash). Below 1: calmer than the market,
  or driven by something else (ADRO by coal prices).
- **Caution:** a thinly traded stock whose price doesn't change every day seems to "ignore"
  the market, so its beta comes out **too low**.

**What it means for your money:** if IHSG falls 10%, your Rp10 juta tends to lose about

| Stock | Beta | Loss on Rp10 juta |
| ----- | ---- | ----------------- |
| BBRI  | 1,12 | ~Rp1,12 juta      |
| ADRO  | 0,87 | ~Rp0,87 juta      |
| BKSL  | 1,44 | ~Rp1,44 juta      |

Beta is **market risk**: the part you can't avoid by picking a "good" stock. In a crash like
October 2026 everything falls; high-beta stocks fall harder.

**Code:** `beta()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Correlation

**Answers:** how *consistently* does the stock move with the market? (Beta says *how much*.)

```
correlation = covariance(stock, IHSG) ÷ (standard deviation of stock × standard deviation of IHSG)
```

(daily standard deviations; the yearly √241 would cancel out anyway). Building blocks:
[above](#building-blocks).

Always between −1 and +1:

- +1: always moves in the same direction, in proportion
- 0: no relation
- −1: always the opposite direction

**Example:** 7,97 ÷ (3,98 × 2,00) = **1,00**. The made-up example is unrealistically tidy:
the stock moved almost exactly 2× IHSG every day.

**Real:** BBRI 0,68 (follows the market fairly closely) · ADRO 0,37 (coal matters more than
IHSG) · BKSL 0,44.

**Beta vs correlation:** a stock can have beta 1,0 with low correlation (big moves, often
unrelated to the market) or a low beta with high correlation (small moves, but always in step).

**What it means for your money:** square the correlation to get **the share of the stock's
daily moves that are just "the market moving"** (called R²):

| Stock | Correlation | Squared | Means                                                                                 |
| ----- | ----------- | ------- | ------------------------------------------------------------------------------------- |
| BBRI  | 0,68        | 0,46    | ~46% of BBRI's ups and downs are the market; 54% is BBRI's own story (earnings, news) |
| ADRO  | 0,37        | 0,14    | only ~14% is the market; the rest is mostly coal prices                               |

**Why it matters:** this is the key to diversification (Phase 2). Own BBRI **and** ADRO, and
when one falls the other often doesn't, so your total money jumps around less than either
stock alone. Two highly correlated stocks protect you from each other very little.

### R² (R-squared)

```
R² = correlation²          (with one input, like IHSG; correlation is often written r)
```

**Answers:** what **share** of the stock's swinging is explained by the market?
From 0 to 1 (0% to 100%). Strictly it's a share of the **variance** (the squared swings).

**The picture that ties beta, r and R² together:** plot one dot per trading day: IHSG's return
across, the stock's return up. Draw the best straight line through the dots:

```
stock return = beta × IHSG return + leftover
```

- **Beta** = the **slope** of the line: how much the stock moves per 1% of IHSG.
- **r** (correlation) = how **tightly** the dots hug the line.
- **R²** = the share of the stock's swinging the line explains. The rest (1 − R²) is the
  "leftover": the stock's own story, the part diversification can remove.

**Check with BBCA (5 years):** r = 0,65 → R² = 0,65² = **0,42**. The same from the swings:
market part = beta × IHSG daily swing = 0,97 × 1,15% = 1,12%; 1,12² ÷ 1,72² = 1,25 ÷ 2,96
= **0,42**. So ~42% of BBCA's swinging is the market, ~58% is BBCA's own.

**Why square it:** correlations look bigger than they are. r = 0,5 sounds like "half", but
R² = 0,25: the market explains only a quarter.

**Capital R² vs small r²:** the same number when there's one input (our case). With several
inputs (IHSG, coal prices, the Rupiah...), R² is the general measure of how well they
explain the stock together. That's how factor models (Phase 3) use it.

**Code:** `beta()` returns beta and correlation, in [src/quant/risk.py](../src/quant/risk.py);
`quant-risk` prints R² as "~42% of its daily moves are just the market moving".

---

## Risk-free rate

**Answers:** what could you have earned with no risk at all, on each day?

```
risk-free return on day t = BI rate in force on day t ÷ 241
```

The BI rate history is in [config/bi_rate.yaml](../config/bi_rate.yaml): one line per change,
with sources. Each trading day gets the rate in force that day, so a 2021 day is compared
with 2021's 3,50%, not today's 6,25%.

**Example:** BI rate 6% → 6% ÷ 241 = **0,0249% per day**.

**Real:** average over the last 5 years **5,3%** per year (3,50% in 2021, 6,25% now).
The history starts 18 Feb 2021, so longer periods only use days from then on.

**Why the BI rate:** "risk-free" normally means a **short-term** rate. A 10-year government
bond (SBN, ~8% now) can still change price, so it isn't risk-free over one day.

**What it means for your money:** at 6,25%, Rp10 juta in a safe deposit-like investment earns
about Rp625.000 a year, or Rp2.600 per trading day, with no risk. A stock has to beat that to
be worth the risk.

**Code:** `load_bi_rate()`, `risk_free_daily()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Sharpe ratio

**Answers:** was the risk worth it? Extra return above the risk-free rate, per unit of risk.

```
excess return on day t = return on day t − risk-free return on day t
Sharpe = average(excess) ÷ standard deviation(excess) × √241
```

**Example** (risk-free 0, to see the core): −0,96% ÷ 3,98% = −0,240 per day,
× √241 (15,52) = **−3,73**. With a 6% risk-free rate: −3,83, worse, because a safe 6% was
available and the stock lost money.

**Real (5 years):** IHSG **−0,50** · BBRI **−0,04** · ADRO **0,70**

**Read it:**

- **Below 0:** a risk-free investment did better. All the swings bought you nothing.
- **Around 0,5:** decent. **1 or more:** very good, and rare over long periods.
- Compare stocks with each other or with IHSG, not with a magic threshold.

**What it means for your money:**

- **IHSG −0,50:** over 5 years, simply holding the market did worse than a risk-free BI-rate
  investment, and you had to sit through 17,9% yearly swings for it.
- **BBRI −0,04:** about break-even with the risk-free rate on average, but with 29,6% swings.
- **ADRO 0,70:** each unit of risk paid about 0,7 units of extra return. Good, but remember
  the ride: −41,6% drawdown on the way.

**Why subtract the BI rate (opportunity cost):** a safe choice is always available: a deposit,
a money-market fund, short-term government bonds, paying about the BI rate with no risk of
Rp10 juta becoming Rp5 juta. Buying a stock only makes sense if it pays **more** than that.
So the reward for risk = what the stock earned − what the safe choice would have earned.
Like a commission job paying Rp1,3 juta a month vs a fixed Rp5,3 juta: you didn't "earn
Rp1,3 juta", you were Rp4 juta worse off.

**Worked example: BBCA, Rp10 juta, last 5 years (1.198 days: 531 up, 548 down, 119 flat):**

*Step 1, the reward (top of the fraction, the same for Sharpe and Sortino):*

|                       | Per day (average) | Per year (× 241)            |
| --------------------- | ----------------- | --------------------------- |
| BBCA earned           | +Rp572            | +Rp137.819 (1,38%)          |
| A BI-rate deposit     | +Rp2.188          | +Rp527.337 (5,27%)          |
| **Extra from BBCA**   | **−Rp1.616**      | **−Rp389.518 (−3,90%)**     |

*Step 2, the pain (bottom of the fraction):*

|                                                   | Per day    | Per year (× √241)  |
| ------------------------------------------------- | ---------- | ------------------ |
| Sharpe: typical swing, up **and** down            | ±Rp172.450 | **±Rp2.677.151**   |
| Sortino: typical **fall** (up days count as 0)    | Rp122.690  | **Rp1.904.660**    |

*Step 3, divide:*

- **Sharpe** = −Rp389.518 ÷ Rp2.677.151 = **−0,15**: for every Rp1 juta of swinging you sat
  through, you ended up Rp145.000 behind the safe deposit.
- **Sortino** = −Rp389.518 ÷ Rp1.904.660 = **−0,20**: for every Rp1 juta of *falling*, Rp205.000
  behind.

*What "good" would have needed:* Sharpe 0,5 = 0,5 × Rp2,68 juta = Rp1,34 juta **above** the
deposit, so BBCA earning ~Rp1,87 juta a year (~18,7%). It earned Rp138.000.

**Shortcut:** Sharpe × yearly volatility ≈ the extra return per year: −0,15 × 26,8% ≈ −4%.

**Volatility drag (why the Sharpe uses the average day, and why that's higher than what you
actually earned):**
Sharpe uses the **average daily return** × 241. That's not the same as how much your money
actually grew per year (the CAGR), because losses hurt more than equal gains help:

```
+50% then −50%:  Rp10 juta → Rp15 juta → Rp7,5 juta     average day 0%, but you lost 25%
```

|      | Average day × 241 | Actual growth per year | Gap     | ½ × volatility² |
| ---- | ------------------ | ---------------------- | ------- | ------------------ |
| BBRI | +4,1%              | −0,3%                 | 4,4 pts | 4,4 pts            |
| IHSG | −3,7%             | −5,2%                 | 1,5 pts | 1,6 pts            |

The gap is about **½ × volatility²**: the more a stock swings, the more its real growth falls
behind its average day. That's why BBRI's Sharpe is −0,04 (average day +4,1% vs BI rate 5,3%)
while your money actually shrank slightly. This is standard: Sharpe is defined on the average.

**Code:** `sharpe()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Sortino ratio

**Answers:** the same as Sharpe, but only **down** swings count as risk. Nobody minds a stock
jumping up.

```
downside deviation = √( average of (min(excess, 0))² over all days )
Sortino = average(excess) ÷ downside deviation × √241
```

**Example** (risk-free 0): only the down days count.

| Day              | 1     | 2      | 3     | 4      | 5      |
| ---------------- | ----- | ------ | ----- | ------ | ------ |
| Return           | +2,00 | −2,94 | +4,04 | −1,94 | −5,94 |
| min(return, 0)² | 0     | 8,65   | 0     | 3,77   | 35,29  |

1. Sum: 47,71. Divide by **all 5 days** (not 4): 9,54
2. Square root: **3,09%** (downside deviation)
3. −0,96% ÷ 3,09% × √241 = **−4,81**

**Real (5 years):** IHSG **−0,64** · BBRI **−0,06** · ADRO **1,07**

**Read it:** a Sortino much higher than the Sharpe means the stock's big swings were mostly
**up**. ADRO: Sharpe 0,70 but Sortino 1,07, so a good part of its volatility was upside.

**What it means for your money:** if what scares you is losing money (not big gains),
Sortino is the fairer score. ADRO's ups were large, so judged only on its downs it looks
clearly better than its Sharpe suggests.

**BBCA in Rupiah:** see the worked example in [Sharpe ratio](#sharpe-ratio): the same
−Rp389.518 reward, but divided by the falls only (Rp1,90 juta instead of Rp2,68 juta) →
**−0,20**. When the reward is negative, Sortino can't rescue the stock: it only repeats the
verdict.

**Sharpe vs Sortino in one line each:** Sharpe = was the **whole ride** worth it? Sortino =
was the **pain** (the falls) worth it? Named after William Sharpe (Nobel Prize 1990) and
Frank Sortino.

**Code:** `sortino()` in [src/quant/risk.py](../src/quant/risk.py)

---

## VaR and Expected Shortfall

**Answers:** on a bad day, how much of my money could I lose?

- **VaR (Value at Risk):** "on bad days you lose **at least** this much".
- **ES (Expected Shortfall):** "and on those bad days you lose **this much on average**".
  Also called CVaR.

```
k   = ⌈ number of days × (1 − level) ⌉     how many "bad days" (⌈ ⌉ = round UP)
VaR = the loss on the k-th worst day        (the LEAST bad of the bad days)
ES  = the average loss of the k worst days
```

**Level:** 95% = "1 day in 20" (about **once a month**), 99% = "1 day in 100"
(**2–3 times a year**). Both count **trading** days (241 a year), and both are about **one
day**, not a year.

**In one line:** sort the days from worst, count off the worst 5% (or 1%), look at the least
bad of them (VaR), and average them (ES).

### A tiny version first: 40 days

A stock held for 40 days, sorted from worst. The bottom of the list:

```
 1st worst   −6,0%   ┐
 2nd worst   −3,0%   ┘ ← 5% of 40 = 2 bad days
 3rd worst   −1,5%
 ...  (37 more)
```

- k = ⌈ 40 × 0,05 ⌉ = **2**
- **VaR 95%** = the least bad of the 2 = **3,0%**. Every bad day lost 3% **or more** (−3% and
  −6%): that's what "at least" means.
- **ES 95%** = (6,0 + 3,0) ÷ 2 = **4,5%**

### BBCA: the real notebook (last 5 years, Rp10 juta)

**The notebook** = BBCA's 1.198 real days:

```
20 Dec 2021   −1,67%
21 Dec 2021    0,00%
22 Dec 2021   −0,68%
...  (1.195 more lines)
```

**Sorted from worst:**

```
  1st worst   −14,81%   (16 Oct 2026)
  2nd          −8,53%
  ...
 12th          −4,60%   ← VaR 99%
  ...
 60th          −2,52%   ← VaR 95%
  ...
1.198th       (the best day)
```

**At 95%:**

1. Bad days: 1.198 × 0,05 = 59,9 → **60**
2. **VaR** = the 60th worst = **2,52%** → 2,52% of Rp10 juta = **Rp252.000**:
   "about once a month you lose **at least Rp252.000** in a day"
3. **ES** = the 60 worst added up (−230,47%) ÷ 60 = **3,84%** → **Rp384.000**:
   "and on those days you lose **Rp384.000 on average**"

**At 99%:**

1. Bad days: 1.198 × 0,01 = 11,98 → **12**
2. **VaR** = the 12th worst = **4,60%** → **Rp460.000**:
   "2–3 times a year you lose **at least Rp460.000**"
3. **ES** = the average of the 12 worst:

| # | Date | Return | # | Date | Return |
|---|---|---|---|---|---|
| 1 | 16 Oct 2026 | −14,81% | 7 | 28 Jan 2026 | −6,33% |
| 2 | 8 Apr 2025 | −8,53% | 8 | 30 Jun 2026 | −6,33% |
| 3 | 19 Oct 2026 | −6,86% | 9 | 24 Apr 2026 | −5,84% |
| 4 | 9 May 2022 | −6,46% | 10 | 3 Jun 2026 | −5,15% |
| 5 | 5 Jun 2026 | −6,45% | 11 | 12 May 2022 | −4,90% |
| 6 | 29 Oct 2026 | −6,35% | 12 | 29 May 2026 | **−4,60%** ← VaR 99% |

   Sum 82,61 ÷ 12 = **6,88%** → **Rp689.000**: "and on those days you lose **Rp689.000 on
   average**". The single worst day took **Rp1,48 juta**. 9 of the 12 are in 2026.

**What it says, in plain words:** about once a month BBCA has a day that takes Rp252.000 or
more from your Rp10 juta (Rp384.000 typically); 2–3 times a year a crash day takes Rp460.000
or more (Rp689.000 typically).

### Why two levels (95% and 99%)?

They answer different questions:

| | 95% | 99% |
|---|---|---|
| How often | ~once a month | 2–3 times a year |
| Kind of day | a **normal bad day** (a rainy day) | a **crash day** (a storm) |
| Question | what regular loss should I be ready for? | what happens when it really goes wrong? |

**The jump from 95% to 99% shows how deep the tail goes.** BBCA's VaR goes from 2,5% to 4,6%
(1,8×). A small jump means crashes aren't much worse than ordinary bad days; a big jump means
a trapdoor. Fund managers often use 95%; banks and regulators use stricter levels (the Basel
bank rules: ES at 97,5%).

### ES is always ≥ VaR (at the same level)

VaR is the least bad of the bad days; ES is their average. Every bad day lost at least the VaR,
so their average can't be smaller. They're equal only if all bad days are the same size (for
example when there's just 1 bad day). **Across levels it can differ:** BBCA's ES 95% (3,8%) is
below its VaR 99% (4,6%), because the 95% group includes 48 milder days. Compare 95% with 95%
and 99% with 99%. (Test 16 in tests/test_risk.py checks this rule.)

### Why ES and not just VaR?

Two stocks with the same VaR 99% of 4,6%:

| | Its 12 worst days | VaR 99% | ES 99% |
|---|---|---|---|
| Stock X | all between −4,6% and −5,5% | 4,6% | ~5% |
| BBCA | −4,6% ... down to **−14,8%** | 4,6% | **6,9%** |

VaR says they're equally risky. ES sees BBCA's **trapdoor**. That's why the Basel bank rules
moved from VaR to ES.

### Comparing stocks (5 years, loss on Rp10 juta)

| | VaR 95% | ES 95% | VaR 99% | ES 99% | ES ÷ VaR (99%) |
|---|---|---|---|---|---|
| IHSG | Rp175.000 | Rp298.000 | Rp364.000 | Rp540.000 | 1,5× |
| BBCA | Rp252.000 | Rp384.000 | Rp460.000 | Rp689.000 | 1,5× |
| ADRO | Rp367.000 | Rp547.000 | Rp610.000 | Rp883.000 | 1,4× |
| BKSL | Rp559.000 | Rp832.000 | Rp959.000 | Rp1,27 juta | 1,3× |

Read **down** for how big the bad days are; read **ES ÷ VaR** for how deep the trapdoor is.
If losing the ES 99% amount in one day would make you panic-sell, the stock (or the amount)
is too much for you.

### Common mistakes

| ✗ Wrong | ✓ Right |
|---|---|
| "VaR 99% = 4,6%, so I can't lose more than 4,6%" | at least 4,6% on 1 day in 100; the worst day was 14,8% |
| "1 in 100 = once every 100 calendar days" | 100 **trading** days: 2–3 times a year |
| "that's my loss for the year" | it's for **one day** |
| "it's a fixed fact about BBCA" | it depends on the period: these 5 years include the 2026 crash |
| "it only works for Rp10 juta" | scale it: Rp100 juta → VaR 95% = Rp2,52 juta |

**Code:** `var_historical()`, `expected_shortfall()` in [src/quant/risk.py](../src/quant/risk.py)

---

## Three ways to get them: notebook, summary, fake notebook

The section above read the **real notebook** (method 1, "history"). There are two other ways,
both shown in the "By method" lines of `quant-risk`.

| Method | In plain words |
|---|---|
| **1. History** | read the **real notebook** |
| **2. Bell curve** | no notebook: **guess** from a summary + the standard hill shape |
| **3. Monte Carlo** | write a **fake notebook** by drawing slips from a jar, then read it like method 1 |

### Method 2: only a summary (bell curve)

Imagine you lost the notebook and only have a summary: "BBCA's average day is +0,006%, a
typical move is 1,72%" (the volatility).

You **assume** the days follow the usual pattern, like people's heights: most around the
average, some a bit above or below, very few extreme. Drawn as a picture it's a hill, high in
the middle, low at the edges: the **bell curve** (or *normal distribution*). It needs only
those 2 numbers.

The hill has fixed, measured rules:

| | The bad zone starts at | The average bad day is at |
|---|---|---|
| 95% | **1,645** typical moves below average | **2,063** typical moves below |
| 99% | **2,326** typical moves below | **2,665** typical moves below |

**BBCA** (× 1,72%; the tiny average barely matters):

| | Calculation | Result | On Rp10 juta | Real notebook |
|---|---|---|---|---|
| VaR 95% | 1,645 × 1,72% | 2,8% | Rp283.000 | Rp252.000 |
| ES 95% | 2,063 × 1,72% | 3,6% | Rp355.000 | Rp384.000 |
| VaR 99% | 2,326 × 1,72% | 4,0% | Rp401.000 | Rp460.000 |
| ES 99% | 2,665 × 1,72% | 4,6% | **Rp459.000** | **Rp689.000** |

**The catch:** stocks are not like people's heights. Nobody is 5 metres tall, but stocks do
have "giants": crash days. BBCA's −14,8% day is 8,6 typical moves below average, which the
hill shape calls impossible (less than once in the age of the universe). So the bell curve
**underestimates crashes**: Rp459.000 vs the real Rp689.000 on crash days. The real days have
**more quiet days and more crash days** than the hill: **fat tails**.

### Method 3: a fake notebook (Monte Carlo)

A jar full of paper slips, each with a possible day on it. Draw a slip, write it down, put it
back, **10.000 times**: a fake notebook. Then read it **exactly like method 1**. The name
comes from the Monte Carlo casino: it's built on random drawing.

**What's on the slips is your choice, and it decides the answer.**

**3a. Bell-curve slips** (what `quant-risk` does): slips following the hill from method 2.
The first lines of the fake notebook:

```
Fake day 1: +0,53%    Fake day 5: −3,36%
Fake day 2: −1,79%    Fake day 6: −2,24%
Fake day 3: +1,30%    Fake day 7: +0,23%
Fake day 4: +1,63%    Fake day 8: −0,54%     ... (9.992 more)
```

| | Bad days | Read off | Result | On Rp10 juta |
|---|---|---|---|---|
| VaR 95% | 5% of 10.000 = **500** | the 500th worst fake day | 2,9% | Rp288.000 |
| ES 95% | | average of the 500 worst | 3,6% | Rp360.000 |
| VaR 99% | 1% of 10.000 = **100** | the 100th worst fake day | 4,1% | Rp409.000 |
| ES 99% | | average of the 100 worst | 4,7% | Rp469.000 |

Almost the same as method 2, as expected: the slips came from the hill. The worst fake day
is only −7,56%, and only **3 of 10.000** fake days are worse than −6% (the real notebook:
**8 of 1.198**). The bell-curve jar has almost no crash days.

The **seed** (42) is the starting number for the random drawing: the same seed gives the same
fake notebook, so the same answer every run. 10.000 slips give a steady answer; with only
1.000 the 99% VaR wobbles between 4,0% and 4,4% depending on the seed.

**3b. Real slips** (an experiment, not in `quant-risk`): the jar holds copies of BBCA's 1.198
real days. Draw 10.000 of them (seed 42) and read the fake notebook like method 1:

| | Bad days | Read off | Result | On Rp10 juta | Real notebook |
|---|---|---|---|---|---|
| VaR 95% | 5% of 10.000 = **500** | the 500th worst fake day | 2,5% | Rp250.000 | Rp252.000 |
| ES 95% | | average of the 500 worst | 3,7% | Rp370.000 | Rp384.000 |
| VaR 99% | 1% of 10.000 = **100** | the 100th worst fake day | 4,1% | Rp407.000 | Rp460.000 |
| ES 99% | | average of the 100 worst | **6,5%** | **Rp650.000** | **Rp689.000** |

Now **63 of 10.000** fake days are worse than −6% (≈ 8 per 1.198, like the real notebook), so
the crash days are back, and ES 99% is close to the real one. It isn't an exact copy: random
drawing picks some real days more often than others, so the numbers wobble a little (VaR 99%
4,1% vs the real 4,6%). Same machine, different jar, different answer: Monte Carlo is only as
good as what's in the jar.

**Why use the machine at all?** For one stock and one day it adds nothing. It's for questions
no notebook can answer: "what could I lose over the **next 10 days**?" (draw 10 slips in a
row, add up, repeat 10.000 times), or "what if I own **5 stocks together**?" (draw a slip for
each at once). That's Phase 2.

### Side by side (BBCA, loss on Rp10 juta)

| Method | VaR 95% | ES 95% | VaR 99% | **ES 99%** |
|---|---|---|---|---|
| **1. Real notebook** (history) | Rp252.000 | Rp384.000 | Rp460.000 | **Rp689.000** |
| **2. Summary + hill** (bell curve) | Rp283.000 | Rp355.000 | Rp401.000 | Rp459.000 |
| **3a. Fake notebook, bell slips** (Monte Carlo) | Rp288.000 | Rp360.000 | Rp409.000 | Rp469.000 |
| **3b. Fake notebook, real slips** | Rp250.000 | Rp370.000 | Rp407.000 | Rp650.000 |

- Rows 2 and 3a are the same idea (the hill), so the same answers.
- Rows 1 and 3b use real days, so they see the crashes.
- For "how bad can a crash get", trust the real notebook. The hill makes BBCA look **safer than
  it is**. `quant-risk` prints "⚠ fat tails" when the real ES 99% is ≥ 1,2× the bell curve's.

### The four methods, each in plain words

They differ in only two things: **where the days come from**, and **how you read them**.

| | What you have | What you do | Picture | Blind spot |
|---|---|---|---|---|
| **1. Real notebook** | the 1.198 real days | sort, read off the bad ones | reading your **actual diary** | only knows the past: nothing worse than −14,81% can appear |
| **2. Summary + hill** | only 2 numbers (average, typical move) | no sorting: a **formula** (2,326 × 1,72%) | someone **describes** your diary in one sentence; you guess the rest | the hill doesn't believe in crashes → underestimates them |
| **3a. Bell slips** | the same 2 numbers | a **printer** invents 10.000 days on the hill, then sort and read off | a **made-up diary** written from the description | the same as 2: the printed days almost never crash |
| **3b. Real slips** | the 1.198 real days, photocopied | draw and put back 10.000 times, then sort and read off | **shuffling** the real diary's pages | the same as 1: can't invent anything worse than what happened |

**The pattern:** the **source of the days** decides the answer (real days → 1 and 3b ≈
Rp689.000 / Rp650.000; the hill → 2 and 3a ≈ Rp459.000 / Rp469.000). Monte Carlo (3a, 3b) is
only the **how**: it takes on the strengths and weaknesses of whatever it's fed.

### Bell slips vs real slips

Both jars work the same way (draw, write down, put back, 10.000 times). Only the slips differ:

| | Bell-curve jar | Real jar |
|---|---|---|
| The slips are | **made-up** numbers printed from 2 numbers | **copies of real** BBCA days |
| Example slips | +0,53%  −1,79%  +1,30% ... (never happened) | −1,67% (20 Dec 2021) ... −14,81% (16 Oct 2026) |
| Chance a slip is worse than −6% | ~3 in 10.000 (0,03%) | **8 in 1.198 (0,67%)**, 22× more |
| Out of 10.000 draws, worse than −6% | 3 | **63** |
| ES 99% on Rp10 juta | Rp469.000 | **Rp650.000** |
| ✅ Good | can create **new** days that never happened | keeps the **real crashes** and real shape |
| ❌ Weak | **misses crashes** (fat tails) | never goes beyond the worst day already seen |

Bell slips = a **printer** following a recipe; real slips = **photocopies** of the notebook,
shuffled. Official names: *parametric Monte Carlo* and *bootstrap* (or *historical
simulation*). `quant-risk` uses the bell-curve jar; the real jar was an experiment.

### The formulas behind method 2 and 3 (for later)

```
bell-curve VaR = z × σ − average day        z = 1,645 (95%), 2,326 (99%)
bell-curve ES  = c × σ − average day        c = φ(z) ÷ (1 − level) = 2,063 (95%), 2,665 (99%)
                 φ(z) = e^(−z²/2) ÷ √(2π)   (the height of the hill at z)
Monte Carlo fake day = average day + σ × Z  Z = a random number from the standard hill
```

Example: VaR 99% = 2,326 × 1,7245% − 0,0057% = **4,01%**.
φ(2,326) = e^(−2,706) ÷ 2,5066 = 0,02665 → c = 0,02665 ÷ 0,01 = **2,665**.
A fake day with Z = −2,1: 0,0057% + 1,7245% × (−2,1) = **−3,62%**.

**Code:** `var_parametric()`, `es_parametric()`, `simulate_days()`, `var_monte_carlo()` in
[src/quant/risk.py](../src/quant/risk.py)

---

## VaR backtest and the Kupiec test

**Answers:** is the VaR's promise true? VaR 99% promises "a loss bigger than this on only
**1 day in 100**". A backtest counts how often that really happened.

**Not the same as a Phase 3 backtest:** that one tests a trading strategy (would it have
made money?). This one tests a risk number (was its promise kept?). Both share one rule:
**never peek at the future**.

**The trap:** computing VaR from 5 years and checking the same 5 years always "works",
because the k-th worst day was picked from those very days (grading your own homework).

**The fair way (walk forward):**

```
for each day t:
    VaR_t   = VaR 99% from the 241 days BEFORE t only     (k = ⌈241 × 1%⌉ = 3rd worst)
    breach  = the loss on day t > VaR_t                    (return_t < −VaR_t)
then: breaches = how many days were breached, out of T test days
      expected = T × 1%
```

**Kupiec test** (is the count too far from 1% to be bad luck?):

```
p  = 1 − level          (0,01: the promised breach rate)
p̂  = breaches ÷ T       (the real breach rate)
ln L(q) = (T − x) × ln(1 − q) + x × ln(q)          x = breaches
LR = −2 × ( ln L(p) − ln L(p̂) )
fail if LR > 3,841       (a chi-square test at 95% confidence)
```

LR is 0 when the breaches are exactly as promised, and grows the further they are, **in
either direction**: too many breaches = the VaR is too low (dangerous); too few = too high
(over-cautious).

**Example: how many breaches pass, out of 1.000 days at 99% (10 expected)?**

| Breaches | 0 | 4 | **5** | **10** | **15** | **16** | 17 | 20 |
|---|---|---|---|---|---|---|---|---|
| LR | 20,10 | 4,71 | 3,09 | 0 | 2,19 | 3,08 | 4,09 | 7,83 |
| | ✗ | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |

So about **5 to 16** breaches still count as "could be luck"; 17 or more means the VaR was
too low.

**Worked example: IHSG, last 5 years** (957 test days, 16 breaches, 9,6 expected):

```
ln L(0,01)   = 941 × ln(0,99)   + 16 × ln(0,01)   = −9,46 − 73,68 = −83,14
p̂ = 16 ÷ 957 = 0,0167
ln L(0,0167) = 941 × ln(0,9833) + 16 × ln(0,0167) = −15,86 − 65,46 = −81,32
LR = −2 × (−83,14 − (−81,32)) = 3,63   → below 3,84 → pass (just)
```

**Real results** (`quant-tails`, VaR 99%, breaches / expected):

| | 5 years: history | 5 years: bell curve | 10 years: history | 10 years: bell curve |
|---|---|---|---|---|
| IHSG | 16 / 9,6 ✓ | 33 / 9,6 ✗ | 39 / 21,7 ✗ | 68 / 21,7 ✗ |
| BBCA | 18 / 9,6 ✗ | 17 / 9,6 ✗ | 36 / 21,5 ✗ | 41 / 21,5 ✗ |
| ADRO | 9 / 9,6 ✓ | 10 / 9,6 ✓ | 25 / 21,5 ✓ | 22 / 21,5 ✓ |

The bell curve fails badly for IHSG (3× too many breaches over 10 years). Even history fails
over 10 years: the breaches **cluster in crisis years** (IHSG: 9 in 2018, 9 in 2020, 1 in 2019
and 2021). A VaR learned in a calm year is too low when the storm comes. Why, and what fixes it:
[research/fat-tails.md](research/fat-tails.md).

**What it means for your money:** every day, BBCA's history VaR 99% (from the year before)
promised "on Rp10 juta, a loss bigger than this line on only 1 day in 100". Over 10 years the
line was crossed on **36** days, not ~21: the promise held **less often** than claimed, and the
misses came exactly in the crisis years, when it mattered most.

**Code:** `rolling_var()`, `kupiec()`, `backtest_var()` in [src/quant/risk.py](../src/quant/risk.py);
`quant-risk CODE` shows the section "IS THE VaR HONEST?"

---

## Skew and kurtosis

Two numbers that describe the **shape** of the hill, beyond its middle (average) and width
(volatility). Both use z = (return − average) ÷ volatility: how many "typical moves" a day was.

```
skew     ≈ average of z³          (pandas .skew(), with a small-sample correction)
kurtosis ≈ average of z⁴ − 3      (pandas .kurt(), "excess" kurtosis: a bell curve = 0)
```

**Skew: are the big moves mostly down or up?**

- Cubing keeps the sign (−2³ = −8), so big **down** days pull skew **below 0**, big **up** days
  pull it above 0. A bell curve: 0.
- **IHSG 5 years: −1,33**: the index's biggest days are crashes, not jumps. Single stocks are
  near 0 or even positive (ASII +0,35, ADRO +0,31): they have big up days too.

**Kurtosis: how fat are the tails?**

- The 4th power makes extreme days dominate: a 1σ day adds 1, a 3σ day 81, a 10σ day 10.000.
  So kurtosis is basically "how much do rare extreme days dominate?". A bell curve: 0 (after
  the − 3).
- **IHSG 5 years: 14,6**; BBCA 7,4; BBRI 5,5. Anything above ~1 is clearly fat-tailed.

**What it means for your money:** a high kurtosis says "most days are calm, but now and then
a day is far worse than the calm days suggest": exactly the days where VaR from a bell curve
fails. A negative skew (IHSG) says those extreme days are mostly crashes.

**Code:** `tail_stats()` in [src/quant/risk.py](../src/quant/risk.py); `uv run quant-tails`

---

## Portfolios

**Answers:** if you split your money over several stocks, how much does the whole thing swing,
and which stock is responsible for most of that swing?

### Weights and the portfolio's return

```
weight w_i       = money in stock i ÷ total money          (the weights add up to 1, or 100%)
portfolio return = w₁ × r₁ + w₂ × r₂ + … + wₙ × rₙ
```

The return is simply the weighted average. **The risk is not.** That gap is diversification.

### Two stocks: the formula to learn first

```
σ_p² = w₁² σ₁²  +  w₂² σ₂²  +  2 × w₁ × w₂ × ρ × σ₁ × σ₂
       stock 1     stock 2     how they move together (ρ = correlation)
```

The last part, `ρ × σ₁ × σ₂`, is the **covariance** of the two stocks
([building blocks](#building-blocks)).

**Worked example (the one in the tests):** Rp10 juta split 50/50. Stock A swings 20% a year,
stock B 30%, correlation 0,5.

```
covariance = 0,5 × 0,20 × 0,30 = 0,03

σ_p² = 0,5² × 0,20²  +  0,5² × 0,30²  +  2 × 0,5 × 0,5 × 0,03
     = 0,25 × 0,04   +  0,25 × 0,09   +  0,015
     = 0,010         +  0,0225        +  0,015      = 0,0475
σ_p  = √0,0475 = 21,79%

if they moved as one:  0,5 × 20% + 0,5 × 30% = 25%
diversification saved: 1 − 21,79 / 25 = 12,8% of the swing
```

**What correlation does:**

| Correlation | The mix swings | Why |
|---|---|---|
| **1** (always together) | 25,0%, the weighted average | nothing cancels: no saving |
| **0,5** | 21,8% | on some days one falls while the other doesn't |
| **0** (unrelated) | 18,0% | half the days they cancel out |
| **−1** (always opposite) | 5,0% | they almost cancel completely |

Any correlation below 1 makes the mix swing **less** than the average of its parts. That's the
"free lunch": less risk without giving up return.

### Many stocks: the covariance matrix

With more stocks, every **pair** needs its covariance. Put them in a table, the covariance
matrix Σ (sigma). For the example:

```
          A       B
  A    0,04    0,03         diagonal = each stock's variance (σ²)
  B    0,03    0,09         the rest = covariance of each pair
```

Then the same formula, written for any number of stocks:

```
σ_p² = wᵀ Σ w        ("w-transpose sigma w": every pair's covariance × both weights, all added up)
```

Step by step for the example (w = 0,5 and 0,5):

```
Σ w  = (0,04 × 0,5 + 0,03 × 0,5,   0,03 × 0,5 + 0,09 × 0,5) = (0,035,  0,06)
wᵀΣw = 0,5 × 0,035 + 0,5 × 0,06 = 0,0475     ✓ the same as the 2-stock formula
```

Per year: the daily covariances × 241 (like variance, it grows in a straight line with time).

**The limit:** with 4 stocks there are 4 variances but 6 pairs; with 20 stocks, 20 variances
but 190 pairs. As you add stocks, the pairs dominate: the portfolio's risk tends toward the
**average covariance**. The stocks' own stories cancel out; the part they share (the market)
doesn't. That's why diversification cuts risk a lot at first, then less and less.

### Risk contribution: who carries the risk?

```
risk contribution of stock i = w_i × (Σ w)_i ÷ σ_p
share of the risk            = risk contribution ÷ σ_p        (the shares add up to 100%)
```

`(Σ w)_i` is stock i's covariance with the whole portfolio. A stock that swings a lot **and**
moves with the others carries more risk than its weight.

**Example:**

```
A: 0,5 × 0,035 ÷ 0,2179 = 8,03%   →  8,03 ÷ 21,79 = 37% of the risk
B: 0,5 × 0,06  ÷ 0,2179 = 13,77%  → 13,77 ÷ 21,79 = 63% of the risk
                 total = 21,79% = σ_p   ✓
```

Same money in each (50/50), but B carries 63% of the risk.

#### Worked example: BBCA in the equal split (5 stocks, Rp2 juta each)

The report says BBCA carries **18%** of the 21,8% swing. Where it comes from:

**Step 1: how BBCA moves with each stock** (covariance = correlation × σ_BBCA × σ_other,
σ_BBCA = 0,2679)

| BBCA with… | correlation | other's swing | covariance |
|---|---|---|---|
| BBCA (itself) | 1 | 0,2679 | 1 × 0,2679 × 0,2679 = **0,07179** |
| BBRI | 0,596 | 0,2962 | 0,596 × 0,2679 × 0,2962 = **0,04729** |
| TLKM | 0,414 | 0,3296 | 0,414 × 0,2679 × 0,3296 = **0,03652** |
| ASII | 0,396 | 0,3064 | 0,396 × 0,2679 × 0,3064 = **0,03250** |
| ADRO | 0,214 | 0,4206 | 0,214 × 0,2679 × 0,4206 = **0,02416** |

**Step 2: how BBCA moves with the whole portfolio**, (Σw)_BBCA: weight each row by its money (20%)
and add

```
0,2 × (0,07179 + 0,04729 + 0,03652 + 0,03250 + 0,02416) = 0,2 × 0,21226 = 0,04245
```

**Step 3: times BBCA's own weight:** 0,2 × 0,04245 = **0,00849**

**Step 4: the same for all 5**

| | weight | (Σw)_i | piece = w_i × (Σw)_i | risk share | of the Rp2,18 jt yearly swing |
|---|---|---|---|---|---|
| **BBCA** | 20% | 0,04245 | **0,00849** | **17,9%** | ≈ Rp390.000 |
| BBRI | 20% | 0,04727 | 0,00945 | 19,9% | ≈ Rp434.000 |
| TLKM | 20% | 0,04739 | 0,00948 | 20,0% | ≈ Rp435.000 |
| ASII | 20% | 0,04412 | 0,00882 | 18,6% | ≈ Rp405.000 |
| ADRO | 20% | 0,05626 | 0,01125 | **23,7%** | ≈ Rp516.000 |
| **Total** | 100% | | **0,0475** = σ_p² | 100% | Rp2,18 juta |

√0,0475 = 0,2179 = the 21,8% mix swing ✓. BBCA's share = 0,00849 ÷ 0,0475 = 17,9% → **18%**.
(Same thing as the formula above: w × (Σw) ÷ σ_p ÷ σ_p = w × (Σw) ÷ σ_p².)

**Why BBCA lowest, ADRO highest:** two things drive the share: the stock's **own swing**, and
**how much it moves with the rest**. ADRO is a loner, but its own variance (0,4206² = **0,1769**) is
more than double BBCA's (0,07179), and that one number dominates. BBCA is calm, and its only strong
link is BBRI (0,60).

**Link to minimum-variance:** in that split, Step 2 gives the **same number for every stock**
(0,04631). No swap of money can lower the swing any more, which is why its risk shares equal its
weights.

### From weights to real lots

On IDX you buy in **lots of 100 shares**, so "20% in BBCA" has to be rounded.

```
1. Round down:  lots = ⌊ budget × w ÷ (price × 100) ⌋
2. With the cash left, add one lot at a time to the stock furthest below its target
   (in rupiah), if it's more than half a lot short and the cash covers it.
```

**Example:** Rp10 juta split equally over 5 stocks (Rp2 juta each), prices of 16 Dec 2026:

| Stock | Price | 1 lot | Round down | Cost | Short of Rp2 juta |
|---|---|---|---|---|---|
| BBCA | 5.700 | 570.000 | 3 | 1.710.000 | 290.000 |
| BBRI | 2.880 | 288.000 | 6 | 1.728.000 | 272.000 |
| TLKM | 2.140 | 214.000 | 9 | 1.926.000 | 74.000 |
| ASII | 5.525 | 552.500 | 3 | 1.657.500 | **342.500** |
| ADRO | 2.320 | 232.000 | 8 | 1.856.000 | 144.000 |
| | | | | 8.877.500 | cash left 1.122.500 |

```
ASII is furthest short (342.500 > half a lot 276.250): +1 lot → cash 570.000
BBCA next (290.000 > half a lot 285.000), costs exactly 570.000: +1 lot → cash 0
BBRI is still 272.000 short, but there's no cash left.
Result: 4, 6, 9, 4, 8 lots.
```

Expensive shares round badly with small money: one BBCA lot is already 5,7% of Rp10 juta.

### Real numbers (5 years, equal split)

| Mix | If they moved as one | The mix really | Saved | VaR 99% of the mix | Each alone, weighted |
|---|---|---|---|---|---|
| BBCA BBRI TLKM ASII (your watchlist) | 30,0% | **22,4%** | 25% | Rp371.000 | Rp491.000 |
| + ADRO | 32,4% | **21,8%** | 33% | Rp352.000 | Rp515.000 |

Correlations: BBCA–BBRI 0,60 (both banks: they protect each other least) · TLKM–ASII 0,31 ·
ADRO with the others only 0,17–0,23 (coal follows its own story).

Adding ADRO, the **bumpiest stock** (42,1% alone), made the mix **calmer** (22,4% → 21,8%),
because it moves so differently from the rest.

**What it means for your money:** Rp10 juta in one of these stocks swings about Rp2,7–4,2 juta
in a normal year. Split over five, about **Rp2,2 juta**. On a 1-in-100 bad day you'd lose at
least about Rp352.000 instead of about Rp515.000. Same stocks, same expected return, less
jumping around. But the mix still swings more than IHSG (17,9%): five stocks remove part of
the stocks' own stories, not the market.

**Simplification:** the formulas assume the weights stay fixed every day. In reality, a stock
that rises becomes a bigger part of your money until you **rebalance** (Phase 2c).

**Code:** `portfolio_vol()`, `risk_contributions()`, `to_lots()` in
[src/quant/portfolio.py](../src/quant/portfolio.py); `uv run quant-portfolio` (your watchlist)
or `uv run quant-portfolio BBCA ADRO --weights 70,30`.

---

## Ways to split

**Answers:** instead of choosing the weights yourself, which rule should choose them?
Built one at a time (Phase 2b). `uv run quant-portfolio` compares them in the table
**"WAYS TO SPLIT"**: the same stocks, different weights, side by side.

| # | Way | The idea in one line | Status |
|---|---|---|---|
| 0 | Equal (1/N) | the same money in each | ✅ |
| 1 | Inverse volatility | calmer stocks get more money | ✅ |
| 2 | Risk parity | every stock causes the same risk, counting how they move together | ✅ |
| 3 | Minimum-variance | the calmest mix possible | ✅ |
| 4 | Efficient frontier | the best past return for each risk level, and its trap | ✅ |

### 1. Inverse volatility

**The problem it fixes:** with equal money, the bumpiest stock shakes the portfolio the most.
In the 5-stock equal split, ADRO (42% a year) causes 24% of the risk with 20% of the money.

**Formula**

```
calmness of stock i = 1 ÷ σ_i
weight w_i          = calmness_i ÷ (sum of everyone's calmness)
```

**Worked example (2 stocks, in the tests):** swings 20% and 40%.

```
calmness:  1 ÷ 0,20 = 5      1 ÷ 0,40 = 2,5      total 7,5
weights:   5 ÷ 7,5 = 2/3     2,5 ÷ 7,5 = 1/3
check:     2/3 × 20% = 13,3%     1/3 × 40% = 13,3%     ← the same
```

**Why it works:** every stock gets `w × σ` equal, so **on its own each stock shakes your money by
the same amount.** The bumpy one simply gets less money.

**Real numbers (5 years):**

| Stock | Swing σ | 1 ÷ σ | Weight | Of Rp10 juta | w × σ |
|---|---|---|---|---|---|
| BBCA | 26,8% | 3,73 | **23,6%** | Rp2,36 juta | 6,3% |
| BBRI | 29,6% | 3,38 | **21,4%** | Rp2,14 juta | 6,3% |
| TLKM | 32,9% | 3,04 | **19,3%** | Rp1,93 juta | 6,3% |
| ASII | 30,6% | 3,27 | **20,7%** | Rp2,07 juta | 6,3% |
| ADRO | 42,1% | 2,38 | **15,0%** | Rp1,50 juta | 6,3% |
| | | total 15,79 | 100% | Rp10 juta | |

| | Equal | Inverse volatility |
|---|---|---|
| The mix swings | 21,8% | **21,6%** |
| Biggest risk share | ADRO 24% | BBCA 23% |

**How to read it:** the risk is spread more evenly (no stock above 23%), but the total swing
barely moves: these 5 stocks were already fairly similar. On Rp10 juta, 21,8% → 21,6% is about
Rp20.000 a year less swinging.

**Special case:** with **2 stocks**, inverse volatility splits the **risk** exactly 50/50,
whatever their correlation. BBCA + ADRO: 61% / 39% of the money → 50% / 50% of the risk.

**Its weakness:** it looks at each stock **alone** and ignores correlation. BBCA and BBRI are both
banks (0,60): together they're riskier than this rule thinks. Risk parity (next) counts that.

**Code:** `inverse_vol()` in [src/quant/portfolio.py](../src/quant/portfolio.py).

### 2. Risk parity

**The problem it fixes:** inverse volatility looks at each stock alone. It can't see two stocks
that are really **one bet split in two**.

**Example: twins and a loner (in the tests).** 3 stocks, each swinging 20%. A and B are twins
(correlation 0,8: think two banks). C is a loner (correlation 0 with both).

| | A | B | C |
|---|---|---|---|
| Money (equal = inverse volatility, since all swing 20%) | 33% | 33% | 33% |
| **Risk** | **39%** | **39%** | 22% |

The twins cause 78% of the risk with 67% of the money.

**The rule:** move money until **every stock causes the same share of the risk** (1/N each).

**By hand for the example.** Call the twins' weight `a` and the loner's `c`. Using the risk
contribution formula (`w × (Σw)` ÷ σ_p, [above](#risk-contribution-who-carries-the-risk)):

```
twin A:  a × (0,04a + 0,032a + 0) = 0,072 a²     (its own part + its twin's part)
loner C: c × (0,04c)              = 0,04 c²
equal risk:  0,072 a² = 0,04 c²   →  c = √1,8 × a = 1,342 a
add to 100%: a + a + 1,342 a = 1  →  a = 29,9%,  c = 40,2%
```

| | A | B | C | Mix swings |
|---|---|---|---|---|
| Equal / inverse volatility | 33% | 33% | 33% | 14,3% |
| **Risk parity** | **30%** | **30%** | **40%** | **13,9%** |
| Risk share | 33% | 33% | 33% | |

**How the code does it (no formula with real stocks): fix and repeat**

```
start with equal money
repeat:
   1. each stock's share of the risk
   2. new weight = old weight × √(target share ÷ its share now)
         too much risk → the ratio is below 1 → less money
         too little    → above 1 → more money
   3. rescale so the weights add up to 100%
until every share is within 0,01% of the target
```

(The √ makes each step half as big as a full correction, so it settles smoothly instead of
overshooting.)

**With many stocks this loop can break,** which the 60+ stock test in 2c showed: a stock that moves
*against* the rest has a negative risk share, and a negative number has no square root. The code now
sets one stock at a time so its risk equals the target (a quadratic equation with one positive
answer) and goes round until nothing changes. Same answer, always positive.

**Real numbers: it settles in about 4 rounds** (BBCA BBRI TLKM ASII ADRO, target 20% each):

| Round | BBCA | BBRI | TLKM | ASII | ADRO | ADRO's risk share |
|---|---|---|---|---|---|---|
| 0 (equal) | 20,0% | 20,0% | 20,0% | 20,0% | 20,0% | **23,7%** |
| 1 | 21,1% | 20,0% | 19,9% | 20,7% | 18,3% | 20,9% |
| 2 | 21,5% | 19,9% | 19,9% | 20,9% | 17,9% | 20,2% |
| 4 | **21,7%** | **19,8%** | **19,8%** | **21,0%** | **17,8%** | **20,0%** ✓ |

**Inverse volatility vs risk parity**

| | BBCA | BBRI | TLKM | ASII | ADRO | Mix swings |
|---|---|---|---|---|---|---|
| Inverse vol: money | 23,7% | 21,4% | 19,2% | 20,7% | 15,1% | 21,6% |
| Inverse vol: **risk** | **22,5%** | **22,3%** | 19,5% | 19,9% | **15,7%** | |
| Risk parity: money | 21,7% | 19,8% | 19,8% | 21,0% | 17,8% | 21,7% |
| Risk parity: risk | 20% | 20% | 20% | 20% | 20% | |

**How to read it:** inverse volatility put too much into the two banks (together about 45% of the
risk) because it didn't see that they move together (0,60). And it gave too little to ADRO: ADRO
is bumpy, but a loner (correlation ~0,2), so it calms the mix more than its swing suggests. Risk
parity takes money from the banks and gives it to ADRO.

**Note:** risk parity is about **spreading** the risk fairly, not making it as small as possible.
Here its mix (21,7%) swings slightly more than inverse volatility's (21,6%). The calmest mix is
the next method.

**Special case:** with 2 stocks, risk parity and inverse volatility give the same weights.

**Code:** `risk_parity()` in [src/quant/portfolio.py](../src/quant/portfolio.py).

---

### 3. Minimum-variance

**Answers:** of every possible way to split the money, which one swings the least?
No fairness rule, only "as calm as possible". Variance is swing squared (σ²), so the smallest
variance is the smallest swing. From Harry Markowitz (1952), the start of modern portfolio theory.

**The surprise: a bumpy stock can make you calmer.** BBCA (26,8%) and ADRO (42,0%), correlation
0,21:

| BBCA / ADRO | Mix swings |
|---|---|
| 100 / 0 | 26,78% |
| 80 / 20 | 24,64% |
| **76,2 / 23,8** | **24,58%** ← the lowest |
| 70 / 30 | 24,74% |
| 50 / 50 | 27,24% |
| 0 / 100 | 42,05% |

Putting 24% into the bumpiest stock lowers the swing below BBCA alone, because ADRO mostly moves
on its own and partly cancels BBCA out. The bottom is also **flat**: 70–80% BBCA all swing about
24,6–24,7%.

**Formula (2 stocks)**

$$w_A = \frac{\sigma_B^2 - \rho\,\sigma_A\sigma_B}{\sigma_A^2 + \sigma_B^2 - 2\rho\,\sigma_A\sigma_B}, \qquad w_B = 1 - w_A$$

BBCA (A) and ADRO (B):

- top: 0,420² − 0,21 × 0,268 × 0,420 = 0,1764 − 0,0236 = **0,1528**
- bottom: 0,268² + 0,420² − 2 × 0,21 × 0,268 × 0,420 = 0,0718 + 0,1764 − 0,0473 = **0,2009**
- w_BBCA = 0,1528 / 0,2009 = **76%**, ADRO 24%

The bumpier the *other* stock (σ_B² on top), the more money goes to this one. For many stocks the
same idea is w ∝ Σ⁻¹·1 (the inverse of the covariance matrix times a column of ones, rescaled to
add up to 1).

**The trap: negative weights.** The formula doesn't know you can't short-sell. Near-twins A 20%,
B 30%, ρ 0,9:

- top: 0,09 − 0,9 × 0,2 × 0,3 = 0,036; bottom: 0,04 + 0,09 − 0,108 = 0,022
- w_A = 0,036 / 0,022 = **164%**, w_B = **−64%**: borrow and sell Rp6,4 juta of B, put Rp16,4 juta
  into A

It happens with real data too: with 10 IDX80 stocks (BBCA BBRI BMRI BBNI TLKM ASII ADRO UNVR ICBP
PTBA) the formula gives **BMRI −0,2%**, because four banks are too alike.

**The fix: an optimizer** (`scipy.optimize.minimize`, method SLSQP). It searches for the smallest
wᵀΣw under two rules:

1. every weight between 0% and 100% (no shorting)
2. the weights add up to 100%

The twins become **100% A / 0% B**; in the 10-stock case BMRI becomes **0%**.

**Your 5 stocks** (5 years to 16 Dec 2026)

| | BBCA | BBRI | TLKM | ASII | ADRO | Mix swings |
|---|---|---|---|---|---|---|
| Equal | 20% | 20% | 20% | 20% | 20% | 21,79% |
| **Minimum-variance** | **30,5%** | **15,1%** | **17,6%** | **23,2%** | **13,6%** | **21,51%** |
| Of Rp10 juta | Rp3,05 jt | Rp1,51 jt | Rp1,76 jt | Rp2,32 jt | Rp1,36 jt | |

- **BBCA most:** the calmest stock
- **BBRI cut hard:** it moves with BBCA (0,60), so both = the "bank" bet twice
- **ASII fairly high:** fairly calm and loosely tied to the others (0,31–0,40)
- **ADRO least:** it calms the mix, but it's so bumpy that a small dose is enough

**A neat fact:** at the minimum, each stock's **risk share equals its money share** (BBCA: 30,5% of
the money, 30,5% of the risk). At the lowest point, a little more of any stock changes the swing by
the same amount; if one were "cheaper" in risk, the optimizer would add more of it.

**The catch**

1. **The gain is tiny:** 21,51% vs 21,79% for equal. On Rp10 juta that's a typical yearly swing of
   Rp2,15 juta vs Rp2,18 juta, about **Rp28.000** (the flat bottom again).
2. **It trusts the past too much.** The same 5 stocks, each half of the 5 years:

   | | BBCA | BBRI | TLKM | ASII | ADRO |
   |---|---|---|---|---|---|
   | Dec 2021 – Jun 2024 | 33,2% | 11,6% | **26,2%** | 19,6% | **9,4%** |
   | Jun 2024 – Dec 2026 | 27,6% | 17,0% | **13,3%** | 24,9% | **17,1%** |

   TLKM halved and ADRO nearly doubled. Small changes in the past numbers swing the "best" answer a
   lot. Quants call the optimizer an **error maximizer**: it leans hardest on the numbers most
   likely to be noise. Shrinkage (Ledoit-Wolf, step 2c) is one fix.
3. **It ignores returns.** It only cares about calm, not growth. Partly a strength: return
   forecasts are the least reliable numbers in finance.

Step 2c tests whether its calm holds up on **future** data it never saw, against plain equal.

**Risk parity vs minimum-variance:** both use the swings *and* how the stocks move together. Risk
parity aims for **fair** (every stock 20% of the risk); minimum-variance aims for **calm**, even if
lopsided (BBCA 31%, ADRO 14%).

**Code:** `min_variance()` in [src/quant/portfolio.py](../src/quant/portfolio.py).

### 4. Efficient frontier

**Answers:** for each level of swing, which split **earned the most in the past**? Methods 0–3
only look at risk. This one adds **return**: Markowitz's full idea (1952). Minimum-variance was
only its left tip.

**Run it:** `uv run quant-portfolio BBCA BBRI TLKM ASII ADRO --frontier`. The usual report, plus
two tables and a chart saved to `data/frontier.png` (git-ignored).

**The return number:** each stock's average daily return × 241, the simple past average per year.

```
ADRO: average day +0,14%  →  0,14% × 241 ≈ 33,7% per year
```

It is **not a forecast** and **not compounded**: a simple average is higher than what you really
grow by (volatility drag, see the BBCA case study). It's the number Markowitz's method uses.

**How the curve is built:** the same optimizer as minimum-variance, with a third rule:

1. every weight between 0% and 100% (no shorting)
2. the weights add up to 100%
3. **the split's past return = a target** (e.g. 15%)

Lowest swing for target 8,4%, then a bit higher, … up to 33,7%: 15 targets, 15 points, joined
into a curve.

- **Left tip:** the minimum-variance split (lowest swing of all; its return is whatever it is)
- **Top tip:** 100% in the stock with the best past return. Only it reaches that return
- **On the curve:** you can't get more past return without more swing
- **Below the curve:** some other split earned more for the same swing

**Your 5 stocks** (23 Dec 2021 → 16 Dec 2026)

| | BBCA | BBRI | TLKM | ASII | ADRO | Swings | Return/yr |
|---|---|---|---|---|---|---|---|
| Each alone: swing | 27% | 30% | 33% | 31% | 42% | | |
| Each alone: return/yr | 2% | 4% | −2% | 12% | **34%** | | |
| **Left tip** (= min-variance) | 31% | 15% | 18% | 23% | 14% | 21,5% | 8,4% |
| | 21% | 13% | 9% | 30% | 28% | 22,6% | 13,8% |
| | 12% | 10% | 0% | 36% | 42% | 25,5% | 19,2% |
| | 1% | 7% | 0% | 40% | 52% | 28,2% | 22,8% |
| | 0% | 0% | 0% | 26% | 74% | 33,9% | 28,3% |
| **Top tip** | 0% | 0% | 0% | 0% | 100% | 42,1% | 33,7% |

Going up the curve, the money flows into the two **past winners** (ADRO, ASII) and out of the
past losers (BBCA, TLKM). The curve rises steeply at first (22,6% swing buys 13,8% return), then
flattens: every extra % of return costs more swing.

**Reading the chart** (`data/frontier.png`): swing on the x-axis, past return on the y-axis.

- The 4 ways to split sit in a cluster at the **left tip** (≈ 21,5–21,8% swing)
- Equal (10,1%) sits almost on the curve: hard to beat even here
- BBCA, BBRI and TLKM **alone** are far below the curve: more swing and less return than a mix

**The trap: past returns don't repeat.** The test: build the curve on the **first half** of the 5
years, then hold its splits through the **second half**.

| Past return/yr | BBCA | BBRI | TLKM | ASII | ADRO |
|---|---|---|---|---|---|
| Dec 2021 – Jun 2024 | **16%** | 12% | −5% | 3% | 35% |
| Jun 2024 – Dec 2026 | **−12%** | −4% | 1% | **22%** | 33% |

The winners changed: BBCA went from +16% to −12%; ASII from +3% to +22%.

| Split (built on the first half) | BBCA | BBRI | TLKM | ASII | ADRO | Promised return | Got | Promised swing | Got |
|---|---|---|---|---|---|---|---|---|---|
| Minimum-variance | 33% | 12% | 26% | 20% | 9% | 9,1% | 3,4% | 15,1% | 26,8% |
| **Middle of the curve** | **57%** | 8% | 0% | 0% | 34% | **22,0%** | **4,0%** | 19,5% | 28,9% |
| Top of the curve | 0% | 0% | 0% | 0% | 100% | 34,9% | 32,5% | 38,8% | 45,1% |
| Equal | 20% | 20% | 20% | 20% | 20% | 12,1% | 8,1% | 15,9% | 26,4% |

On Rp10 juta:

- **Middle of the curve:** promised ≈ Rp2,2 juta a year, got ≈ Rp400.000. It bet 57% on BBCA,
  the first-half winner, just before BBCA fell
- **Top of the curve:** worked, but only because ADRO happened to keep winning. That's **luck**,
  not method: all your money in one coal stock, swinging 45%
- **Equal:** promised less, missed by the least among the mixes (12,1% → 8,1%)
- **Swing** rose for everyone (15–19% → 26–29%): the second half was a stormier market. But the
  calm splits stayed the calm ones, while the return ranking flipped completely. And in the
  second half, **equal (26,4%) swung less than minimum-variance (26,8%)**: the "calmest" split,
  chosen on old data, wasn't the calmest any more

**Why:** an average return from 2–3 years of data is mostly **noise**. A stock's daily swing
(≈ 2–3%) is 20 times or more its average day (0,1% or less; BBCA: 1,72% vs 0,007%), so a few
good or bad months change the average completely. Swings and correlations are far more stable. That's why methods
0–3 ignore returns, and why professionals rarely use the raw curve: they shrink the return
guesses toward something modest, cap the weights, or skip returns entirely.

**The lesson for a CV:** knowing *how* to build the frontier is standard; knowing **why it fails
out of sample** and testing it is what shows real understanding. Step 2c does that properly,
month by month.

**Code:** `yearly_returns()`, `lowest_swing()`, `frontier()`, `frontier_trap()`, `print_frontier()`,
`draw_frontier()` in [src/quant/portfolio.py](../src/quant/portfolio.py).

---

## Testing the splits

**Answers:** if you had followed a split for years, choosing the weights with only what you knew
at the time, what would really have happened? 2b judged the splits on the same data that built
them (marking your own exam). Step 2c tests them **out of sample**. Built one piece at a time:

| # | Piece | Status |
|---|---|---|
| 1 | The engine: walk forward month by month, equal split vs IHSG | ✅ |
| 2 | Inverse volatility, risk parity, minimum-variance, plus trading costs | ✅ |
| 3 | Two fixes for "too much in one stock": a 20% maximum, and Ledoit-Wolf shrinkage | ✅ |
| 4 | Research note: why 1/N is hard to beat | next |

**Run it:** `uv run quant-rebalance`. A table, a year-by-year table, and a chart of Rp10 juta over
time saved to `data/rebalance.png` (git-ignored).

**With your own stocks:** type the codes, or save them once as a list and use its name:

```bash
uv run quant-rebalance BBCA BBRI TLKM ASII ADRO
uv run quant-list create bank BBCA BBRI ASII
uv run quant-rebalance bank
```

One word is always a list name; two or more words are stock codes. The chart goes to
`data/rebalance-chosen.png`. Careful with the result: you pick the stocks today, already knowing how
they turned out ("hindsight").

**Easier first:** [case-study-splits.md](case-study-splits.md) follows Rp10 juta through all four methods
with only 5 stocks, starting from small examples.

### Walk-forward: one month at a time

```
29 Dec 2017 close   look back one year (241 trading days), nothing later
                    → which stocks have a year of prices?  60
                    → equal: Rp10 juta ÷ 60 ≈ Rp167.000 each   (buy at this close)
January 2018        hold; prices move, so the weights DRIFT
31 Jan 2018 close   look back one year again (now up to 31 Jan) → choose → trade back to target
… 108 times, until the last month-end before the last price (16 Dec 2026)
```

**Rules that keep it honest:**

- **No look-ahead.** A choice at a close only sees returns up to that close. The test changes every
  later price and checks that earlier choices don't move at all.
- **A stock is used once it has a year of prices:** returns on at least 90% of the 241 days
  (a few gaps allowed). AMMN, listed July 2023, joins only in mid-2024.
- **Two kinds of returns.** To *choose*, only clean one-day returns (as in Phase 1). To *earn*, the
  price carried across gaps: if a stock is suspended for a week and comes back 20% lower, you lose
  that 20%. Dropping that return would hide the loss.
- **No trade on the last day:** nothing is held after it.

### Drift: why the weights don't stay put

Rp10 juta, 50/50 in A and B. A rises 10%, B doesn't move:

```
A: Rp5 juta × 1,10 = Rp5,5 juta      →  5,5 ÷ 10,5 = 52,4%
B: Rp5 juta × 1,00 = Rp5,0 juta      →  5,0 ÷ 10,5 = 47,6%
total Rp10,5 juta
```

You didn't trade, but you now hold more A: winners grow into a bigger share. At the month-end the
split is reset to 50/50 (Rp5,25 juta each): **sell Rp250.000 of A, buy Rp250.000 of B**. That
trading is what rebalancing costs (piece 2). In 2a/2b the weights were held fixed every day, which
is like rebalancing daily for free.

### The numbers

**Per year (compounded growth):**

$$\text{per year} = \left(\frac{\text{end value}}{\text{start value}}\right)^{1/\text{years}} - 1, \qquad \text{years} = \frac{\text{trading days}}{241}$$

Rp10 juta → Rp12,1 juta in 2 years: (12,1 ÷ 10)^(1/2) − 1 = 1,1 − 1 = **10% per year**. Not 10,5%
(2,1 ÷ 2): growth compounds, so year 2 grows on top of year 1.

**Swing, Sharpe, worst fall:** the same as in Phase 1, on the portfolio's daily returns. Sharpe
uses the BI rate in force each day; `config/bi_rate.yaml` starts on 18 Feb 2021, so Sharpe covers
only the days from then.

### Result: equal vs IHSG (29 Dec 2017 → 16 Dec 2026)

Piece 1's numbers, before fees and before the stuck-price rule below:

| | Rp10 juta → | Per year | Swings | Sharpe | Worst fall |
|---|---|---|---|---|---|
| IHSG (yardstick, price only) | Rp7,99 juta | −2,5% | 17,8% | −0,41 | −46,3% (Jan → Nov 2026) |
| Equal, monthly | **Rp26,29 juta** | **+11,4%** | 21,0% | 0,33 | −46,9% (Feb 2019 → Mar 2020) |

| Year | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|
| IHSG | −2,5% | +1,7% | −5,1% | +10,1% | +4,1% | +6,2% | −2,7% | +22,1% | −41,3% |
| Equal | +8,0% | +7,7% | +20,7% | +14,1% | +22,0% | +8,3% | +17,4% | **+61,4%** | −34,4% |

**The IHSG row is a yardstick, not an investment.** IHSG is a number calculated from the prices of
all IDX stocks; nobody can buy it. The row asks "what if Rp10 juta had moved exactly like that
number?": 5.076,00 ÷ 6.355,65 = 0,799 → Rp7,99 juta.

### ⚠ Why this result is too good: survivorship bias and dividends

**Equal beat IHSG in every one of 9 years.** In finance, results that clean are a warning sign.

The database holds **today's** IDX80 (plus 8 former members). A stock is in today's IDX80 largely
**because it went up**. In 2025, several of today's members rose 300–1.100% (RMKE, IMPC, WIFI,
ENRG, HRTA, DEWA); they made it into the index *after* soaring. The equal split gives each of them
the same money as BBCA, so it rides those rockets, but in 2018 nobody could have known which
stocks would be in the 2026 list. And stocks that crashed out of IDX80 before 2026 aren't in the
database at all, so their losses never appear.

So the gap to IHSG is **mostly not skill**. Part of it may be real (equal weight leans to smaller
stocks; IHSG is dominated by a few giants), but this test can't separate the two.

**Dividends tilt it too.** Our stock prices are adjusted, so they include dividends: BBCA's close of
Rp4.380 on 29 Dec 2017 counts as Rp3.499. IHSG leaves dividends out (6.355,65 stays 6.355,65). The
equal split collects them, the yardstick doesn't.

**What still works:** the splits in piece 2 all use the **same** stocks, months and costs, so
comparing them **with each other** is much fairer than comparing any of them with IHSG. Not perfectly
fair, though: the results below show that the bias helps some methods more than others.

**The proper fix** (not done yet): load the past IDX80 lists (IDX publishes them twice a year) into
`index_constituents`, then allow only the stocks that were in IDX80 at each date.

### Trading fees: rebalancing isn't free

| | Buy | Sell |
|---|---|---|
| Broker fee, exchange levy and VAT | 0,15% | 0,15% |
| Final income tax (PPh), even when you sell at a loss | – | 0,10% |
| **Total used here** | **0,15%** | **0,25%** |

These are all-in retail online rates ([Stockbit](https://quasa.io/id/media/ajaib-atau-stockbit-biaya-hampir-sama-data-real-time-membedakan-tagihan),
and [Ajaib](https://investasi.kontan.co.id/news/ajaib-tawarkan-fee-saham-transaksi-paling-murah) below
Rp150 juta a day), checked 22 Dec 2026. Brokers differ. The
[0,1% sales tax](https://ortax.org/jual-saham-saat-rugi-investor-tetap-dipungut-pph-final-0-1-persen)
is the same everywhere; the [exchange levy](https://www.idx.co.id/investor/mekanisme-perdagangan/)
is about 0,043% including VAT. Today's rates are used for all 9 years. Stamp duty (Rp10.000 on
daily confirmations above Rp10 juta) and the gap between buy and sell prices are left out.

**By hand** (the drift example, Rp5,5 juta and Rp5 juta back to 50/50):

```
sell Rp250.000 of A × 0,25% = Rp625
buy  Rp250.000 of B × 0,15% = Rp375
fee                         = Rp1.000
```

**Turnover** = the share of your money that moves to other stocks: Rp250.000 ÷ Rp10,5 juta = 2,4%.

**Stuck prices.** A stock is also left out when its price changed on fewer than half of the past
year's days. DEWA sat at one price for a whole year: its swing is 0, so "calmer gets more" would
divide by zero and put everything into a stock hardly anyone trades.

### Result: the four methods (29 Dec 2017 → 16 Dec 2026, after fees)

| | Rp10 juta → | Per year | Swings | Sharpe | Worst fall |
|---|---|---|---|---|---|
| IHSG (yardstick, price only) | Rp7,99 juta | −2,5% | 17,8% | −0,41 | −46,3% |
| Equal | Rp25,22 juta | +10,9% | 21,1% | 0,31 | −47,6% |
| Inverse volatility | Rp23,77 juta | +10,1% | 19,3% | 0,30 | −44,3% |
| Risk parity | Rp27,99 juta | +12,2% | 18,3% | 0,39 | −41,7% |
| **Minimum-variance** | **Rp34,52 juta** | **+14,8%** | **14,8%** | **0,89** | **−33,7%** |

| | Moved per month | Fees paid | Growth lost per year | Stocks held | Biggest position |
|---|---|---|---|---|---|
| Equal | 4,6% | Rp393.000 | 0,26% | 74 | 2% |
| Inverse volatility | 5,0% | Rp386.000 | 0,28% | 73 | 9% in IMPC |
| Risk parity | 6,1% | Rp503.000 | 0,35% | 73 | 11% in IMPC |
| Minimum-variance | 15,3% | Rp1,20 juta | 0,86% | 22 | **87% in IMPC** |

**Was it the method, or a few lucky stocks?** Minimum-variance once put 87% of the money into IMPC,
because its price barely moved in 2020. IMPC later soared. The same race without the 3 stocks that
earned minimum-variance the most (`uv run quant-rebalance --without IMPC,RMKE,HRTA`):

| | Rp10 juta → | Per year | Swings | Worst fall |
|---|---|---|---|---|
| Equal | Rp23,45 juta | +10,0% | 21,3% | −48,6% |
| Inverse volatility | Rp21,56 juta | +8,9% | 19,7% | −45,7% |
| Risk parity | Rp23,96 juta | +10,2% | 18,8% | −43,4% |
| Minimum-variance | Rp23,25 juta | +9,9% | **17,1%** | **−39,1%** |

(Those 3 were picked knowing the result, so this is a stress test, not a fair second race.)

**What we can say:**

- **The calmer ride held up.** All three methods swung less than equal, on data they hadn't seen,
  with and without the lucky stocks. Minimum-variance was the calmest both times.
- **The higher return did not.** Without 3 stocks, minimum-variance's lead over equal is gone.
- **Survivorship bias does not lift every method equally.** Minimum-variance bets big on a few
  stocks, and here every stock it could pick is one that survived.
- **Nobody would hold 87% in one stock.** That's the "error maximizer" problem again: one quiet
  year looked like safety. Piece 3 tries two fixes.

**Every variant run:** equal without fees Rp25,76 juta; equal without fees and with stuck stocks
allowed (piece 1) Rp26,29 juta; the four methods above; the four without IMPC, RMKE and HRTA. Piece 3
adds the two below, each with and without those 3 stocks, and with the 5 case-study stocks. The 20%
maximum was fixed before its 9-year result was seen, and no other maximum was tried.

### Fixing "87% in one stock"

**What happened.** On 30 Jul 2020 minimum-variance put 86,9% of the money into IMPC. Over the past
year IMPC swung 7,8%; the second calmest of the 64 stocks, HRUM, swung 23,9%. IMPC's price didn't
change at all on 108 of the 241 days. The method sees "very calm" and never asks why.

```
effect on your money = share in the stock × the stock's fall
IMPC falls 30%:        87% × 30% = 26% of all your money lost
with 20% in IMPC:      20% × 30% =  6% lost
```

**Fix 1: a maximum per stock**

```
find the calmest mix, but no stock may get more than 20% of the money
```

By hand, with three independent stocks swinging 10%, 20% and 20%, and a maximum of 50%:

```
no maximum: share = (1 ÷ swing²) ÷ all of them added up       (only when stocks are independent)
            1 ÷ 0,10² = 100,  1 ÷ 0,20² = 25,  1 ÷ 0,20² = 25     added up = 150
            100 ÷ 150 = 66,7%   25 ÷ 150 = 16,7%   25 ÷ 150 = 16,7%
maximum 50%: the first stock stops at 50%; the other two swing the same, so they split the rest:
            50%   25%   25%
```

20% means at least 5 stocks. With 5 stocks or fewer there is nothing left to choose, so it becomes
the equal split.

**Fix 2: Ledoit-Wolf shrinkage**

86 stocks make 86 × 85 ÷ 2 = 3.655 pairs, measured on only 241 days, so some look special by luck.
Shrinkage believes the measurement only partly:

```
new correlation = (1 − pull) × measured correlation + pull × average correlation of all pairs
```

Each stock keeps its own swing. The pull comes from the data:

```
pull = (noise − shared noise) ÷ distance ÷ number of days        (kept between 0 and 1)
noise        = how much each pair's covariance jumps around from day to day
shared noise = the part of that noise the "everyone has the average correlation" picture has too
distance     = how far the measured covariances are from that simple picture, squared and added up
```

Noisy numbers, or a simple picture that is nearly right, give a bigger pull. The 5 stocks of the case
study on 29 Dec 2017: the average of the 10 correlations is 0,239 and the pull comes out at 0,608, so
the measurement counts for 1 − 0,608 = 0,392:

| Pair | Measured | Calculation | New |
|---|---|---|---|
| BBCA and BBRI | 0,364 | 0,392 × 0,364 + 0,608 × 0,239 | **0,288** |
| BBCA and TLKM | 0,217 | 0,392 × 0,217 + 0,608 × 0,239 | **0,231** |
| BBCA and ASII | 0,325 | 0,392 × 0,325 + 0,608 × 0,239 | **0,273** |
| BBCA and ADRO | 0,166 | 0,392 × 0,166 + 0,608 × 0,239 | **0,210** |
| BBRI and TLKM | 0,239 | 0,392 × 0,239 + 0,608 × 0,239 | **0,239** |
| BBRI and ASII | 0,313 | 0,392 × 0,313 + 0,608 × 0,239 | **0,268** |
| BBRI and ADRO | 0,081 | 0,392 × 0,081 + 0,608 × 0,239 | **0,177** |
| TLKM and ASII | 0,325 | 0,392 × 0,325 + 0,608 × 0,239 | **0,273** |
| TLKM and ADRO | 0,164 | 0,392 × 0,164 + 0,608 × 0,239 | **0,210** |
| ASII and ADRO | 0,201 | 0,392 × 0,201 + 0,608 × 0,239 | **0,224** |

Extreme pairs (BBRI and ADRO) move the most, average ones (BBRI and TLKM) hardly at all.
Source: Ledoit & Wolf, "Honey, I Shrunk the Sample Covariance Matrix" (2004).

**The same day again, 30 Jul 2020** (pull 0,444):

| | IMPC | HRUM | DSNG | AMRT |
|---|---|---|---|---|
| Minimum-variance | 86,9% | 4,1% | 3,2% | 1,8% |
| Maximum 20% | **20,0%** | 20,0% | 14,1% | 9,6% |
| Shrunk | **95,7%** | 3,2% | 1,1% | 0,0% |

**Result over 9 years** (29 Dec 2017 → 21 Dec 2026, after fees):

| | Rp10 juta → | Per year | Swings | Worst fall | Fees | Biggest position |
|---|---|---|---|---|---|---|
| Equal | Rp25,70 juta | +11,1% | 21,1% | −47,6% | Rp393.000 | 2% |
| Minimum-variance | Rp34,66 juta | +14,8% | 14,8% | −33,7% | Rp1,20 juta | 87% in IMPC |
| **Maximum 20%** | **Rp39,59 juta** | +16,5% | 15,3% | −34,7% | Rp1,39 juta | **20%** |
| Shrunk | Rp28,10 juta | +12,2% | 14,5% | −32,5% | Rp908.000 | 96% in IMPC |

Without IMPC, RMKE and HRTA:

| | Rp10 juta → | Per year | Swings | Worst fall | Biggest position |
|---|---|---|---|---|---|
| Equal | Rp23,89 juta | +10,2% | 21,3% | −48,6% | 2% |
| Minimum-variance | Rp23,34 juta | +9,9% | 17,0% | −39,1% | 40% in KPIG |
| Maximum 20% | Rp23,11 juta | +9,8% | **15,8%** | −39,5% | **20%** |
| Shrunk | Rp22,16 juta | +9,3% | 17,4% | −38,3% | 45% in KPIG |

**What we can say:**

- **The maximum fixed the problem it was meant to fix.** No position goes above 20%, and the ride
  stays about as calm (15,3% against 14,8%; without the 3 stocks it is even calmer).
- **Its Rp39,59 juta is not proof of a better method.** Without 3 lucky stocks, the lead over equal is
  gone again (Rp23,11 against Rp23,89 juta).
- **Shrinkage did not fix it.** It put even more into one stock (96%), and the biggest position grew in
  64 of 108 months. It changes how stocks move *together*, but the trouble was how calm IMPC looked *on
  its own*. It did cut trading: 13,2% moved per month instead of 15,3%, and lower fees.
- A different kind of shrinkage, one that also pulls each stock's own swing toward the average, might
  do better here. Not tried.


**Code:** `min_variance(cap=…)`, `ledoit_wolf()` and `constant_correlation()` in
[src/quant/portfolio.py](../src/quant/portfolio.py); `METHODS`, `trade()`, `trading()`, `run()`, `allowed()`, `month_ends()`, `per_year()`,
`by_year()` in
[src/quant/rebalance.py](../src/quant/rebalance.py).

---

## Coming next

Added here as each step is built (see [progress.md](progress.md)):

- **EWMA and GARCH volatility**: volatility that reacts to recent days (EWMA) and predicts
  calm and storm periods (GARCH).
- **Filtered historical simulation**: real past days rescaled to today's volatility (passed the
  backtest for 5 of 6 in the fat-tails note).
- **Phase 2c, last piece**: the research note on why the equal split is so hard to beat.
