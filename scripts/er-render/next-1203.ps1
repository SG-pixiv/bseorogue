# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 밤: fix-1203 다음 차례를 한 번에 (한 번만 더블클릭)
#   1) 미르카 · 세레스만 렌더 다시 (미르카: characters.tsv 무기 칸 Hammer — 망치 없이 맨손, 세레스: 로비 다과 탁자 빼기, 2분)
#   2) 전투 배경 21곳 × 4방향 (battle2-1203.ps1, 그래픽 카드) — 따로 창을 띄워 같이 돌려요 (40~60분)
#   3) 그동안 렌더 그림 묶기 (pack-render.ps1, CPU, 15분쯤) → E:\er-render\pack.zip
# next-1203.bat 더블클릭. 끝 표시: pack-done.txt · battle2-1203-done.txt · next-1203-done.txt

param(
    [string]$Root = "E:\er-render"
)

$here = $PSScriptRoot
& (Join-Path $here "run-all.ps1") -RenderOnly -Only "Mirka,Seres"
Start-Process -FilePath "powershell" -ArgumentList @(
    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $here "battle2-1203.ps1")
) -WindowStyle Minimized
& (Join-Path $here "pack-render.ps1")
Set-Content -Path (Join-Path $Root "next-1203-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
