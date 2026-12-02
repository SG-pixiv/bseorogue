# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 루미아 섬 지역 배경 렌더 (블렌더 5.x, 배경 실행)

  blender -b --factory-startup -P render_map.py -- --glb-dir <maps\\glb> --out <maps\\render>
      [--areas Alley,Hotel] [--yaws 0,90,180,270] [--size 1920x1080] [--distance 62] [--pitch 18]
      [--radius 95] [--fov 62] [--shift 0.2] [--clear 7] [--engine EEVEE] [--brush 0] [--tex-dir <maps\\tex>]
건물 색 (12-02 밤): --tex-dir 의 <재질 이름>.png (map_textures.py 가 텍스처 배열에서 꺼낸 색 그림)이 있으면 그 재질의 색으로 바꿔 써요.
없으면 꺼낸 그대로 (색 자리에 노멀 맵이 들어가 분홍 · 하얀 면이던 것).

땅 기준 (SG 12-02 14:07): 실험체가 설 땅(지역 깃발 밑동 높이, 가운데)이 그림 아래쪽(shift)에 오고, 넓은 화각(62°)으로
멀리(62m) 빼서 옆 · 뒤 배경으로 어디인지 알아보게. 설 자리 7m 안의 작은 소품은 빼요. 기울기(pitch 18°)는 실험체 렌더와 같게. 실험체가 서는 자리와 맞게 배경을 살짝 비스듬히 까는 건
렌더해서 전투 화면에 놓아 본 뒤 고쳐요 (SG 12-02 12:28).

map-export.ps1 이 꺼낸 .glb (이름 = 장면 경로, '/' 대신 '~'):
  Map_Lumia_01~<묶음>.glb (건물 · 소품 18묶음) · Grass~Grass_<지역>.glb · Envrionment~Trees.glb 등
  Envrionment~Lumia_Banner_Set.glb 의 지역 깃발 21개 위치를 지역 가운데로 써요 (좌표 변환을 따로 안 해도 맞아요).

