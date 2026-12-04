"""그룹웨어 에이전트 API — 위젯 설정 GET/PUT + 위젯 정보 조회 + API 연결 승인(2026-12-04).

/query는 클라이언트가 스마트 파일로 그룹웨어를 켠 채팅에서만 부른다(명시적 라우팅).
파이프라인을 경유하지 않고, 무매칭이면 kind='pass'로 되돌려 기존 파이프라인이 처리하게 한다.

API 연결 승인(리소스 관리 › 그룹웨어 에이전트, docs/widget-agent.md 17절) — 사용자가 위젯 에이전트에서 직접 넣은 외부 API(내 연결)를
그룹웨어 에이전트 관리자(mgmt.p_gw) 또는 슈퍼관리자(빈 · 숫자 아닌 acting_user_id)가 승인한다. 그 밖은 403. 응답에 키 · 전체 주소는 없다(호스트만).
  GET    /api/groupware/api-connections?acting_user_id=          {pending, approved, rejected} 줄마다 requester{name, dept} · host · state …
  POST   /api/groupware/api-connections/{ref}/approve            {acting_user_id} → {connection}  (승인 대기만, 아니면 409)
  POST   /api/groupware/api-connections/{ref}/reject             {acting_user_id, reason} → {connection}  (승인 대기만, 사유 200자)
  POST   /api/groupware/api-connections/{ref}/toggle             {acting_user_id, enabled: bool} → {connection}  (승인한 것만)
  DELETE /api/groupware/api-connections/{ref}?acting_user_id=    {ok}  (보관소의 키도 함께 지운다)
"""
# Groupware agent API — widget settings GET/PUT + widget info queries + API connection approval (2026-12-04).
#
# /query is only called by the client for chats where groupware was switched on via smart files
# (explicit routing). It bypasses the pipeline; unmatched queries return kind='pass' so the
# normal pipeline handles them.
#
# API connection approval (Resource Management › Groupware agent, docs/widget-agent.md section 17): external APIs users added themselves
# in the widget agent (my connections) are approved by a groupware agent admin (mgmt.p_gw) or the super admin (an empty or non-numeric
# acting_user_id); anyone else gets 403. Responses never carry the key or the full URL (host only). Approve and reject need a pending
# connection, toggle an approved one (otherwise 409); delete removes the vault key with the row.

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import access, agent_connections, groupware
from app.groupware import DEFAULTS, WIDGET_KEYS, WIDGET_LABELS

logger = logging.getLogger("ai365.groupware")

router = APIRouter(prefix="/api/groupware", tags=["groupware"])


def _eff(acting_user_id: str) -> dict | None:
    """resources_api와 동일 규약: ''/비숫자=슈퍼(None, 게이팅 없음), 숫자=서버가 유효 권한 재계산.
    조회 실패는 전부 차단으로(권한 상승 없음)."""
    # Same contract as resources_api: ''/non-digit = super (None, no gating); digits = effective
    # permissions recomputed server-side. Lookup failure blocks everything (no escalation).
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    try:
        return access.effective(int(aid))
    except Exception:
        logger.warning("effective 조회 실패(no=%s) — 전부 차단으로 처리", aid, exc_info=True)
        return {"no": None, "menus": {}, "nodes": {}, "mgmt": {},
                "read": {"p_know": False, "p_data": False, "p_auto": False, "p_gw": False}}


class WidgetsIn(BaseModel):
    widgets: dict
    acting_user_id: str = ""


class QueryIn(BaseModel):
    text: str
    acting_user_id: str = ""


