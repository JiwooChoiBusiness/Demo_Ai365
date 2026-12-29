"""배포된 에이전트 API(2026-12-26, prefix /api/agents, 계약 agents_contract5 C · D · H). 모든 요청에 acting_user_id.

권한(권한 축 · 역할 · 승인 절차는 만들지 않는다, 사용자 결정): 신원 모양은 agentic_api.identity(비우면 슈퍼, 아니면 숫자, 그 밖 403).
- 묶음 만들기 · 파일 올리기 · 양식 제안 · 써 보기 · 배포 = Agentic 을 쓸 수 있는 사람(m_agentic, 슈퍼 포함). 다시 올리기(published) ·
  되돌리기도 m_agentic 이 있어야 한다.
- 고치기 · 되돌리기 · 내리기 · 지우기는 만든 사람만(남의 것 403 '만든 사람만 바꿀 수 있습니다', Agentic 권한 문구보다 먼저, 수정 라운드 X7).
  목록 · 보기 · 대화는 누구나(내려진 · 써 보기만 한 에이전트는 만든 사람에게만 보인다, 남에게는 404. 단 내 대화가 남아 있으면 목록의 closed
  와 카드만의 보기 200, X6).
- 원격 클라이언트(4차 원격 정책)도 모두 쓴다. 단 서버 폴더(local) 세션에서 묶음 만들기는 원격에서 403(서버 폴더를 읽는 일)이고, 원격
  요청은 서버 폴더에 .ai365/agent.json 을 적지 않는다.
흐름: POST /bundles(local = 서버가 폴더를 복사, browser = 빈 임시 묶음) → PUT /bundles/{id}/files(브라우저가 파일을 하나씩) → GET
/bundles/{id}(넣은 파일 · 거른 파일, X2) → POST /draft(양식 제안) → POST /preview(써 보기 판 n = 0 + 써 보기 대화) → POST /deploy(새 판
n = 최대 + 1, published). 대화는 POST /{id}/chats.
오류: 없는 것 404, 남의 것 403, 형식 422, 쓸 수 없는 에이전트 409, 판 파일을 쓰다 실패 409(방금 만든 에이전트 행은 되돌린다, X7),
대화 수 상한 409(R6), 임시 묶음 상한 409(R16)(한국어 detail).
6차 F(2026-12-27, 넣을 파일 고르기): 배포 ① 단계. POST /scan(local 세션을 복사하지 않고 훑기 + 추천 + 시험 결과 + 한도, 권한 · 소유자 ·
원격 규칙은 /bundles 와 같다) · POST /suggest(browser 세션: 화면이 훑은 경로와 지시문 · 스킬 글로 같은 규칙의 추천) → ② POST /bundles 에
include(local: 고른 파일만, 없으면 종전처럼 전부). 써 보기 · 배포 뒤 local 폴더의 .ai365/agent.json 에 include 를 적는다. 깃발 file_pick.
"""
# Deployed-agent API (2026-12-26, prefix /api/agents, contract agents_contract5 C, D and H). Every request carries acting_user_id.
# Permissions (no permission axes, roles or approval flows, per the user's decision): the identity shape goes through
# agentic_api.identity (empty = super, else digits, anything else 403).
# - Bundling, uploading, form suggestions, previews and deployments need Agentic (m_agentic, super included); so do
#   re-publishing (published) and rollbacks.
# - Changing, rolling back, unpublishing and deleting belong to the creator (403 '만든 사람만 바꿀 수 있습니다' for others, checked
#   before the Agentic message, fix round X7). Listing, viewing and chatting are open to everyone (unpublished and preview-only
#   agents are visible to their creator only, 404 for others, except that my remaining chats give a closed card in the list and a
#   card-only view, X6).
# - Remote clients (the phase-4 remote policy) may use all of it, except bundling a server-folder (local) session (403 remote:
#   it reads a server folder); remote requests never write .ai365/agent.json into a server folder.
# Flow: POST /bundles (local: the server copies the folder; browser: an empty staging bundle) → PUT /bundles/{id}/files (the
# browser uploads files one by one) → GET /bundles/{id} (included and skipped files, X2) → POST /draft (the suggested form) →
# POST /preview (preview version n = 0 and a preview chat) → POST /deploy (new version n = max + 1, published). Chats: POST
# /{id}/chats.
# Errors: missing 404, someone else's 403, shape 422, an agent that cannot be used now 409, a failed version file write 409 (a
# just-created agent row is rolled back, X7), the chat-count cap 409 (R6), the staging cap 409 (R16) (Korean details).
# Phase 6 F (2026-12-27, choosing the files): step 1 of a deploy. POST /scan (walk a local session without copying, with the
# suggestion, the test result and the limits; permissions, ownership and the remote rule as in /bundles) and POST /suggest
# (browser sessions: the same rule over the paths and the instruction and skill texts the screen walked) → step 2 POST /bundles
# with include (local: only the chosen files; without it everything, as before). Preview and deploy write include into the
# local folder's .ai365/agent.json. Flag file_pick.

import asyncio
import difflib
import json
import logging
import os
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app import agentic_api, agentic_browser, agentic_exec, agentic_store, agentic_tools, agents_chat, agents_store, llm
from app import settings as app_settings

logger = logging.getLogger("ai365.agents")

router = APIRouter(prefix="/api/agents", tags=["agents"])

NOT_FOUND = "에이전트를 찾을 수 없습니다"
NOT_MINE = "만든 사람만 바꿀 수 있습니다"
NO_AGENTIC = "Agentic 모드 권한이 없습니다"
BUNDLE_GONE = "묶음을 찾을 수 없습니다(1시간이 지났거나 이미 배포했습니다)"
SESSION_GONE = "세션을 찾을 수 없습니다"
REMOTE_NO_LOCAL = "원격에서는 서버 폴더 세션을 묶을 수 없습니다"
REMOTE_NO_SCAN = "원격에서는 서버 폴더 세션을 살펴볼 수 없습니다"          # 6차 F / phase 6 F
SCAN_BROWSER = "내 컴퓨터 폴더 세션은 화면이 폴더를 살펴봅니다"           # 6차 F: browser 는 /suggest / phase 6 F: browsers use /suggest
NO_FOLDER = "세션 폴더가 없습니다"
SUGGEST_PATHS = "paths 는 파일 경로(글) 목록입니다"
SUGGEST_TOO_MANY = "파일이 너무 많습니다(최대 {n}개)"
SUGGEST_TEXTS = "texts 는 {경로: 글} 객체입니다"
NO_AGENT_BUNDLE = "에이전트 대화는 묶을 수 없습니다"
LOCAL_NO_PUT = "서버 폴더 묶음에는 파일을 올릴 수 없습니다"
UNAVAILABLE = agents_chat.UNAVAILABLE
NO_PREVIEW = "써 보기 판이 없습니다"
PREVIEW_OWNER = "써 보기는 만든 사람만 할 수 있습니다"
NO_VERSION = "그 판이 없습니다"
NOTHING_DEPLOYED = "배포한 판이 없습니다. 먼저 배포하세요"
DATA_FOLDER = "서버의 데이터 폴더는 에이전트로 묶을 수 없습니다"
FILE_WRITE_FAILED = "파일을 쓰는 중 문제가 생겼습니다. 잠시 뒤 다시 시도하세요"   # X7
TOO_MANY_CHATS = "에이전트 대화가 {cap}개에 닿았습니다. 가장 오래된 대화를 지운 뒤 다시 만드세요"   # R6
STATUS_VALUES = ("published", "unpublished")
SUGGEST_INPUT_MAX = 6000          # 제안에 넣는 지시문 글자 / instruction chars fed to the suggestion
NOTE_DIFF_MAX = 3000              # 변경 메모에 넣는 지시문 diff / instruction diff fed to the note
SUGGEST_SYSTEM = (
    "너는 사내 AI 에이전트의 배포 양식을 채우는 도우미다. 주어진 지시문 · 파일 목록 · 스킬 이름을 보고 JSON 객체 하나만 답한다. "
    "모양: {\"name\": 에이전트 이름(40자 안), \"description\": 한 줄 설명(200자 안), \"buttons\": [{\"label\": 버튼 이름(20자 안), "
    "\"prompt\": 버튼을 누르면 보낼 구체적인 요청}], \"tools\": {\"web\": 웹 검색 · 웹 페이지가 필요하면 true, \"files\": 사용자 "
    "컴퓨터 폴더의 파일을 읽거나 써야 하면 true}, \"folder\": \"none\" | \"optional\" | \"required\"}. "
    "버튼은 지시문이 하는 일을 사용자가 바로 시작할 수 있는 요청으로 3~5개 만든다(지시문이 짧아 그만큼 없으면 있는 만큼만). "
    "folder 는 지시문이 사용자의 파일(사용자가 가진 문서 · 폴더)을 읽거나 고치라고 분명히 말할 때만 \"required\", 사용자 파일을 다룰 수도 "
    "있지만 꼭은 아니거나 애매하면 \"optional\", 사용자 파일이 필요 없으면 \"none\" 이다. "
    "지시문에 없는 기능을 지어내지 않는다. 글은 한국어로 쓴다.")
