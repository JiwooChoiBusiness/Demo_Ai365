# -*- coding: utf-8 -*-
"""그룹웨어 에이전트 축(p_gw) · 외부 API 연결 승인(2026-12-04, docs/widget-agent.md 17절).

- 권한 축: 리소스 센터 아래 잎 없는 p_gw(데이터 분석과 업무 자동화 사이), 요청자 = 부여 없음 · 관리자 = manage(mgmt.p_gw), m_res 관리가 내려오고
  p_gw 차단 예외로 끊긴다, 팀장 시드에 관리자, 조회 실패 대체 표에도 p_gw, 1회 이관(업무 자동화 관리 그룹 → p_gw 관리, 플래그).
- 보관소: 구성원이 만든 연결 = 승인 대기(부르지 않는다), 슈퍼관리자 = 바로 승인(자동), 승인 · 반려 · 켜기/끄기 · 삭제, 주소가 바뀌면 다시 승인 대기,
  키 바꾸기는 승인 유지, 승인 도입 전 표의 이관(모두 승인 · 사용 중).
- 하위 에이전트 · 다시 가져오기: 승인 대기 · 꺼짐 · 반려 = need approval(웹으로 넘어가지 않는다), 출처 표시 · 홈 알림의 state, 요청 카드 approval.
- API: /api/groupware/api-connections(관리자 · 슈퍼만, 호스트만 · 키 없음), /api/home/agent/connections 의 state · reason.
실제 LLM · 네트워크 · 실제 DB 없음(격리 DB · 가짜 전송, access 의 그룹 · 구성원 · 저장은 가짜로 바꾼다).

The groupware agent axis (p_gw) and external API connection approval (2026-12-04, docs/widget-agent.md section 17): the leafless p_gw
node, requester (no grant) and admin (manage = mgmt.p_gw) levels, the seed, the fallback maps and the one-time migration; the vault's
pending/approved/rejected/on-off/delete states, URL-bound approvals, key-only reconnects and the pre-approval table migration;
sub-agent and refresh needs (no web fallback) and the request card; the admin API (admins and the super admin only, host only, never
the key) and state/reason on the owner's API. No real LLM, network or DB (an isolated DB, fake transports, faked access groups)."""
import copy
import json
import os
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import (access, agent_connections as ac, catalog, db, groupware_api, home_widgets as hw, home_widgets_api,
                 widget_agent as wa, widget_data as wd, widget_subagents as wsa)

KEY = "test-only-erp-key-2026-abcdef"   # 테스트 전용 가짜 키 / a fake key for tests only
URL = "http://localhost:8000/mock/erp/v1/sales/summary?period=2026-11"
BODY = {"system": "ERP", "period": "2026-11", "total_sales": 1234567}


def transport(seen=None, want_key=KEY):
    """가짜 API: Bearer 키가 맞으면 BODY, 아니면 401 / a fake API: BODY for the right bearer key, else 401"""
    def handle(request: httpx.Request):
        if seen is not None:
            seen.append(request)
        if request.headers.get("Authorization") != "Bearer " + want_key:
            return httpx.Response(401, json={"error": "unauthorized"})
        return httpx.Response(200, json=BODY)
    return httpx.MockTransport(handle)


def no_network():
    """부르면 실패하는 전송(승인 전 연결은 부르지 않는다) / a transport that fails the test when used"""
    def handle(request):
        raise AssertionError("승인되지 않은 연결을 불렀습니다 / an unapproved connection was called")
    return httpx.MockTransport(handle)


def fake_extract(query, view, labels, material, facts=None):
    return {"kind": "numbers", "numbers": [{"label": "총 매출", "value": 1234567, "unit": "원", "note": ""}]} if "1234567" in material else None


class _Access(unittest.TestCase):
    """access 의 그룹 · 구성원을 가짜로(실 DB 를 읽지도 쓰지도 않는다) / fake access groups and members (the real DB is neither read nor written)"""
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.groups: list = []
        self.members = [{"no": 5, "name": "김관리", "dept": "기술운영파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"}]
        self.stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(self.groups)))
        self.stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(self.members)))
        self.stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))

    def group(self, gid, members, grants, exceptions=None):
        return {"id": gid, "name": gid, "memberIds": members, "menus": ["m_home", "m_chat", "m_res"], "grants": grants,
                "exceptions": exceptions or []}


