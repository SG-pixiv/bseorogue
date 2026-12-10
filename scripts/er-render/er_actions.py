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
            # 딱 <실험체>_<무기>_Wait · <실험체>_Common_Wait 를 먼저 (유키 2Hand_skill02_upper_wait 같은 스킬 중 대기 뒤로)
            r"^[a-z]+_(?!common_)[a-z0-9]+_wait$",
            r"^[a-z]+_common_wait$",
            # <실험체>_<무기>_<모습>_Wait (히스이 2Hand_Sword03_wait) 를 스킬 중 대기(…_skill01_E_wait)보다 먼저 (12-04 SG "히스이 서있는자세가 저런건가?")
            r"^[a-z]+_(?!common_)[a-z0-9]+_[a-z0-9]+_wait$",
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
            r"_skill(?:_?0)?1[a-d]?$",
            r"_skill(?:_?0)?1[a-d]?_charge_atk0?1$",
            r"_skill(?:_?0)?1[a-d]?_.*atk",
            r"_skill(?:_?0)?1[a-d]?_",
            r"(^|_)skill_?q(_|$)",
            r"(^|_)q(_|$)",
        ],
    ),
    (
        "w",
        [
            r"_skill(?:_?0)?2[a-d]?$",
            r"_skill(?:_?0)?2[a-d]?_charge_atk0?1$",
            r"_skill(?:_?0)?2[a-d]?_.*atk",
            r"_skill(?:_?0)?2[a-d]?_",
            r"(^|_)skill_?w(_|$)",
            r"(^|_)w(_|$)",
        ],
    ),
    (
        "e",
        [
            r"_skill(?:_?0)?3[a-d]?$",
            r"_skill(?:_?0)?3[a-d]?_charge_atk0?1$",
            r"_skill(?:_?0)?3[a-d]?_.*atk",
            r"_skill(?:_?0)?3[a-d]?_",
            r"(^|_)skill_?e(_|$)",
            r"(^|_)e(_|$)",
        ],
    ),
    (
        "r",
        [
            r"_skill(?:_?0)?4[a-d]?$",
            r"_skill(?:_?0)?4[a-d]?_",
            r"(^|_)skill_?r(_|$)",
            # 끝의 _R · _L 은 오른손 · 왼손이라 R 스킬이 아니에요 (12-10 바바라 R = Pistol_skill02_R 로 잘못 골랐음)
            r"(^|_)(r|ult|ultimate)_(?!\d*$)",
            r"(^|_)(ult|ultimate)$",
        ],
    ),
    ("death", [r"_common_death$", r"(^|_)(die|death|dead)"]),
]
# Q W E R 중 이름으로 못 찾은 자리는 무기 스킬 동작으로 (12-02 현우 W · 케네스 W · 티아 W · 니아 E · 츠바메 E ·
# 셀린 R · 클로에 R · 수아 R · 에키온 W). 에키온은 이름이 waeponskill 이에요
WEAPON_SKILL = [r"_w[ae]{2}pon_?skill(_?0?1)?$", r"_w[ae]{2}pon_?skill"]
FALLBACK = {
    "q": WEAPON_SKILL,
    "w": WEAPON_SKILL,
    "e": WEAPON_SKILL,
    # 아디나: R 자리에 번호 없는 <무기>_Skill 하나 (Skill01~03 은 따로 있음)
    "r": [r"^[a-z]+_[a-z0-9]+_skill$", *WEAPON_SKILL],
}

# 로비 · 감정 표현 · 채집 같은 것, 블렌더가 같은 이름에 붙인 _1 · _2 (다른 스킨 사본)는 다른 후보가 없을 때만
SKIP = re.compile(
    r"(?i)(^wpa_|lobby|emotion|emote|victory|escape|select|ingame_?ui|dance|collect|craft|fishing|boxopen|operate|install|"
    r"arrive|resurrect|rest_|down_|jump|_run|_(start|end|ready|cancel|loop2)$|_\d$)"
)
# 그중 덜 나쁜 것 (같은 동작의 사본 _1 · 조각 _start · _end · 달리기): 고른 무기 것이면 다른 무기 것보다 먼저
# (12-02 카밀로 R: Rapier_skill04_1 이 DualSword_Skill04_Wait 보다 먼저)
SOFT_SKIP = re.compile(r"(?i)(_run|_(start|end|ready|cancel|loop2)$|_\d$)")
HARD_SKIP = re.compile(
    r"(?i)(^wpa_|lobby|emotion|emote|victory|escape|select|ingame_?ui|dance|collect|craft|fishing|boxopen|operate|install|"
    r"arrive|resurrect|rest_|down_|jump)"
)


