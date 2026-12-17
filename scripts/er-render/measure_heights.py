# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""실험체 키 재기 (12-11 SG "캐릭터 크기도 확인해 평균맞춰 · 작은 캐릭터는 작게 큰 캐릭터는 크게")

렌더는 실험체마다 서 있기 첫 장 키를 화면 같은 높이로 맞춰요 (render_er.setup_scene). 그래서 진짜 키(m)를 따로 재요:
  idle_h  렌더가 화면을 맞춘 그 키 (보이는 메시 · 서 있기 첫 장 · 양 끝 0.5% 빼기, render_er.world_bbox 그대로)
  core_h  몸(몸 · 얼굴 · 머리카락 메시)만 잰 키
  head_z  쉬는 자세 머리 뼈 높이 (발 기준)
쓰는 법: blender -b --factory-startup --python measure_heights.py -- [이름 …]   (없으면 렌더가 있는 실험체 전부)
결과: E:\\er-render\\tmp\\heights-1211.tsv
12-17 변신 모습 · 스킨: 이름 대신 "표=렌더 폴더" (예: 65_marlene=E:\\er-render\\debimarlene\\render\\forms\\marlene)
  → 결과 E:\\er-render\\tmp\\heights-forms.tsv (render_size.py 가 BSEO_RENDER_FORM_SIZE 로)
"""
import os
import re
import sys

import bpy

ROOT = r"E:\er-render"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import render_er as R  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
names = argv or sorted(
    d for d in os.listdir(ROOT)
    if os.path.exists(os.path.join(ROOT, d, "render", "_model.glb"))
    and os.path.exists(os.path.join(ROOT, d, "render", "actions.txt"))
)
out = os.path.join(ROOT, "tmp", "heights-forms.tsv" if any("=" in a for a in argv) else "heights-1211.tsv")
rows = ["name\tidle_h\tcore_h\thead_z\tidle_action\tshown"]
frame_ignore = getattr(R, "FRAME_IGNORE", {}) or {}
for i, name in enumerate(names, 1):
    name, _, given = name.partition("=")
    d = given or os.path.join(ROOT, name, "render")
    try:
        idle_name, hidden = "", set()
        with open(os.path.join(d, "actions.txt"), encoding="utf-8-sig") as f:
            for line in f:
                c = line.rstrip("\n").split("\t")
                if c[0] == "pick" and len(c) > 2 and c[1] == "idle":
                    idle_name = c[2]
                elif c[0] == "hidden" and len(c) > 1:
                    hidden.add(c[1])
        arms, meshes = R.import_model(os.path.join(d, "_model.glb"))
        sc = bpy.context.scene
        idle = bpy.data.actions.get(idle_name)
        if idle and arms:
            R.set_action(arms, idle)
            sc.frame_set(int(idle.frame_range[0]))
        bpy.context.view_layer.update()
        shown = [m for m in meshes if R.mesh_path(m) not in hidden and not m.hide_render] or meshes
        rx = frame_ignore.get(name.lower(), (None, 1.0))[0]
        framed = [m for m in shown if not (rx and re.search(rx, R.mesh_path(m).split("/")[-1]))] or shown
        lo, hi = R.world_bbox(framed)
        core = R.core_meshes(framed) if hasattr(R, "core_meshes") else []
        clo, chi = R.world_bbox(core) if core else (lo, hi)
        head_z = ""
        for a in arms:
            b = a.data.bones.get("Bip001 Head")
            if b is not None:
                head_z = f"{(a.matrix_world @ b.head_local).z - lo.z:.3f}"
                break
        rows.append(f"{name}\t{hi.z - lo.z:.3f}\t{chi.z - clo.z:.3f}\t{head_z}\t{idle_name}\t{len(framed)}")
        print(f"[measure] {i}/{len(names)} {name} {hi.z - lo.z:.3f}", flush=True)
    except Exception as e:  # 한 명이 안 돼도 나머지는 재요
        rows.append(f"{name}\tERR\t{type(e).__name__}: {e}")
        print(f"[measure] {name} ERR {e}", flush=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
print("measure done", flush=True)
