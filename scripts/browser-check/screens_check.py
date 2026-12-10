# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""타이틀 · 도감 화면 둘러보기 (12-10 SG "도감창에서 이터널리턴역할군이 아닌 기존 포켓몬 역할군이잇는데 수정해주고
그 외에 오류들도 검수한번해")

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기)
실행: python3 -B scripts/browser-check/screens_check.py
결과: /tmp/pwcheck/sc-*.png (칸 그린 것 · -raw 는 칸 없는 것), 콘솔 오류 · 404 목록
"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
import mouse_check as mc
from mouse_check import click, press, say, shot, state, targets

mc.OUT = "/tmp/pwcheck/sc"


async def to_title(pg):
    await pg.goto("http://localhost:8010/index.html")
    await pg.wait_for_timeout(12000)
    await pg.mouse.click(640, 300)
    for _ in range(40):
        if (await state(pg))["mode"] == "TITLE":
            return True
        await press(pg, "Space", 500)
    return False


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs, missing = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: missing.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        say("title", await to_title(pg))
        await pg.wait_for_timeout(1500)
        await shot(pg, "00-title")
        labels = [t["label"] for t in await targets(pg)]
        say("title targets", labels)
        # 도감: 타이틀 '메뉴'(마지막 줄) → 메뉴 목록에서 도감
        await click(pg, labels[-1], 1500)
        await shot(pg, "01-menu")
        s = await state(pg)
        say("menu", s, [t["label"] for t in await targets(pg)])
        for _ in range(8):
            if not (await state(pg)).get("tutorial"):
                break
            await press(pg, "Space", 700)
        # 메뉴 줄: 설정 · 업적 · 통계 · 보급 상자 목록 · 보급 요청 · 실험체도감(5) · 데이터 관리 · 커뮤니티
        for lb in ["option:5"]:
            await click(pg, lb, 2500)
            s = await state(pg)
            say("open", lb, s)
            if s.get("mode") in ("POKEDEX", "POKEDEX_SCAN"):
                for _ in range(6):
                    if not (await state(pg)).get("tutorial"):
                        break
                    await press(pg, "Space", 700)
                await shot(pg, "10-dex")
                ts = [t["label"] for t in await targets(pg)]
                say("dex targets", ts[:60])
                flt = [x for x in ts if x.startswith("filter:")]
                for i, f in enumerate(flt[:4]):
                    await click(pg, f, 1200)
                    await shot(pg, f"11-dex-filter{i}")
                    await press(pg, "Escape", 800)
                mons = [x for x in ts if x == "dex:15"]  # 2줄 7번째 (본 적 있는 실험체)
                if mons:
                    await click(pg, mons[0], 1500)
                    await shot(pg, "12-dex-open")
                    await press(pg, "Space", 1500)
                    await shot(pg, "13-dex-page")
                    say("page targets", [t["label"] for t in await targets(pg)][:40])
                    for i in range(7):
                        await press(pg, "Space", 1200)
                        await shot(pg, f"14-dex-page-{i}")
                        await press(pg, "Escape", 900)
                        await press(pg, "ArrowDown", 500)
                break
            await shot(pg, f"02-{lb}")
            for _ in range(3):
                if (await state(pg)).get("mode") == "MENU" or (await state(pg)).get("mode") == "TITLE":
                    break
                await press(pg, "Escape", 900)
        say("errors", len(errs), errs[:20])
        say("missing", len(missing), missing[:20])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
