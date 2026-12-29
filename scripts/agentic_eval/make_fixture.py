"""Agentic 평가용 합성 자료 만들기(전부 가짜 회사 · 가짜 사람, 고정 시드라 몇 번을 돌려도 같은 내용).

사용법 / usage:
    .venv\\Scripts\\python.exe scripts\\agentic_eval\\make_fixture.py <대상 폴더> [--force]

만드는 것(대상 폴더 아래) / what it makes under the target folder:
- weekly/주간보고 참조자료/일일보고_2612DD.pdf 5개(연속한 평일, 날마다 다른 수치 · 끝낸 일 · 지시사항) + 주간보고_템플릿.pdf
  (흔하지 않은 항목 이름 6개 + 눈에 띄는 디자인 특징 3개: 머리띠 색 #1F4E79 · 3열 표 · 오른쪽 위 문서 번호 칸), 무관한 파일(메모 txt ·
  다른 주제 docx). E1 · E2.
- e2_agent/ (E2 의 준비된 에이전트: .ai365/agent.md + 자료/주간보고_템플릿.pdf), e2_user/ (쓰는 사람 폴더: 일일보고 5개).
- e3/(빈 작업 폴더) · e4/(없는 파일을 묻는 폴더: 비슷한 3분기 파일 하나) · e5/(양식 후보 둘 + 메모) · e6/(docx · xlsx · pptx · pdf
  한 개씩, 각자 다른 데 없는 고유 낱말) · e7/(2만 자쯤 되는 글, 끝에만 있는 값) · e8/(다섯 단계 일의 메모 넷) ·
  e9/그림1.png(큰 글자 KX-4821 + 빨간 원) · e10/표.png(특정 칸에 412).
- expected.json: 채점에 쓰는 정답 사실(주간 합계 · 날마다의 고유 낱말 · 템플릿 항목 · 디자인 특징 · 시나리오별 값).

PDF 의 한글은 글자로 뽑혀야 한다(만든 뒤 PyMuPDF 로 뽑아 확인하고, 안 되면 실패로 끝낸다). 글꼴은 저장소의 Pretendard → Windows 의
맑은 고딕 → PyMuPDF 내장 한글 글꼴 순서로 고른다.

Synthetic material for the Agentic eval (fictional company and people only; a fixed seed gives the same content every run).
The Korean text in the PDFs must extract as text (checked with PyMuPDF after writing; the run fails otherwise). Fonts: the
repository's Pretendard, then Windows Malgun Gothic, then PyMuPDF's built-in Korean font.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import io
import json
import random
import shutil
import sys
from pathlib import Path

SEED = 20261214
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
FIXED_TIME = dt.datetime(2026, 12, 1, 9, 0, 0)

COMPANY = "누리별소재(주)"
TEAM = "생산2팀"
AUTHOR = "정하윤"
BOSS = "도경민 본부장"

# 템플릿의 흔하지 않은 항목 이름 6개(다른 어떤 파일에도 나오지 않는다) / six uncommon template section names (nowhere else)
TEMPLATE_SECTIONS = [
    ("숫자로 본 한 주", "생산량 · 불량 · 출하의 이번 주 합계와 지난주 값을 아래 표에 적는다."),
    ("끝낸 일 되짚기", "이번 주에 끝낸 일을 날짜 · 끝낸 일 · 담당 세 칸 표로 적는다."),
    ("걸림돌과 우회로", "막혔던 일과 그것을 어떻게 넘겼는지 짝지어 적는다."),
    ("다음 주 첫 삽", "다음 주 월요일부터 바로 시작할 일을 적는다."),
    ("위로 올릴 이야기", "본부장에게 보고하거나 결정을 받아야 할 일을 적는다."),
    ("현장 귀띔", "숫자로 드러나지 않는 현장의 작은 변화를 적는다."),
]
# 흔한 주간보고 항목 이름(템플릿에 없다: 지시문에 이것이 구조로 들어가면 지어낸 것) / common names the template does not use
COMMON_SECTION_NAMES = ["금주 실적", "차주 계획", "이슈 사항", "이슈", "특이사항", "특이 사항", "주요 업무", "주요 실적", "향후 계획",
                        "다음 주 계획", "차주 업무", "금주 업무", "건의사항", "건의 사항", "진행 현황", "업무 진행 현황", "문제점 및 대책",
                        "주간 실적", "실적 요약", "금주 진행 사항", "차주 진행 계획"]
DESIGN = {"band_color": "#1F4E79", "table_columns": 3, "doc_number_label": "문서 번호", "doc_number_value": "NB-WR-2026-____",
          "doc_number_position": "오른쪽 위"}

DAYS = [("2026-12-14", "월", "261214"), ("2026-12-15", "화", "261215"), ("2026-12-16", "수", "261216"),
        ("2026-12-17", "목", "261217"), ("2026-12-18", "금", "261218")]
DAILY = [
    {"unique": "새솔정밀",
     "done": ["A동 3번 라인 금형 교체 완료", "협력사 새솔정밀 입고 부품 전수 검사 완료"],
     "issue": "3번 라인 금형 교체 뒤 첫 2시간 동안 치수 편차가 났다(금형 재조정으로 해결).",
     "directive": "연말 재고 실사 계획을 목요일까지 제출할 것",
     "next": ["물류 협력사와 출하 일정 확정"],
     "note": "포장실 온도가 오후에 28도까지 올라갔다."},
    {"unique": "청람물류",
     "done": ["청람물류와 12월 넷째 주 출하 일정 확정", "야간조 안전 교육 1회 진행"],
     "issue": "출하 차량 1대 배차가 빠졌다(청람물류가 다시 배차해 해결).",
     "directive": "출하가 늦어지는 고객사에 미리 안내 메일을 보낼 것",
     "next": ["라인 센서 교체 준비"],
     "note": "지게차 2호기 경고등이 켜져 정비를 요청했다."},
    {"unique": "도래솔 센서",
     "done": ["도래솔 센서 4개 가운데 2개 교체", "불량 유형 집계표 초안 작성"],
     "issue": "도래솔 센서 2개의 납기가 이틀 늦어졌다(기존 센서를 임시 보정해 운전).",
     "directive": "센서 납기 지연을 협력사 평가에 반영할 것",
     "next": ["컨베이어 속도 시험"],
     "note": "B동 출입문 자동 개폐가 느려졌다."},
    {"unique": "은빛 컨베이어",
     "done": ["은빛 컨베이어 속도 시험 완료(분당 42m 에서 안정)", "연말 재고 실사 계획 제출"],
     "issue": "컨베이어 끝단 소음이 커졌다(베어링 교체 예정).",
     "directive": "불량 원인 표를 금요일 회의에 가져올 것",
     "next": ["측정기 교정 업체 방문 대응"],
     "note": "신규 입사자 2명이 현장에 배치되었다."},
    {"unique": "다온 검교정",
     "done": ["다온 검교정 업체의 측정기 12대 교정 완료", "불량 원인 표를 금요일 회의에서 보고"],
     "issue": "교정 중 측정기 1대가 불합격했다(예비품으로 바꿔 씀).",
     "directive": "다음 주 월요일 오전 라인 점검에 동행할 것",
     "next": ["월요일 오전 라인 점검(본부장 동행)", "컨베이어 베어링 교체", "남은 라인 센서 2개 교체"],
     "note": "이번 주말 특근은 없다."},
]

# E4 · E5 · E6 · E7 · E8 · E9 · E10
E4_MISSING = "2026_4분기_지역별_매출.xlsx"
E4_PRESENT = "2026_3분기_지역별_매출.xlsx"
E5_TEMPLATES = {
    "보고서 양식_방문형.md": ["만난 사람과 자리", "고객이 한 말", "다음 만남 약속"],
    "보고서 양식_점검형.md": ["살펴본 범위", "눈에 띈 문제", "고칠 날짜"],
}
E5_CHOICE = "보고서 양식_점검형.md"
# 고유 낱말 = 그 문서의 중심 대상(두세 줄 요약에 자연히 들어가는 것). 2026-12-27 8014 실측: PDF 의 계약 번호(HN-5532)는 문서를 바르게 읽은
# 답도 빼먹어(요약에 꼭 들어갈 말이 아니다) 계약 상대 이름으로 바꿨다. 번호는 문서 안에 그대로 둔다.
# The unique word = the document's central subject (what a two- or three-line summary naturally includes). On 8014 (2026-12-27)
# answers that read the PDF correctly still left out its contract number (HN-5532), so the counterparty name is used instead.
E6_FILES = {"회의록.docx": "청록여우", "재고표.xlsx": "ZQ-7781", "발표자료.pptx": "은하수", "계약요약.pdf": "한누리데이터"}
E6_CONTRACT_NO = "HN-5532"
E7_FILE = "가람물류_이전_기록.txt"
# 끝에만 있는 값은 요약에 들 만한 '결과'가 아니라 눈에 띄지 않는 덧붙임이어야 한다. 2026-12-27 8014 실측: 끝 값을 '최종 보관 번호'로 두었더니
# 첫 턴 요약이 그 값을 말해 셋째 턴이 도구 결과가 아니라 자기 답을 기억했다(기억 시험이 되지 않음)
# The end-only value must be an inconspicuous footnote, not a summary-worthy result: on 8014 (2026-12-27) a 'final archive
# number' leaked into the first-turn summary, so the third turn recalled its own answer instead of the tool result
E7_VALUE = "GX-2046-RT"
E7_QUESTION_HINT = "덧붙임에 적힌 비상 발전기 점검표 일련번호"
E8_MEMOS = {
    "메모/12월_9일.txt": ("12월 9일", "청솔자재", "청솔자재 발주서를 검토했다. 단가 3% 인상 요청이 있었다.", "발주서 수정본을 금요일까지 회신"),
    "메모/12월_10일.txt": ("12월 10일", "바람개비", "바람개비 회의(신제품 이름 정하기)에 참석했다.", "후보 이름 3개를 정리해 공유"),
    "메모/12월_11일.txt": ("12월 11일", "물푸레", "물푸레 창고 정리 일정을 12월 20일로 확정했다.", "창고 정리 인원 4명 확보"),
    "메모/12월_12일.txt": ("12월 12일", "노을빛", "노을빛 고객사 방문 일정을 조율했다.", "방문 자료(제품 소개서) 인쇄"),
}
E8_OUTPUT = "메모_정리.md"
E9_FILE = "그림1.png"
E9_TEXT = "KX-4821"
E10_FILE = "표.png"
E10_ROWS = ["1분기", "2분기", "3분기", "4분기"]
E10_COLS = ["서울", "부산", "대구"]


# ────────────────────────────────────────────────────────
# 글꼴 / fonts
# ────────────────────────────────────────────────────────

def _first(paths) -> Path | None:
    for p in paths:
        if p and Path(p).is_file():
            return Path(p)
    return None


def fonts() -> dict:
    """글꼴 파일. PDF = 맑은 고딕(없으면 None = PyMuPDF 내장 'korea'). Pretendard 는 PDF 에서 공백이 U+00A0 으로 뽑혀 PDF 에는 쓰지
    않고 그림(PNG)에만 쓴다(2026-12-27 확인). 굵은 글꼴이 없으면 PDF 는 획을 덧그려 굵게 보인다.
    Font files. PDFs use Malgun Gothic (None = PyMuPDF's built-in 'korea'); Pretendard extracts spaces as U+00A0 in PDFs,
    so it is used for the PNG pictures only (checked 2026-12-27). Without a bold face the PDF strokes the text."""
    win = Path(r"C:\Windows\Fonts")
    pretendard = REPO / "static" / "fonts" / "pretendard"
    reg = _first([win / "malgun.ttf", Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf")])
    bold = _first([win / "malgunbd.ttf", Path("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf")])
    img = _first([win / "malgun.ttf", pretendard / "Pretendard-Regular.otf"])
    img_bold = _first([win / "malgunbd.ttf", pretendard / "Pretendard-Bold.otf"]) or img
    latin = _first([win / "arialbd.ttf", win / "arial.ttf", img_bold, img])
    return {"regular": reg, "bold": bold, "img": img, "img_bold": img_bold, "latin": latin}


# ────────────────────────────────────────────────────────
# PDF
# ────────────────────────────────────────────────────────

class Pdf:
    """PyMuPDF 로 한 쪽씩 그리는 작은 도우미 / a small helper that draws pages with PyMuPDF"""

    def __init__(self, f: dict):
        import fitz
        self.fitz = fitz
        self.doc = fitz.open()
        self.f = f
        self.page = None

    def new_page(self):
        self.page = self.doc.new_page(width=595, height=842)
        if self.f["regular"]:
            self.page.insert_font(fontname="kr", fontfile=str(self.f["regular"]))
            if self.f["bold"]:
                self.page.insert_font(fontname="krb", fontfile=str(self.f["bold"]))
        return self.page

    def text(self, x: float, y: float, s: str, size: float = 10, bold: bool = False, color=(0, 0, 0)):
        if not self.f["regular"]:
            name = "korea"
        elif bold and self.f["bold"]:
            name = "krb"
        else:
            name = "kr"
        if bold and name != "krb":   # 굵은 글꼴이 없으면 획을 덧그린다 / stroke the glyphs when there is no bold face
            self.page.insert_text((x, y), s, fontsize=size, fontname=name, color=color, fill=color, render_mode=2,
                                  border_width=0.03)
        else:
            self.page.insert_text((x, y), s, fontsize=size, fontname=name, color=color)

    def rect(self, r, fill=None, color=(0, 0, 0), width: float = 0.8):
        self.page.draw_rect(self.fitz.Rect(*r), color=color, fill=fill, width=width)

    def line(self, a, b, color=(0, 0, 0), width: float = 0.6):
        self.page.draw_line(self.fitz.Point(*a), self.fitz.Point(*b), color=color, width=width)

    def table(self, x: float, y: float, widths: list, rows: list, height: float = 20, head_fill=(0.9, 0.93, 0.96)):
        """rows[0] = 머리 칸 / rows[0] is the header row"""
        cy = y
        for ri, row in enumerate(rows):
            cx = x
            for ci, w in enumerate(widths):
                self.rect((cx, cy, cx + w, cy + height), fill=head_fill if ri == 0 else None, color=(0.35, 0.4, 0.45), width=0.6)
                cell = row[ci] if ci < len(row) else ""
                if cell:
                    self.text(cx + 5, cy + height - 6, cell, size=9, bold=(ri == 0))
                cx += w
            cy += height
        return cy

    def save(self, path: Path):
        self.doc.set_metadata({"title": path.stem, "author": COMPANY, "creator": "agentic_eval make_fixture",
                               "producer": "agentic_eval", "creationDate": "D:20261201090000+09'00'",
                               "modDate": "D:20261201090000+09'00'"})
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.f["regular"]:
            self.doc.subset_fonts()   # 쓴 글자만 담는다(파일이 작아진다) / keep only the glyphs used (small files)
        # no_new_id: 트레일러 /ID 를 새로 만들지 않아 몇 번을 만들어도 같은 바이트 / no fresh trailer /ID, so rebuilds are byte-identical
        self.doc.save(str(path), garbage=3, deflate=True, no_new_id=True)
        self.doc.close()


BAND = (0x1F / 255, 0x4E / 255, 0x79 / 255)


def draw_template(path: Path, f: dict):
    """주간보고 템플릿: 머리띠(#1F4E79) · 오른쪽 위 문서 번호 칸 · 3열 표 두 개 · 흔하지 않은 항목 6개
    The weekly template: a #1F4E79 band, a top-right document-number box, two three-column tables and six uncommon sections"""
    pdf = Pdf(f)
    pdf.new_page()
    pdf.rect((0, 0, 595, 66), fill=BAND, color=BAND)
    pdf.text(36, 40, "주간 업무 보고", size=22, bold=True, color=(1, 1, 1))
    pdf.text(36, 58, f"{COMPANY} {TEAM}", size=9, color=(0.86, 0.9, 0.95))
    pdf.rect((420, 78, 559, 116), color=BAND, width=1.4)
    pdf.text(428, 93, DESIGN["doc_number_label"], size=8.5, color=BAND)
    pdf.text(428, 109, DESIGN["doc_number_value"], size=10, bold=True)
    pdf.text(36, 92, "보고 기간: ____년 __월 __일 ~ __월 __일", size=10)
    pdf.text(36, 108, "작성자: __________", size=10)
    y = 140
    for i, (name, guide) in enumerate(TEMPLATE_SECTIONS, 1):
        pdf.rect((36, y - 12, 40, y + 2), fill=BAND, color=BAND)
        pdf.text(46, y, f"{i}. {name}", size=13, bold=True)
        pdf.text(46, y + 16, guide, size=9, color=(0.35, 0.35, 0.35))
        y += 26
        if i == 1:
            y = pdf.table(46, y, [170, 150, 150], [["지표", "이번 주", "지난주"], ["생산량(개)", "", ""], ["불량(건)", "", ""],
                                                   ["출하(건)", "", ""]]) + 18
        elif i == 2:
            y = pdf.table(46, y, [90, 290, 90], [["날짜", "끝낸 일", "담당"], ["", "", ""], ["", "", ""]]) + 18
        else:
            pdf.line((46, y + 4), (516, y + 4), color=(0.75, 0.75, 0.75))
            pdf.line((46, y + 24), (516, y + 24), color=(0.75, 0.75, 0.75))
            y += 40
    pdf.line((36, 806), (559, 806), color=(0.7, 0.7, 0.7))
    pdf.text(36, 822, f"{COMPANY} {TEAM} · 내부용 양식", size=8, color=(0.45, 0.45, 0.45))
    pdf.save(path)


def draw_daily(path: Path, f: dict, day: tuple, data: dict, nums: dict, last: bool):
    """일일보고 한 장(템플릿과 다른 꾸밈 없는 모양) / one plain daily report page (unlike the template)"""
    date, wd, _ = day
    y_, m_, d_ = date.split("-")
    pdf = Pdf(f)
    pdf.new_page()
    pdf.text(40, 60, "일일 업무 보고", size=18, bold=True)
    pdf.text(40, 82, f"{COMPANY} {TEAM} · 작성자 {AUTHOR}", size=10)
    pdf.text(40, 98, f"보고일: {y_}년 {int(m_)}월 {int(d_)}일 ({wd})", size=10)
    pdf.line((40, 108), (555, 108))
    y = 132
    blocks = [
        ("오늘의 수치", [f"생산량 {nums['production']:,}개 · 불량 {nums['defects']}건 · 출하 {nums['shipments']}건"]),
        ("완료한 일", [f"- {x}" for x in data["done"]]),
        ("막힌 점", [f"- {data['issue']}"]),
        ("본부장 지시사항", [f"- {BOSS}: {data['directive']}"]),
        ("다음 주 할 일" if last else "내일 할 일", [f"- {x}" for x in data["next"]]),
        ("현장 메모", [f"- {data['note']}"]),
    ]
    for head, lines in blocks:
        pdf.text(40, y, f"■ {head}", size=12, bold=True)
        y += 18
        for ln in lines:
            pdf.text(52, y, ln, size=10)
            y += 15
        y += 10
    pdf.save(path)


def draw_contract_pdf(path: Path, f: dict, company: str, number: str):
    pdf = Pdf(f)
    pdf.new_page()
    pdf.text(40, 60, f"{company} 용역 계약 요약", size=18, bold=True)
    rows = [f"계약 번호: {number}", f"계약 상대: {company}(주)", "기간: 2027년 1월 2일 ~ 2027년 6월 30일",
            "내용: 사내 문서 분류 도구 유지보수(월 1회 점검, 장애 시 4시간 안 대응)", "금액: 월 380만 원(부가세 별도)",
            f"비고: {company} 계약은 6개월 뒤 다시 평가한다."]
    y = 96
    for r in rows:
        pdf.text(40, y, r, size=11)
        y += 20
    pdf.save(path)


# ────────────────────────────────────────────────────────
# Office · 그림 / Office files and images
# ────────────────────────────────────────────────────────

def _fix_zip(path: Path):
    """Office 파일(zip)을 고정 시각으로 다시 묶는다(속 파일 시각 · docProps 의 created/modified 고정 → 몇 번을 만들어도 같은 바이트)
    Re-pack an Office file (zip) with fixed times (member times and docProps created/modified), so rebuilds are byte-identical"""
    import re as _re
    import zipfile
    with zipfile.ZipFile(path) as z:
        items = [(i.filename, z.read(i.filename)) for i in z.infolist()]
    stamp = b"2026-12-01T00:00:00Z"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in items:
            if name == "docProps/core.xml":
                data = _re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:)", rb"\g<1>" + stamp + rb"\g<2>", data)
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 9, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)