NOTE_SYSTEM = ("너는 배포 변경 메모를 쓰는 도우미다. 주어진 파일 변경과 지시문 차이를 보고 무엇이 바뀌었는지 한국어 한 줄(60자 안)로만 "
               "답한다. 따옴표나 머리말 없이 한 줄만.")


class BundleIn(BaseModel):
    acting_user_id: str = ""
    session_id: str = ""
    include: Any = None             # 6차 F: 고른 파일 목록(local 만, 없으면 전부). 모양은 손으로 본다(한국어 422) / phase 6 F: the
    #                                 chosen files (local only; all when missing), checked by hand for Korean 422s


class ScanIn(BaseModel):
    acting_user_id: str = ""
    session_id: str = ""


class SuggestIn(BaseModel):
    acting_user_id: str = ""
    paths: Any = None
    texts: Any = None
    include: Any = None


class DraftIn(BaseModel):
    acting_user_id: str = ""
    bundle_id: str = ""
    agent_id: str | None = None


class ShipIn(BaseModel):
    acting_user_id: str = ""
    bundle_id: str = ""
    manifest: dict | None = None
    note: str | None = None
    agent_id: str | None = None


class RollbackIn(BaseModel):
    acting_user_id: str = ""
    n: int | None = None


class StatusIn(BaseModel):
    acting_user_id: str = ""
    status: str = ""


class ChatIn(BaseModel):
    acting_user_id: str = ""
    preview: bool = False


# ────────────────────────────────────────────────────────
# 권한 · 보기 / permissions and views
# ────────────────────────────────────────────────────────

def _who(acting_user_id: str) -> str:
    return agentic_api.identity(acting_user_id)


def _need_agentic(owner: str) -> None:
    if not agentic_api.has_agentic(owner):
        raise HTTPException(status_code=403, detail=NO_AGENTIC)


def _creator(acting_user_id: str) -> str:
    """만들고 배포하는 사람: m_agentic(슈퍼 포함), 아니면 403 / the person who builds and deploys: m_agentic or 403"""
    owner = _who(acting_user_id)
    _need_agentic(owner)
    return owner


def _visible(agent: dict, viewer: str) -> bool:
    return agent["status"] == "published" or agent["owner"] == viewer


def _mine_or_403(agent_id: str, owner: str) -> dict:
    ag = agents_store.get_agent(agent_id)
    if ag is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if ag["owner"] != owner:
        raise HTTPException(status_code=403, detail=NOT_MINE)
    return ag


def _shown_manifest(ag: dict) -> dict:
    """카드 · 보기의 manifest: 지금 판(없으면 써 보기 판) / the current version's manifest (the preview's when none)"""
    v = agents_store.get_version(ag["id"], ag["current_version"]) if ag["current_version"] else None
    if v is None:
        v = agents_store.get_version(ag["id"], 0)
    return (v or {}).get("manifest") or {"name": ag["name"], "description": ag["description"], "buttons": [],
                                         "tools": {"web": False, "files": False, "connectors": [], "code": False},
                                         "folder": "none", "model": "", "effort": "auto"}


def _card(ag: dict, viewer: str, names: dict | None = None) -> dict:
    """카드(계약 C): {id, name, description, owner_name, mine, status, version, updated, buttons: n, folder, tools: {web, files,
    connectors: n, code}} / the card shape of contract C"""
    m = _shown_manifest(ag)
    tools = m.get("tools") or {}
    owner_name = (names or {}).get(ag["owner"]) if names is not None else None
    return {"id": ag["id"], "name": ag["name"], "description": ag["description"],
            "owner_name": owner_name or agents_store.owner_name(ag["owner"]), "mine": ag["owner"] == viewer,
            "status": ag["status"], "version": ag["current_version"], "updated": ag["updated"],
            "buttons": len(m.get("buttons") or []), "folder": m.get("folder") or "none",
            "tools": {"web": bool(tools.get("web")), "files": bool(tools.get("files")),
                      "connectors": len(tools.get("connectors") or []), "code": bool(tools.get("code"))}}


def _closed_card(ag: dict, viewer: str, names: dict | None = None) -> dict:
    """지금은 쓸 수 없지만 내 대화가 남은 에이전트의 카드(X6): status 'unpublished', mine false / a closed agent's card (X6)"""
    return {**_card(ag, viewer, names), "status": "unpublished", "mine": False}


def _full(ag: dict, viewer: str) -> dict:
    """card + manifest(계약 C 의 GET /{id} · preview · deploy · rollback · status 응답) / card plus manifest"""
    return {**_card(ag, viewer), "manifest": _shown_manifest(ag)}


def _names() -> dict:
    """신원 키 → 표시 이름(목록 하나에 한 번 읽는다) / identity key → display name, read once per list"""
    out = {"": agents_store.owner_name("")}
    try:
        from app import access   # 지연 임포트 / lazy import
        for m in access.list_members():
            if m.get("no") is not None and m.get("name"):
                out[str(m["no"])] = str(m["name"])
    except Exception:  # noqa: BLE001 (이름을 못 읽으면 owner_name 이 한 명씩 / one by one when the list fails)
        logger.warning("구성원 이름을 읽지 못함", exc_info=True)
    return out


def features() -> dict:
    """깃발(계약 H): agents 는 늘 true, code_run 은 서버에 격리 실행이 있을 때만, file_pick(6차 F: /scan · /suggest · include)은 늘 true
    Flags: agents always, code_run with a runner, file_pick (phase 6 F: /scan, /suggest and include) always"""
    # ask · checks · todo(6차 D · C · M, 2B): 에이전트 대화의 질문 카드 · 턴 끝 검사 줄 · 할 일 목록 / the agent chat's question card,
    # check rows and to-do list (phase 6 D, C, M)
    # view · attach_images(6차 L · L2, 2A): view_file · ref_view 썸네일, 메시지에 그림 붙이기 / view thumbnails and attaching images
    # agent_test(6차 G): 배포 대화 상자의 시험 결과 줄(scan 의 test_result) / the deploy dialog's test line (scan's test_result)
    return {"agents": True, "code_run": agents_chat.code_available(), "file_pick": True, "ask": True, "checks": True, "todo": True,
            "view": True, "attach_images": True, "agent_test": True}


