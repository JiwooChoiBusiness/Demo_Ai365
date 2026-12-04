"""위젯 에이전트의 하위 에이전트(2026-12-02, 계약 = docs/widget-agent.md 16절).

위젯 에이전트는 오케스트레이터다: 내용을 직접 만들지 않고 fetch_data 로 하위 에이전트에게 맡긴다. 하위 에이전트는 모두 같은 계약을 따른다.
  입력: 질의(한 문장) · 모양(view) · 카드 이름(labels) · 신원의 권한(eff) · 신원(owner)
  출력: {ok, kind(numbers | table | items | text), …, refs, why(못 찾은 까닭), need(모자란 것), api(다시 가져오기용)}
need = 하위 에이전트가 스스로 채울 수 없는 것 → 오케스트레이터가 모아 사용자에게 알린다(연결 카드 · 권한 안내 카드 · 승인 상태 카드).
  {"kind": "connect", "name", "why", "ref"(다시 연결할 내 연결)} · {"kind": "permission", "target", "ref", "why"}
  · {"kind": "approval", "state"(pending | off | rejected), "name", "ref", "why"} — 내 연결이 사용 중이 아니다(2026-12-04, 관리자 승인)
하위 에이전트는 그 사용자의 권한으로 돌고(오케스트레이터가 권한을 키우지 않는다), 하위 에이전트를 다시 부르지 않는다(깊이 1).

여기에 있는 것: 로컬 지식 에이전트(관리 센터 › 로컬 설정의 고객 환경 지식 에이전트, kb_chat) · 업무 시스템 API(관리자가 등록한 조회형
API · MCP 도구 + 내 연결). 데이터 분석 · 지식 관리 · 웹 검색은 app/widget_data.py 의 갈래가 같은 계약으로 돈다(이 모듈의 CATALOG 가 목록).
업무 시스템 API 는 실행형(상태를 바꾸는) 도구를 후보에 넣지 않는다 — 위젯은 보여 주기만 한다.

The widget agent's sub-agents (2026-12-02; contract = docs/widget-agent.md section 16). The widget agent is an orchestrator: it never
makes content itself but hands fetch_data to a sub-agent. Every sub-agent follows one contract — in: a one-sentence query, the view,
card labels, the identity's permissions (eff) and the identity (owner); out: {ok, kind, …, refs, why, need, api}. need = what the
sub-agent cannot fill itself; the orchestrator gathers it and tells the user (a connection card, a permission notice or, since
2026-12-04, an approval-state card when my connection is pending, switched off or rejected: {"kind": "approval", "state", …}).
Sub-agents run with the user's permissions (the orchestrator never widens them) and never call sub-agents (depth 1).
Here: the local knowledge agents (customer-environment agents of Admin Center › Local settings, kb_chat) and business-system APIs
(read-type APIs and MCP tools an administrator registered, plus my connections). Data analysis, knowledge management and web search
are the app/widget_data.py branches under the same contract (CATALOG lists them all). Action tools (that change state) are never
candidates: a widget only shows.
"""
from __future__ import annotations

import json
import logging
import re

from app import access, agent_connections as ac, connectors, flow_api_call, kst, llm

logger = logging.getLogger("ai365.widget_subagents")

# 하위 에이전트 목록(도구 트리 · 의도 판단 · 화면 진행 줄) — key 는 widget_data.SOURCES 와 같다
# the sub-agent catalog (tool tree, intent step, progress lines); keys equal widget_data.SOURCES
CATALOG = [
    {"key": "data", "label": "데이터 분석 에이전트", "role": "사내 데이터베이스의 숫자 · 표(Text2SQL, 권한 안의 테이블만)"},
    {"key": "docs", "label": "지식 관리 에이전트", "role": "사내 문서(규정 · 정책 · 매뉴얼, 권한 안의 문서만)"},
    {"key": "web", "label": "웹 검색", "role": "회사 밖 최신 정보(환율 · 날씨는 실시간 출처)"},
    {"key": "local", "label": "로컬 지식 에이전트", "role": "고객 환경에 둔 문서(관리 센터 › 로컬 설정에 등록한 지식 에이전트)"},
    {"key": "api", "label": "업무 시스템 API", "role": "ERP · EMS 같은 업무 시스템(관리자가 등록한 조회 API · MCP 도구, 내가 연결한 API)"},
]
MATERIAL_CHARS = 6000
LOCAL_MAX_AGENTS = 3
MAX_INPUTS = 10
NO_LOCAL = "쓸 수 있는 로컬 지식 에이전트가 없습니다"
NO_API = "이 요청에 맞는 연결된 업무 시스템이 없습니다"

