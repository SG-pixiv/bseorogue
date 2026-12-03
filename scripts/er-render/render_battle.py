# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 전투 배경 렌더 — 실험체가 설 땅 기준 (블렌더 5.x, 배경 실행)
  blender -b --factory-startup -P render_battle.py -- --glb-dir <maps\\glb> --out <maps\\battle>
      [--tex-dir <maps\\tex>] [--areas Alley,Uptown] [--yaws 0,90,180,270] [--fov 30] [--pitch 18]
      [--human 1.7] [--size 1920x1080] [--percent 100] [--engine EEVEE] [--brush 0] [--search 30]

SG 12-03 09:19 "렌더된 캐릭터와 맵을 합쳐서 보여줘" · "최대한 자연스러워 보이게 맵 바닥기준으로 캐릭터를 배치".
render_map.py 의 지역 그림은 62m 밖에서 넓게 찍은 것이라 실험체를 바닥에 맞춰 놓으면 키가 50px 안팎으로 아주 작아요.
그래서 전투 화면용으로 카메라를 따로 풀어요:
- 게임 화면(320×180 칸 × 6 = 1920×1080)에서 실험체 발 위치는 정해져 있어요 (pokemon.ts: 플레이어 106,148 · 적 236,84,
  발 기준점은 그림 칸 아래에서 3칸 위). 적(앞모습)의 키는 70칸 = 420px (12-03 11:10 전엔 80칸 = 480px).
- 실험체 렌더와 같은 기울기(pitch 18°)로, 두 실험체가 땅 위 두 점(서로 마주 봄)에 서 있다고 놓고
  카메라 거리 · 두 점 사이 거리 · 마주 보는 각 · 화면 밀기(shift x, y) 5개를 풀어서
  두 발이 게임 위치에, 적의 키(--human m)가 420px 이 되게 맞춰요. 플레이어 키는 원근으로 정해져요 (fov 가 넓을수록 커요).
- 설 자리는 깃발 자리부터 가까운 순서로 2m 칸마다 찾아요 (--search m 안): 깃발 땅과 같은 높이(±1.2m)의 평평한 길바닥
  (지붕 · 물 위 안 됨), 두 사람 둘레 1m 와 카메라 → 두 사람 시선이 트여 있고, 화면 앞쪽(플레이어보다 가까운 곳)에 벽이
  안 들어오는 곳. 통과한 12곳 중 화면 위쪽에 건물이 많이 보이고 깃발에 가까운 곳을 골라요.
  (12-03 첫 렌더: 골목길 깃발 자리는 좁은 골목이라 두 사람이 집 벽 속에, 카메라는 다른 집 안에 들어갔음)
- 가운데 땅 높이는 깃발 자리에 위에서 광선을 쏴서 재요 (깃발 밑동은 땅속 몇 m 인 곳도 있어요: 골목길 -4.8m, 실제 땅 0.2m).
  발 높이도 그 자리 땅에 광선을 쏴서 재요 (계단 · 턱). 설 자리 둘레 · 시선 · 카메라 바로 앞의 작은 소품(6m 미만)은 빼요.