def _bundle(bundle_id: str, owner: str) -> dict:
    """임시 묶음 meta(그 묶음의 잠금 안에서 읽는다, 수정 라운드 R4) / the staging meta, read under the bundle's lock (fix round R4)"""
    meta = agents_store.get_staging_locked(bundle_id, owner)
    if meta is None:
        raise HTTPException(status_code=404, detail=BUNDLE_GONE)
    return meta


def _manifest(raw, owner: str) -> dict:
    try:
        return agents_store.normalize_manifest(raw, owner, strict=True)
    except agents_store.ManifestError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


def _chat_connectors(m: dict, user: str) -> list[str]:
    """대화가 쓰는 연결 도구: manifest 의 것 ∩ 쓰는 사람의 권한 축 p_conn(호출 때마다 다시 본다) / the manifest's connectors the user
    may use on p_conn (re-checked per call as well)"""
    ids = list((m.get("tools") or {}).get("connectors") or [])
    if not ids:
        return []
    allowed = agentic_tools.allowed_connector_ids(user)
    return [c for c in ids if allowed is None or c in allowed]


def _light(s: dict) -> dict:
    """에이전트 대화 목록 한 줄: light + preview(써 보기 대화) + version / one agent-chat row: light plus preview and version"""
    return {**agentic_store.light(s), "preview": int(s.get("agent_version") or 0) == 0, "version": int(s.get("agent_version") or 0)}


def _chat_cap() -> int:
    try:
        v = int(getattr(app_settings, "AGENT_CHAT_MAX_CHATS", 200))
    except (TypeError, ValueError):
        v = 200
    return v if v > 0 else 200


def _chat_room_or_409(user: str, freed: int = 0) -> None:
    """사람마다의 에이전트 대화 수 상한(R6, AGENT_CHAT_MAX_CHATS 기본 200): 넘으면 409(가장 오래된 대화를 지우라는 안내). freed = 곧 지울 수
    / the per-person agent-chat cap (R6): 409 asking to delete the oldest chat; freed = chats about to be deleted"""
    cap = _chat_cap()
    if agentic_store.count_agent_sessions(user) - max(0, freed) >= cap:
        raise HTTPException(status_code=409, detail=TOO_MANY_CHATS.format(cap=cap))


def _new_chat(ag: dict, n: int, user: str) -> dict:
    v = agents_store.get_version(ag["id"], n)
    if v is None:
        raise HTTPException(status_code=404, detail=NO_PREVIEW if n == 0 else NO_VERSION)
    _chat_room_or_409(user)
    m = v["manifest"] or {}
    return agentic_store.create_agent_session(user, ag["id"], n, m.get("name") or ag["name"], m.get("model") or "",
                                              m.get("effort") or "auto", _chat_connectors(m, user))


def _link_folder(meta: dict, owner: str, agent_id: str, remote: bool) -> None:
    """local 세션 묶음이면 그 서버 폴더에 .ai365/agent.json 을 적는다(원격 요청은 적지 않는다). 고른 목록으로 묶었으면(6차 F) 넣은 파일을
    include(정렬)로 같이 적어 다음 훑기의 추천에 쓴다. 고르지 않은 묶음(옛 화면)은 종전처럼 {"id"} 만
    Write .ai365/agent.json into the local session's server folder (never for remote requests). A bundle made from a chosen list
    (phase 6 F) also writes the files that went in as include (sorted) for the next scan's suggestion; an unchosen bundle (older
    screens) keeps writing {"id"} only"""
    if remote or meta.get("kind") != "local":
        return
    s = agentic_store.get_session(str(meta.get("session_id") or ""), owner)
    if s is None or s.get("kind") != "local":
        return
    inc = meta.get("include")
    agents_store.write_agent_json(s["folder"], agent_id, include=inc if isinstance(inc, list) else None)


def _scan_link(linked: dict | None) -> dict | None:
    """훑기 응답의 linked_agent(덧붙임 2 의 8: {id, name, version}): 묶음 응답의 모양 {id, name, status, current_version} 에 version 을
    더한다(화면은 status 로 '배포 중 · 내림' 을, current_version 또는 version 으로 판 번호를 그린다)
    The scan answer's linked_agent (addendum 2 item 8: {id, name, version}): the bundle answer's {id, name, status,
    current_version} plus version (the screen draws the live or unpublished badge from status and the number from current_version
    or version)"""
    return {**linked, "version": linked["current_version"]} if linked else None


def _local_folder_or_422(s: dict) -> None:
    """local 세션 폴더 검사(훑기 · 묶기 같이): 없으면 422, 서버 데이터 폴더(DB · 묶음)면 422 / the local folder checks shared by scan and
    bundle: missing 422, the server data folder 422"""
    if not os.path.isdir(s["folder"]):
        raise HTTPException(status_code=422, detail=NO_FOLDER)
    if agentic_exec.inside(s["folder"], [str(agents_store.data_dir())]):   # 서버 데이터(DB · 묶음)는 묶지 않는다 / never server data
        raise HTTPException(status_code=422, detail=DATA_FOLDER)


def _target_agent(body_agent_id: str | None, meta: dict, owner: str) -> str | None:
    """이번 배포의 대상 에이전트 id: 화면이 준 agent_id, 없으면 서버가 아는 연결(local 세션 폴더의 .ai365/agent.json 이 가리킨 내
    에이전트, X2). 남의 에이전트면 403(Agentic 권한 문구보다 먼저, X7) / the target agent: the screen's agent_id, else the link the
    server knows (X2); someone else's agent is 403, before the Agentic message (X7)"""
    if body_agent_id:
        _mine_or_403(body_agent_id, owner)
        return body_agent_id
    linked = agents_store.linked_agent(meta.get("linked") or None, owner) if meta else None
    return linked["id"] if linked else None


def _bundle_view(meta: dict, owner: str, warnings: list | None = None) -> dict:
    """묶음 응답: {bundle_id, files, bytes, skipped, included, linked_agent, warnings} / the bundle answer"""
    return {"bundle_id": meta["id"], **agents_store.staging_summary(meta),
            "linked_agent": agents_store.linked_agent(meta.get("linked") or None, owner),
            "warnings": list(warnings or [])}


# ────────────────────────────────────────────────────────
# 넣을 파일 고르기(6차 F) / choosing the files (phase 6 F)
# ────────────────────────────────────────────────────────

