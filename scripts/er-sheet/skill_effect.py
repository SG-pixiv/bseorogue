# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
스킬 시트 '효과' 칸 글자 → 게임 효과 (import_sheet.py 가 써요)

쓸 수 있는 표현 (+ 나 , 로 이어 써요. 예: "피해 + 30% 화상", "강한 피해, 쓴 뒤 스킬 증폭 2단계 ↓")
  피해 / 강한 피해            공격 스킬 (변화 스킬에는 쓰지 않아요)
  30% 중독 · 출혈 · 화상 · 둔화 · 잠듦 · 속박 · 혼란 · 스턴   확률을 안 쓰면 반드시
                              (예전 이름 독 · 맹독 · 마비 · 얼음 도 돼요. 스턴 = 한 턴 못 움직임, 예전 표현 "기절(풀죽음)" · "풀죽음" 도 스턴으로 읽어요. 그냥 "기절" 은 쓰러짐이라 못 써요)
  공격 · 방어 1단계 ↑          능력 변화. 능력: 공격 · 방어 · 스킬 증폭 · 스킬 저항 · 속도 · 명중 · 회피
                              ↑ 는 자기, ↓ 는 상대가 기본. "상대" · "자기" · "쓴 뒤"(자기) 로 정해요. 단계를 안 쓰면 1단계
  급소에 잘 맞음              급소 확률 ↑
  피해의 50% 회복             준 피해만큼 회복 (흡수)
  체력 50% 회복               최대 체력만큼 회복
  반동 25%                    준 피해만큼 자기가 다침
  다음 턴 쉼                  쓴 다음 턴 못 움직임
  선공(+1)                    선공 칸 값을 써요 (글자는 설명용)
  --- 12-11 SG 스킬 변경안으로 더한 표현 ---
  2타 · 3타                   여러 번 때림 (위력은 한 번 기준)
  2턴 지속 피해               맞힌 뒤 N턴 동안 턴 끝마다 나눠서 더 줘요 (합쳐서 준 피해의 50%)
  1턴 모아 피해               첫 턴에 힘을 모으고 다음 턴에 때려요 ("1턴 뒤 피해" 도 돼요)
  체력 15% 이하 처형          맞힌 뒤 상대 체력이 그 아래면 쓰러뜨려요
  이번 턴 공격 막기           변화: 이번 턴 받는 공격을 막아요 (선공 칸 +4) · 공격: 맞히면 이번 턴 자기가 공격을 막아요
  방해 효과 면역 3턴          자기가 상대의 상태이상 · 혼란 · 능력 하락 · 스턴 · 토끼를 안 받아요
  받는 피해 50% 감소 2턴      ("받는 물리 피해" 는 물리만, 뒤에 "(끝나면 방어 1단계 ↑)" 를 붙일 수 있어요)
  3턴 동안 쓰러지지 않음      체력 1 로 버텨요 (옹골참)
  쓰러질 피해를 한 번 버티고 체력 25% 회복   (1UP)
  팀 무적 2턴                 자기 편 (대기 실험체가 나와도) 이 공격을 안 받아요
  가장 다친 팀원(대기 포함) 체력 50% 회복   회복 대상을 자기 · 대기 실험체 중 체력 비율이 가장 낮은 실험체로
  상대 토끼로 변신 1턴        상대가 다음 행동을 못 해요
  {…}                         중괄호 안은 설명만 (실험체마다 따로 만든 효과: src/data/bseorogue/skill-mech.ts)
