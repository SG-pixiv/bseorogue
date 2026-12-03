@echo off
chcp 65001 >nul
echo Bseorogue 12-04: check arm twist bones in all rendered models (1 minute, read only)
"E:\Program Files\Brender\blender.exe" -b --factory-startup --python "%~dp0scripts\twistcheck.py" -- "E:\er-render"
echo Done: E:\er-render\twistcheck.tsv
timeout /t 5
