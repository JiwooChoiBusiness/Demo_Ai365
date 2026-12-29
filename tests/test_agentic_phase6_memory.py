# -*- coding: utf-8 -*-
"""Agentic 6차 K(2026-12-27, 2단계 A): 대화 전체 기억. 맨 위 루프의 호출마다 모델이 낸 호출 파트(이름 · 인자 · id · 서명)와 모델이 받은 결과
전체가 agentic_memory 에 남고, 다음 턴은 압축 지점 뒤의 모든 턴을 원래 모양(스티어링은 들어간 자리)으로 다시 싣는다. 서명은 같은 모델이면
그대로, 다른 모델이면 이번 턴은 검증 건너뛰기 값 · 지난 턴은 뺀다(실 Gemini 실측). 같은 파일 · 같은 범위의 앞선 읽기는 REREAD_NOTE, 50MB 상한은
오래된 본문부터 버린다, 예산을 넘으면 오래된 턴만 요약으로 접는다(keep_from), 다시 시도는 이미 한 도구 결과를 이어서 쓴다, 세션을 지우면
기억 · 첨부도 지운다, 도구 기록(lp.ledger)의 모양(2B 와 나눈 계약). 가짜 모델 · 임시 DB.
Agentic phase 6 K (2026-12-27, stage 2A): whole-conversation memory. Per top-level call the model's call part and the full result it
received are kept, and the next turn replays every turn after the compaction point in its original shape. Signatures stay for the
same model and are replaced (current turn) or dropped (past turns) for another model, as measured on the real models; an earlier
read of the same file and range becomes REREAD_NOTE, the 50 MB cap drops the oldest bodies, an over-budget history folds only its
oldest turns (keep_from), a retry continues from finished tool results, deleting a session removes its memory and attachments,
and the shape of the tool record (lp.ledger) agreed with 2B. Fake models, temp DB."""
import base64
import json
import os
import unittest
from unittest.mock import patch

from agentic6_helpers import Case6, H, F, L, write
from app import agentic_runner as runner, agentic_store, agentic_tools, llm


def read(path: str, **extra) -> dict:
    return {"name": "read_file", "args": {"path": path, **extra}}


