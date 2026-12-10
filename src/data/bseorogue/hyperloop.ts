/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 실험체 등장 · 퇴장을 이터널 리턴 하이퍼루프 순간이동처럼 (12-10 SG "등장 때도 가라 ~ 이런 식 말고 자연스럽게
 * 이터널리턴 설정에 맞춰서 나타나게").
 *
 * 몬스터볼 던지기 · 열기 대신: 발 자리에 푸른 빛기둥이 서고 → 발밑 고리가 퍼지면서 → 실험체가 하얗게 빛나며 나타나요
 * (빛이 빠지면서 원래 색으로). 퇴장은 거꾸로 빛 속으로 사라져요. 그림은 처음 쓸 때 캔버스로 만들어요.
 * 글: locales/ko/battle.json (playerGo · trainerSendOut · playerComeBack · trainerComeBack)
 */

import { audioManager } from "#app/global-audio-manager";
import { globalScene } from "#app/global-scene";
import type { Pokemon } from "#field/pokemon";
import Phaser from "phaser";

const BEAM_KEY = "bseo_hyperloop_beam";
const RING_KEY = "bseo_hyperloop_ring";
/** 하이퍼루프 빛 색 (ER 하이퍼루프 장치의 하늘색) */
export const BSEO_HYPERLOOP_TINT = 0x9fe8ff;
/** 그림 칸 아래에서 발까지 (render-art.ts RENDER_FOOT_Y) */
const FOOT_UP = 3;

function makeTextures(): boolean {
  const textures = globalScene?.textures;
  if (!textures?.createCanvas) {
    return false;
  }
  try {
    if (!textures.exists(BEAM_KEY)) {
      const w = 64;
      const h = 256;
      const tex = textures.createCanvas(BEAM_KEY, w, h);
      if (tex) {
        const ctx = tex.getContext();
        // 가로: 가운데가 밝고 가장자리로 옅게, 세로: 아래가 진하고 위로 갈수록 사라지게
        const across = ctx.createLinearGradient(0, 0, w, 0);
        across.addColorStop(0, "rgba(120,220,255,0)");
        across.addColorStop(0.3, "rgba(120,220,255,0.55)");
        across.addColorStop(0.5, "rgba(235,250,255,1)");
        across.addColorStop(0.7, "rgba(120,220,255,0.55)");
        across.addColorStop(1, "rgba(120,220,255,0)");
        ctx.fillStyle = across;
        ctx.fillRect(0, 0, w, h);
        ctx.globalCompositeOperation = "destination-in";
        const up = ctx.createLinearGradient(0, h, 0, 0);
        up.addColorStop(0, "rgba(0,0,0,1)");
        up.addColorStop(0.55, "rgba(0,0,0,0.7)");
        up.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = up;
        ctx.fillRect(0, 0, w, h);
        tex.refresh();
      }
    }
    if (!textures.exists(RING_KEY)) {
      const w = 256;
      const h = 64;
      const tex = textures.createCanvas(RING_KEY, w, h);
      if (tex) {
        const ctx = tex.getContext();
        ctx.save();
        ctx.scale(1, h / w);
        const g = ctx.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
        g.addColorStop(0, "rgba(160,235,255,0.35)");
        g.addColorStop(0.62, "rgba(160,235,255,0.15)");
        g.addColorStop(0.8, "rgba(220,248,255,0.95)");
        g.addColorStop(0.9, "rgba(120,220,255,0.5)");
        g.addColorStop(1, "rgba(120,220,255,0)");
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, w, w);
        ctx.restore();
        tex.refresh();
      }
    }
  } catch {
    // 검사 환경(가짜 캔버스)
    return false;
  }
  return textures.exists(BEAM_KEY) && textures.exists(RING_KEY);
}

interface Glow {
  beam: Phaser.GameObjects.Image;
  ring: Phaser.GameObjects.Image;
  width: number;
}

/** 발 자리에 빛기둥 · 고리 (실험체 바로 앞에 그려요) */
function addGlow(pokemon: Pokemon): Glow | null {
  if (!makeTextures() || !globalScene.add?.image) {
    return null;
  }
  const parent = pokemon.parentContainer ?? globalScene.field;
  const scale = pokemon.getSpriteScale?.() ?? 1;
  const width = (pokemon.isPlayer() ? 36 : 28) * scale;
  const height = (pokemon.isPlayer() ? 120 : 90) * scale;
  const footY = pokemon.y - FOOT_UP * scale;
  const beam = globalScene.add
    .image(pokemon.x, footY + 2 * scale, BEAM_KEY)
    .setOrigin(0.5, 1)
    .setDisplaySize(width, height)
    .setBlendMode(Phaser.BlendModes.ADD)
    .setAlpha(0);
  const ring = globalScene.add
    .image(pokemon.x, footY, RING_KEY)
    .setDisplaySize(width * 1.5, width * 1.5 * 0.25)
    .setBlendMode(Phaser.BlendModes.ADD)
    .setAlpha(0);
  parent.add([ring, beam]);
  return { beam, ring, width };
}

