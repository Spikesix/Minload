@echo off
setlocal
cd /d "%~dp0.."
echo Minload Studio 26.2 - portable startup
if not exist "minload\__init__.py" goto missing
if not exist "minload\ui\Main.qml" goto missing
if not exist "minload\core\dependencies.py" goto missing
set "ENV_DIR=%CD%\.venv"
if defined MINLOAD_VENV set "ENV_DIR=%MINLOAD_VENV%"
set "PYTHON=%ENV_DIR%\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo Creating Python environment: %ENV_DIR%
  py -3 -m venv "%ENV_DIR%" || goto fail
)
echo Checking Qt Quick runtime...
"%PYTHON%" -c "from PySide6.QtGui import QGuiApplication; from PySide6.QtQml import QQmlApplicationEngine; from PySide6.QtQuickControls2 import QQuickStyle" >nul 2>&1
if errorlevel 1 (
  echo Qt Essentials is required. Install it into %ENV_DIR% ?
  choice /C YN /M "Install Qt Essentials"
  if errorlevel 2 exit /b 0
  "%PYTHON%" -m pip --no-cache-dir install "PySide6-Essentials>=6.8,<7" || goto fail
)
echo Starting Minload from source...
"%PYTHON%" -u "%CD%\main.py" %*
if errorlevel 1 goto fail
exit /b 0
:missing
echo Source files missing. Extract the complete ZIP without moving individual folders.
:fail
echo Startup failed. Read the actual error above. Python 3.10-3.14 required.
echo If the Windows path is too long, extract to C:\Minload or choose a short MINLOAD_VENV path.
pause
exit /b 1
