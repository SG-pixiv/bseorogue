# SPDX-FileCopyrightText: 2026 SG
# SPDX-License-Identifier: AGPL-3.0-only
"""
SG가 정할 것 한 파일로 (12-04 SG "내가 정해야하는거 엑셀로 먼저만들어줘 그러면 내가 수정해서 올려줄테니까 그거대로 만들어")

docs/sheets/SG-정할-것-2.xlsx — 시트마다 노란 칸만 SG가 채워요. 빈 노란 칸 = 지금 게임 그대로.
  읽어 주세요 · 한눈에(하나씩 고르는 질문) · 루미 대사 · 무기 모습 효과 · 명칭 정리 · 역할군 상성 · 지역 역할군
  · 이터니티 조건 · 사기 실험체 · 마스터즈 팀 (난이도.xlsx 에서 지금 값 그대로 옮김) · 스킨 진화 (skin_evo.py 와 같은 시트) · 큰 기능 순서
첫 칸(번호 · 열쇠)은 Claude 가 SG 답을 읽을 때 쓰니 고치지 않아요.

쓰는 법:
  python3 -I -B scripts/er-sheet/make_decide.py          만들기 (이미 있으면 멈춰요: SG 답이 지워지니까)
  python3 -I -B scripts/er-sheet/make_decide.py --force  새로 만들기
"""
import re
import sys
from copy import copy
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import difficulty_sheet
import skin_evo

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/sheets/SG-정할-것-2.xlsx"
DIFF = ROOT / "docs/sheets/난이도.xlsx"

F = "맑은 고딕"
thin = Side(style="thin", color="C9CED8")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD_FILL = PatternFill("solid", fgColor="1F2533")
YELLOW = PatternFill("solid", fgColor="FFFF00")
GREY = PatternFill("solid", fgColor="F2F2F2")
HEAD = Font(name=F, size=10, bold=True, color="FFFFFF")
TITLE = Font(name=F, size=13, bold=True)
NORMAL = Font(name=F, size=10)
NOTE = Font(name=F, size=10, color="555555")
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

ROLES = ["탱커", "브루저", "암살자", "평원딜", "스증딜러", "서포터"]
ROLE_KEY = dict(zip(["TANK", "BRUISER", "ASSASSIN", "MARKSMAN", "MAGE", "SUPPORT"], ROLES))


