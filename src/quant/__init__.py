"""IDX quant lab: data store, risk, portfolios, backtests (docs/plan.md).

Separate from `brief` (the Telegram bot). The bot may import from here, never
the other way round.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
DATA_DIR = REPO_ROOT / "data"        # git-ignored: charts and other outputs
SQL_DIR = REPO_ROOT / "sql"
