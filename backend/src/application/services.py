"""
Application Services (Use Cases) orchestrating pure domain rules & outbound ports.
All RBAC + Branch-Scoped ABAC, COR-1..COR-5 fixes, Lab 2 E-book rules, Outbox notifications,
Analytics/Forecast, and PoLP AI Assistant enforcement live here.
"""
import json
import secrets
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, or_, text
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.src.adapters.outbound.ai import (
    LocalHybridSearchAdapter,
    PoLPReadOnlyAIAssistantAdapter,
)
from backend.src.adapters.outbound.auth import LocalAndOIDCAuthAdapter
from backend.src.adapters.outbound.cache import InMemoryRateLimiterAdapter
from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.notifications import MultiChannelNotificationAdapter
from backend.src.adapters.outbound.partner import ABCPartnerAdapter
from backend.src.adapters.outbound.persistence.ai_readonly import ai_readonly_repo
from backend.src.adapters.outbound.persistence.models import (
    AuditLogModel,
    BookModel,
    BranchModel,
    CopyModel,
    EbookHoldModel,
    EbookLoanModel,
    EbookModel,
    FineModel,
    HolidayModel,
    ILLRequestModel,
    LoanModel,
    NotificationModel,
    NotificationPreferenceModel,
    PartnerLibraryModel,
    PartnerSyncLogModel,
    PolicyModel,
    PublicKnowledgeChunkModel,
    RefreshTokenModel,
    ReservationModel,
    TransferRequestModel,
    UserModel,
)
from backend.src.adapters.outbound.storage import LocalObjectStorageAdapter
from backend.src.bootstrap.config import (
    AI_DAILY_QUOTA_PER_USER,
    AUTH_MODE,
    LOGIN_LOCKOUT_SECONDS,
    LOGIN_MAX_ATTEMPTS,
    SECRET_KEY,
)
from backend.src.domain.entities import PolicyConfig
from backend.src.domain.enums import (
    ACTIVE_EBOOK_HOLD_STATUSES,
    ACTIVE_HOLD_STATUSES,
    CopyStatus,
    EbookHoldStatus,
    EbookLoanStatus,
    HoldStatus,
    LoanStatus,
    PartnerStatus,
    READER_ROLES,
    Role,
    TransferReason,
    TransferStatus,
    WAITING_HOLD_STATUSES,
)
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.analytics import (
    build_prescriptive_recommendations,
    weighted_moving_average_forecast,
)
from backend.src.domain.rules.citations import build_citations
from backend.src.domain.rules.due_date import add_months, shift_to_next_open_day
from backend.src.domain.rules.ebook_license_rule import (
    compute_ebook_due_at,
    compute_ebook_hold_expires_at,
    get_ebook_loan_limits,
)
from backend.src.domain.rules.fine_calculator import calculate_fine
from backend.src.domain.rules.hold_queue import sort_hold_queue
from backend.src.domain.rules.security import (
    generate_dynamic_qr_token,
    verify_dynamic_qr_token,
)
from backend.src.domain.rules.state_machines import can_mark_lost, can_transition_ill
from backend.src.domain.rules.text_norm import normalize_isbn, normalize_text

# Shared port instances (composition root)
auth_adapter = LocalAndOIDCAuthAdapter()
rate_limiter = InMemoryRateLimiterAdapter()
storage_adapter = LocalObjectStorageAdapter()
partner_adapter = ABCPartnerAdapter()
search_adapter = LocalHybridSearchAdapter()
llm_adapter = PoLPReadOnlyAIAssistantAdapter()
clock = default_clock

_DUMMY_HASH = auth_adapter.hash_password("dummy-timing-guard-v2")

DEFAULT_POLICIES: Dict[str, tuple[str, str, str]] = {
    "student_loan_months": ("1", "Thời hạn mượn của Sinh viên (tháng)", "Student loan duration (months)"),
    "student_max_books": ("4", "Số sách giấy tối đa Sinh viên mượn cùng lúc", "Student max concurrent print loans"),
    "student_max_renewals": ("0", "Số lần gia hạn tối đa của Sinh viên", "Student max renewals"),
    "student_fine_per_day": ("2000", "Tiền phạt trễ hạn của Sinh viên (VND/ngày/cuốn)", "Student overdue fine (VND/open day/copy)"),
    "student_fine_cap": ("200000", "Mức trần tiền phạt của Sinh viên (VND/cuốn)", "Student fine cap (VND/copy)"),
    "student_deduct_points": ("5", "Số điểm rèn luyện trừ khi SV trả trễ", "Student conduct points deducted when overdue"),
    "lecturer_loan_months": ("4", "Thời hạn mượn của Giảng viên (tháng / 1 học kỳ)", "Lecturer loan duration (months / semester)"),
    "lecturer_max_books": ("20", "Số sách giấy tối đa Giảng viên mượn cùng lúc", "Lecturer max concurrent print loans"),
    "lecturer_max_renewals": ("1", "Số lần gia hạn tối đa của Giảng viên", "Lecturer max renewals"),
    "lecturer_fine_per_day": ("0", "Tiền phạt trễ hạn của Giảng viên (VND/ngày)", "Lecturer overdue fine (VND/day)"),
    "lecturer_fine_cap": ("0", "Mức trần tiền phạt của Giảng viên (VND)", "Lecturer fine cap (VND)"),
    "lecturer_deduct_points": ("5", "Số điểm thi đua trừ khi GV trả trễ", "Lecturer merit points deducted when overdue"),
    "hold_expiry_days": ("3", "Số ngày giữ sách khi sẵn sàng nhận", "Hold pickup expiry (days)"),
    "lecturer_priority_enabled": ("false", "CR-2: Bật/tắt ưu tiên Giảng viên trong hàng đợi giữ chỗ", "CR-2: Enable lecturer priority in hold queue"),
    "ebook_student_loan_days": ("7", "Lab 2: Thời hạn mượn e-book của SV (ngày, 24/7)", "Lab 2: Student e-book loan duration (days, 24/7)"),
    "ebook_student_max_loans": ("3", "Lab 2: Số e-book SV mượn đồng thời", "Lab 2: Student max concurrent e-books"),
    "ebook_student_max_renewals": ("1", "Lab 2: Số lần gia hạn e-book của SV", "Lab 2: Student max e-book renewals"),
    "ebook_lecturer_loan_days": ("14", "Lab 2: Thời hạn mượn e-book của GV (ngày, 24/7)", "Lab 2: Lecturer e-book loan duration (days, 24/7)"),
    "ebook_lecturer_max_loans": ("10", "Lab 2: Số e-book GV mượn đồng thời", "Lab 2: Lecturer max concurrent e-books"),
    "ebook_lecturer_max_renewals": ("2", "Lab 2: Số lần gia hạn e-book của GV", "Lab 2: Lecturer max e-book renewals"),
    "ebook_hold_hours": ("24", "Lab 2: Thời gian giữ license cho đầu hàng đợi e-book (giờ)", "Lab 2: E-book hold window (hours)"),
}


def log_audit(
    db: Session,
    actor_code: str,
    action: str,
    entity_type: str,
    entity_id: Any,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    note: Optional[str] = None,
) -> None:
    db.add(
        AuditLogModel(
            actor_code=actor_code,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            before_state=json.dumps(before_state, ensure_ascii=False) if before_state is not None else None,
            after_state=json.dumps(after_state, ensure_ascii=False) if after_state is not None else None,
            note=note,
            created_at=clock.now(),
        )
    )


def get_policy_config(db: Session) -> PolicyConfig:
    rows = {p.key: p.value for p in db.query(PolicyModel).all()}

    def _int(key: str) -> int:
        return int(rows.get(key, DEFAULT_POLICIES[key][0]))

    def _bool(key: str) -> bool:
        return rows.get(key, DEFAULT_POLICIES[key][0]).strip().lower() in ("true", "1", "yes", "on")

    return PolicyConfig(
        student_loan_months=_int("student_loan_months"),
        student_max_books=_int("student_max_books"),
        student_max_renewals=_int("student_max_renewals"),
        student_fine_per_day=_int("student_fine_per_day"),
        student_fine_cap=_int("student_fine_cap"),
        student_deduct_points=_int("student_deduct_points"),
        lecturer_loan_months=_int("lecturer_loan_months"),
        lecturer_max_books=_int("lecturer_max_books"),
        lecturer_max_renewals=_int("lecturer_max_renewals"),
        lecturer_fine_per_day=_int("lecturer_fine_per_day"),
        lecturer_fine_cap=_int("lecturer_fine_cap"),
        lecturer_deduct_points=_int("lecturer_deduct_points"),
        hold_expiry_days=_int("hold_expiry_days"),
        lecturer_priority_enabled=_bool("lecturer_priority_enabled"),
        ebook_student_loan_days=_int("ebook_student_loan_days"),
        ebook_student_max_loans=_int("ebook_student_max_loans"),
        ebook_student_max_renewals=_int("ebook_student_max_renewals"),
        ebook_lecturer_loan_days=_int("ebook_lecturer_loan_days"),
        ebook_lecturer_max_loans=_int("ebook_lecturer_max_loans"),
        ebook_lecturer_max_renewals=_int("ebook_lecturer_max_renewals"),
        ebook_hold_hours=_int("ebook_hold_hours"),
    )


def _branch_is_closed_fn(db: Session, branch_code: str):
    holidays = {
        r[0]
        for r in db.query(HolidayModel.holiday_date).filter(HolidayModel.branch_code == branch_code).all()
    }
    branch = db.query(BranchModel).filter(BranchModel.code == branch_code).first()
    closed_weekday = branch.closed_weekday if branch else None

    def _is_closed(d: date) -> bool:
        if d in holidays:
            return True
        if closed_weekday is not None and d.weekday() == closed_weekday:
            return True
        return False

    return _is_closed


def _serialize_user(user: UserModel) -> Dict[str, Any]:
    return {
        "id": user.id,
        "user_code": user.user_code,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "branch_code": user.branch_code,
        "preferred_language": user.preferred_language,
        "is_active": user.is_active,
    }


def _serialize_copy(c: CopyModel) -> Dict[str, Any]:
    return {
        "id": c.id,
        "barcode": c.barcode,
        "book_id": c.book_id,
        "branch_code": c.branch_code,
        "status": c.status,
        "shelf_location": c.shelf_location,
        "book_title": c.book.title if c.book else None,
        "book_author": c.book.author if c.book else None,
        "isbn": c.book.isbn if c.book else None,
    }


# ===================== AUTH USE CASES =====================
def login_user(db: Session, user_code: str, password: str, client_ip: str = "unknown") -> Dict[str, Any]:
    code = (user_code or "").strip().upper()
    if not code or not password:
        raise DomainError("AUTH_MISSING_CREDENTIALS", "Vui lòng nhập đầy đủ mã đăng nhập và mật khẩu.", 400, "Please enter both user code and password.")

    lock_key = f"{code}:{client_ip}"
    if rate_limiter.is_locked(lock_key, LOGIN_MAX_ATTEMPTS, LOGIN_LOCKOUT_SECONDS):
        mins = max(1, LOGIN_LOCKOUT_SECONDS // 60)
        raise DomainError(
            "AUTH_LOCKED_OUT",
            f"Tài khoản tạm thời bị khóa {mins} phút do nhập sai nhiều lần.",
            429,
            f"Account temporarily locked for {mins} minutes due to repeated failed attempts.",
        )

    user = db.query(UserModel).filter(UserModel.user_code == code).first()
    stored_hash = user.password_hash if user else _DUMMY_HASH
    ok = auth_adapter.verify_password(password, stored_hash)

    if not user or not user.is_active or not ok:
        rate_limiter.record_failure(lock_key, LOGIN_LOCKOUT_SECONDS)
        log_audit(db, code, "LOGIN_FAILED", "User", code, note=f"IP: {client_ip}")
        db.commit()
        raise DomainError("AUTH_INVALID_CREDENTIALS", "Mã đăng nhập hoặc mật khẩu không đúng.", 401, "Invalid user code or password.")

    rate_limiter.clear(lock_key)
    access_token = auth_adapter.create_access_token(user.user_code, user.role, user.branch_code)
    raw_refresh, token_hash, ttl = auth_adapter.create_refresh_token(user.user_code)
    jti = raw_refresh.split(".", 1)[0]
    db.add(
        RefreshTokenModel(
            jti=jti,
            user_code=user.user_code,
            token_hash=token_hash,
            expires_at=clock.now() + timedelta(seconds=ttl),
            revoked=False,
        )
    )
    log_audit(db, user.user_code, "LOGIN_SUCCESS", "User", user.user_code, note=f"IP: {client_ip}")
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


def refresh_session(db: Session, raw_refresh: str) -> Dict[str, Any]:
    if not raw_refresh or "." not in raw_refresh:
        raise DomainError("AUTH_INVALID_REFRESH", "Phiên làm mới không hợp lệ.", 401, "Invalid refresh token.")
    jti = raw_refresh.split(".", 1)[0]
    row = db.query(RefreshTokenModel).filter(RefreshTokenModel.jti == jti).first()
    if not row or row.revoked or row.expires_at < clock.now():
        raise DomainError("AUTH_REFRESH_EXPIRED", "Phiên đăng nhập đã hết hạn.", 401, "Refresh session expired.")
    if row.token_hash != auth_adapter.hash_refresh_token(raw_refresh):
        raise DomainError("AUTH_INVALID_REFRESH", "Phiên làm mới không hợp lệ.", 401, "Invalid refresh token.")

    user = db.query(UserModel).filter(UserModel.user_code == row.user_code, UserModel.is_active == True).first()
    if not user:
        raise DomainError("AUTH_USER_INACTIVE", "Tài khoản không khả dụng.", 401, "User account is inactive.")

    # Refresh token rotation
    row.revoked = True
    new_raw, new_hash, ttl = auth_adapter.create_refresh_token(user.user_code)
    new_jti = new_raw.split(".", 1)[0]
    db.add(
        RefreshTokenModel(
            jti=new_jti,
            user_code=user.user_code,
            token_hash=new_hash,
            expires_at=clock.now() + timedelta(seconds=ttl),
            revoked=False,
        )
    )
    access_token = auth_adapter.create_access_token(user.user_code, user.role, user.branch_code)
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": new_raw,
        "user": _serialize_user(user),
    }


