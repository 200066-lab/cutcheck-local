@echo off
setlocal
cd /d "%~dp0"
echo CutCheck Local setup
echo This creates a local .venv and downloads open-source Python packages.
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto fail
echo Setup complete. Double-click launch-windows.cmd.
pause
exit /b 0
:fail
echo Setup failed. Install Python 3.10 or newer from python.org, then retry.
pause
exit /b 1