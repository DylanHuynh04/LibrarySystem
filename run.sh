#!/usr/bin/env bash
set -e

echo "=================================================="
echo "  KHOI DONG HE THONG THU VIEN - BON CUON SACH"
echo "=================================================="

# Tạo môi trường ảo .venv nếu chưa có
if [ ! -d ".venv" ]; then
  echo "[1/4] Đang tạo môi trường ảo .venv..."
  python3 -m venv .venv
fi

# Kích hoạt .venv và cài đặt thư viện
echo "[2/4] Đang kích hoạt .venv và kiểm tra thư viện..."
source .venv/bin/activate
pip install -q -r requirements.txt

# Nạp dữ liệu mẫu nếu chưa có library.db
if [ ! -f "library.db" ]; then
  echo "[3/4] Đang khởi tạo CSDL và nạp dữ liệu mẫu (seed.py)..."
  python seed.py
else
  echo "[3/4] Đã có library.db, bỏ qua bước seed."
fi

# Khởi động server FastAPI
echo "[4/4] Đang khởi động server tại http://127.0.0.1:8000 ..."
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

