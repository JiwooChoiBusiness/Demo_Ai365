# -*- coding: utf-8 -*-
"""Agentic 6차 M: 할 일 목록 todo_write. 인자 검사(순수 함수: 상태 · 다른 이름 · 80자 자르기 · 20개 · 빈 글), 루프에서 tool_call(정리한 목록) ·
tool_result · todo 이벤트(늘 전체 목록) · 다시 쓰면 바뀜, 남은 할 일로 끝내면 한 번 되돌림(C4) · 다 끝내면 그대로, 틀린 인자는 실패 결과(todo 이벤트
없음), 서브에이전트 · 플랜 모드에는 없다, 에이전트 대화에서도 된다. 실제 LLM · 실 DB · 네트워크 없음.

Agentic phase 6 M: the todo_write to-do list. Argument checks (pure: statuses, synonyms, the 80-char cut, 20 items, empty texts);
in the loop a tool_call (the tidied list), tool_result and a todo event (always the whole list), a rewrite replacing it, one
bounce for ending with items left (C4) and none once all are done, bad arguments as a failed result (no todo event), none in
subagents or plan mode, and agent chats too. No real LLM, DB or network."""
import unittest

from agentic6_helpers import Case6
from test_agents_chat import ChatCase
from app import agentic_ask, agentic_checks as ck, agentic_runner as runner, agentic_store

ITEMS = [{"text": "템플릿 읽기", "status": "done"}, {"text": "일일보고 5개 읽기", "status": "in_progress"},
         {"text": "주간보고 쓰기", "status": "pending"}]
DONE = [{"text": x["text"], "status": "done"} for x in ITEMS]


