/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 실험체 스킬이 전투 중에 기억해야 하는 것 (12-11 SG 스킬 변경안)
 *
 * 1. 시트 효과 칸 표현으로 쓰는 공통 효과 (skill-effect.ts 의 효과가 여기 상태를 바꿔요)
 *    - 지속 피해 · 방해 효과 면역 · 받는 피해 감소 · 쓰러지지 않음(옹골참) · 1UP · 팀 무적 · 토끼
 * 2. 실험체마다 따로 만든 효과 (시트 효과 칸의 {중괄호} 설명) — 아래 RULES, ER 번호 · 스킬 자리(q w e r)로 찾아요
 *    - 쇼이치 · 바바라 · 루치아 · 히스이: 다음 스킬 위력 ↑ / 카밀로 · 펠릭스: 다음 Q · W · E 에 효과
 *    - 유민 · 니아: 몇 턴 동안 스킬 강화 / 헤이즈: 로켓 4발 / 데비&마를렌: 데비 · 마를렌 모습마다 / 히스이 W: 타마다 효과
 *    - 리오 · 데비&마를렌 모습 바꾸기는 weapon-forms.ts (무기 모습)
 *
 * 상태는 실험체마다 그 전투 동안만 기억하고, 교체 · 기절로 빠지면 처음으로 (resetBseoSkillMech, 능력 단계처럼).
 * 턴 수는 쓴 턴 포함 ("2턴" = 이번 턴 + 다음 턴). 턴 끝(turn-end-phase.ts)에 하나씩 줄어요.
 */

import { globalScene } from "#app/global-scene";
import { getPokemonNameWithAffix } from "#app/messages";
import { erCodeOfSpecies } from "#data/bseorogue/roster";
import { SKILL_MOVES } from "#data/bseorogue/skill-moves";
import { bseoWeaponForm, setBseoWeaponForm } from "#data/bseorogue/weapon-forms";
import { BattlerTagType } from "#enums/battler-tag-type";
import { HitResult } from "#enums/hit-result";
import { MoveCategory } from "#enums/move-category";
import type { MoveId } from "#enums/move-id";
import { MoveResult } from "#enums/move-result";
import { type BattleStat, Stat } from "#enums/stat";
import { StatusEffect } from "#enums/status-effect";
import type { Pokemon } from "#field/pokemon";
import { toDmgValue } from "#utils/common";
import i18next from "i18next";

export type BseoSkillSlot = "q" | "w" | "e" | "r";
const SLOTS: readonly BseoSkillSlot[] = ["q", "w", "e", "r"];

/** 기술 번호 → 어느 실험체의 어느 스킬인지 (틀은 실험체마다 달라요, skill-moves.ts) */
let slotMap: Map<number, { code: number; slot: BseoSkillSlot }> | null = null;

export function bseoSkillOf(moveId: MoveId): { code: number; slot: BseoSkillSlot } | null {
  if (!slotMap) {
    slotMap = new Map();
    for (const [code, ids] of Object.entries(SKILL_MOVES)) {
      ids.forEach((id, i) => slotMap?.set(id, { code: Number(code), slot: SLOTS[i] }));
    }
  }
  return slotMap.get(moveId) ?? null;
}

/** 받는 피해 감소 */
export interface BseoGuard {
  pct: number;
  turns: number;
  physical?: boolean;
  special?: boolean;
  afterDef?: number;
}

interface MechState {
  battle: object | null;
  /** 지속 피해 (턴 끝마다 perTurn, turns 번) */
  dots: { perTurn: number; turns: number }[];
  immune: number;
  guard: BseoGuard | null;
  endure: number;
  /** 1UP: 쓰러질 피해를 버티고 이 비율 회복 (0 = 없음) */
  oneUp: number;
  /** 토끼: 이 횟수만큼 행동 못 함 */
  rabbit: number;
  /** 다음 한 번 (그 스킬을 쓰면 사라짐): 이름 → 값 */
  next: Map<string, number>;
  /** 몇 턴 동안: 이름 → 남은 턴 */
  timed: Map<string, number>;
  /** 헤이즈 로켓 남은 수 */
  rockets: number;
}

const states = new WeakMap<Pokemon, MechState>();

function battleKey(): object | null {
  return globalScene.currentBattle ?? null;
}

