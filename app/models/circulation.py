"""
Tầng Dữ liệu - Lưu thông & Nghiệp vụ mượn trả (Circulation):
- Loan: Giao dịch mượn sách (hỗ trợ gia hạn GV và ghi chú biên bản mất mạng).
- Reservation: Hàng đợi đặt giữ chỗ theo đầu sách.
- Fine: Khoản phạt tiền (SV) và ghi nhận điểm trừ rèn luyện (SV) / thi đua (GV).
- TransferRequest: Lệnh điều chuyển bản sách giữa các chi nhánh.
- ILLRequest: Yêu cầu mượn liên thư viện với đối tác ĐH ABC (CR-1).
"""
from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.clock import get_now
from app.database import Base


class Loan(Base):
    """Thực thể Khoản mượn sách tại quầy."""
    __tablename__ = "loans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=False, index=True)
    borrow_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    return_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=True)
    borrow_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    return_date = Column(Date, nullable=True)
    renew_count = Column(Integer, nullable=False, default=0)  # Số lần đã gia hạn (GV tối đa 1)
    status = Column(String(20), nullable=False, default="ON_LOAN", index=True)  # ON_LOAN / RETURNED
    return_note = Column(Text, nullable=True)  # Bắt buộc nhập số biên bản khi trả bù lúc mất mạng
    idempotency_key = Column(String(64), unique=True, nullable=True)  # Chống bấm đúp tạo trùng khoản mượn

    user = relationship("User", back_populates="loans")
    copy = relationship("Copy", back_populates="loans")
    fine = relationship("Fine", back_populates="loan", uselist=False)


class Reservation(Base):
    """
    Thực thể Đặt giữ chỗ trực tuyến theo đầu sách.
    Trạng thái: PENDING, PENDING_TRANSFER, READY_FOR_PICKUP, FULFILLED, EXPIRED, CANCELLED.
    """
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=True)
    pickup_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    status = Column(String(24), nullable=False, default="PENDING", index=True)
    created_at = Column(DateTime, nullable=False, default=get_now)
    ready_at = Column(DateTime, nullable=True)  # Thời điểm sách sẵn sàng nhận
    expires_at = Column(DateTime, nullable=True)  # Thời điểm hết hạn giữ (mặc định +3 ngày)

    user = relationship("User", back_populates="reservations")
    book = relationship("Book", back_populates="reservations")
    copy = relationship("Copy")


class Fine(Base):
    """
    Thực thể Khoản phạt và Ghi nhận vi phạm trả trễ.
    - Sinh viên: phạt tiền (2.000đ/ngày, trần 200.000đ) + trừ 5 điểm rèn luyện (REN_LUYEN).
    - Giảng viên: 0đ + ghi nhận vi phạm trừ 5 điểm thi đua (THI_DUA).
    """
    __tablename__ = "fines"

    id = Column(Integer, primary_key=True, autoincrement=True)
    loan_id = Column(Integer, ForeignKey("loans.id"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    late_days = Column(Integer, nullable=False, default=0)  # Số ngày mở cửa trễ hạn
    amount_vnd = Column(Integer, nullable=False, default=0)  # Tiền phạt số nguyên VND
    deducted_points = Column(Integer, nullable=False, default=0)
    point_type = Column(String(24), nullable=False)  # REN_LUYEN hoặc THI_DUA
    paid = Column(Boolean, nullable=False, default=False)
    paid_at = Column(DateTime, nullable=True)
    paid_by = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=get_now)

    loan = relationship("Loan", back_populates="fine")
    user = relationship("User", back_populates="fines")


class TransferRequest(Base):
    """
    Thực thể Lệnh điều chuyển bản sách giữa các chi nhánh.
    Trạng thái: IN_TRANSIT, RECEIVED, KEPT_AT_RETURN_BRANCH.
    """
    __tablename__ = "transfer_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=False, index=True)
    from_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    to_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    reason = Column(String(32), nullable=False)  # RESERVATION hoặc CROSS_BRANCH_RETURN
    status = Column(String(32), nullable=False, default="IN_TRANSIT", index=True)
    created_by = Column(String(32), nullable=False)
    confirmed_by = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=get_now)
    resolved_at = Column(DateTime, nullable=True)

    copy = relationship("Copy")


class ILLRequest(Base):
    """
    Thực thể Yêu cầu Mượn liên thư viện (CR-1) với đối tác ĐH ABC.
    Vòng đời: SUBMITTED -> APPROVED -> IN_TRANSIT -> RECEIVED_AT_BRANCH
              -> LOANED -> RETURNED -> SENT_BACK (hoặc REJECTED kèm lý do).
    """
    __tablename__ = "ill_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    partner_code = Column(String(16), ForeignKey("partner_libraries.code"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    book_title = Column(String(255), nullable=False)
    book_author = Column(String(255), nullable=False)
    isbn = Column(String(32), nullable=True)
    status = Column(String(32), nullable=False, default="SUBMITTED", index=True)
    reject_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=get_now)
    updated_at = Column(DateTime, nullable=False, default=get_now)

    user = relationship("User")
    partner = relationship("PartnerLibrary")
