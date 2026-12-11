@echo off
cd /d "%~dp0"
echo Setting up aod-harness-study. This takes a few minutes; everything is also written to setup_log.txt.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_windows.ps1"
echo.
echo Done. This window closes in 60 seconds.
timeout /t 60 >nul
