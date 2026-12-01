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


# 무기 이름(동작 이름의 <무기> 자리): <실험체>_<무기>_Wait · _Atk01 의 바로 앞 마디
TOKEN_RX = re.compile(r"(?i)_([a-z0-9]+)_(wait|atk0?1)$")
# 무기가 아닌 것 (맨손 · 공통 · 숨기 등) 은 진짜 무기가 없을 때만
NOT_WEAPON = {"common", "barehands", "empty", "passive", "hide", "human", "ghost"}


def _slot_hits(names, token):
    """이 무기 이름으로 찾을 수 있는 자리 수"""
    mark = f"_{token}_"
    hits = 0
    for _slot, patterns in SLOTS:
        rxs = [re.compile(p, re.IGNORECASE) for p in patterns]
        if any(
            mark in n.lower() and not SKIP.search(n) and any(r.search(n) for r in rxs)
            for n in names
        ):
            hits += 1
    return hits


def pick_weapon(names, prefer=None):
    """동작을 고를 무기 이름 (소문자) 하나. prefer: 손에 붙인 무기 이름 (예: Hammer, SniperRifle)"""
    tokens = sorted(
        {
            m.group(1).lower()
            for n in names
            if not SKIP.search(n)
            for m in [TOKEN_RX.search(n)]
            if m
        }
    )
    if not tokens:
        return None
    if prefer:
        p = prefer.lower()
        near = [
            t
            for t in tokens
            if t not in NOT_WEAPON and (t in p or p in t or t[:4] == p[:4])
        ]
        if near:
            return max(near, key=lambda t: (_slot_hits(names, t), -len(t), t))
    real = [t for t in tokens if t not in NOT_WEAPON] or tokens
    return max(
        real, key=lambda t: (_slot_hits(names, t), -len(t), [-ord(c) for c in t])
    )


# 여러 조각으로 나뉜 동작 (재키 R: skill04_start · skill04_end 만 있음): 시작 > 반복 > 끝
def _part_rank(n):
    low = n.lower()
    if re.search(r"_end\d*$|_cancel$", low):
        return 2
    if re.search(r"_loop\d*$|_wait$", low) and not re.search(r"_[a-z]+_wait$", low):
        return 1
    return 0


def pick_actions(names, mode, prefer=None):
    """[(자리, 동작 이름)]. auto 면 한 무기(prefer 또는 자리를 가장 많이 채우는 무기)로 맞춰 골라요"""
    if mode == "all":
        return [(n, n) for n in names]
    if mode != "auto":
        rx = re.compile(mode, re.IGNORECASE)
        return [(n, n) for n in names if rx.search(n)]
    weapon = pick_weapon(names, prefer)
    tiers = [None]
    if weapon:
        mark = f"_{weapon}_"
        tiers = [lambda n: mark in n.lower() or "_common_" in n.lower(), None]
    chosen = []
    used = set()
    for slot, patterns in SLOTS:
        best = None
        for tier in tiers:
            # 로비 · 감정 표현 같은 것은 다른 후보가 하나도 없을 때만
            for allow_skipped in (False, True):
                for pat in patterns:
                    rx = re.compile(pat, re.IGNORECASE)
                    cands = [
                        n
                        for n in names
                        if n not in used
                        and rx.search(n)
                        and (tier is None or tier(n))
                        and (allow_skipped or not SKIP.search(n))
                    ]
                    if cands:
                        best = min(
                            cands,
                            key=lambda n: (
                                "_common_" in n.lower() and slot != "death",
                                _part_rank(n),
                                len(n),
                                n,
                            ),
                        )
                        break
                if best:
                    break
            if best:
                break
        if best:
            chosen.append((slot, best))
            used.add(best)
    return chosen
