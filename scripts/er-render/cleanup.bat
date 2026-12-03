@echo off
chcp 65001 >nul
echo Bseorogue: clean up files that are no longer needed (shows the list first, deletes only after you press y).
echo If a render is running, this waits until it finishes. Keep this window open.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\cleanup.ps1"
echo.
pause
