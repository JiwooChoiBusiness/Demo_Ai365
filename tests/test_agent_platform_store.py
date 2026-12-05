# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 데모 · 에이전트 저장소(2026-12-05, app/agent_platform_store.py): 새로 고쳐도 남도록 에이전트를 서버 DB 에 둔다.

- 시드: 표가 비었을 때 한 번(다시 부팅해도 겹치지 않음), 시드 파일(app/agent_platform_seed.json)과 같은 순서 · 내용, id 모양
- 보기: operator · admin = 전부 그대로, developer = 내 것은 그대로 · 남의 것은 게시본 보기 · 남의 초안은 없음, runner = 게시본(기본 제공 포함)
  가운데 허용 사용자에 내가 있는 것만 · 게시본 보기(초안 · 후보 · 요청 정보 · 회귀 시험 · 시험 질문 없음), none = 403(한국어)
- 권한 표: 만들기 · 초안 저장 · 게시 요청 · 게시 · 반려 · 지우기 · 데모 초기화를 역할마다(403 문구 한국어, 보이지 않으면 404)
- 초안 저장은 PROTECTED(주인 · 기본 제공 · 게시 버전 · 후보 · 승인 대기 · 상태 · 스냅숏 · 요청 정보)를 바꾸지 못한다
- 게시 흐름: 새 스냅숏 요청(번호는 서버가) → 승인 대기 → 관리자 게시 → 실행 사용자는 새 게시본, 있는 스냅숏 요청 · 이미 게시한 버전 409, 반려
- 크기 · 모양 검사(422), 만들기 id(화면이 낸 것 · 겹침 409 · 없으면 draft-<번호>, 지운 번호는 다시 쓰지 않음), 데모 초기화로 시드 복원
- 역할 연결: 기본 _role 이 access.platform_role(가짜 그룹 · 구성원)을 따른다
- 게시 관문(2026-12-05): 개발자 요청은 지금 초안으로 시험을 모두 통과한 뒤에만(시험 전 409), 관리자 게시는 시험 전이면 사유(자세한 것은
  tests/test_agent_platform_eval.py)
DB 는 임시 파일(db_fixture.isolate_db), 실 DB · 네트워크 · LLM 없음.

