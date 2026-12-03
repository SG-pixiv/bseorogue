/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 자동 생성: scripts/er-render/import_arena.py — 손으로 고치지 않아요

/** 렌더 전투 배경의 게임 칸 1 = 몇 픽셀 (1920×1080 = 320×180 칸) */
export const BSEO_RENDER_ARENA_K = 6;

/** 바이옴 키 → 지역 (assets/er/render/arena/<지역>.webp). 여기 없는 바이옴은 도트 배경 그대로 */
export const BSEO_RENDER_ARENA: Readonly<Record<string, string>> = {
  abyss: "lab",
  badlands: "gas",
  beach: "beach",
  cave: "warehouse",
  construction_site: "factory",
  desert: "beach",
  dojo: "police",
  end: "lab",
  factory: "factory",
  fairy_cave: "hospital",
  forest: "forest",
  grass: "stream",
  graveyard: "cemetery",
  ice_cave: "warehouse",
  island: "beach",
  jungle: "forest",
  laboratory: "lab",
  lake: "pond",
  meadow: "school",
  metropolis: "uptown",
  mountain: "temple",
  plains: "archery",
  power_plant: "factory",
  rockycoast: "harbor",
  ruins: "chapel",
  sea: "harbor",
  seabed: "barge",
  slum: "alley",
  snowy_forest: "hotel",
  space: "lab",
  swamp: "pond",
  tall_grass: "forest",
  temple: "temple",
  town: "alley",
  volcano: "fire",
  wasteland: "cemetery",
  well: "pond",
};
