/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { globalScene } from "#app/global-scene";
import { getPokemonNameWithAffix } from "#app/messages";
import type { SheetSkill, SheetSkillEffect, SheetStat } from "#data/bseorogue/sheet-data";
import {
  addBseoDot,
  bseoHealAlly,
  bseoMechAccuracy,
  bseoMechHit,
  bseoMechLocked,
  bseoMechPower,
  bseoMechPriority,
  bseoMechUse,
  bseoMostHurtAlly,
  hasBseoMechLock,
  hasBseoMechPriority,
  hasBseoMechRule,
  isBseoSanctuary,
  setBseoEndure,
  setBseoGuard,
  setBseoImmune,
  setBseoOneUp,
  setBseoRabbit,
  setBseoSanctuary,
} from "#data/bseorogue/skill-mech";
import { BattlerTagType } from "#enums/battler-tag-type";
import { HitResult } from "#enums/hit-result";
import { MoveCategory } from "#enums/move-category";
import { MoveResult } from "#enums/move-result";
import { MoveTarget } from "#enums/move-target";
import { MultiHitType } from "#enums/multi-hit-type";
import { type BattleStat, Stat } from "#enums/stat";
import { StatusEffect } from "#enums/status-effect";
import type { Pokemon } from "#field/pokemon";
import {
  AddBattlerTagAttr,
  ConfuseAttr,
  FlinchAttr,
  HealAttr,
  HighCritAttr,
  HitHealAttr,
  IncrementMovePriorityAttr,
  type Move,
  MoveEffectAttr,
  MultiHitAttr,
  ProtectAttr,
  RechargeAttr,
  RecoilAttr,
  StatStageChangeAttr,
  StatusEffectAttr,
  VariableAccuracyAttr,
  VariablePowerAttr,
} from "#moves/move";
import type { MoveConditionFunc } from "#types/move-types";
import type { NumberHolder } from "#utils/common";
import i18next from "i18next";

/**
 * 실험체 스킬 효과: 시트 효과 칸(sheet-data.ts 의 fx)을 빌려 쓰는 기술에 그대로 붙여요.
 *
 * 빌려 쓰는 포켓로그 기술은 연출(애니메이션) · 분류 틀만 쓰고, 원래 효과 · 쓰는 조건은 모두 지워요.
 * 틀은 scripts/er-sheet/pick_skill_moves.py 가 골라요 (공격 → 공격 기술, 변화 → 변화 기술).
 */

const STAT: Readonly<Record<SheetStat, BattleStat>> = {
  ATK: Stat.ATK,
  DEF: Stat.DEF,
  SPATK: Stat.SPATK,
  SPDEF: Stat.SPDEF,
  SPD: Stat.SPD,
  ACC: Stat.ACC,
  EVA: Stat.EVA,
};

const STATUS: Readonly<Record<NonNullable<SheetSkillEffect["status"]>, StatusEffect>> = {
  BURN: StatusEffect.BURN,
  PARALYSIS: StatusEffect.PARALYSIS,
  POISON: StatusEffect.POISON,
  TOXIC: StatusEffect.TOXIC,
  SLEEP: StatusEffect.SLEEP,
  FREEZE: StatusEffect.FREEZE,
};

/**
 * 공격 스킬에 붙는 자기 회복 (예: "피해 + 자기 체력 25% 회복").
 * 체력이 가득이면 회복은 조용히 건너뛰어요 — 원래 HealAttr 은 "그러나 체력이 가득 찬 상태다!" 를 띄워서
 * 공격이 실패한 것처럼 보였어요 (11-17 검수).
 */
export class BseoAttackHealAttr extends HealAttr {
  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if ((this.selfTarget ? user : target).isFullHp()) {
      return false;
    }
    return super.apply(user, target, move, args);
  }
}

// ─── 12-11 SG 스킬 변경안 효과 (상태는 skill-mech.ts) ─────────────────────────

/** 맞힌 뒤 지속 피해: 이번 기술로 준 피해의 절반을 turns 턴에 나눠서 (마지막 타에) */
export class BseoDotAttr extends MoveEffectAttr {
  private readonly turns: number;

