# -*- coding: utf-8 -*-
"""AI Agent 플랫폼 접근 권한(2026-12-04 사용자 결정): 관리 센터 › 접근 권한 설정의 'AI Agent 플랫폼' 카드(차단 / 사용자 / 개발자 / 관리자).

- 권한 축(app/catalog.py): 최상위 메뉴 m_aplat(m_agentic 바로 뒤) 아래 잎 없는 p_aplat, 항상 있어 부팅 정리가 지우지 않는다.
- 단계(access.platform_role): 메뉴 m_aplat 없음 = none, 메뉴만 = runner, + p_aplat 열람 = developer, + 관리 = admin, 슈퍼관리자 = operator.
  여러 그룹은 합집합(최대), 메뉴 없는 부여는 메뉴 게이트로 무효, 그룹 한정 예외(차단 · 관리 · 열람), 조회 실패 = none.
- API(app/agent_platform_screen.py): GET /api/agent-platform/role, POST /api/agent-platform/screen-agent 는 개발자 이상만
  (실행 사용자 · 정하지 않은 사람 = 403, 모델을 부르기 전에 막는다; acting_user_id 없음 = 슈퍼관리자 = 종전 그대로).
실제 LLM · DB 없음(access 의 그룹 · 구성원은 가짜로 바꾸고 그룹 저장은 막는다).

The AI Agent platform access levels (user decision 2026-12-04): the 'AI Agent platform' card in Admin Center › access settings
(blocked / user / developer / admin). The axis is the top-level m_aplat menu (right after m_agentic) with a leafless p_aplat that boot
sanitizing never drops; the levels are none (no menu), runner (menu only), developer (+ p_aplat view), admin (+ manage) and operator
(the super admin); groups union to the highest level, grants without the menu are void through the menu gate, exceptions stay group
scoped and a failed lookup is none. The role endpoint and the screen agent's developer-or-up gate (403 before any model call; no
acting_user_id = the super admin, as before). No real LLM or DB (faked access groups and members; saving groups is refused)."""
import copy
import json
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import access, access_api, agent_platform_screen as aps, catalog

SCREEN = '<div class="stack">\n  <button class="btn primary" id="runBtn">점검 실행</button>\n</div>\n'
VIEW = {"node": "p_aplat", "action": "view"}
MANAGE = {"node": "p_aplat", "action": "manage"}


