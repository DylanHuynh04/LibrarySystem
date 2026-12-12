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

from app.models import Book, Branch, Copy, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError
from app.utils import normalize_isbn, normalize_text


class CatalogService:
    """Quản lý tìm kiếm danh mục dùng chung và kiểm kê bản sách vật lý."""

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
