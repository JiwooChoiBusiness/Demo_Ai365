"""Offline Agentic goal-loop regression tests. Every folder and DB is disposable."""
import io
import json
import os
import unittest
from unittest.mock import patch

from agentic6_helpers import Case6, write
from app import agentic_goals as goals, agentic_runner as runner, agentic_store as store
from app import agentic_observation as obs, agentic_verification as verify, agentic_progress, agentic_mcp, agentic_tools
from app import agentic_office, agentic_exec

REQUEST = "sales.csv의 1~4월 매출을 분석해서 합계와 누락 월을 result.md에 저장하고 다시 읽어 확인해줘."
READ = ("read_file", {"path": "sales.csv"})
VERIFY = ("read_file", {"path": "result.md"})
WRITE = ("write_file", {"path": "result.md", "content": "합계 230. 3월 누락."})
SEND = ("mcp_tool", {"connector_id": "send", "inputs_json": '{"a":1,"b":2}'})
COPY = ("mcp_tool", {"connector_id": "send", "inputs_json": '{"b":2, "a": 1}'})


class Facts(unittest.TestCase):
    def test_observation_is_independent_of_ok(self):
        cases = [
            ("task_output", {"job_status": "running"}, "pending"),
            ("task_output", {"job_status": "error", "exit_code": 0}, "failed"),
            ("task_output", {"job_status": "done", "exit_code": 2}, "failed"),
            ("task_output", {"job_status": "done", "exit_code": 0}, "verified"),
            ("agent_test", {"tests": [{"passed": 2, "failed": 1}]}, "failed"),
            ("agent_test", {"tests": [{"passed": 2, "unknown": 1}]}, "unknown"),
            ("agent_test", {"tests": [{"passed": 2}]}, "verified"),
            ("read_file", {"doc": {"next": "p2"}}, "partial"),
            ("mcp_tool", {"more": True}, "partial"),
            ("mcp_tool", {"rejected": True}, "failed"),
        ]
        for name, extra, status in cases:
            row = dict(name=name, ok=True, refused=False, executed=True, empty=False)
            self.assertEqual(obs.result_status(row, extra), status, (name, extra))

    def test_pagination_and_coverage(self):
        self.assertFalse(verify._full([{"lines": [2, 4, 4]}]))
        self.assertTrue(verify._full([{"lines": [2, 4, 4]}, {"lines": [1, 1, 4]}]))
        self.assertFalse(verify._full([{"units": 3, "shown": [1, 3]}]))
        self.assertTrue(verify._full([{"units": 3, "shown": [1, 3]}, {"units": 3, "shown": [2]}]))

    def test_mcp_summary_and_data_with_cursor(self):
        result = {"ok": True, "result_text": "조회 성공", "json": {"rows": [1, 2], "nextCursor": "page-2"}}
        with patch.object(agentic_mcp, "_connector", return_value={"enabled": True}), \
                patch("app.mcp_servers.call_tool", return_value=result):
            self.assertEqual(agentic_mcp.call("c", "{}")[2:], ("조회 성공", {}))
            ok, _, detail, extra = agentic_mcp.call_observed("c", "{}")
            self.assertTrue(ok and extra["more"])
            self.assertIn("page-2", detail)
            result["json"] = {"rows": []}
            self.assertTrue(agentic_mcp.call_observed("c", "{}")[3]["empty"])

    def test_progress_compares_inputs_and_results_not_call_ids(self):
        p = agentic_progress.Progress()
        for i in range(12):
            p.record({"key": "read", "result": i, "id": i, "status": "observed"})
        self.assertFalse(p.stalled)
        for i in range(9):
            p.record({"key": "read", "result": "same", "id": i, "status": "observed"})
        self.assertTrue(p.stalled)

    def test_office_render_with_private_temp_dir(self):
        from docx import Document
        d = Document()
        d.add_paragraph("Preview demo")
        stream = io.BytesIO()
        d.save(stream)
        seen = []

        def convert(argv, **kw):
            from pathlib import Path
            folder = Path(kw["cwd"])
            seen.append(folder)
            self.assertIn("--headless", argv)
            self.assertTrue((folder / "input.docx").is_file())
            (folder / "input.pdf").write_bytes(b"%PDF")
            return 0, b"", b"", False
        with patch.object(agentic_office, "executable", return_value="soffice"), patch.object(
                agentic_exec, "run_contained", side_effect=convert):
            self.assertEqual(agentic_office.preview(stream.getvalue(), "docx"), b"%PDF")
        self.assertFalse(seen[0].exists())
        with patch.object(agentic_office, "executable", return_value=None), self.assertRaises(agentic_exec.ExecError):
            agentic_office.preview(stream.getvalue(), "docx")

    def test_action_fingerprint(self):
        self.assertEqual(obs.action_key(SEND[1]), obs.action_key(COPY[1]))
        self.assertNotEqual(obs.action_key(SEND[1]), obs.action_key(dict(COPY[1], connector_id="another")))
        self.assertEqual(obs.action_result(False, {}, "timeout"), "unknown")
        self.assertEqual(obs.action_result(True, {"pending": True}, "accepted"), "unknown")
        self.assertEqual(obs.action_result(True, {"rejected": True}, "fail"), "failed")
        self.assertEqual(obs.action_result(True, {}, "요청 정보"), "unknown")
        self.assertEqual(obs.action_result(True, {"confirmed": True}, "accepted"), "unknown")
        self.assertEqual(obs.action_result(True, {"confirmed": True}, "message-id"), "acknowledged")

    def test_mcp_reclassified_as_action_is_not_dispatched(self):
        with patch.object(agentic_mcp, "_connector", return_value={"enabled": True, "kind": "action"}), \
                patch("app.mcp_servers.call_tool") as dispatch:
            ok, _, _, extra = agentic_mcp.call_observed("c", "{}", "read")
            self.assertTrue(extra["refused"])
            self.assertFalse(ok or dispatch.called)

    def test_output_lists_and_changed_names(self):
        g = goals.Goal("id", 1, 1, "", "sales.csv를 분석하고 result.md와 details.txt를 생성해줘")
        self.assertEqual(list(verify._requested_files(g.request)), ["result.md", "details.txt"])
        g.updates.append("result.md 대신 summary.md로 저장해줘")
        self.assertNotIn("result.md", g.request)
        self.assertIn("sales.csv", g.request)
        self.assertIn("summary.md", g.request)
        self.assertNotIn("write", goals.requirements("간단한 이메일 초안 작성해줘"))

    def test_months_cannot_be_filled_with_invented_numbers(self):
        csv = "month,total\n1,90\n2,60\n4,80"
        self.assertEqual(len(verify._sum_check(REQUEST, csv, "합계 300, 조정액 230, 3월 70")), 2)
        self.assertEqual(verify._sum_check(REQUEST, csv, "합계 230. 누락 월은 3월입니다."), [])

    def test_existing_output_and_unrelated_shell_success_do_not_prove_creation(self):
        g = goals.Goal("s", 1, 1, "", "report.docx 파일을 생성해줘")
        g.facts = [{"id": "1", "revision": 1, "tool": "bash", "status": "verified"},
                   {"id": "2", "revision": 1, "tool": "read_file", "status": "observed", "path": obs.digest("report.docx")}]
        self.assertTrue(any("생성 근거" in issue for issue in verify.gaps(g)))
        g.facts[1]["fresh"] = True
        self.assertFalse(verify.gaps(g))

    def test_mcp_text_with_echoed_input_is_not_a_receipt(self):
        self.assertEqual(obs.action_result(True, {}, '{"sent":false,"content":"성공"}'), "unknown")
        self.assertEqual(obs.action_result(True, {}, "메일 발송 완료"), "acknowledged")

    def test_scope(self):
        for kind in ("local", "browser"):
            self.assertTrue(goals.enabled({"kind": kind}))
            self.assertFalse(goals.enabled({"kind": kind, "perm_mode": "plan"}))
        self.assertFalse(goals.enabled({"kind": "agent", "agent_id": "a"}))
        self.assertFalse(goals.enabled({"kind": "browser", "agent_id": "a"}))


