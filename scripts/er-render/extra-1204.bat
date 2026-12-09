@echo off
chcp 65001 >nul
echo Bseorogue: export bosses, wild animals, Lumi robot, Coraline mirror (5-15 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\extra-1204.ps1"
echo.
echo Done. Results: E:\er-render\bosses
