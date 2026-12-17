# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 스킨 진화의 변신 모습 렌더 (skinform-1217.bat)
#  SG 14:59 "스킨이랑 변신모습 전부 변경되게 r도 같이"
#  데비&마를렌 진화1 = S003 · 진화2 = S002, 이안 진화1 = S002 · 진화2 = S003 (skins-1210.tsv)
#  1) 마를렌 전체 꺼내기 (스킨 모델까지, -Lean 아님) → marlene\export
#  2) 데비 스킨 다시: 12-10 에는 스킨 꺼내기가 부위 모델(Debi_S003_Body_Bag …)만 꺼내 렌더가 안 됐어요 →
#     기본 꺼내기(debimarlene\export\Animator)의 통째 모델 Debi.glb(S003) · Debi (1).glb(S002) + 스킨 무기(skins\debimarlene\export)
#     → skins\debimarlene_s1 · _s2\render
#  3) 마를렌 스킨 → skins\debimarlene_s1 · _s2\render\forms\marlene
#  4) 이안 악령 스킨 (Lyanh_Ghost 의 S002 · S003 모델) → skins\lyanh_s1 · _s2\render\forms\ghost
#  5) 미리 보기 skinform-preview.zip  6) 묶기 pack-skinform-n-NN.zip · pack-skinform-hd-NN.zip
#  진행 E:\er-render\skinform-1217.txt · 끝 E:\er-render\skinform-1217-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE",
    # 마를렌 전체 꺼내기를 이미 했으면 건너뛰기
    [switch]$SkipExport
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "skinform-1217.txt"
$done = Join-Path $Root "skinform-1217-done.txt"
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

function Blend($label, $modelDir, $name, $skin, $out, [string[]]$extra) {
    $s = Get-Date
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $modelDir, "--name", $name, "--skin", $skin,
        "--out", $out, "--engine", $Engine,
        "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", (Join-Path $Root "weapons\dedicated")) + $extra
    $bl = Join-Path $logs ("blender-skinform-{0}-{1}.txt" -f $label, $stamp)
    & $Blender @a *> $bl
    $ok = Test-Path (Join-Path $out "sheet_front.png")
    $body = ""
    $act = Join-Path $out "actions.txt"
    if (Test-Path $act) { $body = (Get-Content $act -Encoding UTF8 | Where-Object { $_ -match "^(body|weapon)\t" }) -join " | " }
    Say ("   {0}: {1} ({2:N1}분) {3}" -f $label, $(if ($ok) { "ok" } else { "안 됨 — logs\blender-skinform-$label-*.txt" }), ((Get-Date) - $s).TotalMinutes, $body)
    return $ok
}
function Copy-Render($from, $to) {
    if (-not (Test-Path (Join-Path $from "frames.json"))) { return $false }
    Remove-Item -Recurse -Force -Path $to -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    Get-ChildItem -Path $from -Force | Where-Object { $_.Name -ne "_model.glb" -and $_.Name -ne "forms" } |
        ForEach-Object { Copy-Item -Recurse -Force -Path $_.FullName -Destination $to }
    return $true
}

# ---------------------------------------------------------------- 1) 마를렌 전체 꺼내기
if (-not $SkipExport) {
    Say "1/6 마를렌 전체 꺼내기 (스킨 모델까지, 2~4분)"
    $s = Get-Date
    $runner = Join-Path $scripts "run-character.ps1"
    # -OutName: 기본 렌더(marlene\render)는 그대로 두고 확인용 렌더만 따로 (끝나면 지워요)
    & powershell -NoProfile -ExecutionPolicy Bypass -File $runner -Name Marlene -OutName fullprobe -Engine $Engine | Out-Null
    Remove-Item -Recurse -Force -Path (Join-Path $Root "marlene\fullprobe") -ErrorAction SilentlyContinue
    $n = @(Get-ChildItem -Path (Join-Path $Root "marlene\export") -Recurse -Filter *.glb -ErrorAction SilentlyContinue).Count
    Say ("   마를렌 모델 {0}개 ({1:N1}분)" -f $n, ((Get-Date) - $s).TotalMinutes)
}
$marleneDir = Join-Path $Root "marlene\export\Animator"
$debiDir = Join-Path $Root "debimarlene\export\Animator"
$debiSkinWeapons = Join-Path $skins "debimarlene\export\Animator"
$lyanhDir = Join-Path $Root "lyanh\export\Animator"

# ---------------------------------------------------------------- 2) 데비 스킨 · 3) 마를렌 스킨
Say "2/6 데비 스킨 (진화1 S003 · 진화2 S002)"
$okD1 = Blend "debi-s003" $debiDir "Debi" "S003" (Join-Path $skins "debimarlene_s1\render") @("--weapon", "TwoHandSword", "--dedicated-weapons", $debiSkinWeapons)
$okD2 = Blend "debi-s002" $debiDir "Debi" "S002" (Join-Path $skins "debimarlene_s2\render") @("--weapon", "TwoHandSword", "--dedicated-weapons", $debiSkinWeapons)
Say "3/6 마를렌 스킨 → 모습 폴더"
$okM1 = $okD1 -and (Blend "marlene-s003" $marleneDir "Marlene" "S003" (Join-Path $skins "debimarlene_s1\render\forms\marlene") @())
$okM2 = $okD2 -and (Blend "marlene-s002" $marleneDir "Marlene" "S002" (Join-Path $skins "debimarlene_s2\render\forms\marlene") @())

