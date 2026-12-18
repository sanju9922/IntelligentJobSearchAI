from pathlib import Path

import pytest

from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.infrastructure.database.migrations import migrate


@pytest.fixture
def database(tmp_path: Path):
    db = Database(tmp_path / "test.sqlite3")
    migrate(db)
    yield db
    db.close()
