# -*- coding: utf-8 -*-
"""Agentic 6차(2026-12-27) 도구 층 B · L: 문서 읽기(agentic_docs) · 세 경로(서버 폴더 · 내 컴퓨터 폴더 · 묶음 ref_read)의 같은 결과 모양 ·
pages · 다음 범위 · 고지 · 실패 이유(암호 · 가짜 · 빈 · 깨진 · 글자 없음) · 문서 쓰기 거절 · /extract · 그림 도우미(render_pages ·
load_image · thumb) · 따로 띄운 프로세스. 문서는 PyMuPDF · python-docx · openpyxl · python-pptx 로 진짜 한글 파일을 만든다. 실 DB ·
실제 모델 · 네트워크 없음(임시 폴더 · 임시 DB · 가짜 브라우저).

Agentic phase 6 (2026-12-27) tool layer B and L: document reading (agentic_docs), one result shape on all three paths (server
folder, browser folder, bundle ref_read), pages, the next range, the notice, failure reasons (password, fake, empty, broken,
text-less), document-write refusals, /extract, the image helpers (render_pages, load_image, thumb) and the separate process.
Real Korean files are built with PyMuPDF, python-docx, openpyxl and python-pptx. No real DB, model or network."""
import asyncio
import base64
import datetime as dt
import io
import os
import re
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from unittest.mock import patch

import fitz
import httpx
from PIL import Image

from test_agentic_browser import NAME, BrowserCase, docx_bytes
from db_fixture import isolate_db
from app import agentic_browser as ab, agentic_docs as ad, agentic_exec as ax, agentic_store, agentic_tools, agents_chat

PDF_NOTICE = "[문서에서 글자만 뽑았습니다. 표의 칸 구분 · 그림 · 색 · 배치는 들어 있지 않습니다. "


def make_pdf(path: str, pages: int = 5, words: str = "고유어") -> str:
    doc = fitz.open()
    for i in range(1, pages + 1):
        doc.new_page().insert_text((72, 72), f"{i}쪽 {words}-{i:03d}", fontname="korea")
    doc.save(path)
    return path


def make_docx(path: str) -> str:
    import docx
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "머리글 문서번호 DX77"
    d.sections[0].footer.paragraphs[0].text = "바닥글 대외비"
    d.add_heading("주간 보고 양식", level=1)
    d.add_paragraph("첫 문단 고유어 가람누리")
    t = d.add_table(rows=3, cols=3)
    for (r, c), v in {(0, 0): "구분", (0, 1): "목표", (0, 2): "실적", (1, 0): "영업1팀", (1, 1): "1,200", (1, 2): "1,340"}.items():
        t.cell(r, c).text = v
    merged = t.cell(2, 0).merge(t.cell(2, 1))
    merged.text = "합계(병합)"
    t.cell(2, 2).text = "2,540"
    d.add_paragraph("끝 문단 고유어 미르솔")
    d.save(path)
    return path


def make_xlsx(path: str) -> str:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "매출"
    ws.merge_cells("A1:C1")
    ws["A1"] = "월별 매출(병합 제목)"
    ws.append(["월", "금액", "두 배"])
    ws.append(["1월", 100, "=B3*2"])
    ws2 = wb.create_sheet("비용")
    ws2.append(["날짜", "값", "확정"])
    ws2.append([dt.datetime(2026, 12, 1), 3.5, True])
    ws3 = wb.create_sheet("숨김")
    ws3["A1"] = "숨은 값 은하수"
    ws3.sheet_state = "hidden"
    wb.save(path)
    # 수식의 저장된 계산 값(엑셀이 저장할 때처럼 <v>)을 넣는다 / add the cached formula value, as Excel would store it
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    sheet = parts["xl/worksheets/sheet1.xml"].decode("utf-8")
    sheet = re.sub(r"(<f>B3\*2</f>)(<v\s*/>|<v></v>)?", r"\1<v>200</v>", sheet)
    parts["xl/worksheets/sheet1.xml"] = sheet.encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in parts.items():
            z.writestr(n, b)
    return path


