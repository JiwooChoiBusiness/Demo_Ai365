"""Agentic 모드 API(2026-10-19, prefix /api/agentic). 모든 요청에 acting_user_id(뷰애즈 신원, '' = 슈퍼).

권한(_guard, 이 라우터만의 규칙 · 적대 검토 C1 반영):
- 원격 클라이언트 정책(2026-10-20, 배포 서버): 루프백(127.0.0.1 · ::1)이 아닌 요청(_is_remote)은 **내 컴퓨터 폴더(browser) 세션만**
  쓴다. 서버 PC 에서 명령을 돌리는 서버 폴더(local) 세션은 만들 수도(403) 열 수도(세션 단위 엔드포인트 전부 403) 없고, 목록에서도
  빠진다. 서버 폴더 고르기(pick-folder · browse)와 설정 PUT 도 403. 모델 · 설정 GET · 연결 도구 · extract 는 된다. 설정 GET 의
  remote 가 이 판정이다. settings.AGENTIC_ALLOW_REMOTE=1 이면 종전처럼 원격도 로컬과 같다. 로컬(루프백) 요청은 종전과 같다.
- acting_user_id 가 비어 있지 않은데 숫자가 아니면 403. 다른 API 의 "비숫자 = 슈퍼" 관례는 여기서 받지 않는다(슈퍼 = 빈 값뿐).
- 그다음 resources_api._eff 의 실효 권한: eff 가 None(슈퍼)이거나 메뉴 권한 m_agentic 이 있으면 통과, 아니면 403
  "Agentic 모드 권한이 없습니다". 세션은 소유자만(남의 세션은 404). 설정 PUT 은 슈퍼만.
세션 · 메시지 · 승인 · 중단 · 이벤트 · SSE 스트림 · 파일 보기 · background 작업 목록을 낸다. 실행은 agentic_runner 가 하고,
이벤트(agentic_events)가 트랜스크립트의 단일 원본이라 스트림은 after 이후를 DB 에서 재생한 뒤 라이브로 잇는다.
2차(2026-10-19): 메시지 mode(auto · steer · queue)와 슬래시 명령(실행 중 409), 연결 도구 · 명령 목록, 화면이 본 seq, 체크포인트
(만들기 · 되돌리기), 산출물(목록 · 내려받기), git 변경 · diff · 커밋 · 커밋 메시지 제안. git 은 agentic_git 을 스레드에서 부른다.
폴더 고르기(2026-10-19): POST /pick-folder = 서버 PC 에 운영체제 폴더 선택 창(자식 프로세스 agentic_pick, 한 번에 하나, 열려
있으면 409, 띄울 수 없거나 시간 초과 · 원격 요청이면 503 → 프런트가 앱 안 탐색기로), GET /browse = 앱 안 탐색기의 하위 폴더 목록
(빈 path = 허용 폴더(슈퍼는 드라이브도), 슈퍼가 아니면 허용 폴더 안만). 설정 응답의 folder_picker=true 가 이 기능이 있다는 표시다.
내 컴퓨터 폴더(2026-10-20, docs/agentic-browser-folder-contract.md E): POST /sessions 의 kind=browser(folder = 폴더 이름, 허용 폴더
검사 없음), 브라우저 실행기의 답 POST …/tool-results · 대기 요청 GET …/tool-requests, 문서 본문 뽑기 POST /extract(multipart),
스트림의 transient 이벤트(event: tool_request). 서버 폴더가 필요한 기능(files · 내려받기 · git · 체크포인트)은 브라우저 세션에 409.
설정 응답의 browser_folders=true 가 이 기능의 표시다.
4차(2026-12-22, 속도와 맥락 + 안전): 설정 GET 의 features(stream · retry · effort · preview · rules)와 슈퍼가 아니면 hooks · deny_commands
를 비운 redacted, 스트림의 event: delta(답 조각 · reset · snapshot), POST …/retry(마지막 턴 다시 시도), DELETE …/rules/{id}('항상 허용'
취소), 세션 effort(만들기 · PATCH, 그 모델이 받는 값만), 동시 실행 상한 409 두 문구(사용자당 · 서버 전체). 계약: 4차 계약서 A~J.
에이전트 배포(2026-12-26, agents_contract5 A · D · E · H): 에이전트 대화(kind agent)는 같은 세션 엔드포인트를 쓴다. 그 대화는 m_agentic 없이도
소유자면 열고 보낼 수 있고(원격도 된다), 목록 GET /sessions 에는 싣지 않는다. PATCH 는 title · browser_folder(폴더 붙이기 · 떼기)만, 메시지 ·
다시 시도 전에 보낼 수 있는지 본다(내려졌거나 지워졌으면 409, 폴더가 꼭 필요한데 없으면 422). /extract 는 에이전트 대화가 있는 사람에게도
열린다. 세션 응답에 agent(에이전트 대화 = 그 에이전트 · 판, local = 폴더의 .ai365/agent.json 이 가리키는 내 에이전트, browser = null),
설정 응답의 features 에 agents · code_run, sandbox(격리 실행 상태).
6차(2026-12-27, 계약 A · B · N): 설정 응답의 shell("bash" | "cmd", 서버가 명령을 돌리는 셸)과 features.pdf(save_pdf 를 쓸 수 있는가),
/extract 는 agentic_docs 의 추출(단위 머리 · 시트 · 슬라이드 포함, 따로 띄운 프로세스)로 바꿨다(응답 모양은 그대로, 실패면 text "" + error).
6차 D · C · M(2B): POST …/questions/{id}(되묻기의 답: choice 또는 text, 404 · 409 · 400)와 features.ask · checks · todo.
"""
# Agentic mode API (2026-10-19, prefix /api/agentic). Every request carries acting_user_id (view-as identity, '' = super).
# Permission (_guard, rules of this router only, from adversarial review C1). The remote-client policy (2026-10-20, the
# deployed server): a non-loopback request (_is_remote) may use browser-folder sessions only. Server-folder (local)
# sessions, which run commands on the server PC, can be neither created (403) nor opened (403 on every session endpoint)
# and are left out of the list; picking server folders (pick-folder, browse) and settings PUT are 403 too, while models,
# settings GET, connectors and extract work. remote in the settings answer is this check. settings.AGENTIC_ALLOW_REMOTE=1
# keeps the old behavior (remote = local). Loopback requests behave exactly as before. A non-empty, non-numeric
# acting_user_id gets 403 (the "non-digit = super" convention of other APIs is refused here, super is the empty id only);
# then resources_api._eff: eff None (super) or the m_agentic menu permission passes, anything else is 403. Sessions
# belong to their owner (others get 404). Settings PUT is super only.
# Sessions, messages, approvals, stop, events, the SSE stream, file viewing and background tasks. agentic_runner runs the
# loop; the events table is the transcript's single source, so the stream replays from the DB after `after`, then goes live.
# Phase 2 (2026-10-19): message modes (auto, steer, queue) and slash commands (409 while running), connector and command
# lists, the seen seq, checkpoints (create, restore), outputs (list, download), git changes, diffs, commits and commit
# message suggestions. agentic_git runs in worker threads.
# Folder picking (2026-10-19): POST /pick-folder shows the operating system's folder window on the server PC (the child
# process agentic_pick, one at a time, 409 while one is open, 503 when it cannot open, times out or the request is remote,
# so the front end falls back to the in-app explorer); GET /browse lists subfolders for the in-app explorer (an empty path
# lists the allowed folders, plus the drives for the super admin; others stay inside the allowed folders). folder_picker
# = true in the settings answer advertises the feature.
# Folders on my computer (2026-10-20, docs/agentic-browser-folder-contract.md E): POST /sessions with kind=browser
# (folder = the folder name, no allowed-folder check), the browser executor's answers POST …/tool-results and pending
# requests GET …/tool-requests, document text extraction POST /extract (multipart) and the stream's transient events
# (event: tool_request). Features that need a server folder (files, downloads, git, checkpoints) answer 409 for browser
# sessions. browser_folders = true in the settings answer advertises the feature.
# Phase 4 (2026-12-22, speed and context plus safety): features in the settings GET (stream, retry, effort, preview,
# rules) and, for non-super users, hooks and deny_commands emptied and listed in redacted; event: delta on the stream
# (answer pieces, reset, snapshot); POST …/retry (retry the last turn); DELETE …/rules/{id} (cancel an always-allow rule);
# session effort (create and PATCH, values the model takes); two 409 wordings for the concurrency caps (per user, total).
# Agent deployment (2026-12-26, agents_contract5 A, D, E, H): agent chats (kind agent) use the same session endpoints. Their
# owner may open and send without m_agentic (remote too), and they are left out of GET /sessions. PATCH takes title and
# browser_folder only (attach or detach the folder); messages and retries check sendability first (409 when unpublished or
# deleted, 422 when a required folder is missing). /extract is open to people with agent chats too. Session answers carry
# agent (agent chats: that agent and version; local: my agent named by the folder's .ai365/agent.json; browser: null), and
# the settings answer's features gain agents and code_run, plus sandbox (the isolated-runner state).
# Phase 6 (2026-12-27, contract A, B, N): the settings answer carries shell ("bash" | "cmd", the shell commands run in) and
# features.pdf (whether save_pdf is available); /extract now uses agentic_docs' extraction (unit headers, sheets and slides,
# in a separate process) with the same answer shape (on failure text "" plus error).
# Phase 6 D, C and M (2B): POST …/questions/{id} (an ask_user answer: choice or text; 404, 409, 400) and features.ask, checks
# and todo.

import asyncio
import ipaddress
import json
import logging
import os
import re
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app import agentic_browser, agentic_docs, agentic_exec, agentic_runner, agentic_store, agentic_tools, settings

logger = logging.getLogger("ai365.agentic")

router = APIRouter(prefix="/api/agentic", tags=["agentic"])

