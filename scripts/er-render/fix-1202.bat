@echo off
chcp 65001 >nul
echo Bseorogue 12-02 night: map material check (5 min), Coraline and Craver from scratch, re-render 25 characters, pack (about 1.5 hours).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\fix-1202.ps1"
echo.
echo Done. Tell Claude: fix-1202 done
pause
