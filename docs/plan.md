# Plan: from IHSG bot to an IDX quant lab

Written 14 Dec 2026. The bot is built and running (see
[bot-build-log.md](bot-build-log.md) and [STATUS.md](STATUS.md)). This plan is
about the next goal: **learning quantitative finance and financial engineering,
using this repo and real IDX data as the practice ground.**

New to a term (IDX80, liquidity, drawdown, VaR, ...)? See [glossary.md](glossary.md).

## The idea in one picture

```
 ┌──────────────┐     ┌────────────────────┐     ┌─────────────────────┐
 │  1. DATA     │ ──► │  2. RESEARCH       │ ──► │  3. BOT (delivery)  │
 │  IDX prices, │     │  src/quant/ +      │     │  Telegram commands  │
 │  financials, │     │  research/         │     │  show the results   │
 │  bond yields │     │  notebooks         │     │  (/risiko, ...)     │
 └──────────────┘     └────────────────────┘     └─────────────────────┘
   clean & tested       where you learn          already built
```

You already have layer 3 and half of layer 1. The plan adds layer 2. Each
topic you learn ends as **a tested function in `src/quant/`, a short research
note, and (when useful) a bot command**. That way you learn the theory, prove it
works on real data, and build a portfolio that shows it.

## Assumptions (tell me if any are wrong, the plan changes)

- About **8–10 hours a week**. The whole plan is ~7–9 months at that pace.
- You're comfortable with Python. Math level is unknown, so Phase 0 includes a
  short math check.
- Goal is **learning + a portfolio for a quant/risk career**, not trading real
  money with the results.

## Rules that don't change

1. **The bot stays educational.** No buy/sell signals, target prices or "this
   strategy will make money" messages. Research results are shown as research.
2. **Every formula gets a test** that checks it against a known textbook value
   (e.g. a Black-Scholes price from Hull). Same discipline as `brief-verify`.
3. **Honest backtests.** Out-of-sample testing, transaction costs included,
   and every strategy variant you try is written down, including the failures.
   Trying 50 ideas and reporting the best one is the #1 beginner mistake.
4. **One phase at a time.** Each has a "done when" check. Don't skip ahead.

---

## Phase 0: Fix the base and build the data store (2–3 weeks)

Quant work is only as good as its data. You already found that the hard way
(the USD bug), and that's lesson one.

**Fix first (left over from the bot):**

- [X] USD-reporting companies show Rp0 in `/fundamental` and `/valuasi`
  (ADRO, AADI, MEDC, INCO, AMMN, TPIA, BRPT, ITMG, ...)
- [X] Payout ratio divides by the wrong year's profit
- [X] Morning brief fails when the model stalls (failed on 30 Nov, 2 Dec, 11 Dec):
  move it to a script with retries, like the closing report

**Build:**

- [ ] `src/quant/data.py`: download ~10 years of daily prices for the IDX80
  list + IHSG into one local database (DuckDB or Parquet files)
- [ ] A data-quality report: missing days, stock splits, suspensions, prices
  that jump >35% in a day, stocks on the special monitoring board
- [ ] Keep a list of **delisted** stocks too, even if Yahoo can't give their
  prices. Testing only on today's survivors makes every strategy look better
  than it is (survivorship bias)

**Learn:** ([glossary](glossary.md) sections 1–3 and 6) simple vs log returns, adjusted vs raw prices, corporate actions,
why IDX data has gaps (auto-reject limits, suspensions, thin trading).

**Math check:** you'll need probability and statistics (mean, variance,
distributions, regression), linear algebra (matrices, covariance), and basic
calculus. If any feel shaky, do the matching part of Khan Academy alongside
Phase 1. No need to finish a whole course first.

**Done when:** `uv run quant-data update` fills the database, and the quality
report has no unexplained problems.

---

## Phase 1: Returns, risk and statistics (3–4 weeks)

**Learn:** return distributions and fat tails, volatility (rolling, EWMA,
GARCH), beta vs IHSG, Sharpe and Sortino ratios, maximum drawdown,
Value-at-Risk and Expected Shortfall (historical, parametric, Monte Carlo).

**Build:**

