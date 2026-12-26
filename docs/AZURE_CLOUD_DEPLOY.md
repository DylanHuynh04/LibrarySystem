# Hướng dẫn Deploy LibrarySystem v2.0 lên Azure for Students — **SIÊU TIẾT KIỆM (\$0/tháng)**

> Mục tiêu: Chạy trọn vẹn **LibrarySystem v2.0** (FastAPI + React SPA + AI PoLP + Đối tác ĐH ABC/KTH) trên **Azure for Students** mà **KHÔNG tốn 1 đồng nào** trong gói **\$100 credit/12 tháng** (hoặc tốn cực thấp nếu mở rộng), đồng thời tự động deploy từ GitHub.

---

## 1. Chọn Phương án Rẻ nhất (So sánh 3 Mức Chi phí)

| Phương án | Thành phần Azure | Chi phí / tháng | Phù hợp khi nào |
| :--- | :--- | :---: | :--- |
| **🥇 Phương án A — Siêu tiết kiệm tuyệt đối (Khuyên dùng cho Demo / Bảo vệ)** | • **App Service Linux `F1 (Free)`** (serve cả FastAPI + React `dist`)<br/>• **SQLite** lưu tại `/home/data` (có sẵn trong `config.py`)<br/>• **Partner DB** (`partner_library.db`) tích hợp sẵn<br/>• **AI PoLP Local RAG** (để trống API key LLM) | **\$0** *(Always Free, không trừ credit)* | Bảo vệ đồ án, demo 1–5 người cùng lúc, muốn giữ nguyên **100% (\$100) credit** cho môn khác |
| **🥈 Phương án B — Bền vững Production Vẫn \$0 (12 tháng đầu)** | • **App Service Linux `F1 (Free)`**<br/>• **PostgreSQL Flexible Server `B1ms`** (32 GB, **750h/tháng Free 12 tháng**)<br/>• **Partner DB** dùng chung schema hoặc DB thứ 2 trên cùng server `B1ms` (`PARTNER_DATABASE_URL`)<br/>• **AI PoLP** dùng `ai_readonly_role` thật trên PostgreSQL | **\$0** *(Free 12 tháng đầu)* | Cần nhiều người ghi đồng thời (kiểm thử tải, cả lớp dùng thử, tránh lỗi `database is locked`) |
| **🥉 Phương án C — Tách Frontend/Backend Hiện đại** | • **Azure Static Web Apps (`Free`)** cho React SPA (`frontend/dist`)<br/>• **App Service `F1`** *(hoặc Container Apps `min_replicas=0`)* cho FastAPI<br/>• **PostgreSQL `B1ms`** (32 GB) | **\$0** *(nếu dưới hạn mức Free grant)* | Muốn trải nghiệm CDN toàn cầu, tách FE/BE, custom domain miễn phí cho Frontend |

```mermaid
flowchart LR
    GH["GitHub Actions (Free)<br/>pytest + npm run build<br/>bundle backend + frontend/dist"] -->|"Publish Profile"| F1["App Service Linux F1 (Free)<br/>\$0 Always Free<br/>Startup: python run.py"]
    F1 -->|"Phương án A"| SQ[("SQLite tại /home/data<br/>\$0 (demo ít người)")]
    F1 -->|"Phương án B (khuyên dùng)"| PG[("PostgreSQL B1ms (32GB)<br/>\$0 Free 12 tháng<br/>+ ai_readonly_role PoLP")]
```

> **Mẹo vàng:** Azure for Students có sẵn **spending limit \$0** (hết \$100 credit là tự dừng, **không tự trừ thẻ ngân hàng**). Tuy nhiên chọn đúng gói `F1` + `B1ms` sẽ giúp bạn **không bao giờ chạm tới \$100 credit** đó.

---

## 2. Những cái "Bẫy Đốt Tiền" trên Azure PHẢI TRÁNH

