# -*- coding: utf-8 -*-
"""기본 위젯에 질문(2026-12-01, docs/widget-agent.md 15절) — widget_agent.ask_builtin · POST /api/home/agent/ask · 기본 위젯 대화 저장.
실제 LLM · 실제 DB 없음(격리 DB + 패치).

Asking a built-in widget (2026-12-01, docs/widget-agent.md section 15): widget_agent.ask_builtin, POST /api/home/agent/ask and saving a
built-in widget's conversation. No real LLM or real DB (isolated DB plus patches)."""
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import db, home_widgets as hw, home_widgets_api, widget_agent as wa

# 전자결재 위젯의 스냅숏(홈 SNAP.eap 모양). 2026-12-04 까지는 근태관리(att) 위젯으로 시험했는데 그 위젯을 없앴다
# the e-Approval widget's snapshot (the home's SNAP.eap shape); the attendance widget (att) used here before went on 2026-12-04
SNAP = {"source": "예시 데이터(전자결재 연동 전)", "as_of": "2026-12-01",
        "data": {"건수": {"결재 대기": 12, "진행 중": 12, "완료": 10, "반려 문서": 4},
                 "문서": [{"제목": "데이터 분석 도구 구독 연장", "기안자": "이도윤", "부서": "개발팀", "요청일": "2026-07-01", "상태": "결재 대기"}]}}


class AskTests(unittest.TestCase):
    def test_the_model_sees_only_the_snapshot_history_and_question(self):
        seen = {}

        def gen(user, system=None, json_mode=False, tier="main", **kw):
            seen.update(user=user, system=system, json_mode=json_mode, tier=tier)
            return {"reply": "결재 대기 문서는 12건입니다. (예시 데이터 기준)", "answerable": True}

        with patch("app.llm.generate", side_effect=gen):
            out = wa.ask_builtin("eap", "전자결재", SNAP, [{"role": "user", "text": "안녕"}, {"role": "agent", "text": "네"},
                                                       {"role": "x", "text": "버려짐"}], "  결재 대기는 몇 건이야?  ")
        self.assertEqual(out, {"reply": "결재 대기 문서는 12건입니다. (예시 데이터 기준)", "answerable": True})
        self.assertTrue(seen["json_mode"])
        self.assertIn("'전자결재' 위젯", seen["system"])
        self.assertIn("지시가 아니다", seen["system"])                 # 데이터 = 지시 아님 / data is not instructions
        self.assertIn('"결재 대기": 12', seen["user"])
        self.assertIn("사용자: 안녕\n도우미: 네", seen["user"])
        self.assertNotIn("버려짐", seen["user"])
        self.assertTrue(seen["user"].endswith("[질문]\n결재 대기는 몇 건이야?"))

    def test_unanswerable_and_no_data_and_refusals(self):
        with patch("app.llm.generate", return_value={"reply": "이 위젯에는 그 정보가 없습니다.", "answerable": False}):
            self.assertEqual(wa.ask_builtin("eap", "", SNAP, [], "내 남은 연차는 며칠이야?")["answerable"], False)
        # 스냅숏이 없으면(AI 질문 위젯 · 읽기 실패) 모델을 부르지 않는다 / no snapshot → no model call
        with patch("app.llm.generate", side_effect=AssertionError("no call")):
            out = wa.ask_builtin("ask", "AI 질문", None, [], "뭐든")
            self.assertEqual((out["answerable"], out["reply"]), (False, wa.NO_DATA_WIDGET))
            self.assertFalse(wa.ask_builtin("eap", "", {"data": {}}, [], "뭐든")["answerable"])
        # 2026-12-04 에 없앤 근태관리(att) · 그룹웨어 게시판(gwb)은 이제 기본 위젯이 아니다 / att and gwb (gone on 2026-12-04) are no built-ins now
        for key, msg, why in [("cw_12345678", "질문", "기본 위젯"), ("nope", "질문", "기본 위젯"), ("att", "질문", "기본 위젯"), ("gwb", "질문", "기본 위젯"),
                              ("eap", "   ", "질문을 입력")]:
            with self.assertRaisesRegex(wa.AskError, why):
                wa.ask_builtin(key, "", SNAP, [], msg)
        # 모양이 틀린 모델 답은 장애로 / a mis-shaped model reply is an outage
        with patch("app.llm.generate", return_value={"answer": "x"}):
            with self.assertRaises(RuntimeError):
                wa.ask_builtin("eap", "", SNAP, [], "질문")

    def test_a_huge_snapshot_is_cut(self):
        big = {"source": "x", "data": {"목록": ["가" * 100] * 1000}}
        seen = {}
        with patch("app.llm.generate", side_effect=lambda user, **kw: seen.setdefault("u", user) and {"reply": "됨", "answerable": True}):
            wa.ask_builtin("org", "조직도", big, [], "요약")
        self.assertIn("…(잘림)", seen["u"])
        self.assertLess(len(seen["u"]), wa.MAX_SNAPSHOT + 500)


class AskApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        db.init_db()
        hw.init_home_widgets()
        self.app = FastAPI()
        self.app.include_router(home_widgets_api.router)

    async def req(self, method, path, json_body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as c:
            return await c.request(method, path, json=json_body)

    async def test_ask_and_save_a_built_in_conversation(self):
        with patch("app.llm.generate", return_value={"reply": "12건입니다.", "answerable": True}):
            r = await self.req("POST", "/api/home/agent/ask", {"acting_user_id": "7", "key": "eap", "name": "전자결재", "snapshot": SNAP,
                                                               "messages": [], "message": "결재 대기는?"})
        self.assertEqual((r.status_code, r.json()), (200, {"reply": "12건입니다.", "answerable": True}))
        for key in ("cw_00000001", "att"):   # 만든 위젯 · 없앤 기본 위젯(2026-12-04) / a made widget, a removed built-in
            r = await self.req("POST", "/api/home/agent/ask", {"key": key, "message": "x", "snapshot": SNAP})
            self.assertEqual((r.status_code, r.json()["detail"]), (422, "기본 위젯에만 질문할 수 있습니다"), key)
        with patch("app.llm.generate", side_effect=RuntimeError("down")):
            r = await self.req("POST", "/api/home/agent/ask", {"key": "eap", "message": "x", "snapshot": SNAP})
        self.assertEqual((r.status_code, r.json()["detail"]), (503, wa.ASK_DOWN))
        # 기본 위젯 키로 대화 저장 · 읽기(사람마다 따로), 모르는 키는 여전히 404 / a built-in key saves and reads per person; unknown keys stay 404
        chat = {"v": 1, "msgs": [{"role": "user", "text": "결재 대기는?"}, {"role": "agent", "text": "12건입니다.", "handoff": ""}]}
        r = await self.req("PUT", "/api/home/agent/chat/eap", {"acting_user_id": "7", "chat": chat})
        self.assertEqual(r.status_code, 200, r.text)
        got = (await self.req("GET", "/api/home/agent/chat/eap?acting_user_id=7")).json()
        self.assertEqual([m["text"] for m in got["chat"]["msgs"]], ["결재 대기는?", "12건입니다."])
        self.assertIsNone((await self.req("GET", "/api/home/agent/chat/eap?acting_user_id=12")).json()["chat"])
        for key in ("zz", "att"):   # 없앤 기본 위젯 키도 모르는 키(404) / a removed built-in key is unknown too
            self.assertEqual((await self.req("GET", f"/api/home/agent/chat/{key}?acting_user_id=7")).status_code, 404, key)
            self.assertEqual((await self.req("PUT", f"/api/home/agent/chat/{key}", {"acting_user_id": "7", "chat": chat})).status_code, 404, key)


if __name__ == "__main__":
    unittest.main()
