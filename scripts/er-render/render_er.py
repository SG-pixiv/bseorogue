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
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from er_actions import pick_actions
from er_glb import (
    MOUNT_RIGS,
    FOLLOW_WEAPONS,
    FRAME_IGNORE,
    OWN_WEAPON_NAMES,
    IN_BODY_WEAPONS,
    JUNK_RX,
    KEEP_SPECIAL,
    REST_ANIM,
    choose_models,
    common_attaches,
    dedicated_attaches,
    extra_attaches,
    find_glb,
    hidden_meshes,
    in_body_keep,
    in_body_weapon,
    looks_like_body,
    prepare,
)

# ---------------------------------------------------------------- 인자


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {
        "model": None,
        "model-dir": "",
        "name": "",
        "skin": "S000",
        "weapon": "",
        "common-weapons": "auto",
        "dedicated-weapons": "auto",
        "attach": "",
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
        # 12-18: "er" = ER 그림 9장으로 칠하기(make_er_toon) + 부위 색 테두리. 빈 값 = 예전 칠하기 (그림 1장)
        # 12-18 SG "견본이확실히 낫네 견본으로 가자": 기본이 ER 칠하기 (예전 칠하기는 --shading toon)
        "shading": "er",
        "follow-root": "1",
        # 동작이 화면 밖으로 나가면(점프 · 긴 무기 · 쓰러짐) 그 방향만 그림을 키워요. 1 m 당 픽셀은 그대로라
        # 게임 크기는 안 바뀌어요. 최대 배수 (0 이면 안 키움, 12-03 91명 검수: 31명 중 25명이 가장자리에 잘림)
        "fit": "2",
        # 자리 · 동작을 직접 정하기 (12-04 보스 · 야생동물 · 루미: 이름 규칙이 실험체와 달라요)
        # 예: "idle=Wolf_01_wait,attack=Wolf_01_atk01,q=Wolf_01_skill01,death=Wolf_01_death"
        # "procedural" 이면 동작 없는 물체(감마)에 몸 전체 동작을, "procedural-prop" 이면 떠 있는 물건
        # (코렐라인 W 거울)에 떠 있기 · 나타나기 · 공격을 만들어요 (make_procedural)
        "slots": "",
        # 12-10 SG "실험체 선택창에서 얼굴이 안 보여": pick = 고르기 화면 한 장 (서 있기 첫 장만, 얼굴 쪽에서).
        # 얼굴 방향은 얼굴 메시 가운데 - 머리 뼈 (find_facing). pick-turn = 얼굴이 화면 왼쪽으로 돌아간 각도
        "still-only": "0",
        "pick-turn": "28",
        "pick-yaw": "",
        # 12-17 SG "상대팀으로 나오는 실험체들이 제대로 앞을 보고 있는지 (얼굴이 보이는지)": 앞모습(상대 자리) 카메라 yaw.
        # 빈칸 = 35° 그대로, 숫자 = 그 각도, auto = 서 있기 첫 장 얼굴이 35° 카메라에서 70° 넘게 돌아가 있으면
        # 얼굴 방향 기준으로 35° 자리 (보통 실험체가 정면을 볼 때와 같은 모습)
        "front-yaw": "",
        # 12-17 SG "이안도 변신 전 후 모습이 있어 R 을 통해 변하게": 몸 모델 파일 이름 정규식 (예: Ghost → Lyanh_Ghost)
        "body": "",
        # 12-17 SG "보스도 렌더링 확인": 위클라인 Q · W · R · 쓰러짐은 몸이 서 있기 바닥보다 0.9 ~ 2.2 m 낮게 움직여서
        # 그림이 땅 밑으로 반쯤 들어갔어요. auto = 동작에서 가장 낮은 꼭짓점이 서 있기 첫 장 바닥보다 키의 3% 넘게
        # 내려가면 땅 밑으로 들어간 장만 들어간 만큼 올려요(카메라를 내려요). 자리 이름 목록(q,w,r)이면 그 자리만
        "lift": "",
        # 12-18 SG "기본지급 소총 등이아닌 모델링에 포함된 자기무기": 몸 모델 안 자기 무기 메시 끝 이름 정규식.
        # 주면 그 메시를 보이게 하고 공용 무기는 안 붙여요 (er_glb.IN_BODY_WEAPONS 에 그 실험체를 넣는 것과 같아요, 시험용)
        "own-weapon": "",
        # 12-18: 로비 모델(L_ · V_)의 자기 무기는 전투 동작이 안 움직이는 로비 뼈에 붙어 있어서 바닥 · 공중에 떠요.
        # 이 정규식(메시 끝 이름)에 맞는 메시는 로비 서 있기(<이름>_Lobby_idle) 첫 장에서 쥔 그대로 굳혀서 가까운 손에
        # 붙여요 (손이 멀면 등뼈에: 타지아처럼 떠 있는 무기). follow_weapons
        "weapon-follow": "",
        # 붙일 뼈를 직접 (예: "Bip001 R Hand"). 빈칸 = 가까운 손
        "follow-bone": "",
        # 12-18 SG "캐릭터 선택창에서 각자 중앙에 … 비스듬하게 서있어서 떠보인다": lobby = 서 있기 자리를 로비 서 있기
        # (<이름>_Lobby_idle, ER 실험체 고르기 화면 자세)로. 고르기 한 장(--views pick --pick-turn 0)용
        "pose": "",
        # 12-18 SG "나딘은 왜 저포즈야?": 로비 서 있기 첫 장이 기지개 · 기타 들기 · 몸 돌리기 같은 몸짓 한가운데인 실험체가
        # 있어요 (나딘 · 아야 · 현우 · 하트 · 시셀라 · 로지). "calm" = 동작 전체 24장 중 가장 '평소에 서 있는' 장
        # (뼈 위치가 가운데값에 가장 가깝고 손이 머리 아래)을 골라 그 장으로 키 재기 · 얼굴 방향 · 찍기를 해요. 빈 값 = 첫 장
        "pose-frame": "",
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
    if opts["own-weapon"]:
        IN_BODY_WEAPONS[(opts["name"] or "").lower()] = (opts["own-weapon"], ())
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
    REST.clear()
    REST.update({o.name: o.matrix_basis.copy() for o in bpy.data.objects})
    return arms, meshes


# 가져온 직후 오브젝트 자리 (동작에 자기 칸이 없는 오브젝트를 되돌릴 때)
REST = {}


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


# 12-18 SG "왜이렇게 실험체들이 이리에서보는거랑다르게 밋밋해보이지": ER 재질은 그림 9장을 써요
# (기본 · Shade 그림자 색 · ShadowMask 늘 그늘 · SpColor/SpMask 광택 · Matcap/MatcapMask 금속 반사 · Outline 테두리).
# --shading er 는 이 그림들을 다 써서 ER 툰 셰이더처럼 칠해요. 빛 계산을 노드로 직접 해서(카메라 기준 고정 빛)
# EEVEE · CYCLES 가 같은 그림이 나와요 (조명 · 월드 영향 없음)
ER_LIGHT_CAM = (-0.42, 0.55, 0.72)  # 카메라 기준 빛: 왼쪽 위 앞 (카메라 공간 +Z = 카메라 쪽)
ER_SHADE_AT = 0.5  # 반 램버트(0~1)가 이 아래면 그늘
ER_SOFT = 0.03  # 그늘 경계 부드러움
ER_SPEC_POW = 24.0
ER_MATCAP = 0.45
ER_RIM = (0.18, 0.70)  # 림 라이트 세기 · 시작 (1 − N·V)


def er_images(mat):
    """재질 extras 의 그림 이름 → 쓰임새별 bpy 이미지 (glTF 가져오기가 넣어 둔 것)"""
    names = []
    for item in mat.get("textures", []) or []:
        names.append(str(item).partition(":")[2])
    main = mat.get("mainTexture")
    found = {}

    def img_of(name):
        stem = os.path.splitext(name)[0]
        for cand in (name, stem):
            im = bpy.data.images.get(cand)
            if im is not None:
                return im
        for im in bpy.data.images:
            if os.path.splitext(im.name)[0] == stem:
                return im
        return None

    for name in names + ([main] if main else []):
        if not name:
            continue
        low = os.path.splitext(name)[0].lower()
        key = None
        if low.endswith("_shadowmask"):
            key = "shadowmask"
        elif low.endswith("_shade"):
            key = "shade"
        elif low.endswith("_spcolor"):
            key = "spcolor"
        elif low.endswith("_spmask"):
            key = "spmask"
        elif low.endswith("_matcapmask"):
            key = "matcapmask"
        elif low.endswith("_matcap") or "matcap" in low:
            key = "matcap"
        elif low.endswith("_outline"):
            key = "outline"
        if key and key not in found:
            im = img_of(name)
            if im is not None:
                found[key] = im
    return found


def make_er_toon(meshes, tex_folder):
    """ER 툰 재질: 기본 ↔ Shade 를 (반 램버트 × ShadowMask) 로 나누고, 광택 · 금속 반사 · 림 라이트를 더해 빛 없이(Emission) 그려요.
    얼굴 · 눈 · 눈썹은 그늘을 거의 안 넣어요 (ER 도 얼굴은 밝게). 돌려주는 것: 재질 이름 → 기본 그림 (테두리 색에 써요)"""
    base_of = {}
    done = set()
    for ob in meshes:
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or mat.name in done:
                continue
            done.add(mat.name)
            img = base_image(mat)
            if img is None:
                p = find_texture(tex_folder, mat)
                if p:
                    img = bpy.data.images.load(p, check_existing=True)
            maps = er_images(mat)
            nt = mat.node_tree if mat.use_nodes else None
            if nt is None:
                mat.use_nodes = True
                nt = mat.node_tree
            nt.nodes.clear()
            N = nt.nodes.new
            L = nt.links.new
            out = N("ShaderNodeOutputMaterial")
            uv = N("ShaderNodeUVMap")

            def tex(image, non_color=False):
                t = N("ShaderNodeTexImage")
                t.image = image
                t.interpolation = "Linear"
                if non_color:
                    try:
                        image.colorspace_settings.name = "Non-Color"
                    except Exception:
                        pass
                L(uv.outputs["UV"], t.inputs["Vector"])
                return t

            def math(op, a, b=None, clamp=False):
                m = N("ShaderNodeMath")
                m.operation = op
                m.use_clamp = clamp
                if isinstance(a, (int, float)):
                    m.inputs[0].default_value = a
                else:
                    L(a, m.inputs[0])
                if b is not None:
                    if isinstance(b, (int, float)):
                        m.inputs[1].default_value = b
                    else:
                        L(b, m.inputs[1])
                return m.outputs[0]

            def mix(fac, a, b, blend="MIX"):
                m = N("ShaderNodeMix")
                m.data_type = "RGBA"
                m.blend_type = blend
                if isinstance(fac, (int, float)):
                    m.inputs["Factor"].default_value = fac
                else:
                    L(fac, m.inputs["Factor"])
                for sock, v in (("A", a), ("B", b)):
                    if isinstance(v, tuple):
                        m.inputs[sock].default_value = v
                    else:
                        L(v, m.inputs[sock])
                return m.outputs["Result"]

            if img is not None:
                base_t = tex(img)
                base = base_t.outputs["Color"]
                alpha = base_t.outputs["Alpha"]
            else:
                rgb = N("ShaderNodeRGB")
                rgb.outputs[0].default_value = (0.75, 0.75, 0.78, 1)
                base, alpha = rgb.outputs[0], None
            base_of[mat.name] = img
            low = mat.name.lower()
            flat = any(k in low for k in ("eye", "brow", "mouth", "teeth", "tooth"))
            face = "face" in low
            # 카메라 공간 법선 · 반 램버트
            geo = N("ShaderNodeNewGeometry")
            vt = N("ShaderNodeVectorTransform")
            vt.vector_type = "NORMAL"
            vt.convert_from = "WORLD"
            vt.convert_to = "CAMERA"
            L(geo.outputs["Normal"], vt.inputs["Vector"])
            ncam = vt.outputs["Vector"]
            ldir = N("ShaderNodeCombineXYZ")
            lx, ly, lz = ER_LIGHT_CAM
            ln = (lx * lx + ly * ly + lz * lz) ** 0.5
            ldir.inputs[0].default_value, ldir.inputs[1].default_value, ldir.inputs[2].default_value = lx / ln, ly / ln, lz / ln
            dot = N("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            L(ncam, dot.inputs[0])
            L(ldir.outputs[0], dot.inputs[1])
            half = math("MULTIPLY_ADD", dot.outputs["Value"], 0.5)
            half.node.inputs[2].default_value = 0.5
            lit = half
            if "shadowmask" in maps:
                sm = tex(maps["shadowmask"], non_color=True)
                lit = math("MULTIPLY", lit, sm.outputs["Color"])
            if flat:
                color = base
            else:
                at = ER_SHADE_AT * (0.45 if face else 1.0)
                step = math("SUBTRACT", lit, at - ER_SOFT)
                step = math("DIVIDE", step, 2 * ER_SOFT, clamp=True)
                if "shade" in maps:
                    shade = tex(maps["shade"]).outputs["Color"]
                else:
                    shade = mix(1.0, base, (0.62, 0.58, 0.68, 1.0), "MULTIPLY")
                color = mix(step, shade, base)
                # 광택: N·H (정사영 카메라라 V = +Z) ^ 세기, SpMask × SpColor
                if "spmask" in maps:
                    hv = N("ShaderNodeCombineXYZ")
                    hx, hy, hz = lx / ln, ly / ln, lz / ln + 1.0
                    hn = (hx * hx + hy * hy + hz * hz) ** 0.5
                    hv.inputs[0].default_value, hv.inputs[1].default_value, hv.inputs[2].default_value = hx / hn, hy / hn, hz / hn
                    ndh = N("ShaderNodeVectorMath")
                    ndh.operation = "DOT_PRODUCT"
                    L(ncam, ndh.inputs[0])
                    L(hv.outputs[0], ndh.inputs[1])
                    spec = math("POWER", math("MAXIMUM", ndh.outputs["Value"], 0.0), ER_SPEC_POW)
                    spec = math("GREATER_THAN", spec, 0.35)
                    spm = tex(maps["spmask"], non_color=True).outputs["Color"]
                    spec = math("MULTIPLY", spec, spm)
                    spcol = tex(maps["spcolor"]).outputs["Color"] if "spcolor" in maps else base
                    color = mix(spec, color, spcol, "ADD")
                # 금속 반사: 카메라 법선 xy → 맷캡 그림, MatcapMask 만큼 더해요
                if "matcap" in maps and "matcapmask" in maps:
                    sep = N("ShaderNodeSeparateXYZ")
                    L(ncam, sep.inputs[0])
                    cuv = N("ShaderNodeCombineXYZ")
                    L(math("MULTIPLY_ADD", sep.outputs[0], 0.5), cuv.inputs[0])
                    L(math("MULTIPLY_ADD", sep.outputs[1], 0.5), cuv.inputs[1])
                    mc = N("ShaderNodeTexImage")
                    mc.image = maps["matcap"]
                    mc.extension = "EXTEND"
                    L(cuv.outputs[0], mc.inputs["Vector"])
                    mm = tex(maps["matcapmask"], non_color=True).outputs["Color"]
                    color = mix(math("MULTIPLY", mm, ER_MATCAP), color, mc.outputs["Color"], "ADD")
                # 림 라이트: 가장자리(1 − N·V)가 시작값을 넘는 곳, 빛 쪽만
                sep2 = N("ShaderNodeSeparateXYZ")
                L(ncam, sep2.inputs[0])
                fres = math("SUBTRACT", 1.0, sep2.outputs[2])
                rim = math("SUBTRACT", fres, ER_RIM[1])
                rim = math("DIVIDE", rim, 0.12, clamp=True)
                rim = math("MULTIPLY", rim, step)
                rim = math("MULTIPLY", rim, ER_RIM[0])
                color = mix(rim, color, (1.0, 0.97, 0.92, 1.0), "SCREEN")
            emit = N("ShaderNodeEmission")
            L(color, emit.inputs["Color"])
            shader = emit.outputs[0]
            if alpha is not None and img is not None and img.depth in (32, 64, 128) and img.alpha_mode != "NONE":
                cmp = math("GREATER_THAN", alpha, 0.5)
                tr = N("ShaderNodeBsdfTransparent")
                mx = N("ShaderNodeMixShader")
                L(cmp, mx.inputs["Fac"])
                L(tr.outputs[0], mx.inputs[1])
                L(shader, mx.inputs[2])
                shader = mx.outputs[0]
            L(shader, out.inputs["Surface"])
    return base_of


def add_outline_er(meshes, thickness, base_of):
    """ER 처럼 테두리 색 = 그 부위 기본 색을 어둡게 (재질마다 테두리 재질 하나, Solidify 재질 칸 밀기)"""
    made = {}
    for ob in meshes:
        mats = [s.material for s in ob.material_slots]
        if not mats:
            continue
        n = len(mats)
        for m in mats:
            key = m.name if m else ""
            if key not in made:
                om = bpy.data.materials.new("er_outline_" + key)
                om.use_nodes = True
                nt = om.node_tree
                nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                emit = nt.nodes.new("ShaderNodeEmission")
                img = base_of.get(key)
                if img is not None:
                    t = nt.nodes.new("ShaderNodeTexImage")
                    t.image = img
                    uvn = nt.nodes.new("ShaderNodeUVMap")
                    nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])
                    mul = nt.nodes.new("ShaderNodeMix")
                    mul.data_type = "RGBA"
                    mul.blend_type = "MULTIPLY"
                    mul.inputs["Factor"].default_value = 1.0
                    nt.links.new(t.outputs["Color"], mul.inputs["A"])
                    mul.inputs["B"].default_value = (0.28, 0.24, 0.3, 1.0)
                    nt.links.new(mul.outputs["Result"], emit.inputs["Color"])
                else:
                    emit.inputs["Color"].default_value = (0.07, 0.06, 0.1, 1)
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
                nt.links.new(emit.outputs[0], mix.inputs[1])
                nt.links.new(tr.outputs[0], mix.inputs[2])
                nt.links.new(mix.outputs[0], out.inputs["Surface"])
                made[key] = om
        for m in mats:
            ob.data.materials.append(made[m.name if m else ""])
        mod = ob.modifiers.new("er_outline", "SOLIDIFY")
        mod.thickness = thickness
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.material_offset = n
        mod.material_offset_rim = n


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