Trước khi bấm **Create** bất kỳ thứ gì, kiểm tra kỹ 6 mục sau:

| # | Cái bẫy mặc định của Azure Portal | Cách tránh (Giữ \$0) |
| :-: | :--- | :--- |
| 1 | App Service mặc định chọn **`B1` (~ \$13/tháng)** hoặc **`P1v3`** | Luôn bấm **Explore pricing plans → Free/Shared → `F1 (Free)`** |
| 2 | PostgreSQL mặc định chọn **`General Purpose D2ds_v4` (~ \$150/tháng)** | Bắt buộc đổi sang **Burstable → `B1ms`**, Storage **`32 GiB`**, tắt HA (**High Availability = Disabled**) |
| 3 | Để **Geo-redundant backup / ZRS** cho Storage | Chọn **Locally-redundant (`LRS`)** và retention **7 ngày** (tối thiểu) |
| 4 | Tạo thêm **Azure Cache for Redis**, **Azure AI Search**, **NAT Gateway**, **App Gateway** | **KHÔNG tạo.** `LibrarySystem v2.0` chạy sẵn in-memory rate-limit & Local Hybrid Search (`TF-IDF + RRF`) hoàn toàn **\$0** |
| 5 | Dùng **Container Apps** nhưng để `min_replicas = 1` (chạy 24/7) | Nếu dùng Container Apps, bắt buộc đặt **`min_replicas = 0`** (Scale-to-Zero) để nằm gọn trong 180k vCPU-s / 360k GiB-s / 2M req miễn phí mỗi tháng |
| 6 | Gắn API trả phí (**Azure OpenAI**) chạy thử không giới hạn | Để trống `AZURE_OPENAI_API_KEY` để dùng **`polp-local-rag` (\$0)**, hoặc đặt `AI_DAILY_QUOTA_PER_USER=20` nếu gắn API key ngoài (vd Gemini Free Tier) |

---

## 3. Đặt Cảnh báo Ngân sách (Làm ĐẦU TIÊN — Mất 1 phút)

1. Vào **Azure Portal → Cost Management + Billing → Budgets → + Add**.
2. Chọn Subscription **`Azure for Students`**.
3. Đặt **Budget amount:** `10` (USD/tháng) → thêm cảnh báo gửi email ở mức **10% (\$1), 50% (\$5), 100% (\$10)**.
4. Như vậy nếu lỡ tạo nhầm bất kỳ tài nguyên tính phí nào, Azure sẽ báo email cho bạn **ngay từ \$1 đầu tiên**.

---

## 4. Hướng dẫn Từng bước (Áp dụng cho Phương án A & B — \$0)

### Bước 1: Tạo Azure App Service `F1 (Free)`
1. Azure Portal → **App Services → Create → Web App**.
2. **Tab Basics:**
   - **Subscription:** `Azure for Students`
   - **Resource Group:** `rg-library-student` *(gom tất cả vào 1 nhóm để dễ xóa sạch khi xong môn)*
   - **Name:** `library-boncuonsach` *(hoặc tên chưa ai dùng)* → URL: `https://<ten-app>.azurewebsites.net`
   - **Publish:** `Code`
   - **Runtime stack:** `Python 3.11` *(hoặc `3.12`)*
   - **Operating System:** `Linux`
   - **Region:** `Southeast Asia` *(gần VN nhất, tốc độ tốt)*
   - **Pricing plan:** bấm **Explore pricing plans → Free / Shared → `F1 (Free)`** (**\$0/tháng**).
3. Tắt **Application Insights** ở tab Monitoring nếu muốn tiết kiệm log/storage (có thể bật lại khi cần debug).
4. Bấm **Review + create → Create**.

### Bước 2: *(Chỉ làm nếu chọn Phương án B — PostgreSQL Free 12 tháng)*
> Bỏ qua bước này nếu bạn chọn **Phương án A (SQLite `/home/data`)**.

