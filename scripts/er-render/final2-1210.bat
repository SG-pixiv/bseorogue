@echo off
chcp 65001 >nul
echo Bseorogue 12-10 final 2: 5 more skin prop fixes (waits for final-1210 first), about 30 min after it
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\final2-1210.ps1"
echo.
echo Done. Claude will pick up E:\er-render\pack-fix1210t.zip
pause
