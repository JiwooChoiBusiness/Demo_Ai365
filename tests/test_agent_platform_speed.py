# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 속도 개선(2026-12-05 사용자 승인, app/agent_platform_runtime.py · app/agent_platform_orchestrator.py · app/llm.py).

- 실행 엔진: 판단 라운드 생각 수준 low, 단계 시간 step_time(model · tool) + done.timeline + tool_result.ms, stream_answer 면 답 조각(say delta)
  · 도구 앞 설명이던 조각은 reset · 구조화된 결과는 흘리지 않음 · 흘려 받기가 끊기면 비스트림으로 한 번 다시
- 오케스트레이터: @지정 · 하나뿐이면 고르기 LLM 없이 바로(답 = 그 에이전트 답, 쓰기 확인이면 정해진 안내), LLM 이 고른 단일 에이전트는 finish 로
  정리 호출 없이, 여러 에이전트 finish 는 답을 이어 붙임, 정리 글은 조각으로 흘리고 미리 흘린 에이전트 답은 먼저 버림, lite 첫 응답이 늦으면 3.5-flash +
  lite 쉼, lite 응답이 이상하면(함수 호출을 글로 씀) 3.5-flash 로 다시(쉬지 않음), 함수 호출 흉내 글은 흘리지 않음
- llm: thinking · tools + calls 선택 인자는 기본값이면 종전 그대로
실제 LLM · DB 없음(llm.generate_calls · llm.stream 을 가짜로).

