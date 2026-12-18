/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { bseoCharacter, bseoSpeciesId } from "#data/bseorogue/roster";
import { SKILL_MOVES } from "#data/bseorogue/skill-moves";
import {
  advanceBseoWeaponForm,
  BSEO_FORM_RULES,
  bseoBaseForm,
  bseoFormMoveName,
  bseoFormName,
  bseoSkinStage,
  bseoWeaponForm,
  bseoWeaponFormPower,
  resetBseoWeaponForm,
  setBseoWeaponForm,
} from "#data/bseorogue/weapon-forms";
import type { Pokemon } from "#field/pokemon";
import { describe, expect, it } from "vitest";

/** ER 번호의 Q W E R 기술 */
const skill = (code: number, i: number) => SKILL_MOVES[code][i];

describe("블서로그 무기 모습 (12-04 SG 엑셀 '무기 모습 효과')", () => {
  it("헤이즈: Q W E → 기관단총(다음 공격 +30%), R → 로켓 (12-11: 4발 다 쏠 때까지, skill-mech.ts)", () => {
    const haze = {};
    const id = bseoSpeciesId(58);
    const r = BSEO_FORM_RULES[58];
    expect(r.next(undefined, "w")).toBe("smg");
    expect(r.next("smg", "attack")).toBeUndefined();
    expect(r.next(undefined, "r")).toBe("rl");
    expect(r.next("rl", "q")).toBe("rl");
    expect(r.next("rl", "attack")).toBe("rl");
    // 실험체마다 기억하고 위력은 바뀌기 전 모습으로
    expect(bseoWeaponFormPower(haze, id, skill(58, 0))).toBe(1);
    advanceBseoWeaponForm(haze, id, "r");
    expect(bseoWeaponForm(haze, id)).toBe("rl");
    // 로켓 Q 위력(140)은 skill-mech.ts 가 정해요
    expect(bseoWeaponFormPower(haze, id, skill(58, 0))).toBe(1);
    expect(bseoWeaponFormPower(haze, id, skill(58, 1))).toBe(1);
    // 로켓으로 Q 를 써도 로켓 그대로 (다 쏘면 skill-mech.ts 가 돌격 소총으로) → 돌아온 뒤 W 로 기관단총
    advanceBseoWeaponForm(haze, id, "q");
    expect(bseoWeaponForm(haze, id)).toBe("rl");
    resetBseoWeaponForm(haze);
    advanceBseoWeaponForm(haze, id, "w");
    expect(bseoWeaponForm(haze, id)).toBe("smg");
    expect(bseoWeaponFormPower(haze, id, skill(58, 2))).toBe(1.3);
    resetBseoWeaponForm(haze);
    expect(bseoWeaponForm(haze, id)).toBeUndefined();
  });

  it("리오 화궁 ↔ 단궁 (12-11: 단궁이 되면 스피드 +1, 화궁이 되면 공격 +1), 알렉스 E 마다 무기와 효과", () => {
    const rio = {};
    const rioId = bseoSpeciesId(31);
    expect(bseoWeaponFormPower(rio, rioId, skill(31, 1))).toBe(1);
    const c = advanceBseoWeaponForm(rio, rioId, "q");
    expect(c?.to).toBe("short");
    expect(c?.stat).toEqual({ stats: ["SPD"], stages: 1 });
    expect(advanceBseoWeaponForm(rio, rioId, "q")?.stat).toEqual({ stats: ["ATK"], stages: 1 });
    expect(bseoFormName(31, undefined)).toBe("화궁");

    const alex = {};
    const alexId = bseoSpeciesId(27);
    expect(advanceBseoWeaponForm(alex, alexId, "q")).toBeNull();
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.crit).toBe(true);
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.stat).toEqual({ stats: ["DEF", "SPDEF"], stages: 1 });
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.to).toBe("twohandsword");
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.to).toBeUndefined();
    expect(bseoFormName(27, undefined)).toBe("권총");
  });

  it('데비&마를렌 (12-18 SG "R말고 E야"): E 마다 데비 ↔ 마를렌, 교대 능력은 한 단계 (R 은 안 바뀜)', () => {
    const twins = {};
    const id = bseoSpeciesId(65);
    expect(advanceBseoWeaponForm(twins, id, "q")).toBeNull();
    expect(advanceBseoWeaponForm(twins, id, "r")).toBeNull();
    const toMarlene = advanceBseoWeaponForm(twins, id, "e");
    expect(toMarlene?.to).toBe("marlene");
    expect(toMarlene?.stat).toEqual({ stats: ["SPD"], stages: 1 });
    expect(advanceBseoWeaponForm(twins, id, "e")?.stat).toEqual({ stats: ["DEF"], stages: 1 });
    expect(bseoFormName(65, "marlene")).toBe("마를렌");
  });

  it("데비&마를렌 스킬 이름: 마를렌일 때는 마를렌 스킬 (나무위키), 데비 · 다른 실험체는 시트 이름", () => {
    const twinsId = bseoSpeciesId(65);
    const twins = { species: { speciesId: twinsId } } as unknown as Pokemon;
    const names = [0, 1, 2, 3].map(i => bseoFormMoveName(twins, skill(65, i), `원래${i}`));
    expect(names).toEqual(["원래0", "원래1", "원래2", "원래3"]);
    setBseoWeaponForm(twins, "marlene");
    expect([0, 1, 2, 3].map(i => bseoFormMoveName(twins, skill(65, i), `원래${i}`))).toEqual([
      "크레센트 슬래시",
      "크레센트 댄스",
      "지금이야, 데비!",
      "원래3",
    ]);
    expect(bseoCharacter(65)?.skills.map(s => s.name)).toEqual([
      "하드 슬래시",
      "휠 댄스",
      "엄호해줘, 마를렌!",
      "트윈즈 러시",
    ]);
    const jackie = { species: { speciesId: bseoSpeciesId(1) } } as unknown as Pokemon;
    expect(bseoFormMoveName(jackie, skill(1, 0), "그대로")).toBe("그대로");
  });

  it("히스이: R 을 쓰면 3번 칼 (그대로 유지)", () => {
    const r = BSEO_FORM_RULES[78];
    expect(r.next(undefined, "q")).toBeUndefined();
    expect(r.next(undefined, "r")).toBe("sword03");
    expect(r.next("sword03", "e")).toBe("sword03");
  });

  it("나딘: 두 번째 스킨 진화 뒤로는 활, Q 위력 +30%", () => {
    const nadine = {};
    expect(bseoSkinStage(bseoSpeciesId(6, 2))).toBe(2);
    expect(bseoBaseForm(bseoSpeciesId(6))).toBeUndefined();
    expect(bseoBaseForm(bseoSpeciesId(6, 1))).toBeUndefined();
    expect(bseoBaseForm(bseoSpeciesId(6, 2))).toBe("bow");
    expect(bseoWeaponFormPower(nadine, bseoSpeciesId(6, 2), skill(6, 0))).toBe(1.3);
    expect(bseoWeaponFormPower(nadine, bseoSpeciesId(6, 2), skill(6, 1))).toBe(1);
    expect(bseoWeaponFormPower(nadine, bseoSpeciesId(6), skill(6, 0))).toBe(1);
  });

  it("12-17 SG: 이안은 R 로 모습이 바뀌고 처음부터 Q W E R 4개 · 12-18: 데비&마를렌은 R 을 10레벨에", () => {
    const lyanh = {};
    const id = bseoSpeciesId(63);
    expect(BSEO_FORM_RULES[63].forms).toEqual(["ghost"]);
    expect(advanceBseoWeaponForm(lyanh, id, "q")).toBeNull();
    expect(advanceBseoWeaponForm(lyanh, id, "r")?.to).toBe("ghost");
    expect(bseoFormName(63, "ghost")).toBe("악령");
    expect(advanceBseoWeaponForm(lyanh, id, "w")).toBeNull();
    expect(advanceBseoWeaponForm(lyanh, id, "r")?.to).toBeUndefined();
    expect(bseoFormName(63, undefined)).toBe("사람");
    expect(BSEO_FORM_RULES[65].next(undefined, "r")).toBeUndefined();
    expect(BSEO_FORM_RULES[65].next(undefined, "e")).toBe("marlene");
    expect(bseoCharacter(63)?.skills.map(s => s.level)).toEqual([1, 1, 1, 1]);
    expect(bseoCharacter(65)?.skills.map(s => s.level)).toEqual([1, 1, 1, 10]);
    // 다른 실험체는 그대로 (Q W 1 · E 5 · R 10)
    expect(bseoCharacter(1)?.skills.map(s => s.level)).toEqual([1, 1, 5, 10]);
  });
});
