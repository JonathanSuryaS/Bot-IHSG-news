"""Tests for /list (src/brief/lists.py): the Indonesian Telegram replies, saved
in the throwaway test database (AAAA, BBBB, CCCC and DDDD have prices, EEEE not).
The saving itself is tested in tests/test_lists.py.
"""

import psycopg
import pytest

from brief import lists, portfolio
from quant import db
from quant import lists as saved
from test_lists import stocks  # noqa: F401  (fixture)
from test_quality_db import TEST_URL, conn, market  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(TEST_URL is None, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def go(stocks, capsys):  # noqa: F811
    """Run `/list ...` -> (exit code, reply). Each call is a new connection, like in Telegram."""
    def run(text=""):
        code = lists.main([text])
        return code, capsys.readouterr().out
    return run


# Test 1: the whole life of a list, in Indonesian, really saved each time
def test_life_of_a_list(go, stocks):  # noqa: F811
    assert "Belum ada daftar" in go()[1]
    code, reply = go("create Bank aaaa.jk, BBBB")
    assert code == 0 and "✅ Dibuat. bank: AAAA · BBBB (2 saham)" in reply and "/portfolio bank" in reply
    assert "bank: AAAA · BBBB · CCCC (3 saham)" in go("add bank CCCC")[1]
    assert "bank: BBBB · CCCC (2 saham)" in go("REMOVE bank AAAA")[1]
    for same in ("", "show", "bank", "show bank"):
        assert "bank: BBBB · CCCC (2 saham)" in go(same)[1], same
    assert saved.read_all(stocks) == {"bank": ["BBBB", "CCCC"]}        # quant-list sees the same list
    stocks.rollback()
    code, reply = go("delete bank")
    assert code == 0 and "/list create bank BBBB CCCC" in reply        # how to undo it
    assert saved.read_all(stocks) == {}


# Test 2: refused in Indonesian, with nothing changed
@pytest.mark.parametrize("text, message", [
    ("create bank AAAA CCCC", "Daftar 'bank' sudah ada"),
    ("create x AAAA", "minimal 2 saham"),
    ("create x AAAA NOPE EEEE", "Tidak ada di database harga: NOPE, EEEE"),
    ("create 9x AAAA BBBB", "'9x' tidak bisa jadi nama daftar"),
    ("create add AAAA BBBB", "'add' adalah perintah"),
    ("add bank CCCC AAAA", "Sudah ada di 'bank': AAAA"),
    ("add bank NOPE", "Tidak ada di database harga: NOPE"),
    ("add nope CCCC", "Tidak ada daftar bernama 'nope'. Daftar kamu: bank"),
    ("remove bank CCCC", "Tidak ada di 'bank': CCCC"),
    ("remove bank AAAA", "/list delete bank"),
    ("delete nope", "Tidak ada daftar bernama 'nope'"),
    ("nope", "Tidak ada daftar bernama 'nope'"),
])
def test_refused(go, stocks, text, message):  # noqa: F811
    go("create bank AAAA BBBB")
    code, reply = go(text)
    assert code == 1 and reply.startswith("❌") and message in reply
    assert saved.read_all(stocks) == {"bank": ["AAAA", "BBBB"]}


# Test 3: unclear requests show the format and change nothing ("delete bank AAAA" must not delete)
@pytest.mark.parametrize("text", ["create", "create bank2", "add bank", "delete", "delete bank AAAA",
                                  "rename bank banks", "show bank AAAA"])
def test_unclear(go, stocks, text):  # noqa: F811
    go("create bank AAAA BBBB")
    code, reply = go(text)
    assert code == 2 and reply.startswith("Format:")
    assert saved.read_all(stocks) == {"bank": ["AAAA", "BBBB"]}


# Test 4: /portfolio reads the same lists, and both agree on the maximum
def test_for_portfolio(go):
    go("create bank BBBB AAAA")
    assert lists.codes_in("BANK") == ["BBBB", "AAAA"]
    with pytest.raises(lists.Refused):
        lists.codes_in("nope")
    assert lists.PORTFOLIO_MAX == portfolio.MAX_CODES
    assert "hanya bisa sampai 10" in lists._how_to_use("x", ["A"] * 11)


# Test 5: database problems, in Indonesian
def test_database_problems(go, stocks, monkeypatch, capsys):  # noqa: F811
    stocks.execute("DROP TABLE stock_list_items, stock_lists")
    stocks.commit()
    code, reply = go()
    assert code == 1 and "quant-data init" in reply

    def down(url=None):
        raise psycopg.OperationalError("connection refused")
    monkeypatch.setattr(db, "connect", down)
    code, reply = go()
    assert code == 1 and "Database harga belum aktif" in reply
    assert portfolio.main(["bank"]) == 1
    assert "Database harga belum aktif" in capsys.readouterr().out
