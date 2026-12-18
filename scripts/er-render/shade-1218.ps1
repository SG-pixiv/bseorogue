# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-18 밤 (shade-1218.bat) — 전부 ER 칠하기로 다시 렌더
#  SG 21:01 "왜이렇게 실험체들이 이리에서보는거랑다르게 밋밋해보이지" → render_er.py ER 칠하기(그림 9장: Shade 그림자 색 ·
#   ShadowMask · 광택 · 금속 반사 · 림 라이트 · 부위 색 테두리). 21:08 견본(나딘) 보고 "견본이확실히 낫네 견본으로 가자"
#  render_er.py 기본이 이제 ER 칠하기라서, 예전 스크립트들과 같은 인자로 다시 렌더만 해요 (모양 · 키 · 발 자리는 그대로).
#  0) 시험 1장 (나딘 고르기 그림 → shade-test\still_pick.png)
#  1) 고르기(영입창) 그림 91명 × 2 (pick-1218b.ps1 그대로 → pack-pick1218b-*.zip)
#  2) 기본 91명 (run-character.ps1 -Lean -RenderOnly, run-all 과 같은 인자. 리오 · 알렉스 · 헤이즈 다른 무기 모습 포함)
#  3) 데비&마를렌 (wpn-1218 과 같은 조각 잇기, 기본 · 진화1 S003 · 진화2 S002 + 마를렌 모습)
#  4) 이안 악령 모습 (form-1217 과 같은 인자)
#  5) 보스 · 야생동물 12 (extras.tsv, 위클라인만 --lift auto)
#  6) 묶기: 기본 · 보스 (보통 k=3 · 선명 k=6)
#  7) 스킨 진화 (skins-1210.tsv, run-character.ps1 -Skins -RenderOnly) + 이안 악령 스킨
#  8) 묶기: 스킨
#  다시 켜면 이미 ER 칠하기로 된 것(actions.txt 의 shading er)은 건너뛰고 이어서 해요. 멈추기: E:\er-render\stop.txt
#  몇 명만: -Only Adriana,LiDailin (기본 · 스킨만, 고르기 그림은 -SkipPick). 이미 ER 칠하기로 된 것을 다시: -Redo,
#   묶음 이름 따로: -PackTag fix (pack-shade-fixbase-n-01.zip …)
#  진행 E:\er-render\shade-1218.txt · 끝 shade-1218-done.txt · 결과 pack-shade-*.zip
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE",
    [string]$Only = "",
    [switch]$SkipPick,
    [switch]$SkipBase,
    [switch]$SkipExtras,
    [switch]$SkipSkins,
    [switch]$Redo,
    # 고친 몇 명만 다시 할 때 묶음 이름 (pack-shade-<PackTag>base-…, PowerShell 은 변수 이름 대소문자를 안 가려서 $tag 와 다른 이름): 앞 실행의 묶음 zip 을 지우지 않게
    [string]$PackTag = ""
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "shade-1218.txt"
$done = Join-Path $Root "shade-1218-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Add-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path $done -Value ("{0} {1}" -f $state, (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    exit 0
}
function Stopped {
    if (Test-Path (Join-Path $Root "stop.txt")) { Say "stop.txt 가 있어서 여기서 멈춰요 (지우고 다시 켜면 이어서 해요)"; return $true }
    return $false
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
$runner = Join-Path $scripts "run-character.ps1"
$skins = Join-Path $Root "skins"
$stamp = (Get-Date).ToString("MMdd-HHmm")
if (-not (Test-Path $Blender)) { Say "블렌더가 없어요: $Blender"; Finish "no-blender" }
Say ("시작 (ER 칠하기 전체 다시 렌더){0}" -f $(if ($Only) { " — 몇 명만: $Only" } else { "" }))

# ER 칠하기로 이미 된 렌더인지 (render_er.py 가 actions.txt 에 'shading<TAB>er' 를 써요)
function Shaded($dir) {
    if ($Redo) { return $false }
    $act = Join-Path $dir "actions.txt"
    if (-not (Test-Path (Join-Path $dir "frames.json")) -or -not (Test-Path $act)) { return $false }
    return [bool](Select-String -Path $act -Pattern "^shading`ter" -Quiet)
}

# 새로 렌더한 것은 <out>_new 에 그리고, 잘 됐을 때만 원래 자리와 바꿔요 (원래 forms\ 는 옮겨 둬요) — wpn-1218 과 같아요
function Blend($label, $modelDir, $name, $skin, $out, [string[]]$extra, [switch]$NoSwap, [switch]$Model) {
    $s = Get-Date
    $new = if ($NoSwap) { $out } else { $out + "_new" }
    Remove-Item -Recurse -Force -Path $new -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $new | Out-Null
    if ($Model) {
        $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model", $modelDir, "--out", $new, "--engine", $Engine) + $extra
    } else {
        $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $modelDir, "--name", $name, "--skin", $skin,
            "--out", $new, "--engine", $Engine,
            "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", (Join-Path $Root "weapons\dedicated")) + $extra
    }
    $bl = Join-Path $logs ("blender-shade-{0}-{1}.txt" -f $label, $stamp)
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
    Say ("   {0}: {1} ({2:N1}분)" -f $label, $(if ($ok) { "ok" } else { "안 됨 — logs\blender-shade-$label-*.txt" }), ((Get-Date) - $s).TotalMinutes)
    return $ok
}

