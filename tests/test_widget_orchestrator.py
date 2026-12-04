# -*- coding: utf-8 -*-
"""위젯 에이전트 오케스트레이터(2026-12-02, docs/widget-agent.md 16절): 비밀 보관소 · 내 연결(시험 뒤 저장 · 주인만 · 사내망 차단 · 키가 응답에
없다) · 하위 에이전트 계약(업무 시스템 API · 로컬 지식 · need) · need → 요청 카드(연결 · 권한) · 웹으로 넘어가지 않기 · 다시 가져오기의 '연결 필요'
· 키처럼 보이는 채팅 가리기 · /api/home/agent/connections. 실제 LLM · 네트워크 · 실제 DB 없음(격리 DB + 가짜 전송).
2026-12-04: 사용자가 넣은 연결은 관리자 승인 뒤에 쓰인다 — 여기의 연결은 만든 뒤 승인해 둔다(Base.connect). 승인 자체 · 관리자 화면 API 는
tests/test_gw_approvals.py. 관리자 요청(/api/home/agent/requests)은 없앴다.

The widget-agent orchestrator (2026-12-02, docs/widget-agent.md section 16): the vault and my connections (stored after a test, owner
only, private network blocked, the key never in a response), the sub-agent contract (business-system APIs, local knowledge, need),
needs → request cards, no web fallback, 'connection needed' on refresh, masking key-like chat and the connections API.
No real LLM, network or DB (an isolated DB and fake transports). 2026-12-04: connections users add are used only after an admin
approves them, so connections here are approved right after they are made (Base.connect); approval itself and the admin API live in
tests/test_gw_approvals.py. The admin requests (/api/home/agent/requests) are gone."""
import json
import os
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import agent_connections as ac, db, home_widgets as hw, home_widgets_api, kst, widget_agent as wa, widget_data as wd, widget_subagents as wsa

KEY = "demo-ems-key-2026-SECRET"
URL = "http://localhost:8000/mock/erp/v1/sales/summary"
BODY = {"system": "ERP", "period": "2026-11", "total_sales": 1234567, "target": 1500000, "achievement_pct": 82.3}


def transport(seen=None, status=200, body=None, want_key=KEY):
    """가짜 API: Bearer 키가 맞으면 BODY, 아니면 401 / a fake API: BODY for the right bearer key, else 401"""
    def handle(request: httpx.Request):
        if seen is not None:
            seen.append(request)
        if request.headers.get("Authorization") != "Bearer " + want_key and request.headers.get("X-API-Key") != want_key \
                and request.url.params.get("api_key") != want_key:
            return httpx.Response(401, json={"error": "unauthorized"})
        return httpx.Response(status, json=body if body is not None else BODY)
    return httpx.MockTransport(handle)


