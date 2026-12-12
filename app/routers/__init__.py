"""
Gói Routers (Tầng Presentation Layer): xuất toàn bộ các router của FastAPI.
"""
from app.routers import admin, auth, catalog, circulation, reader

__all__ = ["admin", "auth", "catalog", "circulation", "reader"]
