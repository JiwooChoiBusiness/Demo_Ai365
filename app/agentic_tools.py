"""Agentic 모드 도구(2026-10-19): Gemini 함수 선언 · 권한 판정 · 실행 · 사람이 읽는 이름.

- TOOL_SPECS: read_file · list_dir · glob · grep · write_file · edit_file · bash · task_output · web_search · fetch_page
  (report_agent.TOOL_SPECS 와 같은 JSON 스키마, 대문자 타입). MCP 도구는 1차에서 뺀다(2차 Connectors 와 함께).
- classify(): 허용 폴더 밖 경로 → outside(모든 경로 도구), 차단 명령 → deny_cmd(bash), Auto 의 bash 는 안전 목록
  (is_safe_command)에 없으면 auto_cmd, 묻기 모드의 write_file · edit_file · bash · fetch_page → ask_mode. 세션 rules
  (이 세션에서 항상 허용)는 ask_mode · auto_cmd 만 건너뛴다. outside · deny_cmd 는 늘 묻는다(적대 검토 H1 · M2 반영).
- run_tool(): 실행기를 불러 (ok, summary, detail, extra) 를 돌려준다. extra = diff · output · exit_code · task_id ·
  truncated · duration_ms. 실패는 예외가 아니라 ok=False 와 사람이 읽는 메시지로 돌려 모델이 다음 수를 고르게 한다.
- 웹: web_search = llm.generate_grounded_meta(경량 티어, 구글 검색 그라운딩) 의 요약 + 출처, fetch_page = 사설망 차단
  (flow_api_call.check_url) 뒤 httpx GET(20초, 리다이렉트 따라가지 않음) + 정규식으로 script · style · 태그를 걷어 낸 글.
- 2차(2026-10-19): task(서브에이전트, 실행은 루프가 맡는다) · skill(스킬 본문) · mcp_tool(세션에 켠 MCP 도구). TOOL_SPECS =
  기본 선언 목록(1차 10개 + task), specs_for() 가 세션 · 설정 · 프리셋 · 플랜 모드에 맞춰 고른다. classify 는 플랜 모드의 쓰기
  도구를 plan_mode(묻지 않고 거절), Auto 의 실행형 MCP 도구를 mcp_action 으로 돌려준다.
- 내 컴퓨터 폴더(2026-10-20, kind = browser): 실행기 = agentic_browser.BrowserExecutor(도구 함수는 그대로), bash · task_output 은
  선언하지 않고(그래도 부르면 실행기가 거절, 승인은 묻지 않는다), 허용 폴더 밖(outside) 판정은 건너뛴다(폴더 밖은 브라우저가
  거절한다). 스킬 · 명령의 폴더 인자는 None(전역만), 허용 폴더(allowed_roots)는 [].
- 4차(2026-12-22): 코드를 실행하는 명령(python · node · npx, npm test · run …)은 Auto 안전 목록에서 빠져 auto_cmd 승인(H1), fetch_page 는
  검사한 IP 로만 접속(Host · SNI 유지, H2), preview() = 승인 카드의 diff 미리보기(쓰지 않고 계산만, F).
- 에이전트 대화(2026-12-26, kind agent): specs_for · classify · run_tool 이 맨 앞에서 agents_chat 으로 넘긴다(선언 · 판정 · 실행이 다르다).
  실행기는 내 컴퓨터 폴더와 같은 BrowserExecutor(쓰는 사람 폴더), 묶음 도구 ref_* 는 agents_chat 이 묶음 폴더에서 읽는다.
- 6차(2026-12-27, 계약 A · B · N): 안전 판정이 셸을 따른다(is_safe_command(shell=bash | cmd)). bash 는 따옴표 밖의 | & ; < > ( ) { } * ? [ ] ~ #,
  어디에 있든 $ ` \\, 줄바꿈 · 제어 문자 · 보이지 않는 글자, 따옴표를 쓴 첫 낱말, 2,000자 넘는 명령이면 승인이고, 프로그램은 Git Bash 의
  PATH 순서로 찾는다(runs_from_safe_place). 읽기 명령의 경로 인자는 실제 위치(정션 · 링크를 푼 곳)가 허용 폴더 안이어야 한다
  (args_stay_inside). git 은 위험한 긴 옵션(줄임 포함: --output · --contents · --no-index · --ext-diff …) · -O · 절대 경로를, sort 는
  -o 묶음(-ro) · --outp · --compress-program 을 막는다(두 셸 공통). '항상 허용' 규칙은 명령을 잇거나(; && || | &) 치환 · 넘겨주기가 있으면
  맞지 않는다(허용한 프로그램 뒤에 다른 명령을 붙여 넘는 길, 2>&1 · /dev/null · 따옴표 붙은 heredoc 은 된다). 차단 정규식은 따옴표 ·
  역슬래시를 벗긴 꼴에도 대 보고, 16,000자 넘는 명령은 늘 묻는다. read_file 은 문서(.pdf · .docx · .xlsx · .xlsm · .pptx)를
  agentic_docs 로 읽고(pages), write_file · edit_file 은 문서 형식을 분명한 문구로 거절, save_pdf(HTML · 마크다운 → PDF)를 더했다.
- 6차 D · M(2026-12-27): ask_user(사용자에게 묻기) · todo_write(할 일 목록)를 맨 위 루프와 에이전트 대화에 선언한다(선언 · 인자 검사는
  agentic_ask, 실행은 루프). 프리셋(서브에이전트)에는 없고 플랜 모드에는 ask_user 만. run_tool 로 오면(서브에이전트의 호출) 거절한다.
- 6차 L(2026-12-27, 2A): view_file = 그림 파일 · PDF 쪽(4쪽까지)을 모델에게 그림으로(실행기의 read_bytes → view_result: 긴 변 1,600px 원본 +
  320px 썸네일 + viewed). 읽기 도구라 허용 폴더 밖은 outside, 플랜 모드 · 서브에이전트(explorer 포함)에도 선언한다. 에이전트 묶음은 ref_view.
"""
# Agentic mode tools (2026-10-19): Gemini function declarations, permission classification, execution and human labels.
# - TOOL_SPECS: the ten phase-1 tools (same JSON schema shape as report_agent.TOOL_SPECS, upper-case types). MCP tools
#   are left out of phase 1 (they come with Connectors in phase 2).
# - classify(): a path outside the allowed folders → outside (every path tool), a denied command → deny_cmd (bash), an
#   Auto bash command off the safe list (is_safe_command) → auto_cmd, write_file, edit_file, bash and fetch_page in ask
#   mode → ask_mode. Session rules (always allow in this session) skip ask_mode and auto_cmd only; outside and deny_cmd
#   always ask (adversarial review H1 and M2).
# - run_tool(): runs the executor and returns (ok, summary, detail, extra) with extra = diff, output, exit_code, task_id,
#   truncated, duration_ms. Failures come back as ok=False with a readable message, never as exceptions, so the model
#   can choose its next move.
# - Web: web_search = the summary and sources of llm.generate_grounded_meta (lite tier, Google Search grounding);
#   fetch_page = the private-network guard (flow_api_call.check_url), then an httpx GET (20 s, no redirects) with
#   scripts, styles and tags stripped by regex.
# - Phase 2 (2026-10-19): task (subagents, run by the loop), skill (a skill's text) and mcp_tool (MCP tools turned on for
#   the session). TOOL_SPECS is the default declaration list (the ten phase-1 tools plus task); specs_for() picks the
#   list for a session, its settings, a preset and plan mode. classify returns plan_mode (refused, never asked) for
#   write tools in plan mode and mcp_action for action-kind MCP tools in Auto.
# - Folders on my computer (2026-10-20, kind = browser): the executor is agentic_browser.BrowserExecutor (the tool
#   functions stay), bash and task_output are not declared (a call anyway is refused by the executor, never asked), and
#   the outside check is skipped (the browser refuses paths leaving the folder). Skills and commands get None as the
#   folder (global ones only) and allowed_roots is [].
# - Phase 4 (2026-12-22): commands that run code (python, node, npx, npm test, run …) left the Auto safe list and ask with
#   auto_cmd (H1); fetch_page connects to the vetted IP only (Host and SNI kept, H2); preview() is the approval card's diff
#   preview, computed without writing (F).
# - Agent chats (2026-12-26, kind agent): specs_for, classify and run_tool hand over to agents_chat first (declarations,
#   permission and running differ). The executor is the browser-folder BrowserExecutor (the user's folder); the bundle tools
#   ref_* are read from the bundle folder by agents_chat.
# - Phase 6 (2026-12-27, contract A, B, N): the safety check follows the shell (is_safe_command(shell=bash | cmd)). In bash,
#   | & ; < > ( ) { } * ? [ ] ~ # outside quotes, $ ` \ anywhere, newlines, control or invisible characters, a quoted first word
#   or more than 2,000 characters all ask, and programs are looked up in Git Bash's PATH order (runs_from_safe_place). Path
#   arguments of reading commands must really sit inside the allowed folders after junctions and links resolve
#   (args_stay_inside). git refuses dangerous long options (abbreviations too: --output, --contents, --no-index, --ext-diff …),
#   -O and absolute paths; sort refuses -o clusters (-ro), --outp and --compress-program (both shells). Always-allow rules no
#   longer match commands that chain (; && || | &), substitute or redirect (the way past an allowed program by appending
#   another command; 2>&1, /dev/null and heredocs with a quoted delimiter still match). Deny patterns are also tried on the
#   command with quotes and backslashes removed, and commands over 16,000 characters always ask. read_file reads documents
#   (.pdf, .docx, .xlsx, .xlsm, .pptx) through agentic_docs (pages), write_file and edit_file refuse document formats with a
#   clear message, and save_pdf (HTML or Markdown → PDF) is new.
# - Phase 6 D and M (2026-12-27): ask_user (ask the user) and todo_write (the to-do list) are declared to the top-level loop and
#   agent chats (declarations and argument checks in agentic_ask, the loop runs them). Presets (subagents) never get them and
#   plan mode gets ask_user only; one reaching run_tool (a subagent's call) is refused.
# - Phase 6 L (2026-12-27, 2A): view_file shows image files and PDF pages (four at most) to the model as images (the executor's
#   read_bytes → view_result: 1,600 px originals, 320 px thumbnails and viewed). A read tool: outside paths ask, and plan mode and
#   subagents (explorer included) declare it too. The agent bundle uses ref_view.

import html
import ipaddress
import json
import logging
import os
import re
import shlex
import socket
import time
import unicodedata
from urllib.parse import urlsplit

import httpx

from app import agentic_agent_test, agentic_ask, agentic_browser, agentic_docs, agentic_exec, flow_api_call, llm
from app.agentic_exec import ExecError

logger = logging.getLogger("ai365.agentic")

GROUPS = {"read_file": "read", "list_dir": "read", "glob": "search", "grep": "search", "write_file": "write",
          "edit_file": "write", "save_pdf": "write", "bash": "run", "task_output": "run", "web_search": "web", "fetch_page": "web",
          "task": "agent", "skill": "read", "mcp_tool": "mcp",
          # 에이전트 대화(2026-12-26): 묶음 도구 · 코드 실행(2단계) / agent chats: bundle tools and code execution (phase 2)
          "ref_list": "read", "ref_read": "read", "ref_search": "search",
          "run_code": "run", "work_list": "read", "work_put": "write", "work_get": "write", "work_remove": "write",
          # 6차 D · M: 되묻기 · 할 일 목록(화면의 GROUP_OF 와 같다) / phase 6 D and M: ask and to-dos (the screen's GROUP_OF)
          "ask_user": "ask", "todo_write": "plan"}
# 6차 L(2026-12-27): 그림으로 보기(Agentic · 에이전트 대화의 사용자 폴더 = view_file, 에이전트 묶음 = ref_view) / phase 6 L: viewing as images
GROUPS.update({"view_file": "read", "ref_view": "read"})
# 6차 G(2026-12-27): 에이전트 시험(서브에이전트처럼 안쪽 루프를 품는다) / phase 6 G: the agent test (holds an inner loop like a subagent)
AGENT_TEST = agentic_agent_test.NAME
GROUPS[AGENT_TEST] = "agent"
WRITE_TOOLS = ("write_file", "edit_file", "save_pdf", "bash")
PATH_TOOLS = ("read_file", "view_file", "list_dir", "glob", "grep", "write_file", "edit_file")
# 내 컴퓨터 폴더 세션이 선언하지 않는 도구(명령 실행 없음, 2026-10-20) / tools a browser-folder session does not declare
BROWSER_NO_TOOLS = ("bash", "task_output")
# 묻기 모드에서 묻는 bash 밖의 도구(fetch_page = 적대 검토 M2, save_pdf = 6차) / ask-mode tools besides bash
ASK_TOOLS = ("write_file", "edit_file", "save_pdf", "fetch_page")
# 플랜 모드에서 선언하는 도구(읽기 · 조사만). 6차: ask_user 도 된다(계약 D). todo_write 는 빼다(계획 자체가 답이라 남은 할 일 검사와 겹친다)
# The tools declared in plan mode (reading and research only); phase 6: ask_user too (contract D). todo_write is left out (the plan
# itself is the answer, which would clash with the to-do check)
PLAN_TOOLS = ("read_file", "view_file", "list_dir", "glob", "grep", "web_search", "fetch_page", "task", "skill", "ask_user")
# 맨 위 루프 · 에이전트 대화에만 선언하는 도구(서브에이전트 · 시험 실행에는 없다, 6차 D · M) / top-level loop and agent chats only
TOP_ONLY_TOOLS = ("ask_user", "todo_write")
PRESETS = ("explorer", "worker", "reviewer")
_EXPLORER = ("read_file", "view_file", "list_dir", "glob", "grep", "web_search", "fetch_page", "skill")
PLAN_REFUSAL = "플랜 모드에서는 읽기 · 조사만 할 수 있습니다. 계획을 글로 제시하세요"
SUBAGENT_RESULT_MAX = 8000         # task 결과(서브에이전트 최종 글) 상한 / cap of a task result (the subagent's final text)
SKILL_TEXT_MAX = 20000

EVENT_DETAIL_MAX = 4000            # tool_result.detail(화면) 상한 / tool_result.detail cap (screen)
MODEL_DETAIL_MAX = 6000            # 모델에 돌려주는 결과 하나의 기본 상한 / default cap of one result fed to the model
# 도구 명세가 더 큰 본문을 정한 도구 / tools whose spec sets a bigger body
MODEL_DETAIL_BY_TOOL = {"read_file": 60000, "fetch_page": 30000, "skill": SKILL_TEXT_MAX + 2000, "task": SUBAGENT_RESULT_MAX + 200,
                        AGENT_TEST: 24000}   # 6차 G: 시험마다 항목 · 근거 · 만든 파일 · 답 앞부분 / per test: items, evidence, files, answer
DIFF_MAX = 50000
FETCH_TIMEOUT = 20
FETCH_MAX_CHARS = 30000
FETCH_MAX_BYTES = 2_000_000
FETCH_UA = "Mozilla/5.0 (compatible; Ai365-Agentic/1.0)"
TRANSPORT = None   # 테스트 이음새(httpx 전송) / test seam (an httpx transport)
RESOLVE = None     # 테스트 이음새(이름 풀기, 기본 socket.getaddrinfo, 4차 H2) / test seam (name resolution, phase 4 H2)
# 승인 카드 미리보기(4차 F, 2026-12-22) / the approval card preview (phase 4 F)
PREVIEW_DIFF_MAX = 20000           # 싣는 diff 상한(글자) / the diff cap carried in the payload
PREVIEW_INPUT_MAX = 1_000_000      # 이보다 큰 본문은 계산하지 않는다(difflib 가 느리다) / larger bodies are skipped (difflib is slow)
PREVIEW_BROWSER_SEC = 5.0          # 내 컴퓨터 폴더의 읽기 대기 / the browser read wait for browser-folder sessions
PREVIEW_TOOLS = ("write_file", "edit_file")

WEB_SYSTEM = "웹 검색 결과를 바탕으로 검색어에 대한 핵심 사실을 한국어로 간결하게 정리하라. 확인되지 않은 내용은 쓰지 않는다."

_PATH_DESC = "작업 폴더 기준 상대 경로 또는 절대 경로"

