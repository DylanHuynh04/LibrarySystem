# LAB STAGE 06 — FINAL PROJECT REPORT
# Integrated Multi-Campus Library Management System (`LibrarySystem`)

---

## 1. Title Page (Trang bìa)

- **Course:** Software Engineering (Kỹ thuật Phần mềm)
- **Instructor:** Dr. Nguyen Ngoc Truong Minh
- **Team Name:** Bốn Cuốn Sách
- **Date:** 12/12/2026
- **Repository:** https://github.com/DylanHuynh04/LibrarySystem.git

| STT | Họ và Tên | MSSV | Vai trò luân phiên (Tuần 1 → Tuần 3) |
| :-: | :--- | :--- | :--- |
| 1 | **Lê Nguyễn Mai Anh** | `2251010003` | PM (T1) → Dev (T2) → Dev Lead (T3) |
| 2 | **Huỳnh Lê Thanh Hải** | `2251012054` | Customer (T1) → Tester (T2) → QA & Repo Lead (T3) |
| 3 | **Sihabouth Baimone** | `245101N001` | Tester (T1) → Customer (T2) → UAT & Docs (T3) |
| 4 | **Phengsouvanh Thindo** | `245101N004` | Dev (T1) → PM (T2) → PM & Integration (T3) |

---

## 2. Abstract (Tóm tắt đồ án)

**LibrarySystem** là hệ thống quản lý thư viện đa cơ sở dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác giả lập** (`ĐH ABC`). Hệ thống được xây dựng bằng **Python 3.11+ / FastAPI / SQLAlchemy / SQLite (sẵn sàng chuyển PostgreSQL) / Jinja2 + HTML/CSS/JS thuần** theo kiến trúc **3 tầng nghiêm ngặt (`Presentation → Business Logic → Data Access`)**. Toàn bộ chính sách nghiệp vụ (thời hạn mượn, hạn mức, tiền phạt, điểm rèn luyện/thi đua, ngày nghỉ lễ theo chi nhánh, công tắc ưu tiên giảng viên) được cấu hình động trong bảng `policies` và `holidays`, kết hợp đồng hồ giả lập (`app/clock.py`) và nhật ký kiểm toán bất biến (`audit_logs`).

---

## 3. Introduction & Objectives (Giới thiệu & Mục tiêu)

### 3.1 Context
- Quản lý tập trung danh mục đầu sách dùng chung giữa 3 chi nhánh (`CN10`, `CN03`, `CNNB`) nhưng theo dõi từng bản sách vật lý (`Copy`) theo mã vạch duy nhất thuộc đúng 1 chi nhánh.
- Hỗ trợ 6 nhóm người dùng đăng nhập bằng tài khoản trường: Sinh viên (`STUDENT`), Giảng viên (`LECTURER`), Thủ thư (`LIBRARIAN` - giới hạn theo chi nhánh), Quản lý kho (`INVENTORY`), Kế toán (`ACCOUNTANT`), và Admin (`ADMIN`).

