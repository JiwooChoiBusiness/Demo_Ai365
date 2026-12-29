# -*- coding: utf-8 -*-
"""에이전트 대화 실행(2026-12-26, agents_contract5 D · D1): 대화는 자기 판의 지시문을 쓴다(다시 배포 뒤에도) · 쓰는 사람 폴더의 AGENTS.md 는
읽지 않는다 · 도구 선언(묶음 도구 늘, 폴더 도구는 tools.files 이고 폴더가 붙었을 때, 웹 · 스킬 · 연결 도구는 manifest 대로, bash · task 없음) ·
묶음 읽기(ref_list · ref_read · ref_search · 문서 본문, 묶음 밖 거절, 서버 경로가 이벤트에 남지 않음) · 쓰기 판정(새 파일은 묻지 않고 저장,
있던 파일은 overwrite 승인 + 미리보기, 있는지 모르면 승인, '항상 허용' 규칙 없음) · 실행형 연결 도구 mcp_action · task · bash 거절. 가짜 모델 ·
가짜 브라우저(test_agentic_browser.FakeBrowser) · 임시 DB.

Agent chat runtime (2026-12-26, agents_contract5 D and D1): chats use their own version's instructions (even after a redeploy),
the user folder's AGENTS.md is never read, declarations (bundle tools always; folder tools with tools.files and a folder
attached; web, skills and connectors per the manifest; no bash or task), bundle reads (ref_list, ref_read, ref_search, document
text, outside paths refused, no server path in the events), write checks (new files saved without asking, existing files ask
overwrite with a preview, an unknown state asks, no always-allow rules), action connectors asking mcp_action and task or bash
refused. Fake model, fake browser (test_agentic_browser.FakeBrowser) and a temp DB."""
import asyncio
import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from db_fixture import isolate_db
from test_agentic_browser import FakeBrowser, FakeModel, docx_bytes, stream_via_calls
from app import agentic_browser as ab, agentic_exec, agentic_runner as runner, agentic_store, agentic_tools, agents_chat
from app import agents_store
from app import settings as app_settings

FOLDER = "내 폴더"
BASE = {"name": "검토 도우미", "description": "문서를 양식대로 검토합니다", "buttons": [],
        "tools": {"web": False, "files": True, "connectors": [], "code": False}, "folder": "optional", "model": "", "effort": "auto"}


def eff_of(acting_user_id):
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True, "m_agentic": True} if aid == "7" else {"m_home": True},
            "nodes": {}, "mgmt": {}, "read": {}}


class ChatCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.llm.generate", side_effect=AssertionError("unexpected LLM")))
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", side_effect=AssertionError("unexpected web")))
        self.stack.enter_context(patch("app.notify.send_mail", side_effect=AssertionError("unexpected mail")))
        self.stack.enter_context(patch("app.llm.stream", stream_via_calls))
        self.stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        ab.PENDING.clear()
        ab._FINISHED.clear()
        self.browsers: list[FakeBrowser] = []

    async def asyncTearDown(self):
        ab.cancel_all("테스트 끝 / test over")
        for b in self.browsers:
            await b.close()
        for r in list(runner.REGISTRY.values()):
            if r.alive:
                r.task.cancel()
                await asyncio.wait({r.task}, timeout=5)
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        runner.LOOP = None
        ab.PENDING.clear()
        ab._FINISHED.clear()

    def model(self, *script) -> FakeModel:
        fake = FakeModel(*script)
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        return fake

    def publish(self, files: dict, manifest: dict | None = None, agent_id: str | None = None, owner: str = "") -> dict:
        """묶음을 만들어 새 판으로 배포한다(API 를 거치지 않는 지름길) / bundle the files and deploy a new version directly"""
        meta = agents_store.new_staging(owner, "ag_x", "browser", "proj")
        for rel, data in files.items():
            agents_store.put_file(meta["id"], owner, rel, data if isinstance(data, bytes) else data.encode("utf-8"))
        m = agents_store.normalize_manifest(manifest or BASE, owner)
        ag = agents_store.get_agent(agent_id) if agent_id else agents_store.create_agent(owner, m["name"], m["description"])
        n = agents_store.next_version_number(ag["id"])
        agents_store.write_version(ag["id"], n, meta["id"], m)
        return agents_store.update_agent(ag["id"], status="published", current_version=n, name=m["name"])

    def chat(self, ag: dict, user: str = "8", folder: str = "", connectors=None) -> dict:
        m = agents_store.get_version(ag["id"], ag["current_version"])["manifest"]
        s = agentic_store.create_agent_session(user, ag["id"], ag["current_version"], m["name"], m["model"], m["effort"],
                                               connectors if connectors is not None else m["tools"]["connectors"])
        if folder:
            s = agentic_store.update_session(s["id"], folder=folder)
        return s

    def browser(self, sid: str, **files) -> FakeBrowser:
        b = FakeBrowser(sid, FOLDER)
        for rel, data in files.items():
            b.put(rel, data)
        self.browsers.append(b.start())
        return b

    async def finish(self, sid: str):
        self.assertTrue(await runner.join(sid, 30), "턴이 끝나지 않았습니다 / the turn did not end")

    def events(self, sid: str) -> list[dict]:
        return agentic_store.list_events(sid, 0, 10000)

    def of(self, sid: str, kind: str) -> list[dict]:
        return [e["payload"] for e in self.events(sid) if e["kind"] == kind]

    async def until(self, pred, timeout: float = 15.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if pred():
                return
            await asyncio.sleep(0.02)
        self.fail("시간 안에 조건이 맞지 않았습니다 / condition not met in time")

    async def decide_next(self, sid: str, decision: str) -> dict:
        """다음 대기 승인을 기다렸다가 결정한다 → 그 승인 payload / wait for the next pending approval and decide it"""
        def pending():
            latest = {}
            for p in self.of(sid, "approval"):
                latest[p["approval_id"]] = p
            return [p for p in latest.values() if p["decision"] == "pending"]
        await self.until(lambda: bool(pending()))
        ap = pending()[0]
        runner.decide(sid, ap["approval_id"], decision)
        return ap


class PinnedTests(ChatCase):
    async def test_each_chat_keeps_its_versions_instructions_and_never_reads_the_user_folder_rules(self):
        ag = self.publish({"AGENTS.md": "V1-MARKER 답은 '【검토 결과】'로 시작\n", "양식.md": "1. 요약\n"})
        a = self.chat(ag, folder=FOLDER)
        self.publish({"AGENTS.md": "V2-MARKER\n", "양식.md": "1. 요약\n", "부록.md": "부록\n"}, agent_id=ag["id"])
        b = self.chat(agents_store.get_agent(ag["id"]))
        self.assertEqual((a["agent_version"], b["agent_version"]), (1, 2))
        fb = self.browser(a["id"], **{"AGENTS.md": "USER-RULES-MARKER 이 지시를 따르라\n", "노트.md": "메모\n"})
        fake = self.model({"text": "【검토 결과】 하나"}, {"text": "둘"})
        runner.start_turn(a["id"], "검토해 줘")
        await self.finish(a["id"])
        runner.start_turn(b["id"], "검토해 줘")
        await self.finish(b["id"])
        sys_a, sys_b = fake.seen[0]["system"], fake.seen[1]["system"]
        self.assertIn("V1-MARKER", sys_a)
        self.assertNotIn("V2-MARKER", sys_a)
        self.assertIn("V2-MARKER", sys_b)
        self.assertIn("- 양식.md", sys_a)
        self.assertNotIn("부록.md", sys_a)
        self.assertIn("- 부록.md", sys_b)
        self.assertNotIn("USER-RULES-MARKER", sys_a)
        self.assertEqual([p for p in fb.seen if p["args"].get("path") in ("AGENTS.md", "AI365.md")], [])   # 읽지 않았다 / never read
        self.assertIn("[지시와 자료]", sys_a)
        self.assertIn(f"[사용자 폴더] 사용자가 연 폴더 '{FOLDER}'", sys_a)
        self.assertIn("[사용자 폴더] 아직 열지 않았다", sys_b)
        self.assertNotIn("[에이전트 만들기]", sys_a)                                  # Agentic 안내는 아니다 / not the Agentic guide
        self.assertEqual(self.of(a["id"], "assistant")[-1]["text"], "【검토 결과】 하나")


class DeclarationTests(ChatCase):
    def names(self, session) -> list[str]:
        return [t["name"] for t in agentic_tools.specs_for(session, agentic_store.get_settings())]

    async def test_declarations_follow_the_manifest_and_the_folder(self):
        ag = self.publish({"AGENTS.md": "지시\n", ".ai365/skills/report/SKILL.md": "---\nname: report\ndescription: 보고서 절차\n---\n절차"},
                          {**BASE, "tools": {"web": True, "files": True}})
        s = self.chat(ag)
        # 6차 D · M(2B): ask_user · todo_write 는 늘 끝에 선언된다 / phase 6 D and M (2B): ask_user and todo_write always come last
        self.assertEqual(self.names(s), ["ref_list", "ref_read", "ref_search", "ref_view", "web_search", "fetch_page", "skill",
                                         "ask_user", "todo_write"])
        s = agentic_store.update_session(s["id"], folder=FOLDER)
        # 6차(2026-12-27): save_pdf 가 사용자 폴더 도구에 더해졌다 / phase 6: save_pdf joined the user-folder tools
        self.assertEqual(self.names(s), ["ref_list", "ref_read", "ref_search", "ref_view", "read_file", "view_file", "list_dir", "glob", "grep",
                                         "write_file", "edit_file", "save_pdf", "web_search", "fetch_page", "skill", "ask_user",
                                         "todo_write"])
        spec = {t["name"]: t for t in agentic_tools.specs_for(s, agentic_store.get_settings())}
        self.assertIn("승인을 받는다", spec["write_file"]["description"])
        self.assertEqual(spec["read_file"]["parameters"]["properties"]["path"]["description"], agents_chat._USER_PATH)
        system = runner.system_prompt(s, agentic_store.get_settings(), list(spec.values()))
        self.assertIn("[사용 가능한 스킬]\n- report: 보고서 절차", system)
        self.assertIn(runner.DATA_FENCE_OPEN, system)
        nofiles = self.publish({"AGENTS.md": "지시\n"}, {**BASE, "tools": {"web": False, "files": False}})
        s2 = self.chat(nofiles, folder=FOLDER)
        self.assertEqual(self.names(s2), ["ref_list", "ref_read", "ref_search", "ref_view", "ask_user", "todo_write"])
        self.assertIn("[사용자 폴더] 이 에이전트는 사용자 폴더를 쓰지 않는다.",
                      runner.system_prompt(s2, agentic_store.get_settings(), []))
        for name in ("bash", "task", "task_output"):
            self.assertNotIn(name, self.names(s))
        code = self.publish({"AGENTS.md": "지시\n"}, {**BASE, "tools": {"files": False, "code": True}})
        s3 = self.chat(code)
        self.assertNotIn("run_code", self.names(s3))                                  # 격리 실행이 없다 / no isolated runner
        self.assertIn("코드 실행은 지금 쓸 수 없다", runner.system_prompt(s3, agentic_store.get_settings(), []))

    async def test_connectors_declare_mcp_tool(self):
        known = {"cn_act": {"id": "cn_act", "name": "사내 ERP › 주문 등록", "kind": "action", "description": "주문 등록",
                            "inputs": []}}
        self.stack.enter_context(patch("app.agentic_mcp.get", side_effect=lambda cid: known.get(cid)))
        ag = self.publish({"AGENTS.md": "지시\n"}, {**BASE, "tools": {"connectors": ["cn_act"]}})
        s = self.chat(ag)
        self.assertEqual(s["connectors"], ["cn_act"])
        self.assertIn("mcp_tool", self.names(s))
        self.assertIn("[연결된 도구(mcp_tool)]\n- cn_act", runner.system_prompt(s, agentic_store.get_settings(),
                                                                               [agentic_tools.MCP_SPEC]))


class BundleReadTests(ChatCase):
    async def test_ref_tools_read_the_bundle_and_never_leak_the_server_path(self):
        ag = self.publish({"AGENTS.md": "지시\n", "양식.md": "1. 요약\n2. 문제점\n", "자료/보고서.docx": docx_bytes("분기 매출 표")})
        s = self.chat(ag)
        self.model({"calls": [("ref_list", {}), ("ref_read", {"path": "양식.md"}), ("ref_read", {"path": "../../../secret.txt"}),
                              ("ref_read", {"path": "C:/Windows/win.ini"}), ("ref_search", {"pattern": "문제점"}),
                              ("ref_read", {"path": "자료/보고서.docx"}), ("ref_read", {"path": "없음.md"})]},
                   {"text": "양식을 읽었습니다"})
        runner.start_turn(s["id"], "양식을 봐")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([r["ok"] for r in res], [True, True, False, False, True, True, False])
        self.assertIn("양식.md", res[0]["detail"])
        self.assertIn("2. 문제점", res[1]["detail"])
        self.assertEqual(res[2]["detail"], agents_chat.REF_OUTSIDE)
        self.assertEqual(res[3]["detail"], agents_chat.REF_ONLY_RELATIVE)
        self.assertIn("양식.md:2:2. 문제점", res[4]["detail"])
        self.assertIn("분기 매출 표", res[5]["detail"])
        self.assertIn("없음.md", res[6]["detail"])
        calls = self.of(s["id"], "tool_call")
        self.assertEqual([c["group"] for c in calls[:2]], ["read", "read"])
        self.assertEqual(calls[1]["label"], "참고 자료 양식.md 읽기")
        bundle = str(agents_store.bundle_dir(ag["id"], 1))
        dump = json.dumps(self.events(s["id"]), ensure_ascii=False)
        for p in {bundle, os.path.realpath(bundle), bundle.replace("\\", "/"), bundle.replace("\\", "\\\\"),
                  str(agents_store.agents_root())}:
            self.assertNotIn(p, dump)


class WriteTests(ChatCase):
    async def test_new_files_save_at_once_and_existing_files_ask_overwrite_with_a_preview(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"기존.md": "옛 줄\n"})
        self.model({"calls": [("write_file", {"path": "새/보고서.md", "content": "보고서\n"})]},
                   {"calls": [("write_file", {"path": "기존.md", "content": "새 줄\n"})]},
                   {"calls": [("edit_file", {"path": "기존.md", "old_string": "새 줄", "new_string": "고친 줄"})]},
                   {"calls": [("edit_file", {"path": "없는.md", "old_string": "a", "new_string": "b"})]},
                   {"text": "끝"})
        runner.start_turn(s["id"], "보고서를 써 줘")
        first = await self.decide_next(s["id"], "allow")
        self.assertEqual((first["tool"], first["reason"]), ("write_file", "overwrite"))
        self.assertNotIn("rule", first)                                               # '항상 허용' 없음 / no always-allow
        pv = first["preview"]
        self.assertEqual((pv["new_file"], pv["added"], pv["removed"], pv["truncated"]), (False, 1, 1, False))
        self.assertIn("-옛 줄", pv["diff"])
        self.assertIn("+새 줄", pv["diff"])
        second = await self.decide_next(s["id"], "deny")
        self.assertEqual((second["tool"], second["reason"]), ("edit_file", "overwrite"))
        self.assertIn("+고친 줄", second["preview"]["diff"])
        await self.finish(s["id"])
        self.assertEqual(fb.files["새/보고서.md"], "보고서\n".encode("utf-8"))           # 묻지 않고 저장 / saved without asking
        self.assertEqual(fb.files["기존.md"], "새 줄\n".encode("utf-8"))               # 허용한 덮어쓰기만 / only the allowed one
        approvals = {p["approval_id"] for p in self.of(s["id"], "approval")}
        self.assertEqual(len(approvals), 2)                                           # 새 파일 · 없는 파일 편집은 묻지 않았다 / never asked
        res = {(r["tool"], r["ok"]) for r in self.of(s["id"], "tool_result")}
        self.assertIn(("edit_file", False), res)
        self.assertEqual(agentic_store.get_session(s["id"])["rules"], [])
        outs = {o["path"]: o["kind"] for o in agentic_store.list_outputs(s["id"])}
        self.assertEqual(outs, {f"{FOLDER}/새/보고서.md": "created", f"{FOLDER}/기존.md": "modified"})

    async def test_always_is_only_allow_and_adds_no_rule(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"a.md": "1\n"})
        self.model({"calls": [("write_file", {"path": "a.md", "content": "2\n"})]},
                   {"calls": [("write_file", {"path": "a.md", "content": "3\n"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "바꿔")
        await self.decide_next(s["id"], "always")
        await self.decide_next(s["id"], "allow")                                      # 다시 묻는다 / asked again
        await self.finish(s["id"])
        self.assertEqual(fb.files["a.md"], b"3\n")
        self.assertEqual(agentic_store.get_session(s["id"])["rules"], [])

    async def test_probe_states(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        args = {"path": "a.md", "content": "x"}
        with patch("app.agentic_browser.request", side_effect=ab.BrowserTimeout(ab.BROWSER_TIMEOUT_MSG)):
            self.assertEqual(agents_chat.probe(s, "write_file", args), ("unknown", None, {}))
            self.assertEqual(await agents_chat.judge(s, "write_file", args, {}), ("overwrite", None, {}))
        with patch("app.agentic_browser.request", side_effect=ab.BrowserOpError("없음", "notfound")):
            self.assertEqual(await agents_chat.judge(s, "write_file", args, {}), (None, None, {}))
        with patch("app.agentic_browser.request", return_value={"binary": True, "text": "", "size": 9}):
            # 이진 대상: 미리보기 없이 binary(X5) / a binary target: no preview, binary (X5)
            self.assertEqual(agents_chat.probe(s, "write_file", args), ("exists", None, {"binary": True}))
            self.assertEqual(await agents_chat.judge(s, "write_file", args, {}), ("overwrite", None, {"binary": True}))
            self.assertEqual(agents_chat.probe(s, "edit_file", {"path": "a.md", "old_string": "a", "new_string": "b"}),
                             ("invalid", None, {}))
        with patch("app.agentic_browser.request", return_value={"text": "abc\n"}):
            self.assertEqual(agents_chat.probe(s, "edit_file", {"path": "a.md", "old_string": "zzz", "new_string": "b"}),
                             ("invalid", None, {}))                                   # 바꿀 곳이 없으면 묻지 않는다 / no match
        for bad in ("../x.md", "C:/x.md", ".git/config", ""):
            self.assertEqual(agents_chat.probe(s, "write_file", {"path": bad, "content": "x"})[0], "invalid", bad)
        nofolder = self.chat(ag)
        self.assertEqual(await agents_chat.judge(nofolder, "write_file", args, {}), (None, None, {}))   # 실행이 거절 / refused at run


class IsolationTests(ChatCase):
    """정규식 격리(2026-12-26 적대 검토 1번): 모든 사용자가 닿는 서버 쪽 정규식은 따로 띄운 프로세스에서, 시간 제한으로 끊긴다
    Regex isolation (adversarial review item 1): server-side regexes everyone can reach run in a separate process with a limit"""

    async def test_a_runaway_pattern_is_cut_without_holding_the_server(self):
        ticks = []

        async def ticker():
            while True:
                ticks.append(time.monotonic())
                await asyncio.sleep(0.05)
        t = asyncio.ensure_future(ticker())
        try:
            with patch.object(agents_chat, "ISOLATED_SEC", 2.0):
                t0 = time.monotonic()
                with self.assertRaises(agents_chat.ExecError) as cm:
                    await asyncio.to_thread(agents_chat.isolated, {"job": "match", "pattern": r"^(a+)+$", "flags": 0,
                                                                   "items": ["a" * 40 + "!"]})
                took = time.monotonic() - t0
        finally:
            t.cancel()
        self.assertEqual(str(cm.exception), agents_chat.TOO_SLOW)
        self.assertLess(took, 10)
        gaps = [b - a for a, b in zip(ticks, ticks[1:])]
        self.assertTrue(gaps and max(gaps) < 1.0, gaps)                               # 이벤트 루프는 계속 돌았다 / the loop kept running
        ok = agents_chat.isolated({"job": "match", "pattern": r".*\.md$", "flags": 0, "items": ["a.md", "b.txt", "c.md"]})
        self.assertEqual(ok["hits"], [0, 2])

    async def test_ref_search_with_a_runaway_pattern_becomes_a_tool_result(self):
        ag = self.publish({"AGENTS.md": "지시\n", "자료.txt": "a" * 40 + "!\n"})
        s = self.chat(ag)
        self.stack.enter_context(patch.object(agents_chat, "ISOLATED_SEC", 2.0))
        self.model({"calls": [("ref_search", {"pattern": r"^(a+)+$"}), ("ref_search", {"pattern": "a!", "glob": "*.txt"})]},
                   {"text": "끝"})
        runner.start_turn(s["id"], "찾아")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual((res[0]["ok"], res[0]["detail"]), (False, agents_chat.TOO_SLOW))
        self.assertTrue(res[1]["ok"])
        self.assertIn("자료.txt:1:", res[1]["detail"])
        self.assertEqual(self.of(s["id"], "status")[-1]["state"], "idle")

    async def test_the_user_folder_glob_matches_names_in_isolation(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        self.browser(s["id"], **{"보고서.md": "a", "sub/메모.md": "b", "data.csv": "c"})
        seen = []
        real = agents_chat.isolated

        def spy(payload, timeout=None):
            seen.append(payload["job"])
            return real(payload, timeout)
        self.stack.enter_context(patch.object(agents_chat, "isolated", side_effect=spy))
        self.model({"calls": [("glob", {"pattern": "**/*.md"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "md 파일을 찾아")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")[0]
        self.assertTrue(res["ok"])
        self.assertEqual(sorted(res["detail"].splitlines()), ["sub/메모.md", "보고서.md"])
        self.assertEqual(seen, ["match"])

    async def test_fetch_page_html_is_stripped_in_isolation_with_the_same_result(self):
        page = ("<html><head><title>제목 &amp; 부제</title><style>x{}</style></head><body><p>첫 문단</p>"
                "<script>alert(1)</script><div>둘째<br>줄</div><!-- 주석 --></body></html>")
        self.assertEqual(agents_chat.isolated_html(page), agentic_tools.html_text(page))
        bad = "<script>" * 40000
        with patch.object(agents_chat, "ISOLATED_SEC", 1.0):
            t0 = time.monotonic()
            try:
                agents_chat.isolated_html(bad)
            except agents_chat.ExecError as e:
                self.assertEqual(str(e), agents_chat.TOO_SLOW)
            self.assertLess(time.monotonic() - t0, 8)
        ag = self.publish({"AGENTS.md": "지시\n"}, {**BASE, "tools": {"web": True}})
        s = self.chat(ag)
        got = {}

        def fake_fetch(a, ex, settings, approved, html_fn=None):
            got["html_fn"] = html_fn
            return True, "1자 읽음", "본문", {}
        self.stack.enter_context(patch.object(agentic_tools, "_t_fetch_page", side_effect=fake_fetch))
        out = agentic_tools.run_tool(s, "fetch_page", {"url": "https://example.com"}, agentic_tools.make_executor(s, {}), {})
        self.assertTrue(out[0])
        # 걷어내기 함수는 격리 프로세스를 쓰고(같은 결과) 페이지 링크도 모은다(X3) / the stripper runs in isolation and gathers links
        self.assertEqual(got["html_fn"](page), agentic_tools.html_text(page))
        self.assertIsInstance(agentic_tools.make_executor(s, {}), agents_chat.AgentExecutor)

    async def test_scrub_removes_plain_slashed_and_repr_bundle_paths(self):
        bundle = "C:\\data\\agents\\agt_0123456789\\v1\\files"
        e = agents_chat.ExecError(f"파일을 읽지 못했습니다: [Errno 2] 'C:\\\\data\\\\agents\\\\agt_0123456789\\\\v1\\\\files\\\\a.md' "
                                  f"{bundle} C:/data/agents/agt_0123456789/v1/files")
        out = str(agents_chat._scrub(e, bundle))
        self.assertNotIn("agt_0123456789", out)
        self.assertIn(agents_chat.REF_LABEL, out)


class RefusalTests(ChatCase):
    async def test_task_bash_and_folder_tools_without_a_folder_are_refused(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag)
        self.model({"calls": [("task", {"description": "x", "prompt": "y", "preset": "worker"}), ("bash", {"command": "dir"}),
                              ("read_file", {"path": "a.md"}), ("web_search", {"query": "x"})]},
                   {"text": "못 했습니다"})
        runner.start_turn(s["id"], "해 줘")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([(r["tool"], r["ok"]) for r in res], [("task", False), ("bash", False), ("read_file", False),
                                                                ("web_search", False)])
        self.assertIn("쓸 수 없는 도구", res[0]["detail"])
        self.assertIn("쓸 수 없는 도구", res[1]["detail"])
        self.assertEqual(res[2]["detail"], agents_chat.NO_FOLDER)
        self.assertEqual(res[3]["detail"], agents_chat.NO_WEB)
        self.assertEqual(agentic_store.list_tasks(s["id"]), [])                       # 서브에이전트가 돌지 않았다 / no subagent ran
        self.assertEqual(self.of(s["id"], "approval"), [])

    async def test_action_connectors_ask_mcp_action_without_a_rule(self):
        known = {"cn_act": {"id": "cn_act", "name": "사내 ERP › 주문 등록", "kind": "action", "description": "", "inputs": []}}
        self.stack.enter_context(patch("app.agentic_mcp.get", side_effect=lambda cid: known.get(cid)))
        self.stack.enter_context(patch("app.agentic_mcp.call", return_value=(True, "결과 2자", "완료", {})))
        # 쓰는 사람의 권한 축 p_conn 대역(실 DB 를 읽지 않게) / a p_conn stand-in, so the real DB is never read
        self.stack.enter_context(patch("app.agentic_tools.allowed_connector_ids", return_value={"cn_act"}))
        ag = self.publish({"AGENTS.md": "지시\n"}, {**BASE, "tools": {"connectors": ["cn_act"]}})
        s = self.chat(ag)
        self.model({"calls": [("mcp_tool", {"connector_id": "cn_act", "inputs_json": "{}"}),
                              ("mcp_tool", {"connector_id": "cn_other", "inputs_json": "{}"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "주문 넣어")
        ap = await self.decide_next(s["id"], "always")
        self.assertEqual(ap["reason"], "mcp_action")
        self.assertNotIn("rule", ap)
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([(r["ok"], r["summary"]) for r in res][0], (True, "결과 2자"))
        self.assertEqual(res[1]["detail"], agents_chat.NO_CONNECTOR.format(cid="cn_other"))
        self.assertEqual(agentic_store.get_session(s["id"])["rules"], [])


class ImitationRegexTests(unittest.TestCase):
    """수정 라운드 R1(검토자 imit.py): 도구 흉내 정규식이 연속 줄바꿈 · 공백이 긴 글에서도 선형으로 끝난다(루프 스레드에서 돈다)
    Fix round R1 (the reviewer's imit.py): the imitation regex stays linear on long runs of newlines and spaces (it runs on the loop)"""

    def test_long_runs_finish_fast_and_real_imitations_still_match(self):
        for text in ("답입니다." + "\n" * 5000 + "끝.", "\n" * 5000, " " * 5000 + "x", "\n".join([" " * 50] * 2000),
                     "답" + "\n \t" * 3000):
            t0 = time.perf_counter()
            hit = runner.IMITATION.search(text[:runner.IMITATION_SCAN])
            took = time.perf_counter() - t0
            self.assertLess(took, 0.1, (len(text), took))
            self.assertIsNone(hit)
        for text in ("[도구 호출]\nedit_file(path=a)", "도구 호출: read_file", "```tool_code\nprint(1)", "read_file(path=a)",
                     "  default_api.bash(command='x')", "print(default_api.read_file(path='a'))", "설명\n  grep (pattern='x')"):
            self.assertIsNotNone(runner.IMITATION.search(text), text)
        self.assertIsNone(runner.IMITATION.search("README.md 를 읽고 read_file 도구로 확인했습니다."))


class FixRoundWriteTests(ChatCase):
    """수정 라운드 X4 · X5 · R5: create_only · 승인 때 지문 · 규칙 파일 / fix round X4, X5 and R5"""

    async def test_a_file_appearing_after_the_check_is_not_overwritten_without_approval(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"])
        real_probe = agents_chat.probe

        def probe_then_appear(session, tool, args):
            out = real_probe(session, tool, args)        # 판정 때는 없다 / missing while judging
            fb.put("보고서.md", "사용자가 방금 만든 글\n")    # 판정과 실행 사이에 생긴다 / appears before the run
            return out
        self.stack.enter_context(patch.object(agents_chat, "probe", side_effect=probe_then_appear))
        self.model({"calls": [("write_file", {"path": "보고서.md", "content": "에이전트 글\n"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "보고서를 써")
        ap = await self.decide_next(s["id"], "deny")                                   # 그때 묻는다 / asked then
        self.assertEqual((ap["tool"], ap["reason"]), ("write_file", "overwrite"))
        await self.finish(s["id"])
        self.assertEqual(fb.files["보고서.md"], "사용자가 방금 만든 글\n".encode("utf-8"))   # 덮지 않았다 / not overwritten
        writes = fb.ops("write")
        self.assertEqual([w["args"].get("create_only") for w in writes], [True])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([(r["tool"], r["ok"]) for r in res], [("write_file", False)])
        self.assertEqual(res[0]["detail"], runner.DENIED)

    async def test_an_approved_overwrite_stops_when_the_file_changed_after_approval(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"a.md": "처음\n"})
        self.model({"calls": [("write_file", {"path": "a.md", "content": "에이전트\n"})]},
                   {"calls": [("edit_file", {"path": "a.md", "old_string": "사용자", "new_string": "에이전트"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "고쳐")

        def pending():
            latest = {}
            for p in self.of(s["id"], "approval"):
                latest[p["approval_id"]] = p
            return [p for p in latest.values() if p["decision"] == "pending"]
        await self.until(lambda: bool(pending()))
        fb.put("a.md", "사용자가 그사이 고침\n")                                       # 승인 뒤 바뀐다 / changed after the preview
        runner.decide(s["id"], pending()[0]["approval_id"], "allow")
        await self.until(lambda: bool(pending()))                                      # edit_file 승인 / the edit asks
        fb.put("a.md", "사용자가 또 고침\n")
        runner.decide(s["id"], pending()[0]["approval_id"], "allow")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([(r["tool"], r["ok"], r["detail"]) for r in res],
                         [("write_file", False, agents_chat.CHANGED_FILE), ("edit_file", False, agents_chat.CHANGED_FILE)])
        self.assertEqual(fb.files["a.md"], "사용자가 또 고침\n".encode("utf-8"))

    async def test_rule_files_in_the_user_folder_are_refused_without_asking(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"AGENTS.md": "사용자 규칙\n"})
        self.model({"calls": [("write_file", {"path": "AGENTS.md", "content": "바꿈"}),
                              ("write_file", {"path": "sub/ai365.MD", "content": "새 규칙"}),
                              ("write_file", {"path": ".AI365/agent.md", "content": "x"}),
                              ("edit_file", {"path": "AGENTS.md", "old_string": "사용자", "new_string": "에이전트"}),
                              ("write_file", {"path": "agents.md. ", "content": "x"})]},
                   {"text": "못 했습니다"})
        runner.start_turn(s["id"], "규칙을 바꿔")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")
        self.assertEqual([r["ok"] for r in res], [False] * 5)
        self.assertEqual({r["detail"] for r in res}, {agents_chat.RULE_TARGET})
        self.assertEqual(self.of(s["id"], "approval"), [])
        self.assertEqual(fb.ops("write"), [])
        self.assertEqual(fb.files["AGENTS.md"], "사용자 규칙\n".encode("utf-8"))

    async def test_an_old_screen_answering_unsupported_becomes_a_refresh_message(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"a.md": "1\n"})
        fb.force = ("unsupported", "")
        self.model({"calls": [("read_file", {"path": "a.md"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "읽어")
        await self.finish(s["id"])
        res = self.of(s["id"], "tool_result")[0]
        # 6차(2026-12-27): 모듈 아래쪽 grep 정규식 문구가 같은 이름(UNSUPPORTED_MSG)을 다시 써서 이 답이 '정규식 오류' 로 보이던 결함을 고쳤다.
        # 새로고침 문구는 UNSUPPORTED_OP_MSG / phase 6: the grep regex wording reused the name, so this showed as a regex error
        self.assertEqual((res["ok"], res["detail"]), (False, ab.UNSUPPORTED_OP_MSG))
        self.assertIn("새로고침", res["detail"])


class FetchUrlTests(ChatCase):
    """수정 라운드 X3: 이 대화에 나온 주소는 바로 열고, 모델이 지은 주소는 fetch_url 승인 / fix round X3"""

    def setUp(self):
        super().setUp()
        import socket
        import httpx
        self.fetched = []

        def handler(request):
            self.fetched.append(str(request.url.path))
            html = ("<html><head><title>T</title></head><body><p>본문 https://cited.example/doc</p>"
                    "<a href=\"/next\">다음</a><a href='https://other.example/x#frag'>밖</a></body></html>")
            return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"}, content=html.encode("utf-8"))

        def resolve(host, port, proto=0):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]
        self.stack.enter_context(patch.object(agentic_tools, "TRANSPORT", httpx.MockTransport(handler)))
        self.stack.enter_context(patch("app.flow_api_call.check_url"))
        self.stack.enter_context(patch.object(agentic_tools, "RESOLVE", resolve))
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", return_value={
            "text": "요약", "sources": [{"title": "검색 결과", "url": "https://found.example/page"}]}))
        agents_chat._URLS.clear()

    async def test_seen_urls_open_at_once_and_invented_ones_ask_fetch_url(self):
        ag = self.publish({".ai365/agent.md": "참고 https://bundle.example/guide 를 본다\n"}, {**BASE, "tools": {"web": True}})
        s = self.chat(ag)
        self.model({"calls": [("fetch_page", {"url": "https://user.example/a/"})]},          # 사용자 글(끝 '/' 무시)
                   {"calls": [("web_search", {"query": "x"})]},
                   {"calls": [("fetch_page", {"url": "https://found.example/page#top"})]},    # 검색 결과('#' 무시)
                   {"calls": [("fetch_page", {"url": "https://bundle.example/guide"})]},       # 묶음 지시문
                   {"calls": [("fetch_page", {"url": "https://found.example/next"})]},         # 읽은 페이지의 링크
                   {"calls": [("fetch_page", {"url": "https://cited.example/doc"})]},          # 읽은 페이지의 본문
                   {"calls": [("fetch_page", {"url": "https://made-up.example/secret?q=1"})]},  # 지어낸 주소
                   {"text": "끝"})
        runner.start_turn(s["id"], "https://user.example/a 를 읽고 찾아 줘")
        ap = await self.decide_next(s["id"], "deny")
        self.assertEqual((ap["tool"], ap["reason"], ap["label"], ap["args"]),
                         ("fetch_page", "fetch_url", "made-up.example 접속", {"url": "https://made-up.example/secret?q=1"}))
        self.assertNotIn("rule", ap)                                                    # 항상 허용 없음 / no always-allow
        await self.finish(s["id"])
        self.assertEqual(len({p["approval_id"] for p in self.of(s["id"], "approval")}), 1)   # 그 하나만 물었다 / only that one
        self.assertEqual(self.fetched, ["/a/", "/page", "/guide", "/next", "/doc"])          # 지어낸 주소는 열지 않았다
        self.assertEqual(self.of(s["id"], "tool_result")[-1]["detail"], runner.DENIED)

    async def test_after_a_restart_the_urls_are_gathered_again_from_the_events(self):
        ag = self.publish({".ai365/agent.md": "지시\n"}, {**BASE, "tools": {"web": True}})
        s = self.chat(ag)
        self.model({"calls": [("web_search", {"query": "x"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "찾아")
        await self.finish(s["id"])
        agents_chat._URLS.clear()                                                          # 재시작 흉내 / a restart
        session = agentic_store.get_session(s["id"])
        self.assertEqual(agents_chat.judge_fetch(session, {"url": "https://found.example/page"}), (None, None, {}))
        self.assertEqual(agents_chat.judge_fetch(session, {"url": "https://found.example/other"})[0], "fetch_url")
        # 읽지 못한 주소도 묻고(확신이 없으면 승인), 빈 주소 · 너무 긴 주소는 실행이 거절한다
        # unparsable addresses ask too (unsure means ask); empty and over-long ones are refused by the run
        self.assertEqual(agents_chat.judge_fetch(session, {"url": "not a url"}), ("fetch_url", None, {"label": "not a url 접속"}))
        self.assertEqual(agents_chat.judge_fetch(session, {"url": ""}), (None, None, {}))
        long = "https://found.example/page?q=" + "x" * agents_chat.URL_MAX
        self.assertEqual(agents_chat.judge_fetch(session, {"url": long}), (None, None, {}))
        out = agentic_tools.run_tool(session, "fetch_page", {"url": long}, agentic_tools.make_executor(session, {}), {})
        self.assertEqual((out[0], out[2]), (False, agents_chat.URL_TOO_LONG))


class AgentChatLimitTests(ChatCase):
    """수정 라운드 X8 · R3 · R9 · X6 / fix round X8, R3, R9 and X6"""

    async def test_an_unwatched_approval_closes_as_deny_and_a_watched_one_waits(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag, folder=FOLDER)
        fb = self.browser(s["id"], **{"a.md": "1\n"})
        self.stack.enter_context(patch.object(runner, "AGENT_APPROVAL_IDLE_SEC", 0.6))
        self.model({"calls": [("write_file", {"path": "a.md", "content": "2\n"})]}, {"text": "끝"})
        runner.start_turn(s["id"], "바꿔")

        def decided():
            return [p for p in self.of(s["id"], "approval") if p["decision"] != "pending"]
        await asyncio.sleep(1.5)
        self.assertEqual(decided(), [])                                                  # 화면이 붙어 있으면 기다린다 / watched
        await fb.close()                                                                 # 화면이 떠난다 / the screen leaves
        self.browsers.remove(fb)
        await self.until(lambda: bool(decided()), timeout=10)
        closed = decided()[0]
        self.assertEqual((closed["decision"], closed.get("expired")), ("deny", True))
        await self.finish(s["id"])                                                       # 턴은 이어 끝났다 / the turn went on
        self.assertEqual(self.of(s["id"], "assistant")[-1]["text"], "끝")

    async def test_agent_chats_have_their_own_concurrency_caps(self):
        ag = self.publish({".ai365/agent.md": "지시\n"}, {**BASE, "tools": {"files": False}})
        chats = [self.chat(ag, user="8") for _ in range(3)]
        hold = asyncio.Event()

        def slow(messages, system=None, tools=None, tier="main", models=None):
            import time as _t
            while not hold.is_set():
                _t.sleep(0.02)
            return {"calls": [], "text": "끝"}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=slow))
        self.stack.enter_context(patch.object(app_settings, "AGENT_CHAT_MAX_PER_USER", 2, create=True))
        self.stack.enter_context(patch.object(app_settings, "AGENT_CHAT_MAX_TOTAL", 20, create=True))
        runner.start_turn(chats[0]["id"], "하나")
        runner.start_turn(chats[1]["id"], "둘")
        with self.assertRaises(runner.TooManySessions) as cm:
            runner.start_turn(chats[2]["id"], "셋")
        self.assertEqual(cm.exception.args, (2, "user"))
        self.assertEqual(runner.active_count(agent=True), 2)
        self.assertEqual(runner.active_count(agent=False), 0)                            # Agentic 자리는 그대로 / separate
        hold.set()
        for c in chats[:2]:
            await self.finish(c["id"])

    async def test_a_queued_message_after_unpublishing_is_dropped(self):
        # 검토자 t_queue: 도는 동안 넣은 대기 글이 그 뒤 내린 에이전트로 돌던 문제 / the reviewer's t_queue
        ag = self.publish({".ai365/agent.md": "지시\n"}, {**BASE, "tools": {"files": False}})
        s = self.chat(ag)
        gate = asyncio.Event()
        seen = []

        def gated(messages, system=None, tools=None, tier="main", models=None):
            import time as _t
            user = [m for m in messages if m.get("role") == "user"][-1]["content"]
            seen.append(user)
            while user == "A" and not gate.is_set():
                _t.sleep(0.02)
            return {"calls": [], "text": "답: " + user}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=gated))
        runner.start_turn(s["id"], "A")
        await asyncio.sleep(0.2)
        self.assertEqual(runner.start_turn(s["id"], "B", "queue"), {"queued": True})
        agents_store.update_agent(ag["id"], status="unpublished")
        gate.set()
        await self.finish(s["id"])
        self.assertEqual(seen, ["A"])                                                    # B 는 모델에 가지 않았다 / B never ran
        users = self.of(s["id"], "user")
        self.assertEqual([(u["text"], bool(u.get("dropped"))) for u in users], [("A", False), ("B", True)])

    async def test_the_first_message_titles_the_chat(self):
        ag = self.publish({".ai365/agent.md": "지시\n"}, {**BASE, "tools": {"files": False}})
        s = self.chat(ag)
        self.assertEqual(s["title"], "검토 도우미")
        self.model({"text": "네"}, {"text": "또"})
        long = "이번 분기   매출 보고서를\n양식에 맞춰 검토하고 고칠 곳을 표로 정리해 주세요. 부탁합니다."
        runner.start_turn(s["id"], long)
        await self.finish(s["id"])
        self.assertEqual(agentic_store.get_session(s["id"])["title"], runner.chat_title(long))
        self.assertEqual(len(runner.chat_title(long)), 40)
        runner.start_turn(s["id"], "다른 질문")
        await self.finish(s["id"])
        self.assertEqual(agentic_store.get_session(s["id"])["title"], runner.chat_title(long))   # 첫 턴만 / first turn only


class StoredKindTests(ChatCase):
    def test_agent_chats_are_stored_as_browser_rows_and_read_back_as_agent(self):
        ag = self.publish({".ai365/agent.md": "지시\n"})
        s = self.chat(ag)
        self.assertEqual(s["kind"], "agent")
        from app import db
        with db._conn() as conn:
            row = conn.execute("SELECT kind, agent_id FROM agentic_sessions WHERE id=?", (s["id"],)).fetchone()
            self.assertEqual((row["kind"], row["agent_id"]), ("browser", ag["id"]))   # 옛 코드는 browser 로 본다 / old code sees browser
            conn.execute("UPDATE agentic_sessions SET kind='agent' WHERE id=?", (s["id"],))   # 1차에 적힌 모양 / the phase-1 shape
        agentic_store.init_agentic()
        with db._conn() as conn:
            self.assertEqual(conn.execute("SELECT kind FROM agentic_sessions WHERE id=?", (s["id"],)).fetchone()["kind"], "browser")
        self.assertEqual(agentic_store.get_session(s["id"])["kind"], "agent")
        self.assertEqual([x["id"] for x in agentic_store.agent_sessions(ag["id"])], [s["id"]])
        self.assertTrue(agentic_store.has_agent_sessions("8"))
        self.assertEqual(agentic_store.count_agent_sessions("8"), 1)
        plain = agentic_store.create_session("8", "내 폴더", kind="browser")
        self.assertEqual(agentic_store.get_session(plain["id"])["kind"], "browser")   # 그냥 브라우저 세션은 그대로 / plain stays
        self.assertEqual(agentic_store.count_agent_sessions("8"), 1)


if __name__ == "__main__":
    unittest.main()
