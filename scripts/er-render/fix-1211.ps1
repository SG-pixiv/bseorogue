# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-11 리 다이린 · 펜리르 다시 렌더 (fix-1211.bat)
#  SG 13:34 "세레스랑 리다이린에 모델링이 오류가있는거같은데" · 13:48 "펜리르도 확인 전체 캐릭터 서잇는자세 검수해"
#  리 다이린 뒷머리 · 리본, 펜리르 코트 자락 · 꼬리를 아래로 늘어뜨려요 (render_er.py DROOP)
#  1) 미리 보기: 2명 서 있기 앞 · 뒤 한 장씩 → fix-preview.zip → Claude 가 보고 E:\er-render\fix-go.txt
#     (render = 전부, retry = 규칙 고친 뒤 미리 보기 다시, skip = 그만)
#  2) 전부 렌더: 2명 기본 + 스킨 진화 → 보통 묶음 pack-fix-n-NN.zip · 선명한 묶음 pack-fix-hd-NN.zip
#  3) 고르기 화면 한 장 다시: 2명 → pack-pick3.zip
#  진행 E:\er-render\fix-1211.txt · 끝 E:\er-render\fix-1211-done.txt
#  12-17: 펜리르 코트 자락은 늘어뜨리면 날개처럼 옆으로 펴져서(TRACK_X · TRACK_Y 둘 다) 규칙을 빼고 지금 그림 그대로 →
#         fix-1217.bat = 리 다이린만, 미리 보기는 12-11 에 봤으니 건너뛰기 (-Names LiDailin -NoPreview)
param(
    [string[]]$Names = @("LiDailin", "Fenrir"),
    [switch]$NoPreview,
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "fix-1211.txt"
$done = Join-Path $Root "fix-1211-done.txt"
$go = Join-Path $Root "fix-go.txt"
Remove-Item -Path $done, $go, (Join-Path $Root "fix-preview-done.txt") -ErrorAction SilentlyContinue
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
New-Item -ItemType Directory -Force -Path $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$runner = Join-Path $scripts "run-character.ps1"
$names = @($Names | ForEach-Object { $_ -split "," } | Where-Object { $_ })
$pickNames = $names

$chars = @(Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Code = $c[0]; Name = $c[1]; Ko = $c[2]; Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" }); Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" }) }
    } | Where-Object { $names -contains $_.Name })
$pickChars = @(Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Code = $c[0]; Name = $c[1]; Ko = $c[2]; Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" }); Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" }) }
    } | Where-Object { $pickNames -contains $_.Name })
function Run($r, $extra) {
    $a = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-Engine", $Engine) + $extra
    if ($r.Model) { $a += @("-Model", $r.Model) }
    if ($r.Weapon) { $a += @("-Weapon", $r.Weapon) }
    & powershell @a | Out-Null
}

# ---------------------------------------------------------------- 1) 미리 보기 (Claude 가 보고 정해요)
while (-not $NoPreview) {
    Say ("1/3 미리 보기: {0}명 서 있기 앞 · 뒤" -f $chars.Count)
    $pv = Join-Path $Root "fix-preview"
    Remove-Item -Recurse -Force -Path $pv -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $pv | Out-Null
    foreach ($r in $chars) {
        $s = Get-Date
        Run $r @("-RenderOnly", "-Views", "front,back", "-OutName", "fixpv", "-StillOnly")
        $d = Join-Path (Join-Path $Root $r.Name.ToLower()) "fixpv"
        foreach ($v in "front", "back") {
            $f = Join-Path $d ("still_{0}.png" -f $v)
            if (Test-Path $f) { Copy-Item -Force -Path $f -Destination (Join-Path $pv ("{0}_{1}_{2}.png" -f $r.Code, $r.Name.ToLower(), $v)) }
        }
        $act = Join-Path $d "actions.txt"
        if (Test-Path $act) { Copy-Item -Force -Path $act -Destination (Join-Path $pv ("{0}_{1}.txt" -f $r.Code, $r.Name.ToLower())) }
        Say ("   {0} {1} ({2:N1}분)" -f $r.Name, $r.Ko, ((Get-Date) - $s).TotalMinutes)
    }
    $zip = Join-Path $Root "fix-preview.zip"
    Remove-Item -Path $zip -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $pv "*") -DestinationPath $zip -CompressionLevel Fastest
    Set-Content -Path (Join-Path $Root "fix-preview-done.txt") -Value ("ok " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    Say "   fix-preview.zip — Claude 가 보고 fix-go.txt 를 써요 (기다려요)"
    while (-not (Test-Path $go)) { Start-Sleep -Seconds 30 }
    $cmd = (Get-Content -Path $go -TotalCount 1 -Encoding UTF8).Trim().ToLower()
    Remove-Item -Path $go, (Join-Path $Root "fix-preview-done.txt") -ErrorAction SilentlyContinue
    Say "   fix-go: $cmd"
    if ($cmd -eq "render") { break }
    if ($cmd -eq "skip") { Finish "skip" }
}

