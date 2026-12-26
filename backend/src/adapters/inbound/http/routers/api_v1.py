"""FastAPI /api/v1/* REST router consolidating all v2.0 Hexagonal endpoints."""
import csv
import io
from datetime import date
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session

from backend.src.adapters.inbound.http.deps import get_current_user, get_lang, require_roles
from backend.src.adapters.inbound.http.schemas import (
    AddBookRequest,
    AdminCreateUserRequest,
    AssistantQueryRequest,
    ChangePasswordRequest,
    CheckoutRequest,
    CircuitBreakerRequest,
    CreateTransferRequest,
    HolidayAddRequest,
    ILLCreateRequest,
    ILLTransitionRequest,
    LanguageRequest,
    LoginRequest,
    MarkLostRequest,
    NotificationPrefRequest,
    PartnerStatusRequest,
    PolicyUpdateRequest,
    QRVerifyRequest,
    RegisterRequest,
    ReserveRequest,
    ReturnRequest,
)
from backend.src.adapters.outbound.persistence.database import get_db
from backend.src.adapters.outbound.persistence.models import UserModel
from backend.src.application import services as svc
from backend.src.bootstrap.config import COOKIE_SECURE, REFRESH_TOKEN_TTL_SECONDS
from backend.src.domain.enums import Role
from backend.src.domain.exceptions import DomainError

router = APIRouter(prefix="/api/v1")


# ---------- AUTH ----------
@router.get("/auth/oidc/config", tags=["auth"])
def oidc_config():
    return svc.get_oidc_status()


