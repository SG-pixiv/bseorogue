# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 공용 무기 검수 렌더 (SG 11:12 "무기 모델링 오류 없게 확실히 검수해서 캐릭터에 붙여")
# 무기 종류마다 그 무기를 드는 실험체 한 명씩 앞 · 뒤 전체 동작을 렌더 → E:\er-render\preview-1203w\<이름>\
# (게임 그림 폴더는 안 건드려요). weaponcheck-1203.bat 더블클릭 → 진행 weaponcheck-1203.txt, 끝 weaponcheck-1203-done.txt

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Only = ""
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weaponcheck-1203.txt"
$done = Join-Path $Root "weaponcheck-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 폴더 이름, 모델 이름, 무기 (동작 이름의 무기 마디)
$jobs = @(
    @("aya", "Aya", "Snipe"), @("jackie", "Jackie", "Axe"), @("isol", "Isol", "Gun"), @("silvia", "Silvia", "Pistol"),
    @("fiora", "Fiora", "Rapier"), @("magnus", "Magnus", "Hammer"), @("yuki", "Yuki", "2Hand"), @("cathy", "Cathy", "OneHandSword"),
    @("xiukai", "Xiukai", "Spear"), @("lenox", "Lenox", "Whip"), @("adela", "Adela", "Bat"), @("hyejin", "Hyejin", "Bow"),
    @("justyna", "Justyna", "CrossBow"), @("hart", "Hart", "Guitar")
)
if ($Only) { $want = $Only.ToLower() -split ","; $jobs = @($jobs | Where-Object { $want -contains $_[0] }) }
$py = Join-Path $Root "scripts\render_er.py"
$t00 = Get-Date
foreach ($j in $jobs) {
    $dir = Join-Path $Root ($j[0] + "\export\Animator")
    $out = Join-Path $Root ("preview-1203w\" + $j[0])
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $t0 = Get-Date
    $bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--model-dir", "`"$dir`"", "--name", $j[1], "--skin", "S000",
        "--weapon", $j[2], "--views", "front,back", "--out", "`"$out`"", "--engine", "EEVEE")
    $p = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $out "blender.txt") -RedirectStandardError (Join-Path $out "blender.err.txt")
    $cw = @(Get-Content -Path (Join-Path $out "blender.txt") -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "공용 무기" })
    $n = @(Get-ChildItem -Path $out -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count
    Say ("{0} {1}: 코드 {2}, {3:N1}분, 그림 {4}장 {5}" -f $j[1], $j[2], $p.ExitCode, ((Get-Date) - $t0).TotalMinutes, $n, ($cw -join " "))
}
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say ("끝 ({0:N1}분) — Claude 가 결과를 가져가요" -f ((Get-Date) - $t00).TotalMinutes)
