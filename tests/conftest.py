"""
Cấu hình pytest dùng chung cho bộ kiểm thử chính thức trong tests/.
- Cô lập CSDL bằng file SQLite test riêng trong thư mục tạm (tuyệt đối không chạm library.db).
- Hỗ trợ giả lập thời gian qua app.clock.set_mock_now() và tự động reset sau mỗi test.
- Xóa bộ đếm khóa đăng nhập brute-force (_failed_attempts) giữa các test để tránh rò rỉ trạng thái.
- Tương thích khi chạy riêng `pytest tests -v` hoặc chạy chung cùng `tester/` (`pytest -v`).
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Thiết lập SQLite test riêng trong thư mục tạm trước khi import app.database
_DEFAULT_TEST_DB_PATH = Path(tempfile.gettempdir()) / f"library_system_tests_{os.getpid()}.db"
_OWNED_TEST_DB = "DATABASE_URL" not in os.environ
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_DEFAULT_TEST_DB_PATH.as_posix()}")

from fastapi.testclient import TestClient  # noqa: E402

from app.clock import reset_clock, set_mock_now  # noqa: E402
from app.database import SessionLocal, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.auth_service import _attempt_lock, _failed_attempts  # noqa: E402
from seed import seed_database  # noqa: E402

# Chốt an toàn: từ chối chạy test nếu vô tình trỏ vào library.db thật
REAL_DB_PATH = (ROOT_DIR / "library.db").resolve()
assert engine.url.database is not None
assert Path(engine.url.database).resolve() != REAL_DB_PATH, (
    f"Từ chối chạy kiểm thử trên CSDL thật: {REAL_DB_PATH}"
)


def _override_get_db():
    """Ghi đè dependency get_db của FastAPI để dùng phiên CSDL test cô lập."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    """Giải phóng engine và xóa file SQLite test tạm khi kết thúc phiên kiểm thử."""
    yield
    engine.dispose()
    if _OWNED_TEST_DB and _DEFAULT_TEST_DB_PATH.exists():
        _DEFAULT_TEST_DB_PATH.unlink()


@pytest.fixture(autouse=True)
def reset_env_state():
    """Khôi phục đồng hồ giả lập, xóa bộ đếm khóa brute-force và nạp lại seed trước mỗi test."""
    reset_clock()
    with _attempt_lock:
        _failed_attempts.clear()
    seed_database()
    yield
    reset_clock()
    with _attempt_lock:
        _failed_attempts.clear()


@pytest.fixture()
def db_session():
    """Cung cấp SQLAlchemy Session kết nối tới CSDL test cô lập."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    """Cung cấp FastAPI TestClient gắn với CSDL test cô lập."""
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def mock_clock():
    """Fixture tiện ích gọi app.clock.set_mock_now() và tự động reset khi kết thúc test."""
    def _set(dt):
        set_mock_now(dt)
    yield _set
    reset_clock()


def login_as(client: TestClient, user_code: str, password: str = "123456"):
    """Helper đăng nhập TestClient bằng mã tài khoản trường."""
    resp = client.post(
        "/login",
        data={"user_code": user_code, "password": password},
        follow_redirects=False,
    )
    assert resp.status_code == 303, (
        f"Đăng nhập {user_code} mong đợi 303 nhưng nhận {resp.status_code}"
    )
    return resp
