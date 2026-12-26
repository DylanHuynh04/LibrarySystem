"""
Kiểm thử Tìm kiếm danh mục dùng chung & Chi nhánh/Bản đồ (F1, F6).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (F1, F6), README.md.
Bao phủ: tìm không dấu "lap trinh", tác giả không dấu, hoa/thường,
ISBN có/không gạch ngang, lọc theo chi nhánh, đếm Còn/Tổng và trang chi nhánh + ĐH ABC.
"""
from app.models import Copy, User
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from tests.conftest import login_as


def test_tc_se01_accentless_vietnamese_title_search(db_session, client):
    """TC_SE01 | F1 | Functional: Tìm không dấu 'lap trinh' khớp đúng 2 đầu sách lập trình."""
    results = CatalogService.search_books(db_session, query="lap trinh")
    titles = {r["book"].title for r in results}
    assert titles == {"Lập trình Python căn bản", "Lập trình Java nâng cao"}

    # Qua HTTP UI (yêu cầu đăng nhập)
    login_as(client, "SV01")
    resp = client.get("/books?q=lap+trinh")
    assert resp.status_code == 200
    assert "Lập trình Python căn bản" in resp.text
    assert "Lập trình Java nâng cao" in resp.text


def test_tc_se02_case_insensitive_author_and_partial_keyword(db_session):
    """TC_SE02 | F1 | Functional: Tìm theo tác giả không dấu, không phân biệt hoa/thường."""
    results = CatalogService.search_books(db_session, query="NGUYEN VAN MINH")
    assert len(results) == 1
    assert results[0]["book"].title == "Lập trình Python căn bản"

    partial = CatalogService.search_books(db_session, query="kiem thu")
    assert len(partial) == 1
    assert "Kiểm thử" in partial[0]["book"].title


def test_tc_se03_isbn_with_and_without_dashes(db_session, client):
    """TC_SE03 | F1 | Functional: Tìm theo ISBN có gạch ngang và không gạch ngang đều ra cùng đầu sách."""
    with_dashes = CatalogService.search_books(db_session, query="978-604-1234-56-7")
    without_dashes = CatalogService.search_books(db_session, query="9786041234567")
    assert len(with_dashes) == 1
    assert len(without_dashes) == 1
    assert with_dashes[0]["book"].id == without_dashes[0]["book"].id
    assert with_dashes[0]["book"].isbn == "978-604-1234-56-7"

    login_as(client, "SV01")
    r_dash = client.get("/books?q=978-604-6677-88-9")
    r_nodash = client.get("/books?q=9786046677889")
    assert r_dash.status_code == 200 and "Lập trình Java nâng cao" in r_dash.text
    assert r_nodash.status_code == 200 and "Lập trình Java nâng cao" in r_nodash.text


def test_tc_se04_branch_filter_and_available_total_counts(db_session):
    """TC_SE04 | F1 | Integration: Lọc theo chi nhánh và cập nhật chính xác số bản Còn / Tổng sau mượn & báo mất."""
    before = CatalogService.search_books(db_session, query="9786041234567", branch_code="CN10")
    assert before[0]["branch_stats"]["CN10"] == {"available": 2, "total": 2}
    assert before[0]["total_available"] == 2
    assert before[0]["total_copies"] == 2

    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    c2 = db_session.query(Copy).filter(Copy.barcode == "CN10-0002").first()
    CatalogService.mark_copy_lost(db_session, c2.id, tt10, "Mất khi kiểm kê")

    after = CatalogService.search_books(db_session, query="9786041234567", branch_code="CN10")
    assert after[0]["branch_stats"]["CN10"] == {"available": 0, "total": 2}
    # CN03 và CNNB không bị ảnh hưởng khi không lọc
    full = CatalogService.search_books(db_session, query="9786041234567")
    assert full[0]["branch_stats"]["CN03"] == {"available": 2, "total": 2}
    assert full[0]["branch_stats"]["CNNB"] == {"available": 2, "total": 2}
    assert full[0]["total_available"] == 4
    assert full[0]["total_copies"] == 6


def test_tc_se05_book_detail_and_branches_map_page(client):
    """TC_SE05 | F1, F6 | Functional: Trang chi tiết sách và trang chi nhánh hiển thị CN10, CN03, CNNB + ĐH ABC + map."""
    login_as(client, "SV01")
    r_detail = client.get("/books/1")
    assert r_detail.status_code == 200
    assert "Lập trình Python căn bản" in r_detail.text
    assert "CN10-0001" in r_detail.text

    r_branches = client.get("/branches")
    assert r_branches.status_code == 200
    for text in ("CN10", "CN03", "CNNB", "Quận 10", "Quận 3", "Nhà Bè", "ĐH ABC"):
        assert text in r_branches.text or "Đại học ABC" in r_branches.text
    assert "maps" in r_branches.text.lower() or "leaflet" in r_branches.text.lower()
