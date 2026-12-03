# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: 이터널 리턴 게임 파일에서 실험체 1명의 3D 모델 · 동작을 꺼내(고친 AnimeStudio)
# 블렌더로 전투 화면 각도 2D 그림을 렌더해요. 모든 파일은 E:\er-render 아래에만 써요.
#
#   run-eleven.bat 를 더블클릭 (= powershell -File run-character.ps1 -Name Eleven)
#   점검만:  run-character.ps1 -CheckOnly        (check.bat)
#   FBX 도:  run-character.ps1 -Name Eleven -Fbx  (기본은 .glb 만: 빠르고, 렌더는 glb 로 해요)
#   렌더만:  run-character.ps1 -Name Eleven -RenderOnly  (render-eleven.bat, 이미 꺼낸 export 로 2~5분)
#   기본 스킨만: run-character.ps1 -Name Jackie -Lean     (run-all.ps1 이 써요: 다른 스킨 · 로비 소품 · 스킬 소품은 안 꺼내서 1분쯤)
#   모델 이름이 다르면: -Model Debi  (결과 폴더는 -Name, 모델 · 동작 찾기는 -Model. characters.tsv 넷째 칸)
#   무기 정하기: -Weapon Snipe  (동작 이름의 무기 마디. + 로 여럿이면 첫째가 기본, 나머지는 render\forms\<무기>\ 에 따로
#                — 스킬에 따라 무기가 바뀌는 실험체: 알렉스 · 리오 · 헤이즈. characters.tsv 다섯째 칸)
#
# 결과: E:\er-render\<이름>\  (names.tsv · export\ · render\ · 결과.txt · done.txt)  기록: E:\er-render\logs\

param(
    [string]$Name = "Eleven",
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Dotnet = "",
    [string]$Engine = "EEVEE",
    [switch]$Fbx,
    [switch]$RenderOnly,
    [switch]$Lean,
    [string]$Model = "",
    [string]$Weapon = "",
    [switch]$Raw,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Continue"
$started = Get-Date
$work = Join-Path $Root $Name.ToLower()
$logs = Join-Path $Root "logs"
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $work, $logs, $tmp | Out-Null
$stamp = $started.ToString("MMdd-HHmm")
$tag = if ($CheckOnly) { "check" } else { $Name.ToLower() }
Start-Transcript -Path (Join-Path $logs "run-$tag-$stamp.txt") | Out-Null

# 임시 파일도 C 드라이브 말고 E:\er-render\tmp 로
$env:TEMP = $tmp
$env:TMP = $tmp

$progress = if ($CheckOnly) { Join-Path $Root "check.txt" } else { Join-Path $work "progress.txt" }
Remove-Item -Path $progress, (Join-Path $work "done.txt") -ErrorAction SilentlyContinue

function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $progress -Value $line -Encoding UTF8
}

function Finish($code, $state) {
    if (-not $CheckOnly) { Set-Content -Path (Join-Path $work "done.txt") -Value $state -Encoding UTF8 }
    Stop-Transcript | Out-Null
    exit $code
}