def revoke_refresh_token(db: Session, raw_refresh: Optional[str], actor_code: Optional[str] = None) -> None:
    if raw_refresh and "." in raw_refresh:
        jti = raw_refresh.split(".", 1)[0]
        row = db.query(RefreshTokenModel).filter(RefreshTokenModel.jti == jti).first()
        if row:
            row.revoked = True
    if actor_code:
        log_audit(db, actor_code, "LOGOUT", "User", actor_code)
    db.commit()


def change_password(db: Session, user: UserModel, old_password: str, new_password: str) -> None:
    if not auth_adapter.verify_password(old_password or "", user.password_hash):
        raise DomainError("AUTH_OLD_PASSWORD_WRONG", "Mật khẩu hiện tại không đúng.", 400, "Current password is incorrect.")
    if not new_password or len(new_password) < 6:
        raise DomainError("AUTH_PASSWORD_TOO_SHORT", "Mật khẩu mới phải có ít nhất 6 ký tự.", 400, "New password must be at least 6 characters.")
    if new_password == old_password:
        raise DomainError("AUTH_PASSWORD_SAME", "Mật khẩu mới phải khác mật khẩu hiện tại.", 400, "New password must differ from current password.")
    user.password_hash = auth_adapter.hash_password(new_password)
    log_audit(db, user.user_code, "CHANGE_PASSWORD", "User", user.user_code)
    db.commit()


def get_dynamic_qr_card(user: UserModel) -> Dict[str, Any]:
    return generate_dynamic_qr_token(user.user_code, SECRET_KEY, window_seconds=60)


def verify_qr_card(token: str) -> Dict[str, Any]:
    user_code = verify_dynamic_qr_token(token, SECRET_KEY, window_seconds=60)
    if not user_code:
        raise DomainError("QR_TOKEN_EXPIRED", "Mã QR thẻ bạn đọc đã hết hạn hoặc không hợp lệ.", 400, "Dynamic reader QR token is expired or invalid.")
    return {"valid": True, "user_code": user_code}


def get_oidc_status() -> Dict[str, Any]:
    return auth_adapter.build_oidc_authorize_url(
        state=secrets.token_urlsafe(16),
        nonce=secrets.token_urlsafe(16),
        code_challenge=secrets.token_urlsafe(32),
    )


def update_user_language(db: Session, user: UserModel, lang: str) -> Dict[str, Any]:
    clean = "en" if lang.lower().startswith("en") else "vi"
    user.preferred_language = clean
    db.commit()
    return _serialize_user(user)


# ===================== CATALOG & HYBRID SEARCH =====================
def list_branches(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(BranchModel).order_by(BranchModel.code).all()
    return [
        {
            "code": b.code,
            "name": b.name,
            "area": b.area,
            "address": b.address,
            "phone": b.phone,
            "opening_hours": b.opening_hours,
            "closed_weekday": b.closed_weekday,
            "latitude": b.latitude,
            "longitude": b.longitude,
        }
        for b in rows
    ]


def list_partners(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(PartnerLibraryModel).order_by(PartnerLibraryModel.code).all()
    return [
        {
            "code": p.code,
            "name": p.name,
            "address": p.address,
            "phone": p.phone,
            "website_url": p.website_url,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "status": p.status,
            "circuit_open": partner_adapter.is_circuit_open(p.code, p.status),
        }
        for p in rows
    ]


def search_catalog(
    db: Session,
    q: str = "",
    branch_code: Optional[str] = None,
    category: Optional[str] = None,
    mode: str = "hybrid",  # keyword | semantic | hybrid
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    books = db.query(BookModel).options(selectinload(BookModel.copies)).all()
    if category:
        books = [b for b in books if (b.category or "").lower() == category.lower()]

    branches = [b.code for b in db.query(BranchModel).order_by(BranchModel.code).all()]
    q_norm = normalize_text(q)
    isbn_q = normalize_isbn(q)

    keyword_rank: Dict[int, int] = {}
    semantic_rank: Dict[int, int] = {}
    semantic_scores: Dict[int, float] = {}

    if q_norm:
        # Keyword / accentless matching
        tokens = q_norm.split()
        kw_hits = []
        for b in books:
            t_hit = all(tok in b.title_norm for tok in tokens)
            a_hit = all(tok in b.author_norm for tok in tokens)
            i_hit = len(isbn_q) >= 4 and isbn_q in b.isbn_norm
            if t_hit or a_hit or i_hit:
                score = (3 if i_hit else 0) + (2 if t_hit else 0) + (1 if a_hit else 0)
                kw_hits.append((b.id, score))
        kw_hits.sort(key=lambda x: x[1], reverse=True)
        keyword_rank = {bid: idx for idx, (bid, _) in enumerate(kw_hits)}

        # Semantic matching
        docs = [
            {"id": b.id, "title": b.title, "author": b.author, "category": b.category or "", "summary": b.summary or ""}
            for b in books
        ]
        sem_hits = search_adapter.score_semantic(q, docs)
        for idx, (bid, sc) in enumerate(sem_hits):
            semantic_scores[bid] = sc
            if sc > 0:
                semantic_rank[bid] = idx

    # RRF fusion (k=60)
    k = 60
    ranked_books: List[tuple[float, BookModel]] = []
    for b in books:
        if not q_norm:
            ranked_books.append((1.0, b))
            continue
        in_kw = b.id in keyword_rank
        in_sem = b.id in semantic_rank
        if mode == "keyword" and not in_kw:
            continue
        if mode == "semantic" and not in_sem:
            continue
        if mode == "hybrid" and not (in_kw or in_sem):
            continue
        rrf = 0.0
        if in_kw and mode in ("keyword", "hybrid"):
            rrf += 1.0 / (k + keyword_rank[b.id])
        if in_sem and mode in ("semantic", "hybrid"):
            rrf += 1.0 / (k + semantic_rank[b.id])
        ranked_books.append((round(rrf, 6), b))

    ranked_books.sort(key=lambda x: (-x[0], x[1].title))
    total = len(ranked_books)
    start = max(0, (page - 1) * limit)
    page_items = ranked_books[start : start + limit]

    items = []
    for score, book in page_items:
        branch_stats = {code: {"available": 0, "total": 0} for code in branches}
        total_avail = 0
        total_copies = 0
        for c in book.copies:
            if branch_code and c.branch_code != branch_code:
                continue
            if c.branch_code in branch_stats:
                branch_stats[c.branch_code]["total"] += 1
                if c.status == CopyStatus.AVAILABLE.value:
                    branch_stats[c.branch_code]["available"] += 1
            total_copies += 1
            if c.status == CopyStatus.AVAILABLE.value:
                total_avail += 1
        citations = build_citations(book.title, book.author, book.publisher, book.publish_year, book.isbn)
        items.append(
            {
                "id": book.id,
                "isbn": book.isbn,
                "title": book.title,
                "author": book.author,
                "publisher": book.publisher,
                "publish_year": book.publish_year,
                "category": book.category,
                "summary": book.summary,
                "score": score,
                "semantic_score": semantic_scores.get(book.id, 0.0),
                "branch_stats": branch_stats,
                "total_available": total_avail,
                "total_copies": total_copies,
                "citations": {
                    "apa": citations.apa,
                    "ieee": citations.ieee,
                    "bibtex": citations.bibtex,
                },
            }
        )

    categories = sorted({b.category for b in db.query(BookModel.category).all() if b.category})
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "mode": mode,
        "categories": categories,
    }


def get_book_detail(db: Session, book_id: int) -> Dict[str, Any]:
    book = db.query(BookModel).options(selectinload(BookModel.copies)).filter(BookModel.id == book_id).first()
    if not book:
        raise DomainError("BOOK_NOT_FOUND", "Không tìm thấy đầu sách.", 404, "Book not found.")
    queue = get_book_queue(db, book_id)
    citations = build_citations(book.title, book.author, book.publisher, book.publish_year, book.isbn)
    copies = sorted(book.copies, key=lambda c: c.barcode)
    return {
        "id": book.id,
        "isbn": book.isbn,
        "title": book.title,
        "author": book.author,
        "publisher": book.publisher,
        "publish_year": book.publish_year,
        "category": book.category,
        "summary": book.summary,
        "available_count": sum(1 for c in copies if c.status == CopyStatus.AVAILABLE.value),
        "total_count": len(copies),
        "copies": [_serialize_copy(c) for c in copies],
        "queue": queue,
        "citations": {
            "apa": citations.apa,
            "ieee": citations.ieee,
            "bibtex": citations.bibtex,
        },
    }


def lookup_by_barcode(db: Session, barcode: str) -> Dict[str, Any]:
    clean = (barcode or "").strip().upper()
    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == clean).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {clean}.", 404, f"Copy barcode {clean} not found.")
    other_branches = (
        db.query(CopyModel)
        .filter(CopyModel.book_id == copy.book_id, CopyModel.status == CopyStatus.AVAILABLE.value)
        .all()
    )
    return {
        "copy": _serialize_copy(copy),
        "available_branches": sorted({c.branch_code for c in other_branches}),
    }


def list_copies(
    db: Session,
    branch_code: Optional[str] = None,
    status: Optional[str] = None,
    page: int = 1,
    limit: int = 100,
) -> Dict[str, Any]:
    q = db.query(CopyModel).options(selectinload(CopyModel.book)).order_by(CopyModel.barcode.asc())
    if branch_code:
        q = q.filter(CopyModel.branch_code == branch_code)
    if status:
        q = q.filter(CopyModel.status == status)
    total = q.count()
    items = q.offset(max(0, (page - 1) * limit)).limit(limit).all()
    return {"items": [_serialize_copy(c) for c in items], "total": total, "page": page, "limit": limit}


def add_book_and_copy(
    db: Session,
    actor: UserModel,
    isbn: str,
    title: str,
    author: str,
    branch_code: str,
    barcode: str,
    shelf_location: str = "",
    category: str = "",
    summary: str = "",
    publisher: str = "",
    publish_year: Optional[int] = None,
) -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền thêm sách mới.", 403, "You do not have permission to add books.")
    if actor.role == Role.LIBRARIAN.value and branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Thủ thư chỉ được nhập bản sách cho chi nhánh của mình.", 403, "Librarians may only add copies to their own branch.")

    clean_barcode = (barcode or "").strip().upper()
    if not clean_barcode:
        raise DomainError("INVALID_BARCODE", "Mã vạch không được để trống.", 400, "Barcode is required.")
    if db.query(CopyModel).filter(CopyModel.barcode == clean_barcode).first():
        raise DomainError("BARCODE_EXISTS", f"Mã vạch {clean_barcode} đã tồn tại.", 409, f"Barcode {clean_barcode} already exists.")
    if not db.query(BranchModel).filter(BranchModel.code == branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", f"Chi nhánh {branch_code} không tồn tại.", 404, f"Branch {branch_code} not found.")

    isbn_norm = normalize_isbn(isbn)
    book = db.query(BookModel).filter(BookModel.isbn_norm == isbn_norm).first()
    if not book:
        book = BookModel(
            isbn=isbn.strip(),
            isbn_norm=isbn_norm,
            title=title.strip(),
            title_norm=normalize_text(title),
            author=author.strip(),
            author_norm=normalize_text(author),
            category=category.strip() or None,
            summary=summary.strip() or None,
            publisher=publisher.strip() or None,
            publish_year=publish_year,
        )
        db.add(book)
        db.flush()

    copy = CopyModel(
        barcode=clean_barcode,
        book_id=book.id,
        branch_code=branch_code,
        status=CopyStatus.AVAILABLE.value,
        shelf_location=shelf_location.strip() or None,
    )
    db.add(copy)
    log_audit(db, actor.user_code, "ADD_COPY", "Copy", clean_barcode, after_state={"isbn": book.isbn, "title": book.title, "branch": branch_code})
    db.commit()
    db.refresh(copy)
    return _serialize_copy(copy)


def mark_copy_lost(db: Session, actor: UserModel, copy_id: int, note: str = "") -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền báo mất sách.", 403, "You do not have permission to mark copies lost.")
    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.id == copy_id).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", "Không tìm thấy bản sách.", 404, "Copy not found.")
    if actor.role == Role.LIBRARIAN.value and copy.branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Thủ thư chỉ được thao tác bản sách thuộc chi nhánh của mình.", 403, "Librarians may only update copies in their own branch.")
    if not can_mark_lost(copy.status):
        raise DomainError(
            "COPY_NOT_AVAILABLE",
            f"Chỉ được báo thất lạc khi bản sách ở trạng thái Khả dụng (hiện tại: {copy.status}).",
            409,
            f"Only AVAILABLE copies can be marked LOST (current: {copy.status}).",
        )
    before = {"status": copy.status}
    copy.status = CopyStatus.LOST.value
    log_audit(db, actor.user_code, "MARK_LOST", "Copy", copy.barcode, before, {"status": CopyStatus.LOST.value}, note or "Kiểm kê thất lạc")
    db.commit()
    db.refresh(copy)
    return _serialize_copy(copy)


# ===================== RESERVATIONS =====================
def get_book_queue(db: Session, book_id: int) -> List[Dict[str, Any]]:
    cfg = get_policy_config(db)
    holds = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.user))
        .filter(
            ReservationModel.book_id == book_id,
            ReservationModel.status.in_([s.value for s in ACTIVE_HOLD_STATUSES]),
        )
        .all()
    )
    ordered = sort_hold_queue(
        holds,
        priority_enabled=cfg.lecturer_priority_enabled,
        status_of=lambda r: r.status,
        role_of=lambda r: r.user.role,
        created_at_of=lambda r: r.created_at,
        ready_at_of=lambda r: r.ready_at,
        id_of=lambda r: r.id,
    )
    return [
        {
            "id": r.id,
            "user_code": r.user.user_code,
            "user_role": r.user.role,
            "pickup_branch_code": r.pickup_branch_code,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        }
        for r in ordered
    ]


