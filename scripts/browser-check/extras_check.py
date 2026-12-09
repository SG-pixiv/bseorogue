# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""보스 · 야생동물 · 무기 모습 · 코렐라인 거울 렌더를 실제 게임 화면에서 검수 (12-04 SG
"게임에 적용했을때 확실히 검수해줘 깨진부분이나 오류있는지")

준비: mouse_check.py 와 같아요 (개발 모드 빌드를 8010 에 띄우기, docs/이어서-할-일.md 4-2)
실행: python3 -B scripts/browser-check/extras_check.py [이름 …]   (기본: 아래 TARGETS 전부)
게임 코드(window.__bseoDebug, src/data/bseorogue/debug-hooks.ts)로 상대 자리를 그 종으로 바꾸고
서 있기 → 공격 · Q · W · E · R → 쓰러짐을 차례로 재생하며 찍어요. 콘솔 오류 · 못 받은 파일(404)도 모아요.
결과: /tmp/pwcheck/ex-<이름>.png (줄 = 동작), 화면 출력 끝에 오류 목록
"""
import asyncio
import json
import os
import sys

from PIL import Image
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle

OUT = "/tmp/pwcheck/ex"
# (이름, 자리(False = 상대 · True = 내 쪽), 종, 무기 모습, 재생할 동작)
TARGETS = [
    ("alpha", False, "BSEO_ALPHA", None, ["attack", "q", "w", "e", "death"]),
    ("omega", False, "BSEO_OMEGA", None, ["attack", "q", "w", "e", "death"]),
    ("gamma", False, "BSEO_GAMMA", None, ["attack", "q", "w", "e", "death"]),
    ("wickeline", False, "BSEO_WICKELINE", None, ["attack", "q", "w", "e", "r", "death"]),
    ("lumi", False, "BSEO_LUMI", None, ["attack", "q", "w", "e", "r", "death"]),
    ("lumi_alert", False, "BSEO_LUMI", "alert", ["attack", "q"]),
    ("chicken", False, "BSEO_CHICKEN", None, ["attack", "q", "w", "death"]),
    ("bat", False, "BSEO_BAT", None, ["attack", "q", "w", "death"]),
    ("boar", False, "BSEO_BOAR", None, ["attack", "q", "w", "death"]),
    ("dog", False, "BSEO_WILD_DOG", None, ["attack", "q", "w", "death"]),
    ("wolf", False, "BSEO_WOLF", None, ["attack", "q", "w", "death"]),
    ("bear", False, "BSEO_BEAR", None, ["attack", "q", "w", "death"]),
    ("coraline_mirror", True, 87, None, ["w", "attack", "q"]),
    ("haze_forms", True, 58, None, ["r", "q", "w", "attack"]),
    ("hisui_r", True, 78, None, ["r", "attack"]),
]


async def shots(pg, tag, n, gap):
    x, y, w, h = await canvas_box(pg)
    paths = []
    for i in range(n):
        path = f"{OUT}-{tag}-{i:02d}.png"
        await pg.screenshot(path=path, clip={"x": x, "y": y, "width": w, "height": h})
        paths.append(path)
        await pg.wait_for_timeout(gap)
    return paths


async def run_target(pg, name, player, species, form, slots):
    got = await pg.evaluate("([p, s]) => window.__bseoDebug.setSpecies(p, s)", [player, species])
    say(name, "→", got)
    await pg.wait_for_timeout(1500)
    if form:
        await pg.evaluate("([p, f]) => window.__bseoDebug.setForm(p, f)", [player, form])
        await pg.wait_for_timeout(500)
    rows = [await shots(pg, f"{name}-idle", 4, 200)]
    probes = [await pg.evaluate("p => window.__bseoDebug.probe(p)", player)]
    for slot in slots:
        ok = await pg.evaluate("([p, s]) => window.__bseoDebug.play(p, s)", [player, slot])
        rows.append(await shots(pg, f"{name}-{slot}", 8, 140))
        probes.append({"slot": slot, "played": ok, **(await pg.evaluate("p => window.__bseoDebug.probe(p)", player) or {})})
    for pr in probes:
        say("  ", json.dumps(pr, ensure_ascii=False))
    return rows


def sheet(name, rows):
    ims = [[Image.open(pth).convert("RGB") for pth in row] for row in rows]
    w, h = ims[0][0].width // 2, ims[0][0].height // 2
    cols = max(len(r) for r in ims)
    out = Image.new("RGB", (w * cols, h * len(ims)), (0, 0, 0))
    for r, row in enumerate(ims):
        for c, im in enumerate(row):
            out.paste(im.resize((w, h)), (c * w, r * h))
    out.save(f"{OUT}-{name}.png")


async def main():
    want = set(sys.argv[1:])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs, missing = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: missing.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        say("battle ready", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        for name, player, species, form, slots in TARGETS:
            if want and name not in want:
                continue
            try:
                sheet(name, await run_target(pg, name, player, species, form, slots))
            except Exception as e:  # noqa: BLE001
                errs.append(f"{name}: {e}")
        say("errors", len(errs), errs[:20])
        say("missing", len(missing), missing[:20])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
