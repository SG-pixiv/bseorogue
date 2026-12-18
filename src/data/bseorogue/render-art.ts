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
import { BSEO } from "#app/bseorogue";
import { globalScene } from "#app/global-scene";
import { settings } from "#app/global-settings-manager";
import { BSEO_RENDER, BSEO_RENDER_FORMS, BSEO_RENDER_K } from "#data/bseorogue/render-manifest";
import { BSEO_RENDER_HD, BSEO_RENDER_HD_FORMS } from "#data/bseorogue/render-manifest-hd";
import { BSEO_RENDER_FORM_SIZE, BSEO_RENDER_SIZE } from "#data/bseorogue/render-size";
import { bseoNonPlayableMoves, erCodeOfSpecies } from "#data/bseorogue/roster";
import { BSEO_VIS_SHADOW_ALPHA, bseoVisibilityOn } from "#data/bseorogue/visibility";
import { bseoSkillVoiceKey } from "#data/bseorogue/voice";
import {
  BSEO_FORM_RULES,
  bseoBaseForm,
  bseoFormNames,
  bseoSkinStage,
  bseoWeaponForm,
} from "#data/bseorogue/weapon-forms";
import type { MoveId } from "#enums/move-id";
import { SpeciesId } from "#enums/species-id";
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
/** 선명한 그림(화질 높음)일 때: 한 장이 4배(40~80MB)라 적게 */
const MAX_LOADED_HD = 6;

/**
 * 설정 '그림 화질'(12-10 SG "설정에 화질 높이는 거 낮추는 거"): 높음이면 선명한 그림(assets/er/render/char-hd, 1칸 6픽셀).
 * 처음엔 모두 보통 (SG 21:10 "처음에 모두 보통으로, 휴대폰은 생각하지 말고 — 지원 안 해도 돼"). 예전 값(auto 등)도 보통
 */
export function bseoRenderHighQuality(): boolean {
  return settings.display.renderQuality === "high";
}

/** 이 그림을 선명한 것으로 받을지 (화질 높음이고 선명한 그림이 있을 때) */
export function bseoRenderUseHd(code: number, view: BseoRenderView, form?: string): boolean {
  if (!BSEO_RENDER_HD[code]?.[view] || (form && !BSEO_RENDER_HD_FORMS[code]?.includes(form))) {
    return false;
  }
  return bseoRenderHighQuality();
}
/** 쓰러짐 동작이 끝나기를 기다리는 가장 긴 시간 */
const DEATH_WAIT_MS = 2500;

/**
 * 스킬에 따라 무기 모습이 바뀌는 실험체의 규칙 · 효과는 weapon-forms.ts (12-04 SG 엑셀 '무기 모습 효과')
 * 리오 31 · 알렉스 27 · 블레어 84 · 헤이즈 58 · 히스이 78 · 나딘 6(두 번째 진화 = 활)
 */

/**
 * 실험체가 아닌 렌더 (12-04 보스 · 야생동물, scripts/er-render/extras.tsv): 종 → 9xx 번호.
 * 기술 순서대로 Q W E R 동작 (보스 · 동물 기술 표 roster.ts), 그 밖은 기본 공격
 */
export const BSEO_EXTRA_RENDER: Readonly<Partial<Record<SpeciesId, number>>> = {
  [SpeciesId.BSEO_ALPHA]: 901,
  [SpeciesId.BSEO_OMEGA]: 902,
  [SpeciesId.BSEO_GAMMA]: 903,
  [SpeciesId.BSEO_WICKELINE]: 904,
  [SpeciesId.BSEO_LUMI]: 905,
  [SpeciesId.BSEO_CHICKEN]: 911,
  [SpeciesId.BSEO_BAT]: 912,
  [SpeciesId.BSEO_BOAR]: 913,
  [SpeciesId.BSEO_WILD_DOG]: 914,
  [SpeciesId.BSEO_WOLF]: 915,
  [SpeciesId.BSEO_BEAR]: 916,
};

