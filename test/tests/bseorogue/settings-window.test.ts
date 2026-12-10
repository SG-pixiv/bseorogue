/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 블서로그 설정 창 (12-10 SG "사운드 볼륨 크기 변경 설정창 · 기타 설정 · 바꿀 때 바로 들려주기")
import { settings } from "#app/global-settings-manager";
import { bseoPickWeapon } from "#data/bseorogue/pick-card";
import { Button } from "#enums/buttons";
import { SpeciesId } from "#enums/species-id";
import { UiMode } from "#enums/ui-mode";
import { GameManager } from "#test/framework/game-manager";
import {
  BSEO_SETTINGS_TABS,
  BseoSettingsUiHandler,
  bseoChoiceOptions,
  bseoVolumeStep,
} from "#ui/bseo-settings-ui-handler";
import Phaser from "phaser";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";

describe("블서로그 설정 창", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
  });

  it("소리 크기는 0 ~ 1 사이 10칸", () => {
    expect(bseoVolumeStep(0.5, 1)).toBe(0.6);
    expect(bseoVolumeStep(0.3, -1)).toBe(0.2);
    expect(bseoVolumeStep(1, 1)).toBe(1);
    expect(bseoVolumeStep(0, -1)).toBe(0);
    expect(bseoVolumeStep(0.1 + 0.2, 1)).toBe(0.4);
  });

  it("탭 · 줄: 사운드 5개 막대, 다른 줄은 원래 설정에 있는 값만 (새로고침이 필요한 설정은 없음)", () => {
    expect(BSEO_SETTINGS_TABS.map(t => t.name)).toEqual(["사운드", "게임", "화면", "조작"]);
    const sound = BSEO_SETTINGS_TABS[0].rows.filter(r => r.kind === "volume").map(r => r.key);
    expect(sound).toEqual(["masterVolume", "bgmVolume", "fieldVolume", "soundEffectsVolume", "uiVolume"]);
    for (const tab of BSEO_SETTINGS_TABS) {
      for (const row of tab.rows) {
        if (row.kind === "choice") {
          const options = bseoChoiceOptions(row);
          expect(options.length, row.key).toBeGreaterThan(1);
          if (row.names) {
            expect(row.names.length, row.key).toBe(options.length);
          }
        }
      }
    }
  });

  it("메뉴 '설정' 으로 열고 ←→ 로 바꾸면 바로 저장 · Esc(취소)로 닫혀요", async () => {
    await game.runToTitle();
    await game.scene.ui.setOverlayMode(UiMode.MENU);
    game.scene.ui.processInput(Button.ACTION); // 메뉴 첫 줄 = 설정
    await new Promise(r => setTimeout(r, 50));
    expect(game.scene.ui.mode).toBe(UiMode.BSEO_SETTINGS);
    const handler = game.scene.ui.getHandler() as BseoSettingsUiHandler;
    expect(handler).toBeInstanceOf(BseoSettingsUiHandler);

    const master = settings.audio.masterVolume;
    handler.processInput(Button.RIGHT);
    expect(settings.audio.masterVolume).toBeCloseTo(bseoVolumeStep(master, 1));
    handler.processInput(Button.LEFT);
    expect(settings.audio.masterVolume).toBeCloseTo(master);

    // 게임 탭: 게임 속도 한 칸
    handler.processInput(Button.CYCLE_SHINY);
    expect(handler.tabIndex).toBe(1);
    const speed = settings.general.gameSpeed;
    handler.processInput(Button.RIGHT);
    expect(settings.general.gameSpeed).not.toBe(speed);
    handler.processInput(Button.LEFT);
    expect(settings.general.gameSpeed).toBe(speed);

    handler.processInput(Button.CANCEL);
    await new Promise(r => setTimeout(r, 50));
    expect(game.scene.ui.mode).not.toBe(UiMode.BSEO_SETTINGS);
  });

  it("실험체 고르기 무기 칩: 시트 무기", () => {
    expect(bseoPickWeapon(SpeciesId.BSEO_ELEVEN)).toBeTruthy();
  });
});
