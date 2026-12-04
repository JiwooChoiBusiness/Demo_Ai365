"""위젯 에이전트의 연결 · 비밀 보관소 · 관리자 승인(2026-12-02, 승인 2026-12-04 — 계약 = docs/widget-agent.md 16 · 17절).

위젯 에이전트(오케스트레이터)가 하위 에이전트를 부르다 연결 정보(API 키)가 모자라면 사용자에게 요청한다. 이 모듈은 그 답의 받는 쪽이다.
- 내 연결(개인 API 연결): 사용자가 비밀 입력 카드에 넣은 GET 주소 하나 + 인증 방식 + 키(+ 요청 사유). 키는 **보관소에만** 암호화해 두고(Fernet),
  목록 · 수정 응답 · 모델 입력 · 로그 · 대화 저장본 어디에도 값을 싣지 않는다. 모델은 'pc_…' 핸들과 상태만 본다.
- 받자마자 시험 호출: 시험이 성공해야 저장한다(성공하지 못한 연결은 남기지 않는다). 다시 연결(키 바꾸기)도 같다.
- 관리자 승인(2026-12-04 사용자 결정): 사용자가 직접 넣은 외부 API 는 '승인 대기'로 저장되고, 그룹웨어 에이전트 관리자(mgmt.p_gw) · 슈퍼관리자가
  승인해야 쓸 수 있다. 슈퍼관리자가 만든 연결은 바로 승인. 승인은 그때의 주소에 묶이고(approved_url — 주소 · 호스트가 바뀌면 다시 승인 대기),
  키만 바꾸는 다시 연결은 승인을 그대로 둔다. 관리자는 끄거나(바로 못 쓴다) 지울 수 있다(키도 함께 사라진다). 상태 = pending · active · off · rejected.
  예전의 '관리자에게 요청'(이름만 적는 연결 · 권한 요청)은 없앴다.
- 호출: GET 만, 리다이렉트를 따르지 않고, 사내망 · 내부 주소는 막는다(flow_api_call.check_url — 데모 가상 API /mock/… 만 예외).
  모델이 고른 쿼리 값은 인증 이름과 겹치지 않게 붙인다. 401 · 403 은 '다시 연결 필요'(auth)로 적는다. 사용 중(active)이 아니면 부르지 않는다.
- 주인 = 뷰애즈 신원(acting_user_id, '' = 데모 기본 사용자 = 슈퍼관리자). 남의 연결은 보이지도 쓰이지도 않는다(관리자 화면은 호스트까지만).
- 암호 키: 환경 변수 AGENT_SECRET_KEY(Fernet 키), 없으면 DB 옆 agent_secret.key 파일을 한 번 만들어 쓴다(저장소에 올리지 않는다 — *.key).

The widget agent's connections, secret vault and admin approval (2026-12-02, approval 2026-12-04; contract = docs/widget-agent.md
sections 16 and 17). When a sub-agent lacks connection details (an API key), the widget agent (the orchestrator) asks the user; this
module receives the answer.
- My connections: one GET URL + an auth scheme + a key (+ a request reason) that the user typed into the secret card. The key lives
  **only in the vault**, encrypted (Fernet); no list or edit response, model input, log or saved conversation ever carries the value.
  The model sees the 'pc_…' handle and the status only.
- Tested on arrival: a connection is stored only after a successful test call (reconnecting is the same).
- Admin approval (user decision 2026-12-04): an external API a user adds is stored as pending and becomes usable only after a groupware
  agent admin (mgmt.p_gw) or the super admin approves it; the super admin's own connections are approved at once. An approval is bound to
  the URL it was given for (approved_url: a changed URL or host goes back to pending); a key-only reconnect keeps it. Admins can switch a
  connection off (unusable at once) or delete it (the key goes too). States: pending, active, off, rejected. The old name-only
  'ask an admin' requests (connections and permissions) are gone.
- Calls: GET only, no redirects, private and internal addresses blocked (flow_api_call.check_url; only the demo mock APIs /mock/…
  pass). Query values the model picked never replace the auth parameter. 401 and 403 are recorded as 'needs reconnecting' (auth).
  Nothing is called unless the connection is active.
- Owner = the view-as identity (acting_user_id, '' = the demo default user = the super admin); other people's connections are never
  listed or used (the admin screen sees the host, never the full URL or the key).
- Encryption key: the AGENT_SECRET_KEY environment variable (a Fernet key), else an agent_secret.key file created once next to the DB
  (never committed: *.key).
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import threading
import time
from pathlib import Path

import httpx
from cryptography.fernet import Fernet, InvalidToken

from app import db, flow_api_call, kst

logger = logging.getLogger("ai365.agent_connections")
# httpx 는 INFO 에서 요청 주소(쿼리 키 포함)를 적는다 — 루트 로거를 INFO 로 바꿔도 키가 남지 않게(2026-12-02 검토)
# httpx logs request URLs (query keys included) at INFO; pinned to WARNING so a root INFO handler never records a key (review 2026-12-02)
logging.getLogger("httpx").setLevel(logging.WARNING)

AUTH_TYPES = ("none", "bearer", "header", "query")
AUTH_LABEL = {"none": "인증 없음", "bearer": "Authorization: Bearer", "header": "헤더", "query": "쿼리 파라미터"}
STATUSES = ("ok", "auth", "fail")
# 승인(2026-12-04): 저장값 approval · 보이는 상태 state / approval (2026-12-04): the stored approval and the state shown
APPROVALS = ("pending", "approved", "rejected")
STATES = ("pending", "active", "off", "rejected")
# 쓸 수 없는 상태의 까닭(하위 에이전트 · 화면) / why a connection that is not active cannot be used (sub-agents, screens)
HELD_WHY = {"pending": "관리자 승인을 기다리는 중입니다", "off": "관리자가 이 연결을 껐습니다", "rejected": "관리자가 이 연결 요청을 반려했습니다"}
NOT_FOUND = "연결을 찾지 못했습니다"
MAX_CONNECTIONS = 20          # 한 사람의 연결 수 / connections per owner
MAX_NAME, MAX_URL, MAX_DESC, MAX_SECRET, MAX_WHY = 40, 500, 300, 500, 200
MAX_PARAMS, MAX_PARAM_VALUE = 10, 100
MAX_BODY = 200_000            # 응답 본문 상한(바이트) / response body cap (bytes)
TIMEOUT = 15                  # 읽기 한 번의 시간 제한(초) / per-read timeout (s)
DEADLINE = 20                 # 호출 전체의 시간 제한(초) — 조금씩 흘려 보내는 느린 응답도 끊는다 / the whole call's deadline (s)
MIN_SECRET = 8                # 키 최소 길이(짧은 키는 가림이 숫자를 깨뜨린다) / shortest key (short keys mangle numbers when masked)
_KEYISH_QUERY = re.compile(r"^(?:api[_-]?key|apikey|key|token|access[_-]?token|auth|secret|password|passwd|appid|app[_-]?key|sig|signature|client[_-]?secret)$", re.I)
TRANSPORT = None              # 테스트 주입 지점(httpx 전송), 운영에서는 None / test injection point; None in production
_HEADER_NAME = re.compile(r"^[A-Za-z0-9-]{1,60}$")
_QUERY_NAME = re.compile(r"^[A-Za-z0-9_.\-]{1,60}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_REF = re.compile(r"^pc_[0-9a-f]{12}$")
_FORBIDDEN_HEADERS = {"host", "content-length", "cookie", "connection", "transfer-encoding"}


class ConnError(ValueError):
    """사용자에게 보일 거절 사유(status = HTTP 상태) / a user-facing refusal (status = the HTTP status)"""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


# ────────────────────────────────────────────────────────
# 암호화 / encryption
# ────────────────────────────────────────────────────────
_FERNET: dict[str, Fernet] = {}
_KEY_LOCK = threading.Lock()


def _key_path() -> Path:
    return Path(db.DB_PATH).parent / "agent_secret.key"


def _fernet() -> Fernet:
    """보관소 암호 키: AGENT_SECRET_KEY, 없으면 DB 옆 파일(처음이면 만든다). 키는 경로마다 한 번만 읽는다.
    The vault key: AGENT_SECRET_KEY, else a file next to the DB (created the first time); read once per path."""
    env = (os.getenv("AGENT_SECRET_KEY") or "").strip()
    if env:
        cached = _FERNET.get("env")
        if cached is None:
            cached = _FERNET["env"] = Fernet(env.encode("ascii"))
        return cached
    path = _key_path()
    tag = str(path)
    with _KEY_LOCK:
        if tag in _FERNET:
            return _FERNET[tag]
        if path.exists():
            key = path.read_bytes().strip()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            key = Fernet.generate_key()
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(key)
        _FERNET[tag] = Fernet(key)
        return _FERNET[tag]


def _seal(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii") if secret else ""


def _open(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        logger.warning("연결 비밀을 풀지 못했습니다(키가 바뀌었을 수 있음) / a connection secret could not be decrypted")
        return ""


# ────────────────────────────────────────────────────────
# 저장소 / store
# ────────────────────────────────────────────────────────

# 승인 칸(2026-12-04). 기본값은 '승인 대기'(빠뜨려도 쓰이지 않는 쪽) — 예전 줄은 _migrate_approval 이 한 번에 승인 · 사용 중으로 옮긴다.
# The approval columns (2026-12-04). The default is pending (fail-closed); rows from before are moved to approved + enabled once by _migrate_approval.
_APPROVAL_COLUMNS = (
    ("approval", "TEXT NOT NULL DEFAULT 'pending'"),   # pending · approved · rejected
    ("enabled", "INTEGER NOT NULL DEFAULT 1"),         # 관리자의 켜기 · 끄기 / the admin's on-off switch
    ("reason", "TEXT NOT NULL DEFAULT ''"),            # 요청 사유(사용자가 적는다, 200자) / the user's request reason (200 chars)
    ("approved_url", "TEXT NOT NULL DEFAULT ''"),      # 승인한 주소 — 지금 주소와 다르면 승인 대기 / the approved URL; a different URL is pending again
    ("decided_by", "TEXT NOT NULL DEFAULT ''"),        # 승인 · 반려한 사람(이름, 빈 값 = 자동 승인) / who approved or rejected ('' = automatic)
    ("decided_at", "TEXT NOT NULL DEFAULT ''"),        # 그 시각(KST) / when (KST)
    ("reject_reason", "TEXT NOT NULL DEFAULT ''"),     # 반려 사유 / the rejection reason
)


def init_agent_connections() -> None:
    """표 만들기 + 승인 칸 이관. 예전의 agent_requests 표(관리자 요청, 2026-12-04 폐지)는 새로 만들지 않고, 있던 표는 지우지 않는다.
    Creates the table and migrates the approval columns. The old agent_requests table (admin requests, retired 2026-12-04) is no longer
    created; an existing one is left untouched."""
    cols = ",\n".join(f"              {n} {d}" for n, d in _APPROVAL_COLUMNS)
    with db._conn() as conn:  # noqa: SLF001
        conn.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS agent_connections(
              id TEXT PRIMARY KEY,
              owner TEXT NOT NULL,
              name TEXT NOT NULL,
              url TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '',
              auth_type TEXT NOT NULL DEFAULT 'none',
              auth_name TEXT NOT NULL DEFAULT '',
              secret TEXT NOT NULL DEFAULT '',
              status TEXT NOT NULL DEFAULT 'ok',
              last_ok_at TEXT NOT NULL DEFAULT '',
              last_error TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
{cols},
              UNIQUE(owner, name)
            );
            CREATE INDEX IF NOT EXISTS idx_agent_connections_owner ON agent_connections(owner, created_at);
            """
        )
    _migrate_approval()


