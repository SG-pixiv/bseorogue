# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 서로 마주 보게 고친 렌더 견본 (render_er.py 앞모습 35° · 뒷모습 -145°)
# 재키 뒷모습 · 아야 앞모습만 다시 렌더해서 E:\er-render\preview-1203\<이름>\ 에 둬요 (게임 그림 폴더는 안 건드려요)
# face-1203.bat 더블클릭 → 진행 E:\er-render\face-1203.txt, 끝나면 face-1203-done.txt

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "face-1203.txt"
$done = Join-Path $Root "face-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8

function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$py = Join-Path $Root "scripts\render_er.py"
$jobs = @(
    @("jackie", "Jackie", "Axe", "back"),
    @("aya", "Aya", "Snipe", "front")
)
foreach ($j in $jobs) {
    $dir = Join-Path $Root ($j[0] + "\export\Animator")
    $out = Join-Path $Root ("preview-1203\" + $j[0])
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    Say ("{0} {1} 렌더 시작" -f $j[1], $j[3])
    $t0 = Get-Date
    $bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--model-dir", "`"$dir`"", "--name", $j[1], "--skin", "S000",
        "--weapon", $j[2], "--views", $j[3], "--out", "`"$out`"", "--engine", "EEVEE")
    $p = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $out "blender.txt") -RedirectStandardError (Join-Path $out "blender.err.txt")
    $n = @(Get-ChildItem -Path $out -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count
    Say ("{0} 끝 (코드 {1}, {2:N1}분, 그림 {3}장)" -f $j[1], $p.ExitCode, ((Get-Date) - $t0).TotalMinutes, $n)
}
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say "끝 — Claude 가 결과를 가져가요"
