# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""12-11 스킬 변경안 확인 (브라우저 자동 진행): 실험체를 바꿔 가며 새 효과 스킬을 진짜 화면에서 눌러 봐요

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기, docs/이어서-할-일.md 4-2)
실행: python3 -B scripts/browser-check/skill_mech_check.py [ER번호 …]
결과: /tmp/pwcheck/sm-*.png (스킬마다 대사가 나온 순간), 대사 · 상태 · 페이지 에러를 출력해요
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, click, say, state, targets, to_battle  # noqa: E402

OUT = "/tmp/pwcheck/sm"
# (ER 번호, 이름, 누를 스킬 칸 순서)
PLAN = [
    (58, "헤이즈", [3, 1, 0]),  # R 로켓 → W 못 씀 → 로켓 Q
    (65, "데비&마를렌", [3, 0]),  # R 마를렌 → Q (선공 +1)
    (73, "샬럿", [3, 1]),  # R 팀 무적 → W 가장 다친 팀원 회복
    (19, "엠마", [2]),  # E 토끼
    (55, "에스텔", [2]),  # E 받는 피해 감소
    (42, "비앙카", [3]),  # R 1턴 모아 피해
    # 12-11 오후 ER 수치 맞춤 (4-45)
    (40, "클로에", [3]),  # R 변화: 3턴 동안 쓰러지지 않음 + 공격 ↑
    (31, "리오", [0]),  # Q 화궁 ↔ 단궁
    (26, "바바라", [0, 1]),  # Q 센트리건 → W 1.5배
    (90, "루치아", [2, 0]),  # E 속도 ↑ → Q 1.1배 + 상대 속도 ↓
    # 12-17 R 로 그림이 바뀌는 모습 (4-46)
    (63, "이안", [3, 0, 3]),  # R 악령 → Q (악령 그림) → R 사람
]


async def messages(pg, seconds=10):
    """대사가 바뀔 때마다 모아요 (명령 화면이 다시 나오면 멈춤)"""
    seen = []
    for _ in range(seconds * 4):
        m = await pg.evaluate("() => window.__bseoDebug.message()")
        if m and (not seen or seen[-1] != m):
            seen.append(m.replace("\n", " "))
        s = await state(pg)
        if s["mode"] == "COMMAND" and len(seen) > 0:
            break
        if s["mode"] == "MESSAGE":
            await pg.mouse.click(420, 260)
        await pg.wait_for_timeout(250)
    return seen


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        only = {int(a) for a in sys.argv[1:] if a.isdigit()}  # 번호를 주면 그 실험체만 (예: 40 31)
        for code, name, slots in [x for x in PLAN if not only or x[0] in only]:
            say("==", name, await pg.evaluate(f"() => window.__bseoDebug.skills({code})"))
            for slot in slots:
                for _ in range(40):
                    if (await state(pg))["mode"] == "COMMAND":
                        break
                    await pg.mouse.click(420, 260)
                    await pg.wait_for_timeout(400)
                await click(pg, "command:0", 1200)
                labels = [t["label"] for t in await targets(pg)]
                move = next((l for l in labels if l.startswith("move:") and l.endswith(str(slot))), None)
                if not move:
                    say("  칸 없음", slot, labels[:8])
                    continue
                await click(pg, move, 300)
                x, y, w, h = await canvas_box(pg)
                await pg.wait_for_timeout(700)
                await pg.screenshot(path=f"{OUT}-{code}-{slot}.png", clip={"x": x, "y": y, "width": w, "height": h})
                msgs = await messages(pg)
                say("  ", "QWER"[slot], msgs[:8])
                say("   상태", json.dumps(await pg.evaluate("() => window.__bseoDebug.mech(true)"), ensure_ascii=False))
                # 쓸 수 없는 스킬을 누르면 명령 화면 그대로 + 안내 (헤이즈 로켓 중 W)
                if (await state(pg))["mode"] == "FIGHT":
                    await pg.keyboard.press("Escape")
        say("errors", errs[:5])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
