"""AI Agent 플랫폼 데모 · 화면 코딩 에이전트(2026-12-03 사용자 지시: "프롬프트로 화면 수정 부분과 화면 미리보기를 코딩 에이전트로 대체").

/agent-platform 목업(참고 플랫폼을 우리 디자인으로 다시 그린 데모)의 '4 화면' 칸에서 쓴다. 우리 앱의 다른 기능과 섞지 않는다:
DB · 채팅 저장소에 쓰지 않고(권한은 역할 확인에 읽기만, 2026-12-04), 화면 파일은 브라우저가 들고 있다가 요청마다 보낸다(서버는 상태가 없다).

흐름(Codex · Claude Code 와 같은 도구 반복):
  모델이 read_file 로 파일을 읽고 → edit_file(찾아 바꾸기) · write_file 로 screen.html 을 고치고 → finish 로 끝낸다.
  도구마다 step 이벤트를, 끝나면 done(바뀐 screen.html · 요약)을 보낸다. 미리보기 실행과 오류 되먹임은 화면이 한다
  (격리된 iframe 에서 돌려 오류가 나면 그 오류를 붙여 한 번 더 부른다).
고칠 수 있는 파일은 screen.html 하나이고, agent.json(에이전트 정의 · 예시 결과) · guide.md(실행 규약 · 디자인 부품)는 읽기만 한다.

접근 역할(2026-12-04 사용자 결정): 플랫폼 안의 [보기 역할] 전환을 없애고 우리 앱 관리 센터 › 접근 권한 설정의 'AI Agent 플랫폼' 카드
(차단 / 사용자 / 개발자 / 관리자 = 메뉴 m_aplat · 축 p_aplat)가 역할을 정한다. GET /api/agent-platform/role 이 보기 사용자 번호를
역할(none · runner · developer · admin · operator, access.platform_role)로 바꿔 주고, 화면 코딩 에이전트는 개발자 이상만 부를 수 있다
(acting_user_id 가 빈 값 · 숫자 아님 = 슈퍼관리자 = 플랫폼 운영자, 종전 호출 그대로).

The AI Agent platform demo's screen coding agent (user request 2026-12-03: replace the prompt-based screen edit and preview with a
coding agent). Used by section 4 of the /agent-platform mock-up and kept apart from the rest of the app: it writes no DB or chat store
(permissions are only read for the role check, 2026-12-04); the browser holds the screen file and sends it with each request, so the
server is stateless.
Flow (the Codex / Claude Code tool loop): the model reads files, edits screen.html (find-and-replace or a full write) and calls
finish. Each tool emits a step event and the end emits done (the new screen.html and a summary). Running the preview and feeding
errors back is the screen's job (it runs the file in an isolated iframe and calls again once with the errors).
Only screen.html is writable; agent.json (agent definition, sample result) and guide.md (runtime contract, design parts) are read-only.
Access roles (user decision 2026-12-04): the platform's own view-as switch is gone; the 'AI Agent platform' card in our Admin Center ›
access settings (blocked / user / developer / admin = the m_aplat menu and the p_aplat axis) sets the role. GET /api/agent-platform/role
turns the view-as user number into a role (none, runner, developer, admin, operator; access.platform_role), and only developers and up
may call the screen coding agent (an empty or non-numeric acting_user_id = the super admin = the platform operator, so earlier calls
keep working).
"""

from __future__ import annotations

import asyncio
import json
import logging
import queue
import threading
import time
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app import access, llm

logger = logging.getLogger(__name__)
router = APIRouter()

# 접근 역할(2026-12-04): 화면 코딩 에이전트를 부를 수 있는 역할 / the roles that may call the screen coding agent
BUILD_ROLES = ("developer", "admin", "operator")
NO_SCREEN_AGENT = "화면 코딩 에이전트는 AI Agent 플랫폼의 개발자와 관리자만 쓸 수 있습니다. 관리 센터 › 접근 권한 설정에서 받을 수 있습니다."
BAD_ACTOR = "acting_user_id 는 글이나 숫자여야 합니다."


