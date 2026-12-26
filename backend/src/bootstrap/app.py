"""FastAPI v2.0 Composition Root (Hexagonal Bootstrap)."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.src.adapters.inbound.http.routers import api_v1
from backend.src.adapters.outbound.partner_db import seed_partner_db
from backend.src.adapters.outbound.persistence.database import Base, engine, get_db
from backend.src.adapters.outbound.persistence.views import ensure_public_views
from backend.src.bootstrap.config import BASE_DIR, CORS_ORIGINS, ENV
from backend.src.domain.exceptions import DomainError

FRONTEND_DIST_DIR: Path = BASE_DIR / "frontend" / "dist"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("library_v2")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_public_views(engine)
    seed_partner_db()
    logger.info("LibrarySystem v2.0 Hexagonal API started (env=%s)", ENV)
    yield
    logger.info("LibrarySystem v2.0 Hexagonal API stopped.")


app = FastAPI(
    title="LibrarySystem v2.0 — Hexagonal API (Nhóm Bốn Cuốn Sách)",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    lang = request.headers.get("accept-language", "vi")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error_code": exc.error_code,
            "detail": exc.localized_message(lang),
            "message_vi": exc.message_vi,
            "message_en": exc.message_en,
            "params": exc.params,
        },
    )


@app.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "version": "2.0.0", "database": "connected", "architecture": "hexagonal"}


@app.get("/health/live", tags=["health"])
def health_live():
    return {"status": "ok", "service": "library-system-v2"}


@app.get("/health/ready", tags=["health"])
def health_ready(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected", "architecture": "hexagonal"}


app.include_router(api_v1.router)


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend_spa(full_path: str):
    """Serve built React v2.0 SPA assets from frontend/dist with client-side router fallback."""
    if not FRONTEND_DIST_DIR.exists():
        return JSONResponse(
            status_code=404,
            content={"detail": "Frontend build not found. Run 'npm run build' in frontend/ or open Vite dev server."},
        )

    dist_root = FRONTEND_DIST_DIR.resolve()
    if full_path:
        candidate = (dist_root / full_path).resolve()
        if candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(candidate)

    index_file = dist_root / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "frontend/dist/index.html not found."})
