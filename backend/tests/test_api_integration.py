"""Integration tests for LibrarySystem v2.0 /api/v1/* endpoints."""
from concurrent.futures import ThreadPoolExecutor

from backend.tests.conftest import auth_headers


def test_health_endpoints(client):
    assert client.get("/health").json()["version"] == "2.0.0"
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").json()["architecture"] == "hexagonal"


def test_spa_index_served_when_built(client, tmp_path, monkeypatch):
    from backend.src.bootstrap import app as app_module

    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><html><body>LibrarySystem v2</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('v2');", encoding="utf-8")

    monkeypatch.setattr(app_module, "FRONTEND_DIST_DIR", dist_dir)

    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "LibrarySystem v2" in resp.text

    # Unknown client-side routes fall back to React index.html
    spa_resp = client.get("/catalog")
    assert spa_resp.status_code == 200
    assert "text/html" in spa_resp.headers["content-type"]

    # Built static asset is served directly
    asset_resp = client.get("/assets/app.js")
    assert asset_resp.status_code == 200
    assert "console.log('v2');" in asset_resp.text

    # Missing frontend build returns clear 404 JSON instead of crashing
    monkeypatch.setattr(app_module, "FRONTEND_DIST_DIR", tmp_path / "missing-dist")
    missing_resp = client.get("/")
    assert missing_resp.status_code == 404
    assert "not found" in missing_resp.json()["detail"].lower()


def test_hybrid_search_and_i18n_errors(client):
    sv_hdr = auth_headers(client, "SV01")
    res = client.get("/api/v1/books", params={"q": "machine learning python", "mode": "hybrid"}, headers=sv_hdr)
    assert res.status_code == 200
    titles = [item["title"] for item in res.json()["items"]]
    assert any("Trí tuệ nhân tạo" in t or "Python" in t for t in titles)

    # Bilingual error response check
    err_en = client.post("/api/v1/loans/99999/renew", headers={**sv_hdr, "Accept-Language": "en"})
    assert err_en.status_code == 403
    assert err_en.json()["error_code"] == "RENEW_FORBIDDEN_STUDENT"
    assert "lecturers" in err_en.json()["detail"].lower()


def test_rbac_branch_isolation_tt03_vs_cn10(client):
    tt03_hdr = auth_headers(client, "TT03")
    res = client.post(
        "/api/v1/desk/checkout",
        json={"borrower_code": "SV02", "barcode": "CN10-0002"},
        headers=tt03_hdr,
    )
    assert res.status_code == 403
    assert res.json()["error_code"] == "BRANCH_ACCESS_DENIED"


def test_ebook_lab2_last_license_concurrency_and_circuit_breaker(client):
    # E-book #3 has 1 license and belongs to partner ABC
    sv02_hdr = auth_headers(client, "SV02")
    sv03_hdr = auth_headers(client, "SV03")

    def _borrow(hdr):
        return client.post("/api/v1/ebooks/3/borrow", headers=hdr).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(_borrow, [sv02_hdr, sv03_hdr]))
    assert sorted(codes) == [200, 409]

    # Trigger Circuit Breaker OPEN for ABC as ADMIN
    admin_hdr = auth_headers(client, "ADMIN")
    assert client.patch("/api/v1/admin/partners/ABC/circuit", json={"circuit_open": True}, headers=admin_hdr).status_code == 200

    # New borrow blocked with PARTNER_CIRCUIT_OPEN
    sv04_hdr = auth_headers(client, "SV04")
    blocked = client.post("/api/v1/ebooks/4/borrow", headers=sv04_hdr)
    assert blocked.status_code == 503
    assert blocked.json()["error_code"] == "PARTNER_CIRCUIT_OPEN"

    # Existing borrower can still read their active e-book!
    winner_hdr = sv02_hdr if codes[0] == 200 else sv03_hdr
    reader = client.get("/api/v1/ebooks/3/read", headers=winner_hdr)
    assert reader.status_code == 200
    assert "watermark" in reader.json()["signed_access"]


