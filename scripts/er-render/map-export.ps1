# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 3단계: 루미아 섬 지역 배경. 게임 data.unity3d 의 섬 장면(level2)에서 건물 · 소품 18묶음 · 지역 풀 ·
# 나무 · 바위 · 덤불 · 바다 · 지역 깃발을 .glb 로 꺼내고(maps\glb), 블렌더로 지역 21곳 배경을 렌더해요(maps\render).
#
#   map-export.bat 더블클릭. 다른 렌더(run-all · redo)가 돌고 있으면 끝날 때까지 기다려요. 40분~1시간 예상.
#   렌더만 다시: map-export.ps1 -RenderOnly   몇 곳만: -Areas Alley,Hotel   방향: -Yaws 0,90,180,270
#   결과: maps\render\<지역>_<방향>.png · sheet.png · areas.json, 기록 maps\map-export.txt
#   건물 색 (12-02 밤): 꺼낼 때 재질 조사(ER_DUMP_MATS)로 텍스처 배열을 같이 남기고(maps\raw), map_textures.py 가 재질마다
#   색 그림을 꺼내서(maps\tex) 렌더에 써요. 결과를 한 파일로 maps\render.zip (Claude 가 가져가요)

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [switch]$RenderOnly,
    [string]$Areas = "",
    [string]$Yaws = "0,90,180,270",
    [string]$Engine = "EEVEE",
    [switch]$NoWait
)

$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$maps = Join-Path $Root "maps"
$glb = Join-Path $maps "glb"
$render = Join-Path $maps "render"
$logs = Join-Path $Root "logs"
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $maps, $logs, $tmp | Out-Null
$stamp = (Get-Date).ToString("MMdd-HHmm")
$progress = Join-Path $maps "map-export.txt"
Remove-Item -Path (Join-Path $maps "export-done.txt") -ErrorAction SilentlyContinue
$env:TEMP = $tmp
$env:TMP = $tmp

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $progress -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path (Join-Path $maps "export-done.txt") -Value $state -Encoding UTF8
    exit 0
}

if (-not $NoWait) {
    $said = $false
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -match "run-all\.ps1|run-character\.ps1|fix-1202\.ps1|pack-render\.ps1" })
        if ($busy.Count -eq 0) { break }
        if (-not $said) { Say "실험체 렌더가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
        Start-Sleep -Seconds 60
    }
}
$drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
if ($drive) { Say ("{0} 드라이브 남은 공간: {1:N1} GB" -f $Root.Substring(0, 1), ($drive.Free / 1GB)) }

# 1) 꺼내기 (장면 물체 → .glb)
if (-not $RenderOnly) {
    $base = Join-Path $Root "tools\AnimeStudio-er"
    $tool = Join-Path $Root "tools\AnimeStudio-map"
    Remove-Item -Recurse -Force -Path $tool -ErrorAction SilentlyContinue
    Copy-Item -Recurse -Path $base -Destination $tool
    # tools\er-map 의 DLL(장면 내보내기 · 배경 텍스처 고르기)을 덮어써요
    Get-ChildItem -Path (Join-Path $Root "tools\er-map") -Filter *.dll | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
    # tools\er-diag 의 DLL(재질 조사 ER_DUMP_MATS, 12-02 밤)이 있으면 그것도
    Get-ChildItem -Path (Join-Path $Root "tools\er-diag") -Filter *.dll -ErrorAction SilentlyContinue | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $tool $_.Name) }
    $cli = Join-Path $tool "AnimeStudio.CLI.exe"
    $source = Join-Path $Game "data.unity3d"
    if (-not (Test-Path $source)) { Say "게임 파일을 못 찾았어요: $source"; Finish "no-game" }
    Remove-Item -Recurse -Force -Path $glb -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $glb | Out-Null
    $env:ER_LAZY = "1"
    Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_ANIM_NAMES, Env:ER_RAW -ErrorAction SilentlyContinue
    $env:ER_EXPORT_GO = "^(Map_Lumia_01/(?!ReadyRoom$|Event$|Seceret_Laboratory$)[^/]+|Grass/Grass_[^/]+|Envrionment/(Trees|Rocks|System_Brush|Ivy|Sea|UtilityPoles|Lumia_Banner_Set|Traffic_light))$"
    $env:ER_EXPORT_GO_OUT = $glb
    $env:ER_EXPORT_GO_FILE = "level2"
    Remove-Item -Recurse -Force -Path (Join-Path $maps "raw") -ErrorAction SilentlyContinue
    Remove-Item -Path (Join-Path $maps "materials.tsv") -ErrorAction SilentlyContinue
    $env:ER_DUMP_MATS = Join-Path $maps "materials.tsv"
    $env:ER_DUMP_MATS_RAW = Join-Path $maps "raw"
    $log = Join-Path $logs "map-export-$stamp.txt"
    $t0 = Get-Date
    Say "AnimeStudio: 섬 장면(level2)에서 지역 묶음 꺼내기 시작"
    $argList = @("`"$source`"", "`"$(Join-Path $maps 'export')`"", "--game", "Normal", "--types", "Animator", "--names", "^(?!)")
    $p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $maps -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $log -RedirectStandardError ($log + ".err.txt")
    Say ("AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
    Get-Content -Path $log -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "scene|Error|Warning" } |
        Select-Object -Last 60 | ForEach-Object { Say "   | $_" }
    Remove-Item Env:ER_DUMP_MATS, Env:ER_DUMP_MATS_RAW -ErrorAction SilentlyContinue
    $files = @(Get-ChildItem -Path $glb -Filter *.glb -ErrorAction SilentlyContinue)
    Say ("꺼낸 .glb {0}개, {1:N0} MB" -f $files.Count, (($files | Measure-Object Length -Sum).Sum / 1MB))
    if ($files.Count -eq 0) { Say "아무것도 안 나왔어요. Claude 에게 '맵 꺼내기 안 됐대' 라고 말해 주세요"; Finish "no-glb" }
}

