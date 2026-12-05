# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 화면 코딩 에이전트 → 만들기 도우미(2026-12-04, app/agent_platform_screen.py): 지시문 · 붙인 API 도 고친다.

- files {"instructions.md", "tools.json"} 를 보냈을 때만 그 파일을 읽고(먼저 읽기) 고친다. 보내지 않으면 종전과 똑같다(도구 선언 · 지침 · 문구)
- tools.json 쓰기 검사: JSON 문자열 배열 · catalog 안 · 16개까지 · 중복 없음, 어기면 바꾸지 않고 도구 오류
- 이벤트: 파일을 고친 step 에 file, done 에 files(바뀐 에이전트 파일만), screen 관련 필드는 그대로
- 엔드포인트: files · catalog 입력 검사 422, 스트림의 done.files
실제 LLM · DB 없음(llm.generate_calls 를 가짜로). 종전 시험(test_agent_platform_screen.py)은 그대로 둔다.

The screen coding agent becomes the build helper (2026-12-04): agent files are readable and editable only when sent (read first),
tools.json writes are checked, step events carry file and done carries files; without the new fields everything is as before.
Endpoint input checks and the stream's done.files. No real LLM or DB; the earlier test file is left untouched."""
import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import agent_platform_runtime as rt
from app import agent_platform_screen as aps

SCREEN = '<div class="stack">\n  <button class="btn primary" id="runBtn">점검 실행</button>\n</div>\n'
AGENT = json.dumps({"name": "출하 준비 점검"}, ensure_ascii=False)
INSTR = "웹 주문 번호를 받아 품목별 재고를 확인한다.\n부족한 품목이 있으면 등록하지 않는다.\n"
TOOLS = json.dumps(["order.read"])
CATALOG = [{"code": "order.read", "name": "웹 주문 조회", "write": False, "description": "웹 주문서를 조회합니다."},
           {"code": "inventory.read", "name": "재고 조회", "write": False, "description": ""},
           {"code": "salesorder.create", "name": "판매 주문 등록", "write": True, "description": "ERP 판매 주문 등록"}]
FILES = {"instructions.md": INSTR, "tools.json": TOOLS}


def scripted(*rounds):
    seen = []
    it = iter(rounds)

    def fake(msgs, system=None, tools=None, tier="main", models=None):
        seen.append({"msgs": list(msgs), "system": system, "tools": tools})
        return next(it)
    return fake, seen


def call(name, **args):
    return {"name": name, "args": args}


def workspace(files=FILES, catalog=CATALOG):
    return aps.Workspace(SCREEN, AGENT, files, catalog)


