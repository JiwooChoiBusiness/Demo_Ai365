"""Agentic 6차 G(3단계, 2026-12-27): 에이전트 시험 실행 도구 agent_test(맨 위 루프만, 플랜 모드 제외, 서버 폴더 · 내 컴퓨터 폴더 세션 둘 다).

만든 에이전트를 그 자리에서 배포된 것과 같은 조건으로 돌려 보고 채점한다(계약 6 G 절, 덧붙임 4 의 2 · 3 · 4 · 12 · 15, 덧붙임 3 의 O').
- 시험 = 폴더의 .ai365/tests.json [{name, prompt, files?, expect}] 1~3개. 없거나 깨졌으면 무엇이 틀렸는지 실패 결과로 알린다(스킬 5단계로).
  files 의 경로가 없으면 그 시험은 돌리지 않고 실패로 둔다.
- 같은 조건(코드를 복사하지 않는다): 시험마다 에이전트 대화 모양의 합성 세션(id agtest_…, kind agent)을 만들고 agents_chat.register_trial 로
  그 맥락(묶음 = 임시 폴더, manifest = 시험용)을 건다. 그러면 프롬프트 조립 · 도구 선언 · 판정(judge · probe) · 실행(call_tool)이 배포된 대화와
  같은 agents_chat 함수로 돈다. 쓰는 사람 폴더(브라우저 실행기)는 agentic_browser.serve_locally 로 서버 임시 작업 폴더가 답한다
  (agentic_testfs.LocalFolder = 브라우저 원시 op 의 서버판). 루프는 러너의 _rounds(_Loop(trial=True, floor=True, check_limit=2))라 턴 끝 검사 ·
  모델 바닥 · 혼잡 기다림 · 흘려 받기(화면에는 흘리지 않음) · 할 일 목록 · 생각 깊이가 에이전트 대화의 맨 위 루프와 같다.
- 어긋나는 곳(계약이 정했거나 어쩔 수 없는 것): ask_user 는 선언하지 않는다(물어야 했으면 needed_question, 그래서 프롬프트의 [모를 때] 문단도
  '결과 글에 적는다' 판이다), 승인은 묻지 않고 허용(임시 폴더), 웹 · 연결 도구는 읽기 전용만, 한도 도구 40회 · 5분(정리 라운드 뒤 끊는다),
  쓰는 사람 폴더 op 는 브라우저(JS) 대신 서버(Python), manifest 는 연결된 에이전트의 것(없으면 사용자 폴더 켬 · 웹은 지시문이 웹을 말할 때만 ·
  연결 도구 없음 · 코드 없음). 모델(6차 G 후속): 연결된 에이전트가 있으면 그 manifest 의 모델(비었으면 배포 때처럼 설정 기본값), 없으면 지금
  Agentic 세션이 고른 모델의 체인(배포 기본 모델과 다를 수 있다: 세션을 lite 로 둔 평가에서 시험마다 4-hydrogen 20초 제한 + flash 429 를 거쳐
  느렸다). tests[].model 은 실제로 답한 모델.
- 묶음 = 추천 규칙(agents_store.suggest_files, 서버 폴더는 bundle_suggested)으로 고른 파일을 임시 폴더로 복사. 시험 파일(.ai365/tests.json ·
  test-result.json · test-output/)은 배포 규칙(agents_store.is_test_output)이 이미 빼므로 시험 묶음과 배포 묶음이 같다. 작업 폴더 = 시험의 files 를 같은
  상대 경로로 복사한 임시 폴더(진짜 파일은 건드리지 않는다). 임시 폴더는 시스템 임시 폴더 아래(서버 데이터 폴더 밖)에 두고 늘 지운다(남으면
  잠시 뒤 다시, 서버를 다시 켜면 오래된 것을 치운다).
- 결과: 시험마다 최종 답 · 만든 · 고친 파일(.ai365/test-output/<시험 이름>/ 로 복사, 묶음에 넣지 않는다) · 근거 줄 · 턴 끝 검사 · 답한 모델 ·
  걸린 시간 · needed_question · 채점(agentic_test_grade: expect 마다 pass | fail | unknown + 근거). 마지막 결과는 .ai365/test-result.json
  {at, model, tests: [{name, passed, failed, unknown}]}(배포 대화 상자가 읽는다).
- 이벤트: tool_call(agent_test, subagent: {task_id}) → 안쪽 루프 이벤트(겉봉 task_id, 시험마다 첫 줄은 '시험 i/n' assistant) → tool_result(tests:
  [{name, passed, failed, unknown, seconds, model, needed_question, files, items}], subagent: {task_id, steps, duration_ms}). 작업 행(agentic_tasks,
  kind subagent)을 두어 서랍 · 중단이 서브에이전트와 같게 다룬다.
- 재검토 fix3(2026-12-27): 묻기 모드면 시험을 돌리기 전에 agent_test 자체를 승인으로 묻는다(H3, 사유 ask_mode, 카드 사유 줄에 시험 수 ·
  시험 안의 쓰기가 승인 없이 일어남 · 결과가 남는 곳). 시험 루프의 웹 · 연결 도구(web_search · fetch_page · mcp_tool)는 모드와 상관없이
  접속하지 않는다(선언은 배포된 대화와 같고 실행만 막는다, 결과 글에 밝힌다: '같은 조건'과 다른 점). 오류 · 혼잡 · 시간 한도 · 도구 한도 ·
  거절 반복으로 끝난 시험은 채점하지 않는다(M3). 시험 이름의 앞 점을 떼고 결과 폴더에 .git 조각을 쓰지 않는다(M6). 예산은 시험 사이에서만
  묻는다(M7). 이름만 고른 실행은 결과 파일의 그 시험만 갱신하고, 결과 파일에 지시문 · 시험 정의 해시를 적는다(M9). 해결 못 한 확인은 그
  시험의 최종 답 뒤에 쓴다(L6).
"""
# Agentic phase 6 G (stage 3, 2026-12-27): the agent test tool agent_test (top-level loop only, not in plan mode; server-folder and
# browser-folder sessions alike). The agent just built runs on the spot under the conditions of a deployed agent and is graded
# (contract 6 section G, addendum 4 items 2, 3, 4, 12 and 15, addendum 3's O').
# - Tests = the folder's .ai365/tests.json [{name, prompt, files?, expect}], one to three. Missing or broken → a failed result saying
#   what is wrong (back to skill step 5). A test whose files are missing does not run and fails.
# - Same conditions without copied code: each test gets a synthetic agent-chat session (id agtest_…, kind agent) whose context (the
#   bundle in a temp folder, a test manifest) is hooked with agents_chat.register_trial, so prompt assembly, declarations, checks
#   (judge, probe) and runs (call_tool) are agents_chat's own functions. The user's folder (the browser executor) is answered from a
#   server temp work folder through agentic_browser.serve_locally (agentic_testfs.LocalFolder, the server edition of the browser's
#   primitive ops). The loop is the runner's _rounds (_Loop(trial=True, floor=True, check_limit=2)), so turn-end checks, the model
#   floor, the busy wait, streaming (never shown on screen), the to-do list and effort match an agent chat's top-level loop.
# - Differences (set by the contract or unavoidable): no ask_user (needed_question instead, so the prompt's [모를 때] block is the
#   'write it in the result' edition), approvals granted without asking (a temp folder), read-only web and connectors, caps of 40 tools
#   and five minutes (a wrap-up round, then a cut), user-folder ops in Python on the server instead of JS in a browser, and the
#   manifest of the linked agent (else user folder on, web only when the instructions mention the web, no connectors, no code).
#   The model (phase 6 G follow-up): the linked agent's manifest model (the settings default when empty, as at deploy time), else
#   the model chain the Agentic session picked (it may differ from the deploy default: in an eval with the session on lite every
#   test went through 4-hydrogen's 20 s limit and flash 429s). tests[].model is the model that actually answered.
# - The bundle = the files the suggestion rule picks (agents_store.suggest_files; bundle_suggested for server folders) copied into a
#   temp folder. Test files (.ai365/tests.json, test-result.json, test-output/) are left out by the deploy rule itself
#   (agents_store.is_test_output), so the test bundle equals the deploy bundle. The work folder = a temp folder holding the test's
#   files under the same relative paths (the real files are never
#   touched). Temp folders live under the system temp folder (outside the server data folder) and are always removed (retried a
#   little later when something is left; old ones are swept after a restart).
# - Result per test: the final answer, the files made or changed (copied to .ai365/test-output/<test name>/, never bundled), the
#   evidence line, the turn-end checks, the answering model, the duration, needed_question and the grading (agentic_test_grade). The
#   last result goes to .ai365/test-result.json {at, model, tests: [{name, passed, failed, unknown}]} for the deploy dialog.
# - Events: tool_call (agent_test, subagent: {task_id}) → inner events (envelope task_id; each test opens with a 'test i/n'
#   assistant line) → tool_result (tests: [...], subagent: {task_id, steps, duration_ms}). A task row (agentic_tasks, kind subagent)
#   lets the drawer and stops treat it like a subagent.
# - Re-review fix3 (2026-12-27): in ask mode agent_test itself asks for approval before any test runs (H3; reason ask_mode, the card's
#   reason line names the test count, that writes inside the test happen unasked and where results go). Test loops never reach the
#   web or connectors (web_search, fetch_page, mcp_tool), whatever the mode: declarations match a deployed chat, only the run is
#   blocked, and the result text says so (a difference from 'the same conditions'). Tests ended by an error, busy models, a time or
#   tool cap or repeated refusals are not graded (M3). Leading dots leave test names and no .git segment is written into the result
#   folder (M6). The budget is asked between tests only (M7). A run picked by name updates only that test in the result file, which
#   carries instruction and test-definition hashes (M9). Unresolved checks follow the test's final answer (L6).

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from collections import Counter, OrderedDict

from app import agentic_browser, agentic_docs, agentic_exec, agentic_test_grade as grade, kst

logger = logging.getLogger("ai365.agentic")

