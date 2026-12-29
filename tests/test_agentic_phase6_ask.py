# -*- coding: utf-8 -*-
"""Agentic 6차 D: 되묻기 도구 ask_user 와 답 API(POST …/questions/{id}). 가짜 모델로 질문 → status waiting → 선택 · 직접 쓴 답 → 같은
question_id 로 답이 찬 이벤트 → '사용자의 답: …' 결과로 턴이 이어지는 흐름, 409(이미 답함 · 닫힘) · 404(없는 질문) · 400(빈 답 · 틀린 번호 ·
300자 넘는 글 · 선택지 전용 질문에 글), 중단(closed stopped), 에이전트 대화의 10분(closed timeout), 재시작 정리, 플랜 모드 · 내 컴퓨터 폴더 ·
에이전트 대화에서도 되는지, 잘못된 인자 · 한 라운드의 두 번째 질문 · 서브에이전트의 호출, 기능 깃발을 본다. 실제 LLM · 실 DB · 네트워크 없음.

Agentic phase 6 D: the ask_user tool and its answer API (POST …/questions/{id}). With fake models: the question, status waiting, an
answer by choice or own text, the question event re-emitted with the answer under the same question_id and the turn going on with
'사용자의 답: …'; 409 (answered or closed), 404 (unknown), 400 (empty, a bad index, over 300 chars, text for a choice-only question);
a stop (closed stopped), ten minutes without a screen in an agent chat (closed timeout), the restart cleanup; plan mode, browser
folders and agent chats; bad arguments, a second question in one round, a subagent's call; the feature flags. No real LLM, DB or
network."""
import unittest
from unittest.mock import patch

from agentic6_helpers import Case6
from test_agentic_browser import BrowserCase, FakeModel as BrowserModel
from test_agents_chat import ChatCase
from app import agentic_ask, agentic_runner as runner, agentic_store, agents_api

OPTS = [{"label": "방문형 양식", "description": "만난 사람과 자리"}, {"label": "전화형 양식"}]
ASK = ("ask_user", {"question": "보고서 양식 후보가 둘입니다. 어느 양식에 맞출까요?", "options": OPTS})


def latest(payloads: list[dict]) -> dict:
    out: dict = {}
    for p in payloads:
        out[p["question_id"]] = p
    return out


class AskCase(Case6):
    def questions(self, sid: str | None = None) -> dict:
        return latest(self.of("question", sid))

    def waiting(self, sid: str | None = None) -> list[dict]:
        return [q for q in self.questions(sid).values() if q["answer"] is None and not q["closed"]]

    async def wait_question(self, sid: str | None = None) -> dict:
        await self.until(lambda: bool(self.waiting(sid)))
        return self.waiting(sid)[0]

    async def answer(self, qid: str, body: dict, sid: str | None = None):
        return await self.req("POST", f"/api/agentic/sessions/{sid or self.sid}/questions/{qid}", {"acting_user_id": "", **body})


