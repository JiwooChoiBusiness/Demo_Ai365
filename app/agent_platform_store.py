"""AI Agent 플랫폼 데모 · 에이전트 저장소(2026-12-05 사용자 결정: 새로 고쳐도 남도록 에이전트를 서버에 둔다).

화면(frontend/ai365-agent-platform.html)이 쓰는 에이전트 객체를 거의 그대로 우리 앱 DB(data/ai365.db)의 표 aplat_agents 에 한 행씩
JSON 으로 둔다. 서버는 내용 대부분을 불투명하게 다루고 크기 · id 모양 · 몇 개 최상위 필드(이름 · 목록 모양)만 검사한다. 대신 권한에
걸리는 필드(주인 · 기본 제공 · 게시 버전 · 후보 · 승인 대기 · 상태 · 스냅숏 목록 · 요청 정보 = PROTECTED)는 서버가 지킨다. 초안 저장
(PUT)은 이 필드를 늘 저장된 값으로 되돌리고, 바꾸는 길은 만들기 · 게시 요청 · 게시 · 반려 · 지우기 · 데모 초기화 엔드포인트뿐이다.

'나' = 플랫폼 역할의 예시 인물(화면의 ROLE_PEOPLE 과 같은 표): operator u6 · admin u3 · developer u2 · runner u1. 역할은 보기 사용자
번호(acting_user_id, 빈 값 · 숫자 아님 = 슈퍼관리자 = operator)로 access.platform_role 이 정한다(agent_platform_screen.role_of).

권한(서버가 강제, 403 문구는 한국어):
  목록 GET      none = 403. operator · admin = 전부 그대로. developer = 내 것은 그대로, 남의 것은 게시본만(게시본 보기), 기본 제공은 그대로.
                runner = 게시본(기본 제공 포함) 가운데 허용 사용자에 내가 있는 것만, 게시본 보기로. 게시본 보기 = 게시한 스냅숏의 정의로 채우고
                초안 · 후보 · 승인 요청 · 회귀 시험 · 시험 질문은 뺀다(초안 · 후보 내용은 주인 · 관리자만).
  만들기        developer 이상. 주인 = 나, 상태 초안, 스냅숏 없음. id 는 화면이 내도 되고(모양 · 겹침 검사) 없으면 draft-<번호>.
  초안 저장     주인(developer) 또는 관리자 이상. 기본 제공은 operator · admin 만.
  게시 요청     주인(developer) 또는 관리자 이상. 새 스냅숏(snapshot) 또는 아직 게시하지 않은 스냅숏 번호(v). 앞 요청은 거둔다(후보가 바뀐다).
  게시 · 반려   관리자 이상(admin · operator). 게시 = 게시 버전이 바뀐다.
  지우기        주인 또는 관리자. 게시한 적 있는 에이전트는 관리자만, 기본 제공은 아무도.
  데모 초기화   operator(슈퍼관리자)만. 표를 비우고 시드를 다시 넣는다.
남에게 보이지 않는 에이전트는 404 로 답한다(있는지 알리지 않는다).

시드: app/agent_platform_seed.json = 화면 내장 시드를 화면 함수로 채운 것(스냅숏 정의 · 화면 · 도구 명세까지).
tests/test_agent_platform_store_ui.cjs 가 화면 시드와 같은지 보고 AI365_WRITE_SEED=1 이면 다시 쓴다. 표가 비었을 때 한 번 넣는다.
API 요청 · 호출 규칙 같은 다른 플랫폼 데이터는 이번 범위가 아니다(화면 메모리). 실행 기록은 app/agent_platform_ops.py 가 따로 둔다(2026-12-05).

게시 관문(2026-12-05 사용자 결정): 시험 시나리오 [전체 실행](app/agent_platform_eval.py)의 결과가 서버 보호 필드 evalRun 에 남는다
({draft_hash, def_hash, spec_hash, at, by, total, passed, all_pass, results[], ms, stopped}). 초안 지문(draft_hash) = 정의(DEF_KEYS) +
초안 화면 + 시험 시나리오이고, 보이는 모양에는 지금 초안과 같은지(current)를 붙인다. 개발자의 게시 요청은 evalRun 이 지금 초안과 같고 모두
통과이며 요청하는 스냅숏이 시험한 것(정의 · 도구 명세, 서버가 아는 초안 화면)과 같을 때만 된다(아니면 409 + 한국어 이유). 통과한 시험은 그
스냅숏에 eval 요약으로 남는다. 관리자의 게시는 시험을 모두 통과하지 않은 스냅숏이면 사유(reason, 300자)가 있어야 하고 그 스냅숏의 gate 에
남는다(게시본 보기에서는 뺀다).
The publish gate (user decision 2026-12-05): the scenario run ([전체 실행], app/agent_platform_eval.py) is kept in the server-owned
field evalRun. The draft fingerprint covers the definition (DEF_KEYS), the draft screen and the test scenarios, and views add whether it
still matches the draft (current). A developer's publish request needs an evalRun that matches the draft, passes every scenario and
covers the requested snapshot (definition, tool specs and the draft screen as the server knows it; otherwise 409 with a Korean reason);
a covering run is stamped on that snapshot as eval. An admin may publish a snapshot that did not pass everything only with a reason
(300 chars), recorded in the snapshot's gate (dropped from published views).

The AI Agent platform demo's agent store (user decision 2026-12-05: agents live on the server so a reload keeps them). The agent objects
the page uses are kept almost as they are, one JSON row each in table aplat_agents of the app DB. The server treats most of the content
as opaque and only checks the size, the id shape and a few top-level fields (name, list shapes); the permission-bearing fields (owner,
built-in, published version, candidate, pending, status, snapshot list, request info = PROTECTED) are the server's own: a draft save (PUT)
always puts them back, and only the create, publish request, publish, reject, delete and demo reset endpoints change them.
'Me' is the sample person of the platform role (the page's ROLE_PEOPLE): operator u6, admin u3, developer u2, runner u1; the role comes
from access.platform_role for the view-as user number (acting_user_id; empty or non-numeric = the super admin = operator).
Permissions (server-enforced, Korean 403 messages): GET lists what a role may see (operators and admins everything; developers their
own agents in full, other agents only as published views, built-ins as they are; runners only published agents, built-ins included,
whose allowed users include them, as published views without drafts, candidates or request info); create needs developer or higher;
a draft save needs the owner (a developer) or an admin, built-ins only operators and admins; a publish request needs the owner or an
admin; publish and reject need an admin; delete needs the owner or an admin, published agents only an admin, built-ins nobody; the
demo reset is the operator's alone. Agents hidden from the caller answer 404.
Seed: app/agent_platform_seed.json is the page's built-in seed filled by the page's own functions (snapshot definitions, screens and
tool specs included); tests/test_agent_platform_store_ui.cjs checks it against the page and rewrites it with AI365_WRITE_SEED=1. It is
inserted once while the table is empty. Other platform data (API requests, call rules) stays in page memory for now; run records live in
app/agent_platform_ops.py (2026-12-05).

기본 제공 에이전트(2026-12-05 사용자 결정: 넷 모두 전문 화면이 있는 에이전트): 정의(이름 · 목적 · 지시문 · 도구 · 실행 입력 · 상태 · 화면 종류 …)는
코드가 원본이다. 읽을 때마다 시드 파일의 기본 제공 기록으로 채우고 저장본에서는 운영 값(허용 사용자 · 최근 실행)만 남긴다(BUILTIN_KEEP). 그래서
이미 시드가 들어간 DB 도 다시 넣지 않고 새 정의를 쓰며, 관리자가 바꾼 허용 사용자는 남는다. 서버 도구 실행 권한(app/agent_platform_builtin.py)도
record() 로 같은 모양을 읽는다.
Built-in agents (user decision 2026-12-05: all four get their own screens): their definition (name, purpose, instructions, tools, run
inputs, status, screen kind, ...) is owned by the code. Every read fills them from the seed file's built-in records and keeps only the
operational values of the row (allowed users, last run; BUILTIN_KEEP), so an already-seeded DB picks up new definitions without a
reseed and an admin's allowed users survive. The server-tool permission check (app/agent_platform_builtin.py) reads the same shape
through record().

실행 관문(2026-12-05 사용자 승인): run_block() = 직접 만든 에이전트를 이 역할이 run 모드로 실행할 수 없는 이유('' = 실행 가능). 화면의
canRun · runBlock 과 같은 규칙을 그 사람에게 보이는 모양(view)으로 본다: 게시본이 있고(version > 0) 상태 '활동 중'이며 허용 사용자에 내(예시
인물)가 있어야 한다. 빈 허용 목록 = 아무도 실행할 수 없다(화면도 같다). 보이지 않는 에이전트는 '허용 사용자가 아님'(있는지 알리지 않으려고
요청 이름을 쓴다), 저장소에 없으면 실행할 수 없다, 읽기 실패 = 막음. 기본 제공은 늘 ''(app/agent_platform_builtin.run_block 이 본다).
실행 엔진(agent-chat run) · 홈 오케스트레이터가 rt.RUN_GATE 로 부른다(app/agent_platform_ops.init_agent_platform_ops 가 켠다).
The run gate (approved 2026-12-05): run_block() says why this role may not run a custom agent in run mode ('' = it may), with the page's
canRun / runBlock rule on the view the person gets: a published version (version > 0), status '활동 중' and me (the sample person) among
the allowed users; an empty list allows nobody (as on the page). A hidden agent reads as not allowed (with the request's name, so its
existence is not revealed), an unknown id may not run and a read failure blocks. Built-ins always get '' (their own gate checks them).
The runtime (agent-chat run) and the home orchestrator call it through rt.RUN_GATE, switched on by init_agent_platform_ops.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import APIRouter, Body, HTTPException

from app import agent_platform_screen as screen
from app import db, kst

logger = logging.getLogger(__name__)
router = APIRouter()

SEED_PATH = Path(__file__).with_name("agent_platform_seed.json")
# 역할 → 예시 인물(화면 ROLE_PEOPLE 과 같다) / role → sample person (same as the page's ROLE_PEOPLE)
ROLE_PEOPLE = {"operator": "u6", "admin": "u3", "developer": "u2", "runner": "u1"}
ADMIN_ROLES = ("admin", "operator")
BUILD_ROLES = ("developer", "admin", "operator")

MAX_AGENT_CHARS = 600_000      # 에이전트 하나(JSON 글자 수, 스냅숏 포함) / one agent as JSON, snapshots included
MAX_SNAPSHOT_CHARS = 200_000   # 새 스냅숏 하나 / one new snapshot
MAX_AGENTS = 300
MAX_NAME = 80
MAX_TEXT = 200                 # 요청 정보의 짧은 글(시각 · 바뀐 곳) / short request-info text (time, change note)
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")
DRAFT_RE = re.compile(r"^draft-(\d{1,9})$")
FIRST_DRAFT = 101              # 화면의 S.seq(100) 다음 번호와 같다 / matches the page's S.seq (100) + 1

# 서버만 바꾸는 필드(evalRun = 시험 시나리오 실행 기록, 2026-12-05) / fields only the server changes (evalRun = the scenario run record)
PROTECTED = ("id", "owner", "builtin", "version", "candidate", "pending", "status", "versions", "requested", "evalRun")
# 스냅숏 정의의 필드(화면 DEF_KEYS) / the snapshot definition's fields (the page's DEF_KEYS)
DEF_KEYS = ("name", "group", "purpose", "requests", "inputs", "steps", "instructions", "tools", "confirmWrites", "runtime", "lang", "files")
# 게시본 보기에 그대로 두는 바깥 필드 / outer fields a published view keeps
PUBLIC_META = ("id", "builtin", "status", "owner", "last", "allowed", "screen", "brief", "routeScores", "updated")
LIST_FIELDS = ("allowed", "tools", "inputs", "steps", "requests", "scenarios", "versions", "tests", "apis", "routeScores", "compare", "brief")
SNAP_KEYS = ("label", "note", "at", "screen", "def")
# 기본 제공 에이전트에서 저장본 값을 쓰는 필드(나머지는 시드 파일, 2026-12-05) / built-in fields kept from the stored row (the rest from the seed)
BUILTIN_KEEP = ("allowed", "last")

NO_ACCESS = "AI Agent 플랫폼을 쓸 수 없습니다. 관리 센터 › 접근 권한 설정에서 수준을 받을 수 있습니다."
RUNNER_WRITE = "실행 사용자는 에이전트를 만들거나 고칠 수 없습니다."
NOT_OWNER = "이 에이전트의 주인 또는 관리자만 고칠 수 있습니다."
BUILTIN_EDIT = "기본 제공 에이전트는 플랫폼 운영자 · 관리자만 고칠 수 있습니다."
ADMIN_ONLY = "게시 · 승인 · 반려는 관리자만 할 수 있습니다."
PUBLISHED_DELETE = "게시한 적이 있는 에이전트는 관리자만 지울 수 있습니다."
BUILTIN_DELETE = "기본 제공 에이전트는 지울 수 없습니다."
RESET_ONLY = "데모 초기화는 플랫폼 운영자(슈퍼관리자)만 할 수 있습니다."
NOT_FOUND = "에이전트를 찾을 수 없습니다."
# 실행 관문(2026-12-05, 기본 제공 app/agent_platform_builtin.run_block 과 같은 꼴) / the run gate, worded like the built-in gate
RUN_NOT_ALLOWED = "{name} 에이전트의 실행 허용 사용자가 아닙니다. 고객사 관리자에게 실행 허용을 요청하세요."
RUN_NOT_PUBLISHED = "{name} 에이전트는 아직 게시본이 없어 실행할 수 없습니다."
RUN_NOT_ACTIVE = "{name} 에이전트는 {status} 상태라 실행할 수 없습니다."
RUN_UNKNOWN = "실행할 에이전트를 찾을 수 없습니다. 목록을 새로 고친 뒤 다시 시도해 주세요."
RUN_CHECK_FAILED = "에이전트 실행 권한을 확인하지 못했습니다. 잠시 뒤 다시 시도해 주세요."
BUILTIN_PUBLISH = "기본 제공 에이전트는 게시 요청 · 게시가 없습니다."
TOO_BIG = f"에이전트 정보가 너무 큽니다(최대 {MAX_AGENT_CHARS:,}자)."
# 게시 관문(2026-12-05) / the publish gate
MAX_REASON = 300               # 관리자 게시 사유 / an admin's publish reason
GATE_NO_SCENARIO = "시험 시나리오가 없습니다. 시험 칸에서 질문과 기대 결과를 만들고 [전체 실행]으로 모두 통과해야 게시를 요청할 수 있습니다."
GATE_NOT_RUN = "시험 시나리오를 [전체 실행]으로 돌려 모두 통과해야 게시를 요청할 수 있습니다."
GATE_STALE = "시험을 돌린 뒤 초안이 바뀌었습니다. [전체 실행]으로 다시 돌려 모두 통과해야 게시를 요청할 수 있습니다."
GATE_FAILED = "시험 시나리오 {total}개 가운데 {failed}개가 통과하지 못했습니다. 고친 뒤 [전체 실행]으로 다시 돌려 주세요."
GATE_OTHER_SNAP = "요청한 버전이 시험한 초안과 다릅니다. 지금 초안으로 다시 요청해 주세요."
NEED_REASON = f"시험 시나리오를 모두 통과하지 않은 버전입니다. 게시하려면 사유를 적어 주세요({MAX_REASON}자까지)."
LONG_REASON = f"게시 사유는 {MAX_REASON}자까지 쓸 수 있습니다."

_LOCK = threading.Lock()   # 읽고-고쳐-쓰기를 한 프로세스 안에서 한 줄로 / serialises read-modify-write within the process


# ── DB ──────────────────────────────────────────────────────────────────────────────────────────────
@contextmanager
def _tx() -> Iterator[Any]:
    """공용 연결(db._conn, 시험은 isolate_db 가 바꾼다)로 한 트랜잭션, 끝나면 닫는다 / one transaction on the shared connection, then close"""
    conn = db._conn()  # noqa: SLF001 - 앱 공용 연결 / the app's shared connection
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _dump(rec: dict) -> str:
    return json.dumps(rec, ensure_ascii=False, separators=(",", ":"))


def _now() -> str:
    return kst.now_iso()


def init_agent_platform_store() -> None:
    """표를 만들고(추가만) 비었으면 시드를 한 번 넣는다 / create the tables (add only) and seed once while empty"""
    with _tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS aplat_agents(
              id TEXT PRIMARY KEY,
              data TEXT NOT NULL,
              owner TEXT NOT NULL DEFAULT '',
              builtin INTEGER NOT NULL DEFAULT 0,
              pos INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE TABLE IF NOT EXISTS aplat_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        if not conn.execute("SELECT 1 FROM aplat_agents LIMIT 1").fetchone():
            _seed(conn)


def seed_agents() -> list[dict]:
    """시드 에이전트(파일에서 새로 읽는다) / the seed agents, read fresh from the file"""
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    agents = data.get("agents") if isinstance(data, dict) else None
    return [a for a in agents or [] if isinstance(a, dict) and isinstance(a.get("id"), str) and ID_RE.match(a["id"])]


_SEED_BUILTINS: dict = {"key": None, "agents": {}}


def _seed_builtins() -> dict[str, dict]:
    """시드 파일의 기본 제공 기록(id → 기록), 파일이 바뀔 때만 다시 읽는다 / the seed file's built-in records, re-read when the file changes"""
    try:
        st = SEED_PATH.stat()
    except OSError:
        return {}
    key = (st.st_mtime_ns, st.st_size)
    if _SEED_BUILTINS["key"] != key:
        try:
            agents = {a["id"]: a for a in seed_agents() if a.get("builtin")}
        except (OSError, ValueError):
            return {}
        _SEED_BUILTINS.update(key=key, agents=agents)
    return _SEED_BUILTINS["agents"]


