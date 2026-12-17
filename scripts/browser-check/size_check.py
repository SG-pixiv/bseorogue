# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""12-11 실험체 크기 확인 (브라우저 자동 진행): 내 자리 · 상대 자리 실험체를 바꿔 가며 전투 화면을 찍어요

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기)
실행: python3 -B scripts/browser-check/size_check.py
결과: /tmp/pwcheck/size-<내 번호>-<상대 번호>.png · 페이지 에러
"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle  # noqa: E402

# (내 자리, 상대 자리): 레니 145cm · 마커스 203cm · 쇼우(창) · 데비&마를렌(칼) · 매그너스 192cm · 니아
PAIRS = [(69, 53), (53, 69), (13, 65), (4, 81)]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        for me, foe in PAIRS:
            a = await pg.evaluate(f"() => window.__bseoDebug.setSpecies(true, {me})")
            c = await pg.evaluate(f"() => window.__bseoDebug.setSpecies(false, {foe})")
            await pg.wait_for_timeout(3500)
            x, y, w, h = await canvas_box(pg)
            path = f"/tmp/pwcheck/size-{me}-{foe}.png"
            await pg.screenshot(path=path, clip={"x": x, "y": y, "width": w, "height": h})
            say(me, a, "vs", foe, c, path)
        say("errors", errs[:5])
        await b.close()


asyncio.run(main())
