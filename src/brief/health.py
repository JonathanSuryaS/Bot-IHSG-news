"""Did today's scheduled jobs actually do their job? Say so if not.

Usage: brief-health [morning|evening]
  morning  checks the 07:30 brief          (cron ihsg-health-morning, 08:15 WIB)
  evening  checks the closing report and   (cron ihsg-health-evening, 18:30 WIB)
           the intraday alerts
  no arg   picks by the clock: before 12:00 WIB = morning

Reads Hermes's own run history in ~/.hermes/cron. Prints one short warning
per problem, or nothing when all is well, so a no-agent cron job only ever
delivers bad news. Stays silent on weekends and IDX holidays.

Hermes already sends a notice when a job fails with an error. This catches
what it can't see: a job that never ran (Mac asleep, gateway down), a job
that ran but sent nothing, and alerts that keep failing.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

from brief.holidays import WIB, HolidayConfigError, is_trading_day, load_holidays, today_wib

CRON_DIR = Path.home() / ".hermes" / "cron"
MORNING_JOB = "ihsg-morning"
CLOSING_JOB = "ihsg-closing"
ALERTS_JOB = "ihsg-alerts"
ALERT_FAILURES_TO_WARN = 3


# ---------- reading Hermes ----------

def job_ids(cron_dir: Path = CRON_DIR) -> dict[str, str]:
    """Job name -> job id, from ~/.hermes/cron/jobs.json."""
    data = json.loads((cron_dir / "jobs.json").read_text())
    jobs = data["jobs"] if isinstance(data, dict) else data
    return {j["name"]: j["id"] for j in jobs if j.get("name")}


def runs_on(day: date, job_id: str, cron_dir: Path = CRON_DIR) -> list[dict]:
    """Every execution of one job that started on `day` (WIB), oldest first."""
    uri = f"file:{cron_dir / 'executions.db'}?mode=ro"
    with sqlite3.connect(uri, uri=True, timeout=10) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT status, started_at, claimed_at, delivery_outcome, error "
            "FROM executions WHERE job_id = ? ORDER BY claimed_at", (job_id,)
        ).fetchall()
    out = []
    for r in rows:
        when = r["started_at"] or r["claimed_at"]
        try:
            started = datetime.fromisoformat(when).astimezone(WIB)
        except (TypeError, ValueError):
            continue
        if started.date() == day:
            out.append({**dict(r), "started": started})
    return out


# ---------- judging (pure, tested) ----------

def _short(error: str | None) -> str:
    text = (error or "tanpa pesan error").strip().splitlines()[0]
    return text if len(text) <= 120 else text[:117] + "..."


def check_report(runs: list[dict], label: str, log_hint: str, retry_hint: str = "") -> str | None:
    """One scheduled report (morning brief or closing). None means it went out."""
    if any(r["status"] == "completed" and r.get("delivery_outcome") == "delivered" for r in runs):
        return None
    if not runs:
        return f"{label} tidak berjalan hari ini (Mac tidur atau gateway mati?).{retry_hint}"
    last = runs[-1]
    if last["status"] in ("running", "claimed"):
        return f"{label} masih berjalan sejak {last['started']:%H:%M}.{retry_hint}"
    if last["status"] == "completed":
        return f"{label} berjalan tapi tidak mengirim apa-apa. Cek {log_hint}.{retry_hint}"
    if last["status"] == "missed":
        return f"{label} terlewat (Mac tidur?).{retry_hint}"
    return f"{label} gagal: {_short(last.get('error'))}{retry_hint}"


def check_alerts(runs: list[dict]) -> str | None:
    """Intraday alerts: silent when they ran and mostly worked."""
    if not runs:
        return "Alert harga tidak berjalan sama sekali hari ini (Mac tidur atau gateway mati?)."
    failed = [r for r in runs if r["status"] == "failed"]
    if len(failed) >= ALERT_FAILURES_TO_WARN:
        return (f"Alert harga gagal {len(failed)} dari {len(runs)} kali hari ini. "
                "Cek ~/.hermes/logs/ihsg-alerts.log")
    return None


def warnings_for(mode: str, day: date, read_runs) -> list[str]:
    """`read_runs(job_name)` returns that job's runs for `day`."""
    if mode == "morning":
        problems = [check_report(read_runs(MORNING_JOB), "Brief pagi", "~/.hermes/logs/ihsg-morning.log",
                                 " Ketik /ihsg-brief untuk kirim ulang.")]
    else:
        problems = [
            check_report(read_runs(CLOSING_JOB), "Laporan penutupan",
                         "~/.hermes/logs/ihsg-closing.log"),
            check_alerts(read_runs(ALERTS_JOB)),
        ]
    return [p for p in problems if p]


def format_message(day: date, problems: list[str]) -> str:
    if not problems:
        return ""
    return f"⚠️ Cek sistem {day:%d/%m}\n" + "\n".join(f"• {p}" for p in problems)


# ---------- CLI ----------

def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    mode = args[0] if args else ("morning" if datetime.now(WIB).hour < 12 else "evening")
    if mode not in ("morning", "evening"):
        print("Usage: brief-health [morning|evening]", file=sys.stderr)
        return 2

    day = today_wib()
    try:
        trading, _ = is_trading_day(day, load_holidays(day.year))
    except HolidayConfigError as e:
        print(format_message(day, [f"Kalender libur IDX bermasalah: {e}"]))
        return 0
    if not trading:
        return 0

    try:
        ids = job_ids()

        def read_runs(name: str) -> list[dict]:
            return runs_on(day, ids[name]) if name in ids else []

        problems = warnings_for(mode, day, read_runs)
    except (OSError, sqlite3.Error, ValueError, KeyError) as e:
        problems = [f"Riwayat job Hermes tidak bisa dibaca ({type(e).__name__}: {e})."]

    message = format_message(day, problems)
    if message:
        print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