@router.post("/auth/register", tags=["auth"])
def register(body: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    result = svc.register_user(
        db,
        user_code=body.user_code,
        full_name=body.full_name,
        email=body.email,
        password=body.password,
        role=body.role,
        phone=body.phone,
        client_ip=ip,
    )
    response.set_cookie(
        key="lib_v2_access",
        value=result["access_token"],
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=900,
    )
    response.set_cookie(
        key="lib_v2_refresh",
        value=result["refresh_token"],
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=REFRESH_TOKEN_TTL_SECONDS,
    )
    return result


@router.post("/auth/login", tags=["auth"])
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    result = svc.login_user(db, body.user_code, body.password, ip)
    response.set_cookie(
        key="lib_v2_access",
        value=result["access_token"],
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=900,
    )
    response.set_cookie(
        key="lib_v2_refresh",
        value=result["refresh_token"],
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=REFRESH_TOKEN_TTL_SECONDS,
    )
    return result


@router.post("/auth/refresh", tags=["auth"])
def refresh(
    response: Response,
    refresh_cookie: Optional[str] = Cookie(default=None, alias="lib_v2_refresh"),
    db: Session = Depends(get_db),
):
    result = svc.refresh_session(db, refresh_cookie or "")
    response.set_cookie("lib_v2_access", result["access_token"], httponly=True, samesite="lax", secure=COOKIE_SECURE, max_age=900)
    response.set_cookie("lib_v2_refresh", result["refresh_token"], httponly=True, samesite="lax", secure=COOKIE_SECURE, max_age=REFRESH_TOKEN_TTL_SECONDS)
    return result


@router.post("/auth/logout", tags=["auth"])
def logout(
    response: Response,
    refresh_cookie: Optional[str] = Cookie(default=None, alias="lib_v2_refresh"),
    db: Session = Depends(get_db),
):
    svc.revoke_refresh_token(db, refresh_cookie)
    response.delete_cookie("lib_v2_access")
    response.delete_cookie("lib_v2_refresh")
    return {"ok": True}


@router.get("/auth/me", tags=["auth"])
def me(user: UserModel = Depends(get_current_user)):
    return svc._serialize_user(user)


@router.post("/auth/change-password", tags=["auth"])
def change_password(body: ChangePasswordRequest, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.change_password(db, user, body.old_password, body.new_password)
    return {"ok": True}


@router.patch("/auth/language", tags=["auth"])
def set_language(body: LanguageRequest, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.update_user_language(db, user, body.language)


@router.get("/auth/qr-card", tags=["auth"])
def qr_card(user: UserModel = Depends(get_current_user)):
    return svc.get_dynamic_qr_card(user)


@router.post("/auth/qr-card/verify", tags=["auth"])
def qr_verify(body: QRVerifyRequest, _staff: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value))):
    return svc.verify_qr_card(body.token)


# ---------- PUBLIC INFO ----------
@router.get("/branches", tags=["catalog"])
def branches(db: Session = Depends(get_db)):
    return svc.list_branches(db)


@router.get("/partners", tags=["catalog"])
def partners(db: Session = Depends(get_db)):
    return svc.list_partners(db)


@router.get("/public/help", tags=["public"])
def public_help(db: Session = Depends(get_db)):
    cfg = svc.get_policy_config(db)
    return {
        "branches": svc.list_branches(db),
        "partners": svc.list_partners(db),
        "policies": {
            "student_loan_months": cfg.student_loan_months,
            "student_max_books": cfg.student_max_books,
            "student_fine_per_day": cfg.student_fine_per_day,
            "student_fine_cap": cfg.student_fine_cap,
            "student_deduct_points": cfg.student_deduct_points,
            "lecturer_loan_months": cfg.lecturer_loan_months,
            "lecturer_max_books": cfg.lecturer_max_books,
            "lecturer_max_renewals": cfg.lecturer_max_renewals,
            "lecturer_deduct_points": cfg.lecturer_deduct_points,
            "hold_expiry_days": cfg.hold_expiry_days,
            "ebook_student_loan_days": cfg.ebook_student_loan_days,
            "ebook_student_max_loans": cfg.ebook_student_max_loans,
            "ebook_student_max_renewals": cfg.ebook_student_max_renewals,
            "ebook_lecturer_loan_days": cfg.ebook_lecturer_loan_days,
            "ebook_lecturer_max_loans": cfg.ebook_lecturer_max_loans,
            "ebook_lecturer_max_renewals": cfg.ebook_lecturer_max_renewals,
            "ebook_hold_hours": cfg.ebook_hold_hours,
        },
    }


# ---------- CATALOG & SEARCH ----------
@router.get("/books", tags=["catalog"])
def search_books(
    q: str = Query(default=""),
    branch: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    mode: str = Query(default="hybrid"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    _user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return svc.search_catalog(db, q=q, branch_code=branch, category=category, mode=mode, page=page, limit=limit)


@router.get("/books/{book_id}", tags=["catalog"])
def book_detail(book_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_book_detail(db, book_id, viewer=user)


@router.post("/books/{book_id}/reserve", tags=["reservations"])
def reserve(book_id: int, body: ReserveRequest, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.reserve_book(db, user, book_id, body.pickup_branch_code)


@router.get("/copies/lookup/{barcode}", tags=["catalog"])
def lookup_barcode(barcode: str, _user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.lookup_by_barcode(db, barcode)


@router.get("/inventory/copies", tags=["inventory"])
def inventory_copies(
    branch: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=100, ge=1, le=200),
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ACCOUNTANT.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    effective = actor.branch_code if actor.role == Role.LIBRARIAN.value else branch
    return svc.list_copies(db, branch_code=effective, status=status, page=page, limit=limit)


@router.post("/inventory/books", tags=["inventory"])
def add_book(
    body: AddBookRequest,
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.add_book_and_copy(
        db, actor, body.isbn, body.title, body.author, body.branch_code,
        body.barcode, body.shelf_location, body.category, body.summary,
        body.publisher, body.publish_year,
    )


@router.post("/copies/{copy_id}/lost", tags=["inventory"])
def mark_lost(
    copy_id: int,
    body: MarkLostRequest,
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.mark_copy_lost(db, actor, copy_id, body.note)


# ---------- READER ----------
@router.get("/reader/overview", tags=["reader"])
def reader_overview(user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_reader_overview(db, user)


@router.post("/loans/{loan_id}/renew", tags=["reader"])
def renew(loan_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.renew_loan(db, user, loan_id)


@router.post("/reservations/{res_id}/cancel", tags=["reservations"])
def cancel_hold(res_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.cancel_reservation(db, user, res_id)


# ---------- CIRCULATION DESK ----------
@router.get("/desk/overview", tags=["circulation"])
def desk_overview(
    branch: Optional[str] = Query(default=None),
    librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.get_desk_overview(db, librarian, branch_override=branch)


@router.get("/desk/checkout/preview", tags=["circulation"])
def checkout_preview(
    borrower_code: str = Query(...),
    barcode: str = Query(...),
    librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.preview_checkout(db, librarian, borrower_code, barcode)


@router.post("/desk/checkout", tags=["circulation"])
def checkout(body: CheckoutRequest, librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.checkout_book(db, librarian, body.borrower_code, body.barcode, body.idempotency_key)


@router.get("/desk/return/preview/{barcode}", tags=["circulation"])
def return_preview(
    barcode: str,
    return_date: Optional[str] = Query(default=None),
    librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    parsed: Optional[date] = None
    if return_date and return_date.strip():
        try:
            parsed = date.fromisoformat(return_date.strip())
        except ValueError:
            raise DomainError("INVALID_DATE", "Định dạng ngày không hợp lệ (YYYY-MM-DD).", 400, "Invalid date format (YYYY-MM-DD).")
    return svc.preview_return(db, librarian, barcode, parsed)


@router.post("/desk/return", tags=["circulation"])
def return_book(body: ReturnRequest, librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    parsed: Optional[date] = None
    if body.return_date and body.return_date.strip():
        try:
            parsed = date.fromisoformat(body.return_date.strip())
        except ValueError:
            raise DomainError("INVALID_DATE", "Định dạng ngày không hợp lệ (YYYY-MM-DD).", 400, "Invalid date format (YYYY-MM-DD).")
    return svc.return_book(db, librarian, body.barcode, parsed, body.return_note, body.condition)


@router.post("/transfers", tags=["circulation"])
def create_transfer(body: CreateTransferRequest, librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.create_transfer(db, librarian, body.reservation_id, body.copy_id)


@router.post("/transfers/{transfer_id}/receive", tags=["circulation"])
def receive_transfer(transfer_id: int, librarian: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.confirm_transfer_received(db, librarian, transfer_id)


@router.post("/transfers/{transfer_id}/keep", tags=["circulation"])
def keep_transfer(transfer_id: int, actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.keep_transfer_at_return_branch(db, actor, transfer_id)


@router.post("/fines/{fine_id}/pay", tags=["circulation"])
def pay_fine(fine_id: int, actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ACCOUNTANT.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.pay_fine(db, actor, fine_id)


@router.post("/reservations/expire", tags=["circulation"])
def expire_holds(actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    count = svc.expire_holds(db, actor.user_code)
    return {"expired_count": count}


# ---------- E-BOOKS LAB 2 ----------
@router.get("/ebooks", tags=["ebooks"])
def list_ebooks(q: str = Query(default=""), user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_ebooks(db, user, q=q)


@router.post("/ebooks/{ebook_id}/borrow", tags=["ebooks"])
def borrow_ebook(ebook_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.borrow_ebook(db, user, ebook_id)


@router.post("/ebook-loans/{loan_id}/return", tags=["ebooks"])
def return_ebook(loan_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.return_ebook(db, user, loan_id)


@router.post("/ebook-loans/{loan_id}/renew", tags=["ebooks"])
def renew_ebook(loan_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.renew_ebook(db, user, loan_id)


@router.post("/ebooks/{ebook_id}/waitlist", tags=["ebooks"])
def join_waitlist(ebook_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.join_ebook_waitlist(db, user, ebook_id)


@router.get("/ebooks/{ebook_id}/read", tags=["ebooks"])
def read_ebook(ebook_id: int, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_ebook_reader_access(db, user, ebook_id)


@router.get("/ebooks/stream", tags=["ebooks"], response_class=PlainTextResponse)
def stream_ebook(token: str = Query(...)):
    payload = svc.storage_adapter.verify_signed_token(token)
    if not payload:
        raise DomainError("SIGNED_URL_EXPIRED", "Đường dẫn đọc E-book đã hết hạn.", 403, "Signed e-book reader URL has expired.")
    return svc.storage_adapter.read_ebook_bytes(payload["key"]).decode("utf-8", errors="replace")


@router.post("/ebooks/partner/{partner_code}/sync", tags=["ebooks"])
def sync_partner(partner_code: str, actor: UserModel = Depends(require_roles(Role.ADMIN.value, Role.INVENTORY.value, Role.LIBRARIAN.value)), db: Session = Depends(get_db)):
    return svc.sync_partner_ebooks(db, actor, partner_code)


# ---------- ILL CR-1 ----------
@router.get("/ill/partner-catalog", tags=["ill"])
def ill_partner_catalog(
    q: str = Query(default=""),
    partner_code: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    _user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return svc.browse_partner_catalog(db, q=q, partner_code=partner_code, category=category)


@router.get("/ill/partner-orders", tags=["ill"])
def ill_partner_orders(
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value, Role.INVENTORY.value)),
):
    return svc.get_partner_orders(actor)


@router.get("/ill", tags=["ill"])
def list_ill(user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_ill_requests(db, user)


@router.post("/ill", tags=["ill"])
def create_ill(body: ILLCreateRequest, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.create_ill_request(db, user, body.partner_code, body.branch_code, body.book_title, body.book_author, body.isbn)


@router.post("/ill/{ill_id}/transition", tags=["ill"])
def transition_ill(ill_id: int, body: ILLTransitionRequest, actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.transition_ill_request(db, actor, ill_id, body.new_status, body.reject_reason)


# ---------- NOTIFICATIONS ----------
@router.get("/notifications", tags=["notifications"])
def notifications(user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_notifications(db, user)


@router.post("/notifications/read", tags=["notifications"])
def read_notifications(notification_id: Optional[int] = Query(default=None), user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.mark_notifications_read(db, user, notification_id)


@router.put("/notifications/preferences", tags=["notifications"])
def update_notif_prefs(body: NotificationPrefRequest, user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.update_notification_preferences(
        db, user, body.in_app_enabled, body.email_enabled, body.sms_enabled, body.remind_due_days_before
    )


# ---------- ANALYTICS & REPORTS ----------
@router.get("/analytics/dashboard", tags=["analytics"])
def analytics_dashboard(
    branch: Optional[str] = Query(default=None),
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.INVENTORY.value, Role.ACCOUNTANT.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.get_analytics_dashboard(db, actor, branch)


@router.get("/reports/fines", tags=["analytics"])
def fines_report(
    branch: Optional[str] = Query(default=None),
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ACCOUNTANT.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.get_fine_report(db, actor, branch)


@router.get("/reports/fines/export", tags=["analytics"])
def export_fines_csv(
    branch: Optional[str] = Query(default=None),
    actor: UserModel = Depends(require_roles(Role.LIBRARIAN.value, Role.ACCOUNTANT.value, Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    data = svc.get_fine_report(db, actor, branch)
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(["ID", "User Code", "Full Name", "Role", "Barcode", "Book Title", "Branch", "Late Days", "Fine VND", "Points Deducted", "Point Type", "Paid"])
    for item in data["items"]:
        writer.writerow([
            item["id"], item["user_code"], item["full_name"], item["role"],
            item["barcode"], item["book_title"], item["return_branch_code"] or "",
            item["late_days"], item["amount_vnd"], item["deducted_points"], item["point_type"],
            "YES" if item["paid"] else "NO",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="fines_report.csv"'},
    )


# ---------- AI READING ASSISTANT (PoLP) ----------
@router.post("/assistant/ask", tags=["assistant"])
def assistant_ask(
    body: AssistantQueryRequest,
    user: UserModel = Depends(get_current_user),
    lang: str = Depends(get_lang),
    db: Session = Depends(get_db),
):
    return svc.ask_reading_assistant(db, user, body.question, lang=lang)


# ---------- ADMIN ----------
@router.get("/admin/settings", tags=["admin"])
def admin_settings(actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.get_admin_settings(db, actor)


@router.post("/admin/users", tags=["admin"])
def admin_create_user(
    body: AdminCreateUserRequest,
    actor: UserModel = Depends(require_roles(Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.create_user_by_admin(
        db,
        actor=actor,
        user_code=body.user_code,
        full_name=body.full_name,
        email=body.email,
        password=body.password,
        role=body.role,
        branch_code=body.branch_code,
        phone=body.phone,
    )


@router.put("/admin/policies", tags=["admin"])
def admin_update_policy(body: PolicyUpdateRequest, actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.update_policy(db, actor, body.key, body.value)


@router.post("/admin/holidays", tags=["admin"])
def admin_add_holiday(body: HolidayAddRequest, actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    try:
        parsed = date.fromisoformat(body.holiday_date)
    except ValueError:
        raise DomainError("INVALID_DATE", "Định dạng ngày nghỉ không hợp lệ (YYYY-MM-DD).", 400, "Invalid holiday date format.")
    return svc.add_holiday(db, actor, body.branch_code, parsed, body.reason)


@router.delete("/admin/holidays/{holiday_id}", tags=["admin"])
def admin_delete_holiday(holiday_id: int, actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    svc.delete_holiday(db, actor, holiday_id)
    return {"ok": True}


@router.patch("/admin/partners/{partner_code}/status", tags=["admin"])
def admin_partner_status(partner_code: str, body: PartnerStatusRequest, actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.toggle_partner_status(db, actor, partner_code, body.new_status)


@router.patch("/admin/partners/{partner_code}/circuit", tags=["admin"])
def admin_partner_circuit(partner_code: str, body: CircuitBreakerRequest, actor: UserModel = Depends(require_roles(Role.ADMIN.value)), db: Session = Depends(get_db)):
    return svc.set_partner_circuit_breaker(db, actor, partner_code, body.circuit_open)


@router.get("/admin/audit-logs", tags=["admin"])
def admin_audit_logs(
    action: str = Query(default=""),
    actor_code: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=200),
    actor: UserModel = Depends(require_roles(Role.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return svc.list_audit_logs(db, actor, action=action, actor_code=actor_code, limit=limit)
