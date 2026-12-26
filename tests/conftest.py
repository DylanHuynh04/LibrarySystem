"""
Cấu hình pytest dùng chung cho bộ kiểm thử tests/ (vai trò Tester — CNPM thực hành).
- Cô lập CSDL SQLite riêng trong thư mục tạm (KHÔNG bao giờ chạm vào library.db).
- Ghi đè dependency get_db của FastAPI để mọi request HTTP dùng CSDL kiểm thử.
- Tự động reset đồng hồ giả lập (app.clock.reset_clock), xóa bộ đếm khóa brute-force
  và seed lại dữ liệu mẫu trước mỗi test case.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Dùng file SQLite tạm riêng cho tiến trình pytest (hoặc có thể ghi đè qua env)
TEST_DB_PATH = Path(tempfile.gettempdir()) / f"library_system_tester_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402

from app.clock import reset_clock  # noqa: E402
from app.database import SessionLocal, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import auth_service  # noqa: E402
from seed import seed_database  # noqa: E402

# Chốt an toàn: tuyệt đối không chạy test trên CSDL thật library.db
REAL_DB_PATH = (ROOT_DIR / "library.db").resolve()
assert engine.url.database is not None
assert Path(engine.url.database).resolve() != REAL_DB_PATH, (
    f"Từ chối chạy kiểm thử trên CSDL thật: {REAL_DB_PATH}"
)


def override_get_db():
    """Dependency override của FastAPI trỏ vào CSDL kiểm thử cô lập."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


def _clear_auth_lockout() -> None:
    """Xóa trạng thái khóa đăng nhập tạm thời (lưu trong RAM) để các test không ảnh hưởng nhau."""
    with auth_service._attempt_lock:
        auth_service._failed_attempts.clear()


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    """Đóng engine và xóa file SQLite tạm sau khi toàn bộ test suite kết thúc."""
    yield
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(autouse=True)
def reset_state_before_each_test():
    """Reset mock clock, bộ đếm brute-force và nạp lại dữ liệu mẫu trước mỗi test."""
    reset_clock()
    _clear_auth_lockout()
    seed_database()
    yield
    reset_clock()
    _clear_auth_lockout()


@pytest.fixture()
def db_session():
    """Cung cấp SQLAlchemy Session kết nối tới CSDL kiểm thử cô lập."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    """Cung cấp FastAPI TestClient gắn với CSDL kiểm thử."""
    with TestClient(app) as c:
        yield c


def login_as(client: TestClient, user_code: str, password: str = "123456"):
    """Helper đăng nhập TestClient bằng tài khoản cho trước và kiểm tra chuyển hướng 303."""
    resp = client.post(
        "/login",
        data={"user_code": user_code, "password": password},
        follow_redirects=False,
    )
    assert resp.status_code == 303, (
        f"Kỳ vọng 303 khi đăng nhập {user_code}, nhận {resp.status_code}"
    )
    return resp
