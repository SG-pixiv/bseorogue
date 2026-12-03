# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: characters.tsv 의 실험체를 차례로 꺼내고 렌더해요 (한 명씩 run-character.ps1 -Lean, 기본 스킨만).
#
#   run-all.bat 더블클릭. 91명 4~5시간쯤. 창을 닫으면 멈춰요.
#   E:\er-render\stop.txt 를 만들면 지금 사람까지 하고 멈춰요.
#   다시 켜면 끝난 사람(<이름>\batch.txt)은 건너뛰고 이어서 해요. 처음부터: -Redo, 몇 명만: -Only Jackie,Aya
#   렌더만 다시 (모델은 그대로): -RenderOnly  (render-all.bat)
#
# 진행: E:\er-render\all-progress.txt   요약: E:\er-render\all-result.tsv   한 명 결과: E:\er-render\<이름>\

param(
    [string]$Root = "E:\er-render",
    [string]$Only = "",
    [switch]$Redo,
    [switch]$RenderOnly,
    [string]$Engine = "EEVEE"
)

$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$tsv = Join-Path $scripts "characters.tsv"
$runner = Join-Path $scripts "run-character.ps1"
$progress = Join-Path $Root "all-progress.txt"
$result = Join-Path $Root "all-result.tsv"

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $progress -Value $line -Encoding UTF8
}

# 한 명 결과를 한 줄로: 상태 · 분 · 몸 · 무기 · 고른 동작
function Row($r) {
    $work = Join-Path $Root $r.Name.ToLower()
    $state = if (Test-Path (Join-Path $work "done.txt")) { (Get-Content (Join-Path $work "done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "-" }
    $batch = if (Test-Path (Join-Path $work "batch.txt")) { (Get-Content (Join-Path $work "batch.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "" }
    $body = ""; $weapon = @(); $picks = @(); $frames = 0
    $actions = Join-Path $work "render\actions.txt"
    if (Test-Path $actions) {
        foreach ($l in (Get-Content $actions -Encoding UTF8)) {
            $c = $l -split "`t"
            if ($c[0] -eq "body") { $body = $c[1] }
            elseif ($c[0] -eq "weapon") { $weapon += ($c[1] + "@" + ($c[2] -replace "^mount=", "")) }
            elseif ($c[0] -eq "pick") { $picks += ($c[1] + "=" + $c[2]) }
        }
    }
    $front = Join-Path $work "render\front"
    if (Test-Path $front) { $frames = @(Get-ChildItem -Path $front -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count }
    return ($r.No, $r.Name, $r.Ko, $state, $batch, $body, ($weapon -join " "), $frames, ($picks -join " ")) -join "`t"
}

function Write-Result($rows) {
    $lines = @("# ER번호`t이름`t한국어`t상태`t끝난 때`t몸 모델`t무기(손)`t앞 그림 수`t고른 동작")
    foreach ($r in $rows) { $lines += Row $r }
    Set-Content -Path $result -Value $lines -Encoding UTF8
}

$all = @(Get-Content $tsv -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ No = $c[0]; Name = $c[1]; Ko = $c[2]; Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" }); Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" }) }
    })
$rows = $all
if ($Only) {
    $want = @($Only -split "[,\s]+" | Where-Object { $_ })
    $rows = @($all | Where-Object { $want -contains $_.Name })
}
Remove-Item -Path (Join-Path $Root "stop.txt") -ErrorAction SilentlyContinue
Say ("시작: {0}명{1}{2}" -f $rows.Count, $(if ($RenderOnly) { " (렌더만)" } else { "" }), $(if ($Redo) { " (처음부터)" } else { "" }))

$t0 = Get-Date
$doneNow = 0
$i = 0
foreach ($r in $rows) {
    $i++
    if (Test-Path (Join-Path $Root "stop.txt")) { Say "stop.txt 가 있어서 여기서 멈춰요"; break }
    $work = Join-Path $Root $r.Name.ToLower()
    $mark = Join-Path $work "batch.txt"
    if (-not $Redo -and -not $RenderOnly -and (Test-Path $mark)) { continue }
    if ($RenderOnly -and -not (Test-Path (Join-Path $work "export"))) { Say "건너뜀 $($r.Name): 꺼낸 모델이 없어요"; continue }
    $drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
    if ($drive -and $drive.Free -lt 15GB) { Say ("{0} 드라이브 남은 공간이 15GB 아래라 멈춰요" -f $Root.Substring(0, 1)); break }

    $s = Get-Date
    Say ("({0}/{1}) {2} {3} 시작" -f $i, $rows.Count, $r.Name, $r.Ko)
    Remove-Item -Path $mark -ErrorAction SilentlyContinue
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-Lean", "-Engine", $Engine)
    if ($r.Model) { $argList += @("-Model", $r.Model) }
    if ($r.Weapon) { $argList += @("-Weapon", $r.Weapon) }
    if ($RenderOnly) { $argList += "-RenderOnly" }
    & powershell @argList
    $state = if (Test-Path (Join-Path $work "done.txt")) { (Get-Content (Join-Path $work "done.txt") -TotalCount 1 -Encoding UTF8).Trim() } else { "no-done" }
    $min = ((Get-Date) - $s).TotalMinutes
    if ($state -eq "ok") {
        Set-Content -Path $mark -Value ("ok " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
    }
    $doneNow++
    $avg = ((Get-Date) - $t0).TotalMinutes / $doneNow
    $left = @($rows | Select-Object -Skip $i | Where-Object { $RenderOnly -or $Redo -or -not (Test-Path (Join-Path (Join-Path $Root $_.Name.ToLower()) "batch.txt")) }).Count
    Say ("({0}/{1}) {2}: {3} ({4:N1}분) · 남은 {5}명, 약 {6:N0}분" -f $i, $rows.Count, $r.Name, $state, $min, $left, ($avg * $left))
    Write-Result $all
}

Write-Result $all
$okCount = @($all | Where-Object { Test-Path (Join-Path (Join-Path $Root $_.Name.ToLower()) "batch.txt") }).Count
Say ("끝: {0}명 중 {1}명 됨 ({2:N0}분). 요약 {3}" -f $all.Count, $okCount, ((Get-Date) - $t0).TotalMinutes, $result)
