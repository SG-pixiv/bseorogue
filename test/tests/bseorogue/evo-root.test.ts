// SPDX-FileCopyrightText: 2026 SG
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * 12-17 자동 전투(test/sim)에서 세레스 · 루치아 · 펜리르를 '진화2' 모습으로 전투를 시작하면 멈췄어요
 * (`starterData[species.getRootSpeciesId()]` 가 없음). 스킨 진화가 한 번뿐인 실험체(lastStage 1)는 진화1 이 끝이라
 * 진화2 칸(forms[2])은 게임에서 나오지 않는 자리예요 → 게임에서 나오는 모습(진화 lastStage 까지)의 뿌리가 기본 모습인지 전원 확인
 */
import { speciesDataRegistry } from "#app/global-species-data-registry";
import { BSEO_CHARACTERS } from "#data/bseorogue/roster";
import { describe, expect, it } from "vitest";

describe("블서로그 진화 모습 뿌리", () => {
  it("게임에서 나오는 진화 모습의 뿌리 = 기본 모습, 진화 한 번뿐인 실험체는 진화1 이 끝", () => {
    const bad: string[] = [];
    for (const c of BSEO_CHARACTERS.filter(x => x.playable)) {
      for (const f of c.forms.slice(0, c.lastStage + 1)) {
        const root = speciesDataRegistry.getSpecies(f.id).getRootSpeciesId();
        if (root !== c.forms[0].id) {
          bad.push(`${c.erCode} ${c.name} ${f.id} → ${root} (기본 ${c.forms[0].id})`);
        }
      }
    }
    expect(bad).toEqual([]);
    const once = BSEO_CHARACTERS.filter(x => x.playable && x.lastStage === 1);
    for (const c of once) {
      expect(speciesDataRegistry.getSpecies(c.forms[1].id).getEvolutionLevels(), c.name).toEqual([]);
    }
  });
});
