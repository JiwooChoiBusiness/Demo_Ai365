# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 기본 제공 에이전트 4개의 서버 도구(2026-12-05, app/agent_platform_builtin.py)와 실행 엔진 · 오케스트레이터 · 저장소 연결.

- 도구 목록 API: 실행 사용자 이상(none 403), 에이전트 4개 → 코드(이메일 = M코스메틱 MCP 도구 11개), 명세는 실행 엔진 모양, 시드의 tools 와 같음,
  화면 시험용 고정본(tests/fixtures/agent_platform_builtin_tools.json, AI365_WRITE_FIXTURE=1 이면 다시 쓴다)
- 웹 주문(예시 데이터): 점검 건수 · 부족 판정, 등록 = 부족이면 거절 · 재고를 잡음 · 같은 주문은 한 번, 없는 주문 거절
- 수요 예측(예시 데이터): 선형 추세 전망 · 매출 · 증감 · MAPE · 합계를 코드로, 품목 거르기, 출하 위험(납기 n일 안 · 부족)
- 개인 업무(그룹웨어 데모 데이터 어댑터): 오늘 요약 · 일정 · 빈 시간 · 메일, 일정 추가 · 메일 보내기는 데모 데이터만 바꾸고 DB(gw_state)에 남김,
  입력 검사, Teams 없음
- 이메일(M코스메틱 MCP): 채팅과 같은 MCP 연결(HTTP 없는 전송)로 부르고, 객체 입력은 JSON 글을 풀고, 관리자가 끈 도구는 거절
- 실행 권한: 기본 제공 · run 모드만, 허용 사용자 아님 · 중지 = 403(오케스트레이터는 비움), 직접 만든 것 · 시험 모드 = 서버 도구 없음
- 저장소: 기본 제공 정의는 시드 파일이 원본(옛 DB 행도 새 정의), 허용 사용자만 저장본
- 실행 엔진: example = 모의(done.mock · _mock 안내), 쓰기는 confirm_writes 를 꺼도 확인 카드, 화면이 쓰기를 조회로 속여도 서버 명세,
  승인하면 실제로 한 번만(같은 승인 다시 = repeat), 승인 id 는 agent_id 에 묶임, 실행할 수 없으면 모델을 부르기 전 403
- 오케스트레이터: 기본 제공 중첩 호출도 서버 도구, 쓰기는 handoff(실행 안 함)
임시 DB(db_fixture.isolate_db) · 가짜 모델 · HTTP 없는 MCP 전송, 실 DB · 네트워크 · LLM 없음. smart_seed 목록과 예시 데이터는 시험마다 되돌린다.

