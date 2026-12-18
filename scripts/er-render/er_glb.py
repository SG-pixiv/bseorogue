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

# 끝의 _LOD 는 번호가 없을 수도 있어요 (12-03 검수: 티아 WP_Tia_S000_R_Bat_LOD 를 못 찾고 공용 방망이를 붙였음).
# 대소문자 무시: 전용 무기 꺼내기(weapon3-1203, resources.assets)는 물체 이름 그대로라 WP_Fiora_S000_R_Rapier 꼴
WEAPON_RX = re.compile(
    r"^WP_(?P<name>[A-Za-z]+)_(?P<skin>S\d+)_(?P<side>[RL])_(?P<weapon>[A-Za-z]+)(?P<lod>_LOD\d*)?\.glb$",
    re.IGNORECASE,
)
DUP_RX = re.compile(r" \(\d+\)\.glb$")


def choose_models(folder, name, skin="S000", others=None, weapon=None, body_rx=None):
    """몸 모델 1개 + 무기 [(경로, 마운트, 무기 이름, 쪽)]. others 에 리스트를 주면 다음 후보 몸 모델들을 순서대로 넣어요
    (고른 몸에 동작이 안 붙을 때 다음 것으로, 12-02 미르카 L_Mirka).
    12-10 스킨 진화 렌더: 다른 스킨(S003 · S005 를 한 폴더에 같이 꺼내요)의 몸은 다음 후보에도 안 넣고,
    무기가 정해져 있으면 그 무기 것만 (재키 S005 는 손마다 도끼 · 쌍검 · 한손검 · 양손검이 다 있어요).
    12-17 body_rx: 몸 후보를 파일 이름이 이 정규식에 맞는 것만 (이안 변신 모습 = Lyanh_Ghost, 사람 모습 L_Lyanh_Human 말고)"""
    # 번호 붙은 것(Debi (3))도 후보: 이름이 같은 다른 모델일 수 있어요 (데비 기본 스킨이 Debi (3))
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".glb"))
    bodies = []
    for f in files:
        # 무기 · 무대 소품 모델은 몸 후보가 아니에요 (12-10 하트 S007: 몸이 없어서 Weapon_Special_Hart_S007_02 큰 기타를 몸으로 그렸어요)
        if re.match(r"(?i)^(wp|wpl|wpa|wp_special|weapon|weapon_special)_", f):
            continue
        if body_rx and not re.search(body_rx, f, re.IGNORECASE):
            continue
        keys = list(read_sidecar(os.path.join(folder, f))["meshVisible"].keys())
        if not keys:
            continue
        text = f + " " + " ".join(keys)
        if skin == "S000":
            right_skin = not re.search(r"_S00[1-9]", text)
            # 12-18: 파일 이름이 그 스킨인 것을 먼저 (L_Theodore_S003 안에 S002 배터리 메시가 있어 진화1 을 S003 몸으로 그렸어요)
            file_skin = not re.search(r"_S00[1-9]", f)
        else:
            right_skin = bool(re.search(rf"(?i)_{re.escape(skin)}(?![0-9])", text))
            file_skin = bool(re.search(rf"(?i)_{re.escape(skin)}(?![0-9])", f))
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
                whole and file_skin,
                whole,
                right_skin,
                lobby,
                len(keys),
                not dup,
                size,
                f,
            )
        )
    if skin != "S000":
        # 그 스킨 몸이 없으면 없음 (다른 스킨 몸으로 그리면 틀린 그림이에요). 그 스킨 통째 > 그 스킨 한 덩어리
        # (게임 안 모델 Nicky_S005_LOD1), 부위만 든 것은 안 써요.
        # 12-19: 12-18 에 `whole and file_skin` 칸을 넣으면서 이 거르기가 b[3](= 통째)로 밀려 다른 스킨 몸도 통과 →
        # 니키 · 리 다이린 진화1 이 S006 · S007 몸, 이바 진화2 가 S004 몸, 하트 진화2 가 S004 몸으로 그려졌어요
        bodies = [b for b in bodies if b[0] and b[4]]
    ranked = [b[-1] for b in sorted(bodies, reverse=True)]
    body = ranked[0] if ranked else None
    weapons = {}
    want = _weapon_set(weapon)
    # 정한 무기 것이 하나도 없으면 무기 종류는 안 따져요 (예전 그대로)
    if want and not any(
        (m := WEAPON_RX.match(f))
        and m["name"].lower() == name.lower()
        and m["skin"].upper() == skin.upper()
        and m["weapon"].lower() in want
        for f in files
    ):
        want = set()
    for f in files:
        m = WEAPON_RX.match(f)
        if (
            not m
            or m["name"].lower() != name.lower()
            or m["skin"].upper() != skin.upper()
            or "lobby" in f.lower()
            # 화살은 활 쏠 때 손에 잡는 탄이라 무기로 안 붙여요 (12-03 나딘: 석궁 대신 화살만 들었어요)
            or m["weapon"].lower() == "arrow"
            or (want and m["weapon"].lower() not in want)
        ):
            continue
        key = m["side"].upper()
        rank = 0 if not m["lod"] else int(m["lod"][4:] or "1")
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
    # 채찍: Weapon_Whip_01 은 0.5m 손잡이뿐(UV 가 한 점, 줄은 게임에서 이펙트)이라 막대처럼 보이지만
    # SG 14:52 "마이 채찍 들려 줘" → 그대로 들려요 (레녹스 · 라우라는 전용 채찍)
    "whip": [("Weapon_Whip_01", "R")],
    "bat": [("Weapon_Bat_01", "R")],
    "nunchaku": [("Weapon_Nunchaku_01", "R")],
    "bow": [("Weapon_Bow_01", "L")],
    "crossbow": [("Weapon_CrossBow_01", "R")],
    "guitar": [("Weapon_Guitar_01", "R")],
    # 2차 꺼내기(weapon2-1203): 이름에 쪽 · 종류가 더 붙은 것
    "tonfa": [("Weapon_Tonfa_L_01", "L"), ("Weapon_Tonfa_R_01", "R")],
    "glove": [("Weapon_Glove_R_01", "R")],
    "dual": [("Weapon_DualSword_L_01", "L"), ("Weapon_DualSword_R_01", "R")],
    "dualsword": [("Weapon_DualSword_L_01", "L"), ("Weapon_DualSword_R_01", "R")],
    "shriken": [("Weapon_Shuriken_ThrowinStar_01", "R")],
    "shuriken": [("Weapon_Shuriken_ThrowinStar_01", "R")],
    "throw": [("Weapon_Throw_Ironball_01", "R")],
}

