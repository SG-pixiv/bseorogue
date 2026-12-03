# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: AnimeStudio er-fix 가 꺼낸 .glb 묶음을 렌더 전에 손봐요 (블렌더 파이썬 · 보통 파이썬 둘 다).

- choose_models(폴더, 이름, 스킨): 꺼낸 모델 수십 개 중 몸(로비 고화질 > 게임 안) 하나 + 무기(오른손 · 왼손)를 골라요
- fix_ibm(): 12-02 첫 실행의 .glb 는 뼈 기준 행렬(inverseBindMatrices)이 전치돼 있어서 모델이 뭉개졌어요
  (er-fix ErGlb 가 행 우선으로 씀). 전치돼 있으면 바로잡아요 (고친 판이 쓴 것은 그대로 둬요)
- merge(): 무기 .glb 를 몸의 Weapon_R · Weapon_L 노드 아래에 붙이고, 무기 동작(WPA_<이름>_R_<무기>_<동작>)을
  몸 동작(<이름>_<무기>_<동작>)에 합쳐서 한 파일로
- 숨길 메시: LOD 는 같은 이름 중 가장 낮은 번호만, 로비 소품(Lobby · Wp_Special · 몸 모델 안의 Weapon_ 아래)은 숨김
"""

import json
import os
import re
import struct

import numpy as np

# ---------------------------------------------------------------- glb 읽기 · 쓰기


def read_glb(path):
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] != b"glTF":
        raise ValueError(f"glb 가 아니에요: {path}")
    jl = struct.unpack_from("<I", d, 12)[0]
    g = json.loads(d[20 : 20 + jl])
    off = 20 + jl
    b = bytearray()
    if off + 8 <= len(d):
        bl = struct.unpack_from("<I", d, off)[0]
        b = bytearray(d[off + 8 : off + 8 + bl])
    return g, b


def write_glb(g, b, path):
    while len(b) % 4:
        b.append(0)
    g.setdefault("buffers", [{}])
    g["buffers"] = [{"byteLength": len(b)}]
    js = json.dumps(g, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(b)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(b), 0x004E4942))
        f.write(bytes(b))


def read_sidecar(glb_path):
    p = os.path.splitext(glb_path)[0] + ".active.json"
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return {
            "meshVisible": data.get("meshVisible") or {},
            "activation": data.get("activation") or {},
        }
    return {"meshVisible": {}, "activation": {}}


BODY_MESH_RX = re.compile(r"(?i)(^|_)(body|face|hair|head)(_?\d+)?$|_lod\d+$")


def looks_like_body(glb_path):
    """곁 파일(.active.json)의 메시 이름에 몸(Body · Face · Hair · LOD) 이 있는 모델인지 (찻잔 · 물고기 · 칼만 든 모델은 아님, 12-02 밤 설린)"""
    keys = read_sidecar(glb_path)["meshVisible"]
    return any(BODY_MESH_RX.search(k.split("/")[-1]) for k in keys)


# ---------------------------------------------------------------- 뼈 기준 행렬 바로잡기


def fix_ibm(g, b):
    """전치된 inverseBindMatrices 를 바로잡아요 (파일 하나를 같은 writer 가 썼으니 파일 단위로 판단).
    고친 스킨 수를 돌려줘요."""
    mats = []
    bottom = right = 0
    for skin in g.get("skins", []):
        if "inverseBindMatrices" not in skin:
            continue
        acc = g["accessors"][skin["inverseBindMatrices"]]
        view = g["bufferViews"][acc["bufferView"]]
        off = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        n = acc["count"]
        m = (
            np.frombuffer(bytes(b[off : off + n * 64]), dtype=np.float32)
            .reshape(n, 16)
            .copy()
        )
        # 열 우선 4×4: 정상이면 [3][7][11] (맨 아래 줄) 이 0, 전치면 이동값이 거기에 있고 [12..14] 가 0
        bottom += int((np.abs(m[:, [3, 7, 11]]).sum(axis=1) > 1e-5).sum())
        right += int((np.abs(m[:, [12, 13, 14]]).sum(axis=1) > 1e-5).sum())
        mats.append((off, n, m))
    if bottom <= right:
        return 0
    for off, n, m in mats:
        m = m.reshape(n, 4, 4).transpose(0, 2, 1).reshape(n, 16)
        b[off : off + n * 64] = m.astype(np.float32).tobytes()
    return len(mats)


# ---------------------------------------------------------------- 모델 고르기

WEAPON_RX = re.compile(
    r"^WP_(?P<name>[A-Za-z]+)_(?P<skin>S\d+)_(?P<side>[RL])_(?P<weapon>[A-Za-z]+)(?P<lod>_LOD\d)?\.glb$"
)
DUP_RX = re.compile(r" \(\d+\)\.glb$")


def choose_models(folder, name, skin="S000", others=None):
    """몸 모델 1개 + 무기 [(경로, 마운트, 무기 이름, 쪽)]. others 에 리스트를 주면 다음 후보 몸 모델들을 순서대로 넣어요
    (고른 몸에 동작이 안 붙을 때 다음 것으로, 12-02 미르카 L_Mirka)"""
    # 번호 붙은 것(Debi (3))도 후보: 이름이 같은 다른 모델일 수 있어요 (데비 기본 스킨이 Debi (3))
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".glb"))
    bodies = []
    for f in files:
        if re.match(r"(?i)^(wp|wpl|wpa|wp_special)_", f):
            continue
        keys = list(read_sidecar(os.path.join(folder, f))["meshVisible"].keys())
        if not keys:
            continue
        text = f + " " + " ".join(keys)
        if skin == "S000":
            right_skin = not re.search(r"_S00[1-9]", text)
        else:
            right_skin = skin in text
        whole = len(keys) >= 2  # 몸 · 얼굴 · 머리가 같이 든 것
        # 한 덩어리 몸(아이작 Isaac_S000_LOD1)은 되지만 부위만 든 것(_Body · _Face · _Hair · _Chair)은 맨 뒤
        part = not whole and re.search(
            r"(?i)_(body|face|hair|chair|eye)(\s*\(\d+\))?\.glb$", f
        )
        lobby = any(k.startswith("L_") or "/L_" in k for k in keys)
        size = os.path.getsize(os.path.join(folder, f))
        dup = bool(DUP_RX.search(f))
        # 순서: 맞는 스킨 · 통째 > (기본 스킨이 없으면, 실비아) 다른 스킨 · 통째 > 맞는 스킨 한 덩어리 > 부위
        bodies.append(
            (
                not part,
                whole and right_skin,
                whole,
                right_skin,
                lobby,
                len(keys),
                not dup,
                size,
                f,
            )
        )
    ranked = [b[-1] for b in sorted(bodies, reverse=True)]
    body = ranked[0] if ranked else None
    weapons = {}
    for f in files:
        m = WEAPON_RX.match(f)
        if (
            not m
            or m["name"].lower() != name.lower()
            or m["skin"] != skin
            or "lobby" in f.lower()
        ):
            continue
        key = m["side"]
        rank = 0 if not m["lod"] else int(m["lod"][4:])
        if key not in weapons or rank < weapons[key][0]:
            weapons[key] = (rank, f, m["weapon"])
    attach = [
        (os.path.join(folder, f), "Weapon_" + side, weapon, side)
        for side, (_, f, weapon) in sorted(weapons.items())
    ]
    if others is not None:
        others.extend(os.path.join(folder, f) for f in ranked[1:])
    return (os.path.join(folder, body) if body else None), attach


# 공용 무기 (SG 12-03 11:09 "아야 무기는 어디로 갔어?"): 전용 무기(WP_<이름>_…)가 없는 70명쯤은 게임 공용 무기를
# 손에 들어요. weapon-1203.ps1 이 resources.assets 에서 꺼낸 무기 프리팹 .glb (Weapon_<종류>_01, 텍스처 포함)
# ← 동작 이름의 무기 마디 (대소문자 무시). 쪽 = 손 (활은 왼손)
COMMON_WEAPONS = {
    "axe": [("Weapon_Axe_01", "R")],
    "snipe": [("Weapon_SniperRifle_01", "R")],
    "sniperrifle": [("Weapon_SniperRifle_01", "R")],
    "gun": [("Weapon_AssaultRifle_01", "R")],
    "assaultrifle": [("Weapon_AssaultRifle_01", "R")],
    "pistol": [("Weapon_Pistol_01", "R")],
    "rapier": [("Weapon_Rapier_01", "R")],
    "hammer": [("Weapon_Hammer_01", "R")],
    "2hand": [("Weapon_TwoHandSword_01", "R")],
    "twohandsword": [("Weapon_TwoHandSword_01", "R")],
    "onehandsword": [("Weapon_OneHandSword_01", "R")],
    "spear": [("Weapon_Spear_01", "R")],
    "polearm": [("Weapon_Polearm_01", "R")],
    "whip": [("Weapon_Whip_01", "R")],
    "bat": [("Weapon_Bat_01", "R")],
    "nunchaku": [("Weapon_Nunchaku_01", "R")],
    "bow": [("Weapon_Bow_01", "L")],
    "crossbow": [("Weapon_CrossBow_01", "R")],
    "guitar": [("Weapon_Guitar_01", "R")],
}
# 붙인 공용 무기 맨 위 노드 이름 앞에 붙여요: 손의 Weapon_R 아래라도 '로비 소품' 숨기기에 안 걸리게
COMMON_PREFIX = "CW_"


def common_attaches(folder, weapon):
    """공용 무기 [(경로, 마운트, 무기 이름, 쪽)] — 파일이 있는 것만"""
    out = []
    if not folder or not weapon:
        return out
    for stem, side in COMMON_WEAPONS.get(weapon.lower(), []):
        p = os.path.join(folder, stem + ".glb")
        if os.path.exists(p):
            out.append((p, "Weapon_" + side, weapon, side))
    return out


def is_common(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    return any(stem == s for items in COMMON_WEAPONS.values() for s, _ in items)


# ---------------------------------------------------------------- 합치기


def _offset(lst, key, base):
    for item in lst:
        if key in item:
            item[key] += base


def merge(g, b, g2, b2, mount, weapon_anim_name):
    """g2(무기)를 g(몸)의 mount 노드 아래에 붙여요. weapon_anim_name(몸 동작 이름) → 무기 동작 이름 또는 None."""
    fix_ibm(g2, b2)
    while len(b) % 4:
        b.append(0)
    bin_off = len(b)
    b.extend(b2)
    base = {
        k: len(g.get(k, []))
        for k in (
            "bufferViews",
            "accessors",
            "nodes",
            "meshes",
            "skins",
            "materials",
            "textures",
            "images",
            "samplers",
        )
    }
    for view in g2.get("bufferViews", []):
        view["byteOffset"] = view.get("byteOffset", 0) + bin_off
        view["buffer"] = 0
    _offset(g2.get("accessors", []), "bufferView", base["bufferViews"])
    _offset(g2.get("images", []), "bufferView", base["bufferViews"])
    _offset(g2.get("textures", []), "source", base["images"])
    _offset(g2.get("textures", []), "sampler", base["samplers"])
    for mat in g2.get("materials", []):
        for tex in _texture_refs(mat):
            tex["index"] += base["textures"]
    for mesh in g2.get("meshes", []):
        for prim in mesh.get("primitives", []):
            prim["attributes"] = {
                k: v + base["accessors"] for k, v in prim["attributes"].items()
            }
            if "indices" in prim:
                prim["indices"] += base["accessors"]
            if "material" in prim:
                prim["material"] += base["materials"]
    for skin in g2.get("skins", []):
        skin["joints"] = [j + base["nodes"] for j in skin["joints"]]
        if "inverseBindMatrices" in skin:
            skin["inverseBindMatrices"] += base["accessors"]
        if "skeleton" in skin:
            skin["skeleton"] += base["nodes"]
    for node in g2.get("nodes", []):
        if "children" in node:
            node["children"] = [c + base["nodes"] for c in node["children"]]
        if "mesh" in node:
            node["mesh"] += base["meshes"]
        if "skin" in node:
            node["skin"] += base["skins"]
    for key in (
        "bufferViews",
        "accessors",
        "nodes",
        "meshes",
        "skins",
        "materials",
        "textures",
        "images",
        "samplers",
    ):
        if g2.get(key):
            g.setdefault(key, []).extend(g2[key])

    names = [n.get("name", "") for n in g["nodes"][: base["nodes"]]]
    mount_index = names.index(mount) if mount in names else None
    scene = g["scenes"][g.get("scene", 0)]
    for root in g2["scenes"][g2.get("scene", 0)]["nodes"]:
        r = root + base["nodes"]
        if "skin" in g["nodes"][r] or mount_index is None:
            scene["nodes"].append(
                r
            )  # 스킨 메시 노드는 장면 맨 위 (glTF 는 위치를 안 써요)
        else:
            g["nodes"][mount_index].setdefault("children", []).append(r)

    # 무기 동작을 같은 이름의 몸 동작에 합치기
    weapon_anims = {a["name"]: a for a in g2.get("animations", [])}
    merged = 0
    for anim in g.get("animations", []):
        wname = weapon_anim_name(anim["name"])
        src = weapon_anims.get(wname) if wname else None
        if not src:
            continue
        s0 = len(anim["samplers"])
        for sp in src["samplers"]:
            anim["samplers"].append(
                {
                    **sp,
                    "input": sp["input"] + base["accessors"],
                    "output": sp["output"] + base["accessors"],
                }
            )
        for ch in src["channels"]:
            anim["channels"].append(
                {
                    "sampler": ch["sampler"] + s0,
                    "target": {
                        **ch["target"],
                        "node": ch["target"]["node"] + base["nodes"],
                    },
                }
            )
        merged += 1
    return mount_index is not None, merged


def _texture_refs(mat):
    refs = []
    pbr = mat.get("pbrMetallicRoughness", {})
    for key in ("baseColorTexture", "metallicRoughnessTexture"):
        if key in pbr:
            refs.append(pbr[key])
    for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
        if key in mat:
            refs.append(mat[key])
    return refs


def weapon_anim_namer(name, weapon, side):
    """몸 동작 이름 → 무기 동작 이름: Eleven_Hammer_Skill04 → WPA_Eleven_R_Hammer_Skill04,
    Eleven_Common_Death → WPA_Eleven_R_Hammer_Common_Death"""

    def namer(anim):
        a = anim
        if a.startswith(f"{name}_{weapon}_"):
            return f"WPA_{name}_{side}_{weapon}_" + a[len(name) + len(weapon) + 2 :]
        if a.startswith(f"{name}_Common_"):
            return f"WPA_{name}_{side}_{weapon}_Common_" + a[len(name) + 8 :]
        return None

    return namer


def prepare(main, attaches, out_path, name):
    """몸 + 무기를 합친 .glb 와 합친 sidecar 를 써요. 돌려줌: (경로, sidecar, 보고 줄들)"""
    g, b = read_glb(main)
    notes = [f"body\t{os.path.basename(main)}\tibmFixed={fix_ibm(g, b)}"]
    side = read_sidecar(main)
    for path, mount, weapon, hand in attaches:
        g2, b2 = read_glb(path)
        if is_common(path):
            for root in g2["scenes"][g2.get("scene", 0)]["nodes"]:
                node = g2["nodes"][root]
                node["name"] = COMMON_PREFIX + node.get("name", "weapon")
        namer = weapon_anim_namer(name, weapon, hand)
        ok, merged = merge(g, b, g2, b2, mount, namer)
        notes.append(
            f"weapon\t{os.path.basename(path)}\tmount={mount if ok else 'none'}\tanims={merged}"
        )
        ws = read_sidecar(path)
        side["meshVisible"].update(ws["meshVisible"])
        wanim = {}
        for a in g.get("animations", []):
            wn = namer(a["name"])
            if wn and wn in ws["activation"]:
                wanim[a["name"]] = ws["activation"][wn]
        for k, v in wanim.items():
            side["activation"].setdefault(k, {}).update(v)
    write_glb(g, b, out_path)
    return out_path, side, notes


# ---------------------------------------------------------------- 숨길 메시

LOD_RX = re.compile(r"(?i)_?lod_?(\d+)$")
LOBBY_RX = re.compile(r"(?i)(_lobby|wp_special|/weapon_[lr]/)")


# 렌더에 안 넣는 것: 승리 연출 카메라 · 이펙트 · 배경 소품 · 후처리 (12-02 펜리르 가로등 · 승리 글자판)
JUNK_RX = re.compile(r"(?i)(^|/)(fx_|e_camera|bg_)|post_?process")


# 몸 모델 안에 든 Wp_Special 이 진짜 무기인 실험체 (블레어 쌍검 · 양날검 = Wp_Special_Blair_B_L/R + Pin). 모델 이름 소문자 → 메시 끝 이름 정규식
KEEP_SPECIAL = {"blair": r"(?i)^wp_special_blair"}


def hidden_meshes(paths, body_root=None, name=""):
    """LOD 는 같은 이름 중 가장 낮은 번호만, 로비 소품은 숨김. paths: 메시 전체 경로들. 숨길 경로 set.
    name: 모델 이름 (KEEP_SPECIAL 에 있으면 그 Wp_Special 은 보여요)"""
    keep = KEEP_SPECIAL.get((name or "").lower())
    hide = set()
    groups = {}
    for p in paths:
        last = p.split("/")[-1]
        m = LOD_RX.search(last)
        level = int(m.group(1)) if m else 0
        base = LOD_RX.sub("", last)
        groups.setdefault(base, []).append((level, p))
    for items in groups.values():
        low = min(level for level, _ in items)
        hide.update(p for level, p in items if level > low)
    for p in paths:
        if body_root and not p.startswith(body_root):
            continue  # 붙인 무기는 그대로
        if "/" + COMMON_PREFIX in p:
            continue  # 손에 붙인 공용 무기 (Weapon_R 아래라도 보여요)
        if keep and re.search(keep, p.split("/")[-1]):
            continue
        if LOBBY_RX.search(p) or JUNK_RX.search(p):
            hide.add(p)
    return hide
