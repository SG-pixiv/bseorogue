# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
렌더 그림(1024px 한 장씩) → 게임에 넣을 그림 묶음 (실험체 · 방향마다 WebP 한 장 + JSON)

  python pack_render.py <E:\\er-render> <나올 폴더> [--only eleven,jackie] [--k 3] [--quality 80]

- 실험체 폴더마다 render/frames.json (자리 · 장 수) 과 render/<front|back>/<자리>/NN.png 를 읽어요
- 줄이기: 게임 칸 1 = k 픽셀. 서 있을 때 키(렌더 1024/1.8 ≈ 569px)를 앞 80 · 뒤 90 칸에 맞춰요
  (팬키트 그림과 같은 키, placeholder-art.ts 의 FRONT_MAX_H · BACK_MAX_H)
- 발 기준점: 서 있기 첫 장에서 보이는 부분 맨 아래 줄 · 발 쪽(아래 15%) 가운데. 모든 장이 같은 기준점
- 발밑 그림자(반투명 타원)를 그림 뒤에 같이 그려요 (게임은 셰이더 그림자를 끄고 있어요)
- 장마다 보이는 부분만 잘라 한 장에 줄줄이 붙여요 (WebP, 투명). 빈 장은 [0, 0, 1, 1, 0, 0]
- JSON: {"v": 1, "k": k, "slots": {"idle": [[x, y, w, h, dx, dy], ...], ...}}
  x · y · w · h = 묶음 그림 안 자리, dx · dy = 그 조각 왼쪽 위가 발 기준점에서 떨어진 거리 (모두 묶음 픽셀)
- 실험체 번호는 scripts/characters.tsv (ER번호 · 게임 안 이름), 나오는 파일 <ER번호>_<front|back>.webp · .json
- 스킨 진화(12-10): 폴더 <이름>_s1 · <이름>_s2 (E:\\er-render\\skins) → 번호 1000 · 2000 + ER 번호
- 결과 요약 pack-result.tsv · 한눈에 보기 preview/<ER번호>.png (idle · 자리마다 가운데 장)
- 12-10 SG "설정에 화질 · 선명하게" (선명한 그림 char-hd):
    --k 6 --fit   4096 에 안 들어가는 묶음만 k 를 0.25 씩 낮춰 맞춰요 (3 아래로는 안 내려요 → 그래도 넘으면 건너뜀)
    --jobs N      실험체 · 방향을 N 개씩 동시에 (기본 1). 안 되면 하나씩으로 돌아가요
    --no-preview  한눈에 보기 안 만들기
    --zip <앞이름> --zip-mb 300   결과를 300MB 안쪽 zip 여러 개로 (<앞이름>-01.zip …, 그림 · JSON 은 같은 zip 에)

ComfyUI 포터블 파이썬(Pillow · numpy 있음)으로도, 작업 공간 파이썬으로도 똑같이 돌아요.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from er_glb import FRAME_IGNORE  # noqa: E402

SLOTS = ("idle", "attack", "q", "w", "e", "r", "death")
# SG 12-03 11:10 "실험체 크기를 전체적으로 조금만 줄여서" → 적(앞) 80 → 70칸, 내 쪽(뒤) 90 → 95칸 (render_battle.py 와 같게)
VIEW_H = {"front": 70, "back": 95}
# render_er.py: 한 장에 키의 1.8배 → 1024 / 1.8
RENDER_UNIT = 1024 / 1.8
SOLID = 16
# 스킨 진화 그림 번호 = 단계 × 1000 + ER 번호 (render-art.ts BSEO_SKIN_RENDER_STEP 과 같게)
SKIN_CODE_STEP = 1000
PAD = 2
SHADOW_ALPHA = 0.42  # 가운데 진하기 (가장자리로 옅어져요, 12-10)
SHADOW_H = 6  # 칸 (가장 얇을 때)
SHADOW_RATIO = 0.3  # 그림자 높이 / 폭 (카메라가 18° 로 내려다봐요)
ATLAS_W = 2048
MAX_SIDE = 4096


