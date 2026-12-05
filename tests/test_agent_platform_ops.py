# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 운영 화면 서버(2026-12-05, app/agent_platform_ops.py): 기간 선택 · 에이전트별 집계 · 보안 경고 처리 상태.

- 표 · 시드: 표 셋을 만들고 비었을 때 한 번(지난 30일 가상 실행 · 오늘 4건 이상 · 보안 경고 8건, seed = 1, 가상 인물 u1~u6), 다시 켜도 겹치지
  않음, 켜면 실행 기록 걸이(rt.RUN_LEDGER)가 들어가고 기본은 None, 표를 못 만들면 앱은 그대로(걸이 꺼짐)
- 집계: 에이전트별 실행 · 성공 · 오류 · 권한 차단 · 평균 시간(권한 차단 뺌) · API 호출 · 확인 카드(승인 · 거절 · 대기) · 실행한 사람, 합계,
  날짜별 막대(하루면 시간별), 최근 5건, 보안 경고 상태별 개수(기간 안) · 처리 안 된 경고(전체)
- 기간: 기본 오늘까지 7일, from · to 경계(00:00:00 포함 · 다음 날 00:00:00 제외), 하루 = 시간별, 30일, 92일까지, 날짜 모양 · 순서 422
- 권한: 운영 현황 = 관리자 · 운영자(개발자 · 실행 사용자 · none 403), 실행 이력 = 실행 사용자 이상(실행 사용자 · 개발자는 본인 것만),
  보안 경고 보기 · 바꾸기 = 관리자 이상, 데모 초기화 = 운영자만
- 보안 경고 상태: 새 경고 · 확인 중 · 처리 완료 · 무시 + 담당자 · 메모 · 처리 시각(닫을 때 적고, 다시 열면 지움), 잘못된 값 422 · 없는 경고 404
- 실 실행 기록: 실행 엔진 run 턴(대화 = chat · 실행 화면 = screen), 시험 대화 · agent_id 없는 요청은 남기지 않음, 쓰기 확인 → 승인하면 같은 실행을
  이어 고침(승인 id 는 sha256 만), 거절(받은 사람만) → 취소, 기본 제공 403 = 권한 차단, 멈춤 · 결과 오류 · 모델 장애 · 한도, 홈 오케스트레이터 중첩
  호출(경로 home, 쓰기는 handoff 라 카드 없음), 요청 글 · 도구 입력 · 답은 남지 않음
- 데모 초기화: 진짜 기록을 비우고 시드를 다시, 보안 경고 상태도 처음으로
- 사용량(2026-12-05 사용자 승인): 집계에 API별(완료 · 오류만 호출로) · 사용자별(예시 인물), 기간을 따르고 토큰 · 비용 칸은 응답에 없다
- 직접 만든 에이전트 실행 관문(2026-12-05 사용자 승인): run 턴은 저장된 정의로(게시본 없음 · 보이지 않음 · 허용 사용자 아님 · 중지 · 없는 id = 403 +
  권한 차단 한 줄, 모델 부르지 않음), 시험 대화는 보지 않음, 홈 오케스트레이터는 막힌 에이전트를 고르기 목록에서 빼고 바로 부를 것이 막히면
  403 + 한 줄(경로 home), 모두 막히면 403. 홈의 기본 제공 에이전트도 같은 스위치로 agent-chat 403 과 같은 판정(빠짐 · 바로 부르기 403 + 한 줄)
DB 는 임시 파일(db_fixture.isolate_db), 시각은 KST 2026-12-03(목) 15:30 으로 고정, 실제 LLM · 네트워크 없음(가짜 generate_calls).

