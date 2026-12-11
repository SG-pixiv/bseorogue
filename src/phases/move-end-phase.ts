import { applyAbAttrs } from "#abilities/apply-ab-attrs";
import { globalScene } from "#app/global-scene";
import { bseoMechAfterMove } from "#data/bseorogue/skill-mech";
import { bseoAfterMove } from "#data/bseorogue/weapon-forms";
import type { BattlerIndex } from "#enums/battler-index";
import { BattlerTagLapseType } from "#enums/battler-tag-lapse-type";
import type { Pokemon } from "#field/pokemon";
import { PokemonPhase } from "#phases/pokemon-phase";

export class MoveEndPhase extends PokemonPhase {
  public readonly phaseName = "MoveEndPhase";
  /**
   * Whether the current move was a follow-up attack or not.
   * Used to prevent ticking down Encore and similar effects when copying moves.
   */
  private readonly wasFollowUp: boolean;

  /** Targets from the preceding MovePhase */
  private readonly targets: Pokemon[];
  constructor(battlerIndex: BattlerIndex, targets: Pokemon[], wasFollowUp = false) {
    super(battlerIndex);

    this.targets = targets;
    this.wasFollowUp = wasFollowUp;
  }

  start() {
    super.start();

    const pokemon = this.getPokemon();

    // Reset hit-related temporary data.
    // TODO: These properties should be stored inside a "move in flight" object,
    // which this Phase would promptly destroy
    if (pokemon) {
      pokemon.turnData.hitsLeft = -1;
    }

    if (!this.wasFollowUp && pokemon?.isActive(true)) {
      pokemon.lapseTags(BattlerTagLapseType.AFTER_MOVE);
      // 블서로그 12-04: 스킬에 따라 무기 모습이 바뀌는 실험체 (리오 · 알렉스 · 블레어 · 헤이즈 · 히스이)
      bseoAfterMove(pokemon);
      // 12-11: 다음 한 번 강화 쓰기 · 헤이즈 로켓 줄이기 (skill-mech.ts, 무기 모습 다음에)
      bseoMechAfterMove(pokemon);
    }

    // Remove effects which were set on a Pokemon which removes them on summon (i.e. via Mold Breaker)
    globalScene.arena.setIgnoreAbilities(false);
    for (const target of this.targets) {
      if (target) {
        applyAbAttrs("PostSummonRemoveEffectAbAttr", { pokemon: target });
      }
    }

    this.end();
  }
}