/** 그 실험체의 상태 (다른 전투에서 남은 것은 버려요) */
function st(p: Pokemon): MechState {
  let s = states.get(p);
  const battle = battleKey();
  if (!s || s.battle !== battle) {
    s = {
      battle,
      dots: [],
      immune: 0,
      guard: null,
      endure: 0,
      oneUp: 0,
      rabbit: 0,
      next: new Map(),
      timed: new Map(),
      rockets: 0,
    };
    states.set(p, s);
  }
  return s;
}

/** 읽기만 할 때 (없으면 만들지 않아요) */
function peek(p: Pokemon): MechState | undefined {
  const s = states.get(p);
  return s && s.battle === battleKey() ? s : undefined;
}

/** 교체 · 기절로 전투에서 빠질 때 (pokemon.ts resetSummonData) */
export function resetBseoSkillMech(p: Pokemon): void {
  states.delete(p);
}

function say(key: string, p: Pokemon, extra: Record<string, unknown> = {}): void {
  globalScene.phaseManager.queueMessage(
    i18next.t(`battle:${key}`, { pokemonName: getPokemonNameWithAffix(p), ...extra }),
  );
}

function statUp(p: Pokemon, stats: BattleStat[], stages: number): void {
  globalScene.phaseManager.unshiftNew("StatStageChangePhase", {
    battlerIndex: p.getBattlerIndex(),
    changes: stats.map(stat => ({ stat, stages })),
    sourcePokemon: p,
  });
}

/** 상대 능력 하락 (방해 효과 면역이면 StatStageChangePhase 가 막아요) */
function statDown(target: Pokemon, user: Pokemon, stats: BattleStat[], stages: number): void {
  globalScene.phaseManager.unshiftNew("StatStageChangePhase", {
    battlerIndex: target.getBattlerIndex(),
    changes: stats.map(stat => ({ stat, stages: -stages })),
    sourcePokemon: user,
  });
}

function healHp(p: Pokemon, ratio: number): void {
  globalScene.phaseManager.unshiftNew("PokemonHealPhase", p.getBattlerIndex(), toDmgValue(p.getMaxHp() * ratio), {
    message: i18next.t("battle:regainHealth", { pokemonName: getPokemonNameWithAffix(p) }),
    showFullHpMessage: false,
    skipAnim: true,
  });
}

/** 확률 (0~100) */
function roll(user: Pokemon, chance: number): boolean {
  return user.randBattleSeedInt(100) < chance;
}

function stun(target: Pokemon, user: Pokemon): void {
  target.addTag(BattlerTagType.FLINCHED, undefined, undefined, user.id);
}

// ─── 공통 효과 (시트 효과 칸 표현) ───────────────────────────────────────────

/** 지속 피해: 준 피해의 절반을 turns 턴에 나눠서 */
export function addBseoDot(target: Pokemon, damage: number, turns: number): void {
  if (damage <= 0 || turns <= 0 || target.isFainted()) {
    return;
  }
  const perTurn = Math.max(1, Math.floor((damage * 0.5) / turns));
  st(target).dots.push({ perTurn, turns });
}

export function setBseoImmune(p: Pokemon, turns: number): void {
  const s = st(p);
  s.immune = Math.max(s.immune, turns);
  say("bseoImmuneOn", p);
}

/** 방해 효과(상대가 거는 상태이상 · 혼란 · 능력 하락 · 스턴 · 토끼)를 안 받는 중 */
export function isBseoImmune(p: Pokemon): boolean {
  return (peek(p)?.immune ?? 0) > 0;
}

/** 방해 효과로 치는 상태 (pokemon.ts addTag) */
export const BSEO_DISRUPT_TAGS: ReadonlySet<BattlerTagType> = new Set([
  BattlerTagType.FLINCHED,
  BattlerTagType.CONFUSED,
  BattlerTagType.INFATUATED,
  BattlerTagType.TAUNT,
  BattlerTagType.ENCORE,
  BattlerTagType.DISABLED,
  BattlerTagType.TORMENT,
  BattlerTagType.HEAL_BLOCK,
  BattlerTagType.DROWSY,
  BattlerTagType.TRAPPED,
  BattlerTagType.BIND,
  BattlerTagType.WRAP,
]);

