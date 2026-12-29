# -*- coding: utf-8 -*-
"""Agentic 6차(2026-12-27) 도구 층 N: save_pdf(HTML · 마크다운 · 글 → PDF). 마크다운 변환 · CSS 풀기와 경고(flex · position · float ·
var · rgba · hsl · @media print · page-break-before · 일부만 % 인 표) · 한글 글꼴 · 바깥 자원 막기 · 같은 폴더 그림 · 세 종류 세션(서버 폴더 ·
내 컴퓨터 폴더 · 에이전트 대화)의 쓰기 판정과 산출물 기록 · git 변경에 잡히는지. 실 DB · 실제 모델 · 네트워크 없음.

Agentic phase 6 (2026-12-27) tool layer N: save_pdf (HTML, Markdown or text → PDF). Markdown conversion, CSS rewriting and
warnings, the Korean font, blocked outside resources, same-folder images, permission and output records on all three session
kinds (server folder, browser folder, agent chat) and git changes. No real DB, model or network."""
import asyncio
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import fitz

from test_agentic_browser import FakeModel, NAME, BrowserCase, stream_via_calls
from test_agents_chat import BASE, FOLDER, ChatCase
from db_fixture import isolate_db
from app import agentic_browser as ab, agentic_docs as ad, agentic_exec as ax, agentic_runner as runner, agentic_store, agentic_tools
from app import agents_chat

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>주간 보고</title><style>
:root { --band: #1F4E79; }
.band { background-color: var(--band); color: #fff; padding: 8pt; font-size: 16pt; }
.soft { background-color: rgba(31, 78, 121, 0.25); }
.red { color: hsl(0, 100%, 40%); }
.row { display: flex; gap: 8px; }
.pin { position: absolute; top: 0; right: 0; }
.side { float: right; }
.card { border-radius: 6px; box-shadow: 0 1px 2px #999; }
.new { page-break-before: always; }
@media print { .only-print { color: #0a0; } }
@font-face { font-family: Fancy; src: url(https://fonts.example/f.woff2); }
@import url("https://cdn.example/x.css");
</style><link rel="stylesheet" href="https://cdn.example/remote.css"><script>document.write('x')</script></head><body>
<div class="band">주간 업무 보고 (12월 넷째 주)</div>
<p class="soft">매출 12% 증가: WR-2026-52 [확정]</p>
<table><tr><th style="width:20%">항목</th><th>내용</th><th style="width:15%">비고</th></tr>
<tr><td>영업</td><td>신규 고객 3곳</td><td>-</td></tr></table>
<div class="row"><div class="card">상자 하나</div><div class="pin">고정</div><div class="side">옆</div></div>
<p class="new">다음 쪽 문단</p>
<img src="https://img.example/remote.png" alt="원격"><img src="차트.png" alt="차트"><img src="없는.png"><img src="../밖.png">
</body></html>"""


def pdf_text(data: bytes) -> str:
    with fitz.open("pdf", data) as d:
        return "".join(p.get_text() for p in d)


def pdf_images(data: bytes) -> int:
    with fitz.open("pdf", data) as d:
        return sum(len(p.get_images()) for p in d)


def png(w=60, h=40) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, w, h), 0)
    pix.set_rect(pix.irect, (200, 30, 30))
    return pix.tobytes("png")


class MarkdownTests(unittest.TestCase):
    def test_markdown_covers_headings_lists_tables_code_quotes_links_and_escapes_html(self):
        md = ("# 제목 하나\n\n문단 **굵게** *기울임* `코드()` ~~취소~~ [링크](https://a.example) <script>x</script>\n\n"
              "- 하나\n  - 둘(겹침)\n- [x] 끝낸 일\n\n1. 첫째\n2. 둘째\n\n| 항목 | 값 |\n|:---|---:|\n| 가 | 1 |\n| 나 \\| 다 | 2 |\n\n"
              "> 인용 문단\n\n---\n\n```python\nprint('<b>')\n```\n\n![차트](차트.png)\n\n<div style=\"color:red\">블록 HTML</div>\n")
        out = ad.markdown_to_html(md, "보고")
        for part in ("<h1>제목 하나</h1>", "<b>굵게</b>", "<i>기울임</i>", "<code>코드()</code>", "<s>취소</s>",
                     '<a href="https://a.example">링크</a>', "&lt;script&gt;x&lt;/script&gt;", "<ul><li>하나<ul><li>둘(겹침)",
                     "☑ 끝낸 일", "<ol><li>첫째</li><li>둘째</li></ol>", '<th style="text-align:left">항목</th>',
                     '<td style="text-align:right">1</td>', "<td style=\"text-align:left\">나 | 다</td>",
                     "<blockquote><p>인용 문단</p></blockquote>", "<hr>", "print(&#x27;&lt;b&gt;&#x27;)",
                     '<img src="차트.png" alt="차트">', '<div style="color:red">블록 HTML</div>', "<title>보고</title>"):
            self.assertIn(part, out, part)
        self.assertNotIn("<script>", out)
        self.assertEqual(ad.pdf_refs(md, "md"), {"images": ["차트.png"], "styles": []})
        self.assertIn("<p>첫 줄<br>둘째 줄</p>", ad.text_to_html("첫 줄\n둘째 줄\n\n다음 문단"))


class PrepareTests(unittest.TestCase):
    def test_css_is_resolved_or_warned_and_outside_resources_never_load(self):
        html, warnings, families, landscape = ad.prepare_html(HTML, {"차트.png": png()})
        joined = "\n".join(warnings)
        for words in ("가로 배치(display:flex · grid)", "위치 고정(position:absolute · fixed)", "띄우기(float)",
                      "그림자 · 둥근 모서리", "앞쪽 나누기(page-break-before", "@font-face", "@import", "바깥 CSS 파일(link)",
                      "스크립트는 실행하지 않습니다", "원격 그림(http · https)은 불러오지 않았습니다(1개)",
                      "폴더 밖 · 절대 경로 그림은 불러오지 않았습니다(1개)", "그림 파일을 찾지 못했습니다: 없는.png"):
            self.assertIn(words, joined, words)
        self.assertIn("background-color: #1F4E79", html)              # var() 를 풀었다 / var() resolved
        self.assertIn("background-color: #c7d3de", html)              # rgba → 흰 바탕에 섞은 색 / rgba blended on white
        self.assertIn('<table style="width:100%">', html)            # % 칸이 있는 표는 너비를 채운다 / % cells get a full table
        self.assertIn("color: #cc0000", html)                         # hsl → 16진 / hsl → hex
        self.assertIn(".only-print { color: #0a0 }", html)            # @media print 는 적용 / print rules apply
        self.assertNotIn("page-break-before", html)
        self.assertNotIn("position: absolute", html)
        self.assertNotIn("https://", re.sub(r"<a [^>]*>", "", html))   # 원격 주소가 남지 않는다 / no remote URL left
        self.assertIn('src="차트.png"', html)
        self.assertIn("width:65.0%", html)                            # 일부만 % 인 표를 나눠 채웠다 / partial widths filled
        self.assertIn("Fancy", families)
        self.assertFalse(landscape)
        self.assertTrue(ad.prepare_html("<style>@page { size: A4 landscape; }</style><p>x</p>")[3])
        _h, w, _f, _l = ad.prepare_html("<p style='color: var(--없음)'>x</p>")
        self.assertIn("풀지 못한 CSS 변수(var)", "\n".join(w))

    def test_unquoted_image_and_stylesheet_refs_are_found_and_missing_ones_are_reported(self):
        # 6차 검토: <img src=pic.png> 처럼 따옴표가 없으면 그림이 경고 없이 빠졌다 / an unquoted image used to vanish silently
        src = "<p>글</p><img src=pic.png><img alt=a src=sub/b.jpg width=3><link rel=stylesheet href=a.css><a href=x.html>t</a>"
        self.assertEqual(ad.pdf_refs(src), {"images": ["pic.png", "sub/b.jpg"], "styles": ["a.css"]})
        self.assertEqual(ad.pdf_refs("<img src=../x.png><img src=C:/x.png><img src=//h/s/x.png><img src=http://h/x.png>"),
                         {"images": [], "styles": []})          # 폴더 밖 · 원격은 여전히 읽지 않는다 / outside and remote stay out
        html, warnings, _f, _l = ad.prepare_html(src, {"pic.png": png()}, missing=("sub/b.jpg",))
        self.assertIn('src="pic.png"', html)
        self.assertIn("그림 파일을 찾지 못했습니다: sub/b.jpg", "\n".join(warnings))
        self.assertIn("<a href=x.html>", html)                    # 그림 · link 가 아닌 태그는 그대로 / other tags are untouched


class MakePdfTests(unittest.TestCase):
    def setUp(self):
        self.font = ad.pick_font()

    def test_korean_survives_and_the_result_reports_pages_size_and_warnings(self):
        r = ad.make_pdf(HTML, "html", assets={"차트.png": png()}, title="주간 보고", font=self.font)
        text = pdf_text(r["pdf"])
        for words in ("주간 업무 보고 (12월 넷째 주)", "매출 12% 증가: WR-2026-52 [확정]", "신규 고객 3곳", "다음 쪽 문단"):
            self.assertIn(words, text, words)                          # 괄호 · % · - · [ ] 도 그대로 / punctuation intact
        self.assertTrue(r["hangul"])
        self.assertEqual(r["pages"], 1)                                # page-break-before 는 뺐다 / removed
        self.assertEqual(r["bytes"], len(r["pdf"]))
        self.assertLess(r["bytes"], 500_000)                           # 글꼴을 줄여 담았다 / the font was subset
        self.assertEqual(pdf_images(r["pdf"]), 1)                     # 같은 폴더 그림만 / only the same-folder image
        self.assertTrue(r["warnings"])
        with fitz.open("pdf", r["pdf"]) as d:
            self.assertEqual(d.metadata["title"], "주간 보고")
        if self.font:
            self.assertEqual(r["font"], self.font["label"])

    def test_built_in_fonts_still_carry_korean_and_say_so(self):
        r = ad.make_pdf("# 내장 글꼴\n\n괄호 (가) 와 100% 그리고 - 기호", "md", font=None)
        self.assertIn("괄호 (가) 와 100% 그리고 - 기호", pdf_text(r["pdf"]))
        self.assertEqual(r["font"], ad.BUILTIN_FONT_LABEL)

    def test_many_page_breaks_stop_at_the_page_cap_and_a_stalled_layout_stops(self):
        body = "".join(f"<p style='page-break-after: always'>{i}쪽</p>" for i in range(12))
        with patch.object(ad, "PDF_MAX_PAGES", 5):
            r = ad.make_pdf(body, "html", font=None)
        self.assertEqual(r["pages"], 5)
        self.assertIn("5쪽에서 멈췄습니다", "\n".join(r["warnings"]))
        r = ad.make_pdf("<p class='x'>a</p><style>.x{page-break-before:always}</style>", "html", font=None)
        self.assertEqual(r["pages"], 1)

    def test_the_isolated_variant_matches_and_big_sources_are_refused(self):
        r = ad.make_pdf_safe("<p>격리 확인</p>", "html", font=None)
        self.assertIn("격리 확인", pdf_text(r["pdf"]))
        with patch.object(ad, "PDF_SOURCE_MAX", 100):
            with self.assertRaises(ad.DocError) as cm:
                ad.make_pdf("가" * 200, "txt", font=None)
        self.assertEqual(cm.exception.code, "too_big")


class LocalSavePdfTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="ai365 pdf (한글) ")))
        self.work = os.path.join(self.root, "작업")
        self.outside = os.path.join(self.root, "밖")
        os.makedirs(self.outside)
        self.ex = ax.LocalExecutor(self.work, [self.work])
        self.ex.write("보고서.html", HTML)
        with open(os.path.join(self.work, "차트.png"), "wb") as f:
            f.write(png())
        self.ex.write("메모.md", "# 메모\n\n- 한 줄\n")
        self.session = {"id": "ag_pdf", "folder": self.work, "extra_folders": [], "perm_mode": "auto", "rules": []}
        self.settings = {"allowed_folders": [], "deny_commands": [], "budgets": dict(agentic_store.DEFAULT_BUDGETS)}

    def run_tool(self, args, session=None):
        return agentic_tools.run_tool(session or self.session, "save_pdf", args, self.ex, self.settings)

    def test_save_pdf_writes_overwrites_records_the_output_and_reports_warnings(self):
        ok, summary, detail, extra = self.run_tool({"source": "보고서.html", "to": "out/보고서.pdf"})
        self.assertTrue(ok, detail)
        target = os.path.join(self.work, "out", "보고서.pdf")
        with open(target, "rb") as f:
            data = f.read()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertIn("주간 업무 보고", pdf_text(data))
        self.assertEqual(pdf_images(data), 1)
        self.assertEqual(extra["written"], {"path": os.path.realpath(target), "kind": "created", "bytes": len(data)})
        self.assertEqual((extra["pdf"]["pages"], extra["pdf"]["hangul"]), (1, True))
        self.assertRegex(summary, r"^PDF 1쪽 · [\d.]+KB · 경고 \d+$")
        self.assertIn("out/보고서.pdf 을(를) 만들었습니다(1쪽", detail)
        self.assertIn("[PDF 에 반영되지 않은 것]", detail)
        self.assertIn("가로 배치", detail)
        ok, _s, _d, extra = self.run_tool({"source": "보고서.html", "to": "out/보고서.pdf"})
        self.assertEqual(extra["written"]["kind"], "modified")
        ok, _s, _d, extra = self.run_tool({"source": "메모.md"})        # to 를 비우면 같은 이름 / default target
        self.assertTrue(os.path.isfile(os.path.join(self.work, "메모.pdf")))
        self.assertIn("(경고 없음)", _d)
        for args, words in (({"source": "보고서.html", "to": "x.docx"}, "to 는 .pdf 로 끝나야 합니다"),
                            ({"source": "차트.png", "to": "x.pdf"}, "source 는 .html · .htm · .md · .txt"),
                            ({"source": "없음.html", "to": "x.pdf"}, "파일이 없습니다"),
                            ({"source": "보고서.html", "to": ".git/x.pdf"}, ax.GIT_INTERNAL)):
            ok, _s, detail, _e = self.run_tool(args)
            self.assertFalse(ok, args)
            self.assertIn(words, detail, args)

    def test_permission_follows_write_file(self):
        c = agentic_tools.classify
        st = self.settings
        self.assertIsNone(c(self.session, "save_pdf", {"source": "보고서.html"}, st))
        self.assertEqual(c(self.session, "save_pdf", {"source": os.path.join(self.outside, "a.html")}, st), "outside")
        self.assertEqual(c(self.session, "save_pdf", {"source": "보고서.html", "to": os.path.join(self.outside, "a.pdf")}, st),
                         "outside")
        self.assertIsNone(c(self.session, "save_pdf", {"source": "보고서.html", "to": ".git/a.pdf"}, st))   # 실행이 거절 / refused at run
        ask = {**self.session, "perm_mode": "ask"}
        self.assertEqual(c(ask, "save_pdf", {"source": "보고서.html"}, st), "ask_mode")
        self.assertIsNone(c({**ask, "rules": [{"tool": "save_pdf"}]}, "save_pdf", {"source": "보고서.html"}, st))
        self.assertEqual(c({**self.session, "perm_mode": "plan"}, "save_pdf", {"source": "보고서.html"}, st), "plan_mode")
        self.assertEqual(agentic_tools.label("save_pdf", {"source": "a/보고서.html"}), "보고서.pdf 로 PDF 저장")
        self.assertEqual(agentic_tools.GROUPS["save_pdf"], "write")
        names = [s["name"] for s in agentic_tools.specs_for(self.session, st)]
        self.assertIn("save_pdf", names)
        self.assertNotIn("save_pdf", [s["name"] for s in agentic_tools.specs_for({**self.session, "perm_mode": "plan"}, st)])
        self.assertNotIn("save_pdf", [s["name"] for s in agentic_tools.specs_for(self.session, st, "explorer")])
        self.assertIn("save_pdf", [s["name"] for s in agentic_tools.specs_for(self.session, st, "worker")])
        ok, _s, detail, _e = agentic_tools.run_tool(self.session, "save_pdf", {"source": os.path.join(self.outside, "a.html")},
                                                    self.ex, st)
        self.assertFalse(ok)
        self.assertIn("허용 폴더 밖", detail)                          # 승인 없이는 밖을 읽지 않는다 / never outside unapproved

    def test_git_changes_and_checkpoints_see_the_pdf(self):
        git = ax.find_program("git")
        if not git:
            self.skipTest("git 이 없다 / no git")
        env = {**ax._child_env(), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@x"}
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "base"]):
            subprocess.run([git, *args], cwd=self.work, env=env, capture_output=True, check=True, creationflags=ax._NO_WINDOW)
        ok, _s, detail, _e = self.run_tool({"source": "보고서.html", "to": "결과.pdf"})
        self.assertTrue(ok, detail)
        from app import agentic_git
        changed = agentic_git.status(self.work)
        self.assertIn("결과.pdf", [f["path"] for f in changed["files"]])


class BrowserSavePdfTests(BrowserCase):
    async def test_browser_folders_read_the_source_and_write_the_pdf_through_write_b64(self):
        b = self.browser(**{"보고/보고서.html": HTML, "보고/차트.png": png()})
        s = agentic_store.get_session(self.sid)
        st = {"budgets": dict(agentic_store.DEFAULT_BUDGETS)}
        ex = self.ex()
        ok, summary, detail, extra = await self.call(agentic_tools.run_tool, s, "save_pdf",
                                                     {"source": "보고/보고서.html", "to": "보고/보고서.pdf"}, ex, st)
        self.assertTrue(ok, detail)
        data = b.files["보고/보고서.pdf"]
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertIn("주간 업무 보고", pdf_text(data))
        self.assertEqual(pdf_images(data), 1)                         # 같은 폴더 그림을 read_b64 로 / the image via read_b64
        self.assertEqual([p["op"] for p in b.seen], ["read", "read_b64", "read_b64", "write_b64"])
        self.assertEqual(extra["written"], {"path": f"{NAME}/보고/보고서.pdf", "kind": "created", "bytes": len(data)})
        self.assertIn("save_pdf", [x["name"] for x in agentic_tools.specs_for(s, agentic_store.get_settings())])
        with patch.object(ab, "B64_MAX_BYTES", 100):
            ok, _s, detail, _e = await self.call(agentic_tools.run_tool, s, "save_pdf", {"source": "보고/보고서.html"}, ex, st)
        self.assertFalse(ok)
        self.assertIn("5MB 까지 쓸 수 있습니다", detail)

    async def test_a_turn_records_pages_bytes_and_the_output_like_write_file(self):
        b = self.browser(**{"보고서.md": "# 주간 보고\n\n- 한 줄\n"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=FakeModel(
            {"calls": [("save_pdf", {"source": "보고서.md", "to": "보고서.pdf"})]}, {"text": "저장했습니다."})))
        runner.start_turn(self.sid, "PDF 로 저장해 줘")
        self.assertTrue(await runner.join(self.sid, 30))
        res = self.of("tool_result")
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0]["ok"], res[0]["detail"])
        self.assertEqual((res[0]["tool"], res[0]["pages"], res[0]["bytes"]), ("save_pdf", 1, len(b.files["보고서.pdf"])))
        self.assertRegex(res[0]["summary"], r"^PDF 1쪽 · ")
        outs = agentic_store.list_outputs(self.sid)
        self.assertEqual([(o["path"], o["kind"]) for o in outs], [(f"{NAME}/보고서.pdf", "created")])


class AgentChatSavePdfTests(ChatCase):
    async def test_new_pdfs_save_at_once_existing_ones_ask_overwrite_and_rules_paths_are_refused(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        names = [t["name"] for t in agentic_tools.specs_for(s, agentic_store.get_settings())]
        self.assertIn("save_pdf", names)
        fb = self.browser(s["id"], **{"결과.html": "<h1>결과 보고</h1>", "옛.pdf": b"%PDF-1.4 old"})
        self.model({"calls": [("save_pdf", {"source": "결과.html", "to": "새.pdf"})]},
                   {"calls": [("save_pdf", {"source": "결과.html", "to": "옛.pdf"})]},
                   {"calls": [("save_pdf", {"source": "결과.html", "to": ".ai365/x.pdf"})]},
                   {"text": "끝"})
        runner.start_turn(s["id"], "PDF 로 저장해")
        ap = await self.decide_next(s["id"], "allow")
        self.assertEqual((ap["reason"], ap.get("binary")), ("overwrite", True))
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([r["ok"] for r in res], [True, True, False])
        # 화면이 읽는 맨 위 pages · bytes(계약 덧붙임 4-1) / the top-level pages and bytes the screen reads
        self.assertEqual((res[0]["pages"], res[0]["bytes"]), (1, len(fb.files["새.pdf"])))
        self.assertNotIn("pages", res[2])
        self.assertIn("결과 보고", pdf_text(fb.files["새.pdf"]))
        self.assertIn("결과 보고", pdf_text(fb.files["옛.pdf"]))          # 승인 뒤 덮어썼다 / overwritten after approval
        self.assertEqual(res[2]["detail"], agents_chat.RULE_TARGET)
        writes = [(p["args"]["path"], p["args"].get("create_only")) for p in fb.seen if p["op"] == "write_b64"]
        self.assertEqual(writes, [("새.pdf", True), ("옛.pdf", None)])


if __name__ == "__main__":
    unittest.main()
