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
        # 12-10: 나뉜 동작은 조각을 이어요 (render_er.action_segments)
        "r": "Jackie_Common_skill04_start+Jackie_Common_skill04_end",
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


# 12-02 저녁: 스킬 이름 모양 · 빈 자리 채우기
def base(who, weapon):
    return [f"{who}_{weapon}_wait", f"{who}_{weapon}_atk01", f"{who}_Common_death"]


# 마이 W: Skill_02 (밑줄), 데비 W: Skill02A
check(
    base("Mai", "Whip")
    + ["Mai_Whip_Skill01", "Mai_Whip_Skill_02", "Mai_Whip_Skill_02_end_run"],
    {"q": "Mai_Whip_Skill01", "w": "Mai_Whip_Skill_02"},
)
check(
    base("Debi", "TwoHandSword")
    + [
        "Debi_TwoHandSword_Skill02A",
        "Debi_TwoHandSword_Skill02B",
        "Debi_TwoHandSword_Skill04A",
    ],
    {"w": "Debi_TwoHandSword_Skill02A", "r": "Debi_TwoHandSword_Skill04A"},
)
# 블렌더 사본 Skill_1 · Skill_2 를 Q · W 로 고르지 않아요 (아디나)
adina = base("Adina", "Arcana") + [
    "Adina_Arcana_Skill",
    "Adina_Arcana_Skill_1",
    "Adina_Arcana_Skill01",
    "Adina_Arcana_Skill02",
    "Adina_Arcana_Skill03",
]
check(
    adina,
    {
        "q": "Adina_Arcana_Skill01",
        "w": "Adina_Arcana_Skill02",
        "e": "Adina_Arcana_Skill03",
        "r": "Adina_Arcana_Skill",
    },
)
# 이름으로 못 찾은 자리는 무기 스킬 (현우 W, 에키온 waeponskill, 셀린 weapon_skill)
check(
    base("Hyunwoo", "Glove")
    + [
        "Hyunwoo_Glove_skill01",
        "Hyunwoo_Glove_skill03_start",
        "Hyunwoo_Glove_Weaponskill",
    ],
    {"w": "Hyunwoo_Glove_Weaponskill"},
)
echion = base("Echion", "Vfarms") + [
    "Echion_Vfarms_skill01_01",
    "Echion_Vfarms_skill03",
    "Echion_Vfarms_skill04_01",
    "Echion_Vfarms_skill04_atk01",
    "Echion_Vfarms_waeponskill_01",
]
# 무기 자리에 skill04 가 오는 이름(skill04_atk01)이 있어도 무기는 Vfarms
check(echion, {"attack": "Echion_Vfarms_atk01", "w": "Echion_Vfarms_waeponskill_01"})
check(
    base("Celine", "Throw")
    + [
        "Celine_Throw_skill01",
        "Celine_Throw_skill02",
        "Celine_Throw_skill03_shot",
        "Celine_Throw_weapon_skill",
    ],
    {"r": "Celine_Throw_weapon_skill"},
)
# 고른 무기의 사본(_1)이 다른 무기 것보다 먼저 (카밀로), 다른 무기 것이 스킨 전용 WPA_ 보다 먼저 (리오)
check(
    base("Camilo", "Rapier")
    + ["Camilo_Rapier_skill04_1", "Camilo_DualSword_Skill04_Wait"],
    {"r": "Camilo_Rapier_skill04_1"},
)
check(
    base("Rio", "Bow_rong") + ["Rio_Bow_skill04", "WPA_Rio_SP02_Bow_rong_skill04"],
    {"r": "Rio_Bow_skill04"},
)

# 히스이: <실험체>_<무기>_<모습>_wait 가 스킬 중 대기(…_skill01_E_wait)보다 먼저 (12-04 SG "히스이 서있는자세가 저런건가?")
hisui = [
    "Hisui_2Hand_Sword03_skill01_E_wait",
    "Hisui_2Hand_Sword03_skill02_1_C_default_wait",
    "Hisui_2Hand_Sword03_wait",
    "Hisui_2Hand_Sword03_atk01",
    "Hisui_2Hand_Sword03_skill01_A",
    "Hisui_Common_Death",
]
got = dict(pick_actions(hisui, "auto", weapon="2Hand"))
assert got["idle"] == "Hisui_2Hand_Sword03_wait", got

# 버니스 E: 무기 동작(WPA_ 독수리)만 맞으면 몸 동작인 무기 스킬로 (12-04 검수: 몸이 옆으로 누워 구겨졌음)
bern = [
    "Bernice_Snipe_wait",
    "Bernice_Snipe_atk01",
    "Bernice_Snipe_skill01",
    "Bernice_Snipe_skill02",
    "Bernice_Snipe_skill04",
    "Bernice_Snipe_weaponskill_shot",
    "WPA_Bernice_SP03_Eagle_LOD1_Skill03",
    "Bernice_Common_death",
]
got = dict(pick_actions(bern, "auto", weapon="Snipe"))
assert got["e"] == "Bernice_Snipe_weaponskill_shot", got

# all · 정규식
assert pick_actions(["a", "b"], "all") == [("a", "a"), ("b", "b")]
assert pick_actions(["Run", "Idle"], "id") == [("Idle", "Idle")]
print("er_actions 규칙 검사 통과")


# 12-10: 사본 번호 붙은 끝 조각(_end_1)보다 시작, 그리고 조각 잇기 · 끝의 _R 은 R 스킬이 아니에요
check(
    [
        "Jackie_Axe_wait",
        "Jackie_Axe_atk01",
        "Jackie_Axe_skill01",
        "Jackie_Common_skill04_end_1",
        "Jackie_Common_skill04_start",
        "Jackie_Common_skill04_loop",
        "Jackie_Common_skill04_end",
        "Jackie_Common_death",
    ],
    {"r": "Jackie_Common_skill04_start+Jackie_Common_skill04_loop+Jackie_Common_skill04_end"},
)
check(
    [
        "Barbara_Pistol_wait",
        "Barbara_Pistol_atk01",
        "Barbara_Pistol_skill01",
        "Barbara_Pistol_skill02",
        "Barbara_Pistol_skill02_R",
        "Barbara_Pistol_skill02_R_1",
        "Barbara_Pistol_skill03",
        "Barbara_Bat_skill04",
        "Barbara_Common_death",
    ],
    {"w": "Barbara_Pistol_skill02", "r": "Barbara_Bat_skill04"},
)
print("er_actions 12-10 조각 잇기 · R 검사 통과")
