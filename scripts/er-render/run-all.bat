@echo off
chcp 65001 >nul
echo Bseorogue: all 91 characters: export + render (4-5 hours, resumes where it stopped)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-all.ps1"
echo.
echo Done. Summary: E:\er-render\all-result.tsv
pause
