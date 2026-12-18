/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 스킬을 쓰면 무기 모습이 바뀌는 실험체 — 모습이 바뀌는 규칙 + 모습마다 효과 (12-04 SG 엑셀 '무기 모습 효과')
 *
 * 모습 이름은 렌더한 무기 폴더 이름 소문자 (render-manifest.ts BSEO_RENDER_FORMS, 없으면 그림은 기본 모습 그대로).
 * undefined = 기본 모습. 효과는 Claude 추천대로(SG 가 비운 칸), 헤이즈 · 히스이 · 나딘은 SG 가 적은 대로.
 *
 * - 리오 31: Q 를 쓰면 화궁(기본) ↔ 단궁 — ER 공식 이름 (l10n `Skill/Group/Desc/1031200` '단궁: … 화궁: …', 예전 이름 장궁). 12-11 SG 스킬 변경안: Q 는 변화 스킬,
 *   화궁이 되면 공격 +1단계 · 단궁이 되면 스피드 +1단계 (예전 '장궁 스킬 위력 +20%' 는 뺐어요)
 * - 알렉스 27: E 를 쓸 때마다 권총(기본) → 표창 → 톤파 → 양손검 → 권총.
 *   표창 = 치명타 확률 상승(기합 상태), 톤파 = 방어 · 스킬 저항 +1단계, 양손검 = 공격 +1 · 스피드 -1단계
 * - 블레어 84: Q · W · E 를 쓸 때마다 쌍검(기본) ↔ 양날검. 쌍검으로 바뀌면 스피드 +1, 양날검으로 바뀌면 공격 +1단계
 * - 헤이즈 58 (SG): 기본 돌격 소총. Q · W · E 를 쓰면 기관단총 → 다음 공격 위력 +30% (쓰면 돌격 소총으로).
 *   R 을 쓰면 로켓 (12-11: 로켓 4발 동안 W · E 못 씀, Q 위력 140 · 명중 90 — skill-mech.ts, 다 쏘면 돌격 소총으로)
 * - 데비&마를렌 65: E 를 쓰면 데비(기본) ↔ 마를렌 (12-18 SG "R말고 E야 R은 정상적으로 10레벨에배우게", ER 도 E 가 교대).
 *   데비가 되면 방어 +1, 마를렌이 되면 스피드 +1단계 (12-18 SG 답 '한 단계로 줄이기', 12-11 ~ 12-17 은 R 로 +2 · +1).
 *   데비 · 마를렌이 쓰는 Q · W · E 는 이름 · 효과가 달라요 (BSEO_FORM_SKILL_NAMES, skill-mech.ts, 나무위키 '데비&마를렌').
 *   12-17 SG "마를렌 데비는 변경되게": 마를렌 그림을 따로 렌더해서 그림도 바뀌어요 (65_<방향>_marlene)
 * - 이안 63 (12-17 SG "이안도 변신전 후 모습이있어 그것도 R을통해 변하게"): R 을 쓰면 사람(기본) ↔ 악령.
 *   그림만 바뀌어요 (63_<방향>_ghost, ER 의 악령 상태 모델 Lyanh_Ghost). R 효과는 시트 그대로
 * - 히스이 78 (SG): 기본 1번 칼, 궁극기(R)를 쓰면 3번 칼 (그 전투 동안). 효과는 없어요 (모습만)
 * - 나딘 6 (SG 스킨 진화 메모): 두 번째 진화(스증딜러) 뒤로는 활 → Q 위력 +30%
 *
 * 모습은 실험체마다 기억하고, 교체 · 기절로 전투에서 빠지면 처음 모습으로 돌아가요 (능력 단계처럼).
 */

import { globalScene } from "#app/global-scene";
import { getPokemonNameWithAffix } from "#app/messages";
import { erCodeOfSpecies } from "#data/bseorogue/roster";
import { bseoSkillVoiceKey } from "#data/bseorogue/voice";
import { BattlerTagType } from "#enums/battler-tag-type";
import type { MoveId } from "#enums/move-id";
import { MoveResult } from "#enums/move-result";
import type { SpeciesId } from "#enums/species-id";
import { Stat } from "#enums/stat";
import type { Pokemon } from "#field/pokemon";
import i18next from "i18next";

/** 그림 자리 (render-art.ts BseoRenderSlot 과 같아요) */
export type BseoFormSlot = "idle" | "attack" | "q" | "w" | "e" | "r" | "death";

