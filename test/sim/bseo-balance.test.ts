/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 라운드 클리어 · 3명 파티 실용성 자동 전투 (12-17 SG "각 라운드를 모든 실험체들이 제대로 클리어가능한지 체크,
 * 실험체 3개 사용의 실용성 체크"). 평소 테스트에서는 건너뛰고, BSEO_SIM=1 일 때만 돌아요.
 *
 *   BSEO_SIM=1 BSEO_SIM_CODES=1,2,3 BSEO_SIM_PARTY=solo|trio BSEO_SIM_WAVES=5,8,10 BSEO_SIM_RUNS=2 \
 *   BSEO_SIM_OUT=/tmp/sim.jsonl pnpm exec vitest run --maxWorkers=1 test/sim/bseo-balance.test.ts
 *   구간 모드: BSEO_SIM_MODE=block BSEO_SIM_BLOCKS=2,4,5 BSEO_SIM_HEAL=0.25 (10웨이브를 이어서, 웨이브 사이 체력 25% 회복)
 *
 * 메모리: 한 번에 실험체 4명쯤씩 끊어서 (vitest 하나가 2.5 ~ 3GB), 동시에 2개까지 (8GB 에서 3개면 꺼져요).
 * 같은 단계에서 15초 넘게 못 나가면 error "stuck 단계/UI" 로 적고 다음 전투로 가요.
 *
 * 진짜 게임 엔진으로 그 웨이브 전투를 시작해요 (적 · 보스 · 팀 · 관장 구성, 적 AI, 스킬 효과 전부 게임 그대로).
 * 내 쪽은 간단한 AI: 남은 PP 가 있는 스킬 중 '예상 피해 × 명중'이 가장 큰 것 (자기 능력을 올리는 변화 스킬은 체력이 넉넉할 때
 * 전투에서 한 번). 아이템 · 보상 없음, 웨이브마다 체력 가득 (= 아이템 없는 기준선). 레벨은 그 웨이브까지 보통 오르는 만큼
 * (levelFor: 적 기본 레벨 × 1.3 + 3, 그 구간 레벨 상한까지). 티어는 아이언(0).
 */

import { BattleScene } from "#app/battle-scene";
import { BSEO } from "#app/bseorogue";
import { globalScene } from "#app/global-scene";
import { BSEO_CHARACTERS, bseoCharacter } from "#data/bseorogue/roster";
import { setRunTier } from "#data/bseorogue/tiers";
import { allMoves } from "#data/data-lists";
import { PokemonMove } from "#data/moves/pokemon-move";
import { BattleStyle } from "#enums/battle-style";
import { BattleType } from "#enums/battle-type";
import { Button } from "#enums/buttons";
import { Command } from "#enums/command";
import { MoveCategory } from "#enums/move-category";
import { MoveUseMode } from "#enums/move-use-mode";
import type { SpeciesId } from "#enums/species-id";
import { UiMode } from "#enums/ui-mode";
import type { EnemyPokemon, PlayerPokemon } from "#field/pokemon";
import type { Modifier } from "#modifiers/modifier";
import {
  AddPokeballModifierType,
  AllPokemonLevelIncrementModifierType,
  AttackTypeBoosterModifierType,
  BaseStatBoosterModifierType,
  BerryModifierType,
  EvolutionItemModifierType,
  ExpBoosterModifierType,
  FormChangeItemModifierType,
  FusePokemonModifierType,
  getPlayerShopModifierTypeOptionsForWave,
  type ModifierType,
  type ModifierTypeOption,
  PokemonExpBoosterModifierType,
  PokemonHeldItemModifierType,
  PokemonHpRestoreModifierType,
  PokemonLevelIncrementModifierType,
  PokemonModifierType,
  PokemonMoveModifierType,
  PokemonReviveModifierType,
  RememberMoveModifierType,
  TempStatStageBoosterModifierType,
  TmModifierType,
} from "#modifiers/modifier-type";
import type { CommandPhase } from "#phases/command-phase";
import { GameManager } from "#test/framework/game-manager";
import { PromptHandler } from "#test/helpers/prompt-handler";
import type { PartyUiHandler } from "#ui/party-ui-handler";
import { getBiomeName } from "#utils/common";
import fs from "node:fs";
import Phaser from "phaser";
import { beforeAll, describe, expect, it, vi } from "vitest";

const ON = !!process.env.BSEO_SIM;
const CODES = (process.env.BSEO_SIM_CODES ?? "").split(",").filter(Boolean).map(Number);
const PARTY = (process.env.BSEO_SIM_PARTY ?? "solo") as "solo" | "duo" | "trio";
/** 파티에 더할 동료 수 */
const PARTY_SIZE = { solo: 0, duo: 1, trio: 2 } as const;
const WAVES = (process.env.BSEO_SIM_WAVES ?? "5,8,10,13,15,18,20,25,28,30,35,38,40,45,48,50").split(",").map(Number);
const RUNS = Number(process.env.BSEO_SIM_RUNS ?? 2);
const OUT = process.env.BSEO_SIM_OUT ?? "/tmp/bseo-sim.jsonl";
const MAX_TURNS = 80;
const MODE = (process.env.BSEO_SIM_MODE ?? "wave") as "wave" | "block" | "run";
/**
 * 12-17 SG "체력이 중요해 … 한번이기고 끝이아니라": run = 1웨이브부터 50웨이브까지 한 판을 이어서 (체력 · 쓰러짐 · 경험치 ·
 * 진화 · 10웨이브마다 전체 회복은 게임 그대로). 보상도 실제로 골라요 (pickReward). 구간 모드는 보상을 안 받아요
 */
const REWARDS = MODE === "run";
/**
 * 한 판 모드에서 앞에 세울 실험체를 바꾸기 (BSEO_SIM_ROTATE=1): 경험치는 싸운 실험체만 받아서 맨 앞만 크고 뒤 2명이 처져요.
 * 야생 웨이브 시작에 게임이 묻는 '실험체를 바꿀까요?'(CheckSwitchPhase)에 '예'로 답해서 바꿔요 (리더 팀 웨이브는 묻지 않아요).
 * 리더(X8) · 보스(X0) 가 가까운 X7 ~ X0 에는 레벨이 가장 높은 실험체, 그 밖에는 레벨이 가장 낮고 체력 60% 넘는 실험체
 */
const ROTATE = process.env.BSEO_SIM_ROTATE === "1";
/** 뒤 실험체 경험치 비율 바꿔 보기 (BSEO_SIM_BENCH_EXP=0.3 …, 12-18 SG "3명이 경험치를 어느정도 공유하게") — 없으면 BSEO 값 그대로 */
if (process.env.BSEO_SIM_BENCH_EXP !== undefined) {
  (BSEO as { benchExpShare: number }).benchExpShare = Number(process.env.BSEO_SIM_BENCH_EXP);
}

/** 이번 웨이브 맨 앞에 세울 실험체의 파티 자리 (ROTATE) */
function wantedLead(wave: number): number {
  const party = globalScene.getPlayerParty();
  const alive = party.filter(p => !p.isFainted());
  const big = wave % 10 >= 7 || wave % 10 === 0;
  const healthy = alive.filter(p => p.getHpRatio() >= 0.6);
  const pool = healthy.length > 0 ? healthy : alive;
  const lead = big
    ? [...pool].sort((a, b) => b.level - a.level || b.getHpRatio() - a.getHpRatio())[0]
    : [...pool].sort((a, b) => a.level - b.level || b.getHpRatio() - a.getHpRatio())[0];
  return lead ? party.indexOf(lead) : 0;
}
/** 구간 모드: 웨이브가 바뀔 때마다 살아 있는 내 실험체 체력을 최대 체력의 이만큼 채워요 (보상 상처약 · 나무열매 대신, 0 = 없음) */
const HEAL = Number(process.env.BSEO_SIM_HEAL ?? 0);
/** 구간 모드에서 돌릴 구간 (1 = 1~10웨이브 … 5 = 41~50웨이브), 빈칸이면 전부 */
const BLOCKS = (process.env.BSEO_SIM_BLOCKS ?? "").split(",").filter(Boolean).map(Number);
/**
 * 진짜 전투 난수 (GameManager 는 테스트가 늘 같게 randBattleSeedInt 를 '항상 가장 큰 값'으로 바꿔요 →
 * 명중 100 아래 스킬이 늘 빗나가고 추가 효과 · 급소가 안 나와요). 만들기 전 원래 함수를 붙잡아 두고 되돌려요
 */
const REAL_RAND_BATTLE = BattleScene.prototype.randBattleSeedInt;

/** 그 웨이브 구간의 레벨 상한 (battle-scene getMaxExpLevel 과 같은 식) */
export function levelCap(wave: number): number {
  const w = Math.ceil(wave / 10) * 10;
  return Math.ceil(((1 + w / 2 + (w / 25) ** 2) * 1.2) / 2) * 2 + 2;
}
/** 그 웨이브에서 보통 내 레벨 (적 기본 레벨 × 1.3 + 3, 상한까지) */
export function levelFor(wave: number): number {
  const base = 1 + wave / 2 + (wave / 25) ** 2;
  return Math.min(levelCap(wave), Math.floor(base * 1.3 + 3));
}

/** 파티 동료: 역할군이 다른 실험체를 종 번호 순서로 돌려 가며 (실험체마다 같은 동료) */
function partners(code: number, n: number): number[] {
  const me = BSEO_CHARACTERS.find(c => c.erCode === code);
  const others = BSEO_CHARACTERS.filter(c => c.erCode !== code && c.playable);
  const out: number[] = [];
  const usedRoles = new Set<unknown>([me?.role]);
  for (let i = 0; out.length < n && i < others.length * 2; i++) {
    const c = others[(code * 7 + i * 13) % others.length];
    if (out.includes(c.erCode) || (usedRoles.has(c.role) && i < others.length)) {
      continue;
    }
    out.push(c.erCode);
    usedRoles.add(c.role);
  }
  return out;
}

interface Result {
  code: number;
  party: number[];
  wave: number;
  run: number;
  level: number;
  win: boolean;
  turns: number;
  timeout: boolean;
  /** 이긴 뒤 남은 체력 비율 (파티 전체) */
  hpLeft: number;
  /** 전투에 나온 내 실험체 수 */
  used: number;
  /** 쓰러진 내 실험체 수 */
  fainted: number;
  enemy: string;
  battleType: string;
  ppOut: boolean;
  moves?: string;
  /** 끝났을 때 상대 남은 체력 비율 (보스는 줄 포함, 팀은 전체) */
  enemyLeft?: number;
  /** 구간 모드: 끝났을 때 웨이브 · 웨이브마다 [웨이브, 시작 체력 %, 턴, 레벨] */
  reached?: number;
  /** 멈춘 단계 이름 · 그때 UI 모드 · 내 파티 체력 */
  endPhase?: string;
  waveLog?: [number, number, number, number][];
  /** 한 판 모드: [웨이브, 아이템, 누구에게] (상점에서 산 것은 아이템 이름 앞에 '상점') */
  items?: [number, string, string][];
  /** 한 판 모드: 지역이 바뀐 웨이브와 지역 이름 */
  route?: [number, string][];
  /** 뒤 실험체 경험치 비율 (BSEO.benchExpShare) */
  benchExp?: number;
  /** 한 판 모드: 웨이브를 시작할 때 실험체마다 체력 % (쓰러짐 = 0) */
  hpLog?: [number, number[]][];
  /** 한 판 모드: 웨이브마다 싸운 실험체 이름 · 레벨 (전투가 끝날 때 맨 앞) */
  leads?: [number, string][];
  /** 첫 턴 예상 피해 (스킬마다, 상대 최대 체력 대비 %) · 상대 능력 */
  preview?: string;
  /** 내가 고른 스킬 순서 (처음 12개) */
  picks?: string;
  error?: string;
}

/** 내 쪽 AI: 남은 PP 중 '예상 피해 × 명중'이 가장 큰 스킬 (변화 스킬로 능력 올리기는 체력이 넉넉할 때 전투에서 한 번) */
// biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 고르는 규칙이 한곳에 모여 있는 편이 읽기 쉬워요
function pickMove(me: PlayerPokemon, foe: EnemyPokemon, buffed: Set<number>): { pos: number; ppOut: boolean } {
  const moves = me.getMoveset();
  let best = -1;
  let bestScore = -1;
  let ppOut = false;
  const usable = moves.map((m, i) => ({ m, i })).filter(({ m }) => m.ppUsed < m.getMovePp());
  if (usable.length === 0) {
    for (const m of moves) {
      m.ppUsed = 0;
    }
    ppOut = true;
    return { pos: 0, ppOut };
  }
  for (const { m, i } of usable) {
    const move = allMoves[m.moveId];
    let score: number;
    if (move.category === MoveCategory.STATUS) {
      const selfBoost = move.getAttrs("StatStageChangeAttr").some(a => a.selfTarget && a.stages > 0);
      score = selfBoost && !buffed.has(m.moveId) && me.getHpRatio() > 0.7 ? 0.5 : 0.01;
      // 0.5 = 아래에서 '가장 센 공격 피해의 절반'으로 바꿔요
    } else {
      const dmg = foe.getAttackDamage({ source: me, move, simulated: true }).damage;
      const acc = move.accuracy > 0 ? move.accuracy / 100 : 1;
      const charge = move.isChargingMove() ? 0.55 : 1;
      score = dmg * acc * charge + 1;
    }
    if (score > bestScore) {
      bestScore = score;
      best = i;
    }
  }
  // 변화 스킬(능력 올리기)은 공격이 너무 약할 때만 쓰지 않게: 가장 센 공격 피해가 상대 체력의 1/4 넘으면 공격
  const top = usable
    .filter(({ m }) => allMoves[m.moveId].category !== MoveCategory.STATUS)
    .map(({ m, i }) => ({
      i,
      s: foe.getAttackDamage({ source: me, move: allMoves[m.moveId], simulated: true }).damage,
    }))
    .sort((a, b) => b.s - a.s)[0];
  const chosen = allMoves[moves[best].moveId];
  if (chosen.category === MoveCategory.STATUS && top && top.s > foe.hp / 4 && bestScore < 1) {
    best = top.i;
  }
  if (allMoves[moves[best].moveId].category === MoveCategory.STATUS) {
    buffed.add(moves[best].moveId);
  }
  return { pos: best, ppOut };
}

/** 보상 화면 단계 (안 보이는 칸을 그대로 써요: 보상 목록 · 고른 것 적용) */
interface RewardPhase {
  typeOptions: ModifierTypeOption[];
  applyModifier(modifier: Modifier, cost?: number, playSound?: boolean): void;
}

/** 실험체 칸을 고르는 아이템 중 자동 전투가 대신 못 고르는 것 (기술 · 기술 머신 · 진화 · 합체 — 화면에서 기술을 골라야 해요) */
function needsMoveChoice(t: ModifierType): boolean {
  return (
    t instanceof PokemonMoveModifierType
    || t instanceof TmModifierType
    || t instanceof RememberMoveModifierType
    || t instanceof EvolutionItemModifierType
    || t instanceof FormChangeItemModifierType
    || t instanceof FusePokemonModifierType
  );
}

/** 그 아이템을 받을 수 있는 실험체 (selectFilter 가 막지 않는) */
function canTake(t: PokemonModifierType, p: PlayerPokemon): boolean {
  return !t.selectFilter?.(p);
}

/**
 * 보상 고르기 (12-17 한 판 모드). 사람이 할 법한 단순한 규칙:
 * 1. 누가 체력 절반 아래면 상점에서 회복약을 사요 (돈이 되는 만큼, 두 번까지). 쓰러진 실험체가 있으면 부활도
 * 2. 무료 보상 하나: 쓰러진 실험체가 있으면 부활 100 > 체력 절반 아래가 있으면 회복약 90 > 경험치 나눔 85 · 경험치 부적 80 >
 *    전체 레벨업 78 · 이상한 사탕(레벨 낮은 실험체) 75 > 공격 · 능력치 물건(맨 앞) 60 > 지닌 물건 55 > 열매 35 > 강화제 30 >
 *    그 밖 25 > 필요 없는 회복약 15 > 볼 10. 기술 · 진화 · 합체처럼 화면에서 더 골라야 하는 건 안 골라요
 * 돌려줌: 고른 게 있으면 true (없으면 화면에서 '안 받기')
 */
// biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 보상 규칙이 한곳에 모여 있는 편이 읽기 쉬워요
function pickReward(phase: RewardPhase, items: [number, string, string][]): boolean {
  const wave = globalScene.currentBattle.waveIndex;
  const party = globalScene.getPlayerParty();
  const alive = () => party.filter(p => !p.isFainted());
  const lowest = () => [...alive()].sort((a, b) => a.getHpRatio() - b.getHpRatio())[0];
  const fainted = () => party.find(p => p.isFainted());
  // 1. 상점
  const shop = getPlayerShopModifierTypeOptionsForWave(wave, globalScene.getWaveMoneyAmount(1));
  for (let k = 0; k < 2; k++) {
    const down = fainted();
    const lo = lowest();
    let want: ModifierTypeOption | undefined;
    if (down) {
      want = shop.find(o => o.type instanceof PokemonReviveModifierType && globalScene.money >= o.cost);
    } else if (lo && lo.getHpRatio() < 0.5) {
      want = shop.find(
        o =>
          o.type instanceof PokemonHpRestoreModifierType
          && !(o.type instanceof PokemonReviveModifierType)
          && globalScene.money >= o.cost,
      );
    }
    const target = down ?? lo;
    if (!want || !target || !canTake(want.type as PokemonModifierType, target)) {
      break;
    }
    const m = (want.type as PokemonModifierType).newModifier(target);
    if (!m) {
      break;
    }
    phase.applyModifier(m, want.cost, false);
    items.push([wave, `상점 ${want.type.id}|${want.type.name} (${want.cost})`, target.name]);
  }
  // 2. 무료 보상
  const lead = alive()[0];
  const lowestLevel = () => [...alive()].sort((a, b) => a.level - b.level)[0];
  let best: { score: number; opt: ModifierTypeOption; target: PlayerPokemon | undefined } | null = null;
  for (const opt of phase.typeOptions ?? []) {
    const t = opt.type;
    if (!t || needsMoveChoice(t)) {
      continue;
    }
    let score = 25;
    let target: PlayerPokemon | undefined;
    const give = (p: PlayerPokemon | undefined, s: number) => {
      target = p && t instanceof PokemonModifierType && canTake(t, p) ? p : undefined;
      score = target ? s : -1;
    };
    if (t instanceof PokemonReviveModifierType) {
      give(fainted(), 100);
    } else if (t instanceof PokemonHpRestoreModifierType) {
      const lo = lowest();
      give(lo, lo && lo.getHpRatio() < 0.5 ? 90 : 15);
    } else if (t instanceof ExpBoosterModifierType || t.id === "EXP_SHARE") {
      score = party.length > 1 && t.id === "EXP_SHARE" ? 85 : 80;
    } else if (t instanceof PokemonLevelIncrementModifierType) {
      give(lowestLevel(), 75);
    } else if (t instanceof AllPokemonLevelIncrementModifierType) {
      score = 78;
    } else if (t instanceof AttackTypeBoosterModifierType || t instanceof BaseStatBoosterModifierType) {
      give(lead, 60);
    } else if (t instanceof BerryModifierType) {
      give(lowest(), 35);
    } else if (t instanceof PokemonHeldItemModifierType || t instanceof PokemonExpBoosterModifierType) {
      give(t instanceof PokemonExpBoosterModifierType ? lowestLevel() : lead, 55);
    } else if (t instanceof TempStatStageBoosterModifierType) {
      score = 30;
    } else if (t instanceof AddPokeballModifierType) {
      score = 10;
    } else if (t instanceof PokemonModifierType) {
      give(
        alive().find(p => canTake(t, p)),
        30,
      );
    }
    if (score >= 0 && (!best || score > best.score)) {
      best = { score, opt, target };
    }
  }
  if (!best) {
    return false;
  }
  const t = best.opt.type;
  let m: Modifier | null = null;
  if (!(t instanceof PokemonModifierType)) {
    m = t.newModifier();
  } else if (best.target) {
    m = t.newModifier(best.target);
  }
  if (!m) {
    return false;
  }
  items.push([wave, `${t.id}|${t.name}`, best.target?.name ?? "파티"]);
  phase.applyModifier(m, -1, false);
  return true;
}

/**
 * 한 전투(blockEnd 없음) 또는 한 구간(blockEnd: 그 웨이브까지 이어서, 체력 · 경험치 그대로, 보상은 안 받음)
 * startLevel: 구간 모드에서 시작 레벨 (없으면 levelFor)
 */
async function fight(
  phaserGame: Phaser.Game,
  codes: number[],
  wave: number,
  run: number,
  blockEnd?: number,
  startLevel?: number,
): Promise<Result> {
  // 전투마다 새 게임: 앞 전투의 UI 대답 타이머를 지워야 해요 (테스트 하나 안에서 여러 번 만들어서)
  clearInterval(PromptHandler.runInterval);
  PromptHandler.runInterval = undefined;
  vi.restoreAllMocks();
  const game = new GameManager(phaserGame);
  BattleScene.prototype.randBattleSeedInt = REAL_RAND_BATTLE;
  const level = startLevel ?? levelFor(wave);
  const res: Result = {
    code: codes[0],
    party: codes,
    wave,
    run,
    level,
    win: false,
    turns: 0,
    timeout: false,
    hpLeft: 0,
    used: 1,
    fainted: 0,
    enemy: "",
    battleType: "",
    ppOut: false,
  };
  game.override.removeEnemyStartingItems = false;
  game.override
    .startingWave(wave)
    .startingLevel(level)
    .seed(`sim-${codes.join("-")}-${wave}-${run}`)
    .playerIVs(20)
    .enemyIVs(null)
    .nature(null)
    .enemyNature(null);
  setRunTier(0);
  // 그 레벨이면 스킨 진화한 모습 · 배운 스킬 (게임에서 레벨이 오르며 진화 · 배우는 그대로)
  const chars = codes.map(c => bseoCharacter(c)!);
  const species = chars.map(c => {
    let id = c.forms[0].id;
    // 스킨 진화가 한 번뿐인 실험체(헨리 · 미르카 · 펜리르 · 비형 · 크레이버 · 루치아 · 세레스)는 진화1 이 끝 (forms[2] 는 게임에서 안 나와요)
    for (const f of c.forms.slice(1, c.lastStage + 1)) {
      if (f.level > 0 && level >= f.level) {
        id = f.id;
      }
    }
    return id;
  });
  await game.classicMode.startBattle(...(species as [SpeciesId]));
  if (ROTATE) {
    // 테스트 기본 설정은 '고정'(SET)이라 웨이브 시작에 '바꿀까요?'를 안 물어요 → 게임 기본처럼 '교체'(SWITCH)
    game.settings.battleStyle(BattleStyle.SWITCH);
  }
  globalScene.getPlayerParty().forEach((p, i) => {
    p.moveset = chars[i].skills.filter(k => k.level <= level).map(k => new PokemonMove(k.move));
  });
  const battle = globalScene.currentBattle;
  res.battleType = BattleType[battle.battleType];
  res.enemy = globalScene
    .getEnemyParty()
    .map(p => `${p.species.name}${p.isBoss() ? `(보스 ${p.bossSegments}줄)` : ""} Lv${p.level}`)
    .join(" · ");

  res.moves = globalScene
    .getPlayerParty()
    .map(p =>
      p
        .getMoveset()
        .map(m => `${allMoves[m.moveId].name}:${m.getMovePp()}`)
        .join("/"),
    )
    .join(" | ");
  {
    const me0 = globalScene.getPlayerParty()[0];
    const foe0 = globalScene.getEnemyField()[0] as EnemyPokemon;
    res.preview = `${me0
      .getMoveset()
      .map(m => {
        const d = foe0.getAttackDamage({ source: me0, move: allMoves[m.moveId], simulated: true });
        return `${Math.round((d.damage / foe0.getMaxHp()) * 100)}%`;
      })
      .join("/")} vs ${foe0.getAbility().name}/${foe0.getTypes().join(",")} me ${me0.getTypes().join(",")}`;
  }
  const pm = globalScene.phaseManager;
  const pi = game.phaseInterceptor as unknown as { run(p: unknown): Promise<void>; target: string };
  pi.target = "__sim__";
  const buffed = new Set<number>();
  const picks: string[] = [];
  let lastWave = -1;
  let waveTurns = 0;
  const waveLog: [number, number, number, number][] = [];
  const used = new Set<number>([0]);
  // UI 를 기다리는 단계에 대신 답하기
  const rewarded = new WeakSet<object>();
  let pendingLead = 0;
  const items: [number, string, string][] = [];
  const route: [number, string][] = [];
  const hpLog: [number, number[]][] = [];
  const leads: [number, string][] = [];
  let lastBiome = -2;
  // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 단계 · UI 마다 대답 (한곳에 모아 둬요)
  const timer = setInterval(() => {
    const phase = pm.getCurrentPhase();
    const ui = globalScene.ui;
    const handler = ui.getHandler();
    if (!handler?.active) {
      return;
    }
    const name = phase.phaseName;
    if (name === "CommandPhase" && ui.mode === UiMode.COMMAND) {
      const me = globalScene.getPlayerField()[0] as PlayerPokemon;
      const foe = globalScene.getEnemyField().find(e => e?.isActive(true)) as EnemyPokemon | undefined;
      if (!me || !foe) {
        return;
      }
      const { pos, ppOut } = pickMove(me, foe, buffed);
      res.ppOut ||= ppOut;
      picks.push(me.getMoveset()[pos] ? allMoves[me.getMoveset()[pos].moveId].name : "?");
      (phase as CommandPhase).handleCommand(Command.FIGHT, pos, MoveUseMode.NORMAL);
    } else if (name === "CheckSwitchPhase" && ui.mode === UiMode.CONFIRM) {
      // 야생 웨이브 시작: '바꿀까요?' — ROTATE 면 원하는 실험체가 맨 앞이 아닐 때만 '예'
      const want = ROTATE ? wantedLead(globalScene.currentBattle.waveIndex) : 0;
      if (want > 0) {
        pendingLead = want;
        handler.processInput(Button.ACTION);
      } else {
        handler.processInput(Button.CANCEL);
      }
    } else if (name === "SwitchPhase" && ui.mode === UiMode.PARTY) {
      const party = globalScene.getPlayerParty();
      const slot =
        pendingLead > 0 && !party[pendingLead]?.isFainted()
          ? pendingLead
          : party.findIndex((p, i) => i > 0 && !p.isFainted());
      pendingLead = 0;
      if (slot > 0) {
        used.add(globalScene.getPlayerParty()[slot].id);
        const h = handler as PartyUiHandler;
        h.setCursor(slot);
        h.processInput(Button.ACTION);
        h.processInput(Button.ACTION);
      }
    } else if (name === "SelectModifierPhase" && ui.mode === UiMode.MODIFIER_SELECT) {
      if (REWARDS && !rewarded.has(phase)) {
        rewarded.add(phase);
        const f = globalScene.getPlayerField()[0];
        leads.push([globalScene.currentBattle.waveIndex, f ? `${f.name} Lv${f.level}` : "?"]);
        if (pickReward(phase as unknown as RewardPhase, items)) {
          return;
        }
      }
      handler.processInput(Button.CANCEL); // 보상 안 받기
    } else if (name === "SelectModifierPhase" && ui.mode === UiMode.CONFIRM) {
      handler.processInput(Button.ACTION); // '정말 안 받을까요?' → 예
    } else if (ui.mode === UiMode.CONFIRM) {
      handler.processInput(Button.CANCEL);
    } else if (ui.mode === UiMode.TARGET_SELECT || ui.mode === UiMode.OPTION_SELECT) {
      handler.processInput(Button.ACTION); // 대상 · 다음 지역은 첫 번째
    }
  }, 2);
  // 같은 단계에서 15초 넘게 못 나가면 멈춘 것: 단계 · UI 를 적고 끝내요 (멈춘 채 돌면 메모리가 5GB 넘게 불어나요)
  let lastPhase: unknown = null;
  let lastMove = Date.now();
  try {
    await vi.waitUntil(
      // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 전투 진행 한 바퀴 (멈춤 · 끝 · 턴 세기)
      async () => {
        const phase = pm.getCurrentPhase();
        const name = phase.phaseName;
        if (phase !== lastPhase) {
          lastPhase = phase;
          lastMove = Date.now();
        } else if (Date.now() - lastMove > 15_000) {
          res.error = `stuck ${name}/${UiMode[globalScene.ui.mode]}`;
          return true;
        }
        const wv = globalScene.currentBattle?.waveIndex ?? wave;
        if (blockEnd && wv !== lastWave) {
          if (lastWave > 0 && HEAL > 0) {
            for (const p of globalScene.getPlayerParty()) {
              if (!p.isFainted()) {
                p.hp = Math.min(p.getMaxHp(), p.hp + Math.round(p.getMaxHp() * HEAL));
              }
            }
          }
          lastWave = wv;
          waveTurns = 0;
          buffed.clear();
          const pp = globalScene.getPlayerParty();
          const hp = pp.reduce((a, p) => a + p.hp, 0) / pp.reduce((a, p) => a + p.getMaxHp(), 0);
          waveLog.push([wv, Math.round(hp * 100), 0, Math.max(...pp.map(p => p.level))]);
          hpLog.push([wv, pp.map(p => Math.round(p.getHpRatio() * 100))]);
          const biome = globalScene.arena?.biomeId ?? -1;
          if (biome !== lastBiome) {
            lastBiome = biome;
            route.push([wv, getBiomeName(biome)]);
          }
        }
        if (name === "GameOverPhase") {
          return true;
        }
        if (!blockEnd && (name === "SelectModifierPhase" || name === "BattleEndPhase")) {
          return true;
        }
        if (blockEnd && name === "SelectModifierPhase" && wv >= blockEnd) {
          return true;
        }
        if (name === "TurnEndPhase") {
          res.turns++;
          waveTurns++;
          const last = waveLog.at(-1);
          if (last) {
            last[2] = waveTurns;
          }
          if (waveTurns >= MAX_TURNS) {
            res.timeout = true;
            return true;
          }
        }
        await pi.run(phase);
        return false;
      },
      { interval: 0, timeout: blockEnd && blockEnd - wave > 10 ? 3_600_000 : 240_000 },
    );
  } catch (e) {
    res.error = String(e).slice(0, 200);
  } finally {
    clearInterval(timer);
  }
  res.endPhase = `${pm.getCurrentPhase().phaseName}/${UiMode[globalScene.ui.mode]}/${globalScene
    .getPlayerParty()
    .map(p => `${p.name}:${p.hp}/${p.getMaxHp()}`)
    .join(",")}`;
  const party = globalScene.getPlayerParty();
  res.win = !res.timeout && !res.error && globalScene.currentBattle.enemyParty.every(p => p.isFainted());
  if (blockEnd) {
    res.reached = globalScene.currentBattle.waveIndex;
    res.win = res.win && res.reached >= blockEnd;
    res.waveLog = waveLog;
    res.level = Math.max(...globalScene.getPlayerParty().map(p => p.level));
    if (REWARDS) {
      res.items = items;
      res.route = route;
      res.benchExp = BSEO.benchExpShare;
      res.hpLog = hpLog;
      res.leads = leads;
      res.moves = globalScene
        .getPlayerParty()
        .map(
          p =>
            `${p.name} Lv${p.level}: ${p
              .getMoveset()
              .map(m => allMoves[m.moveId].name)
              .join("/")}`,
        )
        .join(" | ");
    }
  }
  res.fainted = party.filter(p => p.isFainted()).length;
  res.used = Math.max(1, party.filter(p => p.isFainted() || p.hp < p.getMaxHp() || p.isActive(true)).length);
  res.hpLeft = party.reduce((s, p) => s + p.hp, 0) / party.reduce((s, p) => s + p.getMaxHp(), 0);
  const ep = globalScene.currentBattle.enemyParty;
  const segLeft = (p: EnemyPokemon) => {
    if (p.isFainted()) {
      return 0;
    }
    return p.isBoss() ? (p.bossSegmentIndex + p.getHpRatio()) / p.bossSegments : p.getHpRatio();
  };
  res.enemyLeft = Math.round((ep.reduce((a, p) => a + segLeft(p), 0) / Math.max(1, ep.length)) * 100) / 100;
  res.picks = picks.slice(0, 12).join(">");
  return res;
}

describe.skipIf(!ON)("블서로그 자동 전투 (BSEO_SIM)", () => {
  let phaserGame: Phaser.Game;
  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  it.runIf(MODE === "run")(
    "한 판 (1 ~ 50웨이브를 이어서, 체력 · 경험치 · 보상 그대로)",
    async () => {
      // BSEO_SIM_PARTIES="5,37,50;1,12,41" 처럼 파티를 직접, 없으면 BSEO_SIM_CODES 마다 역할군이 다른 동료 2명
      const parties = (process.env.BSEO_SIM_PARTIES ?? "")
        .split(";")
        .filter(Boolean)
        .map(g => g.split(",").map(Number));
      const list =
        parties.length > 0
          ? parties
          : (CODES.length > 0 ? CODES : BSEO_CHARACTERS.filter(c => c.playable).map(c => c.erCode)).map(c => [
              c,
              ...partners(c, PARTY_SIZE[PARTY]),
            ]);
      for (const party of list) {
        for (let run = 0; run < RUNS; run++) {
          let r: Result;
          try {
            r = await fight(phaserGame, party, 1, run, BSEO.classicFinalWave, 5);
          } catch (e) {
            r = {
              code: party[0],
              party,
              wave: 1,
              run,
              level: 5,
              win: false,
              turns: 0,
              timeout: false,
              hpLeft: 0,
              used: 0,
              fainted: 0,
              enemy: "",
              battleType: "",
              ppOut: false,
              error: String(e).slice(0, 200),
            };
          }
          fs.appendFileSync(OUT, `${JSON.stringify({ mode: "run", ...r })}\n`);
        }
      }
      expect(true).toBe(true);
    },
    86_400_000,
  );

  it.runIf(MODE === "block")(
    "구간마다 (10웨이브씩 이어서) 끝까지 가는지",
    // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 구간 · 판 반복
    async () => {
      const codes = CODES.length > 0 ? CODES : BSEO_CHARACTERS.filter(c => c.playable).map(c => c.erCode);
      const size = PARTY_SIZE[PARTY];
      for (const code of codes) {
        for (let b = 1; b <= BSEO.classicFinalWave / 10; b++) {
          if (BLOCKS.length > 0 && !BLOCKS.includes(b)) {
            continue;
          }
          for (let run = 0; run < RUNS; run++) {
            const party = [code, ...partners(code, size)];
            const start = (b - 1) * 10 + 1;
            const lv = b === 1 ? 5 : levelCap((b - 1) * 10);
            let r: Result;
            try {
              r = await fight(phaserGame, party, start, run, b * 10, lv);
            } catch (e) {
              r = {
                code,
                party,
                wave: start,
                run,
                level: lv,
                win: false,
                turns: 0,
                timeout: false,
                hpLeft: 0,
                used: 0,
                fainted: 0,
                enemy: "",
                battleType: "",
                ppOut: false,
                error: String(e).slice(0, 200),
              };
            }
            fs.appendFileSync(OUT, `${JSON.stringify({ mode: "block", block: b, heal: HEAL, ...r })}\n`);
          }
        }
      }
      expect(true).toBe(true);
    },
    86_400_000,
  );

  it.runIf(MODE === "wave")(
    "웨이브마다 이기는지",
    // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 웨이브 · 판 반복
    async () => {
      const codes = CODES.length > 0 ? CODES : BSEO_CHARACTERS.filter(c => c.playable).map(c => c.erCode);
      const size = PARTY_SIZE[PARTY];
      for (const code of codes) {
        for (const wave of WAVES) {
          if (wave > BSEO.classicFinalWave) {
            continue;
          }
          for (let run = 0; run < RUNS; run++) {
            const party = [code, ...partners(code, size)];
            let r: Result;
            try {
              r = await fight(phaserGame, party, wave, run);
            } catch (e) {
              r = {
                code,
                party,
                wave,
                run,
                level: levelFor(wave),
                win: false,
                turns: 0,
                timeout: false,
                hpLeft: 0,
                used: 0,
                fainted: 0,
                enemy: "",
                battleType: "",
                ppOut: false,
                error: String(e).slice(0, 200),
              };
            }
            fs.appendFileSync(OUT, `${JSON.stringify(r)}\n`);
          }
        }
      }
      expect(true).toBe(true);
    },
    86_400_000,
  );
});
