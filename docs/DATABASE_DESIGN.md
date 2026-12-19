# Thiết kế Cơ sở dữ liệu Chi tiết (Database Design) — LibrarySystem

> **Nhóm Bốn Cuốn Sách** — Môn Kỹ thuật Phần mềm  
> Hệ quản trị CSDL: **SQLite (`library.db`)** (mặc định) — Sẵn sàng chuyển đổi sang **PostgreSQL** qua `DATABASE_URL` nhờ SQLAlchemy ORM.

---

## 1. Kiến trúc & Cấu trúc Lưu trữ

- **Tổng số bảng**: **13 bảng** chia làm 3 phân hệ:
  1. **Core (`app/models/core.py`)**: `branches`, `partner_libraries`, `users`, `policies`, `holidays`, `audit_logs`
  2. **Catalog (`app/models/catalog.py`)**: `books`, `copies`
  3. **Circulation (`app/models/circulation.py`)**: `loans`, `reservations`, `fines`, `transfer_requests`, `ill_requests`
- **Toàn vẹn tham chiếu**: Bật `PRAGMA foreign_keys=ON` trên SQLite để cưỡng chế khóa ngoại giống PostgreSQL.
- **Chuẩn thời gian & tiền tệ**:
  - Ngày/giờ lưu chuẩn ISO theo múi giờ `Asia/Ho_Chi_Minh` (UTC+7) qua `app/clock.py`.
  - Tiền phạt lưu số nguyên `INTEGER` (đơn vị VNĐ).

---

## 2. Mô hình Thực thể Kết hợp Đầy đủ (Full ERD)

```mermaid
erDiagram
    branches {
        string code PK "CN10, CN03, CNNB"
        string name
        string area
        string address
        string phone
        string opening_hours
        int closed_weekday "0..6 (nullable)"
        float latitude
        float longitude
    }

    partner_libraries {
        string code PK "ABC"
        string name
        string address
        string phone
        string website_url
        float latitude
        float longitude
        string status "ACTIVE | PAUSED"
    }

    users {
        int id PK
        string user_code UK "SV01, GV01, TT10..."
        string full_name
        string email
        string password_hash
        string role "STUDENT | LECTURER | LIBRARIAN..."
        string branch_code FK "nullable"
        boolean is_active
    }

    policies {
        int id PK
        string key UK
        string value
        string description
        datetime updated_at
    }

    holidays {
        int id PK
        string branch_code FK
        date holiday_date
        string reason
    }

    audit_logs {
        int id PK
        string actor_code
        string action
        string entity_type
        string entity_id
        text before_state
        text after_state
        text note
        datetime created_at
    }

    books {
        int id PK
        string isbn UK
        string isbn_norm
        string title
        string title_norm
        string author
        string author_norm
        string publisher
        int publish_year
        string category
        string cover_url
    }

    copies {
        int id PK
        string barcode UK "CN10-0001..."
        int book_id FK
        string branch_code FK
        string status "AVAILABLE | HELD | ON_LOAN | IN_TRANSIT | LOST"
        string shelf_location
    }

    loans {
        int id PK
        int user_id FK
        int copy_id FK
        string borrow_branch_code FK
        string return_branch_code FK "nullable"
        date borrow_date
        date due_date
        date return_date "nullable"
        int renew_count
        string status "ON_LOAN | RETURNED"
        text return_note "nullable"
        string idempotency_key UK "nullable"
    }

    reservations {
        int id PK
        int user_id FK
        int book_id FK
        int copy_id FK "nullable"
        string pickup_branch_code FK
        string status "PENDING | PENDING_TRANSFER | READY_FOR_PICKUP..."
        datetime created_at
        datetime ready_at "nullable"
        datetime expires_at "nullable"
    }

    fines {
        int id PK
        int loan_id FK "UNIQUE"
        int user_id FK
        int late_days
        int amount_vnd
        int deducted_points
        string point_type "REN_LUYEN | THI_DUA"
        boolean paid
        datetime paid_at "nullable"
        string paid_by "nullable"
        datetime created_at
    }

    transfer_requests {
        int id PK
        int copy_id FK
        string from_branch_code FK
        string to_branch_code FK
        int reservation_id FK "nullable"
        string reason "RESERVATION | CROSS_BRANCH_RETURN"
        string status "IN_TRANSIT | RECEIVED | KEPT_AT_RETURN_BRANCH"
        string created_by
        string confirmed_by "nullable"
        datetime created_at
        datetime resolved_at "nullable"
    }

    ill_requests {
        int id PK
        string partner_code FK
        int user_id FK
        string branch_code FK
        string book_title
        string book_author
        string isbn "nullable"
        string status "SUBMITTED..SENT_BACK | REJECTED"
        text reject_reason "nullable"
        datetime created_at
        datetime updated_at
    }

    branches ||--o{ copies : "sở hữu"
    branches ||--o{ holidays : "lịch nghỉ"
    branches ||--o{ users : "phụ trách"
    books ||--o{ copies : "gồm các bản"
    books ||--o{ reservations : "hàng đợi"
    users ||--o{ loans : "mượn"
    users ||--o{ reservations : "đặt giữ"
    users ||--o{ fines : "vi phạm"
    copies ||--o{ loans : "lượt mượn"
    copies ||--o{ transfer_requests : "điều chuyển"
    loans ||--o| fines : "phát sinh phạt"
    partner_libraries ||--o{ ill_requests : "liên kết"
    users ||--o{ ill_requests : "yêu cầu ILL"
```

