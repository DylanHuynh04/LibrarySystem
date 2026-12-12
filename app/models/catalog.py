"""
Tầng Dữ liệu - Danh mục sách (Catalog):
- Book: Đầu sách dùng chung cho cả 3 chi nhánh, có cột chuẩn hóa không dấu để tìm kiếm < 1 giây.
- Copy: Bản sách vật lý có mã vạch duy nhất (vd CN10-0001), thuộc đúng 1 chi nhánh.
"""
from sqlalchemy import Column, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base


class Book(Base):
    """Thực thể Đầu sách (thông tin thư mục dùng chung cho toàn hệ thống)."""
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, autoincrement=True)
    isbn = Column(String(32), unique=True, nullable=False)
    isbn_norm = Column(String(32), nullable=False, index=True)  # ISBN bỏ dấu gạch ngang để tìm nhanh
    title = Column(String(255), nullable=False)
    title_norm = Column(String(255), nullable=False, index=True)  # Tên sách không dấu, chữ thường
    author = Column(String(255), nullable=False)
    author_norm = Column(String(255), nullable=False, index=True)  # Tác giả không dấu, chữ thường
    publisher = Column(String(150), nullable=True)
    publish_year = Column(Integer, nullable=True)
    category = Column(String(100), nullable=True)
    cover_url = Column(String(255), nullable=True)

    copies = relationship("Copy", back_populates="book", cascade="all, delete-orphan")
    reservations = relationship("Reservation", back_populates="book")

    __table_args__ = (
        # Chỉ mục kết hợp giúp truy vấn tìm kiếm tên sách + tác giả đạt < 1 giây
        Index("ix_books_search_norm", "title_norm", "author_norm"),
    )


class Copy(Base):
    """
    Thực thể Bản sách vật lý (Copy).
    Mỗi bản có mã vạch duy nhất (vd: CN10-0001), thuộc đúng 1 chi nhánh.
    5 trạng thái hợp lệ: AVAILABLE, HELD, ON_LOAN, IN_TRANSIT, LOST.
    """
    __tablename__ = "copies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    barcode = Column(String(32), unique=True, nullable=False, index=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="AVAILABLE", index=True)
    shelf_location = Column(String(64), nullable=True)

    book = relationship("Book", back_populates="copies")
    branch = relationship("Branch", back_populates="copies")
    loans = relationship("Loan", back_populates="copy")
