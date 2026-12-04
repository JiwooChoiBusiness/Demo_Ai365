# -*- coding: utf-8 -*-
"""파일 창(2026-12-01, docs/file-shell.md) 백엔드 — 웹 탭 확인 · 읽기 보기(app/browse.py), 그 장만 다시 만들기 · 되돌리기(docgen),
내 보관소 '내 파일'(app/myfiles.py). 실제 LLM · 실제 DB · 실제 네트워크 없음(격리 DB + 패치).

File shell (2026-12-01, docs/file-shell.md) backend: web-tab probe and reader (app/browse.py), regenerate-one-page and undo
(docgen), and the library's "My files" (app/myfiles.py). No real LLM, real DB or real network (isolated DB plus patches)."""
import socket
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import browse, db, docgen, docgen_api, myfiles

PUBLIC = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 443))]


def addr(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]


class BrowseGuardTests(unittest.TestCase):
    def test_only_public_http_addresses_on_80_or_443_pass(self):
        with patch("socket.getaddrinfo", return_value=PUBLIC):
            self.assertEqual(str(browse.check_url("https://example.com/a?b=1")), "https://example.com/a?b=1")
            for bad, why in [("ftp://example.com/", "http"), ("https://user:pw@example.com/", "계정"),
                             ("https://example.com:8443/", "포트"), ("", "비었")]:
                with self.assertRaises(browse.BlockedUrl, msg=bad) as cm:
                    browse.check_url(bad)
                self.assertIn(why, str(cm.exception))
        # 사내망 · 루프백 · 메타데이터 · CGNAT · IPv4 매핑 IPv6 → '사내망' 사유(포트보다 먼저) / intranet reasons come before the port check
        for ip in ["127.0.0.1", "10.1.2.3", "192.168.0.9", "169.254.169.254", "100.64.1.1", "::ffff:127.0.0.1", "::1"]:
            with patch("socket.getaddrinfo", return_value=addr(ip)):
                with self.assertRaises(browse.BlockedUrl) as cm:
                    browse.check_url("http://intra.example:8080/")
                self.assertIn("사내망", str(cm.exception), ip)
        # 공인 주소와 사내 주소가 섞여 나와도 거절 / mixed public and private answers are refused
        with patch("socket.getaddrinfo", return_value=PUBLIC + addr("10.0.0.5")):
            with self.assertRaises(browse.BlockedUrl):
                browse.check_url("https://mixed.example/")

    def test_frame_verdict_reads_xfo_and_frame_ancestors(self):
        H = httpx.Headers
        self.assertEqual(browse.frame_verdict(H({"X-Frame-Options": "DENY"})), (False, "x-frame-options"))
        self.assertEqual(browse.frame_verdict(H({"X-Frame-Options": "sameorigin"})), (False, "x-frame-options"))
        self.assertEqual(browse.frame_verdict(H({"Content-Security-Policy": "default-src 'self'; frame-ancestors 'self'"})), (False, "frame-ancestors"))
        self.assertEqual(browse.frame_verdict(H({"Content-Security-Policy": "frame-ancestors *"})), (True, ""))
        self.assertEqual(browse.frame_verdict(H({"Content-Security-Policy": "default-src *"})), (True, ""))
        self.assertEqual(browse.frame_verdict(H({})), (True, ""))

    def test_extract_keeps_text_blocks_and_links_and_drops_scripts(self):
        html = ('<html><head><title>T &amp; X</title><meta property="og:site_name" content="뉴스"></head><body>'
                '<nav><p>메뉴 메뉴 메뉴 메뉴 메뉴 메뉴</p></nav><article><h1><a href="/n/1">첫 기사 제목입니다</a></h1>'
                '<p>' + '본문 문장입니다. ' * 40 + '</p><script>alert(1)</script>'
                '<p onclick="steal()">자바스크립트 속성이 있는 문단도 글자만 남습니다</p>'
                '<ul><li><a href="javascript:alert(1)">자바스크립트 링크 글자입니다</a></li><li><a href="https://x.example/a">관련 기사로 가는 링크 글자입니다</a></li></ul>'
                '<table><tr><td>a</td><td>1</td></tr></table></article></body></html>')
        d = browse.extract(html, "https://news.example/list")
        self.assertEqual((d["title"], d["site"]), ("T & X", "뉴스"))
        types = [b["type"] for b in d["blocks"]]
        self.assertEqual(types, ["h", "p", "p", "li", "li", "table"])
        self.assertEqual(d["blocks"][0]["href"], "https://news.example/n/1")
        self.assertNotIn("href", d["blocks"][3])             # javascript: 링크는 버린다 / javascript: links are dropped
        self.assertEqual(d["blocks"][4]["href"], "https://x.example/a")
        flat = repr(d)
        self.assertNotIn("alert(1)", flat.replace("javascript:alert(1)", ""))
        self.assertNotIn("steal", flat)
        self.assertNotIn("메뉴", flat)                          # nav 는 건너뛴다 / nav is skipped

    def test_redirects_are_rechecked_each_hop(self):
        calls = []

        def handler(request):
            # 접속은 검사한 IP 로, 원래 이름은 Host 머리말과 SNI 로 간다 / the connection goes to the vetted IP; the name rides in Host and SNI
            calls.append((str(request.url), request.headers["host"], request.extensions.get("sni_hostname")))
            if request.headers["host"] == "pub.example":
                return httpx.Response(302, headers={"location": "http://intra.example/secret"})
            return httpx.Response(200, text="secret")

        def resolve(host, port, **kw):
            return addr("10.0.0.7") if host == "intra.example" else PUBLIC

        real_client = httpx.Client
        with patch("socket.getaddrinfo", side_effect=resolve), \
             patch.object(browse.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)):
            with self.assertRaises(browse.BlockedUrl):
                browse.fetch("https://pub.example/start")
        self.assertEqual(calls, [("https://93.184.215.14/start", "pub.example", "pub.example")])   # 사내 주소로는 요청조차 나가지 않는다 / no request ever reaches the intranet host

    def test_the_name_is_resolved_as_sent_and_ipv6_tricks_are_refused(self):
        # 국제화 도메인: 검사도 httpx 가 보낼 punycode 이름으로(검토 2026-12-01) / IDNs are checked under the punycode name httpx sends
        asked = []
        with patch("socket.getaddrinfo", side_effect=lambda host, port, **kw: asked.append(host) or PUBLIC):
            browse.check_url("http://straße.de/")
        self.assertEqual(asked, ["xn--strae-oqa.de"])
        import ipaddress
        for ip in ["64:ff9b::7f00:1", "fec0::1", "::7f00:1", "::ffff:0:7f00:1", "2002:7f00:1::1", "2001:0:7f00:1::1", "::1", "fe80::1", "fc00::1"]:
            self.assertFalse(browse._public(ipaddress.ip_address(ip)), ip)
        for ip in ["2606:4700::1111", "8.8.8.8", "::ffff:8.8.8.8"]:
            self.assertTrue(browse._public(ipaddress.ip_address(ip)), ip)
        self.assertEqual(browse._decode("가".encode("utf-8"), httpx.Response(200, headers={"content-type": "text/html; charset=idna"})), "가")


class BrowseApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.include_router(browse.router)

    async def get(self, path):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as c:
            return await c.get(path)

    def _fake(self, headers, body, status=200):
        resp = httpx.Response(status, headers=headers)
        return patch.object(browse, "fetch", return_value=(resp, body.encode("utf-8"), "https://site.example/a"))

    async def test_probe_and_reader(self):
        page = "<html><head><title>사이트 제목</title></head><body><article><p>" + "읽을 만한 본문입니다. " * 30 + "</p></article></body></html>"
        with self._fake({"content-type": "text/html; charset=utf-8", "x-frame-options": "DENY"}, page):
            r = await self.get("/api/browse/probe?url=https://site.example/a")
            self.assertEqual(r.status_code, 200)
            self.assertEqual((r.json()["frameable"], r.json()["reason"], r.json()["title"], r.json()["html"]),
                             (False, "x-frame-options", "사이트 제목", True))
            r = await self.get("/api/browse/reader?url=https://site.example/a")
            self.assertEqual(r.status_code, 200)
            self.assertEqual((r.json()["title"], r.json()["host"], r.json()["blocks"][0]["type"]), ("사이트 제목", "site.example", "p"))
        with self._fake({"content-type": "application/pdf"}, "%PDF"):
            r = await self.get("/api/browse/reader?url=https://site.example/a.pdf")
            self.assertEqual(r.status_code, 415)
        with patch.object(browse, "fetch", side_effect=browse.BlockedUrl("사내망 · 내부 주소는 열 수 없습니다")):
            r = await self.get("/api/browse/probe?url=http://10.0.0.1/")
            self.assertEqual((r.status_code, r.json()["detail"]), (422, "사내망 · 내부 주소는 열 수 없습니다"))
        with patch.object(browse, "fetch", side_effect=httpx.ConnectTimeout("t")):
            self.assertEqual((await self.get("/api/browse/probe?url=https://slow.example/")).status_code, 504)


