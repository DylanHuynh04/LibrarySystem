# Hệ thống Quản lý Thư viện Đa cơ sở (LibrarySystem)

> **Nhóm Bốn Cuốn Sách** — Đồ án môn Kỹ thuật Phần mềm  
> Repository: https://github.com/DylanHuynh04/LibrarySystem.git

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác giả lập** (`ĐH ABC`), xây dựng theo kiến trúc phân lớp rõ ràng bằng **Python 3.11 + FastAPI + SQLAlchemy + SQLite + Jinja2**.

---

## 1. Kiến trúc hệ thống (3-Layer Architecture)

```mermaid
flowchart TB
    subgraph PL["Presentation Layer (app/routers/ & app/templates/)"]
        UI["Jinja2 HTML/CSS/JS + Leaflet Map"]
        R1["auth.py | catalog.py | reader.py"]
        R2["circulation.py | admin.py"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S1["AuthService | CatalogService | PolicyService"]
        S2["BorrowService | ReservationService | TransferService"]
        S3["FineCalculator | CalendarService | ILLService"]
        S4["DashboardService | AuditService"]
    end

    subgraph DL["Data Access & Storage Layer (app/models/ & app/database.py)"]
        M["SQLAlchemy ORM Models (13 bảng)"]
        C["app/clock.py (Asia/Ho_Chi_Minh + Mock Clock)"]
        DB[("SQLite (library.db) / PostgreSQL")]
    end

    UI --> R1 & R2
    R1 & R2 --> S1 & S2 & S3 & S4
    S1 & S2 & S3 & S4 --> M
    S2 & S3 & S4 --> C
    M --> DB
```

---

## 2. Thiết kế Tính năng & Cơ sở dữ liệu

Chi tiết đầy đủ về đặc tả từng tính năng (`AU`, `F1`–`F6`, `CO`, `CR-1`, `CR-2`), sơ đồ tuần tự Checkout và chi tiết cột/chỉ mục/ràng buộc của **13 bảng CSDL** xem tại: [docs/DESIGN.md](docs/DESIGN.md).

### Tóm tắt 13 bảng CSDL

