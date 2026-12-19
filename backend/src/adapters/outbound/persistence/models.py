"""SQLAlchemy ORM models for LibrarySystem v2.0 (Core, Catalog, Circulation, E-books Lab 2, Notifications, AI PoLP)."""
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.persistence.database import Base


# ===================== CORE =====================
class BranchModel(Base):
    __tablename__ = "branches"
    code = Column(String(16), primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    area = Column(String(120), nullable=False)
    address = Column(String(255), nullable=False)
    phone = Column(String(32), nullable=False)
    opening_hours = Column(String(120), nullable=False)
    closed_weekday = Column(Integer, nullable=True)  # 0=Mon..6=Sun
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)


class PartnerLibraryModel(Base):
    __tablename__ = "partner_libraries"
    code = Column(String(16), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    address = Column(String(255), nullable=False)
    phone = Column(String(32), nullable=False)
    website_url = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String(20), nullable=False, default="ACTIVE")


class UserModel(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_code = Column(String(32), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(120), nullable=False)
    phone = Column(String(32), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, index=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=True)
    preferred_language = Column(String(8), nullable=False, default="vi")
    is_active = Column(Boolean, nullable=False, default=True)


class RefreshTokenModel(Base):
    __tablename__ = "refresh_tokens"
    id = Column(Integer, primary_key=True, autoincrement=True)
    jti = Column(String(64), unique=True, nullable=False, index=True)
    user_code = Column(String(32), ForeignKey("users.user_code"), nullable=False, index=True)
    token_hash = Column(String(128), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)


class PolicyModel(Base):
    __tablename__ = "policies"
    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    value = Column(String(128), nullable=False)
    description = Column(String(255), nullable=False)
    description_en = Column(String(255), nullable=True)
    updated_at = Column(DateTime, nullable=False, default=default_clock.now)


class HolidayModel(Base):
    __tablename__ = "holidays"
    id = Column(Integer, primary_key=True, autoincrement=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False, index=True)
    holiday_date = Column(Date, nullable=False, index=True)
    reason = Column(String(200), nullable=False)
    __table_args__ = (UniqueConstraint("branch_code", "holiday_date", name="uq_branch_holiday"),)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_code = Column(String(32), nullable=False, index=True)
    action = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False)
    before_state = Column(Text, nullable=True)
    after_state = Column(Text, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now, index=True)


# ===================== CATALOG =====================
class BookModel(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True, autoincrement=True)
    isbn = Column(String(32), unique=True, nullable=False)
    isbn_norm = Column(String(32), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    title_norm = Column(String(255), nullable=False, index=True)
    author = Column(String(255), nullable=False)
    author_norm = Column(String(255), nullable=False, index=True)
    publisher = Column(String(150), nullable=True)
    publish_year = Column(Integer, nullable=True)
    category = Column(String(100), nullable=True, index=True)
    summary = Column(Text, nullable=True)
    cover_url = Column(String(255), nullable=True)
    copies = relationship("CopyModel", back_populates="book")
    __table_args__ = (Index("ix_books_search_norm", "title_norm", "author_norm"),)


class CopyModel(Base):
    __tablename__ = "copies"
    id = Column(Integer, primary_key=True, autoincrement=True)
    barcode = Column(String(32), unique=True, nullable=False, index=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="AVAILABLE", index=True)
    shelf_location = Column(String(64), nullable=True)
    book = relationship("BookModel", back_populates="copies")
    branch = relationship("BranchModel")


# ===================== CIRCULATION =====================
class LoanModel(Base):
    __tablename__ = "loans"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=False, index=True)
    borrow_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    return_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=True)
    borrow_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    return_date = Column(Date, nullable=True)
    renew_count = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="ON_LOAN", index=True)
    return_note = Column(Text, nullable=True)
    idempotency_key = Column(String(64), unique=True, nullable=True)
    borrowed_at_hour = Column(Integer, nullable=True)
    user = relationship("UserModel")
    copy = relationship("CopyModel")
    fine = relationship("FineModel", back_populates="loan", uselist=False)


class ReservationModel(Base):
    __tablename__ = "reservations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=True)
    pickup_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    status = Column(String(24), nullable=False, default="PENDING", index=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)
    ready_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    user = relationship("UserModel")
    book = relationship("BookModel")
    copy = relationship("CopyModel")


class FineModel(Base):
    __tablename__ = "fines"
    id = Column(Integer, primary_key=True, autoincrement=True)
    loan_id = Column(Integer, ForeignKey("loans.id"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    late_days = Column(Integer, nullable=False, default=0)
    amount_vnd = Column(Integer, nullable=False, default=0)
    deducted_points = Column(Integer, nullable=False, default=0)
    point_type = Column(String(24), nullable=False)
    paid = Column(Boolean, nullable=False, default=False)
    paid_at = Column(DateTime, nullable=True)
    paid_by = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)
    loan = relationship("LoanModel", back_populates="fine")
    user = relationship("UserModel")


class TransferRequestModel(Base):
    __tablename__ = "transfer_requests"
    id = Column(Integer, primary_key=True, autoincrement=True)
    copy_id = Column(Integer, ForeignKey("copies.id"), nullable=False, index=True)
    from_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    to_branch_code = Column(String(16), ForeignKey("branches.code"), nullable=False)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    reason = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="IN_TRANSIT", index=True)
    created_by = Column(String(32), nullable=False)
    confirmed_by = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)
    resolved_at = Column(DateTime, nullable=True)
    copy = relationship("CopyModel")


