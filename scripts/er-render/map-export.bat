@echo off
chcp 65001 >nul
echo Bseorogue: map backgrounds - export island areas and render 21 areas (40-60 min).
echo If a character render is running, this waits until it finishes. Keep this window open.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\map-export.ps1"
echo.
echo Done. Results: E:\er-render\maps\render
pause