1. Azure Portal → **Azure Database for PostgreSQL flexible servers → Create**.
2. **Tab Basics:**
   - **Subscription:** `Azure for Students` | **Resource Group:** `rg-library-student`
   - **Server name:** `pg-library-student` | **Region:** `Southeast Asia`
   - **Workload type:** `Development`
   - **Compute + storage → Configure server:**
     - **Compute tier:** `Burstable`
     - **Compute size:** **`Standard_B1ms`** *(1 vCore, 2 GiB RAM — Free 12 tháng)*
     - **Storage size:** **`32 GiB`**
     - **Backup redundancy:** `Locally-redundant` (7 ngày)
     - **High availability:** **Bỏ chọn (Disabled)**
   - **Admin username:** `libadmin` | **Password:** mật khẩu mạnh (ghi lại cẩn thận).
3. **Tab Networking:** tick **Allow public access from any Azure service within Azure to this server**.
4. Tạo xong → vào **Databases → + Add** tạo:
   - `library_v2` *(CSDL chính)*
   - `partner_library` *(CSDL đối tác mô phỏng ABC & KTH — chạy chung trên server `B1ms`, **không tốn thêm \$0**)*

### Bước 3: Cấu hình Biến môi trường (`Environment variables`)
Vào **Web App → Settings → Environment variables → App settings**, thêm rồi bấm **Apply**:

| Biến | Phương án A (SQLite \$0) | Phương án B (PostgreSQL Free 12m) |
| :--- | :--- | :--- |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | `true` |
| `APP_ENV` | `production` | `production` |
| `SECRET_KEY` | `<chuỗi hex 64 ký tự>` | `<chuỗi hex 64 ký tự>` |
| `COOKIE_SECURE` | `true` | `true` |
| `AUTH_MODE` | `local` | `local` |
| `AUTO_SEED` | `true` *(đổi về `false` sau lần đầu)* | `true` *(đổi về `false` sau lần đầu)* |
| `AI_DAILY_QUOTA_PER_USER` | `20` | `20` |
| `CORS_ORIGINS` | `https://<ten-app>.azurewebsites.net` | `https://<ten-app>.azurewebsites.net` |
| `DATABASE_URL` | *(không cần — tự dùng `/home/data/library_v2.db`)* | `postgresql+psycopg://libadmin:<PASS>@pg-library-student.postgres.database.azure.com:5432/library_v2?sslmode=require` |
| `PARTNER_DATABASE_URL` | *(không cần — tự dùng `/home/data/partner_library.db`)* | `postgresql+psycopg://libadmin:<PASS>@pg-library-student.postgres.database.azure.com:5432/partner_library?sslmode=require` |
| `AI_READONLY_DATABASE_URL` | *(không cần — tự khóa SQLite `query_only` + Authorizer)* | `postgresql+psycopg://ai_readonly_role:<RO_PASS>@pg-library-student.postgres.database.azure.com:5432/library_v2?sslmode=require` |

*(Sinh `SECRET_KEY` trên máy: `python -c "import secrets; print(secrets.token_hex(32))"`.)*

Tiếp theo vào **Settings → Configuration → General settings**:
- **Startup Command:** `python run.py`
- **SCM Basic Auth Publishing Credentials:** `On` *(để tải Publish Profile cho GitHub Actions)*
- **Health check path** *(tab Monitoring → Health check)*: `/health/ready`

### Bước 4: Deploy Tự động từ GitHub Actions (`.github/workflows/azure-deploy.yml`)
> Build React `frontend/dist` và chạy `pytest` **ngay trên máy chủ miễn phí của GitHub Actions** — giúp gói `F1` yếu RAM không bị quá tải khi build!

