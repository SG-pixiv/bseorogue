# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
포켓몬 용어 → 이터널 리턴(블서로그) 용어로 locales/ko 전체를 한 번에 바꿔요 (12-02 SG "한번에 확 정리").

  python3 -I -B scripts/text/er_terms.py            # 바꾸기 (몇 개 바꿨는지 출력)
  python3 -I -B scripts/text/er_terms.py --dry-run  # 바꿀 줄만 보여 주기

- 아래 `TERMS` 표 순서대로 바꿔요 (긴 말 먼저). 낱말 뒤 조사도 맞춰요 (포켓몬이 → 실험체가, 배틀을 → 전투를).
- 여러 번 돌려도 같아요. 포켓로그 원본 글을 새로 받아 오면 다시 돌리면 돼요.
- `SKIP_FILES` 는 안 건드려요 (포켓몬 이름 · 사람 이름).
- 아이템 이름은 SG 시트(item_trim.py)가 정하는 것이라 바꾸지 않아요 (`modifier-type.json` 의 `name`).
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KO = ROOT / "locales" / "ko"

# 안 건드리는 파일 (이름 데이터)
SKIP_FILES = {"pokemon.json", "trainer-names.json"}

# (바꿀 말, 새 말). 정규식 아님. 긴 말을 먼저 적어요
TERMS: list[tuple[str, str]] = [
    ("포켓몬 트레이너", "생존자"),
    ("포켓몬트레이너", "생존자"),
    ("포켓몬 센터", "회복 센터"),
    ("포켓몬센터", "회복 센터"),
    ("포켓몬 도감", "도감"),
    ("포켓몬 리그", "루미아 리그"),
    ("포켓몬리그", "루미아 리그"),
    ("포켓몬도감", "도감"),
    ("몬스터볼", "보급상자"),
    ("윈도우 타입", "창 모양"),
    ("특성과 패시브", "패시브"),
    ("배틀걸", "전투 소녀"),
    ("포켓몬", "실험체"),
    ("트레이너", "생존자"),
    ("스타팅 실험체", "시작 실험체"),
    ("스타팅", "시작 실험체"),
    ("기술머신", "스킬 기록"),
    ("숨겨진 특성", "숨겨진 패시브"),
    ("특성", "패시브"),
    ("기술", "스킬"),
    ("타입 상성", "역할군 상성"),
    ("타입", "역할군"),
    ("나무열매", "음식"),
    ("더블배틀", "2:2 전투"),
    ("싱글배틀", "1:1 전투"),
    ("트리플배틀", "3:3 전투"),
    ("배틀", "전투"),
    ("포획", "영입"),
    ("체육관 관장", "관장"),
    ("체육관관장", "관장"),
    ("체육관", "훈련장"),
    ("사천왕", "상위 팀"),
    ("울음소리", "목소리"),
]

HANGUL0 = 0xAC00


def final(ch: str) -> int:
    """받침 번호 (0 = 받침 없음, 8 = ㄹ). 한글이 아니면 -1"""
    o = ord(ch) - HANGUL0
    return o % 28 if 0 <= o < 11172 else -1


# 조사: (받침 있을 때, 받침 없을 때). 뒤에 한글이 더 붙지 않을 때만 바꿔요 (이다 · 이에요 같은 건 아래 COPULA)
PARTICLES = [("으로", "로"), ("은", "는"), ("이", "가"), ("을", "를"), ("과", "와"), ("이나", "나"), ("이랑", "랑")]
COPULA = [("이에요", "예요"), ("이었", "였"), ("이라고", "라고"), ("이라는", "라는"), ("이라", "라"), ("이야", "야")]
ALL_P = sorted({p for pair in PARTICLES + COPULA for p in pair}, key=len, reverse=True)


def fix_particle(new: str, rest: str) -> tuple[str, int]:
    """new 뒤에 오는 글(rest) 앞의 조사를 new 받침에 맞게. (바뀐 조사, 원래 조사 길이)"""
    f = final(new[-1])
    if f < 0:
        return "", 0
    for p in ALL_P:
        if not rest.startswith(p):
            continue
        after = rest[len(p) :]
        is_copula = any(p in pair for pair in COPULA)
        # 조사 뒤에 한글이 바로 붙으면 조사가 아니라 다른 말 (예: '이다', '은행') → 손대지 않아요
        if not is_copula and after[:1] and final(after[0]) >= 0:
            continue
        for has, none in PARTICLES + COPULA:
            if p in (has, none):
                if has == "으로":
                    want = "로" if f in (0, 8) else "으로"
                else:
                    want = has if f else none
                return want, len(p)
    return "", 0


def convert(s: str, file: str) -> str:
    # '전기타입' · '{{type}}타입' 처럼 붙여 쓴 것은 띄어서 ('전기 역할군')
    s = re.sub(r"(?<=[가-힣}])타입", " 타입", s)
    for old, new in TERMS:
        if old not in s:
            continue
        out = []
        i = 0
        while True:
            j = s.find(old, i)
            if j < 0:
                out.append(s[i:])
                break
            out.append(s[i:j])
            out.append(new)
            k = j + len(old)
            part, n = fix_particle(new, s[k:])
            if n:
                out.append(part)
                k += n
            i = k
        s = "".join(out)
    # N세대 → 시즌 N, 세대 → 시즌
    s = re.sub(r"(?<![\d.])(\d+)\s*세대", r"시즌 \1", s)
    s = s.replace("세대", "시즌")
    # 실험체를 세는 '마리' → '명' (야생 동물 이야기는 그대로)
    if "실험체" in s and "동물" not in s:
        s = s.replace("마리", "명")
    return s


def walk(v, file: str, path: str, changes: list):
    if isinstance(v, dict):
        for k in list(v):
            if file == "modifier-type.json" and k == "name":
                continue
            v[k] = walk(v[k], file, f"{path}.{k}" if path else k, changes)
        return v
    if isinstance(v, list):
        return [walk(x, file, f"{path}[{i}]", changes) for i, x in enumerate(v)]
    if isinstance(v, str):
        new = convert(v, file)
        if new != v:
            changes.append((file, path, v, new))
        return new
    return v


def main(argv: list[str]) -> None:
    dry = "--dry-run" in argv
    changes: list = []
    for f in sorted(KO.rglob("*.json")):
        rel = f.relative_to(KO).as_posix()
        if f.name in SKIP_FILES:
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        before = len(changes)
        data = walk(data, f.name, "", changes)
        if len(changes) > before and not dry:
            f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if dry:
            for c in changes[before:]:
                print(f"{rel}:{c[1]}: {c[2]!r} → {c[3]!r}")
    files = len({c[0] for c in changes})
    print(f"{'바꿀' if dry else '바꾼'} 줄 {len(changes)}개 · 파일 {files}개")


if __name__ == "__main__":
    main(sys.argv[1:])