NAME = "agent_test"
TESTS_FILE = ".ai365/tests.json"
TEST_OUTPUT_DIR = ".ai365/test-output"      # = agents_store.TEST_OUTPUT_DIR
TEST_RESULT_FILE = ".ai365/test-result.json"   # = agents_store.TEST_RESULT_FILE
TESTS_MIN, TESTS_MAX = 1, 3                 # 시험 수(스킬 5단계 · 평가 E1 과 같다) / tests per file (skill step 5, eval E1)
EXPECT_MAX = 10
EXPECT_CHARS = 300
PROMPT_CHARS = 2000
NAME_CHARS = 60
FILES_MAX = 50                              # 시험 하나의 files 항목 / files entries per test
WORK_FILES_MAX = 200                        # 작업 폴더로 복사하는 파일 수(폴더를 펼친 뒤) / files copied into a work folder
WORK_BYTES_MAX = 50 * 1024 * 1024
WORK_FILE_MAX = 10 * 1024 * 1024            # 파일 하나(브라우저 세션은 read_b64 의 5MB) / one file (5 MB through a browser)
TESTS_JSON_MAX = 256 * 1024
TOOL_MAX = 40                               # 시험 하나의 도구 한도(계약 G) / the tool cap per test (contract G)
TIME_SEC = 300.0                            # 시험 하나의 시간 한도(계약 G) / the time cap per test (contract G)
WRAP_SEC = 45.0                             # 끝나기 이만큼 전에 정리 라운드 / the wrap-up round this long before the cap
OUTPUT_FILES_MAX = 50
OUTPUT_FILE_MAX = 10 * 1024 * 1024
OUTPUT_TOTAL_MAX = 30 * 1024 * 1024
TEXT_READ_MAX = 2 * 1024 * 1024             # 채점용으로 읽는 파일 하나 / one file read for grading
WORK_NAME = "시험 폴더"                      # 시험 대화의 '쓰는 사람 폴더' 이름 / the user-folder name of a test chat
TASK_LABEL = "에이전트 시험"
TEMP_DIR = "ai365-agent-test"
STALE_SEC = 6 * 3600                        # 이보다 오래된 남은 임시 폴더는 치운다 / older leftovers are swept
ANSWER_SHOWN = 600                          # 모델에 주는 결과 글의 최종 답 앞부분 / the final answer's head in the model text

LIMIT_NOTE = ("(시스템 안내) 시험 한도(도구 40회 · 5분)에 거의 닿았습니다. 도구를 더 부르지 말고 지금까지 한 일과 만든 파일을 글로 "
              "정리하세요.")
PLAN_REFUSAL = "플랜 모드에서는 시험을 돌릴 수 없습니다(시험은 결과 파일을 만듭니다). Auto 모드로 바꾼 뒤 다시 부르세요"
NO_TESTS = (f"{TESTS_FILE} 이 없습니다. agent-builder 절차 5단계대로 시험을 1~3개 정해 이 모양으로 쓴 뒤 다시 부르세요:\n"
            '[{"name": "기본 작성", "prompt": "쓰는 사람이 할 법한 요청 한 문장", "files": ["시험에 쓸 예시 자료 경로"], '
            '"expect": ["결과에 \'<양식의 항목 이름>\' 항목이 있다", "`결과_*.md` 모양의 새 파일이 생긴다"]}]')
SHAPE_HINT = ('모양: [{"name": "시험 이름", "prompt": "요청 한 문장", "files": ["이 폴더 기준 경로"], "expect": ["확인할 것 한 줄", …]}] '
              "(시험 1~3개, expect 는 시험마다 1~10줄)")
BUDGET_STOP_TEXT = "예산 한도에서 멈췄습니다"
# 재검토 fix3 / re-review fix3
NOT_GRADED = "시험이 끝까지 돌지 못해 채점하지 않음"                                     # M3
NOT_RUN_BUDGET = "예산 한도에서 멈춰 돌리지 않음"                                         # M7
TRIAL_WEB_NOTE = "시험에서는 웹 · 연결 도구에 접속하지 않습니다(배포 뒤에는 됩니다)."      # H3
# H3: 묻기 모드의 agent_test 승인 카드(사유 ask_mode)의 이름 · 설명(설명은 카드의 사유 줄에 보인다, 300자까지)
# H3: the label and note of agent_test's approval card in ask mode (reason ask_mode; the note shows on the reason line, 300 chars)
ASK_LABEL = "에이전트 시험 {n}개 돌리기"
ASK_NOTE = ("시험 {n}개({names})를 돌립니다. 시험 안에서는 시험 폴더(시험 파일을 복사한 임시 폴더)의 파일 읽기 · 쓰기가 승인 없이 일어나고, "
            "결과는 이 폴더의 .ai365/test-output 과 .ai365/test-result.json 에 남습니다(지난 결과는 바뀝니다). 웹 · 연결 도구는 시험에서 "
            "접속하지 않습니다.")

AGENT_TEST_SPEC = {
    "name": NAME,
    "description": ("이 폴더에서 만든 에이전트(지시문 .ai365/agent.md · 스킬 · 자료)를 .ai365/tests.json 의 시험으로 돌려 본다. 배포된 에이전트 "
                    "대화와 같은 조건(같은 지시문 조립 · 도구 · 판정 · 끝내기 전 확인)으로 돌리되, 시험의 files 는 임시 폴더에 복사해 쓰므로 "
                    "진짜 파일은 바뀌지 않고, 웹 · 연결 도구는 시험에서 접속하지 않는다(배포 뒤에는 된다). 시험마다 expect 를 통과 · 실패 · "
                    "알 수 없음으로 근거와 함께 채점하고(한도 · 오류로 끝난 시험은 채점하지 않는다), 에이전트가 만든 파일은 "
                    ".ai365/test-output/<시험 이름>/ 에 남긴다. 에이전트를 만들거나 고친 뒤에 쓴다. 시험 하나에 몇 분 걸릴 수 있다."),
    "parameters": {"type": "OBJECT", "properties": {
        "name": {"type": "STRING", "description": "돌릴 시험 이름(비우면 모든 시험)"}}}}

_RESERVED = frozenset({"con", "prn", "aux", "nul", "conin$", "conout$", *(f"com{i}" for i in range(1, 10)),
                       *(f"lpt{i}" for i in range(1, 10))})
_BAD_NAME = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')
_TEXT_EXTS = ("md", "markdown", "txt", "html", "htm", "csv", "tsv", "json", "xml", "yaml", "yml", "log", "css", "js", "py", "ini")
_DOC_EXTS = ("pdf", "docx", "xlsx", "xlsm", "pptx")
_IMAGE_EXTS = ("png", "jpg", "jpeg", "gif", "webp", "bmp", "svg")
_WEB_WORDS = re.compile(r"(웹\s*검색|인터넷|web_search|fetch_page|웹\s*페이지|웹에서|온라인\s*검색|검색\s*엔진|최신\s*(?:뉴스|기사|정보))", re.I)


class TestsError(Exception):
    """tests.json 을 쓸 수 없다(사람이 읽는 글, 모델에 그대로 준다) / tests.json cannot be used (readable text for the model)"""


# 세션 · 시험 이름마다 지난번에 돌린 expect(기준이 바뀌면 결과 글에 알린다, 실 Gemini E1 에서 만드는 쪽 모델이 '알 수 없음' 항목을 더 약한
# 항목으로 바꿔 통과시킨 일이 있었다). 메모리에만, 서버를 다시 켜면 비운다
# The expectations each session last ran per test name (a change is called out in the result text: on real Gemini in E1 the building
# model replaced an 'unknown' item with a weaker one to pass). In memory only; a restart clears it
_LAST_EXPECTS: "OrderedDict[tuple[str, str], tuple[str, ...]]" = OrderedDict()
LAST_EXPECTS_MAX = 500


def expects_changed(session_id: str, name: str, expects: list[str]) -> dict | None:
    """지난번과 달라진 expect → {gone, new}(처음이거나 같으면 None), 그리고 이번 것을 기억한다
    The expectations that changed since last time → {gone, new} (None the first time or when equal); this run's set is remembered"""
    key = (str(session_id or ""), str(name or "").lower())
    prev = _LAST_EXPECTS.pop(key, None)
    _LAST_EXPECTS[key] = tuple(expects)
    while len(_LAST_EXPECTS) > LAST_EXPECTS_MAX:
        _LAST_EXPECTS.popitem(last=False)
    if prev is None or list(prev) == list(expects):
        return None
    return {"gone": [e for e in prev if e not in expects], "new": [e for e in expects if e not in prev]}


def expects_renamed(session_id: str, tests: list[dict]) -> dict:
    """이름을 바꾼 시험(재검토 fix3 M9: 시험 이름을 바꿔 기준을 느슨하게 하면 '기준 바뀜'이 뜨지 않던 것) → {새 이름(소문자): {gone, new}}.
    이 세션에서 돌린 적 있는 이름이 tests.json 에서 사라지고 처음 보는 이름이 생겼으면, 사라진 시험의 기준을 gone 으로 알린다(사라진 이름은
    기억에서 지운다) / tests renamed since this session last ran them (re-review fix3 M9: renaming a test to loosen it hid the change)
    → {new name (lower): {gone, new}}; when names this session ran disappeared and unseen names appeared, the vanished tests'
    expectations are reported as gone (and forgotten)"""
    sid = str(session_id or "")
    names = {str(t["name"]).lower() for t in tests}
    gone_keys = [k for k in list(_LAST_EXPECTS) if k[0] == sid and k[1] not in names]
    fresh = [t for t in tests if (sid, str(t["name"]).lower()) not in _LAST_EXPECTS]
    if not gone_keys or not fresh:
        return {}
    gone = [e for k in gone_keys for e in _LAST_EXPECTS.get(k, ())]
    for k in gone_keys:
        _LAST_EXPECTS.pop(k, None)
    return {str(t["name"]).lower(): {"gone": [e for e in gone if e not in t["expect"]], "new": [e for e in t["expect"] if e not in gone],
                                     "renamed": True} for t in fresh}


# ────────────────────────────────────────────────────────
# tests.json
# ────────────────────────────────────────────────────────