# 이름 규칙(WP_<이름>_S000_<쪽>_<무기>)이 아닌 기본 스킨 전용 무기 (12-03 검수: 모델 폴더나 전용 무기 폴더에 있는데
# 못 찾고 공용 무기를 붙였음). 모델 이름 소문자 → [(파일 이름, 쪽, 무기(동작 이름의 무기 마디), 무기 동작 이름 틀 또는 None)].
# 무기가 정해져 있으면(--weapon) 그 무기 것만 — 알렉스는 모습마다 달라요
EXTRA_WEAPONS = {
    "bernice": [
        (
            "WP_SnipeRifle_Bernice_LOD1",
            "R",
            "Snipe",
            "WPA_SnipeRifle_Bernice_LOD1_{rest}",
        )
    ],
    "alex": [
        (
            "WP_Pistol_Alex_01_LOD1",
            "L",
            "Pistol",
            None,
        ),  # 무기 동작 이름이 WPA_Alex_L_Pistol_… = 왼손
        ("WP_Shuriken_Alex_01_LOD1", "R", "Shriken", None),
        ("WP_TwoHandSword_Alex_01_LOD1", "R", "TwoHandSword", None),
    ],
    "cathy": [("WP_OneHandSword_Cathy_01", "R", "OneHandSword", None)],  # 메스
    "lyanh": [("WP_LyAnh_Human_S000_R_OneHandSword", "R", "Human", None)],
    "markus": [
        ("WP_Markus_S000_L_Hammer_LOD1", "L", "Axe", None),  # 도끼 + 망치 둘 다 들어요
        ("WP_Markus_S000_R_Axe_LOD1", "R", "Axe", None),
    ],
    "priya": [("WP_Priya_S000_Guitar_01_LOD", "R", "Guitar", None)],
    "adriana": [("WP_Throw_Adriana_01", "R", "Throw", None)],
    # 12-10 SG "무기가 제대로 갖춰져 있는지": 아이작 톤파 · 슈린 레이피어는 스킬 무기(_SP0n_)라 공용 · 전용 무기에 없어서 맨손이었어요
    # (final-1210 이 E:\er-render\weapons\dedicated 에 꺼내요). 스킨 진화는 같은 이름의 그 스킨 것(S001 …)이 있으면 그것
    "isaac": [
        ("WP_Isaac_S000_SP01_Tonfa_R_LOD1", "R", "Tonfa", None),
        ("WP_Isaac_S000_SP02_Tonfa_L_LOD1", "L", "Tonfa", None),
    ],
    "xuelin": [("WP_Xuelin_S000_SP01_Rapier", "R", "Rapier", None)],
    # 히스이: 칼 3자루(자세마다 다른 칼) 중 SG 가 고를 때까지 지금 고른 동작(Sword03 자세)의 3번 칼. 무기 동작은
    # 몸 동작과 같은 이름(Hisui_2Hand_Sword03_…)이라 저절로 합쳐져요
    "hisui": [("WP_Hisui_S000_SP03_Sword03", "R", "2Hand", None)],
    # 유스티나 기계 석궁 2개 (SG 14:52 "유스티나 움직임 꺼내 줘"): extra-1203 이 Animator 로 꺼낸 것 + 무기 동작
    # WPA_Justyna_SP02/SP03_Crossbow_<동작> (날개 · 방아쇠). 손이 아니라 몸 노드에 붙여요 ("@노드 이름"):
    # 몸 동작이 Weapon_Special_2 · 3 을 몸 양옆 어깨 높이(±0.5m, 1.1m)로 옮겨요 = 게임에서 석궁이 떠 있는 자리
    "justyna": [
        (
            "WP_Justyna_S000_SP02_Crossbow",
            "@Weapon_Special_2",
            "CrossBow",
            ["WPA_Justyna_SP02_{weapon}_{rest}"],
        ),
        (
            "WP_Justyna_S000_SP03_Crossbow",
            "@Weapon_Special_3",
            "CrossBow",
            ["WPA_Justyna_SP03_{weapon}_{rest}"],
        ),
    ],
    # 12-10 SG "맨손 실험체 무기 찾아서 붙이기" · 12-11 "샬럿 유민 마르티나 무기 모델 찾고": 마르티나 손 카메라 (오른손).
    # 기본 WP_Martina_SP01_Camera_01_LOD1, 스킨 진화 WP_Martina_S00n_SP01_Camera_01 (arm2-1211 이 꺼냄) + 무기 동작
    # WPA_Martina_SP01_Camera_<동작> (wait · skill01). 12-10 에 붙인 …_ANY_Camera 는 다리 셋 달린 스킬용 설치 카메라였어요
    # (Martina_Cam_Leg01~03, 손이 아니라 등 뒤에 붙었음). 몸 안 Wp_Special_Martina_000 은 로비용이라 숨긴 채로 둬요
    "martina": [("WP_Martina_SP01_Camera_01_LOD1", "R", "Camera", ["WPA_Martina_SP01_Camera_{rest}"])],
    # 유민 부채: 몸 안 부채(Wp_Special_YuMin_Fan) 는 Weapon_Special_1 (몸 동작이 안 움직이는 옆 0.95m 바닥 자리) 아래라 땅에
    # 놓였어요 → 부채 자기 Animator WP_YuMin_S00n_SP01_Fan 을 따로 꺼내(arm2-1211) 오른손에 붙이고 무기 동작
    # WPA_YuMin_SP01_Fan_<무기>_<동작> (Arcana_wait · Common_death …, 부채살 펴고 접기) 을 몸 동작에 맞춰요
    "yumin": [
        (
            "WP_YuMin_S000_SP01_Fan",
            "R",
            "Arcana",
            ["WPA_YuMin_SP01_Fan_{weapon}_{rest}"],
        )
    ],
}

