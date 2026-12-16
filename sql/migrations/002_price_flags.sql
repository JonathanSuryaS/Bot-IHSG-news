-- 002_price_flags: mark bad price days, and a clean view for research.
--
-- Raw prices are never edited (the next `quant-data update` would bring
-- Yahoo's values back anyway). Instead, `quant-data check` lists the bad days
-- in price_flags, and research reads prices_clean = prices minus those days.
-- Terms: docs/glossary.md.


-- ---------------------------------------------------------------------------
-- price_flags: one row per bad day, and why it's bad.
-- Rebuilt from scratch by every `quant-data check`.
-- ---------------------------------------------------------------------------
CREATE TABLE price_flags (
    code        TEXT NOT NULL,
    date        DATE NOT NULL,
    flag        TEXT NOT NULL
                CHECK (flag IN ('holiday_filler',   -- market closed, Yahoo filled the day in
                                'price_spike',      -- one-day move IDX doesn't allow (Yahoo error)
                                'no_trading')),     -- market open, but this stock didn't trade
    detail      TEXT,                               -- e.g. '-90.0% in one day'
    flagged_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- A day can have more than one flag, but each flag only once.
    PRIMARY KEY (code, date, flag),

    -- You can only flag a day that exists in prices. If that price row is ever
    -- deleted, its flags are deleted with it (no flags pointing at nothing).
    FOREIGN KEY (code, date) REFERENCES prices (code, date) ON DELETE CASCADE
);


-- ---------------------------------------------------------------------------
-- prices_clean: prices without the flagged days. A VIEW is a saved query: it
-- stores no data of its own and is always up to date with both tables.
-- Research (Phase 1+) reads from here, never from raw prices.
-- ---------------------------------------------------------------------------
CREATE VIEW prices_clean AS
SELECT p.*
FROM prices p
WHERE NOT EXISTS (
    SELECT 1
    FROM price_flags f
    WHERE f.code = p.code
      AND f.date = p.date
);
