# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10 고르기 화면 얼굴 · 투사체 (pick-1210.bat)
#  SG "실험체 선택창에서 얼굴이 안 보여" · "총알이나 화살 등 각 스킬 사용 시 나가는 것도 확인해서 적용"
#  1) 투사체 꺼내기: resources.assets 의 투사체 메시(화살 · 석궁 볼트 · 비앙카 · 리오 · 칼라 R · 유민 · 레니 · 가넷 R · 코렐라인 · 에키온 · 이렘)
#     → props\glb, 공용 던지는 무기(표창 · 카드 · 독침 · 차크람 · 수류탄 · 쇠공 · 유리병)와 같이 render_prop.py 로 한 장씩 → props\png
#  2) 고르기 화면 한 장: 91명 기본 모델 서 있기 첫 장을 얼굴 쪽에서 (run-character -RenderOnly -Views pick -OutName pick -StillOnly)
#  3) 묶기: pack-pick.zip (<이름>\pick\still_pick.png · actions.txt + props\png)
#  4) 이어서 final3-1210.ps1 (스킬 동작 12명 기본 · 스킨 19명 다시 → pack-fix1210b.zip · pack-fix1210t.zip)
#  진행 E:\er-render\pick-1210.txt · 끝 E:\er-render\pick-1210-done.txt
param(
    [string]$Root = "E:\er-render",
    [string]$Game = "E:\Program Files (x86)\steam\steamapps\common\Eternal Return\EternalReturn_Data",
    [string]$Blender = "E:\Program Files\Brender\blender.exe",
    [string]$Engine = "EEVEE"
)
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root "pick-1210.txt"
$done = Join-Path $Root "pick-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
Set-Content -Path $log -Value "" -Encoding UTF8
function Say($m) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $m
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
}
$t0 = Get-Date
$tmp = Join-Path $Root "tmp"
New-Item -ItemType Directory -Force -Path $tmp, (Join-Path $Root "logs") | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

