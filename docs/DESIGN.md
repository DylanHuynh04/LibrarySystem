# Tài liệu Thiết kế Tính năng & Cơ sở dữ liệu — LibrarySystem

> **Nhóm Bốn Cuốn Sách** — Môn Kỹ thuật Phần mềm  
> Tài liệu đặc tả chi tiết các tính năng nghiệp vụ và thiết kế 13 bảng Cơ sở dữ liệu `v1.0` (SQLite / PostgreSQL).  
> Xem bản thiết kế kiến trúc đích **`v2.0`** (Hexagonal, Azure Cloud, React/impeccable, OAuth2/OIDC, E-book Lab 2, Email/SMS, PWA, Forecast, i18n, AI PoLP) tại [docs/ADVANCED_SYSTEM_DESIGN.md](ADVANCED_SYSTEM_DESIGN.md).

---

## 1. Thiết kế các tính năng hệ thống

### 1.1 Tổng quan phân hệ & phân quyền

| Mã | Tính năng | Đối tượng sử dụng | Quy tắc nghiệp vụ cốt lõi |
| :--- | :--- | :--- | :--- |
| **AU** | Đăng nhập tài khoản trường | Tất cả vai trò | Đăng nhập bằng mã `SV`/`GV`/Nhân sự trường (`SV01`, `GV01`, `TT10`, `ADMIN`...). Không tự đăng ký. Cookie `HttpOnly` ký HMAC-SHA256 + `Cache-Control: no-store`. |
| **F1** | Tìm kiếm danh mục dùng chung | Bạn đọc, Nhân sự | Tìm theo Tên sách, Tác giả, ISBN. Hỗ trợ tiếng Việt không dấu (`title_norm`, `author_norm`) và ISBN không gạch ngang (`isbn_norm`) có chỉ mục để truy vấn `< 1 giây`. Hiển thị `Còn / Tổng` theo từng chi nhánh (`CN10`, `CN03`, `CNNB`). |
| **F2** | Đặt giữ chỗ & Hàng đợi | SV, GV, Thủ thư | Sách đang mượn (`ON_LOAN`, kể cả quá hạn) **không** được đặt giữ. Chỉ đặt khi có ít nhất 1 bản `AVAILABLE`. Hàng đợi theo đầu sách, mặc định **FIFO**. Hết hạn giữ: **3 ngày** (cấu hình trong `Policy`). |
| **F3** | Sách đang mượn & Gia hạn | SV, GV | SV: tối đa **4 cuốn**, hạn **1 tháng**, **ẩn nút Gia hạn**. GV: tối đa **20 cuốn**, hạn **4 tháng (1 học kỳ)**, gia hạn **1 lần (+4 tháng)** khi chưa quá hạn và không có người chờ. |
| **CO** | Cho mượn tại quầy (Checkout) | Thủ thư | Thủ thư chỉ thao tác tại chi nhánh mình (chặn ở API). Kiểm tra: bạn đọc hợp lệ -> bản sách `AVAILABLE` (hoặc `HELD` cho chính người đó) -> chưa vượt hạn mức. Chống bấm đúp (`idempotency_key`) & khóa nguyên tử chống quét trùng. Hạn trả rơi ngày đóng cửa tự dời sang ngày mở cửa kế tiếp. |
| **F4** | Trả sách & Trả khác chi nhánh | Thủ thư | Hỗ trợ quét/nhập mã vạch. Trả khác chi nhánh (mượn A trả B): đóng khoản mượn ngay (không phạt thêm); nếu có người chờ tại B thì giữ lại B (`HELD`), ngược lại chuyển `IN_TRANSIT` về A để A xác nhận "Đã nhận" hoặc giữ lại B. Hỗ trợ nhập bù biên bản mất mạng (chọn ngày thực tế `borrow_date <= d <= today` + bắt buộc ghi chú số biên bản). |
| **F5** | Tính phạt & Vi phạm | Hệ thống, Thủ thư, Kế toán | Ngày trễ = số ngày **MỞ CỬA** trong `(hạn trả, ngày trả]` (bỏ qua ngày nghỉ/lễ chi nhánh). SV: `min(2.000 * ngày, 200.000)`đ/cuốn + trừ 5 điểm rèn luyện (`REN_LUYEN`). GV: `0đ` + ghi vi phạm trừ 5 điểm thi đua (`THI_DUA`). |
| **F6** | Dashboard, Kiểm kê, Nhập sách & Bản đồ | Thủ thư, Kho, Kế toán, Admin | Thống kê theo chi nhánh (Thủ thư bị khóa theo chi nhánh mình). Kiểm kê 5 trạng thái (`Tổng = AVAILABLE + HELD + ON_LOAN + IN_TRANSIT + LOST`), báo thất lạc, thêm đầu sách/bản sách mới (`R6 addBook`). Bản đồ Leaflet 3 chi nhánh + ĐH ABC + nút Chỉ đường Google Maps. |
| **AUD** | Nhật ký kiểm toán (AuditLog) | Admin | Ghi bất biến mọi thao tác mượn/trả/gia hạn/phạt/chuyển/nhập sách/đổi chính sách; hỗ trợ lọc theo hành động và mã người thao tác. |
| **CR-1** | Mượn liên thư viện (ĐH ABC) | SV, GV, Thủ thư, Admin | Vòng đời: `SUBMITTED -> APPROVED -> IN_TRANSIT -> RECEIVED_AT_BRANCH -> LOANED -> RETURNED -> SENT_BACK` (hoặc `REJECTED` kèm lý do). Khi đối tác ở trạng thái `PAUSED`, chặn tạo yêu cầu mới. |
| **CR-2** | Công tắc ưu tiên Giảng viên | Admin | Công tắc `lecturer_priority_enabled` trong bảng `Policy` (mặc định `false`). Khi bật: GV đứng trước SV trong hàng đợi, cùng nhóm giữ FIFO, **không** đẩy người đã `READY_FOR_PICKUP`. |

