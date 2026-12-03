<!--
SPDX-FileCopyrightText: 2026 SG
SPDX-License-Identifier: AGPL-3.0-only
-->

# 블서로그 (bseorogue)

이터널 리턴 실험체로 즐기는 로그라이트 웹게임이에요. 큐 잡는 동안 한 판씩!
[무명섬](https://mumeiisland.vercel.app)에서 랭킹을 볼 수 있어요.

- 기획과 정해진 규칙: [docs/기획.md](docs/기획.md)
- 원본에서 바꾼 것: [docs/원본에서-바꾼-것.md](docs/원본에서-바꾼-것.md)

## 바탕이 된 코드
이 게임은 [포켓로그(PokeRogue)](https://github.com/pagefaultgames/pokerogue) v1.12.2.3
(커밋 `7c0881255af5cd51992e513ff93c2f71adbe40e0`, 2026-10-30)을 바탕으로 2026-11-02부터 고친 버전이에요.
포켓로그 코드는 Pagefault Games의 저작물이고 **AGPL-3.0-only** 라이선스를 따라요.
그래서 블서로그 코드도 AGPL-3.0-only로 공개해요. 게임을 웹에서 쓰는 누구나 이 저장소에서 전체 소스를 받을 수 있어요.

포켓몬 그림 · 음악은 이 저장소에 없고, 쓰지 않아요 (포켓로그 그림 · 음악 저장소는 가져오지 않았어요).
한국어 글자는 포켓로그 번역 저장소(AGPL-3.0)의 한국어를 바탕으로 고쳐 쓰고 있어요.
포켓몬 이름 · 기술 이름은 이터널 리턴 실험체 · 스킬로 바꿔 나가는 중이고, 공개 전에 전부 바꿔요.

## 이터널 리턴 리소스
이터널 리턴의 실험체 · 일러스트 · 아이콘 · 폰트 · 사운드는 님블뉴런(Nimble Neuron)의 저작물이에요.
님블뉴런 IP 이용 정책에 따라 비상업 2차 창작으로 쓰고, `assets/er/` 아래에 따로 둬요.
이 리소스에는 AGPL이 적용되지 않아요 (`LICENSES/LicenseRef-NimbleNeuron.txt`).
블서로그는 님블뉴런의 공식 게임이 아니에요.

## 개발
Node.js 24 이상과 pnpm 10이 필요해요.

```bash
pnpm install
pnpm start:dev     # http://localhost:8000
pnpm test
pnpm build         # dist/ 에 배포용 파일
```

### 임시 그림
지금 `assets/` 의 그림 · 소리는 `scripts/placeholder-assets/make.py` 가 만든 단색 임시 그림 · 무음이에요.
포켓로그 그림 저장소에서 파일 이름 · 크기 · 칸 위치만 읽어서 새로 그렸고, 원본 그림은 들어 있지 않아요.
진짜 그림(이터널 리턴 리소스 · SG 그림)을 같은 이름으로 넣으면 그대로 바뀌어요. 다시 만들어도 진짜 그림은 덮어쓰지 않아요.

### 블서로그 규칙 · 데이터 (고칠 곳)
| 고치고 싶은 것 | 파일 |
|---|---|
| 파티 인원 · 클래식 길이 · 팀 전투 · 관장 웨이브 · 리그 구간 | `src/bseorogue.ts` |
| 승격 안내 문구 | `src/data/bseorogue/league.ts` |
| 티어 이름 · 티어별 적 레벨 | `src/data/bseorogue/tiers.ts` |
| 고를 수 있는 실험체 · 코스트 · 종족값 · 무기 | `src/data/bseorogue/roster.ts` 의 `BSEO_PLAYABLE` |
| 스킨 진화 순서 · 레벨 · 역할군 변화 | `src/data/bseorogue/skin-evolution.ts` |
| 스킬 효과(빌려 쓰는 포켓로그 기술) | `src/data/bseorogue/skill-moves.ts` |
| 역할군 상성 | `src/data/bseorogue/roles.ts` |
| 코스트별 종족값 합 · 역할군 기본 모양 | `src/data/bseorogue/stats.ts` |
| 야생동물 · 보스 | `src/data/bseorogue/roster.ts` |
| 마스터즈 · KEL 팀 (리그 · 실험체 · 로고) | 무명섬 관리 화면 → 블서로그 → 팀 (오프라인 기본 팀은 `kel.ts`) |
| 역할군 관장 · 대사 | `src/data/bseorogue/leaders.ts` |
| 지역마다 많이 나오는 역할군 · 동물 비율 | `src/data/bseorogue/regions.ts`, `src/bseorogue.ts` 의 `wildAnimalRate` |
| 임시 그림 | `src/data/bseorogue/placeholder-art.ts` (진짜 그림을 넣으면 `REAL_ART` 에 종 번호 추가) |
| 실험체 그림 · 아이콘 (팬키트) | `python3 scripts/fankit/build_art.py <팬키트 폴더> …` → `assets/er/char/`, `art-manifest.ts` (더하기 방식, `--fresh` 는 새로) |
| 실험체 음성 (스킬 Q W E R · 등장 · 쓰러질 때, 키마다 최대 3개) | `python3 scripts/fankit/build_voice.py <팬키트 폴더> …` → `assets/er/voice/`, `voice-manifest.ts` · 게임 쪽은 `src/data/bseorogue/voice.ts` |
| 실험체 · 스킬 시트 → 게임 데이터 | `docs/sheets/실험체-스킬.xlsx` 를 고친 뒤 `python3 -I -B scripts/er-sheet/import_sheet.py` (→ `src/data/bseorogue/sheet-data.ts`) |
| 실험체 도트 정리 (AI 밑그림 → 80×80 · 15색) | `python3 scripts/er-dot/clean_dot.py <그림> <ER번호>_<스킨>.png [--size S\|M\|L] [--icon]` (규격은 `docs/dot-guide/`) |
| 실험체 도트 나란히 검수 | `python3 scripts/er-dot/lineup.py <폴더> -o lineup.png` (발밑 · 키 등급 선) |
| 3D 모델 렌더 (게임 설치 폴더 → 전투 각도 2D 그림, 12-02~) | SG PC: `E:\er-render\run-eleven.bat` (= `scripts/er-render/run-character.ps1 -Name Eleven`: 고친 AnimeStudio 로 모델 · 동작을 `.glb` 로 꺼내고 블렌더 5.x 로 렌더). 렌더만: `blender -b -P scripts/er-render/render_er.py -- --model <모델.glb> --out <폴더>`. 고친 AnimeStudio 다시 만들기: `bash scripts/er-render/build-animestudio.sh` |
| UI 그림 (창 · 바 · 커서 · 배지, ER 느낌) | `python3 scripts/er-ui/make_ui.py` (색 · 모양은 맨 위 `THEMES` · `TYPE_STYLE`, 글꼴은 npm `galmuri`) |
| 아이템 아이콘 · 보급 상자 · 키 아이콘 · 알 · 실험체 색 | `python3 -I -B scripts/er-ui/make_items.py` (이름 → 모양 규칙은 `draw()`, 한눈에 보기 `docs/item-icons-preview.png`) |
| 마우스로 누르는 칸 (화면마다) | `src/ui/mouse/mouse-screens.ts` (조작 규칙은 `mouse-controller.ts`, 브라우저로 칸 확인은 `scripts/browser-check/mouse_check.py`) |

검사: `pnpm test:silent test/tests/bseorogue` (1웨이브부터 50웨이브 클리어까지 자동으로 돌려 봐요)

### 이터널 리턴 데이터 받기
`scripts/er-data/fetch.mjs` 가 ER 공식 API에서 실험체 스탯 · 아이템 · 이름을 받아요.
키는 `er-key.txt` 에 적어 두고(깃허브에 올리지 않아요) `node scripts/er-data/fetch.mjs` 로 실행해요.
받은 `er-data` 폴더로 `node scripts/er-data/build.mjs <er-data 폴더>` 를 실행하면 `src/data/bseorogue/er-data.ts` 가 새로 만들어져요.

### 무명섬 연결 (랭킹 · 팀)
배포 환경 변수에 무명섬과 같은 `VITE_SUPABASE_URL` · `VITE_SUPABASE_ANON_KEY` (공개 키) 를 넣으면,
판이 끝날 때 닉네임을 적고 무명섬 랭킹에 올릴 수 있어요. 키가 없으면 랭킹 올리기만 건너뛰어요.

## 라이선스
- 코드: AGPL-3.0-only ([LICENSE](LICENSE))
- 원본 포켓로그 문서(`docs/pokerogue-*.md` 등): 각 파일에 적힌 라이선스(CC-BY-NC-SA-4.0 등)
- 이터널 리턴 리소스(`assets/er/`): 님블뉴런 저작물, AGPL 적용 안 됨
