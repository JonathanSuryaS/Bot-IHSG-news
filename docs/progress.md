# Quant lab progress

Where the IDX quant lab stands, what was decided and why. Direction and phases:
[plan.md](plan.md). Terms: [glossary.md](glossary.md). Calculations with worked examples:
[formulas.md](formulas.md). Bot features: [STATUS.md](STATUS.md).

Last updated: 16 Dec 2026.

```
✅ Phase 0  Fix the base, build the data store      done 16 Dec 2026
👉 Phase 1  Returns, risk and statistics (/risiko)  next
   Phase 2  Portfolio construction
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
| `schema_migrations` | 2 (`001_initial`, `002_price_flags`) | `quant-data init` |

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
uv run pytest                    # 98 tests; database tests use TEST_DATABASE_URL (ihsg_test)
```

Code: [src/quant/](../src/quant/) · schema: [sql/migrations/](../sql/migrations/) ·
connection string: `DATABASE_URL` / `TEST_DATABASE_URL` in `.env` (not in git, see `.env.example`).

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