# ---------------------------------------------------------------- 2) 전부 렌더 (기본 + 스킨 진화)
Say ("2/3 전부 렌더: 기본 {0}명 ({1}) + 스킨 진화" -f $chars.Count, ($names -join ", "))
foreach ($r in $chars) {
    $s = Get-Date
    Run $r @("-RenderOnly")
    Say ("   {0} {1} ({2:N1}분)" -f $r.Name, $r.Ko, ((Get-Date) - $s).TotalMinutes)
}
$rows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
    } | Where-Object { $names -contains $_.Name })
foreach ($r in $rows) {
    $s = Get-Date
    Run $r @("-Skins", ("{0},{1}" -f $r.S1, $r.S2))
    Say ("   {0} {1} 스킨 ({2:N1}분)" -f $r.Name, $r.Ko, ((Get-Date) - $s).TotalMinutes)
}
function Copy-Render($from, $to) {
    $r = Join-Path $from "render"
    if (-not (Test-Path (Join-Path $r "frames.json"))) { return $false }
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    Copy-Item -Recurse -Force -Path $r -Destination $to
    Remove-Item -Force -Path (Join-Path (Join-Path $to "render") "_model.glb") -ErrorAction SilentlyContinue
    return $true
}
$src = Join-Path $Root "fix1211\fix"
Remove-Item -Recurse -Force -Path $src -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $src | Out-Null
foreach ($r in $chars) { $n = $r.Name.ToLower(); [void](Copy-Render (Join-Path $Root $n) (Join-Path $src $n)) }
foreach ($r in $rows) {
    foreach ($st in 1, 2) {
        $d = "{0}_s{1}" -f $r.Name.ToLower(), $st
        [void](Copy-Render (Join-Path (Join-Path $Root "skins") $d) (Join-Path $src $d))
    }
}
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
foreach ($spec in @(@("pack-fix-n", "3", "pack-fix-n"), @("pack-fix-hd", "6", "pack-fix-hd"))) {
    $name, $k, $zipName = $spec
    $o = Join-Path $Root $name
    Remove-Item -Recurse -Force -Path $o -ErrorAction SilentlyContinue
    Get-ChildItem -Path $Root -Filter "$zipName-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $src, $o, "--k", $k, "--quality", "75", "--jobs", "$jobs", "--no-preview", "--zip", (Join-Path $Root $zipName), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "   묶기 k=$k → $zipName"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
# ---------------------------------------------------------------- 3) 고르기 화면 한 장 다시
Say ("3/3 고르기 화면 한 장 (얼굴 쪽): {0}명" -f $pickChars.Count)
$stage = Join-Path $Root "pack-pick3"
Remove-Item -Recurse -Force -Path $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path (Join-Path $stage "pick") | Out-Null
foreach ($r in $pickChars) {
    $s = Get-Date
    $w = if ($r.Weapon) { (($r.Weapon -split ",")[0]).Trim() } else { "" }
    $rr = [pscustomobject]@{ Code = $r.Code; Name = $r.Name; Ko = $r.Ko; Model = $r.Model; Weapon = $w }
    Run $rr @("-RenderOnly", "-Views", "pick", "-OutName", "pick", "-StillOnly")
    $d = Join-Path (Join-Path $Root $r.Name.ToLower()) "pick"
    $ok = Test-Path (Join-Path $d "still_pick.png")
    if ($ok) {
        Copy-Item -Force -Path (Join-Path $d "still_pick.png") -Destination (Join-Path $stage ("pick\{0}_{1}.png" -f $r.Code, $r.Name.ToLower()))
        Copy-Item -Force -Path (Join-Path $d "actions.txt") -Destination (Join-Path $stage ("pick\{0}_{1}.txt" -f $r.Code, $r.Name.ToLower())) -ErrorAction SilentlyContinue
    }
    Say ("   {0} {1}: {2} ({3:N1}분)" -f $r.Name, $r.Ko, $(if ($ok) { "ok" } else { "안 됨" }), ((Get-Date) - $s).TotalMinutes)
}
$pz = Join-Path $Root "pack-pick3.zip"
Remove-Item -Force -Path $pz -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $pz -CompressionLevel Optimal
$zips = @(Get-ChildItem -Path $Root -Filter "pack-*.zip" | Where-Object { $_.Name -match '^pack-(fix-(n|hd)-\d+|pick3)\.zip$' } | Sort-Object Name)
foreach ($z in $zips) { Say ("  {0} {1:N1}MB" -f $z.Name, ($z.Length / 1MB)) }
Say ("끝 ({0:N0}분) — Claude 가 pack-fix-*.zip · pack-pick3.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes)
Finish "ok"
