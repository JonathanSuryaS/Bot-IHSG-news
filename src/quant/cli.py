"""`quant-data`: manage the quant database.

    uv run quant-data init           # create / upgrade the tables (safe to re-run)
    uv run quant-data tables         # list tables and row counts
    uv run quant-data load-universe  # save the IDX80 list from config/universe.yaml
    uv run quant-data update         # download ~10 years of daily prices (all)
    uv run quant-data update BBRI    # ...or only these codes
    uv run quant-data check          # flag bad price days (run after every update)

Research reads prices_clean (prices minus the flagged days), never raw prices.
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


def cmd_update(*codes: str) -> int:
    from quant import prices

    wanted = [c.upper() for c in codes]
    with db.connect() as conn:
        targets = prices.targets(conn, wanted)
        unknown = sorted(set(wanted) - {code for code, _ in targets})
        if unknown:
            print("not in securities (run load-universe first?): " + ", ".join(unknown),
                  file=sys.stderr)
        if not targets:
            return 1

        print(f"Downloading {prices.YEARS} years of daily prices for "
              f"{len(targets)} securities...")
        saved = skipped = 0
        failed = []
        for i, (code, symbol) in enumerate(targets, start=1):
            try:
                r = prices.update_one(conn, code, symbol)
            except Exception as e:  # one failing stock must not stop the others
                failed.append(f"{code} ({type(e).__name__})")
                print(f"  {i}/{len(targets)} {code}: FAILED {type(e).__name__}")
                continue
            if not r["saved"]:
                failed.append(f"{code} (no data on Yahoo)")
            saved += r["saved"]
            skipped += r["skipped"]
            print(f"  {i}/{len(targets)} {code}: {r['saved']:,} days, {r['first']} to {r['last']}"
                  + (f" ({r['skipped']} skipped)" if r["skipped"] else ""))

    print(f"done: {saved:,} rows saved" + (f", {skipped} skipped (impossible values)" if skipped else ""))
    if failed:
        print("failed: " + ", ".join(failed))
    return 1 if failed else 0


def cmd_check() -> int:
    from quant import quality

    print("Checking prices for bad days...")
    with db.connect() as conn:
        counts = quality.run(conn)
        worst = quality.worst_stocks(conn)
        total, clean = quality.row_counts(conn)
    for flag, n in counts.items():
        top = ", ".join(f"{code} {days:,}" for code, days in worst.get(flag, []))
        print(f"  {flag:<15} {n:>6,} days" + (f"   most: {top}" if top else ""))
    print(f"prices {total:,} rows -> prices_clean {clean:,} rows ({total - clean:,} left out)")
    return 0


COMMANDS = {"init": cmd_init, "tables": cmd_tables, "load-universe": cmd_load_universe,
            "update": cmd_update, "check": cmd_check}
TAKES_CODES = {"update"}   # commands that accept extra arguments (stock codes)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] not in COMMANDS or (len(args) > 1 and args[0] not in TAKES_CODES):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        return COMMANDS[args[0]](*args[1:])
    except db.ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
