@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
title YT Clip Monkey
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -m venv .venv
  ) else (
    python -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" update_helper.py --startup
if exist ".update-recovery" (
  echo Previous rollback failed. Restore files from .update-backup before starting.
  pause
  exit /b 1
)
if exist ".update.lock" (
  echo Update is in progress or interrupted. See README.txt before restarting.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import yt_dlp, imageio_ffmpeg, yt_dlp_ejs" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -U "yt-dlp[default]" imageio-ffmpeg
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" server.py --check-runtime
if not errorlevel 1 goto run
echo.
echo A supported JS runtime is required: Deno 2.3+ or Node.js 22+.
echo Install Deno with: winget install --id DenoLand.Deno --exact
echo Or install the latest Node.js LTS from https://nodejs.org/
echo After installation, close and reopen START.bat.
pause
exit /b 1
:run
".venv\Scripts\python.exe" server.py
pause
exit /b
:fail
echo Setup failed. Install Python 3.10+ and check your internet connection.
pause
exit /b 1
