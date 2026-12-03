# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: E:\er-render 안의 필요 없는 파일 정리. 렌더 결과 · 꺼낸 모델(.glb) · 맵 .glb · 도구 · 기록은 안 지워요.
#
#   cleanup.bat 더블클릭. 렌더(run-all · redo · map-export)가 돌고 있으면 끝날 때까지 기다려요.
#   먼저 지울 것과 크기를 보여 주고, y 를 눌러야 지워요. 기록: E:\er-render\cleanup.txt
#
# 지우는 것 (다시 만들 수 있거나 다시 안 쓰는 것)
#   <실험체>\export\Animator\*_raw\   동작 원본 덤프 (휴머노이드 확인용, 91명 모두 뼈 방식이라 안 씀)
#   <실험체>\names.tsv                 게임 이름 목록 (모두 같은 내용 → 하나만 E:\er-render\names-13.0.0.tsv 로 남김)
#   tmp\ 안                            블렌더 · AnimeStudio 임시 파일
#   tools\AnimeStudio-map\             맵 스크립트가 쓸 때마다 다시 복사하는 사본
#   maps\export\                       빈 내보내기 폴더
#   maps\names-all.tsv                 names-all.zip 이 같은 내용

param([string]$Root = "E:\er-render", [switch]$Yes)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "cleanup.txt"
function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 렌더가 돌고 있으면 기다리기
$said = $false
while ($true) {
    $busy = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
            ($_.Name -match "^(powershell|pwsh)\.exe$" -and $_.CommandLine -match "run-all\.ps1|run-character\.ps1|map-export\.ps1|map-check\.ps1") -or
            ($_.Name -eq "blender.exe" -and $_.CommandLine -match "render_er\.py|render_map\.py") -or
            ($_.Name -eq "AnimeStudio.CLI.exe") })
    if ($busy.Count -eq 0) { break }
    if (-not $said) { Say "렌더가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
    Start-Sleep -Seconds 60
}

$targets = @()
function Add-Target($path, $why) {
    if (-not (Test-Path $path)) { return }
    $item = Get-Item $path -Force
    $size = if ($item.PSIsContainer) {
        (Get-ChildItem -Path $path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    } else { $item.Length }
    $script:targets += [pscustomobject]@{ Path = $path; Why = $why; Size = [double]$size }
}

$chars = @(Get-ChildItem -Path $Root -Directory | Where-Object { Test-Path (Join-Path $_.FullName "export") })
$keepNames = Join-Path $Root "names-13.0.0.tsv"
foreach ($c in $chars) {
    Get-ChildItem -Path (Join-Path $c.FullName "export\Animator") -Directory -Filter "*_raw" -ErrorAction SilentlyContinue |
        ForEach-Object { Add-Target $_.FullName "동작 원본 덤프" }
    $n = Join-Path $c.FullName "names.tsv"
    if (Test-Path $n) { Add-Target $n "이름 목록 사본" }
}
Get-ChildItem -Path (Join-Path $Root "tmp") -Force -ErrorAction SilentlyContinue | ForEach-Object { Add-Target $_.FullName "임시 파일" }
Add-Target (Join-Path $Root "tools\AnimeStudio-map") "맵 도구 사본"
Add-Target (Join-Path $Root "maps\export") "빈 내보내기 폴더"
if (Test-Path (Join-Path $Root "maps\names-all.zip")) { Add-Target (Join-Path $Root "maps\names-all.tsv") "zip 과 같은 내용" }

if ($targets.Count -eq 0) { Say "지울 것이 없어요"; exit 0 }
$total = ($targets | Measure-Object Size -Sum).Sum
$targets | Group-Object Why | ForEach-Object {
    Say ("{0}: {1}개, {2:N1} GB" -f $_.Name, $_.Count, (($_.Group | Measure-Object Size -Sum).Sum / 1GB))
}
Say ("합계 {0}개, {1:N1} GB" -f $targets.Count, ($total / 1GB))
if (-not $Yes) {
    $answer = Read-Host "지울까요? (y 를 누르고 Enter)"
    if ($answer -ne "y") { Say "안 지웠어요"; exit 0 }
}

# 이름 목록은 하나만 남겨요
if (-not (Test-Path $keepNames)) {
    $first = $targets | Where-Object { $_.Why -eq "이름 목록 사본" } | Select-Object -First 1
    if ($first) { Copy-Item -Path $first.Path -Destination $keepNames; Say "이름 목록 하나 남김: $keepNames" }
}
$freed = 0
$failed = 0
foreach ($t in $targets) {
    try {
        Remove-Item -Recurse -Force -Path $t.Path -ErrorAction Stop
        $freed += $t.Size
    } catch {
        $failed++
        Say "못 지움: $($t.Path) ($($_.Exception.Message))"
    }
}
$drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
Say ("지움: {0:N1} GB (못 지운 것 {1}개). {2} 드라이브 남은 공간: {3:N1} GB" -f ($freed / 1GB), $failed, $Root.Substring(0, 1), $(if ($drive) { $drive.Free / 1GB } else { 0 }))
