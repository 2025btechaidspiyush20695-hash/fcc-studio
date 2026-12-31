@echo off
setlocal
cd /d "%~dp0"
echo === FCC Studio v2 (Standalone AI Hub) ===

REM 1. Detect Python (prefer python, fallback to py -3)
set "PY_CMD="
python --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
) else (
    py -3 --version >nul 2>&1
    if not errorlevel 1 set "PY_CMD=py -3"
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python is not installed or not on PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo Using:
%PY_CMD% --version

REM 2. Check ALL required dependencies (not just requests/PIL)
%PY_CMD% -c "import requests, PIL, edge_tts, numpy, scipy, psutil, cv2" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages from requirements.txt ...
    %PY_CMD% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies. Check your internet connection or Python setup.
        pause
        exit /b 1
    )
)

REM 3. Start FCC Studio and open browser after 2 seconds
echo Starting FCC Studio at http://127.0.0.1:8090 ...
start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8090"
%PY_CMD% server.py
if errorlevel 1 (
    echo.
    echo [ERROR] FCC Studio stopped with an error. See the message above.
    pause
    exit /b 1
)
pause