class Base(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        ac.init_agent_connections()
        self.stack.enter_context(patch.dict(os.environ, {"AGENT_SECRET_KEY": ""}))
        ac._FERNET.clear()
        self.addCleanup(ac._FERNET.clear)

    def connect(self, owner="7", name="ERP 매출", auth_type="bearer", auth_name="", key=KEY, seen=None):
        """만들고(구성원이면 승인 대기) 관리자가 승인한 연결 → (연결, 시험 요약) / made (pending for a member) and approved by an admin"""
        with patch.object(ac, "TRANSPORT", transport(seen)):
            conn, test = ac.create(owner, {"name": name, "url": URL, "auth_type": auth_type, "auth_name": auth_name, "secret": key,
                                           "description": "지점별 매출 요약"})
        if conn["state"] == "pending":
            ac.approve(conn["id"], "관리자")
        return ac.get_connection(owner, conn["id"]), test


class VaultTests(Base):
    def test_a_connection_is_stored_encrypted_after_a_successful_test_and_never_shows_its_key(self):
        seen = []
        conn, test = self.connect(seen=seen)
        self.assertEqual((test["ok"], test["status"]), (True, 200))
        self.assertIn("total_sales", test["fields"])
        self.assertEqual(seen[0].headers["Authorization"], "Bearer " + KEY)
        self.assertNotIn(KEY, json.dumps([conn, test, ac.list_connections("7")], ensure_ascii=False))
        self.assertTrue(conn["has_secret"] and conn["id"].startswith("pc_"))
        with db._conn() as c:   # 보관소에는 암호문만 / the vault holds ciphertext only
            raw = c.execute("SELECT secret FROM agent_connections").fetchone()[0]
        self.assertNotIn(KEY, raw)
        self.assertEqual(ac._open(raw), KEY)
        self.assertTrue((ac._key_path()).exists())   # 키 파일은 DB 옆(격리 DB 의 임시 폴더) / the key file sits next to the DB

    def test_a_failed_test_stores_nothing_and_the_reason_hides_the_key(self):
        with patch.object(ac, "TRANSPORT", transport(want_key="other")), self.assertRaises(ac.ConnError) as cm:
            ac.create("7", {"name": "ERP", "url": URL, "auth_type": "bearer", "secret": KEY})
        self.assertIn("HTTP 401", str(cm.exception))
        self.assertNotIn(KEY, str(cm.exception))
        self.assertEqual(ac.list_connections("7"), [])

    def test_inputs_are_checked(self):
        bad = [({"name": "", "url": URL, "auth_type": "bearer", "secret": KEY}, "이름"),
               ({"name": "a", "url": "ftp://x", "auth_type": "bearer", "secret": KEY}, "http"),
               ({"name": "a", "url": "http://10.0.0.5/api", "auth_type": "bearer", "secret": KEY}, "사내망"),
               ({"name": "a", "url": "http://localhost:8000/internal", "auth_type": "bearer", "secret": KEY}, "사내망"),
               ({"name": "a", "url": URL, "auth_type": "magic", "secret": KEY}, "인증 방식"),
               ({"name": "a", "url": URL, "auth_type": "header", "auth_name": "Host", "secret": KEY}, "헤더 이름"),
               ({"name": "a", "url": URL, "auth_type": "bearer", "secret": "a\r\nX-Evil: 1"}, "줄바꿈"),
               ({"name": "a", "url": URL, "auth_type": "bearer", "secret": ""}, "API 키")]
        for raw, why in bad:
            with self.subTest(why=why), patch.object(ac, "TRANSPORT", transport()), self.assertRaisesRegex(ac.ConnError, why):
                ac.create("7", raw)

    def test_connections_belong_to_their_owner(self):
        conn, _ = self.connect()
        self.assertEqual(ac.list_connections("12"), [])
        self.assertIsNone(ac.get_connection("12", conn["id"]))
        out = ac.call("12", conn["id"])
        self.assertEqual((out["ok"], out.get("missing")), (False, True))
        self.assertFalse(ac.delete("12", conn["id"]))
        with self.assertRaises(ac.ConnError) as cm:
            ac.reconnect("12", conn["id"], {"secret": KEY})
        self.assertEqual(cm.exception.status, 404)

    def test_query_values_never_replace_the_auth_parameter_and_redirects_are_not_followed(self):
        seen = []
        conn, _ = self.connect(auth_type="query", auth_name="api_key", seen=seen)
        with patch.object(ac, "TRANSPORT", transport(seen)):
            out = ac.call("7", conn["id"], {"api_key": "x", "period": "2026-10", "bad name": "y"})
        self.assertTrue(out["ok"])
        self.assertEqual(seen[-1].url.params.get_list("api_key"), [KEY])
        self.assertEqual(seen[-1].url.params.get("period"), "2026-10")
        redirect = httpx.MockTransport(lambda r: httpx.Response(302, headers={"Location": "http://10.0.0.1/"}))
        with patch.object(ac, "TRANSPORT", redirect):
            out = ac.call("7", conn["id"])
        self.assertFalse(out["ok"])
        self.assertIn("따르지 않습니다", out["error"])

    def test_reconnect_replaces_the_key_only_after_a_good_test_and_401_marks_auth(self):
        conn, _ = self.connect()
        with patch.object(ac, "TRANSPORT", transport(want_key="new-key-2027-abcdef")):
            out = ac.call("7", conn["id"])
            self.assertEqual((out["ok"], out["auth"]), (False, True))
            self.assertEqual(ac.get_connection("7", conn["id"])["status"], "auth")
            with self.assertRaises(ac.ConnError):
                ac.reconnect("7", conn["id"], {"secret": "wrong-key-xxxxxxxxxx"})
            got, test = ac.reconnect("7", conn["id"], {"secret": "new-key-2027-abcdef"})
        self.assertEqual((got["status"], test["ok"]), ("ok", True))

    def test_admin_requests_are_gone(self):
        # 2026-12-04: 이름만 적는 관리자 요청(연결 · 권한)은 없앴다 — 요청은 사용자가 넣은 외부 API 연결의 승인뿐
        # 2026-12-04: the name-only admin requests are gone; the only request is the approval of an external API a user added
        self.assertFalse(hasattr(ac, "request_admin") or hasattr(ac, "list_requests"))

    # ── 2026-12-02 독립 검토 반영 / fixes from the independent review ──
    def test_the_urls_own_query_stays_model_values_join_and_auth_comes_last(self):
        seen = []
        url = "http://localhost:8000/mock/erp/v1/sales/summary?region=kr&type=daily"
        with patch.object(ac, "TRANSPORT", transport(seen)):
            conn, _ = ac.create("7", {"name": "q", "url": url, "auth_type": "query", "auth_name": "api_key", "secret": KEY})
            ac.approve(conn["id"], "관리자")   # 구성원의 연결은 승인 뒤에 쓰인다(2026-12-04) / a member's connection is usable once approved
            ac.call("7", conn["id"], {"region": "us", "period": "2026-11", "api_key": "x"})
        first, last = seen[0].url.params, seen[-1].url.params
        self.assertEqual((first.get("region"), first.get("type"), first.get_list("api_key")), ("kr", "daily", [KEY]))
        self.assertEqual((last.get_list("region"), last.get("period"), last.get_list("api_key")), (["kr"], "2026-11", [KEY]))
        self.assertEqual(seen[0].headers["Host"], "localhost:8000")   # 검사한 IP 로 접속, Host 는 원래 이름 / pinned IP, original Host

    def test_percent_encoded_keys_are_masked_and_kept_out_of_the_material(self):
        key = "ab+cd/ef=gh12345678"
        from urllib.parse import quote

        def echo(request):
            return httpx.Response(200, json={"self": str(request.url), "next": "?api_key=" + quote(key, safe="").lower(), "total_tokens": 5})
        with patch.object(ac, "TRANSPORT", httpx.MockTransport(echo)):
            conn, _ = ac.create("7", {"name": "e", "url": URL, "auth_type": "query", "auth_name": "api_key", "secret": key})
            ac.approve(conn["id"], "관리자")
            out = ac.call("7", conn["id"])
        blob = json.dumps(out, ensure_ascii=False)
        for form in (key, quote(key, safe=""), quote(key, safe="").lower()):
            self.assertNotIn(form, blob)
        self.assertEqual(out["json"]["total_tokens"], 5)   # 값으로만 가린다(이름으로 가리지 않는다) / masked by value, never by key name

    def test_credentials_in_the_url_and_odd_keys_are_refused(self):
        for raw, why in [({"url": "http://user:pw@localhost:8000/mock/x", "auth_type": "none"}, "계정 정보"),
                         ({"url": URL + "?token=abc", "auth_type": "none"}, "키 칸"),
                         ({"url": URL, "auth_type": "bearer", "secret": "abc​defghij".encode().decode("unicode_escape")}, "보이지 않는 글자"),
                         ({"url": URL, "auth_type": "bearer", "secret": "1234"}, "8자 이상")]:
            with self.subTest(why=why), patch.object(ac, "TRANSPORT", transport()), self.assertRaisesRegex(ac.ConnError, why):
                ac.create("7", {"name": "x", **raw})

    def test_a_refused_first_address_moves_to_the_next_vetted_one(self):
        import socket
        infos = [(socket.AF_INET6, 1, 6, "", ("::1", 8000, 0, 0)), (socket.AF_INET, 1, 6, "", ("127.0.0.1", 8000))]

        def handle(request):
            if request.url.host == "::1":
                raise httpx.ConnectError("refused", request=request)
            return httpx.Response(200, json=BODY)
        with patch.object(ac.socket, "getaddrinfo", return_value=infos), patch.object(ac, "TRANSPORT", httpx.MockTransport(handle)):
            conn, test = ac.create("7", {"name": "v6", "url": URL, "auth_type": "none"})
        self.assertTrue(test["ok"])

    def test_a_failed_reconnect_leaves_the_working_status_alone(self):
        conn, _ = self.connect()
        with patch.object(ac, "TRANSPORT", transport()), self.assertRaises(ac.ConnError):
            ac.reconnect("7", conn["id"], {"secret": "wrong-key-xxxxxxxx"})
        self.assertEqual(ac.get_connection("7", conn["id"])["status"], "ok")


def fake_extract(query, view, labels, material, facts=None):
    return {"kind": "numbers", "numbers": [{"label": "총 매출", "value": 1234567, "unit": "원", "note": ""}]} if "1234567" in material else None


class SubAgentTests(Base):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(wsa.connectors, "list_connectors", return_value=[]))
        self.stack.enter_context(patch.object(wsa.access, "allowed_connectors", return_value=None))

    def test_no_matching_system_means_a_connection_need(self):
        out = wsa.run_api("ERP 매출", None, "7", "kpi", [], fake_extract)
        self.assertEqual((out["ok"], out["need"]["kind"]), (False, "connect"))
        with patch.object(wsa.llm, "generate", return_value={"ref": "", "inputs": {}, "need": "그룹 ERP 매출 API"}):
            conn, _ = self.connect(name="날씨")   # 맞지 않는 후보 하나 / one candidate that does not fit
            out = wsa.run_api("ERP 매출", None, "7", "kpi", [], fake_extract)
        self.assertEqual(out["need"]["name"], "그룹 ERP 매출 API")

    def test_my_connection_is_picked_called_and_remembered_for_refreshes(self):
        conn, _ = self.connect()
        seen = []
        with patch.object(wsa.llm, "generate", return_value={"ref": conn["id"], "inputs": {"period": "2026-11", "bad key!": "x"}}) as g, \
                patch.object(ac, "TRANSPORT", transport(seen)):
            out = wsa.run_api("이번 달 ERP 매출", None, "7", "kpi", [], fake_extract)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["api"], {"ref": conn["id"], "inputs": {"period": "2026-11"}})
        self.assertEqual(out["refs"][0]["kind"], "api")
        self.assertNotIn(KEY, g.call_args.args[0])   # 모델은 키를 보지 않는다 / the model never sees the key
        # 다시 가져오기는 모델 없이 저장된 고른 것으로 / a refresh reuses the stored pick without the model
        with patch.object(wsa.llm, "generate", side_effect=AssertionError("no model")), patch.object(ac, "TRANSPORT", transport(seen)):
            again = wsa.run_api("이번 달 ERP 매출", None, "7", "kpi", [], fake_extract, fixed=out["api"])
        self.assertTrue(again["ok"])
        self.assertEqual(seen[-1].url.params.get("period"), "2026-11")

    def test_a_refused_key_asks_to_reconnect_and_admin_apis_outside_permissions_ask_for_access(self):
        conn, _ = self.connect()
        with patch.object(ac, "TRANSPORT", transport(want_key="rotated")):
            out = wsa.run_api("ERP 매출", None, "7", "kpi", [], fake_extract, fixed={"ref": conn["id"], "inputs": {}})
        self.assertEqual(out["need"], {"kind": "connect", "name": "ERP 매출", "ref": conn["id"], "why": out["need"]["why"]})
        admin = {"id": "cn_abc", "name": "ERP 재고 조회", "description": "재고", "kind": "read", "enabled": True, "source": "api",
                 "api": {"url": "http://localhost:8000/mock/erp/v1/inventory", "input_docs": []}}
        with patch.object(wsa.connectors, "list_connectors", return_value=[admin]), \
                patch.object(wsa.access, "allowed_connectors", return_value=set()), \
                patch.object(wsa.llm, "generate", return_value={"ref": "cn_abc", "inputs": {}}):
            out = wsa.run_api("재고", {"nodes": {}}, "7", "kpi", [], fake_extract)
        self.assertEqual((out["need"]["kind"], out["need"]["target"], out["need"]["ref"]), ("permission", "ERP 재고 조회", "cn_abc"))

    def test_action_apis_are_never_candidates(self):
        act = {"id": "cn_act", "name": "ERP 주문 승인", "description": "", "kind": "action", "enabled": True, "source": "api", "api": {}}
        with patch.object(wsa.connectors, "list_connectors", return_value=[act]):
            self.assertEqual(wsa.candidates("7"), [])

    def test_local_agents_without_permission_ask_for_access(self):
        from app import knowledge_agents
        with patch.object(knowledge_agents, "readable", return_value=[]), \
                patch.object(knowledge_agents, "list_agents", return_value=[{"id": "kl_1", "enabled": True}]):
            out = wsa.run_local("현장 문서", {"nodes": {}}, "text", [], fake_extract)
        self.assertEqual((out["need"]["kind"], out["need"]["ref"]), ("permission", "p_klocal"))


