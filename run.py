"""
File khởi chạy mặc định của LibrarySystem v2.0 (Hexagonal FastAPI + React/impeccable UI).
- Tự động kiểm tra thư viện Python ở môi trường development.
- Tự động nạp dữ liệu mẫu v2.0 (library_v2.db) nếu chưa tồn tại.
- Tự động phục vụ bản build React (frontend/dist) ngay tại http://127.0.0.1:8000.
- Hỗ trợ tùy chọn:
  - `python run.py`        -> Chạy v2.0 tại http://127.0.0.1:8000
  - `python run.py --vite` -> Chạy thêm Vite dev server (HMR) tại http://127.0.0.1:5173
  - `python run.py --v1`   -> Chạy bản legacy v1.0 (Jinja2)
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frontend"
FRONTEND_DIST = FRONTEND_DIR / "dist"


def ensure_dependencies(is_v1: bool = False) -> None:
    """Kiểm tra các thư viện bắt buộc ở môi trường development."""
    required = ["fastapi", "uvicorn", "sqlalchemy", "multipart"]
    if is_v1:
        required.append("jinja2")
    missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
    if missing:
        req_file = "requirements.txt" if is_v1 else "backend/requirements.txt"
        print(f"[0/3] Đang thiếu thư viện ({', '.join(missing)}) -> Cài đặt từ {req_file}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req_file])


def ensure_database_seeded(is_v1: bool = False) -> None:
    """Nạp dữ liệu mẫu nếu chạy SQLite cục bộ và chưa có file DB."""
    if is_v1:
        from seed import seed_database

        db_url = os.getenv("DATABASE_URL", "sqlite:///./library.db")
        if db_url.startswith("sqlite") and not (ROOT_DIR / "library.db").exists():
            print("[1/3] Chưa có library.db -> Đang chạy seed_database()...")
            seed_database()
        else:
            print("[1/3] CSDL v1.0 đã sẵn sàng.")
        return

    from backend.src.bootstrap.seed import seed_v2

    db_url = os.getenv("DATABASE_URL", f"sqlite:///{(ROOT_DIR / 'library_v2.db').as_posix()}")
    if db_url.startswith("sqlite") and not (ROOT_DIR / "library_v2.db").exists():
        print("[1/3] Chưa có library_v2.db -> Đang chạy seed_v2()...")
        seed_v2()
    else:
        print("[1/3] CSDL v2.0 (library_v2.db) đã sẵn sàng.")


def ensure_frontend_built() -> None:
    """Đảm bảo có bản build frontend/dist khi phục vụ trực tiếp trên port 8000."""
    if (FRONTEND_DIST / "index.html").is_file():
        return
    npm_cmd = shutil.which("npm")
    if not npm_cmd or not FRONTEND_DIR.exists():
        print("[!] Chưa tìm thấy frontend/dist hoặc npm. Chỉ chạy API tại /docs.")
        return
    if not (FRONTEND_DIR / "node_modules").exists():
        print("[2/3] Đang cài dependencies cho frontend (npm install)...")
        subprocess.check_call([npm_cmd, "install", "--no-audit", "--no-fund"], cwd=str(FRONTEND_DIR))
    print("[2/3] Đang build giao diện React v2.0 (npm run build)...")
    subprocess.check_call([npm_cmd, "run", "build"], cwd=str(FRONTEND_DIR))


def start_vite_dev_server() -> subprocess.Popen | None:
    """Khởi chạy Vite dev server (HMR) nếu người dùng truyền --vite."""
    npm_cmd = shutil.which("npm")
    if not npm_cmd:
        print("[!] Không tìm thấy npm để chạy Vite dev server.")
        return None
    return subprocess.Popen([npm_cmd, "run", "dev"], cwd=str(FRONTEND_DIR))


def open_browser_later(url: str, delay_seconds: float = 1.5) -> None:
    """Mở trình duyệt web sau một khoảng trễ ngắn ở môi trường development."""
    def _open():
        time.sleep(delay_seconds)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    """Điểm khởi chạy chính của LibrarySystem (mặc định v2.0)."""
    args = set(sys.argv[1:])
    is_v1 = "--v1" in args or os.getenv("APP_VERSION", "v2").lower() == "v1"
    use_vite = "--vite" in args and not is_v1

    env = os.getenv("APP_ENV", "development").lower()
    host = os.getenv("HOST", "127.0.0.1" if env != "production" else "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    is_dev = env != "production"

    version_label = "v1.0 (LEGACY JINJA2)" if is_v1 else "v2.0 (HEXAGONAL + REACT)"
    print("==========================================================")
    print(f"  KHOI DONG LIBRARYSYSTEM {version_label} - {env.upper()}")
    print("==========================================================")

    if is_dev:
        ensure_dependencies(is_v1=is_v1)

    import uvicorn

    ensure_database_seeded(is_v1=is_v1)

    vite_proc = None
    if not is_v1:
        if use_vite:
            vite_proc = start_vite_dev_server()
            browser_url = "http://127.0.0.1:5173"
        else:
            ensure_frontend_built()
            browser_url = f"http://{host}:{port}"
        app_target = "backend.src.bootstrap.app:app"
    else:
        browser_url = f"http://{host}:{port}"
        app_target = "app.main:app"

    print(f"[3/3] Backend API: http://{host}:{port}/docs")
    print(f"      Web App:     {browser_url}")
    if is_dev:
        open_browser_later(browser_url)

    try:
        uvicorn.run(app_target, host=host, port=port, reload=is_dev)
    finally:
        if vite_proc and vite_proc.poll() is None:
            vite_proc.terminate()


if __name__ == "__main__":
    main()
