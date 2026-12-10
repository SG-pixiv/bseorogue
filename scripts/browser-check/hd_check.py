# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""설정 '그림 화질' 높음 전투 확인 (12-11): 화질을 높음으로 저장한 뒤 전투에 들어가서, 실험체가 선명한 묶음
(텍스처 열쇠 끝 _hd, 해상도 k ≈ 3.25 ~ 6)으로 서 있는지 · 보통과 같은 자리 · 크기인지 찍어요.
  python3 -B scripts/browser-check/hd_check.py   (개발 모드 빌드를 http://localhost:8010 에)
그림: /tmp/pwcheck/hd-normal.png · hd-high.png
"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import click, press, say, to_battle  # noqa: E402
from render_check import probe  # noqa: E402
from screens_check import to_title  # noqa: E402

STORED = """() => {
  const k = Object.keys(localStorage).find(k => k.toLowerCase().includes('setting'));
  const s = JSON.parse((k && localStorage.getItem(k)) || '{}');
  return s.display ? s.display.renderQuality : null;
}"""


async def run(b, q):
    ctx = await b.new_context(viewport={"width": 1920, "height": 1080})
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if q == "high":
        # 설정 창 '화면' 탭 첫 줄(그림 화질)을 오른쪽으로 한 번 = 높음 (바로 저장)
        await to_title(pg)
        await pg.wait_for_timeout(1500)
        await click(pg, "gear", 1200)
        await press(pg, "r", 400)
        await press(pg, "r", 600)
        await press(pg, "ArrowRight", 500)
        await press(pg, "Escape", 600)
    say(q, "battle", await to_battle(pg))
    say(q, "stored", await pg.evaluate(STORED))
    for _ in range(20):
        await pg.wait_for_timeout(1000)
        p = await probe(pg)
        if p and all(isinstance(x, dict) and x.get("anim") for x in p):
            break
    say(q, "probe", p)
    await pg.screenshot(path=f"/tmp/pwcheck/hd-{q}.png")
    say(q, "errors", [e for e in errs if "404" not in e and "decode" not in e.lower()][:5])
    await ctx.close()
    return p


async def main():
    os.makedirs("/tmp/pwcheck", exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        await run(b, "normal")
        await run(b, "high")
        await b.close()


asyncio.run(main())