def _migrate_approval() -> None:
    """승인 칸이 없던 표(2026-12-02 판)에 칸을 더하고, 있던 연결은 모두 승인 · 사용 중으로 둔다(사용자 결정). 한 트랜잭션이라 도중에 멈추면
    아무것도 바뀌지 않는다. 칸이 이미 있으면 아무 일도 하지 않는다.
    Adds the approval columns to a table from before (the 2026-12-02 shape) and marks every existing connection approved and enabled (user
    decision), in one transaction so an interruption changes nothing. A no-op once the columns exist."""
    with db._conn() as conn:  # noqa: SLF001
        have = {r[1] for r in conn.execute("PRAGMA table_info(agent_connections)")}
        if "approval" in have:
            return
        conn.execute("BEGIN IMMEDIATE")
        for name, decl in _APPROVAL_COLUMNS:
            if name not in have:
                conn.execute(f"ALTER TABLE agent_connections ADD COLUMN {name} {decl}")
        # 자동 승인(decided_by 빈 값) · 승인 시각 = 만든 시각 / automatic approval (empty decided_by), approved when created
        conn.execute("UPDATE agent_connections SET approval = 'approved', enabled = 1, approved_url = url, decided_by = '',"
                     " decided_at = created_at, reject_reason = ''")


def _own(owner) -> str:
    return str(owner or "").strip()