def overlay(rec: Any) -> Any:
    """기본 제공 기록 = 시드 파일의 정의 + 저장본의 BUILTIN_KEEP(직접 만든 것 · 시드에 없는 것은 그대로, 2026-12-05)
    a built-in record = the seed definition plus the row's BUILTIN_KEEP fields (others, and ids missing from the seed, as they are)"""
    if not isinstance(rec, dict) or not rec.get("builtin"):
        return rec
    seed = _seed_builtins().get(rec.get("id"))
    if seed is None:
        return rec
    out = copy.deepcopy(seed)
    for key in BUILTIN_KEEP:
        if key in rec:
            out[key] = rec[key]
    return out


def _seed(conn: Any) -> None:
    now = _now()
    for pos, rec in enumerate(seed_agents()):
        conn.execute(
            "INSERT OR REPLACE INTO aplat_agents(id, data, owner, builtin, pos, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
            (rec["id"], _dump(rec), str(rec.get("owner") or ""), 1 if rec.get("builtin") else 0, pos, now, now),
        )
    conn.execute("INSERT OR REPLACE INTO aplat_meta(key, value) VALUES('draft_seq', ?)", (str(FIRST_DRAFT - 1),))


def _all(conn: Any) -> list[dict]:
    rows = conn.execute("SELECT data FROM aplat_agents ORDER BY pos, created_at, id").fetchall()
    out = []
    for row in rows:
        try:
            out.append(overlay(json.loads(row["data"])))
        except ValueError:
            logger.warning("aplat_agents 행의 JSON 을 읽지 못했습니다 / unreadable aplat_agents row")
    return out


