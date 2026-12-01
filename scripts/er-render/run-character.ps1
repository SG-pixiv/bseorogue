# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: 이터널 리턴 게임 파일에서 실험체 1명의 3D 모델 · 동작을 꺼내(고친 AnimeStudio)
# 블렌더로 전투 화면 각도 2D 그림을 렌더해요. 모든 파일은 E:\er-render 아래에만 써요.
#
#   run-eleven.bat 를 더블클릭 (= powershell -File run-character.ps1 -Name Eleven)
#
# 결과: E:\er-render\<이름>\  (names.tsv · export\ · render\ · 결과.txt)  기록: E:\er-render\logs\

param(
    [string]$Name = "Eleven",
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE"
)

$ErrorActionPreference = "Continue"
$started = Get-Date
$work = Join-Path $Root $Name.ToLower()
$logs = Join-Path $Root "logs"
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $work, $logs, $tmp | Out-Null
$stamp = $started.ToString("MMdd-HHmm")
Start-Transcript -Path (Join-Path $logs "run-$($Name.ToLower())-$stamp.txt") | Out-Null

# 임시 파일도 C 드라이브 말고 E:\er-render\tmp 로
$env:TEMP = $tmp
$env:TMP = $tmp

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path (Join-Path $work "progress.txt") -Value $line -Encoding UTF8
}

function Run($exe, [string[]]$argList, $outFile) {
    $quoted = $argList | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }
    $p = Start-Process -FilePath $exe -ArgumentList $quoted -WorkingDirectory $work -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $outFile -RedirectStandardError ($outFile + ".err.txt")
    return $p.ExitCode
}

Remove-Item -Path (Join-Path $work "progress.txt"), (Join-Path $work "done.txt") -ErrorAction SilentlyContinue
Say "시작: $Name"

$cli = Join-Path $Root "tools\AnimeStudio-er\AnimeStudio.CLI.exe"
$renderPy = Join-Path $Root "scripts\render_er.py"
if (-not (Test-Path $cli)) { Say "AnimeStudio 고친 판이 없어요: $cli"; Stop-Transcript | Out-Null; exit 1 }
if (-not (Test-Path $Blender)) { Say "블렌더가 없어요: $Blender"; Stop-Transcript | Out-Null; exit 1 }

$drive = Get-PSDrive -Name ($Root.Substring(0, 1))
Say ("E 드라이브 남은 공간: {0:N1} GB" -f ($drive.Free / 1GB))

# 게임 데이터: 이미 풀려 있는 resources.assets 가 있으면 그것(빠르고 임시 파일 없음), 없으면 data.unity3d
$unpacked = Join-Path $Game "data.unity3d_unpacked\resources.assets"
if (Test-Path $unpacked) {
    $source = $unpacked
    Say "입력: data.unity3d_unpacked\resources.assets ($((Get-Item $unpacked).LastWriteTime.ToString('yyyy-MM-dd')) 에 풀린 것)"
} else {
    $source = Join-Path $Game "data.unity3d"
    Say "입력: data.unity3d (게임 폴더에 임시로 30GB 넘게 풀어요)"
}

$export = Join-Path $work "export"
$names = Join-Path $work "names.tsv"
$env:ER_LAZY = "1"
$env:ER_DUMP_NAMES = $names
$env:ER_ANIM_NAMES = "(?i)$Name"

function Export-Animators($pattern, $tag) {
    Say "AnimeStudio: 모델 찾기 · 꺼내기 ($pattern)"
    $code = Run $cli @($source, $export, "--game", "Normal", "--types", "Animator", "--names", $pattern) (Join-Path $logs "animestudio-$($Name.ToLower())-$tag-$stamp.txt")
    Say "AnimeStudio 끝 (코드 $code)"
}

Export-Animators "(?i)^(?!fx).*$Name" "1"
$glbs = @(Get-ChildItem -Path $export -Recurse -Filter *.glb -ErrorAction SilentlyContinue)

if ($glbs.Count -eq 0 -and (Test-Path $names)) {
    # 모델 이름에 실험체 이름이 없으면: Resources 경로에 이름이 든 프리팹 이름으로 다시
    $cands = Get-Content -Path $names -Encoding UTF8 | Where-Object { $_ -like "Resource`t*" -and $_ -match "(?i)$Name" } |
        ForEach-Object { ($_ -split "`t")[1].Split("/")[-1] } | Where-Object { $_ } | Select-Object -Unique
    if ($cands.Count -gt 0) {
        # Resources 경로는 소문자라서 대소문자 무시
        $pattern = "(?i)^(" + (($cands | ForEach-Object { [regex]::Escape($_) }) -join "|") + ")$"
        Export-Animators $pattern "2"
        $glbs = @(Get-ChildItem -Path $export -Recurse -Filter *.glb -ErrorAction SilentlyContinue)
    }
}

if ($glbs.Count -eq 0) {
    Say "모델을 못 찾았어요. names.tsv 를 Claude 에게 보여 주세요."
    Set-Content -Path (Join-Path $work "done.txt") -Value "no-model" -Encoding UTF8
    Stop-Transcript | Out-Null
    exit 2
}

# 기본 스킨(이름이 딱 맞는 것) → 동작이 가장 많은 것 → 가장 큰 것
function ClipCount($glb) {
    $list = [System.IO.Path]::ChangeExtension($glb.FullName, ".clips.txt")
    if (Test-Path $list) { return @(Get-Content $list -Encoding UTF8).Count } else { return 0 }
}
$exact = $glbs | Where-Object { $_.BaseName -match "(?i)^(char_)?$Name(_s0*0)?$" } | Select-Object -First 1
$main = if ($exact) { $exact } else { $glbs | Sort-Object @{ Expression = { ClipCount $_ } ; Descending = $true }, @{ Expression = { $_.Length } ; Descending = $true } | Select-Object -First 1 }
Say ("모델 {0}개, 렌더할 것: {1} (동작 {2}개, {3:N1} MB)" -f $glbs.Count, $main.Name, (ClipCount $main), ($main.Length / 1MB))

$render = Join-Path $work "render"
Say "블렌더: 렌더 시작 ($Engine)"
$code = Run $Blender @("-b", "--factory-startup", "-P", $renderPy, "--", "--model", $main.FullName, "--out", $render, "--engine", $Engine) (Join-Path $logs "blender-$($Name.ToLower())-$stamp.txt")
Say "블렌더 끝 (코드 $code)"

$summary = @()
$summary += "실험체: $Name"
$summary += "시간: $([int]((Get-Date) - $started).TotalMinutes)분"
$summary += "꺼낸 모델: " + (($glbs | ForEach-Object { "$($_.Name) ($(ClipCount $_)개 동작)" }) -join ", ")
$summary += "렌더한 모델: $($main.Name)"
$actions = Join-Path $render "actions.txt"
if (Test-Path $actions) { $summary += Get-Content $actions -Encoding UTF8 }
Set-Content -Path (Join-Path $work "결과.txt") -Value $summary -Encoding UTF8
Set-Content -Path (Join-Path $work "done.txt") -Value "ok" -Encoding UTF8
Say "끝. 결과: $work"
Stop-Transcript | Out-Null