PICK_SYSTEM = """너는 업무 시스템 API 선택기다. [요청]에 맞는 API 를 [후보]에서 하나 고르고 입력값을 채운다. JSON 으로만 답한다.
출력: {"ref": "후보 id 또는 빈 문자열", "inputs": {"입력 이름": "값"}, "need": "맞는 후보가 없을 때 필요한 시스템 · API 이름(짧게)"}
- 후보의 이름 · 설명이 요청과 맞을 때만 고른다. 맞는 후보가 없으면 ref 는 빈 문자열이고 need 를 적는다.
- '승인 대기 · 꺼짐 · 반려' 표시가 붙은 내 연결은 지금 쓸 수 없다. 맞는 다른 후보가 있으면 그것을 고르고, 없을 때만 그 연결을 고른다.
- inputs 는 그 후보의 [입력값]에 적힌 이름만 쓴다(내 연결은 쿼리 파라미터 이름). 요청에서 알 수 있는 값만 넣고 모르면 뺀다.
- 기간 · 날짜는 입력값 예시의 꼴을 따른다. 오늘은 {today} 이다."""
# 내 연결의 상태 표시(후보 줄 · 화면 문장) / my connection's state labels (candidate lines, user-facing sentences)
STATE_LABEL = {"pending": "승인 대기", "off": "꺼짐", "rejected": "반려"}


def _txt(value, n: int) -> str:
    return value.strip()[:n] if isinstance(value, str) else ""


# ────────────────────────────────────────────────────────
# 로컬 지식 에이전트 / local knowledge agents
# ────────────────────────────────────────────────────────

def run_local(query: str, eff: dict | None, view: str, labels: list[str], extract) -> dict:
    """로컬 지식 에이전트(권한 안의 것, 앞에서 3개)에 묻고 → 답 본문에서 위젯 내용을 뽑는다(숫자는 답 본문에 적힌 것만).
    등록은 됐는데 쓸 수 있는 것이 없으면 need = 권한. extract = widget_data.extract(순환 임포트를 피해 받는다).
    Asks the readable local agents (the first three) and extracts widget content from their answers (numbers only when the answers state
    them). Registered but none readable → need = permission. extract = widget_data.extract (passed in to avoid an import cycle)."""
    from app import knowledge_agents, local_knowledge   # 무거운 모듈은 쓸 때만 / heavy modules only when used
    try:
        agents = knowledge_agents.readable(eff)
        registered = [a for a in knowledge_agents.list_agents() if a.get("enabled")]
    except Exception as e:  # noqa: BLE001
        logger.warning("위젯 로컬 지식 에이전트 목록 실패: %s", type(e).__name__)
        return {"ok": False, "why": "로컬 지식 에이전트 목록을 읽지 못했습니다"}
    if not agents:
        if registered:
            return {"ok": False, "why": "로컬 지식 에이전트를 쓸 권한이 없습니다", "denied": True,
                    "need": {"kind": "permission", "target": "로컬 지식 에이전트", "ref": "p_klocal",
                             "why": "고객 환경 문서를 찾으려면 로컬 지식 에이전트 열람 권한이 필요합니다"}}
        return {"ok": False, "why": NO_LOCAL}
    results = local_knowledge.ask_many([(a, query) for a in agents[:LOCAL_MAX_AGENTS]])
    hits = [r for r in results if r.get("status") == "answer" and r.get("answer")]
    if not hits:
        why = next((r.get("error") for r in results if r.get("error")), "") or "로컬 지식 에이전트에서 찾지 못했습니다"
        return {"ok": False, "why": why[:200]}
    material = "\n\n".join(f"[{i + 1}] ({r['name']})\n{r['answer']}" for i, r in enumerate(hits))[:MATERIAL_CHARS]
    content = extract(query, view, labels, material, facts="\n\n".join(r["answer"] for r in hits))
    if content is None:
        return {"ok": False, "why": "로컬 지식 에이전트의 답에서 위젯에 넣을 내용을 찾지 못했습니다"}
    refs = []
    for r in hits:
        for s in r.get("sources") or []:
            label = _txt(str(s.get("title") or s.get("doc") or s.get("name") or ""), 100) if isinstance(s, dict) else ""
            if label and len(refs) < 6:
                refs.append({"kind": "doc", "label": f"{r['name']} · {label}"[:120], "url": "", "page": None})
    return {"ok": True, **content, "refs": refs or [{"kind": "doc", "label": hits[0]["name"][:120], "url": "", "page": None}]}


