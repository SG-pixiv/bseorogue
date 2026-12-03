# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 밤: 주유소 · 소방서 · 공장 · 항구 · 창고 전투 배경만 다시 (첫 렌더는 깃발이 건물 안이라 지붕 위에 섰어요 →
# render_battle.py LOW_GROUND: 지붕을 뚫고 가장 낮은 길바닥 기준으로 설 자리를 찾아요)
# 지금 돌고 있는 battle2-1203 이 끝날 때까지(battle2-1203-done.txt) 기다렸다가 시작해요 → 미리 더블클릭해 둬도 돼요 (15분쯤)

param(
    [string]$Root = "E:\er-render"
)

$done = Join-Path $Root "battle2-1203-done.txt"
Write-Host "전투 배경 21곳 렌더가 끝나길 기다려요 (battle2-1203-done.txt)..."
while (-not (Test-Path $done)) { Start-Sleep -Seconds 20 }
Start-Sleep -Seconds 5
& (Join-Path $PSScriptRoot "battle2-1203.ps1") -Areas "GasStation,FireStation,Factory,Harbor,Warehouse"
Copy-Item -Path (Join-Path $Root "battle2-1203.txt") -Destination (Join-Path $Root "battle3-1203.txt") -Force
Set-Content -Path (Join-Path $Root "battle3-1203-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
