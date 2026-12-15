"""Load the stock list (config/universe.yaml) into the securities table.

    uv run quant-data load-universe

Saves IHSG (the benchmark), every current IDX80 member and every former
member (kept against survivorship bias). Safe to re-run: rows are upserted,
so a second run updates them instead of creating duplicates.
"""

from __future__ import annotations

import re

from quant import CONFIG_DIR

BENCHMARK_CODE = "IHSG"


def load_config(path=CONFIG_DIR / "universe.yaml") -> dict:
    import yaml

    return yaml.safe_load(path.read_text())


def securities_from_config(cfg: dict) -> list[dict]:
    """One row per security: IHSG first, then current members, then former members."""
    rows = [{"code": BENCHMARK_CODE, "yahoo_symbol": cfg["benchmark"], "kind": "index",
             "name": "IHSG", "currency": "IDR"}]
    former = [code for group in cfg.get("former_members") or [] for code in group["codes"]]
    seen = set()
    for code in list(cfg["members"]) + former:
        if code in seen:  # a code listed twice is saved once
            continue
        seen.add(code)
        rows.append({"code": code, "yahoo_symbol": f"{code}.JK", "kind": "stock",
                     "name": None, "currency": None})  # filled by fetch_details()
    return rows


def clean_name(name: str) -> str:
    """'PT Bank Rakyat Indonesia (Persero) Tbk' -> 'Bank Rakyat Indonesia'."""
    name = re.sub(r"\b(PT|Tbk|Persero)\b\.?", "", name, flags=re.I)
    name = re.sub(r"[().,]", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def fetch_details(row: dict) -> dict:
    """Ask Yahoo for one stock's name and reporting currency (IDR, USD, ...).
    Returns them, or None for anything Yahoo doesn't have."""
    import yfinance as yf

    info = yf.Ticker(row["yahoo_symbol"]).info or {}
    raw_name = info.get("longName") or info.get("shortName")
    currency = info.get("financialCurrency")
    return {"name": clean_name(raw_name) if raw_name else None,
            "currency": currency.upper() if currency else None}


# Insert a new row, or update it if this code is already in the table.
UPSERT_SECURITY = """
    INSERT INTO securities (code, yahoo_symbol, kind, name, currency)
    VALUES (%(code)s, %(yahoo_symbol)s, %(kind)s, %(name)s, %(currency)s)
    ON CONFLICT (code) DO UPDATE SET
        yahoo_symbol = EXCLUDED.yahoo_symbol,
        kind         = EXCLUDED.kind,
        name         = COALESCE(EXCLUDED.name, securities.name),          -- Yahoo empty?
        currency     = COALESCE(EXCLUDED.currency, securities.currency),  -- keep the old value
        updated_at   = now()
"""


def save_securities(conn, rows: list[dict]) -> int:
    """Save all rows in ONE transaction: either every row is saved, or none."""
    with conn.transaction():
        for row in rows:
            conn.execute(UPSERT_SECURITY, row)
    return len(rows)


# ---------- index membership ----------

def constituent_period(cfg: dict) -> tuple:
    """From when to when the `members` list is exactly right."""
    start = cfg.get("current_list_since") or cfg["period"]["start"]
    return start, cfg["period"]["end"]


# "This stock is in this index for this period." Upsert again: re-running
# only refreshes period_end and source.
UPSERT_CONSTITUENT = """
    INSERT INTO index_constituents (index_name, period_start, period_end, code, source)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (index_name, period_start, code) DO UPDATE SET
        period_end = EXCLUDED.period_end,
        source     = EXCLUDED.source
"""

# A code you removed from universe.yaml is removed from that same period too,
# so the database always matches the file.  `code = ANY(list)` = "code is in the list".
DELETE_REMOVED_CONSTITUENTS = """
    DELETE FROM index_constituents
    WHERE index_name = %s AND period_start = %s AND NOT (code = ANY(%s))
"""


def save_constituents(conn, cfg: dict) -> dict:
    """Save the membership rows in ONE transaction.
    Call save_securities() first: every code must already exist in securities."""
    index_name = cfg["index"]
    start, end = constituent_period(cfg)
    members = list(cfg["members"])
    source = "; ".join(cfg.get("sources") or [])
    with conn.transaction():
        for code in members:
            conn.execute(UPSERT_CONSTITUENT, (index_name, start, end, code, source))
        removed = conn.execute(DELETE_REMOVED_CONSTITUENTS, (index_name, start, members)).rowcount
    return {"index": index_name, "start": start, "end": end,
            "members": len(members), "removed": removed}
