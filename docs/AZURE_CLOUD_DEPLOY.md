# Hướng dẫn Triển khai LibrarySystem v2.0 lên Azure Cloud (Azure for Students Free)

> Tài liệu hướng dẫn từng bước kết nối trực tiếp **GitHub Repository (`LibrarySystem`)** với **Azure App Service (Linux Free `F1`)** và **Azure Database for PostgreSQL (`B1MS` Free 12 tháng)**.

---

## 1. Kiến trúc Triển khai Miễn phí (0 USD với Azure for Students)

```mermaid
flowchart LR
    DEV["git push main"] --> GH["GitHub Actions<br/>.github/workflows/azure-deploy.yml"]
    GH -->|"pytest + npm run build<br/>bundle backend + frontend/dist"| AZ["Azure App Service Linux (F1 Free)<br/>Startup: python run.py"]
    AZ --> PG[("Azure PostgreSQL Flexible Server<br/>B1MS (Free 12 tháng)")]
    PG -.-> RO["ai_readonly_role (PoLP)<br/>SELECT ONLY v_public_* views"]
```

| Dịch vụ Azure | Gói đề xuất | Hạn mức Free (Azure for Students) |
| :--- | :--- | :--- |
| **App Service (Linux, Python 3.11+)** | **`F1 (Free)`** | Always Free (1 GB RAM, 60 phút CPU/ngày) |
| **Azure Database for PostgreSQL (Flexible Server)** | **Burstable `B1MS`** | Miễn phí **12 tháng đầu** (750h/tháng, 32 GB storage) |
| **Azure Static Web Apps** *(tùy chọn nếu muốn tách React riêng)* | **Free** | Always Free (100 GB bandwidth/tháng) |

> **Lưu ý về SQLite trên Azure:** `backend/src/bootstrap/config.py` đã cấu hình sẵn fallback `DATA_DIR=/home/data` khi phát hiện `WEBSITE_SITE_NAME`. Tuy nhiên trên Linux App Service, `/home` là ổ mạng (CIFS/SMB) nên SQLite có thể gặp `database is locked` khi nhiều người thao tác đồng thời. **Khuyên dùng PostgreSQL `B1MS` miễn phí** cho bản chạy thật/demo ổn định.

---

## 2. Bước 1 — Tạo Azure Database for PostgreSQL (`B1MS` Free)

1. Đăng nhập https://portal.azure.com bằng tài khoản **Azure for Students**.
2. Tìm **Azure Database for PostgreSQL flexible servers** → **Create**.
3. Điền thông tin:
   - **Subscription:** `Azure for Students`
   - **Resource group:** tạo mới `rg-library-system`
   - **Server name:** tên duy nhất (vd `pg-library-boncuonsach`)
   - **Region:** `Southeast Asia`
   - **Compute + storage:** chọn **Burstable → `B1ms`** và **32 GiB storage** (đúng gói free 12 tháng).
   - **Authentication:** tạo user `libadmin` và mật khẩu mạnh.
4. Tab **Networking:** bật **Allow public access from any Azure service within Azure to this server**.
5. Tạo xong → vào **Databases** → tạo database tên `library_v2`.

### (Khuyên dùng) Tạo DB role chỉ đọc cho Trợ lý AI (`PoLP`)
Sau khi app khởi động lần đầu (đã tạo xong bảng và `v_public_*` views), chạy câu lệnh SQL sau bằng quyền `libadmin`:

```sql
CREATE ROLE ai_readonly_role NOINHERIT LOGIN PASSWORD '<MAT_KHAU_RIENG_CHO_AI>';
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ai_readonly_role;
GRANT SELECT ON v_public_books_catalog, v_public_branches, v_public_policies, public_knowledge_chunks TO ai_readonly_role;
```

---

## 3. Bước 2 — Tạo Azure App Service (`F1 Free`)

1. Trên Azure Portal → **App Services** → **Create** → **Web App**.
2. Tab **Basics:**
   - **Subscription:** `Azure for Students`
   - **Resource group:** `rg-library-system`
   - **Name:** tên duy nhất (vd `library-boncuonsach`) → domain sẽ là `https://library-boncuonsach.azurewebsites.net`
   - **Publish:** `Code`
   - **Runtime stack:** `Python 3.11` (hoặc `3.12`)
   - **Operating System:** `Linux`
   - **Region:** `Southeast Asia`
   - **Pricing plan:** chọn **Free / Shared → `F1 (Free)`** (**0 USD/tháng**).
3. Bấm **Review + create** → **Create**.

---

## 4. Bước 3 — Cấu hình Biến môi trường & Startup Command

Vào Web App vừa tạo → **Settings → Environment variables → App settings**, thêm các biến sau (tham chiếu [`.env.example`](../.env.example)):

