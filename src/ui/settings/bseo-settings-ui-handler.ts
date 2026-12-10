/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 설정 창 (12-10 SG "사운드 볼륨 크기 변경 설정창을 만들어줘 그리고 다른 기타 설정들도 바꿀 수 있게 설정창이 필요해",
 * "바꿀 때 바로 들려주기")
 *
 * 이터널 리턴 설정 창처럼: 어두운 판 · 왼쪽 탭(사운드 · 게임 · 화면 · 조작) · 오른쪽 줄마다 막대(소리) 또는 ◀ 값 ▶.
 * 값은 원래 게임 설정(settings.update)에 그대로 저장해요 → 바로 적용 · 새로고침해도 남아요.
 * 소리 막대를 바꾸면 그 소리를 바로 짧게 들려줘요 (배경 음악은 지금 곡 크기가 바로 바뀌어요).
 * 원래 포켓로그 설정 화면(키 바꾸기 등)은 '조작' 탭에서 열어요.
 *
 * 키보드: ↑↓ 줄 · ←→ 값 · F/R(탭 넘기기) 탭 · 스페이스 결정 · Esc 닫기. 마우스: 탭 · 줄 · 막대(누른 자리로) · ◀ ▶ · 닫기.
 */

import { audioManager } from "#app/global-audio-manager";
import { globalScene } from "#app/global-scene";
import { settings } from "#app/global-settings-manager";
import { ER_SKILL_SFX } from "#data/bseorogue/er-sound-manifest";
import { LOBBY_COLORS } from "#data/bseorogue/lobby";
import { bseoAutoHighQuality } from "#data/bseorogue/render-art";
import { erCodeOfSpecies } from "#data/bseorogue/roster";
import { bseoSkillSfxKey } from "#data/bseorogue/skill-sfx";
import { playBseoVoice } from "#data/bseorogue/voice";
import { Button } from "#enums/buttons";
import { SpeciesId } from "#enums/species-id";
import { TextStyle } from "#enums/text-style";
import { UiMode } from "#enums/ui-mode";
import type {
  DisplaySettingsKey,
  GeneralSettingsKey,
  SettingsUiItem,
  SettingUiItemOption,
  VolumeSettingsKey,
} from "#types/settings";
import type { MouseTarget } from "#ui/mouse-targets";
import { localRect } from "#ui/mouse-targets";
import { displaySettingUiItems, generalSettingsUiItems } from "#ui/settings-ui-items";
import { addTextObject } from "#ui/text";
import { UiHandler } from "#ui/ui-handler";
import { getCachedUrl } from "#utils/fetch-utils";
import Phaser from "phaser";

/** 판 자리 (칸, 화면 320 × 180) */
const PANEL = { x: 16, y: 9, w: 288, h: 164 } as const;
const TAB = { x: 21, y: 30, w: 60, h: 15, gap: 2 } as const;
const ROW = { x: 88, y: 29, w: 210, h: 13 } as const;
/** 한 탭에 보이는 줄 수 (넘치면 밀어요) */
const ROWS_SHOWN = 8;
/** 막대 · ◀ 값 ▶ 자리 */
const CTRL = { x: 178, w: 92, valueX: 294 } as const;

type VolumeRow = {
  kind: "volume";
  key: VolumeSettingsKey;
  label: string;
  help: string;
  preview: "ui" | "field" | "se" | "bgm";
};
type ChoiceRow = {
  kind: "choice";
  category: "general" | "display";
  key: GeneralSettingsKey | DisplaySettingsKey;
  label: string;
  help: string;
  /** 값 이름을 블서로그 말로 (원래 순서대로) */
  names?: readonly string[];
};
type ActionRow = { kind: "action"; label: string; help: string; button: string; run: () => void };
export type BseoSettingsRow = VolumeRow | ChoiceRow | ActionRow;

export interface BseoSettingsTab {
  name: string;
  rows: readonly BseoSettingsRow[];
}

