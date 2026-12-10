/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 원거리 실험체의 투사체 (12-10 SG "3D 모델에 보면 총알이나 각 스킬 사용 시 나가는 게 있을 텐데 (총알, 화살 등)
 * 그것도 확인해서 각 실험체별로 적용해").
 *
 * 게임 파일에서 확인한 것 (scripts/er-render/pick-1210.ps1 1단계, names.tsv):
 *  - 모델이 있는 투사체: 화살(FX_Projectile_Arrow_01) · 석궁 볼트(FX_Projectile_CrossBow_01) · 리오 화살 · 비앙카 피 구슬 ·
 *    칼라 R · 유민 · 레니 · 가넷 R · 코렐라인 · 에키온 · 이렘 공, 던지는 무기(표창 · 카드 · 독침 · 차크람 · 수류탄 · 쇠공 · 유리병)
 *  - 총알 · 아르카나 구슬 · 대부분의 스킬 투사체는 모델이 아니라 이펙트(입자)예요 → 빛 줄기 · 빛 구슬로 그려요
 * 그림은 처음 쓸 때 캔버스로 만들고(무기 종류마다 모양 · 색), 기본 공격과 공격 스킬(Q W E R)에 써요.
 * 12-10 SG "3D 모델 그림으로": 게임 파일에서 꺼내 렌더한 던지는 무기(표창 · 카드 · 독침 · 차크람 · 유리병 · 수류탄 · 쇠공 · 이렘 공,
 * assets/er/render/props, scripts/er-render/render_prop.py)가 있으면 그 그림 (처음 한 번은 받는 동안 캔버스 그림)
 * 근접 무기(검 · 도끼 · 글러브 …)는 없어요.
 */

import { BSEO } from "#app/bseorogue";
import { globalScene } from "#app/global-scene";
import { bseoCharacter, erCodeOfSpecies } from "#data/bseorogue/roster";
import type { Pokemon } from "#field/pokemon";
import { getCachedUrl } from "#utils/fetch-utils";
import Phaser from "phaser";

export type BseoProjectileKind =
  | "bullet"
  | "burst"
  | "snipe"
  | "arrow"
  | "bolt"
  | "star"
  | "card"
  | "dart"
  | "chakram"
  | "ball"
  | "grenade"
  | "bottle"
  | "orb"
  | "wave"
  | "flash";

export interface BseoProjectileSpec {
  readonly kind: BseoProjectileKind;
  /** 빛 · 그림 색 (0xRRGGBB) */
  readonly color: number;
  /** 3D 렌더 그림 (assets/er/render/props/<이름>.webp, 가로가 긴 쪽) */
  readonly prop?: string;
}

/** 무기 종류 → 투사체 (실험체 시트의 무기 칸) */
const BY_WEAPON: ReadonlyMap<string, BseoProjectileSpec> = new Map([
  ["권총", { kind: "bullet", color: 0xffe08a }],
  ["돌격 소총", { kind: "burst", color: 0xffd36a }],
  ["저격총", { kind: "snipe", color: 0xfff2c0 }],
  ["활", { kind: "arrow", color: 0xd8b27a }],
  ["석궁", { kind: "bolt", color: 0xb8c4d0 }],
  ["암기", { kind: "star", color: 0xc8d0dc, prop: "Weapon_Shuriken_ThrowinStar_01" }],
  ["투척", { kind: "ball", color: 0x6a6f78, prop: "Weapon_Throw_Ironball_01" }],
  ["아르카나", { kind: "orb", color: 0xb48cff }],
  ["카메라", { kind: "flash", color: 0xffffff }],
  ["기타", { kind: "wave", color: 0xff9ad0 }],
  ["VF의수", { kind: "orb", color: 0x7dffb0 }],
]);

/** 실험체마다 다른 것 (ER 번호) — 게임 속 무기 · 스킬 모습 */
const BY_CODE: Readonly<Record<number, BseoProjectileSpec>> = {
  // 암기: 혜진 부적 · 엠마 카드 · 클로에 · 타지아 독침 · 츠바메 · 헨리 표창
  12: { kind: "card", color: 0xffe27a },
  19: { kind: "card", color: 0xffffff, prop: "Weapon_Shuriken_PlayingCards_01" },
  40: { kind: "dart", color: 0xe7c6ff, prop: "Weapon_Shuriken_VenomDart_01" },
  60: { kind: "dart", color: 0x9fe0b0, prop: "Weapon_Shuriken_VenomDart_02" },
  // 투척: 자히르 차크람 · 아드리아나 화염병 · 셀린 수류탄 · 윌리엄 야구공 · 이렘 공
  5: { kind: "chakram", color: 0xffc86b, prop: "Weapon_Shuriken_Chakram_01" },
  17: { kind: "bottle", color: 0xff7a3a, prop: "Weapon_Throw_GlassBottle_01" },
  43: { kind: "grenade", color: 0x8aa06a, prop: "Weapon_Throw_Grenade_01" },
  32: { kind: "ball", color: 0xf4f4f4 },
  61: { kind: "ball", color: 0xff9ac2, prop: "Projectile_FX_BI_Irem_Skill01_BoundBall_1" },
  // 아르카나: 요한 빛 · 비앙카 피 · 아디나 별 · 유민 · 샬럿
  41: { kind: "orb", color: 0xfff1a8 },
  42: { kind: "orb", color: 0xff4a5a },
  52: { kind: "orb", color: 0x9fd8ff },
  77: { kind: "orb", color: 0x7ef0ff },
  73: { kind: "orb", color: 0xffb8e0 },
};

/** 그 실험체(종)의 투사체. 근접 무기 · 보스 · 동물이면 null */
export function bseoProjectileSpec(speciesId: number): BseoProjectileSpec | null {
  const code = erCodeOfSpecies(speciesId);
  if (code == null) {
    return null;
  }
  return BY_CODE[code] ?? BY_WEAPON.get(bseoCharacter(code)?.weapon ?? "") ?? null;
}

function hex(color: number, alpha = 1): string {
  return `rgba(${(color >> 16) & 255},${(color >> 8) & 255},${color & 255},${alpha})`;
}

/** 모양 그림 (오른쪽 = 날아가는 쪽). 가로 · 세로 (칸) 와 더하기 섞기 여부 */
const SHAPE: Readonly<Record<BseoProjectileKind, { w: number; h: number; add: boolean }>> = {
  bullet: { w: 22, h: 3, add: true },
  burst: { w: 18, h: 3, add: true },
  snipe: { w: 44, h: 4, add: true },
  arrow: { w: 20, h: 4, add: false },
  bolt: { w: 14, h: 4, add: false },
  star: { w: 7, h: 7, add: false },
  card: { w: 6, h: 8, add: false },
  dart: { w: 10, h: 3, add: false },
  chakram: { w: 10, h: 10, add: false },
  ball: { w: 6, h: 6, add: false },
  grenade: { w: 6, h: 7, add: false },
  bottle: { w: 5, h: 9, add: false },
  orb: { w: 10, h: 10, add: true },
  wave: { w: 12, h: 16, add: true },
  flash: { w: 16, h: 16, add: true },
};

/** 그림 픽셀 = 칸 × 8 (전투 화면 칸 1 = 6px 라 선명하게) */
const RES = 8;

function textureKey(spec: BseoProjectileSpec): string | null {
  const key = `bseo_proj_${spec.kind}_${spec.color.toString(16)}`;
  const textures = globalScene?.textures;
  if (!textures?.createCanvas) {
    return null;
  }
  if (textures.exists(key)) {
    return key;
  }
  const { w, h } = SHAPE[spec.kind];
  const W = w * RES;
  const H = h * RES;
  const tex = textures.createCanvas(key, W, H);
  if (!tex) {
    return null;
  }
  try {
    draw(tex.getContext(), spec, W, H);
    tex.refresh();
  } catch {
    // 검사 환경(가짜 캔버스)
  }
  return key;
}

function draw(ctx: CanvasRenderingContext2D, spec: BseoProjectileSpec, W: number, H: number): void {
  const c = spec.color;
  const outline = "rgba(20,20,28,0.9)";
  switch (spec.kind) {
    case "bullet":
    case "burst":
    case "snipe": {
      // 빛 줄기: 꼬리는 옅게, 머리는 하얗게
      const g = ctx.createLinearGradient(0, 0, W, 0);
      g.addColorStop(0, hex(c, 0));
      g.addColorStop(0.7, hex(c, 0.75));
      g.addColorStop(1, "rgba(255,255,255,1)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.ellipse(W / 2, H / 2, W / 2, H / 2, 0, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case "arrow":
    case "bolt": {
      const shaftH = H * 0.22;
      ctx.fillStyle = outline;
      ctx.fillRect(W * 0.08, H / 2 - shaftH / 2 - 2, W * 0.8, shaftH + 4);
      ctx.fillStyle = spec.kind === "arrow" ? "#c89a5c" : "#5c5f66";
      ctx.fillRect(W * 0.08, H / 2 - shaftH / 2, W * 0.8, shaftH);
      // 촉
      ctx.fillStyle = "#d9dde4";
      ctx.strokeStyle = outline;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(W, H / 2);
      ctx.lineTo(W * 0.82, H * 0.08);
      ctx.lineTo(W * 0.82, H * 0.92);
      ctx.closePath();
      ctx.stroke();
      ctx.fill();
      // 깃
      ctx.fillStyle = spec.kind === "arrow" ? "#e8e2d4" : hex(c);
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(W * 0.24, H / 2);
      ctx.lineTo(0, H);
      ctx.lineTo(W * 0.1, H / 2);
      ctx.closePath();
      ctx.stroke();
      ctx.fill();
      break;
    }
    case "star":
    case "chakram": {
      ctx.translate(W / 2, H / 2);
      ctx.fillStyle = hex(c);
      ctx.strokeStyle = outline;
      ctx.lineWidth = 4;
      ctx.beginPath();
      const n = spec.kind === "star" ? 4 : 8;
      for (let i = 0; i < n * 2; i++) {
        const r = i % 2 === 0 ? W / 2 - 2 : W * (spec.kind === "star" ? 0.16 : 0.34);
        const a = (Math.PI * i) / n;
        ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r);
      }
      ctx.closePath();
      ctx.stroke();
      ctx.fill();
      ctx.fillStyle = outline;
      ctx.beginPath();
      ctx.arc(0, 0, W * (spec.kind === "star" ? 0.08 : 0.18), 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case "card": {
      ctx.fillStyle = hex(c);
      ctx.strokeStyle = outline;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.roundRect(2, 2, W - 4, H - 4, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = spec.color === 0xffffff ? "#d23c4a" : "#b8401e";
      ctx.font = `bold ${Math.round(H * 0.5)}px sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(spec.color === 0xffffff ? "♥" : "符", W / 2, H / 2);
      break;
    }
    case "dart": {
      ctx.fillStyle = outline;
      ctx.fillRect(0, H / 2 - 4, W * 0.8, 8);
      ctx.fillStyle = "#d9dde4";
      ctx.beginPath();
      ctx.moveTo(W, H / 2);
      ctx.lineTo(W * 0.6, 2);
      ctx.lineTo(W * 0.6, H - 2);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = hex(c);
      ctx.fillRect(0, H / 2 - 2, W * 0.35, 4);
      break;
    }
    case "ball":
    case "grenade":
    case "bottle": {
      ctx.fillStyle = hex(c);
      ctx.strokeStyle = outline;
      ctx.lineWidth = 4;
      ctx.beginPath();
      if (spec.kind === "bottle") {
        ctx.roundRect(W * 0.12, H * 0.32, W * 0.76, H * 0.64, 8);
        ctx.rect(W * 0.36, H * 0.04, W * 0.28, H * 0.3);
      } else {
        ctx.ellipse(
          W / 2,
          H / 2 + (spec.kind === "grenade" ? 3 : 0),
          W / 2 - 3,
          (spec.kind === "grenade" ? H * 0.42 : H / 2) - 3,
          0,
          0,
          Math.PI * 2,
        );
      }
      ctx.fill();
      ctx.stroke();
      // 빛 받은 쪽
      ctx.fillStyle = "rgba(255,255,255,0.45)";
      ctx.beginPath();
      ctx.arc(W * 0.36, H * 0.4, W * 0.12, 0, Math.PI * 2);
      ctx.fill();
      if (spec.kind === "bottle") {
        ctx.fillStyle = "#ffcf5a";
        ctx.beginPath();
        ctx.ellipse(W / 2, H * 0.04, W * 0.2, H * 0.08, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }
    case "orb":
    case "flash": {
      const g = ctx.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, W / 2);
      g.addColorStop(0, "rgba(255,255,255,1)");
      g.addColorStop(0.35, hex(c, 0.9));
      g.addColorStop(1, hex(c, 0));
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);
      break;
    }
    case "wave": {
      ctx.strokeStyle = hex(c, 0.95);
      ctx.lineWidth = 6;
      for (const r of [0.35, 0.65, 0.95]) {
        ctx.beginPath();
        ctx.arc(0, H / 2, W * r, -Math.PI / 3, Math.PI / 3);
        ctx.stroke();
      }
      break;
    }
  }
}

/** 3D 렌더 그림 열쇠 (받았으면). 아직이면 받기 시작하고 null — 이번엔 캔버스 그림 */
export function bseoPropKey(spec: BseoProjectileSpec): string | null {
  if (!spec.prop || !globalScene?.textures || typeof globalScene.load?.image !== "function") {
    return null;
  }
  const key = `bseo_prop_${spec.prop}`;
  if (globalScene.textures.exists(key)) {
    return key;
  }
  globalScene.load.image(key, getCachedUrl(`er/render/props/${spec.prop}.webp`));
  if (!globalScene.load.isLoading()) {
    globalScene.load.start();
  }
  return null;
}

/** 몸 가운데(가슴 높이) 화면 자리 (전투 칸) */
function chest(p: Pokemon): { x: number; y: number } {
  const h = (p.isPlayer() ? 95 : 70) * p.scaleY;
  return { x: p.x + (p.isPlayer() ? 6 : -4) * p.scaleX, y: p.y - h * 0.52 };
}

/** 맞은 자리 작은 빛 */
function impact(x: number, y: number, spec: BseoProjectileSpec, near: number): void {
  const key = textureKey({ kind: "flash", color: spec.color });
  if (!key) {
    return;
  }
  const img = globalScene.add
    .image(x, y, key)
    .setBlendMode(Phaser.BlendModes.ADD)
    .setScale((0.2 * near) / RES);
  globalScene.field.add(img);
  globalScene.tweens.add({
    targets: img,
    scale: (0.9 * near) / RES,
    alpha: 0,
    duration: 220,
    ease: "Quad.easeOut",
    onComplete: () => img.destroy(),
  });
}

/**
 * 기술을 쓸 때 투사체 하나(돌격 소총은 세 발) — 사용자 손 높이에서 대상 가슴으로. 공격 동작이 휘두르기 시작할 즈음 나가요.
 * 근접 · 보스 · 동물 · 자기 자신에게 쓰는 기술이면 아무것도 안 해요
 */
export function playBseoProjectile(user: Pokemon, target: Pokemon | undefined): void {
  if (!BSEO.projectiles || !target || target === user || !globalScene?.tweens || !globalScene.add?.image) {
    return;
  }
  const spec = bseoProjectileSpec(user.getSpeciesForm().speciesId);
  if (!spec) {
    return;
  }
  const prop = bseoPropKey(spec);
  const key = prop ?? textureKey(spec);
  if (!key) {
    return;
  }
  const shape = SHAPE[spec.kind];
  // 그림 1픽셀 = 칸 몇 (캔버스는 칸 × RES, 3D 그림은 가로가 그 모양 폭 칸이 되게)
  const unit = prop ? shape.w / Math.max(1, globalScene.textures.get(prop).getSourceImage().width) : 1 / RES;
  const from = chest(user);
  const to = chest(target);
  const shots = spec.kind === "burst" ? 3 : 1;
  const thrown = ["star", "card", "dart", "chakram", "ball", "grenade", "bottle"].includes(spec.kind);
  const lobbed = ["ball", "grenade", "bottle"].includes(spec.kind);
  const fast = ["bullet", "burst", "snipe"].includes(spec.kind);
  const duration = spec.kind === "snipe" ? 90 : fast ? 120 : lobbed ? 420 : thrown ? 300 : 260;
  const angle = Math.atan2(to.y - from.y, to.x - from.x);
  // 가까운 쪽(내 쪽)은 크게, 먼 쪽은 작게
  const nearFrom = user.isPlayer() ? 1.15 : 0.8;
  const nearTo = target.isPlayer() ? 1.15 : 0.8;
  for (let i = 0; i < shots; i++) {
    globalScene.time.delayedCall(230 + i * 90, () => {
      const img = globalScene.add.image(from.x, from.y, key).setRotation(angle);
      if (shape.add && !prop) {
        img.setBlendMode(Phaser.BlendModes.ADD);
      }
      img.setScale(nearFrom * unit);
      globalScene.field.add(img);
      const state = { t: 0 };
      globalScene.tweens.add({
        targets: state,
        t: 1,
        duration,
        ease: lobbed ? "Linear" : "Quad.easeIn",
        onUpdate: () => {
          const t = state.t;
          const arc = lobbed ? -Math.sin(Math.PI * t) * 26 : thrown ? -Math.sin(Math.PI * t) * 6 : 0;
          img.setPosition(from.x + (to.x - from.x) * t, from.y + (to.y - from.y) * t + arc);
          img.setScale((nearFrom + (nearTo - nearFrom) * t) * unit);
          if (thrown && spec.kind !== "dart") {
            img.setRotation(t * Math.PI * (lobbed ? 4 : 8));
          }
          if (spec.kind === "wave") {
            img.setAlpha(1 - t * 0.6);
          }
        },
        onComplete: () => {
          img.destroy();
          impact(to.x, to.y, spec, nearTo);
        },
      });
    });
  }
}
