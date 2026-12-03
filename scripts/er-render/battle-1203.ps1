# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 전투 배경 렌더 (render_battle.py) — 실험체가 설 땅에 맞춘 넓은 카메라 + 발판 + 깊이 그림
# battle-1203.bat 더블클릭 → 진행 E:\er-render\battle-1203.txt, 끝나면 battle-1203-done.txt, 결과 E:\er-render\maps\battle\

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Areas = "Alley",
    [string]$Yaws = "0,90,180,270",
    [string]$Fov = "60"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "battle-1203.txt"
$done = Join-Path $Root "battle-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8

function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$maps = Join-Path $Root "maps"
$out = Join-Path $maps "battle"
New-Item -ItemType Directory -Force -Path $out, (Join-Path $Root "logs") | Out-Null
$py = Join-Path $Root "scripts\render_battle.py"
$blog = Join-Path $Root ("logs\blender-battle-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
Say "전투 배경 렌더 시작 ($Areas, yaw $Yaws, 화각 $Fov)"
$t0 = Get-Date
$bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--glb-dir", "`"$(Join-Path $maps 'glb')`"",
    "--tex-dir", "`"$(Join-Path $maps 'tex')`"", "--out", "`"$out`"", "--areas", $Areas, "--yaws", $Yaws, "--fov", $Fov)
$p = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "er-battle" } |
    Select-Object -Last 12 | ForEach-Object { Say "   | $_" }
$n = @(Get-ChildItem -Path $out -Filter *.png -ErrorAction SilentlyContinue).Count
Say ("끝 (코드 {0}, {1:N1}분, 그림 {2}장)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes, $n)
if ($p.ExitCode -ne 0) { Get-Content -Path ($blog + ".err.txt") -Tail 12 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Say "   ! $_" } }
Set-Content -Path $done -Value "ok" -Encoding UTF8