const ON_OFF = ["끄기", "켜기"] as const;

/** 탭 · 줄 (원래 설정 중 블서로그에서 뜻이 있는 것만, ER 말로) */
export const BSEO_SETTINGS_TABS: readonly BseoSettingsTab[] = [
  {
    name: "사운드",
    rows: [
      { kind: "volume", key: "masterVolume", label: "전체 소리", help: "모든 소리의 크기예요.", preview: "ui" },
      {
        kind: "volume",
        key: "bgmVolume",
        label: "배경 음악",
        help: "로비 · 전투 곡 크기예요. 지금 나오는 곡이 바로 바뀌어요.",
        preview: "bgm",
      },
      {
        kind: "volume",
        key: "fieldVolume",
        label: "스킬 효과음",
        help: "실험체 스킬 · 공격 소리예요.",
        preview: "field",
      },
      {
        kind: "volume",
        key: "soundEffectsVolume",
        label: "음성 · 효과음",
        help: "실험체 음성 · 아이템 · 레벨업 소리예요.",
        preview: "se",
      },
      { kind: "volume", key: "uiVolume", label: "메뉴 소리", help: "고르기 · 메뉴 여는 소리예요.", preview: "ui" },
      {
        kind: "choice",
        category: "display",
        key: "showBgmBar",
        label: "곡 이름 표시",
        help: "곡이 바뀔 때 왼쪽 위에 곡 이름을 보여 줘요.",
        names: ON_OFF,
      },
    ],
  },
  {
    name: "게임",
    rows: [
      {
        kind: "choice",
        category: "general",
        key: "gameSpeed",
        label: "게임 속도",
        help: "전투 · 연출 전체 빠르기예요.",
      },
      {
        kind: "choice",
        category: "general",
        key: "hpBarSpeed",
        label: "체력 바 속도",
        help: "체력 바가 줄어드는 빠르기예요.",
      },
      {
        kind: "choice",
        category: "general",
        key: "expGainsSpeed",
        label: "경험치 바 속도",
        help: "경험치 바가 차는 빠르기예요.",
      },
      {
        kind: "choice",
        category: "general",
        key: "partyExpNotificationMode",
        label: "파티 경험치",
        help: "전투에 안 나간 실험체 경험치를 어떻게 보여 줄지예요.",
      },
      {
        kind: "choice",
        category: "general",
        key: "skipSeenDialogues",
        label: "본 대사 넘기기",
        help: "한 번 본 대사는 자동으로 넘겨요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "general",
        key: "manualMessageClear",
        label: "대사 직접 넘기기",
        help: "켜면 대사가 끝나도 누를 때까지 기다려요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "general",
        key: "battleCursorMemory",
        label: "명령 칸 기억",
        help: "전투 명령 칸에서 지난번 고른 자리를 기억해요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "general",
        key: "eggSkipPreference",
        label: "보급 상자 연출",
        help: "보급 상자를 열 때 연출을 넘길지예요.",
      },
      {
        kind: "choice",
        category: "general",
        key: "enableTutorials",
        label: "도움말",
        help: "처음 보는 화면에서 도움말을 보여 줘요.",
        names: ON_OFF,
      },
    ],
  },
  {
    name: "화면",
    rows: [
      {
        kind: "choice",
        category: "display",
        key: "renderQuality",
        label: "그림 화질",
        help: "높음: 실험체 그림 2배 선명 (PC용) · 자동: 큰 화면이면 높음",
        names: ["자동", "높음", "보통"],
      },
      {
        kind: "choice",
        category: "display",
        key: "damageNumbersMode",
        label: "피해 숫자",
        help: "맞았을 때 피해량 숫자를 띄워요.",
      },
      {
        kind: "choice",
        category: "display",
        key: "enableMoveAnimations",
        label: "스킬 연출",
        help: "끄면 스킬 연출 없이 바로 결과만 보여요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "display",
        key: "showStatsOnLevelUp",
        label: "레벨업 능력치",
        help: "레벨업 때 오른 능력치를 보여 줘요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "display",
        key: "enableMoveInfo",
        label: "스킬 정보",
        help: "스킬을 고를 때 위력 · 설명 칸을 보여 줘요.",
        names: ON_OFF,
      },
      {
        kind: "choice",
        category: "display",
        key: "uiWindowStyle",
        label: "창 모양",
        help: "대사 · 메뉴 창 테두리 모양이에요.",
      },
      {
        kind: "choice",
        category: "display",
        key: "moneyFormat",
        label: "크레딧 표시",
        help: "크레딧을 다 쓸지, 줄여서(1.2K) 쓸지예요.",
      },
      {
        kind: "choice",
        category: "display",
        key: "hideUsername",
        label: "생존자 이름 숨기기",
        help: "로비 · 기록에서 내 이름을 가려요 (방송할 때).",
        names: ON_OFF,
      },
    ],
  },
  {
    name: "조작",
    rows: [
      {
        kind: "action",
        label: "키보드 키 바꾸기",
        help: "키보드 버튼 자리를 바꿔요.",
        button: "열기",
        run: () => globalScene.ui.setOverlayMode(UiMode.SETTINGS_KEYBOARD),
      },
      {
        kind: "action",
        label: "게임패드",
        help: "게임패드 버튼 자리를 바꿔요.",
        button: "열기",
        run: () => globalScene.ui.setOverlayMode(UiMode.SETTINGS_GAMEPAD),
      },
      {
        kind: "choice",
        category: "general",
        key: "enableTouchControls",
        label: "화면 버튼 (터치)",
        help: "휴대폰 · 태블릿용 화면 버튼이에요.",
        names: ON_OFF,
      },
      {
        kind: "action",
        label: "전체 설정 (예전 화면)",
        help: "언어 · 그림 · 고급 설정이 다 있는 원래 설정 화면이에요.",
        button: "열기",
        run: () => globalScene.ui.setOverlayMode(UiMode.SETTINGS_GENERAL),
      },
    ],
  },
];