The AI Agent platform demo's operations server (2026-12-05): tables and seeds (once while empty; fictional runs over 30 days with at
least four today and eight alerts, seed = 1, people u1 to u6; no duplicates on re-init; init switches the ledger hook on, the default
is None, and a failed init leaves the app running with the hook off), per-agent aggregation, the period rules and bounds, the role gates,
alert state changes, real run records from the runtime (chat and screen paths, nothing for test chats or requests without agent_id,
confirm then approve continuing the same run with only sha256 of approval ids kept, receiver-only rejections turning a run into a
cancel, built-in 403s as denials, stops, result errors, model failures and limits) and from the home orchestrator (path home, writes as
handoffs without cards), no request text, tool inputs or answers stored, and the demo reset. Usage (approved 2026-12-05): per-API and
per-person totals that follow the period, without token or cost fields. The custom-agent run gate (approved 2026-12-05): run turns are
checked against the store (no published version, hidden, not allowed, stopped and unknown ids are 403s with a denied row and no model
call), test chats are not checked, and the home orchestrator leaves blocked agents out of routing, refuses a blocked direct pick with a
403 and a row (path home) and refuses a request with nothing runnable. Temp DB only, the clock fixed at KST 2026-12-03 (Thu) 15:30, no
real LLM or network."""
import copy
import json
import unittest
from contextlib import ExitStack
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import agent_platform_ops as ops
from app import agent_platform_orchestrator as orch
from app import agent_platform_runtime as rt
from app import agent_platform_screen as screen
from app import agent_platform_store as store
from app import kst

# 보기 사용자 번호 → 역할(가짜) / view-as number → role (fake)
ROLES = {"": "operator", "3": "admin", "2": "developer", "1": "runner", "9": "none"}
NOW = datetime(2026, 12, 3, 6, 30, tzinfo=timezone.utc)   # KST 2026-12-03 15:30 (목 / Thu)

ORDER = {"code": "order.read", "name": "웹 주문 조회", "params": [["orderId", "문자", "필수", "WEB-1203-002", "웹 주문 번호"]],
         "sample": {"orderId": "WEB-1203-002", "customer": "다온전자", "count": 2}}
SO = {"code": "salesorder.create", "name": "판매 주문 등록", "write": True,
      "params": [["customer", "문자", "필수", "다온전자", "고객사 이름"], ["sku", "문자", "필수", "DRAM-KIT", "품목 코드"],
                 ["quantity", "숫자", "필수", "5", "주문 수량"]],
      "sample": {"orderId": "ORD-1003", "status": "등록", "erpOrderId": "SO-2026-1203-0042"}}
SHIP = {"name": "출하 준비 점검", "instructions": "웹 주문을 조회하고 출하할 수 있으면 판매 주문을 등록한다.", "tools": [ORDER, SO]}
SECRET_TEXT = "비밀 주문 WEB-7777-777"   # 요청 글 · 입력에만 있는 글(기록에 남으면 안 된다) / text that must never reach the records


def call(name, **args):
    return {"name": name, "args": args}


def scripted(*rounds):
    """라운드마다 돌려줄 답(가짜 generate_calls) / replies per round (a fake generate_calls)"""
    it = iter(rounds)

    def fake(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
        return copy.deepcopy(next(it))
    return fake


def no_stream(*a, **k):
    raise AssertionError("흘려 받기를 부르면 안 됩니다 / no streaming here")


def boom(*a, **k):
    raise AssertionError("모델을 부르면 안 됩니다 / no model call here")


def events(text):
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


class OpsBase(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
        stack.enter_context(patch.object(kst, "_clock", side_effect=lambda: NOW))
        stack.enter_context(patch.object(screen, "role_of", side_effect=lambda aid: ROLES.get(aid or "", "none")))
        stack.enter_context(patch.object(rt, "RUN_LEDGER", None))   # 끝나면 None 으로 / restored to None afterwards
        stack.enter_context(patch.object(rt, "RUN_GATE", None))     # 실행 관문 걸이도 / the run gate hook too
        stack.enter_context(patch.object(rt.llm, "stream", no_stream))
        store.init_agent_platform_store()
        self.assertTrue(ops.init_agent_platform_ops())
        app = FastAPI()
        for r in (ops.router, rt.router, orch.router):
            app.include_router(r)
        self.client = TestClient(app)
        self.stack = stack

    # ── 도우미 / helpers ──
    def get(self, path, who="", **params):
        return self.client.get(path, params={"acting_user_id": who, **params})

    def rows(self, seed=None):
        with ops._tx() as c:
            q = "SELECT * FROM aplat_runs" + ("" if seed is None else f" WHERE seed={int(seed)}") + " ORDER BY started DESC, id DESC"
            return [dict(r) for r in c.execute(q).fetchall()]

    def clear_runs(self):
        with ops._tx() as c:
            c.execute("DELETE FROM aplat_runs")
            c.execute("DELETE FROM aplat_run_confirms")

    def put(self, rid, started, agent_id="web-order", name="웹 주문 자동화", who="u1", via="chat", result="ok", ms=1000, calls=1,
            confirms=0, approved=0, rejected=0, tools=None, seed=0):
        with ops._tx() as c:
            c.execute("INSERT INTO aplat_runs(id, started, ended, agent_id, agent_name, who, via, result, ms, calls, confirms, approved, rejected, "
                      "note, tools, seed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'',?,?)",
                      (rid, started, started, agent_id, name, who, via, result, ms, calls, confirms, approved, rejected,
                       json.dumps(tools or []), seed))

    def chat(self, payload, fake=None):
        with patch.object(rt.llm, "generate_calls", fake or scripted()):
            return self.client.post("/api/agent-platform/agent-chat", json=payload)

    @staticmethod
    def run_body(who="1", **over):
        out = {"acting_user_id": who, "mode": "run", "agent_id": "ship-check", "message": SECRET_TEXT, "agent": copy.deepcopy(SHIP)}
        out.update(over)
        return out


class SeedTests(OpsBase):
    def test_tables_seed_once_and_hook(self):
        runs = self.rows()
        self.assertGreater(len(runs), 100)
        self.assertTrue(all(r["seed"] == 1 for r in runs))
        self.assertTrue(all("2026-11-04T00:00:00" <= r["started"] < "2026-12-03T15:30:00" for r in runs))   # 지난 30일 · 지금 이전 / 30 days, before now
        today = [r for r in runs if r["started"].startswith("2026-12-03")]
        self.assertGreaterEqual(len(today), 4)
        self.assertTrue(all(r["started"] >= "2026-12-03T08:00:00" for r in today))
        self.assertLessEqual({r["who"] for r in runs}, {"u1", "u2", "u3", "u4", "u5", "u6"})
        self.assertLessEqual({r["result"] for r in runs}, set(ops.RESULTS))
        self.assertLessEqual({r["via"] for r in runs}, set(ops.VIAS))
        self.assertEqual({r["agent_id"] for r in runs}, {"email-order", "web-order", "ship-check", "demand", "personal"})
        alerts = self.get("/api/agent-platform/alerts", "3").json()
        self.assertEqual(alerts["counts"], {"new": 4, "checking": 1, "done": 2, "ignored": 1, "total": 8})
        a1 = next(a for a in alerts["alerts"] if a["id"] == "a1")
        self.assertEqual([a1["at"], a1["state"], a1["sev"], a1["who"], a1["seed"]], ["2026-12-01T08:47:00", "new", "높음", "u5", True])
        a6 = next(a for a in alerts["alerts"] if a["id"] == "a6")
        self.assertEqual([a6["state"], a6["assignee"], a6["handled_at"], a6["updated_by"]], ["done", "u3", "2026-11-25T18:40:00", "u3"])
        # 다시 켜도 겹치지 않는다 / a second init adds nothing
        self.assertTrue(ops.init_agent_platform_ops())
        self.assertEqual(len(self.rows()), len(runs))
        self.assertEqual(self.get("/api/agent-platform/alerts", "3").json()["counts"]["total"], 8)
        self.assertIs(rt.RUN_LEDGER, ops.LEDGER)
        self.assertIs(rt.RUN_GATE, store.run_block)

    def test_failed_init_keeps_the_app_running_with_the_hook_off(self):
        rt.RUN_LEDGER = None
        with patch.object(ops, "_tx", side_effect=RuntimeError("disk")), self.assertLogs(ops.logger, "WARNING"):
            self.assertFalse(ops.init_agent_platform_ops())
        self.assertIsNone(rt.RUN_LEDGER)
        self.assertIs(rt.RUN_GATE, store.run_block)        # 실행 관문은 표와 상관없이 켠다 / the gate is on whatever happens to the tables


class HookDefaultTests(unittest.TestCase):
    def test_the_runtime_hook_is_off_unless_switched_on(self):
        self.assertIsNone(rt.RUN_LEDGER)                       # 다른 시험이 켜 둔 채 끝나지 않는다 / never left on by another test
        self.assertIsNone(rt.RUN_GATE)
        self.assertIsNone(orch.prepare(orch.OrchestrateIn.model_validate({"message": "x", "agents": []}), "").ledger)


class AggregateTests(OpsBase):
    def fill(self):
        self.clear_runs()
        t = [["order.read", "웹 주문 조회", "ok", 120]]
        self.put("W1", "2026-12-01T09:00:00", who="u1", ms=2000, calls=2, tools=t)
        self.put("W2", "2026-12-01T10:00:00", who="u2", via="screen", result="error", ms=4000, calls=1)
        self.put("W3", "2026-12-02T11:00:00", who="u4", result="denied", ms=0, calls=0)
        self.put("W4", "2026-12-02T12:00:00", who="u1", via="home", ms=3000, calls=1)
        self.put("W5", "2026-12-03T09:15:00", who="u3", result="confirm", ms=1000, calls=1, confirms=2, approved=1)
        self.put("D1", "2026-11-30T15:00:00", agent_id="demand", name="영업 수요 예측", who="u2", result="cancel", ms=5000, calls=2,
                 confirms=1, rejected=1)
        # 경계 / bounds: 11-27 00:00:00 · 12-03 23:59:59 포함, 11-26 23:59:59 · 12-04 00:00:00 제외 / in and out
        self.put("P1", "2026-11-27T00:00:00", agent_id="personal", name="개인 업무 관리", who="u5", ms=600)
        self.put("P2", "2026-12-03T23:59:59", agent_id="personal", name="개인 업무 관리", who="u5", ms=400)
        self.put("P3", "2026-11-26T23:59:59", agent_id="personal", name="개인 업무 관리", who="u6", ms=999)
        self.put("P4", "2026-12-04T00:00:00", agent_id="personal", name="개인 업무 관리", who="u6", ms=999)

    def test_per_agent_totals_series_and_recent(self):
        self.fill()
        d = self.get("/api/agent-platform/ops", "3").json()
        self.assertEqual([d["from"], d["to"], d["days"], d["bucket"], d["scope"], d["seed_runs"]], ["2026-11-27", "2026-12-03", 7, "day", "all", 0])
        t = d["totals"]
        self.assertEqual({k: t[k] for k in ("runs", "ok", "error", "denied", "confirm", "cancel", "calls", "confirms", "approved", "rejected",
                                            "pending", "people")},
                         {"runs": 8, "ok": 4, "error": 1, "denied": 1, "confirm": 1, "cancel": 1, "calls": 9, "confirms": 3, "approved": 1,
                          "rejected": 1, "pending": 1, "people": 5})
        self.assertEqual(t["avg_ms"], round((2000 + 4000 + 3000 + 1000 + 5000 + 600 + 400) / 7))   # 권한 차단 뺌 / denied left out
        by = {a["agent_id"]: a for a in d["agents"]}
        self.assertEqual([a["agent_id"] for a in d["agents"]], ["web-order", "personal", "demand"])   # 실행 많은 차례 / by runs
        w = by["web-order"]
        self.assertEqual({k: w[k] for k in ("name", "runs", "ok", "error", "denied", "confirm", "avg_ms", "calls", "confirms", "approved",
                                            "rejected", "pending", "people", "last_at")},
                         {"name": "웹 주문 자동화", "runs": 5, "ok": 2, "error": 1, "denied": 1, "confirm": 1, "avg_ms": 2500, "calls": 5,
                          "confirms": 2, "approved": 1, "rejected": 0, "pending": 1, "people": 4, "last_at": "2026-12-03T09:15:00"})
        self.assertEqual({k: by["demand"][k] for k in ("runs", "cancel", "rejected", "people")}, {"runs": 1, "cancel": 1, "rejected": 1, "people": 1})
        self.assertEqual({k: by["personal"][k] for k in ("runs", "ok", "avg_ms", "people")}, {"runs": 2, "ok": 2, "avg_ms": 500, "people": 1})
        self.assertEqual([(s["key"], s["label"], s["runs"], s["calls"], s["ok"], s["error"], s["denied"]) for s in d["series"]],
                         [("2026-11-27", "11/27 금", 1, 1, 1, 0, 0), ("2026-11-28", "11/28 토", 0, 0, 0, 0, 0), ("2026-11-29", "11/29 일", 0, 0, 0, 0, 0),
                          ("2026-11-30", "11/30 월", 1, 2, 0, 0, 0), ("2026-12-01", "12/1 화", 2, 3, 1, 1, 0), ("2026-12-02", "12/2 수", 2, 1, 1, 0, 1),
                          ("2026-12-03", "12/3 목", 2, 2, 1, 0, 0)])
        self.assertEqual([r["id"] for r in d["recent"]], ["P2", "W5", "W4", "W3", "W2"])
        self.assertEqual(d["recent"][1]["pending"], 1)
        # 시드 표시는 기간 안 시드 수로 / the seed count covers seeds in the period
        self.put("S1", "2026-12-02T08:00:00", seed=1)
        self.assertEqual(self.get("/api/agent-platform/ops", "3").json()["seed_runs"], 1)

    def test_one_day_is_hourly_and_period_rules(self):
        self.fill()
        d = self.get("/api/agent-platform/ops", "", **{"from": "2026-12-03", "to": "2026-12-03"}).json()
        self.assertEqual([d["bucket"], len(d["series"]), d["series"][9]["label"], d["series"][9]["runs"], d["series"][23]["runs"], d["totals"]["runs"]],
                         ["hour", 24, "9시", 1, 1, 2])
        only_from = self.get("/api/agent-platform/ops", "", **{"from": "2026-12-01"}).json()
        self.assertEqual([only_from["from"], only_from["to"], only_from["totals"]["runs"]], ["2026-12-01", "2026-12-03", 6])
        only_to = self.get("/api/agent-platform/ops", "", to="2026-12-02").json()
        self.assertEqual([only_to["from"], only_to["to"]], ["2026-11-26", "2026-12-02"])
        month = self.get("/api/agent-platform/ops", "", **{"from": "2026-11-04", "to": "2026-12-03"}).json()
        self.assertEqual([month["days"], len(month["series"]), month["totals"]["runs"]], [30, 30, 9])
        self.assertEqual(self.get("/api/agent-platform/ops", "", **{"from": "2026-09-03", "to": "2026-12-03"}).status_code, 200)   # 92일 / 92 days
        for params, detail in (({"from": "2026-13-01"}, ops.BAD_DATE), ({"from": "20261201"}, ops.BAD_DATE), ({"to": "2026-12-3"}, ops.BAD_DATE),
                               ({"from": "2026-12-03", "to": "2026-12-01"}, ops.BAD_ORDER),
                               ({"from": "2026-09-02", "to": "2026-12-03"}, ops.LONG_SPAN)):
            r = self.get("/api/agent-platform/ops", "", **params)
            self.assertEqual((r.status_code, r.json()["detail"]), (422, detail), params)

    def test_usage_per_api_and_person_follows_the_period(self):
        self.clear_runs()
        t = lambda code, name, state, ms=100: [code, name, state, ms]  # noqa: E731
        self.put("U1", "2026-12-03T09:00:00", who="u1", calls=2, tools=[t("order.read", "웹 주문 조회", "ok"), t("inventory.read", "재고 조회", "error")])
        self.put("U2", "2026-12-03T10:00:00", who="u2", calls=1, tools=[t("order.read", "웹 주문 조회", "ok"), t("salesorder.create", "판매 주문 등록", "confirm", 0)])
        self.put("U3", "2026-12-01T10:00:00", who="u1", calls=1,
                 tools=[t("order.read", "웹 주문 조회", "ok"), t("x.read", "거절된 호출", "refused", 0), t("order.read", "웹 주문 조회", "repeat", 0)])
        self.put("U4", "2026-11-20T10:00:00", who="u5", calls=1, tools=[t("demand.forecast", "품목별 수요 전망", "ok")])   # 7일 밖 / outside 7 days
        week = self.get("/api/agent-platform/ops", "3").json()
        self.assertEqual(week["apis"], [{"code": "order.read", "name": "웹 주문 조회", "calls": 3, "ok": 3, "error": 0},
                                        {"code": "inventory.read", "name": "재고 조회", "calls": 1, "ok": 0, "error": 1}])   # 확인 대기 · 거절 · 다시 씀은 호출 아님 / not calls
        self.assertEqual(week["users"], [{"who": "u1", "runs": 2, "calls": 3}, {"who": "u2", "runs": 1, "calls": 1}])
        self.assertEqual([[s["key"], s["runs"], s["calls"]] for s in week["series"] if s["runs"]], [["2026-12-01", 1, 1], ["2026-12-03", 2, 3]])
        self.assertEqual([k for k in week if "token" in k or "cost" in k], [])                 # 토큰 · 비용은 기록하지 않는다 / never recorded
        day = self.get("/api/agent-platform/ops", "3", **{"from": "2026-12-03", "to": "2026-12-03"}).json()
        self.assertEqual([[a["code"], a["calls"]] for a in day["apis"]], [["order.read", 2], ["inventory.read", 1]])
        self.assertEqual(day["users"], [{"who": "u1", "runs": 1, "calls": 2}, {"who": "u2", "runs": 1, "calls": 1}])
        month = self.get("/api/agent-platform/ops", "3", **{"from": "2026-11-04"}).json()
        self.assertEqual([[a["code"], a["calls"]] for a in month["apis"]], [["order.read", 3], ["demand.forecast", 1], ["inventory.read", 1]])
        self.assertEqual([u["who"] for u in month["users"]], ["u1", "u2", "u5"])
        for who in ("1", "2"):                                                                  # 같은 관문(관리자 이상) / the same gate
            self.assertEqual(self.get("/api/agent-platform/ops", who).status_code, 403)

    def test_alert_counts_follow_the_period_and_open_all(self):
        d = self.get("/api/agent-platform/ops", "3").json()
        self.assertEqual(d["alerts"], {"new": 4, "checking": 1, "done": 0, "ignored": 0, "total": 5, "open_all": 5})
        d = self.get("/api/agent-platform/ops", "3", **{"from": "2026-11-04"}).json()
        self.assertEqual(d["alerts"], {"new": 4, "checking": 1, "done": 2, "ignored": 1, "total": 8, "open_all": 5})


class PermissionTests(OpsBase):
    def test_role_gates(self):
        for who, code, detail in (("9", 403, ops.NO_ACCESS), ("1", 403, ops.OPS_ONLY), ("2", 403, ops.OPS_ONLY), ("3", 200, None), ("", 200, None)):
            r = self.get("/api/agent-platform/ops", who)
            self.assertEqual(r.status_code, code, who)
            if detail:
                self.assertEqual(r.json()["detail"], detail)
        for who, code in (("9", 403), ("1", 403), ("2", 403), ("3", 200), ("", 200)):
            self.assertEqual(self.get("/api/agent-platform/alerts", who).status_code, code, who)
            r = self.client.patch("/api/agent-platform/alerts/a1", params={"acting_user_id": who}, json={"state": "checking"})
            self.assertEqual(r.status_code, code, who)
            if code == 403 and who != "9":
                self.assertEqual(r.json()["detail"], ops.ALERTS_ONLY)
        for who in ("9", "1", "2", "3"):
            r = self.client.post("/api/agent-platform/ops/reset", params={"acting_user_id": who})
            self.assertEqual(r.status_code, 403, who)
        self.assertEqual(self.client.post("/api/agent-platform/ops/reset", params={"acting_user_id": "3"}).json()["detail"], ops.RESET_ONLY)
        self.assertEqual(self.get("/api/agent-platform/runs", "9").status_code, 403)
        self.assertEqual(self.client.post("/api/agent-platform/runs/reject", params={"acting_user_id": "9"}, json={"ids": ["x"]}).status_code, 403)

    def test_run_history_scope(self):
        self.clear_runs()
        for i, who in enumerate(("u1", "u1", "u2", "u3", "u6")):
            self.put(f"R{i}", f"2026-12-0{1 + i % 3}T10:0{i}:00", who=who)
        scope = {}
        for aid in ("1", "2", "3", ""):
            d = self.get("/api/agent-platform/runs", aid).json()
            scope[aid] = (d["scope"], sorted(r["id"] for r in d["runs"]), d["total"])
        self.assertEqual(scope, {"1": ("mine", ["R0", "R1"], 2), "2": ("mine", ["R2"], 1), "3": ("all", ["R0", "R1", "R2", "R3", "R4"], 5),
                                 "": ("all", ["R0", "R1", "R2", "R3", "R4"], 5)})

    def test_run_history_filters(self):
        self.clear_runs()
        tools = [["order.read", "웹 주문 조회", "ok", 132], ["salesorder.create", "판매 주문 등록", "confirm", 0]]
        self.put("A1", "2026-12-01T10:00:00", agent_id="ship-check", name="출하 준비 점검", tools=tools, confirms=1)
        self.put("A2", "2026-12-02T10:00:00", agent_id="ship-check", name="출하 준비 점검")
        self.put("B1", "2026-12-03T10:00:00")
        self.put("OLD", "2026-10-01T10:00:00")
        d = self.get("/api/agent-platform/runs", "", agent="ship-check").json()
        self.assertEqual([d["total"], [r["id"] for r in d["runs"]], d["from"]], [2, ["A2", "A1"], ""])
        a1 = d["runs"][1]
        self.assertEqual({k: a1[k] for k in ("agent", "via", "result", "confirms", "pending", "seed")},
                         {"agent": "출하 준비 점검", "via": "chat", "result": "ok", "confirms": 1, "pending": 1, "seed": False})
        self.assertEqual(a1["tools"], [{"code": "order.read", "name": "웹 주문 조회", "state": "ok", "ms": 132},
                                       {"code": "salesorder.create", "name": "판매 주문 등록", "state": "confirm", "ms": 0}])
        self.assertEqual([r["id"] for r in self.get("/api/agent-platform/runs", "").json()["runs"]], ["B1", "A2", "A1", "OLD"])   # 기간 없음 = 전부 / no period = all
        d = self.get("/api/agent-platform/runs", "", **{"from": "2026-12-02", "to": "2026-12-03", "limit": "1"}).json()
        self.assertEqual([d["total"], d["limit"], [r["id"] for r in d["runs"]], d["from"], d["to"]], [2, 1, ["B1"], "2026-12-02", "2026-12-03"])
        for params, detail in (({"agent": "Bad Id"}, ops.BAD_AGENT), ({"limit": "0"}, ops.BAD_LIMIT), ({"limit": "1001"}, ops.BAD_LIMIT),
                               ({"limit": "x"}, ops.BAD_LIMIT), ({"from": "2026/12/01"}, ops.BAD_DATE)):
            r = self.get("/api/agent-platform/runs", "", **params)
            self.assertEqual((r.status_code, r.json()["detail"]), (422, detail), params)


class AlertTests(OpsBase):
    def patch_alert(self, aid, body, who="3"):
        return self.client.patch(f"/api/agent-platform/alerts/{aid}", params={"acting_user_id": who}, json=body)

    def test_state_assignee_memo_and_handled_time(self):
        r = self.patch_alert("a1", {"state": "checking", "assignee": "u3", "memo": " 생산팀에 확인 요청\t했습니다 "})
        self.assertEqual(r.status_code, 200, r.text)
        a = r.json()["alert"]
        self.assertEqual({k: a[k] for k in ("state", "assignee", "memo", "handled_at", "updated_at", "updated_by")},
                         {"state": "checking", "assignee": "u3", "memo": "생산팀에 확인 요청했습니다", "handled_at": "",
                          "updated_at": "2026-12-03T15:30:00", "updated_by": "u3"})
        a = self.patch_alert("a1", {"state": "done"}, who="").json()["alert"]   # 담당자 · 메모는 그대로 / assignee and memo kept
        self.assertEqual([a["state"], a["assignee"], a["memo"], a["handled_at"], a["updated_by"]],
                         ["done", "u3", "생산팀에 확인 요청했습니다", "2026-12-03T15:30:00", "u6"])
        with patch.object(kst, "_clock", side_effect=lambda: NOW.replace(hour=7)):
            a = self.patch_alert("a1", {"state": "ignored", "memo": ""}).json()["alert"]
        self.assertEqual([a["state"], a["handled_at"], a["updated_at"], a["memo"]], ["ignored", "2026-12-03T15:30:00", "2026-12-03T16:30:00", ""])   # 닫힌 채면 처리 시각 유지 / kept
        a = self.patch_alert("a1", {"state": "new", "assignee": ""}).json()["alert"]
        self.assertEqual([a["state"], a["handled_at"], a["assignee"]], ["new", "", ""])
        counts = self.get("/api/agent-platform/alerts", "3").json()["counts"]
        self.assertEqual(counts, {"new": 4, "checking": 1, "done": 2, "ignored": 1, "total": 8})

    def test_bad_requests(self):
        for body, detail in (({"state": "closed"}, ops.BAD_STATE), ({}, ops.BAD_STATE), ({"state": "done", "assignee": "김민준"}, ops.BAD_ASSIGNEE),
                             ({"state": "done", "assignee": 3}, ops.BAD_ASSIGNEE), ({"state": "done", "memo": "가" * 301}, ops.LONG_MEMO),
                             ({"state": "done", "memo": 5}, ops.LONG_MEMO), ([], ops.BAD_ALERT_BODY)):
            r = self.patch_alert("a1", body)
            self.assertEqual((r.status_code, r.json()["detail"]), (422, detail), body)
        self.assertEqual(self.patch_alert("a1", {"state": "done", "memo": "가" * 300}).status_code, 200)
        for aid in ("zz9", "A1", "a1;drop"):
            r = self.patch_alert(aid, {"state": "done"})
            self.assertEqual((r.status_code, r.json()["detail"]), (404, ops.NO_ALERT), aid)


class RecordTests(OpsBase):
    def mine(self):
        return self.rows(seed=0)

    def newest(self, before):
        """before 다음에 생긴 줄 하나(시각이 고정이라 차례로 못 찾는다) / the one row added after before (the clock is fixed)"""
        [row] = [r for r in self.mine() if r["id"] not in before]
        return row

    def assert_private(self):
        """요청 글 · 도구 입력 · 답 · 승인 id 원문이 어느 표에도 없다 / no request text, inputs, answers or raw approval ids anywhere"""
        with ops._tx() as c:
            dump = json.dumps([dict(r) for t in ("aplat_runs", "aplat_run_confirms") for r in c.execute(f"SELECT * FROM {t}").fetchall()],
                              ensure_ascii=False)
        for text in (SECRET_TEXT, "WEB-7777-777", "다온전자", "확인했습니다", "등록했습니다", *getattr(self, "tokens", [])):
            self.assertNotIn(text, dump)

    def test_chat_and_screen_turns_are_recorded_test_and_unnamed_are_not(self):
        self.clear_runs()
        fake = scripted({"calls": [call("order_read", orderId="WEB-7777-777")], "text": ""}, {"calls": [], "text": "확인했습니다."})
        r = self.chat(self.run_body(), fake)
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("agent_id", "agent_name", "who", "via", "result", "calls", "confirms", "approved", "rejected",
                                              "note", "seed")},
                         {"agent_id": "ship-check", "agent_name": "출하 준비 점검", "who": "u1", "via": "chat", "result": "ok", "calls": 1,
                          "confirms": 0, "approved": 0, "rejected": 0, "note": "", "seed": 0})
        self.assertEqual([x[:3] for x in json.loads(row["tools"])], [["order.read", "웹 주문 조회", "ok"]])
        self.assertTrue(row["id"].startswith("RUN-1203-"))
        self.assertEqual(row["started"], "2026-12-03T15:30:00")
        # 실행 화면(output_example) = screen / the run screen
        fake = scripted({"calls": [], "text": '{"order": {"id": "WEB-1"}}'})
        r = self.chat(self.run_body(who="3", output_example={"order": {"id": "WEB-1203-005"}}), fake)
        self.assertEqual(events(r.text)[-1][0], "done")
        screen_row = self.newest({row["id"]})
        self.assertEqual([screen_row["via"], screen_row["who"], screen_row["result"]], ["screen", "u3", "ok"])
        # 시험 대화 · agent_id 없는 run 은 남기지 않는다 / test chats and run requests without agent_id are not recorded
        self.chat(self.run_body(who="2", mode="test"), scripted({"calls": [], "text": "시험"}))
        body = self.run_body()
        del body["agent_id"]
        self.chat(body, scripted({"calls": [], "text": "이름 없음"}))
        self.assertEqual(len(self.mine()), 2)
        # 걸이가 꺼져 있으면 아무것도 / nothing with the hook off
        rt.RUN_LEDGER = None
        self.chat(self.run_body(), scripted({"calls": [], "text": "꺼짐"}))
        self.assertEqual(len(self.mine()), 2)
        self.assert_private()

    def confirm_turn(self, who="1"):
        fake = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""})
        ev = events(self.chat(self.run_body(who=who), fake).text)
        [token] = [d["id"] for k, d in ev if k == "confirm"]
        self.tokens = getattr(self, "tokens", []) + [token]
        return token

    def test_confirm_then_approve_continues_the_same_run(self):
        self.clear_runs()
        token = self.confirm_turn()
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("result", "note", "calls", "confirms", "approved", "rejected")},
                         {"result": "confirm", "note": ops.NOTE["confirm"], "calls": 0, "confirms": 1, "approved": 0, "rejected": 0})
        self.assertEqual(json.loads(row["tools"]), [["salesorder.create", "판매 주문 등록", "confirm", 0]])
        with ops._tx() as c:
            [card] = [dict(r) for r in c.execute("SELECT * FROM aplat_run_confirms").fetchall()]
        self.assertEqual({k: card[k] for k in ("run_id", "who", "code", "name", "decision")},
                         {"run_id": row["id"], "who": "u1", "code": "salesorder.create", "name": "판매 주문 등록", "decision": ""})
        self.assertEqual(card["token"], ops._hash(token))
        # 승인 → 같은 줄 / approve → the same row
        ev = events(self.chat(self.run_body(message="", approvals=[token]), scripted({"calls": [], "text": "등록했습니다."})).text)
        self.assertEqual(ev[-1][0], "done")
        [again] = self.mine()
        self.assertEqual({k: again[k] for k in ("id", "started", "result", "note", "calls", "confirms", "approved", "rejected")},
                         {"id": row["id"], "started": row["started"], "result": "ok", "note": "", "calls": 1, "confirms": 1, "approved": 1,
                          "rejected": 0})
        self.assertGreaterEqual(again["ms"], row["ms"])
        self.assertEqual([x[2] for x in json.loads(again["tools"])], ["confirm", "ok"])
        with ops._tx() as c:
            self.assertEqual(c.execute("SELECT decision FROM aplat_run_confirms").fetchone()["decision"], "approved")
        d = self.get("/api/agent-platform/ops", "3").json()
        self.assertEqual({k: d["agents"][0][k] for k in ("agent_id", "runs", "ok", "confirms", "approved", "rejected", "pending", "people")},
                         {"agent_id": "ship-check", "runs": 1, "ok": 1, "confirms": 1, "approved": 1, "rejected": 0, "pending": 0, "people": 1})
        self.assert_private()

    def test_reject_by_the_receiver_only_cancels_the_run(self):
        self.clear_runs()
        token = self.confirm_turn()
        rej = lambda who, ids: self.client.post("/api/agent-platform/runs/reject", params={"acting_user_id": who}, json={"ids": ids})  # noqa: E731
        self.assertEqual(rej("2", [token]).json(), {"ok": True, "updated": 0})   # 남의 카드 / someone else's card
        self.assertEqual(rej("1", ["모르는 승인 id"]).json(), {"ok": True, "updated": 0})
        self.assertEqual(self.mine()[0]["result"], "confirm")
        self.assertEqual(rej("1", [token, token]).json(), {"ok": True, "updated": 1})
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("result", "note", "confirms", "approved", "rejected")},
                         {"result": "cancel", "note": ops.NOTE["rejected"], "confirms": 1, "approved": 0, "rejected": 1})
        self.assertEqual(rej("1", [token]).json()["updated"], 0)                  # 한 번만 / once
        for body in ({}, {"ids": []}, {"ids": "x"}, {"ids": [1]}, {"ids": ["x"] * 11}, {"ids": ["x" * (rt.MAX_APPROVAL_ID + 1)]}):
            r = self.client.post("/api/agent-platform/runs/reject", params={"acting_user_id": "1"}, json=body)
            self.assertEqual((r.status_code, r.json()["detail"]), (422, ops.BAD_IDS), body)
        self.assert_private()

    def test_two_cards_one_rejected_one_approved(self):
        self.clear_runs()
        fake = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5),
                                   call("salesorder_create", customer="다온전자", sku="SSD-512", quantity=2)], "text": ""})
        ev = events(self.chat(self.run_body(), fake).text)
        t1, t2 = [d["id"] for k, d in ev if k == "confirm"]
        self.tokens = [t1, t2]
        self.client.post("/api/agent-platform/runs/reject", params={"acting_user_id": "1"}, json={"ids": [t2]})
        self.assertEqual([self.mine()[0]["result"], self.mine()[0]["rejected"]], ["confirm", 1])   # 하나는 아직 대기 / one still waiting
        self.chat(self.run_body(message="", approvals=[t1]), scripted({"calls": [], "text": "한 건 등록했습니다."}))
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("result", "confirms", "approved", "rejected", "calls")},
                         {"result": "ok", "confirms": 2, "approved": 1, "rejected": 1, "calls": 1})

    def test_builtin_denial_is_recorded(self):
        self.clear_runs()
        body = self.run_body(agent_id="demand", agent={"name": "영업 수요 예측", "tools": []})   # 실행 사용자 u1 은 허용 밖 / u1 is not allowed
        r = self.chat(body, scripted())
        self.assertEqual(r.status_code, 403)
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("agent_id", "agent_name", "who", "via", "result", "ms", "calls")},
                         {"agent_id": "demand", "agent_name": "영업 수요 예측", "who": "u1", "via": "chat", "result": "denied", "ms": 0, "calls": 0})
        self.assertEqual(row["note"], r.json()["detail"][:ops.MAX_NOTE])
        self.assertIn("실행 허용 사용자가 아닙니다", row["note"])

    def test_wrapper_outcomes(self):
        self.clear_runs()

        def fails(exc):
            def job(emit, cancel):
                emit("tool_call", {"id": "c1", "code": "order.read", "name": "웹 주문 조회", "args": {"orderId": SECRET_TEXT}, "state": "run"})
                emit("tool_result", {"id": "c1", "ok": False, "summary": "오류", "preview": SECRET_TEXT, "source": "sample", "ms": 7})
                raise exc
            return job
        cases = ((rt.Cancelled(), "cancel", ops.NOTE["stopped"]), (rt.TurnError("x", rt.RESULT_INVALID), "error", ops.NOTE["result_invalid"]),
                 (rt.TurnError("이유 " + SECRET_TEXT, rt.RESULT_UNAVAILABLE), "error", ops.NOTE["result_unavailable"]),
                 (RuntimeError(SECRET_TEXT), "error", ops.NOTE["model_down"]))
        for exc, result, note in cases:
            before = {r["id"] for r in self.mine()}
            job = ops.LEDGER.turn(fails(exc), role="admin", agent_id="web-order", agent_name="웹 주문 자동화", via="chat", approvals=[])
            with self.assertRaises(type(exc)):
                job(lambda k, d: None, lambda: False)
            row = self.newest(before)
            self.assertEqual([row["result"], row["note"], row["calls"], json.loads(row["tools"])[0][2:], row["who"]],
                             [result, note, 1, ["error", 7], "u3"], exc)
        for stopped in ("rounds", "calls", "budget", "end"):
            before = {r["id"] for r in self.mine()}
            job = ops.LEDGER.turn(lambda emit, cancel, s=stopped: {"stopped": s}, role="runner", agent_id="web-order", agent_name="x",
                                  via="screen", approvals=[])
            job(lambda k, d: None, lambda: False)
            row = self.newest(before)
            self.assertEqual([row["result"], row["note"]], ["ok", ""] if stopped == "end" else ["error", ops.NOTE[stopped]], stopped)
        # 모양이 다른 id 는 기록하지 않는다(같은 job 을 돌려준다) / ids of another shape are not recorded
        job = lambda emit, cancel: {"stopped": "end"}  # noqa: E731
        self.assertIs(ops.LEDGER.turn(job, role="runner", agent_id="Bad Id", agent_name="x", via="chat", approvals=[]), job)
        self.assertEqual(len(self.mine()), 8)
        self.assert_private()

    def test_home_orchestrator_nested_calls(self):
        self.clear_runs()
        entry = {"id": "ship-check", **copy.deepcopy(SHIP)}
        body = {"acting_user_id": "3", "message": SECRET_TEXT, "agents": [entry], "target_agent_id": "ship-check"}
        fake = scripted({"calls": [call("order_read", orderId="WEB-7777-777")], "text": ""}, {"calls": [], "text": "확인했습니다."})
        with patch.object(rt.llm, "generate_calls", fake):
            r = self.client.post("/api/agent-platform/orchestrate", json=body)
        self.assertEqual(events(r.text)[-1][0], "done")
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("agent_id", "who", "via", "result", "calls", "confirms", "note")},
                         {"agent_id": "ship-check", "who": "u3", "via": "home", "result": "ok", "calls": 1, "confirms": 0, "note": ""})
        # 쓰기 = handoff: 카드 없음 · 결과 ok · 사유 넘김 / a write hands off: no card, ok, the handoff note
        before = {row["id"]}
        fake = scripted({"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=5)], "text": ""})
        with patch.object(rt.llm, "generate_calls", fake):
            ev = events(self.client.post("/api/agent-platform/orchestrate", json=body).text)
        self.assertIn("handoff", [k for k, _ in ev])
        row = self.newest(before)
        self.assertEqual([row["result"], row["note"], row["confirms"], [x[2] for x in json.loads(row["tools"])]],
                         ["ok", ops.NOTE["handoff"], 0, ["confirm"]])
        with ops._tx() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) AS n FROM aplat_run_confirms").fetchone()["n"], 0)
        self.assert_private()


class GateTests(OpsBase):
    """직접 만든 에이전트 실행 관문(2026-12-05) / the custom-agent run gate"""

    def set_rec(self, agent_id, **over):
        with store._tx() as conn:   # noqa: SLF001 - 시험에서 저장된 기록을 바꾼다 / the test edits the stored record
            rec = store._get(conn, agent_id)  # noqa: SLF001
            rec.update(over)
            store._save(conn, rec)  # noqa: SLF001

    def mine(self):
        return self.rows(seed=0)

    def orchestrate(self, body, fake=boom):
        with patch.object(rt.llm, "generate_calls", fake):
            return self.client.post("/api/agent-platform/orchestrate", json=body)

    def test_agent_chat_run_checks_custom_agents_against_the_store(self):
        self.clear_runs()
        bank = {"name": "은행 입금 대사", "tools": []}
        cases = [
            (self.run_body(who="3", agent_id="bank-recon", agent=bank), store.RUN_NOT_PUBLISHED.format(name="은행 입금 대사"), "u3"),   # 관리자도 / admins too
            (self.run_body(who="1", agent_id="bank-recon", agent={"name": "요청 이름", "tools": []}), store.RUN_NOT_ALLOWED.format(name="요청 이름"), "u1"),
            (self.run_body(who="3", agent_id="no-such-agent"), store.RUN_UNKNOWN, "u3"),
        ]
        self.set_rec("ship-check", allowed=["u2", "u3"])                                       # 실행 사용자 u1 을 뺀다 / u1 removed
        cases.append((self.run_body(who="1"), store.RUN_NOT_ALLOWED.format(name="출하 준비 점검"), "u1"))
        for body, detail, who in cases:
            r = self.chat(body, boom)                                                          # 모델을 부르지 않는다 / no model call
            self.assertEqual((r.status_code, r.json()["detail"]), (403, detail), body["agent_id"])
            row = self.mine()[0] if len(self.mine()) == 1 else next(x for x in self.mine() if x["note"] == detail and x["who"] == who)
            self.assertEqual({k: row[k] for k in ("agent_id", "who", "via", "result", "ms", "calls")},
                             {"agent_id": body["agent_id"], "who": who, "via": "chat", "result": "denied", "ms": 0, "calls": 0})
        self.set_rec("ship-check", allowed=["u1", "u2", "u3"], status="중지")                 # 중지 = 관리자도 막힘 / stopped blocks admins too
        r = self.chat(self.run_body(who="3", output_example={"order": {"id": "x"}}), boom)
        self.assertEqual((r.status_code, r.json()["detail"]), (403, store.RUN_NOT_ACTIVE.format(name="출하 준비 점검", status="중지")))
        self.assertEqual([x for x in self.mine() if x["via"] == "screen"][0]["result"], "denied")
        self.assertEqual(len(self.mine()), 5)
        # 다시 활동 중 · 허용 = 실행, 시험 대화는 보지 않는다(개발자 자기 초안) / active and allowed runs; test chats are not checked
        self.set_rec("ship-check", status="활동 중")
        r = self.chat(self.run_body(who="1"), scripted({"calls": [], "text": "확인했습니다."}))
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))
        r = self.chat(self.run_body(who="2", mode="test", agent_id="bank-recon", agent=bank), scripted({"calls": [], "text": "시험 답"}))
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))
        self.assertEqual([x["result"] for x in self.mine()].count("ok"), 1)                    # 시험 대화는 기록 없음 / no row for the test chat
        # 화면 runBlock 과 같은 규칙: 빈 허용 목록 = 아무도 / the page's rule: an empty list allows nobody
        self.set_rec("ship-check", allowed=[])
        self.assertEqual(store.run_block("ship-check", "operator", "x"), store.RUN_NOT_ALLOWED.format(name="출하 준비 점검"))
        self.assertEqual(store.run_block("web-order", "runner", "x"), "")                      # 기본 제공은 그쪽 관문 / built-ins have their own gate
        with patch.object(store, "_get", side_effect=RuntimeError("disk")), self.assertLogs(store.logger, "WARNING"):
            self.assertEqual(store.run_block("ship-check", "operator", "x"), store.RUN_CHECK_FAILED)   # 읽기 실패 = 막음 / fail closed

    def test_orchestrator_leaves_out_or_refuses_blocked_custom_agents(self):
        self.clear_runs()
        ship = {"id": "ship-check", **copy.deepcopy(SHIP)}
        bank = {"id": "bank-recon", "name": "은행 입금 대사", "purpose": "은행 일일 입금 내역을 조회합니다.", "tools": []}
        base = {"acting_user_id": "3", "message": SECRET_TEXT}
        # 하나뿐 = 바로 부르기 → 403 + 한 줄(home) / the only agent is a direct pick
        r = self.orchestrate({**base, "agents": [bank]})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, store.RUN_NOT_PUBLISHED.format(name="은행 입금 대사")))
        [row] = self.mine()
        self.assertEqual({k: row[k] for k in ("agent_id", "agent_name", "who", "via", "result")},
                         {"agent_id": "bank-recon", "agent_name": "은행 입금 대사", "who": "u3", "via": "home", "result": "denied"})
        # @지정이 막힌 에이전트 / an @-pick of a blocked agent
        r = self.orchestrate({**base, "agents": [ship, bank], "target_agent_id": "bank-recon"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(len(self.mine()), 2)
        # 여럿 가운데 막힌 것은 고르기 목록에서 빠진다(기록 없음) / blocked ones leave the routing list (no row)
        offered = []

        def fake(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
            offered.append([d["name"] for d in tools or []])
            return {"calls": [], "text": "바로 답합니다."}
        demand = {"id": "demand", "name": "영업 수요 예측", "purpose": "품목별 수요를 전망합니다.", "tools": []}   # 기본 제공 = 이 관문 밖 / a built-in, outside this gate
        r = self.orchestrate({**base, "agents": [ship, demand, bank]}, fake)
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))
        self.assertEqual(offered, [["ask_ship_check", "ask_demand", "finish"]])
        self.assertEqual(len(self.mine()), 2)
        # 모두 막히면 403(기록 없음) / all blocked: 403, no row
        self.set_rec("ship-check", status="중지")
        r = self.orchestrate({**base, "agents": [ship, bank]})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, orch.NO_RUNNABLE))
        self.assertEqual(len(self.mine()), 2)
        # 걸이가 꺼져 있으면 종전대로(확인하지 않음) / with the hook off nothing is checked, as before
        rt.RUN_GATE = None
        r = self.orchestrate({**base, "agents": [bank]}, scripted({"calls": [], "text": "입금 3건"}))
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))


    def test_orchestrator_applies_the_built_in_check_at_home(self):
        """홈의 기본 제공 에이전트 = agent-chat 이 403 을 주는 판정 그대로(같은 스위치) / built-ins at home use the agent-chat 403 check"""
        self.clear_runs()
        demand = {"id": "demand", "name": "영업 수요 예측", "purpose": "품목별 수요를 전망합니다.", "tools": []}   # 허용 u2 · u3 · u6 / allowed
        web = {"id": "web-order", "name": "웹 주문 자동화", "purpose": "웹 주문을 점검합니다.", "tools": []}       # 허용 u1 · u2 · u3 · u6 / allowed
        ship = {"id": "ship-check", **copy.deepcopy(SHIP)}
        base = {"acting_user_id": "1", "message": SECRET_TEXT}                                              # 실행 사용자 u1 / a runner
        denied = "영업 수요 예측 에이전트의 실행 허용 사용자가 아닙니다. 고객사 관리자에게 실행 허용을 요청하세요."
        # 하나뿐 = 바로 부르기 → agent-chat 과 같은 403 + 한 줄(경로 home) / the only agent: the same 403 as agent-chat plus a row
        r = self.orchestrate({**base, "agents": [demand]})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, denied))
        chat = self.chat(self.run_body(who="1", agent_id="demand", agent={"name": "영업 수요 예측", "tools": []}), boom)
        self.assertEqual((chat.status_code, chat.json()["detail"]), (403, denied))                   # 같은 판정 / the same check
        self.assertEqual(sorted((x["via"], x["result"], x["who"], x["agent_id"], x["note"]) for x in self.mine()),
                         [("chat", "denied", "u1", "demand", denied), ("home", "denied", "u1", "demand", denied)])
        # @지정 → 403 + 한 줄 / an @-pick
        r = self.orchestrate({**base, "agents": [web, demand], "target_agent_id": "demand"})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, denied))
        self.assertEqual(len(self.mine()), 3)
        # 여럿 가운데 막힌 기본 제공은 고르기 목록에서 빠진다(기록 없음) / a blocked built-in leaves the routing list (no row)
        offered = []

        def fake(msgs, system=None, tools=None, tier="main", models=None, thinking=None):
            offered.append([d["name"] for d in tools or []])
            return {"calls": [], "text": "바로 답합니다."}
        r = self.orchestrate({**base, "agents": [web, ship, demand]}, fake)
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))
        self.assertEqual(offered, [["ask_web_order", "ask_ship_check", "finish"]])
        self.assertEqual(len(self.mine()), 3)
        # 허용 사용자에서 빠진 기본 제공 + 막힌 기본 제공 = 남는 것 없음 403(기록 없음) / nothing runnable left
        self.set_rec("web-order", allowed=["u2"])
        r = self.orchestrate({**base, "agents": [web, demand]})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, orch.NO_RUNNABLE))
        self.assertEqual(len(self.mine()), 3)
        # 걸이가 꺼져 있으면(기본) 종전대로 모의로 돈다 / with the gate off (the default) it still runs as a mock, as before
        rt.RUN_GATE = None
        r = self.orchestrate({**base, "agents": [demand]}, scripted({"calls": [], "text": "수요 전망입니다."}))
        self.assertEqual((r.status_code, events(r.text)[-1][0]), (200, "done"))


class ResetTests(OpsBase):
    def test_operator_reset_restores_the_seeds(self):
        seeds = len(self.rows())
        self.put("REAL1", "2026-12-03T10:00:00")
        self.client.patch("/api/agent-platform/alerts/a2", params={"acting_user_id": "3"}, json={"state": "done", "memo": "끝"})
        r = self.client.post("/api/agent-platform/ops/reset", params={"acting_user_id": ""})
        self.assertEqual(r.json(), {"ok": True, "runs": seeds, "alerts": 8})
        runs = self.rows()
        self.assertEqual([len(runs), all(x["seed"] == 1 for x in runs), "REAL1" in {x["id"] for x in runs}], [seeds, True, False])
        a2 = next(a for a in self.get("/api/agent-platform/alerts", "").json()["alerts"] if a["id"] == "a2")
        self.assertEqual([a2["state"], a2["memo"]], ["new", ""])


if __name__ == "__main__":
    unittest.main()
