@echo off
setlocal
title Fruit Shelf-Life Study
cd /d "%~dp0"

if not exist "frontend\node_modules" (
    echo frontend\node_modules is missing — run "npm install" inside frontend\ once, then try again.
    pause
    exit /b 1
)
if not exist "backend\.venv\Scripts\python.exe" (
    echo backend\.venv is missing — set up the backend virtual environment first, then try again.
    pause
    exit /b 1
)

echo Building the app...
call npm --prefix frontend run build
if errorlevel 1 (
    echo.
    echo Frontend build failed — see the error above. If a previous build exists, it will be used as-is.
    echo.
)

REM Opens the browser a couple of seconds after the server starts, in its
REM own background window, so it doesn't block (or get closed by) the
REM server window below.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8420/"

echo.
echo Starting the app — closing this window stops it.
echo.
cd backend
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8420
