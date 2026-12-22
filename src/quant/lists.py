"""`quant-list`: your own saved lists of stocks (CRUD: create, read, update, delete).

    uv run quant-list create bank BBCA BBRI ASII   # save a list called "bank"
    uv run quant-list show                         # all lists
    uv run quant-list show bank                    # one list
    uv run quant-list add bank TLKM                # put stocks in...
    uv run quant-list remove bank ASII             # ...or take them out
    uv run quant-list delete bank                  # delete the list (never the stocks' prices)

Use a list by name: `uv run quant-rebalance bank`, `uv run quant-portfolio bank`.

The one-word rule: ONE word is always a list name, two or more words are stock
codes. That's safe because a portfolio needs at least 2 stocks, and it keeps
"bank" (your list) apart from BANK (Bank Aladin's stock code).

Separate from the watchlist, which drives the daily brief and the alerts.
Stored in the database: sql/migrations/003_stock_lists.sql.
"""

from __future__ import annotations

import re
import sys

MIN_STOCKS = 2        # fewer can't be split, so every saved list is always usable
NAME = re.compile(r"[a-z][a-z0-9_-]{0,29}")


class ListError(ValueError):
    """The request was refused; the message says why."""


# ---------- cleaning what was typed ----------

def clean_name(text: str) -> str:
    name = text.strip().lower()
    if not NAME.fullmatch(name):
        raise ListError(f"'{text}' can't be a list name: start with a letter, then letters, "
                        "digits, - or _ (30 at most)")
    return name


def clean_codes(words) -> list[str]:
    """'bbca.jk' -> 'BBCA', commas allowed, duplicates dropped, order kept."""
    codes = " ".join(words).replace(",", " ").upper().split()
    return list(dict.fromkeys(c.removesuffix(".JK") for c in codes))


def check_stocks(conn, codes: list[str]) -> None:
    """Refuse anything that isn't a stock with prices in the database."""
    known = {r[0] for r in conn.execute(
        "SELECT code FROM securities s WHERE kind = 'stock' AND code = ANY(%s)"
        " AND EXISTS (SELECT 1 FROM prices p WHERE p.code = s.code)", (codes,))}
    unknown = [c for c in codes if c not in known]
    if unknown:
        raise ListError(f"not a stock in the price database: {', '.join(unknown)}")


# ---------- create, read, update, delete ----------

def create(conn, name: str, words) -> list[str]:
    name, codes = clean_name(name), clean_codes(words)
    if len(codes) < MIN_STOCKS:
        raise ListError(f"a list needs at least {MIN_STOCKS} stocks")
    check_stocks(conn, codes)
    with conn.transaction():      # the list and its stocks are saved together, or not at all
        new = conn.execute("INSERT INTO stock_lists (name) VALUES (%s) ON CONFLICT DO NOTHING"
                           " RETURNING name", (name,)).fetchone()
        if new is None:
            raise ListError(f"'{name}' already exists: use add or remove to change it")
        _insert(conn, name, codes)
    return codes


def read(conn, name: str) -> list[str]:
    """The stocks in one list, in the order they were added."""
    name = clean_name(name)
    codes = [r[0] for r in conn.execute(
        "SELECT code FROM stock_list_items WHERE list_name = %s ORDER BY position", (name,))]
    if not codes:
        raise ListError(f"no list called '{name}' (see them all: uv run quant-list show)")
    return codes


def read_all(conn) -> dict[str, list[str]]:
    lists: dict[str, list[str]] = {}
    for name, code in conn.execute(
            "SELECT list_name, code FROM stock_list_items ORDER BY list_name, position"):
        lists.setdefault(name, []).append(code)
    return lists


def add(conn, name: str, words) -> list[str]:
    """Add stocks -> the list afterwards."""
    name, codes, current = clean_name(name), _some(words), read(conn, name)
    already = [c for c in codes if c in current]
    if already:
        raise ListError(f"already in '{name}': {', '.join(already)}")
    check_stocks(conn, codes)
    with conn.transaction():
        _insert(conn, name, codes)
    return read(conn, name)


