# Does a clever split beat an equal split on IDX?

Phase 2 research note ([plan.md](../plan.md)), 30 Dec 2026. Formulas with worked examples:
[formulas.md](../formulas.md#testing-the-splits). One year followed step by step with 5 stocks:
[case-study-splits.md](../case-study-splits.md). Progress: [progress.md](../progress.md).

**Question:** you have Rp10 juta and a group of stocks. Is it worth calculating how to split the
money, or is the same amount in every stock just as good?

**Data:** 88 stocks (today's IDX80 plus 8 former members), daily adjusted prices from
`prices_clean`, 29 Dec 2017 → 21 Dec 2026 (9,0 years).

## Short answer

1. **A clever split gives a calmer ride. That held up.** All five calculated splits swung less than
   equal over the 9 years. Year by year, each was calmer in at least 8 of 9 years, even without the
   3 luckiest stocks.
2. **A clever split earning more money is not proven.** Some ended far ahead, but the lead is smaller
   than the noise around it. Without 3 lucky stocks, only risk parity stays ahead, and barely.
3. **Minimum-variance needs a maximum per stock.** Without one it once put 87% into a single stock.
   A 20% maximum fixed that. Ledoit-Wolf shrinkage did not.
4. **All results look better than reality,** because stocks that crashed out of IDX80 are missing.

**Plan check:** "Done when the out-of-sample comparison is done, and you can explain why 1/N is so
hard to beat." Sections 2 and 3 are the comparison, section 5 is the explanation.

---

## 1. How it was tested

```
at the last close of each month:
  look at the past 241 trading days only  →  choose the split  →  pay the fees  →  hold for a month
repeat 108 times
```

- **No peeking:** each choice uses only prices known on that day ("out of sample").
- **Fees:** 0,15% to buy, 0,25% to sell (retail online rates, including the 0,1% sales tax).
- **Which stocks:** those with a year of prices, and a price that changed on at least half of the
  days. That gives 58 stocks at the start and 86 at the end.

The six splits:

| Split | Rule in plain words |
|---|---|
| Equal (1/N) | The same money in every stock |
| Inverse volatility | A stock that swings more gets less money |
| Risk parity | Every stock causes the same share of the total swing |
| Minimum-variance | The mix that would have swung the least over the past year |
| Minimum-variance, max 20% | The same, but no stock may get more than 20% |
| Minimum-variance, shrunk | The same, but extreme correlations are pulled toward the average first (Ledoit-Wolf) |

---

## 2. The race: Rp10 juta over 9 years, after fees

| | Rp10 juta → | Per year | Swing per year | Worst fall | Fees paid | Biggest position |
|---|---|---|---|---|---|---|
| Equal | Rp25,70 juta | +11,1% | 21,1% | −47,6% | Rp393.000 | 2% |
| Inverse volatility | Rp24,13 juta | +10,3% | 19,3% | −44,3% | Rp386.000 | 9% in IMPC |
| Risk parity | Rp28,37 juta | +12,3% | 18,3% | −41,7% | Rp503.000 | 11% in IMPC |
| Minimum-variance | Rp34,66 juta | +14,8% | 14,8% | −33,7% | Rp1,20 juta | **87% in IMPC** |
| Minimum-variance, max 20% | **Rp39,59 juta** | +16,5% | 15,3% | −34,7% | Rp1,39 juta | 20% |
| Minimum-variance, shrunk | Rp28,10 juta | +12,2% | **14,5%** | **−32,5%** | Rp908.000 | **96% in IMPC** |
| *IHSG (yardstick)* | *Rp8,17 juta* | *−2,2%* | *17,8%* | *−46,3%* | – | – |

IHSG can't be bought and leaves out dividends, while the splits include them. Don't read the gap to
IHSG as skill (see Limits).

It is tempting to stop here and call "max 20%" the winner. The next two sections show why that
would be wrong.

---

## 3. Was it the method, or a few lucky stocks?

The same race without IMPC, RMKE and HRTA, the 3 stocks that earned minimum-variance the most:

| | With them | Without them | Swing without them | Worst fall without them |
|---|---|---|---|---|
| Equal | Rp25,70 juta | Rp23,89 juta | 21,3% | −48,6% |
| Inverse volatility | Rp24,13 juta | Rp21,87 juta | 19,7% | −45,7% |
| Risk parity | Rp28,37 juta | **Rp24,28 juta** | 18,7% | −43,4% |
| Minimum-variance | Rp34,66 juta | Rp23,34 juta | 17,0% | −39,1% |
| Minimum-variance, max 20% | Rp39,59 juta | Rp23,11 juta | **15,8%** | −39,5% |
| Minimum-variance, shrunk | Rp28,10 juta | Rp22,16 juta | 17,4% | **−38,3%** |

**The extra money is gone; the calmer ride is still there.** Only risk parity stays ahead of equal,
by Rp390.000 after 9 years.

These 3 stocks were chosen knowing the result, so this is a stress test, not a fair second race.

With only 5 large stocks (BBCA, BBRI, TLKM, ASII, ADRO), equal also finished first: Rp20,15 juta,
against Rp19,07 (inverse volatility), Rp19,75 (risk parity), Rp19,67 (minimum-variance) and Rp18,38
juta (shrunk). "Max 20%" is the equal split there: five stocks at 20% each is the only choice.

---

## 4. Is the lead bigger than luck?

A method can lead after 9 years only because a few months went its way. So compare the lead with
how much it jumps around.

**Formula:**

```
lead of a month = the method's growth that month − equal's growth that month
noise           = how much the monthly leads jump around ÷ √(number of months)
score           = average lead ÷ noise
                  above about +2 or below about −2: hard to explain by luck alone
```

"Jump around" is the standard deviation of the 108 monthly leads, and √108 = 10,39. Growth is
measured in logarithms, so that adding up all months gives the total growth over 9 years.

**Calculation, all stocks:**

| | Average lead | Jumps | Noise = jumps ÷ 10,39 | Score = lead ÷ noise |
|---|---|---|---|---|
| Inverse volatility | −0,058% | 1,11% | 0,107% | **−0,55** |
| Risk parity | +0,092% | 1,46% | 0,141% | **+0,65** |
| Minimum-variance | +0,277% | 4,79% | 0,461% | **+0,60** |
| Minimum-variance, max 20% | +0,400% | 4,41% | 0,424% | **+0,94** |
| Minimum-variance, shrunk | +0,083% | 5,06% | 0,487% | **+0,17** |

**Calculation, without IMPC, RMKE and HRTA:**

| | Average lead | Jumps | Noise = jumps ÷ 10,39 | Score = lead ÷ noise |
|---|---|---|---|---|
| Inverse volatility | −0,082% | 1,07% | 0,103% | **−0,79** |
| Risk parity | +0,015% | 1,41% | 0,135% | **+0,11** |
| Minimum-variance | −0,021% | 4,65% | 0,448% | **−0,05** |
| Minimum-variance, max 20% | −0,031% | 4,31% | 0,414% | **−0,07** |
| Minimum-variance, shrunk | −0,069% | 4,93% | 0,474% | **−0,15** |

(Calculated from unrounded numbers, so the last digit can differ by one.)

**What it means:** no score comes near 2, in either direction. The data can't show that any method
earns more than equal, and it can't show that any earns less.

**How long would it take to know?** The score grows with the square root of time:

```
years needed = years we have × (2 ÷ score)²
max 20%:       9 × (2 ÷ 0,94)² = 9 × 4,53 = about 41 years
```

That is for the best score of all, assuming its lead stays exactly as large.

**The calmer ride is a different story.** In how many of the 9 years did each method swing less than equal?

| | All stocks | Without the 3 stocks |
|---|---|---|
| Inverse volatility | 9 of 9 | 9 of 9 |
| Risk parity | 9 of 9 | 9 of 9 |
| Minimum-variance | 9 of 9 | 8 of 9 |
| Minimum-variance, max 20% | 9 of 9 | 9 of 9 |
| Minimum-variance, shrunk | 9 of 9 | 8 of 9 |

---

## 5. Why equal is so hard to beat

**1. It estimates nothing, so it can't estimate wrongly.** With 86 stocks, minimum-variance needs
86 swings and 86 × 85 ÷ 2 = 3.655 correlations, all measured on 241 days. Some will look special by
luck, and the method goes looking for exactly those.

**2. "Calm last year" is not the same as "safe".** On 30 Jul 2020, minimum-variance put 86,9% into
IMPC. It had swung only 7,8% in a year, but its price hadn't moved at all on 108 of the 241 days.

**3. It always owns the winners.** A few stocks make most of the money, and nobody knows which ones
beforehand. Equal holds a bit of all of them. In 2025, without the 3 lucky stocks, equal made +48,0%
and minimum-variance +8,5%.

**4. It trades less.** Equal lost 0,26% of growth a year to fees; the three minimum-variance versions
lost 0,72–0,90%.

Others found the same elsewhere. DeMiguel, Garlappi and Uppal (2009) tested 14 calculated splits on 7
sets of data, and none was consistently better than 1/N. They estimate that the classic method, which
also predicts returns, would need about 3.000 months of data to beat it with 25 assets.

---

## 6. Two tries at taming minimum-variance

| | Biggest position, 30 Jul 2020 | Biggest position ever | Swing per year | Verdict |
|---|---|---|---|---|
| Plain | 86,9% in IMPC | 87% | 14,8% | Nobody would hold this |
| Maximum 20% | 20,0% in IMPC | 20% | 15,3% | **Fixed it**, and stayed almost as calm |
| Ledoit-Wolf | 95,7% in IMPC | 96% | 14,5% | Did not fix it |

Ledoit-Wolf corrects how stocks move **together**. The problem was how calm IMPC looked **on its
own**, which this version leaves alone. It did reduce trading (13,2% of the money moved per month,
against 15,3%).

Jagannathan and Ma (2003) explain why a simple limit can work so well: limiting the weights does the
same job as reducing the most extreme measured numbers.

---

## 7. What it means for your money

- **Splitting equally is a respectable choice,** not a lazy one.
- **The reason to calculate a split is the ride, not the profit.** At its worst, Rp10 juta at the
  peak became Rp5,24 juta with equal (−47,6%) and Rp6,53 juta with max 20% (−34,7%).
- **Calmer is not safe.** Even the calmest split fell by about a third in the 2020 crash.
- **Distrust a method that loves one stock.** It has usually found a gap in the data.

This is a study of the past, not advice on what to buy.

## Limits

- **Survivorship bias.** Stocks that crashed out of IDX80 before 2026 aren't in the database, so every
  result is too good. It doesn't help all methods equally: minimum-variance bets big on a few stocks,
  and every stock it could pick is one that survived. The fix is to load the past IDX80 lists.
- **One market, one period, one setup.** 9 years on IDX, a 1-year look-back, monthly trading. Other
  settings were not tried.
- **The score in section 4 is a simple test.** It treats months as independent, and it is less
  reliable when a few extreme months matter a lot.
- **Real trading is harder.** Whole lots of 100 shares, the gap between buy and sell prices, and stamp
  duty are left out. Rp10 juta can't really be spread over 74 stocks.

**Every version that was run,** so nobody has to wonder what was hidden:

- equal without fees: Rp26,29 juta with stocks whose price is stuck, Rp25,76 juta without them (to 16 Dec 2026)
- the six splits above on all stocks, without the 3 lucky stocks, and on the 5 large stocks
- the 20% maximum was fixed before its result was seen, and no other maximum was tried
- the test in section 4 was also run on plain percentages: same verdict, scores between −1,22 and +0,76

## Reproduce

```bash
uv run quant-rebalance                            # section 2
uv run quant-rebalance --without IMPC,RMKE,HRTA   # section 3
uv run quant-rebalance BBCA BBRI TLKM ASII ADRO   # section 3, 5 large stocks
```

The numbers change when new prices are downloaded. Section 4, as run for this note:

```python
import numpy as np
from quant.rebalance import BUY_FEE, METHODS, SELL_FEE, load_all, month_ends, run

leave_out = []                      # or ["IMPC", "RMKE", "HRTA"]
prices = load_all()[0].drop(columns=leave_out)
runs = {n: run(prices, rule, n, buy_fee=BUY_FEE, sell_fee=SELL_FEE) for n, rule in METHODS.items()}
growth = {n: np.log(r.value[month_ends(r.value.index)]).diff().dropna() for n, r in runs.items()}
swing = {n: r.returns.groupby(r.returns.index.year).std() for n, r in runs.items()}
for n in list(METHODS)[1:]:
    lead = growth[n] - growth["equal"]
    noise = lead.std() / np.sqrt(len(lead))
    calmer = (swing[n] < swing["equal"]).sum()
    print(f"{n:<20} lead {lead.mean():+.3%}  jumps {lead.std():.2%}  noise {noise:.3%}"
          f"  score {lead.mean() / noise:+.2f}  calmer years {calmer}/{len(swing[n])}")
```

## Sources

- DeMiguel, Garlappi & Uppal (2009),
  ["Optimal Versus Naive Diversification: How Inefficient is the 1/N Portfolio Strategy?"](https://ideas.repec.org/a/oup/rfinst/v22y2009i5p1915-1953.html)
- Jagannathan & Ma (2003),
  ["Risk Reduction in Large Portfolios: Why Imposing the Wrong Constraints Helps"](https://www.nber.org/papers/w8922)
- Ledoit & Wolf (2004), ["Honey, I Shrunk the Sample Covariance Matrix"](https://econ-papers.upf.edu/papers/691.pdf)

The first two are cited from their abstracts and search summaries, not read in full.
