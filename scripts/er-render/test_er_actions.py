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
# all · 정규식
assert pick_actions(["a", "b"], "all") == [("a", "a"), ("b", "b")]
assert pick_actions(["Run", "Idle"], "id") == [("Idle", "Idle")]
print("er_actions 규칙 검사 통과")
