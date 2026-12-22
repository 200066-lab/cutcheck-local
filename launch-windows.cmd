@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
if not exist ".venv\Scripts\python.exe" goto missing
if /i "%~1"=="--version" goto version
".venv\Scripts\python.exe" -m cutcheck.gui
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
:version
".venv\Scripts\python.exe" -m cutcheck --version
set "rc=%errorlevel%"
popd
exit /b %rc%
:missing
echo Run setup-windows.cmd first.
popd
if /i not "%~1"=="--version" pause
exit /b 1