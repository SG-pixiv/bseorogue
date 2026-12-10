@echo off
chcp 65001 >nul
echo Bseorogue 12-10 final: Isaac/Xuelin weapons + skin prop fixes, about 1 hour (can run together with skins-redo-1210)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\final-1210.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack-fix1210.zip and pack-fix1210s.zip
pause