| Nhóm | Bảng | Vai trò |
| :--- | :--- | :--- |
| **Core** | `branches`, `partner_libraries`, `users`, `policies`, `holidays`, `audit_logs` | Chi nhánh, đối tác ĐH ABC, tài khoản trường, cấu hình chính sách động, ngày nghỉ/lễ theo chi nhánh, nhật ký kiểm toán bất biến |
| **Catalog** | `books`, `copies` | Đầu sách dùng chung (có cột `*_norm` đánh chỉ mục tìm không dấu `< 1s`) và bản sách mã vạch duy nhất (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`) |
| **Circulation** | `loans`, `reservations`, `fines`, `transfer_requests`, `ill_requests` | Mượn/trả/gia hạn + ghi chú biên bản offline, hàng đợi giữ chỗ, phạt tiền/điểm trừ, điều chuyển A↔B, mượn liên thư viện (CR-1) |

```mermaid
erDiagram
    BRANCH ||--o{ COPY : "owns"
    BRANCH ||--o{ HOLIDAY : "configures"
    BOOK ||--o{ COPY : "has"
    BOOK ||--o{ RESERVATION : "queued_for"
    USER ||--o{ LOAN : "borrows"
    USER ||--o{ RESERVATION : "places"
    USER ||--o{ FINE : "incurs"
    COPY ||--o{ LOAN : "lent_in"
    COPY ||--o{ TRANSFER_REQUEST : "moved_by"
    LOAN ||--o| FINE : "generates"
    PARTNER_LIBRARY ||--o{ ILL_REQUEST : "supplies"
    USER ||--o{ ILL_REQUEST : "requests"
```

---

## 3. Vòng đời trạng thái Bản sách (Copy State Machine)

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

## 4. Cấu trúc thư mục dự án

```text
LibrarySystem/
├── app/
│   ├── __init__.py
│   ├── config.py               # Cấu hình DATABASE_URL (SQLite / PostgreSQL), SECRET_KEY
│   ├── database.py             # SQLAlchemy Engine, SessionLocal, get_db()
│   ├── clock.py                # Đồng hồ UTC+7 (hỗ trợ set_mock_now khi test)
│   ├── utils.py                # Chuẩn hóa tiếng Việt không dấu, ISBN, cộng tháng, băm mật khẩu
│   ├── deps.py                 # Dependencies xác thực & phân quyền API (require_roles)
│   ├── main.py                 # FastAPI app, middleware no-cache, exception handler
│   ├── models/                 # Tầng dữ liệu (13 ORM models)
│   │   ├── core.py             # Branch, PartnerLibrary, User, Policy, Holiday, AuditLog
│   │   ├── catalog.py          # Book (index không dấu), Copy
│   │   └── circulation.py      # Loan, Reservation, Fine, TransferRequest, ILLRequest
│   ├── services/               # Tầng nghiệp vụ (100% độc lập UI)
│   │   ├── auth_service.py     # Đăng nhập mã trường & token HMAC
│   │   ├── policy_service.py   # Đọc/ghi cấu hình từ bảng Policy (không hard-code)
│   │   ├── calendar_service.py # Ngày nghỉ theo chi nhánh & đếm ngày mở cửa
│   │   ├── fine_calculator.py  # Tính phạt SV (2.000đ/ngày, trần 200.000đ) & điểm trừ GV/SV
│   │   ├── catalog_service.py  # Tìm kiếm không dấu < 1s & kiểm kê
│   │   ├── reservation_service.py # Hàng đợi FIFO / ưu tiên GV (CR-2) & hết hạn 3 ngày
│   │   ├── borrow_service.py   # Checkout, Return (khác chi nhánh & biên bản offline), Renew GV
│   │   ├── transfer_service.py # Điều chuyển, xác nhận nhận, giữ lại chi nhánh trả
│   │   ├── ill_service.py      # Mượn liên thư viện ĐH ABC (CR-1)
│   │   ├── dashboard_service.py# Thống kê Dashboard & báo cáo phạt
│   │   └── audit_service.py    # Nhật ký kiểm toán bất biến
│   ├── routers/                # Tầng trình diễn HTTP
│   │   ├── auth.py             # /login, /logout
│   │   ├── catalog.py          # /books, /books/{id}, /branches
│   │   ├── reader.py           # /my-loans, /my-fines, /ill
│   │   ├── circulation.py      # /desk (Checkout, Return, Transfers, Fines)
│   │   └── admin.py            # /dashboard, /inventory, /reports/fines, /admin/settings, /admin/audit-logs
│   └── templates/              # Giao diện Jinja2 tiếng Việt + Leaflet Map
├── docs/                       # Toàn bộ tài liệu đặc tả, thiết kế & bàn giao
│   ├── Bốn cuốn sách(2).docx
│   ├── Bốn cuốn sách.md
│   ├── Prompt_Kit_Thu_vien.docx
│   ├── yeucaucoban.md
│   ├── DESIGN.md               # Thiết kế chi tiết tính năng & 13 bảng CSDL
│   └── HANDOVER.md             # Hướng dẫn chi tiết cho tuần sau & người tiếp nhận
├── seed.py                     # Nạp dữ liệu mẫu 3 chi nhánh, ĐH ABC, 14 user, 8 đầu sách, 48 bản
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 5. Hướng dẫn cài đặt và chạy thử

### Yêu cầu môi trường
- Python 3.11+

### Chạy nhanh bằng script (Khuyên dùng)
- **Bằng Python (mọi hệ điều hành)**:
  ```bash
  pip install -r requirements.txt
  python run.py
  ```
  (Tự động nạp `seed.py` nếu chưa có `library.db`, mở trình duyệt và chạy server tại `http://127.0.0.1:8000`).
- **Windows (1-click)**: Nhấp đúp file [run.bat](run.bat) hoặc chạy `run.bat` trong Terminal.
- **macOS / Linux**: `chmod +x run.sh && ./run.sh`

### Hoặc chạy thủ công từng bước
```bash
# 1. Cài đặt thư viện
pip install -r requirements.txt

# 2. Khởi tạo CSDL & nạp dữ liệu mẫu
python seed.py

# 3. Chạy máy chủ web
uvicorn app.main:app --reload
```
Mở trình duyệt tại: `http://127.0.0.1:8000`

### Chuyển sang PostgreSQL (tùy chọn)
```bash
set DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/library_db
```

---

## 6. Tài khoản mẫu để kiểm thử (Mật khẩu chung: `123456`)

| Mã đăng nhập | Vai trò | Chi nhánh | Quyền hạn chính |
| :--- | :--- | :--- | :--- |
| `SV01` – `SV05` | Sinh viên | Dùng chung | Tìm sách, đặt giữ chỗ (khi `AVAILABLE`), xem sách mượn (**không** gia hạn) |
| `GV01` – `GV03` | Giảng viên | Dùng chung | Tìm sách, đặt giữ chỗ, gia hạn 1 lần (+4 tháng) |
| `TT10`, `TT03`, `TTNB` | Thủ thư | `CN10` / `CN03` / `CNNB` | Mượn/trả tại quầy, điều chuyển, thu phạt (chỉ thao tác chi nhánh mình) |
| `KHO01` | Quản lý kho | Toàn hệ thống | Kiểm kê tồn kho 5 trạng thái, báo thất lạc |
| `KT01` | Kế toán | Toàn hệ thống | Báo cáo tiền phạt, vi phạm & xuất CSV |
| `ADMIN` | Admin | Toàn hệ thống | Cấu hình `Policy`, công tắc ưu tiên GV (CR-2), lịch nghỉ, đối tác, AuditLog |

---

## 7. Hướng dẫn cho người sau & Kế hoạch tuần tiếp theo

```mermaid
flowchart LR
    T1["Tuần hiện tại (Đã xong):<br/>Code 3 tầng + Seed + Docs"] --> T2["Tuần sau - Bước 1:<br/>Viết pytest (tests/)"]
    T2 --> T3["Tuần sau - Bước 2:<br/>Chạy Test Case F1-F6 & CR-1/CR-2"]
    T3 --> T4["Tuần sau - Bước 3:<br/>Sửa lỗi & UAT Demo"]
```

Chi tiết phân công cho **Dev, Tester và PM** trong tuần tiếp theo xem tại: [docs/HANDOVER.md](docs/HANDOVER.md).
