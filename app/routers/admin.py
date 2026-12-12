"""
Router Quản trị, Kiểm kê & Kế toán (Tầng Presentation Layer).
- Dashboard quản trị theo chi nhánh (Thủ thư chỉ xem chi nhánh mình; Admin/Kho/Kế toán xem tất cả hoặc lọc).
- Kiểm kê tồn kho và báo mất bản sách (LOST).
- Báo cáo tiền phạt / vi phạm và xuất file CSV (hỗ trợ UTF-8 BOM cho Excel).
- Cấu hình chính sách động (Policy), công tắc ưu tiên GV (CR-2), lịch nghỉ/lễ theo chi nhánh,
  trạng thái đối tác ĐH ABC và xem Nhật ký kiểm toán (AuditLog).
"""
import csv
import io
from datetime import date
from urllib.parse import quote_plus
from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles, templates
from app.models import AuditLog, Branch, Copy, Holiday, PartnerLibrary, User
from app.services.calendar_service import CalendarService
from app.services.catalog_service import CatalogService
from app.services.dashboard_service import DashboardService
from app.services.exceptions import BusinessError
from app.services.ill_service import ILLService
from app.services.policy_service import PolicyService

router = APIRouter(tags=["admin"])


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(
    request: Request,
    branch: str = Query(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "INVENTORY", "ACCOUNTANT", "ADMIN")),
):
    """Hiển thị Dashboard thống kê vận hành và tồn kho 5 trạng thái."""
    summary = DashboardService.get_summary(db, actor, branch_filter=branch or None)
    branches = db.query(Branch).order_by(Branch.code).all()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": actor,
            "summary": summary,
            "branches": branches,
        },
    )


@router.get("/inventory", response_class=HTMLResponse)
def inventory_page(
    request: Request,
    branch: str = Query(default=""),
    status: str = Query(default=""),
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "INVENTORY", "ADMIN")),
):
    """Trang kiểm kê bản sách theo chi nhánh và trạng thái."""
    effective_branch = actor.branch_code if actor.role == "LIBRARIAN" else (branch or None)
    q = db.query(Copy).options(joinedload(Copy.book)).order_by(Copy.barcode.asc())
    if effective_branch:
        q = q.filter(Copy.branch_code == effective_branch)
    if status:
        q = q.filter(Copy.status == status)
    copies = q.limit(200).all()
    branches = db.query(Branch).order_by(Branch.code).all()
    return templates.TemplateResponse(
        request,
        "inventory.html",
        {
            "user": actor,
            "copies": copies,
            "branches": branches,
            "selected_branch": effective_branch or "",
            "selected_status": status,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/copies/{copy_id}/lost")
def mark_lost(
    copy_id: int,
    note: str = Form(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "INVENTORY", "ADMIN")),
):
    """Đánh dấu một bản sách bị thất lạc (LOST)."""
    try:
        CatalogService.mark_copy_lost(db, copy_id, actor, note)
        return RedirectResponse(url=f"/inventory?msg={quote_plus('Đã cập nhật trạng thái Thất lạc')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/inventory?err={quote_plus(exc.message)}", status_code=303)


@router.get("/reports/fines", response_class=HTMLResponse)
def fine_reports_page(
    request: Request,
    branch: str = Query(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "ACCOUNTANT", "ADMIN")),
):
    """Trang báo cáo tiền phạt và vi phạm điểm rèn luyện / thi đua."""
    effective_branch = actor.branch_code if actor.role == "LIBRARIAN" else (branch or None)
    report = DashboardService.get_fine_report(db, branch_filter=effective_branch)
    branches = db.query(Branch).order_by(Branch.code).all()
    return templates.TemplateResponse(
        request,
        "reports_fines.html",
        {
            "user": actor,
            "report": report,
            "branches": branches,
            "selected_branch": effective_branch or "",
        },
    )