def _assign_next_or_release_copy(db: Session, copy: CopyModel, actor_code: str) -> Optional[ReservationModel]:
    cfg = get_policy_config(db)
    now = clock.now()
    waiting = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.user), joinedload(ReservationModel.book))
        .filter(
            ReservationModel.book_id == copy.book_id,
            ReservationModel.pickup_branch_code == copy.branch_code,
            ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
        )
        .all()
    )
    if not waiting:
        copy.status = CopyStatus.AVAILABLE.value
        return None

    ordered = sort_hold_queue(
        waiting,
        priority_enabled=cfg.lecturer_priority_enabled,
        status_of=lambda r: r.status,
        role_of=lambda r: r.user.role,
        created_at_of=lambda r: r.created_at,
        ready_at_of=lambda r: r.ready_at,
        id_of=lambda r: r.id,
    )
    next_res = ordered[0]
    copy.status = CopyStatus.HELD.value
    next_res.copy_id = copy.id
    next_res.status = HoldStatus.READY_FOR_PICKUP.value
    next_res.ready_at = now
    next_res.expires_at = now + timedelta(days=cfg.hold_expiry_days)
    log_audit(db, actor_code, "HOLD_READY", "Reservation", next_res.id, after_state={"barcode": copy.barcode, "status": "READY_FOR_PICKUP"})
    MultiChannelNotificationAdapter.dispatch(
        db,
        next_res.user.user_code,
        "HOLD_READY",
        f"Sách đã sẵn sàng nhận tại {copy.branch_code}",
        f"Reserved book ready for pickup at {copy.branch_code}",
        f"Bản sách {copy.barcode} ('{next_res.book.title}') đang được giữ cho bạn đến {next_res.expires_at.strftime('%d/%m/%Y %H:%M')}.",
        f"Copy {copy.barcode} ('{next_res.book.title}') is held for you until {next_res.expires_at.strftime('%Y-%m-%d %H:%M')}.",
        {"reservation_id": next_res.id, "barcode": copy.barcode},
    )
    return next_res


