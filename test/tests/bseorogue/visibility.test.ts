/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-18 SG "각 실험체 가시성이 좀 떨어지는데 그거해결할방법까지": 설정 '실험체 또렷하게' (배경 어둡게 · 외곽선 · 발판 조명)
import { settings } from "#app/global-settings-manager";
import {
  BSEO_VIS_BG_BRIGHTNESS,
  BSEO_VIS_BG_SATURATE,
  bseoArenaVisibilityActive,
  bseoOutlineShown,
  bseoVisibilityOn,
  onBseoVisibilityChanged,
  syncBseoArenaVisibility,
  syncBseoOutline,
} from "#data/bseorogue/visibility";
import { BSEO_SETTINGS_TABS } from "#ui/bseo-settings-ui-handler";
import { displaySettingUiItems } from "#ui/settings-ui-items";
import { afterEach, describe, expect, it } from "vitest";

describe("블서로그 실험체 또렷하게 (12-18)", () => {
  afterEach(() => {
    settings.update("display", "battleVisibility", true);
  });

  it("설정 '화면' 탭 그림 화질 바로 아래: 끄기 · 켜기 (처음엔 켜짐)", () => {
    const rows = BSEO_SETTINGS_TABS.find(t => t.name === "화면")?.rows ?? [];
    expect(rows[1]).toMatchObject({ kind: "choice", key: "battleVisibility", label: "실험체 또렷하게" });
    expect(rows[1]?.kind === "choice" && rows[1].names).toEqual(["끄기", "켜기"]);
    const item = displaySettingUiItems.find(i => i.key === "battleVisibility");
    expect(item?.options.map(o => o.value)).toEqual([false, true]);
    expect(settings.display.battleVisibility).toBe(true);
    expect(bseoVisibilityOn()).toBe(true);
  });

  it("끄면 바로 꺼지고, 예전 저장에 값이 없어도 켜짐", () => {
    settings.update("display", "battleVisibility", false);
    expect(bseoVisibilityOn()).toBe(false);
    const display = settings.display as unknown as Record<string, unknown>;
    display.battleVisibility = undefined;
    expect(bseoVisibilityOn()).toBe(true);
    display.battleVisibility = true;
  });

  it("배경은 어둡게 · 채도 낮게 (너무 세지 않게)", () => {
    expect(BSEO_VIS_BG_BRIGHTNESS).toBeGreaterThan(0.6);
    expect(BSEO_VIS_BG_BRIGHTNESS).toBeLessThan(1);
    expect(BSEO_VIS_BG_SATURATE).toBeLessThan(0);
    expect(BSEO_VIS_BG_SATURATE).toBeGreaterThan(-0.5);
  });

  it("WebGL 이 아닌 검사 환경에선 필터 없이 그냥 넘어가요 (에러 없음)", () => {
    expect(() => syncBseoArenaVisibility()).not.toThrow();
    expect(bseoArenaVisibilityActive(null)).toBe(false);
    const fake = { enableFilters: () => fake, once: () => fake } as unknown as Phaser.GameObjects.Container;
    expect(() => syncBseoOutline(fake, true)).not.toThrow();
    expect(bseoOutlineShown(fake)).toBe(false);
    settings.update("display", "battleVisibility", false);
    expect(() => onBseoVisibilityChanged()).not.toThrow();
  });
});
