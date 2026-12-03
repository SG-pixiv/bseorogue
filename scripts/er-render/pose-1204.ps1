# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04: 어색한 서 있기 검수(SG 02:14 "르노어 · 히스이 · 버니스 · 수아 … 전부검수해줘")에서 고친 것을 91명 모두에 넣어
# 렌더만 다시 (모델은 그대로) + 묶기. 고친 것: 히스이 서 있기 · 르노어 바이올린 · 에스텔 방패 · 니아 권총 · 비형 공 빼기 ·
# 버니스 등 저격총 · 니키 땋은 머리 · 매그너스 · 수아 망치 뒤집기 · 동작에 없는 노드는 쉬는 값(__rest__ — 헤이즈 총 가방 ·
# 버니스 총 · 수아 치마가 승리 동작 값으로 남아 있었음, 다른 실험체에도 숨어 있을 수 있어서 91명 다)
#   1) 91명 렌더 (한 명 1~1.5분 → 1시간 40분쯤)  2) 묶기 → E:\er-render\pack.zip (15분쯤)
# pose-1204.bat 더블클릭. 끝 표시: pose-1204-done.txt (진행 all-progress.txt · pack-log.txt). 91명 요약은 all-result-1203.tsv 로 남겨 둬요

param(
    [string]$Root = "E:\er-render"
)

$here = $PSScriptRoot
$result = Join-Path $Root "all-result.tsv"
$keep = Join-Path $Root "all-result-1203.tsv"
if ((Test-Path $result) -and -not (Test-Path $keep)) { Copy-Item $result $keep }
& (Join-Path $here "run-all.ps1") -RenderOnly
& (Join-Path $here "pack-render.ps1")
Set-Content -Path (Join-Path $Root "pose-1204-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
