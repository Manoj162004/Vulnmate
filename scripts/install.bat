@REM VulnMate Windows Setup Script
@echo off
setlocal

echo ============================================
echo  VulnMate - AI Pentesting Platform Setup
echo ============================================
echo.

REM ── Check Python ────────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.10+ is required but not found.
    echo         Download from https://www.python.org/downloads/
    pause & exit /b 1
)
echo [OK] Python found

REM ── Check Node.js ───────────────────────────────────────────
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js 18+ is required but not found.
    echo         Download from https://nodejs.org/
    pause & exit /b 1
)
echo [OK] Node.js found

REM ── Python Virtual Environment ───────────────────────────────
echo.
echo [1/4] Setting up Python environment...
if not exist venv (
    python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul

echo [2/4] Installing backend dependencies...
pip install -r backend\requirements.txt

REM ── Environment file ─────────────────────────────────────────
if not exist .env (
    echo [3/4] Creating .env from template...
    copy .env.example .env
    echo.
    echo  *** IMPORTANT: Edit .env and add your OPENAI_API_KEY ***
    echo.
) else (
    echo [3/4] .env already exists, skipping.
)

REM ── Node dependencies ─────────────────────────────────────────
echo [4/4] Installing frontend dependencies...
cd frontend
call npm install
cd ..

echo.
echo ============================================
echo  Setup Complete!
echo ============================================
echo.
echo  To start VulnMate:
echo.
echo  1. Activate venv:     venv\Scripts\activate
echo  2. Start backend:     cd backend ^& python main.py
echo  3. Start frontend:    cd frontend ^& npm run electron:dev
echo.
pause
