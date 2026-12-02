/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 이터널 리턴 3D 모델 렌더 그림 (12-02, docs 4-32 · 4-33)
 *
 * SG PC 에서 블렌더로 렌더한 실험체 동작 그림(scripts/er-render/render_er.py)을
 * pack_render.py 가 실험체 · 방향마다 한 장(WebP) + JSON 으로 묶고, import_render.py 가 저장소에 넣어요.
 *   assets/er/render/char/<ER번호>_<front|back>.webp · .json   전투 자리 동작 묶음 (서 있기 · 공격 · Q W E R · 쓰러짐)
 *   assets/er/render/char/<ER번호>_<front|back>_still.webp      서 있기 첫 장 (고르기 · 정보 화면 · 묶음을 받기 전)
 *   assets/er/render/char/<ER번호>_<front|back>_<무기>.webp · .json  스킬에 따라 바뀌는 다른 무기 모습 (블레어 양날검 등, 12-02 밤)
 *
 * 그림은 게임 칸 1 = k 픽셀(지금 3)로 크게 들어 있고, 프레임 크기만 칸 단위로 바꿔서
 * (텍스처 resolution + trim) 예전 96칸 그림과 같은 자리 · 크기로 선명하게 그려요.
 * 기본 스킨 모델만 렌더해서, 스킨 진화한 모습도 같은 그림이에요.
 */
import { globalScene } from "#app/global-scene";
import { BSEO_RENDER, BSEO_RENDER_FORMS, BSEO_RENDER_K } from "#data/bseorogue/render-manifest";
import { erCodeOfSpecies } from "#data/bseorogue/roster";
import { bseoSkillVoiceKey } from "#data/bseorogue/voice";
import type { MoveId } from "#enums/move-id";
import type { SpeciesId } from "#enums/species-id";
import { getCachedUrl } from "#utils/fetch-utils";
import Phaser from "phaser";

export type BseoRenderView = "front" | "back";
export const BSEO_RENDER_SLOTS = ["idle", "attack", "q", "w", "e", "r", "death"] as const;
export type BseoRenderSlot = (typeof BSEO_RENDER_SLOTS)[number];

/** 그림 칸 (팬키트 그림과 같은 96칸). 발 기준점은 가운데 · 아래에서 3칸 위 (placeholder-art.ts 의 FOOT_Y) */
export const RENDER_CELL = 96;
export const RENDER_FOOT_Y = RENDER_CELL - 3;
/** 렌더한 동작은 초당 10장 */
const FRAME_RATE = 10;
/** 동시에 들고 있는 동작 묶음 수 (한 장이 그래픽 메모리 15~20MB 라 판이 길어지면 지워요) */
const MAX_LOADED = 10;
/** 쓰러짐 동작이 끝나기를 기다리는 가장 긴 시간 */
const DEATH_WAIT_MS = 2500;

/**
 * 스킬에 따라 무기 모습이 바뀌는 실험체 (ER 번호 → 규칙). 모습 이름은 렌더한 무기 이름 소문자 (BSEO_RENDER_FORMS)
 * - toggle: 이 자리 동작을 쓰고 나면 다음 모습으로 (기본 → 첫째 → … → 기본)
 *
 * 블레어 84 (SG 12-02 19:03 "블레어 무기도 스킬따라 달라지게"): 게임에선 D(시프트 러시)로 쌍검 ↔ 양날검을 바꾸고
 * Q W E 가 모습마다 달라요. 블서로그엔 D 가 없어서 Q W E 를 쓸 때마다 모습이 바뀌어요 (스킬 → 시프트 → 다음 스킬 순서).
 * R · 기본 공격은 지금 모습 그대로.
 * 리오 31 (SG 19:41): Q 를 쓰면 장궁(rong, 기본) ↔ 단궁(short). 효과(장궁 = 스킬 피해, 단궁 = 속도 버프)는 나중에
 * 알렉스 27 (SG 19:41): E 를 쓸 때마다 권총(기본) → 표창 → 톤파 → 양손검 → 권총. 무기마다 다른 효과는 나중에
 */
export const BSEO_RENDER_FORM_RULES: Readonly<Record<number, { readonly toggle: readonly BseoRenderSlot[] }>> = {
  27: { toggle: ["e"] },
  31: { toggle: ["q"] },
  84: { toggle: ["q", "w", "e"] },
};

/** 묶음 JSON: 자리마다 [x, y, w, h, dx, dy] (묶음 픽셀, dx · dy = 조각 왼쪽 위가 발 기준점에서 떨어진 거리) */
export interface BseoRenderData {
  v: number;
  k: number;
  slots: Partial<Record<BseoRenderSlot, number[][]>>;
}

