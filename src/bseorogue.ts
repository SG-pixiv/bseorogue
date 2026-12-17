/*
 * SPDX-FileCopyrightText: 2026 SG
 * SPDX-License-Identifier: AGPL-3.0-only
 */

/**
 * 블서로그 규칙 (포켓로그에서 바꾼 것들을 한곳에 모아 둬요)
 * 숫자를 바꾸면 게임 전체에 적용돼요. 자세한 기획은 docs/기획.md
 */
export const BSEO = {
  /** 게임 버전 (랭킹에 같이 올라가요. 큰 밸런스 패치 때 올려요) */
  version: "0.1.0",
  /** 파티 최대 인원 (포켓로그 6) */
  partyMax: 3,
  /**
   * 적을 잡았을 때 싸우지 않은 뒤 실험체(쓰러지지 않은)가 받는 경험치 비율 (싸운 실험체 몫 대비). 0 = 포켓로그 그대로(싸운 실험체만).
   * 12-17 SG "실험체잡을시 3명이 경험치를 어느정도 공유하게해야겠는데": 한 판 이어하기 자동 전투에서 경험치가 앞 한 명에게만 가서
   * 18웨이브에 앞 Lv13 · 뒤 Lv6 ~ 7 → 리더 3명 팀을 혼자 상대하다 끝났어요. 경험치 나눔(휴대용 생성기)은 한 개에 0.2 씩 더해요
   * (합쳐서 싸운 실험체 몫까지). 12-18 한 판 이어하기 비교 (12파티 × 2판, docs 4-48): 0 → 평균 16.2웨이브 · 30% 17.2 ·
   * 50% 19.4 · 100% 27.2 (18웨이브 넘김 5 → 6 → 8 → 14판, 루미 도착 0 → 1 → 1 → 3판) → 100% (셋이 똑같이)
   */
  benchExpShare: 1,
  /** 클래식 마지막 웨이브 (포켓로그 200). 이 웨이브가 최종 보스예요 */
  classicFinalWave: 50,
  /** 1:1 싱글 배틀만 (포켓로그는 더블 배틀이 섞여요) */
  singleBattlesOnly: true,
  /**
   * 판 중 영입(포획). 11-12 SG: 볼은 한 종류, 일정 횟수가 되면 무조건 잡히고, 잡은 실험체는 다음 판부터 고를 수 있게 해금.
   * 보급 상자(알 뽑기)는 그대로 (src/data/bseorogue/catch.ts)
   */
  allowCatch: true,
  /**
   * 실패가 쌓여 이 번째로 던지는 볼은 반드시 잡혀요 (판 전체에서 이어지고, 잡으면 처음부터). 0 = 끔.
   * SG 12-04 엑셀: "확률을 만들고싶은데 기존 포켓로그의 몬스터볼 확률을 따라가는게 좋아보임" → 끔 (포켓로그 확률만)
   */
  catchGuaranteedThrow: 0,
  /** 판을 시작할 때 볼 개수 · 보상으로 볼이 나올 때 개수 (SG 12-04 엑셀: 보상 3개) */
  startBalls: 3,
  ballRewardCount: 3,
  /**
   * 처음부터 고를 수 있는 실험체 (ER 번호). 나머지는 판 중에 잡거나 보급 상자에서 얻으면 열려요.
   * 일레븐 · 유키 · 쇼이치 · 나딘 · 혜진 · 레니 (처음 직접 고른 시작 6명). 예전 저장에서 이미 열린 실험체는 그대로예요.
   */
  startUnlocked: [30, 11, 18, 6, 12, 69] as readonly number[],
  /** 클래식만 (새 게임에서 모드 고르기 없이 바로 클래식) */
  classicOnly: true,
  /** 포켓로그 최종 보스(무한다이노) 2단계 연출. 블서로그는 끄고 루미 연출(lumiFinale)을 써요 */
  pokerogueFinale: false,
  /** 루미(경계 모드) 최종 보스 2단계 연출 (12-04, src/data/bseorogue/lumi-finale.ts) */
  lumiFinale: true,
  /** 시작 화면을 이터널 리턴 로비처럼 (12-10, src/data/bseorogue/lobby.ts) */
  lobbyTitle: true,
  /** 메뉴 '설정' · 로비 톱니를 블서로그 설정 창으로 (12-10, src/ui/settings/bseo-settings-ui-handler.ts) */
  settingsWindow: true,
  /** 실험체 고르는 화면을 ER 선택 화면처럼: 발판 · 무기 칩 · 스킬 아이콘 줄 (12-10, src/data/bseorogue/pick-card.ts) */
  pickCard: true,
  /**
   * 3D 렌더 실험체의 서 있기를 한 장으로 (12-10 SG "전투시에도 너무 두리번거리고 떨리는 느낌 — 그냥 가만히").
   * 서 있기 동작 첫 장만 쓰고, 공격 · 스킬 · 쓰러짐 동작은 그대로 (render-art.ts buildBseoRenderAnims)
   */
  stillIdle: true,
  /** 쓰러지면 아래로 내려가지 않고 그 자리에서 흐려져요 (12-10, src/phases/faint-phase.ts) */
  fadeFaint: true,
  /** 등장 · 교체를 몬스터볼 대신 하이퍼루프 순간이동으로 (12-10, src/data/bseorogue/hyperloop.ts) */
  hyperloopEntry: true,
  /** 원거리 실험체 투사체 (총알 · 화살 · 던지는 무기 · 빛 구슬, 12-10, src/data/bseorogue/projectile.ts) */
  projectiles: true,
  /**
   * 팀 전투 자리 (팀마다 실험체 3명, 무명섬 관리 화면에서 정해요).
   * 11-19 부터 티어마다 사기 실험체(영입 불가 보스) · 마스터즈 팀 · KEL 팀 중 무엇이 나올지 달라요
   * (난이도 시트 '팀 전투 자리' → src/data/bseorogue/difficulty.ts)
   */
  teamWaves: [5, 15, 25, 35, 45],
  /**
   * 판 안 승단: fromWave 부터 그 리그예요. 마스터즈 구간의 팀 전투는 마스터즈 팀, 그다음은 KEL 팀
   * (src/data/bseorogue/league.ts)
   */
  leagues: [
    { key: "masters", name: "마스터즈", fromWave: 1 },
    { key: "kel", name: "KEL", fromWave: 21 },
    { key: "final", name: "KEL 결승", fromWave: 41 },
  ],
  /** 관장 웨이브: 마스터즈 팀이 나와요 (11-19 부터, 난이도 시트 '마스터즈 팀' → src/data/bseorogue/leaders.ts) */
  leaderWaves: [8, 18, 28, 38, 48],
  /**
   * 리더 웨이브 바로 앞(X7 보상 다음)에 파티 전체 회복 (10웨이브마다 하는 회복과 같음: 체력 · 상태 · PP, 쓰러진 실험체도).
   * 12-18 SG "리더앞에 힐을넣자": 한 판 이어하기 자동 전투에서 깎인 체력 · 쓰러진 채로 리더에 들어가 8 · 18 · 28 에서 끝났어요
   */
  leaderHeal: true,
  /** 일반 웨이브에서 동물이 나올 확률 (나머지는 실험체) */
  wildAnimalRate: 0.25,
  /** 미스터리 인카운터 (포켓몬 이야기라 꺼 둬요) */
  mysteryEncounters: false,
  /** 무명섬 (랭킹 · 소식 · 피드백) */
  mumeiUrl: import.meta.env.VITE_MUMEI_URL || "https://mumeiisland.vercel.app",
  /** 소스 코드 (AGPL-3.0: 게임을 쓰는 누구나 받을 수 있어야 해요) */
  sourceUrl: import.meta.env.VITE_GITHUB_URL || "https://github.com/SG-pixiv/bseorogue",
} as const;