def _actor(value: Any) -> str | None:
    """요청에 실린 보기 사용자 번호를 글로(None · 빈 값 = 슈퍼관리자). 글 · 정수가 아니면 None(잘못된 요청)
    the view-as user number from a request as text (None or empty = the super admin); None when it is neither text nor an integer"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return value.strip()
    return None


def role_of(acting_user_id: str) -> str:
    """보기 사용자 번호 → AI Agent 플랫폼 역할. 빈 값 · 숫자 아님 = 슈퍼관리자 = operator, 조회 실패 = none(access.resolve_eff 의 대체 표)
    the view-as user number → the platform role; empty or non-numeric = the super admin = operator, a failed lookup = none"""
    return access.platform_role(access.resolve_eff(acting_user_id or ""))


@router.get("/api/agent-platform/role")
def platform_role(acting_user_id: str = "") -> dict:
    """플랫폼이 시작할 때 부른다: {"role": none | runner | developer | admin | operator}. none 이면 플랫폼은 안내 하나만 보인다.
    Called when the platform starts: {"role": ...}; with none the platform shows a single notice."""
    return {"role": role_of(acting_user_id)}

SCREEN = "screen.html"
AGENT_FILE = "agent.json"
GUIDE_FILE = "guide.md"
FILES = (SCREEN, AGENT_FILE, GUIDE_FILE)
MAX_SCREEN = 60_000        # screen.html 최대 글자 수 / max characters of screen.html
MAX_AGENT = 20_000         # agent.json 최대 글자 수 / max characters of agent.json
MAX_MESSAGE = 2_000        # 요청 한 개 / one request
MAX_HISTORY = 8            # 앞선 대화(글만) / earlier turns, text only
MAX_ERRORS = 5             # 미리보기 오류 줄 / preview error lines
MAX_ROUNDS = 8             # 모델 호출 한도 / model-call limit
TURN_BUDGET = 120.0        # 한 턴 시간 예산(초): 넘으면 다음 라운드 없이 거기까지 고친 것으로 끝낸다 / a turn's time budget (s)
STREAM_POLL = 0.5
AGENT_DOWN = "코딩 에이전트가 지금 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요."
# 모델 체인(2026-12-03 실측: 같은 수정 한 턴이 3.7-flash 부터면 86초 · 3.5-flash 부터면 8초). 도구 반복은 왕복이 여러 번이라
# 빠른 3.5-flash 부터 시작한다(메인 답변 모델 결정과는 별개, 이 데모 에이전트에만). 명시 체인이라 첫 응답 20초 제한은 걸리지 않는다.
# Model chain (measured 2026-12-03: the same one-edit turn took 86 s from 3.7-flash and 8 s from 3.5-flash). A tool loop makes
# several round trips, so this demo agent alone starts at 3.5-flash; an explicit chain skips the 20 s first-response limit.
MODELS = ["gemini-3.5-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]

GUIDE = """# 화면 실행 규약 (guide.md, 읽기 전용)

screen.html 은 에이전트를 실행하는 사람이 보는 업무 화면이다. 같은 파일이 두 곳에서 돈다(둘 다 격리된 iframe, 파일을 <body> 안에 넣는다).
- 미리보기(개발 화면 '4 화면'): ai365.run 이 예시 결과를 돌려주고, 쓰기는 아무것도 바꾸지 않는다.
- 실행 화면(게시한 버전, 허용 사용자가 쓰는 곳): ai365.run 을 플랫폼이 실행하는 사람의 권한으로 실제로 실행한다.
  틀 높이는 내용에 맞춰 늘어나므로(최소 360px) 화면 높이를 100vh 로 고정하지 않는다.

## 시스템이 미리 넣어 주는 것
- `window.AGENT`: agent.json 과 같은 객체 { name, purpose, inputs:[{name,type,required}], steps:[{name,api,mode}], sample:{inputs, result} }.
- `ai365.run(inputs)`: 에이전트 실행. inputs 는 { 입력 이름: 글 }(숫자는 글로 바뀐다). Promise 로 결과 객체를 돌려주고, 모양은 AGENT.sample.result 와 같다.
  미리보기에서는 잠깐 뒤 AGENT.sample.result 를 그대로 돌려준다. 실행 화면에서는 권한 없음 · 찾는 값 없음 · 입력 누락이면
  한국어 message 를 담은 Error 로 reject 되므로, try/catch 로 받아 화면(`.note.bad`)에 message 를 보여 준다.
