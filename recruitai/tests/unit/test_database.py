from src.recruitai.infrastructure.database.migrations import migrate
from concurrent.futures import ThreadPoolExecutor


def test_migration_is_repeatable_and_enables_foreign_keys(database):
    migrate(database)
    assert database.scalar("SELECT COUNT(*) FROM schema_migrations") == 1
    assert database.scalar("PRAGMA foreign_keys") == 1
    assert database.scalar("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='jobs'") == 1


def test_database_transaction_rolls_back_on_error(database):
    try:
        with database.transaction() as connection:
            connection.execute("INSERT INTO users(id,email,role,created_at) VALUES('u','x@example.org','invalid','now')")
    except Exception:
        pass
    assert database.scalar("SELECT COUNT(*) FROM users") == 0


def test_database_connection_is_safe_across_streamlit_rerun_threads(database):
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: database.scalar("SELECT COUNT(*) FROM jobs"), range(12)))
    assert results == [0] * 12
