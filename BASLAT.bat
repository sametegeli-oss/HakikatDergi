@echo off
cd /d "%~dp0"
start "" "http://localhost:8080"
python server.py
if errorlevel 1 (
  echo Python bulunamadi, PowerShell ile baslatiliyor...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0baslat.ps1"
)
pause
