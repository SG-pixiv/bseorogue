/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { FOOT_Y } from "#data/bseorogue/placeholder-art";
import {
  BSEO_RENDER_SLOTS,
  type BseoRenderData,
  bseoRenderAnimKey,
  bseoRenderCode,
  bseoRenderFile,
  hiResTrim,
  RENDER_CELL,
  RENDER_FOOT_Y,
} from "#data/bseorogue/render-art";
import { BSEO_RENDER, BSEO_RENDER_K } from "#data/bseorogue/render-manifest";
import { BSEO_CHARACTERS, bseoSpeciesId } from "#data/bseorogue/roster";
// 3D 렌더 그림 (12-02, docs 4-33): 묶음 파일 · 목록 · 칸 좌표 · 동작 고르기
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ASSETS = join(__dirname, "../../../assets");

/** 렌더가 잘못돼서 뺀 실험체 (docs 4-33) · 모델이 없는 실험체 */
const SKIPPED = [8, 17, 77, 82, 83, 85, 86];
const NO_MODEL = [87, 89];

describe("블서로그 3D 렌더 그림 (12-02)", () => {
  it("발 기준점은 팬키트 그림과 같은 자리 (96칸, 아래에서 3칸 위)", () => {
    expect(RENDER_CELL).toBe(96);
    expect(RENDER_FOOT_Y).toBe(FOOT_Y);
  });

  it("고해상도 조각 → 칸 좌표: 발 기준점에서 떨어진 거리 ÷ k", () => {
    // 묶음 픽셀 조각 120×270, 왼쪽 위가 발 기준점에서 (-60, -255)
    const t = hiResTrim([10, 20, 120, 270, -60, -255], 3);
    expect(t).toEqual({ x: 48 - 20, y: 93 - 85, w: 40, h: 90 });
    // 그림 아래쪽이 칸 밖(발보다 아래)으로 나가도 돼요
    const low = hiResTrim([0, 0, 30, 30, -15, 6], 3);
    expect(low.y + low.h).toBeGreaterThan(RENDER_FOOT_Y);
  });

  it("목록: 82명 · 앞뒤 모두, 뺀 7명 · 모델 없는 2명은 없음", () => {
    const codes = Object.keys(BSEO_RENDER).map(Number);
    expect(codes).toHaveLength(82);
    for (const code of [...SKIPPED, ...NO_MODEL]) {
      expect(BSEO_RENDER[code], `${code}`).toBeUndefined();
    }
    for (const code of codes) {
      expect(BSEO_RENDER[code].front, `${code} front`).toBeDefined();
      expect(BSEO_RENDER[code].back, `${code} back`).toBeDefined();
    }
    expect(BSEO_RENDER_K).toBe(3);
  });

  it("목록의 실험체는 모두 게임에 있고, 종 → ER 번호로 찾아져요 (스킨 진화 모습도 같은 그림)", () => {
    const inGame = new Set(BSEO_CHARACTERS.map(c => c.erCode));
    for (const code of Object.keys(BSEO_RENDER).map(Number)) {
      expect(inGame.has(code), `${code}`).toBe(true);
      expect(bseoRenderCode(bseoSpeciesId(code), "front")).toBe(code);
      expect(bseoRenderCode(bseoSpeciesId(code, 1), "back")).toBe(code);
    }
    expect(bseoRenderCode(bseoSpeciesId(8), "front")).toBeNull();
  });

  it("파일: 묶음 · JSON · 서 있기 첫 장이 다 있고, 조각이 묶음 안에 · 서 있기 첫 장 크기가 목록과 같아요", () => {
    for (const [codeS, views] of Object.entries(BSEO_RENDER)) {
      const code = Number(codeS);
      for (const view of ["front", "back"] as const) {
        const files = (["sheet", "json", "still"] as const).map(k => join(ASSETS, bseoRenderFile(code, view, k)));
        for (const f of files) {
          expect(statSync(f).size, f).toBeGreaterThan(0);
        }
        const data = JSON.parse(readFileSync(files[1], "utf8")) as BseoRenderData;
        expect(data.k).toBe(BSEO_RENDER_K);
        expect(data.slots.idle?.length, `${code} ${view} idle`).toBeGreaterThan(0);
        for (const [slot, pieces] of Object.entries(data.slots)) {
          expect(BSEO_RENDER_SLOTS as readonly string[]).toContain(slot);
          for (const p of pieces) {
            expect(p).toHaveLength(6);
            expect(p[2]).toBeGreaterThan(0);
            expect(p[3]).toBeGreaterThan(0);
          }
        }
        const [, , w, h, dx, dy] = data.slots.idle![0];
        expect(views[view]).toEqual([dx, dy, w, h]);
      }
    }
  });

  it("묶음 그림은 4096 픽셀 안 (그래픽 카드 한계) · 전체 크기", () => {
    let total = 0;
    for (const f of readdirSync(join(ASSETS, "er/render/char"))) {
      total += statSync(join(ASSETS, "er/render/char", f)).size;
      if (!f.endsWith(".webp") || f.includes("_still")) {
        continue;
      }
      const buf = readFileSync(join(ASSETS, "er/render/char", f));
      // WebP VP8X: 캔버스 크기 = 24비트 (값 + 1)
      expect(buf.toString("ascii", 12, 16), f).toBe("VP8X");
      const w = buf.readUIntLE(24, 3) + 1;
      const h = buf.readUIntLE(27, 3) + 1;
      expect(Math.max(w, h), f).toBeLessThanOrEqual(4096);
    }
    expect(total / 1024 / 1024).toBeLessThan(130);
  });

  it("동작 열쇠는 실험체 · 방향 · 자리마다 달라요", () => {
    expect(bseoRenderAnimKey(30, "front", "idle")).toBe("bseo_render_30_front_idle");
    expect(bseoRenderAnimKey(30, "back", "q")).not.toBe(bseoRenderAnimKey(30, "front", "q"));
  });
});