def _get(conn: Any, agent_id: str) -> dict | None:
    row = conn.execute("SELECT data FROM aplat_agents WHERE id=?", (agent_id,)).fetchone()
    return overlay(json.loads(row["data"])) if row else None


def record(agent_id: str) -> dict | None:
    """에이전트 기록 하나(역할과 상관없이, 기본 제공은 시드 정의로 채운 모양). 서버 도구의 실행 권한 확인이 쓴다(2026-12-05)
    one agent record regardless of the role (built-ins filled from the seed); used by the server-tool permission check"""
    with _tx() as conn:
        return _get(conn, agent_id)


def _save(conn: Any, rec: dict) -> None:
    conn.execute("UPDATE aplat_agents SET data=?, owner=?, builtin=?, updated_at=? WHERE id=?",
                 (_dump(rec), str(rec.get("owner") or ""), 1 if rec.get("builtin") else 0, _now(), rec["id"]))


def _insert(conn: Any, rec: dict) -> None:
    pos = conn.execute("SELECT COALESCE(MAX(pos), -1) + 1 AS p FROM aplat_agents").fetchone()["p"]
    now = _now()
    conn.execute("INSERT INTO aplat_agents(id, data, owner, builtin, pos, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
                 (rec["id"], _dump(rec), str(rec.get("owner") or ""), 1 if rec.get("builtin") else 0, pos, now, now))