# bash 도구 설명(6차 A): 이 서버가 실제로 쓰는 셸에 맞춘다(기동 때 한 번) / the bash tool description follows the real shell (once)
_BASH_DESC = {
    "bash": ("작업 폴더에서 bash 명령을 실행한다(이 서버 = {label}). 여러 줄 · 따옴표 · heredoc(python - <<'EOF' … EOF)을 쓴 그대로 "
             "보내면 된다(임시 스크립트로 실행). 결과 첫 줄에 종료 코드가 있고, 0 이 아니면 실패다. 출력(stdout + stderr)이 없으면 "
             "'(출력 없음)' 이라고 온다. 명령마다 새 셸이 작업 폴더에서 시작하고, 명령이 띄운 프로세스는 명령이 끝나면 함께 끝난다. "
             "빌드 · 테스트 · git · 계산처럼 꼭 필요할 때만 쓰고, 파일 읽기 · 찾기 · 검색은 read_file · glob · grep 으로 한다(문서도 "
             "read_file 로 읽는다). 서버처럼 끝나지 않는 명령은 background=true 로 띄운다."),
    "cmd": ("작업 폴더에서 Windows 명령 프롬프트(cmd) 명령을 실행한다. 한 줄 명령만 실행된다(줄바꿈이 든 명령은 거절되니 스크립트를 "
            "파일로 쓴 뒤 한 줄로 실행한다). 결과 첫 줄에 종료 코드가 있고, 0 이 아니면 실패다. 출력이 없으면 '(출력 없음)' 이라고 온다. "
            "명령이 띄운 프로세스는 명령이 끝나면 함께 끝난다. 빌드 · 테스트 · git 처럼 꼭 필요할 때만 쓰고, 파일 읽기 · 찾기 · 검색은 "
            "read_file · glob · grep 으로 한다(문서도 read_file 로 읽는다). 서버처럼 끝나지 않는 명령은 background=true 로 띄운다."),
}


def bash_spec(shell=None) -> dict:
    """지금 셸에 맞춘 bash 도구 선언 / the bash declaration for the current shell"""
    sh = shell or agentic_exec.shell_info()
    fam = sh.family
    desc = _BASH_DESC[fam].format(label=sh.label or "bash")
    return {"name": "bash", "description": desc,
            "parameters": {"type": "OBJECT", "properties": {
                "command": {"type": "STRING",
                            "description": "실행할 명령(여러 줄 가능)" if fam == "bash" else "실행할 명령 한 줄"},
                "timeout_sec": {"type": "INTEGER", "description": "시간 제한(초, 기본 = 관리자 설정, 최대 600)"},
                "background": {"type": "BOOLEAN", "description": "true 면 백그라운드로 띄우고 작업 id 만 바로 돌려준다"}},
                "required": ["command"]}}


DOC_EXTS_TEXT = ".pdf · .docx · .xlsx · .xlsm · .pptx"
SAVE_PDF_SPEC = {
    "name": "save_pdf",
    "description": "폴더의 HTML(.html · .htm) · 마크다운(.md) · 글(.txt) 파일을 PDF 로 저장한다(A4, 한글 글꼴). 같은 폴더의 그림 · CSS "
                   "파일만 넣고 바깥 자원(원격 그림 · 글꼴 · CSS)은 불러오지 않는다. 결과에 쪽 수 · 크기와 PDF 에 반영되지 않은 CSS "
                   "경고(가로 배치 · 위치 고정 · 그림자 등)가 온다. 쓰기 판정은 write_file 과 같다. 워드 · 엑셀 · 파워포인트는 만들 수 없다.",
    "parameters": {"type": "OBJECT", "properties": {
        "source": {"type": "STRING", "description": "PDF 로 만들 .html · .htm · .md · .txt 파일 경로"},
        "to": {"type": "STRING", "description": "저장할 .pdf 경로(비우면 source 와 같은 이름의 .pdf)"}}, "required": ["source"]}}

_BASE_SPECS = [
    {"name": "read_file",
     "description": "파일을 읽는다. 글 파일은 줄 번호와 함께(기본 2000줄, 최대 60,000자, 큰 파일은 offset(시작 줄, 1부터)과 "
                    "limit(줄 수)으로 나눠 읽는다). 문서(" + DOC_EXTS_TEXT + ")는 글자를 뽑아 주고 첫 줄에 무엇이 빠졌는지(표의 칸 · "
                    "그림 · 색 · 배치) 알려 준다. PDF 쪽 · 슬라이드 · 시트는 pages 로 고른다. 문서는 명령(python 등)으로 우회하지 말고 "
                    "read_file 로 읽는다. 파일을 고치기 전에 반드시 먼저 읽는다.",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "description": _PATH_DESC},
         "offset": {"type": "INTEGER", "description": "시작 줄 번호(1부터, 기본 1)"},
         "limit": {"type": "INTEGER", "description": "읽을 줄 수(기본 2000)"},
         "pages": {"type": "STRING", "description": "문서의 범위(PDF 쪽 · 파워포인트 슬라이드 · 엑셀 시트 번호). 예: \"1-3\", \"2,5\". "
                                                    "없으면 처음부터 상한까지"}}, "required": ["path"]}},
    # 6차 L(2026-12-27): 그림 파일 · PDF 쪽을 모델이 그림으로 본다 / phase 6 L: the model sees image files and PDF pages as images
    {"name": "view_file",
     "description": "그림 파일(.png · .jpg · .jpeg · .gif · .webp · .bmp)이나 PDF 의 쪽을 그림으로 본다(긴 변 1,600px, PDF 는 한 번에 "
                    "4쪽까지 pages 로 고르고 없으면 1쪽부터 4쪽). 모양 · 색 · 배치 · 표의 칸 · 그림 속 글자처럼 read_file(글자만 뽑는다)로 알 수 "
                    "없는 것을 확인할 때 쓴다. 그림에서 직접 본 것만 말하고, 보지 않은 것을 본 것처럼 말하지 않는다.",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "description": _PATH_DESC},
         "pages": {"type": "STRING", "description": "PDF 쪽 범위(예: \"1-2\", \"3\"), 한 번에 4쪽까지. 그림 파일은 비운다"}},
         "required": ["path"]}},
    {"name": "list_dir",
     "description": "폴더의 항목(이름 · 종류 · 크기)을 본다(최대 500개). path 를 비우면 작업 폴더.",
     "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "description": _PATH_DESC}}}},
    {"name": "glob",
     "description": "glob 패턴으로 파일을 찾는다(예: **/*.py, src/**/*.ts, *.md). 최근에 고친 것부터 최대 500개. "
                    ".git · node_modules 같은 무거운 폴더는 건너뛴다.",
     "parameters": {"type": "OBJECT", "properties": {
         "pattern": {"type": "STRING", "description": "glob 패턴(구분자 /, .. 과 절대 경로는 쓸 수 없다)"},
         "path": {"type": "STRING", "description": "찾기 시작할 폴더(기본 작업 폴더)"}}, "required": ["pattern"]}},
    {"name": "grep",
     "description": "파일 내용에서 정규식(Python re)을 찾아 '경로:줄:내용' 목록으로 돌려준다(기본 200개). 글 파일만 찾는다: "
                    "문서(" + DOC_EXTS_TEXT + ") 속 글은 찾지 못하니 read_file 로 읽는다.",
     "parameters": {"type": "OBJECT", "properties": {
         "pattern": {"type": "STRING", "description": "정규식. 대소문자를 무시하려면 앞에 (?i)"},
         "path": {"type": "STRING", "description": "찾을 폴더나 파일(기본 작업 폴더)"},
         "glob": {"type": "STRING", "description": "파일 이름 거르기(예: *.py)"},
         "max": {"type": "INTEGER", "description": "최대 결과 수(기본 200)"}}, "required": ["pattern"]}},
    {"name": "write_file",
     "description": "글 파일을 새로 만들거나 내용 전체를 바꿔 쓴다(UTF-8). 있는 파일의 일부만 고칠 때는 edit_file 을 쓴다. "
                    "문서 형식(" + DOC_EXTS_TEXT + ")은 쓸 수 없다(PDF 는 HTML · 마크다운으로 쓴 뒤 save_pdf).",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "description": _PATH_DESC},
         "content": {"type": "STRING", "description": "파일 전체 내용"}}, "required": ["path", "content"]}},
    {"name": "edit_file",
     "description": "파일의 old_string 을 new_string 으로 바꾼다. old_string 은 파일에서 정확히 한 곳과 일치해야 한다"
                    "(들여쓰기 · 공백까지 같게). 일치하는 곳을 모두 바꾸려면 replace_all=true.",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "description": _PATH_DESC},
         "old_string": {"type": "STRING", "description": "바꿀 원래 글(read_file 결과의 줄 번호와 탭은 빼고)"},
         "new_string": {"type": "STRING", "description": "새 글"},
         "replace_all": {"type": "BOOLEAN", "description": "일치하는 곳을 모두 바꾼다(기본 false)"}},
         "required": ["path", "old_string", "new_string"]}},
    SAVE_PDF_SPEC,
    bash_spec(),
    {"name": "task_output",
     "description": "bash(background=true) 로 띄운 작업의 지금 출력과 상태를 본다.",
     "parameters": {"type": "OBJECT", "properties": {
         "task_id": {"type": "STRING", "description": "bash 가 돌려준 작업 id"}}, "required": ["task_id"]}},
    {"name": "web_search",
     "description": "웹을 검색해 요약과 출처(제목 · 주소)를 돌려준다. 작업 폴더에 없는 바깥 정보가 필요할 때만 쓴다.",
     "parameters": {"type": "OBJECT", "properties": {
         "query": {"type": "STRING", "description": "검색어(한 문장)"},
         "max": {"type": "INTEGER", "description": "출처 수(기본 5)"}}, "required": ["query"]}},
    {"name": "fetch_page",
     "description": "웹 페이지(http · https)의 본문을 글로 읽는다(최대 30,000자). 리다이렉트는 따라가지 않으니 알려 준 새 주소로 "
                    "다시 부른다. 사내망 · 내부 주소는 읽을 수 없다.",
     "parameters": {"type": "OBJECT", "properties": {
         "url": {"type": "STRING", "description": "읽을 주소"}}, "required": ["url"]}},
]
# 2차 도구 / phase-2 tools
SKILL_SPEC = {
    "name": "skill",
    "description": "스킬(작업 방법 안내서)의 본문을 읽는다. 시스템 프롬프트의 [사용 가능한 스킬] 목록에 있는 이름만 쓴다. "
                   "관련된 일을 시작하기 전에 먼저 읽고 그 지침을 따른다.",
    "parameters": {"type": "OBJECT", "properties": {
        "name": {"type": "STRING", "description": "스킬 이름"}}, "required": ["name"]}}
MCP_SPEC = {
    "name": "mcp_tool",
    "description": "관리 센터에 연결된 외부 도구(MCP)를 부른다. connector_id 는 시스템 프롬프트의 [연결된 도구(mcp_tool)] 목록의 id, "
                   "inputs_json 은 그 도구의 입력값을 담은 JSON 객체 문자열이다(입력이 없으면 {}).",
    "parameters": {"type": "OBJECT", "properties": {
        "connector_id": {"type": "STRING", "description": "[연결된 도구(mcp_tool)] 목록의 id"},
        "inputs_json": {"type": "STRING", "description": "입력값 JSON 객체 문자열(예: {\"query\": \"서울\"}), 없으면 {}"}},
        "required": ["connector_id"]}}
TASK_SPEC = {
    "name": "task",
    "description": "서브에이전트에게 독립적인 일을 맡기고 그 최종 보고 글을 받는다. preset: explorer = 읽기 · 찾기 · 웹 조사만"
                   "(가벼운 모델, 빠름), worker = 파일 고치기 · 명령 실행까지, reviewer = 읽기 + 명령으로 검증하고 판정만. "
                   "서브에이전트는 이 대화를 보지 못하니 prompt 에 목표 · 범위 · 필요한 맥락 · 돌려받을 결과 모양을 모두 적는다. "
                   "서로 독립적인 일은 한 번에 여러 task 로 부르면 동시에 돈다.",
    "parameters": {"type": "OBJECT", "properties": {
        "description": {"type": "STRING", "description": "화면에 보일 짧은 이름(3~6낱말)"},
        "prompt": {"type": "STRING", "description": "서브에이전트에게 줄 지시 전문"},
        "preset": {"type": "STRING", "enum": list(PRESETS), "description": "explorer | worker | reviewer"},
        "model": {"type": "STRING", "description": "(선택) 모델 id: gemini-4-hydrogen · gemini-3.5-flash · gemini-3.5-flash-lite"}},
        "required": ["description", "prompt", "preset"]}}
# 내 컴퓨터 폴더 세션의 task 선언: 명령 실행이 없는 프리셋 설명(2026-10-20 검토 반영) / the browser-folder task declaration
TASK_SPEC_BROWSER = {**TASK_SPEC, "description": (
    "서브에이전트에게 독립적인 일을 맡기고 그 최종 보고 글을 받는다. preset: explorer = 읽기 · 찾기 · 웹 조사만(가벼운 모델, 빠름), "
    "worker = 파일 고치기까지, reviewer = 읽어서 검증하고 판정만(명령 실행은 누구도 할 수 없다). "
    "서브에이전트는 이 대화를 보지 못하니 prompt 에 목표 · 범위 · 필요한 맥락 · 돌려받을 결과 모양을 모두 적는다. "
    "서로 독립적인 일은 한 번에 여러 task 로 부르면 동시에 돈다.")}
# 6차 D · M(2026-12-27): 되묻기(ask_user) · 할 일 목록(todo_write). 실행은 루프가 맡는다(agentic_runner) / ask and to-dos, run by the loop
ASK_USER_SPEC = agentic_ask.ASK_USER_SPEC
TODO_WRITE_SPEC = agentic_ask.TODO_WRITE_SPEC
# 6차 G(2026-12-27): 에이전트 시험(맨 위 루프만, 플랜 모드 · 프리셋 · 에이전트 대화에는 없다, 실행은 루프가 agentic_agent_test 로)
# Phase 6 G: the agent test (top-level loop only; never in plan mode, presets or agent chats; the loop runs it via agentic_agent_test)
AGENT_TEST_SPEC = agentic_agent_test.AGENT_TEST_SPEC
AGENT_TEST_ONLY_TOP = "agent_test 는 맨 위 대화에서만 쓸 수 있습니다(서브에이전트 · 에이전트 대화에서는 쓸 수 없습니다)"
# 재검토 fix3 M9: 시험 결과 파일 · 시험 결과 폴더는 agent_test 만 쓴다(write_file 로 test-result.json 을 고쳐 실패를 가리던 길)
# Re-review fix3 M9: only agent_test writes the test result file and folder (write_file could forge test-result.json to hide failures)
TEST_RECORD_REFUSAL = ("시험 결과(.ai365/test-result.json · .ai365/test-output/)는 agent_test 만 씁니다. 결과를 바꾸려면 지시문 · 시험을 고친 뒤 "
                       "agent_test 를 다시 부르세요")


def test_record_target(session: dict, path) -> bool:
    """세션 폴더의 시험 결과 파일 · 폴더(.ai365/test-result.json · .ai365/test-output/ 아래)를 가리키는가(대소문자 · 끝의 점 · 공백 · ':' 스트림
    무시). 에이전트 대화는 따로(agents_chat.rule_target 이 .ai365 를 통째로 막는다) / does the path point at the session folder's test
    result file or folder (case, trailing dots and spaces and ':' streams ignored)? Agent chats have their own rule (rule_target)"""
    if not isinstance(session, dict) or agentic_browser.is_agent(session):
        return False
    raw = str(path if path is not None else "").strip()
    if not raw:
        return False
    try:
        if agentic_browser.is_browser(session):
            rel = agentic_browser.BrowserExecutor(session.get("folder") or "", session_id=str(session.get("id") or "")).resolve(raw)
        else:
            folder = os.path.realpath(str(session.get("folder") or ""))
            full = agentic_exec.real_target(folder, raw)
            if not agentic_exec.inside(full, [folder]):
                return False
            rel = os.path.relpath(full, folder).replace("\\", "/")
    except (ExecError, ValueError, OSError):
        return False
    parts = [p.split(":", 1)[0].rstrip(" .").lower() for p in str(rel).split("/") if p not in ("", ".")]
    return len(parts) >= 2 and parts[0] == ".ai365" and (parts[1] == "test-output" or (parts[1] == "test-result.json" and len(parts) == 2))
# 기본 선언 목록(폴더 · 전역 스킬 · 연결 도구가 없는 세션의 맨 위 루프): 1차 10개 + skill(6차 G: 내장 스킬 agent-builder 가 늘 있다) + task +
# ask_user · todo_write(6차) + agent_test(6차 G) / the default declaration list (skill is always there through the built-in agent-builder)
TOOL_SPECS = [*_BASE_SPECS, SKILL_SPEC, TASK_SPEC, ASK_USER_SPEC, TODO_WRITE_SPEC, AGENT_TEST_SPEC]
ALL_SPECS = [*_BASE_SPECS, SKILL_SPEC, MCP_SPEC, TASK_SPEC, ASK_USER_SPEC, TODO_WRITE_SPEC,
             AGENT_TEST_SPEC]   # specs_for 가 이 순서로 고른다 / this order
TOOL_NAMES = tuple(s["name"] for s in ALL_SPECS)              # 전체 이름(IMITATION 정규식 · classify) / every name
PRESET_TOOLS = {"explorer": _EXPLORER,
                "worker": tuple(n for n in TOOL_NAMES if n not in ("task", AGENT_TEST) and n not in TOP_ONLY_TOOLS),
                "reviewer": (*_EXPLORER, "bash")}


# ────────────────────────────────────────────────────────
# 작은 도우미 / small helpers
# ────────────────────────────────────────────────────────

def _int(v, lo: int, hi: int, default: int) -> int:
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(v)