def reserve_book(db: Session, user: UserModel, book_id: int, pickup_branch_code: str) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được đặt giữ chỗ.", 403, "Only students and lecturers may reserve books.")
    book = db.query(BookModel).filter(BookModel.id == book_id).first()
    if not book:
        raise DomainError("BOOK_NOT_FOUND", "Không tìm thấy đầu sách.", 404, "Book not found.")
    if not db.query(BranchModel).filter(BranchModel.code == pickup_branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", "Chi nhánh nhận không hợp lệ.", 400, "Invalid pickup branch.")

    existing = (
        db.query(ReservationModel)
        .filter(
            ReservationModel.user_id == user.id,
            ReservationModel.book_id == book_id,
            ReservationModel.status.in_([s.value for s in ACTIVE_HOLD_STATUSES]),
        )
        .first()
    )
    if existing:
        raise DomainError("HOLD_DUPLICATE", "Bạn đã có lệnh giữ chỗ đang hoạt động cho đầu sách này.", 409, "You already have an active hold for this book.")

    active_loan = (
        db.query(LoanModel)
        .join(CopyModel, LoanModel.copy_id == CopyModel.id)
        .filter(LoanModel.user_id == user.id, CopyModel.book_id == book_id, LoanModel.status == LoanStatus.ON_LOAN.value)
        .first()
    )
    if active_loan:
        raise DomainError("HOLD_ALREADY_BORROWED", "Bạn đang mượn một bản của đầu sách này, không thể đặt giữ chỗ.", 409, "You are currently borrowing a copy of this book.")

    avail_copies = db.query(CopyModel).filter(CopyModel.book_id == book_id, CopyModel.status == CopyStatus.AVAILABLE.value).all()
    if not avail_copies:
        raise DomainError("HOLD_NO_AVAILABLE_COPY", "Sách hiện không có bản Khả dụng (sách đang mượn không được đặt giữ chỗ).", 409, "No available copies to reserve (on-loan books cannot be reserved).")

    now = clock.now()
    cfg = get_policy_config(db)
    local_copy = next((c for c in avail_copies if c.branch_code == pickup_branch_code), None)
    if local_copy:
        local_copy.status = CopyStatus.HELD.value
        res = ReservationModel(
            user_id=user.id,
            book_id=book_id,
            copy_id=local_copy.id,
            pickup_branch_code=pickup_branch_code,
            status=HoldStatus.READY_FOR_PICKUP.value,
            created_at=now,
            ready_at=now,
            expires_at=now + timedelta(days=cfg.hold_expiry_days),
        )
    else:
        res = ReservationModel(
            user_id=user.id,
            book_id=book_id,
            copy_id=None,
            pickup_branch_code=pickup_branch_code,
            status=HoldStatus.PENDING_TRANSFER.value,
            created_at=now,
        )
    db.add(res)
    db.flush()
    log_audit(db, user.user_code, "CREATE_RESERVATION", "Reservation", res.id, after_state={"book_id": book_id, "branch": pickup_branch_code, "status": res.status})
    if res.status == HoldStatus.READY_FOR_PICKUP.value:
        MultiChannelNotificationAdapter.dispatch(
            db,
            user.user_code,
            "HOLD_READY",
            f"Giữ chỗ thành công tại {pickup_branch_code}",
            f"Hold confirmed at {pickup_branch_code}",
            f"Sách '{book.title}' đang được giữ cho bạn đến {res.expires_at.strftime('%d/%m/%Y %H:%M')}.",
            f"'{book.title}' is ready for pickup until {res.expires_at.strftime('%Y-%m-%d %H:%M')}.",
        )
    db.commit()
    db.refresh(res)
    return {
        "id": res.id,
        "book_id": res.book_id,
        "book_title": book.title,
        "copy_barcode": local_copy.barcode if local_copy else None,
        "pickup_branch_code": res.pickup_branch_code,
        "status": res.status,
        "created_at": res.created_at.isoformat(),
        "expires_at": res.expires_at.isoformat() if res.expires_at else None,
    }


def cancel_reservation(db: Session, user: UserModel, res_id: int) -> Dict[str, Any]:
    res = db.query(ReservationModel).filter(ReservationModel.id == res_id).first()
    if not res:
        raise DomainError("HOLD_NOT_FOUND", "Không tìm thấy lệnh giữ chỗ.", 404, "Reservation not found.")
    if user.role in [r.value for r in READER_ROLES] and res.user_id != user.id:
        raise DomainError("FORBIDDEN", "Bạn không có quyền hủy lệnh giữ chỗ của người khác.", 403, "Cannot cancel another user's reservation.")
    if res.status not in [s.value for s in ACTIVE_HOLD_STATUSES]:
        raise DomainError("HOLD_NOT_CANCELLABLE", "Lệnh giữ chỗ này không thể hủy.", 409, "Reservation cannot be cancelled.")
    res.status = HoldStatus.CANCELLED.value
    if res.copy_id:
        copy = db.query(CopyModel).filter(CopyModel.id == res.copy_id).first()
        if copy and copy.status == CopyStatus.HELD.value:
            _assign_next_or_release_copy(db, copy, user.user_code)
    log_audit(db, user.user_code, "CANCEL_RESERVATION", "Reservation", res.id, after_state={"status": "CANCELLED"})
    db.commit()
    return {"id": res.id, "status": res.status}


def expire_holds(db: Session, actor_code: str = "SYSTEM") -> int:
    now = clock.now()
    expired = (
        db.query(ReservationModel)
        .filter(ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value, ReservationModel.expires_at < now)
        .all()
    )
    count = 0
    for res in expired:
        res.status = HoldStatus.EXPIRED.value
        if res.copy_id:
            copy = db.query(CopyModel).filter(CopyModel.id == res.copy_id).first()
            if copy and copy.status == CopyStatus.HELD.value:
                _assign_next_or_release_copy(db, copy, actor_code)
        log_audit(db, actor_code, "EXPIRE_RESERVATION", "Reservation", res.id, {"status": "READY_FOR_PICKUP"}, {"status": "EXPIRED"})
        count += 1
    if count:
        db.commit()
    return count


# ===================== CIRCULATION (CHECKOUT / RETURN / RENEW) =====================
def checkout_book(
    db: Session,
    librarian: UserModel,
    borrower_code: str,
    barcode: str,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    if librarian.role != Role.LIBRARIAN.value or not librarian.branch_code:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh mới được cho mượn tại quầy.", 403, "Only branch librarians can check out books.")
    if idempotency_key:
        existing = db.query(LoanModel).filter(LoanModel.idempotency_key == idempotency_key).first()
        if existing:
            return {"loan_id": existing.id, "due_date": existing.due_date.isoformat(), "idempotent_replay": True, "due_date_shifted": False}

    b_code = (borrower_code or "").strip().upper()
    c_barcode = (barcode or "").strip().upper()
    borrower = db.query(UserModel).filter(UserModel.user_code == b_code, UserModel.is_active == True).first()
    if not borrower or borrower.role not in [r.value for r in READER_ROLES]:
        raise DomainError("BORROWER_NOT_FOUND", "Không tìm thấy bạn đọc hợp lệ (SV/GV).", 404, "Valid borrower (student/lecturer) not found.")

    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if copy.branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Bản sách thuộc chi nhánh {copy.branch_code}, không thể cho mượn tại {librarian.branch_code}.", 403, f"Copy belongs to {copy.branch_code}, cannot check out at {librarian.branch_code}.")

    matched_hold: Optional[ReservationModel] = None
    if copy.status == CopyStatus.AVAILABLE.value:
        pass
    elif copy.status == CopyStatus.HELD.value:
        matched_hold = (
            db.query(ReservationModel)
            .filter(ReservationModel.copy_id == copy.id, ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value)
            .first()
        )
        if not matched_hold or matched_hold.user_id != borrower.id:
            raise DomainError("COPY_HELD_OTHER", "Bản sách đang được giữ chỗ cho bạn đọc khác.", 409, "Copy is held for another reader.")
    else:
        raise DomainError("COPY_NOT_AVAILABLE", f"Bản sách đang ở trạng thái {copy.status}, không thể cho mượn.", 409, f"Copy is currently {copy.status} and unavailable.")

    cfg = get_policy_config(db)
    max_books = cfg.student_max_books if borrower.role == Role.STUDENT.value else cfg.lecturer_max_books
    active_count = db.query(LoanModel).filter(LoanModel.user_id == borrower.id, LoanModel.status == LoanStatus.ON_LOAN.value).count()
    if active_count >= max_books:
        raise DomainError("LOAN_LIMIT_REACHED", f"Đã đạt giới hạn tối đa {max_books} cuốn đang mượn.", 400, f"Maximum active loan limit ({max_books}) reached.")

    expected_status = copy.status
    updated = (
        db.query(CopyModel)
        .filter(and_(CopyModel.id == copy.id, CopyModel.status == expected_status))
        .update({"status": CopyStatus.ON_LOAN.value}, synchronize_session=False)
    )
    if updated == 0:
        db.rollback()
        raise DomainError("CONCURRENCY_CONFLICT", "Bản sách vừa được thao tác bởi người khác.", 409, "Copy was just modified by another request.")

    now = clock.now()
    today = now.date()
    months = cfg.student_loan_months if borrower.role == Role.STUDENT.value else cfg.lecturer_loan_months
    raw_due = add_months(today, months)
    due_date, shifted = shift_to_next_open_day(raw_due, _branch_is_closed_fn(db, librarian.branch_code))

    loan = LoanModel(
        user_id=borrower.id,
        copy_id=copy.id,
        borrow_branch_code=librarian.branch_code,
        borrow_date=today,
        due_date=due_date,
        status=LoanStatus.ON_LOAN.value,
        idempotency_key=idempotency_key,
        borrowed_at_hour=now.hour,
    )
    db.add(loan)
    if matched_hold:
        matched_hold.status = HoldStatus.FULFILLED.value
    db.flush()
    log_audit(db, librarian.user_code, "CHECKOUT", "Loan", loan.id, {"copy_status": expected_status}, {"borrower": borrower.user_code, "barcode": copy.barcode, "due_date": due_date.isoformat()})
    MultiChannelNotificationAdapter.dispatch(
        db,
        borrower.user_code,
        "CHECKOUT",
        f"Mượn sách thành công: {copy.book.title}",
        f"Book checked out: {copy.book.title}",
        f"Mã vạch {copy.barcode} tại {librarian.branch_code}. Hạn trả: {due_date.strftime('%d/%m/%Y')}.",
        f"Copy {copy.barcode} at {librarian.branch_code}. Due date: {due_date.isoformat()}.",
    )
    db.commit()
    return {
        "loan_id": loan.id,
        "borrower_code": borrower.user_code,
        "barcode": copy.barcode,
        "book_title": copy.book.title,
        "borrow_date": today.isoformat(),
        "due_date": due_date.isoformat(),
        "due_date_shifted": shifted,
        "idempotent_replay": False,
    }


def return_book(
    db: Session,
    librarian: UserModel,
    barcode: str,
    return_date: Optional[date] = None,
    return_note: Optional[str] = None,
) -> Dict[str, Any]:
    if librarian.role != Role.LIBRARIAN.value or not librarian.branch_code:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh mới được thực hiện trả sách.", 403, "Only branch librarians may return books.")
    c_barcode = (barcode or "").strip().upper()
    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if copy.status != CopyStatus.ON_LOAN.value:
        raise DomainError("COPY_NOT_ON_LOAN", "Bản sách hiện không ở trạng thái đang mượn.", 409, "Copy is not currently on loan.")

    loan = db.query(LoanModel).options(joinedload(LoanModel.user)).filter(LoanModel.copy_id == copy.id, LoanModel.status == LoanStatus.ON_LOAN.value).first()
    if not loan:
        raise DomainError("LOAN_NOT_FOUND", "Không tìm thấy khoản mượn đang mở.", 404, "Active loan not found.")

    today = clock.today()
    actual_date = return_date or today
    if actual_date > today:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được ở tương lai.", 400, "Return date cannot be in the future.")
    if actual_date < loan.borrow_date:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được trước ngày mượn.", 400, "Return date cannot be before borrow date.")
    if actual_date < today and not (return_note and return_note.strip()):
        raise DomainError("OFFLINE_NOTE_REQUIRED", "Trả bù biên bản giấy bắt buộc nhập Ghi chú kèm số biên bản.", 400, "Backdated offline returns require a note with the paper slip number.")

    cfg = get_policy_config(db)
    # COR-1: strictly use the return branch's closed dates and closed weekday
    fine_calc = calculate_fine(loan.user.role, loan.due_date, actual_date, _branch_is_closed_fn(db, librarian.branch_code), cfg)

    fine_row: Optional[FineModel] = None
    if fine_calc.violation:
        fine_row = FineModel(
            loan_id=loan.id,
            user_id=loan.user_id,
            late_days=fine_calc.late_days,
            amount_vnd=fine_calc.fine_vnd,
            deducted_points=fine_calc.deducted_points,
            point_type=fine_calc.point_type,
            paid=(fine_calc.fine_vnd == 0),
            created_at=clock.now(),
        )
        db.add(fine_row)
        MultiChannelNotificationAdapter.dispatch(
            db,
            loan.user.user_code,
            "FINE_CREATED",
            f"Phát sinh vi phạm trả trễ ({fine_calc.late_days} ngày mở cửa)",
            f"Overdue violation recorded ({fine_calc.late_days} open days)",
            f"Tiền phạt: {fine_calc.fine_vnd:,}đ · Trừ {fine_calc.deducted_points} điểm ({fine_calc.point_type}).",
            f"Fine: {fine_calc.fine_vnd:,} VND · Deducted {fine_calc.deducted_points} pts ({fine_calc.point_type}).",
        )

    loan.status = LoanStatus.RETURNED.value
    loan.return_date = actual_date
    loan.return_branch_code = librarian.branch_code
    loan.return_note = return_note.strip() if return_note else None

    is_cross_branch = librarian.branch_code != copy.branch_code
    kept_for_hold = False
    transfer_id = None
    if is_cross_branch:
        waiting_local = (
            db.query(ReservationModel)
            .filter(
                ReservationModel.book_id == copy.book_id,
                ReservationModel.pickup_branch_code == librarian.branch_code,
                ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
            )
            .first()
        )
        if waiting_local:
            copy.branch_code = librarian.branch_code
            _assign_next_or_release_copy(db, copy, librarian.user_code)
            kept_for_hold = True
        else:
            copy.status = CopyStatus.IN_TRANSIT.value
            tr = TransferRequestModel(
                copy_id=copy.id,
                from_branch_code=librarian.branch_code,
                to_branch_code=copy.branch_code,
                reason=TransferReason.CROSS_BRANCH_RETURN.value,
                status=TransferStatus.IN_TRANSIT.value,
                created_by=librarian.user_code,
                created_at=clock.now(),
            )
            db.add(tr)
            db.flush()
            transfer_id = tr.id
    else:
        _assign_next_or_release_copy(db, copy, librarian.user_code)

    log_audit(
        db,
        librarian.user_code,
        "RETURN",
        "Loan",
        loan.id,
        {"status": "ON_LOAN"},
        {"status": "RETURNED", "copy_status": copy.status, "late_days": fine_calc.late_days, "fine_vnd": fine_calc.fine_vnd},
        loan.return_note,
    )
    db.commit()
    return {
        "loan_id": loan.id,
        "barcode": copy.barcode,
        "copy_status": copy.status,
        "is_cross_branch": is_cross_branch,
        "kept_for_local_hold": kept_for_hold,
        "transfer_id": transfer_id,
        "late_days": fine_calc.late_days,
        "fine_vnd": fine_calc.fine_vnd,
        "deducted_points": fine_calc.deducted_points,
        "point_type": fine_calc.point_type,
    }


def renew_loan(db: Session, user: UserModel, loan_id: int) -> Dict[str, Any]:
    if user.role != Role.LECTURER.value:
        raise DomainError("RENEW_FORBIDDEN_STUDENT", "Chỉ Giảng viên mới được gia hạn sách giấy.", 403, "Only lecturers may renew print book loans.")
    loan = db.query(LoanModel).options(joinedload(LoanModel.copy)).filter(LoanModel.id == loan_id).first()
    if not loan:
        raise DomainError("LOAN_NOT_FOUND", "Không tìm thấy khoản mượn.", 404, "Loan not found.")
    if loan.user_id != user.id:
        raise DomainError("FORBIDDEN", "Bạn không có quyền gia hạn khoản mượn của người khác.", 403, "Cannot renew another user's loan.")
    if loan.status != LoanStatus.ON_LOAN.value:
        raise DomainError("LOAN_CLOSED", "Khoản mượn đã trả, không thể gia hạn.", 409, "Loan already returned.")
    if clock.today() > loan.due_date:
        raise DomainError("LOAN_OVERDUE", "Sách đã quá hạn, không thể gia hạn.", 400, "Overdue loans cannot be renewed.")

    cfg = get_policy_config(db)
    if loan.renew_count >= cfg.lecturer_max_renewals:
        raise DomainError("RENEW_LIMIT_REACHED", f"Đã đạt giới hạn gia hạn ({cfg.lecturer_max_renewals} lần).", 400, f"Maximum renewals ({cfg.lecturer_max_renewals}) reached.")

    waiting = (
        db.query(ReservationModel)
        .filter(
            ReservationModel.book_id == loan.copy.book_id,
            ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
        )
        .count()
    )
    if waiting > 0:
        raise DomainError("RENEW_BLOCKED_BY_QUEUE", "Không thể gia hạn vì đang có bạn đọc khác chờ giữ chỗ.", 409, "Cannot renew while other readers are waiting in the hold queue.")

    old_due = loan.due_date
    raw_new = add_months(loan.due_date, cfg.lecturer_loan_months)
    new_due, shifted = shift_to_next_open_day(raw_new, _branch_is_closed_fn(db, loan.borrow_branch_code))
    loan.due_date = new_due
    loan.renew_count += 1
    log_audit(db, user.user_code, "RENEW_LOAN", "Loan", loan.id, {"due_date": old_due.isoformat()}, {"due_date": new_due.isoformat(), "renew_count": loan.renew_count})
    db.commit()
    return {"loan_id": loan.id, "due_date": new_due.isoformat(), "renew_count": loan.renew_count, "due_date_shifted": shifted}


def get_reader_overview(db: Session, user: UserModel) -> Dict[str, Any]:
    cfg = get_policy_config(db)
    today = clock.today()
    loans = (
        db.query(LoanModel)
        .options(joinedload(LoanModel.copy).joinedload(CopyModel.book), joinedload(LoanModel.fine))
        .filter(LoanModel.user_id == user.id)
        .order_by(LoanModel.status.asc(), LoanModel.due_date.asc())
        .all()
    )
    loan_items = []
    for ln in loans:
        waiting = (
            db.query(ReservationModel)
            .filter(
                ReservationModel.book_id == ln.copy.book_id,
                ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
            )
            .count()
        )
        can_renew = (
            user.role == Role.LECTURER.value
            and ln.status == LoanStatus.ON_LOAN.value
            and today <= ln.due_date
            and ln.renew_count < cfg.lecturer_max_renewals
            and waiting == 0
        )
        loan_items.append(
            {
                "id": ln.id,
                "book_id": ln.copy.book_id,
                "book_title": ln.copy.book.title,
                "book_author": ln.copy.book.author,
                "barcode": ln.copy.barcode,
                "borrow_branch_code": ln.borrow_branch_code,
                "return_branch_code": ln.return_branch_code,
                "borrow_date": ln.borrow_date.isoformat(),
                "due_date": ln.due_date.isoformat(),
                "return_date": ln.return_date.isoformat() if ln.return_date else None,
                "renew_count": ln.renew_count,
                "status": ln.status,
                "is_overdue": ln.status == LoanStatus.ON_LOAN.value and today > ln.due_date,
                "can_renew": can_renew,
                "fine_vnd": ln.fine.amount_vnd if ln.fine else 0,
            }
        )

    holds = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.book), joinedload(ReservationModel.copy))
        .filter(ReservationModel.user_id == user.id)
        .order_by(ReservationModel.created_at.desc())
        .all()
    )
    fines = (
        db.query(FineModel)
        .options(joinedload(FineModel.loan).joinedload(LoanModel.copy).joinedload(CopyModel.book))
        .filter(FineModel.user_id == user.id)
        .order_by(FineModel.created_at.desc())
        .all()
    )
    return {
        "loans": loan_items,
        "reservations": [
            {
                "id": r.id,
                "book_id": r.book_id,
                "book_title": r.book.title,
                "copy_barcode": r.copy.barcode if r.copy else None,
                "pickup_branch_code": r.pickup_branch_code,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            }
            for r in holds
        ],
        "fines": [
            {
                "id": f.id,
                "loan_id": f.loan_id,
                "book_title": f.loan.copy.book.title if f.loan and f.loan.copy and f.loan.copy.book else "",
                "barcode": f.loan.copy.barcode if f.loan and f.loan.copy else "",
                "late_days": f.late_days,
                "amount_vnd": f.amount_vnd,
                "deducted_points": f.deducted_points,
                "point_type": f.point_type,
                "paid": f.paid,
                "created_at": f.created_at.isoformat(),
            }
            for f in fines
        ],
        "qr_card": get_dynamic_qr_card(user),
    }


