# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: render_er.py 결과 폴더 → SG 가 보는 견본 한 장 (자리 이름 · 동작 이름이 붙은 것).

    python3 -I -B scripts/er-render/make_preview.py <렌더 폴더> <나올 PNG> [--title 일레븐] [--font Galmuri11.ttf]

렌더 폴더 = PC 의 E:\\er-render\\<이름>\\render 를 그대로 가져온 것. 필요한 파일은
actions.txt · frames.json · sheet_front.png · sheet_back.png · still_front.png · still_back.png 뿐이에요
(칸 파일 <view>/<자리>/NN.png 가 있으면 그것을 써요).
위: 선명도 확인(서 있기 첫 장 원래 크기), 아래: front · back 동작 줄(줄인 칸), 도트 판이 있으면 그것도.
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
VIEW_LABEL = {"front": "front · 상대 자리 (앞모습)", "back": "back · 내 자리 (뒷모습)"}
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


def read_picks(folder):
    picks = []
    path = os.path.join(folder, "actions.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                cols = line.rstrip("\n").split("\t")
                if cols[0] == "pick" and len(cols) >= 3:
                    picks.append((cols[1], cols[2]))
    return picks


def read_layout(folder):
    path = os.path.join(folder, "frames.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cut_sheet(folder, layout, view, pixel=False):
    """sheet_<view>.png (또는 sheet_px_<view>.png) 를 frames.json 배치대로 칸으로 나눠요."""
    name = f"sheet_px_{view}.png" if pixel else f"sheet_{view}.png"
    path = os.path.join(folder, name)
    cell = layout.get("pixel_cell" if pixel else "cell") or 0
    if not (cell and os.path.exists(path)):
        return {}
    gap = layout["gap_px"] if pixel else layout["gap"]
    row_gap = layout["row_gap_px"] if pixel else layout["row_gap"]
    sheet = Image.open(path).convert("RGBA")
    out = {}
    y = 0
    for row in layout["views"].get(view, []):
        out[row["slot"]] = [
            sheet.crop((i * (cell + gap), y, i * (cell + gap) + cell, y + cell))
            for i in range(row["count"])
        ]
        y += cell + row_gap
    return out


def frame_files(folder, view, slot, prefix, cell):
    files = sorted(
        glob.glob(os.path.join(folder, view, slot, prefix + "[0-9][0-9].png"))
    )
    files = [p for p in files if os.path.basename(p)[len(prefix) :][:2].isdigit()]
    ims = [Image.open(p).convert("RGBA") for p in files]
    if cell and ims and ims[0].width != cell:
        ims = [im.resize((cell, cell), Image.LANCZOS) for im in ims]
    return ims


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
    args = ap.parse_args()

    picks = read_picks(args.render)
    layout = read_layout(args.render) or {"cell": 256, "views": {}}
    cell = layout.get("cell", 256)
    views = [
        v
        for v in ("front", "back")
        if os.path.isdir(os.path.join(args.render, v))
        or os.path.exists(os.path.join(args.render, f"sheet_{v}.png"))
    ]
    font = load_font(args.font, 12)
    big = load_font(args.font, 16)

    blocks = []  # (title, [(label, sub, image)])
    stills = []
    for view in views:
        p = os.path.join(args.render, f"still_{view}.png")
        if os.path.exists(p):
            im = Image.open(p).convert("RGBA")
            box = im.getbbox()
            if box:
                im = im.crop(
                    (
                        max(0, box[0] - 8),
                        max(0, box[1] - 8),
                        min(im.width, box[2] + 8),
                        min(im.height, box[3] + 8),
                    )
                )
            stills.append((view, im))
    if stills:
        row = row_image([im for _, im in stills], 24)
        size = layout.get("size", stills[0][1].height)
        blocks.append(
            (f"선명도 확인: 서 있기 첫 장, 원래 크기 (한 장 {size}px)", [("", "", row)])
        )

    for view in views:
        from_sheet = cut_sheet(args.render, layout, view)
        rows = []
        for slot, name in picks:
            ims = frame_files(args.render, view, slot, "", cell) or from_sheet.get(
                slot, []
            )
            if ims:
                rows.append((SLOT_LABEL.get(slot, slot), name, row_image(ims, 4)))
        if rows:
            imgs = crop_rows([r[2] for r in rows])
            title = VIEW_LABEL.get(view, view) + f" · 칸 {cell}px 로 줄임"
            blocks.append(
                (title, [(a, b, im) for (a, b, _), im in zip(rows, imgs, strict=True)])
            )

    if layout.get("pixel_cell"):
        for view in views[:1]:
            from_sheet = cut_sheet(args.render, layout, view, pixel=True)
            rows = []
            for slot, name in picks:
                ims = frame_files(args.render, view, slot, "px_", 0) or from_sheet.get(
                    slot, []
                )
                if ims:
                    rows.append(
                        (SLOT_LABEL.get(slot, slot), name, row_image(ims, 6, scale=3))
                    )
            if rows:
                imgs = crop_rows([r[2] for r in rows])
                title = f"{view} · 도트 판 ({layout['pixel_cell']}px, 3배)"
                blocks.append(
                    (
                        title,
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
            if label:
                d.text((16, y + 2), label[:12], fill=TEXT, font=font)
            if name and name != label:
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
