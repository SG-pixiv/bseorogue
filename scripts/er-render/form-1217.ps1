# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 변신 모습 렌더 (form-1217.bat)
#  SG 13:50 "마를렌 데비는 변경되게 r을통해서 · 이안도 변신전 후 모습이있어 그것도 R을통해 변하게"
#  1) 마를렌: 게임 파일에서 마를렌 모델 · 동작을 꺼내 렌더 (run-character.ps1 -Name Marlene -Lean) → marlene\render
#  2) 이안 변신 모습(악령): 이미 꺼낸 이안 모델 중 Lyanh_Ghost 몸 + Lyanh_Ghost_* 동작 (-Body Ghost..[45] -Slots … -NoWeapon) → lyanh\ghostform
#  3) 모습 폴더로: debimarlene\render\forms\marlene · lyanh\render\forms\ghost (게임 그림 이름 65_<방향>_marlene · 63_<방향>_ghost)
#  4) 미리 보기 form-preview.zip (서 있기 앞 · 뒤 · 견본 · 동작 목록)
#  5) 묶기: 데비&마를렌 · 이안 (기본 + 모습) → 보통 pack-form-n-NN.zip · 선명한 pack-form-hd-NN.zip
#  진행 E:\er-render\form-1217.txt · 끝 E:\er-render\form-1217-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Engine = "EEVEE",
    # 12-17 두 번째: 마를렌은 이미 됐으니 건너뛰기 (form-1217b.bat)
    [switch]$SkipMarlene
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "form-1217.txt"
$done = Join-Path $Root "form-1217-done.txt"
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
New-Item -ItemType Directory -Force -Path $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$runner = Join-Path $scripts "run-character.ps1"
function RunChar([string[]]$extra) {
    $a = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Engine", $Engine) + $extra
    & powershell @a | Out-Null
}
function Copy-Render($from, $to) {
    if (-not (Test-Path (Join-Path $from "frames.json"))) { return $false }
    Remove-Item -Recurse -Force -Path $to -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    Get-ChildItem -Path $from -Force | Where-Object { $_.Name -ne "_model.glb" -and $_.Name -ne "forms" } |
        ForEach-Object { Copy-Item -Recurse -Force -Path $_.FullName -Destination $to }
    return $true
}

# ---------------------------------------------------------------- 1) 마를렌
Say "1/5 마를렌: 모델 · 동작 꺼내기 + 렌더 (5~10분)"
$s = Get-Date
if (-not $SkipMarlene) { RunChar @("-Name", "Marlene", "-Lean") }
$marlene = Join-Path $Root "marlene\render"
$okM = Test-Path (Join-Path $marlene "frames.json")
Say ("   마를렌: {0} ({1:N1}분)" -f $(if ($okM) { "ok" } else { "안 됨 — marlene\progress.txt · logs 를 봐요" }), ((Get-Date) - $s).TotalMinutes)

# ---------------------------------------------------------------- 2) 이안 변신 모습 (악령)
Say "2/5 이안 변신 모습: Lyanh_Ghost 몸 + 악령 동작"
$s = Get-Date
$ghostSlots = @(
    "idle=Lyanh_Ghost_OneHandSword_wait",
    "attack=Lyanh_Ghost_OneHandSword_atk01",
    "q=Lyanh_Ghost_OneHandSword_skill01",
    "w=Lyanh_Ghost_OneHandSword_skill02",
    "e=Lyanh_Ghost_OneHandSword_skill03_smash",
    "r=Lyanh_Ghost_Common_skill04_atk01"
) -join ","
# 악령 몸: 기본 스킨(000) 게임 안 모델 Lyanh_Ghost (4) · (5) (메시 Wp_Special_Lyanh_000_01_LOD1_upper · under).
# (-Body 'Ghost..[45]' = 'Lyanh_Ghost (4)' · '(5)', 빈칸 · 괄호를 안 넘기려고). L_Lyanh_Ghost 는 로비 모델이라 동작이 로비 · 승리뿐이고, 번호 없는 것 · (1) (2) (3) (6) (7) 은 스킨 S001 ~ S003
RunChar @("-Name", "Lyanh", "-RenderOnly", "-OutName", "ghostform", "-Body", "Ghost..[45]", "-Slots", $ghostSlots, "-NoWeapon")
$ghost = Join-Path $Root "lyanh\ghostform"
$okG = Test-Path (Join-Path $ghost "frames.json")
Say ("   이안 악령: {0} ({1:N1}분)" -f $(if ($okG) { "ok" } else { "안 됨 — lyanh\progress.txt · logs 를 봐요" }), ((Get-Date) - $s).TotalMinutes)
if (-not $okM -and -not $okG) { Finish "render-failed" }