MENU_KEY = "m_agentic"
MAX_MESSAGE = 20000
MAX_EVENTS_PAGE = 2000
REPLAY_PAGE = 500
FILE_VIEW_BYTES = 512 * 1024
FILE_VIEW_CHARS = 100_000
PING_SEC = 15
MODES = ("auto", "steer", "queue")
# 메시지 본문 상한(6차 2A 수정 fix2a 낮음): 그림 4장 × 4MB 의 base64 + 글 + 여유. 넘으면 다 읽기 전에 413
# The message body cap (phase 6 stage-2A fix): four 4 MB images in base64 plus text plus slack; over it, 413 before reading it all
MESSAGE_BODY_MAX = 4 * ((4 * 1024 * 1024 * 4) // 3 + 4096) + MAX_MESSAGE * 6 + 256 * 1024
BODY_TOO_BIG = "보낸 내용이 너무 큽니다(그림은 4장까지, 한 장 4MB 까지)"
BUSY_COMMAND = "실행 중에는 명령을 쓸 수 없습니다"
BUSY_RUN = "실행 중에는 할 수 없습니다. 끝나거나 중단한 뒤 다시 시도하세요"
BUSY_PROCESSING = "명령을 처리하는 중입니다. 잠시 뒤 다시 보내 주세요"
NOT_REPO = "git 저장소가 아닙니다"
# 폴더 고르기(2026-10-19) / folder picking
REPO_ROOT = Path(__file__).resolve().parent.parent
PICK_TIMEOUT_SEC = 600
PICK_TITLE = "폴더 선택"
PICK_TITLE_MAX = 100
PICK_BUSY = "이미 폴더 선택 창이 열려 있습니다"
PICK_UNAVAILABLE = "폴더 선택 창을 띄울 수 없습니다"
BROWSE_MAX = 500
BROWSE_SKIP = frozenset({".git", "node_modules"})   # 이름으로 빼는 폴더 / folders left out by name
_HIDDEN_ATTRS = 0x2 | 0x4                             # FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
_PICK_LOCK = threading.Lock()                         # 폴더 선택 창은 한 번에 하나 / one folder window at a time
# 내 컴퓨터 폴더(2026-10-20) / folders on my computer
BROWSER_NO_SERVER = "내 컴퓨터 폴더 세션에서는 쓸 수 없습니다"
BROWSER_NO_FILES = "내 컴퓨터 폴더는 브라우저가 직접 읽습니다"
BROWSER_NO_DOWNLOAD = "내 컴퓨터 폴더의 파일은 그 컴퓨터에 있습니다"
BROWSER_NO_EXTRA = "내 컴퓨터 폴더 세션은 추가 폴더를 쓸 수 없습니다"
EXTRACT_MAX_BYTES = 20 * 1024 * 1024                  # /extract 가 받는 파일 상한 / the file cap of /extract
EXTRACT_EXTS = ("pdf", "docx", "pptx", "xlsx", "xlsm")
# 원격 클라이언트 정책(2026-10-20) / the remote-client policy
REMOTE_CREATE_ONLY = "원격에서는 내 컴퓨터 폴더 세션만 만들 수 있습니다"
REMOTE_SESSION_ONLY = "원격에서는 내 컴퓨터 폴더 세션만 쓸 수 있습니다"
REMOTE_NO_PICK = "원격에서는 서버 폴더를 고를 수 없습니다"
REMOTE_NO_SETTINGS = "설정은 서버 PC(로컬)에서만 바꿀 수 있습니다"
# 4차(2026-12-22) / phase 4
NOTHING_TO_RETRY = "다시 시도할 요청이 없습니다"
RULE_NOT_FOUND = "허용 규칙을 찾을 수 없습니다"
REDACTED_KEYS = ("hooks", "deny_commands")   # 슈퍼가 아니면 비워 주는 설정(H3) / settings emptied for non-super users


def _cap_detail(e: Exception) -> str:
    """동시 실행 상한 409 문구(4차 H5): 사용자당 · 서버 전체 / the 409 wording of the concurrency caps (per user, server-wide)"""
    cap = e.args[0] if e.args else 0
    if len(e.args) > 1 and e.args[1] == "total":
        return f"서버가 동시에 돌릴 수 있는 세션 수({cap}개)에 닿았습니다. 잠시 뒤 다시 보내 주세요"
    return f"동시 실행 상한({cap}개)에 닿았습니다. 다른 세션이 끝난 뒤 다시 보내 주세요"


def _features() -> dict:
    """기능 깃발(계약 I): 화면은 이 값이 있을 때만 새 요소를 보인다. stream 은 AGENTIC_STREAM 을 따른다. agents · code_run(2026-12-26,
    agents_contract5 H): 에이전트 배포와 코드 실행 체크(서버에 격리 실행이 있을 때만 true)
    Feature flags (contract I): the screen shows new elements only when flagged; stream follows AGENTIC_STREAM. agents and
    code_run (2026-12-26, agents_contract5 H): agent deployment and the code-execution box (true only with an isolated runner)"""
    from app import agents_chat   # 지연 임포트 / lazy import
    # pdf(6차 N): save_pdf 도구를 쓸 수 있다(PyMuPDF 가 있다) / pdf (phase 6 N): the save_pdf tool is available
    # ask · checks · todo(6차 D · C · M): 질문 카드와 답 POST …/questions/{id}, 턴 끝 검사의 check 이벤트, 할 일 목록 todo 이벤트
    # ask, checks, todo (phase 6 D, C, M): the question card with POST …/questions/{id}, the check events, the todo events
    return {"stream": bool(getattr(settings, "AGENTIC_STREAM", True)), "retry": True, "effort": True, "preview": True,
            "rules": True, "agents": True, "code_run": agents_chat.code_available(), "pdf": agentic_docs.pdf_available(),
            "ask": True, "checks": True, "todo": True,
            "file_pick": True,   # 6차 F: 배포 ① 파일 고르기(/api/agents/scan · /suggest · include) / phase 6 F: deploy step 1
            # 6차 L · L2: view_file · ref_view 의 썸네일 · viewed, 메시지에 그림 붙이기(images) / view thumbnails and message images
            "view": True, "attach_images": True,
            "agent_test": True}   # 6차 G: 에이전트 시험 도구 · 채점 표 · /agent / phase 6 G: the agent test tool, score table, /agent


def _sandbox_state() -> dict:
    """설정 응답의 sandbox(계약 I): {available, engine, version, image, reason}. 격리 실행 모듈이 없으면 꺼진 모양
    The settings answer's sandbox (contract I); the switched-off shape when the isolated-runner module is missing"""
    try:
        from app import sandbox   # 지연 임포트(2단계) / lazy import, phase 2
        return dict(sandbox.status())
    except Exception:  # noqa: BLE001 (상태를 못 읽으면 꺼진 것으로 / unreadable means off)
        logger.warning("격리 실행 상태를 읽지 못함", exc_info=True)
        return {"available": False, "engine": "none", "version": "", "image": False, "reason": "격리 실행을 확인하지 못했습니다"}


class SessionIn(BaseModel):
    acting_user_id: str = ""
    folder: str = ""
    title: str = ""
    model: str = ""
    perm_mode: str = ""
    kind: str = "local"                     # local(서버 폴더) | browser(내 컴퓨터 폴더, folder = 이름) / folder = the name
    effort: str = ""                        # 4차: auto | low | medium | high(비면 auto) / phase 4, empty = auto


class SessionPatch(BaseModel):
    acting_user_id: str = ""
    title: str | None = None
    model: str | None = None
    perm_mode: str | None = None
    extra_folders: list[str] | None = None
    connectors: list[str] | None = None     # 2차: 이 세션이 쓰는 MCP 도구 커넥터 id / MCP tool connector ids
    notify: bool | None = None              # 2차: 완료 알림 / completion mail
    effort: str | None = None               # 4차: 생각 깊이(그 모델이 받는 값만) / phase 4: the thinking level the model takes
    browser_folder: str | None = None       # 에이전트 대화(2026-12-26): 연 폴더 이름('' = 떼기) / agent chats: the folder name ('' detaches)


class MessageIn(BaseModel):
    acting_user_id: str = ""
    text: str = ""
    mode: str = "auto"                      # 2차: auto | steer | queue (실행 중일 때만 뜻이 있다 / only matters while running)
    images: list | None = None              # 6차 L2: [{name, mime, b64}] 4장까지 · 한 장 4MB / phase 6 L2: up to four, 4 MB each


class SeenIn(BaseModel):
    acting_user_id: str = ""
    seq: int = 0


class CheckpointIn(BaseModel):
    acting_user_id: str = ""
    label: str = ""


class CommitIn(BaseModel):
    acting_user_id: str = ""
    message: str = ""


class ActIn(BaseModel):
    acting_user_id: str = ""


class DecisionIn(BaseModel):
    acting_user_id: str = ""
    decision: str = ""


class AnswerIn(BaseModel):
    """되묻기의 답(6차 D): choice(선택지 번호, 0부터) 또는 text(직접 쓴 답, 300자까지). 수정 라운드 D13: choice 의 형은 여기서 막지 않고
    agentic_ask.answer_of 가 본다('abc' · 1.5 · [0] 은 422 가 아니라 400)
    An ask_user answer: choice or text. Fix round D13: choice's type is checked by agentic_ask.answer_of, not here (400, not 422)"""
    acting_user_id: str = ""
    choice: Any = None
    text: str | None = None


class SettingsIn(BaseModel):
    acting_user_id: str = ""
    settings: dict = {}


class PickIn(BaseModel):
    acting_user_id: str = ""
    start: str = ""      # 처음 열 폴더(있는 폴더일 때만, 아니면 첫 허용 폴더) / the folder to open first (when it exists)
    title: str = ""      # 창 제목 / the window title


class ToolResultIn(BaseModel):
    """브라우저 실행기의 답(계약 E) / the browser executor's answer"""
    acting_user_id: str = ""
    request_id: str = ""
    ok: bool = False
    result: dict | None = None
    error: str = ""
    code: str = ""


# ────────────────────────────────────────────────────────
# 권한 / permissions
# ────────────────────────────────────────────────────────

def _eff(acting_user_id: str):
    from app.resources_api import _eff as resolve   # 지연 임포트(순환 회피, reports_api 와 같은 방식) / lazy import like reports_api
    return resolve(acting_user_id)


def _is_loopback(host: str) -> bool:
    """127.0.0.0/8 · ::1 · IPv4 대응 IPv6(::ffff:127.x) 만 루프백. 이름(testclient 등)은 아니다 / loopback IPs only, never names"""
    try:
        ip = ipaddress.ip_address(str(host or "").strip())
    except ValueError:
        return False
    if ip.is_loopback:
        return True
    mapped = getattr(ip, "ipv4_mapped", None)
    return bool(mapped is not None and mapped.is_loopback)


def _is_remote(request: Request) -> bool:
    """원격 클라이언트 정책(2026-10-20)을 받는 요청인가: 클라이언트가 루프백이 아니고 AGENTIC_ALLOW_REMOTE 가 꺼져 있다. 원격
    요청은 내 컴퓨터 폴더(browser) 세션만 쓴다(설정 GET 의 remote 도 이 값). AGENTIC_ALLOW_REMOTE=1 이면 늘 False(종전처럼 전부)
    Is this request under the remote-client policy (2026-10-20): a non-loopback client with AGENTIC_ALLOW_REMOTE off. Such
    requests use browser-folder sessions only (settings GET reports it as remote); always False with AGENTIC_ALLOW_REMOTE=1"""
    if settings.AGENTIC_ALLOW_REMOTE:
        return False
    return not _is_loopback(request.client.host if request.client else "")


def identity(acting_user_id: str) -> str:
    """신원 모양 검사 → 소유자 키(비우면 슈퍼, 아니면 숫자만, 그 밖 403). 배포된 에이전트 API(agents_api)도 쓴다
    The identity shape check → the owner key (empty = super, else digits only, anything else 403); agents_api uses it too"""
    owner = (acting_user_id or "").strip()
    if owner and not owner.isdigit():
        raise HTTPException(status_code=403, detail="acting_user_id 는 비우거나(슈퍼) 숫자여야 합니다")
    return owner


def has_agentic(owner: str) -> bool:
    """메뉴 권한 m_agentic 이 있는가(슈퍼 = 있음) / does the owner hold the m_agentic menu permission (super does)"""
    eff = _eff(owner)
    return eff is None or bool((eff.get("menus") or {}).get(MENU_KEY))


def _guard(request: Request, acting_user_id: str) -> str:
    """신원 모양 · 메뉴 권한 m_agentic 검사 → 소유자 키. 원격 여부는 여기서 막지 않고(2026-10-20) 원격에서 막는 자리마다 _is_remote
    로 본다(_session_of · 세션 만들기 · 서버 폴더 고르기 · 설정 PUT)
    The id shape and the m_agentic permission → the owner key. Remote clients are no longer refused here (2026-10-20);
    the places that refuse them check _is_remote (_session_of, session creation, server-folder picking, settings PUT)"""
    owner = identity(acting_user_id)
    if has_agentic(owner):
        return owner
    raise HTTPException(status_code=403, detail="Agentic 모드 권한이 없습니다")


def _require_super(owner: str) -> None:
    """_guard 를 지난 소유자 키가 슈퍼(빈 값)인가 / is the owner key (after _guard) the super admin"""
    if owner or _eff(owner) is not None:
        raise HTTPException(status_code=403, detail="슈퍼관리자 전용 기능입니다")


def _local_only(request: Request, detail: str) -> None:
    """원격 요청이면 403(서버 폴더 고르기 · 설정 바꾸기) / 403 for remote requests (server-folder picking, settings changes)"""
    if _is_remote(request):
        raise HTTPException(status_code=403, detail=detail)


def _owned(sid: str, owner: str) -> dict:
    s = agentic_store.get_session(sid, owner)
    if s is None:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    return s


def _session_of(request: Request, sid: str, acting_user_id: str) -> dict:
    """세션 단위 엔드포인트의 공통 검사: _guard → 소유자(남의 세션 404) → 원격이면 내 컴퓨터 폴더 세션만(아니면 403).
    에이전트 대화(2026-12-26, 계약 D 가드): 소유자면 m_agentic 없이도 통과한다(원격도 된다). 권한이 없는 사람이 남의 · 없는 세션 id 를
    부르면 404(수정 라운드 X7, 있는지 알 수 없다), 자기 Agentic 세션이면 403.
    The shared check of session endpoints: _guard, the owner (404 for others), then browser sessions only for remote requests.
    Agent chats (2026-12-26, contract D guard) pass for their owner without m_agentic (remote too). Without the permission a
    foreign or missing id is 404 (fix round X7, no hint it exists) and an own Agentic session is 403."""
    owner = identity(acting_user_id)
    mine = agentic_store.get_session(sid, owner)
    if mine is not None and agentic_browser.is_agent(mine):
        return mine
    if mine is None and not has_agentic(owner):
        # 수정 라운드 X7: Agentic 권한이 없는 사람이 남의(또는 없는) 세션 id 를 부르면 404(있는지 알 수 없다)
        # Fix round X7: someone without Agentic calling a foreign (or missing) session id gets 404 (no hint it exists)
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    session = _owned(sid, _guard(request, acting_user_id))
    if _is_remote(request) and not agentic_browser.is_browser(session):
        raise HTTPException(status_code=403, detail=REMOTE_SESSION_ONLY)
    return session


def _agent_of(session: dict | None) -> dict | None:
    """세션 응답의 agent(2026-12-26, 계약 D · E): 에이전트 대화 = 그 에이전트 · 판(agents_chat.session_agent), local = 그 폴더의
    .ai365/agent.json 이 가리키는 내 에이전트 {id, name, status, current_version}(없으면 null), browser = null(화면이 묶음을 만들 때 안다)
    The session answer's agent (2026-12-26, contract D and E): agent chats get their agent and version, local sessions my agent
    named by the folder's .ai365/agent.json (else null), browser sessions null (the screen learns it while bundling)"""
    if not session:
        return None
    try:
        from app import agents_chat, agents_store   # 지연 임포트 / lazy imports
        if agentic_browser.is_agent(session):
            return agents_chat.session_agent(session)
        if agentic_browser.is_browser(session):
            return None
        return agents_store.linked_agent(agents_store.read_agent_json(session.get("folder")), session.get("owner") or "")
    except Exception:  # noqa: BLE001 (agent 표시가 세션 응답을 막지 않는다 / the agent view never blocks a session answer)
        logger.warning("세션의 agent 를 만들지 못함 session=%s", session.get("id"), exc_info=True)
        return None


def _sv(session: dict | None) -> dict | None:
    """세션 응답 모양: 세션 dict + agent(위) / the session answer: the session dict plus agent (above)"""
    if session is None:
        return None
    return {**session, "agent": _agent_of(session)}


def _agent_ready(session: dict) -> None:
    """에이전트 대화가 지금 보낼 수 있는가(계약 D): 아니면 409 · 422 / can this agent chat send now (contract D): 409 or 422"""
    from app import agents_chat   # 지연 임포트 / lazy import
    try:
        agents_chat.check_sendable(session)
    except agents_chat.AgentChatError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e


def _check_folder(raw, roots) -> str:
    """있는 절대 경로이고 허용 폴더 안이어야 한다(아니면 422) → 정규화한 경로 / must exist, be absolute and allowed (422)"""
    try:
        real = agentic_store.norm_folder(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if not agentic_exec.inside(real, roots):
        raise HTTPException(status_code=422, detail="허용 폴더 밖입니다. 관리 센터 › Agentic 설정의 허용 폴더 안에서 고르세요")
    return real


def _idle(sid: str) -> None:
    """실행 중이거나 명령을 처리 중이면 409 / 409 while running or processing a command"""
    if agentic_runner.busy(sid):
        raise HTTPException(status_code=409, detail=BUSY_RUN)


def _server_only(session: dict, detail: str = BROWSER_NO_SERVER) -> None:
    """서버 폴더가 필요한 기능: 내 컴퓨터 폴더 세션이면 409 / a feature that needs a server folder: 409 for browser sessions"""
    if agentic_browser.is_browser(session):
        raise HTTPException(status_code=409, detail=detail)


def _git():
    """agentic_git 지연 임포트(없으면 422) / lazily import agentic_git (422 when missing)"""
    try:
        from app import agentic_git
    except ImportError as e:
        raise HTTPException(status_code=422, detail="git 기능을 쓸 수 없습니다") from e
    return agentic_git


async def _repo(folder: str):
    """저장소 확인(스레드) → agentic_git. 저장소가 아니면 422 / check the repository in a thread (422 when it is not one)"""
    git = _git()
    if not await asyncio.to_thread(git.is_repo, folder):
        raise HTTPException(status_code=422, detail=NOT_REPO)
    return git


def _session_path(session: dict, raw: str, inside_folder: bool = False) -> str:
    """요청 경로 → realpath. 허용 폴더(inside_folder 면 세션 폴더) 밖 · 비밀 파일은 403, 잘못된 경로는 422.
    A request path → realpath; outside the allowed folders (the session folder with inside_folder) or a secrets file → 403."""
    try:
        real = agentic_exec.real_target(session["folder"], raw)
    except agentic_exec.ExecError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    roots = [session["folder"]] if inside_folder else agentic_tools.allowed_roots(session, agentic_store.get_settings())
    if not agentic_exec.inside(real, roots):
        raise HTTPException(status_code=403, detail="허용 폴더 밖입니다")
    if os.path.normcase(real) in agentic_exec.PROTECTED_FILES:
        raise HTTPException(status_code=403, detail="이 서버의 비밀 설정 파일은 열 수 없습니다")
    return real


# ────────────────────────────────────────────────────────
# 모델 · 설정 / models and settings
# ────────────────────────────────────────────────────────

@router.get("/models")
def list_models(request: Request, acting_user_id: str = "") -> dict:
    _guard(request, acting_user_id)
    return {"models": [dict(m) for m in agentic_store.MODELS]}


@router.get("/settings")
def get_settings(request: Request, acting_user_id: str = "") -> dict:
    owner = _guard(request, acting_user_id)
    remote = _is_remote(request)
    # folder_picker: 폴더 고르기(pick-folder · browse)가 있다는 표시. 프런트는 이 값이 있을 때만 [찾아보기] 등을 보인다. 원격이면
    # false(서버 폴더 고르기는 원격에서 403). browser_folders(2026-10-20): 내 컴퓨터 폴더 세션(kind=browser)을 받는다는 표시.
    # remote(2026-10-20): 이 요청이 원격 정책을 받는가(서버 폴더 UI 를 숨긴다)
    # features(4차 I): 새 화면 요소의 깃발. 슈퍼가 아니면 hooks · deny_commands 를 비우고 redacted 에 적는다(4차 H3)
    # folder_picker advertises folder picking (pick-folder, browse) and is false for remote requests (403 there);
    # browser_folders advertises browser-folder sessions; remote tells whether the remote policy applies (hide server-folder UI)
    # features (phase 4 I) flags the new screen elements; non-super users get hooks and deny_commands emptied and listed in
    # redacted (phase 4 H3)
    st = agentic_store.get_settings()
    # sandbox(2026-12-26, agents_contract5 I): 관리 센터 Agentic 카드의 '격리 실행' 한 줄 / the 'isolated runner' line of the card
    # shell(6차 A): 서버 폴더 세션의 명령이 도는 셸 "bash" | "cmd"(기동 뒤 한 번 정한다) / the shell server-folder commands run in
    out = {"settings": st, "host": socket.gethostname(), "folder_picker": not remote, "browser_folders": True,
           "remote": remote, "features": _features(), "sandbox": _sandbox_state(), "shell": agentic_exec.shell_info().family}
    if not _is_super(owner):
        for k in REDACTED_KEYS:
            st[k] = []
        out["redacted"] = list(REDACTED_KEYS)
    return out


@router.put("/settings")
def put_settings(request: Request, body: SettingsIn) -> dict:
    _require_super(_guard(request, body.acting_user_id))
    _local_only(request, REMOTE_NO_SETTINGS)   # 설정은 서버 PC 에서만(2026-10-20) / settings change on the server PC only
    try:
        saved = agentic_store.put_settings(body.settings)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"settings": saved, "host": socket.gethostname(), "folder_picker": True, "browser_folders": True,
            "remote": False, "features": _features(), "sandbox": _sandbox_state(), "shell": agentic_exec.shell_info().family}


@router.get("/connectors")
def list_connectors(request: Request, acting_user_id: str = "") -> dict:
    """관리 센터 › API · MCP 연결의 MCP 도구 커넥터 중 켜진 것 ∩ 요청자의 권한 축 p_conn(적대 검토 M2, 슈퍼 '' 는 전부)
    Enabled MCP tool connectors the requester may use on the p_conn axis (adversarial review M2; super '' sees all)"""
    owner = _guard(request, acting_user_id)
    try:
        from app import agentic_mcp
    except ImportError:
        return {"connectors": []}
    allowed = agentic_tools.allowed_connector_ids(owner)
    return {"connectors": [c for c in (agentic_mcp.available() or []) if allowed is None or c.get("id") in allowed]}


# ────────────────────────────────────────────────────────
# 폴더 고르기(2026-10-19) / folder picking
# ────────────────────────────────────────────────────────

def _is_super(owner: str) -> bool:
    """_guard 를 지난 소유자 키가 슈퍼(빈 값)인가. 러너의 /hooks · hook 이벤트 가림과 같은 함수(agentic_tools.is_super, 4차 H3)
    Is the owner key (after _guard) the super admin; the same function the runner's /hooks and hook-event redaction use"""
    return agentic_tools.is_super(owner)


def _picker_python() -> str:
    """폴더 선택 창을 돌릴 파이썬: 저장소 .venv 의 pythonw.exe(콘솔 창이 깜빡이지 않게), 없으면 이 서버의 파이썬
    The Python for the folder window: the repository's .venv pythonw.exe (no console flash), else this server's own"""
    pyw = REPO_ROOT / ".venv" / "Scripts" / "pythonw.exe"
    return str(pyw) if pyw.is_file() else sys.executable


def _pick_start(raw: str, roots: list[str]) -> str:
    """처음 열 폴더: 요청의 start 가 있는 절대 경로 폴더면 그것, 아니면 첫 허용 폴더(있는 것), 없으면 ''
    The folder to open first: the requested start when it is an existing absolute folder, else the first existing allowed one"""
    s = (raw or "").strip()
    if s and "\x00" not in s and os.path.isabs(s) and os.path.isdir(s):
        return os.path.realpath(s)
    for r in roots or []:
        if r and os.path.isdir(r):
            return os.path.realpath(r)
    return ""


def _run_picker(start: str, title: str) -> str | None:
    """자식 프로세스(app.agentic_pick)로 폴더 선택 창 → 고른 경로('' = 취소). 띄우지 못했거나(종료 코드 ≠ 0 · 출력을 못 읽음 ·
    실행 실패) 시간 초과면 None. 자식 환경에서는 비밀 변수를 뺀다. 끝나면(성공 · 실패 · 시간 초과 모두) 잠금을 푼다.
    Run the folder window in a child process (app.agentic_pick) → the chosen path ('' = cancelled); None when it could not
    run (exit code ≠ 0, unreadable output, launch failure) or timed out. Secrets are kept out of the child's environment.
    The lock is released when the child is over, whatever the outcome."""
    try:
        cmd = [_picker_python(), "-m", "app.agentic_pick", start, title]
        try:
            r = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, timeout=PICK_TIMEOUT_SEC,
                               creationflags=agentic_exec._NO_WINDOW, env=agentic_exec._child_env())
        except subprocess.TimeoutExpired:
            logger.warning("Agentic 폴더 선택 창 시간 초과(%s초)", PICK_TIMEOUT_SEC)
            return None
        except OSError:
            logger.warning("Agentic 폴더 선택 창을 시작하지 못함", exc_info=True)
            return None
        if r.returncode != 0:
            err = (r.stderr or b"").decode("utf-8", "replace").strip()[-500:]
            logger.warning("Agentic 폴더 선택 창 실패 exit=%s %s", r.returncode, err)
            return None
        try:
            lines = [ln for ln in (r.stdout or b"").decode("utf-8", "replace").splitlines() if ln.strip()]
            path = json.loads(lines[-1])["path"]
        except (IndexError, ValueError, KeyError, TypeError):
            logger.warning("Agentic 폴더 선택 창의 출력을 읽지 못함")
            return None
        return path.strip() if isinstance(path, str) else None
    finally:
        _PICK_LOCK.release()