---

## 3. Đặc tả Chi tiết 13 Bảng Cơ sở dữ liệu

### 3.1 Nhóm Core (`app/models/core.py`)

#### Bảng 1: `branches` (Chi nhánh thư viện)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `code` | `VARCHAR(16)` | `PK, INDEX` | — | Mã chi nhánh (`CN10`, `CN03`, `CNNB`) |
| `name` | `VARCHAR(120)` | `NOT NULL` | — | Tên chi nhánh |
| `area` | `VARCHAR(120)` | `NOT NULL` | — | Khu vực (Quận/Huyện) |
| `address` | `VARCHAR(255)` | `NOT NULL` | — | Địa chỉ chi tiết |
| `phone` | `VARCHAR(32)` | `NOT NULL` | — | Số điện thoại liên hệ |
| `opening_hours` | `VARCHAR(120)` | `NOT NULL` | — | Giờ mở cửa hiển thị |
| `closed_weekday` | `INTEGER` | `NULL` | `NULL` | Thứ đóng cửa định kỳ (`0`=T2 .. `6`=CN) |
| `latitude` | `FLOAT` | `NOT NULL` | — | Vĩ độ bản đồ |
| `longitude` | `FLOAT` | `NOT NULL` | — | Kinh độ bản đồ |

#### Bảng 2: `partner_libraries` (Thư viện đối tác ngoài trường)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `code` | `VARCHAR(16)` | `PK, INDEX` | — | Mã đối tác (vd: `ABC`) |
| `name` | `VARCHAR(150)` | `NOT NULL` | — | Tên thư viện đối tác |
| `address` | `VARCHAR(255)` | `NOT NULL` | — | Địa chỉ đối tác |
| `phone` | `VARCHAR(32)` | `NOT NULL` | — | Số điện thoại |
| `website_url` | `VARCHAR(255)` | `NOT NULL` | — | Đường dẫn truy cập |
| `latitude` | `FLOAT` | `NOT NULL` | — | Vĩ độ bản đồ |
| `longitude` | `FLOAT` | `NOT NULL` | — | Kinh độ bản đồ |
| `status` | `VARCHAR(20)` | `NOT NULL` | `'ACTIVE'` | `ACTIVE` \| `PAUSED` (Tạm dừng chặn ILL mới) |