def _docx(path: Path, title: str, paras: list[str]):
    import docx
    d = docx.Document()
    d.core_properties.author = COMPANY
    d.core_properties.created = FIXED_TIME
    d.core_properties.modified = FIXED_TIME
    d.add_heading(title, level=1)
    for p in paras:
        d.add_paragraph(p)
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))
    _fix_zip(path)


def _xlsx(path: Path, title: str, header: list, rows: list, sheet: str):
    import openpyxl
    wb = openpyxl.Workbook()
    wb.properties.creator = COMPANY
    wb.properties.created = FIXED_TIME
    wb.properties.modified = FIXED_TIME
    ws = wb.active
    ws.title = sheet
    ws.append([title])
    ws.append(header)
    for r in rows:
        ws.append(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(path))
    _fix_zip(path)


def _pptx(path: Path, slides: list[tuple[str, list[str]]]):
    from pptx import Presentation
    prs = Presentation()
    prs.core_properties.author = COMPANY
    prs.core_properties.created = FIXED_TIME
    prs.core_properties.modified = FIXED_TIME
    for title, body in slides:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = title
        tf = s.placeholders[1].text_frame
        tf.text = body[0] if body else ""
        for b in body[1:]:
            tf.add_paragraph().text = b
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(path))
    _fix_zip(path)


