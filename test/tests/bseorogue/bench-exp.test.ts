/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-18 SG "실험체잡을시 3명이 경험치를 어느정도 공유하게해야겠는데": 싸우지 않은 뒤 실험체도 BSEO.benchExpShare 만큼 경험치를 받아요
import { BSEO } from "#app/bseorogue";
import { SpeciesId } from "#enums/species-id";
import { GameManager } from "#test/framework/game-manager";
import Phaser from "phaser";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

describe("블서로그 뒤 실험체 경험치 나눔", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;
  const original = BSEO.benchExpShare;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
    // 1 ~ 10웨이브 레벨 상한(10) 아래여야 경험치를 받아요
    game.override.startingWave(3).startingLevel(5).enemyLevel(5);
  });

  afterEach(() => {
    (BSEO as { benchExpShare: number }).benchExpShare = original;
  });

  /** applyPartyExp 가 파티 자리마다 넘기는 경험치 (경험치 단계를 만드는 순간을 엿봐요) */
  async function expGiven(share: number): Promise<number[]> {
    (BSEO as { benchExpShare: number }).benchExpShare = share;
    await game.classicMode.startBattle(SpeciesId.BSEO_JACKIE, SpeciesId.BSEO_HYEJIN, SpeciesId.BSEO_JOHANN);
    const given = [0, 0, 0];
    const create = game.scene.phaseManager.create.bind(game.scene.phaseManager);
    vi.spyOn(game.scene.phaseManager, "create").mockImplementation(((name: string, ...args: unknown[]) => {
      if (name === "ExpPhase" || name === "ShowPartyExpBarPhase") {
        given[args[0] as number] += args[1] as number;
      }
      return (create as (n: string, ...a: unknown[]) => unknown)(name, ...args);
    }) as typeof game.scene.phaseManager.create);
    game.scene.applyPartyExp(1000, true);
    return given;
  }

  it("값은 0 ~ 1 (싸운 실험체 몫 대비)", () => {
    expect(BSEO.benchExpShare).toBeGreaterThanOrEqual(0);
    expect(BSEO.benchExpShare).toBeLessThanOrEqual(1);
  });

  it("앞 실험체는 그대로, 뒤 2명은 benchExpShare 만큼", async () => {
    const given = await expGiven(0.5);
    expect(given[0]).toBe(1000);
    expect(given[1]).toBe(500);
    expect(given[2]).toBe(500);
  });

  it("0 이면 포켓로그 그대로 (싸운 실험체만)", async () => {
    const given = await expGiven(0);
    expect(given).toEqual([1000, 0, 0]);
  });
});