/**
 * 스킬로 따로 나오는 물체 (12-04 SG "코렐라인은 w가 아마 따로 렌더될꺼야 거울 생성 버프기라"):
 * ER 번호 → 물체 렌더 번호 · 나오는 스킬 자리 · 실험체 옆 자리(칸, 상대 쪽으로).
 * 물체는 나타나기(w) → 떠 있기(idle), 그 실험체가 다시 기술을 쓰면 같이 공격(attack). 교체 · 쓰러짐 · 전투 끝에 사라져요
 */
export const BSEO_RENDER_PROPS: Readonly<
  Record<number, { code: number; slot: BseoRenderSlot; dx: number; dy: number }>
> = {
  87: { code: 921, slot: "w", dx: 44, dy: -8 },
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

/**
 * 스킨 진화 그림 번호 = 진화 단계(1 · 2) × 이 수 + ER 번호 (pack_render.py SKIN_CODE_STEP, 12-10 skins-1210).
 * 9xx 는 보스 · 야생동물 (BSEO_EXTRA_RENDER)
 */
export const BSEO_SKIN_RENDER_STEP = 1000;

/** 그림 번호 → 규칙 · 소품을 찾을 ER 번호 (스킨 진화 그림이면 그 실험체 번호) */
export function bseoRenderBaseCode(code: number): number {
  return code >= BSEO_SKIN_RENDER_STEP ? code % BSEO_SKIN_RENDER_STEP : code;
}

/**
 * 전투 그림 크기 배율 (12-11 SG "작은 캐릭터는 작게 큰 캐릭터는 크게", render-size.ts). 스킨 그림은 기본 실험체 것,
 * 보스 · 야생동물 · 소품은 1 (키 배율은 렌더 묶을 때 extras.tsv 로 이미 맞춰요). 발 기준점은 그대로라 발 자리는 안 바뀌어요.
 * 12-17: 잰 스킨 · 변신 모습(마를렌 · 이안 악령)은 몸 크기를 기본 그림과 맞추는 배율을 더 곱해요 (BSEO_RENDER_FORM_SIZE)
 */
export function bseoRenderSize(code: number, form?: string): number {
  const extra = BSEO_RENDER_FORM_SIZE[form ? `${code}_${form}` : `${code}`] ?? 1;
  return (BSEO_RENDER_SIZE[bseoRenderBaseCode(code)] ?? 1) * extra;
}

/**
 * 렌더 그림 번호 (없으면 null). 스킨 진화 단계(종 번호 끝)의 스킨 그림이 있으면 그것, 없으면 기본 스킨 그림
 * (SG 12-04 엑셀: 레벨 진화 = 스킨이 바뀌어요)
 */
export function bseoRenderCode(speciesId: SpeciesId, view: BseoRenderView): number | null {
  const er = erCodeOfSpecies(speciesId);
  if (er != null) {
    const stage = bseoSkinStage(speciesId);
    const skin = stage > 0 ? stage * BSEO_SKIN_RENDER_STEP + er : null;
    if (skin != null && BSEO_RENDER[skin]?.[view]) {
      return skin;
    }
  }
  const code = er ?? BSEO_EXTRA_RENDER[speciesId] ?? null;
  return code != null && BSEO_RENDER[code]?.[view] ? code : null;
}

/** 렌더 그림 파일 (form: 다른 무기 모습, 서 있기 첫 장은 기본 모습만) */
export function bseoRenderFile(
  code: number,
  view: BseoRenderView,
  kind: "sheet" | "json" | "still",
  form?: string,
  hd = false,
): string {
  const base = `er/render/${hd ? "char-hd" : "char"}/${code}_${view}${form && kind !== "still" ? `_${form}` : ""}`;
  const ends = { sheet: ".webp", json: ".json", still: "_still.webp" } as const;
  return base + ends[kind];
}

/** 묶음 텍스처 열쇠 (선명한 그림은 끝에 _hd — 화질을 바꿔도 받아 둔 보통 그림과 안 섞여요) */
export function bseoRenderTextureKey(code: number, view: BseoRenderView, form?: string, hd = false): string {
  return `bseo_render_${code}_${view}${form ? `_${form}` : ""}${hd ? "_hd" : ""}`;
}

export function bseoRenderAnimKey(
  code: number,
  view: BseoRenderView,
  slot: BseoRenderSlot,
  form?: string,
  hd = false,
): string {
  return `${bseoRenderTextureKey(code, view, form, hd)}_${slot}`;
}

/** 이 실험체의 다른 무기 모습 중 그림이 있는 것 (모습 규칙이 있는 실험체만, 없으면 []) */
export function bseoRenderForms(code: number): readonly string[] {
  const rendered = BSEO_RENDER_FORMS[code] ?? [];
  return bseoFormNames(bseoRenderBaseCode(code)).filter(f => rendered.includes(f));
}

/** 스킬 자리를 쓴 뒤의 모습 (규칙이 없으면 그대로). 그림은 모습이 없으면 기본 모습 것 */
export function bseoRenderNextForm(code: number, form: string | undefined, slot: BseoRenderSlot): string | undefined {
  const rule = BSEO_FORM_RULES[bseoRenderBaseCode(code)];
  return rule ? rule.next(form, slot) : form;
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
          // 화질을 바꾼 뒤에도 지금 보이는 묶음은 남겨요 (보통 · 선명 둘 다)
          for (const hd of [false, true]) {
            keys.add(bseoRenderTextureKey(code, view, undefined, hd));
            for (const form of bseoRenderForms(code)) {
              keys.add(bseoRenderTextureKey(code, view, form, hd));
            }
            const prop = BSEO_RENDER_PROPS[bseoRenderBaseCode(code)];
            if (prop) {
              keys.add(bseoRenderTextureKey(prop.code, view, undefined, hd));
            }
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
  const max = bseoRenderHighQuality() ? MAX_LOADED_HD : MAX_LOADED;
  if (lastUsed.size < max) {
    return;
  }
  const inUse = keysInUse();
  const old = [...lastUsed.entries()].filter(([k]) => !inUse.has(k)).sort((a, b) => a[1] - b[1]);
  for (const [key] of old) {
    if (lastUsed.size < max) {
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
export function buildBseoRenderAnims(
  code: number,
  view: BseoRenderView,
  data: BseoRenderData,
  form?: string,
  hd = false,
): boolean {
  const key = bseoRenderTextureKey(code, view, form, hd);
  if (!globalScene.textures.exists(key) || !data?.slots) {
    return false;
  }
  const tex = globalScene.textures.get(key);
  // 크기 배율만큼 칸 1 당 픽셀을 줄이면(키우면) 그만큼 크게(작게) 보여요
  const k = (data.k || BSEO_RENDER_K) / bseoRenderSize(code, form);
  setHiRes(tex, k);
  for (const slot of BSEO_RENDER_SLOTS) {
    const pieces = data.slots[slot];
    const animKey = bseoRenderAnimKey(code, view, slot, form, hd);
    if (!pieces?.length || globalScene.anims.exists(animKey)) {
      continue;
    }
    const frames: Phaser.Types.Animations.AnimationFrame[] = [];
    // 서 있기는 첫 장만 (BSEO.stillIdle — 고개 돌리기 · 숨쉬기 동작이 두리번 · 떨림처럼 보였어요)
    const use = slot === "idle" && BSEO.stillIdle ? pieces.slice(0, 1) : pieces;
    use.forEach((piece, i) => {
      const name = `${slot}_${i}`;
      if (tex.has(name) || addHiResFrame(tex, name, piece, k)) {
        frames.push({ key, frame: name });
      }
    });
    globalScene.anims.create({ key: animKey, frames, frameRate: FRAME_RATE, repeat: slot === "idle" ? -1 : 0 });
  }
  touch(key);
  return globalScene.anims.exists(bseoRenderAnimKey(code, view, "idle", form, hd));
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
  const prop = BSEO_RENDER_PROPS[bseoRenderBaseCode(code)];
  if (prop && BSEO_RENDER[prop.code]?.[view]) {
    loadOne(prop.code, view, undefined);
  }
}

function loadOne(code: number, view: BseoRenderView, form: string | undefined): void {
  const hd = bseoRenderUseHd(code, view, form);
  const key = bseoRenderTextureKey(code, view, form, hd);
  const jsonKey = `${key}_json`;
  if (globalScene.anims.exists(bseoRenderAnimKey(code, view, "idle", form, hd))) {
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
      buildBseoRenderAnims(code, view, data, form, hd);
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
    globalScene.load.image(key, getCachedUrl(bseoRenderFile(code, view, "sheet", form, hd)));
  }
  if (!globalScene.cache.json.exists(jsonKey)) {
    globalScene.load.json(jsonKey, getCachedUrl(bseoRenderFile(code, view, "json", form, hd)));
  }
}

/** 그 모습의 동작 열쇠 (받았으면). 그 모습에 없으면 기본 모습 것 */
function animKeyFor(code: number, view: BseoRenderView, slot: BseoRenderSlot, form: string | undefined): string | null {
  for (const f of form ? [form, undefined] : [undefined]) {
    // 지금 화질 것 먼저, 아직 못 받았으면 받아 둔 다른 화질 것
    const want = bseoRenderUseHd(code, view, f);
    for (const hd of [want, !want]) {
      const key = bseoRenderAnimKey(code, view, slot, f, hd);
      if (globalScene.anims.exists(key)) {
        touch(bseoRenderTextureKey(code, view, f, hd));
        return key;
      }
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
  return animKeyFor(code, view, "idle", actor ? bseoWeaponForm(actor, speciesId) : bseoBaseForm(speciesId));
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
  const form = bseoWeaponForm(actor, speciesId);
  const key = animKeyFor(code, view, slot, form) ?? animKeyFor(code, view, "attack", form);
  if (!key) {
    return false;
  }
  // 스킬에 따라 무기 모습이 바뀌면(블레어) 동작 뒤 서 있기는 바뀐 모습으로. 모습을 실제로 바꾸는 건
  // 기술이 다 끝난 뒤(move-end-phase.ts → weapon-forms.ts) — 이번 기술의 위력은 바뀌기 전 모습으로 재요
  const next = bseoRenderNextForm(code, form, slot);
  const idle = animKeyFor(code, view, "idle", next)!;
  for (const sprite of spritesOf(actor)) {
    // 앞에 이어 두었던 동작을 비우고 → 이 동작 → 서 있기
    sprite.chain();
    sprite.play(key);
    sprite.chain(idle);
  }
  playBseoRenderProp(actor, code, view, slot);
  return true;
}

/** 실험체 옆에 떠 있는 물체 그림 (코렐라인 거울) */
const propSprites = new WeakMap<object, Phaser.GameObjects.Sprite>();

/** 그 실험체 옆 물체 (있으면) */
export function bseoRenderPropSprite(actor: object): Phaser.GameObjects.Sprite | undefined {
  const sprite = propSprites.get(actor);
  return sprite?.active ? sprite : undefined;
}

/** 스킬을 쓴 뒤: 물체를 부르는 스킬이면 나타나기 → 떠 있기, 이미 있으면 같이 공격 */
function playBseoRenderProp(actor: BseoRenderActor, code: number, view: BseoRenderView, slot: BseoRenderSlot): void {
  const prop = BSEO_RENDER_PROPS[bseoRenderBaseCode(code)];
  if (!prop || slot === "death") {
    return;
  }
  const idle = animKeyFor(prop.code, view, "idle", undefined);
  if (!idle) {
    return;
  }
  let sprite = bseoRenderPropSprite(actor);
  if (!sprite && slot !== prop.slot) {
    return;
  }
  const appear = !sprite;
  if (!sprite) {
    const main = actor.getSprite();
    const container = main.parentContainer;
    if (!container) {
      return;
    }
    // 상대 쪽으로 옆에: 내 실험체(뒷모습)는 오른쪽, 상대(앞모습)는 왼쪽
    const side = actor.isPlayer() ? 1 : -1;
    // 받아 둔 화질의 묶음 (서 있기 동작 열쇠 = 텍스처 열쇠 + "_idle")
    const texKey = idle.slice(0, -"_idle".length);
    sprite = globalScene.add.sprite(main.x + side * prop.dx, main.y + prop.dy, texKey);
    sprite.setOrigin(main.originX, main.originY);
    sprite.setScale(main.scaleX, main.scaleY);
    container.add(sprite);
    propSprites.set(actor, sprite);
  }
  const key = animKeyFor(prop.code, view, appear ? prop.slot : "attack", undefined) ?? idle;
  sprite.chain();
  sprite.play(key);
  sprite.chain(idle);
}

/** 물체를 치워요 (교체 · 쓰러짐 · 전투 끝, pokemon.ts resetSummonData) */
export function removeBseoRenderProp(actor: object): void {
  const sprite = propSprites.get(actor);
  propSprites.delete(actor);
  if (!sprite?.active) {
    return;
  }
  if (globalScene?.tweens) {
    globalScene.tweens.add({ targets: sprite, alpha: 0, duration: 250, onComplete: () => sprite.destroy() });
  } else {
    sprite.destroy();
  }
}

/** 지금 모습의 서 있기로 바로 (루미 경계 모드처럼 모습이 바뀌었을 때) */
export function playBseoRenderIdle(actor: BseoRenderActor, speciesId: SpeciesId): boolean {
  const key = bseoRenderIdleKey(speciesId, actor.isPlayer(), actor);
  if (!key) {
    return false;
  }
  for (const sprite of spritesOf(actor)) {
    sprite.chain();
    sprite.play(key);
  }
  return true;
}

/**
 * 기술을 쓸 때: 그 실험체의 Q W E R 이면 그 동작, 다른 기술(스킬 기록 등)은 기본 공격.
 * 보스 · 야생동물(BSEO_EXTRA_RENDER)은 기술 표 순서대로 Q W E R
 */
export function playBseoRenderMove(actor: BseoRenderActor, speciesId: SpeciesId, moveId: MoveId): boolean {
  const key = bseoSkillVoiceKey(speciesId, moveId);
  let slot: BseoRenderSlot = key === "q" || key === "w" || key === "e" || key === "r" ? key : "attack";
  if (erCodeOfSpecies(speciesId) == null && BSEO_EXTRA_RENDER[speciesId] != null) {
    const index = bseoNonPlayableMoves(speciesId).indexOf(moveId);
    slot = (["q", "w", "e", "r"] as const)[index] ?? "attack";
  }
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
  const key = animKeyFor(code, view, "death", bseoWeaponForm(actor, speciesId));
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
  removeBseoRenderProp(actor);
  sprites[0].once(`animationcomplete-${key}`, finish);
  globalScene.time.delayedCall(DEATH_WAIT_MS, finish);
  return true;
}

/**
 * 발밑 접지 그림자 (12-10 SG "전체적으로 살짝씩 발판에서 떨어져서 떠 있는 느낌 — 확실히 수정").
 * 그림 안에 구운 그림자(pack_render.py with_shadow, 진하기 0.42)는 밤 · 그늘 배경에서 거의 안 보여서, 발 기준점에
 * 진한 타원을 하나 더 깔아요. 실험체(Container)의 getAt(0) 은 그림이라 안에 못 넣고, 같은 부모에서 바로 뒤에 두고
 * 매 장 자리 · 크기 · 투명도를 따라가요 (교체 · 쓰러짐 흐려짐 · 등장 빛에도 같이)
 */
const CONTACT_SHADOW_KEY = "bseo_contact_shadow";
/** 12-18 발판 조명 (설정 '실험체 또렷하게' C): 그림자 아래에 부드러운 빛 타원 (ADD) */
const CONTACT_SPOT_KEY = "bseo_contact_spot";
const contactShadows = new WeakMap<
  object,
  { image: Phaser.GameObjects.Image; spot: Phaser.GameObjects.Image | null; on: boolean }
>();

interface BseoShadowActor extends Phaser.GameObjects.Container {
  isPlayer(): boolean;
  getSprite(): Phaser.GameObjects.Sprite;
}

function contactShadowTexture(): boolean {
  const textures = globalScene?.textures;
  if (!textures) {
    return false;
  }
  if (textures.exists(CONTACT_SHADOW_KEY)) {
    return true;
  }
  const w = 256;
  const h = 64;
  const tex = textures.createCanvas(CONTACT_SHADOW_KEY, w, h);
  if (!tex) {
    return false;
  }
  try {
    const ctx = tex.getContext();
    ctx.save();
    ctx.scale(1, h / w);
    const g = ctx.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    g.addColorStop(0, "rgba(0,0,0,0.62)");
    g.addColorStop(0.45, "rgba(0,0,0,0.42)");
    g.addColorStop(0.8, "rgba(0,0,0,0.12)");
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, w);
    ctx.restore();
    tex.refresh();
  } catch {
    // 검사 환경(가짜 캔버스)
  }
  return true;
}

/** 발판 조명 그림 (가운데 따뜻한 흰빛 → 가장자리 투명) */
function contactSpotTexture(): boolean {
  const textures = globalScene?.textures;
  if (!textures) {
    return false;
  }
  if (textures.exists(CONTACT_SPOT_KEY)) {
    return true;
  }
  const w = 256;
  const tex = textures.createCanvas(CONTACT_SPOT_KEY, w, w / 4);
  if (!tex) {
    return false;
  }
  try {
    const ctx = tex.getContext();
    ctx.save();
    ctx.scale(1, 1 / 4);
    const g = ctx.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    g.addColorStop(0, "rgba(255,244,222,0.42)");
    g.addColorStop(0.4, "rgba(255,240,215,0.26)");
    g.addColorStop(0.75, "rgba(255,236,205,0.08)");
    g.addColorStop(1, "rgba(255,236,205,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, w);
    ctx.restore();
    tex.refresh();
  } catch {
    // 검사 환경(가짜 캔버스)
  }
  return true;
}

/** 3D 렌더 실험체면 발밑 그림자를 켜고(on), 아니면 숨겨요 */
export function syncBseoContactShadow(actor: BseoShadowActor, on: boolean): void {
  const known = contactShadows.get(actor);
  if (known) {
    known.on = on;
    return;
  }
  if (!on || !actor.parentContainer || !contactShadowTexture() || !globalScene.add?.image) {
    return;
  }
  const image = globalScene.add.image(0, 0, CONTACT_SHADOW_KEY).setVisible(false);
  const spot = contactSpotTexture()
    ? globalScene.add.image(0, 0, CONTACT_SPOT_KEY).setVisible(false).setBlendMode(Phaser.BlendModes.ADD)
    : null;
  const entry = { image, spot, on };
  contactShadows.set(actor, entry);
  const follow = () => {
    const parent = actor.parentContainer;
    const sprite = actor.active ? actor.getSprite() : undefined;
    const show = entry.on && !!parent && !!sprite && actor.visible && sprite.visible && actor.alpha > 0.01;
    image.setVisible(show);
    const lit = show && bseoVisibilityOn();
    spot?.setVisible(lit);
    if (!show || !parent || !sprite) {
      return;
    }
    if (image.parentContainer !== parent) {
      image.parentContainer?.remove(image);
      parent.addAt(image, Math.max(0, parent.getIndex(actor)));
    } else if (parent.getIndex(image) !== parent.getIndex(actor) - 1) {
      parent.moveBelow<Phaser.GameObjects.GameObject>(image, actor);
    }
    if (spot && lit) {
      // 조명은 그림자 바로 뒤 (그림자가 빛 위에 진하게)
      if (spot.parentContainer !== parent) {
        spot.parentContainer?.remove(spot);
        parent.addAt(spot, Math.max(0, parent.getIndex(image)));
      } else if (parent.getIndex(spot) !== parent.getIndex(image) - 1) {
        parent.moveBelow<Phaser.GameObjects.GameObject>(spot, image);
      }
    }
    // 발 기준점: 그림 칸 아래에서 3칸 위 (RENDER_FOOT_Y), 그림 칸 크기는 실험체 크기(scale)를 따라요
    const sx = actor.scaleX * sprite.scaleX;
    const width = (actor.isPlayer() ? 34 : 26) * sx;
    image.setPosition(
      actor.x + sprite.x * actor.scaleX,
      actor.y + (sprite.y - (RENDER_CELL - RENDER_FOOT_Y)) * actor.scaleY,
    );
    image.setDisplaySize(width, width * 0.26);
    image.setAlpha(actor.alpha * sprite.alpha * (lit ? BSEO_VIS_SHADOW_ALPHA : 1));
    if (spot && lit) {
      const sw = width * 2.7;
      spot.setPosition(image.x, image.y);
      spot.setDisplaySize(sw, sw * 0.25);
      spot.setAlpha(actor.alpha * sprite.alpha);
    }
  };
  globalScene.events.on("update", follow);
  actor.once("destroy", () => {
    globalScene.events.off("update", follow);
    image.destroy();
    spot?.destroy();
    contactShadows.delete(actor);
  });
  follow();
}
