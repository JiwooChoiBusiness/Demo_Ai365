# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 붙일 수 있는 API 목록(2026-12-04, app/agent_platform_tools.py): 업무 자동화 등록 → 플랫폼 API 명세.

- 변환: API 방식(입력값 표 → [이름, 형식, 필수|선택, 예시, 설명], 등록한 예시 응답은 키 가림, 깨진 예시 응답 → 입력 명세 모의 응답),
  MCP 방식(제목 · 종류 · 출력 명세 예시), 기본 제공 M코스메틱 이메일 에이전트(사용 중 도구만, 고친 값 반영), 교육 에이전트(명세 없음)는 빠짐
- 빠짐: 사용 안 하는 에이전트 · 사용 안 하는 MCP 도구
- 비밀: 키 · 전체 주소 · 경로 · 사용자 정보 · 헤더 이름 · 인증 방식이 응답 어디에도 없다(호스트만, 앱 안 데모 서버는 in_app)
- 한도: 매개변수 16개(필수 먼저, 순서는 그대로) · 코드 80자 · 실행 엔진 ToolSpec 이 그대로 받고 모의 실행까지 된다
- 역할: none · runner = 403(목록을 읽기 전에), developer · admin · operator = 200
DB 는 임시 파일(db_fixture.isolate_db), access 의 그룹 · 구성원은 가짜, 네트워크 · LLM 없음.