def pay_fine(db: Session, actor: UserModel, fine_id: int) -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.ACCOUNTANT.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền thu tiền phạt.", 403, "You do not have permission to collect fines.")
    fine = db.query(FineModel).options(joinedload(FineModel.loan)).filter(FineModel.id == fine_id).first()
    if not fine:
        raise DomainError("FINE_NOT_FOUND", "Không tìm thấy khoản phạt.", 404, "Fine not found.")
    # COR-4: branch-scope check for LIBRARIAN
    if actor.role == Role.LIBRARIAN.value and fine.loan and fine.loan.return_branch_code and fine.loan.return_branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Thủ thư chỉ được thu khoản phạt tại chi nhánh {actor.branch_code}.", 403, f"Librarians may only collect fines at {actor.branch_code}.")
    if fine.paid:
        raise DomainError("FINE_ALREADY_PAID", "Khoản phạt này đã được thanh toán.", 409, "Fine has already been paid.")
    fine.paid = True
    fine.paid_at = clock.now()
    fine.paid_by = actor.user_code
    log_audit(db, actor.user_code, "PAY_FINE", "Fine", fine.id, {"paid": False}, {"paid": True, "amount_vnd": fine.amount_vnd})
    db.commit()
    return {"id": fine.id, "paid": True, "paid_by": actor.user_code}


