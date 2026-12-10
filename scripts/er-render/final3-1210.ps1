# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10 마지막 렌더 (pick-1210.ps1 이 끝에 불러요 · 따로 켜도 돼요)
#  1) 스킬 동작 고침 12명 기본 렌더 다시 — 나뉜 스킬(_start · _loop · _end)을 이어서 한 동작으로, 바바라 R(끝의 _R 은 오른손)
#     (er_actions.expand_parts · render_er.action_segments, SG "각 스킬 모션 확실히 갖고 왔는지 검수")
#  2) 스킨 진화 다시: 로비 소품 2차(매그너스 · 리 다이린 · 로지 · 프리야 · 츠바메 · 엠마 · 헤이즈 · 비앙카) + 위 12명 스킨
#  3) 묶기(렌더 폴더 복사 뒤 전체): 기본 → pack-fix1210b.zip, 스킨 → pack-fix1210t.zip
#  진행 E:\er-render\final3-1210.txt · 끝 E:\er-render\final3-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "final3-1210.txt"
$done = Join-Path $Root "final3-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
$runner = Join-Path $scripts "run-character.ps1"
$motion = @("Barbara", "Cathy", "Daniel", "Eva", "Hyunwoo", "Jackie", "Jan", "Johann", "Leon", "Magnus", "Markus", "Tia")
$propFix = @("Magnus", "LiDailin", "Rozzi", "Priya", "Tsubame", "Emma", "Haze", "Bianca")

# ---------------------------------------------------------------- 1) 기본 렌더 (스킬 동작)
$chars = @(Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Name = $c[1]; Ko = $c[2]; Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" }); Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" }) }
    } | Where-Object { $motion -contains $_.Name })
Say ("1/3 스킬 동작 고친 기본 렌더: {0}명" -f $chars.Count)
$i = 0
foreach ($r in $chars) {
    $i++
    $s = Get-Date
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-RenderOnly", "-Engine", $Engine)
    if ($r.Model) { $argList += @("-Model", $r.Model) }
    if ($r.Weapon) { $argList += @("-Weapon", $r.Weapon) }
    & powershell @argList | Out-Null
    $st = Join-Path (Join-Path $Root $r.Name.ToLower()) "done.txt"
    $state = if (Test-Path $st) { (Get-Content $st -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    $act = Join-Path (Join-Path (Join-Path $Root $r.Name.ToLower()) "render") "actions.txt"
    $picks = if (Test-Path $act) { (Get-Content $act -Encoding UTF8 | Where-Object { $_ -match "^pick\t(q|w|e|r)\t" } | ForEach-Object { ($_ -split "`t")[1] + "=" + ($_ -split "`t")[2] }) -join " " } else { "" }
    Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분) {6}" -f $i, $chars.Count, $r.Name, $r.Ko, $state, ((Get-Date) - $s).TotalMinutes, $picks)
}

# ---------------------------------------------------------------- 2) 스킨 진화
$want = @($propFix + $motion | Select-Object -Unique)
$rows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
    } | Where-Object { $want -contains $_.Name })
Say ("2/3 스킨 진화 다시: {0}명" -f $rows.Count)
$i = 0
foreach ($r in $rows) {
    $i++
    $s = Get-Date
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-Skins", ("{0},{1}" -f $r.S1, $r.S2), "-Engine", $Engine)
    if ($r.Model) { $argList += @("-Model", $r.Model) }
    if ($r.Weapon) { $argList += @("-Weapon", $r.Weapon) }
    & powershell @argList | Out-Null
    $st = Join-Path (Join-Path (Join-Path $Root "skins") $r.Name.ToLower()) "done.txt"
    $state = if (Test-Path $st) { (Get-Content $st -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분)" -f $i, $rows.Count, $r.Name, $r.Ko, $state, ((Get-Date) - $s).TotalMinutes)
}

# ---------------------------------------------------------------- 3) 묶기 (렌더 폴더 복사 뒤 전체 — pack-render -Only 는 안 써요)
function Copy-Render($from, $to) {
    $r = Join-Path $from "render"
    if (-not (Test-Path (Join-Path $r "frames.json"))) { return $false }
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    Copy-Item -Recurse -Force -Path $r -Destination $to
    Remove-Item -Force -Path (Join-Path (Join-Path $to "render") "_model.glb") -ErrorAction SilentlyContinue
    return $true
}
$fixBase = Join-Path $Root "fix1210\base3"
$fixSkins = Join-Path $Root "fix1210\skins3"
Remove-Item -Recurse -Force -Path $fixBase, $fixSkins -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $fixBase, $fixSkins | Out-Null
foreach ($r in $chars) { $n = $r.Name.ToLower(); [void](Copy-Render (Join-Path $Root $n) (Join-Path $fixBase $n)) }
$copied = @()
foreach ($r in $rows) {
    foreach ($st in 1, 2) {
        $d = "{0}_s{1}" -f $r.Name.ToLower(), $st
        if (Copy-Render (Join-Path (Join-Path $Root "skins") $d) (Join-Path $fixSkins $d)) { $copied += $d }
    }
}
Say ("3/3 묶기: 기본 {0}명 · 스킨 {1}칸" -f $chars.Count, $copied.Count)
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src $fixBase -Name "pack-fix1210b"
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src $fixSkins -Name "pack-fix1210t"
$a = if (Test-Path (Join-Path $Root "pack-fix1210b-done.txt")) { (Get-Content (Join-Path $Root "pack-fix1210b-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
$b = if (Test-Path (Join-Path $Root "pack-fix1210t-done.txt")) { (Get-Content (Join-Path $Root "pack-fix1210t-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
Say ("끝 ({0:N0}분): 기본 묶기 {1} · 스킨 묶기 {2} — Claude 가 pack-fix1210b.zip · pack-fix1210t.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes, $a, $b)
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
