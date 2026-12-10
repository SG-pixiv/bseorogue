@echo off
chcp 65001 >nul
echo Bseorogue 12-10: pick stills (91) + projectiles (~45 min), then skill motions + skin props (~2 h)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\pick-1210.ps1"
echo.
echo Done. Claude will pick up pack-pick.zip, pack-fix1210b.zip, pack-fix1210t.zip
pause