def is_super(owner) -> bool:
    """access.resolve_eff 와 같은 규칙(DB 를 읽지 않는다): 빈 값 · 숫자가 아닌 신원 = 슈퍼관리자(데모) — 그 사람이 만든 연결은 바로 승인.
    The access.resolve_eff rule without reading the DB: an empty or non-numeric identity is the super admin (demo), whose connections are
    approved at once."""
    return not _own(owner).isdigit()


def state_of(row: dict) -> str:
    """연결의 지금 상태 → pending · active · off · rejected. 승인은 그때의 주소에 묶인다: 주소가 바뀌었으면(approved_url ≠ url) 다시 승인 대기.
    A connection's state → pending, active, off or rejected. An approval is bound to its URL: a changed URL (approved_url ≠ url) is pending again."""
    if row.get("approval") == "rejected":
        return "rejected"
    if row.get("approval") != "approved" or not row.get("url") or row.get("approved_url") != row.get("url"):
        return "pending"
    return "active" if row.get("enabled") else "off"


def _txt(value, n: int) -> str:
    return _CTRL.sub(" ", value).strip()[:n] if isinstance(value, str) else ""


def _mask(text: str, secret: str) -> str:
    """글에서 비밀을 가린다(그대로 · base64 · JSON · 퍼센트 인코딩 꼴) / hides the secret in text, encoded forms too"""
    text = str(text or "")
    for form in flow_api_call.secret_forms(secret):
        text = text.replace(form, "••••••")
    return text


def mask_value(value, secret: str):
    """JSON 값 안의 비밀을 값으로만 가린다(키 이름으로 가리지 않는다 — total_tokens 같은 항목이 사라지지 않게)
    masks a secret inside JSON values by value only (never by key name, so fields such as total_tokens survive)"""
    if not secret:
        return value
    if isinstance(value, dict):
        return {_mask(k, secret) if isinstance(k, str) else k: mask_value(v, secret) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_value(v, secret) for v in value]
    if isinstance(value, str):
        return _mask(value, secret)
    return value


