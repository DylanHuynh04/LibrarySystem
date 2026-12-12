"""
File cấu hình trung tâm của ứng dụng.
- Quản lý chuỗi kết nối CSDL (mặc định SQLite, dễ dàng đổi sang PostgreSQL qua biến môi trường DATABASE_URL).
- Quản lý khóa bí mật ký cookie phiên đăng nhập và múi giờ chuẩn Việt Nam.
"""
import os

# Đường dẫn kết nối CSDL: mặc định dùng file SQLite cục bộ, có thể ghi đè để dùng PostgreSQL
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./library.db")

# Khóa bí mật dùng để ký HMAC cho cookie phiên đăng nhập (nên đặt qua biến môi trường khi deploy)
SECRET_KEY: str = os.getenv("SECRET_KEY", "bon-cuon-sach-library-secret-key-2026")

# Múi giờ chuẩn của hệ thống (Việt Nam UTC+7)
TIMEZONE_NAME: str = "Asia/Ho_Chi_Minh"