/** 면역 때문에 막았다고 알려요 (한 번에 여러 번 뜨지 않게 그 턴에 한 번) */
const immuneSaid = new WeakMap<Pokemon, number>();
export function sayBseoImmune(p: Pokemon): void {
  const turn = globalScene.currentBattle?.turn ?? -1;
  if (immuneSaid.get(p) === turn) {
    return;
  }
  immuneSaid.set(p, turn);
  say("bseoImmune", p);
}

export function setBseoGuard(p: Pokemon, guard: BseoGuard): void {
  st(p).guard = { ...guard };
  say("bseoGuardOn", p);
}

/** 받는 피해 감소 배율 (pokemon.ts getAttackDamage) */
export function bseoGuardMultiplier(target: Pokemon, category: MoveCategory): number {
  const g = peek(target)?.guard;
  if (!g || g.turns <= 0) {
    return 1;
  }
  if ((g.physical && category !== MoveCategory.PHYSICAL) || (g.special && category !== MoveCategory.SPECIAL)) {
    return 1;
  }
  return 1 - g.pct;
}

export function setBseoEndure(p: Pokemon, turns: number): void {
  const s = st(p);
  s.endure = Math.max(s.endure, turns);
  say("bseoEndureOn", p);
}

export function setBseoOneUp(p: Pokemon, ratio: number): void {
  st(p).oneUp = ratio;
  say("bseoOneUpOn", p);
}

/** 쓰러질 피해를 버티는지 (pokemon.ts damage). 1UP 은 여기서 써 버리고 회복해요 */
export function bseoSurvive(p: Pokemon): boolean {
  const s = peek(p);
  if (!s) {
    return false;
  }
  if (s.endure > 0) {
    say("bseoEndure", p);
    return true;
  }
  if (s.oneUp > 0) {
    const ratio = s.oneUp;
    s.oneUp = 0;
    say("bseoOneUp", p);
    healHp(p, ratio);
    return true;
  }
  return false;
}

/** 팀 무적 (편마다 남은 턴, 전투마다 따로) */
const sanctuary = new WeakMap<object, { player: number; enemy: number }>();

function sideOf(p: Pokemon): "player" | "enemy" {
  return p.isPlayer() ? "player" : "enemy";
}

function sanctuaryState(): { player: number; enemy: number } | null {
  const battle = battleKey();
  if (!battle) {
    return null;
  }
  let s = sanctuary.get(battle);
  if (!s) {
    s = { player: 0, enemy: 0 };
    sanctuary.set(battle, s);
  }
  return s;
}

export function setBseoSanctuary(p: Pokemon, turns: number): void {
  const s = sanctuaryState();
  if (s) {
    s[sideOf(p)] = Math.max(s[sideOf(p)], turns);
    say("bseoSanctuaryOn", p);
  }
}

export function isBseoSanctuary(p: Pokemon): boolean {
  return (sanctuaryState()?.[sideOf(p)] ?? 0) > 0;
}

/** 팀 무적이라 상대 기술을 막는지 (move-effect-phase.ts protectedCheck) */
export function bseoSanctuaryBlocks(user: Pokemon, target: Pokemon): boolean {
  if (user.isPlayer() === target.isPlayer() || !isBseoSanctuary(target)) {
    return false;
  }
  say("bseoSanctuary", target);
  return true;
}

export function setBseoRabbit(target: Pokemon, times: number): void {
  if (isBseoImmune(target)) {
    sayBseoImmune(target);
    return;
  }
  st(target).rabbit = Math.max(st(target).rabbit, times);
  say("bseoRabbitOn", target);
}

/** 토끼라 이번 행동을 못 하는지 (move-phase.ts). 막으면 한 번 줄여요 */
export function bseoRabbitBlocks(p: Pokemon): boolean {
  const s = peek(p);
  if (!s || s.rabbit <= 0) {
    return false;
  }
  s.rabbit--;
  say("bseoRabbit", p);
  return true;
}

/** 가장 다친 팀원 (대기 포함, 체력 비율이 가장 낮은 실험체). 모두 가득이면 null */
export function bseoMostHurtAlly(user: Pokemon): Pokemon | null {
  const party = user.isPlayer() ? globalScene.getPlayerParty() : globalScene.getEnemyParty();
  let best: Pokemon | null = null;
  for (const p of party) {
    if (p.isFainted() || p.isFullHp()) {
      continue;
    }
    if (!best || p.getHpRatio() < best.getHpRatio()) {
      best = p;
    }
  }
  return best;
}

