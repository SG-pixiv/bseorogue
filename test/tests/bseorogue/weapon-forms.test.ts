/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { bseoSpeciesId } from "#data/bseorogue/roster";
import { SKILL_MOVES } from "#data/bseorogue/skill-moves";
import {
  advanceBseoWeaponForm,
  BSEO_FORM_RULES,
  bseoBaseForm,
  bseoFormName,
  bseoSkinStage,
  bseoWeaponForm,
  bseoWeaponFormPower,
  resetBseoWeaponForm,
} from "#data/bseorogue/weapon-forms";
import { describe, expect, it } from "vitest";

/** ER 번호의 Q W E R 기술 */
const skill = (code: number, i: number) => SKILL_MOVES[code][i];

describe("블서로그 무기 모습 (12-04 SG 엑셀 '무기 모습 효과')", () => {
  it("헤이즈: Q W E → 기관단총(다음 공격 +30%), R → 로켓(다음 Q +50%), 쓰면 돌격 소총으로", () => {
    const haze = {};
    const id = bseoSpeciesId(58);
    const r = BSEO_FORM_RULES[58];
    expect(r.next(undefined, "w")).toBe("smg");
    expect(r.next("smg", "attack")).toBeUndefined();
    expect(r.next(undefined, "r")).toBe("rl");
    expect(r.next("rl", "q")).toBeUndefined();
    expect(r.next("rl", "attack")).toBe("rl");
    // 실험체마다 기억하고 위력은 바뀌기 전 모습으로
    expect(bseoWeaponFormPower(haze, id, skill(58, 0))).toBe(1);
    advanceBseoWeaponForm(haze, id, "r");
    expect(bseoWeaponForm(haze, id)).toBe("rl");
    expect(bseoWeaponFormPower(haze, id, skill(58, 0))).toBe(1.5);
    expect(bseoWeaponFormPower(haze, id, skill(58, 1))).toBe(1);
    // 로켓으로 Q 를 쓰면 돌격 소총으로 → W 로 기관단총
    advanceBseoWeaponForm(haze, id, "q");
    expect(bseoWeaponForm(haze, id)).toBeUndefined();
    advanceBseoWeaponForm(haze, id, "w");
    expect(bseoWeaponForm(haze, id)).toBe("smg");
    expect(bseoWeaponFormPower(haze, id, skill(58, 2))).toBe(1.3);
    resetBseoWeaponForm(haze);
    expect(bseoWeaponForm(haze, id)).toBeUndefined();
  });

  it("리오 장궁 +20% · 단궁으로 바뀌면 스피드 +1, 알렉스 E 마다 무기와 효과", () => {
    const rio = {};
    const rioId = bseoSpeciesId(31);
    expect(bseoWeaponFormPower(rio, rioId, skill(31, 1))).toBe(1.2);
    const c = advanceBseoWeaponForm(rio, rioId, "q");
    expect(c?.to).toBe("short");
    expect(c?.stat).toEqual({ stats: ["SPD"], stages: 1 });
    expect(bseoWeaponFormPower(rio, rioId, skill(31, 1))).toBe(1);

    const alex = {};
    const alexId = bseoSpeciesId(27);
    expect(advanceBseoWeaponForm(alex, alexId, "q")).toBeNull();
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.crit).toBe(true);
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.stat).toEqual({ stats: ["DEF", "SPDEF"], stages: 1 });
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.to).toBe("twohandsword");
    expect(advanceBseoWeaponForm(alex, alexId, "e")?.to).toBeUndefined();
    expect(bseoFormName(27, undefined)).toBe("권총");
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
});
