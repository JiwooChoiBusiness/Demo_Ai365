# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 에이전트 실행 엔진(2026-12-04, app/agent_platform_runtime.py): LLM 이 판단하는 에이전트.

- 도구: API 코드 → 안전한 함수 이름(겹치면 _2), 한글 매개변수 이름 → p1 …, 형식 → 스키마, 모의 실행(시험 데이터 > 예시 응답 + 입력값 > 실패)
- 턴: 도구 하나 → 답, 한 라운드 병렬 두 호출(묶음 번호 · 서명 되돌리기), 쓰기 → confirm 뒤 멈춤 → approvals 로 다시 보내면 실행(한 번만),
  확인 끄기, 시험 데이터 덮어쓰기, 지어낸 도구 · 필수 입력 없음 거절, 라운드 · 호출 한도, 시간 예산, 멈춤, 응답 모델(llm 로그 원문 고정)
- 승인 id: 서버 서명, 사람 · 모드 · 에이전트 묶음, 위조 · 만료 · 재시작 · 사라진 도구 · 바뀐 명세는 422
- 엔드포인트: 이벤트 스트림, 역할(none 403 · 실행 사용자의 시험 대화 403, 모델을 부르기 전), 입력 검사 422(한국어 한 줄), 모델 장애 = error 이벤트
실제 LLM · DB 없음(llm.generate_calls 를 가짜로, access 의 그룹 · 구성원도 가짜로).