def _normalize(widgets: dict) -> dict:
    """정확히 9키만 허용 — 키 집합 불일치는 이름을 지목해 422 (smart_actions와 동일 정책)."""
    # Exactly the nine keys — mismatches 422 with the offending names (same policy as smart_actions).
    if not isinstance(widgets, dict):
        raise HTTPException(status_code=422, detail="widgets는 객체여야 합니다")
    missing = [k for k in WIDGET_KEYS if k not in widgets]
    extra = [k for k in widgets if k not in WIDGET_KEYS]
    if missing or extra:
        parts = []
        if missing:
            parts.append("누락: " + ", ".join(missing))
        if extra:
            parts.append("허용되지 않음: " + ", ".join(extra))
        raise HTTPException(status_code=422, detail="위젯 키가 올바르지 않습니다 — " + " / ".join(parts))
    # 비-dict 값은 강제 True로 뭉개지 않고 키를 지목해 422 — "끄려던 값이 조용히 켜지는" 결함 방지
    # (smart_actions_api가 명시적으로 고쳐 둔 결함 계열의 재도입을 막는다 — 적대적 리뷰 반영)
    # Non-dict values 422 with the offending keys instead of being coerced to True — prevents
    # "meant to turn it off, silently turned on" (the defect class smart_actions_api explicitly fixed).
    bad = [k for k in WIDGET_KEYS if not isinstance(widgets[k], dict)]
    if bad:
        raise HTTPException(status_code=422, detail="위젯 값이 객체가 아닙니다: " + ", ".join(bad))
    return {k: {"enabled": widgets[k].get("enabled") is not False} for k in WIDGET_KEYS}


@router.get("/widgets")
def get_widgets() -> dict:
    return {
        "widgets": groupware.get_widgets(),
        "order": WIDGET_KEYS,
        "labels": WIDGET_LABELS,
        "defaults": DEFAULTS,
    }


@router.put("/widgets")
def put_widgets(body: WidgetsIn) -> dict:
    # 설정 변경 = 업무 자동화 **관리** 권한(또는 슈퍼) — 클라 화면 게이팅과 별개로 서버가 강제한다
    # Changing settings = 업무 자동화 *manage* permission (or super) — enforced server-side,
    # independent of any client-side screen gating
    eff = _eff(body.acting_user_id)
    if eff is not None and not (eff.get("mgmt") or {}).get("p_auto"):
        raise HTTPException(status_code=403, detail="업무 자동화 관리 권한이 필요합니다")
    saved = groupware.put_widgets(_normalize(body.widgets))
    return {"ok": True, "widgets": saved}


@router.post("/query")
def query(body: QueryIn) -> dict:
    text = (body.text or "").strip()
    if not text:
        return {"kind": "pass"}
    # 조회는 누구나(2026-12-04 사용자 확정: "그룹웨어는 모두가 쓰는 기본 기능, 요청자/관리자 구분은 위젯 에이전트 API 만").
    # 화면의 스마트 파일 그룹웨어 칸도 축 없이 열려 있다(종전 업무 자동화 열람 p_auto 관문 제거).
    # Anyone may query (user decision 2026-12-04: groupware is a base feature for everyone; the requester/admin split
    # only applies to the widget agent's API connections). The old p_auto read gate is removed, matching the ungated
    # smart-file groupware section on screen.
    return groupware.query(text)


# ────────────────────────────────────────────────────────
# API 연결 승인(2026-12-04) — 리소스 관리 › 그룹웨어 에이전트 화면 / API connection approval, the Resource Management › Groupware screen
# ────────────────────────────────────────────────────────

GW_ADMIN = "그룹웨어 에이전트 관리자 권한이 필요합니다"
SUPER_NAME = "슈퍼관리자"
MAX_ACTOR = 64


class DecideIn(BaseModel):
    acting_user_id: Any = ""
    reason: Any = ""          # 반려 사유(200자, 비워도 된다) / the rejection reason (200 chars, optional)


class ToggleIn(BaseModel):
    acting_user_id: Any = ""
    enabled: Any = None


def _actor(value) -> str:
    """acting_user_id → 글자(정수도 받는다), 앞뒤 공백 없이 64자까지. 그 밖은 422 / text or an integer, stripped, at most 64 chars; else 422"""
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise HTTPException(status_code=422, detail="사용자 식별자가 올바르지 않습니다")
    out = str(value).strip()
    if len(out) > MAX_ACTOR:
        raise HTTPException(status_code=422, detail="사용자 식별자가 올바르지 않습니다")
    return out


