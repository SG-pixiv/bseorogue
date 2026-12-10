# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
이미 넣은 렌더 묶음(assets/er/render/char/<번호>_<방향>[_모습].webp · .json)의 크기만 바꿔요 (줄이기만)

  python3 -I -B scripts/er-render/rescale_pack.py 903=0.85/1.1 904=0.9/1.1 902=1.0/1.05 [--quality 75]

12-10: 게임 화면 검수(extras_check.py)에서 위클라인 · 감마 머리가 화면 위로 잘렸는데 SG PC 가 꺼져 있어서
다시 렌더 · 묶지 않고 저장소 묶음을 그대로 줄였어요. 조각마다 줄이고 발 기준 거리(dx · dy)도 같은 비율,
pack_render.py 와 같은 선반 배치로 다시 묶어요. 다음에 PC 로 묶을 때는 extras.tsv 키 배율(새 값)이 쓰여요.
끝나면 import_render.write_manifest() 로 목록(render-manifest.ts)의 서 있기 자리도 새로
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import import_render
from pack_render import ATLAS_W, MAX_SIDE, PAD, pack
from PIL import Image

CHAR = Path(__file__).resolve().parents[2] / "assets" / "er" / "render" / "char"


def rescale_one(json_path: Path, factor: float, quality: int) -> str:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    webp = json_path.with_suffix(".webp")
    src = Image.open(webp).convert("RGBA")
    names, pieces, offsets = [], [], []
    for slot, frames in data["slots"].items():
        for x, y, w, h, dx, dy in frames:
            names.append(slot)
            if w <= 1 and h <= 1:
                pieces.append(None)
                offsets.append((0, 0))
                continue
            crop = src.crop((x, y, x + w, y + h))
            nw, nh = max(1, round(w * factor)), max(1, round(h * factor))
            pieces.append(crop.resize((nw, nh), Image.LANCZOS))
            offsets.append((dx * factor, dy * factor))
    for width in (ATLAS_W, 2560, 3072, 3584, MAX_SIDE):
        spots, height = pack(pieces, width)
        if height <= MAX_SIDE:
            break
    sheet = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    out: dict[str, list[list[int]]] = {}
    for slot, p, spot, (dx, dy) in zip(names, pieces, spots, offsets, strict=True):
        if p is not None:
            sheet.paste(p, spot[:2])
            out.setdefault(slot, []).append([*spot, round(dx), round(dy)])
        else:
            out.setdefault(slot, []).append([0, 0, 1, 1, 0, 0])
    used_w = max((s[0] + s[2] for s in spots), default=1) + PAD
    sheet = sheet.crop((0, 0, min(width, used_w), height))
    sheet.save(webp, "WEBP", quality=quality, method=6, alpha_quality=90)
    json_path.write_text(json.dumps({"v": data.get("v", 1), "k": data["k"], "slots": out}, ensure_ascii=False), encoding="utf-8")
    # 서 있기 첫 장(고르기 · 정보 화면)도 새 크기로
    stem = json_path.stem
    if re.fullmatch(r"\d+_(front|back)", stem):
        x, y, w, h = out["idle"][0][:4]
        still = sheet.crop((x, y, x + w, y + h))
        still.save(CHAR / f"{stem}_still.webp", "WEBP", quality=import_render.STILL_QUALITY, method=6)
    return f"{stem}: ×{factor:.3f} → {sheet.width}x{sheet.height}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+", help="번호=새키/옛키 (예: 903=0.85/1.1)")
    ap.add_argument("--quality", type=int, default=75)
    args = ap.parse_args()
    for spec in args.specs:
        code, ratio = spec.split("=")
        new, old = (float(v) for v in ratio.split("/"))
        factor = new / old
        if factor >= 1:
            raise SystemExit(f"{spec}: 줄이기만 돼요 (키우면 흐려져요, PC 로 다시 묶기)")
        for j in sorted(CHAR.glob(f"{code}_*.json")):
            print(rescale_one(j, factor, args.quality))
    import_render.write_manifest()
    print("목록 다시 씀")


if __name__ == "__main__":
    main()
