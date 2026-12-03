# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 저녁: 91명 렌더 중 19:30 에 고친 render_er.py(동작이 그림 밖으로 나가면 그쪽만 넓히기 · 높이 뛰면
# 카메라도 조금 따라 올라가기) · er_glb.py(시우카이 삿갓 · 나딘 화살 빼기) · 매그너스 오토바이 · 자히르 초승달 칼날 빼기를
# 그 전에 끝난 1~54번째(잭키 ~ 칼라)에도 넣으려고 렌더만 다시 해요 (모델은 그대로, 한 명 1분쯤 → 1시간쯤)
# fix-1203.bat 더블클릭. 진행 E:\er-render\all-progress.txt, 91명 요약은 all-result-91.tsv 로 남겨 둬요

param(
    [string]$Root = "E:\er-render"
)

$result = Join-Path $Root "all-result.tsv"
$keep = Join-Path $Root "all-result-91.tsv"
if ((Test-Path $result) -and -not (Test-Path $keep)) { Copy-Item $result $keep }
$names = "Jackie,Aya,Fiora,Magnus,Zahir,Nadine,Hyunwoo,Hart,Isol,LiDailin,Yuki,Hyejin,Xiukai,Chiara,Sissela,Silvia,Adriana,Shoichi,Emma,Lenox,Rozzi,Luke,Cathy,Adela,Bernice,Barbara,Alex,Sua,Leon,Eleven,Rio,William,Nicky,Nathapon,Jan,Eva,Daniel,Jenny,Camilo,Chloe,Johann,Bianca,Celine,Echion,Mai,Aiden,Laura,Tia,Felix,Elena,Priya,Adina,Markus,Karla"
& (Join-Path $PSScriptRoot "run-all.ps1") -RenderOnly -Only $names
Set-Content -Path (Join-Path $Root "fix-1203-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
