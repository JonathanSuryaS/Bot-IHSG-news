import json
import sqlite3
from datetime import date, datetime

from brief.health import (
    check_alerts,
    check_report,
    format_message,
    job_ids,
    runs_on,
    warnings_for,
)
from brief.holidays import WIB

DAY = date(2026, 11, 30)


def run(status, hour=7, minute=31, delivery="delivered", error=None):
    return {"status": status, "started": datetime(2026, 11, 30, hour, minute, tzinfo=WIB),
            "delivery_outcome": delivery, "error": error}


def test_delivered_report_is_fine():
    assert check_report([run("completed")], "Brief pagi", "log") is None


def test_manual_rerun_after_failure_counts_as_delivered():
    runs = [run("failed", error="timeout"), run("completed", hour=8)]
    assert check_report(runs, "Brief pagi", "log") is None


def test_report_that_never_ran():
    assert "tidak berjalan" in check_report([], "Brief pagi", "log")


def test_failed_report_shows_first_error_line():
    msg = check_report([run("failed", error="RuntimeError: model timeout\ntrace...")],
                       "Brief pagi", "log")
    assert "gagal: RuntimeError: model timeout" in msg and "trace" not in msg


def test_empty_output_is_a_problem():
    # 26 Nov 2026: the closing script printed nothing, Hermes called it a success.
    msg = check_report([run("completed", delivery="suppressed")], "Laporan penutupan", "closing.log")
    assert "tidak mengirim apa-apa" in msg and "closing.log" in msg


def test_still_running():
    assert "masih berjalan sejak 07:31" in check_report([run("running")], "Brief pagi", "log")


def test_alerts_few_failures_are_ignored():
    assert check_alerts([run("completed")] * 30 + [run("failed")] * 2) is None


def test_alerts_many_failures_warn():
    msg = check_alerts([run("completed")] * 20 + [run("failed")] * 11)
    assert "gagal 11 dari 31" in msg


def test_alerts_never_ran():
    assert "tidak berjalan" in check_alerts([])


def test_evening_checks_closing_and_alerts():
    runs = {"ihsg-closing": [], "ihsg-alerts": [run("completed")]}
    problems = warnings_for("evening", DAY, lambda name: runs.get(name, []))
    assert len(problems) == 1 and "Laporan penutupan" in problems[0]


def test_message_empty_when_all_is_well():
    assert format_message(DAY, []) == ""
    assert format_message(DAY, ["x"]).startswith("⚠️ Cek sistem 30/11\n• x")


def test_reads_hermes_files(tmp_path):
    (tmp_path / "jobs.json").write_text(json.dumps({"jobs": [{"id": "abc", "name": "ihsg-morning"}]}))
    with sqlite3.connect(tmp_path / "executions.db") as db:
        db.execute("CREATE TABLE executions (job_id, status, started_at, claimed_at,"
                   " delivery_outcome, error)")
        db.executemany("INSERT INTO executions VALUES (?,?,?,?,?,?)", [
            ("abc", "completed", "2026-11-27T07:32:37+07:00", "2026-11-27T07:32:37+07:00",
             "delivered", None),
            ("abc", "failed", "2026-11-30T07:31:17+07:00", "2026-11-30T07:31:17+07:00",
             "delivered", "timeout"),
        ])
    assert job_ids(tmp_path) == {"ihsg-morning": "abc"}
    runs = runs_on(DAY, "abc", tmp_path)
    assert [r["status"] for r in runs] == ["failed"]
