# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""er_glb.choose_models 규칙 검사 (가짜 폴더). python3 test_er_glb.py — 12-02 91명 1차에서 실패한 경우들"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import er_glb


def mk(d, name, keys, size=100):
    with open(os.path.join(d, name), "wb") as f:
        f.write(b"x" * size)
    with open(os.path.join(d, name[:-4] + ".active.json"), "w", encoding="utf-8") as f:
        json.dump({"meshVisible": {k: True for k in keys}}, f)


CASES = [
    # 실비아: 기본 스킨 로비 모델이 S002 경로 아래에만 → 다른 스킨이라도 통째 모델
    (
        "Silvia",
        [
            (
                "Silvia_01.glb",
                [
                    "V_Silvia_S002/L_Silvia_S002/Silvia_01/Silvia_Body",
                    "L_Silvia_S002/Silvia_01/Silvia_Face",
                    "L_Silvia_S002/Silvia_01/Silvia_Hair",
                ],
                300,
            ),
            (
                "Silvia_01_LOD1.glb",
                [
                    "Silvia_S002/Silvia_01_LOD1/Silvia_01_LOD1",
                    "Silvia_S002/Silvia_01_LOD1/Eye",
                ],
                200,
            ),
            ("Silvia_Body.glb", ["Silvia_Body"], 50),
        ],
        "Silvia_01.glb",
    ),
    # 아이작: 몸이 한 덩어리(메시 1개), 로비는 부위만 → 한 덩어리 몸
    (
        "Isaac",
        [
            ("Isaac_S000_LOD1.glb", ["Isaac/Isaac_S000_LOD1/Isaac_S000_LOD1"], 300),
            (
                "Isaac_000_Body.glb",
                ["V_Isaac/L_Isaac/L_Issac_S000/Isaac_000_Body"],
                100,
            ),
            ("L_Isaac_Chair.glb", ["c"], 100),
            ("Isaac_000_Chair (1).glb", ["c"], 100),
        ],
        "Isaac_S000_LOD1.glb",
    ),
    # 데비: 기본 스킨이 번호 붙은 Debi (3)
    (
        "Debi",
        [
            (
                "Debi.glb",
                [
                    "DebiMarlene_S003/Debi/Debi_S003_Bag_LOD1",
                    "DebiMarlene_S003/Debi/Debi_S003_LOD1",
                ],
                300,
            ),
            (
                "Debi (3).glb",
                [
                    "DebiMarlene_Debi/Debi/Debi_000_LOD1",
                    "DebiMarlene_Debi/Debi/Root/Weapon_R/Wp_Special_Debi_000_LOD1",
                ],
                250,
            ),
            (
                "Debi (1).glb",
                ["DebiMarlene_Debi/Debi/Debi_S002_LOD1", "x/WP_Debi_S002"],
                260,
            ),
            ("Debi_000_Body.glb", ["DebiMarlene/Debi_000_Body"], 90),
        ],
        "Debi (3).glb",
    ),
    # 일레븐: 로비 고화질 > 게임 안 > 다른 스킨 로비
    (
        "Eleven",
        [
            (
                "Eleven_01.glb",
                [
                    "L_Eleven/Eleven_01/Eleven_000_Body",
                    "L_Eleven/Eleven_01/Face",
                    "L_Eleven/Eleven_01/Hair",
                ],
                300,
            ),
            (
                "Eleven_S000_LOD.glb",
                ["Eleven/Eleven_S000_LOD/Body", "Eleven/Eleven_S000_LOD/Eye"],
                400,
            ),
            (
                "L_Eleven_S004.glb",
                ["L_Eleven_S004/a", "L_Eleven_S004/b", "c", "d"],
                900,
            ),
        ],
        "Eleven_01.glb",
    ),
    # 재키: 같은 모델 사본 (1) 보다 원본
    (
        "Jackie",
        [
            (
                "Jackie_01.glb",
                [
                    "L_Jackie/Jackie_01/Jackie_Body",
                    "L_Jackie/Jackie_01/Jackie_Face",
                    "L_Jackie/Jackie_01/Jackie_Hair",
                ],
                300,
            ),
            (
                "Jackie_01 (1).glb",
                [
                    "L_Jackie/Jackie_01/Jackie_Body",
                    "L_Jackie/Jackie_01/Jackie_Face",
                    "L_Jackie/Jackie_01/Jackie_Hair",
                ],
                300,
            ),
            (
                "Jackie_001_LOD1.glb",
                ["Jackie/Jackie_001_LOD1/LOD1", "Jackie/Jackie_001_LOD1/Eye"],
                500,
            ),
        ],
        "Jackie_01.glb",
    ),
]

