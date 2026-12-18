# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-18 오후 (pick-1218b.bat) — 영입창 그림 다시: 로비 서 있기에서 '평소에 서 있는' 장 고르기
#  SG 15:14 "나딘은 왜 저포즈야?": wpn-1218 은 로비 서 있기(<이름>_Lobby_idle) 첫 장만 찍어서 나딘(기지개) ·
#  아야 · 현우(팔 듦) · 하트(기타 들어 얼굴 가림) · 시셀라(몸 돌림) · 로지(고개 숙임)가 몸짓 한가운데로 찍혔어요.
#  → render_er --pose-frame calm (동작 24장 중 뼈 위치가 가운데값에 가장 가깝고 손이 머리 아래인 장) + 전투 서 있기
#  두 벌을 다시 찍어요 (91명 × 2, 1장 10~20초). Claude 가 실험체마다 고름
#  진행 E:\er-render\pick-1218b.txt · 끝 pick-1218b-done.txt · 결과 pack-pick1218b-lobby.zip · pack-pick1218b-battle.zip
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE",
    [string]$Only = ""
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "pick-1218b.txt"
$done = Join-Path $Root "pick-1218b-done.txt"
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
$logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $tmp, $logs | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$renderPy = Join-Path $scripts "render_er.py"
$skins = Join-Path $Root "skins"
$stamp = (Get-Date).ToString("MMdd-HHmm")
if (-not (Test-Path $Blender)) { Say "블렌더가 없어요: $Blender"; Finish "no-blender" }

# 새로 렌더한 것은 <out>_new 에 그리고, 잘 됐을 때만 원래 자리와 바꿔요 (원래 forms\ 는 옮겨 둬요)
function Blend($label, $modelDir, $name, $skin, $out, [string[]]$extra, [switch]$NoSwap) {
    $s = Get-Date
    $new = if ($NoSwap) { $out } else { $out + "_new" }
    Remove-Item -Recurse -Force -Path $new -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $new | Out-Null
    $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $modelDir, "--name", $name, "--skin", $skin,
        "--out", $new, "--engine", $Engine,
        "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", (Join-Path $Root "weapons\dedicated")) + $extra
    $bl = Join-Path $logs ("blender-pick1218b-{0}-{1}.txt" -f $label, $stamp)
    & $Blender @a *> $bl
    $ok = Test-Path (Join-Path $new "frames.json")
    if ($ok -and -not $NoSwap) {
        $oldForms = Join-Path $out "forms"
        if ((Test-Path $oldForms) -and -not (Test-Path (Join-Path $new "forms"))) {
            Move-Item -Force -Path $oldForms -Destination (Join-Path $new "forms")
        }
        Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
        Move-Item -Force -Path $new -Destination $out
    }
    $info = ""
    $act = Join-Path $(if ($ok -and -not $NoSwap) { $out } else { $new }) "actions.txt"
    if (Test-Path $act) { $info = (Get-Content $act -Encoding UTF8 | Where-Object { $_ -match "^(body|weapon|follow)\t" }) -join " | " }
    Say ("   {0}: {1} ({2:N1}분) {3}" -f $label, $(if ($ok) { "ok" } else { "안 됨 — logs\blender-pick1218b-$label-*.txt" }), ((Get-Date) - $s).TotalMinutes, $info)
    return $ok
}

# characters.tsv: ER번호 · 이름 · 한국어 · 모델 · 무기
$chars = @()
foreach ($line in Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8) {
    if ($line -match "^\s*#" -or -not $line.Trim()) { continue }
    $c = $line -split "`t"
    $chars += [pscustomobject]@{ Code = [int]$c[0]; Name = $c[1]; Model = $(if ($c.Count -gt 3 -and $c[3]) { $c[3] } else { $c[1] }); Weapon = $(if ($c.Count -gt 4) { ($c[4] -split "\+")[0] } else { "" }) }
}
$pickRoot = Join-Path $Root "pick1218b"
$list = @($chars | Where-Object { $_.Code -lt 900 })
if ($Only) { $codes = @($Only -split "," | ForEach-Object { [int]$_ }); $list = @($list | Where-Object { $codes -contains $_.Code }) }
Say ("영입창 그림 {0}명 × 2 (로비 서 있기 고른 장 · 전투 서 있기)" -f $list.Count)
$n = 0
foreach ($c in $list) {
    $n++
    $dir = Join-Path $Root ("{0}\export\Animator" -f $c.Name.ToLower())
    if (-not (Test-Path $dir)) { Say ("   {0}: 모델 폴더 없음" -f $c.Name); continue }
    $stem = "{0}_{1}" -f $c.Code, $c.Name
    $common = @("--views", "pick", "--pick-turn", "0", "--still-only", "1", "--size", "1024")
    if ($c.Weapon) { $common += @("--weapon", $c.Weapon) }
    $lobbyOut = Join-Path $pickRoot ("lobby\" + $stem)
    [void](Blend ("lobby-" + $stem) $dir $c.Model "S000" $lobbyOut ($common + @("--pose", "lobby", "--pose-frame", "calm", "--own-weapon", "(?i)(^wp_special|weapon_special|_lobby$|_lobby_)", "--common-weapons", "0", "--dedicated-weapons", "0")) -NoSwap)
    $battleOut = Join-Path $pickRoot ("battle\" + $stem)
    [void](Blend ("battle-" + $stem) $dir $c.Model "S000" $battleOut $common -NoSwap)
    if ($n % 10 -eq 0) { Say ("   {0}/{1}명 끝 ({2:N0}분)" -f $n, $list.Count, ((Get-Date) - $t0).TotalMinutes) }
}
foreach ($kind in "lobby", "battle") {
    $flat = Join-Path $pickRoot ("zip-{0}\pick" -f $kind)
    Remove-Item -Recurse -Force -Path (Join-Path $pickRoot "zip-$kind") -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $flat | Out-Null
    Get-ChildItem -Path (Join-Path $pickRoot $kind) -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $png = Join-Path $_.FullName "still_pick.png"
        if (Test-Path $png) {
            Copy-Item -Force -Path $png -Destination (Join-Path $flat ($_.Name + ".png"))
            $act = Join-Path $_.FullName "actions.txt"
            if (Test-Path $act) { Copy-Item -Force -Path $act -Destination (Join-Path $flat ($_.Name + ".txt")) }
        }
    }
    $zip = Join-Path $Root ("pack-pick1218b-{0}.zip" -f $kind)
    Remove-Item -Path $zip -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $pickRoot "zip-$kind\*") -DestinationPath $zip -CompressionLevel Fastest
    Say ("   {0} 그림 {1}장 → {2}" -f $kind, @(Get-ChildItem -Path $flat -Filter *.png).Count, $zip)
}
Say ("끝 ({0:N0}분)" -f ((Get-Date) - $t0).TotalMinutes)
Finish "ok"
