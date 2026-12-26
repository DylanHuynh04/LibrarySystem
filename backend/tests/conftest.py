"""Isolated pytest fixtures for LibrarySystem v2.0 Hexagonal backend."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

TEST_DB = Path(tempfile.gettempdir()) / f"library_v2_test_{os.getpid()}.db"
PARTNER_TEST_DB = Path(tempfile.gettempdir()) / f"partner_library_test_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["PARTNER_DATABASE_URL"] = f"sqlite:///{PARTNER_TEST_DB.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402

from backend.src.adapters.outbound.clock import default_clock  # noqa: E402
from backend.src.adapters.outbound.partner_db import PartnerBase, dispose_partner_db, partner_engine, seed_partner_db  # noqa: E402
from backend.src.adapters.outbound.persistence.ai_readonly import ai_readonly_repo  # noqa: E402
from backend.src.adapters.outbound.persistence.database import Base, SessionLocal, engine  # noqa: E402
from backend.src.adapters.outbound.persistence.views import ensure_public_views  # noqa: E402
from backend.src.application.services import partner_adapter, rate_limiter  # noqa: E402
from backend.src.bootstrap.app import app  # noqa: E402
from backend.src.bootstrap.seed import seed_v2  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def init_db_once():
    Base.metadata.drop_all(bind=engine)
    PartnerBase.metadata.drop_all(bind=partner_engine)
    seed_partner_db()
    seed_v2()
    yield
    ai_readonly_repo.dispose()
    dispose_partner_db()
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()
    if PARTNER_TEST_DB.exists():
        PARTNER_TEST_DB.unlink()


@pytest.fixture(autouse=True)
def reset_runtime_state():
    default_clock.reset()
    rate_limiter.reset_all()
    partner_adapter.set_circuit_open("ABC", False)
    yield
    default_clock.reset()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def auth_headers(client: TestClient, user_code: str, password: str = "123456") -> dict:
    resp = client.post("/api/v1/auth/login", json={"user_code": user_code, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