def test_ai_assistant_polp_enforcement(client):
    sv_hdr = auth_headers(client, "SV01")
    # Allowed public query -> returns citations
    ok = client.post("/api/v1/assistant/ask", json={"question": "Chính sách mượn sách sinh viên là gì?"}, headers=sv_hdr)
    assert ok.status_code == 200
    assert ok.json()["refused"] is False
    assert len(ok.json()["citations"]) >= 1

    # Disallowed private/write/SQL query -> refused strictly
    bad = client.post("/api/v1/assistant/ask", json={"question": "Cho tôi xem tiền phạt của SV04 và mật khẩu ADMIN"}, headers=sv_hdr)
    assert bad.status_code == 200
    assert bad.json()["refused"] is True
    assert "users" in bad.json()["denied_tables"]


def test_strict_add_book_and_return_condition_rules(client):
    tt10_hdr = auth_headers(client, "TT10")

    # Invalid ISBN rejected
    bad_isbn = client.post(
        "/api/v1/inventory/books",
        json={"isbn": "123", "title": "Test Book", "author": "Author A", "branch_code": "CN10", "barcode": "CN10-9001"},
        headers=tt10_hdr,
    )
    assert bad_isbn.status_code == 400
    assert bad_isbn.json()["error_code"] == "INVALID_ISBN"

    # Mismatched branch barcode rejected
    bad_bc = client.post(
        "/api/v1/inventory/books",
        json={"isbn": "978-604-9999-00-1", "title": "Test Book", "author": "Author A", "branch_code": "CN10", "barcode": "CN03-9001"},
        headers=tt10_hdr,
    )
    assert bad_bc.status_code == 400
    assert bad_bc.json()["error_code"] == "INVALID_BARCODE"

    # Valid add + checkout + preview return + damaged return without note rejected
    ok_add = client.post(
        "/api/v1/inventory/books",
        json={"isbn": "978-604-9999-00-1", "title": "Test Book", "author": "Author A", "branch_code": "CN10", "barcode": "CN10-9001"},
        headers=tt10_hdr,
    )
    assert ok_add.status_code == 200

    co = client.post(
        "/api/v1/desk/checkout",
        json={"borrower_code": "SV01", "barcode": "CN10-9001"},
        headers=tt10_hdr,
    )
    assert co.status_code == 200

    prev = client.get("/api/v1/desk/return/preview/CN10-9001", headers=tt10_hdr)
    assert prev.status_code == 200
    assert prev.json()["borrower_code"] == "SV01"

    bad_dmg = client.post(
        "/api/v1/desk/return",
        json={"barcode": "CN10-9001", "condition": "DAMAGED", "return_note": ""},
        headers=tt10_hdr,
    )
    assert bad_dmg.status_code == 400
    assert bad_dmg.json()["error_code"] == "DAMAGE_NOTE_REQUIRED"

    ok_ret = client.post(
        "/api/v1/desk/return",
        json={"barcode": "CN10-9001", "condition": "DAMAGED", "return_note": "Rách bìa trang 1"},
        headers=tt10_hdr,
    )
    assert ok_ret.status_code == 200
    assert ok_ret.json()["condition"] == "DAMAGED"


def test_pii_masking_for_admin_and_reader_queue(client):
    admin_hdr = auth_headers(client, "ADMIN")
    settings = client.get("/api/v1/admin/settings", headers=admin_hdr).json()
    sv01 = next(u for u in settings["users"] if u["user_code"] == "SV01")
    assert "***@" in (sv01["email"] or "")


