"""Idempotent seed script for LibrarySystem v2.0 (Print + E-books Lab 2 + Notifications + AI PoLP Knowledge)."""
from datetime import date, timedelta

from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.persistence.database import Base, SessionLocal, engine
from backend.src.adapters.outbound.persistence.models import (
    BookModel,
    BranchModel,
    CopyModel,
    EbookModel,
    FineModel,
    HolidayModel,
    LoanModel,
    NotificationModel,
    NotificationPreferenceModel,
    PartnerLibraryModel,
    PolicyModel,
    PublicKnowledgeChunkModel,
    UserModel,
)
from backend.src.adapters.outbound.persistence.views import ensure_public_views
from backend.src.application.services import DEFAULT_POLICIES, auth_adapter, storage_adapter
from backend.src.domain.rules.text_norm import normalize_isbn, normalize_text


def seed_v2() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_public_views(engine)
    db = SessionLocal()
    try:
        if db.query(BranchModel).first():
            print("library_v2.db already seeded; skipping.")
            return

        # 1. Branches
        branches = [
            BranchModel(code="CN10", name="Chi nhánh Quận 10", area="Quận 10, TP.HCM", address="268 Lý Thường Kiệt, P.14, Q.10", phone="028-3864-7256", opening_hours="07:30 - 20:00 (T2-T7)", closed_weekday=6, latitude=10.7721, longitude=106.6579),
            BranchModel(code="CN03", name="Chi nhánh Quận 3", area="Quận 3, TP.HCM", address="97 Võ Văn Tần, P. Võ Thị Sáu, Q.3", phone="028-3930-0123", opening_hours="07:30 - 19:30 (T2-T7)", closed_weekday=6, latitude=10.7769, longitude=106.6904),
            BranchModel(code="CNNB", name="Chi nhánh Nhà Bè", area="Huyện Nhà Bè, TP.HCM", address="Khu đô thị Nam Sài Gòn, Nhà Bè", phone="028-3781-0456", opening_hours="08:00 - 18:00 (T2-T7)", closed_weekday=6, latitude=10.6952, longitude=106.7042),
        ]
        db.add_all(branches)

        # 2. Partner library (ĐH ABC)
        db.add(PartnerLibraryModel(
            code="ABC",
            name="Thư viện Đại học ABC",
            address="123 Nguyễn Văn Cừ, Q.5, TP.HCM",
            phone="028-3835-9999",
            website_url="https://library.abc.edu.vn",
            latitude=10.7629,
            longitude=106.6822,
            status="ACTIVE",
        ))
        db.flush()

        # 3. Policies (Request #2 + Lab 2 E-books)
        for key, (val, desc_vi, desc_en) in DEFAULT_POLICIES.items():
            db.add(PolicyModel(key=key, value=val, description=desc_vi, description_en=desc_en, updated_at=default_clock.now()))

        # 4. Holidays (30/4 & 1/5)
        yr = default_clock.today().year
        for code in ("CN10", "CN03", "CNNB"):
            db.add(HolidayModel(branch_code=code, holiday_date=date(yr, 4, 30), reason="Ngày Giải phóng miền Nam"))
            db.add(HolidayModel(branch_code=code, holiday_date=date(yr, 5, 1), reason="Ngày Quốc tế Lao động"))

        # 5. 14 Users (password: 123456)
        pw_hash = auth_adapter.hash_password("123456")
        users_data = [
            ("SV01", "Nguyễn Văn An", "sv01@school.edu.vn", "STUDENT", None),
            ("SV02", "Trần Thị Bình", "sv02@school.edu.vn", "STUDENT", None),
            ("SV03", "Lê Hoàng Cường", "sv03@school.edu.vn", "STUDENT", None),
            ("SV04", "Phạm Minh Dung", "sv04@school.edu.vn", "STUDENT", None),
            ("SV05", "Võ Thị Em", "sv05@school.edu.vn", "STUDENT", None),
            ("GV01", "TS. Đỗ Quang Hải", "gv01@school.edu.vn", "LECTURER", None),
            ("GV02", "ThS. Ngô Thu Hà", "gv02@school.edu.vn", "LECTURER", None),
            ("GV03", "PGS. Huỳnh Thanh Tùng", "gv03@school.edu.vn", "LECTURER", None),
            ("TT10", "Thủ thư Quận 10", "tt10@school.edu.vn", "LIBRARIAN", "CN10"),
            ("TT03", "Thủ thư Quận 3", "tt03@school.edu.vn", "LIBRARIAN", "CN03"),
            ("TTNB", "Thủ thư Nhà Bè", "ttnb@school.edu.vn", "LIBRARIAN", "CNNB"),
            ("KHO01", "Quản lý kho", "kho01@school.edu.vn", "INVENTORY", None),
            ("KT01", "Kế toán thư viện", "kt01@school.edu.vn", "ACCOUNTANT", None),
            ("ADMIN", "Quản trị viên Hệ thống", "admin@school.edu.vn", "ADMIN", None),
        ]
        for code, name, email, role, branch in users_data:
            db.add(UserModel(user_code=code, full_name=name, email=email, password_hash=pw_hash, role=role, branch_code=branch, is_active=True))
        db.flush()
        for code, _name, _email, _role, _branch in users_data:
            db.add(NotificationPreferenceModel(user_code=code, in_app_enabled=True, email_enabled=True, sms_enabled=False, remind_due_days_before=3))
        db.flush()

        # 6. 8 Books + 48 Copies
        books_data = [
            ("978-604-1234-56-7", "Lập trình Python căn bản", "Nguyễn Văn Minh", "NXB Giáo Dục", 2024, "Lập trình", "Hướng dẫn nhập môn Python từ biến, vòng lặp, OOP đến xử lý dữ liệu cho người mới bắt đầu."),
            ("978-604-2233-44-5", "Cấu trúc dữ liệu và giải thuật", "Trần Quốc Bảo", "NXB Đại học Quốc gia", 2023, "Khoa học máy tính", "Phân tích thuật toán, cây, đồ thị, quy hoạch động và tối ưu hiệu năng phần mềm."),
            ("978-604-3344-55-6", "Cơ sở dữ liệu nâng cao", "Lê Thị Mai", "NXB Bách Khoa", 2024, "Cơ sở dữ liệu", "Thiết kế chuẩn hóa ERD, SQL, PostgreSQL, indexing và giao dịch đồng thời."),
            ("978-604-4455-66-7", "Kỹ thuật phần mềm hiện đại", "Phạm Hoàng Nam", "NXB Khoa học Kỹ thuật", 2025, "Kỹ thuật phần mềm", "Kiến trúc Hexagonal, Clean Architecture, kiểm thử tự động, bảo trì và tiến hóa hệ thống."),
            ("978-604-5566-77-8", "Trí tuệ nhân tạo và học máy", "Đặng Văn Hùng", "NXB Thông tin & Truyền thông", 2025, "AI / Machine Learning", "Machine learning cho người mới bắt đầu với ví dụ Python, hồi quy, phân lớp và RAG."),
            ("978-604-6677-88-9", "Lập trình Java nâng cao", "Hoàng Thị Lan", "NXB Đại học Quốc gia", 2023, "Lập trình", "OOP, Streams, concurrency và thiết kế backend vững chắc bằng Java."),
            ("978-604-7788-99-0", "An toàn thông tin & OAuth2", "Ngô Đức Trọng", "NXB Bách Khoa", 2025, "Bảo mật", "Nguyên tắc đặc quyền ít nhất (PoLP), OAuth2/OIDC, PKCE, phòng chống CSRF và Prompt Injection."),
            ("978-604-8899-00-1", "Thiết kế giao diện người dùng (UI/UX)", "Vũ Thanh Hằng", "NXB Mỹ Thuật", 2024, "Thiết kế", "Typography tiếng Việt, độ tương phản WCAG 2.1 AA, design tokens và trải nghiệm đọc bền vững."),
        ]
        books = []
        for isbn, title, author, pub, year, cat, summary in books_data:
            b = BookModel(
                isbn=isbn, isbn_norm=normalize_isbn(isbn),
                title=title, title_norm=normalize_text(title),
                author=author, author_norm=normalize_text(author),
                publisher=pub, publish_year=year, category=cat, summary=summary,
            )
            db.add(b)
            books.append(b)
        db.flush()

        for b_idx, book in enumerate(books):
            for br in ("CN10", "CN03", "CNNB"):
                for copy_num in (1, 2):
                    seq = b_idx * 2 + copy_num
                    db.add(CopyModel(
                        barcode=f"{br}-{seq:04d}",
                        book_id=book.id,
                        branch_code=br,
                        status="AVAILABLE",
                        shelf_location=f"Kệ {chr(65 + b_idx)}-Tầng {copy_num}",
                    ))
        db.flush()

        # 7. Sample fine for SV04 (10.000đ) + sample loan for Analytics
        sv04 = db.query(UserModel).filter(UserModel.user_code == "SV04").first()
        sv01 = db.query(UserModel).filter(UserModel.user_code == "SV01").first()
        sample_copy_ret = db.query(CopyModel).filter(CopyModel.barcode == "CN10-0016").first()
        today = default_clock.today()
        old_loan = LoanModel(
            user_id=sv04.id,
            copy_id=sample_copy_ret.id,
            borrow_branch_code="CN10",
            return_branch_code="CN10",
            borrow_date=today - timedelta(days=36),
            due_date=today - timedelta(days=6),
            return_date=today - timedelta(days=1),
            status="RETURNED",
            borrowed_at_hour=10,
        )
        db.add(old_loan)
        db.flush()
        db.add(FineModel(
            loan_id=old_loan.id,
            user_id=sv04.id,
            late_days=5,
            amount_vnd=10000,
            deducted_points=5,
            point_type="REN_LUYEN",
            paid=False,
            created_at=default_clock.now() - timedelta(days=1),
        ))

        # Active sample loan for SV01 so My Loans looks lively
        sample_copy_active = db.query(CopyModel).filter(CopyModel.barcode == "CN10-0001").first()
        sample_copy_active.status = "ON_LOAN"
        db.add(LoanModel(
            user_id=sv01.id,
            copy_id=sample_copy_active.id,
            borrow_branch_code="CN10",
            borrow_date=today - timedelta(days=7),
            due_date=today + timedelta(days=23),
            status="ON_LOAN",
            borrowed_at_hour=9,
        ))

        # 8. E-books (Lab 2) with real readable sample files in local storage
        ebooks_data = [
            ("978-604-9000-01-1", "Học máy thực chiến với Python (E-book)", "Đặng Văn Hùng", "AI / Machine Learning", 2, None, "Bản điện tử có ví dụ Scikit-learn, đánh giá mô hình và bài tập thực hành từng chương."),
            ("978-604-9000-02-2", "Kiến trúc Hexagonal & FastAPI (E-book)", "Phạm Hoàng Nam", "Kỹ thuật phần mềm", 3, None, "Tách biệt Domain Core, Ports & Adapters, kiểm thử hợp đồng và triển khai Azure."),
            ("978-604-9000-03-3", "OAuth2, OIDC & PoLP cho Hệ thống AI (E-book)", "Ngô Đức Trọng", "Bảo mật", 1, "ABC", "Tài nguyên liên kết từ ĐH ABC về xác thực doanh nghiệp và bảo mật AI trợ lý đọc."),
            ("978-604-9000-04-4", "Thiết kế Giao diện Thư viện Quốc gia (E-book)", "Vũ Thanh Hằng", "Thiết kế", 2, "ABC", "Ứng dụng nguyên tắc typography tiếng Việt, độ tương phản cao và hệ thống token."),
        ]
        for idx, (isbn, title, author, cat, lic, partner, summary) in enumerate(ebooks_data, start=1):
            key = f"ebook_{idx}.md"
            sample_body = (
                f"# {title}\n\n"
                f"**Tác giả:** {author}  \n"
                f"**ISBN:** {isbn}  \n"
                f"**Nguồn:** {'Đối tác ' + partner if partner else 'Thư viện trường'}\n\n"
                f"## Giới thiệu\n{summary}\n\n"
                f"## Chương 1: Tổng quan & Mục tiêu học tập\n"
                f"Tài liệu điện tử này tuân thủ quy định Lab 2 (Sinh viên: 7 ngày / 3 cuốn / 1 lần gia hạn; "
                f"Giảng viên: 14 ngày / 10 cuốn / 2 lần gia hạn; hệ thống tự động thu hồi 24/7 không tính ngày lễ).\n\n"
                f"## Chương 2: Nội dung trọng tâm\n"
                f"- Khái niệm nền tảng và phân tích kiến trúc.\n"
                f"- Ví dụ minh họa thực tế kèm câu hỏi ôn tập cuối chương.\n"
                f"- Lưu ý: Bản đọc này được đóng dấu watermark theo mã bạn đọc nhằm bảo vệ bản quyền.\n"
            )
            storage_adapter.save_ebook_content(key, sample_body.encode("utf-8"))
            db.add(EbookModel(
                isbn=isbn, title=title, title_norm=normalize_text(title),
                author=author, author_norm=normalize_text(author),
                publisher="NXB Giáo Dục Số", publish_year=2025,
                category=cat, format="MD/HTML", summary=summary,
                object_key=key, total_licenses=lic, available_licenses=lic,
                source_partner_code=partner,
            ))

        # 9. Welcome Notifications
        db.add(NotificationModel(
            user_code="SV01",
            channel="IN_APP",
            event_type="WELCOME",
            title_vi="Chào mừng đến LibrarySystem v2.0",
            title_en="Welcome to LibrarySystem v2.0",
            body_vi="Bạn có thể tra cứu hybrid, mượn E-book Lab 2, dùng thẻ QR động 60s và hỏi Trợ lý đọc AI (PoLP).",
            body_en="Explore hybrid search, Lab 2 e-books, 60s dynamic QR card, and the PoLP AI reading assistant.",
            is_read=False,
            created_at=default_clock.now(),
        ))

        # 10. Public-only AI PoLP Knowledge Chunks (README, Help Guide, Policies)
        knowledge_docs = [
            ("README#Overview", "README", "Tổng quan LibrarySystem v2.0",
             "LibrarySystem v2.0 quản lý 3 chi nhánh (CN10 Quận 10, CN03 Quận 3, CNNB Nhà Bè) và 1 đối tác liên thư viện ĐH ABC. Kiến trúc Hexagonal (Ports & Adapters) với Backend Python FastAPI và Frontend React TypeScript phong cách Thư viện Quốc gia."),
            ("POLICY#PrintRules", "POLICY", "Chính sách mượn sách giấy (Request #2)",
             "Sinh viên: tối đa 4 cuốn, hạn 1 tháng, không gia hạn, phạt trễ 2.000đ/ngày mở cửa (trần 200.000đ) và trừ 5 điểm rèn luyện (REN_LUYEN). Giảng viên: tối đa 20 cuốn, hạn 4 tháng (1 học kỳ), gia hạn 1 lần (+4 tháng khi chưa quá hạn và không có người chờ), 0đ tiền phạt nhưng trừ 5 điểm thi đua (THI_DUA)."),
            ("POLICY#EbookLab2", "POLICY", "Chính sách Sách điện tử E-book (Lab 2)",
             "Sinh viên mượn tối đa 3 e-book, hạn 7 ngày (24/7 không tính ngày lễ), gia hạn 1 lần (+7 ngày). Giảng viên mượn tối đa 10 e-book, hạn 14 ngày, gia hạn 2 lần (+14 ngày/lần). Không phạt tiền, hệ thống tự thu hồi 24/7 và giữ license 24 giờ cho người đầu hàng đợi FIFO."),
            ("HELP#Reservations", "HELP_GUIDE", "Hướng dẫn đặt giữ chỗ & hàng đợi",
             "Sách đang được mượn (ON_LOAN) không được đặt giữ. Chỉ đặt giữ chỗ khi đầu sách có ít nhất 1 bản AVAILABLE. Giữ sách tại chi nhánh nhận trong 3 ngày. Công tắc ưu tiên Giảng viên (CR-2) mặc định TẮT và không đẩy người đã READY_FOR_PICKUP."),
            ("HELP#Login", "HELP_GUIDE", "Hướng dẫn đăng nhập & khóa tài khoản",
             "Đăng nhập bằng mã SV/GV/nhân sự trường (mật khẩu mẫu dev: 123456). Nhập sai 5 lần liên tiếp sẽ tạm khóa 5 phút chống brute-force. Có hỗ trợ cấu hình OAuth2/OIDC SSO trường khi chạy production."),
            ("HELP#PoLP", "HELP_GUIDE", "Nguyên tắc đặc quyền ít nhất (PoLP) của Trợ lý AI",
             "Trợ lý đọc AI chỉ truy cập dữ liệu công khai qua SQL views chỉ đọc (v_public_books_catalog, v_public_branches, v_public_policies) và public_knowledge_chunks. Tuyệt đối KHÔNG đọc users, mật khẩu, fines, loans của người khác, audit_logs, và KHÔNG thực hiện thao tác ghi."),
        ]
        for sid, stype, title, content in knowledge_docs:
            db.add(PublicKnowledgeChunkModel(
                source_id=sid,
                source_type=stype,
                title=title,
                content=content,
                content_norm=normalize_text(f"{title} {content}"),
                updated_at=default_clock.now(),
            ))

        db.commit()
        print("Seed v2.0 thành công! (3 chi nhánh, ĐH ABC, 14 tài khoản, 8 đầu sách/48 bản, 4 e-books, AI PoLP knowledge)")
    finally:
        db.close()


if __name__ == "__main__":
    seed_v2()