function Run($exe, [string[]]$argList, $outFile) {
    $quoted = $argList | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }
    try {
        $p = Start-Process -FilePath $exe -ArgumentList $quoted -WorkingDirectory $work -NoNewWindow -Wait -PassThru `
            -RedirectStandardOutput $outFile -RedirectStandardError ($outFile + ".err.txt")
        return $p.ExitCode
    } catch {
        Say "실행 실패: $exe ($($_.Exception.Message))"
        return -1
    }
}

function Tail($file, $n) {
    if (Test-Path $file) { Get-Content -Path $file -Tail $n -Encoding UTF8 | ForEach-Object { Say "   | $_" } }
}

# ---------------------------------------------------------------- 점검
Say ("시작: {0}{1}" -f $Name, $(if ($CheckOnly) { " (점검만)" } else { "" }))
$ok = $true
$cli = Join-Path $Root "tools\AnimeStudio-er\AnimeStudio.CLI.exe"
$cliDll = Join-Path $Root "tools\AnimeStudio-er\AnimeStudio.CLI.dll"
$renderPy = Join-Path $Root "scripts\render_er.py"
if (-not $Dotnet) {
    $cmd = Get-Command dotnet -ErrorAction SilentlyContinue
    $Dotnet = if ($cmd) { $cmd.Source } else { "C:\Program Files\dotnet\dotnet.exe" }
}
foreach ($need in @($cli, $cliDll, $renderPy, $Blender)) {
    if (Test-Path $need) { Say "있음: $need" } else { Say "없음: $need"; $ok = $false }
}
$runtimes = @(Get-ChildItem -Path "C:\Program Files\dotnet\shared\Microsoft.NETCore.App" -ErrorAction SilentlyContinue | Where-Object { $_.PSIsContainer -and $_.Name -like "9.*" })
if ($runtimes.Count -gt 0) { Say (".NET 9 런타임: " + (($runtimes | ForEach-Object { $_.Name }) -join ", ")) } else { Say ".NET 9 런타임을 못 찾았어요 (AnimeStudio 가 안 뜰 수 있어요)" }
try {
    $mem = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
    Say ("메모리: {0:N0} GB" -f $mem)
} catch { }
$drive = Get-PSDrive -Name ($Root.Substring(0, 1)) -ErrorAction SilentlyContinue
if ($drive) {
    Say ("{0} 드라이브 남은 공간: {1:N1} GB" -f $Root.Substring(0, 1), ($drive.Free / 1GB))
    if ($drive.Free -lt 3GB) { Say "남은 공간이 3GB 보다 적어요"; $ok = $false }
}

# 게임 데이터: 이미 풀려 있는 resources.assets 가 있으면 그것(빠르고 임시 파일 없음), 없으면 data.unity3d
$unpacked = Join-Path $Game "data.unity3d_unpacked\resources.assets"
$packed = Join-Path $Game "data.unity3d"
if (Test-Path $unpacked) {
    $source = $unpacked
    $item = Get-Item $unpacked
    Say ("입력: data.unity3d_unpacked\resources.assets ({0:N1} GB, {1} 에 풀린 것)" -f ($item.Length / 1GB), $item.LastWriteTime.ToString("yyyy-MM-dd"))
    if (-not (Test-Path ($unpacked + ".resS"))) { Say "resources.assets.resS 가 없어요 (그림 · 메시를 못 읽어요)"; $ok = $false }
} elseif (Test-Path $packed) {
    $source = $packed
    Say "입력: data.unity3d (게임 폴더에 임시로 30GB 넘게 풀어요)"
    if ($drive -and $drive.Free -lt 35GB) { Say "data.unity3d 를 풀기엔 공간이 모자라요"; $ok = $false }
} else {
    Say "게임 파일을 못 찾았어요: $Game"; $ok = $false
}
if (Test-Path $Blender) {
    $bv = Join-Path $logs "blender-version-$stamp.txt"
    $null = Run $Blender @("-b", "--factory-startup", "--version") $bv
    $first = Get-Content -Path $bv -TotalCount 1 -ErrorAction SilentlyContinue
    Say "블렌더: $first"
}
if (Test-Path $cli) {
    $hv = Join-Path $logs "animestudio-help-$stamp.txt"
    $code = Run $cli @("--help") $hv
    if ($code -ne 0 -or -not (Select-String -Path $hv -Pattern "map_op" -Quiet)) {
        Say "AnimeStudio.CLI.exe 가 안 떠요 (코드 $code) → dotnet 으로 시험"
        $code = Run $Dotnet @($cliDll, "--help") $hv
        if ($code -eq 0) { Say "dotnet 으로는 떠요. 이번엔 dotnet 으로 돌려요"; $cli = $Dotnet; $useDll = $true } else { Say "dotnet 으로도 안 떠요 (코드 $code)"; Tail ($hv + ".err.txt") 5; $ok = $false }
    } else { Say "AnimeStudio.CLI 실행 됨" }
}
if (-not $ok) { Say "점검 실패: 위의 '없음' · '못' 줄을 Claude 에게 보여 주세요"; Finish 1 "check-failed" }
if ($CheckOnly) { Say "점검 끝: 다 괜찮아요"; Finish 0 "check-ok" }

# ---------------------------------------------------------------- 꺼내기
$export = Join-Path $work "export"
$render = Join-Path $work "render"
$names = Join-Path $work "names.tsv"
if ($RenderOnly) {
    Remove-Item -Recurse -Force -Path $render -ErrorAction SilentlyContinue
} else {
    Remove-Item -Recurse -Force -Path $export, $render -ErrorAction SilentlyContinue
}
$env:ER_LAZY = "1"
# 동작 원본(_raw 폴더, 모델마다 30MB 쯤)은 휴머노이드 동작을 볼 때만: -Raw (12-02 91명 모두 뼈 방식이라 기본은 끔)
if ($Raw) { $env:ER_RAW = "1" } else { Remove-Item Env:ER_RAW -ErrorAction SilentlyContinue }
$env:ER_DUMP_NAMES = $names
# 이름 앞뒤가 다른 글자면 안 돼요 (Mai → Main, Rio → Scenario 같은 것 빼기)
$match = if ($Model) { $Model } else { $Name }
$nameRx = "(?<![A-Za-z])$match(?![a-z])"
$env:ER_ANIM_NAMES = "(?i)$nameRx"
if ($Fbx) { $env:ER_FBX = "1" } else { Remove-Item Env:ER_FBX -ErrorAction SilentlyContinue }

function Export-Animators($pattern, $step) {
    $t0 = Get-Date
    Say "AnimeStudio: 모델 찾기 · 꺼내기 ($pattern)"
    $log = Join-Path $logs "animestudio-$($Name.ToLower())-$step-$stamp.txt"
    $argList = @($source, $export, "--game", "Normal", "--types", "Animator", "--names", $pattern)
    if ($useDll) { $argList = @($cliDll) + $argList }
    $code = Run $cli $argList $log
    Say ("AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $code, ((Get-Date) - $t0).TotalMinutes)
    Tail $log 6
}

# -Lean: 기본 스킨(S000)만. 다른 스킨(_S001~) · 로비 소품 · 스킬 소품(_ANY_ · _SP01) · 이펙트 · 무덤 등은 안 꺼내요
$leanRx = "(?i)^(?!fx)(?!.*_S0*[1-9]\d*(_|$| ))(?!.*(lobby|wp_special|wpl_|slayer_|merge_|projectile|craft_|grave_|_any_|_sp\d))(?=.*$nameRx)"
$exportRx = if ($Lean) { $leanRx } else { "(?i)^(?!fx)(?=.*$nameRx)" }
if ($RenderOnly) { Say "렌더만: 이미 꺼낸 모델을 써요 ($export)" } else { Export-Animators $exportRx "1" }
$glbs = @(Get-ChildItem -Path $export -Recurse -Filter *.glb -ErrorAction SilentlyContinue)

if ($glbs.Count -eq 0 -and -not $RenderOnly -and (Test-Path $names)) {
    # 모델 이름에 실험체 이름이 없으면: Resources 경로에 이름이 든 프리팹 이름으로 다시
    $cands = @(Get-Content -Path $names -Encoding UTF8 | Where-Object { $_ -like "Resource`t*" -and $_ -match "(?i)$match" } |
        ForEach-Object { ($_ -split "`t")[1].Split("/")[-1] } | Where-Object { $_ } | Select-Object -Unique)
    Say ("Resources 경로에서 찾은 이름 {0}개" -f $cands.Count)
    if ($cands.Count -gt 0) {
        # Resources 경로는 소문자라서 대소문자 무시
        $pattern = "(?i)^(" + (($cands | ForEach-Object { [regex]::Escape($_) }) -join "|") + ")$"
        Export-Animators $pattern "2"
        $glbs = @(Get-ChildItem -Path $export -Recurse -Filter *.glb -ErrorAction SilentlyContinue)
    }
}