def public(row: dict) -> dict:
    """비밀 없는 연결 레코드(주인의 목록 · 모델 · 화면용). state = 승인 상태(pending · active · off · rejected), status = 마지막 호출 결과.
    A secret-free connection record for the owner's list, the model and the screen; state = the approval state, status = the last call."""
    return {"id": row["id"], "name": row["name"], "url": row["url"], "description": row["description"],
            "auth_type": row["auth_type"], "auth_name": row["auth_name"], "has_secret": bool(row.get("secret")),
            "status": row["status"], "last_ok_at": row["last_ok_at"], "last_error": row["last_error"],
            "state": state_of(row), "reason": row.get("reason") or "", "reject_reason": row.get("reject_reason") or "",
            "decided_at": row.get("decided_at") or "", "created_at": row["created_at"], "updated_at": row["updated_at"]}


def _rows(owner: str) -> list[dict]:
    with db._conn() as conn:  # noqa: SLF001
        rows = conn.execute("SELECT * FROM agent_connections WHERE owner = ? ORDER BY created_at, rowid", (_own(owner),)).fetchall()
    return [dict(r) for r in rows]


def _row(owner: str, ref: str) -> dict | None:
    if not isinstance(ref, str) or not _REF.fullmatch(ref):
        return None
    with db._conn() as conn:  # noqa: SLF001
        r = conn.execute("SELECT * FROM agent_connections WHERE id = ? AND owner = ?", (ref, _own(owner))).fetchone()
    return dict(r) if r else None


def list_connections(owner: str) -> list[dict]:
    return [public(r) for r in _rows(owner)]


def get_connection(owner: str, ref: str) -> dict | None:
    r = _row(owner, ref)
    return public(r) if r else None


def is_ref(ref) -> bool:
    return isinstance(ref, str) and bool(_REF.fullmatch(ref))


def _norm_url(value) -> str:
    url = _txt(value, MAX_URL + 1)
    if not url:
        raise ConnError("API 주소를 입력해 주세요")
    if len(url) > MAX_URL:
        raise ConnError(f"API 주소는 {MAX_URL}자까지 쓸 수 있습니다")
    if not url.lower().startswith(("http://", "https://")):
        raise ConnError("API 주소는 http:// 또는 https:// 로 시작해야 합니다")
    try:
        u = httpx.URL(url)
    except Exception as exc:  # noqa: BLE001
        raise ConnError("API 주소 형식이 올바르지 않습니다") from exc
    if u.userinfo:   # 주소 속 계정 · 비밀번호는 암호화되지 않은 채 남는다 / credentials in the URL would be stored in clear
        raise ConnError("주소에 계정 정보를 넣을 수 없습니다. 키는 키 칸에 넣어 주세요")
    if any(_KEYISH_QUERY.fullmatch(k) for k, _v in u.params.multi_items()):
        raise ConnError("키는 주소가 아니라 키 칸에 넣어 주세요(인증 방식 = 쿼리 파라미터)")
    try:
        _vet(url)
    except ValueError as exc:
        raise ConnError(str(exc)) from exc
    return url


def _norm_auth(auth_type, auth_name, secret, *, need_secret: bool = True) -> tuple[str, str, str]:
    a_type = auth_type if auth_type in AUTH_TYPES else None
    if a_type is None:
        raise ConnError("인증 방식이 올바르지 않습니다")
    name = _txt(auth_name, 61)
    if a_type == "header":
        if not _HEADER_NAME.fullmatch(name) or name.lower() in _FORBIDDEN_HEADERS:
            raise ConnError("헤더 이름이 올바르지 않습니다(영문 · 숫자 · '-' 만, 예: X-API-Key)")
    elif a_type == "query":
        if not _QUERY_NAME.fullmatch(name):
            raise ConnError("쿼리 파라미터 이름이 올바르지 않습니다(예: api_key)")
    else:
        name = "Authorization" if a_type == "bearer" else ""
    key = secret if isinstance(secret, str) else ""
    key = key.strip()
    if a_type == "none":
        return a_type, name, ""
    if not key:
        if need_secret:
            raise ConnError("API 키를 입력해 주세요")
        return a_type, name, ""
    if len(key) > MAX_SECRET or _CTRL.search(key):
        raise ConnError(f"API 키는 줄바꿈 없이 {MAX_SECRET}자까지 넣을 수 있습니다")
    if not all(0x21 <= ord(ch) <= 0x7E for ch in key):   # 헤더에 실을 수 없는 글자(전각 · 폭 없는 공백 …)는 500 대신 안내 / never a 500
        raise ConnError("API 키에는 영문 · 숫자 · 기호만 넣을 수 있습니다(빈칸이나 보이지 않는 글자가 섞였는지 확인해 주세요)")
    if len(key) < MIN_SECRET:
        raise ConnError(f"API 키는 {MIN_SECRET}자 이상이어야 합니다")
    return a_type, name, key


# ────────────────────────────────────────────────────────
# 호출 / calls
# ────────────────────────────────────────────────────────

