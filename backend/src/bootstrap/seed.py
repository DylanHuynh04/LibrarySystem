"""Idempotent seed script for LibrarySystem v2.0 (Print + E-books Lab 2 + Notifications + AI PoLP Knowledge)."""
from datetime import date, timedelta

from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.partner_db import create_partner_order, seed_partner_db
from backend.src.adapters.outbound.persistence.database import Base, SessionLocal, engine
from backend.src.adapters.outbound.persistence.models import (
    BookModel,
    BranchModel,
    CopyModel,
    EbookModel,
    FineModel,
    HolidayModel,
    ILLRequestModel,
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

        # 2. Partner libraries (ĐH ABC & KTH) + simulated external partner DB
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
        db.add(PartnerLibraryModel(
            code="KTH",
            name="Thư viện Kỹ thuật Quốc gia",
            address="01 Võ Văn Ngân, TP. Thủ Đức, TP.HCM",
            phone="028-3896-8641",
            website_url="https://library.kth.edu.vn",
            latitude=10.8507,
            longitude=106.7719,
            status="ACTIVE",
        ))
        db.flush()
        seed_partner_db()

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

        # 9. Sample ILL request (linked to external partner DB) + Welcome Notifications
        sample_ill = ILLRequestModel(
            partner_code="ABC",
            user_id=sv01.id,
            branch_code="CN10",
            book_title="Clean Architecture",
            book_author="Robert C. Martin",
            isbn="978-0-13-449416-6",
            status="SUBMITTED",
            created_at=default_clock.now(),
            updated_at=default_clock.now(),
        )
        db.add(sample_ill)
        db.flush()
        create_partner_order(
            partner_code="ABC",
            external_ref=f"ILL-{sample_ill.id}",
            requester_code="SV01",
            pickup_branch_code="CN10",
            book_title="Clean Architecture",
            book_author="Robert C. Martin",
            isbn="978-0-13-449416-6",
        )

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
        ensure_rich_demo_data()
        print("Seed v2.0 thành công! (3 chi nhánh, ĐH ABC & KTH, 14 tài khoản, 8 đầu sách/48 bản, 4 e-books, dữ liệu đầy đủ)")
    finally:
        db.close()


def ensure_rich_demo_data() -> None:
    """Idempotently populate missing feature data (holds, transfers, overdue, lecturer loan, e-book loan, ILL, notifications)."""
    from backend.src.adapters.outbound.persistence.models import (
        AuditLogModel,
        EbookHoldModel,
        EbookLoanModel,
        ReservationModel,
        TransferRequestModel,
    )

    seed_partner_db()
    db = SessionLocal()
    try:
        if not db.query(BranchModel).first():
            return

        now = default_clock.now()
        today = default_clock.today()
        changed = False

        # Ensure KTH partner exists
        if not db.query(PartnerLibraryModel).filter_by(code="KTH").first():
            db.add(PartnerLibraryModel(
                code="KTH",
                name="Thư viện Kỹ thuật Quốc gia",
                address="01 Võ Văn Ngân, TP. Thủ Đức, TP.HCM",
                phone="028-3896-8641",
                website_url="https://library.kth.edu.vn",
                latitude=10.8507,
                longitude=106.7719,
                status="ACTIVE",
            ))
            db.flush()
            changed = True

        sv01 = db.query(UserModel).filter_by(user_code="SV01").first()
        sv02 = db.query(UserModel).filter_by(user_code="SV02").first()
        sv03 = db.query(UserModel).filter_by(user_code="SV03").first()
        sv05 = db.query(UserModel).filter_by(user_code="SV05").first()
        gv01 = db.query(UserModel).filter_by(user_code="GV01").first()

        # 1. Lecturer active loan (GV01) so renew (+4 months) can be tested
        if gv01 and not db.query(LoanModel).filter_by(user_id=gv01.id, status="ON_LOAN").first():
            c_gv = db.query(CopyModel).filter_by(barcode="CN10-0005", status="AVAILABLE").first()
            if c_gv:
                c_gv.status = "ON_LOAN"
                db.add(LoanModel(
                    user_id=gv01.id,
                    copy_id=c_gv.id,
                    borrow_branch_code="CN10",
                    borrow_date=today - timedelta(days=14),
                    due_date=today + timedelta(days=106),
                    status="ON_LOAN",
                    borrowed_at_hour=14,
                ))
                changed = True

        # 2. Overdue active loan (SV03) so overdue return & fine calc can be tested
        if sv03 and not db.query(LoanModel).filter_by(user_id=sv03.id, status="ON_LOAN").first():
            c_ov = db.query(CopyModel).filter_by(barcode="CN10-0007", status="AVAILABLE").first()
            if c_ov:
                c_ov.status = "ON_LOAN"
                db.add(LoanModel(
                    user_id=sv03.id,
                    copy_id=c_ov.id,
                    borrow_branch_code="CN10",
                    borrow_date=today - timedelta(days=35),
                    due_date=today - timedelta(days=5),
                    status="ON_LOAN",
                    borrowed_at_hour=15,
                ))
                changed = True

        # 3. Active reservations (READY_FOR_PICKUP at CN10 + PENDING_TRANSFER for CN03)
        if db.query(ReservationModel).count() == 0 and sv02 and sv05:
            c_hold = db.query(CopyModel).filter_by(barcode="CN10-0003", status="AVAILABLE").first()
            if c_hold:
                c_hold.status = "HELD"
                db.add(ReservationModel(
                    user_id=sv02.id,
                    book_id=c_hold.book_id,
                    copy_id=c_hold.id,
                    pickup_branch_code="CN10",
                    status="READY_FOR_PICKUP",
                    created_at=now - timedelta(hours=6),
                    ready_at=now - timedelta(hours=6),
                    expires_at=now + timedelta(days=3),
                ))
                changed = True

            b_tr = db.query(BookModel).filter(BookModel.id != (c_hold.book_id if c_hold else -1)).first()
            if b_tr:
                db.add(ReservationModel(
                    user_id=sv05.id,
                    book_id=b_tr.id,
                    copy_id=None,
                    pickup_branch_code="CN03",
                    status="PENDING_TRANSFER",
                    created_at=now - timedelta(hours=3),
                ))
                changed = True

        # 4. In-transit transfer (CN03 -> CN10)
        if db.query(TransferRequestModel).count() == 0:
            c_tr = db.query(CopyModel).filter_by(barcode="CN03-0009", status="AVAILABLE").first()
            if c_tr:
                c_tr.status = "IN_TRANSIT"
                db.add(TransferRequestModel(
                    copy_id=c_tr.id,
                    from_branch_code="CN03",
                    to_branch_code="CN10",
                    reason="CROSS_BRANCH_RETURN",
                    status="IN_TRANSIT",
                    created_by="TT03",
                    created_at=now - timedelta(hours=4),
                ))
                changed = True

        # 5. E-book active loan (SV01) & waitlist (GV01)
        if db.query(EbookLoanModel).count() == 0 and sv01:
            eb1 = db.query(EbookModel).order_by(EbookModel.id).first()
            if eb1 and eb1.available_licenses > 0:
                eb1.available_licenses -= 1
                db.add(EbookLoanModel(
                    ebook_id=eb1.id,
                    user_id=sv01.id,
                    borrowed_at=now - timedelta(days=1),
                    due_at=now + timedelta(days=6),
                    renew_count=0,
                    status="ACTIVE",
                ))
                changed = True

        if db.query(EbookHoldModel).count() == 0 and gv01:
            eb_wait = db.query(EbookModel).filter_by(source_partner_code="ABC").first()
            if eb_wait:
                db.add(EbookHoldModel(
                    ebook_id=eb_wait.id,
                    user_id=gv01.id,
                    status="WAITING",
                    created_at=now - timedelta(hours=2),
                ))
                changed = True

        # 6. ILL requests linked with external partner DB
        if db.query(ILLRequestModel).count() == 0 and sv01 and gv01:
            ill1 = ILLRequestModel(
                partner_code="ABC",
                user_id=sv01.id,
                branch_code="CN10",
                book_title="Clean Architecture",
                book_author="Robert C. Martin",
                isbn="978-0-13-449416-6",
                status="SUBMITTED",
                created_at=now - timedelta(days=1),
                updated_at=now - timedelta(days=1),
            )
            ill2 = ILLRequestModel(
                partner_code="KTH",
                user_id=gv01.id,
                branch_code="CN03",
                book_title="Designing Machine Learning Systems",
                book_author="Chip Huyen",
                isbn="978-1-098-13660-4",
                status="APPROVED",
                created_at=now - timedelta(days=2),
                updated_at=now - timedelta(hours=12),
            )
            db.add_all([ill1, ill2])
            db.flush()
            create_partner_order("ABC", f"ILL-{ill1.id}", "SV01", "CN10", ill1.book_title, ill1.book_author, ill1.isbn or "")
            create_partner_order("KTH", f"ILL-{ill2.id}", "GV01", "CN03", ill2.book_title, ill2.book_author, ill2.isbn or "")
            changed = True

        # 7. Notifications for key demo roles
        if db.query(NotificationModel).count() <= 1:
            db.add_all([
                NotificationModel(
                    user_code="SV02",
                    channel="IN_APP",
                    event_type="HOLD_READY",
                    title_vi="Sách giữ chỗ sẵn sàng nhận tại CN10",
                    title_en="Hold ready for pickup at CN10",
                    body_vi="Bản sách CN10-0003 đang được giữ cho bạn trong 3 ngày tại quầy Quận 10.",
                    body_en="Copy CN10-0003 is held for you for 3 days at CN10 desk.",
                    is_read=False,
                    created_at=now - timedelta(hours=6),
                ),
                NotificationModel(
                    user_code="SV03",
                    channel="IN_APP",
                    event_type="OVERDUE_REMINDER",
                    title_vi="Nhắc trả sách quá hạn (CN10-0007)",
                    title_en="Overdue return reminder (CN10-0007)",
                    body_vi="Khoản mượn CN10-0007 đã quá hạn 5 ngày. Vui lòng hoàn trả tại quầy.",
                    body_en="Copy CN10-0007 is 5 days overdue. Please return it at the desk.",
                    is_read=False,
                    created_at=now - timedelta(hours=2),
                ),
                NotificationModel(
                    user_code="TT10",
                    channel="IN_APP",
                    event_type="TRANSFER_INCOMING",
                    title_vi="Chuyến sách CN03 → CN10 đang vận chuyển",
                    title_en="Transfer CN03 → CN10 in transit",
                    body_vi="Bản sách CN03-0009 đang trên đường về chi nhánh CN10.",
                    body_en="Copy CN03-0009 is en route to CN10.",
                    is_read=False,
                    created_at=now - timedelta(hours=4),
                ),
                NotificationModel(
                    user_code="ADMIN",
                    channel="IN_APP",
                    event_type="SYSTEM_READY",
                    title_vi="Hệ thống đã sẵn sàng cho thử nghiệm toàn diện",
                    title_en="System ready for full-access testing",
                    body_vi="Tài khoản ADMIN có toàn quyền kiểm thử quầy thủ thư, kho, phân tích, ILL và cấu hình.",
                    body_en="ADMIN has full access to test desk, inventory, analytics, ILL, and settings.",
                    is_read=False,
                    created_at=now,
                ),
            ])
            changed = True

        # 8. Baseline AuditLogs
        if db.query(AuditLogModel).count() == 0:
            db.add_all([
                AuditLogModel(
                    actor_code="SYSTEM",
                    action="SEED_INIT",
                    entity_type="System",
                    entity_id="v2.0",
                    after_state='{"branches": 3, "partners": ["ABC", "KTH"]}',
                    note="Khởi tạo kho dữ liệu mẫu đầy đủ cho LibrarySystem v2.0",
                    created_at=now - timedelta(days=1),
                ),
                AuditLogModel(
                    actor_code="TT03",
                    action="CREATE_TRANSFER",
                    entity_type="TransferRequest",
                    entity_id="1",
                    after_state='{"barcode": "CN03-0009", "from": "CN03", "to": "CN10"}',
                    created_at=now - timedelta(hours=4),
                ),
            ])
            changed = True

        if changed:
            db.commit()
    finally:
        db.close()

    seed_full_demo_extensions()


def seed_full_demo_extensions() -> None:
    """Ensure every user-facing feature & all 5 copy states have rich, realistic demo records."""
    from backend.src.adapters.outbound.persistence.models import (
        PartnerSyncLogModel,
        ReservationModel,
        TransferRequestModel,
    )

    db = SessionLocal()
    try:
        if not db.query(BranchModel).first():
            return

        now = default_clock.now()
        today = default_clock.today()
        changed = False

        sv01 = db.query(UserModel).filter_by(user_code="SV01").first()
        sv02 = db.query(UserModel).filter_by(user_code="SV02").first()
        sv03 = db.query(UserModel).filter_by(user_code="SV03").first()
        sv04 = db.query(UserModel).filter_by(user_code="SV04").first()
        sv05 = db.query(UserModel).filter_by(user_code="SV05").first()
        gv01 = db.query(UserModel).filter_by(user_code="GV01").first()
        gv02 = db.query(UserModel).filter_by(user_code="GV02").first()

        # 1. Ensure at least 1 LOST copy so 5-state inventory chart shows all 5 states
        if db.query(CopyModel).filter_by(status="LOST").count() == 0:
            c_lost = db.query(CopyModel).filter_by(barcode="CNNB-0016", status="AVAILABLE").first()
            if c_lost:
                c_lost.status = "LOST"
                changed = True

        # 2. Additional historical returned loans & fines (paid SV, lecturer THI_DUA, CN03 unpaid)
        if db.query(FineModel).count() < 3 and sv02 and gv02 and sv05:
            extra_fines = [
                ("CN03-0014", sv02, "CN03", "CN03", 40, 10, 3, 4, 8000, 5, "REN_LUYEN", False, 11),
                ("CNNB-0014", gv02, "CNNB", "CNNB", 130, 8, 2, 6, 0, 5, "THI_DUA", True, 16),
                ("CN10-0014", sv05, "CN10", "CN10", 50, 20, 14, 6, 12000, 5, "REN_LUYEN", True, 10),
            ]
            for bc, u, b_br, r_br, b_ago, d_ago, r_ago, late, amt, pts, ptype, paid, hr in extra_fines:
                cp = db.query(CopyModel).filter_by(barcode=bc).first()
                if not cp:
                    continue
                ln = LoanModel(
                    user_id=u.id,
                    copy_id=cp.id,
                    borrow_branch_code=b_br,
                    return_branch_code=r_br,
                    borrow_date=today - timedelta(days=b_ago),
                    due_date=today - timedelta(days=d_ago),
                    return_date=today - timedelta(days=r_ago),
                    status="RETURNED",
                    borrowed_at_hour=hr,
                )
                db.add(ln)
                db.flush()
                db.add(FineModel(
                    loan_id=ln.id,
                    user_id=u.id,
                    late_days=late,
                    amount_vnd=amt,
                    deducted_points=pts,
                    point_type=ptype,
                    paid=paid,
                    paid_by="KT01" if paid else None,
                    paid_at=(now - timedelta(days=r_ago)) if paid else None,
                    created_at=now - timedelta(days=r_ago),
                ))
                changed = True

        # 3. Extra branch hold so CN03 desk (TT03) & ADMIN branch switch have READY_FOR_PICKUP
        if db.query(ReservationModel).filter_by(pickup_branch_code="CN03", status="READY_FOR_PICKUP").count() == 0 and sv03:
            c_cn03 = db.query(CopyModel).filter_by(barcode="CN03-0004", status="AVAILABLE").first()
            if c_cn03:
                c_cn03.status = "HELD"
                db.add(ReservationModel(
                    user_id=sv03.id,
                    book_id=c_cn03.book_id,
                    copy_id=c_cn03.id,
                    pickup_branch_code="CN03",
                    status="READY_FOR_PICKUP",
                    created_at=now - timedelta(hours=8),
                    ready_at=now - timedelta(hours=8),
                    expires_at=now + timedelta(days=3),
                ))
                changed = True

        # 4. Extra historical RECEIVED transfer + CNNB incoming transfer
        if db.query(TransferRequestModel).count() < 2:
            c_hist = db.query(CopyModel).filter_by(barcode="CNNB-0010").first()
            if c_hist:
                db.add(TransferRequestModel(
                    copy_id=c_hist.id,
                    from_branch_code="CN10",
                    to_branch_code="CNNB",
                    reason="RESERVATION",
                    status="RECEIVED",
                    created_by="TT10",
                    confirmed_by="TTNB",
                    created_at=now - timedelta(days=3),
                    resolved_at=now - timedelta(days=2),
                ))
                changed = True

        # 5. Additional ILL requests across lifecycle stages synced to partner_library.db
        if db.query(ILLRequestModel).count() < 3 and gv01 and sv04:
            ill_samples = [
                ("KTH", gv01, "CN03", "Designing Machine Learning Systems", "Chip Huyen", "978-1-098-13660-4", "APPROVED"),
                ("ABC", sv04, "CN10", "Learning Azure Cloud Native", "Microsoft Press", "978-1-098-11936-2", "IN_TRANSIT"),
            ]
            for pcode, u, br, title, author, isbn, st in ill_samples:
                if db.query(ILLRequestModel).filter_by(book_title=title).first():
                    continue
                row = ILLRequestModel(
                    partner_code=pcode,
                    user_id=u.id,
                    branch_code=br,
                    book_title=title,
                    book_author=author,
                    isbn=isbn,
                    status=st,
                    created_at=now - timedelta(days=2),
                    updated_at=now - timedelta(hours=6),
                )
                db.add(row)
                db.flush()
                create_partner_order(pcode, f"ILL-{row.id}", u.user_code, br, title, author, isbn)
                from backend.src.adapters.outbound.partner_db import sync_partner_order_status
                sync_partner_order_status(f"ILL-{row.id}", st, note="Demo workflow sync")
                changed = True

        # 6. Partner sync log for KTH
        if not db.query(PartnerSyncLogModel).filter_by(partner_code="KTH").first():
            db.add(PartnerSyncLogModel(
                partner_code="KTH",
                status="OK",
                message="Đồng bộ 6 đầu sách từ đối tác KTH thành công.",
                details_json="[]",
                synced_at=now - timedelta(hours=5),
            ))
            changed = True

        # 7. Ensure SV01 & GV01 have notifications for demo inbox
        if sv01 and db.query(NotificationModel).filter_by(user_code="SV01").count() < 2:
            db.add(NotificationModel(
                user_code="SV01",
                channel="IN_APP",
                event_type="ILL_UPDATE",
                title_vi="Yêu cầu ILL Clean Architecture đang được xử lý",
                title_en="ILL request Clean Architecture is being processed",
                body_vi="Thư viện ĐH ABC đã tiếp nhận yêu cầu mượn liên thư viện của bạn.",
                body_en="Partner library ABC received your inter-library loan request.",
                is_read=False,
                created_at=now - timedelta(hours=3),
            ))
            changed = True

        if gv01 and db.query(NotificationModel).filter_by(user_code="GV01").count() == 0:
            db.add(NotificationModel(
                user_code="GV01",
                channel="IN_APP",
                event_type="ILL_APPROVED",
                title_vi="Yêu cầu ILL từ KTH đã được duyệt",
                title_en="ILL request from KTH approved",
                body_vi="Sách Designing Machine Learning Systems đang chờ chuyển về CN03.",
                body_en="Designing Machine Learning Systems is awaiting transit to CN03.",
                is_read=False,
                created_at=now - timedelta(hours=6),
            ))
            changed = True

        if changed:
            db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_v2()