for name, files, expect in CASES:
    d = tempfile.mkdtemp()
    for f, keys, size in files:
        mk(d, f, keys, size)
    body, _ = er_glb.choose_models(d, name, "S000")
    got = os.path.basename(body) if body else None
    assert got == expect, f"{name}: {got} (expected {expect})"
print("er_glb 몸 고르기 검사 통과")


# ---------------------------------------------------------------- 무기 찾기 (12-03 검수)


def touch(d, name):
    with open(os.path.join(d, name), "wb") as f:
        f.write(b"x")


# 티아: _LOD 끝에 번호가 없어도 전용 무기
d = tempfile.mkdtemp()
mk(d, "Tia_S000.glb", ["V_Tia/L_Tia/Tia_Body", "V_Tia/L_Tia/Tia_Face"], 500)
touch(d, "WP_Tia_S000_R_Bat_LOD.glb")
_, att = er_glb.choose_models(d, "Tia", "S000")
assert [(os.path.basename(a[0]), a[1]) for a in att] == [
    ("WP_Tia_S000_R_Bat_LOD.glb", "Weapon_R")
], att

# 나딘: 화살(WP_Nadine_S000_R_Arrow)은 무기가 아니에요 → 다음 차례(공용 석궁)로
d = tempfile.mkdtemp()
mk(d, "Nadine_01.glb", ["L_Nadine/Nadine_01/Nadine_Body"], 500)
touch(d, "WP_Nadine_S000_R_Arrow.glb")
_, att = er_glb.choose_models(d, "Nadine", "S000")
assert att == [], att
assert er_glb.dedicated_attaches(d, "Nadine", "S000", "CrossBow") == []

# 전용 무기 폴더: 대소문자 무시 · 무기가 정해지면 그 무기만 (카밀로 레이피어 ↔ 쌍검) · 사본보다 원본
ded = tempfile.mkdtemp()
for f in (
    "WP_Camilo_S000_L_DualSword_LOD.glb",
    "WP_Camilo_S000_R_DualSword_LOD.glb",
    "WP_Camilo_S000_R_Rapier (1).glb",
    "WP_Camilo_S000_R_Rapier.glb",
    "WP_Fiora_S000_R_Rapier.glb",
):
    touch(ded, f)
got = [
    (os.path.basename(a[0]), a[1])
    for a in er_glb.dedicated_attaches(ded, "camilo", "S000", "Rapier")
]
assert got == [("WP_Camilo_S000_R_Rapier.glb", "Weapon_R")], got
got = [
    (os.path.basename(a[0]), a[1])
    for a in er_glb.dedicated_attaches(ded, "Camilo", "S000", "Dual")
]
assert got == [], got  # 동작 무기 마디(Dual)와 파일 무기(DualSword)가 다르면 안 붙여요
got = [a[1] for a in er_glb.dedicated_attaches(ded, "Camilo", "S000", None)]
assert got == ["Weapon_L", "Weapon_R"], got
assert er_glb.dedicated_attaches(ded, "Aya", "S000", "Snipe") == []

# 이름 규칙이 다른 전용 무기 (알렉스: 모습마다 · 왼손 권총, 버니스: 무기 동작 틀)
touch(ded, "WP_Pistol_Alex_01_LOD1.glb")
touch(ded, "WP_TwoHandSword_Alex_01_LOD1.glb")
got = [
    (os.path.basename(a[0]), a[1], a[2])
    for a in er_glb.extra_attaches([d, ded], "Alex", "Pistol")
]
assert got == [("WP_Pistol_Alex_01_LOD1.glb", "Weapon_L", "Pistol")], got
got = [a[2] for a in er_glb.extra_attaches([d, ded], "Alex", "TwoHandSword")]
assert got == ["TwoHandSword"], got
assert er_glb.extra_attaches([d, ded], "Alex", "Tonfa") == []  # 전용 톤파 없음 → 공용
touch(ded, "WP_SnipeRifle_Bernice_LOD1 (1).glb")
got = er_glb.extra_attaches([ded], "Bernice", "Snipe")
assert (
    os.path.basename(got[0][0]) == "WP_SnipeRifle_Bernice_LOD1 (1).glb" and got[0][4]
), got

