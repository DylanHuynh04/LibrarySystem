# Hệ thống Quản lý Thư viện Đa cơ sở (LibrarySystem v2.0)

> **Nhóm Bốn Cuốn Sách** — Kiến trúc Hexagonal (FastAPI + React SPA) chuẩn Production & Azure App Service

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác** (`ĐH ABC`), hỗ trợ song ngữ **VI / EN**, **E-book Lab 2 (24/7)**, **Mượn liên thư viện (ILL)** và **Trợ lý AI PoLP** (chỉ đọc dữ liệu công khai).

---

## 1. Cấu trúc Thư mục Chuẩn Production

```text
LibrarySystem/
├── run.py                  # Điểm khởi chạy hợp nhất (1-for-all: Local Dev & Azure Production)
├── requirements.txt        # Trỏ tới backend/requirements.txt cho Azure Oryx / pip
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── src/
│   │   ├── domain/         # Pure Python entities, enums, domain rules (0 framework imports)
│   │   ├── ports/          # Inbound & Outbound interfaces
│   │   ├── application/    # Modular use cases (auth, catalog, circulation, ebooks, ill, analytics, admin, assistant)
│   │   ├── adapters/       # FastAPI HTTP routers/schemas & SQLAlchemy/Auth/Storage/AI adapters
│   │   └── bootstrap/      # Composition root (app.py, config.py, seed.py)
│   └── tests/              # Architecture boundary, domain unit & API integration tests
├── frontend/               # React + TypeScript + Vite SPA (build vào frontend/dist)
├── infra/                  # docker-compose.yml (PostgreSQL + pgvector + Redis)
└── docs/                   # Tài liệu thiết kế hệ thống & CSDL
```

---

## 2. Chạy nhanh cục bộ (1 lệnh duy nhất)

```bash
python run.py
```

`run.py` tự động thực hiện toàn bộ quy trình:
1. Kiểm tra & cài đặt thư viện Python từ `backend/requirements.txt` nếu thiếu.
2. Khởi tạo & nạp dữ liệu mẫu vào `library_v2.db` (nếu chưa có).
3. Cài đặt gói & build giao diện React vào `frontend/dist` (nếu chưa build).
4. Khởi động server tại **http://127.0.0.1:8000** (API Docs tại `/docs`).

Tùy chọn khác:
- `python run.py --vite` — Chạy kèm Vite HMR tại `http://127.0.0.1:5173`.
- `python run.py --no-browser` — Không tự mở trình duyệt.
- `python run.py --test` — Chạy toàn bộ test suite (`pytest backend/tests`).

---

## 3. Triển khai lên Azure App Service (Azure Web App)

### 3.1 Chuẩn bị bản build trước khi push / deploy
Build sẵn `frontend/dist` hoặc dùng CI/CD (`.github/workflows/ci.yml`) để `frontend/dist` được đóng gói cùng artifact deploy:

```bash
cd frontend && npm ci && npm run build && cd ..
```

> Lưu ý: Trong `.gitignore` có bỏ qua `frontend/dist/` cho Git dev; khi deploy lên Azure App Service bằng GitHub Actions hoặc `az webapp up`, hãy build `frontend/dist` trong pipeline trước bước deploy.

### 3.2 Cấu hình Environment Variables trên Azure App Service
Vào **Azure Portal → App Service → Settings → Environment variables** và thiết lập:

| Biến môi trường | Giá trị khuyến nghị | Mô tả |
| :--- | :--- | :--- |
| `APP_ENV` | `production` | Bắt buộc. Tắt chế độ dev, bật kiểm tra biến bảo mật. |
| `SECRET_KEY` | `<chuỗi-ngẫu-nhiên-64-ký-tự>` | Bắt buộc. Ký JWT access token & dynamic QR. |
| `DATABASE_URL` | `postgresql+psycopg://user:pass@host:5432/library_v2?sslmode=require` | Kết nối Azure Database for PostgreSQL. |
| `AI_READONLY_DATABASE_URL` | `postgresql+psycopg://ai_readonly:pass@host:5432/library_v2?sslmode=require` | Kết nối riêng chỉ đọc (PoLP) cho Trợ lý AI. |
| `AUTH_MODE` | `local` hoặc `oidc` | Dùng `oidc` khi kết nối Microsoft Entra ID / Google SSO. |
| `OIDC_ISSUER` | `https://login.microsoftonline.com/<tenant>/v2.0` | Issuer OIDC (khi `AUTH_MODE=oidc`). |
| `OIDC_CLIENT_ID` | `<app-client-id>` | Client ID trên Entra ID. |
| `OIDC_REDIRECT_URI` | `https://<your-app>.azurewebsites.net/auth/callback` | Callback URL. |
| `COOKIE_SECURE` | `true` | Bật cờ `Secure` cho HttpOnly cookies qua HTTPS. |
| `AUTO_SEED` | `true` *(chỉ lần đầu)* | Tự nạp dữ liệu mẫu khi DB trống, sau đó đổi về `false`. |

### 3.3 Startup Command trên Azure App Service (Linux Python 3.11+)
```bash
python run.py
```
`run.py` tự đọc `PORT` / `WEBSITES_PORT` do Azure cấp, bind `0.0.0.0` với `--proxy-headers --forwarded-allow-ips=*`, khởi tạo schema + PoLP views và phục vụ cả API `/api/v1/*` lẫn React SPA trên cùng domain.

### 3.4 Health Check trên Azure
Cấu hình **Health check path** trong Azure App Service:
- `/health/live` (liveness)
- `/health/ready` (readiness, kiểm tra kết nối DB)

---

## 4. Quy tắc Nghiệp vụ & Bảo mật Cốt lõi

- **Phân quyền RBAC + ABAC theo chi nhánh**: Thủ thư (`LIBRARIAN`) chỉ thao tác cho mượn, trả sách, thu phạt, kiểm kê và nhập kho trong phạm vi `branch_code` của mình; route UI và API đều chặn chéo vai trò.
- **Xác thực 2 bước tại quầy & kho**:
  - Cho mượn (`/api/v1/desk/checkout/preview` → `checkout`) và Trả sách (`/api/v1/desk/return/preview/{barcode}` → `return`) yêu cầu kiểm tra thông tin, tiền phạt dự kiến và tình trạng sách (`GOOD` / `DAMAGED`) trước khi xác nhận.
  - Nhập sách mới (`/api/v1/inventory/books`) kiểm tra chuẩn ISBN-10/13, mã vạch bắt buộc theo tiền tố chi nhánh (`CN10-...`), và xác nhận 2 bước.
- **Che giấu thông tin nhạy cảm (PII Masking)**: Không hiển thị mật khẩu mẫu trên màn hình đăng nhập; tách **Sổ tay hướng dẫn Sinh viên** (`/handbook`) và **Chính sách & Giờ mở cửa** (`/help`) thành trang riêng; che email/SĐT trong danh sách quản trị và ẩn mã bạn đọc khác trong hàng đợi giữ chỗ.
- **AI PoLP**: Trợ lý AI chỉ đọc tài liệu công khai và danh mục sách qua `ai_readonly_repo`, từ chối mọi truy vấn liên quan tới `users`, `fines`, `audit_logs` hoặc thao tác ghi.