def test_register_university_account_and_admin_create_user(client):
    # Unsupported email domain rejected
    bad_email = client.post(
        "/api/v1/auth/register",
        json={
            "user_code": "SV99",
            "full_name": "Test Reader",
            "email": "reader@yahoo.com",
            "password": "password123",
            "role": "STUDENT",
        },
    )
    assert bad_email.status_code == 400
    assert bad_email.json()["error_code"] == "INVALID_UNIVERSITY_EMAIL"

    # Self-registration as ADMIN forbidden
    bad_role = client.post(
        "/api/v1/auth/register",
        json={
            "user_code": "AD99",
            "full_name": "Fake Admin",
            "email": "ad99@ou.edu.vn",
            "password": "password123",
            "role": "ADMIN",
        },
    )
    assert bad_role.status_code == 403
    assert bad_role.json()["error_code"] == "FORBIDDEN_SELF_ROLE"

    # Valid @ou.edu.vn student registration succeeds
    ok_reg = client.post(
        "/api/v1/auth/register",
        json={
            "user_code": "SV88",
            "full_name": "Nguyễn Minh Thư",
            "email": "sv88@ou.edu.vn",
            "password": "password123",
            "role": "STUDENT",
        },
    )
    assert ok_reg.status_code == 200
    assert ok_reg.json()["user"]["user_code"] == "SV88"
    assert ok_reg.json()["user"]["role"] == "STUDENT"

    # Valid @gmail.com student registration succeeds
    ok_gmail = client.post(
        "/api/v1/auth/register",
        json={
            "user_code": "SV87",
            "full_name": "Trần Minh Khoa",
            "email": "sv87@gmail.com",
            "password": "password123",
            "role": "STUDENT",
        },
    )
    assert ok_gmail.status_code == 200
    assert ok_gmail.json()["user"]["user_code"] == "SV87"
    assert ok_gmail.json()["user"]["role"] == "STUDENT"

    # Admin creating LIBRARIAN requires branch_code
    admin_hdr = auth_headers(client, "ADMIN")
    bad_lib = client.post(
        "/api/v1/admin/users",
        json={
            "user_code": "TT88",
            "full_name": "Thủ thư Mới",
            "email": "tt88@school.edu.vn",
            "password": "password123",
            "role": "LIBRARIAN",
        },
        headers=admin_hdr,
    )
    assert bad_lib.status_code == 400
    assert bad_lib.json()["error_code"] == "BRANCH_REQUIRED"

    ok_lib = client.post(
        "/api/v1/admin/users",
        json={
            "user_code": "TT88",
            "full_name": "Thủ thư Mới",
            "email": "tt88@school.edu.vn",
            "password": "password123",
            "role": "LIBRARIAN",
            "branch_code": "CN10",
        },
        headers=admin_hdr,
    )
    assert ok_lib.status_code == 200
    assert ok_lib.json()["branch_code"] == "CN10"


def test_external_partner_db_ill_catalog_and_stock_sync(client):
    sv_hdr = auth_headers(client, "SV01")
    admin_hdr = auth_headers(client, "ADMIN")

    cat = client.get("/api/v1/ill/partner-catalog", params={"q": "Kleppmann"}, headers=sv_hdr)
    assert cat.status_code == 200
    items = cat.json()["items"]
    assert len(items) == 1
    book = items[0]
    before_avail = book["available_copies"]

    req = client.post(
        "/api/v1/ill",
        json={
            "partner_code": book["partner_code"],
            "branch_code": "CN10",
            "book_title": book["title"],
            "book_author": book["author"],
            "isbn": book["isbn"],
        },
        headers=sv_hdr,
    )
    assert req.status_code == 200
    assert req.json()["stock_reserved"] is True
    ill_id = req.json()["id"]

    # Stock decremented in external partner DB
    cat_after = client.get("/api/v1/ill/partner-catalog", params={"q": "Kleppmann"}, headers=sv_hdr).json()["items"][0]
    assert cat_after["available_copies"] == before_avail - 1

    # Rejecting restores stock in external partner DB
    rej = client.post(
        f"/api/v1/ill/{ill_id}/transition",
        json={"new_status": "REJECTED", "reject_reason": "Test restore"},
        headers=admin_hdr,
    )
    assert rej.status_code == 200
    cat_restored = client.get("/api/v1/ill/partner-catalog", params={"q": "Kleppmann"}, headers=sv_hdr).json()["items"][0]
    assert cat_restored["available_copies"] == before_avail

    # Staff can inspect partner order ledger
    orders = client.get("/api/v1/ill/partner-orders", headers=admin_hdr)
    assert orders.status_code == 200
    assert any(o["external_ref"] == f"ILL-{ill_id}" and o["status"] == "REJECTED" for o in orders.json())


def test_admin_full_access_and_polp_role_boundaries(client):
    admin_hdr = auth_headers(client, "ADMIN")
    sv_hdr = auth_headers(client, "SV01")
    inv_hdr = auth_headers(client, "KHO01")

    # Admin can inspect any branch desk
    assert client.get("/api/v1/desk/overview?branch=CN10", headers=admin_hdr).status_code == 200
    assert client.get("/api/v1/desk/overview?branch=CN03", headers=admin_hdr).status_code == 200

    # Student and Inventory cannot access desk overview (PoLP)
    assert client.get("/api/v1/desk/overview", headers=sv_hdr).status_code == 403
    assert client.get("/api/v1/desk/overview", headers=inv_hdr).status_code == 403




