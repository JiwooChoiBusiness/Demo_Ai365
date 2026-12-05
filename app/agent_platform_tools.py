"""AI Agent 플랫폼 데모 · 에이전트에 붙일 수 있는 API 목록(2026-12-04 사용자 결정).

플랫폼 '코딩 플랫폼'(#dev/<id>)의 'API' 칸이 이 목록을 읽는다. 목록의 주인은 관리 센터 'API · MCP 연결'(connectors)이 아니라
리소스 관리 › 업무 자동화에서 등록한 에이전트다(app/work_agents.py · /api/work-agents, 권한 축 p_auto). 그 가운데 **사용 중인 에이전트의
사용 중인 도구**만 플랫폼 API 명세 모양(agent_platform_runtime.ToolSpec 이 받는 모양)으로 바꿔 돌려준다.

허용 판단 근거(사용자 결정: 업무 자동화 관리자가 등록 · 허용한 API만 붙인다): 등록(POST /api/work-agents)은 p_auto 앵커의 관리(2),
수정 · 삭제는 그 에이전트 노드의 관리(2), 탭 자체도 축 안 관리가 있어야 들어온다(work_agents_api). 에이전트 사용 여부(enabled)와
MCP 도구마다 사용 여부도 그 관리자만 바꾼다. 그래서 '등록됨 + 에이전트 사용 중 + 도구 사용 중' = 업무 자동화 관리자가 허용한 것으로 본다.
기본 제공 에이전트는 도구 명세가 있는 것만(M코스메틱 이메일 에이전트 = MCP 도구, 그 탭에서 관리자가 도구마다 사용 여부를 정한다)이고,
교육 에이전트는 앱 안 API 라 명세가 없어 빠진다. 따로 '플랫폼에 공개' 표시는 두지 않았다(필요하면 다음 단계에 업무 자동화 탭에 둔다).

변환 규칙: code = wa:<에이전트 id>:<도구 이름>(워크플로우 도구 키와 같다, 80자 넘으면 줄이고 해시), name = MCP 제목 · 엔드포인트 이름,
group = 등록 에이전트 이름, write = 종류가 실행(action), params = 입력 명세(JSON Schema)의 속성마다 [이름, 형식, 필수|선택, 예시, 설명]
(string → 문자 · 날짜(YYYY-MM-DD 설명 · format date), integer · number → 숫자, boolean → 참거짓, object → 객체, array → 목록; 16개까지,
필수 먼저 남김), sample = 등록한 예시 응답(JSON, 키는 가림) → MCP 출력 명세로 만든 예시 → 입력 명세로 만든 모의 응답 순.
키 · 토큰 · 전체 주소 · 경로 · 헤더는 싣지 않는다(호스트만, 앱 안 데모 서버는 in_app). 읽기만 한다(DB 쓰기 없음).
Azure 로 옮기면 이 목록은 API Management 의 API(제품 · 구독) 목록 자리이고, 연결 비밀은 Key Vault 에 남아 이 응답에 오지 않는다.

The AI Agent platform demo's list of attachable APIs (user decision 2026-12-04). The coding platform's 'API' panel reads it. The owner is
not the Admin Center 'API · MCP connections' but the agents registered under Resource Management › Work automation (app/work_agents.py,
/api/work-agents, the p_auto axis); only the enabled tools of enabled agents are returned, in the platform API spec shape that
agent_platform_runtime.ToolSpec accepts.
Why registered + enabled counts as allowed: registering needs manage(2) on the p_auto anchor, editing and deleting need manage(2) on that
agent's node, and the tab itself needs manage somewhere on the axis; the agent's enabled flag and each MCP tool's enabled flag are set by
those admins too. Built-ins count only when they carry tool specs (the M Cosmetic email agent's MCP tools, enabled per tool in that tab);
the education agent is an in-app API without specs. No separate 'publish to the platform' flag exists yet (a later step could add one).
Mapping: code = wa:<agent id>:<tool name> (the workflow tool key; shortened with a hash past 80 chars), name = the MCP title or endpoint
name, group = the registered agent's name, write = kind action, params = one row per input-schema property (16 at most, required
first), sample = the registered sample (JSON, key masked), else an example from the MCP output schema, else a mock built from the inputs.
Keys, tokens, full addresses, paths and headers are never included (the host only; in-app demo servers are in_app). Read-only.
On Azure this list maps to API Management's APIs (products and subscriptions); connection secrets stay in Key Vault and never reach here.

[계약 / Contract] GET /api/agent-platform/tools?acting_user_id= → {"tools": [...], "count": n, "source": "work-agents"}
  tools[] = {code, name, group, agent_id, builtin, via(api|mcp), host, in_app, kind(read|action), write,
             params[[이름, 형식, 필수|선택, 예시, 설명]], omitted_params, sample{...}, sample_from(registered|output_schema|input_schema),
             description, source: "work-agents"}
  권한 / roles: 플랫폼 역할 developer · admin · operator 만(access.platform_role), runner · none = 403 / developers and up only
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException

from app import agent_platform_runtime as rt
from app import agent_platform_screen as screen
from app import builtin_agents, catalog, flow_api_call, work_agents

logger = logging.getLogger(__name__)
router = APIRouter()

SOURCE = "work-agents"
NO_TOOLS = ("쓸 수 있는 API 목록은 AI Agent 플랫폼의 개발자와 관리자만 볼 수 있습니다. "
            "관리 센터 › 접근 권한 설정에서 받을 수 있습니다.")
MOCK_NOTE = "등록된 예시 응답이 없어 입력값을 그대로 돌려주는 모의 응답입니다."
MOCK_SHAPE = "등록된 예시 응답이 없어 출력 명세의 모양만 갖춘 모의 응답입니다(값은 기본값이라 실제 데이터가 아닙니다)."
# 실행 엔진 명세 한도와 맞춘다(rt.ToolSpec · rt.ParamSpec 의 Field) / limits mirrored from the runtime's ToolSpec and ParamSpec fields
MAX_CODE = 80
MAX_NAME = 80
MAX_PARAM_NAME = 60
MAX_EXAMPLE = 200
MAX_PARAM_DESC = 300
TYPES = {"string": "문자", "integer": "숫자", "number": "숫자", "boolean": "참거짓", "object": "객체", "array": "목록"}
_CTRL = re.compile(r"[\x00-\x1f\x7f]+")
_BASE_URL = re.compile(r"^\{\{\s*base_url\s*\}\}", re.I)


def _line(value: Any, cap: int) -> str:
    """한 줄 글: 제어 문자 → 공백, 앞뒤 공백 제거, 길이 제한 / one line of text, control characters folded, capped"""
    return _CTRL.sub(" ", str(value if value is not None else "")).strip()[:cap]


def _hint(value: Any) -> str:
    """예시 칸 글(글이 아니면 JSON) / the example cell as text (JSON for non-text)"""
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _code(agent_id: str, name: str) -> str:
    """도구 코드 = 워크플로우 도구 키(wa:<에이전트 id>:<이름>), 80자를 넘으면 이름을 줄이고 해시를 붙인다
    the tool code is the workflow tool key; past 80 characters the name is cut and a hash appended"""
    code = work_agents.tool_key(agent_id, name)
    if len(code) <= MAX_CODE:
        return code
    head, tail = work_agents.tool_key(agent_id, ""), "~" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]
    return head + name[:max(1, MAX_CODE - len(head) - len(tail))] + tail


def _host(url: Any) -> tuple[str, bool]:
    """연결 주소 → (호스트[:포트], 앱 안 데모 서버 여부). 경로 · 쿼리 · 사용자 정보는 버린다
    a connection URL → (host[:port], in-app demo server); path, query and user info are dropped"""
    url = str(url or "").strip()
    if _BASE_URL.match(url):
        return "", True
    try:
        parts = urlsplit(url)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return "", False
    return (f"{host}:{port}" if host and port else host), False


def _example(prop: Any, depth: int = 0) -> Any:
    """명세 하나 → 예시 값(examples › default › enum 첫 값 › 형식 기본값) / a schema node → an example value"""
    if not isinstance(prop, dict):
        return ""
    ex = prop.get("examples")
    if isinstance(ex, list) and ex:
        return ex[0]
    if prop.get("default") is not None:
        return prop["default"]
    if isinstance(prop.get("enum"), list) and prop["enum"]:
        return prop["enum"][0]
    kind = prop.get("type")
    if kind in ("integer", "number"):
        return 0
    if kind == "boolean":
        return False
    if kind == "array":
        return []
    if kind == "object":
        props = prop.get("properties") if isinstance(prop.get("properties"), dict) else {}
        return {k: _example(v, depth + 1) for k, v in props.items() if isinstance(k, str)} if depth < 2 else {}
    return ""


def _params(schema: Any) -> tuple[list[list[str]], int]:
    """입력 명세 → 플랫폼 매개변수 행과 뺀 개수(16개까지, 필수 먼저 남기고 순서는 명세 그대로)
    an input schema → platform param rows and how many were left out (16 at most, required kept first, schema order kept)"""
    schema = schema if isinstance(schema, dict) else {}
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    required = {r for r in (schema.get("required") or []) if isinstance(r, str)}
    rows: list[tuple[bool, list[str]]] = []
    skipped = 0
    for name, prop in props.items():
        if not isinstance(name, str) or not name.strip() or len(name) > MAX_PARAM_NAME or _CTRL.search(name):
            skipped += 1
            continue
        prop = prop if isinstance(prop, dict) else {}
        kind = TYPES.get(prop.get("type"), "문자")
        desc = _line(prop.get("description"), MAX_PARAM_DESC)
        if kind == "문자" and ("YYYY-MM-DD" in desc or prop.get("format") == "date"):
            kind = "날짜"
        enum = [v for v in (prop.get("enum") if isinstance(prop.get("enum"), list) else [])
                if isinstance(v, (str, int, float)) and not isinstance(v, bool)]
        if enum and not all(str(v) in desc for v in enum):
            desc = _line((desc + " " if desc else "") + "가능한 값: " + ", ".join(str(v) for v in enum), MAX_PARAM_DESC)
        ex = prop.get("examples")
        example = ex[0] if isinstance(ex, list) and ex else prop.get("default") if prop.get("default") is not None else (enum[0] if enum else "")
        rows.append((name in required, [name, kind, "필수" if name in required else "선택", _line(_hint(example), MAX_EXAMPLE), desc]))
    keep = sorted(sorted(range(len(rows)), key=lambda i: (not rows[i][0], i))[:rt.MAX_PARAMS])
    return [rows[i][1] for i in keep], skipped + len(rows) - len(keep)


def _fit(value: Any) -> dict | None:
    """예시 응답 = JSON 객체(목록 · 값은 감싼다), 한도(rt.MAX_SAMPLE) 안일 때만 / a JSON object within the runtime's sample cap"""
    if isinstance(value, list):
        value = {"items": value}
    elif value is not None and not isinstance(value, dict):
        value = {"result": value}
    if not isinstance(value, dict):
        return None
    return value if len(json.dumps(value, ensure_ascii=False)) <= rt.MAX_SAMPLE else None