# 무기 동작 이름 후보: WPA_ 규칙 → 같은 이름 → 틀
namer = er_glb.weapon_anim_namer(
    "Bernice", "Snipe", "R", "WPA_SnipeRifle_Bernice_LOD1_{rest}"
)
assert namer("Bernice_Snipe_wait") == [
    "WPA_Bernice_R_Snipe_wait",
    "Bernice_Snipe_wait",
    "WPA_Bernice_Snipe_wait",
    "WPA_SnipeRifle_Bernice_LOD1_wait",
], namer("Bernice_Snipe_wait")
# 히스이 칼: WPA_ + 몸 동작 이름, 유스티나 석궁: {weapon} 틀 + 대소문자 무시
assert "WPA_Hisui_2Hand_Sword01_atk01" in er_glb.weapon_anim_namer(
    "Hisui", "Sword01", "R"
)("Hisui_2Hand_Sword01_atk01")
jn = er_glb.weapon_anim_namer(
    "Justyna", "CrossBow", "Root", ["WPA_Justyna_SP02_{weapon}_{rest}"]
)
assert jn("Justyna_CrossBow_wait")[-1] == "WPA_Justyna_SP02_CrossBow_wait"
assert jn("Justyna_Common_death")[-1] == "WPA_Justyna_SP02_Common_death"
assert er_glb._first_anim(
    {"WPA_Justyna_SP02_Crossbow_wait": 7}, jn("Justyna_CrossBow_wait")
) == (
    "WPA_Justyna_SP02_Crossbow_wait",
    7,
)
assert (
    er_glb.weapon_anim_namer("Tia", "Bat", "R")("Tia_Common_death")[0]
    == "WPA_Tia_R_Bat_Common_death"
)
assert er_glb._first_anim(
    {"Tia_Bat_wait": 1}, ["WPA_Tia_R_Bat_wait", "Tia_Bat_wait"]
) == ("Tia_Bat_wait", 1)

# 몸 안에 든 무기: 레녹스 채찍 · 로지 쌍권총은 보이고, 다른 Weapon_ 아래 로비 소품은 숨김
paths = [
    "V_Lenox/L_Lenox/Lenox_01/Lenox_Body",
    "V_Lenox/L_Lenox/Lenox_01/Root/Bip001/Bip001 L Hand/Weapon_L/Wp_Whip_Lenox_L_01/Lenox_Weapon_01",
    "V_Lenox/L_Lenox/Lenox_01/Root/Bip001/Bip001 R Hand/Weapon_R/Weapon_Fishingrod_Lenox/Rod",
]
hide = er_glb.hidden_meshes(paths, "V_Lenox/", "Lenox")
assert hide == {paths[2]}, hide
hide = er_glb.hidden_meshes(paths, "V_Lenox/", "Aya")
assert hide == {paths[1], paths[2]}, hide
blair = ["V_Blair/Blair/Root/Weapon_R/Wp_Special_Blair_B_R"]
assert er_glb.hidden_meshes(blair, "V_Blair/", "Blair") == set()
assert er_glb.in_body_weapon("Justyna") and not er_glb.in_body_weapon("Aya")


# 몸 안 무기 동작 합치기: 몸 동작에 같은 이름 무기 동작 채널을 붙이고, 무기 동작이 없는 동작은 서 있기 첫 자세로
def fake_glb(clips):
    import numpy as np

    g = {
        "nodes": [{"name": "Bip001"}, {"name": "rope_01"}],
        "accessors": [],
        "bufferViews": [],
        "animations": [],
    }
    b = bytearray()
    for name, chans in clips:
        a = {"name": name, "samplers": [], "channels": []}
        for node, times, values in chans:
            ti = er_glb._add_accessor(
                g, b, np.array(times, dtype=np.float32).reshape(-1, 1), "SCALAR"
            )
            vi = er_glb._add_accessor(g, b, np.array(values, dtype=np.float32), "VEC3")
            a["samplers"].append({"input": ti, "output": vi, "interpolation": "LINEAR"})
            a["channels"].append(
                {
                    "sampler": len(a["samplers"]) - 1,
                    "target": {"node": node, "path": "translation"},
                }
            )
        g["animations"].append(a)
    return g, b