/** 모습이 바뀔 때 능력 단계 변화 (스탯 이름은 포켓로그 Stat 의 열쇠) */
export interface BseoFormStatChange {
  readonly stats: readonly ("ATK" | "DEF" | "SPATK" | "SPDEF" | "SPD")[];
  readonly stages: number;
}

export interface BseoFormRule {
  /** 무기 모습들 (기본 모습 다음부터) */
  readonly forms: readonly string[];
  /** 지금 모습 · 쓴 자리 → 다음 모습 (undefined = 기본) */
  next(form: string | undefined, slot: BseoFormSlot): string | undefined;
  /** 지금 모습 · 쓰는 자리 → 위력 배율 (없으면 1) */
  power?(form: string | undefined, slot: BseoFormSlot): number;
  /** 그 모습으로 바뀔 때 능력 단계 (기본 모습은 "", 단계가 다른 능력이 섞이면 여러 개) */
  enter?: Readonly<Record<string, BseoFormStatChange | readonly BseoFormStatChange[]>>;
  /** 그 모습으로 바뀔 때 치명타 확률이 오르는 모습 */
  critOn?: readonly string[];
}

/** 순서대로 돌아요: 기본 → 첫째 → … → 기본 */
function cycle(forms: readonly string[], form: string | undefined): string | undefined {
  const all: (string | undefined)[] = [undefined, ...forms];
  return all[(all.indexOf(form) + 1) % all.length];
}

const DAMAGE_SLOTS: readonly BseoFormSlot[] = ["attack", "q", "w", "e", "r"];

export const BSEO_FORM_RULES: Readonly<Record<number, BseoFormRule>> = {
  // 리오: 화궁(기본) ↔ 단궁 (12-11: 화궁 공격 +1 · 단궁 스피드 +1)
  31: {
    forms: ["short"],
    next: (form, slot) => (slot === "q" ? cycle(["short"], form) : form),
    enter: { "": { stats: ["ATK"], stages: 1 }, short: { stats: ["SPD"], stages: 1 } },
  },
  // 알렉스: 권총 → 표창 → 톤파 → 양손검
  27: {
    forms: ["shriken", "tonfa", "twohandsword"],
    next: (form, slot) => (slot === "e" ? cycle(["shriken", "tonfa", "twohandsword"], form) : form),
    enter: {
      tonfa: { stats: ["DEF", "SPDEF"], stages: 1 },
      twohandsword: { stats: ["ATK"], stages: 1 },
    },
    critOn: ["shriken"],
  },
  // 블레어: 쌍검(기본) ↔ 양날검
  84: {
    forms: ["twinblade"],
    next: (form, slot) => (slot === "q" || slot === "w" || slot === "e" ? cycle(["twinblade"], form) : form),
    enter: { "": { stats: ["SPD"], stages: 1 }, twinblade: { stats: ["ATK"], stages: 1 } },
  },
  // 헤이즈 (SG): Q W E → 기관단총(다음 공격 +30%), R → 로켓 (12-11: 4발 다 쏠 때까지, skill-mech.ts 가 돌려놔요)
  58: {
    forms: ["smg", "rl"],
    next: (form, slot) => {
      if (slot === "r") {
        return "rl";
      }
      if (slot === "q") {
        return form === "rl" ? "rl" : "smg";
      }
      if (slot === "w" || slot === "e") {
        return "smg";
      }
      // 기본 공격: 기관단총 효과를 쓰면 돌격 소총으로, 로켓은 Q 까지 그대로
      return slot === "attack" && form === "smg" ? undefined : form;
    },
    power: (form, slot) => (form === "smg" && DAMAGE_SLOTS.includes(slot) ? 1.3 : 1),
  },
  // 데비&마를렌 (12-18 SG): E → 데비(기본) ↔ 마를렌
  65: {
    forms: ["marlene"],
    next: (form, slot) => (slot === "e" ? cycle(["marlene"], form) : form),
    enter: {
      "": { stats: ["DEF"], stages: 1 },
      marlene: { stats: ["SPD"], stages: 1 },
    },
  },
  // 이안 (12-17 SG): R → 사람(기본) ↔ 악령 (모습만)
  63: {
    forms: ["ghost"],
    next: (form, slot) => (slot === "r" ? cycle(["ghost"], form) : form),
  },
  // 히스이 (SG): 기본 1번 칼, R 을 쓰면 3번 칼
  78: {
    forms: ["sword03"],
    next: (form, slot) => (slot === "r" ? "sword03" : form),
  },
};

