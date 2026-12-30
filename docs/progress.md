# Quant lab progress

Where the IDX quant lab stands, what was decided and why. Direction and phases:
[plan.md](plan.md). Terms: [glossary.md](glossary.md). Calculations with worked examples:
[formulas.md](formulas.md). Bot features: [STATUS.md](STATUS.md).

Last updated: 30 Dec 2026.

```
✅ Phase 0  Fix the base, build the data store      done 16 Dec 2026
✅ Phase 1  Returns, risk and statistics (/risiko)  done 17 Dec 2026 (PR #5, #6; EWMA/GARCH open)
👉 Phase 2  Portfolio construction (/portfolio)        built 30 Dec 2026 (PR #9–#14)
   Phase 3  Backtesting and factor investing
   Phase 4  Time series and statistical arbitrage
   Phase 5  Financial engineering, derivatives, fixed income
   Phase 6  Capstone (+ AWS)
```

---

## Phase 0: what was built

| Step | What | PR |
|---|---|---|
| Bug fixes | USD-reporting companies (ADRO showed "Rp 0,0"), payout ratio used the wrong year's profit, morning brief moved to a script with retries | #1 |
| Glossary | [glossary.md](glossary.md): market, index and finance terms | #2 |
| Database | PostgreSQL `ihsg` with migrations; `securities` and `index_constituents` filled from [config/universe.yaml](../config/universe.yaml) | #2 |
| Prices | ~10 years of daily prices for IHSG + 88 stocks | #3 |
| Data quality | Bad days flagged in `price_flags`; research reads the `prices_clean` view | #4 |

### What's in the database (16 Dec 2026)

| Table / view | Rows | Filled by |
|---|---|---|
| `securities` | 89 (IHSG + 80 IDX80 members + 8 former members) | `quant-data load-universe` |
| `index_constituents` | 80 (IDX80, 18 Nov 2026 → 29 Jan 2027) | `quant-data load-universe` |
| `prices` | 194.597 (16 Dec 2016 → 16 Dec 2026), raw Yahoo data, never edited | `quant-data update` |
| `price_flags` | 6.732 bad days | `quant-data check` |
| `prices_clean` (view) | 187.865 = prices minus flagged days. **Research reads this.** | automatic |
| `stock_lists`, `stock_list_items` | your own saved lists of stocks | `quant-list` |
| `schema_migrations` | 3 (`001_initial`, `002_price_flags`, `003_stock_lists`) | `quant-data init` |

26 of the 88 stocks report in USD (coal, minerals, energy, pulp and paper, petrochemicals). Their
share price is still in Rupiah; only their financial reports are in USD.

### Commands

```bash
uv run quant-data init           # create / upgrade the tables (applies new migrations only)
uv run quant-data tables         # row counts
uv run quant-data load-universe  # IDX80 list → securities + index_constituents
uv run quant-data update         # re-download ~10 years of prices (all, ~3 min)
uv run quant-data update BBRI    # ...or only some codes
uv run quant-data check          # flag bad days (~30 s). Run after every update

uv run quant-list create bank BBCA BBRI ASII   # C: save a list of stocks
uv run quant-list show                         # R: all lists (show bank = one list)
uv run quant-list add bank TLKM                # U: put a stock in...
uv run quant-list remove bank ASII             # U: ...or take one out
uv run quant-list delete bank                  # D: delete the list (prices stay)
uv run quant-rebalance bank                    # use it (also: quant-portfolio bank)
uv run pytest                    # ~190 tests; database tests use TEST_DATABASE_URL (ihsg_test)
```

Code: [src/quant/](../src/quant/) · schema: [sql/migrations/](../sql/migrations/) ·
connection string: `DATABASE_URL` / `TEST_DATABASE_URL` in `.env` (not in git, see `.env.example`).

---

## Phase 1: what was built

| Step | What | Commit |
|---|---|---|
| 1a | Daily returns (only between consecutive IHSG trading days) and volatility (× √241) | `442fddd` |
| 1b | Maximum drawdown, beta and correlation vs IHSG | `05d36a7` |
| 1c | Sharpe and Sortino vs the BI rate in force each day ([config/bi_rate.yaml](../config/bi_rate.yaml)); readable `quant-risk` output | `890a81c` |
| 1d | Value at Risk and Expected Shortfall: history, bell curve, Monte Carlo; fat-tails warning | `681584a` |
| 1e | `/risiko KODE [TAHUN]` in Telegram (Indonesian), sharing one `analyze()` with `quant-risk` | `c58a18d` |
| 1f | VaR backtest (walk-forward, Kupiec test), skew and kurtosis, `quant-tails`, research note [research/fat-tails.md](research/fat-tails.md) | `77126fc` |
| — | All merged into `staging` | PR #5 (1a–1e), PR #6 (1f) |