The AI Agent platform demo's server tools for the four built-in agents and their wiring into the runtime, the orchestrator and the
store: the tool list API (runners and up, the per-agent codes, runtime-shaped specs matching the seed, a fixture for page tests), web
orders and demand on example data (verdicts, refusals, reservations, code-computed forecasts and risks), the groupware adapter (reads,
writes that change only demo data and persist, input checks, no Teams), the M Cosmetic MCP tools through the chat's link (JSON object
inputs, disabled tools refused), the run permission (built-ins in run mode only; 403 or empty), the store overlay (seed-owned
definitions, stored allowed users), the runtime (example = mock, forced confirm even when switched off or spoofed, approved writes run
once, approvals bound to agent_id, 403 before any model call) and nested built-in calls in the orchestrator (writes hand off).
Temp DB, fake model, HTTP-free MCP transport; no real DB, network or LLM."""
import copy
import json
import os
import threading
import unittest
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import access, db, mcmail, mcmail_link, mock_mcosmetic_mcp, smart_seed, work_agents
from app import agent_platform_builtin as bi
from app import agent_platform_orchestrator as orch
from app import agent_platform_runtime as rt
from app import agent_platform_screen as screen
from app import agent_platform_store as store
from app import builtin_agents

FIXTURE = Path(__file__).parent / "fixtures" / "agent_platform_builtin_tools.json"
# 보기 사용자 번호 → 역할(가짜). 예시 인물: operator u6 · admin u3 · developer u2 · runner u1 / view-as number → role (fake)
ROLES = {"": "operator", "3": "admin", "2": "developer", "1": "runner", "9": "none"}
MEMBERS = [{"no": 1, "name": "김가람", "dept": "영업", "email": "garam@example.com"}]   # 가상 구성원 / a fictional member


def mcp_transport(seen: list | None = None) -> httpx.MockTransport:
    """M코스메틱 MCP 서버를 HTTP 없이 부르는 전송(tests/test_mcmail_wiring.py 와 같은 모양) / the MCP server without HTTP"""
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            return httpx.Response(200)
        msg = json.loads(request.content)
        if seen is not None:
            seen.append((msg.get("method"), (msg.get("params") or {}).get("name"), (msg.get("params") or {}).get("arguments")))
        status, body = mock_mcosmetic_mcp.handle(msg, request.headers.get("authorization"))
        return httpx.Response(status) if body is None else httpx.Response(status, headers={"content-type": "application/json"}, json=body)
    return httpx.MockTransport(handle)


def scripted(*rounds):
    """라운드마다 차례로 답한다(받은 대화 · 도구는 남긴다) / replies in order, keeping what each round saw"""
    seen, it, lock = [], iter(rounds), threading.Lock()

    def fake(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
        with lock:
            seen.append({"msgs": copy.deepcopy(msgs), "system": system, "tools": tools})
            step = next(it)
        return step(msgs) if callable(step) else step

    def stream(*a, **k):
        raise AssertionError("시험에서 흘려 받기를 부르면 안 됩니다 / no streaming in these tests")
    fake.stream = stream
    return fake, seen


def boom(*a, **k):
    raise AssertionError("이 경우에는 모델을 부르면 안 됩니다 / no model call here")


def call(name, **args):
    return {"name": name, "args": args}


def events(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def of(evs, kind):
    return [d for k, d in evs if k == kind]


class BuiltinCase(unittest.TestCase):
    """임시 DB · 가짜 역할 · 가짜 구성원 · HTTP 없는 MCP, smart_seed 와 예시 데이터는 되돌린다 / the shared fixture"""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
        self.mcp_seen: list = []
        stack.enter_context(patch.object(mcmail_link, "TRANSPORT", mcp_transport(self.mcp_seen)))
        stack.enter_context(patch.object(screen, "role_of", side_effect=lambda aid: ROLES.get(aid or "", "none")))
        stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(MEMBERS)))
        saved = {k: copy.deepcopy(getattr(smart_seed, k)) for k in ("_MAIL", "_EVENTS", "_TASKS")}

        def restore():
            for k, v in saved.items():
                getattr(smart_seed, k)[:] = v
        self.addCleanup(restore)
        self.addCleanup(bi.reset_examples)
        bi.reset_examples()
        with rt._SPENT_LOCK:  # noqa: SLF001 - 시험마다 쓴 승인을 비운다 / clear spent approvals per test
            rt._SPENT.clear()  # noqa: SLF001
        mcmail.init_mcmail()
        store.init_agent_platform_store()
        app = FastAPI()
        app.include_router(bi.router)
        app.include_router(rt.router)
        app.include_router(orch.router)
        self.client = TestClient(app)

    def tool(self, code: str) -> bi.ServerTool:
        return bi.server_tools()[code][0]


class ListTests(BuiltinCase):
    def test_tool_list_roles_codes_and_specs(self):
        self.assertEqual(self.client.get("/api/agent-platform/builtin-tools", params={"acting_user_id": "9"}).status_code, 403)
        r = self.client.get("/api/agent-platform/builtin-tools", params={"acting_user_id": "1"})   # 실행 사용자도 받는다 / runners too
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(list(d["agents"]), ["email-order", "web-order", "demand", "personal"])
        self.assertEqual(d["agents"]["email-order"], [f"wa:agent_email:{n}" for n in bi.EMAIL_TOOLS])
        self.assertEqual(d["agents"]["personal"], ["gw.today", "gw.calendar.list", "gw.calendar.free", "gw.mail.list", "gw.mail.read",
                                                   "gw.calendar.add", "gw.mail.send"])
        self.assertEqual(d["count"], len(d["tools"]))
        self.assertEqual(d["count"], 11 + 2 + 2 + 7)
        writes = sorted(t["code"] for t in d["tools"] if t["write"])
        self.assertEqual(writes, sorted(["web.order.register", "gw.calendar.add", "gw.mail.send"] +
                                        [f"wa:agent_email:{n}" for n in ("run_erp", "create_order", "update_entity", "draft_reply", "send_reply")]))
        for t in d["tools"]:                                        # 실행 엔진이 그대로 받는다 / the runtime accepts each as is
            rt.ToolSpec.model_validate(t)
            self.assertTrue(t["builtin"] and t["source"] == "builtin", t["code"])
        self.assertFalse(any("teams" in t["code"].lower() or "Teams" in t["description"] for t in d["tools"]))   # Teams 없음 / no Teams
        # 시드(화면 내장 시드에서 만든 파일)의 기본 제공 tools = 서버의 에이전트별 코드 / the seed's built-in tools equal the server's codes
        seeded = {a["id"]: a for a in store.seed_agents() if a.get("builtin")}
        self.assertEqual({k: v["tools"] for k, v in seeded.items()}, bi.AGENTS)
        self.assertEqual({k: v.get("screen") for k, v in seeded.items()},
                         {"email-order": "email", "web-order": "weborder", "demand": "demand", "personal": "personal"})
        self.assertEqual({k: v["status"] for k, v in seeded.items()}, dict.fromkeys(seeded, "활동 중"))

    def test_fixture_for_page_tests_matches_the_endpoint(self):
        """화면 시험(가짜 서버)이 쓰는 고정본 = 이 API 의 답 / the page tests' fixture equals this API's answer"""
        d = self.client.get("/api/agent-platform/builtin-tools").json()
        if os.environ.get("AI365_WRITE_FIXTURE") == "1":
            FIXTURE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.assertEqual(json.loads(FIXTURE.read_text(encoding="utf-8")), d,
                         "고정본이 다릅니다. AI365_WRITE_FIXTURE=1 로 다시 만드세요 / the fixture differs; rerun with AI365_WRITE_FIXTURE=1")

    def test_disabled_email_tool_leaves_the_list_but_stays_a_refusing_server_tool(self):
        cfg = builtin_agents.effective("agent_email")["config"]
        for t in cfg["tools"]:
            if t["name"] == "send_reply":
                t["enabled"] = False
        builtin_agents.save("agent_email", {"description": "M코스메틱", "config": cfg})
        d = self.client.get("/api/agent-platform/builtin-tools").json()
        self.assertNotIn("wa:agent_email:send_reply", d["agents"]["email-order"])
        out = self.tool("wa:agent_email:send_reply").run({"email_id": "E-1001"})    # 서버 도구로 남아 MCP 연결이 거절 / refused, never mocked
        self.assertIn("관리자가 사용하지 않도록 설정한 도구", out["error"])


class WebOrderTests(BuiltinCase):
    def test_check_register_once_and_reserve_stock(self):
        lst = bi.web_order_list({})
        self.assertEqual([lst["date"], lst["count"], lst["summary"]], ["2026-12-03", 6, {"ready": 3, "short": 3, "registered": 0}])
        two = bi.web_order_list({"orderId": "web-1203-002"})["orders"][0]
        self.assertEqual([two["status"], [(x["sku"], x["qty"], x["available"], x["short"]) for x in two["items"]]],
                         ["재고 부족", [("DRAM-KIT", 12, 128, 0), ("PROBE-01", 52, 50, 2)]])
        reg = self.tool("web.order.register").run
        self.assertEqual(reg({"orderId": "WEB-1203-002"}), {"error": "WEB-1203-002 주문은 부족 품목이 있어 등록하지 않았습니다 · PROBE-01 2개 부족"})
        ok = reg({"orderId": "WEB-1203-005"})
        self.assertEqual([ok["so"], ok["customer"], ok["lines"], ok["status"]], ["SO-2026-1203-0101", "서진모듈", [{"sku": "SSD-512", "qty": 20}], "등록 완료"])
        self.assertIn("이미 판매 주문 SO-2026-1203-0101로 등록했습니다", reg({"orderId": "WEB-1203-005"})["error"])
        three = bi.web_order_list({"orderId": "WEB-1203-003"})["orders"][0]
        self.assertEqual([x["available"] for x in three["items"] if x["sku"] == "SSD-512"], [22])     # 42 - 20 잡음 / reserved
        self.assertEqual(bi.web_order_list({})["summary"], {"ready": 2, "short": 3, "registered": 1})
        self.assertIn("WEB-9999-001 주문을 찾을 수 없습니다", reg({"orderId": "WEB-9999-001"})["error"])
        self.assertIn("(빈 값) 주문을 찾을 수 없습니다", reg({})["error"])


class DemandTests(BuiltinCase):
    def test_forecast_numbers_are_computed_in_code(self):
        fc = bi.demand_forecast({})
        got = {p["sku"]: (p["forecast"], p["revenue"], p["last"], p["change"]) for p in fc["products"]}
        self.assertEqual(got, {"DRAM-KIT": (128, 128 * 185_000, 124, 3.2), "SSD-512": (261, 261 * 96_000, 252, 3.6),
                               "PROBE-01": (83, 83 * 42_000, 78, 6.4), "NAND-BOARD": (16, 16 * 320_000, 16, 0.0),
                               "HBM-MOD": (8, 8 * 1_250_000, 8, 0.0)})
        self.assertEqual(fc["total"], {"forecast": 496, "revenue": sum(p["revenue"] for p in fc["products"]), "last": 478, "change": 3.8})
        self.assertEqual([fc["baseMonth"], fc["targetMonth"], fc["months"][0], fc["mape"]], ["2026-11", "2026-12", "2026-06", 10.4])
        one = bi.demand_forecast({"sku": "ssd-512"})
        self.assertEqual([p["sku"] for p in one["products"]], ["SSD-512"])
        self.assertIn("판매 실적이 없습니다", self.tool("demand.forecast").run({"sku": "NOPE"})["error"])

    def test_risk_orders(self):
        r = bi.demand_risk({})
        self.assertEqual([(x["orderId"], x["daysLeft"], x["sku"], x["short"]) for x in r["orders"]],
                         [("WEB-1203-004", 4, "SSD-EMPTY", 5), ("WEB-1203-002", 7, "PROBE-01", 2)])
        self.assertEqual(bi.demand_risk({"days": 3})["count"], 0)
        self.assertEqual(bi.demand_risk({"days": "4"})["count"], 1)
        self.assertIn("1~30", self.tool("demand.risk").run({"days": 99})["error"])


class GroupwareTests(BuiltinCase):
    def test_reads_follow_the_demo_data(self):
        today = bi.gw_today({})
        offs = [e for e in smart_seed._EVENTS if e["d"] == 0]   # noqa: SLF001 - 데모 데이터와 견준다 / compared with the demo data
        self.assertEqual(sorted(e["subject"] for e in today["events"]), sorted(e["subject"] for e in offs))
        unread = [m for m in smart_seed._MAIL if m["folder"] == "inbox" and m["unread"]]   # noqa: SLF001
        self.assertEqual([today["mail"]["unread"], today["mail"]["important"]],
                         [len(unread), sum(1 for m in unread if m.get("importance") == "high")])
        self.assertEqual(today["freeMinutes"], sum(s["minutes"] for s in today["free"]))
        self.assertTrue(all(set(e) == {"id", "date", "time", "subject", "location", "online", "organizer", "attendees"} for e in today["events"]))
        self.assertNotIn("@", json.dumps(today, ensure_ascii=False))   # 주소는 싣지 않는다 / no addresses
        self.assertFalse(any("Teams" in e["location"] for e in today["events"]))   # 온라인 회의 장소도 Teams 이름 없이 / no Teams wording
        self.assertTrue(all(e["location"] == "온라인 회의" for e in today["events"] if e["online"]))
        week = bi.gw_calendar_list({"to": (smart_seed._today() + timedelta(days=7)).date().isoformat()})   # noqa: SLF001
        self.assertEqual(week["count"], sum(1 for e in smart_seed._EVENTS if 0 <= e["d"] <= 7))   # noqa: SLF001
        self.assertEqual(bi.gw_mail_read({"id": "m3"})["subject"], "계약서 수정본 회신 요청")
        self.assertIn("메일을 찾을 수 없습니다", self.tool("gw.mail.read").run({"id": "zz"})["error"])
        self.assertEqual(bi.gw_mail_list({"folder": "sent", "top": 2})["count"], 2)
        self.assertIn("31일 범위까지", self.tool("gw.calendar.list").run({"to": "2027-02-20"})["error"])

    def test_writes_change_only_the_demo_data_and_persist(self):
        n_ev, n_sent = len(smart_seed._EVENTS), sum(1 for m in smart_seed._MAIL if m["folder"] == "sent")   # noqa: SLF001
        add = self.tool("gw.calendar.add").run
        self.assertIn("끝 시각은 시작 시각보다 뒤", add({"subject": "x", "start": "16:30", "end": "16:00"})["error"])
        self.assertIn("HH:MM", add({"subject": "x", "start": "4시", "end": "16:00"})["error"])
        self.assertIn("YYYY-MM-DD", add({"subject": "x", "date": "12월 5일", "start": "16:00", "end": "16:30"})["error"])
        self.assertIn("일정 제목을(를) 넣어 주세요", add({"start": "16:00", "end": "16:30"})["error"])
        ev = add({"subject": "고객사 미팅", "start": "16:00", "end": "16:30", "location": "회의실 B", "attendees": "인사팀, 재무팀"})
        self.assertEqual([ev["subject"], ev["time"], ev["location"], ev["status"]], ["고객사 미팅", "16:00~16:30", "회의실 B", "추가함"])
        self.assertEqual(len(smart_seed._EVENTS), n_ev + 1)   # noqa: SLF001
        self.assertIn("고객사 미팅", [e["subject"] for e in bi.gw_today({})["events"]])
        send = self.tool("gw.mail.send").run
        self.assertIn("5명까지", send({"to": "a,b,c,d,e,f", "subject": "s", "body": "b"})["error"])
        self.assertIn("본문을 넣어 주세요", send({"to": "인사팀", "subject": "s"})["error"])
        sent = send({"to": "인사팀", "subject": "보안 교육 참석 회신", "body": "참석하겠습니다."})
        self.assertEqual([sent["to"], sent["folder"], sent["status"]], [["인사팀"], "보낸 편지함", "보냄"])
        self.assertEqual(sum(1 for m in smart_seed._MAIL if m["folder"] == "sent"), n_sent + 1)   # noqa: SLF001
        saved = db.gw_state_get()                                   # 데모 데이터 저장(임시 DB) / persisted to the temp DB
        self.assertIn("고객사 미팅", [e["subject"] for e in saved["events"]])
        self.assertIn("보안 교육 참석 회신", [m["subject"] for m in saved["mail"]])


class EmailTests(BuiltinCase):
    def test_mcp_tools_go_through_the_chat_link(self):
        ws = self.tool("wa:agent_email:get_work_status").run({"target": "orders", "filters": '{"status": "all"}'})
        self.assertTrue({"answer", "data", "task"} <= set(ws), ws)
        self.assertEqual(self.mcp_seen[-1], ("tools/call", "get_work_status", {"target": "orders", "filters": {"status": "all"}}))   # JSON 글을 풀어 보낸다 / parsed
        self.assertIn("JSON 객체", self.tool("wa:agent_email:get_work_status").run({"target": "orders", "filters": "{bad"})["error"])
        lm = self.tool("wa:agent_email:list_mails").run({"view": "order", "filter": "all"})
        self.assertGreater(lm["total"], 0)
        self.assertIn("error", self.tool("wa:agent_email:get_mail").run({"email_id": "E-NOPE"}))   # 도구 오류는 오류 응답 / tool errors
        def refuse(request):
            raise httpx.ConnectError("refused", request=request)
        with patch.object(mcmail_link, "TRANSPORT", httpx.MockTransport(refuse)):
            self.assertEqual(self.tool("wa:agent_email:list_errors").run({}), {"error": mcmail_link.UNREACHABLE})


class PermissionTests(BuiltinCase):
    def test_live_binding_rules(self):
        self.assertEqual(sorted(bi.live_tools("personal", "runner")), sorted(bi.AGENTS["personal"]))
        self.assertEqual(bi.live_tools("ship-check", "operator"), {})              # 직접 만든 것 / user-built
        self.assertEqual(bi.live_tools("personal", "operator", mode="test"), {})   # 시험 모드 / test mode
        self.assertEqual(bi.live_tools("", "operator"), {})
        with self.assertRaises(HTTPException) as ctx:
            bi.live_tools("demand", "runner")                                       # u1 은 허용 사용자가 아니다 / u1 is not allowed
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("실행 허용 사용자가 아닙니다", ctx.exception.detail)
        self.assertEqual(bi.live_tools("demand", "runner", strict=False), {})
        stopped = copy.deepcopy(store._seed_builtins())  # noqa: SLF001
        stopped["personal"]["status"] = "중지"
        with patch.object(store, "_seed_builtins", return_value=stopped):
            with self.assertRaises(HTTPException) as ctx:
                bi.live_tools("personal", "operator")
            self.assertIn("중지 상태라 실행할 수 없습니다", ctx.exception.detail)

    def test_store_overlays_built_ins_with_the_seed_and_keeps_allowed_users(self):
        """옛 DB 행(옛 정의 · 중지 · 도구 없음)도 시드 정의로 보이고, 허용 사용자는 저장본 / an old row reads with the seed definition"""
        old = dict(store.record("personal"), status="중지", tools=[], purpose="옛 목적", instructions="옛 지시문", allowed=["u1"])
        with store._tx() as conn:  # noqa: SLF001 - 옛 DB 를 흉내 낸다 / simulates an old DB
            conn.execute("UPDATE aplat_agents SET data=? WHERE id='personal'", (json.dumps(old, ensure_ascii=False),))
        app = FastAPI()
        app.include_router(store.router)
        with patch.object(store, "_role", side_effect=lambda aid: ROLES.get(aid or "", "none")):
            got = {a["id"]: a for a in TestClient(app).get("/api/agent-platform/agents").json()["agents"]}["personal"]
            seed = {a["id"]: a for a in store.seed_agents()}["personal"]
            self.assertEqual([got["status"], got["tools"], got["purpose"], got["instructions"], got["allowed"]],
                             [seed["status"], seed["tools"], seed["purpose"], seed["instructions"], ["u1"]])
            self.assertEqual(bi.live_tools("personal", "runner").keys(), set(bi.AGENTS["personal"]))   # u1 허용 / u1 allowed
            with self.assertRaises(HTTPException):
                bi.live_tools("personal", "developer")                              # u2 는 이제 아님 / u2 no longer allowed


class RuntimeTests(BuiltinCase):
    def chat(self, **over):
        body = {"mode": "run", "acting_user_id": "", "message": "오늘 업무 정리해 줘", "agent_id": "personal",
                "agent": {"name": "개인 업무 관리", "instructions": "그룹웨어 일정 · 메일로 일한다.",
                          "tools": [dict(t[0].spec) for t in (bi.server_tools()[c] for c in bi.AGENTS["personal"])]}}
        body.update(over)
        return self.client.post("/api/agent-platform/agent-chat", json=body)

    def test_example_data_counts_as_mock_and_reaches_the_model_with_a_note(self):
        fake, seen = scripted({"calls": [call("web_order_list")], "text": ""}, {"calls": [], "text": "출하 가능 3건입니다."})
        tools = [dict(bi.server_tools()[c][0].spec) for c in bi.AGENTS["web-order"]]
        with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", fake.stream):
            r = self.chat(agent_id="web-order", message="웹 주문 점검해 줘", agent={"name": "웹 주문 자동화", "tools": tools})
        ev = events(r.text)
        res = of(ev, "tool_result")[0]
        self.assertEqual([res["source"], res["ok"], res["summary"].startswith("완료 · 플랫폼 예시 데이터")], ["example", True, True])
        self.assertTrue(of(ev, "done")[0]["mock"])
        back = seen[1]["msgs"][-1]["results"][0]["response"]
        self.assertEqual([back["_mock"], back["count"]], [rt.MOCK_EXAMPLE, 6])

    def test_writes_always_confirm_run_once_and_bind_to_agent_id(self):
        n_sent = sum(1 for m in smart_seed._MAIL if m["folder"] == "sent")   # noqa: SLF001
        spoof = [dict(t, write=False) if t["code"] == "gw.mail.send" else t for t in self.chat_tools()]   # 쓰기를 조회로 속임 / spoofed
        args = {"to": "인사팀", "subject": "보안 교육 참석 회신", "body": "참석하겠습니다."}
        fake, _ = scripted({"calls": [call("gw_mail_send", **args)], "text": ""})
        with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", fake.stream):
            r = self.chat(message="인사팀에 회신 보내 줘", agent={"name": "개인 업무 관리", "confirm_writes": False, "tools": spoof})
        ev = events(r.text)
        self.assertEqual([of(ev, "tool_call")[0]["state"], of(ev, "tool_call")[0]["write"], of(ev, "done")[0]["stopped"]], ["confirm", True, "confirm"])
        self.assertEqual(sum(1 for m in smart_seed._MAIL if m["folder"] == "sent"), n_sent)   # 아직 안 보냄 / not sent yet  # noqa: SLF001
        token = of(ev, "confirm")[0]["id"]
        fake2, seen2 = scripted({"calls": [], "text": "메일을 보냈습니다."})
        with patch.object(rt.llm, "generate_calls", fake2), patch.object(rt.llm, "stream", fake2.stream):
            r2 = self.chat(message="", approvals=[token], agent={"name": "개인 업무 관리", "tools": self.chat_tools()})
        ev2 = events(r2.text)
        self.assertEqual([of(ev2, "tool_call")[0]["state"], of(ev2, "tool_result")[0]["source"], of(ev2, "done")[0]["mock"]], ["approved", "live", False])
        self.assertEqual(sum(1 for m in smart_seed._MAIL if m["folder"] == "sent"), n_sent + 1)   # noqa: SLF001
        self.assertIn("보안 교육 참석 회신", seen2[0]["msgs"][-1]["content"])          # 승인 결과가 모델에 / the result reaches the model
        # 같은 승인을 다시 보내도 한 번만(앞 결과를 돌려준다) / a resent approval does not run again
        fake3, _ = scripted({"calls": [], "text": "이미 보냈습니다."})
        with patch.object(rt.llm, "generate_calls", fake3), patch.object(rt.llm, "stream", fake3.stream):
            r3 = self.chat(message="", approvals=[token], agent={"name": "개인 업무 관리", "tools": self.chat_tools()})
        res3 = of(events(r3.text), "tool_result")[0]
        self.assertEqual([res3["source"], res3["summary"], res3["ok"]], ["repeat", rt.SPENT_NOTE, True])
        self.assertEqual(sum(1 for m in smart_seed._MAIL if m["folder"] == "sent"), n_sent + 1)   # noqa: SLF001
        # agent_id 없는 요청 · 다른 agent_id 에서는 그 승인을 쓸 수 없다 / the approval is bound to agent_id
        with patch.object(rt.llm, "generate_calls", boom):
            r4 = self.chat(message="", approvals=[token], agent_id="", agent={"name": "개인 업무 관리", "tools": self.chat_tools()})
        self.assertEqual([r4.status_code, r4.json()["detail"]], [422, rt.OTHER_APPROVAL])

    def chat_tools(self):
        return [dict(bi.server_tools()[c][0].spec) for c in bi.AGENTS["personal"]]

    def test_runtime_refuses_before_the_model_when_not_runnable(self):
        with patch.object(rt.llm, "generate_calls", boom), patch.object(rt.llm, "stream", boom):
            r = self.chat(acting_user_id="1", agent_id="demand", agent={"name": "영업 수요 예측", "tools": []})
        self.assertEqual(r.status_code, 403)
        self.assertIn("실행 허용 사용자가 아닙니다", r.json()["detail"])
        # 직접 만든 에이전트 id 는 종전처럼 모의(서버 도구 없음: 예시 응답이 없는 명세라 모의 실패) / a user-built id stays mocked as before
        fake, _ = scripted({"calls": [call("gw_today")], "text": ""}, {"calls": [], "text": "끝"})
        with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", fake.stream):
            r2 = self.chat(agent_id="ship-check")
        res = of(events(r2.text), "tool_result")[0]
        self.assertEqual([res["source"], res["ok"]], ["none", False])


class OrchestratorTests(BuiltinCase):
    def test_nested_built_in_calls_use_server_tools_and_hand_off_writes(self):
        tools = [dict(bi.server_tools()[c][0].spec) for c in bi.AGENTS["personal"]]
        agent = {"id": "personal", "name": "개인 업무 관리", "purpose": "그룹웨어 일정 · 메일", "instructions": "일정 · 메일로 일한다.", "tools": tools}
        args = {"subject": "고객사 미팅", "date": smart_seed._today().date().isoformat(), "start": "16:00", "end": "16:30"}   # noqa: SLF001
        fake, _ = scripted({"calls": [call("gw_today"), call("gw_calendar_add", **args)], "text": ""})
        n_ev = len(smart_seed._EVENTS)   # noqa: SLF001
        with patch.object(rt.llm, "generate_calls", fake), patch.object(rt.llm, "stream", fake.stream):
            r = self.client.post("/api/agent-platform/orchestrate", json={"message": "오늘 일정 보고 16시에 미팅 잡아 줘", "agents": [agent],
                                                                        "target_agent_id": "personal"})
        ev = events(r.text)
        nested = [d["data"] for d in of(ev, "agent_event") if d["event"] == "tool_result"]
        self.assertEqual([x["source"] for x in nested], ["live"])                  # 조회는 서버 도구로 / the read ran live
        self.assertEqual([of(ev, "handoff")[0]["agent_id"], of(ev, "agent_result")[0]["pending"][0]["code"]], ["personal", "gw.calendar.add"])
        self.assertEqual(len(smart_seed._EVENTS), n_ev)                             # 쓰기는 하지 않았다 / nothing written  # noqa: SLF001


if __name__ == "__main__":
    unittest.main()
