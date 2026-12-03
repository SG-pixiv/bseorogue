@echo off
chcp 65001 >nul
echo Bseorogue 12-04: render Bernice again (E skill), then pack (about 3 minutes)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\fix3-1204.ps1"
echo.
echo Done. E:\er-render\pack.zip
timeout /t 10
