# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: render_er.py 결과 폴더 → SG 가 보는 견본 한 장 (자리 이름 · 동작 이름이 붙은 것).

    python3 -I -B scripts/er-render/make_preview.py <렌더 폴더> <나올 PNG> [--title 일레븐] [--font Galmuri11.ttf]

렌더 폴더 = PC 의 E:\\er-render\\<이름>\\render 를 그대로 가져온 것 (actions.txt · <view>/<자리>/NN.png · px_NN.png).
위: front · back 고해상도(자리마다 한 줄), 아래: 게임용 도트(3배로 키워서).
글꼴은 npm 갈무리(`npm pack galmuri`, /tmp/galmuri/package/dist)를 찾고, 없으면 기본 글꼴.
"""

import argparse
import glob
import json
import os

from PIL import Image, ImageDraw, ImageFont

SLOT_LABEL = {
    "idle": "서 있기",
    "attack": "기본 공격",
    "q": "Q",
    "w": "W",
    "e": "E",
    "r": "R",
    "death": "쓰러짐",
}
BG = (36, 40, 58, 255)
TEXT = (240, 228, 196, 255)
DIM = (150, 156, 180, 255)


def load_font(path, size):
    cands = [path] if path else []
    cands += sorted(glob.glob("/tmp/galmuri/package/dist/Galmuri11.ttf"))
    cands += sorted(glob.glob("/tmp/galmuri/**/Galmuri11*.ttf", recursive=True))
    for c in cands:
        if c and os.path.exists(c):
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def read_actions(folder):
    picks = []
    names = {}
    path = os.path.join(folder, "actions.txt")
    if not os.path.exists(path):
        return picks, names
    with open(path, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if cols[0] == "pick" and len(cols) >= 3:
                picks.append((cols[1], cols[2]))
                names[cols[1]] = cols[2]
    return picks, names


def frames(folder, prefix):
    files = sorted(
        p
        for p in glob.glob(os.path.join(folder, prefix + "[0-9][0-9].png"))
        if os.path.basename(p)[len(prefix) :][:2].isdigit()
    )
    return [Image.open(p).convert("RGBA") for p in files]


def sheet_frames(render, view, hi):
    """per-frame 파일이 없을 때: sheet_hi_<view>.png / sheet_<view>.png 를 frames.json 배치대로 잘라요."""
    layout_path = os.path.join(render, "frames.json")
    sheet_path = os.path.join(
        render, f"sheet_hi_{view}.png" if hi else f"sheet_{view}.png"
    )
    if not (os.path.exists(layout_path) and os.path.exists(sheet_path)):
        return {}
    with open(layout_path, encoding="utf-8") as f:
        layout = json.load(f)
    sheet = Image.open(sheet_path).convert("RGBA")
    cell = layout["size"] * (layout["scale"] if hi else 1)
    gap = layout["gap_hi"] if hi else layout["gap_px"]
    row_gap = layout["row_gap_hi"] if hi else layout["row_gap_px"]
    out = {}
    y = 0
    for row in layout["views"].get(view, []):
        out[row["slot"]] = [
            sheet.crop((i * (cell + gap), y, i * (cell + gap) + cell, y + cell))
            for i in range(row["count"])
        ]
        y += cell + row_gap
    return out


def row_image(images, gap, scale=1):
    if not images:
        return None
    if scale != 1:
        images = [
            im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            for im in images
        ]
    h = max(im.height for im in images)
    w = sum(im.width for im in images) + gap * (len(images) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x = 0
    for im in images:
        out.alpha_composite(im, (x, 0))
        x += im.width + gap
    return out


def crop_rows(rows):
    """모든 줄에서 비어 있는 위 · 아래를 같은 만큼 잘라요 (발 위치는 그대로)."""
    top, bottom = None, 0
    for r in rows:
        box = r.getbbox()
        if box:
            top = box[1] if top is None else min(top, box[1])
            bottom = max(bottom, box[3])
    if top is None:
        return rows
    top = max(0, top - 4)
    return [r.crop((0, top, r.width, min(r.height, bottom + 4))) for r in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render")
    ap.add_argument("out")
    ap.add_argument("--title", default="")
    ap.add_argument("--font", default="")
    ap.add_argument(
        "--hi-scale",
        type=float,
        default=0.5,
        help="고해상도 줄 크기 (0.5 = 384px → 192px)",
    )
    args = ap.parse_args()

    picks, _ = read_actions(args.render)
    views = [
        v
        for v in ("front", "back")
        if os.path.isdir(os.path.join(args.render, v))
        or os.path.exists(os.path.join(args.render, f"sheet_hi_{v}.png"))
    ]
    font = load_font(args.font, 12)
    big = load_font(args.font, 16)

    blocks = []  # (title, [(label, sub, image)])
    for view in views:
        rows = []
        from_sheet = sheet_frames(args.render, view, True)
        for slot, name in picks:
            folder = os.path.join(args.render, view, slot)
            hi = frames(folder, "") or from_sheet.get(slot, [])
            if not hi:
                continue
            if args.hi_scale != 1:
                hi = [
                    im.resize(
                        (int(im.width * args.hi_scale), int(im.height * args.hi_scale)),
                        Image.LANCZOS,
                    )
                    for im in hi
                ]
            rows.append((SLOT_LABEL.get(slot, slot), name, row_image(hi, 4)))
        if rows:
            imgs = crop_rows([r[2] for r in rows])
            label = (
                "front · 상대 자리 (앞모습)"
                if view == "front"
                else "back · 내 자리 (뒷모습)"
            )
            blocks.append(
                (label, [(a, b, im) for (a, b, _), im in zip(rows, imgs, strict=True)])
            )
    for view in views[:1]:
        rows = []
        from_sheet = sheet_frames(args.render, view, False)
        for slot, name in picks:
            px = frames(os.path.join(args.render, view, slot), "px_") or from_sheet.get(
                slot, []
            )
            if px:
                rows.append(
                    (SLOT_LABEL.get(slot, slot), name, row_image(px, 6, scale=3))
                )
        if rows:
            imgs = crop_rows([r[2] for r in rows])
            blocks.append(
                (
                    f"{view} · 게임용 도트 ({rows[0][2].height // 3}px 높이를 3배로)",
                    [(a, b, im) for (a, b, _), im in zip(rows, imgs, strict=True)],
                )
            )

    label_w = 120
    width = (
        16
        + label_w
        + max((im.width for _, rows in blocks for _, _, im in rows), default=200)
        + 16
    )
    height = 16 + (28 if args.title else 0)
    for _, rows in blocks:
        height += 26 + sum(im.height + 10 for _, _, im in rows)
    sheet = Image.new("RGBA", (width, height), BG)
    d = ImageDraw.Draw(sheet)
    y = 12
    if args.title:
        d.text((16, y), args.title, fill=TEXT, font=big)
        y += 28
    for title, rows in blocks:
        d.text((16, y), title, fill=TEXT, font=font)
        y += 22
        for label, name, im in rows:
            d.text((16, y + 2), label[:12], fill=TEXT, font=font)
            if name != label:
                d.text((16, y + 18), name[:16], fill=DIM, font=font)
                if len(name) > 16:
                    d.text((16, y + 32), name[16:32], fill=DIM, font=font)
            sheet.alpha_composite(im, (16 + label_w, y))
            y += im.height + 10
        y += 4
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    sheet.save(args.out)
    print(
        f"견본: {args.out} ({sheet.width}×{sheet.height}, 자리 {len(picks)}개, 보기 {len(views)}개)"
    )


if __name__ == "__main__":
    main()