The AI Agent platform demo's agent store (2026-12-05): agents live in the server DB so a reload keeps them. Covers the seed (once while
empty, no duplicates on reboot, the seed file's order and content, id shapes), the views per role (operators and admins everything;
developers their own in full, others as published views, no others' drafts; runners only published agents incl. built-ins that allow
them, as published views without drafts, candidates, request info, regression tests or test questions; none 403 in Korean), the
permission table for create, draft save, publish request, publish, reject, delete and the demo reset (Korean 403s, hidden agents 404),
PROTECTED fields surviving draft saves, the publish flow (a new snapshot numbered by the server → pending → an admin publishes → runners
see it; an existing snapshot; already published 409; reject), size and shape checks (422), create ids (page-proposed, clash 409,
otherwise draft-<n> without reuse), the demo reset and the default role wiring through access.platform_role (fake groups), and the
publish gate in short (2026-12-05: developer requests only after a passing run of the current draft, an admin's untested publish needs a
reason; details in tests/test_agent_platform_eval.py). Temp DB only; no real DB, network or LLM."""
import copy
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import access
from app import agent_platform_store as store

# 보기 사용자 번호 → 역할(가짜) / view-as number → role (fake)
ROLES = {"": "operator", "3": "admin", "2": "developer", "1": "runner", "9": "none"}


def seed_ids():
    return [a["id"] for a in store.seed_agents()]


class StoreTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
        stack.enter_context(patch.object(store, "_role", side_effect=lambda aid: ROLES.get(aid or "", "none")))
        store.init_agent_platform_store()
        app = FastAPI()
        app.include_router(store.router)
        self.client = TestClient(app)

    # ── 도우미 / helpers ──
    def get(self, who=""):
        return self.client.get("/api/agent-platform/agents", params={"acting_user_id": who})

    def agents(self, who=""):
        r = self.get(who)
        self.assertEqual(r.status_code, 200, r.text)
        return {a["id"]: a for a in r.json()["agents"]}

    def put(self, agent_id, agent, who=""):
        return self.client.put(f"/api/agent-platform/agents/{agent_id}", params={"acting_user_id": who}, json={"agent": agent})

    def post(self, path, body=None, who=""):
        return self.client.post(f"/api/agent-platform/agents{path}", params={"acting_user_id": who}, json=body)

    def delete(self, agent_id, who=""):
        return self.client.delete(f"/api/agent-platform/agents/{agent_id}", params={"acting_user_id": who})

    def full(self, agent_id):
        return self.agents("")[agent_id]

    def draft(self, **over):
        base = {"name": "시험 에이전트", "group": "ERP", "purpose": "시험", "tools": ["order.read"], "allowed": ["u2"], "inputs": [], "steps": []}
        base.update(over)
        return base

    @staticmethod
    def snapshot(note="지시문 · 수정"):
        return {"label": "게시 요청", "note": note, "at": "12-05 10:00", "screen": "<div>화면</div>", "def": {"name": "출하 준비 점검", "tools": ["order.read"]}}

    def snap_of(self, agent_id, note="지시문 · 수정"):
        """지금 초안으로 만든 스냅숏(화면의 newSnap 처럼: 초안 화면, 도구 명세 없음) / a snapshot built from the current draft, like the page's
        newSnap (the draft screen, no tool specs)"""
        rec = self.full(agent_id)
        d = {k: copy.deepcopy(rec[k]) for k in store.DEF_KEYS if k in rec}
        scr = store.draft_screen(rec) or "<div>화면</div>"
        return {"label": "게시 요청", "note": note, "at": "12-05 10:00", "screen": scr, "def": dict(d, screen=scr)}

    def pass_eval(self, agent_id, specs=None):
        """지금 초안으로 모두 통과한 시험 기록을 넣는다(게시 관문 2026-12-05, 실제 실행은 tests/test_agent_platform_eval.py). specs = 시험 때
        도구 명세(요청할 스냅숏의 def.specs 와 같아야 한다) / stores a passing run for the current draft; specs must equal the snapshot's def.specs"""
        rec = self.full(agent_id)
        n = len(store.scenarios_of(rec))
        store.save_eval_run(agent_id, {"draft_hash": store.draft_hash(rec), "def_hash": store.def_hash(rec), "spec_hash": store.spec_hash(specs or []),
                                       "at": "12-05 10:00", "by": "u2", "total": n, "passed": n, "all_pass": n > 0, "results": [], "ms": 0, "stopped": "end"})

    # ── 시드 / seed ──
    def test_seed_once_in_file_order_and_valid_ids(self):
        self.assertEqual([a["id"] for a in self.get().json()["agents"]], seed_ids())
        self.assertEqual(seed_ids(), ["email-order", "web-order", "demand", "personal", "ship-check", "bank-recon", "stock-forecast"])
        store.init_agent_platform_store()                                   # 다시 부팅해도 겹치지 않는다 / a reboot adds nothing
        self.assertEqual(len(self.get().json()["agents"]), len(seed_ids()))
        ship = self.full("ship-check")
        self.assertEqual([ship["owner"], ship["version"], ship["candidate"], ship["pending"], [s["v"] for s in ship["versions"]]], ["u2", 2, 3, True, [1, 2, 3]])
        self.assertEqual(ship["requested"], {"by": "u2", "at": "12-02 16:40", "change": "판매 주문 등록 단계 추가 (쓰기)"})
        self.assertTrue(all(isinstance(s.get("def"), dict) and isinstance(s.get("screen"), str) for s in ship["versions"]))   # 스냅숏은 채워진 채 / snapshots come filled
        seeded = {a["id"]: a for a in store.seed_agents()}
        self.assertEqual(ship, seeded["ship-check"])                        # 시드 파일 그대로 / exactly the seed file

    # ── 보기 / views ──
    def test_views_per_role(self):
        self.assertEqual(list(self.agents("")), seed_ids())
        self.assertEqual(list(self.agents("3")), seed_ids())
        dev = self.agents("2")
        self.assertEqual(list(dev), seed_ids())                             # 시드 직접 만든 것은 모두 u2 것 / every seeded custom agent is u2's
        self.assertEqual(dev["ship-check"]["candidate"], 3)
        run = self.agents("1")
        self.assertEqual(list(run), ["email-order", "web-order", "personal", "ship-check"])   # 게시본 · 허용 사용자만 / published and allowed only
        ship = run["ship-check"]
        self.assertEqual([ship["version"], ship["candidate"], ship["pending"], [s["v"] for s in ship["versions"]], ship["tests"], ship["scenarios"], "requested" in ship],
                         [2, 2, False, [2], [], [], False])
        v2 = self.full("ship-check")["versions"][1]["def"]
        self.assertEqual([ship["instructions"], ship["steps"], ship["screenDraft"]], [v2["instructions"], v2["steps"], self.full("ship-check")["versions"][1]["screen"]])
        self.assertEqual(ship["apis"], ["order.read", "inventory.read", "salesorder.create"])
        r = self.get("9")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["detail"], store.NO_ACCESS)

    def test_developer_sees_others_published_views_but_not_their_drafts(self):
        made = self.post("", {"agent": self.draft(name="관리자 초안")}, who="3").json()["agent"]
        self.assertEqual(made["owner"], "u3")
        self.assertNotIn(made["id"], self.agents("2"))                      # 남의 초안은 없다 / no others' drafts
        self.assertEqual(self.put(made["id"], self.draft(name="고침"), who="2").status_code, 404)   # 보이지 않으면 404 / hidden → 404
        pub = self.post(f"/{made['id']}/publish", {"snapshot": self.snapshot(), "reason": "시험 시나리오 없는 데모 게시"}, who="3")   # 시험 전 = 사유(2026-12-05) / untested = a reason
        self.assertEqual(pub.status_code, 200, pub.text)
        self.put(made["id"], self.draft(name="관리자 초안", purpose="게시 뒤 고친 초안"), who="3")
        seen = self.agents("2")[made["id"]]
        self.assertEqual([seen["version"], len(seen["versions"]), seen["name"]], [1, 1, "출하 준비 점검"])   # 게시본 보기 / the published view
        r = self.put(made["id"], self.draft(), who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [403, store.NOT_OWNER])
        self.assertNotIn(made["id"], self.agents("1"))                      # 실행 사용자는 허용 사용자에 없으면 못 본다 / runners need to be allowed

    # ── 권한 표 / the permission table ──
    def test_permission_table(self):
        mine = self.post("", {"agent": self.draft()}, who="2").json()["agent"]
        cases = [
            # (누가, 무엇, 기대 상태, 기대 문구) / (who, what, status, detail)
            ("1", lambda w: self.post("", {"agent": self.draft()}, who=w), 403, store.RUNNER_WRITE),
            ("9", lambda w: self.post("", {"agent": self.draft()}, who=w), 403, store.NO_ACCESS),
            ("1", lambda w: self.put("ship-check", self.draft(), who=w), 403, store.RUNNER_WRITE),
            ("2", lambda w: self.put("email-order", self.draft(), who=w), 403, store.BUILTIN_EDIT),
            ("2", lambda w: self.post("/ship-check/publish", {"v": 3}, who=w), 403, store.ADMIN_ONLY),
            ("2", lambda w: self.post("/ship-check/reject", None, who=w), 403, store.ADMIN_ONLY),
            ("1", lambda w: self.post("/ship-check/request", {"v": 3}, who=w), 403, store.RUNNER_WRITE),
            ("2", lambda w: self.delete("ship-check", who=w), 403, store.PUBLISHED_DELETE),
            ("3", lambda w: self.delete("email-order", who=w), 403, store.BUILTIN_DELETE),
            ("1", lambda w: self.delete(mine["id"], who=w), 403, store.RUNNER_WRITE),
            ("3", lambda w: self.post("/reset", None, who=w), 403, store.RESET_ONLY),
            ("2", lambda w: self.post("/reset", None, who=w), 403, store.RESET_ONLY),
            ("2", lambda w: self.put("nope", self.draft(), who=w), 404, store.NOT_FOUND),
        ]
        for who, call, status, detail in cases:
            r = call(who)
            self.assertEqual([r.status_code, r.json().get("detail")], [status, detail], (who, detail))
        # 허용되는 것 / what is allowed
        self.assertEqual(self.put("email-order", dict(self.full("email-order"), purpose="운영자 고침"), who="").status_code, 200)
        self.assertEqual(self.put("web-order", dict(self.full("web-order"), purpose="관리자 고침"), who="3").status_code, 200)
        scen = [{"ask": "WEB-1203-002 주문 보여 줘", "expect": "주문 내용"}]
        self.assertEqual(self.put(mine["id"], self.draft(purpose="내 초안", scenarios=scen), who="2").status_code, 200)
        r = self.post(f"/{mine['id']}/request", {"snapshot": self.snap_of(mine["id"])}, who="2")   # 게시 관문(2026-12-05): 시험 전 409 / the gate: 409 before a run
        self.assertEqual([r.status_code, r.json()["detail"]], [409, store.GATE_NOT_RUN])
        self.pass_eval(mine["id"])
        self.assertEqual(self.post(f"/{mine['id']}/request", {"snapshot": self.snap_of(mine["id"])}, who="2").status_code, 200)
        self.assertEqual(self.delete(mine["id"], who="2").status_code, 200)     # 게시한 적 없는 내 것 / mine, never published
        self.assertEqual(self.delete("ship-check", who="3").status_code, 200)    # 게시한 것은 관리자 / published ones by an admin
        self.assertNotIn("ship-check", self.agents(""))

    def test_draft_save_keeps_protected_fields(self):
        before = self.full("ship-check")
        tampered = dict(before, purpose="새 목적", version=9, candidate=9, pending=False, status="중지", owner="u9", builtin=True,
                        versions=[], requested={"by": "u9"}, id="other", evalRun={"all_pass": True, "total": 1, "passed": 1})   # 시험 기록도 서버 것 / the run is server-owned too
        r = self.put("ship-check", tampered, who="2")
        self.assertEqual(r.status_code, 200, r.text)
        after = self.full("ship-check")
        self.assertEqual(after["purpose"], "새 목적")
        for key in store.PROTECTED:
            self.assertEqual(after.get(key), before.get(key), key)
        # 보내지 않은 스냅숏 목록도 그대로 / an omitted snapshot list stays too
        slim = {k: v for k, v in after.items() if k != "versions"}
        self.assertEqual(self.put("ship-check", dict(slim, purpose="한 번 더"), who="2").status_code, 200)
        self.assertEqual(len(self.full("ship-check")["versions"]), 3)

    def test_publish_flow(self):
        # 새 스냅숏 요청: 번호는 서버가(화면이 보낸 v 무시), 앞 요청(v3)은 거둔다 / a new snapshot request: the server numbers it, v3 is withdrawn
        # 게시 관문(2026-12-05): 개발자는 지금 초안으로 시험을 모두 통과해야 한다 / the gate: developers need a passing run of the current draft
        self.put("ship-check", dict(self.full("ship-check"), purpose="요청 때 초안"), who="2")
        self.pass_eval("ship-check")
        snap = dict(self.snap_of("ship-check", "기본 정보 · 수정"), v=99)
        r = self.post("/ship-check/request", {"agent": dict(self.full("ship-check"), purpose="요청 때 초안"), "snapshot": snap, "change": "기본 정보 · 수정", "at": "12-05 10:01"}, who="2")
        self.assertEqual(r.status_code, 200, r.text)
        a = r.json()["agent"]
        self.assertEqual([a["candidate"], a["pending"], a["version"], a["purpose"], [s["v"] for s in a["versions"]], a["requested"]],
                         [4, True, 2, "요청 때 초안", [1, 2, 3, 4], {"by": "u2", "at": "12-05 10:01", "change": "기본 정보 · 수정"}])
        self.assertEqual(a["versions"][3]["note"], "기본 정보 · 수정")
        self.assertEqual(self.agents("1")["ship-check"]["version"], 2)     # 실행 사용자는 아직 v2 / runners still see v2
        # 이미 게시한 버전 요청 409, 없는 버전 404 / requesting a published version 409, a missing one 404
        self.assertEqual(self.post("/ship-check/request", {"v": 2}, who="2").status_code, 409)
        self.assertEqual(self.post("/ship-check/request", {"v": 7}, who="2").status_code, 404)
        self.assertEqual(self.post("/ship-check/request", {}, who="2").status_code, 422)
        self.assertEqual(self.post("/email-order/request", {"v": 1}, who="").status_code, 409)   # 기본 제공은 게시가 없다 / built-ins do not publish
        # 관리자 게시(있는 후보 번호) / an admin publishes the candidate number
        p = self.post("/ship-check/publish", {"v": 4}, who="3").json()["agent"]
        self.assertEqual([p["version"], p["candidate"], p["pending"], p["status"], "requested" in p, p["diffAck"]], [4, 4, False, "활동 중", False, False])
        run = self.agents("1")["ship-check"]
        # 게시본 보기는 v4 정의로(요청 때 초안) / the published view follows the v4 definition (the draft at request time)
        self.assertEqual([run["version"], run["name"], run["purpose"], run["tools"], [s["v"] for s in run["versions"]]],
                         [4, "출하 준비 점검", "요청 때 초안", ["order.read", "inventory.read", "salesorder.create"], [4]])
        # 반려: 승인 대기 → 초안 상태로(게시본 없는 에이전트) / reject: back to a draft status (never published)
        self.pass_eval("bank-recon", specs=self.full("bank-recon")["versions"][0]["def"]["specs"])   # 있는 v1 의 명세로 시험했다 / tested with v1's specs
        b = self.post("/bank-recon/request", {"v": 1}, who="2").json()["agent"]
        self.assertEqual([b["status"], b["pending"], b["candidate"]], ["게시 승인 대기", True, 1])
        rj = self.post("/bank-recon/reject", None, who="3").json()["agent"]
        self.assertEqual([rj["status"], rj["pending"], "requested" in rj], ["초안", False, False])
        self.assertEqual(self.post("/bank-recon/reject", None, who="3").status_code, 409)       # 기다리는 요청이 없다 / nothing pending

    def test_create_ids_and_shapes(self):
        a = self.post("", {"agent": dict(self.draft(), owner="u9", builtin=True, version=5, versions=[{"v": 1}], status="활동 중", pending=True)}, who="2").json()["agent"]
        self.assertEqual([a["id"], a["owner"], a["builtin"], a["status"], a["version"], a["candidate"], a["pending"], a["versions"]],
                         ["draft-101", "u2", False, "초안", 0, 0, False, []])
        b = self.post("", {"agent": self.draft()}, who="3").json()["agent"]
        self.assertEqual(b["id"], "draft-102")
        self.assertEqual(self.delete(b["id"], who="3").status_code, 200)
        self.assertEqual(self.post("", {"agent": self.draft()}, who="3").json()["agent"]["id"], "draft-103")   # 지운 번호는 다시 쓰지 않는다 / no reuse
        c = self.post("", {"agent": dict(self.draft(), id="draft-lq3x7a")}, who="2")
        self.assertEqual([c.status_code, c.json()["agent"]["id"]], [200, "draft-lq3x7a"])
        self.assertEqual(self.post("", {"agent": dict(self.draft(), id="draft-lq3x7a")}, who="2").status_code, 409)
        self.assertEqual(self.post("", {"agent": dict(self.draft(), id="Bad ID!")}, who="2").status_code, 422)
        for bad in ({"agent": dict(self.draft(), name="")}, {"agent": dict(self.draft(), tools="order.read")}, {"agent": dict(self.draft(), allowed=[1])},
                    {"agent": dict(self.draft(), files=[])}, {"x": 1}, {"agent": "글"}):
            self.assertEqual(self.post("", bad, who="2").status_code, 422, bad)

    def test_size_limits(self):
        big = dict(self.full("ship-check"), instructions="가" * (store.MAX_AGENT_CHARS + 10))
        r = self.put("ship-check", big, who="2")
        self.assertEqual([r.status_code, r.json()["detail"]], [422, store.TOO_BIG])
        huge = dict(self.snapshot(), screen="가" * (store.MAX_SNAPSHOT_CHARS + 10))
        self.assertEqual(self.post("/ship-check/request", {"snapshot": huge}, who="2").status_code, 422)
        self.assertEqual(self.full("ship-check")["candidate"], 3)            # 바뀌지 않았다 / unchanged

    def test_reset_restores_the_seed(self):
        self.post("", {"agent": self.draft()}, who="2")
        self.put("ship-check", dict(self.full("ship-check"), purpose="바뀐 목적"), who="2")
        self.delete("bank-recon", who="3")
        r = self.post("/reset", None, who="")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([a["id"] for a in r.json()["agents"]], seed_ids())
        self.assertEqual(self.full("ship-check"), {a["id"]: a for a in store.seed_agents()}["ship-check"])
        self.assertEqual(self.post("", {"agent": self.draft()}, who="2").json()["agent"]["id"], "draft-101")   # 번호도 처음부터 / numbering restarts


