@echo off
chcp 65001 >nul
echo Bseorogue: battle backgrounds again for GasStation, FireStation, Factory, Harbor, Warehouse (waits for battle2 to finish, then about 15 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\battle3-1203.ps1"
echo.
echo Done. Results: E:\er-render\maps\battle2
pause
