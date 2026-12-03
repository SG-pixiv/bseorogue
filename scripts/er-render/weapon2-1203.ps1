# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03 2차: 1차(weapon-1203)에서 빠진 공용 무기 꺼내기 — 이름에 쪽(_L_ · _R_)이나 종류가 더 붙은 것
# 톤파(Weapon_Tonfa_L/R_01) · 글러브(Weapon_Glove_R_01) · 쌍검(Weapon_DualSword_L/R_01) · 표창 4가지 · 투척 3가지 · 곡사(HighAngleFire)
# weapon2-1203.bat 더블클릭 → 진행 E:\er-render\weapon2-1203.txt, 끝 weapon2-1203-done.txt, 결과 E:\er-render\weapons\glb 에 더해요 (1차 것은 그대로)

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data"
)

$ErrorActionPreference = "Continue"
$log = Join-Path $Root "weapon2-1203.txt"
$done = Join-Path $Root "weapon2-1203-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

$weapons = Join-Path $Root "weapons"
$glb = Join-Path $weapons "glb"
$export = Join-Path $weapons "export2"
$tmp = Join-Path $Root "tmp"
Remove-Item -Recurse -Force -Path $export -ErrorAction SilentlyContinue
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
# 1차에서 빠진 공용 무기 프리팹 (맨 위 물체 이름)
$env:ER_EXPORT_GO = "^Weapon_(Tonfa_[LR]_01|Glove_[LR]_01|DualSword_[LR]_01|Shuriken_[A-Za-z]+_0\d|Throw_[A-Za-z]+_0\d|HighAngleFire_0\d)$"
$env:ER_EXPORT_GO_OUT = $glb
$env:ER_EXPORT_GO_FILE = "resources.assets"
$env:ER_DUMP_MATS = Join-Path $weapons "materials2.tsv"
# 색 그림은 .glb 안에 같이 들어가요. 여기 이름은 같은 이름 Texture2D 가 따로 있으면 같이
$texRx = "^(Weapon_(Tonfa|Glove|DualSword)_[LR]_01|Weapon_(Shuriken|Throw)_[A-Za-z]+_0\d)$"
$blog = Join-Path $Root ("logs\weapon2-export-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
Say "AnimeStudio: 공용 무기 2차 꺼내기 시작 (resources.assets)"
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