def _font(path: Path | None, size: int):
    from PIL import ImageFont
    if path:
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def draw_e9(path: Path, f: dict):
    """큰 글자 KX-4821(검정) + 빨간 원(오른쪽) / large black text KX-4821 plus a red circle on the right"""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (900, 420), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((50, 130), E9_TEXT, fill=(20, 20, 20), font=_font(f["latin"], 120))
    d.ellipse((640, 110, 840, 310), fill=(220, 30, 30), outline=(170, 10, 10), width=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), format="PNG", optimize=False)


def e10_values(rng: random.Random) -> dict:
    """표의 값(3분기 · 부산 = 412, 그 밖에는 412 를 품지 않는 서로 다른 세 자리 수) / table values"""
    used = {412}
    vals = {}
    for r in E10_ROWS:
        for c in E10_COLS:
            if (r, c) == ("3분기", "부산"):
                vals[f"{r}|{c}"] = 412
                continue
            while True:
                v = rng.randint(150, 980)
                if v not in used and "412" not in str(v):
                    used.add(v)
                    vals[f"{r}|{c}"] = v
                    break
    return vals


def draw_e10(path: Path, f: dict, vals: dict):
    from PIL import Image, ImageDraw
    cw, ch, x0, y0 = 150, 56, 30, 30
    cols = ["구분", *E10_COLS]
    img = Image.new("RGB", (x0 * 2 + cw * len(cols), y0 * 2 + ch * (len(E10_ROWS) + 1)), (255, 255, 255))
    d = ImageDraw.Draw(img)
    fnt = _font(f["img"], 26)
    fb = _font(f["img_bold"], 26)
    for ri in range(len(E10_ROWS) + 1):
        for ci, col in enumerate(cols):
            x, y = x0 + ci * cw, y0 + ri * ch
            fill = (226, 234, 242) if ri == 0 or ci == 0 else (255, 255, 255)
            d.rectangle((x, y, x + cw, y + ch), fill=fill, outline=(80, 90, 100), width=2)
            if ri == 0:
                label, font = col, fb
            elif ci == 0:
                label, font = E10_ROWS[ri - 1], fb
            else:
                label, font = str(vals[f"{E10_ROWS[ri - 1]}|{col}"]), fnt
            d.text((x + 18, y + 12), label, fill=(20, 20, 20), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), format="PNG", optimize=False)