class MemoryReplayTests(Case6):
    async def test_full_results_and_call_parts_are_remembered_and_replayed_in_the_next_turn(self):
        body = "\n".join(f"{n:05d} 줄 내용 abcdefghij" for n in range(1, 1100)) + "\n끝값=QX-7781\n"
        write(os.path.join(self.folder, "big.txt"), body)
        fake = self.script({"model": H, "calls": [{**read("big.txt"), "id": "fc1", "thought_signature": b"sig-H"}]},
                           {"model": H, "text": "다 읽었습니다."}, {"model": H, "text": "QX-7781 입니다."})
        await self.turn("big.txt 를 읽어")
        call_id = self.of("tool_call")[0]["call_id"]
        event_detail = self.of("tool_result")[0]["detail"]
        self.assertLessEqual(len(event_detail), agentic_tools.EVENT_DETAIL_MAX)          # 화면용 이벤트는 그대로 잘린다 / events stay cut
        self.assertNotIn("QX-7781", event_detail)
        mem = agentic_store.get_memory(self.sid)[call_id]
        self.assertEqual(mem["model"], H)
        # pos = 라운드 안에서 모델이 낸 차례(2A 수정: 병렬 호출 재생 차례) / pos = the model's order in the round (stage-2A fix)
        self.assertEqual(mem["call"], {"name": "read_file", "args": {"path": "big.txt"}, "id": "fc1",
                                       "sig": base64.b64encode(b"sig-H").decode("ascii"), "pos": 0})
        self.assertIn("끝값=QX-7781", mem["response"]["detail"])                         # 모델이 받은 결과 전체 / the full result
        await self.turn("마지막 값이 뭐였지?")
        hist = fake.top()[2]["messages"]
        self.assertEqual([m["role"] for m in hist], ["user", "assistant", "tool", "assistant", "user"])
        self.assertEqual(hist[1]["calls"], [{"name": "read_file", "args": {"path": "big.txt"}, "id": "fc1",
                                             "thought_signature": b"sig-H", "sig_model": H}])
        result = hist[2]["results"][0]
        self.assertEqual((result["name"], result["id"]), ("read_file", "fc1"))
        self.assertIn("끝값=QX-7781", result["response"]["detail"])
        self.assertGreater(len(result["response"]["detail"]), agentic_tools.EVENT_DETAIL_MAX)
        self.assertEqual((hist[3]["content"], hist[4]["content"]), ("다 읽었습니다.", "마지막 값이 뭐였지?"))
        # 답한 모델이 이벤트에도 남는다(E) / the answering model is in the events too (E)
        self.assertEqual([a.get("model") for a in self.of("assistant")], [H, H])

    async def test_the_current_turn_calls_carry_the_model_that_made_their_signature(self):
        fake = self.script({"model": H, "calls": [{**read("README.md"), "thought_signature": b"s1"}]},
                           {"model": F, "calls": [{**read("README.md", offset=2), "thought_signature": b"s2"}]},
                           {"model": F, "text": "끝"})
        await self.turn("두 번 읽어")
        third = fake.top()[2]["messages"]
        self.assertEqual([(c.get("thought_signature"), c.get("sig_model")) for m in third for c in m.get("calls", [])],
                         [(b"s1", H), (b"s2", F)])
        # llm 이 부르는 모델이 F 면: H 가 낸 이번 턴 서명은 검증 건너뛰기 값, F 의 서명은 그대로 / for F: H's becomes the skip value
        contents = llm._to_contents(third, F)   # noqa: SLF001
        sigs = [p.thought_signature for c in contents for p in c.parts if p.function_call]
        self.assertEqual(sigs, [llm.SKIP_SIGNATURE, b"s2"])

    def test_signature_policy_same_model_keeps_current_turn_skips_past_turn_drops(self):
        msgs = [{"role": "user", "content": "a"},
                {"role": "assistant", "content": "", "calls": [{"name": "x", "args": {}, "thought_signature": b"P", "sig_model": H},
                                                              {"name": "y", "args": {}}]},
                {"role": "tool", "results": [{"name": "x", "response": {"ok": True}}, {"name": "y", "response": {"ok": True}}]},
                {"role": "assistant", "content": "답"},
                {"role": "user", "content": "b"},
                {"role": "assistant", "content": "", "calls": [{"name": "x", "args": {}, "thought_signature": b"C", "sig_model": H}]},
                {"role": "tool", "results": [{"name": "x", "response": {"ok": True}}]}]

        def sigs(model):
            return [p.thought_signature for c in llm._to_contents(msgs, model) for p in c.parts if p.function_call]   # noqa: SLF001
        self.assertEqual(sigs(H), [b"P", None, b"C"])                                   # 같은 모델 = 그대로 / same model: as received
        self.assertEqual(sigs(F), [None, None, llm.SKIP_SIGNATURE])                      # 다른 모델: 지난 턴 뺌 · 이번 턴 건너뛰기 값
        self.assertEqual(sigs(None), [b"P", None, b"C"])                                 # 모델을 모르면 그대로 / unknown model: unchanged
        plain = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "",
                                                   "calls": [{"name": "x", "args": {}, "thought_signature": b"Q"}]}]
        self.assertFalse(llm._model_dependent(plain))   # noqa: SLF001 (표시가 없으면 종전 경로 / no marks: the old path)
        self.assertEqual([p.thought_signature for c in llm._to_contents(plain, F) for p in c.parts if p.function_call],   # noqa: SLF001
                         [b"Q"])

    async def test_rereads_of_the_same_file_and_range_keep_only_the_latest_whole(self):
        fake = self.script({"model": H, "calls": [read("README.md")]}, {"model": H, "text": "첫 답"},
                           {"model": H, "calls": [read("README.md"), read("README.md", offset=2)]}, {"model": H, "text": "둘째 답"},
                           {"model": H, "text": "셋째 답"})
        await self.turn("읽어")
        await self.turn("또 읽어")
        await self.turn("요약해")
        hist = fake.top()[4]["messages"]
        tools = [m for m in hist if m["role"] == "tool"]
        self.assertEqual(tools[0]["results"][0]["response"]["detail"], runner.REREAD_NOTE)   # 앞의 같은 읽기 / the earlier same read
        self.assertIn("This is teh demo.", tools[1]["results"][0]["response"]["detail"])     # 가장 나중 것 / the latest
        self.assertIn("This is teh demo.", tools[1]["results"][1]["response"]["detail"])     # 다른 범위는 그대로 / another range stays
        self.assertEqual(runner._dedupe_reads([]), 0)   # noqa: SLF001

    async def test_steers_replay_where_they_went_in(self):
        import threading
        release, entered = threading.Event(), threading.Event()
        self.gates.append(release)

        def held():
            entered.set()
            release.wait(10)
            return {"model": H, "calls": [read("README.md")]}
        fake = self.script(held, {"model": H, "text": "반영"}, {"model": H, "text": "다음 답"})
        runner.start_turn(self.sid, "폴더 봐")
        await self.until(entered.is_set)
        runner.start_turn(self.sid, "README 도")
        release.set()
        await self.finish()
        await self.turn("다음")
        hist = fake.top()[2]["messages"]
        self.assertEqual([(m["role"], m.get("content")) for m in hist if m["role"] != "tool"],
                         [("user", "폴더 봐"), ("assistant", ""), ("user", runner.STEER_PREFIX + "README 도"),
                          ("assistant", "반영"), ("user", "다음")])


