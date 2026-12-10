# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
루미 경계 모드 2단계 그림 (12-04 루미 최종 보스 연출): 905(안내 로봇 루미) 렌더 묶음에서
하늘색 화면 · 눈을 빨간색으로 바꾸고 몸을 조금 붉게 → 905_<방향>_alert.webp/.json (무기 모습 자리)

  python3 -I -B scripts/er-render/lumi_alert.py      (import_render.py 로 905 를 넣은 뒤)
게임: weapon-forms.ts 가 아니라 lumi-finale.ts 가 2단계에 들어갈 때 모습을 'alert' 로 바꿔요
"""

import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_render

ROOT = Path(__file__).resolve().parents[2]
CHAR = ROOT / "assets/er/render/char"
CODE = 905


def alert(img: Image.Image) -> Image.Image:
    rgba = np.asarray(img.convert("RGBA")).astype(np.float32) / 255
    rgb, a = rgba[..., :3], rgba[..., 3:]
    hsv = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).convert("HSV")).astype(np.float32)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    # 밝은 하늘색 (눈 · 불빛) → 빨강 (어두운 화면 판은 그대로)
    cyan = (h > 150) & (h < 215) & (s > 0.35) & (v > 0.5)
    out = rgb.copy()
    lum = rgb.max(axis=-1)
    out[cyan] = np.stack([lum[cyan], lum[cyan] * 0.18, lum[cyan] * 0.12], axis=-1)
    # 몸 전체를 조금 붉게 (경계)
    out[..., 0] = np.clip(out[..., 0] * 1.03 + 0.01, 0, 1)
    out[..., 1] *= 0.95
    out[..., 2] *= 0.94
    return Image.fromarray((np.concatenate([out, a], axis=-1) * 255).round().astype(np.uint8), "RGBA")


def main() -> None:
    for view in ("front", "back"):
        sheet, data = CHAR / f"{CODE}_{view}.webp", CHAR / f"{CODE}_{view}.json"
        if not sheet.exists() or not data.exists():
            raise SystemExit(f"{sheet.name} 가 없어요 — import_render.py 로 905 를 먼저 넣어요")
        alert(Image.open(sheet)).save(CHAR / f"{CODE}_{view}_alert.webp", "WEBP", quality=80, method=6)
        shutil.copyfile(data, CHAR / f"{CODE}_{view}_alert.json")
        print(f"{CODE}_{view}_alert.webp")
    import_render.write_manifest()


if __name__ == "__main__":
    main()
