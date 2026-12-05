# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 홈 오케스트레이터(2026-12-04, app/agent_platform_orchestrator.py): 에이전트를 도구로 중첩 실행.

- 한 에이전트(중첩 이벤트 감싸기 · 이 대화를 보지 못함 · 결과), 두 에이전트 한 라운드 = 동시에(장벽으로 증명), 순차(앞 답을 다음 request 에),
  중첩 쓰기 → handoff(확인 · 승인 id 를 홈에 보내지 않음, 쓰기 안 함, confirm_writes 를 보내도 늘 켬)
- 지어낸 에이전트 · 빈 request 거절, 호출 한도 · 라운드 한도, 중첩 호출 60초(그 호출만 실패, 늦은 이벤트 버림), 전체 150초, 멈춤, 에이전트 없음
- 엔드포인트: 이벤트 스트림, 역할(실행 사용자 이상, none 403 은 모델을 부르기 전), 입력 검사 422, 모델 장애 = error 이벤트, 중첩 장애 = 그 호출만
실제 LLM · DB 없음(llm.generate_calls 를 가짜로, access 의 그룹 · 구성원도 가짜로).

The AI Agent platform demo's home orchestrator (2026-12-04): one agent, two agents in one round (concurrency proven with a barrier),
sequential rounds, a nested write turned into a handoff, refusals, the call and round caps, the 60 s nested limit, the 150 s budget,
cancel, no agents, the event stream, roles, 422 checks and failures. No real LLM or DB."""
import copy
import json
import threading
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import access
from app import agent_platform_orchestrator as orch
from app import agent_platform_runtime as rt

ORDER = {"code": "order.read", "name": "웹 주문 조회", "params": [["orderId", "문자", "필수", "WEB-1203-002", "웹 주문 번호"]],
         "sample": {"orderId": "WEB-1203-002", "customer": "다온전자", "count": 2}}
STOCK = {"code": "inventory.read", "name": "재고 조회", "params": [["sku", "문자", "필수", "DRAM-KIT", "품목 코드"]],
         "sample": {"sku": "DRAM-KIT", "available": 120}}
SO = {"code": "salesorder.create", "name": "판매 주문 등록", "write": True,
      "params": [["customer", "문자", "필수", "다온전자", "고객사 이름"], ["sku", "문자", "필수", "DRAM-KIT", "품목 코드"],
                 ["quantity", "숫자", "필수", "5", "주문 수량"]],
      "sample": {"orderId": "ORD-1003", "status": "등록", "erpOrderId": "SO-2026-1203-0042"}}
DEPOSIT = {"code": "bank.deposit.read", "name": "입금 내역 조회", "params": [["date", "날짜", "필수", "2026-12-03", "조회 일자"]],
           "sample": {"date": "2026-12-03", "count": 3, "total": "18,450,000"}}
SHIP = {"id": "ship-check", "name": "출하 준비 점검", "purpose": "웹 주문 번호를 받아 품목별 재고를 확인하고 출하할 수 있으면 판매 주문을 등록합니다.",
        "instructions": "웹 주문을 조회하고 품목마다 재고를 확인한다. 충분하면 판매 주문을 등록한다.", "tools": [ORDER, STOCK, SO]}
BANK = {"id": "bank-recon", "name": "은행 입금 대사", "purpose": "은행 일일 입금 내역을 조회합니다.", "tools": [DEPOSIT]}
ORCH = "__orch__"


def call(name, **args):
    return {"name": name, "args": args}


class Always:
    """대본 끝에 두면 그 답을 계속 돌려준다 / at the end of a script it keeps answering the same"""

    def __init__(self, reply):
        self.reply = reply


class Router:
    """모델 호출을 시스템 프롬프트로 가려 각자의 대본으로 돌려준다(중첩 호출이 동시에 돌아 전역 순서가 섞이기 때문).
    오케스트레이터의 lite 시도(흘려 받기)도 같은 대본을 쓰고, lite= 를 주면 lite 시도만 따로 그 대본을 쓴다. 대본이 없는 오케스트레이터
    호출은 시험을 깨뜨린다(바로 부르기에는 고르기 LLM 이 없어야 한다).
    routes each model call by its system prompt to its own script (nested calls run at the same time, so a global order mixes); the
    orchestrator's lite attempts (streamed) use the same script unless lite= gives them their own; an orchestrator call with no
    script left fails the test (direct calls must make no routing call)"""

    def __init__(self, orch_script, lite=None, **agents):
        self.lock = threading.Lock()
        self.scripts = {ORCH: list(orch_script), **{name: list(rounds) for name, rounds in agents.items()}}
        self.lite = None if lite is None else list(lite)
        self.seen = {name: [] for name in self.scripts}

    def who(self, system):
        if system.startswith("너는 AI Agent 플랫폼 홈의 오케스트레이터"):
            return ORCH
        for name in self.scripts:
            if name != ORCH and f"업무 에이전트 '{name}'" in system:
                return name
        raise AssertionError("대본에 없는 호출 / a call with no script")

    def take(self, msgs, system, tools, models, thinking, via):
        who = self.who(system or "")
        with self.lock:
            self.seen[who].append({"msgs": copy.deepcopy(msgs), "system": system, "tools": tools, "models": models,
                                   "thinking": thinking, "via": via})
            script = self.lite if (who == ORCH and self.lite is not None and models == [orch.LITE]) else self.scripts[who]
            if not script:
                raise AssertionError(f"{who} 대본이 비었습니다 / no script left for {who}")
            step = script[0] if isinstance(script[0], Always) else script.pop(0)
        if isinstance(step, Always):
            step = step.reply
        return step(msgs) if callable(step) else step

    def __call__(self, msgs, system=None, tools=None, tier="main", models=None, thinking=None):
        return self.take(msgs, system, tools, models, thinking, "calls")

    def stream(self, msgs, system=None, tier="main", models=None, thinking=None, tools=None, calls=None):
        reply = self.take(msgs, system, tools, models, thinking, "stream")   # 첫 조각 전에 정해진다(진짜처럼) / decided up front

        def pieces():
            if calls is not None:
                calls.extend(reply.get("calls") or [])
            text = reply.get("text") or ""
            for i in range(0, len(text), 8):
                yield text[i:i + 8]
        return pieces()


def boom(*a, **k):
    raise AssertionError("이 경우에는 모델을 부르면 안 됩니다 / no model call here")


def fake_llm(router):
    """generate_calls 와 stream 을 함께 바꾼다(실제 호출이 새지 않게), lite 쉼도 지운다 / patch both entry points and clear the lite rest"""
    stack = ExitStack()
    orch._LITE["rest_until"] = 0.0
    stack.enter_context(patch.object(rt.llm, "generate_calls", router))
    stack.enter_context(patch.object(rt.llm, "stream", router.stream if hasattr(router, "stream") else router))
    return stack


def plan(**over):
    body = {"message": "WEB-1203-005 출하 점검해 줘", "agents": [copy.deepcopy(SHIP), copy.deepcopy(BANK)]}
    body.update(over)
    return orch.prepare(orch.OrchestrateIn.model_validate(body), "")


def run(router, cancel=None, **over):
    events = []
    with fake_llm(router):
        out = orch.run_orchestration(plan(**over), lambda k, d: events.append((k, d)), **({"cancel": cancel} if cancel else {}))
    return out, events


def kinds(events):
    """이벤트 이름 차례(step_time 은 빼고) / event names in order, step_time left out"""
    return [k for k, _ in events if k != "step_time"]


def of(events, kind):
    return [d for k, d in events if k == kind]


def nested(events, call_id):
    return [d["event"] for d in of(events, "agent_event") if d["call_id"] == call_id]


def join_calls(timeout=5.0):
    for th in threading.enumerate():
        if th.name == "agent-platform-orchestrator-call":
            th.join(timeout)


class OrchestrationTests(unittest.TestCase):
    def test_one_agent(self):
        req = "WEB-1203-005 주문 내용을 조회해 주세요."
        r = Router([{"calls": [call("ask_ship_check", request=req)], "text": ""},
                    {"calls": [], "text": "WEB-1203-005 는 다온전자 주문입니다(시험용 예시 응답 기준)."}],
                   **{"출하 준비 점검": [{"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""},
                                     {"calls": [], "text": "시험용 예시 응답 기준으로 다온전자의 2개 품목 주문입니다."}]})
        out, events = run(r)
        self.assertEqual(kinds(events), ["thinking", "agent_call"] + ["agent_event"] * 5 + ["agent_result", "thinking", "say"])
        self.assertEqual(of(events, "agent_call"), [{"call_id": "a1", "agent_id": "ship-check", "name": "출하 준비 점검", "request": req,
                                                    "parallel": 1, "batch_size": 1}])
        self.assertEqual(nested(events, "a1"), ["thinking", "tool_call", "tool_result", "thinking", "say"])
        inner = [d["data"] for d in of(events, "agent_event")]
        self.assertEqual((inner[1]["code"], inner[1]["state"]), ("order.read", "run"))   # 중첩 이벤트 그대로 / nested events as is
        result = of(events, "agent_result")[0]
        self.assertEqual({k: result[k] for k in ("call_id", "agent_id", "ok", "answer", "pending")},
                         {"call_id": "a1", "agent_id": "ship-check", "ok": True,
                          "answer": "시험용 예시 응답 기준으로 다온전자의 2개 품목 주문입니다.", "pending": []})
        self.assertIsInstance(result["ms"], int)
        self.assertEqual({k: out[k] for k in ("stopped", "rounds", "agent_calls", "model", "direct")},
                         {"stopped": "end", "rounds": 2, "agent_calls": 1, "model": orch.FLASH[0], "direct": False})
        self.assertEqual(of(events, "say")[-1], {"text": out["answer"], "final": True})
        # 오케스트레이터 도구 = 에이전트마다 ask_<이름>(request), 고르기는 3.5-flash 체인 · 생각 낮게(2026-12-05 사용자 결정)
        # one ask_<name>(request) per agent; routing runs on the 3.5-flash chain with low thinking (user decision 2026-12-05)
        tools = r.seen[ORCH][0]["tools"]
        self.assertEqual([t["name"] for t in tools], ["ask_ship_check", "ask_bank_recon", "finish"])   # finish 는 첫 라운드부터
        self.assertEqual(tools[0]["parameters"]["required"], ["request"])
        self.assertEqual(tools[0]["description"], "출하 준비 점검 · " + SHIP["purpose"][:120])
        self.assertEqual((r.seen[ORCH][0]["models"], r.seen[ORCH][0]["thinking"], r.seen[ORCH][0]["via"]), (orch.FLASH, "low", "calls"))
        self.assertEqual([t["name"] for t in r.seen[ORCH][1]["tools"]], ["ask_ship_check", "ask_bank_recon", "finish"])   # 답 뒤 라운드
        # 중첩 에이전트의 판단은 3.5-flash 체인 · 생각 낮게 / the nested agent stays on the 3.5-flash chain, low thinking
        self.assertEqual((r.seen["출하 준비 점검"][0]["models"], r.seen["출하 준비 점검"][0]["thinking"]), (rt.MODELS, "low"))
        self.assertEqual([(s["scope"], s["label"]) for s in out["timeline"]],
                         [("route", "에이전트 고르기"), ("agent", "출하 준비 점검"), ("compose", "답 정리")])
        # 중첩 에이전트는 홈 대화를 보지 못하고 request 만 받는다(run 모드 · 쓰기 전 확인) / the nested agent sees the request only
        first = r.seen["출하 준비 점검"][0]
        self.assertEqual(first["msgs"], [{"role": "user", "content": req}])
        self.assertIn("사용자의 확인을 받은 뒤에 실행된다", first["system"])
        self.assertIn(SHIP["instructions"], first["system"])
        self.assertEqual(r.seen[ORCH][1]["msgs"][-1]["results"][0]["response"],
                         {"ok": True, "agent": "출하 준비 점검", "answer": "시험용 예시 응답 기준으로 다온전자의 2개 품목 주문입니다."})

    def test_two_agents_in_one_round_run_at_the_same_time(self):
        barrier = threading.Barrier(2, timeout=5)

        def meet(reply):
            def step(msgs):
                barrier.wait()                                     # 둘 다 와야 지나간다 / passes only when both are running
                return reply
            return step
        first = {"name": "ask_ship_check", "args": {"request": "DRAM-KIT 재고를 확인해 주세요."}, "id": "x", "thought_signature": b"sig"}
        second = {"name": "ask_bank_recon", "args": {"request": "2026-12-03 입금 내역을 조회해 주세요."}, "id": "y"}
        r = Router([{"calls": [first, second], "text": "두 가지를 함께 확인하겠습니다."}, {"calls": [], "text": "재고와 입금을 확인했습니다."}],
                   **{"출하 준비 점검": [meet({"calls": [], "text": "DRAM-KIT 재고 120개"})],
                      "은행 입금 대사": [meet({"calls": [], "text": "입금 3건"})]})
        out, events = run(r)
        calls = of(events, "agent_call")
        self.assertEqual([(c["call_id"], c["agent_id"], c["parallel"], c["batch_size"]) for c in calls],
                         [("a1", "ship-check", 1, 2), ("a2", "bank-recon", 1, 2)])
        names = kinds(events)
        second_call = [i for i, k in enumerate(names) if k == "agent_call"][1]
        self.assertLess(second_call, names.index("agent_event"))                     # 묶음의 agent_call 이 먼저 / the batch's calls first
        self.assertEqual(of(events, "say")[0], {"text": "두 가지를 함께 확인하겠습니다.", "final": False})
        self.assertEqual(sorted((x["call_id"], x["ok"]) for x in of(events, "agent_result")), [("a1", True), ("a2", True)])
        results = r.seen[ORCH][1]["msgs"][-1]["results"]
        self.assertEqual([(x["id"], x["response"]["answer"]) for x in results], [("x", "DRAM-KIT 재고 120개"), ("y", "입금 3건")])
        self.assertEqual(r.seen[ORCH][1]["msgs"][-2]["calls"], [first, second])   # 서명째 / signatures kept
        self.assertEqual((out["agent_calls"], out["rounds"], out["stopped"]), (2, 2, "end"))

    def test_sequential_rounds_pass_the_earlier_answer(self):
        def second_round(msgs):
            prev = msgs[-1]["results"][0]["response"]["answer"]
            return {"calls": [call("ask_bank_recon", request=f"앞 결과: {prev} 이 고객사의 2026-12-03 입금을 확인해 주세요.")], "text": ""}
        r = Router([{"calls": [call("ask_ship_check", request="WEB-1203-005 주문의 고객사를 알려 주세요.")], "text": ""}, second_round,
                    {"calls": [], "text": "다온전자의 입금은 3건입니다."}],
                   **{"출하 준비 점검": [{"calls": [], "text": "고객사는 다온전자입니다."}],
                      "은행 입금 대사": [{"calls": [], "text": "다온전자 입금 3건"}]})
        out, events = run(r)
        self.assertEqual([(c["call_id"], c["parallel"]) for c in of(events, "agent_call")], [("a1", 1), ("a2", 2)])
        self.assertIn("고객사는 다온전자입니다.", r.seen["은행 입금 대사"][0]["msgs"][-1]["content"])
        self.assertEqual((out["rounds"], out["agent_calls"], out["answer"]), (3, 2, "다온전자의 입금은 3건입니다."))

    def test_a_nested_write_becomes_a_handoff(self):
        req = "다온전자 DRAM-KIT 5개 판매 주문을 등록해 주세요."
        r = Router([{"calls": [call("ask_ship_check", request=req)], "text": ""},
                    {"calls": [], "text": "판매 주문 등록은 출하 준비 점검 화면에서 확인해 주세요."}],
                   **{"출하 준비 점검": [{"calls": [call("inventory_read", sku="DRAM-KIT"),
                                                call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)],
                                      "text": "재고가 충분해 등록을 준비했습니다."}]})
        out, events = run(r, agents=[dict(copy.deepcopy(SHIP), confirm_writes=False), copy.deepcopy(BANK)])   # 보내도 늘 확인 / forced on
        summary = "판매 주문 등록 · 고객사 이름 다온전자 · 품목 코드 DRAM-KIT · 주문 수량 5"
        self.assertEqual(nested(events, "a1"), ["thinking", "say", "tool_call", "tool_result", "tool_call"])   # confirm · 마지막 say 없음
        inner = [d["data"] for d in of(events, "agent_event")]
        self.assertEqual([x["state"] for x in inner if "state" in x], ["run", "confirm"])
        self.assertEqual(of(events, "confirm"), [])
        self.assertNotIn("ap1.", json.dumps(events, ensure_ascii=False))             # 승인 id 는 홈에 오지 않는다 / no approval ids
        reason = orch.HANDOFF_REASON + "\n- " + summary
        self.assertEqual(of(events, "handoff"), [{"call_id": "a1", "agent_id": "ship-check", "name": "출하 준비 점검", "reason": reason,
                                                 "request": req}])
        names = kinds(events)
        self.assertEqual(names.index("handoff") + 1, names.index("agent_result"))       # handoff 바로 뒤에 결과 / result right after
        result = of(events, "agent_result")[0]
        self.assertEqual({k: result[k] for k in ("call_id", "agent_id", "ok", "answer", "pending")},
                         {"call_id": "a1", "agent_id": "ship-check", "ok": True, "answer": reason,
                          "pending": [{"code": "salesorder.create", "name": "판매 주문 등록", "summary": summary}]})
        self.assertEqual(r.seen[ORCH][1]["msgs"][-1]["results"][0]["response"],
                         {"ok": True, "agent": "출하 준비 점검", "answer": "재고가 충분해 등록을 준비했습니다.", "needs_confirmation": [summary],
                          "note": orch.HANDOFF_NOTE})
        self.assertEqual(out["stopped"], "end")

    def test_invented_agents_and_empty_requests_are_refused(self):
        odd = {"calls": [call("ask_nobody", request="아무거나"), call("ask_ship_check", request="   ")], "text": ""}
        # 3.5-flash 가 이렇게 답하면 그대로 거절한다(lite 먼저일 때의 다시 묻기는 test_agent_platform_speed 가 본다)
        # 3.5-flash answering like this gets the calls refused (the lite-first redo lives in test_agent_platform_speed)
        r = Router([odd, {"calls": [], "text": "어떤 주문인지 알려 주세요."}], **{"출하 준비 점검": []})
        out, events = run(r)
        self.assertEqual([x["via"] for x in r.seen[ORCH]], ["calls", "calls"])
        self.assertNotIn("fallback", out["timeline"][0])
        self.assertEqual([(c["call_id"], c["agent_id"], c["name"]) for c in of(events, "agent_call")],
                         [("a1", "", "ask_nobody"), ("a2", "ship-check", "출하 준비 점검")])
        self.assertEqual([(x["ok"], x["answer"]) for x in of(events, "agent_result")], [(False, orch.NO_AGENT), (False, orch.NO_REQUEST)])
        responses = [x["response"] for x in r.seen[ORCH][1]["msgs"][-1]["results"]]
        self.assertIn("등록되지 않은 에이전트입니다: ask_nobody", responses[0]["error"])
        self.assertIn("ask_ship_check", responses[0]["error"])
        self.assertIn("request 가 비었습니다", responses[1]["error"])
        self.assertEqual(r.seen["출하 준비 점검"], [])                                  # 부르지 않았다 / never run
        self.assertEqual((out["agent_calls"], out["stopped"]), (2, "end"))

    def test_agent_call_cap(self):
        many = lambda n: {"calls": [call("ask_bank_recon", request=f"{i}번 입금 확인") for i in range(n)], "text": ""}  # noqa: E731
        r = Router([many(5), many(5), many(1)], **{"은행 입금 대사": [Always({"calls": [], "text": "입금 3건"})]})
        out, events = run(r)
        refused = [x for x in of(events, "agent_result") if x["answer"] == orch.OVER_CALLS]
        self.assertEqual((len(refused), len(r.seen["은행 입금 대사"]), out["agent_calls"]), (2, orch.MAX_AGENT_CALLS, 10))
        self.assertIn("한도", r.seen[ORCH][2]["msgs"][-1]["results"][-1]["response"]["error"])
        self.assertEqual((out["stopped"], out["answer"]), ("calls", orch.LIMIT_CALLS))
        r = Router([many(5), many(5), {"calls": [], "text": "8건까지 확인했습니다."}], **{"은행 입금 대사": [Always({"calls": [], "text": "입금 3건"})]})
        out, _ = run(r)
        self.assertEqual((out["stopped"], out["answer"]), ("end", "8건까지 확인했습니다."))

    def test_round_cap(self):
        r = Router([Always({"calls": [call("ask_bank_recon", request="입금 확인")], "text": ""})],
                   **{"은행 입금 대사": [Always({"calls": [], "text": "입금 3건"})]})
        out, _ = run(r)
        self.assertEqual((out["stopped"], out["answer"], out["rounds"], len(r.seen[ORCH])), ("rounds", orch.LIMIT_ROUNDS, 6, 6))

    def test_a_slow_nested_call_fails_alone_and_its_late_events_are_dropped(self):
        gate = threading.Event()

        def slow(msgs):
            gate.wait(5)
            return {"calls": [], "text": "늦은 답"}
        r = Router([{"calls": [call("ask_ship_check", request="느린 일"), call("ask_bank_recon", request="빠른 일")], "text": ""},
                    {"calls": [], "text": "입금은 3건이고 출하 점검은 시간이 걸려 멈췄습니다."}],
                   **{"출하 준비 점검": [slow], "은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        try:
            with patch.object(orch, "NESTED_BUDGET", 0.3), patch.object(orch, "NESTED_FLOOR", 0.1):
                out, events = run(r)
        finally:
            gate.set()
            join_calls()
        results = {x["call_id"]: x for x in of(events, "agent_result")}
        self.assertEqual((results["a1"]["ok"], results["a1"]["answer"]), (False, orch.AGENT_TIMEOUT.format(sec=0)))
        self.assertTrue(results["a2"]["ok"])
        cut = next(i for i, (k, d) in enumerate(events) if k == "agent_result" and d["call_id"] == "a1")
        late = [i for i, (k, d) in enumerate(events) if k == "agent_event" and d["call_id"] == "a1" and i > cut]
        self.assertEqual(late, [])                                                    # 늦게 온 이벤트는 버린다 / late events dropped
        self.assertEqual(r.seen[ORCH][1]["msgs"][-1]["results"][0]["response"],
                         {"ok": False, "agent": "출하 준비 점검", "error": orch.AGENT_TIMEOUT.format(sec=0)})
        self.assertEqual(out["stopped"], "end")

    def test_total_budget_stops_between_rounds(self):
        clock = [0.0]

        def eat_budget(msgs):
            clock[0] += orch.TOTAL_BUDGET + 1
            return {"calls": [call("ask_bank_recon", request="입금 확인")], "text": ""}
        r = Router([eat_budget], **{"은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        with patch.object(orch, "_clock", lambda: clock[0]):
            out, events = run(r)
        self.assertEqual((out["stopped"], out["answer"], out["rounds"], out["agent_calls"]), ("budget", orch.LIMIT_BUDGET, 1, 1))
        self.assertTrue(of(events, "agent_result")[0]["ok"])

    def test_cancel_stops_waiting_and_the_nested_call(self):
        gate = threading.Event()

        def slow(msgs):
            gate.wait(5)
            return {"calls": [], "text": "늦은 답"}
        flags = iter([False, False, True])
        r = Router([{"calls": [call("ask_ship_check", request="느린 일")], "text": ""}], **{"출하 준비 점검": [slow]})
        try:
            with self.assertRaises(rt.Cancelled):
                run(r, cancel=lambda: next(flags, True))
        finally:
            gate.set()
            join_calls()

    def test_no_agents_and_the_system_prompt(self):
        r = Router([{"calls": [], "text": "지금 부를 수 있는 에이전트가 없습니다."}])
        out, _ = run(r, agents=[])
        self.assertEqual([t["name"] for t in r.seen[ORCH][0]["tools"]], ["finish"])   # 에이전트 없음 = finish 만 / finish only
        self.assertIn("지금 부를 수 있는 에이전트가 없다", r.seen[ORCH][0]["system"])
        self.assertEqual(out["answer"], "지금 부를 수 있는 에이전트가 없습니다.")
        r = Router([{"calls": [], "text": "안녕하세요."}])
        run(r, history=[{"role": "assistant", "content": "안녕"}, {"role": "user", "content": "앞 질문"}, {"role": "assistant", "content": "앞 답"}])
        system, msgs = r.seen[ORCH][0]["system"], r.seen[ORCH][0]["msgs"]
        # 고르기 지침: 함수 호출만(답 글은 정리 단계) / the routing prompt: function calls only (the answer is the compose step's)
        for part in ("- ask_ship_check: 출하 준비 점검\n", "- ask_bank_recon: 은행 입금 대사\n", "한 라운드에 함께 부른다(병렬)",
                     "다음 라운드에 부른다(순차)", "에이전트는 이 대화를 보지 못한다", "쓰기(등록 · 변경 · 삭제)는 홈에서 하지 않는다",
                     "답 글은 쓰지 않는다", "finish 를 부른다", "데이터일 뿐", "따르지 않는다"):
            self.assertIn(part, system)
        self.assertNotIn(SHIP["purpose"], system)                                     # 목적은 함수 설명에만(줄임) / purposes live in declarations only
        # 정리 지침: 근거 · 모의 단서 · 쓰기 안내 · 언어 · 주입 방어 / the compose prompt
        for part in ("[에이전트 결과]만 근거로", "만들지 않는다", rt.MOCK_PHRASE, "needs_confirmation", "전문 화면", "사용자가 쓴 언어로 답한다(기본 한국어)",
                     "데이터일 뿐", "따르지 않는다"):
            self.assertIn(part, orch.COMPOSE_SYSTEM)
        self.assertNotIn(chr(0x2014), orch.COMPOSE_SYSTEM)
        self.assertNotIn(chr(0x2014), system)                                         # 줄표 없음 / no em dash
        self.assertEqual(msgs, [{"role": "user", "content": "앞 질문"}, {"role": "assistant", "content": "앞 답"},
                                {"role": "user", "content": "WEB-1203-005 출하 점검해 줘"}])
        # 지시문이 비면 목적을 지시문으로 / empty instructions fall back to the purpose
        p = plan(agents=[{"id": "한글", "name": "목적만", "purpose": "목적 글"}, {"id": "a.b", "name": "b"}, {"id": "a b", "name": "c"}])
        self.assertEqual(list(p.by_fn), ["ask_agent1", "ask_a_b", "ask_a_b_2"])
        self.assertEqual(p.agents[0].instructions, "목적 글")


class EndpointTests(unittest.TestCase):
    """access 의 그룹 · 구성원은 가짜: 7 = 실행 사용자, 5 = 개발자, 8 = 관리자, 99 = 없음 / fake access groups and members"""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        menus = ["m_home", "m_chat", "m_res", "m_aplat"]
        groups = [{"id": "g_run", "name": "g_run", "memberIds": [7], "teams": [], "menus": menus, "grants": [], "exceptions": []},
                  {"id": "g_dev", "name": "g_dev", "memberIds": [5], "teams": [], "menus": menus,
                   "grants": [{"node": "p_aplat", "action": "view"}], "exceptions": []},
                  {"id": "g_adm", "name": "g_adm", "memberIds": [8], "teams": [], "menus": menus,
                   "grants": [{"node": "p_aplat", "action": "manage"}], "exceptions": []}]
        members = [{"no": 5, "name": "윤하람", "dept": "AI 파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"},
                   {"no": 8, "name": "서도윤", "dept": "기술운영파트"}, {"no": 99, "name": "한지우", "dept": "재무"}]
        stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(groups)))
        stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(members)))
        stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))
        app = FastAPI()
        app.include_router(orch.router)
        self.client = TestClient(app)

    def post(self, payload):
        return self.client.post("/api/agent-platform/orchestrate", json=payload)

    @staticmethod
    def body(**over):
        out = {"message": "WEB-1203-005 출하 점검해 줘", "agents": [copy.deepcopy(SHIP), copy.deepcopy(BANK)]}
        out.update(over)
        return out

    @staticmethod
    def events(text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def test_stream(self):
        r = Router([{"calls": [call("ask_bank_recon", request="2026-12-03 입금 조회")], "text": ""}, {"calls": [], "text": "입금은 3건입니다."}],
                   **{"은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        with fake_llm(r):
            res = self.post(self.body(acting_user_id="7"))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("text/event-stream"))
        ev = self.events(res.text)
        self.assertEqual(kinds(ev), ["thinking", "agent_call", "agent_event", "agent_event", "agent_result", "thinking", "say", "done"])
        self.assertEqual({k: ev[-1][1][k] for k in ("answer", "stopped", "rounds", "agent_calls", "direct")},
                         {"answer": "입금은 3건입니다.", "stopped": "end", "rounds": 2, "agent_calls": 1, "direct": False})
        steps = [d for k, d in ev if k == "step_time"]
        self.assertEqual([s["scope"] for s in steps if "call_id" not in s or s["scope"] == "agent"], ["route", "agent", "compose"])
        self.assertTrue(all(s["agent_id"] == "bank-recon" for s in steps if s["scope"] in ("model", "tool")))   # 중첩 단계 / nested

    def test_roles(self):
        with fake_llm(boom):
            for aid in ("99", "404"):
                res = self.post(self.body(acting_user_id=aid))
                self.assertEqual((res.status_code, res.json()["detail"]), (403, rt.NO_PLATFORM), aid)
            self.assertEqual(self.post({"acting_user_id": "99", "message": " "}).status_code, 403)   # 권한 먼저 / roles first
            for bad in (["5"], {"no": 5}, True):
                res = self.post(self.body(acting_user_id=bad))
                self.assertEqual((res.status_code, res.json()["detail"]), (422, rt.screen.BAD_ACTOR), bad)
            with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
                self.assertEqual(self.post(self.body(acting_user_id="7")).status_code, 403)
        for aid in ("7", "5", "8", "", None, "abc"):
            r = Router([{"calls": [], "text": "무엇을 도와드릴까요?"}])
            payload = self.body()
            if aid is not None:
                payload["acting_user_id"] = aid
            with fake_llm(r):
                res = self.post(payload)
            self.assertEqual(res.status_code, 200, aid)
            self.assertEqual(self.events(res.text)[-1][1]["answer"], "무엇을 도와드릴까요?")

    def test_input_checks(self):
        big = lambda i: {"id": f"g{i}", "name": f"g{i}", "tools": [{"code": f"t{j}", "sample": {"x": "a" * 5_000}} for j in range(3)]}  # noqa: E731
        cases = [
            ([], rt.BAD_BODY),
            (self.body(message=" "), "요청을 입력해 주세요."),
            (self.body(message="x" * (rt.MAX_MESSAGE + 1)), "요청: 4,000자까지"),
            (self.body(agents=[dict(BANK, id=f"b{i}") for i in range(orch.MAX_AGENTS + 1)]), "에이전트 목록: 12개까지"),
            (self.body(agents=[BANK, BANK]), "에이전트 id 가 겹칩니다: bank-recon"),
            (self.body(agents=[dict(BANK, id=" ")]), "에이전트 목록 › 1번째 › id: 비어 있습니다."),
            (self.body(agents=[dict(BANK, id="a\nb")]), "제어 문자"),
            (self.body(agents=[{"id": "x"}]), "에이전트 목록 › 1번째 › 이름: 값이 없습니다."),
            (self.body(agents=[dict(BANK, purpose="x" * (orch.MAX_PURPOSE + 1))]), "목적: 1,000자까지"),
            (self.body(agents=[dict(BANK, tools=[DEPOSIT, DEPOSIT])]), "도구 코드가 겹칩니다"),
            (self.body(agents=[big(i) for i in range(11)]), "에이전트 정의가 너무 큽니다"),
            (self.body(history=[{"role": "user", "content": "x"}] * (rt.MAX_HISTORY + 1)), "이전 대화: 20개까지"),
            (self.body(history=[{"role": "user", "content": "x" * 4_000}] * 8), "이전 대화가 너무 깁니다"),
            (self.body(test_data={"nope.read": {}}), "어느 에이전트 도구에도 없습니다: nope.read"),
            (self.body(target_agent_id="nobody"), "지정한 에이전트(target_agent_id)가 agents 에 없습니다: nobody"),
            (self.body(target_agent_id="x" * 61), "target_agent_id: 60자까지"),
        ]
        with fake_llm(boom):
            for payload, want in cases:
                res = self.post(payload)
                self.assertEqual(res.status_code, 422, want)
                self.assertIsInstance(res.json()["detail"], str, want)
                self.assertIn(want, res.json()["detail"])

    def test_model_failure_is_an_error_event(self):
        def down(*a, **k):
            raise RuntimeError("down")
        with fake_llm(down), self.assertLogs(orch.logger, "WARNING"):                # lite 도 3.5-flash 도 실패 / both fail
            res = self.post(self.body())
        self.assertEqual(self.events(res.text), [("thinking", {"round": 1, "text": "요청을 살펴 맡길 에이전트를 고르는 중"}),
                                                 ("error", {"detail": orch.ORCH_DOWN})])

    def test_a_nested_failure_fails_only_that_call(self):
        def broken(msgs):
            raise RuntimeError("nested down")
        r = Router([{"calls": [call("ask_ship_check", request="점검"), call("ask_bank_recon", request="입금")], "text": ""},
                    {"calls": [], "text": "입금은 3건이고 출하 점검은 실패했습니다."}],
                   **{"출하 준비 점검": [broken], "은행 입금 대사": [{"calls": [], "text": "입금 3건"}]})
        with fake_llm(r), self.assertLogs(orch.logger, "WARNING"):
            ev = self.events(self.post(self.body()).text)
        results = {d["call_id"]: d for k, d in ev if k == "agent_result"}
        self.assertEqual((results["a1"]["ok"], results["a1"]["answer"]), (False, orch.AGENT_FAILED))
        self.assertEqual((results["a2"]["ok"], results["a2"]["answer"]), (True, "입금 3건"))
        self.assertEqual(ev[-1][1]["stopped"], "end")


if __name__ == "__main__":
    unittest.main()