@router.post("/pick-folder")
async def pick_folder(request: Request, body: PickIn) -> dict:
    """서버 PC 에 폴더 선택 창을 띄우고 고를 때까지 기다린다(최대 10분) → {path, cancelled: false, allowed} 또는
    {cancelled: true}. 한 번에 하나(열려 있으면 409). 창을 띄울 수 없거나 시간 초과면 503, 원격 요청(AGENTIC_ALLOW_REMOTE)도
    창이 서버 화면에 뜨므로 503 이다(프런트가 앱 안 탐색기로 넘어간다). allowed = 설정의 허용 폴더 안인가. 원격 정책(2026-10-20,
    AGENTIC_ALLOW_REMOTE 꺼짐)의 원격 요청은 403 이다.
    Show a folder window on the server PC and wait for the choice (10 minutes at most) → {path, cancelled: false, allowed}
    or {cancelled: true}. One at a time (409 while one is open). 503 when the window cannot open or times out, and for
    remote requests (AGENTIC_ALLOW_REMOTE) too since the window would open on the server's screen (the front end then
    falls back to the in-app explorer). allowed = whether the path is inside the configured allowed folders. Remote
    requests under the remote policy (2026-10-20, AGENTIC_ALLOW_REMOTE off) get 403."""
    _guard(request, body.acting_user_id)
    _local_only(request, REMOTE_NO_PICK)   # 원격 정책(2026-10-20): 서버 폴더는 고를 수 없다 / remote policy: no server folders
    if not _is_loopback(request.client.host if request.client else ""):   # AGENTIC_ALLOW_REMOTE=1 의 원격 / remote with the flag
        raise HTTPException(status_code=503, detail=PICK_UNAVAILABLE)
    roots = agentic_store.get_settings()["allowed_folders"]
    start = _pick_start(body.start, roots)
    title = re.sub(r"\s+", " ", body.title or "").strip()[:PICK_TITLE_MAX] or PICK_TITLE
    if not _PICK_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail=PICK_BUSY)
    # 잠금은 자식이 끝날 때 스레드가 푼다(요청이 끊겨도 창이 열려 있는 동안은 409) / the thread releases it when the child ends
    path = await asyncio.to_thread(_run_picker, start, title)
    if path is None:
        raise HTTPException(status_code=503, detail=PICK_UNAVAILABLE)
    if not path:
        return {"cancelled": True}
    real = os.path.realpath(path)
    return {"path": real, "cancelled": False, "allowed": agentic_exec.inside(real, roots)}


