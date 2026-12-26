"""E-books (Lab 2 — 24/7 license locking, FIFO waitlist, partner circuit breaker) use cases."""
import json
from datetime import timedelta
from typing import Any, Dict

from sqlalchemy import and_
from sqlalchemy.orm import Session, joinedload

from backend.src.adapters.outbound.notifications import MultiChannelNotificationAdapter
from backend.src.adapters.outbound.persistence.models import (
    EbookHoldModel,
    EbookLoanModel,
    EbookModel,
    PartnerLibraryModel,
    PartnerSyncLogModel,
    UserModel,
)
from backend.src.application.use_cases.common import (
    clock,
    get_policy_config,
    log_audit,
    partner_adapter,
    storage_adapter,
)
from backend.src.domain.entities import PolicyConfig
from backend.src.domain.enums import (
    ACTIVE_EBOOK_HOLD_STATUSES,
    EbookHoldStatus,
    EbookLoanStatus,
    PartnerStatus,
    READER_ROLES,
    Role,
)
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.citations import build_citations
from backend.src.domain.rules.ebook_license_rule import (
    compute_ebook_due_at,
    compute_ebook_hold_expires_at,
    get_ebook_loan_limits,
)
from backend.src.domain.rules.text_norm import normalize_text


def reclaim_expired_ebooks(db: Session) -> Dict[str, int]:
    """24/7 automatic reclamation of expired e-book loans & 24h hold windows (no holidays, no fines)."""
    now = clock.now()
    cfg = get_policy_config(db)
    reclaimed_loans = 0
    expired_holds = 0

    ready_expired = (
        db.query(EbookHoldModel)
        .filter(EbookHoldModel.status == EbookHoldStatus.READY.value, EbookHoldModel.expires_at < now)
        .all()
    )
    for h in ready_expired:
        h.status = EbookHoldStatus.EXPIRED.value
        expired_holds += 1
        _promote_next_ebook_waiter(db, h.ebook_id, cfg)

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

    ready_hold = db.query(EbookHoldModel).filter(EbookHoldModel.ebook_id == ebook_id, EbookHoldModel.user_id == user.id, EbookHoldModel.status == EbookHoldStatus.READY.value).first()
    if ready_hold:
        ready_hold.status = EbookHoldStatus.FULFILLED.value
    else:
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

