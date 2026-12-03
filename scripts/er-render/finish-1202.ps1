# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-02 마무리 (한 번에): 지금 도는 맵 렌더가 끝나길 기다렸다가
#   1) 망토가 늘어나던 실험체(아비게일 · 츠바메) 렌더만 다시 (망토 뼈를 몸에 붙임)
#   2) 맵 배경을 땅 기준(실험체가 설 땅이 아래쪽, 넓은 화각으로 멀리)으로 렌더만 다시
#   3) 정리(cleanup) — 지울 목록을 보여 주고 y 를 눌러야 지워요
# finish-1202.bat 더블클릭. 진행: E:\er-render\finish-1202.txt

param([string]$Root = "E:\er-render")
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "finish-1202.txt"
function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Wait-Idle {
    $said = $false
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
                ($_.Name -match "^(powershell|pwsh)\.exe$" -and $_.CommandLine -match "run-all\.ps1|run-character\.ps1|map-export\.ps1") -or
                ($_.Name -eq "blender.exe") -or ($_.Name -eq "AnimeStudio.CLI.exe") })
        if ($busy.Count -eq 0) { return }
        if (-not $said) { Say "다른 렌더가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
        Start-Sleep -Seconds 30
    }
}

Say "시작"
Wait-Idle
Say "1) 아비게일 · 츠바메 렌더만 다시 (망토 · 장식 뼈를 몸에 붙임)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "run-all.ps1") -RenderOnly -Only "Abigail,Tsubame"
Say "2) 맵 배경 렌더만 다시 (땅 기준 · 넓은 화각)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "map-export.ps1") -RenderOnly -NoWait
Say "3) 정리"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "cleanup.ps1")
Say "끝 — Claude 에게 '마무리 끝났어' 라고 말해 주세요"
