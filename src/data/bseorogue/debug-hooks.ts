/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 개발 서버 전용 검수 도구 (12-04 SG "게임에 적용했을때 확실히 검수해줘 깨진부분이나 오류있는지")
 *
 * 브라우저 검사(scripts/browser-check/extras_check.py)가 전투 화면에서 진짜 게임 코드로
 * 보스 · 야생동물 · 무기 모습 · 코렐라인 거울 그림을 띄우고 동작을 차례로 재생해 봐요.
 * battle-scene.ts 가 import.meta.env.DEV 일 때만 window.__bseoDebug 로 꺼내요 (배포 판에는 없음)
 */

import { globalScene } from "#app/global-scene";
import { settings } from "#app/global-settings-manager";
import { speciesDataRegistry } from "#app/global-species-data-registry";
import { activeOverrides } from "#app/overrides";
import { playBseoHyperloopIn, playBseoHyperloopOut } from "#data/bseorogue/hyperloop";
import {
  type BseoRenderSlot,
  bseoRenderPropSprite,
  playBseoRenderAction,
  playBseoRenderDeath,
  playBseoRenderIdle,
} from "#data/bseorogue/render-art";
import { bseoSpeciesId } from "#data/bseorogue/roster";
import { bseoMechDebug } from "#data/bseorogue/skill-mech";
import { SKILL_MOVES } from "#data/bseorogue/skill-moves";
import { setBseoWeaponForm } from "#data/bseorogue/weapon-forms";
import type { BiomeId } from "#enums/biome-id";
import { SpeciesId } from "#enums/species-id";
import { getBiomeKey } from "#field/arena";
import type { Pokemon } from "#field/pokemon";
import { PokemonMove } from "#moves/pokemon-move";
import type Phaser from "phaser";

function fieldPokemon(player: boolean): Pokemon | undefined {
  return (player ? globalScene.getPlayerField() : globalScene.getEnemyField())[0];
}

function resolveSpecies(species: string | number): SpeciesId | null {
  if (typeof species === "number") {
    return species >= 1000 ? (species as SpeciesId) : bseoSpeciesId(species);
  }
  const id = (SpeciesId as unknown as Record<string, number>)[species];
  return id == null ? null : (id as SpeciesId);
}

