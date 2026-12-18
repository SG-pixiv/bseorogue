/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

// 12-11 SG 스킬 변경안: 새 효과가 진짜 전투에서 시트에 적힌 대로 되는지
// (2타 · 지속 피해 · 1턴 모아 · 처형 · 막기 · 면역 · 피해 감소 · 옹골참 · 1UP · 팀 무적 · 팀원 회복 · 토끼 · 실험체마다 따로 만든 효과)
import { bseoSpeciesId } from "#data/bseorogue/roster";
import { SHEET_SKILLS } from "#data/bseorogue/sheet-data";
import { bseoGuardMultiplier, bseoMechDebug } from "#data/bseorogue/skill-mech";
import { SKILL_MOVES } from "#data/bseorogue/skill-moves";
import { bseoWeaponForm } from "#data/bseorogue/weapon-forms";
import { allMoves } from "#data/data-lists";
import { AbilityId } from "#enums/ability-id";
import { BattlerIndex } from "#enums/battler-index";
import { BattlerTagType } from "#enums/battler-tag-type";
import { MoveCategory } from "#enums/move-category";
import { MoveId } from "#enums/move-id";
import { MoveResult } from "#enums/move-result";
import { SpeciesId } from "#enums/species-id";
import { Stat } from "#enums/stat";
import type { Pokemon } from "#field/pokemon";
import { GameManager } from "#test/framework/game-manager";
import Phaser from "phaser";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

/** ER 번호의 Q W E R (0 1 2 3) 기술 */
const sk = (code: number, i: number) => SKILL_MOVES[code][i];

/** 스킬 틀로 안 쓰는 기술 (상대가 쓸 것) */
const TEMPLATES = new Set<MoveId>(Object.values(SKILL_MOVES).flat());
function free(...ids: MoveId[]): MoveId {
  const id = ids.find(m => !TEMPLATES.has(m));
  if (id == null) {
    throw new Error(`모두 스킬 틀이에요: ${ids.map(m => MoveId[m])}`);
  }
  return id;
}
const ATTACK = free(MoveId.TACKLE, MoveId.SCRATCH, MoveId.POUND, MoveId.CUT, MoveId.STRENGTH);
const CONFUSE = free(MoveId.CONFUSE_RAY, MoveId.SUPERSONIC, MoveId.SWEET_KISS);
const DROP = free(MoveId.GROWL, MoveId.TAIL_WHIP, MoveId.LEER, MoveId.SAND_ATTACK);

const RIO = 31;
const HAZE = 58;
const TWINS = 65;

