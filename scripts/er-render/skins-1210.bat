@echo off
chcp 65001 >nul
echo Bseorogue 12-10: skin evolution renders (91 characters x 2 skins, 4-6 hours, resumes where it stopped)
echo To stop after the current character: create E:\er-render\stop.txt (or close this window)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\skins-1210.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack-skins.zip
pause