/** 팀원 회복: 나와 있으면 회복 연출, 대기 중이면 바로 */
export function bseoHealAlly(target: Pokemon, ratio: number): void {
  if (target.isOnField()) {
    healHp(target, ratio);
    return;
  }
  target.heal(toDmgValue(target.getMaxHp() * ratio));
  say("regainHealth", target);
}

// ─── 실험체마다 따로 만든 효과 ───────────────────────────────────────────────

interface HitInfo {
  /** 몇 번째 타 (0부터) */
  index: number;
  /** 몇 타 (1 = 한 번) */
  count: number;
  /** 이번 타에 준 피해 */
  damage: number;
}

interface MechRule {
  /** 위력 배율 */
  power?(p: Pokemon, slot: BseoSkillSlot): number;
  /** 위력을 이 값으로 (헤이즈 로켓) */
  powerSet?(p: Pokemon, slot: BseoSkillSlot): number | undefined;
  /** 명중 (지금 명중 → 바뀐 명중) */
  accuracy?(p: Pokemon, slot: BseoSkillSlot, acc: number): number;
  /** 선공 더하기 */
  priority?(p: Pokemon, slot: BseoSkillSlot): number;
  /** 스킬을 썼을 때 (자기에게) */
  onUse?(p: Pokemon, slot: BseoSkillSlot): void;
  /** 공격이 맞을 때마다 */
  onHit?(user: Pokemon, target: Pokemon, slot: BseoSkillSlot, hit: HitInfo): void;
  /** 스킬이 끝났을 때 (다음 한 번 효과 쓰기) */
  afterMove?(p: Pokemon, slot: BseoSkillSlot): void;
  /** 지금 못 쓰는 스킬 */
  locked?(p: Pokemon, slot: BseoSkillSlot): boolean;
}

/** 다음 한 번 위력 배율 (쇼이치 · 바바라 · 루치아 · 히스이). 배율은 setNext 로 정해요 */
function nextPower(...slots: BseoSkillSlot[]): Pick<MechRule, "power" | "afterMove"> {
  return {
    power: (p, slot) => (slots.includes(slot) ? (peek(p)?.next.get(slot) ?? 1) : 1),
    afterMove: (p, slot) => {
      if (slots.includes(slot)) {
        st(p).next.delete(slot);
      }
    },
  };
}

function setNext(p: Pokemon, keys: string[], mult: number): void {
  for (const key of keys) {
    st(p).next.set(key, mult);
  }
  say("bseoSkillReady", p);
}

/** "3턴 동안": 쓴 턴은 빼고 다음 3턴 (턴 끝에 줄어서 +1) */
function setTimed(p: Pokemon, key: string, turns: number): void {
  st(p).timed.set(key, turns + 1);
  say("bseoSkillReady", p);
}

function timed(p: Pokemon, key: string): boolean {
  return (peek(p)?.timed.get(key) ?? 0) > 0;
}

const QWE: readonly BseoSkillSlot[] = ["q", "w", "e"];
const ROCKETS = 4;

