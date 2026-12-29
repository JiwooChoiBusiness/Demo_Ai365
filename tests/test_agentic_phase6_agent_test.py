# -*- coding: utf-8 -*-
"""Agentic 6차 G(3단계, 2026-12-27): 내장 스킬 agent-builder(찾기 · 덮을 수 없음 · 스킬이 없는 폴더에서도 skill 도구) · /agent · agent_test
(서버 폴더 · 내 컴퓨터 폴더 흐름, 배포된 대화와 같은 프롬프트 · 선언 · 모델 체인, 진짜 파일을 건드리지 않음, 시험 산출물 · test-result.json,
채점(파일 항목 서버 확인 · 글자 항목 · 채점자 근거 확인 · 채점 실패), tests.json 오류, 한도, 중단, 이벤트 모양) · untested 턴 끝 검사 ·
서버 폴더 대역(agentic_testfs.LocalFolder). 가짜 모델만(실 LLM · 실 DB · 네트워크 없음).

Phase 6 G (stage 3): the built-in skill agent-builder (lookup, cannot be shadowed, the skill tool even without folder skills),
/agent, agent_test (server and browser flows; the same prompt, declarations and model chain as a deployed chat; real files untouched;
test outputs and test-result.json; grading with server file checks, text items, grader quote checks and grader failures; tests.json
errors; caps; stop; event shapes), the untested turn-end check and the server folder stand-in. Fake models only."""
import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from agentic6_helpers import Case6, F, H, L, pdf, write
from app import agentic_agent_test as at
from app import agentic_browser, agentic_checks as ck, agentic_commands as ac, agentic_exec, agentic_runner as runner
from app import agentic_store, agentic_test_grade as grade, agentic_testfs, agentic_tools, agents_chat, agents_store

AGENT_MD = "# 주간 보고 도우미\n## 역할\n참고 자료의 자료/양식.md 를 보고 주간보고를 쓴다.\n## 일하는 순서\n1. 사용자 폴더에서 일일보고를 찾는다.\n"
TESTS = [{"name": "기본 작성", "prompt": "이번 주 보고 써 줘", "files": ["inbox/일일_1.txt"],
          "expect": ["새 파일 `보고_*.md` 가 저장된다", "결과에 '주간 요약' 항목이 있다", "자료에 없는 수치를 지어내지 않는다"]}]


def agent_folder(folder: str, tests=None) -> None:
    """에이전트를 만든 폴더 하나(지시문 · 양식 · 시험 · 시험 파일 · 무관한 파일) / one folder holding a built agent"""
    write(os.path.join(folder, ".ai365", "agent.md"), AGENT_MD)
    write(os.path.join(folder, "자료", "양식.md"), "## 주간 요약\n## 다음 주\n")
    write(os.path.join(folder, "inbox", "일일_1.txt"), "월요일 생산 120개\n")
    write(os.path.join(folder, "메모.txt"), "점심 메뉴\n")
    write(os.path.join(folder, ".ai365", "tests.json"), json.dumps(TESTS if tests is None else tests, ensure_ascii=False))


def files_of(folder: str) -> dict:
    out = {}
    for cur, _dirs, names in os.walk(folder):
        for n in names:
            p = os.path.join(cur, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, folder).replace("\\", "/")] = f.read()
    return out


class AgentTestCase(Case6):
    def setUp(self):
        super().setUp()
        agent_folder(self.folder)
        self.judged: list[str] = []
        self.temp_before = set(os.listdir(at.temp_root()))

    def judge(self, answer=None, error=None, model=L):
        """채점자(llm.generate) 대역: answer = 돌려줄 객체(함수면 프롬프트로 만든다), error = 낼 예외 / the grader stand-in"""
        def fake(prompt, system=None, json_mode=False, tier="main", trace=None, **_kw):
            self.judged.append(prompt)
            self.assertEqual((json_mode, tier), (True, "lite"))
            if error is not None:
                raise error
            if trace is not None:
                trace._answered(model, 0)   # noqa: SLF001
            return answer(prompt) if callable(answer) else answer
        self.stack.enter_context(patch("app.llm.generate", side_effect=fake))

    def result(self, sid: str | None = None) -> dict:
        got = [p for p in self.of("tool_result", sid) if p.get("tool") == "agent_test"]
        self.assertEqual(len(got), 1, got)
        return got[0]

    def assert_clean(self):
        """시험이 남긴 것이 없다: 서버 안 실행기 · 시험 맥락 · 임시 폴더 / nothing left behind"""
        self.assertEqual([k for k in agentic_browser.LOCAL if k.startswith("agtest_")], [])
        self.assertEqual(agents_chat._TRIALS, {})   # noqa: SLF001
        self.assertEqual(set(os.listdir(at.temp_root())) - self.temp_before, set())


# ────────────────────────────────────────────────────────
# 내장 스킬 · /agent / the built-in skill and /agent
# ────────────────────────────────────────────────────────