# 2) 렌더 (지역 21곳 × 방향)
# 건물 색 그림 꺼내기 (텍스처 배열 → 재질마다 PNG). Pillow 가 있는 파이썬 (ComfyUI 포터블 먼저)
$tex = Join-Path $maps "tex"
$matTsv = Join-Path $maps "materials.tsv"
if ((Test-Path $matTsv) -and (Test-Path (Join-Path $maps "raw"))) {
    $pyExe = $null
    foreach ($c in @("E:\AI\ComfyUI_windows_portable\python_embeded\python.exe", "py -3", "python", "python3")) {
        $parts = @($c -split " ")
        $exe = $parts[0]
        if ($exe -like "*:\*" -and -not (Test-Path $exe)) { continue }
        if ($exe -notlike "*:\*" -and -not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $rest = @($parts | Select-Object -Skip 1)
        $check = & $exe @rest -c "from PIL import Image; print('ok')" 2>$null
        if ("$check".Trim() -eq "ok") { $pyExe = $parts; break }
    }
    if ($pyExe) {
        Remove-Item -Recurse -Force -Path $tex -ErrorAction SilentlyContinue
        $rest = @($pyExe | Select-Object -Skip 1)
        $texLog = & $pyExe[0] @rest -X utf8 -I -B (Join-Path $scripts "map_textures.py") $matTsv (Join-Path $maps "raw") $tex 2>&1
        $texLog | Select-Object -Last 8 | ForEach-Object { Say "   | $_" }
    } else {
        Say "Pillow 가 있는 파이썬을 못 찾아서 건물 색 그림은 건너뛰어요"
    }
}

$py = Join-Path $scripts "render_map.py"
New-Item -ItemType Directory -Force -Path $render | Out-Null
$blog = Join-Path $logs "blender-map-$Engine-$stamp.txt"
$t1 = Get-Date
Say "블렌더: 지역 배경 렌더 시작 ($Engine)"
$bargs = @("-b", "--factory-startup", "-P", "`"$py`"", "--", "--glb-dir", "`"$glb`"", "--out", "`"$render`"", "--yaws", $Yaws, "--engine", $Engine)
if ($Areas) { $bargs += @("--areas", $Areas) }
if (Test-Path (Join-Path $tex "index.tsv")) { $bargs += @("--tex-dir", "`"$tex`"") }
$b = Start-Process -FilePath $Blender -ArgumentList $bargs -NoNewWindow -Wait -PassThru -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Say ("블렌더 끝 (코드 {0}, {1:N1}분)" -f $b.ExitCode, ((Get-Date) - $t1).TotalMinutes)
Get-Content -Path $blog -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match "er-map" } | Select-Object -Last 30 | ForEach-Object { Say "   | $_" }
$sheet = Join-Path $render "sheet.png"
if (Test-Path $sheet) {
    $zip = Join-Path $maps "render.zip"
    Remove-Item -Path $zip -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $render "*") -DestinationPath $zip -CompressionLevel Fastest
    Say "끝. 결과: $render (한눈에 보기 sheet.png, 한 파일 maps\render.zip) — Claude 에게 '맵 렌더 끝났어' 라고 말해 주세요"
    Finish "ok"
}
Get-Content -Path ($blog + ".err.txt") -Tail 15 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Say "   ! $_" }
if ($Engine -ne "CYCLES") {
    Say "EEVEE 로 안 돼서 CYCLES 로 다시 해요"
    & $PSCommandPath -Root $Root -Game $Game -Blender $Blender -RenderOnly -Areas $Areas -Yaws $Yaws -Engine CYCLES -NoWait
    exit 0
}
Say "렌더가 안 됐어요. Claude 에게 '맵 렌더 안 됐대' 라고 말해 주세요"
Finish "render-failed"