const VOLUME_STEPS = 10;

/** 소리 크기 (0 ~ 1, 0.1 칸) */
export function bseoVolumeStep(value: number, delta: number): number {
  const step = Math.round(value * VOLUME_STEPS) + delta;
  return Math.min(VOLUME_STEPS, Math.max(0, step)) / VOLUME_STEPS;
}

function uiItemOf(row: ChoiceRow): SettingsUiItem | undefined {
  const list: readonly SettingsUiItem[] =
    row.category === "general"
      ? (generalSettingsUiItems as readonly SettingsUiItem[])
      : (displaySettingUiItems as readonly SettingsUiItem[]);
  return list.find(item => item.key === row.key);
}

/** 그 줄의 고를 수 있는 값 (원래 설정 칸에서) */
export function bseoChoiceOptions(row: ChoiceRow): SettingUiItemOption[] {
  return uiItemOf(row)?.options ?? [];
}

function currentValue(row: ChoiceRow): unknown {
  return (settings[row.category] as unknown as Record<string, unknown>)[row.key];
}

type Painter = Pick<
  Phaser.GameObjects.Graphics,
  "fillStyle" | "fillRect" | "lineStyle" | "strokeRect" | "lineBetween" | "fillCircle" | "fillTriangle"
>;

/** 그림판. 검사의 가짜 Phaser 에는 graphics 가 없어서 그때는 아무것도 안 그리는 대역 (화면에 안 붙여요) */
function newPainter(): { g: Painter; obj: Phaser.GameObjects.Graphics | null } {
  if (typeof globalScene.add?.graphics === "function") {
    const obj = globalScene.add.graphics();
    return { g: obj, obj };
  }
  const stub = {} as Record<string, () => unknown>;
  for (const k of ["fillStyle", "fillRect", "lineStyle", "strokeRect", "lineBetween", "fillCircle", "fillTriangle"]) {
    stub[k] = () => stub;
  }
  return { g: stub as unknown as Painter, obj: null };
}

