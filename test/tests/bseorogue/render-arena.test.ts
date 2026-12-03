/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { bseoArenaFile } from "#data/bseorogue/render-arena";
import { BSEO_RENDER_ARENA, BSEO_RENDER_ARENA_K } from "#data/bseorogue/render-arena-manifest";
// 12-03 저녁 SG "견본은 좋은 거 같아 이걸로 진행하자 전부": 맵 렌더 전투 배경(발판까지 그려짐)을 도트 배경 대신
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = resolve(__dirname, "../../..");
const ARENA = resolve(ROOT, "assets/er/render/arena");

/** WebP 머리에서 가로 · 세로 (VP8 · VP8L · VP8X) */
function webpSize(path: string): { w: number; h: number } {
  const b = readFileSync(path);
  expect(b.subarray(0, 4).toString("latin1"), path).toBe("RIFF");
  expect(b.subarray(8, 12).toString("latin1"), path).toBe("WEBP");
  const kind = b.subarray(12, 16).toString("latin1");
  if (kind === "VP8X") {
    return { w: 1 + b.readUIntLE(24, 3), h: 1 + b.readUIntLE(27, 3) };
  }
  if (kind === "VP8L") {
    const v = b.readUInt32LE(21);
    return { w: (v & 0x3fff) + 1, h: ((v >> 14) & 0x3fff) + 1 };
  }
  return { w: b.readUInt16LE(26) & 0x3fff, h: b.readUInt16LE(28) & 0x3fff };
}

describe("블서로그 렌더 전투 배경", () => {
  it("목록의 지역마다 1920×1080 그림이 있어요 (칸 1 = 6px → 320×180 칸)", () => {
    const regions = new Set(Object.values(BSEO_RENDER_ARENA));
    expect(regions.size).toBeGreaterThan(0);
    expect(BSEO_RENDER_ARENA.town).toBe("alley");
    expect(BSEO_RENDER_ARENA_K).toBe(6);
    expect("default" in BSEO_RENDER_ARENA).toBe(false);
    for (const r of regions) {
      expect(webpSize(resolve(ARENA, `${r}.webp`)), r).toEqual({ w: 320 * 6, h: 180 * 6 });
    }
    const none = readFileSync(resolve(ARENA, "none.png"));
    expect([none.readUInt32BE(16), none.readUInt32BE(20)]).toEqual([1, 1]);
  });

  it("배경 열쇠는 렌더 그림, 도트 발판 · 소품은 투명 그림, 렌더가 없는 바이옴은 그대로", () => {
    expect(bseoArenaFile("town_bg")).toEqual({ file: "er/render/arena/alley.webp", hiRes: true });
    expect(bseoArenaFile("town_a")).toEqual({ file: "er/render/arena/none.png", hiRes: false });
    expect(bseoArenaFile("town_b")?.file).toBe("er/render/arena/none.png");
    expect(bseoArenaFile("town_b_2")?.file).toBe("er/render/arena/none.png");
    expect(bseoArenaFile("loading_bg")).toBeNull();
    expect(bseoArenaFile("default_bg")).toBeNull();
    expect(bseoArenaFile("town")).toBeNull();
    const withUnderscore = Object.keys(BSEO_RENDER_ARENA).find(b => b.includes("_"));
    if (withUnderscore) {
      expect(bseoArenaFile(`${withUnderscore}_bg`)?.hiRes).toBe(true);
      expect(bseoArenaFile(`${withUnderscore}_b_3`)?.hiRes).toBe(false);
    }
  });

  it("그림 부르기 · 넓은 화면 배율이 렌더 배경을 알아요", () => {
    const base = readFileSync(resolve(ROOT, "src/scene-base.ts"), "utf-8");
    expect(base).toContain('folder === "arenas" && this.loadBseoArena(key)');
    expect(base).toContain("setBseoArenaHiRes");
    const scene = readFileSync(resolve(ROOT, "src/battle-scene.ts"), "utf-8");
    expect(scene).toContain("const defaultWidth = this.scaledCanvas.width * 6;");
  });
});