def _params(params, auth_type: str, auth_name: str) -> list[tuple[str, str]]:
    """모델이 고른 쿼리 값: 이름 형식 · 개수 · 길이를 지키고, 인증 이름과 겹치는 것은 버린다 / the model's query values, never the auth name"""
    out: list[tuple[str, str]] = []
    for k, v in (params.items() if isinstance(params, dict) else []):
        if len(out) >= MAX_PARAMS:
            break
        if not isinstance(k, str) or not _QUERY_NAME.fullmatch(k) or (auth_type == "query" and k == auth_name):
            continue
        if isinstance(v, bool) or not isinstance(v, (str, int, float)):
            continue
        val = _txt(str(v), MAX_PARAM_VALUE)
        if val:
            out.append((k, val))
    return out


def _public_ip(ip) -> bool:
    from app import browse   # 파일 창 웹 탭의 공용 주소 판정(IPv6 우회 꼴 포함) / the web tab's public-address rule
    return browse._public(ip)  # noqa: SLF001


def _vet(url: str) -> tuple[httpx.URL, list[str]]:
    """주소 검사 → (httpx.URL, 접속할 IP). 경로 규칙은 flow_api_call.check_url, 주소는 한 번만 찾아 그 IP 로만 접속한다(찾기와 접속 사이에 답이
    바뀌는 틈을 막는다 — 2026-12-02 검토). 공용 주소만, 예외는 루프백의 데모 가상 API /mock/… 와 FLOW_API_ALLOW_PRIVATE.
    Vets a URL → (httpx.URL, the vetted IPs in resolver order): path rules from flow_api_call.check_url, the name is resolved once and only that IP is
    used (closing the re-resolution gap, review 2026-12-02); public addresses only, except loopback /mock/… and FLOW_API_ALLOW_PRIVATE."""
    flow_api_call.check_url(url)
    u = httpx.URL(url)
    port = u.port if u.port is not None else (443 if u.scheme == "https" else 80)
    host = u.raw_host.decode("ascii", "replace")
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OverflowError) as exc:
        raise ValueError(f"주소를 찾을 수 없습니다: {host}") from exc
    mock = u.raw_path.split(b"?", 1)[0].decode("ascii", "replace").startswith("/mock/")
    ips = []
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not (_public_ip(ip) or (mock and ip.is_loopback) or flow_api_call._allow_private()):  # noqa: SLF001
            raise ValueError("사내망·내부 주소로는 호출할 수 없습니다 (데모 가상 API /mock/… 는 허용)")
        ips.append(str(ip))
    if not ips:
        raise ValueError(f"주소를 찾을 수 없습니다: {host}")
    return u, list(dict.fromkeys(ips))   # 모두 검사를 지난 주소, 찾은 차례대로 / every one vetted, in resolver order


def _request(url: str, auth_type: str, auth_name: str, secret: str, params=None) -> dict:
    """GET 한 번 → {ok, status, auth, json, text, error}. 주소의 쿼리는 그대로 두고 모델이 고른 값(겹치지 않는 이름만)을 붙인 뒤 인증을 마지막에
    붙인다(httpx 는 params 를 주면 주소의 쿼리를 통째로 바꾼다 — 2026-12-02 검토). 검사한 IP 로만 접속하고(Host · SNI 는 원래 이름), 본문은
    MAX_BODY 바이트 · 전체 DEADLINE 초까지. 비밀은 결과 어디에도 싣지 않는다(JSON 은 값으로 가린다).
    One GET → {ok, status, auth, json, text, error}. The URL's own query stays, the model's values (non-colliding names) follow and auth
    comes last (httpx replaces a URL's query whenever params are given; review 2026-12-02). Only the vetted IP is used (Host and SNI keep
    the name); the body is read up to MAX_BODY bytes within DEADLINE seconds overall. No secret anywhere in the result."""
    out = {"ok": False, "status": None, "auth": False, "json": None, "text": "", "error": ""}
    try:
        u, ips = _vet(url)
    except ValueError as exc:
        out["error"] = str(exc)
        return out
    headers = {"Accept": "application/json", "Host": u.netloc.decode("ascii")}
    pairs = list(u.params.multi_items())
    have = {k for k, _v in pairs}
    pairs += [(k, v) for k, v in _params(params, auth_type, auth_name) if k not in have]
    if auth_type == "bearer" and secret:
        headers["Authorization"] = "Bearer " + secret
    elif auth_type == "header" and secret:
        headers[auth_name] = secret
    elif auth_type == "query" and secret:
        pairs = [(k, v) for k, v in pairs if k != auth_name] + [(auth_name, secret)]
    ext = {"sni_hostname": u.raw_host.decode("ascii")} if u.scheme == "https" else {}
    t0 = time.monotonic()
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False, trust_env=False, transport=TRANSPORT) as client:
            # 검사를 지난 주소만 차례로(접속이 안 되면 다음 — localhost 가 ::1 을 먼저 주는데 서버가 IPv4 만 들을 때, 8012 실검증)
            # vetted addresses only, in order; a refused connect moves to the next (localhost gives ::1 first while the server listens on IPv4)
            for n, ip in enumerate(ips):
                target = u.copy_with(host=ip, params=pairs) if pairs else u.copy_with(host=ip)
                try:
                    with client.stream("GET", target, headers=headers, extensions=ext) as r:
                        buf = bytearray()
                        for chunk in r.iter_bytes():
                            buf.extend(chunk)
                            if len(buf) >= MAX_BODY:
                                break
                            if time.monotonic() - t0 > DEADLINE:
                                raise httpx.ReadTimeout("deadline")
                        status, enc = r.status_code, r.encoding or "utf-8"
                    break
                except httpx.ConnectError:
                    if n == len(ips) - 1 or time.monotonic() - t0 > DEADLINE:
                        raise
    except httpx.TimeoutException:
        out["error"] = f"응답이 {DEADLINE}초 안에 끝나지 않았습니다"
        return out
    except httpx.HTTPError as exc:
        out["error"] = _mask(f"연결하지 못했습니다({type(exc).__name__})", secret)
        return out
    out["status"] = status
    try:
        text = bytes(buf[:MAX_BODY]).decode(enc, errors="replace")
    except LookupError:
        text = bytes(buf[:MAX_BODY]).decode("utf-8", errors="replace")
    out["text"] = _mask(text, secret)
    if text.lstrip()[:1] in ("{", "["):
        try:
            out["json"] = mask_value(json.loads(text), secret)   # 먼저 읽고 값으로 가린다(가림이 JSON 을 깨지 않게) / parse, then mask values
        except ValueError:
            out["json"] = None
    if status in (401, 403):
        out["auth"] = True
        out["error"] = f"인증이 거절됐습니다(HTTP {status}). 키를 확인해 주세요"
    elif 300 <= status < 400:
        out["error"] = f"다른 주소로 넘기는 응답(HTTP {status})은 따르지 않습니다. 최종 주소를 넣어 주세요"
    elif not 200 <= status < 300:
        out["error"] = f"API 가 오류를 돌려주었습니다(HTTP {status})"
    else:
        out["ok"] = True
    return out