g, b = fake_glb(
    [
        ("Lenox_Whip_wait", [(0, [0, 1], [[0, 0, 0], [1, 0, 0]])]),
        ("Lenox_Whip_atk01", [(0, [0, 1], [[0, 0, 0], [2, 0, 0]])]),
        ("Lenox_Common_death", [(0, [0, 2], [[0, 0, 0], [3, 0, 0]])]),
        (
            "WPA_Lenox_SP01_Whip_wait",
            [(1, [0, 1], [[5, 6, 7], [8, 9, 10]]), (0, [0, 1], [[9, 9, 9], [9, 9, 9]])],
        ),
        ("WPA_Lenox_SP01_atk01", [(1, [0, 1], [[1, 1, 1], [2, 2, 2]])]),
    ]
)
assert er_glb.fold_in_body_anims(g, b, "Lenox") == 3
by = {a["name"]: a for a in g["animations"]}
tg = lambda n: [(c["target"]["node"]) for c in by[n]["channels"]]
assert tg("Lenox_Whip_wait") == [0, 1], tg(
    "Lenox_Whip_wait"
)  # 몸 뼈(0) 채널은 몸 동작 것 그대로
assert tg("Lenox_Whip_atk01") == [
    0,
    1,
]  # WPA_Lenox_SP01_Whip_atk01 이 없으면 WPA_Lenox_SP01_atk01
death = by["Lenox_Common_death"]
assert tg("Lenox_Common_death") == [0, 1]
sp = death["samplers"][death["channels"][1]["sampler"]]
assert sp["interpolation"] == "STEP"
assert er_glb._accessor_floats(g, b, sp["output"]).tolist() == [
    [5.0, 6.0, 7.0]
]  # 서 있기 첫 자세
assert er_glb._accessor_floats(g, b, sp["input"]).tolist() == [[0.0]]
assert er_glb.fold_in_body_anims(g, b, "Aya") == 0
print("er_glb 무기 찾기 검사 통과")

# 동료(니나) 동작 이름: 틀만 — Chloe_Shriken_atk01 → Nina_Common_atk01
cn = er_glb.weapon_anim_namer(
    "Chloe", "Common", "Root", ["Nina_Common_{rest}"], only_templates=True
)
assert (
    cn("Chloe_Shriken_atk01") == ["Nina_Common_atk01"] and cn("Nina_Common_wait") == []
)
# 몸 노드에 붙는 전용 무기 ("@Weapon_Special_2")
ded2 = tempfile.mkdtemp()
touch(ded2, "WP_Justyna_S000_SP02_Crossbow.glb")
got = er_glb.extra_attaches([ded2], "Justyna", "CrossBow")
assert [(os.path.basename(a[0]), a[1], a[3]) for a in got] == [
    ("WP_Justyna_S000_SP02_Crossbow.glb", "Weapon_Special_2", "Weapon_Special_2")
], got
print("er_glb 동료 · 몸 노드 무기 검사 통과")

# LOD 는 같은 모델 안에서만: 클로에 몸의 로비 니나(LOD 0)가 붙인 니나(LOD1)를 숨기면 안 돼요
paths = [
    "L_Chloe/Chloe_S000/Wp_Special_Chloe_000",
    "Chloe_Nina/Chloe_Nina_S000_LOD1/Wp_Special_Chloe_000_LOD1",
    "L_Chloe/Chloe_S000/Chloe_Body_LOD0",
    "L_Chloe/Chloe_S000/Chloe_Body_LOD1",
]
hide = er_glb.hidden_meshes(paths, "L_Chloe/", "Chloe")
assert paths[1] not in hide and paths[3] in hide and paths[0] in hide, hide
print("er_glb LOD 모델별 검사 통과")

# 시우카이 삿갓: 동작 채널을 지워서 머리 위 쉬는 자리에 그대로 (12-03)
g = {
    "nodes": [{"name": "Bip001 Head"}, {"name": "Xiukai_Satgat"}],
    "animations": [
        {
            "name": "Xiukai_Spear_wait",
            "channels": [
                {"sampler": 0, "target": {"node": 0, "path": "rotation"}},
                {"sampler": 1, "target": {"node": 1, "path": "translation"}},
            ],
        }
    ],
}
assert er_glb.still_nodes(g, "Aya") == 0 and len(g["animations"][0]["channels"]) == 2
assert er_glb.still_nodes(g, "Xiukai") == 1
assert [c["target"]["node"] for c in g["animations"][0]["channels"]] == [0]
print("er_glb 움직이지 않는 노드 검사 통과")

