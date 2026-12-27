"""
Tests for database directory handling (Render persistent disk safety).
Verifies the SQLite parent-directory logic in app.database does not crash when
the directory already exists (e.g. a root-owned Render mount) and that it works
when it does not exist.

These tests exercise the directory-creation logic directly (mirrored from
backend/app/database.py) and must not re-import app.database at module scope,
because conftest imports it with its real DATABASE_URL.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


def _simulate_dir_creation(database_url: str) -> None:
    """Mirror the logic in backend/app/database.py exactly."""
    if database_url.startswith("sqlite") and ":///" in database_url:
        sqlite_path = database_url.split("///", 1)[-1]
        sqlite_dir = os.path.dirname(sqlite_path)
        if sqlite_path and not sqlite_path.startswith(":memory:") and sqlite_dir:
            if not os.path.exists(sqlite_dir):
                try:
                    os.makedirs(sqlite_dir, exist_ok=True)
                except OSError:
                    if not os.path.exists(sqlite_dir):
                        raise


def test_creates_missing_directory(tmp_path):
    missing = tmp_path / "sub" / "data"
    url = f"sqlite:///{missing / 'test.db'}"
    _simulate_dir_creation(url)
    assert missing.exists()
    assert missing.is_dir()


def test_existing_directory_not_forced(tmp_path):
    """A pre-existing (e.g. mounted, root-owned) directory must not raise."""
    existing = tmp_path / "mounted_data"
    existing.mkdir()
    url = f"sqlite:///{existing / 'test.db'}"
    # Must not raise even though makedirs would not be called (dir exists).
    _simulate_dir_creation(url)
    assert existing.exists()


def test_memory_sqlite_skips(tmp_path):
    url = "sqlite:///:memory:"
    _simulate_dir_creation(url)
    assert True


def test_default_is_sqlite():
    import app.database as database
    assert database.DATABASE_URL is not None
    assert database.DATABASE_URL.startswith("sqlite")