@echo off
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run START.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -U "yt-dlp[default]" imageio-ffmpeg
pause
