# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 3D 모델의 동작(애니메이션) 이름에서 서 있기 · 기본 공격 · Q W E R · 쓰러짐 을 고르는 규칙.

블렌더 없이도 돌아서 테스트(test_er_actions.py)가 따로 볼 수 있어요.
"""

import re

# 동작 자리: 이름 규칙(정규식, 대소문자 무시). 위에서부터 먼저 맞는 것.
SLOTS = [
    # 이터널 리턴 이름: <실험체>_<무기>_Wait · _Atk01 · _Skill01~04(…) · <실험체>_Common_Death (12-02 일레븐에서 확인)
    (
        "idle",
        [
            r"_(?!common_)[a-z]+_wait$",
            r"_common_wait$",
            r"(^|_)idle(_?0?1)?$",
            r"(^|_)idle",
            r"(^|_)(wait|stand)",
        ],
    ),
    (
        "attack",
        [
            r"_atk0?1$",
            r"(^|_)(normal_?)?attack_?0?1$",
            r"(^|_)(normal_?)?attack",
            r"(^|_)atk",
        ],
    ),
    (
        "q",
        [
            r"_skill0?1$",
            r"_skill0?1_charge_atk0?1$",
            r"_skill0?1_.*atk",
            r"_skill0?1_",
            r"(^|_)skill_?q(_|$)",
            r"(^|_)q(_|$)",
        ],
    ),
    (
        "w",
        [
            r"_skill0?2$",
            r"_skill0?2_charge_atk0?1$",
            r"_skill0?2_.*atk",
            r"_skill0?2_",
            r"(^|_)skill_?w(_|$)",
            r"(^|_)w(_|$)",
        ],
    ),
    (
        "e",
        [
            r"_skill0?3$",
            r"_skill0?3_charge_atk0?1$",
            r"_skill0?3_.*atk",
            r"_skill0?3_",
            r"(^|_)skill_?e(_|$)",
            r"(^|_)e(_|$)",
        ],
    ),
    (
        "r",
        [
            r"_skill0?4$",
            r"_skill0?4_",
            r"(^|_)skill_?r(_|$)",
            r"(^|_)(r|ult|ultimate)(_|$)",
        ],
    ),
    ("death", [r"_common_death$", r"(^|_)(die|death|dead)"]),
]
# 로비 · 감정 표현 · 채집 같은 것, 블렌더가 같은 이름에 붙인 _1 · _2 (다른 스킨 사본)는 다른 후보가 없을 때만
SKIP = re.compile(
    r"(?i)(lobby|emotion|emote|victory|escape|select|ingame_?ui|dance|collect|craft|fishing|boxopen|operate|install|"
    r"arrive|resurrect|rest_|down_|jump|_run|_(start|end|ready|cancel|loop2)$|_\d$)"
)


def pick_actions(names, mode):
    if mode == "all":
        return [(n, n) for n in names]
    if mode != "auto":
        rx = re.compile(mode, re.IGNORECASE)
        return [(n, n) for n in names if rx.search(n)]
    chosen = []
    used = set()
    for slot, patterns in SLOTS:
        best = None
        # 로비 · 감정 표현 같은 것은 다른 후보가 하나도 없을 때만
        for allow_skipped in (False, True):
            for pat in patterns:
                rx = re.compile(pat, re.IGNORECASE)
                cands = [
                    n
                    for n in names
                    if n not in used
                    and rx.search(n)
                    and (allow_skipped or not SKIP.search(n))
                ]
                if cands:
                    best = min(
                        cands,
                        key=lambda n: (
                            "_common_" in n.lower() and slot != "death",
                            len(n),
                            n,
                        ),
                    )
                    break
            if best:
                break
        if best:
            chosen.append((slot, best))
            used.add(best)
    return chosen
