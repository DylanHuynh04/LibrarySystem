"""
Module khởi tạo kết nối CSDL SQLAlchemy (Tầng Data Access / Storage).
- Tạo engine kết nối tới SQLite hoặc PostgreSQL.
- Bật ràng buộc khóa ngoại (PRAGMA foreign_keys=ON) cho SQLite.
- Cung cấp SessionLocal và dependency get_db() cho FastAPI.
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

# SQLite cần check_same_thread=False để FastAPI xử lý nhiều request đồng thời trên các thread khác nhau
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# Khởi tạo SQLAlchemy Engine
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)

# Kích hoạt kiểm tra khóa ngoại cho SQLite (mặc định SQLite tắt tính năng này)
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        """Bật PRAGMA foreign_keys=ON mỗi khi mở kết nối SQLite mới."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

# Factory tạo phiên làm việc (Session) với CSDL
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

# Lớp cơ sở cho toàn bộ các ORM Model
Base = declarative_base()


def get_db():
    """
    Dependency của FastAPI: mở một phiên CSDL cho mỗi request
    và tự động đóng phiên sau khi xử lý xong (kể cả khi có lỗi).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