def remove(conn, name: str, words) -> list[str]:
    """Take stocks out -> the list afterwards."""
    name, codes, current = clean_name(name), _some(words), read(conn, name)
    missing = [c for c in codes if c not in current]
    if missing:
        raise ListError(f"not in '{name}': {', '.join(missing)}")
    if len(current) - len(codes) < MIN_STOCKS:
        raise ListError(f"a list needs at least {MIN_STOCKS} stocks. To drop it completely: "
                        f"uv run quant-list delete {name}")
    with conn.transaction():
        conn.execute("DELETE FROM stock_list_items WHERE list_name = %s AND code = ANY(%s)",
                     (name, codes))
    return read(conn, name)


def delete(conn, name: str) -> list[str]:
    """Delete a list -> the stocks it had."""
    name, codes = clean_name(name), read(conn, name)
    with conn.transaction():      # its rows in stock_list_items go with it (ON DELETE CASCADE)
        conn.execute("DELETE FROM stock_lists WHERE name = %s", (name,))
    return codes


def _some(words) -> list[str]:
    codes = clean_codes(words)
    if not codes:
        raise ListError("give at least one stock code")
    return codes


def _insert(conn, name: str, codes: list[str]) -> None:
    for code in codes:
        conn.execute("INSERT INTO stock_list_items (list_name, code) VALUES (%s, %s)", (name, code))


# ---------- for the other commands ----------

def resolve(words: list[str]) -> list[str]:
    """What was typed -> stock codes. One word is a list name, more are codes."""
    if len(words) != 1:
        return clean_codes(words)
    codes = clean_codes(words)
    if len(codes) != 1:           # "BBCA,BBRI" typed without a space
        return codes
    from quant import db

    with db.connect() as conn:
        return read(conn, words[0])


def explain(e: Exception) -> str | None:
    """A plain message for the problems a user can fix, None for real bugs."""
    import psycopg

    from quant.db import ConfigError

    if isinstance(e, ListError):
        return str(e)
    if isinstance(e, psycopg.errors.UndefinedTable):
        return "the tables for lists don't exist yet: run `uv run quant-data init` once"
    if isinstance(e, ConfigError):
        return f"config error: {e}"
    if isinstance(e, psycopg.OperationalError):
        return "can't reach the database: is PostgreSQL running?"
    return None


# ---------- command ----------

USAGE = """usage: uv run quant-list create NAME CODE CODE ...
                         show [NAME]
                         add NAME CODE ...
                         remove NAME CODE ...
                         delete NAME"""


def act(conn, args: list[str]) -> str | None:
    """Do what was asked -> the line to print, or None if it can't be understood."""
    match args:
        case [] | ["show"]:
            lists = read_all(conn)
            if not lists:
                return "no lists yet. Make one: uv run quant-list create bank BBCA BBRI ASII"
            width = max(map(len, lists))
            return "\n".join(f"{n:<{width}}  {len(c):>2} stocks  {' '.join(c)}" for n, c in lists.items())
        case ["show", name]:
            return _line(name, read(conn, name))
        case ["create", name, *codes] if codes:
            return "created  " + _line(name, create(conn, name, codes))
        case ["add", name, *codes] if codes:
            return "updated  " + _line(name, add(conn, name, codes))
        case ["remove", name, *codes] if codes:
            return "updated  " + _line(name, remove(conn, name, codes))
        case ["delete", name]:
            return "deleted  " + _line(name, delete(conn, name))
    return None


def _line(name: str, codes: list[str]) -> str:
    return f"{clean_name(name)}: {' '.join(codes)} ({len(codes)} stocks)"


def main(argv: list[str] | None = None) -> int:
    from quant import db

    args = sys.argv[1:] if argv is None else argv
    try:
        with db.connect() as conn:
            message = act(conn, args)
    except Exception as e:
        if (why := explain(e)) is None:
            raise
        print(why, file=sys.stderr)
        return 1
    if message is None:
        print(USAGE, file=sys.stderr)
        return 2
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
