# -*- coding: utf-8 -*-
"""예시 에이전트(2026-12-27, app/agent_samples): 빈 임시 DB 에서 시드가 여섯(연결 도구가 없으면 다섯) 개를 만들고 manifest 가 엄격 정규화를
통과하는지 · 두 번 불러도 늘지 않는지 · 지운 예시가 되살아나지 않는지 · AGENT_SAMPLES=0 이면 넣지 않는지 · ERP 는 조회형 연결 도구를 도구 이름으로
찾는지(실행형만 있으면 넣지 않는지) · 묶음에 지시문과 참고 자료가 있고 지시문이 읽히는지 · 보통 사용자에게 카드가 보이는지 · 예시 폴더가 저장소에
있고 비밀 파일 규칙에 걸리는 이름이 없는지 · 소스의 모든 글에 em dash · en dash · 이모지가 없는지. 실 DB · 네트워크 · 모델 없음.

Sample agents (2026-12-27, app/agent_samples): on an empty temp DB the seed makes six agents (five without the connectors) whose
manifests pass strict normalization, a second call adds nothing, a deleted sample never comes back, AGENT_SAMPLES=0 adds nothing,
the ERP sample finds its read connectors by tool name (never with action-only tools), bundles hold the instructions and references
and the instructions read back, a regular user sees the cards, the example folders exist with no secret-rule names, and no source
text carries an em dash, an en dash or an emoji. No real DB, network or model."""
import json
import re
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from db_fixture import isolate_db
from app import agent_samples, agentic_mcp, agentic_store, agents_api, agents_store, connectors, mcp_servers
from app import settings as app_settings

NAMES = {"meeting_minutes": "회의록 정리", "doc_review": "문서 검토", "erp_sales_briefing": "ERP 매출 브리핑",
         "market_research": "사업부 자료 조사", "weekly_report": "주간 보고 도우미", "polish_translate": "문서 다듬기 · 번역"}
FOLDERS = {"meeting_minutes": "required", "doc_review": "optional", "erp_sales_briefing": "none", "market_research": "optional",
           "weekly_report": "optional", "polish_translate": "optional"}
LABELS = {"meeting_minutes": ["회의 메모 정리", "할 일만 뽑기", "결정 사항만 보기"],
          "doc_review": ["계약서 검토", "기안문 검토", "위험 조항만 보기"],
          "erp_sales_briefing": ["이번 달 매출 브리핑", "재고 부족 품목", "지난달과 비교"],
          "market_research": ["경쟁사 조사", "시장 동향 요약", "이 주소 읽고 정리"],
          "weekly_report": ["이번 주 보고 초안", "지난주와 비교", "한 줄 요약"],
          "polish_translate": ["맞춤법과 문체 다듬기", "영문으로 번역", "쉬운 말로 바꾸기"]}
REFS = {"meeting_minutes": ["양식/회의록 양식.md"],
        "doc_review": ["체크리스트/계약서 검토 체크리스트.md", "체크리스트/기안문 체크리스트.md"],
        "erp_sales_briefing": ["양식/브리핑 양식.md"], "market_research": ["양식/조사 보고서 양식.md"],
        "weekly_report": ["양식/주간 보고 양식.md"], "polish_translate": ["기준/문체 기준.md"]}
ERP_TOOLS = [
    {"name": "erp_sales_summary", "title": "ERP 매출 요약 조회", "description": "지점별 매출",
     "input_schema": {"type": "object", "properties": {"period": {"type": "string"}}, "required": ["period"]},
     "annotations": {"readOnlyHint": True}, "kind": "read", "enabled": True},
    {"name": "erp_inventory", "title": "ERP 재고 조회", "description": "재고",
     "input_schema": {"type": "object", "properties": {"sku": {"type": "string"}}}, "annotations": {"readOnlyHint": True},
     "kind": "read", "enabled": True},
    {"name": "erp_order_approve", "title": "ERP 주문 승인", "description": "주문 승인(실행)",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
     "kind": "action", "enabled": True},
]
# em dash · en dash · 흔한 이모지 범위 / em dash, en dash and the common emoji ranges
BANNED = re.compile("[\u2014\u2013\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")