def title(ws, text: str, note: str, width_cols: int) -> None:
    ws["A1"] = text
    ws["A1"].font = TITLE
    ws["A2"] = note
    ws["A2"].font, ws["A2"].alignment = NOTE, WRAP
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width_cols)
    ws.row_dimensions[2].height = 15 * (1 + note.count("\n") + len(note) // 120)


def header(ws, row: int, cols: list[tuple[str, int]]) -> None:
    for c, (h, w) in enumerate(cols, 1):
        cell = ws.cell(row, c, h)
        cell.font, cell.fill, cell.border, cell.alignment = HEAD, HEAD_FILL, BOX, CENTER
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[row].height = 30


def put(ws, row: int, col: int, value, yellow=False, grey=False):
    cell = ws.cell(row, col, value)
    cell.font, cell.border, cell.alignment = NORMAL, BOX, WRAP
    if yellow:
        cell.fill = YELLOW
    elif grey:
        cell.fill = GREY
    return cell


def pick_list(ws, ref: str, options: list[str], strict=False) -> None:
    """칸을 누르면 고르기 목록 (strict=False 면 목록 밖 글도 적을 수 있어요)"""
    text = ",".join(options)
    if len(text) > 250:
        raise ValueError(f"목록이 너무 길어요: {ref}")
    dv = DataValidation(type="list", formula1=f'"{text}"', allow_blank=True, showErrorMessage=strict)
    ws.add_data_validation(dv)
    dv.add(ref)


# ---------------------------------------------------------------- 한눈에
def bseo_value(key: str) -> str:
    src = (ROOT / "src/bseorogue.ts").read_text(encoding="utf-8")
    m = re.search(rf"\n  {key}: ([^,\n]+)", src)
    return m.group(1).strip() if m else "?"


def questions(names: dict[int, str]) -> list[tuple]:
    start = [int(x) for x in re.findall(r"\d+", bseo_value("startUnlocked").split("]")[0])]
    start_names = " · ".join(names.get(c, str(c)) for c in start)
    # (열쇠, 묶음, 정할 것, 지금 게임, 고를 수 있는 것, Claude 추천, 추천 이유)
    return [
        ("guaranteed_throw", "영입", "몇 번째 볼에서 무조건 영입되게 할지", f"{bseo_value('catchGuaranteedThrow')}번째",
         ["2", "3", "4", "5"], "3", "두 번 실패해도 세 번째엔 확정 — 너무 쉽지도 답답하지도 않아요"),
        ("start_balls", "영입", "판을 시작할 때 볼 개수", f"{bseo_value('startBalls')}개", ["1", "2", "3", "4", "5"], "3", "확정 1번만큼"),
        ("reward_balls", "영입", "보상으로 볼이 나올 때 몇 개", f"{bseo_value('ballRewardCount')}개", ["1", "2", "3"], "2", ""),
        ("start_six", "영입", "처음부터 고를 수 있는 6명", start_names, ["그대로", "메모에 적은 6명으로"], "그대로",
         "역할군이 골고루 (11-12 SG 확인)"),
        ("first_release", "공개", "첫 공개 때 고를 수 있는 실험체", "91명 전부 (11-12 엑셀에서 SG 가 91명 다 O)",
         ["91명 전부", "메모에 적은 실험체만"], "91명 전부", "영입 · 보급 상자로 열리니 처음엔 6명만 보여요"),
        ("ball_art", "그림", "볼 그림", "보라색 상자 (코드로 그린 임시 그림)",
         ["그대로", "팬키트 아이템 그림 (메모에 이름)", "Claude 가 도트로 새로"], "Claude 가 도트로 새로",
         "명칭 정리에서 볼 이름이 정해지면 그 모양으로"),
        ("egg_role", "영입", "보급 상자(알)에서 나오는 것", "실험체 (포켓로그 알처럼 몇 웨이브 뒤에 열려요)",
         ["지금대로 (실험체)", "희귀 스킨 · 추가 스킬 쪽", "둘 다"], "둘 다",
         "판 중 영입과 겹치지 않게 — 보급 상자는 '희귀한 것' 이 나오는 곳 (11-12 SG 생각)"),
        ("hisui_sword", "렌더", "히스이 칼 (12-03 '히스이_칼3자루.jpg')", "3번 칼", ["1", "2", "3"], "3", ""),
        ("skill_sheet", "스킬", "스킬 위력 · 확률 · 패시브 (실험체-스킬.xlsx, 이 파일 아님)", "초안 (91명 다 있음)",
         ["지금대로", "실험체-스킬.xlsx 고쳐서 같이 올림"], "", "그 파일이 커서 따로 두었어요"),
        ("battle_bgm", "소리", "전투 · 지역 곡", "게임 파일의 공식 곡 (11-18 넣음)", ["그대로", "메모에 바꿀 곳"], "그대로", ""),
        ("title_screen", "화면", "게임 시작 화면 (로그인 · 전략 창)", "포켓로그 시작 화면에 이름만 블서로그",
         ["그대로", "ER 로비처럼 새로 (시안 먼저)", "나중에"], "ER 로비처럼 새로 (시안 먼저)", "첫인상이라 효과가 커요"),
        ("er_items", "아이템", "이터널 리턴 아이템 (무기 · 옷 · 머리 · 팔 · 다리) 녹이기", "포켓로그 아이템 효과에 ER 이름 · 그림",
         ["그대로", "장비 5칸 만들기 (시안 먼저)", "나중에"], "나중에", "판 규칙이 크게 바뀌어서 다른 걸 정한 뒤가 좋아요"),
        ("test_images", "정리", "공개 저장소의 시험 그림 2장 (eleven-test-preview · test-drone-preview)", "있음 (게임은 안 씀)",
         ["지우기", "두기"], "지우기", "사이트 무게만 늘어요"),
        ("lumi_phase", "루미", "루미 최종 보스 연출 (지금 만드는 중)",
         "체력 줄 → 다 깎이면 '경계 모드 2단계' (리미터 해제: 능력 오름 · 체력 다시 · 곡 바뀜 · 대사)",
         ["Claude 안대로", "메모대로 바꿔 줘"], "Claude 안대로", "포켓로그 최종 보스(2단계) 자리를 루미 것으로"),
        ("mumei_welcome", "무명섬", "새 참가자 환영 안내", "공지 채널에 올라가요 (환영 채널을 정하면 거기)",
         ["그대로", "DM", "둘 다", "안 함"], "DM", "공지 채널이 덜 붐벼요"),
        ("mumei_waitlist", "무명섬", "24명 넘게 받기 · 다 찼을 때 대기 명단", "24명에서 막혀요", ["필요", "필요 없음"], "", ""),
    ]


def add_questions(wb, names) -> None:
    ws = wb.create_sheet("한눈에")
    title(ws, "한눈에 — 하나씩 고르는 질문",
          "· 노란 'SG 답' 칸을 누르면 고를 수 있는 것이 나와요 (목록에 없는 말을 적어도 돼요). 비워 두면 '지금 게임' 그대로예요.\n"
          "· 더 하고 싶은 말은 노란 '메모' 칸에. 첫 칸(열쇠)은 Claude 가 읽을 때 쓰니 고치지 않아요.", 9)
    header(ws, 4, [("열쇠", 15), ("묶음", 8), ("정할 것", 34), ("지금 게임", 34), ("고를 수 있는 것", 30),
                   ("Claude 추천", 18), ("추천 이유", 30), ("SG 답", 20), ("메모", 30)])
    for r, (key, group, what, now, opts, rec, why) in enumerate(questions(names), 5):
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, group)
        put(ws, r, 3, what)
        put(ws, r, 4, now)
        put(ws, r, 5, " / ".join(opts))
        put(ws, r, 6, rec)
        put(ws, r, 7, why)
        put(ws, r, 8, None, yellow=True)
        put(ws, r, 9, None, yellow=True)
        pick_list(ws, f"H{r}", opts)
    ws.freeze_panes = "D5"


