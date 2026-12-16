"""/risiko KODE [TAHUN]: the risk summary of one stock for Telegram, in Indonesian.

    uv run brief-risiko BBCA        # last 5 years
    uv run brief-risiko BBCA 10     # last 10 years

The numbers come from quant.risk.analyze() (the same as `quant-risk`, which prints
them in English for the terminal). Prices come from our PostgreSQL database, which
only changes when `quant-data update` + `quant-data check` run, so the message says
how fresh the prices are. Formulas explained: docs/formulas.md.
"""

from __future__ import annotations

import sys
from datetime import date, datetime

from brief.fetcher import fmt_date_id
from brief.holidays import WIB
from quant.risk import BENCHMARK, INVEST, ROLLING_DAYS, RiskReport, UnknownCode, num, pct, rupiah

USAGE = "Format: /risiko KODE  atau  /risiko KODE TAHUN (contoh: /risiko BBCA, /risiko BBCA 10)"
MAX_YEARS = 10      # the database holds 10 years of prices
STALE_DAYS = 5      # warn when the last price is older than this (calendar days)


def tgl(ts) -> str:
    return fmt_date_id(ts.date() if hasattr(ts, "date") else ts)


def sharpe_kata(s: float) -> str:
    if s < 0:
        return "✗ Investasi bebas risiko (BI rate) lebih baik"
    if s < 0.5:
        return "Lemah: tambahan hasilnya kecil untuk risikonya"
    if s < 1:
        return "Lumayan: risikonya terbayar"
    return "Sangat baik: risikonya terbayar dengan baik"