def _skip_level(n):
    """0 = 좋음, 1 = 사본 · 조각 · 달리기, 2 = 로비 · 감정 표현 · 스킨 전용(WPA_) 등"""
    if HARD_SKIP.search(n):
        return 2
    return 1 if SOFT_SKIP.search(n) else 0


# 무기 이름(동작 이름의 <무기> 자리): <실험체>_<무기>_Wait · _Atk01 의 바로 앞 마디
TOKEN_RX = re.compile(r"(?i)_([a-z0-9]+)_(wait|atk0?1)$")
# 무기가 아닌 것 (맨손 · 공통 · 숨기 등) 은 진짜 무기가 없을 때만
NOT_WEAPON = {"common", "barehands", "empty", "passive", "hide", "human", "ghost"}
# 무기 자리에 온 스킬 이름 (에키온 Vfarms_skill04_atk01 → skill04 를 무기로 잘못 골랐어요, 12-02)
NOT_WEAPON_RX = re.compile(r"(?i)^(skill|passive|charge|reinforce|start|end|loop)")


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


# 이터널 리턴 무기 종류가 동작 이름에 쓰이는 모양 (같은 자리 수면 이 이름들을 먼저: 요한 L · R, 레녹스 SP01, 루크 LOD1 같은 것 뒤로)
KNOWN_WEAPONS = {
    "glove",
    "tonfa",
    "bat",
    "whip",
    "throw",
    "shriken",
    "shuriken",
    "bow",
    "crossbow",
    "pistol",
    "gun",
    "snipe",
    "sniperrifle",
    "hammer",
    "axe",
    "onehandsword",
    "1hand",
    "twohandsword",
    "2hand",
    "dual",
    "dualsword",
    "twinblade",
    "spear",
    "nunchaku",
    "rapier",
    "guitar",
    "camera",
    "arcana",
    "vfarms",
}


def _weapon_tokens(names):
    """진짜 무기 이름: <무기>_wait 와 <무기>_atk01 이 둘 다 있고 자리를 3개 넘게 채우는 것 → {소문자: 자리 수}"""
    tokens = {
        m.group(1).lower()
        for n in names
        if not SKIP.search(n)
        for m in [TOKEN_RX.search(n)]
        if m
    }
    real = {}
    for t in tokens:
        if t in NOT_WEAPON or NOT_WEAPON_RX.match(t):
            continue
        idle = any(re.search(rf"(?i)_{re.escape(t)}_wait$", n) for n in names)
        atk = any(re.search(rf"(?i)_{re.escape(t)}_atk0?1$", n) for n in names)
        hits = _slot_hits(names, t)
        if idle and atk and hits >= 3:
            real[t] = hits
    return real, sorted(tokens)


def pick_weapon(names, prefer=None, weapon=None):
    """동작을 고를 무기 이름 (소문자) 하나.
    weapon: SG 가 정한 무기 (characters.tsv 다섯째 칸, 예: Snipe) — 동작 이름에 그대로 있으면 그것
    prefer: 손에 붙인 무기 이름 (예: Hammer, SniperRifle) — 가까운 이름을 먼저"""
    real, tokens = _weapon_tokens(names)
    if weapon:
        w = weapon.lower()
        if w in tokens:
            return w
        prefer = prefer or weapon
    pool = real or {
        t: _slot_hits(names, t)
        for t in tokens
        if t not in NOT_WEAPON and not NOT_WEAPON_RX.match(t)
    }
    if not pool:
        return tokens[0] if tokens else None
    if prefer:
        p = prefer.lower()
        near = [t for t in pool if t in p or p in t or t[:4] == p[:4]]
        if near:
            return max(near, key=lambda t: (pool[t], -len(t), t))
    return max(
        pool, key=lambda t: (t in KNOWN_WEAPONS, pool[t], -len(t), [-ord(c) for c in t])
    )


