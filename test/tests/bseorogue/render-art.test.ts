/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { FOOT_Y } from "#data/bseorogue/placeholder-art";
import {
  BSEO_EXTRA_RENDER,
  BSEO_RENDER_SLOTS,
  BSEO_SKIN_RENDER_STEP,
  type BseoRenderData,
  bseoRenderAnimKey,
  bseoRenderBaseCode,
  bseoRenderCode,
  bseoRenderFile,
  bseoRenderForms,
  bseoRenderNextForm,
  hiResTrim,
  RENDER_CELL,
  RENDER_FOOT_Y,
} from "#data/bseorogue/render-art";
import { BSEO_RENDER, BSEO_RENDER_FORMS, BSEO_RENDER_K } from "#data/bseorogue/render-manifest";
import { BSEO_CHARACTERS, bseoSpeciesId } from "#data/bseorogue/roster";
import { SpeciesId } from "#enums/species-id";
// 3D 렌더 그림 (12-02, docs 4-33): 묶음 파일 · 목록 · 칸 좌표 · 동작 고르기
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ASSETS = join(__dirname, "../../../assets");

/** 아직 다시 렌더를 기다리는 실험체 (12-03 새벽 fix-1202b 로 다 들어옴, 91명) */
const SKIPPED: number[] = [];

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

  it("목록: 91명 중 기다리는 실험체 빼고 모두 · 앞뒤 모두 (+ 보스 · 야생동물 9xx)", () => {
    const codes = Object.keys(BSEO_RENDER).map(Number);
    expect(codes.filter(c => c < 900)).toHaveLength(91 - SKIPPED.length);
    for (const code of SKIPPED) {
      expect(BSEO_RENDER[code], `${code}`).toBeUndefined();
    }
    for (const code of codes) {
      expect(BSEO_RENDER[code].front, `${code} front`).toBeDefined();
      expect(BSEO_RENDER[code].back, `${code} back`).toBeDefined();
    }
    expect(BSEO_RENDER_K).toBe(3);
  });

  it("목록의 실험체는 모두 게임에 있고, 종 → ER 번호로 찾아져요 (스킨 진화 그림이 없으면 기본 그림)", () => {
    const inGame = new Set(BSEO_CHARACTERS.map(c => c.erCode));
    for (const code of Object.keys(BSEO_RENDER)
      .map(Number)
      .filter(c => c < 900)) {
      expect(inGame.has(code), `${code}`).toBe(true);
      expect(bseoRenderCode(bseoSpeciesId(code), "front")).toBe(code);
      const skin1 = BSEO_SKIN_RENDER_STEP + code;
      expect(bseoRenderCode(bseoSpeciesId(code, 1), "back")).toBe(BSEO_RENDER[skin1]?.back ? skin1 : code);
    }
    // 기다리는 실험체는 그림이 없어요 (팬키트 · 카드 그림으로)
    for (const code of SKIPPED) {
      expect(bseoRenderCode(bseoSpeciesId(code), "front")).toBeNull();
    }
  });

  it("스킨 진화 그림 (12-10): 번호 = 단계 × 1000 + ER 번호, 그 단계 종이 그 그림을 써요", () => {
    const inGame = new Set(BSEO_CHARACTERS.map(c => c.erCode));
    const skins = Object.keys(BSEO_RENDER)
      .map(Number)
      .filter(c => c >= BSEO_SKIN_RENDER_STEP);
    expect(skins.length).toBeGreaterThan(100);
    for (const code of skins) {
      const stage = Math.floor(code / BSEO_SKIN_RENDER_STEP);
      const er = bseoRenderBaseCode(code);
      expect([1, 2], `${code}`).toContain(stage);
      expect(inGame.has(er), `${code}`).toBe(true);
      expect(BSEO_RENDER[er], `${code} 기본 그림`).toBeDefined();
      expect(bseoRenderCode(bseoSpeciesId(er, stage), "front")).toBe(code);
      expect(bseoRenderCode(bseoSpeciesId(er), "front")).toBe(er);
    }
  });

  it("보스 · 야생동물 렌더 (12-04): 종 → 9xx 번호, 기술 표 순서대로 Q W E R", () => {
    for (const [speciesS, code] of Object.entries(BSEO_EXTRA_RENDER)) {
      const speciesId = Number(speciesS) as SpeciesId;
      if (BSEO_RENDER[code!]) {
        expect(bseoRenderCode(speciesId, "front"), `${speciesId}`).toBe(code);
      } else {
        expect(bseoRenderCode(speciesId, "front"), `${speciesId}`).toBeNull();
      }
    }
    // 루미 · 알파 · 늑대는 들어 있어요
    expect(bseoRenderCode(SpeciesId.BSEO_LUMI, "back")).toBe(905);
    expect(bseoRenderCode(SpeciesId.BSEO_ALPHA, "front")).toBe(901);
    expect(bseoRenderCode(SpeciesId.BSEO_WOLF, "front")).toBe(915);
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
    // 91명 + 무기 모습(블레어 · 리오 · 알렉스) 에 맞춰 160MB (12-02 밤, 130 → 160).
    // 12-10 스킨 진화 그림(170칸쯤)을 더해 560MB — 그림은 그 실험체 · 단계가 나올 때만 받아요 (loadBseoRender)
    expect(total / 1024 / 1024).toBeLessThan(560);
    // 파일 수백 개를 읽어서 다른 시험과 같이 돌 때 느릴 수 있어요 (12-11 한 번 시간 넘김)
  }, 30_000);

  it("동작 열쇠는 실험체 · 방향 · 자리 · 무기 모습마다 달라요", () => {
    expect(bseoRenderAnimKey(30, "front", "idle")).toBe("bseo_render_30_front_idle");
    expect(bseoRenderAnimKey(30, "back", "q")).not.toBe(bseoRenderAnimKey(30, "front", "q"));
    expect(bseoRenderAnimKey(84, "front", "q", "twinblade")).toBe("bseo_render_84_front_twinblade_q");
    expect(bseoRenderFile(84, "back", "sheet", "twinblade")).toBe("er/render/char/84_back_twinblade.webp");
    // 서 있기 첫 장은 기본 모습 한 장
    expect(bseoRenderFile(84, "back", "still", "twinblade")).toBe("er/render/char/84_back_still.webp");
  });

  it("스킬에 따라 바뀌는 무기 모습: 파일이 앞뒤 다 있고, 블레어 Q W E · 리오 Q · 알렉스 E 를 쓰면 모습이 바뀌어요", () => {
    for (const [codeS, forms] of Object.entries(BSEO_RENDER_FORMS)) {
      const code = Number(codeS);
      expect(BSEO_RENDER[code], `${code}`).toBeDefined();
      for (const form of forms) {
        for (const view of ["front", "back"] as const) {
          const json = join(ASSETS, bseoRenderFile(code, view, "json", form));
          expect(statSync(join(ASSETS, bseoRenderFile(code, view, "sheet", form))).size).toBeGreaterThan(0);
          const data = JSON.parse(readFileSync(json, "utf8")) as BseoRenderData;
          expect(data.slots.idle?.length, `${code} ${view} ${form}`).toBeGreaterThan(0);
        }
      }
    }
    const forms = bseoRenderForms(84);
    if (forms.length > 0) {
      expect(bseoRenderNextForm(84, undefined, "q")).toBe(forms[0]);
      expect(bseoRenderNextForm(84, forms.at(-1), "e")).toBeUndefined();
    }
    // 리오는 Q 만, 알렉스는 E 만 (무기 4가지를 차례로)
    expect(bseoRenderNextForm(31, undefined, "w")).toBeUndefined();
    expect(bseoRenderNextForm(27, undefined, "q")).toBeUndefined();
    const alex = bseoRenderForms(27);
    if (alex.length > 1) {
      expect(bseoRenderNextForm(27, alex[0], "e")).toBe(alex[1]);
    }
    // R · 기본 공격은 그대로, 규칙이 없는 실험체도 그대로
    expect(bseoRenderNextForm(84, undefined, "r")).toBeUndefined();
    expect(bseoRenderNextForm(84, undefined, "attack")).toBeUndefined();
    expect(bseoRenderNextForm(1, undefined, "q")).toBeUndefined();
  });
});
