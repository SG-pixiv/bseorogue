@echo off
chcp 65001 >nul
echo Bseorogue: export more common weapons (about 3 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\weapon2-1203.ps1"
echo.
echo Done. Results: E:\er-render\weapons\glb