def mesh_points(ob, dg=None):
    """평가된(동작 · 모디파이어 적용) 월드 좌표 꼭짓점 (N, 3)"""
    dg = dg or bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(n, 3)
    mw = np.array(ev.matrix_world)
    return co @ mw[:3, :3].T + mw[:3, 3]


def world_bbox(meshes, trim=0.5):
    """보이는 메시 상자. 양 끝 trim% 꼭짓점은 빼요 (하트 사탕 · 펜리르 꼬리처럼 혼자 멀리 떨어진 몇 개 때문에
    키가 두 배가 되던 것, 12-02)"""
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [mesh_points(ob, dg) for ob in meshes]
    pts = [p for p in pts if len(p)]
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 1))
    allp = np.concatenate(pts)
    lo = np.percentile(allp, trim, axis=0) if trim else allp.min(axis=0)
    hi = np.percentile(allp, 100 - trim, axis=0) if trim else allp.max(axis=0)
    return Vector(lo.tolist()), Vector(hi.tolist())


# 몸 메시 (끝 이름): Hart_01_Body · YuMin_000_Face · Fennir_000_Body02 · Isaac_S000_LOD1 같은 한 덩어리는 가장 큰 것
CORE_RX = re.compile(r"(?i)(^|_)(body|face|hair|head)(_?\d+)?$")
# 동작 켜기 곡선과 상관없이 늘 숨기는 메시 이름 (tidy_parts 가 채워요)
FORCE_HIDE = set()
# anchor_loose_bones 가 몸 뼈 밑으로 옮긴 뼈 {뼈대: [뼈]} — 몸 뼈대 상자에서는 빼요 (펜리르 TailEcc 꼬리가 15m 옆)
MOVED = {}
# 캐릭터별로 늘 숨기는 로비 소품 (모델 이름 소문자 → 메시 끝 이름 정규식). 몸 옆에 떠 있어서 규칙으로 못 거르는 것만
HIDE_PARTS = {
    "xuelin": r"(?i)_cup$",  # 로비에서 들고 있는 찻잔, 레이피어 자세에선 허리 옆에 떠 있어요
    "yumin": r"(?i)_cloud_\d+$",  # 로비 구름, PC 모델에선 몸 바로 옆 땅에 있어서 떨어짐 규칙에 안 걸려요 (12-02 밤)
    # 게이밍 의자 (SG 11:12 "감정 표현 모션일 테니 없는 걸로") · 풍선껌(12-04: 몸이 아닌 모델 노드에 붙어서 머리 위 30cm 에 떠요)
    "niah": r"(?i)_(chair|gum)$",
    # 12-04 알론소: 로비 모델 발밑 빨간 캔 2개(Alonso_000_Can_00 · _03, 로비 소품)
    "alonso": r"(?i)^Alonso_000_Can_\d+$",
    # 로비 모델의 기계 석궁 2개(쉬는 자세라 하나는 발밑에 놓임) — 게임 석궁(WP_Justyna_S000_SP02/SP03_Crossbow)을 따로 붙여요
    # (게임 석궁도 같은 메시 이름일 수 있어서 몸 모델 경로(L_Justyna/…)일 때만: "path:" 면 전체 경로로 찾아요)
    "justyna": r"path:(?i)^(V_Justyna/)?L_Justyna/.*/wp0[12]_special_justyna",
    # 12-03 91명 렌더 검수: 매그너스 오토바이(궁극기 탈것, 서 있기에서도 다리 사이에 있음) · 발밑 소품,
    # 자히르 로비 초승달 칼날 2개(몸 둘레를 멀리 돌아서 캐릭터가 작아짐)
    "magnus": r"path:(?i)/Magnus_bike_01(/|$)|/Weapon_Special_Magnus_01$",
    "zahir": r"path:(?i)/Weapon_Special_Zahir_02/",
    # 세레스 로비 다과 탁자 · 인형(Lucia_000_Item) · 회중시계 — 모든 동작에서 몸 앞을 가려요 (12-03 91명 검수)
    "seres": r"(?i)^(Lucia_000_Item|Seres_000_Item_Alpha|Seres_000_PoketWatch)$",
    # 12-04 검수: 비형 발밑 주황 공 더미(스킬 W 소품, 서 있을 때도 바닥에 남음)
    "bihyung": r"(?i)^Bihyung_000_Item$",
}

# 스킨 진화 로비 몸에 같이 든 소품 ("<모델 이름>_<스킨>" 소문자 → 메시 끝 이름 정규식). 12-10 SG "전체 캐릭터가 바닥에 붙어있는지 ·
# 무기가 제대로" 검수: 큰 소품이 몸을 가리거나(아비게일 해변 판 · 비앙카 관 · 하트 앰프 · 이바 튜브 · 엠마 별 · 일레븐 받침대),
# 바닥에 꽂힌 무기 때문에 발이 떠 보였어요(블레어 글레이브). 바바라 우주 헬멧 유리는 투명 그림이 까맣게 찍혀서 숨겨요
SKIN_HIDE_PARTS = {
    "hart_s004": r"(?i)^Hart_S004_Amp",
    "barbara_s002": r"(?i)^Barbara_S002_Body_Alpha_0[12]$",
    # 비앙카 S005: 관 · 유령. 1차 뒤에도 흰 유령이 몸을 덮음 → 반투명 유령 메시(_Alpha · _Body_Alpha)도
    "bianca_s005": r"(?i)^Bianca_S005_(Coffin|LOD1_Ghost|Alpha$|Body_Alpha$)",
    "abigail_s003": r"(?i)^Abigail_S003_(Bg|Table|WaterMelron_Part|Hat)$",
    "blair_s002": r"(?i)^(Blair_S002_Weapon_Glaive|Wp_Special_Blair_S002_(Glave_0\d|Chair|Pen|Rotulus|Cartridge))$",
    # 엠마 S004 로비 소품은 이름에 접두사가 없어요 (Card_B · Shell_B · Starfish_B · Seal · Gull · EventHat, final-1210 actions.txt)
    "emma_s004": r"(?i)^(Emma_S004_(LOD1_)?)?(Card|Fish|Gull|Seal|Shell\d?|Star|StarStick|Star_Stick|Starfish|EventHat|Hat)(_[A-Z0-9]+)?$",
    "eva_s004": r"(?i)^Eva_S004_(BeachBall|Basket|Clam|Juice|PicnicBlanket|PicnicMat|Starfish|Tube)$",
    "eleven_s004": r"(?i)^FX_FBX_Eleven_S004_Prop_0\d$",
    "cathy_s004": r"(?i)^Cathy_S004_Weapon$",
    # 12-10 2차 (전체 스킨 견본): 매그너스 컨테이너 · 리 다이린 호박 시종 · 쇠공 · 로지 탁자 · 프리야 꽃 · 아이작 의자 · 츠바메 동전 · 수박 · 의자
    "magnus_s005": r"(?i)^Magnus_S005_Container$",
    # 헤이즈 S002 · S006: 돈다발 탁자 · 총 가방 · 의자 · 아이스박스 (too-big 다시 렌더 뒤에도 그대로)
    "haze_s002": r"(?i)^Wp_Special_Haze_S002_(01|02|Cchair_02|Chair|Chair_Alpha|IceBox)$",
    "haze_s006": r"(?i)^Haze_S006_(AsuultRifle|Guncase|Item_Cash|Item_Chip|MGL|Table|LOD1_Rest\w*)$",
    "lidailin_s007": r"(?i)^LIDailin_S007_(JackOServernt_\d+|ballandchain)$",
    "rozzi_s003": r"(?i)^Wp_Special_Rozzi_S003$",
    "priya_s003": r"(?i)^Priya_S003_Flower_\d+$",
    "isaac_s002": r"(?i)^Isaac_S002_Chair",
    "tsubame_s001": r"(?i)^WPL_Tsubame_S001_Coin$",
    "tsubame_s002": r"(?i)^(Tsubame_S002_Watermelon\w*|WP_Tsubame_S002_SP04_Rest_Chair|Wp_Special_Tsubame_S002_Ball)$",
}


# 흔들림 물리로 늘어지는 머리 뼈 (게임은 물리, 렌더는 물리가 없어서 쉬는 자세로 옆에 뻣뻣하게 뻗어요).
# 모델 이름 소문자 → (뼈 이름 정규식, 세기 0~1, 바깥쪽, 앞쪽). 그 뼈들이 아래 + 몸 바깥(이름의 L · R 쪽) + 앞을 향하게
# Damped Track 을 걸어요 (12-04 니키 땋은 머리: 곧장 아래면 등 뒤에 숨어서 SG "머리카락 보이게").
# 3ds Max 뼈라 사슬 방향(다음 뼈 쪽)이 뼈의 X 축 (블렌더 뼈 Y 축이 아님)
# 12-11 SG "세레스랑 리다이린 모델링 오류 · 펜리르도 확인": 리 다이린 뒷머리 · 리본(Rebon) 사슬은 서 있기에 키가 없어 판처럼 뻗고,
# → 아래 · 뒤로 늘어뜨려요. (펜리르 코트 자락 · 꼬리도 해 봤지만 더 나빠져서 뺐어요, 아래 12-17)
# 한 실험체에 여러 규칙이면 목록으로 (뒤쪽 = 앞쪽 값이 음수)
DROOP = {
    "nicky": (r"^Bone B[LR] sprig hair_0[2-6]$", 0.85, 0.45, 0.15),
    "lidailin": [
        (r"^Bone_B[CLR]\d*_Hair_0[1-5]$", 0.85, 0.2, -0.25),
        (r"^Bone_[LR]_Rebon_0[1-7]$", 0.85, 0.35, -0.2),
    ],
    # 펜리르 (12-11 → 12-17 뺌): 코트 자락을 아래로 당기면 TRACK_X · TRACK_Y 둘 다 날개처럼 옆으로 펴져요.
    # 규칙 없는 지금 그림이 자락이 더 자연스럽게 내려와서 그대로 둬요 (꼬리도 규칙 없이 뒤로 늘어져 보여요)
}
SIDE_RX = re.compile(r"(?:^|[ _])B?([LR])(?:[ _]|$)")


