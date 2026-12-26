@echo off
chcp 65001 >nul
echo ==========================================================
echo   KHOI DONG LIBRARYSYSTEM v2.0 (HEXAGONAL + REACT)
echo ==========================================================

REM Chon python trong .venv (ho tro ca Windows Scripts\ va MSYS2 bin\)
set "VENV_PY="
if exist ".venv\bin\python.exe" set "VENV_PY=.venv\bin\python.exe"
if not defined VENV_PY if exist ".venv\Scripts\python.exe" set "VENV_PY=.venv\Scripts\python.exe"

if not defined VENV_PY (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [LOI] Khong tim thay Python. Vui long cai dat Python 3.11+ va them vao PATH.
        pause
        exit /b 1
    )
    echo [1/3] Dang tao moi truong ao .venv...
    python -m venv .venv
    if exist ".venv\Scripts\python.exe" set "VENV_PY=.venv\Scripts\python.exe"
    if not defined VENV_PY if exist ".venv\bin\python.exe" set "VENV_PY=.venv\bin\python.exe"
    "%VENV_PY%" -m pip install -q -r backend\requirements.txt
)

echo [2/3] Khoi chay LibrarySystem v2.0 (Backend + React UI) tai http://127.0.0.1:8000 ...
"%VENV_PY%" run.py
