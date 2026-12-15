"""Connection to the PostgreSQL quant database, and schema migrations.

The connection string comes from DATABASE_URL: the environment first, then
the repo's .env (never committed). Example:
    DATABASE_URL=postgresql://ihsg:<password>@localhost:5432/ihsg

Migrations: every file in sql/migrations/ named NNN_description.sql is
applied once, in order, inside a transaction, and recorded in the
schema_migrations table. To change the schema, add a new file; never edit
one that has been applied.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from quant import REPO_ROOT, SQL_DIR

MIGRATIONS_DIR = SQL_DIR / "migrations"
MIGRATION_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


class ConfigError(RuntimeError):
    pass


# ---------- connection ----------

def _from_env_file(name: str, path: Path) -> str | None:
    try:
        text = path.read_text()
    except OSError:
        return None
    m = re.search(rf"^\s*{name}\s*=\s*(.+?)\s*$", text, flags=re.M)
    return m.group(1).strip("'\"") if m else None


def database_url(name: str = "DATABASE_URL", env_file: Path = REPO_ROOT / ".env") -> str:
    url = os.environ.get(name) or _from_env_file(name, env_file)
    if not url:
        raise ConfigError(f"{name} is not set (environment or .env). See .env.example.")
    return url


def connect(url: str | None = None):
    """A psycopg connection. Use as `with connect() as conn:` (commits on success)."""
    import psycopg

    return psycopg.connect(url or database_url())


def engine(url: str | None = None):
    """SQLAlchemy engine, for pandas: pd.read_sql(query, engine())."""
    from sqlalchemy import create_engine

    url = url or database_url()
    return create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))


# ---------- migrations ----------

def migration_files(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    """All migration files, in order. Refuses badly named or duplicate-numbered files."""
    files = sorted(p for p in directory.glob("*.sql"))
    seen: dict[str, str] = {}
    for p in files:
        m = MIGRATION_NAME.match(p.name)
        if not m:
            raise ConfigError(f"bad migration name {p.name!r}: use NNN_description.sql")
        if m.group(1) in seen:
            raise ConfigError(f"two migrations numbered {m.group(1)}: {seen[m.group(1)]}, {p.name}")
        seen[m.group(1)] = p.name
    return files


def applied_versions(conn) -> set[str]:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version     TEXT PRIMARY KEY,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )""")
    return {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}


def migrate(conn, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Apply the migrations that haven't run yet. Returns their names.
    Each one runs in its own transaction: it either fully applies or not at all."""
    done = applied_versions(conn)
    conn.commit()
    applied = []
    for path in migration_files(directory):
        version = path.stem
        if version in done:
            continue
        with conn.transaction():
            conn.execute(path.read_text())
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
        applied.append(version)
    return applied