- [ ] `src/quant/risk.py` with all of the above, each with a test (done except
  EWMA and GARCH volatility, PR #5 and #6)
- [X] Research note: "How fat are IDX tails?" Compare IHSG and 5 stocks to a
  normal distribution ([research/fat-tails.md](research/fat-tails.md), PR #6)
- [X] VaR backtest: does your 99% VaR get broken about 1% of days? (Kupiec test) (PR #6)
- [X] Bot: `/risiko BBRI` shows volatility, beta, drawdown and VaR (PR #5)

**Done when:** the VaR backtest passes for IHSG, or you can explain why it fails.

---

## Phase 2: Portfolio construction (3–4 weeks)

**Learn:** mean-variance optimization and the efficient frontier, why sample
covariance is noisy (and Ledoit-Wolf shrinkage), minimum-variance and risk
parity portfolios, real-world constraints (IDX lot size of 100 shares, no
short selling for most investors).

**Build:**

- [X] `src/quant/portfolio.py` (PR #9, #11), and the replay in `src/quant/rebalance.py` (PR #12, #13)
- [X] Research note: compare equal-weight (1/N), minimum-variance and risk
  parity on IDX80, **out of sample**, rebalanced monthly
  ([research/portfolio-splits.md](research/portfolio-splits.md), PR #13)
- [X] Bot: `/portfolio` shows the risk breakdown of your watchlist (who
  contributes most risk), never "buy these weights" (PR #10, #12)

**Done when:** the out-of-sample comparison is done, and you can explain why
1/N is so hard to beat.

---

## Phase 3: Backtesting and factor investing (5–6 weeks)

The biggest phase, and the core of quant equity work.

**Learn:** how backtests lie (look-ahead bias, survivorship bias, overfitting),
transaction costs on IDX (broker fees + 0.1% sales tax + spread), factors
(momentum, value, quality, low volatility, size), information coefficient,
cross-sectional regression, walk-forward testing.

**Build:**

- [ ] `src/quant/backtest.py`: a small, honest backtester. Lot sizes, costs,
  only data available on that date, a log of every run
- [ ] Factor library using your existing fundamentals code (PBV, ROE, earnings
  yield)
- [ ] Research note: **"Does momentum work on IDX?"** Then the same for value
  and low-volatility. A "no" is a perfectly good result if it's honest

**Done when:** one complete factor study with walk-forward results, costs and
a list of everything you tried.

---

## Phase 4: Time series and statistical arbitrage (3–4 weeks)

**Learn:** stationarity (ADF test), cointegration, mean reversion and its
half-life (Ornstein-Uhlenbeck), pairs trading, regime changes.

**Build:**

- [ ] `src/quant/timeseries.py`
- [ ] Research note: are the big banks (BBRI, BMRI, BBNI, BBCA) cointegrated,
  and does it stay true over time?

**Done when:** a pairs study run through your Phase 3 backtester, with costs.

---

## Phase 5: Financial engineering, derivatives and fixed income (6–8 weeks)

This is "financial engineering" in the classic sense: pricing things.

**Part A: derivatives**

- **Learn:** no-arbitrage pricing, binomial trees, Black-Scholes and the
  Greeks, implied volatility, Monte Carlo pricing, intro to stochastic calculus
- **Build:** `src/quant/pricing.py`. Each pricer is tested against Hull's
  textbook examples, and Monte Carlo must agree with Black-Scholes
- IDX's derivatives market is small, so practice with textbook and US
  examples. The math is the same everywhere

**Part B: fixed income (very relevant in Indonesia)**

- **Learn:** bond pricing, yield to maturity, duration and convexity, yield
  curves, bootstrapping, Nelson-Siegel-Svensson curve fitting, interest rate
  scenarios
- **Build:** `src/quant/curves.py`. Fit the Indonesian government bond (SBN)
  yield curve. Bot: `/obligasi` shows today's curve and how it moved
- Bonus: USD/IDR forward rates from BI rate vs Fed rate (covered interest parity)

**Done when:** the pricers pass their textbook tests, and the SBN curve is
fitted daily by a scheduled job.

---

## Phase 6: Capstone (ongoing)

Pick the direction that pulled you most, and do one deeper project that reads
like a real research report. That's what goes on your CV and GitHub.

| If you liked...    | Career direction                             | Capstone idea                                   |
| ------------------ | -------------------------------------------- | ----------------------------------------------- |
| Phases 1–2        | Risk / quant analyst (banks, asset managers) | Full risk system for a model IDX portfolio      |
| Phase 3–4         | Quant researcher                             | Multi-factor model for IDX with a written paper |
| Phase 5            | Derivatives / fixed income / structuring     | SBN curve model + bond portfolio risk           |
| Building the tools | Quant developer                              | Make `src/quant/` a clean, documented library |

**Cloud fits here.** Moving the data pipeline to AWS (scheduled download →
S3 → database) is a real, useful project at this point, not just practice.
The earlier AWS plan is still valid, just later.

---

## Reading list (start with the first two)

| Book / course                                                                    | Use it for                                        |
| -------------------------------------------------------------------------------- | ------------------------------------------------- |
| Ruppert & Matteson, *Statistics and Data Analysis for Financial Engineering*   | Phases 1, 2, 4. The best single fit for this plan |
| Hilpisch, *Python for Finance* (2nd ed.)                                       | Python side of everything                         |
| Hull, *Options, Futures, and Other Derivatives*                                | Phase 5, and the source of your test values       |
| López de Prado, *Advances in Financial Machine Learning* (ch. on backtesting) | Phase 3, how backtests lie                        |
| MIT OCW 18.S096 *Topics in Mathematics with Applications in Finance* (free)    | Math refresher for all phases                     |
| Shreve, *Stochastic Calculus for Finance I*                                    | Phase 5, if you go deep on derivatives            |

## How the repo will change

```
src/brief/        bot code (stays as is)
src/quant/        NEW: data, risk, portfolio, backtest, timeseries, pricing, curves
research/         NEW: one numbered notebook per study, each ending in a written conclusion
tests/            tests for both packages
data/             + prices.duckdb (not in git)
```

New libraries when needed (not all at once): pandas, numpy, scipy,
statsmodels, arch, duckdb, jupyter.

## Parked (not forgotten)

- **AWS / cloud:** Phase 6, for the data pipeline
- **RAG over annual reports, web app:** after the capstone, if still interesting
- **New bot features:** only the ones that come out of the phases above

## Next 2 weeks

1. Fix the three Phase 0 bugs (USD companies, payout ratio, morning brief)
2. Build `quant-data update` and the data-quality report
3. Get Ruppert & Matteson or Hilpisch and read the first chapters