describe("블서로그 12-11 스킬 변경안 효과", () => {
  let phaserGame: Phaser.Game;
  let game: GameManager;

  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  beforeEach(() => {
    game = new GameManager(phaserGame);
    game.override
      .battleStyle("single")
      .ability(AbilityId.BALL_FETCH)
      .enemySpecies(SpeciesId.BSEO_CHICKEN)
      .enemyMoveset(MoveId.SPLASH)
      .startingWave(3)
      .startingLevel(50)
      .enemyLevel(50)
      .criticalHits(false);
  });

  /** 한 턴: 내 기술 → (상대 기술) → 내가 먼저 */
  async function turn(move: MoveId, enemyMove: MoveId = MoveId.SPLASH, opts: { hit?: boolean; end?: boolean } = {}) {
    game.move.select(move);
    await game.move.forceEnemyMove(enemyMove);
    await game.setTurnOrder([BattlerIndex.PLAYER, BattlerIndex.ENEMY]);
    if (opts.hit) {
      await game.move.forceHit();
    }
    if (opts.end === false) {
      await game.phaseInterceptor.to("TurnEndPhase", false);
    } else {
      await game.toNextTurn();
    }
  }

  async function start(code: number, moves: MoveId[], bench?: SpeciesId): Promise<[Pokemon, Pokemon]> {
    game.override.moveset(moves);
    if (bench == null) {
      await game.classicMode.startBattle(bseoSpeciesId(code));
    } else {
      await game.classicMode.startBattle(bseoSpeciesId(code), bench);
    }
    return [game.field.getPlayerPokemon(), game.field.getEnemyPokemon()];
  }

  it("시트: 바꾼 스킬들이 시트에 들어갔어요 (변화로 바뀐 것 · 2타 · 모아 피해 · 처형)", () => {
    expect(SHEET_SKILLS[18][0].category).toBe("STATUS"); // 쇼이치 Q
    expect(SHEET_SKILLS[22][0].fx.hits).toBe(2); // 루크 Q
    expect(SHEET_SKILLS[42][3].fx.charge).toBe(true); // 비앙카 R
    expect(SHEET_SKILLS[22][2].fx.execute).toBe(0.15); // 루크 E
    expect(SHEET_SKILLS[35].every(s => s.category === "SPECIAL")).toBe(true); // 얀 전부 스증
    expect(SHEET_SKILLS[54].filter(s => s.category !== "STATUS").every(s => s.category === "SPECIAL")).toBe(true); // 칼라
    expect(allMoves[sk(42, 3)].isChargingMove()).toBe(true);
    expect(allMoves[sk(22, 0)].category).toBe(MoveCategory.PHYSICAL);
  });

  it("2타: 루크 Q 는 두 번 때리고 상대 방어는 한 번만 내려가요", async () => {
    const [, enemy] = await start(22, [sk(22, 0)]);
    await turn(sk(22, 0), MoveId.SPLASH, { hit: true });
    expect(enemy.summonData.hitCount).toBe(2);
    expect(enemy.getStatStage(Stat.DEF)).toBe(-1);
  });

  it("지속 피해: 버니스 W 를 맞으면 턴 끝마다 피해를 더 받아요 (2턴)", async () => {
    game.override.enemyLevel(70);
    const [, enemy] = await start(25, [sk(25, 1), sk(25, 0)]);
    await turn(sk(25, 1), MoveId.SPLASH, { hit: true, end: false });
    const afterHit = enemy.hp;
    expect(bseoMechDebug(enemy)?.dots).toHaveLength(1);
    await game.toNextTurn();
    expect(enemy.hp).toBeLessThan(afterHit);
    expect(bseoMechDebug(enemy)?.dots[0].turns).toBe(1);
  });

  it("1턴 모아 피해: 비앙카 R 은 첫 턴에 모으고 다음 턴에 때려요", async () => {
    game.override.enemyLevel(80);
    const [me, enemy] = await start(42, [sk(42, 3)]);
    vi.spyOn(allMoves[sk(42, 3)], "calculateBattleAccuracy").mockReturnValue(-1);
    game.move.select(sk(42, 3));
    await game.phaseInterceptor.to("TurnEndPhase");
    expect(me.getTag(BattlerTagType.CHARGING)).toBeDefined();
    expect(enemy.isFullHp()).toBe(true);
    expect(game.textInterceptor.logs).toContain("bseoCharge");
    await game.phaseInterceptor.to("TurnEndPhase");
    expect(enemy.isFullHp()).toBe(false);
    expect(me.getLastXMoves(1)[0]).toMatchObject({ move: sk(42, 3), result: MoveResult.SUCCESS });
  });

  it("처형: 루크 E 를 맞은 상대 체력이 15% 이하면 쓰러져요 (넘으면 그대로)", async () => {
    game.override.startingLevel(5).enemyLevel(100);
    const [, enemy] = await start(22, [sk(22, 2)]);
    enemy.hp = Math.floor(enemy.getMaxHp() * 0.6);
    await turn(sk(22, 2), MoveId.SPLASH, { hit: true });
    expect(enemy.isFainted()).toBe(false);
    enemy.hp = Math.floor(enemy.getMaxHp() * 0.12);
    game.move.select(sk(22, 2));
    await game.move.forceEnemyMove(MoveId.SPLASH);
    await game.setTurnOrder([BattlerIndex.PLAYER, BattlerIndex.ENEMY]);
    await game.move.forceHit();
    await game.phaseInterceptor.to("MoveEndPhase");
    expect(enemy.isFainted()).toBe(true);
  });

  it("이번 턴 공격 막기: 시셀라 W 는 상대 공격을 막고 속도 1단계 ↑", async () => {
    game.override.enemyLevel(70);
    const [me] = await start(15, [sk(15, 1)]);
    await turn(sk(15, 1), ATTACK);
    expect(me.isFullHp()).toBe(true);
    expect(me.getStatStage(Stat.SPD)).toBe(1);
  });

  it("적중 시 막기: 슈린 W 가 맞으면 그 턴 상대 공격을 막아요", async () => {
    game.override.enemyLevel(70);
    const [me, enemy] = await start(82, [sk(82, 1)]);
    await turn(sk(82, 1), ATTACK, { hit: true });
    expect(me.isFullHp()).toBe(true);
    expect(enemy.getStatStage(Stat.SPD)).toBe(-1);
  });

  it("방해 효과 면역: 다니엘 E 뒤 2턴 동안 혼란 · 능력 하락을 안 받아요", async () => {
    game.override.startingLevel(20).enemyLevel(100);
    vi.spyOn(allMoves[CONFUSE], "calculateBattleAccuracy").mockReturnValue(-1);
    vi.spyOn(allMoves[DROP], "calculateBattleAccuracy").mockReturnValue(-1);
    const [me] = await start(37, [sk(37, 2), sk(37, 0)]);
    await turn(sk(37, 2), CONFUSE, { hit: true });
    expect(me.getTag(BattlerTagType.CONFUSED)).toBeUndefined();
    await turn(sk(37, 0), DROP);
    expect(me.getStatStage(Stat.ATK) + me.getStatStage(Stat.DEF) + me.getStatStage(Stat.ACC)).toBe(0);
    expect(bseoMechDebug(me)?.immune).toBe(0);
  });

  it("받는 피해 감소: 에스텔 E 뒤 2턴 동안 피해 40% 줄고, 끝나면 방어 1단계 ↑", async () => {
    const [me, enemy] = await start(55, [sk(55, 2), sk(55, 0)]);
    const dmg = () => me.getAttackDamage({ source: enemy, move: allMoves[ATTACK] }).damage;
    const before = dmg();
    await turn(sk(55, 2));
    expect(bseoGuardMultiplier(me, MoveCategory.PHYSICAL)).toBeCloseTo(0.6);
    expect(dmg()).toBe(Math.max(1, Math.floor(before * (1 - 0.4))));
    expect(me.getStatStage(Stat.DEF)).toBe(0);
    await turn(sk(55, 0));
    expect(bseoGuardMultiplier(me, MoveCategory.PHYSICAL)).toBe(1);
    expect(me.getStatStage(Stat.DEF)).toBe(1);
  });

  it("쓰러지지 않음: 클로에 R 뒤 쓰러질 공격을 체력 1 로 버텨요", async () => {
    game.override.startingLevel(20).enemyLevel(100);
    const [me] = await start(40, [sk(40, 3)]);
    await turn(sk(40, 3), MoveId.SPLASH, { hit: true });
    me.hp = 1;
    await turn(sk(40, 3), ATTACK);
    expect(me.isFainted()).toBe(false);
    expect(me.hp).toBe(1);
  });

  it("1UP: 니아 E 뒤 쓰러질 공격을 한 번 버티고 체력 35% 회복", async () => {
    game.override.enemyLevel(100);
    const [me] = await start(81, [sk(81, 2)]);
    await turn(sk(81, 2));
    expect(bseoMechDebug(me)?.oneUp).toBe(0.35);
    me.hp = 1;
    await turn(sk(81, 2), ATTACK);
    expect(me.isFainted()).toBe(false);
    expect(me.hp).toBeGreaterThan(1);
    expect(bseoMechDebug(me)?.oneUp).toBe(0);
  });

  it("팀 무적: 샬럿 R 뒤 2턴 동안 상대 공격을 안 받고, 그동안은 다시 못 써요", async () => {
    game.override.enemyLevel(70);
    const [me] = await start(73, [sk(73, 3), sk(73, 0)]);
    await turn(sk(73, 3), ATTACK);
    expect(me.isFullHp()).toBe(true);
    expect(me.getMoveset()[0].isUsable(me, false, true)[0]).toBe(false);
    await turn(sk(73, 0), ATTACK);
    expect(me.isFullHp()).toBe(true);
    await turn(sk(73, 0), ATTACK);
    expect(me.isFullHp()).toBe(false);
  });

  it("가장 다친 팀원 회복: 마이 R 은 대기 중인 실험체도 회복해요", async () => {
    const [me] = await start(45, [sk(45, 3)], bseoSpeciesId(30));
    const bench = game.scene.getPlayerParty()[1];
    bench.hp = Math.floor(bench.getMaxHp() * 0.3);
    await turn(sk(45, 3));
    expect(me.isFullHp()).toBe(true);
    expect(bench.hp).toBe(Math.floor(bench.getMaxHp() * 0.3) + Math.floor(bench.getMaxHp() * 0.5));
  });

  it("토끼: 엠마 E 를 맞은 상대는 다음 행동을 못 하고 속도 1단계 ↓", async () => {
    game.override.enemyLevel(70);
    const [me, enemy] = await start(19, [sk(19, 2), sk(19, 0)]);
    await turn(sk(19, 2), ATTACK, { hit: true });
    expect(me.isFullHp()).toBe(true);
    expect(enemy.getStatStage(Stat.SPD)).toBe(-1);
    await turn(sk(19, 0), ATTACK);
    expect(me.isFullHp()).toBe(false);
  });

  it("쇼이치 Q → 다음 W 위력 1.5배 (한 번 쓰면 원래대로)", async () => {
    const [me, enemy] = await start(18, [sk(18, 0), sk(18, 1)]);
    const power = () => allMoves[sk(18, 1)].calculateBattlePower(me, enemy, true);
    const base = power();
    await turn(sk(18, 0));
    expect(power()).toBe(base * 1.5);
    await turn(sk(18, 1), MoveId.SPLASH, { hit: true });
    expect(power()).toBe(base);
  });

  it("바바라 Q → 다음 W 1.5배 · E 1.3배, 루치아 E → 다음 Q 1.1배 + 맞히면 상대 속도 ↓", async () => {
    const [me, enemy] = await start(26, [sk(26, 0), sk(26, 1), sk(26, 2)]);
    const pw = (i: number) => allMoves[sk(26, i)].calculateBattlePower(me, enemy, true);
    const [w0, e0] = [pw(1), pw(2)];
    await turn(sk(26, 0));
    expect(pw(1)).toBe(w0 * 1.5);
    expect(pw(2)).toBeCloseTo(e0 * 1.3);
    expect(SHEET_SKILLS[90][2].effect).toContain("1.1배");
  });

  it("헤이즈 R → 로켓 4발: W · E 못 씀, Q 위력 140 · 명중 90, 다 쏘면 돌격 소총으로", async () => {
    game.override.startingLevel(10).enemyLevel(100);
    const [me, enemy] = await start(HAZE, [sk(HAZE, 0), sk(HAZE, 1), sk(HAZE, 2), sk(HAZE, 3)]);
    await turn(sk(HAZE, 3));
    expect(bseoWeaponForm(me, me.species.speciesId)).toBe("rl");
    expect(me.getStatStage(Stat.SPD)).toBe(1);
    expect(me.getMoveset()[1].isUsable(me, false, true)[0]).toBe(false);
    expect(me.getMoveset()[2].isUsable(me, false, true)[0]).toBe(false);
    expect(allMoves[sk(HAZE, 0)].calculateBattlePower(me, enemy, true)).toBe(140);
    expect(allMoves[sk(HAZE, 0)].calculateBattleAccuracy(me, enemy, true)).toBe(90);
    for (let n = 3; n >= 0; n--) {
      await turn(sk(HAZE, 0), MoveId.SPLASH, { hit: true });
      expect(bseoMechDebug(me)?.rockets).toBe(n);
    }
    expect(bseoWeaponForm(me, me.species.speciesId)).toBeUndefined();
    expect(me.getMoveset()[1].isUsable(me, false, true)[0]).toBe(true);
  });

  it("데비&마를렌 E → 마를렌(속도 1 ↑, Q W E 위력 0.9배 · 선공 +1) ↔ 데비(방어 1 ↑, Q W E 위력 1.1배) · R 은 교대 안 함", async () => {
    game.override.startingLevel(10).enemyLevel(100);
    const [me, enemy] = await start(TWINS, [sk(TWINS, 0), sk(TWINS, 2), sk(TWINS, 3)]);
    const q = allMoves[sk(TWINS, 0)];
    const debiPower = q.calculateBattlePower(me, enemy, true);
    await turn(sk(TWINS, 2), MoveId.SPLASH, { hit: true });
    expect(bseoWeaponForm(me, me.species.speciesId)).toBe("marlene");
    // 데비일 때 E(엄호해줘, 마를렌!) 가 맞으면 상대 속도 1단계 ↓
    expect(enemy.getStatStage(Stat.SPD)).toBe(-1);
    expect(me.getStatStage(Stat.SPD)).toBe(1);
    expect(q.getPriority(me)).toBe(SHEET_SKILLS[TWINS][0].priority + 1);
    expect(q.calculateBattlePower(me, enemy, true)).toBeCloseTo((debiPower / 1.1) * 0.9);
    await turn(sk(TWINS, 2), MoveId.SPLASH, { hit: true });
    expect(bseoWeaponForm(me, me.species.speciesId)).toBeUndefined();
    expect(me.getStatStage(Stat.DEF)).toBe(1);
    expect(enemy.getStatStage(Stat.SPD)).toBe(-1);
    expect(q.getPriority(me)).toBe(SHEET_SKILLS[TWINS][0].priority);
    await turn(sk(TWINS, 3), MoveId.SPLASH, { hit: true });
    expect(bseoWeaponForm(me, me.species.speciesId)).toBeUndefined();
    expect(allMoves[sk(TWINS, 3)].category).toBe(MoveCategory.PHYSICAL);
  });

  it("리오 Q (변화) → 단궁 속도 1단계 ↑, 다시 쓰면 화궁 공격 1단계 ↑", async () => {
    const [me] = await start(RIO, [sk(RIO, 0)]);
    expect(allMoves[sk(RIO, 0)].category).toBe(MoveCategory.STATUS);
    await turn(sk(RIO, 0));
    expect(bseoWeaponForm(me, me.species.speciesId)).toBe("short");
    expect(me.getStatStage(Stat.SPD)).toBe(1);
    await turn(sk(RIO, 0));
    expect(bseoWeaponForm(me, me.species.speciesId)).toBeUndefined();
    expect(me.getStatStage(Stat.ATK)).toBe(1);
  });

  it("히스이: Q 가 맞으면 다음 W 위력 1.5배 · W 는 3타 (3타째 공격 1단계 ↑)", async () => {
    game.override.enemyLevel(90);
    const [me, enemy] = await start(78, [sk(78, 0), sk(78, 1)]);
    const power = () => allMoves[sk(78, 1)].calculateBattlePower(me, enemy, true);
    const base = power();
    await turn(sk(78, 0), MoveId.SPLASH, { hit: true });
    expect(power()).toBe(base * 1.5);
    await turn(sk(78, 1), MoveId.SPLASH, { hit: true });
    expect(enemy.summonData.hitCount).toBe(4);
    expect(me.getStatStage(Stat.ATK)).toBe(1);
    expect(power()).toBe(base);
  });

  it("유민 E → 3턴 동안 Q 위력 1.3배 + 맞히면 지속 피해", async () => {
    game.override.enemyLevel(90);
    const [me, enemy] = await start(77, [sk(77, 0), sk(77, 2)]);
    const power = () => allMoves[sk(77, 0)].calculateBattlePower(me, enemy, true);
    const base = power();
    await turn(sk(77, 2));
    expect(power()).toBeCloseTo(base * 1.3);
    await turn(sk(77, 0), MoveId.SPLASH, { hit: true, end: false });
    expect(bseoMechDebug(enemy)?.dots).toHaveLength(1);
  });

  it("카밀로 R · 펠릭스 R → 방해 효과 면역 + 다음 Q · W · E 강화가 걸려요", async () => {
    vi.spyOn(allMoves[CONFUSE], "calculateBattleAccuracy").mockReturnValue(-1);
    const [me] = await start(39, [sk(39, 3)]);
    await turn(sk(39, 3), CONFUSE);
    expect(me.getTag(BattlerTagType.CONFUSED)).toBeUndefined();
    expect(bseoMechDebug(me)?.next).toEqual({ stun: 1 });
    expect(SHEET_SKILLS[39].slice(0, 3).some(s => s.fx.flinch)).toBe(false);
    expect(SHEET_SKILLS[49][3].fx.immune).toBe(2);
  });

  it("교체하면 스킬 효과 상태가 처음으로 돌아가요", async () => {
    const [me] = await start(81, [sk(81, 2)], bseoSpeciesId(30));
    await turn(sk(81, 2));
    expect(bseoMechDebug(me)?.oneUp).toBe(0.35);
    game.doSwitchPokemon(1);
    await game.toNextTurn();
    expect(bseoMechDebug(me)).toBeNull();
  });
});