function RunChar([string[]]$extra) {
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Engine", $Engine) + $extra
    & powershell @argList | Out-Null
}

# characters.tsv: ER번호 · 이름 · 한국어 · 모델 · 무기
$chars = @()
foreach ($line in Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8) {
    if ($line -match "^\s*#" -or -not $line.Trim()) { continue }
    $c = $line -split "`t"
    $chars += [pscustomobject]@{
        Code = [int]$c[0]; Name = $c[1]; Ko = $c[2]
        Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" })
        Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" })
    }
}
$onlySet = @{}
if ($Only) { $Only -split "," | ForEach-Object { if ($_.Trim()) { $onlySet[$_.Trim().ToLower()] = $true } } }
function Wanted($name) { return ($onlySet.Count -eq 0) -or $onlySet.ContainsKey($name.ToLower()) }
function CharOf($code) { return $chars | Where-Object { $_.Code -eq $code } | Select-Object -First 1 }
function Eta($doneN, $leftN, $since) {
    if ($doneN -le 0) { return "" }
    $avg = ((Get-Date) - $since).TotalMinutes / $doneN
    return (" · 남은 {0}개, 약 {1:N0}분" -f $leftN, ($avg * $leftN))
}

# ---------------------------------------------------------------- 0) 시험 1장
$test = Join-Path $Root "shade-test"
if (-not $Only) {
    Say "0/8 시험 1장: 나딘 고르기 그림 (ER 칠하기가 EEVEE 에서도 되는지)"
    $n = CharOf 6
    $common = @("--views", "pick", "--pick-turn", "0", "--still-only", "1", "--size", "640")
    if ($n.Weapon) { $common += @("--weapon", ($n.Weapon -split "\+")[0]) }
    [void](Blend "test-nadine" (Join-Path $Root "nadine\export\Animator") $n.Name "S000" $test $common -NoSwap)
}