def _drives() -> list[str]:
    """드라이브 루트(Windows = C:\\ 등, 그 밖 = /) / drive roots (C:\\ and so on on Windows, / elsewhere)"""
    if os.name != "nt":
        return ["/"]
    lister = getattr(os, "listdrives", None)   # 3.12+
    if lister is not None:
        try:
            return list(lister())
        except OSError:
            pass
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:  # noqa: BLE001
        return []
    return [f"{chr(65 + i)}:\\" for i in range(26) if mask >> i & 1]


def _named(path: str) -> dict:
    """{name, path}: 이름 = 마지막 조각(드라이브 루트는 경로 그대로) / the last segment as the name (a drive root keeps its path)"""
    return {"name": os.path.basename(path.rstrip("\\/")) or path, "path": path}


def _hidden(entry: os.DirEntry) -> bool:
    """숨김 · 시스템 폴더인가(Windows = 파일 속성, 그 밖 = 점으로 시작) / hidden or system (attributes on Windows, a dot elsewhere)"""
    if os.name == "nt":
        attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
        return bool(attrs & _HIDDEN_ATTRS)
    return entry.name.startswith(".")


def _subfolders(real: str) -> tuple[list[dict], bool]:
    """하위 폴더만(숨김 · 시스템 · .git · node_modules 빼고), 이름순, 500개 상한 → (목록, 잘렸나)
    Subfolders only (no hidden, system, .git or node_modules), by name, capped at 500 → (rows, truncated)"""
    rows = []
    with os.scandir(real) as it:
        for e in it:
            if e.name in BROWSE_SKIP:
                continue
            try:
                if not e.is_dir() or _hidden(e):
                    continue
            except OSError:
                continue
            rows.append({"name": e.name, "path": os.path.join(real, e.name)})
    rows.sort(key=lambda x: (x["name"].casefold(), x["name"]))
    return rows[:BROWSE_MAX], len(rows) > BROWSE_MAX


def _home_root(real: str, roots: list[str]) -> str:
    """real 을 품은 허용 폴더 중 가장 깊은 것(없으면 '') / the deepest allowed folder holding real ('' when none)"""
    best = ""
    for r in roots or []:
        if r and agentic_exec.inside(real, [r]):
            rr = os.path.realpath(r)
            if len(rr) > len(best):
                best = rr
    return best


def _crumbs(real: str, sup: bool, roots: list[str]) -> list[dict]:
    """경로 줄 조각 [{name, path}]: 슈퍼는 드라이브 루트부터, 아니면 품은 허용 폴더부터
    Breadcrumb pieces: from the drive root for the super admin, else from the allowed folder that holds the path"""
    base = "" if sup else _home_root(real, roots)
    if not base:
        anchor = Path(real).anchor
        base = anchor or real
    out = [_named(base)]
    try:
        rel = os.path.relpath(real, base) if os.path.normcase(real) != os.path.normcase(base) else "."
    except ValueError:   # 다른 드라이브(일어나지 않아야 한다) / another drive (should not happen)
        return [_named(real)]
    cur = base
    for part in ([] if rel == "." else Path(rel).parts):
        cur = os.path.join(cur, part)
        out.append({"name": part, "path": cur})
    return out


def _browse_parent(real: str, sup: bool, roots: list[str]) -> str:
    """[위로] 갈 곳: 상위 폴더(슈퍼가 아니면 허용 폴더 안일 때만), 드라이브 루트 · 허용 폴더 맨 위면 ''(처음 목록)
    Where [Up] goes: the parent (inside the allowed folders unless super); '' (the top list) at a drive root or an allowed root"""
    parent = os.path.dirname(real)
    if not parent or os.path.normcase(parent) == os.path.normcase(real):
        return ""
    if not sup and not agentic_exec.inside(parent, roots):
        return ""
    return parent


@router.get("/browse")
def browse(request: Request, acting_user_id: str = "", path: str = "") -> dict:
    """앱 안 탐색기: path 가 비면 허용 폴더 목록(슈퍼는 drives 도), 있으면 그 폴더의 하위 폴더(슈퍼가 아니면 허용 폴더 안만,
    밖은 403 · 없음 404 · 파일 422). 응답 = {path, parent, entries, truncated, crumbs, allowed}(처음 목록은 roots · drives).
    The in-app explorer: an empty path lists the allowed folders (plus drives for the super admin); a path lists its
    subfolders (non-super users stay inside the allowed folders: outside 403, missing 404, a file 422). The answer is
    {path, parent, entries, truncated, crumbs, allowed} (the top list adds roots and drives).
    원격 정책(2026-10-20): 원격 요청은 403 / the remote policy: 403 for remote requests."""
    owner = _guard(request, acting_user_id)
    _local_only(request, REMOTE_NO_PICK)
    sup = _is_super(owner)
    configured = agentic_store.get_settings()["allowed_folders"]
    roots = [os.path.realpath(r) for r in configured if r and os.path.isdir(r)]
    raw = (path or "").strip()
    if not raw:
        out = {"path": "", "parent": "", "roots": roots, "entries": [_named(r) for r in roots], "truncated": False,
               "crumbs": [], "allowed": False}
        if sup:
            out["drives"] = [_named(d) for d in _drives()]
        return out
    if "\x00" in raw or not os.path.isabs(raw):
        raise HTTPException(status_code=422, detail="절대 경로가 아닙니다")
    real = os.path.realpath(raw)
    if not sup and not agentic_exec.inside(real, configured):   # 있는지보다 먼저(밖의 존재를 알리지 않는다) / before existence
        raise HTTPException(status_code=403, detail="허용 폴더 밖입니다")
    if not os.path.exists(real):
        raise HTTPException(status_code=404, detail="폴더가 없습니다")
    if not os.path.isdir(real):
        raise HTTPException(status_code=422, detail="폴더가 아닙니다")
    try:
        entries, truncated = _subfolders(real)
    except OSError as e:
        raise HTTPException(status_code=422, detail=f"폴더를 읽지 못했습니다: {e.strerror or e}") from e
    return {"path": real, "parent": _browse_parent(real, sup, configured), "entries": entries, "truncated": truncated,
            "crumbs": _crumbs(real, sup, configured), "allowed": agentic_exec.inside(real, configured)}


# ────────────────────────────────────────────────────────
# 세션 / sessions
# ────────────────────────────────────────────────────────

@router.get("/sessions")
def list_sessions(request: Request, acting_user_id: str = "") -> dict:
    """소유자의 세션 목록(가벼운 모양). 원격 요청이면 내 컴퓨터 폴더 세션만. 에이전트 대화(kind agent)는 싣지 않는다(2026-12-26, 계약 A,
    AI Agent 화면의 GET /api/agents/{id}/chats 가 보인다)
    The owner's sessions; browser ones only when remote. Agent chats (kind agent) are left out (2026-12-26, contract A; the AI
    Agent screen lists them through GET /api/agents/{id}/chats)"""
    owner = _guard(request, acting_user_id)
    remote = _is_remote(request)
    return {"sessions": [agentic_store.light(s) for s in agentic_store.list_sessions(owner)
                         if not agentic_browser.is_agent(s) and (not remote or agentic_browser.is_browser(s))]}


