# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 실행 엔진의 구조화된 결과(2026-12-05, app/agent_platform_runtime.py): 화면의 ai365.run 이 받을 JSON.

- output_example 이 있으면 최종 답 = 예시와 같은 키 · 모양 · 값 형식의 JSON 하나 → done.result(예시에 없는 키는 버림, 안쪽 빠진 키 null,
  숫자 글 → 숫자, 코드 블록 벗김, 결과 글 안의 모의 문구 제거), done.answer · say final = 서버가 만든 한 줄, done.mock = 모의 응답 사용
- 고치기 한 번(JSON 아님 · 최상위 키 빠짐 · 형식 틀림) → 그래도 틀리면 error result_invalid, {"error": …} = error result_unavailable
- 쓰기 확인으로 멈춘 턴은 result 없음, approvals 로 다시 보낸 턴에서 result, output_example 검사 422, 보내지 않으면 종전 그대로
실제 LLM · DB 없음(llm.generate_calls 를 가짜로). 도구 명세 · 가짜 모델 도우미는 test_agent_platform_runtime 의 것을 쓴다.

The runtime's structured result (2026-12-05): the JSON the screen's ai365.run receives; the fitting rules, one repair round,
result_invalid and result_unavailable errors, no result while waiting for confirmation and a result on the approval turn, the 422
checks, and the unchanged text mode. No real LLM or DB."""
import copy
import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import agent_platform_runtime as rt
from test_agent_platform_runtime import SO_ARGS, body, call, of, run, scripted

EXAMPLE = {"order": {"id": "WEB-1203-002", "customer": "다온전자", "dueDate": "2026-12-10"},
           "items": [{"sku": "DRAM-KIT", "qty": 5, "available": 120}]}
WRITTEN = {"written": {"so": "SO-2026-1203-0042"}}
ORDER_DATA = {"order.read": {"orderId": "WEB-1203-005", "customer": "다온전자", "dueDate": "2026-12-12",
                             "items": [{"sku": "DRAM-KIT", "qty": 5}, {"sku": "SSD-512", "qty": 2}]}}
GOOD = {"order": {"id": "WEB-1203-005", "customer": "다온전자", "dueDate": "2026-12-12"},
        "items": [{"sku": "DRAM-KIT", "qty": 5, "available": 120}, {"sku": "SSD-512", "qty": 2, "available": 120}]}


def text(value):
    return {"calls": [], "text": value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}


class ResultTests(unittest.TestCase):
    def test_a_json_result_after_tools(self):
        reply = dict(copy.deepcopy(GOOD), summary="요약은 넣지 않는다")       # 예시에 없는 키 / a key the example lacks
        reply["order"]["customer"] = "다온전자 (시험용 예시 응답 기준)"          # 결과 글 안의 모의 문구 / mock wording inside
        reply["items"][1]["available"] = "120"                                 # 숫자 글 / numeric text
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""},
                              {"calls": [call("inventory_read", sku="DRAM-KIT"), call("inventory_read", sku="SSD-512")], "text": ""},
                              text(reply))
        out, events = run(fake, message='실행 입력: {"주문 번호": "WEB-1203-005"}', output_example=EXAMPLE, test_data=ORDER_DATA)
        self.assertEqual(out["result"], GOOD)
        self.assertEqual((out["stopped"], out["rounds"], out["mock"]), ("end", 3, True))
        self.assertEqual(out["answer"], "결과를 만들었습니다: order(id WEB-1203-005, customer 다온전자) · items 2건 (시험용 예시 응답 기준)")
        self.assertEqual(of(events, "say")[-1], {"text": out["answer"], "final": True})
        system = seen[0]["system"]
        for part in ("[결과 형식]", "[결과 예시]", json.dumps(EXAMPLE, ensure_ascii=False, indent=1), "예시 값을 베끼지 말고 null 로 둔다",
                     "예시에 없는 키(요약 · 설명 · 메모 등)는 넣지 않는다", '{"error": "사용자에게 보일 한국어 한 줄"}', "7. " + rt.MOCK_RULE_JSON,
                     "도구를 부르지 말고 아래 [결과 형식]의 error JSON 을 쓴다"):
            self.assertIn(part, system)
        self.assertNotIn(rt.MOCK_RULE, system)                                 # 글 답의 7번 규칙은 빠진다 / the text-mode rule 7 is gone

    def test_fenced_json_note_and_no_mock_without_tools(self):
        fake, seen = scripted(text("```json\n" + json.dumps(WRITTEN) + "\n```"))
        out, _ = run(fake, output_example=WRITTEN, output_note="written.so = ERP 판매 주문 번호")
        self.assertEqual((out["result"], out["mock"]), (WRITTEN, False))
        self.assertEqual(out["answer"], "결과를 만들었습니다: written(so SO-2026-1203-0042)")
        self.assertIn("[결과 키 설명]\nwritten.so = ERP 판매 주문 번호", seen[0]["system"])

    def test_one_repair_round_then_success(self):
        fake, seen = scripted(text("주문은 다온전자 것입니다."), text(GOOD))
        out, events = run(fake, output_example=EXAMPLE)
        self.assertEqual(out["result"], GOOD)
        self.assertEqual(seen[1]["msgs"][-2], {"role": "assistant", "content": "주문은 다온전자 것입니다."})
        ask = seen[1]["msgs"][-1]
        self.assertEqual(ask["role"], "user")
        self.assertTrue(ask["content"].startswith("[고치기]"))
        self.assertIn("JSON 객체가 아닙니다", ask["content"])
        self.assertEqual([d["text"] for d in of(events, "thinking")], ["요청을 살펴 쓸 도구를 고르는 중", rt.REPAIR_THINKING])
        self.assertEqual(out["rounds"], 2)

    def test_missing_keys_and_wrong_types_are_repaired(self):
        fake, seen = scripted(text({"order": GOOD["order"]}), text(GOOD))
        self.assertEqual(run(fake, output_example=EXAMPLE)[0]["result"], GOOD)
        self.assertIn("최상위 키가 빠졌습니다: items", seen[1]["msgs"][-1]["content"])
        fake, seen = scripted(text({"order": GOOD["order"], "items": "없음"}), text(GOOD))
        run(fake, output_example=EXAMPLE)
        self.assertIn("items 는 목록이어야 합니다", seen[1]["msgs"][-1]["content"])
        fake, seen = scripted(text({"order": GOOD["order"], "items": [{"sku": "A", "qty": "다섯", "available": 1}]}), text(GOOD))
        run(fake, output_example=EXAMPLE)
        self.assertIn("items[0].qty 는 숫자여야 합니다", seen[1]["msgs"][-1]["content"])
        # 안쪽의 빠진 키는 고치기 없이 null / missing inner keys become null without a repair
        fake, seen = scripted(text({"order": {"id": "WEB-1"}, "items": [{"sku": "A"}]}))
        out, _ = run(fake, output_example=EXAMPLE)
        self.assertEqual(out["result"], {"order": {"id": "WEB-1", "customer": None, "dueDate": None},
                                         "items": [{"sku": "A", "qty": None, "available": None}]})
        self.assertEqual(len(seen), 1)

    def test_still_invalid_after_the_repair_is_result_invalid(self):
        fake, seen = scripted(text("결과는 이렇습니다."), text("여전히 글입니다."))
        events = []
        with patch.object(rt.llm, "generate_calls", fake), self.assertRaises(rt.TurnError) as ctx:
            rt.run_turn(rt.prepare(rt.ChatIn.model_validate(body(output_example=EXAMPLE)), ""), lambda k, d: events.append((k, d)))
        self.assertEqual(ctx.exception.code, rt.RESULT_INVALID)
        self.assertTrue(ctx.exception.detail.startswith(rt.BAD_RESULT))
        self.assertEqual((len(seen), of(events, "say")), (2, []))              # 최종 say 없음 / no final say

    def test_an_error_json_is_result_unavailable_unless_the_example_has_an_error_key(self):
        fake, _ = scripted(text({"error": "주문 번호 WEB-9 를 찾을 수 없습니다."}))
        with patch.object(rt.llm, "generate_calls", fake), self.assertRaises(rt.TurnError) as ctx:
            rt.run_turn(rt.prepare(rt.ChatIn.model_validate(body(output_example=EXAMPLE)), ""), lambda k, d: None)
        self.assertEqual((ctx.exception.code, ctx.exception.detail), (rt.RESULT_UNAVAILABLE, "주문 번호 WEB-9 를 찾을 수 없습니다."))
        own = {"error": None, "count": 0}                                      # 예시에 error 키가 있으면 보통 결과 / a normal result
        fake, seen = scripted(text({"error": "없음"}), text({"error": "없음", "count": 0}))
        out, _ = run(fake, output_example=own)
        self.assertEqual(out["result"], {"error": "없음", "count": 0})
        self.assertIn("최상위 키가 빠졌습니다: count", seen[1]["msgs"][-1]["content"])
        self.assertNotIn('{"error": "사용자에게 보일 한국어 한 줄"}', seen[0]["system"])

    def test_no_result_while_waiting_then_a_result_on_the_approval_turn(self):
        fake, _ = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""})
        out, events = run(fake, output_example=WRITTEN)
        self.assertEqual((out["stopped"], out["result"], out["mock"]), ("confirm", None, False))
        token = of(events, "confirm")[0]["id"]
        fake, seen = scripted(text({"written": {"so": "SO-2026-1203-0042"}}))
        out, events = run(fake, message="", approvals=[token], output_example=WRITTEN)
        self.assertEqual((out["result"], out["mock"], out["executed"]), (WRITTEN, True, 1))
        self.assertEqual(out["answer"], "결과를 만들었습니다: written(so SO-2026-1203-0042) (시험용 예시 응답 기준)")
        self.assertIn("[승인 후 실행한 쓰기 작업 결과]", seen[0]["msgs"][-1]["content"])
        self.assertEqual(of(events, "tool_call")[0]["args"], SO_ARGS)

    def test_text_mode_is_unchanged(self):
        fake, seen = scripted({"calls": [call("order_read", orderId="WEB-1")], "text": ""}, text("주문을 확인했습니다."))
        out, _ = run(fake)
        self.assertEqual((out["result"], out["mock"], out["answer"]), (None, True, "주문을 확인했습니다."))
        self.assertIn("7. " + rt.MOCK_RULE, seen[0]["system"])
        self.assertNotIn("[결과 형식]", seen[0]["system"])
        self.assertIn("도구를 부르기 전에 사용자에게 짧게 묻는다", seen[0]["system"])


class ResultEndpointTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(rt.router)
        self.client = TestClient(app)

    def post(self, payload):
        return self.client.post("/api/agent-platform/agent-chat", json=payload)

    @staticmethod
    def events(raw):
        out = []
        for block in raw.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def test_stream_with_a_result_and_the_error_codes(self):
        fake, _ = scripted(text(GOOD))
        with patch.object(rt.llm, "generate_calls", fake):
            ev = self.events(self.post(body(mode="run", output_example=json.dumps(EXAMPLE))).text)   # 글로 보내도 된다 / text works
        self.assertEqual(ev[-1][0], "done")
        self.assertEqual((ev[-1][1]["result"], ev[-1][1]["mock"]), (GOOD, False))
        fake, _ = scripted(text("글"), text("또 글"))
        with patch.object(rt.llm, "generate_calls", fake):
            ev = self.events(self.post(body(output_example=EXAMPLE)).text)
        self.assertEqual([k for k, _ in ev][-1], "error")
        self.assertEqual(ev[-1][1]["code"], rt.RESULT_INVALID)
        self.assertNotIn("done", [k for k, _ in ev])
        fake, _ = scripted(text({"error": "권한이 없습니다."}))
        with patch.object(rt.llm, "generate_calls", fake):
            ev = self.events(self.post(body(output_example=EXAMPLE)).text)
        self.assertEqual(ev[-1], ("error", {"detail": "권한이 없습니다.", "code": rt.RESULT_UNAVAILABLE}))

    def test_input_checks(self):
        def boom(*a, **k):
            raise AssertionError("입력 검사에 걸리면 모델을 부르면 안 됩니다 / no model call on a 422")
        cases = [
            (body(output_example={"x": "a" * rt.MAX_OUTPUT_EXAMPLE}), "결과 예시(output_example)는 6,000자까지 쓸 수 있습니다."),
            (body(output_example="{" + '"x": "' + "a" * rt.MAX_OUTPUT_EXAMPLE + '"}'), "결과 예시(output_example)는 6,000자까지 쓸 수 있습니다."),
            (body(output_example=[1, 2]), "결과 예시(output_example)는 키가 하나 이상인 JSON 객체여야 합니다."),
            (body(output_example={}), "결과 예시(output_example)는 키가 하나 이상인 JSON 객체여야 합니다."),
            (body(output_example="{깨진"), "결과 예시(output_example)가 올바른 JSON 이 아닙니다."),
            (body(output_example=EXAMPLE, output_note="x" * (rt.MAX_OUTPUT_NOTE + 1)), "결과 키 설명: 500자까지 쓸 수 있습니다."),
        ]
        with patch.object(rt.llm, "generate_calls", boom):
            for payload, want in cases:
                r = self.post(payload)
                self.assertEqual((r.status_code, r.json()["detail"]), (422, want), want)
        fake, _ = scripted(text("보통 글"))
        with patch.object(rt.llm, "generate_calls", fake):                     # 빈 글 = 보내지 않은 것 / an empty text = absent
            ev = self.events(self.post(body(output_example="  ")).text)
        self.assertEqual((ev[-1][1]["result"], ev[-1][1]["answer"]), (None, "보통 글"))


if __name__ == "__main__":
    unittest.main()
