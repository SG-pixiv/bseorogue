@echo off
chcp 65001 >nul
echo Bseorogue: wild dog, Gamma, Coraline mirror render + pack (5-10 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\extra3-1204.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack.zip