# 몸 모델 안에 든 진짜 무기 (Weapon_L · Weapon_R 아래라서 로비 소품처럼 숨겨지던 것). 이 실험체는 공용 무기를 안 붙여요.
# 모델 이름 소문자 → (보일 메시 끝 이름 정규식 또는 None, 무기 동작 이름 틀들).
# 레녹스: 왼손 채찍(줄 3m, 뼈 30개) — 몸 동작 Lenox_Whip_<x> 에 WPA_Lenox_SP01_Whip_<x> (없으면 WPA_Lenox_SP01_<x>) 를 합치고,
#   무기 동작이 없는 동작(쓰러짐)은 서 있기 무기 동작의 첫 자세로 멈춰 있게 (안 그러면 줄이 3m 일자로 뻗어요)
# 로지: 쌍권총 (Equip_L · Equip_R 아래). 유스티나: 몸의 기계 석궁 2개(Wp01/Wp02_Special_Justyna)가 무기라 공용 석궁은 빼요
IN_BODY_WEAPONS = {
    "lenox": (
        r"(?i)^lenox_weapon_01$",
        ("WPA_Lenox_SP01_Whip_{rest}", "WPA_Lenox_SP01_{rest}"),
    ),
    "rozzi": (r"(?i)^wp_rozzi_pistol_01_[lr]$", ()),
    "justyna": (None, ()),
    # 12-04 SG "르노어가 좀 이상하게 렌더링됐고 … 전부검수해줘": 아래 둘은 서 있기 동작이 몸 안의 자기 무기에 맞춰져 있어서
    # 공용 무기를 붙이면 옆으로 튀어나오거나(르노어 공용 기타) 빠졌어요(에스텔 방패)
    # 르노어: 바이올리니스트 — 몸 안 Wp_Special_Lenore_000 (Violin_Root 뼈) 이 두 손 사이 악기
    "lenore": (r"(?i)^wp_special_lenore_000$", ()),
    # 에스텔: 왼손 방패(Wp_Special_Estelle_000, Bone Shield) + 오른손 자기 도끼(_000_01, Bone Axe). 방패 무기 동작
    # WPA_Estelle_S000_SP02_Shield_<x> (펼침 · 접힘)
    "estelle": (
        r"(?i)^wp_special_estelle_000(_01)?$",
        ("WPA_Estelle_S000_SP02_Shield_{rest}",),
    ),
    # 12-10 SG "맨손 실험체 무기 찾아서 붙이기" (아르카나는 공용 무기 모델이 없어요): 몸 모델 안에 처음엔 꺼져 있는 자기 소품을
    # 늘 보이게. 바냐 날개 · 엠마 모자(손에 듦). 마르티나 스킨 진화는 EXTRA_WEAPONS 카메라(WP_Martina_S00n_ANY_Camera).
    "vanya": (r"(?i)^wp_special_vanya(_s\d{3})?_wings?$", ()),
    "emma": (r"(?i)^wp_special_emma(_s\d{3})?_01$", ()),
    # 12-11 SG "샬럿 유민 마르티나 무기 모델 찾고": 샬럿 후광 Wp_Special_Charlotte_000_1 · _2 (스킨 S00n). 후광 뼈 Halo_Root 는
    # Weapon_Special_1 아래이고, 몸 동작(Charlotte_Arcana_Wait …)이 그 뼈를 머리 위 0.85m 쯤(바닥에서 2.4m)에 띄워요 =
    # 게임 데이터 그대로 머리 위에 뜬 큰 후광. 무기 동작 WPA_Charlotte_SP01_Halo_Wait 은 몸 동작과 같은 값이라 합칠 것이 없어요.
    # 12-10 엔 후광까지 키로 재서 실험체가 작아졌어요 → 키는 몸만 재요 (FRAME_IGNORE)
    "charlotte": (r"(?i)^wp_special_charlotte_(000|s\d{3})(_[12])?$", ("WPA_Charlotte_SP01_Halo_{rest}",)),
    # 12-18 SG "세레스 · 크레이버 · 루치아 등 각종 개인 무기 (기본지급 소총 등이 아닌 모델링에 포함된 자기 무기)":
    # 새 실험체는 게임 안 모델에 자기 무기가 들어 있어요 (ER 도 아이템 무기 대신 이걸 보여요). 공용 무기는 안 붙여요.
    # 작업 공간 bpy 로 한 장씩 렌더해 손에 쥐는지 확인 (docs 4-50). 옛 실험체(재키 · 아야 · 매그너스 …)는 몸 안 소품이
    # 스킬 · 로비 소품(전기톱 · 오토바이 · 기타 받침 …)이라 공용 무기 그대로가 맞아요.
    # 세레스: 몸 안 검 Wp_Special_Seres_000 (Sword_Root, 서 있기 동작이 손으로 옮겨요). 찻주전자 · 찻잔 · 회중시계는 로비 소품
    "seres": (r"(?i)^wp_special_seres_(000|s\d{3})$", ()),
    # 루치아: 오른손 Weapon_Special_1 의 자기 총 (Lucia_000_LOD1_Weapon_01 · 02) — 공용 저격총과 두 자루를 들고 있었어요
    "lucia": (r"(?i)^lucia_(000|s\d{3})_lod1_weapon_0[12]$", ()),
    # 다니엘: 오른손 Weapon_R 의 자기 단검 Wp_Special_Daniel_000
    "daniel": (r"(?i)^wp_special_daniel_(000|s\d{3})$", ()),
    # 엘레나: Weapon_Special_1 의 자기 레이피어 Wp_Special_Elena_000 (서 있기 동작이 손으로 옮겨요)
    "elena": (r"(?i)^wp_special_elena_(000|s\d{3})$", ()),
    # 아래는 로비 모델(L_ · V_)에만 무기가 있어서 FOLLOW_WEAPONS 로 손에 붙여요 (공용 무기 안 붙임)
    # 크레이버 진화1(S001) 총은 _01 없이 Wp_Special_Craver_S001 (12-18 wpn-1218: 손이 비고 허리 총집만)
    "craver": (r"(?i)^wp_special_craver_(000|s\d{3})(_01)?$", ()),
    "bihyung": (r"(?i)^wp_special_bihyung_(000|s\d{3})$", ()),
    "kenneth": (r"(?i)^wp_special_kenneth_(000|s\d{3})$", ()),
    "istvan": (r"(?i)^wp_special_istvan_(000|s\d{3})$", ()),
    # 테오도르 진화2(S003)는 총 이름이 Theodore_S003_Weapon (12-18 wpn-1218 에서 무기 없이 렌더됨)
    "theodore": (r"(?i)^(wp_special_theodore_(000|s\d{3})|theodore_s\d{3}_weapon)$", ()),
    "tazia": (r"(?i)^wp_special_tazia_(000|s\d{3})_(sword|shuriken_0[1-6])$", ()),
    # 가넷 진화2(S003) 사슬 칼은 Wp_Special_Garnet_S003 · _02 (12-18 wpn-1218: 무기 없이 렌더됨)
    "garnet": (r"(?i)^wp_special_garnet_(000_sword|s\d{3}(_sword|_02)?)$", ()),
    "henry": (r"(?i)^wp_special_henry_(000|s\d{3})$", ()),
    # 에이든: 몸 안 검이 두 자루 (Weapon_R 쪽은 기본 꺼짐, Weapon_Special_2 쪽은 바닥) → 바닥 것을 손에
    "aiden": (r"(?i)weapon_special_2/.*wp_special_aiden_(000|s\d{3})$", ()),
}

# 12-18 에 넣은 자기 무기 실험체 (키를 잴 때 무기는 빼요, render_er)
OWN_WEAPON_NAMES = frozenset(
    ("seres", "lucia", "daniel", "elena", "craver", "bihyung", "kenneth", "istvan", "theodore", "tazia", "garnet", "henry", "aiden")
)

# 12-18: 로비 모델(L_ · V_)에만 든 자기 무기 → 로비 서 있기 첫 장에서 쥔 그대로 손에 붙여요 (render_er.follow_weapons).
# 모델 이름 소문자 → 메시 정규식 ("/" 가 있으면 경로 전체에서 찾아요)
FOLLOW_WEAPONS = {
    name: IN_BODY_WEAPONS[name][0]
    for name in ("craver", "bihyung", "kenneth", "istvan", "theodore", "tazia", "henry", "aiden")
}
# 12-18 견본 검수 (가넷 큰 칼이 손이 아니라 옆에 서서 떠 있음): 칼이 자기 뼈대(Weapon_Special_1 아래 Bat_Root …)를 가진
# 무기라서, 로비에서 굳혀 붙이면(FOLLOW) 로비 자리(몸 옆에 세움) 그대로예요. 게임처럼 그 뼈대를 손 마운트(Weapon_R)에
# 붙여요: 손잡이 뼈(Bat_Root)가 마운트 자리, 칼끝 쪽이 마운트 +X (공용 무기 Weapon_Bat_01 과 같은 방향).
# 모델 이름 소문자 → (무기 뼈대 이름 정규식, 손잡이 뼈 이름, 마운트 노드)
MOUNT_RIGS = {
    "garnet": (r"^Weapon_Special_\d+(\.\d+)?$", "Bat_Root", "Weapon_R"),
}

# 키(화면 크기)를 잴 때 빼는 메시: 모델 이름 소문자 → (메시 끝 이름 정규식, 화면을 넓힐 배수).
# 머리 위에 크게 뜬 소품까지 키로 재면 실험체가 다른 실험체보다 작게 나와요 (12-10 샬럿). 배수만큼 화면을 넓혀 소품이 안 잘리게
FRAME_IGNORE = {
    # 12-18 견본 검수: 1.15 배로는 머리 위 후광 고리 윗부분이 그림 밖으로 잘려 반쪽만 보였어요 → 1.75 배 (고리 전체)
    "charlotte": (r"(?i)^wp_special_charlotte_(000|s\d{3})(_[12])?$", 1.75),
}

