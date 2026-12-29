# -*- coding: utf-8 -*-
"""배포된 에이전트 API(2026-12-26, agents_contract5 C · D · E · H): 서버 폴더 묶음 → 양식 제안(모델 · 규칙) → 써 보기(써 보기 판 · 대화 ·
agent.json) → 배포(판 번호 · 임시 묶음 정리) → 다시 배포(변경 메모) · 카드 보이기(published 는 모두, draft · unpublished 는 만든 사람) ·
판 고정(옛 대화는 옛 판) · 되돌리기 · 내리기(새 대화 409 · 보내기 409 · 읽기 200) · 지우기(대화 · 판 · 묶음) · 가드(m_agentic 없는 사람의
대화 · 남의 에이전트 403 · 신원 모양 · 원격 규칙) · 브라우저 묶음 올리기(공격 경로 422 · 규칙 · 남의 묶음) · Agentic 쪽(세션 목록에서 빠짐 ·
세션 응답의 agent · 설정 깃발 · /extract · /commands · 폴더 붙이기 · 꼭 필요한 폴더). 실 DB · 네트워크 · 실제 모델 없음(가짜 모델).

Deployed-agent API (2026-12-26, agents_contract5 C, D, E and H): server-folder bundles → form suggestions (model and rules) →
preview (preview version, chat, agent.json) → deploy (numbering, staging cleanup) → redeploy (change notes), card visibility,
pinned versions, rollback, unpublishing (409 for new chats and sends, 200 for reads), deletion (chats, versions, bundles),
guards (chats without m_agentic, 403 on someone else's agent, identity shape, the remote rules), browser uploads (hostile paths
422, rules, foreign bundles) and the Agentic side (left out of the session list, the session's agent, settings flags, /extract,
/commands, folder attach and required folders). No real DB, network or model (fake model)."""
import asyncio
import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from test_agentic_browser import FakeModel, docx_bytes, stream_via_calls
from app import agentic_api, agentic_browser as ab, agentic_runner as runner, agentic_store, agents_api, agents_store
from app import settings as app_settings

LOCAL = ("127.0.0.1", 50000)
REMOTE = ("10.0.0.5", 50000)
MEMBERS = [{"no": 7, "name": "김가람"}, {"no": 8, "name": "이나래"}]   # 가짜 이름 / fictional names
MANIFEST = {"name": "검토 도우미", "description": "문서를 양식대로 검토합니다",
            "buttons": [{"label": "문서 검토", "prompt": "이 문서를 양식대로 검토해 줘"}],
            "tools": {"web": False, "files": True, "connectors": [], "code": False}, "folder": "optional", "model": "",
            "effort": "auto"}


def eff_of(acting_user_id):
    """권한 함수 대역: '' = 슈퍼(None), 7 = m_agentic 있음, 그 밖 숫자 = 없음 / stand-in for resources_api._eff"""
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True, "m_agentic": True} if aid == "7" else {"m_home": True},
            "nodes": {}, "mgmt": {}, "read": {}}


class AgentsCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.proj = self.make_proj("검토_프로젝트", {"AGENTS.md": "답은 항상 '【검토 결과】'로 시작한다. V1-MARKER\n",
                                                  "양식.md": "1. 요약\n2. 문제점\n", ".env": "SECRET=1\n", ".git/HEAD": "ref"})
        agentic_store.put_settings({"allowed_folders": [self.root]})
        self.local_sid = agentic_store.create_session("", self.proj)["id"]
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.access.list_members", return_value=MEMBERS))
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", side_effect=AssertionError("unexpected web")))
        self.stack.enter_context(patch("app.notify.send_mail", side_effect=AssertionError("unexpected mail")))
        self.stack.enter_context(patch("app.llm.stream", stream_via_calls))
        self.stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))
        self.fake = FakeModel()
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=self.fake))
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        ab.PENDING.clear()
        ab._FINISHED.clear()
        self.app = FastAPI()
        self.app.include_router(agentic_api.router)
        self.app.include_router(agents_api.router)

    async def asyncTearDown(self):
        ab.cancel_all("테스트 끝 / test over")
        for r in list(runner.REGISTRY.values()):
            if r.alive:
                r.task.cancel()
                await asyncio.wait({r.task}, timeout=5)
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        runner.LOOP = None
        ab.PENDING.clear()
        ab._FINISHED.clear()

    def make_proj(self, name: str, files: dict) -> str:
        folder = os.path.join(self.root, name)
        for rel, data in files.items():
            p = os.path.join(folder, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(data)
        return folder

    def llm(self, value=None, error: Exception | None = None):
        """양식 제안 · 변경 메모의 가벼운 모델 대역 / the lite model of suggestions and notes"""
        seen = []

        def fake(prompt, system=None, json_mode=False, tools=None, tier="main"):
            seen.append({"prompt": prompt, "system": system, "json_mode": json_mode, "tier": tier})
            if error is not None:
                raise error
            return value
        self.stack.enter_context(patch("app.llm.generate", side_effect=fake))
        return seen

    async def req(self, method: str, path: str, json=None, content=None, client=LOCAL, headers=None):
        transport = httpx.ASGITransport(app=self.app, client=client)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            return await c.request(method, path, json=json, content=content, headers=headers)

    async def ok(self, method: str, path: str, json=None, **kw) -> dict:
        r = await self.req(method, path, json, **kw)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    async def bundle(self, who: str = "", sid: str | None = None) -> dict:
        return await self.ok("POST", "/api/agents/bundles", {"acting_user_id": who, "session_id": sid or self.local_sid})

    async def deploy(self, who: str = "", manifest: dict | None = None, agent_id: str | None = None, note: str | None = None,
                     bundle_id: str | None = None) -> dict:
        bid = bundle_id or (await self.bundle(who))["bundle_id"]
        body = {"acting_user_id": who, "bundle_id": bid, "manifest": manifest or MANIFEST}
        if agent_id:
            body["agent_id"] = agent_id
        if note is not None:
            body["note"] = note
        return (await self.ok("POST", "/api/agents/deploy", body))["agent"]

    async def chat(self, agent_id: str, who: str = "8", preview: bool = False) -> dict:
        return (await self.ok("POST", f"/api/agents/{agent_id}/chats", {"acting_user_id": who, "preview": preview}))["session"]

    async def send(self, sid: str, text: str, who: str = "8", **kw):
        return await self.req("POST", f"/api/agentic/sessions/{sid}/messages", {"acting_user_id": who, "text": text}, **kw)

    def set_rules(self, text: str) -> None:
        with open(os.path.join(self.proj, "AGENTS.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


# ────────────────────────────────────────────────────────
# 묶음 · 양식 · 써 보기 · 배포 / bundles, forms, preview and deploy
# ────────────────────────────────────────────────────────

class FlowTests(AgentsCase):
    async def test_local_bundle_draft_preview_deploy_and_redeploy(self):
        b = await self.bundle()
        self.assertRegex(b["bundle_id"], r"^bdl_[0-9a-f]{32}$")
        self.assertEqual((b["files"], b["linked_agent"]), (2, None))
        self.assertIn({"path": ".env", "reason": agents_store.REASON_ENV}, b["skipped"])
        self.assertIn({"path": ".git", "reason": agents_store.REASON_DIR}, b["skipped"])
        # 수정 라운드 X2 · X1: 넣은 파일(경로순) · warnings(AGENTS.md 가 있어 없음) / fix round X2, X1: included files and warnings
        self.assertEqual([r["path"] for r in b["included"]], ["AGENTS.md", "양식.md"])
        self.assertEqual(b["warnings"], [])
        self.assertEqual(await self.ok("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id="), b)
        # 새 에이전트 제안: 모델 답(json_mode 의 llm.generate 는 파싱한 dict 를 돌려준다, 연결 도구는 제안하지 않는다)
        # A new agent's suggestion: llm.generate with json_mode returns the parsed dict; no connectors are suggested
        seen = self.llm({"name": "양식 검토 에이전트" + "가" * 40, "description": "양식대로 검토",
                         "buttons": [{"label": "검토 시작", "prompt": "검토해 줘"}],
                         "tools": {"web": True, "files": True, "connectors": ["cn_x"]}, "folder": "required"})
        d = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"]})
        self.assertEqual(d["note"], "")
        self.assertEqual(len(d["manifest"]["name"]), agents_store.NAME_MAX)
        self.assertEqual(d["manifest"]["tools"], {"web": True, "files": True, "connectors": [], "code": False})
        self.assertEqual((d["manifest"]["folder"], d["manifest"]["buttons"]), ("required", [{"label": "검토 시작", "prompt": "검토해 줘"}]))
        self.assertEqual((seen[0]["tier"], seen[0]["json_mode"]), ("lite", True))
        self.assertIn("V1-MARKER", seen[0]["prompt"])
        self.assertIn("양식.md", seen[0]["prompt"])
        # 써 보기: draft 에이전트 + 써 보기 판 + 써 보기 대화 + 폴더의 agent.json / preview: draft agent, v0, chat, agent.json
        p = await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST})
        ag, s = p["agent"], p["session"]
        self.assertRegex(ag["id"], r"^agt_[0-9a-f]{10}$")
        self.assertEqual((ag["status"], ag["version"], ag["mine"], ag["owner_name"], ag["name"]),
                         ("draft", 0, True, "관리자", "검토 도우미"))
        self.assertEqual(ag["manifest"], MANIFEST)
        self.assertEqual((s["kind"], s["perm_mode"], s["agent_id"], s["agent_version"], s["folder"], s["title"]),
                         ("agent", "agent", ag["id"], 0, "", "검토 도우미"))
        self.assertEqual(s["agent"], {"id": ag["id"], "name": "검토 도우미", "description": "문서를 양식대로 검토합니다",
                                      "version": 0, "status": "draft", "preview": True, "folder": "optional",
                                      "buttons": MANIFEST["buttons"],
                                      "tools": {"web": False, "files": True, "connectors": [], "code": False}})
        link = json.loads(Path(self.proj, ".ai365", "agent.json").read_text(encoding="utf-8"))
        self.assertEqual(link, {"id": ag["id"]})
        # 다시 써 보기: 판 0 을 덮어쓰고 옛 써 보기 대화는 지운다 / a second preview overwrites v0 and drops the old preview chat
        p2 = await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST,
                                                            "agent_id": ag["id"]})
        self.assertNotEqual(p2["session"]["id"], s["id"])
        self.assertIsNone(agentic_store.get_session(s["id"]))
        # 배포: 같은 묶음으로 / deploy with the same bundle
        dep = await self.deploy(agent_id=ag["id"], bundle_id=b["bundle_id"], note="첫 배포")
        self.assertEqual((dep["id"], dep["status"], dep["version"]), (ag["id"], "published", 1))
        r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST})
        self.assertEqual(r.status_code, 404)                                           # 임시 묶음은 끝났다 / staging is gone
        self.assertFalse(agents_store.staging_files_dir(b["bundle_id"]).exists())
        # 다시 묶으면 연결된 에이전트가 보인다 · 바뀐 파일이 없으면 메모가 그 말 / linked agent, no-change note
        b2 = await self.bundle()
        self.assertEqual(b2["linked_agent"], {"id": ag["id"], "name": "검토 도우미", "status": "published", "current_version": 1})
        self.llm(error=RuntimeError("모델 없음"))
        d2 = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b2["bundle_id"], "agent_id": ag["id"]})
        self.assertEqual((d2["manifest"], d2["note"]), (MANIFEST, "바뀐 파일 없음"))
        self.assertEqual(d2["linked_agent"]["id"], ag["id"])
        self.set_rules("답은 항상 '【검토 결과】'로 시작한다. V2-MARKER\n")
        b3 = await self.bundle()
        d3 = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b3["bundle_id"], "agent_id": ag["id"]})
        self.assertEqual(d3["note"], "파일 1개 변경")                                  # 모델 실패 → 규칙 / rules on failure
        notes = self.llm("지시문의 표식을 V2 로 바꿈\n")
        d4 = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b3["bundle_id"], "agent_id": ag["id"]})
        self.assertEqual(d4["note"], "지시문의 표식을 V2 로 바꿈")
        self.assertIn("[변경] AGENTS.md", notes[0]["prompt"])
        self.assertIn("+답은 항상 '【검토 결과】'로 시작한다. V2-MARKER", notes[0]["prompt"])
        v2 = await self.deploy(agent_id=ag["id"], bundle_id=b3["bundle_id"], note=d4["note"])
        self.assertEqual(v2["version"], 2)
        got = await self.ok("GET", f"/api/agents/{ag['id']}?acting_user_id=")
        self.assertEqual([(v["n"], v["note"], v["current"]) for v in got["versions"]],
                         [(2, "지시문의 표식을 V2 로 바꿈", True), (1, "첫 배포", False)])
        self.assertEqual(got["versions"][0]["files"], 2)        # AGENTS · 양식(agent.json 은 묶지 않는다, X2) / no agent.json (X2)
        self.assertEqual(got["agent"]["manifest"], MANIFEST)
        self.assertFalse((agents_store.bundle_dir(ag["id"], 2) / ".ai365" / "agent.json").exists())

    async def test_draft_falls_back_to_the_rules_when_the_model_fails(self):
        b = await self.bundle()
        self.llm(error=RuntimeError("503"))
        d = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"]})
        m = d["manifest"]
        self.assertEqual((m["name"], m["description"], m["buttons"]),
                         ("검토_프로젝트", "답은 항상 '【검토 결과】'로 시작한다. V1-MARKER", []))
        self.assertEqual((m["tools"], m["folder"], d["note"]),
                         ({"web": True, "files": True, "connectors": [], "code": False}, "optional", ""))
        for odd in ("이건 JSON 이 아니다", ["목록"], None):
            self.llm(odd)
            self.assertEqual((await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"]}))
                             ["manifest"]["name"], "검토_프로젝트")
        self.llm(json.dumps({"name": "글로 온 제안"}, ensure_ascii=False))   # 글로 와도 읽는다 / text answers are parsed too
        self.assertEqual((await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"]}))
                         ["manifest"]["name"], "글로 온 제안")

    async def test_two_deploys_of_one_bundle_make_one_version_and_never_an_empty_one(self):
        b = await self.bundle()
        body = {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST}
        r1, r2 = await asyncio.gather(self.req("POST", "/api/agents/deploy", body), self.req("POST", "/api/agents/deploy", body))
        codes = sorted([r1.status_code, r2.status_code])
        self.assertEqual(codes, [200, 404], (r1.text, r2.text))
        ag = (r1 if r1.status_code == 200 else r2).json()["agent"]
        self.assertEqual(len(agents_store.list_agents()), 1)                          # 두 번째 에이전트도 없다 / no second agent
        self.assertEqual([v["n"] for v in agents_store.list_versions(ag["id"])], [1])
        self.assertEqual(agents_store.get_version(ag["id"], 1)["files"], 2)           # 빈 판이 아니다 / not empty
        with self.assertRaises(FileNotFoundError):
            agents_store._copy_bundle(agents_store.staging_files_dir(b["bundle_id"]), Path(self.root) / "x" / "files")
        b2 = await self.bundle()
        p = await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b2["bundle_id"], "manifest": MANIFEST,
                                                           "agent_id": ag["id"]})
        self.assertEqual(p["agent"]["version"], 1)
        agents_store.remove_staging(b2["bundle_id"])                                  # 1시간이 지난 것처럼 / as if expired
        r = await self.req("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b2["bundle_id"], "manifest": MANIFEST})
        self.assertEqual(r.status_code, 404)

    async def test_hidden_agents_do_not_reveal_their_chat_lists_and_data_folders_are_not_bundled(self):
        b = await self.bundle()
        draft = (await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"],
                                                               "manifest": MANIFEST}))["agent"]
        self.assertEqual((await self.req("GET", f"/api/agents/{draft['id']}/chats?acting_user_id=8")).status_code, 404)
        self.assertEqual((await self.req("GET", f"/api/agents/{draft['id']}/chats?acting_user_id=")).status_code, 200)
        pub = await self.deploy()
        mine = await self.chat(pub["id"], who="8")
        await self.ok("POST", f"/api/agents/{pub['id']}/status", {"acting_user_id": "", "status": "unpublished"})
        rows = (await self.ok("GET", f"/api/agents/{pub['id']}/chats?acting_user_id=8"))["sessions"]
        self.assertEqual([r["id"] for r in rows], [mine["id"]])                       # 내 대화가 있으면 읽기는 된다 / mine stay readable
        data = agents_store.data_dir()
        inner = os.path.join(str(data), "knowledge")
        os.makedirs(inner, exist_ok=True)
        agentic_store.put_settings({"allowed_folders": [self.root, str(data)]})
        dsid = agentic_store.create_session("", inner)["id"]
        r = await self.req("POST", "/api/agents/bundles", {"acting_user_id": "", "session_id": dsid})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, agents_api.DATA_FOLDER))

    async def test_manifest_errors_are_422_and_missing_things_404(self):
        b = await self.bundle()
        for bad in ({**MANIFEST, "name": ""}, {**MANIFEST, "buttons": [{"label": "x" * 21, "prompt": "p"}]},
                    {**MANIFEST, "folder": "sometimes"}, {**MANIFEST, "tools": {"web": "yes"}}, None):
            r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": bad})
            self.assertEqual(r.status_code, 422, bad)
        r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": "bdl_" + "0" * 32, "manifest": MANIFEST})
        self.assertEqual(r.status_code, 404)
        r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": "../../x", "manifest": MANIFEST})
        self.assertEqual(r.status_code, 404)
        r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST,
                                                          "agent_id": "agt_0000000000"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual((await self.req("GET", "/api/agents/agt_0000000000?acting_user_id=")).status_code, 404)
        self.assertEqual((await self.req("POST", "/api/agents/bundles", {"acting_user_id": "", "session_id": "ag_nope"})).status_code,
                         404)