# ---------------------------------------------------------------- 4) 이안 악령 스킨
Say "4/6 이안 악령 스킨 (진화1 S002 · 진화2 S003)"
$ghostSlots = @(
    "idle=Lyanh_Ghost_OneHandSword_wait",
    "attack=Lyanh_Ghost_OneHandSword_atk01",
    "q=Lyanh_Ghost_OneHandSword_skill01",
    "w=Lyanh_Ghost_OneHandSword_skill02",
    "e=Lyanh_Ghost_OneHandSword_skill03_smash",
    "r=Lyanh_Ghost_Common_skill04_atk01"
) -join ","
# 게임 안 악령 모델 (Lyanh_Ghost …, L_ 로비 모델 말고), 스킨은 --skin 으로 (메시 Wp_Special_Lyanh_S002_02 · S003_02)
$ghostArgs = @("--body", "^Lyanh_Ghost", "--slots", $ghostSlots, "--common-weapons", "0", "--dedicated-weapons", "0")
$okG1 = Blend "ghost-s002" $lyanhDir "Lyanh" "S002" (Join-Path $skins "lyanh_s1\render\forms\ghost") $ghostArgs
$okG2 = Blend "ghost-s003" $lyanhDir "Lyanh" "S003" (Join-Path $skins "lyanh_s2\render\forms\ghost") $ghostArgs

# ---------------------------------------------------------------- 5) 미리 보기
Say "5/6 미리 보기 skinform-preview.zip"
$pv = Join-Path $Root "skinform-preview"
Remove-Item -Recurse -Force -Path $pv -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pv | Out-Null
$shots = @(
    @("1065", (Join-Path $skins "debimarlene_s1\render")),
    @("2065", (Join-Path $skins "debimarlene_s2\render")),
    @("1065_marlene", (Join-Path $skins "debimarlene_s1\render\forms\marlene")),
    @("2065_marlene", (Join-Path $skins "debimarlene_s2\render\forms\marlene")),
    @("1063_ghost", (Join-Path $skins "lyanh_s1\render\forms\ghost")),
    @("2063_ghost", (Join-Path $skins "lyanh_s2\render\forms\ghost"))
)
foreach ($p in $shots) {
    $tag, $dir = $p
    foreach ($f in "still_front.png", "still_back.png", "sheet_front.png", "actions.txt") {
        $src = Join-Path $dir $f
        if (Test-Path $src) { Copy-Item -Force -Path $src -Destination (Join-Path $pv ("{0}_{1}" -f $tag, $f)) }
    }
}
$zip = Join-Path $Root "skinform-preview.zip"
Remove-Item -Path $zip -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $pv "*") -DestinationPath $zip -CompressionLevel Fastest

# ---------------------------------------------------------------- 6) 묶기
Say "6/6 묶기: 데비&마를렌 · 이안 스킨 (기본 + 모습)"
$src = Join-Path $Root "skinform1217\src"
Remove-Item -Recurse -Force -Path (Join-Path $Root "skinform1217") -ErrorAction SilentlyContinue
foreach ($n in "debimarlene_s1", "debimarlene_s2", "lyanh_s1", "lyanh_s2") {
    $from = Join-Path $skins "$n\render"
    $to = Join-Path $src "$n\render"
    if (-not (Copy-Render $from $to)) { Say "   $n 렌더가 없어요"; continue }
    $forms = Join-Path $from "forms"
    if (Test-Path $forms) {
        Get-ChildItem -Path $forms -Directory | ForEach-Object { [void](Copy-Render $_.FullName (Join-Path $to ("forms\" + $_.Name))) }
    }
}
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
foreach ($spec in @(@("pack-skinform-n", "3"), @("pack-skinform-hd", "6"))) {
    $name, $k = $spec
    $o = Join-Path $Root "skinform1217\$name"
    Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $src, $o, "--k", $k, "--quality", "75", "--jobs", "$jobs", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "   묶기 k=$k → $name"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
$zips = @(Get-ChildItem -Path $Root -Filter "*.zip" | Where-Object { $_.Name -match '^(pack-skinform-(n|hd)-\d+|skinform-preview)\.zip$' } | Sort-Object Name)
foreach ($z in $zips) { Say ("  {0} {1:N1}MB" -f $z.Name, ($z.Length / 1MB)) }
Say ("끝 ({0:N0}분) — 데비 {1}/{2} · 마를렌 {3}/{4} · 악령 {5}/{6}" -f ((Get-Date) - $t0).TotalMinutes, $okD1, $okD2, $okM1, $okM2, $okG1, $okG2)
Finish "ok"