# ---------------------------------------------------------------- 1) 투사체
$props = Join-Path $Root "props"
$pglb = Join-Path $props "glb"
$ppng = Join-Path $props "png"
Remove-Item -Recurse -Force -Path $pglb, $ppng -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $pglb, $ppng | Out-Null
Say "1/3 투사체 꺼내기 (resources.assets)"
$tool = Join-Path $Root "tools\AnimeStudio-map"
$cli = Join-Path $tool "AnimeStudio.CLI.exe"
$source = Join-Path $Game "data.unity3d"
$env:ER_LAZY = "1"
Remove-Item Env:ER_DUMP_NAMES, Env:ER_DUMP_SCENES, Env:ER_DUMP_GO, Env:ER_ANIM_NAMES, Env:ER_RAW, Env:ER_DUMP_MATS_RAW, Env:ER_FBX -ErrorAction SilentlyContinue
$env:ER_EXPORT_GO = "(?i)(^|/)(FX_Projectile_(Arrow|CrossBow)_01|FX_BI_(Bianca|Rio|YuMin)_Projectile_\d+|FX_BI_Karla_Skill04_Projectile|FX_FBX_(Coraline|Garnet_Skill04|Irem_Defult|Leni_(Passive|Skill00|Skill01))_Projectile|Projectile_FX_BI_Echion_Skill0[12]_01|Projectile_FX_BI_(Hyejin_Skill0[134]|Shoichi_Skill01_Attack|Xiukai_Skill01|Niah_NormalAttack|Chiara_Skill04_Atk|Justyna_Bullet_SP0[23]|Irem_Skill01_BoundBall_1|Adina_Skill03_(Sun|Moon|Star)_Attack))$"
$env:ER_EXPORT_GO_OUT = $pglb
$env:ER_EXPORT_GO_FILE = "resources.assets"
$blog = Join-Path $Root ("logs\pick-1210-props-" + (Get-Date -Format "MMdd-HHmm") + ".txt")
$t = Get-Date
$argList = @("`"$source`"", "`"$props`"", "--game", "Normal", "--types", "Texture2D", "--names", "`"(?i)^FX_(Projectile|BI|FBX)_.*(Arrow|CrossBow|Projectile|Bianca|Rio|Karla|YuMin|Leni|Garnet|Coraline|Echion|Irem).*`"")
$p = Start-Process -FilePath $cli -ArgumentList $argList -WorkingDirectory $props -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput $blog -RedirectStandardError ($blog + ".err.txt")
Say ("   AnimeStudio 끝 (코드 {0}, {1:N1}분)" -f $p.ExitCode, ((Get-Date) - $t).TotalMinutes)
Remove-Item Env:ER_EXPORT_GO, Env:ER_EXPORT_GO_OUT, Env:ER_EXPORT_GO_FILE -ErrorAction SilentlyContinue
$tsvExp = Join-Path $pglb "scene-export.tsv"
if (Test-Path $tsvExp) { Get-Content $tsvExp -Encoding UTF8 | Select-Object -First 40 | ForEach-Object { Say "   | $_" } }
$list = @(Get-ChildItem -Path $pglb -Filter *.glb -ErrorAction SilentlyContinue)
$common = @(Get-ChildItem -Path (Join-Path $Root "weapons\glb") -Filter *.glb -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^Weapon_(Shuriken|Throw)_" -and $_.Name -notmatch "\(\d+\)" })
Say ("   투사체 .glb {0}개 + 공용 던지는 무기 {1}개" -f $list.Count, $common.Count)
$renderProp = Join-Path $scripts "render_prop.py"
foreach ($g in @($list + $common)) {
    $out = Join-Path $ppng ([System.IO.Path]::GetFileNameWithoutExtension($g.Name) + ".png")
    $plog = Join-Path $Root ("logs\prop-" + [System.IO.Path]::GetFileNameWithoutExtension($g.Name) + ".txt")
    $a = @("-b", "--factory-startup", "-P", "`"$renderProp`"", "--", "--glb", "`"$($g.FullName)`"", "--out", "`"$out`"", "--size", "256", "--engine", $Engine)
    $q = Start-Process -FilePath $Blender -ArgumentList $a -NoNewWindow -Wait -PassThru -RedirectStandardOutput $plog -RedirectStandardError ($plog + ".err.txt")
    Say ("   {0}: {1}" -f $g.Name, $(if (Test-Path $out) { "ok" } else { "안 됨 (코드 $($q.ExitCode))" }))
}

# ---------------------------------------------------------------- 2) 고르기 화면 한 장
$runner = Join-Path $scripts "run-character.ps1"
$rows = @(Get-Content (Join-Path $scripts "characters.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
        $c = $_ -split "`t"
        [pscustomobject]@{ Code = $c[0]; Name = $c[1]; Ko = $c[2]; Model = $(if ($c.Count -gt 3) { $c[3].Trim() } else { "" }); Weapon = $(if ($c.Count -gt 4) { $c[4].Trim() } else { "" }) }
    })
Say ("2/3 고르기 화면 한 장 (얼굴 쪽): {0}명" -f $rows.Count)
$i = 0
$okN = 0
foreach ($r in $rows) {
    $i++
    $s = Get-Date
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-Name", $r.Name, "-RenderOnly", "-Views", "pick", "-OutName", "pick", "-StillOnly", "-Engine", $Engine)
    if ($r.Model) { $argList += @("-Model", $r.Model) }
    if ($r.Weapon) { $argList += @("-Weapon", (($r.Weapon -split ",")[0]).Trim()) }
    & powershell @argList | Out-Null
    $still = Join-Path (Join-Path (Join-Path $Root $r.Name.ToLower()) "pick") "still_pick.png"
    $ok = Test-Path $still
    if ($ok) { $okN++ }
    Say ("   ({0}/{1}) {2} {3}: {4} ({5:N1}분)" -f $i, $rows.Count, $r.Name, $r.Ko, $(if ($ok) { "ok" } else { "안 됨" }), ((Get-Date) - $s).TotalMinutes)
}

# ---------------------------------------------------------------- 3) 묶기
Say ("3/3 묶기: 고르기 그림 {0}장 + 투사체" -f $okN)
$stage = Join-Path $Root "pack-pick"
Remove-Item -Recurse -Force -Path $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path (Join-Path $stage "pick"), (Join-Path $stage "props") | Out-Null
foreach ($r in $rows) {
    $d = Join-Path (Join-Path $Root $r.Name.ToLower()) "pick"
    if (Test-Path (Join-Path $d "still_pick.png")) {
        Copy-Item -Force -Path (Join-Path $d "still_pick.png") -Destination (Join-Path $stage ("pick\{0}_{1}.png" -f $r.Code, $r.Name.ToLower()))
        Copy-Item -Force -Path (Join-Path $d "actions.txt") -Destination (Join-Path $stage ("pick\{0}_{1}.txt" -f $r.Code, $r.Name.ToLower())) -ErrorAction SilentlyContinue
    }
}
Get-ChildItem -Path $ppng -File -ErrorAction SilentlyContinue | ForEach-Object { Copy-Item -Force -Path $_.FullName -Destination (Join-Path $stage "props") }
if (Test-Path $tsvExp) { Copy-Item -Force -Path $tsvExp -Destination (Join-Path $stage "props\scene-export.tsv") }
$zip = Join-Path $Root "pack-pick.zip"
Remove-Item -Force -Path $zip -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zip -CompressionLevel Optimal
Say ("끝 ({0:N0}분): pack-pick.zip {1:N1}MB — Claude 가 가져가요" -f ((Get-Date) - $t0).TotalMinutes, ((Get-Item $zip).Length / 1MB))
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
# 이어서 마지막 렌더 (스킬 동작 12명 · 스킨 소품 2차, final3-1210.ps1)
Say "이어서 final3-1210 (스킬 동작 · 스킨 소품) 시작"
& (Join-Path $scripts "final3-1210.ps1") -Root $Root -Engine $Engine