/** 미리 듣기 용 실험체 (전투 중이면 내 첫 실험체, 아니면 일레븐) */
function previewSpecies(): SpeciesId {
  const lead = globalScene.getPlayerParty?.()?.[0]?.species?.speciesId;
  return lead != null && erCodeOfSpecies(lead) != null ? lead : SpeciesId.BSEO_ELEVEN;
}

export class BseoSettingsUiHandler extends UiHandler {
  private container!: Phaser.GameObjects.Container;
  private tabLayer!: Phaser.GameObjects.Container;
  private rowLayer!: Phaser.GameObjects.Container;
  private helpText!: Phaser.GameObjects.Text;
  private pageText!: Phaser.GameObjects.Text;
  private tab = 0;
  private scroll = 0;
  private previewTimer: Phaser.Time.TimerEvent | null = null;

  setup(): void {
    const { width, height } = globalScene.scaledCanvas;
    this.container = globalScene.add.container(0, -height).setName("bseo-settings").setVisible(false);
    // 뒤를 막아요 (아래 화면 칸이 눌리지 않게)
    this.container.setInteractive(new Phaser.Geom.Rectangle(0, 0, width, height), Phaser.Geom.Rectangle.Contains);

    const { g, obj: frame } = newPainter();
    g.fillStyle(0x03060c, 0.72);
    g.fillRect(0, 0, width, height);
    g.fillStyle(LOBBY_COLORS.bar, 0.97);
    g.fillRect(PANEL.x, PANEL.y, PANEL.w, PANEL.h);
    g.lineStyle(0.5, LOBBY_COLORS.line, 1);
    g.strokeRect(PANEL.x, PANEL.y, PANEL.w, PANEL.h);
    g.fillStyle(LOBBY_COLORS.gold, 1);
    g.fillRect(PANEL.x, PANEL.y, PANEL.w, 1.5);
    // 머리줄 · 탭 칸 · 아래 설명 칸
    g.fillStyle(LOBBY_COLORS.panel, 1);
    g.fillRect(PANEL.x, PANEL.y + 1.5, PANEL.w, 15);
    g.fillRect(PANEL.x + 1, TAB.y - 2, TAB.w + 8, PANEL.y + PANEL.h - TAB.y + 1);
    g.lineStyle(0.5, LOBBY_COLORS.line, 1);
    g.lineBetween(PANEL.x, PANEL.y + 16.5, PANEL.x + PANEL.w, PANEL.y + 16.5);
    g.lineBetween(PANEL.x, PANEL.y + PANEL.h - 22, PANEL.x + PANEL.w, PANEL.y + PANEL.h - 22);
    // 닫기 X
    g.lineStyle(1.2, 0xc9d3e6, 1);
    const cx = PANEL.x + PANEL.w - 9;
    const cy = PANEL.y + 9;
    g.lineBetween(cx - 3, cy - 3, cx + 3, cy + 3);
    g.lineBetween(cx - 3, cy + 3, cx + 3, cy - 3);

    const title = addTextObject(PANEL.x + 7, PANEL.y + 3, "설정", TextStyle.MONEY, { fontSize: "60px" });
    const sub = addTextObject(PANEL.x + 34, PANEL.y + 5.5, "바꾸면 바로 저장돼요", TextStyle.WINDOW, {
      fontSize: "34px",
    }).setAlpha(0.6);
    this.helpText = addTextObject(PANEL.x + 8, PANEL.y + PANEL.h - 19, "", TextStyle.WINDOW, {
      fontSize: "38px",
      wordWrap: { width: (PANEL.w - 16) * 6 },
    });
    const keys = addTextObject(
      PANEL.x + 8,
      PANEL.y + PANEL.h - 9,
      "↑↓ 고르기   ←→ 바꾸기   F · R 탭   Space 결정   Esc 닫기",
      TextStyle.WINDOW,
      { fontSize: "32px" },
    ).setAlpha(0.55);
    this.pageText = addTextObject(PANEL.x + PANEL.w - 6, PANEL.y + PANEL.h - 9, "", TextStyle.WINDOW, {
      fontSize: "32px",
    })
      .setOrigin(1, 0)
      .setAlpha(0.55);

    this.tabLayer = globalScene.add.container(0, 0);
    this.rowLayer = globalScene.add.container(0, 0);
    this.container.add([
      ...(frame ? [frame] : []),
      title,
      sub,
      this.tabLayer,
      this.rowLayer,
      this.helpText,
      keys,
      this.pageText,
    ]);
    this.getUi().add(this.container);
  }