#### Bảng 3: `users` (Người dùng hệ thống trường)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính nội bộ |
| `user_code` | `VARCHAR(32)` | `UNIQUE, NOT NULL, INDEX` | — | Mã SV/GV/Nhân sự (`SV01`, `GV01`, `TT10`, `ADMIN`) |
| `full_name` | `VARCHAR(120)` | `NOT NULL` | — | Họ và tên |
| `email` | `VARCHAR(120)` | `NOT NULL` | — | Email trường |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | — | Mật khẩu băm `PBKDF2-HMAC-SHA256` |
| `role` | `VARCHAR(32)` | `NOT NULL, INDEX` | — | `STUDENT`, `LECTURER`, `LIBRARIAN`, `INVENTORY`, `ACCOUNTANT`, `ADMIN` |
| `branch_code` | `VARCHAR(16)` | `FK -> branches.code, NULL` | `NULL` | Chi nhánh phụ trách (bắt buộc cho `LIBRARIAN`) |
| `is_active` | `BOOLEAN` | `NOT NULL` | `True` | Trạng thái hoạt động |

#### Bảng 4: `policies` (Chính sách cấu hình động)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `key` | `VARCHAR(64)` | `UNIQUE, NOT NULL, INDEX` | — | Khóa chính sách (vd: `student_max_books`, `lecturer_priority_enabled`) |
| `value` | `VARCHAR(128)` | `NOT NULL` | — | Giá trị cấu hình |
| `description` | `VARCHAR(255)` | `NOT NULL` | — | Mô tả tiếng Việt |
| `updated_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm cập nhật gần nhất |

#### Bảng 5: `holidays` (Lịch nghỉ / lễ theo chi nhánh)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL, INDEX` | — | Mã chi nhánh áp dụng |
| `holiday_date` | `DATE` | `NOT NULL, INDEX` | — | Ngày nghỉ / lễ (`UNIQUE(branch_code, holiday_date)`) |
| `reason` | `VARCHAR(200)` | `NOT NULL` | — | Tên ngày lễ / lý do đóng cửa |

#### Bảng 6: `audit_logs` (Nhật ký kiểm toán bất biến)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `actor_code` | `VARCHAR(32)` | `NOT NULL, INDEX` | — | Mã người thực hiện |
| `action` | `VARCHAR(64)` | `NOT NULL, INDEX` | — | Hành động (`CHECKOUT`, `RETURN`, `LOGIN_SUCCESS`, ...) |
| `entity_type` | `VARCHAR(64)` | `NOT NULL` | — | Tên thực thể (`Loan`, `Copy`, `Policy`, ...) |
| `entity_id` | `VARCHAR(64)` | `NOT NULL` | — | Định danh đối tượng |
| `before_state` | `TEXT` | `NULL` | `NULL` | JSON trạng thái trước thay đổi |
| `after_state` | `TEXT` | `NULL` | `NULL` | JSON trạng thái sau thay đổi |
| `note` | `TEXT` | `NULL` | `NULL` | Ghi chú (số biên bản, IP, lý do) |
| `created_at` | `DATETIME` | `NOT NULL, INDEX` | `get_now()` | Thời điểm ghi log |

---

### 3.2 Nhóm Catalog (`app/models/catalog.py`)

#### Bảng 7: `books` (Đầu sách dùng chung)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `isbn` | `VARCHAR(32)` | `UNIQUE, NOT NULL` | — | Mã ISBN gốc |
| `isbn_norm` | `VARCHAR(32)` | `NOT NULL, INDEX` | — | ISBN bỏ dấu `-` phục vụ tìm kiếm |
| `title` | `VARCHAR(255)` | `NOT NULL` | — | Tên sách tiếng Việt có dấu |
| `title_norm` | `VARCHAR(255)` | `NOT NULL, INDEX` | — | Tên sách không dấu, chữ thường (`ix_books_search_norm`) |
| `author` | `VARCHAR(255)` | `NOT NULL` | — | Tác giả |
| `author_norm` | `VARCHAR(255)` | `NOT NULL, INDEX` | — | Tác giả không dấu, chữ thường (`ix_books_search_norm`) |
| `publisher` | `VARCHAR(150)` | `NULL` | `NULL` | Nhà xuất bản |
| `publish_year` | `INTEGER` | `NULL` | `NULL` | Năm xuất bản |
| `category` | `VARCHAR(100)` | `NULL` | `NULL` | Thể loại |
| `cover_url` | `VARCHAR(255)` | `NULL` | `NULL` | Đường dẫn ảnh bìa |