def body_frame(arm):
    """쉬는 자세의 몸 앞 · 오른쪽 방향 (월드, 수평). 발 → 발끝 = 앞, 왼 허벅지 → 오른 허벅지 = 오른쪽"""
    bones = arm.data.bones
    mw = arm.matrix_world

    def at(n):
        b = bones.get(n)
        return mw @ b.head_local if b else None

    lt, rt = at("Bip001 L Thigh"), at("Bip001 R Thigh")
    feet = [(at(f"Bip001 {s} Foot"), at(f"Bip001 {s} Toe0")) for s in "LR"]
    if lt is None or rt is None or any(f is None or t is None for f, t in feet):
        return None
    right = rt - lt
    fwd = sum(((t - f) for f, t in feet), Vector())
    right.z = fwd.z = 0
    if right.length < 1e-6 or fwd.length < 1e-6:
        return None
    return fwd.normalized(), right.normalized()


def droop_bones(arms, name):
    """DROOP 뼈에 아래(+ 바깥 · 앞)를 향하는 Damped Track. 건 뼈 수"""
    spec = DROOP.get((name or "").lower())
    if not spec:
        return 0
    specs = spec if isinstance(spec, list) else [spec]
    return sum(_droop_one(arms, s, i) for i, s in enumerate(specs))


def _droop_one(arms, spec, group):
    rx, power, out, ahead = re.compile(spec[0]), spec[1], spec[2], spec[3]
    axis = spec[4] if len(spec) > 4 else "TRACK_X"
    n = 0
    targets = {}
    for arm in arms:
        frame = body_frame(arm)
        for pb in arm.pose.bones:
            if not rx.search(pb.name):
                continue
            side = SIDE_RX.search(pb.name)
            sign = {"L": -1.0, "R": 1.0}.get(side.group(1) if side else "", 0.0)
            key = (arm.name, sign)
            if key not in targets:
                d = Vector((0.0, 0.0, -1.0))
                if frame:
                    fwd, right = frame
                    d = d + right * (out * sign) + fwd * ahead
                t = bpy.data.objects.new(f"ER_Down_{group}_{len(targets)}", None)
                bpy.context.scene.collection.objects.link(t)
                t.location = d.normalized() * 1000.0
                targets[key] = t
            c = pb.constraints.new("DAMPED_TRACK")
            c.target = targets[key]
            c.track_axis = axis
            c.influence = power
            n += 1
    bpy.context.view_layer.update()
    return n


def body_tops(arm):
    """몸 뼈대 맨 위 뼈들. Bip001 뼈가 있으면 그것, 뼈대 오브젝트 이름이 Bip001 이면(glTF 가 Bip001 마디를 뼈대로 만듦)
    부모 없는 뼈들. 몸 뼈대가 아니면 []"""
    b = arm.data.bones.get("Bip001") or arm.data.bones.get("Bip01")
    if b is not None:
        return [b.name]
    if re.fullmatch(r"Bip0*1(\.\d+)?", arm.name) or arm.data.bones.get("Bip001 Pelvis"):
        return [x.name for x in arm.data.bones if x.parent is None]
    return []


def skeleton_box(arms):
    """몸 뼈대(Bip001 아래) 뼈 머리 · 꼬리 위치 상자. 메시에 혼자 멀리 떨어진 꼭짓점이 많아도(펜리르 꼬리) 흔들리지 않아요"""
    pts = []
    for arm in arms:
        mw = arm.matrix_world
        moved = set(MOVED.get(arm.name, []))
        for top in body_tops(arm):
            main = arm.pose.bones[top]
            for pb in [main, *main.children_recursive]:
                if pb.name not in moved:
                    pts += [mw @ pb.head, mw @ pb.tail]
    if not pts:
        return None
    a = np.array([tuple(p) for p in pts])
    return Vector(a.min(axis=0).tolist()), Vector(a.max(axis=0).tolist())


def core_meshes(meshes):
    shown = [ob for ob in meshes if not ob.hide_render]
    core = [ob for ob in shown if CORE_RX.search(mesh_path(ob).split("/")[-1])]
    return core or ([max(shown, key=lambda o: len(o.data.vertices))] if shown else [])


def body_box(meshes, arms):
    """몸 상자: 뼈대 상자가 있으면 그것(머리 꼭대기 · 발끝 조금 넓혀서), 없으면 몸 메시 상자(양 끝 2% 빼고)"""
    sk = skeleton_box(arms)
    if sk is not None:
        lo, hi = sk
        h = max(hi.z - lo.z, 1e-3)
        return lo - Vector((0.1, 0.1, 0.05)) * h, hi + Vector((0.1, 0.1, 0.1)) * h
    core = core_meshes(meshes)
    return world_bbox(core, trim=2.0) if core else None


def tidy_parts(meshes, rest, arms, name="", skin="S000"):
    """서 있기 첫 장에서 몸 상자를 재고, 몸에서 떨어진 것(옆 · 머리 위 · 발보다 아래에만 있는 것)을 숨겨요
    (설린 칼 · 컵이 6m 옆, 유민 구름이 땅 아래, 헨리 머리 위 나뭇잎 · 소품, 12-02). 숨긴 것 [(경로, 이유)]"""
    notes = []
    rules = [HIDE_PARTS.get(name.lower())]
    if skin and skin.upper() != "S000":
        rules.append(SKIN_HIDE_PARTS.get(f"{name}_{skin}".lower()))
    for rx in [r for r in rules if r]:
        whole = rx.startswith("path:")
        if whole:
            rx = rx[len("path:") :]
        for ob in meshes:
            target = mesh_path(ob) if whole else mesh_path(ob).split("/")[-1]
            if not ob.hide_render and re.search(rx, target):
                rest[ob.name] = False
                FORCE_HIDE.add(ob.name)
                ob.hide_render = True
                notes.append((mesh_path(ob), "로비 소품"))
    box = body_box(meshes, arms)
    if box is None:
        return notes
    clo, chi = box
    core = set(core_meshes(meshes))
    h = max(chi.z - clo.z, 1e-3)
    side_m = up_m = 0.15 * h
    roots = [mesh_path(o).split("/")[0] for o in core]
    body_root = max(set(roots), key=roots.count) if roots else ""
    keep_rx = KEEP_SPECIAL.get((name or "").lower())
    own_rx = IN_BODY_WEAPONS.get((name or "").lower(), (None,))[0]
    for ob in [o for o in meshes if not o.hide_render and o not in core and o.name not in MOUNTED]:
        lo, hi = world_bbox([ob], trim=0.0)
        far = (
            lo.x > chi.x + side_m
            or hi.x < clo.x - side_m
            or lo.y > chi.y + side_m
            or hi.y < clo.y - side_m
            or lo.z > chi.z + up_m
        )
        below = hi.z < clo.z + 0.05 * h
        # 스킨 진화(12-10): 로비 무대 · 방 · 상자처럼 몸을 둘러싼 큰 물건 (헤이즈 · 하트 · 히스이 진화 스킨의 로비 몸에 같이 들었어요,
        # 키보다 훨씬 커서 그림이 4096 을 넘었어요). 기본 스킨 렌더는 12-04 검수 그대로 두려고 스킨 진화만
        size = hi - lo
        huge = skin != "S000" and (max(size.x, size.y) > 1.5 * h or size.z > 1.35 * h)
        # 12-19 스킨 진화 검수: 바닥에 놓인 로비 소품 (니키 토끼 인형 · 버니스 독수리 · 일레븐 셀카봉 · 이바 접시 ·
        # 하트 스피커 · 로지 카트 · 리 다이린 징). 몸 모델 안(손에 붙인 무기 · 따라가는 무기 · 지킨 Wp_Special 아님)이고,
        # 몸 뼈(Bip001)에 안 붙었고, 바닥에 닿고 허리보다 낮은 것. 기본 스킨은 12-04 검수 그대로
        floor = (
            skin != "S000"
            and mesh_path(ob).split("/")[0] == body_root
            and not mesh_path(ob).endswith("#follow")
            and not (keep_rx and path_match(keep_rx, mesh_path(ob)))
            and not (own_rx and path_match(own_rx, mesh_path(ob)))
            and not any(vg.name.startswith("Bip001") for vg in ob.vertex_groups)
            and lo.z < clo.z + 0.12 * h
            and hi.z < clo.z + 0.65 * h
        )
        if far or below or huge or floor:
            rest[ob.name] = False
            FORCE_HIDE.add(ob.name)
            ob.hide_render = True
            why = "멀리 떨어짐" if far else "발보다 아래" if below else "너무 큼 (무대 · 배경)" if huge else "바닥 소품"
            notes.append((mesh_path(ob), why))
    return notes


def mask_stray_bones(meshes, arms):
    """몸 메시에서, 서 있기 첫 장에 몸 뼈대 상자에서 멀리(키의 50% 넘게) 떨어진 뼈에 붙은 꼭짓점을 지워요
    (하트 Bone_candy 가 발 아래 1.7m, 펜리르 TailEcc 꼬리가 15m 옆 → 점 · 긴 선으로 찍혔어요). 지운 뼈 이름들"""
    box = body_box(meshes, arms)
    if box is None:
        return []
    clo, chi = box
    h = max(chi.z - clo.z, 1e-3)
    m = 0.5 * h
    far = set()
    for arm in arms:
        for pb in arm.pose.bones:
            p = arm.matrix_world @ pb.head
            if (
                p.x < clo.x - m
                or p.x > chi.x + m
                or p.y < clo.y - m
                or p.y > chi.y + m
                or p.z < clo.z - m
                or p.z > chi.z + m
            ):
                far.add(pb.name)
    if not far:
        return []
    used = set()
    for ob in core_meshes(meshes):
        idx = {vg.index: vg.name for vg in ob.vertex_groups if vg.name in far}
        if not idx:
            continue
        stray = []
        for v in ob.data.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            if best is not None and best.group in idx:
                stray.append(v.index)
                used.add(idx[best.group])
        if not stray:
            continue
        vg = ob.vertex_groups.new(name="er_stray")
        vg.add(stray, 1.0, "REPLACE")
        mod = ob.modifiers.new("er_stray", "MASK")
        mod.vertex_group = vg.name
        mod.invert_vertex_group = True
    bpy.context.view_layer.update()
    return sorted(used)


def debug_boxes(meshes, arms):
    """ER_DEBUG=1 이면 보이는 메시마다 상자를 찍어요"""
    if not os.environ.get("ER_DEBUG"):
        return
    box = body_box(meshes, arms)
    if box:
        print("[er-debug] body", [round(x, 2) for x in (*box[0], *box[1])], flush=True)
    for ob in meshes:
        if ob.hide_render:
            continue
        lo, hi = world_bbox([ob], trim=0.0)
        print(
            "[er-debug] mesh",
            len(ob.data.vertices),
            [round(x, 2) for x in (*lo, *hi)],
            mesh_path(ob)[-80:],
            flush=True,
        )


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


def keyed_bones(arm, action):
    """그 뼈대 칸에서 키가 있는 뼈 이름들"""
    names = set()
    for layer in getattr(action, "layers", None) or []:
        for strip in layer.strips:
            for cb in strip.channelbags:
                if cb.slot and cb.slot.identifier == "OB" + arm.name:
                    names.update(
                        f.data_path.split('"')[1]
                        for f in cb.fcurves
                        if f.data_path.startswith('pose.bones["')
                    )
    return names


SPRING_RX = re.compile(r"(?i)spring")
# 아래로 늘어뜨리는 것: 긴 머리 · 꼬리 · 리본만. 치마 · 망토 · 가슴은 쉬는 자세 그대로가 더 자연스러워요
HANG_RX = re.compile(r"(?i)pony|braid|tail|ribbon")
_CHAINS = {}


def spring_chains(arms, action):
    """동작 키가 없는 흔들림 뼈 묶음(이름에 Spring) 맨 위 뼈들 [(뼈대, 뼈 이름)]. 게임에선 물리로 아래로 늘어지는데
    블렌더에선 쉬는 자세 그대로 옆으로 뻗어 있었어요 (12-02 설린 포니테일)"""
    key = action.name
    if key in _CHAINS:
        return _CHAINS[key]
    out = []
    for arm in arms:
        if not body_tops(arm):
            continue
        keyed = keyed_bones(arm, action)
        if not keyed:
            continue
        moved = set(MOVED.get(arm.name, []))
        tops = []
        for b in arm.data.bones:
            if b.name in keyed or b.name in moved or b.parent is None:
                continue
            if b.parent.name not in keyed:
                continue
            sub = [b, *b.children_recursive]
            if (
                HANG_RX.search(b.name)
                and sum(1 for x in sub if SPRING_RX.search(x.name)) >= 2
            ):
                tops.append(b.name)
        out += [(arm, n) for n in tops]
    _CHAINS[key] = out
    return out


def hang_springs(arms, action):
    """키 없는 긴 머리 · 꼬리 흔들림 뼈 묶음이 옆 · 위로 뻗어 있으면(아래와 60도 넘게) 85% 만큼 아래로 돌려요"""
    chains = spring_chains(arms, action) if action else []
    if not chains:
        return
    bpy.context.view_layer.update()
    for arm, name in chains:
        pb = arm.pose.bones.get(name)
        if pb is None:
            continue
        head = pb.head.copy()
        if not pb.children_recursive:
            continue
        # 꼬리(tail)는 가져오기가 지어낸 방향이라 믿을 수 없어서, 가장 먼 아래 뼈 머리(관절)로 방향을 재요
        tip = max(
            (x.head for x in pb.children_recursive),
            key=lambda t: (t - head).length,
        )
        d = tip - head
        if d.length < 1e-4:
            continue
        down = arm.matrix_world.to_3x3().inverted() @ Vector((0, 0, -1))
        if d.angle(down) < math.radians(60):
            continue
        t = d.normalized().lerp(down.normalized(), 0.85).normalized()
        q = d.normalized().rotation_difference(t)
        pb.matrix = (
            Matrix.Translation(head)
            @ q.to_matrix().to_4x4()
            @ Matrix.Translation(-head)
            @ pb.matrix
        )
    bpy.context.view_layer.update()