def _sample(saved: Any, output_schema: Any, input_schema: Any, secret: str) -> tuple[dict, str]:
    """예시 응답과 출처: 등록한 예시 응답(키 가림) › 출력 명세 예시 › 입력 명세로 만든 모의 응답
    the sample and where it came from: the registered sample (key masked) › the output schema › a mock built from the inputs"""
    if isinstance(saved, str) and saved.strip():
        try:
            parsed = json.loads(saved)
        except ValueError:
            parsed = None
        fit = _fit(flow_api_call.redact(parsed, secret)) if parsed is not None else None
        if fit is not None:
            return fit, "registered"
    if isinstance(output_schema, dict) and isinstance(output_schema.get("properties"), dict) and output_schema["properties"]:
        shaped = _example({**output_schema, "type": "object"})
        if isinstance(shaped, dict):
            shaped.setdefault("mock", MOCK_SHAPE)   # 0 · 빈 값이 실제 데이터처럼 읽히지 않게 / so zeros and blanks are not read as real data
        fit = _fit(shaped)
        if fit:
            return fit, "output_schema"
    out: dict = {"ok": True, "mock": MOCK_NOTE}
    inputs = _example({**input_schema, "type": "object"}) if isinstance(input_schema, dict) else {}
    for k, v in (inputs if isinstance(inputs, dict) else {}).items():
        out.setdefault(k, v)
    return (_fit(out) or {"ok": True, "mock": MOCK_NOTE}), "input_schema"


