import pytest

from brief.report import ReportError, strip_fences, write_verified

DATA = '{"focus": {"display": {"change_pct": "+1,30%", "end_close": "5.825"}}}'


def scripted(*replies):
    """A fake chat function that returns the given replies in order."""
    calls = []

    def fn(messages, model, cfg, key):
        calls.append([m["content"] for m in messages])
        return replies[len(calls) - 1]

    fn.calls = calls
    return fn


def test_passes_first_time():
    fn = scripted("BBCA naik +1,30% ke 5.825")
    assert write_verified("sys", "user", DATA, "m", {}, "k", chat_fn=fn) == "BBCA naik +1,30% ke 5.825"
    assert len(fn.calls) == 1


def test_retries_with_checker_feedback():
    fn = scripted("BBCA naik +1,35% ke 5.825", "BBCA naik +1,30% ke 5.825")
    out = write_verified("sys", "user", DATA, "m", {}, "k", chat_fn=fn)
    assert out == "BBCA naik +1,30% ke 5.825"
    assert "+1,35" in fn.calls[1][-1]            # the retry names the wrong number


def test_gives_up_after_retries():
    fn = scripted("+9,99%", "+9,99%", "+9,99%")
    with pytest.raises(ReportError):
        write_verified("sys", "user", DATA, "m", {}, "k", chat_fn=fn)
    assert len(fn.calls) == 3


def test_strip_fences():
    assert strip_fences("```\nhalo\n```") == "halo"
    assert strip_fences("```text\nhalo\n```") == "halo"
    assert strip_fences("halo") == "halo"


# ---------- model retries ----------

import io
import json
import urllib.error
from datetime import date

import brief.report as report


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def ok_response(text="halo"):
    return FakeResponse(json.dumps({"choices": [{"message": {"content": text}}]}).encode())


def fake_urlopen(*outcomes):
    calls = []

    def fn(req, timeout):
        calls.append(timeout)
        out = outcomes[len(calls) - 1]
        if isinstance(out, Exception):
            raise out
        return out

    fn.calls = calls
    return fn


CFG = {"base_url": "https://example.invalid/v1", "attempts": 3, "timeout_seconds": 5}


def test_chat_retries_after_timeout(monkeypatch):
    # 30 Nov 2026: one stalled model reply killed the morning brief.
    opener = fake_urlopen(TimeoutError("timed out"), ok_response("berhasil"))
    monkeypatch.setattr(report.urllib.request, "urlopen", opener)
    monkeypatch.setattr(report, "sleep", lambda s: None)
    assert report.chat([], "m", CFG, "k") == "berhasil"
    assert len(opener.calls) == 2


def test_chat_gives_up_after_all_attempts(monkeypatch):
    opener = fake_urlopen(*[ConnectionResetError("dropped")] * 3)
    monkeypatch.setattr(report.urllib.request, "urlopen", opener)
    monkeypatch.setattr(report, "sleep", lambda s: None)
    with pytest.raises(ReportError, match="3x"):
        report.chat([], "m", CFG, "k")


def test_chat_does_not_retry_a_bad_request(monkeypatch):
    bad = urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO(b"bad key"))
    opener = fake_urlopen(bad, ok_response())
    monkeypatch.setattr(report.urllib.request, "urlopen", opener)
    with pytest.raises(ReportError, match="HTTP 401"):
        report.chat([], "m", CFG, "k")
    assert len(opener.calls) == 1


# ---------- morning brief rules ----------

@pytest.fixture
def trading_day(monkeypatch, tmp_path):
    import brief.holidays as hol

    monkeypatch.setenv("BRIEF_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(hol, "today_wib", lambda: date(2026, 12, 15))  # a Tuesday
    monkeypatch.setattr(hol, "load_holidays", lambda year: {})
    return hol


def test_morning_holiday(trading_day, monkeypatch):
    monkeypatch.setattr(trading_day, "load_holidays", lambda y: {date(2026, 12, 15): "Libur"})
    assert report.morning_report(fetch=lambda: pytest.fail("no fetch on holidays")) == report.MARKET_CLOSED


def test_morning_stale_data_sends_no_fresh_data(trading_day):
    stale = {"status": "stale", "status_reason": "latest IHSG close is 2026-12-11"}
    assert report.morning_report(fetch=lambda: stale) == report.NO_DATA


def test_morning_fetch_crash_sends_no_fresh_data(trading_day):
    def boom():
        raise RuntimeError("yahoo down")
    assert report.morning_report(fetch=boom) == report.NO_DATA


def test_morning_unverifiable_draft_sends_no_fresh_data(trading_day, monkeypatch):
    data = {"status": "ok", "market_date": "2026-12-14",
            "index": {"display": {"close": "7.123,45"}}}
    monkeypatch.setattr(report, "api_key", lambda: "k")
    monkeypatch.setattr(report, "chat", lambda *a: "IHSG ditutup 9.999,99")
    assert report.morning_report(fetch=lambda: data) == report.NO_DATA


def test_morning_verified_draft_goes_out(trading_day, monkeypatch):
    data = {"status": "ok", "market_date": "2026-12-14",
            "index": {"display": {"close": "7.123,45"}}}
    monkeypatch.setattr(report, "api_key", lambda: "k")
    monkeypatch.setattr(report, "chat", lambda *a: "IHSG ditutup 7.123,45")
    assert report.morning_report(fetch=lambda: data) == "IHSG ditutup 7.123,45"