- `ai365.run(inputs, { write: true })`: 쓰기 단계(예: 판매 주문 등록) 실행. 먼저 ai365.confirm 으로 묻고, 확인했을 때만 부른다.
  결과는 { written: { so } }(등록한 번호). 실행 화면에서는 플랫폼이 자기 확인 창을 띄우고 같은 업무 번호로는 한 번만 실행하며,
  사용자가 취소하거나 중복 · 권한 없음 · 조건 미달(예: 부족 품목)이면 reject 된다. 게시한 버전에 쓰기 단계가 없어도 reject 된다.
  미리보기에서는 아무것도 바꾸지 않고 { written: { so: 'SO-PREVIEW' } } 를 돌려준다.
- `ai365.confirm(message)`: 쓰기(등록 · 변경) 전에 반드시 거치는 확인. Promise<boolean>. 미리보기에서는 화면 안 확인 상자를 띄우고,
  실행 화면에서는 바로 true 가 된다(플랫폼이 쓰기 직전에 확인 창을 한 번만 띄운다).
- `ai365.fmt(n)`: 숫자를 천 단위 쉼표 글로.
- 네트워크(fetch · XHR · 외부 스크립트 · 외부 이미지)는 막혀 있다. 데이터는 ai365.run 결과만 쓴다.
- alert · confirm · prompt · 새 창 · 폼 전송도 막혀 있다(대신 ai365.confirm, 화면 안 글).

## 디자인 부품(CSS 가 이미 들어 있다, 새로 만들지 말고 이 클래스를 쓴다)
- 바탕: 흰색, 글꼴 Pretendard, 본문 14px. 주 색 #4450CE(var(--brand)).
- `.card` 흰 상자(테두리 · 둥근 모서리 · 안쪽 여백) · `.card-title` 상자 제목 · `.title` 화면 제목 · `.muted` 흐린 글 · `.small` 작은 글
- `.row` 가로 줄(간격 8px, 줄바꿈) · `.stack` 세로 쌓기(간격 12px) · `.grow` 남은 폭 채우기
- 입력: `<label class="fld">이름<input class="in"></label>`, 선택은 `<select class="in">`
- 버튼: `.btn` · `.btn.primary`(주요 동작 한 개) · `.btn.sm` · `.btn.danger`
- 표: `<div class="tbl-wrap"><table class="tbl">…</table></div>`, 숫자 칸은 `<td class="num">`
- 상태 알약: `.pill` + `.ok`(초록) · `.warn`(주황) · `.bad`(빨강) · `.info`(파랑)
- 숫자 카드: `<div class="kpis"><div class="kpi"><div class="k">이름</div><div class="v">값</div><div class="d">설명</div></div></div>`
- 알림 줄: `.note` + `.ok` · `.warn` · `.bad`
- 빈 상태: `.empty`
- 색은 var(--brand) · var(--fg1~4) · var(--line) · var(--success) · var(--warning) · var(--danger) 와 각 -bg 만 쓴다.

## 글쓰기
- 화면 글은 한국어, 짧고 구체적으로. 줄표(— –)는 쓰지 않는다. 이모지 · 장식 띠 금지.
- 실제 이름 · 회사가 아닌 예시 데이터만(agent.json 의 sample).
"""

SYSTEM = """너는 AI Agent 플랫폼의 '화면 코딩 에이전트'다. 개발자의 요청에 맞춰 에이전트 업무 화면 파일 screen.html 을 고친다.

[일하는 순서]
1. 먼저 read_file 로 screen.html 을 읽는다(반드시). guide.md(실행 규약 · 디자인 부품)와 agent.json(데이터 모양)은 아래 [참고 파일]에 이미 있으니 다시 읽지 않아도 된다.
2. 작은 수정은 edit_file(정확히 한 곳과 일치하는 old_text → new_text)로 한다. 구조를 크게 바꿀 때만 write_file 로 전체를 쓴다.
3. 다 고쳤으면 finish 를 부른다. summary 에는 무엇을 바꿨는지 한두 문장(한국어, 존댓말)으로 쓴다.
도구는 한 번에 여러 개 불러도 된다(예: edit_file 여러 개와 finish 를 함께). 왕복을 줄여 빨리 끝낸다.