def _page_html(text):
    return ("<!doctype html><html><head><style>body{width:1280px;height:720px;margin:0;overflow:hidden}</style></head>"
            "<body><div style=\"padding:40px\"><h1>" + text + "</h1><p>본문 내용이 여기에 충분히 들어갑니다. " * 3 + "</p></div></body></html>")


class DocBase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        db.init_db()
        docgen.init_docgen()
        myfiles.init_myfiles()
        out = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.gen = out / "generated"
        self.mine = out / "myfiles"
        self.stack.enter_context(patch.object(docgen, "GENERATED_DIR", self.gen))
        self.stack.enter_context(patch.object(myfiles, "MYFILES_DIR", self.mine))
        self.stack.enter_context(patch("app.llm.generate", side_effect=AssertionError("unexpected LLM")))
        self.chat = db.create_chat("문서", "사내")

        def fake_build(doc_id):
            doc = docgen.get_doc(doc_id)
            d = self.gen / doc_id
            d.mkdir(parents=True, exist_ok=True)
            p = d / doc["filename"]
            if not p.exists():
                p.write_text("|".join(pg["title"] for pg in docgen.list_pages(doc_id)), encoding="utf-8")
            return p
        self.stack.enter_context(patch.object(docgen, "build_file", side_effect=fake_build))

    def make_doc(self, fmt="pptx", pages=3, status="done"):
        doc_id = docgen._create_doc(self.chat["id"], fmt, "주간 보고", "dark", pages, f"주간_보고.{docgen.EXT[fmt]}")
        for i in range(1, pages + 1):
            if fmt == "xlsx":
                sheet = {"sheet_name": "데이터", "columns": ["항목", "값"], "rows": [["A", 1], ["B", 2]]}
                docgen._add_page(doc_id, i, "데이터", "", {"sheet": sheet, "csv": docgen._sheet_csv(sheet)})
            else:
                docgen._add_page(doc_id, i, f"{i}장", _page_html(f"{i}장"), {"fields": {"heading": f"{i}장", "bullets": ["가", "나"], "note": ""}, "layout": "content"})
        docgen._set_status(doc_id, status)
        return doc_id