def _summary(res: dict) -> dict:
    """화면에 보일 시험 결과 요약(본문 대신 최상위 항목 이름만) / the test summary for the screen (top-level field names, not the body)"""
    j = res.get("json")
    fields = list(j.keys())[:12] if isinstance(j, dict) else ([] if j is None else [f"목록 {len(j)}건"] if isinstance(j, list) else [])
    return {"ok": bool(res.get("ok")), "status": res.get("status"), "error": res.get("error") or "", "fields": [str(f)[:40] for f in fields]}


def _set_status(owner: str, ref: str, res: dict) -> None:
    status = "ok" if res.get("ok") else "auth" if res.get("auth") else "fail"
    now = kst.now_iso()
    with db._conn() as conn:  # noqa: SLF001
        if status == "ok":
            conn.execute("UPDATE agent_connections SET status = 'ok', last_ok_at = ?, last_error = '' WHERE id = ? AND owner = ?",
                         (now, ref, _own(owner)))
        else:
            conn.execute("UPDATE agent_connections SET status = ?, last_error = ? WHERE id = ? AND owner = ?",
                         (status, _txt(res.get("error"), MAX_WHY), ref, _own(owner)))


def call(owner: str, ref: str, params=None) -> dict:
    """내 연결로 GET 한 번 → {ok, status, auth, json, text, error, name}. 없거나 남의 연결이면 ok False(예외를 던지지 않는다).
    사용 중(active)이 아니면(승인 대기 · 꺼짐 · 반려) 부르지 않고 held = 그 상태(+ reject_reason)를 돌려준다(2026-12-04).
    One GET through my connection → {ok, status, auth, json, text, error, name}; a missing or foreign connection gives ok False. A
    connection that is not active (pending, off, rejected) is never called: held = that state (+ reject_reason) comes back (2026-12-04)."""
    row = _row(owner, ref)
    if row is None:
        return {"ok": False, "status": None, "auth": False, "json": None, "text": "", "error": NOT_FOUND, "name": "", "missing": True}
    state = state_of(row)
    if state != "active":
        return {"ok": False, "status": None, "auth": False, "json": None, "text": "", "name": row["name"], "held": state,
                "reject_reason": row.get("reject_reason") or "", "error": f"'{row['name']}' 연결은 지금 쓸 수 없습니다: {HELD_WHY[state]}"}
    secret = _open(row["secret"])
    if row["auth_type"] != "none" and not secret:
        res = {"ok": False, "status": None, "auth": True, "json": None, "text": "", "error": "저장된 키를 읽지 못했습니다. 다시 연결해 주세요"}
    else:
        res = _request(row["url"], row["auth_type"], row["auth_name"], secret, params)
    _set_status(owner, ref, res)
    return {**res, "name": row["name"]}


