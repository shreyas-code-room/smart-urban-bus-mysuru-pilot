@echo off
chcp 65001 >nul
setlocal EnableExtensions

cd /d "%~dp0"
set "ROOT_DIR=%CD%"

echo ============================================================
echo   SMART URBAN BUS - MYSURU PILOT
echo   Starting Backend, Web App, and Mobile App (Expo)
echo ============================================================
echo.

if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
        echo [OK] Created .env from .env.example
    )
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at backend\.venv
    echo Please run: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
    pause
    exit /b 1
)

if not exist "data\smart_urban_bus.db" (
    echo [INFO] Initializing database migrations and Mysuru pilot seed data...
    pushd "backend"
    "..\backend\.venv\Scripts\alembic.exe" upgrade head
    popd
    "backend\.venv\Scripts\python.exe" "scripts\seed_database.py"
)

if not exist "apps\web\node_modules\vite\bin\vite.js" (
    echo [ERROR] Web dependencies not installed in apps\web\node_modules.
    pause
    exit /b 1
)

set "PYTHONPATH=%ROOT_DIR%\backend"
echo [1/3] Launching FastAPI Backend + GPS/Traffic Simulator on http://localhost:8000 ...
start "Smart Urban Bus - Backend (8000)" cmd /k backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

echo [2/3] Launching React Web Platform on http://localhost:5173 ...
pushd "apps\web"
start "Smart Urban Bus - Web (5173)" cmd /k node ./node_modules/vite/bin/vite.js --port 5173
popd

if exist "apps\mobile\node_modules\expo\bin\cli" (
    echo [3/3] Launching Expo Mobile App Server ...
    pushd "apps\mobile"
    set "NODE_OPTIONS=--use-system-ca"
    start "Smart Urban Bus - Mobile (Expo)" cmd /k node ./node_modules/expo/bin/cli start
    popd
) else (
    echo [WARN] apps\mobile\node_modules not found. Skipping Expo launch.
)

echo.
echo Waiting 4 seconds for servers to initialize...
timeout /t 4 /nobreak >nul

start "" "http://localhost:5173"

echo.
echo ============================================================
echo   Platform Launched!
echo   - Public Web & Demo UI : http://localhost:5173
echo   - Operator Login       : http://localhost:5173/login
echo     (admin@mysurusmartbus.in / Admin@123)
echo   - Backend API Docs     : http://localhost:8000/docs
echo   - Stop all services    : stop_platform.bat
echo   - Run 5 Demo Scenarios : run_demo.bat
echo ============================================================
pause