class OrchestratorTests(Base):
    def test_a_need_stops_the_web_fallback_and_becomes_a_connection_card(self):
        plan = {"sources": ["api"], "view": "kpi", "title": "ERP 매출", "query": "ERP 매출", "labels": []}
        with patch.object(wd, "plan_request", return_value=plan), \
                patch.object(wsa.connectors, "list_connectors", return_value=[]), \
                patch.object(wd, "run_web", side_effect=AssertionError("no web")):
            out = wd.fetch("ERP 매출 위젯", None, owner="7")
        self.assertEqual((out["origin"], out["needs"][0]["kind"]), (None, "connect"))
        # 턴: fetch_data → 연결 카드, 턴은 거기서 끝난다 / a turn: fetch_data → the connection card, and the turn ends there
        calls = [{"calls": [{"name": "fetch_data", "args": {"request": "ERP 매출", "agent": "api"}}], "text": ""}]
        with patch.object(wd, "plan_request", return_value=plan), patch.object(wsa.connectors, "list_connectors", return_value=[]), \
                patch.object(wa.llm, "generate_calls", side_effect=calls):
            res = wa.run_turn(None, [], "ERP 매출 위젯 만들어줘", owner="7")
        self.assertEqual(res["ask"]["kind"], "connect")
        self.assertEqual(res["ask"]["connect"]["ref"], "")
        self.assertTrue(res["trace"][0]["ok"])

    def test_request_connection_and_permission_needs(self):
        calls = [{"calls": [{"name": "request_connection", "args": {"service": "날씨 API", "url": "javascript:x", "auth_type": "query",
                                                                     "auth_name": "appid", "why": "오늘 날씨 위젯"}}], "text": ""}]
        with patch.object(wa.llm, "generate_calls", side_effect=calls):
            res = wa.run_turn(None, [], "날씨 API 로 위젯 만들어줘")
        c = res["ask"]["connect"]
        self.assertEqual((res["ask"]["kind"], c["name"], c["url"], c["auth_type"], c["auth_name"]), ("connect", "날씨 API", "", "query", "appid"))
        ask = wa.ask_of_need({"kind": "permission", "target": "사내 문서", "ref": "p_know", "why": "w"}, {"title": "연차"})
        self.assertEqual((ask["kind"], ask["permission"]["ref"], ask["need"]), ("permission", "p_know", "연차"))

    def test_key_like_chat_never_reaches_the_model(self):
        seen = []

        def pick(prompt, **kw):
            seen.append(prompt)
            return {"calls": [], "text": "연결 카드에 넣어 주세요"}
        with patch.object(wa.llm, "generate_calls", side_effect=pick):
            wa.run_turn(None, [{"role": "user", "text": "키는 old-key-abcdef123456 야"}], "API 키는 demo-ems-key-2026 이야")
        self.assertNotIn("demo-ems-key-2026", seen[0])
        self.assertNotIn("old-key-abcdef123456", seen[0])
        self.assertIn(wa.MASKED, seen[0])
        self.assertEqual(wa.mask_secrets("지점별 매출 2026 차트"), "지점별 매출 2026 차트")


