@echo off
cd /d "%~dp0"
echo === FCC Studio v2 (Standalone AI Hub) ===
python -c "import requests, PIL" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages...
    python -m pip install -r requirements.txt
)
echo Starting FCC Studio at http://127.0.0.1:8090 ...
start "" "http://127.0.0.1:8090"
python server.py
