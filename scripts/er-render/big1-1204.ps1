# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 오후 렌더 묶음 (SG 엑셀 답 + "일단 루미 연출까지 해줘")
#  1) 알론소 다시 (몸 모델 고르기 버그 · 발밑 캔 숨김)
#  2) 나딘 활 모습 (SG: 스증딜러로 진화하면 활) → nadine\render\forms\Bow
#  3) 히스이: 기본 = 1번 칼, 궁극기(R) 뒤 = 3번 칼 (SG) → 지금 3번 칼 렌더는 hisui\render\forms\Sword03 로
#  4) 보스 · 루미 · 야생동물 (extras.tsv, 감마는 따로)
#  5) 묶기 (헤이즈 무기 모습도 같이)
# big1-1204.bat 더블클릭. 진행 big1-1204.txt, 끝 big1-1204-done.txt (50분~1시간 20분)

param(
    [string]$Root = "E:\er-render",
    [string]$Blender = "E:\Program Files\Brender\blender.exe"
)

$ErrorActionPreference = "Continue"
$here = $PSScriptRoot
$log = Join-Path $Root "big1-1204.txt"
$done = Join-Path $Root "big1-1204-done.txt"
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
    $blog = Join-Path $logs ("big1-1204-$tag-" + (Get-Date -Format "HHmm") + ".txt")
    $argList = @("-b", "--factory-startup", "-P", "`"$renderPy`"", "--") + $argsAfter
    $t0 = Get-Date
    $p = Start-Process -FilePath $Blender -ArgumentList $argList -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
    Say ("  블렌더 [{0}] 끝 (코드 {1}, {2:N1}분)" -f $tag, $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
    Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "\[er-render\]|Error|Traceback" } |
        Select-Object -Last 12 | ForEach-Object { Say "   | $_" }
}

# 1) 알론소 · 2) 나딘 (characters.tsv 의 나딘 무기 = CrossBow+Bow)
Say "1~2) 알론소 · 나딘 렌더"
& (Join-Path $here "run-all.ps1") -RenderOnly -Only "Alonso,Nadine"

# 3) 히스이
Say "3) 히스이 1번 칼"
$h = Join-Path $Root "hisui"
$s3 = Join-Path $h "render_s3"
if (-not (Test-Path (Join-Path $s3 "sheet_front.png"))) {
    Remove-Item -Recurse -Force -Path $s3 -ErrorAction SilentlyContinue
    Copy-Item -Recurse -Path (Join-Path $h "render") -Destination $s3
    Say "  지금 3번 칼 렌더를 render_s3 에 남겼어요"
}
$s1 = Join-Path $h "render_s1"
Remove-Item -Recurse -Force -Path $s1 -ErrorAction SilentlyContinue
$slots = "idle=Hisui_2Hand_Sword01_wait,attack=Hisui_2Hand_Sword01_atk01,q=Hisui_2Hand_Sword03_skill01_A,w=Hisui_2Hand_Sword03_skill02_1_A,e=Hisui_2Hand_Sword01_skill03_A,r=Hisui_2Hand_Sword03_skill04_2_A,death=Hisui_Common_Death"
Blend "hisui-s1" @("--model-dir", "`"$(Join-Path $h 'export\Animator')`"", "--name", "Hisui", "--skin", "S000", "--out", "`"$s1`"", "--engine", "EEVEE", "--attach", "WP_Hisui_S000_SP01_Sword01@R", "--slots", $slots)
if (Test-Path (Join-Path $s1 "sheet_front.png")) {
    Remove-Item -Recurse -Force -Path (Join-Path $h "render")
    Copy-Item -Recurse -Path $s1 -Destination (Join-Path $h "render")
    New-Item -ItemType Directory -Force -Path (Join-Path $h "render\forms") | Out-Null
    Copy-Item -Recurse -Path $s3 -Destination (Join-Path $h "render\forms\Sword03")
    Say "  히스이: 기본 = 1번 칼, forms\Sword03 = 3번 칼"
} else {
    Say "  히스이 1번 칼 렌더가 안 됐어요 (지금 렌더 그대로)"
}

# 4) 보스 · 루미 · 야생동물
Say "4) 보스 · 루미 · 야생동물"
$extras = Join-Path $here "extras.tsv"
foreach ($line in (Get-Content -Path $extras -Encoding UTF8)) {
    if (-not $line.Trim() -or $line.StartsWith("#")) { continue }
    $c = $line.Split("`t")
    if ($c.Count -lt 6 -or $c[5] -eq "procedural") { continue }
    $model = Join-Path $Root ("bosses\" + $c[4])
    if (-not (Test-Path $model)) { Say ("  {0}: 모델이 없어요 {1}" -f $c[2], $model); continue }
    $out = Join-Path $Root ($c[1] + "\render")
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    Say ("  {0} ({1})" -f $c[2], $c[1])
    Blend $c[1] @("--model", "`"$model`"", "--out", "`"$out`"", "--engine", "EEVEE", "--slots", $c[5])
    Say ("    견본: {0}" -f $(if (Test-Path (Join-Path $out "sheet_front.png")) { "있음" } else { "없음" }))
}

# 5) 묶기
Say "5) 묶기"
& (Join-Path $here "pack-render.ps1") -Only "alonso,nadine,hisui,haze,boss_alpha,boss_omega,boss_wickeline,boss_lumi,wild_chicken,wild_bat,wild_boar,wild_dog,wild_wolf,wild_bear"
Get-Content -Path (Join-Path $Root "pack-log.txt") -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 30 | ForEach-Object { Say "   | $_" }

Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
Say "끝 — Claude 가 pack.zip 을 가져가요"