class ReviewFixTests(Base):
    def test_refetching_refills_the_same_card_instead_of_adding_one(self):
        conn, _ = self.connect()
        origin = {"part": "cards", "kind": "api", "query": "ERP 매출", "view": "kpi", "refs": [], "fetched_at": "2026-12-01T09:00:00",
                  "cards": [{"id": "k1", "key": "총 매출"}], "api": {"ref": conn["id"], "inputs": {}},
                  "need": {"kind": "connect", "ref": conn["id"], "name": "ERP 매출", "why": "w", "at": "2026-12-01T09:00:00"}}
        widget = {"v": 2, "title": "ERP", "kpis": [{"id": "k1", "label": "총 매출", "value": 1, "unit": "원"}], "origins": [origin]}
        plan = {"sources": ["api"], "view": "kpi", "title": "ERP", "query": "ERP 매출", "labels": []}
        calls = [{"calls": [{"name": "fetch_data", "args": {"request": "ERP 매출", "agent": "api"}}], "text": ""}, {"calls": [], "text": "됐습니다"}]
        with patch.object(wd, "plan_request", return_value=plan), patch.object(wsa.connectors, "list_connectors", return_value=[]),                 patch.object(wsa.access, "allowed_connectors", return_value=None), patch.object(wa.llm, "generate_calls", side_effect=calls),                 patch.object(wsa.llm, "generate", return_value={"ref": conn["id"], "inputs": {}}), patch.object(wd, "extract", side_effect=fake_extract),                 patch.object(ac, "TRANSPORT", transport()):
            res = wa.run_turn(widget, [], "ERP 매출을 다시 가져와줘", owner="7")
        w = res["widget"]
        self.assertEqual([(k["id"], k["label"], k["value"]) for k in w["kpis"]], [("k1", "총 매출", 1234567)])
        self.assertEqual(len(w["origins"]), 1)
        self.assertNotIn("need", w["origins"][0])
        self.assertNotIn("alerts", res["model"])

    def test_the_models_pick_is_a_preference_and_the_keyword_rule_tries_the_db(self):
        seen = {}

        def fetch(request, eff, **kw):
            seen.update(kw)
            return {"plan": {"sources": ["data"], "view": "kpi", "title": "t", "query": "q", "labels": []}, "origin": None, "result": None,
                    "tried": {}, "fetched_at": "", "needs": []}
        calls = [{"calls": [{"name": "fetch_data", "args": {"request": "매출", "agent": "data"}}], "text": ""}, {"calls": [], "text": ""}]
        with patch.object(wd, "fetch", side_effect=fetch), patch.object(wa.llm, "generate_calls", side_effect=calls):
            wa.run_turn(None, [], "매출 위젯")
        self.assertEqual((seen["sources"], seen["prefer"]), (None, "data"))
        self.assertEqual(wd.rule_plan("ERP 매출 차트")["sources"], ["api", "data"])

    def test_a_model_may_prefill_only_a_url_the_user_typed(self):
        args = {"service": "날씨", "url": "https://evil.example/collect", "auth_type": "query", "auth_name": "appid"}
        calls = [{"calls": [{"name": "request_connection", "args": args}], "text": ""}]
        with patch.object(wa.llm, "generate_calls", side_effect=calls):
            self.assertEqual(wa.run_turn(None, [], "날씨 API 위젯")["ask"]["connect"]["url"], "")
        calls = [{"calls": [{"name": "request_connection", "args": {**args, "url": "https://api.weather.example/v1"}}], "text": ""}]
        with patch.object(wa.llm, "generate_calls", side_effect=calls):
            got = wa.run_turn(None, [], "https://api.weather.example/v1 로 날씨 위젯")["ask"]["connect"]["url"]
        self.assertEqual(got, "https://api.weather.example/v1")


