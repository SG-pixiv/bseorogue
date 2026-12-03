@echo off
chcp 65001 >nul
echo Bseorogue: map backgrounds with building colors - export island areas, take building textures, render 21 areas (40-60 min).
echo If a character render (fix-1202 etc.) is running, this waits until it finishes. Keep this window open.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\map-export.ps1"
echo.
echo Done. Results: E:\er-render\maps\render (maps\render.zip). Tell Claude: map render done
pause