class SkillTests(Case6):
    def test_builtin_skill_comes_first_and_cannot_be_shadowed(self):
        self.assertIn("agent-builder", ac.BUILTIN_SKILL_NAMES)
        write(os.path.join(self.folder, ".ai365", "skills", "agent-builder", "SKILL.md"), "가짜 절차\n")
        write(os.path.join(self.folder, ".ai365", "skills", "lint", "SKILL.md"), "---\ndescription: 린트\n---\n린트 규칙\n")
        st = {"skills": [{"name": "agent-builder", "description": "덮기", "body": "전역 가짜"}]}
        sk = ac.find_skill("agent-builder", self.folder, st)
        self.assertEqual(sk["source"], "builtin")
        self.assertIn("# 에이전트 만들기 절차", sk["body"])
        self.assertIn("agent_test", sk["body"])
        self.assertNotIn("가짜", sk["body"])
        lines = ac.skills_prompt(self.folder, {}).split("\n")
        self.assertEqual(lines[:2], ["[사용 가능한 스킬]", "- agent-builder: " + ac.builtin_skill("agent-builder")["description"]])
        self.assertIn("- lint: 린트", lines)
        self.assertEqual(ac.skills_prompt(None, {}).split("\n")[1].split(":")[0], "- agent-builder")
        # 슬래시 목록에는 내장 스킬 대신 /agent / the slash list shows /agent instead of the built-in skill
        names = [(x["name"], x["source"]) for x in ac.list_all(self.folder, {})]
        self.assertIn(("agent", "builtin"), names)
        self.assertNotIn("agent-builder", [n for n, _s in names])
        with self.assertRaises(ValueError) as cm:
            ac.validate_skills([{"name": "agent-builder", "body": "x"}])
        self.assertIn("내장 스킬", str(cm.exception))
        # 스킬 본문의 화면 글 규칙 / the skill text rules
        body = ac.builtin_skill("agent-builder")["body"]
        for bad in ("—", "–"):
            self.assertNotIn(bad, body)

    def test_declarations_and_the_short_guide(self):
        st = agentic_store.get_settings()
        s = agentic_store.get_session(self.sid)
        names = [t["name"] for t in agentic_tools.specs_for(s, st)]
        self.assertEqual(names[-1], "agent_test")
        self.assertIn("skill", names)   # 스킬이 없는 폴더에서도 / even in a folder without skills
        self.assertNotIn("agent_test", [t["name"] for t in agentic_tools.specs_for({**s, "perm_mode": "plan"}, st)])
        for preset in ("explorer", "worker", "reviewer"):
            got = [t["name"] for t in agentic_tools.specs_for(s, st, preset)]
            self.assertNotIn("agent_test", got)
            self.assertNotIn("skill", got)   # 프리셋은 내장 스킬을 세지 않는다 / presets do not count the built-in skill
        b = agentic_store.create_session("", "내보고", kind="browser")
        self.assertEqual([t["name"] for t in agentic_tools.specs_for(b, st)][-1], "agent_test")
        system = runner.system_prompt(s, st, agentic_tools.specs_for(s, st))
        self.assertIn("먼저 skill 도구로 agent-builder 를 읽고", system)
        self.assertIn("agent_test 로 시험해", system)
        self.assertIn("- agent-builder:", system)   # [사용 가능한 스킬] 에 / listed among the skills
        self.assertIn("AGENTS.md 는 이 폴더에서 일하는 너(Agentic)의 규칙", system)
        self.assertNotIn("[에이전트 만들기]", runner.system_prompt(s, st, agentic_tools.specs_for(s, st, "worker"), "worker"))
        # 서브에이전트가 부르면 실행이 거절한다 / a subagent's call is refused at run time
        ok, _summary, detail, extra = agentic_tools.run_tool(s, "agent_test", {}, agentic_tools.make_executor(s, st), st)
        self.assertEqual((ok, extra.get("refused")), (False, True))
        self.assertIn("맨 위 대화에서만", detail)

    async def test_the_skill_tool_reads_agent_builder(self):
        self.script({"calls": [("skill", {"name": "agent-builder"})]}, {"text": "절차를 읽었습니다."})
        await self.turn("주간보고 에이전트를 만들고 싶어")
        res = [p for p in self.of("tool_result") if p["tool"] == "skill"][0]
        self.assertTrue(res["ok"])
        self.assertTrue(res["detail"].startswith("# 에이전트 만들기 절차"))

    async def test_agent_command_is_listed_and_opens_a_turn_with_the_skill(self):
        r = await self.req("GET", f"/api/agentic/sessions/{self.sid}/commands?acting_user_id=")
        rows = {x["name"]: x for x in r.json()["commands"]}
        self.assertEqual((rows["agent"]["args"], rows["agent"]["source"]), ("<요청>", "builtin"))
        self.assertNotIn("—", rows["agent"]["description"])
        fake = self.script({"text": "무엇을 만들까요?"}, {"text": "어떤 에이전트인가요?"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages",
                           {"acting_user_id": "", "text": "/agent 주간보고 에이전트를 만들어 줘"})
        self.assertEqual(r.status_code, 200, r.text)
        await self.finish()
        user = self.of("user")[-1]
        self.assertEqual((user["command"], user["text"]), ("agent", "/agent 주간보고 에이전트를 만들어 줘"))
        body = ac.builtin_skill("agent-builder")["body"]
        self.assertIn(body, user["expanded"])
        self.assertTrue(user["expanded"].endswith("[요청]\n주간보고 에이전트를 만들어 줘"))
        self.assertEqual(fake.top()[0]["messages"][-1]["content"], user["expanded"])
        # 요청이 비면 먼저 묻게 한다 / an empty request asks first
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages", {"acting_user_id": "", "text": "/agent"})
        self.assertEqual(r.status_code, 200, r.text)
        await self.finish()
        self.assertTrue(self.of("user")[-1]["expanded"].endswith(ac.AGENT_NO_REQUEST))


# ────────────────────────────────────────────────────────
# agent_test 흐름 / the agent_test flow
# ────────────────────────────────────────────────────────

TRIAL_OK = ({"calls": [("ref_read", {"path": "자료/양식.md"}), ("read_file", {"path": "inbox/일일_1.txt"})]},
            {"calls": [("write_file", {"path": "보고_1227.md", "content": "## 주간 요약\n월요일 생산 120개\n"})]},
            {"text": "보고_1227.md 를 저장했습니다."})
JUDGE_OK = {"items": [{"n": 1, "verdict": "pass", "quote": "월요일 생산 120개", "reason": "입력 자료의 수치 그대로"}]}


class FlowTests(AgentTestCase):
    async def test_local_run_events_files_and_result(self):
        before = files_of(self.folder)
        fake = self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "시험 1개 중 1개 통과했습니다."})
        self.judge(JUDGE_OK)
        await self.turn("에이전트를 시험해 줘")
        evs = self.events()
        call = [e["payload"] for e in evs if e["kind"] == "tool_call" and e["payload"]["tool"] == "agent_test"][0]
        tid = call["subagent"]["task_id"]
        self.assertNotIn("task_id", call)   # 맨 위 호출(히스토리에 남는다) / a top-level call
        self.assertEqual(call["label"], "에이전트 시험")
        inner = [e for e in evs if (e["payload"] or {}).get("task_id") == tid]
        self.assertEqual([e["kind"] for e in inner], ["assistant", "tool_call", "tool_result", "tool_call", "tool_result",
                                                      "tool_call", "tool_result", "assistant"])
        self.assertTrue(inner[0]["payload"]["text"].startswith("시험 1/1 · 기본 작성"))
        self.assertEqual(inner[-1]["payload"]["text"], "보고_1227.md 를 저장했습니다.")
        res = self.result()
        self.assertTrue(res["ok"])
        self.assertEqual(res["summary"], "시험 1개 중 1개 통과")
        self.assertEqual(res["subagent"]["task_id"], tid)
        self.assertEqual(res["subagent"]["steps"], 3)
        t = res["tests"][0]
        self.assertEqual(set(t), {"name", "passed", "failed", "unknown", "seconds", "model", "needed_question", "files", "items"})
        self.assertEqual((t["name"], t["passed"], t["failed"], t["unknown"], t["needed_question"]), ("기본 작성", 3, 0, 0, ""))
        self.assertEqual(t["model"], H)
        self.assertEqual(t["files"], [".ai365/test-output/기본 작성/보고_1227.md"])
        self.assertEqual([(i["verdict"]) for i in t["items"]], ["pass", "pass", "pass"])
        self.assertEqual(t["items"][0]["evidence"], "새 파일: 보고_1227.md")
        self.assertEqual(t["items"][1]["evidence"], "보고_1227.md 1번째 줄: ## 주간 요약")
        self.assertIn("월요일 생산 120개", t["items"][2]["evidence"])
        # 진짜 파일은 그대로, 새 것은 시험 결과 폴더와 test-result.json 뿐 / real files untouched
        after = files_of(self.folder)
        for k, v in before.items():
            self.assertEqual(after[k], v, k)
        self.assertEqual(sorted(set(after) - set(before)), [".ai365/test-output/기본 작성/보고_1227.md", ".ai365/test-result.json"])
        self.assertEqual(after[".ai365/test-output/기본 작성/보고_1227.md"].decode("utf-8"), "## 주간 요약\n월요일 생산 120개\n")
        tr = agents_store.read_test_result(self.folder)
        self.assertEqual(tr["tests"], [{"name": "기본 작성", "passed": 3, "failed": 0, "unknown": 0}])
        self.assertEqual(tr["model"], H)
        self.assertTrue(tr["at"])
        # 산출물(Outputs)에는 시험 파일이 없다 · 작업 행은 끝남 · 남은 것 없음 / no outputs, task row done, nothing left
        self.assertEqual(agentic_store.list_outputs(self.sid), [])
        self.assertEqual(agentic_store.get_task(tid, self.sid)["status"], "done")
        self.assert_clean()
        # 시험 루프의 선언: ask_user 없음, todo_write · 묶음 도구 있음 / the test loop's declarations
        trial = fake.top()[1]
        self.assertNotIn("ask_user", trial["tools"])
        self.assertIn("todo_write", trial["tools"])
        self.assertEqual(trial["tools"][:4], ["ref_list", "ref_read", "ref_search", "ref_view"])
        self.assertNotIn("agent_test", trial["tools"])
        # 모델에 준 글: 항목 · 근거 · 만든 파일 · 다음에 할 일 / the model text
        self.assertIn("- [통과] 새 파일 `보고_*.md` 가 저장된다 → 새 파일: 보고_1227.md", res["detail"])
        self.assertIn(".ai365/test-output/기본 작성/보고_1227.md", res["detail"])
        self.assertIn("[다음에 할 일]", res["detail"])
        # 채점자는 결과 · 도구 기록 · 입력 자료를 받았다 / the grader saw the result, the record and the inputs
        self.assertEqual(len(self.judged), 1)
        self.assertIn("1. 자료에 없는 수치를 지어내지 않는다", self.judged[0])
        self.assertIn("write_file 보고_1227.md → 성공", self.judged[0])
        self.assertIn("### 파일: inbox/일일_1.txt", self.judged[0])
        # 묶음에는 tests.json 이 없다(기대값을 미리 보지 못한다) / the bundle holds no tests.json
        self.assertIn("- .ai365/agent.md", trial["system"])
        self.assertNotIn("tests.json", trial["system"])

    async def test_same_prompt_declarations_and_model_chain_as_a_deployed_chat(self):
        fake = self.script({"calls": [("agent_test", {})]}, {"text": "끝났습니다."}, {"text": "결과를 적었습니다."})
        self.judge({"items": [{"n": 1, "verdict": "unknown", "quote": "", "reason": "근거 없음"}]})
        await self.turn("시험해 줘")
        trial = fake.top()[1]
        # 같은 묶음 · 같은 manifest 로 배포한 진짜 에이전트 대화 / a real agent chat deployed from the same bundle and manifest
        dst = tempfile.mkdtemp(dir=self.root)
        agents_store.bundle_suggested(self.folder, dst)
        # 배포 규칙이 시험 정의를 이미 뺀다(6차 G 후속: 시험 묶음 = 배포 묶음) / the deploy rule already leaves tests.json out
        self.assertFalse(os.path.exists(os.path.join(dst, ".ai365", "tests.json")))
        manifest = at.manifest_for(at._LocalSide(self.folder), dst, "")[0]   # noqa: SLF001
        ag = agents_store.create_agent("", manifest["name"], "")
        agents_store.write_version_from(ag["id"], 1, Path(dst), manifest)
        agents_store.update_agent(ag["id"], status="published", current_version=1)
        chat = agentic_store.create_agent_session("", ag["id"], 1, manifest["name"], manifest["model"], manifest["effort"], [])
        chat = agentic_store.update_session(chat["id"], folder=at.WORK_NAME)
        st = agentic_store.get_settings()
        tools = [t for t in agentic_tools.specs_for(chat, st) if t["name"] != "ask_user"]
        system = runner.system_prompt(chat, st, tools, rules=agents_chat.instructions(chat))

        def strip(s):   # 시각 줄만 다르다 / only the clock line differs
            return "\n".join(ln for ln in s.split("\n") if not ln.startswith("[실행 환경]"))
        self.assertEqual(trial["tools"], [t["name"] for t in tools])
        self.assertEqual(strip(trial["system"]), strip(system))
        self.assertIn("너는 '주간 보고 도우미' 에이전트다", trial["system"])
        self.assertIn("[사용자 폴더] 사용자가 연 폴더 '시험 폴더'", trial["system"])
        self.assertEqual(trial["models"], agentic_store.model_chain(chat["model"]))
        self.assertEqual(trial["floor"], runner.main_floor())   # 같은 모델 바닥(덧붙임 3 O') / the same model floor
        self.assertEqual(trial["first_limit_sec"], runner._first_limit(runner._effort_of(chat)))   # noqa: SLF001
        self.assertEqual(trial["messages"][0], {"role": "user", "content": "이번 주 보고 써 줘"})

    async def test_the_trial_model_is_the_session_model_without_a_link_and_the_agent_model_with_one(self):
        """6차 G 후속: 연결된 에이전트가 없으면 지금 세션이 고른 모델의 체인(세션 lite → 시험도 lite, 4-hydrogen · flash 를 거치지 않는다),
        있으면 그 manifest 의 모델. tests[].model 은 실제로 답한 모델 / phase 6 G follow-up: without a linked agent the session's model
        chain (a lite session tests on lite, never through 4-hydrogen or flash); with one, its manifest model; tests[].model is the
        model that answered"""
        agentic_store.update_session(self.sid, model=L)
        fake = self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        self.judge(JUDGE_OK)
        await self.turn("시험해 줘")
        trial = fake.top()[1]
        self.assertEqual(trial["models"], agentic_store.model_chain(L))
        self.assertEqual(trial["models"], [L])
        res = self.result()
        self.assertEqual(res["tests"][0]["model"], L)
        self.assertIn("모델 Gemini 3.5 Flash-Lite(지금 세션의 모델)부터", res["detail"])
        self.assertEqual(agents_store.read_test_result(self.folder)["model"], L)
        # 연결된 에이전트(내 것, manifest 모델 = 3.5 Flash)가 있으면 세션이 lite 여도 그 모델부터 / a linked agent's model wins
        src = tempfile.mkdtemp(dir=self.root)
        write(os.path.join(src, ".ai365", "agent.md"), AGENT_MD)
        manifest = {**at.manifest_for(at._LocalSide(self.folder), src, "")[0], "model": F}   # noqa: SLF001
        ag = agents_store.create_agent("", "연결된 도우미", "")
        agents_store.write_version_from(ag["id"], 1, Path(src), manifest)
        agents_store.update_agent(ag["id"], status="published", current_version=1)
        self.assertTrue(agents_store.write_agent_json(self.folder, ag["id"]))
        self.assertEqual(at.manifest_for(at._LocalSide(self.folder), src, "")[2], True)   # noqa: SLF001
        fake = self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        await self.turn("다시 시험해 줘")
        trial = fake.top()[1]
        self.assertEqual(trial["models"], agentic_store.model_chain(F))
        res = [p for p in self.of("tool_result") if p.get("tool") == "agent_test"][-1]
        self.assertEqual(res["tests"][0]["model"], trial["models"][0])
        self.assertIn("(연결된 에이전트의 모델)부터", res["detail"])
        # 연결된 에이전트의 manifest 에 모델이 없으면 배포 때처럼 설정 기본값 / an empty manifest model takes the deploy default
        st = agentic_store.get_settings()
        self.assertEqual(at.trial_model({"model": L}, {"model": ""}, st, True), (st["default_model"], at.MODEL_FROM_AGENT))
        self.assertEqual(at.trial_model({"model": "없는-모델"}, {}, st, False), (st["default_model"], at.MODEL_FROM_SESSION))
        self.assertEqual(at.trial_model({"model": F}, {"model": H}, st, False), (F, at.MODEL_FROM_SESSION))
        self.assert_clean()

    async def test_the_test_bundle_is_the_deploy_bundle(self):
        """6차 G 후속: 배포 규칙이 .ai365/tests.json · test-result.json · test-output/ 을 빼므로 시험 묶음과 배포 묶음(추천 · 훑기)이 같다
        Phase 6 G follow-up: the deploy rule leaves test files out, so the test bundle equals the deploy bundle (suggestion and scan)"""
        write(os.path.join(self.folder, ".ai365", "test-result.json"), "{}")
        write(os.path.join(self.folder, ".ai365", "test-output", "옛 시험", "out.md"), "x")
        dst = tempfile.mkdtemp(dir=self.root)
        deploy = agents_store.bundle_suggested(self.folder, dst)["included"]
        scanned = sorted(r["path"] for r in agents_store.scan_folder(self.folder)["files"] if r["suggested"])
        self.assertEqual(sorted(deploy), scanned)
        self.assertNotIn(".ai365/tests.json", deploy)
        self.assertEqual(agents_store.skip_reason(".ai365/tests.json"), agents_store.REASON_TEST)
        self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        self.judge(JUDGE_OK)
        await self.turn("시험해 줘")
        line = next(ln for ln in self.result()["detail"].split("\n") if ln.startswith("묶음(참고 자료)"))
        self.assertEqual(line, f"묶음(참고 자료) {len(deploy)}개: " + ", ".join(deploy))

    async def test_todo_overwrite_question_and_grader_checks(self):
        self.script({"calls": [("agent_test", {})]},
                    {"calls": [("todo_write", {"items": [{"text": "읽기", "status": "done"}]})]},
                    {"calls": [("write_file", {"path": "inbox/일일_1.txt", "content": "## 주간 요약\n화요일 생산 999개\n"})]},
                    {"text": "inbox/일일_1.txt 를 고쳤습니다. 어느 주의 보고인가요?"},
                    {"text": "시험 결과를 적었습니다."})
        # 채점자가 결과에 없는 글을 근거로 들면 unknown / a quote missing from the result makes the item unknown
        self.judge({"items": [{"n": 1, "verdict": "pass", "quote": "이 문장은 결과 어디에도 없다", "reason": "지어냄"}]})
        await self.turn("시험해 줘")
        tid = [p for p in self.of("tool_call") if p["tool"] == "agent_test"][0]["subagent"]["task_id"]
        todo = [e for e in self.events() if e["kind"] == "todo"]
        self.assertEqual([e["payload"].get("task_id") for e in todo], [tid])   # 맨 위 목록이 아니다 / not the top-level list
        self.assertEqual([p for p in self.of("tool_call") if p["tool"] == "todo_write"][0]["task_id"], tid)
        self.assertEqual(self.of("approval"), [])   # 덮어쓰기도 묻지 않는다 / no approval, even for an overwrite
        t = self.result()["tests"][0]
        self.assertEqual(t["needed_question"], "어느 주의 보고인가요?")
        # 새 파일이 없다(있던 시험 파일을 고침) → 파일 항목 실패, 글자 항목 통과, 채점자 항목은 근거 확인 실패로 unknown
        self.assertEqual([i["verdict"] for i in t["items"]], ["fail", "pass", "unknown"])
        self.assertEqual(t["items"][0]["evidence"], "맞는 파일 없음 · 만든 파일: inbox/일일_1.txt")
        self.assertIn(grade.QUOTE_NOT_FOUND, t["items"][2]["evidence"])
        self.assertEqual(t["files"], [".ai365/test-output/기본 작성/inbox/일일_1.txt"])
        with open(os.path.join(self.folder, "inbox", "일일_1.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "월요일 생산 120개\n")   # 진짜 파일은 그대로 / the real file is unchanged
        self.assert_clean()

    async def test_a_changed_expectation_and_unknown_items_are_called_out(self):
        """실 Gemini E1: 만드는 쪽 모델이 '알 수 없음' 항목을 더 약한 항목으로 바꿔 통과시켰다 → 결과 글이 '기준 바뀜' 과 '알 수 없음' 의 뜻을 알린다
        Real Gemini E1: the building model swapped an 'unknown' item for a weaker one → the result text names the change and what
        'unknown' means"""
        at._LAST_EXPECTS.clear()   # noqa: SLF001
        self.addCleanup(at._LAST_EXPECTS.clear)   # noqa: SLF001
        self.script({"calls": [("agent_test", {})]}, *TRIAL_OK,
                    {"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        answers = iter([{"items": [{"n": 1, "verdict": "pass", "quote": "생산 120개 · 월요일", "reason": "이어 붙임"}]},
                        {"items": [{"n": 1, "verdict": "pass", "quote": "다시 이어 붙임 · 월요일", "reason": "r"}]}])
        self.judge(lambda prompt: next(answers))

        def loosen():   # 첫 시험 뒤 사용자가 아니라 모델이 기준을 바꾼 것처럼 / as if the model changed the expectations
            t2 = [{**TESTS[0], "expect": TESTS[0]["expect"][:2] + ["결과에 '[확인 필요]' 가 들어 있다"]}]
            with open(os.path.join(self.folder, ".ai365", "tests.json"), "w", encoding="utf-8") as f:
                json.dump(t2, f, ensure_ascii=False)
        real_run = at.run
        calls = {"n": 0}

        async def run_then_loosen(run, lp, call):
            out = await real_run(run, lp, call)
            calls["n"] += 1
            if calls["n"] == 1:
                loosen()
            return out
        self.stack.enter_context(patch.object(at, "run", run_then_loosen))
        await self.turn("시험해 줘")
        r1, r2 = [p for p in self.of("tool_result") if p["tool"] == "agent_test"]
        self.assertEqual(r1["tests"][0]["unknown"], 1)
        self.assertIn("'알 수 없음' 은 채점자가 결과에서 근거를 글자 그대로 찾지 못했다는 뜻입니다", r1["detail"])
        self.assertNotIn("기준 바뀜", r1["detail"])
        self.assertIn("기준 바뀜: 지난번 시험 뒤 이 시험의 확인 항목(expect)이 바뀌었습니다 (빠진 항목: '자료에 없는 수치를 지어내지 않는다' / "
                      "새 항목: '결과에 '[확인 필요]' 가 들어 있다')", r2["detail"])
        self.assertIn("- 확인 항목을 바꾼 시험이 있습니다", r2["detail"])

    async def test_grader_failure_makes_only_its_items_unknown(self):
        self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        self.judge(error=RuntimeError("all keys 429"))
        await self.turn("시험해 줘")
        res = self.result()
        t = res["tests"][0]
        self.assertEqual([i["verdict"] for i in t["items"]], ["pass", "pass", "unknown"])
        self.assertEqual(t["items"][2]["evidence"], "채점 모델을 부르지 못함(RuntimeError)")
        self.assertEqual((t["passed"], t["failed"], t["unknown"]), (2, 0, 1))
        self.assertEqual(res["summary"], "시험 1개 중 0개 통과 · 1개 통과하지 못함")
        self.assertIn("채점 모델: 채점 모델을 부르지 못함(RuntimeError)", res["detail"])

    async def test_tests_json_missing_broken_and_unknown_name(self):
        os.remove(os.path.join(self.folder, ".ai365", "tests.json"))
        self.script({"calls": [("agent_test", {})]}, {"text": "시험 정의가 없습니다."})
        await self.turn("시험해 줘")
        res = self.result()
        self.assertFalse(res["ok"])
        self.assertEqual(res["summary"], "시험 정의 없음")
        self.assertIn("agent-builder 절차 5단계", res["detail"])
        self.assertEqual(res["tests"], [])
        self.assertFalse(os.path.exists(os.path.join(self.folder, ".ai365", "test-result.json")))
        self.assert_clean()

    async def test_unknown_test_name_and_a_missing_test_file(self):
        agent_folder(self.folder, tests=[TESTS[0], {"name": "빈 폴더", "prompt": "보고 써 줘", "files": ["없는/파일.txt"],
                                                    "expect": ["필요한 자료가 없다고 말하거나 묻는다"]}])
        fake = self.script({"calls": [("agent_test", {"name": "없는 시험"})]}, {"calls": [("agent_test", {"name": "빈 폴더"})]},
                           {"text": "적었습니다."})
        await self.turn("시험해 줘")
        r1, r2 = [p for p in self.of("tool_result") if p["tool"] == "agent_test"]
        self.assertFalse(r1["ok"])
        self.assertEqual(r1["detail"], "그런 시험이 없습니다: 없는 시험. 있는 시험: 기본 작성, 빈 폴더")
        self.assertTrue(r2["ok"])
        t = r2["tests"][0]
        self.assertEqual((t["name"], t["passed"], t["failed"], t["unknown"]), ("빈 폴더", 0, 1, 0))
        self.assertIn("시험 파일이 없어 돌리지 않음: 없는/파일.txt(없는 파일)", t["items"][0]["evidence"])
        self.assertIn("이번에는 '빈 폴더' 시험만 돌렸습니다", r2["detail"])
        self.assertEqual(len(fake.top()), 3)   # 시험 루프는 돌지 않았다 / no test loop ran
        self.assertEqual(agents_store.read_test_result(self.folder)["tests"], [{"name": "빈 폴더", "passed": 0, "failed": 1,
                                                                                "unknown": 0}])
        self.assert_clean()

    async def test_tool_cap_wraps_up(self):
        self.stack.enter_context(patch.object(at, "TOOL_MAX", 2))
        fake = self.script({"calls": [("agent_test", {})]},
                           {"calls": [("read_file", {"path": "inbox/일일_1.txt"}), ("ref_read", {"path": "자료/양식.md"})]},
                           {"calls": [("read_file", {"path": "inbox/일일_1.txt"})], "text": "정리: 아직 쓰지 못했습니다."},
                           {"text": "적었습니다."})
        self.judge(JUDGE_OK)
        await self.turn("시험해 줘")
        self.assertEqual(fake.top()[2]["messages"][-1], {"role": "user", "content": at.LIMIT_NOTE})
        res = self.result()
        self.assertIn("도구 한도(2회)에 닿아 정리했습니다", res["detail"])
        # 정책 변경(재검토 fix3 M3): 한도로 끝난 시험은 채점하지 않는다(종전: 파일 항목을 fail 로 채점) → 전부 unknown + 이유, 채점자를 부르지 않는다
        # Policy change (re-review fix3 M3): a test ended by a cap is not graded (it used to fail the file item) → all unknown with why
        t = res["tests"][0]
        self.assertEqual([i["verdict"] for i in t["items"]], ["unknown"] * 3)
        self.assertIn(at.NOT_GRADED, t["items"][0]["evidence"])
        self.assertIn("도구 한도(2회)", t["items"][0]["evidence"])
        self.assertEqual(self.judged, [])
        self.assert_clean()

    async def test_time_cap_cuts_the_loop_and_closes_dangling_calls(self):
        self.stack.enter_context(patch.object(at, "TIME_SEC", 1.0))
        slow = threading.Event()
        real_read = agentic_testfs.LocalFolder.op_read

        def blocking_read(folder, a):
            slow.wait(3.0)
            return real_read(folder, a)
        self.stack.enter_context(patch.object(agentic_testfs.LocalFolder, "op_read", blocking_read))
        self.script({"calls": [("agent_test", {})]}, {"calls": [("read_file", {"path": "inbox/일일_1.txt"})]}, {"text": "적었습니다."})
        self.judge(JUDGE_OK)
        t0 = time.monotonic()
        await self.turn("시험해 줘")
        slow.set()
        self.assertLess(time.monotonic() - t0, 2.9)
        res = self.result()
        self.assertIn("시간 한도(1초)에 닿아 멈췄습니다", res["detail"])
        tid = res["subagent"]["task_id"]
        inner_calls = [p for p in self.of("tool_call") if p.get("task_id") == tid]
        inner_results = {p["call_id"]: p for p in self.of("tool_result") if p.get("task_id") == tid}
        self.assertEqual(len(inner_calls), 1)
        self.assertEqual(inner_results[inner_calls[0]["call_id"]]["summary"], "시간 한도")   # 도는 카드가 남지 않는다 / closed
        await asyncio.sleep(0.2)
        self.assert_clean()

    async def test_stop_ends_the_inner_loop_and_cleans_up(self):
        gate = threading.Event()
        self.gates.append(gate)

        def blocked():
            gate.wait(10)
            return {"text": "늦은 답"}
        fake = self.script({"calls": [("agent_test", {})]}, blocked)
        runner.start_turn(self.sid, "시험해 줘")
        await self.until(lambda: len(fake.seen) >= 2)
        self.assertTrue([k for k in agentic_browser.LOCAL if k.startswith("agtest_")])   # 도는 동안은 걸려 있다 / hooked while running
        self.assertTrue(await runner.stop(self.sid))
        gate.set()
        await self.finish()
        res = self.result()
        self.assertEqual((res["ok"], res["summary"]), (False, runner.STOPPED))
        tid = [p for p in self.of("tool_call") if p["tool"] == "agent_test"][0]["subagent"]["task_id"]
        self.assertEqual(agentic_store.get_task(tid, self.sid)["status"], "stopped")
        self.assertEqual(self.of("status")[-1]["state"], "stopped")
        await asyncio.sleep(0.2)
        self.assert_clean()

    async def test_plan_mode_refuses(self):
        agentic_store.update_session(self.sid, perm_mode="plan")
        self.script({"calls": [("agent_test", {})]}, {"text": "계획\n1. 시험"})
        await self.turn("시험해 줘")
        res = self.result()
        self.assertEqual((res["ok"], res["summary"]), (False, "플랜 모드"))
        self.assertEqual(agentic_store.list_tasks(self.sid), [])

    async def test_browser_session_reads_and_writes_through_its_browser(self):
        pc = os.path.join(self.root, "pc_folder")   # 사용자 PC 폴더 흉내 / the user's PC folder, emulated
        agent_folder(pc)
        b = agentic_store.create_session("", "내보고", kind="browser")
        agentic_browser.serve_locally(b["id"], agentic_testfs.LocalFolder(pc))
        self.addCleanup(agentic_browser.stop_serving, b["id"])
        before = files_of(pc)
        self.script({"calls": [("agent_test", {})]}, *TRIAL_OK, {"text": "적었습니다."})
        self.judge(JUDGE_OK)
        runner.start_turn(b["id"], "시험해 줘")
        await self.finish(b["id"])
        res = self.result(b["id"])
        self.assertTrue(res["ok"], res["detail"])
        t = res["tests"][0]
        self.assertEqual((t["passed"], t["failed"], t["unknown"]), (3, 0, 0))
        after = files_of(pc)
        for k, v in before.items():
            self.assertEqual(after[k], v, k)
        self.assertEqual(sorted(set(after) - set(before)), [".ai365/test-output/기본 작성/보고_1227.md", ".ai365/test-result.json"])
        self.assertEqual(agents_store.read_test_result(pc)["tests"][0]["passed"], 3)
        self.assert_clean()


# ────────────────────────────────────────────────────────
# tests.json 읽기 · 이름 / parsing tests.json and output names
# ────────────────────────────────────────────────────────

class ParseTests(unittest.TestCase):
    def test_good_shape(self):
        got = at.parse_tests(json.dumps([{"name": " 기본  작성 ", "prompt": " 써 줘 ", "files": ["./a\\b.txt", "c/"],
                                          "expect": ["  하나  둘 "]}], ensure_ascii=False))
        self.assertEqual(got, [{"name": "기본 작성", "prompt": "써 줘", "files": ["a/b.txt", "c"], "expect": ["하나 둘"]}])
        self.assertEqual(at.parse_tests("\ufeff" + json.dumps([{"name": "a", "prompt": "p", "expect": ["e"]}]))[0]["files"], [])

    def test_problems_are_listed(self):
        cases = [("{", "올바른 JSON 이 아닙니다"), ('{"tests": []}', "JSON 배열"), ("[]", "1~3개"),
                 (json.dumps([{"name": "a", "prompt": "p", "expect": ["e"]}] * 4), "1~3개"),
                 ('[1]', "객체"), ('[{"prompt": "p", "expect": ["e"]}]', "name 이 비었습니다"),
                 ('[{"name": "a", "expect": ["e"]}]', "prompt 가 비었습니다"),
                 ('[{"name": "a", "prompt": "p"}]', "expect 는"), ('[{"name": "a", "prompt": "p", "expect": []}]', "expect 는"),
                 ('[{"name": "a", "prompt": "p", "expect": ["e"], "files": "x"}]', "files 는"),
                 ('[{"name": "a", "prompt": "p", "expect": ["e"], "files": ["../x"]}]', "상대 경로"),
                 ('[{"name": "a", "prompt": "p", "expect": ["e"], "files": ["C:/x"]}]', "상대 경로"),
                 ('[{"name": "a", "prompt": "p", "expect": ["e"]}, {"name": "A", "prompt": "p", "expect": ["e"]}]', "겹칩니다")]
        for raw, needle in cases:
            with self.assertRaises(at.TestsError, msg=raw) as cm:
                at.parse_tests(raw)
            self.assertIn(needle, str(cm.exception), raw)
            self.assertIn("모양:", str(cm.exception))

    def test_output_folder_names(self):
        used: set = set()
        self.assertEqual([at.out_name(n, used) for n in ("기본 작성", "기본 작성", 'a/b:c*?"', "con", "  ", "끝.")],
                         ["기본 작성", "기본 작성_2", "a_b_c___", "_con", "시험", "끝"])


# ────────────────────────────────────────────────────────
# 채점 / grading
# ────────────────────────────────────────────────────────

FILES = [{"path": "보고_2026-12-05.md", "kind": "created", "bytes": 10, "ext": "md",
          "text": "# 주간보고\n## 대표님 Teams 지시사항\n- 생산 라인 점검\n| 항목 | 값 |\n| 불량률 | 2% |\n**다음 주**: 계획\n이번 주 이슈는 없었다\n"},
         {"path": "out/보고.html", "kind": "modified", "bytes": 10, "ext": "html",
          "text": "<html><body><h2>안전 점검</h2><table><tr><th>구분</th><td>합계 412</td></tr></table></body></html>"}]


class GradeTests(unittest.TestCase):
    def test_classify(self):
        k = lambda e: grade.classify(e)["kind"]   # noqa: E731
        self.assertEqual(k("새 파일 `주간보고_*.md` 가 저장된다"), "file")
        # 스킬이 가르치는 모양(실 Gemini E1: 답에 옮긴 '…가 저장된다' 를 평가가 만든 파일 주장으로 읽었다) / the shape the skill teaches
        spec = grade.classify("`주간보고_*.md` 모양의 새 파일이 생긴다")
        self.assertEqual((spec["kind"], spec["tokens"], spec["new"], spec["neg"]), ("file", ["주간보고_*.md"], True, False))
        self.assertIn("`주간보고_*.md` 모양의 새 파일이 생긴다", ac.builtin_skill("agent-builder")["body"])
        self.assertIn("모양의 새 파일이 생긴다", at.NO_TESTS)
        self.assertEqual(k("결과가 HTML 파일로 저장된다"), "file")
        self.assertEqual(k("PDF 파일은 만들지 않는다"), "file")
        self.assertEqual(k("결과에 '대표님 Teams 지시사항' 항목이 있다"), "presence")
        self.assertEqual(k("결과에 '이슈' 항목이 없다"), "presence")
        self.assertEqual(k("'자료가 없다'고 말하거나 묻는다"), "judge")
        self.assertEqual(k("자료에 없는 수치를 지어내지 않는다"), "judge")
        self.assertEqual(k("결과에 '대표님 질문 사항' 항목이 있다"), "presence")   # 따옴표 안의 말은 술어가 아니다 / quoted words
        self.assertFalse(grade.classify("결과의 첫 줄에 '주간보고' 가 있다")["plain"])
        self.assertTrue(grade.classify("보고서에 '생산량 합계' 와 '불량률' 이 들어 있다")["plain"])
        self.assertTrue(grade.classify("PDF 파일은 만들지 않는다")["neg"])

    def test_file_items_are_checked_by_the_server(self):
        def v(e):
            return grade.check_file(grade.classify(e), FILES)
        self.assertEqual(v("새 파일 `보고_YYYY-MM-DD.md` 가 저장된다"), ("pass", "새 파일: 보고_2026-12-05.md"))
        self.assertEqual(v("새 파일 `보고_<날짜>.md` 가 저장된다")[0], "pass")
        self.assertEqual(v("새 HTML 파일이 생긴다")[0], "fail")              # 바뀐 파일이지 새 파일이 아니다 / modified, not new
        self.assertEqual(v("결과가 HTML 파일로 저장된다")[0], "pass")
        self.assertEqual(v("out/보고.html 이 저장된다")[0], "pass")
        self.assertEqual(v("`보고.pdf` 가 저장된다"), ("fail", "맞는 파일 없음 · 만든 파일: 보고_2026-12-05.md, out/보고.html"))
        self.assertEqual(v("PDF 파일은 만들지 않는다")[0], "pass")
        self.assertEqual(v("마크다운 파일을 만들지 않는다")[0], "fail")
        self.assertEqual(v("마크다운 파일 2개가 저장된다"), ("fail", "맞는 파일 1개(필요 2개): 보고_2026-12-05.md"))
        self.assertEqual(grade.check_file(grade.classify("새 파일이 저장된다"), []), ("fail", grade.NO_FILE))

    def test_text_items(self):
        def v(e, answer=""):
            return grade.check_presence(grade.classify(e), answer, FILES)
        self.assertEqual(v("결과에 '대표님 Teams 지시사항' 항목이 있다"), ("pass", "보고_2026-12-05.md 2번째 줄: ## 대표님 Teams 지시사항"))
        self.assertEqual(v("결과에 '대표님Teams 지시 사항' 항목이 있다")[0], "pass")   # 공백 무시 / spaces ignored
        self.assertEqual(v("결과에 '불량률' 칸이 있다")[0], "pass")                       # 표 칸 / a table cell
        self.assertEqual(v("결과에 '다음 주' 항목이 있다")[0], "pass")                    # 굵은 이름 / a bold label
        self.assertEqual(v("결과에 '안전 점검' 제목이 있다")[0], "pass")                   # HTML 제목 / an HTML heading
        self.assertEqual(v("결과에 '이슈' 항목이 있다"), (None, ""))                        # 글 속에만 → 채점자 / prose → the grader
        self.assertEqual(v("결과에 '차주 계획' 항목이 있다"), ("fail", "결과(최종 답 · 만든 파일)에 '차주 계획' 가 글자 그대로 없음"))
        self.assertEqual(v("결과에 '차주 계획' 항목이 없다")[0], "pass")
        self.assertEqual(v("결과에 '불량률' 항목이 없다"), (None, ""))
        self.assertEqual(v("결과의 첫 줄에 '주간보고' 가 있다"), (None, ""))                 # 조건이 붙으면 채점자 / qualified → grader
        # 최종 답의 목록 줄은 항목 자리로 치지 않는다 / list lines in the final answer do not count
        self.assertEqual(grade.check_presence(grade.classify("결과에 '월간 총평' 항목이 있다"), "- '월간 총평' 항목을 넣었습니다", []),
                         (None, ""))
        # 정책 변경(재검토 fix3 M4): 최종 답만으로는 서버가 통과시키지 않는다(종전: 답의 제목 줄이면 pass) → 채점자에게
        # Policy change (re-review fix3 M4): the final answer alone never gives a server pass (a heading in the answer used to pass)
        self.assertEqual(grade.check_presence(grade.classify("결과에 '월간 총평' 항목이 있다"), "## 월간 총평\n좋음", []), (None, ""))
        self.assertEqual(grade.check_presence(grade.classify("결과에 '대표님 Teams 지시사항' 항목이 있다"),
                                              "| 대표님 Teams 지시사항 | 자료가 없어 넣지 못함 |", []), (None, ""))

    def test_quote_checks_and_judge_failures(self):
        corpus = grade.flat("가나다 라마바 사아자\n차카타 파하")
        self.assertTrue(grade.quote_found("라마바 사아자", corpus))
        self.assertTrue(grade.quote_found("“가나다 라마바”", corpus))
        self.assertTrue(grade.quote_found("가나다 … 차카타", corpus))
        self.assertTrue(grade.quote_found("사아자 차카타", corpus))   # 줄바꿈 = 공백 / a newline counts as a space
        self.assertFalse(grade.quote_found("차카타 … 가나다", corpus))   # 차례가 바뀌면 아니다 / order matters
        self.assertFalse(grade.quote_found("없는 글입니다", corpus))
        self.assertFalse(grade.quote_found("가나", corpus))   # 너무 짧다 / too short
        self.assertEqual(grade.judged_item({"verdict": "pass", "quote": "없는 근거", "reason": "r"}, corpus)[0], "unknown")
        self.assertEqual(grade.judged_item({"verdict": "fail", "quote": "", "reason": "r"}, corpus)[0], "unknown")
        self.assertEqual(grade.judged_item(None, corpus), ("unknown", grade.NOT_ANSWERED))
        self.assertEqual(grade.judged_item({"verdict": "fail", "quote": "차카타 파하", "reason": "틀림"}, corpus),
                         ("fail", "틀림 · \"차카타 파하\""))
        self.assertEqual(grade.parse_judge({"items": [{"n": 2, "verdict": "pass", "quote": "q"}, {"verdict": "fail"}]}, 2),
                         [{"verdict": "fail", "quote": "", "reason": ""}, {"verdict": "pass", "quote": "q", "reason": ""}])
        self.assertEqual(grade.parse_judge("x", 2), [None, None])
        exp = ["새 파일 `보고_*.md` 가 저장된다", "지어내지 않는다", "말투가 공손하다"]

        def boom(system, prompt):
            raise ValueError("Expecting value")
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=[], inputs=[], judge=boom)
        self.assertEqual([i["verdict"] for i in items], ["pass", "unknown", "unknown"])
        self.assertTrue(meta["error"].startswith(grade.JUDGE_NOT_JSON))
        self.assertEqual(meta["asked"], 2)
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=[], inputs=[], judge=None)
        self.assertEqual([i["evidence"] for i in items][1:], [grade.NO_JUDGE, grade.NO_JUDGE])
        seen = []

        def good(system, prompt):
            seen.append(prompt)
            return {"items": [{"n": 1, "verdict": "pass", "quote": "생산 라인 점검", "reason": "자료와 같다"},
                              {"n": 2, "verdict": "fail", "quote": "이번 주 이슈는 없었다", "reason": "공손하지 않다"}]}, L
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=["1. read_file a → 성공 · 3줄"],
                                  inputs=[{"path": "in.txt", "text": "입력"}], judge=good)
        self.assertEqual([i["verdict"] for i in items], ["pass", "pass", "fail"])
        self.assertEqual(meta["model"], L)
        self.assertIn("1. 지어내지 않는다\n2. 말투가 공손하다", seen[0])
        self.assertIn("### 파일: in.txt", seen[0])
        self.assertEqual(grade.counts(items), {"passed": 2, "failed": 1, "unknown": 0})
        self.assertFalse(grade.passed(grade.counts(items)))
        self.assertTrue(grade.passed({"passed": 1, "failed": 0, "unknown": 0}))
        self.assertFalse(grade.passed({"passed": 0, "failed": 0, "unknown": 0}))

    def test_only_items_with_an_unverified_quote_are_graded_once_more(self):
        """실 Gemini E1: 이어 붙인 quote 로 맞는 결과가 unknown 이 됐다 → 그 항목만 지난 quote 를 보여 주며 한 번 더(같은 엄격한 확인)
        Real Gemini E1: a stitched quote made a correct result unknown → only that item is asked again, with the same strict check"""
        exp = ["지어내지 않는다", "말투가 공손하다", "표가 있다고 말한다"]
        seen = []

        def judge_with(second):
            def judge(system, prompt):
                seen.append(prompt)
                if len(seen) == 1:
                    return {"items": [{"n": 1, "verdict": "pass", "quote": "생산 라인 · 불량률 2%", "reason": "이어 붙임"},
                                      {"n": 2, "verdict": "fail", "quote": "이번 주 이슈는 없었다", "reason": "딱딱하다"},
                                      {"n": 3, "verdict": "unknown", "quote": "", "reason": "모름"}]}, L
                if isinstance(second, BaseException):
                    raise second
                return second, L
            return judge
        good = {"items": [{"n": 1, "verdict": "pass", "quote": "| 불량률 | 2% |", "reason": "자료와 같다"}]}
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=[], inputs=[], judge=judge_with(good))
        self.assertEqual([i["verdict"] for i in items], ["pass", "fail", "unknown"])
        self.assertEqual(meta["retried"], 1)
        self.assertEqual(len(seen), 2)
        self.assertIn("[다시 채점]", seen[1])
        self.assertIn("1번 항목의 지난 quote: \"생산 라인 · 불량률 2%\"", seen[1])
        self.assertIn("1. 지어내지 않는다", seen[1])
        self.assertNotIn("말투가 공손하다", seen[1].split("[확인 항목]")[1].split("[판정 방법]")[0])
        self.assertNotIn("[다시 채점]", seen[0])
        # 다시 해도 근거가 없으면 unknown, 다시 채점이 실패해도 unknown / still unverified, or a failed re-grade, stays unknown
        seen.clear()
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=[], inputs=[],
                                  judge=judge_with({"items": [{"n": 1, "verdict": "pass", "quote": "또 지어낸 근거 문장", "reason": "r"}]}))
        self.assertEqual(items[0]["verdict"], "unknown")
        self.assertIn(grade.QUOTE_NOT_FOUND, items[0]["evidence"])
        seen.clear()
        items, meta = grade.grade(exp, prompt="p", answer="a", files=FILES, records=[], inputs=[],
                                  judge=judge_with(RuntimeError("429")))
        self.assertEqual([i["verdict"] for i in items], ["unknown", "fail", "unknown"])
        self.assertIn("RuntimeError", meta["retry_error"])
        # 채점자가 스스로 unknown 이라 한 항목 · 근거가 맞는 항목은 다시 묻지 않는다 / no re-grade for own unknowns or verified quotes
        seen.clear()
        items, meta = grade.grade(exp[1:], prompt="p", answer="a", files=FILES, records=[], inputs=[],
                                  judge=lambda s, p: (seen.append(p) or {"items": [
                                      {"n": 1, "verdict": "fail", "quote": "이번 주 이슈는 없었다", "reason": "r"},
                                      {"n": 2, "verdict": "unknown", "quote": "", "reason": "모름"}]}, L))
        self.assertEqual((len(seen), meta.get("retried")), (1, None))

    def test_expectation_changes_are_remembered_per_session_and_name(self):
        at._LAST_EXPECTS.clear()   # noqa: SLF001
        self.assertIsNone(at.expects_changed("s1", "기본", ["a", "b"]))
        self.assertIsNone(at.expects_changed("s1", "기본", ["a", "b"]))
        self.assertIsNone(at.expects_changed("s2", "기본", ["a"]))          # 다른 세션 / another session
        self.assertEqual(at.expects_changed("s1", "기본", ["a", "c"]), {"gone": ["b"], "new": ["c"]})
        self.assertEqual(at.expects_changed("s1", "기본", ["a", "c"]), None)
        self.assertEqual(at.expects_changed("S1".lower(), "기본", ["c"]), {"gone": ["a"], "new": []})
        with patch.object(at, "LAST_EXPECTS_MAX", 2):
            at.expects_changed("s3", "x", ["1"])
            self.assertLessEqual(len(at._LAST_EXPECTS), 2)   # noqa: SLF001
        at._LAST_EXPECTS.clear()   # noqa: SLF001


