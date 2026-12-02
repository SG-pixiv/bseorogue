@echo off
chcp 65001 >nul
echo Bseorogue: redo - 8 failed characters (export + render), then re-render characters whose weapon or idle changed (30-40 min)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-all.ps1" -Redo -Only Silvia,Barbara,Sua,Isaac,DebiMarlene,Arda,Charlotte,Garnet
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-all.ps1" -RenderOnly -Only Jackie,Aya,Fiora,Magnus,Nadine,Isol,Yuki,Sua,Jan,Camilo,Johann,Lenox,Alex,Rio,Haze,Hisui,Lyanh,Chloe,Niah,Coraline,Seres
echo.
echo Done. Summary: E:\er-render\all-result.tsv
pause