  constructor(turns: number) {
    super(false, { lastHitOnly: true });
    this.turns = turns;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    addBseoDot(target, user.turnData.totalDamageDealt, this.turns);
    return true;
  }
}

/** 맞힌 뒤 상대 체력이 이 비율 이하면 처형 (마지막 타에) */
export class BseoExecuteAttr extends MoveEffectAttr {
  private readonly ratio: number;

  constructor(ratio: number) {
    super(false, { lastHitOnly: true });
    this.ratio = ratio;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args) || target.getHpRatio() > this.ratio) {
      return false;
    }
    globalScene.phaseManager.queueMessage(
      i18next.t("battle:bseoExecute", { pokemonName: getPokemonNameWithAffix(target) }),
    );
    target.damageAndUpdate(target.hp, { result: HitResult.INDIRECT, ignoreSegments: true, source: user });
    return true;
  }
}

/**
 * 맞히면 이번 턴 자기가 공격을 막아요 (슈린 W). 바로 전 턴에도 이 효과로 막았으면 이번엔 안 막아요 (연속 막기 방지)
 */
export class BseoHitProtectAttr extends MoveEffectAttr {
  constructor() {
    super(true, { lastHitOnly: true });
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    const prev = user.getLastXMoves(2)[1];
    if (prev && prev.move === move.id && prev.result === MoveResult.SUCCESS) {
      return false;
    }
    return user.addTag(BattlerTagType.PROTECTED, 0, move.id, user.id);
  }
}

/** 자기에게 거는 효과 (방해 효과 면역 · 받는 피해 감소 · 옹골참 · 1UP · 팀 무적) */
export class BseoSelfStateAttr extends MoveEffectAttr {
  private readonly fx: SheetSkillEffect;

  constructor(fx: SheetSkillEffect) {
    super(true, { lastHitOnly: true });
    this.fx = fx;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    const fx = this.fx;
    if (fx.immune) {
      setBseoImmune(user, fx.immune);
    }
    if (fx.guard) {
      setBseoGuard(user, fx.guard);
    }
    if (fx.endure) {
      setBseoEndure(user, fx.endure);
    }
    if (fx.oneUp) {
      setBseoOneUp(user, fx.oneUp);
    }
    if (fx.sanctuary) {
      setBseoSanctuary(user, fx.sanctuary);
    }
    return true;
  }
}

/** 상대를 토끼로 (그 횟수만큼 행동 못 함) */
export class BseoRabbitAttr extends MoveEffectAttr {
  private readonly times: number;

  constructor(times: number) {
    super(false);
    this.times = times;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    setBseoRabbit(target, this.times);
    return true;
  }
}

/** 가장 다친 팀원 (대기 포함) 회복. 모두 체력이 가득이면 실패 */
export class BseoTeamHealAttr extends MoveEffectAttr {
  private readonly ratio: number;

  constructor(ratio: number) {
    super(true);
    this.ratio = ratio;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    const ally = bseoMostHurtAlly(user);
    if (!ally) {
      return false;
    }
    bseoHealAlly(ally, this.ratio);
    return true;
  }

  override getCondition(): MoveConditionFunc {
    return user => bseoMostHurtAlly(user) != null;
  }
}

/** 실험체마다 따로 만든 효과: 위력 (skill-mech.ts) */
export class BseoMechPowerAttr extends VariablePowerAttr {
  override apply(user: Pokemon, _target: Pokemon, move: Move, args: unknown[]): boolean {
    const power = args[0] as NumberHolder;
    const next = bseoMechPower(user, move.id, power.value);
    if (next === power.value) {
      return false;
    }
    power.value = next;
    return true;
  }
}

/** 실험체마다 따로 만든 효과: 명중 */
export class BseoMechAccuracyAttr extends VariableAccuracyAttr {
  override apply(user: Pokemon, _target: Pokemon, move: Move, args: unknown[]): boolean {
    const acc = args[0] as NumberHolder;
    const next = bseoMechAccuracy(user, move.id, acc.value);
    if (next === acc.value) {
      return false;
    }
    acc.value = next;
    return true;
  }
}

