# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 이터널 리턴 3D 모델(.glb · .fbx)을 전투 화면 각도의 2D 그림으로 렌더해요 (블렌더 5.x).

    blender -b -P render_er.py -- --model 모델.glb --out 폴더 [옵션]
    blender -b -P render_er.py -- --model-dir export\\Animator --name Eleven --out 폴더   (몸 · 무기를 골라 합쳐요)

  --model-dir · --name · --skin S000   AnimeStudio er-fix 가 꺼낸 폴더에서 몸(로비 고화질 우선) + 무기(WP_<이름>_<스킨>_R/L_*)를 골라
                          무기는 손의 Weapon_R · Weapon_L 에 붙이고 무기 동작(WPA_…)도 같이 (er_glb.py)

  --views front,back      front = 상대 자리(왼쪽 아래를 봄), back = 내 자리(오른쪽 위를 봄)
  --actions auto          auto = 서 있기 · 기본 공격 · Q W E R · 쓰러짐 을 이름으로 골라요
                          all = 전부, 그 밖에는 정규식
  --size 1024             한 장 크기(정사각형). 서 있을 때 키 ≈ 1024/1.8 ≈ 570px = 1080p 화면 1:1 (12-02 SG: 픽셀 제한 없이 선명하게)
  --thumb 256             확인용 한 장 그림(sheet_*)의 칸 크기
  --pixel 0               0 = 끄기. 숫자를 주면 그 크기의 도트 판(px_NN.png · sheet_px_*.png)도 만들어요
  --engine EEVEE          EEVEE(툰 셰이딩) · CYCLES · WORKBENCH
  --textures 폴더          .glb 에 그림이 안 들어 있을 때 재질 이름으로 찾을 PNG 폴더
  --min-frames 8 --max-frames 12
  --follow-root 1          대시처럼 크게 움직이는 동작은 골반을 따라 카메라를 옆으로 옮겨 제자리처럼 (0 = 끄기)

나오는 것 (폴더/):
  actions.txt                      모델에 든 동작 이름 · 길이 · 고른 자리
  <view>/<자리>/NN.png              본 그림: 매끈한 고해상도(안티에일리어싱, 투명 배경)
  still_<view>.png                 서 있기 첫 장 (선명도 확인용, 본 그림과 같은 크기)
  sheet_<view>.png                 자리마다 한 줄씩 줄인 확인용 (칸 = --thumb)
  frames.json                      sheet 배치 (make_preview.py 가 다시 나눌 때)