# ---------------------------------------------------------------- 루미 대사
LUMI_LINES = [
    ("encounter", "50웨이브 루미가 나올 때",
     "삐빅-! 비정상 접근 감지… 생존자님, 여기까지 오셨네요?$루미, 지금부터 경계 모드예요.$데이터가 과열되기 전에 끝내 드릴게요!"),
    ("phase2", "루미 체력 줄을 다 깎았을 때 (2단계 시작)",
     "앗, 출력이 떨어지고 있어요…!$헤헤, 아직 끝이 아니에요. 리미터 해제!$경계 모드 2단계 — 진심으로 갈게요!"),
    ("defeated", "2단계까지 이겼을 때",
     "삐빅… 시스템 다운… 생존자님, 정말 대단해요.$이번 실험은 생존자님의 승리랍니다! 축하해요!"),
    ("won", "루미에게 졌을 때", "생존자님 데이터는 잘 받아 뒀어요.$다음 실험에서 또 만나요!"),
]


def add_lumi(wb) -> None:
    ws = wb.create_sheet("루미 대사")
    title(ws, "루미 대사 — 최종 보스 (경계 모드)",
          "· 노란 칸에 고친 대사를 적어요. 비우면 Claude 초안 그대로. $ = 다음 장 (한 장에 두 줄쯤).\n"
          "· 말투: 친근한 존댓말 · '삐빅-!' · 상대는 '생존자님'.", 4)
    header(ws, 4, [("열쇠", 12), ("언제 나와요", 30), ("Claude 초안", 60), ("SG 대사", 60)])
    for r, (key, when, line) in enumerate(LUMI_LINES, 5):
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, when)
        put(ws, r, 3, line)
        put(ws, r, 4, None, yellow=True)
        ws.row_dimensions[r].height = 48