/** 실험체마다 따로 만든 효과: 스킬을 썼을 때 (변화 스킬 · 자기) */
export class BseoMechUseAttr extends MoveEffectAttr {
  constructor() {
    super(true, { lastHitOnly: true });
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, args: unknown[]): boolean {
    if (!super.apply(user, target, move, args)) {
      return false;
    }
    bseoMechUse(user, move.id);
    return true;
  }
}

/** 실험체마다 따로 만든 효과: 공격이 맞을 때마다 (몇 번째 타인지 같이) */
export class BseoMechHitAttr extends MoveEffectAttr {
  constructor() {
    super(false);
  }

  override canApply(): boolean {
    return true;
  }

  override apply(user: Pokemon, target: Pokemon, move: Move, _args: unknown[]): boolean {
    const count = Math.max(user.turnData.hitCount, 1);
    const index = Math.min(Math.max(count - user.turnData.hitsLeft, 0), count - 1);
    bseoMechHit(user, target, move.id, { index, count, damage: user.turnData.singleHitDamageDealt });
    return true;
  }
}

const HITS: Readonly<Record<number, MultiHitType>> = { 2: MultiHitType.TWO, 3: MultiHitType.THREE };

/** 모으는 턴 (모으는 기술 틀일 때) */
interface ChargingInsides {
  chargeAttrs?: unknown[];
  showChargeText?(user: Pokemon, target?: Pokemon): void;
}

/** 원래 기술의 효과 · 조건 칸 (포켓로그 Move 안쪽 칸이라 이름으로 꺼내요) */
interface MoveInsides {
  attrs: unknown[];
  conditions: unknown[];
  conditionsSeq2: unknown[];
  conditionsSeq3: unknown[];
  restrictions: unknown[];
}

/** 상대에게 거는 효과가 있으면 상대에게, 아니면 자기에게 쓰는 변화 스킬 */
export function bseoSkillTargetsEnemy(fx: SheetSkillEffect): boolean {
  return !!(fx.status || fx.confuse || fx.flinch || fx.rabbit || fx.stats?.some(s => !s.self));
}

/** 회복 말고 다른 효과도 있는 변화 스킬 (체력이 가득이어도 다른 효과는 써야 해서 회복만 건너뛰어요) */
function healWithOthers(fx: SheetSkillEffect): boolean {
  return !!(
    fx.stats?.length
    || fx.immune
    || fx.guard
    || fx.endure
    || fx.oneUp
    || fx.sanctuary
    || fx.protect
    || fx.mech
    || fx.status
    || fx.confuse
  );
}

