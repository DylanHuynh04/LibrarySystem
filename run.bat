@echo off
chcp 65001 >nul
echo ==================================================
echo   KHOI DONG HE THONG THU VIEN - BON CUON SACH
echo ==================================================

REM Kiem tra Python
where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Khong tim thay Python. Vui long cai dat Python 3.11+ va them vao PATH.
    pause
    exit /b 1
)

REM Tao moi truong ao .venv neu chua co
if not exist ".venv" (
    echo [1/4] Dang tao moi truong ao .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo [LOI] Khong the tao .venv.
        pause
        exit /b 1
    )
)

REM Kich hoat .venv va cai thu vien
echo [2/4] Dang kich hoat .venv va kiem tra thu vien...
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt

REM Nap du lieu mau neu chua co library.db
if not exist "library.db" (
    echo [3/4] Dang khoi tao CSDL va nap du lieu mau (seed.py)...
    python seed.py
) else (
    echo [3/4] Da co library.db, bo qua buoc seed. (Xoa library.db neu muon nap lai)
)

REM Khoi dong server FastAPI
echo [4/4] Dang khoi dong server tai http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