# 공용 무기를 손 자리에서 돌려 붙일 실험체 (모델 이름 소문자 → {"rotation": 쿼터니언 x, y, z, w, "grip": m}).
# 공용 망치(Weapon_Hammer_01)는 쥐는 자리가 머리에서 0.49m · 손잡이 1.27m 라 매그너스 · 수아 서 있기에서 머리를 쥐고 긴
# 손잡이가 머리 위로 솟았어요 (12-04 검수). 미르카는 그대로가 자연스러워서 안 바꿔요.
#   수아: Y 축 180° 뒤집어 손잡이가 땅 쪽 (SG 03:18 "나머지는 괜찮은거같아")
#   매그너스: SG 03:18 "매그너스 망치 앞으로 들게" → 손잡이 끝(grip 1.2m 밀기)을 쥐고 머리가 몸 앞 아래(땅)로.
#     돌림은 서 있기(Magnus_Hammer_wait) 첫 자세의 Weapon_R 축에서 계산: 머리 방향 = 앞 0.77 · 아래 0.62 · 오른쪽 0.15
WEAPON_TURN = {
    "magnus": {"rotation": (0.0, 0.0931, 0.2194, 0.9712), "grip": 1.2},
    "sua": {"rotation": (0.0, 1.0, 0.0, 0.0)},
}


def find_glb(folders, stem):
    """폴더들에서 이름(대소문자 무시)이 stem 인 .glb — 번호 없는 것 먼저, 그다음 'stem (1).glb' 꼴"""
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        files = os.listdir(folder)
        low = {f.lower(): f for f in files}
        if stem.lower() + ".glb" in low:
            return os.path.join(folder, low[stem.lower() + ".glb"])
        for f in sorted(files):
            if DUP_RX.sub(".glb", f).lower() == stem.lower() + ".glb":
                return os.path.join(folder, f)
    return None


def _weapon_set(weapon):
    return {w.strip().lower() for w in (weapon or "").split("+") if w.strip()}


def extra_attaches(folders, name, weapon=None, skin="S000"):
    """EXTRA_WEAPONS 에서 [(경로, 마운트, 무기, 쪽, 무기 동작 틀)] — 파일이 있는 것만.
    스킨 진화(skin S001 …)는 이름의 S000 을 그 스킨으로 바꾼 것(끝 _LOD1 없는 것도)을 먼저 찾아요"""
    want = _weapon_set(weapon)
    out = []
    for stem, side, wtype, tmpl in EXTRA_WEAPONS.get((name or "").lower(), []):
        if want and wtype.lower() not in want:
            continue
        p = None
        if skin and skin.upper() != "S000":
            if "_S000_" in stem:
                skin_stem = stem.replace("_S000_", f"_{skin.upper()}_")
            elif "_ANY_" in stem:  # WP_Martina_ANY_Camera_01_LOD1 → WP_Martina_S001_ANY_Camera
                skin_stem = re.sub(r"_ANY_(.+?)_\d+(_LOD\d*)?$", rf"_{skin.upper()}_ANY_\1", stem)
            else:  # WP_Martina_SP01_Camera_01_LOD1 → WP_Martina_S001_SP01_Camera_01 (12-11)
                skin_stem = re.sub(r"^(WP_[A-Za-z]+)_", rf"\1_{skin.upper()}_", stem)
            p = find_glb(folders, skin_stem) or find_glb(folders, re.sub(r"_LOD\d*$", "", skin_stem))
        p = p or find_glb(folders, stem)
        if p:
            mount = side[1:] if side.startswith("@") else "Weapon_" + side
            out.append((p, mount, wtype, side.lstrip("@"), tmpl))
    return out


# 늘 옆에 있는 동료 (SG 11:12 "클로에 인형 니나도 옆에 항상 있는 상태로"). 모델 이름 소문자 →
# (모델 폴더의 파일 이름, 붙일 몸 노드, 위치(그 노드 기준 m), 동료 동작 이름 틀들). 몸 동작 <이름>_<무기>_<x> 에
# Nina_Common_<x> 를 합치고, 없으면(Q · R) 니나 서 있기 첫 자세로 멈춰 있게
COMPANIONS = {
    # 붙일 노드는 Root 의 부모(Chloe_S000): 니나 모델에도 회전이 든 자기 Root 가 있어서
    # 클로에 Root 에 붙이면 두 번 돌아 거꾸로 섰어요 (12-03 검수 3차: 발밑 아래에 눈만 보였음)
    "chloe": (
        "Chloe_Nina_S000_LOD1",
        "Chloe_S000",
        (-0.75, 0.0, 0.15),
        ["Nina_Common_{rest}"],
    ),
}
COMPANION_PREFIX = "CP_"


def companion_attach(folder, name):
    """COMPANIONS 에 있으면 prepare 가 붙일 항목 (경로, 마운트, 무기, 쪽, 틀, 설정) 또는 None"""
    spec = COMPANIONS.get((name or "").lower())
    if not spec:
        return None
    stem, mount, offset, templates = spec
    p = find_glb([folder], stem)
    if not p:
        return None
    extra = {
        "prefix": COMPANION_PREFIX,
        "offset": offset,
        "freeze": True,
        "kind": "companion",
    }
    return (p, mount, "Common", mount, templates, extra)


def dedicated_attaches(folder, name, skin="S000", weapon=None):
    """전용 무기 폴더(weapon3-1203 이 꺼낸 WP_<이름>_S000_<쪽>_<무기>.glb)에서 [(경로, 마운트, 무기, 쪽)].
    무기가 정해져 있으면 그 무기 것만 (카밀로: 레이피어일 때 쌍검은 빼요), 맞는 게 없으면 빈 목록"""
    if not folder or not os.path.isdir(folder):
        return []
    want = _weapon_set(weapon)
    best = {}
    for f in sorted(os.listdir(folder)):
        m = WEAPON_RX.match(DUP_RX.sub(".glb", f))
        if (
            not m
            or m["name"].lower() != (name or "").lower()
            or m["skin"].upper() != skin.upper()
            or (want and m["weapon"].lower() not in want)
            or m["weapon"].lower() == "arrow"
        ):
            continue
        side = m["side"].upper()
        rank = (0 if not m["lod"] else int(m["lod"][4:] or "1"), bool(DUP_RX.search(f)))
        if side not in best or rank < best[side][0]:
            best[side] = (rank, f, m["weapon"])
    return [
        (os.path.join(folder, f), "Weapon_" + side, weapon_name, side)
        for side, (_, f, weapon_name) in sorted(best.items())
    ]


def in_body_weapon(name):
    return (name or "").lower() in IN_BODY_WEAPONS


def in_body_keep(name):
    """몸 안 무기 메시 끝 이름 정규식 (없으면 None)"""
    return IN_BODY_WEAPONS.get((name or "").lower(), (None,))[0]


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


# 손 마운트가 없는 몸의 대신 자리: ER 몸(L_Nadine_S004 등)의 Weapon_R · Weapon_L 은 손 뼈 아래 같은 자리 · 방향이에요
HAND_MOUNTS = {
    "Weapon_R": ("Bip001 R Hand", {"translation": (0.0543, 0.0, 0.0), "rotation": (-0.0578, -0.6529, 0.0574, 0.7531)}),
    "Weapon_L": ("Bip001 L Hand", {"translation": (0.0543, 0.0, 0.0), "rotation": (0.0578, 0.6529, 0.0574, 0.7531)}),
}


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
    if mount_index is None and mount in HAND_MOUNTS and HAND_MOUNTS[mount][0] in names:
        # 12-19: 로비 몸에 Weapon_R 이 없으면(나딘 진화2 L_Nadine_S005 — 석궁이 바닥에 놓였어요) 손 뼈 아래에
        # 다른 ER 몸과 같은 자리의 Weapon_R · Weapon_L 을 만들어 붙여요
        hand, trs = HAND_MOUNTS[mount]
        mount_index = len(g["nodes"])
        g["nodes"].append({"name": mount, **{k: list(v) for k, v in trs.items()}})
        g["nodes"][names.index(hand)].setdefault("children", []).append(mount_index)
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
        _, src = _first_anim(weapon_anims, weapon_anim_name(anim["name"]))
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


