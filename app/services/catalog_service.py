"""
Service Danh mục sách (CatalogService - Tầng Business Logic).
- Tìm kiếm sách theo tên, tác giả, ISBN (không phân biệt dấu tiếng Việt, chữ hoa/thường, dấu gạch ngang ISBN).
- Sử dụng cột chuẩn hóa có chỉ mục (title_norm, author_norm, isbn_norm) để đạt tốc độ < 1 giây.
- Tính toán số bản Khả dụng / Tổng số bản theo từng chi nhánh (CN10, CN03, CNNB).
- Hỗ trợ đánh dấu bản sách thất lạc khi kiểm kê.
"""
from typing import Dict, List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.models import Book, Branch, Copy, PartnerLibrary, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError
from app.utils import normalize_isbn, normalize_text


class CatalogService:
    """Quản lý tìm kiếm danh mục dùng chung và kiểm kê bản sách vật lý."""

    @staticmethod
    def list_branches(db: Session) -> List[Branch]:
        """Lấy danh sách tất cả chi nhánh sắp xếp theo mã."""
        return db.query(Branch).order_by(Branch.code).all()

    @staticmethod
    def list_partners(db: Session) -> List[PartnerLibrary]:
        """Lấy danh sách các thư viện đối tác."""
        return db.query(PartnerLibrary).order_by(PartnerLibrary.code).all()

    @staticmethod
    def list_copies(
        db: Session,
        branch_code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 200,
    ) -> List[Copy]:
        """Lấy danh sách bản sách vật lý phục vụ kiểm kê, có lọc theo chi nhánh và trạng thái."""
        q = db.query(Copy).options(selectinload(Copy.book)).order_by(Copy.barcode.asc())
        if branch_code:
            q = q.filter(Copy.branch_code == branch_code)
        if status:
            q = q.filter(Copy.status == status)
        return q.limit(limit).all()

    @staticmethod
    def add_book_and_copy(
        db: Session,
        actor: User,
        isbn: str,
        title: str,
        author: str,
        branch_code: str,
        barcode: str,
        shelf_location: str = "",
        category: str = "",
    ) -> Copy:
        """
        Thêm đầu sách (nếu ISBN chưa có) và tạo bản sách vật lý mới (đáp ứng R6 addBook).
        Thủ thư chỉ được thêm bản sách cho chi nhánh của mình.
        """
        if actor.role not in ("LIBRARIAN", "INVENTORY", "ADMIN"):
            raise BusinessError("Bạn không có quyền thêm sách mới", 403)
        if actor.role == "LIBRARIAN" and branch_code != actor.branch_code:
            raise BusinessError("Thủ thư chỉ được nhập bản sách cho chi nhánh của mình", 403)

        clean_barcode = (barcode or "").strip().upper()
        if not clean_barcode:
            raise BusinessError("Mã vạch bản sách không được để trống")
        if db.query(Copy).filter(Copy.barcode == clean_barcode).first():
            raise BusinessError(f"Mã vạch {clean_barcode} đã tồn tại trong hệ thống")

        branch = db.query(Branch).filter(Branch.code == branch_code).first()
        if not branch:
            raise BusinessError(f"Chi nhánh {branch_code} không tồn tại", 404)

        isbn_norm = normalize_isbn(isbn)
        book = db.query(Book).filter(Book.isbn_norm == isbn_norm).first()
        if not book:
            book = Book(
                isbn=isbn.strip(),
                isbn_norm=isbn_norm,
                title=title.strip(),
                title_norm=normalize_text(title),
                author=author.strip(),
                author_norm=normalize_text(author),
                category=category.strip() or None,
            )
            db.add(book)
            db.flush()

        copy = Copy(
            barcode=clean_barcode,
            book_id=book.id,
            branch_code=branch_code,
            status="AVAILABLE",
            shelf_location=shelf_location.strip() or None,
        )
        db.add(copy)
        AuditService.log(
            db,
            actor_code=actor.user_code,
            action="ADD_COPY",
            entity_type="Copy",
            entity_id=clean_barcode,
            after_state={"isbn": book.isbn, "title": book.title, "branch": branch_code},
        )
        db.commit()
        db.refresh(copy)
        return copy

    @staticmethod
    def search_books(
        db: Session,
        query: str = "",
        branch_code: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict]:
        """
        Tìm kiếm đầu sách theo tên, tác giả hoặc ISBN.
        - Tự động bỏ dấu tiếng Việt và khớp tất cả các từ khóa trong tên hoặc tác giả.
        - Nếu chuỗi tìm kiếm có từ 4 chữ số trở lên thì tìm thêm theo ISBN chuẩn hóa.
        - Trả về thống kê số bản Khả dụng / Tổng bản tại CN10, CN03, CNNB.
        """
        q_norm = normalize_text(query)
        isbn_q = normalize_isbn(query)

        stmt = db.query(Book).options(selectinload(Book.copies))
        if q_norm:
            tokens = q_norm.split()
            # Khớp toàn bộ từ khóa trong tên sách HOẶC toàn bộ từ khóa trong tên tác giả
            conditions = [Book.title_norm.contains(tok) for tok in tokens]
            title_match = conditions[0]
            for c in conditions[1:]:
                title_match = title_match & c

            author_conds = [Book.author_norm.contains(tok) for tok in tokens]
            author_match = author_conds[0]
            for c in author_conds[1:]:
                author_match = author_match & c

            if len(isbn_q) >= 4:
                stmt = stmt.filter(or_(title_match, author_match, Book.isbn_norm.contains(isbn_q)))
            else:
                stmt = stmt.filter(or_(title_match, author_match))

        books = stmt.order_by(Book.title).limit(limit).all()
        branches = [b.code for b in db.query(Branch).order_by(Branch.code).all()]

        results = []
        for book in books:
            branch_stats = {code: {"available": 0, "total": 0} for code in branches}
            total_available = 0
            total_copies = 0
            for c in book.copies:
                if branch_code and c.branch_code != branch_code:
                    continue
                if c.branch_code in branch_stats:
                    branch_stats[c.branch_code]["total"] += 1
                    if c.status == "AVAILABLE":
                        branch_stats[c.branch_code]["available"] += 1
                total_copies += 1
                if c.status == "AVAILABLE":
                    total_available += 1

            results.append({
                "book": book,
                "branch_stats": branch_stats,
                "total_available": total_available,
                "total_copies": total_copies,
            })
        return results

    @staticmethod
    def get_book_detail(db: Session, book_id: int) -> Dict:
        """Lấy thông tin chi tiết một đầu sách kèm danh sách tất cả bản sách (Copy)."""
        book = db.query(Book).options(selectinload(Book.copies)).filter(Book.id == book_id).first()
        if not book:
            raise BusinessError("Không tìm thấy đầu sách", 404)
        available_count = sum(1 for c in book.copies if c.status == "AVAILABLE")
        return {
            "book": book,
            "copies": sorted(book.copies, key=lambda c: c.barcode),
            "available_count": available_count,
            "total_count": len(book.copies),
        }

    @staticmethod
    def mark_copy_lost(db: Session, copy_id: int, actor: User, note: str = "") -> Copy:
        """
        Đánh dấu một bản sách là Thất lạc (LOST) khi kiểm kê.
        Thủ thư chỉ được thao tác bản sách thuộc chi nhánh mình.
        """
        if actor.role not in ("LIBRARIAN", "INVENTORY", "ADMIN"):
            raise BusinessError("Bạn không có quyền báo mất sách", 403)
        copy = db.query(Copy).filter(Copy.id == copy_id).first()
        if not copy:
            raise BusinessError("Không tìm thấy bản sách", 404)
        if actor.role == "LIBRARIAN" and copy.branch_code != actor.branch_code:
            raise BusinessError("Thủ thư chỉ được thao tác bản sách thuộc chi nhánh của mình", 403)
        if copy.status == "LOST":
            raise BusinessError("Bản sách đã ở trạng thái Thất lạc")
        # COR-3: Chỉ cho phép báo mất khi bản sách ở trạng thái AVAILABLE
        if copy.status != "AVAILABLE":
            raise BusinessError(
                f"Chỉ được báo thất lạc khi bản sách ở trạng thái Khả dụng (hiện tại: {copy.status})",
                409,
            )

        before = {"status": copy.status}
        copy.status = "LOST"
        AuditService.log(
            db,
            actor_code=actor.user_code,
            action="MARK_LOST",
            entity_type="Copy",
            entity_id=copy.barcode,
            before_state=before,
            after_state={"status": "LOST"},
            note=note or "Đánh dấu thất lạc khi kiểm kê",
        )
        db.commit()
        db.refresh(copy)
        return copy