[규칙]
- 고칠 수 있는 파일은 screen.html 하나다. agent.json · guide.md 는 읽기만 한다.
- 데이터는 ai365.run(inputs) 결과만 쓴다. 네트워크 · 외부 스크립트 · alert/confirm 은 막혀 있다. 쓰기 동작 전에는 ai365.confirm 을 거친다.
- guide.md 의 디자인 부품 클래스를 쓰고, 새 색 · 그림자 · 글꼴을 만들지 않는다.
- 요청 밖의 부분은 건드리지 않는다. 있던 기능(실행 버튼 · 입력 · 결과 표 등)을 지우지 않는다(요청이 지우라는 게 아니면).
- 요청이 화면과 상관없거나 정보가 모자라면 도구를 부르지 말고 짧게 되물어라.
- '미리보기 오류'가 함께 오면 그 오류부터 고친다.
"""

TOOLS = [
    {"name": "read_file",
     "description": "파일 하나를 읽는다. screen.html(업무 화면, 고칠 대상) · agent.json(에이전트 정의 · 예시 결과) · guide.md(실행 규약 · 디자인 부품).",
     "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "enum": list(FILES)}}, "required": ["path"]}},
    {"name": "edit_file",
     "description": "screen.html 에서 old_text 와 정확히 한 곳 일치하는 부분을 new_text 로 바꾼다. old_text 는 들여쓰기까지 파일 그대로, "
                    "한 곳만 맞도록 앞뒤 줄을 넉넉히 넣는다. 결과로 바뀐 줄 수가 온다.",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "enum": [SCREEN]},
         "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}}, "required": ["path", "old_text", "new_text"]}},
    {"name": "write_file",
     "description": "screen.html 전체를 새로 쓴다. 구조를 크게 바꿀 때만 쓴다(작은 수정은 edit_file).",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING", "enum": [SCREEN]}, "content": {"type": "STRING"}}, "required": ["path", "content"]}},
    {"name": "finish",
     "description": "작업을 끝낸다. summary 에 바꾼 내용을 한두 문장으로 쓴다.",
     "parameters": {"type": "OBJECT", "properties": {"summary": {"type": "STRING"}}, "required": ["summary"]}},
]


class Cancelled(Exception):
    """화면이 스트림을 끊었다 / the screen dropped the stream"""


def _count_lines(text: str) -> int:
    return text.count("\n") + 1 if text else 0


def _line_delta(old: str, new: str) -> tuple[int, int]:
    """바뀐 줄 수(+추가 · −삭제)를 줄 집합 차이로 어림한다 / added and removed lines, estimated from line multisets"""
    a, b = old.splitlines(), new.splitlines()
    pool: dict[str, int] = {}
    for line in a:
        pool[line] = pool.get(line, 0) + 1
    added = 0
    for line in b:
        if pool.get(line, 0) > 0:
            pool[line] -= 1
        else:
            added += 1
    return added, sum(pool.values())


class Workspace:
    """한 턴의 파일 상자 / one turn's files"""

    def __init__(self, screen: str, agent_json: str):
        self.files = {SCREEN: screen, AGENT_FILE: agent_json, GUIDE_FILE: GUIDE}
        self.original = screen
        self.read: set[str] = set()

    @property
    def screen(self) -> str:
        return self.files[SCREEN]

    def run(self, name: str, args: dict) -> tuple[dict, dict]:
        """도구 하나 실행 → (모델에 돌려줄 응답, 화면에 보낼 step) / run one tool → (model response, screen step)"""
        path = str(args.get("path") or "")
        if name == "read_file":
            if path not in self.files:
                return {"error": f"없는 파일입니다. 읽을 수 있는 파일: {', '.join(FILES)}"}, {"tool": name, "path": path, "ok": False}
            self.read.add(path)
            text = self.files[path]
            return {"path": path, "lines": _count_lines(text), "content": text}, {"tool": name, "path": path, "ok": True,
                                                                                 "lines": _count_lines(text)}
        if name in ("edit_file", "write_file"):
            if path != SCREEN:
                return {"error": "고칠 수 있는 파일은 screen.html 하나입니다."}, {"tool": name, "path": path, "ok": False,
                                                                           "reason": "읽기 전용 파일"}
            if SCREEN not in self.read:
                return {"error": "먼저 read_file 로 screen.html 을 읽으세요."}, {"tool": name, "path": path, "ok": False,
                                                                           "reason": "읽기 전에 고치려 함"}
            before = self.screen
            if name == "edit_file":
                old, new = str(args.get("old_text") or ""), str(args.get("new_text") or "")
                if not old:
                    return {"error": "old_text 가 비었습니다."}, {"tool": name, "path": path, "ok": False, "reason": "찾을 글 없음"}
                hits = before.count(old)
                if hits != 1:
                    msg = "old_text 와 일치하는 곳이 없습니다. read_file 로 다시 읽고 파일 그대로 옮기세요." if not hits else \
                        f"old_text 가 {hits}곳과 일치합니다. 앞뒤 줄을 더 넣어 한 곳만 맞게 하세요."
                    return {"error": msg}, {"tool": name, "path": path, "ok": False,
                                            "reason": "일치하는 곳 없음" if not hits else f"{hits}곳과 일치"}
                after = before.replace(old, new, 1)
            else:
                after = str(args.get("content") or "")
                if not after.strip():
                    return {"error": "content 가 비었습니다."}, {"tool": name, "path": path, "ok": False, "reason": "빈 내용"}
            if len(after) > MAX_SCREEN:
                return {"error": f"screen.html 은 {MAX_SCREEN:,}자를 넘을 수 없습니다."}, {"tool": name, "path": path, "ok": False,
                                                                                    "reason": "너무 큼"}
            self.files[SCREEN] = after
            added, removed = _line_delta(before, after)
            return {"ok": True, "added": added, "removed": removed, "lines": _count_lines(after)}, \
                {"tool": name, "path": path, "ok": True, "added": added, "removed": removed}
        return {"error": f"모르는 도구입니다: {name}"}, {"tool": name, "ok": False}


