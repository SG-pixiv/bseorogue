# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 공용 무기 꺼내기 (SG 11:09 "아야 무기는 어디로 갔어?")
# 실험체 70명쯤은 전용 무기가 없고 게임 공용 무기 모델(resources.assets 의 SniperRifle_01 · Axe_01 …)을 손에 들어요.
# 실험체 꺼내기(Animator)로는 안 나와서, 장면 물체 내보내기(ER_EXPORT_GO, 파일 resources.assets)로 .glb 를,
# 같은 실행에서 색 그림(Texture2D)을 이름으로 꺼내요. 재질 → 그림 표는 ER_DUMP_MATS 로 같이 남겨요.
# weapon-1203.bat 더블클릭 → 진행 E:\er-render\weapon-1203.txt, 끝나면 weapon-1203-done.txt, 결과 E:\er-render\weapons\

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weapon-1203.txt"
$done = Join-Path $Root "weapon-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$weapons = Join-Path $Root "weapons"
$glb = Join-Path $weapons "glb"
$export = Join-Path $weapons "export"
$tmp = Join-Path $Root "tmp"
Remove-Item -Recurse -Force -Path $weapons -ErrorAction SilentlyContinue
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
# 공용 무기 프리팹 (맨 위 물체 이름). Weapon_<이름>_<번호> 는 활 · 석궁 · 쌍절곤 같은 Animator 무기 (Special 은 빼요)
$env:ER_EXPORT_GO = "^(AssaultRifle_01|Axe_01|Bat_01|DualSword_[LR]_01|Hammer_01|Nunchaku_01|OneHandSword_01|Pistol_01|Pistol|Polearm_01|Rapier_01|SniperRifle_01|Spear_01|Tonfa|TwoHandSword_01|Whip_01|Weapon_(?!Special)[A-Za-z]+_0\d)$"
$env:ER_EXPORT_GO_OUT = $glb
$env:ER_EXPORT_GO_FILE = "resources.assets"
$env:ER_DUMP_MATS = Join-Path $weapons "materials.tsv"
# 색 그림: 무기 이름이 들어간 Texture2D (스킨 무기 S001~ 은 빼요)
$texRx = "^(?!.*_S0\d\d)(Weapon_[A-Za-z]+_0\d|Axe_01|Bat_01|DualSword_[LR]_01|OneHandSword_01|TwoHandSword_01|Hammer_01|Tonfa(_01)?|Whip_01|Polearm_01|Pistol(_01)?|AssaultRifle_01|SniperRifle_01|WP_(Nunchaku|Rapier|Spear|Whip|Tonfa|Polearm|Pistol|Axe|Hammer|Bat)_0\d|Bow_01|Wp_Bow_02|Wp_Recurvebow_01|Wp_Throw_01|Crossbow\d)$"
$blog = Join-Path $Root ("logs\weapon-export-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
Say "AnimeStudio: 공용 무기 꺼내기 시작 (resources.assets)"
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