# ────────────────────────────────────────────────────────
# 업무 시스템 API / business-system APIs
# ────────────────────────────────────────────────────────

def candidates(owner: str) -> list[dict]:
    """고를 수 있는 API: 관리자가 등록한 조회형 API · MCP 도구(사용 중, 실행형 제외 — 권한 밖이어도 '권한 요청'을 위해 싣되 allowed False)
    + 내 연결(승인 대기 · 꺼짐 · 반려도 싣는다 — 고르면 그 상태를 알리려고, state). [{ref, kind(admin | mine), name, description,
    inputs:[{name, description, example}], allowed, state(active | pending | off | rejected), reject_reason}]
    Pickable APIs: enabled read-type admin APIs and MCP tools (action tools excluded; out-of-permission ones ride with allowed False so a
    permission notice can be shown) plus my connections (pending, off and rejected ones ride too, so picking one explains its state)."""
    out: list[dict] = []
    try:
        allowed = access.allowed_connectors(owner)
        for c in connectors.list_connectors():
            if not c.get("enabled", True) or c.get("kind") != "read":
                continue
            specs = [{"name": s["name"], "description": s.get("description") or "", "example": s.get("example") or ""}
                     for s in flow_api_call.input_specs(c.get("api") or {})][:MAX_INPUTS]
            out.append({"ref": c["id"], "kind": "admin", "name": c["name"][:80], "description": (c.get("description") or "")[:300],
                        "inputs": specs, "allowed": allowed is None or c["id"] in allowed, "state": "active"})
    except Exception as e:  # noqa: BLE001
        logger.warning("위젯 업무 시스템 API 목록 실패: %s", type(e).__name__)
    for p in ac.list_connections(owner):
        out.append({"ref": p["id"], "kind": "mine", "name": p["name"], "description": p["description"] or p["name"],
                    "inputs": [], "allowed": True, "state": p.get("state") or "pending", "reject_reason": p.get("reject_reason") or ""})
    return out


def _cand_lines(cands: list[dict]) -> str:
    lines = []
    for c in cands:
        ins = "; ".join(f"{s['name']}({s['description']}{', 예: ' + s['example'] if s['example'] else ''})" for s in c["inputs"])
        tag = "관리자 등록" if c["kind"] == "admin" else "내 연결" + (f" · {STATE_LABEL[c['state']]}" if c.get("state") in STATE_LABEL else "")
        head = f"- {c['ref']} [{tag}] {c['name']}: {c['description']}"
        lines.append(head + (f"\n  입력값: {ins}" if ins else ("\n  입력값: 쿼리 파라미터(필요할 때만)" if c["kind"] == "mine" else "")))
    return "\n".join(lines)


def pick(query: str, cands: list[dict]) -> dict:
    """후보 중 하나 + 입력값(경량 모델 1회). 실패 · 모르는 id 면 ref '' / one candidate and its inputs (one lite call)"""
    if not cands:
        return {"ref": "", "inputs": {}, "need": ""}
    prompt = f"[요청]\n{query}\n\n[후보]\n{_cand_lines(cands)}"
    try:
        out = llm.generate(prompt, system=PICK_SYSTEM.replace("{today}", kst.now().strftime("%Y-%m-%d")), json_mode=True, tier="lite")
    except Exception as e:  # noqa: BLE001
        logger.warning("위젯 업무 시스템 API 고르기 실패: %s", type(e).__name__)
        return {"ref": "", "inputs": {}, "need": "", "failed": True}
    out = out if isinstance(out, dict) else {}
    ref = out.get("ref") if isinstance(out.get("ref"), str) else ""
    cand = next((c for c in cands if c["ref"] == ref), None)
    if cand is None:
        return {"ref": "", "inputs": {}, "need": _txt(out.get("need"), 60)}
    return {"ref": ref, "inputs": clean_inputs(cand, out.get("inputs")), "need": ""}