def weapon_anim_namer(name, weapon, side, template=None, only_templates=False):
    """몸 동작 이름 → 무기 동작 이름 후보들 (앞에 있는 것 먼저): Eleven_Hammer_Skill04 → WPA_Eleven_R_Hammer_Skill04,
    Eleven_Common_Death → WPA_Eleven_R_Hammer_Common_Death. 그다음 몸 동작과 같은 이름(티아 방망이 Tia_Bat_wait),
    앞에 WPA_ 만 붙은 이름(히스이 칼 WPA_Hisui_2Hand_Sword01_atk01), 틀들.
    틀(template, 하나 또는 여럿): {weapon} = 몸 동작의 무기 마디(CrossBow · Common), {rest} = 그 뒤
    (버니스 WPA_SnipeRifle_Bernice_LOD1_{rest}, 유스티나 석궁 WPA_Justyna_SP02_{weapon}_{rest} → …_Crossbow_wait).
    이름 찾기는 _first_anim 이 대소문자까지 무시하고 한 번 더 봐요"""
    templates = [template] if isinstance(template, str) else list(template or [])

    def namer(anim):
        a = anim
        out = []
        parts = a[len(name) + 1 :].split("_", 1) if a.startswith(f"{name}_") else []
        if (
            only_templates
        ):  # 동료(니나): 그 모델에 클로에 동작도 같은 이름으로 들어 있을 수 있어서 틀만
            return (
                [t.format(weapon=parts[0], rest=parts[1]) for t in templates]
                if len(parts) == 2
                else []
            )
        if a.startswith(f"{name}_{weapon}_"):
            out.append(
                f"WPA_{name}_{side}_{weapon}_" + a[len(name) + len(weapon) + 2 :]
            )
        elif a.startswith(f"{name}_Common_"):
            out.append(f"WPA_{name}_{side}_{weapon}_Common_" + a[len(name) + 8 :])
        out.append(a)
        out.append("WPA_" + a)
        if len(parts) == 2:
            for t in templates:
                out.append(t.format(weapon=parts[0], rest=parts[1]))
        return out

    return namer


def _first_anim(weapon_anims, names):
    """후보 이름 중 처음 있는 것 (이름, 값). 같은 이름이 없으면 대소문자 무시로 한 번 더"""
    if not names:
        return None, None
    if isinstance(names, str):
        names = [names]
    for n in names:
        if n in weapon_anims:
            return n, weapon_anims[n]
    low = {}
    for k in weapon_anims:
        low.setdefault(k.lower(), k)
    for n in names:
        k = low.get(n.lower())
        if k is not None:
            return k, weapon_anims[k]
    return None, None


