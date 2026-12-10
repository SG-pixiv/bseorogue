/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { getNatureStatMultiplier } from "#data/nature";
import { Nature } from "#enums/nature";
import { EFFECTIVE_STATS, Stat } from "#enums/stat";
import { getEnumValues } from "#utils/enums";
import { toCamelCase } from "#utils/strings";
// 블서로그 글: 포켓몬 느낌 말(성격 · 만났다 · 가랏 · 놓아준다 …)을 이리 느낌으로 바꾼 것이 그대로 있는지 (11-18 SG)
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const KO = resolve(__dirname, "../../../locales/ko");
const read = (name: string) => JSON.parse(readFileSync(resolve(KO, `${name}.json`), "utf8"));
const text = (name: string) => readFileSync(resolve(KO, `${name}.json`), "utf8");

const SHORT: Record<number, string> = {
  [Stat.ATK]: "atkShortened",
  [Stat.DEF]: "defShortened",
  [Stat.SPATK]: "spatkShortened",
  [Stat.SPDEF]: "spdefShortened",
  [Stat.SPD]: "spdShortened",
};

describe("블서로그 글 (이리 느낌)", () => {
  it("성향 이름이 오르는 능력 ↑ · 내리는 능력 ↓ 그대로예요 (보정 없는 5개는 서로 다른 이름)", () => {
    const names = read("nature");
    const stat = read("pokemon-info").stat;
    const neutral = new Set<string>();
    for (const nature of getEnumValues(Nature)) {
      const name: string = names[toCamelCase(Nature[nature])];
      const up = EFFECTIVE_STATS.find(s => getNatureStatMultiplier(nature, s) > 1);
      const down = EFFECTIVE_STATS.find(s => getNatureStatMultiplier(nature, s) < 1);
      if (up != null && down != null) {
        expect(name, Nature[nature]).toBe(`${stat[SHORT[up]]}↑ ${stat[SHORT[down]]}↓`);
      } else {
        expect(name, Nature[nature]).not.toMatch(/[↑↓]/);
        neutral.add(name);
      }
    }
    expect(neutral.size).toBe(5);
  });

  it("화면에 보이는 글에 '성격' · '만났다' · '가랏' · '놓아' 가 없어요", () => {
    for (const name of [
      "nature",
      "pokemon-summary",
      "starter-select-ui-handler",
      "pokedex-ui-handler",
      "pokemon-info-container",
      "settings",
      "battle",
      "party-ui-handler",
    ]) {
      const t = text(name);
      for (const word of ["성격", "만났다", "만난 것", "가랏", "놓아", "돌아와,", "야생 {{"]) {
        expect(t.includes(word), `${name}: ${word}`).toBe(false);
      }
    }
    const summary = read("pokemon-summary");
    expect(summary.metFragment.normal).toContain("합류했다");
    // 12-10 SG "등장 때도 가라 ~ 이런 식 말고 이터널리턴 설정에 맞춰서": 하이퍼루프로 도착 (hyperloop.ts)
    expect(read("battle").playerGo).toBe("{{pokemonName}}[[가]]\n하이퍼루프로 도착했다!");
    expect(read("battle").trainerSendOut).toContain("하이퍼루프");
  });

  it("한국어 글 전체에 포켓몬 용어가 없어요 (scripts/text/er_terms.py, 포켓몬 이름 · 사람 이름 파일은 빼고)", () => {
    const skip = new Set(["pokemon.json", "trainer-names.json"]);
    const words = /포켓몬|트레이너|특성|타입|배틀|세대|나무열매|몬스터볼|체육관|사천왕|울음소리|포획|스타팅/;
    const files = readdirSync(KO, { recursive: true, encoding: "utf8" }).filter(f => f.endsWith(".json"));
    expect(files.length).toBeGreaterThan(50);
    const found: string[] = [];
    for (const f of files) {
      if (skip.has(f.split(/[\\/]/).pop()!)) {
        continue;
      }
      const m = readFileSync(resolve(KO, f), "utf8").match(words);
      if (m) {
        found.push(`${f}: ${m[0]}`);
      }
    }
    expect(found).toEqual([]);
  });
});