class WorkspaceFilesTests(unittest.TestCase):
    def test_agent_files_are_read_first_then_edited(self):
        ws = workspace()
        self.assertEqual((ws.readable, ws.writable), (aps.FILES + aps.AGENT_FILES, (aps.SCREEN,) + aps.AGENT_FILES))
        resp, step = ws.run("edit_file", {"path": "instructions.md", "old_text": "재고", "new_text": "가용 재고"})
        self.assertEqual(resp["error"], "먼저 read_file 로 instructions.md 을 읽으세요.")
        self.assertEqual(step["reason"], "읽기 전에 고치려 함")
        resp, step = ws.run("read_file", {"path": "instructions.md"})
        self.assertEqual((resp["content"], step["lines"]), (INSTR, 3))
        resp, step = ws.run("edit_file", {"path": "instructions.md", "old_text": "품목별 재고", "new_text": "품목별 가용 재고"})
        self.assertTrue(resp["ok"])
        self.assertEqual(step, {"tool": "edit_file", "path": "instructions.md", "ok": True, "added": 1, "removed": 1, "file": "instructions.md"})
        self.assertEqual(ws.changed_files(), {"instructions.md": INSTR.replace("품목별 재고", "품목별 가용 재고")})
        self.assertEqual(ws.screen, SCREEN)                                         # 화면은 그대로 / the screen is untouched
        # screen.html 을 고친 step 에도 file / a screen edit step carries file too
        ws.run("read_file", {"path": "screen.html"})
        self.assertEqual(ws.run("edit_file", {"path": "screen.html", "old_text": "점검 실행", "new_text": "실행"})[1]["file"], "screen.html")

    def test_tools_json_rules(self):
        ws = workspace()
        ws.run("read_file", {"path": "tools.json"})
        bad = [("[order.read]", "JSON 배열이어야"), ('{"a": 1}', "JSON 배열이어야"), ('["order.read", 3]', "JSON 배열이어야"),
               ('["order.read", " "]', "JSON 배열이어야"), ('["order.read", "order.read"]', "두 번 붙일 수 없습니다: order.read"),
               ('["order.read", "bank.deposit.read"]', "catalog) 밖의 code 는 붙일 수 없습니다: bank.deposit.read"),
               (json.dumps([f"c{i}" for i in range(aps.MAX_AGENT_TOOLS + 1)]), "16개까지")]
        for content, want in bad:
            resp, step = ws.run("write_file", {"path": "tools.json", "content": content})
            self.assertIn(want, resp["error"], content)
            self.assertEqual((step["ok"], step["reason"]), (False, "도구 목록 규칙 위반"), content)
            self.assertNotIn("file", step)
        self.assertEqual(ws.changed_files(), {})                                    # 어겨도 바뀌지 않는다 / nothing changed
        resp, step = ws.run("edit_file", {"path": "tools.json", "old_text": '"order.read"]', "new_text": '"order.read", "salesorder.create"]'})
        self.assertTrue(resp["ok"])
        self.assertEqual(json.loads(ws.changed_files()["tools.json"]), ["order.read", "salesorder.create"])
        resp, _ = ws.run("write_file", {"path": "tools.json", "content": "[]"})        # 모두 떼기 / detach all
        self.assertTrue(resp["ok"])

    def test_size_caps_and_only_sent_files(self):
        ws = workspace(files={"instructions.md": ""})
        self.assertEqual(ws.writable, (aps.SCREEN, "instructions.md"))
        self.assertIn("없는 파일", ws.run("read_file", {"path": "tools.json"})[0]["error"])
        resp, _ = ws.run("write_file", {"path": "tools.json", "content": "[]"})
        self.assertEqual(resp["error"], "고칠 수 있는 파일은 screen.html · instructions.md 입니다.")
        ws.run("read_file", {"path": "instructions.md"})
        resp, step = ws.run("write_file", {"path": "instructions.md", "content": "x" * (aps.MAX_INSTRUCTIONS + 1)})
        self.assertEqual((resp["error"], step["reason"]), (f"instructions.md 은 {aps.MAX_INSTRUCTIONS:,}자를 넘을 수 없습니다.", "너무 큼"))
        self.assertTrue(ws.run("write_file", {"path": "instructions.md", "content": "역할: 주문을 확인한다."})[0]["ok"])
        ws = workspace()
        ws.run("read_file", {"path": "tools.json"})
        too_big = json.dumps(["a" * aps.MAX_TOOLS_JSON])
        self.assertEqual(ws.run("write_file", {"path": "tools.json", "content": too_big})[0]["error"],
                         f"tools.json 은 {aps.MAX_TOOLS_JSON:,}자를 넘을 수 없습니다.")
        # 실행 엔진 한도와 같다 / the same caps as the runtime
        self.assertEqual((aps.MAX_INSTRUCTIONS, aps.MAX_AGENT_TOOLS), (rt.MAX_INSTRUCTIONS, rt.MAX_TOOLS))

    def test_without_files_everything_is_as_before(self):
        ws = aps.Workspace(SCREEN, AGENT)
        self.assertEqual((ws.readable, ws.writable), (aps.FILES, (aps.SCREEN,)))
        self.assertIn("없는 파일", ws.run("read_file", {"path": "instructions.md"})[0]["error"])
        self.assertEqual(ws.run("write_file", {"path": "instructions.md", "content": "x"})[0]["error"], "고칠 수 있는 파일은 screen.html 하나입니다.")
        self.assertIs(aps.tools_for(ws.readable, ws.writable), aps.TOOLS)
        self.assertEqual(aps.system_for(AGENT), f"{aps.SYSTEM}\n[참고 파일]\n## guide.md\n{aps.GUIDE}\n## agent.json\n```json\n{AGENT}\n```\n")
        self.assertEqual(aps.system_for(AGENT, {}, CATALOG), aps.system_for(AGENT))
        self.assertEqual(ws.changed_files(), {})