class MainWiringTests(unittest.TestCase):
    """app/main.py 가 부팅 때 표를 만들고 라우터를 붙인다(import 하지 않고 글로 본다: app.main 을 부르면 실 DB 정비가 돈다)
    app/main.py creates the table at boot and mounts the router (read as text: importing app.main would touch the real DB)"""

    def test_main_registers_the_store(self):
        from pathlib import Path
        src = (Path(store.__file__).parent / "main.py").read_text(encoding="utf-8")
        self.assertIn("agent_platform_store.init_agent_platform_store()", src)
        self.assertIn("app.include_router(agent_platform_store.router)", src)


class RoleWiringTests(unittest.TestCase):
    """기본 _role 은 access.platform_role(가짜 그룹 · 구성원)을 따른다: 빈 값 = 운영자, 7 = 실행 사용자, 5 = 개발자, 99 = none
    the default _role follows access.platform_role (fake groups and members)"""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        isolate_db(stack)
        menus = ["m_home", "m_aplat"]
        groups = [{"id": "g_run", "name": "g_run", "memberIds": [7], "teams": [], "menus": menus, "grants": [], "exceptions": []},
                  {"id": "g_dev", "name": "g_dev", "memberIds": [5], "teams": [], "menus": menus, "grants": [{"node": "p_aplat", "action": "view"}], "exceptions": []}]
        members = [{"no": 5, "name": "윤하람", "dept": "AI 파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"}, {"no": 99, "name": "한지우", "dept": "재무"}]
        stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(groups)))
        stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(members)))
        stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))
        store.init_agent_platform_store()
        app = FastAPI()
        app.include_router(store.router)
        self.client = TestClient(app)

    def test_roles_come_from_access(self):
        got = {}
        for aid in ("", "7", "5", "99"):
            r = self.client.get("/api/agent-platform/agents", params={"acting_user_id": aid})
            got[aid] = r.json().get("role") if r.status_code == 200 else r.status_code
        self.assertEqual(got, {"": "operator", "7": "runner", "5": "developer", "99": 403})
        self.assertEqual(self.client.post("/api/agent-platform/agents", params={"acting_user_id": "7"}, json={"agent": {"name": "x"}}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
