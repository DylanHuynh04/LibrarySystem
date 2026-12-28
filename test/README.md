# Thư mục `test/` — Kiểm thử Tự động & Production Smoke Test

Thư mục này gom các công cụ kiểm thử tổng thể cho **LibrarySystem v2.0** (bổ sung cho unit/integration tests sẵn có trong `backend/tests/`).

## Nội dung
- `smoke_test_live.py`: Kiểm tra nhanh endpoint sống trên local hoặc Azure (`/health/live`, `/health/ready`, SPA `/`, `/api/v1/public/help`, `/api/v1/auth/oidc/config`, đăng nhập `SV01/123456`, chặn email `@yahoo.com`).
- `run_all_tests.ps1`: Script 1 lệnh tự động chạy toàn bộ `pytest backend/tests`, build `frontend/`, tùy chọn chạy smoke test live và tùy chọn `git commit + push`.

## Cách chạy (PowerShell)

```powershell
# 1. Chạy toàn bộ test backend + build frontend
.\test\run_all_tests.ps1

# 2. Chạy kèm kiểm tra trực tiếp website Azure
.\test\run_all_tests.ps1 -LiveUrl "https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net"

# 3. Chạy full test + tự động commit & push lên GitHub (tự kích hoạt CI/CD Azure)
.\test\run_all_tests.ps1 -Push -CommitMessage "fix: update auth & tests"
```

## Kích hoạt SSO Trường (OAuth2 / OIDC) trên Azure
Vào **Azure Portal → Web App → Settings → Environment variables** thêm:
- `AUTH_MODE=oidc` *(hoặc giữ `local` nếu muốn dùng song song)*
- `OIDC_ISSUER=https://login.microsoftonline.com/<TENANT_ID>/v2.0` *(Microsoft Entra ID)* hoặc `https://accounts.google.com`
- `OIDC_CLIENT_ID=<APPLICATION_CLIENT_ID>`
- `OIDC_REDIRECT_URI=https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net/auth/callback`
- `OIDC_ALLOWED_DOMAIN=ou.edu.vn,gmail.com`

