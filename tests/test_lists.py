"""Tests for quant-list (src/quant/lists.py) against the throwaway test database.

The `conn` and `market` fixtures come from test_quality_db: an empty *_test
database, rebuilt by the migrations, with IHSG, AAAA and BBBB in it.
"""

import psycopg
import pytest

from quant import db, lists
from quant.lists import ListError
from test_quality_db import TEST_URL, conn, market  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(TEST_URL is None, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def stocks(market, monkeypatch):  # noqa: F811
    """AAAA, BBBB, CCCC and DDDD with a price; EEEE is known but has no prices."""
    for code in ("CCCC", "DDDD", "EEEE"):
        market.execute("INSERT INTO securities (code, yahoo_symbol) VALUES (%s, %s)", (code, f"{code}.JK"))
        if code != "EEEE":
            market.execute("INSERT INTO prices (code, date, close) VALUES (%s, '2026-01-05', 100)", (code,))
    market.commit()
    monkeypatch.setattr(db, "connect", lambda url=None: psycopg.connect(TEST_URL))
    return market


# Test 1: the whole life of a list: create, read, update, delete
def test_crud(stocks):
    assert lists.create(stocks, "Bank", ["bbbb.jk", "aaaa,BBBB"]) == ["BBBB", "AAAA"]   # cleaned, order kept
    assert lists.read(stocks, "BANK") == ["BBBB", "AAAA"]
    assert lists.add(stocks, "bank", ["CCCC"]) == ["BBBB", "AAAA", "CCCC"]
    assert lists.remove(stocks, "bank", ["AAAA"]) == ["BBBB", "CCCC"]
    lists.create(stocks, "all4", ["AAAA", "BBBB", "CCCC", "DDDD"])                       # a stock in two lists
    assert lists.read_all(stocks) == {"all4": ["AAAA", "BBBB", "CCCC", "DDDD"], "bank": ["BBBB", "CCCC"]}
    before = stocks.execute("SELECT count(*) FROM prices").fetchone()
    assert lists.delete(stocks, "bank") == ["BBBB", "CCCC"]
    assert list(lists.read_all(stocks)) == ["all4"]
    assert stocks.execute("SELECT count(*) FROM prices").fetchone() == before            # prices untouched


# Test 2: refused, with nothing half-saved
@pytest.mark.parametrize("action, message", [
    (lambda c: lists.create(c, "bank", ["AAAA", "CCCC"]), "already exists"),
    (lambda c: lists.create(c, "x", ["AAAA"]), "at least 2"),
    (lambda c: lists.create(c, "x", ["AAAA", "NOPE"]), "price database: NOPE"),
    (lambda c: lists.create(c, "x", ["AAAA", "IHSG"]), "price database: IHSG"),    # an index, not a stock
    (lambda c: lists.create(c, "x", ["AAAA", "EEEE"]), "price database: EEEE"),    # no prices
    (lambda c: lists.create(c, "my list", ["AAAA", "BBBB"]), "can't be a list name"),
    (lambda c: lists.add(c, "bank", ["CCCC", "AAAA"]), "already in 'bank': AAAA"),
    (lambda c: lists.add(c, "nope", ["CCCC"]), "no list called 'nope'"),
    (lambda c: lists.add(c, "bank", [","]), "at least one"),
    (lambda c: lists.remove(c, "bank", ["CCCC"]), "not in 'bank': CCCC"),
    (lambda c: lists.remove(c, "bank", ["AAAA"]), "at least 2"),
    (lambda c: lists.delete(c, "nope"), "no list called 'nope'"),
])
def test_refused(stocks, action, message):
    lists.create(stocks, "bank", ["AAAA", "BBBB"])
    with pytest.raises(ListError, match=message):
        action(stocks)
    assert lists.read_all(stocks) == {"bank": ["AAAA", "BBBB"]}


# Test 3: the database refuses bad rows on its own, whatever the Python code does
@pytest.mark.parametrize("sql, error", [
    ("INSERT INTO stock_list_items (list_name, code) VALUES ('bank', 'NOPE')", psycopg.errors.ForeignKeyViolation),
    ("INSERT INTO stock_list_items (list_name, code) VALUES ('bank', 'AAAA')", psycopg.errors.UniqueViolation),
    ("INSERT INTO stock_lists (name) VALUES ('My List')", psycopg.errors.CheckViolation),
])
def test_database_rules(stocks, sql, error):
    lists.create(stocks, "bank", ["AAAA", "BBBB"])
    with pytest.raises(error):
        stocks.execute(sql)


# Test 4: one word is a list (even one spelled like a code), more words are codes
def test_one_word_rule(stocks):
    lists.create(stocks, "aaaa", ["BBBB", "CCCC"])
    stocks.commit()
    assert lists.resolve(["AAAA"]) == ["BBBB", "CCCC"]
    assert lists.resolve(["aaaa", "bbbb.jk"]) == ["AAAA", "BBBB"]
    assert lists.resolve(["AAAA,BBBB"]) == ["AAAA", "BBBB"]
    with pytest.raises(ListError, match="no list called"):
        lists.resolve(["CCCC"])


# Test 5: the command really saves (each call is a new connection), and exit codes
def test_command(stocks, capsys):
    def go(*args):
        code = lists.main(list(args))
        out = capsys.readouterr()
        return code, out.out + out.err

    assert "no lists yet" in go("show")[1]
    assert go("create", "bank", "AAAA", "BBBB") == (0, "created  bank: AAAA BBBB (2 stocks)\n")
    assert go("add", "bank", "CCCC")[0] == 0
    assert go("remove", "bank", "AAAA")[0] == 0
    assert go("show", "bank") == (0, "bank: BBBB CCCC (2 stocks)\n")
    assert "bank   2 stocks  BBBB CCCC" in go()[1]
    assert go("add", "bank", "NOPE")[0] == 1
    assert go("delete", "bank")[0] == 0 and go("show", "bank")[0] == 1
    for bad in (("create", "bank"), ("rename", "a", "b"), ("delete",)):
        assert go(*bad)[0] == 2


# Test 6: before `quant-data init` has run, the message says what to do
def test_tables_missing(stocks, capsys):
    stocks.execute("DROP TABLE stock_list_items, stock_lists")
    stocks.commit()
    assert lists.main(["show"]) == 1
    assert "quant-data init" in capsys.readouterr().err
