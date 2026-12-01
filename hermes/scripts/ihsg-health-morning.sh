#!/bin/bash
# Health check (morning): prints a warning only when a scheduled job didn't do its
# job (see src/brief/health.py). Empty output = Hermes sends nothing.
"$HOME/.local/bin/ihsg" brief-health morning 2>>"$HOME/.hermes/logs/ihsg-health.log"
