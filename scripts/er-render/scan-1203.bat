@echo off
chcp 65001 >nul
echo Bseorogue: list model files (about 1 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\scan-1203.ps1"
echo.
echo Done. Result: E:\er-render\scan-1203.txt
