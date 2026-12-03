@echo off
chcp 65001 >nul
echo Bseorogue 12-04: render 17 characters again (arm twist bones, Nicky hair, Magnus hammer), then pack (about 30 minutes)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\fix2-1204.ps1"
echo.
echo Done. E:\er-render\pack.zip
pause
