# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""발이 발판에 붙어 있는지 크게 보기 (12-10 SG "전체적으로 살짝씩 발판에서 떨어져서 떠 있는 느낌")
내 쪽 · 상대 쪽 발 근처를 4배로 잘라 붙이고, 그림 맨 아래 픽셀 줄과 발판(밝은 타원) 가운데 줄을 재요.
실행: python3 -B scripts/browser-check/feet_check.py [ER번호 …]   (기본 1 6 11 18 30 69)
결과: /tmp/pwcheck/feet.png
"""
import asyncio
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle  # noqa: E402




async def main():
    codes = [int(a) for a in sys.argv[1:]] or [1, 6, 11, 18, 30, 69]
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        say("battle", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        x, y, w, h = await canvas_box(pg)
        await pg.evaluate("() => window.__bseoDebug.ui(false)")
        cells = []
        for code in codes:
            for player in (True, False):
                await pg.evaluate("([p, s]) => window.__bseoDebug.setSpecies(p, s)", [player, 1030 + code * 3])
            await pg.wait_for_timeout(1500)
            clip = {"x": x, "y": y, "width": w, "height": h}
            await pg.screenshot(path="/tmp/pwcheck/feet-a.png", clip=clip)
            for player in (True, False):
                await pg.evaluate("([p, v]) => window.__bseoDebug.show(p, v)", [player, False])
            await pg.wait_for_timeout(300)
            await pg.screenshot(path="/tmp/pwcheck/feet-b.png", clip=clip)
            for player in (True, False):
                await pg.evaluate("([p, v]) => window.__bseoDebug.show(p, v)", [player, True])
            im = Image.open("/tmp/pwcheck/feet-a.png").convert("RGB")
            bg = Image.open("/tmp/pwcheck/feet-b.png").convert("RGB")
            diff = np.abs(np.asarray(im, dtype=np.int16) - np.asarray(bg, dtype=np.int16)).sum(axis=2)
            sx = im.width / 1920  # 게임 세계 좌표는 1920 × 1080 (칸 × 6)
            for player in (True, False):
                pr = (await pg.evaluate("p => window.__bseoDebug.probe(p)", player))["world"]
                cx = pr["x"] * sx
                foot = pr["y"] * sx  # 그림 칸 아래 (기준점)
                x0, x1 = int(cx - 240 * sx), int(cx + 240 * sx)
                y0, y1 = int(pr["top"] * sx), min(im.height, int(foot + 72 * sx))
                d = diff[y0:y1, x0:x1]
                strong = np.nonzero((d > 90).any(axis=1))[0]
                weak = np.nonzero((d > 12).any(axis=1))[0]
                body_bottom = (y0 + strong.max()) / sx if len(strong) else None
                shade_bottom = (y0 + weak.max()) / sx if len(weak) else None
                box = (int(cx - 240 * sx), int(foot - 204 * sx), int(cx + 240 * sx), int(foot + 60 * sx))
                crop = im.crop(box).resize(((box[2] - box[0]) * 2, (box[3] - box[1]) * 2))
                dr = ImageDraw.Draw(crop)
                for yy, col in ((pr["y"] - 18, (255, 0, 0)), (body_bottom, (0, 255, 0))):
                    if yy is not None:
                        ly = (yy * sx - box[1]) * 2
                        dr.line([(0, ly), (crop.width, ly)], fill=col)
                dr.text((4, 4), f"{code} {'me' if player else 'foe'} anchor={pr['y'] - 3:.1f} body={body_bottom} shade={shade_bottom}", fill=(255, 255, 0))
                cells.append(crop)
                say(code, "me" if player else "foe", "anchor", round(pr["y"] - 18, 1), "body bottom", body_bottom and round(body_bottom, 2), "shadow bottom", shade_bottom and round(shade_bottom, 2), pr["frame"])
        await pg.evaluate("() => window.__bseoDebug.ui(true)")
        cw = max(c.width for c in cells)
        ch = max(c.height for c in cells)
        sheet = Image.new("RGB", (cw * 2, ch * ((len(cells) + 1) // 2)), (20, 20, 20))
        for i, c in enumerate(cells):
            sheet.paste(c, ((i % 2) * cw, (i // 2) * ch))
        sheet.save("/tmp/pwcheck/feet.png")
        say("saved", sheet.size)
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