# ---------------------------------------------------------------- 1) 고르기 그림
$pickMark = Join-Path $Root "shade-1218-pick.txt"
if (-not $SkipPick -and -not $Only -and ($Redo -or -not (Test-Path $pickMark))) {
    Say "1/8 고르기(영입창) 그림 91명 × 2 (pick-1218b.ps1, 30~40분)"
    $s = Get-Date
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "pick-1218b.ps1") -Root $Root -Blender $Blender -Engine $Engine | Out-Null
    $st = if (Test-Path (Join-Path $Root "pick-1218b-done.txt")) { (Get-Content (Join-Path $Root "pick-1218b-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    if ($st -like "ok*") { Set-Content -Path $pickMark -Value ("ok " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8 }
    Say ("   고르기 그림: {0} ({1:N0}분) → pack-pick1218b-lobby.zip · pack-pick1218b-battle.zip" -f $st, ((Get-Date) - $s).TotalMinutes)
}
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 2) 기본 91명
$baseDone = @()
if (-not $SkipBase) {
    $list = @($chars | Where-Object { $_.Code -ne 65 -and (Wanted $_.Name) })
    Say ("2/8 기본 렌더 {0}명 (1명 3~5분)" -f $list.Count)
    $i = 0; $did = 0; $since = Get-Date
    foreach ($c in $list) {
        $i++
        if (Stopped) { Finish "stopped" }
        $work = Join-Path $Root $c.Name.ToLower()
        if (Shaded (Join-Path $work "render")) { $baseDone += $c.Name.ToLower(); continue }
        if (-not (Test-Path (Join-Path $work "export"))) { Say ("   {0}: 꺼낸 모델이 없어요" -f $c.Name); continue }
        $s = Get-Date
        $a = @("-Name", $c.Name, "-Lean", "-RenderOnly")
        if ($c.Model) { $a += @("-Model", $c.Model) }
        if ($c.Weapon) { $a += @("-Weapon", $c.Weapon) }
        RunChar $a
        $ok = Shaded (Join-Path $work "render")
        if ($ok) { $baseDone += $c.Name.ToLower() }
        $did++
        Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분){6}" -f $i, $list.Count, $c.Name, $c.Ko, $(if ($ok) { "ok" } else { "안 됨 — $($c.Name.ToLower())\progress.txt · logs" }), ((Get-Date) - $s).TotalMinutes, (Eta $did ($list.Count - $i) $since))
    }
}
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 3) 데비&마를렌 (wpn-1218 과 같은 인자)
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
$skinDone = @()
if (-not $SkipBase -and (Wanted "DebiMarlene")) {
    Say "3/8 데비&마를렌 (기본 · 진화1 S003 · 진화2 S002, 마를렌 모습까지)"
    $dm = Join-Path $Root "debimarlene\render"
    $okD = (Shaded $dm) -or (Blend "debi" $debiDir "Debi" "S000" $dm @("--weapon", "TwoHandSword", "--slots", $debiSlots))
    if ($okD) {
        $baseDone += "debimarlene"
        if (-not (Shaded (Join-Path $dm "forms\marlene"))) { [void](Blend "marlene" $marleneDir "Marlene" "S000" (Join-Path $dm "forms\marlene") @("--slots", $marleneSlots)) }
    }
    if (-not $SkipSkins) {
        foreach ($st in @(@(1, "S003"), @(2, "S002"))) {
            $stage, $tag = $st
            $out = Join-Path $skins ("debimarlene_s{0}\render" -f $stage)
            $ok = (Shaded $out) -or (Blend ("debi-" + $tag) $debiDir "Debi" $tag $out @("--weapon", "TwoHandSword", "--dedicated-weapons", $debiSkinWeapons, "--slots", $debiSlots))
            if ($ok) {
                $skinDone += ("debimarlene_s{0}" -f $stage)
                if (-not (Shaded (Join-Path $out "forms\marlene"))) { [void](Blend ("marlene-" + $tag) $marleneDir "Marlene" $tag (Join-Path $out "forms\marlene") @("--slots", $marleneSlots)) }
            }
        }
    }
}
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 4) 이안 악령 모습 (form-1217 과 같은 인자)
$ghostSlots = @(
    "idle=Lyanh_Ghost_OneHandSword_wait",
    "attack=Lyanh_Ghost_OneHandSword_atk01",
    "q=Lyanh_Ghost_OneHandSword_skill01",
    "w=Lyanh_Ghost_OneHandSword_skill02",
    "e=Lyanh_Ghost_OneHandSword_skill03_smash",
    "r=Lyanh_Ghost_Common_skill04_atk01"
) -join ","
$lyanhDir = Join-Path $Root "lyanh\export\Animator"
if (-not $SkipBase -and (Wanted "Lyanh")) {
    Say "4/8 이안 악령 모습"
    $g = Join-Path $Root "lyanh\render\forms\ghost"
    if (-not (Shaded $g)) { [void](Blend "ghost" $lyanhDir "Lyanh" "S000" $g @("--body", "Ghost..[45]", "--slots", $ghostSlots, "--common-weapons", "0", "--dedicated-weapons", "0")) }
}

