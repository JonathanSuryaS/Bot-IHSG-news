"""`quant-data`: manage the quant database.

    uv run quant-data init           # create / upgrade the tables (safe to re-run)
    uv run quant-data tables         # list tables and row counts
    uv run quant-data load-universe  # save the IDX80 list from config/universe.yaml

Coming next (docs/plan.md, Phase 0): `update`, `check`.
"""

from __future__ import annotations

import sys

from quant import db

USAGE = __doc__


def cmd_init() -> int:
    with db.connect() as conn:
        applied = db.migrate(conn)
    if applied:
        print("applied: " + ", ".join(applied))
    else:
        print("database is up to date (no new migrations)")
    return 0


def cmd_tables() -> int:
    with db.connect() as conn:
        rows = conn.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' ORDER BY table_name""").fetchall()
        for (name,) in rows:
            # Table names come from the catalog above, not from user input.
            (count,) = conn.execute(f'SELECT count(*) FROM "{name}"').fetchone()
            print(f"{name:<22} {count:>10,} rows")
    return 0


def cmd_load_universe() -> int:
    from quant import universe

    cfg = universe.load_config()
    rows = universe.securities_from_config(cfg)

    print("Asking Yahoo for names and currencies (~1-2 minutes)...")
    not_found = []
    for i, row in enumerate(rows, start=1):
        if row["kind"] == "stock":
            try:
                row.update(universe.fetch_details(row))
            except Exception as e:  # one failing stock must not stop the other 88
                print(f"  {row['code']}: Yahoo error {type(e).__name__}", file=sys.stderr)
            if not row["name"]:
                not_found.append(row["code"])
        if i % 10 == 0 or i == len(rows):
            print(f"  {i}/{len(rows)}")

    with db.connect() as conn:
        saved = universe.save_securities(conn, rows)     # 1. the stocks first...
        idx = universe.save_constituents(conn, cfg)      # 2. ...then their membership
    stocks = [r for r in rows if r["kind"] == "stock"]
    print(f"securities saved: {saved} (IHSG + {len(stocks)} stocks: "
          f"{len(cfg['members'])} current + {len(stocks) - len(cfg['members'])} former members)")
    currencies: dict[str, int] = {}
    for r in stocks:
        key = r["currency"] or "unknown"
        currencies[key] = currencies.get(key, 0) + 1
    print("reporting currency: " + ", ".join(f"{k} {n}" for k, n in sorted(currencies.items())))
    if not_found:
        print("not found on Yahoo (saved without name): " + ", ".join(not_found))
    print(f"{idx['index']} {idx['start']} to {idx['end']}: {idx['members']} stocks"
          + (f" ({idx['removed']} no longer listed, removed)" if idx["removed"] else ""))
    return 0


COMMANDS = {"init": cmd_init, "tables": cmd_tables, "load-universe": cmd_load_universe}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0] not in COMMANDS:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        return COMMANDS[args[0]]()
    except db.ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