class AskFlowTests(AskCase):
    async def test_a_choice_answer_is_recorded_and_the_turn_goes_on_with_it(self):
        fake = self.script({"calls": [ASK]}, {"text": "전화형 양식으로 정리했습니다."})
        runner.start_turn(self.sid, "보고서 양식에 맞춰 정리해 줘")
        q = await self.wait_question()
        # 모양(덧붙임 2-1) · 대기 상태 / the shape (addendum 2 item 1) and the waiting state
        self.assertEqual(set(q), {"question_id", "call_id", "question", "options", "allow_text", "answer", "answered_at", "closed"})
        self.assertTrue(q["question_id"].startswith("q"))
        self.assertEqual(q["options"], [{"label": "방문형 양식", "description": "만난 사람과 자리"},
                                        {"label": "전화형 양식", "description": ""}])
        self.assertEqual((q["allow_text"], q["answer"], q["answered_at"], q["closed"]), (True, None, "", ""))
        call = [c for c in self.of("tool_call") if c["tool"] == "ask_user"][0]
        self.assertEqual((call["call_id"], call["group"]), (q["call_id"], "ask"))
        self.assertEqual(agentic_store.get_session(self.sid)["status"], "waiting")
        self.assertEqual(self.of("status")[-1]["state"], "waiting")
        self.assertEqual(self.of("status")[-1]["note"], agentic_ask.WAIT_NOTE)
        self.assertTrue(runner.is_running(self.sid))
        r = await self.answer(q["question_id"], {"choice": 1})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["session"]["id"], self.sid)
        await self.finish()
        qs = [p for p in self.of("question")]
        self.assertEqual(len(qs), 2)
        self.assertEqual(qs[-1]["question_id"], q["question_id"])
        self.assertEqual(qs[-1]["answer"], {"choice": 1, "text": "", "label": "전화형 양식"})
        self.assertTrue(qs[-1]["answered_at"])
        res = [p for p in self.of("tool_result") if p["tool"] == "ask_user"][0]
        self.assertEqual((res["call_id"], res["ok"], res["summary"]), (q["call_id"], True, "사용자의 답: 전화형 양식"))
        # 순서: tool_call → question → status waiting → question(답) → tool_result → status running / the order
        kinds = [e["kind"] + (":" + e["payload"].get("state", "") if e["kind"] == "status" else "") for e in self.events()
                 if e["kind"] in ("tool_call", "question", "tool_result", "status")]
        i = kinds.index("tool_call")
        self.assertEqual(kinds[i:i + 6], ["tool_call", "question", "status:waiting", "question", "tool_result", "status:running"])
        # 모델은 함수 응답으로 답을 받았다 / the model got the answer as a function response
        tool_msg = fake.top()[1]["messages"][-1]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertEqual(tool_msg["results"][0]["response"]["summary"], "사용자의 답: 전화형 양식")
        self.assertIn("질문: 보고서 양식 후보가 둘입니다", tool_msg["results"][0]["response"]["detail"])
        self.assertEqual(self.of("status")[-1]["state"], "idle")
        # 이미 답한 질문 409, 없는 질문 404 / 409 when answered, 404 when unknown
        r = await self.answer(q["question_id"], {"choice": 0})
        self.assertEqual(r.status_code, 409)
        r = await self.answer("qnope", {"choice": 0})
        self.assertEqual(r.status_code, 404)
        # 기다림은 일한 시간이 아니다(승인과 같다) / the wait is not work time
        ledger_names = [e["payload"]["tool"] for e in self.events() if e["kind"] == "tool_result"]
        self.assertEqual(ledger_names, ["ask_user"])

    async def test_own_text_and_the_400s(self):
        fake = self.script({"calls": [("ask_user", {"question": "보고서 제목은?", "options": ["주간 보고", "월간 보고"]})]},
                           {"text": "제목을 반영했습니다."})
        runner.start_turn(self.sid, "보고서 써 줘")
        q = await self.wait_question()
        self.assertEqual([o["label"] for o in q["options"]], ["주간 보고", "월간 보고"])   # 글 선택지도 받는다 / plain-string options
        for body, word in (({}, "비어"), ({"choice": 5}, "0~1"), ({"text": "   "}, "비어"), ({"text": "가" * 301}, "300자"),
                           # 수정 라운드 D13: 형이 틀린 choice 도 422 가 아니라 400 / a wrongly typed choice is 400, not 422
                           ({"choice": "abc"}, "번호"), ({"choice": 1.5}, "번호"), ({"choice": [0]}, "번호")):
            r = await self.answer(q["question_id"], body)
            self.assertEqual(r.status_code, 400, body)
            self.assertIn(word, r.json()["detail"])
        self.assertEqual(len(self.of("question")), 1)                                         # 아무것도 쓰지 않았다 / nothing written
        r = await self.answer(q["question_id"], {"text": "  12월 넷째 주 보고  "})
        self.assertEqual(r.status_code, 200, r.text)
        await self.finish()
        self.assertEqual(self.of("question")[-1]["answer"], {"choice": None, "text": "12월 넷째 주 보고", "label": "12월 넷째 주 보고"})
        detail = fake.top()[1]["messages"][-1]["results"][0]["response"]["detail"]
        self.assertIn("사용자의 답: 12월 넷째 주 보고", detail)
        self.assertIn("직접 쓴 답", detail)

    async def test_text_typed_into_the_input_answers_a_waiting_free_text_question(self):
        # 수정 라운드 D13: 직접 쓰는 답을 받는 질문이 기다리는 중이면 입력창의 글이 그 답이다(300자 넘으면 앞 300자 + 전체는 이어지는 글)
        # Fix round D13: while a free-text question waits, the typed text answers it (over 300 chars: the first 300, the whole steers on)
        fake = self.script({"calls": [ASK]}, {"text": "직접 쓰신 양식으로 정리했습니다."})
        runner.start_turn(self.sid, "보고서 양식에 맞춰 정리해 줘")
        q = await self.wait_question()
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages", {"acting_user_id": "", "text": "점검형 양식으로 해 줘"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["answered"], q["question_id"])
        await self.finish()
        self.assertEqual(self.of("question")[-1]["answer"], {"choice": None, "text": "점검형 양식으로 해 줘", "label": "점검형 양식으로 해 줘"})
        self.assertEqual(fake.top()[1]["messages"][-1]["results"][0]["response"]["summary"], "사용자의 답: 점검형 양식으로 해 줘")
        long = "가" * 320
        fake2 = self.script({"calls": [ASK]}, {"text": "긴 글을 반영했습니다."})
        runner.start_turn(self.sid, "다시")
        q2 = await self.wait_question()
        self.assertEqual(runner.start_turn(self.sid, long), {"queued": False, "answered": q2["question_id"]})
        await self.finish()
        self.assertEqual(self.questions()[q2["question_id"]]["answer"]["text"], "가" * 300)
        steer = [m for m in fake2.top()[1]["messages"] if m.get("role") == "user" and long in str(m.get("content"))]
        self.assertEqual(len(steer), 1)                                                # 전체는 이어지는 글로 / the whole goes on as a steer

    async def test_a_choice_only_question_does_not_take_typed_text_and_a_turn_allows_three_questions(self):
        self.script({"calls": [("ask_user", {"question": "보낼까요?", "options": [{"label": "예"}, {"label": "아니오"}],
                                             "allow_text": False})]}, {"text": "보내지 않았습니다."})
        runner.start_turn(self.sid, "메일 정리")
        q = await self.wait_question()
        self.assertEqual(runner.start_turn(self.sid, "예로 해"), {"queued": False, "steered": True})   # 지금처럼 / as before
        await self.answer(q["question_id"], {"choice": 1})
        await self.finish()
        # 턴당 3번까지 묻는다(D13): 넷째는 실패 결과 / three questions a turn (D13): the fourth fails
        def ask(i):
            return {"calls": [("ask_user", {"question": f"{i}번째 확인?", "options": ["예", "아니오"]})]}
        self.script(ask(1), ask(2), ask(3), ask(4), {"text": "가정을 적고 진행했습니다."})
        runner.start_turn(self.sid, "확인하며 해 줘")
        for _ in range(3):
            qq = await self.wait_question()
            await self.answer(qq["question_id"], {"choice": 0})
            await self.until(lambda: not self.waiting())
        await self.finish()
        res = [p for p in self.of("tool_result") if p["tool"] == "ask_user"][-4:]
        self.assertEqual([p["ok"] for p in res], [True, True, True, False])
        self.assertEqual(res[-1]["detail"], agentic_ask.TURN_QUESTIONS_SPENT)

    async def test_hidden_characters_are_removed_from_questions_and_answers(self):
        q = agentic_ask.parse_question({"question": "어느\u202e 쪽\x00?", "options": ["A\u200b", "B\x1b[31m"]})
        self.assertEqual((q["question"], [o["label"] for o in q["options"]]), ("어느 쪽?", ["A", "B[31m"]))
        p = agentic_ask.question_payload("q1", "c1", q)
        self.assertEqual(agentic_ask.answer_of(p, text="직접\u202e 쓴\x00 답")["text"], "직접 쓴 답")

    async def test_a_choice_only_question_refuses_text(self):
        self.script({"calls": [("ask_user", {"question": "보낼까요?", "options": [{"label": "예"}, {"label": "아니오"}],
                                             "allow_text": False})]}, {"text": "보내지 않았습니다."})
        runner.start_turn(self.sid, "메일 정리")
        q = await self.wait_question()
        self.assertFalse(q["allow_text"])
        r = await self.answer(q["question_id"], {"text": "나중에"})
        self.assertEqual((r.status_code, "선택지로만" in r.json()["detail"]), (400, True))
        r = await self.answer(q["question_id"], {"choice": 1, "text": "이번엔 보내지 마"})   # 선택 + 덧붙인 말 / a choice with a note
        self.assertEqual(r.status_code, 200)
        await self.finish()
        self.assertEqual(self.of("question")[-1]["answer"], {"choice": 1, "text": "이번엔 보내지 마", "label": "아니오"})

    async def test_stop_closes_the_question_and_its_call(self):
        self.script({"calls": [ASK]}, {"text": "부르면 안 됨"})
        runner.start_turn(self.sid, "정리해 줘")
        q = await self.wait_question()
        self.assertTrue(await runner.stop(self.sid))
        self.assertEqual(self.questions()[q["question_id"]]["closed"], "stopped")
        res = [p for p in self.of("tool_result") if p["tool"] == "ask_user"]
        self.assertEqual([(p["call_id"], p["ok"], p["summary"]) for p in res], [(q["call_id"], False, runner.STOPPED)])
        self.assertEqual(self.of("status")[-1]["state"], "stopped")
        self.assertTrue(self.of("status")[-1].get("retryable"))
        r = await self.answer(q["question_id"], {"choice": 0})
        self.assertEqual(r.status_code, 409)

    async def test_bad_arguments_and_a_second_question_in_one_round_fail_without_asking(self):
        fake = self.script({"calls": [("ask_user", {"question": "어느 쪽?", "options": [{"label": "하나뿐"}]})]},
                           {"calls": [ASK, ("ask_user", {"question": "또?", "options": OPTS})]},
                           {"text": "방문형으로 했습니다."})
        runner.start_turn(self.sid, "정리해 줘")
        q = await self.wait_question()
        res = [p for p in self.of("tool_result") if p["tool"] == "ask_user"]
        self.assertEqual((res[0]["ok"], "2~4개" in res[0]["detail"]), (False, True))   # 질문이 생기지 않은 실패 / no question made
        self.assertEqual(len(self.questions()), 1)
        await self.answer(q["question_id"], {"choice": 0})
        await self.finish()
        res = [p for p in self.of("tool_result") if p["tool"] == "ask_user"]
        self.assertEqual([(p["ok"], p["summary"]) for p in res],
                         [(False, "질문하지 못함"), (True, "사용자의 답: 방문형 양식"), (False, "질문하지 못함")])
        self.assertEqual(res[2]["detail"], agentic_ask.ONE_AT_A_TIME)
        self.assertEqual(len(self.questions()), 1)
        self.assertEqual(len(fake.top()), 3)

    async def test_a_failed_call_does_not_block_a_valid_question_in_the_same_round(self):
        # 8015 실측: 약한 모델이 선택지 하나로 부른 뒤 바로 고쳐 부른다(같은 라운드라도 고친 질문은 묻는다)
        # Seen on 8015: a weak model calls with one option, then fixes it (the fixed question is asked even in the same round)
        self.script({"calls": [("ask_user", {"question": "어느 쪽?", "options": [{"label": "하나뿐"}]}), ASK]},
                    {"text": "점검형으로 정리했습니다."})
        runner.start_turn(self.sid, "정리해 줘")
        q = await self.wait_question()
        await self.answer(q["question_id"], {"choice": 1})
        await self.finish()
        res = [(p["ok"], p["summary"]) for p in self.of("tool_result") if p["tool"] == "ask_user"]
        self.assertEqual(res, [(False, agentic_ask.ASK_FAILED), (True, "사용자의 답: 전화형 양식")])

    async def test_plan_mode_can_ask(self):
        agentic_store.set_perm_mode(self.sid, "plan")
        fake = self.script({"calls": [ASK]}, {"text": "## 계획\n1. 방문형 양식으로 정리한다"})
        runner.start_turn(self.sid, "계획")
        q = await self.wait_question()
        self.assertIn("ask_user", fake.top()[0]["tools"])
        self.assertNotIn("todo_write", fake.top()[0]["tools"])                                 # 플랜 모드엔 할 일 목록 없음 / no to-dos in plan mode
        await self.answer(q["question_id"], {"choice": 0})
        await self.finish()
        self.assertEqual(self.of("tool_result")[-1]["summary"], "사용자의 답: 방문형 양식")
        self.assertTrue(self.of("assistant")[-1].get("plan"))

    async def test_subagents_cannot_ask(self):
        fake = self.script({"calls": [("task", {"description": "조사", "prompt": "물어볼 것", "preset": "worker"})]},
                           {"calls": [ASK]}, {"text": "묻지 못했다. 양식을 정해야 한다"}, {"text": "끝"})
        await self.turn("맡겨")
        self.assertNotIn("ask_user", fake.seen[1]["tools"])
        child = [p for p in self.of("tool_result") if p["tool"] == "ask_user"][0]
        self.assertEqual((child["ok"], child["detail"]), (False, agentic_ask.SUBAGENT_ONLY_TOP))
        self.assertTrue(child["task_id"])
        self.assertEqual(self.of("question"), [])

    async def test_restart_cleanup_closes_a_waiting_question(self):
        payload = agentic_ask.question_payload("qold1", "cold1", agentic_ask.parse_question(ASK[1]))
        agentic_store.record_events(self.sid, [("user", {"text": "정리"}), ("tool_call", {"call_id": "cold1", "tool": "ask_user", "args": {}}),
                                               ("question", payload), ("status", {"state": "waiting"})], status="waiting")
        agentic_store.init_agentic()   # 다시 켜짐 / a restart
        self.assertEqual(self.questions()["qold1"]["closed"], "stopped")
        self.assertEqual(agentic_store.get_session(self.sid)["status"], "stopped")
        r = await self.answer("qold1", {"choice": 0})
        self.assertEqual(r.status_code, 409)

    async def test_feature_flags(self):
        r = await self.req("GET", "/api/agentic/settings?acting_user_id=")
        feats = r.json()["features"]
        self.assertTrue(feats["ask"] and feats["checks"] and feats["todo"])
        f2 = agents_api.features()
        self.assertTrue(f2["ask"] and f2["checks"] and f2["todo"])