# ────────────────────────────────────────────────────────
# 보이기 · 판 고정 · 되돌리기 · 내리기 · 지우기 / visibility, pinning, rollback, unpublish, delete
# ────────────────────────────────────────────────────────

class VersionTests(AgentsCase):
    async def test_cards_are_published_for_everyone_and_drafts_for_their_creator(self):
        pub = await self.deploy()
        # 같은 폴더는 이제 pub 에 이어진다(X2), 초안은 다른 폴더에서 / the same folder now links to pub (X2), so the draft uses another
        other = agentic_store.create_session("", self.make_proj("초안_폴더", {"AGENTS.md": "초안 지시\n"}))["id"]
        b = await self.bundle("", other)
        draft = (await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"],
                                                               "manifest": {**MANIFEST, "name": "초안"}}))["agent"]
        theirs = await self.ok("GET", "/api/agents?acting_user_id=8")
        # 6차(2026-12-27): file_pick(F) · ask · checks · todo(C · D · M) · view · attach_images(L · L2) · agent_test(G) 깃발이 더해졌다
        # Phase 6 flags added (agent_test = G, the deploy dialog's test line)
        self.assertEqual(theirs["features"], {"agents": True, "code_run": False, "file_pick": True, "ask": True, "checks": True,
                                              "todo": True, "view": True, "attach_images": True, "agent_test": True})
        self.assertEqual([c["id"] for c in theirs["agents"]], [pub["id"]])
        card = theirs["agents"][0]
        self.assertEqual(card, {"id": pub["id"], "name": "검토 도우미", "description": "문서를 양식대로 검토합니다",
                                "owner_name": "관리자", "mine": False, "status": "published", "version": 1,
                                "updated": card["updated"], "buttons": 1, "folder": "optional",
                                "tools": {"web": False, "files": True, "connectors": 0, "code": False}})
        mine = await self.ok("GET", "/api/agents?acting_user_id=")
        self.assertEqual({c["id"]: c["status"] for c in mine["agents"]}, {pub["id"]: "published", draft["id"]: "draft"})
        self.assertEqual((await self.req("GET", f"/api/agents/{draft['id']}?acting_user_id=8")).status_code, 404)
        other_view = await self.ok("GET", f"/api/agents/{pub['id']}?acting_user_id=8")
        self.assertNotIn("versions", other_view)
        self.assertEqual(other_view["agent"]["manifest"], MANIFEST)
        self.assertEqual((await self.req("GET", "/api/agents?acting_user_id=abc")).status_code, 403)

    async def test_chats_keep_their_version_through_redeploy_rollback_and_unpublish(self):
        ag = await self.deploy()
        a = await self.chat(ag["id"])
        self.assertEqual((a["owner"], a["agent_version"], a["agent"]["version"], a["agent"]["preview"]), ("8", 1, 1, False))
        self.set_rules("V2-MARKER\n")
        await self.deploy(agent_id=ag["id"], manifest={**MANIFEST, "name": "검토 도우미 2"})
        b = await self.chat(ag["id"])
        self.assertEqual((b["agent_version"], b["title"]), (2, "검토 도우미 2"))
        self.assertEqual(agentic_store.get_session(a["id"])["agent_version"], 1)       # 옛 대화는 그대로 / the old chat stays
        rb = await self.ok("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "", "n": 1})
        self.assertEqual((rb["agent"]["version"], rb["agent"]["name"]), (1, "검토 도우미"))
        c = await self.chat(ag["id"])
        self.assertEqual(c["agent_version"], 1)
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "", "n": 9})).status_code,
                         404)
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "", "n": 0})).status_code,
                         422)
        # 내리기: 새 대화 409 · 보내기 409 · 읽기 200 · 목록에서 빠짐 / unpublish
        un = await self.ok("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "", "status": "unpublished"})
        self.assertEqual(un["agent"]["status"], "unpublished")
        r = await self.req("POST", f"/api/agents/{ag['id']}/chats", {"acting_user_id": "8"})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, "이 에이전트는 지금 쓸 수 없습니다"))
        self.assertEqual((await self.send(a["id"], "안녕")).status_code, 409)
        self.assertEqual((await self.req("GET", f"/api/agentic/sessions/{a['id']}?acting_user_id=8")).status_code, 200)
        self.assertEqual((await self.req("GET", f"/api/agentic/sessions/{a['id']}/events?acting_user_id=8")).status_code, 200)
        self.assertEqual((await self.ok("GET", "/api/agents?acting_user_id=8"))["agents"], [])
        self.assertEqual((await self.ok("GET", f"/api/agents/{ag['id']}/chats?acting_user_id=8"))["sessions"][0]["id"], c["id"])
        self.assertEqual((await self.ok("GET", f"/api/agents/{ag['id']}?acting_user_id="))["agent"]["status"], "unpublished")
        await self.ok("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "", "status": "published"})
        self.fake.script.append({"text": "다시 됩니다"})
        self.assertEqual((await self.send(a["id"], "안녕")).status_code, 200)
        self.assertTrue(await runner.join(a["id"], 30))
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/status",
                                         {"acting_user_id": "", "status": "odd"})).status_code, 422)

    async def test_publishing_needs_a_version_and_previews_belong_to_the_creator(self):
        b = await self.bundle()
        ag = (await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"],
                                                            "manifest": MANIFEST}))["agent"]
        r = await self.req("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "", "status": "published"})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, agents_api.NOTHING_DEPLOYED))
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/chats", {"acting_user_id": ""})).status_code, 409)
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/chats",
                                         {"acting_user_id": "8", "preview": True})).status_code, 403)
        s = await self.chat(ag["id"], who="", preview=True)
        self.assertEqual((s["agent_version"], s["agent"]["preview"]), (0, True))
        rows = (await self.ok("GET", f"/api/agents/{ag['id']}/chats?acting_user_id="))["sessions"]
        self.assertTrue(all(row["preview"] and row["version"] == 0 for row in rows))
        self.assertEqual(set(rows[0]) - set(agentic_store.light(agentic_store.get_session(s["id"]))), {"preview", "version"})

    async def test_delete_removes_chats_versions_and_bundles(self):
        ag = await self.deploy()
        theirs = await self.chat(ag["id"], who="8")
        mine = await self.chat(ag["id"], who="")
        self.assertTrue(agents_store.bundle_dir(ag["id"], 1).is_dir())
        self.assertEqual((await self.req("DELETE", f"/api/agents/{ag['id']}?acting_user_id=8")).status_code, 403)
        self.assertEqual((await self.req("DELETE", f"/api/agents/{ag['id']}?acting_user_id=7")).status_code, 403)
        self.assertEqual((await self.ok("DELETE", f"/api/agents/{ag['id']}?acting_user_id=")), {"ok": True})
        self.assertEqual((await self.req("GET", f"/api/agents/{ag['id']}?acting_user_id=")).status_code, 404)
        self.assertIsNone(agentic_store.get_session(theirs["id"]))
        self.assertIsNone(agentic_store.get_session(mine["id"]))
        self.assertEqual(agentic_store.agent_sessions(ag["id"]), [])
        self.assertFalse(agents_store.agent_dir(ag["id"]).exists())
        self.assertIsNone(agents_store.get_version(ag["id"], 1))