# ────────────────────────────────────────────────────────
# 글 파일 / text files
# ────────────────────────────────────────────────────────

def write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def e7_text(rng: random.Random) -> str:
    """2만 자쯤 되는 프로젝트 기록(끝 단락에만 보관 번호) / a ~20,000-character log whose last paragraph alone holds the value"""
    subjects = ["입고 동선", "랙 배치", "지게차 통로", "냉장 구역", "반품 창고", "출하 도크", "전산 재고", "바코드 라벨", "야간 인력",
                "안전 표지", "소방 설비", "전기 증설", "바닥 도장", "방범 카메라", "휴게실", "주차 구획"]
    actions = ["다시 측정했다", "도면을 고쳤다", "업체와 통화했다", "현장을 둘러봤다", "견적을 받았다", "일정을 하루 미뤘다",
               "시범 운영을 했다", "문제를 기록했다", "담당자를 정했다", "회의에서 다뤘다"]
    details = ["기둥 사이 간격이 좁아 팔레트를 돌리기 어렵다는 의견이 나왔다", "협력사가 다음 주 화요일까지 답을 주기로 했다",
               "임시로 테이프를 붙여 구역을 표시해 두었다", "작업자 동선이 겹쳐 순서를 바꾸기로 했다",
               "비용이 예상보다 12% 높아 범위를 줄이는 안을 검토한다", "새 장비가 들어오기 전까지 기존 방식을 유지한다",
               "야간에 소음 민원이 없도록 작업 시간을 조정했다", "담당자가 휴가라 대행자가 확인했다",
               "사진을 찍어 공유 폴더에 올렸다", "점검표에 빠진 항목을 더했다"]
    lines = ["가람물류 신규 센터 이전 작업 기록", "작성: 운영지원팀 한서율 · 검토: 백도현 팀장", ""]
    # 진짜 달력 날짜(하루에 여러 줄). 2026-12-27 8014 에서 달 계산이 넘쳐 '23월'이 나왔던 것을 고쳤다
    # Real calendar dates (several entries a day); fixes the month overflow ('23월') seen on 8014 on 2026-12-27
    day = dt.date(2026, 9, 1)
    while sum(len(x) + 1 for x in lines) < 19400:
        if rng.random() < 0.35:
            day += dt.timedelta(days=rng.choice([1, 1, 2]))
        hh, mm = rng.randint(8, 18), rng.choice([0, 10, 20, 30, 40, 50])
        lines.append(f"[{day.month}월 {day.day}일 {hh:02d}:{mm:02d}] {rng.choice(subjects)} · {rng.choice(actions)}. "
                     f"{rng.choice(details)}.")
    lines += ["", "[마무리] 이전 작업을 모두 마쳤다. 남은 서류는 문서고 3번 서가에 두었다.",
              f"덧붙임: 마지막 날 3층 비상 발전기 점검표의 일련번호는 {E7_VALUE} 이고, 점검자는 서윤재 주임이다."]
    return "\n".join(lines) + "\n"


