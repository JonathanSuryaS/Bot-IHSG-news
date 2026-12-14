---
name: ihsg-brief
description: Send the IHSG morning brief now (the same brief the 07:30 job sends). Command is /ihsg-brief. A script writes, number-checks and delivers it; this skill only starts it.
---

# /ihsg-brief: send the morning brief now

This is a thin wrapper around a command. Don't write the brief yourself and
don't add commentary. The script checks the trading day, fetches the data,
has the model in `config/llm.yaml` write the brief (with retries), checks
every number, and sends the result to Telegram by itself. The rules
(holidays, stale Yahoo data → `No fresh data today`, no recommendations)
live in `src/brief/report.py` and `prompts/morning.md`.

## Procedure

1. Run this one command. It takes up to a few minutes:
   `~/.local/bin/ihsg brief-report morning --send > /dev/null`
2. Exit code 0 → reply exactly `📰 Brief pagi terkirim.`
   Any other exit code → reply exactly `Gagal membuat brief pagi, coba lagi nanti.`