class MemoryLimitsTests(Case6):
    async def test_the_cap_drops_the_oldest_bodies_and_replay_falls_back_to_the_cut_event(self):
        write(os.path.join(self.folder, "a.txt"), "\n".join("가" * 50 for _ in range(600)) + "\nA끝\n")   # 약 9만 바이트 / ~90 KB
        write(os.path.join(self.folder, "b.txt"), "\n".join("나" * 50 for _ in range(600)) + "\nB끝\n")
        self.stack.enter_context(patch.object(agentic_store, "MEMORY_MAX_BYTES", 120_000))
        fake = self.script({"model": H, "calls": [read("a.txt")]}, {"model": H, "text": "a"},
                           {"model": H, "calls": [read("b.txt")]}, {"model": H, "text": "b"}, {"model": H, "text": "c"})
        await self.turn("a")
        await self.turn("b")
        mem = agentic_store.get_memory(self.sid)
        a_id, b_id = [c["call_id"] for c in self.of("tool_call")]
        self.assertTrue(mem[a_id]["dropped"])                                            # 오래된 본문부터 / the oldest first
        self.assertFalse(mem[b_id]["dropped"])
        self.assertLessEqual(agentic_store.memory_bytes(self.sid), 120_000)
        await self.turn("c")
        tools = [m for m in fake.top()[4]["messages"] if m["role"] == "tool"]
        self.assertTrue(tools[0]["results"][0]["response"]["detail"].endswith(runner.RESULT_CUT_NOTE))   # 이벤트의 자른 글 / cut
        self.assertIn("B끝", tools[1]["results"][0]["response"]["detail"])

    async def test_old_turns_fold_into_a_summary_and_the_newest_stay_whole(self):
        for n in range(3):
            write(os.path.join(self.folder, f"f{n}.txt"), f"파일{n} " + "x" * 3000 + "\n")
        fake = self.script({"model": H, "calls": [read("f0.txt")]}, {"model": H, "text": "답0"},
                           {"model": H, "calls": [read("f1.txt")]}, {"model": H, "text": "답1"},
                           {"model": H, "calls": [read("f2.txt")]}, {"model": H, "text": "답2"},
                           {"model": H, "text": "답3"})
        for n in range(3):
            await self.turn(f"요청{n}")
        seen = []

        def summarize(texts, cap=runner.SUMMARY_CAP):
            seen.append(list(texts))
            return "요약: 요청0 · 요청1 을 했다"
        sizes = []
        session = agentic_store.get_session(self.sid)
        mem = agentic_store.get_memory(self.sid)
        for t in runner._turns(self.sid, 0, 1 << 62):   # noqa: SLF001
            sizes.append(sum(runner._msg_chars(m) for m in runner._turn_block(t, mem)))   # noqa: SLF001
        # 임계 = 전체보다 조금 작게, 절반 = 마지막 턴 하나만 들어가게 / threshold just under the total, half fits the newest turn only
        with patch.object(runner, "system_prompt", lambda *a, **k: "SYS"), patch.object(runner, "summarize", summarize), \
                patch.object(runner, "CONTEXT_TOKENS", 1):
            agentic_store.put_settings({"budgets": {"compact_pct": 50}})
            total = 3 + sum(sizes)
            limit_chars = total - 10
            # CONTEXT_TOKENS × 2.5 × 50% = limit → CONTEXT_TOKENS = limit / 1.25
            with patch.object(runner, "CONTEXT_TOKENS", limit_chars / 1.25):
                plan = runner._needs_compact(session, agentic_store.get_settings())   # noqa: SLF001
                self.assertEqual(plan, {"keep_from": runner._turns(self.sid, 0, 1 << 62)[2]["seq"]})   # noqa: SLF001
                await self.turn("요청3")
        comp = self.of("compact")[-1]
        self.assertEqual((comp["scope"], comp["keep_from"]), ("history", plan["keep_from"]))
        self.assertTrue(any("요청0" in t for t in seen[0]) and not any("요청2" in t for t in seen[0]))   # 오래된 턴만 / old turns only
        hist = fake.top()[-1]["messages"]
        self.assertEqual(hist[0]["content"], "(이전 대화 요약)\n요약: 요청0 · 요청1 을 했다")
        self.assertEqual([m.get("content") for m in hist if m["role"] == "user"][1:], ["요청2", "요청3"])   # 남긴 턴 그대로 / kept turn
        self.assertTrue(any(m["role"] == "tool" for m in hist))

    async def test_deleting_a_session_drops_its_memory_and_attachments(self):
        self.script({"model": H, "calls": [read("README.md")]}, {"model": H, "text": "끝"})
        await self.turn("읽어")
        self.assertTrue(agentic_store.get_memory(self.sid))
        agentic_store.save_attachment(self.sid, "u1_1.png", b"\x89PNG fake")
        folder = agentic_store.attach_dir(self.sid)
        self.assertTrue(folder.is_dir())
        self.assertTrue(agentic_store.delete_session(self.sid))
        self.assertEqual(agentic_store.get_memory(self.sid), {})
        self.assertFalse(folder.exists())
        # 세션 id 모양이 아니면 경로를 만들지 않는다 / no path for a malformed session id
        self.assertIsNone(agentic_store.attach_dir("../x"))
        self.assertIsNone(agentic_store.save_attachment(self.sid, "../evil.png", b"x"))


