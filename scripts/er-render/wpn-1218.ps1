# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-18 (wpn-1218.bat) — 자기 무기 · 데비&마를렌 동작 · 고르기(영입창) 그림 다시 렌더
#  SG 01:44 "세레스 모델링 크레이버 선택창 루치아 등 각종 개인 무기 제대로 들고있는지 (기본지급 소총 등이아닌 모델링에
#   포함된 자기무기)" · "캐릭터 선택창에서 각자 중앙에 서 있는지 지금은 좀 비스듬하게 서있어서 떠보인다" · "선택창 캐릭터
#   이미지 화질을 좀더 좋게 통일해" · 01:45 "데비앤마를렌은 캐릭터 선택창에서는 두명같이보이게" · 01:49 "데비 마를렌
#   사용하는 스킬이달라 그거확인해서 모션이랑 다시 따와" · 답 "전투 그림까지"
#  1) 자기 무기 13명 기본 렌더 (er_glb IN_BODY_WEAPONS · FOLLOW_WEAPONS: 로비 무기를 손에)
#  2) 데비 · 마를렌 기본 + 스킨, 스킬 동작을 조각 이어서 (Q = Skill01_01A + 01B …)
#  3) 고르기 그림 92장 × 2 (로비 서 있기 · 전투 서 있기, 정면 --pick-turn 0) — Claude 가 실험체마다 고름
#  4) 자기 무기 13명 스킨
#  5) 묶기 (보통 k=3 · 선명 k=6) + 고르기 그림 zip
#  진행 E:\er-render\wpn-1218.txt · 끝 wpn-1218-done.txt · 결과 pack-wpn-*.zip · pack-pick1218-*.zip
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE",
    [string]$Only = "",
    [switch]$SkipBase,
    [switch]$SkipTwins,
    [switch]$SkipPick,
    [switch]$SkipSkins
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "wpn-1218.txt"
$done = Join-Path $Root "wpn-1218-done.txt"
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
    $bl = Join-Path $logs ("blender-wpn-{0}-{1}.txt" -f $label, $stamp)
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
    Say ("   {0}: {1} ({2:N1}분) {3}" -f $label, $(if ($ok) { "ok" } else { "안 됨 — logs\blender-wpn-$label-*.txt" }), ((Get-Date) - $s).TotalMinutes, $info)
    return $ok
}

# characters.tsv: ER번호 · 이름 · 한국어 · 모델 · 무기
$chars = @()
foreach ($line in Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8) {
    if ($line -match "^\s*#" -or -not $line.Trim()) { continue }
    $c = $line -split "`t"
    $chars += [pscustomobject]@{ Code = [int]$c[0]; Name = $c[1]; Model = $(if ($c.Count -gt 3 -and $c[3]) { $c[3] } else { $c[1] }); Weapon = $(if ($c.Count -gt 4) { ($c[4] -split "\+")[0] } else { "" }) }
}
$skinRows = @{}
foreach ($line in Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8) {
    if ($line -match "^\s*#" -or -not $line.Trim()) { continue }
    $c = $line -split "`t"
    $skinRows[[int]$c[0]] = @([int]$c[5], [int]$c[6])
}
$ownCodes = @(91, 90, 37, 50, 89, 88, 71, 80, 62, 60, 76, 83, 46)
if ($Only) { $ownCodes = @($Only -split "," | ForEach-Object { [int]$_ }) }
function CharOf($code) { return $chars | Where-Object { $_.Code -eq $code } | Select-Object -First 1 }

$debiSlots = @(
    "idle=Debi_TwoHandSword_Wait",
    "attack=Debi_TwoHandSword_Atk01",
    "q=Debi_TwoHandSword_Skill01_01A+Debi_TwoHandSword_Skill01_01B",
    "w=Debi_TwoHandSword_Skill02A+Debi_TwoHandSword_Skill02B+Debi_TwoHandSword_Skill02C",
    "e=Debi_TwoHandSword_Skill03",
    "r=Debi_TwoHandSword_Skill04A+Debi_TwoHandSword_Skill04B",
    "death=Debi_Common_Death"
) -join ","
$marleneSlots = @(
    "idle=Marlene_Dualsword_wait",
    "attack=Marlene_Dualsword_Atk01",
    "q=Marlene_Dualsword_Skill01_01A+Marlene_Dualsword_Skill01_01B",
    "w=Marlene_Dualsword_Skill02A_Start+Marlene_Dualsword_Skill02A_Loop+Marlene_Dualsword_Skill02A_End",
    "e=Marlene_Dualsword_Skill03",
    "r=Marlene_Dualsword_Skill04A+Marlene_Dualsword_Skill04B",
    "death=Marlene_Common_Death"
) -join ","
$debiDir = Join-Path $Root "debimarlene\export\Animator"
$marleneDir = Join-Path $Root "marlene\export\Animator"
$debiSkinWeapons = Join-Path $skins "debimarlene\export\Animator"
$baseDone = @()
$skinDone = @()

