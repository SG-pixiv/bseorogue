# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
render_battle.py 전투 배경(지역 21곳 × 4방향)을 지역마다 한 장 골라 게임에 넣어요

  python3 -I -B scripts/er-render/import_arena.py <battle2 폴더> --pick Alley=000,Uptown=090,…  [--blur 5]

- 고른 방향 그림 + 깊이 그림으로 '멀수록 흐리게'(compose_battle.distance_blur, 적 거리 +3m → +40m 에서 흐림 0 → 5px,
  아주 먼 곳은 하늘빛으로 살짝 뿌옇게)를 구워서 1920×1080 WebP → assets/er/render/arena/<지역>.webp
- 발판은 그림에 같이 그려져 있어서 게임의 도트 발판(<바이옴>_a · _b · _b_1~3)은 투명 그림(none.png)으로 바꿔요
- 목록 src/data/bseorogue/render-arena-manifest.ts (자동 생성): 바이옴 키 → 지역 (scripts/er-ui/make_arenas.py 의 BIOME_REGION)
- --pick 에 없는 지역은 battle.json 의 점수(건물이 보이는 정도, render_battle.py)가 가장 높은 방향
- 출처 assets/er/render/arena/sources.json (지역 · 방향 · 카메라 · 실험체 발 자리)
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "er" / "render" / "arena"
MANIFEST = ROOT / "src" / "data" / "bseorogue" / "render-arena-manifest.ts"
ARENAS_PY = ROOT / "scripts" / "er-ui" / "make_arenas.py"
QUALITY = 84
# render_map.py 지역 이름 → 게임 지역 키 (make_arenas.py · regions.ts)
AREA_REGION = {
    "Alley": "alley",
    "Archery": "archery",
    "BargeShip": "barge",
    "Cemetery": "cemetery",
    "Church": "chapel",
    "Factory": "factory",
    "FireStation": "fire",
    "Forest": "forest",
    "GasStation": "gas",
    "Harbor": "harbor",
    "Hospital": "hospital",
    "Hotel": "hotel",
    "Laboratory": "lab",
    "PoliceStation": "police",
    "Pond": "pond",
    "Sandy_Beach": "beach",
    "School": "school",
    "Stream": "stream",
    "Temple": "temple",
    "Uptown": "uptown",
    "Warehouse": "warehouse",
}


def biome_region() -> dict[str, str]:
    """make_arenas.py 를 실행하지 않고 BIOME_REGION 표만 읽어요"""
    tree = ast.parse(ARENAS_PY.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "BIOME_REGION" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("make_arenas.py 에 BIOME_REGION 이 없어요")


def write_manifest(regions: set[str]) -> None:
    # default_bg 는 진화 화면 바탕에도 써서 빼요 (도트 그대로)
    table = {b: r for b, r in sorted(biome_region().items()) if r in regions and b != "default"}
    lines = [
        "/*",
        " * SPDX-FileCopyrightText: 2026 SG",
        " * SPDX-License-Identifier: AGPL-3.0-only",
        " */",
        "",
        "// 자동 생성: scripts/er-render/import_arena.py — 손으로 고치지 않아요",
        "",
        "/** 렌더 전투 배경의 게임 칸 1 = 몇 픽셀 (1920×1080 = 320×180 칸) */",
        "export const BSEO_RENDER_ARENA_K = 6;",
        "",
        "/** 바이옴 키 → 지역 (assets/er/render/arena/<지역>.webp). 여기 없는 바이옴은 도트 배경 그대로 */",
        "export const BSEO_RENDER_ARENA: Readonly<Record<string, string>> = {",
    ]
    lines += [f'  {b}: "{r}",' for b, r in table.items()]
    lines += ["};", ""]
    MANIFEST.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compose_battle import depth_meters, distance_blur  # noqa: PLC0415

    import numpy as np  # noqa: PLC0415

    ap = argparse.ArgumentParser()
    ap.add_argument("battle", type=Path)
    ap.add_argument("--pick", default="", help="지역=방향,… (Alley=000)")
    ap.add_argument("--blur", type=float, default=5.0)
    args = ap.parse_args()
    info = json.loads((args.battle / "battle.json").read_text(encoding="utf-8"))
    w, h = info["size"]
    picks = dict(x.split("=", 1) for x in args.pick.split(",") if "=" in x)
    by_area: dict[str, list[tuple[str, dict]]] = {}
    for name, im in sorted(info["images"].items()):
        if (args.battle / name).exists():
            by_area.setdefault(im["area"], []).append((name, im))
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {}
    for area, items in sorted(by_area.items()):
        region = AREA_REGION.get(area)
        if not region:
            print(f"건너뜀 {area}: 게임 지역 키가 없어요")
            continue
        want = picks.get(area)
        chosen = next((x for x in items if want and x[1].get("yaw") is not None and f"{round(x[1]['yaw']) % 360:03d}" == want), None)
        if chosen is None:
            chosen = max(items, key=lambda x: x[1].get("score", 0.0))
        name, im = chosen
        with Image.open(args.battle / name) as bg:
            canvas = bg.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        depth = im.get("depth")
        if depth and (args.battle / depth).exists() and args.blur > 0:
            cam0 = np.array(im["camera"]["location"])
            e_dist = float(np.linalg.norm(np.array(im["enemy_world"]) - cam0))
            canvas = distance_blur(
                canvas, depth_meters(args.battle / depth, (w, h)), near=e_dist + 3.0, far=e_dist + 40.0, max_sigma=args.blur
            ).convert("RGB")
        out = OUT / f"{region}.webp"
        canvas.save(out, "WEBP", quality=QUALITY, method=6)
        sources[region] = {
            "area": area,
            "ko": im.get("ko", ""),
            "yaw": im.get("yaw"),
            "file": name,
            "player_px": im.get("player_px"),
            "enemy_px": im.get("enemy_px"),
            "camera": im.get("camera"),
        }
        print(f"{region:10s} ← {name} ({out.stat().st_size // 1024} KB)")
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(OUT / "none.png")
    (OUT / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_manifest({p.stem for p in OUT.glob("*.webp")})
    print(f"지역 {len(sources)}곳 → {OUT}, 목록 {MANIFEST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