1. Trên **Azure Portal → Web App → Overview**, bấm **Download publish profile**.
2. Vào **GitHub Repo → Settings → Secrets and variables → Actions**:
   - **Secret** `AZURE_WEBAPP_PUBLISH_PROFILE` = dán toàn bộ nội dung file `.PublishSettings`.
   - **Variable** `AZURE_WEBAPP_NAME` = tên Web App (vd `library-boncuonsach`).
3. Vào tab **Actions** → chạy **Deploy LibrarySystem v2.0 to Azure App Service** (hoặc `git push origin main`).

### Bước 5: Tạo `ai_readonly_role` *(Chỉ dành cho Phương án B)*
Sau khi web khởi động lần đầu (bảng và view `v_public_*` đã được tự động tạo), kết nối PostgreSQL bằng quyền `libadmin` (vd qua Azure Query Editor / pgAdmin / DBeaver) và chạy:

```sql
CREATE ROLE ai_readonly_role NOINHERIT LOGIN PASSWORD '<MAT_KHAU_RIENG_AI>';
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ai_readonly_role;
GRANT SELECT ON v_public_books_catalog, v_public_branches, v_public_policies, public_knowledge_chunks TO ai_readonly_role;
```

Sau đó quay lại Bước 3 cập nhật `AI_READONLY_DATABASE_URL` bằng mật khẩu mới rồi Restart Web App.

---

## 5. Kiểm tra & Mẹo Giữ Chi phí = \$0 Dài hạn

1. **Kiểm tra ứng dụng chạy sống:**
   - `https://<ten-app>.azurewebsites.net/health/live` → `{"status":"ok","service":"library-system-v2"}`
   - `https://<ten-app>.azurewebsites.net/health/ready` → `{"status":"ready","database":"connected","architecture":"hexagonal"}`
   - Đăng nhập bằng tài khoản mẫu trong [`docs/ACCOUNTS.md`](ACCOUNTS.md), **đổi mật khẩu `ADMIN` ngay** và chuyển `AUTO_SEED` về `false`.
2. **Tắt/Bật server khi không dùng (tiết kiệm quota 60 phút CPU/ngày & 750h PostgreSQL):**
   - Trong kỳ nghỉ hoặc sau khi demo xong, có thể bấm **Stop** PostgreSQL Flexible Server (tối đa 7 ngày Azure sẽ tự bật lại) hoặc **Stop** Web App.
3. **Mẹo Cold Start của `F1`:**
   - Gói `F1` ngủ sau ~20 phút không có truy cập → **trước giờ thuyết trình/demo giảng viên 1 phút**, hãy tự mở sẵn trang web 1 lần để app "thức dậy" mượt mà!
4. **Dọn sạch 100% sau khi kết thúc môn học (chống quên tài nguyên):**
   ```bash
   # Kiểm tra mọi tài nguyên đang có trong nhóm
   az resource list --resource-group rg-library-student --output table

   # Xóa toàn bộ nhóm (chỉ chạy khi chắc chắn không dùng nữa!)
   az group delete --name rg-library-student --yes --no-wait
   ```

---

## 6. Xử lý Sự cố Nhanh

| Lỗi | Cách khắc phục nhanh |
| :--- | :--- |
| `Missing required production env vars: SECRET_KEY` | Quên thêm `SECRET_KEY` ngẫu nhiên trong App settings. |
| `Frontend build not found` | Chưa deploy qua `.github/workflows/azure-deploy.yml` (workflow tự build `frontend/dist`). |
| `database is locked` (Phương án A — SQLite) | Chuyển sang **Phương án B (PostgreSQL `B1ms` Free 12 tháng)**. |
| `Could not download publish profile` | Vào **Configuration → General settings** bật **SCM Basic Auth Publishing Credentials = On** → Save → tải lại. |
| `401 / SSL connection required` với PostgreSQL | Đảm bảo cuối `DATABASE_URL` có `?sslmode=require` và **Networking** đã tick **Allow Azure services**. |
| Xem log thời gian thực | **Azure Portal → Web App → Monitoring → Log stream**. |