def clean_inputs(cand: dict, raw) -> dict:
    """입력값 정리: 관리자 API 는 [입력값] 이름만, 내 연결은 쿼리 이름 꼴만. 글자 · 숫자 값만, 100자까지, 10개까지.
    Cleans inputs: admin APIs keep their declared names, my connections keep query-like names; text or numbers, 100 chars, ten at most."""
    names = {s["name"] for s in cand.get("inputs") or []}
    out: dict[str, str] = {}
    for k, v in (raw.items() if isinstance(raw, dict) else []):
        if len(out) >= MAX_INPUTS or not isinstance(k, str):
            break
        if cand["kind"] == "admin" and k not in names:
            continue
        if cand["kind"] == "mine" and not re.fullmatch(r"[A-Za-z0-9_.\-]{1,60}", k):
            continue
        if isinstance(v, bool) or not isinstance(v, (str, int, float)):
            continue
        val = str(v).strip()[:100]
        if val:
            out[k] = val
    return out


def _execute(cand: dict, inputs: dict, owner: str, query: str) -> dict:
    """고른 API 를 부른다 → {ok, auth, json, text, error}(비밀 없음) / calls the picked API (no secrets in the result)"""
    if cand["kind"] == "mine":
        res = ac.call(owner, cand["ref"], inputs)
        return {"ok": res["ok"], "auth": res.get("auth", False), "json": res.get("json"), "text": res.get("text") or "",
                "error": res.get("error") or "", "missing": res.get("missing", False), "held": res.get("held") or "",
                "reject_reason": res.get("reject_reason") or ""}
    c = connectors.get_connector(cand["ref"])
    if c is None or not c.get("enabled", True) or c.get("kind") != "read":
        return {"ok": False, "auth": False, "json": None, "text": "", "error": "등록된 API 를 찾지 못했습니다", "missing": True}
    secret = connectors.secret_of(c)
    # 채팅 · 워크플로우와 같은 실행 계약(app/tool_runtime): 입력값 기본값 · 형 변환(글자 → 정수 등) · 필수 입력 · 출력 검사(2026-12-02 검토)
    # the same runtime contract as chat and workflows: input defaults, type coercion, required inputs, output checks (review 2026-12-02)
    import asyncio
    from app import tool_contracts, tool_runtime
    try:
        values, missing, _spec = tool_contracts.prepare_inputs(c, inputs, coerce_text=True)
        if missing:
            return {"ok": False, "auth": False, "json": None, "text": "", "error": "필수 입력이 없습니다: " + ", ".join(missing)}
        res = asyncio.run(tool_runtime.call_connector(c, query, owner, values))
    except Exception as e:  # noqa: BLE001 — 입력 · 계약 오류는 한 문장으로 / input or contract errors become one sentence
        return {"ok": False, "auth": False, "json": None, "text": "", "error": ac._mask(str(e), secret)[:200] or "업무 시스템 API 호출이 실패했습니다"}  # noqa: SLF001
    text = ac._mask(res.get("result_text") or res.get("body_text") or "", secret)  # noqa: SLF001
    parsed = res.get("json")
    return {"ok": bool(res.get("ok")), "auth": res.get("status") in (401, 403), "json": ac.mask_value(parsed, secret) if parsed is not None else None,
            "text": text, "error": ac._mask(str(res.get("error") or ""), secret)}  # noqa: SLF001


def _material(res: dict) -> str:
    j = res.get("json")
    if j is not None:
        try:
            return json.dumps(j, ensure_ascii=False, separators=(",", ":"), default=str)[:MATERIAL_CHARS]
        except (TypeError, ValueError):
            pass
    return str(res.get("text") or "")[:MATERIAL_CHARS]


def held_need(name: str, ref: str, state: str, reject_reason: str = "") -> dict:
    """사용 중이 아닌 내 연결 → 하위 에이전트 결과(웹으로 넘어가지 않는다, need = 승인 상태). 2026-12-04 관리자 승인.
    My connection that is not active → the sub-agent result (no web fallback; need = the approval state). 2026-12-04 admin approval."""
    state = state if state in STATE_LABEL else "pending"
    why = {"pending": f"'{name}' 연결은 관리자 승인을 기다리는 중입니다. 승인되면 쓸 수 있습니다",
           "off": f"'{name}' 연결은 관리자가 꺼 두었습니다. 다시 켜지면 쓸 수 있습니다",
           "rejected": f"'{name}' 연결 요청은 반려됐습니다" + (f"(사유: {reject_reason[:120]})" if reject_reason else "")}[state]
    return {"ok": False, "why": why, "held": state, "need": {"kind": "approval", "state": state, "name": name, "ref": ref, "why": why}}