# ---------------------------------------------------------------- 무기 모습 효과
FORMS = [
    ("rio", "리오", "화궁 (기본)", "Q 를 쓰면 화궁 ↔ 단궁 (ER 공식 이름)", "화궁이 되면 공격 +1단계 · 단궁이 되면 속도 +1단계 (12-11 SG 스킬 변경안)"),
    ("rio", "리오", "단궁", "", "스피드 +1단계 (SG 12-02 '단궁은 속도 버프')"),
    ("alex", "알렉스", "권총 (기본)", "E 를 쓸 때마다 권총 → 표창 → 톤파 → 양손검 → 권총", "효과 없음 (기본)"),
    ("alex", "알렉스", "표창", "", "치명타 확률 +1단계"),
    ("alex", "알렉스", "톤파", "", "방어 · 스킬 저항 +1단계"),
    ("alex", "알렉스", "양손검", "", "공격 +1단계 · 스피드 -1단계"),
    ("blair", "블레어", "쌍검 (기본)", "Q · W · E 를 쓸 때마다 쌍검 ↔ 양날검", "스피드 +1단계"),
    ("blair", "블레어", "양날검", "", "공격 +1단계"),
    ("haze", "헤이즈", "돌격 소총 (기본)", "(규칙 없음 — 그림도 아직 안 넣음)", "효과 없음 (기본)"),
    ("haze", "헤이즈", "기관단총", "", "스피드 +1단계 · 위력 -10%"),
    ("haze", "헤이즈", "로켓", "", "위력 +30% · 스피드 -1단계"),
]


def add_forms(wb) -> None:
    ws = wb.create_sheet("무기 모습 효과")
    title(ws, "무기 모습 효과 — 스킬을 쓰면 무기가 바뀌는 실험체",
          "· 지금은 그림만 바뀌고 효과는 없어요. 노란 칸에 효과 · 바뀌는 때를 적어요 (비우면 Claude 추천대로 넣어요).\n"
          "· 단계 = 포켓로그 능력 단계 (+1 = 1.5배). 바뀐 모습의 효과는 다음 모습으로 바뀔 때 사라져요.", 8)
    header(ws, 4, [("열쇠", 8), ("실험체", 9), ("무기 모습", 16), ("지금 바뀌는 때", 34), ("Claude 추천 효과", 34),
                   ("SG 효과", 30), ("SG 바뀌는 때", 26), ("메모", 24)])
    for r, (key, who, form, when, rec) in enumerate(FORMS, 5):
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, who)
        put(ws, r, 3, form)
        put(ws, r, 4, when)
        put(ws, r, 5, rec)
        put(ws, r, 6, None, yellow=True)
        put(ws, r, 7, None, yellow=bool(when))
        put(ws, r, 8, None, yellow=True)
    ws.freeze_panes = "D5"


