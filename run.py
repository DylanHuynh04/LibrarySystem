"""
File khởi chạy Hệ thống Quản lý Thư viện bằng Python (Chuẩn Production-Ready).
- Tự động kiểm tra thư viện khi chạy ở môi trường development.
- Tự động nạp dữ liệu mẫu (seed.py) nếu chưa có CSDL library.db (chỉ ở development).
- Hỗ trợ cấu hình HOST, PORT, APP_ENV qua biến môi trường.

Cách chạy: python run.py
"""
import importlib.util
import os
import subprocess
import sys
import threading
import time
import webbrowser


def ensure_dependencies() -> None:
    """
    Kiểm tra các thư viện bắt buộc ở môi trường development.
    Nếu thiếu thì tự động cài từ requirements.txt.
    """
    required = ["fastapi", "uvicorn", "sqlalchemy", "jinja2", "multipart"]
    missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
    if missing:
        print(f"[0/2] Đang thiếu thư viện ({', '.join(missing)}) -> Cài đặt từ requirements.txt...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])


def ensure_database_seeded(db_path: str = "library.db") -> None:
    """Nạp dữ liệu mẫu nếu chạy SQLite cục bộ và chưa có file library.db."""
    from seed import seed_database

    db_url = os.getenv("DATABASE_URL", "sqlite:///./library.db")
    if db_url.startswith("sqlite") and not os.path.exists(db_path):
        print("[1/2] Chưa có CSDL library.db -> Đang chạy seed_database()...")
        seed_database()
    else:
        print("[1/2] CSDL đã sẵn sàng.")


def open_browser_later(url: str, delay_seconds: float = 1.5) -> None:
    """Mở trình duyệt web sau một khoảng trễ ngắn ở môi trường development."""
    def _open():
        time.sleep(delay_seconds)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    """Điểm khởi chạy chính của server FastAPI."""
    env = os.getenv("APP_ENV", "development").lower()
    host = os.getenv("HOST", "127.0.0.1" if env != "production" else "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    is_dev = env != "production"

    print("==================================================")
    print(f"  KHOI DONG HE THONG THU VIEN ({env.upper()})")
    print("==================================================")

    if is_dev:
        ensure_dependencies()

    import uvicorn

    ensure_database_seeded()
    print(f"[2/2] Đang khởi động server tại http://{host}:{port} ...")
    if is_dev:
        open_browser_later(f"http://{host}:{port}")

    uvicorn.run("app.main:app", host=host, port=port, reload=is_dev)


if __name__ == "__main__":
    main()
