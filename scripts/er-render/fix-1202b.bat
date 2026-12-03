@echo off
chcp 65001 >nul
echo Bseorogue 12-02 night part 2: re-render Xuelin and Mirka, pack 6, then map areas with building colors (about 1 hour).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\fix-1202b.ps1"
echo.
echo Done. Tell Claude: fix-1202b done
pause