class ParseTests(unittest.TestCase):
    def test_statuses_synonyms_cuts_and_limits(self):
        items, notes = agentic_ask.parse_todo({"items": ITEMS})
        self.assertEqual((items, notes), (ITEMS, []))
        items, notes = agentic_ask.parse_todo({"items": [{"text": "a", "status": "completed"}, {"text": "b", "status": "todo"},
                                                         {"text": "c", "status": "In Progress"}, "d"]})
        self.assertEqual([x["status"] for x in items], ["done", "pending", "in_progress", "pending"])
        long = "가" * 100
        items, notes = agentic_ask.parse_todo({"items": [{"text": long, "status": "pending"}, {"text": "  ", "status": "done"}]})
        self.assertEqual((len(items), len(items[0]["text"])), (1, 80))
        self.assertEqual(notes, ["1번째 항목은 80자로 줄였습니다", "2번째 항목은 글이 비어 빼었습니다"])   # 조용히 버리지 않는다 / never silent
        _items, notes = agentic_ask.parse_todo({"items": [{"text": "a", "status": "in_progress"}, {"text": "b", "status": "in_progress"}]})
        self.assertIn("진행 중(in_progress)이 둘 이상입니다", notes[-1])
        self.assertEqual(agentic_ask.parse_todo({"items": []}), ([], []))                  # 비우기 / clearing
        for bad, word in (({}, "items"), ({"items": "x"}, "목록"), ({"items": [{"text": "a", "status": "doing it"}]}, "status"),
                          ({"items": [{"text": str(i), "status": "pending"} for i in range(21)]}, "20개")):
            with self.assertRaises(ValueError) as cm:
                agentic_ask.parse_todo(bad)
            self.assertIn(word, str(cm.exception))
        self.assertEqual(agentic_ask.todo_summary(ITEMS), "할 일 3개 · 끝 1")
        detail = agentic_ask.todo_detail(ITEMS, [])
        self.assertIn("[x] 템플릿 읽기 (status=done)\n[>] 일일보고 5개 읽기 (status=in_progress)\n[ ] 주간보고 쓰기 (status=pending)", detail)
        self.assertIn("남은 일 2개", detail)
        self.assertIn("status 를 \"done\" 으로 바꿔", detail)

    def test_a_status_written_into_the_text_is_read_as_the_status(self):
        # 8015 실측(3.5 Flash-Lite): status 는 pending 인 채 글 끝에 '(완료)' / seen on 8015: '(완료)' appended, status left pending
        # 2B 수정 라운드 D8: 글 끝의 괄호 꼴만 상태다('[x] 표시가 든 칸 세기' · '✓ 표시 넣기' 는 할 일의 내용이다)
        # 2B fix round D8: only a bracketed mark at the end is a status ('[x] 표시가 든 칸 세기' and '✓ 표시 넣기' are the work itself)
        items, notes = agentic_ask.parse_todo({"items": [{"text": "메모 폴더의 파일 확인 (완료)", "status": "pending"},
                                                         {"text": "모든 메모 읽기 [done]", "status": "pending"},
                                                         {"text": "[x] 표시가 든 칸 세기", "status": "pending"},
                                                         {"text": "✓ 표시 넣기", "status": "pending"},
                                                         {"text": "표 붙이기 - 완료", "status": "pending"},
                                                         {"text": "검증 (진행 중)", "status": "pending"},
                                                         {"text": "완료 보고서 쓰기", "status": "pending"},
                                                         {"text": "결과 안내 (완료)", "status": "done"}]})
        self.assertEqual([(x["text"], x["status"]) for x in items],
                         [("메모 폴더의 파일 확인", "done"), ("모든 메모 읽기", "done"), ("[x] 표시가 든 칸 세기", "pending"),
                          ("✓ 표시 넣기", "pending"), ("표 붙이기 - 완료", "pending"), ("검증", "in_progress"),
                          ("완료 보고서 쓰기", "pending"), ("결과 안내", "done")])
        self.assertEqual(len(notes), 3)                                                # 바꾼 것마다 알린다 / each change is noted
        self.assertIn("글에 적는 것으로는 상태가 바뀌지 않습니다", notes[0])
        # 제어 · 방향 바꾸기 · 폭 없는 문자는 지운다(D13) / hidden characters are removed (D13)
        items, _ = agentic_ask.parse_todo({"items": [{"text": "a\x00b\u202ec\u200bd\x1be", "status": "pending"}]})
        self.assertEqual(items[0]["text"], "abcde")

    def test_question_parsing(self):
        q = agentic_ask.parse_question({"question": " 어느 쪽? ", "options": ["A", {"label": "B", "description": "설명"}],
                                        "allow_text": "false"})
        self.assertEqual(q, {"question": "어느 쪽?", "options": [{"label": "A", "description": ""}, {"label": "B", "description": "설명"}],
                             "allow_text": False})
        for bad, word in (({"options": ["a", "b"]}, "question"), ({"question": "x" * 301, "options": ["a", "b"]}, "300자"),
                          ({"question": "q", "options": ["a"]}, "2~4개"), ({"question": "q", "options": ["a"] * 5}, "같은 label"),
                          ({"question": "q", "options": ["a", "b", "c", "d", "e"]}, "2~4개"),
                          ({"question": "q", "options": ["가" * 41, "b"]}, "40자"),
                          ({"question": "q", "options": [{"label": "a", "description": "가" * 121}, "b"]}, "120자")):
            with self.assertRaises(ValueError) as cm:
                agentic_ask.parse_question(bad)
            self.assertIn(word, str(cm.exception))
        p = agentic_ask.question_payload("q1", "c1", q)
        for body, err in (({}, "비어"), ({"choice": True}, "번호"), ({"choice": "x"}, "번호"), ({"choice": -1}, "0~1")):
            with self.assertRaises(ValueError) as cm:
                agentic_ask.answer_of(p, **body)
            self.assertIn(err, str(cm.exception))
        self.assertEqual(agentic_ask.answer_of(p, choice="1"), {"choice": 1, "text": "", "label": "B"})


