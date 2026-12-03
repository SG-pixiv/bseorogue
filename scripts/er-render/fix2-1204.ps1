# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 아침: SG 03:18 "니키 손(수정) 머리카락 보이게 수정 매그너스 망치 앞으로 들게 수정 … 모델링깨지는거만 검수해줘"
#   - 팔 비틀림 뼈(Bip001 L ForeTwist · UpArmTwist)를 따라가게 (니키 왼팔 소매가 가시처럼 늘어났던 것). twistcheck.tsv 로 찾은
#     서 있기 · 스킬 동작에 그 뼈 키가 없는 16명 + 니키 머리(몸 바깥으로 늘어뜨림) + 매그너스 망치(손잡이 끝 쥐고 머리가 앞)
#   1) 17명 렌더만 다시 (20~25분)  2) 그 17명 묶기 → E:\er-render\pack.zip (5분)
# fix2-1204.bat 더블클릭. 끝 표시: fix2-1204-done.txt

param(
    [string]$Root = "E:\er-render"
)

$here = $PSScriptRoot
$names = "Aiden,Aya,Bernice,Bianca,Camilo,Chloe,Emma,Estelle,Felix,Garnet,Laura,Mai,Martina,Nathapon,Nicky,YuMin,Magnus"
& (Join-Path $here "run-all.ps1") -RenderOnly -Only $names
& (Join-Path $here "pack-render.ps1") -Only $names.ToLower()
Set-Content -Path (Join-Path $Root "fix2-1204-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
