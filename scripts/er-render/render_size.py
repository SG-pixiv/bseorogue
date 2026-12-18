# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""실험체 크기 배율 → src/data/bseorogue/render-size.ts (12-11 SG "캐릭터 크기도 확인해 평균맞춰 · 작은 캐릭터는 작게 큰 캐릭터는 크게")

렌더는 실험체마다 '서 있기 첫 장 키(무기 · 소품 포함)'를 화면 같은 높이로 맞춰요 (render_er.setup_scene).
그래서 지금은 145cm 레니와 203cm 마커스가 같은 키로 보이고, 창을 위로 든 쇼우 · 칼을 든 데비는 몸이 작게 보여요.
배율 = (ER 공식 키 / 91명 평균 키) × (서 있기 키 ÷ 쉬는 자세 머리 높이) / (91명 가운데 값)
  - 앞: ER 실험체 정보의 키 (l10n CharacterStoryHeight/<번호>)
  - 뒤: 무기를 위로 들어 렌더가 몸을 줄인 만큼은 되돌리고, 웅크린 자세는 그만큼 작게 (measure_heights.py 가 잰 값)
  - 머리 뼈를 못 믿는 실험체(재키: 다른 뼈대 머리)는 가운데 값. 0.75 ~ 1.35 로 묶어요
쓰는 법: python3 -I -B scripts/er-render/render_size.py <l10n-Korean.txt> [heights-1211.tsv] [heights-forms-1217.tsv]

12-17 변신 모습 · 스킨 (BSEO_RENDER_FORM_SIZE): 모습 · 스킨 그림도 서 있기 키(큰 칼 · 악령 손 포함)를 같은 높이로 맞춰서
1 m 당 픽셀이 기본 그림과 달라요 → 그 그림의 서 있기 키 ÷ 기본 그림의 서 있기 키 = 기본 배율에 더 곱할 값 (같은 1 m 가 같은 크기).
머리 높이 비율은 안 써요: 기본 데비는 칼을 들고 웅크려 머리가 낮아서, 서 있는 마를렌이 작아져 버려요.
열쇠 "<번호>" (스킨 1065 …) · "<번호>_<모습>" (65_marlene …), measure-1217.ps1 이 잰 heights-forms-1217.tsv
"""
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src/data/bseorogue/render-size.ts"
LO, HI = 0.75, 1.35


def main():
    l10n = Path(sys.argv[1])
    heights = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("heights-1211.tsv")
    cm = {}
    for line in l10n.read_text(encoding="utf-8").splitlines():
        m = re.match(r"CharacterStoryHeight/(\d+)┃([\d.]+)cm", line.strip())
        if m:
            cm[int(m[1])] = float(m[2])
    codes = {}
    for line in Path(__file__).with_name("characters.tsv").read_text(encoding="utf-8-sig").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].strip().isdigit():
            codes[c[1].strip().lower()] = int(c[0])
    meas = {}
    # 12-18: 자기 무기 실험체(er_glb.OWN_WEAPON_NAMES)는 렌더가 무기를 빼고 몸 키로 맞춰요 → 서 있기 키 대신 몸 키(core_h)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from er_glb import OWN_WEAPON_NAMES

    for line in heights.read_text(encoding="utf-8").splitlines()[1:]:
        c = line.split("\t")
        if c[0] in codes and codes[c[0]] in cm and len(c) > 3 and c[1] != "ERR":
            idle = float(c[2]) if c[0] in OWN_WEAPON_NAMES and c[2] not in ("", "ERR") else float(c[1])
            meas[codes[c[0]]] = (idle, float(c[3]) if c[3] else None)
    ratio = {k: (i / h if h else None) for k, (i, h) in meas.items()}
    good = {k: r for k, r in ratio.items() if r and 0.85 < r < 1.6}
    rmed = st.median(good.values())
    hmean = st.mean(cm[k] for k in meas)
    size = {}
    for k in sorted(meas):
        f = cm[k] / hmean * good.get(k, rmed) / rmed
        size[k] = round(min(HI, max(LO, f)), 3)
    missing = sorted(set(cm) - set(size))
    # 12-17 모습 · 스킨: 같은 실험체 기본 그림(표 "65" · "63")과 몸 크기를 맞추는 배율
    forms_tsv = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).with_name("heights-forms-1217.tsv")
    form_size = {}
    if forms_tsv.exists():
        fr = {}
        for line in forms_tsv.read_text(encoding="utf-8-sig").splitlines()[1:]:
            c = line.split("\t")
            if len(c) > 1 and c[1] not in ("", "ERR"):
                fr[c[0]] = float(c[1])
        for key in sorted(fr, key=lambda x: (int(x.split("_")[0]) % 1000, x)):
            base = str(int(key.split("_")[0]) % 1000)
            if key != base and base in fr:
                form_size[key] = round(min(1.6, max(0.6, fr[key] / fr[base])), 3)
    lines = [
        "/*",
        " * SPDX-FileCopyrightText: 2026 SG",
        " * SPDX-License-Identifier: AGPL-3.0-only",
        " */",
        "",
        "// 자동 생성: scripts/er-render/render_size.py — 손으로 고치지 않아요",
        "",
        "/** ER 실험체 정보의 키 (cm, l10n CharacterStoryHeight) */",
        "export const BSEO_ER_HEIGHT_CM: Readonly<Record<number, number>> = {",
        *(f"  {k}: {cm[k]:g}," for k in sorted(cm)),
        "};",
        "",
        "/**",
        " * 전투 그림 크기 배율 (ER 번호, 1 = 지금 크기). 렌더는 서 있기 키를 다 같게 맞춰서,",
        " * ER 키 · 무기를 든 자세만큼 되돌려 작은 실험체는 작게 · 큰 실험체는 크게 보여요 (12-11 SG)",
        f" * 평균 키 {hmean:.1f}cm · 자세 가운데 값 {rmed:.3f} · {LO} ~ {HI}",
        " */",
        "export const BSEO_RENDER_SIZE: Readonly<Record<number, number>> = {",
        *(f"  {k}: {size[k]}," for k in sorted(size)),
        "};",
        "",
        "/**",
        " * 변신 모습 · 스킨 그림에 더 곱할 배율 (12-17): 그 그림도 서 있기 키(큰 칼 · 악령 손 포함)를 같은 높이로 렌더해서",
        " * 1 m 가 기본 그림과 같은 크기가 되게 (서 있기 키 ÷ 기본 그림 서 있기 키). 열쇠 \"<렌더 번호>\" (스킨) · \"<렌더 번호>_<모습>\", 없으면 1",
        " */",
        "export const BSEO_RENDER_FORM_SIZE: Readonly<Record<string, number>> = {",
        *(f'  "{k}": {v},' for k, v in form_size.items()),
        "};",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{OUT}: {len(size)}명 (평균 {st.mean(size.values()):.3f}, {min(size.values())} ~ {max(size.values())})"
          + (f", 못 잰 실험체 {missing}" if missing else ""))


if __name__ == "__main__":
    main()
