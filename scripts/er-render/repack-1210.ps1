# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10: 렌더 모델이 붕 떠 보이는 것 고침 (SG "렌더링된 모델이 좀 붕떠잇는거처럼 보이는 문제 수정해주고")
#  pack_render.py: 발 기준점 = 앞발 끝(가장 아래 픽셀) → 앞발 · 뒷발 가운데(땅에 닿는 곳),
#  그림자 = 납작한 띠 → 18° 로 내려다본 타원(폭의 0.3) · 가운데 진하고 가장자리 옅게
#  렌더는 그대로 두고 실험체 · 보스 · 동물 전부 다시 묶기만 (10~20분)
# repack-1210.bat 더블클릭. 진행 pack-log.txt, 끝 repack-1210-done.txt → Claude 가 pack.zip 을 가져가요
param([string]$Root = "E:\er-render")
$done = Join-Path $Root "repack-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
& (Join-Path $PSScriptRoot "pack-render.ps1")
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
