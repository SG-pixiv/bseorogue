# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10 마무리 렌더 (final-1210.bat 이 불러요). 지금 도는 skins-redo-1210 과 같이 켜도 돼요
#  1) 아이작 톤파 · 슈린 레이피어 (스킬 무기 WP_<이름>_S00n_SP0n_…) 꺼내기 → weapons\dedicated
#  2) 기본 렌더 다시: 아이작(톤파) · 슈린(레이피어) — 지금은 맨손
#  3) 스킨 진화 다시: 아이작 · 슈린(무기) + 로비 소품이 가리던 9명(하트 · 바바라 · 비앙카 · 아비게일 · 블레어 · 엠마 · 이바 · 일레븐 · 캐시)
#  4) skins-redo-1210 이 끝날 때까지 기다렸다가 묶기: 기본 → pack-fix1210.zip, 스킨 → pack-skins.zip (전부 다시 zip)
#  진행 E:\er-render\final-1210.txt · 끝 E:\er-render\final-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "final-1210.txt"
$done = Join-Path $Root "final-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

# ---------------------------------------------------------------- 1) 스킬 무기 꺼내기
Say "1/4 아이작 톤파 · 슈린 레이피어 꺼내기"
$out = Join-Path $Root "weapons\animated-1210"
$ded = Join-Path $Root "weapons\dedicated"
Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $out, $ded | Out-Null
$cli = Join-Path $Root "tools\AnimeStudio-er\AnimeStudio.CLI.exe"
$unpacked = Join-Path $Game "data.unity3d_unpacked\resources.assets"
$source = if (Test-Path $unpacked) { $unpacked } else { Join-Path $Game "data.unity3d" }
$env:ER_LAZY = "1"
Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_RAW, Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE, Env:ER_DUMP_MATS, Env:ER_FBX -ErrorAction SilentlyContinue
$env:ER_ANIM_NAMES = "(?i)(Isaac|Xuelin)"
$names = "(?i)^(WP_Isaac_S00[0-3]_SP0[12]_Tonfa_[LR](_LOD1)?|WP_Xuelin_S00[0-2]_SP01_Rapier)$"
$blog = Join-Path $Root ("logs\final-1210-weapons-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
$t = Get-Date
$argList = @("`"$source`"", "`"$out`"", "--game", "Normal", "--types", "Animator", "--names", "`"$names`"")
$p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $out -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Say ("   AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t).TotalMinutes)
Remove-Item Env:ER_ANIM_NAMES -ErrorAction SilentlyContinue
$files = @(Get-ChildItem -Path $out -Recurse -File -Filter *.glb -ErrorAction SilentlyContinue)
foreach ($f in $files) {
    Copy-Item -Force -Path $f.FullName -Destination (Join-Path $ded $f.Name)
    Say ("   {0} ({1:N0} KB)" -f $f.Name, ($f.Length / 1KB))
}
if ($files.Count -eq 0) { Say "   무기를 못 꺼냈어요 → 공용 톤파 · 레이피어를 붙여요" }

# ---------------------------------------------------------------- 2) 기본 렌더
$runner = Join-Path $scripts "run-character.ps1"
Say "2/4 기본 렌더 다시: 아이작(톤파) · 슈린(레이피어)"
foreach ($c in @(@("Isaac", "Tonfa"), @("Xuelin", "Rapier"))) {
    $s = Get-Date
    & powershell -NoProfile -ExecutionPolicy Bypass -File $runner -Name $c[0] -Weapon $c[1] -RenderOnly -Engine $Engine
    $st = Join-Path (Join-Path $Root $c[0].ToLower()) "done.txt"
    $state = if (Test-Path $st) { (Get-Content $st -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    Say ("   {0}: {1} ({2:N1}분)" -f $c[0], $state, ((Get-Date) - $s).TotalMinutes)
}

# ---------------------------------------------------------------- 3) 스킨 진화 다시
$want = @("Isaac", "Xuelin", "Hart", "Barbara", "Bianca", "Abigail", "Blair", "Emma", "Eva", "Eleven", "Cathy")
$rows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
    } | Where-Object { $want -contains $_.Name })
Say ("3/4 스킨 진화 다시: {0}명" -f $rows.Count)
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

# ---------------------------------------------------------------- 4) 묶기 (skins-redo-1210 이 pack-skins 를 쓰는 중이면 기다려요)
$redo = Join-Path $Root "skins-redo-1210-done.txt"
if (-not (Test-Path $redo)) {
    Say "4/4 skins-redo-1210 이 끝나길 기다려요 (그쪽도 pack-skins 를 써요)"
    $w = Get-Date
    while (-not (Test-Path $redo) -and ((Get-Date) - $w).TotalMinutes -lt 240) { Start-Sleep -Seconds 30 }
}
Say "4/4 묶기: 기본 → pack-fix1210"
Remove-Item -Recurse -Force -Path (Join-Path $Root "pack-fix1210") -ErrorAction SilentlyContinue
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Name "pack-fix1210" -Only "isaac,xuelin"
$only = (@($rows | ForEach-Object { $n = $_.Name.ToLower(); "${n}_s1"; "${n}_s2" }) -join ",")
Say "4/4 묶기: 스킨 → pack-skins ($only)"
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src (Join-Path $Root "skins") -Name "pack-skins" -Only $only
$a = if (Test-Path (Join-Path $Root "pack-fix1210-done.txt")) { (Get-Content (Join-Path $Root "pack-fix1210-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
$b = if (Test-Path (Join-Path $Root "pack-skins-done.txt")) { (Get-Content (Join-Path $Root "pack-skins-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
Say ("끝 ({0:N0}분): 기본 묶기 {1} · 스킨 묶기 {2} — Claude 가 pack-fix1210.zip · pack-skins.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes, $a, $b)
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
