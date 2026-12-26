"""Catalog, Hybrid Search (RRF), Inventory & Copy Management use cases."""
import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload, selectinload

from backend.src.adapters.outbound.persistence.models import (
    BookModel,
    BranchModel,
    CopyModel,
    PartnerLibraryModel,
    ReservationModel,
    UserModel,
)
from backend.src.application.use_cases.common import (
    get_policy_config,
    log_audit,
    partner_adapter,
    search_adapter,
    serialize_copy,
)
from backend.src.domain.enums import ACTIVE_HOLD_STATUSES, CopyStatus, READER_ROLES, Role
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.citations import build_citations
from backend.src.domain.rules.hold_queue import sort_hold_queue
from backend.src.domain.rules.state_machines import can_mark_lost
from backend.src.domain.rules.text_norm import normalize_isbn, normalize_text

_BARCODE_PATTERN = re.compile(r"^[A-Z0-9]+-[A-Z0-9]{2,12}$")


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
    mode: str = "hybrid",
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

        docs = [
            {"id": b.id, "title": b.title, "author": b.author, "category": b.category or "", "summary": b.summary or ""}
            for b in books
        ]
        sem_hits = search_adapter.score_semantic(q, docs)
        for idx, (bid, sc) in enumerate(sem_hits):
            semantic_scores[bid] = sc
            if sc > 0:
                semantic_rank[bid] = idx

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


def get_book_queue(db: Session, book_id: int, viewer: Optional[UserModel] = None) -> List[Dict[str, Any]]:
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
    is_reader_viewer = viewer is not None and viewer.role in [r.value for r in READER_ROLES]
    items = []
    for idx, r in enumerate(ordered, start=1):
        is_self = viewer is not None and r.user_id == viewer.id
        visible_code = r.user.user_code if (not is_reader_viewer or is_self) else f"#{idx}"
        items.append(
            {
                "id": r.id,
                "user_code": visible_code,
                "user_role": r.user.role,
                "is_self": is_self,
                "pickup_branch_code": r.pickup_branch_code,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            }
        )
    return items


def get_book_detail(db: Session, book_id: int, viewer: Optional[UserModel] = None) -> Dict[str, Any]:
    book = db.query(BookModel).options(selectinload(BookModel.copies)).filter(BookModel.id == book_id).first()
    if not book:
        raise DomainError("BOOK_NOT_FOUND", "Không tìm thấy đầu sách.", 404, "Book not found.")
    queue = get_book_queue(db, book_id, viewer=viewer)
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
        "copies": [serialize_copy(c) for c in copies],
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
        "copy": serialize_copy(copy),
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
    return {"items": [serialize_copy(c) for c in items], "total": total, "page": page, "limit": limit}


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

    isbn_norm = normalize_isbn(isbn)
    if len(isbn_norm) not in (10, 13) or not isbn_norm[:-1].isdigit():
        raise DomainError(
            "INVALID_ISBN",
            "ISBN phải đúng chuẩn 10 hoặc 13 chữ số (VD: 978-604-1234-56-7).",
            400,
            "ISBN must be valid 10 or 13 characters.",
        )

    clean_title = (title or "").strip()
    clean_author = (author or "").strip()
    if len(clean_title) < 2 or len(clean_author) < 2:
        raise DomainError(
            "INVALID_BOOK_METADATA",
            "Tên sách và tác giả phải có ít nhất 2 ký tự.",
            400,
            "Book title and author must be at least 2 characters.",
        )

    clean_branch = (branch_code or "").strip().upper()
    if not db.query(BranchModel).filter(BranchModel.code == clean_branch).first():
        raise DomainError("BRANCH_NOT_FOUND", f"Chi nhánh {clean_branch} không tồn tại.", 404, f"Branch {clean_branch} not found.")

    clean_barcode = (barcode or "").strip().upper()
    if not _BARCODE_PATTERN.match(clean_barcode) or not clean_barcode.startswith(f"{clean_branch}-"):
        raise DomainError(
            "INVALID_BARCODE",
            f"Mã vạch phải bắt đầu bằng '{clean_branch}-' và gồm 2-12 ký tự chữ/số (VD: {clean_branch}-0017).",
            400,
            f"Barcode must start with '{clean_branch}-' followed by 2-12 alphanumeric characters.",
        )

    if db.query(CopyModel).filter(CopyModel.barcode == clean_barcode).first():
        raise DomainError("BARCODE_EXISTS", f"Mã vạch {clean_barcode} đã tồn tại.", 409, f"Barcode {clean_barcode} already exists.")

    book = db.query(BookModel).filter(BookModel.isbn_norm == isbn_norm).first()
    if not book:
        book = BookModel(
            isbn=isbn.strip(),
            isbn_norm=isbn_norm,
            title=clean_title,
            title_norm=normalize_text(clean_title),
            author=clean_author,
            author_norm=normalize_text(clean_author),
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
        branch_code=clean_branch,
        status=CopyStatus.AVAILABLE.value,
        shelf_location=shelf_location.strip() or None,
    )
    db.add(copy)
    log_audit(db, actor.user_code, "ADD_COPY", "Copy", clean_barcode, after_state={"isbn": book.isbn, "title": book.title, "branch": clean_branch})
    db.commit()
    db.refresh(copy)
    return serialize_copy(copy)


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
    return serialize_copy(copy)

