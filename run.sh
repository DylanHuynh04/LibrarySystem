#!/usr/bin/env bash
set -e

echo "=========================================================="
echo "  KHOI DONG LIBRARYSYSTEM v2.0 (HEXAGONAL + REACT)"
echo "=========================================================="

# Tạo môi trường ảo .venv nếu chưa có
if [ ! -d ".venv" ]; then
  echo "[1/3] Đang tạo môi trường ảo .venv..."
  python3 -m venv .venv
fi

# Kích hoạt .venv và cài đặt thư viện backend v2.0
echo "[2/3] Đang kích hoạt .venv và kiểm tra thư viện..."
source .venv/bin/activate
pip install -q -r backend/requirements.txt

# Khởi chạy LibrarySystem v2.0 (seed library_v2.db + build/serve React UI + FastAPI)
echo "[3/3] Khởi động LibrarySystem v2.0 tại http://127.0.0.1:8000 ..."
python run.py
