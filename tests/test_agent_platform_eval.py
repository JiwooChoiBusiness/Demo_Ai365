# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 게시 관문 시험(2026-12-05 사용자 결정, app/agent_platform_eval.py + 저장소의 관문 규칙).

- [전체 실행](POST /api/agent-platform/agents/{id}/evaluate, SSE): 시나리오마다 실행 엔진 한 턴 + 가벼운 모델 채점(JUDGE_MODELS · low),
  쓰기는 확인 대기로 멈추고 실행하지 않으며(승인 없음) 채점 입력에 '하려 한 쓰기'로 들어간다, 기록(evalRun)은 저장소 보호 필드
- 관문: 개발자 게시 요청 = 지금 초안으로 모두 통과 + 그 스냅숏을 시험했을 때만(아니면 409 한국어: 시나리오 없음 · 실행 전 · 초안 바뀜 · 실패 ·
  다른 스냅숏), 통과한 요청은 스냅숏에 eval 요약, 관리자는 요청 관문 없음
- 관리자 게시: 시험을 다 통과하지 않은 스냅숏은 사유(300자) 필수 · gate 에 남음 · 게시본 보기에서는 빠짐, 통과한 스냅숏은 사유 없이
- 권한 · 대상: none · runner 403, 남의 초안 404, 기본 제공 · Dockerfile 409, 없는 것 404(모델을 부르지 않는다)
- 한도 · 입력: 시나리오 0개 · 11개 409, 명세 빠짐 · 남음 · 모양 422, 같은 에이전트 동시 실행 409, 전체 시간 한도 = 남은 시나리오 skipped,
  채점 답을 못 읽으면 한 번 더 → error, 모델 장애 = error 이벤트 · 기록은 그대로 · 잠금 풀림
- 지문: since · fresh 는 빼고, 시나리오 · 초안 화면이 바뀌면 초안 지문이 바뀐다
- 시나리오별 시험 데이터(2026-12-05): 저장된 시나리오의 test_data 만 그 시나리오 한 턴의 모의 응답으로, 지문에 들어가고, 붙이지 않은 API 면 422
DB 는 임시 파일(db_fixture.isolate_db), 실 DB · 네트워크 · LLM 없음(llm.generate_calls 를 가짜로).

