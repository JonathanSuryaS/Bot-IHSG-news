"""Checks for quant.quality against a REAL Postgres: the throwaway test database
from TEST_DATABASE_URL (never the real one).

Every test starts by wiping that database and rebuilding it with the
migrations, then plants a tiny fake market with each problem on purpose.
Skipped when TEST_DATABASE_URL is not set or the server is not reachable.
"""

from datetime import date, timedelta

import psycopg
import pytest

from quant import db, quality

try:
    TEST_URL = db.database_url("TEST_DATABASE_URL")
except db.ConfigError:
    TEST_URL = None

pytestmark = pytest.mark.skipif(TEST_URL is None, reason="TEST_DATABASE_URL not set")

DAY = [date(2026, 1, 5) + timedelta(days=i) for i in range(12)]   # day 0 .. day 11
HOLIDAY, NO_TRADE, WRONG, AFTER_WRONG = 4, 6, 8, 9               # the planted problems


@pytest.fixture
def conn():
    """An EMPTY test database, rebuilt by the migrations."""
    try:
        c = psycopg.connect(TEST_URL)
    except psycopg.OperationalError as e:
        pytest.skip(f"test database not reachable: {e.__class__.__name__}")
    with c:
        name = c.execute("SELECT current_database()").fetchone()[0]
        if not name.endswith("_test"):   # safety lock: never wipe the real database
            pytest.fail(f"refusing to wipe {name!r}: TEST_DATABASE_URL must point at a *_test database")
        c.execute("DROP SCHEMA public CASCADE")   # delete every table and view...
        c.execute("CREATE SCHEMA public")         # ...and start empty
        c.commit()
        db.migrate(c)
        yield c


def add_price(conn, code: str, day: int, close: float, volume: int = 1000):
    conn.execute(
        "INSERT INTO prices (code, date, open, high, low, close, adj_close, volume)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (code, DAY[day], close, close, close, close, close, volume))


@pytest.fixture
def market(conn):
    """IHSG + two stocks over 12 days, with the three problems planted:

    day 4   market closed: no IHSG row; Yahoo filled both stocks with volume 0
    day 6   AAAA has volume 0 while the market is open
    day 8   AAAA price 80 among ~800s (a Yahoo error)
    day 9   AAAA back at 815: correct, must NOT be flagged
    """
    conn.execute("INSERT INTO securities (code, yahoo_symbol, kind) VALUES"
                 " ('IHSG', '^JKSE', 'index'), ('AAAA', 'AAAA.JK', 'stock'), ('BBBB', 'BBBB.JK', 'stock')")
    aaaa = [800, 805, 810, 800, 800, 795, 800, 800, 80, 815, 805, 810]
    for d in range(12):
        if d != HOLIDAY:
            add_price(conn, "IHSG", d, 7000 + d)
        add_price(conn, "AAAA", d, aaaa[d], volume=0 if d in (HOLIDAY, NO_TRADE) else 1000)
        add_price(conn, "BBBB", d, 500 + d, volume=0 if d == HOLIDAY else 1000)
    conn.commit()
    return conn


def flagged(conn, flag: str) -> set[tuple[str, date]]:
    rows = conn.execute("SELECT code, date FROM price_flags WHERE flag = %s", (flag,))
    return set(rows.fetchall())


# Test 1: the migrations build an empty database, and a second run does nothing
def test_migrations_apply_once(conn):
    versions = {v for (v,) in conn.execute("SELECT version FROM schema_migrations")}
    assert versions == {"001_initial", "002_price_flags", "003_stock_lists"}
    assert db.migrate(conn) == []


# Test 2: only the day the market was closed is a holiday_filler, for both stocks
def test_holiday_filler(market):
    quality.run(market)
    assert flagged(market, "holiday_filler") == {("AAAA", DAY[HOLIDAY]), ("BBBB", DAY[HOLIDAY])}


# Test 3: volume 0 on an open market day is no_trading (and the holiday is not)
def test_no_trading(market):
    quality.run(market)
    assert flagged(market, "no_trading") == {("AAAA", DAY[NO_TRADE])}


# Test 4: the wrong price is flagged, the correct day right after it is NOT
def test_price_spike_flags_only_the_wrong_day(market):
    quality.run(market)
    spikes = flagged(market, "price_spike")
    assert spikes == {("AAAA", DAY[WRONG])}
    assert ("AAAA", DAY[AFTER_WRONG]) not in spikes


# Test 5: running twice gives the same flags; prices untouched; prices_clean leaves them out
def test_rerun_is_stable_and_clean_view_excludes_flags(market):
    first = quality.run(market)
    second = quality.run(market)
    assert first == second == {"holiday_filler": 2, "no_trading": 1, "price_spike": 1}
    assert market.execute("SELECT count(*) FROM price_flags").fetchone()[0] == 4   # not 8
    total, clean = quality.row_counts(market)
    assert total == 11 + 12 + 12          # IHSG has no holiday row; nothing deleted
    assert clean == total - 4
    hidden = market.execute(
        "SELECT count(*) FROM prices_clean WHERE code = 'AAAA' AND date = %s", (DAY[WRONG],)).fetchone()[0]
    assert hidden == 0
