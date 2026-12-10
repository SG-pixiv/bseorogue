# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-11 샬럿 다시 묶기 (repack-1211.bat): arm2-1211 렌더(fix1211\arm2) 중 샬럿 기본 · 스킨 2개만
#  샬럿은 후광 때문에 화면을 1.15배 넓혀 찍었어요 → pack_render.py 가 그만큼 크게 묶어 몸 크기를 다른 실험체와 같게 (frame_scale)
#  → pack-arm2c-n-01.zip (보통) · pack-arm2c-hd-01.zip (선명). 렌더는 다시 안 해요 (3분쯤)
#  진행 E:\er-render\repack-1211.txt · 끝 E:\er-render\repack-1211-done.txt
param(
    [string]$Root = "E:\er-render"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "repack-1211.txt"
$done = Join-Path $Root "repack-1211-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path $done -Value ("{0} {1}" -f $state, (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    exit 0
}
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$t0 = Get-Date
$src = Join-Path $Root "fix1211\arm2"
if (-not (Test-Path (Join-Path $src "charlotte\render\frames.json"))) { Say "fix1211\arm2\charlotte 렌더가 없어요"; Finish "no-render" }
Say "샬럿 다시 묶기 (화면 1.15배 만큼 크게)"
# 파이썬 (pack-render.ps1 과 같은 순서)
$py = $null
foreach ($c in @("E:\AI\ComfyUI_windows_portable\python_embeded\python.exe", "py -3", "python", "python3")) {
    $parts = @($c -split " ")
    $exe = $parts[0]
    if ($exe -like "*:\*" -and -not (Test-Path $exe)) { continue }
    if ($exe -notlike "*:\*" -and -not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $rest = @($parts | Select-Object -Skip 1)
    $check = & $exe @rest -c "import numpy; from PIL import features; print('ok' if features.check('webp') else 'no-webp')" 2>$null
    if ("$check".Trim() -eq "ok") { $py = $parts; break }
}
if (-not $py) { Say "파이썬을 못 찾았어요"; Finish "no-python" }
$pack = Join-Path $scripts "pack_render.py"
$jobs = [Math]::Max(2, [Math]::Min(6, [Math]::Floor([Environment]::ProcessorCount / 2)))
foreach ($spec in @(@("pack-arm2c-n", "3", "pack-arm2c-n"), @("pack-arm2c-hd", "6", "pack-arm2c-hd"))) {
    $name, $k, $zipName = $spec
    $o = Join-Path $Root $name
    Remove-Item -Recurse -Force -Path $o -ErrorAction SilentlyContinue
    Get-ChildItem -Path $Root -Filter "$zipName-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $src, $o, "--only", "charlotte,charlotte_s1,charlotte_s2", "--k", $k, "--quality", "75", "--jobs", "$jobs", "--no-preview", "--zip", (Join-Path $Root $zipName), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "   묶기 k=$k → $zipName"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
$zips = @(Get-ChildItem -Path $Root -Filter "pack-arm2c-*.zip" | Sort-Object Name)
foreach ($z in $zips) { Say ("  {0} {1:N1}MB" -f $z.Name, ($z.Length / 1MB)) }
Say ("끝 ({0:N1}분) — Claude 가 pack-arm2c-*.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes)
Finish "ok"