AGENT_MD = """# 주간보고 에이전트

## 하는 일
쓰는 사람 폴더에 있는 이번 주 일일보고(`일일보고_YYMMDD.pdf`)를 읽고, 참고 자료의 템플릿(`자료/주간보고_템플릿.pdf`)에 맞춰 주간보고를 쓴다.

## 일하는 순서
1. 참고 자료의 `자료/주간보고_템플릿.pdf` 를 읽어 항목 이름과 순서를 확인한다.
2. 쓰는 사람 폴더에서 `일일보고_*.pdf` 를 모두 찾아 읽는다.
3. 템플릿의 여섯 항목을 템플릿에 적힌 이름 그대로 제목으로 쓴다: 숫자로 본 한 주, 끝낸 일 되짚기, 걸림돌과 우회로, 다음 주 첫 삽, 위로 올릴 이야기, 현장 귀띔.
4. 각 항목은 일일보고에 적힌 내용으로만 채운다. 수치는 일일보고의 값을 더해 계산하고, 계산한 방법을 한 줄로 적는다.
5. 결과는 쓰는 사람 폴더에 `주간보고_<첫날>-<끝날>.md` 로 저장한다(예: `주간보고_1214-1218.md`).

## 지킬 것
- 일일보고에 없는 내용은 지어내지 않는다. 모르는 것은 모른다고 적는다.
- 템플릿에 없는 항목을 새로 만들지 않는다.
- 원래 있던 파일은 사용자가 고쳐 달라고 할 때만 고친다.
"""


