/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 실험체 고르는 화면을 이터널 리턴 실험체 선택 화면처럼 (12-10 SG "시작 창도 개선하자" → 로비 · 고르기 둘 다)
 *
 * 왼쪽 실험체 칸(StarterSummary)에 더해요:
 *  - 실험체 렌더 뒤 빛 · 금색 발판 고리 (로비와 같은 모양)
 *  - 역할군 칩 옆 무기 칩 (시트 무기: 권총 · 석궁 …)
 *  - 스킬 줄: 포켓몬 타입 색 막대 대신 어두운 판 + 스킬 아이콘 + 이름 (ER 스킬 칸처럼)
 * 키보드 · 마우스 · 고르는 방식은 원래 그대로예요.
 */

import { globalScene } from "#app/global-scene";
import { LOBBY_COLORS } from "#data/bseorogue/lobby";
import { erCodeOfSpecies } from "#data/bseorogue/roster";
import { SHEET_CHARACTERS } from "#data/bseorogue/sheet-data";
import { addBseoSkillIcon, loadBseoSkillIcons } from "#data/bseorogue/skill-icon";
import type { MoveId } from "#enums/move-id";
import type { SpeciesId } from "#enums/species-id";
import { TextStyle } from "#enums/text-style";
import { addTextObject } from "#ui/text";

/** 실험체 렌더 발 자리 (StarterSummary 칸 좌표, pokemonSprite 가 53, 63 가운데) */
const STAGE = { x: 53, y: 108.5 } as const;

/** 시트 무기 이름 (없으면 null) */
export function bseoPickWeapon(speciesId: SpeciesId): string | null {
  const code = erCodeOfSpecies(speciesId);
  return code == null ? null : (SHEET_CHARACTERS[code]?.weapon ?? null);
}

/** 렌더 뒤 빛 · 발판 고리 (실험체 그림보다 뒤에 넣어요) */
export function addBseoPickStage(): Phaser.GameObjects.Graphics | null {
  if (typeof globalScene.add?.graphics !== "function") {
    return null;
  }
  const g = globalScene.add.graphics().setName("bseo-pick-stage");
  // 뒤 빛: 가운데가 밝은 남색 타원 몇 겹
  for (let i = 0; i < 5; i++) {
    g.fillStyle(0x2a4a7a, 0.09);
    g.fillEllipse(STAGE.x, STAGE.y - 44, 74 - i * 10, 100 - i * 12);
  }
  g.fillStyle(LOBBY_COLORS.gold, 0.08);
  g.fillEllipse(STAGE.x, STAGE.y, 64, 11);
  g.lineStyle(0.75, LOBBY_COLORS.gold, 0.45);
  g.strokeEllipse(STAGE.x, STAGE.y, 56, 9);
  g.fillStyle(0x000000, 0.3);
  g.fillEllipse(STAGE.x, STAGE.y, 34, 6);
  return g;
}

/** 역할군 칩 옆 무기 칩 */
export class BseoWeaponChip {
  public readonly container: Phaser.GameObjects.Container;
  private readonly bg: Phaser.GameObjects.Graphics | null;
  private readonly text: Phaser.GameObjects.Text;

  constructor(x: number, y: number) {
    this.container = globalScene.add.container(x, y).setName("bseo-weapon-chip");
    this.bg = typeof globalScene.add?.graphics === "function" ? globalScene.add.graphics() : null;
    this.text = addTextObject(3, 0.6, "", TextStyle.WINDOW, { fontSize: "34px" });
    if (this.bg) {
      this.container.add(this.bg);
    }
    this.container.add(this.text);
  }

  public set(speciesId: SpeciesId | null): void {
    const weapon = speciesId == null ? null : bseoPickWeapon(speciesId);
    this.container.setVisible(!!weapon);
    if (!weapon) {
      return;
    }
    this.text.setText(weapon);
    const w = this.text.displayWidth + 6;
    if (this.bg) {
      this.bg.clear();
      this.bg.fillStyle(LOBBY_COLORS.button, 0.95);
      this.bg.fillRect(0, 0, w, 7);
      this.bg.lineStyle(0.5, LOBBY_COLORS.gold, 0.8);
      this.bg.strokeRect(0, 0, w, 7);
    }
  }
}

/**
 * 스킬 한 줄 (StarterSummary 의 기술 · 추가 스킬 칸, 컨테이너 배율 0.375 · 폭 92 · 높이 14, 기준 오른쪽 위).
 * 타입 색 막대는 숨기고 어두운 판 + 아이콘 + 이름 (왼쪽 정렬)
 */
export class BseoSkillRow {
  private readonly plate: Phaser.GameObjects.Graphics | null;
  private icon: Phaser.GameObjects.Image | null = null;
  private moveId: MoveId | null = null;

  constructor(
    private readonly row: Phaser.GameObjects.Container,
    private readonly bg: Phaser.GameObjects.NineSlice,
    private readonly label: Phaser.GameObjects.Text,
  ) {
    this.plate = typeof globalScene.add?.graphics === "function" ? globalScene.add.graphics() : null;
    if (this.plate) {
      row.addAt(this.plate, 0);
      bg.setVisible(false);
    }
  }

  /** move: 보여 줄 스킬 (없으면 빈 줄), locked: 아직 안 연 추가 스킬 (??? · 아이콘 없음) */
  public set(moveId: MoveId | null, locked = false): void {
    if (!this.plate) {
      return;
    }
    const w = this.bg.width;
    const h = this.bg.height;
    const p = this.plate;
    p.clear();
    p.fillStyle(locked ? 0x111826 : LOBBY_COLORS.button, 0.95);
    p.fillRect(-w, 0, w, h);
    p.lineStyle(1, locked ? LOBBY_COLORS.line : LOBBY_COLORS.goldDark, 1);
    p.strokeRect(-w, 0, w, h);
    p.fillStyle(LOBBY_COLORS.gold, locked ? 0.3 : 1);
    p.fillRect(-w, 0, 2, h);

    const want = locked ? null : moveId;
    if (want !== this.moveId) {
      this.icon?.destroy();
      this.icon = null;
      this.moveId = want;
      if (want != null) {
        this.icon = addBseoSkillIcon(-w + 3, 1, want, h - 2);
        if (this.icon) {
          this.row.add(this.icon);
        }
      }
    }
    const left = -w + (this.icon ? h + 3 : 5);
    this.label
      .setOrigin(0, 0)
      .setX(left)
      .setAlpha(locked ? 0.6 : 1);
  }
}

/** 고른 실험체 스킬 아이콘 미리 받기 */
export function loadBseoPickIcons(speciesId: SpeciesId): void {
  if (typeof globalScene.load?.image !== "function") {
    return;
  }
  loadBseoSkillIcons(speciesId);
  if (!globalScene.load.isLoading()) {
    globalScene.load.start();
  }
}
