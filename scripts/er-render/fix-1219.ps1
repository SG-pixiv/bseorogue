# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-19 새벽 (fix-1219.bat) — shade-1218 전체 다시 렌더 뒤, 고칠 것만 한 번에 다시
#  SG 02:18 "일단 렌더돌려야할거만 전부 한꺼번에정리해서 만들어놔 그거돌려놓게"
#  0) shade-1218 이 끝날 때까지 기다려요 (shade-1218-done.txt 가 생기면 시작). 그래서 지금 켜 둬도 돼요
#  1) 기본 다시: 리 다이린(쌍절곤) · 가넷(칼 뼈대를 손에) · 샬럿(후광 안 잘리게) · 제니(털 숄)
#     + actions.txt 무기 줄이 mount=none 인 실험체 (손 마운트가 없는 몸 → 이제 손 뼈 아래에 붙여요)
#     → shade-1218.ps1 -Only … -Redo -SkipPick -SkipSkins -SkipExtras -PackTag fix (pack-shade-fixbase-*.zip)
#  2) 영입창 다시: 10 리 다이린 · 15 시셀라 · 17 아드리아나 · 38 제니 · 73 샬럿 · 76 가넷 (고치기 전에 찍힘)
#     → pick-1218b.ps1 -Only (zip 은 91명 전부 다시 묶어요: pack-pick1218b-lobby.zip · battle.zip)
#  3) 스킨 진화: 고침 2차(render_er.py 가 actions.txt 에 'rules 1219' 를 써요) 전에 렌더된 것은 작게 시험 렌더
#     (앞 1장 128px, 1장 15초쯤)로 몸 모델 · 무기 · 숨긴 메시가 바뀌는지 보고, 바뀐 것만 다시 렌더
#     (다른 스킨 몸으로 그려진 니키 · 리 다이린 진화1 · 이바 · 하트 진화2, 바닥 소품, 나딘 진화2 석궁, 시셀라 윌슨 …).
#     다시 렌더해도 안 된 것(그 스킨 몸이 없음)은 fix-1219-removed.txt 에 적어요 → 가져올 때 그 칸은 기본 그림으로
#  4) 이안 악령 스킨 (lyanh_s1 · s2 를 다시 했으면 forms\ghost 도)
#  5) 묶기: pack-shade-fixskin-n · hd-*.zip
#  진행 E:\er-render\fix-1219.txt · 끝 fix-1219-done.txt · 멈추기 E:\er-render\stop.txt (지우고 다시 켜면 이어서)
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE",
    [switch]$NoWait
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "fix-1219.txt"
$done = Join-Path $Root "fix-1219-done.txt"
$removedList = Join-Path $Root "fix-1219-removed.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Add-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path $done -Value ("{0} {1}" -f $state, (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    Say "끝: $state"
    exit 0
}
function Stopped {
    if (Test-Path (Join-Path $Root "stop.txt")) { Say "stop.txt 가 있어서 여기서 멈춰요 (지우고 다시 켜면 이어서 해요)"; return $true }
    return $false
}
[Console]::OutputEncoding = [Text.Encoding]::UTF8
try { [System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal" } catch { }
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
if (-not (Select-String -Path $renderPy -Pattern "rules\\t1219" -Quiet)) { Say "render_er.py 가 고침 2차 전 것이에요 (scripts 폴더를 새 것으로)"; Finish "old-script" }

# ---------------------------------------------------------------- 0) shade-1218 기다리기
$shadeDone = Join-Path $Root "shade-1218-done.txt"
if (-not $NoWait -and -not (Test-Path $shadeDone)) {
    Say "0/5 지금 렌더(shade-1218)가 끝나길 기다려요 — 끝나면 바로 시작해요 (창은 그대로 두세요)"
    while (-not (Test-Path $shadeDone)) {
        if (Stopped) { Finish "stopped" }
        Start-Sleep -Seconds 60
    }
    Start-Sleep -Seconds 20
}
Say ("shade-1218: {0}" -f $(if (Test-Path $shadeDone) { (Get-Content $shadeDone -TotalCount 1 -Encoding UTF8).Trim() } else { "(안 기다림)" }))
$t0 = Get-Date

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

# ---------------------------------------------------------------- 1) 기본 다시
if (-not (Test-Path (Join-Path $Root "fix-1219-base.txt"))) {
    $base = @("LiDailin", "Garnet", "Charlotte", "Jenny")
    foreach ($c in $chars) {
        if ($c.Code -eq 65 -or $base -contains $c.Name) { continue }
        $act = Join-Path $Root ("{0}\render\actions.txt" -f $c.Name.ToLower())
        if ((Test-Path $act) -and (Select-String -Path $act -Pattern "^weapon`t.*`tmount=none`t" -Quiet)) { $base += $c.Name }
    }
    Say ("1/5 기본 다시 {0}명: {1} (1명 2~4분)" -f $base.Count, ($base -join ", "))
    $s = Get-Date
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "shade-1218.ps1") -Root $Root -Blender $Blender -Engine $Engine `
        -Only ($base -join ",") -Redo -SkipPick -SkipSkins -SkipExtras -PackTag fix | Out-Null
    $st = if (Test-Path $shadeDone) { (Get-Content $shadeDone -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    Say ("   기본: {0} ({1:N0}분) → pack-shade-fixbase-n · hd-*.zip (자세한 건 shade-1218.txt 끝부분)" -f $st, ((Get-Date) - $s).TotalMinutes)
    if ($st -like "ok*") { Set-Content -Path (Join-Path $Root "fix-1219-base.txt") -Value ("ok " + ($base -join ",")) -Encoding UTF8 }
}
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 2) 영입창 다시
if (-not (Test-Path (Join-Path $Root "fix-1219-pick.txt"))) {
    Say "2/5 영입창 다시: 10 · 15 · 17 · 38 · 73 · 76 (6명 × 2, 10분쯤)"
    $s = Get-Date
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "pick-1218b.ps1") -Root $Root -Blender $Blender -Engine $Engine -Only "10,15,17,38,73,76" | Out-Null
    $pd = Join-Path $Root "pick-1218b-done.txt"
    $st = if (Test-Path $pd) { (Get-Content $pd -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    Say ("   영입창: {0} ({1:N0}분) → pack-pick1218b-lobby.zip · battle.zip (91명 전부)" -f $st, ((Get-Date) - $s).TotalMinutes)
    if ($st -like "ok*") { Set-Content -Path (Join-Path $Root "fix-1219-pick.txt") -Value "ok" -Encoding UTF8 }
}
if (Stopped) { Finish "stopped" }

# ---------------------------------------------------------------- 3) 스킨 진화
function NewRules($dir) {
    $act = Join-Path $dir "actions.txt"
    return (Test-Path (Join-Path $dir "frames.json")) -and (Test-Path $act) -and [bool](Select-String -Path $act -Pattern "^rules`t1219" -Quiet)
}
# 몸 모델 · 무기 · 숨긴 메시 · 뼈대 마운트 줄 (시험 렌더와 비교)
function Sig($act) {
    if (-not (Test-Path $act)) { return @() }
    return @(Get-Content $act -Encoding UTF8 | Where-Object { $_ -match "^(model|weapon|hidden|tidy|mount-rig)`t" } | Sort-Object -Unique)
}
function ModelDir($name) {
    $g = Get-ChildItem -Path (Join-Path $skins ("{0}\export" -f $name.ToLower())) -Recurse -Filter *.glb -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($g) { return (Split-Path -Parent $g.FullName) } else { return $null }
}
function RunChar([string[]]$extra) {
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Engine", $Engine) + $extra
    & powershell @argList | Out-Null
}

$rows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
    $c = $_ -split "`t"
    [pscustomobject]@{ Code = [int]$c[0]; Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
} | Where-Object { $_.Code -ne 65 })
$checkDir = Join-Path $tmp "fix1219"
$redo = @{}
$checkN = 0
Say ("3/5 스킨 진화: 고침 2차 전에 렌더된 것을 시험 렌더로 확인 ({0}명)" -f $rows.Count)
foreach ($r in $rows) {
    if (Stopped) { Finish "stopped" }
    $md = ModelDir $r.Name
    if (-not $md) { continue }
    $match = if ($r.Model) { $r.Model } else { $r.Name }
    $w = if ($r.Weapon) { ($r.Weapon -split "\+")[0].Trim() } else { "" }
    $stages = @()
    foreach ($st in @(@(1, $r.S1), @(2, $r.S2))) {
        $stage, $sn = $st
        if ($sn -le 0) { continue }
        $dir = Join-Path $skins ("{0}_s{1}\render" -f $r.Name.ToLower(), $stage)
        if (NewRules $dir) { continue }
        $out = Join-Path $checkDir ("{0}_s{1}" -f $r.Name.ToLower(), $stage)
        Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force -Path $out | Out-Null
        $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $md, "--name", $match, "--skin", ("S{0:D3}" -f $sn),
            "--out", $out, "--engine", $Engine, "--still-only", "1", "--views", "front", "--size", "128",
            "--common-weapons", (Join-Path $Root "weapons\glb"), "--dedicated-weapons", (Join-Path $Root "weapons\dedicated"))
        if ($w) { $a += @("--weapon", $w) }
        & $Blender @a *> (Join-Path $logs ("blender-fix1219-check-{0}_s{1}.txt" -f $r.Name.ToLower(), $stage))
        $checkN++
        $old = Sig (Join-Path $dir "actions.txt")
        $new = Sig (Join-Path $out "actions.txt")
        # 둘 다 없음 = 그 스킨 몸이 원래 없음 (제니) → 그대로. 한쪽만 있으면 바뀐 것 (빈 배열은 Compare-Object 가 못 받아요)
        if ($old.Count -eq 0 -and $new.Count -eq 0) { continue }
        $why = @()
        if ($old.Count -eq 0 -or $new.Count -eq 0) {
            $changed = $true
            $why = @($(if ($new.Count -eq 0) { "새 시험 렌더 안 됨 (그 스킨 몸 없음)" } else { "예전엔 안 됐는데 이제 됨" }))
        } else {
            $diff = @(Compare-Object -ReferenceObject $old -DifferenceObject $new)
            $changed = $diff.Count -gt 0
            $why = @($diff | Where-Object { $_.SideIndicator -eq "=>" } | ForEach-Object { ($_.InputObject -split "`t")[0..1] -join " " } | Select-Object -First 3)
        }
        if ($changed) {
            $stages += $stage
            Say ("   {0} {1} 진화{2}: 바뀜 → 다시 렌더 ({3})" -f $r.Name, $r.Ko, $stage, $(if ($why) { $why -join " | " } else { "숨긴 메시가 줄어듦" }))
        }
    }
    if ($stages.Count -gt 0) { $redo[$r.Name] = $stages }
}
$redoN = ($redo.Values | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
Say ("   시험 {0}장 · 다시 렌더 {1}명 {2}장 ({3:N0}분)" -f $checkN, $redo.Count, $redoN, ((Get-Date) - $t0).TotalMinutes)

$skinDone = @()
$removed = @()
$i = 0; $since = Get-Date
foreach ($r in $rows) {
    if (-not $redo.ContainsKey($r.Name)) { continue }
    if (Stopped) { Finish "stopped" }
    $i++
    $st = $redo[$r.Name]
    $s1 = if ($st -contains 1) { $r.S1 } else { 0 }
    $s2 = if ($st -contains 2) { $r.S2 } else { 0 }
    $s = Get-Date
    $a = @("-Name", $r.Name, "-RenderOnly", "-Skins", ("{0},{1}" -f $s1, $s2))
    if ($r.Model) { $a += @("-Model", $r.Model) }
    if ($r.Weapon) { $a += @("-Weapon", $r.Weapon) }
    RunChar $a
    $res = @()
    foreach ($stage in $st) {
        $n = "{0}_s{1}" -f $r.Name.ToLower(), $stage
        if (NewRules (Join-Path $skins "$n\render")) { $skinDone += $n; $res += "진화$stage ok" }
        else { $removed += $n; $res += "진화$stage 안 됨(기본 그림으로)" }
    }
    $left = $redo.Count - $i
    $avg = ((Get-Date) - $since).TotalMinutes / $i
    Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분 · 남은 {6}명, 약 {7:N0}분)" -f $i, $redo.Count, $r.Name, $r.Ko, ($res -join ", "), ((Get-Date) - $s).TotalMinutes, $left, ($avg * $left))
}
Set-Content -Path $removedList -Value ($removed -join "`r`n") -Encoding UTF8
if ($removed.Count -gt 0) { Say ("   다시 렌더가 안 된 칸 (가져올 때 빼요): {0}" -f ($removed -join ", ")) }

