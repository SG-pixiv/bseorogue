# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""실험체가 전투 발판(원통 바닥) 위에 서 있는지 · 무기를 들었는지 전체 검수 (12-10 SG
"확실히 전체 캐릭터가 바닥표면(원통)에 붙어있는지 무기가 제대로 갖춰져 있는지 확인해주고")

내 자리(뒷모습) · 상대 자리(앞모습)를 같은 실험체로 바꾸고 서 있기 첫 장을 찍어 칸마다 이어 붙여요.
실행: python3 -B scripts/browser-check/ground_check.py [base|skins|ER번호 …]
결과: /tmp/pwcheck/gr-<묶음>-<n>.png (칸: 번호 · 이름 / 왼쪽 내 쪽 뒷모습, 오른쪽 상대 앞모습)
"""
import asyncio
import json
import os
import sys

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
from mouse_check import canvas_box, say, to_battle  # noqa: E402

OUT = "/tmp/pwcheck/gr"
TSV = os.path.join(os.path.dirname(__file__), "..", "er-render", "skins-1210.tsv")
MANIFEST = os.path.join(os.path.dirname(__file__), "..", "..", "src", "data", "bseorogue", "render-manifest.ts")


def names():
    out = {}
    for line in open(TSV, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        c = line.rstrip("\n").split("\t")
        out[int(c[0])] = c[2]
    return out


def skin_codes():
    import re

    text = open(MANIFEST, encoding="utf-8").read()
    return sorted({int(m) for m in re.findall(r"\n  (\d{4}): \{", text)})


async def main():
    args = sys.argv[1:] or ["base"]
    ko = names()
    targets = []
    for a in args:
        if a == "base":
            targets += [(c, 1030 + c * 3) for c in sorted(ko)]
        elif a == "skins":
            targets += [(c, 1030 + (c % 1000) * 3 + c // 1000) for c in skin_codes()]
        else:
            c = int(a)
            targets.append((c, 1030 + (c % 1000) * 3 + c // 1000))
    tag = args[0] if len(args) == 1 and not args[0].isdigit() else "pick"
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        say("battle ready", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        x, y, w, h = await canvas_box(pg)
        await pg.evaluate("() => window.__bseoDebug.ui(false)")
        cells = []
        probes = []
        for code, species in targets:
            for player in (True, False):
                await pg.evaluate("([p, s]) => window.__bseoDebug.setSpecies(p, s)", [player, species])
            await pg.wait_for_timeout(1200)
            pr = [await pg.evaluate("p => window.__bseoDebug.probe(p)", pl) for pl in (True, False)]
            probes.append((code, pr))
            path = f"{OUT}-tmp.png"
            await pg.screenshot(path=path, clip={"x": x, "y": y, "width": w, "height": h})
            im = Image.open(path).convert("RGB")
            W, H = im.size
            mine = im.crop((int(W * 0.08), int(H * 0.18), int(W * 0.56), H))  # 내 쪽 발판 (UI 숨김)
            theirs = im.crop((int(W * 0.50), 0, int(W * 0.98), int(H * 0.56)))  # 상대 발판
            cell = Image.new("RGB", (mine.width + theirs.width, max(mine.height, theirs.height) + 22), (0, 0, 0))
            cell.paste(mine, (0, 22))
            cell.paste(theirs, (mine.width, 22))
            name = ko.get(code % 1000, "?")
            stage = f" 진화{code // 1000}" if code >= 1000 else ""
            ImageDraw.Draw(cell).text((4, 4), f"{code} {name}{stage}  {pr[0] and pr[0].get('tex')}", fill=(255, 220, 80))
            cells.append(cell.resize((cell.width // 2, cell.height // 2)))
        await pg.evaluate("() => window.__bseoDebug.ui(true)")
        cols = 4
        per = 24
        for part in range(0, len(cells), per):
            chunk = cells[part : part + per]
            cw, ch = chunk[0].size
            rows = (len(chunk) + cols - 1) // cols
            sheet = Image.new("RGB", (cw * cols, ch * rows), (20, 20, 20))
            for i, c in enumerate(chunk):
                sheet.paste(c, ((i % cols) * cw, (i // cols) * ch))
            sheet.save(f"{OUT}-{tag}-{part // per}.png")
        notex = [(c, [q and q.get("tex") for q in pr]) for c, pr in probes if not all(q and str(q.get("tex", "")).startswith("bseo_render_") for q in pr)]
        say("cells", len(cells), "not render", json.dumps(notex, ensure_ascii=False))
        say("errors", len(errs), errs[:10])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
