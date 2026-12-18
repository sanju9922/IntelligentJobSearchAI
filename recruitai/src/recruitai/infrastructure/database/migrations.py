"""Simple transactional SQLite schema migrations."""

from __future__ import annotations

from .connection import Database
from .schema import INITIAL_SCHEMA


def migrate(database: Database) -> None:
    database.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = database.scalar("SELECT MAX(version) FROM schema_migrations") or 0
    if applied < 1:
        with database.transaction() as connection:
            for statement in INITIAL_SCHEMA.split(";"):
                if statement.strip():
                    connection.execute(statement)
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (1, strftime('%Y-%m-%dT%H:%M:%fZ','now'))"
            )
