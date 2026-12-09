# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: 렌더 그림(실험체마다 1024px 150장쯤)을 게임에 넣을 그림 묶음으로 (pack_render.py)
#   실험체 · 방향마다 WebP 한 장 + JSON → E:\er-render\pack\ , 다 묶은 zip → E:\er-render\pack.zip
#   pack-render.bat 더블클릭. 89명 10~20분. 렌더 그림 · 모델은 안 바꾸고 읽기만 해요
#
#   -Only eleven,jackie  몇 명만     -K 3  게임 칸 1 = 몇 픽셀     -Quality 75  WebP 품질
#   -Src E:\er-render\skins -Name pack-skins  다른 렌더 폴더 (12-10 스킨 진화) → E:\er-render\pack-skins\ · pack-skins.zip

param(
    [string]$Root = "E:\er-render",
    [string]$Only = "",
    [double]$K = 3,
    [int]$Quality = 75,
    [string]$Src = "",
    [string]$Name = "pack"
)

$ErrorActionPreference = "Continue"
$out = Join-Path $Root $Name
$log = Join-Path $Root "$Name-log.txt"
$zip = Join-Path $Root "$Name.zip"
$src = if ($Src) { $Src } else { $Root }
Remove-Item -Path $log, (Join-Path $Root "$Name-done.txt") -ErrorAction SilentlyContinue

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Finish($state) {
    Set-Content -Path (Join-Path $Root "$Name-done.txt") -Value $state -Encoding UTF8
    exit 0
}

# 1) Pillow · numpy 가 있는 파이썬 찾기 (ComfyUI 포터블 파이썬 먼저)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$candidates = @(
    "E:\AI\ComfyUI_windows_portable\python_embeded\python.exe",
    "py -3",
    "python",
    "python3"
)
$py = $null
foreach ($c in $candidates) {
    $parts = @($c -split " ")
    $exe = $parts[0]
    if ($exe -like "*:\*" -and -not (Test-Path $exe)) { continue }
    if ($exe -notlike "*:\*" -and -not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $rest = @($parts | Select-Object -Skip 1)
    $check = & $exe @rest -c "import numpy; from PIL import features; print('ok' if features.check('webp') else 'no-webp')" 2>$null
    if ("$check".Trim() -eq "ok") { $py = $parts; break }
}
if (-not $py) {
    Say "Pillow(WebP) · numpy 가 있는 파이썬을 못 찾았어요 (ComfyUI 포터블 파이썬 E:\AI\ComfyUI_windows_portable\python_embeded 가 있으면 그걸 써요)"
    Finish "no-python"
}
Say ("파이썬: " + ($py -join " "))

$script = Join-Path $Root "scripts\pack_render.py"
if (-not (Test-Path $script)) { Say "없음: $script"; Finish "no-script" }

# 2) 묶기
Say "그림 묶기 시작 (k=$K, 품질 $Quality) → $out"
$exe = $py[0]
$rest = @($py | Select-Object -Skip 1)
$args2 = @("-X", "utf8", "-I", "-B", $script, $src, $out, "--k", "$K", "--quality", "$Quality")
if ($Only) { $args2 += @("--only", $Only) }
$t = Get-Date
& $exe @rest @args2 2>&1 | ForEach-Object {
    $line = "$_"
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}
Say ("묶기 끝 ({0:N1}분)" -f ((Get-Date) - $t).TotalMinutes)

# 3) 한 파일로 (Claude 가 한 번에 가져가요)
$files = @(Get-ChildItem -Path $out -File | Where-Object { $_.Extension -in ".webp", ".json", ".tsv" })
if ($files.Count -eq 0) { Say "나온 파일이 없어요"; Finish "empty" }
Remove-Item -Path $zip -ErrorAction SilentlyContinue
Compress-Archive -Path ($files | ForEach-Object { $_.FullName }) -DestinationPath $zip -CompressionLevel Fastest
$mb = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Say "zip: $zip ($mb MB, 파일 $($files.Count)개)"
Finish "ok"