# ---------------------------------------------------------------- 5) 보스 · 야생동물 (extras.tsv)
$exDone = @()
if (-not $SkipExtras -and -not $Only) {
    Say "5/8 보스 · 야생동물"
    foreach ($line in (Get-Content -Path (Join-Path $scripts "extras.tsv") -Encoding UTF8)) {
        if (-not $line.Trim() -or $line.StartsWith("#")) { continue }
        $c = $line.Split("`t")
        if ($c.Count -lt 6) { continue }
        if (Stopped) { Finish "stopped" }
        $model = Join-Path $Root ("bosses\" + $c[4])
        $out = Join-Path $Root ($c[1] + "\render")
        if (Shaded $out) { $exDone += $c[1]; continue }
        if (-not (Test-Path $model)) { Say ("   {0}: 모델이 없어요 ({1})" -f $c[2], $model); continue }
        $extra = @("--slots", $c[5])
        if ($c[0] -eq "904") { $extra += @("--lift", "auto") }
        if (Blend $c[1] $model "" "" $out $extra -Model) { $exDone += $c[1] }
    }
}

# ---------------------------------------------------------------- 묶기 (pack_render.py, wpn-1218 과 같은 설정)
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
$pack = Join-Path $scripts "pack_render.py"
$work = Join-Path $Root "shade1218"
$jobsN = [Math]::Max(2, [Math]::Min(4, [Math]::Floor([Environment]::ProcessorCount / 2)))
function Pack($tag, $src, [string[]]$names) {
    if (-not $py) { Say "   묶기 못 해요: numpy · Pillow(webp) 있는 파이썬이 없어요"; return }
    if ($names.Count -eq 0) { return }
    foreach ($spec in @(@("n", "3"), @("hd", "6"))) {
        $q, $k = $spec
        $name = "pack-shade-$PackTag$tag-$q"
        Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
        Remove-Item -Recurse -Force -Path (Join-Path $work $name) -ErrorAction SilentlyContinue
        $exe = $py[0]
        $rest = @($py | Select-Object -Skip 1)
        $a = @("-X", "utf8", "-I", "-B", $pack, $src, (Join-Path $work $name), "--only", ($names -join ","), "--k", $k, "--quality", "75", "--jobs", "$jobsN", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
        if ($k -ne "3") { $a += "--fit" }
        $s = Get-Date
        & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
        $zips = @(Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue)
        Say ("   묶기 {0} k={1}: {2}명 → {3}개 zip ({4:N1}MB, {5:N0}분)" -f $tag, $k, $names.Count, $zips.Count, (($zips | Measure-Object Length -Sum).Sum / 1MB), ((Get-Date) - $s).TotalMinutes)
    }
}
Say "6/8 묶기: 기본 · 보스"
Pack "base" $Root $baseDone
Pack "ex" $Root $exDone
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 7) 스킨 진화 (skins-1210.tsv)
if (-not $SkipSkins) {
    $rows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Code = [int]$c[0]; Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
    } | Where-Object { $_.Code -ne 65 -and (Wanted $_.Name) })
    $total = ($rows | ForEach-Object { [int]($_.S1 -gt 0) + [int]($_.S2 -gt 0) } | Measure-Object -Sum).Sum
    Say ("7/8 스킨 진화 {0}명 · {1}장 (1장 3~5분)" -f $rows.Count, $total)
    $i = 0; $did = 0; $since = Get-Date
    foreach ($r in $rows) {
        $i++
        if (Stopped) { Finish "stopped" }
        $names = @()
        if ($r.S1 -gt 0) { $names += ("{0}_s1" -f $r.Name.ToLower()) }
        if ($r.S2 -gt 0) { $names += ("{0}_s2" -f $r.Name.ToLower()) }
        $todo = @($names | Where-Object { -not (Shaded (Join-Path $skins "$_\render")) })
        if ($todo.Count -gt 0) {
            if (-not (Test-Path (Join-Path $skins ("{0}\export" -f $r.Name.ToLower())))) { Say ("   {0}: 꺼낸 스킨 모델이 없어요" -f $r.Name); continue }
            $s = Get-Date
            $a = @("-Name", $r.Name, "-RenderOnly", "-Skins", ("{0},{1}" -f $r.S1, $r.S2))
            if ($r.Model) { $a += @("-Model", $r.Model) }
            if ($r.Weapon) { $a += @("-Weapon", $r.Weapon) }
            RunChar $a
            $did++
            $okN = @($names | Where-Object { Shaded (Join-Path $skins "$_\render") }).Count
            Say ("   ({0}/{1}) {2} {3}: {4}/{5} ({6:N1}분){7}" -f $i, $rows.Count, $r.Name, $r.Ko, $okN, $names.Count, ((Get-Date) - $s).TotalMinutes, (Eta $did ($rows.Count - $i) $since))
        }
        foreach ($n in $names) { if (Shaded (Join-Path $skins "$n\render")) { $skinDone += $n } }
    }
    # 이안 악령 스킨 (skinform-1217 과 같은 인자) — 위 스킨 렌더가 render\ 를 새로 만들어서 forms\ghost 도 다시
    if (Wanted "Lyanh") {
        foreach ($st in @(@(1, "S002"), @(2, "S003"))) {
            $stage, $tag = $st
            $g = Join-Path $skins ("lyanh_s{0}\render\forms\ghost" -f $stage)
            if ((Test-Path (Join-Path $skins ("lyanh_s{0}\render\frames.json" -f $stage))) -and -not (Shaded $g)) {
                [void](Blend ("ghost-" + $tag) $lyanhDir "Lyanh" $tag $g @("--body", "^Lyanh_Ghost", "--slots", $ghostSlots, "--common-weapons", "0", "--dedicated-weapons", "0"))
            }
        }
    }
    Say "8/8 묶기: 스킨"
    Pack "skin" $skins $skinDone
}
Say ("끝 ({0:N0}분) 기본 {1}명 · 보스 {2} · 스킨 {3}장" -f ((Get-Date) - $t0).TotalMinutes, $baseDone.Count, $exDone.Count, $skinDone.Count)
Finish "ok"