class RetryContinueTests(Case6):
    async def test_a_retry_after_tool_results_continues_instead_of_resending(self):
        fake = self.script({"model": H, "calls": [read("README.md")]}, llm.ModelBusyError("전 키 실패"),
                           {"model": H, "text": "이어서 끝냈습니다."})
        await self.turn("README 고쳐")
        self.assertIs(self.of("error")[-1]["retryable"], True)
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        msgs = fake.top()[2]["messages"]
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "tool", "user"])
        self.assertEqual((msgs[0]["content"], msgs[1]["calls"][0]["name"], msgs[3]["content"]),
                         ("README 고쳐", "read_file", runner.RETRY_NOTE))
        self.assertNotIn(runner.NO_ANSWER, json.dumps([m.get("content") for m in msgs], ensure_ascii=False))
        self.assertEqual(self.of("assistant")[-1]["text"], "이어서 끝냈습니다.")
        # 다음 턴의 기록도 같은 모양(요청은 한 번) / the next turn's history has the same shape (the request once)
        fake = self.script({"model": H, "text": "네"})
        await self.turn("고마워")
        hist = fake.top()[0]["messages"]
        self.assertEqual([m.get("content") for m in hist if m["role"] == "user"], ["README 고쳐", runner.RETRY_NOTE, "고마워"])

    def test_a_retry_of_a_failed_retry_still_continues_the_first_turns_results(self):
        call = {"call_id": "c1", "tool": "read_file", "args": {"path": "README.md"}, "label": "", "group": "read", "rid": "r1"}
        agentic_store.record_events(self.sid, [
            ("user", {"text": "고쳐"}), ("tool_call", call),
            ("tool_result", {"call_id": "c1", "tool": "read_file", "ok": True, "summary": "2줄 읽음", "detail": "1\t# 데모"}),
            ("error", {"message": "x", "retryable": True}), ("status", {"state": "error"}),
            ("user", {"text": "고쳐", "retry_of": 1}), ("error", {"message": "y", "retryable": True}), ("status", {"state": "error"}),
            ("user", {"text": "고쳐", "retry_of": 6}), ("assistant", {"text": "끝", "rid": "r9"})])
        self.assertTrue(runner._retry_continues(self.sid, 6))   # noqa: SLF001
        hist = runner._history(self.sid, 1 << 62)   # noqa: SLF001
        self.assertEqual([(m["role"], m.get("content")) for m in hist if m["role"] != "tool"],
                         [("user", "고쳐"), ("assistant", ""), ("user", runner.RETRY_NOTE), ("assistant", "끝")])