나무 · 바위 · 담쟁이 · 바다 · 전봇대 · 신호등 · 깃발은 처음에 한 번 불러 두고, 건물 묶음 · 풀은 지역마다 근처 것(AREA_GROUPS)만
불렀다가 다음 지역에 안 쓰면 지워요 (12-02 첫 실행: 한 번에 다 부르니 덤불 4만 개 + 풀 2만 개로 30분 넘게 불러오기만 함).
지역마다 카메라를 깃발 위치에 두고 yaw 4방향으로 찍어요. 가운데에서 radius 미터 넘게 떨어진 물체는 그 지역 렌더에서 빼요.
결과: <out>/<지역>_<yaw>.png · <out>/sheet.png (작게 모아 본 것) · <out>/areas.json
"""

import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

AREAS_KO = {
    "Alley": "골목길",
    "Archery": "양궁장",
    "BargeShip": "바지선",
    "Cemetery": "묘지",
    "Church": "성당",
    "Factory": "공장",
    "FireStation": "소방서",
    "Forest": "숲",
    "GasStation": "주유소",
    "Harbor": "항구",
    "Hospital": "병원",
    "Hotel": "호텔",
    "Laboratory": "연구소",
    "PoliceStation": "경찰서",
    "Pond": "연못",
    "Sandy_Beach": "모래사장",
    "School": "학교",
    "Stream": "개울",
    "Temple": "절",
    "Uptown": "고급 주택가",
    "Warehouse": "창고",
}
SKIP_GLB = ("~ReadyRoom", "~Event", "Seceret_Laboratory")
# 처음에 한 번만 불러 두는 섬 전체 묶음 (나머지 건물 · 풀 묶음은 지역마다 근처 것만 불렀다가 지워요)
BASE_GLB = (
    "Lumia_Banner_Set",
    "Envrionment~Trees",
    "Envrionment~Rocks",
    "Envrionment~Ivy",
    "Envrionment~Sea",
    "Envrionment~UtilityPoles",
    "Envrionment~Traffic_light",
)
# 덤불(System_Brush)은 날씨마다 같은 덤불이 따로 있어 물체가 4만 개 넘게 → 기본으로 빼요 (--brush 1 이면 넣음)
BRUSH_GLB = "Envrionment~System_Brush"
# 지역(깃발) → 그 지역 물체가 든 건물 묶음 (12-02 map-check: 깃발과 가까운 물체 비율 5% 넘는 묶음)
AREA_GROUPS = {
    "Alley": ["Alley", "Downtown"],
    "GasStation": ["Alley", "School", "Archery"],
    "PoliceStation": ["Downtown", "Temple", "Alley"],
    "FireStation": ["Downtown", "School"],
    "Archery": ["Archery", "School"],
    "School": ["School", "Archery", "Hotel"],
    "Hotel": ["Hotel", "Sandy_Beach", "School"],
    "Sandy_Beach": ["Sandy_Beach", "Hotel", "Forest"],
    "Forest": ["Forest", "Laboratory", "Uptown"],
    "Uptown": ["Uptown", "Forest"],
    "Laboratory": ["Laboratory", "Cemetery", "Forest", "Downtown"],
    "Cemetery": ["Cemetery", "Church"],
    "Church": ["Church", "Cemetery"],
    "Warehouse": ["Harbor", "Church"],
    "Harbor": ["Harbor", "Factory"],
    "BargeShip": ["Barge", "Factory"],
    "Factory": ["Factory", "Barge", "Harbor"],
    "Hospital": ["Hospital", "Pond"],
    "Pond": ["Pond", "Hospital"],
    "Stream": ["Pond", "Hospital", "Temple"],
    "Temple": ["Temple", "Pond"],
}
# 건물 묶음 → 그 묶음의 풀
GRASS_OF = {
    "Alley": "Grass_Alley",
    "Archery": "Grass_Archery",
    "Cemetery": "Grass_Cemetry",
    "Church": "Grass_Church",
    "Downtown": "Grass_Downtown",
    "Factory": "Grass_Factory",
    "Forest": "Grass_Forest",
    "Harbor": "Grass_Harbor",
    "Hospital": "Grass_Hospital",
    "Hotel": "Grass_Hotel",
    "Pond": "Grass_Pond",
    "Sandy_Beach": "Grass_SandBeach",
    "School": "Grass_School",
    "Temple": "Grass_Temple",
    "Uptown": "Grass_Uptown",
}
# 묶음을 덜 바꾸게 도는 순서 (이웃 지역끼리)
AREA_ORDER = [
    "Alley",
    "GasStation",
    "PoliceStation",
    "FireStation",
    "Archery",
    "School",
    "Hotel",
    "Sandy_Beach",
    "Forest",
    "Uptown",
    "Laboratory",
    "Cemetery",
    "Church",
    "Warehouse",
    "Harbor",
    "BargeShip",
    "Factory",
    "Hospital",
    "Pond",
    "Stream",
    "Temple",
]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {
        "glb-dir": "",
        "out": "",
        "areas": "",
        "yaws": "0,90,180,270",
        "size": "1920x1080",
        "distance": "62",
        "pitch": "18",
        "radius": "95",
        "fov": "62",
        "engine": "EEVEE",
        "brush": "0",
        "shift": "0.2",
        "clear": "7",
        "tex-dir": "",
    }
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key not in opts or i + 1 >= len(argv):
            raise SystemExit(f"모르는 옵션: {argv[i]}")
        opts[key] = argv[i + 1]
        i += 2
    if not opts["glb-dir"] or not opts["out"]:
        raise SystemExit(__doc__)
    return opts


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(path):
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=path)
    except Exception as e:  # noqa: BLE001 — 한 묶음이 안 읽혀도 나머지로
        print(f"[er-map] 못 읽음 {os.path.basename(path)}: {e}", flush=True)
        return []
    return [o for o in bpy.data.objects if o not in before]


# 그림에 안 넣는 도우미 메시 (12-03): 가짜 그림자 상자(_SH, Common_System_FakeShadow) · 지붕 숨김 판정(FadeColl) ·
# 기준점(Anchor) — 하얀 상자 · 판으로 찍혀 땅 · 건물을 덮었어요. 재질 Lit(유니티 기본 회색)은 이런 도우미에만 써요
JUNK_MAT_RX = re.compile(r"(?i)^(common_system_fakeshadow|lit)(\.\d{3})?$")
JUNK_NAME_RX = re.compile(r"(?i)(_sh|fadecoll?|_coll|_anchor)(\.\d{3})?$")
# 물 (Water4Simple_*): 색 자리에 물결 노멀 맵이 들어가 분홍 바다 → 물빛 (게임 _BaseColor · _ReflectionColor 사이, sRGB)
WATER_RX = re.compile(r"(?i)^water4simple|^fx_.*water")
WATER_SRGB = (0.16, 0.36, 0.38)
# 색 자리에 들어간 노멀 맵 이름 (…N.png · …_N · Normal) → 색 그림이 없으면 회색으로
NORMAL_IMG_RX = re.compile(r"N\.(png|jpe?g|tga)$|(?i:normal)")


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def drop_junk(objs):
    """도우미 메시를 지우고 남은 오브젝트들"""
    keep = []
    for o in objs:
        mats = [s.material.name for s in o.material_slots if s.material] if o.type == "MESH" else []
        if o.type == "MESH" and (
            JUNK_NAME_RX.search(o.name) or (mats and all(JUNK_MAT_RX.search(m) for m in mats))
        ):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        keep.append(o)
    return keep


def base_image_name(bsdf):
    for link in bsdf.inputs["Base Color"].links:
        node = link.from_node
        if node.type == "TEX_IMAGE" and node.image:
            return node.image.name
    return ""


def fix_without_png(mat, bsdf):
    """색 그림이 없는 재질: 물은 물빛, 색 자리에 노멀 맵이 있으면 회색"""
    name = re.sub(r"\.\d{3}$", "", mat.name)
    links = mat.node_tree.links
    if WATER_RX.search(name):
        for link in list(bsdf.inputs["Base Color"].links):
            links.remove(link)
        bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in WATER_SRGB], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08
        for link in list(bsdf.inputs["Alpha"].links):
            links.remove(link)
        bsdf.inputs["Alpha"].default_value = 1.0
        return True
    if NORMAL_IMG_RX.search(base_image_name(bsdf)):
        for link in list(bsdf.inputs["Base Color"].links):
            links.remove(link)
        bsdf.inputs["Base Color"].default_value = (0.42, 0.42, 0.42, 1.0)
        return True
    return False


def use_alpha(mat, bsdf, tex):
    """색 그림의 알파로 잘라내요 (풀 · 나뭇잎 · 덤불: 알파를 안 쓰면 검은 네모로 찍혔어요)"""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    cut = nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.5
    cut.location = (tex.location.x + 250, tex.location.y - 250)
    for link in list(bsdf.inputs["Alpha"].links):
        links.remove(link)
    links.new(tex.outputs["Alpha"], cut.inputs[0])
    links.new(cut.outputs["Value"], bsdf.inputs["Alpha"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    elif hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"


def safe_name(name):
    """윈도 파일 이름에 못 쓰는 글자를 _ 로 (map_textures.py 와 같은 규칙)"""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip() or "_"


def apply_textures(objs, tex_dir):
    """재질 색을 tex_dir/<재질>.png 로 (블렌더가 붙인 .001 같은 꼬리는 떼고 찾아요). 바꾼 재질 수"""
    if not tex_dir:
        return 0
    count = 0
    for ob in objs:
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            mat = slot.material
            # 지역을 바꿀 때 지웠다 다시 부른 재질은 같은 이름이라도 새 것이라, 재질 자체에 표시해요
            if mat is None or mat.get("er_tex") is not None:
                continue
            base = re.sub(r"\.\d{3}$", "", mat.name)
            path = os.path.join(tex_dir, safe_name(base) + ".png")
            mat["er_tex"] = int(os.path.exists(path))
            if not mat.node_tree:
                continue
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            if not mat["er_tex"]:
                fix_without_png(mat, bsdf)
                continue
            img = bpy.data.images.get(os.path.basename(path)) or bpy.data.images.load(path, check_existing=True)
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.location = (bsdf.location.x - 400, bsdf.location.y + 200)
            # 같은 UV (꺼낸 메시는 UV 하나)
            for link in list(bsdf.inputs["Base Color"].links):
                links.remove(link)
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if img.depth == 32:
                use_alpha(mat, bsdf, tex)
            # 색 자리에 있던 노멀 맵이 거칠기 · 노멀로도 이어져 있으면 그대로 둬요 (빛만 조금 달라요)
            count += 1
    return count


def world_center(ob):
    if ob.type == "MESH" and ob.data and len(ob.data.vertices):
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        return sum(pts, Vector()) / 8.0
    return ob.matrix_world.translation.copy()


def world_radius(ob):
    """월드 bbox 대각선의 반"""
    if ob.type == "MESH" and ob.data and len(ob.data.vertices):
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        lo = Vector(
            (min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))
        )
        hi = Vector(
            (max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
        )
        return (hi - lo).length / 2.0
    return 0.0


def segment_distance(a, b, p):
    """선분 a→b 위 가장 가까운 점의 비율 t(0~1) 와 거리"""
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return t, (a + ab * t - p).length


def banner_ground(objs):
    """지역 이름 노드 → 그 아래 메시들의 가장 낮은 z (깃발 밑동 = 땅)"""
    out = {}
    by_name = {o.name.split(".")[0]: o for o in objs}
    for area in AREAS_KO:
        node = by_name.get(area)
        if node is None:
            continue
        zs = [
            (k.matrix_world @ Vector(corner)).z
            for k in node.children_recursive
            if k.type == "MESH"
            for corner in k.bound_box
        ]
        out[area] = min(zs) if zs else node.matrix_world.translation.z
    return out


def banner_centers(objs):
    """Lumia_Banner_Set 아래 지역 이름 노드 → 그 아래 메시들의 가운데 (없으면 노드 위치)"""
    centers = {}
    by_name = {o.name.split(".")[0]: o for o in objs}
    for area in AREAS_KO:
        node = by_name.get(area)
        if node is None:
            continue
        kids = [c for c in node.children_recursive if c.type == "MESH"]
        if kids:
            pts = [world_center(c) for c in kids]
            centers[area] = sum(pts, Vector()) / len(pts)
        else:
            centers[area] = node.matrix_world.translation.copy()
    return centers


def setup_world(engine, size):
    sc = bpy.context.scene
    w, h = (int(x) for x in size.lower().split("x"))
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    if engine.upper() == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.samples = 64
    else:
        sc.render.engine = (
            "BLENDER_EEVEE_NEXT"
            if "BLENDER_EEVEE_NEXT"
            in [
                e.identifier
                for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
            ]
            else "BLENDER_EEVEE"
        )
    world = bpy.data.worlds.new("ER_Sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.76, 0.92, 1.0)  # 맑은 하늘
    bg.inputs[1].default_value = 0.9
    sun = bpy.data.lights.new("ER_Sun", "SUN")
    sun.energy = 2.4
    sun.angle = math.radians(3)
    so = bpy.data.objects.new("ER_Sun", sun)
    so.rotation_euler = (math.radians(52), 0, math.radians(35))
    sc.collection.objects.link(so)
    try:
        sc.view_settings.view_transform = "AgX"  # 밝은 곳이 하얗게 날아가지 않게
    except TypeError:
        sc.view_settings.view_transform = "Filmic"
    return sc


def main():
    opts = parse_args()
    clear_scene()
    sc = setup_world(opts["engine"], opts["size"])
    os.makedirs(opts["out"], exist_ok=True)

    glb_dir = opts["glb-dir"]
    files = sorted(
        f
        for f in os.listdir(glb_dir)
        if f.lower().endswith(".glb") and not any(x in f for x in SKIP_GLB)
    )
    base = [
        f
        for f in files
        if any(b in f for b in BASE_GLB) or (opts["brush"] == "1" and BRUSH_GLB in f)
    ]
    banner_objs, base_objs = [], []
    for f in base:
        objs = drop_junk(import_glb(os.path.join(glb_dir, f)))
        n = apply_textures(objs, opts["tex-dir"])
        print(f"[er-map] {f}: {len(objs)} (섬 전체, 색 그림 {n}개)", flush=True)
        if "Lumia_Banner_Set" in f:
            banner_objs = objs
        base_objs += objs
    centers = banner_centers(banner_objs)
    if not centers:
        raise SystemExit("지역 깃발(Lumia_Banner_Set)을 못 찾았어요")
    ground_of = banner_ground(banner_objs)
    for o in banner_objs:  # 깃발 자체는 그림에 안 넣어요
        o.hide_render = True
    banner_set = set(banner_objs)

    def group_file(group):
        for f in files:
            if (
                f.startswith(f"Map_Lumia_01~{group}.")
                or f == f"Map_Lumia_01~{group}.glb"
            ):
                return f
            if f.startswith(f"Grass~{group}.") or f == f"Grass~{group}.glb":
                return f
        return None

    loaded = {}  # 파일 → 물체들

    def need_files(area):
        out = []
        for g in AREA_GROUPS.get(area, []):
            for name in (g, GRASS_OF.get(g)):
                f = group_file(name) if name else None
                if f and f not in out:
                    out.append(f)
        return out

    want = [
        a
        for a in (opts["areas"].split(",") if opts["areas"] else AREA_ORDER)
        if a in centers
    ]
    yaws = [float(y) for y in opts["yaws"].split(",") if y.strip()]
    dist, pitch, radius = (
        float(opts["distance"]),
        math.radians(float(opts["pitch"])),
        float(opts["radius"]),
    )
    cam_data = bpy.data.cameras.new("ER_Cam")
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(float(opts["fov"]))
    cam_data.clip_end = 1000
    # 서는 땅(가운데)이 그림 아래쪽에 오게 화면을 위로 밀어요 (배경 건물은 위 · 옆에 보이게)
    cam_data.shift_y = float(opts["shift"])
    cam = bpy.data.objects.new("ER_Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    up = Vector((0, 0, 1))
    info = {"areas": {}, "yaws": yaws, "size": opts["size"]}
    for area in want:
        need = need_files(area)
        for f in [
            f for f in loaded if f not in need
        ]:  # 이번 지역에 안 쓰는 묶음은 지워요
            objs = [o for o in loaded.pop(f) if o.name in bpy.data.objects]
            bpy.data.batch_remove(objs)
            bpy.data.orphans_purge(do_recursive=True)
        for f in need:
            if f not in loaded:
                loaded[f] = drop_junk(import_glb(os.path.join(glb_dir, f)))
                n = apply_textures(loaded[f], opts["tex-dir"])
                print(f"[er-map] {f}: {len(loaded[f])} (색 그림 {n}개)", flush=True)
        meshes = [
            o for o in bpy.data.objects if o.type == "MESH" and o not in banner_set
        ]
        c = centers[area]
        pos = {o.name: world_center(o) for o in meshes}
        rad = {o.name: world_radius(o) for o in meshes}
        # 땅 높이: 가운데 가까운 메시들의 낮은 쪽
        # 땅 높이 = 지역 깃발 밑동 (깃발은 땅에 서 있어요). 실험체는 이 높이의 가운데 땅에 서요
        ground = ground_of.get(area, c.z)
        target = Vector((c.x, c.y, ground))
        shown = 0
        clear = float(opts["clear"])
        for o in meshes:
            far = (pos[o.name].xy - c.xy).length > radius
            # 실험체가 설 자리(가운데 clear m 안)의 작은 소품은 빼요 (바닥 · 큰 건물은 그대로)
            standing = (
                (pos[o.name].xy - target.xy).length < clear
                and rad[o.name] < 6
                and pos[o.name].z > ground + 0.3
            )
            o.hide_render = far or standing
            shown += not o.hide_render
        files_out = []
        for yaw in yaws:
            a = math.radians(yaw)
            back = Vector((math.sin(a), -math.cos(a), 0)) * (dist * math.cos(pitch))
            cam.location = target + back + up * (dist * math.sin(pitch))
            direction = target - cam.location
            cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            # 카메라와 가운데 사이를 가리는 건물 · 지붕 · 나무는 이 방향 그림에서만 빼요 (12-02 첫 렌더: 지붕 · 벽만 찍힌 칸이 많았음)
            blockers = []
            for o in meshes:
                if o.hide_render:
                    continue
                t, d = segment_distance(cam.location, target, pos[o.name])
                if 0.0 < t < 0.85 and d < rad[o.name] * 0.9 + 1.5:
                    o.hide_render = True
                    blockers.append(o)
            path = os.path.join(opts["out"], f"{area}_{int(yaw):03d}.png")
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            for o in blockers:
                o.hide_render = False
            files_out.append(os.path.basename(path))
            print(
                f"[er-map] {area} ({AREAS_KO[area]}) yaw {int(yaw)}: {shown}개",
                flush=True,
            )
        info["areas"][area] = {
            "ko": AREAS_KO[area],
            "center": [round(c.x, 2), round(c.y, 2), round(ground, 2)],
            "groups": need,
            "shown": shown,
            "files": files_out,
        }
    with open(os.path.join(opts["out"], "areas.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    make_sheet(opts["out"], info)
    print("[er-map] 끝", flush=True)


def make_sheet(out, info):
    """지역 × yaw 를 작게 모아 한 장 (블렌더 이미지로, PIL 없이)"""
    rows = list(info["areas"].items())
    if not rows:
        return
    cw, ch = 384, 216
    cols = len(info["yaws"])
    W, H = cols * cw, len(rows) * ch
    sheet = bpy.data.images.new("ER_Sheet", W, H, alpha=False)
    px = [0.0] * (W * H * 4)
    for r, (area, a) in enumerate(rows):
        for k, name in enumerate(a["files"]):
            img = bpy.data.images.load(os.path.join(out, name))
            img.scale(cw, ch)
            src = list(img.pixels)
            y0 = (len(rows) - 1 - r) * ch
            for y in range(ch):
                d = ((y0 + y) * W + k * cw) * 4
                s = y * cw * 4
                px[d : d + cw * 4] = src[s : s + cw * 4]
            bpy.data.images.remove(img)
    sheet.pixels = px
    sheet.filepath_raw = os.path.join(out, "sheet.png")
    sheet.file_format = "PNG"
    sheet.save()


if __name__ == "__main__":
    main()