function clearGlow(glow: Glow): void {
  glow.beam.destroy();
  glow.ring.destroy();
}

/**
 * 하이퍼루프로 도착: pokemon 은 자리 · 그림 준비가 끝나 있고(필드에 넣고 playAnim 한 뒤) 아직 안 보여도 돼요.
 * 다 나타나면 done
 */
export function playBseoHyperloopIn(pokemon: Pokemon, done: () => void): void {
  const scale = pokemon.getSpriteScale();
  pokemon.setScale(scale);
  pokemon.setVisible(true);
  pokemon.getSprite().setVisible(true);
  const glow = addGlow(pokemon);
  if (!glow || !globalScene.tweens) {
    pokemon.setAlpha(1);
    done();
    return;
  }
  audioManager.playSound("se/pb_rel");
  pokemon.setAlpha(0);
  const beamScaleX = glow.beam.scaleX;
  glow.beam.scaleX = beamScaleX * 0.15;
  const ringScaleX = glow.ring.scaleX;
  const ringScaleY = glow.ring.scaleY;
  glow.ring.setScale(ringScaleX * 0.4, ringScaleY * 0.4);
  // 1) 빛기둥이 서요
  globalScene.tweens.add({
    targets: glow.beam,
    alpha: 0.95,
    scaleX: beamScaleX,
    duration: 200,
    ease: "Quad.easeOut",
  });
  globalScene.tweens.add({
    targets: glow.ring,
    alpha: 1,
    scaleX: ringScaleX,
    scaleY: ringScaleY,
    duration: 260,
    ease: "Quad.easeOut",
  });
  // 2) 실험체가 하얗게 빛나며 나타나요
  globalScene.time.delayedCall(170, () => {
    pokemon.tint(BSEO_HYPERLOOP_TINT, 1);
    globalScene.tweens.add({ targets: pokemon, alpha: 1, duration: 300, ease: "Sine.easeOut" });
    globalScene.time.delayedCall(220, () => pokemon.untint(420, "Sine.easeIn"));
  });
  // 3) 빛이 빠져요
  globalScene.time.delayedCall(430, () => {
    globalScene.tweens.add({
      targets: glow.beam,
      alpha: 0,
      scaleX: beamScaleX * 0.1,
      duration: 380,
      ease: "Quad.easeIn",
    });
    globalScene.tweens.add({
      targets: glow.ring,
      alpha: 0,
      scaleX: ringScaleX * 1.35,
      scaleY: ringScaleY * 1.35,
      duration: 420,
      ease: "Quad.easeOut",
      onComplete: () => {
        clearGlow(glow);
        pokemon.getSprite().clearTint();
        done();
      },
    });
  });
}

/** 하이퍼루프로 떠나기: 빛기둥 속에서 하얗게 빛나며 사라져요. 다 사라지면 done (실험체는 안 보이게 두지 않아요 — 부른 쪽이 leaveField) */
export function playBseoHyperloopOut(pokemon: Pokemon, done: () => void): void {
  const glow = addGlow(pokemon);
  if (!glow || !globalScene.tweens) {
    done();
    return;
  }
  audioManager.playSound("se/pb_rel");
  const beamScaleX = glow.beam.scaleX;
  glow.beam.scaleX = beamScaleX * 0.4;
  pokemon.tint(BSEO_HYPERLOOP_TINT, 1, 200, "Sine.easeIn");
  globalScene.tweens.add({ targets: glow.beam, alpha: 0.9, scaleX: beamScaleX, duration: 200, ease: "Quad.easeOut" });
  globalScene.tweens.add({ targets: glow.ring, alpha: 0.9, duration: 200 });
  globalScene.tweens.add({
    targets: pokemon,
    alpha: 0,
    delay: 160,
    duration: 260,
    ease: "Sine.easeIn",
    onComplete: () => {
      globalScene.tweens.add({
        targets: [glow.beam, glow.ring],
        alpha: 0,
        duration: 260,
        onComplete: () => clearGlow(glow),
      });
      pokemon.setAlpha(1);
      pokemon.untint(0);
      done();
    },
  });
}