#### Bảng 8: `copies` (Bản sách vật lý)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `barcode` | `VARCHAR(32)` | `UNIQUE, NOT NULL, INDEX` | — | Mã vạch duy nhất (vd `CN10-0001`) |
| `book_id` | `INTEGER` | `FK -> books.id, NOT NULL, INDEX` | — | Thuộc đầu sách nào |
| `branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL, INDEX` | — | Thuộc đúng 1 chi nhánh sở hữu |
| `status` | `VARCHAR(20)` | `NOT NULL, INDEX` | `'AVAILABLE'` | `AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST` |
| `shelf_location` | `VARCHAR(64)` | `NULL` | `NULL` | Vị trí kệ sách |

---

### 3.3 Nhóm Circulation (`app/models/circulation.py`)

#### Bảng 9: `loans` (Khoản mượn sách)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `user_id` | `INTEGER` | `FK -> users.id, NOT NULL, INDEX` | — | Người mượn |
| `copy_id` | `INTEGER` | `FK -> copies.id, NOT NULL, INDEX` | — | Bản sách được mượn |
| `borrow_branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL` | — | Chi nhánh cho mượn |
| `return_branch_code` | `VARCHAR(16)` | `FK -> branches.code, NULL` | `NULL` | Chi nhánh nhận trả |
| `borrow_date` | `DATE` | `NOT NULL` | — | Ngày mượn |
| `due_date` | `DATE` | `NOT NULL` | — | Hạn trả (đã dời nếu rơi ngày nghỉ) |
| `return_date` | `DATE` | `NULL` | `NULL` | Ngày trả thực tế (hỗ trợ biên bản offline) |
| `renew_count` | `INTEGER` | `NOT NULL` | `0` | Số lần gia hạn (GV tối đa 1) |
| `status` | `VARCHAR(20)` | `NOT NULL, INDEX` | `'ON_LOAN'` | `ON_LOAN` \| `RETURNED` |
| `return_note` | `TEXT` | `NULL` | `NULL` | Ghi chú trả sách (bắt buộc kèm số biên bản nếu trả bù) |
| `idempotency_key` | `VARCHAR(64)` | `UNIQUE, NULL` | `NULL` | Khóa chống bấm đúp khi Checkout |