/** 전투 자리 그림을 쓰는 실험체 (Pokemon 을 직접 가져오면 순환 가져오기라 필요한 것만) */
export interface BseoRenderActor {
  isPlayer(): boolean;
  getSprite(): Phaser.GameObjects.Sprite;
  getTintSprite(): Phaser.GameObjects.Sprite | null;
}

/** 렌더 그림이 있는 실험체의 ER 번호 (없으면 null) */
export function bseoRenderCode(speciesId: SpeciesId, view: BseoRenderView): number | null {
  const code = erCodeOfSpecies(speciesId);
  return code != null && BSEO_RENDER[code]?.[view] ? code : null;
}

/** 렌더 그림 파일 (form: 다른 무기 모습, 서 있기 첫 장은 기본 모습만) */
export function bseoRenderFile(
  code: number,
  view: BseoRenderView,
  kind: "sheet" | "json" | "still",
  form?: string,
): string {
  const base = `er/render/char/${code}_${view}${form && kind !== "still" ? `_${form}` : ""}`;
  const ends = { sheet: ".webp", json: ".json", still: "_still.webp" } as const;
  return base + ends[kind];
}

export function bseoRenderTextureKey(code: number, view: BseoRenderView, form?: string): string {
  return `bseo_render_${code}_${view}${form ? `_${form}` : ""}`;
}

export function bseoRenderAnimKey(code: number, view: BseoRenderView, slot: BseoRenderSlot, form?: string): string {
  return `${bseoRenderTextureKey(code, view, form)}_${slot}`;
}

/** 이 실험체의 다른 무기 모습들 (모습 규칙이 있는 실험체만, 없으면 []) */
export function bseoRenderForms(code: number): readonly string[] {
  return BSEO_RENDER_FORM_RULES[code] ? (BSEO_RENDER_FORMS[code] ?? []) : [];
}

/** 실험체마다 지금 무기 모습 (undefined = 기본) */
const currentForm = new WeakMap<object, string | undefined>();

/** 스킬 자리를 쓴 뒤의 모습 (규칙이 없거나 그 자리가 아니면 그대로) */
export function bseoRenderNextForm(code: number, form: string | undefined, slot: BseoRenderSlot): string | undefined {
  const rule = BSEO_RENDER_FORM_RULES[code];
  const forms = bseoRenderForms(code);
  if (!rule?.toggle.includes(slot) || forms.length === 0) {
    return form;
  }
  const cycle: (string | undefined)[] = [undefined, ...forms];
  return cycle[(cycle.indexOf(form) + 1) % cycle.length];
}

/**
 * 고해상도 조각 하나를 칸 좌표로: 묶음 픽셀(k 배) → 칸. 칸 안 왼쪽 위 자리 · 크기
 * (칸 밖으로 나가도 돼요: 무기 · 쓰러진 몸 등은 96칸보다 커요)
 */
export function hiResTrim(
  piece: readonly number[],
  k: number,
  cell = RENDER_CELL,
  footY = RENDER_FOOT_Y,
): { x: number; y: number; w: number; h: number } {
  const [, , w, h, dx, dy] = piece;
  return { x: cell / 2 + dx / k, y: footY + dy / k, w: w / k, h: h / k };
}

/**
 * 텍스처에 고해상도 프레임을 더해요. 텍스처 픽셀(x, y, w, h)을 잘라 칸(96) 크기 스프라이트로 보이게:
 * 그릴 때 크기는 cut ÷ resolution(k), 스프라이트 크기 · 원점은 trim 의 원래 크기(96칸)
 */
export function addHiResFrame(
  tex: Phaser.Textures.Texture,
  name: string,
  piece: readonly number[],
  k: number,
): Phaser.Textures.Frame | null {
  const [x, y, w, h] = piece;
  const frame = tex.add(name, 0, x, y, Math.max(1, w), Math.max(1, h));
  if (!frame) {
    return null;
  }
  const t = hiResTrim(piece, k);
  frame.setTrim(RENDER_CELL, RENDER_CELL, t.x, t.y, Math.max(t.w, 1 / k), Math.max(t.h, 1 / k));
  return frame;
}

/** 텍스처를 고해상도로: 그릴 때 k 로 나누고, 부드럽게 늘리기 (게임은 도트라 기본이 NEAREST) */
export function setHiRes(tex: Phaser.Textures.Texture, k: number): void {
  for (const source of tex.source) {
    source.resolution = k;
  }
  tex.setFilter(Phaser.Textures.FilterMode.LINEAR);
}

/** 검사 환경(가짜 화면 · 가짜 로더)에서는 렌더 그림을 안 써요 (placeholder-art.ts 의 canDraw 와 같은 기준) */
function canLoad(): boolean {
  return (
    typeof globalScene?.textures?.createCanvas === "function"
    && typeof globalScene?.load?.image === "function"
    && typeof globalScene?.anims?.create === "function"
  );
}