def get_desk_overview(db: Session, librarian: UserModel) -> Dict[str, Any]:
    if librarian.role != Role.LIBRARIAN.value or not librarian.branch_code:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh mới được truy cập quầy lưu thông.", 403, "Branch librarian access required.")
    branch = librarian.branch_code
    pending_res = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.book), joinedload(ReservationModel.user))
        .filter(ReservationModel.status == HoldStatus.PENDING_TRANSFER.value)
        .order_by(ReservationModel.created_at.asc())
        .all()
    )
    pending_items = []
    for r in pending_res:
        local_avail = (
            db.query(CopyModel)
            .filter(CopyModel.book_id == r.book_id, CopyModel.branch_code == branch, CopyModel.status == CopyStatus.AVAILABLE.value)
            .all()
        )
        pending_items.append(
            {
                "id": r.id,
                "user_code": r.user.user_code,
                "book_title": r.book.title,
                "pickup_branch_code": r.pickup_branch_code,
                "created_at": r.created_at.isoformat(),
                "local_available_copies": [{"id": c.id, "barcode": c.barcode} for c in local_avail],
            }
        )
    transfers = (
        db.query(TransferRequestModel)
        .options(joinedload(TransferRequestModel.copy).joinedload(CopyModel.book))
        .filter(
            TransferRequestModel.status == TransferStatus.IN_TRANSIT.value,
            or_(TransferRequestModel.from_branch_code == branch, TransferRequestModel.to_branch_code == branch),
        )
        .order_by(TransferRequestModel.created_at.desc())
        .all()
    )
    ready_holds = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.user), joinedload(ReservationModel.book), joinedload(ReservationModel.copy))
        .filter(ReservationModel.pickup_branch_code == branch, ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value)
        .order_by(ReservationModel.expires_at.asc())
        .all()
    )
    # COR-4: strictly filter unpaid fines to this branch
    unpaid_fines = (
        db.query(FineModel)
        .join(LoanModel, FineModel.loan_id == LoanModel.id)
        .options(joinedload(FineModel.user), joinedload(FineModel.loan).joinedload(LoanModel.copy).joinedload(CopyModel.book))
        .filter(FineModel.paid == False, LoanModel.return_branch_code == branch)
        .order_by(FineModel.created_at.desc())
        .all()
    )
    return {
        "branch_code": branch,
        "pending_transfers": pending_items,
        "transfers": [
            {
                "id": t.id,
                "barcode": t.copy.barcode,
                "book_title": t.copy.book.title,
                "from_branch_code": t.from_branch_code,
                "to_branch_code": t.to_branch_code,
                "reason": t.reason,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in transfers
        ],
        "ready_holds": [
            {
                "id": r.id,
                "user_code": r.user.user_code,
                "book_title": r.book.title,
                "copy_barcode": r.copy.barcode if r.copy else None,
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            }
            for r in ready_holds
        ],
        "unpaid_fines": [
            {
                "id": f.id,
                "user_code": f.user.user_code,
                "book_title": f.loan.copy.book.title if f.loan and f.loan.copy else "",
                "barcode": f.loan.copy.barcode if f.loan and f.loan.copy else "",
                "late_days": f.late_days,
                "amount_vnd": f.amount_vnd,
                "created_at": f.created_at.isoformat(),
            }
            for f in unpaid_fines
        ],
    }


def create_transfer(db: Session, librarian: UserModel, reservation_id: int, copy_id: int) -> Dict[str, Any]:
    if librarian.role != Role.LIBRARIAN.value or not librarian.branch_code:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư mới được tạo lệnh điều chuyển.", 403, "Only librarians may create transfers.")
    res = db.query(ReservationModel).filter(ReservationModel.id == reservation_id).first()
    if not res or res.status not in [s.value for s in WAITING_HOLD_STATUSES]:
        raise DomainError("HOLD_INVALID_STATE", "Lệnh giữ chỗ không ở trạng thái chờ điều chuyển.", 409, "Reservation is not awaiting transfer.")
    copy = db.query(CopyModel).filter(CopyModel.id == copy_id).first()
    if not copy or copy.book_id != res.book_id:
        raise DomainError("COPY_MISMATCH", "Bản sách không khớp với đầu sách giữ chỗ.", 400, "Copy does not match reserved book.")
    if copy.branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Chỉ được xuất điều chuyển bản sách tại chi nhánh mình.", 403, "May only dispatch copies from your branch.")
    if copy.status != CopyStatus.AVAILABLE.value:
        raise DomainError("COPY_NOT_AVAILABLE", "Bản sách không ở trạng thái khả dụng.", 409, "Copy is not available.")

    copy.status = CopyStatus.IN_TRANSIT.value
    res.copy_id = copy.id
    res.status = HoldStatus.PENDING_TRANSFER.value
    tr = TransferRequestModel(
        copy_id=copy.id,
        from_branch_code=copy.branch_code,
        to_branch_code=res.pickup_branch_code,
        reservation_id=res.id,
        reason=TransferReason.RESERVATION.value,
        status=TransferStatus.IN_TRANSIT.value,
        created_by=librarian.user_code,
        created_at=clock.now(),
    )
    db.add(tr)
    db.flush()
    log_audit(db, librarian.user_code, "CREATE_TRANSFER", "TransferRequest", tr.id, after_state={"barcode": copy.barcode, "to": tr.to_branch_code})
    db.commit()
    return {"id": tr.id, "status": tr.status}


def confirm_transfer_received(db: Session, librarian: UserModel, transfer_id: int) -> Dict[str, Any]:
    if librarian.role != Role.LIBRARIAN.value or not librarian.branch_code:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư mới được xác nhận nhận sách.", 403, "Only librarians may confirm receipt.")
    tr = db.query(TransferRequestModel).options(joinedload(TransferRequestModel.copy)).filter(TransferRequestModel.id == transfer_id).first()
    if not tr:
        raise DomainError("TRANSFER_NOT_FOUND", "Không tìm thấy lệnh điều chuyển.", 404, "Transfer not found.")
    if tr.to_branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Chỉ Thủ thư chi nhánh {tr.to_branch_code} mới được xác nhận nhận.", 403, f"Only {tr.to_branch_code} librarian may confirm receipt.")
    if tr.status != TransferStatus.IN_TRANSIT.value:
        raise DomainError("TRANSFER_CLOSED", "Lệnh điều chuyển đã được xử lý.", 409, "Transfer already resolved.")

    now = clock.now()
    copy = tr.copy
    copy.branch_code = tr.to_branch_code
    tr.status = TransferStatus.RECEIVED.value
    tr.confirmed_by = librarian.user_code
    tr.resolved_at = now
    if tr.reservation_id:
        res = db.query(ReservationModel).filter(ReservationModel.id == tr.reservation_id).first()
        if res and res.status in [s.value for s in WAITING_HOLD_STATUSES]:
            cfg = get_policy_config(db)
            copy.status = CopyStatus.HELD.value
            res.copy_id = copy.id
            res.status = HoldStatus.READY_FOR_PICKUP.value
            res.ready_at = now
            res.expires_at = now + timedelta(days=cfg.hold_expiry_days)
        else:
            _assign_next_or_release_copy(db, copy, librarian.user_code)
    else:
        _assign_next_or_release_copy(db, copy, librarian.user_code)
    log_audit(db, librarian.user_code, "CONFIRM_TRANSFER_RECEIVED", "TransferRequest", tr.id, after_state={"branch": copy.branch_code, "status": copy.status})
    db.commit()
    return {"id": tr.id, "status": tr.status, "copy_status": copy.status}


def keep_transfer_at_return_branch(db: Session, librarian: UserModel, transfer_id: int) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền giữ sách tại chi nhánh trả.", 403, "Forbidden.")
    tr = db.query(TransferRequestModel).options(joinedload(TransferRequestModel.copy)).filter(TransferRequestModel.id == transfer_id).first()
    if not tr:
        raise DomainError("TRANSFER_NOT_FOUND", "Không tìm thấy lệnh điều chuyển.", 404, "Transfer not found.")
    if tr.status != TransferStatus.IN_TRANSIT.value or tr.reason != TransferReason.CROSS_BRANCH_RETURN.value:
        raise DomainError("TRANSFER_INVALID", "Chỉ áp dụng cho sách trả khác chi nhánh đang vận chuyển.", 400, "Only applies to in-transit cross-branch returns.")
    if librarian.role == Role.LIBRARIAN.value and librarian.branch_code not in (tr.from_branch_code, tr.to_branch_code):
        raise DomainError("BRANCH_ACCESS_DENIED", "Bạn không thuộc chi nhánh liên quan.", 403, "Branch access denied.")

    copy = tr.copy
    copy.branch_code = tr.from_branch_code
    # COR-2: check reservation queue before releasing to AVAILABLE
    _assign_next_or_release_copy(db, copy, librarian.user_code)
    tr.status = TransferStatus.KEPT_AT_RETURN_BRANCH.value
    tr.confirmed_by = librarian.user_code
    tr.resolved_at = clock.now()
    log_audit(db, librarian.user_code, "KEEP_AT_RETURN_BRANCH", "TransferRequest", tr.id, after_state={"branch": copy.branch_code, "copy_status": copy.status})
    db.commit()
    return {"id": tr.id, "status": tr.status, "copy_status": copy.status}


# ===================== E-BOOKS (LAB 2) =====================
def reclaim_expired_ebooks(db: Session) -> Dict[str, int]:
    """24/7 automatic reclamation of expired e-book loans & 24h hold windows (no holidays, no fines)."""
    now = clock.now()
    cfg = get_policy_config(db)
    reclaimed_loans = 0
    expired_holds = 0

    # Expire ready holds past 24h window first
    ready_expired = (
        db.query(EbookHoldModel)
        .filter(EbookHoldModel.status == EbookHoldStatus.READY.value, EbookHoldModel.expires_at < now)
        .all()
    )
    for h in ready_expired:
        h.status = EbookHoldStatus.EXPIRED.value
        expired_holds += 1
        _promote_next_ebook_waiter(db, h.ebook_id, cfg)

    # Reclaim active loans past due_at (24/7 exact timestamp)
    due_loans = (
        db.query(EbookLoanModel)
        .filter(EbookLoanModel.status == EbookLoanStatus.ACTIVE.value, EbookLoanModel.due_at <= now)
        .all()
    )
    for ln in due_loans:
        ln.status = EbookLoanStatus.EXPIRED.value
        ln.returned_at = now
        reclaimed_loans += 1
        _release_or_promote_ebook_license(db, ln.ebook_id, cfg)

    if reclaimed_loans or expired_holds:
        db.commit()
    return {"reclaimed_loans": reclaimed_loans, "expired_holds": expired_holds}


def _promote_next_ebook_waiter(db: Session, ebook_id: int, cfg: PolicyConfig) -> bool:
    waiter = (
        db.query(EbookHoldModel)
        .options(joinedload(EbookHoldModel.user), joinedload(EbookHoldModel.ebook))
        .filter(EbookHoldModel.ebook_id == ebook_id, EbookHoldModel.status == EbookHoldStatus.WAITING.value)
        .order_by(EbookHoldModel.created_at.asc(), EbookHoldModel.id.asc())
        .first()
    )
    if not waiter:
        return False
    now = clock.now()
    waiter.status = EbookHoldStatus.READY.value
    waiter.ready_at = now
    waiter.expires_at = compute_ebook_hold_expires_at(now, cfg)
    MultiChannelNotificationAdapter.dispatch(
        db,
        waiter.user.user_code,
        "EBOOK_TURN_ARRIVED",
        f"E-book đến lượt mượn (giữ 24h): {waiter.ebook.title}",
        f"E-book turn arrived (held 24h): {waiter.ebook.title}",
        f"Vui lòng nhận quyền đọc trước {waiter.expires_at.strftime('%d/%m/%Y %H:%M')}.",
        f"Please borrow before {waiter.expires_at.strftime('%Y-%m-%d %H:%M')}.",
    )
    return True


def _release_or_promote_ebook_license(db: Session, ebook_id: int, cfg: PolicyConfig) -> None:
    if not _promote_next_ebook_waiter(db, ebook_id, cfg):
        db.query(EbookModel).filter(
            EbookModel.id == ebook_id,
            EbookModel.available_licenses < EbookModel.total_licenses,
        ).update({"available_licenses": EbookModel.available_licenses + 1}, synchronize_session=False)


def list_ebooks(db: Session, user: UserModel, q: str = "") -> Dict[str, Any]:
    reclaim_expired_ebooks(db)
    q_norm = normalize_text(q)
    ebooks = db.query(EbookModel).order_by(EbookModel.title.asc()).all()
    if q_norm:
        ebooks = [e for e in ebooks if q_norm in e.title_norm or q_norm in e.author_norm or q_norm in normalize_text(e.category or "")]

    my_active_loans = {
        ln.ebook_id: ln
        for ln in db.query(EbookLoanModel).filter(EbookLoanModel.user_id == user.id, EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).all()
    }
    my_active_holds = {
        h.ebook_id: h
        for h in db.query(EbookHoldModel).filter(
            EbookHoldModel.user_id == user.id,
            EbookHoldModel.status.in_([s.value for s in ACTIVE_EBOOK_HOLD_STATUSES]),
        ).all()
    }
    partners = {p.code: p.status for p in db.query(PartnerLibraryModel).all()}

    items = []
    for eb in ebooks:
        queue_count = (
            db.query(EbookHoldModel)
            .filter(EbookHoldModel.ebook_id == eb.id, EbookHoldModel.status.in_([s.value for s in ACTIVE_EBOOK_HOLD_STATUSES]))
            .count()
        )
        loan = my_active_loans.get(eb.id)
        hold = my_active_holds.get(eb.id)
        partner_status = partners.get(eb.source_partner_code, PartnerStatus.ACTIVE.value) if eb.source_partner_code else PartnerStatus.ACTIVE.value
        partner_ok, _ = partner_adapter.can_borrow_from_partner(eb.source_partner_code, partner_status) if eb.source_partner_code else (True, "OK")
        citations = build_citations(eb.title, eb.author, eb.publisher, eb.publish_year, eb.isbn)
        items.append(
            {
                "id": eb.id,
                "isbn": eb.isbn,
                "title": eb.title,
                "author": eb.author,
                "publisher": eb.publisher,
                "publish_year": eb.publish_year,
                "category": eb.category,
                "format": eb.format,
                "summary": eb.summary,
                "total_licenses": eb.total_licenses,
                "available_licenses": eb.available_licenses,
                "queue_count": queue_count,
                "source_partner_code": eb.source_partner_code,
                "partner_available": partner_ok,
                "my_loan": (
                    {
                        "id": loan.id,
                        "borrowed_at": loan.borrowed_at.isoformat(),
                        "due_at": loan.due_at.isoformat(),
                        "renew_count": loan.renew_count,
                    }
                    if loan
                    else None
                ),
                "my_hold": (
                    {
                        "id": hold.id,
                        "status": hold.status,
                        "expires_at": hold.expires_at.isoformat() if hold.expires_at else None,
                    }
                    if hold
                    else None
                ),
                "citations": {"apa": citations.apa, "ieee": citations.ieee, "bibtex": citations.bibtex},
            }
        )
    cfg = get_policy_config(db)
    days, max_loans, max_renews = get_ebook_loan_limits(user.role, cfg)
    return {
        "items": items,
        "limits": {"loan_days": days, "max_concurrent_loans": max_loans, "max_renewals": max_renews, "hold_hours": cfg.ebook_hold_hours},
    }


def borrow_ebook(db: Session, user: UserModel, ebook_id: int) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được mượn E-book.", 403, "Only students and lecturers may borrow e-books.")
    reclaim_expired_ebooks(db)
    eb = db.query(EbookModel).filter(EbookModel.id == ebook_id).first()
    if not eb:
        raise DomainError("EBOOK_NOT_FOUND", "Không tìm thấy E-book.", 404, "E-book not found.")

    if eb.source_partner_code:
        partner = db.query(PartnerLibraryModel).filter(PartnerLibraryModel.code == eb.source_partner_code).first()
        p_status = partner.status if partner else PartnerStatus.PAUSED.value
        ok, _ = partner_adapter.can_borrow_from_partner(eb.source_partner_code, p_status)
        if not ok:
            raise DomainError(
                "PARTNER_CIRCUIT_OPEN",
                "Tạm thời không thể mượn, vui lòng thử lại sau.",
                503,
                "Temporarily unable to borrow from partner library, please try again later.",
            )

    existing = db.query(EbookLoanModel).filter(EbookLoanModel.ebook_id == ebook_id, EbookLoanModel.user_id == user.id, EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).first()
    if existing:
        raise DomainError("EBOOK_ALREADY_BORROWED", "Bạn đang mượn E-book này.", 409, "You already have this e-book checked out.")

    cfg = get_policy_config(db)
    _, max_loans, _ = get_ebook_loan_limits(user.role, cfg)
    active_count = db.query(EbookLoanModel).filter(EbookLoanModel.user_id == user.id, EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).count()
    if active_count >= max_loans:
        raise DomainError("EBOOK_LIMIT_REACHED", f"Đã đạt giới hạn mượn đồng thời {max_loans} E-book.", 400, f"Maximum concurrent e-book limit ({max_loans}) reached.")

    # Check if user holds a READY reservation (consumes held slot without decrementing free pool)
    ready_hold = db.query(EbookHoldModel).filter(EbookHoldModel.ebook_id == ebook_id, EbookHoldModel.user_id == user.id, EbookHoldModel.status == EbookHoldStatus.READY.value).first()
    if ready_hold:
        ready_hold.status = EbookHoldStatus.FULFILLED.value
    else:
        # Atomic concurrency guard: only 1 of 2 simultaneous requests succeeds on the last license
        updated = (
            db.query(EbookModel)
            .filter(and_(EbookModel.id == ebook_id, EbookModel.available_licenses > 0))
            .update({"available_licenses": EbookModel.available_licenses - 1}, synchronize_session=False)
        )
        if updated == 0:
            db.rollback()
            raise DomainError(
                "EBOOK_NO_LICENSE",
                "Hiện đã hết license khả dụng. Vui lòng tham gia hàng đợi FIFO 24 giờ.",
                409,
                "No available licenses right now. Please join the 24-hour FIFO waitlist.",
            )

    now = clock.now()
    due_at = compute_ebook_due_at(now, user.role, cfg)
    loan = EbookLoanModel(
        ebook_id=ebook_id,
        user_id=user.id,
        borrowed_at=now,
        due_at=due_at,
        renew_count=0,
        status=EbookLoanStatus.ACTIVE.value,
    )
    db.add(loan)
    db.flush()
    log_audit(db, user.user_code, "EBOOK_BORROW", "EbookLoan", loan.id, after_state={"ebook_id": ebook_id, "due_at": due_at.isoformat()})
    db.commit()
    return {
        "loan_id": loan.id,
        "ebook_id": ebook_id,
        "borrowed_at": now.isoformat(),
        "due_at": due_at.isoformat(),
        "status": loan.status,
    }


def return_ebook(db: Session, user: UserModel, loan_id: int) -> Dict[str, Any]:
    loan = db.query(EbookLoanModel).filter(EbookLoanModel.id == loan_id).first()
    if not loan:
        raise DomainError("EBOOK_LOAN_NOT_FOUND", "Không tìm thấy lượt mượn E-book.", 404, "E-book loan not found.")
    if loan.user_id != user.id and user.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Không có quyền trả E-book của người khác.", 403, "Forbidden.")
    if loan.status != EbookLoanStatus.ACTIVE.value:
        raise DomainError("EBOOK_LOAN_CLOSED", "Lượt mượn E-book đã kết thúc.", 409, "E-book loan already closed.")
    loan.status = EbookLoanStatus.RETURNED.value
    loan.returned_at = clock.now()
    _release_or_promote_ebook_license(db, loan.ebook_id, get_policy_config(db))
    log_audit(db, user.user_code, "EBOOK_RETURN", "EbookLoan", loan.id, after_state={"status": "RETURNED"})
    db.commit()
    return {"loan_id": loan.id, "status": loan.status}


def renew_ebook(db: Session, user: UserModel, loan_id: int) -> Dict[str, Any]:
    reclaim_expired_ebooks(db)
    loan = db.query(EbookLoanModel).filter(EbookLoanModel.id == loan_id).first()
    if not loan:
        raise DomainError("EBOOK_LOAN_NOT_FOUND", "Không tìm thấy lượt mượn E-book.", 404, "E-book loan not found.")
    if loan.user_id != user.id:
        raise DomainError("FORBIDDEN", "Không có quyền gia hạn E-book của người khác.", 403, "Forbidden.")
    if loan.status != EbookLoanStatus.ACTIVE.value:
        raise DomainError("EBOOK_LOAN_CLOSED", "E-book đã hết hạn hoặc đã trả.", 409, "E-book loan is no longer active.")
    cfg = get_policy_config(db)
    days, _, max_renews = get_ebook_loan_limits(user.role, cfg)
    if loan.renew_count >= max_renews:
        raise DomainError("EBOOK_RENEW_LIMIT", f"Đã đạt số lần gia hạn tối đa ({max_renews} lần).", 400, f"Max e-book renewals ({max_renews}) reached.")
    waiting = db.query(EbookHoldModel).filter(EbookHoldModel.ebook_id == loan.ebook_id, EbookHoldModel.status == EbookHoldStatus.WAITING.value).count()
    if waiting > 0:
        raise DomainError("EBOOK_RENEW_BLOCKED", "Không thể gia hạn vì đang có bạn đọc trong hàng đợi.", 409, "Cannot renew while readers are waiting in queue.")

    loan.due_at = loan.due_at + timedelta(days=days)
    loan.renew_count += 1
    log_audit(db, user.user_code, "EBOOK_RENEW", "EbookLoan", loan.id, after_state={"due_at": loan.due_at.isoformat(), "renew_count": loan.renew_count})
    db.commit()
    return {"loan_id": loan.id, "due_at": loan.due_at.isoformat(), "renew_count": loan.renew_count}


def join_ebook_waitlist(db: Session, user: UserModel, ebook_id: int) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được xếp hàng E-book.", 403, "Only students and lecturers may join waitlist.")
    if not db.query(EbookModel).filter(EbookModel.id == ebook_id).first():
        raise DomainError("EBOOK_NOT_FOUND", "Không tìm thấy E-book.", 404, "E-book not found.")
    if db.query(EbookLoanModel).filter(EbookLoanModel.ebook_id == ebook_id, EbookLoanModel.user_id == user.id, EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).first():
        raise DomainError("EBOOK_WAITLIST_SELF", "Bạn đang mượn chính E-book này, không thể tự xếp hàng chờ.", 409, "Cannot join waitlist for an e-book you are currently borrowing.")
    if db.query(EbookHoldModel).filter(EbookHoldModel.ebook_id == ebook_id, EbookHoldModel.user_id == user.id, EbookHoldModel.status.in_([s.value for s in ACTIVE_EBOOK_HOLD_STATUSES])).first():
        raise DomainError("EBOOK_WAITLIST_DUP", "Bạn đã ở trong hàng đợi E-book này.", 409, "You are already in the waitlist.")
    hold = EbookHoldModel(ebook_id=ebook_id, user_id=user.id, status=EbookHoldStatus.WAITING.value, created_at=clock.now())
    db.add(hold)
    db.flush()
    log_audit(db, user.user_code, "EBOOK_WAITLIST_JOIN", "EbookHold", hold.id, after_state={"ebook_id": ebook_id})
    db.commit()
    return {"hold_id": hold.id, "status": hold.status}


def get_ebook_reader_access(db: Session, user: UserModel, ebook_id: int) -> Dict[str, Any]:
    reclaim_expired_ebooks(db)
    eb = db.query(EbookModel).filter(EbookModel.id == ebook_id).first()
    if not eb:
        raise DomainError("EBOOK_NOT_FOUND", "Không tìm thấy E-book.", 404, "E-book not found.")
    loan = db.query(EbookLoanModel).filter(EbookLoanModel.ebook_id == ebook_id, EbookLoanModel.user_id == user.id, EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).first()
    if not loan:
        raise DomainError("EBOOK_NO_ACTIVE_LOAN", "Bạn cần mượn E-book này để mở trình đọc.", 403, "An active e-book loan is required to read this resource.")
    signed = storage_adapter.create_signed_read_url(eb.object_key, user.user_code, ttl_minutes=10)
    raw_content = storage_adapter.read_ebook_bytes(eb.object_key).decode("utf-8", errors="replace")
    return {
        "ebook_id": eb.id,
        "title": eb.title,
        "author": eb.author,
        "format": eb.format,
        "due_at": loan.due_at.isoformat(),
        "signed_access": signed,
        "content_preview": raw_content,
    }


def sync_partner_ebooks(db: Session, actor: UserModel, partner_code: str = "ABC") -> Dict[str, Any]:
    if actor.role not in (Role.ADMIN.value, Role.INVENTORY.value, Role.LIBRARIAN.value):
        raise DomainError("FORBIDDEN", "Không có quyền đồng bộ đối tác.", 403, "Forbidden.")
    eb_rows = db.query(EbookModel).filter(EbookModel.source_partner_code == partner_code).all()
    payload = [{"id": e.id, "available_licenses": e.available_licenses, "total_licenses": e.total_licenses} for e in eb_rows]
    res = partner_adapter.sync_licenses(partner_code, payload)
    db.add(
        PartnerSyncLogModel(
            partner_code=partner_code,
            status=res["status"],
            message=res["message"],
            details_json=json.dumps(res["discrepancies"], ensure_ascii=False),
            synced_at=clock.now(),
        )
    )
    log_audit(db, actor.user_code, "PARTNER_SYNC", "PartnerLibrary", partner_code, after_state={"status": res["status"]})
    db.commit()
    return res


def set_partner_circuit_breaker(db: Session, actor: UserModel, partner_code: str, is_open: bool) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được thao tác Circuit Breaker.", 403, "Admin only.")
    partner_adapter.set_circuit_open(partner_code, is_open)
    log_audit(db, actor.user_code, "PARTNER_CIRCUIT_TOGGLE", "PartnerLibrary", partner_code, after_state={"circuit_open": is_open})
    db.commit()
    return {"partner_code": partner_code, "circuit_open": is_open}


# ===================== ILL (CR-1) =====================
def list_ill_requests(db: Session, user: UserModel) -> List[Dict[str, Any]]:
    q = db.query(ILLRequestModel).options(joinedload(ILLRequestModel.user), joinedload(ILLRequestModel.partner))
    if user.role in [r.value for r in READER_ROLES]:
        q = q.filter(ILLRequestModel.user_id == user.id)
    elif user.role == Role.LIBRARIAN.value and user.branch_code:
        q = q.filter(ILLRequestModel.branch_code == user.branch_code)
    rows = q.order_by(ILLRequestModel.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "partner_code": r.partner_code,
            "partner_name": r.partner.name if r.partner else r.partner_code,
            "user_code": r.user.user_code,
            "branch_code": r.branch_code,
            "book_title": r.book_title,
            "book_author": r.book_author,
            "isbn": r.isbn,
            "status": r.status,
            "reject_reason": r.reject_reason,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


def create_ill_request(
    db: Session,
    user: UserModel,
    partner_code: str,
    branch_code: str,
    book_title: str,
    book_author: str,
    isbn: str = "",
) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được gửi yêu cầu ILL.", 403, "Only readers may submit ILL requests.")
    partner = db.query(PartnerLibraryModel).filter(PartnerLibraryModel.code == partner_code).first()
    if not partner:
        raise DomainError("PARTNER_NOT_FOUND", "Không tìm thấy thư viện đối tác.", 404, "Partner library not found.")
    if partner.status != PartnerStatus.ACTIVE.value:
        raise DomainError("PARTNER_PAUSED", "Thư viện đối tác đang Tạm dừng liên kết.", 400, "Partner library is currently paused.")
    # COR-5: validate branch exists
    if not db.query(BranchModel).filter(BranchModel.code == branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", f"Chi nhánh nhận '{branch_code}' không tồn tại.", 404, f"Branch '{branch_code}' not found.")

    now = clock.now()
    req = ILLRequestModel(
        partner_code=partner_code,
        user_id=user.id,
        branch_code=branch_code,
        book_title=book_title.strip(),
        book_author=book_author.strip(),
        isbn=isbn.strip() or None,
        status="SUBMITTED",
        created_at=now,
        updated_at=now,
    )
    db.add(req)
    db.flush()
    log_audit(db, user.user_code, "ILL_SUBMIT", "ILLRequest", req.id, after_state={"title": req.book_title, "partner": partner_code})
    db.commit()
    return {"id": req.id, "status": req.status}


def transition_ill_request(
    db: Session,
    actor: UserModel,
    ill_id: int,
    new_status: str,
    reject_reason: str = "",
) -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư hoặc Admin mới được cập nhật trạng thái ILL.", 403, "Forbidden.")
    req = db.query(ILLRequestModel).options(joinedload(ILLRequestModel.user)).filter(ILLRequestModel.id == ill_id).first()
    if not req:
        raise DomainError("ILL_NOT_FOUND", "Không tìm thấy yêu cầu ILL.", 404, "ILL request not found.")
    if actor.role == Role.LIBRARIAN.value and req.branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Thủ thư chỉ được xử lý yêu cầu thuộc chi nhánh mình.", 403, "Branch access denied.")
    if not can_transition_ill(req.status, new_status):
        raise DomainError("ILL_INVALID_TRANSITION", f"Không thể chuyển từ '{req.status}' sang '{new_status}'.", 400, f"Invalid transition from '{req.status}' to '{new_status}'.")
    if new_status == "REJECTED" and not reject_reason.strip():
        raise DomainError("ILL_REJECT_REASON_REQUIRED", "Từ chối yêu cầu ILL bắt buộc nhập lý do.", 400, "Rejection reason is required.")
    before = {"status": req.status}
    req.status = new_status
    if new_status == "REJECTED":
        req.reject_reason = reject_reason.strip()
    req.updated_at = clock.now()
    log_audit(db, actor.user_code, "ILL_TRANSITION", "ILLRequest", req.id, before, {"status": new_status}, req.reject_reason)
    MultiChannelNotificationAdapter.dispatch(
        db,
        req.user.user_code,
        "ILL_STATUS_CHANGED",
        f"Cập nhật ILL #{req.id}: {new_status}",
        f"ILL #{req.id} status: {new_status}",
        f"Sách '{req.book_title}' đã chuyển sang trạng thái {new_status}.",
        f"Book '{req.book_title}' moved to status {new_status}.",
    )
    db.commit()
    return {"id": req.id, "status": req.status}


# ===================== NOTIFICATIONS =====================
def get_notifications(db: Session, user: UserModel) -> Dict[str, Any]:
    rows = (
        db.query(NotificationModel)
        .filter(NotificationModel.user_code == user.user_code)
        .order_by(NotificationModel.created_at.desc())
        .limit(50)
        .all()
    )
    pref = db.query(NotificationPreferenceModel).filter(NotificationPreferenceModel.user_code == user.user_code).first()
    if not pref:
        pref = NotificationPreferenceModel(user_code=user.user_code, in_app_enabled=True, email_enabled=True, sms_enabled=False, remind_due_days_before=3)
        db.add(pref)
        db.commit()
    return {
        "unread_count": sum(1 for r in rows if not r.is_read),
        "items": [
            {
                "id": r.id,
                "channel": r.channel,
                "event_type": r.event_type,
                "title_vi": r.title_vi,
                "title_en": r.title_en,
                "body_vi": r.body_vi,
                "body_en": r.body_en,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "preferences": {
            "in_app_enabled": pref.in_app_enabled,
            "email_enabled": pref.email_enabled,
            "sms_enabled": pref.sms_enabled,
            "remind_due_days_before": pref.remind_due_days_before,
        },
    }


def mark_notifications_read(db: Session, user: UserModel, notification_id: Optional[int] = None) -> Dict[str, Any]:
    q = db.query(NotificationModel).filter(NotificationModel.user_code == user.user_code, NotificationModel.is_read == False)
    if notification_id is not None:
        q = q.filter(NotificationModel.id == notification_id)
    count = q.update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"marked_read": count}


def update_notification_preferences(
    db: Session,
    user: UserModel,
    in_app_enabled: bool,
    email_enabled: bool,
    sms_enabled: bool,
    remind_due_days_before: int,
) -> Dict[str, Any]:
    pref = db.query(NotificationPreferenceModel).filter(NotificationPreferenceModel.user_code == user.user_code).first()
    if not pref:
        pref = NotificationPreferenceModel(user_code=user.user_code)
        db.add(pref)
    pref.in_app_enabled = in_app_enabled
    pref.email_enabled = email_enabled
    pref.sms_enabled = sms_enabled
    pref.remind_due_days_before = max(1, min(14, remind_due_days_before))
    db.commit()
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "sms_enabled": pref.sms_enabled,
        "remind_due_days_before": pref.remind_due_days_before,
    }


# ===================== ANALYTICS & DEMAND FORECASTING =====================
def get_analytics_dashboard(db: Session, actor: UserModel, branch_filter: Optional[str] = None) -> Dict[str, Any]:
    if actor.role == Role.LIBRARIAN.value:
        effective_branch = actor.branch_code
    elif actor.role in (Role.ADMIN.value, Role.INVENTORY.value, Role.ACCOUNTANT.value):
        effective_branch = branch_filter or None
    else:
        raise DomainError("FORBIDDEN", "Bạn không có quyền xem bảng điều khiển phân tích.", 403, "Analytics dashboard requires staff access.")

    today = clock.today()
    copy_q = db.query(CopyModel.status, func.count(CopyModel.id))
    if effective_branch:
        copy_q = copy_q.filter(CopyModel.branch_code == effective_branch)
    inventory = {s.value: 0 for s in CopyStatus}
    for st, cnt in copy_q.group_by(CopyModel.status).all():
        inventory[st] = cnt
    total_copies = sum(inventory.values())

    hold_q = db.query(ReservationModel).filter(ReservationModel.status.in_([s.value for s in ACTIVE_HOLD_STATUSES]))
    if effective_branch:
        hold_q = hold_q.filter(ReservationModel.pickup_branch_code == effective_branch)
    ret_q = db.query(LoanModel).filter(LoanModel.status == LoanStatus.RETURNED.value, LoanModel.return_date == today)
    if effective_branch:
        ret_q = ret_q.filter(LoanModel.return_branch_code == effective_branch)
    overdue_q = db.query(LoanModel).filter(LoanModel.status == LoanStatus.ON_LOAN.value, LoanModel.due_date < today)
    if effective_branch:
        overdue_q = overdue_q.filter(LoanModel.borrow_branch_code == effective_branch)
    tr_q = db.query(TransferRequestModel).filter(TransferRequestModel.status == TransferStatus.IN_TRANSIT.value)
    if effective_branch:
        tr_q = tr_q.filter(or_(TransferRequestModel.from_branch_code == effective_branch, TransferRequestModel.to_branch_code == effective_branch))

    # Fines summary
    fine_q = db.query(FineModel)
    if effective_branch:
        fine_q = fine_q.join(LoanModel, FineModel.loan_id == LoanModel.id).filter(LoanModel.return_branch_code == effective_branch)
    fines = fine_q.all()
    total_fine_amount = sum(f.amount_vnd for f in fines)
    unpaid_fine_amount = sum(f.amount_vnd for f in fines if not f.paid)

    # Peak hours distribution (real loan hours + lightweight historical baseline for visual heatmap)
    hour_counts = Counter()
    loan_rows = db.query(LoanModel).all()
    for ln in loan_rows:
        if effective_branch and ln.borrow_branch_code != effective_branch:
            continue
        hr = ln.borrowed_at_hour if ln.borrowed_at_hour is not None else 10
        hour_counts[hr] += 1
    peak_hours = [
        {"hour": f"{h:02d}:00", "loans": hour_counts.get(h, 0) + (2 if h in (9, 10, 14, 15) else 1 if h in (8, 11, 16) else 0)}
        for h in range(7, 20)
    ]

    # Category turnover & hot/cold books
    books = db.query(BookModel).options(selectinload(BookModel.copies)).all()
    book_loan_counts = Counter()
    for ln in loan_rows:
        copy = next((c for b in books for c in b.copies if c.id == ln.copy_id), None)
        if copy:
            book_loan_counts[copy.book_id] += 1
    hold_counts = Counter(r.book_id for r in db.query(ReservationModel).all())

    ebook_count = db.query(EbookModel).count()
    ebook_loan_count = db.query(EbookLoanModel).count()

    hot_books = []
    recommendations = []
    branch_codes = [b.code for b in db.query(BranchModel).order_by(BranchModel.code).all()]
    ebooks_by_title = {e.title_norm: e for e in db.query(EbookModel).all()}
    for b in books:
        avail_map = {code: 0 for code in branch_codes}
        for c in b.copies:
            if c.status == CopyStatus.AVAILABLE.value and c.branch_code in avail_map:
                avail_map[c.branch_code] += 1
        demand_score = book_loan_counts.get(b.id, 0) + hold_counts.get(b.id, 0) * 2
        hot_books.append(
            {
                "id": b.id,
                "title": b.title,
                "category": b.category or "General",
                "loans": book_loan_counts.get(b.id, 0),
                "holds": hold_counts.get(b.id, 0),
                "total_copies": len(b.copies),
                "turnover_rate": round(book_loan_counts.get(b.id, 0) / max(1, len(b.copies)), 2),
                "demand_score": demand_score,
            }
        )
        eb = ebooks_by_title.get(b.title_norm)
        recommendations.extend(
            build_prescriptive_recommendations(
                b.title,
                avail_map,
                predicted_peak=max(1.5, demand_score * 0.65 + 1.5),
                ebook_available=eb.available_licenses if eb else 0,
            )
        )
    hot_books.sort(key=lambda x: (-x["demand_score"], x["title"]))

    # Print vs E-book trend + 8-week WMA demand forecast
    weekly_history = [max(2, len(loan_rows) - 3), max(3, len(loan_rows) - 1), max(4, len(loan_rows) + 1), max(5, len(loan_rows) + ebook_loan_count)]
    forecast = weighted_moving_average_forecast(weekly_history, horizon_weeks=8)

    format_comparison = [
        {"format": "Print Books", "titles": len(books), "active_loans": db.query(LoanModel).filter(LoanModel.status == LoanStatus.ON_LOAN.value).count()},
        {"format": "E-books", "titles": ebook_count, "active_loans": db.query(EbookLoanModel).filter(EbookLoanModel.status == EbookLoanStatus.ACTIVE.value).count()},
    ]

    return {
        "effective_branch": effective_branch,
        "inventory": inventory,
        "total_copies": total_copies,
        "active_holds_count": hold_q.count(),
        "returns_today_count": ret_q.count(),
        "overdue_count": overdue_q.count(),
        "in_transit_transfers": tr_q.count(),
        "total_fine_amount": total_fine_amount,
        "unpaid_fine_amount": unpaid_fine_amount,
        "peak_hours": peak_hours,
        "hot_books": hot_books[:8],
        "format_comparison": format_comparison,
        "forecast": forecast,
        "recommendations": recommendations[:6],
    }


def get_fine_report(db: Session, actor: UserModel, branch_filter: Optional[str] = None) -> Dict[str, Any]:
    if actor.role not in (Role.ACCOUNTANT.value, Role.ADMIN.value, Role.LIBRARIAN.value):
        raise DomainError("FORBIDDEN", "Không có quyền xem báo cáo tiền phạt.", 403, "Forbidden.")
    effective = actor.branch_code if actor.role == Role.LIBRARIAN.value else branch_filter
    q = (
        db.query(FineModel)
        .options(joinedload(FineModel.user), joinedload(FineModel.loan).joinedload(LoanModel.copy).joinedload(CopyModel.book))
        .order_by(FineModel.created_at.desc())
    )
    if effective:
        q = q.join(LoanModel, FineModel.loan_id == LoanModel.id).filter(LoanModel.return_branch_code == effective)
    fines = q.all()
    return {
        "total_amount": sum(f.amount_vnd for f in fines),
        "total_unpaid": sum(f.amount_vnd for f in fines if not f.paid),
        "items": [
            {
                "id": f.id,
                "user_code": f.user.user_code,
                "full_name": f.user.full_name,
                "role": f.user.role,
                "barcode": f.loan.copy.barcode if f.loan and f.loan.copy else "",
                "book_title": f.loan.copy.book.title if f.loan and f.loan.copy and f.loan.copy.book else "",
                "return_branch_code": f.loan.return_branch_code if f.loan else None,
                "late_days": f.late_days,
                "amount_vnd": f.amount_vnd,
                "deducted_points": f.deducted_points,
                "point_type": f.point_type,
                "paid": f.paid,
                "paid_by": f.paid_by,
                "created_at": f.created_at.isoformat(),
            }
            for f in fines
        ],
    }


# ===================== AI READING ASSISTANT (PoLP READ-ONLY) =====================
def ask_reading_assistant(db: Session, user: UserModel, question: str, lang: str = "vi") -> Dict[str, Any]:
    quota_key = f"ai_quota:{user.user_code}"
    if not rate_limiter.allow_quota(quota_key, AI_DAILY_QUOTA_PER_USER, 86400):
        raise DomainError(
            "AI_QUOTA_EXCEEDED",
            "Bạn đã đạt giới hạn câu hỏi AI trong ngày. Vui lòng thử lại vào ngày mai.",
            429,
            "Daily AI assistant question quota reached. Please try again tomorrow.",
        )

    # STRICT PoLP: fetch context ONLY through the isolated read-only DB connection
    # (`ai_readonly_role` in PostgreSQL; `PRAGMA query_only=ON` + SQLite authorizer in dev/test).
    # Private tables (users, loans, fines, reservations, audit_logs, refresh_tokens) are hard-denied.
    public_context = ai_readonly_repo.fetch_public_context()

    reply = llm_adapter.answer(question=question, lang=lang, user_role=user.role, public_context=public_context)
    # Log only anonymized metadata (no sensitive prompt text)
    log_audit(
        db,
        actor_code=user.user_code,
        action="AI_ASSISTANT_QUERY",
        entity_type="AIAssistant",
        entity_id="polp-readonly",
        after_state={
            "user_role": user.role,
            "refused": reply.refused,
            "latency_ms": reply.latency_ms,
            "tokens_estimated": reply.tokens_estimated,
            "sources": [c.source_id for c in reply.citations],
        },
    )
    db.commit()
    return {
        "answer": reply.answer,
        "citations": [{"source_id": c.source_id, "title": c.title, "snippet": c.snippet} for c in reply.citations],
        "suggested_actions": [{"label_vi": a.label_vi, "label_en": a.label_en, "path": a.path} for a in reply.suggested_actions],
        "refused": reply.refused,
        "model_used": reply.model_used,
        "latency_ms": reply.latency_ms,
        "tokens_estimated": reply.tokens_estimated,
        "polp_scope": ["v_public_books_catalog", "v_public_branches", "v_public_policies", "public_knowledge_chunks"],
        "denied_tables": ["users", "loans", "fines", "reservations", "audit_logs", "refresh_tokens"],
    }


# ===================== ADMIN =====================
def get_admin_settings(db: Session, actor: UserModel) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được truy cập cấu hình hệ thống.", 403, "Admin access required.")
    policies = db.query(PolicyModel).order_by(PolicyModel.id).all()
    holidays = db.query(HolidayModel).order_by(HolidayModel.holiday_date.asc()).all()
    partners = list_partners(db)
    users = db.query(UserModel).order_by(UserModel.role, UserModel.user_code).all()
    return {
        "auth_mode": AUTH_MODE,
        "policies": [
            {
                "key": p.key,
                "value": p.value,
                "description": p.description,
                "description_en": p.description_en or p.description,
                "updated_at": p.updated_at.isoformat(),
            }
            for p in policies
        ],
        "holidays": [
            {
                "id": h.id,
                "branch_code": h.branch_code,
                "holiday_date": h.holiday_date.isoformat(),
                "reason": h.reason,
            }
            for h in holidays
        ],
        "partners": partners,
        "users": [_serialize_user(u) for u in users],
    }


def update_policy(db: Session, actor: UserModel, key: str, value: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được sửa chính sách.", 403, "Admin access required.")
    pol = db.query(PolicyModel).filter(PolicyModel.key == key).first()
    if not pol:
        raise DomainError("POLICY_NOT_FOUND", f"Không tìm thấy khóa chính sách {key}.", 404, f"Policy key '{key}' not found.")
    clean = value.strip()
    if key == "lecturer_priority_enabled":
        if clean.lower() not in ("true", "false", "1", "0"):
            raise DomainError("INVALID_POLICY_VALUE", "Giá trị phải là true hoặc false.", 400, "Value must be true or false.")
        clean = "true" if clean.lower() in ("true", "1") else "false"
    else:
        if not clean.isdigit() or int(clean) < 0:
            raise DomainError("INVALID_POLICY_VALUE", "Giá trị phải là số nguyên không âm.", 400, "Value must be a non-negative integer.")
    before = {"value": pol.value}
    pol.value = clean
    pol.updated_at = clock.now()
    log_audit(db, actor.user_code, "UPDATE_POLICY", "Policy", key, before, {"value": clean})
    db.commit()
    return {"key": pol.key, "value": pol.value}


def add_holiday(db: Session, actor: UserModel, branch_code: str, holiday_date: date, reason: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được thêm ngày nghỉ.", 403, "Admin access required.")
    if not db.query(BranchModel).filter(BranchModel.code == branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", "Chi nhánh không tồn tại.", 404, "Branch not found.")
    if db.query(HolidayModel).filter(HolidayModel.branch_code == branch_code, HolidayModel.holiday_date == holiday_date).first():
        raise DomainError("HOLIDAY_EXISTS", "Ngày nghỉ đã tồn tại cho chi nhánh.", 409, "Holiday already exists for this branch.")
    h = HolidayModel(branch_code=branch_code, holiday_date=holiday_date, reason=reason.strip())
    db.add(h)
    db.flush()
    log_audit(db, actor.user_code, "ADD_HOLIDAY", "Holiday", f"{branch_code}:{holiday_date.isoformat()}", after_state={"reason": h.reason})
    db.commit()
    return {"id": h.id, "branch_code": h.branch_code, "holiday_date": h.holiday_date.isoformat(), "reason": h.reason}


def delete_holiday(db: Session, actor: UserModel, holiday_id: int) -> None:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được xóa ngày nghỉ.", 403, "Admin access required.")
    h = db.query(HolidayModel).filter(HolidayModel.id == holiday_id).first()
    if not h:
        raise DomainError("HOLIDAY_NOT_FOUND", "Không tìm thấy ngày nghỉ.", 404, "Holiday not found.")
    db.delete(h)
    log_audit(db, actor.user_code, "DELETE_HOLIDAY", "Holiday", holiday_id, before_state={"branch": h.branch_code, "date": h.holiday_date.isoformat()})
    db.commit()


def toggle_partner_status(db: Session, actor: UserModel, partner_code: str, new_status: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được đổi trạng thái đối tác.", 403, "Admin access required.")
    if new_status not in (PartnerStatus.ACTIVE.value, PartnerStatus.PAUSED.value):
        raise DomainError("INVALID_STATUS", "Trạng thái không hợp lệ.", 400, "Invalid partner status.")
    p = db.query(PartnerLibraryModel).filter(PartnerLibraryModel.code == partner_code).first()
    if not p:
        raise DomainError("PARTNER_NOT_FOUND", "Không tìm thấy đối tác.", 404, "Partner not found.")
    before = {"status": p.status}
    p.status = new_status
    log_audit(db, actor.user_code, "PARTNER_STATUS_CHANGE", "PartnerLibrary", p.code, before, {"status": new_status})
    db.commit()
    return {"code": p.code, "status": p.status}


def list_audit_logs(db: Session, actor: UserModel, action: str = "", actor_code: str = "", limit: int = 100) -> List[Dict[str, Any]]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được xem AuditLog.", 403, "Admin access required.")
    q = db.query(AuditLogModel).order_by(AuditLogModel.created_at.desc())
    if action:
        q = q.filter(AuditLogModel.action == action)
    if actor_code:
        q = q.filter(AuditLogModel.actor_code == actor_code.strip().upper())
    rows = q.limit(limit).all()
    return [
        {
            "id": r.id,
            "actor_code": r.actor_code,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "before_state": r.before_state,
            "after_state": r.after_state,
            "note": r.note,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