#### Bảng 10: `reservations` (Đặt giữ chỗ & Hàng đợi)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `user_id` | `INTEGER` | `FK -> users.id, NOT NULL, INDEX` | — | Bạn đọc đặt giữ |
| `book_id` | `INTEGER` | `FK -> books.id, NOT NULL, INDEX` | — | Đầu sách đặt giữ (hàng đợi theo đầu sách) |
| `copy_id` | `INTEGER` | `FK -> copies.id, NULL` | `NULL` | Bản sách được gán khi sẵn sàng nhận |
| `pickup_branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL` | — | Chi nhánh bạn đọc chọn nhận |
| `status` | `VARCHAR(24)` | `NOT NULL, INDEX` | `'PENDING'` | `PENDING`, `PENDING_TRANSFER`, `READY_FOR_PICKUP`, `FULFILLED`, `EXPIRED`, `CANCELLED` |
| `created_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm đặt (xếp FIFO) |
| `ready_at` | `DATETIME` | `NULL` | `NULL` | Thời điểm sách sẵn sàng nhận |
| `expires_at` | `DATETIME` | `NULL` | `NULL` | Hạn nhận sách (+3 ngày từ `ready_at`) |

#### Bảng 11: `fines` (Tiền phạt & Điểm vi phạm)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `loan_id` | `INTEGER` | `FK -> loans.id, UNIQUE, NOT NULL` | — | 1 khoản mượn tối đa 1 bản ghi phạt |
| `user_id` | `INTEGER` | `FK -> users.id, NOT NULL, INDEX` | — | Người vi phạm |
| `late_days` | `INTEGER` | `NOT NULL` | `0` | Số ngày mở cửa trễ hạn |
| `amount_vnd` | `INTEGER` | `NOT NULL` | `0` | Tiền phạt (SV: tối đa 200.000đ; GV: 0đ) |
| `deducted_points` | `INTEGER` | `NOT NULL` | `0` | Số điểm bị trừ (mặc định 5) |
| `point_type` | `VARCHAR(24)` | `NOT NULL` | — | `REN_LUYEN` (SV) \| `THI_DUA` (GV) |
| `paid` | `BOOLEAN` | `NOT NULL` | `False` | Đã thu tiền hay chưa |
| `paid_at` | `DATETIME` | `NULL` | `NULL` | Thời điểm thu tiền |
| `paid_by` | `VARCHAR(32)` | `NULL` | `NULL` | Mã thủ thư/kế toán thu tiền |
| `created_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm lập phạt |

#### Bảng 12: `transfer_requests` (Điều chuyển bản sách giữa chi nhánh)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `copy_id` | `INTEGER` | `FK -> copies.id, NOT NULL, INDEX` | — | Bản sách đang chuyển |
| `from_branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL` | — | Chi nhánh gửi |
| `to_branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL` | — | Chi nhánh nhận |
| `reservation_id` | `INTEGER` | `FK -> reservations.id, NULL` | `NULL` | Liên kết giữ chỗ (nếu có) |
| `reason` | `VARCHAR(32)` | `NOT NULL` | — | `RESERVATION` \| `CROSS_BRANCH_RETURN` |
| `status` | `VARCHAR(32)` | `NOT NULL, INDEX` | `'IN_TRANSIT'` | `IN_TRANSIT`, `RECEIVED`, `KEPT_AT_RETURN_BRANCH` |
| `created_by` | `VARCHAR(32)` | `NOT NULL` | — | Mã thủ thư tạo lệnh |
| `confirmed_by` | `VARCHAR(32)` | `NULL` | `NULL` | Mã thủ thư xác nhận nhận / giữ lại |
| `created_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm tạo |
| `resolved_at` | `DATETIME` | `NULL` | `NULL` | Thời điểm hoàn tất |

#### Bảng 13: `ill_requests` (Mượn liên thư viện CR-1)
| Cột | Kiểu dữ liệu | Ràng buộc | Mặc định | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | — | Khóa chính |
| `partner_code` | `VARCHAR(16)` | `FK -> partner_libraries.code, NOT NULL` | — | Thư viện đối tác (`ABC`) |
| `user_id` | `INTEGER` | `FK -> users.id, NOT NULL, INDEX` | — | Bạn đọc yêu cầu |
| `branch_code` | `VARCHAR(16)` | `FK -> branches.code, NOT NULL` | — | Chi nhánh nhận sách |
| `book_title` | `VARCHAR(255)` | `NOT NULL` | — | Tên sách yêu cầu |
| `book_author` | `VARCHAR(255)` | `NOT NULL` | — | Tác giả |
| `isbn` | `VARCHAR(32)` | `NULL` | `NULL` | Mã ISBN (nếu có) |
| `status` | `VARCHAR(32)` | `NOT NULL, INDEX` | `'SUBMITTED'` | Vòng đời CR-1 |
| `reject_reason` | `TEXT` | `NULL` | `NULL` | Lý do từ chối (bắt buộc khi `REJECTED`) |
| `created_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm gửi |
| `updated_at` | `DATETIME` | `NOT NULL` | `get_now()` | Thời điểm cập nhật gần nhất |

---