  show(args: unknown[]): boolean {
    super.show(args as never[]);
    const tab = typeof args?.[0] === "number" ? (args[0] as number) : this.tab;
    this.tab = Math.max(0, Math.min(BSEO_SETTINGS_TABS.length - 1, tab));
    this.cursor = 0;
    this.scroll = 0;
    this.container.setVisible(true);
    this.getUi().bringToTop(this.container);
    this.redraw();
    return true;
  }

  clear(): void {
    super.clear();
    this.container.setVisible(false);
    this.previewTimer?.remove(false);
    this.previewTimer = null;
  }

  get tabIndex(): number {
    return this.tab;
  }

  get rows(): readonly BseoSettingsRow[] {
    return BSEO_SETTINGS_TABS[this.tab].rows.filter(r => r.kind !== "choice" || bseoChoiceOptions(r).length > 0);
  }

  processInput(button: Button): boolean {
    const ui = this.getUi();
    const rows = this.rows;
    let ok = false;
    switch (button) {
      case Button.CANCEL:
        this.close();
        return true;
      case Button.UP:
        ok = this.moveCursor(this.cursor > 0 ? this.cursor - 1 : rows.length - 1);
        break;
      case Button.DOWN:
        ok = this.moveCursor(this.cursor < rows.length - 1 ? this.cursor + 1 : 0);
        break;
      case Button.LEFT:
        ok = this.change(this.cursor, -1);
        break;
      case Button.RIGHT:
        ok = this.change(this.cursor, 1);
        break;
      case Button.ACTION:
      case Button.SUBMIT: {
        const row = rows[this.cursor];
        if (row?.kind === "action") {
          ui.playSelect();
          row.run();
          return true;
        }
        ok = row?.kind === "choice" ? this.change(this.cursor, 1) : false;
        break;
      }
      case Button.CYCLE_FORM:
        ok = this.setTab((this.tab + BSEO_SETTINGS_TABS.length - 1) % BSEO_SETTINGS_TABS.length);
        break;
      case Button.CYCLE_SHINY:
        ok = this.setTab((this.tab + 1) % BSEO_SETTINGS_TABS.length);
        break;
    }
    if (ok) {
      ui.playSelect();
    }
    return ok;
  }

  close(): void {
    this.getUi().playSelect();
    this.getUi().revertMode();
  }

  setTab(tab: number): boolean {
    if (tab === this.tab || tab < 0 || tab >= BSEO_SETTINGS_TABS.length) {
      return false;
    }
    this.tab = tab;
    this.cursor = 0;
    this.scroll = 0;
    this.redraw();
    return true;
  }

  moveCursor(index: number): boolean {
    if (index === this.cursor || index < 0 || index >= this.rows.length) {
      return false;
    }
    this.cursor = index;
    if (this.cursor < this.scroll) {
      this.scroll = this.cursor;
    } else if (this.cursor >= this.scroll + ROWS_SHOWN) {
      this.scroll = this.cursor - ROWS_SHOWN + 1;
    }
    this.drawRows();
    return true;
  }

