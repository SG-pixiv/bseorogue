# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""실험체 고르기 화면 그림 확인 (12-10 SG "캐릭터선택창에서 캐릭터가안보인다" · "얼굴이 보이게 혹은 앞을 보게")

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기)
실행: python3 -B scripts/browser-check/starter_check.py
결과: /tmp/pwcheck/st-*.png, 실험체마다 고르기 칸 그림 상태(키 · 보이기 · 크기)
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
import mouse_check as mc
from mouse_check import press, say, shot, state

mc.OUT = "/tmp/pwcheck/st"

PROBE = """() => {
  const ui = window.bseoDebug?.scene?.ui ?? globalThis.phaserGame?.scene?.scenes?.[1]?.ui;
  const h = ui?.getHandler?.();
  const out = { handler: h?.constructor?.name };
  const scene = globalThis.phaserGame?.scene?.scenes?.[1];
  const sprites = [];
  scene?.children?.list && (function walk(list, depth) {
    for (const o of list) {
      if (o.type === "Sprite" || o.type === "Image") {
        const k = o.texture?.key ?? "";
        if (/^bseo-render|^er-render|render/.test(k)) {
          const m = o.getWorldTransformMatrix ? o.getWorldTransformMatrix() : null;
          sprites.push({ key: k, frame: o.frame?.name, visible: o.visible, alpha: o.alpha, x: m?.tx, y: m?.ty, sx: m?.scaleX, w: o.width, h: o.height, anim: o.anims?.currentAnim?.key });
        }
      }
      if (o.list) walk(o.list, depth + 1);
    }
  })(scene.children.list, 0);
  out.sprites = sprites;
  return out;
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs, missing = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: missing.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        await pg.goto("http://localhost:8010/index.html")
        await pg.wait_for_timeout(12000)
        await pg.mouse.click(640, 300)
        for _ in range(40):
            if (await state(pg))["mode"] == "TITLE":
                break
            await press(pg, "Space", 500)
        await pg.wait_for_timeout(800)
        await press(pg, "Space", 2500)
        for _ in range(8):
            s = await state(pg)
            if not s.get("tutorial") and not s.get("awaiting"):
                break
            await press(pg, "Space", 700)
        await pg.wait_for_timeout(1500)
        say("mode", await state(pg))
        for i in range(6):
            await pg.wait_for_timeout(1800)
            await shot(pg, f"{i:02d}")
            info = await pg.evaluate(PROBE)
            say(i, json.dumps(info, ensure_ascii=False)[:900])
            await press(pg, "ArrowRight", 600)
        say("errors", [e for e in errs if "decode audio" not in e][:10])
        say("404", [m for m in missing if not any(k in m for k in ("manifest.json", "intro_dark", "rival_", "sub.png"))][:10])
        await b.close()


asyncio.run(main())
