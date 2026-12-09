/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 실험체도감 · 시작 고르기 거르기 (12-10 SG "시즌필터없애고 일단 기본만보이게해")
import { BSEO_STARTER_IDS } from "#data/bseorogue/roster";
import { bseoSkinStage } from "#data/bseorogue/weapon-forms";
import { DropDownColumn } from "#enums/drop-down-column";
import { UiMode } from "#enums/ui-mode";
import { GameManager } from "#test/framework/game-manager";
import type { PokedexUiHandler } from "#ui/pokedex-ui-handler";
import Phaser from "phaser";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";

describe("블서로그 실험체도감", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
  });

  it("실험체마다 기본 한 칸만 (스킨 진화 칸 없음) · '시즌' 거르기 없음", async () => {
    await game.runToTitle();
    await game.scene.ui.setOverlayMode(UiMode.POKEDEX);
    const handler = game.scene.ui.getHandler() as PokedexUiHandler;
    const shown = handler["filteredPokemonData"].map(d => d.species.speciesId);
    expect(shown.length).toBeGreaterThan(0);
    expect(shown.filter(id => bseoSkinStage(id) > 0)).toEqual([]);
    // 시작 실험체(기본 스킨)는 다 있어요
    for (const id of BSEO_STARTER_IDS) {
      expect(shown, `${id}`).toContain(id);
    }
    expect(handler["filterBar"].getFilter(DropDownColumn.GEN)).toBeUndefined();
    expect(handler["filterBar"].getFilter(DropDownColumn.TYPES)).toBeDefined();
  });
});