export function applyBseoSkillEffect(move: Move, sheet: SheetSkill): void {
  const fx = sheet.fx;
  const inside = move as unknown as MoveInsides;
  inside.attrs.length = 0;
  inside.conditions.length = 0;
  inside.conditionsSeq2.length = 0;
  inside.conditionsSeq3.length = 0;
  inside.restrictions.length = 0;
  move.chance = fx.chance;
  const status = move.category === MoveCategory.STATUS;
  if (status) {
    move.moveTarget = bseoSkillTargetsEnemy(fx) ? MoveTarget.NEAR_OTHER : MoveTarget.USER;
  }
  // 모으는 기술 틀: 모으는 턴의 원래 효과는 지우고 안내만 (1턴 모아 피해)
  const charging = move as unknown as ChargingInsides;
  if (move.isChargingMove()) {
    charging.chargeAttrs = [];
    // 안내는 쓸 때 번역해요 (이름 뒤 조사 '는/은' 이 맞게)
    charging.showChargeText = (user: Pokemon) =>
      globalScene.phaseManager.queueMessage(
        i18next.t("battle:bseoCharge", { pokemonName: getPokemonNameWithAffix(user) }),
      );
  }
  /** 여러 번 때리면 능력 변화 · 스턴은 마지막 타에 한 번 */
  const multi = !!fx.hits && fx.hits > 1;
  if (multi) {
    move.attr(MultiHitAttr, HITS[fx.hits ?? 2] ?? MultiHitType.TWO);
  }

  if (fx.status) {
    move.attr(StatusEffectAttr, STATUS[fx.status]);
  }
  if (fx.confuse) {
    move.attr(ConfuseAttr);
  }
  if (fx.flinch) {
    if (multi) {
      move.attr(AddBattlerTagAttr, BattlerTagType.FLINCHED, false, false, 0, 0, true);
    } else {
      move.attr(FlinchAttr);
    }
  }
  if (fx.rabbit) {
    move.attr(BseoRabbitAttr, fx.rabbit);
  }
  for (const s of fx.stats ?? []) {
    // 능력 변화 확률은 따로 (상태이상 확률과 섞이지 않게)
    move.attr(
      StatStageChangeAttr,
      s.stats.map(k => STAT[k]),
      s.stages,
      s.self,
      { effectChanceOverride: s.chance, lastHitOnly: multi },
    );
  }
  applyNewEffects(move, fx, status);
  if (fx.highCrit) {
    move.attr(HighCritAttr);
  }
  if (fx.drain) {
    move.attr(HitHealAttr, fx.drain);
  }
  if (fx.heal) {
    if (fx.teamHeal) {
      move.attr(BseoTeamHealAttr, fx.heal);
    } else if (status && !healWithOthers(fx)) {
      move.attr(HealAttr, fx.heal, false, true, true);
    } else {
      // 공격 스킬 · 다른 효과도 있는 변화 스킬의 회복은 체력이 가득이면 회복만 건너뛰어요
      move.attr(BseoAttackHealAttr, fx.heal, false, true, false);
    }
  }
  if (fx.recoil) {
    move.attr(RecoilAttr, false, fx.recoil);
  }
  if (fx.recharge) {
    move.attr(RechargeAttr);
  }

  applyMechEffects(move, fx, status);
}

/** 12-11 시트 표현 효과: 막기 · 지속 피해 · 처형 · 자기에게 거는 효과 */
function applyNewEffects(move: Move, fx: SheetSkillEffect, status: boolean): void {
  if (fx.protect) {
    if (status) {
      move.attr(ProtectAttr);
    } else {
      move.attr(BseoHitProtectAttr);
    }
  }
  if (fx.dot) {
    move.attr(BseoDotAttr, fx.dot);
  }
  if (fx.execute) {
    move.attr(BseoExecuteAttr, fx.execute);
  }
  if (fx.immune || fx.guard || fx.endure || fx.oneUp || fx.sanctuary) {
    move.attr(BseoSelfStateAttr, fx);
  }
  if (fx.sanctuary) {
    // 팀 무적이 남아 있으면 못 써요
    move.restriction(user => isBseoSanctuary(user), "battle:bseoSanctuaryActive", true);
  }
}

/** 실험체마다 따로 만든 효과 (skill-mech.ts) — 다른 스킬을 강화하는 스킬도, 강화받는 스킬도 붙여요 */
function applyMechEffects(move: Move, fx: SheetSkillEffect, status: boolean): void {
  if (hasBseoMechRule(move.id)) {
    move.attr(BseoMechPowerAttr);
    move.attr(BseoMechAccuracyAttr);
    if (status) {
      move.attr(BseoMechUseAttr);
    } else {
      move.attr(BseoMechHitAttr);
    }
    if (hasBseoMechPriority(move.id)) {
      move.attr(IncrementMovePriorityAttr, user => bseoMechPriority(user, move.id) > 0, 1);
    }
    if (hasBseoMechLock(move.id)) {
      move.restriction(user => bseoMechLocked(user, move.id), "battle:bseoSkillLocked", true);
    }
  } else if (status && fx.mech) {
    // 모습 바꾸기만 하는 변화 스킬 (리오 Q · 데비&마를렌 R, weapon-forms.ts): 아무 효과 없이도 '썼다'가 되게
    move.attr(BseoMechUseAttr);
  }
}