export const bseoDebug = {
  /** 다음 보상 고르기 칸 앞쪽을 이 아이템들로 (reward_check.py, 12-11 ER 장비 이름 · 그림 · 등급 색 확인). 빈 목록이면 원래대로 */
  rewards(names: string[]): void {
    (activeOverrides as unknown as { ITEM_REWARD_OVERRIDE: { name: string }[] }).ITEM_REWARD_OVERRIDE = names.map(
      name => ({ name }),
    );
  },
  /** 실험체 뒤에 깔린 것들 순서 (vis_check.py: 조명 → 그림자 → 외곽선 → 실험체 인지) */
  stack(player: boolean): string[] {
    const p = fieldPokemon(player);
    const parent = p?.parentContainer;
    if (!p || !parent) {
      return [];
    }
    const i = parent.getIndex(p);
    return parent.list.slice(Math.max(0, i - 20), i + 1).map(o => {
      const g = o as Phaser.GameObjects.Image;
      return `${o === p ? "ACTOR" : (g.texture?.key ?? o.type)}${g.visible ? "" : "(hidden)"}${g.blendMode ? ` b${g.blendMode}` : ""}`;
    });
  },
  /** 설정 '실험체 또렷하게' 켜고 끄기 (vis_check.py, 12-18) */
  visibility(on: boolean): void {
    settings.update("display", "battleVisibility", on);
  },
  /** 전투 배경만 다른 바이옴(지역)으로 (vis_check.py — 맵마다 실험체가 잘 보이는지) */
  async arena(biome: number): Promise<string> {
    await globalScene.loadBiomeAssets(biome as BiomeId);
    const key = `${getBiomeKey(biome as BiomeId)}_bg`;
    globalScene.arenaBg.setTexture(key);
    return key;
  },
  /** 화면 UI(대사 창 · 정보 칸)를 숨기기 · 보이기 — 내 쪽 발판이 대사 창에 가려서 발을 볼 때 (ground_check.py) */
  ui(visible: boolean): void {
    globalScene.ui.setVisible(visible);
  },
  /** 지금 나는 소리 (키 · 실제 크기) — 설정 창 검사(settings_check.py)에서 크기가 진짜 바뀌는지 봐요 */
  sounds(): [string, number][] {
    const list = (globalScene.sound as unknown as { sounds: { key: string; isPlaying: boolean; volume: number }[] })
      .sounds;
    return list.filter(s => s.isPlaying).map(s => [s.key, Math.round(s.volume * 1000) / 1000]);
  },
  /** 전투 자리 실험체를 다른 종으로 바꾸고 그림을 받아 서 있기까지 (ER 번호 · SpeciesId 숫자 · "BSEO_ALPHA" 같은 이름) */
  async setSpecies(player: boolean, species: string | number): Promise<string> {
    const pokemon = fieldPokemon(player);
    const id = resolveSpecies(species);
    if (!pokemon || id == null) {
      return `없음: ${species}`;
    }
    pokemon.species = speciesDataRegistry.getSpecies(id);
    pokemon.resetSummonData();
    await pokemon.loadAssets();
    // 렌더 묶음은 로더가 끝날 때 만들어져요
    if (!globalScene.load.isLoading()) {
      globalScene.load.start();
    }
    for (let i = 0; i < 60 && globalScene.load.isLoading(); i++) {
      await new Promise(r => setTimeout(r, 100));
    }
    pokemon.playAnim();
    return `${pokemon.species.name} (${id})`;
  },
  /**
   * 내 자리를 그 실험체로 바꾸고 Q W E R 을 기술로 (12-11 스킬 변경안 브라우저 확인, skill_mech_check.py).
   * 상대는 쓰러지지 않게 체력을 크게 (enemyHp 배). species: 스킨 진화 종(SpeciesId)으로 (12-17 form_check.py)
   */
  async skills(code: number, enemyHp = 20, species?: number): Promise<string> {
    const name = await bseoDebug.setSpecies(true, species ?? code);
    const me = fieldPokemon(true);
    const enemy = fieldPokemon(false);
    if (!me || !SKILL_MOVES[code]) {
      return `없음: ${code}`;
    }
    me.moveset = SKILL_MOVES[code].map(id => new PokemonMove(id));
    me.hp = me.getMaxHp();
    if (enemy) {
      const boost = enemy as unknown as { getMaxHp(): number };
      const max = enemy.getMaxHp() * enemyHp;
      boost.getMaxHp = () => max;
      enemy.hp = max;
      enemy.updateInfo();
    }
    me.updateInfo();
    return name;
  },
  /** 12-18 "다음 맵 넘어갈 때 로딩 안 됨" 확인용: 지금 단계 · 웨이브 · 바이옴 · 그림 불러오기 상태 · 남은 파일 */
  where(): Record<string, unknown> {
    const load = globalScene.load;
    return {
      phase: globalScene.phaseManager.getCurrentPhase()?.phaseName ?? null,
      wave: globalScene.currentBattle?.waveIndex ?? null,
      biome: globalScene.arena?.biomeId ?? null,
      loading: load.isLoading(),
      loaderState: load.state,
      queued: load.list.size,
      inflight: [...load.inflight].map(f => f.key).slice(0, 10),
      totalToLoad: load.totalToLoad,
      totalComplete: load.totalComplete,
      totalFailed: load.totalFailed,
    };
  },
  /** 지금 대사 창 글자 */
  message(): string {
    return globalScene.ui.getMessageHandler().message?.text ?? "";
  },
  /** 스킬 효과 상태 (skill-mech.ts) */
  mech(player: boolean): unknown {
    const pokemon = fieldPokemon(player);
    return pokemon ? bseoMechDebug(pokemon) : null;
  },
  /** 그 자리 동작 한 번 (서 있기로 돌아와요) */
  play(player: boolean, slot: BseoRenderSlot): boolean {
    const pokemon = fieldPokemon(player);
    return !!pokemon && playBseoRenderAction(pokemon, pokemon.species.speciesId, slot);
  },
  /** 무기 모습을 직접 (루미 alert · 헤이즈 rl 등) */
  setForm(player: boolean, form: string | null): boolean {
    const pokemon = fieldPokemon(player);
    if (!pokemon) {
      return false;
    }
    setBseoWeaponForm(pokemon, form ?? undefined);
    return playBseoRenderIdle(pokemon, pokemon.species.speciesId);
  },
  /** 지금 그림 상태 (텍스처 · 동작 · 거울) */
  probe(player: boolean): Record<string, unknown> | null {
    const pokemon = fieldPokemon(player);
    if (!pokemon) {
      return null;
    }
    const sprite = pokemon.getSprite();
    const prop = bseoRenderPropSprite(pokemon);
    return {
      species: pokemon.species.speciesId,
      tex: sprite.texture.key,
      anim: sprite.anims.currentAnim?.key ?? null,
      w: Math.round(sprite.displayWidth),
      h: Math.round(sprite.displayHeight),
      // 12-17 크기 검수: 실험체(컨테이너) 배율 · 그림 배율 · 프레임 실제 픽셀 · 그림 파일 해상도(1 칸 당 픽셀)
      scale: [pokemon.scaleX, sprite.scaleX],
      cut: [sprite.frame?.cutWidth, sprite.frame?.cutHeight, sprite.frame?.realWidth, sprite.frame?.realHeight],
      res: sprite.texture.source[0]?.resolution,
      prop: prop ? { anim: prop.anims.currentAnim?.key ?? null, x: prop.x, y: prop.y } : null,
      // 화면(320 × 180) 칸: 그림 기준점 · 칸 아래 · 프레임 (feet_check.py)
      world: (() => {
        const m = sprite.getWorldTransformMatrix();
        const b = sprite.getBounds();
        return {
          x: m.tx,
          y: m.ty,
          top: b.top,
          bottom: b.bottom,
          left: b.left,
          right: b.right,
          frame: sprite.frame?.name,
        };
      })(),
    };
  },
  /** 연출 속도 (1 = 보통, 0.2 = 다섯 배 느리게) — 화면 찍기가 느려서 연출 중간을 볼 때 (entry_check.py) */
  slow(scale: number): void {
    globalScene.tweens.timeScale = scale;
    globalScene.time.timeScale = scale;
    globalScene.anims.globalTimeScale = scale;
  },
  /** 하이퍼루프 등장 · 퇴장 연출만 다시 (entry_check.py) */
  arrive(player: boolean, out = false): void {
    const pokemon = fieldPokemon(player);
    if (pokemon) {
      (out ? playBseoHyperloopOut : playBseoHyperloopIn)(pokemon, () => {
        pokemon.setAlpha(1);
        pokemon.setVisible(true);
      });
    }
  },
  /** 쓰러짐 연출만 (동작 → 그 자리에서 흐려짐, faint-phase.ts 와 같게) — 다 끝나면 다시 보이게 (entry_check.py) */
  faint(player: boolean): void {
    const pokemon = fieldPokemon(player);
    if (!pokemon) {
      return;
    }
    const fade = () =>
      globalScene.tweens.add({
        targets: pokemon,
        alpha: 0,
        duration: 700,
        ease: "Quad.easeIn",
        onComplete: () =>
          globalScene.time.delayedCall(800, () => {
            pokemon.setAlpha(1);
            pokemon.playAnim();
          }),
      });
    if (!playBseoRenderDeath(pokemon, pokemon.species.speciesId, fade)) {
      fade();
    }
  },
  /** 실험체 그림 숨기기 · 보이기 (feet_check.py: 숨긴 화면과 빼서 실험체 픽셀만 찾아요) */
  show(player: boolean, visible: boolean): void {
    const pokemon = fieldPokemon(player);
    pokemon?.getSprite()?.setVisible(visible);
    pokemon?.getTintSprite()?.setVisible(false);
  },
};