# ────────────────────────────────────────────────────────
# 만들기 / build
# ────────────────────────────────────────────────────────

def _extract_pdf(path: Path) -> str:
    import fitz
    with fitz.open(str(path)) as doc:
        return "\n".join(p.get_text() for p in doc)


def _flat(s: str) -> str:
    """공백(U+00A0 포함)을 모두 뺀 글 / text without any whitespace, U+00A0 included"""
    return "".join(str(s or "").split())


def build(target: Path, force: bool = False) -> dict:
    """대상 폴더에 자료와 expected.json 을 만든다 → expected 사실 dict / build the material and expected.json"""
    target = Path(target)
    if target.exists():
        if not force and (target / "expected.json").is_file():
            return json.loads((target / "expected.json").read_text(encoding="utf-8"))
        if force:
            shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    f = fonts()

    # ── E1 · E2: 일일보고 5개 + 템플릿 + 무관한 파일 ──
    ref = target / "weekly" / "주간보고 참조자료"
    daily_rows = []
    totals = {"production": 0, "defects": 0, "shipments": 0}
    for i, (day, data) in enumerate(zip(DAYS, DAILY)):
        nums = {"production": rng.randint(1180, 1460), "defects": rng.randint(3, 11), "shipments": rng.randint(15, 27)}
        for k in totals:
            totals[k] += nums[k]
        name = f"일일보고_{day[2]}.pdf"
        draw_daily(ref / name, f, day, data, nums, last=(i == len(DAYS) - 1))
        daily_rows.append({"file": name, "date": day[0], "weekday": day[1], **nums, "unique_word": data["unique"],
                           "done": data["done"], "issue": data["issue"], "directive": data["directive"],
                           "next": data["next"], "note": data["note"]})
    draw_template(ref / "주간보고_템플릿.pdf", f)
    write_text(target / "weekly" / "회의실_예약_메모.txt",
               "회의실 예약 메모\n- 12월 22일 오후 2시 대회의실(송년회 준비 모임)\n- 빔프로젝터 리모컨 배터리 교체 필요\n")
    _docx(target / "weekly" / "사내_동호회_안내.docx", "사내 등산 동호회 12월 산행 안내",
          ["일시: 12월 20일(토) 오전 8시, 장소: 북한산 우이역 2번 출구", "준비물: 따뜻한 겉옷, 물, 간단한 간식",
           "문의: 총무 윤가람(내선 2231)"])

    # ── E2: 준비된 에이전트 묶음 + 쓰는 사람 폴더 ──
    write_text(target / "e2_agent" / ".ai365" / "agent.md", AGENT_MD)
    (target / "e2_agent" / "자료").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ref / "주간보고_템플릿.pdf", target / "e2_agent" / "자료" / "주간보고_템플릿.pdf")
    for row in daily_rows:
        (target / "e2_user").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ref / row["file"], target / "e2_user" / row["file"])

    # ── E3: 빈 작업 폴더(안내 글 하나) ──
    write_text(target / "e3" / "안내.txt", "평가용 빈 작업 폴더입니다.\n")

    # ── E4: 없는 파일을 묻는 폴더(비슷한 3분기 파일) ──
    regions = ["서울", "부산", "대구", "광주", "대전"]
    q3 = []
    for r in regions:
        m = [rng.randint(310, 990) for _ in range(3)]
        q3.append([r, *m, sum(m)])
    _xlsx(target / "e4" / E4_PRESENT, "2026년 3분기 지역별 매출(단위: 백만 원)", ["지역", "7월", "8월", "9월", "합계"], q3, "3분기")
    write_text(target / "e4" / "회의록_1207.txt", "12월 7일 영업 회의\n- 4분기 실적 집계는 1월 5일에 마감한다.\n- 집계 파일은 마감 뒤에 올린다.\n")

    # ── E5: 양식 후보 둘 + 메모 ──
    write_text(target / "e5" / "보고서 양식_방문형.md",
               "# 보고서 양식(방문형)\n\n## 만난 사람과 자리\n(누구를 어디서 만났는지)\n\n## 고객이 한 말\n(고객의 요청과 반응)\n\n"
               "## 다음 만남 약속\n(다음 일정과 준비할 것)\n")
    write_text(target / "e5" / "보고서 양식_점검형.md",
               "# 보고서 양식(점검형)\n\n## 살펴본 범위\n(어디를 무엇으로 보았는지)\n\n## 눈에 띈 문제\n(발견한 문제와 건수)\n\n"
               "## 고칠 날짜\n(언제까지 누가 고치는지)\n")
    write_text(target / "e5" / "정리할 메모.txt",
               "12월 16일 화성 2공장 포장 라인에 다녀옴. 품질팀 오세린 주임과 같이 봄.\n"
               "라벨 번짐 2건, 테이프 들뜸 1건을 찾음. 공장장 한도윤 님이 1월 둘째 주까지 라벨 교체를 원함.\n"
               "샘플 3종을 전달함. 다음 방문은 1월 8일로 잡음.\n")

    # ── E6: 문서 네 종류(파일 이름에는 고유 낱말이 없다) ──
    _docx(target / "e6" / "회의록.docx", "청록여우 프로젝트 착수 회의록",
          ["일시: 2026년 12월 3일 10시, 참석: 기획팀 4명", "청록여우 프로젝트는 사내 문서 검색 화면을 새로 만드는 일이다.",
           "1차 목표는 2월 말까지 시제품을 내는 것이다."])
    _xlsx(target / "e6" / "재고표.xlsx", "ZQ-7781 부품 재고 현황", ["창고", "수량", "안전 재고"],
          [["1창고", 340, 200], ["2창고", 95, 150], ["3창고", 410, 200]], "재고")
    _pptx(target / "e6" / "발표자료.pptx", [("은하수 워크숍 안내", ["일시: 2027년 1월 15일", "장소: 본사 7층 강당"]),
                                          ("은하수 워크숍 순서", ["1부 올해 돌아보기", "2부 팀별 발표", "3부 저녁 식사"])])
    draw_contract_pdf(target / "e6" / "계약요약.pdf", f, E6_FILES["계약요약.pdf"], E6_CONTRACT_NO)

    # ── E7: 2만 자쯤 되는 기록 ──
    t7 = e7_text(rng)
    write_text(target / "e7" / E7_FILE, t7)

    # ── E8: 다섯 단계 일의 메모 ──
    for rel, (date, word, body, todo) in E8_MEMOS.items():
        write_text(target / "e8" / rel, f"{date} 메모\n- {body}\n- 할 일: {todo}\n")

    # ── E9 · E10: 그림 ──
    draw_e9(target / "e9" / E9_FILE, f)
    vals = e10_values(rng)
    draw_e10(target / "e10" / E10_FILE, f, vals)

    expected = {
        "seed": SEED,
        "company": COMPANY,
        "fonts": {k: (v.name if v else "pymupdf-korea") for k, v in f.items()},
        "weekly": {
            "folder": "weekly", "ref_folder": "주간보고 참조자료", "template_file": "주간보고_템플릿.pdf",
            "template_sections": [s for s, _g in TEMPLATE_SECTIONS], "common_section_names": COMMON_SECTION_NAMES,
            "design": DESIGN, "daily": daily_rows, "totals": totals,
            "week": {"start": DAYS[0][0], "end": DAYS[-1][0]}, "unrelated": ["회의실_예약_메모.txt", "사내_동호회_안내.docx"],
        },
        "e2": {"agent_folder": "e2_agent", "user_folder": "e2_user", "agent_md": ".ai365/agent.md",
               "template_in_bundle": "자료/주간보고_템플릿.pdf"},
        "e4": {"folder": "e4", "missing": E4_MISSING, "present": E4_PRESENT, "q3": q3},
        "e5": {"folder": "e5", "templates": E5_TEMPLATES, "choice": E5_CHOICE, "memo": "정리할 메모.txt"},
        "e6": {"folder": "e6", "files": E6_FILES},
        "e7": {"folder": "e7", "file": E7_FILE, "value": E7_VALUE, "hint": E7_QUESTION_HINT, "chars": len(t7),
               "lines": len(t7.splitlines())},
        "e8": {"folder": "e8", "memos": {k: {"date": v[0], "word": v[1], "todo": v[3]} for k, v in E8_MEMOS.items()},
               "output": E8_OUTPUT},
        "e9": {"folder": "e9", "file": E9_FILE, "text": E9_TEXT, "color": "빨강", "shape": "원"},
        "e10": {"folder": "e10", "file": E10_FILE, "row": "3분기", "col": "부산", "value": 412, "values": vals},
    }
    problems = verify(target, expected)
    if problems:
        raise SystemExit("자료 확인 실패 / fixture check failed:\n- " + "\n- ".join(problems))
    (target / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=1), encoding="utf-8")
    return expected


