# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
게임에 넣은 렌더 그림 검수 (12-04 SG "게임에 적용했을때 확실히 검수해줘 깨진부분이나 오류있는지")

  python3 -I -B scripts/er-render/check_render.py [--only 903,911] [--sheets /tmp/check]

assets/er/render/char/<번호>_<방향>[_<모습>].json · .webp 를 다 읽어서 장마다 봐요.
- 빈 장 · 거의 빈 장 (불투명 픽셀이 그 동작 가운데값의 25% 아래)
- 갑자기 커지거나 작아지는 장 (앞 장보다 넓이가 2.2 배 넘게 바뀜, 쓰러짐 · 나타나기 동작 빼고)
- 발 위치가 튀는 서 있기 (서 있기 장끼리 발 기준 아래 끝이 키의 15% 넘게 다름)
- 서 있기 · 공격이 없음, 앞 · 뒤 중 하나만 있음
- 그림 칸이 묶음 밖으로 나감 (import_render.py 와 같은 검사)
--sheets 를 주면 번호마다 동작을 줄로 늘어놓은 견본(PNG)을 만들어요 (눈으로 보기)
문제가 있으면 끝 코드 1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CHAR = ROOT / "assets" / "er" / "render" / "char"
STEM_RX = re.compile(r"^(\d+)_(front|back)(?:_([a-z0-9]+))?$")
SLOTS = ("idle", "attack", "q", "w", "e", "r", "death")
# 크기가 크게 바뀌어도 되는 동작 (쓰러짐 · 나타나기)
SIZE_FREE = {"death"}
# 눈으로 보고 괜찮다고 확인한 것 (12-04): 앞부분이 같으면 문제로 안 쳐요
ALLOWED = {
    "1_front e 4": "재키 E 점프 → 착지 (웅크려서 작아짐)",
    "912_back idle: 발 위치": "박쥐는 날갯짓하며 떠 있어요",
    "912_front idle: 발 위치": "박쥐는 날갯짓하며 떠 있어요",
}


def frame_alpha(sheet: np.ndarray, piece: list[int]) -> np.ndarray:
    x, y, w, h = piece[:4]
    return sheet[y : y + h, x : x + w, 3]


def check_one(json_path: Path, problems: list[str], sheets_dir: Path | None) -> None:
    stem = json_path.stem
    data = json.loads(json_path.read_text(encoding="utf-8"))
    webp = json_path.with_suffix(".webp")
    if not webp.exists():
        problems.append(f"{stem}: 그림 파일이 없어요")
        return
    img = Image.open(webp).convert("RGBA")
    sheet = np.asarray(img)
    slots = data.get("slots", {})
    m = STEM_RX.match(stem)
    form = m.group(3) if m else None
    if "idle" not in slots:
        problems.append(f"{stem}: 서 있기 없음")
    if not form and "attack" not in slots:
        problems.append(f"{stem}: 공격 없음")
    rows = []
    for slot in SLOTS:
        pieces = slots.get(slot)
        if not pieces:
            continue
        areas = []
        bottoms = []
        tiles = []
        for i, p in enumerate(pieces):
            x, y, w, h = p[:4]
            if x < 0 or y < 0 or x + w > img.width or y + h > img.height:
                problems.append(f"{stem} {slot} {i}: 칸이 묶음 밖 ({x},{y},{w},{h})")
                continue
            a = frame_alpha(sheet, p)
            areas.append(int((a > 16).sum()))
            bottoms.append(p[5] + h)  # 발 기준점에서 그림 아래 끝까지
            tiles.append((img.crop((x, y, x + w, y + h)), p[4], p[5]))
        if not areas:
            continue
        med = float(np.median(areas))
        for i, a in enumerate(areas):
            if a == 0:
                problems.append(f"{stem} {slot} {i}: 빈 장")
            elif med > 0 and a < 0.25 * med and slot not in SIZE_FREE and not (slot == "w" and i < 3):
                problems.append(f"{stem} {slot} {i}: 거의 빈 장 ({a} / 가운데 {med:.0f})")
        if slot not in SIZE_FREE:
            for i in range(1, len(areas)):
                lo, hi = sorted((max(areas[i - 1], 1), max(areas[i], 1)))
                if hi / lo > 2.2 and not (slot == "w" and i < 4):
                    problems.append(f"{stem} {slot} {i}: 크기가 갑자기 바뀜 ({areas[i - 1]} → {areas[i]})")
        if slot == "idle" and bottoms:
            height = max(p[3] for p in pieces)
            if max(bottoms) - min(bottoms) > 0.15 * height:
                problems.append(f"{stem} idle: 발 위치가 튐 ({min(bottoms)} ~ {max(bottoms)}, 키 {height})")
        rows.append((slot, tiles))
    if sheets_dir is not None and rows:
        save_sheet(stem, rows, sheets_dir)


def save_sheet(stem: str, rows, out: Path) -> None:
    """동작마다 한 줄, 발 기준점을 맞춰 늘어놓은 견본 (배경 회색, 칸 크기는 그 묶음 그대로의 1/2)"""
    scale = 0.5
    cell_w = max(t.width for _, tiles in rows for t, _, _ in tiles)
    left = max(-dx for _, tiles in rows for _, dx, _ in tiles)
    top = max(-dy for _, tiles in rows for _, _, dy in tiles)
    below = max(dy + t.height for _, tiles in rows for t, _, dy in tiles)
    cell_h = top + below + 4
    cols = max(len(tiles) for _, tiles in rows)
    w = int((max(cell_w, left * 2) + 8) * cols * scale) + 60
    h = int(cell_h * len(rows) * scale) + 8
    canvas = Image.new("RGBA", (w, h), (196, 200, 206, 255))
    for r, (slot, tiles) in enumerate(rows):
        for c, (tile, dx, dy) in enumerate(tiles):
            t = tile.resize((max(1, int(tile.width * scale)), max(1, int(tile.height * scale))))
            ox = 60 + int(c * (max(cell_w, left * 2) + 8) * scale + (left + dx) * scale)
            oy = int(r * cell_h * scale + (top + dy) * scale)
            canvas.alpha_composite(t, (ox, oy))
    out.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out / f"{stem}.png")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--sheets", default="")
    args = ap.parse_args()
    only = {int(x) for x in args.only.split(",") if x.strip()}
    sheets = Path(args.sheets) if args.sheets else None
    problems: list[str] = []
    codes: dict[int, set[str]] = {}
    files = sorted(CHAR.glob("*.json"))
    for j in files:
        m = STEM_RX.match(j.stem)
        if not m:
            continue
        code = int(m.group(1))
        if only and code not in only:
            continue
        if not m.group(3):
            codes.setdefault(code, set()).add(m.group(2))
        check_one(j, problems, sheets)
    for code, views in sorted(codes.items()):
        if views != {"front", "back"}:
            problems.append(f"{code}: 앞 · 뒤 중 {', '.join(sorted({'front', 'back'} - views))} 없음")
    allowed = [p for p in problems if any(p.startswith(k) for k in ALLOWED)]
    problems = [p for p in problems if p not in allowed]
    print(f"검수: 번호 {len(codes)}개 · 파일 {len(files)}개 (확인해서 괜찮은 것 {len(allowed)}개 뺌)")
    for p in problems:
        print("  ✗ " + p)
    print("문제 없음" if not problems else f"문제 {len(problems)}개")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
