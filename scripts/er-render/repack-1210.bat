@echo off
chcp 65001 >nul
echo Bseorogue: re-pack all renders (grounded feet + soft shadow, 10-20 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\repack-1210.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack.zip
