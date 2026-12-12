"""
Điểm khởi chạy chính của ứng dụng FastAPI (Presentation Layer - Entry Point).
- Khởi tạo bảng CSDL khi ứng dụng khởi động.
- Cấu hình middleware chống cache trình duyệt (bảo vệ nút Back sau khi đăng xuất).
- Đăng ký bộ xử lý lỗi nghiệp vụ (BusinessError) và gắn toàn bộ các router.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.database import Base, engine
from app.deps import templates
from app.routers import admin, auth, catalog, circulation, reader
from app.services.exceptions import BusinessError


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Vòng đời ứng dụng: tự động tạo bảng CSDL nếu chưa tồn tại khi khởi động server."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Hệ thống Quản lý Thư viện Đa cơ sở - Nhóm Bốn Cuốn Sách",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def no_cache_for_dynamic_pages(request: Request, call_next):
    """
    Thêm header Cache-Control: no-store cho các trang động
    để khi người dùng bấm Đăng xuất rồi bấm nút Back trình duyệt sẽ không xem lại được dữ liệu cũ.
    """
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


@app.exception_handler(BusinessError)
async def business_error_handler(request: Request, exc: BusinessError):
    """
    Xử lý tập trung các ngoại lệ nghiệp vụ BusinessError:
    - Nếu lỗi 401 từ trình duyệt HTML thì chuyển hướng hiển thị trang đăng nhập.
    - Ngược lại trả về JSON kèm mã lỗi HTTP tương ứng.
    """
    if exc.status_code == 401 and "text/html" in request.headers.get("accept", ""):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"user": None, "error": exc.message},
            status_code=401,
        )
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


# Gắn các router theo từng nhóm chức năng
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(reader.router)
app.include_router(circulation.router)
app.include_router(admin.router)
