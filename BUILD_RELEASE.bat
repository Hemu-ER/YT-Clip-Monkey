@echo off
setlocal
cd /d "%~dp0"
set /p "REPO=GitHub owner/repo (blank for local-only): "
set /p "GF=Greasy Fork script page URL (optional): "
py -3 build_release.py --repo "%REPO%" --greasyfork "%GF%"
pause
