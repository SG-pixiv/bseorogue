/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 전투 실험체 또렷하게 (12-18 SG "각 실험체 가시성이 좀 떨어지는데 그거해결할방법까지 적어서나한테말해줘"
 * → 견본 visibility-1218.png 의 추천 A + B + C, 설정 '화면' → '실험체 또렷하게' 로 끄고 켜요)
 *
 * 렌더 배경(ER 맵)이 실험체와 밝기 · 채도가 비슷해서 실험체가 묻혀 보였어요.
 *   A 배경: 조금 어둡게 · 채도 낮게 · 살짝 흐리게 (arenaBg 안쪽 필터)
 *   B 외곽선: 실험체(Container)에 Glow 필터 둘 — 밝은 안쪽 테 + 어두운 바깥 테 (구운 발밑 그림자는 잘라서 빼고).
 *     그림(Sprite)에 붙이면 Phaser 4 필터가 물체 자기 크기(렌더 그림 1칸 = 1픽셀)로 그려 계단지고 머리가 잘려요
 *     → 크기가 없는 Container 에 붙여 화면 크기로 (12-18 vis_check 에서 봄). 같은 그림을 칠해 깔면 구운 그림자까지 칠해져서 안 써요
 *   C 발판 조명: 발밑에 부드러운 빛 (render-art.ts 발밑 그림자와 같이 따라다녀요)
 * 필터는 WebGL 에서만 있어요 → 검사 환경 · 캔버스 그리기면 A · B 는 그대로예요.
 */
import { globalScene } from "#app/global-scene";
import { settings } from "#app/global-settings-manager";
import Phaser from "phaser";

/** A: 배경 밝기 (1 = 그대로) · 채도 (0 = 그대로, -1 = 흑백) · 흐림 세기 (화면 픽셀 기준) */
export const BSEO_VIS_BG_BRIGHTNESS = 0.8;
export const BSEO_VIS_BG_SATURATE = -0.18;
export const BSEO_VIS_BG_BLUR = 0.6;
/** B: 어두운 바깥 테 · 밝은 안쪽 테 (Glow: 색 · 세기 · 거리 화면 픽셀) */
export const BSEO_VIS_EDGE = { color: 0x05050a, strength: 2.2, distance: 3 } as const;
export const BSEO_VIS_RIM = { color: 0xfff3df, strength: 0.5, distance: 2 } as const;

/** C: 켜면 발밑 그림자를 이만큼만 (발판 조명 가운데가 너무 까맣게 뚫려 보이지 않게) */
export const BSEO_VIS_SHADOW_ALPHA = 0.8;

/** 설정 '실험체 또렷하게' (처음엔 켜짐). 예전 저장에 없으면 켜짐 */
export function bseoVisibilityOn(): boolean {
  return settings.display.battleVisibility !== false;
}

interface BgFx {
  color: Phaser.Filters.ColorMatrix;
  blur: Phaser.Filters.Blur;
}
const bgFx = new WeakMap<Phaser.GameObjects.GameObject, BgFx>();

/** A: 전투 배경 (arenaBg · 바뀔 때 쓰는 arenaBgTransition) 에 어둡게 · 채도 ↓ · 살짝 흐림을 켜고 꺼요 */
export function syncBseoArenaVisibility(): void {
  const on = bseoVisibilityOn();
  for (const bg of [globalScene?.arenaBg, globalScene?.arenaBgTransition]) {
    if (!bg) {
      continue;
    }
    let fx = bgFx.get(bg);
    if (!fx && on) {
      if (typeof bg.enableFilters !== "function" || globalScene?.renderer?.type !== Phaser.WEBGL) {
        continue;
      }
      try {
        bg.enableFilters();
        // 물체 자기 크기(320×240칸 = 픽셀)로 그리면 흐릿하게 늘어나서, 화면 크기 그대로 (배경은 어차피 화면 전체)
        bg.setFiltersFocusContext(true);
        const list = bg.filters?.internal;
        if (!list) {
          continue;
        }
        const color = list.addColorMatrix();
        color.colorMatrix.saturate(BSEO_VIS_BG_SATURATE);
        color.colorMatrix.brightness(BSEO_VIS_BG_BRIGHTNESS, true);
        const blur = list.addBlur(0, 1, 1, BSEO_VIS_BG_BLUR, 0xffffff, 1);
        fx = { color, blur };
        bgFx.set(bg, fx);
      } catch {
        continue;
      }
    }
    fx?.color.setActive(on);
    fx?.blur.setActive(on);
  }
}