TWIST_RX = re.compile(
    r"^(Bip0*1) ?([LR]) ?(Calf|Thigh|Forearm|Fore|UpperArm|UpArm)Twist$"
)
# 3ds Max 이름은 줄여 써요: Bip001 L ForeTwist(아래팔) · Bip001 LUpArmTwist(위팔). 12-04 SG "니키 손(수정)": ForeTwist 를
# 못 찾아서 니키 왼팔 소매가 팔꿈치부터 손까지 가시처럼 늘어났어요 (가넷 · 설린 · 유민 · 버니스도 서 있기에 ForeTwist 키 없음)
TWIST_LIMB = {"Fore": "Forearm", "UpArm": "UpperArm"}


def follow_twists(arms, action):
    """키 없는 비틀림 뼈 묶음(Bip001 RCalfTwist → RCalfTwist1 … 9)을 그 팔다리 뼈와 같이 움직여요.
    게임에선 스크립트가 종아리 · 발 사이를 따라가게 하는데, 블렌더에선 부모(허벅지)를 따라 쉬는 자세로 곧게 남아
    무릎을 굽히면 발목 쪽(Twist9 에 붙은 아야 레그 워머 · 재키 장화)이 다리에서 떨어져 옆으로 늘어났어요
    (12-03 SG "모델링이 깨진 부분"). 팔다리 뼈의 쉬는 자세 → 지금 자세 변화를 비틀림 뿌리 뼈에 그대로 줘요"""
    if not action:
        return
    changed = False
    for arm in arms:
        keyed = keyed_bones(arm, action)
        for pb in arm.pose.bones:
            m = TWIST_RX.match(pb.name)
            if not m or pb.name in keyed:
                continue
            part = TWIST_LIMB.get(m.group(3), m.group(3))
            limb = arm.pose.bones.get(f"{m.group(1)} {m.group(2)} {part}")
            if limb is None:
                continue
            pb.matrix = (
                limb.matrix @ limb.bone.matrix_local.inverted() @ pb.bone.matrix_local
            )
            changed = True
    if changed:
        bpy.context.view_layer.update()
    follow_muscles(arms, action)


# ---------------------------------------------------------------- 근육 뼈 (12-04 동물 검수)
# 게임 동물(들개 · 늑대 · 곰 · 멧돼지 …)의 다리 근육 뼈 Muscle_<쪽>_<앞뒤>_leg 는 3ds Max Muscle Strand 라서
# 게임에선 스크립트가 시작(<뼈>M_START) → 끝(<뼈>M_End) 빈 오브젝트 사이에 놓고 길이만큼 늘려요.
# 동작은 시작 · 끝 빈 오브젝트만 움직여서, 블렌더에선 근육 뼈가 쉬는 자리에 남아 다리 살이 큰 판처럼 늘어났어요
# (12-04 늑대 · 곰 · 멧돼지 · 들개 그림의 큰 판). 쉬는 자세의 시작 → 끝 선분을 지금 선분으로 옮기는 변환을 줘요
MUSCLE_REST = {}


def capture_muscle_rest(arms):
    """쉬는 값 동작(__rest__)으로 근육 시작 · 끝 자리(뼈대 기준)를 재 둬요. 근육 뼈가 없으면 아무것도 안 해요"""
    MUSCLE_REST.clear()
    pairs = []
    for arm in arms:
        for pb in arm.pose.bones:
            if not pb.name.startswith("Muscle_"):
                continue
            a = bpy.data.objects.get(pb.name + "M_START")
            b = bpy.data.objects.get(pb.name + "M_End")
            if a and b:
                pairs.append((arm, pb.name, a, b))
    if not pairs:
        return 0
    rest = bpy.data.actions.get(REST_ANIM)
    if rest is not None:
        set_action(arms, rest)
        sc = bpy.context.scene
        sc.frame_set(int(rest.frame_range[0]))
    bpy.context.view_layer.update()
    for arm, name, a, b in pairs:
        inv = arm.matrix_world.inverted()
        MUSCLE_REST[(arm.name, name)] = (
            inv @ a.matrix_world.translation,
            inv @ b.matrix_world.translation,
            a,
            b,
        )
    return len(pairs)


def follow_muscles(arms, action):
    if not MUSCLE_REST:
        return
    changed = False
    for arm in arms:
        keyed = keyed_bones(arm, action) if action else set()
        inv = arm.matrix_world.inverted()
        for pb in arm.pose.bones:
            got = MUSCLE_REST.get((arm.name, pb.name))
            if not got or pb.name in keyed:
                continue
            rs, re_, a, b = got
            cs = inv @ a.matrix_world.translation
            ce = inv @ b.matrix_world.translation
            rd, cd = re_ - rs, ce - cs
            if rd.length < 1e-6 or cd.length < 1e-6:
                continue
            q = rd.normalized().rotation_difference(cd.normalized())
            move = (
                Matrix.Translation(cs) @ q.to_matrix().to_4x4() @ Matrix.Translation(-rs)
            )
            k = cd.length / rd.length
            stretch = Matrix.Diagonal((1.0, k, 1.0, 1.0))
            pb.matrix = move @ pb.bone.matrix_local @ stretch
            changed = True
    if changed:
        bpy.context.view_layer.update()


def normalize_bone_scale(arms):
    """쉬는 값(__rest__)에서 크기가 3배 넘게 다른 뼈(동물 근육 뼈 Muscle_* · LegMuscle_*: 39 · 12 배)는
    게임에선 기준 행렬(bindpose)에 같은 크기가 들어 있어 상쇄되는데, 블렌더 뼈는 쉬는 자세에 크기가 없어서
    그 크기가 그대로 살에 곱해져 다리 · 등에 큰 판이 생겼어요 (12-04 곰 · 늑대 · 멧돼지 · 들개 검수).
    모든 동작의 그 뼈 크기 키를 쉬는 값으로 나눠요 (늘었다 줄었다 하는 비율은 그대로). 고친 뼈 수"""
    rest = bpy.data.actions.get(REST_ANIM)
    if rest is None:
        return 0
    set_action(arms, rest)
    bpy.context.scene.frame_set(int(rest.frame_range[0]))
    bpy.context.view_layer.update()
    fixed = 0
    for arm in arms:
        factors = {}
        for pb in arm.pose.bones:
            sc = pb.scale
            if max(abs(x) for x in sc) > 3.0 and min(abs(x) for x in sc) > 1e-4:
                factors[f'pose.bones["{pb.name}"].scale'] = tuple(sc)
        if not factors:
            continue
        fixed += len(factors)
        for act in bpy.data.actions:
            for fc in _fcurves(act):
                f = factors.get(fc.data_path)
                if not f:
                    continue
                d = f[fc.array_index]
                for kp in fc.keyframe_points:
                    kp.co[1] /= d
                    kp.handle_left[1] /= d
                    kp.handle_right[1] /= d
                fc.update()
    return fixed


def hold_flipped_root(arms):
    """맨 위 뼈대 오브젝트 자체에 붙은 동작 키(뿌리 회전)가 가져온 자리와 45° 넘게 다르면 그 키를 꺼요.
    게임에선 뿌리 이동(root motion)이라 상대값인데, 들개(Dog_01)는 뼈대 오브젝트 이름이 뿌리와 같아 -90° 가
    그대로 들어가 배를 보이며 누웠어요 (12-04). 꺼진 키 수"""
    muted = 0
    for arm in arms:
        if arm.parent is not None:
            continue
        rest_q = REST.get(arm.name, Matrix.Identity(4)).to_quaternion()
        for act in bpy.data.actions:
            for fc_bag in _slot_bags(act, "OB" + arm.name):
                rot = [fc for fc in fc_bag.fcurves if fc.data_path == "rotation_quaternion"]
                if len(rot) != 4:
                    continue
                f0 = act.frame_range[0]
                qv = Quaternion([fc.evaluate(f0) for fc in sorted(rot, key=lambda c: c.array_index)])
                if qv.rotation_difference(rest_q).angle < math.radians(45):
                    continue
                for fc in fc_bag.fcurves:
                    if fc.data_path in ("rotation_quaternion", "rotation_euler", "location"):
                        fc.mute = True
                        muted += 1
    return muted


def _slot_bags(act, identifier):
    for layer in getattr(act, "layers", None) or []:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if bag.slot and bag.slot.identifier == identifier:
                    yield bag


def _bind_slots(targets, action, reset):
    slots = list(getattr(action, "slots", None) or [])
    for ob in targets:
        ad = ob.animation_data or ob.animation_data_create()
        for tr in ad.nla_tracks:
            tr.mute = True
        if not slots or not hasattr(ad, "action_slot"):
            ad.action = action
            continue
        slot = next((sl for sl in slots if sl.identifier == "OB" + ob.name), None)
        if slot is None and len(slots) == 1 and ob.type == "ARMATURE":
            slot = slots[0]
        if slot is None:
            ad.action = None
            if reset:
                if ob.name in REST:
                    ob.matrix_basis = REST[ob.name]
                if ob.type == "ARMATURE":
                    for pb in ob.pose.bones:
                        pb.matrix_basis = Matrix.Identity(4)
            continue
        ad.action = action
        ad.action_slot = slot


def set_action(arms, action):
    """동작을 붙여요. 칸(slot)은 이름이 꼭 맞는 것만: 맞는 칸이 없는 뼈대에 첫 칸(OBRoot)을 붙이면
    Root 회전이 한 번 더 들어가 몸 전체가 거꾸로 됐어요 (12-02 아드리아나). 칸이 없는 오브젝트는 가져온 자리로.
    빈 오브젝트(Root 등)도 같이 바꿔요 (전에는 가져올 때 붙은 동작이 그대로 남았어요)"""
    targets = list(arms) + [
        o
        for o in bpy.data.objects
        if o.type == "EMPTY" and o.animation_data and o not in arms
    ]
    # 먼저 쉬는 값 동작(__rest__, er_glb.add_rest_anim)을 한 번 붙여서 동작에 없는 노드 · 뼈를 게임처럼 프리팹 값으로
    # (12-04 헤이즈 총 가방). 없으면(옛 .glb) 전처럼 가져온 자리 · 묶은 자세로
    rest = bpy.data.actions.get(REST_ANIM)
    if rest is not None and rest is not action:
        _bind_slots(targets, rest, reset=False)
        sc = bpy.context.scene
        sc.frame_set(sc.frame_current)
        bpy.context.view_layer.update()
    _bind_slots(targets, action, reset=rest is None)


# 팔다리 뼈: 이게 안 움직이면 동작이 몸에 안 붙은 것 (블레어 V_Blair 는 머리 · 척추 6개만 → 팔을 벌린 채 서 있었어요)
LIMB_RX = re.compile(r"^Bip0*1 [LR] (UpperArm|Forearm|Thigh|Calf)$")


def body_ratio(arm, action):
    """팔다리 뼈(Bip001 L/R UpperArm · Forearm · Thigh · Calf) 중 그 동작에 키가 있는 비율.
    팔다리 뼈가 없는 뼈대면 뼈 곡선이 하나라도 있으면 1"""
    limbs = [b.name for b in arm.data.bones if LIMB_RX.match(b.name)]
    if not limbs:
        return 1.0 if bone_curves(arm, action) else 0.0
    keyed = keyed_bones(arm, action) | keyed_objects(action)
    return sum(1 for n in limbs if n in keyed) / len(limbs)


def keyed_objects(action):
    """동작이 직접 움직이는 물체 이름들. 12-04 알론소 L_Alonso: 팔다리 키가 뼈대 칸이 아니라
    뼈 이름의 물체 칸(OBBip001 L Thigh …)에 들어 있어서 0% 로 잘못 쟀어요 (렌더하면 잘 움직여요)"""
    names = set()
    for layer in getattr(action, "layers", None) or []:
        for strip in layer.strips:
            for cb in strip.channelbags:
                if cb.slot and cb.slot.identifier.startswith("OB") and len(cb.fcurves):
                    names.add(cb.slot.identifier[2:])
    return names


def bone_curves(arm, action):
    """그 뼈대 칸에 든 뼈(pose.bones) 곡선 수"""
    for layer in getattr(action, "layers", None) or []:
        for strip in layer.strips:
            for cb in strip.channelbags:
                if cb.slot and cb.slot.identifier == "OB" + arm.name:
                    return sum(
                        1 for f in cb.fcurves if f.data_path.startswith("pose.bones")
                    )
    fcurves = getattr(action, "fcurves", None) or []
    return sum(1 for f in fcurves if f.data_path.startswith("pose.bones"))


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


def place_camera(cam, view, lo, hi, height, yaw=None):
    # 캐릭터 정면 = -Y. front: 상대 자리 — 화면 왼쪽 아래(플레이어)를 봐요 → 카메라는 캐릭터 왼쪽 앞(+X 쪽)
    # back: 내 자리 — 화면 오른쪽 위(상대)를 봐요 → 카메라는 캐릭터 오른쪽 뒤
    # (12-03 SG "서로 다른 곳을 보고 있으니 어색하다": 12-02 까지 -35 · 145 로 둘 다 반대쪽을 봤어요)
    if yaw is None:
        yaw = {"front": 35.0, "back": -145.0}[view]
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


