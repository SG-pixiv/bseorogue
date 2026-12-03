/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 이터널 리턴 맵을 렌더한 전투 배경 (12-03 저녁, docs 4-35)
 *
 * SG PC 에서 블렌더로 지역마다 실험체 발 자리에 맞춘 넓은 카메라 + 발판 + 멀수록 흐리게 렌더한 그림
 * (scripts/er-render/render_battle.py → import_arena.py) 을 도트 배경(images/arenas/<바이옴>_bg) 대신 써요.
 *   assets/er/render/arena/<지역>.webp   1920×1080 = 320×180 칸 × 6 (발판까지 그려져 있어요)
 *   assets/er/render/arena/none.png      투명 1×1 — 도트 발판(<바이옴>_a · _b · _b_1~3)을 지워요
 * 열쇠(<바이옴>_bg 등)는 그대로라 배경을 바꾸는 코드(지역 바뀜 · 타이틀)는 손대지 않아요.
 */
import { BSEO_RENDER_ARENA, BSEO_RENDER_ARENA_K } from "#data/bseorogue/render-arena-manifest";
import Phaser from "phaser";

/** <바이옴>_bg · _a · _b · _b_1~3 (바이옴 키에도 _ 가 있어서 뒤에서부터 맞춰요) */
const ARENA_KEY_RX = /^(.+?)_(bg|a|b|b_[1-3])$/;

export interface BseoArenaFile {
  /** 게임 그림 폴더 기준 경로 */
  readonly file: string;
  /** 배경이면 true (칸 1 = 6px 로 그려요), 발판 · 소품이면 투명 그림 */
  readonly hiRes: boolean;
}

/** "arenas" 폴더 그림 열쇠 → 렌더 배경 파일 (렌더 배경이 없는 바이옴이면 null) */
export function bseoArenaFile(key: string): BseoArenaFile | null {
  const m = ARENA_KEY_RX.exec(key);
  const region = m ? BSEO_RENDER_ARENA[m[1]] : undefined;
  if (!m || !region) {
    return null;
  }
  return m[2] === "bg"
    ? { file: `er/render/arena/${region}.webp`, hiRes: true }
    : { file: "er/render/arena/none.png", hiRes: false };
}

/** 1920×1080 그림을 320×180 칸으로 그리게 (render-art.ts setHiRes 와 같은 방식, 부드럽게 늘리기) */
export function setBseoArenaHiRes(tex: Phaser.Textures.Texture): void {
  // 검사 환경의 가짜 텍스처는 source 가 배열이 아니에요 (12-04 play.test: "tex.source is not iterable")
  if (!Array.isArray(tex?.source) || typeof tex.setFilter !== "function") {
    return;
  }
  for (const source of tex.source) {
    source.resolution = BSEO_RENDER_ARENA_K;
  }
  tex.setFilter(Phaser.Textures.FilterMode.LINEAR);
}
