import { audioManager } from "#app/global-audio-manager";
import { globalScene } from "#app/global-scene";
import { ChallengeType } from "#enums/challenge-type";
import { BattlePhase } from "#phases/battle-phase";
import { applyChallenges } from "#utils/challenge-utils";
import { BooleanHolder } from "#utils/common";

/**
 * 블서로그 12-18 SG "27스테이지에 다음라운드로 안넘어가는버그": 회복 단계는 회복 음악(4초)이 끝나야 넘어가요.
 * 음악 끝 신호가 안 오면(소리 파일을 받는 중 멈춤 · 브라우저가 소리를 멈춤 등) 화면이 어두운 채로 멈춰서,
 * 이 시간이 지나면 음악과 상관없이 다음으로 넘어가요 (음악은 그대로 끝까지 나와요).
 */
export const PARTY_HEAL_MAX_WAIT_MS = 8000;

export class PartyHealPhase extends BattlePhase {
  public readonly phaseName = "PartyHealPhase";
  private resumeBgm: boolean;
  private ending = false;

  constructor(resumeBgm: boolean) {
    super();

    this.resumeBgm = resumeBgm;
  }

  start() {
    super.start();

    audioManager.fadeOutBgm(1000, false, !this.resumeBgm);
    globalScene.ui.fadeOut(1000).then(() => {
      const preventRevive = new BooleanHolder(false);
      applyChallenges(ChallengeType.PREVENT_REVIVE, preventRevive);
      for (const pokemon of globalScene.getPlayerParty()) {
        // Prevent reviving fainted pokemon during certain challenges
        if (pokemon.isFainted() && preventRevive.value) {
          continue;
        }

        pokemon.hp = pokemon.getMaxHp();
        pokemon.resetStatus(true, false, false, true);
        for (const move of pokemon.moveset) {
          move.ppUsed = 0;
        }
        pokemon.updateInfo(true);
      }

      const healSound = this.resumeBgm
        ? audioManager.replaceBgmUntilEnd("bw/heal")
        : audioManager.playBgm("bw/heal", false, false);
      if (healSound == null) {
        this.end();
      } else {
        const fallback = setTimeout(() => this.end(), PARTY_HEAL_MAX_WAIT_MS);
        healSound.onEnd(() => {
          clearTimeout(fallback);
          this.end();
        });
      }
    });
    globalScene.arena.playerTerasUsed = 0;
  }

  public override end() {
    // 음악 끝 · 시간 초과 중 먼저 온 것 한 번만
    if (this.ending) {
      return;
    }
    this.ending = true;
    globalScene.ui.fadeIn(500).then(() => super.end());
  }
}
