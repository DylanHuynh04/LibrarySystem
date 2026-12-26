"""Simulated External Partner Library Database (ĐH ABC & KTH).

Runs as a completely separate SQLite database (or PostgreSQL via PARTNER_DATABASE_URL)
so Inter-Library Loan (ILL) requests interact with a realistic external catalog & order ledger
at zero extra cloud cost on Azure for Students Free Tier.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, DateTime, Integer, String, Text, and_, create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.src.bootstrap.config import PARTNER_DATABASE_URL
from backend.src.domain.rules.text_norm import normalize_isbn, normalize_text

_is_sqlite = PARTNER_DATABASE_URL.startswith("sqlite")
_connect_args = {"check_same_thread": False, "timeout": 15} if _is_sqlite else {}
partner_engine = create_engine(PARTNER_DATABASE_URL, connect_args=_connect_args, future=True)

if _is_sqlite:
    @event.listens_for(partner_engine, "connect")
    def _partner_sqlite_pragma(dbapi_connection, _connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

PartnerSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=partner_engine, future=True)
PartnerBase = declarative_base()


class PartnerCatalogBookModel(PartnerBase):
    __tablename__ = "partner_catalog_books"

    id = Column(Integer, primary_key=True, autoincrement=True)
    partner_code = Column(String(20), nullable=False, index=True)
    isbn = Column(String(40), nullable=False, index=True)
    isbn_norm = Column(String(40), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    title_norm = Column(String(255), nullable=False, index=True)
    author = Column(String(255), nullable=False)
    author_norm = Column(String(255), nullable=False, index=True)
    publisher = Column(String(255), nullable=True)
    publish_year = Column(Integer, nullable=True)
    category = Column(String(120), nullable=True, index=True)
    summary = Column(Text, nullable=True)
    total_copies = Column(Integer, nullable=False, default=1)
    available_copies = Column(Integer, nullable=False, default=1)
    loan_days = Column(Integer, nullable=False, default=21)


class PartnerOrderModel(PartnerBase):
    __tablename__ = "partner_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    external_ref = Column(String(64), nullable=False, unique=True, index=True)
    partner_code = Column(String(20), nullable=False, index=True)
    partner_book_id = Column(Integer, nullable=True)
    requester_code = Column(String(64), nullable=False)
    pickup_branch_code = Column(String(20), nullable=False)
    isbn = Column(String(40), nullable=True)
    book_title = Column(String(255), nullable=False)
    book_author = Column(String(255), nullable=False)
    status = Column(String(40), nullable=False, default="SUBMITTED")
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


SEED_PARTNER_BOOKS = [
    ("ABC", "978-0-13-449416-6", "Clean Architecture", "Robert C. Martin", "Pearson", 2018, "Software Architecture", "A craftsman's guide to software structure, hexagonal boundaries, and maintainable systems.", 4, 21),
    ("ABC", "978-1-4919-5035-7", "Designing Data-Intensive Applications", "Martin Kleppmann", "O'Reilly Media", 2017, "Distributed Systems", "Deep dive into replication, partitioning, consistency models, and stream processing.", 3, 21),
    ("ABC", "978-0-262-04630-5", "Introduction to Algorithms (4th Ed.)", "Thomas H. Cormen et al.", "MIT Press", 2022, "Algorithms", "Comprehensive reference on data structures, graph algorithms, and complexity.", 5, 30),
    ("ABC", "978-1-4920-4034-7", "Natural Language Processing with Transformers", "Lewis Tunstall et al.", "O'Reilly Media", 2022, "AI / NLP", "Building language applications using Hugging Face Transformers and retrieval pipelines.", 2, 21),
    ("ABC", "978-1-098-11936-2", "Learning Azure Cloud Native", "Microsoft Press", "O'Reilly Media", 2024, "Cloud / Azure", "Practical guide to App Service, Entra ID OIDC, PostgreSQL, and cost-efficient scaling.", 3, 21),
    ("ABC", "978-1-4920-5635-5", "Architecture Patterns with Python", "Harry Percival & Bob Gregory", "O'Reilly Media", 2020, "Software Architecture", "TDD, DDD, and event-driven microservices in Python with repository and unit-of-work patterns.", 3, 21),
    ("ABC", "978-0-13-235088-4", "Clean Code", "Robert C. Martin", "Prentice Hall", 2008, "Software Engineering", "Foundational handbook of agile software craftsmanship and refactoring.", 4, 21),
    ("ABC", "978-604-8881-01-2", "Hệ thống Phân tán & Cloud Computing", "Trần Minh Quang", "NXB Bách Khoa", 2024, "Distributed Systems", "Giáo trình tiếng Việt về microservices, chịu lỗi Circuit Breaker và triển khai đám mây.", 3, 28),
    ("KTH", "978-1-4920-7800-5", "Fundamentals of Data Engineering", "Joe Reis & Matt Housley", "O'Reilly Media", 2022, "Data Engineering", "Plan and build robust data systems across ingestion, storage, orchestration, and serving.", 3, 21),
    ("KTH", "978-1-098-13660-4", "Designing Machine Learning Systems", "Chip Huyen", "O'Reilly Media", 2022, "AI / ML", "Iterative process for production ML systems, monitoring, drift, and evaluation.", 2, 21),
    ("KTH", "978-1-4919-8587-8", "Building Secure and Reliable Systems", "Heather Adkins et al.", "O'Reilly Media", 2020, "Security", "Least privilege (PoLP), zero trust design, incident response, and resilient infrastructure.", 3, 21),
    ("KTH", "978-0-321-96551-6", "Don't Make Me Think, Revisited", "Steve Krug", "New Riders", 2014, "UI/UX Design", "Common sense approach to web usability, clarity, and information hierarchy.", 4, 14),
    ("KTH", "978-604-8882-02-9", "An ninh mạng & Xác thực OAuth2/OIDC", "Nguyễn Hữu Phúc", "NXB Đại học Quốc gia", 2025, "Security", "Hướng dẫn chuyên sâu PKCE, JWT rotation, chống Prompt Injection và bảo mật API.", 3, 21),
    ("KTH", "978-604-8883-03-6", "Tối ưu Cơ sở dữ liệu PostgreSQL", "Lê Văn Đức", "NXB Khoa học Kỹ thuật", 2024, "Database", "Indexing, pgvector, query plan tuning, và tách vai trò read-only chuẩn PoLP.", 2, 21),
]


def seed_partner_db() -> None:
    PartnerBase.metadata.create_all(bind=partner_engine)
    db = PartnerSessionLocal()
    try:
        if db.query(PartnerCatalogBookModel).first():
            return
        for partner_code, isbn, title, author, publisher, year, cat, summary, copies, loan_days in SEED_PARTNER_BOOKS:
            db.add(
                PartnerCatalogBookModel(
                    partner_code=partner_code,
                    isbn=isbn,
                    isbn_norm=normalize_isbn(isbn),
                    title=title,
                    title_norm=normalize_text(title),
                    author=author,
                    author_norm=normalize_text(author),
                    publisher=publisher,
                    publish_year=year,
                    category=cat,
                    summary=summary,
                    total_copies=copies,
                    available_copies=copies,
                    loan_days=loan_days,
                )
            )
        db.commit()
    finally:
        db.close()


def search_partner_catalog(
    q: str = "",
    partner_code: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    PartnerBase.metadata.create_all(bind=partner_engine)
    db = PartnerSessionLocal()
    try:
        rows = db.query(PartnerCatalogBookModel).order_by(PartnerCatalogBookModel.partner_code, PartnerCatalogBookModel.title).all()
        if partner_code:
            pc = partner_code.strip().upper()
            rows = [r for r in rows if r.partner_code == pc]
        if category:
            cat_l = category.strip().lower()
            rows = [r for r in rows if (r.category or "").lower() == cat_l]

        q_norm = normalize_text(q)
        isbn_q = normalize_isbn(q)
        if q_norm:
            tokens = q_norm.split()
            filtered = []
            for r in rows:
                if (
                    all(tok in r.title_norm for tok in tokens)
                    or all(tok in r.author_norm for tok in tokens)
                    or all(tok in normalize_text(r.category or "") for tok in tokens)
                    or (len(isbn_q) >= 4 and isbn_q in r.isbn_norm)
                ):
                    filtered.append(r)
            rows = filtered

        categories = sorted({r.category for r in db.query(PartnerCatalogBookModel.category).all() if r.category})
        return {
            "items": [
                {
                    "id": r.id,
                    "partner_code": r.partner_code,
                    "isbn": r.isbn,
                    "title": r.title,
                    "author": r.author,
                    "publisher": r.publisher,
                    "publish_year": r.publish_year,
                    "category": r.category,
                    "summary": r.summary,
                    "total_copies": r.total_copies,
                    "available_copies": r.available_copies,
                    "loan_days": r.loan_days,
                }
                for r in rows
            ],
            "total": len(rows),
            "categories": categories,
        }
    finally:
        db.close()


def create_partner_order(
    partner_code: str,
    external_ref: str,
    requester_code: str,
    pickup_branch_code: str,
    book_title: str,
    book_author: str,
    isbn: str = "",
) -> Dict[str, Any]:
    PartnerBase.metadata.create_all(bind=partner_engine)
    db = PartnerSessionLocal()
    try:
        isbn_norm = normalize_isbn(isbn) if isbn else ""
        title_norm = normalize_text(book_title)
        matched = None
        if isbn_norm:
            matched = (
                db.query(PartnerCatalogBookModel)
                .filter(PartnerCatalogBookModel.partner_code == partner_code, PartnerCatalogBookModel.isbn_norm == isbn_norm)
                .first()
            )
        if not matched:
            matched = (
                db.query(PartnerCatalogBookModel)
                .filter(PartnerCatalogBookModel.partner_code == partner_code, PartnerCatalogBookModel.title_norm == title_norm)
                .first()
            )

        stock_reserved = False
        if matched:
            updated = (
                db.query(PartnerCatalogBookModel)
                .filter(and_(PartnerCatalogBookModel.id == matched.id, PartnerCatalogBookModel.available_copies > 0))
                .update({"available_copies": PartnerCatalogBookModel.available_copies - 1}, synchronize_session=False)
            )
            stock_reserved = updated > 0

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        order = PartnerOrderModel(
            external_ref=external_ref,
            partner_code=partner_code,
            partner_book_id=matched.id if matched and stock_reserved else None,
            requester_code=requester_code,
            pickup_branch_code=pickup_branch_code,
            isbn=isbn or (matched.isbn if matched else None),
            book_title=book_title,
            book_author=book_author,
            status="SUBMITTED",
            note="Catalog copy reserved" if stock_reserved else "Custom external request queued",
            created_at=now,
            updated_at=now,
        )
        db.add(order)
        db.commit()
        return {"partner_order_id": order.id, "external_ref": external_ref, "stock_reserved": stock_reserved}
    finally:
        db.close()


def sync_partner_order_status(external_ref: str, new_status: str, note: str = "") -> Optional[Dict[str, Any]]:
    PartnerBase.metadata.create_all(bind=partner_engine)
    db = PartnerSessionLocal()
    try:
        order = db.query(PartnerOrderModel).filter(PartnerOrderModel.external_ref == external_ref).first()
        if not order:
            return None
        prev_status = order.status
        order.status = new_status
        order.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        if note:
            order.note = note

        # Restore copy back to partner catalog when rejected or sent back
        if new_status in ("REJECTED", "SENT_BACK") and prev_status not in ("REJECTED", "SENT_BACK") and order.partner_book_id:
            db.query(PartnerCatalogBookModel).filter(
                and_(
                    PartnerCatalogBookModel.id == order.partner_book_id,
                    PartnerCatalogBookModel.available_copies < PartnerCatalogBookModel.total_copies,
                )
            ).update({"available_copies": PartnerCatalogBookModel.available_copies + 1}, synchronize_session=False)

        db.commit()
        return {"external_ref": external_ref, "status": order.status}
    finally:
        db.close()


def list_partner_orders() -> List[Dict[str, Any]]:
    PartnerBase.metadata.create_all(bind=partner_engine)
    db = PartnerSessionLocal()
    try:
        rows = db.query(PartnerOrderModel).order_by(PartnerOrderModel.created_at.desc()).limit(100).all()
        return [
            {
                "id": r.id,
                "external_ref": r.external_ref,
                "partner_code": r.partner_code,
                "requester_code": r.requester_code,
                "pickup_branch_code": r.pickup_branch_code,
                "isbn": r.isbn,
                "book_title": r.book_title,
                "book_author": r.book_author,
                "status": r.status,
                "note": r.note,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]
    finally:
        db.close()


def dispose_partner_db() -> None:
    partner_engine.dispose()