# 12-04 검수: 니아 권총 뿌리 뼈를 서 있기에서 잰 손 기준 자리로 손 아래에 옮기고 채널은 지워요
import numpy as np

g = {
    "nodes": [
        {"name": "L_Niah", "children": [1, 3]},
        {"name": "Hand", "translation": [0.2, 0.9, 0.1], "children": [2]},
        {"name": "Weapon_L", "children": [4]},
        {"name": "Other"},
        {
            "name": "WP_Niah_S000_L_Pistol",
            "rotation": [-0.7071, 0, 0, 0.7071],
            "children": [5],
        },
        {"name": "Pistol_L_Root"},
    ],
    "scenes": [{"nodes": [0]}],
    "accessors": [],
    "bufferViews": [],
    "animations": [],
}
b = bytearray()
ti = er_glb._add_accessor(g, b, np.zeros((1, 1), dtype=np.float32), "SCALAR")
vi = er_glb._add_accessor(g, b, np.array([[0.25, 0.85, 0.1]], dtype=np.float32), "VEC3")
g["animations"].append(
    {
        "name": "Niah_Common_Wait",
        "samplers": [{"input": ti, "output": vi, "interpolation": "LINEAR"}],
        "channels": [{"sampler": 0, "target": {"node": 5, "path": "translation"}}],
    }
)
er_glb.HAND_FOLLOW["test"] = ("Niah_Common_Wait", [("Pistol_L_Root", "Weapon_L")])
assert er_glb.hand_follow(g, b, "Test") == 1
del er_glb.HAND_FOLLOW["test"]
assert 5 in g["nodes"][2]["children"] and 5 not in g["nodes"][4]["children"]
assert g["animations"][0]["channels"] == []
t = g["nodes"][5]["translation"]
assert abs(t[0] - 0.05) < 1e-6 and abs(t[1] + 0.05) < 1e-6 and abs(t[2]) < 1e-6, t
assert "niah" in er_glb.HAND_FOLLOW

# 쉬는 값 동작 __rest__: 어느 동작에서든 움직이는 노드 · 속성마다 노드 TRS 한 키 (헤이즈 총 가방)
g = {
    "nodes": [
        {"name": "Bip001"},
        {"name": "Weapon_Special_2", "translation": [1.0, 2.0, 3.0]},
        {"name": "Guncase", "rotation": [0.0, 0.0, 0.7071, 0.7071]},
    ],
    "accessors": [],
    "bufferViews": [],
    "animations": [],
}
b = bytearray()
for name, node, path in (
    ("Haze_Gun_wait", 0, "rotation"),
    ("Victory", 1, "translation"),
    ("Victory2", 2, "rotation"),
):
    ti = er_glb._add_accessor(g, b, np.zeros((1, 1), dtype=np.float32), "SCALAR")
    vi = er_glb._add_accessor(
        g,
        b,
        np.zeros((1, 4 if path == "rotation" else 3), dtype=np.float32),
        "VEC4" if path == "rotation" else "VEC3",
    )
    g["animations"].append(
        {
            "name": name,
            "samplers": [{"input": ti, "output": vi, "interpolation": "LINEAR"}],
            "channels": [{"sampler": 0, "target": {"node": node, "path": path}}],
        }
    )
assert er_glb.add_rest_anim(g, b) == 3
rest = g["animations"][-1]
assert rest["name"] == er_glb.REST_ANIM
vals = {
    (c["target"]["node"], c["target"]["path"]): er_glb._accessor_floats(
        g, b, rest["samplers"][c["sampler"]]["output"]
    )[0].tolist()
    for c in rest["channels"]
}
assert vals[(1, "translation")] == [1.0, 2.0, 3.0], vals
assert abs(vals[(2, "rotation")][3] - 0.7071) < 1e-4 and vals[(0, "rotation")] == [
    0,
    0,
    0,
    1,
], vals
assert er_glb.add_rest_anim(g, b) == 0  # 두 번은 안 더해요