결과: <out>/<지역>_<yaw>.png · <out>/battle.json (그림마다 두 발 화면 위치 · 키(px) · 카메라 값)
→ compose_battle.py 가 실험체 렌더를 이 위치 · 크기로 얹어 미리 보기를 만들어요.
"""
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_map as RM  # noqa: E402

# 게임 화면 (1920×1080) 의 발 위치 · 적 키
PLAYER_FOOT = (106 * 6, (148 - 3) * 6)
ENEMY_FOOT = (236 * 6, (84 - 3) * 6)
# SG 12-03 11:10 "실험체 크기를 전체적으로 조금만 줄여서 한눈에 들어오게" → 적 80 → 70칸(420px), 플레이어 뒷모습 95칸(570px)
# (견본2 는 적 480 · 플레이어 650). pack_render.py 의 VIEW_H 와 같게
ENEMY_H = 70 * 6
PLAYER_H = 95 * 6


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {
        "glb-dir": "",
        "out": "",
        "tex-dir": "",
        "areas": "",
        "yaws": "0,90,180,270",
        "fov": "30",
        "pitch": "18",
        "human": "1.7",
        "size": "1920x1080",
        "percent": "100",
        "engine": "EEVEE",
        "brush": "0",
        "radius": "95",
        "search": "30",
        "platform": "1",
        "depth": "1",
        "player-h": "570",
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


class View:
    """yaw · pitch · fov 카메라의 화면 투영 (블렌더 카메라와 같게: 가로 화각, shift 는 가로 길이 단위)"""

    def __init__(self, yaw, pitch, fov, w, h):
        a, p = math.radians(yaw), math.radians(pitch)
        self.fwd = Vector((-math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), -math.sin(p)))
        self.right = Vector((math.cos(a), math.sin(a), 0.0))
        self.up = self.right.cross(self.fwd)
        self.ground_fwd = Vector((-math.sin(a), math.cos(a), 0.0))
        self.f = (w / 2) / math.tan(math.radians(fov) / 2)
        self.w, self.h = w, h

    def project(self, pt, cam, sx, sy):
        d = pt - cam
        z = d.dot(self.fwd)
        return (
            self.w / 2 + self.f * d.dot(self.right) / z - sx * self.w,
            self.h / 2 - self.f * d.dot(self.up) / z + sy * self.w,
            z,
        )


def layout(view, mid, v, z_player, z_enemy):
    """풀 값 v = [카메라 거리, 두 발 사이, 마주 보는 각(°), shift x, shift y] → 플레이어 · 적 발 · 카메라 위치"""
    dist, sep, phi = v[0], v[1], math.radians(v[2])
    u = -math.cos(phi) * view.ground_fwd - math.sin(phi) * view.right  # 적 → 플레이어
    player = mid + u * (sep / 2)
    enemy = mid - u * (sep / 2)
    player.z, enemy.z = z_player, z_enemy
    cam = mid - view.fwd * dist
    return player, enemy, cam


def residuals(view, mid, v, zp, ze, human):
    player, enemy, cam = layout(view, mid, v, zp, ze)
    px, py, _ = view.project(player, cam, v[3], v[4])
    ex, ey, _ = view.project(enemy, cam, v[3], v[4])
    _, ehy, _ = view.project(enemy + Vector((0, 0, human)), cam, v[3], v[4])
    return [
        px - PLAYER_FOOT[0],
        py - PLAYER_FOOT[1],
        ex - ENEMY_FOOT[0],
        ey - ENEMY_FOOT[1],
        (ey - ehy) - ENEMY_H,
    ]


def gauss_solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        if abs(m[c][c]) < 1e-12:
            return None
        for r in range(n):
            if r != c:
                k = m[r][c] / m[c][c]
                for j in range(c, n + 1):
                    m[r][j] -= k * m[c][j]
    return [m[i][n] / m[i][i] for i in range(n)]


def solve_camera(view, mid, zp, ze, human, v0=None):
    """뉴턴법 (수치 미분). 5개 식 · 5개 미지수.
    mathutils.Vector 는 float32 라 섬 좌표(100m 넘음)에서 수치 미분이 흔들려 yaw 90 · 270 만 못 풀었어요 (12-03, 오차 205px)
    → 가운데를 원점으로 옮겨 풀어요 (투영은 평행 이동에 상관없음)"""
    zp, ze = zp - mid.z, ze - mid.z
    mid = Vector((0.0, 0.0, 0.0))
    v = list(v0 or [12.0, 4.5, 32.0, 0.0, 0.06])
    lo = [1.5, 0.5, 5.0, -1.5, -1.5]
    hi = [400.0, 30.0, 75.0, 1.5, 1.5]
    for _ in range(60):
        r = residuals(view, mid, v, zp, ze, human)
        if max(abs(x) for x in r) < 0.05:
            break
        jac = [[0.0] * 5 for _ in range(5)]
        for j in range(5):
            step = max(1e-4, abs(v[j]) * 1e-4)
            v2 = v[:]
            v2[j] += step
            r2 = residuals(view, mid, v2, zp, ze, human)
            for i in range(5):
                jac[i][j] = (r2[i] - r[i]) / step
        dx = gauss_solve(jac, [-x for x in r])
        if dx is None:
            break
        lam = 1.0
        cur = sum(x * x for x in r)
        while lam > 1e-3:
            v2 = [min(hi[i], max(lo[i], v[i] + lam * dx[i])) for i in range(5)]
            if sum(x * x for x in residuals(view, mid, v2, zp, ze, human)) < cur:
                v = v2
                break
            lam *= 0.5
        else:
            break
    return v, residuals(view, mid, v, zp, ze, human)


def ground_z(sc, deps, xy, z_ref, skip, rad, from_above=40.0, lowest=False):
    """xy 자리 땅 높이: 위(z_ref + from_above)에서 아래로 광선을 쏴서 처음 만나는 위를 보는 면
    (빼는 소품 · 1m 보다 작은 것(포스터 · 전선)은 뚫고 지나가요). 못 찾으면 z_ref.
    lowest: 지붕을 뚫고 내려가 가장 낮은 위를 보는 면 (깃발이 건물 안이라 지붕 위에 서던 주유소 · 소방서, 12-03 밤)"""
    origin = Vector((xy.x, xy.y, z_ref + from_above))
    down = Vector((0, 0, -1))
    found = None
    for _ in range(60):
        hit, loc, normal, _i, ob, _m = sc.ray_cast(deps, origin, down, distance=from_above + 30)
        if not hit:
            break
        if ob is None or ob.name in skip or ob.hide_render or rad.get(ob.name, 99) < 1.0 or normal.z < 0.6:
            origin = loc + down * 0.02
            continue
        if not lowest:
            return loc.z
        found = loc.z
        origin = loc + down * 0.05
    return z_ref if found is None else found


# 깃발(지역 가운데)이 건물 안이라 위에서 처음 만나는 면이 지붕인 지역 (12-03 battle2: 주유소 6.1m · 소방서 · 공장 7.8m ·
# 항구 4.2m · 창고 4.2m 지붕 위, 연구소 9m 헬기장은 그대로). battle3 의 lowest(가장 낮은 면)는 주유소 · 소방서 · 공장은 됐지만
# 항구 · 창고는 건물 밑 바닥판(-1.9 · -2.3m)까지 내려가 설 자리가 0곳 → STREET_LEVEL: 둘레 바닥 높이 중 가장 흔한 높이(길바닥)
LOW_GROUND = {"GasStation", "FireStation", "Factory"}
STREET_LEVEL = {"Harbor", "Warehouse"}


def street_level(sc, deps, center, z_ref, rad, reach=30.0, step=2.5):
    """깃발 둘레(reach m 안, step m 간격) 위에서 처음 만나는 땅 높이 중 가장 흔한 높이(0.5m 칸) — 길 · 광장이
    지붕보다 넓으니까. 그 칸 높이들의 가운데 값"""
    n = int(reach / step)
    zs = []
    for ix in range(-n, n + 1):
        for iy in range(-n, n + 1):
            if ix * ix + iy * iy > n * n:
                continue
            xy = Vector((center.x + ix * step, center.y + iy * step))
            z = ground_z(sc, deps, xy, z_ref, set(), rad)
            if z != z_ref:
                zs.append(z)
    if not zs:
        return z_ref
    bins = {}
    for z in zs:
        bins.setdefault(round(z * 2) / 2, []).append(z)
    best = max(bins.values(), key=len)
    best.sort()
    return best[len(best) // 2]


WATER_OBJ_RX = re.compile(r"(?i)water")
ROOF_RX = re.compile(r"(?i)roof")


def first_hit(sc, deps, origin, target, rad, skip, small=2.0):
    """origin → target 사이에서 처음 만나는 큰 물체 (작은 소품 · 빼는 것은 뚫고 지나가요). (거리, 위치, 법선, 물체) 또는 None"""
    d = target - origin
    total = d.length
    d.normalize()
    o = origin.copy()
    for _ in range(30):
        left = total - (o - origin).length
        if left <= 0:
            return None
        hit, loc, normal, _i, ob, _m = sc.ray_cast(deps, o, d, distance=left)
        if not hit:
            return None
        if ob is None or ob.name in skip or ob.hide_render or rad.get(ob.name, 99) < small:
            o = loc + d * 0.02
            continue
        return (loc - origin).length, loc, normal, ob
    return None


def surface(sc, deps, xy, z_top, rad, skip):
    """xy 위에서 아래로: 처음 만나는 위를 보는 면 (높이, 물체). 1m 보다 작은 것 · 빼는 것은 뚫어요"""
    origin = Vector((xy.x, xy.y, z_top))
    down = Vector((0, 0, -1))
    for _ in range(40):
        hit, loc, normal, _i, ob, _m = sc.ray_cast(deps, origin, down, distance=80.0)
        if not hit:
            return None, None
        if ob is None or ob.name in skip or ob.hide_render or rad.get(ob.name, 99) < 1.0 or normal.z < 0.6:
            origin = loc + down * 0.02
            continue
        return loc.z, ob
    return None, None


def is_water(ob):
    if WATER_OBJ_RX.search(ob.name):
        return True
    return any(
        s.material and RM.WATER_RX.search(s.material.name) for s in ob.material_slots
    )


def sun_fraction(sc, deps, body, sun_dir, right, rad):
    """몸(발 · 허리 · 머리 높이, 좌우 0.2m) 에서 해 쪽으로 광선 → 해가 드는 비율 (0 = 그늘, 1 = 볕)"""
    lit = total = 0
    to_sun = -sun_dir
    for hz in (0.1, 0.6, 1.1, 1.6):
        for side in (-0.2, 0.0, 0.2):
            o = body + right * side + Vector((0, 0, hz))
            total += 1
            if not first_hit(sc, deps, o, o + to_sun * 150.0, rad, set(), small=0.0):
                lit += 1
    return lit / total


def pixel_ray(view, v, x, y):
    dx = (x - view.w / 2 + v[3] * view.w) / view.f
    dy = (view.h / 2 + v[4] * view.w - y) / view.f
    return (view.fwd + view.right * dx + view.up * dy).normalized()


def check_spot(sc, deps, view, v, mid0, off_p, off_e, off_c, xy, g0, rad, skip):
    """설 자리 후보 (가운데 xy) 검사: 땅이 평평하고 지붕 · 물 아래가 아니고, 카메라 · 두 사람 사이와 화면 앞쪽에
    건물 · 벽이 없는지. 통과하면 (점수, 땅 높이들), 아니면 None"""
    z_top = g0 + 30
    zm, om = surface(sc, deps, xy, z_top, rad, skip)
    # 깃발 자리 땅과 같은 높이(±1.2m)의 길바닥만 (12-03 둘째 렌더: 3.6m 위 지붕 위에 섰음)
    if zm is None or abs(zm - g0) > 1.2 or is_water(om) or ROOF_RX.search(om.name):
        return None
    pts = {}
    for key, off in (("p", off_p), ("e", off_e)):
        q = Vector((xy.x + off.x, xy.y + off.y))
        z, ob = surface(sc, deps, q, z_top, rad, skip)
        if z is None or abs(z - zm) > 0.35 or is_water(ob) or ROOF_RX.search(ob.name):
            return None
        pts[key] = Vector((q.x, q.y, z))
    player, enemy = pts["p"], pts["e"]
    cam = Vector((xy.x + off_c.x, xy.y + off_c.y, zm + off_c.z))
    zc, _ = surface(sc, deps, cam.xy, z_top, rad, skip)
    if zc is not None and zc > cam.z - 0.8:
        return None
    # 카메라 → 두 사람 (발 · 허리 · 머리) 가 트여 있어야
    for body in (player, enemy):
        for hz in (0.3, 1.0, 1.6):
            tgt = body + Vector((0, 0, hz))
            hit = first_hit(sc, deps, cam, tgt, rad, skip, small=6.0)
            if hit and hit[0] < (tgt - cam).length - 0.5:
                return None
        # 몸 둘레 1m 안에 벽 · 큰 물체가 없게
        for k in range(8):
            a = k * math.pi / 4
            tgt = body + Vector((math.cos(a), math.sin(a), 1.0))
            if first_hit(sc, deps, body + Vector((0, 0, 1.0)), tgt, rad, skip):
                return None
    # 화면 앞쪽 (플레이어보다 가까운 곳)에 벽이 들어오면 안 돼요. 뒤쪽에 건물이 보이면 점수
    p_depth = (player - cam).dot(view.fwd)
    ground_top = max(player.z, enemy.z) + 0.6
    score = 0.0
    for row, y in enumerate((0.0, 0.12, 0.3, 0.55, 0.8, 1.0)):
        for x in (0.0, 0.17, 0.33, 0.5, 0.67, 0.83, 1.0):
            d = pixel_ray(view, v, x * view.w, y * view.h)
            hit = first_hit(sc, deps, cam, cam + d * 120.0, rad, skip, small=6.0)
            if not hit:
                continue
            dist, loc, normal, _ob = hit
            ground_like = normal.z > 0.6 and loc.z < ground_top
            if ground_like:
                continue
            depth = (loc - cam).dot(view.fwd)
            if depth < p_depth - 0.3:
                return None
            if row < 3 and depth < 70:
                score += 1.0
    score -= 0.04 * (xy - mid0.xy).length
    return score, player, enemy, zm


# 발판 (SG 12-03 10:15 "발판(기존 포켓몬에 있던 거) 추가하자"): 두 사람 발밑에 낮은 원판 + 둘레 턱.
# 윗면은 그 지역 바닥 느낌의 타일, 둘레는 콘크리트. 크기는 그림 키에 맞춰요 (포켓몬처럼 플레이어 쪽이 화면에서 더 넓게)
PLATFORM_H = 0.1
# (윗면 그림, 윗면 한 장 크기 m, 둘레 그림). 헤링본 그림 한 장에 벽돌이 많아서 3m 로 깔아요 (0.9m 면 분홍 잡음처럼 보였음)
PLATFORM_TEX = {
    "Alley": ("Alley_STR_Herringbone_01", 3.0, "Alley_STR_Concrete_05"),
}
PLATFORM_DEFAULT = ("Alley_STR_Concrete_03", 2.5, "Alley_STR_Concrete_05")


def tex_material(name, tex_dir, image, tile, rough=0.85, tint=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    path = os.path.join(tex_dir, image + ".png") if tex_dir else ""
    if path and os.path.exists(path):
        coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1 / tile, 1 / tile, 1 / tile)
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(path, check_existing=True)
        img.projection = "BOX"  # 옆면이 세로 줄무늬로 늘어나지 않게
        img.projection_blend = 0.25
        nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], img.inputs["Vector"])
        if tint:  # 곱하기로 조금 어둡게 (ShaderNodeMix 색 입력 = 6 · 7, 색 출력 = 2)
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            nt.links.new(img.outputs["Color"], mix.inputs[6])
            mix.inputs[7].default_value = (*tint, 1.0)
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.4, 0.38, 1.0)
    return mat


def add_platform(sc, center, radius, top_mat, rim_mat):
    """center = 땅 위 가운데. 윗면 원판(높이 PLATFORM_H) + 조금 넓고 낮은 둘레 턱"""
    objs = []
    for r, h, mat in ((radius + 0.08, PLATFORM_H - 0.025, rim_mat), (radius, PLATFORM_H, top_mat)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=r, depth=h,
                                            location=(center.x, center.y, center.z + h / 2))
        ob = bpy.context.active_object
        ob.data.materials.append(mat)
        bev = ob.modifiers.new("bevel", "BEVEL")
        bev.width = 0.015
        bev.segments = 2
        for poly in ob.data.polygons:
            poly.use_smooth = False
        objs.append(ob)
    return objs


def centered_shift(view, cam, v, ground_pt, radius):
    """원판을 카메라 앞뒤(ground_fwd)로 t m 옮겨, 화면 속 바깥 둘레 타원의 위 · 아래 가운데가 발 화면 높이와 같게 (이분법)"""
    top = Vector((0, 0, PLATFORM_H))
    foot_y = view.project(ground_pt + top, cam, v[3], v[4])[1]
    rr = radius + 0.08

    def mid_y(t):
        c = ground_pt + view.ground_fwd * t + top
        ys = [
            view.project(c + Vector((math.cos(a) * rr, math.sin(a) * rr, 0)), cam, v[3], v[4])[1]
            for a in (k * math.pi / 32 for k in range(64))
        ]
        return (min(ys) + max(ys)) / 2

    lo, hi = -radius, radius  # 멀리 옮길수록 타원 가운데가 위로 (y 가 작아져요)
    for _ in range(30):
        m = (lo + hi) / 2
        if mid_y(m) > foot_y:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def depth_material():
    """카메라에서의 거리(m) ÷ 250 을 밝기로 (깊이 그림: 합쳐 보기에서 멀수록 흐리게 · 뿌옇게)"""
    mat = bpy.data.materials.new("ER_Depth")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    cam = nt.nodes.new("ShaderNodeCameraData")
    div = nt.nodes.new("ShaderNodeMath")
    div.operation = "DIVIDE"
    div.inputs[1].default_value = 250.0
    emit = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    dist = cam.outputs.get("View Distance") or cam.outputs[1]
    nt.links.new(dist, div.inputs[0])
    nt.links.new(div.outputs[0], emit.inputs["Color"])
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    return mat


def render_depth(sc, path, mat):
    """같은 카메라로 깊이 그림 (16bit 흑백 PNG, 하늘 = 250m)"""
    vl = bpy.context.view_layer
    world_bg = sc.world.node_tree.nodes.get("Background")
    old = (tuple(world_bg.inputs[0].default_value), world_bg.inputs[1].default_value,
           sc.view_settings.view_transform, sc.render.image_settings.color_mode,
           sc.render.image_settings.color_depth, sc.render.filepath)
    vl.material_override = mat
    world_bg.inputs[0].default_value = (1, 1, 1, 1)
    world_bg.inputs[1].default_value = 1.0
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.color_mode = "BW"
    sc.render.image_settings.color_depth = "16"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    vl.material_override = None
    world_bg.inputs[0].default_value = old[0]
    world_bg.inputs[1].default_value = old[1]
    sc.view_settings.view_transform = old[2]
    sc.render.image_settings.color_mode = old[3]
    sc.render.image_settings.color_depth = old[4]
    sc.render.filepath = old[5]


def main():
    opts = parse_args()
    RM.clear_scene()
    sc = RM.setup_world(opts["engine"], opts["size"])
    sc.render.resolution_percentage = int(opts["percent"])
    try:  # 비스듬한 바닥 텍스처가 덜 뭉개지게
        bpy.context.preferences.system.anisotropic_filter = "FILTER_16"
    except (AttributeError, TypeError):
        pass
    sun_obj = bpy.data.objects.get("ER_Sun")
    bpy.context.view_layer.update()
    # 햇빛이 나아가는 방향 (그림자가 이쪽으로 져요). 합쳐 보기에서 실험체 그림자 방향 · 그늘 여부에 써요
    sun_dir = (sun_obj.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    w, h = (int(x) for x in opts["size"].lower().split("x"))
    os.makedirs(opts["out"], exist_ok=True)
    fov, pitch, human = float(opts["fov"]), float(opts["pitch"]), float(opts["human"])
    radius = float(opts["radius"])

    glb_dir = opts["glb-dir"]
    files = sorted(
        f
        for f in os.listdir(glb_dir)
        if f.lower().endswith(".glb") and not any(x in f for x in RM.SKIP_GLB)
    )
    base = [
        f
        for f in files
        if any(b in f for b in RM.BASE_GLB)
        or (opts["brush"] == "1" and RM.BRUSH_GLB in f)
    ]
    # 깃발 묶음을 먼저 불러 지역 가운데를 알고, 나머지는 고른 지역에서 (radius + 30)m 밖 메시를 바로 지워요
    # (12-03: 화각 60° 로 렌더하다 메모리 7.7GB 를 넘어 꺼졌어요 — 숨기기만 하면 메모리는 그대로라서)
    base.sort(key=lambda f: "Lumia_Banner_Set" not in f)
    banner_objs = RM.drop_junk(RM.import_glb(os.path.join(glb_dir, base[0])))
    RM.apply_textures(banner_objs, opts["tex-dir"])
    centers = RM.banner_centers(banner_objs)
    if not centers:
        raise SystemExit("지역 깃발(Lumia_Banner_Set)을 못 찾았어요")
    ground_of = RM.banner_ground(banner_objs)
    for o in banner_objs:
        o.hide_render = True
        o.hide_viewport = True
    want = [a for a in (opts["areas"].split(",") if opts["areas"] else RM.AREA_ORDER) if a in centers]
    keep_at = [centers[a] for a in want]

    def prune(objs):
        keep, gone = [], []
        for o in objs:
            far_away = o.type == "MESH" and min(
                (RM.world_center(o).xy - k.xy).length for k in keep_at
            ) > radius + 30
            (gone if far_away else keep).append(o)
        if gone:  # 지운 뒤엔 그 물체를 만지면 안 돼요 (ReferenceError) → 남길 것을 먼저 골라 둬요
            bpy.data.batch_remove(gone)
            bpy.data.orphans_purge(do_recursive=True)
        return keep

    for f in base[1:]:
        objs = prune(RM.drop_junk(RM.import_glb(os.path.join(glb_dir, f))))
        n = RM.apply_textures(objs, opts["tex-dir"])
        print(f"[er-battle] {f}: {len(objs)} 남김 (섬 전체, 색 그림 {n}개)", flush=True)
    banner_set = set(banner_objs)

    def group_file(group):
        for f in files:
            if f in (f"Map_Lumia_01~{group}.glb", f"Grass~{group}.glb"):
                return f
        return None

    loaded = {}
    cam_data = bpy.data.cameras.new("ER_BattleCam")
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(fov)
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.clip_start = 0.1
    cam_data.clip_end = 1000
    cam = bpy.data.objects.new("ER_BattleCam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # 플레이어 그림 키 (px): 게임은 지금 540 (뒷모습 90칸). 12-03 첫 견본(원근대로 652px)을 SG 가 좋다고 해서 650 으로 그려요
    player_draw_h = float(opts["player-h"])
    depth_mat = depth_material()
    depth_mat.use_fake_user = True  # 쓰는 물체가 없어서 prune 의 orphans_purge 에 지워지지 않게
    out_json = os.path.join(opts["out"], "battle.json")
    info = {"v": 1, "size": [w, h], "fov": fov, "pitch": pitch, "human": human,
            "sun_dir": [round(x, 4) for x in sun_dir],
            "player_h_game": player_draw_h,
            "player_foot": PLAYER_FOOT, "enemy_foot": ENEMY_FOOT, "enemy_h": ENEMY_H, "images": {}}
    if os.path.exists(out_json):
        with open(out_json, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("fov") == fov and old.get("pitch") == pitch:
            info["images"] = old.get("images", {})

    yaws = [float(y) for y in opts["yaws"].split(",") if y.strip()]
    for area in want:
        need = []
        for g in RM.AREA_GROUPS.get(area, []):
            for name in (g, RM.GRASS_OF.get(g)):
                f = group_file(name) if name else None
                if f and f not in need:
                    need.append(f)
        for f in [f for f in loaded if f not in need]:
            objs = [o for o in loaded.pop(f) if o.name in bpy.data.objects]
            bpy.data.batch_remove(objs)
            bpy.data.orphans_purge(do_recursive=True)
        for f in need:
            if f not in loaded:
                loaded[f] = prune(RM.drop_junk(RM.import_glb(os.path.join(glb_dir, f))))
                n = RM.apply_textures(loaded[f], opts["tex-dir"])
                print(f"[er-battle] {f}: {len(loaded[f])} (색 그림 {n}개)", flush=True)
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o not in banner_set]
        c = centers[area]
        pos = {o.name: RM.world_center(o) for o in meshes}
        rad = {o.name: RM.world_radius(o) for o in meshes}
        top = {o.name: pos[o.name].z + rad[o.name] for o in meshes}
        far = {o.name for o in meshes if (pos[o.name].xy - c.xy).length > radius}
        for o in meshes:  # 광선이 보는 것 = 이 지역에 남는 것
            o.hide_viewport = o.name in far
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        # 가운데 땅 높이: 깃발 밑동(render_map 의 기준)은 땅속으로 몇 m 들어간 곳도 있어서 (골목길 -4.8m, 실제 땅 0.2m)
        # 깃발 자리에서 위에서 아래로 광선을 쏴서 처음 만나는 땅을 써요
        if area in STREET_LEVEL:
            ground = street_level(sc, deps, c, ground_of.get(area, c.z), rad)
        else:
            ground = ground_z(sc, deps, c.xy, ground_of.get(area, c.z), set(), rad, lowest=area in LOW_GROUND)
        mid = Vector((c.x, c.y, ground))
        print(f"[er-battle] {area}: 땅 높이 {ground:.2f} (깃발 밑동 {ground_of.get(area, c.z):.2f})", flush=True)

        for yaw in yaws:
            view = View(yaw, pitch, fov, w, h)
            v0, _ = solve_camera(view, mid, ground, ground, human)
            p0, e0, c0 = layout(view, mid, v0, ground, ground)
            off_p, off_e, off_c = p0 - mid, e0 - mid, c0 - mid
            # 설 자리 찾기 (12-03 첫 렌더: 골목길 깃발 자리는 좁은 골목이라 두 사람이 집 벽 속에, 카메라는 다른 집 안에 들어갔음)
            # 깃발 자리부터 가까운 순서로 2m 칸마다 검사해서, 통과한 곳 12개 중 뒤에 건물이 잘 보이고 가까운 곳
            reach = int(float(opts["search"]))
            cands = sorted(
                ((dx, dy) for dx in range(-reach, reach + 1, 2) for dy in range(-reach, reach + 1, 2)
                 if dx * dx + dy * dy <= reach * reach),
                key=lambda t: t[0] * t[0] + t[1] * t[1],
            )
            found = []
            tried = 0
            for dx, dy in cands:
                tried += 1
                r = check_spot(sc, deps, view, v0, mid, off_p, off_e, off_c,
                               Vector((mid.x + dx, mid.y + dy)), ground, rad, set())
                if r:
                    found.append((r[0], dx, dy, r[3]))
                    if len(found) >= 12:
                        break
            if found:
                score, sdx, sdy, sz = max(found)
                spot = Vector((mid.x + sdx, mid.y + sdy, sz))
            else:
                score, sdx, sdy = None, 0, 0
                spot = mid.copy()
            print(f"[er-battle] {area} yaw {int(yaw)}: 설 자리 후보 {tried}곳 검사, 통과 {len(found)}곳 → "
                  f"깃발에서 ({sdx}, {sdy})m, 점수 {score}", flush=True)
            zp = ze = spot.z
            v = v0
            skip = set()
            for _ in range(3):
                v, res = solve_camera(view, spot, zp, ze, human, v)
                player, enemy, cam_pos = layout(view, spot, v, zp, ze)
                # 설 자리 둘레 1.8m · 두 사람 사이의 작은 소품은 빼요
                skip = set()
                for o in meshes:
                    if o.name in far or rad[o.name] >= 6:
                        continue
                    p = pos[o.name]
                    _t, d = RM.segment_distance(player, enemy, p)
                    if d < 1.8 + rad[o.name] * 0.5 and top[o.name] > min(zp, ze) + 0.25:
                        skip.add(o.name)
                # 발 자리: 가운데 땅 높이 + 2.5m 에서 아래로 (지붕 · 차양 밑이어도 땅을 찾게)
                zp = ground_z(sc, deps, player.xy, spot.z, skip, rad, 2.5)
                ze = ground_z(sc, deps, enemy.xy, spot.z, skip, rad, 2.5)
            v, res = solve_camera(view, spot, zp, ze, human, v)
            player, enemy, cam_pos = layout(view, spot, v, zp, ze)
            plat_objs = []
            if opts["platform"] == "1":
                # 발판 위에 서요: 발 높이를 발판 윗면으로 올려 카메라를 다시 풀고, 발판은 땅 위에
                zg_p, zg_e = zp, ze
                zp, ze = zp + PLATFORM_H, ze + PLATFORM_H
                v, res = solve_camera(view, spot, zp, ze, human, v)
                player, enemy, cam_pos = layout(view, spot, v, zp, ze)
                top_name, top_tile, rim_name = PLATFORM_TEX.get(area, PLATFORM_DEFAULT)
                top_mat = tex_material("ER_PlatTop", opts["tex-dir"], top_name, top_tile)
                rim_mat = tex_material("ER_PlatRim", opts["tex-dir"], rim_name, 1.2, 0.9, (0.72, 0.72, 0.75))
                # 화면에서 발판 폭 ≈ 그림 키의 1.3배 (플레이어) · 1.5배 (적) — 그릴 키(--player-h · ENEMY_H) 기준
                ppm_p = view.f / max((player - cam_pos).dot(view.fwd), 0.1)
                ppm_e = view.f / max((enemy - cam_pos).dot(view.fwd), 0.1)
                r_p = min(1.4, max(0.45, player_draw_h * 1.3 / ppm_p / 2))
                r_e = min(1.6, max(0.6, ENEMY_H * 1.5 / ppm_e / 2))
                # 원판 가운데를 옮겨 발이 화면 속 타원 한가운데에 오게: 가까운 쪽 반이 화면에서 더 커서
                # 발 자리에 그대로 두면 발이 원판 뒤쪽에 선 것처럼 보였어요 (12-03)
                for body, zg, r in ((player, zg_p, r_p), (enemy, zg_e, r_e)):
                    t = centered_shift(view, cam_pos, v, Vector((body.x, body.y, zg)), r)
                    plat_objs += add_platform(sc, Vector((body.x, body.y, zg)) + view.ground_fwd * t, r, top_mat, rim_mat)
            p_depth = (player - cam_pos).dot(view.fwd)

            # 카메라 → 두 사람 사이 시선에 걸리는 작은 소품 (6m 보다 작은 것)
            in_way = set()
            for body in (player, enemy):
                for side in (-0.3, 0.0, 0.3):
                    for hz in (0.2, 0.6, 1.0, 1.4, 1.8):
                        tgt = body + view.right * side + Vector((0, 0, hz))
                        o, dirv = cam_pos.copy(), (tgt - cam_pos).normalized()
                        for _ in range(20):
                            left = (tgt - o).length
                            hit, loc, _n, _i, ob, _m = sc.ray_cast(deps, o, dirv, distance=left)
                            if not hit or ob is None:
                                break
                            if rad.get(ob.name, 99) < 6 and top.get(ob.name, 0) > min(zp, ze) + 0.25:
                                in_way.add(ob.name)
                            o = loc + dirv * 0.02

            hidden = []
            for o in meshes:
                if o.name in far:
                    o.hide_render = True
                    continue
                gone = o.name in skip or o.name in in_way
                p = pos[o.name]
                r = rad[o.name]
                depth = (p - cam_pos).dot(view.fwd)
                # 카메라 바로 앞 (플레이어보다 가까운) 작은 소품: 화면 아래를 크게 가려요
                # (무릎보다 낮은 풀 · 꽃 · 턱은 남겨요 — 12-03: 앞쪽 풀을 다 빼서 잔디가 맨바닥 + 꽃만 남았음)
                if r < 6 and depth < p_depth - 0.3 and top[o.name] > zp + 0.6:
                    x, y, z = view.project(p, cam_pos, v[3], v[4])
                    rr = view.f * r / max(z, 0.1)
                    if z > -r and -rr < x < w + rr and -rr < y < h + rr:
                        gone = True
                o.hide_render = gone
                if gone:
                    hidden.append(o.name)

            cam.location = cam_pos
            cam.rotation_euler = view.fwd.to_track_quat("-Z", "Y").to_euler()
            cam_data.shift_x, cam_data.shift_y = v[3], v[4]
            bpy.context.view_layer.update()
            # 블렌더 투영으로 다시 재서 확인 (화면 아래가 0 → 위가 0 으로 뒤집어요)
            from bpy_extras.object_utils import world_to_camera_view

            def px(pt):
                q = world_to_camera_view(sc, cam, pt)
                return [round(q.x * w, 1), round((1 - q.y) * h, 1)]

            pf, ef = px(player), px(enemy)
            ph = round(pf[1] - px(player + Vector((0, 0, human)))[1], 1)
            eh = round(ef[1] - px(enemy + Vector((0, 0, human)))[1], 1)
            p_sun = sun_fraction(sc, deps, player, sun_dir, view.right, rad)
            e_sun = sun_fraction(sc, deps, enemy, sun_dir, view.right, rad)
            name = f"{area}_{int(yaw):03d}.png"
            sc.render.filepath = os.path.join(opts["out"], name)
            bpy.ops.render.render(write_still=True)
            if opts["depth"] == "1":
                render_depth(sc, os.path.join(opts["out"], f"{area}_{int(yaw):03d}_depth.png"), depth_mat)
            for ob in plat_objs:
                bpy.data.objects.remove(ob, do_unlink=True)
            info["images"][name] = {
                "area": area,
                "ko": RM.AREAS_KO[area],
                "yaw": yaw,
                "player_px": pf,
                "enemy_px": ef,
                "player_h": ph,
                "enemy_h": eh,
                "spot_from_flag": [sdx, sdy],
                "player_sun": round(p_sun, 2),
                "enemy_sun": round(e_sun, 2),
                "player_world": [round(x, 3) for x in player],
                "enemy_world": [round(x, 3) for x in enemy],
                "camera": {
                    "location": [round(x, 3) for x in cam_pos],
                    "yaw": yaw,
                    "distance": round(v[0], 3),
                    "separation": round(v[1], 3),
                    "facing": round(v[2], 2),
                    "shift": [round(v[3], 4), round(v[4], 4)],
                },
                "hidden": len(hidden),
                "depth": f"{area}_{int(yaw):03d}_depth.png" if opts["depth"] == "1" else None,
                "platform": opts["platform"] == "1",
            }
            print(
                f"[er-battle] {name}: 발 {pf} · {ef} 키 {ph} · {eh}px, 거리 {v[0]:.1f}m 사이 {v[1]:.1f}m "
                f"각 {v[2]:.0f}° 남은 오차 {max(abs(x) for x in res):.1f}px, 뺀 물체 {len(hidden)}",
                flush=True,
            )
            for o in meshes:
                o.hide_render = False
            with open(out_json, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=1)
    print("[er-battle] 끝", flush=True)


if __name__ == "__main__":
    main()
