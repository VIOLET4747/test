@echo off
chcp 65001 >nul
title Horizon Local Lab
cd /d "%~dp0"

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

rem Prefer the Windows Python launcher, then fall back to python on PATH.
where py >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_CMD=py -3"
) else (
  where python >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
  echo.
  echo  [ERROR] Python was not found.
  echo.
  echo  Please install Python 3.9 or newer:
  echo  https://www.python.org/downloads/
  echo.
  echo  Remember to check "Add Python to PATH" during installation.
  echo.
  pause
  exit /b 1
)

echo.
echo  Starting Horizon local lab...
echo  The browser will open automatically after the server starts.
echo.

%PYTHON_CMD% app.py --open
set "EXIT_CODE=%ERRORLEVEL%"

if "%EXIT_CODE%"=="2" (
  echo.
  echo  The lab is already running. The browser has been opened.
  echo  Press any key to close this window.
  pause >nul
  exit /b 0
)

echo.
echo  Server stopped. Press any key to close this window.
pause >nul