> **Nguyên tắc phân tầng nghiêm ngặt (`ARC-01`)**: Toàn bộ các file trong `app/routers/` **chỉ gọi `app/services/`**, không thực hiện bất kỳ `db.query(...)` trực tiếp nào ở tầng Presentation.

---

### 1.2 Sơ đồ tuần tự: Cho mượn tại quầy (Checkout)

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
    Service->>DB: Kiểm tra Copy thuộc chi nhánh CN10 & AVAILABLE/HELD
    Service->>DB: Kiểm tra số sách đang mượn < Policy (4 hoặc 20)
    Service->>DB: UPDATE Copy SET status='ON_LOAN' WHERE status=expected (Atomic)
    Service->>Cal: Tính due_date (+1/+4 tháng) & dời nếu trúng ngày nghỉ
    Cal-->>Service: due_date hợp lệ
    Service->>DB: INSERT Loan + INSERT AuditLog
    Service-->>Router: Trả về Loan + thông tin hạn trả
    Router-->>TT: Hiển thị kết quả (dd/mm/yyyy)
```

### 1.3 Luồng Đặt giữ chỗ & Ưu tiên Hàng đợi (F2 & CR-2)

```mermaid
flowchart TD
    REQ["Bạn đọc bấm Đặt giữ chỗ (book_id, pickup_branch)"] --> CHK{"Có ít nhất 1 bản AVAILABLE?"}
    CHK -->|"Không (đang ON_LOAN / HELD / LOST)"| DENY["Chặn đặt giữ chỗ"]
    CHK -->|"Có"| LOCAL{"Có bản AVAILABLE tại pickup_branch?"}
    LOCAL -->|"Có"| READY["Gán COPY -> HELD<br/>Reservation -> READY_FOR_PICKUP (3 ngày)"]
    LOCAL -->|"Ở chi nhánh khác"| TRANS["Reservation -> PENDING_TRANSFER<br/>+ Tạo lệnh TransferRequest"]
    READY & TRANS --> PRIO{"CR-2: lecturer_priority_enabled?"}
    PRIO -->|"false (Mặc định)"| FIFO["Xếp hàng đợi FIFO toàn bộ"]
    PRIO -->|"true"| GV["GV đứng trước SV (cùng nhóm FIFO)<br/>KHÔNG đẩy người đã READY_FOR_PICKUP"]
```

### 1.4 Luồng Tính phạt & Vi phạm theo Ngày Mở cửa (F5)

```mermaid
flowchart TD
    RET["Trả sách (due_date, return_date)"] --> DAYS["Đếm ngày MỞ CỬA trong (due_date, return_date]<br/>(Bỏ qua closed_weekday & Holiday chi nhánh)"]
    DAYS --> LATE{"late_days > 0?"}
    LATE -->|"Không"| ZERO["Không lập phạt (0đ, 0 điểm)"]
    LATE -->|"Có"| ROLE{"Vai trò người mượn?"}
    ROLE -->|"STUDENT"| SV["amount = min(2.000 * late_days, 200.000) đ<br/>deducted_points = 5 (REN_LUYEN)"]
    ROLE -->|"LECTURER"| GV["amount = 0 đ<br/>deducted_points = 5 (THI_DUA)"]
    SV & GV --> SAVE["Lưu Fine (UNIQUE loan_id) + AuditLog"]