def find_facing(meshes, arms):
    """서 있는 자세에서 얼굴이 보는 쪽 (가로, 단위 벡터) — 얼굴 메시(눈 · 입) 가운데에서 머리 뼈를 뺀 방향.
    얼굴 메시가 없으면 머리카락 반대쪽, 그것도 없으면 None"""
    head = None
    for arm in arms:
        for pb in arm.pose.bones:
            if re.search(r"(?i)(^|\s|_)head$", pb.name):
                head = arm.matrix_world @ pb.head
                break
        if head is not None:
            break
    if head is None:
        return None
    dg = bpy.context.evaluated_depsgraph_get()

    def center(rx):
        pts = []
        for ob in meshes:
            if ob.hide_render or not re.search(rx, mesh_path(ob).split("/")[-1]):
                continue
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ob.matrix_world
            step = max(1, len(me.vertices) // 400)
            pts += [mw @ me.vertices[i].co for i in range(0, len(me.vertices), step)]
            ev.to_mesh_clear()
        if not pts:
            return None
        return sum(pts, Vector()) / len(pts)

    face = center(r"(?i)face|eye")
    if face is not None:
        d = face - head
    else:
        hair = center(r"(?i)hair")
        if hair is not None:
            d = head - hair
        else:
            # 12-17: 얼굴 · 머리카락이 따로 없는 한 덩어리 모델(데비 Debi_000_LOD1)은 어깨 두 뼈로 가슴이 보는 쪽
            # (캐릭터 오른쪽 = R 쇄골 - L 쇄골, 보는 쪽 = 위 × 오른쪽)
            sh = {}
            for arm in arms:
                for pb in arm.pose.bones:
                    m = re.search(r"(?i)(^|\s|_)([LR])[ _]clavicle$", pb.name)
                    if m and m.group(2).upper() not in sh:
                        sh[m.group(2).upper()] = arm.matrix_world @ pb.head
            if len(sh) < 2:
                return None
            r = sh["R"] - sh["L"]
            d = Vector((-r.y, r.x, 0.0))
    d.z = 0
    if d.length < 1e-6:
        return None
    return d.normalized()


def pick_yaw(facing, turn_deg):
    """얼굴 방향 → 카메라 yaw (place_camera 식). 카메라를 얼굴 방향에서 turn 만큼 돌려 얼굴이 화면 왼쪽을 보게"""
    t = math.radians(turn_deg)
    dx = facing.x * math.cos(t) - facing.y * math.sin(t)
    dy = facing.x * math.sin(t) + facing.y * math.cos(t)
    return math.degrees(math.atan2(dx, -dy))


# ---------------------------------------------------------------- 보이기 · 숨기기
# AnimeStudio er-fix 가 .glb 옆에 쓰는 <모델>.active.json: 처음에 꺼져 있는 메시 · 동작 중에 켜고 끄는 오브젝트


def mesh_path(ob):
    return str(ob.get("erPath") or ob.name.removeprefix("mesh:"))


def path_match(rx, path):
    """정규식에 "/" 가 있으면 경로 전체, 아니면 메시 끝 이름에서 찾아요 (12-18)"""
    return re.search(rx, path if "/" in rx.replace("(?i)", "") else path.split("/")[-1]) is not None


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
        ob.hide_render = ob.name in FORCE_HIDE or not visible_at(
            ob, side, rest[ob.name], action_name, t
        )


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


def load_body(opts, body, attaches):
    """몸 모델을 합쳐 가져와요. (arms, meshes, side, notes, model_path)"""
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
    arms, meshes = import_model(model_path)
    return arms, meshes, side, notes


# ---------------------------------------------------------------- 동작 없는 물체 (12-04 감마)
# 감마(Gamma_01)는 섬 장면에 놓인 물체라 Animator · 동작이 없어요. 뼈대 대신 빈 오브젝트(ProcRoot) 하나에
# 몸 전체가 움직이는 동작(서 있기 출렁임 · 돌진 · 미사일 · 회전 점프 · 쿵 · 앞으로 쓰러짐)을 만들어요.
# 정면은 실험체와 같이 -Y (12-04 사방에서 찍어 확인: 발끝이 -Y)
PROC_ROOT = "ProcRoot"
PROC_MISSILE = "ProcMissile"


def _proc_action(name, objs, keys):
    """keys: {오브젝트 이름: [(프레임, {"loc": (x,y,z), "rot": (x,y,z), "scale": (x,y,z)}), ...]}"""
    act = bpy.data.actions.new(name)
    for ob in objs:
        ad = ob.animation_data or ob.animation_data_create()
        ad.action = act
        if hasattr(ad, "action_slot") and ad.action_slot is None:
            slot = act.slots.new(id_type="OBJECT", name=ob.name)
            ad.action_slot = slot
        for frame, k in keys.get(ob.name, []):
            ob.location = k.get("loc", (0.0, 0.0, 0.0))
            ob.rotation_euler = k.get("rot", (0.0, 0.0, 0.0))
            ob.scale = k.get("scale", (1.0, 1.0, 1.0))
            for path in ("location", "rotation_euler", "scale"):
                ob.keyframe_insert(path, frame=frame)
    return act


def make_procedural(meshes, kind="body"):
    """몸 전체 동작을 만들고 (--slots 문자열, 숨길 메시 이름들)을 돌려줘요.
    kind="body" (감마): 작은 부품(전선)은 숨기고 바닥에 놓인 미사일은 Q 에서만 포대에서 날아가요.
    kind="prop" (코렐라인 W 거울): 떠 있기 · 나타나기(W) · 같이 공격하기만. 게임 동작은 눕혀 들고 있는
    모습이라(서 있기 = 바닥에 누움) 쓰지 않고 쉬는 자세(세운 거울)에 몸 전체 동작을 줘요 (12-04)"""
    main = max(meshes, key=lambda o: len(o.data.vertices))
    lo, hi = world_bbox([main], trim=0.0)
    h = hi.z - lo.z
    tops = [o for o in bpy.data.objects if o.parent is None]
    root = bpy.data.objects.new(PROC_ROOT, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
    bpy.context.view_layer.update()
    for ob in tops:
        mw = ob.matrix_world.copy()
        ob.parent = root
        ob.matrix_world = mw
    base = root.location.copy()
    missile_mesh = (
        next((o for o in meshes if "missile" in o.name.lower()), None)
        if kind == "body"
        else None
    )
    hidden = [o for o in meshes if o is not main and o is not missile_mesh]
    # 미사일 칸은 늘 만들어요: 동작 칸이 하나뿐이면 set_action 이 뼈대에 그 칸을 붙여 버려요 (_bind_slots)
    mis = bpy.data.objects.new(PROC_MISSILE, None)
    bpy.context.scene.collection.objects.link(mis)
    objs = [root, mis]
    mkeys = {"off": [(1, {"scale": (0.0, 0.0, 0.0)})]}
    mkeys["q"] = mkeys["off"]
    if missile_mesh:
        mlo, mhi = world_bbox([missile_mesh], trim=0.0)
        mc = (mlo + mhi) / 2
        mis.location = mc
        bpy.context.view_layer.update()
        holder = missile_mesh.parent or missile_mesh
        mw = holder.matrix_world.copy()
        holder.parent = mis
        holder.matrix_world = mw
        # 발사 자리: 몸 오른쪽 위 포대 (몸 높이 75%, 옆 폭 40%)
        pod = Vector((base.x + (hi.x - lo.x) * 0.4, base.y - 0.1, lo.z + h * 0.75))
        off = pod - mc
        hide = {"scale": (0.0, 0.0, 0.0), "loc": tuple(mc + off)}

        def at(dx, dy, dz, s=1.0, pitch=0.0, yaw=0.0):
            """포대에서 옆(+x) · 앞(-y 로 dy) · 위(dz). pitch: 0 = 위를 봄, 90° = 앞(-Y)을 봄 (X 축 +),
            yaw: 앞을 보며 왼쪽(-X)으로 꺾기 (Z 축 -)"""
            return {
                "loc": (mc.x + off.x + dx, mc.y + off.y - dy, mc.z + off.z + dz),
                "rot": (math.radians(pitch), 0.0, math.radians(-yaw)),
                "scale": (s, s, s),
            }

        # 12-04 PC 렌더 검수: 몸 앞을 지나가면 같은 흰색이라 몸에 묻혀 안 보였어요 (머리가 뒤를 향하기도) →
        # 위로 솟았다가 몸 위 하늘을 지나 앞 · 왼쪽(-X -Y, 앞모습 화면 왼쪽)으로 떨어져요. 머리는 날아가는 쪽
        mkeys = {
            "off": [(1, hide)],
            "q": [
                (1, hide),
                (5, {**hide}),
                (6, at(0.0, 0.0, 0.0, 0.9, 0.0)),
                (9, at(0.0, h * 0.05, h * 0.45, 1.2, 10.0)),
                (12, at(-h * 0.15, h * 0.3, h * 0.65, 1.2, 55.0, 15.0)),
                (16, at(-h * 0.35, h * 0.7, h * 0.55, 1.2, 100.0, 25.0)),
                (20, at(-h * 0.5, h * 1.0, h * 0.25, 1.0, 125.0, 25.0)),
                (22, at(-h * 0.55, h * 1.1, h * 0.1, 0.0, 130.0, 25.0)),
                (25, {**hide}),
            ],
        }

    def body(frames):
        out = []
        for f, k in frames:
            loc = k.get("loc", (0.0, 0.0, 0.0))
            out.append(
                (
                    f,
                    {
                        "loc": (base.x + loc[0], base.y + loc[1], base.z + loc[2]),
                        "rot": k.get("rot", (0.0, 0.0, 0.0)),
                        "scale": k.get("scale", (1.0, 1.0, 1.0)),
                    },
                )
            )
        return out

    d = (hi.y - lo.y) / 2  # 쓰러질 때 앞쪽이 땅에 묻히지 않게 올리는 높이
    motions = {
        # 서 있기: 살짝 출렁 · 좌우로 고개 (1초 반복)
        "idle": [
            (1, {}),
            (7, {"loc": (0, 0, h * 0.02), "rot": (0, 0, 0.03)}),
            (13, {}),
            (19, {"loc": (0, 0, h * 0.02), "rot": (0, 0, -0.03)}),
            (25, {}),
        ],
        # 공격: 뒤로 젖혔다가 앞으로 돌진
        "attack": [
            (1, {}),
            (6, {"loc": (0, h * 0.06, 0), "rot": (-0.08, 0, 0)}),
            (10, {"loc": (0, -h * 0.22, 0), "rot": (0.15, 0, 0)}),
            (14, {"loc": (0, -h * 0.18, 0), "rot": (0.08, 0, 0)}),
            (19, {}),
        ],
        # Q: 미사일 발사 (몸은 반동)
        "q": [
            (1, {}),
            (5, {"rot": (-0.05, 0, 0)}),
            (7, {"loc": (0, h * 0.05, 0), "rot": (-0.1, 0, 0)}),
            (13, {"loc": (0, h * 0.02, 0)}),
            (25, {}),
        ],
        # W: 제자리 회전 점프
        "w": [
            (1, {}),
            (7, {"loc": (0, 0, h * 0.08), "rot": (0, 0, math.pi * 0.5)}),
            (13, {"loc": (0, 0, h * 0.12), "rot": (0, 0, math.pi)}),
            (19, {"loc": (0, 0, h * 0.08), "rot": (0, 0, math.pi * 1.5)}),
            (25, {"rot": (0, 0, math.pi * 2)}),
        ],
        # E: 웅크렸다가 뛰어올라 쿵
        "e": [
            (1, {}),
            (6, {"scale": (1.04, 1.04, 0.88)}),
            (11, {"loc": (0, 0, h * 0.3), "rot": (-0.05, 0, 0), "scale": (0.97, 0.97, 1.05)}),
            (15, {"scale": (1.06, 1.06, 0.85)}),
            (21, {}),
        ],
        # 쓰러짐: 휘청 → 앞으로 넘어져요
        "death": [
            (1, {}),
            (7, {"loc": (0, h * 0.04, 0), "rot": (-0.12, 0, 0)}),
            (15, {"loc": (0, 0, d * math.sin(0.5)), "rot": (0.5, 0, 0)}),
            (23, {"loc": (0, 0, d * math.sin(1.25)), "rot": (1.25, 0, 0)}),
            (27, {"loc": (0, 0, d * math.sin(1.18)), "rot": (1.18, 0, 0)}),
            (31, {"loc": (0, 0, d * math.sin(1.25)), "rot": (1.25, 0, 0)}),
        ],
    }
    if kind == "prop":
        motions = {
            # 떠 있기: 위아래로 천천히 · 살짝 돌아요 (1초 반복)
            "idle": [
                (1, {"loc": (0, 0, h * 0.04)}),
                (7, {"loc": (0, 0, h * 0.08), "rot": (0, 0, 0.08)}),
                (13, {"loc": (0, 0, h * 0.04)}),
                (19, {"loc": (0, 0, h * 0.0), "rot": (0, 0, -0.08)}),
                (25, {"loc": (0, 0, h * 0.04)}),
            ],
            # W 나타나기: 작은 빛에서 한 바퀴 돌며 커져요
            "w": [
                (1, {"loc": (0, 0, h * 0.3), "rot": (0, 0, -math.pi), "scale": (0.05, 0.05, 0.05)}),
                (6, {"loc": (0, 0, h * 0.15), "rot": (0, 0, -0.3), "scale": (0.9, 0.9, 0.9)}),
                (9, {"loc": (0, 0, h * 0.05), "rot": (0, 0, 0.1), "scale": (1.12, 1.12, 1.12)}),
                (13, {"loc": (0, 0, h * 0.04), "scale": (1.0, 1.0, 1.0)}),
            ],
            # 공격: 코렐라인과 같이 — 앞으로 기울며 번쩍
            "attack": [
                (1, {"loc": (0, 0, h * 0.04)}),
                (5, {"loc": (0, h * 0.04, h * 0.05), "rot": (-0.15, 0, 0), "scale": (0.95, 0.95, 0.95)}),
                (8, {"loc": (0, -h * 0.12, h * 0.06), "rot": (0.25, 0, 0), "scale": (1.15, 1.15, 1.15)}),
                (12, {"loc": (0, -h * 0.05, h * 0.05), "rot": (0.08, 0, 0), "scale": (1.03, 1.03, 1.03)}),
                (16, {"loc": (0, 0, h * 0.04)}),
            ],
        }
    slots = []
    for slot, frames in motions.items():
        keys = {PROC_ROOT: body(frames)}
        keys[PROC_MISSILE] = mkeys["q"] if slot == "q" else mkeys["off"]
        act = _proc_action(f"proc_{slot}", objs, keys)
        if slot == "w":
            for fc in _fcurves(act):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        slots.append(f"{slot}=proc_{slot}")
    for ob in objs:
        ob.animation_data.action = None
    print(
        f"[er-render] 동작 없는 물체: 몸 {main.name} 키 {h:.2f} m, 숨김 {len(hidden)}, "
        f"미사일 {'있음' if missile_mesh else '없음'}",
        flush=True,
    )
    return ",".join(slots), {o.name for o in hidden}


def _fcurves(act):
    """Blender 5 의 칸 동작(layers · strips · channelbags)과 옛 동작(fcurves) 둘 다"""
    if getattr(act, "layers", None):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    yield from bag.fcurves
    else:
        yield from getattr(act, "fcurves", [])


def fixed_slots(spec, names):
    """--slots "idle=A,attack=B" → [(자리, 동작)]. 이름이 그대로 없으면 대소문자 무시 · '.001' 같은 꼬리 무시로 찾아요"""
    low = {n.lower(): n for n in names}
    out = []
    for part in spec.split(","):
        if "=" not in part:
            continue
        slot, name = (x.strip() for x in part.split("=", 1))
        # "A+B" = 나뉜 동작을 이어서 한 자리로 (12-18 데비 Q = Skill01_01A + 01B, action_segments)
        found = []
        for piece in name.split("+"):
            piece = piece.strip()
            hit = low.get(piece.lower()) or next(
                (n for n in names if re.sub(r"\.\d+$", "", n).lower() == piece.lower()), None
            )
            if hit:
                found.append(hit)
            else:
                print(f"[er-render] --slots: {slot}={piece} 동작이 없어요", flush=True)
        if found:
            out.append((slot, "+".join(found)))
    return out


def pick_for(arms, opts, attaches):
    actions = sorted(
        (a for a in bpy.data.actions if a.name != REST_ANIM), key=lambda a: a.name
    )
    names = [a.name for a in actions]
    if opts.get("slots"):
        chosen = fixed_slots(opts["slots"], names)
        return actions, with_pose(actions, chosen, opts)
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
    return actions, with_pose(actions, chosen, opts)


def with_pose(actions, chosen, opts):
    """--pose lobby: 서 있기 자리를 로비 서 있기로 (없으면 그대로)"""
    if opts.get("pose") != "lobby":
        return chosen
    lobby = _lobby_action(actions, opts.get("name") or "")
    if not lobby:
        print("[er-render] 로비 서 있기 동작이 없어서 전투 서 있기 그대로", flush=True)
        return chosen
    return [("idle", lobby.name)] + [c for c in chosen if c[0] != "idle"]


def action_segments(name, by_name):
    """동작 이름 → [(동작, 시작, 끝)]. "A+B+C" 는 나뉜 동작(시작 · 반복 · 끝)을 이어서 한 동작으로 (12-10 SG "각 스킬 모션
    확실히 갖고 왔는지": 재키 R 처럼 _start · _loop · _end 로 나뉜 스킬이 끝 조각만 그려졌어요 — er_actions.expand_parts)"""
    segs = []
    for part in name.split("+"):
        act = by_name.get(part)
        if act is None:
            continue
        s0, e0 = act.frame_range
        segs.append((act, s0, max(e0, s0 + 1)))
    return segs


def seg_at(segs, vf):
    """이은 시간 vf (첫 조각 시작이 0) → (그 조각 동작, 그 동작 안 프레임)"""
    t = vf
    for act, s0, e0 in segs:
        length = e0 - s0
        if t <= length or act is segs[-1][0]:
            return act, s0 + min(t, length)
        t -= length
    act, s0, e0 = segs[-1]
    return act, e0


def lowest_zs(meshes, side, rest, arms, loose, segs, frames):
    """동작 장면마다 보이는 꼭짓점의 가장 낮은 월드 높이 (혼자 튄 0.5% 는 빼요, world_bbox 와 같게)"""
    sc = bpy.context.scene
    lows = []
    cur = None
    for vf in frames:
        act, fr = seg_at(segs, vf)
        if act is not cur:
            set_action(arms, act)
            cur = act
        sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
        settle_loose(arms, loose)
        hang_springs(arms, act)
        follow_twists(arms, act)
        apply_visibility(meshes, side, rest, act.name, (fr - act.frame_range[0]) / 24.0)
        dg = bpy.context.evaluated_depsgraph_get()
        pts = [mesh_points(ob, dg) for ob in meshes if not ob.hide_render]
        pts = [q for q in pts if len(q)]
        lows.append(float(np.percentile(np.concatenate(pts)[:, 2], 0.5)) if pts else math.inf)
    return lows


def action_sink(meshes, side, rest, arms, loose, segs, frames, ground_z, height):
    """장마다 서 있기 바닥(ground_z)보다 땅 밑으로 들어간 깊이(m) — 그 장만 그만큼 올려요.
    동작 전체가 키의 3% 넘게 들어간 적이 없으면 전부 0 (작은 흔들림은 그대로).
    12-17 처음엔 동작 전체를 가장 깊은 만큼 한꺼번에 올렸더니, 위클라인 쓰러짐 첫 장(아직 서 있는 모습)이
    서 있기보다 0.9 m 붕 떠서 튀었어요 → 장마다"""
    lows = lowest_zs(meshes, side, rest, arms, loose, segs, frames)
    sinks = [max(0.0, ground_z - low) if low != math.inf else 0.0 for low in lows]
    return sinks if max(sinks, default=0.0) > 0.03 * height else [0.0] * len(frames)


def fit_frame(
    meshes, side, rest, arms, loose, plans, cam_home, right, up, ortho, size, cap
):
    """모든 동작 · 장면에서 보이는 꼭짓점이 카메라 화면 안에 들어오는 정사각 그림.
    돌려줌: (새 크기 px(256 배수), 새 ortho, 가운데 옮김(right, up) m). 1 m 당 픽셀은 그대로"""
    sc = bpy.context.scene
    half = ortho / 2
    x0 = y0 = math.inf
    x1 = y1 = -math.inf
    for slot, name, action, frames, shifts, start, segs in plans:
        cur = None
        for i, vf in enumerate(frames):
            act, fr = seg_at(segs, vf)
            if act is not cur:
                set_action(arms, act)
                cur = act
            sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
            settle_loose(arms, loose)
            hang_springs(arms, act)
            follow_twists(arms, act)
            apply_visibility(meshes, side, rest, act.name, (fr - act.frame_range[0]) / 24.0)
            dg = bpy.context.evaluated_depsgraph_get()
            pts = [mesh_points(ob, dg) for ob in meshes if not ob.hide_render]
            pts = [q for q in pts if len(q)]
            if not pts:
                continue
            rel = np.concatenate(pts) - np.array(cam_home + shifts[i])
            xs = rel @ np.array(right)
            ys = rel @ np.array(up)
            # 혼자 멀리 튄 꼭짓점 몇 개(0.02%)는 빼요
            x0 = min(x0, float(np.percentile(xs, 0.02)))
            x1 = max(x1, float(np.percentile(xs, 99.98)))
            y0 = min(y0, float(np.percentile(ys, 0.02)))
            y1 = max(y1, float(np.percentile(ys, 99.98)))
    # 가장자리에서 2% 안쪽까지만 (테두리 선 · 몇 개 뺀 꼭짓점 몫)
    pad = 0.02 * ortho
    if x0 == math.inf:
        return size, ortho, 0.0, 0.0
    x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
    if x0 >= -half and x1 <= half and y0 >= -half and y1 <= half:
        return size, ortho, 0.0, 0.0
    x0, x1 = min(x0, -half), max(x1, half)
    y0, y1 = min(y0, -half), max(y1, half)
    want = min(max(x1 - x0, y1 - y0), ortho * cap)
    new_size = math.ceil(size * want / ortho / 256.0) * 256
    new_ortho = ortho * new_size / size

    # 가운데: 넘친 쪽으로 옮기되, 원래 화면(발 · 몸)은 꼭 담아요
    def center(a, b):
        c = (a + b) / 2
        h = new_ortho / 2
        return min(max(c, half - h), h - half)

    return new_size, new_ortho, center(x0, x1), center(y0, y1)


def main_arm(arms):
    return next((a for a in arms if body_tops(a)), arms[0] if arms else None)


# ---------------------------------------------------------------- 로비 무기 손에 붙이기 (12-18)
HAND_BONES = ("Bip001 R Hand", "Bip001 L Hand")
FOLLOW_REACH = 0.25  # m. 무기 꼭짓점이 손에서 이보다 멀면 손에 쥔 게 아니라 떠 있는 무기 → 등뼈에


def _lobby_action(actions, name):
    """<이름>_Lobby_idle (대소문자 무시, 스킨 <이름>_S00n_Lobby_idle 도). 없으면 None"""
    low = (name or "").lower()
    cands = [a for a in actions if re.search(r"(?i)_lobby_idle(_\d+)?$", a.name)]
    cands.sort(key=lambda a: (not a.name.lower().startswith(low + "_lobby"), len(a.name)))
    return cands[0] if cands else None


# 동작 이름 → 첫 장 대신 쓸 장 번호 (--pose-frame calm, calm_frame 이 채워요)
IDLE_START = {}
CALM_BONES = (
    "Bip001 Head",
    "Bip001 Neck",
    "Bip001 Spine1",
    "Bip001 L Hand",
    "Bip001 R Hand",
    "Bip001 L Forearm",
    "Bip001 R Forearm",
    "Bip001 L Foot",
    "Bip001 R Foot",
)


def idle_start(action):
    """서 있기 동작을 찍기 시작할 장 (--pose-frame calm 이면 고른 장, 아니면 첫 장)"""
    return IDLE_START.get(action.name, float(action.frame_range[0])) if action else 0.0


def calm_frame(arms, action, samples=24):
    """동작 전체에서 '평소에 서 있는' 장: 골반 기준 뼈 위치 · 머리 방향이 24장의 가운데값에 가장 가까운 장.
    손이 머리보다 높으면(기지개 · 기타 들기 · 손 흔들기) 벌점. 돌려주는 것: (장, 첫 장 점수, 고른 장 점수) 또는 None"""
    arm = main_arm(arms)
    if not arm or not action:
        return None
    bones = arm.pose.bones
    names = [n for n in CALM_BONES if n in bones]
    pelvis = bones.get("Bip001 Pelvis")
    head = bones.get("Bip001 Head")
    hands = [bones[n] for n in ("Bip001 L Hand", "Bip001 R Hand") if n in bones]
    if not pelvis or not head or len(names) < 4:
        return None
    sc = bpy.context.scene
    s0, e0 = action.frame_range
    length = max(e0 - s0, 1)
    set_action(arms, action)
    rows = []
    for i in range(samples):
        f = s0 + length * i / samples
        sc.frame_set(math.floor(f), subframe=f - math.floor(f))
        mw = arm.matrix_world
        base = mw @ pelvis.head
        vec = []
        for n in names:
            vec.extend((mw @ bones[n].head) - base)
        # 머리 방향(뼈 축 셋, 0.2 m 길이로): 고개 숙임 · 몸 돌림도 세요
        rot = (mw @ head.matrix).to_3x3()
        for k in range(3):
            vec.extend(rot.col[k].normalized() * 0.2)
        head_z = (mw @ head.head).z
        hand_up = max(((mw @ h.head).z - head_z for h in hands), default=-1.0)
        rows.append((f, vec, hand_up))
    dims = len(rows[0][1])
    med = [sorted(r[1][d] for r in rows)[len(rows) // 2] for d in range(dims)]

    def score(r):
        dist = sum((a - b) ** 2 for a, b in zip(r[1], med, strict=True)) ** 0.5
        return dist + (1.0 + 4.0 * r[2] if r[2] > -0.05 else 0.0)

    best = min(rows, key=score)
    return best[0], score(rows[0]), score(best)


# 손 마운트에 붙인 무기 뼈대의 메시 (tidy_parts 가 '멀리 떨어짐'으로 숨기지 않게)
MOUNTED = set()


def mount_rigs(arms, meshes, name):
    """er_glb.MOUNT_RIGS: 자기 뼈대를 가진 무기(가넷 칼)를 손 마운트에 — 손잡이 뼈가 마운트 자리, 칼끝 쪽이 마운트 +X.
    그 뼈대는 몸 동작이 안 움직이게 arms 에서 빼요. 돌려주는 것: [(뼈대 이름, 마운트, 칼 길이 m)]"""
    spec = MOUNT_RIGS.get(name)
    if not spec:
        return []
    rx, grip_name, mount_name = spec
    mount = next((o for o in bpy.data.objects if o.name == mount_name or o.name.startswith(mount_name + ".")), None)
    if mount is None:
        return []
    done = []
    for rig in [a for a in list(arms) if re.match(rx, a.name) and a.data.bones.get(grip_name)]:
        kids = [m for m in meshes if any(md.type == "ARMATURE" and md.object == rig for md in m.modifiers)]
        if not kids:
            continue
        if rig.animation_data:
            rig.animation_data_clear()
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        # 지금 모습(쉬는 자세로 펴 놓은 칼)에서 손잡이 뼈 자리 G 와 칼끝(G 에서 가장 먼 꼭짓점)을 월드로 재요
        G = rig.matrix_world @ rig.pose.bones[grip_name].head
        dg = bpy.context.evaluated_depsgraph_get()
        far, tip = -1.0, None
        for m in kids:
            ev = m.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world
            for v in me.vertices:
                p = mw @ v.co
                d = (p - G).length
                if d > far:
                    far, tip = d, p
            ev.to_mesh_clear()
        if tip is None or far < 0.1:
            continue
        Mm = mount.matrix_world.copy()
        Mi = Mm.inverted()
        g_m = Mi @ G
        d_m = (Mi.to_3x3() @ (tip - G)).normalized()
        C = d_m.rotation_difference(Vector((1.0, 0.0, 0.0))).to_matrix().to_4x4() @ Matrix.Translation(-g_m)
        local = C @ Mi @ rig.matrix_world
        rig.parent = mount
        rig.parent_type = "OBJECT"
        rig.matrix_parent_inverse = Matrix.Identity(4)
        rig.matrix_basis = local
        arms.remove(rig)
        MOUNTED.update(m.name for m in kids)
        done.append((rig.name, mount.name, far))
    bpy.context.view_layer.update()
    return done


def follow_weapons(arms, meshes, rest, actions, name, rx, bone_name=""):
    """rx 에 맞는 메시를 로비 서 있기 첫 장 모습으로 굳혀(모디파이어 적용) 손 뼈에 붙여요. 원래 메시는 숨겨요.
    돌려주는 것: [(원래 메시 이름, 붙인 뼈, 손까지 m)]"""
    lobby = _lobby_action(actions, name)
    arm = main_arm(arms)
    if not lobby or not arm:
        return []
    sc = bpy.context.scene
    set_action(arms, lobby)
    f0 = idle_start(lobby)
    sc.frame_set(math.floor(f0), subframe=f0 - math.floor(f0))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    done = []

    def nearest_hand(verts):
        best = None
        for hb in HAND_BONES:
            pb = arm.pose.bones.get(hb)
            if pb is None:
                continue
            head = arm.matrix_world @ pb.head
            d = min((v - head).length for v in verts)
            if best is None or d < best[0]:
                best = (d, hb)
        return best

    def bake(ob):
        dg2 = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg2)
        me2 = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg2)
        w2 = ob.matrix_world.copy()
        return me2, w2, [w2 @ v.co for v in me2.vertices]

    for ob in list(meshes):
        if not path_match(rx, mesh_path(ob)) or not rest.get(ob.name, True):
            continue
        me, world, verts = bake(ob)
        if not verts:
            continue
        pick, dist = bone_name, 0.0
        if not pick:
            best = nearest_hand(verts)
            if best is None:
                continue
            dist, pick = best
            if dist > FOLLOW_REACH:
                # 12-18 견본 검수 (가넷 큰 칼이 옆에 서서 떠 있음): 첫 장에 손에서 멀면 로비 동작에서 손이 무기에 가장 가까운 장을 찾아
                # 그 장 모습 · 그 손으로 붙여요 (손잡이를 잡는 장). 그래도 멀면 예전처럼 등뼈에
                s0, e0 = lobby.frame_range
                near = None
                for k in range(24):
                    f = s0 + (e0 - s0) * k / 23
                    sc.frame_set(math.floor(f), subframe=f - math.floor(f))
                    bpy.context.view_layer.update()
                    m2, w2, v2 = bake(ob)
                    got = nearest_hand(v2) if v2 else None
                    bpy.data.meshes.remove(m2)
                    if got and (near is None or got[0] < near[0]):
                        near = (got[0], got[1], f)
                if near and near[0] <= FOLLOW_REACH:
                    sc.frame_set(math.floor(near[2]), subframe=near[2] - math.floor(near[2]))
                    bpy.context.view_layer.update()
                    bpy.data.meshes.remove(me)
                    me, world, verts = bake(ob)
                    dist, pick = near[0], near[1]
                    print(f"[er-render] 따라가는 무기 {ob.name}: 로비 {near[2]:.0f}장에서 {pick} 에 ({dist:.2f} m)", flush=True)
                else:
                    sc.frame_set(math.floor(f0), subframe=f0 - math.floor(f0))
                    bpy.context.view_layer.update()
                    pick = next((b for b in ("Bip001 Spine1", "Bip001 Spine", "Bip001 Pelvis") if b in arm.pose.bones), pick)
        new = bpy.data.objects.new(ob.name + "#follow", me)
        new["erPath"] = mesh_path(ob) + "#follow"
        bpy.context.scene.collection.objects.link(new)
        new.parent = arm
        new.parent_type = "BONE"
        new.parent_bone = pick
        bpy.context.view_layer.update()
        new.matrix_world = world
        rest[new.name] = True
        rest[ob.name] = False
        ob.hide_render = True
        meshes.append(new)
        done.append((mesh_path(ob), pick, round(dist, 3)))
        if abs(sc.frame_current + sc.frame_subframe - f0) > 1e-6:
            sc.frame_set(math.floor(f0), subframe=f0 - math.floor(f0))
            bpy.context.view_layer.update()
    return done


def main():
    opts = parse_args()
    os.makedirs(opts["out"], exist_ok=True)
    others = []
    if opts["model-dir"]:
        body, attaches = choose_models(
            opts["model-dir"], opts["name"], opts["skin"], others, opts["weapon"], opts["body"] or None
        )
        if not body:
            raise SystemExit(f"몸 모델을 못 찾았어요: {opts['model-dir']}")
        # 무기 찾는 차례 (12-03 검수): 모델 폴더의 WP_<이름>_S000_<쪽>_<무기> → 이름 규칙이 다른 전용 무기(EXTRA_WEAPONS)
        # → 전용 무기 폴더(E:\er-render\weapons\dedicated, 뼈 없는 전용 무기) → 몸 안에 든 무기면 그것(IN_BODY_WEAPONS)
        # → 공용 무기(E:\er-render\weapons\glb). --attach 파일이름@쪽,… 로 직접 정할 수도 (히스이 칼 3자루 비교)
        wroot = os.path.normpath(
            os.path.join(opts["model-dir"], "..", "..", "..", "weapons")
        )
        cw = opts["common-weapons"]
        if cw == "auto":
            cw = os.path.join(wroot, "glb")
        ded = opts["dedicated-weapons"]
        if ded == "auto":
            ded = os.path.join(wroot, "dedicated")
        folders = [opts["model-dir"], ded if ded != "0" else ""]
        how = "전용 무기"
        if opts["attach"]:
            attaches = []
            for spec in opts["attach"].split(","):
                stem, _, hand = spec.strip().partition("@")
                hand = (hand or "R").upper()
                path = find_glb(folders + [cw], stem)
                if not path:
                    raise SystemExit(f"--attach 무기 파일을 못 찾았어요: {stem}")
                attaches.append((path, "Weapon_" + hand, opts["weapon"] or "", hand))
            how = "정한 무기"
        if not attaches:
            attaches = extra_attaches(folders, opts["name"], opts["weapon"], opts["skin"])
        if not attaches and ded != "0":
            attaches = dedicated_attaches(
                ded, opts["name"], opts["skin"], opts["weapon"]
            )
        if not attaches and in_body_weapon(opts["name"]):
            print(
                "[er-render] 몸 모델 안의 무기를 써요 (공용 무기 안 붙임)", flush=True
            )
        elif not attaches and cw != "0":
            attaches = common_attaches(cw, opts["weapon"])
            how = "공용 무기"
        if attaches:
            print(
                f"[er-render] {how}: {', '.join(os.path.basename(a[0]) + ' → ' + a[1] for a in attaches)}",
                flush=True,
            )
    else:
        body, attaches = opts["model"], []
    # 고른 몸 모델의 서 있기 동작이 팔다리 뼈를 절반도 안 움직이면(경로가 안 맞음) 다음 후보로 (최대 5개).
    # 다 모자라면 가장 많이 움직이는 것 (12-02 미르카 L_Mirka · 블레어 V_Blair 팔다리 0개 → Mirka.glb · Blair.glb)
    tried = []
    proc_hide = set()
    # 다음 후보는 몸이 든 모델만 (설린: 찻잔만 든 모델이 동작은 붙어서 뽑혔는데 그림이 비었어요)
    cands = [body] + [o for o in others if looks_like_body(o)][:4]
    best = None
    for n, cand in enumerate(cands):
        if best is not None and n > 0:
            print(
                f"[er-render] {os.path.basename(tried[-1][0])}: 서 있기 동작이 팔다리 뼈를 {tried[-1][1]:.0%} 만 움직여요 → 다음 몸 모델",
                flush=True,
            )
        try:
            loaded = load_body(opts, cand, attaches)
        except Exception as err:  # noqa: BLE001
            # 가져오기가 깨지는 모델은 0점으로 다음 후보 (12-10 리 다이린 S005 로비 몸: glTF 가져오기 ZeroDivisionError)
            print(f"[er-render] {os.path.basename(cand)}: 가져오기 실패 ({type(err).__name__}) → 다음 몸 모델", flush=True)
            tried.append((cand, -1.0))
            continue
        arms, meshes, side, notes = loaded
        if opts["slots"].strip().lower() in ("procedural", "procedural-prop"):
            kind = "prop" if opts["slots"].strip().lower().endswith("prop") else "body"
            opts["slots"], proc_hide = make_procedural(meshes, kind)
            notes.append(f"procedural\t{opts['slots']}")
        actions, chosen = pick_for(arms, opts, attaches)
        idle_name = next((n2 for s2, n2 in chosen if s2 == "idle"), None)
        arm = main_arm(arms)
        # 서 있기 동작이 없는 몸은 0점 (12-04 알론소: 승리 동작 하나뿐인 Alonso_000_Body 가 1.0 으로 뽑혔어요)
        if not idle_name:
            ratio = 0.0
        else:
            ratio = body_ratio(arm, bpy.data.actions[idle_name]) if arm else 1.0
        tried.append((cand, ratio))
        if best is None or ratio > best[1]:
            best = (cand, ratio)
        if ratio >= 0.5:
            break
    if best is None:
        raise SystemExit("[er-render] 몸 모델을 하나도 못 가져왔어요")
    body = tried[-1][0]
    if tried[-1][1] < 0.5 and best[0] != body:
        body = best[0]
        arms, meshes, side, notes = load_body(opts, body, attaches)
        actions, chosen = pick_for(arms, opts, attaches)
    if len(tried) > 1:
        notes.append(
            "body-tried\t"
            + " ".join(f"{os.path.basename(c)}:{r:.2f}" for c, r in tried)
        )
    for line in notes:
        print("[er-render] " + line.replace("\t", " "), flush=True)
    drooped = droop_bones(arms, opts["name"])
    if drooped:
        notes.append(f"droop\t{drooped}")
    if not opts["model-dir"]:
        # 보스 · 동물 (12-04 검수): 큰 근육 뼈 크기 · 뒤집힌 뿌리 키 · 근육 뼈 따라가기.
        # 실험체 91명(--model-dir)은 12-04 검수를 통과한 그대로 두려고 안 해요
        scaled = normalize_bone_scale(arms)
        if scaled:
            notes.append(f"bone-scale\t{scaled}")
            print(f"[er-render] 크기가 큰 뼈 {scaled}개를 쉬는 크기 1 로 맞춰요", flush=True)
        held = hold_flipped_root(arms)
        if held:
            notes.append(f"hold-root\t{held}")
            print(f"[er-render] 뿌리 회전 키를 껐어요 ({held}개)", flush=True)
    muscles = capture_muscle_rest(arms)
    if muscles:
        notes.append(f"muscles\t{muscles}")
        print(f"[er-render] 근육 뼈 {muscles}개를 시작 · 끝 사이에 놓아요", flush=True)
    loose = anchor_loose_bones(arms, meshes)
    MOVED.clear()
    MOVED.update(loose)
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
    # --body 로 고른 몸은 Wp_Special 이어도 몸이라 보여요 (12-17 이안 악령 = Wp_Special_Lyanh_000_01_LOD1_upper · under)
    hide = hidden_meshes(paths, body_root, opts["name"] or "", r"^wp_special_" if opts["body"] else None)
    FORCE_HIDE.clear()
    FORCE_HIDE.update(
        ob.name
        for ob in meshes
        if JUNK_RX.search(mesh_path(ob))
        and (not body_root or mesh_path(ob).startswith(body_root))
    )
    FORCE_HIDE.update(proc_hide)
    # 몸 안 무기(IN_BODY_WEAPONS)는 꺼낸 모델의 기본 켜짐 값이 꺼져 있어도 보여요 (수아 게임 안 모델 망치는 기본 꺼짐)
    keep_rx = in_body_keep(opts["name"])
    rest = {
        ob.name: True
        if keep_rx and mesh_path(ob) not in hide and path_match(keep_rx, mesh_path(ob))
        else rest_visible(ob, side, hide)
        for ob in meshes
    }
    sc = bpy.context.scene
    sc.render.fps = 30
    by_name = {a.name: a for a in actions}

    with open(os.path.join(opts["out"], "actions.txt"), "w", encoding="utf-8") as f:
        f.write(f"model\t{os.path.basename(body)}\n")
        # 다시 렌더할 때 같은 인자를 쓰려고 남겨요 (12-18 전체 다시 렌더: 스크립트마다 인자가 달라서 모으기 힘들었어요)
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
        f.write("args\t" + " ".join(argv) + "\n")
        f.write(f"shading\t{opts.get('shading') or 'toon'}\n")
        # 12-19 고침 2차(스킨 몸은 그 스킨만 · 바닥 소품 · 손 마운트 대신 자리)로 렌더한 것인지 fix-1219.ps1 이 봐요
        f.write("rules\t1219\n")
        f.writelines(n + "\n" for n in notes)
        f.write(
            f"armatures\t{len(arms)}\tmeshes\t{len(meshes)}\tactions\t{len(actions)}\n"
        )
        f.writelines(f"pick\t{slot}\t{name}\n" for slot, name in chosen)
        for a in actions:
            s, e = a.frame_range
            f.write(f"action\t{a.name}\t{s:g}\t{e:g}\n")

    er_base = None
    if opts.get("shading") == "er":
        er_base = make_er_toon(meshes, opts["textures"])
    else:
        make_materials(meshes, opts["engine"].upper(), opts["textures"])
    # --pose-frame calm: 로비 서 있기에서 '평소에 서 있는' 장을 골라 그 장으로 (무기 붙이기 · 키 · 얼굴 방향 · 찍기 모두)
    if opts.get("pose-frame") == "calm" and arms:
        idle_name = next((n for sl, n in chosen if sl == "idle"), None)
        idle_act = by_name.get(idle_name) if idle_name else None
        if idle_act is not None and "+" not in (idle_name or ""):
            got = calm_frame(arms, idle_act)
            if got:
                f_best, sc_first, sc_best = got
                IDLE_START[idle_act.name] = f_best
                rel = f_best - idle_act.frame_range[0]
                print(f"[er-render] 서 있기 장 고르기: {idle_act.name} {rel:.1f}장째 (점수 첫 장 {sc_first:.2f} → {sc_best:.2f})", flush=True)
                with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
                    f.write(f"pose-frame\t{idle_act.name}\t{rel:.2f}\t{sc_first:.3f}\t{sc_best:.3f}\n")
    mounted = mount_rigs(arms, meshes, (opts["name"] or "").lower())
    if mounted:
        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
            f.writelines(f"mount-rig\t{r}\t{m}\tblade={b:.2f}\n" for r, m, b in mounted)
        for r, m, b in mounted:
            print(f"[er-render] 무기 뼈대를 손에: {r} → {m} (칼 길이 {b:.2f} m)", flush=True)
    follow_rx = opts["weapon-follow"] or FOLLOW_WEAPONS.get((opts["name"] or "").lower())
    if follow_rx and arms:
        followed = follow_weapons(arms, meshes, rest, actions, opts["name"] or "", follow_rx, opts["follow-bone"])
        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
            f.writelines(f"follow\t{p}\t{b}\t{d}\n" for p, b, d in followed)
        for p, b, d in followed:
            print(f"[er-render] 로비 무기를 손에: {p} → {b} ({d} m)", flush=True)
    # 서 있는 자세(고른 서 있기 동작 첫 장)로 키를 재요
    idle = next(
        (by_name[n] for s, n in chosen if s == "idle"), actions[0] if actions else None
    )
    if idle and arms:
        set_action(arms, idle)
        f0 = idle_start(idle)
        sc.frame_set(math.floor(f0), subframe=f0 - math.floor(f0))
        settle_loose(arms, loose)
        hang_springs(arms, idle)
        follow_twists(arms, idle)
    idle_t = (idle_start(idle) - idle.frame_range[0]) / 24.0 if idle else 0.0
    apply_visibility(meshes, side, rest, idle.name if idle else "", idle_t)
    # 몸에서 멀리 떨어진 부품 · 뼈 정리 (12-02 하트 · 헨리 · 유민 · 설린 · 펜리르)
    stray = mask_stray_bones(meshes, arms)
    tidy = tidy_parts(meshes, rest, arms, opts["name"] or "", opts.get("skin") or "S000")
    apply_visibility(meshes, side, rest, idle.name if idle else "", idle_t)
    debug_boxes(meshes, arms)
    apply_visibility(meshes, side, rest, idle.name if idle else "", idle_t)
    hidden = [
        mesh_path(ob) for ob in meshes if not rest[ob.name] or ob.name in FORCE_HIDE
    ]
    with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
        f.writelines(f"tidy\t{p}\t{why}\n" for p, why in tidy)
        if stray:
            f.write("stray-bones\t" + " ".join(stray) + "\n")
        f.writelines(f"hidden\t{p}\n" for p in hidden)
    for p, why in tidy:
        print(f"[er-render] 숨김 ({why}): {p}", flush=True)
    if stray:
        print(f"[er-render] 멀리 떨어진 뼈 꼭짓점 지움: {' '.join(stray)}", flush=True)
    shown = [ob for ob in meshes if not ob.hide_render] or meshes
    # 머리 위에 크게 뜬 소품(샬럿 후광)은 키에서 빼고, 그만큼 화면을 넓혀요 (er_glb.FRAME_IGNORE, 12-11)
    frame_rx, frame_k = FRAME_IGNORE.get((opts["name"] or "").lower(), (None, 1.0))
    # 12-18: 자기 무기(로비 무기를 손에 붙인 것 · 새로 넣은 몸 안 무기)는 키에서 빼요 — 케네스 큰 도끼 · 테오도르 총을
    # 키로 재면 실험체가 작아져요 (12-10 샬럿 후광과 같은 문제). 그림은 fit 으로 넓어져서 안 잘려요
    own_rx = in_body_keep(opts["name"]) if (opts["name"] or "").lower() in OWN_WEAPON_NAMES else None
    framed = [
        ob
        for ob in shown
        if not (frame_rx and re.search(frame_rx, mesh_path(ob).split("/")[-1]))
        and not mesh_path(ob).endswith("#follow")
        and not (own_rx and path_match(own_rx, mesh_path(ob)))
    ] or shown
    lo, hi = world_bbox(framed)
    height = hi.z - lo.z
    if er_base is not None:
        add_outline_er(meshes, height * float(opts["outline"]), er_base)
    else:
        add_outline(meshes, height * float(opts["outline"]))
    cam, height = setup_scene(opts, lo, hi)
    if frame_k != 1.0:
        cam.data.ortho_scale *= frame_k
        print(f"[er-render] 키는 몸만 · 화면 {frame_k}배 ({len(shown) - len(framed)}개 소품 뺌)", flush=True)
    # 12-18 SG "진화체 크기 모두 동일 · 나무위키 키에 따라 크기 표": 그림의 1 m 가 몇 픽셀인지(화면 높이 ortho ÷ 크기)와
    # 몸 키(뼈: 쉬는 자세 머리 · 발목, 서 있기 머리)를 남겨서, 따로 재지 않고 크기 표를 만들어요 (render_size.py)
    try:
        fr = {"height": height, "ortho": cam.data.ortho_scale, "k": frame_k, "size": int(opts["size"]), "floor": lo.z}
        arm0 = main_arm(arms) if arms else None
        if arm0 is not None:
            mw = arm0.matrix_world
            for key, bname in (("head_rest", "Bip001 Head"), ("foot_rest", "Bip001 L Foot")):
                bone = arm0.data.bones.get(bname)
                if bone is not None:
                    fr[key] = (mw @ bone.head_local).z
            pb = arm0.pose.bones.get("Bip001 Head")
            if pb is not None:
                fr["head_idle"] = (mw @ pb.head).z - lo.z
        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
            f.write("frame\t" + "\t".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in fr.items()) + "\n")
    except Exception as err:  # noqa: BLE001
        print(f"[er-render] frame 기록 못 함: {err}", flush=True)
    size = int(opts["size"])
    thumb_factor = max(1, size // max(1, int(opts["thumb"])))
    pixel = int(opts["pixel"])
    pixel_factor = max(1, size // pixel) if pixel else 0
    mn, mx = int(opts["min-frames"]), int(opts["max-frames"])

    rb = root_bone(arms) if opts["follow-root"] != "0" else None
    if idle and rb:
        set_action(arms, idle)
        f0 = idle_start(idle)
        sc.frame_set(math.floor(f0), subframe=f0 - math.floor(f0))
        settle_loose(arms, loose)
        hang_springs(arms, idle)
        follow_twists(arms, idle)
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
    base_ortho = cam.data.ortho_scale
    still_only = opts["still-only"] == "1"
    if still_only:
        chosen = [c for c in chosen if c[0] == "idle"][:1] or chosen[:1]
    yaws = {}
    if "pick" in opts["views"]:
        if opts["pick-yaw"]:
            yaws["pick"] = float(opts["pick-yaw"])
        else:
            facing = find_facing([ob for ob in meshes if not ob.hide_render], arms)
            yaws["pick"] = pick_yaw(facing, float(opts["pick-turn"])) if facing else -60.0
            print(f"[er-render] pick: 얼굴 방향 {tuple(round(v, 2) for v in facing) if facing else '못 찾음'} → yaw {yaws['pick']:.1f}", flush=True)
        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
            f.write(f"pick-yaw\t{yaws['pick']:.1f}\n")
    fy = opts["front-yaw"].strip().lower()
    if fy and "front" in opts["views"]:
        if fy == "auto":
            facing = find_facing([ob for ob in meshes if not ob.hide_render], arms)
            if facing is not None:
                cdir = (math.sin(math.radians(35.0)), -math.cos(math.radians(35.0)))
                ang = math.degrees(math.acos(max(-1.0, min(1.0, facing.x * cdir[0] + facing.y * cdir[1]))))
                if ang > 70.0:
                    yaws["front"] = pick_yaw(facing, 35.0)
                print(f"[er-render] front: 얼굴 방향 {tuple(round(v, 2) for v in facing)} · 35° 카메라와 {ang:.0f}° → yaw {yaws.get('front', 35.0):.1f}", flush=True)
            else:
                print("[er-render] front: 얼굴 방향을 못 찾아서 35° 그대로", flush=True)
        else:
            yaws["front"] = float(fy)
        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
            f.write(f"front-yaw\t{yaws.get('front', 35.0):.1f}\n")
    lift_opt = opts["lift"].strip().lower()
    lift_slots = None if not lift_opt else (set() if lift_opt == "auto" else {x.strip() for x in lift_opt.split(",") if x.strip()})
    ground_z = 0.0
    if lift_slots is not None and idle:
        ground_z = lowest_zs(meshes, side, rest, arms, loose, [(idle, idle.frame_range[0], idle.frame_range[1])], [0.0])[0]
        print(f"[er-render] 땅 높이(서 있기 첫 장 가장 낮은 곳) {ground_z:.3f} m", flush=True)
    for view in [v.strip() for v in opts["views"].split(",") if v.strip()]:
        layout["views"][view] = []
        cam.data.ortho_scale = base_ortho
        sc.render.resolution_x = sc.render.resolution_y = size
        place_camera(cam, view, lo, hi, height, yaws.get(view))
        cam_home = cam.location.copy()
        # matrix_world 는 장면이 다시 계산되기 전엔 옛값이라(앞 장면 · 처음엔 단위 행렬) 회전에서 바로 구해요
        axes = cam.rotation_euler.to_matrix()
        right = axes.col[0].normalized()
        up = axes.col[1].normalized()
        rows_px, rows_thumb = [], []
        plans = []
        for slot, name in chosen:
            segs = action_segments(name, by_name)
            if not segs:
                continue
            action = segs[0][0]
            set_action(arms, action)
            # 한 장만 찍는 서 있기(고르기 그림)는 --pose-frame calm 으로 고른 장부터
            start = idle_start(action) - segs[0][1] if (still_only and slot == "idle" and action.name in IDLE_START) else 0.0
            length = max(sum(e0 - s0 for _, s0, e0 in segs), 1)
            seconds = length / 24.0  # glTF 가져오기는 24fps 로 키를 놓아요
            # 이은 동작은 조각이 많아서 장 수 한도를 조금 늘려요 (12 → 16)
            cap_n = mx + 4 if len(segs) > 1 else mx
            count = 1 if still_only else int(min(cap_n, max(mn, round(seconds * 10))))
            loop = slot == "idle"
            frames = [
                start + length * i / (count if loop else max(count - 1, 1))
                for i in range(count)
            ]
            folder = os.path.join(opts["out"], view, slot)
            os.makedirs(folder, exist_ok=True)
            # 골반이 키의 25% 넘게 옆으로 가는 동작(대시 등)만 카메라가 따라가요. 작은 흔들림은 그대로
            # 높이 뛰는 동작(아델라 R 4m)은 골반이 키의 40% 넘게 올라간 만큼만 카메라도 올라가요 (12-03)
            side_x = [0.0] * len(frames)
            rise = [0.0] * len(frames)
            if rb and idle:
                cur = None
                for i, vf in enumerate(frames):
                    act, fr = seg_at(segs, vf)
                    if act is not cur:
                        set_action(arms, act)
                        cur = act
                    sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
                    settle_loose(arms, loose)
                    hang_springs(arms, act)
                    follow_twists(arms, act)
                    moved = root_pos(rb) - root_rest
                    side_x[i] = moved.dot(right)
                    rise[i] = max(0.0, moved.dot(up) - 0.4 * height)
                if max(abs(x) for x in side_x) < 0.25 * height:
                    side_x = [0.0] * len(frames)
            shifts = [right * x + up * z for x, z in zip(side_x, rise, strict=True)]
            if lift_slots is not None and slot != "idle" and (not lift_slots or slot in lift_slots):
                lifts = action_sink(meshes, side, rest, arms, loose, segs, frames, ground_z, height)
                if max(lifts) > 0:
                    # 카메라를 월드 아래로 = 그림 속 몸이 그만큼 위로 (발 기준점 · 그림자는 서 있기 그대로)
                    shifts = [sh + Vector((0.0, 0.0, -lf)) for sh, lf in zip(shifts, lifts, strict=True)]
                    print(f"[er-render] {view} {slot}: 땅 밑으로 들어간 장을 올림 (가장 깊은 곳 {max(lifts):.2f} m, {sum(lf > 0 for lf in lifts)}/{len(lifts)}장)", flush=True)
                    with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
                        f.write(f"lift\t{view}\t{slot}\t" + ",".join(f"{lf:.3f}" for lf in lifts) + "\n")
            plans.append((slot, name, action, frames, shifts, start, segs))
        view_size, view_thumb = size, thumb_factor
        cap = float(opts["fit"])
        if cap > 1:
            view_size, ortho, dx, dy = fit_frame(
                meshes,
                side,
                rest,
                arms,
                loose,
                plans,
                cam_home,
                right,
                up,
                base_ortho,
                size,
                cap,
            )
            if view_size != size:
                cam.data.ortho_scale = ortho
                sc.render.resolution_x = sc.render.resolution_y = view_size
                cam_home = cam_home + right * dx + up * dy
                view_thumb = max(1, view_size // max(1, int(opts["thumb"])))
                print(
                    f"[er-render] {view}: 동작이 화면 밖으로 나가서 그림을 {view_size}px 로 키워요 "
                    f"(가운데 옮김 {dx:+.2f}, {dy:+.2f} m)",
                    flush=True,
                )
        layout.setdefault("view_size", {})[view] = view_size
        for slot, name, action, frames, shifts, start, segs in plans:
            count = len(frames)
            folder = os.path.join(opts["out"], view, slot)
            imgs_px, imgs_thumb = [], []
            cur = None
            for i, vf in enumerate(frames):
                act, fr = seg_at(segs, vf)
                if act is not cur:
                    set_action(arms, act)
                    cur = act
                sc.frame_set(math.floor(fr), subframe=fr - math.floor(fr))
                settle_loose(arms, loose)
                hang_springs(arms, act)
                follow_twists(arms, act)
                cam.location = cam_home + shifts[i]
                apply_visibility(meshes, side, rest, act.name, (fr - act.frame_range[0]) / 24.0)
                path = os.path.join(folder, f"{i:02d}.png")
                sc.render.filepath = path
                bpy.ops.render.render(write_still=True)
                full = load_png(path)
                if slot == chosen[0][0] and i == 0:
                    save_png(full, os.path.join(opts["out"], f"still_{view}.png"))
                    if still_only:
                        # 발 기준점(가로 가운데 · 바닥)이 그림의 어디인지 — 고르기 화면 그림을 발판에 세울 때 (import_pick.py)
                        from bpy_extras.object_utils import world_to_camera_view

                        bpy.context.view_layer.update()
                        foot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
                        u = world_to_camera_view(sc, cam, foot)
                        with open(os.path.join(opts["out"], "actions.txt"), "a", encoding="utf-8") as f:
                            f.write(f"still-anchor\t{view}\t{u.x * view_size:.1f}\t{(1 - u.y) * view_size:.1f}\t{view_size}\n")
                imgs_thumb.append(shrink(full, view_thumb))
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