class LedgerTests(Case6):
    async def call(self, lp, name, args, raw=None):
        run = runner.Runner(self.sid)
        session = agentic_store.get_session(self.sid)
        return await runner._call(run, lp, session, agentic_store.get_settings(), name, args, raw=raw)   # noqa: SLF001

    async def test_ledger_rows_mark_empty_failed_refused_and_written_results(self):
        lp = runner._Loop(task_id=None, convo=[], history=[])   # noqa: SLF001
        lp.rid, lp.round_model = "r1234567", F
        await self.call(lp, "glob", {"pattern": "*.nothing"})
        await self.call(lp, "read_file", {"path": "없는.txt"})
        await self.call(lp, "write_file", {"path": "새.md", "content": "본문"}, raw={"name": "write_file", "args": {}})
        await self.call(lp, "read_file", {"path": "README.md"})
        rows = lp.ledger
        self.assertEqual([(r["name"], r["ok"], r["executed"], r["empty"]) for r in rows],
                         [("glob", True, True, True), ("read_file", False, True, True), ("write_file", True, True, False),
                          ("read_file", True, True, False)])
        self.assertEqual(rows[2]["written"], os.path.join(self.folder, "새.md"))
        self.assertEqual({(r["group"], r["rid"], r["model"]) for r in rows[2:3]}, {("write", "r1234567", F)})
        # 정책 변경(재검토 fix3 L3): 목록 도구(glob · list_dir …)의 줄에는 받은 목록의 앞부분(peek, 300자까지)이 붙는다. 판정 층이 '이름 · 개수만
        # 근거'로 본다. 다른 도구 줄의 모양은 그대로 / policy change (fix3 L3): listing rows carry the head of the listing (peek, up to
        # 300 chars) for the judge; other rows keep their shape
        self.assertEqual(set(rows[0]), {"call_id", "name", "args", "ok", "executed", "refused", "empty", "written", "group",
                                        "summary", "rid", "model", "peek"})
        self.assertLessEqual(len(rows[0]["peek"]), 300)
        self.assertEqual(set(rows[1]), {"call_id", "name", "args", "ok", "executed", "refused", "empty", "written", "group",
                                        "summary", "rid", "model"})
        # 맨 위 루프의 호출은 기억에도 남는다(서브에이전트 루프는 아니다) / top-level calls are remembered (subagent loops are not)
        self.assertEqual(len(agentic_store.get_memory(self.sid)), 4)
        child = runner._Loop(task_id="tk_x", convo=[], history=[])   # noqa: SLF001
        await self.call(child, "read_file", {"path": "README.md"})
        self.assertEqual(len(agentic_store.get_memory(self.sid)), 4)
        self.assertEqual(child.ledger[0]["rid"], None)

    def test_result_empty_marks(self):
        e = runner._result_empty   # noqa: SLF001
        self.assertTrue(e("bash", True, "종료 코드 0\n(출력 없음)", {"empty": True}))
        self.assertTrue(e("list_dir", True, "proj (0개)\n(비어 있음)", {}))
        self.assertTrue(e("grep", True, "(일치하는 곳이 없습니다)", {}))
        self.assertTrue(e("read_file", True, "(빈 파일)", {}))
        self.assertTrue(e("read_file", False, "파일이 없습니다", {}))
        self.assertFalse(e("read_file", True, "1\t내용", {}))


if __name__ == "__main__":
    unittest.main()