def _next_draft_id(conn: Any) -> str:
    """draft-<번호>: 쓴 적 있는 가장 큰 번호 다음(지운 번호는 다시 쓰지 않는다) / the next number after the highest ever used"""
    row = conn.execute("SELECT value FROM aplat_meta WHERE key='draft_seq'").fetchone()
    seq = int(row["value"]) if row and str(row["value"]).isdigit() else FIRST_DRAFT - 1
    for (agent_id,) in conn.execute("SELECT id FROM aplat_agents").fetchall():
        m = DRAFT_RE.match(agent_id)
        if m:
            seq = max(seq, int(m.group(1)))
    seq += 1
    conn.execute("INSERT OR REPLACE INTO aplat_meta(key, value) VALUES('draft_seq', ?)", (str(seq),))
    return f"draft-{seq}"


# ── 역할 · 보기 / roles and views ───────────────────────────────────────────────────────────────────
def _role(acting_user_id: str) -> str:
    """보기 사용자 번호 → 플랫폼 역할(시험이 바꾼다) / the view-as number → the platform role (tests replace this)"""
    return screen.role_of(acting_user_id)


def _actor(acting_user_id: str) -> tuple[str, str]:
    role = _role(acting_user_id or "")
    if role not in ROLE_PEOPLE:
        raise HTTPException(403, NO_ACCESS)
    return role, ROLE_PEOPLE[role]


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _published(rec: dict) -> bool:
    return bool(rec.get("builtin")) or _int(rec.get("version")) > 0


def _full(rec: dict, role: str, me: str) -> bool:
    """초안 · 후보까지 볼 수 있는가(관리자 이상 또는 내 에이전트) / may see drafts and candidates (admins, or my own agent)"""
    return role in ADMIN_ROLES or (not rec.get("builtin") and rec.get("owner") == me)


# ── 게시 관문: 지문 · 시험 기록(2026-12-05) / the publish gate: fingerprints and the scenario run ─────────────────
def _step_core(step: Any) -> Any:
    """지문용 단계: 단계 맨 위의 since · fresh(옛 후보 표시 · 새 단계 표시)만 빼고, 없는 code · binds 는 화면 자동 저장(stepOut) 모양대로
    '' · {} 로 본다(시드 단계의 첫 저장이 정의를 바꾼 것처럼 보이지 않게). 더 깊은 곳(값 가져오기의 매개변수 이름 등)은 그대로
    a step for fingerprints: only the step's own since and fresh markers are dropped and a missing code or binds reads as '' and {} like the
    page's autosave (stepOut), so a seeded step's first save is not a change; deeper data (e.g. parameter names in binds) stays"""
    if not isinstance(step, dict):
        return step
    out = {k: v for k, v in step.items() if k not in ("since", "fresh")}
    out.setdefault("code", "")
    out.setdefault("binds", {})
    return out