export const BSEO_MECH_RULES: Readonly<Record<number, MechRule>> = {
  // 쇼이치: Q 표리 → 다음 W 비약 위력 1.5배
  18: { ...nextPower("w"), onUse: (p, slot) => slot === "q" && setNext(p, ["w"], 1.5) },
  // 바바라: Q 센트리건 → 다음 W 1.5배 · E 1.3배 (각각 한 번). ER: 센트리건과 같이 맞힌 레이저가 크게 세요 (12-11 ER 수치로 조정)
  26: {
    ...nextPower("w", "e"),
    onUse: (p, slot) => {
      if (slot === "q") {
        setNext(p, ["w"], 1.5);
        st(p).next.set("e", 1.3);
      }
    },
  },
  // 루치아: E → 다음 Q 위력 1.1배 + 맞히면 상대 속도 1단계 ↓ (ER '찬란한 낭만': 피해 조금 ↑ + 이동 속도 40% 감소)
  90: {
    ...nextPower("q"),
    onUse: (p, slot) => slot === "e" && setNext(p, ["q"], 1.1),
    onHit: (user, target, slot, hit) => {
      if (slot === "q" && peek(user)?.next.has("q") && hit.index === hit.count - 1 && !target.isFainted()) {
        statDown(target, user, [Stat.SPD], 1);
      }
    },
  },
  // 히스이: Q 가 맞으면 다음 W 위력 1.5배 · W 3타 타마다 효과
  78: {
    ...nextPower("w"),
    onHit: (user, target, slot, hit) => {
      if (slot === "q" && hit.damage > 0) {
        setNext(user, ["w"], 1.5);
      } else if (slot === "w" && hit.damage > 0) {
        if (hit.index === 0 && !target.isFainted()) {
          // 1타: 상대 최대 체력 5% 추가 피해
          target.damageAndUpdate(toDmgValue(target.getMaxHp() * 0.05), { result: HitResult.INDIRECT, source: user });
        } else if (hit.index === 1 && roll(user, 50)) {
          stun(target, user);
        } else if (hit.index === 2) {
          // 3타: 이번 타 피해의 50% 회복 + 공격 1단계 ↑
          globalScene.phaseManager.unshiftNew(
            "PokemonHealPhase",
            user.getBattlerIndex(),
            toDmgValue(hit.damage * 0.5),
            {
              message: i18next.t("battle:drainMessage", { pokemonName: getPokemonNameWithAffix(target) }),
              showFullHpMessage: false,
              skipAnim: true,
            },
          );
          statUp(user, [Stat.ATK], 1);
        }
      }
    },
  },
  // 카밀로: R 두엔데 → 다음 Q · W · E 가 맞으면 30% 스턴
  39: {
    onUse: (p, slot) => slot === "r" && setNext(p, ["stun"], 1),
    onHit: (user, target, slot, hit) => {
      if (QWE.includes(slot) && hit.index === hit.count - 1 && peek(user)?.next.has("stun") && roll(user, 30)) {
        stun(target, user);
      }
    },
    afterMove: (p, slot) => QWE.includes(slot) && st(p).next.delete("stun"),
  },
  // 펠릭스: R 뇌룡격 → 다음 Q · W · E 가 맞으면 체력 25% 회복
  49: {
    onUse: (p, slot) => slot === "r" && setNext(p, ["heal"], 1),
    onHit: (user, _target, slot, hit) => {
      if (QWE.includes(slot) && hit.index === hit.count - 1 && peek(user)?.next.has("heal")) {
        st(user).next.delete("heal");
        healHp(user, 0.25);
      }
    },
    afterMove: (p, slot) => QWE.includes(slot) && st(p).next.delete("heal"),
  },
  // 유민: E 경운 → 3턴 동안 Q 위력 1.3배 + 3턴 지속 피해, W 스턴 · 속도 감소 ↑
  77: {
    onUse: (p, slot) => slot === "e" && setTimed(p, "gyeongun", 3),
    power: (p, slot) => (slot === "q" && timed(p, "gyeongun") ? 1.3 : 1),
    onHit: (user, target, slot, hit) => {
      if (!timed(user, "gyeongun") || hit.index !== hit.count - 1 || target.isFainted()) {
        return;
      }
      if (slot === "q") {
        addBseoDot(target, user.turnData.totalDamageDealt || hit.damage, 3);
      } else if (slot === "w") {
        // 원래 20% 스턴 · 속도 1단계 ↓ 에 더해서 (합쳐 약 50% · 2단계)
        if (roll(user, 40)) {
          stun(target, user);
        }
        statDown(target, user, [Stat.SPD], 1);
      }
    },
  },
  // 니아: R 게임월드 → 3턴 동안 Q · W 명중 +20, Q 위력 1.3배, W 스턴 확률 ↑
  81: {
    onUse: (p, slot) => slot === "r" && setTimed(p, "gameworld", 3),
    power: (p, slot) => (slot === "q" && timed(p, "gameworld") ? 1.3 : 1),
    accuracy: (p, slot, acc) => ((slot === "q" || slot === "w") && timed(p, "gameworld") && acc > 0 ? acc + 20 : acc),
    onHit: (user, target, slot, hit) => {
      if (slot === "w" && timed(user, "gameworld") && hit.index === hit.count - 1 && roll(user, 40)) {
        stun(target, user);
      }
    },
  },
  // 헤이즈: R 로켓 런처 → 로켓 4발 (그동안 W · E 못 씀, Q 위력 140 · 명중 90 · 맞히면 20% 둔화)
  58: {
    onUse: (p, slot) => {
      if (slot === "r") {
        st(p).rockets = ROCKETS;
        say("bseoRocketOn", p, { count: ROCKETS });
      }
    },
    powerSet: (p, slot) => (slot === "q" && (peek(p)?.rockets ?? 0) > 0 ? 140 : undefined),
    accuracy: (p, slot, acc) => (slot === "q" && (peek(p)?.rockets ?? 0) > 0 ? 90 : acc),
    onHit: (user, target, slot, hit) => {
      if (slot === "q" && (peek(user)?.rockets ?? 0) > 0 && hit.index === hit.count - 1 && roll(user, 20)) {
        target.trySetStatus(StatusEffect.PARALYSIS, user);
      }
    },
    afterMove: (p, slot) => {
      const s = st(p);
      if (slot !== "q" || s.rockets <= 0) {
        return;
      }
      s.rockets--;
      if (s.rockets > 0) {
        say("bseoRocketLeft", p, { count: s.rockets });
      } else {
        setBseoWeaponForm(p, undefined);
        say("bseoRocketOut", p);
      }
    },
    locked: (p, slot) => (slot === "w" || slot === "e") && (peek(p)?.rockets ?? 0) > 0,
  },
  // 데비&마를렌 (12-18 SG "데비 마를렌 사용하는 스킬이 달라 … 나무위키 확인"): 모습마다 Q · W · E 가 달라요
  //  데비(기본, 양손검 근접): Q 하드 슬래시 · W 휠 댄스 · E 엄호해줘, 마를렌! — 위력 1.1배,
  //    W 휠 댄스는 이번 턴 받는 피해 30% 감소 (ER: 주변을 베며 투사체 · 기본 공격을 막아요)
  //  마를렌(쌍검 에너지 원거리): Q 크레센트 슬래시 · W 크레센트 댄스 · E 지금이야, 데비! — 위력 0.9배 대신 선공 +1
  //  E: 데비일 때 맞히면 상대 속도 1단계 ↓ (ER: 마를렌이 물러나며 쏘고 40% 둔화) /
  //     마를렌일 때 맞히면 30% 스턴 (ER: 데비가 돌진해 띄움). E 를 쓰면 교대 (weapon-forms.ts)
  65: {
    power: (p, slot) => {
      if (!QWE.includes(slot)) {
        return 1;
      }
      return isMarlene(p) ? 0.9 : 1.1;
    },
    priority: (p, slot) => (QWE.includes(slot) && isMarlene(p) ? 1 : 0),
    onUse: (p, slot) => {
      if (slot === "w" && !isMarlene(p)) {
        setBseoGuard(p, { pct: 0.3, turns: 1 });
      }
    },
    onHit: (user, target, slot, hit) => {
      if (slot !== "e" || hit.index !== hit.count - 1 || hit.damage <= 0 || target.isFainted()) {
        return;
      }
      if (isMarlene(user)) {
        if (roll(user, 30)) {
          stun(target, user);
        }
      } else {
        statDown(target, user, [Stat.SPD], 1);
      }
    },
  },
};

