# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 아침: 17명 동작 검수에서 버니스 E 가 무기 동작(WPA_ 독수리)이라 몸이 옆으로 누워 구겨졌어요
# → er_actions.py: 무기 동작만 맞은 자리는 무기 스킬 동작으로 (버니스 E = Bernice_Snipe_weaponskill_shot). 버니스만 렌더 + 묶기 (3분)
# fix3-1204.bat 더블클릭. 끝 표시: fix3-1204-done.txt

param(
    [string]$Root = "E:\er-render"
)

$here = $PSScriptRoot
& (Join-Path $here "run-all.ps1") -RenderOnly -Only "Bernice"
& (Join-Path $here "pack-render.ps1") -Only "bernice"
Set-Content -Path (Join-Path $Root "fix3-1204-done.txt") -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