class ILLRequestModel(Base):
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
    created_at = Column(DateTime, nullable=False, default=default_clock.now)
    updated_at = Column(DateTime, nullable=False, default=default_clock.now)
    user = relationship("UserModel")
    partner = relationship("PartnerLibraryModel")


# ===================== E-BOOKS (LAB 2) =====================
class EbookModel(Base):
    __tablename__ = "ebooks"
    id = Column(Integer, primary_key=True, autoincrement=True)
    isbn = Column(String(32), unique=True, nullable=False)
    title = Column(String(255), nullable=False)
    title_norm = Column(String(255), nullable=False, index=True)
    author = Column(String(255), nullable=False)
    author_norm = Column(String(255), nullable=False, index=True)
    publisher = Column(String(150), nullable=True)
    publish_year = Column(Integer, nullable=True)
    category = Column(String(100), nullable=True, index=True)
    format = Column(String(16), nullable=False, default="HTML")  # PDF | EPUB | HTML
    summary = Column(Text, nullable=True)
    object_key = Column(String(255), nullable=False)
    total_licenses = Column(Integer, nullable=False, default=2)
    available_licenses = Column(Integer, nullable=False, default=2)
    source_partner_code = Column(String(16), ForeignKey("partner_libraries.code"), nullable=True)


class EbookLoanModel(Base):
    __tablename__ = "ebook_loans"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ebook_id = Column(Integer, ForeignKey("ebooks.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    borrowed_at = Column(DateTime, nullable=False)
    due_at = Column(DateTime, nullable=False, index=True)
    returned_at = Column(DateTime, nullable=True)
    renew_count = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="ACTIVE", index=True)
    ebook = relationship("EbookModel")
    user = relationship("UserModel")


class EbookHoldModel(Base):
    __tablename__ = "ebook_holds"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ebook_id = Column(Integer, ForeignKey("ebooks.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="WAITING", index=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)
    ready_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    ebook = relationship("EbookModel")
    user = relationship("UserModel")


class PartnerSyncLogModel(Base):
    __tablename__ = "partner_sync_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    partner_code = Column(String(16), ForeignKey("partner_libraries.code"), nullable=False, index=True)
    status = Column(String(24), nullable=False)  # OK | CIRCUIT_OPEN | DISCREPANCY
    message = Column(Text, nullable=False)
    details_json = Column(Text, nullable=True)
    synced_at = Column(DateTime, nullable=False, default=default_clock.now)


# ===================== NOTIFICATIONS (OUTBOX) =====================
class NotificationModel(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_code = Column(String(32), ForeignKey("users.user_code"), nullable=False, index=True)
    channel = Column(String(16), nullable=False, default="IN_APP")
    event_type = Column(String(64), nullable=False)
    title_vi = Column(String(200), nullable=False)
    title_en = Column(String(200), nullable=False)
    body_vi = Column(Text, nullable=False)
    body_en = Column(Text, nullable=False)
    payload_json = Column(Text, nullable=True)
    is_read = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)


class NotificationPreferenceModel(Base):
    __tablename__ = "notification_preferences"
    user_code = Column(String(32), ForeignKey("users.user_code"), primary_key=True)
    in_app_enabled = Column(Boolean, nullable=False, default=True)
    email_enabled = Column(Boolean, nullable=False, default=True)
    sms_enabled = Column(Boolean, nullable=False, default=False)
    remind_due_days_before = Column(Integer, nullable=False, default=3)


class NotificationOutboxModel(Base):
    __tablename__ = "notification_outbox"
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel = Column(String(16), nullable=False)
    recipient_code = Column(String(32), nullable=False)
    title_vi = Column(String(200), nullable=False)
    title_en = Column(String(200), nullable=False)
    body_vi = Column(Text, nullable=False)
    body_en = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="SENT")  # PENDING | SENT | DEAD_LETTER
    retry_count = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=default_clock.now)


# ===================== AI PoLP PUBLIC KNOWLEDGE =====================
class PublicKnowledgeChunkModel(Base):
    """Public-only RAG knowledge chunks readable by the PoLP AI Assistant."""
    __tablename__ = "public_knowledge_chunks"
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(String(128), unique=True, nullable=False, index=True)
    source_type = Column(String(32), nullable=False)  # README | HELP_GUIDE | POLICY | BOOK_PUBLIC | EBOOK_PUBLIC
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    content_norm = Column(Text, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=default_clock.now)
