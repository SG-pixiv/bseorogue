# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-10: 스킨 진화 렌더 고치기 한 번에 (skins-redo-1210.bat 이 불러요)
#  1) 재키 · 아야 · 피오라(무기 폴더 고치기 전에 돌았음) · 리 다이린(S005 가져오기 오류) 다시 렌더
#  2) pack-skins 를 비우고 전부 다시 묶기 (4096 넘는 그림은 건너뛰고 pack-result.tsv 에 too-big)
#  3) too-big 이 나온 실험체만 다시 렌더 (render_er.py 가 이제 로비 무대 같은 큰 물건을 숨겨요) → 그 사람만 다시 묶기
#  끝: E:\er-render\skins-redo-1210-done.txt · 진행 E:\er-render\skins-progress.txt
param([string]$Root = "E:\er-render")
$ErrorActionPreference = "Continue"
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$progress = Join-Path $Root "skins-progress.txt"
$done = Join-Path $Root "skins-redo-1210-done.txt"
Remove-Item -Path $done -ErrorAction SilentlyContinue
function Say($msg) {
    $line = "[{0}] {1}" -f (Get-Date).ToString("MM-dd HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $progress -Value $line -Encoding UTF8
}
Say "고치기 1/3: 재키 · 아야 · 피오라 · 리 다이린 다시"
& (Join-Path $scripts "skins-1210.ps1") -Root $Root -Redo -Only "Jackie,Aya,Fiora,LiDailin"

Say "고치기 2/3: pack-skins 비우고 전부 다시 묶기"
Remove-Item -Recurse -Force -Path (Join-Path $Root "pack-skins") -ErrorAction SilentlyContinue
& (Join-Path $scripts "pack-render.ps1") -Root $Root -Src (Join-Path $Root "skins") -Name "pack-skins"

$tsv = Join-Path $Root "pack-skins\pack-result.tsv"
$big = @()
if (Test-Path $tsv) {
    $big = @(Get-Content $tsv -Encoding UTF8 | Where-Object { $_ -match "`ttoo-big`t" } | ForEach-Object { ($_ -split "`t")[1] -replace "_s[12]$", "" } | Sort-Object -Unique)
}
if ($big.Count -gt 0) {
    $names = @()
    $tsvRows = @(Get-Content (Join-Path $scripts "skins-1210.tsv") -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith("#") })
    foreach ($b in $big) {
        $row = $tsvRows | Where-Object { (($_ -split "`t")[1]).ToLower() -eq $b } | Select-Object -First 1
        if ($row) { $names += ($row -split "`t")[1] }
    }
    Say ("고치기 3/3: 너무 큰 그림 다시 렌더 ({0})" -f ($names -join ", "))
    if ($names.Count -gt 0) {
        & (Join-Path $scripts "skins-1210.ps1") -Root $Root -Redo -Only ($names -join ",")
    }
} else {
    Say "고치기 3/3: 너무 큰 그림 없음"
}
Set-Content -Path $done -Value ("끝 " + (Get-Date).ToString("MM-dd HH:mm")) -Encoding UTF8
Say "고치기 끝: E:\er-render\pack-skins.zip"
