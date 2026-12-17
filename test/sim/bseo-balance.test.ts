/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 라운드 클리어 · 3명 파티 실용성 자동 전투 (12-17 SG "각 라운드를 모든 실험체들이 제대로 클리어가능한지 체크,
 * 실험체 3개 사용의 실용성 체크"). 평소 테스트에서는 건너뛰고, BSEO_SIM=1 일 때만 돌아요.
 *
 *   BSEO_SIM=1 BSEO_SIM_CODES=1,2,3 BSEO_SIM_PARTY=solo|trio BSEO_SIM_WAVES=5,8,10 BSEO_SIM_RUNS=2 \
 *   BSEO_SIM_OUT=/tmp/sim.jsonl pnpm exec vitest run --maxWorkers=1 test/sim/bseo-balance.test.ts
 *   구간 모드: BSEO_SIM_MODE=block BSEO_SIM_BLOCKS=2,4,5 BSEO_SIM_HEAL=0.25 (10웨이브를 이어서, 웨이브 사이 체력 25% 회복)
 *
 * 메모리: 한 번에 실험체 4명쯤씩 끊어서 (vitest 하나가 2.5 ~ 3GB), 동시에 2개까지 (8GB 에서 3개면 꺼져요).
 * 같은 단계에서 15초 넘게 못 나가면 error "stuck 단계/UI" 로 적고 다음 전투로 가요.
 *
 * 진짜 게임 엔진으로 그 웨이브 전투를 시작해요 (적 · 보스 · 팀 · 관장 구성, 적 AI, 스킬 효과 전부 게임 그대로).
 * 내 쪽은 간단한 AI: 남은 PP 가 있는 스킬 중 '예상 피해 × 명중'이 가장 큰 것 (자기 능력을 올리는 변화 스킬은 체력이 넉넉할 때
 * 전투에서 한 번). 아이템 · 보상 없음, 웨이브마다 체력 가득 (= 아이템 없는 기준선). 레벨은 그 웨이브까지 보통 오르는 만큼
 * (levelFor: 적 기본 레벨 × 1.3 + 3, 그 구간 레벨 상한까지). 티어는 아이언(0).
 */

import { BattleScene } from "#app/battle-scene";
import { BSEO } from "#app/bseorogue";
import { globalScene } from "#app/global-scene";
import { BSEO_CHARACTERS, bseoCharacter } from "#data/bseorogue/roster";
import { setRunTier } from "#data/bseorogue/tiers";
import { allMoves } from "#data/data-lists";
import { PokemonMove } from "#data/moves/pokemon-move";
import { BattleType } from "#enums/battle-type";
import { Button } from "#enums/buttons";
import { Command } from "#enums/command";
import { MoveCategory } from "#enums/move-category";
import { MoveUseMode } from "#enums/move-use-mode";
import type { SpeciesId } from "#enums/species-id";
import { UiMode } from "#enums/ui-mode";
import type { EnemyPokemon, PlayerPokemon } from "#field/pokemon";
import type { CommandPhase } from "#phases/command-phase";
import { GameManager } from "#test/framework/game-manager";
import { PromptHandler } from "#test/helpers/prompt-handler";
import type { PartyUiHandler } from "#ui/party-ui-handler";
import fs from "node:fs";
import Phaser from "phaser";
import { beforeAll, describe, expect, it, vi } from "vitest";

const ON = !!process.env.BSEO_SIM;
const CODES = (process.env.BSEO_SIM_CODES ?? "").split(",").filter(Boolean).map(Number);
const PARTY = (process.env.BSEO_SIM_PARTY ?? "solo") as "solo" | "duo" | "trio";
/** 파티에 더할 동료 수 */
const PARTY_SIZE = { solo: 0, duo: 1, trio: 2 } as const;
const WAVES = (process.env.BSEO_SIM_WAVES ?? "5,8,10,13,15,18,20,25,28,30,35,38,40,45,48,50").split(",").map(Number);
const RUNS = Number(process.env.BSEO_SIM_RUNS ?? 2);
const OUT = process.env.BSEO_SIM_OUT ?? "/tmp/bseo-sim.jsonl";
const MAX_TURNS = 80;
const MODE = (process.env.BSEO_SIM_MODE ?? "wave") as "wave" | "block";
/** 구간 모드: 웨이브가 바뀔 때마다 살아 있는 내 실험체 체력을 최대 체력의 이만큼 채워요 (보상 상처약 · 나무열매 대신, 0 = 없음) */
const HEAL = Number(process.env.BSEO_SIM_HEAL ?? 0);
/** 구간 모드에서 돌릴 구간 (1 = 1~10웨이브 … 5 = 41~50웨이브), 빈칸이면 전부 */
const BLOCKS = (process.env.BSEO_SIM_BLOCKS ?? "").split(",").filter(Boolean).map(Number);
/**
 * 진짜 전투 난수 (GameManager 는 테스트가 늘 같게 randBattleSeedInt 를 '항상 가장 큰 값'으로 바꿔요 →
 * 명중 100 아래 스킬이 늘 빗나가고 추가 효과 · 급소가 안 나와요). 만들기 전 원래 함수를 붙잡아 두고 되돌려요
 */
const REAL_RAND_BATTLE = BattleScene.prototype.randBattleSeedInt;

/** 그 웨이브 구간의 레벨 상한 (battle-scene getMaxExpLevel 과 같은 식) */
export function levelCap(wave: number): number {
  const w = Math.ceil(wave / 10) * 10;
  return Math.ceil(((1 + w / 2 + (w / 25) ** 2) * 1.2) / 2) * 2 + 2;
}
/** 그 웨이브에서 보통 내 레벨 (적 기본 레벨 × 1.3 + 3, 상한까지) */
export function levelFor(wave: number): number {
  const base = 1 + wave / 2 + (wave / 25) ** 2;
  return Math.min(levelCap(wave), Math.floor(base * 1.3 + 3));
}

/** 파티 동료: 역할군이 다른 실험체를 종 번호 순서로 돌려 가며 (실험체마다 같은 동료) */
function partners(code: number, n: number): number[] {
  const me = BSEO_CHARACTERS.find(c => c.erCode === code);
  const others = BSEO_CHARACTERS.filter(c => c.erCode !== code && c.playable);
  const out: number[] = [];
  const usedRoles = new Set<unknown>([me?.role]);
  for (let i = 0; out.length < n && i < others.length * 2; i++) {
    const c = others[(code * 7 + i * 13) % others.length];
    if (out.includes(c.erCode) || (usedRoles.has(c.role) && i < others.length)) {
      continue;
    }
    out.push(c.erCode);
    usedRoles.add(c.role);
  }
  return out;
}

interface Result {
  code: number;
  party: number[];
  wave: number;
  run: number;
  level: number;
  win: boolean;
  turns: number;
  timeout: boolean;
  /** 이긴 뒤 남은 체력 비율 (파티 전체) */
  hpLeft: number;
  /** 전투에 나온 내 실험체 수 */
  used: number;
  /** 쓰러진 내 실험체 수 */
  fainted: number;
  enemy: string;
  battleType: string;
  ppOut: boolean;
  moves?: string;
  /** 끝났을 때 상대 남은 체력 비율 (보스는 줄 포함, 팀은 전체) */
  enemyLeft?: number;
  /** 구간 모드: 끝났을 때 웨이브 · 웨이브마다 [웨이브, 시작 체력 %, 턴, 레벨] */
  reached?: number;
  /** 멈춘 단계 이름 · 그때 UI 모드 · 내 파티 체력 */
  endPhase?: string;
  waveLog?: [number, number, number, number][];
  /** 첫 턴 예상 피해 (스킬마다, 상대 최대 체력 대비 %) · 상대 능력 */
  preview?: string;
  /** 내가 고른 스킬 순서 (처음 12개) */
  picks?: string;
  error?: string;
}

/** 내 쪽 AI: 남은 PP 중 '예상 피해 × 명중'이 가장 큰 스킬 (변화 스킬로 능력 올리기는 체력이 넉넉할 때 전투에서 한 번) */
// biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 고르는 규칙이 한곳에 모여 있는 편이 읽기 쉬워요
function pickMove(me: PlayerPokemon, foe: EnemyPokemon, buffed: Set<number>): { pos: number; ppOut: boolean } {
  const moves = me.getMoveset();
  let best = -1;
  let bestScore = -1;
  let ppOut = false;
  const usable = moves.map((m, i) => ({ m, i })).filter(({ m }) => m.ppUsed < m.getMovePp());
  if (usable.length === 0) {
    for (const m of moves) {
      m.ppUsed = 0;
    }
    ppOut = true;
    return { pos: 0, ppOut };
  }
  for (const { m, i } of usable) {
    const move = allMoves[m.moveId];
    let score: number;
    if (move.category === MoveCategory.STATUS) {
      const selfBoost = move.getAttrs("StatStageChangeAttr").some(a => a.selfTarget && a.stages > 0);
      score = selfBoost && !buffed.has(m.moveId) && me.getHpRatio() > 0.7 ? 0.5 : 0.01;
      // 0.5 = 아래에서 '가장 센 공격 피해의 절반'으로 바꿔요
    } else {
      const dmg = foe.getAttackDamage({ source: me, move, simulated: true }).damage;
      const acc = move.accuracy > 0 ? move.accuracy / 100 : 1;
      const charge = move.isChargingMove() ? 0.55 : 1;
      score = dmg * acc * charge + 1;
    }
    if (score > bestScore) {
      bestScore = score;
      best = i;
    }
  }
  // 변화 스킬(능력 올리기)은 공격이 너무 약할 때만 쓰지 않게: 가장 센 공격 피해가 상대 체력의 1/4 넘으면 공격
  const top = usable
    .filter(({ m }) => allMoves[m.moveId].category !== MoveCategory.STATUS)
    .map(({ m, i }) => ({
      i,
      s: foe.getAttackDamage({ source: me, move: allMoves[m.moveId], simulated: true }).damage,
    }))
    .sort((a, b) => b.s - a.s)[0];
  const chosen = allMoves[moves[best].moveId];
  if (chosen.category === MoveCategory.STATUS && top && top.s > foe.hp / 4 && bestScore < 1) {
    best = top.i;
  }
  if (allMoves[moves[best].moveId].category === MoveCategory.STATUS) {
    buffed.add(moves[best].moveId);
  }
  return { pos: best, ppOut };
}

/**
 * 한 전투(blockEnd 없음) 또는 한 구간(blockEnd: 그 웨이브까지 이어서, 체력 · 경험치 그대로, 보상은 안 받음)
 * startLevel: 구간 모드에서 시작 레벨 (없으면 levelFor)
 */
async function fight(
  phaserGame: Phaser.Game,
  codes: number[],
  wave: number,
  run: number,
  blockEnd?: number,
  startLevel?: number,
): Promise<Result> {
  // 전투마다 새 게임: 앞 전투의 UI 대답 타이머를 지워야 해요 (테스트 하나 안에서 여러 번 만들어서)
  clearInterval(PromptHandler.runInterval);
  PromptHandler.runInterval = undefined;
  vi.restoreAllMocks();
  const game = new GameManager(phaserGame);
  BattleScene.prototype.randBattleSeedInt = REAL_RAND_BATTLE;
  const level = startLevel ?? levelFor(wave);
  const res: Result = {
    code: codes[0],
    party: codes,
    wave,
    run,
    level,
    win: false,
    turns: 0,
    timeout: false,
    hpLeft: 0,
    used: 1,
    fainted: 0,
    enemy: "",
    battleType: "",
    ppOut: false,
  };
  game.override.removeEnemyStartingItems = false;
  game.override
    .startingWave(wave)
    .startingLevel(level)
    .seed(`sim-${codes.join("-")}-${wave}-${run}`)
    .playerIVs(20)
    .enemyIVs(null)
    .nature(null)
    .enemyNature(null);
  setRunTier(0);
  // 그 레벨이면 스킨 진화한 모습 · 배운 스킬 (게임에서 레벨이 오르며 진화 · 배우는 그대로)
  const chars = codes.map(c => bseoCharacter(c)!);
  const species = chars.map(c => {
    let id = c.forms[0].id;
    // 스킨 진화가 한 번뿐인 실험체(헨리 · 미르카 · 펜리르 · 비형 · 크레이버 · 루치아 · 세레스)는 진화1 이 끝 (forms[2] 는 게임에서 안 나와요)
    for (const f of c.forms.slice(1, c.lastStage + 1)) {
      if (f.level > 0 && level >= f.level) {
        id = f.id;
      }
    }
    return id;
  });
  await game.classicMode.startBattle(...(species as [SpeciesId]));
  globalScene.getPlayerParty().forEach((p, i) => {
    p.moveset = chars[i].skills.filter(k => k.level <= level).map(k => new PokemonMove(k.move));
  });
  const battle = globalScene.currentBattle;
  res.battleType = BattleType[battle.battleType];
  res.enemy = globalScene
    .getEnemyParty()
    .map(p => `${p.species.name}${p.isBoss() ? `(보스 ${p.bossSegments}줄)` : ""} Lv${p.level}`)
    .join(" · ");

  res.moves = globalScene
    .getPlayerParty()
    .map(p =>
      p
        .getMoveset()
        .map(m => `${allMoves[m.moveId].name}:${m.getMovePp()}`)
        .join("/"),
    )
    .join(" | ");
  {
    const me0 = globalScene.getPlayerParty()[0];
    const foe0 = globalScene.getEnemyField()[0] as EnemyPokemon;
    res.preview = `${me0
      .getMoveset()
      .map(m => {
        const d = foe0.getAttackDamage({ source: me0, move: allMoves[m.moveId], simulated: true });
        return `${Math.round((d.damage / foe0.getMaxHp()) * 100)}%`;
      })
      .join("/")} vs ${foe0.getAbility().name}/${foe0.getTypes().join(",")} me ${me0.getTypes().join(",")}`;
  }
  const pm = globalScene.phaseManager;
  const pi = game.phaseInterceptor as unknown as { run(p: unknown): Promise<void>; target: string };
  pi.target = "__sim__";
  const buffed = new Set<number>();
  const picks: string[] = [];
  let lastWave = -1;
  let waveTurns = 0;
  const waveLog: [number, number, number, number][] = [];
  const used = new Set<number>([0]);
  // UI 를 기다리는 단계에 대신 답하기
  // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 단계 · UI 마다 대답 (한곳에 모아 둬요)
  const timer = setInterval(() => {
    const phase = pm.getCurrentPhase();
    const ui = globalScene.ui;
    const handler = ui.getHandler();
    if (!handler?.active) {
      return;
    }
    const name = phase.phaseName;
    if (name === "CommandPhase" && ui.mode === UiMode.COMMAND) {
      const me = globalScene.getPlayerField()[0] as PlayerPokemon;
      const foe = globalScene.getEnemyField().find(e => e?.isActive(true)) as EnemyPokemon | undefined;
      if (!me || !foe) {
        return;
      }
      const { pos, ppOut } = pickMove(me, foe, buffed);
      res.ppOut ||= ppOut;
      picks.push(me.getMoveset()[pos] ? allMoves[me.getMoveset()[pos].moveId].name : "?");
      (phase as CommandPhase).handleCommand(Command.FIGHT, pos, MoveUseMode.NORMAL);
    } else if (name === "SwitchPhase" && ui.mode === UiMode.PARTY) {
      const party = globalScene.getPlayerParty();
      const slot = party.findIndex((p, i) => i > 0 && !p.isFainted());
      if (slot > 0) {
        used.add(globalScene.getPlayerParty()[slot].id);
        const h = handler as PartyUiHandler;
        h.setCursor(slot);
        h.processInput(Button.ACTION);
        h.processInput(Button.ACTION);
      }
    } else if (name === "SelectModifierPhase" && ui.mode === UiMode.MODIFIER_SELECT) {
      handler.processInput(Button.CANCEL); // 보상 안 받기
    } else if (name === "SelectModifierPhase" && ui.mode === UiMode.CONFIRM) {
      handler.processInput(Button.ACTION); // '정말 안 받을까요?' → 예
    } else if (ui.mode === UiMode.CONFIRM) {
      handler.processInput(Button.CANCEL);
    } else if (ui.mode === UiMode.TARGET_SELECT) {
      handler.processInput(Button.ACTION);
    }
  }, 2);
  // 같은 단계에서 15초 넘게 못 나가면 멈춘 것: 단계 · UI 를 적고 끝내요 (멈춘 채 돌면 메모리가 5GB 넘게 불어나요)
  let lastPhase: unknown = null;
  let lastMove = Date.now();
  try {
    await vi.waitUntil(
      // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 전투 진행 한 바퀴 (멈춤 · 끝 · 턴 세기)
      async () => {
        const phase = pm.getCurrentPhase();
        const name = phase.phaseName;
        if (phase !== lastPhase) {
          lastPhase = phase;
          lastMove = Date.now();
        } else if (Date.now() - lastMove > 15_000) {
          res.error = `stuck ${name}/${UiMode[globalScene.ui.mode]}`;
          return true;
        }
        const wv = globalScene.currentBattle?.waveIndex ?? wave;
        if (blockEnd && wv !== lastWave) {
          if (lastWave > 0 && HEAL > 0) {
            for (const p of globalScene.getPlayerParty()) {
              if (!p.isFainted()) {
                p.hp = Math.min(p.getMaxHp(), p.hp + Math.round(p.getMaxHp() * HEAL));
              }
            }
          }
          lastWave = wv;
          waveTurns = 0;
          buffed.clear();
          const pp = globalScene.getPlayerParty();
          const hp = pp.reduce((a, p) => a + p.hp, 0) / pp.reduce((a, p) => a + p.getMaxHp(), 0);
          waveLog.push([wv, Math.round(hp * 100), 0, Math.max(...pp.map(p => p.level))]);
        }
        if (name === "GameOverPhase") {
          return true;
        }
        if (!blockEnd && (name === "SelectModifierPhase" || name === "BattleEndPhase")) {
          return true;
        }
        if (blockEnd && name === "SelectModifierPhase" && wv >= blockEnd) {
          return true;
        }
        if (name === "TurnEndPhase") {
          res.turns++;
          waveTurns++;
          const last = waveLog.at(-1);
          if (last) {
            last[2] = waveTurns;
          }
          if (waveTurns >= MAX_TURNS) {
            res.timeout = true;
            return true;
          }
        }
        await pi.run(phase);
        return false;
      },
      { interval: 0, timeout: 240_000 },
    );
  } catch (e) {
    res.error = String(e).slice(0, 200);
  } finally {
    clearInterval(timer);
  }
  res.endPhase = `${pm.getCurrentPhase().phaseName}/${UiMode[globalScene.ui.mode]}/${globalScene
    .getPlayerParty()
    .map(p => `${p.name}:${p.hp}/${p.getMaxHp()}`)
    .join(",")}`;
  const party = globalScene.getPlayerParty();
  res.win = !res.timeout && !res.error && globalScene.currentBattle.enemyParty.every(p => p.isFainted());
  if (blockEnd) {
    res.reached = globalScene.currentBattle.waveIndex;
    res.win = res.win && res.reached >= blockEnd;
    res.waveLog = waveLog;
    res.level = Math.max(...globalScene.getPlayerParty().map(p => p.level));
  }
  res.fainted = party.filter(p => p.isFainted()).length;
  res.used = Math.max(1, party.filter(p => p.isFainted() || p.hp < p.getMaxHp() || p.isActive(true)).length);
  res.hpLeft = party.reduce((s, p) => s + p.hp, 0) / party.reduce((s, p) => s + p.getMaxHp(), 0);
  const ep = globalScene.currentBattle.enemyParty;
  const segLeft = (p: EnemyPokemon) => {
    if (p.isFainted()) {
      return 0;
    }
    return p.isBoss() ? (p.bossSegmentIndex + p.getHpRatio()) / p.bossSegments : p.getHpRatio();
  };
  res.enemyLeft = Math.round((ep.reduce((a, p) => a + segLeft(p), 0) / Math.max(1, ep.length)) * 100) / 100;
  res.picks = picks.slice(0, 12).join(">");
  return res;
}

describe.skipIf(!ON)("블서로그 자동 전투 (BSEO_SIM)", () => {
  let phaserGame: Phaser.Game;
  beforeAll(() => {
    phaserGame = new Phaser.Game({ type: Phaser.HEADLESS });
  });

  it.runIf(MODE === "block")(
    "구간마다 (10웨이브씩 이어서) 끝까지 가는지",
    // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 구간 · 판 반복
    async () => {
      const codes = CODES.length > 0 ? CODES : BSEO_CHARACTERS.filter(c => c.playable).map(c => c.erCode);
      const size = PARTY_SIZE[PARTY];
      for (const code of codes) {
        for (let b = 1; b <= BSEO.classicFinalWave / 10; b++) {
          if (BLOCKS.length > 0 && !BLOCKS.includes(b)) {
            continue;
          }
          for (let run = 0; run < RUNS; run++) {
            const party = [code, ...partners(code, size)];
            const start = (b - 1) * 10 + 1;
            const lv = b === 1 ? 5 : levelCap((b - 1) * 10);
            let r: Result;
            try {
              r = await fight(phaserGame, party, start, run, b * 10, lv);
            } catch (e) {
              r = {
                code,
                party,
                wave: start,
                run,
                level: lv,
                win: false,
                turns: 0,
                timeout: false,
                hpLeft: 0,
                used: 0,
                fainted: 0,
                enemy: "",
                battleType: "",
                ppOut: false,
                error: String(e).slice(0, 200),
              };
            }
            fs.appendFileSync(OUT, `${JSON.stringify({ mode: "block", block: b, heal: HEAL, ...r })}\n`);
          }
        }
      }
      expect(true).toBe(true);
    },
    86_400_000,
  );

  it.runIf(MODE === "wave")(
    "웨이브마다 이기는지",
    // biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 자동 전투 도구 — 웨이브 · 판 반복
    async () => {
      const codes = CODES.length > 0 ? CODES : BSEO_CHARACTERS.filter(c => c.playable).map(c => c.erCode);
      const size = PARTY_SIZE[PARTY];
      for (const code of codes) {
        for (const wave of WAVES) {
          if (wave > BSEO.classicFinalWave) {
            continue;
          }
          for (let run = 0; run < RUNS; run++) {
            const party = [code, ...partners(code, size)];
            let r: Result;
            try {
              r = await fight(phaserGame, party, wave, run);
            } catch (e) {
              r = {
                code,
                party,
                wave,
                run,
                level: levelFor(wave),
                win: false,
                turns: 0,
                timeout: false,
                hpLeft: 0,
                used: 0,
                fainted: 0,
                enemy: "",
                battleType: "",
                ppOut: false,
                error: String(e).slice(0, 200),
              };
            }
            fs.appendFileSync(OUT, `${JSON.stringify(r)}\n`);
          }
        }
      }
      expect(true).toBe(true);
    },
    86_400_000,
  );
});