# ---------------------------------------------------------------- 1) 자기 무기 13명 기본
if (-not $SkipBase) {
    Say ("1/5 자기 무기 기본 렌더 {0}명 (1명 3~6분)" -f $ownCodes.Count)
    foreach ($code in $ownCodes) {
        $c = CharOf $code
        if (-not $c) { continue }
        $dir = Join-Path $Root ("{0}\export\Animator" -f $c.Name.ToLower())
        if (Blend ("base-" + $c.Name) $dir $c.Model "S000" (Join-Path $Root ("{0}\render" -f $c.Name.ToLower())) @("--weapon", $c.Weapon)) {
            $baseDone += $c.Name.ToLower()
        }
    }
}

# ---------------------------------------------------------------- 2) 데비&마를렌
if (-not $SkipTwins) {
    Say "2/5 데비&마를렌 (스킬 동작 조각 잇기, 기본 + 스킨 진화1 S003 · 진화2 S002)"
    $dm = Join-Path $Root "debimarlene\render"
    if (Blend "debi" $debiDir "Debi" "S000" $dm @("--weapon", "TwoHandSword", "--slots", $debiSlots)) { $baseDone += "debimarlene" }
    [void](Blend "marlene" $marleneDir "Marlene" "S000" (Join-Path $dm "forms\marlene") @("--slots", $marleneSlots))
    foreach ($st in @(@(1, "S003"), @(2, "S002"))) {
        $stage, $tag = $st
        $out = Join-Path $skins ("debimarlene_s{0}\render" -f $stage)
        if (Blend ("debi-" + $tag) $debiDir "Debi" $tag $out @("--weapon", "TwoHandSword", "--dedicated-weapons", $debiSkinWeapons, "--slots", $debiSlots)) {
            $skinDone += ("debimarlene_s{0}" -f $stage)
            [void](Blend ("marlene-" + $tag) $marleneDir "Marlene" $tag (Join-Path $out "forms\marlene") @("--slots", $marleneSlots))
        }
    }
}

