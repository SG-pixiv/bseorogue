# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""하이퍼루프 등장 · 퇴장 · 쓰러짐(흐려짐) · 가만히 서 있기 · 발밑 그림자 확인 (12-10 SG 요청)
실행: python3 -B scripts/browser-check/entry_check.py
결과: /tmp/pwcheck/entry-sheet.png (등장 · 퇴장 · 쓰러짐 순서 장면), idle 이 안 움직이는지(같은 프레임) 출력
"""
import asyncio
import os
import sys

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle  # noqa: E402


async def burst(pg, clip, label, n, gap):
    frames = []
    for i in range(n):
        path = f"/tmp/pwcheck/entry-{label}-{i:02d}.png"
        await pg.screenshot(path=path, clip=clip)
        frames.append((f"{label} {i * gap}ms", Image.open(path).convert("RGB")))
        await pg.wait_for_timeout(gap)
    return frames


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        x, y, w, h = await canvas_box(pg)
        clip = {"x": x, "y": y, "width": w, "height": h}
        await pg.evaluate("() => window.__bseoDebug.ui(false)")
        # 가만히 서 있기: 1초 사이 프레임 이름이 같은지
        f1 = [await pg.evaluate("p => window.__bseoDebug.probe(p)", pl) for pl in (True, False)]
        await pg.wait_for_timeout(1000)
        f2 = [await pg.evaluate("p => window.__bseoDebug.probe(p)", pl) for pl in (True, False)]
        say("idle frames", [(a["anim"], a["world"]["frame"], b2["world"]["frame"]) for a, b2 in zip(f1, f2)])
        frames = []
        # 화면 찍기가 한 장에 0.3 ~ 1초라 연출을 10배 느리게
        await pg.evaluate("() => window.__bseoDebug.slow(0.1)")
        for player in (False, True):
            side = "me" if player else "foe"
            await pg.evaluate("p => window.__bseoDebug.arrive(p, true)", player)
            frames += await burst(pg, clip, f"{side}-out", 5, 700)
            await pg.wait_for_timeout(3000)
            await pg.evaluate("p => window.__bseoDebug.arrive(p)", player)
            frames += await burst(pg, clip, f"{side}-in", 6, 700)
            await pg.wait_for_timeout(4000)
        await pg.evaluate("() => window.__bseoDebug.faint(true)")
        frames += await burst(pg, clip, "faint", 10, 1500)
        await pg.evaluate("() => window.__bseoDebug.slow(1)")
        cols = 5
        cw, ch = 512, 288
        sheet = Image.new("RGB", (cw * cols, (ch + 18) * ((len(frames) + cols - 1) // cols)), (0, 0, 0))
        for i, (lab, im) in enumerate(frames):
            cell = im.resize((cw, ch))
            px, py = (i % cols) * cw, (i // cols) * (ch + 18)
            sheet.paste(cell, (px, py + 18))
            ImageDraw.Draw(sheet).text((px + 4, py + 3), lab, fill=(255, 220, 80))
        sheet.save("/tmp/pwcheck/entry-sheet.png")
        await pg.evaluate("() => window.__bseoDebug.ui(true)")
        say("errors", [e for e in errs if "decode audio" not in e][:8])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
