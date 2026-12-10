# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그 설정 '그림 화질' 검사 (12-10 SG "설정에 화질 높이는 거 낮추는 거"): 화면 탭 첫 줄 · 도움말 한 줄 ·
←→ 로 자동 → 높음 → 보통 이 저장되는지, 자동이 이 창 크기에서 무엇으로 정해지는지.
  python3 -B scripts/browser-check/quality_check.py   (dist 를 http://localhost:8010 에)
그림: /tmp/pwcheck/q-*.png
"""
import asyncio
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import mouse_check as mc  # noqa: E402
from mouse_check import click, press, say, shot  # noqa: E402
from screens_check import to_title  # noqa: E402

mc.OUT = "/tmp/pwcheck/q"

PROBE = """() => {
  const k = Object.keys(localStorage).find(k => k.toLowerCase().includes('setting'));
  const s = JSON.parse((k && localStorage.getItem(k)) || '{}');
  return { stored: s.display ? s.display.renderQuality : null, screen: [screen.width, screen.height, devicePixelRatio] };
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for vw, vh, dpr in ((1280, 720, 1), (1920, 1080, 1)):
            ctx = await b.new_context(viewport={"width": vw, "height": vh}, screen={"width": vw, "height": vh}, device_scale_factor=dpr)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            say("title", vw, await to_title(pg))
            await pg.wait_for_timeout(1500)
            await click(pg, "gear", 1200)
            await press(pg, "r", 400)
            await press(pg, "r", 600)
            await shot(pg, f"{vw}-1-display-tab")
            say("before", await pg.evaluate(PROBE))
            await press(pg, "ArrowRight", 500)
            say("→", await pg.evaluate(PROBE))
            await shot(pg, f"{vw}-2-high")
            await press(pg, "ArrowRight", 500)
            say("→→", await pg.evaluate(PROBE))
            await press(pg, "ArrowRight", 500)
            say("→→→", await pg.evaluate(PROBE))
            say("errors", [e for e in errs if "404" not in e and "decode" not in e.lower()][:5])
            await ctx.close()
        await b.close()


asyncio.run(main())