def render(r: RiskReport, today: date | None = None) -> str:
    today = today or datetime.now(WIB).date()
    L = [f"⚠️ Risiko {r.code} — {r.years} tahun terakhir",
         f"{tgl(r.start)} → {tgl(r.end)} · {num(r.days, 0)} hari bursa"]
    if r.dropped:
        L.append(f"({r.dropped} hari dilewati: harganya hilang atau ditandai)")

    # swings
    L += ["", "📊 Naik-turunnya",
          f"Hari biasa: ±{pct(r.day_vol, 2)} (±{rupiah(r.day_vol * INVEST)} per {rupiah(INVEST)})"]
    ratio = r.year_vol / r.bench_vol
    if r.is_benchmark:
        L.append(f"Per tahun: {pct(r.year_vol)}")
    elif ratio >= 1.1:
        L.append(f"Per tahun: {pct(r.year_vol)}, {num(ratio)}× lebih bergejolak dari {BENCHMARK} ({pct(r.bench_vol)})")
    elif ratio <= 0.9:
        L.append(f"Per tahun: {pct(r.year_vol)}, lebih tenang dari {BENCHMARK} ({pct(r.bench_vol)})")
    else:
        L.append(f"Per tahun: {pct(r.year_vol)}, mirip {BENCHMARK} ({pct(r.bench_vol)})")
    if r.rolling_now is not None:
        now_ratio = r.rolling_now / r.year_vol
        if now_ratio >= 1.5:
            note = f"⚠️ sedang badai ({num(now_ratio)}× normal)"
        elif now_ratio <= 0.67:
            note = f"sedang tenang ({num(now_ratio)}× normal)"
        else:
            note = f"normal ({num(now_ratio)}× biasanya)"
        if r.rolling_now >= 0.95 * r.rolling_max:
            note += f", dekat tertinggi {r.years} tahun"
        elif r.rolling_now <= 1.05 * r.rolling_min:
            note += f", dekat terendah {r.years} tahun"
        L.append(f"{ROLLING_DAYS} hari terakhir: {pct(r.rolling_now)} per tahun, {note}")

    # worst fall
    dd = r.dd
    status = f"pulih {tgl(dd.recovered)}" if dd.recovered is not None else "belum pulih"
    L += ["", "📉 Penurunan terdalam",
          f"{pct(dd.depth)}: puncak {tgl(dd.peak)} → dasar {tgl(dd.bottom)}, {status}",
          f"{rupiah(INVEST)} di puncak → {rupiah(INVEST * (1 + dd.depth))} di dasar"]
    if dd.current < 0:
        needed = 1 / (1 + dd.current) - 1
        L.append(f"Sekarang {pct(dd.current)} dari puncak (perlu {pct(needed, 0, sign=True)} untuk kembali)")
    else:
        L.append("Sekarang di harga tertinggi periode ini")

    # link to the market
    if not r.is_benchmark:
        L += ["", f"🔗 Hubungan dengan {BENCHMARK}",
              f"Beta {num(r.beta, 2)}: {BENCHMARK} −10% → {r.code} sekitar {pct(-0.1 * r.beta)}",
              f"Korelasi {num(r.corr, 2)}: ~{round(r.corr * r.corr * 100)}% gerakannya ikut pasar"]

    # bad days
    L += ["", f"🌧 Hari buruk (per {rupiah(INVEST)})"]
    for level, label in ((0.95, "1 dari 20 hari"), (0.99, "1 dari 100 hari")):
        L.append(f"{label}: rugi ≥ {rupiah(r.var[level] * INVEST)} "
                 f"(rata-rata {rupiah(r.es[level] * INVEST)})")
    if r.fat_tail_ratio >= 1.2:
        L.append(f"⚠️ Ekor tebal: hari terburuknya rata-rata {num(r.fat_tail_ratio)}× "
                 "lebih parah dari perkiraan kurva lonceng")

    # worth it?
    if r.sharpe is not None:
        since = "" if r.rf_since is None else f", sejak {tgl(r.rf_since)}"
        L += ["", f"⚖️ Sepadan dengan risikonya? (vs BI rate, rata-rata {pct(r.rf_avg)}/tahun{since})",
              f"Sharpe {num(r.sharpe, 2)} · Sortino {num(r.sortino, 2)}",
              sharpe_kata(r.sharpe)]
        if r.sharpe > 0 and r.sortino > 1.3 * r.sharpe:
            L.append("Sortino jauh lebih tinggi: banyak gerakan besarnya justru ke atas")

    L.append("")
    age = (today - r.end.date()).days
    if age > STALE_DAYS:
        L.append(f"⚠️ Harga terakhir {tgl(r.end)} ({age} hari lalu): database belum diperbarui "
                 "(quant-data update, lalu quant-data check)")
    L.append(f"ℹ️ Data historis, bukan jaminan ke depan. Harga sampai {tgl(r.end)}.")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    args = " ".join(sys.argv[1:] if argv is None else argv).split()   # "BBCA 10" as one argument too
    if not 1 <= len(args) <= 2:
        print(USAGE)
        return 2
    code = args[0].upper().removesuffix(".JK")
    if len(args) == 2 and not (args[1].isdigit() and 1 <= int(args[1]) <= MAX_YEARS):
        print(f"Tahun harus 1 sampai {MAX_YEARS}. {USAGE}")
        return 2
    years = int(args[1]) if len(args) == 2 else 5

    from quant.risk import analyze

    try:
        report = analyze(code, years)
    except UnknownCode:
        print(f"Kode {code} belum ada di database harga. "
              f"/risiko saat ini hanya untuk {BENCHMARK} dan saham IDX80.")
        return 1
    except Exception as e:     # database not running, .env missing, ...
        if _is_database_problem(e):
            print("Database harga belum aktif (PostgreSQL mati atau belum diatur). Coba lagi nanti.")
        else:
            print(f"Gagal menghitung risiko ({type(e).__name__}). Coba lagi nanti.")
        print(f"risiko error: {e}", file=sys.stderr)
        return 1
    print(render(report))
    return 0


def _is_database_problem(e: Exception) -> bool:
    from sqlalchemy.exc import OperationalError

    from quant.db import ConfigError

    return isinstance(e, (OperationalError, ConfigError))


if __name__ == "__main__":
    sys.exit(main())