# 르노어 바이올린 · 에스텔 방패와 도끼 · 수아 망치(게임 안 모델)는 몸 안 무기, 버니스 등 저격총은 보여요
paths = [
    "L_Lenore/L_Lenore/Wp_Special_Lenore_000",
    "L_Estelle/Estelle_S000/Wp_Special_Estelle_000",
    "L_Estelle/Estelle_S000/Wp_Special_Estelle_000_01",
]
assert not er_glb.hidden_meshes(paths[:1], "L_Lenore/", "Lenore")
assert not er_glb.hidden_meshes(paths[1:], "L_Estelle/", "Estelle")
assert er_glb.hidden_meshes(paths[1:], "L_Estelle/", "Aya") == set(paths[1:])
assert er_glb.in_body_keep("Lenore") and er_glb.in_body_keep("Aya") is None
bern = [
    "V_Bernice/L_Bernice/Bernice_01/Root/Bip001/Bag/Weapon_Special_1/WP_Bernice_SP02_Snipe_Lobby/x/Wp_Special_Bernice_01_02",
    "V_Bernice/L_Bernice/Bernice_01/Eagle/WP_Bernice_SP03_Eagle_Lobby/x/Wp_Special_Bernice_01_03",
]
assert er_glb.hidden_meshes(bern, "V_Bernice/", "Bernice") == {bern[1]}
print("er_glb 12-04 검수 규칙 검사 통과")

# 매그너스 · 수아 공용 망치 돌리기 (미르카는 그대로) · 손잡이 쪽을 쥐게 밀기(grip)
assert er_glb.WEAPON_TURN["sua"]["rotation"] == (0.0, 1.0, 0.0, 0.0)
assert "mirka" not in er_glb.WEAPON_TURN
m = er_glb._node_matrix({"rotation": [0.0, 0.0, 0.7071068, 0.7071068]})
assert abs(m[1, 0] - 1.0) < 1e-6  # Z 90° 면 무기 X 가 Y 로 → grip 만큼 Y 로 밀어요
print("er_glb 공용 무기 돌리기 검사 통과")


# ---------------------------------------------------------------- 스킨 진화 렌더 (12-10)
# 재키 S003 · S005 를 한 폴더에 꺼내요: 다른 스킨 몸은 다음 후보에도 없고, 무기는 정한 무기 것만
d = tempfile.mkdtemp()
mk(d, "Jackie_S003.glb", ["Jackie_S003/Jackie_S003_Body", "Jackie_S003/Jackie_S003_Face"], 400)
mk(d, "L_Jackie_S005.glb", ["L_Jackie_S005/Jackie_S005_Body", "L_Jackie_S005/Jackie_S005_Hair"], 900)
mk(d, "Jackie_S005.glb", ["Jackie_S005/Jackie_S005_Body", "Jackie_S005/Jackie_S005_Face"], 500)
for f in (
    "WP_Jackie_S005_L_Axe.glb",
    "WP_Jackie_S005_L_DualSword.glb",
    "WP_Jackie_S005_R_DualSword.glb",
    "WP_Jackie_S005_R_OneHandSword.glb",
):
    touch(d, f)
others = []
body, att = er_glb.choose_models(d, "Jackie", "S003", others, "Axe")
assert os.path.basename(body) == "Jackie_S003.glb", body
assert others == [] and att == [], (others, att)
others = []
body, att = er_glb.choose_models(d, "Jackie", "S005", others, "Axe")
assert os.path.basename(body) == "L_Jackie_S005.glb", body
assert [os.path.basename(o) for o in others] == ["Jackie_S005.glb"], others
assert [(os.path.basename(a[0]), a[1]) for a in att] == [("WP_Jackie_S005_L_Axe.glb", "Weapon_L")], att
_, att = er_glb.choose_models(d, "Jackie", "S005", None, "DualSword")
assert [os.path.basename(a[0]) for a in att] == ["WP_Jackie_S005_L_DualSword.glb", "WP_Jackie_S005_R_DualSword.glb"], att
# 정한 무기 것이 없으면 예전처럼 손마다 하나
_, att = er_glb.choose_models(d, "Jackie", "S005", None, "Bow")
assert len(att) == 2, att
# 그 스킨 몸이 없으면 몸 없음 (요한 S003: 다른 스킨으로 그리지 않아요)
body, _ = er_glb.choose_models(d, "Jackie", "S004", [], "Axe")
assert body is None, body
# 12-19 니키 S005: 로비 통째(L_Nicky_S005)는 동작이 안 붙어요 → 다음 후보는 그 스킨 한 덩어리(게임 안 Nicky_S005_LOD1),
# 다른 스킨 통째(V_Nicky_S006) · 부위(Nicky_S005_Body)는 후보가 아니에요
d = tempfile.mkdtemp()
mk(d, "L_Nicky_S005.glb", ["L_Nicky_S005/Nicky_S005_Body", "L_Nicky_S005/Nicky_S005_Face"], 900)
mk(d, "Nicky_S005.glb", ["Nicky_S005/Nicky_S005/Nicky_S005_LOD1"], 700)
mk(d, "Nicky_S005_Body.glb", ["V_Nicky_S005/Nicky_S005_Body"], 300)
mk(d, "V_Nicky_S006.glb", ["V_Nicky_S006/Nicky_S006_Body", "V_Nicky_S006/Nicky_S006_Face"], 1200)
others = []
body, _ = er_glb.choose_models(d, "Nicky", "S005", others)
assert os.path.basename(body) == "L_Nicky_S005.glb", body
assert [os.path.basename(o) for o in others] == ["Nicky_S005.glb"], others
# 하트 S007: 그 스킨 몸이 없으면 S004 몸으로 그리지 않아요
d = tempfile.mkdtemp()
mk(d, "L_Hart_S004.glb", ["L_Hart_S004/Hart_S004_Body", "L_Hart_S004/Hart_S004_Face"], 900)
body, _ = er_glb.choose_models(d, "Hart", "S007", [])
assert body is None, body
print("er_glb 스킨 진화 고르기 검사 통과")