@router.post("/sessions")
def create_session(request: Request, body: SessionIn) -> dict:
    """세션 만들기. kind=local(기본, 빈 값도) = 허용 폴더 안의 서버 폴더, kind=browser = 내 컴퓨터 폴더(folder = 폴더 이름, 허용
    폴더 검사 없음, 이름 검증 실패는 422). 그 밖의 kind 는 422. 원격 요청은 browser 만(local 은 403, 2026-10-20).
    Create a session: kind=local (the default, empty too) = a server folder inside the allowed folders; kind=browser = a
    folder on my computer (folder = its name, no allowed-folder check, a bad name is 422); any other kind is 422. Remote
    requests may create browser sessions only (local is 403, 2026-10-20)."""
    owner = _guard(request, body.acting_user_id)
    kind = (body.kind or "local").strip().lower()
    if kind not in agentic_store.KINDS:
        raise HTTPException(status_code=422, detail="kind 는 local 또는 browser")
    if kind != "browser" and _is_remote(request):   # 원격 정책(2026-10-20) / the remote policy
        raise HTTPException(status_code=403, detail=REMOTE_CREATE_ONLY)
    if kind == "browser":
        folder = body.folder
    else:
        folder = _check_folder(body.folder, agentic_store.get_settings()["allowed_folders"])
    try:
        session = agentic_store.create_session(owner, folder, body.title, body.model, body.perm_mode, kind=kind,
                                               effort=(body.effort or "").strip().lower())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"session": _sv(session)}


@router.get("/sessions/{sid}")
def get_session(request: Request, sid: str, acting_user_id: str = "") -> dict:
    session = _session_of(request, sid, acting_user_id)
    if agentic_browser.is_browser(session):   # 서버에 폴더가 없다(에이전트 대화도) / the folder is not on the server (agent chats too)
        return {"session": _sv(session), "git": {"repo": False, "browser": True}}
    return {"session": _sv(session), "git": agentic_exec.git_info(session["folder"])}


AGENT_PATCH_ONLY = "에이전트 대화에서는 바꿀 수 없습니다: {field}"
AGENT_NO_FOLDER = "이 에이전트는 폴더를 쓰지 않습니다"
FOLDER_AGENT_ONLY = "폴더 붙이기는 에이전트 대화에서만 쓸 수 있습니다"


def _patch_agent(sid: str, session: dict, body: SessionPatch) -> dict:
    """에이전트 대화의 PATCH(2026-12-26, 계약 D): title 과 browser_folder(폴더 이름 붙이기, '' = 떼기)만. 그 밖의 필드는 422, 폴더를
    쓰지 않는 에이전트는 422, 실행 중에 폴더를 바꾸면 409.
    PATCH of an agent chat (2026-12-26, contract D): title and browser_folder only (attach a folder name, '' detaches). Other
    fields are 422, an agent without a folder is 422, changing the folder while running is 409."""
    for field in ("model", "perm_mode", "extra_folders", "connectors", "notify", "effort"):
        if getattr(body, field) is not None:
            raise HTTPException(status_code=422, detail=AGENT_PATCH_ONLY.format(field=field))
    fields: dict = {}
    if body.title is not None:
        title = body.title.strip()[:agentic_store.MAX_TITLE]
        if not title:
            raise HTTPException(status_code=422, detail="제목이 비어 있습니다")
        fields["title"] = title
    if body.browser_folder is not None:
        from app import agents_chat   # 지연 임포트 / lazy import
        m = agents_chat.manifest_of(session) or {}
        if not ((m.get("tools") or {}).get("files")) or m.get("folder") == "none":
            raise HTTPException(status_code=422, detail=AGENT_NO_FOLDER)
        if agentic_runner.busy(sid):
            raise HTTPException(status_code=409, detail=BUSY_RUN)
        name = body.browser_folder
        if name.strip():
            try:
                name = agentic_store.browser_folder_name(name)
            except ValueError as e:
                raise HTTPException(status_code=422, detail=str(e)) from e
        else:
            name = ""
        fields["folder"] = name
    if fields:
        session = agentic_store.update_session(sid, **fields)
    return {"session": _sv(session)}


@router.patch("/sessions/{sid}")
def patch_session(request: Request, sid: str, body: SessionPatch) -> dict:
    session = _session_of(request, sid, body.acting_user_id)
    if agentic_browser.is_agent(session):   # 에이전트 대화(2026-12-26) / agent chats
        return _patch_agent(sid, session, body)
    if body.browser_folder is not None:
        raise HTTPException(status_code=422, detail=FOLDER_AGENT_ONLY)
    fields: dict = {}
    if body.title is not None:
        title = body.title.strip()[:agentic_store.MAX_TITLE]
        if not title:
            raise HTTPException(status_code=422, detail="제목이 비어 있습니다")
        fields["title"] = title
    if body.model is not None:
        if body.model not in agentic_store.MODEL_IDS:
            raise HTTPException(status_code=422, detail=f"모델은 {', '.join(agentic_store.MODEL_IDS)} 중 하나입니다")
        fields["model"] = body.model
    # 생각 깊이(4차 E): 모르는 값 · 그 모델이 받지 않는 값은 422. 모델만 바꿨는데 지금 값을 새 모델이 받지 않으면 auto 로
    # Effort (phase 4 E): unknown values and values the model does not take are 422; a model change alone resets an
    # unsupported current effort to auto
    model = fields.get("model", session["model"])
    if body.effort is not None:
        effort = body.effort.strip().lower()
        if effort not in agentic_store.EFFORTS:
            raise HTTPException(status_code=422, detail=agentic_store.EFFORT_UNKNOWN)
        if not agentic_store.effort_ok(model, effort):
            raise HTTPException(status_code=422, detail=agentic_store.EFFORT_UNSUPPORTED)
        fields["effort"] = effort
    elif "model" in fields and not agentic_store.effort_ok(model, str(session.get("effort") or "auto")):
        fields["effort"] = "auto"
    if body.perm_mode is not None and body.perm_mode not in agentic_store.PERM_MODES:
        raise HTTPException(status_code=422, detail="권한 모드는 auto · ask · plan 중 하나입니다")
    if body.extra_folders is not None and agentic_browser.is_browser(session):
        if body.extra_folders:   # 빈 목록은 그대로([]) 둔다 / an empty list keeps []
            raise HTTPException(status_code=422, detail=BROWSER_NO_EXTRA)
    elif body.extra_folders is not None:
        if len(body.extra_folders) > agentic_store.MAX_FOLDERS:
            raise HTTPException(status_code=422, detail=f"추가 폴더는 {agentic_store.MAX_FOLDERS}개까지입니다")
        roots = agentic_store.get_settings()["allowed_folders"]
        fields["extra_folders"] = agentic_store.dedupe_folders([_check_folder(p, roots) for p in body.extra_folders])
    if body.connectors is not None:
        fields["connectors"] = _check_connectors(body.connectors, session["owner"])
    if body.notify is not None:
        fields["notify"] = bool(body.notify)
    if fields:
        session = agentic_store.update_session(sid, **fields)
    if body.perm_mode is not None:   # plan 으로 들어가면 prev_perm 에 이전 모드 / entering plan keeps the previous mode
        session = agentic_store.set_perm_mode(sid, body.perm_mode)
    return {"session": _sv(session)}


def _check_connectors(raw: list, owner: str) -> list[str]:
    """있는(켜진) MCP 도구 커넥터 id 이고 소유자가 권한 축 p_conn 으로 쓸 수 있는 것만(중복 제거 · 20개 상한), 아니면 422
    Existing (enabled) MCP tool connector ids the owner may use on the p_conn axis only (deduped, 20 max), else 422"""
    ids: list[str] = []
    for c in raw:
        cid = str(c or "").strip()
        if cid and cid not in ids:
            ids.append(cid)
    if len(ids) > agentic_store.MAX_CONNECTORS:
        raise HTTPException(status_code=422, detail=f"연결 도구는 {agentic_store.MAX_CONNECTORS}개까지입니다")
    if not ids:
        return []
    try:
        from app import agentic_mcp
    except ImportError as e:
        raise HTTPException(status_code=422, detail="연결 도구(MCP)를 쓸 수 없습니다") from e
    missing = [cid for cid in ids if agentic_mcp.get(cid) is None]
    if missing:
        raise HTTPException(status_code=422, detail=f"없는 연결 도구입니다: {', '.join(missing)}")
    allowed = agentic_tools.allowed_connector_ids(owner)
    denied = [cid for cid in ids if allowed is not None and cid not in allowed]
    if denied:
        raise HTTPException(status_code=422, detail=f"권한이 없는 연결 도구입니다: {', '.join(denied)}")
    return ids