def make_pptx(path: str) -> str:
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "첫 슬라이드 제목"
    s1.placeholders[1].text = "본문 고유어 나래온"
    s1.notes_slide.notes_text_frame.text = "발표 메모 다솜"
    s2 = prs.slides.add_slide(prs.slide_layouts[5])
    s2.shapes.title.text = "표 슬라이드"
    tbl = s2.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    for (r, c), v in {(0, 0): "항목", (0, 1): "값", (1, 0): "가", (1, 1): "1"}.items():
        tbl.cell(r, c).text = v
    s3 = prs.slides.add_slide(prs.slide_layouts[5])
    s3.shapes.title.text = "숨긴 슬라이드"
    s3._element.set("show", "0")
    prs.save(path)
    return path


def png_bytes(w: int, h: int, mode: str = "RGB", color=(200, 30, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new(mode, (w, h), color if mode != "1" else 1).save(buf, "PNG")
    return buf.getvalue()


class DocCase(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="ai365 docs (한글) ")))
        self.work = os.path.join(self.root, "자료 폴더")
        os.makedirs(self.work)
        self.pdf = make_pdf(os.path.join(self.work, "보고서.pdf"))
        self.pdf100 = make_pdf(os.path.join(self.work, "백쪽.pdf"), pages=100)
        self.docx = make_docx(os.path.join(self.work, "양식.docx"))
        self.xlsx = make_xlsx(os.path.join(self.work, "실적.xlsx"))
        self.pptx = make_pptx(os.path.join(self.work, "발표.pptx"))

    def p(self, name: str) -> str:
        return os.path.join(self.work, name)


# ────────────────────────────────────────────────────────
# 순수 함수 / pure functions
# ────────────────────────────────────────────────────────

