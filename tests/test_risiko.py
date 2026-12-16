"""Tests for /risiko (src/brief/risiko.py): the Indonesian Telegram message.

They use a hand-made RiskReport with BBCA's real 5-year numbers, so no database
is needed. The math itself is tested in tests/test_risk.py.
"""

from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from brief import risiko
from quant.db import ConfigError
from quant.risk import Drawdown, RiskReport, UnknownCode

T = pd.Timestamp
BBCA = RiskReport(
    code="BBCA", years=5, start=T("2021-12-17"), end=T("2026-12-16"), days=1198, dropped=0,
    day_vol=0.0172, year_vol=0.268, bench_vol=0.179,
    rolling_now=0.502, rolling_min=0.117, rolling_max=0.503,
    dd=Drawdown(depth=-0.518, peak=T("2024-09-23"), bottom=T("2026-06-08"),
                recovered=None, current=-0.426),
    beta=0.97, corr=0.65,
    var={0.95: 0.0252, 0.99: 0.0460}, es={0.95: 0.0384, 0.99: 0.0689},
    var_bell={0.95: 0.0283, 0.99: 0.0401}, es_bell={0.95: 0.0355, 0.99: 0.0459},
    var_mc={0.95: 0.0288, 0.99: 0.0409}, es_mc={0.95: 0.0360, 0.99: 0.0469},
    rf_avg=0.053, rf_since=None, sharpe=-0.15, sortino=-0.20,
)
TODAY = date(2026, 12, 17)


# Test 1: every section is there, in Indonesian, with Rupiah on Rp10 juta
def test_message_has_all_sections_in_indonesian():
    msg = risiko.render(BBCA, TODAY)
    for text in ("⚠️ Risiko BBCA — 5 tahun terakhir",
                 "Hari biasa: ±1,72% (±Rp172.000 per Rp10 juta)",
                 "⚠️ sedang badai",
                 "−51,8%: puncak 23 Sep 2024 → dasar 08 Jun 2026, belum pulih",
                 "perlu +74% untuk kembali",
                 "Beta 0,97: IHSG −10% → BBCA sekitar −9,7%",
                 "~42% gerakannya ikut pasar",
                 "1 dari 20 hari: rugi ≥ Rp252.000 (rata-rata Rp384.000)",
                 "1 dari 100 hari: rugi ≥ Rp460.000 (rata-rata Rp689.000)",
                 "⚠️ Ekor tebal",
                 "Sharpe −0,15 · Sortino −0,20",
                 "✗ Investasi bebas risiko",
                 "Harga sampai 16 Des 2026"):
        assert text in msg, text
    assert "belum diperbarui" not in msg        # prices are 1 day old: fresh


# Test 2: IHSG compared with itself makes no sense, so that section is left out
def test_ihsg_has_no_market_link_section():
    msg = risiko.render(replace(BBCA, code="IHSG", beta=None, corr=None), TODAY)
    assert "Hubungan dengan IHSG" not in msg
    assert "Beta" not in msg


# Test 3: old prices get a warning, because /risiko reads our database
def test_stale_prices_are_flagged():
    msg = risiko.render(BBCA, date(2027, 1, 5))
    assert "⚠️ Harga terakhir 16 Des 2026 (20 hari lalu): database belum diperbarui" in msg


# Test 4: wrong input, unknown code and a database that's down give a plain message
def test_errors_are_friendly(monkeypatch, capsys):
    assert risiko.main([]) == 2
    assert "Format: /risiko KODE" in capsys.readouterr().out
    assert risiko.main(["BBCA", "20"]) == 2
    assert "Tahun harus 1 sampai 10" in capsys.readouterr().out

    def unknown(code, years):
        raise UnknownCode(code)
    monkeypatch.setattr("quant.risk.analyze", unknown)
    assert risiko.main(["xxxx"]) == 1
    assert "Kode XXXX belum ada di database harga" in capsys.readouterr().out

    def no_database(code, years):
        raise ConfigError("DATABASE_URL is not set")
    monkeypatch.setattr("quant.risk.analyze", no_database)
    assert risiko.main(["BBCA"]) == 1
    assert "Database harga belum aktif" in capsys.readouterr().out


# Test 5: "BBCA 10" arriving as ONE argument (as a bot may pass it) still works
def test_code_and_years_in_one_argument(monkeypatch):
    seen = {}

    def fake(code, years):
        seen.update(code=code, years=years)
        return BBCA
    monkeypatch.setattr("quant.risk.analyze", fake)
    assert risiko.main(["bbca.jk 10"]) == 0
    assert seen == {"code": "BBCA", "years": 10}
