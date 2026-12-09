@echo off
chcp 65001 >nul
echo Bseorogue: export bosses and wild animals from the game file (10-20 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\extra2-1204.ps1"
echo.
echo Done. Results: E:\er-render\bosses\shared