# ---------------------------------------------------------------- 4) 이안 악령 스킨
$ghostSlots = @(
    "idle=Lyanh_Ghost_OneHandSword_wait",
    "attack=Lyanh_Ghost_OneHandSword_atk01",
    "q=Lyanh_Ghost_OneHandSword_skill01",
    "w=Lyanh_Ghost_OneHandSword_skill02",
    "e=Lyanh_Ghost_OneHandSword_skill03_smash",
    "r=Lyanh_Ghost_Common_skill04_atk01"
) -join ","
foreach ($st in @(@(1, "S002"), @(2, "S003"))) {
    $stage, $tag = $st
    $n = "lyanh_s$stage"
    if ($skinDone -notcontains $n) { continue }
    $g = Join-Path $skins "$n\render\forms\ghost"
    if (NewRules $g) { continue }
    Say "4/5 이안 악령 모습 진화$stage"
    Remove-Item -Recurse -Force -Path $g -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $g | Out-Null
    $a = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", (Join-Path $Root "lyanh\export\Animator"), "--name", "Lyanh", "--skin", $tag,
        "--out", $g, "--engine", $Engine, "--body", "^Lyanh_Ghost", "--slots", $ghostSlots, "--common-weapons", "0", "--dedicated-weapons", "0")
    & $Blender @a *> (Join-Path $logs ("blender-fix1219-ghost-{0}-{1}.txt" -f $tag, $stamp))
    Say ("   이안 악령 {0}: {1}" -f $tag, $(if (Test-Path (Join-Path $g "frames.json")) { "ok" } else { "안 됨" }))
}

