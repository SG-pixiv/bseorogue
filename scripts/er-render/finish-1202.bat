@echo off
chcp 65001 >nul
echo Bseorogue 12-02 wrap-up: waits for the running render, re-renders Abigail and Tsubame, re-renders map backgrounds, then cleanup (asks y).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\finish-1202.ps1"
echo.
pause