# ---------------------------------------------------------------- 3) 고르기 그림 (영입창)
$pickRoot = Join-Path $Root "pick1218"
if (-not $SkipPick) {
    Say "3/5 고르기 그림: 실험체마다 로비 서 있기 · 전투 서 있기 두 장 (정면, 1장 20~40초)"
    $list = @($chars | Where-Object { $_.Code -lt 900 })
    $list += [pscustomobject]@{ Code = 65; Name = "Marlene"; Model = "Marlene"; Weapon = "" }
    foreach ($c in $list) {
        $dir = if ($c.Name -eq "Marlene") { $marleneDir } else { Join-Path $Root ("{0}\export\Animator" -f $c.Name.ToLower()) }
        if (-not (Test-Path $dir)) { Say ("   {0}: 모델 폴더 없음" -f $c.Name); continue }
        $stem = "{0}_{1}" -f $c.Code, $c.Name
        $common = @("--views", "pick", "--pick-turn", "0", "--still-only", "1", "--size", "1024")
        if ($c.Weapon) { $common += @("--weapon", $c.Weapon) }
        # 로비 서 있기: 로비 무기 · 소품(Wp_Special)을 그대로 보이고 공용 무기는 안 붙여요 (ER 고르기 화면)
        $lobbyOut = Join-Path $pickRoot ("lobby\" + $stem)
        [void](Blend ("pick-lobby-" + $stem) $dir $c.Model "S000" $lobbyOut ($common + @("--pose", "lobby", "--own-weapon", "(?i)(^wp_special|weapon_special|_lobby$|_lobby_)", "--common-weapons", "0", "--dedicated-weapons", "0")) -NoSwap)
        # 전투 서 있기: 전투 그림과 같은 무기
        $battleOut = Join-Path $pickRoot ("battle\" + $stem)
        [void](Blend ("pick-battle-" + $stem) $dir $c.Model "S000" $battleOut $common -NoSwap)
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
        $zip = Join-Path $Root ("pack-pick1218-{0}.zip" -f $kind)
        Remove-Item -Path $zip -ErrorAction SilentlyContinue
        Compress-Archive -Path (Join-Path $pickRoot "zip-$kind\*") -DestinationPath $zip -CompressionLevel Fastest
        Say ("   {0} 고르기 그림 {1}장 → {2}" -f $kind, @(Get-ChildItem -Path $flat -Filter *.png).Count, $zip)
    }
}

# ---------------------------------------------------------------- 4) 자기 무기 13명 스킨
if (-not $SkipSkins) {
    Say "4/5 자기 무기 스킨 진화"
    foreach ($code in $ownCodes) {
        $c = CharOf $code
        if (-not $c -or -not $skinRows.ContainsKey($code)) { continue }
        $dir = Join-Path $skins ("{0}\export\Animator" -f $c.Name.ToLower())
        if (-not (Test-Path $dir)) { Say ("   {0}: 스킨 모델 폴더 없음" -f $c.Name); continue }
        for ($stage = 1; $stage -le 2; $stage++) {
            $sn = $skinRows[$code][$stage - 1]
            if ($sn -le 0) { continue }
            $tag = "S{0:D3}" -f $sn
            $folder = "{0}_s{1}" -f $c.Name.ToLower(), $stage
            if (Blend ("skin-" + $folder) $dir $c.Model $tag (Join-Path $skins "$folder\render") @("--weapon", $c.Weapon)) {
                $skinDone += $folder
            }
        }
    }
}

# ---------------------------------------------------------------- 5) 묶기
Say "5/5 묶기 (보통 k=3 · 선명 k=6)"
$py = $null
foreach ($cand in @("E:\AI\ComfyUI_windows_portable\python_embeded\python.exe", "py -3", "python", "python3")) {
    $parts = @($cand -split " ")
    $exe = $parts[0]
    if ($exe -like "*:\*" -and -not (Test-Path $exe)) { continue }
    if ($exe -notlike "*:\*" -and -not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $rest = @($parts | Select-Object -Skip 1)
    $check = & $exe @rest -c "import numpy; from PIL import features; print('ok' if features.check('webp') else 'no-webp')" 2>$null
    if ("$check".Trim() -eq "ok") { $py = $parts; break }
}
if (-not $py) { Say "numpy · Pillow(webp) 있는 파이썬을 못 찾았어요"; Finish "no-python" }
$pack = Join-Path $scripts "pack_render.py"
$work = Join-Path $Root "wpn1218"
Remove-Item -Recurse -Force -Path $work -ErrorAction SilentlyContinue
$jobsN = [Math]::Max(2, [Math]::Min(4, [Math]::Floor([Environment]::ProcessorCount / 2)))
$packs = @()
if ($baseDone.Count -gt 0) { $packs += , @("base", $Root, ($baseDone -join ",")) }
if ($skinDone.Count -gt 0) { $packs += , @("skin", $skins, ($skinDone -join ",")) }
foreach ($j in $packs) {
    $tag, $src, $onlyList = $j
    foreach ($spec in @(@("n", "3"), @("hd", "6"))) {
        $q, $k = $spec
        $name = "pack-wpn-$tag-$q"
        Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
        $exe = $py[0]
        $rest = @($py | Select-Object -Skip 1)
        $a = @("-X", "utf8", "-I", "-B", $pack, $src, (Join-Path $work $name), "--only", $onlyList, "--k", $k, "--quality", "75", "--jobs", "$jobsN", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
        if ($k -ne "3") { $a += "--fit" }
        Say "   묶기 $tag k=$k → $name ($onlyList)"
        & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
    }
}
Say ("끝 ({0:N0}분) 기본 {1} · 스킨 {2}" -f ((Get-Date) - $t0).TotalMinutes, ($baseDone -join ","), ($skinDone -join ","))
Finish "ok"