"""

import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from er_actions import pick_actions
from er_glb import choose_models, hidden_meshes, prepare

# ---------------------------------------------------------------- 인자


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {
        "model": None,
        "model-dir": "",
        "name": "",
        "skin": "S000",
        "weapon": "",
        "out": None,
        "views": "front,back",
        "actions": "auto",
        "size": "1024",
        "thumb": "256",
        "pixel": "0",
        "engine": "EEVEE",
        "textures": "",
        "min-frames": "8",
        "max-frames": "12",
        "outline": "0.006",
        "follow-root": "1",
    }
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key not in opts:
            raise SystemExit(f"모르는 옵션: {argv[i]}")
        opts[key] = argv[i + 1]
        i += 2
    if not (opts["model"] or (opts["model-dir"] and opts["name"])) or not opts["out"]:
        raise SystemExit("--model (또는 --model-dir 과 --name) 과 --out 이 필요해요")
    return opts


# ---------------------------------------------------------------- 그림 도우미


def load_png(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape(h, w, 4)[::-1].copy()  # 위가 0번 줄


def save_png(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new("tmp_save", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def shrink(arr, factor):
    """확인용으로 줄이기: factor×factor 칸을 알파 곱해서 평균 (가장자리 색이 번지지 않게)."""
    if factor <= 1:
        return arr
    h, w = arr.shape[:2]
    h2, w2 = h // factor, w // factor
    a = arr[: h2 * factor, : w2 * factor].reshape(h2, factor, w2, factor, 4)
    alpha = a[..., 3]
    out = np.zeros((h2, w2, 4), dtype=np.float32)
    asum = alpha.sum(axis=(1, 3))
    out[..., :3] = (a[..., :3] * alpha[..., None]).sum(axis=(1, 3)) / np.maximum(
        asum, 1e-6
    )[..., None]
    out[..., 3] = alpha.mean(axis=(1, 3))
    return out


def to_pixel(arr, scale):
    """고해상도 → 도트: scale×scale 칸 평균(투명 부분은 빼고) 뒤 알파를 0/1 로."""
    h, w = arr.shape[:2]
    h2, w2 = h // scale, w // scale
    a = arr[: h2 * scale, : w2 * scale].reshape(h2, scale, w2, scale, 4)
    alpha = a[..., 3]
    cover = alpha.mean(axis=(1, 3))
    wsum = alpha.sum(axis=(1, 3))
    rgb = (a[..., :3] * alpha[..., None]).sum(axis=(1, 3)) / np.maximum(wsum, 1e-6)[
        ..., None
    ]
    out = np.zeros((h2, w2, 4), dtype=np.float32)
    keep = cover >= 0.45
    out[keep, :3] = rgb[keep]
    out[keep, 3] = 1.0
    return out


def strip(images, gap=2):
    if not images:
        return None
    h = max(i.shape[0] for i in images)
    w = sum(i.shape[1] for i in images) + gap * (len(images) - 1)
    out = np.zeros((h, w, 4), dtype=np.float32)
    x = 0
    for im in images:
        out[: im.shape[0], x : x + im.shape[1]] = im
        x += im.shape[1] + gap
    return out


def stack(rows, gap=4):
    rows = [r for r in rows if r is not None]
    if not rows:
        return None
    w = max(r.shape[1] for r in rows)
    h = sum(r.shape[0] for r in rows) + gap * (len(rows) - 1)
    out = np.zeros((h, w, 4), dtype=np.float32)
    y = 0
    for r in rows:
        out[y : y + r.shape[0], : r.shape[1]] = r
        y += r.shape[0] + gap
    return out


# ---------------------------------------------------------------- 장면


def import_model(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        bpy.ops.import_scene.fbx(
            filepath=path, automatic_bone_orientation=True, ignore_leaf_bones=True
        )
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    shapes = set()
    for a in arms:
        for pb in a.pose.bones:
            if pb.custom_shape:
                shapes.add(pb.custom_shape.name)
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name not in shapes]
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name in shapes:
            o.hide_render = True
    return arms, meshes


def find_texture(folder, mat):
    if not folder or not os.path.isdir(folder):
        return None
    names = []
    for item in mat.get("textures", []) or []:
        dest, _, name = str(item).partition(":")
        names.append((0 if dest == "0" else 1, name))
    for _, name in sorted(names):
        for cand in (name, os.path.splitext(name)[0] + ".png"):
            p = os.path.join(folder, cand)
            if os.path.exists(p):
                return p
    return None


def base_image(mat):
    if not mat.use_nodes:
        return None
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            return node.image
    return None


def make_materials(meshes, engine, tex_folder):
    """툰 느낌: 그림 색 × (빛 2단계). EEVEE 는 Shader to RGB, 나머지는 밝은 확산."""
    done = {}
    for ob in meshes:
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or mat.name in done:
                continue
            img = base_image(mat)
            if img is None:
                p = find_texture(tex_folder, mat)
                if p:
                    img = bpy.data.images.load(p, check_existing=True)
            nt = mat.node_tree if mat.use_nodes else None
            if nt is None:
                mat.use_nodes = True
                nt = mat.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            if img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = img
                tex.interpolation = "Linear"
                color = tex.outputs["Color"]
                alpha = tex.outputs["Alpha"]
            else:
                rgb = nt.nodes.new("ShaderNodeRGB")
                rgb.outputs[0].default_value = (0.75, 0.75, 0.78, 1)
                color = rgb.outputs[0]
                alpha = None
            if engine == "EEVEE":
                diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
                diff.inputs["Color"].default_value = (1, 1, 1, 1)
                s2r = nt.nodes.new("ShaderNodeShaderToRGB")
                nt.links.new(diff.outputs[0], s2r.inputs[0])
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                ramp.color_ramp.interpolation = "CONSTANT"
                ramp.color_ramp.elements[0].position = 0.0
                ramp.color_ramp.elements[0].color = (0.62, 0.6, 0.7, 1)
                ramp.color_ramp.elements[1].position = 0.18
                ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
                nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
                mul = nt.nodes.new("ShaderNodeMix")
                mul.data_type = "RGBA"
                mul.blend_type = "MULTIPLY"
                mul.inputs["Factor"].default_value = 1.0
                nt.links.new(color, mul.inputs["A"])
                nt.links.new(ramp.outputs["Color"], mul.inputs["B"])
                emit = nt.nodes.new("ShaderNodeEmission")
                nt.links.new(mul.outputs["Result"], emit.inputs["Color"])
                shader = emit.outputs[0]
            else:
                # CYCLES · WORKBENCH: 툰 노드가 없어서 "그림색 그대로(빛) + 확산" 을 더해 어둡지 않게
                bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
                nt.links.new(color, bsdf.inputs["Color"])
                emit = nt.nodes.new("ShaderNodeEmission")
                emit.inputs["Strength"].default_value = 0.6
                nt.links.new(color, emit.inputs["Color"])
                add = nt.nodes.new("ShaderNodeAddShader")
                nt.links.new(emit.outputs[0], add.inputs[0])
                nt.links.new(bsdf.outputs[0], add.inputs[1])
                shader = add.outputs[0]
            if (
                alpha is not None
                and img is not None
                and img.depth in (32, 64, 128)
                and img.alpha_mode != "NONE"
            ):
                # 머리카락 끝 같은 알파: 0.5 기준으로 자르기
                cmp = nt.nodes.new("ShaderNodeMath")
                cmp.operation = "GREATER_THAN"
                cmp.inputs[1].default_value = 0.5
                nt.links.new(alpha, cmp.inputs[0])
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(cmp.outputs[0], mix.inputs["Fac"])
                nt.links.new(tr.outputs[0], mix.inputs[1])
                nt.links.new(shader, mix.inputs[2])
                shader = mix.outputs[0]
            nt.links.new(shader, out.inputs["Surface"])
            done[mat.name] = mat


def add_outline(meshes, thickness):
    mat = bpy.data.materials.new("er_outline")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.07, 0.06, 0.1, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    # 뒤집은 껍데기: 카메라 쪽 면(뒷면)은 투명, 건너편 면만 테두리로 보여요
    nt.links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
    nt.links.new(emit.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for ob in meshes:
        ob.data.materials.append(mat)
        mod = ob.modifiers.new("er_outline", "SOLIDIFY")
        mod.thickness = thickness
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.material_offset = len(ob.data.materials) - 1
        mod.material_offset_rim = len(ob.data.materials) - 1


def world_bbox(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            p = mw @ v.co
            lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
            hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
        ev.to_mesh_clear()
    return lo, hi


def anchor_loose_bones(arms, meshes):
    """몸 뼈대에서 Bip001 아래가 아닌데 메시가 붙은 뼈 묶음(아비게일 망토 Root/Helper_dummy/Handle_Main_C/…/Spring_Cape_*)을
    쉬는 자세 기준 가장 가까운 Bip001 뼈 밑으로 옮겨요. 게임에서는 물리(스프링)로 몸을 따라가는데 블렌더에선 Root 에
    남아 몸이 뛰면 망토가 땅까지 늘어났어요 (12-02 SG "무기 · 모델 늘어난 부분"). 옮긴 뼈는 동작 키를 안 쓰고 몸을 그대로 따라가요.
    돌려주는 값: {뼈대 이름: [옮긴 뼈와 그 아래 뼈 이름]}"""
    weighted = {vg.name for ob in meshes for vg in ob.vertex_groups}
    loose = {}
    for arm in arms:
        bones = arm.data.bones
        main = bones.get("Bip001") or bones.get("Bip01")
        if main is None:
            continue  # 무기 뼈대 등
        main_set = {main.name} | {b.name for b in main.children_recursive}
        tops = []
        for b in bones:
            if b.name in main_set or b.parent is None:
                continue
            if not ({b.name} | {d.name for d in b.children_recursive}) & weighted:
                continue
            top = b
            while (
                top.parent is not None
                and top.parent.parent is not None
                and top.parent.name not in main_set
            ):
                top = top.parent
            if top.name not in main_set and top.name not in tops:
                tops.append(top.name)
        # 다른 top 의 아래에 있는 것은 빼요
        tops = [
            t
            for t in tops
            if not any(
                t in {d.name for d in bones[o].children_recursive}
                for o in tops
                if o != t
            )
        ]
        if not tops:
            continue
        bpy.context.view_layer.objects.active = arm
        for o in bpy.context.selected_objects:
            o.select_set(False)
        arm.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm.data.edit_bones
        names = []
        for t in tops:
            e = eb.get(t)
            if e is None:
                continue
            best = min(
                (m for m in main_set if m in eb),
                key=lambda m: (eb[m].head - e.head).length,
            )
            e.use_connect = False
            e.parent = eb[best]
            names.append(t)
            print(f"[er-render] 망토 · 장식 뼈 {t} → {best} 에 붙임", flush=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        loose[arm.name] = sorted(
            {
                n
                for t in names
                for n in [t] + [d.name for d in arm.data.bones[t].children_recursive]
            }
        )
    return loose


def settle_loose(arms, loose):
    """옮긴 뼈는 동작 키 대신 쉬는 자세로 (부모 = 몸을 그대로 따라감)"""
    if not loose:
        return
    for arm in arms:
        for n in loose.get(arm.name, []):
            pb = arm.pose.bones.get(n)
            if pb is not None:
                pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def set_action(arms, action):
    for arm in arms:
        ad = arm.animation_data or arm.animation_data_create()
        for tr in ad.nla_tracks:
            tr.mute = True
        ad.action = action
        if (
            hasattr(ad, "action_slot")
            and hasattr(action, "slots")
            and len(action.slots)
        ):
            slot = next(
                (s for s in action.slots if s.identifier.endswith(arm.name)),
                action.slots[0],
            )
            ad.action_slot = slot


def setup_scene(opts, lo, hi):
    sc = bpy.context.scene
    engine = opts["engine"].upper()
    sc.render.engine = {
        "EEVEE": "BLENDER_EEVEE",
        "CYCLES": "CYCLES",
        "WORKBENCH": "BLENDER_WORKBENCH",
    }[engine]
    if engine == "CYCLES":
        sc.cycles.samples = 48
        sc.cycles.use_denoising = False
    elif engine == "EEVEE":
        sc.eevee.taa_render_samples = 32  # 가장자리 매끈하게
    size = int(opts["size"])
    sc.render.resolution_x = size
    sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.filter_size = 1.5
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    world = bpy.data.worlds.new("er_world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.55, 0.55, 0.6, 1)
        bg.inputs["Strength"].default_value = 0.6 if engine != "EEVEE" else 0.0
    sc.world = world
    sun = bpy.data.objects.new("er_sun", bpy.data.lights.new("er_sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(-25), math.radians(-35))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("er_cam", bpy.data.cameras.new("er_cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    height = max(hi.z - lo.z, 1e-3)
    # 칼 · 스킬 동작이 화면 밖으로 안 나가게 키의 1.8배를 담고, 발은 아래에서 12% 위
    cam.data.ortho_scale = height * 1.8
    return cam, height


def place_camera(cam, view, lo, hi, height):
    # 캐릭터 정면 = -Y. front: 왼쪽 앞에서 비스듬히(상대가 왼쪽 아래 플레이어를 봄)
    # back: 오른쪽 뒤에서(내 실험체가 오른쪽 위 상대를 봄)
    yaw = {"front": -35.0, "back": 145.0}[view]
    pitch = 18.0
    cx = (lo.x + hi.x) / 2
    cy = (lo.y + hi.y) / 2
    target = Vector(
        (cx, cy, lo.z + cam.data.ortho_scale * 0.5 - cam.data.ortho_scale * 0.12)
    )
    dist = height * 10
    y = math.radians(yaw)
    p = math.radians(pitch)
    direction = Vector(
        (math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))
    )
    cam.location = target + direction * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = dist * 3


# ---------------------------------------------------------------- 보이기 · 숨기기
# AnimeStudio er-fix 가 .glb 옆에 쓰는 <모델>.active.json: 처음에 꺼져 있는 메시 · 동작 중에 켜고 끄는 오브젝트


def mesh_path(ob):
    return str(ob.get("erPath") or ob.name.removeprefix("mesh:"))


def rest_visible(ob, side, hidden):
    path = mesh_path(ob)
    if path in hidden:
        return False  # 낮은 LOD · 로비 소품
    if ob.get("erVisible") is not None:
        return bool(ob.get("erVisible"))
    return bool(side["meshVisible"].get(path, True))


def visible_at(ob, side, base, action_name, t):
    """동작의 GameObject 켜기/끄기 곡선(그 메시나 위 오브젝트) 중 하나라도 꺼져 있으면 숨겨요."""
    acts = side["activation"].get(action_name) or {}
    path = mesh_path(ob)
    values = []
    for go_path, keys in acts.items():
        if keys and (path == go_path or path.startswith(go_path + "/")):
            value = keys[0][1]
            for kt, kv in keys:
                if kt <= t + 1e-4:
                    value = kv
                else:
                    break
            values.append(value)
    if not values:
        return base
    return all(v >= 0.5 for v in values)


def apply_visibility(meshes, side, rest, action_name, t):
    for ob in meshes:
        ob.hide_render = not visible_at(ob, side, rest[ob.name], action_name, t)


# ---------------------------------------------------------------- 골반 따라가기
def root_bone(arms):
    best = None
    for arm in arms:
        for pb in arm.pose.bones:
            name = pb.name.lower()
            rank = (
                0
                if ("pelvis" in name or "hips" in name)
                else 1
                if re.search(r"bip0*1$|^root$|cog", name)
                else 2
            )
            key = (rank, -len(pb.bone.children_recursive))
            if best is None or key < best[0]:
                best = (key, arm, pb)
    return (best[1], best[2]) if best else None


def root_pos(rb):
    arm, pb = rb
    return arm.matrix_world @ pb.head


def main():
    opts = parse_args()
    os.makedirs(opts["out"], exist_ok=True)
    if opts["model-dir"]:
        body, attaches = choose_models(opts["model-dir"], opts["name"], opts["skin"])
        if not body:
            raise SystemExit(f"몸 모델을 못 찾았어요: {opts['model-dir']}")
    else:
        body, attaches = opts["model"], []
    if body.lower().endswith(".glb"):
        model_path, side, notes = prepare(
            body, attaches, os.path.join(opts["out"], "_model.glb"), opts["name"] or ""
        )
    else:
        model_path, side, notes = (
            body,
            {"meshVisible": {}, "activation": {}},
            [f"body\t{os.path.basename(body)}"],
        )
    for line in notes:
        print("[er-render] " + line.replace("\t", " "), flush=True)
    arms, meshes = import_model(model_path)
    loose = anchor_loose_bones(arms, meshes)
    notes.append("loose\t" + " ".join(f"{a}:{len(v)}" for a, v in loose.items()))
    paths = [mesh_path(ob) for ob in meshes]
    body_root = next(
        (
            k.split("/")[0] + "/"
            for k in side["meshVisible"]
            if "/" in k and not k.startswith("WP")
        ),
        None,
    )
    hide = hidden_meshes(paths, body_root)
    rest = {ob.name: rest_visible(ob, side, hide) for ob in meshes}
    hidden = [mesh_path(ob) for ob in meshes if not rest[ob.name]]
    sc = bpy.context.scene
    sc.render.fps = 30
    actions = sorted(bpy.data.actions, key=lambda a: a.name)
    names = [a.name for a in actions]
    chosen = pick_actions(
        names,
        opts["actions"],
        prefer=attaches[0][2] if attaches else None,
        weapon=opts["weapon"] or None,
    )
    if opts["actions"] == "auto" and len(chosen) < 4:
        # 이름 규칙으로 자리를 거의 못 찾으면: 남은 동작을 이름 그대로 최대 24개까지 같이 렌더
        picked = {n for _, n in chosen}
        chosen += [(n, n) for n in names if n not in picked][: max(0, 24 - len(chosen))]
    by_name = {a.name: a for a in actions}

    with open(os.path.join(opts["out"], "actions.txt"), "w", encoding="utf-8") as f:
        f.write(f"model\t{os.path.basename(body)}\n")
        f.writelines(n + "\n" for n in notes)
        f.write(
            f"armatures\t{len(arms)}\tmeshes\t{len(meshes)}\tactions\t{len(actions)}\n"
        )
        f.writelines(f"pick\t{slot}\t{name}\n" for slot, name in chosen)
        f.writelines(f"hidden\t{p}\n" for p in hidden)
        for a in actions:
            s, e = a.frame_range
            f.write(f"action\t{a.name}\t{s:g}\t{e:g}\n")

    make_materials(meshes, opts["engine"].upper(), opts["textures"])
    # 서 있는 자세(고른 서 있기 동작 첫 장)로 키를 재요
    idle = next(
        (by_name[n] for s, n in chosen if s == "idle"), actions[0] if actions else None
    )
    if idle and arms:
        set_action(arms, idle)
        sc.frame_set(int(idle.frame_range[0]))
        settle_loose(arms, loose)
    apply_visibility(meshes, side, rest, idle.name if idle else "", 0.0)
    shown = [ob for ob in meshes if not ob.hide_render] or meshes
    lo, hi = world_bbox(shown)
    height = hi.z - lo.z
    add_outline(meshes, height * float(opts["outline"]))
    cam, height = setup_scene(opts, lo, hi)
    size = int(opts["size"])
    thumb_factor = max(1, size // max(1, int(opts["thumb"])))
    pixel = int(opts["pixel"])
    pixel_factor = max(1, size // pixel) if pixel else 0
    mn, mx = int(opts["min-frames"]), int(opts["max-frames"])

    rb = root_bone(arms) if opts["follow-root"] != "0" else None
    if idle and rb:
        set_action(arms, idle)
        sc.frame_set(int(idle.frame_range[0]))
        settle_loose(arms, loose)
        root_rest = root_pos(rb)

    layout = {
        "size": size,
        "cell": size // thumb_factor,
        "gap": 8,
        "row_gap": 16,
        "pixel_cell": (size // pixel_factor) if pixel else 0,
        "gap_px": 2,
        "row_gap_px": 4,
        "views": {},
    }
    for view in [v.strip() for v in opts["views"].split(",") if v.strip()]:
        layout["views"][view] = []
        place_camera(cam, view, lo, hi, height)
        cam_home = cam.location.copy()
        right = cam.matrix_world.to_3x3().col[0].normalized()
        rows_px, rows_thumb = [], []
        for slot, name in chosen:
            action = by_name[name]
            set_action(arms, action)
            start, end = action.frame_range
            length = max(end - start, 1)
            seconds = length / 24.0  # glTF 가져오기는 24fps 로 키를 놓아요
            count = int(min(mx, max(mn, round(seconds * 10))))
            loop = slot == "idle"
            frames = [
                start + length * i / (count if loop else max(count - 1, 1))
                for i in range(count)
            ]
            folder = os.path.join(opts["out"], view, slot)
            os.makedirs(folder, exist_ok=True)
            # 골반이 키의 25% 넘게 옆으로 가는 동작(대시 등)만 카메라가 따라가요. 작은 흔들림은 그대로
            shifts = [0.0] * len(frames)
            if rb and idle:
                for i, fr in enumerate(frames):
                    sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
                    settle_loose(arms, loose)
                    shifts[i] = (root_pos(rb) - root_rest).dot(right)
                if max(abs(x) for x in shifts) < 0.25 * height:
                    shifts = [0.0] * len(frames)
            imgs_px, imgs_thumb = [], []
            for i, fr in enumerate(frames):
                sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
                settle_loose(arms, loose)
                cam.location = cam_home + right * shifts[i]
                apply_visibility(meshes, side, rest, action.name, (fr - start) / 24.0)
                path = os.path.join(folder, f"{i:02d}.png")
                sc.render.filepath = path
                bpy.ops.render.render(write_still=True)
                full = load_png(path)
                if slot == chosen[0][0] and i == 0:
                    save_png(full, os.path.join(opts["out"], f"still_{view}.png"))
                imgs_thumb.append(shrink(full, thumb_factor))
                if pixel:
                    px = to_pixel(full, pixel_factor)
                    save_png(px, os.path.join(folder, f"px_{i:02d}.png"))
                    imgs_px.append(px)
            layout["views"][view].append(
                {"slot": slot, "name": name, "count": len(frames)}
            )
            rows_thumb.append(strip(imgs_thumb, gap=layout["gap"]))
            if pixel:
                rows_px.append(strip(imgs_px, gap=layout["gap_px"]))
            print(f"[er-render] {view} {slot} {name}: {count}장", flush=True)
        cam.location = cam_home
        sheet = stack(rows_thumb, gap=layout["row_gap"])
        if sheet is not None:
            save_png(sheet, os.path.join(opts["out"], f"sheet_{view}.png"))
        if pixel:
            sheet = stack(rows_px, gap=layout["row_gap_px"])
            if sheet is not None:
                save_png(sheet, os.path.join(opts["out"], f"sheet_px_{view}.png"))
    # 한 장 그림(sheet_*)을 다시 칸으로 나눌 때 쓰는 배치 (make_preview.py)
    with open(os.path.join(opts["out"], "frames.json"), "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=1)
    print("[er-render] 끝", flush=True)


if __name__ == "__main__":
    main()
