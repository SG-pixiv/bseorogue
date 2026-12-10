/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 시작 화면을 이터널 리턴 로비처럼 (12-10 SG "시작메인화면을 이터널리턴 메인화면과 비슷하게 수정하재")
 *
 * ER 로비 배치를 따라요 (화면 320 × 180 칸):
 *  - 위: 어두운 띠 — 왼쪽 블서로그 로고 · 판 번호, 오른쪽 생존자 이름
 *  - 가운데: 실험체 한 명이 발판 위에 서 있어요 (3D 렌더 서 있기 동작, 연 실험체 중 무작위)
 *  - 왼쪽: 소식판 (도전할 수 있는 티어 · 클리어 · 한마디)
 *  - 오른쪽 아래: 메뉴 버튼 — 첫 줄(이어하기 · 새 게임)은 금색 '게임 시작' 버튼, 나머지는 어두운 버튼
 * 메뉴의 동작 · 키보드 · 마우스는 원래 타이틀(TitleUiHandler · OptionSelect) 그대로, 그림만 바꿔요.
 */

import { globalScene } from "#app/global-scene";
import { speciesDataRegistry } from "#app/global-species-data-registry";
import { bseoRenderCode, bseoRenderIdleKey, loadBseoRender } from "#data/bseorogue/render-art";
import { BSEO_RENDER } from "#data/bseorogue/render-manifest";
import { BSEO_STARTER_IDS } from "#data/bseorogue/roster";
import { tierName, unlockedTier } from "#data/bseorogue/tiers";
import { SpeciesId } from "#enums/species-id";
import { TextStyle } from "#enums/text-style";
import { addTextObject } from "#ui/text";
import { randItem } from "#utils/common";

/** 로비 색 (ER 로비: 짙은 남색 바탕 · 금색 강조) */
export const LOBBY_COLORS = {
  bar: 0x0b1220,
  panel: 0x111b2e,
  line: 0x33476b,
  gold: 0xf2b134,
  goldDark: 0xb07c1c,
  button: 0x16233a,
  buttonHover: 0x22375a,
} as const;

/** 위 띠 높이 (칸) */
export const LOBBY_BAR_H = 15;
/** 가운데 실험체 발 위치 · 크기 */
const HERO_X = 148;
const HERO_FOOT_Y = 171;
const HERO_SCALE = 2;

/** 로비에 세울 실험체: 연 시작 실험체 중 렌더 그림이 있는 것 (없으면 일레븐) */
export function pickLobbyHero(): SpeciesId {
  const dex = globalScene.gameData?.dexData;
  const open = BSEO_STARTER_IDS.filter(id => !!dex?.[id]?.caughtAttr && bseoRenderCode(id, "front") != null);
  return open.length > 0 ? randItem(open) : SpeciesId.BSEO_ELEVEN;
}

export class BseoLobby {
  public readonly container: Phaser.GameObjects.Container;
  private readonly heroLayer: Phaser.GameObjects.Container;
  private hero: Phaser.GameObjects.Sprite | null = null;
  private heroId: SpeciesId | null = null;
  private heroTimer: Phaser.Time.TimerEvent | null = null;
  private readonly newsTitle: Phaser.GameObjects.Text;
  private readonly newsBody: Phaser.GameObjects.Text;
  private readonly newsSplash: Phaser.GameObjects.Text;
  private readonly buttons: Phaser.GameObjects.Graphics;
  private readonly buttonLabels: Phaser.GameObjects.Container;
  private readonly gear: Phaser.GameObjects.Graphics;
  private gearHover = false;

