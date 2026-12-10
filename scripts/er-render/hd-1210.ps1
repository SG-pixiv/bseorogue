# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10 선명한 그림 묶기 (hd-1210.bat)
#  SG 19:53 "설정에 화질 높이는 거 낮추는 거 설정하고 선명하게 하자"
#  다시 렌더하지 않아요: 있는 렌더(1024px)를 칸 1 = 6픽셀로 다시 묶기만 (지금 게임 그림은 3픽셀)
#  0) final3-1210 이 돌고 있으면 끝날 때까지 기다려요 (그게 고친 렌더를 만들어요)
#  1) 기본 · 보스 · 동물 (E:\er-render\<이름>\render)       → pack-hd-base-01.zip …
#  2) 스킨 진화 (E:\er-render\skins\<이름>_s1 · _s2\render)  → pack-hd-skins-01.zip …
#     한 장 4096 에 안 들어가는 묶음은 그 묶음만 조금 덜 선명하게 (--fit), 여러 개 동시에 (--jobs)
#     zip 은 300MB 안쪽으로 나눠요 (Claude 가 가져갈 수 있는 크기)
#  컴퓨터가 느려지지 않게 우선순위를 낮춰서 돌아요 (게임 해도 돼요)
#  진행 E:\er-render\hd-1210.txt · 끝 E:\er-render\hd-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [double]$K = 6,
    [int]$Quality = 75
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "hd-1210.txt"
$done = Join-Path $Root "hd-1210-done.txt"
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
try { [System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal" } catch { }
$t0 = Get-Date
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

# ---------------------------------------------------------------- 0) final3 기다리기
$f3log = Join-Path $Root "final3-1210.txt"
$f3done = Join-Path $Root "final3-1210-done.txt"
if ((Test-Path $f3log) -and -not (Test-Path $f3done)) {
    Say "final3-1210 (스킬 동작 · 스킨 다시 렌더) 이 끝나기를 기다려요. 이 창은 그대로 두면 돼요"
    $last = Get-Date
    while (-not (Test-Path $f3done)) {
        Start-Sleep -Seconds 60
        if (((Get-Date) - $last).TotalMinutes -ge 10) {
            $tail = (Get-Content -Path $f3log -Tail 1 -Encoding UTF8)
            Say "  기다리는 중 — final3: $tail"
            $last = Get-Date
        }
    }
    Say "final3-1210 끝 → 선명한 그림 묶기 시작"
}

# ---------------------------------------------------------------- 파이썬 (pack-render.ps1 과 같은 순서)
$candidates = @("E:\AI\ComfyUI_windows_portable\python_embeded\python.exe", "py -3", "python", "python3")
$py = $null
foreach ($c in $candidates) {
    $parts = @($c -split " ")
    $exe = $parts[0]
    if ($exe -like "*:\*" -and -not (Test-Path $exe)) { continue }
    if ($exe -notlike "*:\*" -and -not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $rest = @($parts | Select-Object -Skip 1)
    $check = & $exe @rest -c "import numpy; from PIL import features; print('ok' if features.check('webp') else 'no-webp')" 2>$null
    if ("$check".Trim() -eq "ok") { $py = $parts; break }
}
if (-not $py) { Say "Pillow(WebP) · numpy 가 있는 파이썬을 못 찾았어요"; Finish "no-python" }
$script = Join-Path $scripts "pack_render.py"
if (-not (Test-Path $script)) { Say "없음: $script"; Finish "no-script" }
$jobs = [Math]::Max(2, [Math]::Min(6, [Math]::Floor([Environment]::ProcessorCount / 2)))
Say ("파이썬: {0} · 동시에 {1}개 · k={2} · 품질 {3}" -f ($py -join " "), $jobs, $K, $Quality)

function Pack($src, $name) {
    $out = Join-Path $Root $name
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $script, $src, $out, "--k", "$K", "--quality", "$Quality", "--fit",
        "--jobs", "$jobs", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
    $t = Get-Date
    & $exe @rest @a 2>&1 | ForEach-Object {
        $line = "$_"
        Write-Host $line
        Add-Content -Path $log -Value $line -Encoding UTF8
    }
    Say ("{0} 끝 ({1:N0}분)" -f $name, ((Get-Date) - $t).TotalMinutes)
}

# ---------------------------------------------------------------- 1) 기본 · 2) 스킨
Say "1/2 기본 · 보스 · 동물"
Pack $Root "pack-hd-base"
Say "2/2 스킨 진화"
Pack (Join-Path $Root "skins") "pack-hd-skins"

$zips = @(Get-ChildItem -Path $Root -Filter "pack-hd-*.zip" | Sort-Object Name)
if ($zips.Count -eq 0) { Say "나온 zip 이 없어요"; Finish "empty" }
foreach ($z in $zips) { Say ("  {0} {1:N1}MB" -f $z.Name, ($z.Length / 1MB)) }
$total = ($zips | Measure-Object -Property Length -Sum).Sum / 1MB
Say ("끝 ({0:N0}분): zip {1}개 · 모두 {2:N0}MB — Claude 가 가져가요" -f ((Get-Date) - $t0).TotalMinutes, $zips.Count, $total)
Finish "ok"
