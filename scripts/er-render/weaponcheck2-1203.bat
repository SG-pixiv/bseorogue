@echo off
chcp 65001 >nul
echo Bseorogue: weapon check renders 2 (19 characters, about 20 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\weaponcheck2-1203.ps1"
echo.
echo Done. Results: E:\er-render\preview-1203w2