def _prompt(message: str, errors: list[str]) -> str:
    text = message.strip()
    if errors:
        text += "\n\n[미리보기 오류] 방금 화면을 실행했더니 아래 오류가 났습니다. 먼저 고쳐 주세요.\n" + "\n".join(f"- {e}" for e in errors)
    return text


def system_for(agent_json: str) -> str:
    """지침 + 참고 파일(guide.md · agent.json)을 처음부터 넣어 읽기 왕복을 줄인다 / instructions plus the reference files up front,
    so the model only needs to read screen.html"""
    return f"{SYSTEM}\n[참고 파일]\n## {GUIDE_FILE}\n{GUIDE}\n## {AGENT_FILE}\n```json\n{agent_json}\n```\n"


def run_turn(screen: str, agent_json: str, message: str, history: list[dict], errors: list[str],
             emit: Callable[[str, dict], None], cancel: Callable[[], bool] = lambda: False) -> dict:
    """한 턴: 도구 반복을 돌려 done 내용을 돌려준다 / one turn: run the tool loop and return the done payload"""
    ws = Workspace(screen, agent_json)
    system = system_for(agent_json)
    convo: list[dict] = [{"role": m["role"], "content": m["content"]} for m in history]
    convo.append({"role": "user", "content": _prompt(message, errors)})
    summary, said = "", ""
    started = time.monotonic()
    for rnd in range(MAX_ROUNDS):
        if cancel():
            raise Cancelled()
        if rnd and time.monotonic() - started > TURN_BUDGET:   # 모델이 느리다(503 이어 넘기기 등) / the model is slow
            said = "모델 응답이 늦어 여기까지 고쳤습니다. 이어서 고치려면 다시 요청해 주세요."
            break
        emit("thinking", {"round": rnd + 1})
        res = llm.generate_calls(convo, system=system, tools=TOOLS, tier="main", models=MODELS)
        res = res if isinstance(res, dict) else {}
        calls = [c for c in (res.get("calls") or []) if isinstance(c, dict) and c.get("name")]
        said = str(res.get("text") or "").strip()
        if said:
            emit("say", {"text": said[:1000]})
        if not calls:
            break
        results, done = [], False
        for c in calls:
            if cancel():
                raise Cancelled()
            name, args = c["name"], dict(c.get("args") or {})
            if name == "finish":
                summary = str(args.get("summary") or "").strip()[:400]
                results.append({"name": name, "response": {"ok": True}, "id": c.get("id")})
                done = True
                continue
            resp, step = ws.run(name, args)
            emit("step", step)
            results.append({"name": name, "response": resp, "id": c.get("id")})
        convo.append({"role": "assistant", "content": said, "calls": calls})
        convo.append({"role": "tool", "results": results})
        if done:
            break
    else:
        said = said or "수정 단계 한도에 닿아 여기까지 고쳤습니다."
    changed = ws.screen != ws.original
    added, removed = _line_delta(ws.original, ws.screen) if changed else (0, 0)
    return {"changed": changed, "screen": ws.screen if changed else "", "summary": summary or said or
            ("화면을 고쳤습니다." if changed else "바꾼 내용이 없습니다."), "added": added, "removed": removed}


