"""Analytics, Demand Forecasting & Fine Reports use cases."""
from collections import Counter
from typing import Any, Dict, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.src.adapters.outbound.persistence.models import (
    BookModel,
    BranchModel,
    CopyModel,
    EbookLoanModel,
    EbookModel,
    FineModel,
    LoanModel,
    ReservationModel,
    TransferRequestModel,
    UserModel,
)
from backend.src.application.use_cases.common import clock
from backend.src.domain.enums import (
    ACTIVE_HOLD_STATUSES,
    CopyStatus,
    EbookLoanStatus,
    LoanStatus,
    Role,
    TransferStatus,
)
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.analytics import (
    build_prescriptive_recommendations,
    weighted_moving_average_forecast,
)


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

    fine_q = db.query(FineModel)
    if effective_branch:
        fine_q = fine_q.join(LoanModel, FineModel.loan_id == LoanModel.id).filter(LoanModel.return_branch_code == effective_branch)
    fines = fine_q.all()
    total_fine_amount = sum(f.amount_vnd for f in fines)
    unpaid_fine_amount = sum(f.amount_vnd for f in fines if not f.paid)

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

