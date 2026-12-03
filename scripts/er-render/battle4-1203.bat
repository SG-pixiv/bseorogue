@echo off
chcp 65001 >nul
echo Bseorogue: battle backgrounds again for Harbor and Warehouse (about 5 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\battle4-1203.ps1"
echo.
echo Done. Results: E:\er-render\maps\battle2
pause
