# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그 12-04: 렌더한 실험체마다 고른 동작(actions.txt 의 pick)에 키가 없는 팔 비틀림 뼈 묶음
(Bip001 L ForeTwist · LUpArmTwist — 니키 왼팔 소매가 가시처럼 늘어난 원인)이 있는지 _model.glb 머리(JSON)만 읽어 봐요.

    blender -b --factory-startup --python twistcheck.py -- E:\\er-render   →  E:\\er-render\\twistcheck.tsv
"""

import json
import os
import re
import struct
import sys

ROOT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
RX = re.compile(r"^Bip0*1 ?[LR] ?(Fore|UpArm)Twist$")
rows = []
for name in sorted(os.listdir(ROOT)):
    glb = os.path.join(ROOT, name, "render", "_model.glb")
    acts = os.path.join(ROOT, name, "render", "actions.txt")
    if not (os.path.isfile(glb) and os.path.isfile(acts)):
        continue
    with open(glb, "rb") as f:
        head = f.read(20)
        n = struct.unpack("<I", head[12:16])[0]
        g = json.loads(f.read(n))
    picks = {}
    with open(acts, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\r\n").split("\t")
            if p[0] == "pick" and len(p) > 2:
                picks[p[1]] = p[2]
    nodes = g.get("nodes", [])
    used = set()
    for sk in g.get("skins", []):
        used |= set(sk.get("joints", []))
    roots = []
    for i, nd in enumerate(nodes):
        if RX.match(nd.get("name", "")):
            chain, stack = [], [i]
            while stack:
                j = stack.pop()
                chain.append(j)
                stack += nodes[j].get("children", [])
            if any(j in used for j in chain):
                roots.append(i)
    anims = {a.get("name"): a for a in g.get("animations", [])}
    bad = []
    for slot, an in picks.items():
        a = anims.get(an)
        if not a:
            continue
        keyed = {c["target"].get("node") for c in a.get("channels", [])}
        miss = [nodes[i]["name"] for i in roots if i not in keyed]
        if miss:
            bad.append(slot)
    rows.append((name, len(roots), ",".join(bad)))
out = os.path.join(ROOT, "twistcheck.tsv")
with open(out, "w", encoding="utf-8") as f:
    f.writelines("\t".join(str(x) for x in r) + "\n" for r in rows)
with open(os.path.join(ROOT, "twistcheck-done.txt"), "w", encoding="utf-8") as f:
    f.write(f"끝 {len(rows)}\n")
print("twistcheck", len(rows), "->", out)