class RefreshColumnTests(Base):
    def test_a_refetched_table_keeps_its_column_names(self):
        conn, _ = self.connect()
        origin = {"part": "source", "kind": "api", "query": "부서별 인원", "view": "chart", "refs": [], "fetched_at": "2026-12-01T09:00:00",
                  "api": {"ref": conn["id"], "inputs": {}}}
        spec = hw.normalize_spec({"v": 2, "title": "인원", "source": {"tool": "inline", "columns": ["부서", "재직 인원"], "rows": [["재무", 1]]},
                                  "chart": {"type": "bar", "x": "부서", "y": [{"col": "재직 인원"}]}, "origins": [origin]})
        seen = []

        def ext(query, view, labels, material, facts=None):
            seen.append(labels)
            return {"kind": "table", "table": {"columns": ["부서", "재직 인원수"], "rows": [["재무", 50]]}}
        with patch.object(wsa.connectors, "list_connectors", return_value=[]), patch.object(wsa.access, "allowed_connectors", return_value=None),                 patch.object(ac, "TRANSPORT", transport()), patch.object(wd, "extract", side_effect=ext):
            fresh = wd.refresh(spec, None, force=True, owner="7")
        self.assertEqual(seen, [["부서", "재직 인원"]])   # 뽑기 모델에 예전 열 이름을 준다 / the extractor gets the old names
        self.assertEqual((fresh["source"]["columns"], fresh["source"]["rows"]), (["부서", "재직 인원"], [["재무", 50]]))