/** 데비&마를렌이 지금 마를렌인지 (스킬을 쓰는 동안은 쓰기 전 모습, 바뀌는 건 기술이 끝난 뒤) */
function isMarlene(p: Pokemon): boolean {
  return bseoWeaponForm(p, p.species.speciesId) === "marlene";
}

function ruleOf(moveId: MoveId): { rule: MechRule; slot: BseoSkillSlot } | null {
  const skill = bseoSkillOf(moveId);
  const rule = skill ? BSEO_MECH_RULES[skill.code] : undefined;
  return skill && rule ? { rule, slot: skill.slot } : null;
}

/** 그 기술에 따로 만든 효과가 있는지 (skill-effect.ts 가 효과를 붙일지 정할 때) */
export function hasBseoMechRule(moveId: MoveId): boolean {
  return ruleOf(moveId) != null;
}

/** 따로 만든 효과가 선공을 바꾸는 스킬인지 */
export function hasBseoMechPriority(moveId: MoveId): boolean {
  return !!ruleOf(moveId)?.rule.priority;
}

/** 따로 만든 효과가 쓸 수 없게 막는 스킬인지 */
export function hasBseoMechLock(moveId: MoveId): boolean {
  return !!ruleOf(moveId)?.rule.locked;
}

export function bseoMechPower(user: Pokemon, moveId: MoveId, power: number): number {
  const r = ruleOf(moveId);
  if (!r) {
    return power;
  }
  const base = r.rule.powerSet?.(user, r.slot) ?? power;
  return base * (r.rule.power?.(user, r.slot) ?? 1);
}