"""
import re

STATS = [
    ("SPATK", r"스킬\s*증폭|스증"),
    ("SPDEF", r"스킬\s*저항|스저"),
    ("ATK", r"공격력?"),
    ("DEF", r"방어력?"),
    ("SPD", r"속도|스피드"),
    ("ACC", r"명중률?"),
    ("EVA", r"회피율?"),
]
STAT_KO = {"ATK": "공격력", "DEF": "방어력", "SPATK": "스킬 증폭", "SPDEF": "스킬 저항", "SPD": "속도", "ACC": "명중률", "EVA": "회피율"}
STAT_RE = "|".join(f"(?:{p})" for _, p in STATS)
# 상태이상 (docs/기획.md 이름: 독→중독 · 맹독→출혈 · 화상 · 마비→둔화 · 수면→기절 · 얼음→속박). 예전 이름도 읽어요
STATUS = {"화상": "BURN", "둔화": "PARALYSIS", "마비": "PARALYSIS", "출혈": "TOXIC", "맹독": "TOXIC", "중독": "POISON", "독": "POISON",
          "잠듦": "SLEEP", "수면": "SLEEP", "속박": "FREEZE", "얼음": "FREEZE", "빙결": "FREEZE"}
STATUS_KO = {"BURN": "화상", "PARALYSIS": "둔화", "TOXIC": "출혈", "POISON": "중독", "SLEEP": "잠듦", "FREEZE": "속박"}

RE_PRIORITY = re.compile(r"선공\s*\(?\s*\+?\s*(\d)\s*\)?")
RE_CHANCE_TAG = re.compile(
    r"(?:(\d+)\s*%\s*(?:확률로?\s*)?)?(?:상대\s*)?(기절\s*\(\s*풀죽음\s*\)|스턴|풀죽음|경직|화상|둔화|마비|출혈|맹독|중독|독|기절|잠듦|수면|속박|얼음|빙결|혼란)"
)
RE_STAT = re.compile(
    rf"(?:(\d+)\s*%\s*(?:확률로?\s*)?)?(쓴\s*뒤\s*|자기\s*|자신의?\s*|상대의?\s*)?((?:{STAT_RE})(?:\s*[·,]\s*(?:{STAT_RE}))*)\s*(?:(\d)\s*단계\s*)?(↑|↓)"
)
RE_DRAIN = re.compile(r"피해의?\s*(\d+)\s*%\s*(?:만큼\s*)?(?:체력\s*)?회복")
RE_HEAL = re.compile(r"(?:자기\s*|자신의?\s*)?(?:최대\s*)?체력(?:의)?\s*(\d+)\s*%\s*(?:만큼\s*)?회복")
RE_RECOIL = re.compile(r"(?:피해의?\s*(\d+)\s*%\s*(?:만큼\s*)?반동|반동\s*(\d+)\s*%)")
RE_RECHARGE = re.compile(r"다음\s*턴\s*(?:쉼|쉬어요|못\s*움직임|행동\s*불가)")
RE_CRIT = re.compile(r"급소에?\s*잘\s*맞음|급소\s*↑|급소")
RE_DAMAGE = re.compile(r"(?:강한|약한|큰|작은)?\s*피해")
# 12-11 SG 스킬 변경안 (위 설명)
RE_MECH = re.compile(r"\{([^{}]*)\}")
RE_HITS = re.compile(r"([2-5])\s*타")
RE_DOT = re.compile(r"([1-5])\s*턴\s*(?:동안\s*)?(?:지속|나눠|남은|나눠서)\s*(?:들어가는\s*)?피해")
RE_CHARGE = re.compile(r"1\s*턴\s*(?:뒤|모아|모은\s*뒤)\s*(?:큰\s*|강한\s*)?피해")
RE_EXECUTE = re.compile(r"(?:상대\s*)?체력\s*(\d+)\s*%\s*이하(?:면|라면)?\s*처형")
RE_PROTECT = re.compile(r"(?:적중\s*시\s*)?이번\s*턴\s*(?:받는\s*)?(?:공격|피해)\s*(?:을\s*|를\s*)?(?:막기|막음|무시|무효)")
RE_IMMUNE = re.compile(r"방해\s*효과\s*면역\s*([1-9])\s*턴")
RE_GUARD = re.compile(r"받는\s*(물리\s*|스증\s*)?피해\s*(\d+)\s*%\s*감소\s*([1-9])\s*턴(?:\s*\(\s*끝나면\s*방어\s*(\d)\s*단계\s*↑\s*\))?")
RE_ENDURE = re.compile(r"([1-9])\s*턴\s*동안\s*쓰러지지\s*않음")
RE_ONEUP = re.compile(r"쓰러질\s*피해를?\s*한\s*번\s*버티고\s*체력\s*(\d+)\s*%\s*회복")
RE_SANCTUARY = re.compile(r"팀\s*무적\s*([1-9])\s*턴")
RE_TEAMHEAL = re.compile(r"가장\s*다친\s*팀원\s*\(\s*대기\s*포함\s*\)\s*")
RE_RABBIT = re.compile(r"상대\s*토끼로\s*변신\s*([1-9])\s*턴")


class EffectError(ValueError):
    pass


def stat_keys(text):
    keys = []
    for part in re.split(r"\s*[·,]\s*", text.strip()):
        for key, pat in STATS:
            if re.fullmatch(pat, part.strip()):
                keys.append(key)
                break
    return keys


def parse(text, category, priority=0):
    """효과 글자 → (효과 dict, 설명, 경고 목록). 못 읽으면 EffectError"""
    attack = category != "STATUS"
    warns = []
    src = (text or "").strip()
    if not src:
        if attack:
            src = "피해"
        else:
            raise EffectError("변화 스킬인데 효과가 비어 있어요")
    s = src
    fx = {"chance": -1}
    # 12-11: 중괄호 안은 설명만 (skill-mech.ts) — 선공 글자보다 먼저 빼요 ("마를렌일 때 선공 +1")
    for mm in RE_MECH.finditer(s):
        fx["mech"] = (fx.get("mech", "") + " " + mm[1].strip()).strip()
    s = RE_MECH.sub(" ", s)
    m = RE_PRIORITY.search(s)
    if m:
        if int(m[1]) != priority:
            warns.append(f"효과 칸은 선공 +{m[1]} 인데 선공 칸은 {priority} 예요 (선공 칸 값을 써요)")
        s = s[: m.start()] + " " + s[m.end():]
    stat_changes = []  # (self, keys, stages, chance)
    chances = set()
    damage = False

    def take(regex, fn):
        nonlocal s
        out = []
        for mm in list(regex.finditer(s)):
            fn(mm)
            out.append(mm.span())
        for a, b in reversed(out):
            s = s[:a] + " " + s[b:]

    def on_stat(mm):
        who = (mm[2] or "").strip()
        up = mm[5] == "↑"
        if who.startswith("상대"):
            self_ = False
        elif who:
            self_ = True
        else:
            self_ = up
        stages = int(mm[4] or 1) * (1 if up else -1)
        stat_changes.append((self_, stat_keys(mm[3]), stages, int(mm[1]) if mm[1] else 100))

    def on_tag(mm):
        c = int(mm[1]) if mm[1] else 100
        word = re.sub(r"\s", "", mm[2])
        if word == "혼란":
            fx["confuse"] = True
        elif word == "기절":
            raise EffectError("'기절' 은 이제 쓰러진 상태 이름이에요 (11-12 명칭 정리) → 한 턴 못 움직이게는 '스턴', 재우는 것은 '잠듦' 으로 써 주세요")
        elif word in ("스턴", "기절(풀죽음)", "풀죽음", "경직"):
            fx["flinch"] = True
        else:
            if "status" in fx:
                raise EffectError("상태이상은 하나만 쓸 수 있어요")
            fx["status"] = STATUS[word]
        chances.add(c)

    def on_drain(mm):
        fx["drain"] = int(mm[1]) / 100

    def on_heal(mm):
        fx["heal"] = int(mm[1]) / 100

    def on_recoil(mm):
        fx["recoil"] = int(mm[1] or mm[2]) / 100

    # 12-11: 새 표현은 상태이상 · 능력 변화 · 피해 글자보다 먼저
    take(RE_ONEUP, lambda mm: fx.__setitem__("oneUp", int(mm[1]) / 100))
    take(RE_TEAMHEAL, lambda mm: fx.__setitem__("teamHeal", True))
    take(RE_GUARD, lambda mm: fx.__setitem__(
        "guard", {"pct": int(mm[2]) / 100, "turns": int(mm[3]), **({"physical": True} if (mm[1] or "").strip() == "물리" else {}),
                  **({"special": True} if (mm[1] or "").strip() == "스증" else {}), **({"afterDef": int(mm[4])} if mm[4] else {})}))
    take(RE_IMMUNE, lambda mm: fx.__setitem__("immune", int(mm[1])))
    take(RE_ENDURE, lambda mm: fx.__setitem__("endure", int(mm[1])))
    take(RE_SANCTUARY, lambda mm: fx.__setitem__("sanctuary", int(mm[1])))
    take(RE_RABBIT, lambda mm: fx.__setitem__("rabbit", int(mm[1])))
    take(RE_EXECUTE, lambda mm: fx.__setitem__("execute", int(mm[1]) / 100))
    take(RE_PROTECT, lambda mm: fx.__setitem__("protect", True))

    def on_charge(mm):
        nonlocal damage
        fx["charge"] = True
        damage = True

    def on_dot(mm):
        nonlocal damage
        fx["dot"] = int(mm[1])
        damage = True

    take(RE_CHARGE, on_charge)
    take(RE_DOT, on_dot)
    take(RE_HITS, lambda mm: fx.__setitem__("hits", int(mm[1])))
    # 순서 중요: 흡수(피해의 N% 회복) · 반동을 회복 · 피해보다 먼저
    take(RE_DRAIN, on_drain)
    take(RE_RECOIL, on_recoil)
    take(RE_HEAL, on_heal)
    take(RE_STAT, on_stat)
    take(RE_CHANCE_TAG, on_tag)
    take(RE_RECHARGE, lambda mm: fx.__setitem__("recharge", True))
    take(RE_CRIT, lambda mm: fx.__setitem__("highCrit", True))

    def on_damage(mm):
        nonlocal damage
        damage = True

    take(RE_DAMAGE, on_damage)
    left = re.sub(r"[\s+,·/()\-]|그리고|쓴\s*뒤|및", "", s)
    if left:
        raise EffectError(f"모르는 표현이 있어요: '{left}' (원래 글자: '{src}')")
    if not attack and (damage or fx.get("drain") or fx.get("recoil") or fx.get("recharge") or fx.get("highCrit")
                       or fx.get("hits") or fx.get("execute") or fx.get("dot") or fx.get("charge")):
        raise EffectError(f"변화 스킬에 공격 효과(피해 · 흡수 · 반동 · 다음 턴 쉼 · 급소 · N타 · 처형 · 지속 피해 · 1턴 모아)가 있어요 → 분류를 물리/스증으로 바꾸거나 효과를 고쳐요 ('{src}')")
    if attack and (fx.get("sanctuary") or fx.get("teamHeal")):
        raise EffectError(f"'팀 무적' · '가장 다친 팀원' 은 변화 스킬에만 써요 ('{src}')")
    if fx.get("teamHeal") and not fx.get("heal"):
        raise EffectError(f"'가장 다친 팀원(대기 포함)' 뒤에 '체력 N% 회복' 을 써요 ('{src}')")
    if fx.get("charge") and fx.get("hits"):
        raise EffectError(f"'1턴 모아 피해' 는 N타와 같이 못 써요 ('{src}')")
    if len(chances) > 1:
        raise EffectError(f"상태이상 · 혼란 · 스턴 확률은 하나로 맞춰요 ({sorted(chances)}, '{src}')")
    if chances:
        c = chances.pop()
        fx["chance"] = -1 if c >= 100 else c
    if fx.get("recharge") and fx["chance"] > 0:
        raise EffectError(f"'다음 턴 쉼' 은 확률 효과와 같이 못 써요 ('{src}')")
    # 같은 대상 · 단계 · 확률이면 한 줄로 (공격 1단계 ↑ · 명중 ↑ → 공격 · 명중 1단계 ↑)
    merged = {}
    for self_, keys, stages, c in stat_changes:
        merged.setdefault((self_, stages, c), [])
        for k in keys:
            if k not in merged[(self_, stages, c)]:
                merged[(self_, stages, c)].append(k)
    if merged:
        fx["stats"] = [{"self": a, "stats": ks, "stages": st, "chance": c} for (a, st, c), ks in merged.items()]
    if not attack and len(fx) == 1:
        raise EffectError(f"변화 스킬인데 효과가 없어요 ('{src}')")
    if fx.get("protect") and not attack and priority < 4:
        warns.append(f"'이번 턴 공격 막기' 변화 스킬은 선공 칸을 4 로 써야 먼저 막아요 (지금 {priority})")
    return fx, describe(fx, attack, priority), warns


def kind_of(fx, category):
    """빌려 쓸 기술 종류: attack(공격) · self(자기에게 쓰는 변화) · target(상대에게 쓰는 변화)"""
    if category != "STATUS":
        return "attack"
    if fx.get("status") or fx.get("confuse") or fx.get("flinch") or fx.get("rabbit") or any(not s["self"] for s in fx.get("stats", [])):
        return "target"
    return "self"


def tags_of(fx, category):
    """연출 고를 때 비교하는 꼬리표"""
    t = set()
    if fx.get("status"):
        t.add("status:" + fx["status"])
    for k in ("confuse", "flinch", "highCrit", "recharge", "charge", "protect"):
        if fx.get(k):
            t.add(k)
    if fx.get("sanctuary"):
        t.add("protect")
    if category == "STATUS" and (fx.get("guard") or fx.get("immune") or fx.get("endure") or fx.get("oneUp")):
        t.add("guard")
    if fx.get("drain"):
        t.add("drain")
    if fx.get("heal"):
        t.add("heal")
    if fx.get("recoil"):
        t.add("recoil")
    for s in fx.get("stats", []):
        d = f"stat:{'self' if s['self'] else 'target'}:{'+' if s['stages'] > 0 else '-'}"
        t.add(d)
        for k in s["stats"]:
            t.add(f"{d}:{k}")
    if not t and category != "STATUS":
        t.add("plain")
    return t


def _pct(c):
    return "" if c < 0 or c >= 100 else f"{c}% 확률로 "


def _josa(word, pair):
    """받침이 있으면 앞 글자(을 · 이), 없으면 뒤 글자(를 · 가) — 12-11 '속도을' 고침"""
    ch = word.strip()[-1:]
    if ch and "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28:
        return pair[0]
    return pair[1]


def _stats_sentence(s, attack):
    names = ", ".join(STAT_KO[k] for k in s["stats"])
    n = abs(s["stages"])
    who = "자신" if s["self"] else "상대"
    if s["stages"] > 0:
        return f"{_pct(s['chance'])}{who}의 {names}{_josa(names, '을를')} {n}단계 올린다."
    if s["self"] and attack:
        return f"쓴 뒤 {_pct(s['chance'])}자신의 {names}{_josa(names, '이가')} {n}단계 떨어진다."
    return f"{_pct(s['chance'])}{who}의 {names}{_josa(names, '을를')} {n}단계 떨어뜨린다."


def describe(fx, attack, priority=0):
    """실험체 정보 화면에 나오는 스킬 설명"""
    out = []
    if attack:
        out.append("반드시 먼저 공격할 수 있다." if priority > 0 else "상대를 공격한다.")
    elif priority > 0:
        out.append("반드시 먼저 쓸 수 있다.")
    c = fx.get("chance", -1)
    if fx.get("status"):
        out.append(f"{_pct(c)}상대를 {STATUS_KO[fx['status']]} 상태로 만든다.")
    if fx.get("confuse"):
        out.append(f"{_pct(c)}상대를 혼란에 빠뜨린다.")
    if fx.get("flinch"):
        out.append(f"{_pct(c)}상대를 스턴시킨다.")
    stats = fx.get("stats", [])
    for s in stats:
        if not s["self"]:
            out.append(_stats_sentence(s, attack))
    if fx.get("highCrit"):
        out.append("급소에 맞기 쉽다.")
    if fx.get("drain"):
        out.append(f"준 피해의 {round(fx['drain'] * 100)}%만큼 체력을 회복한다.")
    if fx.get("heal"):
        who = "자기와 대기 중인 실험체 중 가장 다친 실험체의 " if fx.get("teamHeal") else ""
        out.append(f"{who}최대 체력의 {round(fx['heal'] * 100)}%만큼 체력을 회복한다.")
    for s in stats:
        if s["self"]:
            out.append(_stats_sentence(s, attack))
    if fx.get("recoil"):
        out.append(f"준 피해의 {round(fx['recoil'] * 100)}%만큼 반동을 받는다.")
    if fx.get("recharge"):
        out.append("쓴 다음 턴은 움직일 수 없다.")
    # 12-11 SG 스킬 변경안
    if fx.get("hits"):
        out.append(f"{fx['hits']}번 연속으로 공격한다.")
    if fx.get("charge"):
        out.append("첫 턴에 힘을 모으고 다음 턴에 공격한다.")
    if fx.get("dot"):
        out.append(f"맞히면 {fx['dot']}턴 동안 턴이 끝날 때마다 피해를 나눠 더 준다 (합쳐서 준 피해의 절반).")
    if fx.get("execute"):
        out.append(f"맞힌 뒤 상대 체력이 {round(fx['execute'] * 100)}% 이하면 처형한다.")
    if fx.get("protect"):
        out.append("맞히면 이번 턴에 받는 공격을 막는다." if attack else "이번 턴에 받는 공격을 막는다.")
    if fx.get("immune"):
        out.append(f"{fx['immune']}턴 동안 방해 효과(상태이상 · 혼란 · 능력 하락 · 스턴)를 받지 않는다.")
    if fx.get("guard"):
        g = fx["guard"]
        kind = "물리 " if g.get("physical") else ("스증 " if g.get("special") else "")
        out.append(f"{g['turns']}턴 동안 받는 {kind}피해가 {round(g['pct'] * 100)}% 줄어든다.")
        if g.get("afterDef"):
            out.append(f"끝나면 방어력이 {g['afterDef']}단계 오른다.")
    if fx.get("endure"):
        out.append(f"{fx['endure']}턴 동안 쓰러질 피해를 받아도 체력 1로 버틴다.")
    if fx.get("oneUp"):
        out.append(f"쓰러질 피해를 한 번 버티고 최대 체력의 {round(fx['oneUp'] * 100)}%를 회복한다.")
    if fx.get("sanctuary"):
        out.append(f"{fx['sanctuary']}턴 동안 자기 편(대기 중인 실험체 포함)이 공격을 받지 않는다.")
    if fx.get("rabbit"):
        out.append("상대를 토끼로 만들어 다음 행동을 못 하게 한다.")
    if fx.get("mech"):
        out.append(fx["mech"].rstrip(".") + ".")
    return " ".join(out)


if __name__ == "__main__":  # 빠른 확인: python3 -B scripts/er-sheet/skill_effect.py "피해 + 30% 화상" 물리
    import sys

    fx, desc, w = parse(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "PHYSICAL")
    print(fx)
    print(desc)
    for x in w:
        print("(참고)", x)