The AI Agent platform demo's attachable API list (2026-12-04): work-automation registrations become platform API specs. API agents
(param rows, the registered sample with the key masked, a broken sample falling back to a mock from the inputs), MCP agents (titles,
kinds, output-schema examples), the built-in email agent (enabled tools only, admin edits applied) and no education agent (no specs);
disabled agents and tools are left out; no key, full URL, path, user info, header name or auth type anywhere (the host only); 16
params (required first, order kept), 80-character codes, accepted by the runtime's ToolSpec down to a mock run; roles (none and
runner 403 before any read, developers and up 200). Temp DB, fake access groups and members, no network or LLM."""
import copy
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import access, builtin_agents, mock_mcosmetic_mcp, work_agents
from app import agent_platform_runtime as rt
from app import agent_platform_tools as apt

ERP_KEY = "SECRET-ERP-KEY-123"
MCP_KEY = "SECRET-MCP-KEY-456"
OFF_KEY = "SECRET-OFF-KEY-789"
MANY = [{"name": f"p{i:02d}", "type": "string", "required": i >= 18, "description": f"값 {i}"} for i in range(1, 21)]
ERP = {"name": "가상 ERP 에이전트", "description": "가상 ERP 의 재고 조회와 주문 승인", "method": "api",
       "config": {"base_url": "https://svc-user:pw-77@erp.example.test:8443/api/v1", "version": "v1", "timeout": 30,
                  "auth": {"type": "bearer", "key": ERP_KEY, "name": "Authorization"},
                  "endpoints": [
                      {"name": "GetInventory", "method": "GET", "path": "/inventory/{sku}", "kind": "read",
                       "description": "품목 하나의 가용 재고를 조회합니다.",
                       "params": [{"name": "sku", "type": "string", "required": True, "description": "품목 코드", "example": "SKU-1001"},
                                  {"name": "warehouse", "type": "string", "required": False, "description": "창고 이름"}],
                       "sample": json.dumps({"sku": "SKU-1001", "available": 42, "token": "leak-me", "note": "키 " + ERP_KEY}, ensure_ascii=False)},
                      {"name": "ApproveOrder", "method": "POST", "path": "/orders/{order_id}/approve", "kind": "action",
                       "description": "주문 한 건을 승인합니다.",
                       "params": [{"name": "order_id", "type": "string", "required": True, "description": "주문 번호", "example": "O-100231"},
                                  {"name": "qty", "type": "integer", "required": False, "description": "수량", "example": "3"},
                                  {"name": "due", "type": "string", "required": False, "description": "납기(YYYY-MM-DD)"},
                                  {"name": "urgent", "type": "boolean", "required": False, "description": "급한 주문"},
                                  {"name": "lines", "type": "array", "required": False, "description": "주문 줄"},
                                  {"name": "meta", "type": "object", "required": False, "description": "추가 정보"}],
                       "sample": "{깨진 JSON"},
                      {"name": "ManyParams", "method": "GET", "path": "/many", "kind": "read", "description": "입력값이 많은 조회", "params": MANY}]}}
MCP = {"name": "가상 MCP 에이전트", "description": "설비 알람과 제어", "method": "mcp",
       "config": {"url": "{{base_url}}/mock/mcp", "timeout": 30, "auth": {"type": "bearer", "key": MCP_KEY, "name": "Authorization"},
                  "tools": [
                      {"name": "ems_alarms", "title": "설비 알람 조회", "description": "설비 알람을 조회합니다.", "kind": "read", "enabled": True,
                       "input_schema": {"type": "object", "properties": {"level": {"type": "string", "enum": ["all", "high"], "description": "알람 등급"}},
                                        "required": []},
                       "output_schema": {"type": "object", "properties": {"count": {"type": "integer"}, "items": {"type": "array", "items": {"type": "string"}}}}},
                      {"name": "ems_secret", "title": "끈 도구", "description": "사용 안 함", "kind": "read", "enabled": False,
                       "input_schema": {"type": "object", "properties": {}, "required": []}},
                      {"name": "ems_control", "title": "설비 제어", "description": "설비를 켜거나 끕니다.", "kind": "action", "enabled": True,
                       "input_schema": {"type": "object", "properties": {"equipment": {"type": "string", "description": "설비 이름", "examples": ["PUMP-02"]},
                                                                         "on": {"type": "boolean", "description": "켜기"}}, "required": ["equipment"]}}]}}
OFF = {"name": "꺼진 에이전트", "method": "api", "enabled": False,
       "config": {"base_url": "https://off.example.test", "auth": {"type": "api_key", "key": OFF_KEY, "name": "X-API-Key"},
                  "endpoints": [{"name": "Ping", "method": "GET", "path": "/ping", "kind": "read"}]}}


class _Store(unittest.TestCase):
    """임시 DB 에 등록 에이전트 셋(사용 중 둘 · 꺼진 하나), access 는 가짜(7 실행 사용자 · 5 개발자 · 8 관리자 · 99 없음)
    three registered agents on a temp DB (two enabled, one off); fake access (7 runner, 5 developer, 8 admin, 99 none)"""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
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
        self.erp = work_agents.create(copy.deepcopy(ERP))
        self.mcp = work_agents.create(copy.deepcopy(MCP))
        self.off = work_agents.create(copy.deepcopy(OFF))
        app = FastAPI()
        app.include_router(apt.router)
        self.client = TestClient(app)

    def tools(self, aid=None):
        r = self.client.get("/api/agent-platform/tools", params={} if aid is None else {"acting_user_id": aid})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    @staticmethod
    def by_code(out):
        return {t["code"]: t for t in out["tools"]}


class CatalogTests(_Store):
    def test_only_enabled_tools_of_enabled_agents_in_registration_order(self):
        out = self.tools()
        email = [t["name"] for t in mock_mcosmetic_mcp.TOOLS]
        want = ([f"wa:{self.erp['id']}:{n}" for n in ("GetInventory", "ApproveOrder", "ManyParams")] +
                [f"wa:{self.mcp['id']}:{n}" for n in ("ems_alarms", "ems_control")] + [f"wa:agent_email:{n}" for n in email])
        self.assertEqual([t["code"] for t in out["tools"]], want)                 # 꺼진 에이전트 · 끈 도구 · 교육 에이전트 없음 / no off agent, off tool or edu agent
        self.assertEqual((out["count"], out["source"]), (len(want), "work-agents"))
        groups = {t["group"]: (t["via"], t["builtin"]) for t in out["tools"]}
        self.assertEqual(groups, {"가상 ERP 에이전트": ("api", False), "가상 MCP 에이전트": ("mcp", False), "M코스메틱 이메일 에이전트": ("mcp", True)})
        self.assertTrue(all(t["source"] == "work-agents" for t in out["tools"]))

    def test_api_endpoint_rows_kinds_samples_and_host(self):
        t = self.by_code(self.tools())
        inv, appr, many = (t[f"wa:{self.erp['id']}:{n}"] for n in ("GetInventory", "ApproveOrder", "ManyParams"))
        self.assertEqual((inv["name"], inv["kind"], inv["write"], appr["kind"], appr["write"]), ("GetInventory", "read", False, "action", True))
        self.assertEqual(inv["params"], [["sku", "문자", "필수", "SKU-1001", "품목 코드"], ["warehouse", "문자", "선택", "", "창고 이름"]])
        self.assertEqual(appr["params"], [["order_id", "문자", "필수", "O-100231", "주문 번호"], ["qty", "숫자", "선택", "3", "수량"],
                                          ["due", "날짜", "선택", "", "납기(YYYY-MM-DD)"], ["urgent", "참거짓", "선택", "", "급한 주문"],
                                          ["lines", "목록", "선택", "", "주문 줄"], ["meta", "객체", "선택", "", "추가 정보"]])
        # 등록한 예시 응답: 민감한 키 이름 · 연결 키는 가린다 / the registered sample: sensitive keys and the connection key are masked
        self.assertEqual((inv["sample_from"], inv["sample"]["sku"], inv["sample"]["available"]), ("registered", "SKU-1001", 42))
        self.assertNotEqual(inv["sample"]["token"], "leak-me")
        self.assertNotIn(ERP_KEY, inv["sample"]["note"])
        # 깨진 예시 응답 → 입력 명세로 만든 모의 응답 / a broken sample falls back to a mock built from the inputs
        self.assertEqual(appr["sample_from"], "input_schema")
        self.assertEqual(appr["sample"], {"ok": True, "mock": apt.MOCK_NOTE, "order_id": "O-100231", "qty": "3", "due": "", "urgent": False,
                                          "lines": [], "meta": {}})
        self.assertEqual((inv["host"], inv["in_app"], inv["via"]), ("erp.example.test:8443", False, "api"))
        # 16개까지, 필수(p18 ~ p20)를 먼저 남기고 순서는 명세 그대로 / 16 at most, required kept first, schema order kept
        self.assertEqual([p[0] for p in many["params"]], [f"p{i:02d}" for i in range(1, 14)] + ["p18", "p19", "p20"])
        self.assertEqual(many["omitted_params"], 4)

    def test_mcp_titles_enums_output_schema_and_in_app_host(self):
        t = self.by_code(self.tools())
        alarms, control = t[f"wa:{self.mcp['id']}:ems_alarms"], t[f"wa:{self.mcp['id']}:ems_control"]
        self.assertEqual((alarms["name"], alarms["write"], control["name"], control["write"]), ("설비 알람 조회", False, "설비 제어", True))
        self.assertEqual(alarms["params"], [["level", "문자", "선택", "all", "알람 등급 가능한 값: all, high"]])
        self.assertEqual((alarms["sample_from"], alarms["sample"]), ("output_schema", {"count": 0, "items": [], "mock": apt.MOCK_SHAPE}))
        self.assertEqual(control["params"], [["equipment", "문자", "필수", "PUMP-02", "설비 이름"], ["on", "참거짓", "선택", "", "켜기"]])
        self.assertEqual((control["sample_from"], control["sample"]["equipment"]), ("input_schema", "PUMP-02"))
        self.assertEqual((alarms["host"], alarms["in_app"]), ("", True))
        self.assertEqual(alarms["description"], "설비 알람을 조회합니다.")

    def test_builtin_email_agent_follows_its_tool_switches(self):
        email = [t["name"] for t in mock_mcosmetic_mcp.TOOLS]
        cfg = copy.deepcopy(builtin_agents.effective("agent_email")["config"])
        next(x for x in cfg["tools"] if x["name"] == "get_dashboard")["enabled"] = False
        work_agents.save_builtin_override("agent_email", {"description": "고친 설명", "config": cfg})
        got = [c.split(":", 2)[2] for c in self.by_code(self.tools()) if c.startswith("wa:agent_email:")]
        self.assertEqual(got, [n for n in email if n != "get_dashboard"])
        status = self.by_code(self.tools())["wa:agent_email:get_work_status"]
        self.assertEqual((status["name"], status["kind"], status["group"], status["builtin"]), ("업무 현황 조회", "read", "M코스메틱 이메일 에이전트", True))
        self.assertEqual(self.by_code(self.tools())["wa:agent_email:send_reply"]["write"], True)

    def test_no_secret_full_url_path_or_header_anywhere(self):
        text = json.dumps(self.tools(), ensure_ascii=False)
        for bad in (ERP_KEY, MCP_KEY, OFF_KEY, "svc-user", "pw-77", "/api/v1", "/inventory/", "/orders/", "/mock/mcp", "{{base_url}}",
                    "Authorization", "X-API-Key", "bearer", "leak-me", "꺼진 에이전트", "ems_secret"):
            self.assertNotIn(bad, text)
        for t in self.tools()["tools"]:
            self.assertFalse({"auth", "key", "url", "base_url", "path", "headers", "config", "method"} & set(t), t["code"])

    def test_long_names_are_cut_to_80_and_stay_unique(self):
        name = "A" + "b" * 79
        code = apt._code("agent_12345678", name)   # noqa: SLF001
        self.assertLessEqual(len(code), apt.MAX_CODE)
        self.assertNotEqual(code, apt._code("agent_12345678", name[:-1] + "c"))   # noqa: SLF001
        self.assertEqual(apt._code("agent_12345678", "Short"), "wa:agent_12345678:Short")   # noqa: SLF001

    def test_specs_run_on_the_runtime(self):
        tools = self.tools()["tools"]
        agent = rt.AgentSpec.model_validate({"name": "업무 자동화 시험", "tools": tools[:rt.MAX_TOOLS]})   # 422 없이 받는다 / accepted as is
        box = rt.Toolbox(agent, None)
        self.assertEqual(len(box.declarations()), min(len(tools), rt.MAX_TOOLS))
        inv = box.by_code[f"wa:{self.erp['id']}:GetInventory"]
        resp, source = inv.mock({"sku": "SKU-2002"}, {})
        self.assertEqual((source, resp["sku"], resp["available"]), ("sample", "SKU-2002", 42))
        appr = box.by_code[f"wa:{self.erp['id']}:ApproveOrder"]
        resp, source = appr.mock({"order_id": "O-7"}, {})
        self.assertEqual((source, resp["order_id"], resp["mock"]), ("sample", "O-7", apt.MOCK_NOTE))
        decl = appr.declaration(True)
        self.assertEqual(decl["parameters"]["required"], ["order_id"])
        self.assertIn("사용자가 확인한 뒤에 실행된다", decl["description"])


class RoleTests(_Store):
    def test_developers_and_up_get_the_list_others_403_before_any_read(self):
        for aid in ("", None, "5", "8", "abc"):
            self.assertGreater(self.tools(aid)["count"], 0, aid)
        with patch.object(apt, "tool_catalog", side_effect=AssertionError("권한 없이 목록을 읽으면 안 됩니다")):
            for aid, detail in (("7", apt.NO_TOOLS), ("99", rt.NO_PLATFORM), ("404", rt.NO_PLATFORM)):
                r = self.client.get("/api/agent-platform/tools", params={"acting_user_id": aid})
                self.assertEqual((r.status_code, r.json()["detail"]), (403, detail), aid)
            with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
                r = self.client.get("/api/agent-platform/tools", params={"acting_user_id": "5"})
            self.assertEqual(r.status_code, 403)                                   # 조회 실패 = 막힘 / a failed lookup blocks

    def test_one_broken_agent_does_not_hide_the_rest(self):
        real = work_agents.tools_of

        def flaky(agent):
            if agent.get("id") == self.erp["id"]:
                raise ValueError("망가진 설정")
            return real(agent)
        with patch.object(work_agents, "tools_of", side_effect=flaky), self.assertLogs(apt.logger, "WARNING"):
            codes = list(self.by_code(self.tools()))
        self.assertFalse([c for c in codes if c.startswith(f"wa:{self.erp['id']}:")])
        self.assertIn(f"wa:{self.mcp['id']}:ems_alarms", codes)


if __name__ == "__main__":
    unittest.main()
