"""Tests for /portfolio (src/brief/portfolio.py): the Indonesian Telegram message.

They use a hand-made PortfolioReport with the real 5-year numbers of BBCA, BBRI
and ADRO (equal split), so no database is needed. The math is tested in
tests/test_portfolio.py.
"""

from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest

import quant.portfolio as qp
from brief import lists, portfolio
from quant.db import ConfigError

T = pd.Timestamp
CODES = ["BBCA", "BBRI", "ADRO"]
CORR = pd.DataFrame([[1, 0.60, 0.21], [0.60, 1, 0.23], [0.21, 0.23, 1]], index=CODES, columns=CODES)
REPORT = qp.PortfolioReport(
    codes=CODES, weights=np.full(3, 1 / 3), years=5,
    start=T("2021-12-21"), end=T("2026-12-16"), days=1197,
    first_day={c: T("2021-12-21") for c in CODES},
    vols=np.array([0.268, 0.296, 0.421]), corr=CORR,
    port_vol=0.244, avg_vol=0.328,
    contrib=0.244 * np.array([0.27, 0.31, 0.42]),        # risk shares 27%, 31%, 42%
    var99=np.array([0.046, 0.050, 0.061]), port_var99=0.037, port_es99=0.061,
    prices=np.array([5700.0, 2880.0, 2320.0]), price_date=T("2026-12-16"),
    lots=np.array([6, 11, 14]), cash=164_000, held_vol=0.240,
)
COV = CORR.to_numpy() * np.outer(REPORT.vols, REPORT.vols)
REPORT = replace(REPORT, splits=qp.ways_to_split(REPORT.weights, False, COV))
TODAY = date(2026, 12, 19)


# Test 1: every part is there, in Indonesian; the biggest risk comes first, with ▲
def test_message_in_indonesian():
    msg = portfolio.render(REPORT, TODAY)
    for text in ("📦 Portofolio", "BBCA · BBRI · ADRO",
                 "Bobot sama · 5 tahun terakhir (21 Des 2021 → 16 Des 2026)",
                 "Bersama: 24,4% per tahun",
                 "Kalau bergerak kompak: 32,8% (rata-rata masing-masing)",
                 "→ Diversifikasi memangkas 26% gejolak",
                 "🙂 Cukup terdiversifikasi",
                 "ADRO: 42% risiko (33% dana) ▲",
                 "BBCA: 27% risiko (33% dana) ▼",
                 "ADRO menyumbang risiko paling besar",
                 "Paling searah: BBCA–BBRI 0,60",
                 "Paling beda: BBCA–ADRO 0,21",
                 "bukan saran beli"):
        assert text in msg, text
    assert msg.index("ADRO: 42%") < msg.index("BBRI: 31%") < msg.index("BBCA: 27%")
    # no money, no lots in Telegram
    assert "Rp" not in msg and "lot" not in msg


# Test 1b: the 4 ways to split, side by side, labelled as a comparison and not advice
def test_four_ways_to_split():
    msg = portfolio.render(REPORT, TODAY)
    assert "⚖️ 4 cara membagi dana (perbandingan, bukan saran)" in msg
    names = ["Bobot sama: dana", "Volatilitas terbalik:", "Risiko seimbang:", "Varians minimum:"]
    assert [msg.index(n) for n in names] == sorted(msg.index(n) for n in names)
    assert "BBCA 33% · BBRI 33% · ADRO 33%\n   gejolak 24,4%" in msg
    assert "BBCA 39% · BBRI 36% · ADRO 25%\n   gejolak 23,8%" in msg
    assert "belum tentu paling tenang nanti" in msg
    assert "4 cara" not in portfolio.render(replace(REPORT, splits=[]), TODAY)


# Test 2: the diversification verdict
def test_verdict():
    assert portfolio.verdict(0.33).startswith("✅")
    assert portfolio.verdict(0.25).startswith("🙂")
    assert portfolio.verdict(0.10).startswith("⚠️")


# Test 3: watchlist title, skipped codes, short history, old prices
def test_notes():
    r = replace(REPORT, skipped=["EMAS"], start=T("2025-01-14"),
                first_day={"BBCA": T("2021-12-21"), "BBRI": T("2021-12-21"), "ADRO": T("2025-01-14")})
    msg = portfolio.render(r, date(2027, 1, 5), from_watchlist=True)
    assert "Watchlist kamu sebagai satu portofolio" in msg
    assert "(EMAS dilewati: belum ada di database harga)" in msg
    assert "⚠️ Riwayat ADRO lebih pendek; semua dihitung sejak 14 Jan 2025" in msg
    assert "⚠️ Harga terakhir 16 Des 2026 (20 hari lalu)" in msg


# Test 4: arguments: watchlist by default, "bbca.jk, adro" as one argument, bad input
def test_arguments(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(qp, "analyze", lambda codes, years: seen.append(codes) or REPORT)
    monkeypatch.setattr(qp, "watchlist_codes", lambda: ["BBCA", "BBRI", "TLKM"])

    assert portfolio.main([]) == 0 and seen[-1] == ["BBCA", "BBRI", "TLKM"]
    assert "Watchlist kamu" in capsys.readouterr().out
    assert portfolio.main(["bbca.jk, adro"]) == 0 and seen[-1] == ["BBCA", "ADRO"]
    capsys.readouterr()

    for bad in (["BBCA", "bbca.jk"], ["BBCA", "10"], [" ".join(f"S{i}" for i in range(11))]):
        assert portfolio.main(bad) == 2
        assert "Format: /portfolio" in capsys.readouterr().out


# Test 4b: one word is a saved list, never a stock code
def test_saved_list(monkeypatch, capsys):
    seen = []
    yours = {"bank": ["BBCA", "BBRI", "BMRI"], "big": [f"S{i}" for i in range(11)]}

    def codes_in(name):
        if name not in yours:
            raise lists.Refused(f"Tidak ada daftar bernama '{name}'")
        return yours[name]
    monkeypatch.setattr(lists, "codes_in", codes_in)
    monkeypatch.setattr(qp, "analyze", lambda codes, years: seen.append(codes) or REPORT)

    assert portfolio.main(["Bank"]) == 0 and seen == [["BBCA", "BBRI", "BMRI"]]
    out = capsys.readouterr().out
    assert "📦 Portofolio dari daftar 'bank'" in out and "Watchlist" not in out
    assert portfolio.main(["BBCA"]) == 1
    out = capsys.readouterr().out
    assert "Tidak ada daftar bernama 'bbca'" in out and "ketik minimal 2" in out
    assert portfolio.main(["big"]) == 1
    assert "berisi 11 saham" in capsys.readouterr().out
    assert len(seen) == 1                      # nothing was calculated for the refused ones


# Test 5: friendly errors, in Indonesian
@pytest.mark.parametrize("error, expected", [
    (qp.NotEnoughStocks("x", ["EMAS"]), "Tidak ada di database: EMAS."),
    (qp.ShortHistory(120), "Riwayat bersama terlalu pendek (120 hari bursa"),
    (ConfigError("no .env"), "Database harga belum aktif"),
    (RuntimeError("boom"), "Gagal menghitung portofolio (RuntimeError)"),
])
def test_errors(monkeypatch, capsys, error, expected):
    def fail(codes, years):
        raise error
    monkeypatch.setattr(qp, "analyze", fail)
    assert portfolio.main(["BBCA", "EMAS"]) == 1
    assert expected in capsys.readouterr().out
