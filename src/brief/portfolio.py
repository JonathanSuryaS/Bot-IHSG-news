"""/portfolio [KODE ... or a list name]: how risky a group of stocks is together, for Telegram, in Indonesian.

    uv run brief-portfolio                  # your watchlist, equal split
    uv run brief-portfolio BBCA BBRI ADRO   # any 2 to 10 stocks
    uv run brief-portfolio bank             # a list saved with /list (one word = a list name)

Kept simple on purpose: no money and no lots (those are in the terminal command
`quant-portfolio`). It answers: is this group really diversified, which stock
causes the most risk, and how do the 4 ways to split the money compare? The
splits are shown side by side with no winner named. Never "buy these weights".

The numbers come from quant.portfolio.analyze() (the same as `quant-portfolio`).
Formulas explained: docs/formulas.md, section "Portfolios".
"""

from __future__ import annotations

import sys
from datetime import date, datetime

from brief import lists
from brief.holidays import WIB
from brief.risiko import STALE_DAYS, _is_database_problem, tgl
from quant.portfolio import NotEnoughStocks, PortfolioReport, ShortHistory
from quant.risk import num, pct

USAGE = ("Format: /portfolio  (watchlist kamu)  atau  /portfolio KODE KODE ... "
         "(2 sampai 10 saham, contoh: /portfolio BBCA BBRI ADRO)  atau  /portfolio NAMA "
         "(daftar dari /list, contoh: /portfolio bank)")
MAX_CODES = 10
YEARS = 5

# the split's name in quant.portfolio -> (Indonesian name, the rule in a few words)
SPLIT_NAMES = {
    "equal": ("Bobot sama", "dana sama rata"),
    "inverse volatility": ("Volatilitas terbalik", "saham lebih tenang dapat lebih banyak"),
    "risk parity": ("Risiko seimbang", "tiap saham menyumbang risiko sama besar"),
    "minimum-variance": ("Varians minimum", "gabungan paling tenang"),
}


def verdict(saved: float) -> str:
    """How much mixing cut the swing, in words."""
    if saved >= 0.30:
        return "✅ Terdiversifikasi baik: saham-saham ini sering bergerak beda arah"
    if saved >= 0.15:
        return "🙂 Cukup terdiversifikasi"
    return "⚠️ Kurang terdiversifikasi: saham-saham ini sering naik-turun bersama"


def split_lines(r: PortfolioReport) -> list[str]:
    """The 4 ways to split, side by side. One line of weights per method, not a
    table: Telegram's font would break the columns, and 10 stocks don't fit."""
    rows = [s for s in r.splits if s.name in SPLIT_NAMES]
    if not rows:
        return []
    L = ["", f"⚖️ {len(rows)} cara membagi dana (perbandingan, bukan saran)"]
    for s in rows:
        name, rule = SPLIT_NAMES[s.name]
        L += [f"{name}: {rule}",
              "   " + " · ".join(f"{c} {pct(w, 0)}" for c, w in zip(r.codes, s.weights)),
              f"   gejolak {pct(s.vol)}"]
    L.append("Dihitung dari data lama: yang paling tenang dulu belum tentu paling tenang nanti")
    return L