  constructor() {
    const { width, height } = globalScene.scaledCanvas;
    this.container = globalScene.add.container(0, 0).setName("bseo-lobby");

    // 화면 어둡게: 왼쪽 · 아래로 갈수록 짙게 (ER 로비의 그림자 진 배경)
    const shade = globalScene.add.graphics();
    // 뒤 전투 배경(지역)은 한 겹 어둡게 — 로비가 전투 화면처럼 보이지 않게
    shade.fillStyle(0x05080f, 0.4);
    shade.fillRect(0, 0, width, height);
    shade.fillGradientStyle(0x05080f, 0x05080f, 0x05080f, 0x05080f, 0.82, 0, 0.82, 0);
    shade.fillRect(0, 0, 170, height);
    shade.fillGradientStyle(0x05080f, 0x05080f, 0x05080f, 0x05080f, 0, 0, 0.7, 0.7);
    shade.fillRect(0, height - 60, width, 60);

    // 실험체 발판: 바닥 그림자 + 금색 빛 고리
    const stage = globalScene.add.graphics();
    stage.fillStyle(LOBBY_COLORS.gold, 0.08);
    stage.fillEllipse(HERO_X, HERO_FOOT_Y - 2, 120, 20);
    stage.lineStyle(1, LOBBY_COLORS.gold, 0.35);
    stage.strokeEllipse(HERO_X, HERO_FOOT_Y - 2, 104, 16);
    stage.fillStyle(0x000000, 0.35);
    stage.fillEllipse(HERO_X, HERO_FOOT_Y - 2, 64, 10);
    this.heroLayer = globalScene.add.container(0, 0);

    // 위 띠
    const bar = globalScene.add.graphics();
    bar.fillStyle(LOBBY_COLORS.bar, 0.93);
    bar.fillRect(0, 0, width, LOBBY_BAR_H);
    bar.fillStyle(LOBBY_COLORS.gold, 1);
    bar.fillRect(0, LOBBY_BAR_H, width, 0.5);
    // ER 로비의 위쪽 탭: 지금 있는 '로비' 만 금색 밑줄
    const tab = addTextObject(118, 3, "로비", TextStyle.WINDOW, { fontSize: "42px" }).setOrigin(0.5, 0);
    bar.fillStyle(LOBBY_COLORS.gold, 1);
    bar.fillRect(108, LOBBY_BAR_H - 2, 20, 1.5);

    // 왼쪽 소식판
    const news = globalScene.add.graphics();
    news.fillStyle(LOBBY_COLORS.panel, 0.88);
    news.fillRect(6, 22, 104, 66);
    news.lineStyle(0.5, LOBBY_COLORS.line, 1);
    news.strokeRect(6, 22, 104, 66);
    news.fillStyle(LOBBY_COLORS.gold, 1);
    news.fillRect(6, 22, 104, 1.5);
    news.fillRect(6, 22, 1.5, 12);
    this.newsTitle = addTextObject(11, 25, "루미아 섬 실험 소식", TextStyle.MONEY, { fontSize: "42px" });
    this.newsBody = addTextObject(11, 38, "", TextStyle.WINDOW, { fontSize: "36px", lineSpacing: 10 });
    this.newsSplash = addTextObject(11, 72, "", TextStyle.MONEY, {
      fontSize: "36px",
      wordWrap: { width: 94 * 6 },
    });

    this.buttons = globalScene.add.graphics().setName("bseo-lobby-buttons");
    this.buttonLabels = globalScene.add.container(0, 0).setName("bseo-lobby-button-labels");

    // 위 띠 오른쪽 톱니 = 설정 (ER 로비 오른쪽 위)
    this.gear = globalScene.add.graphics().setName("bseo-lobby-gear");
    this.drawGear(false);

    this.container.add([
      shade,
      stage,
      this.heroLayer,
      bar,
      tab,
      news,
      this.newsTitle,
      this.newsBody,
      this.newsSplash,
      this.gear,
    ]);
  }

  /** 톱니 (설정) 자리: 가운데 · 반지름 (칸) */
  public static readonly GEAR = { x: 312, y: LOBBY_BAR_H / 2, r: 5 } as const;

