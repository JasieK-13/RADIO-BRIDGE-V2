@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -e ".[test]"
if errorlevel 1 goto failed
echo Setup complete. Run start.bat.
pause
exit /b 0
:failed
echo Setup failed. Check Python 3.11+ and your internet connection.
pause
exit /b 1