class PdfTests(DocCase):
    def test_the_notice_pages_and_the_next_range_walk_the_whole_document_once(self):
        r = ad.read_document(path=self.pdf100)
        self.assertEqual(r["notice"], PDF_NOTICE + "PDF 100쪽 중 1~100쪽]")
        self.assertEqual((r["kind"], r["units"], r["next"], r["truncated"]), ("pdf", 100, "", False))
        self.assertIn("[1쪽]\n1쪽 고유어-001", r["text"])
        r = ad.read_document(path=self.pdf100, pages="5-7")
        self.assertEqual((r["shown"], r["notice"]), ([5, 6, 7], PDF_NOTICE + "PDF 100쪽 중 5~7쪽]"))
        self.assertIn("고유어-007", r["text"])
        self.assertNotIn("고유어-008", r["text"])
        self.assertEqual(ad.read_document(path=self.pdf100, pages="2,9-10")["shown"], [2, 9, 10])
        seen, pages, rounds = [], None, 0
        while True:                                                     # 작은 상한으로 끝까지 / to the end with a small cap
            r = ad.read_document(path=self.pdf100, pages=pages, max_chars=300)
            seen += re.findall(r"고유어-(\d{3})", r["text"])
            rounds += 1
            if not r["next"]:
                break
            self.assertRegex(r["next"], r'^pages="\d+-100"$')
            pages = r["next"].split('"')[1]
        self.assertEqual(seen, [f"{i:03d}" for i in range(1, 101)])     # 빠짐 · 겹침 없음 / no gaps, no repeats
        self.assertGreater(rounds, 5)
        self.assertIn("(문서가 길어 여기까지 보여 줍니다. 다음 부분은 pages=",
                      ad.format_result(ad.read_document(path=self.pdf100, max_chars=300)))

    def test_password_fake_empty_broken_and_textless_pdfs_fail_with_a_reason(self):
        enc = self.p("암호.pdf")
        doc = fitz.open()
        doc.new_page().insert_text((72, 72), "secret")
        doc.save(enc, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
        blank = self.p("빈쪽.pdf")
        doc = fitz.open()
        doc.new_page().draw_rect(fitz.Rect(10, 10, 100, 100), color=(0, 0, 0))
        doc.save(blank)
        pic = self.p("그림만.pdf")
        doc = fitz.open()
        doc.new_page().insert_image(fitz.Rect(10, 10, 200, 200), stream=png_bytes(40, 40))
        doc.save(pic)
        cases = {enc: ("encrypted", "암호가 걸린 PDF 입니다"), blank: ("no_text", "글자를 찾지 못했습니다(스캔한 문서일 수 있습니다)"),
                 pic: ("no_text", "글자를 찾지 못했습니다"),
                 ax.LocalExecutor(self.work).write("가짜.pdf", "그냥 글입니다")["path"]: ("notdoc", "PDF 파일이 아닙니다(확장자만 .pdf 입니다)"),
                 self._raw("영.pdf", b""): ("empty", "빈 파일입니다(0바이트)"),
                 self._raw("깨짐.pdf", b"%PDF-1.4\n" + os.urandom(200)): ("broken", "PDF 를 열 수 없습니다")}
        for path, (code, words) in cases.items():
            with self.assertRaises(ad.DocError, msg=path) as cm:
                ad.read_document(path=path)
            self.assertEqual(cm.exception.code, code, path)
            self.assertIn(words, str(cm.exception), path)
        for bad in ("0", "9-3", "x", "101", "1-a"):
            with self.assertRaises(ad.DocError) as cm:
                ad.read_document(path=self.pdf100, pages=bad)
            self.assertEqual(cm.exception.code, "bad_pages", bad)
        self.assertIn("100쪽까지", str(self._err(self.pdf100, "101")))

    def _raw(self, name: str, data: bytes) -> str:
        with open(self.p(name), "wb") as f:
            f.write(data)
        return self.p(name)

    def _err(self, path, pages) -> ad.DocError:
        try:
            ad.read_document(path=path, pages=pages)
        except ad.DocError as e:
            return e
        self.fail("DocError 가 없었다 / no DocError")


class OfficeTests(DocCase):
    def test_docx_keeps_order_tables_with_tabs_merges_headers_and_footers(self):
        r = ad.read_document(path=self.docx)
        self.assertTrue(r["notice"].startswith("[워드 문서에서 글자만 뽑았습니다. 표는 칸을 탭으로 나눴고"))
        lines = r["text"].split("\n")
        self.assertEqual(lines[0], "[머리글] 머리글 문서번호 DX77")
        self.assertIn("구분\t목표\t실적", lines)
        self.assertIn("영업1팀\t1,200\t1,340", lines)
        self.assertIn("합계(병합)\t\t2,540", lines)                     # 가로 병합은 빈 칸을 남겨 줄을 맞춘다 / a merge keeps columns
        self.assertLess(lines.index("첫 문단 고유어 가람누리"), lines.index("구분\t목표\t실적"))
        self.assertLess(lines.index("구분\t목표\t실적"), lines.index("끝 문단 고유어 미르솔"))
        self.assertEqual(lines[-1], "[바닥글] 바닥글 대외비")
        noted = ad.read_document(path=self.docx, pages="2")             # 워드는 쪽이 없다 / Word has no pages
        self.assertIn("pages 를 쓰지 않았습니다", noted["notice"])
        r = ad.read_document(path=self.docx, max_chars=60)               # 줄 단위로 이어 읽기 / continue by lines
        self.assertRegex(r["next"], r"^offset=\d+$")
        rest = ad.read_document(path=self.docx, offset=int(r["next"].split("=")[1]))
        self.assertEqual(r["text"] + "\n" + rest["text"], ad.read_document(path=self.docx)["text"])
        self.assertEqual(ad.extract_text(data=docx_bytes("경동 보고서 본문"), name="a.docx"), ("경동 보고서 본문", False))

    def test_xlsx_gives_sheet_headers_tab_rows_cached_formula_values_and_hidden_sheets(self):
        r = ad.read_document(path=self.xlsx)
        self.assertIn("시트 3개 중 1~3번째 · 숨긴 시트 1개 포함", r["notice"])
        self.assertIn("수식은 저장된 계산 값", r["notice"])
        text = r["text"]
        self.assertIn("[시트: 매출]\n월별 매출(병합 제목)\n월\t금액\t두 배\n1월\t100\t200", text)
        self.assertIn("[시트: 비용]\n날짜\t값\t확정\n2026-12-01\t3.5\tTRUE", text)
        self.assertIn("[시트: 숨김] (숨긴 시트)\n숨은 값 은하수", text)
        self.assertEqual(r["hidden"], [3])
        only = ad.read_document(path=self.xlsx, pages="2")
        self.assertEqual((only["shown"], "[시트: 매출]" in only["text"]), ([2], False))

    def test_pptx_gives_slide_headers_titles_tables_notes_and_hidden_slides(self):
        r = ad.read_document(path=self.pptx)
        self.assertIn("슬라이드 3장 중 1~3번째", r["notice"])
        self.assertIn("[슬라이드 1]\n제목: 첫 슬라이드 제목\n본문 고유어 나래온\n[메모] 발표 메모 다솜", r["text"])
        self.assertIn("[슬라이드 2]\n제목: 표 슬라이드\n항목\t값\n가\t1", r["text"])
        self.assertIn("[슬라이드 3] (숨긴 슬라이드)", r["text"])

    def test_broken_encrypted_empty_and_legacy_office_files_fail_with_a_reason(self):
        import docx
        empty = self.p("빈.docx")
        docx.Document().save(empty)
        cases = {("빈.docx", None): "no_text", ("깨짐.docx", b"PK\x03\x04" + os.urandom(64)): "broken",
                 ("암호.xlsx", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64): "encrypted",
                 ("글자.pptx", "그냥 글".encode("utf-8")): "notdoc", ("옛.doc", b"\xd0\xcf"): "unsupported"}
        for (name, data), code in cases.items():
            path = self.p(name)
            if data is not None:
                with open(path, "wb") as f:
                    f.write(data)
            with self.assertRaises(ad.DocError, msg=name) as cm:
                ad.read_document(path=path)
            self.assertEqual(cm.exception.code, code, name)
        self.assertEqual(ad.write_refusal("a.pdf").split(".")[0], "이 형식(")
        self.assertIn("save_pdf", ad.write_refusal("보고서.pdf"))
        self.assertEqual(ad.write_refusal("표.xlsx"), "이 형식(.xlsx)은 고칠 수 없습니다. 글 파일(.md · .html · .txt …)로 만드세요")
        self.assertIsNone(ad.write_refusal("메모.md"))


class IsolationTests(DocCase):
    def test_the_child_process_gives_the_same_result_and_maps_failures(self):
        self.assertTrue(ad.ISOLATE)
        self.assertEqual(ad.read_document_safe(path=self.xlsx, name="실적.xlsx"), ad.read_document(path=self.xlsx))
        with open(self.pptx, "rb") as f:
            data = f.read()
        self.assertEqual(ad.read_document_safe(data=data, name="발표.pptx", pages="2"),
                         ad.read_document(data=data, name="발표.pptx", pages="2"))
        with self.assertRaises(ad.DocError) as cm:
            ad.read_document_safe(data=b"plain", name="가짜.pdf")
        self.assertEqual(cm.exception.code, "notdoc")
        with self.assertRaises(ad.DocError) as cm:
            ad.call_isolated("read_document", timeout=0.01, path=self.pdf100, name="백쪽.pdf")
        self.assertEqual(cm.exception.code, "timeout")
        self.assertEqual(os.listdir(self.work).count("in.bin"), 0)
        self.assertEqual([n for n in os.listdir(tempfile.gettempdir()) if n.startswith("ai365-doc-")], [])


# ────────────────────────────────────────────────────────
# 세 경로가 같은 결과 / one result on all three paths
# ────────────────────────────────────────────────────────

class LocalToolTests(DocCase):
    def setUp(self):
        super().setUp()
        self.session = {"id": "ag_docs", "folder": self.work, "extra_folders": [], "perm_mode": "auto", "rules": []}
        self.settings = {"allowed_folders": [], "deny_commands": [], "budgets": dict(agentic_store.DEFAULT_BUDGETS)}
        self.ex = ax.LocalExecutor(self.work, [self.work])

    def run_tool(self, name, args, session=None):
        return agentic_tools.run_tool(session or self.session, name, args, self.ex, self.settings)

    def test_read_file_reads_documents_with_pages_and_refuses_document_writes(self):
        ok, summary, detail, extra = self.run_tool("read_file", {"path": "보고서.pdf", "pages": "2-3"})
        self.assertTrue(ok, detail)
        self.assertEqual(detail.split("\n")[0], PDF_NOTICE + "PDF 5쪽 중 2~3쪽]")
        self.assertEqual((summary, extra["doc"]["kind"], extra["doc"]["shown"]), ("PDF 2~3쪽 읽음", "pdf", [2, 3]))
        for name, word in (("양식.docx", "가람누리"), ("실적.xlsx", "은하수"), ("발표.pptx", "나래온")):
            ok, _s, detail, _e = self.run_tool("read_file", {"path": name})
            self.assertTrue(ok and word in detail, (name, detail[:200]))
        ok, _s, detail, _e = self.run_tool("read_file", {"path": "옛.hwp"})
        self.assertEqual((ok, detail), (False, "이 형식(.hwp)은 읽을 수 없습니다. .docx · .xlsx · .pptx · .pdf 로 저장한 파일을 주세요"))
        ok, _s, detail, _e = self.run_tool("read_file", {"path": "그림.png"})
        # 6차 L(2단계): 그림은 view_file 로 본다고 안내한다 / phase 6 L (stage 2): the refusal points to view_file
        self.assertEqual((ok, detail), (False, "그림 파일은 read_file 로 읽을 수 없습니다(글자가 아닙니다). view_file 로 그림을 보세요"))
        for tool, args in (("write_file", {"path": "결과.pdf", "content": "%PDF 가짜"}),
                           ("edit_file", {"path": "양식.docx", "old_string": "a", "new_string": "b"})):
            ok, _s, detail, extra = self.run_tool(tool, args)
            self.assertEqual((ok, extra.get("refused"), detail), (False, True, ad.write_refusal(args["path"])), tool)
            ask = {**self.session, "perm_mode": "ask"}
            self.assertIsNone(agentic_tools.classify(ask, tool, args, self.settings))   # 묻지 않고 거절 / refused unasked
        self.assertFalse(os.path.exists(self.p("결과.pdf")))
        ok, _s, detail, _e = self.run_tool("read_file", {"path": "보고서.pdf", "pages": "9"})
        self.assertEqual((ok, detail), (False, "이 문서는 5쪽까지 있습니다(요청: 9)"))

    def test_read_bytes_keeps_read_file_guards_and_caps(self):
        with open(self.pdf, "rb") as f:
            raw = f.read()
        r = self.ex.read_bytes("보고서.pdf")
        self.assertEqual((r["rel"], r["data"], r["size"], r["path"]), ("보고서.pdf", raw, len(raw), os.path.realpath(self.pdf)))
        self.assertEqual(ad.render_pages_safe(r["data"], pages="1"), ad.render_pages(self.pdf, pages="1"))
        with self.assertRaises(ax.ExecError) as cm:
            self.ex.read_bytes("보고서.pdf", max_bytes=100)
        self.assertEqual(str(cm.exception), f"파일이 너무 큽니다(1KB 초과, {len(raw):,}바이트): 보고서.pdf")
        outside = os.path.join(self.root, "밖.png")
        with open(outside, "wb") as f:
            f.write(png_bytes(4, 4))
        with self.assertRaises(ax.OutsideError):
            self.ex.read_bytes(outside)
        self.assertEqual(self.ex.read_bytes(outside, allow_outside=True)["size"], os.path.getsize(outside))
        for bad, words in (("없음.png", "파일이 없습니다"), (".", "폴더입니다")):
            with self.assertRaises(ax.ExecError) as cm:
                self.ex.read_bytes(bad)
            self.assertIn(words, str(cm.exception))
        self.assertEqual(ax.size_text(10 * 1024 * 1024), "10MB")
        self.assertEqual(ax.size_text(int(4.5 * 1024 * 1024)), "4.5MB")

    def test_ref_read_gives_the_same_result_as_read_file(self):
        settings = {"budgets": dict(agentic_store.DEFAULT_BUDGETS)}
        for name, pages in (("보고서.pdf", "2-4"), ("실적.xlsx", "1"), ("양식.docx", None)):
            args = {"path": name, **({"pages": pages} if pages else {})}
            local = self.run_tool("read_file", args)
            ref = agents_chat._ref({"bundle": self.work}, "ref_read", args, settings)
            self.assertEqual(ref[2], local[2], name)                                    # 같은 본문 / the same body
            self.assertEqual(ref[3]["doc"], local[3]["doc"], name)
            self.assertTrue(ref[1].startswith(name + " · "))
        with self.assertRaises(ax.ExecError) as cm:
            agents_chat._ref({"bundle": self.work}, "ref_read", {"path": "가짜.docx"}, settings)
        self.assertNotIn(self.work, str(cm.exception))                                 # 서버 경로를 싣지 않는다 / no server path


class BrowserToolTests(BrowserCase):
    async def test_browser_folders_read_documents_through_read_b64_with_the_same_result(self):
        with tempfile.TemporaryDirectory() as d:
            pdf = make_pdf(os.path.join(d, "a.pdf"))
            xlsx = make_xlsx(os.path.join(d, "b.xlsx"))
            with open(pdf, "rb") as f:
                pdf_b = f.read()
            with open(xlsx, "rb") as f:
                xlsx_b = f.read()
            local = ax.LocalExecutor(d, [d])
            session = {"id": "x", "folder": d, "extra_folders": [], "perm_mode": "auto", "rules": []}
            st = {"budgets": dict(agentic_store.DEFAULT_BUDGETS)}
            want_pdf = agentic_tools.run_tool(session, "read_file", {"path": "a.pdf", "pages": "3-5"}, local, st)
            want_xlsx = agentic_tools.run_tool(session, "read_file", {"path": "b.xlsx"}, local, st)
        b = self.browser(**{"문서/a.pdf": pdf_b, "b.xlsx": xlsx_b})
        s = agentic_store.get_session(self.sid)
        ex = self.ex()
        got = await self.call(agentic_tools.run_tool, s, "read_file", {"path": "문서/a.pdf", "pages": "3-5"}, ex, st)
        self.assertEqual(got[2], want_pdf[2])
        self.assertEqual(got[3]["doc"], want_pdf[3]["doc"])
        got = await self.call(agentic_tools.run_tool, s, "read_file", {"path": "b.xlsx"}, ex, st)
        self.assertEqual(got[2], want_xlsx[2])
        self.assertEqual([p["op"] for p in b.seen], ["read_b64", "read_b64"])
        self.assertEqual(b.seen[0]["args"], {"path": "문서/a.pdf", "max_bytes": ab.B64_MAX_BYTES})
        # 옛 화면(read_b64 를 모른다) · 5MB 넘는 파일 = 브라우저가 /extract 로 뽑은 글, 고지에 사정 / old screens and big files fall back
        b.docs["b.xlsx"] = "[시트: 매출]\n월\t금액"
        b.op_read_b64 = None
        old = await self.call(agentic_tools.run_tool, s, "read_file", {"path": "b.xlsx", "pages": "1"}, ex, st)
        self.assertTrue(old[0], old[2])
        self.assertIn("옛 판이라 브라우저가 뽑은 글을 썼습니다", old[2].split("\n")[0])
        self.assertIn("pages 는 쓰지 못했습니다", old[2].split("\n")[0])
        self.assertIn("월\t금액", old[2])
        del b.op_read_b64
        with patch.object(ab, "B64_MAX_BYTES", 10):
            big = await self.call(agentic_tools.run_tool, s, "read_file", {"path": "b.xlsx"}, ex, st)
        self.assertIn("5MB 가 넘는 파일이라", big[2].split("\n")[0])
        refused = await self.call(agentic_tools.run_tool, s, "write_file", {"path": "x.pdf", "content": "x"}, ex, st)
        self.assertEqual((refused[0], refused[2]), (False, ad.write_refusal("x.pdf")))

    async def test_read_bytes_goes_through_read_b64_with_a_clear_cap(self):
        img = png_bytes(8, 8)
        b = self.browser(**{"그림/a.png": img})
        ex = self.ex()
        r = await self.call(ex.read_bytes, "그림/a.png")
        self.assertEqual((r["rel"], r["data"], r["size"], r["path"]), ("그림/a.png", img, len(img), f"{NAME}/그림/a.png"))
        self.assertEqual(b.seen[-1]["args"], {"path": "그림/a.png", "max_bytes": ab.B64_MAX_BYTES})
        with self.assertRaises(ax.ExecError) as cm:
            await self.call(ex.read_bytes, "그림/a.png", max_bytes=10)
        self.assertEqual(str(cm.exception), "파일이 너무 큽니다(내 컴퓨터 폴더에서는 1KB 까지 읽을 수 있습니다)")
        r = await self.call(ex.read_bytes, "그림/a.png", max_bytes=50 * 1024 * 1024)   # 5MB 위로는 올라가지 않는다 / capped at 5 MB
        self.assertEqual(b.seen[-1]["args"]["max_bytes"], ab.B64_MAX_BYTES)
        with self.assertRaises(ax.ExecError) as cm:
            await self.call(ex.read_bytes, "없음.png")
        self.assertIn("파일이 없습니다", str(cm.exception))

    async def test_extract_uses_the_shared_extractor_and_keeps_its_shape(self):
        with tempfile.TemporaryDirectory() as d:
            with open(make_pptx(os.path.join(d, "p.pptx")), "rb") as f:
                pptx_b = f.read()

        async def post(name: str, data: bytes):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as client:
                return await client.post("/api/agentic/extract", data={"acting_user_id": ""},
                                         files={"file": (name, data, "application/octet-stream")})
        r = (await post("p.pptx", pptx_b)).json()
        self.assertIn("[슬라이드 1]\n제목: 첫 슬라이드 제목", r["text"])
        self.assertEqual(set(r), {"text", "chars", "truncated"})
        r = (await post("깨짐.pdf", b"%PDF-1.4 not really")).json()
        self.assertEqual((r["text"], r["chars"]), ("", 0))
        self.assertIn("PDF", r["error"])


# ────────────────────────────────────────────────────────
# 그림 도우미(L) / the image helpers (L)
# ────────────────────────────────────────────────────────

class ImageTests(DocCase):
    @staticmethod
    def size(png: bytes) -> tuple[int, int]:
        return Image.open(io.BytesIO(png)).size

    def test_render_pages_draws_up_to_four_pages_inside_1600px_and_4mb(self):
        out = ad.render_pages(self.pdf100)
        self.assertEqual([n for n, _ in out], [1, 2, 3, 4])
        for _n, png in out:
            self.assertTrue(png.startswith(b"\x89PNG"))
            self.assertLessEqual(max(self.size(png)), 1600)
            self.assertLessEqual(len(png), ad.RENDER_BYTES)
        self.assertEqual(max(self.size(out[0][1])), 1600)
        self.assertEqual([n for n, _ in ad.render_pages(self.pdf100, pages="5-6")], [5, 6])
        with self.assertRaises(ad.DocError) as cm:
            ad.render_pages(self.pdf100, pages="1-5")
        self.assertEqual(cm.exception.code, "too_many")
        small = ad.render_pages(self.pdf, pages="1", max_bytes=3000)
        self.assertLessEqual(len(small[0][1]), 3000)
        self.assertLess(max(self.size(small[0][1])), 1600)                # 줄여서 다시 그렸다 / redrawn smaller
        with self.assertRaises(ad.DocError) as cm:
            ad.render_pages(b"%PDF-1.4 no", pages=None)
        self.assertEqual(cm.exception.code, "broken")

    def test_load_image_shrinks_keeps_formats_and_refuses_broken_and_bombs(self):
        mime, data = ad.load_image(png_bytes(3000, 2000))
        self.assertEqual((mime, self.size(data)), ("image/png", (1600, 1067)))
        buf = io.BytesIO()
        Image.new("RGB", (800, 600), (10, 120, 200)).save(buf, "JPEG")
        self.assertEqual(ad.load_image(buf.getvalue())[0], "image/jpeg")
        frames = [Image.new("RGB", (50, 40), c) for c in ((255, 0, 0), (0, 255, 0))]
        gif = io.BytesIO()
        frames[0].save(gif, "GIF", save_all=True, append_images=frames[1:])
        mime, data = ad.load_image(gif.getvalue())
        self.assertEqual((mime, self.size(data)), ("image/png", (50, 40)))
        for fmt in ("BMP", "WEBP"):
            b = io.BytesIO()
            Image.new("RGB", (30, 20), (1, 2, 3)).save(b, fmt)
            self.assertEqual(ad.load_image(b.getvalue())[0], "image/png", fmt)
        path = os.path.join(self.work, "그림.png")
        with open(path, "wb") as f:
            f.write(png_bytes(64, 64))
        self.assertEqual(self.size(ad.load_image(path)[1]), (64, 64))
        for data, code in ((b"\x89PNG\r\n\x1a\n" + b"\x00" * 30, "broken"), (b"not an image", "notimage"), (b"", "empty"),
                           (png_bytes(7000, 7000, mode="1"), "too_big")):
            with self.assertRaises(ad.DocError) as cm:
                ad.load_image(data)
            self.assertEqual(cm.exception.code, code)

    def test_thumbnails_and_the_isolated_variants(self):
        mime, b64 = ad.thumb(png_bytes(1200, 900))
        self.assertEqual((mime, self.size(base64.b64decode(b64))), ("image/jpeg", (320, 240)))
        rgba = io.BytesIO()
        Image.new("RGBA", (100, 50), (0, 0, 0, 0)).save(rgba, "PNG")
        self.assertEqual(ad.thumb(rgba.getvalue())[0], "image/png")       # 투명하면 PNG / transparent stays PNG
        with open(self.pdf, "rb") as f:
            raw = f.read()
        self.assertEqual(ad.render_pages_safe(raw, pages="2"), ad.render_pages(raw, pages="2"))
        self.assertEqual(ad.load_image_safe(png_bytes(2000, 100)), ad.load_image(png_bytes(2000, 100)))
        self.assertEqual(ad.thumb_safe(png_bytes(640, 640))[0], "image/jpeg")
        with self.assertRaises(ad.DocError) as cm:
            ad.load_image_safe(b"nope")
        self.assertEqual(cm.exception.code, "notimage")


if __name__ == "__main__":
    unittest.main()