@router.post("/scan")
def scan(request: Request, body: ScanIn) -> dict:
    """배포 ① 넣을 파일 고르기(6차 F, local 세션): 서버 폴더를 복사하지 않고 훑는다 → {files: [{path, bytes, skip, suggested}],
    linked_agent: null | {id, name, status, current_version, version}, warnings, test_result: null | {at, model, tests}, limits:
    {max_files, max_bytes, max_file_bytes}}. 경로는 '/' 상대 경로, 통째로 거른 폴더는 끝이 '/' 인 한 줄, 연결 파일은 싣지 않는다, 시험
    산출물은 '시험 결과는 넣지 않습니다'. 권한 · 소유자 · 원격 규칙은 /bundles 와 같다(m_agentic 없으면 403, 남의 · 없는 세션 404, 에이전트
    대화 422, 원격 403, 폴더가 없거나 서버 데이터 폴더면 422). browser 세션은 422(화면이 훑고 /suggest 를 부른다).
    Deploy step 1 (phase 6 F, local sessions): walk the server folder without copying → {files, linked_agent, warnings,
    test_result, limits}. Paths are '/'-relative; a folder skipped as a whole is one row ending in '/'; the link file is not
    listed; test outputs carry '시험 결과는 넣지 않습니다'. Permissions, ownership and the remote rule follow /bundles (403 without
    m_agentic, 404 for foreign or missing sessions, 422 for agent chats, 403 remote, 422 for a missing folder or the server data
    folder); browser sessions are 422 (the screen walks and calls /suggest)."""
    owner = _creator(body.acting_user_id)
    s = agentic_store.get_session(str(body.session_id or ""), owner)
    if s is None:
        raise HTTPException(status_code=404, detail=SESSION_GONE)
    if agentic_browser.is_agent(s):
        raise HTTPException(status_code=422, detail=NO_AGENT_BUNDLE)
    if agentic_browser.is_browser(s):
        raise HTTPException(status_code=422, detail=SCAN_BROWSER)
    if agentic_api._is_remote(request):   # noqa: SLF001 (4차 원격 정책: 서버 폴더를 읽는 일 / the phase-4 remote policy)
        raise HTTPException(status_code=403, detail=REMOTE_NO_SCAN)
    _local_folder_or_422(s)
    out = agents_store.scan_folder(s["folder"])
    linked = agents_store.linked_agent(agents_store.read_agent_json(s["folder"]), owner)
    return {"files": out["files"], "linked_agent": _scan_link(linked), "warnings": out["warnings"],
            "test_result": out["test_result"], "limits": agents_store.limits()}


@router.post("/suggest")
def suggest(body: SuggestIn) -> dict:
    """배포 ① 의 추천(6차 F, browser 세션용): 화면이 훑은 경로(paths) · 지시문 · 스킬 글(texts) · 지난 include 로 훑기와 같은 규칙
    (agents_store.suggest_files) → {suggested: [paths 의 원소 그대로]}. m_agentic 이 있어야 하고(서버 폴더를 읽지 않으니 원격도 된다),
    모양이 틀리면 422(paths = 글 목록 3,000개까지, texts = {경로: 글} 1,000개까지, include = 글 목록). 쓸 수 없는 경로는 오류가 아니라
    추천에서만 빠진다(올릴 때 그 파일만 거른다).
    The deploy step-1 suggestion (phase 6 F, browser sessions): the scan's rule (agents_store.suggest_files) over the paths the
    screen walked, the instruction and skill texts and the last include → {suggested: [elements of paths as given]}. Needs
    m_agentic (remote clients too: no server folder is read); a wrong shape is 422 (paths = up to 3,000 strings, texts = up to
    1,000 {path: text}, include = strings). Unusable paths are not an error, just never suggested (the upload skips them)."""
    _creator(body.acting_user_id)
    paths = [] if body.paths is None else body.paths
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        raise HTTPException(status_code=422, detail=SUGGEST_PATHS)
    if len(paths) > agents_store.SUGGEST_PATHS_MAX:
        raise HTTPException(status_code=422, detail=SUGGEST_TOO_MANY.format(n=agents_store.SUGGEST_PATHS_MAX))
    texts = {} if body.texts is None else body.texts
    if (not isinstance(texts, dict) or len(texts) > agents_store.SUGGEST_TEXTS_MAX
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in texts.items())):
        raise HTTPException(status_code=422, detail=SUGGEST_TEXTS)
    include = [] if body.include is None else body.include
    if (not isinstance(include, list) or len(include) > agents_store.SUGGEST_PATHS_MAX
            or not all(isinstance(x, str) for x in include)):
        raise HTTPException(status_code=422, detail=agents_store.INCLUDE_SHAPE)
    return {"suggested": agents_store.suggest_files(paths, texts, include)}


# ────────────────────────────────────────────────────────
# 묶음 / bundles
# ────────────────────────────────────────────────────────

@router.post("/bundles")
def make_bundle(request: Request, body: BundleIn) -> dict:
    """세션 폴더로 임시 묶음 만들기 → {bundle_id, files, bytes, skipped, included, linked_agent, warnings}. local = 서버가 폴더를 복사(원격
    403, linked_agent = 그 폴더의 .ai365/agent.json 이 가리키는 내 에이전트, warnings = 지시문 파일이 없으면 한 줄), browser = 빈 임시 묶음
    (files 0, 화면이 PUT 으로 올리고 GET /bundles/{id} 로 included 를 본다). 세션 소유자만(남의 세션 404), 에이전트 대화는 422, 사람마다 살아
    있는 임시 묶음은 5개까지(넘으면 가장 오래된 것을 치우고, 모두 쓰는 중이면 409).
    6차 F: local 이고 include 가 오면 고른 파일만 복사한다(agents_store.plan_include). 목록 모양 · 쓸 수 없는 경로(.. · 절대 경로 …) · 거르는
    규칙(제외 · 비밀 · 연결 파일 · 시험 산출물) · 링크 · 정션 · 폴더 경로는 422(묶음을 만들지 않는다), 그사이 없어지거나 커진 파일은 skipped 에
    이유와 함께 + warnings 한 줄, 하나도 넣지 못하면 422. include 가 없으면 종전처럼 전부(옛 화면). browser 세션의 include 는 쓰지 않는다
    (화면이 고른 파일만 올린다).
    Make a staging bundle from a session folder → {bundle_id, files, bytes, skipped, included, linked_agent, warnings}: local copies
    the server folder (403 remote; linked_agent = my agent named by its .ai365/agent.json; warnings = one line without an
    instruction file), browser makes an empty one (the screen uploads with PUT and reads included through GET /bundles/{id}). Owner
    only (404 otherwise); agent chats 422; five live staging bundles per person (the oldest goes; 409 when all are in use).
    Phase 6 F: a local bundle with include copies only the chosen files (agents_store.plan_include). The list's shape, unusable
    paths (.., absolute …), the filter rules (excluded, secrets, the link file, test outputs), links, junctions and folder paths
    are 422 (no bundle is made); files gone or grown meanwhile land in skipped with their reason plus one warnings line, and none
    left is 422. Without include everything goes in, as before (older screens). A browser session's include is ignored (the
    screen uploads only the chosen files)."""
    owner = _creator(body.acting_user_id)
    s = agentic_store.get_session(str(body.session_id or ""), owner)
    if s is None:
        raise HTTPException(status_code=404, detail=SESSION_GONE)
    if agentic_browser.is_agent(s):
        raise HTTPException(status_code=422, detail=NO_AGENT_BUNDLE)
    browser = agentic_browser.is_browser(s)
    if not browser and agentic_api._is_remote(request):   # noqa: SLF001 (4차 원격 정책 / the phase-4 remote policy)
        raise HTTPException(status_code=403, detail=REMOTE_NO_LOCAL)
    try:
        agents_store.cleanup_staging()
    except OSError:
        logger.warning("임시 묶음 정리 실패", exc_info=True)
    folder_name = s["folder"] if browser else (os.path.basename(str(s["folder"]).rstrip("\\/")) or s["title"])
    linked = ""
    plan = None
    if not browser:
        _local_folder_or_422(s)
        if body.include is not None:   # 6차 F: 묶음을 만들기 전에 다 본다(422 면 아무것도 남기지 않는다) / checked before any bundle exists
            try:
                plan = agents_store.plan_include(s["folder"], body.include)
            except agents_store.IncludeError as e:
                raise HTTPException(status_code=422, detail=str(e)) from e
            if not plan["pick"]:
                raise HTTPException(status_code=422, detail=agents_store.INCLUDE_NONE_LEFT)
        mine = agents_store.linked_agent(agents_store.read_agent_json(s["folder"]), owner)   # 서버가 아는 연결(X2) / the known link
        linked = mine["id"] if mine else ""
    try:
        meta = agents_store.new_staging(owner, s["id"], "browser" if browser else "local", folder_name, linked=linked)
    except agents_store.StagingFull as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    warnings: list = []
    if not browser:
        if plan is None:
            meta = agents_store.copy_folder(meta["id"], s["folder"])
        else:
            meta, lost = agents_store.copy_include(meta["id"], s["folder"], plan)
            if not meta.get("files"):   # 복사하는 사이 모두 사라졌다 / everything vanished while copying
                agents_store.remove_staging(meta["id"])
                raise HTTPException(status_code=422, detail=agents_store.INCLUDE_NONE_LEFT)
            if lost:
                warnings.append(agents_store.INCLUDE_DROPPED.format(n=lost))
        warnings = agents_store.instruction_warnings(agents_store.staging_files_dir(meta["id"])) + warnings
    return _bundle_view(meta, owner, warnings)


