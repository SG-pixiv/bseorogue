@echo off
chcp 65001 >nul
echo Bseorogue: render again characters 1-54 with the 19:30 fixes (about 1 hour, models stay)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\fix-1203.ps1"
echo.
echo Done. Summary: E:\er-render\all-result.tsv (91: all-result-91.tsv)
pause
