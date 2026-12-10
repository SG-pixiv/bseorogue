# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""투사체(화살 · 석궁 볼트 · 던지는 무기 · 스킬 투사체) 한 장 그리기 — 블렌더 5 (12-10 SG "총알 · 화살 등 각 실험체별로")

  blender -b --factory-startup -P render_prop.py -- --glb <.glb> --out <.png> [--size 256] [--spin 0]

- 가장 긴 축을 화면 가로(오른쪽 = 날아가는 쪽)로 눕히고, 옆에서 조금 위(18°)에서 정사영으로 찍어요
- 색 · 외곽선은 render_er.py 와 같은 툰 재질(make_materials · add_outline)
- 같은 폴더에 <out>.txt: 원래 길이(m) · 축 — 게임에서 크기를 맞출 때 (import_props.py)
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_er as R  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {"glb": "", "out": "", "size": "256", "engine": "EEVEE"}
    for i in range(0, len(argv) - 1, 2):
        opts[argv[i].lstrip("-")] = argv[i + 1]
    if not opts["glb"] or not opts["out"]:
        raise SystemExit("--glb 와 --out 이 필요해요")
    R.import_model(opts["glb"])
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("메시가 없어요")
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = hi - lo
    axis = max(range(3), key=lambda i: size[i])
    center = (lo + hi) / 2
    # 가장 긴 축을 X 로 (빈 부모에 담아 돌려요)
    root = bpy.data.objects.new("prop_root", None)
    bpy.context.scene.collection.objects.link(root)
    for o in bpy.data.objects:
        if o.parent is None and o is not root:
            o.parent = root
    rot = {0: Matrix.Identity(4), 1: Matrix.Rotation(-math.pi / 2, 4, "Z"), 2: Matrix.Rotation(math.pi / 2, 4, "Y")}[axis]
    root.matrix_world = rot @ Matrix.Translation(-center)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    length = max(hi.x - lo.x, 1e-4)
    R.make_materials(meshes, opts["engine"].upper(), "")
    R.add_outline(meshes, length * 0.02)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE" if opts["engine"].upper() == "EEVEE" else "CYCLES"
    px = int(opts["size"])
    sc.render.resolution_x = px
    sc.render.resolution_y = px
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(-25), math.radians(-35))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = length * 1.15
    sc.collection.objects.link(cam)
    sc.camera = cam
    p = math.radians(18)
    cam.location = Vector((0, -math.cos(p), math.sin(p))) * length * 10
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = length * 30
    sc.render.filepath = opts["out"]
    bpy.ops.render.render(write_still=True)
    with open(opts["out"] + ".txt", "w", encoding="utf-8") as f:
        f.write(f"length\t{length:.4f}\naxis\t{'xyz'[axis]}\nmeshes\t{len(meshes)}\n")
    print(f"[er-prop] 끝 {opts['out']} 길이 {length:.3f} m", flush=True)


if __name__ == "__main__":
    main()
