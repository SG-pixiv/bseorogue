@echo off
chcp 65001 >nul
echo Bseorogue 12-04: render all 91 again with the pose fixes, then pack (about 2 hours, models stay)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\pose-1204.ps1"
echo.
echo Done. E:\er-render\pack.zip  (log: all-result.tsv, pack-log.txt)
pause
