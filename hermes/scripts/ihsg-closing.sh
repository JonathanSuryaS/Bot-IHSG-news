#!/bin/bash
# After-market closing report. Python builds the data and calls the model in
# config/llm.yaml once (no Hermes agent loop). Prints the report, or nothing
# on non-trading days (= Hermes sends nothing). Errors go to the log.
"$HOME/.local/bin/ihsg" brief-report closing --print 2>>"$HOME/.hermes/logs/ihsg-closing.log"
exit 0
