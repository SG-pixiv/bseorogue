# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 새벽: 항구 · 창고 전투 배경만 다시 (battle3 은 가장 낮은 면을 땅으로 써서 건물 밑 바닥판(-1.9 · -2.3m)까지
# 내려가 설 자리가 0곳 → render_battle.py STREET_LEVEL: 깃발 둘레 땅 높이 중 가장 흔한 높이 = 길바닥). 5분쯤

param(
    [string]$Root = "E:\er-render"
)

& (Join-Path $PSScriptRoot "battle2-1203.ps1") -Areas "Harbor,Warehouse"
Copy-Item -Path (Join-Path $Root "battle2-1203.txt") -Destination (Join-Path $Root "battle4-1203.txt") -Force
Set-Content -Path (Join-Path $Root "battle4-1203-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