## 4. Các Sơ đồ Nghiệp vụ & Máy Trạng thái Bổ sung

### 4.1 Máy Trạng thái Đặt giữ chỗ (`Reservation`)

```mermaid
stateDiagram-v2
    [*] --> READY_FOR_PICKUP : Có bản AVAILABLE tại chi nhánh nhận (giữ 3 ngày)
    [*] --> PENDING_TRANSFER : Bản AVAILABLE ở chi nhánh khác
    PENDING_TRANSFER --> READY_FOR_PICKUP : Thủ thư chuyển & chi nhánh nhận xác nhận
    READY_FOR_PICKUP --> FULFILLED : Bạn đọc đến quầy mượn (Checkout)
    READY_FOR_PICKUP --> EXPIRED : Quá 3 ngày không nhận (chuyển người kế tiếp)
    PENDING_TRANSFER --> CANCELLED : Bạn đọc hủy
    READY_FOR_PICKUP --> CANCELLED : Bạn đọc hủy
```

### 4.2 Luồng Trả sách Khác chi nhánh (Mượn A, Trả B)

```mermaid
flowchart TD
    R["Bạn đọc trả sách của chi nhánh A tại quầy chi nhánh B"] --> F["Tính ngày mở cửa trễ & lập Fine (nếu trễ) tại B"]
    F --> C{"Có người đang chờ giữ chỗ sách này tại chi nhánh B?"}
    C -->|"Có"| K["Đổi sở hữu bản sách sang B, gán HELD (READY_FOR_PICKUP 3 ngày)"]
    C -->|"Không"| T["Đổi bản sách sang IN_TRANSIT + tạo TransferRequest (B -> A)"]
    T --> D{"Quyết định của Thủ thư"}
    D -->|"Xác nhận Đã nhận tại A"| A1["Bản sách -> AVAILABLE tại A"]
    D -->|"Chọn Giữ lại tại B"| B1["Đổi sở hữu sang B -> AVAILABLE tại B"]
```

### 4.3 Máy Trạng thái Mượn liên thư viện (`ILLRequest` - CR-1)

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED : Bạn đọc gửi yêu cầu (khi ĐH ABC ACTIVE)
    SUBMITTED --> APPROVED : Thủ thư/Admin duyệt
    SUBMITTED --> REJECTED : Từ chối (bắt buộc nhập lý do)
    APPROVED --> IN_TRANSIT : Đối tác gửi sách
    APPROVED --> REJECTED : Từ chối (bắt buộc nhập lý do)
    IN_TRANSIT --> RECEIVED_AT_BRANCH : Chi nhánh nhận được sách
    RECEIVED_AT_BRANCH --> LOANED : Giao cho bạn đọc mượn
    LOANED --> RETURNED : Bạn đọc trả sách
    RETURNED --> SENT_BACK : Gửi trả lại đối tác