  /** 줄 값 바꾸기 (delta: -1 · +1). 바뀌면 true */
  change(index: number, delta: number): boolean {
    const row = this.rows[index];
    if (!row) {
      return false;
    }
    if (row.kind === "volume") {
      const now = settings.audio[row.key];
      return this.setVolume(index, bseoVolumeStep(now, delta));
    }
    if (row.kind === "choice") {
      const options = bseoChoiceOptions(row);
      const cur = options.findIndex(o => o.value === currentValue(row));
      const clamp = uiItemOf(row)?.clamp;
      let next = cur + delta;
      if (next < 0 || next >= options.length) {
        if (clamp) {
          return false;
        }
        next = (next + options.length) % options.length;
      }
      settings.update(row.category, row.key as never, options[next].value);
      this.drawRows();
      return true;
    }
    return false;
  }

  /** 소리 크기 정하기 (0 ~ 1). 바뀌면 바로 들려줘요 */
  setVolume(index: number, value: number): boolean {
    const row = this.rows[index];
    if (row?.kind !== "volume") {
      return false;
    }
    const v = Math.round(Math.min(1, Math.max(0, value)) * VOLUME_STEPS) / VOLUME_STEPS;
    if (Math.abs(settings.audio[row.key] - v) < 0.001) {
      return false;
    }
    settings.update("audio", row.key, v);
    this.drawRows();
    this.schedulePreview(row.preview);
    return true;
  }

  /** 바꾼 소리를 짧게 들려주기 (여러 번 누르면 마지막 것만) */
  private schedulePreview(kind: VolumeRow["preview"]): void {
    if (kind === "bgm" || !audioManager?.isAudioEnabled) {
      return;
    }
    this.previewTimer?.remove(false);
    this.previewTimer = globalScene.time.delayedCall(140, () => {
      this.previewTimer = null;
      this.playPreview(kind);
    });
  }

  private playPreview(kind: VolumeRow["preview"]): void {
    if (kind === "ui") {
      audioManager.playSound("ui/menu_open");
      return;
    }
    const species = previewSpecies();
    if (kind === "se") {
      if (!playBseoVoice(species, "select")) {
        audioManager.playSound("se/level_up");
      }
      return;
    }
    // 스킬 효과음: 그 실험체 Q 소리 (없으면 받고 나서)
    const code = erCodeOfSpecies(species);
    const key = code == null ? undefined : [...(ER_SKILL_SFX[code] ?? "")][0];
    if (code == null || !key || typeof globalScene.load?.audio !== "function") {
      return;
    }
    const file = `er/sfx/${code}_${key}.m4a`;
    const sk = bseoSkillSfxKey(file);
    if (globalScene.cache.audio.exists(sk)) {
      audioManager.playSound(sk);
      return;
    }
    globalScene.load.once(`filecomplete-audio-${sk}`, () => {
      if (this.active) {
        audioManager.playSound(sk);
      }
    });
    globalScene.load.audio(sk, getCachedUrl(file));
    if (!globalScene.load.isLoading()) {
      globalScene.load.start();
    }
  }

  // ---------------------------------------------------------------- 그리기

  private redraw(): void {
    this.drawTabs();
    this.drawRows();
  }

  private drawTabs(): void {
    this.tabLayer.removeAll(true);
    const { g, obj } = newPainter();
    if (obj) {
      this.tabLayer.add(obj);
    }
    BSEO_SETTINGS_TABS.forEach((tab, i) => {
      const y = TAB.y + i * (TAB.h + TAB.gap);
      const on = i === this.tab;
      if (on) {
        g.fillStyle(LOBBY_COLORS.buttonHover, 1);
        g.fillRect(TAB.x, y, TAB.w, TAB.h);
        g.fillStyle(LOBBY_COLORS.gold, 1);
        g.fillRect(TAB.x, y, 1.5, TAB.h);
      }
      const text = addTextObject(TAB.x + 7, y + 2.5, tab.name, on ? TextStyle.MONEY : TextStyle.WINDOW, {
        fontSize: "46px",
      }).setAlpha(on ? 1 : 0.7);
      this.tabLayer.add(text);
    });
  }

