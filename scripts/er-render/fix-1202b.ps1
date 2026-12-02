# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-02 밤 두 번째 (fix-1202 뒤, 한 시간쯤): fix-1202b.bat 더블클릭. 진행: E:\er-render\fix-1202b.txt
#   1) 렌더만 다시: 설린(찻잔만 든 모델을 골라 빈 그림) · 미르카(땅 소품 모델을 골라 12장) — 몸이 든 모델만 후보로 고침
#      + 유민 (로비 구름이 몸 옆에 남음 → 숨김)
#   2) 묶기: 설린 · 미르카 + 알렉스(무기 4가지, fix-1202 에서 빠짐) + 아비게일 · 데비 · 유민(묶음이 4096 넘음 → 폭 넓혀 다시)
#   3) 맵 21곳: 꺼내기 + 건물 색(텍스처 배열) + 렌더 → maps\render.zip (map-export.ps1)
# 끝나면 Claude 에게 "fix-1202b 끝났어" 라고 말해 주세요.

param([string]$Root = "E:\er-render")
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "fix-1202b.txt"
Remove-Item -Path (Join-Path $Root "fix-1202b-done.txt") -ErrorAction SilentlyContinue
function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Wait-Idle {
    $said = $false
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
                ($_.Name -match "^(powershell|pwsh)\.exe$" -and $_.CommandLine -match "run-all\.ps1|run-character\.ps1|map-export\.ps1|pack-render\.ps1|fix-1202\.ps1") -or
                ($_.Name -eq "blender.exe") -or ($_.Name -eq "AnimeStudio.CLI.exe") })
        if ($busy.Count -eq 0) { return }
        if (-not $said) { Say "다른 렌더가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
        Start-Sleep -Seconds 30
    }
}

Say "시작"
Wait-Idle
Say "1) 렌더만 다시: 설린 · 미르카 · 유민"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "run-all.ps1") -RenderOnly -Only "Xuelin,Mirka,YuMin"
Say "2) 묶기: 설린 · 미르카 · 알렉스 · 아비게일 · 데비 · 유민"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "pack-render.ps1") -Only "xuelin,mirka,alex,abigail,debimarlene,yumin"
Say "3) 맵 21곳 (꺼내기 + 건물 색 + 렌더, 40~60분)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "map-export.ps1")
Set-Content -Path (Join-Path $Root "fix-1202b-done.txt") -Value "ok" -Encoding UTF8
Say "끝 — Claude 에게 'fix-1202b 끝났어' 라고 말해 주세요 (pack.zip · maps\render.zip)"
