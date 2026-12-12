"""
File khởi chạy nhanh Hệ thống Quản lý Thư viện bằng Python.
- Tự động kiểm tra và nạp dữ liệu mẫu (seed.py) nếu chưa có file CSDL library.db.
- Tự động mở trình duyệt tại http://127.0.0.1:8000 và khởi động máy chủ FastAPI (Uvicorn).

Cách chạy: python run.py
"""
import os
import threading
import time
import webbrowser

import uvicorn

from seed import seed_database


def ensure_database_seeded(db_path: str = "library.db") -> None:
    """
    Kiểm tra xem file CSDL SQLite đã tồn tại chưa.
    Nếu chưa có thì tự động gọi seed_database() để tạo bảng và nạp dữ liệu mẫu.
    """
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
    """Điểm khởi chạy chính: chuẩn bị CSDL, mở trình duyệt và chạy Uvicorn server."""
    print("==================================================")
    print("  KHOI DONG HE THONG THU VIEN - BON CUON SACH")
    print("==================================================")
    ensure_database_seeded()
    print("[2/2] Đang khởi động server tại http://127.0.0.1:8000 ...")
    open_browser_later("http://127.0.0.1:8000")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
