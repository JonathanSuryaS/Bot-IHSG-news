"""Data-quality check: list the bad price days in price_flags.

    uv run quant-data check

Raw prices are never edited (the next `update` would bring Yahoo's values
back anyway). Every run clears price_flags and rebuilds it in one transaction,
so the flags always match the current prices. Research reads prices_clean,
which is prices minus the flagged days (sql/migrations/002_price_flags.sql).

The three checks:
  holiday_filler  market closed (IHSG has no row that day) and volume 0.
                  Yahoo fills closed days with a copy of the previous price.
  no_trading      market open (IHSG has a row) but this stock's volume is 0:
                  suspended, or stuck at the minimum price with no buyers.
                  The price is real but says nothing.
  price_spike     price more than SPIKE_RATIO x away from the median of the
                  days around it (Hampel-style). Catches Yahoo errors such as
                  MAPI/TOWR May 2018 (a split adjustment applied twice). A
                  plain "big move vs yesterday" rule would also flag the
                  correct day right after each wrong one.
"""

from __future__ import annotations

BENCHMARK = "IHSG"   # its trading days are our market calendar
SPIKE_WINDOW = 3     # days on each side: 3 + the day itself + 3 = 7 days
SPIKE_RATIO = 3      # IDX price limits make a real 3x gap within days near impossible

PARAMS = {"benchmark": BENCHMARK, "window": SPIKE_WINDOW, "ratio": SPIKE_RATIO}


CHECKS = {
    # Market closed: IHSG has no row on this date, and the stock shows volume 0.
    "holiday_filler": """
        INSERT INTO price_flags (code, date, flag, detail)
        SELECT p.code, p.date, 'holiday_filler', 'market closed (no IHSG day), volume 0'
        FROM prices p
        WHERE p.code <> %(benchmark)s
          AND p.volume = 0
          AND NOT EXISTS (SELECT 1 FROM prices i
                          WHERE i.code = %(benchmark)s AND i.date = p.date)
    """,

    # Market open: IHSG has a row on this date, but the stock shows volume 0.
    "no_trading": """
        INSERT INTO price_flags (code, date, flag, detail)
        SELECT p.code, p.date, 'no_trading', 'market open, but volume 0'
        FROM prices p
        WHERE p.code <> %(benchmark)s
          AND p.volume = 0
          AND EXISTS (SELECT 1 FROM prices i
                      WHERE i.code = %(benchmark)s AND i.date = p.date)
    """,

    # Price far from its neighbours' median.
    #   numbered:    number each stock's days 1, 2, 3, ... (row_number)
    #   with_median: for every day, the median price of the days numbered
    #                n-3 .. n+3 of the same stock (percentile_cont 0.5 = median)
    "price_spike": """
        WITH numbered AS (
            SELECT code, date, COALESCE(adj_close, close) AS px,
                   row_number() OVER (PARTITION BY code ORDER BY date) AS n
            FROM prices
        ),
        with_median AS (
            SELECT a.code, a.date, a.px,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY b.px)::numeric AS median
            FROM numbered a
            JOIN numbered b
              ON b.code = a.code
             AND b.n BETWEEN a.n - %(window)s AND a.n + %(window)s
            GROUP BY a.code, a.date, a.px
        )
        INSERT INTO price_flags (code, date, flag, detail)
        SELECT code, date, 'price_spike',
               'price ' || round(px, 2) || ' vs median ' || round(median, 2)
               || ' of the days around it (' || round(px / median, 2) || 'x)'
        FROM with_median
        WHERE px > median * %(ratio)s
           OR px < median / %(ratio)s
    """,
}


def run(conn) -> dict[str, int]:
    """Clear all flags and run every check, in ONE transaction.
    Returns how many days each check flagged."""
    counts = {}
    with conn.transaction():
        conn.execute("DELETE FROM price_flags")
        for flag, sql in CHECKS.items():
            counts[flag] = conn.execute(sql, PARAMS).rowcount
    return counts


def worst_stocks(conn, limit: int = 5) -> dict[str, list[tuple[str, int]]]:
    """Per flag: the stocks with the most flagged days."""
    rows = conn.execute("""
        SELECT flag, code, count(*) AS days
        FROM price_flags
        GROUP BY flag, code
        ORDER BY flag, days DESC, code""").fetchall()
    out: dict[str, list[tuple[str, int]]] = {}
    for flag, code, days in rows:
        if len(out.setdefault(flag, [])) < limit:
            out[flag].append((code, days))
    return out


def row_counts(conn) -> tuple[int, int]:
    """(rows in prices, rows in prices_clean)."""
    return conn.execute(
        "SELECT (SELECT count(*) FROM prices), (SELECT count(*) FROM prices_clean)").fetchone()
