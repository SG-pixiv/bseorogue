@echo off
chcp 65001 >nul
echo Bseorogue: map check - lists what is inside data.unity3d (names only, 20-40 min).
echo If the 91-character render is running, this waits until it finishes. Keep this window open.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\map-check.ps1"
echo.
echo Done. Results: E:\er-render\maps
pause
