@echo off
chcp 65001 >nul
echo Bseorogue: battle backgrounds (Alley, 4 directions), a few minutes
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\battle-1203.ps1"
echo.
echo Done. Results: E:\er-render\maps\battle