The AI Agent platform demo's agent runtime (2026-12-04): tool mapping, the mock, one call then an answer, a parallel batch, confirm
then approve (runs once), confirm off, test data, invented tools and missing inputs refused, the round and call caps, the time
budget, cancel, the answering model (llm log wording pinned), signed approval ids, the event stream, role gates, 422 input checks
and the model-failure error event. No real LLM or DB (a fake generate_calls, fake access groups and members)."""
import copy
import inspect
import json
import re
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app import access, llm
from app import agent_platform_runtime as rt

ORDER = {"code": "order.read", "name": "웹 주문 조회", "write": False,
         "params": [["orderId", "문자", "필수", "WEB-1203-002", "웹 주문 번호"]],
         "sample": json.dumps({"orderId": "WEB-1203-002", "customer": "다온전자", "count": 2, "dueDate": "2026-12-10"}, ensure_ascii=False),
         "desc": "웹사이트에서 접수한 구매 주문서를 주문 번호로 조회합니다.", "task": "웹 주문서 내용을 확인하는 요청에 씁니다."}
STOCK = {"code": "inventory.read", "name": "재고 조회", "write": False,
         "params": [["sku", "문자", "필수", "DRAM-KIT", "품목 코드"], ["warehouse", "문자", "선택", "본사 창고", "창고 이름 (비우면 본사 창고)"]],
         "sample": {"sku": "DRAM-KIT", "warehouse": "본사 창고", "available": 120, "reserved": 8}}
SO = {"code": "salesorder.create", "name": "판매 주문 등록", "write": True,
      "params": [["customer", "문자", "필수", "다온전자", "고객사 이름"], ["sku", "문자", "필수", "DRAM-KIT", "품목 코드"],
                 ["quantity", "숫자", "필수", "5", "주문 수량"], ["orderId", "문자", "선택", "ORD-1001", "기존 주문 번호 (있으면 그 주문의 수량을 바꿈)"]],
      "sample": {"orderId": "ORD-1003", "status": "등록", "quantity": 0, "erpOrderId": "SO-2026-1203-0042"}}
AGENT = {"name": "출하 준비 점검", "instructions": "웹 주문 번호를 받아 품목별 재고를 확인하고, 출하할 수 있으면 판매 주문을 등록한다.",
         "inputs": [["주문 번호", "문자", "필수"], ["메모", "문자", "선택"]], "tools": [ORDER, STOCK, SO]}
SO_ARGS = {"customer": "다온전자", "sku": "DRAM-KIT", "quantity": 5}


def scripted(*rounds):
    """라운드마다 돌려줄 답을 차례로(받은 대화는 복사해 둔다). fake.stream 은 같은 대본을 흘려 준다(글은 6자 조각, 호출은 calls 에)
    the replies returned round by round (the input is copied); fake.stream serves the same script streamed (6-char text pieces,
    calls appended to `calls`)"""
    seen = []
    it = iter(rounds)

    def take(msgs, system, tools, tier, models, thinking, via):
        seen.append({"msgs": copy.deepcopy(msgs), "system": system, "tools": tools, "tier": tier, "models": models,
                     "thinking": thinking, "via": via})
        step = next(it)
        return step(msgs) if callable(step) else step

    def fake(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
        return take(msgs, system, tools, tier, models, thinking, "calls")

    def stream(msgs, system=None, tier="main", models=None, thinking=None, tools=None, calls=None):
        reply = take(msgs, system, tools, tier, models, thinking, "stream")

        def pieces():
            if calls is not None:
                calls.extend(reply.get("calls") or [])
            text = reply.get("text") or ""
            for i in range(0, len(text), 6):
                yield text[i:i + 6]
        return pieces()
    fake.stream = stream
    return fake, seen


def no_stream(*a, **k):
    raise AssertionError("시험에서 실제 흘려 받기를 부르면 안 됩니다 / no real streaming in tests")


def boom(*a, **k):
    raise AssertionError("이 경우에는 모델을 부르면 안 됩니다 / no model call here")


def call(name, **args):
    return {"name": name, "args": args}


def body(**over):
    out = {"mode": "test", "message": "WEB-1203-005 출하 점검해 줘", "agent": copy.deepcopy(AGENT)}
    out.update(over)
    return out


def agent(**over):
    out = copy.deepcopy(AGENT)
    out.update(over)
    return out


def turn(actor="", **over):
    return rt.prepare(rt.ChatIn.model_validate(body(**over)), actor)


def run(fake, actor="", cancel=None, **over):
    events = []
    with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", getattr(fake, "stream", no_stream)):
        out = rt.run_turn(turn(actor, **over), lambda k, d: events.append((k, d)), **({"cancel": cancel} if cancel else {}))
    return out, events


def kinds(events):
    """이벤트 이름 차례(단계 시간 step_time 은 빼고 본다, 따로 시험한다) / event names in order, step_time left out (tested apart)"""
    return [k for k, _ in events if k != "step_time"]


def of(events, kind):
    return [d for k, d in events if k == kind]


class ToolboxTests(unittest.TestCase):
    def test_function_names_are_safe_unique_and_params_map_back(self):
        tools = [{"code": "order.read"}, {"code": "order_read"}, {"code": "주문.등록", "write": True,
                 "params": [["고객사", "문자", "필수", "다온전자", "고객사 이름"], ["quantity", "숫자", "필수", "5", "주문 수량"]]},
                 {"code": "9lives"}]
        box = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": tools}), None)
        self.assertEqual([t.fn for t in box.tools], ["order_read", "order_read_2", "tool", "t_9lives"])
        for d in box.declarations():
            self.assertRegex(d["name"], r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
        kr = box.by_code["주문.등록"]
        decl = kr.declaration(True)
        self.assertEqual(list(decl["parameters"]["properties"]), ["p1", "quantity"])
        self.assertIn("고객사", decl["parameters"]["properties"]["p1"]["description"])   # 원래 이름을 설명에 / the original name in the description
        self.assertEqual(kr.check({"p1": " 다온전자 ", "quantity": 5.0, "extra": "x"}), ({"고객사": "다온전자", "quantity": 5}, ""))
        self.assertEqual(kr.check({"고객사": "다온전자", "quantity": 1})[0], {"고객사": "다온전자", "quantity": 1})   # 원래 이름도 받는다 / original names too
        self.assertEqual(kr.check({"quantity": 2})[1], "필수 입력이 없습니다: 고객사")
        self.assertIn("입력 값이 너무 깁니다", kr.check({"p1": "x" * (rt.MAX_ARGS_CHARS + 1), "quantity": 1})[1])

    def test_declarations_follow_the_platform_param_rows(self):
        tools = [STOCK, SO, {"code": "bank.deposit.read", "name": "입금 내역 조회",
                             "params": [["date", "날짜", "필수", "2026-12-03", "조회 일자"], ["all", "참거짓", "선택", "", "전체 여부"]]}]
        box = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": tools}), None)
        stock, so, bank = box.declarations()
        self.assertEqual(stock["parameters"]["properties"]["sku"], {"type": "STRING", "description": "품목 코드 예: DRAM-KIT"})
        self.assertEqual(stock["parameters"]["required"], ["sku"])
        self.assertEqual(so["parameters"]["properties"]["quantity"]["type"], "NUMBER")
        self.assertIn("사용자가 확인한 뒤에 실행된다", so["description"])
        self.assertIn("YYYY-MM-DD", bank["parameters"]["properties"]["date"]["description"])
        self.assertEqual(bank["parameters"]["properties"]["all"]["type"], "BOOLEAN")
        self.assertIn("확인", rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [SO]}), None).declarations()[0]["description"])
        off = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [SO], "confirm_writes": False}), None)
        self.assertNotIn("확인한 뒤", off.declarations()[0]["description"])
        # 설명이 비면 플랫폼의 desc + task / desc + task when description is empty
        order = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [ORDER]}), None).declarations()[0]
        self.assertEqual(order["description"], "웹 주문 조회. 웹사이트에서 접수한 구매 주문서를 주문 번호로 조회합니다. 웹 주문서 내용을 확인하는 요청에 씁니다.")

    def test_mock_is_test_data_then_sample_with_inputs_then_failure(self):
        box = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [ORDER, STOCK, {"code": "x.read", "name": "예시 없음"}]}),
                         {"inventory.read": {"sku": "SSD-512", "available": 0}})
        resp, source = box.by_code["order.read"].mock({"orderId": "WEB-1203-005"}, box.test_data)
        self.assertEqual((resp["orderId"], resp["customer"], source), ("WEB-1203-005", "다온전자", "sample"))
        resp, _ = box.by_code["order.read"].mock({"orderId": "", "memo": "새 필드"}, box.test_data)   # 빈 값은 건너뛴다 / blanks skipped
        self.assertEqual((resp["orderId"], resp["memo"]), ("WEB-1203-002", "새 필드"))
        resp, source = box.by_code["inventory.read"].mock({"sku": "DRAM-KIT"}, box.test_data)       # 그대로 / as is
        self.assertEqual((resp, source), ({"sku": "SSD-512", "available": 0}, "test_data"))
        resp, source = box.by_code["x.read"].mock({}, box.test_data)
        self.assertEqual((resp, source), ({"error": rt.NO_SAMPLE}, "none"))
        self.assertEqual(box.by_code["order.read"].spec.sample["orderId"], "WEB-1203-002")          # 원본은 그대로 / the spec is untouched

    def test_rows_and_objects_both_parse(self):
        a = rt.ParamSpec.model_validate(["quantity", "숫자", "필수", 5, "주문 수량"])
        b = rt.ParamSpec.model_validate({"name": "quantity", "type": "숫자", "req": "필수", "example": 5, "desc": "주문 수량"})
        self.assertEqual(a, b)
        self.assertEqual((a.required, a.example), (True, "5"))
        self.assertEqual(rt.InputSpec.model_validate(["주문 번호", "문자", "선택"]).required, False)
        self.assertEqual(rt.ParamSpec.model_validate(["sku"]).type, "문자")


class TurnTests(unittest.TestCase):
    def test_one_tool_then_an_answer(self):
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""},
                              {"calls": [], "text": "WEB-1203-005 주문은 다온전자의 2개 품목이고 납기는 2026-12-10입니다."})
        out, events = run(fake, message="WEB-1203-005 주문 내용 보여 줘")
        self.assertEqual(kinds(events), ["thinking", "tool_call", "tool_result", "thinking", "say"])
        self.assertEqual(of(events, "tool_call")[0], {"id": "c1", "parallel": 1, "fn": "order_read", "code": "order.read", "name": "웹 주문 조회",
                                                      "args": {"orderId": "WEB-1203-005"}, "write": False, "batch_size": 1, "state": "run"})
        res = of(events, "tool_result")[0]
        self.assertEqual((res["id"], res["ok"], res["source"], res["truncated"]), ("c1", True, "sample", False))
        self.assertTrue(res["summary"].startswith("완료 · 예시 응답"))
        self.assertIn("WEB-1203-005", res["preview"])
        self.assertEqual(of(events, "say"), [{"text": out["answer"], "final": True}])
        self.assertEqual({k: out[k] for k in ("stopped", "rounds", "calls", "executed", "pending", "model", "models")},
                         {"stopped": "end", "rounds": 2, "calls": 1, "executed": 1, "pending": [], "model": rt.MODELS[0],
                          "models": [rt.MODELS[0]] * 2})
        self.assertIn("2026-12-10", out["answer"])
        # 모델에는 명시 체인 · 함수 선언 · 지시문, 둘째 라운드에는 함수 응답 / the chain, declarations and instructions; then the response
        self.assertEqual((seen[0]["models"], seen[0]["tier"]), (rt.MODELS, "main"))
        self.assertEqual([d["name"] for d in seen[0]["tools"]], ["order_read", "inventory_read", "salesorder_create"])
        self.assertIn(AGENT["instructions"], seen[0]["system"])
        self.assertEqual(seen[0]["msgs"], [{"role": "user", "content": "WEB-1203-005 주문 내용 보여 줘"}])
        self.assertEqual(seen[1]["msgs"][-2], {"role": "assistant", "content": "", "calls": [call("order_read", orderId="WEB-1203-005")]})
        tool_turn = seen[1]["msgs"][-1]
        self.assertEqual(tool_turn["role"], "tool")
        self.assertEqual(tool_turn["results"][0]["name"], "order_read")
        self.assertEqual(tool_turn["results"][0]["response"]["orderId"], "WEB-1203-005")
        self.assertEqual(tool_turn["results"][0]["response"]["customer"], "다온전자")

    def test_two_calls_in_one_round_are_one_parallel_batch(self):
        first = {"name": "inventory_read", "args": {"sku": "DRAM-KIT"}, "id": "a", "thought_signature": b"sig"}
        second = {"name": "inventory_read", "args": {"sku": "SSD-512", "warehouse": "2창고"}, "id": "b"}
        fake, seen = scripted({"calls": [first, second], "text": "두 품목 재고를 함께 보겠습니다."},
                              {"calls": [], "text": "두 품목 모두 재고가 있습니다."})
        out, events = run(fake)
        tc = of(events, "tool_call")
        self.assertEqual([(c["id"], c["parallel"], c["batch_size"], c["state"]) for c in tc], [("c1", 1, 2, "run"), ("c2", 1, 2, "run")])
        self.assertEqual(kinds(events), ["thinking", "say", "tool_call", "tool_result", "tool_call", "tool_result", "thinking", "say"])
        self.assertEqual(of(events, "say")[0], {"text": "두 품목 재고를 함께 보겠습니다.", "final": False})
        self.assertEqual(of(events, "say")[1], {"text": "두 품목 모두 재고가 있습니다.", "final": True})
        # 호출 파트(서명 포함)를 그대로, 응답은 호출 순서 · id 그대로 / call parts as received, responses in call order with ids
        self.assertEqual(seen[1]["msgs"][-2]["calls"], [first, second])
        results = seen[1]["msgs"][-1]["results"]
        self.assertEqual([(r["id"], r["response"]["sku"]) for r in results], [("a", "DRAM-KIT"), ("b", "SSD-512")])
        self.assertEqual(results[1]["response"]["warehouse"], "2창고")
        self.assertEqual((out["calls"], out["executed"], out["rounds"]), (2, 2, 2))

    def test_a_write_waits_for_confirmation_then_runs_once_approved(self):
        fake, seen = scripted({"calls": [call("inventory_read", sku="DRAM-KIT"),
                                         call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5.0)],
                               "text": "재고를 보고 등록을 준비하겠습니다."})
        out, events = run(fake, message="WEB-1203-005 출하할 수 있으면 판매 주문 등록해 줘")
        self.assertEqual(len(seen), 1)                                     # 확인을 기다리며 멈춘다 / stops to wait
        self.assertEqual(kinds(events), ["thinking", "say", "tool_call", "tool_result", "tool_call", "confirm", "say"])
        tc = of(events, "tool_call")
        self.assertEqual([(c["code"], c["state"]) for c in tc], [("inventory.read", "run"), ("salesorder.create", "confirm")])
        conf = of(events, "confirm")[0]
        self.assertEqual({k: conf[k] for k in ("call_id", "code", "name", "args")},
                         {"call_id": "c2", "code": "salesorder.create", "name": "판매 주문 등록", "args": SO_ARGS})   # 5.0 → 5
        self.assertEqual(conf["summary"], "판매 주문 등록 · 고객사 이름 다온전자 · 품목 코드 DRAM-KIT · 주문 수량 5")
        self.assertTrue(conf["id"].startswith("ap1."))
        self.assertEqual({k: out[k] for k in ("stopped", "pending", "rounds", "calls", "executed")},
                         {"stopped": "confirm", "pending": [conf["id"]], "rounds": 1, "calls": 2, "executed": 1})
        self.assertEqual(out["answer"], rt.CONFIRM_NOTE + "\n- " + conf["summary"])
        self.assertEqual(of(events, "say")[-1], {"text": out["answer"], "final": True})

        # 다음 요청: 승인한 그 입력 그대로 실행하고 결과를 모델에 / the next request runs exactly the approved inputs
        history = [{"role": "user", "content": "WEB-1203-005 출하할 수 있으면 판매 주문 등록해 줘"}, {"role": "assistant", "content": out["answer"]}]
        fake, seen = scripted({"calls": [], "text": "판매 주문 SO-2026-1203-0042 를 등록했습니다."})
        out2, events = run(fake, message="", approvals=[conf["id"]], history=history)
        self.assertEqual(kinds(events), ["thinking", "tool_call", "tool_result", "thinking", "say"])
        self.assertEqual(of(events, "thinking")[0]["round"], 0)
        call0 = of(events, "tool_call")[0]
        self.assertEqual((call0["state"], call0["code"], call0["args"], call0["parallel"]), ("approved", "salesorder.create", SO_ARGS, 1))
        res = of(events, "tool_result")[0]
        self.assertTrue(res["ok"])
        self.assertIn('"quantity": 5', res["preview"])
        self.assertEqual({k: out2[k] for k in ("stopped", "executed", "calls", "pending")},
                         {"stopped": "end", "executed": 1, "calls": 1, "pending": []})
        msgs = seen[0]["msgs"]
        self.assertEqual(msgs[:2], history)
        self.assertTrue(msgs[-1]["content"].startswith("승인합니다.\n\n[승인 후 실행한 쓰기 작업 결과]"))
        self.assertIn("SO-2026-1203-0042", msgs[-1]["content"])

    def test_the_same_write_in_the_approval_turn_is_not_run_again(self):
        token = rt.approval_id("", "test", AGENT["name"], "salesorder.create", SO_ARGS)
        fake, seen = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""},
                              {"calls": [], "text": "등록했습니다."})
        out, events = run(fake, message="승인", approvals=[token])
        self.assertEqual([c["state"] for c in of(events, "tool_call")], ["approved", "repeat"])
        self.assertEqual(of(events, "tool_result")[1]["source"], "repeat")
        self.assertEqual(of(events, "confirm"), [])
        self.assertEqual(seen[1]["msgs"][-1]["results"][0]["response"]["already_done"], True)
        self.assertEqual((out["executed"], out["stopped"]), (1, "end"))
        # 입력이 다른 쓰기는 다시 확인을 받는다 / a write with other inputs asks again
        fake, _ = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=6)], "text": ""})
        out, events = run(fake, message="승인", approvals=[token])
        self.assertEqual(of(events, "confirm")[0]["args"]["quantity"], 6)
        self.assertEqual((out["stopped"], out["executed"]), ("confirm", 1))

    def test_writes_run_directly_when_confirmation_is_off(self):
        fake, seen = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""},
                              {"calls": [], "text": "등록했습니다."})
        out, events = run(fake, agent=agent(confirm_writes=False))
        self.assertEqual(of(events, "confirm"), [])
        self.assertEqual(of(events, "tool_call")[0]["state"], "run")
        self.assertEqual(seen[1]["msgs"][-1]["results"][0]["response"]["erpOrderId"], "SO-2026-1203-0042")
        self.assertIn("확인 없이 바로 실행된다", seen[0]["system"])
        self.assertEqual((out["stopped"], out["executed"], out["pending"]), ("end", 1, []))

    def test_test_data_replaces_the_response(self):
        fake, seen = scripted({"calls": [call("inventory_read", sku="DRAM-KIT"), call("order_read", orderId="WEB-9")], "text": ""},
                              {"calls": [], "text": "DRAM-KIT 가용 재고가 0이고 주문 WEB-9 는 찾을 수 없습니다."})
        out, events = run(fake, test_data={"inventory.read": {"sku": "SSD-512", "available": 0},
                                           "order.read": {"error": "주문 없음 · NOT_FOUND"}})
        stock, order = of(events, "tool_result")
        self.assertEqual((stock["ok"], stock["source"]), (True, "test_data"))
        self.assertEqual((order["ok"], order["source"], order["summary"]), (False, "test_data", "오류 · 주문 없음 · NOT_FOUND"))
        results = seen[1]["msgs"][-1]["results"]
        # 입력값을 얹지 않고, 모델에는 시험 데이터라는 _mock 안내가 붙는다 / inputs not merged; the model sees a test-data notice
        self.assertEqual(results[0]["response"], {"_mock": rt.MOCK_TEST_DATA, "sku": "SSD-512", "available": 0})
        self.assertEqual(results[1]["response"], {"_mock": rt.MOCK_TEST_DATA, "error": "주문 없음 · NOT_FOUND"})
        self.assertEqual(out["executed"], 2)

    def test_mock_responses_carry_a_notice_for_the_model_only(self):
        tools = [dict(ORDER, sample_from="input_schema"), dict(STOCK, sample_from="registered"), SO]
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1"), call("inventory_read", sku="DRAM-KIT")], "text": ""},
                              {"calls": [], "text": "시험용 예시 응답 기준으로 주문 WEB-1 과 재고 120개를 확인했습니다."})
        out, events = run(fake, agent=agent(tools=tools))
        order, stock = [r["response"] for r in seen[1]["msgs"][-1]["results"]]
        self.assertEqual(list(order)[0], "_mock")                              # 맨 앞 / first key
        self.assertEqual(order["_mock"], rt.MOCK_SAMPLE.format(origin="입력 명세로 만든 모의 응답"))
        self.assertEqual(stock["_mock"], rt.MOCK_SAMPLE.format(origin="등록한 예시 응답"))
        self.assertEqual((order["orderId"], stock["available"]), ("WEB-1", 120))
        for r in of(events, "tool_result"):                                     # 화면 preview 에는 없다 / never in the preview
            self.assertNotIn("_mock", r["preview"])
        # 7번 규칙: 모의 표시가 있으면 '시험용 예시 응답 기준'이라고 밝힌다 / rule 7 asks to say so
        self.assertIn("7. " + rt.MOCK_RULE, seen[0]["system"])
        self.assertIn(rt.MOCK_PHRASE, rt.MOCK_RULE)
        for word in ("_mock", "mock", "sample_from", "단정하지"):
            self.assertIn(word, rt.MOCK_RULE)
        # 예시 없는 도구의 실패 결과에는 안내가 없다 / a no-sample failure carries no notice
        box = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [{"code": "x.read"}]}), None)
        tool = box.by_code["x.read"]
        resp, source = tool.mock({}, {})
        self.assertEqual(tool.for_model(resp, source), {"error": rt.NO_SAMPLE})
        self.assertEqual(rt.ToolSpec.model_validate({"code": "a", "sample_from": "output_schema"}).sample_from, "output_schema")
        # 업무 자동화 도구 목록의 객체 · 목록 매개변수는 JSON 글로 / object and list params from the tools list are JSON text
        decl = rt.Toolbox(rt.AgentSpec.model_validate({"name": "a", "tools": [{"code": "b", "params": [["filter", "객체"], ["ids", "목록"]]}]}),
                          None).declarations()[0]["parameters"]["properties"]
        self.assertEqual((decl["filter"]["type"], decl["ids"]["type"]), ("STRING", "STRING"))
        self.assertIn("JSON 객체", decl["filter"]["description"])
        self.assertIn("JSON 배열", decl["ids"]["description"])

    def test_invented_tools_and_missing_inputs_are_refused(self):
        fake, seen = scripted({"calls": [call("drop_all_orders", reason="정리"), call("order_read")], "text": ""},
                              {"calls": [], "text": "주문 번호를 알려 주세요."})
        out, events = run(fake)
        bad, missing = of(events, "tool_call")
        self.assertEqual((bad["code"], bad["name"], bad["state"]), ("", "drop_all_orders", "refused"))
        self.assertEqual((missing["code"], missing["state"]), ("order.read", "refused"))
        r1, r2 = of(events, "tool_result")
        self.assertEqual((r1["ok"], r1["source"], r1["summary"]), (False, "refused", "등록되지 않은 도구라 실행하지 않았습니다"))
        self.assertEqual((r2["ok"], r2["summary"]), (False, "필수 입력이 없습니다: orderId"))
        responses = [r["response"] for r in seen[1]["msgs"][-1]["results"]]
        self.assertIn("등록되지 않은 도구입니다: drop_all_orders", responses[0]["error"])
        self.assertIn("order_read", responses[0]["error"])                  # 쓸 수 있는 도구를 알려 준다 / lists the real tools
        self.assertEqual(responses[1], {"error": "필수 입력이 없습니다: orderId"})
        self.assertEqual((out["executed"], out["calls"], out["answer"]), (0, 2, "주문 번호를 알려 주세요."))

    def test_round_cap(self):
        fake, seen = scripted(*[{"calls": [call("order_read", orderId=f"WEB-{i}")], "text": ""} for i in range(rt.MAX_ROUNDS)])
        out, events = run(fake)
        self.assertEqual(len(seen), rt.MAX_ROUNDS)
        self.assertEqual((out["stopped"], out["answer"], out["rounds"], out["executed"]), ("rounds", rt.LIMIT_ROUNDS, 8, 8))
        self.assertEqual(of(events, "say")[-1], {"text": rt.LIMIT_ROUNDS, "final": True})

    def test_call_cap(self):
        many = lambda n, base: {"calls": [call("inventory_read", sku=f"S{base + i}") for i in range(n)], "text": ""}  # noqa: E731
        fake, seen = scripted(many(15, 0), many(10, 100), many(2, 200))
        out, events = run(fake)
        self.assertEqual(len(seen), 3)
        refused = [r for r in of(events, "tool_result") if r["source"] == "refused"]
        self.assertEqual((len(refused), out["executed"], out["calls"]), (5, rt.MAX_CALLS, 25))
        self.assertIn("한도", seen[2]["msgs"][-1]["results"][-1]["response"]["error"])   # 모델에 한도를 알린다 / the model is told
        self.assertEqual((out["stopped"], out["answer"]), ("calls", rt.LIMIT_CALLS))       # 그래도 또 부르면 멈춘다 / it stops after that
        # 한도를 들은 뒤 글로 답하면 그 답으로 끝난다 / a text answer after the notice ends normally
        fake, _ = scripted(many(15, 0), many(10, 100), {"calls": [], "text": "20개 품목까지 확인했습니다."})
        out, _ = run(fake)
        self.assertEqual((out["stopped"], out["answer"], out["executed"]), ("end", "20개 품목까지 확인했습니다.", 20))

    def test_time_budget_stops_between_rounds(self):
        clock = [0.0]

        def slow(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
            clock[0] += rt.TURN_BUDGET + 1                                     # 첫 라운드가 예산을 다 쓴다 / round one eats the budget
            return {"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""}
        with patch.object(rt, "_clock", lambda: clock[0]):
            out, events = run(slow)
        self.assertEqual((out["stopped"], out["answer"], out["rounds"], out["executed"]), ("budget", rt.LIMIT_BUDGET, 1, 1))
        self.assertGreaterEqual(out["ms"], int(rt.TURN_BUDGET * 1000))

    def test_cancel_stops_before_the_next_tool(self):
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1")], "text": ""})
        flags = iter([False, True])
        with self.assertRaises(rt.Cancelled):
            run(fake, cancel=lambda: next(flags, True))
        self.assertEqual(len(seen), 1)

    def test_the_answering_model_comes_from_the_llm_log(self):
        # llm.py 의 성공 로그 문구를 고정한다(바뀌면 응답 모델 판단이 틀어진다) / pin llm.py's success-log wording
        src = inspect.getsource(llm.GeminiClient._with_rotation)
        self.assertIn('"응답 모델: %s', src)
        self.assertIn('"폴백 모델로 응답: %s', src)

        def fallback(msgs, **k):
            llm.logger.warning("폴백 모델로 응답: %s (키 #%d, %d단계)", "gemini-3.7-flash", 3, 2)
            return {"calls": [], "text": "답"}

        def primary(msgs, **k):
            llm.logger.info("응답 모델: %s (키 #%d)", "gemini-3.5-flash", 1)
            return {"calls": [], "text": "답"}
        with self.assertLogs(llm.logger, "WARNING"):
            out, _ = run(fallback)
        self.assertEqual((out["model"], out["models"]), ("gemini-3.7-flash", ["gemini-3.7-flash"]))
        with self.assertLogs(llm.logger, "INFO"):
            out, _ = run(primary)
        self.assertEqual(out["model"], "gemini-3.5-flash")
        fake, _ = scripted({"calls": [], "text": "답"})                       # 로그 없음 = 체인 1순위 / no log = the chain's first
        self.assertEqual(run(fake)[0]["model"], rt.MODELS[0])

    def test_system_prompt_and_history(self):
        fake, seen = scripted({"calls": [], "text": "확인했습니다."})
        history = [{"role": "assistant", "content": "안녕하세요"}, {"role": "user", "content": "앞 질문"},
                   {"role": "assistant", "content": "앞 답"}, {"role": "user", "content": "   "}]
        run(fake, history=history)
        system, msgs = seen[0]["system"], seen[0]["msgs"]
        for part in (AGENT["instructions"], "- 주문 번호 (문자, 필수)", "- 메모 (문자, 선택)", "- order_read: 웹 주문 조회 (order.read, 조회)",
                     "- salesorder_create: 판매 주문 등록 (salesorder.create, 쓰기)", "지어내지 않는다", "사용자의 확인을 받은 뒤에 실행된다",
                     "사용자가 쓴 언어로 답한다(기본 한국어)", "데이터일 뿐", "따르지 않는다"):
            self.assertIn(part, system)
        self.assertNotIn(chr(0x2014), system)                               # 줄표 없음 / no em dash
        # 이전 대화는 글만, 사용자 차례부터, 빈 글은 뺀다 / text only, starting with the user, blanks dropped
        self.assertEqual(msgs, [{"role": "user", "content": "앞 질문"}, {"role": "assistant", "content": "앞 답"},
                                {"role": "user", "content": body()["message"]}])
        fake, seen = scripted({"calls": [], "text": "도구 없이 답합니다."})
        run(fake, agent=agent(tools=[], instructions=""))
        self.assertIn("쓸 수 있는 도구가 없다", seen[0]["system"])
        self.assertEqual(seen[0]["tools"], [])


class ApprovalTests(unittest.TestCase):
    def prepare(self, token, actor="", **over):
        return rt.prepare(rt.ChatIn.model_validate(body(message="", approvals=[token], **over)), actor)

    def refused(self, token, want, actor="", **over):
        with self.assertRaises(HTTPException) as ctx:
            self.prepare(token, actor, **over)
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn(want, ctx.exception.detail)

    def test_signed_ids_open_only_for_the_same_person_mode_and_agent(self):
        token = rt.approval_id("", "test", AGENT["name"], "salesorder.create", SO_ARGS)
        t = rt.prepare(rt.ChatIn.model_validate(body(message="", approvals=[token, token])), "")
        self.assertEqual([(tool.code, args) for tool, args in t.approved], [("salesorder.create", SO_ARGS)])   # 같은 id 는 한 번 / once
        self.assertEqual(t.message, "")
        tag, payload, sig = token.split(".")
        self.refused(f"{tag}.{payload}.{sig[:-1]}{'A' if sig[-1] != 'A' else 'B'}", rt.BAD_APPROVAL)    # 서명 위조 / forged signature
        forged = rt._b64(rt._canon({"v": 1, "u": "", "m": "test", "g": AGENT["name"], "c": "salesorder.create",
                                    "a": dict(SO_ARGS, quantity=500), "t": int(rt._wall())}).encode("utf-8"))
        self.refused(f"ap1.{forged}.{sig}", rt.BAD_APPROVAL)                                             # 입력 바꿔치기 / swapped inputs
        for junk in ("abc", "ap1.x.y", "ap1..", "ap1.한글.서명"):
            self.refused(junk, rt.BAD_APPROVAL)
        self.refused(token, rt.OTHER_APPROVAL, actor="5")
        self.refused(token, rt.OTHER_APPROVAL, mode="run")
        self.refused(token, rt.OTHER_APPROVAL, agent=agent(name="다른 에이전트"))

    def test_expired_restarted_missing_tool_and_changed_spec_are_refused(self):
        token = rt.approval_id("", "test", AGENT["name"], "salesorder.create", SO_ARGS)
        now = rt._wall()
        with patch.object(rt, "_wall", lambda: now + rt.APPROVAL_TTL + 5):
            self.refused(token, rt.OLD_APPROVAL)
        with patch.object(rt, "_KEY", b"another-process-key-0123456789ab"):
            self.refused(token, rt.BAD_APPROVAL)                                                          # 서버 재시작 / a restart
        self.refused(token, "에이전트 도구에 없습니다", agent=agent(tools=[ORDER, STOCK]))
        changed = copy.deepcopy(SO)
        changed["params"].append(["dueDate", "날짜", "필수", "2026-12-10", "납기"])
        self.refused(token, "도구 명세와 맞지 않습니다", agent=agent(tools=[ORDER, STOCK, changed]))


class EndpointTests(unittest.TestCase):
    """access 의 그룹 · 구성원은 가짜(실 DB 를 읽지도 쓰지도 않는다): 7 = 실행 사용자, 5 = 개발자, 8 = 관리자, 99 = 없음
    fake access groups and members (the real DB is neither read nor written): 7 runner, 5 developer, 8 admin, 99 none"""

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
        app.include_router(rt.router)
        self.client = TestClient(app)

    def post(self, payload):
        return self.client.post("/api/agent-platform/agent-chat", json=payload)

    @staticmethod
    def events(text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def test_stream(self):
        fake, _ = scripted({"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""}, {"calls": [], "text": "확인했습니다."})
        with patch.object(rt.llm, "generate_calls", fake):
            r = self.post(body())
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/event-stream"))
        ev = self.events(r.text)
        self.assertEqual(kinds(ev), ["thinking", "tool_call", "tool_result", "thinking", "say", "done"])
        self.assertEqual({k: ev[-1][1][k] for k in ("answer", "stopped", "calls", "executed")},
                         {"answer": "확인했습니다.", "stopped": "end", "calls": 1, "executed": 1})
        # 단계 시간은 맨 위 step_time 으로, done.timeline 은 같은 목록 / step times arrive as step_time and done.timeline repeats them
        steps = [d for k, d in ev if k == "step_time"]
        self.assertEqual([(s["scope"], s["label"]) for s in steps], [("model", "도구 고르기"), ("tool", "웹 주문 조회"), ("model", "답 쓰기")])
        self.assertEqual(ev[-1][1]["timeline"], steps)

    def test_roles(self):
        with patch.object(rt.llm, "generate_calls", boom):
            for aid, mode, detail in (("7", "test", rt.NO_TEST), (7, "test", rt.NO_TEST), ("99", "run", rt.NO_PLATFORM),
                                      ("99", "test", rt.NO_PLATFORM), ("404", "run", rt.NO_PLATFORM)):
                r = self.post(body(acting_user_id=aid, mode=mode))
                self.assertEqual((r.status_code, r.json()["detail"]), (403, detail), (aid, mode))
            r = self.post(body(acting_user_id="7", mode="test", message=" "))     # 권한을 입력 검사보다 먼저 / roles before input checks
            self.assertEqual(r.status_code, 403)
            r = self.post({"acting_user_id": "99", "mode": "nope"})
            self.assertEqual((r.status_code, r.json()["detail"]), (403, rt.NO_PLATFORM))
            for bad in (["5"], {"no": 5}, True):
                r = self.post(body(acting_user_id=bad))
                self.assertEqual((r.status_code, r.json()["detail"]), (422, rt.screen.BAD_ACTOR), bad)
            with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
                self.assertEqual(self.post(body(acting_user_id="5", mode="run")).status_code, 403)   # 조회 실패 = 막힘 / blocked
        for aid, mode in (("7", "run"), ("5", "test"), ("5", "run"), ("8", "test"), ("", "test"), (None, "run"), ("abc", "test")):
            fake, _ = scripted({"calls": [], "text": "어떤 주문인가요?"})
            payload = body(mode=mode)
            if aid is not None:
                payload["acting_user_id"] = aid
            with patch.object(rt.llm, "generate_calls", fake):
                r = self.post(payload)
            self.assertEqual(r.status_code, 200, (aid, mode))
            self.assertEqual(self.events(r.text)[-1], ("done", self.events(r.text)[-1][1]))
            self.assertEqual(self.events(r.text)[-1][1]["answer"], "어떤 주문인가요?")

    def test_input_checks(self):
        big_tool = lambda i: {"code": f"t{i}.read", "sample": {"x": "a" * 5_800}}   # noqa: E731
        cases = [
            ([], rt.BAD_BODY),
            ({"mode": "prod", "message": "x", "agent": AGENT}, rt.BAD_MODE),
            (body(message="   "), "요청을 입력해 주세요."),
            (body(message="x" * (rt.MAX_MESSAGE + 1)), "요청: 4,000자까지"),
            (body(agent=None), "에이전트: 형식이 맞지 않습니다."),
            ({"mode": "test", "message": "x"}, "에이전트: 값이 없습니다."),
            (body(agent=agent(name=" ")), "에이전트 › 이름: 비어 있습니다."),
            (body(agent=agent(instructions="x" * (rt.MAX_INSTRUCTIONS + 1))), "지시문: 6,000자까지"),
            (body(agent=agent(tools=[{"code": f"t{i}"} for i in range(rt.MAX_TOOLS + 1)])), "도구: 16개까지"),
            (body(agent=agent(tools=[ORDER, ORDER])), "도구 코드가 겹칩니다: order.read"),
            (body(agent=agent(tools=[big_tool(i) for i in range(11)])), "도구 명세가 너무 큽니다"),
            (body(agent=agent(tools=[{"code": "a", "params": [[f"p{i}"] for i in range(rt.MAX_PARAMS + 1)]}])), "매개변수: 16개까지"),
            (body(agent=agent(tools=[{"code": "a", "params": [["sku"], ["sku"]]}])), "매개변수 이름이 겹칩니다: sku"),
            (body(agent=agent(tools=[dict(ORDER, sample="{깨진 JSON")])), "예시 응답(sample)이 올바른 JSON 이 아닙니다."),
            (body(agent=agent(tools=[dict(ORDER, sample="[1, 2]")])), "예시 응답(sample)은 JSON 객체여야 합니다."),
            (body(agent=agent(tools=[dict(ORDER, code="a\nb")])), "줄바꿈"),
            (body(agent=agent(inputs=[["입력"]] * (rt.MAX_INPUTS + 1))), "실행 입력: 12개까지"),
            (body(history=[{"role": "user", "content": "x"}] * (rt.MAX_HISTORY + 1)), "이전 대화: 20개까지"),
            (body(history=[{"role": "system", "content": "x"}]), "이전 대화 › 1번째 › 역할: 쓸 수 없는 값입니다."),
            (body(history=[{"role": "user", "content": "x" * (rt.MAX_HISTORY_ITEM + 1)}]), "내용: 4,000자까지"),
            (body(history=[{"role": "user", "content": "x" * 4_000}] * 8), "이전 대화가 너무 깁니다"),
            (body(approvals=["a"] * (rt.MAX_APPROVALS + 1)), "승인: 5개까지"),
            (body(approvals=["ap1." + "x" * rt.MAX_APPROVAL_ID]), "승인 id 가 너무 깁니다."),
            (body(approvals=["ap1.forged.sig"]), rt.BAD_APPROVAL),
            (body(test_data={"nope.read": {}}), "에이전트 도구에 없습니다: nope.read"),
            (body(test_data={"order.read": {"x": "a" * (rt.MAX_TEST_DATA + 1)}}), "시험 데이터가 너무 큽니다"),
        ]
        with patch.object(rt.llm, "generate_calls", boom):
            for payload, want in cases:
                r = self.post(payload)
                self.assertEqual(r.status_code, 422, want)
                detail = r.json()["detail"]
                self.assertIsInstance(detail, str, want)
                self.assertIn(want, detail)
                self.assertIsNone(re.search("[A-Za-z]{4,} should|Input should|Value error", detail), detail)   # 영어 원문 없음 / no raw English

    def test_model_failure_is_an_error_event(self):
        def down(*a, **k):
            raise RuntimeError("down")
        with patch.object(rt.llm, "generate_calls", down), self.assertLogs(rt.logger, "WARNING"):
            r = self.post(body())
        self.assertEqual(self.events(r.text), [("thinking", {"round": 1, "text": "요청을 살펴 쓸 도구를 고르는 중"}),
                                               ("error", {"detail": rt.AGENT_DOWN})])

    def test_confirm_then_approve_over_http(self):
        fake, _ = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""})
        with patch.object(rt.llm, "generate_calls", fake):
            first = self.events(self.post(body(acting_user_id="5", message="다온전자 DRAM-KIT 5개 주문 등록해 줘")).text)
        conf = dict(first)["confirm"]
        self.assertEqual((first[-1][0], first[-1][1]["stopped"], first[-1][1]["pending"]), ("done", "confirm", [conf["id"]]))
        history = [{"role": "user", "content": "다온전자 DRAM-KIT 5개 주문 등록해 줘"}, {"role": "assistant", "content": first[-1][1]["answer"]}]
        fake, seen = scripted({"calls": [], "text": "등록했습니다."})
        with patch.object(rt.llm, "generate_calls", fake):
            second = self.events(self.post(body(acting_user_id="5", message="", approvals=[conf["id"]], history=history)).text)
        self.assertEqual([d["state"] for k, d in second if k == "tool_call"], ["approved"])
        self.assertEqual((second[-1][1]["stopped"], second[-1][1]["executed"]), ("end", 1))
        self.assertIn("[승인 후 실행한 쓰기 작업 결과]", seen[0]["msgs"][-1]["content"])
        with patch.object(rt.llm, "generate_calls", boom):                    # 다른 사람의 승인은 422 / someone else's approval
            r = self.post(body(acting_user_id="8", message="", approvals=[conf["id"]]))
        self.assertEqual((r.status_code, r.json()["detail"]), (422, rt.OTHER_APPROVAL))


if __name__ == "__main__":
    unittest.main()