@router.get("/bundles/{bundle_id}")
def get_bundle(bundle_id: str, acting_user_id: str = "") -> dict:
    """임시 묶음 보기(X2): {bundle_id, files, bytes, skipped, included, linked_agent, warnings}. 브라우저 세션은 다 올린 뒤 이것으로 넣은 파일을
    본다. 만든 사람만(남의 · 없는 · 1시간 지난 묶음 404) / view a staging bundle (X2); creator only"""
    owner = _creator(acting_user_id)
    meta = _bundle(bundle_id, owner)
    return _bundle_view(meta, owner, agents_store.instruction_warnings(agents_store.staging_files_dir(meta["id"])))


@router.put("/bundles/{bundle_id}/files")
async def put_bundle_file(request: Request, bundle_id: str, path: str = "", acting_user_id: str = "") -> dict:
    """임시 묶음에 파일 하나(브라우저 세션용, 본문 = 파일 바이트) → {ok, bytes}(규칙에 걸리면 ok=false + reason, 200). path 는 공격
    입력으로 다룬다(agents_store.clean_rel, 틀리면 422). 남의 · 없는 · 1시간 지난 묶음 404, 서버 폴더 묶음 409. .ai365/agent.json 은 묶지
    않는다(ok=false, reason '연결 파일은 묶지 않습니다', X2: 화면은 그 id 를 agent_id 로 넘긴다). 사전 확인도 묶음 잠금 안에서(R4).
    One file into a staging bundle (browser sessions; the body is the file's bytes) → {ok, bytes} (a rule hit is ok=false plus
    reason, 200). path is treated as hostile (agents_store.clean_rel, 422 when invalid). Foreign, missing or expired bundles 404,
    server-folder bundles 409. .ai365/agent.json is never bundled (ok=false; X2: the screen passes its id as agent_id). The
    pre-check runs under the bundle lock too (R4)."""
    owner = _creator(acting_user_id)
    meta = await asyncio.to_thread(_bundle, bundle_id, owner)
    if meta.get("kind") != "browser":
        raise HTTPException(status_code=409, detail=LOCAL_NO_PUT)
    try:
        rel = agents_store.clean_rel(path)
    except agents_store.PathError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    cap = agents_store.FILE_MAX_BYTES
    try:
        declared = int(request.headers.get("content-length") or 0)
    except ValueError:
        declared = 0
    data = bytearray()
    if declared <= cap:   # 선언이 크면 본문을 읽지 않고 거른다 / a large declared size is refused unread
        async for chunk in request.stream():
            data += chunk
            if len(data) > cap:
                break
    else:
        data = bytearray(cap + 1)   # 크기 규칙에 걸리게(쓰지 않는다) / trips the size rule, never written
    try:
        return await asyncio.to_thread(agents_store.put_file, bundle_id, owner, rel, bytes(data))
    except LookupError as e:
        raise HTTPException(status_code=404, detail=BUNDLE_GONE) from e
    except agents_store.PathError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except OSError as e:
        raise HTTPException(status_code=422, detail=f"파일을 쓰지 못했습니다: {e.strerror or type(e).__name__}") from e


# ────────────────────────────────────────────────────────
# 양식 제안 / the suggested form
# ────────────────────────────────────────────────────────

def _first_line(text: str) -> str:
    for line in str(text or "").splitlines():
        s = re.sub(r"^[#>*\-\s]+", "", line).strip()
        if s:
            return s[:agents_store.DESC_MAX]
    return ""


def _json_obj(raw) -> dict | None:
    """모델 답 → dict. llm.generate(json_mode=True) 는 이미 파싱한 객체를 돌려준다(글이면 JSON 으로 읽는다)
    The model's answer → dict; llm.generate(json_mode=True) already returns the parsed object (text is parsed as JSON)"""
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", s)
    try:
        obj = json.loads(s)
    except (TypeError, ValueError):
        m = re.search(r"\{.*\}", s, re.DOTALL)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
        except (TypeError, ValueError):
            return None
    return obj if isinstance(obj, dict) else None


def _suggest(bundle_id: str, folder_name: str, owner: str) -> dict:
    """새 에이전트의 양식 제안: 가벼운 모델이 지시문 · 파일 목록 · 스킬 이름을 보고 고른다(버튼 3~5개, 폴더는 지시문이 사용자 파일을 다루라고
    할 때만 required). 실패하면 규칙(이름 = 폴더 이름, 설명 = 지시문 첫 줄, 버튼 없음, 웹 · 내 폴더 켬, 폴더 열 수 있음)
    The suggested form of a new agent: the lite model picks from the instructions, file list and skill names (3 to 5 buttons;
    required folders only when the instructions handle the user's files); on failure the rules"""
    files = agents_store.staging_files_dir(bundle_id)
    rname, rtext = agents_store.read_instructions(files)
    listing = sorted(p for p in agents_store.file_index(files) if p != agents_store.AGENT_JSON)
    try:
        from app import agentic_commands   # 지연 임포트 / lazy import
        skills = [s["name"] for s in agentic_commands.load_folder_skills(str(files))]
    except Exception:  # noqa: BLE001
        skills = []
    fallback = {"name": folder_name, "description": _first_line(rtext), "buttons": [],
                "tools": {"web": True, "files": True, "connectors": [], "code": False}, "folder": "optional"}
    prompt = (f"[폴더 이름] {folder_name}\n[지시문 {rname or '없음'}]\n{rtext[:SUGGEST_INPUT_MAX] or '(없음)'}\n\n"
              "[파일 목록]\n" + ("\n".join(listing[:200]) or "(없음)") + "\n\n[스킬]\n" + (", ".join(skills) or "(없음)"))
    raw = None
    try:
        got = _json_obj(llm.generate(prompt, system=SUGGEST_SYSTEM, json_mode=True, tier="lite"))
        if got is not None:
            tools = got.get("tools") if isinstance(got.get("tools"), dict) else {}
            raw = {"name": got.get("name"), "description": got.get("description"), "buttons": got.get("buttons"),
                   "tools": {"web": bool(tools.get("web")), "files": bool(tools.get("files")), "connectors": [], "code": False},
                   "folder": got.get("folder")}
    except Exception:  # noqa: BLE001 (제안 실패는 규칙으로 / a failed suggestion falls back to the rules)
        logger.warning("에이전트 양식 제안 실패, 규칙으로 대신함", exc_info=True)
    if raw is None or not str(raw.get("name") or "").strip():
        raw = fallback
    elif not str(raw.get("description") or "").strip():
        raw["description"] = fallback["description"]
    return agents_store.normalize_manifest(raw, owner, strict=False, default_name=folder_name)