export function bseoMechAccuracy(user: Pokemon, moveId: MoveId, acc: number): number {
  const r = ruleOf(moveId);
  return r?.rule.accuracy ? r.rule.accuracy(user, r.slot, acc) : acc;
}

export function bseoMechPriority(user: Pokemon, moveId: MoveId): number {
  const r = ruleOf(moveId);
  return r?.rule.priority?.(user, r.slot) ?? 0;
}

export function bseoMechLocked(user: Pokemon, moveId: MoveId): boolean {
  const r = ruleOf(moveId);
  return !!r?.rule.locked?.(user, r.slot);
}

export function bseoMechUse(user: Pokemon, moveId: MoveId): void {
  const r = ruleOf(moveId);
  r?.rule.onUse?.(user, r.slot);
}

export function bseoMechHit(user: Pokemon, target: Pokemon, moveId: MoveId, hit: HitInfo): void {
  const r = ruleOf(moveId);
  r?.rule.onHit?.(user, target, r.slot, hit);
}

/** 기술이 끝났을 때 (move-end-phase.ts): 방금 쓴(맞았든 빗나갔든) 스킬의 '다음 한 번' 효과를 써 버려요 */
export function bseoMechAfterMove(p: Pokemon): void {
  const last = p.getLastXMoves(1)[0];
  if (!last || (last.result !== MoveResult.SUCCESS && last.result !== MoveResult.MISS)) {
    return;
  }
  const r = ruleOf(last.move);
  r?.rule.afterMove?.(p, r.slot);
}

// ─── 턴 끝 ────────────────────────────────────────────────────────────────

/** 턴 끝 (turn-end-phase.ts): 지속 피해, 남은 턴 줄이기, 피해 감소가 끝나면 방어 ↑ */
export function bseoMechTurnEnd(p: Pokemon): void {
  const s = peek(p);
  if (!s) {
    return;
  }
  tickDots(p, s);
  tickTimers(p, s);
}

function tickDots(p: Pokemon, s: MechState): void {
  for (const dot of s.dots) {
    if (p.isFainted()) {
      break;
    }
    say("bseoDot", p);
    p.damageAndUpdate(Math.min(dot.perTurn, p.hp), { result: HitResult.INDIRECT });
    dot.turns--;
  }
  s.dots = s.dots.filter(d => d.turns > 0);
}

function tickTimers(p: Pokemon, s: MechState): void {
  if (s.immune > 0 && --s.immune === 0) {
    say("bseoImmuneOff", p);
  }
  if (s.endure > 0 && --s.endure === 0) {
    say("bseoEndureOff", p);
  }
  if (s.guard && --s.guard.turns <= 0) {
    const after = s.guard.afterDef;
    s.guard = null;
    say("bseoGuardOff", p);
    if (after && !p.isFainted()) {
      statUp(p, [Stat.DEF], after);
    }
  }
  for (const [key, left] of s.timed) {
    if (left <= 1) {
      s.timed.delete(key);
    } else {
      s.timed.set(key, left - 1);
    }
  }
}

/** 턴 끝, 편마다 한 번: 팀 무적 줄이기 */
export function bseoMechFieldTurnEnd(): void {
  const s = sanctuaryState();
  if (!s) {
    return;
  }
  for (const side of ["player", "enemy"] as const) {
    if (s[side] > 0 && --s[side] === 0) {
      globalScene.phaseManager.queueMessage(i18next.t("battle:bseoSanctuaryOff"));
    }
  }
}

/** 테스트 · 디버그용: 지금 상태 */
export function bseoMechDebug(p: Pokemon) {
  const s = peek(p);
  return s
    ? {
        dots: s.dots.map(d => ({ ...d })),
        immune: s.immune,
        guard: s.guard ? { ...s.guard } : null,
        endure: s.endure,
        oneUp: s.oneUp,
        rabbit: s.rabbit,
        next: Object.fromEntries(s.next),
        timed: Object.fromEntries(s.timed),
        rockets: s.rockets,
        sanctuary: isBseoSanctuary(p),
      }
    : null;
}

/** ER 번호 (테스트에서 씀) */
export function bseoMechCode(p: Pokemon): number | null {
  return erCodeOfSpecies(p.species.speciesId);
}
