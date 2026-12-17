# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 그림 전체 재기 (audit-1217.bat)
#  SG 15:59 "크기맞추고 렌더 제대로 땅에붙어있는지 확인 (실험체 키에따라 비율 조정되게) · 상대팀으로 나오는 실험체들이 제대로 앞을 보고 있는지"
#  기본 · 스킨 진화 · 모습 그림 전부의 서 있기 키 · 머리 높이 · 얼굴 방향(앞모습 카메라와 각도)을 재요 → tmp\heights-all.tsv
#  진행 E:\er-render\audit-1217.txt (블렌더 출력) · 끝 E:\er-render\audit-1217-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe"
)
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
Remove-Item -Path (Join-Path $Root "audit-1217-done.txt") -ErrorAction SilentlyContinue
try { [System.Diagnostics.Process]::GetCurrentProcess().PriorityClass = "BelowNormal" } catch { }
$t0 = Get-Date
$a = @("-b", "--factory-startup", "--python", (Join-Path $scripts "measure_heights.py"), "--", "--all")
& $Blender @a 2>&1 | ForEach-Object { if ("$_" -match "^\[measure\]|done|Error|Traceback") { Add-Content -Path (Join-Path $Root "audit-1217.txt") -Value "$_" -Encoding UTF8 } }
Set-Content -Path (Join-Path $Root "audit-1217-done.txt") -Value ("ok {0:N0}분" -f ((Get-Date) - $t0).TotalMinutes) -Encoding UTF8