Speed work (approved 2026-12-05): low thinking, step_time events and timelines, opt-in answer streaming with resets, direct calls with
no routing call, the finish shortcut, joined answers, streamed composing, the lite fallbacks and rest, and llm defaults unchanged.
No real LLM or DB (generate_calls and stream are faked)."""
import copy
import inspect
import json
import threading
import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import agent_platform_orchestrator as orch
from app import agent_platform_runtime as rt
from app import llm
from test_agent_platform_orchestrator import BANK, ORCH, SHIP, Router, fake_llm
from test_agent_platform_runtime import call, kinds, of, run, scripted


def says(events):
    return [d for k, d in events if k == "say"]


def pieces(events):
    """맨 위 say 조각을 reset 까지 반영해 이어 붙인다 / the top-level pieces joined, resets applied"""
    text = ""
    for d in says(events):
        if d.get("delta"):
            text = "" if d.get("reset") else text + d["text"]
    return text


def orchestrate(router, **over):
    body = {"message": "DRAM-KIT 재고 알려 줘", "agents": [copy.deepcopy(SHIP), copy.deepcopy(BANK)]}
    body.update(over)
    events = []
    with fake_llm(router):
        out = orch.run_orchestration(orch.prepare(orch.OrchestrateIn.model_validate(body), ""), lambda k, d: events.append((k, d)))
    return out, events


class RuntimeSpeedTests(unittest.TestCase):
    def test_low_thinking_and_step_times(self):
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""}, {"calls": [], "text": "주문을 확인했습니다."})
        out, events = run(fake)
        self.assertEqual([s["thinking"] for s in seen], ["low", "low"])
        steps = of(events, "step_time")
        self.assertEqual([(s["scope"], s.get("round"), s["label"]) for s in steps],
                         [("model", 1, "도구 고르기"), ("tool", None, "웹 주문 조회"), ("model", 2, "답 쓰기")])
        self.assertEqual(steps[1]["id"], "c1")
        for s in steps:
            self.assertIsInstance(s["ms"], int)
        self.assertEqual((steps[0]["model"], steps[0]["first_ms"] <= steps[0]["ms"]), (rt.MODELS[0], True))
        self.assertEqual(out["timeline"], steps)
        self.assertIsInstance(of(events, "tool_result")[0]["ms"], int)
        self.assertNotIn("delta", json.dumps(says(events)))                    # 기본은 조각 없음 / no pieces by default
        self.assertNotIn("fallback", steps[0])                                 # 1순위가 답했다 / the first model answered

    def test_a_later_chain_model_is_marked_as_a_fallback(self):
        fake, _ = scripted({"calls": [], "text": "답입니다."})

        def later(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
            llm.logger.warning("폴백 모델로 응답: %s", models[1])
            return fake(msgs, system=system, tools=tools, tier=tier, models=models, thinking=thinking)
        with self.assertLogs(llm.logger, "WARNING"):
            out, events = run(later)
        step = of(events, "step_time")[0]
        self.assertEqual((step["model"], step["fallback"]), (rt.MODELS[1], "chain"))

    def test_stream_answer_sends_pieces_then_the_final(self):
        answer = "WEB-1203-005 주문은 다온전자의 2개 품목 주문입니다."
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""}, {"calls": [], "text": answer})
        out, events = run(fake, stream_answer=True)
        self.assertEqual([s["via"] for s in seen], ["stream", "stream"])
        self.assertEqual(pieces(events), answer)
        self.assertTrue(all(d.get("delta") for d in says(events)[:-1]))
        self.assertEqual(says(events)[-1], {"text": answer, "final": True})
        self.assertNotIn("reset", json.dumps(says(events)))
        self.assertEqual(seen[1]["msgs"][-2]["calls"], [call("order_read", orderId="WEB-1203-005")])   # 흘려 받은 호출도 그대로 / calls kept

    def test_narration_pieces_are_reset_before_the_tools(self):
        fake, _ = scripted({"calls": [call("order_read", orderId="WEB-1")], "text": "주문을 먼저 확인하겠습니다."},
                           {"calls": [], "text": "확인했습니다."})
        out, events = run(fake, stream_answer=True)
        names = [("reset" if d.get("reset") else "delta" if d.get("delta") else "final" if d["final"] else "narration") for d in says(events)]
        first_reset = names.index("reset")
        self.assertEqual(set(names[:first_reset]), {"delta"})                  # 설명 조각 → 버리기 → 설명 / pieces, reset, narration
        self.assertEqual(names[first_reset + 1], "narration")
        self.assertLess(first_reset, kinds(events).index("tool_call"))
        self.assertEqual((pieces(events), out["answer"]), ("확인했습니다.", "확인했습니다."))

    def test_structured_results_never_stream(self):
        fake, seen = scripted({"calls": [], "text": json.dumps({"written": {"so": "SO-1"}})})
        out, events = run(fake, stream_answer=True, output_example={"written": {"so": "SO-0"}})
        self.assertEqual((seen[0]["via"], out["result"]), ("calls", {"written": {"so": "SO-1"}}))
        self.assertFalse([d for d in says(events) if d.get("delta")])

    def test_a_broken_stream_retries_without_streaming(self):
        fake, seen = scripted({"calls": [], "text": "끝까지 받은 답입니다."})

        def broken(msgs, system=None, tier="main", models=None, thinking=None, tools=None, calls=None):
            def gen():
                yield "중간에 "
                yield "끊긴 "
                raise RuntimeError("stream broke")
            return gen()
        events = []
        with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", broken), self.assertLogs(rt.logger, "WARNING"):
            out = rt.run_turn(rt.prepare(rt.ChatIn.model_validate({"mode": "test", "message": "질문", "agent": {"name": "a"},
                                                                     "stream_answer": True}), ""), lambda k, d: events.append((k, d)))
        self.assertEqual((out["answer"], seen[0]["via"]), ("끝까지 받은 답입니다.", "calls"))
        self.assertIn({"text": "", "final": False, "delta": True, "reset": True}, says(events))
        self.assertEqual(pieces(events), "")                                   # 끊긴 조각은 버렸다 / the broken pieces were dropped
        self.assertEqual(says(events)[-1], {"text": "끝까지 받은 답입니다.", "final": True})


class OrchestratorSpeedTests(unittest.TestCase):
    def setUp(self):
        orch._LITE["rest_until"] = 0.0
        self.addCleanup(orch._LITE.update, {"rest_until": 0.0})
        lite = patch.object(orch, "LITE_FIRST", True)      # 이 묶음은 lite 먼저 경로를 본다(기본은 끔) / this class covers the lite-first path
        lite.start()
        self.addCleanup(lite.stop)

    def test_a_target_runs_directly_with_no_routing_call(self):
        history = [{"role": "user", "content": "어제 입금은?"}, {"role": "assistant", "content": "어제는 2건이었습니다."}]
        r = Router([], **{"은행 입금 대사": [{"calls": [call("bank_deposit_read", date="2026-12-03")], "text": ""},
                                          {"calls": [], "text": "오늘 입금은 3건입니다."}]})
        out, events = orchestrate(r, message="오늘은?", target_agent_id="bank-recon", stream_answer=True, history=history)
        self.assertEqual(r.seen[ORCH], [])                                     # 고르기 LLM 없음 / no routing call
        self.assertEqual(of(events, "agent_call"), [{"call_id": "a1", "agent_id": "bank-recon", "name": "은행 입금 대사", "request": "오늘은?",
                                                    "parallel": 1, "batch_size": 1, "direct": True}])
        self.assertNotIn("thinking", kinds(events))                            # 맨 위 생각 과정 없음 / no top-level thinking
        self.assertEqual(r.seen["은행 입금 대사"][0]["msgs"], history + [{"role": "user", "content": "오늘은?"}])
        self.assertEqual([x["via"] for x in r.seen["은행 입금 대사"]], ["stream", "stream"])
        self.assertEqual((pieces(events), says(events)[-1]), ("오늘 입금은 3건입니다.", {"text": "오늘 입금은 3건입니다.", "final": True}))
        self.assertEqual(kinds(events)[-1], "say")
        self.assertEqual({k: out[k] for k in ("answer", "stopped", "rounds", "agent_calls", "direct", "model")},
                         {"answer": "오늘 입금은 3건입니다.", "stopped": "end", "rounds": 0, "agent_calls": 1, "direct": True,
                          "model": rt.MODELS[0]})
        self.assertEqual([(s["scope"], s["label"]) for s in out["timeline"]], [("agent", "은행 입금 대사")])
        nested_steps = [s for s in of(events, "step_time") if s["scope"] in ("model", "tool")]
        self.assertEqual({(s["call_id"], s["agent_id"]) for s in nested_steps}, {("a1", "bank-recon")})

    def test_a_single_agent_list_is_direct_and_a_direct_handoff_is_a_fixed_line(self):
        r = Router([], **{"은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        out, _ = orchestrate(r, agents=[copy.deepcopy(BANK)])
        self.assertEqual((out["direct"], out["answer"], r.seen[ORCH]), (True, "입금 3건", []))
        r = Router([], **{"출하 준비 점검": [{"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""}]})
        out, events = orchestrate(r, target_agent_id="ship-check", message="다온전자 DRAM-KIT 5개 등록해 줘")
        summary = "판매 주문 등록 · 고객사 이름 다온전자 · 품목 코드 DRAM-KIT · 주문 수량 5"
        self.assertEqual(out["answer"], orch.DIRECT_HANDOFF.format(name="출하 준비 점검") + "\n- " + summary)
        self.assertEqual(of(events, "handoff")[0]["request"], "다온전자 DRAM-KIT 5개 등록해 줘")

    def test_a_routed_single_agent_finishes_without_composing(self):
        answer = "DRAM-KIT 가용 재고는 120개입니다(시험용 예시 응답 기준)."
        r = Router([{"calls": [call("ask_bank_recon", request="오늘 입금 확인")], "text": ""}, {"calls": [call("finish")], "text": ""}],
                   **{"은행 입금 대사": [{"calls": [], "text": answer}]})
        out, events = orchestrate(r, stream_answer=True)
        self.assertEqual((out["answer"], out["rounds"], out["direct"]), (answer, 2, False))
        self.assertEqual([(s["scope"], s["label"]) for s in out["timeline"]],
                         [("route", "에이전트 고르기"), ("agent", "은행 입금 대사"), ("route", "마무리 판단")])
        self.assertEqual(pieces(events), answer)                                # 미리 흘린 에이전트 답이 곧 최종 답 / the early pieces stand
        self.assertNotIn("reset", json.dumps(says(events)))
        self.assertEqual(says(events)[-1], {"text": answer, "final": True})

    def test_composing_streams_after_dropping_the_early_agent_pieces(self):
        compose = "재고는 120개이고, 다른 확인 결과도 함께 정리했습니다. 필요하면 더 물어봐 주세요."
        r = Router([{"calls": [call("ask_bank_recon", request="오늘 입금 확인")], "text": ""}, {"calls": [], "text": compose}],
                   **{"은행 입금 대사": [{"calls": [], "text": "입금 3건입니다."}]})
        out, events = orchestrate(r, stream_answer=True)
        flags = [("reset" if d.get("reset") else "delta") for d in says(events) if d.get("delta")]
        self.assertIn("reset", flags)                                          # 미리 흘린 답을 버리고 / early pieces dropped
        self.assertEqual((pieces(events), out["answer"]), (compose, compose))
        self.assertEqual(out["timeline"][-1]["scope"], "compose")

    def test_finish_after_several_agents_composes_text_only_and_is_ignored_next_to_calls(self):
        compose = "출하는 가능하고, 오늘 입금은 3건입니다. 두 결과를 함께 정리했습니다."
        r = Router([{"calls": [call("ask_ship_check", request="출하 점검"), call("ask_bank_recon", request="입금")], "text": ""},
                    {"calls": [call("finish")], "text": ""}, {"calls": [], "text": compose}],
                   **{"출하 준비 점검": [{"calls": [], "text": "출하 가능"}], "은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        out, events = orchestrate(r, stream_answer=True)
        self.assertEqual((out["answer"], pieces(events)), (compose, compose))
        last = r.seen[ORCH][2]                                                 # 정리 = 함수 선언 없는 글 흘려 받기 / text-only compose
        self.assertEqual((last["system"], last["tools"], last["via"], last["models"]), (orch.COMPOSE_SYSTEM, None, "stream", [orch.LITE]))
        self.assertIn("[에이전트 결과]", last["msgs"][-1]["content"])
        self.assertIn("출하 가능", last["msgs"][-1]["content"])
        self.assertEqual([(s["scope"], s["label"]) for s in out["timeline"]][-2:], [("route", "마무리 판단"), ("compose", "답 정리")])
        r = Router([{"calls": [call("ask_ship_check", request="출하 점검")], "text": ""},
                    {"calls": [call("ask_bank_recon", request="입금"), call("finish")], "text": ""}, {"calls": [], "text": "모두 확인했습니다."}],
                   **{"출하 준비 점검": [{"calls": [], "text": "출하 가능"}], "은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        out, _ = orchestrate(r)
        self.assertEqual((out["answer"], out["agent_calls"]), ("모두 확인했습니다.", 2))
        results = r.seen[ORCH][2]["msgs"][-1]["results"]
        self.assertEqual([x["name"] for x in results], ["ask_bank_recon", "finish"])
        self.assertEqual(results[1]["response"], {"ignored": True, "note": orch.FINISH_IGNORED})

    def test_a_greeting_finishes_at_once_and_a_failed_compose_joins_the_answers(self):
        r = Router([{"calls": [call("finish")], "text": ""}, {"calls": [], "text": "안녕하세요. 에이전트에게 일을 맡겨 보세요."}])
        out, _ = orchestrate(r, message="안녕")
        self.assertEqual((out["answer"], out["agent_calls"]), ("안녕하세요. 에이전트에게 일을 맡겨 보세요.", 0))
        self.assertIn("(없음: 부른 에이전트가 없다)", r.seen[ORCH][1]["msgs"][-1]["content"])

        def broken(msgs):
            raise RuntimeError("compose down")
        r = Router([{"calls": [call("ask_ship_check", request="출하 점검"), call("ask_bank_recon", request="입금")], "text": ""},
                    {"calls": [call("finish")], "text": ""}, broken, broken],
                   **{"출하 준비 점검": [{"calls": [], "text": "출하 가능"}], "은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        with self.assertLogs(orch.logger, "WARNING"):
            out, _ = orchestrate(r)
        self.assertEqual(out["answer"], "[출하 준비 점검] 출하 가능\n\n[은행 입금 대사] 입금 3건")
        self.assertTrue(out["timeline"][-1]["failed"])

    def test_a_slow_lite_falls_back_to_flash_and_rests(self):
        gate = threading.Event()

        def stuck(msgs):
            gate.wait(5)
            return {"calls": [], "text": "늦은 lite 답"}
        r = Router([{"calls": [], "text": "안녕하세요. 무엇을 도와드릴까요?"}, {"calls": [], "text": "두 번째 답입니다."}], lite=[stuck])
        try:
            with patch.object(orch, "LITE_FIRST_SEC", 0.2):
                out, _ = orchestrate(r, message="안녕")
                self.assertEqual((out["answer"], out["model"]), ("안녕하세요. 무엇을 도와드릴까요?", rt.MODELS[0]))
                self.assertEqual(out["timeline"][0]["fallback"], "lite_slow")
                self.assertGreater(orch._LITE["rest_until"], time.monotonic())   # lite 를 쉬게 했다 / lite rests
                events = []
                with patch.object(rt.llm, "generate_calls", r), patch.object(rt.llm, "stream", r.stream):   # 쉼을 지우지 않고 / rest kept
                    out = orch.run_orchestration(orch.prepare(orch.OrchestrateIn.model_validate(
                        {"message": "또", "agents": [copy.deepcopy(SHIP), copy.deepcopy(BANK)]}), ""), lambda k, d: events.append((k, d)))
                self.assertEqual((out["answer"], out["timeline"][0]["fallback"]), ("두 번째 답입니다.", "lite_resting"))
                self.assertEqual([x["via"] for x in r.seen[ORCH]], ["stream", "calls", "calls"])
        finally:
            gate.set()
            for th in threading.enumerate():
                if th.name == "agent-platform-orchestrator-lite":
                    th.join(5)

    def test_an_odd_lite_reply_is_redone_on_flash_without_resting_or_streaming_it(self):
        r = Router([{"calls": [call("ask_bank_recon", request="오늘 입금 확인")], "text": ""}],
                   lite=[{"calls": [], "text": "ask_bank_recon(request='오늘 입금 확인')"}, {"calls": [], "text": "오늘 입금은 3건입니다."}],
                   **{"은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        out, events = orchestrate(r, stream_answer=True)
        self.assertEqual(out["timeline"][0]["fallback"], "lite_odd")
        self.assertEqual(orch._LITE["rest_until"], 0.0)                         # 이상한 응답은 쉬게 하지 않는다 / odd replies do not rest lite
        self.assertNotIn("ask_bank_recon(", json.dumps(says(events), ensure_ascii=False))   # 함수 호출 흉내는 흘리지 않았다 / never streamed
        self.assertEqual([x["models"] for x in r.seen[ORCH]], [[orch.LITE], orch.FLASH, [orch.LITE]])   # lite → 3.5-flash → lite
        self.assertEqual((out["answer"], pieces(events)), ("오늘 입금은 3건입니다.", "오늘 입금은 3건입니다."))

    def test_lite_can_be_switched_off(self):
        r = Router([{"calls": [], "text": "안녕하세요."}])
        with patch.object(orch, "LITE_FIRST", False):
            out, _ = orchestrate(r, message="안녕")
        self.assertEqual(([x["models"] for x in r.seen[ORCH]], out["answer"]), ([orch.FLASH], "안녕하세요."))
        self.assertNotIn("fallback", out["timeline"][0])                        # 처음부터 3.5-flash / flash from the start

    def test_the_endpoint_carries_the_new_fields(self):
        r = Router([], **{"은행 입금 대사": [{"calls": [], "text": "입금 3건입니다."}]})
        client = TestClient(FastAPI())
        client.app.include_router(orch.router)
        with fake_llm(r):
            raw = client.post("/api/agent-platform/orchestrate", json={"message": "입금?", "agents": [copy.deepcopy(SHIP), copy.deepcopy(BANK)],
                                                                         "target_agent_id": "bank-recon", "stream_answer": True}).text
        events = [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in raw.strip().split("\n\n")]
        self.assertEqual(events[-1][0], "done")
        self.assertEqual((events[-1][1]["direct"], pieces(events)), (True, "입금 3건입니다."))


class OrchestratorDefaultTests(unittest.TestCase):
    def test_flash_is_the_default_and_a_chain_fallback_is_marked(self):
        # 2026-12-05 사용자 결정: 고르기 · 정리 = 처음부터 3.5-flash. 체인 다음 모델이 답하면 fallback = chain
        # user decision: routing starts on 3.5-flash; a later chain model marks fallback = chain
        self.assertFalse(orch.LITE_FIRST)
        base = Router([{"calls": [], "text": "안녕하세요."}])

        def later(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
            reply = base(msgs, system, tools, tier, models, thinking)
            llm.logger.warning("폴백 모델로 응답: %s", models[1])            # llm 로테이션이 남기는 그 로그 / the rotation's own log line
            return reply
        later.stream = base.stream
        with self.assertLogs(llm.logger, "WARNING"):
            out, _ = orchestrate(later, message="안녕")
        self.assertEqual([x["models"] for x in base.seen[ORCH]], [orch.FLASH])
        self.assertEqual((out["timeline"][0]["model"], out["timeline"][0]["fallback"]), (orch.FLASH[1], "chain"))


class LlmDefaultsTests(unittest.TestCase):
    def test_new_arguments_default_to_the_old_behaviour(self):
        self.assertEqual(llm._thinking_kw(None), {})
        self.assertEqual(llm._thinking_kw("low")["thinking_config"].thinking_level.value, "LOW")
        expect = {llm.generate_calls: ("models", "thinking"), llm.GeminiClient.generate_calls: ("models", "thinking"),
                  llm.stream: ("models", "thinking", "tools", "calls"), llm.GeminiClient.stream: ("models", "thinking", "tools", "calls")}
        for fn, names in expect.items():
            params = inspect.signature(fn).parameters
            for name in names:
                self.assertIsNone(params[name].default, (fn.__qualname__, name))

    def test_text_and_calls_are_split_from_streamed_parts(self):
        class Part:
            def __init__(self, text=None, fc=None, sig=None, thought=False):
                self.text, self.function_call, self.thought_signature, self.thought = text, fc, sig, thought

        class FC:
            def __init__(self, name, args, id=None):
                self.name, self.args, self.id = name, args, id

        def chunk(*parts):
            return type("C", (), {"candidates": [type("Cand", (), {"content": type("Content", (), {"parts": list(parts)})()})()]})()
        calls = []
        out = list(llm._texts_and_calls(chunk(Part(text="생각", thought=True), Part(text="안녕")),
                                        iter([chunk(Part(fc=FC("inventory_read", {"sku": "A"}, "i1"), sig=b"s")), chunk(Part(text="!"))]), calls))
        self.assertEqual(out, ["안녕", "!"])
        self.assertEqual(calls, [{"name": "inventory_read", "args": {"sku": "A"}, "id": "i1", "thought_signature": b"s"}])


if __name__ == "__main__":
    unittest.main()
