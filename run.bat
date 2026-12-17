@echo off
setlocal
cd /d "%~dp0"
title BITS Pilani - Task B Domain Spell Checker
echo Starting the local spell checker...
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 (
    py -3 local_app.py
    if errorlevel 1 pause
    exit /b
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 (
    python local_app.py
    if errorlevel 1 pause
    exit /b
)
echo.
echo Python 3.10 or later is required.
echo Install Python from https://www.python.org/downloads/ and enable Add Python to PATH.
echo Then double-click run.bat again.
pause
exit /b 1