def eff_of(acting_user_id):
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True}, "nodes": {}, "mgmt": {}, "read": {}}


class SampleCase(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.access.list_members", return_value=[]))
        self.stack.enter_context(patch.object(app_settings, "AGENT_SAMPLES", True, create=True))
        self.stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))

    def erp_server(self, tools=None, name: str = "데모 MCP 서버 (ERP·EMS)") -> dict:
        return mcp_servers.create({"name": name, "description": "가상 ERP", "category": "erp",
                                   "url": "https://mcp.example.invalid/mock/mcp", "auth": {"type": "none"}, "timeout": 10,
                                   "tools": tools or ERP_TOOLS})

    def by_name(self) -> dict:
        return {a["name"]: a for a in agents_store.list_agents()}


class SeedTests(SampleCase):
    def test_an_empty_db_gets_five_without_the_erp_connectors_and_the_sixth_later(self):
        self.assertEqual(agents_store.list_agents(), [])
        added = agent_samples.seed()
        self.assertEqual(sorted(added), sorted(s for s in agent_samples.SLUGS if s != "erp_sales_briefing"))
        self.assertEqual(set(self.by_name()), {NAMES[s] for s in added})
        self.assertNotIn("erp_sales_briefing", agent_samples.marks())               # 다음 기동 때 다시 / retried next boot
        server = self.erp_server()
        self.assertEqual(agent_samples.seed(), ["erp_sales_briefing"])
        erp = self.by_name()["ERP 매출 브리핑"]
        m = agents_store.get_version(erp["id"], 1)["manifest"]
        want = [mcp_servers.tool_connector_id(server["id"], "erp_sales_summary"),
                mcp_servers.tool_connector_id(server["id"], "erp_inventory")]
        self.assertEqual(m["tools"]["connectors"], want)                                # 조회형 둘만 / the two read tools only
        self.assertNotIn(mcp_servers.tool_connector_id(server["id"], "erp_order_approve"), m["tools"]["connectors"])
        self.assertEqual(len(agents_store.list_agents()), 6)

    def test_manifests_pass_strict_normalization_and_bundles_hold_the_instructions(self):
        self.erp_server()
        agent_samples.seed()
        agents = self.by_name()
        self.assertEqual(set(agents), set(NAMES.values()))
        for slug, name in NAMES.items():
            ag = agents[name]
            self.assertEqual((ag["owner"], ag["status"], ag["current_version"]), ("", "published", 1), slug)
            v = agents_store.get_version(ag["id"], 1)
            self.assertEqual(v["note"], agent_samples.NOTE)
            m = v["manifest"]
            self.assertEqual(agents_store.normalize_manifest(m, "", strict=True), m, slug)   # 다시 넣어도 같다 / stable
            self.assertEqual(m["folder"], FOLDERS[slug], slug)
            self.assertEqual([b["label"] for b in m["buttons"]], LABELS[slug], slug)
            self.assertTrue(all(b["prompt"] and len(b["label"]) <= agents_store.LABEL_MAX for b in m["buttons"]), slug)
            self.assertFalse(m["tools"]["code"], slug)
            bundle = agents_store.bundle_dir(ag["id"], 1)
            name_, text = agents_store.read_instructions(bundle)
            self.assertEqual(name_, ".ai365/agent.md", slug)
            self.assertIn("ref_read", text, slug)                                       # 일하는 순서가 있다 / has the steps
            self.assertIn("한국어", text, slug)
            for ref in REFS[slug]:
                body = (bundle / ref).read_text(encoding="utf-8")
                self.assertTrue(30 <= len(body.splitlines()) <= 80, (slug, ref, len(body.splitlines())))
                self.assertIn(ref.split("/")[-1].rsplit(".", 1)[0], text, (slug, ref))   # 지시문이 그 자료를 가리킨다
            self.assertEqual(agents_store.instruction_warnings(bundle), [])
        tools = {s: agents_store.get_version(agents[NAMES[s]]["id"], 1)["manifest"]["tools"] for s in NAMES}
        self.assertEqual({s: (t["web"], t["files"], bool(t["connectors"])) for s, t in tools.items()},
                         {"meeting_minutes": (False, True, False), "doc_review": (False, True, False),
                          "erp_sales_briefing": (False, False, True), "market_research": (True, True, False),
                          "weekly_report": (False, True, False), "polish_translate": (False, True, False)})

    def test_seeding_twice_adds_nothing_and_a_deleted_sample_stays_deleted(self):
        self.erp_server()
        self.assertEqual(len(agent_samples.seed()), 6)
        self.assertEqual(agent_samples.seed(), [])
        self.assertEqual(len(agents_store.list_agents()), 6)
        gone = self.by_name()["문서 검토"]
        agents_store.delete_agent_rows(gone["id"])
        agents_store.remove_agent_files(gone["id"])
        self.assertEqual(agent_samples.seed(), [])
        self.assertNotIn("문서 검토", self.by_name())
        self.assertEqual(sorted(agent_samples.marks()), sorted(agent_samples.SLUGS))

    def test_existing_user_agents_do_not_stop_the_samples_and_the_switch_turns_them_off(self):
        agents_store.create_agent("7", "내가 만든 에이전트", "")
        with patch.object(app_settings, "AGENT_SAMPLES", False):
            self.assertEqual(agent_samples.seed(), [])
            self.assertEqual(len(agents_store.list_agents()), 1)
            self.assertEqual(agent_samples.marks(), [])
        self.assertEqual(len(agent_samples.seed()), 5)                                  # 표식으로만 판단 / marks decide
        self.assertEqual(len(agents_store.list_agents()), 6)

    def test_the_erp_sample_waits_for_read_connectors_on_one_server(self):
        self.erp_server([dict(t, kind="action") if t["name"] == "erp_inventory" else t for t in ERP_TOOLS])
        agent_samples.seed()
        self.assertNotIn("ERP 매출 브리핑", self.by_name())                               # 재고 조회가 실행형 / inventory is action-kind
        self.assertNotIn("erp_sales_briefing", agent_samples.marks())
        self.assertIsNone(agent_samples.find_connectors(["erp_sales_summary", "erp_inventory"]))
        second = self.erp_server(name="두 번째 데모 MCP")
        ids = agent_samples.find_connectors(["erp_sales_summary", "erp_inventory"])
        self.assertEqual(ids, [mcp_servers.tool_connector_id(second["id"], "erp_sales_summary"),
                               mcp_servers.tool_connector_id(second["id"], "erp_inventory")])
        self.assertEqual(agent_samples.seed(), ["erp_sales_briefing"])

    def test_a_failure_never_raises_and_leaves_no_half_agent(self):
        with patch.object(agents_store, "write_version_from", side_effect=OSError("disk")):
            self.assertEqual(agent_samples.seed(), [])
        self.assertEqual(agents_store.list_agents(), [])
        self.assertEqual(agent_samples.marks(), [])
        self.assertEqual(len(agent_samples.seed()), 5)

    def test_regular_users_see_the_cards(self):
        self.erp_server()
        agent_samples.seed()
        cards = agents_api.list_agents(acting_user_id="8")["agents"]
        self.assertEqual({c["name"] for c in cards}, set(NAMES.values()))
        self.assertTrue(all(c["owner_name"] == "관리자" and not c["mine"] and c["status"] == "published" for c in cards))
        self.assertEqual(cards[0]["name"], "회의록 정리")                                  # 표 순서대로 보인다 / the table order