@router.delete("/sessions/{sid}")
async def delete_session(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """세션 삭제(실행 중이면 중단) + 체크포인트 ref 정리. 주의: 체크포인트 커밋 객체는 ref 를 지운 뒤에도 git gc 전까지 .git/objects 에
    남고, ref 가 있는 동안에는 clone --mirror · push --mirror 로 함께 나갈 수 있다(적대 검토 L5).
    Delete a session (stopping it first) and drop its checkpoint refs. Note: checkpoint commit objects stay in
    .git/objects until git gc after the refs go, and while the refs exist a clone --mirror or push --mirror carries them."""
    session = _session_of(request, sid, acting_user_id)
    await drop_session(session)
    return {"ok": True}


async def drop_session(session: dict) -> None:
    """세션 하나를 끝내고 지운다(세션 삭제 API · 에이전트 삭제가 같이 쓴다): 브라우저 요청 실패 → 중단 → 구독 닫기 → 명령 종료 → 행 삭제 →
    체크포인트 ref 정리(서버 폴더만) → 격리 실행 방 정리(에이전트 대화, 2단계)
    End and delete one session (shared by the session DELETE and agent deletion): fail browser requests, stop, close streams,
    kill commands, delete the rows, drop checkpoint refs (server folders only), remove the sandbox room (agent chats, phase 2)"""
    sid = session["id"]
    browser = agentic_browser.is_browser(session)
    if browser:   # 기다리던 브라우저 요청을 먼저 실패로 / pending browser requests fail first
        agentic_browser.cancel(sid, "세션이 삭제되었습니다")
    await agentic_runner.stop(sid)   # 실행 중이면 먼저 중단 / stop first when running
    agentic_runner.forget(sid)
    await asyncio.to_thread(agentic_exec.kill_session_tasks, sid)
    agentic_store.delete_session(sid)
    if not browser:   # 내 컴퓨터 폴더에는 체크포인트 ref 가 없다 / browser folders have no checkpoint refs
        await asyncio.to_thread(_drop_refs, session["folder"], sid)   # 체크포인트 ref 정리(2차) / drop the checkpoint refs
    if agentic_browser.is_agent(session):   # 격리 실행 방(2단계) · 본 주소 기억(X3) / the sandbox room and the seen URLs
        try:
            from app import agents_chat, sandbox   # 지연 임포트 / lazy import
            agents_chat.forget_urls(sid)
            await asyncio.to_thread(sandbox.remove, sid)
        except Exception:  # noqa: BLE001 (정리 실패는 로그만 / cleanup failures are only logged)
            logger.warning("격리 실행 방 정리 실패 session=%s", sid, exc_info=True)


def _drop_refs(folder: str, sid: str) -> None:
    """세션의 체크포인트 ref 를 지운다(git 이 없거나 실패하면 로그만) / drop the session's checkpoint refs, logging failures"""
    try:
        from app import agentic_git
        if os.path.exists(os.path.join(folder, ".git")):
            agentic_git.drop_refs(folder, sid)
    except Exception:  # noqa: BLE001
        logger.warning("Agentic 체크포인트 ref 정리 실패 session=%s", sid, exc_info=True)


class _CappedBody(APIRoute):
    """본문 크기를 먼저 본다(6차 2A 수정 fix2a 낮음): Content-Length 가 MESSAGE_BODY_MAX 를 넘으면 읽기 전에 413, 길이가 없으면(chunked)
    상한까지만 읽고 넘으면 413 / check the body size first (phase 6 stage-2A fix): a Content-Length over MESSAGE_BODY_MAX gets 413
    before anything is read; without a length (chunked) at most the cap is read, then 413"""

    def get_route_handler(self):
        inner = super().get_route_handler()

        async def handler(request: Request):
            size = request.headers.get("content-length")
            if size is not None:
                if not size.strip().isdigit():
                    raise HTTPException(status_code=400, detail="Content-Length 가 올바르지 않습니다")
                if int(size) > MESSAGE_BODY_MAX:
                    raise HTTPException(status_code=413, detail=BODY_TOO_BIG)
            else:
                parts, total = [], 0
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > MESSAGE_BODY_MAX:
                        raise HTTPException(status_code=413, detail=BODY_TOO_BIG)
                    parts.append(chunk)
                request._body = b"".join(parts)   # FastAPI 가 다시 읽지 않고 이것을 쓴다 / FastAPI reuses it
            return await inner(request)
        return handler


async def post_message(request: Request, sid: str, body: MessageIn) -> dict:
    """메시지 → 턴 시작 · 스티어링 · 대기 큐(mode), 또는 슬래시 명령(실행 중이면 409) / a message, or a slash command"""
    session = _session_of(request, sid, body.acting_user_id)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="메시지가 비어 있습니다")
    if len(text) > MAX_MESSAGE:
        raise HTTPException(status_code=422, detail=f"메시지가 너무 깁니다(최대 {MAX_MESSAGE:,}자)")
    mode = (body.mode or "auto").strip().lower()
    if mode not in MODES:
        raise HTTPException(status_code=422, detail="mode 는 auto · steer · queue 중 하나입니다")
    if agentic_browser.is_agent(session):   # 내려졌거나 지워졌으면 409, 폴더가 꼭 필요한데 없으면 422(계약 D) / contract D
        _agent_ready(session)
    images = None
    try:
        cmd = agentic_runner.match_command(session, text)
        if cmd is not None:
            if body.images:   # 6차 L2: 명령에는 그림을 싣지 않는다(화면도 보내지 않는다) / no images with a command
                raise HTTPException(status_code=422, detail=agentic_runner.IMAGES_NO_COMMAND)
            if agentic_runner.is_running(sid):
                raise HTTPException(status_code=409, detail=BUSY_COMMAND)
            out = await agentic_runner.run_command(sid, cmd[0], cmd[1], text)
            return {"command": out["command"], "queued": bool(out.get("queued")), "steered": False,
                    "session": _sv(out.get("session") or agentic_store.get_session(sid))}
        if body.images:
            # 붙인 그림(6차 L2): 검사 · 긴 변 1,600px 로 줄이기(따로 띄운 프로세스) · 썸네일, 블로킹이라 스레드에서. 틀리면 422
            # Attached images (phase 6 L2): checked, shrunk to 1,600 px (in a separate process) and thumbnailed in a thread; 422 when wrong
            images = await asyncio.to_thread(agentic_runner.prepare_images, body.images)
        out = agentic_runner.start_turn(sid, text, mode, images=images)
    except agentic_runner.TooManySessions as e:
        raise HTTPException(status_code=409, detail=_cap_detail(e)) from e
    except agentic_runner.Busy as e:
        raise HTTPException(status_code=409, detail=BUSY_PROCESSING if not agentic_runner.is_running(sid) else BUSY_COMMAND) from e
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    # answered(2B 수정 라운드 D13) = 기다리던 질문에 그 글을 답으로 넣었으면 그 question_id / the question the text answered, if any
    return {"queued": bool(out.get("queued")), "steered": bool(out.get("steered")), "answered": str(out.get("answered") or ""),
            "session": _sv(agentic_store.get_session(sid))}


# 본문 상한 경로 클래스로 등록(같은 자리, 데코레이터 대신, 2A 수정) / registered with the body-cap route class (same place, stage-2A fix)
router.add_api_route("/sessions/{sid}/messages", post_message, methods=["POST"], route_class_override=_CappedBody)


@router.post("/sessions/{sid}/retry")
async def retry_turn(request: Request, sid: str, body: ActIn) -> dict:
    """마지막 턴 다시 시도(4차 C) → {"session"}. 실행 · 명령 처리 중이면 409, 다시 시도할 요청이 없으면(마지막 턴이 답을 냈거나
    retryable 끝맺음이 아님) 422 '다시 시도할 요청이 없습니다', 동시 실행 상한이면 409. 새 user 이벤트 = {text, retry_of}.
    Retry the last turn (phase 4 C) → {"session"}; 409 while running or processing, 422 without a retryable last turn, 409 at a
    concurrency cap. The new user event is {text, retry_of}."""
    session = _session_of(request, sid, body.acting_user_id)
    if agentic_runner.busy(sid):
        raise HTTPException(status_code=409, detail=BUSY_RUN)
    if agentic_browser.is_agent(session):   # 에이전트 대화: 보낼 수 있을 때만(계약 D) / agent chats: only when sendable
        _agent_ready(session)
    try:
        agentic_runner.start_retry(sid)
    except agentic_runner.NothingToRetry as e:
        raise HTTPException(status_code=422, detail=NOTHING_TO_RETRY) from e
    except agentic_runner.TooManySessions as e:
        raise HTTPException(status_code=409, detail=_cap_detail(e)) from e
    except agentic_runner.Busy as e:
        raise HTTPException(status_code=409, detail=BUSY_RUN) from e
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"session": _sv(agentic_store.get_session(sid))}


@router.delete("/sessions/{sid}/rules/{rule_id}")
def delete_rule(request: Request, sid: str, rule_id: str, acting_user_id: str = "") -> dict:
    """'이 세션에서 항상 허용' 규칙 취소(4차 H4) → {"session"}. 없는 id 는 404. 실행 중에도 된다(다음 판정부터 적용)
    Cancel an always-allow rule (phase 4 H4) → {"session"}; an unknown id is 404; fine while running (applies from the next check)"""
    _session_of(request, sid, acting_user_id)
    try:
        session = agentic_store.delete_rule(sid, rule_id)
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    if session is None:
        raise HTTPException(status_code=404, detail=RULE_NOT_FOUND)
    return {"session": _sv(session)}


@router.post("/sessions/{sid}/stop")
async def stop_session(request: Request, sid: str, body: ActIn) -> dict:
    _session_of(request, sid, body.acting_user_id)
    await agentic_runner.stop(sid)
    return {"session": _sv(agentic_store.get_session(sid))}


@router.post("/sessions/{sid}/approvals/{aid}")
async def decide_approval(request: Request, sid: str, aid: str, body: DecisionIn) -> dict:
    _session_of(request, sid, body.acting_user_id)
    try:
        agentic_runner.decide(sid, aid, body.decision)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except agentic_runner.NotPending as e:
        raise HTTPException(status_code=409, detail="대기 중인 승인이 아닙니다(없거나 이미 결정됨)") from e
    return {"session": _sv(agentic_store.get_session(sid))}


@router.post("/sessions/{sid}/questions/{qid}")
async def answer_question(request: Request, sid: str, qid: str, body: AnswerIn) -> dict:
    """되묻기의 답(6차 D, 계약 덧붙임 2-1) → {"session"}. 본문 {acting_user_id, choice} 또는 {acting_user_id, text}. 답은 같은 question_id 의
    question 이벤트로 다시 나가고 기다리던 턴이 이어 간다. 없는 질문 404, 이미 답했거나 닫힌 질문 409, 답이 비었거나 번호 · 글이 틀리면 400.
    An ask_user answer (phase 6 D, addendum 2 item 1) → {"session"}; the body is {acting_user_id, choice} or {acting_user_id,
    text}. The answer goes out as a question event under the same question_id and the waiting turn goes on. 404 for an unknown
    question, 409 when already answered or closed, 400 for an empty answer or a bad index or text."""
    _session_of(request, sid, body.acting_user_id)
    try:
        agentic_runner.answer_question(sid, qid, choice=body.choice, text=body.text)
    except agentic_runner.QuestionGone as e:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다") from e
    except agentic_runner.NotPending as e:
        raise HTTPException(status_code=409, detail="이미 답했거나 닫힌 질문입니다") from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    return {"session": _sv(agentic_store.get_session(sid))}


# ────────────────────────────────────────────────────────
# 이벤트 · 스트림 / events and the stream
# ────────────────────────────────────────────────────────

@router.get("/sessions/{sid}/events")
def list_events(request: Request, sid: str, acting_user_id: str = "", after: int = 0, limit: int = 500) -> dict:
    session = _session_of(request, sid, acting_user_id)
    events = agentic_store.list_events(sid, max(0, after), max(1, min(MAX_EVENTS_PAGE, limit)))
    return {"events": events, "last_seq": session["last_seq"]}


