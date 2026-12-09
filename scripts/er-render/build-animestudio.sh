#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
#
# 블서로그: 고친 AnimeStudio(유니티 6 동작 버그 · 필요한 것만 읽기 · .glb 저장)를 다시 만들어요.
# 리눅스 작업 공간에서 돌려요. 결과 폴더를 통째로 E:\er-render\tools\AnimeStudio-er 에 넣으면 돼요.
#
#   bash scripts/er-render/build-animestudio.sh [결과 폴더=/tmp/as-build]
set -euo pipefail
OUT="${1:-/tmp/as-build}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC=/tmp/src/AnimeStudio
DOTNET=/tmp/dotnet/dotnet
if [ ! -x "$DOTNET" ]; then
  curl -sSL -o /tmp/dotnet-install.sh https://builds.dotnet.microsoft.com/dotnet/scripts/v1/dotnet-install.sh
  bash /tmp/dotnet-install.sh --channel 9.0 --install-dir /tmp/dotnet --no-path
fi
if [ ! -d "$SRC" ]; then
  git clone -q https://github.com/Escartem/AnimeStudio.git "$SRC"
fi
cd "$SRC"
git am --abort 2>/dev/null || true
git checkout -q -f 76234e9
git -c user.name=er-fix -c user.email=er-fix@localhost am -q "$HERE/animestudio-er-fix.patch"   # .NET 10 대상 빼기 포함
git -c user.name=er-fix -c user.email=er-fix@localhost am -q "$HERE/animestudio-er-fix2.patch"  # 12-04 ER_ANIM_FILE (파일 하나의 Animator 만)
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
"$DOTNET" build AnimeStudio.CLI/AnimeStudio.CLI.csproj -c Release -p:EnableWindowsTargeting=true -o "$OUT"
rm -f "$OUT"/log.txt "$OUT"/log_prev.txt
# 처음엔 가벼운 종류만 읽고(나머지는 필요할 때), Animator 만 내보내기 · 같은 이름도 다 저장 · 기록 파일
python3 - "$OUT/AnimeStudio.CLI.dll.config" <<'PY'
import json, re, sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
m = re.search(r"<add key=\"types\" value='(.*?)' />", s)
types = json.loads(m.group(1))
light = {"GameObject", "Transform", "RectTransform", "Animator", "SkinnedMeshRenderer", "MeshRenderer", "MeshFilter", "ResourceManager", "AssetBundle"}
for k in types:
    types[k] = {"Item1": k in light, "Item2": k == "Animator"}
s = s.replace(m.group(0), "<add key=\"types\" value='%s' />" % json.dumps(types, separators=(",", ":")))
for key, old, new in (("allowDuplicates", "False", "True"), ("openAfterExport", "True", "False"), ("enableFileLogging", "False", "True")):
    s = s.replace(f'key="{key}" value="{old}"', f'key="{key}" value="{new}"')
open(p, "w", encoding="utf-8").write(s)
PY
echo "끝: $OUT"