@router.get("/reports/fines/export")
def export_fines_csv(
    branch: str = Query(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "ACCOUNTANT", "ADMIN")),
):
    """Xuất báo cáo tiền phạt & vi phạm ra file CSV (UTF-8 BOM) cho Kế toán."""
    effective_branch = actor.branch_code if actor.role == "LIBRARIAN" else (branch or None)
    report = DashboardService.get_fine_report(db, branch_filter=effective_branch)

    output = io.StringIO()
    output.write("\ufeff")  # Thêm BOM UTF-8 để mở trực tiếp bằng Excel không lỗi font tiếng Việt
    writer = csv.writer(output)
    writer.writerow(["Ma ban doc", "Ho ten", "Vai tro", "Ma vach", "So ngay tre", "Tien phat (VND)", "Diem tru", "Loai diem", "Trang thai"])
    for f in report["fines"]:
        writer.writerow([
            f.user.user_code,
            f.user.full_name,
            f.user.role,
            f.loan.copy.barcode,
            f.late_days,
            f.amount_vnd,
            f.deducted_points,
            f.point_type,
            "Da thanh toan" if f.paid else "Chua thanh toan",
        ])

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=bao_cao_vi_pham.csv"},
    )


@router.get("/admin/settings", response_class=HTMLResponse)
def admin_settings_page(
    request: Request,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Trang cấu hình Admin: Chính sách (Policy), Ngày nghỉ/lễ chi nhánh và Thư viện đối tác."""
    policies = PolicyService.get_all(db)
    holidays = db.query(Holiday).order_by(Holiday.holiday_date.asc()).all()
    branches = db.query(Branch).order_by(Branch.code).all()
    partners = db.query(PartnerLibrary).order_by(PartnerLibrary.code).all()
    return templates.TemplateResponse(
        request,
        "admin_settings.html",
        {
            "user": admin,
            "policies": policies,
            "holidays": holidays,
            "branches": branches,
            "partners": partners,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/admin/policies")
def update_policy(
    key: str = Form(...),
    value: str = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Cập nhật giá trị một chính sách trong bảng Policy."""
    try:
        PolicyService.update_policy(db, key, value, admin.user_code)
        return RedirectResponse(url=f"/admin/settings?msg={quote_plus('Đã cập nhật chính sách')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/admin/settings?err={quote_plus(exc.message)}", status_code=303)


@router.post("/admin/holidays")
def add_holiday(
    branch_code: str = Form(...),
    holiday_date_str: str = Form(...),
    reason: str = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Thêm ngày nghỉ/lễ mới cho một chi nhánh."""
    try:
        h_date = date.fromisoformat(holiday_date_str)
        CalendarService.add_holiday(db, branch_code, h_date, reason, admin.user_code)
        return RedirectResponse(url=f"/admin/settings?msg={quote_plus('Đã thêm ngày nghỉ cho chi nhánh')}", status_code=303)
    except (ValueError, BusinessError) as exc:
        err_msg = exc.message if isinstance(exc, BusinessError) else "Ngày không hợp lệ"
        return RedirectResponse(url=f"/admin/settings?err={quote_plus(err_msg)}", status_code=303)


@router.post("/admin/holidays/{holiday_id}/delete")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Xóa một ngày nghỉ khỏi cấu hình chi nhánh."""
    try:
        CalendarService.delete_holiday(db, holiday_id, admin.user_code)
        return RedirectResponse(url=f"/admin/settings?msg={quote_plus('Đã xóa ngày nghỉ')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/admin/settings?err={quote_plus(exc.message)}", status_code=303)


@router.post("/admin/partners/{partner_code}/status")
def toggle_partner(
    partner_code: str,
    new_status: str = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Bật/tắt trạng thái liên kết (ACTIVE/PAUSED) của thư viện đối tác."""
    try:
        ILLService.toggle_partner_status(db, admin, partner_code, new_status)
        return RedirectResponse(url=f"/admin/settings?msg={quote_plus('Đã cập nhật trạng thái đối tác')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/admin/settings?err={quote_plus(exc.message)}", status_code=303)


@router.get("/admin/audit-logs", response_class=HTMLResponse)
def audit_logs_page(
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN")),
):
    """Hiển thị 200 bản ghi Nhật ký kiểm toán (AuditLog) gần nhất."""
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(200).all()
    return templates.TemplateResponse(
        request,
        "audit_logs.html",
        {"user": admin, "logs": logs},
    )
