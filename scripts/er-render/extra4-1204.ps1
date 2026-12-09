# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 오후 렌더 3차 (검수 고침, SG 13:34 "게임에 적용했을때 확실히 검수해줘 깨진부분이나 오류있는지")
#  - 동물 6종 다시: 근육 뼈(Muscle_* 39 · 12 배 크기)가 살에 그대로 곱해져 다리 · 등에 큰 판이 생겼어요
#    → render_er.py normalize_bone_scale · 들개는 뿌리 회전 키(-90°)로 배를 보이며 누움 → hold_flipped_root
#  - 감마 다시: Q 미사일이 몸 앞을 지나가며 같은 흰색이라 몸에 묻혀 안 보였어요 → 위로 솟아 몸 위 하늘로
# (아래는 2차 설명)
# 블서로그 12-04 오후 렌더 2차 (루미 연출 다음, SG "코렐라인은 w가 아마 따로 렌더될꺼야 거울 생성 버프기라")
#  1) 들개 다시: Dog_01.glb 는 변이(안개) 들개라 그림이 비었어요 → 보통 들개 Dog_01 (2).glb (extras.tsv)
#  2) 감마: 장면 물체라 동작이 없어요 → render_er.py --slots procedural (몸 전체 동작을 만들어요: 출렁 · 돌진 · 미사일 · 회전 · 쿵 · 쓰러짐)
#  3) 코렐라인 W 거울: WP_Coraline_S000_SP01_Mirror → --slots procedural-prop (나타나기 · 떠 있기 · 같이 공격)
#     게임에서는 코렐라인이 W 를 쓰면 옆에 거울이 나타나요 (render-art.ts BSEO_RENDER_PROPS)
#  4) 묶기
# extra4-1204.bat 더블클릭. 진행 extra4-1204.txt, 끝 extra4-1204-done.txt (10~15분)

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe"
)

$ErrorActionPreference = "Continue"
$here = $PSScriptRoot
$log = Join-Path $Root "extra4-1204.txt"
$done = Join-Path $Root "extra4-1204-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$renderPy = Join-Path $here "render_er.py"

function Blend($tag, $argsAfter) {
    $blog = Join-Path $logs ("extra4-1204-$tag-" + (Get-Date -Format "HHmm") + ".txt")
    $argList = @("-b", "--factory-startup", "-P", "`"$renderPy`"", "--") + $argsAfter
    $t0 = Get-Date
    $p = Start-Process -FilePath $Blender -ArgumentList $argList -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
    Say ("  블렌더 [{0}] 끝 (코드 {1}, {2:N1}분)" -f $tag, $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
    Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "\[er-render\]|Error|Traceback" } |
        Select-Object -Last 14 | ForEach-Object { Say "   | $_" }
}

$want = @("903", "911", "912", "913", "914", "915", "916")
$names = @()
$extras = Join-Path $here "extras.tsv"
foreach ($line in (Get-Content -Path $extras -Encoding UTF8)) {
    if (-not $line.Trim() -or $line.StartsWith("#")) { continue }
    $c = $line.Split("`t")
    if ($c.Count -lt 6 -or -not ($want -contains $c[0])) { continue }
    $model = Join-Path $Root ("bosses\" + $c[4])
    if (-not (Test-Path $model)) { Say ("  {0}: 모델이 없어요 {1}" -f $c[2], $model); continue }
    $out = Join-Path $Root ($c[1] + "\render")
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    Say ("{0} ({1}) ← {2} [{3}]" -f $c[2], $c[1], $c[4], $c[5].Substring(0, [Math]::Min(40, $c[5].Length)))
    Blend $c[1] @("--model", "`"$model`"", "--out", "`"$out`"", "--engine", "EEVEE", "--slots", $c[5])
    $sheet = Join-Path $out "sheet_front.png"
    Say ("    견본: {0}" -f $(if (Test-Path $sheet) { "있음" } else { "없음" }))
    $names += $c[1]
}

Say "묶기"
& (Join-Path $here "pack-render.ps1") -Only ($names -join ",")
Get-Content -Path (Join-Path $Root "pack-log.txt") -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 20 | ForEach-Object { Say "   | $_" }

Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
Say "끝 — Claude 가 pack.zip 을 가져가요"