# ---------------------------------------------------------------- 5) 묶기 (shade-1218 과 같은 설정)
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
if ($skinDone.Count -gt 0) {
    Say ("5/5 묶기: 스킨 {0}장" -f $skinDone.Count)
    if (-not $py) { Say "   묶기 못 해요: numpy · Pillow(webp) 있는 파이썬이 없어요"; Finish "no-python" }
    foreach ($spec in @(@("n", "3"), @("hd", "6"))) {
        $q, $k = $spec
        $name = "pack-shade-fixskin-$q"
        Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue | Remove-Item -Force
        Remove-Item -Recurse -Force -Path (Join-Path $work $name) -ErrorAction SilentlyContinue
        $exe = $py[0]
        $rest = @($py | Select-Object -Skip 1)
        $a = @("-X", "utf8", "-I", "-B", $pack, $skins, (Join-Path $work $name), "--only", ($skinDone -join ","), "--k", $k, "--quality", "75", "--jobs", "$jobsN", "--no-preview", "--zip", (Join-Path $Root $name), "--zip-mb", "300")
        if ($k -ne "3") { $a += "--fit" }
        $s = Get-Date
        & $exe @rest @a 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding UTF8 }
        $zips = @(Get-ChildItem -Path $Root -Filter "$name-*.zip" -ErrorAction SilentlyContinue)
        Say ("   묶기 스킨 k={0}: {1}장 → {2}개 zip ({3:N1}MB, {4:N0}분)" -f $k, $skinDone.Count, $zips.Count, (($zips | Measure-Object Length -Sum).Sum / 1MB), ((Get-Date) - $s).TotalMinutes)
    }
}
Remove-Item -Recurse -Force -Path $checkDir -ErrorAction SilentlyContinue
Say ("다 끝났어요 ({0:N0}분): 스킨 다시 {1}장 · 안 된 칸 {2}개 — Claude 에게 '끝났어' 라고 말해 주세요" -f ((Get-Date) - $t0).TotalMinutes, $skinDone.Count, $removed.Count)
Finish "ok"
