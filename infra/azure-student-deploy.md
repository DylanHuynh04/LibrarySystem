# Hướng dẫn triển khai LibrarySystem v2.0 lên Azure for Students (Free Tier)

Giải pháp này tối ưu chi phí **$0/tháng** (không cần trả phí Managed PostgreSQL hay Redis) bằng cách dùng **Azure App Service Free (F1) / Basic (B1)** kết hợp lưu trữ bền vững `/home/data/` cho cả:
- `library_v2.db` (CSDL chính — SQLite WAL tối ưu bộ nhớ & đồng thời)
- `partner_library.db` (CSDL giả lập thư viện đối tác liên trường `ĐH ABC` & `KTH`)

> Khi cần nâng cấp lên production quy mô lớn, chỉ cần đặt thêm biến môi trường `DATABASE_URL` và `PARTNER_DATABASE_URL` trỏ tới Azure Database for PostgreSQL mà không cần sửa code.

---

## 1. Chuẩn bị bản build Frontend
Chạy tại thư mục gốc `LibrarySystem/`:

```bash
cd frontend
npm ci
npm run build
cd ..
```

## 2. Tạo tài nguyên miễn phí bằng Azure CLI (`az`)
```bash
az login

# 1. Tạo Resource Group
az group create --name rg-librarysystem --location southeastasia

# 2. Tạo App Service Plan Free F1 (Linux)
az appservice plan create \
  --name plan-librarysystem-free \
  --resource-group rg-librarysystem \
  --sku F1 \
  --is-linux

# 3. Tạo Web App Python 3.11
az webapp create \
  --resource-group rg-librarysystem \
  --plan plan-librarysystem-free \
  --name <ten-app-duy-nhat> \
  --runtime "PYTHON:3.11"
```

## 3. Cấu hình Environment Variables & Startup Command
```bash
az webapp config appsettings set \
  --resource-group rg-librarysystem \
  --name <ten-app-duy-nhat> \
  --settings \
    APP_ENV=production \
    AUTO_SEED=true \
    COOKIE_SECURE=true \
    AUTH_MODE=local \
    DATA_DIR=/home/data \
    SECRET_KEY="<thay-bang-chuoi-ngau-nhien-64-ky-tu>" \
    SCM_DO_BUILD_DURING_DEPLOYMENT=true

az webapp config set \
  --resource-group rg-librarysystem \
  --name <ten-app-duy-nhat> \
  --startup-file "python run.py"
```

> Sau lần khởi động đầu tiên và xác nhận dữ liệu mẫu đã được tạo, hãy đổi `AUTO_SEED=false` để tránh kiểm tra seed mỗi lần restart.

## 4. Deploy lên Azure App Service
```bash
az webapp up \
  --resource-group rg-librarysystem \
  --name <ten-app-duy-nhat> \
  --plan plan-librarysystem-free \
  --runtime "PYTHON:3.11"
```

## 5. Kiểm tra hoạt động
- Health check: `https://<ten-app-duy-nhat>.azurewebsites.net/health/ready`
- Web App: `https://<ten-app-duy-nhat>.azurewebsites.net/`
- Sổ tay Sinh viên: `https://<ten-app-duy-nhat>.azurewebsites.net/handbook`
- Liên thư viện (DB đối tác): `https://<ten-app-duy-nhat>.azurewebsites.net/ill`

