@echo off
chcp 65001 >nul
echo Bseorogue: check renders 3 (Justyna, Mai, Chloe, Fenrir, Niah, Hisui x3, about 10 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\weaponcheck3-1203.ps1"
echo.
echo Done. Results: E:\er-render\preview-1203w3