const pending = new Set<string>();
const lastUsed = new Map<string, number>();
let useClock = 0;

function touch(key: string): void {
  lastUsed.set(key, ++useClock);
}

/** 지금 파티 · 상대 파티가 쓰는 묶음 (지우면 안 돼요) */
function keysInUse(): Set<string> {
  const keys = new Set<string>();
  try {
    for (const [party, view] of [
      [globalScene.getPlayerParty(), "back"],
      [globalScene.getEnemyParty(), "front"],
    ] as const) {
      for (const p of party) {
        const code = bseoRenderCode(p.getSpeciesForm().speciesId, view);
        if (code != null) {
          keys.add(bseoRenderTextureKey(code, view));
          for (const form of bseoRenderForms(code)) {
            keys.add(bseoRenderTextureKey(code, view, form));
          }
        }
      }
    }
  } catch {
    // 전투 밖(타이틀 등)
  }
  return keys;
}

/** 오래 안 쓴 묶음부터 지워요 (파티 · 상대가 쓰는 것은 빼고) */
function evictOld(): void {
  if (lastUsed.size < MAX_LOADED) {
    return;
  }
  const inUse = keysInUse();
  const old = [...lastUsed.entries()].filter(([k]) => !inUse.has(k)).sort((a, b) => a[1] - b[1]);
  for (const [key] of old) {
    if (lastUsed.size < MAX_LOADED) {
      break;
    }
    for (const slot of BSEO_RENDER_SLOTS) {
      globalScene.anims.remove(`${key}_${slot}`);
    }
    if (globalScene.textures.exists(key)) {
      globalScene.textures.remove(key);
    }
    globalScene.cache.json.remove(`${key}_json`);
    lastUsed.delete(key);
  }
}

/** 받은 묶음으로 프레임 · 동작을 만들어요 */
export function buildBseoRenderAnims(code: number, view: BseoRenderView, data: BseoRenderData, form?: string): boolean {
  const key = bseoRenderTextureKey(code, view, form);
  if (!globalScene.textures.exists(key) || !data?.slots) {
    return false;
  }
  const tex = globalScene.textures.get(key);
  const k = data.k || BSEO_RENDER_K;
  setHiRes(tex, k);
  for (const slot of BSEO_RENDER_SLOTS) {
    const pieces = data.slots[slot];
    const animKey = bseoRenderAnimKey(code, view, slot, form);
    if (!pieces?.length || globalScene.anims.exists(animKey)) {
      continue;
    }
    const frames: Phaser.Types.Animations.AnimationFrame[] = [];
    pieces.forEach((piece, i) => {
      const name = `${slot}_${i}`;
      if (tex.has(name) || addHiResFrame(tex, name, piece, k)) {
        frames.push({ key, frame: name });
      }
    });
    globalScene.anims.create({ key: animKey, frames, frameRate: FRAME_RATE, repeat: slot === "idle" ? -1 : 0 });
  }
  touch(key);
  return globalScene.anims.exists(bseoRenderAnimKey(code, view, "idle", form));
}

/** 전투 자리 동작 묶음을 받아요 (다른 무기 모습도 같이. 받는 중 · 받았으면 아무것도 안 해요). 로더는 부른 쪽이 시작해요 */
export function loadBseoRender(speciesId: SpeciesId, view: BseoRenderView): void {
  const code = bseoRenderCode(speciesId, view);
  if (code == null || !canLoad()) {
    return;
  }
  for (const form of [undefined, ...bseoRenderForms(code)]) {
    loadOne(code, view, form);
  }
}

function loadOne(code: number, view: BseoRenderView, form: string | undefined): void {
  const key = bseoRenderTextureKey(code, view, form);
  const jsonKey = `${key}_json`;
  if (globalScene.anims.exists(bseoRenderAnimKey(code, view, "idle", form))) {
    touch(key);
    return;
  }
  if (pending.has(key)) {
    return;
  }
  const build = () => {
    const data = globalScene.cache.json.get(jsonKey) as BseoRenderData | undefined;
    if (globalScene.textures.exists(key) && data) {
      pending.delete(key);
      buildBseoRenderAnims(code, view, data, form);
    }
  };
  if (globalScene.textures.exists(key) && globalScene.cache.json.exists(jsonKey)) {
    build();
    return;
  }
  evictOld();
  pending.add(key);
  const fail = (file: Phaser.Loader.File) => {
    if (file.key === key || file.key === jsonKey) {
      pending.delete(key);
      globalScene.load.off(Phaser.Loader.Events.FILE_LOAD_ERROR, fail);
    }
  };
  globalScene.load.on(Phaser.Loader.Events.FILE_LOAD_ERROR, fail);
  globalScene.load.once(`filecomplete-image-${key}`, build);
  globalScene.load.once(`filecomplete-json-${jsonKey}`, build);
  if (!globalScene.textures.exists(key)) {
    globalScene.load.image(key, getCachedUrl(bseoRenderFile(code, view, "sheet", form)));
  }
  if (!globalScene.cache.json.exists(jsonKey)) {
    globalScene.load.json(jsonKey, getCachedUrl(bseoRenderFile(code, view, "json", form)));
  }
}

