"""
Tầng Dữ liệu - Các thực thể lõi của hệ thống:
- Branch: 3 chi nhánh thư viện (CN10, CN03, CNNB).
- PartnerLibrary: Thư viện đối tác ngoài trường (ĐH ABC).
- User: Tài khoản trường (SV, GV, Thủ thư, Quản lý kho, Kế toán, Admin).
- Policy: Bảng cấu hình chính sách động (không hard-code trong code).
- Holiday: Lịch nghỉ / đóng cửa riêng theo từng chi nhánh.
- AuditLog: Nhật ký kiểm toán bất biến ghi nhận mọi thao tác nghiệp vụ.
"""
from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.clock import get_now
from app.database import Base


class Branch(Base):
    """Thực thể Chi nhánh thư viện (CN10, CN03, CNNB)."""
    __tablename__ = "branches"

    code = Column(String(16), primary_key=True, index=True)  # Mã chi nhánh duy nhất
    name = Column(String(120), nullable=False)  # Tên chi nhánh
    area = Column(String(120), nullable=False)  # Khu vực (Quận/Huyện)
    address = Column(String(255), nullable=False)  # Địa chỉ hiển thị & bản đồ
    phone = Column(String(32), nullable=False)  # Số điện thoại liên hệ
    opening_hours = Column(String(120), nullable=False)  # Giờ mở cửa hiển thị
    # Thứ đóng cửa hàng tuần (0=Thứ 2 .. 6=Chủ nhật); None nếu mở cả tuần trừ ngày lễ
    closed_weekday = Column(Integer, nullable=True)
    latitude = Column(Float, nullable=False)  # Vĩ độ bản đồ Leaflet / Google Maps
    longitude = Column(Float, nullable=False)  # Kinh độ bản đồ Leaflet / Google Maps

    copies = relationship("Copy", back_populates="branch")
    holidays = relationship("Holiday", back_populates="branch", cascade="all, delete-orphan")


class PartnerLibrary(Base):
    """Thực thể Thư viện đối tác ngoài trường (ví dụ: Thư viện Đại học ABC)."""
    __tablename__ = "partner_libraries"

    code = Column(String(16), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    address = Column(String(255), nullable=False)
    phone = Column(String(32), nullable=False)
    website_url = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    # Trạng thái liên kết: ACTIVE (Hoạt động) hoặc PAUSED (Tạm dừng - chặn tạo ILL mới)
    status = Column(String(20), nullable=False, default="ACTIVE")


class User(Base):
    """Thực thể Người dùng đăng nhập bằng mã SV/GV/Nhân sự của trường."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_code = Column(String(32), unique=True, nullable=False, index=True)  # Mã SV01, GV01, TT10, ADMIN...
    full_name = Column(String(120), nullable=False)
    email = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    # Vai trò: STUDENT, LECTURER, LIBRARIAN, INVENTORY, ACCOUNTANT, ADMIN
    role = Column(String(32), nullable=False, index=True)
    # Chi nhánh phụ trách (chỉ áp dụng cho LIBRARIAN để kiểm tra phân quyền ở API)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    loans = relationship("Loan", back_populates="user")
    reservations = relationship("Reservation", back_populates="user")
    fines = relationship("Fine", back_populates="user")


class Policy(Base):
    """Bảng lưu trữ chính sách động (thời hạn, hạn mức, mức phạt, trần phạt, công tắc CR-2)."""
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    value = Column(String(128), nullable=False)
    description = Column(String(255), nullable=False)
    updated_at = Column(DateTime, nullable=False, default=get_now)


class Holiday(Base):
    """Bảng ngày nghỉ / ngày lễ cấu hình riêng theo từng chi nhánh (không tính vào ngày trễ)."""
    __tablename__ = "holidays"
    __table_args__ = (UniqueConstraint("branch_code", "holiday_date", name="uq_branch_holiday"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False, index=True)
    holiday_date = Column(Date, nullable=False, index=True)
    reason = Column(String(200), nullable=False)

    branch = relationship("Branch", back_populates="holidays")


class AuditLog(Base):
    """Bảng nhật ký kiểm toán bất biến ghi lại mọi thao tác mượn/trả/phạt/chuyển/đổi chính sách."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_code = Column(String(32), nullable=False, index=True)  # Mã người thực hiện thao tác
    action = Column(String(64), nullable=False, index=True)  # Tên hành động (CHECKOUT, RETURN, ...)
    entity_type = Column(String(64), nullable=False)  # Loại đối tượng bị tác động
    entity_id = Column(String(64), nullable=False)  # Định danh đối tượng
    before_state = Column(Text, nullable=True)  # Trạng thái trước (JSON)
    after_state = Column(Text, nullable=True)  # Trạng thái sau (JSON)
    note = Column(Text, nullable=True)  # Ghi chú bổ sung (vd: số biên bản)
    created_at = Column(DateTime, nullable=False, default=get_now, index=True)