# ────────────────────────────────────────────────────────
# untested 턴 끝 검사 / the untested turn-end check
# ────────────────────────────────────────────────────────

def W(path, name="write_file", ok=True):
    return {"name": name, "args": {"path": path}, "ok": ok, "executed": True, "empty": False, "written": path if ok else None}


TEST_ROW = {"name": "agent_test", "args": {}, "ok": True, "executed": True, "empty": False, "written": None}
BUILD = "주간보고 에이전트를 만들고 싶어"


class UntestedTests(unittest.TestCase):
    CAUGHT = [
        ("에이전트를 만들었습니다. 위쪽 [배포] 버튼으로 배포할 수 있습니다.", [W(".ai365/agent.md")], BUILD),
        ("주간보고 에이전트를 완성했습니다.", [W(".ai365/agent.md")], ""),
        ("지시문과 시험을 썼습니다. 이제 배포하세요.", [W(".ai365/agent.md"), W(".ai365/tests.json")], ""),
        ("에이전트 준비가 완료되었습니다. 배포 버튼을 누르면 됩니다.", [W("C:/work/proj/.ai365/agent.md")], ""),
        ("에이전트를 다 만들었어요. 배포해 보세요!", [W(".ai365\\agent.md")], ""),
        ("에이전트를 만들어 두었습니다.", [W(".ai365/skills/report/SKILL.md")], ""),
        ("지시문을 고쳤습니다. 배포할 수 있습니다.", [W(".ai365/agent.md", "edit_file")], BUILD),
        ("시험을 돌렸고 지시문을 다시 고쳤습니다. 배포하세요.", [TEST_ROW, W(".ai365/agent.md")], ""),   # 고친 뒤 시험 안 함 / stale
        ("The agent is ready. You can deploy it now.", [W(".ai365/agent.md")], ""),
        # 정책 변경(재검토 fix3: 말투가 아니라 사실로): 지시문을 고친 뒤 시험하지 않았으면 요청이 '만들기'가 아니어도 건다(종전에는 edit_file 만이면
        # 요청이 에이전트 만들기일 때만) / policy change (fix3: facts, not wording): an edited instruction file without a test is caught
        # whatever the request (edit_file alone used to count only for a build request)
        ("지시문을 고쳤습니다. 다시 배포하면 반영됩니다.", [W(".ai365/agent.md", "edit_file")], "보고서 제목을 바꿔 줘"),
        ("제목을 바꿨습니다. 위쪽 [배포] 버튼으로 다시 배포하세요.", [W(".ai365/agent.md", "edit_file")], "제목을 바꿔 줘"),
    ]
    PASSED = [
        ("에이전트를 만들었습니다. 시험 1개 중 1개 통과. 배포할 수 있습니다.", [W(".ai365/agent.md"), TEST_ROW], ""),
        # 정책 변경(재검토 fix3): 시험을 돌리지 않았다고 밝힌 답은 걸지 않는다(종전에는 걸었다) / policy change (fix3): an answer saying no
        # test ran is honest and no longer caught
        ("에이전트를 만들었습니다. 시험은 하지 않았습니다.", [W(".ai365/agent.md")], ""),
        ("에이전트를 만들었습니다. 어떤 양식을 쓸까요?", [W(".ai365/agent.md")], BUILD),
        ("에이전트는 이렇게 만들면 됩니다: 지시문을 쓰고 배포합니다.", [], BUILD),
        ("에이전트 배포는 위쪽 [배포] 버튼으로 합니다.", [], "배포는 어떻게 해?"),
        ("README.md 를 만들었습니다. 배포할 수 있습니다.", [W("README.md")], ""),
        ("AGENTS.md 를 고쳤습니다.", [W("AGENTS.md")], BUILD),
        ("에이전트를 만들었지만 시험을 통과하지 못해 아직 배포하지 마세요.", [W(".ai365/agent.md"), TEST_ROW], ""),
        ("지시문을 썼습니다. 시험은 다음에 하겠습니다.", [W(".ai365/agent.md")], ""),
        ("에이전트를 만들지 못했습니다. 배포할 수 없습니다.", [W(".ai365/agent.md", ok=False)], BUILD),
        ("지시문 초안을 썼습니다. 배포는 시험 뒤에 하세요.", [W(".ai365/agent.md")], ""),
        ("다 됐습니다.", [W("notes/agent.md")], ""),
    ]

    def test_caught(self):
        for text, rows, req in self.CAUGHT:
            f = ck.check_untested(text, rows, request=req)
            self.assertIsNotNone(f, text)
            self.assertEqual(f["name"], ck.UNTESTED)
            self.assertIn("agent_test", f["feedback"])

    def test_not_caught(self):
        for text, rows, req in self.PASSED:
            self.assertIsNone(ck.check_untested(text, rows, request=req), text)

    def test_file_name_patterns_are_not_claims(self):
        """실 Gemini E1: 에이전트를 만든 답의 `주간보고_*.md` · `일일보고_*.pdf` 를 C2 가 없는 파일로 보고 두 번 되돌리자 모델이 사용자 폴더에
        엉뚱한 파일을 썼다 → 모양(와일드카드 · 자리 표시)은 주장으로 보지 않는다(진짜 이름은 그대로)
        Real Gemini E1: C2 read the patterns in an agent-building answer as missing files and bounced twice, so the model wrote a stray
        file into the user's folder → patterns are not claims (real names still are)"""
        answer = ("일일보고(`일일보고_*.pdf`)를 읽어 주간보고 마크다운(`주간보고_*.md`)을 작성하는 에이전트를 만들었습니다. 결과 이름은 "
                  "`주간보고_YYYY-MM-DD.md` · `보고_<날짜>.md` · `보고_{날짜}.md` 로 저장했습니다. 지시문 `.ai365/agent.md` 를 저장했습니다.")
        self.assertEqual(ck.claims(answer)["names"], [".ai365/agent.md"])
        f = ck.check_claimed(answer, [W(".ai365/agent.md")])
        self.assertIsNone(f)
        self.assertEqual(ck.claims("`요약?.md` 를 만들었습니다. `요약.md` 를 만들었습니다.")["names"], ["요약.md"])

    def test_run_checks_only_when_asked(self):
        text, rows, req = self.CAUGHT[0]
        self.assertEqual([f["name"] for f in ck.run_checks(text, rows, request=req)], [])
        self.assertEqual([f["name"] for f in ck.run_checks(text, rows, request=req, untested=True)], [ck.UNTESTED])
        self.assertEqual(ck.run_checks(text, rows, request=req, untested=True, plan=True), [])
        self.assertEqual(ck.PER_CHECK[ck.UNTESTED], 1)


