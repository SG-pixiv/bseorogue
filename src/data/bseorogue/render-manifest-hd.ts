/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 자동 생성: scripts/er-render/import_render.py --hd — 손으로 고치지 않아요

/**
 * 선명한 그림(설정 '그림 화질' 높음, assets/er/render/char-hd): ER 번호 → 방향 → 서 있기 첫 장 [dx, dy, w, h, k]
 * (k = 그 묶음의 칸 1 픽셀 수. 보통 6, 한 장 4096 에 안 들어가는 묶음만 조금 작게)
 */
export const BSEO_RENDER_HD: Readonly<
  Record<number, Readonly<Partial<Record<"front" | "back", readonly [number, number, number, number, number]>>>>
> = {};

/** ER 번호 → 선명한 그림이 있는 다른 무기 모습 (앞 · 뒤 둘 다) */
export const BSEO_RENDER_HD_FORMS: Readonly<Record<number, readonly string[]>> = {};
