# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-17 변신 모습 · 스킨 키 재기 (measure-1217.bat)
#  렌더는 그림마다 서 있기 키(무기 포함)를 같은 높이로 맞춰서, 큰 칼을 든 데비 스킨 · 악령 손이 붙은 이안은 몸이 작게 보여요.
#  그림마다 서 있기 키 · 머리 높이를 재서(measure_heights.py) 게임에서 기본 그림과 몸 크기를 맞춰요 (render_size.py → BSEO_RENDER_FORM_SIZE)
#  1) 이안 기본 악령은 모습 폴더에 _model.glb 가 없어서 한 장만 다시 렌더 (tmp\ghost000)  2) 12개 재기 → tmp\heights-forms.tsv
param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$log = Join-Path $Root "measure-1217.txt"
Set-Content -Path $log -Value "" -Encoding UTF8
Remove-Item -Path (Join-Path $Root "measure-1217-done.txt") -ErrorAction SilentlyContinue
$ghostSlots = "idle=Lyanh_Ghost_OneHandSword_wait"
$g = Join-Path $tmp "ghost000"
Remove-Item -Recurse -Force -Path $g -ErrorAction SilentlyContinue
$a = @("-b", "--factory-startup", "-P", (Join-Path $scripts "render_er.py"), "--", "--model-dir", (Join-Path $Root "lyanh\export\Animator"),
    "--name", "Lyanh", "--skin", "S000", "--out", $g, "--body", "Ghost..[45]", "--slots", $ghostSlots,
    "--common-weapons", "0", "--dedicated-weapons", "0", "--views", "front", "--still-only", "1")
& $Blender @a *> (Join-Path $tmp "measure-1217-ghost.txt")
Add-Content -Path $log -Value ("ghost000 _model.glb: " + (Test-Path (Join-Path $g "_model.glb"))) -Encoding UTF8
$sk = Join-Path $Root "skins"
# 괄호가 꼭 있어야 해요: 쉼표가 + 보다 먼저 묶여서 괄호가 없으면 한 덩어리 글자로 합쳐져요 (12-17)
$items = @(
    ("65=" + (Join-Path $Root "debimarlene\render")),
    ("65_marlene=" + (Join-Path $Root "marlene\render")),
    ("63=" + (Join-Path $Root "lyanh\render")),
    ("63_ghost=" + $g),
    ("1065=" + (Join-Path $sk "debimarlene_s1\render")),
    ("1065_marlene=" + (Join-Path $sk "debimarlene_s1\render\forms\marlene")),
    ("2065=" + (Join-Path $sk "debimarlene_s2\render")),
    ("2065_marlene=" + (Join-Path $sk "debimarlene_s2\render\forms\marlene")),
    ("1063=" + (Join-Path $sk "lyanh_s1\render")),
    ("1063_ghost=" + (Join-Path $sk "lyanh_s1\render\forms\ghost")),
    ("2063=" + (Join-Path $sk "lyanh_s2\render")),
    ("2063_ghost=" + (Join-Path $sk "lyanh_s2\render\forms\ghost"))
)
$a = @("-b", "--factory-startup", "--python", (Join-Path $scripts "measure_heights.py"), "--") + $items
& $Blender @a *> (Join-Path $tmp "measure-1217-log.txt")
Get-Content (Join-Path $tmp "heights-forms.tsv") -Encoding UTF8 -ErrorAction SilentlyContinue | Add-Content -Path $log -Encoding UTF8
Set-Content -Path (Join-Path $Root "measure-1217-done.txt") -Value ("ok " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
