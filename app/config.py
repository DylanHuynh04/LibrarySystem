"""
File cấu hình trung tâm của ứng dụng (Chuẩn Production-Ready).
- Hỗ trợ cấu hình qua biến môi trường (12-Factor App).
- Mặc định SQLite cho phát triển, dễ dàng chuyển sang PostgreSQL qua DATABASE_URL.
- Quản lý cấu hình bảo mật phiên đăng nhập (TTL, Secure Cookie, khóa tạm thời chống brute-force).
"""
import os

# Môi trường chạy: 'development' hoặc 'production'
ENV: str = os.getenv("APP_ENV", "development").lower()
IS_PRODUCTION: bool = ENV == "production"

# Đường dẫn kết nối CSDL: mặc định SQLite, có thể đổi sang PostgreSQL
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./library.db")

# Khóa bí mật ký token phiên đăng nhập (BẮT BUỘC đặt biến môi trường SECRET_KEY khi lên production)
SECRET_KEY: str = os.getenv("SECRET_KEY", "bon-cuon-sach-dev-secret-key-change-in-prod")
if IS_PRODUCTION and SECRET_KEY == "bon-cuon-sach-dev-secret-key-change-in-prod":
    raise RuntimeError("Cấu hình bảo mật không hợp lệ: Vui lòng đặt biến môi trường SECRET_KEY cho môi trường production.")

# Cấu hình Cookie & Phiên đăng nhập
SESSION_TTL_SECONDS: int = int(os.getenv("SESSION_TTL_SECONDS", str(8 * 3600)))  # Mặc định 8 giờ
COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "true" if IS_PRODUCTION else "false").lower() == "true"

# Chống dò mật khẩu (Brute-force protection)
LOGIN_MAX_ATTEMPTS: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_LOCKOUT_SECONDS: int = int(os.getenv("LOGIN_LOCKOUT_SECONDS", "300"))  # Khóa 5 phút

# Múi giờ chuẩn của hệ thống (Việt Nam UTC+7)
TIMEZONE_NAME: str = "Asia/Ho_Chi_Minh"