class GoalLoop(Case6):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(goals.settings, "AGENTIC_CHECK_JUDGE", False))
        self.stack.enter_context(patch.object(agentic_mcp, "get", return_value={
            "id": "send", "kind": "action", "name": "Outlook", "tool": "send_mail", "inputs": [], "description": ""}))
        write(os.path.join(self.folder, "sales.csv"), "month,total\n1,90\n2,60\n4,80\n")

    def snapshot(self):
        seq = next(e["seq"] for e in reversed(self.events()) if e["kind"] == "user" and not e["payload"].get("steer"))
        return store.get_goal(self.sid, seq)

    async def test_readback_after_last_write_and_missing_month_repair(self):
        bad = ("write_file", {"path": "result.md", "content": "합계 300"})
        fake = self.script({"calls": [READ, bad, VERIFY]}, {"text": "작성 완료."},
                           {"calls": [WRITE]}, {"text": "저장 완료."},
                           {"calls": [VERIFY]}, {"text": "검증 완료. 합계 230, 3월 누락."})
        await self.turn(REQUEST)
        self.assertEqual(self.of("summary")[-1]["goal_status"], "completed")
        self.assertEqual(self.snapshot()["reviews"], 2)
        self.assertIn("230", fake.top()[2]["messages"][-1]["content"])
        self.assertIn("3월", fake.top()[2]["messages"][-1]["content"])
        self.assertNotIn("month,total", json.dumps(self.snapshot()))
        self.assertIn("read_file", fake.top()[4]["messages"][-1]["content"])

    async def test_command_turn_goal_reads_typed_words_not_the_skill_body(self):
        # /agent 의 모델 글에는 agent-builder 본문(시험 · 모양 · 읽기 …)이 들어 있다: 목표의 요청은 사용자가 친 글뿐이다
        # The /agent model text carries the agent-builder body (test, look, read …); the goal's request is the typed words only
        seen, real = [], goals.Goal.start

        def spy(session, seq, request, retry=0):
            seen.append(request)
            return real(session, seq, request, retry)
        ask = "어떤 일을 하는 에이전트인지 먼저 알려 주세요. 무엇을 읽고 무엇을 만들면 되나요?"
        self.script({"text": ask}, {"text": ask}, {"text": ask})
        with patch.object(goals.Goal, "start", side_effect=spy):
            r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages",
                               {"acting_user_id": "", "text": "/agent 주간보고 에이전트 만들어 줘"})
            self.assertEqual(r.status_code, 200, r.text)
            await self.finish()
        self.assertEqual(seen, ["주간보고 에이전트 만들어 줘"])
        self.assertEqual(goals.requirements(seen[0]), goals.requirements("주간보고 에이전트 만들어 줘"))
        self.assertNotIn("visual", goals.requirements(seen[0]))

    async def test_no_progress_is_not_success(self):
        self.script({"calls": [READ, WRITE]}, {"text": "완료했습니다."}, {"text": "완료했습니다."})
        await self.turn(REQUEST)
        self.assertEqual(self.snapshot()["state"], "partial")
        self.assertEqual(self.snapshot()["reviews"], 1)
        self.assertNotIn("완료했습니다.", self.of("assistant")[-1]["text"])
        self.assertFalse(self.of("check")[-1]["resolved"])
        self.assertEqual(self.of("status")[-1]["state"], "idle")

    async def test_old_evidence_invalid_on_edit(self):
        self.script({"calls": [READ, WRITE, VERIFY, WRITE]}, {"text": "작성 완료."}, {"calls": [VERIFY]},
                    {"text": "완료했습니다."})
        await self.turn(REQUEST)
        self.assertEqual(self.snapshot()["reviews"], 1)
        self.assertEqual(self.snapshot()["state"], "completed")

    async def test_task_output_running_then_nonzero(self):
        def result(session, name, args, ex, settings, approved):
            state = "running" if name == "bash" else "error"
            return True, state, state, {"job_status": state, "task_id": "bg", "exit_code": None if name == "bash" else 1}
        with patch.object(agentic_tools, "run_tool", side_effect=result), patch.object(agentic_tools, "classify", return_value=None):
            fake = self.script({"calls": [("bash", {"command": "pytest", "background": True})]}, {"text": "통과했습니다."},
                               {"calls": [("task_output", {"task_id": "bg"})]}, {"text": "시험 실패로 중단했습니다."})
            await self.turn("pytest 실행하고 결과 알려줘")
        self.assertIn("task_output", fake.top()[2]["messages"][-1]["content"])
        self.assertNotEqual(self.snapshot()["state"], "completed")

    def enable_action(self, result):
        store.update_session(self.sid, connectors=["send"])
        self.stack.enter_context(patch.object(agentic_tools, "classify", return_value=None))
        self.stack.enter_context(patch.object(agentic_tools, "mcp_kind", return_value="action"))
        return self.stack.enter_context(patch.object(agentic_tools, "run_tool", return_value=result))

    async def test_timeout_blocks_resend_even_different_argument_order(self):
        tool = self.enable_action((False, "timeout", "timeout", {}))
        self.script({"calls": [SEND, COPY]}, {"text": "전송 완료."})
        await self.turn("메일 전송해줘")
        self.assertEqual(tool.call_count, 1)
        self.assertEqual(self.snapshot()["state"], "blocked")
        self.assertNotIn("전송 완료.", self.of("assistant")[-1]["text"])

    async def test_retry_restores_action_after_interruption(self):
        tool = self.enable_action((True, "OK", "sent", {}))
        self.script({"calls": [SEND]}, RuntimeError("interruption"))
        await self.turn("메일 전송해줘")
        self.assertEqual(self.snapshot()["state"], "failed")
        self.script({"calls": [COPY]}, {"text": "중복 요청을 차단했습니다."})
        runner.start_retry(self.sid)
        await self.finish()
        self.assertEqual(tool.call_count, 1)
        state = self.snapshot()
        self.assertEqual(list(store.action_outcomes(self.sid, state["root"]).values()), ["acknowledged"])
        self.script({"calls": [SEND]}, {"text": "완료."})
        await self.turn("새 메일 보내줘")
        self.assertEqual(tool.call_count, 2)

    async def test_offline_planner_and_evidence_quotes(self):
        async def classify(prompt, system, tier="lite"):
            if tier == "main":
                return {"requirements": [{"kind": "analyze", "quote": "합계"}, {"kind": "send", "quote": "무단 발송"}]}
            return {"checks": [{"index": 0, "id": "never-observed", "quote": "230", "ok": True}]}
        self.script({"calls": [READ, WRITE, VERIFY]}, {"text": "검증 완료."}, {"text": "검증 완료."})
        with patch.object(goals, "structured", side_effect=classify), patch.object(goals.settings, "AGENTIC_CHECK_JUDGE", True):
            await self.turn(REQUEST)
        state = self.snapshot()
        self.assertEqual(state["conditions"], [{"kind": "analyze", "quote": "합계"}])
        self.assertEqual(state["state"], "partial")

    async def test_retry_root_checkpoint_and_deletion(self):
        session = store.get_session(self.sid)
        g = goals.Goal.start(session, 11, "보고서를 저장해")
        g.revise("xlsx 대신 result.md로 저장해")
        self.assertEqual(store.claim_action(self.sid, 11, "hash", "id"), "")
        self.assertEqual(store.claim_action(self.sid, 11, "hash", "other"), "pending")
        store.init_agentic()
        h = goals.Goal.start(session, 15, g.original, 11)
        self.assertEqual((h.root, h.revision, h.actions["hash"]), (11, 2, "unknown"))
        self.assertIn("result.md", h.context())
        store.delete_session(self.sid)
        h.save()
        self.assertEqual(store.get_goal(self.sid, 15), {})
        self.assertEqual(store.action_outcomes(self.sid, 11), {})

    async def test_plan_and_rollback_skip_controller(self):
        self.script({"text": "계획입니다."}, {"text": "설명입니다."})
        store.set_perm_mode(self.sid, "plan")
        await self.turn("계획만")
        store.set_perm_mode(self.sid, "auto")
        with patch.object(goals.settings, "AGENTIC_GOAL_LOOP", False):
            await self.turn("설명해줘")
        self.assertTrue(all("goal_status" not in s for s in self.of("summary")))

    async def test_user_answer_revises_goal_but_keeps_original(self):
        self.script({"calls": [("ask_user", {"question": "저장 위치는?", "options": ["result.md", "other.md"]})]},
                    {"calls": [READ, WRITE, VERIFY]}, {"text": "작성 완료."})
        runner.start_turn(self.sid, REQUEST)
        await self.until(lambda: bool(self.of("question")))
        self.assertEqual(self.snapshot()["state"], "waiting_user")
        runner.answer_question(self.sid, self.of("question")[0]["question_id"], choice=0)
        await self.finish()
        g = self.snapshot()
        self.assertEqual((g["revision"], g["state"]), (2, "completed"))
        self.assertIn("result.md", g["decisions"][0])
        self.assertTrue(g["evidence"]["analyze"])

    async def test_steer_during_approval_stops_outdated_file_write(self):
        store.set_perm_mode(self.sid, "ask")
        self.script({"calls": [WRITE]}, {"text": "변경 요청에 따라 저장하지 않았습니다."})
        runner.start_turn(self.sid, "result.md에 저장해")
        await self.until(lambda: bool(self.of("approval")))
        self.assertEqual(self.snapshot()["state"], "waiting_approval")
        runner.start_turn(self.sid, "그건 됐고 저장하지 마", mode="steer")
        runner.decide(self.sid, self.of("approval")[0]["approval_id"], "allow")
        await self.finish()
        self.assertFalse(os.path.exists(os.path.join(self.folder, "result.md")))
        self.assertEqual(self.snapshot()["revision"], 2)

    async def test_must_observe_source_and_final_file_before_action(self):
        store.update_session(self.sid, connectors=["send"])
        original = agentic_tools.run_tool
        sent = []

        def tool(session, name, args, *rest):
            if name == "mcp_tool":
                sent.append(args)
                return True, "성공", "발송 성공", {}
            return original(session, name, args, *rest)

        with patch.object(agentic_tools, "mcp_kind", return_value="action"), \
                patch.object(agentic_tools, "classify", return_value=None), \
                patch.object(agentic_tools, "run_tool", side_effect=tool):
            self.script({"calls": [SEND]}, {"calls": [READ, WRITE, SEND]}, {"calls": [VERIFY, SEND]},
                        {"calls": [SEND]}, {"text": "발송 완료."})
            await self.turn(REQUEST + " 내게 메일 전송해줘.")
        self.assertEqual(len(sent), 1)
        self.assertEqual([p["ok"] for p in self.of("tool_result") if p["tool"] == "mcp_tool"], [False]*3 + [True])
        self.assertEqual(self.snapshot()["state"], "completed")

    async def test_no_mcp_execution_after_denial(self):
        store.update_session(self.sid, connectors=["send"])
        self.script({"calls": [SEND]}, {"calls": [COPY]}, {"text": "거절로 발송하지 않았습니다."})
        with patch.object(agentic_tools, "mcp_kind", return_value="action"), patch.object(agentic_tools, "run_tool") as tool:
            runner.start_turn(self.sid, "메일 전송해줘")
            await self.until(lambda: bool(self.of("approval")))
            runner.decide(self.sid, self.of("approval")[0]["approval_id"], "deny")
            await self.finish()
        self.assertEqual(tool.call_count, 0)
        self.assertEqual(self.snapshot()["state"], "blocked")
        self.assertEqual(len([r for r in self.of("approval") if r["decision"] == "pending"]), 1)

    async def test_send_is_deferred_even_before_read_in_same_round(self):
        tool = self.enable_action((True, "OK", "sent", {}))
        # Read is simulated. Only the second send, after observing it, can go through.
        self.script({"calls": [SEND, READ]}, {"calls": [SEND]}, {"text": "발송 완료."})
        await self.turn("메일로 전송해줘.")
        self.assertEqual([x.args[1] for x in tool.call_args_list], ["read_file", "mcp_tool"])
        self.assertEqual(self.snapshot()["state"], "completed")

    async def test_wrong_channel_cannot_count_as_delivery(self):
        tool = self.enable_action((True, "OK", "sent", {}))
        self.script({"calls": [SEND]}, {"text": "Teams 전송 완료."}, {"text": "발송 불가."})
        await self.turn("나에게 Teams로 전송해줘")
        self.assertFalse(tool.called)
        self.assertNotEqual(self.snapshot()["state"], "completed")

    async def test_successful_send_not_replayed_with_rewritten_content(self):
        tool = self.enable_action((True, "OK", "sent", {}))
        self.script({"calls": [SEND]}, {"calls": [("mcp_tool", dict(SEND[1], inputs_json='{"a":9}'))]},
                    {"text": "발송 완료."})
        await self.turn("내게 Outlook 메일로 보내줘")
        self.assertEqual(tool.call_count, 1)
        self.assertEqual(len(self.snapshot()["evidence"]["send"]), 1)

    async def test_draft_only_does_not_send(self):
        tool = self.enable_action((True, "OK", "sent", {}))
        self.script({"calls": [SEND]}, {"text": "초안을 준비했습니다."})
        await self.turn("이메일 초안만 작성해줘. 발송하지 마.")
        self.assertFalse(tool.called)

    async def test_explicit_positive_semantic_evidence(self):
        async def classify(prompt, system, tier="lite"):
            if tier == "main":
                return {"requirements": [{"kind": "analyze", "quote": "합계"}]}
            samples = json.loads(prompt)["observations"]
            key = next(k for k, value in samples.items() if "합계 230" in value)
            return {"checks": [{"index": 0, "id": key, "quote": "합계 230", "ok": True}]}
        self.script({"calls": [READ, WRITE, VERIFY]}, {"text": "합계 230, 3월 누락."})
        with patch.object(goals, "structured", side_effect=classify), patch.object(goals.settings, "AGENTIC_CHECK_JUDGE", True):
            await self.turn(REQUEST)
        self.assertEqual(self.snapshot()["state"], "completed")
        self.assertEqual(self.of("summary")[-1]["goal_review_calls"], 1)

    async def test_json_mode_bare_arrays_still_require_matching_quotes(self):
        g = goals.Goal.start(store.get_session(self.sid), 15, REQUEST)
        g.facts = [{"tool": "read_file", "status": "observed", "id": "c1", "revision": 1}]
        g.excerpts = {"c1": "1,90"}
        with patch.object(goals.settings, "AGENTIC_CHECK_JUDGE", True), patch.object(goals.llm, "generate", side_effect=[
                [{"kind": "analyze", "quote": "합계"}, {"kind": "send", "quote": "보내줘"}],
                [{"index": 0, "ok": True, "id": "c1", "quote": "1,90"}],
                [{"index": 0, "ok": True, "id": "c1", "quote": "1,900"}]]):
            await g.plan()
            self.assertEqual(g.conditions, [{"kind": "analyze", "quote": "합계"}])
            self.assertEqual(await verify.semantic_check(g, "1월 합계 90"), [])
            self.assertTrue(await verify.semantic_check(g, "1월 합계 900"))

    async def test_same_round_write_waits_for_answer(self):
        self.script({"calls": [("ask_user", {"question": "저장 위치는?", "options": ["result.md", "other.md"]}), WRITE]},
                    {"calls": [("write_file", {"path": "other.md", "content": "안녕"})]}, {"text": "저장 완료."})
        runner.start_turn(self.sid, "경로를 물어보고 저장해줘")
        await self.until(lambda: bool(self.of("question")))
        runner.answer_question(self.sid, self.of("question")[0]["question_id"], choice=1)
        await self.finish()
        self.assertFalse(os.path.exists(os.path.join(self.folder, "result.md")))
        self.assertTrue(os.path.exists(os.path.join(self.folder, "other.md")))

    async def test_subagent_cannot_send_and_parent_receives_failed_evidence(self):
        tool = self.enable_action((True, "성공", "sent", {}))
        self.script({"calls": [("task", {"description": "준비", "preset": "worker", "prompt": "자료 준비"})]},
                    {"calls": [SEND]}, {"text": "승인하지 않아 보내지 못했습니다."},
                    {"text": "전송할 수 없습니다."})
        await self.turn("자료를 메일로 보내줘")
        self.assertFalse(tool.called)
        self.assertTrue(any(f.get("child") and f["status"] == "blocked" for f in self.snapshot()["facts"]))
        self.assertNotEqual(self.snapshot()["state"], "completed")

    async def test_stall_terminates_and_does_not_run_late_calls(self):
        fake = self.script(*[{"calls": [READ]}]*12, {"calls": [WRITE]})
        await self.turn("sales.csv 읽어줘")
        self.assertLess(len(fake.top()), 12)
        self.assertIn("반복", self.of("assistant")[-1]["text"])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "result.md")))

    async def test_missing_source_not_replaced_by_self_written_file(self):
        self.script({"calls": [WRITE, VERIFY]}, {"text": "완료."}, {"text": "완료."})
        await self.turn(REQUEST)
        self.assertNotEqual(self.snapshot()["state"], "completed")
        self.assertTrue(any("sales.csv" in issue for issue in self.snapshot()["issues"]))

    async def test_simple_answer_has_no_auxiliary_model_calls(self):
        self.script({"text": "안녕하세요."})
        with patch.object(goals, "structured") as model:
            await self.turn("안녕")
        self.assertFalse(model.called)
        self.assertEqual(self.of("summary")[-1]["goal_status"], "completed")