# ---------------------------------------------------------------- 3) 모습 폴더로
Say "3/5 모습 폴더로 옮기기"
if ($okM) { [void](Copy-Render $marlene (Join-Path $Root "debimarlene\render\forms\marlene")) }
if ($okG) { [void](Copy-Render $ghost (Join-Path $Root "lyanh\render\forms\ghost")) }

# ---------------------------------------------------------------- 4) 미리 보기
Say "4/5 미리 보기 form-preview.zip"
$pv = Join-Path $Root "form-preview"
Remove-Item -Recurse -Force -Path $pv -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pv | Out-Null
foreach ($pair in @(@($okM, $marlene, "65_marlene"), @($okG, $ghost, "63_ghost"))) {
    $ok, $dir, $tag = $pair
    if (-not $ok) { continue }
    foreach ($f in "still_front.png", "still_back.png", "sheet_front.png", "actions.txt") {
        $p = Join-Path $dir $f
        if (Test-Path $p) { Copy-Item -Force -Path $p -Destination (Join-Path $pv ("{0}_{1}" -f $tag, $f)) }
    }
}
$zip = Join-Path $Root "form-preview.zip"
Remove-Item -Path $zip -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $pv "*") -DestinationPath $zip -CompressionLevel Fastest

# ---------------------------------------------------------------- 5) 묶기 (기본 그림 + 모습)
Say "5/5 묶기: 데비&마를렌 · 이안"
$src = Join-Path $Root "form1217\src"
Remove-Item -Recurse -Force -Path (Join-Path $Root "form1217") -ErrorAction SilentlyContinue
foreach ($n in "debimarlene", "lyanh") {
    $from = Join-Path $Root "$n\render"
    $to = Join-Path $src "$n\render"
    if (-not (Copy-Render $from $to)) { Say "   $n 기본 렌더가 없어요"; continue }
    $forms = Join-Path $from "forms"
    if (Test-Path $forms) {
        Get-ChildItem -Path $forms -Directory | ForEach-Object {
            [void](Copy-Render $_.FullName (Join-Path $to ("forms\" + $_.Name)))
        }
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
foreach ($spec in @(@("pack-form-n", "3"), @("pack-form-hd", "6"))) {
    $name, $k = $spec
    $o = Join-Path $Root "form1217\$name"
    Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
    $exe = $py[0]
    $rest = @($py | Select-Object -Skip 1)
    $a = @("-X", "utf8", "-I", "-B", $pack, $src, $o, "--k", $k, "--quality", "75", "--jobs", "$jobs", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
    if ($k -ne "3") { $a += "--fit" }
    Say "   묶기 k=$k → $name"
    & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
}
$zips = @(Get-ChildItem -Path $Root -Filter "*.zip" | Where-Object { $_.Name -match '^(pack-form-(n|hd)-\d+|form-preview)\.zip$' } | Sort-Object Name)
foreach ($z in $zips) { Say ("  {0} {1:N1}MB" -f $z.Name, ($z.Length / 1MB)) }
Say ("끝 ({0:N0}분) — Claude 가 form-preview.zip · pack-form-*.zip 을 가져가요" -f ((Get-Date) - $t0).TotalMinutes)
Finish "ok"