def _spec(agent: dict, tool: dict, extra: dict, *, builtin: bool) -> dict:
    """등록 에이전트의 도구 하나 → 플랫폼 API 명세(비밀 없음) / one tool of a registered agent → a platform API spec, secret-free"""
    cfg = agent.get("config") or {}
    secret = str((cfg.get("auth") or {}).get("key") or "")
    via = "mcp" if agent.get("method") == "mcp" else "api"
    host, in_app = _host(cfg.get("url") if via == "mcp" else cfg.get("base_url"))
    schema = tool.get("input_schema") if isinstance(tool.get("input_schema"), dict) else {}
    params, omitted = _params(schema)
    sample, sample_from = _sample(extra.get("sample"), tool.get("output_schema"), schema, secret)
    spec = {"code": _code(agent["id"], tool["name"]), "name": _line(extra.get("title") or tool["name"], MAX_NAME) or tool["name"][:MAX_NAME],
            "group": _line(agent.get("name") or agent["id"], MAX_NAME), "agent_id": agent["id"], "builtin": builtin,
            "via": via, "host": host, "in_app": in_app, "kind": tool.get("kind") or "read", "write": tool.get("kind") == "action",
            "params": params, "omitted_params": omitted, "sample": sample, "sample_from": sample_from,
            "description": _line(tool.get("description"), rt.MAX_DESC), "source": SOURCE}
    # 등록 글(설명 · 예시 · 예시 응답)에 연결 키가 섞여 있어도 가린다 / mask the connection key wherever it shows up in the registered text
    return flow_api_call.redact(spec, secret) if secret else spec


