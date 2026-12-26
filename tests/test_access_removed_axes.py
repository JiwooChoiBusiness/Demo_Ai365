# -*- coding: utf-8 -*-
"""지운 권한 축(AI Agent 플랫폼 메뉴 m_aplat · 축 p_aplat, 2026-12-26 사용자 지시로 삭제)이 권한 유니버스에 없고, 저장된 그룹에 남은 옛 값이
실효 권한 계산 · 부팅 정리를 깨뜨리지 않는지 본다.

- 카탈로그(app/catalog.build_pv_tree) · 인덱스(access.PV_NODES)에 m_aplat · p_aplat 이 없고(이름에 aplat 이 든 노드도 없다), access 의
  플랫폼 역할 함수도 없다. 시드 그룹에도 그 값이 없다.
- 남은 값(메뉴 m_aplat, m_aplat · p_aplat 의 grant 와 manage · exclude · view 예외)이 있어도 effective · effective_full ·
  effective_for_team · group_effective · resolve_eff 가 오류 없이 계산하고, 플랫폼 노드는 결과에 없으며 다른 축(p_know 열람)은 그대로다.
  메뉴 m_aplat 은 메뉴 표에 실리지만 카탈로그에 없는 메뉴라 아무것도 열지 않는다.
- 부팅(init_access, 임시 DB): _sanitize_groups 가 m_aplat · p_aplat grant · 예외만 걷어 내고 다른 부여는 그대로 두며, menus 의 m_aplat 은
  남긴다(무시). 다시 부팅해도 같다(멱등). 실효 권한 API · 미리보기 API 도 정상이다.
실제 LLM · 네트워크 · 실 DB 없음(가짜 그룹 · 구성원, 또는 격리된 임시 DB).

The removed access axis (the AI Agent platform menu m_aplat and axis p_aplat, deleted on 2026-12-26 at the user's request) is gone
from the universe, and leftover values in stored groups break neither the effective-permission engine nor the boot cleanup.
- The catalog and access.PV_NODES carry no m_aplat or p_aplat (no node id containing aplat), access has no platform role helper and
  the seed groups hold none of these values.
- With a leftover m_aplat menu, m_aplat / p_aplat grants and manage, exclude and view exceptions, every effective helper still
  computes, the platform nodes never appear and other axes (a p_know view) are intact; the m_aplat menu passes through the menu map
  but opens nothing, since the catalog has no such menu.
- Boot (init_access on a temp DB): _sanitize_groups prunes only the m_aplat / p_aplat grants and exceptions, keeps every other grant
  and leaves the m_aplat menu in place (ignored); a second boot changes nothing; the effective and preview APIs answer normally.
No real LLM, network or DB (fake groups and members, or an isolated temp DB)."""
import copy
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from db_fixture import isolate_db
from app import access, access_api, catalog

KNOW = {"node": "p_know", "action": "view"}
STALE_GRANTS = [{"node": "p_aplat", "action": "manage"}, {"node": "m_aplat", "action": "view"}]
STALE_EXCEPTIONS = [{"node": "p_aplat", "type": "manage"}, {"node": "m_aplat", "type": "exclude"}, {"node": "p_aplat", "type": "view"}]
GONE = ("m_aplat", "p_aplat")


def tree_ids(tree: list) -> list:
    out: list = []

    def walk(nodes):
        for n in nodes:
            out.append(n["id"])
            walk(n.get("children") or [])
    walk(tree)
    return out


def plain_nodes(eff: dict) -> dict:
    """effective({id: lvl}) · effective_full({id: {lvl, src}}) 를 같은 {id: lvl} 로 / both node shapes as {id: lvl}"""
    return {k: (v.get("lvl") if isinstance(v, dict) else v) for k, v in (eff.get("nodes") or {}).items()}


class CatalogTests(unittest.TestCase):
    def test_the_platform_menu_and_axis_are_gone(self):
        ids = tree_ids(catalog.build_pv_tree())
        self.assertFalse([x for x in ids if "aplat" in x], ids)
        self.assertTrue({"m_home", "m_res", "m_admin", "m_agentic", "p_know", "p_gw"} <= set(ids))   # 나머지 축은 그대로 / the other axes stay
        for nid in GONE:
            self.assertNotIn(nid, access.PV_NODES)
            self.assertNotIn(nid, access.PV_PARENT)
            self.assertEqual(access.descendants(nid), [])
        for name in ("platform_role", "PLATFORM_MENU", "PLATFORM_NODE"):
            self.assertFalse(hasattr(access, name), name)

    def test_the_seed_groups_hold_no_platform_values(self):
        groups = access.seed_groups(access.seed_members())
        self.assertTrue(groups)
        self.assertFalse([g["id"] for g in groups if set(g["menus"]) & set(GONE)])
        self.assertFalse([g["id"] for g in groups for x in g["grants"] + g["exceptions"] if x["node"] in GONE])