class TodoLoopTests(Case6):
    async def test_the_list_is_written_shown_and_replaced(self):
        fake = self.script({"calls": [("todo_write", {"items": ITEMS})]},
                           {"calls": [("todo_write", {"items": [dict(x, status="completed") for x in ITEMS]})]},
                           {"text": "템플릿과 일일보고 5개를 읽고 주간보고를 썼습니다."})
        await self.turn("주간보고 에이전트를 만들어 줘")
        todos = self.of("todo")
        self.assertEqual(todos, [{"items": ITEMS}, {"items": DONE}])
        calls = [c for c in self.of("tool_call") if c["tool"] == "todo_write"]
        self.assertEqual([c["args"]["items"] for c in calls], [ITEMS, DONE])      # 화면이 세는 정리한 목록 / the tidied list
        self.assertEqual([(c["label"], c["group"]) for c in calls], [("할 일 목록", "plan")] * 2)
        res = [p for p in self.of("tool_result") if p["tool"] == "todo_write"]
        self.assertEqual([(p["ok"], p["summary"]) for p in res], [(True, "할 일 3개 · 끝 1"), (True, "할 일 3개 · 끝 3")])
        # 순서: tool_call → tool_result → todo / the order
        kinds = [e["kind"] for e in self.events() if e["kind"] in ("tool_call", "tool_result", "todo")]
        self.assertEqual(kinds, ["tool_call", "tool_result", "todo"] * 2)
        self.assertEqual(self.of("check"), [])                                         # 다 끝냈다 / all done
        self.assertIn("todo_write", fake.top()[0]["tools"])
        self.assertIn("[ ] 주간보고 쓰기", fake.top()[1]["messages"][-1]["results"][0]["response"]["detail"])

    async def test_ending_with_items_left_bounces_once(self):
        fake = self.script({"calls": [("todo_write", {"items": ITEMS})]},
                           {"text": "다 했습니다."},
                           {"calls": [("todo_write", {"items": DONE})]},
                           {"text": "일일보고를 다 읽고 주간보고를 썼습니다."})
        await self.turn("주간보고")
        self.assertEqual([(c["name"], c["resolved"]) for c in self.of("check")], [(ck.TODO, True)])
        self.assertIn("남은 할 일 2개", self.of("check")[0]["detail"])
        fb = fake.top()[2]["messages"][-1]["content"]
        self.assertIn("일일보고 5개 읽기 · 주간보고 쓰기", fb)
        self.assertEqual(self.of("todo")[-1], {"items": DONE})
        self.assertEqual(len(fake.top()), 4)

    async def test_items_still_left_after_the_bounces_are_reported_unresolved(self):
        # 남은 할 일은 규칙 층의 확실한 것이라 2번까지 되돌린다(수정 라운드) / to-dos left are sure findings, bounced twice (fix round)
        fake = self.script({"calls": [("todo_write", {"items": ITEMS})]},
                           {"text": "다 했습니다."},
                           {"text": "거의 다 했습니다."},
                           {"text": "주간보고 쓰기는 양식이 없어 그만둡니다. 나머지는 끝냈습니다."})
        await self.turn("주간보고")
        self.assertEqual([(c["name"], c["attempt"], c["resolved"]) for c in self.of("check")],
                         [(ck.TODO, 1, True), (ck.TODO, 2, True), (ck.TODO, 3, False)])
        self.assertEqual(len(fake.top()), 4)
        # 되돌리는 글은 답 없이 진행하라고 떠밀지 않는다(D8) / the feedback never pushes on without the user's answer
        self.assertIn("사용자의 답이나 승인이 있어야 하는 일이면 지어서 진행하지 말고", fake.top()[2]["messages"][-1]["content"])

    async def test_the_last_list_carries_over_to_the_next_turn(self):
        # 수정 라운드 D8: 턴 1 에 목록(둘 남음)을 만들고 질문으로 끝냄 → 턴 2 에 '다 끝났습니다' 면 되돌린다(앞 목록을 이어 본다)
        # Fix round D8: turn 1 leaves two items and ends with a question; turn 2 saying 'all done' bounces (the list carries over)
        two = [{"text": "보고서 쓰기", "status": "pending"}, {"text": "PDF 저장", "status": "pending"}]
        self.script({"calls": [("todo_write", {"items": two})]}, {"text": "어느 양식으로 쓸까요?"})
        await self.turn("주간보고 써 줘")
        self.assertEqual(self.of("check"), [])                                         # 질문으로 끝났다 / ended with a question
        fake = self.script({"text": "말씀하신 대로 정리했습니다. 다 끝났습니다."},
                           {"calls": [("todo_write", {"items": [dict(x, status="done") for x in two]})]}, {"text": "둘 다 끝냈습니다."})
        await self.turn("A 양식으로")
        self.assertEqual([(c["name"], c["resolved"]) for c in self.of("check")], [(ck.TODO, True)])
        self.assertEqual(len(fake.top()), 3)
        # 새 주제에서 목록을 비우면 더 걸리지 않는다 / clearing the list on a new topic ends it
        self.script({"calls": [("todo_write", {"items": two})]}, {"text": "어디에 둘까요?"})
        await self.turn("또 다른 보고서")
        fake2 = self.script({"calls": [("todo_write", {"items": []})]}, {"text": "README 의 오타 하나를 확인했습니다."})
        await self.turn("그건 됐고 README 오타만 봐 줘")
        self.assertEqual(len(fake2.top()), 2)
        self.assertEqual(len([c for c in self.of("check") if c["name"] == ck.TODO]), 1)

    async def test_the_reminder_follows_piled_up_tool_calls_not_the_request(self):
        # 수정 라운드 D9: 요청 글(번호 줄)로 알리지 않는다. 쓰기 · 명령이 섞인 호출이 7번 쌓였는데 목록이 없으면 한 번
        # Fix round D9: never from the request's numbered lines; once when 7 calls with a write or command pile up without a list
        pasted = "이 메모 요약해 줘\n- 이전 일정 확정\n- 운송사 계약 변경\n- 재고 실사"
        fake = self.script({"calls": [("list_dir", {})]}, {"text": "메모 세 줄을 요약했습니다."})
        await self.turn(pasted)
        self.assertFalse(any(m.get("content") == ck.TODO_NUDGE for s in fake.top() for m in s["messages"]))
        rounds = [{"calls": [("read_file", {"path": "README.md"})]}] * 6 + [{"calls": [("write_file", {"path": "a.md", "content": "x"})]}]
        fake2 = self.script(*rounds, {"calls": [("read_file", {"path": "a.md"})]}, {"text": "`a.md` 를 썼고 다시 읽어 확인했습니다."})
        await self.turn("README 를 정리해 a.md 로 써 줘")
        nudged = [i for i, s in enumerate(fake2.top()) if s["messages"][-1].get("content") == ck.TODO_NUDGE]
        self.assertEqual(nudged, [7])                                                  # 7번째 호출 뒤 한 번 / once, after the 7th call

    async def test_bad_arguments_fail_without_a_todo_event(self):
        self.script({"calls": [("todo_write", {"items": [{"text": "a", "status": "doing it"}]})]},
                    {"calls": [("todo_write", {"items": [{"text": "a", "status": "pending"}]})]},
                    {"text": "목록을 만들었고 a 는 아직입니다. 어느 것부터 할까요?"})
        await self.turn("목록")
        res = [p for p in self.of("tool_result") if p["tool"] == "todo_write"]
        self.assertEqual([(p["ok"], p["summary"]) for p in res], [(False, "목록을 쓰지 못함"), (True, "할 일 1개 · 끝 0")])
        self.assertEqual(self.of("todo"), [{"items": [{"text": "a", "status": "pending"}]}])
        self.assertEqual(self.of("check"), [])                                         # 질문으로 끝났다 / it ends with a question

    async def test_subagents_and_plan_mode_have_no_list(self):
        fake = self.script({"calls": [("task", {"description": "조사", "prompt": "목록을 써라", "preset": "worker"})]},
                           {"calls": [("todo_write", {"items": ITEMS})]}, {"text": "목록을 쓰지 못했다"}, {"text": "끝"})
        await self.turn("맡겨")
        self.assertNotIn("todo_write", fake.seen[1]["tools"])
        child = [p for p in self.of("tool_result") if p["tool"] == "todo_write"][0]
        self.assertEqual((child["ok"], child["detail"]), (False, agentic_ask.SUBAGENT_ONLY_TOP))
        self.assertEqual(self.of("todo"), [])
        agentic_store.set_perm_mode(self.sid, "plan")
        fake2 = self.script({"text": "## 계획\n1. 읽는다"})
        await self.turn("계획")
        self.assertNotIn("todo_write", fake2.top()[0]["tools"])
        # 수정 라운드 D8: 플랜 모드에서 선언하지 않은 todo_write 를 불러도 실행하지 않는다(목록 · todo 이벤트 없음, 계획 답은 되돌리지 않는다)
        # Fix round D8: an undeclared todo_write in plan mode never runs (no list or todo event; the plan answer is not bounced)
        fake3 = self.script({"calls": [("todo_write", {"items": ITEMS})]}, {"text": "## 계획\n1. 템플릿을 읽겠습니다.\n2. 쓰겠습니다."})
        await self.turn("계획 세워")
        res = [p for p in self.of("tool_result") if p["tool"] == "todo_write"][-1]
        self.assertEqual((res["ok"], res["summary"]), (False, "플랜 모드"))
        self.assertEqual(self.of("todo"), [])
        self.assertEqual(len(fake3.top()), 2)
        self.assertEqual(self.of("check"), [])


class AgentChatTodoTests(ChatCase):
    async def test_agent_chats_keep_a_list_too(self):
        ag = self.publish({"AGENTS.md": "지시\n"})
        s = self.chat(ag)
        fake = self.model({"calls": [("todo_write", {"items": ITEMS})]}, {"calls": [("todo_write", {"items": DONE})]},
                          {"text": "보고서를 정리했습니다."})
        runner.start_turn(s["id"], "정리해 줘")
        await self.finish(s["id"])
        self.assertIn("todo_write", [t["name"] for t in fake.seen[0]["tools"]])
        self.assertEqual(self.of(s["id"], "todo"), [{"items": ITEMS}, {"items": DONE}])
        self.assertEqual(self.of(s["id"], "check"), [])


if __name__ == "__main__":
    unittest.main()
