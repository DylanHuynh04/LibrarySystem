"""
Điểm khởi chạy chính của ứng dụng FastAPI (Chuẩn Production-Ready).
- Khởi tạo bảng CSDL, cấu hình logging chuẩn.
- Thêm các HTTP Security Headers (no-store, nosniff, X-Frame-Options: DENY, Referrer-Policy).
- Cung cấp endpoint /health kiểm tra kết nối CSDL cho hệ thống giám sát / Docker / Load Balancer.
- Xử lý tập trung BusinessError và lỗi 500 an toàn (không lộ stack trace ra ngoài).
"""
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.routers import admin, auth, catalog, circulation, reader
from app.services.exceptions import BusinessError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("library_system")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Vòng đời ứng dụng: tự động tạo bảng CSDL nếu chưa tồn tại khi khởi động server."""
    Base.metadata.create_all(bind=engine)
    logger.info("Hệ thống Thư viện đã khởi động.")
    yield
    logger.info("Hệ thống Thư viện đã dừng.")


app = FastAPI(
    title="Hệ thống Quản lý Thư viện Đa cơ sở - Nhóm Bốn Cuốn Sách",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_and_cache_headers(request: Request, call_next):
    """
    Gắn các HTTP Security Headers chuẩn production và chống cache trình duyệt
    để bảo vệ dữ liệu cá nhân khi người dùng bấm nút Back sau khi đăng xuất.
    """
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(BusinessError)
async def business_error_handler(request: Request, exc: BusinessError):
    """
    Xử lý tập trung BusinessError:
    - Nếu là lỗi 401 từ trình duyệt HTML -> chuyển hướng sang /login?next=...
    - Ngược lại trả về JSON chuẩn REST kèm thông báo tiếng Việt.
    """
    accept = request.headers.get("accept", "")
    if exc.status_code == 401 and exc.redirect_url and "text/html" in accept:
        return RedirectResponse(url=exc.redirect_url, status_code=303)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Chặn rò rỉ stack trace ra ngoài khi có lỗi không mong muốn ở môi trường production."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Đã xảy ra lỗi hệ thống nội bộ. Vui lòng thử lại sau."},
    )


@app.get("/health", tags=["system"])
def health_check(db: Session = Depends(get_db)):
    """Endpoint kiểm tra sức khỏe ứng dụng và kết nối CSDL."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(reader.router)
app.include_router(circulation.router)
app.include_router(admin.router)
