/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-11 SG "캐릭터 크기도 확인해 평균맞춰 · 작은 캐릭터는 작게 큰 캐릭터는 크게" (render-size.ts, scripts/er-render/render_size.py)
import { ER_CHARACTERS } from "#data/bseorogue/er-data";
import { BSEO_SKIN_RENDER_STEP, bseoRenderSize } from "#data/bseorogue/render-art";
import { BSEO_RENDER } from "#data/bseorogue/render-manifest";
import { BSEO_ER_HEIGHT_CM, BSEO_RENDER_FORM_SIZE, BSEO_RENDER_SIZE } from "#data/bseorogue/render-size";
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

  it("스킨 그림은 기본 실험체 배율 × 그 스킨 몸 크기 맞춤(12-17), 보스 · 야생동물 · 없는 번호는 1", () => {
    for (const c of codes) {
      for (const step of [1, 2]) {
        const code = step * BSEO_SKIN_RENDER_STEP + c;
        expect(bseoRenderSize(code), `${code}`).toBeCloseTo(
          BSEO_RENDER_SIZE[c] * (BSEO_RENDER_FORM_SIZE[`${code}`] ?? 1),
        );
      }
    }
    expect(bseoRenderSize(999)).toBe(1);
  });

  it("12-17 SG '크기맞추고 … 실험체 키에따라 비율 조정': 그림이 있는 스킨 · 무기 모습은 전부 몸 크기 배율이 있어요", () => {
    for (const [code, views] of Object.entries(BSEO_RENDER)) {
      const n = Number(code);
      if (n >= BSEO_SKIN_RENDER_STEP && n < 3 * BSEO_SKIN_RENDER_STEP && views) {
        expect(BSEO_RENDER_FORM_SIZE[code], `${code}`).toBeDefined();
      }
    }
    for (const v of Object.values(BSEO_RENDER_FORM_SIZE)) {
      expect(v).toBeGreaterThanOrEqual(0.6);
      expect(v).toBeLessThanOrEqual(1.6);
    }
  });

  it("12-17 변신 모습 · 스킨: 1 m 가 기본 그림과 같은 크기가 되게 기본 배율에 더 곱해요 (render_size.py, heights-forms-1217.tsv)", () => {
    // 큰 칼을 위로 든 데비 진화1(1065)은 렌더가 몸을 작게 그려서 크게 되돌려요
    expect(BSEO_RENDER_FORM_SIZE["1065"]).toBeGreaterThan(1.2);
    expect(bseoRenderSize(1065)).toBeCloseTo(BSEO_RENDER_SIZE[65] * BSEO_RENDER_FORM_SIZE["1065"]);
    // 모습 그림: 마를렌 · 이안 악령 (기본 · 스킨 모두)
    for (const key of ["65_marlene", "1065_marlene", "2065_marlene", "63_ghost", "1063_ghost", "2063_ghost"]) {
      expect(BSEO_RENDER_FORM_SIZE[key], key).toBeGreaterThan(0.6);
      expect(BSEO_RENDER_FORM_SIZE[key], key).toBeLessThan(1.6);
    }
    expect(bseoRenderSize(65, "marlene")).toBeCloseTo(BSEO_RENDER_SIZE[65] * BSEO_RENDER_FORM_SIZE["65_marlene"]);
    // 안 잰 그림 · 기본 그림은 그대로
    expect(bseoRenderSize(65)).toBe(BSEO_RENDER_SIZE[65]);
  });
});