| Tên biến | Giá trị | Ghi chú |
| :--- | :--- | :--- |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | Bắt buộc để Azure Oryx tự cài `requirements.txt` |
| `APP_ENV` | `production` | Bắt buộc. Bật kiểm tra fail-fast biến bảo mật |
| `SECRET_KEY` | `<chuỗi-hex-64-ký-tự>` | Sinh bằng `python -c "import secrets; print(secrets.token_hex(32))"` |
| `COOKIE_SECURE` | `true` | Bắt buộc qua HTTPS |
| `AUTH_MODE` | `local` *(hoặc `oidc`)* | Đặt `oidc` khi cấu hình Microsoft Entra ID / Google SSO |
| `DATABASE_URL` | `postgresql+psycopg://libadmin:<PASS>@<SERVER>.postgres.database.azure.com:5432/library_v2?sslmode=require` | CSDL chính |
| `AI_READONLY_DATABASE_URL` | `postgresql+psycopg://ai_readonly_role:<RO_PASS>@<SERVER>.postgres.database.azure.com:5432/library_v2?sslmode=require` | Cô lập đặc quyền ít nhất cho AI |
| `AUTO_SEED` | `true` *(chỉ lần deploy đầu)* | Tự nạp dữ liệu mẫu khi DB trống; **sau đó đổi về `false`** |
| `CORS_ORIGINS` | `https://<ten-app>.azurewebsites.net` | Cập nhật theo domain thật |

Tiếp theo vào **Settings → Configuration → General settings**:
- **Startup Command:**
  ```bash
  python run.py
  ```
- **Health check path** *(tab Monitoring → Health check)*: `/health/ready`
- Bấm **Save** / **Apply**.

*(Nếu dùng `AUTH_MODE=oidc`, điền thêm `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_REDIRECT_URI=https://<ten-app>.azurewebsites.net/auth/callback`, `OIDC_ALLOWED_DOMAIN=school.edu.vn`.)*

---

## 5. Bước 4 — Kết nối GitHub Actions CI/CD (`.github/workflows/azure-deploy.yml`)

Repo đã cấu hình sẵn workflow [`.github/workflows/azure-deploy.yml`](../.github/workflows/azure-deploy.yml) để:
1. Tự chạy toàn bộ `pytest backend/tests -v` (bao gồm kiểm tra ranh giới Hexagonal & AI PoLP).
2. Build giao diện React vào `frontend/dist`.
3. Đóng gói `backend/` + `frontend/dist` + `run.py` + `requirements.txt` + `.deployment`.
4. Triển khai thẳng lên Azure App Service.

### Thiết lập kết nối GitHub ↔ Azure (chỉ làm 1 lần):
1. Trong **Azure Portal → Web App → Overview**, bấm **Download publish profile** (tải file `.PublishSettings`).
   *(Nếu nút bị khóa: vào **Settings → Configuration → General settings**, bật **SCM Basic Auth Publishing Credentials = On**, bấm Save rồi tải lại.)*
2. Mở **GitHub Repo → Settings → Secrets and variables → Actions**:
   - **Tab Secrets → New repository secret:**
     - Name: `AZURE_WEBAPP_PUBLISH_PROFILE`
     - Value: dán toàn bộ nội dung file `.PublishSettings`.
   - **Tab Variables → New repository variable:**
     - Name: `AZURE_WEBAPP_NAME`
     - Value: tên Web App của bạn (vd `library-boncuonsach`).
3. Vào tab **Actions** trên GitHub → chọn **Deploy LibrarySystem v2.0 to Azure App Service** → bấm **Run workflow** (hoặc `git push origin main`).

---

## 6. Bước 5 — Kiểm tra Sau Triển khai & Nạp Dữ liệu Mẫu

1. **Liveness:** mở `https://<ten-app>.azurewebsites.net/health/live` → `{"status":"ok","service":"library-system-v2"}`.
2. **Readiness:** mở `https://<ten-app>.azurewebsites.net/health/ready` → `{"status":"ready","database":"connected","architecture":"hexagonal"}`.
3. **API Docs:** `https://<ten-app>.azurewebsites.net/docs`.
4. **Web App:** `https://<ten-app>.azurewebsites.net` → đăng nhập theo tài khoản trong [`docs/ACCOUNTS.md`](ACCOUNTS.md) (nhớ đổi mật khẩu `ADMIN` ngay trên production và tắt `AUTO_SEED=false` sau lần chạy đầu!).

---

## 7. Xử lý Sự cố Thường gặp (Troubleshooting)

| Hiện tượng | Nguyên nhân & Cách sửa |
| :--- | :--- |
| Lỗi `Missing required production env vars: SECRET_KEY` | Chưa đặt `SECRET_KEY` ngẫu nhiên trên Azure App settings (`APP_ENV=production` cố tình fail-fast để bảo mật). |
| Mở web thấy `Frontend build not found` | Quên deploy `frontend/dist`. Hãy deploy qua `.github/workflows/azure-deploy.yml` (workflow tự chạy `npm run build` và đính kèm `frontend/dist`). |
| Gói `F1` tải chậm lần đầu (10–20 giây) | Cơ chế *cold start* của gói Free khi không có truy cập; các request tiếp theo sẽ nhanh bình thường. |
| Lỗi kết nối PostgreSQL | Kiểm tra `?sslmode=require` cuối `DATABASE_URL` và mục **Networking → Allow Azure services**. |
| Xem log trực tiếp | Vào **Azure Portal → Web App → Monitoring → Log stream**. |

