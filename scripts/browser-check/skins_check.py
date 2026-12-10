# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""스킨 진화 렌더를 실제 게임 화면에서 검수 (12-10, SG "수정후에 적용되었는지도 확인해줘")

내 자리 실험체를 진화 1 · 2 종(1030 + ER × 3 + 단계)으로 바꿔 서 있기 · 공격 · Q 를 찍고,
probe 의 그림 열쇠가 스킨 그림(bseo_render_<1000 · 2000 + ER>_…)인지 봐요.
실행: python3 -B scripts/browser-check/skins_check.py [ER번호 …]   (기본: skins-1210.tsv 전부)
결과: /tmp/pwcheck/sk-<번호>-s<단계>.png, 끝에 스킨 그림이 아닌 것 · 오류 목록
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(__file__))
import extras_check as ex  # noqa: E402
from mouse_check import say, to_battle  # noqa: E402

ex.OUT = "/tmp/pwcheck/sk"
TSV = os.path.join(os.path.dirname(__file__), "..", "er-render", "skins-1210.tsv")


def rows():
    for line in open(TSV, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        c = line.rstrip("\n").split("\t")
        yield int(c[0]), c[1], int(c[5]), int(c[6])


async def main():
    want = {int(a) for a in sys.argv[1:]}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        errs, missing = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: missing.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        say("battle ready", await to_battle(pg))
        await pg.wait_for_timeout(1500)
        report = []
        for code, name, s1, s2 in rows():
            if want and code not in want:
                continue
            for stage, skin in ((1, s1), (2, s2)):
                if not skin:
                    continue
                species = 1030 + code * 3 + stage
                tag = f"{code}-s{stage}"
                try:
                    r = await ex.run_target(pg, tag, True, species, None, ["attack", "q"])
                    ex.sheet(tag, r)
                    pr = await pg.evaluate("p => window.__bseoDebug.probe(p)", True)
                    tex = (pr or {}).get("tex") or ""
                    ok = f"_{stage * 1000 + code}_" in tex
                    report.append((code, name, stage, skin, ok, tex))
                except Exception as e:  # noqa: BLE001
                    errs.append(f"{tag}: {e}")
        bad = [r for r in report if not r[4]]
        say("skin renders shown", len(report) - len(bad), "/", len(report))
        say("not skin", json.dumps(bad, ensure_ascii=False))
        say("errors", len(errs), errs[:20])
        say("missing", len([m for m in missing if "/er/" in m]), [m for m in missing if "/er/" in m][:20])
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
