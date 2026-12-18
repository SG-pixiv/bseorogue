# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""고르기 화면 한 장(얼굴 쪽) · 투사체 그림 넣기 (12-10 SG "실험체 선택창에서 얼굴이 안 보여")

  python3 -I -B scripts/er-render/import_pick.py <pack-pick 푼 폴더>

- pick/<번호>_<이름>.png (render_er.py --views pick --still-only, 1024~px, 투명) → 전투 앞모습(front) 서 있기와 같은 배율
  (칸 1 = 3px, 키 70칸)로 줄이고 발밑 그림자를 깔아 assets/er/render/char/<번호>_pick_still.webp
- 발 기준점은 pack_render.anchor_of (전투 그림과 같은 규칙)
- 목록 src/data/bseorogue/pick-manifest.ts: 번호 → [dx, dy, w, h] (render-manifest 의 still 과 같은 뜻)
- 12-10 SG "설정에 화질 · 선명하게": 같은 그림을 칸 1 = 6px 로도 → assets/er/render/char-hd/<번호>_pick_still.webp
  (목록 BSEO_PICK_STILL_HD: [dx, dy, w, h, k], 설정 '그림 화질' 높음일 때)
- props/*.png (render_prop.py) → assets/er/render/props/<이름>.webp + 길이(m) (지금은 넣기만, 쓸지는 projectile.ts 에서)
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack_render import RENDER_UNIT, anchor_of, frame_scale, shrink, solid_bbox, with_shadow  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "er" / "render" / "char"
OUT_HD = ROOT / "assets" / "er" / "render" / "char-hd"
PROPS = ROOT / "assets" / "er" / "render" / "props"
MANIFEST = ROOT / "src" / "data" / "bseorogue" / "pick-manifest.ts"
K = 3.0
K_HD = 8.0  # 12-18 SG "선택창 캐릭터 이미지 화질을 좀더 좋게 통일": 고르기 그림은 칸 1 = 8px (늘 이 그림, 1440p 에서도 또렷)
PICK_H = 70  # 칸 (전투 앞모습과 같은 키)
QUALITY = 82


def import_pick(src: Path, k: float = K, out: Path = OUT) -> dict[int, list[int]]:
    entries: dict[int, list[int]] = {}
    out.mkdir(parents=True, exist_ok=True)
    for png in sorted((src / "pick").glob("*.png")):
        code = int(png.stem.split("_")[0])
        img = Image.open(png).convert("RGBA")
        if solid_bbox(np.asarray(img.getchannel("A"))) is None:
            print(f"{png.name}: 빈 그림, 건너뜀")
            continue
        # 화면을 넓힌 실험체(샬럿 후광, er_glb.FRAME_IGNORE)는 그만큼 크게 (파일 이름 <번호>_<이름>.png)
        scale = k * PICK_H / RENDER_UNIT * frame_scale(png.stem.split("_", 1)[1] if "_" in png.stem else "")
        ax, ay, foot_w = anchor_of(img)
        ax, ay = ax * scale, ay * scale
        shadow_w = min(64, max(20, foot_w * scale / k + 10)) * k
        im = with_shadow(shrink(img, scale), ax, ay, shadow_w, k)
        x0, y0, x1, y1 = solid_bbox(np.asarray(im.getchannel("A")))
        x0, y0 = max(0, x0 - 1), max(0, y0 - 1)
        x1, y1 = min(im.width, x1 + 1), min(im.height, y1 + 1)
        piece = im.crop((x0, y0, x1, y1))
        piece.save(out / f"{code}_pick_still.webp", "WEBP", quality=QUALITY, method=6)
        entries[code] = [round(x0 - ax), round(y0 - ay), piece.width, piece.height]
        if k != K:
            entries[code].append(int(k) if k == int(k) else k)
        yaw = ""
        txt = png.with_suffix(".txt")
        if txt.exists():
            yaw = next((ln.split("\t")[1] for ln in txt.read_text(encoding="utf-8").splitlines() if ln.startswith("pick-yaw\t")), "")
        print(f"{code} k={k:g}: {piece.width}x{piece.height} yaw {yaw}")
    return entries


def import_props(src: Path) -> list[str]:
    PROPS.mkdir(parents=True, exist_ok=True)
    names = []
    for png in sorted((src / "props").glob("*.png")):
        img = Image.open(png).convert("RGBA")
        box = solid_bbox(np.asarray(img.getchannel("A")))
        if box is None:
            continue
        img.crop(box).save(PROPS / f"{png.stem}.webp", "WEBP", quality=QUALITY, method=6)
        names.append(png.stem)
    return names


def write_manifest(entries: dict[int, list[int]], hd: dict[int, list[int]]) -> None:
    lines = [
        "/*",
        " * SPDX-FileCopyrightText: 2026 SG",
        " * SPDX-License-Identifier: AGPL-3.0-only",
        " */",
        "",
        "// 자동 생성: scripts/er-render/import_pick.py — 손으로 고치지 않아요",
        "",
        "/**",
        " * ER 번호 → 고르기 화면 한 장(얼굴 쪽에서 찍은 서 있기, <번호>_pick_still.webp) [dx, dy, w, h].",
        " * 뜻은 render-manifest 의 still 과 같아요 (칸 1 = BSEO_RENDER_K 픽셀, dx · dy = 발 기준점에서 그림 왼쪽 위까지)",
        " */",
        "export const BSEO_PICK_STILL: Readonly<Record<number, readonly [number, number, number, number]>> = {",
    ]
    lines += [f"  {code}: [{', '.join(str(n) for n in entries[code])}]," for code in sorted(entries)]
    lines.append("};")
    lines += [
        "",
        "/** 선명한 그림(설정 '그림 화질' 높음): assets/er/render/char-hd/<번호>_pick_still.webp [dx, dy, w, h, k] */",
        "export const BSEO_PICK_STILL_HD: Readonly<Record<number, readonly [number, number, number, number, number]>> = {",
    ]
    lines += [f"  {code}: [{', '.join(str(n) for n in hd[code])}]," for code in sorted(hd)]
    lines.append("};")
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    src = Path(sys.argv[1])
    old: dict[str, dict[int, list[int]]] = {"BSEO_PICK_STILL": {}, "BSEO_PICK_STILL_HD": {}}
    section = None
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("export const "):
                section = line.split()[2].rstrip(":")
            elif section in old and line[:1].isdigit() and ": [" in line:
                code, rest = line.split(": [", 1)
                old[section][int(code)] = json.loads("[" + rest.rstrip(","))
    entries = {**old["BSEO_PICK_STILL"], **import_pick(src)}
    hd = {**old["BSEO_PICK_STILL_HD"], **import_pick(src, K_HD, OUT_HD)}
    write_manifest(entries, hd)
    props = import_props(src) if (src / "props").is_dir() else []
    print(f"고르기 그림 {len(entries)}명 (선명 {len(hd)}명) · 투사체 그림 {len(props)}개")


if __name__ == "__main__":
    main()
