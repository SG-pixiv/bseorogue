@echo off
chcp 65001 >nul
echo Bseorogue 12-10: sharper render sheets (k=6). Waits for final3-1210 first, then ~1 h. You can keep playing.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\hd-1210.ps1"
echo.
echo Done. Claude will pick up pack-hd-base-*.zip and pack-hd-skins-*.zip
pause