# ---------------------------------------------------------------- 명칭 정리
TERMS = [
    ("ball", "보급상자", "볼 (영입할 때 던지는 것)", "몬스터볼", "영입 신호기",
     "알(보급 상자)과 이름이 거의 같아서 헷갈려요 — 꼭 정해 주세요"),
    ("ball_tiers", "슈퍼볼 · 하이퍼볼 · 로그볼 · 마스터볼", "볼 등급 이름 (보상 · 상점에 거의 안 나옴)", "같음",
     "영입 신호기 II · III · IV · ∞", ""),
    ("egg", "보급 상자", "알 (뽑기 · 몇 웨이브 뒤 열림)", "알", "보급 상자", "ER 보급 상자 그대로가 자연스러워요"),
    ("egg_tiers", "커먼 · 레어 · 에픽 · 레전더리", "보급 상자 등급", "알 등급", "일반 · 희귀 · 영웅 · 전설", "ER 아이템 등급 이름"),
    ("crit", "급소", "'급소에 맞았다!' · 아이템 설명", "급소", "치명타", "ER 말"),
    ("stats", "종족값", "도감 · 실험체 정보", "종족값", "기본 능력치", ""),
    ("level_moves", "자력기", "도감 (레벨로 배우는 스킬)", "자력기", "레벨 스킬", ""),
    ("egg_moves", "추가 스킬", "도감 · 시작 고르기 (알 기술)", "알 기술", "추가 스킬", ""),
    ("candy", "사탕 · 사탕 업그레이드", "시작 고르기 (코스트 줄이기 · 패시브 열기에 쓰는 것)", "사탕", "연구 포인트", ""),
    ("passive_unlock", "패시브 해금", "시작 고르기", "숨겨진 특성 해금", "패시브 열기", ""),
    ("evolution", "진화계보 · 진화", "도감 (스킨 진화)", "진화", "스킨 진화", ""),
    ("ribbon", "클리어 여부", "도감 · 거르기", "리본", "클리어 기록", ""),
    ("luck", "행운", "보상 화면 오른쪽 위", "행운", "행운", "그대로도 괜찮아요"),
    ("pokerus", "감염", "거르기 · 상태 아이콘 (포켓러스)", "포켓러스", "VF 감염", "ER 세계관 말"),
    ("gen_filter", "시즌", "시작 고르기 거르기 칸 (실험체가 다 '1세대' 라 거르는 뜻이 없음)", "세대", "출시 시즌",
     "고르면 Claude 가 실험체마다 출시 시즌을 넣어 진짜로 거르게 해요"),
    ("credit", "크레딧", "돈", "포켓달러", "크레딧", "ER 말 그대로"),
]


def add_terms(wb) -> None:
    ws = wb.create_sheet("명칭 정리")
    title(ws, "명칭 정리 — 아직 포켓몬 느낌이 남은 말 (11-12 시트에서 SG 가 안 정한 것 + 새로 찾은 것)",
          "· 노란 '새 이름' 에 적으면 게임 글 전체에서 바꿔요. 비우면 지금 그대로. 'Claude 추천' 을 그대로 쓰려면 '추천' 이라고만 적어도 돼요.\n"
          "· 11-12 에 SG 가 정한 것(풀죽음 → 스턴 · 바이옴 → 지역 · 성격 → 성향 · 개체값 → 잠재력)은 이미 들어가 있어요.", 7)
    header(ws, 4, [("열쇠", 13), ("지금 게임 글", 26), ("어디에 나와요", 40), ("원래 포켓몬 말", 16),
                   ("Claude 추천", 24), ("새 이름", 22), ("메모 (Claude)", 40)])
    for r, (key, now, where, orig, rec, note) in enumerate(TERMS, 5):
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, now)
        put(ws, r, 3, where)
        put(ws, r, 4, orig)
        put(ws, r, 5, rec)
        put(ws, r, 6, None, yellow=True)
        put(ws, r, 7, note)
    ws.freeze_panes = "C5"


# ---------------------------------------------------------------- 역할군 상성
def role_chart() -> dict[tuple[str, str], float]:
    src = (ROOT / "src/data/bseorogue/roles.ts").read_text(encoding="utf-8")
    out = {}
    for atk, body in re.findall(r"\[Role\.(\w+)\]: \{([^}]*)\}", src.split("const ROLE_CHART")[1].split("};")[0]):
        for dfn, val in re.findall(r"\[Role\.(\w+)\]: ([\d.]+)", body):
            out[(ROLE_KEY[atk], ROLE_KEY[dfn])] = float(val)
    return out


