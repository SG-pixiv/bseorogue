@echo off
chcp 65001 >nul
echo Bseorogue: check only (1 min). Results: E:\er-render\check.txt
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-character.ps1" -CheckOnly
echo.
pause
