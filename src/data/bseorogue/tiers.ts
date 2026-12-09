/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 판 밖 티어 (이터널 리턴 랭크처럼, 승급만 있고 강등은 없어요)
 *
 * 아이언부터 시작해서, 그 티어로 클래식(50웨이브)을 깨면 다음 티어가 열려요.
 * 새 게임에서 열린 티어 중 하나를 골라요. 티어가 높을수록 적 레벨이 올라가요.
 * 열린 티어는 이 브라우저에 저장돼요. 판의 티어는 저장 파일에도 같이 저장돼요.
 * 무명섬 랭킹은 티어가 높은 기록이 먼저예요.
 */

export const TIERS = [
  "아이언",
  "브론즈",
  "실버",
  "골드",
  "플래티넘",
  "다이아몬드",
  "메테오라이트",
  "미스릴",
  "데미갓",
  "이터니티",
] as const;

/** 티어 하나 오를 때마다 적 레벨 +3% (이터니티 +27%) */
export const TIER_LEVEL_BONUS = 0.03;

const UNLOCK_KEY = "bseo.tier.unlocked";

let runTier = 0;

const clampTier = (t: number) => Math.max(0, Math.min(TIERS.length - 1, Math.floor(Number(t) || 0)));

/** 지금 판의 티어 */
export function getRunTier(): number {
  return runTier;
}

export function setRunTier(tier: number): void {
  runTier = clampTier(tier);
}

export function tierName(tier = runTier): string {
  return TIERS[clampTier(tier)];
}

/** 열린 가장 높은 티어 */
export function unlockedTier(): number {
  try {
    return clampTier(Number(localStorage.getItem(UNLOCK_KEY) ?? 0));
  } catch {
    return 0;
  }
}

/** 판 기록 (이터니티 조건을 볼 때 씀) */
export interface BseoRunRecord {
  /** 우리 실험체가 한 번이라도 기절했는지 */
  fainted: boolean;
  /** 판 중에 실험체를 영입했는지 */
  recruited: boolean;
}

/**
 * 이터니티 승급 조건 (SG 12-04 엑셀 '이터니티 조건' 1 · 4번, 둘 다 해야 승급. "추후 난이도에 따라 조건 추가")
 * - 노 데스 클리어: 데미갓 50웨이브를 실험체가 한 번도 기절하지 않고 (부활 아이템을 써도 기절은 세요)
 * - 시작 3명으로만: 판 중 영입 없이 시작한 실험체만으로
 */
export const ETERNITY_CONDITIONS: readonly { id: keyof BseoRunRecord; name: string }[] = [
  { id: "fainted", name: "노 데스 클리어" },
  { id: "recruited", name: "시작 3명으로만" },
];

/** 이터니티로 가는 판에서 못 채운 조건 이름들 (다음이 이터니티가 아니면 []) */
export function eternityMissing(record: BseoRunRecord, tier = runTier): string[] {
  if (clampTier(tier + 1) !== TIERS.length - 1 || tier === TIERS.length - 1) {
    return [];
  }
  return ETERNITY_CONDITIONS.filter(c => record[c.id]).map(c => c.name);
}

/**
 * 지금 판의 티어로 클래식을 깼을 때: 다음 티어를 열고, 새로 열렸으면 그 티어를 돌려줘요.
 * 이터니티는 조건(ETERNITY_CONDITIONS)을 다 채워야 열려요
 */
export function unlockNextTier(record: BseoRunRecord = { fainted: false, recruited: false }): number | null {
  const next = clampTier(runTier + 1);
  if (next <= unlockedTier() || next === runTier) {
    return null;
  }
  if (eternityMissing(record).length > 0) {
    return null;
  }
  try {
    localStorage.setItem(UNLOCK_KEY, String(next));
  } catch {
    // 저장이 안 되는 브라우저(시크릿 창 등)
  }
  return next;
}

/** 적 레벨 배율 */
export function tierLevelMultiplier(tier = runTier): number {
  return 1 + TIER_LEVEL_BONUS * clampTier(tier);
}

/** 적 레벨에 티어를 적용 */
export function applyTierToLevel(level: number): number {
  return Math.max(1, Math.round(level * tierLevelMultiplier()));
}
