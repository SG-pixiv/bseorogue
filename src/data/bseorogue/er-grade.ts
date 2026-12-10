/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { ModifierTier } from "#enums/modifier-tier";

/**
 * 보상 등급 → 이터널 리턴 아이템 등급 이름 (12-11 SG "라운드 클리어 후 나오는 아이템도 이리템으로").
 * 색은 `getModifierTierTextTint` (src/ui/text.ts). 이름은 er-data `l10n-Korean.txt` 의 ItemGrade/<등급>
 */
export const BSEO_ER_GRADE_NAME: Readonly<Record<ModifierTier, string>> = {
  [ModifierTier.COMMON]: "일반",
  [ModifierTier.GREAT]: "고급",
  [ModifierTier.ULTRA]: "희귀",
  [ModifierTier.ROGUE]: "영웅",
  [ModifierTier.MASTER]: "전설",
  [ModifierTier.LUXURY]: "초월",
};

/** 등급 이름 (없는 등급이면 빈 글자) */
export function bseoErGradeName(tier: ModifierTier | undefined): string {
  return tier === undefined ? "" : (BSEO_ER_GRADE_NAME[tier] ?? "");
}