/** 데비&마를렌 · 이안 (무기가 아니라 사람 · 모습이 바뀌어요, 안내 문구가 달라요) */
const TWINS = 65;
const LYANH = 63;

/** 나딘: 두 번째 스킨 진화(스증딜러) 뒤로는 활 (SG 12-04 엑셀 스킨 진화 메모) */
const NADINE = 6;
const NADINE_BOW = "bow";

/** 스킨 진화 단계 (0 기본 · 1 · 2), 실험체가 아니면 -1 (roster.ts: 종 번호 = 1030 + ER 번호 × 3 + 단계) */
export function bseoSkinStage(speciesId: SpeciesId): number {
  return erCodeOfSpecies(speciesId) == null ? -1 : (speciesId - 1030) % 3;
}

/** 그 종의 처음 모습 (나딘 두 번째 진화 = 활, 나머지 undefined) */
export function bseoBaseForm(speciesId: SpeciesId): string | undefined {
  return erCodeOfSpecies(speciesId) === NADINE && bseoSkinStage(speciesId) === 2 ? NADINE_BOW : undefined;
}

/** 루미(안내 로봇) 렌더 번호 · 경계 모드 2단계 그림 (lumi-finale.ts 가 바꿔요) */
const LUMI_RENDER = 905;

/** 규칙이 있는 실험체의 모습 이름들 (그림을 불러올 것, 렌더 번호) */
export function bseoFormNames(code: number): readonly string[] {
  if (code === NADINE) {
    return [NADINE_BOW];
  }
  if (code === LUMI_RENDER) {
    return ["alert"];
  }
  return BSEO_FORM_RULES[code]?.forms ?? [];
}

/** 실험체마다 지금 모습 (없으면 처음 모습) */
const current = new WeakMap<object, string | undefined>();

export function bseoWeaponForm(actor: object, speciesId: SpeciesId): string | undefined {
  return current.has(actor) ? current.get(actor) : bseoBaseForm(speciesId);
}

/** 모습을 직접 정해요 (루미 경계 모드 2단계) */
export function setBseoWeaponForm(actor: object, form: string | undefined): void {
  current.set(actor, form);
}

/** 전투에서 빠질 때 (교체 · 기절 · 전투 끝) 처음 모습으로 */
export function resetBseoWeaponForm(actor: object): void {
  current.delete(actor);
}

/** 그 기술이 어느 자리인지 (Q W E R, 아니면 기본 공격) */
export function bseoMoveSlot(speciesId: SpeciesId, moveId: MoveId): BseoFormSlot {
  const key = bseoSkillVoiceKey(speciesId, moveId);
  return key === "q" || key === "w" || key === "e" || key === "r" ? key : "attack";
}

/** 위력 배율: 지금 모습으로 이 기술을 쓸 때 (모습이 바뀌기 전 모습 기준) */
export function bseoWeaponFormPower(actor: object, speciesId: SpeciesId, moveId: MoveId): number {
  const code = erCodeOfSpecies(speciesId);
  if (code == null) {
    return 1;
  }
  const slot = bseoMoveSlot(speciesId, moveId);
  const form = bseoWeaponForm(actor, speciesId);
  if (code === NADINE) {
    return form === NADINE_BOW && slot === "q" ? 1.3 : 1;
  }
  return BSEO_FORM_RULES[code]?.power?.(form, slot) ?? 1;
}

/** 모습이 바뀐 결과 (바뀌었을 때 효과를 걸 때 씀) */
export interface BseoFormChange {
  from: string | undefined;
  to: string | undefined;
  stat: BseoFormStatChange | readonly BseoFormStatChange[] | undefined;
  crit: boolean;
}

/** 기술을 다 쓴 뒤: 다음 모습으로 (바뀌었으면 그 변화, 아니면 null) */
export function advanceBseoWeaponForm(actor: object, speciesId: SpeciesId, slot: BseoFormSlot): BseoFormChange | null {
  const code = erCodeOfSpecies(speciesId);
  const rule = code == null ? undefined : BSEO_FORM_RULES[code];
  if (!rule) {
    return null;
  }
  const from = bseoWeaponForm(actor, speciesId);
  const to = rule.next(from, slot);
  current.set(actor, to);
  if (to === from) {
    return null;
  }
  return { from, to, stat: rule.enter?.[to ?? ""], crit: !!to && !!rule.critOn?.includes(to) };
}

