/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-11 SG "캐릭터 크기도 확인해 평균맞춰 · 작은 캐릭터는 작게 큰 캐릭터는 크게" (render-size.ts, scripts/er-render/render_size.py)
import { ER_CHARACTERS } from "#data/bseorogue/er-data";
import { BSEO_SKIN_RENDER_STEP, bseoRenderSize } from "#data/bseorogue/render-art";
import { BSEO_RENDER } from "#data/bseorogue/render-manifest";
import { BSEO_ER_HEIGHT_CM, BSEO_RENDER_SIZE } from "#data/bseorogue/render-size";
import { describe, expect, it } from "vitest";

const codes = Object.keys(ER_CHARACTERS)
  .map(Number)
  .filter(c => BSEO_RENDER[c] != null);

describe("블서로그 실험체 크기 배율 (12-11)", () => {
  it("렌더가 있는 실험체 모두 ER 키 · 크기 배율이 있고, 0.75 ~ 1.35 · 평균 약 1", () => {
    expect(codes.length).toBeGreaterThanOrEqual(91);
    for (const c of codes) {
      expect(BSEO_ER_HEIGHT_CM[c], `${c} 키`).toBeGreaterThan(130);
      expect(BSEO_RENDER_SIZE[c], `${c} 배율`).toBeGreaterThanOrEqual(0.75);
      expect(BSEO_RENDER_SIZE[c], `${c} 배율`).toBeLessThanOrEqual(1.35);
    }
    const mean = codes.reduce((s, c) => s + BSEO_RENDER_SIZE[c], 0) / codes.length;
    expect(mean).toBeGreaterThan(0.95);
    expect(mean).toBeLessThan(1.05);
  });

  it("작은 실험체는 작게 · 큰 실험체는 크게: 레니(145cm) < 평균 < 마커스(203cm)", () => {
    const byName = (ko: string) => codes.find(c => ER_CHARACTERS[c].name === ko) ?? -1;
    const leni = byName("레니");
    const markus = byName("마커스");
    expect(BSEO_ER_HEIGHT_CM[leni]).toBeLessThan(BSEO_ER_HEIGHT_CM[markus]);
    expect(bseoRenderSize(leni)).toBeLessThan(1);
    expect(bseoRenderSize(markus)).toBeGreaterThan(1.1);
  });

  it("스킨 그림은 기본 실험체 배율, 보스 · 야생동물 · 없는 번호는 1", () => {
    const c = codes[0];
    expect(bseoRenderSize(BSEO_SKIN_RENDER_STEP + c)).toBe(BSEO_RENDER_SIZE[c]);
    expect(bseoRenderSize(2 * BSEO_SKIN_RENDER_STEP + c)).toBe(BSEO_RENDER_SIZE[c]);
    expect(bseoRenderSize(999)).toBe(1);
  });
});
