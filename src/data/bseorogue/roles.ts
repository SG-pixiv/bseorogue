/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 역할군 상성 (포켓로그 타입 자리)
 *
 * 포켓로그의 타입 중 특별한 규칙(상태이상 면역 등)이 적은 것을 골라 역할군 자리로 써요.
 * 화면에 보이는 이름은 locales/ko/pokemon-info.json 의 type 에서 바꿔요.
 * 상성표는 SG 12-04 엑셀(SG-정할-것-2.xlsx '역할군 상성')대로예요. 고칠 땐 ROLE_CHART 숫자만.
 * 2 = 매우 강함 · 0.5 = 매우 약함 · 1.5 = 조금 강함 · 0.75 = 조금 약함 (줄 = 공격하는 역할군)
 */
import { PokemonType } from "#enums/pokemon-type";

export const Role = {
  TANK: PokemonType.ROCK,
  BRUISER: PokemonType.FIGHTING,
  ASSASSIN: PokemonType.DARK,
  MARKSMAN: PokemonType.DRAGON,
  MAGE: PokemonType.PSYCHIC,
  SUPPORT: PokemonType.FAIRY,
} as const;
export type Role = (typeof Role)[keyof typeof Role];

/** 야생동물 · 보스 자리 (상성 없음) */
export const WILD_TYPE = PokemonType.NORMAL;
export const BOSS_TYPE = PokemonType.BUG;

/** 공격 역할군 → 맞는 역할군 → 배율 (없으면 1배) */
const ROLE_CHART: Partial<Record<Role, Partial<Record<Role, number>>>> = {
  // "탱커는 암살자에 매우 강하고 브루저한테 매우 약함"
  [Role.TANK]: { [Role.ASSASSIN]: 2, [Role.BRUISER]: 0.5 },
  // "브루저는 탱커에 매우 강하고 스증 딜러한테 매우 약함"
  [Role.BRUISER]: { [Role.TANK]: 2, [Role.MAGE]: 0.5 },
  // "암살자는 평원딜에 매우 강하고 탱커에게 매우 약함"
  [Role.ASSASSIN]: { [Role.MARKSMAN]: 2, [Role.TANK]: 0.5 },
  // "평원딜은 탱커에게 매우 강하고 암살자에게 매우 약함"
  [Role.MARKSMAN]: { [Role.TANK]: 2, [Role.ASSASSIN]: 0.5 },
  // "스증딜러는 평원딜, 브루저에게 1.5 강함 · 암살자, 서포터에게 조금 약함 0.75"
  [Role.MAGE]: { [Role.MARKSMAN]: 1.5, [Role.BRUISER]: 1.5, [Role.ASSASSIN]: 0.75, [Role.SUPPORT]: 0.75 },
  // "서포터는 스증 딜러, 평원딜한테 1.5 강함 · 탱커, 브루저에게 0.75 약함"
  [Role.SUPPORT]: { [Role.MAGE]: 1.5, [Role.MARKSMAN]: 1.5, [Role.TANK]: 0.75, [Role.BRUISER]: 0.75 },
};

const BSEO_TYPES = new Set<PokemonType>([...Object.values(Role), WILD_TYPE, BOSS_TYPE]);

/**
 * 시작 고르기 · 도감의 '역할군' 거르기에 보일 것 (12-10 SG "도감창에서 이터널리턴역할군이 아닌 기존 포켓몬 역할군이잇는데"):
 * 이터널 리턴 역할군 6개 차례대로, 도감은 야생동물 · 보스도 (포켓몬 타입 18개는 안 보여요)
 */
export function bseoRoleFilterTypes(withEnemies: boolean): readonly PokemonType[] {
  const roles = [Role.TANK, Role.BRUISER, Role.ASSASSIN, Role.MARKSMAN, Role.MAGE, Role.SUPPORT];
  return withEnemies ? [...roles, WILD_TYPE, BOSS_TYPE] : roles;
}

/**
 * 블서로그 상성 배율. 맞는 쪽이 블서로그 타입이면 숫자(역할군끼리만 상성, 나머지 1배),
 * 아니면 null (포켓로그 표를 그대로 써요)
 */
export function bseoTypeMultiplier(attackType: PokemonType, defType: PokemonType): number | null {
  if (!BSEO_TYPES.has(defType)) {
    return null;
  }
  if (!BSEO_TYPES.has(attackType)) {
    return 1;
  }
  return ROLE_CHART[attackType as Role]?.[defType as Role] ?? 1;
}
