"""
Script khởi tạo dữ liệu mẫu (Seed Data) cho Hệ thống Thư viện Đa cơ sở.
Bao gồm:
- 3 chi nhánh: CN10 (Quận 10), CN03 (Quận 3), CNNB (Nhà Bè) kèm tọa độ và ngày đóng cửa Chủ nhật.
- 1 thư viện đối tác giả lập: Thư viện Đại học ABC.
- Bảng chính sách mặc định (Policy) theo Request #2 (không hard-code).
- Lịch nghỉ lễ mẫu theo từng chi nhánh (30/4, 1/5, 2/9).
- 14 tài khoản chuẩn: SV01–SV05, GV01–GV03, TT10, TT03, TTNB, KHO01, KT01, ADMIN (mật khẩu: 123456).
- 8 đầu sách và 48 bản sách (mã vạch CN10-0001.., CN03-0001.., CNNB-0001..) + 1 khoản phạt mẫu cho SV04.

Cách chạy: python seed.py
"""
from datetime import date, timedelta

from app.clock import get_now, get_today
from app.database import Base, SessionLocal, engine
from app.models import (
    Book,
    Branch,
    Copy,
    Fine,
    Holiday,
    Loan,
    PartnerLibrary,
    Policy,
    User,
)
from app.services.policy_service import DEFAULT_POLICIES
from app.utils import hash_password, normalize_isbn, normalize_text