class ReviseTests(DocBase):
    async def test_revise_replaces_only_that_page_keeps_a_version_and_undo_restores(self):
        doc_id = self.make_doc()
        built = docgen.build_file(doc_id)
        self.assertTrue(built.exists())
        new = {"title": "x", "html": _page_html("새 제목"), "fields": {"heading": "새 제목", "bullets": ["다"], "note": ""}}
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=new)) as llm:
            out = await docgen.revise_page(doc_id, 2, "제목을 새 제목으로")
        prompt, system = llm.call_args.args[1], llm.call_args.args[2]
        self.assertIn("수정 지시(최우선): 제목을 새 제목으로", prompt)
        self.assertIn("2장", prompt)                    # 지금 페이지 내용이 함께 간다 / the current page rides along
        self.assertIn("[수정 모드]", system)
        self.assertEqual((out["page"]["idx"], out["page"]["title"], out["versions"]), (2, "새 제목", 1))
        self.assertIn("Pretendard", out["page"]["html"])   # 글꼴 주입 / font injected
        titles = [p["title"] for p in docgen.list_pages(doc_id)]
        self.assertEqual(titles, ["1장", "새 제목", "3장"])
        self.assertFalse(built.exists())                # 만든 파일은 지워져 다음 받기 때 다시 만든다 / the built file is dropped
        back = docgen.undo_page(doc_id, 2)
        self.assertEqual((back["page"]["title"], back["versions"]), ("2장", 0))
        self.assertEqual([p["title"] for p in docgen.list_pages(doc_id)], ["1장", "2장", "3장"])
        with self.assertRaises(docgen.ReviseError):
            docgen.undo_page(doc_id, 2)

    async def test_revise_failures_never_change_the_page(self):
        doc_id = self.make_doc()
        before = docgen.list_pages(doc_id)
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=None)):
            with self.assertRaisesRegex(docgen.ReviseError, "모델 응답"):
                await docgen.revise_page(doc_id, 1, "고쳐")
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value={"html": "<p>짧음</p>"})):
            with self.assertRaisesRegex(docgen.ReviseError, "올바른 페이지"):
                await docgen.revise_page(doc_id, 1, "고쳐")
        for args, why in [((doc_id, 1, "  "), "고칠 내용"), ((doc_id, 9, "고쳐"), "그 쪽"), (("doc_000000000000", 1, "고쳐"), "존재하지")]:
            with self.assertRaisesRegex(docgen.ReviseError, why):
                await docgen.revise_page(*args)
        gen = self.make_doc(status="generating")
        with self.assertRaisesRegex(docgen.ReviseError, "생성이 끝난"):
            await docgen.revise_page(gen, 1, "고쳐")
        mp4 = self.make_doc(fmt="mp4")
        with self.assertRaisesRegex(docgen.ReviseError, "장 단위로 고칠 수 없습니다"):
            await docgen.revise_page(mp4, 1, "고쳐")
        self.assertEqual(docgen.list_pages(doc_id), before)
        self.assertEqual(docgen.page_versions(doc_id, 1), 0)

    async def test_given_fields_count_even_when_empty_and_a_look_only_change_keeps_the_file(self):
        doc_id = self.make_doc()
        built = docgen.build_file(doc_id)
        # 모양만(같은 fields) → file_changed False, 만든 파일은 그대로 / look only (same fields): file_changed False, the built file stays
        same = {"html": _page_html("2장"), "fields": {"heading": "2장", "bullets": ["가", "나"], "note": ""}}
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=same)):
            out = await docgen.revise_page(doc_id, 2, "배경을 흰색으로")
        self.assertEqual((out["file_changed"], built.exists(), out["versions"]), (False, True, 1))
        # 요점을 다 지우라 → [] 그대로, note 를 주지 않으면 지금 것 / remove all bullets → []; a missing note keeps the current one
        docgen._add_page(doc_id, 3, "3장", _page_html("3장"), {"fields": {"heading": "3장", "bullets": ["가"], "note": "메모"}, "layout": "content"})
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value={"html": _page_html("3장"), "fields": {"heading": "3장", "bullets": []}})):
            out = await docgen.revise_page(doc_id, 3, "요점을 모두 지워")
        f = next(p for p in docgen.list_pages(doc_id) if p["idx"] == 3)["data"]["fields"]
        self.assertEqual((f["bullets"], f["note"], out["file_changed"], built.exists()), ([], "메모", True, False))

    async def test_one_change_per_page_at_a_time(self):
        doc_id = self.make_doc()
        key = docgen._claim(doc_id, 2)   # 다른 수정이 모델을 기다리는 중 / another revise awaits the model
        try:
            with self.assertRaises(docgen.ReviseError) as cm:
                await docgen.revise_page(doc_id, 2, "고쳐")
            self.assertEqual(cm.exception.status, 409)
            with self.assertRaises(docgen.ReviseError) as cm:
                docgen.undo_page(doc_id, 2)
            self.assertEqual(cm.exception.status, 409)
        finally:
            docgen._release(key)
        # 다른 장은 된다, 풀린 뒤에는 그 장도 / another page works, and this one once released
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value={"html": _page_html("새"), "fields": {"heading": "새", "bullets": []}})):
            self.assertEqual((await docgen.revise_page(doc_id, 1, "고쳐"))["versions"], 1)
            self.assertEqual((await docgen.revise_page(doc_id, 2, "고쳐"))["versions"], 1)
        self.assertEqual(docgen._PAGE_BUSY, set())

    async def test_big_sheets_are_refused_instead_of_losing_rows(self):
        doc_id = self.make_doc(fmt="xlsx", pages=1)
        big = {"sheet_name": "데이터", "columns": ["항목", "값"], "rows": [[f"r{i}", i] for i in range(docgen.MAX_SHEET_ROWS + 1)]}
        docgen._add_page(doc_id, 1, "데이터", "", {"sheet": big, "csv": docgen._sheet_csv(big)})
        with self.assertRaisesRegex(docgen.ReviseError, "넘는 시트"):
            await docgen.revise_page(doc_id, 1, "고쳐")

    async def test_revise_sheet_keeps_the_sheet_shape(self):
        doc_id = self.make_doc(fmt="xlsx", pages=1)
        new = {"sheet_name": "데이터", "columns": ["항목", "값", "비고"], "rows": [["A", 10, "올림"], ["B", 2]]}
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=new)):
            out = await docgen.revise_page(doc_id, 1, "A 값을 10으로, 비고 열 추가")
        sheet = out["page"]["sheet"]
        self.assertEqual(sheet["columns"], ["항목", "값", "비고"])
        self.assertEqual(sheet["rows"], [["A", 10, "올림"], ["B", 2, ""]])
        self.assertIn("항목,값,비고", out["page"]["csv"])

    async def test_api_records_the_exchange_in_the_chat_and_refreshes_the_library(self):
        doc_id = self.make_doc()
        app = FastAPI()
        app.include_router(docgen_api.router)
        new = {"title": "x", "html": _page_html("바뀐 장"), "fields": {"heading": "바뀐 장", "bullets": [], "note": ""}}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=new)), \
                 patch.object(docgen_api, "_refresh_library") as refresh:
                r = await c.post(f"/api/docgen/{doc_id}/pages/3/revise", json={"instruction": "제목 바꿔"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual((r.json()["page"]["title"], r.json()["versions"]), ("바뀐 장", 1))
            refresh.assert_called_once_with(doc_id)
            msgs = db.list_messages(self.chat["id"])
            self.assertEqual(msgs[-2]["content"], "[주간_보고.pptx · 3번 슬라이드] 제목 바꿔")
            self.assertEqual((msgs[-1]["meta"]["kind"], msgs[-1]["meta"]["revise"]["idx"]), ("doc_revise", 3))
            with patch.object(docgen_api, "_refresh_library"):
                r = await c.post(f"/api/docgen/{doc_id}/pages/3/undo")
            self.assertEqual((r.status_code, r.json()["page"]["title"]), (200, "3장"))
            with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=None)):
                r = await c.post(f"/api/docgen/{doc_id}/pages/1/revise", json={"instruction": "고쳐"})
            self.assertEqual(r.status_code, 422)
            key = docgen._claim(doc_id, 1)
            try:
                r = await c.post(f"/api/docgen/{doc_id}/pages/1/revise", json={"instruction": "고쳐"})
                self.assertEqual((r.status_code, r.json()["detail"]), (409, "이 쪽을 고치는 중입니다. 끝난 뒤 다시 시도해 주세요"))
            finally:
                docgen._release(key)
            self.assertEqual(len(db.list_messages(self.chat["id"])), 2)   # 실패는 채팅에 남지 않는다 / a failure leaves no messages
            same = {"html": _page_html("1장"), "fields": {"heading": "1장", "bullets": ["가", "나"], "note": ""}}
            with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=same)), patch.object(docgen_api, "_refresh_library") as refresh:
                r = await c.post(f"/api/docgen/{doc_id}/pages/1/revise", json={"instruction": "배경만 바꿔"})
            self.assertEqual((r.status_code, r.json()["file_changed"]), (200, False))
            self.assertIn("파일에 들어가지 않습니다", r.json()["text"])
            refresh.assert_not_called()
            self.assertEqual((await c.post("/api/docgen/bad/pages/1/undo")).status_code, 404)


