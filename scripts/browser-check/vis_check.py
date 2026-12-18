# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""12-18 설정 '실험체 또렷하게' 확인 (브라우저 자동 진행): 같은 전투 화면을 끄고 · 켜고 찍어 맵마다 나란히 붙여요

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기)
실행: python3 -B scripts/browser-check/vis_check.py [바이옴 번호 …]
결과: /tmp/pwcheck/vis-<바이옴>.png (왼쪽 끔 · 오른쪽 켬), /tmp/pwcheck/vis-all.png (모두 줄인 것) · 페이지 에러
"""
import asyncio
import os
import sys

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle  # noqa: E402

# 들판(양궁장) · 메트로폴리스(고급 주택가) · 숲 · 해변 · 해저(선착장) · 묘지 · 슬럼(골목길) · 연구소
BIOMES = [1, 4, 5, 8, 10, 19, 30, 41]
# (내 자리, 상대 자리): 어두운 옷 · 밝은 옷 섞어서
PAIRS = [(59, 46), (13, 65), (83, 62), (41, 70), (91, 37), (6, 81), (71, 29), (54, 88)]


async def main():
    biomes = [int(a) for a in sys.argv[1:]] or BIOMES
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        await pg.evaluate("() => window.__bseoDebug.ui(false)")
        tiles = []
        for i, biome in enumerate(biomes):
            me, foe = PAIRS[i % len(PAIRS)]
            key = await pg.evaluate(f"() => window.__bseoDebug.arena({biome})")
            await pg.evaluate(f"() => window.__bseoDebug.setSpecies(true, {me})")
            await pg.evaluate(f"() => window.__bseoDebug.setSpecies(false, {foe})")
            await pg.wait_for_timeout(3000)
            x, y, w, h = await canvas_box(pg)
            shots = []
            for on in (False, True):
                await pg.evaluate(f"() => window.__bseoDebug.visibility({'true' if on else 'false'})")
                await pg.wait_for_timeout(600)
                path = f"/tmp/pwcheck/vis-{biome}-{int(on)}.png"
                await pg.screenshot(path=path, clip={"x": x, "y": y, "width": w, "height": h})
                shots.append(Image.open(path).convert("RGB"))
            pair = Image.new("RGB", (shots[0].width * 2 + 8, shots[0].height), (255, 255, 255))
            pair.paste(shots[0], (0, 0))
            pair.paste(shots[1], (shots[0].width + 8, 0))
            d = ImageDraw.Draw(pair)
            d.text((10, 10), f"{key} OFF  {me} vs {foe}", fill=(255, 255, 0))
            d.text((shots[0].width + 18, 10), "ON", fill=(255, 255, 0))
            out = f"/tmp/pwcheck/vis-{biome}.png"
            pair.save(out)
            tiles.append(pair)
            say(biome, key, me, foe, out)
        tw = 1100
        th = int(tiles[0].height * tw / tiles[0].width)
        sheet = Image.new("RGB", (tw, th * len(tiles)), (255, 255, 255))
        for i, t in enumerate(tiles):
            sheet.paste(t.resize((tw, th)), (0, i * th))
        sheet.save("/tmp/pwcheck/vis-all.png")
        say("errors", errs[:5])
        await b.close()


asyncio.run(main())
