@echo off
cd /d "%~dp0"
echo Running the Codex smoke test (about 1 minute); output goes to smoke_test_log.txt
".venv\Scripts\python.exe" campaigns\smoke_test.py --tool codex %* > smoke_test_log.txt 2>&1
type smoke_test_log.txt
echo.
echo This window closes in 30 seconds.
timeout /t 30 >nul