class TurnFilesTests(unittest.TestCase):
    def run_turn(self, fake, files=FILES, catalog=CATALOG):
        events = []
        with patch.object(aps.llm, "generate_calls", fake):
            out = aps.run_turn(SCREEN, AGENT, "재고 조회 API 를 붙이고 지시문에 가용 재고를 쓰게 해 줘", [], [],
                               lambda k, d: events.append((k, d)), files=files, catalog=catalog)
        return out, events

    def test_edit_instructions_and_tools_then_finish(self):
        fake, seen = scripted(
            {"calls": [call("read_file", path="instructions.md"), call("read_file", path="tools.json")], "text": ""},
            {"calls": [call("edit_file", path="instructions.md", old_text="품목별 재고", new_text="품목별 가용 재고"),
                       call("write_file", path="tools.json", content='["order.read", "inventory.read"]'),
                       call("finish", summary="지시문과 붙인 API 를 고쳤습니다.")], "text": ""})
        out, events = self.run_turn(fake)
        self.assertEqual(out["files"], {"instructions.md": INSTR.replace("품목별 재고", "품목별 가용 재고"),
                                        "tools.json": '["order.read", "inventory.read"]'})
        self.assertEqual((out["changed"], out["screen"], out["summary"]), (False, "", "지시문과 붙인 API 를 고쳤습니다."))
        steps = [d for k, d in events if k == "step"]
        self.assertEqual([(s["tool"], s["path"], s.get("file")) for s in steps],
                         [("read_file", "instructions.md", None), ("read_file", "tools.json", None),
                          ("edit_file", "instructions.md", "instructions.md"), ("write_file", "tools.json", "tools.json")])
        tools = {t["name"]: t for t in seen[0]["tools"]}
        self.assertEqual(tools["read_file"]["parameters"]["properties"]["path"]["enum"], list(aps.FILES + aps.AGENT_FILES))
        self.assertEqual(tools["edit_file"]["parameters"]["properties"]["path"]["enum"], ["screen.html", "instructions.md", "tools.json"])
        self.assertEqual(tools["finish"], aps.TOOLS[3])
        system = seen[0]["system"]
        for part in ("만들기 도우미", "고칠 수 있는 파일은 screen.html · instructions.md · tools.json 이다", "에이전트 역할 · 판단 기준",
                     "catalog) 밖의 code 는 붙일 수 없고", "## 붙일 수 있는 API (catalog, tools.json 에 넣을 수 있는 code)",
                     "- order.read · 웹 주문 조회 · 조회 · 웹 주문서를 조회합니다.", "- inventory.read · 재고 조회 · 조회",
                     "- salesorder.create · 판매 주문 등록 · 쓰기 · ERP 판매 주문 등록", "## 에이전트 파일(개발 화면이 함께 보냈을 때만 있다)"):
            self.assertIn(part, system)
        self.assertNotIn("고칠 수 있는 파일은 screen.html 하나다", system)

    def test_a_tools_json_violation_comes_back_as_a_tool_error(self):
        fake, seen = scripted(
            {"calls": [call("read_file", path="tools.json")], "text": ""},
            {"calls": [call("write_file", path="tools.json", content='["bank.deposit.read"]')], "text": ""},
            {"calls": [call("finish", summary="붙일 수 없는 API 라 그대로 두었습니다.")], "text": ""})
        out, events = self.run_turn(fake)
        self.assertIn("catalog) 밖의 code", seen[2]["msgs"][-1]["results"][0]["response"]["error"])
        self.assertEqual([d.get("reason") for k, d in events if k == "step"][-1], "도구 목록 규칙 위반")
        self.assertEqual((out["files"], out["changed"]), ({}, False))

    def test_fallback_summary_when_only_agent_files_changed(self):
        fake, _ = scripted({"calls": [call("read_file", path="instructions.md")], "text": ""},
                           {"calls": [call("write_file", path="instructions.md", content="새 지시문")], "text": ""},
                           {"calls": [], "text": ""})
        out, _ = self.run_turn(fake)
        self.assertEqual((out["summary"], out["files"]), ("에이전트 파일을 고쳤습니다.", {"instructions.md": "새 지시문"}))


class EndpointFilesTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(aps.router)
        self.client = TestClient(app)

    def post(self, **extra):
        return self.client.post("/api/agent-platform/screen-agent", json=dict({"message": "API 를 붙여 줘", "screen": SCREEN}, **extra))

    @staticmethod
    def events(text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def test_stream_carries_files(self):
        fake, seen = scripted({"calls": [call("read_file", path="tools.json")], "text": ""},
                              {"calls": [call("write_file", path="tools.json", content='["order.read", "inventory.read"]'),
                                         call("finish", summary="재고 조회를 붙였습니다.")], "text": ""})
        with patch.object(aps.llm, "generate_calls", fake):
            r = self.post(files=FILES, catalog=CATALOG + [{"code": "x.read", "desc": "설명만 desc 로"}])
        ev = self.events(r.text)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ev[-1][0], "done")
        self.assertEqual(ev[-1][1]["files"], {"tools.json": '["order.read", "inventory.read"]'})
        self.assertEqual((ev[-1][1]["changed"], ev[-1][1]["screen"]), (False, ""))
        self.assertEqual([d.get("file") for k, d in ev if k == "step"], [None, "tools.json"])
        self.assertIn("- x.read · x.read · 조회 · 설명만 desc 로", seen[0]["system"])   # 이름 없으면 code, desc 도 받는다 / defaults

    def test_old_requests_get_an_empty_files_map(self):
        fake, seen = scripted({"calls": [], "text": "어떤 화면을 고칠까요?"})
        with patch.object(aps.llm, "generate_calls", fake):
            ev = self.events(self.post().text)
        self.assertEqual(ev[-1][1]["files"], {})
        self.assertIs(seen[0]["tools"], aps.TOOLS)

    def test_input_checks(self):
        cases = [
            ({"files": ["instructions.md"]}, "files 는 {파일 이름: 글} 모양이어야 합니다."),
            ({"files": {"screen.html": "x"}}, "files 에는 instructions.md · tools.json 만 보낼 수 있습니다: screen.html"),
            ({"files": {"instructions.md": 3}}, "files 의 instructions.md 은 글이어야 합니다."),
            ({"files": {"instructions.md": "x" * (aps.MAX_INSTRUCTIONS + 1)}}, "instructions.md 은 6,000자를 넘을 수 없습니다."),
            ({"files": {"tools.json": "x" * (aps.MAX_TOOLS_JSON + 1)}}, "tools.json 은 4,000자를 넘을 수 없습니다."),
            ({"files": {"tools.json": "{}"}}, "tools.json 은 API code 글의 JSON 배열이어야 합니다."),
            ({"files": {"tools.json": "[1]"}}, "tools.json 은 API code 글의 JSON 배열이어야 합니다."),
            ({"catalog": {"code": "a"}}, "catalog 는 목록이어야 합니다."),
            ({"catalog": [{"code": f"c{i}"} for i in range(aps.MAX_CATALOG + 1)]}, "catalog 는 80개까지 보낼 수 있습니다."),
            ({"catalog": [{"name": "코드 없음"}]}, "catalog 1번째 항목이 올바르지 않습니다"),
            ({"catalog": [{"code": "a\nb"}]}, "catalog 1번째 항목이 올바르지 않습니다"),
            ({"catalog": [{"code": "a", "write": "yes"}]}, "catalog 1번째 항목이 올바르지 않습니다"),
            ({"catalog": [{"code": "a"}, {"code": "a"}]}, "catalog 의 code 가 겹칩니다: a"),
            ({"catalog": [{"code": f"c{i}", "description": "x" * 1_000} for i in range(41)]}, "catalog 가 너무 큽니다"),
        ]

        def boom(*a, **k):
            raise AssertionError("입력 검사에 걸리면 모델을 부르면 안 됩니다 / no model call on a 422")
        with patch.object(aps.llm, "generate_calls", boom):
            for extra, want in cases:
                r = self.post(**extra)
                self.assertEqual((r.status_code, r.json()["detail"][:len(want)] if r.status_code == 422 else r.text[:80]), (422, want), want)
        # 빈 지시문 · 빈 배열은 받는다 / an empty instructions file and an empty array are fine
        fake, _ = scripted({"calls": [], "text": "무엇을 고칠까요?"})
        with patch.object(aps.llm, "generate_calls", fake):
            self.assertEqual(self.post(files={"instructions.md": "", "tools.json": "[]"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