def _digest(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def scenario_data(value: Any) -> dict | None:
    """시나리오의 시험 데이터 = {API 코드: 응답 JSON 객체}(2026-12-05). 모양이 다르거나 비었으면 None(쓰지 않는다)
    a scenario's test data = {API code: response object} (2026-12-05); None when empty or misshapen (unused)"""
    if not isinstance(value, dict) or not value:
        return None
    if not all(isinstance(k, str) and k.strip() and isinstance(v, dict) for k, v in value.items()):
        return None
    return value


def scenarios_of(rec: dict) -> list[dict]:
    """시험 시나리오(질문이 있는 것만, {ask, expect}, 시험 데이터가 있으면 test_data 도 = 초안 지문에 들어간다, 2026-12-05)
    the test scenarios that have a question, as {ask, expect}, plus test_data when present (so it is part of the draft fingerprint)"""
    out = []
    for s in rec.get("scenarios") or []:
        if isinstance(s, dict) and isinstance(s.get("ask"), str) and s["ask"].strip():
            exp = s.get("expect")
            row = {"ask": s["ask"].strip(), "expect": exp.strip() if isinstance(exp, str) else ""}
            data = scenario_data(s.get("test_data"))
            if data is not None:
                row["test_data"] = data
            out.append(row)
    return out


def def_hash(d: Any) -> str:
    """정의 지문: DEF_KEYS 값(빠진 키 = null, 키 순서와 무관). 초안 기록과 스냅숏 def 에 같은 규칙 / the definition fingerprint over DEF_KEYS
    (missing = null, key order ignored), the same rule for the draft record and a snapshot's def"""
    d = d if isinstance(d, dict) else {}
    vals = []
    for k in DEF_KEYS:
        v = d.get(k)
        vals.append([_step_core(s) for s in v] if k == "steps" and isinstance(v, list) else v)
    return _digest(vals)


def spec_hash(specs: Any) -> str:
    """도구 명세 지문(시험 때 받은 명세 = 게시할 스냅숏 def.specs 인지 보려고, 코드 순으로 정렬) / the tool spec fingerprint, sorted by code,
    to check that the snapshot's def.specs are the specs that were tested"""
    items = [s for s in specs or [] if isinstance(s, dict)] if isinstance(specs, list) else []
    return _digest(sorted(items, key=lambda s: str(s.get("code"))))


def draft_screen(rec: dict) -> str | None:
    """서버가 아는 초안 화면: screenDraft, 없으면 마지막 스냅숏 화면. None = 화면 기본본(화면에만 있어 서버는 모른다)
    the draft screen as the server knows it: screenDraft, else the latest snapshot's screen; None = a built-in template known to the page only"""
    if isinstance(rec.get("screenDraft"), str):
        return rec["screenDraft"]
    snaps = [s for s in rec.get("versions") or [] if isinstance(s, dict) and isinstance(s.get("screen"), str)]
    return max(snaps, key=lambda s: _int(s.get("v")))["screen"] if snaps else None


def draft_hash(rec: dict) -> str:
    """초안 지문: 정의 + 초안 화면(screenDraft) + 시험 시나리오. 하나라도 바뀌면 시험을 다시 돌려야 한다
    the draft fingerprint: the definition, the draft screen and the scenarios; any change means the run must be repeated"""
    return _digest({"def": def_hash(rec), "screen": rec.get("screenDraft"), "scenarios": scenarios_of(rec)})


def eval_current(rec: dict) -> bool:
    """시험 기록이 지금 초안의 것인가 / is the scenario run about the current draft"""
    ev = rec.get("evalRun")
    return isinstance(ev, dict) and ev.get("draft_hash") == draft_hash(rec)


def with_eval(rec: dict) -> dict:
    """보이는 모양에 evalRun.current(지금 초안과 같은가)를 붙인다(저장하지 않는다) / adds evalRun.current to a view (never stored)"""
    ev = rec.get("evalRun")
    if not isinstance(ev, dict):
        return rec
    return {**rec, "evalRun": {**ev, "current": eval_current(rec)}}


def covers(rec: dict, snap: dict, screen: str | None) -> bool:
    """지금 초안의 시험 기록이 이 스냅숏을 시험한 것인가: 정의 지문 · 도구 명세 지문이 같고, 초안 화면을 아는 때는 화면도 같다.
    screen = 스냅숏을 붙이기 전에 잰 초안 화면(draft_screen)
    does the draft's current run cover this snapshot: the same definition and tool specs, and the same screen when the server knows the
    draft screen (screen = draft_screen measured before the snapshot was appended)"""
    ev = rec.get("evalRun")
    if not isinstance(ev, dict) or not eval_current(rec):
        return False
    d = snap.get("def") if isinstance(snap.get("def"), dict) else {}
    if ev.get("def_hash") != def_hash(d) or ev.get("spec_hash") != spec_hash(d.get("specs")):
        return False
    return screen is None or snap.get("screen") == screen


def eval_block(rec: dict, snap: dict, screen: str | None) -> str:
    """개발자의 게시 요청을 막는 이유(없으면 ''): 시나리오 없음 · 실행 전 · 초안 바뀜 · 실패 · 다른 스냅숏(정의 · 도구 명세 · 화면)
    why a developer's publish request is refused ('' = allowed): no scenarios, never run, the draft changed, failures, another snapshot
    (definition, tool specs or screen)"""
    ev = rec.get("evalRun")
    if not scenarios_of(rec):
        return GATE_NO_SCENARIO
    if not isinstance(ev, dict):
        return GATE_NOT_RUN
    if not eval_current(rec):
        return GATE_STALE
    total = _int(ev.get("total"))
    if not ev.get("all_pass") or total <= 0:
        return GATE_FAILED.format(total=total, failed=max(1, total - _int(ev.get("passed"))))
    if not covers(rec, snap, screen):
        return GATE_OTHER_SNAP
    return ""


def _stamp_eval(rec: dict, snap: dict, screen: str | None) -> None:
    """지금 초안의 시험 기록이 이 스냅숏을 시험한 것이면 그 요약을 스냅숏에 남긴다(통과 여부 그대로)
    when the draft's current run covers this snapshot, its summary is stamped on the snapshot (pass or not)"""
    ev = rec.get("evalRun")
    if not covers(rec, snap, screen):
        return
    snap["eval"] = {"passed": _int(ev.get("passed")), "total": _int(ev.get("total")), "all_pass": bool(ev.get("all_pass")),
                    "at": _text(ev.get("at"), 20)}


def tested(snap: dict) -> bool:
    """이 스냅숏이 시험 시나리오를 모두 통과했나 / did this snapshot pass every scenario"""
    ev = snap.get("eval")
    return isinstance(ev, dict) and bool(ev.get("all_pass")) and _int(ev.get("total")) > 0


def _gate_note(rec: dict, snap: dict) -> str:
    """관리자 사유와 함께 남기는 시험 상태 한 줄 / the test state kept with an admin's reason"""
    ev, run = snap.get("eval"), rec.get("evalRun")
    if isinstance(ev, dict):
        return f"시험 {_int(ev.get('passed'))}/{_int(ev.get('total'))} 통과"
    if not scenarios_of(rec):
        return "시험 시나리오 없음"
    if not isinstance(run, dict):
        return "시험 실행 전"
    if not eval_current(rec):
        return f"초안이 바뀐 뒤 다시 돌리지 않음(지난 결과 {_int(run.get('passed'))}/{_int(run.get('total'))} 통과)"
    return "시험한 초안과 다른 버전"


def published_view(rec: dict) -> dict | None:
    """게시본 보기: 게시한 스냅숏의 정의로 채우고 초안 · 후보 · 요청 정보 · 회귀 시험 · 시험 질문을 뺀다(기본 제공은 그대로)
    a published view: filled from the published snapshot's definition, without drafts, candidates, request info, regression tests or
    test questions (built-ins as they are)"""
    if rec.get("builtin"):
        return {k: v for k, v in rec.items() if k != "requested"}
    v = _int(rec.get("version"))
    snap = next((s for s in rec.get("versions") or [] if isinstance(s, dict) and _int(s.get("v")) == v), None) if v else None
    if snap is None:
        return None
    d = snap.get("def") if isinstance(snap.get("def"), dict) else {}
    out = {k: rec[k] for k in PUBLIC_META if k in rec}
    for k in DEF_KEYS:
        if k in d:
            out[k] = d[k]
    tools = [t for t in out.get("tools") or [] if isinstance(t, str)]
    codes = [s.get("code") for s in out.get("steps") or [] if isinstance(s, dict) and isinstance(s.get("code"), str) and s.get("code")]
    shown = {k: x for k, x in snap.items() if k != "gate"}   # 관리자 게시 사유는 게시본 보기에서 뺀다(2026-12-05) / the admin's reason stays out
    out.update(version=v, candidate=v, pending=False, versions=[shown], screenDraft=snap.get("screen"), apis=list(dict.fromkeys(tools + codes)),
               scenarios=[], tests=[], compare=[], diffAck=False)
    if out.get("status") == "게시 승인 대기":
        out["status"] = "활동 중"
    return out


def view(rec: dict, role: str, me: str) -> dict | None:
    """이 사람에게 보이는 모양(None = 보이지 않음). 전체 보기에는 evalRun.current 를 붙인다(2026-12-05). 기본 제공은 시드 정의로 채운다
    what this person sees (None = hidden); full views get evalRun.current (2026-12-05); built-ins are filled from the seed"""
    rec = overlay(rec)
    if _full(rec, role, me):
        return with_eval(rec)
    if not _published(rec):
        return None
    if role == "runner" and me not in (rec.get("allowed") or []):
        return None
    return published_view(rec)


def _check_edit(rec: dict | None, role: str, me: str) -> dict:
    """초안을 고칠 수 있는가: 실행 사용자 403, 기본 제공은 관리자 이상, 그 밖은 주인 또는 관리자 이상(보이지 않으면 404)
    may edit the draft: runners 403, built-ins admins only, otherwise the owner or an admin (hidden ones 404)"""
    if rec is None:
        raise HTTPException(404, NOT_FOUND)
    if role == "runner":
        raise HTTPException(403, RUNNER_WRITE)
    if rec.get("builtin"):
        if role not in ADMIN_ROLES:
            raise HTTPException(403, BUILTIN_EDIT)
        return rec
    if role in ADMIN_ROLES or rec.get("owner") == me:
        return rec
    if view(rec, role, me) is None:
        raise HTTPException(404, NOT_FOUND)
    raise HTTPException(403, NOT_OWNER)


# ── 입력 검사 / input checks ───────────────────────────────────────────────────────────────────────
def _agent_in(body: Any) -> dict:
    """요청의 agent 객체(모양만 검사, 나머지는 불투명) / the request's agent object (shape only, the rest is opaque)"""
    agent = body.get("agent") if isinstance(body, dict) else None
    if not isinstance(agent, dict):
        raise HTTPException(422, '요청 모양이 올바르지 않습니다({"agent": {...}}).')
    name = agent.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME:
        raise HTTPException(422, f"에이전트 이름은 1~{MAX_NAME}자 글이어야 합니다.")
    for key in LIST_FIELDS:
        if key in agent and not isinstance(agent[key], list):
            raise HTTPException(422, f"에이전트 정보가 올바르지 않습니다({key} 은 목록이어야 합니다).")
    for key in ("allowed", "tools"):
        if any(not isinstance(x, str) for x in agent.get(key) or []):
            raise HTTPException(422, f"에이전트 정보가 올바르지 않습니다({key} 은 글 목록이어야 합니다).")
    if "files" in agent and not isinstance(agent["files"], dict):
        raise HTTPException(422, "에이전트 정보가 올바르지 않습니다(files 는 {경로: 글} 이어야 합니다).")
    return agent


def _check_size(rec: dict) -> None:
    if len(_dump(rec)) > MAX_AGENT_CHARS:
        raise HTTPException(422, TOO_BIG)


def _merge_draft(rec: dict, incoming: dict) -> dict:
    """초안 저장: 들어온 것을 그대로 쓰되 PROTECTED 는 저장된 값으로 / a draft save: the incoming object with PROTECTED kept as stored"""
    out = dict(incoming)
    for key in PROTECTED:
        if key in rec:
            out[key] = rec[key]
        else:
            out.pop(key, None)
    out["id"] = rec["id"]
    return out


def _text(value: Any, cap: int = MAX_TEXT) -> str:
    return value.strip()[:cap] if isinstance(value, str) else ""


def _stamp() -> str:
    return kst.now().strftime("%m-%d %H:%M")


def _pick_version(rec: dict, body: dict) -> int:
    """게시 요청 · 게시할 버전: 새 스냅숏(snapshot)을 붙여 그 번호, 또는 있는 스냅숏 번호(v)
    the version to request or publish: a new snapshot appended (its number) or an existing snapshot number (v)"""
    versions = [s for s in rec.get("versions") or [] if isinstance(s, dict)]
    if "snapshot" in body:
        snap = body.get("snapshot")
        if not isinstance(snap, dict) or not isinstance(snap.get("def"), dict) or not isinstance(snap.get("screen", ""), str):
            raise HTTPException(422, "스냅숏 모양이 올바르지 않습니다({def: {...}, screen: 글}).")
        if len(_dump(snap)) > MAX_SNAPSHOT_CHARS:
            raise HTTPException(422, f"스냅숏이 너무 큽니다(최대 {MAX_SNAPSHOT_CHARS:,}자).")
        v = max([_int(s.get("v")) for s in versions] + [0]) + 1
        new = {"v": v}
        for key in SNAP_KEYS:
            if key in snap:
                new[key] = snap[key]
        rec["versions"] = versions + [new]
        return v
    if "v" in body:
        v = _int(body.get("v"))
        if not any(_int(s.get("v")) == v for s in versions) or v <= 0:
            raise HTTPException(404, f"v{v} 스냅숏이 없습니다.")
        return v
    raise HTTPException(422, "새 스냅숏(snapshot)이나 스냅숏 번호(v)가 필요합니다.")


# ── 게시 관문 시험이 쓰는 도우미(app/agent_platform_eval.py, 2026-12-05) / helpers for the publish gate run ─────────────
def stamp() -> str:
    """화면과 같은 짧은 시각(MM-DD HH:MM) / the page's short time stamp"""
    return _stamp()


def editable(agent_id: str, acting_user_id: str) -> tuple[dict, str, str]:
    """초안을 고칠 수 있는 사람의 기록 읽기(초안 저장과 같은 권한) → (기록, 역할, 나) / reads a record for someone who may edit its draft"""
    role, me = _actor(acting_user_id)
    with _tx() as conn:
        rec = _check_edit(_get(conn, agent_id), role, me)
    return rec, role, me


def save_eval_run(agent_id: str, run: dict) -> dict | None:
    """시험 기록을 저장하고 보이는 모양(current 포함)을 돌려준다. 그 사이 지워졌으면 None
    stores the scenario run and returns its view (with current); None when the agent was deleted meanwhile"""
    with _LOCK, _tx() as conn:
        rec = _get(conn, agent_id)
        if rec is None:
            return None
        rec["evalRun"] = run
        _check_size(rec)
        _save(conn, rec)
    return with_eval(rec)["evalRun"]


# ── 실행 관문(직접 만든 에이전트, 2026-12-05) / the run gate for custom agents ─────────────────────────────
def run_block(agent_id: str, role: str, name: str = "") -> str:
    """직접 만든 에이전트를 이 역할이 run 모드로 실행할 수 없는 이유('' = 실행 가능). 화면 canRun · runBlock 과 같은 규칙을 이 사람에게
    보이는 모양으로 본다: 보이지 않음 · 허용 사용자 아님 → 허용 아님, 게시본 없음, '활동 중' 아님. 기본 제공은 ''(그쪽 관문), 저장소에
    없으면 실행 불가, 읽기 실패는 막음. name = 요청의 에이전트 이름(보이지 않는 에이전트의 문구에 쓴다)
    why this role may not run a custom agent in run mode ('' = it may), with the page's canRun / runBlock rule on this person's view:
    hidden or not allowed, no published version, not active. Built-ins get '' (their own gate), unknown ids may not run, a read failure
    blocks. name = the request's agent name (used for hidden agents)"""
    me = ROLE_PEOPLE.get(role)
    if me is None:
        return NO_ACCESS
    try:
        with _tx() as conn:
            rec = _get(conn, agent_id)
        if rec is None:
            return RUN_UNKNOWN
        if rec.get("builtin"):
            return ""
        shown = view(rec, role, me)
    except Exception:  # noqa: BLE001 - 확인하지 못하면 막는다 / block when the check fails
        logger.warning("에이전트 실행 권한을 확인하지 못했습니다 / could not check a run permission", exc_info=True)
        return RUN_CHECK_FAILED
    label = str(name or agent_id).strip()[:MAX_NAME]
    if shown is None:                                   # 보이지 않음 = 있는지 알리지 않는다 / hidden: existence not revealed
        return RUN_NOT_ALLOWED.format(name=label)
    label = str(shown.get("name") or label).strip()[:MAX_NAME]
    if _int(shown.get("version")) <= 0:
        return RUN_NOT_PUBLISHED.format(name=label)
    if shown.get("status") != "활동 중":
        return RUN_NOT_ACTIVE.format(name=label, status=shown.get("status") or "중지")
    if me not in (shown.get("allowed") or []):
        return RUN_NOT_ALLOWED.format(name=label)
    return ""


# ── 엔드포인트 / endpoints ──────────────────────────────────────────────────────────────────────────
@router.get("/api/agent-platform/agents")
def list_agents(acting_user_id: str = "") -> dict:
    """역할마다 보이는 에이전트 / the agents this role may see"""
    role, me = _actor(acting_user_id)
    with _tx() as conn:
        recs = _all(conn)
    agents = [x for x in (view(r, role, me) for r in recs) if x is not None]
    return {"agents": agents, "role": role, "me": me, "count": len(agents)}


@router.post("/api/agent-platform/agents")
def create_agent(body: Any = Body(...), acting_user_id: str = "") -> dict:
    """새 에이전트(개발자 이상): 주인 = 나, 초안, 스냅숏 없음 / a new agent (developers and up): mine, a draft, no snapshots"""
    role, me = _actor(acting_user_id)
    if role not in BUILD_ROLES:
        raise HTTPException(403, RUNNER_WRITE)
    incoming = _agent_in(body)
    wanted = incoming.get("id")
    with _LOCK, _tx() as conn:
        if conn.execute("SELECT COUNT(*) AS n FROM aplat_agents").fetchone()["n"] >= MAX_AGENTS:
            raise HTTPException(409, f"에이전트가 너무 많습니다(최대 {MAX_AGENTS}개).")
        if wanted is None or wanted == "":
            agent_id = _next_draft_id(conn)
        elif not isinstance(wanted, str) or not ID_RE.match(wanted):
            raise HTTPException(422, "에이전트 id 는 영문 소문자 · 숫자 · '-' 60자까지여야 합니다.")
        elif _get(conn, wanted) is not None:
            raise HTTPException(409, "같은 id 의 에이전트가 이미 있습니다.")
        else:
            agent_id = wanted
        rec = {k: v for k, v in incoming.items() if k not in PROTECTED}
        rec.update(id=agent_id, owner=me, builtin=False, status="초안", version=0, candidate=0, pending=False, versions=[])
        _check_size(rec)
        _insert(conn, rec)
    return {"agent": rec}


@router.put("/api/agent-platform/agents/{agent_id}")
def save_agent(agent_id: str, body: Any = Body(...), acting_user_id: str = "") -> dict:
    """초안 저장(주인 또는 관리자, 기본 제공은 관리자 이상). PROTECTED 필드는 바뀌지 않는다
    save the draft (the owner or an admin; built-ins admins only); PROTECTED fields never change here"""
    role, me = _actor(acting_user_id)
    incoming = _agent_in(body)
    with _LOCK, _tx() as conn:
        rec = _check_edit(_get(conn, agent_id), role, me)
        merged = _merge_draft(rec, incoming)
        _check_size(merged)
        _save(conn, merged)
    return {"agent": view(merged, role, me)}


@router.post("/api/agent-platform/agents/{agent_id}/request")
def request_publish(agent_id: str, body: Any = Body(default=None), acting_user_id: str = "") -> dict:
    """게시 요청(주인 또는 관리자): 같이 온 초안(agent)을 먼저 저장하고 새 스냅숏 또는 있는 스냅숏(v)을 후보로, 앞 요청은 거둔다.
    개발자는 시험 시나리오를 지금 초안으로 모두 통과했고 그 스냅숏이 시험한 정의여야 한다(아니면 409, 2026-12-05)
    a publish request (the owner or an admin): saves the draft sent along first, then makes a new or existing snapshot the candidate;
    developers need a passing scenario run of the current draft that covers that snapshot (otherwise 409, 2026-12-05)"""
    role, me = _actor(acting_user_id)
    body = body if isinstance(body, dict) else {}
    with _LOCK, _tx() as conn:
        rec = _check_edit(_get(conn, agent_id), role, me)
        if rec.get("builtin"):
            raise HTTPException(409, BUILTIN_PUBLISH)
        if "agent" in body:
            rec = _merge_draft(rec, _agent_in(body))
        screen = draft_screen(rec)                         # 스냅숏을 붙이기 전의 초안 화면 / the draft screen before the snapshot is appended
        v = _pick_version(rec, body)
        if v <= _int(rec.get("version")):
            raise HTTPException(409, f"v{v} 는 이미 게시했거나 지난 버전입니다.")
        snap = next(s for s in rec["versions"] if _int(s.get("v")) == v)
        if role == "developer":                            # 게시 관문(관리자는 게시 때 사유로) / the gate; admins answer with a reason at publish
            why = eval_block(rec, snap, screen)
            if why:
                raise HTTPException(409, why)
        _stamp_eval(rec, snap, screen)
        rec.update(candidate=v, pending=True)
        if rec.get("status") == "초안":
            rec["status"] = "게시 승인 대기"
        rec["requested"] = {"by": me, "at": _text(body.get("at"), 20) or _stamp(),
                            "change": _text(body.get("change")) or _text(snap.get("note")) or "첫 게시"}
        _check_size(rec)
        _save(conn, rec)
    return {"agent": view(rec, role, me)}


@router.post("/api/agent-platform/agents/{agent_id}/publish")
def publish(agent_id: str, body: Any = Body(default=None), acting_user_id: str = "") -> dict:
    """게시(관리자 이상): 새 스냅숏 또는 있는 스냅숏(v)을 게시 버전으로. 시험 시나리오를 모두 통과하지 않은 스냅숏은 사유(reason, 300자)가
    있어야 하고 그 스냅숏의 gate 에 남는다(2026-12-05)
    publish (admins): a new or existing snapshot becomes published; a snapshot that did not pass every scenario needs a reason
    (300 chars), recorded in the snapshot's gate (2026-12-05)"""
    role, me = _actor(acting_user_id)
    if role not in ADMIN_ROLES:
        raise HTTPException(403, ADMIN_ONLY)
    body = body if isinstance(body, dict) else {}
    reason = body.get("reason").strip() if isinstance(body.get("reason"), str) else ""
    if len(reason) > MAX_REASON:
        raise HTTPException(422, LONG_REASON)
    with _LOCK, _tx() as conn:
        rec = _check_edit(_get(conn, agent_id), role, me)
        if rec.get("builtin"):
            raise HTTPException(409, BUILTIN_PUBLISH)
        if "agent" in body:
            rec = _merge_draft(rec, _agent_in(body))
        screen = draft_screen(rec)                         # 스냅숏을 붙이기 전의 초안 화면 / the draft screen before the snapshot is appended
        v = _pick_version(rec, body)
        snap = next(s for s in rec["versions"] if _int(s.get("v")) == v)
        _stamp_eval(rec, snap, screen)
        if not tested(snap):                               # 시험을 다 통과하지 않은 버전 = 사유가 있어야 / an untested or failing version needs a reason
            if not reason:
                raise HTTPException(409, NEED_REASON)
            snap["gate"] = {"by": me, "at": _text(body.get("at"), 20) or _stamp(), "reason": reason, "eval": _gate_note(rec, snap)}
        rec.update(version=v, candidate=v, pending=False, status="활동 중", diffAck=False)
        rec.pop("requested", None)
        _check_size(rec)
        _save(conn, rec)
    return {"agent": view(rec, role, me)}


@router.post("/api/agent-platform/agents/{agent_id}/reject")
def reject(agent_id: str, acting_user_id: str = "") -> dict:
    """게시 요청 반려(관리자 이상) / reject the publish request (admins)"""
    role, me = _actor(acting_user_id)
    if role not in ADMIN_ROLES:
        raise HTTPException(403, ADMIN_ONLY)
    with _LOCK, _tx() as conn:
        rec = _check_edit(_get(conn, agent_id), role, me)
        if not rec.get("pending"):
            raise HTTPException(409, "승인을 기다리는 게시 요청이 없습니다.")
        rec["pending"] = False
        if rec.get("status") == "게시 승인 대기":
            rec["status"] = "초안"
        rec.pop("requested", None)
        _save(conn, rec)
    return {"agent": view(rec, role, me)}


@router.delete("/api/agent-platform/agents/{agent_id}")
def delete_agent(agent_id: str, acting_user_id: str = "") -> dict:
    """지우기(주인 또는 관리자, 게시한 적 있으면 관리자만, 기본 제공은 아무도) / delete (owner or admin; published ones admins only; built-ins never)"""
    role, me = _actor(acting_user_id)
    with _LOCK, _tx() as conn:
        rec = _get(conn, agent_id)
        if rec is not None and rec.get("builtin"):
            raise HTTPException(403, BUILTIN_DELETE)
        rec = _check_edit(rec, role, me)
        if _int(rec.get("version")) > 0 and role not in ADMIN_ROLES:
            raise HTTPException(403, PUBLISHED_DELETE)
        conn.execute("DELETE FROM aplat_agents WHERE id=?", (agent_id,))
    return {"ok": True, "id": agent_id}


@router.post("/api/agent-platform/agents/reset")
def reset(acting_user_id: str = "") -> dict:
    """데모 초기화(플랫폼 운영자만): 표를 비우고 시드를 다시 / the demo reset (the operator only): empty the table and seed again"""
    role, me = _actor(acting_user_id)
    if role != "operator":
        raise HTTPException(403, RESET_ONLY)
    with _LOCK, _tx() as conn:
        conn.execute("DELETE FROM aplat_agents")
        _seed(conn)
        recs = _all(conn)
    agents = [x for x in (view(r, role, me) for r in recs) if x is not None]
    return {"agents": agents, "role": role, "me": me, "count": len(agents)}
