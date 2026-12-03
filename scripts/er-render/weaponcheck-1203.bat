@echo off
chcp 65001 >nul
echo Bseorogue: weapon check renders (14 characters, about 15 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\weaponcheck-1203.ps1"
echo.
echo Done. Results: E:\er-render\preview-1203w