def create(owner: str, raw) -> tuple[dict, dict]:
    """연결 만들기: 검사 → 시험 호출(성공해야 저장) → (연결, 시험 요약). 실패는 ConnError(시험 실패도 사유와 함께).
    저장은 '승인 대기'(관리자가 승인해야 쓴다, 2026-12-04), 슈퍼관리자(is_super)가 만든 것만 바로 승인. raw.reason = 요청 사유(200자, 비워도 된다).
    Creates a connection: validate → test call (stored only on success) → (connection, test summary). Failures raise ConnError. It is
    stored as pending (an admin must approve it, 2026-12-04), except that the super admin's own is approved at once. raw.reason = the
    request reason (200 chars, optional)."""
    raw = raw if isinstance(raw, dict) else {}
    owner = _own(owner)
    name = _txt(raw.get("name"), MAX_NAME + 1)
    if not name:
        raise ConnError("연결 이름을 입력해 주세요")
    if len(name) > MAX_NAME:
        raise ConnError(f"연결 이름은 {MAX_NAME}자까지 쓸 수 있습니다")
    url = _norm_url(raw.get("url"))
    a_type, a_name, secret = _norm_auth(raw.get("auth_type"), raw.get("auth_name"), raw.get("secret"))
    desc = _txt(raw.get("description"), MAX_DESC)
    reason = _txt(raw.get("reason"), MAX_WHY)
    have = _rows(owner)
    if len(have) >= MAX_CONNECTIONS:
        raise ConnError(f"연결은 한 사람당 {MAX_CONNECTIONS}개까지 만들 수 있습니다")
    if any(r["name"] == name for r in have):
        raise ConnError("같은 이름의 연결이 이미 있습니다. 다른 이름을 쓰거나 그 연결을 다시 연결해 주세요")
    res = _request(url, a_type, a_name, secret)
    test = _summary(res)
    if not res["ok"]:
        raise ConnError("시험 호출이 실패해 저장하지 않았습니다: " + (res["error"] or "응답을 받지 못했습니다"))
    ref = "pc_" + secrets.token_hex(6)
    now = kst.now_iso()
    auto = is_super(owner)   # 슈퍼관리자 = 자동 승인(decided_by 빈 값) / the super admin = automatic approval (empty decided_by)
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("INSERT INTO agent_connections(id, owner, name, url, description, auth_type, auth_name, secret, status,"
                     " last_ok_at, last_error, created_at, updated_at, approval, enabled, reason, approved_url, decided_by, decided_at,"
                     " reject_reason) VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'ok', ?, '', ?, ?, ?, 1, ?, ?, '', ?, '')",
                     (ref, owner, name, url, desc, a_type, a_name, _seal(secret), now, now, now,
                      "approved" if auto else "pending", reason, url if auto else "", now if auto else ""))
    return get_connection(owner, ref), test


def reconnect(owner: str, ref: str, raw) -> tuple[dict, dict]:
    """다시 연결(키 바꾸기): 새 키로 시험 → 성공하면 바꾼다. 없거나 남의 연결이면 ConnError 404. 주소는 바뀌지 않으므로 승인 상태는 그대로다.
    Reconnect (a new key): tested first and replaced on success; a missing or foreign connection is a 404 ConnError. The URL never
    changes here, so the approval state stays as it was."""
    row = _row(owner, ref)
    if row is None:
        raise ConnError(NOT_FOUND, 404)
    raw = raw if isinstance(raw, dict) else {}
    _, _, secret = _norm_auth(row["auth_type"], row["auth_name"], raw.get("secret"))
    res = _request(row["url"], row["auth_type"], row["auth_name"], secret)
    test = _summary(res)
    if not res["ok"]:
        raise ConnError("시험 호출이 실패해 키를 바꾸지 않았습니다: " + (res["error"] or "응답을 받지 못했습니다"))
    now = kst.now_iso()
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("UPDATE agent_connections SET secret = ?, status = 'ok', last_ok_at = ?, last_error = '', updated_at = ?"
                     " WHERE id = ? AND owner = ?", (_seal(secret), now, now, ref, _own(owner)))
    return get_connection(owner, ref), test


def delete(owner: str, ref: str) -> bool:
    """주인이 지운다(보관소의 키도 그 줄과 함께 사라진다) / the owner deletes it (the vault key goes with the row)"""
    if not is_ref(ref):
        return False
    with db._conn() as conn:  # noqa: SLF001
        cur = conn.execute("DELETE FROM agent_connections WHERE id = ? AND owner = ?", (ref, _own(owner)))
    return cur.rowcount > 0


# ────────────────────────────────────────────────────────
# 관리자 승인(2026-12-04, 리소스 관리 › 그룹웨어 에이전트 — 권한 확인은 API 계층 app/groupware_api.py 가 한다)
# admin approval (2026-12-04, Resource Management › Groupware agent; the permission check lives in the API layer, app/groupware_api.py)
# ────────────────────────────────────────────────────────

def _any_row(ref: str) -> dict | None:
    if not is_ref(ref):
        return None
    with db._conn() as conn:  # noqa: SLF001
        r = conn.execute("SELECT * FROM agent_connections WHERE id = ?", (ref,)).fetchone()
    return dict(r) if r else None


def host_of(url: str) -> str:
    """주소 → 호스트(포트가 적혀 있으면 함께). 경로 · 쿼리 · 계정은 싣지 않는다 / a URL → its host (with an explicit port); never the path, query or credentials"""
    try:
        u = httpx.URL(url)
    except Exception:  # noqa: BLE001
        return ""
    return u.host + (f":{u.port}" if u.port is not None else "") if u.host else ""


