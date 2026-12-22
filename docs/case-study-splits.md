# Case study: 4 ways to split Rp10 juta over 5 stocks

One question from start to finish: **you have Rp10 juta and 5 stocks. How much goes into each, and
what would have happened?** Formulas: [formulas.md](formulas.md), sections "Ways to split" and
"Testing the splits". One stock only: [case-study-bbca.md](case-study-bbca.md).

Stocks: BBCA, BBRI, TLKM, ASII, ADRO. Period: 29 Dec 2017 to 16 Dec 2026, with prices adjusted for
splits and dividends. Fees: buy 0,15%, sell 0,25%. Whole lots of 100 shares are ignored, so this
shows how the methods work, not a plan you could copy. The 5 stocks were also chosen knowing they
are still large companies today, and none of this is investment advice.

## 1. The 4 methods

| Looks at | Method | The question it asks |
|---|---|---|
| nothing | **1. Equal** | How many stocks are there? |
| each stock alone | **2. Inverse volatility** | How bumpy is each stock? |
| how stocks move together | **3. Risk parity** | How much risk does each stock really cause? |
| how stocks move together | **4. Minimum-variance** | Which mix is the calmest? |

Swing, correlation and covariance are **ingredients** the methods use, not methods.

## 2. Small examples, one idea each

### Inverse volatility: a stock that shakes more gets less money

CALM swings 10% a year, WILD swings 30%.

**Formula:**

```
score of a stock = 1 ÷ its yearly swing
share of a stock = its score ÷ all the scores added up
```

**Calculation:**

```
CALM: 1 ÷ 10 = 0,1000   →  0,1000 ÷ 0,1333 = 75%  = Rp7,5 juta
WILD: 1 ÷ 30 = 0,0333   →  0,0333 ÷ 0,1333 = 25%  = Rp2,5 juta
total        = 0,1333

check: Rp7,5 juta × 10% = Rp750.000
       Rp2,5 juta × 30% = Rp750.000   both shake your money equally ✓
```

### Risk parity: two stocks that move together are partly one bet

BANK A, BANK B and COAL all swing 20%. The banks move together (correlation 0,8); COAL moves on its
own. Inverse volatility can't see that, so it gives each a third.

**Formula:**

```
covariance of two stocks          = correlation × swing of the first × swing of the second
how a stock moves with the mix    = (share of each stock × its covariance with this stock), added up
the stock's part of the risk      = its own share × how it moves with the mix
the risk it causes, in %          = its part ÷ all the parts added up
```

**Calculation** with a third (0,3333) in each. The banks' covariance is 0,8 × 0,20 × 0,20 = 0,032, and
each stock with itself is 1 × 0,20 × 0,20 = 0,040:

```
BANK A moves with the mix = 0,3333×0,040 (BANK A) + 0,3333×0,032 (BANK B) + 0,3333×0 (COAL) = 0,02400
BANK A's part             = 0,3333 × 0,02400 = 0,00800      (BANK B: the same)
COAL's part               = 0,3333 × (0,3333 × 0,040)  = 0,00444
all parts                 = 0,00800 + 0,00800 + 0,00444 = 0,02044
BANK A causes 0,00800 ÷ 0,02044 = 39%,  COAL causes 0,00444 ÷ 0,02044 = 22%
```

| | Inverse volatility: money | Risk it causes | Risk parity: money | Risk it causes |
|---|---|---|---|---|
| BANK A | 33% | 39% | **30%** | 33% |
| BANK B | 33% | 39% | **30%** | 33% |
| COAL | 33% | 22% | **40%** | 33% |

A stock causing too much risk gets a bit less money, one causing too little gets a bit more, and it
repeats until they match.

### Minimum-variance: the mix that shakes the least

CALM and WILD again, moving independently (correlation 0).

**Formula** (for two stocks with correlation 0):

```
swing of the mix = √( (share of CALM × swing of CALM)² + (share of WILD × swing of WILD)² )
```

**Calculation** for 90 / 10:

```
√( (0,90 × 10)² + (0,10 × 30)² ) = √( 81 + 9 ) = √90 = 9,5%
```

The same for other mixes:

