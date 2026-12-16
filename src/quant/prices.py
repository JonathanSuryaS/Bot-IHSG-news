"""Daily prices from Yahoo into the prices table.

    uv run quant-data update          # every security in the securities table
    uv run quant-data update BBRI     # only these codes

Downloads the FULL history (YEARS years) every time and upserts it. Why not
only the new days: after every dividend or split, Yahoo rewrites the adjusted
close for the whole past, so old adj_close values would go out of date.
"""

from __future__ import annotations

import math

YEARS = 10


# ---------- Yahoo ----------

def download(symbol: str, years: int = YEARS):
    """Daily Open/High/Low/Close/Adj Close/Volume, oldest first.
    auto_adjust=False keeps BOTH the raw close and the adjusted close."""
    import yfinance as yf

    return yf.Ticker(symbol).history(period=f"{years}y", interval="1d",
                                     auto_adjust=False, actions=False)


def _num(value) -> float | None:
    """Yahoo uses NaN for 'no value'; the database uses NULL (None)."""
    if value is None:
        return None
    value = float(value)
    return None if math.isnan(value) else value


def to_rows(code: str, df) -> tuple[list[tuple], int]:
    """Yahoo's table -> database rows. Rows the database would refuse (no close,
    a price <= 0, high below low, negative volume) are skipped and counted."""
    rows, skipped = [], 0
    for ts, r in df.iterrows():
        o, h, l = _num(r.get("Open")), _num(r.get("High")), _num(r.get("Low"))
        close, adj, vol = _num(r.get("Close")), _num(r.get("Adj Close")), _num(r.get("Volume"))
        given = [p for p in (o, h, l, close, adj) if p is not None]
        if (close is None or any(p <= 0 for p in given)
                or (h is not None and l is not None and h < l)
                or (vol is not None and vol < 0)):
            skipped += 1
            continue
        rows.append((code, ts.date(), o, h, l, close, adj,
                     int(vol) if vol is not None else None))
    return rows, skipped


# ---------- database ----------

# One row per security per day. Re-running updates the row instead of duplicating it.
UPSERT_PRICE = """
    INSERT INTO prices (code, date, open, high, low, close, adj_close, volume)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (code, date) DO UPDATE SET
        open       = EXCLUDED.open,
        high       = EXCLUDED.high,
        low        = EXCLUDED.low,
        close      = EXCLUDED.close,
        adj_close  = EXCLUDED.adj_close,     -- refreshed: Yahoo rewrites it after dividends
        volume     = EXCLUDED.volume,
        fetched_at = now()
"""


def targets(conn, codes: list[str] | None = None) -> list[tuple[str, str]]:
    """(code, yahoo_symbol) to update: IHSG first, then stocks A-Z.
    With codes: only those (unknown codes are simply not returned)."""
    sql = "SELECT code, yahoo_symbol FROM securities"
    params: tuple = ()
    if codes:
        sql += " WHERE code = ANY(%s)"
        params = (codes,)
    sql += " ORDER BY kind = 'stock', code"   # false (index) sorts before true (stock)
    rows = conn.execute(sql, params).fetchall()
    conn.commit()  # end this read, so each stock below gets its own real transaction
    return rows


def save_prices(conn, rows: list[tuple]) -> None:
    """All days of ONE stock in one transaction: all saved, or none."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(UPSERT_PRICE, rows)   # sends all ~2.500 rows in one go


def update_one(conn, code: str, symbol: str, years: int = YEARS) -> dict:
    """Download one security and save it. Returns what happened."""
    rows, skipped = to_rows(code, download(symbol, years))
    if rows:
        save_prices(conn, rows)
    return {"saved": len(rows), "skipped": skipped,
            "first": rows[0][1] if rows else None,
            "last": rows[-1][1] if rows else None}
