/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 루미(경계 모드) 최종 보스 2단계 연출 (12-04, src/data/bseorogue/lumi-finale.ts)
// 테스트에서는 대사가 $ 로 나뉘지 않고 통째로 기록돼요 (test/mocks/mocks-container/mock-text.ts)
import { BSEO } from "#app/bseorogue";
import {
  BSEO_LUMI_BGM,
  BSEO_LUMI_LINES,
  bseoLumiBgm,
  bseoLumiInPhaseOne,
  bseoLumiInPhaseTwo,
} from "#data/bseorogue/lumi-finale";
import { bseoSpeciesId } from "#data/bseorogue/roster";
import { bseoWeaponForm } from "#data/bseorogue/weapon-forms";
import { MoveId } from "#enums/move-id";
import { SpeciesId } from "#enums/species-id";
import { Stat } from "#enums/stat";
import { GameManager } from "#test/framework/game-manager";
import Phaser from "phaser";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";

describe("블서로그 루미 최종 보스 연출", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
    game.override
      .startingWave(BSEO.classicFinalWave)
      .criticalHits(false)
      .enemyMoveset(MoveId.SPLASH)
      .moveset([MoveId.SWIFT, MoveId.SPLASH])
      .startingLevel(1000);
  });

  it("50웨이브에 루미가 등장 대사와 함께 나오고 1단계 곡이 나와요", async () => {
    await game.classicMode.startBattle(bseoSpeciesId(1));
    const lumi = game.field.getEnemyPokemon();
    expect(lumi.species.speciesId).toBe(SpeciesId.BSEO_LUMI);
    expect(lumi.isBoss()).toBe(true);
    expect(bseoLumiInPhaseOne(lumi)).toBe(true);
    expect(game.textInterceptor.logs).toContain(BSEO_LUMI_LINES.encounter);
    expect(bseoLumiBgm()).toBe(BSEO_LUMI_BGM[0]);
  });

  it("1단계는 쓰러지지 않고 2단계로: 체력 · 체력 칸 다시, 능력 +1, 경계 모드 그림, 곡 바뀜 → 이기면 마지막 대사", async () => {
    await game.classicMode.startBattle(bseoSpeciesId(1));
    const lumi = game.field.getEnemyPokemon();

    // 1단계: 체력 칸을 다 깎을 때까지 때려요 (한 번에 칸 하나씩)
    for (let i = 0; i < 12 && bseoLumiInPhaseOne(lumi); i++) {
      game.move.use(MoveId.SWIFT);
      await game.toNextTurn();
      expect(lumi.isFainted()).toBe(false);
    }
    expect(bseoLumiInPhaseTwo(lumi)).toBe(true);
    expect(game.textInterceptor.logs).toContain(BSEO_LUMI_LINES.phase2);
    expect(lumi.hp).toBe(lumi.getMaxHp());
    expect(lumi.bossSegmentIndex).toBe(lumi.bossSegments - 1);
    for (const stat of [Stat.ATK, Stat.SPATK, Stat.DEF, Stat.SPDEF, Stat.SPD] as const) {
      expect(lumi.getStatStage(stat)).toBeGreaterThanOrEqual(1);
    }
    expect(bseoWeaponForm(lumi, lumi.species.speciesId)).toBe("alert");
    expect(bseoLumiBgm()).toBe(BSEO_LUMI_BGM[1]);

    // 2단계: 이번에는 쓰러져요. 쓰러지기 전에 마지막 대사
    for (let i = 0; i < 12 && !lumi.isFainted(); i++) {
      game.move.use(MoveId.SWIFT);
      await game.toEndOfTurn();
      if (!lumi.isFainted()) {
        await game.toNextTurn();
      }
    }
    expect(lumi.isFainted()).toBe(true);
    expect(game.textInterceptor.logs).toContain(BSEO_LUMI_LINES.defeated);
  });
});