def add_roles(wb) -> None:
    ws = wb.create_sheet("역할군 상성")
    title(ws, "역할군 상성 — 공격하는 역할군(줄)이 맞는 역할군(칸)에게 주는 피해 배율 (지금은 임시)",
          "· 노란 칸 숫자를 고쳐요: 2 = 잘 먹힘 · 1 = 보통 · 0.5 = 잘 안 먹힘 (1.5 · 0.75 도 돼요). 지금 값이 들어 있어요.\n"
          "· 야생동물 · 보스는 상성이 없어요 (늘 1배).", 8)
    header(ws, 4, [("공격 ↓ / 맞는 →", 16), *((r, 11) for r in ROLES), ("메모", 30)])
    chart = role_chart()
    for i, atk in enumerate(ROLES, 5):
        put(ws, i, 1, atk, grey=True).font = Font(name=F, size=10, bold=True)
        for j, dfn in enumerate(ROLES, 2):
            cell = put(ws, i, j, chart.get((atk, dfn), 1), yellow=True)
            cell.alignment = CENTER
        put(ws, i, 8, None, yellow=True)
    dv = DataValidation(type="decimal", operator="between", formula1="0", formula2="4", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("B5:G10")
    ws.cell(12, 1, "약점 수 (이 칸 역할군을 2배로 때리는 역할군)").font = NOTE
    ws.cell(12, 1).alignment = WRAP
    ws.row_dimensions[12].height = 30
    for j in range(2, 8):
        col = get_column_letter(j)
        c = ws.cell(12, j, f'=COUNTIF({col}5:{col}10,">1")')
        c.font, c.alignment = NOTE, CENTER


# ---------------------------------------------------------------- 지역 역할군
REGION_KO = {
    "alley": "골목길", "archery": "양궁장", "stream": "개울", "forest": "숲", "uptown": "고급 주택가", "harbor": "항구",
    "pond": "연못", "beach": "모래사장", "temple": "절", "gasStation": "주유소", "warehouse": "창고", "school": "학교",
    "factory": "공장", "fireStation": "소방서", "cemetery": "묘지", "police": "경찰서", "chapel": "성당", "hospital": "병원",
    "lab": "연구소", "barge": "바지선", "hotel": "호텔",
}


def add_regions(wb) -> None:
    ws = wb.create_sheet("지역 역할군")
    title(ws, "지역 역할군 — 지역마다 3배 자주 나오는 역할군 (지금은 초안)",
          "· 노란 칸에서 역할군을 골라요 (0 ~ 2개, '골고루' = 없음). 비우면 지금 그대로.", 6)
    header(ws, 4, [("열쇠", 13), ("지역", 12), ("지금 역할군", 22), ("SG 역할군 1", 14), ("SG 역할군 2", 14), ("메모", 30)])
    src = (ROOT / "src/data/bseorogue/regions.ts").read_text(encoding="utf-8")
    rows = re.findall(r"\n  (\w+): \[([^\]]*)\], // (\S+)", src)
    for r, (key, roles, _) in enumerate(rows, 5):
        now = " · ".join(ROLE_KEY[x] for x in re.findall(r'"(\w+)"', roles)) or "골고루"
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, REGION_KO.get(key, key))
        put(ws, r, 3, now)
        put(ws, r, 4, None, yellow=True)
        put(ws, r, 5, None, yellow=True)
        put(ws, r, 6, None, yellow=True)
    pick_list(ws, f"D5:E{4 + len(rows)}", [*ROLES, "골고루"], strict=True)
    ws.freeze_panes = "C5"


# ---------------------------------------------------------------- 난이도.xlsx 시트 옮기기
def copy_sheet(src, wb, name: str):
    """값 · 칸 모양 · 너비 · 합친 칸 · 고르기 목록까지 (다른 파일로)"""
    ws = wb.create_sheet(name)
    for row in src.iter_rows():
        for c in row:
            if c.__class__.__name__ == "MergedCell":
                continue
            d = ws.cell(c.row, c.column, c.value)
            if c.has_style:
                d.font, d.fill, d.border = copy(c.font), copy(c.fill), copy(c.border)
                d.alignment, d.number_format = copy(c.alignment), c.number_format
    for key, dim in src.column_dimensions.items():
        ws.column_dimensions[key].width = dim.width
    for key, dim in src.row_dimensions.items():
        if dim.height:
            ws.row_dimensions[key].height = dim.height
    for rng in src.merged_cells.ranges:
        ws.merge_cells(str(rng))
    for dv in src.data_validations.dataValidation:
        new = DataValidation(type=dv.type, formula1=dv.formula1, formula2=dv.formula2, operator=dv.operator,
                             allow_blank=dv.allow_blank, showErrorMessage=dv.showErrorMessage)
        ws.add_data_validation(new)
        for rng in dv.sqref.ranges:
            new.add(str(rng))
    ws.freeze_panes = src.freeze_panes
    return ws


