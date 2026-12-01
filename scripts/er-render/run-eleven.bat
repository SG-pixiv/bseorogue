@echo off
chcp 65001 >nul
echo Bseorogue: Eleven model export + render (10-20 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-character.ps1" -Name Eleven
echo.
echo Done. Results: E:\er-render\eleven
pause