def _rel(raw) -> str:
    s = str(raw if raw is not None else "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.rstrip("/")


def parse_tests(text: str) -> list[dict]:
    """tests.json 글 → [{name, prompt, files: [상대 경로], expect: [글]}]. 틀리면 무엇이 틀렸는지 모두 적은 TestsError
    The tests.json text → the tests; TestsError listing every problem otherwise"""
    s = str(text or "").lstrip("\ufeff")
    try:
        raw = json.loads(s)
    except ValueError as e:
        where = f"{getattr(e, 'lineno', '?')}번째 줄" if hasattr(e, "lineno") else ""
        raise TestsError(f"{TESTS_FILE} 이 올바른 JSON 이 아닙니다({where} {getattr(e, 'msg', e)}). {SHAPE_HINT}") from None
    if not isinstance(raw, list):
        raise TestsError(f"{TESTS_FILE} 은 시험들의 JSON 배열([…])이어야 합니다. {SHAPE_HINT}")
    if not TESTS_MIN <= len(raw) <= TESTS_MAX:
        raise TestsError(f"시험은 {TESTS_MIN}~{TESTS_MAX}개로 정하세요(지금 {len(raw)}개). {SHAPE_HINT}")
    problems: list[str] = []
    out: list[dict] = []
    seen: set = set()
    for i, t in enumerate(raw, 1):
        if not isinstance(t, dict):
            problems.append(f"{i}번째 시험이 객체({{…}})가 아닙니다")
            continue
        name = t.get("name")
        if not isinstance(name, str) or not name.strip():
            problems.append(f"{i}번째 시험의 name 이 비었습니다")
            name = ""
        elif len(name.strip()) > NAME_CHARS:
            problems.append(f"{i}번째 시험의 name 은 {NAME_CHARS}자까지입니다")
        name = re.sub(r"\s+", " ", str(name or "")).strip()
        if name and name.lower() in seen:
            problems.append(f"시험 이름이 겹칩니다: {name}")
        seen.add(name.lower())
        prompt = t.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            problems.append(f"{i}번째 시험({name or '이름 없음'})의 prompt 가 비었습니다")
            prompt = ""
        elif len(prompt) > PROMPT_CHARS:
            problems.append(f"{i}번째 시험({name})의 prompt 는 {PROMPT_CHARS:,}자까지입니다")
        files = t.get("files", [])
        if files is None:
            files = []
        if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
            problems.append(f"{i}번째 시험({name})의 files 는 경로(글)의 목록이어야 합니다")
            files = []
        elif len(files) > FILES_MAX:
            problems.append(f"{i}번째 시험({name})의 files 는 {FILES_MAX}개까지입니다")
        rels = []
        for f in files:
            r = _rel(f)
            if not r:
                continue
            if r.startswith("/") or re.match(r"^[A-Za-z]:", r) or ".." in r.split("/"):
                problems.append(f"{i}번째 시험({name})의 files 경로는 이 폴더 기준 상대 경로로 쓰세요: {f}")
                continue
            rels.append(r)
        expect = t.get("expect")
        if not isinstance(expect, list) or not expect or not all(isinstance(x, str) and x.strip() for x in expect):
            problems.append(f"{i}번째 시험({name})의 expect 는 확인할 것을 한 줄씩 적은 글 목록이어야 합니다(1개 이상)")
            expect = []
        elif len(expect) > EXPECT_MAX:
            problems.append(f"{i}번째 시험({name})의 expect 는 {EXPECT_MAX}줄까지입니다")
        elif any(len(x) > EXPECT_CHARS for x in expect):
            problems.append(f"{i}번째 시험({name})의 expect 한 줄은 {EXPECT_CHARS}자까지입니다")
        out.append({"name": name, "prompt": str(prompt or "").strip(), "files": list(dict.fromkeys(rels)),
                    "expect": [re.sub(r"\s+", " ", x).strip() for x in expect]})
    if problems:
        raise TestsError(f"{TESTS_FILE} 을 고치세요: " + " / ".join(problems[:12]) + f". {SHAPE_HINT}")
    return out


def out_name(name: str, used: set) -> str:
    """시험 이름 → .ai365/test-output 아래 폴더 이름(쓸 수 없는 글자는 _, 겹치면 _2). 재검토 fix3 M6: 앞의 점 · 공백도 뗀다('.git' 이라는
    시험 이름이 세션 폴더 안에 git 저장소 꼴 폴더를 만들던 길) / a test name → its output folder name; fix3 M6: leading dots and
    spaces go too (a test named '.git' used to build a git-repository-shaped folder inside the session folder)"""
    s = re.sub(r"\s+", " ", _BAD_NAME.sub("_", str(name or ""))).strip().strip(". ")[:NAME_CHARS].strip(". ") or "시험"
    if s.split(".", 1)[0].strip().lower() in _RESERVED:
        s = "_" + s
    base, k = s, 2
    while s.lower() in used:
        s = f"{base}_{k}"
        k += 1
    used.add(s.lower())
    return s


# ────────────────────────────────────────────────────────
# 임시 폴더 / temp folders
# ────────────────────────────────────────────────────────

_SWEPT = False
_SWEEP_LOCK = threading.Lock()


def temp_root() -> str:
    """시험 임시 폴더의 뿌리(시스템 임시 폴더 아래, 서버 데이터 폴더 밖). 처음 부를 때 오래된 것을 치운다
    The root of test temp folders (under the system temp folder, outside the server data folder); old leftovers are swept once"""
    global _SWEPT
    from app import agents_store   # 지연 임포트 / lazy import
    root = os.path.join(tempfile.gettempdir(), TEMP_DIR)
    os.makedirs(root, exist_ok=True)
    if agentic_exec.inside(root, [str(agents_store.data_dir())]):
        raise RuntimeError("시험 임시 폴더가 서버 데이터 폴더 안입니다")
    with _SWEEP_LOCK:
        if not _SWEPT:
            _SWEPT = True
            now = time.time()
            for n in os.listdir(root):
                p = os.path.join(root, n)
                try:
                    if os.path.isdir(p) and now - os.path.getmtime(p) > STALE_SEC:
                        shutil.rmtree(p, ignore_errors=True)
                except OSError:
                    continue
    return root


def remove_tree(path: str | None) -> None:
    """임시 폴더를 지운다. 도구 스레드가 아직 쓰고 있어 남으면 잠시 뒤 다시(데몬 스레드) / remove a temp folder, retried later if
    a tool thread still writes into it"""
    if not path:
        return
    shutil.rmtree(path, ignore_errors=True)
    if not os.path.exists(path):
        return

    def later():
        for _ in range(10):
            time.sleep(3.0)
            shutil.rmtree(path, ignore_errors=True)
            if not os.path.exists(path):
                return
        logger.warning("에이전트 시험 임시 폴더를 지우지 못함 %s", os.path.basename(path))
    threading.Thread(target=later, name="ai365-agent-test-rm", daemon=True).start()


def _walk_files(root: str) -> list[tuple[str, str]]:
    """폴더 아래 파일들 (상대 경로, 전체 경로), 이름순 · 링크 건너뜀 / the files under a folder, by name, links skipped"""
    out = []
    for cur, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(cur, d)))
        for n in sorted(names):
            full = os.path.join(cur, n)
            if os.path.islink(full):
                continue
            out.append((os.path.relpath(full, root).replace("\\", "/"), full))
    return out


