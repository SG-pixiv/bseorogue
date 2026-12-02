# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 루미아 섬 건물 색 텍스처 꺼내기 (12-02 밤, docs 4-34)

이터널 리턴 배경 셰이더는 색을 Texture2D(_MainTex) 대신 텍스처 배열(_TextureArray, Texture2DArray)의 한 장
(_ColorMapIdx 번째)에서 읽어요. 꺼내기 도구(AnimeStudio)는 Texture2DArray 를 못 읽어서 건물에 노멀 맵(분홍)이 칠해졌어요.
AnimeStudio 재질 조사(ER_DUMP_MATS · ER_DUMP_MATS_RAW, animestudio-er-fix.patch 의 ErMatDump.cs)가 남긴
재질 목록 + 텍스처 배열 원본 바이트에서 재질마다 색 그림 한 장을 PNG 로 꺼내요. render_map.py --tex-dir 가 씀.

  python -X utf8 -I -B map_textures.py <materials.tsv> <raw 폴더> <나올 폴더> [--max 2048]

- 텍스처 배열 형식: GraphicsFormat 96 · 97 = BC1(DXT1), 100 · 101 = BC3(DXT5). 장마다 밉맵이 이어져 있고 맨 앞(가장 큰 것)만 써요
- 결과: <나올 폴더>/<재질 이름>.png · index.tsv (재질 · 배열 · 몇 번째 · 크기)
- Pillow 의 bcn 디코더를 써요 (ComfyUI 포터블 파이썬 · 작업 공간 파이썬 둘 다 됨)
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

from PIL import Image

# GraphicsFormat → (BCn 번호, 4x4 칸 하나 바이트)
FORMATS = {96: (1, 8), 97: (1, 8), 100: (3, 16), 101: (3, 16)}
HEADER_INTS = 19


def safe_name(name: str) -> str:
    """윈도 파일 이름에 못 쓰는 글자를 _ 로 (render_map.py 와 같은 규칙)"""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip() or "_"


def read_array(path: Path) -> dict:
    """Texture2DArray 원본 바이트 (유니티 6): 이름 · 형식 · 크기 · 장 수 · 밉 수 · 그림 데이터"""
    d = path.read_bytes()
    n = struct.unpack_from("<i", d, 0)[0]
    name = d[4 : 4 + n].decode("utf-8", "replace")
    o = (4 + n + 3) & ~3
    ints = struct.unpack_from(f"<{HEADER_INTS}i", d, o)
    size = ints[18]
    data = d[o + HEADER_INTS * 4 : o + HEADER_INTS * 4 + size]
    return {
        "name": name,
        "format": ints[2],
        "w": ints[3],
        "h": ints[4],
        "depth": ints[5],
        "mips": ints[6],
        "data": data,
    }


def slice_image(arr: dict, idx: int) -> Image.Image:
    bc, block = FORMATS[arr["format"]]
    per = 0
    mw, mh = arr["w"], arr["h"]
    for _ in range(arr["mips"]):
        per += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * block
        mw, mh = max(1, mw // 2), max(1, mh // 2)
    if per * arr["depth"] != len(arr["data"]):
        raise ValueError(f"크기가 안 맞아요: 장 {per} × {arr['depth']} != {len(arr['data'])}")
    if not 0 <= idx < arr["depth"]:
        raise ValueError(f"{idx} 번째 장이 없어요 (장 {arr['depth']})")
    top = ((arr["w"] + 3) // 4) * ((arr["h"] + 3) // 4) * block
    start = per * idx
    img = Image.frombytes("RGBA", (arr["w"], arr["h"]), arr["data"][start : start + top], "bcn", bc)
    # BC1 도 칸마다 '구멍'(투명)을 가질 수 있어요 (풀 · 나뭇잎). 알파를 실제로 쓰면 RGBA 로 남겨요 (12-03 검은 구멍)
    lo, _ = img.getchannel("A").getextrema()
    return img if lo < 250 else img.convert("RGB")


def read_materials(tsv: Path) -> dict[str, dict]:
    """재질 → {'array': (pathID, 이름), 'idx': _ColorMapIdx}"""
    mats: dict[str, dict] = {}
    for line in tsv.read_text(encoding="utf-8-sig").splitlines():
        c = line.split("\t")
        if len(c) < 4:
            continue
        m = mats.setdefault(c[1], {})
        if c[0] == "tex" and c[2] == "_TextureArray" and len(c) >= 8 and c[5] == "ok" and c[6] == "Texture2DArray":
            m["array"] = (c[3].split(":")[1], c[7])
        elif c[0] == "float" and c[2] == "_ColorMapIdx":
            m["idx"] = int(float(c[3]))
    return mats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tsv", type=Path)
    ap.add_argument("raw", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--max", type=int, default=2048)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    mats = read_materials(args.tsv)
    arrays: dict[str, dict | None] = {}
    rows = ["# 재질\t배열\t몇 번째\t크기"]
    done = skipped = 0
    for mat, info in sorted(mats.items()):
        if "array" not in info or info.get("idx", -1) < 0:
            continue
        path_id, arr_name = info["array"]
        if path_id not in arrays:
            f = args.raw / f"Texture2DArray_{path_id}.bin"
            try:
                arr = read_array(f) if f.exists() else None
            except (OSError, struct.error, UnicodeDecodeError) as e:
                print(f"못 읽음 {f.name}: {e}", flush=True)
                arr = None
            if arr is not None and arr["name"] != arr_name:
                print(f"이름이 달라요 {f.name}: {arr['name']} != {arr_name}", flush=True)
                arr = None
            if arr is not None and arr["format"] not in FORMATS:
                print(f"모르는 형식 {arr['format']}: {arr_name}", flush=True)
                arr = None
            arrays[path_id] = arr
        arr = arrays[path_id]
        if arr is None:
            skipped += 1
            continue
        try:
            img = slice_image(arr, info["idx"])
        except ValueError as e:
            print(f"{mat}: {e}", flush=True)
            skipped += 1
            continue
        if max(img.size) > args.max:
            img = img.resize((args.max * img.width // max(img.size), args.max * img.height // max(img.size)), Image.LANCZOS)
        img.save(args.out / f"{safe_name(mat)}.png", optimize=False, compress_level=3)
        rows.append(f"{mat}\t{arr_name}\t{info['idx']}\t{img.width}x{img.height}")
        done += 1
    (args.out / "index.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"색 그림 {done}개 · 못 한 것 {skipped}개 → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