def _short(s, n: int) -> str:
    t = re.sub(r"\s+", " ", str(s if s is not None else "")).strip()
    return t if len(t) <= n else t[:n - 1] + "…"


def clip(s, n: int) -> str:
    """n 자를 넘으면 자르고 생략한 글자 수를 적는다 / cut at n chars and note how much was left out"""
    s = str(s if s is not None else "")
    return s if len(s) <= n else s[:n] + f"\n…({len(s) - n:,}자 생략)"


def _size(n: int) -> str:
    if n < 1024:
        return f"{n}B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f}KB"
    return f"{n / 1024 / 1024:.1f}MB"


def _secs(ms: int) -> str:
    return f"{(ms or 0) / 1000:.1f}초"


def _req(a: dict, key: str) -> str:
    v = a.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        raise ExecError(f"{key} 인자가 필요합니다")
    return v if isinstance(v, str) else str(v)


def _tokens(command) -> list[str]:
    """명령의 낱말들(맨 앞 낱말이 따옴표로 묶였으면 따옴표를 벗긴다) / command words, the leading quoted word unquoted"""
    s = str(command or "").strip()
    if not s:
        return []
    if s[0] in "\"'":
        j = s.find(s[0], 1)
        if j > 0:
            return [s[1:j], *s[j + 1:].split()]
    return s.split()


def _fold(s: str) -> str:
    return s.lower() if os.name == "nt" else s


# ────────────────────────────────────────────────────────
# 권한 판정 / permission classification
# ────────────────────────────────────────────────────────

def allowed_roots(session: dict, settings: dict) -> list[str]:
    """허용 폴더 = 세션 폴더 + 추가 폴더 + 설정의 허용 폴더. 내 컴퓨터 폴더 세션은 [](서버 경로를 하나도 열지 않는다)
    Session folder + extra folders + configured allowed folders; [] for a browser-folder session (no server path opens)"""
    if agentic_browser.is_browser(session):
        return []
    return [session["folder"], *(session.get("extra_folders") or []), *(settings.get("allowed_folders") or [])]


def make_executor(session: dict, settings: dict) -> agentic_exec.Executor:
    """세션 · 설정으로 실행기를 만든다(시간 제한 · 출력 상한 · background 상한 = 예산). 내 컴퓨터 폴더 세션은 BrowserExecutor.
    Build the session's executor (time limit, output cap and background cap from the budgets); BrowserExecutor for a
    browser-folder session."""
    if agentic_browser.is_agent(session):   # 에이전트 대화: 중단이 코드 실행 방도 끊는다(2026-12-26) / a stop also ends sandbox runs
        from app import agents_chat   # 지연 임포트 / lazy import
        return agents_chat.AgentExecutor(session["folder"], session_id=session["id"])
    if agentic_browser.is_browser(session):
        return agentic_browser.BrowserExecutor(session["folder"], session_id=session["id"])
    b = settings.get("budgets") or {}
    return agentic_exec.LocalExecutor(session["folder"], allowed_roots(session, settings), session_id=session["id"],
                                      bash_timeout=int(b.get("bash_timeout_sec") or 120),
                                      max_output=int(b.get("max_output_chars") or 20000),
                                      bg_max_sec=int(b.get("max_minutes") or 120) * 60)


# ── 안전 명령 판정(적대 검토 H1, 2026-10-19): Auto 에서 bash 는 "차단 아니면 허용" 이 아니라 "안전 목록 아니면 승인" ──
# ── Safe-command check (adversarial review H1): in Auto, bash is "approve unless on the safe list", not "allow unless denied" ──
# 4차(2026-12-22, 계약 H1): 코드를 실행하는 명령은 안전 목록에서 뺐다. python · py · node 의 스크립트 · 테스트 실행(python -m
# unittest|pytest · node --test), npm test · run · start · exec, npx 는 모두 auto_cmd 승인을 받는다(에이전트가 직접 쓴 파일을 승인 없이
# 돌리던 길). '이 세션에서 항상 허용' 규칙(프로그램 단위, rule_for)이 있으면 묻지 않는다.
# Phase 4 (2026-12-22, contract H1): commands that run code left the safe list. Script and test runs of python, py and node
# (python -m unittest|pytest, node --test), npm test, run, start and exec, and npx all ask for an auto_cmd approval (the path that
# ran files the agent had just written without approval). A session's always-allow rule (per program, rule_for) skips it.
SAFE_COMMANDS = frozenset({"dir", "ls", "tree", "pwd", "cd", "where", "which", "echo", "type", "cat", "head", "tail", "more",
                           "find", "findstr", "grep", "wc", "sort", "mkdir", "md", "git", "npm", "pip"})
# 6차(2026-12-27): bash(Git Bash) 의 안전 목록. tree · more 는 Git Bash 에서 풀리지 않고(.com 은 찾지 않는다, 실측) md 는 없다.
# dir · find · sort 는 GNU 판(/usr/bin), where · findstr 는 Windows 판, type · echo · cd · pwd 는 bash 내장이다(실측)
# Phase 6 (2026-12-27): the bash (Git Bash) safe list. tree and more do not resolve in Git Bash (.com is never searched,
# measured) and md does not exist; dir, find and sort are the GNU versions (/usr/bin), where and findstr the Windows ones, and
# type, echo, cd and pwd are bash builtins (measured)
SAFE_COMMANDS_BASH = frozenset({"ls", "dir", "pwd", "cd", "echo", "type", "which", "where", "cat", "head", "tail", "wc", "sort",
                                "find", "grep", "findstr", "mkdir", "git", "npm", "pip"})
GIT_SAFE = frozenset({"status", "log", "diff", "show", "branch", "rev-parse", "remote", "ls-files", "blame", "describe", "stash"})
GIT_BRANCH_READ = frozenset({"-a", "-r", "-v", "-vv", "-l", "--all", "--remotes", "--list", "--show-current", "--verbose",
                             "--color", "--no-color"})                       # 읽기만 하는 branch 플래그 / read-only branch flags
# git 의 위험한 긴 옵션: 파일 쓰기(--output) · 폴더 밖 읽기(--contents · --no-index · *-file) · 외부 프로그램(--ext-diff · --textconv ·
# --exec · *-pack · --open-files-in-pager) · 저장소 바꾸기(--git-dir · --work-tree · --config*). parse-options 를 쓰는 하위 명령은 줄임
# (--cont=, --no-in)도 받아서(실측) 앞부분이 같기만 해도 막는다
# Dangerous git long options: writing files, reading outside the folder, running programs, switching repositories; sub-commands
# on parse-options accept abbreviations (measured), so any prefix is refused
# 6차 재검토(2026-12-27 실측): 안쪽 저장소를 들여다보는 옵션(--submodule=diff · --recurse-submodules · describe --dirty · --broken)은
# 설정(diff.ignoreSubmodules)으로 막히지 않아 그 저장소의 필터 · diff.external 이 돌았다 → 뺀다. --ignore-submodules 는 all · dirty 만
# Phase 6 re-review (measured): options that look inside nested repositories (--submodule=diff, --recurse-submodules, describe
# --dirty and --broken) are not stopped by config (diff.ignoreSubmodules) and ran the nested filter or diff.external, so they are
# refused; --ignore-submodules only as all or dirty
GIT_DANGER_LONG = ("output", "output-directory", "ext-diff", "textconv", "contents", "no-index", "exec", "exec-path",
                   "upload-pack", "receive-pack", "open-files-in-pager", "git-dir", "work-tree", "config", "config-env",
                   "paginate", "ignore-revs-file", "exclude-from", "exclude-per-directory", "orderfile", "rotate-to",
                   "skip-to", "attr-source", "submodule", "recurse-submodules", "dirty", "broken")
NPM_SAFE = frozenset({"ls", "list", "view", "outdated", "-v", "--version"})   # 4차: test · run 은 승인 / phase 4: test and run ask
PIP_SAFE = frozenset({"list", "show", "freeze", "check", "--version"})
FIND_ACTIONS = frozenset({"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls",
                          "-files0-from"})
# GNU sort · wc 의 위험한 긴 옵션(줄임 포함): 파일 쓰기 · 프로그램 실행 · 파일 목록으로 폴더 밖 읽기
# Dangerous GNU sort and wc long options (abbreviations included): writing, running a program, reading outside via a file list
SORT_DANGER_LONG = ("output", "compress-program", "files0-from", "random-source", "temporary-directory")
WC_DANGER_LONG = ("files0-from",)
# 셸 연산자 · 변수: > >> < | & && || ; ` ^ 줄바꿈 $( $변수 %변수% / shell operators and variables
_SHELL_OPS = re.compile(r"[<>|&;`^\r\n$]|%[^%\s]*%")
# bash: 따옴표 밖에 있으면 안전하지 않은 글자(연산자 · 치환 · 묶음 · 글로브 · 주석). ~ 는 낱말 맨 앞 · = · : 뒤만(홈 펼치기, bash_words)
# unsafe outside quotes in bash (operators, substitution, grouping, globs, comments); ~ only at a word start or after = and :
_BASH_META = frozenset("|&;<>(){}*?[]#")
_BASH_ANYWHERE = frozenset("$`\\")      # 어디에 있든(따옴표 안이어도) / unsafe anywhere, quoted or not
_FIRST_WORD = re.compile(r"^[a-z0-9][a-z0-9._+-]*$")
SAFE_MAX_CHARS = 2000                    # 이보다 긴 명령은 자동 허용하지 않는다 / longer commands never run unasked
# 지금 명령의 하위 명령까지 규칙에 담는 프로그램(git commit 을 허용해도 git push 는 다시 묻게) / programs whose rule keeps the subcommand
# node · python · python3 · py 는 뺐다(2026-10-19 사용자 요청): 규칙 = 프로그램만이라 python 하나가 python --version · python -c … ·
# python -m … 를 덮는다(전에는 둘째 낱말까지라 '항상 허용'을 여러 번 눌러야 했다). 차단 명령(deny_cmd)은 규칙과 무관하게 늘 묻는다.
# node, python, python3 and py are out (user request, 2026-10-19): their rule is the program alone, so one python rule covers
# python --version, python -c … and python -m … (keeping the second word made people press 'always allow' again and again).
# Denied commands (deny_cmd) still always ask, whatever the rules.
_SUBCOMMAND_PROGS = frozenset({"git", "npm", "npx", "pnpm", "yarn", "pip", "pip3", "powershell", "pwsh", "cmd", "docker", "uv"})