```

---

## 2. Thiết kế Cơ sở dữ liệu (13 Bảng)

CSDL được thiết kế chuẩn hóa trên SQLAlchemy ORM (`app/models/`), mặc định chạy **SQLite (`library.db`)** và có thể chuyển sang **PostgreSQL** chỉ bằng biến môi trường `DATABASE_URL`.

### 2.1 Sơ đồ Thực thể Kết hợp (ER Diagram)

```mermaid
erDiagram
    BRANCH ||--o{ COPY : "sở hữu"
    BRANCH ||--o{ HOLIDAY : "cấu hình nghỉ"
    BOOK ||--o{ COPY : "có các bản"
    BOOK ||--o{ RESERVATION : "hàng đợi"
    USER ||--o{ LOAN : "mượn"
    USER ||--o{ RESERVATION : "đặt giữ"
    USER ||--o{ FINE : "chịu phạt"
    COPY ||--o{ LOAN : "được mượn"
    COPY ||--o{ TRANSFER_REQUEST : "điều chuyển"
    LOAN ||--o| FINE : "phát sinh"
    PARTNER_LIBRARY ||--o{ ILL_REQUEST : "liên kết"
    USER ||--o{ ILL_REQUEST : "yêu cầu"
```

### 2.2 Chi tiết các bảng

#### Nhóm Core (`app/models/core.py`)
1. **`branches`**:
   - `code` (`VARCHAR(16)`, PK): Mã chi nhánh (`CN10`, `CN03`, `CNNB`).
   - `name`, `area`, `address`, `phone`, `opening_hours`, `closed_weekday` (`INT`, nullable: `6` = Chủ nhật), `latitude`, `longitude`.
2. **`partner_libraries`**:
   - `code` (`VARCHAR(16)`, PK: `ABC`), `name`, `address`, `phone`, `website_url`, `latitude`, `longitude`, `status` (`ACTIVE` | `PAUSED`).
3. **`users`**:
   - `id` (`INT`, PK), `user_code` (`VARCHAR(32)`, UNIQUE, INDEX), `full_name`, `email`, `password_hash`, `role` (`STUDENT`, `LECTURER`, `LIBRARIAN`, `INVENTORY`, `ACCOUNTANT`, `ADMIN`), `branch_code` (FK -> `branches.code`, nullable), `is_active` (`BOOLEAN`).
4. **`policies`**:
   - `id` (`INT`, PK), `key` (`VARCHAR(64)`, UNIQUE, INDEX), `value` (`VARCHAR(128)`), `description`, `updated_at` (`DATETIME`).
5. **`holidays`**:
   - `id` (`INT`, PK), `branch_code` (FK -> `branches.code`), `holiday_date` (`DATE`), `reason`.
   - Ràng buộc duy nhất: `UNIQUE(branch_code, holiday_date)`.
6. **`audit_logs`**:
   - `id` (`INT`, PK), `actor_code`, `action`, `entity_type`, `entity_id`, `before_state` (`TEXT` JSON), `after_state` (`TEXT` JSON), `note`, `created_at` (`DATETIME`, INDEX).

#### Nhóm Catalog (`app/models/catalog.py`)
7. **`books`**:
   - `id` (`INT`, PK), `isbn` (`UNIQUE`), `isbn_norm` (`INDEX`), `title`, `title_norm` (`INDEX`), `author`, `author_norm` (`INDEX`), `publisher`, `publish_year`, `category`, `cover_url`.
   - Chỉ mục kết hợp: `ix_books_search_norm(title_norm, author_norm)`.
8. **`copies`**:
   - `id` (`INT`, PK), `barcode` (`VARCHAR(32)`, UNIQUE, INDEX, vd `CN10-0001`), `book_id` (FK -> `books.id`), `branch_code` (FK -> `branches.code`), `status` (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`), `shelf_location`.

#### Nhóm Circulation (`app/models/circulation.py`)
9. **`loans`**:
   - `id` (`INT`, PK), `user_id` (FK -> `users.id`), `copy_id` (FK -> `copies.id`), `borrow_branch_code` (FK), `return_branch_code` (FK, nullable), `borrow_date` (`DATE`), `due_date` (`DATE`), `return_date` (`DATE`, nullable), `renew_count` (`INT`), `status` (`ON_LOAN` | `RETURNED`), `return_note` (`TEXT`), `idempotency_key` (`UNIQUE`).
10. **`reservations`**:
    - `id` (`INT`, PK), `user_id` (FK), `book_id` (FK), `copy_id` (FK, nullable), `pickup_branch_code` (FK), `status` (`PENDING`, `PENDING_TRANSFER`, `READY_FOR_PICKUP`, `FULFILLED`, `EXPIRED`, `CANCELLED`), `created_at`, `ready_at`, `expires_at`.
11. **`fines`**:
    - `id` (`INT`, PK), `loan_id` (FK -> `loans.id`, UNIQUE), `user_id` (FK), `late_days` (`INT`), `amount_vnd` (`INT`), `deducted_points` (`INT`), `point_type` (`REN_LUYEN` | `THI_DUA`), `paid` (`BOOLEAN`), `paid_at`, `paid_by`, `created_at`.
12. **`transfer_requests`**:
    - `id` (`INT`, PK), `copy_id` (FK), `from_branch_code` (FK), `to_branch_code` (FK), `reservation_id` (FK, nullable), `reason` (`RESERVATION` | `CROSS_BRANCH_RETURN`), `status` (`IN_TRANSIT`, `RECEIVED`, `KEPT_AT_RETURN_BRANCH`), `created_by`, `confirmed_by`, `created_at`, `resolved_at`.
13. **`ill_requests`** (CR-1):
    - `id` (`INT`, PK), `partner_code` (FK -> `partner_libraries.code`), `user_id` (FK), `branch_code` (FK), `book_title`, `book_author`, `isbn`, `status` (`SUBMITTED`, `APPROVED`, `IN_TRANSIT`, `RECEIVED_AT_BRANCH`, `LOANED`, `RETURNED`, `SENT_BACK`, `REJECTED`), `reject_reason`, `created_at`, `updated_at`.

