@echo off
chcp 65001 >nul
echo Bseorogue: Jackie back + Aya front render (facing each other), 5-10 min
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\face-1203.ps1"
echo.
echo Done. Results: E:\er-render\preview-1203