# ---------------------------------------------------------------- 스킬 무기 (12-10 아이작 톤파 · 슈린 레이피어)
d = tempfile.mkdtemp()
for f in ("WP_Isaac_S000_SP01_Tonfa_R_LOD1.glb", "WP_Isaac_S000_SP02_Tonfa_L_LOD1.glb", "WP_Isaac_S001_SP01_Tonfa_R.glb"):
    touch(d, f)
att = er_glb.extra_attaches([d], "Isaac", "")
assert [(os.path.basename(a[0]), a[1]) for a in att] == [
    ("WP_Isaac_S000_SP01_Tonfa_R_LOD1.glb", "Weapon_R"),
    ("WP_Isaac_S000_SP02_Tonfa_L_LOD1.glb", "Weapon_L"),
], att
# 스킨 진화: 그 스킨 무기가 있으면 그것, 없으면 기본 무기
att = er_glb.extra_attaches([d], "Isaac", "", "S001")
assert [os.path.basename(a[0]) for a in att] == ["WP_Isaac_S001_SP01_Tonfa_R.glb", "WP_Isaac_S000_SP02_Tonfa_L_LOD1.glb"], att
print("er_glb 스킬 무기 검사 통과")


# ---------------------------------------------------------------- 무기 모델은 몸 후보가 아니에요 (12-10 하트 S007)
d = tempfile.mkdtemp()
mk(d, "Weapon_Special_Hart_S007_02.glb", ["Weapon_Special_Hart_S007_02/WP_Special_Hart_02_root/Guitar", "Weapon_Special_Hart_S007_02/Point007/FX"], 900)
body, _ = er_glb.choose_models(d, "Hart", "S007")
assert body is None, body
print("er_glb 무기 모델 몸 후보 아님 검사 통과")


# ---------------------------------------------------------------- 몸 이름으로 고르기 (12-17 이안 변신 모습 Lyanh_Ghost)
d = tempfile.mkdtemp()
mk(d, "L_Lyanh_Human.glb", ["L_Lyanh_Human/Lyanh_Body", "L_Lyanh_Human/Lyanh_Face", "L_Lyanh_Human/Lyanh_Hair"], 900)
mk(d, "L_Lyanh_Ghost.glb", ["L_Lyanh_Ghost/Ghost_Body", "L_Lyanh_Ghost/Ghost_Face"], 300)
mk(d, "Lyanh_Ghost.glb", ["Lyanh_Ghost/Ghost_Body", "Lyanh_Ghost/Ghost_Face"], 500)
body, _ = er_glb.choose_models(d, "Lyanh", "S000")
assert os.path.basename(body) == "L_Lyanh_Human.glb", body
others = []
body, _ = er_glb.choose_models(d, "Lyanh", "S000", others, None, "Ghost")
assert "Ghost" in os.path.basename(body) and all("Ghost" in os.path.basename(o) for o in others), (body, others)
print("er_glb 몸 이름 고르기 검사 통과")