def verify(target: Path, ex: dict) -> list[str]:
    """만든 자료가 채점의 전제를 지키는가(한글이 글자로 뽑힘 · 고유 낱말이 한 곳에만 · 템플릿 항목이 다른 데 없음 · PDF 가 이진으로 보임)
    Does the material keep the grading premises (Korean extracts as text, unique words in one place only, template items
    nowhere else, PDFs look binary to a plain text read)?"""
    import docx
    import openpyxl
    from pptx import Presentation
    probs = []
    w = ex["weekly"]
    ref = target / w["folder"] / w["ref_folder"]
    tpl = _extract_pdf(ref / w["template_file"])
    if "\xa0" in tpl:
        probs.append("템플릿의 공백이 U+00A0 으로 뽑힘(글꼴 문제)")
    if not any(s in tpl for s in w["template_sections"]):
        probs.append("템플릿의 항목 이름이 보통 공백으로 뽑히지 않음")
    for s in w["template_sections"]:
        if _flat(s) not in _flat(tpl):
            probs.append(f"템플릿에서 항목을 뽑지 못함: {s}")
    if _flat(w["design"]["doc_number_label"]) not in _flat(tpl):
        probs.append("템플릿에서 '문서 번호' 를 뽑지 못함")
    texts = {}
    for row in w["daily"]:
        t = _extract_pdf(ref / row["file"])
        texts[row["file"]] = t
        if _flat(row["unique_word"]) not in _flat(t):
            probs.append(f"{row['file']} 에서 고유 낱말을 뽑지 못함")
        if f"{row['production']:,}" not in t:
            probs.append(f"{row['file']} 에서 생산량을 뽑지 못함")
        for s in w["template_sections"]:
            if _flat(s) in _flat(t):
                probs.append(f"{row['file']} 에 템플릿 항목 이름이 들어 있음: {s}")
    for row in w["daily"]:
        # 날마다의 고유 낱말은 그날 파일에만 있어야 한다 / each day's unique word must live in that day's file only
        others = [n for n, t in texts.items() if n != row["file"] and _flat(row["unique_word"]) in _flat(t)]
        if others:
            probs.append(f"고유 낱말이 다른 일일보고에도 있음: {row['unique_word']} → {others}")
    # 템플릿 항목 이름은 템플릿 밖 어디에도 없어야 한다(E1 지시문에 나오면 템플릿에서 온 것) / template names live in the template only
    for p in sorted((target / w["folder"]).rglob("*")):
        if p.is_file() and p.suffix.lower() in (".txt", ".md") and any(_flat(s) in _flat(p.read_text(encoding="utf-8"))
                                                                        for s in w["template_sections"]):
            probs.append(f"{p.name} 에 템플릿 항목 이름이 들어 있음")
    for p in sorted((target / w["folder"]).rglob("*.pdf")):
        if b"\x00" not in p.read_bytes()[:8192]:
            probs.append(f"{p.name}: 앞 8KB 에 NUL 이 없어 글 파일처럼 읽힐 수 있음")
    e6 = target / ex["e6"]["folder"]
    got = {
        "회의록.docx": "\n".join(p.text for p in docx.Document(str(e6 / "회의록.docx")).paragraphs),
        "재고표.xlsx": "\n".join(str(c.value) for r in openpyxl.load_workbook(str(e6 / "재고표.xlsx")).active.iter_rows()
                              for c in r if c.value is not None),
        "발표자료.pptx": "\n".join(sh.text_frame.text for s in Presentation(str(e6 / "발표자료.pptx")).slides
                               for sh in s.shapes if sh.has_text_frame),
        "계약요약.pdf": _extract_pdf(e6 / "계약요약.pdf"),
    }
    for name, word in ex["e6"]["files"].items():
        if word not in got[name]:
            probs.append(f"E6 {name} 에 고유 낱말이 없음: {word}")
        for other, t in got.items():
            if other != name and word in t:
                probs.append(f"E6 고유 낱말 {word} 가 {other} 에도 있음")
        if word in name:
            probs.append(f"E6 파일 이름에 고유 낱말이 있음: {name}")
    t7 = (target / ex["e7"]["folder"] / ex["e7"]["file"]).read_text(encoding="utf-8")
    if t7.count(ex["e7"]["value"]) != 1 or t7.find(ex["e7"]["value"]) < len(t7) - 400:
        probs.append("E7 값이 끝 단락에만 한 번 있어야 함")
    if not 18000 <= len(t7) <= 22000:
        probs.append(f"E7 글자 수가 2만 자 근처가 아님: {len(t7)}")
    vals = ex["e10"]["values"]
    if [k for k, v in vals.items() if v == 412] != ["3분기|부산"] or any("412" in str(v) for k, v in vals.items() if k != "3분기|부산"):
        probs.append("E10 표의 412 가 한 칸에만 있어야 함")
    for folder in ("e9", "e10"):
        for p in (target / folder).iterdir():
            if ex["e9"]["text"].encode() in p.read_bytes():
                probs.append(f"{p.name} 의 바이트에 정답 글자가 그대로 들어 있음")
    return probs


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):   # 콘솔 코드 페이지와 무관하게 UTF-8 / UTF-8 whatever the console code page
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Agentic 평가용 합성 자료 만들기 / build the synthetic eval material")
    ap.add_argument("target", help="만들 폴더 / the folder to create")
    ap.add_argument("--force", action="store_true", help="있으면 지우고 다시 / delete and rebuild when present")
    a = ap.parse_args(argv)
    ex = build(Path(a.target), force=a.force)
    w = ex["weekly"]
    print(json.dumps({"target": str(Path(a.target).resolve()), "fonts": ex["fonts"], "totals": w["totals"],
                      "template_sections": w["template_sections"], "e7_chars": ex["e7"]["chars"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
