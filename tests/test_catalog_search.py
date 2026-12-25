"""
Kiểm thử Tìm kiếm danh mục (F1), Dashboard, Kiểm kê & Chi nhánh/Bản đồ (F6).
Truy vết yêu cầu: F1 (SE-01..SE-13), F6 (DSH-01..DSH-03, BR-01..BR-03), SC-01, COR-3, R6.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, README.md.
"""
import time

import pytest

from app.models import Book, Copy, User
from app.services.catalog_service import CatalogService
from app.services.dashboard_service import DashboardService
from app.services.exceptions import BusinessError
from tests.conftest import login_as


def test_search_vietnamese_accentless_matches_accented(db_session):
    """TC-SE-01 | Req: F1 (SE-01, SE-05) | Tìm không dấu 'lap trinh' và có dấu 'Lập trình' trả cùng tập kết quả."""
    res_no_accent = CatalogService.search_books(db_session, "lap trinh")
    res_accent = CatalogService.search_books(db_session, "Lập trình")
    res_upper = CatalogService.search_books(db_session, "LAP TRINH")

    ids_no_accent = [r["book"].id for r in res_no_accent]
    ids_accent = [r["book"].id for r in res_accent]
    ids_upper = [r["book"].id for r in res_upper]

    assert len(ids_no_accent) >= 2  # Lập trình Python & Lập trình Java
    assert ids_no_accent == ids_accent == ids_upper
    assert all("Lập trình" in r["book"].title for r in res_no_accent)


def test_search_partial_keyword_and_author(db_session):
    """TC-SE-02 | Req: F1 (SE-02, SE-04) | Tìm một phần từ khóa 'lap tri' và theo tên tác giả không dấu."""
    partial = CatalogService.search_books(db_session, "lap tri")
    assert any("Lập trình" in r["book"].title for r in partial)

    by_author = CatalogService.search_books(db_session, "nguyen van minh")
    assert len(by_author) == 1
    assert by_author[0]["book"].title == "Lập trình Python căn bản"


def test_search_isbn_with_and_without_hyphens(db_session):
    """TC-SE-03 | Req: F1 (SE-03) | Tìm ISBN có gạch ngang và không gạch ngang cho cùng kết quả."""
    with_hyphen = CatalogService.search_books(db_session, "978-604-1234-56-7")
    without_hyphen = CatalogService.search_books(db_session, "9786041234567")

    assert len(with_hyphen) == 1
    assert len(without_hyphen) == 1
    assert with_hyphen[0]["book"].id == without_hyphen[0]["book"].id
    assert with_hyphen[0]["book"].title == "Lập trình Python căn bản"


def test_search_available_count_across_5_copy_statuses(db_session):
    """TC-SE-04 | Req: F1 (SE-07, SE-13) | 5 bản sách ở 5 trạng thái khác nhau → hiển thị còn 1/5."""
    book = db_session.query(Book).filter(Book.isbn == "978-604-1234-56-7").first()
    copies = sorted(db_session.query(Copy).filter(Copy.book_id == book.id).all(), key=lambda c: c.barcode)
    # Seed có 6 bản; tạm xóa 1 bản để kiểm đúng kịch bản 5 bản ở 5 trạng thái
    db_session.delete(copies[5])
    copies[0].status = "AVAILABLE"
    copies[1].status = "ON_LOAN"
    copies[2].status = "IN_TRANSIT"
    copies[3].status = "HELD"
    copies[4].status = "LOST"
    db_session.commit()

    results = CatalogService.search_books(db_session, "9786041234567")
    assert len(results) == 1
    assert results[0]["total_available"] == 1
    assert results[0]["total_copies"] == 5


def test_search_branch_filter_and_sql_injection_safe(db_session):
    """TC-SE-05 | Req: F1 (SC-01) | Lọc theo chi nhánh CN10 và chống SQL Injection."""
    res_cn10 = CatalogService.search_books(db_session, "python", branch_code="CN10")
    assert len(res_cn10) == 1
    assert res_cn10[0]["total_copies"] == 2
    assert res_cn10[0]["branch_stats"]["CN10"]["total"] == 2

    sqli_1 = CatalogService.search_books(db_session, "' OR '1'='1")
    sqli_2 = CatalogService.search_books(db_session, "'; DROP TABLE books; --")
    assert sqli_1 == []
    assert sqli_2 == []
    assert db_session.query(Book).count() == 8


