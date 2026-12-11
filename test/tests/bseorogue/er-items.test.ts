/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { BSEO_ER_GRADE_NAME, bseoErGradeName } from "#data/bseorogue/er-grade";
import { bseoRewardOff } from "#data/bseorogue/reward-filter";
import { ModifierTier } from "#enums/modifier-tier";
import { getModifierTierTextTint } from "#ui/text";
// 12-11 SG "라운드 클리어 후 나오는 아이템도 이리템으로": 지닌 물건 12개 → ER 장비 이름 · 그림, 보상 등급 = ER 등급
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "../../..");
const modifierType = JSON.parse(readFileSync(join(ROOT, "locales/ko/modifier-type.json"), "utf-8")).ModifierType;
const sources = JSON.parse(readFileSync(join(ROOT, "assets/er/item-sources.json"), "utf-8"));

/** 포켓로그 ID → [ER 장비 이름, 그림 파일 이름(items 아틀라스)] */
const ER_EQUIPMENT: Record<string, [string, string]> = {
  LEFTOVERS: ["성기사의 갑옷", "leftovers"],
  SHELL_BELL: ["스텔라 스텝", "shell_bell"],
  FOCUS_BAND: ["기사단장의 투구", "focus_band"],
  KINGS_ROCK: ["제국 왕관", "kings_rock"],
  GRIP_CLAW: ["해적 깃발", "grip_claw"],
  SCOPE_LENS: ["바이탈 센서", "scope_lens"],
  REVIVER_SEED: ["방탄조끼", "reviver_seed"],
  QUICK_CLAW: ["전투화", "quick_claw"],
  GOLDEN_PUNCH: ["금팔찌", "golden_punch"],
  WIDE_LENS: ["렌즈", "wide_lens"],
  MULTI_LENS: ["트리플 포커스", "zoom_lens"],
  HEALING_CHARM: ["클라다 반지", "healing_charm"],
};

describe("블서로그 보상 아이템 = 이터널 리턴 아이템 (12-11)", () => {
  it("지닌 물건 12개는 ER 장비 이름이고, 그림은 그 장비 (나무위키 · 팬키트 ER 그림 도트)", () => {
    for (const [id, [name, icon]] of Object.entries(ER_EQUIPMENT)) {
      expect(modifierType[id]?.name, id).toBe(name);
      expect(existsSync(join(ROOT, "assets/er/item", `${icon}.png`)), icon).toBe(true);
      expect(sources[icon]?.name ?? "", icon).toContain(name);
    }
  });

  it("설명에 장비 부위를 적어요 (포켓몬 말 '돈' · '도구' 없이)", () => {
    for (const id of [
      "LEFTOVERS",
      "SHELL_BELL",
      "FOCUS_BAND",
      "KINGS_ROCK",
      "SCOPE_LENS",
      "REVIVER_SEED",
      "QUICK_CLAW",
    ]) {
      expect(modifierType[id].description, id).toMatch(/^(머리|옷|팔\/장식|다리|카메라) 장비 · /);
    }
    for (const id of ["GOLDEN_PUNCH", "AMULET_COIN", "ContactHeldItemTransferChanceModifierType"]) {
      expect(modifierType[id].description, id).not.toMatch(/돈|도구/);
    }
  });

  it("'휴대용 생성기' 하나로 합침 (12-11 SG \"합쳐줘\"): 경험치 나눔이 희귀도 고정까지, 희귀도 고정 아이템은 보상에서 빠져요", () => {
    expect(bseoRewardOff("LOCK_CAPSULE")).toBe(true);
    expect(bseoRewardOff("EXP_SHARE")).toBe(false);
    expect(modifierType.EXP_SHARE.name).toBe("휴대용 생성기");
    expect(modifierType.EXP_SHARE.description).toContain("희귀도");
    const ui = readFileSync(join(ROOT, "src/ui/handlers/modifier-select-ui-handler.ts"), "utf-8");
    expect(ui).toMatch(/m instanceof LockModifierTiersModifier \|\| m instanceof ExpShareModifier/);
  });

  it("보상 등급 = ER 등급 이름 · 색 (일반 · 고급 · 희귀 · 영웅 · 전설 · 초월), 색은 모두 달라요", () => {
    expect(bseoErGradeName(ModifierTier.ROGUE)).toBe("영웅");
    expect(bseoErGradeName(ModifierTier.MASTER)).toBe("전설");
    expect(bseoErGradeName(undefined)).toBe("");
    const tiers = Object.keys(BSEO_ER_GRADE_NAME).map(Number) as ModifierTier[];
    expect(tiers).toHaveLength(6);
    expect(new Set(tiers.map(t => getModifierTierTextTint(t))).size).toBe(6);
    // 영웅은 보라, 전설은 노랑 쪽 (ER 아이템 칸 색)
    const rgb = (c: number) => [(c >> 16) & 255, (c >> 8) & 255, c & 255];
    const [er, eg, eb] = rgb(getModifierTierTextTint(ModifierTier.ROGUE));
    expect(eb).toBeGreaterThan(eg);
    expect(er).toBeGreaterThan(eg);
    const [lr, lg, lb] = rgb(getModifierTierTextTint(ModifierTier.MASTER));
    expect(lr).toBeGreaterThan(lb);
    expect(lg).toBeGreaterThan(lb);
  });
});
