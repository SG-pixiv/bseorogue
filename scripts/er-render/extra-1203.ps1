# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 움직이는 뼈가 있는 전용 무기 꺼내기 (SG 14:52 "유스티나 움직임 꺼내 줘", 11:12 "히스이 칼은 3개 다 보여 줘")
# 유스티나 기계 석궁 WP_Justyna_S000_SP02/SP03_Crossbow · 히스이 칼 WP_Hisui_S000_SP01_Sword01 · SP02_Sword02 · SP03_Sword03 는
# 이름에 _SP0N 이 들어 있어서 실험체 꺼내기(-Lean)에서 빠졌어요. Animator 로 무기 동작(WPA_…)까지 같이 꺼내서
# E:\er-render\weapons\dedicated 에 모아요. extra-1203.bat 더블클릭 → 진행 extra-1203.txt, 끝 extra-1203-done.txt (2분쯤)

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "extra-1203.txt"
$done = Join-Path $Root "extra-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$out = Join-Path $Root "weapons\animated"
$ded = Join-Path $Root "weapons\dedicated"
$tmp = Join-Path $Root "tmp"
Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $out, $ded, $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

$cli = Join-Path $Root "tools\AnimeStudio-er\AnimeStudio.CLI.exe"
$unpacked = Join-Path $Game "data.unity3d_unpacked\resources.assets"
$source = if (Test-Path $unpacked) { $unpacked } else { Join-Path $Game "data.unity3d" }
Say ("입력: {0}" -f $source)

$env:ER_LAZY = "1"
Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_RAW, Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE, Env:ER_DUMP_MATS, Env:ER_FBX -ErrorAction SilentlyContinue
$env:ER_ANIM_NAMES = "(?i)(Justyna|Hisui)"
$names = "(?i)^(WP_Justyna_S000_SP0[23]_Crossbow|WP_Hisui_S000_SP0[123]_Sword0[123])$"
$blog = Join-Path $Root ("logs\extra-export-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
Say "AnimeStudio: 유스티나 석궁 · 히스이 칼 꺼내기 시작"
$t0 = Get-Date
$argList = @("`"$source`"", "`"$out`"", "--game", "Normal", "--types", "Animator", "--names", "`"$names`"")
$p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $out -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Say ("AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "Error|Warning|Animator|export|clip" } |
    Select-Object -Last 30 | ForEach-Object { Say "   | $_" }
$files = @(Get-ChildItem -Path $out -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in ".glb", ".json", ".txt" })
foreach ($f in $files) {
    Copy-Item -Force -Path $f.FullName -Destination (Join-Path $ded $f.Name)
    Say ("   {0} ({1:N0} KB)" -f $f.Name, ($f.Length / 1KB))
}
Say ("파일 {0}개 → {1}" -f $files.Count, $ded)
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say "끝 — Claude 가 결과를 가져가요"