class AxisTests(_Access):
    def test_p_gw_is_a_leafless_page_between_data_and_automation(self):
        mres = next(n for n in catalog.build_pv_tree() if n["id"] == "m_res")
        ids = [c["id"] for c in mres["children"]]
        self.assertEqual(ids.index("p_gw"), ids.index("p_data") + 1)
        self.assertEqual(ids.index("p_auto"), ids.index("p_gw") + 1)
        node = next(c for c in mres["children"] if c["id"] == "p_gw")
        self.assertEqual((node["label"], node["kind"], node.get("children")), ("그룹웨어 에이전트", "page", None))
        self.assertIn("p_gw", access.PV_NODES)

    def test_requester_admin_cascade_and_exclude(self):
        self.groups = [self.group("og_admin", [5], [{"node": "p_gw", "action": "manage"}])]
        eff = access.effective(5)
        self.assertEqual((eff["mgmt"]["p_gw"], eff["read"]["p_gw"]), (True, True))
        self.assertEqual((access.effective(7)["mgmt"]["p_gw"], access.effective(7)["read"]["p_gw"]), (False, False))   # 요청자 = 부여 없음 / requester = no grant
        self.groups = [self.group("og_res", [7], [{"node": "m_res", "action": "manage"}])]   # 리소스 센터 관리는 내려온다 / m_res manage cascades
        self.assertTrue(access.effective(7)["mgmt"]["p_gw"])
        self.groups[0]["exceptions"] = [{"node": "p_gw", "type": "exclude"}]   # 차단 예외로 끊는다 / an exclude cuts it
        self.assertFalse(access.effective(7)["mgmt"]["p_gw"])
        self.groups = [self.group("og_view", [7], [{"node": "p_gw", "action": "view"}])]   # 열람은 관리자가 아니다 / view is not admin
        self.assertEqual((access.effective(7)["mgmt"]["p_gw"], access.effective(7)["read"]["p_gw"]), (False, True))

    def test_seed_and_fallback_maps(self):
        lead = next(g for g in access.seed_groups(access.seed_members()) if g["id"] == "og9")
        self.assertIn({"node": "p_gw", "action": "manage"}, lead["grants"])
        with patch.object(access, "effective", side_effect=RuntimeError("boom")):
            eff = access.resolve_eff("7")
        self.assertEqual((eff["mgmt"], eff["read"]["p_gw"]), ({}, False))
        self.assertIsNone(access.resolve_eff(""))   # 빈 값 = 슈퍼관리자 / empty = super


class MigrationTests(_Access):
    def setUp(self):
        super().setUp()
        self.path = isolate_db(self.stack)
        conns = []

        def connect():
            conn = sqlite3.connect(self.path)
            conn.row_factory = sqlite3.Row
            conns.append(conn)
            return conn
        self.stack.enter_context(patch.object(access, "_conn", connect))   # access_meta 도 임시 DB / access_meta on the temp DB too
        self.addCleanup(lambda: [cn.close() for cn in conns])
        with connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS access_meta(k TEXT PRIMARY KEY, v TEXT)")
        self.connect = connect

    def test_automation_managers_become_groupware_admins_once(self):
        saved = []

        def replace(groups):
            saved.append(copy.deepcopy(groups))
            self.groups = copy.deepcopy(groups)
        with patch.object(access, "replace_groups", side_effect=replace):
            self.groups = [self.group("og_auto", [5], [{"node": "p_auto", "action": "manage"}]),
                           self.group("og_agent", [5], [{"node": "agent_email", "action": "manage"}]),   # 아래 에이전트의 관리도 mgmt.p_auto / an agent's manage counts
                           self.group("og_view", [7], [{"node": "p_auto", "action": "view"}]),
                           self.group("og_res", [7], [{"node": "m_res", "action": "manage"}]),           # 이미 p_gw 관리 / already manages p_gw
                           self.group("og_none", [7], [])]
            access._migrate_gw_axis_v1()
            gw = {"node": "p_gw", "action": "manage"}
            got = {g["id"]: gw in g["grants"] for g in self.groups}
            self.assertEqual(got, {"og_auto": True, "og_agent": True, "og_view": False, "og_res": False, "og_none": False})
            self.assertEqual(len(saved), 1)
            access._migrate_gw_axis_v1()   # 플래그 → 다시 하지 않는다 / flagged: never again
            self.assertEqual(len(saved), 1)
            with self.connect() as conn:
                self.assertIsNotNone(conn.execute("SELECT 1 FROM access_meta WHERE k = 'gw_axis_v1'").fetchone())


