# Glossary

Plain definitions of the market and finance terms used in this project, with
the Indonesian term where one is common. For ratio formulas with worked
examples, ask the bot: `/formula ROE`, `/formula PBV`, ... (text in
[config/formulas.yaml](../config/formulas.yaml)). For the quant calculations
(returns, volatility, drawdown, beta, ...) with worked examples, see
[formulas.md](formulas.md).

Sections follow the order of [plan.md](plan.md): market basics first, then
the terms each phase adds.

- [1. Market and indexes](#1-market-and-indexes)
- [2. Trading rules on IDX](#2-trading-rules-on-idx)
- [3. Prices and corporate actions](#3-prices-and-corporate-actions)
- [4. Company financials](#4-company-financials)
- [5. Valuation](#5-valuation)
- [6. Returns and risk (Phase 1)](#6-returns-and-risk-phase-1)
- [7. Portfolios (Phase 2)](#7-portfolios-phase-2)
- [8. Backtesting and factors (Phase 3)](#8-backtesting-and-factors-phase-3)
- [9. Time series (Phase 4)](#9-time-series-phase-4)
- [10. Bonds and derivatives (Phase 5)](#10-bonds-and-derivatives-phase-5)
- [11. Project terms](#11-project-terms)

---

## 1. Market and indexes

| Term                          | Indonesian                  | Meaning                                                                                                                                      | Example                                           |
| ----------------------------- | --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| **IDX**                 | BEI (Bursa Efek Indonesia)  | The Indonesia Stock Exchange, where Indonesian shares are traded                                                                             | —                                                |
| **Ticker / stock code** | Kode saham                  | 4-letter code for a listed company. On Yahoo it gets `.JK`                                                                                 | BBRI → `BBRI.JK`                               |
| **Index**               | Indeks                      | A number that tracks a chosen group of stocks, so you can see how that group moves as a whole                                                | IHSG, LQ45                                        |
| **Constituent**         | Konstituen                  | A stock that is a member of an index                                                                                                         | BBCA is a constituent of IDX80                    |
| **IHSG**                | Indeks Harga Saham Gabungan | Index of **all** stocks listed on IDX (~950). "The market" in daily news. Yahoo: `^JKSE`                                             | "IHSG turun 2%"                                   |
| **IDX80**               | —                          | Index of **80** stocks picked by IDX for high **liquidity** and large **market cap**                                       | BBCA, BBRI, TLKM, ASII are in it                  |
| **LQ45**                | —                          | The **45** most liquid large stocks. Every LQ45 stock is also in IDX80                                                                 | —                                                |
| **IDX30**               | —                          | The **30** largest, most liquid stocks within LQ45                                                                                     | —                                                |
| **Index review**        | Evaluasi indeks             | IDX re-checks index members twice a year; changes take effect in February and August. Stocks that became quiet drop out, active ones come in | A stock in IDX80 today may not be in it next year |
| **Universe**            | —                          | The list of stocks a study or strategy is allowed to use. Ours starts as IDX80                                                               | `config/universe.yaml`                          |

How the indexes nest:

```
IHSG (all ~950 stocks)
 └── IDX80  (80 most liquid + large)
      └── LQ45  (45 most liquid)
           └── IDX30  (30 biggest of those)
```

| Term                                         | Indonesian             | Meaning                                                                                                                                                       | Example                                                                                                                           |
| -------------------------------------------- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| **Liquidity**                          | Likuiditas             | How easily you can buy or sell a stock **quickly, in size, without moving its price**. Measured by trading value, frequency and how many days it trades | BBRI: billions of rupiah traded daily, you can sell instantly. A small stock: a few trades a day, selling can push the price down |
| **Volume**                             | Volume                 | Number of **shares** traded in a period                                                                                                                 | 120 million shares today                                                                                                          |
| **Trading value**                      | Nilai transaksi        | **Rupiah** amount traded (price × volume). Better than volume for comparing stocks with different prices                                               | Rp1,2 triliun today                                                                                                               |
| **Frequency**                          | Frekuensi              | Number of separate **trades** (transactions)                                                                                                            | 25.000 trades today                                                                                                               |
| **Market capitalization (market cap)** | Kapitalisasi pasar     | Price × all shares outstanding: what the market says the whole company is worth                                                                              | 150 billion shares × Rp3.000 = Rp450 triliun                                                                                     |
| **Free float**                         | Saham publik           | Shares **not** held by controlling or strategic owners, so they can actually be traded by the public                                                    | If the government owns 53%, free float is at most 47%                                                                             |
| **Shares outstanding**                 | Saham beredar          | All shares the company has issued and not bought back                                                                                                         | —                                                                                                                                |
| **Delisting**                          | Penghapusan pencatatan | A company is removed from the exchange (forced or voluntary). Its old prices often vanish from Yahoo                                                          | Matters for **survivorship bias** (section 8)                                                                               |
| **IPO**                                | Penawaran umum perdana | A company's first sale of shares to the public, the start of its price history                                                                                | —                                                                                                                                |

---

## 2. Trading rules on IDX

| Term                                | Indonesian               | Meaning                                                                                                                                      | Example                                                                                |
| ----------------------------------- | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| **Lot**                       | Lot                      | Minimum trading unit: **100 shares**                                                                                                   | 1 lot BBRI at Rp3.000 = Rp300.000                                                      |
| **Tick size**                 | Fraksi harga             | Smallest allowed price step. Depends on the price level                                                                                      | A stock can't trade at Rp3.001 if the step is Rp10                                     |
| **ARA / ARB**                 | Auto Reject Atas / Bawah | Daily upper/lower price limits. Orders beyond them are rejected. The limits depend on the price band and IDX has changed them over the years | A stock "kena ARB" can't fall further that day, so the real drop shows up the next day |
| **Trading halt / suspension** | Suspensi                 | IDX stops trading in a stock (or the whole market). No new prices while suspended                                                            | Creates gaps in price data                                                             |
| **Special monitoring board**  | Papan Pemantauan Khusus  | Board for stocks with problems (e.g. very low liquidity, losses). Trades by periodic call auction instead of continuously                    | Prices there behave differently; we flag these stocks                                  |
| **Settlement T+2**            | Penyelesaian T+2         | Shares and money change hands 2 trading days after the trade                                                                                 | Matters for dividend dates (section 3)                                                 |
| **Transaction costs**         | Biaya transaksi          | Broker fee (varies by broker) + 0,1% final tax on **sales** + the spread                                                               | Every backtest must subtract these                                                     |
| **Bid / ask / spread**        | Harga beli / jual        | Best price buyers offer / sellers ask. The gap is the spread, a hidden cost                                                                  | Bid 2.990, ask 3.000 → spread Rp10                                                    |

---

## 3. Prices and corporate actions

| Term                               | Indonesian                                | Meaning                                                                                                                                                 | Example                                                |
| ---------------------------------- | ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| **OHLC**                     | Pembukaan, tertinggi, terendah, penutupan | Open, High, Low, Close prices of one period                                                                                                             | Candles in `/chart`                                  |
| **Close**                    | Harga penutupan                           | Last price of the trading day. Most analysis uses it                                                                                                    | —                                                     |
| **Corporate action**         | Aksi korporasi                            | A company event that changes shares or pays out cash: dividend, split, rights issue, buyback                                                            | —                                                     |
| **Stock split**              | Pemecahan saham                           | One share becomes several cheaper ones. Value doesn't change, but the raw price "drops"                                                                 | 1:5 split: Rp10.000 → Rp2.000                         |
| **Reverse split**            | Penggabungan saham                        | Several shares merge into one more expensive share                                                                                                      | —                                                     |
| **Rights issue**             | HMETD                                     | Existing owners may buy new shares, usually below market price                                                                                          | —                                                     |
| **Raw price**                | Harga mentah                              | Price exactly as traded that day                                                                                                                        | —                                                     |
| **Adjusted price**           | Harga terkoreksi                          | Past prices recalculated for splits and dividends so returns over time are comparable. **Use for returns, never for "what did it cost that day"** | Without adjusting, a 1:5 split looks like an 80% crash |
| **Cash dividend**            | Dividen tunai                             | Profit paid out to shareholders per share                                                                                                               | BBRI paid Rp209/share                                  |
| **Cum date**                 | Cum date                                  | Last day to buy and still get the dividend                                                                                                              | —                                                     |
| **Ex-date**                  | Ex date                                   | First day the buyer **no longer** gets the dividend. The price usually drops by about the dividend                                                | Price 3.000, dividend 200 → opens near 2.800          |
| **Recording / payment date** | Recording / pembayaran                    | Day the owner list is fixed / day the cash arrives                                                                                                      | —                                                     |

---

## 4. Company financials

Shown by `/fundamental`. Formulas: `/formula`.

| Term                                           | Indonesian                  | Meaning                                                                                                                                                                                                    |
| ---------------------------------------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Annual report / financial statements** | Laporan keuangan            | Income statement (profit), balance sheet (what it owns/owes), cash flow statement (cash in/out)                                                                                                            |
| **Reporting currency**                   | Mata uang pelaporan         | Currency the statements are in. Many miners report in **USD** (ADRO, MEDC, INCO, TPIA), even though their shares trade in rupiah                                                                     |
| **Consolidated**                         | Konsolidasi                 | Statements that include subsidiaries in full, also the part owned by others (minority interest)                                                                                                            |
| **Revenue**                              | Pendapatan                  | Sales. Banks: interest + fee income                                                                                                                                                                        |
| **Net income**                           | Laba bersih                 | Profit after all costs and tax                                                                                                                                                                             |
| **EPS**                                  | Laba per saham              | Net income ÷ shares                                                                                                                                                                                       |
| **Equity**                               | Ekuitas                     | What's left for shareholders after all debts: assets − liabilities                                                                                                                                        |
| **ROE**                                  | —                          | Net income ÷ equity: how much profit the owners' money produces                                                                                                                                           |
| **DER**                                  | —                          | Debt ÷ equity: how much the company borrows compared with what owners put in                                                                                                                              |
| **Operating cash flow**                  | Arus kas operasi            | Cash actually produced by the business (profit can include non-cash items)                                                                                                                                 |
| **Capex**                                | Belanja modal               | Cash spent on machines, buildings, networks                                                                                                                                                                |
| **Free cash flow (FCF)**                 | Arus kas bebas              | Operating cash flow − capex: cash left that could go to owners                                                                                                                                            |
| **Dividends paid**                       | Dividen dibayar             | Cash paid to shareholders in a year                                                                                                                                                                        |
| **DPS**                                  | Dividen per saham           | Dividends ÷ shares                                                                                                                                                                                        |
| **Payout ratio**                         | DPR                         | Share of profit paid as dividends. In `/fundamental`: dividends paid in year *t* ÷ profit of year *t−1* (dividends come out of last year's profit). In `/dividen`: Yahoo's last-12-months figure |
| **Dividend yield**                       | Imbal hasil dividen         | Dividends of the last 12 months ÷ price                                                                                                                                                                   |
| **TTM**                                  | 12 bulan terakhir           | "Trailing twelve months": sum of the last 4 quarters, not one calendar year                                                                                                                                |
| **P/E**                                  | PER                         | Price ÷ EPS: how many years of current profit you pay for                                                                                                                                                 |
| **PBV**                                  | —                          | Price ÷ book value (equity) per share                                                                                                                                                                     |
| **CAGR**                                 | Pertumbuhan majemuk tahunan | Average yearly growth rate between two points, as if it grew evenly each year                                                                                                                              |

---

## 5. Valuation

Used by `/valuasi`.

| Term                                | Indonesian              | Meaning                                                                                                                       |
| ----------------------------------- | ----------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **Intrinsic value**           | Nilai intrinsik         | Estimated worth of a share from its future cash, independent of today's price. Always an estimate that depends on assumptions |
| **DCF**                       | Arus kas terdiskonto    | Value = future free cash flows, each converted to today's money (discounted) and added up. Used for non-banks                 |
| **DDM**                       | Model diskonto dividen  | Same idea with dividends instead of free cash flow. Used for banks                                                            |
| **Discounting**               | Diskonto                | Rp100 next year is worth less than Rp100 today. Divide by (1 + r) per year                                                    |
| **Cost of equity (r)**        | Biaya modal ekuitas     | The return investors demand for owning the stock, used as the discount rate                                                   |
| **CAPM**                      | —                      | r = risk-free rate + beta × equity risk premium                                                                              |
| **Risk-free rate**            | Suku bunga bebas risiko | Return of a "safe" investment. We use the 10-year Indonesian government bond (SBN) yield                                      |
| **Equity risk premium (ERP)** | Premi risiko pasar      | Extra return investors want for holding stocks instead of the safe bond                                                       |
| **Beta**                      | Beta                    | How much a stock moves with the market. 1 = like IHSG, 1,5 = 50% bigger swings, 0,5 = half                                    |
| **Blume adjustment**          | —                      | Pulls a measured beta toward 1 (0,67 × beta + 0,33), because extreme betas tend not to last                                  |
| **Terminal value**            | Nilai terminal          | Value of all cash flows after the forecast years, assuming steady growth forever (Gordon formula)                             |
| **Sensitivity analysis**      | Analisis sensitivitas   | Re-running the model with slightly different r and g to see how much the answer moves                                         |

---

## 6. Returns and risk (Phase 1)

| Term                                     | Indonesian             | Meaning                                                                                                                                         | Example                                    |
| ---------------------------------------- | ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| **Return**                         | Imbal hasil            | Percentage change in value: (new − old) ÷ old                                                                                                 | 3.000 → 3.150 = +5%                       |
| **Log return**                     | Imbal hasil logaritmik | ln(new ÷ old). Almost the same as return for small moves, but log returns **add up** over time, which makes the math easier              | +5% ≈ 0,0488                              |
| **Volatility**                     | Volatilitas            | How much returns swing around their average (standard deviation). Usually annualized: daily × √(trading days per year, about 240–250 on IDX) | Daily 1,5% → about 23% a year             |
| **Distribution**                   | Distribusi             | The shape of all returns: how often small vs big moves happen                                                                                   | —                                         |
| **Normal distribution**            | Distribusi normal      | The textbook bell curve. Many models assume it                                                                                                  | —                                         |
| **Fat tails**                      | Ekor tebal             | Real markets have **more extreme days** than the bell curve predicts. Ignoring this underestimates risk                                   | March 2020 crash days                      |
| **Drawdown**                       | Penurunan dari puncak  | Fall from the highest point so far. **Maximum drawdown** = the worst such fall                                                            | Peak 10.000 → low 6.500 = −35%           |
| **VaR (Value at Risk)**            | —                     | "On 99 of 100 days, I lose less than X." A threshold, not a worst case                                                                          | 1-day 99% VaR = 3%                         |
| **Expected Shortfall (ES / CVaR)** | —                     | The **average** loss on the bad days beyond VaR. Tells you how bad "bad" gets                                                             | On the worst 1% of days, average loss 4,5% |
| **Sharpe ratio**                   | Rasio Sharpe           | (Return − risk-free rate) ÷ volatility: return per unit of risk                                                                               | —                                         |
| **Sortino ratio**                  | Rasio Sortino          | Like Sharpe but only counts downside swings as risk                                                                                             | —                                         |
| **Correlation**                    | Korelasi               | From −1 to +1: how much two stocks move together                                                                                               | BBRI and BMRI: high                        |
| **R² (R-squared)**                 | Koefisien determinasi  | Correlation squared: the share of a stock's swinging explained by the market (or by several inputs). 1 − R² is the stock's own part             | BBCA: 0,65² = 0,42 → 42% market            |
| **Covariance**                     | Kovarians              | Correlation × both volatilities. The building block of portfolio risk                                                                          | —                                         |

---

## 7. Portfolios (Phase 2)

| Term                                 | Indonesian                 | Meaning                                                                                           |
| ------------------------------------ | -------------------------- | ------------------------------------------------------------------------------------------------- |
| **Portfolio**                  | Portofolio                 | A set of holdings with weights (what % of money is in each)                                       |
| **Weight**                     | Bobot                      | The share of the money in one holding; all weights add up to 100%. Rp2 juta of Rp10 juta = 20%     |
| **Portfolio volatility**       | Volatilitas portofolio     | How much the whole mix swings: σ_p = √(wᵀΣw). Lower than the weighted average when correlation < 1 |
| **Covariance matrix (Σ)**      | Matriks kovarians          | A table of every stock's variance (diagonal) and every pair's covariance (the rest)                |
| **Diversification**            | Diversifikasi              | Mixing stocks that don't move together lowers total risk without lowering expected return as much |
| **Mean-variance optimization** | Optimasi mean-variance     | Markowitz's method: choose weights for the best return at each risk level                         |
| **Efficient frontier**         | Batas efisien              | The curve of those best portfolios                                                                |
| **Minimum-variance portfolio** | Portofolio varians minimum | The lowest-risk mix possible, ignoring expected returns                                           |
| **Risk parity**                | —                         | Weights set so each stock contributes the **same amount of risk**                           |
| **Risk contribution**          | Kontribusi risiko          | How much of the portfolio's total risk comes from each holding                                    |
| **Equal weight (1/N)**         | Bobot sama                 | Same money in every stock. Simple and surprisingly hard to beat                                   |
| **Shrinkage (Ledoit-Wolf)**    | —                         | A fix for noisy covariance estimates: pull them toward a simpler, more stable estimate            |
| **Rebalancing**                | Penyeimbangan ulang        | Trading back to target weights periodically (e.g. monthly)                                        |
| **Stress test / scenario**     | Uji stres                  | "What happens to the portfolio if IHSG −10% and rupiah −5%?"                                    |

---

## 8. Backtesting and factors (Phase 3)

| Term                                   | Indonesian            | Meaning                                                                                                                     |
| -------------------------------------- | --------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| **Backtest**                     | Uji historis          | Running a strategy's rules on past data to see how it would have done                                                       |
| **Look-ahead bias**              | Bias melihat ke depan | Using information that wasn't available yet on that date (e.g. a report published in March used for January trades)         |
| **Survivorship bias**            | Bias penyintas        | Testing only on companies that still exist today. The ones that failed or were delisted disappear, so results look too good |
| **Overfitting / data snooping**  | —                    | Trying many variations until one looks good by luck. It won't work going forward                                            |
| **In-sample / out-of-sample**    | —                    | Data used to build the strategy / separate data kept aside to test it honestly                                              |
| **Walk-forward test**            | —                    | Repeatedly build on the past, test on the next period, move forward                                                         |
| **Factor**                       | Faktor                | A stock characteristic that may explain returns across many stocks                                                          |
| **Momentum**                     | Momentum              | Stocks that rose over the past months tend to keep rising for a while                                                       |
| **Value**                        | Value                 | Cheap stocks (low PBV, high earnings yield) vs expensive ones                                                               |
| **Quality**                      | Kualitas              | Profitable, stable companies (high ROE, low debt)                                                                           |
| **Low volatility**               | Volatilitas rendah    | Calmer stocks have historically done better than their risk suggests                                                        |
| **Size**                         | Ukuran                | Small vs large companies                                                                                                    |
| **Information coefficient (IC)** | —                    | Correlation between a factor score today and next period's returns: does the signal predict anything?                       |
| **Alpha**                        | Alfa                  | Return not explained by the market or known factors                                                                         |

---

## 9. Time series (Phase 4)

| Term                     | Indonesian           | Meaning                                                                                                   |
| ------------------------ | -------------------- | --------------------------------------------------------------------------------------------------------- |
| **Time series**    | Deret waktu          | Data ordered in time: daily prices, rates, ...                                                            |
| **Stationarity**   | Stasioneritas        | Statistical properties (mean, variance) stay stable over time. Prices usually aren't, returns roughly are |
| **ADF test**       | Uji ADF              | A statistical test for stationarity                                                                       |
| **Mean reversion** | Kembali ke rata-rata | Tendency to drift back to an average after moving away                                                    |
| **Half-life**      | Waktu paruh          | How long it takes, on average, to close half the gap to the average                                       |
| **Cointegration**  | Kointegrasi          | Two prices that each wander but keep a stable relationship (their spread is stationary)                   |
| **Pairs trading**  | —                   | Trading the spread between two cointegrated stocks when it moves far from normal                          |
| **Regime**         | Rezim                | A period with distinct behavior (calm vs crisis)                                                          |

---

## 10. Bonds and derivatives (Phase 5)

| Term                                   | Indonesian                     | Meaning                                                                                                           |
| -------------------------------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| **SBN**                          | Surat Berharga Negara          | Indonesian government bonds. Conventional ones are **SUN**, Islamic ones are **SBSN** (sukuk)         |
| **Retail SBN**                   | SBN ritel                      | Government bonds sold to individuals: **ORI**, **SR** (sukuk ritel), **SBR**, **ST**      |
| **Coupon**                       | Kupon                          | Fixed interest a bond pays, as % of face value per year                                                           |
| **Yield to maturity (YTM)**      | Imbal hasil hingga jatuh tempo | Total yearly return if you buy at today's price and hold to the end                                               |
| **Yield curve**                  | Kurva imbal hasil              | Yields of bonds plotted against their maturity (1, 5, 10, 20 years)                                               |
| **Nelson-Siegel(-Svensson)**     | —                             | A formula that fits a smooth curve through bond yields                                                            |
| **Duration**                     | Durasi                         | How much a bond's price moves when yields move 1%. Longer bonds move more                                         |
| **Convexity**                    | Konveksitas                    | The correction for duration when yields move a lot                                                                |
| **BI Rate**                      | Suku bunga acuan BI            | Bank Indonesia's policy rate, the anchor for short-term rupiah rates                                              |
| **Derivative**                   | Derivatif                      | A contract whose value comes from something else (a stock, an index, a currency)                                  |
| **Option (call / put)**          | Opsi                           | Right, not obligation, to buy (call) or sell (put) at a fixed price (**strike**) until a date               |
| **Warrant / structured warrant** | Waran                          | Option-like securities. Structured warrants on IDX are issued by securities firms on big stocks                   |
| **Futures / forward**            | Kontrak berjangka              | Agreement to buy or sell later at a price fixed today                                                             |
| **No-arbitrage**                 | Tanpa arbitrase                | Prices must not allow a risk-free profit. The basis of derivative pricing                                         |
| **Black-Scholes**                | —                             | The classic formula for the fair price of an option                                                               |
| **Greeks**                       | —                             | How an option's price reacts to changes: delta (stock price), gamma, vega (volatility), theta (time), rho (rates) |
| **Implied volatility**           | Volatilitas tersirat           | The volatility that makes Black-Scholes match the market price: what the market expects                           |
| **Monte Carlo simulation**       | Simulasi Monte Carlo           | Simulating thousands of random futures and averaging the results                                                  |
| **Covered interest parity**      | —                             | The fair forward USD/IDR rate follows from the rupiah and dollar interest rates                                   |

---

## 11. Project terms

| Term                        | Meaning                                                                                                                          |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **`display` field** | The pre-formatted number in the data JSON (e.g. `"+0,84%"`). The AI may only copy these, character for character               |
| **`brief-verify`**  | Checker that rejects any AI-written text containing a number that isn't in the data                                              |
| **Stale data**        | Yahoo hasn't updated yet (e.g. IHSG still shows an older close). The bot then sends "No fresh data today" instead of old numbers |
| **Health check**      | Jobs at 08:15 and 18:30 that warn on Telegram if the brief, closing report or alerts didn't go out                               |
| **Snapshot**          | One day's saved data: `data/YYYY-MM-DD.json`                                                                                   |
| **Universe**          | The stock list the quant database and research use (`config/universe.yaml`, starting with IDX80)                               |