# 여러 조각으로 나뉜 동작 (재키 R: skill04_start · skill04_end 만 있음): 시작 > 반복 > 끝
def _part_rank(n):
    low = n.lower()
    # _end_1 · _loop_2 처럼 사본 번호가 붙은 것도 (12-10 재키 R 이 _end_1 로 골라졌어요)
    if re.search(r"_end(_?\d+)?$|_cancel(_?\d+)?$", low):
        return 2
    if re.search(r"_loop(_?\d+)?$|_wait$", low) and not re.search(r"_[a-z]+_wait$", low):
        return 1
    return 0


PART_RX = re.compile(r"(?i)^(.*?)_(start|loop|end)(_?\d+)?$")


def expand_parts(name, names):
    """나뉜 동작(<이름>_start · _loop · _end) 중 하나를 골랐으면 같은 이름의 조각을 차례로 이어 "A+B+C" (render_er.py 가
    한 동작으로 그려요). 사본 번호(_1 · _2) 없는 조각만, 조각이 하나뿐이면 그대로"""
    m = PART_RX.match(name)
    if not m:
        return name
    base = m.group(1)
    low = {n.lower(): n for n in names}
    parts = [low[f"{base}_{p}".lower()] for p in ("start", "loop", "end") if f"{base}_{p}".lower() in low]
    return "+".join(parts) if len(parts) >= 2 else name


def pick_actions(names, mode, prefer=None, weapon=None):
    """[(자리, 동작 이름)]. auto 면 한 무기(weapon > prefer > 자리를 가장 많이 채우는 무기)로 맞춰 골라요"""
    if mode == "all":
        return [(n, n) for n in names]
    if mode != "auto":
        rx = re.compile(mode, re.IGNORECASE)
        return [(n, n) for n in names if rx.search(n)]
    chosen_weapon = pick_weapon(names, prefer, weapon)
    tiers = [None]
    if chosen_weapon:
        mark = f"_{chosen_weapon}_"
        tiers = [lambda n: mark in n.lower() or "_common_" in n.lower(), None]
    chosen = []
    used = set()
    for slot, patterns in SLOTS:
        best = _best(names, patterns, tiers, used, slot)
        if best:
            chosen.append((slot, best))
            used.add(best)
    # 무기 동작(WPA_)만 맞은 자리는 무기 스킬 동작(FALLBACK)이 있으면 그걸로: WPA_ 는 몸 뼈 키가 없어서 몸이 쉬는 자세로
    # 접혀요 (12-04 버니스 E = WPA_Bernice_SP03_Eagle_LOD1_Skill03 → 몸이 옆으로 누워 구겨짐)
    weapon_only = {s for s, n in chosen if re.match(r"(?i)^wpa_", n)}
    have = {s for s, _ in chosen} - weapon_only
    for slot, patterns in FALLBACK.items():
        if slot in have:
            continue
        best = _best(names, patterns, tiers, used, slot)
        if best:
            chosen = [(s, n) for s, n in chosen if s != slot]
            chosen.append((slot, best))
            used.add(best)
    order = [s for s, _ in SLOTS]
    chosen.sort(key=lambda x: order.index(x[0]))
    # 스킬 · 공격이 나뉜 동작이면 조각을 이어요 (서 있기 · 쓰러짐은 그대로)
    return [(s, expand_parts(n, names) if s in ("attack", "q", "w", "e", "r") else n) for s, n in chosen]


def _best(names, patterns, tiers, used, slot):
    # 순서: 고른 무기 좋은 것 > 고른 무기 사본 · 조각 > 아무 무기 좋은 것 > 아무 무기 사본 · 조각
    # > 로비 · 감정 표현 · 스킨 전용(WPA_) (다른 후보가 하나도 없을 때만)
    steps = [(t, lv) for t in tiers for lv in (0, 1)] + [(t, 2) for t in tiers]
    for tier, level in steps:
        for pat in patterns:
            rx = re.compile(pat, re.IGNORECASE)
            cands = [
                n
                for n in names
                if n not in used
                and rx.search(n)
                and (tier is None or tier(n))
                and _skip_level(n) <= level
            ]
            if cands:
                return min(
                    cands,
                    key=lambda n: (
                        "_common_" in n.lower() and slot != "death",
                        _skip_level(n),
                        _part_rank(n),
                        # 바뀐 모습(리안 Ghost · 이렘 Cat)보다 기본 모습
                        bool(re.search(r"(?i)_(ghost|cat)_", n)),
                        len(n),
                        n,
                    ),
                )
    return None
