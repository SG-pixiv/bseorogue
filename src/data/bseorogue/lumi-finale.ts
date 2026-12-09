/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 루미(경계 모드) 최종 보스 연출 (12-04, SG "일단 루미 연출까지 해줘", 엑셀 '한눈에' "일단 시안 보고 추후수정")
 *
 * 50웨이브 루미는 포켓로그 최종 보스(무한다이노 2단계) 자리를 블서로그 것으로 바꾼 2단계 싸움이에요.
 *  1단계: 등장 대사 → 싸움 (곡 bseo_final). 체력 칸을 다 깎아도 1 남기고 버텨요.
 *  2단계: "리미터 해제!" 대사 → 체력 다시 가득 · 체력 칸 다시 · 공격 · 스킬 증폭 · 방어 · 스킬 저항 · 스피드 +1단계 ·
 *         눈이 빨간 '경계 모드' 그림(905 alert) · 곡이 관장 곡(bseo_leader)으로
 *  이기면 쓰러지기 전 대사, 지면 판 끝 전에 대사
 * 대사는 SG-정할-것-2.xlsx '루미 대사' (SG: 추천대로)
 */

import { BSEO } from "#app/bseorogue";
import { audioManager } from "#app/global-audio-manager";
import { globalScene } from "#app/global-scene";
import { playBseoRenderIdle } from "#data/bseorogue/render-art";
import { setBseoWeaponForm } from "#data/bseorogue/weapon-forms";
import { SpeciesId } from "#enums/species-id";
import { Stat } from "#enums/stat";
import type { EnemyPokemon, Pokemon } from "#field/pokemon";

/** 루미 대사 ($ = 다음 장) — SG 엑셀 '루미 대사' */
export const BSEO_LUMI_LINES = {
  encounter:
    "삐빅-! 비정상 접근 감지… 생존자님, 여기까지 오셨네요?$루미, 지금부터 경계 모드예요.$데이터가 과열되기 전에 끝내 드릴게요!",
  phase2: "앗, 출력이 떨어지고 있어요…!$헤헤, 아직 끝이 아니에요. 리미터 해제!$경계 모드 2단계 — 진심으로 갈게요!",
  defeated: "삐빅… 시스템 다운… 생존자님, 정말 대단해요.$이번 실험은 생존자님의 승리랍니다! 축하해요!",
  won: "생존자님 데이터는 잘 받아 뒀어요.$다음 실험에서 또 만나요!",
} as const;

export const BSEO_LUMI_NAME = "루미";
/** 2단계 그림 모습 (scripts/er-render/lumi_alert.py) */
export const BSEO_LUMI_ALERT_FORM = "alert";
/** 1단계 · 2단계 곡 */
export const BSEO_LUMI_BGM = ["bseo_final", "bseo_leader"] as const;

/** 2단계에서 +1단계 오르는 능력 (공격 · 스킬 증폭 · 방어 · 스킬 저항 · 스피드) */
const LUMI_PHASE_TWO_STATS = [Stat.ATK, Stat.SPATK, Stat.DEF, Stat.SPDEF, Stat.SPD] as const;

const phaseTwo = new WeakSet<object>();

/** 지금이 50웨이브 루미 판인지 (클래식 마지막 웨이브) */
export function bseoIsLumiWave(waveIndex = globalScene.currentBattle?.waveIndex ?? 0): boolean {
  return BSEO.lumiFinale && globalScene.gameMode.isClassic && globalScene.gameMode.isWaveFinal(waveIndex);
}

/** 이 상대가 최종 보스 루미인지 */
export function bseoIsLumiFinale(pokemon: Pokemon): boolean {
  return !pokemon.isPlayer() && pokemon.species.speciesId === SpeciesId.BSEO_LUMI && bseoIsLumiWave();
}

/** 1단계 루미 (아직 리미터 해제 전) */
export function bseoLumiInPhaseOne(pokemon: Pokemon): boolean {
  return bseoIsLumiFinale(pokemon) && !phaseTwo.has(pokemon);
}

export function bseoLumiInPhaseTwo(pokemon: Pokemon): boolean {
  return bseoIsLumiFinale(pokemon) && phaseTwo.has(pokemon);
}

/** 1단계에서는 쓰러지지 않아요 (체력 1 남기고) */
export function bseoLumiCapDamage(pokemon: Pokemon, damage: number): number {
  return bseoLumiInPhaseOne(pokemon) ? Math.max(0, Math.min(damage, pokemon.hp - 1)) : damage;
}

/** 1단계 루미가 체력 1까지 내려왔는지 (그러면 2단계로) */
export function bseoLumiNeedsPhaseTwo(pokemon: Pokemon): boolean {
  return bseoLumiInPhaseOne(pokemon) && pokemon.hp <= 1;
}

/** 지금 루미 곡 (battle.ts getBgmOverride) */
export function bseoLumiBgm(): string {
  const lumi = globalScene.getEnemyParty().find(p => p.species.speciesId === SpeciesId.BSEO_LUMI);
  return lumi && phaseTwo.has(lumi) ? BSEO_LUMI_BGM[1] : BSEO_LUMI_BGM[0];
}

/**
 * 2단계 시작 (damage-anim-phase.ts 끝에서): 대사 → 체력 · 체력 칸 다시 · 능력 +1 · 경계 모드 그림 · 곡 → done
 */
export function bseoStartLumiPhaseTwo(pokemon: EnemyPokemon, done: () => void): void {
  phaseTwo.add(pokemon);
  audioManager.fadeOutBgm(1500, true);
  globalScene.ui.showDialogue(BSEO_LUMI_LINES.phase2, BSEO_LUMI_NAME, null, () => {
    pokemon.resetStatus(false, false, false, false);
    pokemon.hp = pokemon.getMaxHp();
    if (pokemon.isBoss()) {
      pokemon.bossSegmentIndex = pokemon.bossSegments - 1;
    }
    setBseoWeaponForm(pokemon, BSEO_LUMI_ALERT_FORM);
    playBseoRenderIdle(pokemon, pokemon.species.speciesId);
    pokemon.updateInfo();
    pokemon.bseoRefreshBossSegments();
    globalScene.phaseManager.unshiftNew("StatStageChangePhase", {
      battlerIndex: pokemon.getBattlerIndex(),
      changes: LUMI_PHASE_TWO_STATS.map(stat => ({ stat, stages: 1 })),
      sourcePokemon: pokemon,
    });
    audioManager.playBgm(BSEO_LUMI_BGM[1], true);
    done();
  });
}

/** 판이 끝났을 때 루미가 할 말 (이기면 defeated, 50웨이브에서 지면 won), 루미 판이 아니면 null */
export function bseoLumiEndLine(isVictory: boolean): string | null {
  if (!bseoIsLumiWave()) {
    return null;
  }
  if (!globalScene.getEnemyParty().some(p => p.species.speciesId === SpeciesId.BSEO_LUMI)) {
    return null;
  }
  return isVictory ? null : BSEO_LUMI_LINES.won;
}
