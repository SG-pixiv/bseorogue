@echo off
chcp 65001 >nul
echo Bseorogue: map backgrounds - render only (uses maps\glb already exported). Loads nearby groups per area.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\map-export.ps1" -RenderOnly
echo.
echo Done. Results: E:\er-render\maps\render
pause
