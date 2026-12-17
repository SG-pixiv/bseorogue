# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 보스 · 야생동물 렌더 고치기 (extras-1217.bat)
#  SG 18:42 "닭이랑 기타 야생동물들 렌더링이랑 보스도 렌더링 확인해줘" (+ 15:59 "땅에붙어있는지 · 실험체 키에따라 비율")
#  검수(저장소 묶음 그림을 장마다 땅선과 겹쳐 봄)에서 나온 것:
#   1) 위클라인 Q · W · R: 동작의 골반이 서 있기보다 0.5 ~ 0.6 m 낮아서 몸이 땅 밑으로 반쯤(뒷모습 W 는 전부) 들어감
#      → render_er.py --lift auto (서 있기 바닥보다 땅 밑으로 들어간 장만 들어간 만큼 올림) 로 다시 렌더
#      (18:59 첫 실행은 동작 전체를 한꺼번에 올려서 쓰러짐 첫 장이 0.9 m 붕 떴어요 → 장마다로 고쳐 19:1x 다시)
#   2) 박쥐: 땅에서 0.56 m 떠 있는데 발 기준점 · 그림자를 몸 바로 밑에 둬서, 쓰러지면 땅 밑으로 키의 1.3 배 들어감
#      → pack_render.py GROUND_SLOT (쓰러진 마지막 장의 땅 높이를 기준점으로) 로 다시 묶기 (렌더는 그대로)
#   3) 크기: glb 서 있기 자세 높이(m) ÷ 실험체 평균 1.75 m 로 extras.tsv 키 배율을 고침 → 다시 묶기 (렌더는 그대로)
#      닭 0.45→0.56 · 박쥐 0.55→0.37 · 멧돼지 0.7→0.77 · 들개 0.65→0.55 · 늑대 0.75→0.73 · 알파 · 오메가 1.0→0.9
#  진행 E:\er-render\extras-1217.txt · 끝 extras-1217-done.txt · 결과 pack-ex-n-NN.zip · pack-ex-hd-NN.zip · extras-preview.zip
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "extras-1217.txt"
Set-Content -Path $log -Value "" -Encoding UTF8
Remove-Item -Path (Join-Path $Root "extras-1217-done.txt") -ErrorAction SilentlyContinue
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

# 1) 위클라인 다시 렌더 (extras.tsv 의 모델 · 자리 그대로 + --lift auto)
$extras = Join-Path $scripts "extras.tsv"
$pv = Join-Path $Root "extras-preview"
Remove-Item -Recurse -Force -Path $pv -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pv | Out-Null
foreach ($line in (Get-Content -Path $extras -Encoding UTF8)) {
    if (-not $line.Trim() -or $line.StartsWith("#")) { continue }
    $c = $line.Split("`t")
    if ($c.Count -lt 6 -or $c[0] -ne "904") { continue }
    $model = Join-Path $Root ("bosses\" + $c[4])
    if (-not (Test-Path $model)) { Say ("위클라인 모델이 없어요: {0}" -f $model); continue }
    $out = Join-Path $Root ($c[1] + "\render")
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    Say ("위클라인 다시 렌더 ← {0}" -f $c[4])
    $s = Get-Date
    $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model", $model, "--out", $out, "--engine", $Engine,
        "--slots", $c[5], "--lift", "auto")
    & $Blender @a *> (Join-Path $logs "blender-extras-1217-wickeline.txt")
    $ok = Test-Path (Join-Path $out "sheet_front.png")
    Say ("   {0} ({1:N1}분)" -f $(if ($ok) { "ok" } else { "안 됨" }), ((Get-Date) - $s).TotalMinutes)
    Get-Content -Path (Join-Path $logs "blender-extras-1217-wickeline.txt") -Encoding UTF8 -ErrorAction SilentlyContinue |
        Where-Object { $_ -match "\[er-render\].*(올림|땅 높이)|Error|Traceback" } | Select-Object -Last 20 | ForEach-Object { Say "   | $_" }
    foreach ($f in "sheet_front.png", "sheet_back.png", "actions.txt") {
        if (Test-Path (Join-Path $out $f)) { Copy-Item -Force -Path (Join-Path $out $f) -Destination (Join-Path $pv ("wickeline_{0}" -f $f)) }
    }
}
Compress-Archive -Path (Join-Path $pv "*") -DestinationPath (Join-Path $Root "extras-preview.zip") -CompressionLevel Fastest -Force

# 2) 묶기 (보통 k=3 · 선명 k=6): 위클라인 + 박쥐(땅 기준점) + 크기 바뀐 7종
$only = "boss_alpha,boss_omega,boss_wickeline,wild_chicken,wild_bat,wild_boar,wild_dog,wild_wolf"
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
$work = Join-Path $Root "extras1217"
Remove-Item -Recurse -Force -Path $work -ErrorAction SilentlyContinue
foreach ($spec in @(@("pack-ex-n", "3"), @("pack-ex-hd", "6"))) {
    $name, $k = $spec
    Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $Root, (Join-Path $work $name), "--only", $only, "--k", $k, "--quality", "75", "--jobs", "3", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "묶기 k=$k → $name"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
Say ("끝 ({0:N0}분)" -f ((Get-Date) - $t0).TotalMinutes)
Set-Content -Path (Join-Path $Root "extras-1217-done.txt") -Value "ok" -Encoding UTF8