class SourceTests(unittest.TestCase):
    def test_example_folders_exist_with_text_files_and_no_secret_names(self):
        base = agent_samples.EXAMPLE_FOLDERS
        self.assertEqual(sorted(p.name for p in base.iterdir() if p.is_dir()),
                         sorted(["회의 메모", "검토할 문서", "이번 주 메모", "다듬을 문서"]))
        counts = {p.name: len([f for f in p.iterdir() if f.is_file()]) for p in base.iterdir() if p.is_dir()}
        self.assertTrue(2 <= counts["회의 메모"] <= 3, counts)
        self.assertEqual(counts["검토할 문서"], 2)
        self.assertTrue(5 <= counts["이번 주 메모"] <= 6, counts)
        self.assertTrue(1 <= counts["다듬을 문서"] <= 2, counts)
        for f in base.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(base).as_posix()
            self.assertIn(f.suffix.lower(), (".md", ".txt"), rel)                        # 글 파일만 / text only
            self.assertIsNone(agents_store.skip_reason(agents_store.clean_rel(rel)), rel)
            f.read_text(encoding="utf-8")                                                # UTF-8 로 읽힌다 / reads as UTF-8

    def test_no_dashes_or_emoji_in_any_source_text(self):
        seen = 0
        for f in agent_samples.SAMPLES_DIR.rglob("*"):
            if not f.is_file() or f.suffix.lower() not in (".md", ".txt", ".json"):
                continue
            seen += 1
            text = f.read_text(encoding="utf-8")
            bad = BANNED.findall(text)
            self.assertEqual(bad, [], f.relative_to(agent_samples.SAMPLES_DIR).as_posix())
        self.assertGreaterEqual(seen, 6 * 3 + 11)

    def test_every_sample_has_a_manifest_and_instructions(self):
        for slug in agent_samples.SLUGS:
            raw, files = agent_samples.source(slug)
            self.assertEqual(raw["name"], NAMES[slug])
            self.assertTrue((files / ".ai365" / "agent.md").is_file(), slug)
            for ref in REFS[slug]:
                self.assertTrue((files / ref).is_file(), (slug, ref))
            self.assertFalse((files / ".ai365" / "agent.json").exists(), slug)
        erp, _ = agent_samples.source("erp_sales_briefing")
        self.assertEqual(erp["connector_tools"], ["erp_sales_summary", "erp_inventory"])