def load_codes(root: Path) -> dict[str, int]:
    """characters.tsv: 게임 안 이름(소문자) → ER 번호 (+ extras.tsv 보스 · 야생동물 9xx)"""
    out: dict[str, int] = {}
    for name in ("characters.tsv", "extras.tsv"):
        for p in (root / "scripts" / name, Path(__file__).with_name(name)):
            if p.exists():
                for line in p.read_text(encoding="utf-8-sig").splitlines():
                    if not line.strip() or line.startswith("#"):
                        continue
                    cols = line.split("\t")
                    if len(cols) >= 2 and cols[0].strip().isdigit():
                        out[cols[1].strip().lower()] = int(cols[0])
                break
    if not out:
        raise SystemExit("characters.tsv 를 못 찾았어요")
    return out


def frame_scale(name: str) -> float:
    """render_er.py 가 화면을 넓힌 실험체(er_glb.FRAME_IGNORE, 12-11 샬럿 후광 1.15배)는 그만큼 크게 묶어서
    몸 크기가 다른 실험체와 같게 (스킨 진화 폴더 <이름>_s1 도 같은 배수)"""
    return FRAME_IGNORE.get(re.sub(r"_s[12]$", "", name.lower()), (None, 1.0))[1]


def load_heights(root: Path) -> dict[str, float]:
    """extras.tsv 넷째 칸: 키 배율 (실험체 키 = 1, 12-04 닭 0.45 · 곰 1.05 …). 없으면 1"""
    for p in (root / "scripts" / "extras.tsv", Path(__file__).with_name("extras.tsv")):
        if p.exists():
            out = {}
            for line in p.read_text(encoding="utf-8-sig").splitlines():
                cols = line.split("\t")
                if line.strip() and not line.startswith("#") and len(cols) >= 4 and cols[0].strip().isdigit():
                    out[cols[1].strip().lower()] = float(cols[3])
            return out
    return {}


