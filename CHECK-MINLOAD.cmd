@echo off
call "%~dp0scripts\start-windows.cmd" --smoke-test
if errorlevel 1 exit /b 1
set "ENV_DIR=%~dp0.venv"
if defined MINLOAD_VENV set "ENV_DIR=%MINLOAD_VENV%"
cd /d "%~dp0"
if not exist "%ENV_DIR%\Scripts\python.exe" exit /b 1
"%ENV_DIR%\Scripts\python.exe" -m unittest discover -s tests -v
pause