def _changes(old: dict, new: dict) -> tuple[list, list, list]:
    old = {k: v for k, v in old.items() if k != agents_store.AGENT_JSON}
    new = {k: v for k, v in new.items() if k != agents_store.AGENT_JSON}
    added = sorted(k for k in new if k not in old)
    removed = sorted(k for k in old if k not in new)
    changed = sorted(k for k in new if k in old and new[k] != old[k])
    return added, changed, removed


def _note(agent: dict, bundle_id: str) -> str:
    """다시 배포의 변경 메모 한 줄: 지금 판(없으면 써 보기 판)과 견준 파일 추가 · 변경 · 삭제를 가벼운 모델이, 실패하면 '파일 n개 변경'
    The redeploy note: the lite model summarizes the files added, changed and removed against the current version (the
    preview when none); on failure '파일 n개 변경'"""
    n = agent["current_version"] if agent["current_version"] else 0
    try:
        old_dir = agents_store.bundle_dir(agent["id"], n)
    except ValueError:
        old_dir = None
    old = agents_store.file_index(old_dir) if old_dir is not None else {}
    new_dir = agents_store.staging_files_dir(bundle_id)
    new = agents_store.file_index(new_dir)
    added, changed, removed = _changes(old, new)
    count = len(added) + len(changed) + len(removed)
    if count == 0:
        return "바뀐 파일 없음"
    fallback = f"파일 {count}개 변경"
    _o_name, o_text = agents_store.read_instructions(old_dir) if old_dir is not None else ("", "")
    _n_name, n_text = agents_store.read_instructions(new_dir)
    diff = "".join(difflib.unified_diff(o_text.splitlines(True), n_text.splitlines(True), "이전 지시문", "새 지시문"))
    prompt = ("[추가] " + (", ".join(added[:50]) or "없음") + "\n[변경] " + (", ".join(changed[:50]) or "없음") + "\n[삭제] "
              + (", ".join(removed[:50]) or "없음") + "\n\n[지시문 차이]\n" + (diff[:NOTE_DIFF_MAX] or "(없음)"))
    try:
        text = str(llm.generate(prompt, system=NOTE_SYSTEM, tier="lite") or "")
    except Exception:  # noqa: BLE001
        logger.warning("변경 메모 제안 실패, 규칙으로 대신함", exc_info=True)
        return fallback
    line = next((ln.strip().strip("\"'") for ln in text.splitlines() if ln.strip()), "")
    return line[:agents_store.NOTE_MAX] or fallback


@router.post("/draft")
def draft(body: DraftIn) -> dict:
    """양식에 미리 채울 값 → {manifest, note, linked_agent, warnings}. 새 에이전트 = 가벼운 모델의 제안(실패하면 규칙), 다시 배포(agent_id,
    없으면 서버가 아는 연결, X2) = 지금 판의 manifest 그대로 + 바뀐 점 한 줄. warnings = 지시문 파일이 없으면 한 줄(X1). 남의 agent_id 는
    Agentic 권한 문구보다 먼저 403(X7).
    The values to prefill → {manifest, note, linked_agent, warnings}: a new agent gets the lite model's suggestion (the rules on
    failure), a redeploy (agent_id, else the link the server knows, X2) the current version's manifest plus a one-line change note.
    warnings carries one line without an instruction file (X1). Someone else's agent_id is 403 before the Agentic message (X7)."""
    owner = _who(body.acting_user_id)
    if body.agent_id:
        _mine_or_403(body.agent_id, owner)
    _need_agentic(owner)
    meta = _bundle(body.bundle_id, owner)
    warnings = agents_store.instruction_warnings(agents_store.staging_files_dir(meta["id"]))
    linked = agents_store.linked_agent(meta.get("linked") or None, owner)
    target = _target_agent(body.agent_id, meta, owner)
    if target:
        ag = _mine_or_403(target, owner)
        stored = _shown_manifest(ag)
        manifest = agents_store.normalize_manifest(stored, owner, strict=False, default_name=ag["name"])
        return {"manifest": manifest, "note": _note(ag, meta["id"]), "linked_agent": linked, "warnings": warnings}
    return {"manifest": _suggest(meta["id"], str(meta.get("folder_name") or ""), owner), "note": "", "linked_agent": linked,
            "warnings": warnings}


# ────────────────────────────────────────────────────────
# 써 보기 · 배포 / preview and deploy
# ────────────────────────────────────────────────────────

def _staged_or_404(meta: dict, owner: str) -> None:
    """묶음 잠금 안에서 다시 본다: 그사이 배포로 쓰였거나 1시간이 지났으면 404(빈 판을 만들지 않는다, 적대 검토 4번)
    Re-checked under the bundle lock: consumed by a deploy meanwhile or past its hour → 404 (never an empty version)"""
    if agents_store.get_staging(meta["id"], owner) is None or not agents_store.staging_files_dir(meta["id"]).is_dir():
        raise HTTPException(status_code=404, detail=BUNDLE_GONE)


def _alive_or_404(agent_id: str) -> None:
    """에이전트 잠금 안에서 다시 본다: 그사이 지워졌으면 404(지운 에이전트에 판 행이 고아로 남지 않게, R15)
    Re-checked under the agent lock: deleted meanwhile → 404 (no orphan version rows for a deleted agent, R15)"""
    if agents_store.get_agent(agent_id) is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)


def _rollback_new(created: dict | None) -> None:
    """이 요청이 막 만든 에이전트 행 · 폴더를 되돌린다(판을 못 썼을 때 빈 에이전트가 남지 않게, X7)
    Roll back the agent row and folder this request just made (no empty agent left when the version failed, X7)"""
    if created is None:
        return
    try:
        agents_store.delete_agent_rows(created["id"])
        agents_store.remove_agent_files(created["id"])
    except Exception:  # noqa: BLE001
        logger.warning("방금 만든 에이전트를 되돌리지 못함 agent=%s", created["id"], exc_info=True)


def _write_version(agent_id: str, n: int, meta: dict, manifest: dict, note: str, created: dict | None) -> None:
    """판 쓰기 + 오류 모양: 한도를 넘은 묶음 422(R4), 파일 오류 409 '파일을 쓰는 중 문제가 생겼습니다'(X7 · R8). 둘 다 방금 만든 에이전트를
    되돌린다 / write a version: a bundle over the limits is 422 (R4), a file error 409 (X7, R8); both roll back a just-made agent"""
    try:
        agents_store.write_version(agent_id, n, meta["id"], manifest, note)
    except agents_store.BundleLimitError as e:
        _rollback_new(created)
        raise HTTPException(status_code=422, detail=str(e)) from e
    except OSError as e:
        logger.warning("에이전트 판 파일을 쓰지 못함 agent=%s n=%s: %s", agent_id, n, type(e).__name__, exc_info=True)
        _rollback_new(created)
        raise HTTPException(status_code=409, detail=FILE_WRITE_FAILED) from e