class TurnIn(BaseModel):
    message: Any = ""
    screen: Any = ""
    agent: Any = None
    history: Any = None
    errors: Any = None
    acting_user_id: Any = ""   # 보기 사용자 번호(2026-12-04, 빈 값 = 슈퍼관리자) / the view-as user number (empty = the super admin)


def _clean(body: TurnIn) -> tuple[str, str, str, list[dict], list[str]]:
    message = str(body.message or "").strip()
    if not message:
        raise HTTPException(422, "요청을 입력해 주세요.")
    if len(message) > MAX_MESSAGE:
        raise HTTPException(422, f"요청은 {MAX_MESSAGE:,}자까지 쓸 수 있습니다.")
    screen = str(body.screen or "")
    if len(screen) > MAX_SCREEN:
        raise HTTPException(422, f"screen.html 은 {MAX_SCREEN:,}자를 넘을 수 없습니다.")
    agent = body.agent if isinstance(body.agent, dict) else {}
    agent_json = json.dumps(agent, ensure_ascii=False, indent=2)
    if len(agent_json) > MAX_AGENT:
        raise HTTPException(422, "에이전트 정의가 너무 깁니다.")
    history: list[dict] = []
    for m in (body.history if isinstance(body.history, list) else [])[-MAX_HISTORY:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and str(m.get("content") or "").strip():
            history.append({"role": m["role"], "content": str(m["content"])[:MAX_MESSAGE]})
    errors = [str(e)[:300] for e in (body.errors if isinstance(body.errors, list) else []) if str(e).strip()][:MAX_ERRORS]
    return message, screen, agent_json, history, errors


@router.post("/api/agent-platform/screen-agent")
def screen_agent(body: TurnIn, request: Request) -> StreamingResponse:
    """한 턴을 이벤트 스트림으로: thinking(라운드) · say(모델 설명) · step(도구 결과) · done 또는 error.
    화면이 끊으면 다음 라운드 · 도구 앞에서 멈춘다(이미 시작한 모델 호출은 끝까지 간다).
    One turn as an event stream: thinking, say, step, done or error. A dropped stream stops the turn before its next round or tool.
    개발자 이상만(2026-12-04): 실행 사용자 · 정하지 않은 사람은 403, 모델을 부르기 전에 막는다 / developers and up only: runners and
    people without a level get 403 before any model call."""
    actor = _actor(body.acting_user_id)
    if actor is None:
        raise HTTPException(422, BAD_ACTOR)
    if role_of(actor) not in BUILD_ROLES:
        raise HTTPException(403, NO_SCREEN_AGENT)
    message, screen, agent_json, history, errors = _clean(body)
    events: queue.Queue = queue.Queue()
    stop = threading.Event()

    def emit(kind: str, data: dict) -> None:
        events.put((kind, data))

    def work() -> None:
        try:
            events.put(("done", run_turn(screen, agent_json, message, history, errors, emit, cancel=stop.is_set)))
        except Cancelled:
            logger.info("화면 코딩 에이전트 턴을 화면이 멈췄습니다 / the screen stopped a screen-agent turn")
        except Exception as exc:  # noqa: BLE001
            logger.warning("화면 코딩 에이전트 턴 실패: %s", type(exc).__name__)
            events.put(("error", {"detail": AGENT_DOWN}))
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True, name="agent-platform-screen").start()

    async def stream():
        last = time.monotonic()
        try:
            while True:
                try:
                    item = await asyncio.to_thread(events.get, True, STREAM_POLL)
                except queue.Empty:
                    item = False
                if time.monotonic() - last >= STREAM_POLL:
                    last = time.monotonic()
                    if await request.is_disconnected():
                        return
                if item is False:
                    continue
                if item is None:
                    return
                kind, data = item
                yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        finally:
            stop.set()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
