# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그 설정 창 검사 (12-10): 로비 톱니 · '설정' 줄 · 메뉴 '설정' 로 열기, 탭 · 막대 · ◀ ▶ (키보드 · 마우스),
값이 저장되고(localStorage) 소리 크기가 실제로 바뀌는지, 새로고침 뒤에도 남는지.
  python3 -B scripts/browser-check/settings_check.py   (dist 를 http://localhost:8010 에)
그림: /tmp/pwcheck/st-*.png
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import mouse_check as mc  # noqa: E402
from mouse_check import click, press, say, shot, state, targets  # noqa: E402
from screens_check import to_title  # noqa: E402

mc.OUT = "/tmp/pwcheck/st"

PROBE = """() => {
  const s = JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => k.toLowerCase().includes('setting')) || '{}') || '{}');
  return { audio: s.audio || null, general: s.general ? { gameSpeed: s.general.gameSpeed } : null,
           display: s.display ? { damageNumbersMode: s.display.damageNumbersMode } : null };
}"""

SOUND = "() => window.__bseoDebug ? window.__bseoDebug.sounds() : null"


async def stored(pg):
    return await pg.evaluate(PROBE)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = await b.new_context(viewport={"width": 1280, "height": 720})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        say("title", await to_title(pg))
        await pg.wait_for_timeout(2000)
        await shot(pg, "10-lobby")
        ts = [t["label"] for t in await targets(pg)]
        say("lobby targets", ts)
        say("stored before", await stored(pg))
        say("sounds", await pg.evaluate(SOUND))

        # 1) 톱니로 열기
        await click(pg, "gear", 1200)
        s = await state(pg)
        say("gear ->", s)
        await shot(pg, "11-settings-sound")
        ts = [t["label"] for t in await targets(pg)]
        say("settings targets", ts)
        # 배경 음악 막대: 가운데(약 50%) → 왼쪽 끝 20% 자리 누르기
        bar = next(t for t in await targets(pg) if t["label"] == "bar:1")
        box = await mc.canvas_box(pg)
        k = box[2] / 1920
        await pg.mouse.move(box[0] + (bar["x"] + bar["w"] * 0.2) * k, box[1] + (bar["y"] + bar["h"] / 2) * k)
        await pg.wait_for_timeout(200)
        await pg.mouse.click(box[0] + (bar["x"] + bar["w"] * 0.2) * k, box[1] + (bar["y"] + bar["h"] / 2) * k)
        await pg.wait_for_timeout(500)
        say("after bgm bar 20%", await stored(pg), await pg.evaluate(SOUND))
        await shot(pg, "12-bgm-20")
        # 키보드: 첫 줄(전체 소리)로, 오른쪽 두 번
        await press(pg, "ArrowUp", 300)
        await press(pg, "ArrowRight", 300)
        await press(pg, "ArrowRight", 600)
        say("after master +2", await stored(pg))
        # 스킬 효과음 줄 → 왼쪽 한 번 (미리 듣기: 스킬 소리)
        await press(pg, "ArrowDown", 300)
        await press(pg, "ArrowDown", 300)
        await press(pg, "ArrowLeft", 50)
        heard = set()
        for _ in range(30):  # 미리 듣기 소리는 짧아서 3초 동안 0.1초마다 봐요
            for k, v in (await pg.evaluate(SOUND)) or []:
                heard.add((k, v))
            await pg.wait_for_timeout(100)
        say("after field -1", await stored(pg), sorted(heard))
        # 음성 · 효과음 → 오른쪽 (미리 듣기: 음성)
        await press(pg, "ArrowDown", 300)
        await press(pg, "ArrowRight", 2500)
        say("after se +1", await stored(pg), await pg.evaluate(SOUND))
        await shot(pg, "13-sound-changed")
        # 탭: 게임 (마우스)
        await click(pg, "tab:1", 800)
        await shot(pg, "14-game")
        await click(pg, "inc:0", 600)
        say("game speed +", await stored(pg))
        await shot(pg, "15-game-speed")
        # 화면 탭 (키보드 R)
        await press(pg, "r", 800)
        await shot(pg, "16-display")
        await click(pg, "dec:0", 600)
        say("damage numbers -", await stored(pg))
        await press(pg, "r", 800)
        await shot(pg, "17-controls")
        say("controls targets", [t["label"] for t in await targets(pg)])
        # 닫기
        await click(pg, "close", 1000)
        say("closed ->", await state(pg))
        await shot(pg, "18-closed")

        # 2) '설정' 줄 (키보드)
        ts = [t["label"] for t in await targets(pg)]
        say("lobby targets again", ts)
        opts = [x for x in ts if x.startswith("option:")]
        await click(pg, opts[-2], 1200)
        say("설정 줄 ->", await state(pg))
        await press(pg, "Escape", 900)
        say("esc ->", await state(pg))

        # 3) 메뉴 → 설정
        await click(pg, opts[-1], 1500)
        for _ in range(6):
            if not (await state(pg)).get("tutorial"):
                break
            await press(pg, "Space", 700)
        await click(pg, "option:0", 1200)
        say("menu 설정 ->", await state(pg))
        await shot(pg, "19-from-menu")
        await press(pg, "Escape", 900)
        await press(pg, "Escape", 900)

        before = await stored(pg)
        # 4) 새로고침 뒤에도 남는지
        await pg.reload()
        say("reload title", await to_title(pg))
        await pg.wait_for_timeout(1500)
        after = await stored(pg)
        say("persist", json.dumps(before) == json.dumps(after), after)
        await click(pg, "gear", 1200)
        await shot(pg, "20-after-reload")
        say("errors", len(errs), errs[:10])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
