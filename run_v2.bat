@echo off
chcp 65001 >nul
echo ==================================================
echo   KHOI DONG LIBRARYSYSTEM v2.0 (HEXAGONAL + REACT)
echo ==================================================

REM 1. Khoi tao CSDL library_v2.db neu chua co
if not exist "library_v2.db" (
    echo [1/3] Dang tao library_v2.db va seed du lieu v2.0...
    .venv\bin\python.exe -m backend.src.bootstrap.seed
) else (
    echo [1/3] Da co library_v2.db.
)

REM 2. Khoi dong Backend FastAPI v2.0 tren cong 8000
echo [2/3] Dang mo Backend API tai http://127.0.0.1:8000/docs ...
start "LibrarySystem v2 Backend" .venv\bin\uvicorn.exe backend.src.bootstrap.app:app --reload --host 127.0.0.1 --port 8000

REM 3. Khoi dong Frontend React Vite tren cong 5173
echo [3/3] Dang mo Frontend React tai http://127.0.0.1:5173 ...
start "LibrarySystem v2 Frontend" cmd /k "cd frontend && npm run dev"

timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:5173