if ($glbs.Count -eq 0) {
    Say "모델을 못 찾았어요. Claude 에게 '모델 못 찾았대' 라고 말해 주세요 (names.tsv · logs 를 봐요)"
    Finish 2 "no-model"
}

# 몸 · 무기 고르기는 렌더 스크립트가 해요 (er_glb.py: 로비 고화질 몸 + WP_<이름>_S000_R/L 무기를 손에 붙여요)
function ClipCount($glb) {
    $list = [System.IO.Path]::ChangeExtension($glb.FullName, ".clips.txt")
    if (Test-Path $list) { return @(Get-Content $list -Encoding UTF8).Count } else { return 0 }
}
$modelDir = Split-Path -Parent ($glbs | Select-Object -First 1).FullName
$biggest = $glbs | Sort-Object Length -Descending | Select-Object -First 1
Say ("모델 {0}개 (가장 큰 것 {1}, 동작 {2}개)" -f $glbs.Count, $biggest.Name, (ClipCount $biggest))
$rig = [System.IO.Path]::ChangeExtension($biggest.FullName, ".rig.txt")
if (Test-Path $rig) {
    $rigLines = Get-Content $rig -Encoding UTF8 -TotalCount 2
    $rigLines | ForEach-Object { Say "리그: $_" }
    if (($rigLines -join " ") -match "muscle\(humanoid\)Clips=([1-9]\d*)") {
        Say "동작이 휴머노이드(근육) 방식이에요 → 이번 렌더는 자세가 안 움직일 수 있어요. Claude 가 _raw 폴더로 바꿔요"
    }
}