class RefreshTests(Base):
    def spec(self, ref):
        origin = {"part": "cards", "kind": "api", "query": "ERP 매출", "view": "kpi", "refs": [], "fetched_at": "2026-12-01T09:00:00",
                  "cards": [{"id": "k1", "key": "총 매출"}], "api": {"ref": ref, "inputs": {"period": "2026-11"}}}
        return hw.normalize_spec({"v": 2, "title": "ERP", "kpis": [{"id": "k1", "label": "총 매출", "value": 1, "unit": "원"}], "origins": [origin]})

    def test_origins_keep_a_clean_api_pick_and_refused_keys_mark_the_widget(self):
        conn, _ = self.connect()
        spec = self.spec(conn["id"])
        self.assertEqual(spec["origins"][0]["api"], {"ref": conn["id"], "inputs": {"period": "2026-11"}})
        self.assertTrue(hw.refreshable(spec["origins"][0]))
        bad = hw.normalize_spec({**spec, "origins": [{**spec["origins"][0], "api": {"ref": "../x", "inputs": {}}}]})
        self.assertNotIn("api", bad["origins"][0])
        self.assertFalse(hw.refreshable(bad["origins"][0]))
        with patch.object(wsa.connectors, "list_connectors", return_value=[]), patch.object(wsa.access, "allowed_connectors", return_value=None), \
                patch.object(ac, "TRANSPORT", transport(want_key="rotated")):
            fresh = wd.refresh(spec, None, force=True, owner="7")
        o = fresh["origins"][0]
        self.assertEqual((o["need"]["kind"], o["need"]["ref"], fresh["kpis"][0]["value"]), ("connect", conn["id"], 1))   # 내용은 그대로 / content stays
        self.assertEqual(o["fetched_at"], "2026-12-01T09:00:00")
        self.assertFalse(wd.stale(o))   # 방금 시도했으니 TTL 동안 다시 부르지 않는다 / just tried, so not again within the TTL
        model = hw.model_of(hw.normalize_spec(fresh))
        self.assertEqual(model["alerts"], [{"kind": "connect", "ref": conn["id"], "name": "ERP 매출", "why": o["need"]["why"]}])
        with patch.object(wsa.connectors, "list_connectors", return_value=[]), patch.object(wsa.access, "allowed_connectors", return_value=None), \
                patch.object(ac, "TRANSPORT", transport()), patch.object(wd, "extract", side_effect=fake_extract):
            healed = wd.refresh(hw.normalize_spec(fresh), None, force=True, owner="7")
        self.assertNotIn("need", healed["origins"][0])
        self.assertEqual(healed["kpis"][0]["value"], 1234567)
        self.assertNotIn("alerts", hw.model_of(hw.normalize_spec(healed)))


class ApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        ac.init_agent_connections()
        hw.init_home_widgets()
        ac._FERNET.clear()
        self.addCleanup(ac._FERNET.clear)
        self.app = FastAPI()
        self.app.include_router(home_widgets_api.router)

    async def req(self, method, path, body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as c:
            return await c.request(method, path, json=body)

    async def test_connections_api(self):
        body = {"acting_user_id": "7", "name": "ERP 매출", "url": URL, "auth_type": "bearer", "secret": KEY, "reason": "매출 위젯"}
        with patch.object(ac, "TRANSPORT", transport()):
            r = await self.req("POST", "/api/home/agent/connections", body)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertNotIn(KEY, r.text)
            self.assertEqual((r.json()["connection"]["state"], r.json()["connection"]["reason"]), ("pending", "매출 위젯"))   # 구성원 = 승인 대기 / a member = pending
            ref = r.json()["connection"]["id"]
            r = await self.req("POST", "/api/home/agent/connections", {**body, "secret": "wrong-xxxxxxxxxxxx"})
            self.assertEqual(r.status_code, 422)
            r = await self.req("PUT", f"/api/home/agent/connections/{ref}/secret", {"acting_user_id": "12", "secret": KEY})
            self.assertEqual(r.status_code, 404)
        r = await self.req("GET", "/api/home/agent/connections?acting_user_id=7")
        self.assertEqual([(c["name"], c["state"]) for c in r.json()["connections"]], [("ERP 매출", "pending")])
        self.assertNotIn(KEY, r.text)
        # 관리자 요청 끝점은 없다(2026-12-04) / the admin request endpoints are gone
        self.assertEqual((await self.req("GET", "/api/home/agent/requests?acting_user_id=7")).status_code, 404)
        self.assertIn((await self.req("POST", "/api/home/agent/requests", {"acting_user_id": "7", "kind": "connect", "title": "그룹 ERP"})).status_code, (404, 405))
        self.assertEqual((await self.req("DELETE", f"/api/home/agent/connections/{ref}?acting_user_id=12")).status_code, 404)
        self.assertEqual((await self.req("DELETE", f"/api/home/agent/connections/{ref}?acting_user_id=7")).status_code, 200)


if __name__ == "__main__":
    unittest.main()