class LeftoverValueTests(unittest.TestCase):
    """access 의 그룹 · 구성원을 가짜로(실 DB 를 읽지도 쓰지도 않는다) / fake access groups and members (the real DB is neither read nor written)"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.groups = [{"id": "og_old", "name": "옛 플랫폼 그룹", "memberIds": [5], "teams": ["인사총무"],
                        "menus": ["m_home", "m_chat", "m_res", "m_aplat"], "grants": [KNOW] + STALE_GRANTS,
                        "exceptions": list(STALE_EXCEPTIONS)}]
        self.members = [{"no": 5, "name": "윤하람", "dept": "AI 파트"}, {"no": 7, "name": "강수아", "dept": "인사총무"},
                        {"no": 8, "name": "서도윤", "dept": "기술운영파트"}]
        self.stack.enter_context(patch.object(access, "list_groups", side_effect=lambda: copy.deepcopy(self.groups)))
        self.stack.enter_context(patch.object(access, "list_members", side_effect=lambda: copy.deepcopy(self.members)))
        self.stack.enter_context(patch.object(access, "replace_groups", side_effect=AssertionError("실 DB 그룹 저장 금지")))

    def test_every_effective_helper_ignores_the_leftovers_and_keeps_other_axes(self):
        results = {
            "effective": access.effective(5), "effective_full": access.effective_full(5),
            "team": access.effective_for_team("인사총무"), "group": access.group_effective("og_old"), "resolve": access.resolve_eff("5"),
            "teammate": access.effective(7),   # 부서 전체 등록으로 같은 그룹 / the same group through the whole-team registration
        }
        for name, eff in results.items():
            nodes = plain_nodes(eff)
            self.assertFalse([k for k in nodes if "aplat" in k], name)
            self.assertEqual(nodes.get("p_know"), 1, name)                  # 다른 축은 그대로 / other axes intact
            self.assertTrue(eff["read"]["p_know"], name)
            self.assertFalse([k for k, v in (eff.get("mgmt") or {}).items() if v], name)
            self.assertTrue(eff["menus"].get("m_aplat"), name)               # 메뉴 표에는 실린다 / it passes through the menu map
        self.assertEqual(plain_nodes(access.effective(8)), {})               # 그룹 밖 = 아무것도 없음 / outside the group: nothing
        # 메뉴 m_aplat 은 카탈로그에 없는 메뉴라 아래에 아무 노드도 없다 / no node hangs under the m_aplat menu
        self.assertFalse([nid for nid in access.PV_NODES if access._top_menu(nid) == "m_aplat"])

    def test_the_union_with_a_normal_group_is_unchanged(self):
        normal = {"id": "og_ok", "name": "보통 그룹", "memberIds": [5], "teams": [], "menus": ["m_home", "m_chat", "m_res"],
                  "grants": [KNOW], "exceptions": []}
        alone = access.effective(5)
        self.groups.append(normal)
        both = access.effective(5)
        self.groups = [normal]
        clean = access.effective(5)
        self.assertEqual(plain_nodes(both), plain_nodes(clean))
        self.assertEqual(plain_nodes(alone), plain_nodes(clean))
        self.assertEqual({k: v for k, v in both["menus"].items() if k != "m_aplat"}, clean["menus"])


class BootTests(unittest.TestCase):
    """임시 DB 의 실제 저장소로 부팅 정리를 끝까지 / the boot cleanup end to end on the real store in a temp DB"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.path = isolate_db(self.stack)
        conns = []

        def connect():
            # TestClient 가 엔드포인트를 다른 스레드에서 돌리므로 정리 때 닫을 수 있게 / endpoints run on TestClient worker threads
            conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conns.append(conn)
            return conn
        # access 도 임시 DB 로(실 DB 에 쓰지 않는다) / access on the temp DB too (never the real DB)
        self.stack.enter_context(patch.object(access, "DB_PATH", self.path))
        self.stack.enter_context(patch.object(access, "_conn", connect))
        self.addCleanup(lambda: [c.close() for c in conns])
        access.init_access()

    def test_boot_prunes_leftover_grants_and_exceptions_and_ignores_the_menu(self):
        groups = access.list_groups()
        g = next(x for x in groups if x.get("memberIds"))
        gid, member = g["id"], g["memberIds"][0]
        others_g, others_e = list(g["grants"]), list(g["exceptions"])
        before = plain_nodes(access.effective(member))
        g["menus"] = list(g["menus"]) + ["m_aplat"]
        g["grants"] = others_g + STALE_GRANTS
        g["exceptions"] = others_e + STALE_EXCEPTIONS
        access.replace_groups(groups)
        # 저장된 채로도 계산은 정상이고 결과는 그대로 / with the values stored the engine still runs and nothing changes
        self.assertEqual(plain_nodes(access.effective(member)), before)
        # 다시 부팅: 옛 grant · 예외만 걷힌다, 메뉴는 남지만 아무것도 열지 않는다 / a reboot prunes only the old grants and exceptions
        access.init_access()
        g2 = next(x for x in access.list_groups() if x["id"] == gid)
        self.assertEqual((g2["grants"], g2["exceptions"]), (others_g, others_e))
        self.assertIn("m_aplat", g2["menus"])
        self.assertEqual(plain_nodes(access.effective(member)), before)
        self.assertEqual(access._sanitize_groups(), 0)                      # 멱등 / idempotent
        access.init_access()
        self.assertEqual(next(x for x in access.list_groups() if x["id"] == gid), g2)
        # API: 실효 권한 · 미리보기 / the effective and preview APIs
        app = FastAPI()
        app.include_router(access_api.router)
        client = TestClient(app)
        r = client.get("/api/access/effective/%d" % member)
        self.assertEqual(r.status_code, 200)
        self.assertFalse([k for k in r.json()["nodes"] if "aplat" in k])
        pv = client.get("/api/access/preview")
        self.assertEqual(pv.status_code, 200)
        self.assertFalse([x for x in tree_ids(pv.json()["tree"]) if "aplat" in x])
        self.assertFalse([k for k in pv.json()["eff"][str(member)]["nodes"] if "aplat" in k])


if __name__ == "__main__":
    unittest.main()