/** 이 배경에 A 가 켜져 있는지 (시험 · 디버그) */
export function bseoArenaVisibilityActive(bg: Phaser.GameObjects.GameObject | undefined | null): boolean {
  const fx = bg ? bgFx.get(bg) : undefined;
  return !!fx?.color.active;
}

interface OutlineFx {
  rim: Phaser.Filters.ParallelFilters;
  edge: Phaser.Filters.ParallelFilters;
}
const outlineFx = new WeakMap<object, OutlineFx>();
/** 실험체마다 지난번 3D 렌더였는지 (설정을 바꿀 때 다시 맞추려고) */
const isRender = new WeakMap<object, boolean>();
/** 외곽선을 붙인 실험체 (설정을 바꿀 때 다시 맞추려고, 사라지면 빠져요) */
const outlined = new Set<Phaser.GameObjects.Container>();

/**
 * 진하기 자르기: 진하기 a → 4a − 1.8 (0.45 아래는 0, 0.7 위는 1). 그림 안에 구운 발밑 그림자(가장 진한 곳 0.42)는
 * 테 계산에서 빠져요 — 안 자르면 Glow 가 옅은 그림자 전체를 진하게 칠해 발밑이 구멍처럼 넓게 어두워졌어요 (12-18 vis_check)
 */
// 덧셈 칸(5번째)은 0~255 단위예요 (Phaser ColorMatrix.getData 가 255 로 나눠요)
const CUT = [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 4, -1.8 * 255];

/** 원래 그림은 그대로 두고(bottom), 자른 모양으로 만든 테만(top: 자르기 → Glow knockout) 위에 얹어요 */
function addCutGlow(
  list: Phaser.GameObjects.Components.FilterList,
  color: number,
  outer: number,
  inner: number,
  quality: number,
  distance: number,
): Phaser.Filters.ParallelFilters {
  const pf = list.addParallelFilters();
  pf.top.addColorMatrix().colorMatrix.set(CUT);
  pf.top.addGlow(color, outer, inner, 1, true, quality, distance);
  return pf;
}

/**
 * B: 3D 렌더 실험체(render)면 외곽선을 켜고, 아니면 꺼요 (Pokemon.playAnim).
 * 실험체(Container)에 필터를 붙이면 크기가 없어 화면 크기 그대로 그려요 (선명 · 안 잘림)
 */
export function syncBseoOutline(actor: Phaser.GameObjects.Container, render: boolean): void {
  isRender.set(actor, render);
  const on = render && bseoVisibilityOn();
  let fx = outlineFx.get(actor);
  if (!fx && on) {
    if (typeof actor.enableFilters !== "function" || globalScene?.renderer?.type !== Phaser.WEBGL) {
      return;
    }
    try {
      actor.enableFilters();
      actor.setFiltersFocusContext(true);
      const list = actor.filters?.internal;
      if (!list) {
        return;
      }
      // 안쪽 밝은 테(림 라이트) 먼저, 그다음 바깥 어두운 테 (밝은 테는 모양 안쪽이라 바깥 테 계산을 안 바꿔요)
      const rim = addCutGlow(list, BSEO_VIS_RIM.color, 0, BSEO_VIS_RIM.strength, 5, BSEO_VIS_RIM.distance);
      const edge = addCutGlow(list, BSEO_VIS_EDGE.color, BSEO_VIS_EDGE.strength, 0, 6, BSEO_VIS_EDGE.distance);
      fx = { rim, edge };
      outlineFx.set(actor, fx);
      outlined.add(actor);
      actor.once("destroy", () => outlined.delete(actor));
    } catch {
      return;
    }
  }
  fx?.rim.setActive(on);
  fx?.edge.setActive(on);
}

/** 이 실험체에 외곽선이 켜져 있는지 (시험 · 디버그) */
export function bseoOutlineShown(actor: object | undefined | null): boolean {
  return !!(actor && outlineFx.get(actor)?.edge.active);
}

/** 설정을 바꾸면 배경 · 외곽선을 다시 맞춰요 (발판 조명은 render-art 가 매 장 설정을 봐요) */
export function onBseoVisibilityChanged(): void {
  syncBseoArenaVisibility();
  for (const actor of outlined) {
    syncBseoOutline(actor, isRender.get(actor) ?? false);
  }
}
