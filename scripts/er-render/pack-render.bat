@echo off
chcp 65001 >nul
echo Bseorogue: pack rendered frames into game sprite sheets (WebP + JSON). About 10-20 minutes for 89.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\pack-render.ps1" %*
echo.
echo Done. Results: E:\er-render\pack  and  E:\er-render\pack.zip
pause