def admin_public(row: dict) -> dict:
    """관리자 화면의 연결 한 줄: 주소는 호스트만, 키 · 인증 이름 · 경로 · 쿼리는 없다. owner = 요청한 사람의 신원(이름은 API 계층이 붙인다).
    auto = 사람이 아니라 자동으로 승인된 것(슈퍼관리자가 만든 연결 · 승인 도입 전의 연결).
    One connection row for the admin screen: the host only, never the key, the auth name, the path or the query. owner = the requester's
    identity (the API layer adds the name). auto = approved automatically (the super admin's own, or from before approvals existed)."""
    state = state_of(row)
    return {"id": row["id"], "name": row["name"], "owner": row["owner"], "host": host_of(row["url"]), "auth_type": row["auth_type"],
            "description": row["description"], "reason": row.get("reason") or "", "requested_at": row["created_at"], "state": state,
            "decided_by": row.get("decided_by") or "", "decided_at": row.get("decided_at") or "",
            "auto": state in ("active", "off") and not row.get("decided_by"), "reject_reason": row.get("reject_reason") or "",
            "status": row["status"], "last_ok_at": row["last_ok_at"], "last_error": row["last_error"]}


def admin_list() -> dict:
    """모든 사람의 연결을 승인 상태로 묶어서 → {pending(오래된 차례), approved(사용 중 · 꺼짐, 최근 결정 차례), rejected(최근 차례)}.
    Everyone's connections grouped by approval → {pending (oldest first), approved (active and off, latest decision first), rejected (latest first)}."""
    with db._conn() as conn:  # noqa: SLF001
        rows = [dict(r) for r in conn.execute("SELECT * FROM agent_connections ORDER BY created_at, rowid").fetchall()]
    out: dict[str, list[dict]] = {"pending": [], "approved": [], "rejected": []}
    for r in rows:
        item = admin_public(r)
        out["approved" if item["state"] in ("active", "off") else item["state"]].append(item)
    out["approved"].sort(key=lambda x: x["decided_at"] or x["requested_at"], reverse=True)
    out["rejected"].sort(key=lambda x: x["decided_at"], reverse=True)
    return out


def _decide(ref: str, want: tuple[str, ...], wrong: str) -> dict:
    row = _any_row(ref)
    if row is None:
        raise ConnError(NOT_FOUND, 404)
    if state_of(row) not in want:
        raise ConnError(wrong, 409)
    return row


def approve(ref: str, by: str) -> dict:
    """승인 대기 → 승인 · 사용 중(지금 주소에 묶인다). by = 승인한 사람의 이름. 그 사이 주소가 바뀌었으면 409.
    Pending → approved and active (bound to the current URL). by = the approver's name; a URL changed meanwhile is a 409."""
    row = _decide(ref, ("pending",), "승인 대기 중인 연결만 승인할 수 있습니다")
    with db._conn() as conn:  # noqa: SLF001
        cur = conn.execute("UPDATE agent_connections SET approval = 'approved', approved_url = url, enabled = 1, decided_by = ?, decided_at = ?,"
                           " reject_reason = '' WHERE id = ? AND url = ? AND approval != 'rejected'",
                           (_txt(by, 60) or "관리자", kst.now_iso(), ref, row["url"]))
    if cur.rowcount == 0:
        raise ConnError("그 사이 연결이 바뀌었습니다. 목록을 다시 불러와 주세요", 409)
    return admin_public(_any_row(ref))


def reject(ref: str, by: str, reason) -> dict:
    """승인 대기 → 반려(사유 200자, 비워도 된다). 반려된 연결은 쓰이지 않고, 주인은 지운 뒤 다시 요청할 수 있다.
    Pending → rejected (a reason of up to 200 chars, optional). A rejected connection is never used; the owner may delete it and ask again."""
    _decide(ref, ("pending",), "승인 대기 중인 연결만 반려할 수 있습니다")
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("UPDATE agent_connections SET approval = 'rejected', decided_by = ?, decided_at = ?, reject_reason = ? WHERE id = ?",
                     (_txt(by, 60) or "관리자", kst.now_iso(), _txt(reason, MAX_WHY), ref))
    return admin_public(_any_row(ref))


def set_enabled(ref: str, enabled: bool) -> dict:
    """승인한 연결 켜기 · 끄기. 끄면 바로 쓰이지 않는다(위젯은 다음 새로 가져오기에서 '연결이 꺼졌습니다'). 승인한 연결만.
    Switches an approved connection on or off; off is unusable at once (widgets show 'connection off' on their next refresh). Approved only."""
    _decide(ref, ("active", "off"), "승인한 연결만 켜거나 끌 수 있습니다")
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("UPDATE agent_connections SET enabled = ? WHERE id = ?", (1 if enabled else 0, ref))
    return admin_public(_any_row(ref))


def admin_delete(ref: str) -> bool:
    """관리자가 지운다(어느 상태든). 보관소의 키도 함께 사라지고, 그 연결을 쓰던 위젯은 '연결이 필요합니다'가 된다.
    The admin deletes it (any state); the vault key goes too, and widgets that used it show 'connection needed'."""
    if not is_ref(ref):
        return False
    with db._conn() as conn:  # noqa: SLF001
        cur = conn.execute("DELETE FROM agent_connections WHERE id = ?", (ref,))
    return cur.rowcount > 0