/** 그 모습의 동작 열쇠 (받았으면). 그 모습에 없으면 기본 모습 것 */
function animKeyFor(code: number, view: BseoRenderView, slot: BseoRenderSlot, form: string | undefined): string | null {
  for (const f of form ? [form, undefined] : [undefined]) {
    const key = bseoRenderAnimKey(code, view, slot, f);
    if (globalScene.anims.exists(key)) {
      touch(bseoRenderTextureKey(code, view, f));
      return key;
    }
  }
  return null;
}

/** 서 있기 동작 열쇠 (묶음을 받았으면). actor 를 주면 그 실험체의 지금 무기 모습 것 */
export function bseoRenderIdleKey(speciesId: SpeciesId, back: boolean, actor?: object): string | null {
  const view: BseoRenderView = back ? "back" : "front";
  const code = bseoRenderCode(speciesId, view);
  if (code == null || !canLoad()) {
    return null;
  }
  return animKeyFor(code, view, "idle", actor ? currentForm.get(actor) : undefined);
}

function spritesOf(actor: BseoRenderActor): Phaser.GameObjects.Sprite[] {
  return [actor.getSprite(), actor.getTintSprite()].filter((s): s is Phaser.GameObjects.Sprite => !!s?.anims);
}

/**
 * 동작 한 번 (스킬 Q W E R · 기본 공격) 뒤 서 있기로. 그 자리 그림이 없으면 기본 공격,
 * 그것도 없으면 아무것도 안 해요. 했으면 true
 */
export function playBseoRenderAction(actor: BseoRenderActor, speciesId: SpeciesId, slot: BseoRenderSlot): boolean {
  const back = actor.isPlayer();
  if (!bseoRenderIdleKey(speciesId, back)) {
    return false;
  }
  const view: BseoRenderView = back ? "back" : "front";
  const code = bseoRenderCode(speciesId, view)!;
  const form = currentForm.get(actor);
  const key = animKeyFor(code, view, slot, form) ?? animKeyFor(code, view, "attack", form);
  if (!key) {
    return false;
  }
  // 스킬에 따라 무기 모습이 바뀌면(블레어) 동작 뒤 서 있기는 바뀐 모습으로
  const next = bseoRenderNextForm(code, form, slot);
  currentForm.set(actor, next);
  const idle = animKeyFor(code, view, "idle", next)!;
  for (const sprite of spritesOf(actor)) {
    // 앞에 이어 두었던 동작을 비우고 → 이 동작 → 서 있기
    sprite.chain();
    sprite.play(key);
    sprite.chain(idle);
  }
  return true;
}

/** 기술을 쓸 때: 그 실험체의 Q W E R 이면 그 동작, 다른 기술(스킬 기록 등)은 기본 공격 */
export function playBseoRenderMove(actor: BseoRenderActor, speciesId: SpeciesId, moveId: MoveId): boolean {
  const key = bseoSkillVoiceKey(speciesId, moveId);
  const slot: BseoRenderSlot = key === "q" || key === "w" || key === "e" || key === "r" ? key : "attack";
  return playBseoRenderAction(actor, speciesId, slot);
}

/** 쓰러짐 동작 (마지막 장에서 멈춰요). 끝나면 done. 그림이 없으면 false (done 은 안 불러요) */
export function playBseoRenderDeath(actor: BseoRenderActor, speciesId: SpeciesId, done: () => void): boolean {
  const back = actor.isPlayer();
  const view: BseoRenderView = back ? "back" : "front";
  const code = bseoRenderCode(speciesId, view);
  if (code == null || !bseoRenderIdleKey(speciesId, back)) {
    return false;
  }
  const key = animKeyFor(code, view, "death", currentForm.get(actor));
  if (!key) {
    return false;
  }
  const sprites = spritesOf(actor);
  if (sprites.length === 0) {
    return false;
  }
  let called = false;
  const finish = () => {
    if (!called) {
      called = true;
      done();
    }
  };
  for (const sprite of sprites) {
    // 이어 둔 서 있기를 지워야 쓰러진 뒤 다시 일어나지 않아요
    sprite.chain();
    sprite.play(key);
  }
  sprites[0].once(`animationcomplete-${key}`, finish);
  globalScene.time.delayedCall(DEATH_WAIT_MS, finish);
  return true;
}