def render(r: PortfolioReport, today: date | None = None, from_watchlist: bool = False,
           list_name: str | None = None) -> str:
    today = today or datetime.now(WIB).date()
    title = ("Watchlist kamu sebagai satu portofolio" if from_watchlist else
             f"Portofolio dari daftar '{list_name}'" if list_name else "Portofolio")
    L = [f"📦 {title}",
         f"{' · '.join(r.codes)}",
         f"Bobot sama · {r.years} tahun terakhir ({tgl(r.start)} → {tgl(r.end)})"]
    if r.skipped:
        L.append(f"({', '.join(r.skipped)} dilewati: belum ada di database harga)")
    first = min(r.first_day.values())
    late = [c for c, d in r.first_day.items() if (d - first).days > 30]
    if late:
        L.append(f"⚠️ Riwayat {', '.join(late)} lebih pendek; semua dihitung sejak {tgl(r.start)}")

    # swing together vs apart
    L += ["", "🎢 Naik-turun gabungan",
          f"Bersama: {pct(r.port_vol)} per tahun",
          f"Kalau bergerak kompak: {pct(r.avg_vol)} (rata-rata masing-masing)",
          f"→ Diversifikasi memangkas {pct(r.saved, 0)} gejolak",
          verdict(r.saved)]

    # who carries the risk, biggest first
    L += ["", "🎯 Penyumbang risiko kalau bobot sama (porsi risiko vs porsi dana)"]
    order = sorted(range(len(r.codes)), key=lambda i: -r.risk_share[i])
    for i in order:
        share, w = r.risk_share[i], r.weights[i]
        mark = " ▲" if share > w * 1.1 else " ▼" if share < w * 0.9 else ""
        L.append(f"{r.codes[i]}: {pct(share, 0)} risiko ({pct(w, 0)} dana){mark}")
    top = order[0]
    if r.risk_share[top] > r.weights[top] * 1.1:
        L.append(f"{r.codes[top]} menyumbang risiko paling besar, lebih dari porsi dananya")

    # most and least linked pair
    pairs = [(r.corr.loc[a, b], a, b) for i, a in enumerate(r.codes) for b in r.codes[i + 1:]]
    hi, lo = max(pairs), min(pairs)
    L += ["", "🔗 Seberapa searah (korelasi, 1 = selalu searah)",
          f"Paling searah: {hi[1]}–{hi[2]} {num(hi[0], 2)} → paling sedikit saling melindungi"]
    if len(pairs) > 1:
        L.append(f"Paling beda: {lo[1]}–{lo[2]} {num(lo[0], 2)} → paling banyak saling melindungi")

    L += split_lines(r)

    L.append("")
    age = (today - r.end.date()).days
    if age > STALE_DAYS:
        L.append(f"⚠️ Harga terakhir {tgl(r.end)} ({age} hari lalu): database belum diperbarui")
    L.append("ℹ️ Mengukur risiko dari data historis, bukan saran beli atau jaminan ke depan.")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    args = " ".join(sys.argv[1:] if argv is None else argv).replace(",", " ").split()
    list_name = args[0].lower() if len(args) == 1 else None      # one word = a saved list
    codes = [] if list_name else list(dict.fromkeys(a.upper().removesuffix(".JK") for a in args))
    if any(not c.isalpha() for c in codes) or len(codes) == 1 or len(codes) > MAX_CODES:
        print(USAGE)
        return 2

    from quant.portfolio import analyze, watchlist_codes

    from_watchlist = not args
    try:
        if list_name:
            codes = lists.codes_in(list_name)
            if len(codes) > MAX_CODES:
                print(f"Daftar '{list_name}' berisi {len(codes)} saham; /portfolio hanya bisa sampai {MAX_CODES}.")
                return 1
        codes = codes or watchlist_codes()
        report = analyze(codes, years=YEARS)
    except lists.Refused as e:
        print(f"❌ {e}\nSatu kata = nama daftar. Untuk kode saham, ketik minimal 2: /portfolio BBCA BBRI")
        return 1
    except NotEnoughStocks as e:
        missing = f" Tidak ada di database: {', '.join(e.missing)}." if e.missing else ""
        where = "Watchlist kamu" if from_watchlist else "Daftar ini"
        print(f"{where} perlu minimal 2 saham yang ada di database harga (IHSG + saham IDX80).{missing}")
        return 1
    except ShortHistory as e:
        print(f"Riwayat bersama terlalu pendek ({e.days} hari bursa; perlu minimal 241). "
              "Ada saham yang baru tercatat? Coba tanpa saham itu.")
        return 1
    except Exception as e:     # database not running, .env missing, ...
        if why := lists.database_problem(e):
            print(why)
        elif _is_database_problem(e):
            print("Database harga belum aktif (PostgreSQL mati atau belum diatur). Coba lagi nanti.")
        else:
            print(f"Gagal menghitung portofolio ({type(e).__name__}). Coba lagi nanti.")
        print(f"portfolio error: {e}", file=sys.stderr)
        return 1
    print(render(report, from_watchlist=from_watchlist, list_name=list_name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