| CALM / WILD | The whole mix swings |
|---|---|
| 50 / 50 | 15,8% |
| 75 / 25 (inverse volatility's answer) | 10,6% |
| **90 / 10** | **9,5%** ← lowest |
| 100 / 0 | 10,0% |

A little WILD is calmer than none, because the two sometimes cancel each other out. The danger: it
can put almost everything into one stock that only *looked* calm.

## 3. The first split, 29 Dec 2017: every step, all 5 stocks

Every number below comes from the one before it, starting from prices. The computer keeps all the
decimals, so redoing a line with the rounded numbers can differ in the last digit.

### Step 1: daily return

```
daily return = today's price ÷ yesterday's price − 1
```

241 daily returns per stock, 29 Dec 2016 to 29 Dec 2017. One day as an example, 28 Dec 2017:

| Stock | Price 27 Dec | Price 28 Dec | Calculation | Daily return |
|---|---|---|---|---|
| BBCA | 3.438,94 | 3.502,84 | 3.502,84 ÷ 3.438,94 − 1 | +1,858% |
| BBRI | 2.021,66 | 2.067,21 | 2.067,21 ÷ 2.021,66 − 1 | +2,254% |
| TLKM | 2.670,79 | 2.726,69 | 2.726,69 ÷ 2.670,79 − 1 | +2,093% |
| ASII | 4.846,69 | 4.787,22 | 4.787,22 ÷ 4.846,69 − 1 | −1,227% |
| ADRO | 455,34 | 454,14 | 454,14 ÷ 455,34 − 1 | −0,264% |

### Step 2: how far each day is from the stock's average day, squared

```
average day   = all 241 daily returns added up ÷ 241
distance      = daily return − average day
squared       = distance × distance
```

The same day, 28 Dec 2017:

| Stock | Daily return | Average day | Distance | Squared |
|---|---|---|---|---|
| BBCA | +1,858% | +0,154% | +1,705% | 0,0002906 |
| BBRI | +2,254% | +0,202% | +2,052% | 0,0004211 |
| TLKM | +2,093% | +0,084% | +2,009% | 0,0004038 |
| ASII | −1,227% | +0,037% | −1,264% | 0,0001598 |
| ADRO | −0,264% | +0,073% | −0,336% | 0,0000113 |

Do this for all 241 days and add the squares up.

### Step 3: yearly swing

```
average square = all 241 squares added up ÷ 240      (number of days − 1)
daily swing    = √(average square)
yearly swing   = daily swing × √241                  (√241 = 15,524)
```

| Stock | Squares added up | ÷ 240 | √ = daily swing | × 15,524 = yearly swing |
|---|---|---|---|---|
| BBCA | 0,034936 | 0,00014557 | 1,207% | **18,73%** |
| BBRI | 0,042804 | 0,00017835 | 1,335% | **20,73%** |
| TLKM | 0,039563 | 0,00016484 | 1,284% | **19,93%** |
| ASII | 0,048107 | 0,00020045 | 1,416% | **21,98%** |
| ADRO | 0,111090 | 0,00046288 | 2,151% | **33,40%** |

### Step 4: inverse volatility, from swing to rupiah

```
score = 1 ÷ yearly swing                 (written as a decimal: 18,73% = 0,1873)
share = score ÷ all the scores added up
money = share × Rp10.000.000
```

**4a. The score of each stock**

| Stock | Calculation | Score |
|---|---|---|
| BBCA | 1 ÷ 0,1873 | 5,339 |
| BBRI | 1 ÷ 0,2073 | 4,823 |
| TLKM | 1 ÷ 0,1993 | 5,017 |
| ASII | 1 ÷ 0,2198 | 4,550 |
| ADRO | 1 ÷ 0,3340 | 2,994 |
| **All scores added up** | 5,339 + 4,823 + 5,017 + 4,550 + 2,994 | **22,723** |

**4b. The share and the money of each stock**

| Stock | Calculation | Share | × Rp10.000.000 |
|---|---|---|---|
| BBCA | 5,339 ÷ 22,723 | **23,50%** | Rp2.349.559 |
| BBRI | 4,823 ÷ 22,723 | **21,23%** | Rp2.122.672 |
| TLKM | 5,017 ÷ 22,723 | **22,08%** | Rp2.207.912 |
| ASII | 4,550 ÷ 22,723 | **20,02%** | Rp2.002.250 |
| ADRO | 2,994 ÷ 22,723 | **13,18%** | Rp1.317.607 |
| **Added up** |  | 100% | Rp10.000.000 |

**4c. Check:** share × yearly swing must be the same for every stock.

| Stock | Calculation | = |
|---|---|---|
| BBCA | 23,50% × 18,73% | 4,40% ✓ |
| BBRI | 21,23% × 20,73% | 4,40% ✓ |
| TLKM | 22,08% × 19,93% | 4,40% ✓ |
| ASII | 20,02% × 21,98% | 4,40% ✓ |
| ADRO | 13,18% × 33,40% | 4,40% ✓ |

Inverse volatility is finished here. The next two methods also need to know how stocks move together.

### Step 5: correlation and covariance of every pair

```
product of one day = distance of stock A that day × distance of stock B that day     (distances: step 2)
correlation        = all 241 products added up ÷ √( squares of A added up × squares of B added up )
covariance         = correlation × yearly swing of A × yearly swing of B
```

| Pair | Products added up | Correlation: calculation | Correlation | Covariance: calculation | Covariance |
|---|---|---|---|---|---|
| BBCA and BBCA | 0,034936 | 0,034936 ÷ √(0,034936 × 0,034936) | 1,0000 | 1,0000 × 0,1873 × 0,1873 | **0,03508** |
| BBCA and BBRI | 0,014084 | 0,014084 ÷ √(0,034936 × 0,042804) | 0,3642 | 0,3642 × 0,1873 × 0,2073 | **0,01414** |
| BBCA and TLKM | 0,008063 | 0,008063 ÷ √(0,034936 × 0,039563) | 0,2169 | 0,2169 × 0,1873 × 0,1993 | **0,00810** |
| BBCA and ASII | 0,013320 | 0,013320 ÷ √(0,034936 × 0,048107) | 0,3249 | 0,3249 × 0,1873 × 0,2198 | **0,01338** |
| BBCA and ADRO | 0,010326 | 0,010326 ÷ √(0,034936 × 0,111090) | 0,1657 | 0,1657 × 0,1873 × 0,3340 | **0,01037** |
| BBRI and BBRI | 0,042804 | 0,042804 ÷ √(0,042804 × 0,042804) | 1,0000 | 1,0000 × 0,2073 × 0,2073 | **0,04298** |
| BBRI and TLKM | 0,009841 | 0,009841 ÷ √(0,042804 × 0,039563) | 0,2391 | 0,2391 × 0,2073 × 0,1993 | **0,00988** |
| BBRI and ASII | 0,014187 | 0,014187 ÷ √(0,042804 × 0,048107) | 0,3126 | 0,3126 × 0,2073 × 0,2198 | **0,01425** |
| BBRI and ADRO | 0,005567 | 0,005567 ÷ √(0,042804 × 0,111090) | 0,0807 | 0,0807 × 0,2073 × 0,3340 | **0,00559** |
| TLKM and TLKM | 0,039563 | 0,039563 ÷ √(0,039563 × 0,039563) | 1,0000 | 1,0000 × 0,1993 × 0,1993 | **0,03973** |
| TLKM and ASII | 0,014167 | 0,014167 ÷ √(0,039563 × 0,048107) | 0,3247 | 0,3247 × 0,1993 × 0,2198 | **0,01423** |
| TLKM and ADRO | 0,010844 | 0,010844 ÷ √(0,039563 × 0,111090) | 0,1636 | 0,1636 × 0,1993 × 0,3340 | **0,01089** |
| ASII and ASII | 0,048107 | 0,048107 ÷ √(0,048107 × 0,048107) | 1,0000 | 1,0000 × 0,2198 × 0,2198 | **0,04831** |
| ASII and ADRO | 0,014684 | 0,014684 ÷ √(0,048107 × 0,111090) | 0,2009 | 0,2009 × 0,2198 × 0,3340 | **0,01475** |
| ADRO and ADRO | 0,111090 | 0,111090 ÷ √(0,111090 × 0,111090) | 1,0000 | 1,0000 × 0,3340 × 0,3340 | **0,11155** |

### Step 6: risk parity, from 20% each to the final shares

```
how a stock moves with the mix = (share of each stock × covariance with that stock), added up
its part of the risk           = its own share × how it moves with the mix
risk it causes                 = its part ÷ all the parts added up
new share, before resizing     = old share × √(20% ÷ risk it causes)
new share                      = that ÷ all five added up        (so the shares total 100%)
```

**Round 1, starting from 20% each. How each stock moves with the mix:**

| This stock | BBCA's share × covariance | BBRI's share × covariance | TLKM's share × covariance | ASII's share × covariance | ADRO's share × covariance | Added up = how it moves with the mix |
|---|---|---|---|---|---|---|
| BBCA | 20,00% × 0,03508 | 20,00% × 0,01414 | 20,00% × 0,00810 | 20,00% × 0,01338 | 20,00% × 0,01037 | **0,01621** |
| BBRI | 20,00% × 0,01414 | 20,00% × 0,04298 | 20,00% × 0,00988 | 20,00% × 0,01425 | 20,00% × 0,00559 | **0,01737** |
| TLKM | 20,00% × 0,00810 | 20,00% × 0,00988 | 20,00% × 0,03973 | 20,00% × 0,01423 | 20,00% × 0,01089 | **0,01656** |
| ASII | 20,00% × 0,01338 | 20,00% × 0,01425 | 20,00% × 0,01423 | 20,00% × 0,04831 | 20,00% × 0,01475 | **0,02098** |
| ADRO | 20,00% × 0,01037 | 20,00% × 0,00559 | 20,00% × 0,01089 | 20,00% × 0,01475 | 20,00% × 0,11155 | **0,03063** |

**How much risk each stock causes:**

| Stock | Its share × how it moves with the mix | Its part of the risk | ÷ all parts = risk it causes |
|---|---|---|---|
| BBCA | 20,00% × 0,01621 | 0,00324 | 15,9% |
| BBRI | 20,00% × 0,01737 | 0,00347 | 17,1% |
| TLKM | 20,00% × 0,01656 | 0,00331 | 16,3% |
| ASII | 20,00% × 0,02098 | 0,00420 | 20,6% |
| ADRO | 20,00% × 0,03063 | 0,00613 | 30,1% |
| **All parts added up** |  | **0,02035** | 100% |

ADRO (30,1%) and ASII (20,6%) cause more than 20%, so they get less money. BBCA, BBRI and TLKM cause
less than 20%, so they get more. **New shares:**

| Stock | Calculation | Before resizing | ÷ 102,23% = new share |
|---|---|---|---|
| BBCA | 20% × √(20% ÷ 15,93%) | 22,41% | **21,92%** |
| BBRI | 20% × √(20% ÷ 17,07%) | 21,65% | **21,18%** |
| TLKM | 20% × √(20% ÷ 16,28%) | 22,17% | **21,69%** |
| ASII | 20% × √(20% ÷ 20,62%) | 19,70% | **19,27%** |
| ADRO | 20% × √(20% ÷ 30,10%) | 16,30% | **15,95%** |
| **Added up** |  | 102,23% | 100% |

**Repeat with the new shares.** Each cell is the share of the money, then the risk it causes:

|  | BBCA | BBRI | TLKM | ASII | ADRO |
|---|---|---|---|---|---|
| Start | 20,00% → 15,9% | 20,00% → 17,1% | 20,00% → 16,3% | 20,00% → 20,6% | 20,00% → 30,1% |
| After round 1 | 21,92% → 18,9% | 21,18% → 19,7% | 21,69% → 19,0% | 19,27% → 20,6% | 15,95% → 21,8% |
| After round 2 | 22,47% → 19,7% | 21,26% → 20,0% | 22,15% → 19,7% | 18,91% → 20,3% | 15,21% → 20,4% |
| After round 3 | 22,64% → 19,9% | 21,24% → 20,0% | 22,30% → 19,9% | 18,77% → 20,1% | 15,06% → 20,1% |
| After round 4 | 22,70% → 20,0% | 21,22% → 20,0% | 22,34% → 20,0% | 18,71% → 20,0% | 15,03% → 20,0% |
| After round 5 | 22,72% → 20,0% | 21,22% → 20,0% | 22,36% → 20,0% | 18,69% → 20,0% | 15,02% → 20,0% |
| After round 6 | 22,72% → 20,0% | 21,21% → 20,0% | 22,36% → 20,0% | 18,69% → 20,0% | 15,02% → 20,0% |

**Final shares and check.** All five stocks, not only BBCA:

| This stock | BBCA's share × covariance | BBRI's share × covariance | TLKM's share × covariance | ASII's share × covariance | ADRO's share × covariance | Added up = how it moves with the mix |
|---|---|---|---|---|---|---|
| BBCA | 22,73% × 0,03508 | 21,21% × 0,01414 | 22,36% × 0,00810 | 18,68% × 0,01338 | 15,02% × 0,01037 | **0,01684** |
| BBRI | 22,73% × 0,01414 | 21,21% × 0,04298 | 22,36% × 0,00988 | 18,68% × 0,01425 | 15,02% × 0,00559 | **0,01804** |
| TLKM | 22,73% × 0,00810 | 21,21% × 0,00988 | 22,36% × 0,03973 | 18,68% × 0,01423 | 15,02% × 0,01089 | **0,01711** |
| ASII | 22,73% × 0,01338 | 21,21% × 0,01425 | 22,36% × 0,01423 | 18,68% × 0,04831 | 15,02% × 0,01475 | **0,02048** |
| ADRO | 22,73% × 0,01037 | 21,21% × 0,00559 | 22,36% × 0,01089 | 18,68% × 0,01475 | 15,02% × 0,11155 | **0,02548** |

| Stock | Its share × how it moves with the mix | Its part of the risk | ÷ all parts = risk it causes |
|---|---|---|---|
| BBCA | 22,73% × 0,01684 | 0,00383 | 20,0% |
| BBRI | 21,21% × 0,01804 | 0,00383 | 20,0% |
| TLKM | 22,36% × 0,01711 | 0,00383 | 20,0% |
| ASII | 18,68% × 0,02048 | 0,00383 | 20,0% |
| ADRO | 15,02% × 0,02548 | 0,00383 | 20,0% |
| **All parts added up** |  | **0,01913** | 100% |

Every stock causes 20% of the risk ✓. The swing of this mix is √(all parts added up) = √0,01913 = **13,83%**.

The code (`risk_parity` in `src/quant/portfolio.py`) adjusts in a safer way that also works with 80
stocks, but it lands on the same shares.

### Step 7: minimum-variance, from 20% each to the final shares

```
how a stock moves with the mix = the same formula as in step 6
swing of the mix               = √( its share × how it moves with the mix, added up for all 5 stocks )
rule                           = take 1 percentage point from the stock that moves MOST with the mix,
                                 give it to the stock that moves LEAST; stop when the swing no longer falls
```

**The start** is the same first table as in step 6: ADRO moves most with the mix (0,03063) and BBCA
least (0,01621). So the first move is 1 point from ADRO to BBCA.

| Moves made | BBCA | BBRI | TLKM | ASII | ADRO | Swing of the mix | Moves most → gives 1 point | Moves least → gets 1 point |
|---|---|---|---|---|---|---|---|---|
| 0 | 20% | 20% | 20% | 20% | 20% | 14,266% | ADRO (0,03063) | BBCA (0,01621) |
| 1 | 21% | 20% | 20% | 20% | 19% | 14,169% | ADRO (0,02962) | BBCA (0,01646) |
| 2 | 22% | 20% | 20% | 20% | 18% | 14,080% | ADRO (0,02861) | TLKM (0,01651) |
| 3 | 22% | 20% | 21% | 20% | 17% | 13,998% | ADRO (0,02760) | BBCA (0,01668) |
| 4 | 23% | 20% | 21% | 20% | 16% | 13,925% | ADRO (0,02659) | TLKM (0,01677) |
| 5 | 23% | 20% | 22% | 20% | 15% | 13,859% | ADRO (0,02558) | BBCA (0,01691) |
| 6 | 24% | 20% | 22% | 20% | 14% | 13,801% | ADRO (0,02457) | TLKM (0,01703) |
| 7 | 24% | 20% | 23% | 20% | 13% | 13,751% | ADRO (0,02356) | BBCA (0,01713) |
| 8 | 25% | 20% | 23% | 20% | 12% | 13,708% | ADRO (0,02255) | TLKM (0,01729) |
| 9 | 25% | 20% | 24% | 20% | 11% | 13,675% | ADRO (0,02154) | BBCA (0,01736) |
| 10 | 26% | 20% | 24% | 20% | 10% | 13,649% | ASII (0,02088) | TLKM (0,01755) |
| 11 | 26% | 20% | 25% | 19% | 10% | 13,626% | ASII (0,02054) | BBCA (0,01755) |
| 12 | 27% | 20% | 25% | 18% | 10% | 13,607% | ADRO (0,02045) | TLKM (0,01774) |
| 13 | 27% | 20% | 26% | 18% | 9% | 13,591% | ASII (0,02018) | BBCA (0,01775) |
| 14 | 28% | 20% | 26% | 17% | 9% | 13,576% | ASII (0,01983) | BBCA (0,01796) |
| 15 | 29% | 20% | 26% | 16% | 9% | 13,564% | ASII (0,01948) | TLKM (0,01791) |
| 16 | 29% | 20% | 27% | 15% | 9% | 13,555% | ADRO (0,01932) | BBRI (0,01801) |
| 17 | 29% | 21% | 27% | 15% | 8% | 13,550% | ASII (0,01914) | TLKM (0,01815) |
| 18 | 29% | 21% | 28% | 14% | 8% | 13,545% | ASII (0,01880) | BBCA (0,01811) |
| 19 | 30% | 21% | 28% | 13% | 8% | 13,542% | ASII (0,01845) | ADRO (0,01817) |

In the last row, one more move would make the swing bigger, so it stops. The computer uses a
ready-made solver that also moves fractions of a point, which gives the exact answer:

**Final shares and check.** Every stock must move with the mix by the same amount:

| This stock | BBCA's share × covariance | BBRI's share × covariance | TLKM's share × covariance | ASII's share × covariance | ADRO's share × covariance | Added up = how it moves with the mix |
|---|---|---|---|---|---|---|
| BBCA | 30,06% × 0,03508 | 21,07% × 0,01414 | 28,01% × 0,00810 | 12,68% × 0,01338 | 8,18% × 0,01037 | **0,01834** |
| BBRI | 30,06% × 0,01414 | 21,07% × 0,04298 | 28,01% × 0,00988 | 12,68% × 0,01425 | 8,18% × 0,00559 | **0,01834** |
| TLKM | 30,06% × 0,00810 | 21,07% × 0,00988 | 28,01% × 0,03973 | 12,68% × 0,01423 | 8,18% × 0,01089 | **0,01834** |
| ASII | 30,06% × 0,01338 | 21,07% × 0,01425 | 28,01% × 0,01423 | 12,68% × 0,04831 | 8,18% × 0,01475 | **0,01834** |
| ADRO | 30,06% × 0,01037 | 21,07% × 0,00559 | 28,01% × 0,01089 | 12,68% × 0,01475 | 8,18% × 0,11155 | **0,01834** |

**The swing of this mix:**

| Stock | Its share × how it moves with the mix | = |
|---|---|---|
| BBCA | 30,06% × 0,01834 | 0,00551 |
| BBRI | 21,07% × 0,01834 | 0,00386 |
| TLKM | 28,01% × 0,01834 | 0,00514 |
| ASII | 12,68% × 0,01834 | 0,00233 |
| ADRO | 8,18% × 0,01834 | 0,00150 |
| **Added up** |  | **0,01834** |

√0,01834 = **13,54%**, the lowest of the four methods.

### Step 8: the four splits together

**Equal** needs no steps: 100% ÷ 5 stocks = 20% each.

| Method | BBCA | BBRI | TLKM | ASII | ADRO | Swing of the mix, past year |
|---|---|---|---|---|---|---|
| Equal | 20,0% | 20,0% | 20,0% | 20,0% | 20,0% | 14,27% |
| Inverse volatility | 23,5% | 21,2% | 22,1% | 20,0% | 13,2% | 13,77% |
| Risk parity | 22,7% | 21,2% | 22,4% | 18,7% | 15,0% | 13,83% |
| Minimum-variance | 30,1% | 21,1% | 28,0% | 12,7% | 8,2% | 13,54% |

### Step 9: what each split earned in January 2018

```
growth of the mix = (share of each stock × that stock's price change), added up
```

| Method | BBCA (+3,77%) | BBRI (+1,65%) | TLKM (−10,14%) | ASII (+2,41%) | ADRO (+31,72%) | Added up |
|---|---|---|---|---|---|---|
| Equal | 20,0% → +0,75% | 20,0% → +0,33% | 20,0% → −2,03% | 20,0% → +0,48% | 20,0% → +6,34% | **+5,88%** |
| Inverse volatility | 23,5% → +0,89% | 21,2% → +0,35% | 22,1% → −2,24% | 20,0% → +0,48% | 13,2% → +4,18% | **+3,66%** |
| Risk parity | 22,7% → +0,86% | 21,2% → +0,35% | 22,4% → −2,27% | 18,7% → +0,45% | 15,0% → +4,76% | **+4,15%** |
| Minimum-variance | 30,1% → +1,13% | 21,1% → +0,35% | 28,0% → −2,84% | 12,7% → +0,31% | 8,2% → +2,59% | **+1,54%** |

The price change is in brackets; each cell is the share, then what it added to the growth.

## 4. One month in rupiah (equal)

**Formula:**

```
buying fee       = money put into stocks × 0,15%
value of a stock = money in it × (1 + its price change)
reset fee        = money sold × 0,25% + money bought × 0,15%
next month       = value of all stocks − reset fee
```

**Calculation:**

```
29 Dec 2017   start                              Rp10.000.000
              buying fee 0,15%                 −    Rp14.978
              in stocks                          Rp9.985.022   = Rp1.997.004 each
January       the 5 stocks grow 5,88% together   Rp10.572.349
31 Jan 2018   sell Rp516.406 of ADRO (it rose 31,72%), buy the other four
              fee: 516.406 × 0,25% + 514.342 × 0,15%  = Rp2.063
              into February                      Rp10.570.287   = Rp2.114.057 each
```

The profit so far, Rp570.287, is only on paper: by the end of March it was a Rp225.064 loss.

## 5. The whole of 2018, method by method

What each stock did (the same for every method):

| Month | BBCA | BBRI | TLKM | ASII | ADRO |
|---|---|---|---|---|---|
| Jan | +3,8% | +1,6% | −10,1% | +2,4% | +31,7% |
| Feb | +2,0% | +2,2% | +0,3% | −5,0% | −4,1% |
| Mar | +0,5% | −4,8% | −10,0% | −9,6% | −9,4% |
| Apr | −4,4% | −7,8% | +6,4% | −2,1% | −13,8% |
| May | +2,7% | −4,3% | −3,9% | −1,7% | +6,5% |
| Jun | −5,4% | −7,8% | +6,5% | −4,3% | −5,0% |
| Jul | +8,4% | +8,1% | −4,8% | +8,3% | +6,4% |
| Aug | +6,6% | +3,6% | −2,2% | +1,4% | −2,1% |
| Sep | −2,6% | −0,9% | +4,3% | +1,4% | −1,6% |
| Oct | −2,1% | 0,0% | +5,8% | +8,4% | −10,1% |
| Nov | +10,1% | +14,9% | −4,4% | +8,2% | −22,1% |
| Dec | +0,1% | +1,1% | +1,9% | −3,8% | −2,8% |
| **Whole year** | **+20,0%** | **+3,6%** | **−11,6%** | **+1,8%** | **−30,4%** |

In the tables below, the stock columns are the share of the money at the start of the month.
"Money at the end" is after the reset fee. Rounded, so some rows add up to 99% or 101%.

### Equal: back to 20% each, every month

| Month | BBCA | BBRI | TLKM | ASII | ADRO | Growth | Money at the end |
|---|---|---|---|---|---|---|---|
| Jan | 20% | 20% | 20% | 20% | 20% | +5,9% | Rp10.570.287 |
| Feb | 20% | 20% | 20% | 20% | 20% | −0,9% | Rp10.470.556 |
| Mar | 20% | 20% | 20% | 20% | 20% | −6,6% | Rp9.774.936 |
| Apr | 20% | 20% | 20% | 20% | 20% | −4,4% | Rp9.348.398 |
| May | 20% | 20% | 20% | 20% | 20% | −0,1% | Rp9.334.510 |
| Jun | 20% | 20% | 20% | 20% | 20% | −3,2% | Rp9.034.290 |
| Jul | 20% | 20% | 20% | 20% | 20% | +5,3% | Rp9.511.264 |
| Aug | 20% | 20% | 20% | 20% | 20% | +1,4% | Rp9.647.543 |
| Sep | 20% | 20% | 20% | 20% | 20% | +0,1% | Rp9.656.851 |
| Oct | 20% | 20% | 20% | 20% | 20% | +0,4% | Rp9.694.821 |
| Nov | 20% | 20% | 20% | 20% | 20% | +1,4% | Rp9.823.619 |
| Dec | 20% | 20% | 20% | 20% | 20% | −0,7% | Rp9.755.586 |

### Inverse volatility: (1 ÷ swing) ÷ total, every month

BBRI's swing rose from 20,7% to 33,9% during the year, so its share fell.

**Where each month's shares come from.** Swings are measured again over the latest 241 days, then step 4 is
repeated: 1 ÷ swing = score, score ÷ all scores = share.

| Month | BBCA: 1 ÷ swing = score | BBRI: 1 ÷ swing = score | TLKM: 1 ÷ swing = score | ASII: 1 ÷ swing = score | ADRO: 1 ÷ swing = score | All scores | BBCA's share |
|---|---|---|---|---|---|---|---|
| Jan | 1 ÷ 0,187 = 5,34 | 1 ÷ 0,207 = 4,82 | 1 ÷ 0,199 = 5,02 | 1 ÷ 0,220 = 4,55 | 1 ÷ 0,334 = 2,99 | 22,72 | 5,34 ÷ 22,72 = 23% |
| Feb | 1 ÷ 0,182 = 5,50 | 1 ÷ 0,220 = 4,55 | 1 ÷ 0,208 = 4,80 | 1 ÷ 0,219 = 4,56 | 1 ÷ 0,360 = 2,78 | 22,20 | 5,50 ÷ 22,20 = 25% |
| Mar | 1 ÷ 0,186 = 5,37 | 1 ÷ 0,222 = 4,49 | 1 ÷ 0,210 = 4,77 | 1 ÷ 0,225 = 4,44 | 1 ÷ 0,364 = 2,74 | 21,82 | 5,37 ÷ 21,82 = 25% |
| Apr | 1 ÷ 0,190 = 5,26 | 1 ÷ 0,226 = 4,42 | 1 ÷ 0,219 = 4,56 | 1 ÷ 0,222 = 4,50 | 1 ÷ 0,379 = 2,64 | 21,39 | 5,26 ÷ 21,39 = 25% |
| May | 1 ÷ 0,182 = 5,49 | 1 ÷ 0,227 = 4,41 | 1 ÷ 0,212 = 4,71 | 1 ÷ 0,217 = 4,61 | 1 ÷ 0,366 = 2,74 | 21,95 | 5,49 ÷ 21,95 = 25% |
| Jun | 1 ÷ 0,182 = 5,49 | 1 ÷ 0,259 = 3,86 | 1 ÷ 0,225 = 4,45 | 1 ÷ 0,233 = 4,30 | 1 ÷ 0,374 = 2,68 | 20,77 | 5,49 ÷ 20,77 = 26% |
| Jul | 1 ÷ 0,198 = 5,06 | 1 ÷ 0,274 = 3,65 | 1 ÷ 0,242 = 4,13 | 1 ÷ 0,236 = 4,25 | 1 ÷ 0,386 = 2,59 | 19,68 | 5,06 ÷ 19,68 = 26% |
| Aug | 1 ÷ 0,210 = 4,77 | 1 ÷ 0,287 = 3,49 | 1 ÷ 0,254 = 3,94 | 1 ÷ 0,252 = 3,97 | 1 ÷ 0,409 = 2,45 | 18,61 | 4,77 ÷ 18,61 = 26% |
| Sep | 1 ÷ 0,214 = 4,68 | 1 ÷ 0,315 = 3,17 | 1 ÷ 0,274 = 3,65 | 1 ÷ 0,276 = 3,62 | 1 ÷ 0,411 = 2,43 | 17,56 | 4,68 ÷ 17,56 = 27% |
| Oct | 1 ÷ 0,215 = 4,65 | 1 ÷ 0,325 = 3,07 | 1 ÷ 0,290 = 3,45 | 1 ÷ 0,293 = 3,41 | 1 ÷ 0,402 = 2,49 | 17,07 | 4,65 ÷ 17,07 = 27% |
| Nov | 1 ÷ 0,219 = 4,56 | 1 ÷ 0,337 = 2,97 | 1 ÷ 0,301 = 3,32 | 1 ÷ 0,298 = 3,36 | 1 ÷ 0,407 = 2,46 | 16,67 | 4,56 ÷ 16,67 = 27% |
| Dec | 1 ÷ 0,218 = 4,59 | 1 ÷ 0,339 = 2,95 | 1 ÷ 0,309 = 3,24 | 1 ÷ 0,298 = 3,35 | 1 ÷ 0,428 = 2,34 | 16,47 | 4,59 ÷ 16,47 = 28% |

**The result:**

| Month | BBCA | BBRI | TLKM | ASII | ADRO | Growth | Money at the end |
|---|---|---|---|---|---|---|---|
| Jan | 23% | 21% | 22% | 20% | 13% | +3,7% | Rp10.348.519 |
| Feb | 25% | 20% | 22% | 21% | 13% | −0,6% | Rp10.290.915 |
| Mar | 25% | 21% | 22% | 20% | 13% | −6,2% | Rp9.655.826 |
| Apr | 25% | 21% | 21% | 21% | 12% | −3,5% | Rp9.318.448 |
| May | 25% | 20% | 21% | 21% | 12% | −0,6% | Rp9.264.600 |
| Jun | 26% | 19% | 21% | 21% | 13% | −3,0% | Rp8.983.682 |
| Jul | 26% | 19% | 21% | 22% | 13% | +5,3% | Rp9.458.472 |
| Aug | 26% | 19% | 21% | 21% | 13% | +1,9% | Rp9.637.246 |
| Sep | 27% | 18% | 21% | 21% | 14% | +0,1% | Rp9.644.639 |
| Oct | 27% | 18% | 20% | 20% | 15% | +0,8% | Rp9.721.647 |
| Nov | 27% | 18% | 20% | 20% | 15% | +2,9% | Rp10.006.683 |
| Dec | 28% | 18% | 20% | 20% | 14% | −0,6% | Rp9.950.280 |

### Risk parity: adjust until each stock causes 20% of the risk

ADRO gets a bit more than with inverse volatility, because it rarely moves with the other four.
January's shares are worked out in section 3, step 6. The other months repeat steps 1 to 3, 5 and 6 with
that month's latest 241 days; only their results are shown here.

| Month | BBCA | BBRI | TLKM | ASII | ADRO | Growth | Money at the end |
|---|---|---|---|---|---|---|---|
| Jan | 23% | 21% | 22% | 19% | 15% | +4,2% | Rp10.397.364 |
| Feb | 24% | 20% | 22% | 19% | 14% | −0,6% | Rp10.338.918 |
| Mar | 24% | 20% | 23% | 19% | 14% | −6,3% | Rp9.690.960 |
| Apr | 24% | 20% | 22% | 20% | 14% | −3,5% | Rp9.349.092 |
| May | 25% | 19% | 23% | 20% | 14% | −0,5% | Rp9.300.889 |
| Jun | 25% | 18% | 22% | 20% | 15% | −2,9% | Rp9.027.557 |
| Jul | 24% | 18% | 22% | 22% | 15% | +5,2% | Rp9.495.385 |
| Aug | 24% | 18% | 22% | 21% | 14% | +1,7% | Rp9.659.011 |
| Sep | 26% | 17% | 22% | 20% | 15% | +0,1% | Rp9.671.173 |
| Oct | 27% | 17% | 21% | 20% | 16% | +0,7% | Rp9.740.627 |
| Nov | 27% | 17% | 20% | 20% | 16% | +2,5% | Rp9.982.990 |
| Dec | 27% | 17% | 20% | 21% | 16% | −0,6% | Rp9.920.387 |

### Minimum-variance: the calmest mix of the past year

BBCA went from 30% to 59%, and BBRI to 0%. January's shares are worked out in section 3, step 7. The
other months repeat steps 1 to 3, 5 and 7 with that month's latest 241 days; only their results are
shown here.

| Month | BBCA | BBRI | TLKM | ASII | ADRO | Growth | Money at the end |
|---|---|---|---|---|---|---|---|
| Jan | 30% | 21% | 28% | 13% | 8% | +1,5% | Rp10.135.227 |
| Feb | 36% | 16% | 27% | 15% | 6% | +0,1% | Rp10.149.091 |
| Mar | 35% | 17% | 28% | 13% | 6% | −5,3% | Rp9.611.450 |
| Apr | 36% | 17% | 26% | 16% | 5% | −2,3% | Rp9.390.327 |
| May | 38% | 13% | 28% | 17% | 4% | −0,6% | Rp9.327.758 |
| Jun | 43% | 6% | 26% | 19% | 6% | −2,3% | Rp9.113.874 |
| Jul | 41% | 6% | 24% | 23% | 6% | +5,0% | Rp9.571.438 |
| Aug | 40% | 7% | 27% | 22% | 4% | +2,5% | Rp9.811.131 |
| Sep | 49% | 2% | 26% | 19% | 4% | 0,0% | Rp9.805.076 |
| Oct | 55% | 2% | 22% | 16% | 5% | +1,0% | Rp9.898.986 |
| Nov | 56% | 1% | 18% | 18% | 6% | +5,2% | Rp10.415.005 |
| Dec | 59% | 0% | 17% | 18% | 6% | −0,5% | Rp10.367.121 |

**Why minimum-variance won 2018:** it held the most BBCA (the best stock that year) and the least
ADRO (the worst). It picked BBCA for being calm, not because it knew it would rise.

## 6. All 9 years

| Year | Equal | Inverse volatility | Risk parity | Minimum-variance | Grew most |
|---|---|---|---|---|---|
| 2018 | −2,4% | −0,5% | −0,8% | **+3,7%** | Minimum-variance |
| 2019 | +17,2% | +16,5% | +16,8% | **+19,1%** | Minimum-variance |
| 2020 | −1,3% | −0,4% | −0,1% | **+0,3%** | Minimum-variance |
| 2021 | **+25,7%** | +22,7% | +23,9% | +22,1% | Equal |
| 2022 | **+23,2%** | +19,0% | +19,1% | +13,4% | Equal |
| 2023 | +8,1% | +10,5% | +9,6% | **+10,9%** | Minimum-variance |
| 2024 | **+3,0%** | −0,8% | +0,6% | −0,2% | Equal |
| 2025 | +10,8% | +12,6% | +13,0% | **+15,6%** | Minimum-variance |
| 2026 | **−11,0%** | −12,8% | −11,9% | −16,2% | Equal |

| Method | Money at the end | Average growth per year | Yearly swing of the whole portfolio | Biggest drop from a high point | Total trading fees paid |
|---|---|---|---|---|---|
| Equal | Rp19.205.052 | +7,5% | 23,6% | −42,5% | Rp160.000 |
| Risk parity | Rp18.753.068 | +7,3% | 23,1% | −41,1% | Rp182.000 |
| Minimum-variance | Rp18.369.017 | +7,0% | 22,7% | −36,6% | Rp367.000 |
| Inverse volatility | Rp18.133.734 | +6,9% | 23,0% | −41,1% | Rp171.000 |

### How each column is calculated (equal)

**Average growth per year**

```
years  = trading days ÷ 241                    = 2.163 ÷ 241 = 8,975
growth = (end ÷ start) ^ (1 ÷ years) − 1       = (19.205.052 ÷ 10.000.000) ^ (1 ÷ 8,975) − 1 = 7,5%
```

**Yearly swing of the whole portfolio**

```
yearly swing = typical daily move × √(trading days in a year)  = 1,523% × √241 = 23,6%
```

**Biggest drop from a high point**

```
drop = lowest value after the high ÷ the high − 1
     = 6.762.173 (24 Mar 2020, COVID) ÷ 11.763.636 (14 Jan 2020) − 1 = −42,5%
```

**Total trading fees paid**

```
total = first buying fee + all the reset fees  = 14.978 + about 144.800 = about Rp160.000
```

The fees are already taken out of the money at the end.

## 7. Conclusion

- **No method wins at everything.** Minimum-variance grew most in 5 of 9 years, but equal ended with
  the most money.
- **They ended close together,** within about Rp1,1 juta after 9 years.
- **Minimum-variance fell the least in the COVID crash** (−36,6% vs −42,5%), but lost the most in 2026.
- **The choice of stocks mattered far more than the method:** ADRO alone would have turned Rp10 juta
  into about Rp50,7 juta, TLKM into Rp7,8 juta (before fees).
- **5 stocks and one stretch of history prove little.** The test with 58 to 86 stocks is in
  [formulas.md](formulas.md#testing-the-splits).
