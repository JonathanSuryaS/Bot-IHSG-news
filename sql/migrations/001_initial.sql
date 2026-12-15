-- 001_initial: the first three tables of the quant database.
--
-- Applied once by `uv run quant-data init` (src/quant/db.py), which records it
-- in schema_migrations. Never edit this file after it has been applied: add a
-- new numbered file (002_...) for changes instead.
-- Terms (security, adjusted price, constituent, ...): docs/glossary.md.


-- ---------------------------------------------------------------------------
-- securities: one row per thing that has a price (stocks and indexes).
-- "Security" is the finance word for a tradable instrument.
-- ---------------------------------------------------------------------------
CREATE TABLE securities (
    code          TEXT PRIMARY KEY,              -- 'BBRI', or 'IHSG' for the index
    yahoo_symbol  TEXT NOT NULL UNIQUE,          -- 'BBRI.JK', '^JKSE'
    kind          TEXT NOT NULL DEFAULT 'stock'
                  CHECK (kind IN ('stock', 'index')),
    name          TEXT,                          -- 'Bank Rakyat Indonesia'
    currency      TEXT,                          -- reporting currency: 'IDR', 'USD' (the ADRO lesson)
    listed_on     DATE,                          -- first trading day, if known
    delisted_on   DATE,                          -- NULL while still listed
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- IDX stock codes are exactly 4 capital letters; indexes are free-form.
    CONSTRAINT stock_code_format CHECK (kind <> 'stock' OR code ~ '^[A-Z]{4}$'),
    CONSTRAINT delisted_after_listed CHECK (delisted_on IS NULL OR listed_on IS NULL
                                            OR delisted_on >= listed_on)
);


-- ---------------------------------------------------------------------------
-- prices: one row per security per trading day (daily OHLCV).
-- ~80 stocks x ~245 days x 10 years = ~200.000 rows to start.
-- ---------------------------------------------------------------------------
CREATE TABLE prices (
    code        TEXT NOT NULL REFERENCES securities (code),   -- must be a known security
    date        DATE NOT NULL,                                 -- trading day (WIB)
    open        NUMERIC(14, 4),
    high        NUMERIC(14, 4),
    low         NUMERIC(14, 4),
    close       NUMERIC(14, 4) NOT NULL,                       -- raw price as traded that day
    adj_close   NUMERIC(18, 6),                                -- adjusted for splits/dividends: use for returns
    volume      BIGINT,                                        -- shares traded (NULL for indexes on Yahoo)
    source      TEXT NOT NULL DEFAULT 'yahoo',
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- One row per security per day: the downloader can re-run without duplicates
    -- (INSERT ... ON CONFLICT (code, date) DO UPDATE).
    PRIMARY KEY (code, date),

    -- Impossible values are refused by the database itself. Merely *suspicious*
    -- values (a 40% jump, a missing day) are allowed and flagged by the quality report.
    CONSTRAINT positive_prices CHECK (close > 0 AND (adj_close IS NULL OR adj_close > 0)
                                      AND (open IS NULL OR open > 0)
                                      AND (high IS NULL OR high > 0)
                                      AND (low  IS NULL OR low  > 0)),
    CONSTRAINT high_not_below_low CHECK (high IS NULL OR low IS NULL OR high >= low),
    CONSTRAINT volume_not_negative CHECK (volume IS NULL OR volume >= 0)
);

-- The primary key already makes "one stock over time" fast (code first).
-- This index makes "all stocks on one day" fast too (cross-sectional queries,
-- e.g. ranking every stock by momentum on a date).
CREATE INDEX prices_date_idx ON prices (date);


-- ---------------------------------------------------------------------------
-- index_constituents: which stocks were in an index (e.g. IDX80), per period.
-- One row per stock per review period, exactly as IDX announces them.
-- Lets research ask "who was in IDX80 on 2021-03-15?" instead of using
-- today's list for the past (survivorship bias, glossary section 8).
-- ---------------------------------------------------------------------------
CREATE TABLE index_constituents (
    index_name    TEXT NOT NULL,                              -- 'IDX80'
    period_start  DATE NOT NULL,
    period_end    DATE NOT NULL,
    code          TEXT NOT NULL REFERENCES securities (code),
    source        TEXT,                                       -- announcement number or URL

    PRIMARY KEY (index_name, period_start, code),
    CONSTRAINT period_in_order CHECK (period_end >= period_start)
);