  private drawRows(): void {
    this.rowLayer.removeAll(true);
    const rows = this.rows;
    const { g, obj } = newPainter();
    if (obj) {
      this.rowLayer.add(obj);
    }
    const shown = rows.slice(this.scroll, this.scroll + ROWS_SHOWN);
    shown.forEach((row, i) => {
      const index = this.scroll + i;
      const y = ROW.y + i * (ROW.h + 1);
      const on = index === this.cursor;
      g.fillStyle(on ? LOBBY_COLORS.buttonHover : LOBBY_COLORS.button, on ? 1 : 0.55);
      g.fillRect(ROW.x, y, ROW.w, ROW.h);
      if (on) {
        g.fillStyle(LOBBY_COLORS.gold, 1);
        g.fillRect(ROW.x, y, 1.5, ROW.h);
      }
      const label = addTextObject(ROW.x + 6, y + 2, row.label, on ? TextStyle.MONEY : TextStyle.WINDOW, {
        fontSize: "42px",
      });
      this.rowLayer.add(label);
      const mid = y + ROW.h / 2;
      if (row.kind === "volume") {
        const v = settings.audio[row.key];
        g.fillStyle(0x2a3a58, 1);
        g.fillRect(CTRL.x, mid - 1.5, CTRL.w, 3);
        g.fillStyle(LOBBY_COLORS.gold, 1);
        g.fillRect(CTRL.x, mid - 1.5, CTRL.w * v, 3);
        // 10칸 눈금
        g.fillStyle(0x05080f, 0.7);
        for (let s = 1; s < VOLUME_STEPS; s++) {
          g.fillRect(CTRL.x + (CTRL.w * s) / VOLUME_STEPS - 0.25, mid - 1.5, 0.5, 3);
        }
        g.fillStyle(0xffffff, 1);
        g.fillCircle(CTRL.x + CTRL.w * v, mid, on ? 3 : 2.5);
        g.fillStyle(LOBBY_COLORS.gold, 1);
        g.fillCircle(CTRL.x + CTRL.w * v, mid, on ? 2 : 1.5);
        const valueText = addTextObject(
          CTRL.valueX,
          y + 2,
          v === 0 ? "끔" : `${Math.round(v * 100)}`,
          TextStyle.WINDOW,
          { fontSize: "42px" },
        ).setOrigin(1, 0);
        this.rowLayer.add(valueText);
      } else if (row.kind === "choice") {
        const options = bseoChoiceOptions(row);
        const cur = Math.max(
          0,
          options.findIndex(o => o.value === currentValue(row)),
        );
        let name = row.names?.[cur] ?? options[cur]?.label ?? "";
        // 그림 화질 자동: 이 기기에서 무엇으로 정해졌는지 같이 (12-10)
        if (row.key === "renderQuality" && options[cur]?.value === "auto") {
          name += bseoAutoHighQuality() ? " (높음)" : " (보통)";
        }
        g.fillStyle(on ? LOBBY_COLORS.gold : 0x8a97b0, 1);
        g.fillTriangle(CTRL.x + 2, mid, CTRL.x + 6, mid - 3, CTRL.x + 6, mid + 3);
        const right = CTRL.valueX - 2;
        g.fillTriangle(right, mid, right - 4, mid - 3, right - 4, mid + 3);
        const valueText = addTextObject((CTRL.x + 6 + right - 4) / 2, y + 2, name, TextStyle.WINDOW, {
          fontSize: "42px",
        }).setOrigin(0.5, 0);
        this.rowLayer.add(valueText);
      } else {
        const bx = CTRL.valueX - 34;
        g.fillStyle(on ? LOBBY_COLORS.gold : LOBBY_COLORS.goldDark, on ? 1 : 0.8);
        g.fillRect(bx, y + 2, 32, ROW.h - 4);
        const text = addTextObject(bx + 16, y + 2.5, row.button, TextStyle.WINDOW, { fontSize: "40px" })
          .setOrigin(0.5, 0)
          .setColor("#0b1220")
          .setShadow(0, 0, "#000000", 0, false, false);
        this.rowLayer.add(text);
      }
    });
    // 넘치는 줄 표시
    if (rows.length > ROWS_SHOWN) {
      const top = ROW.y;
      const h = ROWS_SHOWN * (ROW.h + 1) - 1;
      g.fillStyle(0x2a3a58, 1);
      g.fillRect(ROW.x + ROW.w + 2, top, 1.5, h);
      g.fillStyle(LOBBY_COLORS.gold, 1);
      g.fillRect(ROW.x + ROW.w + 2, top + (h * this.scroll) / rows.length, 1.5, (h * ROWS_SHOWN) / rows.length);
    }
    this.helpText.setText(rows[this.cursor]?.help ?? "");
    this.pageText.setText(`${BSEO_SETTINGS_TABS[this.tab].name} ${this.cursor + 1} / ${rows.length}`);
  }