Every formula, with worked examples and "what it means for your money" (Rp10 juta): [formulas.md](formulas.md).

### Commands

```bash
uv run quant-risk BBCA           # risk summary, last 5 years (terminal, English)
uv run quant-risk BBCA 10        # ...last 10 years
uv run quant-tails 10            # tail shape + VaR backtests: IHSG and 5 stocks, 10 years
uv run brief-risiko BBCA         # the Telegram message (Indonesian)
/risiko BBCA                     # in Telegram (after ./scripts/install.sh + hermes gateway restart)
uv run pytest                    # 123 tests
```

Code: [src/quant/risk.py](../src/quant/risk.py) (math + terminal) ·
[src/quant/tails.py](../src/quant/tails.py) (tails study) ·
[src/brief/risiko.py](../src/brief/risiko.py) (Telegram) · [skills/risiko/](../skills/risiko/).

### What the numbers showed (5 years, Dec 2021 → Dec 2026)

| | Volatility / yr | Max drawdown | Beta | VaR 99% | ES 99% | Sharpe |
|---|---|---|---|---|---|---|
| IHSG | 17,9% | −46,3% | 1 | 3,6% | 5,4% | −0,50 |
| BBCA | 26,8% | −51,8% | 0,97 | 4,6% | 6,9% | −0,15 |
| BBRI | 29,6% | −51,3% | 1,12 | 5,0% | 7,0% | −0,04 |
| ADRO | 42,0% | −41,6% | 0,87 | 6,1% | 8,8% | 0,70 |

- **Fat tails are real on IDX.** Real crash days average 1,2–1,7× worse than a bell curve
  predicts (ES 99%: IHSG 5,4% real vs 3,1% bell). BBCA's worst day (−14,8%, 16 Oct 2026) is
  8,6 standard deviations: "impossible" for a bell curve. At 95% the bell curve is slightly
  too pessimistic (more quiet days than a bell curve); at 99% it's too optimistic.
- **Holding the market lost to the risk-free rate** over these 5 years (IHSG Sharpe −0,50).
- **Volatility drag:** BBRI's average day × 241 = +4,1%/yr, but its real growth was −0,3%/yr;
  the gap ≈ ½ × volatility².
- **Is the VaR honest? (1f backtest, VaR 99%).** History VaR passes for IHSG over 5 years
  (16 breaches vs 9,6 expected, Kupiec LR 3,63 < 3,841) but fails over 10 (39 vs 21,7).
  The bell curve fails badly (IHSG 68 vs 21,7). Cause: **volatility clustering**, breaches
  bunch in storms (2018, 2020, 2024, 2026). An experiment with filtered historical
  simulation (FHS) passes for IHSG and 4 of 5 stocks. Details: [research/fat-tails.md](research/fat-tails.md).
- **Beta and correlation are stable** across 3, 5 and 10 years (BBCA ~0,97–1,01); Sharpe
  swings a lot with the period chosen.

### Decisions (and why)

