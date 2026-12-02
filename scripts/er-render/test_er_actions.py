# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""er_actions.pick_actions 규칙 검사: python3 -I -B scripts/er-render/test_er_actions.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from er_actions import pick_actions


def check(names, want):
    got = dict(pick_actions(names, "auto"))
    for slot, name in want.items():
        assert got.get(slot) == name, f"{slot}: {got.get(slot)} != {name}  ({got})"


# 흔한 모양: 실험체 이름 + 동작
check(
    [
        "Eleven_Idle",
        "Eleven_Idle_Lobby",
        "Eleven_Attack01",
        "Eleven_Attack02",
        "Eleven_Skill01",
        "Eleven_Skill02",
        "Eleven_Skill03",
        "Eleven_Skill04",
        "Eleven_Skill04_End",
        "Eleven_Die",
        "Eleven_Run",
    ],
    {
        "idle": "Eleven_Idle",
        "attack": "Eleven_Attack01",
        "q": "Eleven_Skill01",
        "w": "Eleven_Skill02",
        "e": "Eleven_Skill03",
        "r": "Eleven_Skill04",
        "death": "Eleven_Die",
    },
)
# 글자로 Q W E R 을 쓰는 모양
check(
    [
        "Hammer_Wait",
        "Hammer_NormalAttack",
        "Hammer_Skill_Q",
        "Hammer_Skill_W",
        "Hammer_Skill_E",
        "Hammer_Skill_R",
        "Hammer_Death",
    ],
    {
        "idle": "Hammer_Wait",
        "attack": "Hammer_NormalAttack",
        "q": "Hammer_Skill_Q",
        "r": "Hammer_Skill_R",
        "death": "Hammer_Death",
    },
)
# 로비 · 감정 표현 동작은 같은 이름이 있으면 피해요
check(
    ["Lobby_Idle", "Idle_02", "Emotion_Attack", "Attack"],
    {"idle": "Idle_02", "attack": "Attack"},
)
# 이터널 리턴 진짜 이름 (12-02 일레븐): 무기별 동작을 공통보다, _1 사본 · 로비 · 탈출보다 원본을
check(
    [
        "Eleven_Common_Wait",
        "Eleven_Hammer_Wait",
        "Eleven_Hammer_Wait_1",
        "Eleven_S000_Escape_idle",
        "Eleven_Lobby_Idle",
        "Eleven_Hammer_Atk01",
        "Eleven_Hammer_Atk01_1",
        "Eleven_Hammer_Skill_1",
        "Eleven_Common_Skill01_Charge_Atk01",
        "Eleven_Hammer_Skill01_Charge_Atk01",
        "Eleven_Hammer_Skill01_Ready",
        "Eleven_Hammer_Skill02_Charge_Atk01",
        "Eleven_Hammer_Skill03",
        "Eleven_Hammer_Skill03_Ready",
        "Eleven_Hammer_Skill04",
        "Eleven_Common_Death",
        "Eleven_Common_Down_Dead",
    ],
    {
        "idle": "Eleven_Hammer_Wait",
        "attack": "Eleven_Hammer_Atk01",
        "q": "Eleven_Hammer_Skill01_Charge_Atk01",
        "w": "Eleven_Hammer_Skill02_Charge_Atk01",
        "e": "Eleven_Hammer_Skill03",
        "r": "Eleven_Hammer_Skill04",
        "death": "Eleven_Common_Death",
    },
)
# 무기가 여럿: 한 무기로 맞춰요 (12-02 names.tsv 의 진짜 이름 일부)
aya = [
    "Aya_BareHands_atk01",
    "Aya_BareHands_skill01",
    "Aya_Common_death",
    "Aya_Common_wait",
    "Aya_Gun_atk01",
    "Aya_Gun_skill01",
    "Aya_Gun_skill02",
    "Aya_Gun_skill03",
    "Aya_Gun_skill04",
    "Aya_Gun_wait",
    "Aya_Pistol_Wait",
    "Aya_Pistol_atk01",
    "Aya_Pistol_skill01",
    "Aya_Pistol_skill02_shot",
    "Aya_Pistol_skill03",
    "Aya_Pistol_skill04",
    "Aya_Common_Skill04_Start",
]
check(
    aya,
    {
        "idle": "Aya_Gun_wait",
        "attack": "Aya_Gun_atk01",
        "q": "Aya_Gun_skill01",
        "w": "Aya_Gun_skill02",
        "e": "Aya_Gun_skill03",
        "r": "Aya_Gun_skill04",
        "death": "Aya_Common_death",
    },
)
got = dict(pick_actions(aya, "auto", prefer="Pistol"))
assert got["idle"] == "Aya_Pistol_Wait" and got["w"] == "Aya_Pistol_skill02_shot", got
emma = [
    "Emma_Arcana_atk01",
    "Emma_Arcana_wait",
    "Emma_Common_death",
    "Emma_Common_skill01",
    "Emma_Common_skill02",
    "Emma_Common_skill03",
    "Emma_Common_skill04",
    "Emma_Common_wait",
    "Emma_Shriken_atk01",
    "Emma_Shriken_death",
]
check(
    emma,
    {
        "idle": "Emma_Arcana_wait",
        "attack": "Emma_Arcana_atk01",
        "q": "Emma_Common_skill01",
        "r": "Emma_Common_skill04",
        "death": "Emma_Common_death",
    },
)
katja = [
    "Katja_Snipe_wait",
    "Katja_Snipe_atk01",
    "Katja_Snipe_skill01",
    "Katja_Common_death",
]
got = dict(pick_actions(katja, "auto", prefer="SniperRifle"))
assert got["idle"] == "Katja_Snipe_wait", got

