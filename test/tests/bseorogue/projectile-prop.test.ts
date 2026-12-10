/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

import { bseoProjectileSpec } from "#data/bseorogue/projectile";
import { BSEO_CHARACTERS, bseoSpeciesId } from "#data/bseorogue/roster";
// 12-10 SG "투사체는 3D 모델 그림으로": 던지는 무기 그림 파일이 다 있는지
import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const PROPS = join(__dirname, "../../../assets/er/render/props");

describe("블서로그 투사체 3D 그림 (12-10)", () => {
  it("3D 그림을 쓰는 실험체는 그림 파일이 있어요 (표창 · 카드 · 독침 · 차크람 · 유리병 · 수류탄 · 쇠공 · 이렘 공)", () => {
    const used = new Set<string>();
    for (const c of BSEO_CHARACTERS) {
      const spec = bseoProjectileSpec(bseoSpeciesId(c.erCode));
      if (spec?.prop) {
        used.add(spec.prop);
        expect(existsSync(join(PROPS, `${spec.prop}.webp`)), `${c.erCode} ${spec.prop}`).toBe(true);
      }
    }
    expect(used.size).toBeGreaterThanOrEqual(6);
  });
});