def _people() -> dict[str, dict]:
    """구성원 번호 → {name, dept}(읽지 못하면 빈 표 — 이름 대신 번호가 보인다) / member no → {name, dept}; empty when unreadable"""
    try:
        return {str(m.get("no")): {"name": str(m.get("name") or ""), "dept": str(m.get("dept") or "")} for m in access.list_members()}
    except Exception:  # noqa: BLE001
        logger.warning("구성원 목록을 읽지 못했습니다(승인 화면은 번호로 보인다)", exc_info=True)
        return {}


def _who(identity: str, people: dict[str, dict]) -> dict:
    """신원 → {name, dept}: 슈퍼관리자(빈 · 숫자 아님), 구성원, 모르는 번호는 '#번호' / identity → {name, dept}"""
    if agent_connections.is_super(identity):
        return {"name": SUPER_NAME, "dept": ""}
    return people.get(identity) or {"name": "#" + identity, "dept": ""}


def _gw_admin(acting_user_id) -> str:
    """승인 화면 관문: 슈퍼관리자 또는 그룹웨어 에이전트 관리자(mgmt.p_gw), 아니면 403 → 결정한 사람의 이름(기록용).
    The approval-screen gate: the super admin or a groupware agent admin (mgmt.p_gw), else 403 → the decider's name for the record."""
    aid = _actor(acting_user_id)
    eff = _eff(aid)
    if eff is not None and not (eff.get("mgmt") or {}).get("p_gw"):
        raise HTTPException(status_code=403, detail=GW_ADMIN)
    return _who(aid, _people() if aid.isdigit() else {})["name"]


def _decorate(item: dict, people: dict[str, dict] | None = None) -> dict:
    return {**item, "requester": _who(item["owner"], people if people is not None else _people())}


def _decided(fn, *args) -> dict:
    try:
        return {"connection": _decorate(fn(*args))}
    except agent_connections.ConnError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/api-connections")
def list_api_connections(acting_user_id: str = "") -> dict:
    """모든 사람의 내 연결을 승인 상태로 묶어서(키 · 전체 주소 없음, 호스트만) / everyone's connections by approval state (host only)"""
    _gw_admin(acting_user_id)
    people = _people()
    out = agent_connections.admin_list()
    return {k: [_decorate(x, people) for x in v] for k, v in out.items()}


@router.post("/api-connections/{ref}/approve")
def approve_api_connection(ref: str, body: DecideIn) -> dict:
    return _decided(agent_connections.approve, ref, _gw_admin(body.acting_user_id))


@router.post("/api-connections/{ref}/reject")
def reject_api_connection(ref: str, body: DecideIn) -> dict:
    by = _gw_admin(body.acting_user_id)
    reason = body.reason if isinstance(body.reason, str) else ""
    if len(reason.strip()) > agent_connections.MAX_WHY:
        raise HTTPException(status_code=422, detail=f"반려 사유는 {agent_connections.MAX_WHY}자까지 쓸 수 있습니다")
    return _decided(agent_connections.reject, ref, by, reason)


@router.post("/api-connections/{ref}/toggle")
def toggle_api_connection(ref: str, body: ToggleIn) -> dict:
    _gw_admin(body.acting_user_id)
    if not isinstance(body.enabled, bool):
        raise HTTPException(status_code=422, detail="켜기 · 끄기 값(enabled)이 올바르지 않습니다")
    return _decided(agent_connections.set_enabled, ref, body.enabled)


@router.delete("/api-connections/{ref}")
def delete_api_connection(ref: str, acting_user_id: str = "") -> dict:
    _gw_admin(acting_user_id)
    if not agent_connections.admin_delete(ref):
        raise HTTPException(status_code=404, detail=agent_connections.NOT_FOUND)
    return {"ok": True}