class StructuredResultTests(SampleCase):
    def test_agent_chats_get_the_structured_result_and_agentic_keeps_the_text(self):
        import httpx
        server = self.erp_server()
        cid = mcp_servers.tool_connector_id(server["id"], "erp_sales_summary")

        def handle(request):
            body = json.loads(request.content)
            if body.get("id") is None:
                return httpx.Response(202)
            res = ({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "F", "version": "1"}}
                   if body["method"] == "initialize" else
                   {"content": [{"type": "text", "text": "12월 전체 매출 98억"}],
                    "structuredContent": {"by_branch": [{"branch": "서울", "sales": 1}]}})
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": res})
        self.stack.enter_context(patch.object(agentic_mcp, "TRANSPORT", httpx.MockTransport(handle)))
        self.stack.enter_context(patch("app.flow_api_call.check_url"))
        ok, _s, detail, _e = agentic_mcp.call(cid, '{"period": "2026-12"}')
        self.assertEqual((ok, detail), (True, "12월 전체 매출 98억"))                     # Agentic 은 종전대로 / unchanged
        ok, _s, detail, _e = agentic_mcp.call(cid, '{"period": "2026-12"}', data=True)
        self.assertTrue(ok)
        self.assertTrue(detail.startswith("12월 전체 매출 98억\n[구조화 결과]\n"))
        self.assertIn('"branch": "서울"', detail)
        self.assertIsNotNone(connectors.get_connector(cid))


if __name__ == "__main__":
    unittest.main()
