@echo off
chcp 65001 >nul
echo Bseorogue: Mirka render again, then battle backgrounds (separate window, 40-60 min) and packing the renders (15 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\next-1203.ps1"
echo.
echo Packing done: E:\er-render\pack.zip  (battle backgrounds keep going in the other window: E:\er-render\maps\battle2)
pause