class _Access(unittest.TestCase):
    """access 의 그룹 · 구성원을 가짜로(실 DB 를 읽지도 쓰지도 않는다) / fake access groups and members (the real DB is neither read nor written)"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.groups: list = []
        self.members = [{"no": 5, "name": "윤하람", "dept": "AI 파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"},
                        {"no": 8, "name": "서도윤", "dept": "기술운영파트"}]
        self.stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(self.groups)))
        self.stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(self.members)))
        self.stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))

    @staticmethod
    def group(gid, members, grants=None, exceptions=None, platform=True, teams=None):
        """platform=True 면 메뉴에 m_aplat(편집기의 '사용자' 이상) / platform=True puts m_aplat in the menus (the editor's 'user' or above)"""
        menus = ["m_home", "m_chat", "m_res"] + (["m_aplat"] if platform else [])
        return {"id": gid, "name": gid, "memberIds": members, "teams": teams or [], "menus": menus,
                "grants": grants or [], "exceptions": exceptions or []}

    def role(self, no):
        return access.platform_role(access.effective(no))


class AxisTests(_Access):
    def test_m_aplat_is_a_top_level_menu_with_a_leafless_p_aplat_right_after_m_agentic(self):
        tree = catalog.build_pv_tree()
        ids = [n["id"] for n in tree]
        self.assertEqual(ids.index("m_aplat"), ids.index("m_agentic") + 1)
        node = tree[ids.index("m_aplat")]
        self.assertEqual((node["label"], node["kind"]), ("AI Agent 플랫폼", "menu"))
        self.assertEqual(node["children"], [{"id": "p_aplat", "label": "AI Agent 플랫폼", "kind": "page"}])
        self.assertEqual((access.PV_PARENT.get("m_aplat"), access.PV_PARENT.get("p_aplat")), (None, "m_aplat"))
        self.assertEqual(access.descendants("m_aplat"), ["m_aplat", "p_aplat"])
        self.assertEqual(access._top_menu("p_aplat"), "m_aplat")

    def test_boot_sanitize_keeps_platform_grants_and_exceptions(self):
        self.groups = [self.group("g1", [5], [MANAGE, {"node": "m_aplat", "action": "view"}], [{"node": "p_aplat", "type": "exclude"}])]
        self.assertEqual(access._sanitize_groups(), 0)   # 지울 것이 없다(저장도 없다) / nothing to drop (and no save)

    def test_the_seed_gives_nobody_the_platform(self):
        groups = access.seed_groups(access.seed_members())
        self.assertFalse([g["id"] for g in groups if "m_aplat" in g["menus"]])
        self.assertFalse([g["id"] for g in groups for x in g["grants"] + g["exceptions"] if x["node"] in ("m_aplat", "p_aplat")])


class RoleTests(_Access):
    def test_four_levels_and_the_super_admin(self):
        self.assertEqual(self.role(5), "none")                                        # 그룹 없음 / no group
        self.groups = [self.group("g", [5], [{"node": "p_know", "action": "manage"}], platform=False)]
        self.assertEqual(self.role(5), "none")                                        # 다른 권한만 / other permissions only
        self.groups = [self.group("g", [5])]
        self.assertEqual(self.role(5), "runner")                                      # 메뉴만 / the menu only
        self.groups = [self.group("g", [5], [VIEW])]
        self.assertEqual(self.role(5), "developer")
        self.groups = [self.group("g", [5], [MANAGE])]
        self.assertEqual(self.role(5), "admin")
        self.groups = [self.group("g", [5], [{"node": "m_aplat", "action": "manage"}])]   # 메뉴 노드 관리는 내려온다 / a menu-node grant cascades
        self.assertEqual(self.role(5), "admin")
        self.groups = [self.group("g", [5], [{"node": "m_aplat", "action": "view"}])]
        self.assertEqual(self.role(5), "developer")
        self.assertEqual(self.role(7), "none")                                        # 그룹 밖 / outside the group
        for aid in ("", "  ", "abc", "-1"):                                           # 빈 값 · 숫자 아님 = 슈퍼관리자 / empty or non-numeric = super
            self.assertEqual(access.platform_role(access.resolve_eff(aid)), "operator", aid)
        self.assertEqual(access.platform_role(None), "operator")

    def test_groups_union_to_the_highest_level(self):
        self.groups = [self.group("g_run", [5, 7]), self.group("g_dev", [5], [VIEW])]
        self.assertEqual((self.role(5), self.role(7)), ("developer", "runner"))
        self.groups.append(self.group("g_adm", [7], [MANAGE]))
        self.assertEqual((self.role(5), self.role(7)), ("developer", "admin"))
        self.groups = [self.group("g_team", [], teams=["인사총무"])]                   # 부서 전체 등록 / a whole-team registration
        self.assertEqual((self.role(5), self.role(7)), ("none", "runner"))

    def test_grants_without_the_menu_are_void(self):
        for grant in (MANAGE, VIEW, {"node": "m_aplat", "action": "manage"}):
            self.groups = [self.group("g", [5], [grant], platform=False)]
            eff = access.effective(5)
            self.assertEqual(access.platform_role(eff), "none", grant)
            self.assertNotIn("p_aplat", eff["nodes"])
            self.assertFalse(eff["menus"].get("m_aplat"))

    def test_group_scoped_exceptions(self):
        self.groups = [self.group("g", [5], [MANAGE], [{"node": "p_aplat", "type": "exclude"}])]
        self.assertEqual(self.role(5), "runner")                                      # 부여를 끊어도 메뉴는 남는다 / the menu stays
        self.groups = [self.group("g", [5], [MANAGE], [{"node": "m_aplat", "type": "exclude"}])]
        self.assertEqual(self.role(5), "runner")
        self.groups = [self.group("g", [5], [], [{"node": "p_aplat", "type": "manage"}])]
        self.assertEqual(self.role(5), "admin")
        self.groups = [self.group("g", [5], [], [{"node": "p_aplat", "type": "view"}])]
        self.assertEqual(self.role(5), "developer")
        self.groups = [self.group("g", [5], [MANAGE], [{"node": "m_aplat", "type": "manage"}])]   # 메뉴 노드 관리 예외는 그 노드만 / a menu-node manage exception stays there
        self.assertEqual(self.role(5), "admin")
        # 예외는 그 그룹 안에서만: 다른 그룹의 열람은 그대로 / exceptions stay inside their group: another group's view survives
        self.groups = [self.group("g_cut", [5], [MANAGE], [{"node": "p_aplat", "type": "exclude"}]), self.group("g_dev", [5], [VIEW])]
        self.assertEqual(self.role(5), "developer")

    def test_a_failed_lookup_is_none_and_both_node_shapes_work(self):
        with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
            eff = access.resolve_eff("5")
        self.assertEqual(access.platform_role(eff), "none")
        self.assertEqual(access.platform_role({"menus": {"m_aplat": True}, "nodes": {"p_aplat": {"lvl": 2, "src": ["g"]}}}), "admin")
        self.assertEqual(access.platform_role({"menus": {"m_aplat": True}, "nodes": {"p_aplat": {"lvl": 1, "src": ["g"]}}}), "developer")
        self.assertEqual(access.platform_role({"menus": {"m_aplat": True}, "nodes": {"p_aplat": "?"}}), "runner")
        self.assertEqual(access.platform_role({"menus": {"m_aplat": False}, "nodes": {"p_aplat": 2}}), "none")
        self.assertEqual(access.platform_role({}), "none")
        # 미리보기와 같은 엔진: effective_full 의 모양도 같은 답 / the preview's effective_full shape gives the same answer
        self.groups = [self.group("g", [5], [VIEW])]
        self.assertEqual(access.platform_role(access.effective_full(5)), "developer")


def scripted(*rounds):
    """라운드마다 돌려줄 답을 차례로 / the replies returned round by round"""
    it = iter(rounds)

    def fake(msgs, system=None, tools=None, tier="main", models=None):
        return next(it)
    return fake


def boom(*a, **k):
    raise AssertionError("권한이 없으면 모델을 부르면 안 됩니다 / no model call without the role")


class EndpointTests(_Access):
    def setUp(self):
        super().setUp()
        app = FastAPI()
        app.include_router(aps.router)
        self.client = TestClient(app)
        self.groups = [self.group("g_run", [7]), self.group("g_dev", [5], [VIEW]), self.group("g_adm", [8], [MANAGE])]

    def events(self, text):
        out = []
        for block in text.strip().split("\n\n"):
            lines = dict(line.split(": ", 1) for line in block.splitlines())
            out.append((lines["event"], json.loads(lines["data"])))
        return out

    def post(self, **body):
        return self.client.post("/api/agent-platform/screen-agent", json=dict({"message": "합계 줄을 넣어 줘", "screen": SCREEN}, **body))

    def test_role_endpoint(self):
        get = lambda q="": self.client.get("/api/agent-platform/role" + q)   # noqa: E731
        self.assertEqual(get().json(), {"role": "operator"})
        self.assertEqual(get("?acting_user_id=").json(), {"role": "operator"})
        cases = {"7": "runner", "5": "developer", "8": "admin", "99": "none", "abc": "operator", "%205%20": "developer"}
        for aid, want in cases.items():
            r = get("?acting_user_id=" + aid)
            self.assertEqual((r.status_code, r.json()), (200, {"role": want}), aid)
        with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
            self.assertEqual(get("?acting_user_id=5").json(), {"role": "none"})   # 조회 실패 = 막힘 / a failed lookup = blocked

    def test_screen_agent_refuses_runners_and_people_without_a_level(self):
        with patch.object(aps.llm, "generate_calls", boom):
            for aid in ("7", "99", 7):
                r = self.post(acting_user_id=aid)
                self.assertEqual((r.status_code, r.json()["detail"]), (403, aps.NO_SCREEN_AGENT), aid)
            r = self.client.post("/api/agent-platform/screen-agent", json={"message": " ", "acting_user_id": "7"})
            self.assertEqual(r.status_code, 403)                                       # 권한을 입력 검사보다 먼저 / permission before input checks
            for bad in (["5"], {"no": 5}, True):
                r = self.post(acting_user_id=bad)
                self.assertEqual((r.status_code, r.json()["detail"]), (422, aps.BAD_ACTOR), bad)
            with patch.object(access, "effective", side_effect=RuntimeError("boom")), self.assertLogs(access.logger, "WARNING"):
                self.assertEqual(self.post(acting_user_id="5").status_code, 403)       # 조회 실패 = 막힘 / a failed lookup = blocked

    def test_screen_agent_runs_for_developers_admins_and_the_super_admin(self):
        for aid in ("5", "8", 5, "", None, "abc"):
            fake = scripted({"calls": [], "text": "어떤 표에 넣을까요?"})
            with patch.object(aps.llm, "generate_calls", fake):
                r = self.post(acting_user_id=aid)
            self.assertEqual(r.status_code, 200, aid)
            ev = self.events(r.text)
            self.assertEqual(ev[-1][0], "done", aid)
            self.assertEqual(ev[-1][1]["summary"], "어떤 표에 넣을까요?")
        fake = scripted({"calls": [], "text": "확인했습니다."})
        with patch.object(aps.llm, "generate_calls", fake):
            r = self.client.post("/api/agent-platform/screen-agent", json={"message": "x", "screen": SCREEN})   # 종전 호출 = 슈퍼관리자 / earlier calls = super
        self.assertEqual(r.status_code, 200)


class StoreTests(unittest.TestCase):
    """임시 DB 의 실제 저장소로 끝까지: 시드는 아무에게도 플랫폼을 주지 않고, 편집기 모양의 저장(PUT /api/access/groups) → 실효 권한 → 역할 API →
    화면 코딩 에이전트, 다시 부팅해도 부여가 남는다 / end to end on the real store in a temp DB: the seed gives nobody the platform; an
    editor-shaped save → effective permissions → the role API → the screen agent; a reboot keeps the grant"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.path = isolate_db(self.stack)
        conns = []

        def connect():
            # TestClient 가 엔드포인트를 다른 스레드에서 돌리므로 정리 때 닫을 수 있게 / endpoints run on TestClient worker threads, so cleanup can close them
            conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conns.append(conn)
            return conn
        # access 도 임시 DB 로(실 DB 에 쓰지 않는다) / access on the temp DB too (never the real DB)
        self.stack.enter_context(patch.object(access, "DB_PATH", self.path))
        self.stack.enter_context(patch.object(access, "_conn", connect))
        self.addCleanup(lambda: [c.close() for c in conns])
        access.init_access()
        app = FastAPI()
        app.include_router(access_api.router)
        app.include_router(aps.router)
        self.client = TestClient(app)

    def role(self, no):
        return self.client.get("/api/agent-platform/role?acting_user_id=%s" % no).json()["role"]

    def test_editor_shaped_save_reaches_the_role_api_and_survives_a_reboot(self):
        members = access.list_members()
        self.assertTrue(members)
        self.assertEqual({self.role(m["no"]) for m in members}, {"none"})                 # 시드 = 아무도 없음 / the seed: nobody
        self.assertEqual(self.role(""), "operator")
        groups = self.client.get("/api/access/bootstrap").json()["groups"]
        g = next(x for x in groups if x["id"] == "og3")
        dev, outsider = g["memberIds"][0], next(m["no"] for m in members if m["no"] not in g["memberIds"])
        # 편집기의 '개발자' 저장 = 메뉴 m_aplat + p_aplat 열람 하나 / the editor's 'developer' save: the m_aplat menu plus one p_aplat view
        g["menus"] = list(g["menus"]) + ["m_aplat"]
        g["grants"] = list(g["grants"]) + [VIEW]
        self.assertEqual(self.client.put("/api/access/groups", json={"groups": groups}).status_code, 200)
        eff = self.client.get("/api/access/effective/%d" % dev).json()
        self.assertEqual((eff["menus"].get("m_aplat"), eff["nodes"].get("p_aplat")), (True, 1))
        self.assertEqual((self.role(dev), self.role(outsider)), ("developer", "none"))
        fake = scripted({"calls": [], "text": "확인했습니다."})
        with patch.object(aps.llm, "generate_calls", fake):
            ok = self.client.post("/api/agent-platform/screen-agent", json={"message": "x", "screen": SCREEN, "acting_user_id": str(dev)})
        self.assertEqual(ok.status_code, 200)
        with patch.object(aps.llm, "generate_calls", boom):
            self.assertEqual(self.client.post("/api/agent-platform/screen-agent",
                                              json={"message": "x", "screen": SCREEN, "acting_user_id": str(outsider)}).status_code, 403)
        # 다시 부팅(정리 · 이관)해도 축이 남는다 / a reboot (sanitize, migrations) keeps the axis
        access.init_access()
        self.assertIn(VIEW, next(x for x in access.list_groups() if x["id"] == "og3")["grants"])
        self.assertEqual(self.role(dev), "developer")
        # 미리보기도 같은 엔진: 메뉴 칩 단계의 원천 / the preview uses the same engine (the source of the chip level)
        pv = self.client.get("/api/access/preview").json()
        self.assertEqual(pv["eff"][str(dev)]["nodes"]["p_aplat"]["lvl"], 1)
        self.assertIn("m_aplat", [n["id"] for n in pv["tree"]])


if __name__ == "__main__":
    unittest.main()