| Decision | Why |
|---|---|
| **241 trading days a year** | measured: IHSG has 2.411 days in 10 years (not the US 252) |
| **A return only between consecutive trading days** | a jump across a suspension is not one day's move; BBRI loses 0, ARTO 83 returns |
| **Adjusted close** (`COALESCE(adj_close, close)`) | dividends and splits counted back in; a dividend isn't a loss |
| **BI rate as the risk-free rate, per day** | a short-term rate is "risk-free" over one day (a 10-year SBN isn't); each day compared with what was on offer that day |
| **BI rate history in a reviewed YAML with sources** | no reliable free API; 9 dates marked "from memory" (level confirmed, day may be a few days off: negligible for Sharpe) |
| **History as the main VaR / ES** (k-th worst day, k = ⌈n × (1 − level)⌉) | no shape assumption; keeps the crashes. Bell curve and Monte Carlo shown for comparison |
| **Monte Carlo with a fixed seed (42), 10.000 days** | the same data always gives the same answer; 1.000 days wobbled too much |
| **One `analyze()`, two outputs** | the terminal (English) and Telegram (Indonesian) can never disagree |
| **Telegram in Indonesian, terminal in English** | matches the other bot commands; the terminal is the learning tool |

### Known gaps (Phase 1)

- **EWMA and GARCH volatility** (in the plan) not built yet. They are the real fix for
  volatility clustering; FHS was only tested as an experiment, not added to the code.
- **The BI rate file is updated by hand** after each BI meeting. History starts 18 Feb 2021,
  so `quant-risk CODE 10` computes Sharpe from then on.
- **`/risiko` uses the database,** which only refreshes when `update` + `check` run (it warns
  when prices are > 5 days old).

---

## Phase 2: what was built

**The question:** how should Rp10 juta be split over several stocks, and does a clever split beat an
equal one? **The answer:** calmer yes, richer not proven. Full note:
[research/portfolio-splits.md](research/portfolio-splits.md).

| Step | What | PR |
|---|---|---|
| 2a | Risk of a group of stocks, who causes it, and whole lots of 100 shares (`quant-portfolio`) | #9 |
| 2b | Ways to split: inverse volatility, risk parity, minimum-variance, efficient frontier | #11 |
| 2d | `/portfolio` in Telegram (Indonesian), later comparing 4 ways to split | #10, #12 |
| 2c, pieces 1–2 | Replay of the past, month by month, after fees (`quant-rebalance`) | #12 |
| — | Saved stock lists (`quant-list`) and a [case study with 5 stocks](case-study-splits.md) | #12 |
| 2c, piece 3 | A 20% maximum per stock, and Ledoit-Wolf shrinkage | #13 |
| 2c, piece 4 | Research note: [does a clever split beat an equal split?](research/portfolio-splits.md) | #13 |
| — | Saved lists in Telegram: `/list`, and `/portfolio bank` | #14 |

### Commands

```bash
uv run quant-portfolio BBCA BBRI ASII             # risk of a group, and the ways to split it
uv run quant-rebalance                            # replay 9 years, all stocks
uv run quant-rebalance --without IMPC,RMKE,HRTA   # ...without some stocks
uv run quant-rebalance bank                       # ...only a saved list
/portfolio BBCA BBRI ASII                         # in Telegram
/list create bank BBCA BBRI BMRI                  # in Telegram: save a list (also show, add, remove, delete)
/portfolio bank                                   # in Telegram: use it
```

Code: [src/quant/portfolio.py](../src/quant/portfolio.py) (the splits) ·
[src/quant/rebalance.py](../src/quant/rebalance.py) (the replay) ·
[src/quant/lists.py](../src/quant/lists.py) (saved lists) ·
[src/brief/portfolio.py](../src/brief/portfolio.py) and [src/brief/lists.py](../src/brief/lists.py) (Telegram).

### What the numbers showed (29 Dec 2017 → 21 Dec 2026, after fees)

| | Rp10 juta → | Swing per year | Without IMPC, RMKE and HRTA |
|---|---|---|---|
| Equal | Rp25,70 juta | 21,1% | Rp23,89 juta |
| Inverse volatility | Rp24,13 juta | 19,3% | Rp21,87 juta |
| Risk parity | Rp28,37 juta | 18,3% | Rp24,28 juta |
| Minimum-variance | Rp34,66 juta | 14,8% | Rp23,34 juta |
| Minimum-variance, max 20% | Rp39,59 juta | 15,3% | Rp23,11 juta |
| Minimum-variance, shrunk | Rp28,10 juta | 14,5% | Rp22,16 juta |

- **The calmer ride held up:** each method was calmer than equal in at least 8 of 9 years.
- **The extra money did not:** no lead over equal is larger than its own noise.
- **Minimum-variance once put 87% into IMPC,** a stock whose price barely moved. The 20% maximum fixed
  it; Ledoit-Wolf made it 96%.

### Decisions (and why)

| Decision | Why |
|---|---|
| **Each choice sees only the year before it** | using later prices would be cheating |
| **Fees in every result** | methods that trade more should pay more |
| **20% maximum, fixed beforehand** | trying many and keeping the best only finds luck |
| **Race repeated without the 3 luckiest stocks** | shows whether a method or a few stocks did the work |
| **One word = a saved list, two or more = stock codes** | keeps "bank" (your list) apart from BANK (a real stock code) |
| **The two fixes stay out of Telegram** | they are research; `/portfolio` keeps the 4 basic splits |

### Known gaps (Phase 2)

- **Survivorship bias:** past IDX80 lists aren't loaded, so all results are too good. Needed before Phase 3.

---

## Data problems found, and what we did

| Flag | Problem | Rows | Cause | Rule |
|---|---|---|---|---|
| `holiday_filler` | rows on days the market was closed, previous price copied, volume 0 | 3.475 (49 dates) | Yahoo fills closed days | IHSG has no row that day and volume is 0 |
| `no_trading` | market open, stock volume 0 | 3.252 | real: suspensions, stuck at the Rp50 floor (BKSL 2016 → Aug 2022) | IHSG has a row that day but volume is 0 |
| `price_spike` | single days 10× / 5× too low | 5 | MAPI split 1:10 and TOWR split 1:5 in June 2018; Yahoo applied the split twice on a few May 2018 days | price more than 3× away from the median of the 7 days around it |

What we tried and dropped:
- **yfinance `repair=True`:** made for split and 100× errors, but repaired 0 of these rows,
  needs scipy + scikit-learn, and took ~30 s for MAPI.
- **"Move > 35% vs yesterday":** also flags the correct day right after each wrong one
  (6 good MAPI days). The median rule (a Hampel filter) flags exactly the 5 wrong days.

Sources: [yfinance price repair](https://ranaroussi.github.io/yfinance/advanced/price_repair.html) ·
[MAPI 1:10 split](https://market.bisnis.com/read/20180507/190/792689/mitra-adiperkasa-mapi-bakal-stock-split-110) ·
[TOWR split](https://market.bisnis.com/read/20180625/192/809450/sarana-menara-towr-eksekusi-stock-split-mulai-awal-juli-2018) ·
[BKSL leaves Rp50](https://emitennews.com/news/kabar-right-issue-angkat-saham-sentul-city-bksl-dari-level-gocap) ·
[Hampel identifier](https://blogs.sas.com/content/iml/2021/06/01/hampel-filter-robust-outliers.html)

---

## Decisions (and why)

| Decision | Why |
|---|---|
| **PostgreSQL** instead of DuckDB (the plan said DuckDB) | PostgreSQL is what jobs ask for; worth it for the CV. DuckDB would have been enough technically |
| **Migrations** (numbered SQL files + `schema_migrations`) | any new database (test, laptop, AWS later) gets the same structure with one command; never edit an applied file, add a new one |
| **Upserts** (`INSERT ... ON CONFLICT`) everywhere | every command is safe to run again; no duplicates |
| **Re-download the full 10 years** on every `update` | Yahoo rewrites the adjusted close for the whole past after each dividend or split |
| **Keep former IDX80 members** | survivorship bias: research on today's winners only looks better than reality |
| **Flag bad days, don't edit or delete prices** | `update` would bring Yahoo's values back; holiday and no-trade days have no "right" number; raw data stays honest |
| **IHSG as the market calendar** | official IDX holiday lists are only in the repo for 2026–2027; checked: no date where IHSG is missing but stocks traded |
| **A separate test database** (`ihsg_test`) | tests wipe it and plant a known fake market; the real data is never touched. Tests refuse any database not named `*_test` |

---

## Known gaps

- **IDX80 membership** only covers the current period (from 18 Nov 2026). The 2–17 Nov window
  and older lists need past IDX announcements. Needed before Phase 3 backtests.
- **Delisted stocks** (`delisted_on`) not filled yet.
- **`update` + `check` don't run automatically** every day yet.
- **The 5 wrong prices are left out, not corrected.** A corrections table can come later if needed.
- **`prices_clean` is `SELECT p.*`:** a migration that adds a column to `prices` must also
  re-create the view.
- **Today's unfinished bar:** `update` during market hours saves an intraday price; the next run overwrites it.
- **`staging` is not merged into `main` yet.**

---

## Concepts covered so far

SQL and databases: tables, primary keys, foreign keys (incl. two-column and `ON DELETE CASCADE`),
`CHECK` and `NOT NULL` rules, migrations, transactions (all or nothing), upserts, `COALESCE`,
`GROUP BY` with `avg`/`min`/`max`/`count`, `JOIN` / `LEFT JOIN`, `EXISTS` / `NOT EXISTS`,
views, `WITH` (CTEs), window functions (`row_number`, `lag`), median (`percentile_cont`), indexes.

Python and testing: `pyproject.toml` and console scripts, uv, psycopg, pytest (discovery,
`assert`, fixtures, `monkeypatch`), unit tests vs database tests.

Finance and data: IDX80 / IHSG, survivorship bias, raw vs adjusted close, stock splits,
reporting currency, holiday filler rows, suspensions and the Rp50 floor, outlier detection.

Risk (Phase 1): daily returns, average / variance / standard deviation / covariance,
volatility and the √time rule, rolling volatility, maximum drawdown ("−50% needs +100%"),
beta, correlation and R², the risk-free rate and opportunity cost, Sharpe and Sortino,
volatility drag, VaR and Expected Shortfall (history, bell curve, Monte Carlo: bell slips vs
real slips / bootstrap), fat tails, skew and kurtosis, walk-forward VaR backtest (no
look-ahead), the Kupiec test (likelihood ratio, p-value), volatility clustering, filtered
historical simulation (experiment).
