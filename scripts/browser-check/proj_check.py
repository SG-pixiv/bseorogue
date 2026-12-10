# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""투사체 확인 (12-10 SG "총알 · 화살 등 각 실험체별로 적용"): 내 실험체를 원거리 실험체로 바꾸고 기술을 써서
날아가는 중간을 느리게(0.15배) 찍어요.
실행: python3 -B scripts/browser-check/proj_check.py [ER번호 …]   (기본 26 권총 · 31 활 · 54 석궁 · 19 카드 · 43 수류탄 · 42 아르카나 · 25 저격총)
결과: /tmp/pwcheck/proj-sheet.png
"""
import asyncio
import os
import sys

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, click, say, state, targets, to_battle  # noqa: E402


async def wait_mode(pg, mode, tries=60):
    for _ in range(tries):
        if (await state(pg))["mode"] == mode:
            return True
        await pg.mouse.click(420, 260)
        await pg.wait_for_timeout(500)
    return False


async def main():
    codes = [int(a) for a in sys.argv[1:]] or [26, 31, 54, 19, 43, 42, 25]
    rows = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle", await to_battle(pg))
        x, y, w, h = await canvas_box(pg)
        clip = {"x": x, "y": y, "width": w, "height": h}
        for code in codes:
            if not await wait_mode(pg, "COMMAND"):
                say("no command for", code)
                break
            await pg.evaluate("([p, s]) => window.__bseoDebug.setSpecies(p, s)", [True, 1030 + code * 3])
            await pg.wait_for_timeout(1200)
            await click(pg, "command:0", 1000)
            labels = [t["label"] for t in await targets(pg)]
            move = next((lb for lb in labels if lb.startswith("move:")), None)
            if not move:
                say("no move", code, labels[:6])
                continue
            await pg.evaluate("() => window.__bseoDebug.slow(0.15)")
            await click(pg, move, 100)
            row = []
            for i in range(8):
                path = f"/tmp/pwcheck/proj-{code}-{i}.png"
                await pg.screenshot(path=path, clip=clip)
                row.append(Image.open(path).convert("RGB").resize((640, 360)))
                await pg.wait_for_timeout(350)
            await pg.evaluate("() => window.__bseoDebug.slow(1)")
            rows.append((code, row))
            say("shot", code)
        cols = 8
        sheet = Image.new("RGB", (640 * cols, 378 * len(rows)), (0, 0, 0))
        for r, (code, row) in enumerate(rows):
            for c, im in enumerate(row):
                sheet.paste(im, (c * 640, r * 378 + 18))
            ImageDraw.Draw(sheet).text((4, r * 378 + 3), str(code), fill=(255, 220, 80))
        sheet.save("/tmp/pwcheck/proj-sheet.png")
        say("errors", [e for e in errs if "decode audio" not in e][:6])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