### 3.2 Objectives & Scope
1. **AU — Đăng nhập & Bảo mật Production-Ready**: Bắt buộc đăng nhập mã trường, khóa tạm thời chống brute-force (5 lần sai khóa 5 phút), cookie `HttpOnly` ký `HMAC-SHA256` có `exp` 8 giờ, `POST /logout` chống CSRF, `/change-password`, `/help`.
2. **F1 — Tìm kiếm danh mục `< 1s`**: Tìm theo tên sách, tác giả, ISBN (không dấu tiếng Việt, không phân biệt hoa/thường và dấu `-`) qua cột chuẩn hóa `*_norm` có chỉ mục.
3. **F2 — Đặt giữ chỗ & Hàng đợi**: Sách đang mượn (`ON_LOAN`, kể cả quá hạn) không được đặt giữ; chỉ đặt khi có bản `AVAILABLE`; hàng đợi FIFO theo đầu sách; giữ chỗ 3 ngày.
4. **F3 — Sách đang mượn & Gia hạn**: Sinh viên (1 tháng, tối đa 4 cuốn, **ẩn nút Gia hạn**); Giảng viên (4 tháng/1 học kỳ, tối đa 20 cuốn, gia hạn 1 lần +4 tháng khi chưa quá hạn và không có người chờ).
5. **CO & F4 — Mượn tại quầy & Trả sách khác chi nhánh / Offline**: Chống bấm đúp (`idempotency_key`), khóa nguyên tử chống quét trùng; trả khác chi nhánh chuyển `IN_TRANSIT` hoặc giữ lại nếu có người chờ tại chi nhánh trả; nhập bù biên bản mất mạng bắt buộc ngày hợp lệ + ghi chú số biên bản.
6. **F5 — Tính phạt & Vi phạm**: Đếm ngày **MỞ CỬA** trong `(due_date, return_date]`; SV phạt `min(2.000 * ngày, 200.000)`đ + trừ 5 điểm rèn luyện (`REN_LUYEN`); GV phạt `0đ` + ghi vi phạm trừ 5 điểm thi đua (`THI_DUA`).
7. **F6 — Dashboard, Kiểm kê, Nhập sách & Bản đồ**: Kiểm kê 5 trạng thái (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`), thêm sách `addBook`, bản đồ Leaflet + Chỉ đường Google Maps, xuất báo cáo CSV.
8. **CR-1 & CR-2**: Mượn liên thư viện ĐH ABC (`ILLRequest`) và công tắc ưu tiên Giảng viên (`lecturer_priority_enabled`).

---

## 4. Requirement Analysis (Phân tích yêu cầu)

### 4.1 Bảng chính sách chính thức (Request #2 — Lưu trong bảng `policies`)

| Tiêu chí | Sinh viên (`STUDENT`) | Giảng viên (`LECTURER`) |
| :--- | :--- | :--- |
| Thời hạn mượn | 1 tháng (dời nếu trúng ngày nghỉ) | 1 học kỳ (4 tháng) |
| Số sách mượn tối đa | 4 cuốn | 20 cuốn |
| Gia hạn | Không được gia hạn | 1 lần (+4 tháng, chưa quá hạn, không có người chờ) |
| Phạt tiền trễ hạn | `2.000đ / ngày mở cửa / cuốn`, trần `200.000đ` | `0đ` (Không phạt tiền) |
| Xử lý kỷ luật | Trừ `5` điểm rèn luyện (`REN_LUYEN`) | Ghi vi phạm trừ `5` điểm thi đua (`THI_DUA`) |
| Giữ chỗ khi sẵn sàng | 3 ngày (`hold_expiry_days = 3`) | 3 ngày (`hold_expiry_days = 3`) |

### 4.2 Yêu cầu phi chức năng (NFR)
- **Kiến trúc 3 tầng nghiêm ngặt (`ARC-01`)**: Presentation (`app/routers/`) chỉ gọi Business Logic (`app/services/`), không gọi `db.query(...)` trực tiếp.
- **Hiệu năng**: Cột `title_norm`, `author_norm`, `isbn_norm` đánh chỉ mục tìm kiếm `< 1 giây`.
- **Toàn vẹn & Đồng thời**: `idempotency_key` + `UPDATE ... WHERE status = expected` chống double-checkout.
- **Khả năng kiểm thử & Kiểm toán**: Giả lập thời gian qua `app/clock.py`; mọi thao tác ghi `audit_logs`.

---

## 5. System Models (Các mô hình hệ thống & CSDL)

### 5.1 Contextual Modeling — Kiến trúc 3 tầng (Component Diagram)

```mermaid
flowchart TB
    subgraph PL["Presentation Layer (app/routers/ & app/templates/)"]
        UI["Jinja2 HTML/CSS/JS + Leaflet Map + Help Guide"]
        R["auth.py | catalog.py | reader.py | circulation.py | admin.py"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S["AuthService | CatalogService | PolicyService | BorrowService<br/>ReservationService | TransferService | FineCalculator<br/>CalendarService | ILLService | DashboardService | AuditService"]
    end

    subgraph DL["Data Access & Storage Layer (app/models/ & app/database.py)"]
        M["SQLAlchemy ORM Models (13 bảng)"]
        C["app/clock.py (UTC+7 + Mock Clock)"]
        DB[("SQLite (library.db) / PostgreSQL")]
    end

    UI --> R
    R --> S
    S --> M & C
    M --> DB
```

### 5.2 Interaction Modeling — Sơ đồ Tuần tự (Sequence Diagram: Checkout tại quầy)

```mermaid
sequenceDiagram
    actor TT as Thủ thư (CN10)
    participant Router as circulation.py
    participant Service as BorrowService
    participant Cal as CalendarService
    participant DB as SQLite/PostgreSQL

    TT->>Router: POST /desk/checkout (borrower_code, barcode, idempotency_key)
    Router->>Service: checkout(db, librarian, borrower_code, barcode)
    Service->>DB: Kiểm tra idempotency_key & User hợp lệ
    Service->>DB: Kiểm tra Copy thuộc CN10 & AVAILABLE/HELD cho đúng người
    Service->>DB: Kiểm tra số sách đang mượn < Policy (4 SV / 20 GV)
    Service->>DB: UPDATE Copy SET status='ON_LOAN' WHERE status=expected (Atomic)
    Service->>Cal: Tính due_date (+1/+4 tháng) & dời nếu trúng ngày nghỉ
    Cal-->>Service: due_date hợp lệ
    Service->>DB: INSERT Loan + INSERT AuditLog
    Service-->>Router: Trả về Loan + hạn trả (dd/mm/yyyy)
    Router-->>TT: Hiển thị kết quả
```

### 5.3 Structural Modeling — Mô hình ERD 13 Bảng & Đồ thị Phụ thuộc CodeGraph

```mermaid
erDiagram
    branches ||--o{ copies : "owns"
    branches ||--o{ holidays : "configures"
    branches ||--o{ users : "manages"
    books ||--o{ copies : "has"
    books ||--o{ reservations : "queued_for"
    users ||--o{ loans : "borrows"
    users ||--o{ reservations : "places"
    users ||--o{ fines : "incurs"
    copies ||--o{ loans : "lent_in"
    copies ||--o{ transfer_requests : "moved_by"
    loans ||--o| fines : "generates"
    partner_libraries ||--o{ ill_requests : "supplies"
    users ||--o{ ill_requests : "requests"
```

> Chi tiết 13 bảng (tên cột, kiểu dữ liệu, PK/FK/UNIQUE/INDEX): xem [docs/DATABASE_DESIGN.md](DATABASE_DESIGN.md).  
> Đồ thị phụ thuộc trích xuất từ **CodeGraph v1.6.7** (`36` files, `547` nodes, `1,419` edges, `0` circular imports): xem [docs/CODE_DEPENDENCY_GRAPH.md](CODE_DEPENDENCY_GRAPH.md).

### 5.4 Behavioral Modeling — Máy Trạng thái Bản sách (`Copy State Machine`)

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Nhập kho
    AVAILABLE --> HELD : Đặt giữ chỗ tại chi nhánh
    AVAILABLE --> ON_LOAN : Cho mượn tại quầy
    AVAILABLE --> IN_TRANSIT : Điều chuyển sang chi nhánh khác
    HELD --> ON_LOAN : Người giữ chỗ đến nhận
    HELD --> AVAILABLE : Hết hạn 3 ngày / Hủy giữ chỗ
    ON_LOAN --> AVAILABLE : Trả tại chi nhánh sở hữu (không có hàng đợi)
    ON_LOAN --> HELD : Trả sách & có người chờ tại chi nhánh trả
    ON_LOAN --> IN_TRANSIT : Trả khác chi nhánh (chuyển về chi nhánh gốc)
    IN_TRANSIT --> AVAILABLE : Xác nhận đã nhận / Giữ lại chi nhánh trả
    IN_TRANSIT --> HELD : Nhận sách cho lệnh giữ chỗ
    AVAILABLE --> LOST : Kiểm kê báo thất lạc
```

---

## 6. Design, Implementation, Verification & Evolution

### 6.1 Implementation Summary
- **Data Access (`app/models/`)**: 13 ORM models (`core.py`, `catalog.py`, `circulation.py`).
- **Business Logic (`app/services/`)**: 11 service độc lập UI (`auth_service.py`, `catalog_service.py`, `borrow_service.py`, `reservation_service.py`, `fine_calculator.py`, `calendar_service.py`, `transfer_service.py`, `ill_service.py`, `dashboard_service.py`, `policy_service.py`, `audit_service.py`).
- **Presentation (`app/routers/` & `app/templates/`)**: 5 routers + 16 templates Jinja2 tiếng Việt.

### 6.2 Verification & Testing (`tester/`)
- Bộ kiểm thử tự động gồm **22 test cases** trong `tester/` (`test_system.py`, `test_user_flows.py`, `test_release.py`) kiểm tra end-to-end đăng nhập, tìm kiếm, checkout/return, giữ chỗ FIFO/CR-2, trả khác chi nhánh, biên bản offline, tính phạt biên 100 ngày, và phân quyền chi nhánh.
- Chi tiết đánh giá kết quả chạy kiểm thử & các điểm bảo trì xem tại [docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md](docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md).

### 6.3 Maintenance & Evolution (Lab Stage 05)
- Tài liệu chiến lược tiến hóa và bảo trì (Corrective, Adaptive, Perfective, Preventive) được lưu tại [docs/EVOLUTION_AND_MAINTENANCE.md](docs/EVOLUTION_AND_MAINTENANCE.md).

---

## 7. Discussion and Reflection (Thảo luận & Bài học kinh nghiệm)

- **Thách thức chính:**
  - Thay đổi yêu cầu giữa chừng từ Request #1 sang Request #2 (chỉ cho giữ chỗ khi sách `AVAILABLE`, phân biệt điểm rèn luyện SV vs điểm thi đua GV, bổ sung ngày nghỉ lễ theo từng chi nhánh).
  - Đồng bộ hợp đồng giữa mã nguồn (sau khi siết bảo mật `POST /logout` và bắt buộc đăng nhập `/books`) với bộ test tự động.
- **Phân công & Phối hợp nhóm:**
  - Nhóm 4 thành viên luân phiên vai trò mỗi tuần (PM, Customer, Dev, Tester) theo mô hình Hybrid (Waterfall cho nghiệp vụ chặt + Agile cho UI/Dashboard), có review cổng pha và `AuditLog` / `CodeGraph` để kiểm chứng kiến trúc.
- **Bài học rút ra:**
  - Tách biệt 3 tầng nghiêm ngặt và không hard-code chính sách giúp thay đổi quy tắc mà không phá vỡ luồng lõi.
  - Sử dụng `app/clock.py` giả lập thời gian và `CodeGraph` phân tích phụ thuộc giúp kiểm thử và bảo trì nhanh hơn đáng kể.
