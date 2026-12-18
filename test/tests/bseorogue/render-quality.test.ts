/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { settings } from "#app/global-settings-manager";
import { BSEO_PICK_STILL, BSEO_PICK_STILL_HD } from "#data/bseorogue/pick-manifest";
import {
  type BseoRenderData,
  bseoRenderAnimKey,
  bseoRenderFile,
  bseoRenderHighQuality,
  bseoRenderTextureKey,
  bseoRenderUseHd,
} from "#data/bseorogue/render-art";
import { BSEO_RENDER } from "#data/bseorogue/render-manifest";
import { BSEO_RENDER_HD, BSEO_RENDER_HD_FORMS } from "#data/bseorogue/render-manifest-hd";
import { BSEO_SETTINGS_TABS } from "#ui/bseo-settings-ui-handler";
import { displaySettingUiItems } from "#ui/settings-ui-items";
// 12-10 SG "설정에 화질 높이는 거 낮추는 거 설정하고 선명하게 하자": 설정 '그림 화질' · 선명한 그림(char-hd)
import { closeSync, existsSync, openSync, readdirSync, readFileSync, readSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";

const ASSETS = join(__dirname, "../../../assets");
const HD_DIR = join(ASSETS, "er/render/char-hd");

describe("블서로그 그림 화질 (12-10)", () => {
  afterEach(() => {
    settings.update("display", "renderQuality", "normal");
  });

  it("설정 화면 '화면' 탭 첫 줄: 그림 화질 보통 · 높음 (처음엔 보통)", () => {
    const row = BSEO_SETTINGS_TABS.find(t => t.name === "화면")?.rows[0];
    expect(row).toMatchObject({ kind: "choice", key: "renderQuality", label: "그림 화질" });
    const item = displaySettingUiItems.find(i => i.key === "renderQuality");
    expect(item?.options.map(o => o.value)).toEqual(["normal", "high"]);
    expect(row?.kind === "choice" && row.names).toEqual(["보통", "높음"]);
    expect(settings.display.renderQuality).toBe("normal");
    expect(bseoRenderHighQuality()).toBe(false);
  });

  it("높음 · 보통은 그대로, 선명한 그림은 화질 높음 + 그림이 있을 때만", () => {
    settings.update("display", "renderQuality", "high");
    expect(bseoRenderHighQuality()).toBe(true);
    const code = Number(Object.keys(BSEO_RENDER_HD)[0] ?? 1);
    expect(bseoRenderUseHd(code, "front")).toBe(BSEO_RENDER_HD[code]?.front != null);
    // 선명한 그림 목록에 없는 번호는 보통 그림
    expect(bseoRenderUseHd(99_999, "front")).toBe(false);
    settings.update("display", "renderQuality", "normal");
    expect(bseoRenderHighQuality()).toBe(false);
    expect(bseoRenderUseHd(code, "front")).toBe(false);
  });

  it("선명한 그림은 파일 · 열쇠가 따로 (받아 둔 보통 그림과 안 섞여요)", () => {
    expect(bseoRenderFile(30, "front", "sheet", undefined, true)).toBe("er/render/char-hd/30_front.webp");
    expect(bseoRenderFile(30, "back", "still", undefined, true)).toBe("er/render/char-hd/30_back_still.webp");
    expect(bseoRenderFile(30, "front", "sheet")).toBe("er/render/char/30_front.webp");
    expect(bseoRenderTextureKey(30, "front", undefined, true)).toBe("bseo_render_30_front_hd");
    expect(bseoRenderAnimKey(84, "back", "q", "twinblade", true)).toBe("bseo_render_84_back_twinblade_hd_q");
    expect(bseoRenderAnimKey(84, "back", "q", "twinblade")).toBe("bseo_render_84_back_twinblade_q");
  });

  it("선명한 그림 목록 = 파일 (보통 그림이 있는 것만, k 3 ~ 6, 한 장 4096 안)", () => {
    for (const [codeS, views] of Object.entries(BSEO_RENDER_HD)) {
      const code = Number(codeS);
      expect(BSEO_RENDER[code], `${code}`).toBeDefined();
      for (const view of ["front", "back"] as const) {
        const still = views[view];
        if (!still) {
          continue;
        }
        expect(BSEO_RENDER[code][view], `${code} ${view}`).toBeDefined();
        for (const kind of ["sheet", "json", "still"] as const) {
          expect(
            existsSync(join(ASSETS, bseoRenderFile(code, view, kind, undefined, true))),
            `${code} ${view} ${kind}`,
          ).toBe(true);
        }
        const data = JSON.parse(
          readFileSync(join(ASSETS, bseoRenderFile(code, view, "json", undefined, true)), "utf8"),
        ) as BseoRenderData;
        expect(data.k, `${code} ${view}`).toBe(still[4]);
        expect(data.k).toBeGreaterThanOrEqual(3);
        expect(data.k).toBeLessThanOrEqual(6);
      }
    }
    for (const [codeS, forms] of Object.entries(BSEO_RENDER_HD_FORMS)) {
      for (const form of forms) {
        for (const view of ["front", "back"] as const) {
          expect(existsSync(join(ASSETS, bseoRenderFile(Number(codeS), view, "sheet", form, true)))).toBe(true);
        }
      }
    }
    if (existsSync(HD_DIR)) {
      for (const f of readdirSync(HD_DIR)) {
        if (!f.endsWith(".webp") || f.includes("_still")) {
          continue;
        }
        // 앞 32바이트만 (WebP 머리: 캔버스 크기)
        const buf = Buffer.alloc(32);
        const fd = openSync(join(HD_DIR, f), "r");
        readSync(fd, buf, 0, 32, 0);
        closeSync(fd);
        if (buf.toString("ascii", 12, 16) !== "VP8X") {
          continue;
        }
        const w = buf.readUIntLE(24, 3) + 1;
        const h = buf.readUIntLE(27, 3) + 1;
        expect(Math.max(w, h), f).toBeLessThanOrEqual(4096);
      }
    }
  });

  // 12-18 SG "선택창 캐릭터 이미지 화질을 좀더 좋게 통일": 고르기 그림은 칸 1 = 8px (import_pick.K_HD), 화질 설정과 상관없이 이것
  it("고르기 그림(선명)은 보통 고르기 그림이 있는 실험체만, k 8", () => {
    for (const [codeS, v] of Object.entries(BSEO_PICK_STILL_HD)) {
      expect(BSEO_PICK_STILL[Number(codeS)], codeS).toBeDefined();
      expect(v[4]).toBe(8);
      expect(existsSync(join(HD_DIR, `${codeS}_pick_still.webp`)), codeS).toBe(true);
    }
  });
});