@router.get("/sessions/{sid}/stream")
async def stream(request: Request, sid: str, acting_user_id: str = "", after: int = 0,
                 last_event_id: str | None = Header(default=None)) -> EventSourceResponse:
    """SSE: after 이후를 DB 에서 재생하고 라이브로 잇는다(id = seq). 15초마다 ping, 클라이언트가 끊으면 구독 해제.
    브라우저 EventSource 가 스스로 다시 붙을 때 보내는 Last-Event-ID 가 after 보다 크면 그 뒤부터 잇는다.
    SSE: replay from the DB after `after`, then live (id = seq); a ping every 15 s; a client disconnect unsubscribes.
    When the browser's EventSource reconnects by itself, a Last-Event-ID beyond `after` wins.
    내 컴퓨터 폴더(2026-10-20): 라이브 구간의 transient 이벤트는 seq 검사 없이 event: tool_request(data = payload JSON, id 없음)로
    보낸다. DB 에 없으니 재생 구간에는 없다(다시 붙은 화면은 GET …/tool-requests 로 받는다).
    4차(2026-12-22, 계약 A3): transient 이벤트는 자기 kind 를 SSE event 이름으로 보낸다(tool_request · delta, id 없음). 재생 뒤 흘리는
    라운드가 돌고 있으면 event: delta {rid, text: 지금까지 전체, snapshot: true} 를 한 번 보내고(글이 아직 없으면 text "" = 그 rid 의 임시
    글 비우기, 보강), 그 snapshot 에 이미 든 대기 조각(재생 중에 쌓인 delta)은 건너뛴다.
    Browser folders (2026-10-20): live transient events go out as event: tool_request (data = the payload JSON, no id)
    without the seq check; they are not in the DB, so a replay never has them (a reconnecting screen uses GET …/tool-requests).
    Phase 4 (2026-12-22, contract A3): a transient event goes out under its own kind as the SSE event name (tool_request,
    delta; no id). After the replay, while a stream round runs, one event: delta {rid, text: everything so far, snapshot: true}
    goes out (text "" before the first piece, which clears that rid's temporary text; follow-up), and queued pieces that
    snapshot already holds (deltas gathered during the replay) are skipped."""
    _session_of(request, sid, acting_user_id)
    resume = int(last_event_id) if (last_event_id or "").strip().isdigit() else 0
    start = max(0, int(after or 0), resume)

    async def gen():
        q = agentic_runner.subscribe(sid)   # 먼저 등록하고 재생한다. 겹치는 이벤트는 seq 로 거른다 / register, then replay; dedupe by seq
        last = start
        try:
            while True:
                page = agentic_store.list_events(sid, last, REPLAY_PAGE)
                for ev in page:
                    last = ev["seq"]
                    yield {"id": str(ev["seq"]), "data": json.dumps(ev, ensure_ascii=False)}
                if len(page) < REPLAY_PAGE:
                    break
            # 늦게 붙은 화면: 지금 흘리는 글 한 번(4차 A3). mark 까지의 delta 는 snapshot 에 들어 있다(둘 다 루프 스레드에서 같은 순간)
            # A late screen gets the text streamed so far once (phase 4 A3); deltas up to mark are inside it (same loop-thread moment)
            mark = agentic_runner.delta_mark()
            snap = agentic_runner.live_delta(sid)
            if snap:
                yield {"event": "delta", "data": json.dumps({**snap, "snapshot": True}, ensure_ascii=False)}
            while True:
                ev = await q.get()
                if ev is agentic_runner.CLOSE:
                    return
                if ev.get("transient"):   # DB 밖 이벤트(seq 없음): 브라우저 실행기 요청 · 답 조각 / outside the DB (no seq)
                    kind = str(ev.get("kind") or "tool_request")
                    if kind == "delta" and int(ev.get("n") or 0) <= mark:
                        continue   # 재생 중에 쌓였고 snapshot 에 이미 들었다 / gathered during the replay, already in the snapshot
                    yield {"event": kind, "data": json.dumps(ev.get("payload") or {}, ensure_ascii=False)}
                    continue
                if ev["seq"] <= last:
                    continue
                last = ev["seq"]
                yield {"id": str(ev["seq"]), "data": json.dumps(ev, ensure_ascii=False)}
        finally:
            agentic_runner.unsubscribe(sid, q)

    return EventSourceResponse(gen(), ping=PING_SEC)


# ────────────────────────────────────────────────────────
# 내 컴퓨터 폴더: 브라우저 실행기(2026-10-20) / folders on my computer: the browser executor
# ────────────────────────────────────────────────────────

@router.post("/sessions/{sid}/tool-results")
async def tool_results(request: Request, sid: str, body: ToolResultIn) -> dict:
    """브라우저 실행기의 답(소유자만) → 200 {accepted: true}. 모르는 요청 · 다른 세션의 요청은 404, 이미 끝난 요청(다른 탭이 먼저
    답함 · 시간 초과 · 취소)은 409. 루프 스레드에서 답을 넣어 워커 스레드를 깨운다.
    The browser executor's answer (owner only) → 200 {accepted: true}; an unknown request or another session's is 404,
    one already over (another tab answered first, a timeout, a cancel) is 409. Runs on the loop thread and wakes the worker."""
    _session_of(request, sid, body.acting_user_id)
    out = agentic_browser.resolve(sid, body.request_id, bool(body.ok), body.result, body.error or "", body.code or "")
    if out == "unknown":
        raise HTTPException(status_code=404, detail="대기 중인 요청이 아닙니다")
    if out == "done":
        raise HTTPException(status_code=409, detail="이미 끝난 요청입니다")
    return {"accepted": True}


@router.get("/sessions/{sid}/tool-requests")
def tool_requests(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """아직 답하지 않은 브라우저 요청 [{request_id, op, args, ts}] (새로고침 · 다른 탭 보완) / pending browser requests"""
    _session_of(request, sid, acting_user_id)
    return {"requests": agentic_browser.pending(sid)}


def _files_agent_user(owner: str) -> bool:
    """이 사람에게 사용자 폴더를 쓰는 판(tools.files · folder ≠ none)의 에이전트 대화가 있는가(R17) / does this person have an agent
    chat on a version that uses the user's folder (R17)"""
    from app import agents_store   # 지연 임포트 / lazy import
    for aid, n in agentic_store.agent_chat_versions(owner):
        m = (agents_store.get_version(aid, n) or {}).get("manifest") or {}
        if (m.get("tools") or {}).get("files") and m.get("folder") != "none":
            return True
    return False


def _extract_text(name: str, data: bytes, cap: int) -> tuple[str, bool, str]:
    """문서 → (글, 잘렸나, 실패 이유). agentic_docs 의 추출을 따로 띄운 프로세스에서(6차 B: read_file · ref_read 와 같은 추출기)
    A document → (text, truncated, failure reason), extracted by agentic_docs in a separate process (phase 6 B: read_file's
    and ref_read's extractor)"""
    try:
        text, cut = agentic_docs.extract_text_safe(data=data, name=name, max_chars=cap)
        return text, cut, ""
    except agentic_docs.DocError as e:
        return "", False, str(e)


@router.post("/extract")
async def extract(request: Request, file: UploadFile = File(...), acting_user_id: str = Form("")) -> dict:
    """문서(pdf · docx · pptx · xlsx) 본문 뽑기(multipart: file + acting_user_id): 내 컴퓨터 폴더의 문서를 브라우저가 올려 read 의
    본문으로 쓴다. 저장하지 않는다. 20MB 초과 413, 그 밖의 확장자 422. → {text(상한 READ_MAX_CHARS × 4), chars(= len(text)),
    truncated}. 글자를 뽑지 못한 문서(그림 · 암호 · 깨진 파일)는 200 + text "".
    Extract a document's text (pdf, docx, pptx, xlsx; multipart file + acting_user_id): the browser uploads a document
    from the local folder to use as the read body. Nothing is stored. Over 20 MB is 413, other extensions 422. Returns
    {text (capped at READ_MAX_CHARS × 4), chars (= len(text)), truncated}; a document without extractable text (images,
    a password, a broken file) is 200 with text "".
    2026-12-26: m_agentic 이 없어도 사용자 폴더를 쓰는 판(tools.files)의 에이전트 대화가 있는 사람은 쓴다(AI Agent 화면이 같은 브라우저
    실행기를 쓴다; 수정 라운드 R17: 화면은 세션 id 를 보내지 않으므로 사람 기준으로 본다).
    2026-12-26: people with an agent chat on a version that uses the user's folder (tools.files) may use it without m_agentic (the
    AI Agent screen shares the browser executor; fix round R17: the screen sends no session id, so the check is per person)."""
    owner = identity(acting_user_id)
    if not has_agentic(owner) and not _files_agent_user(owner):
        raise HTTPException(status_code=403, detail="Agentic 모드 권한이 없습니다")
    try:
        declared = int(request.headers.get("content-length") or 0)
    except ValueError:
        declared = 0
    if declared > EXTRACT_MAX_BYTES + 1024 * 1024:   # 본문을 다 받기 전에 거절 / refuse before reading the body
        raise HTTPException(status_code=413, detail=f"파일이 너무 큽니다(최대 {EXTRACT_MAX_BYTES // (1024 * 1024)}MB)")
    name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in EXTRACT_EXTS:
        raise HTTPException(status_code=422, detail="지원하지 않는 문서 형식")
    data = await file.read(EXTRACT_MAX_BYTES + 1)
    if len(data) > EXTRACT_MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"파일이 너무 큽니다(최대 {EXTRACT_MAX_BYTES // (1024 * 1024)}MB)")
    cap = agentic_exec.READ_MAX_CHARS * 4
    text, truncated, error = await asyncio.to_thread(_extract_text, name, data, cap)
    text = str(text or "")
    truncated = truncated or len(text) > cap
    text = text[:cap]
    if error:   # 글을 못 뽑았다: 종전처럼 200 + 빈 글, 이유를 덧붙인다 / no text: 200 with empty text as before, plus the reason
        return {"text": "", "chars": 0, "truncated": False, "error": error}
    return {"text": text, "chars": len(text), "truncated": truncated}


# ────────────────────────────────────────────────────────
# 파일 · 작업 / files and tasks
# ────────────────────────────────────────────────────────

@router.get("/sessions/{sid}/files")
def files(request: Request, sid: str, acting_user_id: str = "", path: str = "") -> dict:
    """폴더면 항목 목록, 파일이면 본문 미리보기(이진은 binary=true). 허용 폴더 밖은 403.
    A folder lists its entries; a file returns a text preview (binary=true for binaries). Outside the allowed folders: 403.
    내 컴퓨터 폴더 세션은 409(브라우저가 핸들에서 직접 읽는다) / 409 for browser sessions (the browser reads its handle)."""
    session = _session_of(request, sid, acting_user_id)
    _server_only(session, BROWSER_NO_FILES)
    ex = agentic_tools.make_executor(session, agentic_store.get_settings())
    try:
        real = ex.resolve(path or None)
    except agentic_exec.OutsideError as e:
        raise HTTPException(status_code=403, detail="허용 폴더 밖입니다") from e
    except agentic_exec.ExecError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if not os.path.exists(real):
        raise HTTPException(status_code=404, detail="파일이나 폴더가 없습니다")
    if os.path.isdir(real):
        try:
            listing = ex.list_dir(real)
        except agentic_exec.ExecError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        return {"kind": "dir", "path": real, "rel": listing["rel"], "entries": listing["entries"],
                "truncated": listing["truncated"]}
    if real and os.path.normcase(real) in agentic_exec.PROTECTED_FILES:
        raise HTTPException(status_code=403, detail="이 서버의 비밀 설정 파일은 열 수 없습니다")
    try:
        view = agentic_exec.read_preview(real, FILE_VIEW_BYTES, FILE_VIEW_CHARS)
    except OSError as e:
        raise HTTPException(status_code=422, detail=f"파일을 읽지 못했습니다: {e}") from e
    return {"kind": "file", "path": real, "rel": ex.rel(real), **view}


@router.get("/sessions/{sid}/tasks")
def list_tasks(request: Request, sid: str, acting_user_id: str = "") -> dict:
    _session_of(request, sid, acting_user_id)
    return {"tasks": agentic_store.list_tasks(sid)}


@router.get("/sessions/{sid}/tasks/{tid}")
def get_task(request: Request, sid: str, tid: str, acting_user_id: str = "") -> dict:
    _session_of(request, sid, acting_user_id)
    task = agentic_store.get_task(tid, sid)
    if task is None:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다")
    live = agentic_exec.live_task(tid)   # 도는 중이면 메모리의 최신 출력 / the freshest output while running
    if live is not None:
        task["output"] = live["output"]
    return {"task": task}


# ────────────────────────────────────────────────────────
# 2차: 명령 · 화면이 본 seq / phase 2: commands and the seen seq
# ────────────────────────────────────────────────────────

