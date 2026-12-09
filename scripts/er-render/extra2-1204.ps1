# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-04 (2차): 보스 · 야생동물 꺼내기 — 1차(extra-1204)에서 sharedassets2.assets 가 풀린 폴더에 없어서
# 게임 파일(data.unity3d) 전체를 열고, 새 AnimeStudio 의 ER_ANIM_FILE 로 sharedassets2.assets 의 Animator 만 내보내요.
# (아래는 1차 설명)
# 블서로그 12-04: 보스 · 야생동물 · 루미 · 코렐라인 거울 꺼내기 (SG 09:23 "일단 루미 연출까지 해줘",
# "코렐라인은 w가 아마 따로 렌더될꺼야 거울 생성 버프기라")
# - resources.assets: 안내 로봇 루미(GuideRobot, 동작 Guide_Robot_*) · 코렐라인 손거울(WP_Coraline_S000_SP01_Mirror, WPA_Coraline_ANY_Mirror_*)
# - sharedassets2.assets: 알파 · 오메가 · 위클라인 · 닭 · 박쥐 · 멧돼지 · 들개 · 늑대 · 곰 · 변이 까마귀 (동작 같이)
#   + 감마(Animator 가 없는 장면 물체라 모양만, ER_EXPORT_GO)
# 섬 장면(level2 · level10)에도 같은 이름의 동물이 수백 마리 있어서, 장면이 안 딸려 오게 풀린 파일 하나씩 넣어요.
# extra2-1204.bat 더블클릭 → 진행 extra2-1204.txt, 끝 extra2-1204-done.txt (10~20분쯤) → E:\er-render\bosses

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "extra2-1204.txt"
$done = Join-Path $Root "extra2-1204-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$base = Join-Path $Root "bosses"
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $base, $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
if ($drive) { Say ("{0} 드라이브 남은 공간: {1:N1} GB" -f $Root.Substring(0, 1), ($drive.Free / 1GB)) }

# 새 AnimeStudio (12-04 ER_ANIM_FILE): tools\AnimeStudio-map(맵용, 없으면 AnimeStudio-er) 를 복사하고 tools\as-1204-new 의 DLL 을 덮어써요
$tool = Join-Path $Root "tools\AnimeStudio-1204"
$baseTool = Join-Path $Root "tools\AnimeStudio-map"
if (-not (Test-Path (Join-Path $baseTool "AnimeStudio.CLI.exe"))) { $baseTool = Join-Path $Root "tools\AnimeStudio-er" }
Remove-Item -Recurse -Force -Path $tool -ErrorAction SilentlyContinue
Copy-Item -Recurse -Path $baseTool -Destination $tool
Get-ChildItem -Path (Join-Path $Root "tools\as-1204-new") -File | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
Say ("AnimeStudio: {0} + as-1204-new" -f $baseTool)
$cli = Join-Path $tool "AnimeStudio.CLI.exe"
$unpacked = Join-Path $Game "data.unity3d_unpacked"
Say ("풀린 폴더: {0} ({1})" -f $unpacked, $(if (Test-Path $unpacked) { "있음" } else { "없음" }))
if (Test-Path $unpacked) {
    Get-ChildItem -Path $unpacked -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^(resources|sharedassets\d+|globalgamemanagers)" } |
        Sort-Object Name | ForEach-Object { Say ("   {0} ({1:N1} MB)" -f $_.Name, ($_.Length / 1MB)) }
}

function Export($name, $source, $names, $anims, $goRx, $goFile) {
    $out = Join-Path $base $name
    Remove-Item -Recurse -Force -Path $out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $env:ER_LAZY = "1"
    Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_RAW, Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE, Env:ER_DUMP_MATS, Env:ER_DUMP_MATS_RAW, Env:ER_FBX -ErrorAction SilentlyContinue
    $env:ER_ANIM_NAMES = $anims
    if ($goRx) {
        $env:ER_EXPORT_GO = $goRx
        $env:ER_EXPORT_GO_OUT = Join-Path $out "scene"
        $env:ER_EXPORT_GO_FILE = $goFile
    }
    $blog = Join-Path $Root ("logs\extra2-1204-$name-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
    Say ("AnimeStudio [{0}]: {1}" -f $name, $source)
    $t0 = Get-Date
    $argList = @("`"$source`"", "`"$out`"", "--game", "Normal", "--types", "Animator", "--names", "`"$names`"")
    $p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $out -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
    Say ("AnimeStudio [{0}] 끝 (코드 {1}, {2:N1}분)" -f $name, $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
    Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "Error|Warning|er-fix|Animator|export" } |
        Select-Object -Last 40 | ForEach-Object { Say "   | $_" }
    $files = @(Get-ChildItem -Path $out -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in ".glb", ".json", ".txt", ".tsv" })
    foreach ($f in $files) { Say ("   {0} ({1:N0} KB)" -f $f.FullName.Substring($out.Length + 1), ($f.Length / 1KB)) }
    Say ("[{0}] 파일 {1}개" -f $name, $files.Count)
}

# sharedassets2.assets: 변이체 · 위클라인 · 동물 (+ 감마 모양). 게임 파일 전체를 열고 그 파일의 Animator 만
$env:ER_ANIM_FILE = "^sharedassets2\.assets$"
$game = Join-Path $Game "data.unity3d"
Export "shared" $game "(?i)^(Monster_Alpha|Monster_Omega|Wickline_01_LOD1|Bat_01|Bear_01|Boar_01|Chicken_01|Dog_01|Wolf_01|Raven_Mutant)$" `
    "(?i)^(Monster_|Omega_|Wickline_01_|Bat_01_|Bear_01_|Boar_01_|Chicken_01_|Dog_01_|Wolf_01_|Raven_)" `
    "(?i)(^|/)(Gamma|Gamma_01|Alpha_01|Omega_01)$" "sharedassets2.assets"
Remove-Item Env:ER_ANIM_FILE -ErrorAction SilentlyContinue

Set-Content -Path $done -Value "ok" -Encoding UTF8
Say "끝 — Claude 가 결과를 가져가요"