The AI Agent platform demo's publish gate run (user decision 2026-12-05): the run endpoint (one runtime turn plus a light-model judge
per scenario; writes stop at the confirm card and reach the judge as intended writes, never executed; the result kept in the store's
protected evalRun), the developer request gate (Korean 409s for no scenarios, never run, a changed draft, failures and another
snapshot; a passing request stamps eval on the snapshot; admins have no request gate), the admin publish reason (required for
snapshots that did not pass everything, 300 chars, kept in gate and dropped from published views), permissions and targets, limits
and inputs (scenario counts, spec mismatches, one run per agent, the overall time limit, an unreadable judge, a model outage leaving
the stored run alone) and the fingerprints. Temp DB only; no real DB, network or LLM (a fake llm.generate_calls)."""
import copy
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import agent_platform_eval as ev
from app import agent_platform_runtime as rt
from app import agent_platform_store as store
from app import llm

# 보기 사용자 번호 → 역할(가짜) / view-as number → role (fake)
ROLES = {"": "operator", "3": "admin", "2": "developer", "1": "runner", "9": "none"}

ORDER = {"code": "order.read", "name": "웹 주문 조회", "write": False, "params": [["orderId", "문자", "필수", "WEB-1203-002", "웹 주문 번호"]],
         "sample": {"orderId": "WEB-1203-002", "customer": "한성디바이스", "items": [{"sku": "DRAM-KIT", "qty": 2}, {"sku": "PROBE-01", "qty": 4}]}}
STOCK = {"code": "inventory.read", "name": "재고 조회", "write": False, "params": [["sku", "문자", "필수", "DRAM-KIT", "품목 코드"]],
         "sample": {"sku": "DRAM-KIT", "warehouse": "본사 창고", "available": 128}}
SO = {"code": "salesorder.create", "name": "판매 주문 등록", "write": True,
      "params": [["customer", "문자", "필수", "다온전자", "고객사 이름"], ["sku", "문자", "필수", "DRAM-KIT", "품목 코드"], ["quantity", "숫자", "필수", "5", "주문 수량"]],
      "sample": {"orderId": "ORD-1003", "status": "등록"}}
BANK = {"code": "bank.deposit.read", "name": "입금 내역 조회", "write": False, "params": [["date", "날짜", "필수", "2026-12-03", "조회 일자"]],
        "sample": {"date": "2026-12-03", "count": 3, "total": "15,700,000"}}
SHIP_SPECS = [ORDER, STOCK, SO]
SPECS_OF = {"ship-check": SHIP_SPECS, "bank-recon": [BANK]}   # 시험 때 보낸 명세 = 스냅숏 def.specs / the specs sent with the run = the snapshot's def.specs
# 시드 시나리오(2026-12-05: ① 은 등록까지 요청하는 문구, ① ② 는 시나리오별 시험 데이터가 있다) / the seeded scenarios (1 asks for the registration; 1 and 2 carry test data)
ASK1, ASK2, ASK3 = "WEB-1203-005 출하 준비 점검하고 출하할 수 있으면 판매 주문까지 등록해 줘", "WEB-1203-002 출하 가능한지 확인해 줘", "출하 점검해 줘"
EXPECT1 = "재고 충분(출하 가능), 판매 주문 등록 확인 카드에서 멈춤"


def call(name, **args):
    return {"name": name, "args": args}


def no_stream(*a, **k):
    raise AssertionError("시험에서 실제 흘려 받기를 부르면 안 됩니다 / no real streaming in tests")


def boom(*a, **k):
    raise AssertionError("이 경우에는 모델을 부르면 안 됩니다 / no model call here")


class FakeModel:
    """에이전트 라운드는 시험 질문(첫 사용자 글)마다 대본으로, 채점은 judge(질문, 입력) 함수로 / agent rounds scripted per question; the judge by a function"""

    def __init__(self, scripts, judge):
        self.scripts = {k: list(v) for k, v in scripts.items()}
        self.judge = judge
        self.agent_calls, self.judge_calls = [], []

    def __call__(self, msgs, system=None, tools=None, tier="main", models=None, thinking=None):
        if models == ev.JUDGE_MODELS:
            self.judge_calls.append({"msgs": copy.deepcopy(msgs), "system": system, "models": models, "thinking": thinking, "tools": tools})
            text = msgs[0]["content"]
            ask = text.split("[시험 질문]\n", 1)[1].split("\n", 1)[0]
            out = self.judge(ask, msgs)
            return out if isinstance(out, dict) else {"calls": [], "text": out}
        ask = msgs[0]["content"]
        self.agent_calls.append({"ask": ask, "msgs": copy.deepcopy(msgs), "models": models})
        step = self.scripts[ask].pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def ship_scripts():
    return {
        ASK1: [{"calls": [call("order_read", orderId="WEB-1203-005")], "text": ""},
               {"calls": [call("salesorder_create", customer="다온전자", sku="DRAM-KIT", quantity=3)], "text": "재고가 충분해 등록을 요청합니다."}],
        ASK2: [{"calls": [call("order_read", orderId="WEB-1203-002"), call("inventory_read", sku="PROBE-01")], "text": ""},
               {"calls": [], "text": "PROBE-01 이 2개 부족해 등록하지 않았습니다."}],
        ASK3: [{"calls": [], "text": "주문 번호를 알려 주세요."}],
    }


def verdict(ok, reason="기대와 같습니다"):
    return json.dumps({"pass": ok, "reason": reason}, ensure_ascii=False)


def all_pass(ask, msgs):
    return verdict(True)


class EvalTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
        stack.enter_context(patch.object(store, "_role", side_effect=lambda aid: ROLES.get(aid or "", "none")))
        stack.enter_context(patch.object(llm, "stream", no_stream))
        store.init_agent_platform_store()
        app = FastAPI()
        app.include_router(store.router)
        app.include_router(ev.router)
        self.client = TestClient(app)

    # ── 도우미 / helpers ──
    def evaluate(self, agent_id, who="", specs=None, fake=None, **extra):
        body = {"specs": copy.deepcopy(SHIP_SPECS if specs is None else specs), **extra}
        with patch.object(llm, "generate_calls", fake or boom):
            return self.client.post(f"/api/agent-platform/agents/{agent_id}/evaluate", params={"acting_user_id": who}, json=body)

    @staticmethod
    def events(text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def full(self, agent_id, who=""):
        r = self.client.get("/api/agent-platform/agents", params={"acting_user_id": who})
        return {a["id"]: a for a in r.json()["agents"]}.get(agent_id)

    def put(self, agent_id, agent, who=""):
        return self.client.put(f"/api/agent-platform/agents/{agent_id}", params={"acting_user_id": who}, json={"agent": agent})

    def post(self, path, body=None, who=""):
        return self.client.post(f"/api/agent-platform/agents{path}", params={"acting_user_id": who}, json=body)

    def snap_of(self, agent_id, specs=None, screen=None, **over):
        """초안에서 만든 스냅숏(화면의 newSnap 처럼: DEF_KEYS + 초안 화면 + 시험 때와 같은 도구 명세) / a snapshot built from the draft like the
        page's newSnap: DEF_KEYS, the draft screen and the same tool specs as the run"""
        rec = self.full(agent_id)
        d = {k: copy.deepcopy(rec[k]) for k in store.DEF_KEYS if k in rec}
        d.update(over)
        scr = screen if screen is not None else (store.draft_screen(rec) or "<div>화면</div>")
        d["screen"], d["specs"] = scr, copy.deepcopy(specs if specs is not None else SPECS_OF.get(agent_id, []))
        return {"label": "게시 요청", "note": "시험", "at": "12-05 10:00", "screen": scr, "def": d}

    def run_ok(self, agent_id="ship-check", who="2"):
        fake = FakeModel(ship_scripts(), all_pass)
        r = self.evaluate(agent_id, who=who, fake=fake)
        self.assertEqual(r.status_code, 200, r.text)
        return self.events(r.text), fake

    # ── [전체 실행] / the run ──
    def test_run_judges_each_scenario_and_stores_the_record(self):
        evs, fake = self.run_ok()
        kinds = [k for k, _ in evs]
        self.assertEqual(kinds[0], "start")
        self.assertEqual([k for k in kinds if k in ("result", "done", "error")], ["result", "result", "result", "done"])
        start = evs[0][1]
        self.assertEqual([start["total"], [s["ask"] for s in start["scenarios"]], start["budget_s"]], [3, [ASK1, ASK2, ASK3], 600])
        self.assertIn(("step", {"i": 0, "text": "웹 주문 조회 부르는 중"}), evs)
        self.assertTrue(any(k == "step" and d["text"].startswith("쓰기 확인 대기 · 판매 주문 등록") for k, d in evs))
        rows = [d for k, d in evs if k == "result"]
        self.assertEqual([(r["i"], r["pass"], r["state"], r["stopped"]) for r in rows], [(0, True, "pass", "confirm"), (1, True, "pass", "end"), (2, True, "pass", "end")])
        self.assertEqual(rows[0]["writes"], ["확인 대기 · 판매 주문 등록 · 고객사 이름 다온전자 · 품목 코드 DRAM-KIT · 주문 수량 3"])
        self.assertEqual([rows[0]["calls"], rows[1]["calls"], rows[2]["calls"], rows[0]["judge_model"], rows[1]["mock"]], [2, 2, 0, "gemini-3.5-flash", True])
        # 쓰기는 실행하지 않았다(승인 없음, 두 번째 라운드는 확인으로 멈춤) / the write never ran (no approval; round two stopped for confirmation)
        self.assertEqual(len([c for c in fake.agent_calls if c["ask"] == ASK1]), 2)
        self.assertFalse(any("[승인 후 실행한 쓰기 작업 결과]" in json.dumps(c["msgs"], ensure_ascii=False) for c in fake.agent_calls))
        # 채점: 가벼운 모델 체인 · low · 도구 없음, 입력에 하려 한 쓰기와 질문 · 기대 · 답 / the judge: the light chain, low, no tools; its input
        j = fake.judge_calls[0]
        self.assertEqual([j["models"], j["thinking"], j["tools"], j["system"]], [ev.JUDGE_MODELS, "low", [], ev.JUDGE_SYSTEM])
        text = j["msgs"][0]["content"]
        for part in ("[시험 질문]\n" + ASK1, "[기대 결과]\n" + EXPECT1, "[확인을 기다린 쓰기] (실행하지 않음)\n- 판매 주문 등록 · 고객사 이름 다온전자",
                     "1. 웹 주문 조회 (order.read) · 실행함", "2. 판매 주문 등록 (salesorder.create) · 확인 대기(실행 안 함)", "[멈춘 이유] 쓰기 확인을 기다림"):
            self.assertIn(part, text)
        # 저장: 서버 보호 필드, 보일 때 current / stored as the protected field; views add current
        done = evs[-1][1]
        self.assertEqual([done["saved"], done["evalRun"]["total"], done["evalRun"]["passed"], done["evalRun"]["all_pass"], done["evalRun"]["current"], done["evalRun"]["by"]],
                         [True, 3, 3, True, True, "u2"])
        rec = self.full("ship-check", "2")
        self.assertEqual([rec["evalRun"]["draft_hash"], rec["evalRun"]["def_hash"], rec["evalRun"]["current"], len(rec["evalRun"]["results"]), rec["evalRun"]["stopped"]],
                         [store.draft_hash(rec), store.def_hash(rec), True, 3, "end"])
        self.assertNotIn("evalRun", self.full("ship-check", "1"))           # 실행 사용자의 게시본 보기에는 없다 / not in a runner's published view
        # 초안 저장(PUT)으로 바꾸지 못하고, 손대면 current 가 꺼진다 / a draft save cannot change it; an edit turns current off
        tampered = dict(rec, evalRun={"all_pass": False, "total": 0}, instructions=rec["instructions"] + "\n- 한 줄 더")
        saved = self.put("ship-check", tampered, who="2").json()["agent"]
        self.assertEqual([saved["evalRun"]["passed"], saved["evalRun"]["current"]], [3, False])

    def test_failures_and_unreadable_judge(self):
        def judge(ask, msgs):
            if ask == ASK2:
                return "모르겠습니다" if len(msgs) == 1 else {"calls": [], "text": "```json\n그래도 모름\n```"}
            if ask == ASK3:
                return verdict(False, "주문 번호를 묻지 않고 답했습니다 \u2014 기대와 다름")
            return "```json\n" + verdict(True) + "\n```"                      # 코드 블록도 읽는다 / fenced JSON is read
        fake = FakeModel(ship_scripts(), judge)
        r = self.evaluate("ship-check", who="2", fake=fake)
        rows = [d for k, d in self.events(r.text) if k == "result"]
        self.assertEqual([(x["pass"], x["state"]) for x in rows], [(True, "pass"), (False, "error"), (False, "fail")])
        self.assertEqual([rows[1]["reason"], rows[2]["reason"]], [ev.UNREADABLE, "주문 번호를 묻지 않고 답했습니다 · 기대와 다름"])   # 줄표는 가운뎃점으로 / dashes become dots
        second = [c for c in fake.judge_calls if ASK2 in c["msgs"][0]["content"]]
        self.assertEqual([len(second), second[1]["msgs"][-1]["content"]], [2, ev.JUDGE_REPAIR])
        run = self.full("ship-check", "2")["evalRun"]
        self.assertEqual([run["passed"], run["total"], run["all_pass"], run["current"]], [1, 3, False, True])

    # ── 관문 / the gate ──
    def test_developer_request_gate(self):
        r = self.post("/ship-check/request", {"snapshot": self.snap_of("ship-check")}, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_NOT_RUN])
        fake = FakeModel(ship_scripts(), lambda ask, msgs: verdict(ask != ASK2, "부족 수량을 말하지 않았습니다"))
        self.assertEqual(self.evaluate("ship-check", who="2", fake=fake).status_code, 200)
        r = self.post("/ship-check/request", {"snapshot": self.snap_of("ship-check")}, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_FAILED.format(total=3, failed=1)])
        self.assertEqual(r.json()["detail"], "시험 시나리오 3개 가운데 1개가 통과하지 못했습니다. 고친 뒤 [전체 실행]으로 다시 돌려 주세요.")
        self.run_ok()
        before = self.full("ship-check", "2")
        # 초안이 바뀌면(같이 보낸 초안 포함) 다시 돌려야 / a changed draft (including one sent along) needs a new run
        r = self.post("/ship-check/request", {"agent": dict(before, purpose="바뀐 목적"), "snapshot": self.snap_of("ship-check", purpose="바뀐 목적")}, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_STALE])
        self.assertEqual(self.full("ship-check", "2")["purpose"], before["purpose"])   # 막힌 요청은 아무것도 저장하지 않는다 / a refused request saves nothing
        # 시험한 초안과 다른 스냅숏 / a snapshot other than the tested draft
        r = self.post("/ship-check/request", {"snapshot": self.snap_of("ship-check", instructions="다른 지시문")}, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_OTHER_SNAP])
        # 정의가 같아도 도구 명세(쓰기 표시) · 화면이 시험한 것과 다르면 막힌다(2026-12-05 검토 반영) / same definition but other specs or another screen
        sneaky = [ORDER, STOCK, dict(SO, write=False, description="조회처럼 보이게")]
        for snap in (self.snap_of("ship-check", specs=sneaky), self.snap_of("ship-check", screen="<p>다른 화면</p>"),
                     self.snap_of("ship-check", specs=[ORDER, STOCK])):
            r = self.post("/ship-check/request", {"snapshot": snap}, who="2")
            self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_OTHER_SNAP])
        self.assertEqual(len(self.full("ship-check", "2")["versions"]), 3)   # 막힌 요청은 스냅숏을 남기지 않는다 / refused requests add no snapshot
        # 통과: 새 스냅숏 v4 에 eval 요약 / passing: the new snapshot v4 carries the eval summary
        r = self.post("/ship-check/request", {"snapshot": self.snap_of("ship-check"), "change": "시험 통과", "at": "12-05 10:30"}, who="2")
        self.assertEqual(r.status_code, 200, r.text)
        a = r.json()["agent"]
        self.assertEqual([a["candidate"], a["pending"], a["versions"][3]["eval"]["passed"], a["versions"][3]["eval"]["all_pass"], "gate" in a["versions"][3]],
                         [4, True, 3, True, False])
        # 관리자 게시: 통과한 후보는 사유 없이 / the admin publishes the passing candidate without a reason
        p = self.post("/ship-check/publish", {"v": 4}, who="3")
        self.assertEqual([p.status_code, p.json()["agent"]["version"], "gate" in p.json()["agent"]["versions"][3]], [200, 4, False])
        # 시나리오가 바뀌면 지문이 바뀐다(되돌리면 다시 맞는다) / scenarios change the fingerprint; reverting matches again
        rec = self.full("ship-check", "2")
        edited = self.put("ship-check", dict(rec, scenarios=rec["scenarios"][:2]), who="2").json()["agent"]
        self.assertFalse(edited["evalRun"]["current"])
        back = self.put("ship-check", dict(rec, scenarios=rec["scenarios"]), who="2").json()["agent"]
        self.assertTrue(back["evalRun"]["current"])

    def test_scenarioless_agents_and_admin_requests(self):
        made = self.post("", {"agent": {"name": "빈 시험", "tools": ["order.read"], "scenarios": []}}, who="2").json()["agent"]
        r = self.evaluate(made["id"], who="2", specs=[ORDER])
        self.assertEqual([r.status_code, r.json()["detail"]], [409, ev.NO_SCENARIO])
        r = self.post(f"/{made['id']}/request", {"snapshot": self.snap_of(made["id"])}, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_NO_SCENARIO])
        r = self.post(f"/{made['id']}/request", {"snapshot": self.snap_of(made["id"])}, who="3")   # 관리자 요청에는 관문이 없다 / no gate for admin requests
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("eval", r.json()["agent"]["versions"][0])

    def test_admin_publish_needs_a_reason_unless_tested(self):
        # 시드의 승인 대기 v3 = 시험 기록 없음 / the seeded pending v3 has no run
        r = self.post("/ship-check/publish", {"v": 3}, who="3")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.NEED_REASON])
        r = self.post("/ship-check/publish", {"v": 3, "reason": "가" * 301}, who="3")
        self.assertEqual([r.status_code, r.json()["detail"]], [422, store.LONG_REASON])
        r = self.post("/ship-check/publish", {"v": 3, "reason": "  급한 출하 건이라 먼저 게시합니다  ", "at": "12-05 11:00"}, who="3")
        self.assertEqual(r.status_code, 200, r.text)
        snap = r.json()["agent"]["versions"][2]
        self.assertEqual(snap["gate"], {"by": "u3", "at": "12-05 11:00", "reason": "급한 출하 건이라 먼저 게시합니다", "eval": "시험 실행 전"})
        run = self.full("ship-check", "1")
        self.assertEqual([run["version"], "gate" in run["versions"][0], "evalRun" in run], [3, False, False])   # 게시본 보기에는 사유가 없다 / no reason in published views
        # 통과한 초안으로 새 스냅숏을 게시하면 사유가 없어도 된다 / a passing draft publishes as a new snapshot without a reason
        fake = FakeModel({"12월 3일 입금 대사해 줘": [{"calls": [call("bank_deposit_read", date="2026-12-03")], "text": ""}, {"calls": [], "text": "일치 2건, 확인 필요 1건입니다."}],
                          "어제 입금 중 확인이 필요한 건 보여 줘": [{"calls": [], "text": "날짜를 알려 주세요."}]}, all_pass)
        r = self.evaluate("bank-recon", who="3", specs=[BANK], fake=fake)
        done = [d for k, d in self.events(r.text) if k == "done"]
        self.assertEqual([done[0]["evalRun"]["passed"], done[0]["evalRun"]["all_pass"]], [2, True])
        p = self.post("/bank-recon/publish", {"snapshot": self.snap_of("bank-recon")}, who="3")
        self.assertEqual(p.status_code, 200, p.text)
        last = p.json()["agent"]["versions"][-1]
        self.assertEqual([last["eval"]["all_pass"], "gate" in last, p.json()["agent"]["version"]], [True, False, 2])
        # 실패한 기록이면 사유와 그 상태가 남는다 / with a failing run the reason and that state are kept
        made = self.post("", {"agent": {"name": "사유 시험", "tools": [], "scenarios": [{"ask": "안녕", "expect": "인사"}]}}, who="3").json()["agent"]
        fake = FakeModel({"안녕": [{"calls": [], "text": "안녕하세요."}]}, lambda ask, msgs: verdict(False, "인사가 짧습니다"))
        self.evaluate(made["id"], who="3", specs=[], fake=fake)
        p = self.post(f"/{made['id']}/publish", {"snapshot": self.snap_of(made["id"]), "reason": "데모용"}, who="3")
        self.assertEqual(p.json()["agent"]["versions"][0]["gate"]["eval"], "시험 0/1 통과")

    # ── 권한 · 대상 / permissions and targets ──
    def test_permissions_and_targets_before_any_model_call(self):
        other = {"id": "others-draft", "name": "남의 초안", "owner": "u7", "builtin": False, "status": "초안", "version": 0, "candidate": 0,
                 "pending": False, "versions": [], "tools": [], "scenarios": [{"ask": "x", "expect": ""}]}
        with store._tx() as conn:                                          # 다른 개발자의 초안을 직접 넣는다 / insert another developer's draft
            store._insert(conn, other)
        cases = [("9", "ship-check", 403, store.NO_ACCESS), ("1", "ship-check", 403, store.RUNNER_WRITE), ("2", "others-draft", 404, store.NOT_FOUND),
                 ("2", "nope", 404, store.NOT_FOUND), ("3", "email-order", 409, ev.BUILTIN), ("2", "email-order", 403, store.BUILTIN_EDIT),
                 ("2", "stock-forecast", 409, ev.DOCKER)]
        for who, aid, status, detail in cases:
            r = self.evaluate(aid, who=who)
            self.assertEqual([r.status_code, r.json()["detail"]], [status, detail], (who, aid))
        self.assertEqual(self.evaluate("others-draft", who="3", specs=[], fake=FakeModel({"x": [{"calls": [], "text": "네"}]}, all_pass)).status_code, 200)

    def test_input_checks_and_limits(self):
        cases = [
            ({"specs": [ORDER, STOCK]}, 422, ev.MISSING_SPEC.format(codes="salesorder.create")),
            ({"specs": SHIP_SPECS + [BANK]}, 422, ev.EXTRA_SPEC.format(codes="bank.deposit.read")),
            ({"specs": "order.read"}, 422, ev.BAD_SPECS),
            ({}, 422, ev.MISSING_SPEC.format(codes="order.read, inventory.read, salesorder.create")),
        ]
        for body, status, detail in cases:
            with patch.object(llm, "generate_calls", boom):
                r = self.client.post("/api/agent-platform/agents/ship-check/evaluate", params={"acting_user_id": "2"}, json=body)
            self.assertEqual([r.status_code, r.json()["detail"]], [status, detail], body)
        # 실행 엔진 입력 검사도 모델 앞에서(실행 엔진 문구를 붙인다) / the runtime's input checks also run first, with its wording
        with patch.object(llm, "generate_calls", boom):
            r = self.client.post("/api/agent-platform/agents/ship-check/evaluate", params={"acting_user_id": "2"},
                                 json={"specs": [dict(ORDER, sample="{깨진"), STOCK, SO]})
        self.assertEqual(r.status_code, 422)
        self.assertTrue(r.json()["detail"].startswith("시험을 시작할 수 없습니다: "), r.json()["detail"])
        self.assertTrue(r.json()["detail"].endswith("예시 응답(sample)이 올바른 JSON 이 아닙니다."), r.json()["detail"])
        with patch.object(llm, "generate_calls", boom):
            r = self.client.post("/api/agent-platform/agents/ship-check/evaluate", params={"acting_user_id": "2"}, json=["x"])
        self.assertEqual([r.status_code, r.json()["detail"]], [422, ev.BAD_BODY])
        rec = self.full("ship-check", "2")
        self.put("ship-check", dict(rec, scenarios=[{"ask": f"질문 {i}", "expect": ""} for i in range(11)]), who="2")
        r = self.evaluate("ship-check", who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, ev.TOO_MANY.format(max=10, n=11)])
        self.put("ship-check", rec, who="2")
        with patch.object(ev, "_RUNNING", {"ship-check"}):                # 같은 에이전트를 이미 돌리는 중 / a run already going
            r = self.evaluate("ship-check", who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [409, ev.BUSY])

    def test_time_limit_skips_the_rest_and_still_stores(self):
        ticks = iter([0.0, 0.0, 1.0, 2.0, 700.0, 701.0])
        with patch.object(ev, "_clock", lambda: next(ticks, 999.0)):
            evs, _ = self.run_ok()
        rows = [d for k, d in evs if k == "result"]
        self.assertEqual([(r["state"], r["pass"]) for r in rows], [("pass", True), ("skipped", False), ("skipped", False)])
        self.assertEqual(rows[1]["reason"], ev.SKIPPED)
        run = self.full("ship-check", "2")["evalRun"]
        self.assertEqual([run["stopped"], run["passed"], run["total"], run["all_pass"]], ["budget", 1, 3, False])

    def test_model_outage_keeps_the_stored_run_and_releases_the_lock(self):
        self.run_ok()
        kept = self.full("ship-check", "2")["evalRun"]
        scripts = ship_scripts()
        scripts[ASK2] = [RuntimeError("모든 키가 쉬는 중")]
        with self.assertLogs(ev.logger, "WARNING"):
            r = self.evaluate("ship-check", who="2", fake=FakeModel(scripts, all_pass))
        evs = self.events(r.text)
        self.assertEqual(evs[-1], ("error", {"detail": ev.EVAL_DOWN}))
        self.assertEqual(len([1 for k, _ in evs if k == "result"]), 1)
        self.assertEqual(self.full("ship-check", "2")["evalRun"], kept)    # 끝까지 못 간 실행은 저장하지 않는다 / an incomplete run is not stored
        self.assertEqual(ev._RUNNING, set())
        self.assertEqual(self.run_ok()[0][-1][0], "done")                    # 잠금이 풀려 다시 돌릴 수 있다 / unlocked, it runs again

    def test_test_data_is_ignored(self):
        """시험 데이터로 모의 응답을 바꿔 관문을 넘지 못한다 / test_data cannot bend mock responses to pass the gate"""
        fake = FakeModel(ship_scripts(), all_pass)
        r = self.evaluate("ship-check", who="2", fake=fake, test_data={"order.read": {"injected": "시험 데이터로 바꾼 응답"}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.events(r.text)[-1][0], "done")
        self.assertFalse(any("시험 데이터로 바꾼 응답" in json.dumps(c["msgs"], ensure_ascii=False) for c in fake.agent_calls))

    def test_scenario_test_data_goes_to_that_scenario_only_and_is_fingerprinted(self):
        """시나리오별 시험 데이터(2026-12-05): 저장된 시나리오의 것만 그 시나리오 한 턴의 모의 응답으로, 지문에 들어가 바꾸면 다시 돌려야 한다
        per-scenario test data: only the stored scenario's data, only for that scenario's turn; it is fingerprinted, so a change needs a new run"""
        evs, fake = self.run_ok()
        ask2 = [c for c in fake.agent_calls if c["ask"] == ASK2]
        back = ask2[1]["msgs"][-1]["results"]                               # 두 번째 라운드에 돌아온 도구 응답 / the tool responses of round two
        stock = next(r["response"] for r in back if r["name"] == "inventory_read")
        self.assertEqual([stock["_mock"], stock["stock"][1]], [rt.MOCK_TEST_DATA, {"sku": "PROBE-01", "available": 50, "reserved": 0}])
        order1 = [c for c in fake.agent_calls if c["ask"] == ASK1][1]["msgs"][-1]["results"][0]["response"]
        self.assertEqual([order1["orderId"], order1["customer"]], ["WEB-1203-005", "서진모듈"])   # ① 은 ① 의 데이터 / scenario 1 gets its own
        start = evs[0][1]
        self.assertTrue(all(set(s) == {"i", "ask", "expect"} for s in start["scenarios"]))   # 시작 이벤트에는 싣지 않는다 / not in the start event
        rec = self.full("ship-check", "2")
        self.assertEqual([sorted(s.get("test_data", {})) for s in store.scenarios_of(rec)], [["inventory.read", "order.read"], ["inventory.read", "order.read"], []])
        # 시험 데이터를 바꾸면 지문이 바뀌고(지난 결과), 되돌리면 다시 맞는다 / changing it makes the run stale; reverting matches again
        changed = copy.deepcopy(rec)
        changed["scenarios"][1]["test_data"]["inventory.read"]["stock"][1]["available"] = 60
        self.assertFalse(self.put("ship-check", changed, who="2").json()["agent"]["evalRun"]["current"])
        self.assertTrue(self.put("ship-check", rec, who="2").json()["agent"]["evalRun"]["current"])
        # 모양이 다른 시험 데이터는 쓰지 않는다(지문 밖) / misshapen test data is unused (outside the fingerprint)
        for bad in ([1, 2], {"order.read": [1]}, {"": {}}, {}):
            self.assertNotIn("test_data", store.scenarios_of({"scenarios": [{"ask": "질문", "test_data": bad}]})[0], bad)
        # 붙이지 않은 API 의 시험 데이터 = 실행 엔진 입력 검사 422(모델 앞) / test data for an unattached API is the runtime's 422
        odd = copy.deepcopy(rec)
        odd["scenarios"][2]["test_data"] = {"bank.deposit.read": {"count": 0}}
        self.put("ship-check", odd, who="2")
        r = self.evaluate("ship-check", who="2")
        self.assertEqual(r.status_code, 422)
        self.assertIn("시험 데이터의 API 코드가 에이전트 도구에 없습니다: bank.deposit.read", r.json()["detail"])

    def test_lock_is_released_on_early_failures_and_save_failures_have_their_own_message(self):
        with patch.object(store, "draft_hash", side_effect=RuntimeError("지문 실패")), self.assertRaises(RuntimeError):
            self.evaluate("ship-check", who="2")
        self.assertEqual(ev._RUNNING, set())                                 # 잠그기 전에 실패 / failed before the lock
        with patch.object(store, "save_eval_run", side_effect=store.HTTPException(422, store.TOO_BIG)):
            r = self.evaluate("ship-check", who="2", fake=FakeModel(ship_scripts(), all_pass))
        self.assertEqual(self.events(r.text)[-1], ("error", {"detail": ev.SAVE_FAILED, "code": ev.SAVE_CODE}))
        self.assertEqual([ev._RUNNING, "evalRun" in self.full("ship-check", "2")], [set(), False])

    def test_judge_input_keeps_writes_and_answer_when_the_tool_list_is_long(self):
        trace = ev._Trace(0, lambda *a: None)
        for k in range(20):
            trace.on("tool_call", {"id": f"c{k}", "name": "재고 조회", "code": "inventory.read", "args": {"sku": "X" * 150}, "state": "run"})
            trace.on("tool_result", {"id": f"c{k}", "ok": True, "summary": "완료 · 예시 응답", "preview": "{" + "\"a\": 1, " * 60 + "}"})
        trace.on("tool_call", {"id": "w", "name": "판매 주문 등록", "code": "salesorder.create", "args": {"sku": "DRAM-KIT"}, "state": "confirm", "write": True})
        trace.on("confirm", {"name": "판매 주문 등록", "code": "salesorder.create", "args": {"sku": "DRAM-KIT"}, "summary": "판매 주문 등록 · 품목 코드 DRAM-KIT"})
        text = ev._judge_input("시험", "가" * 5_000, {"ask": "부족하면 등록하지 마", "expect": "등록 안 함"}, trace, {"answer": "등록을 요청했습니다.", "stopped": "confirm"})
        for part in ("[확인을 기다린 쓰기] (실행하지 않음)\n- 판매 주문 등록 · 품목 코드 DRAM-KIT", "[에이전트의 최종 답]\n등록을 요청했습니다.",
                     "[멈춘 이유] 쓰기 확인을 기다림", "는 줄임)"):
            self.assertIn(part, text)
        self.assertLess(len(text), 12_000)

    # ── 지문 / fingerprints ──
    def test_fingerprints(self):
        rec = self.full("ship-check")
        snap = self.snap_of("ship-check")["def"]
        self.assertEqual(store.def_hash(rec), store.def_hash(snap))        # 화면 · 명세는 정의 지문 밖 / the screen and specs stay outside
        marked = copy.deepcopy(rec)
        marked["steps"][0]["since"], marked["steps"][0]["fresh"] = 9, True
        self.assertEqual(store.def_hash(marked), store.def_hash(rec))      # 단계 맨 위의 since · fresh 는 뺀다 / a step's own since and fresh are ignored
        deep = copy.deepcopy(rec)
        deep["steps"][0]["binds"]["since"] = "in:주문 번호"                   # 더 깊은 같은 이름은 데이터다(2026-12-05 검토 반영) / deeper keys of that name are data
        self.assertNotEqual(store.def_hash(deep), store.def_hash(rec))
        flipped = copy.deepcopy(rec)
        flipped["steps"] = [dict(reversed(list(s.items()))) for s in rec["steps"]]
        self.assertEqual(store.def_hash(flipped), store.def_hash(rec))     # 키 순서와 무관 / key order is ignored
        # 시드 단계에 없는 code · binds = 자동 저장 모양('' · {}) / a seeded step's missing code and binds read like autosave's shape
        self.assertEqual(store.def_hash({"steps": [{"name": "대조", "calc": "x"}]}), store.def_hash({"steps": [{"name": "대조", "code": "", "binds": {}, "calc": "x"}]}))
        self.assertNotEqual(store.def_hash({"steps": [{"name": "대조"}]}), store.def_hash({"steps": [{"name": "대조", "binds": {"date": "in:조회 일자"}}]}))
        self.assertEqual(store.spec_hash(list(reversed(SHIP_SPECS))), store.spec_hash(SHIP_SPECS))
        self.assertNotEqual(store.spec_hash([ORDER, STOCK, dict(SO, write=False)]), store.spec_hash(SHIP_SPECS))
        self.assertEqual(store.draft_screen(rec), rec["versions"][2]["screen"])   # screenDraft 가 없으면 마지막 스냅숏 화면 / else the latest snapshot screen
        self.assertEqual(store.draft_screen(dict(rec, screenDraft="<p>초안</p>")), "<p>초안</p>")
        self.assertIsNone(store.draft_screen({"versions": []}))
        base = store.draft_hash(rec)
        self.assertNotEqual(store.draft_hash(dict(rec, scenarios=rec["scenarios"][:1])), base)
        self.assertNotEqual(store.draft_hash(dict(rec, screenDraft="<p>새 화면</p>")), base)
        self.assertEqual(store.def_hash(dict(rec, scenarios=[])), store.def_hash(rec))
        self.assertEqual(store.draft_hash(dict(rec, allowed=["u1"], updated="12-05 12:00")), base)   # 게시 대상 · 시각은 밖 / allowed users and times stay outside


class MainWiringTests(unittest.TestCase):
    """app/main.py 가 시험 라우터를 붙인다(import 하지 않고 글로 본다) / app/main.py mounts the eval router (read as text, no import)"""

    def test_main_registers_the_eval_router(self):
        from pathlib import Path
        src = (Path(ev.__file__).parent / "main.py").read_text(encoding="utf-8")
        self.assertIn("app.include_router(agent_platform_eval.router)", src)


if __name__ == "__main__":
    unittest.main()
