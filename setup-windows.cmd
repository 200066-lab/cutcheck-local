@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
echo CutCheck Local setup - installs into .venv only.
if exist ".venv\Scripts\python.exe" goto install
if defined CUTCHECK_PYTHON goto custom
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv
if errorlevel 1 goto fail
goto install
:custom
if not exist "%CUTCHECK_PYTHON%" goto fail
"%CUTCHECK_PYTHON%" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto fail
"%CUTCHECK_PYTHON%" -m venv .venv
if errorlevel 1 goto fail
goto install
:python
set "PYTHON_EXE="
for /f "delims=" %%P in ('where python.exe 2^>nul') do call :candidate "%%P"
if not defined PYTHON_EXE goto missing
"%PYTHON_EXE%" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto fail
"%PYTHON_EXE%" -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -m pip install .
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m cutcheck --version
if errorlevel 1 goto fail
echo Setup complete. Double-click launch-windows.cmd.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 0
:missing
echo A real Python 3.10+ interpreter was not found. The Microsoft Store alias is not Python.
echo Install Python from https://www.python.org/downloads/windows/ and enable PATH or Python Launcher.
echo Alternatively set CUTCHECK_PYTHON to the full path of an existing python.exe.
goto fail
:fail
echo Setup failed. No global packages were changed. See the preceding error.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 1
:candidate
if defined PYTHON_EXE exit /b
echo %~1| findstr /i /c:"\Microsoft\WindowsApps\python.exe" >nul
if not errorlevel 1 exit /b
set "PYTHON_EXE=%~1"
exit /b