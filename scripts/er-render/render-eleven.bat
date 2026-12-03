@echo off
chcp 65001 >nul
echo Bseorogue: Eleven render only (2-5 min, uses the models already exported)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-character.ps1" -Name Eleven -RenderOnly
echo.
echo Done. Results: E:\er-render\eleven\render
pause