# ---------------------------------------------------------------- 렌더
$weapons = @($Weapon -split "\+" | ForEach-Object { $_.Trim() } | Where-Object { $_ })

function Render-With($engine, $out, $w) {
    $t0 = Get-Date
    Say ("블렌더: 렌더 시작 ({0}{1})" -f $engine, $(if ($w) { ", 무기 $w" } else { "" }))
    $tag = if ($w) { "-$w" } else { "" }
    $log = Join-Path $logs "blender-$($Name.ToLower())$tag-$engine-$stamp.txt"
    $argList = @("-b", "--factory-startup", "-P", $renderPy, "--", "--model-dir", $modelDir, "--name", $match, "--skin", "S000", "--out", $out, "--engine", $engine)
    if ($w) { $argList += @("--weapon", $w) }
    $code = Run $Blender $argList $log
    $sheet = Join-Path $out "sheet_front.png"
    Say ("블렌더 끝 (코드 {0}, {1:N1}분, 견본 {2})" -f $code, ((Get-Date) - $t0).TotalMinutes, $(if (Test-Path $sheet) { "있음" } else { "없음" }))
    if (-not (Test-Path $sheet)) { Tail $log 8; Tail ($log + ".err.txt") 8 }
    return (Test-Path $sheet)
}

$first = if ($weapons.Count -gt 0) { $weapons[0] } else { "" }
$rendered = Render-With $Engine $render $first
$usedEngine = $Engine
if (-not $rendered -and $Engine -ne "CYCLES") {
    Say "EEVEE 로 안 돼서 CYCLES 로 다시 해요 (조금 느려요)"
    Remove-Item -Recurse -Force -Path $render -ErrorAction SilentlyContinue
    $rendered = Render-With "CYCLES" $render $first
    $usedEngine = "CYCLES"
}
# 스킬에 따라 바뀌는 다른 무기 (알렉스 · 리오 · 헤이즈): render\forms\<무기>\ — 안 돼도 이 실험체는 ok
if ($rendered -and $weapons.Count -gt 1) {
    foreach ($w in $weapons[1..($weapons.Count - 1)]) {
        $formOut = Join-Path $render ("forms\" + $w)
        Remove-Item -Recurse -Force -Path $formOut -ErrorAction SilentlyContinue
        if (-not (Render-With $usedEngine $formOut $w)) { Say "무기 $w 렌더는 안 됐어요 (기본 무기 렌더는 그대로)" }
    }
}

$summary = @()
$summary += "실험체: $Name"
$summary += "시간: $([int]((Get-Date) - $started).TotalMinutes)분"
$summary += "입력: $source"
$summary += "꺼낸 모델 $($glbs.Count)개: " + (($glbs | ForEach-Object { $_.Name }) -join ", ")
$summary += "렌더: " + $(if ($rendered) { "됨" } else { "안 됨" })
if (Test-Path $rig) { $summary += Get-Content $rig -Encoding UTF8 -TotalCount 2 }
$actions = Join-Path $render "actions.txt"
if (Test-Path $actions) { $summary += Get-Content $actions -Encoding UTF8 }
Set-Content -Path (Join-Path $work "결과.txt") -Value $summary -Encoding UTF8
Say "끝. 결과: $work"
if ($rendered) { Finish 0 "ok" } else { Finish 3 "render-failed" }
