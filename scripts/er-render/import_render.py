# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
pack_render.py 결과(폴더 또는 pack.zip)를 저장소에 넣어요

  python3 -I -B scripts/er-render/import_render.py <pack 폴더 또는 pack.zip> [--only 30,1] [--skip 8,17]

- <ER번호>_<front|back>.webp · .json → assets/er/render/char/ (더하기 방식: 있는 실험체는 새것으로 바꾸고, 없는 건 그대로)
- 서 있기 첫 장만 따로 <ER번호>_<방향>_still.webp (고르기 · 정보 화면 · 묶음을 받기 전 그림)
- 스킬에 따라 바뀌는 다른 무기 모습 <ER번호>_<방향>_<무기 소문자>.webp · .json (블레어 twinblade 등, 서 있기 첫 장은 안 만들어요)
  --forms 27,31,84,58,78,6,65,63 (기본): 게임에 모습 규칙(weapon-forms.ts)이 있는 실험체 것만 넣어요 (12-04 헤이즈 · 히스이 · 나딘, 12-17 마를렌 · 이안 악령 더함)
- 스킨 진화(12-10 skins-1210): <1000 · 2000 + ER번호>_<방향> — 게임은 진화 단계의 종이면 이 그림, 없으면 기본 스킨 그림
- 목록 src/data/bseorogue/render-manifest.ts (자동 생성, 손으로 고치지 않아요): 실험체 · 방향마다 still 자리
- 출처 assets/er/render/char/sources.json (pack-result.tsv 의 게임 안 이름 · 장 수)
- 검사: JSON 자리 7개 중 idle 필수, 조각이 그림 밖으로 안 나가는지, k 가 모두 같은지
- --skip: 렌더가 잘못된 실험체는 빼요 (넣었던 것도 지워서 팬키트 그림으로 돌아가요). 뺀 이유는 docs 4-33
- --hd (12-10 SG "설정에 화질 · 선명하게"): pack_render.py --k 6 --fit 결과를 assets/er/render/char-hd 에,
  목록 src/data/bseorogue/render-manifest-hd.ts (still 자리 + 묶음마다 k). 보통 그림(char)에 있는 것만 넣어요
  (빼 둔 그림 · 잘못된 렌더가 선명한 쪽에만 들어가지 않게). k 는 묶음마다 달라도 돼요 (4096 에 맞춰 줄인 것)
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "er" / "render" / "char"
MANIFEST = ROOT / "src" / "data" / "bseorogue" / "render-manifest.ts"
NORMAL = OUT
OUT_HD = ROOT / "assets" / "er" / "render" / "char-hd"
MANIFEST_HD = ROOT / "src" / "data" / "bseorogue" / "render-manifest-hd.ts"
HD = False
SLOTS = ("idle", "attack", "q", "w", "e", "r", "death")
VIEWS = ("front", "back")
# <번호>_<방향>[_<다른 무기 모습>]
STEM_RX = re.compile(r"^(\d+)_(front|back)(?:_([a-z0-9]+))?$")
STILL_QUALITY = 82


def read_source(src: Path) -> dict[str, bytes]:
    """폴더나 zip 에서 <번호>_<방향>.webp · .json · pack-result.tsv"""
    files: dict[str, bytes] = {}
    if src.is_file() and src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as z:
            for info in z.infolist():
                name = Path(info.filename).name
                if name.endswith((".webp", ".json", ".tsv")):
                    files[name] = z.read(info)
    else:
        for p in src.iterdir():
            if p.is_file() and p.suffix in (".webp", ".json", ".tsv"):
                files[p.name] = p.read_bytes()
    return files


MAX_SIDE = 4096
PAD = 2
WEBP_QUALITY = 75