def test_search_performance_under_1_second(db_session):
    """TC-SE-06 | Req: F1 (PF-01) | Truy vấn phổ biến hoàn thành dưới 1 giây."""
    queries = ["lap trinh", "Lập trình", "nguyen van minh", "978-604-1234-56-7", "9786041234567"]
    start = time.perf_counter()
    for q in queries:
        CatalogService.search_books(db_session, q)
    elapsed = time.perf_counter() - start
    assert elapsed < 1.0, f"Tìm kiếm quá chậm: {elapsed:.3f}s"


def test_books_page_renders_search_results(client):
    """TC-SE-07 | Req: F1 (SE-05, UI-02) | Trang /books hiển thị đúng tiếng Việt và thống kê 3 chi nhánh."""
    login_as(client, "SV01")
    resp = client.get("/books?q=lap+trinh")
    assert resp.status_code == 200
    assert "Lập trình Python căn bản" in resp.text
    assert "CN10" in resp.text and "CN03" in resp.text and "CNNB" in resp.text


def test_dashboard_inventory_sum_and_branch_scoping(db_session):
    """TC-SE-08 | Req: F6 (DSH-01, DSH-02, DSH-03) | Tổng = cộng 5 trạng thái; TT03 chỉ xem CN03; ADMIN lọc CN10."""
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    admin = db_session.query(User).filter(User.user_code == "ADMIN").first()

    # Dù TT03 cố truyền branch_filter='CN10' vẫn bị khóa về CN03
    s_tt03 = DashboardService.get_summary(db_session, tt03, branch_filter="CN10")
    assert s_tt03["effective_branch"] == "CN03"
    assert s_tt03["total_copies"] == sum(s_tt03["inventory"].values()) == 16

    s_admin_all = DashboardService.get_summary(db_session, admin)
    assert s_admin_all["effective_branch"] is None
    assert s_admin_all["total_copies"] == sum(s_admin_all["inventory"].values()) == 48

    s_admin_cn10 = DashboardService.get_summary(db_session, admin, branch_filter="CN10")
    assert s_admin_cn10["effective_branch"] == "CN10"
    assert s_admin_cn10["total_copies"] == 16


def test_add_book_and_copy_and_mark_lost_cor3(db_session):
    """TC-SE-09 | Req: F6 (R6 addBook, COR-3) | Thêm sách mới; chặn trùng mã vạch; chỉ báo mất bản AVAILABLE."""
    kho = db_session.query(User).filter(User.user_code == "KHO01").first()
    copy = CatalogService.add_book_and_copy(
        db_session,
        actor=kho,
        isbn="978-604-9000-01-2",
        title="Thiết kế hướng đối tượng",
        author="Trần Minh Tuấn",
        branch_code="CN10",
        barcode="CN10-5001",
    )
    assert copy.barcode == "CN10-5001"
    assert copy.status == "AVAILABLE"

    # Trùng mã vạch bị chặn
    with pytest.raises(BusinessError):
        CatalogService.add_book_and_copy(
            db_session, kho, "978-604-9000-01-2", "Thiết kế hướng đối tượng", "Trần Minh Tuấn", "CN10", "CN10-5001"
        )

    # Báo mất bản AVAILABLE thành công
    lost = CatalogService.mark_copy_lost(db_session, copy.id, kho, "Kiểm kê cuối kỳ")
    assert lost.status == "LOST"

    # COR-3: Báo mất bản không ở trạng thái AVAILABLE (HELD / ON_LOAN / IN_TRANSIT) bị chặn 409
    other = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    other.status = "IN_TRANSIT"
    db_session.commit()
    with pytest.raises(BusinessError) as exc:
        CatalogService.mark_copy_lost(db_session, other.id, kho, "Kiểm kê")
    assert exc.value.status_code == 409


def test_branches_page_shows_3_branches_map_and_partner(client):
    """TC-SE-10 | Req: F6 (BR-01, BR-02, BR-03) | Hiển thị 3 chi nhánh, ĐH ABC, bản đồ và chỉ đường Google Maps."""
    login_as(client, "SV01")
    resp = client.get("/branches")
    assert resp.status_code == 200
    for token in ("CN10", "CN03", "CNNB", "Quận 10", "Quận 3", "Nhà Bè", "Đại học ABC", "google.com/maps"):
        assert token in resp.text