  // ---------------------------------------------------------------- 마우스

  /** 누를 수 있는 곳: 닫기 · 탭 · 줄 · 막대 · ◀ ▶ */
  mouseTargets(): MouseTarget[] {
    const c = this.container;
    const out: MouseTarget[] = [
      {
        label: "close",
        rect: localRect(c, PANEL.x + PANEL.w - 16, PANEL.y + 2, 14, 13),
        click: () => this.close(),
        instant: true,
      },
    ];
    BSEO_SETTINGS_TABS.forEach((_, i) => {
      out.push({
        label: `tab:${i}`,
        rect: localRect(c, TAB.x, TAB.y + i * (TAB.h + TAB.gap), TAB.w, TAB.h),
        click: () => {
          if (this.setTab(i)) {
            this.getUi().playSelect();
          }
        },
        instant: true,
      });
    });
    const rows = this.rows;
    for (let i = 0; i < Math.min(ROWS_SHOWN, rows.length - this.scroll); i++) {
      const index = this.scroll + i;
      const row = rows[index];
      const y = ROW.y + i * (ROW.h + 1);
      const hover = () => {
        if (this.moveCursor(index)) {
          this.getUi().playSelect();
        }
      };
      // 줄 전체 (마우스는 목록 뒤쪽부터 찾아서, 막대 · ◀ ▶ 를 줄보다 뒤에 넣어요)
      out.push({
        label: `row:${index}`,
        rect: localRect(c, ROW.x, y, ROW.w, ROW.h),
        hover,
        click: () => {
          this.moveCursor(index);
          this.processInput(Button.ACTION);
        },
      });
      if (row.kind === "volume") {
        const bar = localRect(c, CTRL.x - 3, y, CTRL.w + 6, ROW.h);
        out.push({
          label: `bar:${index}`,
          rect: bar,
          hover,
          click: () => {
            const r = localRect(c, CTRL.x, y, CTRL.w, ROW.h)();
            const px = globalScene.input?.activePointer?.x;
            if (r && px != null) {
              this.moveCursor(index);
              this.setVolume(index, (px - r.x) / r.width);
            }
          },
          instant: true,
        });
      } else if (row.kind === "choice") {
        out.push(
          {
            label: `dec:${index}`,
            rect: localRect(c, CTRL.x - 2, y, 14, ROW.h),
            hover,
            click: () => {
              this.moveCursor(index);
              if (this.change(index, -1)) {
                this.getUi().playSelect();
              }
            },
            instant: true,
          },
          {
            label: `inc:${index}`,
            rect: localRect(c, CTRL.valueX - 12, y, 14, ROW.h),
            hover,
            click: () => {
              this.moveCursor(index);
              if (this.change(index, 1)) {
                this.getUi().playSelect();
              }
            },
            instant: true,
          },
        );
      }
    }
    return out;
  }
}
