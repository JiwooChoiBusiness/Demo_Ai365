# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 화면 코딩 에이전트(2026-12-03, app/agent_platform_screen.py): 파일 도구(읽기 먼저 · 한 곳만 바꾸기 · 읽기 전용 ·
크기 한도) · 도구 반복(여러 도구 한 번에 · finish · 글만 온 답 · 라운드 한도 · 멈춤) · 참고 파일을 지침에 넣기 · 명시 모델 체인 ·
/api/agent-platform/screen-agent 이벤트 스트림과 입력 검사. 실제 LLM · DB 없음(llm.generate_calls 를 가짜로 바꾼다).

The AI Agent platform demo's screen coding agent (2026-12-03): file tools (read first, single-match edits, read-only files, size cap),
the tool loop (several tools per round, finish, text-only replies, the round cap, cancel), reference files in the system prompt, the
explicit model chain, and the /api/agent-platform/screen-agent event stream and input checks. No real LLM or DB (a fake generate_calls)."""
import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import agent_platform_screen as aps

SCREEN = '<div class="stack">\n  <div class="title">출하 준비 점검</div>\n  <button class="btn primary" id="runBtn">점검 실행</button>\n</div>\n'
AGENT = json.dumps({"name": "출하 준비 점검", "sample": {"result": {"items": []}}}, ensure_ascii=False)


def scripted(*rounds):
    """라운드마다 돌려줄 답을 차례로 / the replies returned round by round"""
    calls = []
    it = iter(rounds)

    def fake(msgs, system=None, tools=None, tier="main", models=None):
        calls.append({"msgs": list(msgs), "system": system, "tools": tools, "models": models})
        return next(it)
    return fake, calls


def call(name, **args):
    return {"name": name, "args": args}


class WorkspaceTest(unittest.TestCase):
    def test_edit_needs_a_read_first(self):
        ws = aps.Workspace(SCREEN, AGENT)
        resp, step = ws.run("edit_file", {"path": "screen.html", "old_text": "점검 실행", "new_text": "실행"})
        self.assertIn("read_file", resp["error"])
        self.assertFalse(step["ok"])
        self.assertEqual(ws.screen, SCREEN)

    def test_read_then_single_match_edit(self):
        ws = aps.Workspace(SCREEN, AGENT)
        resp, step = ws.run("read_file", {"path": "screen.html"})
        self.assertEqual(resp["content"], SCREEN)
        self.assertEqual(step, {"tool": "read_file", "path": "screen.html", "ok": True, "lines": 5})
        resp, step = ws.run("edit_file", {"path": "screen.html", "old_text": ">점검 실행<", "new_text": ">출하 점검<"})
        self.assertTrue(resp["ok"])
        self.assertEqual((step["added"], step["removed"]), (1, 1))
        self.assertIn(">출하 점검<", ws.screen)

    def test_ambiguous_or_missing_match_is_refused(self):
        ws = aps.Workspace(SCREEN, AGENT)
        ws.run("read_file", {"path": "screen.html"})
        resp, step = ws.run("edit_file", {"path": "screen.html", "old_text": "div", "new_text": "section"})
        self.assertIn("곳과 일치", resp["error"])
        resp, step = ws.run("edit_file", {"path": "screen.html", "old_text": "없는 글", "new_text": "x"})
        self.assertIn("일치하는 곳이 없습니다", resp["error"])
        self.assertEqual(step["reason"], "일치하는 곳 없음")
        self.assertEqual(ws.screen, SCREEN)

    def test_only_screen_is_writable_and_size_capped(self):
        ws = aps.Workspace(SCREEN, AGENT)
        ws.run("read_file", {"path": "screen.html"})
        resp, _ = ws.run("write_file", {"path": "guide.md", "content": "x"})
        self.assertIn("screen.html 하나", resp["error"])
        resp, _ = ws.run("write_file", {"path": "screen.html", "content": "x" * (aps.MAX_SCREEN + 1)})
        self.assertIn("넘을 수 없습니다", resp["error"])
        self.assertEqual(ws.screen, SCREEN)
        resp, _ = ws.run("read_file", {"path": "../app/main.py"})
        self.assertIn("없는 파일", resp["error"])

    def test_reference_files_are_readable(self):
        ws = aps.Workspace(SCREEN, AGENT)
        self.assertEqual(ws.run("read_file", {"path": "agent.json"})[0]["content"], AGENT)
        self.assertIn("ai365.run", ws.run("read_file", {"path": "guide.md"})[0]["content"])


class TurnTest(unittest.TestCase):
    def run_turn(self, fake, message="합계 행을 넣어 줘", errors=()):
        events = []
        with patch.object(aps.llm, "generate_calls", fake):
            out = aps.run_turn(SCREEN, AGENT, message, [], list(errors), lambda k, d: events.append((k, d)))
        return out, events

    def test_read_edit_finish(self):
        fake, calls = scripted(
            {"calls": [call("read_file", path="screen.html")], "text": ""},
            {"calls": [call("edit_file", path="screen.html", old_text="</button>\n</div>\n", new_text="</button>\n  <p>합계</p>\n</div>\n"),
                       call("finish", summary="합계 줄을 넣었습니다.")], "text": "고치겠습니다."})
        out, events = self.run_turn(fake)
        self.assertTrue(out["changed"])
        self.assertIn("<p>합계</p>", out["screen"])
        self.assertEqual(out["summary"], "합계 줄을 넣었습니다.")
        self.assertEqual((out["added"], out["removed"]), (1, 0))
        self.assertEqual([k for k, _ in events], ["thinking", "step", "thinking", "say", "step"])
        self.assertEqual(len(calls), 2)
        # 참고 파일은 지침에, 모델 체인은 명시 / reference files in the system prompt, an explicit model chain
        self.assertIn("[참고 파일]", calls[0]["system"])
        self.assertIn(AGENT, calls[0]["system"])
        self.assertEqual(calls[0]["models"], aps.MODELS)
        # 함수 응답이 대화에 쌓인다 / function responses are added to the conversation
        tool_turn = calls[1]["msgs"][-1]
        self.assertEqual(tool_turn["role"], "tool")
        self.assertEqual(tool_turn["results"][0]["response"]["content"], SCREEN)

    def test_text_only_reply_changes_nothing(self):
        fake, _ = scripted({"calls": [], "text": "어떤 표에 넣을까요?"})
        out, events = self.run_turn(fake)
        self.assertFalse(out["changed"])
        self.assertEqual(out["screen"], "")
        self.assertEqual(out["summary"], "어떤 표에 넣을까요?")
        self.assertIn(("say", {"text": "어떤 표에 넣을까요?"}), events)

    def test_preview_errors_are_sent_with_the_request(self):
        fake, calls = scripted({"calls": [], "text": "확인했습니다."})
        self.run_turn(fake, message="고쳐 주세요", errors=["ReferenceError: x is not defined"])
        last = calls[0]["msgs"][-1]["content"]
        self.assertIn("[미리보기 오류]", last)
        self.assertIn("ReferenceError", last)

    def test_round_cap(self):
        fake, calls = scripted(*[{"calls": [call("read_file", path="screen.html")], "text": ""}] * aps.MAX_ROUNDS)
        out, _ = self.run_turn(fake)
        self.assertEqual(len(calls), aps.MAX_ROUNDS)
        self.assertFalse(out["changed"])
        self.assertIn("한도", out["summary"])

    def test_time_budget_keeps_the_edits_so_far(self):
        fake, calls = scripted(
            {"calls": [call("read_file", path="screen.html"),
                       call("edit_file", path="screen.html", old_text=">점검 실행<", new_text=">실행<")], "text": ""},
            {"calls": [call("finish", summary="끝")], "text": ""})
        clock = iter([0.0, aps.TURN_BUDGET + 1])
        with patch.object(aps.time, "monotonic", lambda: next(clock)):
            out, _ = self.run_turn(fake)
        self.assertEqual(len(calls), 1)
        self.assertTrue(out["changed"])
        self.assertIn("늦어", out["summary"])

    def test_cancel_stops_before_the_next_round(self):
        fake, calls = scripted({"calls": [call("read_file", path="screen.html")], "text": ""})
        flags = iter([False, True])
        with patch.object(aps.llm, "generate_calls", fake), self.assertRaises(aps.Cancelled):
            aps.run_turn(SCREEN, AGENT, "x", [], [], lambda k, d: None, cancel=lambda: next(flags, True))
        self.assertEqual(len(calls), 1)


class EndpointTest(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(aps.router)
        self.client = TestClient(app)

    def events(self, text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def test_stream(self):
        fake, _ = scripted(
            {"calls": [call("read_file", path="screen.html")], "text": ""},
            {"calls": [call("write_file", path="screen.html", content="<p>새 화면</p>\n"), call("finish", summary="다시 썼습니다.")], "text": ""})
        with patch.object(aps.llm, "generate_calls", fake):
            r = self.client.post("/api/agent-platform/screen-agent", json={"message": "새로", "screen": SCREEN, "agent": {"name": "a"}})
        self.assertEqual(r.status_code, 200)
        ev = self.events(r.text)
        self.assertEqual(ev[-1][0], "done")
        self.assertEqual(ev[-1][1]["screen"], "<p>새 화면</p>\n")
        self.assertEqual([e for e, _ in ev].count("step"), 2)

    def test_model_failure_is_an_error_event(self):
        def boom(*a, **k):
            raise RuntimeError("down")
        with patch.object(aps.llm, "generate_calls", boom), self.assertLogs(aps.logger, "WARNING"):
            r = self.client.post("/api/agent-platform/screen-agent", json={"message": "x", "screen": SCREEN})
        self.assertEqual(self.events(r.text), [("thinking", {"round": 1}), ("error", {"detail": aps.AGENT_DOWN})])

    def test_input_checks(self):
        post = lambda body: self.client.post("/api/agent-platform/screen-agent", json=body)  # noqa: E731
        self.assertEqual(post({"message": " ", "screen": SCREEN}).status_code, 422)
        self.assertEqual(post({"message": "x" * (aps.MAX_MESSAGE + 1)}).status_code, 422)
        self.assertEqual(post({"message": "x", "screen": "x" * (aps.MAX_SCREEN + 1)}).status_code, 422)
        msg, screen, agent_json, history, errors = aps._clean(aps.TurnIn(
            message=" 고쳐 ", screen=SCREEN, agent=["not", "a", "dict"],
            history=[{"role": "system", "content": "무시"}, {"role": "user", "content": "앞 요청"}, {"role": "assistant", "content": " "}, "x"],
            errors=["e"] * 9))
        self.assertEqual((msg, agent_json), ("고쳐", "{}"))
        self.assertEqual(history, [{"role": "user", "content": "앞 요청"}])
        self.assertEqual(len(errors), aps.MAX_ERRORS)


if __name__ == "__main__":
    unittest.main()