def repack(data: dict, sheet: Image.Image) -> tuple[dict, Image.Image]:
    """묶음이 4096 픽셀(그래픽 카드 한계)보다 길면 폭을 넓혀 다시 놓아요 (조각 픽셀 그대로, 12-02 밤 아비게일 · 데비 · 유민 뒤)"""
    keys = sorted({tuple(p[:4]) for ps in data["slots"].values() for p in ps if p[2] > 1 or p[3] > 1}, key=lambda b: -b[3])
    for width in (2560, 3072, 3584, MAX_SIDE):
        spots, x, y, row_h = {}, PAD, PAD, 0
        for b in keys:
            if x + b[2] + PAD > width:
                x, y, row_h = PAD, y + row_h + PAD, 0
            spots[b] = (x, y)
            x += b[2] + PAD
            row_h = max(row_h, b[3])
        height = y + row_h + PAD
        if height <= MAX_SIDE:
            break
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for b, (nx, ny) in spots.items():
        out.paste(sheet.crop((b[0], b[1], b[0] + b[2], b[1] + b[3])), (nx, ny))
    slots = {
        slot: [[*spots[tuple(p[:4])], p[2], p[3], p[4], p[5]] if tuple(p[:4]) in spots else p for p in ps]
        for slot, ps in data["slots"].items()
    }
    used_w = max((nx + b[2] for b, (nx, _) in spots.items()), default=1) + PAD
    return {**data, "slots": slots}, out.crop((0, 0, min(width, used_w), height))