# ---------------------------------------------------------------- 큰 기능 순서
FEATURES = [
    ("endless", "블서로그", "무한 모드", "없음 (클래식 50웨이브만)", "중간"),
    ("restricted_zone", "블서로그", "금지구역 규칙 (몇 턴 안에 끝내기 · 지역이 막힘 등)", "안내 방송만 (10 · 20 · 30웨이브)", "중간"),
    ("mutant_wild", "블서로그", "변이체 야생동물 (게임 파일에 변이 까마귀 등이 있어요)", "없음", "작음 (렌더는 같은 방법)"),
    ("rival", "블서로그", "라이벌 (판마다 몇 번 만나는 실험체)", "없음", "중간"),
    ("weather", "블서로그", "날씨 (비 · 모래바람 · 맑음 — 게임 날씨처럼)", "꺼 둠 · 낮/밤은 배경 색만", "작음"),
    ("party_size", "블서로그", "파티 4명 이상 · 50웨이브보다 길게", "3명 · 50웨이브", "작음 (숫자) + 밸런스"),
    ("cost2", "블서로그", "2코스트 이상 실험체 (센 실험체는 코스트를 더 내야 고름)", "전부 1코스트", "작음 + 밸런스"),
    ("skill_effects", "블서로그", "스킬 효과를 블서로그식으로 (지금은 포켓로그 기술 연출 + 시트 효과 칸)", "초안", "큼"),
    ("team_art", "블서로그", "마스터즈 · KEL 팀 그림 (SG 12-04: 나중에)", "글자 카드", "중간"),
    ("skin_render", "블서로그", "스킨 진화마다 렌더 그림 (진화하면 모습이 바뀜)", "기본 스킨 한 벌", "큼 (PC 렌더 3~4시간, 사이트 +130MB)"),
    ("sd_art", "블서로그", "전투 그림 (SD) — SG 가 그린다고 한 것", "SG 가 나중에 (11-16)", "—"),
    ("mumei_start_alert", "무명섬", "내전 시작 알림 (디스코드)", "없음", "작음"),
    ("mumei_team_post", "무명섬", "팀 편성 자동 공지", "없음", "작음"),
    ("mumei_draft_overlay", "무명섬", "드래프트 OBS 오버레이", "없음", "중간"),
    ("mumei_export", "무명섬", "기록 내보내기 (CSV · 엑셀)", "없음", "작음"),
]


def add_features(wb) -> None:
    ws = wb.create_sheet("큰 기능 순서")
    title(ws, "큰 기능 순서 — 기획에 '나중' 으로 적힌 것",
          "· 노란 '순서' 에 1, 2, 3 … (먼저 할 것부터) 또는 '나중' · '안 함'. 비우면 Claude 가 묻지 않고 그대로 둬요.", 7)
    header(ws, 4, [("열쇠", 18), ("어디", 9), ("기능", 46), ("지금", 30), ("크기 (Claude 생각)", 24), ("순서", 10), ("메모", 30)])
    for r, (key, where, what, now, size) in enumerate(FEATURES, 5):
        put(ws, r, 1, key, grey=True)
        put(ws, r, 2, where)
        put(ws, r, 3, what)
        put(ws, r, 4, now)
        put(ws, r, 5, size)
        put(ws, r, 6, None, yellow=True)
        put(ws, r, 7, None, yellow=True)
    pick_list(ws, f"F5:F{4 + len(FEATURES)}", [*(str(i) for i in range(1, 11)), "나중", "안 함"])
    ws.freeze_panes = "D5"


