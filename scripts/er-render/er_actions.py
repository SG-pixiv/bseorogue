# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 3D 모델의 동작(애니메이션) 이름에서 서 있기 · 기본 공격 · Q W E R · 쓰러짐 을 고르는 규칙.

블렌더 없이도 돌아서 테스트(test_er_actions.py)가 따로 볼 수 있어요.
"""

import re

# 동작 자리: 이름 규칙(정규식, 대소문자 무시). 위에서부터 먼저 맞는 것.
SLOTS = [
    ("idle", [r"(^|_)idle(_?0?1)?$", r"(^|_)idle", r"(^|_)(wait|stand)"]),
    (
        "attack",
        [r"(^|_)(normal_?)?attack_?0?1$", r"(^|_)(normal_?)?attack", r"(^|_)atk"],
    ),
    ("q", [r"(^|_)skill_?0?1(_|$)", r"(^|_)skill_?q(_|$)", r"(^|_)q(_|$)"]),
    ("w", [r"(^|_)skill_?0?2(_|$)", r"(^|_)skill_?w(_|$)", r"(^|_)w(_|$)"]),
    ("e", [r"(^|_)skill_?0?3(_|$)", r"(^|_)skill_?e(_|$)", r"(^|_)e(_|$)"]),
    (
        "r",
        [r"(^|_)skill_?0?4(_|$)", r"(^|_)skill_?r(_|$)", r"(^|_)(r|ult|ultimate)(_|$)"],
    ),
    ("death", [r"(^|_)(die|death|dead)"]),
]
SKIP = re.compile(
    r"(?i)(lobby|emotion|emote|victory|select|ingame_?ui|dance|_(start|end|ready|cancel|loop2))"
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
                    best = min(cands, key=lambda n: (len(n), n))
                    break
            if best:
                break
        if best:
            chosen.append((slot, best))
            used.add(best)
    return chosen