def check(name: str, data: dict, sheet: Image.Image) -> list[str]:
    errors = []
    slots = data.get("slots", {})
    if not slots.get("idle"):
        errors.append(f"{name}: 서 있기(idle) 없음")
    for slot, pieces in slots.items():
        if slot not in SLOTS:
            errors.append(f"{name}: 모르는 자리 {slot}")
        for i, p in enumerate(pieces):
            if len(p) != 6:
                errors.append(f"{name} {slot}[{i}]: 숫자 6개가 아님")
                continue
            x, y, w, h = p[:4]
            if x < 0 or y < 0 or x + w > sheet.width or y + h > sheet.height or w < 1 or h < 1:
                errors.append(f"{name} {slot}[{i}]: 그림 밖 ({p})")
    return errors


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--forms", default="27,31,84,58,78,6,65,63")  # 12-04: 헤이즈 · 히스이 · 나딘 활, 12-17: 마를렌 · 이안 악령 (weapon-forms.ts)
    ap.add_argument("--hd", action="store_true")
    args = ap.parse_args()
    global OUT, HD
    if args.hd:
        OUT, HD = OUT_HD, True
    only = {int(s) for s in args.only.split(",") if s.strip()}
    skip = {int(s) for s in args.skip.split(",") if s.strip()}
    form_codes = {int(s) for s in args.forms.split(",") if s.strip()}
    files = read_source(args.src)
    OUT.mkdir(parents=True, exist_ok=True)
    sources_path = OUT / "sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.exists() else {}
    names = {}
    if "pack-result.tsv" in files:
        for line in files["pack-result.tsv"].decode("utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 4 and cols[0].isdigit():
                names[(int(cols[0]), cols[2])] = (cols[1], int(cols[3]))
    errors: list[str] = []
    added = 0
    for fname in sorted(files):
        m = STEM_RX.match(fname[:-5]) if fname.endswith(".json") else None
        if not m or m[3] == "still":
            continue
        stem = fname[:-5]
        code, view, form = int(m[1]), m[2], m[3]
        # 스킨 진화 그림(1000 · 2000 + ER 번호, 12-10)도 그 실험체에 모습 규칙이 있으면
        if form and code not in form_codes and code % 1000 not in form_codes:
            continue
        # 선명한 그림은 보통 그림이 있는 것만
        if HD and not (NORMAL / f"{stem}.json").exists():
            continue
        if (only and code not in only) or code in skip:
            for old in OUT.glob(f"{code}_{view}*"):
                if code in skip:
                    old.unlink()
            sources.pop(stem, None) if code in skip else None
            continue
        webp = f"{stem}.webp"
        if webp not in files:
            errors.append(f"{stem}: webp 없음")
            continue
        data = json.loads(files[fname])
        sheet = Image.open(io.BytesIO(files[webp])).convert("RGBA")
        errs = check(stem, data, sheet)
        if errs:
            errors.extend(errs)
            continue
        if max(sheet.size) > MAX_SIDE:
            old_size = sheet.size
            data, sheet = repack(data, sheet)
            buf = io.BytesIO()
            sheet.save(buf, "WEBP", quality=WEBP_QUALITY, method=6, alpha_quality=90)
            files[webp] = buf.getvalue()
            print(f"{stem}: {old_size[0]}x{old_size[1]} → {sheet.width}x{sheet.height} (4096 안으로 다시 놓음)")
            if max(sheet.size) > MAX_SIDE:
                # 다시 놓아도 넘으면 렌더가 잘못된 것 (12-10 스킨 진화 로비 무대) → 안 넣어요 (게임은 기본 스킨 그림)
                errors.append(f"{stem}: 그림이 너무 커요 {sheet.width}x{sheet.height}, 안 넣음")
                continue
        (OUT / webp).write_bytes(files[webp])
        (OUT / fname).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        if not form:
            x, y, w, h, _, _ = data["slots"]["idle"][0]
            sheet.crop((x, y, x + w, y + h)).save(OUT / f"{stem}_still.webp", "WEBP", quality=STILL_QUALITY, method=6)
        tsv_view = f"{view}_{form}" if form else view
        game_name, count = names.get((code, tsv_view), (data.get("name", ""), sum(len(v) for v in data["slots"].values())))
        sources[stem] = {"name": game_name, "frames": count, "k": data["k"], "from": "E:/er-render/<이름>/render (render_er.py)"}
        added += 1
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(f"문제 {len(errors)}개 — 아무것도 안 바꾼 건 아니에요: 문제 없는 {added}개는 넣었어요")
    sources_path.write_text(json.dumps(dict(sorted(sources.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_manifest()
    print(f"넣음 {added}개 · 목록 {(MANIFEST_HD if HD else MANIFEST).name}")


def write_manifest() -> None:
    """assets/er/render/char 에 있는 것 전부로 목록을 다시 써요"""
    if HD:
        write_manifest_hd()
        return
    entries: dict[int, dict[str, list[int]]] = {}
    forms: dict[int, dict[str, set[str]]] = {}
    ks = set()
    for j in sorted(OUT.glob("*_*.json")):
        m = STEM_RX.match(j.stem)
        if not m or m[3] == "still" or not (OUT / f"{j.stem}.webp").exists():
            continue
        code, view, form = int(m[1]), m[2], m[3]
        data = json.loads(j.read_text(encoding="utf-8"))
        ks.add(data["k"])
        if form:
            forms.setdefault(code, {}).setdefault(form, set()).add(view)
            continue
        _, _, w, h, dx, dy = data["slots"]["idle"][0]
        entries.setdefault(code, {})[view] = [dx, dy, w, h]
    if len(ks) > 1:
        raise SystemExit(f"k 가 섞였어요: {sorted(ks)} (pack_render.py 를 같은 --k 로 다시)")
    k = ks.pop() if ks else 3
    lines = [
        "/*",
        " * SPDX-FileCopyrightText: 2026 SG",
        " * SPDX-License-Identifier: AGPL-3.0-only",
        " */",
        "",
        "// 자동 생성: scripts/er-render/import_render.py — 손으로 고치지 않아요",
        "",
        "/** 렌더 그림의 게임 칸 1 = 몇 픽셀 */",
        f"export const BSEO_RENDER_K = {k:g};",
        "",
        "/** ER 번호 → 방향 → 서 있기 첫 장 [dx, dy, w, h] (묶음 픽셀, dx · dy = 발 기준점에서 그림 왼쪽 위까지) */",
        "export const BSEO_RENDER: Readonly<",
        '  Record<number, Readonly<Partial<Record<"front" | "back", readonly [number, number, number, number]>>>>',
        "> = {",
    ]
    for code in sorted(entries):
        views = ", ".join(f"{v}: [{', '.join(str(n) for n in entries[code][v])}]" for v in VIEWS if v in entries[code])
        lines.append(f"  {code}: {{ {views} }},")
    lines.append("};")
    lines += [
        "",
        "/** ER 번호 → 스킬에 따라 바뀌는 다른 무기 모습 (앞 · 뒤 둘 다 있는 것만, 규칙은 weapon-forms.ts · 루미 alert 는 lumi-finale.ts) */",
        "export const BSEO_RENDER_FORMS: Readonly<Record<number, readonly string[]>> = {",
    ]
    form_lines = []
    for code in sorted(forms):
        names_ = sorted(f for f, vs in forms[code].items() if set(VIEWS) <= vs and code in entries)
        if names_:
            form_lines.append(f"  {code}: [{', '.join(json.dumps(n) for n in names_)}],")
    if form_lines:
        lines += [*form_lines, "};"]
    else:
        lines[-1] += "};"
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_manifest_hd() -> None:
    """assets/er/render/char-hd 에 있는 것 전부로 render-manifest-hd.ts (still 자리 + 묶음마다 k)"""
    entries: dict[int, dict[str, list[float]]] = {}
    forms: dict[int, dict[str, set[str]]] = {}
    for j in sorted(OUT_HD.glob("*_*.json")):
        m = STEM_RX.match(j.stem)
        if not m or m[3] == "still" or not (OUT_HD / f"{j.stem}.webp").exists():
            continue
        code, view, form = int(m[1]), m[2], m[3]
        data = json.loads(j.read_text(encoding="utf-8"))
        if form:
            forms.setdefault(code, {}).setdefault(form, set()).add(view)
            continue
        _, _, w, h, dx, dy = data["slots"]["idle"][0]
        entries.setdefault(code, {})[view] = [dx, dy, w, h, data["k"]]
    lines = [
        "/*",
        " * SPDX-FileCopyrightText: 2026 SG",
        " * SPDX-License-Identifier: AGPL-3.0-only",
        " */",
        "",
        "// 자동 생성: scripts/er-render/import_render.py --hd — 손으로 고치지 않아요",
        "",
        "/**",
        " * 선명한 그림(설정 '그림 화질' 높음, assets/er/render/char-hd): ER 번호 → 방향 → 서 있기 첫 장 [dx, dy, w, h, k]",
        " * (k = 그 묶음의 칸 1 픽셀 수. 보통 6, 한 장 4096 에 안 들어가는 묶음만 조금 작게)",
        " */",
        "export const BSEO_RENDER_HD: Readonly<",
        '  Record<number, Readonly<Partial<Record<"front" | "back", readonly [number, number, number, number, number]>>>>',
        "> = {",
    ]
    for code in sorted(entries):
        views = ", ".join(
            f"{v}: [{', '.join(f'{n:g}' for n in entries[code][v])}]" for v in VIEWS if v in entries[code]
        )
        lines.append(f"  {code}: {{ {views} }},")
    if entries:
        lines.append("};")
    else:
        lines[-1] += "};"
    lines += [
        "",
        "/** ER 번호 → 선명한 그림이 있는 다른 무기 모습 (앞 · 뒤 둘 다) */",
        "export const BSEO_RENDER_HD_FORMS: Readonly<Record<number, readonly string[]>> = {",
    ]
    form_lines = []
    for code in sorted(forms):
        names_ = sorted(f for f, vs in forms[code].items() if set(VIEWS) <= vs and code in entries)
        if names_:
            form_lines.append(f"  {code}: [{', '.join(json.dumps(n) for n in names_)}],")
    if form_lines:
        lines += [*form_lines, "};"]
    else:
        lines[-1] += "};"
    MANIFEST_HD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--manifest":
        if "--hd" in sys.argv:
            OUT, HD = OUT_HD, True
        write_manifest()
    else:
        main()
    shutil.rmtree(Path(__file__).with_name("__pycache__"), ignore_errors=True)
