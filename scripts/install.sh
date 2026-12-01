#!/bin/bash
# Connect this repo to Hermes. Safe to run again, e.g. after moving the repo.
#   1. ~/.local/bin/ihsg          -> bin/ihsg (the launcher skills and cron use)
#   2. ~/.hermes/skills/finance/* -> skills/*
#   3. ~/.hermes/scripts/*.sh     <- copies of hermes/scripts/*.sh
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

mkdir -p "$HOME/.local/bin" "$HOME/.hermes/skills/finance" "$HOME/.hermes/scripts" "$HOME/.hermes/logs"

ln -sfn "$REPO/bin/ihsg" "$HOME/.local/bin/ihsg"
echo "launcher: ~/.local/bin/ihsg -> $REPO/bin/ihsg"

for skill in "$REPO"/skills/*/; do
  name="$(basename "$skill")"
  ln -sfn "${skill%/}" "$HOME/.hermes/skills/finance/$name"
  echo "skill:    $name"
done

for script in "$REPO"/hermes/scripts/*.sh; do
  cp "$script" "$HOME/.hermes/scripts/"
  chmod +x "$HOME/.hermes/scripts/$(basename "$script")"
  echo "script:   $(basename "$script")"
done

"$HOME/.local/bin/ihsg" --repo >/dev/null && echo "ok: launcher finds the repo"
