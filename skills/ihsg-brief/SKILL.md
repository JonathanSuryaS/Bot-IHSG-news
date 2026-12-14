---
name: ihsg-brief
description: Send the IHSG morning brief now (the same brief the 07:30 job sends). Command is /ihsg-brief. A script writes, number-checks and delivers it; this skill only starts it.
---

# /ihsg-brief: send the morning brief now

You only start a script. You do not write the brief yourself, and you do not
wait for it. The script checks the trading day, fetches the data, has the
model in `config/llm.yaml` write the brief (with retries, at most 10
minutes), checks every number, and sends the result to Telegram by itself:
the brief, `Bursa libur hari ini.`, `No fresh data today`, or a short
failure notice. The rules live in `src/brief/report.py` and
`prompts/morning.md`.

## Procedure

1. Run this one terminal command. It returns immediately:

   ```
   nohup ~/.local/bin/ihsg brief-report morning --send > /dev/null 2>> ~/.hermes/logs/ihsg-morning.log &
   ```

2. Reply exactly: `⏳ Brief pagi sedang dibuat, dikirim dalam beberapa menit.`

Don't add anything else. The brief, or a failure notice, arrives as a
separate message.
