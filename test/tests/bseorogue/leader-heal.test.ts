/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-18 SG "리더앞에 힐을넣자": 리더 웨이브(8 · 18 · 28 · 38 · 48) 바로 앞, 보상을 고른 다음 파티 전체 회복 (쓰러진 실험체도)
import { BSEO } from "#app/bseorogue";
import { audioManager } from "#app/global-audio-manager";
import type { BackgroundMusic } from "#audio/background-music";
import { MoveId } from "#enums/move-id";
import { SpeciesId } from "#enums/species-id";
import { GameManager } from "#test/framework/game-manager";
import Phaser from "phaser";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

describe("블서로그 리더 앞 회복", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
  });

  /** 그 웨이브를 이기고 다음 웨이브로 넘어갈 때 쌓이는 단계 이름들 */
  async function phasesAfterWin(wave: number): Promise<string[]> {
    game.override.startingWave(wave).startingLevel(9).enemyLevel(1).moveset(MoveId.SPLASH).enemyMoveset(MoveId.SPLASH);
    await game.classicMode.startBattle(SpeciesId.BSEO_JACKIE, SpeciesId.BSEO_HYEJIN, SpeciesId.BSEO_JOHANN);
    const party = game.scene.getPlayerParty();
    party[1].hp = 1;
    party[2].hp = 0;
    const pushed: string[] = [];
    const push = game.scene.phaseManager.pushNew.bind(game.scene.phaseManager);
    vi.spyOn(game.scene.phaseManager, "pushNew").mockImplementation(((name: string, ...args: unknown[]) => {
      pushed.push(name);
      return (push as (n: string, ...a: unknown[]) => unknown)(name, ...args);
    }) as typeof game.scene.phaseManager.pushNew);
    game.move.select(MoveId.SPLASH);
    await game.doKillOpponents();
    await game.phaseInterceptor.to("VictoryPhase");
    return pushed;
  }

  it("리더 웨이브는 8 · 18 · 28 · 38 · 48, 회복이 켜져 있어요", () => {
    expect(BSEO.leaderHeal).toBe(true);
    expect([...BSEO.leaderWaves]).toEqual([8, 18, 28, 38, 48]);
  });

  it("7웨이브를 이기면 보상 다음 · 8웨이브 전에 파티 전체 회복 (쓰러진 실험체도)", async () => {
    const pushed = await phasesAfterWin(7);
    const heal = pushed.indexOf("PartyHealPhase");
    expect(heal).toBeGreaterThan(pushed.indexOf("SelectModifierPhase"));
    expect(heal).toBeLessThan(pushed.indexOf("NewBattlePhase"));
    game.doSelectModifier();
    await game.phaseInterceptor.to("PartyHealPhase");
    for (const p of game.scene.getPlayerParty()) {
      expect(p.hp).toBe(p.getMaxHp());
    }
  });

  // 12-18 SG "27스테이지에 다음라운드로 안넘어가는버그"
  it("27웨이브를 이기면 회복 뒤 28웨이브(리더) 명령 단계까지 가요", async () => {
    await phasesAfterWin(27);
    game.doSelectModifier();
    await game.phaseInterceptor.to("CommandPhase", false);
    expect(game.scene.currentBattle.waveIndex).toBe(28);
  });

  it("회복 음악 끝 신호가 안 와도 시간이 지나면 다음 웨이브로 넘어가요", async () => {
    const silent = { onEnd: () => {} } as unknown as BackgroundMusic;
    vi.spyOn(audioManager, "replaceBgmUntilEnd").mockReturnValue(silent);
    await phasesAfterWin(7);
    game.doSelectModifier();
    await game.phaseInterceptor.to("CommandPhase", false);
    expect(game.scene.currentBattle.waveIndex).toBe(8);
  }, 40000);

  it("리더 앞이 아니면 회복 없음 (6웨이브 → 7)", async () => {
    const pushed = await phasesAfterWin(6);
    expect(pushed).not.toContain("PartyHealPhase");
  });
});