```

---

## 5. Thiết kế Mở rộng Cơ sở dữ liệu v2.0 (E-book, Thông báo, Auth, AI PoLP & Migration)

> Phần này đồng bộ với [docs/ADVANCED_SYSTEM_DESIGN.md](ADVANCED_SYSTEM_DESIGN.md) (`T1.5`, `T2.2`, `T5.1`, `T6.1`, `T8.1`, `T8.2`) để đội DEV triển khai bằng **Alembic** trên **PostgreSQL + `pgvector`**.

### 5.1 Sơ đồ ERD Bổ sung cho v2.0

```mermaid
erDiagram
    books {
        int id PK
        string isbn UK
        string title
    }
    users {
        int id PK
        string user_code UK
        string preferred_language "vi | en"
    }
    partner_libraries {
        string code PK
        string status "ACTIVE | PAUSED"
    }
    ebooks {
        int id PK
        int book_id FK "nullable"
        string source_partner_code FK "nullable"
        string blob_object_key
        int total_licenses
        int available_licenses
        string format "PDF | EPUB"
    }
    ebook_loans {
        int id PK
        int ebook_id FK
        int user_id FK
        datetime borrowed_at
        datetime due_at "24/7"
        int renew_count "SV<=1, GV<=2"
        string status "ACTIVE | RETURNED | RECLAIMED"
    }
    ebook_holds {
        int id PK
        int ebook_id FK
        int user_id FK
        datetime created_at
        datetime offer_expires_at "+24h"
        string status "WAITING | OFFERED | FULFILLED | EXPIRED"
    }
    partner_sync_logs {
        int id PK
        string partner_code FK
        int reported_licenses
        int local_licenses
        string sync_status "OK | DRIFT | ERROR"
        datetime synced_at
    }
    notifications {
        int id PK
        int user_id FK
        string channel "IN_APP | EMAIL | SMS"
        string title_i18n_key
        jsonb payload_json
        boolean is_read
        datetime created_at
    }
    notification_preferences {
        int id PK
        int user_id FK "UNIQUE"
        boolean email_enabled
        boolean sms_enabled
        boolean in_app_enabled
        int remind_due_days
    }
    notification_outbox {
        int id PK
        string event_type
        jsonb payload_json
        string status "PENDING | SENT | DLQ"
        int retry_count
        datetime next_retry_at
    }
    refresh_tokens {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        boolean revoked
    }
    public_knowledge_chunks {
        int id PK
        string source_type "README | HELP | POLICY | BOOK | EBOOK"
        string source_ref
        int ebook_id FK "nullable"
        text content
        vector_1536 embedding
    }

    books ||--o{ ebooks : "digital_edition"
    partner_libraries ||--o{ ebooks : "provides"
    partner_libraries ||--o{ partner_sync_logs : "logged_in"
    ebooks ||--o{ ebook_loans : "lent_as"
    ebooks ||--o{ ebook_holds : "queued_for"
    ebooks ||--o{ public_knowledge_chunks : "indexed_chunks"
    users ||--o{ ebook_loans : "reads"
    users ||--o{ ebook_holds : "waits_for"
    users ||--o{ notifications : "receives"
    users ||--o| notification_preferences : "configures"
    users ||--o{ refresh_tokens : "authenticates"
```

### 5.2 Phân quyền CSDL & Cô lập Đặc quyền Ít nhất (`ai_readonly_role` — PoLP)

```mermaid
flowchart TB
    subgraph APP_CONN["app_rw_role (Backend Use Cases)"]
        R_APP["SELECT / INSERT / UPDATE<br/>(KHÔNG DROP/ALTER ở runtime)"]
    end

    subgraph AI_CONN["ai_readonly_role (AI Gateway — T8.2)"]
        R_AI["CHỈ SELECT trên VIEW & RAG public"]
    end

    subgraph PUBLIC_VIEWS["Public Read-Only Views & Vector Table"]
        V1["v_public_books_catalog"]
        V2["v_public_branches"]
        V3["v_public_policies"]
        V4[("public_knowledge_chunks")]
    end

    subgraph PRIVATE_TABLES["Sensitive Tables (DENY ALL với AI)"]
        P1["users (password_hash, email, SĐT)"]
        P2["loans | reservations | fines"]
        P3["audit_logs | refresh_tokens"]
        P4["notification_outbox | ebook_loans"]
    end

    R_APP --> PUBLIC_VIEWS & PRIVATE_TABLES
    R_AI -->|"SELECT ONLY"| PUBLIC_VIEWS
    R_AI -.->|"PERMISSION DENIED"| PRIVATE_TABLES
```

### 5.3 Luồng Migration Schema bằng Alembic (Thay `create_all()` ở Production)

```mermaid
flowchart LR
    MOD["Cập nhật SQLAlchemy Model"] --> GEN["alembic revision --autogenerate"]
    GEN --> REV["Review file migration<br/>(Index, Lock, View, Role)"]
    REV --> TEST["Chạy trên SQLite & PostgreSQL Test"]
    TEST --> PROD["CI/CD Deploy:<br/>alembic upgrade head"]
```


