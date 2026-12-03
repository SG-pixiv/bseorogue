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
  battle.json 에 해 방향 · 두 사람 자리의 볕 비율이 있으면: 해가 들면 실루엣 그림자를 해 반대쪽 땅에 눕히고,
  그늘이면 실험체를 살짝 어둡고 푸르게 (맵 그림 속 건물 그림자와 맞게).
"""
import argparse
import json
import math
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


class Cam:
    """render_battle.py 의 카메라 (yaw · pitch · 가로 화각 · shift) 로 월드 → 화면"""

    def __init__(self, info: dict, im: dict):
        cam = im["camera"]
        a, p = math.radians(cam["yaw"]), math.radians(info["pitch"])
        self.fwd = np.array([-math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), -math.sin(p)])
        self.right = np.array([math.cos(a), math.sin(a), 0.0])
        self.up = np.cross(self.right, self.fwd)
        self.w, self.h = info["size"]
        self.f = (self.w / 2) / math.tan(math.radians(info["fov"]) / 2)
        self.loc = np.array(cam["location"])
        self.sx, self.sy = cam["shift"]

    def project(self, pt) -> np.ndarray:
        d = np.asarray(pt, dtype=float) - self.loc
        z = d @ self.fwd
        return np.array(
            [self.w / 2 + self.f * (d @ self.right) / z - self.sx * self.w,
             self.h / 2 - self.f * (d @ self.up) / z + self.sy * self.w]
        )


def cast_shadow(canvas: Image.Image, img: Image.Image, anchor, foot_world, ppm: float, cam: Cam, sun_dir, strength):
    """햇빛 그림자: 실험체 실루엣을 해 반대쪽 땅에 눕혀요 (그림 점 (옆 x m, 높이 h m) → 땅 발 + 옆 x + 해 방향 × h).
    땅에서 2m 남짓이라 아핀(3점)으로 충분해요. 길이 = 키 × 해의 수평 / 수직"""
    if strength <= 0.02 or sun_dir[2] >= -0.05:
        return
    foot = np.asarray(foot_world, dtype=float)
    lean = np.array([sun_dir[0] / -sun_dir[2], sun_dir[1] / -sun_dir[2], 0.0])
    p0 = cam.project(foot)
    pr = cam.project(foot + cam.right)
    pu = cam.project(foot + lean)
    # 그림 픽셀 (u, v) → 화면: p0 + A @ ((u, v) - anchor)
    a = np.column_stack([(pr - p0) / ppm, -(pu - p0) / ppm])
    inv = np.linalg.inv(a)
    ax, ay = anchor
    data = (
        inv[0, 0], inv[0, 1], ax - inv[0] @ p0,
        inv[1, 0], inv[1, 1], ay - inv[1] @ p0,
    )
    mask = img.getchannel("A").transform(canvas.size, Image.Transform.AFFINE, data, Image.Resampling.BILINEAR)
    mask = mask.filter(ImageFilter.GaussianBlur(max(1.5, ppm * 0.025)))
    mask = mask.point(lambda v: round(v * strength))
    shade = Image.new("RGBA", canvas.size, (12, 14, 24, 0))
    shade.putalpha(mask)
    canvas.alpha_composite(shade)


def place_render(canvas: Image.Image, path: Path, foot, height_px: float, view: str,
                 cam: Cam | None = None, foot_world=None, human=1.7, sun_dir=None, sun=1.0, flip=False):
    """원본 렌더를 키(height_px)에 맞춰 줄이고, 발 기준점을 foot 에.
    발밑 접지 그림자(게임과 같은 크기, 부드럽게) + 햇빛 그림자(해가 들면) + 그늘이면 살짝 어둡게"""
    img = Image.open(path).convert("RGBA")
    if flip:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    ax, ay, fw = foot_of(img)
    s = height_px / RENDER_UNIT
    img = img.convert("RGBa").resize((round(img.width * s), round(img.height * s)), Image.Resampling.LANCZOS)
    img = img.convert("RGBA")
    ax, ay = ax * s, ay * s
    fx, fy = foot
    if cam is not None and sun_dir is not None:
        cast_shadow(canvas, img, (ax, ay), foot_world, height_px / human, cam, sun_dir, 0.5 * sun)
    unit = height_px / VIEW_H[view]  # 게임 1칸 = 몇 px
    sw = min(64, max(20, fw * s / unit + 10)) * unit
    sh = 7 * unit
    pad = round(sh * 2)
    layer = Image.new("RGBA", (round(sw) + pad * 2, round(sh) + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((pad, pad, pad + sw, pad + sh), fill=(10, 10, 16, 80))
    d.ellipse((pad + sw * 0.25, pad + sh * 0.22, pad + sw * 0.75, pad + sh * 0.78), fill=(10, 10, 16, 120))
    layer = layer.filter(ImageFilter.GaussianBlur(max(1.0, sh * 0.35)))
    canvas.alpha_composite(layer, (round(fx - sw / 2 - pad), round(fy - sh / 2 - pad)))
    if sun < 0.5:  # 그늘: 해가 안 드는 만큼 어둡고 살짝 푸르게
        k = 0.8 + 0.3 * sun
        r, g, b, a = img.split()
        r = r.point(lambda v: round(v * k * 0.97))
        g = g.point(lambda v: round(v * k * 0.99))
        b = b.point(lambda v: round(min(255, v * k * 1.04)))
        img = Image.merge("RGBA", (r, g, b, a))
    canvas.alpha_composite(img, (round(fx - ax), round(fy - ay)))


def depth_meters(path: Path, size) -> np.ndarray:
    """render_battle.py 깊이 그림 (Standard 보기 변환 = sRGB 로 저장된 거리 ÷ 250) → 미터"""
    with Image.open(path) as im:
        if im.size != tuple(size):
            im = im.resize(size, Image.Resampling.BILINEAR)
        a = np.asarray(im).astype(np.float32)
    a = a / (65535.0 if a.max() > 255 else 255.0)
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return lin * 250.0


def distance_blur(bg: Image.Image, dist: np.ndarray, near: float, far: float, max_sigma: float,
                  haze=(0.74, 0.81, 0.9), haze_near=18.0, haze_far=220.0, haze_max=0.38) -> Image.Image:
    """멀수록 흐리게 (SG 12-03 10:15 "멀어질수록 흐릿하게"): 거리 near → far 에서 흐림 0 → max_sigma px.
    흐림 단계 몇 장을 미리 만들어 픽셀마다 거리로 섞어요. 아주 먼 곳은 하늘빛으로 살짝 뿌옇게 (공기 원근)"""
    t = np.clip((dist - near) / max(far - near, 1e-3), 0, 1) ** 0.8
    sig = t * max_sigma
    levels = [0.0, max_sigma * 0.25, max_sigma * 0.5, max_sigma * 0.75, max_sigma]
    rgb = bg.convert("RGB")
    stack = [np.asarray(rgb if s == 0 else rgb.filter(ImageFilter.GaussianBlur(s))).astype(np.float32) for s in levels]
    pos = sig / max(max_sigma, 1e-6) * (len(levels) - 1)
    lo = np.clip(np.floor(pos).astype(int), 0, len(levels) - 2)
    frac = (pos - lo)[..., None]
    out = np.zeros_like(stack[0])
    for i in range(len(levels) - 1):
        m = (lo == i)[..., None]
        out += m * (stack[i] * (1 - frac) + stack[i + 1] * frac)
    h = (np.clip((dist - haze_near) / (haze_far - haze_near), 0, 1) ** 1.3 * haze_max)[..., None]
    out = out * (1 - h) + np.array(haze, dtype=np.float32) * 255 * h
    res = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    return res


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
    ap.add_argument("--flip", action="store_true", help="좌우 뒤집기 (12-03 전 렌더는 서로 반대쪽을 봐요)")
    ap.add_argument("--blur", type=float, default=5.0, help="가장 먼 곳 흐림 (px, 1080p)")
    ap.add_argument("--no-blur", action="store_true")
    ap.add_argument("--render-dirs", default="", help="이름=폴더 (원본 렌더 폴더를 따로: jackie=E:/er-render/preview-1203/jackie)")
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
        depth = im.get("depth")
        if depth and (args.battle / depth).exists() and not args.no_blur:
            cam0 = np.array(im["camera"]["location"])
            e_dist = float(np.linalg.norm(np.array(im["enemy_world"]) - cam0))
            canvas = distance_blur(canvas, depth_meters(args.battle / depth, (w, h)),
                                   near=e_dist + 3.0, far=e_dist + 40.0, max_sigma=args.blur)
        # 발판이 있으면 포켓몬처럼 게임 그림 크기 그대로 (발판 크기를 그 키에 맞춰 놨어요)
        game = args.game_size or im.get("platform")
        ph = info.get("player_h_game", 540) if game else im["player_h"]
        eh = info.get("enemy_h", 480) if game else im["enemy_h"]
        # 먼 쪽(적)을 먼저, 가까운 쪽(플레이어)을 나중에
        if args.renders:
            fr = f"{args.frame:02d}.png"
            dirs = dict(x.split("=", 1) for x in args.render_dirs.split(",") if "=" in x)

            def render_png(who: str, view: str) -> Path:
                base = Path(dirs[who]) if who in dirs else args.renders / who / "render"
                return base / view / "idle" / fr
            cam = Cam(info, im) if "yaw" in im.get("camera", {}) else None
            sun_dir = info.get("sun_dir")
            human = info.get("human", 1.7)
            place_render(canvas, render_png(enemy, "front"), im["enemy_px"], eh, "front",
                         cam, im["enemy_world"], human, sun_dir, im.get("enemy_sun", 1.0), args.flip)
            place_render(canvas, render_png(player, "back"), im["player_px"], ph, "back",
                         cam, im["player_world"], human, sun_dir, im.get("player_sun", 1.0), args.flip)
        else:
            place(canvas, load_piece(args.chars, enemy, "front", "idle", args.frame), im["enemy_px"], eh, "front")
            place(canvas, load_piece(args.chars, player, "back", "idle", args.frame), im["player_px"], ph, "back")
        out = args.out / (Path(name).stem + ".jpg")
        canvas.convert("RGB").save(out, quality=90)
        print(f"{out.name}: 플레이어 {player} · 적 {enemy}, 키 {ph:.0f} · {eh:.0f}px")


if __name__ == "__main__":
    main()