def solid_bbox(alpha: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(alpha > SOLID)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


# 12-17 SG "렌더 제대로 땅에붙어있는지 확인": 땅에 닿은 무기 · 소품(매그너스 망치 · 츠바메 수박 · 니키 인형 …)이
# 발과 같이 '땅에 닿은 칸'으로 잡혀서 발 기준점 · 그림자가 발과 무기 사이로 갔어요 (게임에서 매그너스가 발판 옆에 섬).
# (폴더 이름, 방향) → 그 쪽 맨 끝 '땅에 닿은 덩어리'를 빼요 (덩어리가 둘 이상일 때만). 서 있기 첫 장을 눈으로 보고 정했어요
ANCHOR_DROP = {
    ("magnus", "front"): "left",
    ("magnus", "back"): "right",
    ("magnus_s1", "front"): "left",
    ("magnus_s1", "back"): "right",
    ("tsubame_s2", "back"): "left",
    ("nicky_s2", "front"): "right",
    ("alonso_s1", "front"): "right",
    ("eleven_s2", "back"): "right",
    ("adela_s2", "front"): "left",
    ("darko", "front"): "right",
    ("darko_s1", "front"): "right",
    ("darko_s2", "front"): "right",
    # 12-18 SG "적팀으로나오는애들도 중간에안서있는애들이많은데": 앞뒤로 벌린 두 발 중 앞발만 '땅'으로 잡혀서 기준점이
    # 한쪽 발에 있었어요 (35° 로 내려다보면 뒷발이 띠 위쪽에 와요). "loose" = 띠 아래 3/4 까지 내려온 칸을 다 발로
    ("markus", "front"): "loose",
    ("markus_s2", "front"): "loose",
    ("luke", "front"): "loose",
    ("luke", "back"): "loose",
    ("luke_s1", "front"): "loose",
    ("luke_s1", "back"): "loose",
    ("luke_s2", "front"): "loose",
    ("luke_s2", "back"): "loose",
    ("nadine_s2", "front"): "loose",
    ("arda_s1", "front"): "loose",
    # 소품이 발에 붙어 덩어리가 안 나뉘는 것: "x:<몸 덩어리 폭 비율>" 로 발 자리를 직접 (서 있기 첫 장을 눈으로 봄)
    ("tsubame_s2", "front"): "x:0.40",  # 수박
    ("lyanh_s2", "front"): "x:0.17",  # 바닥의 빨간 잔
    # 카티야 진화1 앞(연습 인형)은 12-18 er_glb.JUNK_RX 로 인형을 빼고 다시 렌더해서 따로 안 고쳐요 (anchor-1218)
}


def anchor_of(img: Image.Image, drop: str = "") -> tuple[float, float, float]:
    """서 있기 첫 장의 발 기준점 (렌더 픽셀): 발 가운데 x, 발이 땅에 닿는 가운데 y, 발 폭.
    12-10 SG "렌더링된 모델이 좀 붕 떠있는거처럼 보이는 문제": 예전에는 가장 아래 픽셀(앞발 끝)을 기준으로
    그림자를 그 아래까지 깔아서, 비스듬히 내려다보는 그림에서 뒷발 · 몸이 그림자 위에 떠 보였어요.
    맨 아래 15% 띠에서 칸(세로줄)마다 가장 아래 픽셀을 보고, 띠 아래쪽 절반까지 내려온 칸(= 땅에 닿은 발)들의
    가장 앞 · 가장 뒤 가운데를 땅 높이로 써요 (두 발 · 네 발이 앞뒤로 벌어져 있어도 그 가운데).
    drop = "left" · "right" (ANCHOR_DROP): 땅에 닿은 칸을 덩어리(키의 6% 넘게 떨어지면 다른 덩어리)로 나눠 그 쪽 맨 끝
    덩어리(무기 · 소품)를 빼요. 덩어리가 하나뿐이면(방망이 끝처럼 발보다 낮은 것만 띠에 들어옴) 그 칸들을 지우고 다시 봐요 (3번까지)"""
    a = np.asarray(img.getchannel("A")).copy()
    loose = drop == "loose"
    x_frac = float(drop[2:]) if drop.startswith("x:") else None
    if loose or x_frac is not None:
        drop = ""
    for _ in range(4):
        box = solid_bbox(a)
        if box is None:
            return img.width / 2, img.height * 0.88, img.width * 0.1
        _, y0, _, y1 = box
        band = max(2, round((y1 - y0) * 0.15))
        top = y1 - band
        region = a[top:y1] > SOLID
        cols = np.nonzero(region.any(axis=0))[0]
        # 칸마다 가장 아래 픽셀 (띠 안 줄 번호)
        bottoms = band - 1 - np.argmax(region[::-1, cols], axis=0)
        reach = band // 4 if loose else band // 2
        feet = cols[bottoms >= reach]
        feet_bottoms = bottoms[bottoms >= reach]
        if len(feet) == 0:
            feet, feet_bottoms = cols, bottoms
        if not drop:
            break
        cuts = np.nonzero(np.diff(feet) > max(3, (y1 - y0) * 0.06))[0]
        if len(cuts) > 0:
            keep = slice(cuts[0] + 1, None) if drop == "left" else slice(None, cuts[-1] + 1)
            feet, feet_bottoms = feet[keep], feet_bottoms[keep]
            break
        # 덩어리 하나 = 띠에 무기 끝만: 그 칸들(과 바깥쪽)을 지우고 다시
        if drop == "left":
            a[:, : int(feet.max()) + 2] = 0
        else:
            a[:, int(feet.min()) - 1 :] = 0
    left, right = int(feet.min()), int(feet.max()) + 1
    ground = top + (int(feet_bottoms.max()) + int(feet_bottoms.min())) / 2 + 1
    if x_frac is not None:
        bx0, _, bx1, _ = solid_bbox(a)
        cx = bx0 + (bx1 - bx0) * x_frac
        width = min(right - left, (bx1 - bx0) * 0.25)
        return cx, float(ground), float(width)
    return (left + right) / 2, float(ground), float(right - left)


def shrink(img: Image.Image, scale: float) -> Image.Image:
    """투명 가장자리가 검게 번지지 않게 곱한 알파로 줄여요"""
    w = max(1, round(img.width * scale))
    h = max(1, round(img.height * scale))
    return img.convert("RGBa").resize((w, h), Image.Resampling.LANCZOS).convert("RGBA")


def with_shadow(img: Image.Image, cx: float, cy: float, w: float, k: float) -> Image.Image:
    """발밑 그림자를 그림 뒤에. 12-10: 납작한 띠(높이 6칸 고정) 대신 땅을 18° 로 내려다본 타원(폭의 0.3)에
    가운데가 진하고 가장자리로 갈수록 옅어지는 그림자 — 발이 땅에 닿아 보이게"""
    rx = w / 2
    ry = max(SHADOW_H * k / 2, rx * SHADOW_RATIO)
    x0, x1 = max(0, int(cx - rx) - 1), min(img.width, int(cx + rx) + 2)
    y0, y1 = max(0, int(cy - ry) - 1), min(img.height, int(cy + ry) + 2)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    if x1 > x0 and y1 > y0:
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        r2 = ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2
        alpha = np.clip(1.0 - r2, 0.0, 1.0) ** 0.7 * (255 * SHADOW_ALPHA)
        patch = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        patch[..., 3] = alpha.astype(np.uint8)
        shadow.paste(Image.fromarray(patch, "RGBA"), (x0, y0))
    shadow.alpha_composite(img)
    return shadow


def pack(pieces: list[Image.Image | None], width: int = ATLAS_W) -> tuple[list[tuple[int, int, int, int]], int]:
    """키 큰 것부터 줄(선반)에 놓기. 빈 장은 맨 왼쪽 위 투명 1칸"""
    spots: list[tuple[int, int, int, int]] = [(0, 0, 1, 1)] * len(pieces)
    order = sorted((i for i, p in enumerate(pieces) if p is not None), key=lambda i: -pieces[i].height)
    x, y, row_h = PAD + 1 + PAD, PAD, 0
    for i in order:
        p = pieces[i]
        if x + p.width + PAD > width:
            x, y, row_h = PAD, y + row_h + PAD, 0
        spots[i] = (x, y, p.width, p.height)
        x += p.width + PAD
        row_h = max(row_h, p.height)
    return spots, y + row_h + PAD


# 12-17 SG "닭이랑 기타 야생동물들 렌더링 확인": 날아 있는 동물은 서 있기 첫 장 맨 아래가 땅이 아니에요.
# 박쥐는 땅에서 0.56 m 떠 있어서(glb 서 있기 자세) 발 기준점 · 그림자를 몸 밑에 두면 쓰러질 때 · 덮칠 때 땅 밑으로
# 키의 1.3 배까지 들어갔어요 → 이 자리 마지막 장(땅에 누운 모습)의 땅 높이를 기준점으로 (가로 가운데는 서 있기 그대로)
GROUND_SLOT = {"wild_bat": "death"}


def ground_y_of(render: Path, view: str, slot: str) -> float | None:
    """그 자리 마지막 장에서 땅에 닿은 높이 (렌더 픽셀, anchor_of 와 같은 방법)"""
    files = sorted((render / view / slot).glob("[0-9][0-9].png"))
    if not files:
        return None
    return anchor_of(Image.open(files[-1]).convert("RGBA"))[1]


def pack_view(
    render: Path,
    view: str,
    slots: list[tuple[str, int]],
    k: float,
    height: float = 1.0,
    ground_slot: str = "",
    drop: str = "",
) -> tuple[Image.Image, dict]:
    scale = k * VIEW_H[view] * height / RENDER_UNIT
    idle0 = Image.open(render / view / "idle" / "00.png").convert("RGBA")
    ax, ay, foot_w = anchor_of(idle0, drop)
    if ground_slot:
        gy = ground_y_of(render, view, ground_slot)
        if gy is not None and gy > ay:
            ay = gy
    ax, ay = ax * scale, ay * scale
    shadow_w = min(64, max(20, foot_w * scale / k + 10)) * k
    pieces: list[Image.Image | None] = []
    offsets: list[tuple[float, float]] = []
    names: list[tuple[str, int]] = []
    for slot, count in slots:
        for n in range(count):
            f = render / view / slot / f"{n:02d}.png"
            names.append((slot, n))
            if not f.exists():
                pieces.append(None)
                offsets.append((0, 0))
                continue
            im = with_shadow(shrink(Image.open(f).convert("RGBA"), scale), ax, ay, shadow_w, k)
            box = solid_bbox(np.asarray(im.getchannel("A")))
            if box is None:
                pieces.append(None)
                offsets.append((0, 0))
                continue
            x0, y0, x1, y1 = box
            pieces.append(im.crop((max(0, x0 - 1), max(0, y0 - 1), min(im.width, x1 + 1), min(im.height, y1 + 1))))
            offsets.append((max(0, x0 - 1) - ax, max(0, y0 - 1) - ay))
    # 그래픽 카드 한계 4096: 키가 넘으면 폭을 넓혀서 다시 (12-02 밤 아비게일 · 데비 · 유민 뒤 4222~4454)
    for width in (ATLAS_W, 2560, 3072, 3584, MAX_SIDE):
        spots, height = pack(pieces, width)
        if height <= MAX_SIDE:
            break
    sheet = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    out: dict[str, list[list[int]]] = {}
    for (slot, _), p, spot, (dx, dy) in zip(names, pieces, spots, offsets, strict=True):
        if p is not None:
            sheet.paste(p, spot[:2])
            out.setdefault(slot, []).append([*spot, round(dx), round(dy)])
        else:
            out.setdefault(slot, []).append([0, 0, 1, 1, 0, 0])
    used_w = max((s[0] + s[2] for s in spots), default=1) + PAD
    sheet = sheet.crop((0, 0, min(width, used_w), height))
    return sheet, {"v": 1, "k": k, "slots": out}


MIN_FIT_K = 3.0


def pack_fit(
    render: Path,
    view: str,
    slots: list[tuple[str, int]],
    k: float,
    height: float,
    fit: bool,
    ground_slot: str = "",
    drop: str = "",
):
    """--fit: 4096 을 넘으면 넘친 만큼 k 를 낮춰(0.25 칸) 다시 묶어요. 3 아래로는 안 내려가요"""
    sheet, data = pack_view(render, view, slots, k, height, ground_slot, drop)
    tries = 0
    while fit and (sheet.height > MAX_SIDE or sheet.width > MAX_SIDE) and k > MIN_FIT_K and tries < 8:
        ratio = math.sqrt(0.94 * MAX_SIDE * MAX_SIDE / (sheet.width * sheet.height))
        nk = max(MIN_FIT_K, math.floor(k * min(ratio, 0.97) * 4) / 4)
        if nk >= k:
            nk = max(MIN_FIT_K, k - 0.25)
        k = nk
        sheet, data = pack_view(render, view, slots, k, height, ground_slot, drop)
        tries += 1
    return sheet, data


def pack_job(job: dict) -> dict:
    """실험체 한 명 · 한 방향 묶기 (따로 돌 수 있게 경로 · 숫자만 받아요)"""
    render, view, label = Path(job["render"]), job["view"], job["label"]
    out = Path(job["out"])
    t = time.time()
    name = job["name"].lower()
    # 무기 모습(forms) 그림은 기본과 무기가 달라서 고르지 않아요 (label 이 방향 그대로일 때만)
    drop = ANCHOR_DROP.get((name, view), "") if label == view else ""
    sheet, data = pack_fit(
        render, view, job["slots"], job["k"], job["height"], job["fit"], GROUND_SLOT.get(name, ""), drop
    )
    res = {"code": job["code"], "name": job["name"], "label": label, "i": job["i"], "n": job["n"]}
    if sheet.height > MAX_SIDE or sheet.width > MAX_SIDE:
        # 폭을 다 넓혀도 4096 을 넘으면 그림이 잘못된 것 (12-10 헤이즈 진화 1 뒤 3089x15842: 큰 물건이 같이 그려짐)
        res.update(row=f"{job['code']}\t{job['name']}\t{label}\t0\t{sheet.width}x{sheet.height}\ttoo-big\t0",
                   msg=f"그림이 너무 커요 {sheet.width}x{sheet.height} (렌더 확인), 건너뜀", preview=None)
        return res
    data["name"] = job["name"]
    webp = out / f"{job['code']}_{label}.webp"
    sheet.save(webp, "WEBP", quality=job["quality"], method=6, alpha_quality=90)
    (out / f"{job['code']}_{label}.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    n = sum(len(v) for v in data["slots"].values())
    kb = webp.stat().st_size // 1024
    k_note = "" if data["k"] == job["k"] else f" (k {data['k']:g})"
    res.update(
        row=f"{job['code']}\t{job['name']}\t{label}\t{n}\t{sheet.width}x{sheet.height}\t{kb}\t{time.time() - t:.0f}",
        msg=f"{n}장 {sheet.width}x{sheet.height} {kb}KB{k_note}",
        preview=None if job["no_preview"] else preview(sheet, data, f"{job['code']} {label}"),
    )
    return res


def write_zips(out: Path, prefix: Path, limit_mb: float) -> list[Path]:
    """묶음(webp + json)을 limit_mb 안쪽 zip 여러 개로. 같은 그림의 webp · json 은 같은 zip. 압축은 안 해요(WebP)"""
    stems: dict[str, list[Path]] = {}
    for f in sorted(out.iterdir()):
        if f.is_file() and f.suffix in (".webp", ".json"):
            stems.setdefault(f.stem, []).append(f)
    zips: list[Path] = []
    cur: zipfile.ZipFile | None = None
    size = 0.0
    for stem in sorted(stems, key=lambda s: (int(s.split("_")[0]) if s.split("_")[0].isdigit() else 0, s)):
        files = stems[stem]
        add = sum(f.stat().st_size for f in files) / 1e6
        if cur is None or size + add > limit_mb:
            if cur:
                cur.close()
            zips.append(prefix.with_name(f"{prefix.name}-{len(zips) + 1:02d}.zip"))
            cur = zipfile.ZipFile(zips[-1], "w", zipfile.ZIP_STORED)
            size = 0.0
            if len(zips) == 1 and (out / "pack-result.tsv").exists():
                cur.write(out / "pack-result.tsv", "pack-result.tsv")
            # 12-18: 그림마다 1 m 크기 · 뼈 키 (render_er.py actions.txt 의 frame 줄 → render_size.py 크기 표)
            if len(zips) == 1 and (out / "frames.tsv").exists():
                cur.write(out / "frames.tsv", "frames.tsv")
        for f in files:
            cur.write(f, f.name)
        size += add
    if cur:
        cur.close()
    return zips


def preview(sheet: Image.Image, data: dict, title: str) -> Image.Image:
    """자리마다 가운데 장 한 줄 (어두운 바탕)"""
    k = data["k"]
    cw, ch = round(150 * k), round(130 * k)
    img = Image.new("RGBA", (cw * len(data["slots"]), ch), (52, 62, 84, 255))
    d = ImageDraw.Draw(img)
    for i, (slot, frames) in enumerate(data["slots"].items()):
        x, y, w, h, dx, dy = frames[len(frames) // 2]
        piece = sheet.crop((x, y, x + w, y + h))
        ox, oy = i * cw + cw // 2, ch - round(12 * k)
        img.alpha_composite(piece, (ox + dx, oy + dy)) if ox + dx >= 0 and oy + dy >= 0 else None
        d.text((i * cw + 6, 6), f"{title} {slot}", fill=(255, 255, 255, 255))
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--k", type=float, default=3.0)
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--zip", type=Path, default=None)
    ap.add_argument("--zip-mb", type=float, default=300)
    args = ap.parse_args()
    codes = load_codes(args.root)
    heights = load_heights(args.root)
    only = {s.strip().lower() for s in args.only.split(",") if s.strip()}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "preview").mkdir(exist_ok=True)
    rows = ["# ER번호\t이름\t방향\t장 수\t묶음 크기\tKB\t걸린 초"]
    dirs = sorted(p for p in args.root.iterdir() if (p / "render" / "frames.json").exists())
    jobs: list[dict] = []
    frame_rows: list[str] = ["# 그림 번호\t모습\t폴더\tframe (render_er.py)"]
    for i, cdir in enumerate(dirs, 1):
        name = cdir.name.lower()
        if only and name not in only:
            continue
        code = codes.get(name)
        height = heights.get(name, 1.0) * frame_scale(name)
        # 스킨 진화 렌더 (12-10 skins-1210.ps1): E:\er-render\skins\<이름>_s1 · _s2 → 1000 · 2000 + ER 번호
        sm = re.match(r"^(.+)_s([12])$", name)
        if code is None and sm and sm.group(1) in codes:
            code = int(sm.group(2)) * SKIN_CODE_STEP + codes[sm.group(1)]
            height = heights.get(sm.group(1), 1.0) * frame_scale(name)
        if code is None:
            print(f"[{i}/{len(dirs)}] {name}: characters.tsv 에 없어요, 건너뜀", flush=True)
            continue
        # 기본 무기 + 스킬에 따라 바뀌는 다른 무기 (run-character.ps1 이 render\\forms\\<무기>\\ 에 렌더, 블레어 TwinBlade 등)
        renders = [(cdir / "render", "")]
        forms_dir = cdir / "render" / "forms"
        if forms_dir.is_dir():
            renders += [
                (d, re.sub(r"[^a-z0-9]", "", d.name.lower()))
                for d in sorted(forms_dir.iterdir())
                if (d / "frames.json").exists()
            ]
        for render, form in renders:
            act = render / "actions.txt"
            if act.exists():
                for line in act.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.startswith("frame\t"):
                        frame_rows.append(f"{code}\t{form}\t{cdir.name}\t" + line.split("\t", 1)[1])
            frames = json.loads((render / "frames.json").read_text(encoding="utf-8"))
            for view in ("front", "back"):
                label = f"{view}_{form}" if form else view
                slots = [(s["slot"], int(s["count"])) for s in frames["views"].get(view, []) if s["slot"] in SLOTS]
                if not any(s == "idle" for s, _ in slots) or not (render / view / "idle" / "00.png").exists():
                    print(f"[{i}/{len(dirs)}] {name} {label}: 서 있기 그림이 없어요, 건너뜀", flush=True)
                    continue
                jobs.append(
                    {
                        "render": str(render), "view": view, "label": label, "slots": slots, "k": args.k,
                        "height": height, "fit": args.fit, "quality": args.quality, "out": str(args.out),
                        "code": code, "name": cdir.name, "i": i, "n": len(dirs), "no_preview": args.no_preview,
                    }
                )
    previews: dict[int, list] = {}
    done = 0

    def took(res: dict) -> None:
        nonlocal done
        done += 1
        rows.append(res["row"])
        print(f"[{res['i']}/{res['n']}] ({done}/{len(jobs)}) {res['name']} {res['label']}: {res['msg']}", flush=True)
        if res.get("preview") is not None:
            previews.setdefault(res["code"], []).append((res["label"], res["preview"]))
        (args.out / "pack-result.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    left = jobs
    finished: set[int] = set()
    if args.jobs > 1 and len(jobs) > 1:
        try:
            with ProcessPoolExecutor(max_workers=args.jobs) as ex:
                futs = {ex.submit(pack_job, j): n for n, j in enumerate(jobs)}
                for f in as_completed(futs):
                    took(f.result())
                    finished.add(futs[f])
            left = []
        except Exception as e:  # noqa: BLE001 — 여러 개 동시에가 안 되는 파이썬이면 하나씩
            print(f"동시에 묶기가 멈췄어요 ({type(e).__name__}: {e}) → 남은 것을 하나씩", flush=True)
            left = [j for n, j in enumerate(jobs) if n not in finished]
    for job in left:
        took(pack_job(job))
    for code, items in previews.items():
        prev = [p for _, p in sorted(items, key=lambda x: x[0])]
        img = Image.new("RGBA", (max(p.width for p in prev), sum(p.height for p in prev)))
        y = 0
        for p in prev:
            img.paste(p, (0, y))
            y += p.height
        img.convert("RGB").resize((img.width // 2, img.height // 2)).save(args.out / "preview" / f"{code}.jpg", quality=80)
    (args.out / "frames.tsv").write_text("\n".join(frame_rows) + "\n", encoding="utf-8")
    if args.zip:
        for z in write_zips(args.out, args.zip, args.zip_mb):
            print(f"zip {z.name} {z.stat().st_size / 1e6:.1f}MB", flush=True)
    print("Done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
