@echo off
chcp 65001 >nul
echo Bseorogue 12-10: redo skin renders for Jackie, Aya, Fiora (weapon folder fix) and LiDailin S005 (import fix), then pack again
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\skins-1210.ps1" -Redo -Only Jackie,Aya,Fiora,LiDailin
echo.
echo Done. Claude will pick up E:\er-render\pack-skins.zip
pause
