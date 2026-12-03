# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 3차 검수 렌더 (SG 14:52 "유스티나 움직임 꺼내 주고 마이 채찍 들려 줘, 전부 추가 후 진행"):
# 유스티나 석궁 · 마이 채찍 · 클로에 니나 · 펜리르 꼬리 · 니아 의자 빼기 · 히스이 칼 3자루(SG 가 고름)
# → E:\er-render\preview-1203w3\<폴더>\. weaponcheck3-1203.bat 더블클릭 → 진행 weaponcheck3-1203.txt, 끝 weaponcheck3-1203-done.txt (10분쯤)

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Only = ""
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weaponcheck3-1203.txt"
$done = Join-Path $Root "weaponcheck3-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 폴더 이름, 모델 이름, 무기 (동작 이름의 무기 마디)
# 폴더, 모델 이름, 무기 (빈칸이면 --weapon 없이), 더 줄 인자
$jobs = @(
    @("justyna", "Justyna", "CrossBow", ""), @("mai", "Mai", "Whip", ""), @("chloe", "Chloe", "", ""),
    @("fenrir", "Fenrir", "Glove", ""), @("niah", "Niah", "", ""),
    @("hisui_sword01", "Hisui", "Sword01", "--attach WP_Hisui_S000_SP01_Sword01@R"),
    @("hisui_sword02", "Hisui", "Sword02", "--attach WP_Hisui_S000_SP02_Sword02@R"),
    @("hisui_sword03", "Hisui", "Sword03", "--attach WP_Hisui_S000_SP03_Sword03@R")
)
if ($Only) { $want = $Only.ToLower() -split ","; $jobs = @($jobs | Where-Object { $want -contains $_[0] }) }
$py = Join-Path $Root "scripts\render_er.py"
$t00 = Get-Date
foreach ($j in $jobs) {
    $dir = Join-Path $Root ($j[1].ToLower() + "\export\Animator")
    $out = Join-Path $Root ("preview-1203w3\" + $j[0])
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $t0 = Get-Date
    $bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--model-dir", "`"$dir`"", "--name", $j[1], "--skin", "S000",
        "--views", "front,back", "--out", "`"$out`"", "--engine", "EEVEE")
    if ($j[2]) { $bargs += @("--weapon", $j[2]) }
    if ($j[3]) { $bargs += @($j[3] -split " ") }
    $p = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $out "blender.txt") -RedirectStandardError (Join-Path $out "blender.err.txt")
    $cw = @(Get-Content -Path (Join-Path $out "blender.txt") -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "공용 무기|전용 무기|정한 무기|몸 모델 안의 무기|in-body-weapon|companion|still=" })
    $n = @(Get-ChildItem -Path $out -Recurse -Filter *.png -ErrorAction SilentlyContinue).Count
    Say ("{0} {1}: 코드 {2}, {3:N1}분, 그림 {4}장 {5}" -f $j[1], $j[2], $p.ExitCode, ((Get-Date) - $t0).TotalMinutes, $n, ($cw -join " "))
}
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say ("끝 ({0:N1}분) — Claude 가 결과를 가져가요" -f ((Get-Date) - $t00).TotalMinutes)