def _write_preview(owner: str, meta: dict, manifest: dict, agent_id: str | None) -> dict:
    """써 보기 판(n = 0)을 쓴다(에이전트가 없으면 draft 로 새로) → 에이전트. 묶음 잠금 → 에이전트 잠금 순서(배포와 같다). 판 파일을 쓰다
    실패하면 409 이고 방금 만든 에이전트 행은 되돌린다(X7 · R8). 한도를 넘은 묶음은 422(R4)
    Write the preview version, creating a draft agent; the bundle lock, then the agent lock (the same order as deploy). A failed
    file write is 409 and rolls back a just-created agent row (X7, R8); a bundle over the limits is 422 (R4)"""
    with agents_store.lock_for("bdl:" + meta["id"]):
        _staged_or_404(meta, owner)
        created = None
        if agent_id:
            ag = _mine_or_403(agent_id, owner)
        else:
            ag = created = agents_store.create_agent(owner, manifest["name"], manifest["description"])
        with agents_store.lock_for("agt:" + ag["id"]):
            _alive_or_404(ag["id"])
            _write_version(ag["id"], 0, meta, manifest, "", created)
            if ag["status"] == "draft":   # 아직 배포하지 않은 에이전트는 이름 · 설명도 따라간다 / a draft follows the preview's name
                ag = agents_store.update_agent(ag["id"], name=manifest["name"], description=manifest["description"])
    return agents_store.get_agent(ag["id"])


@router.post("/preview")
async def preview(request: Request, body: ShipIn) -> dict:
    """써 보기(계약 C): 써 보기 판(n = 0, 덮어쓴다)을 만들고 그 판의 에이전트 대화 하나를 만든다 → {agent, session}. 에이전트가 없으면
    (agent_id · 서버가 아는 연결 모두 없으면) status draft 로 새로. 같은 에이전트의 이전 써 보기 대화는 판을 덮어쓰기 전에 먼저 멈추고 지운다
    (R8: 도는 대화가 쥔 파일 때문에 덮어쓰기가 반쯤 끝나지 않게, 판 고정). 파일 오류 409(X7), 대화 수 상한 409(R6).
    Preview (contract C): write the preview version (n = 0, overwritten) and make one agent chat on it → {agent, session}; with
    neither agent_id nor a known link a draft agent is created. Earlier preview chats of the agent are stopped and deleted before
    the version is overwritten (R8: no half-finished overwrite because a running chat holds a file; pinned versions). File errors
    409 (X7), the chat cap 409 (R6)."""
    owner = _who(body.acting_user_id)
    if body.agent_id:
        _mine_or_403(body.agent_id, owner)
    _need_agentic(owner)
    meta = await asyncio.to_thread(_bundle, body.bundle_id, owner)
    manifest = _manifest(body.manifest, owner)
    target = _target_agent(body.agent_id, meta, owner)
    olds = [s for s in agentic_store.agent_sessions(target) if int(s.get("agent_version") or 0) == 0] if target else []
    _chat_room_or_409(owner, freed=len([s for s in olds if s.get("owner") == owner]))
    for old in olds:   # 판을 덮어쓰기 전에 옛 써 보기 대화부터 / the old preview chats go before the overwrite
        await agentic_api.drop_session(old)
    ag = await asyncio.to_thread(_write_preview, owner, meta, manifest, target)
    session = _new_chat(ag, 0, owner)
    _link_folder(meta, owner, ag["id"], agentic_api._is_remote(request))   # noqa: SLF001
    return {"agent": _full(ag, owner), "session": agentic_api._sv(session)}   # noqa: SLF001


def _write_deploy(owner: str, meta: dict, manifest: dict, note: str, agent_id: str | None) -> dict:
    """새 판 쓰기 + 임시 묶음 정리를 묶음 잠금 안에서 한 번에(같은 묶음의 두 번째 배포는 404, 적대 검토 4번). 에이전트 잠금 안에서 그 에이전트가
    아직 있는지 다시 보고(R15), 파일 오류는 409 + 방금 만든 에이전트 행 되돌리기(X7)
    Write the new version and drop the staging bundle under the bundle lock (a second deploy of the same bundle is 404); the agent
    is re-checked under its lock (R15) and a file error is 409 with a just-created agent row rolled back (X7)"""
    with agents_store.lock_for("bdl:" + meta["id"]):
        _staged_or_404(meta, owner)
        created = None
        if agent_id:
            ag = _mine_or_403(agent_id, owner)
        else:
            ag = created = agents_store.create_agent(owner, manifest["name"], manifest["description"])
        with agents_store.lock_for("agt:" + ag["id"]):
            _alive_or_404(ag["id"])
            n = agents_store.next_version_number(ag["id"])
            _write_version(ag["id"], n, meta, manifest, note, created)
            ag = agents_store.update_agent(ag["id"], name=manifest["name"], description=manifest["description"],
                                           status="published", current_version=n)
        agents_store.remove_staging(meta["id"])
    return ag


@router.post("/deploy")
def deploy(request: Request, body: ShipIn) -> dict:
    """배포(계약 C): 새 판 n = (지금까지의 최대 n) + 1, status published, current_version = n → {agent}. 대상은 agent_id, 없으면 서버가 아는
    연결(X2), 둘 다 없으면 새 에이전트. 임시 묶음은 끝나면 지운다. 남의 agent_id 403(X7), 파일 오류 409(X7).
    Deploy (contract C): new version n = (highest so far) + 1, published, current_version = n → {agent}. The target is agent_id,
    else the known link (X2), else a new agent; the staging bundle goes. Someone else's agent_id 403 (X7), file errors 409 (X7)."""
    owner = _who(body.acting_user_id)
    if body.agent_id:
        _mine_or_403(body.agent_id, owner)
    _need_agentic(owner)
    meta = _bundle(body.bundle_id, owner)
    manifest = _manifest(body.manifest, owner)
    note = re.sub(r"\s+", " ", str(body.note or "")).strip()[:agents_store.NOTE_MAX]
    ag = _write_deploy(owner, meta, manifest, note, _target_agent(body.agent_id, meta, owner))
    _link_folder(meta, owner, ag["id"], agentic_api._is_remote(request))   # noqa: SLF001
    return {"agent": _full(ag, owner)}


# ────────────────────────────────────────────────────────
# 목록 · 보기 · 관리 / list, view and management
# ────────────────────────────────────────────────────────

@router.get("")
def list_agents(acting_user_id: str = "") -> dict:
    """카드 목록(published 는 모두에게, draft · unpublished 는 만든 사람에게만), 최근에 바뀐 것부터 + closed(내 대화가 남았지만 지금은 쓸 수 없는
    에이전트의 카드, status 'unpublished' · mine false, X6) + features(계약 H)
    The cards (published for everyone, draft and unpublished for their creator), newest first, plus closed (cards of agents I
    still have chats with but cannot use now, status 'unpublished' and mine false, X6) and features (contract H)"""
    viewer = _who(acting_user_id)
    names = _names()
    every = agents_store.list_agents()
    mine_chats = {aid for aid, _n in agentic_store.agent_chat_versions(viewer)}
    return {"agents": [_card(ag, viewer, names) for ag in every if _visible(ag, viewer)],
            "closed": [_closed_card(ag, viewer, names) for ag in every if not _visible(ag, viewer) and ag["id"] in mine_chats],
            "features": features()}


