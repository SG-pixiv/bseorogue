@echo off
chcp 65001 >nul
echo Bseorogue: animals 6 + Gamma re-render (fix) + pack (10-15 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\extra4-1204.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack.zip
