-- 003_stock_lists: your own named lists of stocks, e.g. 'bank' = BBCA, BBRI, ASII.
--
-- Managed by `uv run quant-list` (src/quant/lists.py). Separate from the
-- watchlist (config/watchlist.yaml), which drives the daily brief and alerts.


-- ---------------------------------------------------------------------------
-- stock_lists: one row per list.
-- ---------------------------------------------------------------------------
CREATE TABLE stock_lists (
    name        TEXT PRIMARY KEY                          -- no two lists with the same name
                CHECK (name ~ '^[a-z][a-z0-9_-]{0,29}$'), -- small letters, digits, - and _
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ---------------------------------------------------------------------------
-- stock_list_items: which stocks are in which list, one row per stock per list.
-- A stock can be in many lists, and a list has many stocks ("many-to-many"),
-- so the pairs get a table of their own.
-- ---------------------------------------------------------------------------
CREATE TABLE stock_list_items (
    list_name  TEXT NOT NULL REFERENCES stock_lists (name)
               ON DELETE CASCADE,                         -- deleting a list deletes its rows here
    code       TEXT NOT NULL REFERENCES securities (code),-- unknown codes are refused
    position   BIGINT GENERATED ALWAYS AS IDENTITY,       -- keeps the order you typed them in

    PRIMARY KEY (list_name, code)                         -- a stock is in a list only once
);