class _Store(_Access):
    def setUp(self):
        super().setUp()
        isolate_db(self.stack)
        ac.init_agent_connections()
        self.stack.enter_context(patch.dict(os.environ, {"AGENT_SECRET_KEY": ""}))
        ac._FERNET.clear()
        self.addCleanup(ac._FERNET.clear)

    def make(self, owner="7", name="ERP 매출", url=URL, reason="지점별 매출 위젯에 씁니다"):
        with patch.object(ac, "TRANSPORT", transport()):
            conn, _ = ac.create(owner, {"name": name, "url": url, "auth_type": "bearer", "secret": KEY, "description": "매출 요약", "reason": reason})
        return conn


class StoreTests(_Store):
    def test_a_member_connection_waits_and_is_never_called_until_approved(self):
        conn = self.make()
        self.assertEqual((conn["state"], conn["reason"]), ("pending", "지점별 매출 위젯에 씁니다"))
        with patch.object(ac, "TRANSPORT", no_network()):
            out = ac.call("7", conn["id"])
        self.assertEqual((out["ok"], out["held"]), (False, "pending"))
        self.assertIn("승인", out["error"])
        item = ac.approve(conn["id"], "김관리")
        self.assertEqual((item["state"], item["decided_by"], item["auto"]), ("active", "김관리", False))
        with patch.object(ac, "TRANSPORT", transport()):
            self.assertTrue(ac.call("7", conn["id"])["ok"])
        with self.assertRaises(ac.ConnError) as cm:   # 두 번 승인은 409 / approving twice is a 409
            ac.approve(conn["id"], "김관리")
        self.assertEqual(cm.exception.status, 409)

    def test_the_super_admins_own_connection_is_approved_at_once(self):
        conn = self.make(owner="")
        self.assertEqual(conn["state"], "active")
        item = ac.admin_list()["approved"][0]
        self.assertEqual((item["auto"], item["decided_by"], item["owner"]), (True, "", ""))

    def test_reject_toggle_delete_and_the_admin_list(self):
        a, b, c = self.make(name="A"), self.make(name="B"), self.make(name="C")
        rej = ac.reject(b["id"], "김관리", "외부 반출이 금지된 시스템입니다")
        self.assertEqual((rej["state"], rej["reject_reason"]), ("rejected", "외부 반출이 금지된 시스템입니다"))
        self.assertEqual(ac.get_connection("7", b["id"])["reject_reason"], "외부 반출이 금지된 시스템입니다")   # 주인 목록에도 사유 / the owner sees the reason
        with self.assertRaises(ac.ConnError):
            ac.approve(b["id"], "김관리")
        with patch.object(ac, "TRANSPORT", no_network()):
            self.assertEqual(ac.call("7", b["id"])["held"], "rejected")
        ac.approve(a["id"], "김관리")
        off = ac.set_enabled(a["id"], False)
        self.assertEqual(off["state"], "off")
        with patch.object(ac, "TRANSPORT", no_network()):
            self.assertEqual(ac.call("7", a["id"])["held"], "off")
        self.assertEqual(ac.set_enabled(a["id"], True)["state"], "active")
        with self.assertRaises(ac.ConnError) as cm:   # 승인 대기는 켜고 끌 수 없다 / a pending one cannot be switched
            ac.set_enabled(c["id"], False)
        self.assertEqual(cm.exception.status, 409)
        lists = ac.admin_list()
        self.assertEqual(([x["name"] for x in lists["pending"]], [x["name"] for x in lists["approved"]], [x["name"] for x in lists["rejected"]]),
                         (["C"], ["A"], ["B"]))
        blob = json.dumps(lists, ensure_ascii=False)
        self.assertEqual(lists["pending"][0]["host"], "localhost:8000")
        for leak in (KEY, "/mock/erp", "period=2026-11", "secret", "auth_name"):   # 호스트만 — 경로 · 쿼리 · 키 없음 / host only
            self.assertNotIn(leak, blob)
        self.assertTrue(ac.admin_delete(c["id"]))
        self.assertFalse(ac.admin_delete(c["id"]))
        self.assertTrue(ac.call("7", c["id"]).get("missing"))   # 키도 함께 사라졌다 / the key went with the row

    def test_a_changed_url_needs_approval_again_but_a_new_key_does_not(self):
        conn = self.make()
        ac.approve(conn["id"], "김관리")
        with patch.object(ac, "TRANSPORT", transport(want_key="rotated-key-2027-xyz")):
            got, _ = ac.reconnect("7", conn["id"], {"secret": "rotated-key-2027-xyz"})
        self.assertEqual(got["state"], "active")   # 키만 바꾸면 승인 유지 / a key-only change keeps the approval
        with db._conn() as c:   # 주소를 바꾸는 길이 생겨도(여기선 직접) 승인은 그 주소에 묶여 있다 / approvals are bound to the URL
            c.execute("UPDATE agent_connections SET url = ? WHERE id = ?", ("http://localhost:8000/mock/erp/v1/hr/headcount", conn["id"]))
        self.assertEqual(ac.get_connection("7", conn["id"])["state"], "pending")
        self.assertEqual([x["id"] for x in ac.admin_list()["pending"]], [conn["id"]])
        self.assertEqual(ac.approve(conn["id"], "김관리")["state"], "active")

    def test_tables_from_before_approvals_become_approved_and_enabled_once(self):
        with db._conn() as c:
            c.execute("DROP TABLE agent_connections")
            c.execute("CREATE TABLE agent_connections(id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL, url TEXT NOT NULL,"
                      " description TEXT NOT NULL DEFAULT '', auth_type TEXT NOT NULL DEFAULT 'none', auth_name TEXT NOT NULL DEFAULT '',"
                      " secret TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'ok', last_ok_at TEXT NOT NULL DEFAULT '',"
                      " last_error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(owner, name))")
            c.execute("INSERT INTO agent_connections(id, owner, name, url, created_at, updated_at) VALUES('pc_0123456789ab', '7', '옛 연결', ?,"
                      " '2026-12-02T10:00:00', '2026-12-02T10:00:00')", (URL,))
        ac.init_agent_connections()
        old = ac.get_connection("7", "pc_0123456789ab")
        self.assertEqual((old["state"], old["decided_at"]), ("active", "2026-12-02T10:00:00"))
        self.assertTrue(ac.admin_list()["approved"][0]["auto"])
        ac.set_enabled("pc_0123456789ab", False)
        ac.init_agent_connections()   # 두 번째는 아무 일도 없다(꺼 둔 것이 그대로) / a second run changes nothing
        self.assertEqual(ac.get_connection("7", "pc_0123456789ab")["state"], "off")
        new = self.make(name="새 연결")
        self.assertEqual(new["state"], "pending")   # 이관 뒤 새 연결은 승인 대기 / new ones are pending after the migration


