# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 발 기준점 고치기 (anchor-1217.bat) — 렌더는 그대로, 다시 묶기만 (Blender 안 씀)
#  SG 15:59 "렌더 제대로 땅에붙어있는지 확인": 게임 화면 검수(ground_check · 매그너스)에서 매그너스가 발판 옆에 서 있었어요.
#  땅에 닿은 망치 머리도 '발'로 잡혀서 기준점 · 그림자가 발과 망치 사이로 갔어요 → pack_render.py ANCHOR_DROP 으로
#  그 쪽 끝 덩어리(무기 · 소품)를 빼고 다시 묶어요: 매그너스(기본 · 진화1) · 다르코(지팡이, 기본 · 진화1 · 2) ·
#  츠바메 진화2 뒤(수박) · 니키 진화2 앞(인형) · 알론소 진화1 앞(건틀릿) · 일레븐 진화2 뒤(셀카봉) · 아델라 진화2 앞(방망이)
#  진행 E:\er-render\anchor-1217.txt · 끝 anchor-1217-done.txt · 결과 pack-an-*.zip
param([string]$Root = "E:\er-render")
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "anchor-1217.txt"
Set-Content -Path $log -Value "" -Encoding UTF8
Remove-Item -Path (Join-Path $Root "anchor-1217-done.txt") -ErrorAction SilentlyContinue
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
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
if (-not $py) { Say "numpy · Pillow(webp) 있는 파이썬을 못 찾았어요"; exit 1 }
$pack = Join-Path $scripts "pack_render.py"
$work = Join-Path $Root "anchor1217"
Remove-Item -Recurse -Force -Path $work -ErrorAction SilentlyContinue
$jobs = @(
    @("base", $Root, "magnus,darko"),
    @("skin", (Join-Path $Root "skins"), "magnus_s1,darko_s1,darko_s2,tsubame_s2,nicky_s2,alonso_s1,eleven_s2,adela_s2")
)
foreach ($j in $jobs) {
    $tag, $src, $only = $j
    foreach ($spec in @(@("n", "3"), @("hd", "6"))) {
        $q, $k = $spec
        $name = "pack-an-$tag-$q"
        Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
        $exe = $py[0]
        $rest = @($py | Select-Object -Skip 1)
        $a = @("-X", "utf8", "-I", "-B", $pack, $src, (Join-Path $work $name), "--only", $only, "--k", $k, "--quality", "75", "--jobs", "3", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
        if ($k -ne "3") { $a += "--fit" }
        Say "묶기 $tag k=$k → $name"
        & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
    }
}
Say ("끝 ({0:N0}분)" -f ((Get-Date) - $t0).TotalMinutes)
Set-Content -Path (Join-Path $Root "anchor-1217-done.txt") -Value "ok" -Encoding UTF8
