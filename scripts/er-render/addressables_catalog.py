# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""블서로그: 이터널 리턴 Addressables 이진 catalog.bin (Addressables 2.x, 머리 0x0DE38942 · 버전 2)을 읽어
"어떤 에셋이 어느 .bundle 에 있는지" JSON 으로 써요. 형식은 nesrak1/AddressablesTools 의 읽기를 따라 했어요.

    python3 -I -B scripts/er-render/addressables_catalog.py <catalog.bin> <out.json>

out.json: [{"key", "id"(에셋 경로 또는 묶음 경로), "provider", "deps"(필요한 .bundle 경로들)}]
예: Char_Eleven_S003 은 Dialogue/Actor(2D 대화 그림) → cc7ca5c1… 묶음 (12-02)
"""

import json
import struct
import sys
from pathlib import Path


class Catalog:
    def __init__(self, data):
        self.d = data
        magic, self.version, self.keys_off = struct.unpack_from("<iiI", data, 0)
        if magic & 0xFFFFFFFF != 0x0DE38942:
            raise SystemExit(
                f"Addressables 이진 catalog 가 아니에요 (머리 {magic & 0xFFFFFFFF:#x})"
            )
        self.locs = {}

    def u32(self, off):
        return struct.unpack_from("<I", self.d, off)[0]

    def basic(self, off, uni):
        n = struct.unpack_from("<i", self.d, off - 4)[0]
        return self.d[off : off + n].decode("utf-16-le" if uni else "latin-1")

    def string(self, enc, sep=""):
        """주소 값의 맨 위 비트 = 유니코드, 다음 비트 = 조각난 문자열(sep 로 이어 붙임)."""
        if enc == 0xFFFFFFFF:
            return None
        uni = bool(enc & 0x80000000)
        off = enc & 0x3FFFFFFF
        if not (enc & 0x40000000 and sep):
            return self.basic(off, uni)
        parts = []
        while True:
            part, nxt = self.u32(off), self.u32(off + 4)
            parts.append(self.string(part))
            if nxt == 0xFFFFFFFF:
                break
            off = nxt
        return sep.join(reversed(parts)) if self.version > 1 else sep.join(parts)

    def offsets(self, enc):
        if enc == 0xFFFFFFFF:
            return []
        n = struct.unpack_from("<i", self.d, enc - 4)[0] // 4
        return list(struct.unpack_from(f"<{n}I", self.d, enc))

    def location(self, off):
        if off not in self.locs:
            key, iid, provider, deps = struct.unpack_from("<IIII", self.d, off)
            self.locs[off] = {
                "key": self.string(key, "/"),
                "id": self.string(iid, "/"),
                "provider": (self.string(provider, ".") or "").split(".")[-1],
                "deps": self.offsets(deps),
            }
        return self.locs[off]

    def rows(self):
        pairs = self.offsets(self.keys_off)
        for i in range(0, len(pairs), 2):
            for off in self.offsets(pairs[i + 1]):
                self.location(off)
        out = []
        for loc in list(self.locs.values()):
            deps = [self.location(x)["id"] for x in loc["deps"]]
            out.append(
                {
                    "key": loc["key"],
                    "id": loc["id"],
                    "provider": loc["provider"],
                    "deps": deps,
                }
            )
        return out


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    cat = Catalog(Path(sys.argv[1]).read_bytes())
    rows = cat.rows()
    Path(sys.argv[2]).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"버전 {cat.version} · 위치 {len(rows)}개 → {sys.argv[2]}")


if __name__ == "__main__":
    main()
