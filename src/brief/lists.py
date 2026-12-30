"""/list: your saved lists of stocks, for Telegram, in Indonesian.

    uv run brief-list                              # all lists
    uv run brief-list show bank                    # one list (or just: brief-list bank)
    uv run brief-list create bank BBCA BBRI BMRI
    uv run brief-list add bank BBNI
    uv run brief-list remove bank BMRI
    uv run brief-list delete bank

The same lists as the terminal command `quant-list`: the saving is done by
quant.lists, this file only checks the request first, so that a refusal can be
explained in Indonesian. `/portfolio bank` reads a list through codes_in().
Separate from the watchlist (/watch), which drives the daily brief and alerts.
"""

from __future__ import annotations

import sys

from quant import lists as saved
from quant.lists import MIN_STOCKS, ListError

ACTIONS = ("show", "create", "add", "remove", "delete")
PORTFOLIO_MAX = 10     # /portfolio takes at most this many stocks (brief.portfolio.MAX_CODES)

USAGE = """Format:
/list — semua daftar
/list show bank — isi satu daftar
/list create bank BBCA BBRI BMRI — buat daftar (minimal 2 saham)
/list add bank BBNI — tambah saham
/list remove bank BMRI — keluarkan saham
/list delete bank — hapus daftarnya"""


class Refused(ValueError):
    """The request can't be done; the message says why, in Indonesian."""


# ---------- checks, before anything is saved ----------

def _name(text: str) -> str:
    try:
        return saved.clean_name(text)
    except ListError:
        raise Refused(f"'{text}' tidak bisa jadi nama daftar: mulai dengan huruf, lalu huruf, "
                      "angka, - atau _ (maksimal 30)") from None


def _existing(conn, name: str) -> list[str]:
    """The stocks in a list that must exist."""
    everything = saved.read_all(conn)
    if name not in everything:
        yours = f"Daftar kamu: {', '.join(everything)}" if everything else "Kamu belum punya daftar"
        raise Refused(f"Tidak ada daftar bernama '{name}'. {yours}")
    return everything[name]


def _check_stocks(conn, codes: list[str]) -> None:
    unknown = []
    for code in codes:
        try:
            saved.check_stocks(conn, [code])
        except ListError:
            unknown.append(code)
    if unknown:
        raise Refused(f"Tidak ada di database harga: {', '.join(unknown)} (hanya saham IDX80). "
                      "Tidak ada yang disimpan")


# ---------- the replies ----------

def _stocks(codes: list[str]) -> str:
    return f"{' · '.join(codes)} ({len(codes)} saham)"


def _how_to_use(name: str, codes: list[str]) -> str:
    if len(codes) > PORTFOLIO_MAX:
        return f"⚠️ /portfolio hanya bisa sampai {PORTFOLIO_MAX} saham"
    return f"Cek risikonya: /portfolio {name}"


def show_all(conn) -> str:
    everything = saved.read_all(conn)
    if not everything:
        return "Belum ada daftar. Buat satu, contoh:\n/list create bank BBCA BBRI BMRI"
    return "\n".join(["📁 Daftar saham kamu", *(f"{n}: {_stocks(c)}" for n, c in everything.items()),
                      "", "Cek risikonya, contoh: /portfolio " + next(iter(everything))])


def show(conn, name: str) -> str:
    codes = _existing(conn, name)
    return f"📁 {name}: {_stocks(codes)}\n{_how_to_use(name, codes)}"


def create(conn, name: str, codes: list[str]) -> str:
    if name in ACTIONS:
        raise Refused(f"'{name}' adalah perintah, pakai nama lain")
    if len(codes) < MIN_STOCKS:
        raise Refused(f"Daftar perlu minimal {MIN_STOCKS} saham")
    if name in saved.read_all(conn):
        raise Refused(f"Daftar '{name}' sudah ada. Ubah dengan /list add {name} atau /list remove {name}")
    _check_stocks(conn, codes)
    codes = saved.create(conn, name, codes)
    return f"✅ Dibuat. {name}: {_stocks(codes)}\n{_how_to_use(name, codes)}"


def add(conn, name: str, codes: list[str]) -> str:
    already = [c for c in codes if c in _existing(conn, name)]
    if already:
        raise Refused(f"Sudah ada di '{name}': {', '.join(already)}. Tidak ada yang diubah")
    _check_stocks(conn, codes)
    codes = saved.add(conn, name, codes)
    return f"✅ Ditambah. {name}: {_stocks(codes)}\n{_how_to_use(name, codes)}"


def remove(conn, name: str, codes: list[str]) -> str:
    current = _existing(conn, name)
    missing = [c for c in codes if c not in current]
    if missing:
        raise Refused(f"Tidak ada di '{name}': {', '.join(missing)}. Tidak ada yang diubah")
    if len(current) - len(codes) < MIN_STOCKS:
        raise Refused(f"Daftar perlu minimal {MIN_STOCKS} saham. Untuk menghapus daftarnya: "
                      f"/list delete {name}")
    codes = saved.remove(conn, name, codes)
    return f"✅ Dikeluarkan. {name}: {_stocks(codes)}\n{_how_to_use(name, codes)}"


def delete(conn, name: str) -> str:
    _existing(conn, name)
    codes = saved.delete(conn, name)
    return (f"🗑 Daftar '{name}' dihapus (harga sahamnya tetap ada).\n"
            f"Salah hapus? /list create {name} {' '.join(codes)}")


def act(conn, words: list[str]) -> str | None:
    """Do what was asked -> the reply, or None if it can't be understood."""
    if not words:
        return show_all(conn)
    action, rest = words[0].lower(), words[1:]
    if action not in ACTIONS:                      # "/list bank" = "/list show bank"
        return show(conn, _name(words[0])) if not rest else None
    if action == "show" and not rest:
        return show_all(conn)
    if not rest:
        return None
    name, codes = _name(rest[0]), saved.clean_codes(rest[1:])
    match action, bool(codes):
        case "show", False:
            return show(conn, name)
        case "delete", False:                      # "delete bank BMRI" is unclear: refuse, don't guess
            return delete(conn, name)
        case "create", True:
            return create(conn, name, codes)
        case "add", True:
            return add(conn, name, codes)
        case "remove", True:
            return remove(conn, name, codes)
    return None


# ---------- for /portfolio, and the command ----------

def codes_in(name: str) -> list[str]:
    """The stocks in one saved list."""
    from quant import db

    name = _name(name)
    with db.connect() as conn:
        return _existing(conn, name)


def database_problem(e: Exception) -> str | None:
    """A plain message when the database is the problem, None for anything else."""
    import psycopg

    from quant.db import ConfigError

    if isinstance(e, (psycopg.OperationalError, ConfigError)):
        return "Database harga belum aktif (PostgreSQL mati atau belum diatur). Coba lagi nanti."
    if isinstance(e, psycopg.errors.UndefinedTable):
        return "Tabel daftar belum dibuat. Jalankan sekali di terminal: uv run quant-data init"
    return None


def main(argv: list[str] | None = None) -> int:
    from quant import db

    words = " ".join(sys.argv[1:] if argv is None else argv).replace(",", " ").split()
    try:
        with db.connect() as conn:
            reply = act(conn, words)
    except Refused as e:
        print(f"❌ {e}")
        return 1
    except Exception as e:
        print(database_problem(e) or f"Gagal mengurus daftar ({type(e).__name__}). Coba lagi nanti.")
        print(f"list error: {e}", file=sys.stderr)
        return 1
    print(reply or USAGE)
    return 0 if reply else 2


if __name__ == "__main__":
    sys.exit(main())
