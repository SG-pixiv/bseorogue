# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10: 스킨 진화 렌더 (SG 1순위, 엑셀 12-04 "스킨 진화 1 · 2"). skins-1210.tsv 의 91명 × 진화 1 · 2 스킨
#  한 명씩: 그 스킨 모델만 꺼내기(AnimeStudio) → 블렌더 렌더 (run-character.ps1 -Skins 3,5)
#  → 다 끝나면 묶기 (E:\er-render\skins → E:\er-render\pack-skins\ · pack-skins.zip)
#
#   skins-1210.bat 더블클릭. 4~6시간쯤. 창을 닫으면 멈춰요.
#   E:\er-render\stop.txt 를 만들면 지금 사람까지 하고 멈춰요. 다시 켜면 끝난 사람(skins\<이름>\batch.txt)은 건너뛰어요
#   몇 명만: -Only Jackie,Aya     묶기만: -PackOnly
#
# 진행: E:\er-render\skins-progress.txt   요약: E:\er-render\skins-result.tsv   끝: E:\er-render\skins-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Only = "",
    [switch]$Redo,
    [switch]$PackOnly,
    [string]$Engine = "EEVEE"
)

$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$tsv = Join-Path $scripts "skins-1210.tsv"
$runner = Join-Path $scripts "run-character.ps1"
$base = Join-Path $Root "skins"
$progress = Join-Path $Root "skins-progress.txt"
$result = Join-Path $Root "skins-result.tsv"
$doneFile = Join-Path $Root "skins-1210-done.txt"
New-Item -ItemType Directory -Force -Path $base | Out-Null
Remove-Item -Path $doneFile -ErrorAction SilentlyContinue

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $progress -Value $line -Encoding UTF8
}