  public drawGear(hover: boolean): void {
    this.gearHover = hover;
    const { x, y, r } = BseoLobby.GEAR;
    const g = this.gear;
    g.clear();
    const color = hover ? LOBBY_COLORS.gold : 0xc9d3e6;
    g.fillStyle(color, 1);
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4;
      g.fillCircle(x + Math.cos(a) * (r - 1), y + Math.sin(a) * (r - 1), 1.3);
    }
    g.fillCircle(x, y, r - 1.2);
    g.fillStyle(LOBBY_COLORS.bar, 1);
    g.fillCircle(x, y, 1.6);
  }

  public get gearHovered(): boolean {
    return this.gearHover;
  }

  /** 화면에 보일 때: 소식 글 · 실험체 */
  public refresh(splash: string): void {
    this.showHero(pickLobbyHero());
    const top = unlockedTier();
    const stats = globalScene.gameData?.gameStats;
    const wins = stats?.sessionsWon ?? 0;
    const played = stats?.classicSessionsPlayed ?? 0;
    this.newsBody.setText(
      [
        `도전 티어  ${tierName(top)}`,
        `클리어  ${wins}회 / ${played}판`,
        "최종 보스  루미 (50웨이브)",
        `오늘의 실험체  ${this.heroName()}`,
      ].join("\n"),
    );
    this.newsSplash.setText(splash);
  }

  private heroName(): string {
    return this.heroId == null ? "-" : (speciesDataRegistry.getSpecies(this.heroId)?.name ?? "-");
  }

  /** 실험체 서 있기 (그림을 받는 동안은 비워 둬요) */
  private showHero(id: SpeciesId): void {
    if (this.heroId === id && this.hero?.active) {
      return;
    }
    this.heroId = id;
    this.hero?.destroy();
    this.hero = null;
    this.heroTimer?.remove();
    // 그림을 못 받는 곳(테스트의 가짜 Phaser)에서는 실험체를 안 세워요
    if (!BSEO_RENDER[bseoRenderCode(id, "front") ?? -1] || typeof globalScene.textures?.createCanvas !== "function") {
      return;
    }
    loadBseoRender(id, "front");
    if (!globalScene.load.isLoading()) {
      globalScene.load.start();
    }
    let tries = 0;
    const attempt = () => {
      const key = bseoRenderIdleKey(id, false);
      if (key && this.heroId === id) {
        this.heroTimer?.remove();
        this.heroTimer = null;
        const anim = globalScene.anims.get(key);
        const first = anim?.frames[0];
        const sprite = globalScene.add.sprite(
          HERO_X,
          HERO_FOOT_Y + 3 * HERO_SCALE,
          first?.textureKey ?? "",
          first?.textureFrame,
        );
        // 앞모습 렌더는 왼쪽 아래(내 실험체 자리)를 봐요 → 로비에서는 뒤집어 오른쪽(메뉴 쪽)을 보게
        sprite.setOrigin(0.5, 1).setScale(HERO_SCALE).setFlipX(true).setAlpha(0);
        sprite.play(key);
        this.heroLayer.add(sprite);
        this.hero = sprite;
        globalScene.tweens.add({ targets: sprite, alpha: 1, duration: 400 });
      } else if (++tries > 100) {
        this.heroTimer?.remove();
        this.heroTimer = null;
      }
    };
    this.heroTimer = globalScene.time.addEvent({ delay: 100, loop: true, callback: attempt });
    attempt();
  }

  /**
   * 오른쪽 아래 메뉴 창을 ER 버튼으로: 창 바탕 · 원래 글자 · 커서는 거의 투명하게 하고 줄마다 버튼 판과 글자를 그려요.
   * 첫 줄(이어하기 · 새 게임)은 금색 '게임 시작' 판에 어두운 글자 + ▶. 키보드 · 마우스는 원래 고르기 창 그대로
   * (완전히 숨기면 마우스 칸이 창 크기를 못 재요, mouse-battle.ts optionSelectTargets)
   */
  public drawButtons(
    owner: Phaser.GameObjects.Container,
    bg: Phaser.GameObjects.NineSlice,
    text: Phaser.GameObjects.GameObject & { x: number; y: number; text: string; setAlpha: (a: number) => unknown },
    pitch: number,
    cursor: number,
    labels: readonly string[],
  ): void {
    if (this.buttons.parentContainer !== owner) {
      owner.addAt(this.buttons, 1);
      owner.add(this.buttonLabels);
    }
    bg.setAlpha(0.01);
    text.setAlpha(0.01);
    const g = this.buttons;
    g.clear();
    this.buttonLabels.removeAll(true);
    const rows = text.text ? text.text.split("\n").length : 0;
    const left = bg.x - bg.displayWidth;
    const width = bg.displayWidth;
    for (let i = 0; i < rows; i++) {
      // 글자 줄은 줄 간격 아래쪽에 그려져서 판을 3칸 내려요 (12-10 화면 확인)
      const y = text.y + i * pitch + 1;
      const h = pitch - 1.5;
      const main = i === 0;
      const on = i === cursor;
      if (main) {
        g.fillStyle(on ? LOBBY_COLORS.gold : LOBBY_COLORS.goldDark, 1);
        g.fillRect(left, y, width, h);
        g.fillStyle(0xffffff, on ? 0.35 : 0.15);
        g.fillRect(left, y, width, 1);
      } else {
        g.fillStyle(on ? LOBBY_COLORS.buttonHover : LOBBY_COLORS.button, 0.94);
        g.fillRect(left, y, width, h);
        g.lineStyle(0.5, on ? LOBBY_COLORS.gold : LOBBY_COLORS.line, 1);
        g.strokeRect(left, y, width, h);
        g.fillStyle(LOBBY_COLORS.gold, on ? 1 : 0.5);
        g.fillRect(left, y, 1.5, h);
      }
      const name = (labels[i] ?? "").replace(/\[[^\]]*\]/g, "");
      const label = addTextObject(left + (main ? 6 : 7), y + h / 2, name, main ? TextStyle.WINDOW : TextStyle.WINDOW, {
        fontSize: main ? "56px" : "50px",
      }).setOrigin(0, 0.5);
      if (main) {
        label.setColor("#0b1220").setShadow(0, 0, "#000000", 0, false, false);
        g.fillStyle(0x0b1220, on ? 1 : 0.8);
        const tx = left + width - 6;
        const ty = y + h / 2;
        g.fillTriangle(tx, ty, tx - 3.5, ty - 3, tx - 3.5, ty + 3);
      } else if (!on) {
        label.setAlpha(0.8);
      }
      this.buttonLabels.add(label);
    }
  }

  public clear(): void {
    this.heroTimer?.remove();
    this.heroTimer = null;
  }
}
