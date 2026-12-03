# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: 맵(지역) 조사. 게임 data.unity3d 안에 어떤 파일(장면 · level)이 있고, 그 안에 어떤 물체 · 메시가 있는지
# 이름 목록만 써요 (그림 · 모델은 안 꺼내요). 3단계 맵 렌더 · 2단계 공용 무기를 어떻게 할지 Claude 가 이 목록으로 정해요.
#
#   map-check.bat 더블클릭. run-all(91명)이 돌고 있으면 끝날 때까지 기다렸다가 시작해요 (같이 돌면 느려서).
#   20~40분쯤. 결과: E:\er-render\maps\names-all.zip (+ map-check.txt)

param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [switch]$NoWait
)

$ErrorActionPreference = "Continue"
$maps = Join-Path $Root "maps"
$logs = Join-Path $Root "logs"
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $maps, $logs, $tmp | Out-Null
$stamp = (Get-Date).ToString("MMdd-HHmm")
$progress = Join-Path $maps "map-check.txt"
Remove-Item -Path $progress, (Join-Path $maps "done.txt") -ErrorAction SilentlyContinue
$env:TEMP = $tmp
$env:TMP = $tmp

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $progress -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path (Join-Path $maps "done.txt") -Value $state -Encoding UTF8
    exit 0
}

# 1) 91명 렌더가 돌고 있으면 기다리기
if (-not $NoWait) {
    $said = $false
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -match "run-all\.ps1|run-character\.ps1" })
        if ($busy.Count -eq 0) { break }
        if (-not $said) { Say "91명 렌더(run-all)가 돌고 있어서 끝날 때까지 기다려요 (이 창은 그대로 두세요)"; $said = $true }
        Start-Sleep -Seconds 60
    }
}

# 2) 조사용 AnimeStudio (91명 렌더용과 따로: 고친 CLI 하나만 바꿔 끼움)
$base = Join-Path $Root "tools\AnimeStudio-er"
$tool = Join-Path $Root "tools\AnimeStudio-map"
$newCli = Join-Path $Root "tools\er-map\AnimeStudio.CLI.dll"
if (-not (Test-Path $newCli)) { Say "없음: $newCli"; Finish "no-tool" }
Remove-Item -Recurse -Force -Path $tool -ErrorAction SilentlyContinue
Copy-Item -Recurse -Path $base -Destination $tool
Copy-Item -Force -Path $newCli -Destination (Join-Path $tool "AnimeStudio.CLI.dll")
$cli = Join-Path $tool "AnimeStudio.CLI.exe"

$source = Join-Path $Game "data.unity3d"
if (-not (Test-Path $source)) { Say "게임 파일을 못 찾았어요: $source"; Finish "no-game" }
$drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
if ($drive) { Say ("{0} 드라이브 남은 공간: {1:N1} GB" -f $Root.Substring(0, 1), ($drive.Free / 1GB)) }
Say ("입력: data.unity3d ({0:N1} GB) — 이름만 읽어요" -f ((Get-Item $source).Length / 1GB))

# 3) 이름 목록 (아무것도 안 내보내요: --names 가 아무것과도 안 맞음)
$names = Join-Path $maps "names-all.tsv"
$env:ER_LAZY = "1"
$env:ER_DUMP_NAMES = $names
$env:ER_DUMP_SCENES = "1"
# 공용 무기 프리팹 이름도 (resources.assets 의 GameObject 중 무기 이름이 든 것 + MeshFilter 전부): 2단계 무기 붙이기용
$env:ER_DUMP_GO = "(?i)(glove|tonfa|bat|whip|throw|shuriken|bow|crossbow|pistol|rifle|hammer|axe|sword|polearm|spear|nunchaku|rapier|guitar|camera|arcana|vfarm|weapon|wp_)"
Remove-Item Env:ER_ANIM_NAMES -ErrorAction SilentlyContinue
$out = Join-Path $maps "export"
$log = Join-Path $logs "map-check-$stamp.txt"
$t0 = Get-Date
$argList = @("`"$source`"", "`"$out`"", "--game", "Normal", "--types", "Animator", "--names", "^(?!)")
$p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $maps -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $log -RedirectStandardError ($log + ".err.txt")
Say ("AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t0).TotalMinutes)
Get-Content -Path $log -Tail 30 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Say "   | $_" }
if (-not (Test-Path $names)) { Say "이름 목록이 안 나왔어요. Claude 에게 '맵 조사 안 됐대' 라고 말해 주세요"; Finish "no-names" }
Say ("이름 목록: {0:N0} MB" -f ((Get-Item $names).Length / 1MB))
$files = @(Get-Content -Path $names -Encoding UTF8 | Where-Object { $_.StartsWith("File`t") })
Say ("data.unity3d 안 파일 {0}개" -f $files.Count)
$files | Select-Object -First 60 | ForEach-Object { Say "   $_" }

# 4) 작게 묶기 (Claude 가 가져가요)
$zip = Join-Path $maps "names-all.zip"
Remove-Item -Path $zip -ErrorAction SilentlyContinue
Compress-Archive -Path $names -DestinationPath $zip -CompressionLevel Optimal
Say ("묶음: {0} ({1:N0} MB). 끝 — Claude 에게 '맵 조사 끝났어' 라고 말해 주세요" -f $zip, ((Get-Item $zip).Length / 1MB))
Finish "ok"