def snapshot(root: str) -> dict:
    """작업 폴더의 파일 → {상대 경로: (크기, 내용 해시)} / the work folder's files → {rel: (size, content hash)}"""
    out = {}
    for rel, full in _walk_files(root):
        try:
            size = os.path.getsize(full)
            h = hashlib.sha1()
            with open(full, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            out[rel] = (size, h.hexdigest())
        except OSError:
            continue
    return out


def changes(root: str, before: dict) -> list[dict]:
    """시험 뒤 새로 생기거나(created) 바뀐(modified) 파일 [{path, kind, bytes}] / files created or modified during the test"""
    after = snapshot(root)
    out = []
    for rel, (size, h) in sorted(after.items()):
        old = before.get(rel)
        if old is None:
            out.append({"path": rel, "kind": "created", "bytes": size})
        elif old != (size, h):
            out.append({"path": rel, "kind": "modified", "bytes": size})
    return out


def read_for_grading(full: str, rel: str) -> str:
    """채점에 쓸 글: 글 파일은 그대로, 문서는 뽑은 글, 그림 · 이진은 한 줄 표시 / the text used for grading"""
    from app import agentic_testfs   # 지연 임포트 / lazy import
    ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
    try:
        size = os.path.getsize(full)
    except OSError:
        return "(읽지 못함)"
    if ext in _DOC_EXTS:
        try:
            text, _cut = agentic_docs.extract_text_safe(path=full, max_chars=60000)
            return str(text or "") or "(글자를 찾지 못함)"
        except agentic_docs.DocError as e:
            return f"(글자를 뽑지 못함: {e})"
    if ext in _IMAGE_EXTS:
        return f"(그림 파일, {size:,}바이트)"
    if size > TEXT_READ_MAX:
        return f"(파일이 커서 읽지 않음, {size:,}바이트)"
    try:
        with open(full, "rb") as f:
            d = agentic_testfs.decode(f.read())
    except OSError:
        return "(읽지 못함)"
    return d[0] if d is not None else f"(이진 파일, {size:,}바이트)"


def _file_texts(root: str, rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        rel = str(r["path"])
        full = os.path.join(root, *rel.split("/"))
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
        out.append({"path": rel, "kind": r.get("kind") or "input", "bytes": int(r.get("bytes") or 0), "ext": ext,
                    "text": read_for_grading(full, rel)})
    return out


# ────────────────────────────────────────────────────────
# 폴더 쪽(서버 폴더 · 내 컴퓨터 폴더) / the session side (server folder, browser folder)
# ────────────────────────────────────────────────────────

class _LocalSide:
    """서버 폴더 세션(local): 서버가 폴더를 직접 읽고 쓴다 / a server-folder session: the server reads and writes the folder itself"""
    kind = "local"

    def __init__(self, folder: str):
        self.folder = os.path.realpath(str(folder))
        self.name = os.path.basename(self.folder.rstrip("\\/")) or "폴더"

    def _inside(self, path: str) -> bool:
        return agentic_exec.inside(path, [self.folder])

    def _find(self, rel: str) -> str | None:
        """대소문자 무시로 찾은 실제 경로(폴더 밖 · 링크면 None) / the real path, case-insensitively (None outside or for links)"""
        from app import agents_store   # 지연 임포트 / lazy import
        cur = self.folder
        for seg in rel.split("/"):
            got = agents_store._find_ci(cur, seg)   # noqa: SLF001 (같은 대소문자 규칙 / the same case rule)
            if got is None:
                return None
            cur = os.path.join(cur, got)
        if os.path.islink(cur) or not self._inside(cur):
            return None
        return cur

    def read_tests(self) -> str | None:
        p = self._find(TESTS_FILE)
        if p is None or not os.path.isfile(p):
            return None
        with open(p, "rb") as f:
            data = f.read(TESTS_JSON_MAX + 1)
        if len(data) > TESTS_JSON_MAX:
            raise TestsError(f"{TESTS_FILE} 이 너무 큽니다({TESTS_JSON_MAX // 1024}KB 까지)")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise TestsError(f"{TESTS_FILE} 을 UTF-8 로 저장하세요") from None

    def linked_id(self) -> str | None:
        from app import agents_store   # 지연 임포트 / lazy import
        return agents_store.read_agent_json(self.folder)

    def bundle(self, dst: str) -> dict:
        from app import agents_store   # 지연 임포트 / lazy import
        return agents_store.bundle_suggested(self.folder, dst)

    def copy_files(self, entries: list[str], dst: str) -> tuple[list[dict], list[dict]]:
        """시험의 files → 작업 폴더(같은 상대 경로). 폴더는 그 아래 전부. → (복사한 [{path, bytes}], 못 한 [{path, reason}])
        The test's files → the work folder under the same relative paths (a folder brings everything below it)"""
        from app import agents_store   # 지연 임포트 / lazy import
        copied, missing = [], []
        total = 0
        for raw in entries:
            try:
                rel = agents_store.clean_rel(raw)
            except agents_store.PathError:
                missing.append({"path": raw, "reason": "쓸 수 없는 경로"})
                continue
            why = agents_store.skip_reason(rel)
            if why:
                missing.append({"path": rel, "reason": why})
                continue
            full = self._find(rel)
            if full is None:
                missing.append({"path": rel, "reason": "없는 파일"})
                continue
            if os.path.isdir(full):
                pairs = [(f"{rel}/{r}", p) for r, p in _walk_files(full)]
            else:
                pairs = [(rel, full)]
            for r, p in pairs:
                if agents_store.skip_reason(r) or not self._inside(p):
                    continue
                size = os.path.getsize(p)
                if size > WORK_FILE_MAX or total + size > WORK_BYTES_MAX or len(copied) >= WORK_FILES_MAX:
                    missing.append({"path": r, "reason": "너무 큼" if size > WORK_FILE_MAX else "시험 파일 한도 초과"})
                    continue
                out = os.path.join(dst, *r.split("/"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copyfile(p, out)
                copied.append({"path": r, "bytes": size})
                total += size
        return copied, missing

    def save_outputs(self, work: str, rows: list[dict], name: str) -> tuple[list[str], list[str]]:
        """만든 · 고친 파일 → .ai365/test-output/<name>/(지난 결과는 지운다) → (세션 폴더 기준 경로들, 남길 말)
        The files made or changed → .ai365/test-output/<name>/ (the last result is removed) → (session-relative paths, notes)"""
        base = os.path.join(self.folder, ".ai365", "test-output")
        target = os.path.join(base, name)
        notes: list[str] = []
        if os.path.lexists(target):
            real = os.path.realpath(target)
            if not os.path.islink(target) and self._inside(real) and os.path.normcase(real) == os.path.normcase(os.path.abspath(target)):
                shutil.rmtree(target, ignore_errors=True)
        out, total = [], 0
        for r in rows[:OUTPUT_FILES_MAX]:
            rel = str(r["path"])
            src = os.path.join(work, *rel.split("/"))
            size = int(r.get("bytes") or 0)
            if agentic_browser._git_part(f"{name}/{rel}"):   # noqa: SLF001 (fix3 M6: .git 조각은 쓰지 않는다 / never a .git segment)
                notes.append(f"{rel} 은(는) 경로에 .git 이 있어 시험 결과 폴더에 복사하지 않았습니다")
                continue
            if size > OUTPUT_FILE_MAX or total + size > OUTPUT_TOTAL_MAX:
                notes.append(f"{rel} 은(는) 커서 시험 결과 폴더에 복사하지 않았습니다")
                continue
            dst = os.path.join(target, *rel.split("/"))
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if not self._inside(os.path.dirname(dst)):
                    notes.append("시험 결과 폴더가 이 폴더 밖으로 이어져 있어 복사하지 않았습니다")
                    break
                shutil.copyfile(src, dst)
            except OSError as e:
                notes.append(f"{rel} 을(를) 복사하지 못했습니다({type(e).__name__})")
                continue
            total += size
            out.append(f"{TEST_OUTPUT_DIR}/{name}/{rel}")
        if len(rows) > OUTPUT_FILES_MAX:
            notes.append(f"만든 파일이 많아 {OUTPUT_FILES_MAX}개만 복사했습니다")
        return out, notes

    def read_result(self) -> str | None:
        """지난 .ai365/test-result.json 글(부분 실행이 다른 시험의 결과를 남기려고 읽는다, fix3 M9) / the last result text (fix3 M9)"""
        p = self._find(TEST_RESULT_FILE)
        if p is None or not os.path.isfile(p) or os.path.islink(p):
            return None
        with open(p, "rb") as f:
            data = f.read(TESTS_JSON_MAX + 1)
        if len(data) > TESTS_JSON_MAX:
            return None
        return data.decode("utf-8-sig", "replace")

    def write_result(self, text: str) -> bool:
        d = os.path.join(self.folder, ".ai365")
        os.makedirs(d, exist_ok=True)
        if not self._inside(d):
            return False
        p = os.path.join(d, "test-result.json")
        if os.path.lexists(p) and (os.path.islink(p) or not self._inside(p)):
            return False
        fd, tmp = tempfile.mkstemp(prefix=".test-result.", suffix=".tmp", dir=d)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            from app import agents_store   # 지연 임포트 / lazy import
            agents_store.retry_replace(tmp, p)
            tmp = ""
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        return True


class _BrowserSide:
    """내 컴퓨터 폴더 세션(browser): 지금의 브라우저 실행기로 읽고 쓴다(서버는 폴더를 볼 수 없다) / a browser-folder session: the
    current browser executor reads and writes (the server cannot see the folder)"""
    kind = "browser"

    def __init__(self, ex, folder_name: str):
        self.ex = ex
        self.name = str(folder_name or "") or "폴더"

    def _whole(self, rel: str) -> str:
        """글 파일 전체(줄 상한 없이: read 의 원시 답) / a text file's whole body (the raw read answer)"""
        r = self.ex._read_op(rel)   # noqa: SLF001 (줄로 자르지 않은 본문 / the body not cut into lines)
        if r.get("binary") or r.get("extracted"):
            return ""
        return agentic_browser._text_of(r)   # noqa: SLF001

    def read_tests(self) -> str | None:
        try:
            r = self.ex._read_op(TESTS_FILE)   # noqa: SLF001
        except agentic_browser.BrowserOpError as e:
            if e.code in ("notfound", "isdir", "notdir"):
                return None
            raise
        if r.get("binary"):
            raise TestsError(f"{TESTS_FILE} 이 글 파일이 아닙니다")
        text = agentic_browser._text_of(r)   # noqa: SLF001
        if len(text.encode("utf-8")) > TESTS_JSON_MAX:
            raise TestsError(f"{TESTS_FILE} 이 너무 큽니다({TESTS_JSON_MAX // 1024}KB 까지)")
        return text

    def linked_id(self) -> str | None:
        from app import agents_store   # 지연 임포트 / lazy import
        try:
            r = self.ex._read_op(agents_store.AGENT_JSON)   # noqa: SLF001
            obj = json.loads(agentic_browser._text_of(r))   # noqa: SLF001
        except (agentic_exec.ExecError, ValueError):
            return None
        aid = obj.get("id") if isinstance(obj, dict) else None
        return aid if agents_store.valid_agent_id(aid) else None

    def _include(self) -> list[str]:
        from app import agents_store   # 지연 임포트 / lazy import
        try:
            r = self.ex._read_op(agents_store.AGENT_JSON)   # noqa: SLF001
            obj = json.loads(agentic_browser._text_of(r))   # noqa: SLF001
        except (agentic_exec.ExecError, ValueError):
            return []
        inc = obj.get("include") if isinstance(obj, dict) else None
        return [x for x in inc[:agents_store.INCLUDE_READ_MAX] if isinstance(x, str) and 0 < len(x) <= 1000] \
            if isinstance(inc, list) else []

    def _walk(self, rel: str = "") -> list[dict]:
        from app import agents_store   # 지연 임포트 / lazy import
        r = self.ex._req("walk", {"path": rel, "skip": sorted(agents_store.SKIP_DIRS | agents_store.SECRET_DIRS),   # noqa: SLF001
                                  "max": agents_store.SCAN_FILES_MAX})
        files = r.get("files")
        return [f for f in files if isinstance(f, dict)] if isinstance(files, list) else []

    def bundle(self, dst: str) -> dict:
        """화면의 훑기와 같은 규칙으로 고른 파일(agents_store.suggest_files)을 읽어 dst 에 둔다 / the suggested files into dst"""
        from app import agents_store as st   # 지연 임포트 / lazy import
        cands = {}
        for f in self._walk(""):
            rel = agentic_browser._clean_rel(f.get("rel"))   # noqa: SLF001
            try:
                rel = st.clean_rel(rel)
            except st.PathError:
                continue
            if st.skip_reason(rel) is not None or int(f.get("size") or 0) > st.FILE_MAX_BYTES:
                continue
            cands.setdefault(st._fold(rel), rel)   # noqa: SLF001
        texts, budget = {}, st.HINT_TOTAL_CHARS
        instr = next((cands[k] for k in st._INSTR_KEYS if k in cands), None)   # noqa: SLF001
        order = ([instr] if instr else []) + [cands[k] for k in sorted(cands) if st._SKILL_KEY.match(k)][:st.HINT_SKILLS_MAX]   # noqa: SLF001
        for rel in order:
            if budget <= 0:
                break
            try:
                t = self._whole(rel)[:st.HINT_CHARS]
            except agentic_exec.ExecError:
                t = ""
            texts[rel] = t
            budget -= len(t)
        sug = st.suggest_files(list(cands.values()), texts, self._include())
        included, skipped, total = [], [], 0
        for rel in sorted(sug, key=st._prio):   # noqa: SLF001 (지시문 먼저 / instructions first)
            if len(included) >= st.FILES_MAX:
                skipped.append({"path": rel, "reason": st.REASON_COUNT})
                continue
            try:
                _r, data = self.ex.read_b64(rel, max_bytes=st.FILE_MAX_BYTES)
            except agentic_exec.ExecError as e:
                skipped.append({"path": rel, "reason": str(e)[:80]})
                continue
            if total + len(data) > st.TOTAL_MAX_BYTES:
                skipped.append({"path": rel, "reason": st.REASON_TOTAL})
                continue
            out = os.path.join(dst, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(data)
            included.append(rel)
            total += len(data)
        warnings = [] if instr else [st.NO_INSTRUCTIONS]
        return {"included": sorted(included), "skipped": skipped, "bytes": total, "warnings": warnings}

    def copy_files(self, entries: list[str], dst: str) -> tuple[list[dict], list[dict]]:
        from app import agents_store   # 지연 임포트 / lazy import
        copied, missing = [], []
        total = 0
        for raw in entries:
            try:
                rel = agents_store.clean_rel(raw)
            except agents_store.PathError:
                missing.append({"path": raw, "reason": "쓸 수 없는 경로"})
                continue
            why = agents_store.skip_reason(rel)
            if why:
                missing.append({"path": rel, "reason": why})
                continue
            try:
                pairs = [(rel, self.ex.read_b64(rel, max_bytes=agentic_browser.B64_MAX_BYTES)[1])]
            except agentic_browser.BrowserOpError as e:
                if e.code == "isdir":
                    pairs = []
                    for f in self._walk(rel):
                        r = agentic_browser._clean_rel(f.get("rel"))   # noqa: SLF001
                        if not r or agents_store.skip_reason(f"{rel}/{r}"):
                            continue
                        try:
                            pairs.append((f"{rel}/{r}", self.ex.read_b64(f"{rel}/{r}",
                                                                          max_bytes=agentic_browser.B64_MAX_BYTES)[1]))
                        except agentic_exec.ExecError as e2:
                            missing.append({"path": f"{rel}/{r}", "reason": str(e2)[:80]})
                elif e.code in ("notfound", "notdir"):
                    missing.append({"path": rel, "reason": "없는 파일"})
                    continue
                else:
                    missing.append({"path": rel, "reason": str(e)[:80]})
                    continue
            for r, data in pairs:
                if total + len(data) > WORK_BYTES_MAX or len(copied) >= WORK_FILES_MAX:
                    missing.append({"path": r, "reason": "시험 파일 한도 초과"})
                    continue
                out = os.path.join(dst, *r.split("/"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, "wb") as fh:
                    fh.write(data)
                copied.append({"path": r, "bytes": len(data)})
                total += len(data)
        return copied, missing

    def save_outputs(self, work: str, rows: list[dict], name: str) -> tuple[list[str], list[str]]:
        out, notes = [], []
        for r in rows[:OUTPUT_FILES_MAX]:
            rel = str(r["path"])
            if int(r.get("bytes") or 0) > agentic_browser.B64_MAX_BYTES:
                notes.append(f"{rel} 은(는) 5MB 가 넘어 시험 결과 폴더에 복사하지 않았습니다")
                continue
            try:
                with open(os.path.join(work, *rel.split("/")), "rb") as f:
                    data = f.read()
                self.ex.write_b64(f"{TEST_OUTPUT_DIR}/{name}/{rel}", data)
            except (OSError, agentic_exec.ExecError) as e:
                notes.append(f"{rel} 을(를) 복사하지 못했습니다({str(e)[:60] or type(e).__name__})")
                continue
            out.append(f"{TEST_OUTPUT_DIR}/{name}/{rel}")
        if len(rows) > OUTPUT_FILES_MAX:
            notes.append(f"만든 파일이 많아 {OUTPUT_FILES_MAX}개만 복사했습니다")
        return out, notes

    def read_result(self) -> str | None:
        """지난 .ai365/test-result.json 글(fix3 M9) / the last result text (fix3 M9)"""
        try:
            r = self.ex._read_op(TEST_RESULT_FILE)   # noqa: SLF001
        except agentic_exec.ExecError:
            return None
        if r.get("binary") or r.get("extracted"):
            return None
        text = agentic_browser._text_of(r)   # noqa: SLF001
        return text if len(text.encode("utf-8")) <= TESTS_JSON_MAX else None

    def write_result(self, text: str) -> bool:
        try:
            self.ex.write(TEST_RESULT_FILE, text)
        except agentic_exec.ExecError:
            logger.warning("test-result.json 을 브라우저 폴더에 쓰지 못함", exc_info=True)
            return False
        return True


# ────────────────────────────────────────────────────────
# 시험용 에이전트(manifest · 합성 대화) / the test agent (manifest, synthetic chat)
# ────────────────────────────────────────────────────────

def _title_of(text: str) -> str:
    for ln in str(text or "").splitlines():
        t = ln.strip()
        if t.startswith("#"):
            t = t.lstrip("#").strip()
            return t if 0 < len(t) <= 40 else ""
        if t:
            return ""
    return ""


def manifest_for(side, bundle_dir: str, owner: str) -> tuple[dict, list[str], bool]:
    """시험용 manifest(배포 양식 B 절 모양) → (manifest, 남길 말, 연결된 에이전트가 있나). 연결된 에이전트(.ai365/agent.json 의 내 에이전트)가
    있으면 그 판의 것을 쓰되 사용자 폴더는 켜고(시험 파일을 쓴다) 연결 도구는 조회형만. 없으면 사용자 폴더 켬 · 웹은 지시문이 웹을 말할 때만 ·
    코드 없음 · 모델은 비워 둔다(trial_model 이 지금 세션의 모델을 쓴다)
    The test manifest (the deploy form's section-B shape) → (manifest, notes, linked?): the linked agent's version manifest when there
    is one (user folder on for the test files, read-kind connectors only); otherwise user folder on, web only when the instructions
    mention the web, no code and an empty model (trial_model then takes the session's model)"""
    from app import agentic_tools, agents_store   # 지연 임포트 / lazy imports
    notes: list[str] = []
    base: dict = {}
    aid = side.linked_id()
    if aid:
        ag = agents_store.get_agent(aid)
        if ag is not None and ag["owner"] == owner:
            v = agents_store.get_version(aid, ag["current_version"]) if ag["current_version"] else None
            v = v or agents_store.get_version(aid, 0)
            base = dict((v or {}).get("manifest") or {})
    tools = base.get("tools") or {}
    _rname, rtext = agents_store.read_instructions(bundle_dir)
    web = bool(tools.get("web")) if base else bool(_WEB_WORDS.search(rtext or ""))
    conns, dropped = [], []
    for cid in tools.get("connectors") or []:
        (conns if agentic_tools.mcp_kind(cid) == "read" else dropped).append(str(cid))
    allowed = agentic_tools.allowed_connector_ids(owner)
    conns = [c for c in conns if allowed is None or c in allowed]
    if dropped:
        notes.append(f"실행형 연결 도구 {len(dropped)}개는 시험에서 뺐습니다(조회형만 씁니다)")
    folder = base.get("folder") if base.get("folder") in ("optional", "required") else "optional"
    m = {"name": str(base.get("name") or _title_of(rtext) or side.name)[:40], "description": str(base.get("description") or "")[:200],
         "buttons": [], "tools": {"web": web, "files": True, "connectors": conns, "code": bool(tools.get("code"))},
         "folder": folder, "model": str(base.get("model") or ""), "effort": str(base.get("effort") or "auto")}
    return m, notes, bool(base)


MODEL_FROM_AGENT = "연결된 에이전트의 모델"
MODEL_FROM_SESSION = "지금 세션의 모델"


def trial_model(parent: dict, manifest: dict, settings: dict, linked: bool) -> tuple[str, str]:
    """시험 루프의 모델(6차 G 후속) → (모델 id, 출처 글). 연결된 에이전트가 있으면 그 manifest 의 모델(비었거나 모르는 값이면 배포 때처럼
    설정 기본값), 없으면 지금 Agentic 세션이 고른 모델(모르는 값이면 설정 기본값). 체인은 그 모델부터 아래로(agentic_store.model_chain)
    The test loop's model (phase 6 G follow-up) → (model id, source text): the linked agent's manifest model (the settings default
    when empty or unknown, as at deploy time), else the model the Agentic session picked (the default when unknown); the chain runs
    from that model down (agentic_store.model_chain)"""
    from app import agentic_store   # 지연 임포트 / lazy import
    if linked:
        want, src = str(manifest.get("model") or ""), MODEL_FROM_AGENT
    else:
        want, src = str((parent or {}).get("model") or ""), MODEL_FROM_SESSION
    return (want if want in agentic_store.MODEL_IDS else settings["default_model"]), src


def trial_session(sid: str, parent: dict, manifest: dict, settings: dict, linked: bool = False) -> dict:
    """시험 대화 = 에이전트 대화(kind agent) 모양의 합성 세션(DB 에 없다). 모델은 trial_model, 생각 깊이는 create_agent_session 과 같은 규칙
    A test chat = a synthetic agent-chat session (never in the DB); the model comes from trial_model, effort follows
    create_agent_session's rules"""
    from app import agentic_store   # 지연 임포트 / lazy import
    model, _src = trial_model(parent, manifest, settings, linked)
    effort = str(manifest.get("effort") or "auto").strip().lower()
    if not agentic_store.effort_ok(model, effort):
        effort = "auto"
    now = kst.now_iso()
    return {"id": sid, "owner": str(parent.get("owner") or ""), "title": manifest["name"], "folder": WORK_NAME, "extra_folders": [],
            "model": model, "effort": effort, "perm_mode": agentic_store.AGENT_PERM, "status": "running", "context_pct": 0,
            "rules": [], "steps": 0, "last_seq": 0, "created": now, "updated": now,
            "connectors": list((manifest.get("tools") or {}).get("connectors") or []), "notify": False, "seen_seq": 0,
            "prev_perm": "", "hooks_trust": "", "compact_seq": 0, "kind": agentic_store.AGENT_KIND, "agent_id": "",
            "agent_version": 0}


def trial_context(manifest: dict, bundle_dir: str, owner: str, token: str) -> dict:
    """agents_chat.context 의 모양: {agent, version, manifest, bundle} / the shape of agents_chat.context"""
    version = {"agent_id": f"trial_{token}", "n": 0, "token": token, "manifest": manifest, "created": kst.now_iso()}
    return {"agent": {"id": "", "owner": owner, "name": manifest["name"], "status": "draft", "current_version": 0},
            "version": version, "manifest": manifest, "bundle": bundle_dir}


# ────────────────────────────────────────────────────────
# 채점 · 결과 글 / grading and the result text
# ────────────────────────────────────────────────────────

def judge_call(system: str, prompt: str):
    """채점자 호출(가벼운 체인, JSON) → (답 객체, 답한 모델). 실패는 예외 그대로 / the grader call (lite chain, JSON)"""
    from app import llm   # 지연 임포트 / lazy import
    t = llm.CallTrace()
    obj = llm.generate(prompt, system=system, json_mode=True, tier="lite", trace=t)
    return obj, t.model


def record_lines(ledger: list[dict]) -> list[str]:
    """시험 루프의 도구 기록(lp.ledger) → 채점자에게 보이는 줄 / the test loop's tool record as lines for the grader"""
    out = []
    for i, r in enumerate(ledger or [], 1):
        a = r.get("args") if isinstance(r.get("args"), dict) else {}
        name = str(r.get("name") or "")
        if name == "save_pdf":
            target = f"{a.get('source') or ''} → {a.get('to') or ''}"
        else:
            target = a.get("path") or a.get("pattern") or a.get("query") or a.get("url") or a.get("name") or ""
        state = "성공" if r.get("ok") else ("거절" if r.get("refused") else "실패")
        out.append(f"{i}. {name} {grade.clip(target, 80)} → {state} · {grade.clip(r.get('summary') or '', 80)}")
    return out


def _secs_text(sec: float) -> str:
    """초 → '45초' · '5분' · '1분 30초' / seconds as readable text"""
    s = int(round(float(sec)))
    if s < 60:
        return f"{s}초"
    return f"{s // 60}분" + (f" {s % 60}초" if s % 60 else "")


def _top_model(models: list[str]) -> str:
    c = Counter(m for m in models if m)
    if not c:
        return ""
    best = max(c.values())
    return next(m for m in reversed(models) if m and c[m] == best)


def _model_label(model: str) -> str:
    from app import agentic_store   # 지연 임포트 / lazy import
    return next((m["label"] for m in agentic_store.MODELS if m["id"] == model), model or "모델 기록 없음")


VERDICT_WORD = {grade.PASS: "통과", grade.FAIL: "실패", grade.UNKNOWN: "알 수 없음"}


def report_text(results: list[dict], extras: list[dict], info: dict, manifest: dict, notes: list[str], want: str,
                floor: str | None) -> tuple[str, str]:
    """모델에 주는 결과 글 → (한 줄 요약, 본문). 약한 모델도 다음에 무엇을 고칠지 알 수 있게 실패 항목 · 근거 · 만든 파일 경로를 적는다
    The result text for the model → (one-line summary, body); failures, evidence and the paths of files made are spelt out so even a
    weak model knows what to fix next"""
    n = len(results)
    ok_n = sum(1 for r in results if grade.passed(r))
    head = f"시험 {n}개 중 {ok_n}개 통과" + (f" · {n - ok_n}개 통과하지 못함" if ok_n < n else "")
    tools = manifest.get("tools") or {}
    # 재검토 fix3 H3: 배포된 대화와 다른 점(웹 · 연결 도구는 선언하지만 시험에서는 접속하지 않는다)을 밝힌다
    # Re-review fix3 H3: the differences from a deployed chat are spelt out (web and connectors are declared but never reached)
    net = ("웹 · 연결 도구: 배포된 대화처럼 선언하지만 " + TRIAL_WEB_NOTE.rstrip(".")
           if (tools.get("web") or tools.get("connectors")) else "웹 · 연결 도구 없음")
    cond = (f"시험 조건: 배포된 에이전트 대화와 같은 지시문 조립 · 도구 선언 · 판정 · 끝내기 전 확인. 다른 점: 사용자 폴더 = 시험의 files 를 "
            f"복사한 임시 폴더(진짜 파일은 그대로), {net}, 시험 안의 쓰기는 묻지 않음, 묻기(ask_user) 없음, 한도 도구 {TOOL_MAX}회 · "
            f"{_secs_text(TIME_SEC)}(한도 · 오류로 끝난 시험은 채점하지 않음)"
            + (f", 모델 {_model_label(info['model'])}({info.get('model_src') or MODEL_FROM_SESSION})부터" if info.get("model") else "")
            + (f", 모델 바닥 {floor}" if floor else "") + ".")
    inc = list(info.get("included") or [])
    lines = [f"{head} ({kst.now().strftime('%m-%d %H:%M')})", cond,
             f"묶음(참고 자료) {len(inc)}개: " + (", ".join(inc[:15]) + (f" 외 {len(inc) - 15}개" if len(inc) > 15 else "") if inc else "없음")]
    for w in list(info.get("warnings") or []) + list(notes or []):
        lines.append(f"주의: {w}")
    for i, (r, x) in enumerate(zip(results, extras), 1):
        ok = grade.passed(r)
        meta = [f"통과 {r['passed']} · 실패 {r['failed']} · 알 수 없음 {r['unknown']}"]
        if r.get("seconds"):
            secs = float(r["seconds"])
            meta.append(f"{secs:.1f}초" if secs < 60 else f"{int(secs // 60)}분 {int(secs % 60)}초")
        if r.get("model"):
            meta.append(_model_label(r["model"]))
        meta.append(f"도구 {x.get('steps', 0)}회")
        lines += ["", f"[시험 {i}] {r['name']} = {'통과' if ok else '통과하지 못함'} ({' · '.join(meta)})",
                  f"요청: {grade.clip(x.get('prompt') or '', 200)}"]
        for it in r["items"]:
            lines.append(f"- [{VERDICT_WORD.get(it['verdict'], it['verdict'])}] {it['expect']} → {it['evidence']}")
        ch = x.get("changed")
        if ch:
            bits = []
            if ch.get("gone"):
                bits.append("빠진 항목: " + " · ".join(f"'{grade.clip(e, 80)}'" for e in ch["gone"][:5]))
            if ch.get("new"):
                bits.append("새 항목: " + " · ".join(f"'{grade.clip(e, 80)}'" for e in ch["new"][:5]))
            what = "시험 이름과 확인 항목(expect)이" if ch.get("renamed") else "이 시험의 확인 항목(expect)이"
            lines.append(f"기준 바뀜: 지난번 시험 뒤 {what} 바뀌었습니다" + (f" ({' / '.join(bits)})" if bits else "")
                         + ". 통과시키려고 기준을 느슨하게 바꿨다면 되돌리세요.")
        if x.get("missing"):
            lines.append("없는 시험 파일: " + ", ".join(f"{m['path']}({m['reason']})" for m in x["missing"][:8]))
        lines.append("에이전트가 만든 파일(read_file 로 열어 볼 수 있다): " + (", ".join(r["files"]) if r["files"] else "없음"))
        if r.get("needed_question"):
            lines.append(f"물어야 했던 것(시험에는 사용자가 없어 묻지 못했다): {r['needed_question']}")
        if x.get("checks"):
            lines.append("끝내기 전 확인: " + " · ".join(x["checks"][:6]))
        for nt in x.get("notes") or []:
            lines.append(f"참고: {nt}")
        if x.get("evidence"):
            lines.append(f"도구 근거: {x['evidence']}")
        ans = str(x.get("answer") or "").strip()
        lines.append("에이전트의 최종 답(앞부분): " + (grade.clip(ans, ANSWER_SHOWN) if ans else "(답 없음)"))
    lines += ["", "[다음에 할 일]"]
    changed = any(x.get("changed") for x in extras)
    if ok_n == n and n:
        lines.append("- 모든 시험이 통과했습니다. 답에 시험 결과 표(시험 · 확인 항목 · 결과 · 근거)를 이 결과 그대로 적고, 위쪽 [배포] 버튼으로 "
                     "배포할 수 있다고 알리세요.")
    else:
        lines += ["- 실패 항목마다 에이전트가 만든 파일을 read_file 로 열어 보고(.ai365/test-output/…), .ai365/agent.md 의 어느 줄이 "
                  "모자랐는지 · 자료가 모자랐는지 찾아 고친 뒤 agent_test 를 다시 부르세요(같은 시험 3번까지).",
                  "- 시험을 통과시키려고 expect 를 느슨하게 고치지 마세요. expect 가 양식과 다르게 적혀 틀렸을 때만 고치고 그 이유를 답에 적으세요.",
                  "- 3번을 해도 안 되면 무엇이 안 되는지 답에 그대로 적고 배포를 권하지 마세요."]
        if any(int(r.get("unknown") or 0) for r in results):
            lines.append("- '알 수 없음' 은 채점자가 결과에서 근거를 글자 그대로 찾지 못했다는 뜻입니다(결과가 틀렸다는 뜻이 아닙니다). 그 항목을 "
                         "지우거나 더 약한 항목으로 바꾸지 말고, 만든 파일을 read_file 로 확인한 뒤 agent_test 를 다시 부르세요(다시 채점합니다).")
    if changed:
        lines.append("- 확인 항목을 바꾼 시험이 있습니다(위 '기준 바뀜'). 답에 무엇을 왜 바꿨는지 적으세요.")
    if want:
        lines.append(f"- 이번에는 '{want}' 시험만 돌렸습니다. 배포를 안내하기 전에 인자 없이 모든 시험을 다시 돌리세요.")
    return head, "\n".join(lines)


# ────────────────────────────────────────────────────────
# 실행 / running
# ────────────────────────────────────────────────────────

async def _run_one(run, lp, tid: str, t: dict, i: int, n: int, bundle_dir: str, manifest: dict, parent: dict, settings: dict,
                   side, out_dir: str, linked: bool = False) -> tuple[dict, dict]:
    """시험 하나 → (tests[] 한 줄, 모델 글에 쓸 덧붙임). linked = 연결된 에이전트가 있나(모델을 고르는 데 쓴다)
    One test → (its tests[] entry, extras for the model text); linked = is there a linked agent (picks the model)"""
    from app import agentic_checks, agentic_runner as ar, agentic_store, agents_chat, llm   # 지연 임포트 / lazy imports
    sid = run.session_id
    res = {"name": t["name"], "passed": 0, "failed": 0, "unknown": 0, "seconds": 0.0, "model": "", "needed_question": "",
           "files": [], "items": []}
    extra = {"prompt": t["prompt"], "answer": "", "notes": [], "steps": 0, "evidence": "", "checks": [], "missing": [],
             "abort": False}
    trial_sid = "agtest_" + uuid.uuid4().hex[:10]
    served = False
    work = None
    try:
        root = await asyncio.to_thread(temp_root)
        work = await asyncio.to_thread(tempfile.mkdtemp, "", "work-", root)
        copied, missing = await asyncio.to_thread(side.copy_files, t["files"], work)
        if missing:
            extra["missing"] = missing
            why = ", ".join(f"{m['path']}({m['reason']})" for m in missing[:4])
            res["items"] = [{"expect": e, "verdict": grade.FAIL, "evidence": grade.clip(f"시험 파일이 없어 돌리지 않음: {why}")}
                            for e in t["expect"]]
            res.update(grade.counts(res["items"]))
            ar.emit(sid, "assistant", ar._tag({"text": f"시험 {i}/{n} · {t['name']}: 시험 파일이 없어 돌리지 않았습니다({why})"},   # noqa: SLF001
                                               tid))
            return res, extra
        before = await asyncio.to_thread(snapshot, work)
        session = trial_session(trial_sid, parent, manifest, settings, linked)
        agents_chat.register_trial(trial_sid, trial_context(manifest, bundle_dir, session["owner"], uuid.uuid4().hex))
        from app import agentic_testfs   # 지연 임포트 / lazy import
        agentic_browser.serve_locally(trial_sid, agentic_testfs.LocalFolder(work))
        served = True
        rules = await asyncio.to_thread(agents_chat.instructions, session)
        child = ar._Loop(task_id=tid, convo=[{"role": "user", "content": t["prompt"]}], history=[], rules=rules,   # noqa: SLF001
                         session=session, trial=True, floor=True, check_limit=2, max_steps=TOOL_MAX,
                         deadline=ar._clock() + max(30.0, TIME_SEC - WRAP_SEC), limit_note=LIMIT_NOTE)   # noqa: SLF001
        seq0 = int((agentic_store.get_session(sid) or {}).get("last_seq") or 0)
        ar.emit(sid, "assistant", ar._tag({"text": f"시험 {i}/{n} · {t['name']}\n요청: {t['prompt']}"}, tid))   # noqa: SLF001
        t0 = ar._clock()   # noqa: SLF001
        final = ""
        # 재검토 fix3 M3: 오류 · 모델 혼잡 · 시간 한도 · 도구 한도 · 거절 반복으로 끝난 시험은 채점하지 않는다(전부 unknown + 이유: '없다' 꼴
        # 항목만 있으면 아무것도 안 한 시험이 통과하던 것) / re-review fix3 M3: a test ended by an error, busy models, a time or tool cap
        # or repeated refusals is not graded (all unknown with the reason: tests holding only 'absent' items used to pass doing nothing)
        cut = ""
        try:
            final = await asyncio.wait_for(ar._rounds(run, child), timeout=TIME_SEC)   # noqa: SLF001
        except asyncio.TimeoutError:
            cut = f"시간 한도({_secs_text(TIME_SEC)})에 닿아 멈췄습니다"
            await _close_dangling(run, tid, seq0)
        except ar._RefusalStop:   # noqa: SLF001
            run.refused_streak = 0
            cut = "거절된 호출이 반복되어 멈췄습니다"
        except (llm.ModelBusyError, llm.ModelUnreachableError) as e:
            cut = f"모델이 응답하지 못해 멈췄습니다({grade.clip(e, 80)})"
            extra["abort"] = True
        except (asyncio.CancelledError, agentic_store.SessionGone, ar._BudgetStop):   # noqa: SLF001
            raise
        except Exception as e:  # noqa: BLE001 (시험 하나의 오류는 그 시험의 결과로 / one test's error becomes its result)
            logger.exception("에이전트 시험 오류 session=%s test=%s", sid, t["name"])
            cut = f"시험을 돌리다 오류가 났습니다({type(e).__name__})"
        if not cut and child.limit_hit == "steps":
            cut = f"도구 한도({TOOL_MAX}회)에 닿아 정리했습니다"
        elif not cut and child.limit_hit == "time":
            cut = f"시간 한도({_secs_text(TIME_SEC)})가 가까워 정리했습니다"
        if cut:
            extra["notes"].append(cut)
        res["seconds"] = round(ar._clock() - t0, 1)   # noqa: SLF001
        final = str(final or "")
        extra["answer"] = final
        extra["steps"] = child.steps
        if final:
            payload = {"text": final[:ar.TEXT_MAX]}
            if child.round_model:
                payload["model"] = child.round_model
            ar.emit(sid, "assistant", ar._tag(payload, tid))   # noqa: SLF001
        if child.late_checks:   # fix3 L6: 해결 못 한 확인은 그 시험의 최종 답 뒤에 / unresolved checks after the test's final answer
            ar.emit_many(sid, [("check", p) for p in child.late_checks])
        if child.trial_blocked:   # fix3 H3: 시험에서 막은 웹 · 연결 도구 / web and connector calls blocked in the test
            extra["notes"].append(f"{TRIAL_WEB_NOTE} 이 시험에서 막은 호출 {len(child.trial_blocked)}번"
                                  f"({', '.join(sorted(set(child.trial_blocked)))}).")
        res["model"] = _top_model([str(x.get("model") or "") for x in child.round_infos])
        res["needed_question"] = agentic_checks.ending_question(final) if final and not cut else ""
        extra["evidence"] = agentic_checks.evidence_line(child.ledger)
        evs = agentic_store.list_events(sid, seq0, 100000, kinds=("check",))
        extra["checks"] = [f"{(e.get('payload') or {}).get('name')}({(e.get('payload') or {}).get('attempt')}번째 · "
                           f"{'다시 시킴' if (e.get('payload') or {}).get('resolved') else '해결 못 함'})"
                           for e in evs if (e.get("payload") or {}).get("task_id") == tid]
        made = await asyncio.to_thread(changes, work, before)
        res["files"], out_notes = await asyncio.to_thread(side.save_outputs, work, made, out_dir)
        extra["notes"] += out_notes
        if cut:
            res["items"] = [{"expect": e, "verdict": grade.UNKNOWN, "evidence": grade.clip(f"{NOT_GRADED}: {cut}")} for e in t["expect"]]
            res.update(grade.counts(res["items"]))
            extra["cut"] = cut
            return res, extra
        files = await asyncio.to_thread(_file_texts, work, made)
        inputs = await asyncio.to_thread(_file_texts, work, [{"path": c["path"], "kind": "input", "bytes": c["bytes"]}
                                                             for c in copied])
        items, meta = await asyncio.to_thread(grade.grade, t["expect"], prompt=t["prompt"], answer=final, files=files,
                                              records=record_lines(child.ledger), inputs=inputs, judge=judge_call)
        res["items"] = [{"expect": it["expect"], "verdict": it["verdict"], "evidence": it["evidence"]} for it in items]
        res.update(grade.counts(items))
        if meta.get("error"):
            extra["notes"].append(f"채점 모델: {meta['error']}")
        return res, extra
    finally:
        if served:
            agentic_browser.stop_serving(trial_sid)
        try:
            agents_chat.forget_trial(trial_sid)
        except Exception:  # noqa: BLE001 (정리 실패가 결과를 막지 않는다 / cleanup never blocks the result)
            logger.warning("에이전트 시험 맥락 정리 실패 %s", trial_sid, exc_info=True)
        if (manifest.get("tools") or {}).get("code"):
            try:
                from app import sandbox   # 지연 임포트 / lazy import
                await asyncio.to_thread(sandbox.remove, trial_sid)
            except Exception:  # noqa: BLE001
                logger.warning("에이전트 시험 코드 실행 방 정리 실패 %s", trial_sid, exc_info=True)
        remove_tree(work)


async def _close_dangling(run, tid: str, seq0: int) -> None:
    """시간 한도로 끊은 시험 루프의 결과 없는 호출에 결과를 쓴다(화면의 도는 카드가 남지 않게) / write results for the calls a time cut
    left without one, so no card keeps spinning"""
    from app import agentic_runner as ar, agentic_store   # 지연 임포트 / lazy imports
    sid = run.session_id
    done, calls = set(), []
    for ev in agentic_store.list_events(sid, seq0, 100000, kinds=("tool_call", "tool_result")):
        p = ev.get("payload") or {}
        if p.get("task_id") != tid or not p.get("call_id"):
            continue
        if ev["kind"] == "tool_result":
            done.add(p["call_id"])
        else:
            calls.append(p)
    items = [("tool_result", ar._tag(ar._result(p["call_id"], str(p.get("tool") or ""), False, "시간 한도",   # noqa: SLF001
                                                "시험 시간 한도에 닿아 멈췄습니다", {}), tid))
             for p in calls if p["call_id"] not in done]
    for p in calls:
        run.inflight.pop(p["call_id"], None)
    if items:
        ar.emit_many(sid, items)


def _not_run(t: dict, why: str) -> tuple[dict, dict]:
    """돌리지 않은 시험의 결과(항목은 전부 unknown + 이유) / the result of a test that did not run (every item unknown with why)"""
    r = {"name": t["name"], "passed": 0, "failed": 0, "unknown": len(t["expect"]), "seconds": 0.0, "model": "", "needed_question": "",
         "files": [], "items": [{"expect": e, "verdict": grade.UNKNOWN, "evidence": why} for e in t["expect"]]}
    return r, {"prompt": t["prompt"], "notes": [why], "steps": 0}


def merged_result(prev_text: str | None, results: list[dict], all_tests: list[dict], hashes: dict) -> dict:
    """test-result.json 에 쓸 내용(재검토 fix3 M9): 이번에 돌린 시험만 새로 쓰고, 다른 시험의 지난 결과는 남긴다(지금 tests.json 에 있는
    시험만). 시험마다 그때의 정의 해시(hash = 지시문 해시 + 그 시험의 정의)를 적어 배포 훑기가 '시험 뒤에 바뀜'을 견준다
    The test-result.json content (re-review fix3 M9): only the tests run now are rewritten, other tests' last results stay (only those
    still in tests.json); each test carries its definition hash (the instruction hash plus that test's definition) so the deploy
    scan can tell 'changed after the test'"""
    from app import agents_store   # 지연 임포트 / lazy import
    keep: list[dict] = []
    ran = {r["name"].lower() for r in results}
    current = {t["name"].lower() for t in all_tests}
    try:
        prev = json.loads(prev_text) if prev_text else None
    except ValueError:
        prev = None
    for t in (prev or {}).get("tests") or [] if isinstance(prev, dict) else []:
        if (isinstance(t, dict) and isinstance(t.get("name"), str) and t["name"].lower() not in ran
                and t["name"].lower() in current):
            keep.append({k: t[k] for k in ("name", "passed", "failed", "unknown", "hash", "at") if k in t})
    by_name = {t["name"].lower(): t for t in all_tests}
    now = kst.now_iso()
    fresh = [{"name": r["name"], "passed": r["passed"], "failed": r["failed"], "unknown": r["unknown"],
              "hash": agents_store.test_def_hash(hashes.get("instructions") or "", by_name.get(r["name"].lower()) or {}), "at": now}
             for r in results]
    order = [t["name"].lower() for t in all_tests]
    tests = sorted(keep + fresh, key=lambda x: order.index(x["name"].lower()) if x["name"].lower() in order else len(order))
    return {"at": now, "model": _top_model([r.get("model") or "" for r in results]), "tests": tests, "hashes": hashes}


async def _execute(run, lp, session: dict, settings: dict, tid: str, want: str, *, call_id: str = "", args: dict | None = None,
                   ask: bool = False) -> dict:
    """시험 실행 본체 → {ok, summary, detail, tests, steps}. tests.json 오류 · 없는 시험은 ok False. 재검토 fix3: ask(묻기 모드)면 시험을
    고른 뒤 돌리기 전에 승인을 묻는다(H3, 거부면 아무것도 돌리지 않는다), 시험 사이에서 예산을 묻는다(M7, 거부면 남은 시험은 돌리지 않고
    budget_stop), 결과 파일은 이번 시험만 갱신하고 정의 해시를 적는다(M9)
    The body of a test run; tests.json errors and unknown names give ok False. Re-review fix3: with ask (ask mode) an approval is asked
    after picking the tests and before running them (H3; a denial runs nothing), the budget is asked between tests (M7; a denial
    leaves the rest unrun and sets budget_stop), and the result file updates only the tests run, with definition hashes (M9)"""
    from app import agentic_runner as ar, agentic_tools, agents_store   # 지연 임포트 / lazy imports
    sid = run.session_id
    browser = agentic_browser.is_browser(session)
    ex = None
    if browser:
        ex = agentic_tools.make_executor(session, settings)
        run.executors.add(ex)
    side = _BrowserSide(ex, session.get("folder")) if browser else _LocalSide(session["folder"])
    bundle_dir = None
    try:
        try:
            raw = await asyncio.to_thread(side.read_tests)
            if raw is None:
                return {"ok": False, "summary": "시험 정의 없음", "detail": NO_TESTS, "tests": [], "steps": 0}
            all_tests = parse_tests(raw)
        except TestsError as e:
            return {"ok": False, "summary": "시험 정의 오류", "detail": str(e), "tests": [], "steps": 0}
        tests = all_tests
        if want:
            pick = [t for t in tests if t["name"] == want] or [t for t in tests if t["name"].lower() == want.lower()]
            if not pick:
                names = ", ".join(t["name"] for t in tests)
                return {"ok": False, "summary": "없는 시험", "detail": f"그런 시험이 없습니다: {want}. 있는 시험: {names}",
                        "tests": [], "steps": 0}
            tests = pick
        if ask:
            # H3: 묻기 모드는 시험을 돌리기 전에 한 번 묻는다(시험 안의 쓰기는 묻지 않으니 이것이 그 승인이다) / ask once before running
            names = ", ".join(t["name"] for t in tests)
            decision = await ar._ask(run, call_id, NAME, dict(args or {}), ASK_LABEL.format(n=len(tests)), "ask_mode", lp.steps,   # noqa: SLF001
                                     rule_call=True, more={"note": ASK_NOTE.format(n=len(tests), names=grade.clip(names, 80))})
            if decision == "deny":
                return {"ok": False, "summary": ar.DENIED, "detail": ar.DENIED, "tests": [], "steps": 0, "refused": True}
            if decision == "always":
                ar._add_rule(sid, NAME, dict(args or {}))   # noqa: SLF001
        root = await asyncio.to_thread(temp_root)
        bundle_dir = await asyncio.to_thread(tempfile.mkdtemp, "", "bundle-", root)
        # 시험 파일(tests.json · test-result.json · test-output/)은 배포 규칙(agents_store.is_test_output)이 빼므로 배포 묶음과 같다(6차 G 후속)
        # Test files are left out by the deploy rule itself (agents_store.is_test_output), so this equals the deploy bundle (G follow-up)
        info = await asyncio.to_thread(side.bundle, bundle_dir)
        manifest, notes, linked = await asyncio.to_thread(manifest_for, side, bundle_dir, str(session.get("owner") or ""))
        info["model"], info["model_src"] = trial_model(session, manifest, settings, linked)
        hashes = {"instructions": await asyncio.to_thread(agents_store.definition_hash, bundle_dir),
                  "tests": agents_store.tests_hash(all_tests)}
        used: set = set()
        results, extras = [], []
        budget_stop = False
        changes_seen = expects_renamed(sid, all_tests)   # 이름을 바꾼 시험 / tests renamed since the last run
        for i, t in enumerate(tests, 1):
            if i > 1 and not await ar._budget_gate(run, lp):   # noqa: SLF001 (M7: 시험 사이에서만 묻는다 / asked between tests only)
                budget_stop = True
                for t2 in tests[i - 1:]:
                    r2, x2 = _not_run(t2, NOT_RUN_BUDGET)
                    results.append(r2)
                    extras.append(x2)
                break
            ar._status(sid, "running", f"에이전트 시험 중: {t['name']} ({i}/{len(tests)})", lp.steps)   # noqa: SLF001
            changed = expects_changed(sid, t["name"], t["expect"]) or changes_seen.get(t["name"].lower())
            r, x = await _run_one(run, lp, tid, t, i, len(tests), bundle_dir, manifest, session, settings, side,
                                  out_name(t["name"], used), linked)
            if changed:
                x["changed"] = changed
            results.append(r)
            extras.append(x)
            if x.get("abort"):   # 모델이 계속 혼잡하면 남은 시험은 돌리지 않는다 / models busy: the rest does not run
                for t2 in tests[i:]:
                    r2, x2 = _not_run(t2, "모델이 혼잡해 돌리지 못함")
                    results.append(r2)
                    extras.append(x2)
                break
        doc = merged_result(await asyncio.to_thread(side.read_result) if want else None, results, all_tests, hashes)
        if not await asyncio.to_thread(side.write_result, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"):
            notes.append(f"{TEST_RESULT_FILE} 을 쓰지 못했습니다")
        summary, detail = report_text(results, extras, info, manifest, notes, want, ar.main_floor())
        return {"ok": True, "summary": summary, "detail": detail, "tests": results,
                "steps": sum(int(x.get("steps") or 0) for x in extras), "budget_stop": budget_stop}
    finally:
        if ex is not None:
            run.executors.discard(ex)
        remove_tree(bundle_dir)


async def run(run, lp, call: dict) -> tuple[dict, int]:
    """맨 위 루프의 agent_test 호출 하나(러너의 _run_calls 가 부른다) → (모델에 줄 함수 응답, 시험 루프가 실행한 도구 수).
    tool_call(subagent: {task_id}) → 시험들 → tool_result(tests, subagent) + 기록(lp.ledger) · 기억. 예산 거부는 결과를 쓴 뒤 _BudgetStop,
    중단은 그대로(마감 이벤트는 stop() 이 썼다)
    One top-level agent_test call (called by the runner's _run_calls) → (the function response for the model, tools the test loops
    ran). tool_call (subagent: {task_id}) → the tests → tool_result (tests, subagent) plus the ledger row and memory. A denied budget
    raises _BudgetStop after the result is written; a stop passes through (stop() wrote the closing events)."""
    from app import agentic_runner as ar, agentic_store, agentic_tools   # 지연 임포트 / lazy imports
    sid = run.session_id
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    want = str(args.get("name") or "").strip()
    session = ar._get(sid)   # noqa: SLF001
    settings = agentic_store.get_settings()
    call_id = "c" + uuid.uuid4().hex[:8]
    base = ar._with_rid({"call_id": call_id, "tool": NAME, "args": ar._event_args(args), "label": agentic_tools.label(NAME, args),   # noqa: SLF001
                         "group": agentic_tools.GROUPS.get(NAME, "agent")}, lp)
    if session.get("perm_mode") == "plan":
        ar.emit_many(sid, [("tool_call", base), ("tool_result", ar._result(call_id, NAME, False, "플랜 모드", PLAN_REFUSAL, {}))],   # noqa: SLF001
                     bump_steps=1)
        response = {"ok": False, "summary": "플랜 모드", "detail": PLAN_REFUSAL}
        ar._log_call(lp, call_id, NAME, args, False, False, True, "플랜 모드", PLAN_REFUSAL, {})   # noqa: SLF001
        ar._remember(run, lp, call_id, call, NAME, args, response)   # noqa: SLF001
        ar._note_refusal(run, True)   # noqa: SLF001
        return response, 0
    task = agentic_store.create_task(sid, "subagent", TASK_LABEL + (f" · {want}" if want else ""))
    tid = task["id"]
    ar.emit(sid, "tool_call", {**base, "subagent": {"task_id": tid}})
    run.inflight[call_id] = {"call_id": call_id, "tool": NAME, "task_id": None}
    run.subtasks[tid] = {"desc": TASK_LABEL, "call_id": call_id}
    t0 = ar._clock()   # noqa: SLF001
    budget_stop = False
    # 재검토 fix3 H3: 묻기 모드면 시험을 돌리기 전에 묻는다('이 세션에서 항상 허용' 규칙이 있으면 묻지 않는다)
    # Re-review fix3 H3: ask mode asks before the tests run (unless an always-allow rule for agent_test exists in this session)
    ask = session.get("perm_mode") == "ask" and not agentic_tools.rule_matches(session.get("rules"), NAME, args)
    try:
        out = await _execute(run, lp, session, settings, tid, want, call_id=call_id, args=args, ask=ask)
        budget_stop = bool(out.get("budget_stop"))
    except ar._BudgetStop:   # noqa: SLF001
        budget_stop = True
        out = {"ok": False, "summary": BUDGET_STOP_TEXT, "detail": BUDGET_STOP_TEXT, "tests": [], "steps": 0}
    except (asyncio.CancelledError, agentic_store.SessionGone):
        raise   # stop() 이 결과 · 작업 행을 닫았다 / stop() closed the result and the task row
    except Exception as e:  # noqa: BLE001 (도구 하나의 오류가 루프를 죽이지 않는다 / one tool error never kills the loop)
        logger.exception("에이전트 시험 실행 오류 session=%s", sid)
        out = {"ok": False, "summary": "시험 실행 오류", "detail": f"시험을 돌리지 못했습니다({type(e).__name__})", "tests": [],
               "steps": 0}
    dur = int((ar._clock() - t0) * 1000)   # noqa: SLF001
    ok, summary, detail = bool(out["ok"]), str(out["summary"]), str(out["detail"])
    payload = ar._result(call_id, NAME, ok, summary, detail, {"duration_ms": dur})   # noqa: SLF001
    payload["tests"] = list(out.get("tests") or [])
    payload["subagent"] = {"task_id": tid, "steps": int(out.get("steps") or 0), "duration_ms": dur}
    ar.emit_many(sid, [("tool_result", payload)], bump_steps=1)
    run.inflight.pop(call_id, None)
    run.subtasks.pop(tid, None)
    refused = bool(out.get("refused"))   # 묻기 모드에서 거부함(fix3 H3) / denied in ask mode (fix3 H3)
    try:
        agentic_store.update_task(tid, status="done" if ok else ("stopped" if (budget_stop or refused) else "error"),
                                  ended=kst.now_iso(), output=detail)
    except Exception:  # noqa: BLE001
        logger.warning("에이전트 시험 작업 행 마감 실패 task=%s", tid, exc_info=True)
    if not budget_stop:
        ar._status(sid, "running", "에이전트 시험을 마쳤습니다", lp.steps)   # noqa: SLF001
    response = {"ok": ok, "summary": summary, "detail": agentic_tools.feedback(NAME, detail, settings)}
    row = ar._log_call(lp, call_id, NAME, args, ok, not refused, refused, summary, detail,   # noqa: SLF001
                       {"tests": payload["tests"]})
    if "observation" in row:
        response["result_status"] = row["observation"]["status"]
    ar._remember(run, lp, call_id, call, NAME, args, response)   # noqa: SLF001
    ar._note_refusal(run, refused)   # noqa: SLF001
    if budget_stop:
        raise ar._BudgetStop()   # noqa: SLF001
    return response, int(out.get("steps") or 0)