def seed_database() -> None:
    """Xóa và tạo lại toàn bộ bảng CSDL rồi nạp dữ liệu mẫu chuẩn."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 1. Tạo 3 chi nhánh thư viện
        branches = [
            Branch(
                code="CN10",
                name="Thư viện cơ sở Quận 10",
                area="Quận 10, TP.HCM",
                address="268 Lý Thường Kiệt, Phường 14, Quận 10, TP.HCM",
                phone="028-3864-7256",
                opening_hours="07:30 - 20:30 (Thứ 2 - Thứ 7)",
                closed_weekday=6,  # Đóng cửa ngày Chủ nhật
                latitude=10.7721,
                longitude=106.6579,
            ),
            Branch(
                code="CN03",
                name="Thư viện cơ sở Quận 3",
                area="Quận 3, TP.HCM",
                address="97 Võ Văn Tần, Phường Võ Thị Sáu, Quận 3, TP.HCM",
                phone="028-3930-0210",
                opening_hours="07:30 - 17:30 (Thứ 2 - Thứ 7)",
                closed_weekday=6,
                latitude=10.7769,
                longitude=106.6904,
            ),
            Branch(
                code="CNNB",
                name="Thư viện cơ sở Nhà Bè",
                area="Huyện Nhà Bè, TP.HCM",
                address="Khu đô thị mới Nhơn Đức, Huyện Nhà Bè, TP.HCM",
                phone="028-3781-8899",
                opening_hours="08:00 - 17:00 (Thứ 2 - Thứ 7)",
                closed_weekday=6,
                latitude=10.6745,
                longitude=106.7012,
            ),
        ]
        db.add_all(branches)

        # 2. Tạo thư viện đối tác giả lập (ĐH ABC)
        partner = PartnerLibrary(
            code="ABC",
            name="Thư viện Đại học ABC",
            address="123 Nguyễn Văn Cừ, Quận 5, TP.HCM",
            phone="028-3835-1234",
            website_url="https://library.abc-university.edu.vn",
            latitude=10.7629,
            longitude=106.6822,
            status="ACTIVE",
        )
        db.add(partner)

        # 3. Nạp bảng chính sách (Policy)
        now = get_now()
        for key, (val, desc) in DEFAULT_POLICIES.items():
            db.add(Policy(key=key, value=val, description=desc, updated_at=now))

        # 4. Nạp ngày lễ mẫu theo từng chi nhánh
        today = get_today()
        year = today.year
        db.add_all([
            Holiday(branch_code="CN10", holiday_date=date(year, 4, 30), reason="Ngày Giải phóng miền Nam 30/4"),
            Holiday(branch_code="CN10", holiday_date=date(year, 5, 1), reason="Ngày Quốc tế Lao động 1/5"),
            Holiday(branch_code="CN03", holiday_date=date(year, 4, 30), reason="Ngày Giải phóng miền Nam 30/4"),
            Holiday(branch_code="CN03", holiday_date=date(year, 5, 1), reason="Ngày Quốc tế Lao động 1/5"),
            Holiday(branch_code="CNNB", holiday_date=date(year, 9, 2), reason="Ngày Quốc khánh 2/9"),
        ])

        # 5. Tạo danh sách người dùng chuẩn (mật khẩu chung: 123456)
        pw_hash = hash_password("123456")
        users = [
            User(user_code="SV01", full_name="Nguyễn Văn An", email="sv01@school.edu.vn", password_hash=pw_hash, role="STUDENT"),
            User(user_code="SV02", full_name="Trần Thị Bình", email="sv02@school.edu.vn", password_hash=pw_hash, role="STUDENT"),
            User(user_code="SV03", full_name="Lê Hoàng Cường", email="sv03@school.edu.vn", password_hash=pw_hash, role="STUDENT"),
            User(user_code="SV04", full_name="Phạm Minh Dung", email="sv04@school.edu.vn", password_hash=pw_hash, role="STUDENT"),
            User(user_code="SV05", full_name="Võ Thị Em", email="sv05@school.edu.vn", password_hash=pw_hash, role="STUDENT"),
            User(user_code="GV01", full_name="TS. Đỗ Quang Hải", email="gv01@school.edu.vn", password_hash=pw_hash, role="LECTURER"),
            User(user_code="GV02", full_name="ThS. Ngô Thu Hà", email="gv02@school.edu.vn", password_hash=pw_hash, role="LECTURER"),
            User(user_code="GV03", full_name="PGS. Huỳnh Thanh Tùng", email="gv03@school.edu.vn", password_hash=pw_hash, role="LECTURER"),
            User(user_code="TT10", full_name="Thủ thư Quận 10", email="tt10@school.edu.vn", password_hash=pw_hash, role="LIBRARIAN", branch_code="CN10"),
            User(user_code="TT03", full_name="Thủ thư Quận 3", email="tt03@school.edu.vn", password_hash=pw_hash, role="LIBRARIAN", branch_code="CN03"),
            User(user_code="TTNB", full_name="Thủ thư Nhà Bè", email="ttnb@school.edu.vn", password_hash=pw_hash, role="LIBRARIAN", branch_code="CNNB"),
            User(user_code="KHO01", full_name="Quản lý kho", email="kho01@school.edu.vn", password_hash=pw_hash, role="INVENTORY"),
            User(user_code="KT01", full_name="Kế toán thư viện", email="kt01@school.edu.vn", password_hash=pw_hash, role="ACCOUNTANT"),
            User(user_code="ADMIN", full_name="Quản trị viên Hệ thống", email="admin@school.edu.vn", password_hash=pw_hash, role="ADMIN"),
        ]
        db.add_all(users)
        db.flush()

        # 6. Tạo 8 đầu sách mẫu kèm cột chuẩn hóa không dấu để tìm kiếm nhanh
        sample_books = [
            ("978-604-1234-56-7", "Lập trình Python căn bản", "Nguyễn Văn Minh", "NXB Giáo Dục", 2024, "Công nghệ thông tin"),
            ("978-604-2233-44-5", "Kỹ thuật phần mềm hiện đại", "Ian Sommerville", "NXB Khoa Học", 2023, "Công nghệ thông tin"),
            ("978-604-3344-55-6", "Cấu trúc dữ liệu và Giải thuật", "Lê Minh Hoàng", "NXB ĐHQG", 2022, "Công nghệ thông tin"),
            ("978-604-4455-66-7", "Cơ sở dữ liệu quan hệ & SQL", "Trần Quốc Bảo", "NXB Bách Khoa", 2023, "Cơ sở dữ liệu"),
            ("978-604-5566-77-8", "Kiểm thử phần mềm thực chiến", "Phạm Ngọc Anh", "NXB Thông Tin", 2025, "Kiểm thử"),
            ("978-604-6677-88-9", "Lập trình Java nâng cao", "Hoàng Tuấn Kiệt", "NXB Giáo Dục", 2024, "Công nghệ thông tin"),
            ("978-604-7788-99-0", "Trí tuệ nhân tạo nhập môn", "Stuart Russell", "NXB Thế Giới", 2023, "AI"),
            ("978-604-8899-00-1", "Mạng máy tính và Bảo mật", "Andrew Tanenbaum", "NXB Khoa Học", 2022, "Mạng máy tính"),
        ]

        books = []
        for isbn, title, author, pub, yr, cat in sample_books:
            b = Book(
                isbn=isbn,
                isbn_norm=normalize_isbn(isbn),
                title=title,
                title_norm=normalize_text(title),
                author=author,
                author_norm=normalize_text(author),
                publisher=pub,
                publish_year=yr,
                category=cat,
            )
            books.append(b)
        db.add_all(books)
        db.flush()

        # 7. Tạo bản sách (Copy) với mã vạch duy nhất theo từng chi nhánh (CN10-0001, CN03-0001, ...)
        counters = {"CN10": 1, "CN03": 1, "CNNB": 1}
        created_copies = []
        for b in books:
            for br in ("CN10", "CN03", "CNNB"):
                for _ in range(2):
                    idx = counters[br]
                    counters[br] += 1
                    barcode = f"{br}-{idx:04d}"
                    c = Copy(
                        barcode=barcode,
                        book_id=b.id,
                        branch_code=br,
                        status="AVAILABLE",
                        shelf_location=f"Kệ {br}-{b.id}",
                    )
                    created_copies.append(c)
        db.add_all(created_copies)
        db.flush()

        # 8. Tạo 1 khoản mượn trả trễ & khoản phạt mẫu cho SV04 (phục vụ kiểm tra báo cáo phạt)
        sv04 = next(u for u in users if u.user_code == "SV04")
        sample_copy = created_copies[0]  # CN10-0001
        past_loan = Loan(
            user_id=sv04.id,
            copy_id=sample_copy.id,
            borrow_branch_code="CN10",
            return_branch_code="CN10",
            borrow_date=today - timedelta(days=40),
            due_date=today - timedelta(days=10),
            return_date=today - timedelta(days=5),
            status="RETURNED",
        )
        db.add(past_loan)
        db.flush()

        db.add(Fine(
            loan_id=past_loan.id,
            user_id=sv04.id,
            late_days=5,
            amount_vnd=10000,
            deducted_points=5,
            point_type="REN_LUYEN",
            paid=False,
            created_at=now,
        ))

        db.commit()
        print("Seed thành công! Đã tạo 3 chi nhánh, ĐH ABC, 14 tài khoản, 8 đầu sách và 48 bản sách.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
