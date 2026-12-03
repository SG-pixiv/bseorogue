# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그 12-03: 실험체마다 꺼낸 모델 폴더에 든 .glb 이름 목록 (전용 무기 이름이 WP_<이름>_S000_R_... 꼴이 아닌 것 찾기)
# scan-1203.bat 더블클릭 → E:\er-render\scan-1203.txt (1분 안)

param([string]$Root = "E:\er-render")
$out = Join-Path $Root "scan-1203.txt"
$lines = New-Object System.Collections.Generic.List[string]
Get-ChildItem -Path $Root -Directory | Sort-Object Name | ForEach-Object {
    $dir = Join-Path $_.FullName "export\Animator"
    if (Test-Path $dir) {
        Get-ChildItem -Path $dir -Filter *.glb -File | Sort-Object Name | ForEach-Object {
            $side = $_.FullName -replace '\.glb$', '.active.json'
            $act = ""
            if (Test-Path $side) { $act = (Get-Content -Raw -Path $side -Encoding UTF8) -replace '\s+', ' ' }
            $lines.Add(("{0}`t{1}`t{2}`t{3}" -f $_.Directory.Parent.Parent.Name, $_.Name, $_.Length, $act))
        }
    }
}
[System.IO.File]::WriteAllLines($out, $lines, (New-Object System.Text.UTF8Encoding($true)))
Set-Content -Path (Join-Path $Root "scan-1203-done.txt") -Value ("done " + $lines.Count) -Encoding UTF8