# ────────────────────────────────────────────────────────
# 가드 · 원격 / guards and remote clients
# ────────────────────────────────────────────────────────

class GuardTests(AgentsCase):
    async def test_people_without_agentic_chat_but_cannot_build_or_manage(self):
        ag = await self.deploy()
        s = await self.chat(ag["id"], who="8")
        self.fake.script.append({"text": "【검토 결과】 좋습니다"})
        r = await self.send(s["id"], "검토해 줘")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["session"]["agent"]["id"], ag["id"])
        self.assertTrue(await runner.join(s["id"], 30))
        evs = (await self.ok("GET", f"/api/agentic/sessions/{s['id']}/events?acting_user_id=8"))["events"]
        self.assertEqual([e["payload"]["text"] for e in evs if e["kind"] == "assistant"], ["【검토 결과】 좋습니다"])
        # 남의 대화는 볼 수 없다: 모두 404(수정 라운드 X7: 권한 없는 사람도 남의 id 는 404) / foreign chats stay closed (all 404, X7)
        self.assertEqual((await self.req("GET", f"/api/agentic/sessions/{s['id']}?acting_user_id=")).status_code, 404)
        self.assertEqual((await self.req("GET", f"/api/agentic/sessions/{s['id']}?acting_user_id=7")).status_code, 404)
        other = await self.chat(ag["id"], who="")
        r = await self.req("GET", f"/api/agentic/sessions/{other['id']}?acting_user_id=8")
        self.assertEqual((r.status_code, r.json()["detail"]), (404, "세션을 찾을 수 없습니다"))
        r = await self.req("GET", f"/api/agentic/sessions/{self.local_sid}?acting_user_id=8")
        self.assertEqual(r.status_code, 404)                                           # 남의 Agentic 세션도 / foreign Agentic too
        r = await self.req("GET", "/api/agentic/sessions/ag_0000000000?acting_user_id=8")
        self.assertEqual(r.status_code, 404)                                           # 없는 세션 / a missing one
        # 남의 에이전트 고치기는 Agentic 권한 문구보다 먼저 '만든 사람만'(X7) / NOT_MINE before the Agentic message (X7)
        for method, path, body in (("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "8", "n": 1}),
                                   ("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "8", "status": "published"}),
                                   ("POST", "/api/agents/deploy", {"acting_user_id": "8", "bundle_id": "bdl_" + "1" * 32,
                                                                   "manifest": MANIFEST, "agent_id": ag["id"]}),
                                   ("POST", "/api/agents/preview", {"acting_user_id": "8", "bundle_id": "bdl_" + "1" * 32,
                                                                    "manifest": MANIFEST, "agent_id": ag["id"]}),
                                   ("POST", "/api/agents/draft", {"acting_user_id": "8", "bundle_id": "bdl_" + "1" * 32,
                                                                  "agent_id": ag["id"]}),
                                   ("DELETE", f"/api/agents/{ag['id']}?acting_user_id=8", None)):
            r = await self.req(method, path, body)
            self.assertEqual((r.status_code, r.json()["detail"]), (403, agents_api.NOT_MINE), path)
        # 만들기 · 관리는 막힌다 / building and managing are closed
        for method, path, body in (("POST", "/api/agents/bundles", {"acting_user_id": "8", "session_id": self.local_sid}),
                                   ("POST", "/api/agents/preview", {"acting_user_id": "8", "bundle_id": "bdl_" + "1" * 32,
                                                                    "manifest": MANIFEST}),
                                   ("POST", "/api/agents/deploy", {"acting_user_id": "8", "bundle_id": "bdl_" + "1" * 32,
                                                                   "manifest": MANIFEST}),
                                   ("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "8", "n": 1}),
                                   ("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "8", "status": "unpublished"}),
                                   ("POST", f"/api/agents/{ag['id']}/rollback", {"acting_user_id": "7", "n": 1}),
                                   ("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "7", "status": "unpublished"})):
            r = await self.req(method, path, body)
            self.assertEqual(r.status_code, 403, (path, body, r.text))
        self.assertEqual((await self.req("GET", "/api/agentic/sessions?acting_user_id=8")).status_code, 403)
        self.assertEqual((await self.req("POST", f"/api/agents/{ag['id']}/chats", {"acting_user_id": "x1"})).status_code, 403)

    async def test_remote_clients_use_agents_but_never_bundle_a_server_folder(self):
        ag = await self.deploy()
        self.assertEqual((await self.req("GET", "/api/agents?acting_user_id=", client=REMOTE)).status_code, 200)
        r = await self.req("POST", "/api/agents/bundles", {"acting_user_id": "", "session_id": self.local_sid}, client=REMOTE)
        self.assertEqual(r.status_code, 403)
        browser = agentic_store.create_session("", "내 폴더", kind="browser")
        rb = await self.req("POST", "/api/agents/bundles", {"acting_user_id": "", "session_id": browser["id"]}, client=REMOTE)
        self.assertEqual((rb.status_code, rb.json()["files"]), (200, 0))
        s = (await self.ok("POST", f"/api/agents/{ag['id']}/chats", {"acting_user_id": "8"}, client=REMOTE))["session"]
        self.assertEqual((await self.req("GET", f"/api/agentic/sessions/{s['id']}?acting_user_id=8", client=REMOTE)).status_code, 200)
        self.fake.script.append({"text": "원격 답"})
        self.assertEqual((await self.send(s["id"], "안녕", client=REMOTE)).status_code, 200)
        self.assertTrue(await runner.join(s["id"], 30))
        # 원격 써 보기는 서버 폴더에 agent.json 을 쓰지 않는다 / a remote preview never writes agent.json into a server folder
        fresh = self.make_proj("새_프로젝트", {"AGENTS.md": "새 지시\n"})
        fsid = agentic_store.create_session("", fresh)["id"]
        fb = await self.bundle(sid=fsid)
        await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": fb["bundle_id"], "manifest": MANIFEST},
                      client=REMOTE)
        self.assertFalse(Path(fresh, ".ai365", "agent.json").exists())


# ────────────────────────────────────────────────────────
# 브라우저 묶음 올리기 / browser bundle uploads
# ────────────────────────────────────────────────────────

class UploadTests(AgentsCase):
    async def test_uploads_filter_and_refuse_hostile_paths(self):
        browser = agentic_store.create_session("7", "내 폴더", kind="browser")
        b = await self.bundle("7", browser["id"])
        self.assertEqual((b["files"], b["bytes"], b["skipped"], b["linked_agent"]), (0, 0, [], None))
        url = f"/api/agents/bundles/{b['bundle_id']}/files?acting_user_id=7&path="
        r = await self.req("PUT", url + "AGENTS.md", content="지시".encode("utf-8"))
        self.assertEqual(r.json(), {"ok": True, "bytes": 6})
        # %2e%2e/x 와 %5C 는 쿼리에서 풀리면 ../x · 역슬래시다 / they decode to ../x and a backslash in the query
        for bad in ("../x", "/abs", "C:/x", "a\\b", "CON", "a/./b", "x:y", "a/", "", "%2e%2e/x", "a%5Cb", "nul.txt"):
            r = await self.req("PUT", url + bad, content=b"x")
            self.assertEqual(r.status_code, 422, (bad, r.text))
        r = await self.req("PUT", url + ".env", content=b"SECRET=1")
        self.assertEqual(r.json(), {"ok": False, "bytes": 0, "reason": agents_store.REASON_ENV})
        with patch.object(agents_store, "FILE_MAX_BYTES", 10):
            r = await self.req("PUT", url + "big.txt", content=b"x" * 11)
            self.assertEqual(r.json()["reason"], agents_store.REASON_BIG)
            r = await self.req("PUT", url + "big2.txt", content=b"x" * 50, headers={"content-length": "50"})
            self.assertEqual(r.json()["reason"], agents_store.REASON_BIG)
        self.assertEqual((await self.req("PUT", f"/api/agents/bundles/{b['bundle_id']}/files?acting_user_id=&path=a.txt",
                                         content=b"x")).status_code, 404)        # 남의 묶음 / someone else's bundle
        self.assertEqual((await self.req("PUT", f"/api/agents/bundles/{b['bundle_id']}/files?acting_user_id=8&path=a.txt",
                                         content=b"x")).status_code, 403)        # m_agentic 없음 / no m_agentic
        local = await self.bundle("")
        self.assertEqual((await self.req("PUT", f"/api/agents/bundles/{local['bundle_id']}/files?acting_user_id=&path=a.txt",
                                         content=b"x")).status_code, 409)        # 서버 폴더 묶음 / a server-folder bundle
        # agent.json 은 묶지 않는다(X2: 화면이 그 id 를 agent_id 로 넘긴다) / agent.json is never bundled (X2: agent_id instead)
        mine = agents_store.create_agent("7", "내 에이전트", "")
        r = await self.req("PUT", url + ".ai365/agent.json", content=json.dumps({"id": mine["id"]}).encode())
        self.assertEqual(r.json(), {"ok": False, "bytes": 0, "reason": agents_store.REASON_LINKFILE})
        r = await self.req("PUT", url + "keys/id_rsa", content=b"KEY")
        self.assertEqual(r.json(), {"ok": False, "bytes": 0, "reason": agents_store.REASON_SECRET})
        files_dir = agents_store.staging_files_dir(b["bundle_id"])
        self.assertEqual(sorted(p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file()),
                         ["AGENTS.md"])
        view = await self.ok("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id=7")
        self.assertEqual((view["included"], view["warnings"]), ([{"path": "AGENTS.md", "bytes": 6}], []))
        self.assertNotIn({"path": ".ai365/agent.json", "reason": agents_store.REASON_LINKFILE}, view["skipped"])
        self.assertEqual((await self.req("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id=")).status_code, 404)
        self.assertEqual((await self.req("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id=8")).status_code, 403)
        dep = await self.deploy("7", bundle_id=b["bundle_id"], agent_id=mine["id"])
        self.assertEqual((dep["id"], dep["version"], dep["owner_name"]), (mine["id"], 1, "김가람"))


# ────────────────────────────────────────────────────────
# Agentic 쪽 / the Agentic side
# ────────────────────────────────────────────────────────

class AgenticSideTests(AgentsCase):
    async def test_session_views_flags_and_lists(self):
        ag = await self.deploy()
        chat = await self.chat(ag["id"], who="")
        listed = (await self.ok("GET", "/api/agentic/sessions?acting_user_id="))["sessions"]
        self.assertEqual([s["id"] for s in listed], [self.local_sid])                 # 에이전트 대화는 빠진다 / left out
        local = await self.ok("GET", f"/api/agentic/sessions/{self.local_sid}?acting_user_id=")
        self.assertEqual(local["session"]["agent"], {"id": ag["id"], "name": "검토 도우미", "status": "published",
                                                      "current_version": 1})
        browser = agentic_store.create_session("", "내 폴더", kind="browser")
        self.assertIsNone((await self.ok("GET", f"/api/agentic/sessions/{browser['id']}?acting_user_id="))["session"]["agent"])
        got = await self.ok("GET", f"/api/agentic/sessions/{chat['id']}?acting_user_id=")
        self.assertEqual(got["git"], {"repo": False, "browser": True})
        st = await self.ok("GET", "/api/agentic/settings?acting_user_id=")
        self.assertEqual((st["features"]["agents"], st["features"]["code_run"]), (True, False))
        self.assertEqual(set(st["sandbox"]), {"available", "engine", "version", "image", "reason"})
        self.assertFalse(st["sandbox"]["available"])
        self.assertEqual((await self.ok("GET", f"/api/agentic/sessions/{chat['id']}/commands?acting_user_id="))["commands"], [])
        for path in ("files", "changes", "outputs/download?path=a.txt"):
            sep = "&" if "?" in path else "?"
            r = await self.req("GET", f"/api/agentic/sessions/{chat['id']}/{path}{sep}acting_user_id=")
            self.assertEqual(r.status_code, 409, path)                                 # 서버 폴더가 없다 / no server folder
        r = await self.req("POST", "/api/agentic/sessions", {"acting_user_id": "", "folder": "x", "kind": "agent"})
        self.assertEqual(r.status_code, 422)                                           # 직접 만들 수 없다 / not creatable here

    async def test_slash_text_is_plain_and_patch_takes_only_title_and_folder(self):
        ag = await self.deploy(manifest={**MANIFEST, "folder": "required"})
        s = await self.chat(ag["id"], who="8")
        r = await self.send(s["id"], "/help")
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "폴더를 먼저 열어 주세요"))
        url = f"/api/agentic/sessions/{s['id']}"
        for body in ({"model": "gemini-3.5-flash"}, {"perm_mode": "auto"}, {"connectors": []}, {"effort": "low"},
                     {"browser_folder": "a/b"}, {"notify": True}):
            r = await self.req("PATCH", url, {"acting_user_id": "8", **body})
            self.assertEqual(r.status_code, 422, body)
        p = await self.ok("PATCH", url, {"acting_user_id": "8", "browser_folder": "내 문서", "title": "내 검토"})
        self.assertEqual((p["session"]["folder"], p["session"]["title"], p["session"]["perm_mode"]), ("내 문서", "내 검토", "agent"))
        self.fake.script.append({"text": "도움말이 아니라 보통 글입니다"})
        r = await self.send(s["id"], "/help")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(await runner.join(s["id"], 30))
        users = [e["payload"] for e in agentic_store.list_events(s["id"], 0, 100) if e["kind"] == "user"]
        self.assertEqual(users, [{"text": "/help"}])                                   # 명령이 아니다 / not a command
        detached = await self.ok("PATCH", url, {"acting_user_id": "8", "browser_folder": ""})
        self.assertEqual(detached["session"]["folder"], "")
        r = await self.req("PATCH", f"/api/agentic/sessions/{self.local_sid}", {"acting_user_id": "", "browser_folder": "x"})
        self.assertEqual(r.status_code, 422)                                           # 에이전트 대화만 / agent chats only
        nofiles = await self.deploy(manifest={**MANIFEST, "tools": {"web": True, "files": False}, "folder": "required"})
        s2 = await self.chat(nofiles["id"], who="8")
        self.assertEqual(s2["agent"]["folder"], "none")
        r = await self.req("PATCH", f"/api/agentic/sessions/{s2['id']}", {"acting_user_id": "8", "browser_folder": "x"})
        self.assertEqual(r.status_code, 422)

    async def test_extract_opens_for_people_with_an_agent_chat(self):
        # 수정 라운드 R17: 사용자 폴더를 쓰는 판(tools.files)의 대화가 있을 때만 / fix round R17: only with a chat on a files version
        nofiles = await self.deploy(manifest={**MANIFEST, "tools": {"web": True, "files": False}, "folder": "none"})
        doc = docx_bytes("본문 글자")

        async def extract():
            transport = httpx.ASGITransport(app=self.app, client=LOCAL)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
                return await c.post("/api/agentic/extract", data={"acting_user_id": "8"},
                                    files={"file": ("a.docx", doc, "application/octet-stream")})
        self.assertEqual((await extract()).status_code, 403)
        await self.chat(nofiles["id"], who="8")
        self.assertEqual((await extract()).status_code, 403)                          # 폴더를 쓰지 않는 판 / no folder use
        other = agentic_store.create_session("", self.make_proj("파일_에이전트", {"AGENTS.md": "지시\n"}))["id"]
        ag = await self.deploy(bundle_id=(await self.bundle(sid=other))["bundle_id"])
        await self.chat(ag["id"], who="8")
        r = await extract()
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("본문 글자", r.json()["text"])


# ────────────────────────────────────────────────────────
# 수정 라운드(2026-12-26) / the fix round
# ────────────────────────────────────────────────────────

class FixRoundTests(AgentsCase):
    async def test_a_known_folder_link_redeploys_without_agent_id_and_warnings_flag_missing_instructions(self):
        ag = await self.deploy()                                                       # 폴더에 agent.json 이 생긴다 / writes agent.json
        b = await self.bundle()
        self.assertEqual(b["linked_agent"]["id"], ag["id"])
        self.assertNotIn(".ai365/agent.json", [r["path"] for r in b["included"]])
        self.llm(error=RuntimeError("모델 없음"))
        d = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"]})
        self.assertEqual((d["manifest"], d["note"]), (MANIFEST, "바뀐 파일 없음"))      # 다시 배포 양식 / the redeploy form
        dep = await self.deploy(bundle_id=b["bundle_id"])                              # agent_id 없이 / no agent_id
        self.assertEqual((dep["id"], dep["version"]), (ag["id"], 2))
        self.assertEqual(len(agents_store.list_agents()), 1)                          # 새 에이전트를 만들지 않았다 / no new agent
        bare = agentic_store.create_session("", self.make_proj("지시문_없음", {"메모.md": "x"}))["id"]
        nb = await self.bundle(sid=bare)
        self.assertEqual(nb["warnings"], [agents_store.NO_INSTRUCTIONS])
        self.llm(error=RuntimeError("모델 없음"))
        nd = await self.ok("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": nb["bundle_id"]})
        self.assertEqual(nd["warnings"], [agents_store.NO_INSTRUCTIONS])
        new = await self.deploy(bundle_id=nb["bundle_id"])                             # 배포는 막지 않는다 / still deployable
        self.assertNotEqual(new["id"], ag["id"])

    async def test_closed_agents_keep_a_card_for_people_with_chats(self):
        ag = await self.deploy()
        c = await self.chat(ag["id"], who="8")
        self.assertEqual(c["title"], "검토 도우미")
        await self.ok("POST", f"/api/agents/{ag['id']}/status", {"acting_user_id": "", "status": "unpublished"})
        theirs = await self.ok("GET", "/api/agents?acting_user_id=8")
        self.assertEqual(theirs["agents"], [])
        self.assertEqual([(x["id"], x["status"], x["mine"]) for x in theirs["closed"]], [(ag["id"], "unpublished", False)])
        view = await self.ok("GET", f"/api/agents/{ag['id']}?acting_user_id=8")
        self.assertEqual(set(view), {"agent"})
        self.assertNotIn("manifest", view["agent"])
        self.assertEqual((view["agent"]["status"], view["agent"]["mine"]), ("unpublished", False))
        self.assertEqual((await self.ok("GET", "/api/agents?acting_user_id=7"))["closed"], [])   # 대화가 없으면 없다 / none without chats
        self.assertEqual((await self.req("GET", f"/api/agents/{ag['id']}?acting_user_id=7")).status_code, 404)
        self.assertEqual((await self.ok("GET", "/api/agents?acting_user_id="))["closed"], [])    # 만든 사람은 agents 에 / the creator

    async def test_each_person_has_a_chat_count_cap(self):
        ag = await self.deploy()
        with patch.object(app_settings, "AGENT_CHAT_MAX_CHATS", 2, create=True):
            await self.chat(ag["id"], who="8")
            await self.chat(ag["id"], who="8")
            r = await self.req("POST", f"/api/agents/{ag['id']}/chats", {"acting_user_id": "8"})
            self.assertEqual((r.status_code, r.json()["detail"]),
                             (409, "에이전트 대화가 2개에 닿았습니다. 가장 오래된 대화를 지운 뒤 다시 만드세요"))
            await self.chat(ag["id"], who="")                                          # 사람마다 / per person

    async def test_preview_file_errors_are_409_after_old_preview_chats_stop(self):
        b = await self.bundle()
        p = await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST})
        ag, old = p["agent"], p["session"]
        v0 = agents_store.get_version(ag["id"], 0)
        with patch("app.agents_store._copy_bundle", side_effect=PermissionError(5, "held")):
            r = await self.req("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"],
                                                               "manifest": MANIFEST, "agent_id": ag["id"]})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, agents_api.FILE_WRITE_FAILED))
        self.assertIsNone(agentic_store.get_session(old["id"]))                         # 먼저 멈추고 지웠다 / stopped and deleted first
        self.assertEqual(agents_store.get_version(ag["id"], 0)["token"], v0["token"])   # 옛 판 그대로 / the old version stays
        # 새 에이전트의 배포가 파일 오류로 실패하면 방금 만든 행을 되돌린다 / a failed first deploy rolls the new agent back
        other = agentic_store.create_session("", self.make_proj("새_에이전트", {"AGENTS.md": "지시\n"}))["id"]
        nb = await self.bundle(sid=other)
        before = {a["id"] for a in agents_store.list_agents()}
        with patch("app.agents_store._copy_bundle", side_effect=OSError("disk")):
            r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": nb["bundle_id"], "manifest": MANIFEST})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, agents_api.FILE_WRITE_FAILED))
        self.assertEqual({a["id"] for a in agents_store.list_agents()}, before)
        dep = await self.deploy(bundle_id=nb["bundle_id"])                             # 묶음은 그대로라 다시 된다 / retry works
        self.assertEqual(dep["version"], 1)

    async def test_a_deploy_racing_a_delete_never_leaves_orphan_versions(self):
        ag = await self.deploy()
        b = await self.bundle()
        meta = agents_store.get_staging(b["bundle_id"], "")
        stale = agents_store.get_agent(ag["id"])
        self.assertEqual(await self.ok("DELETE", f"/api/agents/{ag['id']}?acting_user_id="), {"ok": True})
        # 존재 확인을 지난 직후 지워진 것처럼: 잠금 안에서 다시 보고 404 / as if deleted right after the first check
        with patch.object(agents_api, "_mine_or_403", return_value=stale):
            with self.assertRaises(agents_api.HTTPException) as cm:
                agents_api._write_deploy("", meta, agents_store.normalize_manifest(MANIFEST, ""), "", ag["id"])
        self.assertEqual(cm.exception.status_code, 404)
        self.assertEqual(agents_store.list_versions(ag["id"]), [])
        self.assertIsNone(agents_store.get_agent(ag["id"]))
        self.assertEqual((await self.req("DELETE", f"/api/agents/{ag['id']}?acting_user_id=")).status_code, 404)
        # 지운 에이전트를 가리키는 연결: draft · 보기는 404(화면은 기억한 연결을 버린다), 묶음의 연결은 사라진다
        # A link to a deleted agent: draft and view are 404 (the screen drops its stored link); the bundle's link is gone
        r = await self.req("POST", "/api/agents/draft", {"acting_user_id": "", "bundle_id": b["bundle_id"], "agent_id": ag["id"]})
        self.assertEqual(r.status_code, 404)
        self.assertEqual((await self.req("GET", f"/api/agents/{ag['id']}?acting_user_id=")).status_code, 404)
        self.assertIsNone((await self.ok("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id="))["linked_agent"])

    async def test_staging_cap_and_bundle_limits_map_to_409_and_422(self):
        with patch("app.agents_store.new_staging", side_effect=agents_store.StagingFull(agents_store.TOO_MANY_STAGING)):
            r = await self.req("POST", "/api/agents/bundles", {"acting_user_id": "", "session_id": self.local_sid})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, agents_store.TOO_MANY_STAGING))
        b = await self.bundle()
        (agents_store.staging_files_dir(b["bundle_id"]) / "몰래.md").write_text("x", encoding="utf-8")
        with patch.object(agents_store, "FILES_MAX", 2):
            r = await self.req("POST", "/api/agents/deploy", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(agents_store.list_agents(), [])                                # 되돌렸다 / rolled back


if __name__ == "__main__":
    unittest.main()