def _registered() -> list[tuple[dict, bool]]:
    """(에이전트, 기본 제공 여부): 사용 중인 등록 에이전트 + 도구 명세가 있는 기본 제공 에이전트
    (agent, built-in): the enabled registered agents plus the built-ins that carry tool specs"""
    out: list[tuple[dict, bool]] = []
    try:
        out += [(a, False) for a in work_agents.list_agents() if a.get("enabled", True)]
    except sqlite3.Error as exc:   # 표가 아직 없는 오래된 DB = 등록 없음 / an older DB without the table = nothing registered
        logger.warning("업무 자동화 에이전트 목록을 읽지 못했습니다 / could not read the work agents: %s", type(exc).__name__)
    for aid, label in catalog.WORK_AGENTS:
        try:
            e = builtin_agents.effective(aid)
        except (KeyError, sqlite3.Error):
            continue
        if isinstance(e.get("config"), dict) and e.get("method"):
            out.append(({"id": aid, "name": label, "method": e["method"], "enabled": True, "config": e["config"]}, True))
    return out


def tool_catalog() -> list[dict]:
    """붙일 수 있는 API 전부(등록 순서 그대로) / every attachable API, in registration order"""
    out: list[dict] = []
    seen: set[str] = set()
    for agent, builtin in _registered():
        try:
            cfg = agent.get("config") or {}
            extras: dict[str, dict] = {}
            if agent.get("method") == "mcp":
                for t in cfg.get("tools") or []:
                    if isinstance(t, dict) and t.get("name"):
                        extras[t["name"]] = {"title": t.get("title")}
            else:
                for ep in cfg.get("endpoints") or []:
                    if isinstance(ep, dict) and ep.get("name"):
                        extras[ep["name"]] = {"sample": ep.get("sample")}
            for tool in work_agents.tools_of(agent):
                if not tool.get("enabled", True):
                    continue
                spec = _spec(agent, tool, extras.get(tool["name"], {}), builtin=builtin)
                if spec["code"] not in seen:
                    seen.add(spec["code"])
                    out.append(spec)
        except Exception as exc:  # noqa: BLE001 - 에이전트 하나가 망가져도 목록은 나온다 / one broken agent never hides the rest
            logger.warning("업무 자동화 에이전트 도구 변환 실패 / tool conversion failed (%s): %s", agent.get("id"), type(exc).__name__)
    return out


@router.get("/api/agent-platform/tools")
def platform_tools(acting_user_id: str = "") -> dict:
    """코딩 플랫폼의 'API' 칸 목록(맨 위 계약). 역할을 먼저 보고(개발자 이상), 목록은 그때그때 저장소에서 읽는다.
    The coding platform's API panel list (contract at the top): the role first (developers and up), then a fresh read of the store."""
    role = screen.role_of(screen._actor(acting_user_id) or "")  # noqa: SLF001 - 같은 플랫폼의 보기 사용자 규칙 / the platform's view-as rule
    if role not in screen.BUILD_ROLES:
        raise HTTPException(403, rt.NO_PLATFORM if role == "none" else NO_TOOLS)
    tools = tool_catalog()
    return {"tools": tools, "count": len(tools), "source": SOURCE}