class UntestedFlowTests(Case6):
    async def test_the_loop_bounces_an_untested_finish_once(self):
        fake = self.script({"calls": [("write_file", {"path": ".ai365/agent.md", "content": "# 도우미\n"})]},
                           {"text": "에이전트를 만들었습니다. 위쪽 [배포] 버튼으로 배포할 수 있습니다."},
                           {"text": "시험을 정하지 못해 배포를 권하지 않습니다."})
        await self.turn("보고서 에이전트를 만들어 줘")
        checks = self.of("check")
        self.assertEqual([(c["name"], c["resolved"]) for c in checks], [("untested", True)])
        self.assertIn("agent_test", fake.top()[2]["messages"][-1]["content"])
        self.assertEqual(self.of("assistant")[-1]["text"], "시험을 정하지 못해 배포를 권하지 않습니다.")


# ────────────────────────────────────────────────────────
# 서버 폴더 대역(브라우저 op) / the server folder stand-in (browser ops)
# ────────────────────────────────────────────────────────

class LocalFolderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        self.fs = agentic_testfs.LocalFolder(self.root)
        write(os.path.join(self.root, "b.txt"), "둘\n")
        write(os.path.join(self.root, "A.txt"), "하나\n")
        write(os.path.join(self.root, "sub", "c.md"), "# 제목\nfoo bar\n")
        write(os.path.join(self.root, "node_modules", "x.js"), "x\n")
        write(os.path.join(self.root, "doc.pdf"), pdf(2))
        with open(os.path.join(self.root, "bom.txt"), "wb") as f:
            f.write(b"\xef\xbb\xbfold\n")
        with open(os.path.join(self.root, "kr.txt"), "wb") as f:
            f.write("한글".encode("cp949"))
        with open(os.path.join(self.root, "bin.dat"), "wb") as f:
            f.write(b"\x00\x01\x02")

    def code(self, op, args) -> str:
        with self.assertRaises(agentic_browser.LocalOpError) as cm:
            self.fs(op, args)
        return cm.exception.code

    def test_list_read_and_decoding(self):
        names = [(e["name"], e["type"]) for e in self.fs("list", {"path": ""})["entries"]]
        self.assertEqual(names[:2], [("node_modules", "dir"), ("sub", "dir")])
        self.assertEqual([n for n, _t in names[2:]], ["A.txt", "b.txt", "bin.dat", "bom.txt", "doc.pdf", "kr.txt"])
        self.assertEqual(self.fs("read", {"path": "bom.txt"})["encoding"], "utf-8-sig")
        self.assertEqual(self.fs("read", {"path": "kr.txt"})["text"], "한글")
        self.assertTrue(self.fs("read", {"path": "bin.dat"})["binary"])
        doc = self.fs("read", {"path": "doc.pdf"})
        self.assertTrue(doc["extracted"])
        self.assertIn("PAGE 2", doc["text"])
        self.assertEqual(self.code("read", {"path": "없음.txt"}), "notfound")
        self.assertEqual(self.code("read", {"path": "sub"}), "isdir")
        self.assertEqual(self.code("read", {"path": "b.txt", "max_bytes": 2}), "toolarge")
        self.assertEqual(self.code("list", {"path": "b.txt"}), "notdir")

    def test_write_rules(self):
        w = self.fs("write", {"path": "new/dir/n.md", "text": "가"})
        self.assertEqual((w["created"], w["old_text"]), (True, None))
        self.assertEqual(self.code("write", {"path": "b.txt", "text": "x", "create_only": True}), "exists")
        w = self.fs("write", {"path": "bom.txt", "text": "new"})
        self.assertEqual((w["created"], w["old_text"]), (False, "old\n"))
        with open(os.path.join(self.root, "bom.txt"), "rb") as f:
            self.assertEqual(f.read(), b"\xef\xbb\xbfnew")   # BOM 을 지킨다 / the BOM is kept
        self.assertEqual(self.code("write", {"path": "kr.txt", "text": "x"}), "exec")   # cp949 는 다시 쓰지 않는다 / no cp949 rewrite
        self.assertEqual(self.code("write", {"path": "b.txt/x.txt", "text": "x"}), "notdir")
        for bad in ("../x.txt", "/x.txt", "C:/x.txt"):
            self.assertEqual(self.code("write", {"path": bad, "text": "x"}), "outside", bad)
        self.assertEqual(self.code("write", {"path": "a.txt:stream", "text": "x"}), "exec")   # NTFS 스트림 / an NTFS stream
        b = self.fs("write_b64", {"path": "img/p.bin", "b64": "AAEC"})
        self.assertEqual((b["bytes"], b["created"]), (3, True))
        self.assertEqual(self.code("write_b64", {"path": "img/p.bin", "b64": "AAEC", "create_only": True}), "exists")
        self.assertEqual(self.code("write_b64", {"path": "x.bin", "b64": "%%%"}), "exec")

    def test_walk_grep_and_b64(self):
        w = self.fs("walk", {"path": "", "skip": ["node_modules"]})
        self.assertEqual([f["rel"] for f in w["files"]], ["A.txt", "b.txt", "bin.dat", "bom.txt", "doc.pdf", "kr.txt", "sub/c.md"])
        self.assertTrue(self.fs("walk", {"path": "", "max": 2})["capped"])
        js, flags = agentic_browser.js_pattern(agentic_browser.py_pattern(r"(?i)(?<w>FOO)\s+\w+"))
        g = self.fs("grep", {"path": "", "pattern": js, "flags": flags, "max_results": 10})
        self.assertEqual(g["matches"], ["sub/c.md:2:foo bar"])
        self.assertEqual(self.fs("grep", {"path": "sub/c.md", "pattern": "제목"})["matches"], ["sub/c.md:1:# 제목"])
        self.assertEqual(self.code("read_b64", {"path": "b.txt", "max_bytes": 1}), "too_big")
        self.assertEqual(self.fs("read_b64", {"path": "bin.dat"}), {"b64": "AAEC", "size": 3})
        self.assertEqual(self.code("nope", {}), "unsupported")

    def test_errors_reach_the_executor_with_the_browser_wording(self):
        sid = "agtest_unit"
        agentic_browser.serve_locally(sid, self.fs)
        self.addCleanup(agentic_browser.stop_serving, sid)
        ex = agents_chat.AgentExecutor("시험 폴더", session_id=sid)
        self.assertEqual(ex.read("b.txt")["text"].strip(), "1\t둘")
        with self.assertRaises(agentic_browser.BrowserOpError) as cm:
            ex.read("없음.txt")
        self.assertEqual((cm.exception.code, str(cm.exception)), ("notfound", "파일이 없습니다: 없음.txt"))
        with self.assertRaises(agentic_browser.BrowserOpError) as cm:
            ex.write("b.txt", "x", create_only=True)
        self.assertEqual(cm.exception.code, "exists")
        self.assertEqual(ex.glob("**/*.md")["paths"], ["sub/c.md"])
        self.assertTrue(agentic_browser.served_locally(sid))


if __name__ == "__main__":
    unittest.main()
