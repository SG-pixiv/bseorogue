# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""3D 렌더 그림 확인 (브라우저 자동 진행, docs 4-33): 전투 화면 서 있기 · 스킬 동작을 연달아 찍어요

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기, docs/이어서-할-일.md 4-2)
실행: python3 -B scripts/browser-check/render_check.py [스킬 칸 번호 0~3 …]   (기본 0)
결과: /tmp/pwcheck/fx-idle-*.png · fx-<칸>-*.png (fx_check 의 burst), 한 장에 모은 것 /tmp/pwcheck/rc-sheet.png, 그림 상태는 화면 출력
"""
import asyncio
import json
import os
import sys

from PIL import Image
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from fx_check import burst, wait_mode
from mouse_check import click, say, targets, to_battle

OUT = "/tmp/pwcheck/rc"

# 전투 자리 실험체가 무엇을 재생 중인지 (텍스처 · 동작 · 프레임 크기)
PROBE = """() => {
  const g = window.__bseoScene;
  if (!g) return [];
  const field = [...(g.getPlayerField?.() ?? []), ...(g.getEnemyField?.() ?? [])];
  return field.map(p => {
    const sp = p.getSprite();
    return { name: p.name, player: p.isPlayer(), tex: sp.texture.key, anim: sp.anims.currentAnim?.key ?? null,
      frame: sp.frame.name, w: sp.width, h: sp.height, res: sp.texture.source[0].resolution, visible: sp.visible };
  });
}"""


async def probe(pg):
    try:
        return await pg.evaluate(PROBE)
    except Exception as e:  # noqa: BLE001
        return [f"probe 실패: {e}"]


async def main():
    slots = [int(a) for a in sys.argv[1:]] or [0]
    rows = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        say("field", json.dumps(await probe(pg), ensure_ascii=False))
        rows.append(await burst(pg, "idle", n=6, gap=160))
        for slot in slots:
            await wait_mode(pg, "COMMAND")
            await click(pg, "command:0", 1200)
            labels = [t["label"] for t in await targets(pg)]
            move = next((lb for lb in labels if lb.startswith("move:") and lb.endswith(str(slot))), None)
            say("slot", slot, move)
            if not move:
                continue
            await click(pg, move, 300)
            rows.append(await burst(pg, str(slot), n=16, gap=110))
            say("field", json.dumps(await probe(pg), ensure_ascii=False))
        say("errors", errs[:5])
        await b.close()
    ims = [[Image.open(pth).convert("RGB") for pth in row] for row in rows]
    w, h = ims[0][0].width // 2, ims[0][0].height // 2
    cols = max(len(r) for r in ims)
    sheet = Image.new("RGB", (w * cols, h * len(ims)), (0, 0, 0))
    for r, row in enumerate(ims):
        for c, im in enumerate(row):
            sheet.paste(im.resize((w, h)), (c * w, r * h))
    sheet.save(f"{OUT}-sheet.png")


if __name__ == "__main__":
    asyncio.run(main())
