"""Central configuration (12-Factor App) for LibrarySystem v2.0."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]  # LibrarySystem/

ENV: str = os.getenv("APP_ENV", "development").lower()
IS_PRODUCTION: bool = ENV == "production"

# On Azure App Service (Linux), /home persists across container restarts (ideal for Azure for Students Free/B1 tier)
_DEFAULT_DATA_DIR = Path("/home/data") if os.getenv("WEBSITE_SITE_NAME") else BASE_DIR
DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(_DEFAULT_DATA_DIR)))
DATA_DIR.mkdir(parents=True, exist_ok=True)

AUTH_MODE: str = os.getenv("AUTH_MODE", "local").lower()  # 'local' or 'oidc'
DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'library_v2.db').as_posix()}")
# Separate simulated external partner library database (ĐH ABC & KTH)
PARTNER_DATABASE_URL: str = os.getenv("PARTNER_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'partner_library.db').as_posix()}")
# Separate least-privilege DB URL for AI Reading Assistant (PostgreSQL ai_readonly_role in prod)
AI_READONLY_DATABASE_URL: str = os.getenv("AI_READONLY_DATABASE_URL", DATABASE_URL)
SECRET_KEY: str = os.getenv("SECRET_KEY", "bon-cuon-sach-v2-dev-secret-change-in-prod")

ACCESS_TOKEN_TTL_SECONDS: int = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "900"))  # 15m
REFRESH_TOKEN_TTL_SECONDS: int = int(os.getenv("REFRESH_TOKEN_TTL_SECONDS", str(7 * 86400)))  # 7d
COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "true" if IS_PRODUCTION else "false").lower() == "true"

LOGIN_MAX_ATTEMPTS: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_LOCKOUT_SECONDS: int = int(os.getenv("LOGIN_LOCKOUT_SECONDS", "300"))
AI_DAILY_QUOTA_PER_USER: int = int(os.getenv("AI_DAILY_QUOTA_PER_USER", "40"))

# OAuth2 / OIDC settings (Microsoft Entra ID / Google / University SSO)
OIDC_ISSUER: str = os.getenv("OIDC_ISSUER", "")
OIDC_CLIENT_ID: str = os.getenv("OIDC_CLIENT_ID", "")
OIDC_REDIRECT_URI: str = os.getenv("OIDC_REDIRECT_URI", "http://127.0.0.1:5173/auth/callback")
OIDC_ALLOWED_DOMAIN: str = os.getenv("OIDC_ALLOWED_DOMAIN", "ou.edu.vn,gmail.com")

# Optional LLM API hook (if empty, uses deterministic PoLP local RAG synthesizer)
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")

# Local object storage directory (Azure Blob replacement for dev)
EBOOK_STORAGE_DIR: Path = Path(os.getenv("EBOOK_STORAGE_DIR", str(BASE_DIR / "backend" / "storage" / "ebooks")))

# CORS origins for React dev server
CORS_ORIGINS: list[str] = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173",
    ).split(",")
    if o.strip()
]

if IS_PRODUCTION:
    missing = []
    if SECRET_KEY == "bon-cuon-sach-v2-dev-secret-change-in-prod":
        missing.append("SECRET_KEY")
    if AUTH_MODE == "oidc":
        if not OIDC_ISSUER:
            missing.append("OIDC_ISSUER")
        if not OIDC_CLIENT_ID:
            missing.append("OIDC_CLIENT_ID")
    if not DATABASE_URL:
        missing.append("DATABASE_URL")
    if missing:
        raise RuntimeError(f"Missing required production env vars: {', '.join(missing)}")