def run_api(query: str, eff: dict | None, owner: str, view: str, labels: list[str], extract, fixed: dict | None = None) -> dict:
    """업무 시스템 API: 후보 고르기(fixed = 다시 가져오기 때 저장된 {ref, inputs} — 모델을 부르지 않는다) → 권한 · 연결 확인 → 호출 → 응답에서
    위젯 내용을 뽑는다(숫자는 응답에 적힌 것만). 맞는 후보가 없으면 need = 연결, 권한 밖이면 need = 권한, 내 연결의 401 · 403 이면 need = 다시 연결,
    내 연결이 승인 대기 · 꺼짐 · 반려면 need = 승인 상태(부르지 않는다, 2026-12-04).
    Business-system APIs: pick a candidate (fixed = the stored {ref, inputs} of a refresh — no model call) → check permission and
    connection → call → extract widget content from the response (numbers only when stated). No matching candidate → need connect;
    outside permissions → need permission; 401/403 on my connection → need reconnect; my connection pending, off or rejected → need
    approval (never called, 2026-12-04)."""
    cands = candidates(owner)
    if fixed:
        cand = next((c for c in cands if c["ref"] == fixed.get("ref")), None)
        if cand is None:
            gone = ac.is_ref(fixed.get("ref"))
            return {"ok": False, "why": "연결이 지워져 다시 가져올 수 없습니다" if gone else "등록된 API 를 찾지 못했습니다",
                    "need": {"kind": "connect", "name": "", "ref": "", "why": "이 위젯이 쓰던 연결이 없습니다. 다시 연결해 주세요"} if gone else None}
        picked = {"ref": cand["ref"], "inputs": clean_inputs(cand, fixed.get("inputs"))}
    else:
        picked = pick(query, cands)
        if picked.get("failed"):
            return {"ok": False, "why": "업무 시스템 API 를 고르지 못했습니다"}
        cand = next((c for c in cands if c["ref"] == picked["ref"]), None)
        if cand is None:
            name = picked.get("need") or ""
            return {"ok": False, "why": NO_API,
                    "need": {"kind": "connect", "name": name, "ref": "",
                             "why": (f"'{name}'" if name else "이 요청에 맞는 업무 시스템") + "에 연결되어 있지 않습니다"}}
    if not cand["allowed"]:
        return {"ok": False, "why": f"'{cand['name']}' API 를 쓸 권한이 없습니다", "denied": True,
                "need": {"kind": "permission", "target": cand["name"], "ref": cand["ref"],
                         "why": f"'{cand['name']}' API 를 쓰려면 관리자가 API 권한을 열어 줘야 합니다"}}
    if cand["kind"] == "mine" and cand.get("state") != "active":   # 승인 대기 · 꺼짐 · 반려 = 부르지 않는다 / never called unless active
        return held_need(cand["name"], cand["ref"], cand.get("state") or "pending", cand.get("reject_reason") or "")
    res = _execute(cand, picked["inputs"], owner, query)
    if not res["ok"]:
        if res.get("held") and cand["kind"] == "mine":   # 고른 뒤 관리자가 껐다(사이) / switched off between the pick and the call
            return held_need(cand["name"], cand["ref"], res["held"], res.get("reject_reason") or "")
        if res.get("auth") and cand["kind"] == "mine":
            return {"ok": False, "why": res["error"] or "인증이 거절됐습니다",
                    "need": {"kind": "connect", "name": cand["name"], "ref": cand["ref"], "why": "키가 바뀌었거나 만료됐습니다. 다시 연결해 주세요"}}
        return {"ok": False, "why": (res["error"] or "업무 시스템 API 호출이 실패했습니다")[:200]}
    material = _material(res)
    if not material.strip():
        return {"ok": False, "why": "업무 시스템 API 응답이 비어 있습니다"}
    content = extract(query, view, labels, f"[{cand['name']} 응답]\n{material}", facts=material)
    if content is None:
        return {"ok": False, "why": f"'{cand['name']}' 응답에서 위젯에 넣을 내용을 찾지 못했습니다"}
    return {"ok": True, **content, "refs": [{"kind": "api", "label": cand["name"][:120], "url": "", "page": None}],
            "api": {"ref": cand["ref"], "inputs": picked["inputs"]}}
