#!/bin/bash
# 07:30 morning brief. Python checks the day, fetches the data, calls the model
# in config/llm.yaml (with retries) and checks every number. No agent loop.
# Prints the brief, "Bursa libur hari ini." or "No fresh data today".
# Errors go to the log; an empty output is caught by the 08:15 health check.
"$HOME/.local/bin/ihsg" brief-report morning --print 2>>"$HOME/.hermes/logs/ihsg-morning.log"
exit 0
