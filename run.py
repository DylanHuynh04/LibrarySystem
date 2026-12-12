"""
File khởi chạy nhanh Hệ thống Quản lý Thư viện bằng Python.
- Tự động kiểm tra và cài đặt thư viện từ requirements.txt nếu thiếu (vd: uvicorn, fastapi, sqlalchemy, jinja2).
- Tự động kiểm tra và nạp dữ liệu mẫu (seed.py) nếu chưa có file CSDL library.db.
- Tự động mở trình duyệt tại http://127.0.0.1:8000 và khởi động máy chủ FastAPI (Uvicorn).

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
    Kiểm tra các thư viện bắt buộc (fastapi, uvicorn, sqlalchemy, jinja2, multipart).
    Nếu thiếu bất kỳ thư viện nào thì tự động chạy `pip install -r requirements.txt`.
    """
    required = ["fastapi", "uvicorn", "sqlalchemy", "jinja2", "multipart"]
    missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
    if missing:
        print(f"[0/2] Đang thiếu thư viện ({', '.join(missing)}) -> Cài đặt từ requirements.txt...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])


def ensure_database_seeded(db_path: str = "library.db") -> None:
    """
    Kiểm tra xem file CSDL SQLite đã tồn tại chưa.
    Nếu chưa có thì tự động gọi seed_database() để tạo bảng và nạp dữ liệu mẫu.
    """
    from seed import seed_database

    if not os.path.exists(db_path):
        print("[1/2] Chưa có CSDL library.db -> Đang chạy seed_database()...")
        seed_database()
    else:
        print("[1/2] Đã tìm thấy CSDL library.db (xóa file này nếu muốn nạp lại dữ liệu mẫu).")


def open_browser_later(url: str = "http://127.0.0.1:8000", delay_seconds: float = 1.5) -> None:
    """Mở trình duyệt web sau một khoảng trễ ngắn để chờ server Uvicorn sẵn sàng."""
    def _open():
        time.sleep(delay_seconds)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    """Điểm khởi chạy chính: kiểm tra thư viện, chuẩn bị CSDL, mở trình duyệt và chạy Uvicorn server."""
    print("==================================================")
    print("  KHOI DONG HE THONG THU VIEN - BON CUON SACH")
    print("==================================================")
    ensure_dependencies()

    import uvicorn

    ensure_database_seeded()
    print("[2/2] Đang khởi động server tại http://127.0.0.1:8000 ...")
    open_browser_later("http://127.0.0.1:8000")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