/** 모습 이름 (안내 문구). 기본 모습은 실험체마다 */
const FORM_NAMES: Readonly<Record<string, string>> = {
  short: "단궁",
  shriken: "표창",
  tonfa: "톤파",
  twohandsword: "양손검",
  twinblade: "양날검",
  smg: "기관단총",
  rl: "로켓",
  sword03: "3번 칼",
  bow: "활",
  marlene: "마를렌",
  ghost: "악령",
};
const BASE_NAMES: Readonly<Record<number, string>> = {
  31: "화궁",
  27: "권총",
  84: "쌍검",
  58: "돌격 소총",
  78: "1번 칼",
  65: "데비",
  63: "사람",
  6: "석궁",
};

export function bseoFormName(code: number, form: string | undefined): string {
  return form ? (FORM_NAMES[form] ?? form) : (BASE_NAMES[code] ?? "");
}

/**
 * 모습마다 이름이 다른 스킬 (ER 번호 → 모습 → 자리 → 이름). 기본 모습 이름은 시트 그대로예요.
 * 데비&마를렌 (12-18 SG "데비 마를렌 사용하는 스킬이 달라 … 스킬은 나무위키 확인"): 데비 하드 슬래시 · 휠 댄스 ·
 * 엄호해줘, 마를렌! ↔ 마를렌 크레센트 슬래시 · 크레센트 댄스 · 지금이야, 데비! (R 트윈즈 러시는 둘이 같이)
 */
export const BSEO_FORM_SKILL_NAMES: Readonly<
  Record<number, Readonly<Record<string, Partial<Record<"q" | "w" | "e" | "r", string>>>>>
> = {
  [TWINS]: {
    marlene: { q: "크레센트 슬래시", w: "크레센트 댄스", e: "지금이야, 데비!" },
  },
};

/** 그 실험체가 지금 모습으로 쓰는 스킬 이름 (모습마다 다르면 그 이름, 아니면 원래 이름) */
export function bseoFormMoveName(pokemon: Pokemon, moveId: MoveId, name: string): string {
  const speciesId = pokemon.species?.speciesId;
  const code = speciesId == null ? null : erCodeOfSpecies(speciesId);
  const names = code == null ? undefined : BSEO_FORM_SKILL_NAMES[code];
  if (!names) {
    return name;
  }
  const form = bseoWeaponForm(pokemon, speciesId);
  const slot = bseoMoveSlot(speciesId, moveId);
  return (form && slot !== "attack" ? names[form]?.[slot] : undefined) ?? name;
}

/**
 * 기술이 끝났을 때 (move-end-phase.ts): 방금 성공한 기술의 자리로 모습을 바꾸고, 바뀌었으면 효과 (능력 단계 · 치명타) + 안내
 */
export function bseoAfterMove(pokemon: Pokemon): void {
  const speciesId = pokemon.species.speciesId;
  const code = erCodeOfSpecies(speciesId);
  if (code == null || !BSEO_FORM_RULES[code]) {
    return;
  }
  const last = pokemon.getLastXMoves(1)[0];
  if (!last || last.result !== MoveResult.SUCCESS) {
    return;
  }
  const change = advanceBseoWeaponForm(pokemon, speciesId, bseoMoveSlot(speciesId, last.move));
  if (!change || !pokemon.isActive(true)) {
    return;
  }
  const { phaseManager } = globalScene;
  phaseManager.queueMessage(
    // 데비&마를렌은 무기가 아니라 사람이, 이안은 모습이 바뀌어요
    i18next.t(
      code === TWINS ? "battle:bseoTwinSwap" : code === LYANH ? "battle:bseoShapeForm" : "battle:bseoWeaponForm",
      {
        pokemonName: getPokemonNameWithAffix(pokemon),
        formName: bseoFormName(code, change.to),
      },
    ),
  );
  const stats = change.stat ? ([] as BseoFormStatChange[]).concat(change.stat) : [];
  if (stats.length > 0) {
    phaseManager.unshiftNew("StatStageChangePhase", {
      battlerIndex: pokemon.getBattlerIndex(),
      changes: stats.flatMap(c => c.stats.map(s => ({ stat: Stat[s], stages: c.stages }))),
      sourcePokemon: pokemon,
    });
  }
  if (change.crit) {
    pokemon.addTag(BattlerTagType.CRIT_BOOST);
  }
}
