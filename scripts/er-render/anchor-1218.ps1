# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-18 발 기준점 고치기 2 (anchor-1218.bat) — 렌더는 그대로, 다시 묶기만 (Blender 안 씀)
#  SG 02:02 "적팀으로나오는애들도 중간에안서있는애들이많은데 그거 체크하고": 앞뒤로 벌린 두 발 중 한쪽만 '땅'으로 잡혀
#  기준점이 한쪽 발에 있던 칸("loose") · 소품이 발에 붙은 칸("x:비율")을 pack_render.py ANCHOR_DROP 으로 고쳐 다시 묶어요:
#  마커스(기본 · 진화2) · 루크(기본 · 진화1 · 2, 앞뒤) · 나딘 진화2 · 아르다 진화1 · 츠바메 진화2 앞(수박) · 이안 진화2(잔)
#  + 블렌더로 다시 렌더한 뒤 묶기 (1명 1~2분): 카티야 진화1 (연습 인형 빼기) · 테오도르 진화1 · 2 · 크레이버 진화1 · 가넷 진화2 (자기 무기)
#  진행 E:\er-render\anchor-1218.txt · 끝 anchor-1218-done.txt · 결과 pack-an2-*.zip
param([string]$Root = "E:\er-render", [string]$Blender = "E:\Program Files\Brender\blender.exe", [string]$Engine = "EEVEE")
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "anchor-1218.txt"
Set-Content -Path $log -Value "" -Encoding UTF8
Remove-Item -Path (Join-Path $Root "anchor-1218-done.txt") -ErrorAction SilentlyContinue
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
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
# 다시 렌더 (끝나면 render 를 바꿔 끼워요, 안 되면 예전 것 그대로 묶어요)
#  카티야 진화1 (S002): 뒤의 연습 인형 빼기 (er_glb.JUNK_RX)
#  테오도르 진화1 (S002) · 진화2 (S003): 진화1 을 S003 몸으로 그렸어요 (er_glb.choose_models 파일 이름 스킨 먼저, 총 이름 Theodore_S003_Weapon)
#  크레이버 진화1 (S001) · 가넷 진화2 (S003): 자기 무기 이름이 달라 손이 비었어요 (er_glb.IN_BODY_WEAPONS)
$logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$reRenders = @(
    @("katja_s1", "Katja", "katja", "S002", "Snipe"),
    @("theodore_s1", "Theodore", "theodore", "S002", "Sniperrifle"),
    @("theodore_s2", "Theodore", "theodore", "S003", "Sniperrifle"),
    @("craver_s1", "Craver", "craver", "S001", "Pistol"),
    @("garnet_s2", "Garnet", "garnet", "S003", "Bat")
)
foreach ($r in $reRenders) {
    $folder, $model, $modelFolder, $skinTag, $weapon = $r
    $out = Join-Path $Root "skins\$folder\render"
    $new = $out + "_new"
    Remove-Item -Recurse -Force -Path $new -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $new | Out-Null
    $a = @("-b", "--factory-startup", "-P", (Join-Path $scripts "render_er.py"), "--", "--model-dir", (Join-Path $Root "skins\$modelFolder\export\Animator"),
        "--name", $model, "--skin", $skinTag, "--out", $new, "--engine", $Engine,
        "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", (Join-Path $Root "weapons\dedicated"), "--weapon", $weapon)
    Say "다시 렌더 $folder ($model $skinTag)"
    if (Test-Path $Blender) {
        & $Blender @a *> (Join-Path $logs "blender-anchor1218-$folder.txt")
    }
    if (Test-Path (Join-Path $new "frames.json")) {
        $oldForms = Join-Path $out "forms"
        if ((Test-Path $oldForms) -and -not (Test-Path (Join-Path $new "forms"))) {
            Move-Item -Force -Path $oldForms -Destination (Join-Path $new "forms")
        }
        Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
        Move-Item -Force -Path $new -Destination $out
        $info = (Get-Content (Join-Path $out "actions.txt") -Encoding UTF8 | Where-Object { $_ -match "^(body|weapon|follow)\t" -or $_ -match "^hidden\t.*DummyTarget" }) -join " | "
        Say "   $folder ok: $info"
    } else {
        Say "   $folder 다시 렌더 안 됨 — logs\blender-anchor1218-$folder.txt (예전 렌더로 묶어요)"
    }
}

$pack = Join-Path $scripts "pack_render.py"
$work = Join-Path $Root "anchor1218"
Remove-Item -Recurse -Force -Path $work -ErrorAction SilentlyContinue
$jobs = @(
    @("base", $Root, "markus,luke"),
    @("skin", (Join-Path $Root "skins"), "markus_s2,luke_s1,luke_s2,nadine_s2,arda_s1,tsubame_s2,lyanh_s2,katja_s1,theodore_s1,theodore_s2,craver_s1,garnet_s2")
)
foreach ($j in $jobs) {
    $tag, $src, $only = $j
    foreach ($spec in @(@("n", "3"), @("hd", "6"))) {
        $q, $k = $spec
        $name = "pack-an2-$tag-$q"
        Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
        $exe = $py[0]
        $rest = @($py | Select-Object -Skip 1)
        $a = @("-X", "utf8", "-I", "-B", $pack, $src, (Join-Path $work $name), "--only", $only, "--k", $k, "--quality", "75", "--jobs", "3", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
        if ($k -ne "3") { $a += "--fit" }
        Say "묶기 $tag k=$k → $name"
        & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
    }
}
Say ("끝 ({0:N0}분)" -f ((Get-Date) - $t0).TotalMinutes)
Set-Content -Path (Join-Path $Root "anchor-1218-done.txt") -Value "ok" -Encoding UTF8
