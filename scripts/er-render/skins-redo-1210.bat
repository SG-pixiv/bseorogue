@echo off
chcp 65001 >nul
echo Bseorogue 12-10: fix skin renders (redo 4 characters, repack all, re-render too-big ones) - about 1 hour
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\skins-fix-1210.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack-skins.zip
pause
