# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 상대 자리(앞모습) 얼굴 고치기 (front-1217.bat)
#  SG 15:59 "상대팀으로 나오는 실험체들이 제대로 앞을 보고 있는지 (얼굴이 보이는지 체크)"
#  전체 재기(audit-1217: 얼굴 방향 ↔ 35° 카메라 각도) + 눈 검수 결과, 데비(기본 · 진화1 · 진화2)만 서 있기가 등을 돌려
#  앞모습에서 얼굴이 안 보여요 → 앞모습만 --front-yaw auto (어깨 두 뼈로 가슴 방향을 찾아 그쪽 35° 에서) 로 다시 렌더 → 묶기
#  진행 E:\er-render\front-1217.txt · 끝 front-1217-done.txt · 결과 pack-front-n-NN.zip · pack-front-hd-NN.zip · front-preview.zip
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "front-1217.txt"
Set-Content -Path $log -Value "" -Encoding UTF8
Remove-Item -Path (Join-Path $Root "front-1217-done.txt") -ErrorAction SilentlyContinue
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
try { [System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal" } catch { }
$t0 = Get-Date
$tmp = Join-Path $Root "tmp"
$logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $tmp, $logs | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$renderPy = Join-Path $scripts "render_er.py"
$sk = Join-Path $Root "skins"
$debi = Join-Path $Root "debimarlene\export\Animator"
$debiSkinWp = Join-Path $sk "debimarlene\export\Animator"
$jobs = @(
    @("debimarlene", "S000", (Join-Path $Root "debimarlene\frontfix"), (Join-Path $Root "weapons\dedicated")),
    @("debimarlene_s1", "S003", (Join-Path $sk "debimarlene_s1\frontfix"), $debiSkinWp),
    @("debimarlene_s2", "S002", (Join-Path $sk "debimarlene_s2\frontfix"), $debiSkinWp)
)
$src = Join-Path $Root "front1217\src"
Remove-Item -Recurse -Force -Path (Join-Path $Root "front1217") -ErrorAction SilentlyContinue
$pv = Join-Path $Root "front-preview"
Remove-Item -Recurse -Force -Path $pv -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pv | Out-Null
foreach ($j in $jobs) {
    $label, $skin, $out, $wp = $j
    $s = Get-Date
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $debi, "--name", "Debi", "--skin", $skin,
        "--out", $out, "--engine", $Engine, "--weapon", "TwoHandSword", "--views", "front", "--front-yaw", "auto",
        "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", $wp)
    & $Blender @a *> (Join-Path $logs ("blender-front-{0}.txt" -f $label))
    $ok = Test-Path (Join-Path $out "sheet_front.png")
    $yaw = ""
    if (Test-Path (Join-Path $out "actions.txt")) { $yaw = (Get-Content (Join-Path $out "actions.txt") -Encoding UTF8 | Where-Object { $_ -match "^(body|front-yaw)\t" }) -join " | " }
    Say ("   {0} {1}: {2} ({3:N1}분) {4}" -f $label, $skin, $(if ($ok) { "ok" } else { "안 됨" }), ((Get-Date) - $s).TotalMinutes, $yaw)
    if ($ok) {
        $to = Join-Path $src "$label\render"
        New-Item -ItemType Directory -Force -Path $to | Out-Null
        Get-ChildItem -Path $out -Force | Where-Object { $_.Name -ne "_model.glb" } | ForEach-Object { Copy-Item -Recurse -Force -Path $_.FullName -Destination $to }
        foreach ($f in "still_front.png", "sheet_front.png", "actions.txt") {
            if (Test-Path (Join-Path $out $f)) { Copy-Item -Force -Path (Join-Path $out $f) -Destination (Join-Path $pv ("{0}_{1}" -f $label, $f)) }
        }
    }
}
Compress-Archive -Path (Join-Path $pv "*") -DestinationPath (Join-Path $Root "front-preview.zip") -CompressionLevel Fastest -Force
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
$pack = Join-Path $scripts "pack_render.py"
foreach ($spec in @(@("pack-front-n", "3"), @("pack-front-hd", "6"))) {
    $name, $k = $spec
    Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $src, (Join-Path $Root "front1217\$name"), "--k", $k, "--quality", "75", "--jobs", "3", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "   묶기 k=$k → $name"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
Say ("끝 ({0:N0}분)" -f ((Get-Date) - $t0).TotalMinutes)
Set-Content -Path (Join-Path $Root "front-1217-done.txt") -Value "ok" -Encoding UTF8
