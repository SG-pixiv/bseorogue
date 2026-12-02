# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""er_glb.choose_models 규칙 검사 (가짜 폴더). python3 test_er_glb.py — 12-02 91명 1차에서 실패한 경우들"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import er_glb


def mk(d, name, keys, size=100):
    with open(os.path.join(d, name), "wb") as f:
        f.write(b"x" * size)
    with open(os.path.join(d, name[:-4] + ".active.json"), "w", encoding="utf-8") as f:
        json.dump({"meshVisible": {k: True for k in keys}}, f)


CASES = [
    # 실비아: 기본 스킨 로비 모델이 S002 경로 아래에만 → 다른 스킨이라도 통째 모델
    (
        "Silvia",
        [
            (
                "Silvia_01.glb",
                [
                    "V_Silvia_S002/L_Silvia_S002/Silvia_01/Silvia_Body",
                    "L_Silvia_S002/Silvia_01/Silvia_Face",
                    "L_Silvia_S002/Silvia_01/Silvia_Hair",
                ],
                300,
            ),
            (
                "Silvia_01_LOD1.glb",
                [
                    "Silvia_S002/Silvia_01_LOD1/Silvia_01_LOD1",
                    "Silvia_S002/Silvia_01_LOD1/Eye",
                ],
                200,
            ),
            ("Silvia_Body.glb", ["Silvia_Body"], 50),
        ],
        "Silvia_01.glb",
    ),
    # 아이작: 몸이 한 덩어리(메시 1개), 로비는 부위만 → 한 덩어리 몸
    (
        "Isaac",
        [
            ("Isaac_S000_LOD1.glb", ["Isaac/Isaac_S000_LOD1/Isaac_S000_LOD1"], 300),
            (
                "Isaac_000_Body.glb",
                ["V_Isaac/L_Isaac/L_Issac_S000/Isaac_000_Body"],
                100,
            ),
            ("L_Isaac_Chair.glb", ["c"], 100),
            ("Isaac_000_Chair (1).glb", ["c"], 100),
        ],
        "Isaac_S000_LOD1.glb",
    ),
    # 데비: 기본 스킨이 번호 붙은 Debi (3)
    (
        "Debi",
        [
            (
                "Debi.glb",
                [
                    "DebiMarlene_S003/Debi/Debi_S003_Bag_LOD1",
                    "DebiMarlene_S003/Debi/Debi_S003_LOD1",
                ],
                300,
            ),
            (
                "Debi (3).glb",
                [
                    "DebiMarlene_Debi/Debi/Debi_000_LOD1",
                    "DebiMarlene_Debi/Debi/Root/Weapon_R/Wp_Special_Debi_000_LOD1",
                ],
                250,
            ),
            (
                "Debi (1).glb",
                ["DebiMarlene_Debi/Debi/Debi_S002_LOD1", "x/WP_Debi_S002"],
                260,
            ),
            ("Debi_000_Body.glb", ["DebiMarlene/Debi_000_Body"], 90),
        ],
        "Debi (3).glb",
    ),
    # 일레븐: 로비 고화질 > 게임 안 > 다른 스킨 로비
    (
        "Eleven",
        [
            (
                "Eleven_01.glb",
                [
                    "L_Eleven/Eleven_01/Eleven_000_Body",
                    "L_Eleven/Eleven_01/Face",
                    "L_Eleven/Eleven_01/Hair",
                ],
                300,
            ),
            (
                "Eleven_S000_LOD.glb",
                ["Eleven/Eleven_S000_LOD/Body", "Eleven/Eleven_S000_LOD/Eye"],
                400,
            ),
            (
                "L_Eleven_S004.glb",
                ["L_Eleven_S004/a", "L_Eleven_S004/b", "c", "d"],
                900,
            ),
        ],
        "Eleven_01.glb",
    ),
    # 재키: 같은 모델 사본 (1) 보다 원본
    (
        "Jackie",
        [
            (
                "Jackie_01.glb",
                [
                    "L_Jackie/Jackie_01/Jackie_Body",
                    "L_Jackie/Jackie_01/Jackie_Face",
                    "L_Jackie/Jackie_01/Jackie_Hair",
                ],
                300,
            ),
            (
                "Jackie_01 (1).glb",
                [
                    "L_Jackie/Jackie_01/Jackie_Body",
                    "L_Jackie/Jackie_01/Jackie_Face",
                    "L_Jackie/Jackie_01/Jackie_Hair",
                ],
                300,
            ),
            (
                "Jackie_001_LOD1.glb",
                ["Jackie/Jackie_001_LOD1/LOD1", "Jackie/Jackie_001_LOD1/Eye"],
                500,
            ),
        ],
        "Jackie_01.glb",
    ),
]

for name, files, expect in CASES:
    d = tempfile.mkdtemp()
    for f, keys, size in files:
        mk(d, f, keys, size)
    body, _ = er_glb.choose_models(d, name, "S000")
    got = os.path.basename(body) if body else None
    assert got == expect, f"{name}: {got} (expected {expect})"
print("er_glb 몸 고르기 검사 통과")
