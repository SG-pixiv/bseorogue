# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 전투 배경 + 실험체 렌더 합쳐 보기 (미리 보기, 게임엔 안 들어가요)
  python compose_battle.py <render_battle.py 결과 폴더> <실험체 그림 폴더(assets/er/render/char)> <나올 폴더>
      [--pair Alley_000.png=1:2 ...] [--game-size] [--frame 0] [--renders <E:\\er-render>]

- render_battle.py 의 battle.json 에 그림마다 두 발 화면 위치 · 키(px)가 있어요. 그 자리에 발(그림 칸의 발 기준점)을 맞춰요.
- 크기: 실험체 그림은 서 있는 키가 앞 80칸 · 뒤 90칸 (k 배 픽셀) 이라, 키(px) ÷ (칸 × k) 배로 늘려요.
  --game-size 면 지금 게임 크기 그대로 (적 480px · 플레이어 540px), 아니면 원근대로 (가까운 플레이어가 더 커요).
- --pair <그림>=<플레이어 ER번호>:<적 ER번호> (없으면 차례로 돌려 써요). 플레이어는 뒷모습, 적은 앞모습 idle 첫 장.
- --renders <E:\\er-render> 면 게임 묶음(k=3) 대신 원본 렌더(1024px, 키 ≈ 569px)를 써서 더 선명하게
  (--pair 에 ER번호 대신 폴더 이름: Alley_000.png=jackie:aya). 발밑 그림자는 부드럽게 (가운데 진하고 가장자리 흐리게).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

VIEW_H = {"front": 80, "back": 90}
DEFAULT_PAIRS = [(1, 2), (7, 11), (3, 4), (23, 16), (20, 9), (13, 12)]


def load_piece(char_dir: Path, code: int, view: str, slot: str, frame: int):
    data = json.loads((char_dir / f"{code}_{view}.json").read_text(encoding="utf-8"))
    pieces = data["slots"][slot]
    x, y, w, h, dx, dy = pieces[frame % len(pieces)]
    with Image.open(char_dir / f"{code}_{view}.webp") as atlas:
        img = atlas.convert("RGBA").crop((x, y, x + w, y + h))
    return img, dx, dy, float(data["k"])


RENDER_UNIT = 1024 / 1.8  # render_er.py: 한 장에 키의 1.8배
SOLID = 8


def foot_of(img: Image.Image):
    """원본 렌더의 발 기준점 (pack_render.anchor_of 와 같게): 발 가운데 x, 발바닥 y, 발 폭"""
    a = np.asarray(img.getchannel("A"))
    ys, xs = np.nonzero(a > SOLID)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    top = y1 - max(1, round((y1 - y0) * 0.15))
    _, fx = np.nonzero(a[top:y1] > SOLID)
    left, right = int(fx.min()), int(fx.max()) + 1
    return (left + right) / 2, float(y1), float(right - left)


def place_render(canvas: Image.Image, path: Path, foot, height_px: float, view: str):
    """원본 렌더를 키(height_px)에 맞춰 줄이고, 발 기준점을 foot 에. 그림자는 게임과 같은 크기(칸)로 부드럽게"""
    img = Image.open(path).convert("RGBA")
    ax, ay, fw = foot_of(img)
    s = height_px / RENDER_UNIT
    img = img.convert("RGBa").resize((round(img.width * s), round(img.height * s)), Image.Resampling.LANCZOS)
    img = img.convert("RGBA")
    unit = height_px / VIEW_H[view]  # 게임 1칸 = 몇 px
    sw = min(64, max(20, fw / RENDER_UNIT * VIEW_H[view] + 10)) * unit
    sh = 7 * unit
    fx, fy = foot
    pad = round(sh * 2)
    layer = Image.new("RGBA", (round(sw) + pad * 2, round(sh) + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((pad, pad, pad + sw, pad + sh), fill=(10, 10, 16, 105))
    d.ellipse((pad + sw * 0.25, pad + sh * 0.22, pad + sw * 0.75, pad + sh * 0.78), fill=(10, 10, 16, 150))
    layer = layer.filter(ImageFilter.GaussianBlur(max(1.0, sh * 0.35)))
    canvas.alpha_composite(layer, (round(fx - sw / 2 - pad), round(fy - sh / 2 - pad)))
    canvas.alpha_composite(img, (round(fx - ax * s), round(fy - ay * s)))


def place(canvas: Image.Image, piece, foot, height_px: float, view: str):
    img, dx, dy, k = piece
    s = height_px / (VIEW_H[view] * k)
    w, h = max(1, round(img.width * s)), max(1, round(img.height * s))
    img = img.resize((w, h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(img, (round(foot[0] + dx * s), round(foot[1] + dy * s)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("battle", type=Path)
    ap.add_argument("chars", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pair", action="append", default=[])
    ap.add_argument("--game-size", action="store_true")
    ap.add_argument("--frame", type=int, default=0)
    ap.add_argument("--renders", type=Path)
    args = ap.parse_args()
    info = json.loads((args.battle / "battle.json").read_text(encoding="utf-8"))
    w, h = info["size"]
    pairs, pairs_raw = {}, {}
    for p in args.pair:
        name, codes = p.split("=")
        a, b = codes.split(":")
        pairs_raw[name] = (a, b)
        if a.isdigit() and b.isdigit():
            pairs[name] = (int(a), int(b))
    args.out.mkdir(parents=True, exist_ok=True)
    for i, (name, im) in enumerate(sorted(info["images"].items())):
        bg_path = args.battle / name
        if not bg_path.exists():
            continue
        if args.renders:
            player, enemy = pairs_raw.get(name, ("jackie", "aya"))
        else:
            player, enemy = pairs.get(name, DEFAULT_PAIRS[i % len(DEFAULT_PAIRS)])
        with Image.open(bg_path) as bg:
            canvas = bg.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
        ph = info.get("player_h_game", 540) if args.game_size else im["player_h"]
        eh = info.get("enemy_h", 480) if args.game_size else im["enemy_h"]
        # 먼 쪽(적)을 먼저, 가까운 쪽(플레이어)을 나중에
        if args.renders:
            fr = f"{args.frame:02d}.png"
            place_render(canvas, args.renders / enemy / "render" / "front" / "idle" / fr, im["enemy_px"], eh, "front")
            place_render(canvas, args.renders / player / "render" / "back" / "idle" / fr, im["player_px"], ph, "back")
        else:
            place(canvas, load_piece(args.chars, enemy, "front", "idle", args.frame), im["enemy_px"], eh, "front")
            place(canvas, load_piece(args.chars, player, "back", "idle", args.frame), im["player_px"], ph, "back")
        out = args.out / (Path(name).stem + ".jpg")
        canvas.convert("RGB").save(out, quality=90)
        print(f"{out.name}: 플레이어 {player} · 적 {enemy}, 키 {ph:.0f} · {eh:.0f}px")


if __name__ == "__main__":
    main()
