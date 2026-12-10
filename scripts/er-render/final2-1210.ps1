# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10 마무리 2 (final2-1210.bat): 전체 스킨 견본에서 더 찾은 로비 소품 (render_er.SKIN_HIDE_PARTS 2차)
#  매그너스 진화2 컨테이너 · 리 다이린 진화2 호박 시종 · 쇠공 · 로지 진화1 탁자 · 프리야 진화2 꽃 · 츠바메 동전 · 수박 · 의자 · 엠마 진화1 소품(이름 접두사 없음) · 헤이즈 돈다발 탁자 · 비앙카 유령
#  final-1210 이 끝날 때까지 기다렸다가(같이 켜도 돼요) 그 8명 스킨 진화를 다시 렌더 → 복사해서 묶기 → pack-fix1210t.zip
#  진행 E:\er-render\final2-1210.txt · 끝 E:\er-render\final2-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "final2-1210.txt"
$done = Join-Path $Root "final2-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
$first = Join-Path $Root "final-1210-done.txt"
if (-not (Test-Path $first)) {
    Say "1/3 final-1210 이 끝나길 기다려요 (블렌더 두 개를 같이 안 돌리려고)"
    $w = Get-Date
    while (-not (Test-Path $first) -and ((Get-Date) - $w).TotalMinutes -lt 240) { Start-Sleep -Seconds 30 }
}
$runner = Join-Path $scripts "run-character.ps1"
$want = @("Magnus", "LiDailin", "Rozzi", "Priya", "Tsubame", "Emma", "Haze", "Bianca")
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
    & powershell @argList
    $st = Join-Path (Join-Path (Join-Path $Root "skins") $r.Name.ToLower()) "done.txt"
    $state = if (Test-Path $st) { (Get-Content $st -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분)" -f $i, $rows.Count, $r.Name, $r.Ko, $state, ((Get-Date) - $s).TotalMinutes)
}
$fixSkins = Join-Path $Root "fix1210\skins2"
Remove-Item -Recurse -Force -Path $fixSkins -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $fixSkins | Out-Null
$copied = @()
foreach ($n in @($want | ForEach-Object { $_.ToLower() })) {
    foreach ($st in 1, 2) {
        $d = "{0}_s{1}" -f $n, $st
        $from = Join-Path (Join-Path (Join-Path $Root "skins") $d) "render"
        if (Test-Path (Join-Path $from "frames.json")) {
            $to = Join-Path $fixSkins $d
            New-Item -ItemType Directory -Force -Path $to | Out-Null
            Copy-Item -Recurse -Force -Path $from -Destination $to
            Remove-Item -Force -Path (Join-Path (Join-Path $to "render") "_model.glb") -ErrorAction SilentlyContinue
            $copied += $d
        }
    }
}
Say ("3/3 묶기 {0}칸: {1}" -f $copied.Count, ($copied -join ", "))
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src $fixSkins -Name "pack-fix1210t"
$b = if (Test-Path (Join-Path $Root "pack-fix1210t-done.txt")) { (Get-Content (Join-Path $Root "pack-fix1210t-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
Say ("끝 ({0:N0}분): 묶기 {1} — Claude 가 pack-fix1210t.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes, $b)
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
