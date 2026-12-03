/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 전투 화면 창 배치 (12-04, SG "창이 캐릭터 안 가리게 어느 정도 줄여서").
 * 3D 렌더 실험체는 포켓몬 도트보다 커서(앞 70칸 · 뒤 95칸) 정보 창이 몸을 가려요 →
 * 정보 창을 0.75 배로 줄이고 적 창은 왼쪽 위 구석(메뉴 버튼 아래), 내 창은 오른쪽 아래 구석(글 상자 바로 위)에 붙여요.
 * 좌표는 화면(320 × 180) 칸, 정보 창 자리는 오른쪽 끝 x · 세로 가운데 y (fieldUI 는 y = 180 이라 y 는 음수).
 */

/** 정보 창 크기 배수 */
export const BSEO_INFO_SCALE = 0.75;

/** 적 정보 창(130 × 31): 왼쪽 6칸 띄움, 위 17칸 (메뉴 버튼 아래) */
export const BSEO_ENEMY_INFO_X = 6 + 130 * BSEO_INFO_SCALE;
export const BSEO_ENEMY_INFO_Y = 17 + (31 * BSEO_INFO_SCALE) / 2 - 180;

/** 내 정보 창(130 × 42): 오른쪽 4칸 띄움, 아래는 글 상자(위 132) 바로 위 131 */
export const BSEO_PLAYER_INFO_X = 320 - 4;
export const BSEO_PLAYER_INFO_Y = 131 - (42 * BSEO_INFO_SCALE) / 2 - 180;

/** 보스 정보 창은 48칸 더 넓어서 오른쪽으로 48칸 더 들어와요 (원래 pokemon.ts showInfo 의 246 - 198) */
export const BSEO_BOSS_INFO_SHIFT = 48 * BSEO_INFO_SCALE;