def _accessor_floats(g, b, index):
    """float 접근자(SCALAR · VEC2~4 · MAT4)의 값들 → numpy (개수, 성분)"""
    acc = g["accessors"][index]
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
    view = g["bufferViews"][acc["bufferView"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride", 4 * comps)
    raw = np.frombuffer(bytes(b), dtype=np.uint8)
    if stride == 4 * comps:
        flat = raw[start : start + acc["count"] * stride].tobytes()
        return np.frombuffer(flat, dtype="<f4").reshape(acc["count"], comps).copy()
    rows = [
        np.frombuffer(
            raw[start + i * stride : start + i * stride + 4 * comps].tobytes(),
            dtype="<f4",
        )
        for i in range(acc["count"])
    ]
    return np.array(rows, dtype=np.float32).reshape(acc["count"], comps)


def _add_accessor(g, b, values, acc_type):
    """새 float 접근자를 버퍼 끝에 붙이고 번호를 돌려줘요"""
    while len(b) % 4:
        b.append(0)
    data = np.ascontiguousarray(values, dtype="<f4")
    g.setdefault("bufferViews", []).append(
        {"buffer": 0, "byteOffset": len(b), "byteLength": data.nbytes}
    )
    b.extend(data.tobytes())
    flat = data.reshape(len(data), -1)
    g.setdefault("accessors", []).append(
        {
            "bufferView": len(g["bufferViews"]) - 1,
            "componentType": 5126,
            "count": len(flat),
            "type": acc_type,
            "min": flat.min(axis=0).tolist(),
            "max": flat.max(axis=0).tolist(),
        }
    )
    return len(g["accessors"]) - 1


def _still_pose(g, b, still, node_base=0, acc_base=0):
    """still 동작(무기 서 있기)의 첫 자세를 키 1개짜리 접근자로: [(target, 값 접근자)] + 시간 0 접근자.
    node_base · acc_base: 합치기 전 무기 .glb 번호를 합친 .glb 번호로 (merge 뒤에 부를 때)"""
    zero = _add_accessor(g, b, np.zeros((1, 1), dtype=np.float32), "SCALAR")
    frozen = []
    for ch in still["channels"]:
        sp = still["samplers"][ch["sampler"]]
        out = sp["output"] + acc_base
        acc_type = g["accessors"][out]["type"]
        vals = _accessor_floats(g, b, out)
        # CUBICSPLINE 은 (안쪽 탄젠트, 값, 바깥 탄젠트) 셋씩이라 둘째가 값
        first = vals[1:2] if sp.get("interpolation") == "CUBICSPLINE" else vals[:1]
        target = dict(ch["target"])
        if "node" in target:
            target["node"] += node_base
        frozen.append((target, _add_accessor(g, b, first, acc_type)))
    return frozen, zero


def _apply_still(anim, frozen, zero):
    """몸 동작에 멈춘 자세 채널을 붙여요 (몸 동작이 이미 움직이는 노드 · 속성은 빼고)"""
    taken = {
        (c["target"].get("node"), c["target"].get("path")) for c in anim["channels"]
    }
    for target, out in frozen:
        if (target.get("node"), target.get("path")) in taken:
            continue
        anim["samplers"].append({"input": zero, "output": out, "interpolation": "STEP"})
        anim["channels"].append(
            {"sampler": len(anim["samplers"]) - 1, "target": dict(target)}
        )


REST_ANIM = "__rest__"


def add_rest_anim(g, b):
    """어느 동작에서든 움직이는 노드 · 속성의 쉬는 값(노드 TRS)을 키 1개로 담은 동작 __rest__ 를 더해요. 채널 수.
    블렌더는 동작에 없는 노드 · 뼈를 앞 동작(가져올 때 붙는 승리 동작)의 값 그대로 두거나 묶은 자세(bind)로 돌려서,
    게임(Unity: 동작에 없는 값은 프리팹 값)과 달랐어요 — 헤이즈 총 가방이 승리 동작처럼 몸 앞에 가로로 (12-04).
    render_er 가 동작을 붙이기 전에 이걸 먼저 붙여요"""
    nodes = g.get("nodes", [])
    want = {}
    for anim in g.get("animations", []):
        if anim.get("name") == REST_ANIM:
            return 0
        for c in anim["channels"]:
            nd, path = c["target"].get("node"), c["target"].get("path")
            if nd is None or path not in ("translation", "rotation", "scale"):
                continue
            if "matrix" in nodes[nd]:
                continue
            want[(nd, path)] = True
    if not want:
        return 0
    default = {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}
    kind = {"translation": "VEC3", "rotation": "VEC4", "scale": "VEC3"}
    zero = _add_accessor(g, b, np.zeros((1, 1), dtype=np.float32), "SCALAR")
    rest = {"name": REST_ANIM, "samplers": [], "channels": []}
    for nd, path in sorted(want):
        value = np.array([nodes[nd].get(path, default[path])], dtype=np.float32)
        out = _add_accessor(g, b, value, kind[path])
        rest["samplers"].append({"input": zero, "output": out, "interpolation": "STEP"})
        rest["channels"].append(
            {
                "sampler": len(rest["samplers"]) - 1,
                "target": {"node": nd, "path": path},
            }
        )
    g["animations"].append(rest)
    return len(rest["channels"])


def _body_anim(a, name):
    return a.startswith(f"{name}_") and not a.startswith("WPA_")


def fold_in_body_anims(g, b, name):
    """IN_BODY_WEAPONS 의 무기 동작을 같은 몸 동작에 합쳐요 (레녹스 채찍 줄). 무기 동작이 없는 몸 동작은
    첫째 틀의 서 있기(wait) 무기 동작 첫 자세로 멈춰 있게. 합친 몸 동작 수를 돌려줘요"""
    templates = IN_BODY_WEAPONS.get((name or "").lower(), (None, ()))[1]
    if not templates:
        return 0
    anims = g.get("animations", [])
    by_name = {}
    by_low = {}
    for a in anims:
        by_name.setdefault(a["name"], a)
        by_low.setdefault(a["name"].lower(), a)

    def pick(rest):
        # 대소문자가 섞여요 (샬럿 WPA_Charlotte_SP01_Halo_Wait 인데 서 있기는 "wait" 로 찾아요, 12-11)
        for t in templates:
            n = t.format(rest=rest)
            a = by_name.get(n) or by_low.get(n.lower())
            if a:
                return a
        return None

    still = pick("wait")
    frozen = zero = None  # 서 있기 무기 동작 첫 자세 (처음 쓸 때 만들어요)
    count = 0
    for anim in anims:
        a = anim["name"]
        if not a.startswith(f"{name}_") or a.startswith("WPA_"):
            continue
        parts = a[len(name) + 1 :].split("_", 1)
        if len(parts) < 2:
            continue
        src = None if parts[0] == "Common" else pick(parts[1])
        taken = {
            (c["target"].get("node"), c["target"].get("path")) for c in anim["channels"]
        }
        if src is not None:
            for ch in src["channels"]:
                key = (ch["target"].get("node"), ch["target"].get("path"))
                if key in taken:
                    continue
                anim["samplers"].append(dict(src["samplers"][ch["sampler"]]))
                anim["channels"].append(
                    {"sampler": len(anim["samplers"]) - 1, "target": dict(ch["target"])}
                )
            count += 1
            continue
        if still is None:
            continue
        if frozen is None:
            frozen, zero = _still_pose(g, b, still)
        _apply_still(anim, frozen, zero)
        count += 1
    return count


# 몸을 따라가게 다시 붙일 뼈 묶음 (SG 11:12 "펜리르 꼬리도 추가"). 모델 이름 소문자 → [(묶음 맨 위 노드, 새 부모 노드)].
# 펜리르 꼬리 Tail_Root 는 Root 아래에 로비 장면 자리(몸에서 10m 넘게)로 있고, 게임에선 스크립트(SOX)가 골반을 따라가게 해요.
# 블렌더에선 15m 옆에 남아서 꼬리를 지우고 렌더했어요(mask_stray_bones). 스킨의 bind 자세(골반 ↔ 꼬리 뼈)대로
# 골반 아래로 옮기고, 그 묶음을 움직이던 동작 채널(장면 자리 값)은 지워요
FOLLOW_BIND = {
    "fenrir": [("Tail_Root", "Bip001 Pelvis"), ("TailEcc_Root", "Bip001 Pelvis")]
}


def _node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    t = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sc = node.get("scale", [1, 1, 1])
    rot = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    m = np.eye(4)
    m[:3, :3] = rot * np.array(sc, dtype=np.float64)
    m[:3, 3] = t
    return m


def _set_node_matrix(node, m):
    """4x4 → translation · rotation · scale (그림자 없는 회전 + 양수 크기)"""
    for k in ("matrix", "translation", "rotation", "scale"):
        node.pop(k, None)
    t = m[:3, 3]
    sc = np.linalg.norm(m[:3, :3], axis=0)
    r = m[:3, :3] / sc
    tr = np.trace(r)
    if tr > 0:
        q = np.sqrt(tr + 1.0) * 2
        w, x, y, z = (
            0.25 * q,
            (r[2, 1] - r[1, 2]) / q,
            (r[0, 2] - r[2, 0]) / q,
            (r[1, 0] - r[0, 1]) / q,
        )
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        q = np.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2
        w, x, y, z = (
            (r[2, 1] - r[1, 2]) / q,
            0.25 * q,
            (r[0, 1] + r[1, 0]) / q,
            (r[0, 2] + r[2, 0]) / q,
        )
    elif r[1, 1] > r[2, 2]:
        q = np.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2
        w, x, y, z = (
            (r[0, 2] - r[2, 0]) / q,
            (r[0, 1] + r[1, 0]) / q,
            0.25 * q,
            (r[1, 2] + r[2, 1]) / q,
        )
    else:
        q = np.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2
        w, x, y, z = (
            (r[1, 0] - r[0, 1]) / q,
            (r[0, 2] + r[2, 0]) / q,
            (r[1, 2] + r[2, 1]) / q,
            0.25 * q,
        )
    node["translation"] = [float(v) for v in t]
    node["rotation"] = [float(v) for v in (x, y, z, w)]
    node["scale"] = [float(v) for v in sc]


def follow_bind(g, b, name):
    """FOLLOW_BIND 의 뼈 묶음을 bind 자세대로 새 부모 아래로. 옮긴 묶음 수"""
    specs = FOLLOW_BIND.get((name or "").lower(), [])
    if not specs:
        return 0
    nodes = g.get("nodes", [])
    names = [n.get("name", "") for n in nodes]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    binds = {}
    for sk in g.get("skins", []):
        if "inverseBindMatrices" not in sk:
            continue
        ibm = _accessor_floats(g, b, sk["inverseBindMatrices"]).astype(np.float64)
        for k, j in enumerate(sk["joints"]):
            binds.setdefault(j, np.linalg.inv(ibm[k].reshape(4, 4).T))
    moved = 0
    for top_name, new_parent_name in specs:
        if top_name not in names or new_parent_name not in names:
            continue
        top, newp = names.index(top_name), names.index(new_parent_name)
        if newp not in binds:
            continue
        # top 아래에서 bind 가 있는 첫 뼈(너비 우선)와 top → 그 뼈 사이 노드 변환
        queue = [(c, _node_matrix(nodes[c])) for c in nodes[top].get("children", [])]
        first = None
        while queue:
            i, chain = queue.pop(0)
            if i in binds:
                first = (i, chain)
                break
            queue += [
                (c, chain @ _node_matrix(nodes[c]))
                for c in nodes[i].get("children", [])
            ]
        if first is None:
            continue
        j0, chain = first
        local = np.linalg.inv(binds[newp]) @ binds[j0] @ np.linalg.inv(chain)
        _set_node_matrix(nodes[top], local)
        old = parent.get(top)
        if old is not None:
            nodes[old]["children"] = [c for c in nodes[old]["children"] if c != top]
        else:
            for sc in g.get("scenes", []):
                sc["nodes"] = [c for c in sc.get("nodes", []) if c != top]
        nodes[newp].setdefault("children", []).append(top)
        # 묶음을 움직이던 동작 채널 지우기
        group = {top}
        stack = [top]
        while stack:
            for c in nodes[stack.pop()].get("children", []):
                group.add(c)
                stack.append(c)
        for anim in g.get("animations", []):
            anim["channels"] = [
                c for c in anim["channels"] if c["target"].get("node") not in group
            ]
        moved += 1
    return moved


# 동작이 움직이지 않게 그대로 둘 노드 (모델 이름 소문자 → 노드 이름들). 시우카이 삿갓 Xiukai_Satgat 는 머리 아래에 있는데
# 몸 동작(Xiukai_Spear_wait 등)의 삿갓 채널은 땅 기준 자리(높이 1.8m) 값이라 머리 기준으로 쓰면 옆에 떠요(12-03 91명 렌더).
# 그 채널을 지우면 쉬는 자리(머리 위)에 그대로 있어요
STILL_NODES = {"xiukai": ["Xiukai_Satgat"]}

# 손을 그대로 따라가게 할 무기 뼈 (모델 이름 소문자 → (기준 동작, [(뼈, 손 노드)])). 니아 권총 뿌리(Pistol_L/R_Root) 동작 값은
# 손이 아니라 몸 기준 자리(손 높이 0.85m)이고 공격(Atk01)에는 아예 없어서, 손에 붙이면 무릎 옆 · 머리 위 · 발밑에 떴어요
# (12-04 검수). 기준 동작(서 있기)에서 몸 기준 자리에 있을 때의 손 기준 자리를 재서 그 자리로 손 아래에 옮기고 채널은 지워요
HAND_FOLLOW = {
    "niah": (
        "Niah_Common_Wait",
        [("Pistol_L_Root", "Weapon_L"), ("Pistol_R_Root", "Weapon_R")],
    )
}


def hand_follow(g, b, name):
    """HAND_FOLLOW 뼈를 손 아래로 옮겨요. 옮긴 뼈 수"""
    spec = HAND_FOLLOW.get((name or "").lower())
    if not spec:
        return 0
    ref_name, pairs = spec
    nodes = g.get("nodes", [])
    names = [n.get("name", "") for n in nodes]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    ref = next((a for a in g.get("animations", []) if a["name"] == ref_name), None)
    if ref is None:
        return 0
    posed = {}
    for c in ref["channels"]:
        nd, path = c["target"].get("node"), c["target"].get("path")
        if nd is None or path not in ("translation", "rotation", "scale"):
            continue
        sp = ref["samplers"][c["sampler"]]
        vals = _accessor_floats(g, b, sp["output"])
        first = vals[1] if sp.get("interpolation") == "CUBICSPLINE" else vals[0]
        posed.setdefault(nd, dict(nodes[nd]))[path] = [float(v) for v in first]

    def local(i):
        return _node_matrix(posed.get(i, nodes[i]))

    def world(i):
        return local(i) if i not in parent else world(parent[i]) @ local(i)

    moved = set()
    for bone_name, hand_name in pairs:
        if bone_name not in names or hand_name not in names:
            continue
        bone, hand = names.index(bone_name), names.index(hand_name)
        top = hand
        while top in parent:
            top = parent[top]
        rel = np.linalg.inv(world(hand)) @ world(top) @ local(bone)
        _set_node_matrix(nodes[bone], rel)
        old = parent.get(bone)
        if old is not None:
            nodes[old]["children"] = [c for c in nodes[old]["children"] if c != bone]
        nodes[hand].setdefault("children", []).append(bone)
        parent[bone] = hand
        moved.add(bone)
    for anim in g.get("animations", []):
        anim["channels"] = [
            c for c in anim["channels"] if c["target"].get("node") not in moved
        ]
    return len(moved)


def still_nodes(g, name):
    """STILL_NODES 노드를 움직이던 동작 채널을 지워요. 지운 채널 수"""
    want = set(STILL_NODES.get((name or "").lower(), []))
    ids = {i for i, n in enumerate(g.get("nodes", [])) if n.get("name") in want}
    dropped = 0
    for anim in g.get("animations", []):
        keep = [c for c in anim["channels"] if c["target"].get("node") not in ids]
        dropped += len(anim["channels"]) - len(keep)
        anim["channels"] = keep
    return dropped


def prepare(main, attaches, out_path, name):
    """몸 + 무기를 합친 .glb 와 합친 sidecar 를 써요. 돌려줌: (경로, sidecar, 보고 줄들)"""
    g, b = read_glb(main)
    notes = [f"body\t{os.path.basename(main)}\tibmFixed={fix_ibm(g, b)}"]
    side = read_sidecar(main)
    follow = follow_bind(g, b, name)
    if follow:
        notes.append(f"follow-bind\t{name}\tgroups={follow}")
    folded = fold_in_body_anims(g, b, name)
    if folded:
        notes.append(f"in-body-weapon\t{name}\tanims={folded}")
    items = list(attaches)
    comp = companion_attach(os.path.dirname(main), name)
    if comp:
        items.append(comp)
    for item in items:
        path, mount, weapon, hand = item[:4]
        template = item[4] if len(item) > 4 else None
        extra = item[5] if len(item) > 5 else {}
        g2, b2 = read_glb(path)
        roots = g2["scenes"][g2.get("scene", 0)]["nodes"]
        if extra.get("prefix"):
            for root in roots:
                node = g2["nodes"][root]
                if "mesh" in node or "skin" in node:
                    continue
                node["name"] = extra["prefix"] + node.get("name", "part")
                if extra.get("offset"):
                    node["translation"] = list(extra["offset"])
        if is_common(path):
            for root in g2["scenes"][g2.get("scene", 0)]["nodes"]:
                node = g2["nodes"][root]
                node["name"] = COMMON_PREFIX + node.get("name", "weapon")
                if "mesh" in node or "skin" in node:
                    continue  # 스킨 메시 노드(활 · 석궁 · 쌍절곤)는 맨 위에 따로 있어요 — 그대로
                # 맨 위 물체의 위치는 프리팹을 저장한 자리(-0.09, 0.23, 0.13 · 채찍 -0.22, 0.45, 0.59)라서
                # 게임처럼 손 자리(Equip_R)에 제자리로 붙여요 (12-03 검수: 채찍이 손에서 0.8m 떠 있었음)
                for key in ("translation", "rotation", "scale", "matrix"):
                    node.pop(key, None)
                turn = WEAPON_TURN.get((name or "").lower())
                if turn:
                    rot = [float(v) for v in turn["rotation"]]
                    node["rotation"] = rot
                    grip = float(turn.get("grip", 0.0))
                    if grip:
                        # 손이 무기 X 축으로 grip 만큼 손잡이 쪽(-X)을 쥐게: 무기를 돌린 +X 쪽으로 grip 만큼 밀어요
                        mat = _node_matrix({"rotation": rot})
                        node["translation"] = [float(v) for v in mat[:3, 0] * grip]
        namer = weapon_anim_namer(
            name,
            weapon,
            hand,
            template,
            only_templates=extra.get("kind") == "companion",
        )
        w_anims = {a["name"]: a for a in g2.get("animations", [])}
        has = {
            a["name"]
            for a in g.get("animations", [])
            if _first_anim(w_anims, namer(a["name"]))[1] is not None
        }
        _, still = _first_anim(
            w_anims, namer(f"{name}_{weapon}_wait") + namer(f"{name}_Common_wait")
        )
        node_base, acc_base = len(g.get("nodes", [])), len(g.get("accessors", []))
        ok, merged = merge(g, b, g2, b2, mount, namer)
        frozen_n = 0
        if (template or extra.get("freeze")) and still is not None:
            # 무기(동료) 동작이 없는 몸 동작은 서 있기 첫 자세로 멈춰 있게 (안 그러면 쉬는 자세 그대로 — 유스티나 석궁 · 니나)
            frozen, zero = _still_pose(g, b, still, node_base, acc_base)
            for anim in g.get("animations", []):
                if _body_anim(anim["name"], name) and anim["name"] not in has:
                    _apply_still(anim, frozen, zero)
                    frozen_n += 1
        notes.append(
            f"{extra.get('kind', 'weapon')}\t{os.path.basename(path)}\tmount={mount if ok else 'none'}"
            f"\tanims={merged}\tstill={frozen_n}"
        )
        ws = read_sidecar(path)
        side["meshVisible"].update(ws["meshVisible"])
        wanim = {}
        for a in g.get("animations", []):
            wn, act = _first_anim(ws["activation"], namer(a["name"]))
            if wn:
                wanim[a["name"]] = act
        for k, v in wanim.items():
            side["activation"].setdefault(k, {}).update(v)
    # 무기를 붙인 뒤에 (니아 권총 뼈도 무기 쪽 노드라서)
    followed = hand_follow(g, b, name)
    if followed:
        notes.append(f"hand-follow\t{name}\tbones={followed}")
    stilled = still_nodes(g, name)
    if stilled:
        notes.append(f"still-nodes\t{name}\tchannels={stilled}")
    rested = add_rest_anim(g, b)
    if rested:
        notes.append(f"rest-anim\t{rested}")
    write_glb(g, b, out_path)
    return out_path, side, notes


# ---------------------------------------------------------------- 숨길 메시

LOD_RX = re.compile(r"(?i)_?lod_?(\d+)$")
LOBBY_RX = re.compile(r"(?i)(_lobby|wp_special|/weapon_[lr]/)")


# 렌더에 안 넣는 것: 승리 연출 카메라 · 이펙트 · 배경 소품 · 후처리 (12-02 펜리르 가로등 · 승리 글자판)
# 12-18: 카티야 로비의 연습 인형 (L_Katja_Target_S002/WPL_Katja_Target_S002/DummyTarget_00x, 진화1 앞모습 옆에 같이 렌더됐어요)
JUNK_RX = re.compile(r"(?i)(^|/)(fx_|e_camera|bg_)|post_?process|dummytarget|(^|/)wpl_[a-z]+_target")


# 몸 모델 안에 든 Wp_Special 이 진짜 무기인 실험체 (블레어 쌍검 · 양날검 = Wp_Special_Blair_B_L/R + Pin). 모델 이름 소문자 → 메시 끝 이름 정규식
KEEP_SPECIAL = {
    "blair": r"(?i)^wp_special_blair",
    # 버니스 등 가방에 멘 저격총(WP_Bernice_SP02_Snipe_Lobby): 게임 안에도 같은 총(SP02_Snipe_LOD1)이 서 있기 무기 동작
    # (WPA_Bernice_SP02_Snipe_LOD1_wait)과 함께 있어요 (12-04 검수). 손의 산탄총 · 독수리 · 로비 산탄총은 그대로 숨김
    "bernice": r"(?i)^wp_special_bernice_01_02$",
    # 12-18 견본 검수 (SG 21:05 "아드리아나 화염방사시 무기가안나오는등"): 게임 안 모델(Adriana_01_LOD1 · Sissela_01_LOD1)의
    # meshVisible 에 늘 켜져 있는 Wp_Special 은 진짜 장비예요 — 아드리아나 등의 화염방사기(Wp_Special_Adriana_01) · 시셀라 윌슨
    # 스킨: 아드리아나 Wp_Special_Adriana_S004_01 (= 기본 _01) · 시셀라 WP_Special_Sissela_S004 (= 기본 _01 윌슨)
    "adriana": r"(?i)^wp_special_adriana_(01|s\d{3}_01)(_lod\d*)?$",
    # 12-19: 스킨 진화 윌슨(S004 금빛 마차 등)은 전투 동작이 안 움직여 바닥에 누워 있고 그림이 그만큼 넓어져 시셀라가 작아졌어요 → 기본만
    "sissela": r"(?i)^wp_special_sissela_01(_lod\d*)?$",
    # 제니 흰 털 숄(로비 소품 이름 WP_Jenny_S000_SP02_Stole_Lobby 지만 일러스트 · 게임 모습 그대로 어깨에 걸쳐요, 전투 동작에서도 어깨에 있음)
    "jenny": r"(?i)^wp_special_jenny_002$",
}


def hidden_meshes(paths, body_root=None, name="", keep_extra=None):
    """LOD 는 같은 이름 중 가장 낮은 번호만, 로비 소품은 숨김. paths: 메시 전체 경로들. 숨길 경로 set.
    name: 모델 이름 (KEEP_SPECIAL 에 있으면 그 Wp_Special 은 보여요).
    keep_extra: 더 보여 줄 메시 끝 이름 정규식 (12-17 이안 악령: 몸 자체가 Wp_Special_Lyanh_000_01_LOD1_upper · under)"""
    keeps = [
        KEEP_SPECIAL.get((name or "").lower()),
        IN_BODY_WEAPONS.get((name or "").lower(), (None,))[0],
        keep_extra,
    ]
    # (?i) 는 맨 앞에만 둘 수 있어서 떼고 대소문자 무시로 찾아요
    # "/" 가 든 정규식은 경로 전체, 아니면 메시 끝 이름에서 찾아요 (12-18 에이든: 같은 이름 검 두 자루 중 하나)
    keep = "\x00".join(k.replace("(?i)", "") for k in keeps if k) or None
    hide = set()
    groups = {}
    for p in paths:
        last = p.split("/")[-1]
        m = LOD_RX.search(last)
        level = int(m.group(1)) if m else 0
        # 같은 모델(맨 위 이름) 안에서만 비교해요: 클로에 몸의 로비 니나(Wp_Special_Chloe_000) 때문에
        # 따로 붙인 니나(Chloe_Nina/…/Wp_Special_Chloe_000_LOD1)가 '높은 LOD' 로 숨겨졌어요 (12-03)
        base = p.split("/")[0] + "|" + LOD_RX.sub("", last)
        groups.setdefault(base, []).append((level, p))
    for items in groups.values():
        low = min(level for level, _ in items)
        hide.update(p for level, p in items if level > low)
    for p in paths:
        if body_root and not p.startswith(body_root):
            continue  # 붙인 무기는 그대로
        if "/" + COMMON_PREFIX in p:
            continue  # 손에 붙인 공용 무기 (Weapon_R 아래라도 보여요)
        if keep and any(re.search(k, p if "/" in k else p.split("/")[-1], re.IGNORECASE) for k in keep.split("\x00")):
            continue
        if LOBBY_RX.search(p) or JUNK_RX.search(p):
            hide.add(p)
    return hide