def _prog(word: str) -> str:
    """첫 낱말 → 프로그램 이름(경로면 basename, 소문자, .exe 제거) / the program name of the first word"""
    name = re.split(r"[\\/]", str(word or "").strip("\"'"))[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def _abs_or_up(word: str) -> bool:
    """절대 경로([A-Za-z]: · \\ · / · ~ 로 시작)이거나 .. 이 들어 있는가 / absolute (drive, slash, backslash, ~) or containing .."""
    w = str(word or "").strip("\"'")
    return bool(re.match(r"^(?:[A-Za-z]:|[\\/~])", w)) or ".." in w


def _words(command: str) -> list[str] | None:
    """따옴표를 지킨 낱말 나누기(바깥 따옴표는 벗긴다). 따옴표가 짝이 안 맞으면 None / quote-aware split, None when unbalanced"""
    try:
        words = shlex.split(command, posix=False)
    except ValueError:
        return None
    return [w[1:-1] if len(w) >= 2 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]


def _long_hit(arg: str, names) -> bool:
    """GNU · git 긴 옵션의 줄임까지: '--outp=x' 의 이름(outp)이 names 중 하나의 앞부분이면 True(이름 한 글자부터)
    Long options with abbreviations: True when the option name ('outp' of '--outp=x') is a prefix of one of names"""
    a = str(arg or "").lower()
    if not a.startswith("--") or len(a) <= 2:
        return False
    name = a[2:].split("=", 1)[0]
    return bool(name) and any(n.startswith(name) for n in names)


def _abs_any(arg: str) -> bool:
    """인자나 그 값(= 뒤 · 짧은 옵션 글자 뒤)이 절대 경로(/ \\ ~ X:)이거나 드라이브 경로(X:\\ · X:/)가 들어 있는가
    Is the argument or its value (after '=' or a short option letter) absolute, or does it carry a drive path anywhere"""
    w = str(arg or "").strip("\"'")
    parts = [w]
    if "=" in w:
        parts.append(w.split("=", 1)[1])
    if w.startswith("-") and not w.startswith("--") and len(w) > 2:
        parts.append(w[2:])
    if re.search(r"[A-Za-z]:[\\/]", w):
        return True
    return any(re.match(r"^(?:[A-Za-z]:|[\\/~])", p) for p in parts if p)


def _up_component(arg: str) -> bool:
    """경로 조각 '..' 이 있는가('../x' · 'a/../b' · '..'). 'main..HEAD' 같은 git 범위는 아니다 / a '..' path component, not a git range"""
    return bool(re.search(r"(?:^|[\\/=])\.\.(?:[\\/]|$)", str(arg or "")))


def _git_safe(args: list[str]) -> bool:
    """git 읽기 하위 명령만(6차: 위험한 긴 옵션 · 그 줄임, -O, 절대 경로, '..' 경로 조각을 막는다, 두 셸 공통)
    git read-only sub-commands only (phase 6: dangerous long options and their abbreviations, -O, absolute paths and '..' path
    components are refused, in both shells)"""
    if not args or args[0].lower() not in GIT_SAFE:
        return False
    sub, raw = args[0].lower(), args[1:]
    rest = [a.lower() for a in raw]
    for a in raw:
        if _long_hit(a, GIT_DANGER_LONG):
            return False
        # --ignore-submodules(=all) · =dirty 만: none · untracked 는 안쪽 저장소의 git 을 돌린다(6차 재검토 실측)
        # only --ignore-submodules (=all) or =dirty: none and untracked run git inside nested repositories (measured)
        if _long_hit(a, ("ignore-submodules",)) and "=" in a and a.split("=", 1)[1].lower() not in ("all", "dirty"):
            return False
        if a.startswith("-O"):   # 순서 파일(-O<파일>)은 파일을 읽는다 / an order file is read from disk
            return False
        if sub == "blame" and (a.startswith("-S") or a.startswith("--rev")):
            return False
        if sub == "ls-files" and a.startswith("-X"):
            return False
        if _abs_any(a) or _up_component(a):
            return False
    if sub == "stash":
        return rest == ["list"]
    if sub == "branch":   # 목록 보기만(-d · -D · -m · 새 이름 = 쓰기) / listing only
        return all(a in GIT_BRANCH_READ for a in rest)
    if sub == "remote":   # 보기만(add · remove · set-url = 쓰기) / viewing only
        # 'remote show <이름>' 은 원격에 접속한다(주소를 이름 자리에 줄 수도 있다) → -n(접속 안 함)일 때만(6차 검토)
        # 'remote show <name>' contacts the remote (a URL works as the name too): only with -n, which stays offline
        return (not rest or rest in (["-v"], ["--verbose"]) or (len(rest) == 2 and rest[0] == "get-url")
                or (len(rest) == 3 and rest[0] == "show" and rest[1] == "-n"))
    return True


def _sort_writes(args: list[str]) -> bool:
    """sort 가 파일을 쓰거나 프로그램을 돌리거나 파일 목록으로 읽는가: -o · --output(줄임 포함) · -o 가 든 짧은 옵션 묶음(-ro · -oout.txt)
    Would sort write a file, run a program or read via a file list: -o, --output (abbreviated too), short clusters with o"""
    for a in args:
        al = a.lower()
        if _long_hit(al, SORT_DANGER_LONG):
            return True
        if al.startswith("-") and not al.startswith("--") and "o" in al[1:]:
            return True
        if al == "/o" or al.startswith("/o"):   # Windows sort.exe 의 /O 파일 / Windows sort.exe /O
            return True
    return False


_INVISIBLE_CATEGORIES = ("Cc", "Cf", "Zl", "Zp", "Co", "Cs", "Cn")


def _bad_chars(cmd: str) -> bool:
    """제어 문자(탭 제외) · 보이지 않는 글자(폭 없는 공백 · 방향 바꾸기) · 보통 공백이 아닌 공백이 있는가(셸과 판정이 낱말을 다르게 나눌 수 있다)
    Control characters (tab aside), invisible characters (zero-width, bidi) or non-ASCII spaces: the shell and this check could
    split words differently"""
    for ch in cmd:
        if ch in (" ", "\t"):
            continue
        cat = unicodedata.category(ch)
        if cat in _INVISIBLE_CATEGORIES or cat == "Zs" or ch == "\x7f":
            return True
    return False


def bash_words(command: str) -> list[tuple[str, bool]] | None:
    """판정용 bash 낱말 나누기 → [(따옴표를 벗긴 낱말, 따옴표를 썼나)]. 판정할 수 없으면 None(따옴표 짝 · 따옴표 밖 연산자 · 글로브 ·
    $ ` \\ · 줄바꿈). 공백 · 탭으로만 나눈다(bash 와 같다). 큰따옴표 안도 $ ` \\ 이 없으니 글자 그대로다.
    bash word split for the checks → [(unquoted word, quoted?)]; None when it cannot be judged (unbalanced quotes, an operator or
    glob outside quotes, $ ` \\, newlines). Splits on spaces and tabs only, as bash does; double quotes hold no $ ` \\ here, so
    they are literal too."""
    s = str(command or "")
    if any(c in s for c in _BASH_ANYWHERE) or "\n" in s or "\r" in s:
        return None
    words: list[tuple[str, bool]] = []
    cur: list[str] = []
    quoted = in_word = False
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in " \t":
            if in_word:
                words.append(("".join(cur), quoted))
                cur, quoted, in_word = [], False, False
            i += 1
            continue
        if c in "'\"":
            j = s.find(c, i + 1)
            if j < 0:
                return None
            cur.append(s[i + 1:j])
            quoted = in_word = True
            i = j + 1
            continue
        if c in _BASH_META:
            return None
        if c == "~" and (not in_word or (cur and cur[-1] and cur[-1][-1:] in ("=", ":"))):
            return None   # 홈 펼치기(~ · ~user · x=~/a) / tilde expansion; 'HEAD~1' 처럼 낱말 가운데는 글자 그대로 / mid-word is literal
        cur.append(c)
        in_word = True
        i += 1
    if in_word:
        words.append(("".join(cur), quoted))
    return words


def _follows_links(prog: str, args: list[str]) -> bool:
    """폴더 안의 링크 · 정션을 따라가는 옵션인가(grep -R · --dereference-recursive, find -L · -follow · -H, ls · dir -L · --dereference).
    인자의 실제 위치(args_stay_inside)는 보지만 폴더 속 깊은 링크는 못 보므로 이 옵션은 승인으로 보낸다(6차)
    Does an option follow links or junctions inside a folder (grep -R, find -L/-follow/-H, ls/dir -L)? args_stay_inside checks
    the arguments themselves but not links deep inside a folder, so these ask (phase 6)"""
    for a in args:
        if prog == "grep" and ((a.startswith("-") and not a.startswith("--") and "R" in a[1:])
                               or _long_hit(a, ("dereference-recursive",))):
            return True
        if prog == "find" and a in ("-L", "-H", "-follow"):
            return True
        if prog in ("ls", "dir") and ((a.startswith("-") and not a.startswith("--") and "L" in a[1:])
                                      or _long_hit(a, ("dereference", "dereference-command-line"))):
            return True
    return False


def _safe_args(prog: str, args: list[str]) -> bool:
    """안전 목록 프로그램의 인자 조건(두 셸 공통) / the argument rules for safe-list programs, both shells"""
    if prog == "git":
        return _git_safe(args)
    if prog in ("npm", "pip"):
        sub = NPM_SAFE if prog == "npm" else PIP_SAFE
        return bool(args) and args[0].lower() in sub and not any(_abs_any(a) or ".." in a for a in args[1:])
    if prog == "find" and any(a.lower() in FIND_ACTIONS for a in args):   # POSIX find 의 지우기 · 실행 / POSIX find actions
        return False
    if _follows_links(prog, args):
        return False
    if prog == "sort" and _sort_writes(args):
        return False
    if prog == "wc" and any(_long_hit(a, WC_DANGER_LONG) for a in args):
        return False
    return not any(_abs_or_up(a) or _abs_any(a) for a in args)


def _cmd_safe(cmd: str) -> bool:
    """cmd 규칙(4차 그대로 + 6차 보강: , = 도 cmd 의 낱말 구분이라 값까지 경로 검사) / the cmd rules (phase 4 plus ',' and '=')"""
    if _SHELL_OPS.search(cmd):
        return False
    words = _words(cmd)
    if not words:
        return False
    # 첫 낱말에 경로(/ \ 나 X:)가 있으면 안전하지 않다: 'sub\git status' 처럼 에이전트가 심은 파일을 부를 수 있다(4차 H1 보강)
    # A first word carrying a path (/, \ or X:) is never safe: 'sub\git status' may call a file the agent planted (phase 4 H1)
    if re.search(r"[\\/]", words[0]) or re.match(r"^[A-Za-z]:", words[0]):
        return False
    prog, args = _prog(words[0]), words[1:]
    if prog not in SAFE_COMMANDS:
        return False
    if prog != "git" and any(_abs_or_up(p) for a in args for p in re.split(r"[,=]", a) if p):
        return False   # cmd 는 , 와 = 도 낱말을 나눈다('type ,C:\x') / cmd also splits words at ',' and '='
    return _safe_args(prog, args)


def _bash_safe(cmd: str) -> bool:
    """bash 규칙(6차 A): bash_words 로 판정할 수 있어야 하고, 첫 낱말은 따옴표 없는 소문자 이름, 안전 목록(SAFE_COMMANDS_BASH)
    The bash rules (phase 6 A): judgeable by bash_words, an unquoted lower-case first word on SAFE_COMMANDS_BASH"""
    words = bash_words(cmd)
    if not words:
        return False
    first, quoted = words[0]
    if quoted or not _FIRST_WORD.match(first) or first not in SAFE_COMMANDS_BASH:
        return False
    return _safe_args(first, [w for w, _q in words[1:]])


def is_safe_command(command, shell: str | None = None) -> bool:
    """Auto 에서 승인 없이 돌려도 되는 명령인가(순수 함수, shell = "bash" | "cmd", 없으면 지금 셸). 빈 명령 · 2,000자 넘는 명령 · 제어
    문자 · 보이지 않는 글자는 늘 불안전. cmd: 셸 연산자 · 변수가 있으면 불안전, 첫 낱말이 안전 목록이고 하위 조건(git · npm · pip 하위 명령,
    인자에 절대 경로 · .. 없음). bash(6차): 따옴표 밖 연산자 · 치환 · 글로브 · ~ · #, 어디든 $ ` \\, 따옴표 쓴 첫 낱말이면 불안전, 첫 낱말이
    bash 안전 목록. 4차(2026-12-22): 코드를 실행하는 명령(python · py · node · npx, npm test · run · start · exec)은 안전하지 않다.
    Whether Auto may run the command without an approval (pure; shell "bash" | "cmd", default the current one). Empty commands,
    commands over 2,000 characters, control and invisible characters are never safe. cmd: shell operators or variables make it
    unsafe; the first word must be on the safe list and meet its sub-conditions. bash (phase 6): operators, substitutions,
    globs, ~ and # outside quotes, $ ` \\ anywhere and a quoted first word are unsafe; the first word must be on the bash safe
    list. Phase 4 (2026-12-22): commands that run code are never safe."""
    fam = shell or agentic_exec.shell_info().family
    cmd = str(command or "").strip()
    if not cmd or len(cmd) > SAFE_MAX_CHARS or _bad_chars(cmd):
        return False
    return _cmd_safe(cmd) if fam == "cmd" else _bash_safe(cmd)


def _first_and_args(command: str, fam: str) -> tuple[str, list[str]] | None:
    if fam == "cmd":
        words = _words(str(command or "").strip()) or []
        return (words[0], words[1:]) if words else None
    words = bash_words(str(command or "").strip())
    return (words[0][0], [w for w, _q in words[1:]]) if words else None


def runs_from_safe_place(command, session: dict, settings: dict) -> bool:
    """안전 목록 명령이 실제로 돌릴 파일이 에이전트가 쓸 수 없는 곳에 있는가(4차 H1 보강, 6차 셸별). 셸 내장 명령(cmd = CMD_BUILTINS 를
    이름 그대로, bash = BASH_BUILTINS 를 대소문자까지 그대로)은 True. 그 밖은 명령 환경(command_env)의 PATH 로 찾아(Git Bash 면 bash 의
    찾기 규칙, 작업 폴더도 맨 앞에서 한 겹 더 본다) 허용 폴더(작업 · 추가 · 설정의 허용 폴더) 밖이면 True, 안이거나 찾지 못하면 False(→ 승인).
    Does the file a safe-list command would run sit where the agent cannot write (phase 4 H1 follow-up, per shell in phase 6)?
    Builtins (cmd: CMD_BUILTINS by bare name; bash: BASH_BUILTINS, case included) are True. Others are looked up on the command
    environment's PATH (bash's rules for Git Bash; the work folder is checked first as an extra layer): True outside the allowed
    folders, False inside them or when nothing is found (→ an approval)."""
    sh = agentic_exec.shell_info()
    parsed = _first_and_args(command, sh.family)
    if not parsed:
        return False
    first = parsed[0]
    if sh.family == "cmd":
        if first.lower() in agentic_exec.CMD_BUILTINS:
            return True
    elif first in agentic_exec.BASH_BUILTINS:
        return True
    found = agentic_exec.find_program(first, agentic_exec.command_env(sh), cwd=session.get("folder"), include_cwd=True,
                                      shell=sh)
    return bool(found) and not agentic_exec.inside(found, allowed_roots(session, settings))


def args_stay_inside(command, session: dict, settings: dict) -> bool:
    """안전 목록 명령(git 제외)의 경로 인자가 실제로 허용 폴더 안인가(6차 A): 작업 폴더 기준으로 이어 붙여 realpath(정션 · 링크를 푼 곳)를
    본다. 옵션은 '=' 뒤 값만. 없는 경로도 앞쪽 폴더를 풀어 본다('mkdir 정션/새폴더'). git 은 경로를 저장소 밖으로 따라가지 않아 뺀다.
    Do the path arguments of a safe-list command (git aside) really stay inside the allowed folders (phase 6 A)? Each one is
    joined to the work folder and its realpath (junctions and links resolved) is checked; options only by their value after
    '='; missing paths still resolve their leading folders ('mkdir junction/new'). git never follows paths out of the
    repository and is skipped."""
    sh = agentic_exec.shell_info()
    parsed = _first_and_args(command, sh.family)
    if not parsed:
        return False
    first, args = parsed
    if _prog(first) == "git":
        return True
    folder = session.get("folder") or ""
    roots = allowed_roots(session, settings)
    for a in args:
        val = a
        if a.startswith("-") or (sh.family == "cmd" and a.startswith("/")):
            if sh.family != "cmd" and not a.startswith("--") and len(a) > 2 and not _attached_inside(a, folder, roots):
                return False
            if "=" not in a:
                continue
            val = a.split("=", 1)[1]
        if not val or val in (".",):
            continue
        if not agentic_exec.inside(os.path.join(folder, val), roots):
            return False
    return True


# 6차 재검토(2026-12-27): 저장소 설정을 믿을 수 있는가는 agentic_git.repo_trust 한 곳에서 판정한다(허용 목록 · 안쪽 저장소 · .git
# 위치 · 색인 경로 · 명령 PATH · 읽기 범위, 서버가 스스로 부르는 git 도 같은 판정). 종전의 '프로그램 키 + 믿는 프로그램 이름' 금지 목록은
# 믿는 이름 뒤 셸 문법 · MSYS 꼴 경로 · 안쪽 저장소 · 부분 복제 · core.worktree 로 뚫렸다(독립 검토, 실제 git 2.53)
# Phase 6 re-review (2026-12-27): whether the repository config is trusted is decided in one place, agentic_git.repo_trust
# (allow list, nested repositories, the .git location, index paths, the command PATH, read scope; the server's own git calls
# share it). The old deny list (program keys plus trusted program names) fell to shell syntax after a trusted name, MSYS-style
# paths, nested repositories, partial clones and core.worktree (independent review, real git 2.53)


def is_auto_git(command, shell: str | None = None) -> bool:
    """승인 없이 돌 수 있는 안전 목록 git 명령인가(첫 낱말이 git 이고 is_safe_command) / a safe-list git command"""
    fam = shell or agentic_exec.shell_info().family
    parsed = _first_and_args(command, fam)
    return bool(parsed) and _prog(parsed[0]) == "git" and is_safe_command(command, fam)


def git_verdict(command, session: dict, settings: dict) -> str | None:
    """안전 목록 git 명령의 저장소 판정 → None(승인 없이 돌아도 된다) · "auto_cmd"(실제로 돌 git 을 확인할 수 없다: 못 찾음 · 허용 폴더
    안 · 배치 파일, 종전 그대로) · 글(저장소를 믿을 수 없다: 승인 카드에 실을 까닭, 이유 git_config). git 이 아닌 명령은 None. 실제로 돌
    git · 명령 환경(엄격한 쪽) · 세션의 허용 폴더로 agentic_git.repo_trust 를 부른다(캐시).
    The repository verdict for a safe-list git command → None (may run unasked), "auto_cmd" (the git that would run cannot be
    vetted: missing, inside the allowed folders or a batch file, as before) or a text (the repository is not trusted: the reason
    for the approval card, reason git_config). None for other programs. Calls agentic_git.repo_trust (cached) with the git that
    would run, the strict command environment and the session's allowed folders."""
    sh = agentic_exec.shell_info()
    parsed = _first_and_args(command, sh.family)
    if not parsed or _prog(parsed[0]) != "git":
        return None
    folder = session.get("folder") or ""
    roots = allowed_roots(session, settings)
    env = agentic_exec.command_env(sh, git_strict=True)
    git = agentic_exec.find_program(parsed[0], env, cwd=folder, include_cwd=True, shell=sh)
    if not git or agentic_exec.inside(git, roots):
        return "auto_cmd"
    # 배치 파일(.bat · .cmd)인 git 에는 묻지 않는다: cmd 가 인자를 다시 풀어 판정과 실행이 어긋날 수 있다 → 승인으로(종전 그대로)
    # A git that is a batch file is never asked: cmd re-parses arguments, so the check and the run could differ → an approval
    if os.name == "nt" and not git.lower().endswith(".exe"):
        return "auto_cmd"
    from app import agentic_git   # 지연 임포트 / lazy import
    t = agentic_git.repo_trust(folder, roots=roots, git=git, env=env)
    return None if t.auto_ok else (t.ask_note() or "이 저장소의 설정을 확인하지 못해 묻습니다")


def git_repo_note(command, session: dict, settings: dict) -> str:
    """첫 낱말이 git 인 명령(안전 목록이든 아니든, 따옴표 · 연산자가 뒤에 있어도 맨 앞 낱말만 본다)이 도는 저장소를 믿을 수 없으면 승인
    카드에 실을 까닭, 아니면 ""(git 이 아니거나 · 저장소가 아니거나 · 믿거나 · 판정할 git 이 없다). 판정은 실제로 돌 git(배치 파일이 아닌 것)
    · 엄격한 명령 환경 · 세션의 허용 폴더로(캐시).
    For a command whose first word is git (safe list or not; only the very first word counts, whatever quotes or operators
    follow): the approval card's reason when the repository it runs in is not trusted, else "" (not git, no repository, trusted,
    or no git to ask). Judged with the git that would run (not a batch file), the strict command environment and the session's
    allowed folders (cached)."""
    s = str(command or "").strip()
    if not s or _prog(s.split(None, 1)[0]) != "git":
        return ""
    sh = agentic_exec.shell_info()
    folder = session.get("folder") or ""
    env = agentic_exec.command_env(sh, git_strict=True)
    git = agentic_exec.find_program("git", env, cwd=folder, shell=sh)
    if not git or (os.name == "nt" and not git.lower().endswith(".exe")):
        return ""
    from app import agentic_git   # 지연 임포트 / lazy import
    t = agentic_git.repo_trust(folder, roots=allowed_roots(session, settings), git=git, env=env)
    return "" if t.auto_ok else (t.ask_note() or "이 저장소의 설정을 확인하지 못해 묻습니다")


def git_config_note(session: dict, args: dict, settings: dict) -> str:
    """이유 git_config 승인 카드의 까닭 글(판정은 캐시라 git 을 다시 부르지 않는다), 아니면 "" / the git_config card's reason, else ''"""
    note = git_repo_note((args or {}).get("command"), session, settings)
    if note:
        return note
    v = git_verdict((args or {}).get("command"), session, settings)
    return v if v not in (None, "auto_cmd") else ""


def _attached_inside(word: str, folder: str, roots) -> bool:
    """짧은 옵션 묶음에 붙은 값('-fsub/x' · '-rfsub/x' · '-Tdir')도 경로라면 허용 폴더 안이어야 한다: 어느 글자에서 값이 시작하는지 모르니
    뒤쪽 조각마다 본다(경로 구분자가 있거나 실제로 있는 이름일 때만, 정션 · 링크를 푼 곳으로)
    A value glued to a short-option cluster ('-fsub/x', '-rfsub/x', '-Tdir') must stay inside too: the value could start at any
    letter, so every tail is checked when it holds a separator or names an existing entry (junctions and links resolved)"""
    for k in range(2, len(word)):
        tail = word[k:]
        if not tail or tail == ".":
            continue
        if ("/" in tail or "\\" in tail or os.path.lexists(os.path.join(folder, tail))) and \
                not agentic_exec.inside(os.path.join(folder, tail), roots):
            return False
    return True


def is_super(owner) -> bool:
    """슈퍼 관리자인가(빈 신원이고 실효 권한이 None). 설정 GET 의 가림 · /hooks · hook 이벤트가 같은 함수를 쓴다(4차 H3)
    Is this the super admin (an empty identity whose effective permission is None)? Shared by the settings GET redaction, /hooks
    and hook events (phase 4 H3)."""
    if str(owner or "").strip():
        return False
    try:
        from app.resources_api import _eff   # 지연 임포트(순환 회피) / lazy import, no cycle
        return _eff("") is None
    except Exception:  # noqa: BLE001 (판단할 수 없으면 슈퍼가 아니다 / fail closed)
        logger.warning("Agentic 슈퍼 판정 실패", exc_info=True)
        return False


def rule_for(tool: str, args: dict) -> dict:
    """'항상 허용' 규칙: bash 는 명령 첫 낱말(git · npm · pip · docker 처럼 하위 명령을 받는 프로그램은 둘째 낱말까지,
    python · node 는 프로그램만), mcp_tool 은 커넥터 id, 그 밖은 도구 이름.
    The always-allow rule: bash by its first word (plus the second for programs with subcommands such as git, npm, pip and
    docker, so allowing `git commit` does not allow `git push`; python and node by the program alone), mcp_tool by
    connector id, other tools by name."""
    if tool == "bash":
        words = _tokens((args or {}).get("command"))
        if not words:
            return {"tool": "bash", "prefix": ""}
        prefix = words[0] if (len(words) < 2 or _prog(words[0]) not in _SUBCOMMAND_PROGS) else f"{words[0]} {words[1]}"
        return {"tool": "bash", "prefix": prefix}
    if tool == "mcp_tool":
        return {"tool": "mcp_tool", "connector": str((args or {}).get("connector_id") or "").strip()}
    return {"tool": tool}


# 규칙에 맞춰도 되는 넘겨주기(오류를 합치기 · 버리기) / redirections a rule may still cover (merging or discarding output)
_OK_REDIR_BASH = re.compile(r"(?<!\S)(?:[12]?>&[12]|&>\s*/dev/null|[12]?>\s*/dev/null|<\s*/dev/null)(?!\S)")
_OK_REDIR_CMD = re.compile(r"(?<!\S)(?:[12]?>&[12]|[12]?>\s*nul)(?!\S)", re.IGNORECASE)
_HEREDOC = re.compile(r"<<(-?)\s*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\(\w+)|(\w+))")


def _drop_single_quoted(s: str) -> str:
    """bash 에서 작은따옴표 안(글자 그대로)을 지운 꼴(큰따옴표 안은 $( ) · `` 가 살아 있어 그대로 둔다) / single-quoted text removed"""
    out, q = [], ""
    for c in s:
        if q == "'":
            if c == "'":
                q = ""
            continue
        if q == '"':
            if c == '"':
                q = ""
            out.append(c)
            continue
        if c in "'\"":
            q = c
            if c == '"':
                out.append(c)
            continue
        out.append(c)
    return "".join(out)


def _scan_unquoted(s: str, bad: str, quotes: str) -> bool:
    """따옴표 밖에 bad 글자가 있는가(quotes = 묶는 따옴표들) / is any char of bad outside quotes"""
    q = ""
    for c in s:
        if q:
            if c == q:
                q = ""
            continue
        if c in quotes:
            q = c
            continue
        if c in bad:
            return True
    return bool(q)   # 짝이 안 맞는 따옴표도 거절 / an unbalanced quote counts as unsafe


def simple_for_rule(command, shell: str | None = None) -> bool:
    """'항상 허용' 규칙이 덮어도 되는 '명령 하나'인가(6차 A): 명령 잇기(; && || | &) · 줄바꿈 · 넘겨주기(> <) · 묶음(( ) { }) · 치환($( ) `` <( )
    >( ))이 없어야 한다. 2>&1 · /dev/null(cmd 는 nul) 넘겨주기와, bash 의 따옴표 붙은 heredoc(<<'EOF', 본문은 글자 그대로) 하나는 된다
    (따옴표 없는 heredoc 은 본문에 $ ` \\ 이 없을 때만). 허용한 프로그램 뒤에 다른 명령을 붙여 규칙을 넘는 길을 막는다.
    Is this one command an always-allow rule may cover (phase 6 A)? No chaining (; && || | &), newlines, redirections (> <),
    grouping or substitution. 2>&1 and /dev/null (nul for cmd) redirections are fine, and so is one bash heredoc with a quoted
    delimiter (its body is literal; an unquoted one only without $ ` \\). This closes the way past a rule by appending another
    command to an allowed program."""
    fam = shell or agentic_exec.shell_info().family
    s = str(command or "").strip()
    if not s or _bad_chars(s.replace("\n", " ").replace("\r", " ")):
        return False
    if fam == "cmd":
        if "\n" in s or "\r" in s:
            return False
        s = _OK_REDIR_CMD.sub(" ", s)
        return not _scan_unquoted(s, "&|<>^", '"')
    first, _, rest = s.partition("\n")
    m = _HEREDOC.search(first)
    if m and "<<<" not in first:
        delim = m.group(2) or m.group(3) or m.group(4) or m.group(5)
        literal = m.group(5) is None
        lines = rest.split("\n")
        end = None
        for k, ln in enumerate(lines):
            if (ln.lstrip("\t") if m.group(1) else ln).rstrip("\r") == delim:
                end = k
                break
        if end is None or any(x.strip() for x in lines[end + 1:]):
            return False
        body = "\n".join(lines[:end])
        if not literal and any(c in body for c in "$`\\"):
            return False
        first = first[:m.start()] + first[m.end():]
        if _HEREDOC.search(first):
            return False
    elif "\n" in s or "\r" in s:
        return False
    first = _OK_REDIR_BASH.sub(" ", first)
    live = _drop_single_quoted(first)   # 작은따옴표 안은 글자 그대로 / single quotes are literal
    if "`" in live or re.search(r"[$<>]\(", live):
        return False
    return not _scan_unquoted(first, ";&|<>(){}", "'\"")


def rule_matches(rules, tool: str, args: dict) -> bool:
    """세션 규칙에 맞는가. bash 규칙은 명령이 prefix(낱말 단위)로 시작해야 맞고, prefix 가 빈 bash 규칙은 아무것도 허용하지 않는다.
    6차(2026-12-27): 명령을 잇거나 치환 · 넘겨주기가 있으면(simple_for_rule) bash 규칙은 맞지 않는다.
    mcp_tool 규칙은 같은 커넥터 id 만(빈 id 는 아무것도 허용하지 않는다).
    Do the session rules cover this call? A bash rule needs the command to start with its prefix, word by word; a bash rule
    with an empty prefix allows nothing. Phase 6 (2026-12-27): bash rules never match chained, substituted or redirected
    commands (simple_for_rule). An mcp_tool rule covers its own connector id only."""
    if tool == "bash" and not simple_for_rule((args or {}).get("command")):
        return False
    words = " ".join(_tokens((args or {}).get("command"))) if tool == "bash" else ""
    conn = str((args or {}).get("connector_id") or "").strip() if tool == "mcp_tool" else ""
    for r in rules or []:
        if not isinstance(r, dict) or r.get("tool") != tool:
            continue
        if tool == "mcp_tool":
            if conn and str(r.get("connector") or "") == conn:
                return True
            continue
        if tool != "bash":
            return True
        prefix = " ".join(_tokens(r.get("prefix")))
        if not prefix:
            continue
        w, p = _fold(words), _fold(prefix)
        if w == p or w.startswith(p + " "):
            return True
    return False


def allowed_connector_ids(owner) -> set[str] | None:
    """권한 축 p_conn(워크플로우와 같은 access.allowed_connectors): 소유자가 쓸 수 있는 커넥터 id 집합. 슈퍼('') = None(전체).
    숫자가 아닌 신원 · 조회 실패는 빈 집합(닫힌 쪽, 적대 검토 M2).
    The p_conn axis (access.allowed_connectors, as workflows use it): connector ids the owner may use; super ('') = None
    (all); a non-numeric identity or a lookup failure gives the empty set (fails closed, adversarial review M2)."""
    o = str(owner or "").strip()
    if not o:
        return None
    if not o.isdigit():
        return set()
    try:
        from app import access   # 지연 임포트 / lazy import
        allowed = access.allowed_connectors(o)
    except Exception:  # noqa: BLE001
        logger.warning("Agentic 연결 도구 권한을 읽지 못함 owner=%s", o, exc_info=True)
        return set()
    return set() if allowed is None else {str(x) for x in allowed}


def mcp_kind(connector_id) -> str:
    """MCP 도구 커넥터의 종류 read | action | ''(없음). agentic_mcp 를 지연 임포트한다 / the connector kind, lazily imported"""
    try:
        from app import agentic_mcp
        return str(agentic_mcp.kind_of(str(connector_id or "").strip()) or "")
    except Exception:  # noqa: BLE001 (모듈이 없거나 DB 오류면 모른다 / unknown when the module or DB fails)
        logger.warning("MCP 도구 종류를 읽지 못함 connector=%s", connector_id, exc_info=True)
        return ""


def classify(session: dict, tool: str, args: dict, settings: dict) -> str | None:
    """승인이 필요하면 이유, 아니면 None. 플랜 모드의 쓰기 도구(write_file · edit_file · bash · 실행형 mcp_tool)는 plan_mode
    (runner 가 묻지 않고 거절한다). 경로 도구가 허용 폴더 밖이면 outside. bash 는 차단 명령이면 deny_cmd(규칙도 못 넘는다) →
    세션 규칙에 맞으면 None → 묻기 모드면 ask_mode → Auto 는 안전 명령이면 None, 아니면 auto_cmd. 묻기 모드의 write_file ·
    edit_file · fetch_page 는 규칙이 없으면 ask_mode. mcp_tool 은 세션에 켠 커넥터만 다루고(아니면 None, 실행이 거절한다)
    묻기 모드면 ask_mode, Auto 의 실행형(action)은 mcp_action(커넥터 규칙이 있으면 None). task · skill 은 묻지 않는다.
    내 컴퓨터 폴더 세션(2026-10-20)은 outside 를 보지 않고(폴더 밖은 브라우저가 거절한다) bash · task_output 은 None(실행기가
    거절한다, 승인 카드를 띄우지 않는다). 플랜 모드 · 묻기 모드 · 규칙은 그대로다.
    The reason an approval is needed, else None. In plan mode the write tools (write_file, edit_file, bash, action MCP
    tools) give plan_mode, which the runner refuses without asking. Path tools outside the allowed folders → outside.
    bash: a denied command → deny_cmd (no rule passes it), a matching session rule → None, ask mode → ask_mode, Auto →
    None for a safe command else auto_cmd. In ask mode write_file, edit_file and fetch_page ask (ask_mode) unless a rule
    covers them. mcp_tool handles the session's own connectors only (others → None, the run refuses them): ask mode →
    ask_mode, an action tool in Auto → mcp_action (None under a connector rule). task and skill never ask. A
    browser-folder session (2026-10-20) skips outside (the browser refuses paths leaving the folder) and gives None for
    bash and task_output (the executor refuses them, no approval card); plan mode, ask mode and rules stay."""
    a = args if isinstance(args, dict) else {}
    if agentic_browser.is_agent(session):   # 에이전트 대화(2026-12-26): 쓰기 = overwrite, 실행형 MCP = mcp_action / agent chats
        from app import agents_chat   # 지연 임포트 / lazy import
        return agents_chat.classify(session, tool, a)
    plan = session.get("perm_mode") == "plan"
    browser = agentic_browser.is_browser(session)
    if tool == "mcp_tool":
        cid = str(a.get("connector_id") or "").strip()
        if not cid or cid not in (session.get("connectors") or []):
            return None
        kind = mcp_kind(cid)
        if plan and kind != "read":
            return "plan_mode"
        if rule_matches(session.get("rules"), tool, a):
            return None
        if session.get("perm_mode") == "ask":
            return "ask_mode"
        return "mcp_action" if kind != "read" else None
    if plan and tool in WRITE_TOOLS:
        return "plan_mode"
    if browser and tool in BROWSER_NO_TOOLS:
        return None   # 실행기가 거절한다(묻지 않는다) / the executor refuses it, never asked
    if tool in ("write_file", "edit_file", "save_pdf") and test_record_target(
            session, save_pdf_target(a) if tool == "save_pdf" else a.get("path")):
        return None   # 재검토 fix3 M9: 시험 결과는 묻지 않고 실행이 거절한다 / test records are refused at run time, never asked
    # 문서 형식 쓰기 · 편집은 묻지 않고 실행이 거절한다(6차 B) / document-format writes and edits are refused at run time, never asked
    if tool in ("write_file", "edit_file") and agentic_docs.write_refusal(a.get("path")):
        return None
    if tool in PATH_TOOLS and not browser:
        try:
            target = agentic_exec.real_target(session["folder"], a.get("path"))
        except ExecError:
            target = None   # 잘못된 경로는 실행이 실패 메시지를 낸다 / a bad path fails at run time with a message
        # 저장소 내부(.git) 쓰기는 묻지 않고 실행기가 거절한다(적대 검토 H1) / .git writes are refused by the executor, never asked
        if target is not None and tool in ("write_file", "edit_file") and agentic_exec.in_git_dir(target):
            return None
        if target is not None and not agentic_exec.inside(target, allowed_roots(session, settings)):
            return "outside"
    if tool == "save_pdf" and not browser:
        # 읽는 원본과 쓰는 PDF 둘 다 허용 폴더 안이어야 한다(.git 안 쓰기는 실행이 거절) / both the source and the PDF stay inside
        roots = allowed_roots(session, settings)
        try:
            src = agentic_exec.real_target(session["folder"], a.get("source"))
            dst = agentic_exec.real_target(session["folder"], save_pdf_target(a))
        except ExecError:
            src = dst = None
        if dst is not None and agentic_exec.in_git_dir(dst):
            return None
        if (src is not None and not agentic_exec.inside(src, roots)) or (dst is not None and not agentic_exec.inside(dst, roots)):
            return "outside"
    ask = session.get("perm_mode") == "ask"
    rules = session.get("rules")
    if tool == "bash":
        cmd = str(a.get("command") or "")
        if agentic_exec.matches_deny(cmd, settings.get("deny_commands") or []):
            return "deny_cmd"
        # 6차 재검토: git 으로 시작하는 명령은 저장소를 믿을 수 없으면 '항상 허용' 규칙 · 묻기 모드보다 먼저 그 까닭으로 묻는다('git status |
        # head' 카드에서 준 규칙이 적대적 저장소의 'git status' 를 묻지 않고 돌리던 길, 스스로 공격해 찾음)
        # Phase 6 re-review: a command starting with git asks with its reason when the repository is not trusted, before any
        # always-allow rule or ask mode (a rule granted on a 'git status | head' card ran 'git status' unasked in a hostile
        # repository; found in the self-attack)
        if git_repo_note(cmd, session, settings):
            return "git_config"
        if rule_matches(rules, tool, a):
            return None
        if ask:
            return "ask_mode"
        # 안전 목록 + 실제로 돌 파일이 에이전트가 쓸 수 없는 곳(4차 H1 보강) + 경로 인자가 실제로 허용 폴더 안(6차) + git 이면 저장소를
        # 믿을 수 있을 때만(6차 재검토: agentic_git.repo_trust 의 허용 목록 판정, 못 믿으면 따로 git_config, 까닭은 git_config_note)
        # safe list, a program the agent cannot have planted (phase 4 H1), path arguments really inside (phase 6) and, for git, a
        # trusted repository (phase 6 re-review: the allow-list verdict of agentic_git.repo_trust; otherwise its own reason
        # git_config, explained by git_config_note)
        safe = (is_safe_command(cmd) and runs_from_safe_place(cmd, session, settings)
                and args_stay_inside(cmd, session, settings))
        if not safe:
            return "auto_cmd"
        verdict = git_verdict(cmd, session, settings)
        if verdict is None:
            return None
        return "auto_cmd" if verdict == "auto_cmd" else "git_config"
    if ask and tool in ASK_TOOLS and not rule_matches(rules, tool, a):
        return "ask_mode"
    return None


# ────────────────────────────────────────────────────────
# 선언 목록 고르기(2차) / picking the declaration list (phase 2)
# ────────────────────────────────────────────────────────

def has_skills(session: dict, settings: dict, builtin: bool = True) -> bool:
    """전역(설정) 또는 폴더(.ai365/skills)에 스킬이 하나라도 있는가(내 컴퓨터 폴더 세션은 전역만). builtin(6차 G) = 서버의 내장 스킬
    (agent-builder)도 센다(맨 위 루프는 늘 참, 서브에이전트 프리셋은 종전대로 폴더 · 전역만)
    Is there at least one global or folder skill (global ones only for a browser-folder session); builtin (phase 6 G) counts the
    server's built-in skills too (always true for the top-level loop; subagent presets keep counting folder and global ones only)"""
    if settings.get("skills"):
        return True
    if builtin:
        try:
            from app import agentic_commands
            if agentic_commands.BUILTIN_SKILLS:
                return True
        except Exception:  # noqa: BLE001 (모듈이 없으면 없는 셈 / none when the module is missing)
            pass
    folder = agentic_browser.server_folder(session)
    if not folder:
        return False
    try:
        from app import agentic_commands
        return bool(agentic_commands.load_folder_skills(folder))
    except Exception:  # noqa: BLE001 (모듈이 없거나 폴더를 못 읽으면 없는 셈 / none when the module or folder fails)
        return False


def specs_for(session: dict, settings: dict, preset: str | None = None, *, skills: bool | None = None) -> list[dict]:
    """이번 라운드에 선언할 도구: 1차 10개 + skill(스킬이 있을 때) + mcp_tool(세션 connectors 가 있을 때) + task(맨 위 루프만).
    preset(서브에이전트)이면 그 프리셋의 도구만(task 없음), 플랜 모드면 읽기 도구(PLAN_TOOLS)만. 순서는 ALL_SPECS 그대로라
    스킬 · 연결 도구가 없는 맨 위 루프는 TOOL_SPECS 와 같다. skills 를 주면 스킬 확인을 건너뛴다. 내 컴퓨터 폴더 세션은 bash ·
    task_output 을 빼고, task 는 명령 실행이 없는 설명(TASK_SPEC_BROWSER)으로 선언한다(프리셋 · 플랜 규칙은 그대로).
    The tools to declare this round: the ten phase-1 tools, skill (when skills exist), mcp_tool (when the session has
    connectors) and task (top-level loop only). A preset (subagent) keeps that preset's tools (never task); plan mode keeps
    the read tools only. The ALL_SPECS order is kept, so a top-level loop without skills or connectors equals TOOL_SPECS.
    A browser-folder session leaves out bash and task_output and declares task with the command-free description
    (TASK_SPEC_BROWSER); preset and plan rules stay.
    6차 G: 맨 위 루프는 내장 스킬(agent-builder) 덕에 skill 이 늘 있고 agent_test 가 끝에 붙는다(플랜 모드 · 프리셋은 없다).
    Phase 6 G: the top-level loop always has skill (the built-in agent-builder) and agent_test at the end (not in plan mode or presets)."""
    if agentic_browser.is_agent(session):   # 에이전트 대화(2026-12-26, 계약 D1) / agent chats (contract D1)
        from app import agents_chat   # 지연 임포트 / lazy import
        return agents_chat.specs(session, settings)
    with_skills = has_skills(session, settings, builtin=not preset) if skills is None else bool(skills)
    with_mcp = bool(session.get("connectors"))
    plan = session.get("perm_mode") == "plan"
    browser = agentic_browser.is_browser(session)
    allowed = PRESET_TOOLS.get(preset) if preset else None
    out = []
    for spec in ALL_SPECS:
        name = spec["name"]
        if (name == "skill" and not with_skills) or (name == "mcp_tool" and not with_mcp):
            continue
        if browser and name in BROWSER_NO_TOOLS:
            continue
        if (name in ("task", AGENT_TEST) or name in TOP_ONLY_TOOLS) and preset:   # 6차: ask_user · todo_write · agent_test 도 맨 위만 / top level only
            continue
        if allowed is not None and name not in allowed:
            continue
        if plan and name not in PLAN_TOOLS:
            continue
        out.append(TASK_SPEC_BROWSER if (browser and name == "task") else spec)
    return out


# ────────────────────────────────────────────────────────
# 이름 · 요약 / labels and summaries
# ────────────────────────────────────────────────────────

def _base(p) -> str:
    s = str(p or "").replace("\\", "/").rstrip("/")
    if s in ("", "."):
        return ""
    return s.rsplit("/", 1)[-1] or s


def label(name: str, args: dict) -> str:
    """사람이 읽는 한 줄 이름(예: 'README.md 편집', 'npm test 실행') / a human one-liner"""
    a = args if isinstance(args, dict) else {}
    if name == "read_file":
        return f"{_base(a.get('path')) or '파일'} 읽기"
    if name in ("view_file", "ref_view"):   # 6차 L / phase 6 L
        where = "참고 자료 " if name == "ref_view" else ""
        return f"{where}{_base(a.get('path')) or '파일'} 그림으로 보기"
    if name == "list_dir":
        return f"{_base(a.get('path')) or '작업 폴더'} 목록 보기"
    if name == "glob":
        return f"'{_short(a.get('pattern'), 40)}' 파일 찾기"
    if name == "grep":
        return f"'{_short(a.get('pattern'), 40)}' 검색"
    if name == "write_file":
        return f"{_base(a.get('path')) or '파일'} 쓰기"
    if name == "edit_file":
        return f"{_base(a.get('path')) or '파일'} 편집"
    if name == "save_pdf":
        return f"{_base(save_pdf_target(a)) or 'PDF'} 로 PDF 저장"
    if name == "bash":
        return f"{_short(a.get('command'), 60) or '명령'} 실행" + (" (백그라운드)" if _bool(a.get("background")) else "")
    if name == "task_output":
        return f"작업 {_short(a.get('task_id'), 20)} 출력 보기".replace("  ", " ")
    if name == "web_search":
        return f"'{_short(a.get('query'), 40)}' 웹 검색"
    if name == "fetch_page":
        url = str(a.get("url") or "")
        return f"{urlsplit(url).netloc or _short(url, 40) or '웹'} 페이지 읽기"
    if name == "task":
        return f"서브에이전트: {_short(a.get('description'), 60) or '작업'}"
    if name == "skill":
        return f"스킬 '{_short(a.get('name'), 40)}' 읽기"
    if name == "mcp_tool":
        return f"{mcp_label(a.get('connector_id'))} 호출"
    if name == "continue":
        return "작업 계속하기"
    # 6차 D · M / phase 6 D and M
    if name == "ask_user":
        return f"질문: {_short(a.get('question'), 50)}" if str(a.get("question") or "").strip() else "질문"
    if name == "todo_write":
        return "할 일 목록"
    if name == AGENT_TEST:   # 6차 G / phase 6 G
        return "에이전트 시험" + (f" · {_short(a.get('name'), 40)}" if str(a.get("name") or "").strip() else "")
    # 에이전트 대화(2026-12-26) / agent chats
    if name == "ref_read":
        return f"참고 자료 {_base(a.get('path')) or '파일'} 읽기"
    if name == "ref_list":
        return f"참고 자료 {_base(a.get('path')) + ' ' if _base(a.get('path')) else ''}목록 보기"
    if name == "ref_search":
        return f"참고 자료에서 '{_short(a.get('pattern'), 40)}' 검색"
    if name == "run_code":
        return f"코드 실행({_short(a.get('language') or 'python', 10)})"
    if name == "work_list":
        return "작업 폴더 목록 보기"
    if name == "work_put":
        return f"{_base(a.get('path')) or '파일'} 작업 폴더로 넣기"
    if name == "work_get":   # 수정 라운드 X5: '<to> 로 가져오기'(to 는 러너가 비면 채운다) / '<to> 로 가져오기', to filled by the runner
        to = str(a.get("to") or a.get("path") or "").replace("\\", "/").strip()
        return f"{_short(to, 60) or '파일'} 로 가져오기"
    if name == "work_remove":
        return f"{_short(a.get('path'), 60) or '/work'} 지우기"
    return name


def mcp_label(connector_id) -> str:
    """MCP 도구 커넥터 이름(모르면 id) / the connector's name, or its id when unknown"""
    cid = str(connector_id or "").strip()
    try:
        from app import agentic_mcp
        return str(agentic_mcp.label(cid) or cid or "MCP 도구")
    except Exception:  # noqa: BLE001
        return cid or "MCP 도구"


def budget_label(budgets: dict) -> str:
    """예산 승인 카드의 이름 / the label of the budget approval card"""
    return f"작업 계속하기(한도: 도구 {budgets.get('max_steps')}회 · {budgets.get('max_minutes')}분)"


def args_summary(name: str, args: dict) -> str:
    """모델에 되돌려 줄 호출 요약 'name(k=v, …)'. 긴 본문은 길이만 / the call echoed back to the model; long bodies by length"""
    a = args if isinstance(args, dict) else {}
    parts = []
    for k, v in a.items():
        if k == "content":
            parts.append(f"content=<{len(str(v or '')):,}자>")
        elif k in ("old_string", "new_string"):
            parts.append(f"{k}={_short(v, 80)!r}")
        elif k == "command":
            parts.append(f"command={_short(v, 300)!r}")
        else:
            parts.append(f"{k}={_short(v, 120)}")
    return f"{name}({', '.join(parts)})"


def feedback(name: str, detail: str, settings: dict) -> str:
    """모델에 돌려줄 결과 본문(도구별 상한) / the result body fed back to the model, capped per tool"""
    cap = MODEL_DETAIL_BY_TOOL.get(name)
    if cap is None:
        if name in ("bash", "task_output"):
            cap = int((settings.get("budgets") or {}).get("max_output_chars") or 20000) + 500
        else:
            cap = MODEL_DETAIL_MAX
    return clip(detail, cap)


# ────────────────────────────────────────────────────────
# 승인 카드 미리보기(4차 F, 2026-12-22) / the approval card preview (phase 4 F)
# ────────────────────────────────────────────────────────

def _preview_old_local(session: dict, a: dict, settings: dict) -> tuple[str, str | None]:
    """서버 폴더: (diff 이름, 지금 본문 또는 None = 아직 없는 파일). 비밀 파일 · .git 안 · 폴더 · 10MB 초과 · 이진 · 인코딩을 알 수 없는
    파일은 ExecError(미리보기 없음). 쓰지 않는다 / a server folder: (diff label, current text or None for a new file); secrets, .git,
    folders, files over 10 MB, binaries and undecodable files raise ExecError (no preview). Nothing is written."""
    path = a.get("path")
    if path is None or not str(path).strip():
        raise ExecError("path 가 비어 있습니다")
    real = agentic_exec.real_target(session["folder"], path)
    agentic_exec._guard_protected(real)   # noqa: SLF001 (비밀 파일은 미리보기에도 싣지 않는다 / never shown, not even here)
    if agentic_exec.in_git_dir(real) or os.path.isdir(real):
        raise ExecError("미리보기 없음")
    rel = make_executor(session, settings).rel(real)
    if not os.path.exists(real):
        return rel, None
    if os.path.getsize(real) > min(agentic_exec.MAX_FILE_BYTES, PREVIEW_INPUT_MAX * 4):
        raise ExecError("파일이 커서 미리보기 없음")
    with open(real, "rb") as f:
        data = f.read()
    text, _enc, lossy = agentic_exec._decode_text(data)   # noqa: SLF001 (이진이면 ExecError / ExecError for binaries)
    if lossy:
        raise ExecError("인코딩을 알 수 없어 미리보기 없음")
    return rel, text


def _preview_old_browser(session: dict, a: dict) -> tuple[str, str | None]:
    """내 컴퓨터 폴더: 브라우저에 read 하나를 맡기고 PREVIEW_BROWSER_SEC 까지만 기다린다(워커 스레드에서만). 없는 파일 = None
    A browser folder: one read handed to the browser, waiting PREVIEW_BROWSER_SEC at most (worker threads only); missing = None"""
    ex = agentic_browser.BrowserExecutor(session["folder"], session_id=session["id"])
    rel = ex.resolve(a.get("path"))
    if not rel or agentic_browser._git_part(rel):   # noqa: SLF001
        raise ExecError("미리보기 없음")
    try:
        r = agentic_browser.request(session["id"], "read", {"path": rel, "max_bytes": agentic_exec.MAX_FILE_BYTES},
                                    timeout=PREVIEW_BROWSER_SEC)
    except agentic_browser.BrowserOpError as e:
        if e.code == "notfound":
            return rel, None
        raise
    text = r.get("text")
    if r.get("binary") or r.get("extracted") or not isinstance(text, str) or "\ufffd" in text:
        raise ExecError("미리보기 없음")
    return rel, text


def preview(session: dict, tool: str, args: dict, settings: dict) -> dict | None:
    """승인 카드 미리보기(계약 F): write_file · edit_file 을 실제로 쓰지 않고 diff 만 계산 →
    {"diff": unified diff(최대 20,000자), "added": n, "removed": m, "new_file": bool, "truncated": bool}. 계산 실패(파일 없음 · old
    불일치 · 이진 · 비밀 파일 · 너무 큼 · 브라우저 응답 없음)는 None(승인은 그대로 뜬다). 동기 함수: 호출부가 워커 스레드에서 부른다.
    The approval card preview (contract F): the diff of write_file or edit_file, computed without writing → {"diff": unified diff
    (20,000 chars at most), "added", "removed", "new_file", "truncated"}. Any failure (missing file, old_string mismatch, binary,
    secrets file, too large, no browser answer) gives None and the approval shows as before. Synchronous: call it in a worker thread."""
    if tool not in PREVIEW_TOOLS:
        return None
    a = args if isinstance(args, dict) else {}
    try:
        if agentic_browser.is_browser(session):
            rel, old = _preview_old_browser(session, a)
        else:
            rel, old = _preview_old_local(session, a, settings)
        if tool == "write_file":
            if "content" not in a:
                return None
            new = "" if a.get("content") is None else str(a.get("content"))
        else:
            if old is None:   # 고칠 파일이 없다(실행이 실패 메시지를 낸다) / nothing to edit; the run reports it
                return None
            new, _n = agentic_exec.compute_edit(old, a.get("old_string"), a.get("new_string"), _bool(a.get("replace_all")))
        if len(old or "") + len(new) > PREVIEW_INPUT_MAX:
            return None
        diff, added, removed = agentic_exec.unified_diff(rel, old or "", new)
    except Exception:  # noqa: BLE001 (미리보기는 승인을 막지 않는다 / the preview never blocks the approval)
        logger.debug("Agentic 미리보기 없음 tool=%s", tool, exc_info=True)
        return None
    truncated = len(diff) > PREVIEW_DIFF_MAX
    return {"diff": diff[:PREVIEW_DIFF_MAX] if truncated else diff, "added": int(added), "removed": int(removed),
            "new_file": old is None, "truncated": truncated}


# ────────────────────────────────────────────────────────
# 도구 실행 / tool execution
# ────────────────────────────────────────────────────────

def doc_result(r: dict, rel: str = "") -> tuple[bool, str, str, dict]:
    """문서 읽기 결과(agentic_docs.read_document 모양) → (ok, summary, detail, extra). 세 경로(서버 폴더 · 내 컴퓨터 폴더 · 묶음 ref_read)가
    같은 함수를 써서 같은 결과 모양이 된다 / a document read → the tool result; all three paths share it"""
    shown = agentic_docs.compact_ranges(r.get("shown") or [])
    kind = r.get("kind")
    where = ""
    if kind == "pdf" and shown:
        where = f" {shown}쪽"
    elif kind == "xlsx" and shown:
        where = f" 시트 {shown}"
    elif kind == "pptx" and shown:
        where = f" 슬라이드 {shown}"
    summary = (f"{rel} · " if rel else "") + f"{r.get('label') or '문서'}{where} 읽음" + (" · 일부" if r.get("next") else "")
    extra = {"truncated": bool(r.get("truncated")),
             "doc": {"kind": kind, "units": r.get("units"), "shown": list(r.get("shown") or []), "next": r.get("next") or ""}}
    return True, summary, agentic_docs.format_result(r), extra


def _t_read(a, ex, settings, approved):
    path = _req(a, "path")
    kind = agentic_docs.kind_of(path)
    if kind in ("pdf", "docx", "xlsx", "pptx"):
        r = ex.read_document(path, pages=a.get("pages"), offset=a.get("offset"), limit=a.get("limit"), allow_outside=approved)
        return doc_result(r)
    if kind == "legacy":
        raise ExecError(f"이 형식(.{agentic_docs.ext_of(path)})은 읽을 수 없습니다. .docx · .xlsx · .pptx · .pdf 로 저장한 파일을 주세요")
    if kind == "image":   # 6차 L: 그림은 view_file 로 본다 / phase 6 L: images are looked at with view_file
        raise ExecError("그림 파일은 read_file 로 읽을 수 없습니다(글자가 아닙니다). view_file 로 그림을 보세요")
    r = ex.read(path, offset=a.get("offset") or 1, limit=a.get("limit") or agentic_exec.READ_DEFAULT_LINES,
                allow_outside=approved)
    if r["lines"] == 0:
        return True, "빈 파일", "(빈 파일)", {}
    shown = (r["end"] - r["start"] + 1) if r["text"] else 0
    body = r["text"] or f"(offset {r['start']} 은 파일 끝을 넘었습니다. 파일은 {r['lines']}줄입니다)"
    partial = r["truncated"] or r["more"]
    if partial:
        body += f"\n(파일은 총 {r['lines']}줄입니다. 다음 부분은 offset={r['end'] + 1} 로 읽으세요)"
    return True, f"{shown}줄 읽음" + (" · 일부" if partial else ""), body, {
        "truncated": bool(r["truncated"]), "lines": [r["start"], r["end"], r["lines"]], "more": bool(r["more"])}


# ── 그림으로 보기(6차 L, 2026-12-27) / viewing as images (phase 6 L) ──
VIEW_DOC_REFUSAL = ("이 형식은 그림으로 볼 수 없습니다(그림 파일과 PDF 만 봅니다). 글은 read_file 로 읽고, 모양을 봐야 하면 PDF 로 "
                    "저장한 파일을 주세요")
VIEW_TEXT_REFUSAL = "view_file 은 그림 파일(.png · .jpg · .jpeg · .gif · .webp · .bmp)과 PDF 만 봅니다. 글 파일은 read_file 로 읽으세요"


def view_cap(path) -> int:
    """그림으로 볼 파일의 바이트 상한(형식이 안 맞으면 분명한 문구로 ExecError) / the byte cap of a file to view (ExecError for
    formats that cannot be viewed, with a clear message)"""
    kind = agentic_docs.kind_of(path)
    ext = agentic_docs.ext_of(path)
    if kind == "pdf":
        return agentic_docs.DOC_MAX_BYTES
    if kind == "image" and ext in agentic_docs.IMAGE_MIMES:
        return agentic_docs.IMAGE_MAX_BYTES
    if kind == "image":
        raise ExecError(f"이 그림 형식(.{ext})은 볼 수 없습니다. png · jpg · gif · webp · bmp 로 저장한 파일을 주세요")
    if kind in ("docx", "xlsx", "pptx", "legacy"):
        raise ExecError(VIEW_DOC_REFUSAL)
    raise ExecError(VIEW_TEXT_REFUSAL)


def view_result(data: bytes, rel: str, pages=None) -> tuple[bool, str, str, dict]:
    """그림 · PDF 바이트 → view_file · ref_view 의 결과(세 경로 공통): PDF 는 쪽마다(render_pages_safe, 4쪽까지), 그림은 한 장
    (load_image_safe), 모두 긴 변 1,600px · 4MB 안. extra = images(모델에 보낼 원본 [{mime, data, label}]) · thumbs(화면 썸네일 320px
    [{mime, b64, label}]) · viewed({path, pages}). 썸네일은 이미 줄인 그림에서 이 프로세스로 만든다(크기가 정해져 있다).
    Image or PDF bytes → the view_file / ref_view result, shared by the three paths: PDFs page by page (render_pages_safe, four at
    most), images as one (load_image_safe), all within 1,600 px and 4 MB. extra = images (the originals for the model), thumbs (320
    px screen thumbnails) and viewed ({path, pages}); thumbnails are made in-process from the already shrunk images (bounded size)."""
    rel = str(rel or "").replace("\\", "/")
    base = rel.rsplit("/", 1)[-1] or rel
    kind = agentic_docs.kind_of(rel)
    try:
        if kind == "pdf":
            got = agentic_docs.render_pages_safe(bytes(data), pages=pages)
            images = [{"mime": "image/png", "data": png, "label": f"{n}쪽"} for n, png in got]
            nums = [int(n) for n, _png in got]
        else:
            mime, out = agentic_docs.load_image_safe(bytes(data))
            images = [{"mime": mime, "data": out, "label": base}]
            nums = []
    except agentic_docs.DocError as e:
        raise ExecError(str(e)) from e
    if not images:
        raise ExecError("그림으로 만들 쪽이 없습니다")
    thumbs = []
    for im in images:
        try:
            tm, tb = agentic_docs.thumb(im["data"])
        except agentic_docs.DocError:
            continue
        thumbs.append({"mime": tm, "b64": tb, "label": im["label"]})
    if kind == "pdf":
        rng = agentic_docs.compact_ranges(nums)
        summary = f"그림으로 봄 · {len(nums)}쪽"
        detail = (f"{rel} 의 {rng}쪽을 그림으로 붙였습니다(쪽마다 긴 변 1,600px). 그림에서 직접 본 것만 말하세요. 다른 쪽은 pages 로 "
                  "고르세요(한 번에 4쪽까지).")
    else:
        summary = "그림으로 봄"
        detail = f"{rel} 을(를) 그림으로 붙였습니다(긴 변 1,600px 안). 그림에서 직접 본 것만 말하세요."
    return True, summary, detail, {"images": images, "thumbs": thumbs, "viewed": {"path": rel, "pages": nums}}


def _t_view(a, ex, settings, approved):
    """view_file(6차 L): 서버 폴더 · 내 컴퓨터 폴더 · 에이전트 대화의 사용자 폴더 모두 실행기의 read_bytes(read_file 과 같은 가드) →
    view_result / view_file (phase 6 L): every executor's read_bytes (read_file's guards) → view_result"""
    path = _req(a, "path")
    cap = view_cap(path)
    r = ex.read_bytes(path, max_bytes=cap, allow_outside=approved)
    return view_result(r["data"], str(r.get("rel") or path), a.get("pages"))


def _t_list(a, ex, settings, approved):
    r = ex.list_dir(a.get("path"), allow_outside=approved)
    rows = [("[폴더] " + e["name"]) if e["type"] == "dir" else f"[파일] {e['name']}  {_size(e['size'])}" for e in r["entries"]]
    body = f"{r['rel']} ({r['total']}개)\n" + ("\n".join(rows) or "(비어 있음)")
    if r["truncated"]:
        body += f"\n({agentic_exec.MAX_LIST}개까지만 보여 줍니다)"
    return True, f"{r['total']}개 항목", body, {"truncated": bool(r["truncated"])}


def _t_glob(a, ex, settings, approved):
    r = ex.glob(_req(a, "pattern"), a.get("path"), allow_outside=approved)
    body = "\n".join(r["paths"]) or "(일치하는 파일이 없습니다)"
    if r["truncated"]:
        body += f"\n(결과가 많아 {len(r['paths'])}개만 보여 줍니다" + (". 파일이 너무 많아 일부 폴더만 훑었습니다" if r["scan_capped"] else "") + ")"
    return True, f"{r['count']}개 파일", body, {"truncated": bool(r["truncated"])}


def _t_grep(a, ex, settings, approved):
    r = ex.grep(_req(a, "pattern"), a.get("path"), a.get("glob"), a.get("max") or agentic_exec.GREP_DEFAULT,
                allow_outside=approved)
    body = "\n".join(r["matches"]) or "(일치하는 곳이 없습니다)"
    if r["truncated"]:
        body += "\n(결과가 상한에 닿아 일부만 보여 줍니다)"
    summary = f"{r['count']}곳 일치" + (f" · 파일 {r['files']}개" if r["files"] else "")
    return True, summary, body, {"truncated": bool(r["truncated"])}


def refuse_document_write(path) -> None:
    """write_file · edit_file 로 문서 형식(.pdf · .docx …)을 만들거나 고치려 하면 분명한 문구로 거절(6차 B, RefusedError)
    Refuse write_file and edit_file on document formats with a clear message (phase 6 B, RefusedError)"""
    msg = agentic_docs.write_refusal(path)
    if msg:
        raise agentic_exec.RefusedError(msg)


def _t_write(a, ex, settings, approved):
    path = _req(a, "path")
    if "content" not in a:
        raise ExecError("content 인자가 필요합니다")
    refuse_document_write(path)
    r = ex.write(path, a.get("content"), allow_outside=approved)
    # written(2차): 루프가 산출물(agentic_outputs)로 기록한다. 이벤트에는 싣지 않는다 / recorded as an output by the loop, not an event key
    written = {"path": r["path"], "kind": "created" if r["created"] else "modified", "bytes": r["bytes"]}
    if r["created"]:
        return True, f"새 파일 · {r['bytes']:,}바이트", f"{r['rel']} 파일을 만들었습니다({r['bytes']:,}바이트)", {"written": written}
    extra = {"written": written}
    if r["diff"] is not None:
        extra.update({"diff": {"path": r["rel"], "unified": clip(r["diff"], DIFF_MAX)}, "truncated": len(r["diff"]) > DIFF_MAX})
    return (True, f"덮어씀 · +{r['added']} -{r['removed']}",
            f"{r['rel']} 을(를) 덮어썼습니다({r['bytes']:,}바이트, +{r['added']} -{r['removed']}줄)", extra)


def _t_edit(a, ex, settings, approved):
    refuse_document_write(_req(a, "path"))
    r = ex.edit(_req(a, "path"), a.get("old_string"), a.get("new_string"), _bool(a.get("replace_all")),
                allow_outside=approved)
    changed = max(r["added"], r["removed"])
    body = f"{r['rel']} 편집 완료({r['replaced']}곳, +{r['added']} -{r['removed']}줄)\n{r['diff']}"
    if "bytes" in r:   # 내 컴퓨터 폴더: 파일이 서버에 없어 실행기가 크기를 준다 / browser folders: the executor reports the size
        size = int(r.get("bytes") or 0)
    else:
        try:
            size = os.path.getsize(r["path"])
        except OSError:
            size = 0
    return (True, f"{changed}줄 바뀜", body,
            {"diff": {"path": r["rel"], "unified": clip(r["diff"], DIFF_MAX)}, "truncated": len(r["diff"]) > DIFF_MAX,
             "written": {"path": r["path"], "kind": "modified", "bytes": size}})


def save_pdf_target(a: dict) -> str:
    """save_pdf 의 저장 경로: to, 비었으면 source 와 같은 이름의 .pdf / the save_pdf target: to, else the source renamed to .pdf"""
    to = str((a or {}).get("to") or "").strip()
    if to:
        return to
    src = str((a or {}).get("source") or "").strip()
    return (re.sub(r"\.[^./\\]*$", "", src) or src) + ".pdf" if src else ""


def _pdf_font() -> dict | None:
    from app import settings as app_settings   # 지연 임포트 / lazy import
    return agentic_docs.pick_font(str(getattr(app_settings, "AGENTIC_PDF_FONT", "") or ""),
                                  str(getattr(app_settings, "AGENTIC_PDF_FONT_BOLD", "") or ""))


def make_pdf_for(a: dict, ex, approved: bool) -> tuple[str, str, dict]:
    """save_pdf 의 앞부분(세 종류 세션 공통): 원본 읽기 → 같은 폴더의 그림 · CSS 모으기 → PDF 만들기(격리) → (저장 경로, 원본 이름, 결과)
    The common front half of save_pdf (all three session kinds): read the source, gather same-folder images and CSS, make the
    PDF in isolation → (target path, source name, result)"""
    source = _req(a, "source")
    kind = agentic_docs.PDF_SOURCES.get(agentic_docs.ext_of(source))
    if not kind:
        raise ExecError("source 는 .html · .htm · .md · .txt 파일이어야 합니다(PDF 로 만들 글 파일)")
    target = save_pdf_target(a)
    if agentic_docs.ext_of(target) != "pdf":
        raise ExecError("to 는 .pdf 로 끝나야 합니다")
    text, folder_key = ex.read_source(source, allow_outside=approved)
    refs = agentic_docs.pdf_refs(text, kind)
    assets, missing, total = {}, [], 0
    for ref in refs["images"] + refs["styles"]:
        try:
            data = ex.read_asset(folder_key, ref, allow_outside=approved)
        except ExecError:
            missing.append(ref)
            continue
        total += len(data)
        if total > agentic_docs.ASSET_MAX_TOTAL:
            missing.append(ref)
            continue
        assets[ref] = data
    title = re.split(r"[\\/]", source)[-1].rsplit(".", 1)[0]
    try:
        r = agentic_docs.make_pdf_safe(text, kind, assets=assets, missing=[m for m in missing if m in refs["images"]],
                                       title=title, font=_pdf_font())
    except agentic_docs.DocError as e:
        raise ExecError(str(e)) from e
    if [m for m in missing if m in refs["styles"]]:
        r["warnings"] = list(r.get("warnings") or []) + ["같은 폴더의 CSS 파일을 읽지 못했습니다: " + ", ".join(
            m for m in missing if m in refs["styles"])]
    return target, source, r


def pdf_result(w: dict, r: dict, source: str) -> tuple[bool, str, str, dict]:
    """save_pdf 결과 → (ok, summary, detail, extra). written = 산출물 기록(write_file 처럼) / the save_pdf tool result"""
    size = _size(int(w.get("bytes") or r.get("bytes") or 0))
    pages = int(r.get("pages") or 0)
    rel = w.get("rel") or w.get("path")
    lines = [f"{rel} 을(를) {'만들었습니다' if w.get('created') else '덮어썼습니다'}({pages}쪽, {size}, 원본 {source}, 글꼴: {r.get('font')})"]
    warns = list(r.get("warnings") or [])
    if warns:
        lines.append("[PDF 에 반영되지 않은 것]")
        lines.extend(f"- {x}" for x in warns)
    else:
        lines.append("(경고 없음)")
    nbytes = int(w.get("bytes") or 0)
    written = {"path": w.get("path"), "kind": "created" if w.get("created") else "modified", "bytes": nbytes}
    # pages · bytes 는 tool_result payload 의 맨 위에도 싣는다(화면이 'PDF 로 저장 · n쪽' 을 그린다, 계약 덧붙임 4-1)
    # pages and bytes also ride at the top of the tool_result payload (the screen draws 'Saved as PDF · n pages', addendum 4-1)
    extra = {"written": written, "pages": pages, "bytes": nbytes,
             "pdf": {"pages": pages, "bytes": nbytes, "warnings": warns, "font": r.get("font"), "hangul": bool(r.get("hangul"))}}
    return True, f"PDF {pages}쪽 · {size}" + (f" · 경고 {len(warns)}" if warns else ""), "\n".join(lines), extra


def _t_save_pdf(a, ex, settings, approved):
    """save_pdf(6차 N): HTML · 마크다운 · 글 → PDF. 쓰기 판정은 write_file 과 같다(classify), 쓰기는 실행기의 write_bytes
    save_pdf (phase 6 N): HTML, Markdown or text → PDF; permission as write_file (classify), the bytes go through write_bytes"""
    target, source, r = make_pdf_for(a, ex, approved)
    w = ex.write_bytes(target, r["pdf"], allow_outside=approved)
    return pdf_result(w, r, source)


def _t_bash(a, ex, settings, approved):
    cmd = _req(a, "command")
    background = _bool(a.get("background"))
    # 승인 없이 도는 안전 목록 git 명령은 엄격한 환경으로(6차 검토 · 재검토: 훅 끔 · 안쪽 저장소 안 보기 · 전송 · 지연 받기 막기,
    # agentic_exec.GIT_STRICT · GIT_STRICT_ENV). 사용자가 승인한 명령은 그대로(커밋 훅은 사용자가 기대하는 동작이다)
    # Safe-list git commands running without an approval get the strict environment (phase 6 review and re-review: hooks off,
    # nested repositories ignored, no transport or lazy fetch); approved commands keep their hooks
    if not approved and isinstance(ex, agentic_exec.LocalExecutor) and is_auto_git(cmd):
        r = ex.run(cmd, timeout_sec=a.get("timeout_sec"), background=background, git_strict=True)
    else:
        r = ex.run(cmd, timeout_sec=a.get("timeout_sec"), background=background)
    if background:
        tid = r["task_id"]
        return (True, f"백그라운드 작업 {tid}",
                f"백그라운드로 띄웠습니다. 작업 id = {tid}. task_output 으로 출력과 상태를 확인하세요.",
                {"task_id": tid, "job_status": "running"})
    code = r["exit_code"]
    output = r["output"] or ""
    empty = not output.strip()
    # 결과 첫 줄 = 종료 코드(0 이 아니면 실패라고 적는다), 출력이 비면 '(출력 없음)'(6차 A) / the first line is the exit code
    if r["timed_out"]:
        ok, head, summary = False, f"시간 초과({r['timeout_sec']}초)로 명령을 끝냈습니다(종료 코드 없음, 실패)", f"시간 초과({r['timeout_sec']}초)"
    elif r.get("cancelled"):
        ok, head, summary = False, "중단되었습니다(종료 코드 없음)", "중단됨"
    elif code == 0:
        ok, head, summary = True, "종료 코드 0", f"종료 코드 0 · {_secs(r['duration_ms'])}" + (" · 출력 없음" if empty else "")
    else:
        ok, head, summary = False, f"종료 코드 {code} (실패)", f"종료 코드 {code} · 실패 · {_secs(r['duration_ms'])}"
    detail = head + "\n" + (output if not empty else "(출력 없음)")
    return ok, summary, detail, {"output": output, "exit_code": code, "truncated": bool(r["truncated"]),
                                 "duration_ms": r["duration_ms"], "empty": empty}


_TASK_STATE = {"running": "실행 중", "done": "완료", "error": "실패", "stopped": "중지됨"}


def _t_task_output(a, ex, settings, approved):
    r = ex.task_output(_req(a, "task_id"))
    state = _TASK_STATE.get(r["status"], r["status"])
    summary = state + (f" · 종료 코드 {r['exit_code']}" if r["exit_code"] is not None else "")
    detail = f"작업 {r['task_id']}: {summary}\n" + (r["output"] or "(아직 출력 없음)")
    return True, summary, detail, {"output": r["output"], "exit_code": r["exit_code"], "task_id": r["task_id"], "job_status": r["status"],
                                   "truncated": bool(r["truncated"])}


def _t_web_search(a, ex, settings, approved):
    q = _req(a, "query").strip()
    mx = _int(a.get("max"), 1, 10, 5)
    try:
        meta = llm.generate_grounded_meta(q, system=WEB_SYSTEM, tier="lite")
    except llm.GroundingUnavailableError as e:
        raise ExecError(f"웹 검색을 쓸 수 없습니다: {e}") from e
    text = str((meta or {}).get("text") or "").strip()
    srcs = [s for s in ((meta or {}).get("sources") or []) if isinstance(s, dict) and s.get("url")][:mx]
    rows = [f"{i}. {s.get('title') or s['url']} · {s['url']}" for i, s in enumerate(srcs, 1)]
    detail = "[요약]\n" + (text or "(요약 없음)") + "\n\n[출처]\n" + ("\n".join(rows) or "(출처 없음)")
    return bool(text or srcs), f"출처 {len(srcs)}개", detail, {}


_HEAD_RE = re.compile(r"<(script|style|noscript|template|svg|head)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_BREAK_RE = re.compile(r"<\s*(?:br|/p|/div|/li|/tr|/h[1-6]|/section|/article|/header|/footer|/table|/ul|/ol|/blockquote|/pre)\b[^>]*>",
                       re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.IGNORECASE | re.DOTALL)
_SPACES_RE = re.compile(r"[ \t\r\f\v ]+")


def html_text(src: str) -> tuple[str, str]:
    """HTML → (제목, 본문 글): script · style · head · 주석을 걷고 태그를 지운 뒤 공백을 정리한다(정규식, 파서 없음).
    HTML → (title, text): drop scripts, styles, head and comments, strip tags, tidy whitespace (regex, no parser)."""
    m = _TITLE_RE.search(src or "")
    title = _SPACES_RE.sub(" ", html.unescape(_TAG_RE.sub("", m.group(1)))).strip() if m else ""
    s = _COMMENT_RE.sub(" ", src or "")
    s = _HEAD_RE.sub(" ", s)
    s = _BREAK_RE.sub("\n", s)
    s = _TAG_RE.sub(" ", s)
    s = html.unescape(s)
    lines = [_SPACES_RE.sub(" ", ln).strip() for ln in s.split("\n")]
    return title, "\n".join(ln for ln in lines if ln)


def _decode_page(data: bytes, charset: str | None) -> str:
    for enc in ([charset] if charset else []) + ["utf-8", "cp949"]:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


_TEXTUAL = ("text/", "application/json", "application/xml", "application/xhtml", "application/javascript", "+xml", "+json")


def _vet_fetch(url: str) -> tuple[httpx.URL, list[str]]:
    """fetch_page 주소 검사(4차 H2, 2026-12-22) → (httpx.URL, 접속할 IP 들). flow_api_call.check_url(경로 규칙 · 사설망) 뒤 이름을 한
    번만 풀어 그 IP 들을 다시 검사한다(공용 주소만, 예외는 루프백의 데모 /mock/… 와 FLOW_API_ALLOW_PRIVATE). 접속은 이 IP 로만 한다:
    이름을 다시 풀지 않아 검사와 접속 사이에 DNS 답이 바뀌는 틈이 없다(agent_connections._vet 과 같은 방식). 안 되면 ValueError.
    Vet a fetch_page URL (phase 4 H2, 2026-12-22) → (httpx.URL, the IPs to connect to): after flow_api_call.check_url (path rules,
    private networks) the name is resolved once and those IPs are checked again (public only, except the loopback demo /mock/… and
    FLOW_API_ALLOW_PRIVATE). Only these IPs are used, so no DNS answer can change between the check and the connection (the
    agent_connections._vet way). ValueError when refused."""
    flow_api_call.check_url(url)
    u = httpx.URL(url)
    port = u.port if u.port is not None else (443 if u.scheme == "https" else 80)
    host = u.raw_host.decode("ascii", "replace")
    try:
        infos = (RESOLVE or socket.getaddrinfo)(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OverflowError) as e:
        raise ValueError(f"주소를 찾을 수 없습니다: {host}") from e
    from app import browse   # 공용 주소 판정(IPv6 우회 꼴 포함) / the public-address rule, IPv6 tricks included
    mock = u.raw_path.split(b"?", 1)[0].decode("ascii", "replace").startswith("/mock/")
    ips = []
    for info in infos or []:
        ip = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        if not (browse._public(ip) or (mock and ip.is_loopback) or flow_api_call._allow_private()):  # noqa: SLF001
            raise ValueError("사내망·내부 주소로는 호출할 수 없습니다 (데모 가상 API /mock/… 는 허용)")
        ips.append(str(ip))
    if not ips:
        raise ValueError(f"주소를 찾을 수 없습니다: {host}")
    return u, list(dict.fromkeys(ips))


def _t_fetch_page(a, ex, settings, approved, html_fn=None):
    """html_fn(2026-12-26): HTML → (제목, 글) 함수를 바꿔 끼운다(에이전트 대화는 따로 띄운 프로세스에서, 정규식이 서버를 붙잡지 않게)
    html_fn (2026-12-26) swaps the HTML → (title, text) function (agent chats run it in a separate process so no regex holds the
    server)"""
    url = _req(a, "url").strip()
    try:
        u, ips = _vet_fetch(url)   # 사설망 · 루프백 차단 + 검사한 IP 고정 / the private-network guard, pinned to the vetted IPs
    except ValueError as e:
        raise ExecError(f"이 주소는 읽을 수 없습니다: {e}") from e
    # 접속은 검사한 IP 로, Host 머리말 · TLS SNI 는 원래 이름(인증서도 원래 이름으로 검사), 환경 변수 프록시는 쓰지 않는다
    # Connect to the vetted IP with the original name in the Host header and TLS SNI (certificates checked against it), no proxies
    headers = {"User-Agent": FETCH_UA, "Accept": "text/html,text/plain;q=0.9,*/*;q=0.5", "Host": u.netloc.decode("ascii")}
    ext = {"sni_hostname": u.raw_host.decode("ascii")} if u.scheme == "https" else {}
    try:
        with httpx.Client(timeout=FETCH_TIMEOUT, follow_redirects=False, trust_env=False, transport=TRANSPORT) as client:
            for n, ip in enumerate(ips):
                try:
                    with client.stream("GET", u.copy_with(host=ip), headers=headers, extensions=ext) as r:
                        if 300 <= r.status_code < 400:
                            loc = r.headers.get("location") or ""
                            target = str(u.join(loc)) if loc else "(주소 없음)"   # 원래 이름 기준 / against the original name
                            raise ExecError(f"HTTP {r.status_code} 리다이렉트: {target}. 리다이렉트는 따라가지 않으니 그 주소로 다시 부르세요")
                        if r.status_code >= 400:
                            raise ExecError(f"HTTP {r.status_code}")
                        ctype = (r.headers.get("content-type") or "").lower()
                        buf = bytearray()
                        for chunk in r.iter_bytes():
                            buf += chunk
                            if len(buf) >= FETCH_MAX_BYTES:
                                break
                        charset = r.charset_encoding
                    break
                except httpx.ConnectError:   # 다음 검사한 주소로(IPv6 를 먼저 주는데 서버가 IPv4 만 들을 때) / the next vetted address
                    if n == len(ips) - 1:
                        raise
    except httpx.TimeoutException as e:
        raise ExecError(f"시간 초과({FETCH_TIMEOUT}초)") from e
    except httpx.HTTPError as e:
        raise ExecError(f"연결 실패: {type(e).__name__}") from e
    data = bytes(buf)
    if ctype and not any(t in ctype for t in _TEXTUAL):
        raise ExecError(f"글이 아닌 내용입니다({ctype.split(';')[0]})")
    if b"\x00" in data[:8192]:
        raise ExecError("글이 아닌 내용입니다(이진)")
    raw = _decode_page(data, charset)
    title = ""
    if "html" in ctype or raw.lstrip()[:1] == "<":
        title, text = (html_fn or html_text)(raw)
    else:
        text = "\n".join(ln.rstrip() for ln in raw.replace("\r\n", "\n").split("\n")).strip()
    truncated = len(text) > FETCH_MAX_CHARS
    text = text[:FETCH_MAX_CHARS]
    head = f"[{title}] {url}" if title else url
    body = head + "\n\n" + (text or "(본문 글이 없습니다)") + ("\n(30,000자에서 잘림)" if truncated else "")
    # 재검토 fix3 L1: 본문 없는 페이지는 빈 결과(턴 끝 검사 C3 · 근거 줄이 한 판정으로 본다) / a page without text is empty (fix3 L1)
    return True, f"{len(text):,}자 읽음" + (" · 일부" if truncated else ""), body, {"truncated": truncated, "empty": not text}


def _t_skill(a, ex, settings, approved, session):
    """스킬 본문(폴더 스킬이 전역보다 앞선다, 내 컴퓨터 폴더 세션은 전역만) / a skill's text (folder skills win over global ones;
    global ones only for a browser-folder session)"""
    name = _req(a, "name").strip()
    from app import agentic_commands   # 지연 임포트 / lazy import
    sk = agentic_commands.find_skill(name, agentic_browser.server_folder(session), settings)
    if sk is None:
        raise ExecError(f"스킬을 찾지 못했습니다: {name}. 시스템 프롬프트의 [사용 가능한 스킬] 목록에 있는 이름을 쓰세요")
    text = clip(agentic_commands.skill_text(sk), SKILL_TEXT_MAX + 2000)
    return True, f"스킬 {_short(name, 40)} · {len(text):,}자", text, {}


def _t_mcp(a, ex, settings, approved, session, data: bool = False):
    """세션에 켠 MCP 도구 호출(agentic_mcp.call). 세션 connectors 에 없는 id 는 거절. data=True 면 구조화 결과도 싣는다(에이전트 대화,
    2026-12-27) / call an MCP tool turned on for the session; data=True also carries the structured result (agent chats)"""
    cid = _req(a, "connector_id").strip()
    if cid not in (session.get("connectors") or []):
        raise agentic_exec.RefusedError(f"이 세션에 연결되지 않은 도구입니다: {cid}. 환경 패널 Connectors 에서 켜야 쓸 수 있습니다")
    allowed = allowed_connector_ids(session.get("owner"))   # 호출 때마다 다시 본다(권한을 거둔 뒤에도) / re-checked per call
    if allowed is not None and cid not in allowed:
        raise agentic_exec.RefusedError(f"이 연결 도구를 쓸 권한이 없습니다: {cid}. 관리 센터 › 접근 권한 설정의 API 권한이 필요합니다")
    raw = a.get("inputs_json")
    if isinstance(raw, (dict, list)):   # 모델이 문자열 대신 객체로 준 경우 / the model sent an object instead of a string
        raw = json.dumps(raw, ensure_ascii=False)
    from app import agentic_mcp   # 지연 임포트 / lazy import
    if data:
        ok, summary, detail, extra = agentic_mcp.call(cid, "" if raw is None else str(raw), data=True)
    elif session.get("_observe"):
        ok, summary, detail, extra = agentic_mcp.call_observed(cid, raw, session.get("_mcp_kind"))
    else:
        ok, summary, detail, extra = agentic_mcp.call(cid, "" if raw is None else str(raw))
    return bool(ok), str(summary or ""), str(detail or ""), dict(extra or {})


_TOOLS = {"read_file": _t_read, "list_dir": _t_list, "glob": _t_glob, "grep": _t_grep, "write_file": _t_write,
          "edit_file": _t_edit, "save_pdf": _t_save_pdf, "bash": _t_bash, "task_output": _t_task_output,
          "web_search": _t_web_search, "fetch_page": _t_fetch_page, "view_file": _t_view}
_SESSION_TOOLS = {"skill": _t_skill, "mcp_tool": _t_mcp}   # 세션(폴더 · connectors)이 필요한 도구 / tools that need the session


def run_tool(session: dict, name: str, args: dict, executor: agentic_exec.Executor, settings: dict,
             approved: bool = False) -> tuple[bool, str, str, dict]:
    """도구 1회 실행 → (ok, summary, detail, extra). approved=True 는 승인 카드에서 허용된 호출(허용 폴더 밖도 다룬다).
    실패는 ok=False + 사람이 읽는 메시지(예외를 올리지 않는다). 동기 함수라 호출부가 스레드에서 부른다.
    One tool call → (ok, summary, detail, extra). approved=True marks a call allowed on an approval card (it may touch
    paths outside the allowed folders). Failures return ok=False with a readable message instead of raising. Synchronous:
    callers run it in a worker thread."""
    t0 = time.monotonic()
    a = args if isinstance(args, dict) else {}
    try:
        if name in TOP_ONLY_TOOLS:   # 6차: 루프가 맨 위에서만 따로 돌린다(여기 오면 서브에이전트의 호출) / phase 6: the loop runs these itself
            raise agentic_exec.RefusedError(agentic_ask.SUBAGENT_ONLY_TOP)
        if name == AGENT_TEST:   # 6차 G: 맨 위 루프만(루프가 agentic_agent_test 로 돌린다) / phase 6 G: the top-level loop runs it
            raise agentic_exec.RefusedError(AGENT_TEST_ONLY_TOP)
        if name in ("write_file", "edit_file", "save_pdf") and test_record_target(
                session, save_pdf_target(a) if name == "save_pdf" else a.get("path")):
            raise agentic_exec.RefusedError(TEST_RECORD_REFUSAL)   # 재검토 fix3 M9 / re-review fix3 M9
        if agentic_browser.is_agent(session):   # 에이전트 대화(2026-12-26): 묶음 · 폴더 · 웹 · 스킬 · 연결 · 코드 / agent chats
            from app import agents_chat   # 지연 임포트 / lazy import
            ok, summary, detail, extra = agents_chat.call_tool(session, name, a, executor, settings, approved)
        elif name == "task":   # 서브에이전트는 루프가 돌린다 / subagents are run by the loop
            raise ExecError("task 는 이 자리에서 실행할 수 없습니다(서브에이전트 안에서는 task 를 쓸 수 없습니다)")
        elif name == "view_file" and session.get("_observe") and agentic_docs.ext_of(a.get("path")) in ("docx", "xlsx", "pptx"):
            from app import agentic_office
            path = _req(a, "path")
            source = executor.read_bytes(path, max_bytes=agentic_docs.DOC_MAX_BYTES, allow_outside=approved)
            pdf = agentic_office.preview(source["data"], agentic_docs.ext_of(path))
            rel = str(source.get("rel") or path).replace("\\", "/")
            ok, summary, detail, extra = view_result(pdf, "preview.pdf", a.get("pages"))
            extra["viewed"]["path"] = rel
            detail = detail.replace("preview.pdf", rel + " (LibreOffice 미리보기)")
        elif name in _SESSION_TOOLS:
            ok, summary, detail, extra = _SESSION_TOOLS[name](a, executor, settings, approved, session)
        else:
            fn = _TOOLS.get(name)
            if fn is None:
                raise ExecError(f"알 수 없는 도구입니다: {name}")
            ok, summary, detail, extra = fn(a, executor, settings, approved)
        if (ok and session.get("_goal_started") and name in ("read_file", "view_file")
                and isinstance(executor, agentic_exec.LocalExecutor) and not approved):
            try:
                real = agentic_exec.real_target(session["folder"], a["path"])
                if agentic_exec.inside(real, allowed_roots(session, settings)):
                    extra["fresh"] = os.path.getmtime(real) >= session["_goal_started"]
            except (ExecError, OSError, ValueError):
                pass
        if (ok and session.get("_observe") and name == "write_file"
                and isinstance(executor, agentic_exec.LocalExecutor) and not approved):
            # One bounded integrity check inside the existing write operation. Never expand file access.
            try:
                expected = str(a.get("content") or "").encode("utf-8")
                actual = executor.read_bytes(a["path"], max_bytes=agentic_exec.MAX_FILE_BYTES, allow_outside=False)
                extra["integrity"] = "matched" if actual["data"] == expected else "mismatch"
            except (ExecError, OSError):
                extra["integrity"] = "unknown"
    except ExecError as e:
        msg = str(e) or "도구 실행에 실패했습니다"
        # refused = 정책상 거절(루프가 연속 거절로 센다) / refused = a policy refusal, counted by the loop
        ok, summary, detail, extra = False, _short(msg, 80), msg, ({"refused": True} if isinstance(e, agentic_exec.RefusedError) else {})
    except Exception as e:  # noqa: BLE001 (도구 하나의 오류가 루프를 죽이지 않는다 / one tool error never kills the loop)
        logger.exception("Agentic 도구 오류 tool=%s", name)
        if agentic_browser.is_agent(session):   # 에이전트 대화는 예외 글을 싣지 않는다(서버 경로가 섞일 수 있다, 2026-12-26)
            ok, summary, detail, extra = False, "도구 실행 오류", "도구 실행 중 오류가 났습니다", {}   # no exception text (server paths)
        else:
            ok, summary, detail, extra = False, "도구 실행 오류", f"도구 실행 중 오류가 났습니다: {type(e).__name__}: {_short(e, 300)}", {}
    extra = dict(extra or {})
    extra.setdefault("duration_ms", int((time.monotonic() - t0) * 1000))
    extra.setdefault("truncated", False)
    return ok, summary, detail, extra
