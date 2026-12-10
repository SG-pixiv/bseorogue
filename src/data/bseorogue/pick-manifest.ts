/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 자동 생성: scripts/er-render/import_pick.py — 손으로 고치지 않아요

/**
 * ER 번호 → 고르기 화면 한 장(얼굴 쪽에서 찍은 서 있기, <번호>_pick_still.webp) [dx, dy, w, h].
 * 뜻은 render-manifest 의 still 과 같아요 (칸 1 = BSEO_RENDER_K 픽셀, dx · dy = 발 기준점에서 그림 왼쪽 위까지)
 */
export const BSEO_PICK_STILL: Readonly<Record<number, readonly [number, number, number, number]>> = {};

/** 선명한 그림(설정 '그림 화질' 높음): assets/er/render/char-hd/<번호>_pick_still.webp [dx, dy, w, h, k] */
export const BSEO_PICK_STILL_HD: Readonly<Record<number, readonly [number, number, number, number, number]>> = {};