@router.get("/{agent_id}")
def get_agent(agent_id: str, acting_user_id: str = "") -> dict:
    """{agent: card + manifest, versions?}: versions 는 만든 사람만(최신순, n = 0 제외). 보이지 않는 에이전트라도 내 대화가 있으면 200 + 카드만
    (manifest 없음, status 'unpublished', X6), 아니면 404 / versions for the creator only; a hidden agent with my chats gives 200 and
    the card only (no manifest, X6), else 404"""
    viewer = _who(acting_user_id)
    ag = agents_store.get_agent(agent_id)
    if ag is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not _visible(ag, viewer):
        if agentic_store.agent_sessions(ag["id"], viewer):
            return {"agent": _closed_card(ag, viewer)}
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    out: dict = {"agent": _full(ag, viewer)}
    if ag["owner"] == viewer:
        out["versions"] = [{"n": v["n"], "note": v["note"], "files": v["files"], "bytes": v["bytes"], "created": v["created"],
                            "current": v["n"] == ag["current_version"]} for v in agents_store.list_versions(ag["id"])]
    return out


@router.post("/{agent_id}/rollback")
def rollback(agent_id: str, body: RollbackIn) -> dict:
    """이전 판으로 되돌리기(새 판을 만들지 않는다): current_version = n, 이름 · 설명도 그 판의 것. 만든 사람만(남의 것은 Agentic 권한 문구보다
    먼저 403, X7), m_agentic 도 필요 / roll back to an earlier version (no new version); creator only (403 before the Agentic message,
    X7), m_agentic too"""
    owner = _who(body.acting_user_id)
    ag = _mine_or_403(agent_id, owner)
    _need_agentic(owner)
    if body.n is None or isinstance(body.n, bool) or int(body.n) < 1:
        raise HTTPException(status_code=422, detail="n 은 1 이상의 판 번호입니다")
    v = agents_store.get_version(ag["id"], int(body.n))
    if v is None:
        raise HTTPException(status_code=404, detail=NO_VERSION)
    m = v["manifest"] or {}
    with agents_store.lock_for("agt:" + ag["id"]):
        _alive_or_404(ag["id"])
        ag = agents_store.update_agent(ag["id"], current_version=v["n"], name=m.get("name") or ag["name"],
                                       description=m.get("description") or "")
    return {"agent": _full(ag, owner)}


@router.post("/{agent_id}/status")
def set_status(agent_id: str, body: StatusIn) -> dict:
    """배포 내리기(unpublished) · 다시 올리기(published). 만든 사람만(먼저 403, X7), 판이 하나도 없으면 published 422, 다시 올리기는
    m_agentic 도 필요 / unpublish or publish again; creator only (403 first, X7), publishing needs a version (422) and m_agentic"""
    owner = _who(body.acting_user_id)
    status = str(body.status or "").strip()
    ag = _mine_or_403(agent_id, owner)
    if status not in STATUS_VALUES:
        raise HTTPException(status_code=422, detail="status 는 published 또는 unpublished 입니다")
    if status == "published":
        _need_agentic(owner)
        if ag["current_version"] < 1:
            raise HTTPException(status_code=422, detail=NOTHING_DEPLOYED)
    with agents_store.lock_for("agt:" + ag["id"]):
        _alive_or_404(ag["id"])
        ag = agents_store.update_agent(ag["id"], status=status)
    return {"agent": _full(ag, owner)}


def _delete_rows(agent_id: str) -> bool:
    """에이전트 잠금 안에서 있는지 다시 보고 행 · 묶음을 지운다(R15: 배포와 겹쳐도 500 · 고아가 없게) → 지웠나
    Re-check under the agent lock, then delete rows and bundles (R15: no 500 or orphans when a deploy overlaps) → deleted?"""
    with agents_store.lock_for("agt:" + agent_id):
        if agents_store.get_agent(agent_id) is None:
            return False
        agents_store.delete_agent_rows(agent_id)
        agents_store.remove_agent_files(agent_id)
    return True


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str, acting_user_id: str = "") -> dict:
    """지우기: 만든 사람만(Agentic 권한과 무관). 그 에이전트의 대화(누구의 것이든, 도는 것은 멈춘 뒤) · 판 · 묶음 · 에이전트를 지운다. 행 · 묶음은
    에이전트 잠금 안에서 존재를 다시 본 뒤 지우고(R15), 그사이 생긴 대화도 한 번 더 지운다
    Delete (creator only, Agentic or not): the agent's chats (anyone's, stopping running ones), versions, bundles and the agent.
    Rows and bundles go under the agent lock after a re-check (R15); chats made meanwhile are swept once more"""
    owner = _who(acting_user_id)
    ag = _mine_or_403(agent_id, owner)
    for s in agentic_store.agent_sessions(ag["id"]):
        await agentic_api.drop_session(s)
    gone = await asyncio.to_thread(_delete_rows, ag["id"])
    for s in agentic_store.agent_sessions(ag["id"]):   # 그사이 만들어진 대화 / chats made meanwhile
        await agentic_api.drop_session(s)
    if not gone:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return {"ok": True}


# ────────────────────────────────────────────────────────
# 대화 / chats
# ────────────────────────────────────────────────────────

@router.post("/{agent_id}/chats")
def new_chat(agent_id: str, body: ChatIn) -> dict:
    """에이전트 대화 만들기(계약 D) → {session}. agent_version = 지금 판(preview 면 0, 만든 사람만). published 가 아니면 409(만든 사람의
    써 보기는 된다). 세션 title = 에이전트 이름(첫 메시지를 보내면 그 앞 40자, X6), model · effort = manifest, 연결 도구 = manifest 의 것 중
    쓰는 사람이 쓸 수 있는 것. 사람마다 에이전트 대화는 AGENT_CHAT_MAX_CHATS(기본 200)개까지(넘으면 409, R6).
    Create an agent chat (contract D) → {session}: agent_version = the current version (0 for a preview, creator only); 409 unless
    published (the creator's preview works). Title = the agent name (the first message's first 40 chars once sent, X6), model and
    effort from the manifest, connectors = the manifest's ones the user may use. AGENT_CHAT_MAX_CHATS (200) chats per person
    (409 past it, R6)."""
    user = _who(body.acting_user_id)
    ag = agents_store.get_agent(agent_id)
    if ag is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if body.preview:
        if ag["owner"] != user:
            raise HTTPException(status_code=403, detail=PREVIEW_OWNER)
        return {"session": agentic_api._sv(_new_chat(ag, 0, user))}   # noqa: SLF001
    if ag["status"] != "published" or ag["current_version"] < 1:
        raise HTTPException(status_code=409, detail=UNAVAILABLE)
    return {"session": agentic_api._sv(_new_chat(ag, ag["current_version"], user))}   # noqa: SLF001


@router.get("/{agent_id}/chats")
def list_chats(agent_id: str, acting_user_id: str = "") -> dict:
    """내 대화 목록(최신순, 써 보기 대화는 preview: true) / my chats with the agent, newest first (preview chats marked)"""
    user = _who(acting_user_id)
    ag = agents_store.get_agent(agent_id)
    rows = agentic_store.agent_sessions(agent_id, user) if ag is not None else []
    if ag is None or (not _visible(ag, user) and not rows):   # 보이지 않는 에이전트는 내 대화가 있을 때만 / hidden agents only with my chats
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return {"sessions": [_light(s) for s in rows]}
