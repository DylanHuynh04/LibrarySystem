# Run command: .\.venv\bin\python.exe -m pytest tester/ -v
"""
Shared pytest configuration and fixtures for the Library System test suite.
- Forces DATABASE_URL to an isolated temporary SQLite database (never touches library.db).
- Overrides FastAPI's get_db dependency to use the isolated test SessionLocal.
- Resets the mock clock and re-seeds the test database before every test.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Use a separate SQLite test database in the system temp directory, never library.db
TEST_DB_PATH = Path(tempfile.gettempdir()) / f"library_system_test_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402

from app.clock import reset_clock  # noqa: E402
from app.database import SessionLocal, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from seed import seed_database  # noqa: E402

# Safety guard: ensure tests are never pointed at the real library.db
REAL_DB_PATH = (ROOT_DIR / "library.db").resolve()
assert engine.url.database is not None
assert Path(engine.url.database).resolve() != REAL_DB_PATH, (
    f"Refusing to run tests against real database: {REAL_DB_PATH}"
)


def override_get_db():
    """FastAPI dependency override yielding a session bound to the test database."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    """Dispose SQLAlchemy engine and remove the temporary test DB file after all tests finish."""
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(autouse=True)
def reset_clock_and_db():
    """Reset mock clock and re-seed the separate test database before each test."""
    reset_clock()
    seed_database()
    yield
    reset_clock()


@pytest.fixture()
def db_session():
    """Provide a SQLAlchemy session connected to the isolated test database."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    """Provide a FastAPI TestClient configured with the isolated test database."""
    with TestClient(app) as c:
        yield c


def login_as(client: TestClient, user_code: str, password: str = "123456"):
    """Helper to authenticate a TestClient session as the given user_code."""
    resp = client.post(
        "/login",
        data={"user_code": user_code, "password": password},
        follow_redirects=False,
    )
    assert resp.status_code == 303, f"Expected login redirect 303 for {user_code}, got {resp.status_code}"
    return resp
