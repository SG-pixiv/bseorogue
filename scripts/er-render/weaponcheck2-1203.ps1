# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 2차 무기 검수 렌더: 1차 검수에서 찾은 것을 고친 뒤 (전용 무기 이름 규칙 · 몸 안 무기 · 전용 무기 꺼내기 ·
# 톤파 · 글러브 · 표창 · 투척 공용 무기) 그 실험체들만 앞 · 뒤 전체 동작 → E:\er-render\preview-1203w2\<이름>\
# weaponcheck2-1203.bat 더블클릭 → 진행 weaponcheck2-1203.txt, 끝 weaponcheck2-1203-done.txt (20분쯤)

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Only = ""
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weaponcheck2-1203.txt"
$done = Join-Path $Root "weaponcheck2-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 폴더 이름, 모델 이름, 무기 (동작 이름의 무기 마디)
$jobs = @(
    @("lenox", "Lenox", "Whip"), @("rozzi", "Rozzi", "Pistol"), @("tia", "Tia", "Bat"), @("bernice", "Bernice", "Snipe"),
    @("alex", "Alex", "Pistol"), @("adela", "Adela", "Bat"), @("fiora", "Fiora", "Rapier"), @("cathy", "Cathy", "OneHandSword"),
    @("markus", "Markus", "Axe"), @("lyanh", "Lyanh", "Human"), @("priya", "Priya", "Guitar"), @("camilo", "Camilo", "Rapier"),
    @("adriana", "Adriana", "Throw"), @("justyna", "Justyna", "CrossBow"), @("mai", "Mai", "Whip"), @("jan", "Jan", "Tonfa"),
    @("hyunwoo", "Hyunwoo", "Glove"), @("sissela", "Sissela", "Shriken"), @("zahir", "Zahir", "Throw")
)
if ($Only) { $want = $Only.ToLower() -split ","; $jobs = @($jobs | Where-Object { $want -contains $_[0] }) }
$py = Join-Path $Root "scripts\render_er.py"
$t00 = Get-Date
foreach ($j in $jobs) {
    $dir = Join-Path $Root ($j[0] + "\export\Animator")
    $out = Join-Path $Root ("preview-1203w2\" + $j[0])
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $t0 = Get-Date
    $bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--model-dir", "`"$dir`"", "--name", $j[1], "--skin", "S000",
        "--weapon", $j[2], "--views", "front,back", "--out", "`"$out`"", "--engine", "EEVEE")
    $p = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $out "blender.txt") -RedirectStandardError (Join-Path $out "blender.err.txt")
    $cw = @(Get-Content -Path (Join-Path $out "blender.txt") -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "공용 무기|전용 무기|정한 무기|몸 모델 안의 무기|in-body-weapon" })
    $n = @(Get-ChildItem -Path $out -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count
    Say ("{0} {1}: 코드 {2}, {3:N1}분, 그림 {4}장 {5}" -f $j[1], $j[2], $p.ExitCode, ((Get-Date) - $t0).TotalMinutes, $n, ($cw -join " "))
}
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say ("끝 ({0:N1}분) — Claude 가 결과를 가져가요" -f ((Get-Date) - $t00).TotalMinutes)