# 재키 R 은 시작 · 끝 조각만: 시작을 골라요
jackie = [
    "Jackie_Axe_wait",
    "Jackie_Axe_atk01",
    "Jackie_Axe_skill01",
    "Jackie_Common_skill04_end",
    "Jackie_Common_skill04_start",
    "Jackie_Common_death",
]
check(
    jackie,
    {
        "idle": "Jackie_Axe_wait",
        "r": "Jackie_Common_skill04_start",
        "death": "Jackie_Common_death",
    },
)

# SG 가 정한 무기 (12-02 11:17): 아야 저격총
got = dict(
    pick_actions(
        aya
        + [
            "Aya_Snipe_wait",
            "Aya_Snipe_atk01",
            "Aya_Snipe_skill01",
            "Aya_Snipe_skill03",
        ],
        "auto",
        weapon="Snipe",
    )
)
assert (
    got["idle"] == "Aya_Snipe_wait"
    and got["attack"] == "Aya_Snipe_atk01"
    and got["q"] == "Aya_Snipe_skill01"
), got
# 저절로: 무기 이름(Arcana · Whip · Pistol)을 L · SP01 · Bike 보다 먼저
johann = [
    f"Johann_{w}_{s}"
    for w in ("Arcana", "L", "R")
    for s in ("wait", "atk01", "skill01", "skill02", "skill03")
]
assert dict(pick_actions(johann, "auto"))["idle"] == "Johann_Arcana_wait"
lenox = [
    f"Lenox_{w}_{s}"
    for w in ("SP01", "Whip")
    for s in ("wait", "atk01", "skill01", "skill02", "skill03", "skill04")
]
assert dict(pick_actions(lenox, "auto"))["idle"] == "Lenox_Whip_wait"
silvia = [
    "Silvia_Bike_wait",
    "Silvia_Bike_skill01",
    "Silvia_Pistol_wait",
    "Silvia_Pistol_atk01",
    "Silvia_Pistol_skill01",
    "Silvia_Pistol_skill02",
    "Silvia_Common_death",
]
assert dict(pick_actions(silvia, "auto"))["idle"] == "Silvia_Pistol_wait"

# 서 있기는 딱 <실험체>_<무기>_Wait, 없으면 <실험체>_Common_Wait (스킬 중 대기 X)
yuki = [
    "Yuki_2Hand_skill02_upper_wait",
    "Yuki_Common_wait",
    "Yuki_2Hand_atk01",
    "Yuki_2Hand_skill01",
    "Yuki_Dual_wait",
    "Yuki_Dual_atk01",
]
assert dict(pick_actions(yuki, "auto", weapon="2Hand"))["idle"] == "Yuki_Common_wait"

# 무기 동작(WPA_)은 몸 동작으로 안 골라요 · 바뀐 모습보다 기본 모습
hisui = [
    "WPA_Hisui_2Hand_Sword03_Ult_Wait",
    "Hisui_2Hand_Sword03_wait",
    "Hisui_2Hand_Sword03_atk01",
    "Hisui_Common_death",
]
assert dict(pick_actions(hisui, "auto"))["idle"] == "Hisui_2Hand_Sword03_wait"
lyanh = [
    "Lyanh_Ghost_OneHandSword_wait",
    "Lyanh_Human_OneHandSword_wait",
    "Lyanh_Human_OneHandSword_atk01",
]
assert dict(pick_actions(lyanh, "auto"))["idle"] == "Lyanh_Human_OneHandSword_wait"

# all · 정규식
assert pick_actions(["a", "b"], "all") == [("a", "a"), ("b", "b")]
assert pick_actions(["Run", "Idle"], "id") == [("Idle", "Idle")]
print("er_actions 규칙 검사 통과")
