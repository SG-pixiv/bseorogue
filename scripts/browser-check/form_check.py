# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""12-17 R 로 바뀌는 모습 확인 (브라우저 자동 진행): 데비&마를렌 · 이안 기본 · 스킨 진화 1 · 2 에서
R 을 쓰기 전 · 쓴 뒤 · 한 번 더 쓴 뒤 서 있는 그림을 찍어요 (SG 14:59 "스킨이랑 변신모습 전부 변경되게 r도 같이")

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기)
실행: python3 -B scripts/browser-check/form_check.py
결과: /tmp/pwcheck/form-<종 번호>-<0 · 1 · 2>.png (내 실험체 쪽만 잘라서), /tmp/pwcheck/form-sheet.png (한 장에 모아서)
"""
import asyncio
import json
import os
import sys

from PIL import Image
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, click, say, state, targets, to_battle  # noqa: E402
from skill_mech_check import messages  # noqa: E402

# (ER 번호, 종 번호 = 1030 + ER × 3 + 진화 단계, 이름)
CASES = [(65, 1225, "데비&마를렌"), (65, 1226, "데비&마를렌 진화1"), (65, 1227, "데비&마를렌 진화2"),
         (63, 1219, "이안"), (63, 1220, "이안 진화1"), (63, 1221, "이안 진화2")]


async def use_r(pg):
    for _ in range(40):
        if (await state(pg))["mode"] == "COMMAND":
            break
        await pg.mouse.click(420, 260)
        await pg.wait_for_timeout(400)
    await click(pg, "command:0", 1200)
    move = next((t["label"] for t in await targets(pg) if t["label"].startswith("move:") and t["label"].endswith("3")), None)
    if not move:
        return ["R 칸 없음"]
    await click(pg, move, 300)
    return await messages(pg, 14)


async def shot(pg, path):
    for _ in range(40):
        if (await state(pg))["mode"] == "COMMAND":
            break
        await pg.mouse.click(420, 260)
        await pg.wait_for_timeout(400)
    await pg.wait_for_timeout(1200)
    x, y, w, h = await canvas_box(pg)
    # 내 실험체(왼쪽 아래 뒷모습) 쪽만
    await pg.screenshot(path=path, clip={"x": x, "y": y + h * 0.08, "width": w * 0.5, "height": h * 0.62})


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        paths = []
        for code, sid, name in CASES:
            say("==", name, await pg.evaluate(f"() => window.__bseoDebug.skills({code}, 30, {sid})"))
            row = []
            for i in range(3):
                path = f"/tmp/pwcheck/form-{sid}-{i}.png"
                await shot(pg, path)
                row.append(path)
                if i < 2:
                    msgs = await use_r(pg)
                    say("   R", [m for m in msgs if "모습" in m or "교대" in m][:2])
            paths.append(row)
        say("errors", errs[:5])
        await b.close()
    ims = [[Image.open(q) for q in row] for row in paths]
    w, h = ims[0][0].size
    s = 0.5
    sheet = Image.new("RGB", (int(w * s) * 3, int(h * s) * len(ims)))
    for r, row in enumerate(ims):
        for c, im in enumerate(row):
            sheet.paste(im.convert("RGB").resize((int(w * s), int(h * s))), (c * int(w * s), r * int(h * s)))
    sheet.save("/tmp/pwcheck/form-sheet.png")
    say("sheet", sheet.size)


asyncio.run(main())