@router.get("/sessions/{sid}/commands")
def list_commands(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """슬래시 팝업 목록: 내장 + 폴더 · 전역 명령 + 스킬(이름순, 내장 먼저). 내 컴퓨터 폴더 세션은 전역만(폴더 인자 None)
    The slash popup list: built-ins, folder and global commands, skills (by name, built-ins first); global only for a
    browser-folder session (folder None)"""
    session = _session_of(request, sid, acting_user_id)
    if agentic_browser.is_agent(session):   # 에이전트 대화에는 슬래시 명령이 없다(계약 D) / agent chats have no slash commands
        return {"commands": []}
    try:
        from app import agentic_commands
    except ImportError:
        return {"commands": []}
    rows = agentic_commands.list_all(agentic_browser.server_folder(session), agentic_store.get_settings(),
                                     len(session.get("connectors") or []))
    return {"commands": list(rows or [])}


@router.post("/sessions/{sid}/seen")
def mark_seen(request: Request, sid: str, body: SeenIn) -> dict:
    """화면이 본 seq(last_seq 상한, 뒤로 가지 않는다) → 사이드바 미확인 점 / the seen seq for the sidebar's unseen dot"""
    _session_of(request, sid, body.acting_user_id)
    return {"session": _sv(agentic_store.mark_seen(sid, body.seq))}


# ────────────────────────────────────────────────────────
# 2차: 체크포인트 / phase 2: checkpoints
# ────────────────────────────────────────────────────────

@router.get("/sessions/{sid}/checkpoints")
def list_checkpoints(request: Request, sid: str, acting_user_id: str = "") -> dict:
    _session_of(request, sid, acting_user_id)
    return {"checkpoints": agentic_store.list_checkpoints(sid)}


@router.post("/sessions/{sid}/checkpoints")
async def create_checkpoint(request: Request, sid: str, body: CheckpointIn) -> dict:
    """수동 체크포인트(실행 중 409 · 저장소가 아니면 422 · 내 컴퓨터 폴더 409). checkpoint create 이벤트(seq 없음) / a manual checkpoint"""
    _server_only(_session_of(request, sid, body.acting_user_id))
    _idle(sid)
    label = (body.label or "").strip()[:120] or agentic_runner.CHECKPOINT_MANUAL_LABEL
    try:
        cp = await agentic_runner.make_checkpoint(sid, label)
    except agentic_runner.NotRepo as e:
        raise HTTPException(status_code=422, detail=str(e) or NOT_REPO) from e
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    except Exception as e:  # noqa: BLE001 (git 오류는 사람이 읽는 한 줄로 / git errors as one readable line)
        raise HTTPException(status_code=422, detail=f"체크포인트를 만들지 못했습니다: {str(e)[:300]}") from e
    return {"checkpoint": cp}


@router.post("/sessions/{sid}/checkpoints/{cid}/restore")
async def restore_checkpoint(request: Request, sid: str, cid: str, body: ActIn) -> dict:
    """체크포인트로 되돌리기(실행 중 409). 되돌리기 전 지금 상태를 자동 저장하고 checkpoint restore 이벤트를 쓴다.
    Restore a checkpoint (409 while running); the current state is saved first, then a checkpoint restore event.
    내 컴퓨터 폴더 세션은 409 / 409 for browser sessions."""
    _server_only(_session_of(request, sid, body.acting_user_id))
    _idle(sid)
    if agentic_store.get_checkpoint(cid, sid) is None:
        raise HTTPException(status_code=404, detail="체크포인트를 찾을 수 없습니다")
    try:
        cp = await agentic_runner.restore_checkpoint(sid, cid)
    except agentic_runner.BackgroundBusy as e:   # L7
        raise HTTPException(status_code=409, detail=str(e)) from e
    except agentic_runner.NotRepo as e:
        raise HTTPException(status_code=422, detail=str(e) or NOT_REPO) from e
    except agentic_runner.SafetySaveError as e:   # L2: 안전 저장이 없으면 되돌리지 않았다 / nothing restored
        raise HTTPException(status_code=422, detail=str(e)) from e
    except agentic_runner.RestoreError as e:   # L2: 일부만 되돌렸을 수 있다 → 안전 저장 id 를 싣는다 / carries the safety id
        return JSONResponse(status_code=422, content={"detail": str(e), "safety_checkpoint_id": e.safety_id})
    except agentic_store.SessionGone as e:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다") from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"되돌리지 못했습니다: {str(e)[:300]}") from e
    if cp is None:
        raise HTTPException(status_code=404, detail="체크포인트를 찾을 수 없습니다")
    return {"checkpoint": cp, "session": _sv(agentic_store.get_session(sid))}


# ────────────────────────────────────────────────────────
# 2차: 산출물 / phase 2: outputs
# ────────────────────────────────────────────────────────

@router.get("/sessions/{sid}/outputs")
def list_outputs(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """세션이 만들거나 고친 파일(write_file · edit_file, 서브에이전트 포함). 내 컴퓨터 폴더 세션의 행은 path = '<이름>/<상대 경로>',
    exists = true(서버는 그 컴퓨터를 볼 수 없다)
    Files the session created or modified (subagents included); a browser session's rows have path '<name>/<relative>'
    and exists = true (the server cannot look at that computer)"""
    session = _session_of(request, sid, acting_user_id)
    browser = agentic_browser.is_browser(session)
    ex = agentic_tools.make_executor(session, agentic_store.get_settings())
    out = []
    for o in agentic_store.list_outputs(sid):
        out.append({"path": o["path"], "rel": ex.rel(o["path"]), "kind": o["kind"], "bytes": o["bytes"], "ts": o["ts"],
                    "exists": True if browser else os.path.isfile(o["path"])})
    return {"outputs": out}


@router.get("/sessions/{sid}/outputs/download")
def download_output(request: Request, sid: str, acting_user_id: str = "", path: str = ""):
    """산출물 내려받기(attachment). 그 세션의 agentic_outputs 에 있는 경로만(realpath 비교, 이진도 된다) 내려 주고 그 밖은 404
    (적대 검토 H2: 허용 폴더 안 아무 파일이나 원본 바이트로 나가지 않게). 비밀 파일 403, 파일이 없으면 404.
    Download an output (attachment): only paths recorded in this session's agentic_outputs (realpath compare, binaries
    included); anything else is 404 (adversarial review H2: no arbitrary file inside the allowed folders goes out as raw
    bytes). The secrets file is 403; a missing file is 404. 내 컴퓨터 폴더 세션은 409 / 409 for browser sessions."""
    session = _session_of(request, sid, acting_user_id)
    _server_only(session, BROWSER_NO_DOWNLOAD)
    if not (path or "").strip():
        raise HTTPException(status_code=422, detail="path 가 필요합니다")
    try:
        real = agentic_exec.real_target(session["folder"], path)
    except agentic_exec.ExecError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if os.path.normcase(real) in agentic_exec.PROTECTED_FILES:
        raise HTTPException(status_code=403, detail="이 서버의 비밀 설정 파일은 열 수 없습니다")
    recorded = {os.path.normcase(os.path.realpath(o["path"])) for o in agentic_store.list_outputs(sid)}
    if os.path.normcase(real) not in recorded:
        raise HTTPException(status_code=404, detail="이 세션의 산출물이 아닙니다")
    if not os.path.isfile(real):
        raise HTTPException(status_code=404, detail="파일이 없습니다")
    return FileResponse(real, filename=os.path.basename(real))


# ────────────────────────────────────────────────────────
# 2차: git 변경 · 커밋 / phase 2: git changes and commits
# ────────────────────────────────────────────────────────

def _latest_checkpoint(sid: str) -> dict | None:
    cps = agentic_store.list_checkpoints(sid)
    return cps[0] if cps else None


@router.get("/sessions/{sid}/changes")
async def changes(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """작업 폴더의 git 변경(HEAD 대비). 저장소가 아니면 repo=false · files=[], 내 컴퓨터 폴더 세션은 409 / git changes against HEAD"""
    session = _session_of(request, sid, acting_user_id)
    _server_only(session)
    empty = {"repo": False, "branch": None, "files": [], "added": 0, "removed": 0, "count": 0, "truncated": False,
             "last_checkpoint": _latest_checkpoint(sid)}
    try:
        from app import agentic_git
    except ImportError:
        return empty
    if not await asyncio.to_thread(agentic_git.is_repo, session["folder"]):
        return empty
    try:
        st = await asyncio.to_thread(agentic_git.status, session["folder"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"변경 사항을 읽지 못했습니다: {str(e)[:300]}") from e
    return {"repo": True, "branch": st.get("branch"), "files": list(st.get("files") or []),
            "added": int(st.get("added") or 0), "removed": int(st.get("removed") or 0),
            "count": int(st.get("count") if st.get("count") is not None else len(st.get("files") or [])),
            "truncated": bool(st.get("truncated")), "last_checkpoint": _latest_checkpoint(sid)}


@router.get("/sessions/{sid}/changes/diff")
async def change_diff(request: Request, sid: str, acting_user_id: str = "", path: str = "") -> dict:
    """파일 하나의 diff(HEAD 대비, 추적 안 된 파일은 전체가 + 줄). 세션 폴더 밖 · 비밀 파일 403, 내 컴퓨터 폴더 409 / one file's diff"""
    session = _session_of(request, sid, acting_user_id)
    _server_only(session)
    if not (path or "").strip():
        raise HTTPException(status_code=422, detail="path 가 필요합니다")
    real = _session_path(session, path, inside_folder=True)
    # git 에는 저장소 기준 낱말 경로를 준다(링크를 푼 경로는 안 바깥 검사에만) / git gets the lexical repo path
    try:
        rel = os.path.relpath(os.path.normpath(os.path.join(session["folder"], path.strip())), session["folder"])
    except ValueError:
        rel = ".."
    if rel.startswith(".."):
        rel = os.path.relpath(real, session["folder"])
    git = await _repo(session["folder"])
    try:
        d = await asyncio.to_thread(git.diff, session["folder"], rel.replace("\\", "/"))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"diff 를 읽지 못했습니다: {str(e)[:300]}") from e
    return {"path": d.get("path") or rel.replace("\\", "/"), "status": d.get("status") or "", "unified": d.get("unified") or "",
            "binary": bool(d.get("binary")), "truncated": bool(d.get("truncated"))}


@router.post("/sessions/{sid}/commit")
async def commit(request: Request, sid: str, body: CommitIn) -> dict:
    """git 커밋(add -A + commit). 실행 중 · 내 컴퓨터 폴더 409, 빈 메시지 · 변경 없음 · 저장소 아님 422 / commit everything"""
    session = _session_of(request, sid, body.acting_user_id)
    _server_only(session)
    _idle(sid)
    if agentic_runner.bg_busy(sid):   # L7: background 명령이 도는 동안은 커밋하지 않는다 / no commit while one runs
        raise HTTPException(status_code=409, detail=agentic_runner.BG_BUSY)
    message = (body.message or "").strip()
    if not message:
        raise HTTPException(status_code=422, detail="커밋 메시지가 비어 있습니다")
    git = await _repo(session["folder"])
    try:
        res = await asyncio.to_thread(git.commit, session["folder"], message)
    except Exception as e:  # noqa: BLE001 (GitError = 변경 없음 등 / GitError, e.g. nothing to commit)
        raise HTTPException(status_code=422, detail=str(e)[:300] or "커밋하지 못했습니다") from e
    return {"ok": True, "commit": str(res.get("commit") or ""), "files": int(res.get("files") or 0), "message": message}


@router.get("/sessions/{sid}/commit/suggest")
async def commit_suggest(request: Request, sid: str, acting_user_id: str = "") -> dict:
    """커밋 메시지 제안(경량 모델, 실패하면 규칙 문장, 내 컴퓨터 폴더 409) / a commit message suggestion (lite model, rule fallback)"""
    session = _session_of(request, sid, acting_user_id)
    _server_only(session)
    git = await _repo(session["folder"])
    try:
        res = await asyncio.to_thread(git.suggest_message, session["folder"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"제안을 만들지 못했습니다: {str(e)[:300]}") from e
    return {"message": str(res.get("message") or ""), "files": int(res.get("files") or 0)}
