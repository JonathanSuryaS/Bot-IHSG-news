#!/bin/bash
# IDX intraday alerts: plain Python, no LLM. Prints alert text or nothing.
# Empty output = Hermes sends nothing. Errors go to the log, never to Telegram.
"$HOME/.local/bin/ihsg" brief-alerts check 2>>"$HOME/.hermes/logs/ihsg-alerts.log"
