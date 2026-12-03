@echo off
chcp 65001 >nul
echo Bseorogue: battle backgrounds for 21 areas (40-60 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\battle2-1203.ps1"
echo.
echo Done. Results: E:\er-render\maps\battle2
