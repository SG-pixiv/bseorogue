@echo off
chcp 65001 >nul
echo Bseorogue: export Justyna crossbows and Hisui swords (about 2 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\extra-1203.ps1"
echo.
echo Done. Results: E:\er-render\weapons\dedicated
