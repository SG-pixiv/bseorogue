# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""보상 고르기 화면 확인 (12-11 SG "라운드 클리어 후 나오는 아이템도 이리템으로"): ER 장비 이름 · 그림 · 등급 색 바탕

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 http://localhost:8010 에 띄우기)
실행: python3 scripts/browser-check/reward_check.py
  첫 전투에 들어가기 전에 window.__bseoDebug.rewards([...]) 로 보상 칸 앞쪽을 정해 두고 첫 웨이브를 이겨요.
  판마다 다른 아이템 묶음을 보려면 세트 번호: reward_check.py 1 (기본 0)
결과: /tmp/pwcheck/rc-*.png (rc-reward.png = 보상 화면, rc-hover-N.png = 칸마다 설명), rc-log.txt
"""
import asyncio
import sys

import mouse_check as mc
from playwright.async_api import async_playwright

mc.OUT = "/tmp/pwcheck/rc"
SETS = [
    ["KINGS_ROCK", "HEALING_CHARM", "QUICK_CLAW", "LEFTOVERS", "GOLDEN_PUNCH"],
    ["SCOPE_LENS", "MULTI_LENS", "REVIVER_SEED", "GRIP_CLAW", "WIDE_LENS"],
    ["FOCUS_BAND", "SHELL_BELL", "POTION", "EXP_SHARE", "RARE_CANDY"],
]


async def main():
    which = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        ok = await mc.to_battle(pg)
        mc.say("battle ready", ok)
        await pg.evaluate(f"() => window.__bseoDebug.rewards({SETS[which]!r})")
        seen = []
        for _ in range(140):
            s = await mc.state(pg)
            if not seen or seen[-1] != s["mode"]:
                seen.append(s["mode"])
            labels = [t["label"] for t in await mc.targets(pg)]
            if s["mode"] == "MODIFIER_SELECT" and "reward:0" in labels:
                break
            if s["mode"] == "COMMAND":
                await mc.press(pg, "Space", 700)
                await mc.press(pg, "Space", 1500)
                continue
            if s["mode"] == "CONFIRM":
                await mc.click(pg, "option:1", 1200)
                continue
            if s["mode"] == "PARTY":
                # 앞 실험체가 쓰러지면 교체 고르기: 둘째 실험체 → 고르기 창 첫 줄(내보내기)
                await mc.click(pg, "party:1", 900)
                if "option:0" in [t["label"] for t in await mc.targets(pg)]:
                    await mc.click(pg, "option:0", 1200)
                continue
            if s["mode"] in ("SUMMARY", "OPTION_SELECT"):
                await pg.mouse.click(1270, 710, button="right")  # 오른쪽 클릭 = 뒤로
                await pg.wait_for_timeout(800)
                continue
            await mc.press(pg, "Space", 800)
        mc.say("modes", seen)
        await pg.wait_for_timeout(5000)  # 상자가 떨어져 열리고 아이템이 나올 때까지
        ts = await mc.shot(pg, "reward")
        for t in [t for t in ts if t["label"].startswith("reward:")]:
            cx, cy = await mc.center(pg, t)
            await pg.mouse.move(cx, cy)
            await pg.wait_for_timeout(700)
            await mc.shot(pg, f"hover-{t['label'].split(':')[1]}", hover=t["label"])
        mc.say("errors", errs[:5])
        await b.close()
    open(f"{mc.OUT}-log.txt", "w").write("\n".join(mc.log))


if __name__ == "__main__":
    asyncio.run(main())