class MyFilesTests(DocBase):
    def test_save_copies_the_file_bumps_the_version_and_survives_the_source(self):
        doc_id = self.make_doc()
        e = myfiles.save_doc(doc_id, "7", self.chat["id"])
        self.assertEqual((e["owner"], e["doc_id"], e["version"], e["format"], e["filename"]), ("7", doc_id, 1, "pptx", "주간_보고.pptx"))
        copy = self.mine / e["id"] / "주간_보고.pptx"
        self.assertEqual(copy.read_text(encoding="utf-8"), "1장|2장|3장")
        # 원본(만든 파일)을 지워도 복사본은 남는다 / the copy survives deleting the built source
        for f in (self.gen / doc_id).iterdir():
            f.unlink()
        self.assertTrue(copy.exists())
        # 다시 저장 = 같은 항목 버전 +1, 바뀐 내용 / saving again bumps the same entry's version with the new content
        docgen._add_page(doc_id, 1, "바뀐 1장", _page_html("바뀐"), {})
        self.assertEqual(myfiles.refresh_doc(doc_id), 1)
        e2 = myfiles.list_files("7")[0]
        self.assertEqual((e2["id"], e2["version"], e2["chat_exists"]), (e["id"], 2, True))
        self.assertEqual(copy.read_text(encoding="utf-8"), "바뀐 1장|2장|3장")

    def test_unfinished_or_failing_documents_are_not_saved(self):
        self.assertIsNone(myfiles.save_doc(self.make_doc(status="generating"), "7"))
        self.assertIsNone(myfiles.save_doc("doc_000000000000", "7"))
        with patch.object(docgen, "build_file", side_effect=RuntimeError("빌드 실패")):
            self.assertIsNone(myfiles.save_doc(self.make_doc(), "7"))
        self.assertEqual(myfiles.list_files("7"), [])

    async def test_api_is_owner_scoped(self):
        a = myfiles.save_doc(self.make_doc(), "7", self.chat["id"])
        b = myfiles.save_doc(self.make_doc(fmt="docx"), "", "")
        app = FastAPI()
        app.include_router(myfiles.router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            mine = (await c.get("/api/myfiles?acting_user_id=7")).json()["files"]
            self.assertEqual([f["id"] for f in mine], [a["id"]])
            self.assertEqual([f["id"] for f in (await c.get("/api/myfiles")).json()["files"]], [b["id"]])
            self.assertEqual((await c.get("/api/myfiles?acting_user_id=7&q=보고")).json()["files"][0]["id"], a["id"])
            self.assertEqual((await c.get("/api/myfiles?acting_user_id=7&q=%25")).json()["files"], [])   # LIKE 와일드카드는 글자로 / LIKE wildcards are literal
            r = await c.get(f"/api/myfiles/{a['id']}/file?acting_user_id=7")
            self.assertEqual((r.status_code, r.text), (200, "1장|2장|3장"))
            self.assertIn("attachment", r.headers["content-disposition"])
            # 남의 항목: 목록 · 받기 · 지우기 모두 404 / someone else's entry: 404 for download and delete
            self.assertEqual((await c.get(f"/api/myfiles/{a['id']}/file?acting_user_id=12")).status_code, 404)
            self.assertEqual((await c.delete(f"/api/myfiles/{a['id']}?acting_user_id=12")).status_code, 404)
            self.assertEqual((await c.get("/api/myfiles/../etc/file?acting_user_id=7")).status_code, 404)
            self.assertEqual((await c.delete(f"/api/myfiles/{a['id']}?acting_user_id=7")).json(), {"ok": True})
            self.assertFalse((self.mine / a["id"]).exists())
            self.assertEqual((await c.get("/api/myfiles?acting_user_id=7")).json()["files"], [])

    async def test_generation_saves_to_the_makers_library(self):
        async def smooth(text):
            yield text
        with patch.object(docgen, "_llm_json", new=AsyncMock(return_value=None)), \
             patch.object(docgen, "collection_material", return_value=""), \
             patch.object(docgen, "_smooth", smooth):
            events = [ev async for ev in docgen.run_docgen(self.chat, "주간 보고 PPT 만들어줘", "pptx", "주간 보고", "dark", 3, "general", "7")]
        self.assertEqual(events[-1]["type"], "done")
        files = myfiles.list_files("7")
        self.assertEqual(len(files), 1)
        msgs = db.list_messages(self.chat["id"])
        self.assertEqual(msgs[-1]["meta"]["doc"]["myfile"], files[0]["id"])


if __name__ == "__main__":
    unittest.main()
