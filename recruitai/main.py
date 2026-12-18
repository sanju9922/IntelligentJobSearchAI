"""Command-line entry point for database initialization."""

from __future__ import annotations

import argparse

from config import Settings
from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.infrastructure.database.migrations import migrate


def main() -> None:
    parser = argparse.ArgumentParser(description="RecruitAI local application tools")
    parser.add_argument("command", choices=["init-db"], help="Action to run")
    args = parser.parse_args()
    if args.command == "init-db":
        settings = Settings.from_env()
        with Database(settings.database_path) as database:
            migrate(database)
        print(f"Database initialized at {settings.database_path}")


if __name__ == "__main__":
    main()
