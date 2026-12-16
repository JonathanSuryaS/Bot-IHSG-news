"""Checks for quant.prices (Yahoo table -> database rows) and the `update`
command's arguments. No database and no internet: a small fake Yahoo table."""

from datetime import date

import pandas as pd

from quant import cli
from quant.prices import to_rows

NAN = float("nan")


def yahoo_table(days: list[dict]) -> pd.DataFrame:
    """A fake Yahoo history table: same columns and Jakarta-time dates as the real one."""
    index = pd.DatetimeIndex([d.pop("date") for d in days]).tz_localize("Asia/Jakarta")
    return pd.DataFrame(days, index=index)


def day(when, open=2910.0, high=2960.0, low=2890.0, close=2890.0, adj=2890.0, volume=168570400):
    return {"date": when, "Open": open, "High": high, "Low": low, "Close": close,
            "Adj Close": adj, "Volume": volume}


# Test 1: a normal day becomes one correct row
def test_rows_are_converted():
    rows, skipped = to_rows("BBRI", yahoo_table([day("2026-12-14")]))
    assert skipped == 0
    assert rows == [("BBRI", date(2026, 12, 14), 2910.0, 2960.0, 2890.0, 2890.0, 2890.0, 168570400)]
    assert isinstance(rows[0][-1], int)   # volume is a whole number, not 168570400.0


# Test 2: Yahoo's empty values (NaN) are saved as empty (None = NULL), the day is kept
def test_missing_values_become_null():
    rows, skipped = to_rows("IHSG", yahoo_table([day("2026-12-14", open=NAN, adj=NAN, volume=NAN)]))
    assert skipped == 0
    code, when, open_, high, low, close, adj, volume = rows[0]
    assert (open_, adj, volume) == (None, None, None)
    assert close == 2890.0


# Test 3: days the database would refuse are skipped and counted, the good day is kept
def test_impossible_days_are_skipped_and_counted():
    rows, skipped = to_rows("BBRI", yahoo_table([
        day("2026-12-10", close=NAN),               # no closing price
        day("2026-12-11", low=0.0),                 # a price of 0
        day("2026-12-12", high=2800.0, low=2900.0), # high below low
        day("2026-12-14"),                          # a normal day
    ]))
    assert skipped == 3
    assert [r[1] for r in rows] == [date(2026, 12, 14)]


# Test 4: only `update` accepts stock codes after it
def test_only_update_accepts_codes(monkeypatch):
    received = []
    monkeypatch.setitem(cli.COMMANDS, "update", lambda *codes: received.append(codes) or 0)

    assert cli.main(["update", "BBRI", "ADRO"]) == 0
    assert received == [("BBRI", "ADRO")]          # the codes reached the command
    assert cli.main(["tables", "BBRI"]) == 2       # refused: tables takes no codes
    assert cli.main(["nonsense"]) == 2             # refused: unknown command