# 한 단계 결과 한 줄: 상태 · 몸 · 무기 · 앞 그림 수 · 고른 동작
function Row($r, $stage, $skin) {
    $dir = Join-Path $base ("{0}_s{1}" -f $r.Name.ToLower(), $stage)
    $state = if (Test-Path (Join-Path $dir "done.txt")) { (Get-Content (Join-Path $dir "done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "-" }
    $body = ""; $weapon = @(); $picks = @(); $frames = 0
    $actions = Join-Path $dir "render\actions.txt"
    if (Test-Path $actions) {
        foreach ($l in (Get-Content $actions -Encoding UTF8)) {
            $c = $l -split "`t"
            if ($c[0] -eq "body") { $body = $c[1] }
            elseif ($c[0] -eq "weapon") { $weapon += ($c[1] + "@" + ($c[2] -replace "^mount=", "")) }
            elseif ($c[0] -eq "pick") { $picks += ($c[1] + "=" + $c[2]) }
        }
    }
    $front = Join-Path $dir "render\front"
    if (Test-Path $front) { $frames = @(Get-ChildItem -Path $front -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count }
    return ($r.No, $r.Name, $r.Ko, $stage, $skin, $state, $body, ($weapon -join " "), $frames, ($picks -join " ")) -join "`t"
}

function Write-Result($rows) {
    $lines = @("# ER번호`t이름`t한국어`t진화`t스킨`t상태`t몸 모델`t무기(손)`t앞 그림 수`t고른 동작")
    foreach ($r in $rows) {
        if ($r.S1 -gt 0) { $lines += Row $r 1 $r.S1 }
        if ($r.S2 -gt 0) { $lines += Row $r 2 $r.S2 }
    }
    Set-Content -Path $result -Value $lines -Encoding UTF8
}

$all = @(Get-Content $tsv -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ No = $c[0]; Name = $c[1]; Ko = $c[2]; Model = $c[3].Trim(); Weapon = $c[4].Trim(); S1 = [int]$c[5]; S2 = [int]$c[6] }
    })
$rows = $all
if ($Only) {
    $want = @($Only -split "[,\s]+" | Where-Object { $_ })
    $rows = @($all | Where-Object { $want -contains $_.Name })
}
Remove-Item -Path (Join-Path $Root "stop.txt") -ErrorAction SilentlyContinue
$stopped = $false

if (-not $PackOnly) {
    Say ("시작: {0}명 · 스킨 {1}개{2}" -f $rows.Count, (@($rows | ForEach-Object { @($_.S1, $_.S2) | Where-Object { $_ -gt 0 } }).Count), $(if ($Redo) { " (처음부터)" } else { "" }))
    $t0 = Get-Date
    $doneNow = 0
    $i = 0
    foreach ($r in $rows) {
        $i++
        if (Test-Path (Join-Path $Root "stop.txt")) { Say "stop.txt 가 있어서 여기서 멈춰요"; $stopped = $true; break }
        $work = Join-Path $base $r.Name.ToLower()
        $mark = Join-Path $work "batch.txt"
        if (-not $Redo -and (Test-Path $mark)) { continue }
        $drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
        if ($drive -and $drive.Free -lt 15GB) { Say ("{0} 드라이브 남은 공간이 15GB 아래라 멈춰요" -f $Root.Substring(0, 1)); $stopped = $true; break }

        $s = Get-Date
        $skins = "{0},{1}" -f $r.S1, $r.S2
        Say ("({0}/{1}) {2} {3} 시작 (스킨 {4})" -f $i, $rows.Count, $r.Name, $r.Ko, $skins)
        $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-Skins", $skins, "-Engine", $Engine)
        if ($r.Model) { $argList += @("-Model", $r.Model) }
        if ($r.Weapon) { $argList += @("-Weapon", $r.Weapon) }
        & powershell @argList
        $state = if (Test-Path (Join-Path $work "done.txt")) { (Get-Content (Join-Path $work "done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
        $min = ((Get-Date) - $s).TotalMinutes
        # 안 된 것도 표시해서 다시 켤 때 건너뛰어요 (모델이 없는 스킨은 다시 해도 같아요) — 다시: -Redo -Only 이름
        Set-Content -Path $mark -Value ("$state " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
        $doneNow++
        $avg = ((Get-Date) - $t0).TotalMinutes / $doneNow
        $left = @($rows | Select-Object -Skip $i | Where-Object { $Redo -or -not (Test-Path (Join-Path (Join-Path $base $_.Name.ToLower()) "batch.txt")) }).Count
        Say ("({0}/{1}) {2}: {3} ({4:N1}분) · 남은 {5}명, 약 {6:N0}분" -f $i, $rows.Count, $r.Name, $state, $min, $left, ($avg * $left))
        Write-Result $all
    }
    Write-Result $all
    $okStages = @(Get-Content $result -Encoding UTF8 | Where-Object { $_ -match "`tok S\d+`t" }).Count
    Say ("렌더 끝: 스킨 {0}개 됨 ({1:N0}분). 요약 {2}" -f $okStages, ((Get-Date) - $t0).TotalMinutes, $result)
}

if ($stopped) {
    Set-Content -Path $doneFile -Value ("멈춤 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    exit 0
}

# 묶기: 실험체 렌더와 같은 규칙 (발 기준점 · 그림자, 12-10) → 번호 1000 · 2000 + ER 번호
Say "묶기 시작: $base → $(Join-Path $Root 'pack-skins')"
# -Only 로 몇 명만 다시 했으면 그 사람 폴더만 다시 묶어요 (나머지 묶음은 pack-skins 에 그대로, zip 은 전부)
$packOnly = if ($Only) { (@($rows | ForEach-Object { $n = $_.Name.ToLower(); "${n}_s1"; "${n}_s2" }) -join ",") } else { "" }
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src $base -Name "pack-skins" -Only $packOnly
$packState = if (Test-Path (Join-Path $Root "pack-skins-done.txt")) { (Get-Content (Join-Path $Root "pack-skins-done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "?" }
Say "묶기 끝: $packState"
Set-Content -Path $doneFile -Value ("끝 $packState " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
