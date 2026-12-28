"""
Unified 1-for-all launcher for LibrarySystem v2.0 (Hexagonal FastAPI + React SPA).

Usage:
  python run.py              # Local dev: install deps if missing, seed SQLite, build UI, serve at http://127.0.0.1:8000
  python run.py --vite       # Local dev with Vite HMR dev server at http://127.0.0.1:5173
  python run.py --no-browser # Serve without auto-opening a browser tab
  python run.py --test       # Run backend architecture & integration test suite

Azure App Service / Production:
  Set APP_ENV=production and SECRET_KEY / DATABASE_URL; startup command: `python run.py`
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

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def ensure_python_dependencies() -> None:
    """Install backend requirements if missing in local development."""
    required = ["fastapi", "uvicorn", "sqlalchemy", "multipart"]
    missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
    if missing:
        print(f"[1/4] Installing missing Python packages ({', '.join(missing)})...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(ROOT_DIR / "backend" / "requirements.txt")])


def ensure_database_ready(is_prod: bool) -> None:
    """Initialize schema/views and seed local SQLite + simulated partner DB."""
    from backend.src.adapters.outbound.partner_db import seed_partner_db
    from backend.src.adapters.outbound.persistence.database import Base, engine
    from backend.src.adapters.outbound.persistence.views import ensure_public_views
    from backend.src.bootstrap.config import DATA_DIR
    from backend.src.bootstrap.seed import ensure_rich_demo_data, seed_v2

    db_url = os.getenv("DATABASE_URL", "")
    auto_seed = os.getenv("AUTO_SEED", "false").lower() in ("1", "true", "yes")

    if not db_url or db_url.startswith("sqlite"):
        if not (DATA_DIR / "library_v2.db").exists() and (not is_prod or auto_seed):
            print("[2/4] Initializing & seeding library_v2.db + partner_library.db...")
            seed_v2()
            return

    Base.metadata.create_all(bind=engine)
    ensure_public_views(engine)
    seed_partner_db()
    if auto_seed or not is_prod:
        seed_v2()
        ensure_rich_demo_data()
    print("[2/4] Database schema, PoLP views, demo data & partner library DB ready.")


def ensure_frontend_built() -> None:
    """Build React SPA into frontend/dist when missing in development."""
    if (FRONTEND_DIST / "index.html").is_file():
        return
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd or not FRONTEND_DIR.exists():
        print("[!] frontend/dist not found and npm unavailable; serving API only.")
        return
    if not (FRONTEND_DIR / "node_modules").exists():
        print("[3/4] Installing frontend dependencies (npm install)...")
        subprocess.check_call([npm_cmd, "install", "--no-audit", "--no-fund"], cwd=str(FRONTEND_DIR))
    print("[3/4] Building React frontend (npm run build)...")
    subprocess.check_call([npm_cmd, "run", "build"], cwd=str(FRONTEND_DIR))


def start_vite_dev_server() -> subprocess.Popen | None:
    """Start Vite HMR dev server when --vite is passed."""
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        print("[!] npm not found; cannot start Vite dev server.")
        return None
    return subprocess.Popen([npm_cmd, "run", "dev"], cwd=str(FRONTEND_DIR))


def open_browser_later(url: str, delay_seconds: float = 1.5) -> None:
    def _open() -> None:
        time.sleep(delay_seconds)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def run_tests() -> int:
    return subprocess.call([sys.executable, "-m", "pytest", str(ROOT_DIR / "backend" / "tests"), "-v"])


def main() -> None:
    args = set(sys.argv[1:])
    if "--test" in args:
        sys.exit(run_tests())

    env = os.getenv("APP_ENV", "development").lower()
    is_prod = env == "production"
    use_vite = "--vite" in args and not is_prod
    no_browser = "--no-browser" in args or is_prod

    host = os.getenv("HOST", "0.0.0.0" if is_prod else "127.0.0.1")
    port = int(os.getenv("PORT", os.getenv("WEBSITES_PORT", "8000")))

    print("==========================================================")
    print(f"  LIBRARYSYSTEM v2.0 (HEXAGONAL + REACT) - {env.upper()}")
    print("==========================================================")

    if not is_prod:
        ensure_python_dependencies()

    import uvicorn

    ensure_database_ready(is_prod=is_prod)

    vite_proc = None
    if use_vite:
        vite_proc = start_vite_dev_server()
        browser_url = "http://127.0.0.1:5173"
    else:
        if not is_prod:
            ensure_frontend_built()
        browser_url = f"http://{host}:{port}"

    print(f"[4/4] API Docs: http://{host}:{port}/docs")
    print(f"      Web App:  {browser_url}")
    if not no_browser:
        open_browser_later(browser_url)

    try:
        uvicorn.run(
            "backend.src.bootstrap.app:app",
            host=host,
            port=port,
            reload=not is_prod,
            proxy_headers=True,
            forwarded_allow_ips="*",
        )
    finally:
        if vite_proc and vite_proc.poll() is None:
            vite_proc.terminate()


if __name__ == "__main__":
    main()