# ---------------------------------------------------------------- 읽어 주세요
SHEETS = [
    ("한눈에", "하나씩 고르는 질문 16개 (영입 · 그림 · 시작 화면 · 무명섬 …)", "H5:H40"),
    ("루미 대사", "최종 보스 루미 대사 4장면 (Claude 초안 있음)", "D5:D8"),
    ("무기 모습 효과", "리오 · 알렉스 · 블레어 · 헤이즈 무기마다 효과", "F5:G15"),
    ("명칭 정리", "아직 포켓몬 느낌이 남은 말 16개", "F5:F20"),
    ("역할군 상성", "역할군끼리 피해 배율 (지금 값이 들어 있어요 — 고친 것만 바뀜)", None),
    ("지역 역할군", "지역 21곳마다 자주 나오는 역할군", "D5:E25"),
    ("이터니티 조건", "이터니티 승급 조건 고르기 (O, 난이도.xlsx 에서 옮김)", "E5:E14"),
    ("사기 실험체", "팀 전투 자리에 나오는 영입 불가 보스 실험체 (비어 있으면 아무나)", "A5:A30"),
    ("마스터즈 팀", "관장 웨이브에 나오는 팀 (지금 임시 6팀)", None),
    ("스킨 진화", "실험체마다 진화 스킨 · 레벨 · 역할군 (스킨-진화.xlsx 와 같은 시트)", None),
    ("큰 기능 순서", "나중에 만들 큰 기능 · 무명섬 기능 순서", "F5:F19"),
]


def add_readme(wb) -> None:
    ws = wb.active
    ws.title = "읽어 주세요"
    lines = [
        ("SG 가 정할 것 (12-04)", TITLE),
        ("· 노란 칸만 채우면 돼요. 빈 노란 칸 = 지금 게임 그대로. 다 채우지 않아도 괜찮아요.", NORMAL),
        ("· 노란 칸 대부분은 누르면 고를 수 있는 것이 나와요. 목록에 없는 말을 적어도 돼요.", NORMAL),
        ("· 회색 첫 칸(열쇠)은 Claude 가 답을 읽을 때 써요. 고치지 않아요.", NORMAL),
        ("· 예: '한눈에' 시트 guaranteed_throw 줄의 'SG 답' 에 4 → 네 번째 볼에서 무조건 영입. '명칭 정리' crit 줄 '새 이름' 에 '치명타' → 게임 글의 '급소' 가 전부 '치명타'.", NORMAL),
        ("· 다 고치면 이 파일을 채팅에 올려 주세요. Claude 가 답대로 게임에 넣고, 이상한 칸이 있으면 먼저 물어봐요.", NORMAL),
        ("", NORMAL),
    ]
    for i, (t, f) in enumerate(lines, 1):
        ws.cell(i, 1, t).font = f
    r0 = len(lines) + 1
    for c, (h, w) in enumerate([("시트", 16), ("무엇을 정해요", 70), ("채운 칸", 10)], 1):
        cell = ws.cell(r0, c, h)
        cell.font, cell.fill, cell.border, cell.alignment = HEAD, HEAD_FILL, BOX, CENTER
        ws.column_dimensions[get_column_letter(c)].width = w
    for i, (name, what, rng) in enumerate(SHEETS, r0 + 1):
        put(ws, i, 1, name)
        put(ws, i, 2, what)
        put(ws, i, 3, f"=COUNTA('{name}'!{rng})" if rng else "—").alignment = CENTER
    ws.column_dimensions["A"].width = 16


def main() -> None:
    if OUT.exists() and "--force" not in sys.argv:
        sys.exit(f"{OUT.relative_to(ROOT)} 가 이미 있어요 (SG 답이 지워지니 멈춤). 새로 만들려면 --force")
    names, _roles = difficulty_sheet.characters()
    wb = Workbook()
    add_readme(wb)
    add_questions(wb, names)
    add_lumi(wb)
    add_forms(wb)
    add_terms(wb)
    add_roles(wb)
    add_regions(wb)
    diff = load_workbook(DIFF)
    for name in ("이터니티 조건", "사기 실험체", "마스터즈 팀"):
        copy_sheet(diff[name], wb, name)
    skin_evo.add_evo_sheet(wb, "스킨 진화", skin_evo.main_rows(), skin_evo.sheet_values())
    add_features(wb)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"{OUT.relative_to(ROOT)}: 시트 {len(wb.sheetnames)}개 — {', '.join(wb.sheetnames)}")


if __name__ == "__main__":
    main()
