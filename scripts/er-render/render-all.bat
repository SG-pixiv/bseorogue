@echo off
chcp 65001 >nul
echo Bseorogue: all characters: render only again (uses models already exported)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-all.ps1" -RenderOnly
echo.
echo Done. Summary: E:\er-render\all-result.tsv
pause
