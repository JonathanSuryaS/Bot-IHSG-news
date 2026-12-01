#!/bin/bash
# Health check (evening): prints a warning only when a scheduled job didn't do its
# job (see src/brief/health.py). Empty output = Hermes sends nothing.
"$HOME/.local/bin/ihsg" brief-health evening 2>>"$HOME/.hermes/logs/ihsg-health.log"