class SubAgentTests(_Store):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(wsa.connectors, "list_connectors", return_value=[]))
        self.stack.enter_context(patch.object(wsa.access, "allowed_connectors", return_value=None))

    def test_a_pending_pick_explains_the_state_and_never_falls_back_to_the_web(self):
        conn = self.make()
        cands = wsa.candidates("7")
        self.assertEqual((cands[0]["state"], cands[0]["kind"]), ("pending", "mine"))
        self.assertIn("[내 연결 · 승인 대기]", wsa._cand_lines(cands))   # noqa: SLF001
        plan = {"sources": ["api"], "view": "kpi", "title": "ERP 매출", "query": "ERP 매출", "labels": []}
        with patch.object(wd, "plan_request", return_value=plan), patch.object(wsa.llm, "generate", return_value={"ref": conn["id"], "inputs": {}}), \
                patch.object(wd, "run_web", side_effect=AssertionError("no web")), patch.object(ac, "TRANSPORT", no_network()):
            out = wd.fetch("ERP 매출 위젯", None, owner="7")
        need = out["needs"][0]
        self.assertEqual((out["origin"], need["kind"], need["state"], need["ref"], need["name"]), (None, "approval", "pending", conn["id"], "ERP 매출"))
        ask = wa.ask_of_need(need, plan)
        self.assertEqual((ask["kind"], ask["approval"]["state"], ask["hint"]), ("approval", "pending", wa.APPROVAL_HINT["pending"]))

    def test_a_switched_off_connection_marks_the_widget_and_heals_when_back_on(self):
        conn = self.make()
        ac.approve(conn["id"], "김관리")
        origin = {"part": "cards", "kind": "api", "query": "ERP 매출", "view": "kpi", "refs": [], "fetched_at": "2026-12-01T09:00:00",
                  "cards": [{"id": "k1", "key": "총 매출"}], "api": {"ref": conn["id"], "inputs": {}}}
        spec = hw.normalize_spec({"v": 2, "title": "ERP", "kpis": [{"id": "k1", "label": "총 매출", "value": 1, "unit": "원"}], "origins": [origin]})
        ac.set_enabled(conn["id"], False)
        with patch.object(ac, "TRANSPORT", no_network()):
            fresh = wd.refresh(spec, None, force=True, owner="7")
        o = fresh["origins"][0]
        self.assertEqual((o["need"]["kind"], o["need"]["state"], fresh["kpis"][0]["value"]), ("approval", "off", 1))   # 내용은 그대로 / content stays
        model = hw.model_of(hw.normalize_spec(fresh))
        self.assertEqual((model["alerts"][0]["kind"], model["alerts"][0]["state"]), ("approval", "off"))
        ac.set_enabled(conn["id"], True)
        with patch.object(ac, "TRANSPORT", transport()), patch.object(wd, "extract", side_effect=fake_extract):
            healed = wd.refresh(hw.normalize_spec(fresh), None, force=True, owner="7")
        self.assertNotIn("need", healed["origins"][0])
        self.assertEqual(healed["kpis"][0]["value"], 1234567)
        # 지운 연결 = 연결 필요(다시 연결 카드로) / a deleted connection = connection needed
        ac.admin_delete(conn["id"])
        gone = wd.refresh(hw.normalize_spec(healed), None, force=True, owner="7")
        self.assertEqual(gone["origins"][0]["need"]["kind"], "connect")

    def test_the_orchestrator_knows_my_connections_and_never_re_requests_one(self):
        conn = self.make(name="ERP 인사 API")
        seen = []

        def pick(prompt, **kw):
            seen.append(prompt)
            return {"calls": [{"name": "request_connection", "args": {"service": "ERP 인사  api", "why": "부서별 인원 위젯"}}], "text": ""}
        with patch.object(wa.llm, "generate_calls", side_effect=pick):
            res = wa.run_turn(None, [], "ERP 인사 API 로 부서별 인원 위젯", owner="7")
        self.assertIn("[내 연결]", seen[0])
        self.assertIn("- ERP 인사 API: 관리자 승인 대기", seen[0])
        self.assertNotIn("/mock/erp", seen[0])
        self.assertEqual((res["ask"]["kind"], res["ask"]["approval"]["state"], res["ask"]["approval"]["ref"]), ("approval", "pending", conn["id"]))   # 새 연결 카드가 아니다 / not a new card
        ac.approve(conn["id"], "김관리")
        calls = [{"calls": [{"name": "request_connection", "args": {"service": "ERP 인사 API"}}], "text": ""}, {"calls": [], "text": "이미 연결되어 있어요"}]
        with patch.object(wa.llm, "generate_calls", side_effect=calls) as g:
            res = wa.run_turn(None, [], "ERP 인사 API 로 부서별 인원 위젯", owner="7")
        self.assertIsNone(res["ask"])
        self.assertEqual((res["trace"][0]["tool"], res["trace"][0]["ok"]), ("request_connection", False))
        self.assertIn('fetch_data(agent="api")', res["trace"][0]["detail"])   # 사용 중이면 가져오기로 돌린다 / an active one is fetched instead
        self.assertIn("- ERP 인사 API: 사용 중", g.call_args_list[1].args[0])
        with patch.object(wa.llm, "generate_calls", side_effect=[{"calls": [{"name": "request_connection", "args": {"service": "새 날씨 API"}}], "text": ""}]):
            self.assertEqual(wa.run_turn(None, [], "날씨 API 위젯", owner="12")["ask"]["kind"], "connect")   # 남의 연결은 모른다 / other people's are unknown

    def test_a_rejected_pick_carries_the_reason(self):
        conn = self.make()
        ac.reject(conn["id"], "김관리", "보안 검토 필요")
        out = wsa.run_api("ERP 매출", None, "7", "kpi", [], fake_extract, fixed={"ref": conn["id"], "inputs": {}})
        self.assertEqual((out["need"]["kind"], out["need"]["state"]), ("approval", "rejected"))
        self.assertIn("보안 검토 필요", out["need"]["why"])


class ApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        ac.init_agent_connections()
        hw.init_home_widgets()
        self.stack.enter_context(patch.dict(os.environ, {"AGENT_SECRET_KEY": ""}))
        ac._FERNET.clear()
        self.addCleanup(ac._FERNET.clear)
        groups = [{"id": "og_gw", "name": "그룹웨어 관리자", "memberIds": [5], "menus": ["m_home", "m_chat", "m_res"],
                   "grants": [{"node": "p_gw", "action": "manage"}], "exceptions": []}]
        members = [{"no": 5, "name": "김관리", "dept": "기술운영파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"}]
        self.stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(groups)))
        self.stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(members)))
        self.stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))
        self.app = FastAPI()
        self.app.include_router(home_widgets_api.router)
        self.app.include_router(groupware_api.router)

    async def req(self, method, path, body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as c:
            return await c.request(method, path, json=body)

    async def make(self, who, name):
        body = {"acting_user_id": who, "name": name, "url": URL, "auth_type": "bearer", "secret": KEY, "reason": "위젯용"}
        with patch.object(ac, "TRANSPORT", transport()):
            r = await self.req("POST", "/api/home/agent/connections", body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["connection"]

    async def test_only_admins_see_and_decide_and_never_the_key_or_url(self):
        a, b = await self.make("7", "ERP 매출"), await self.make("7", "ERP 재고")
        mine = await self.make("", "슈퍼 연결")
        self.assertEqual((a["state"], mine["state"]), ("pending", "active"))
        base = "/api/groupware/api-connections"
        self.assertEqual((await self.req("GET", base + "?acting_user_id=7")).status_code, 403)   # 요청자 / a requester
        r = await self.req("GET", base + "?acting_user_id=5")
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual([x["name"] for x in d["pending"]], ["ERP 매출", "ERP 재고"])
        self.assertEqual(d["pending"][0]["requester"], {"name": "강수아", "dept": "인사총무"})
        self.assertEqual((d["approved"][0]["requester"]["name"], d["approved"][0]["auto"]), ("슈퍼관리자", True))
        for leak in (KEY, "/mock/erp", "period=", "secret"):
            self.assertNotIn(leak, r.text)
        self.assertEqual((await self.req("GET", base + "?acting_user_id=")).status_code, 200)   # 슈퍼관리자 / the super admin
        # 승인 · 반려 · 켜기/끄기 · 삭제 / approve, reject, switch, delete
        self.assertEqual((await self.req("POST", f"{base}/{a['id']}/approve", {"acting_user_id": "7"})).status_code, 403)
        r = await self.req("POST", f"{base}/{a['id']}/approve", {"acting_user_id": "5"})
        self.assertEqual((r.status_code, r.json()["connection"]["state"], r.json()["connection"]["decided_by"]), (200, "active", "김관리"))
        self.assertEqual((await self.req("POST", f"{base}/{a['id']}/approve", {"acting_user_id": "5"})).status_code, 409)
        self.assertEqual((await self.req("POST", f"{base}/{b['id']}/reject", {"acting_user_id": "5", "reason": "가" * 201})).status_code, 422)
        r = await self.req("POST", f"{base}/{b['id']}/reject", {"acting_user_id": "5", "reason": "필요 없음"})
        self.assertEqual((r.json()["connection"]["state"], r.json()["connection"]["reject_reason"]), ("rejected", "필요 없음"))
        self.assertEqual((await self.req("POST", f"{base}/{a['id']}/toggle", {"acting_user_id": "5", "enabled": "no"})).status_code, 422)
        r = await self.req("POST", f"{base}/{a['id']}/toggle", {"acting_user_id": "5", "enabled": False})
        self.assertEqual(r.json()["connection"]["state"], "off")
        owner_view = (await self.req("GET", "/api/home/agent/connections?acting_user_id=7")).json()["connections"]
        self.assertEqual({c["name"]: c["state"] for c in owner_view}, {"ERP 매출": "off", "ERP 재고": "rejected"})
        self.assertEqual((await self.req("DELETE", f"{base}/{a['id']}?acting_user_id=7")).status_code, 403)
        self.assertEqual((await self.req("DELETE", f"{base}/{a['id']}?acting_user_id=5")).status_code, 200)
        self.assertEqual((await self.req("DELETE", f"{base}/{a['id']}?acting_user_id=5")).status_code, 404)
        self.assertEqual((await self.req("POST", f"{base}/pc_000000000000/approve", {"acting_user_id": ""})).status_code, 404)
        self.assertEqual((await self.req("GET", base + "?acting_user_id=" + "9" * 65)).status_code, 422)


if __name__ == "__main__":
    unittest.main()
