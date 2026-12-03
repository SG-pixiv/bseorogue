# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-02 밤 렌더 고치기 (한 번에, 1시간 반쯤): fix-1202.bat 더블클릭. 진행: E:\er-render\fix-1202.txt
#   1) 맵 재질 조사 (5분): 지역 5곳 재질의 텍스처 칸이 어디를 가리키는지 → maps\diag.zip (건물 색 텍스처 찾기)
#   2) 코렐라인 · 크레이버 처음부터 (모델 꺼내기 + 렌더)
#   3) 렌더만 다시: 뺀 7명(고친 render_er.py) + 스킬 동작을 새로 찾은 · 바뀐 실험체 + 아비게일 · 츠바메 망토
#      + 블레어 (쌍검 Dual + 양날검 TwinBlade 두 모습, 몸 모델을 동작이 붙는 것으로)
#   4) 그 사람들 + 알렉스(무기 4가지)만 묶기 → E:\er-render\pack.zip
# 끝나면 Claude 에게 "fix-1202 끝났어" 라고 말해 주세요.

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [switch]$SkipMap
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "fix-1202.txt"
Remove-Item -Path (Join-Path $Root "fix-1202-done.txt") -ErrorAction SilentlyContinue
function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Wait-Idle {
    $said = $false
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
                ($_.Name -match "^(powershell|pwsh)\.exe$" -and $_.CommandLine -match "run-all\.ps1|run-character\.ps1|map-export\.ps1|pack-render\.ps1") -or
                ($_.Name -eq "blender.exe") -or ($_.Name -eq "AnimeStudio.CLI.exe") })
        if ($busy.Count -eq 0) { return }
        if (-not $said) { Say "다른 렌더가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
        Start-Sleep -Seconds 30
    }
}

# 렌더만 다시 할 사람 (characters.tsv 이름)
$broken = "Hart,Adriana,YuMin,Xuelin,Henry,Mirka,Fenrir"
$skills = "Adina,Cathy,Celine,Chloe,DebiMarlene,Echion,Hyunwoo,Irem,Jenny,Kenneth,Laura,Mai,Niah,Rio,Sua,Tia,Tsubame"
$cape = "Abigail"
$forms = "Blair"
$fresh = "Coraline,Craver"

Say "시작"
Wait-Idle

if (-not $SkipMap) {
    Say "1) 맵 재질 조사 (지역 5곳, 5분쯤)"
    $source = Join-Path $Game "data.unity3d"
    if (-not (Test-Path $source)) {
        Say "게임 파일을 못 찾았어요: $source (맵 조사는 건너뛰어요)"
    } else {
        $tool = Join-Path $Root "tools\AnimeStudio-diag"
        Remove-Item -Recurse -Force -Path $tool -ErrorAction SilentlyContinue
        Copy-Item -Recurse -Path (Join-Path $Root "tools\AnimeStudio-er") -Destination $tool
        foreach ($extra in @("tools\er-map", "tools\er-diag")) {
            Get-ChildItem -Path (Join-Path $Root $extra) -Filter *.dll -ErrorAction SilentlyContinue | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
        }
        $diag = Join-Path $Root "maps\diag"
        Remove-Item -Recurse -Force -Path $diag -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force -Path (Join-Path $diag "glb"), (Join-Path $Root "logs"), (Join-Path $Root "tmp") | Out-Null
        $env:TEMP = Join-Path $Root "tmp"; $env:TMP = $env:TEMP
        $env:ER_LAZY = "1"
        $env:ER_EXPORT_GO = "^Map_Lumia_01/(Laboratory|Alley|Hotel|School|Hospital)$"
        $env:ER_EXPORT_GO_OUT = Join-Path $diag "glb"
        $env:ER_EXPORT_GO_FILE = "level2"
        $env:ER_DUMP_MATS = Join-Path $diag "materials.tsv"
        $env:ER_DUMP_MATS_RAW = Join-Path $diag "raw"
        $alog = Join-Path $Root ("logs\map-diag-" + (Get-Date).ToString("MMdd-HHmm") + ".txt")
        $argList = @("`"$source`"", "`"$(Join-Path $diag 'export')`"", "--game", "Normal", "--types", "Animator", "--names", "^(?!)")
        $t0 = Get-Date
        $p = Start-Process -FilePath (Join-Path $tool "AnimeStudio.CLI.exe") -ArgumentList $argList -WorkingDirectory $diag -NoNewWindow -Wait -PassThru `
            -RedirectStandardOutput $alog -RedirectStandardError ($alog + ".err.txt")
        Say ("   AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
        Remove-Item Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE, Env:ER_DUMP_MATS, Env:ER_DUMP_MATS_RAW, Env:ER_LAZY -ErrorAction SilentlyContinue
        $tsvPath = Join-Path $diag "materials.tsv"
        if (Test-Path $tsvPath) {
            $items = @($tsvPath, $alog)
            if (Test-Path (Join-Path $diag "raw")) { $items += (Join-Path $diag "raw") }
            Compress-Archive -Force -Path $items -DestinationPath (Join-Path $Root "maps\diag.zip")
            Say ("   재질 {0}줄 → maps\diag.zip" -f @(Get-Content $tsvPath -Encoding UTF8).Count)
        } else {
            Say "   materials.tsv 가 안 나왔어요 (Claude 에게 말해 주세요)"
        }
    }
}

Say "2) 코렐라인 · 크레이버 처음부터 (꺼내기 + 렌더)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "run-all.ps1") -Redo -Only $fresh
Say "3) 렌더만 다시: 뺀 7명 · 스킬 동작 바뀐 17명 · 아비게일 · 블레어(두 모습)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "run-all.ps1") -RenderOnly -Only ($broken + "," + $skills + "," + $cape + "," + $forms)
Say "4) 묶기 (그 사람들만)"
# 알렉스는 렌더는 그대로(무기 4가지 다 있음), 묶기만 (E 마다 무기 바뀜, SG 19:41)
$all = ($fresh + "," + $broken + "," + $skills + "," + $cape + "," + $forms + ",Alex").ToLower()
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts "pack-render.ps1") -Only $all
Set-Content -Path (Join-Path $Root "fix-1202-done.txt") -Value "ok" -Encoding UTF8
Say "끝 — Claude 에게 'fix-1202 끝났어' 라고 말해 주세요 (pack.zip · maps\diag.zip · fix-1202.txt)"
