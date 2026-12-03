# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 3차: 실험체 전용 무기 중 움직이는 뼈가 없는 것(피오라 레이피어 · 아델라 방망이 · 캐시 메스 · 히스이 칼 3자루 …)은
# 실험체 꺼내기(Animator)에 안 나와요 → 장면 물체 내보내기(resources.assets)로 꺼내요. 결과 E:\er-render\weapons\dedicated
# weapon3-1203.bat 더블클릭 → 진행 E:\er-render\weapon3-1203.txt, 끝 weapon3-1203-done.txt (3분쯤)

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weapon3-1203.txt"
$done = Join-Path $Root "weapon3-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$weapons = Join-Path $Root "weapons"
$glb = Join-Path $weapons "dedicated"
$export = Join-Path $weapons "export3"
$tmp = Join-Path $Root "tmp"
Remove-Item -Recurse -Force -Path $export, $glb -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $glb, $export, $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

# 장면 내보내기 · 재질 조사가 들어간 AnimeStudio (map-export 가 만든 tools\AnimeStudio-map, 없으면 같은 방법으로)
$tool = Join-Path $Root "tools\AnimeStudio-map"
if (-not (Test-Path (Join-Path $tool "AnimeStudio.CLI.exe"))) {
    Copy-Item -Recurse -Path (Join-Path $Root "tools\AnimeStudio-er") -Destination $tool
    Get-ChildItem -Path (Join-Path $Root "tools\er-map") -Filter *.dll | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
    Get-ChildItem -Path (Join-Path $Root "tools\er-diag") -Filter *.dll -ErrorAction SilentlyContinue | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
}
$cli = Join-Path $tool "AnimeStudio.CLI.exe"
$source = Join-Path $Game "data.unity3d"

$env:ER_LAZY = "1"
Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_ANIM_NAMES, Env:ER_RAW, Env:ER_DUMP_MATS_RAW -ErrorAction SilentlyContinue
# 기본 스킨 전용 무기 프리팹 (맨 위 물체 이름, 대소문자 무시). 이름 규칙 WP_<이름>_S000_<쪽>_<무기> + 규칙이 다른 것들
$env:ER_EXPORT_GO = "(?i)^(WP_[A-Za-z]+_S000_[LR]_[A-Za-z]+(_LOD\d?)?|WP_OneHandSword_Cathy_0\d|Hisui_S000_Sword0\d|WP_LyAnh_Human_S000_R_OneHandSword|WP_Priya_S000_Guitar_01_LOD|WP_DualSword_Yuki_[LR]_01|WP_Rapier_Adela_01_LOD|WP_OneHandSword_Xiukai_01|WP_Throw_Adriana_01|WP_Pistol_Rozzi_[LR]_01)$"
$env:ER_EXPORT_GO_OUT = $glb
$env:ER_EXPORT_GO_FILE = "resources.assets"
$env:ER_DUMP_MATS = Join-Path $weapons "materials3.tsv"
# 색 그림은 .glb 안에 같이 들어가요. 여기 이름은 같은 이름 Texture2D 가 따로 있으면 같이
$texRx = "(?i)^(WP_[A-Za-z]+_S000_[LR]_[A-Za-z]+|Hisui_S000_Sword0\d)$"
$blog = Join-Path $Root ("logs\weapon3-export-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
Say "AnimeStudio: 전용 무기 꺼내기 시작 (resources.assets)"
$t0 = Get-Date
$argList = @("`"$source`"", "`"$export`"", "--game", "Normal", "--types", "Texture2D", "--names", "`"$texRx`"")
$p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $weapons -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Say ("AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "scene|Error|Warning|Texture" } |
    Select-Object -Last 40 | ForEach-Object { Say "   | $_" }
Remove-Item Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE, Env:ER_DUMP_MATS -ErrorAction SilentlyContinue
$g = @(Get-ChildItem -Path $glb -Filter *.glb -ErrorAction SilentlyContinue)
$t = @(Get-ChildItem -Path $export -Recurse -Filter *.png -ErrorAction SilentlyContinue)
Say ("무기 .glb {0}개 · 색 그림 {1}장" -f $g.Count, $t.Count)
$g | ForEach-Object { Say ("   glb {0} ({1:N0} KB)" -f $_.Name, ($_.Length / 1KB)) }
$t | ForEach-Object { Say ("   png {0}" -f $_.Name) }
Set-Content -Path $done -Value "ok" -Encoding UTF8
Say "끝 — Claude 가 결과를 가져가요"
