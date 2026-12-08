@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" update_helper.py --configure
) else (
  py -3 update_helper.py --configure
)
pause