class BrowserAskTests(BrowserCase):
    async def test_browser_folders_can_ask(self):
        self.browser(**{"README.md": "# 데모\n"})
        fake = BrowserModel({"calls": [ASK]}, {"text": "전화형으로 정리했습니다."})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(self.sid, "정리해 줘")
        await self.until(lambda: any(q["answer"] is None and not q["closed"] for q in latest(self.of("question")).values()))
        self.assertIn("ask_user", [t["name"] for t in fake.seen[0]["tools"]])
        q = list(latest(self.of("question")).values())[0]
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/questions/{q['question_id']}", {"acting_user_id": "", "choice": 1})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(await runner.join(self.sid, 30))
        self.assertEqual(latest(self.of("question"))[q["question_id"]]["answer"]["label"], "전화형 양식")
        self.assertEqual(self.of("assistant")[-1]["text"], "전화형으로 정리했습니다.")


class AgentChatAskTests(ChatCase):
    async def test_an_agent_chat_question_times_out_without_a_screen_and_the_turn_goes_on(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag)
        self.stack.enter_context(patch.object(runner, "AGENT_APPROVAL_IDLE_SEC", 0.3))
        self.stack.enter_context(patch.object(runner, "AGENT_APPROVAL_POLL_SEC", 0.05))
        fake = self.model({"calls": [ASK]}, {"text": "답을 받지 못해 방문형 양식을 가정하고 정리했습니다."})
        runner.start_turn(s["id"], "양식에 맞춰 정리해 줘")
        await self.finish(s["id"])
        qs = latest(self.of(s["id"], "question"))
        self.assertEqual([q["closed"] for q in qs.values()], ["timeout"])
        res = [p for p in self.of(s["id"], "tool_result") if p["tool"] == "ask_user"][0]
        self.assertEqual((res["ok"], res["summary"]), (False, agentic_ask.NO_ANSWER))
        self.assertIn("ask_user", [t["name"] for t in fake.seen[0]["tools"]])
        self.assertEqual(self.of(s["id"], "assistant")[-1]["text"], "답을 받지 못해 방문형 양식을 가정하고 정리했습니다.")
        self.assertEqual(self.of(s["id"], "status")[-1]["state"], "idle")

    async def test_an_agent_chat_question_can_be_answered(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag)
        self.model({"calls": [ASK]}, {"text": "방문형으로 정리했습니다."})
        runner.start_turn(s["id"], "정리해 줘")
        await self.until(lambda: any(q["answer"] is None and not q["closed"] for q in latest(self.of(s["id"], "question")).values()))
        q = list(latest(self.of(s["id"], "question")).values())[0]
        runner.answer_question(s["id"], q["question_id"], choice=0)
        with self.assertRaises(runner.NotPending):
            runner.answer_question(s["id"], q["question_id"], choice=1)
        await self.finish(s["id"])
        self.assertEqual(latest(self.of(s["id"], "question"))[q["question_id"]]["answer"]["label"], "방문형 양식")


if __name__ == "__main__":
    unittest.main()
