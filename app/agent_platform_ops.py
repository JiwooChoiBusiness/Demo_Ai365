"""AI Agent 플랫폼 데모 · 운영 화면 서버(2026-12-05 사용자 결정: 운영 화면 = 기간 선택 · 에이전트별 집계 · 보안 경고 처리 상태).

실행 기록(표 aplat_runs): 실행 엔진(app/agent_platform_runtime.py)의 run 모드 한 턴, 홈 오케스트레이터(app/agent_platform_orchestrator.py)가
부른 중첩 에이전트 하나를 '실행 한 번'으로 남긴다. 시험 대화(mode test) · 게시 관문 시험(app/agent_platform_eval.py)은 남기지 않는다.
  남기는 것: 시작 · 끝 시각(KST naive ISO), 에이전트 id · 이름, 실행한 사람(플랫폼 역할의 예시 인물 u1 …, 저장소의 '나'와 같다), 경로
  (chat = 에이전트 화면 대화 · screen = 실행 화면 버튼(output_example 이 있는 요청) · home = 홈 오케스트레이터), 결과(ok 완료 · error 오류 ·
  denied 권한 차단 · confirm 확인 대기 · cancel 취소), 걸린 ms(턴 시간의 합, 사람이 확인을 기다린 시간은 뺀다), 실제로 부른 API 수,
  확인 카드 수 · 승인 · 거절, 서버가 정한 짧은 사유 한 줄, 부른 API 목록 [code, 이름, 상태, ms](40개까지), 시드 표시.
  남기지 않는 것: 요청 글 · 이전 대화 · 도구 입력 · 도구 응답 · 답 글 · 모델이 쓴 오류 글(사유는 서버 고정 문구), 승인 id 원문(sha256 만).
  켜는 법: init_agent_platform_ops() 가 rt.RUN_LEDGER 를 이 모듈의 LEDGER 로 둔다(app/main.py). 기본은 None 이라 실행 엔진 · 오케스트레이터
  시험(임시 DB 를 쓰지 않는다)은 아무것도 쓰지 않는다. 기록이 실패해도 로그만 남기고 실행은 그대로 간다.
  쓰기 확인: run 턴이 확인 대기로 멈추면 확인 카드마다 승인 id 의 sha256 을 aplat_run_confirms 에 둔다. 다음 요청의 approvals 에 그 id 가 오면
  새 줄을 만들지 않고 같은 실행을 이어 고친다(승인 수 · 결과 · 시간 · 호출 수를 더한다). 거절은 화면이 POST /api/agent-platform/runs/reject 로
  알린다(카드를 받은 사람만). 홈 오케스트레이터의 쓰기는 handoff 라 카드가 없고 결과 ok · 사유 '전문 화면으로 넘김'이다.
  권한 차단: 기본 제공 에이전트를 실행할 수 없는 사람의 run 요청(403)도 한 줄 남긴다. agent_id 가 없는 run 요청은 남기지 않는다(화면은 늘 보낸다).

엔드포인트(역할 = access.platform_role, 보기 사용자 번호 acting_user_id, 빈 값 · 숫자 아님 = 슈퍼관리자 = operator):
  GET  /api/agent-platform/ops?from&to        운영 현황 · 사용량 집계(관리자 · 운영자, 이 데모는 고객사 하나라 둘 다 전체). 합계 · 기간별 막대(하루면
                                              시간별) · 에이전트별 · API별 · 사용자별(예시 인물) · 보안 경고 상태별 개수 · 최근 실행 5건 · 기간 안 시드 수.
                                              모델 토큰 · 비용은 기록하지 않아 응답에도 없다(화면은 '아직 집계 안 함')
  GET  /api/agent-platform/runs?from&to&agent&limit   실행 이력(실행 사용자 이상: 실행 사용자 · 개발자는 본인 것만, 관리자 · 운영자는 전체).
                                              from · to 를 빼면 기간 없이 최근 것부터
  POST /api/agent-platform/runs/reject        {ids: [승인 id]} 쓰기 확인 카드 거절(받은 사람만, 모르는 id 는 조용히 0건)
  GET  /api/agent-platform/alerts             보안 경고(관리자 이상)
  PATCH /api/agent-platform/alerts/{id}       {state, assignee?, memo?} 처리 상태 바꾸기(관리자 이상): new 새 경고 · checking 확인 중 ·
                                              done 처리 완료 · ignored 무시, 담당자 = 예시 인물 번호, 메모 300자, 처리 시각은 서버가 적는다
  POST /api/agent-platform/ops/reset          데모 초기화(운영자만): 실행 기록 · 확인 카드 · 보안 경고를 비우고 시드를 다시 넣는다
기간: from · to = 한국 날짜 YYYY-MM-DD(둘 다 포함), 92일까지. 둘 다 빼면 오늘까지 7일, to 만 빼면 오늘까지.
시드: 표가 비었을 때 한 번(그리고 데모 초기화 때) 지난 30일의 가상 실행 기록과 보안 경고 8건(seed = 1)을 넣는다. 가상 인물 u1~u6 만 쓴다.
실행 관문(2026-12-05 사용자 승인): init_agent_platform_ops() 는 직접 만든 에이전트 실행 관문 rt.RUN_GATE = agent_platform_store.run_block 도 켠다
(표 준비와 상관없이). 실행 엔진 run 턴 · 홈 오케스트레이터가 저장된 정의로 게시본 · 상태 · 허용 사용자를 보고, 막히면 403 + 권한 차단 한 줄.
같은 스위치로 홈 오케스트레이터는 기본 제공 에이전트도 agent-chat 403 과 같은 판정으로 거른다.
The run gate (approved 2026-12-05): init_agent_platform_ops() also sets rt.RUN_GATE = agent_platform_store.run_block (whatever happens to
the tables), so run turns and the home orchestrator check custom agents against the store; a block is a 403 plus a denied row. The same
switch makes the home orchestrator check built-ins with the agent-chat 403 rule too.

The AI Agent platform demo's operations server (user decision 2026-12-05: the operations screens get a period picker, per-agent totals
and security alert handling).

Run records (table aplat_runs): one run-mode turn of the runtime and one nested agent called by the home orchestrator each count as one
run. Test chats (mode test) and the publish gate run are never recorded.
  Kept: start and end (KST naive ISO), agent id and name, who ran it (the platform role's sample person u1 …, the store's 'me'), the
  path (chat = the agent screen chat, screen = a run screen button i.e. a request with output_example, home = the home orchestrator), the
  result (ok, error, denied, confirm = waiting for a write confirmation, cancel), ms (the sum of the turns, the human wait excluded), the
  API calls actually made, confirm cards with approvals and rejections, one short server-made note, the called APIs [code, name, state,
  ms] (up to 40) and a seed flag.
  Never kept: the request text, history, tool inputs and responses, answers, model-written error text (notes are fixed server text) and
  raw approval ids (sha256 only).
  Switching it on: init_agent_platform_ops() sets rt.RUN_LEDGER to this module's LEDGER (app/main.py). It defaults to None, so the
  runtime and orchestrator tests (which do not use a temp DB) write nothing. A failed write is logged and never stops the run.
  Write confirmations: a run turn that stops for confirmation stores the sha256 of each card's approval id in aplat_run_confirms; a
  later request whose approvals carry that id updates the same run instead of adding one (approvals, result, time and calls added up).
  The page reports rejections to POST /api/agent-platform/runs/reject (only the card's receiver). Home orchestrator writes are handoffs
  with no card: result ok with the note 'handed to the agent screen'.
  Denials: a run request for a built-in agent the person may not run (403) is recorded too. Run requests without agent_id are not
  recorded (the page always sends it).
Endpoints and roles as listed above (admins and operators see everything: this demo has one customer). Periods are inclusive KST dates
of at most 92 days (default: the last 7 days). Seeds: once while empty (and on the demo reset), fictional runs over the last 30 days and
eight security alerts (seed = 1), fictional people u1 to u6 only.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import secrets
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Callable, Iterator

from fastapi import APIRouter, Body, HTTPException, Query

from app import agent_platform_runtime as rt
from app import agent_platform_screen as screen
from app import agent_platform_store as store
from app import db, kst

logger = logging.getLogger(__name__)
router = APIRouter()

# ── 규칙 · 한도 / rules and limits ────────────────────────────────────────────────────────────────────
ROLE_PEOPLE = store.ROLE_PEOPLE            # operator u6 · admin u3 · developer u2 · runner u1
ADMIN_ROLES = store.ADMIN_ROLES
RESULTS = ("ok", "error", "denied", "confirm", "cancel")
VIAS = ("chat", "screen", "home")
ALERT_STATES = ("new", "checking", "done", "ignored")
CLOSED_STATES = ("done", "ignored")        # 처리 시각을 적는 상태 / states that carry a handled time
DEFAULT_DAYS = 7
MAX_SPAN_DAYS = 92
DEFAULT_LIST = 500
MAX_LIST = 1000
MAX_TOOLS = 40                             # 실행 하나에 남기는 API 줄 / API rows kept per run
MAX_NOTE = 160
MAX_NAME = 80
MAX_MEMO = 300
MAX_REJECT = 10
MAX_ALERTS = 500
SEED_DAYS = 30
SEED_RNG = 20261205
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALERT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
PERSON_RE = re.compile(r"^u[1-9][0-9]{0,2}$")
_CTRL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]")   # 줄바꿈(\n)만 남긴다 / keeps newlines only
WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")

# ── 문구(한국어) / messages (Korean) ────────────────────────────────────────────────────────────────
NO_ACCESS = store.NO_ACCESS
OPS_ONLY = "운영 현황은 고객사 관리자와 플랫폼 운영자만 볼 수 있습니다."
ALERTS_ONLY = "보안 경고는 고객사 관리자와 플랫폼 운영자만 보고 처리할 수 있습니다."
RESET_ONLY = store.RESET_ONLY
BAD_DATE = "기간은 YYYY-MM-DD 모양의 날짜여야 합니다."
BAD_ORDER = "시작일이 종료일보다 늦습니다."
LONG_SPAN = f"기간은 {MAX_SPAN_DAYS}일까지 고를 수 있습니다."
BAD_LIMIT = f"limit 은 1~{MAX_LIST} 사이 숫자여야 합니다."
BAD_AGENT = "에이전트 id 모양이 올바르지 않습니다."
BAD_IDS = f"ids 는 승인 id 글 목록(1~{MAX_REJECT}개)이어야 합니다."
BAD_STATE = "상태는 new(새 경고) · checking(확인 중) · done(처리 완료) · ignored(무시) 가운데 하나여야 합니다."
BAD_ASSIGNEE = "담당자는 플랫폼 사용자 번호(예: u3)여야 합니다."
LONG_MEMO = f"메모는 {MAX_MEMO}자까지 쓸 수 있습니다."
BAD_ALERT_BODY = '요청 모양이 올바르지 않습니다({"state": ..., "assignee": ..., "memo": ...}).'
NO_ALERT = "보안 경고를 찾을 수 없습니다."
# 실행 한 줄의 사유(서버 고정 문구만, 모델 글 · 사용자 입력은 넣지 않는다) / a run's note: fixed server text only, never model or user text
NOTE = {
    "model_down": "모델이 응답하지 않아 멈춤",
    "result_invalid": "결과를 화면 모양으로 만들지 못함",
    "result_unavailable": "에이전트가 결과를 만들 수 없다고 답함",
    "rounds": "판단 단계 한도에 닿아 멈춤",
    "calls": "도구 호출 한도에 닿아 멈춤",
    "budget": "응답 시간 한도에 닿아 멈춤",
    "stopped": "사용자가 멈추거나 연결이 끊김",
    "timeout": "응답 시간이 길어져 이 호출을 멈춤",
    "handoff": "쓰기 확인이 필요해 전문 화면으로 넘김",
    "confirm": "쓰기 확인을 기다림",
    "rejected": "쓰기를 거절함",
}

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


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _hash(token: str) -> str:
    """승인 id 는 원문 대신 sha256 만 둔다 / approval ids are kept as sha256 only"""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _create(conn: Any) -> None:
    """표 셋(추가만, 있으면 그대로) / the three tables (add only, kept when present)"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS aplat_runs(
          id TEXT PRIMARY KEY,
          started TEXT NOT NULL,
          ended TEXT NOT NULL DEFAULT '',
          agent_id TEXT NOT NULL,
          agent_name TEXT NOT NULL DEFAULT '',
          who TEXT NOT NULL DEFAULT '',
          via TEXT NOT NULL DEFAULT 'chat',
          result TEXT NOT NULL DEFAULT 'ok',
          ms INTEGER NOT NULL DEFAULT 0,
          calls INTEGER NOT NULL DEFAULT 0,
          confirms INTEGER NOT NULL DEFAULT 0,
          approved INTEGER NOT NULL DEFAULT 0,
          rejected INTEGER NOT NULL DEFAULT 0,
          note TEXT NOT NULL DEFAULT '',
          tools TEXT NOT NULL DEFAULT '[]',
          seed INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS aplat_runs_started ON aplat_runs(started)")
    conn.execute("CREATE INDEX IF NOT EXISTS aplat_runs_agent ON aplat_runs(agent_id, started)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS aplat_run_confirms(
          token TEXT PRIMARY KEY,
          run_id TEXT NOT NULL,
          who TEXT NOT NULL DEFAULT '',
          code TEXT NOT NULL DEFAULT '',
          name TEXT NOT NULL DEFAULT '',
          decision TEXT NOT NULL DEFAULT '',
          at TEXT NOT NULL,
          decided TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS aplat_run_confirms_run ON aplat_run_confirms(run_id)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS aplat_alerts(
          id TEXT PRIMARY KEY,
          at TEXT NOT NULL,
          title TEXT NOT NULL,
          sev TEXT NOT NULL DEFAULT '주의',
          who TEXT NOT NULL DEFAULT '',
          target TEXT NOT NULL DEFAULT '',
          place TEXT NOT NULL DEFAULT '',
          reason TEXT NOT NULL DEFAULT '',
          state TEXT NOT NULL DEFAULT 'new',
          assignee TEXT NOT NULL DEFAULT '',
          memo TEXT NOT NULL DEFAULT '',
          handled_at TEXT NOT NULL DEFAULT '',
          updated_at TEXT NOT NULL DEFAULT '',
          updated_by TEXT NOT NULL DEFAULT '',
          seed INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS aplat_alerts_at ON aplat_alerts(at)")


def init_agent_platform_ops(enable: bool = True) -> bool:
    """표를 만들고(추가만) 비었으면 시드를 한 번 넣는다. enable 이면 실행 기록을 켠다(rt.RUN_LEDGER). 실패해도 앱은 멈추지 않는다
    (경고 로그, 기록은 꺼진 채) / creates the tables (add only), seeds once while empty and, with enable, switches the run ledger on;
    a failure never stops the app (a warning, the ledger stays off)"""
    if enable:   # 직접 만든 에이전트 실행 관문은 표 준비와 상관없이 켠다(2026-12-05) / the custom-agent gate, whatever happens to the tables
        rt.RUN_GATE = store.run_block
    try:
        with _LOCK, _tx() as conn:
            _create(conn)
            now = kst.now()
            if not conn.execute("SELECT 1 FROM aplat_runs LIMIT 1").fetchone():
                _seed_runs(conn, now)
            if not conn.execute("SELECT 1 FROM aplat_alerts LIMIT 1").fetchone():
                _seed_alerts(conn, now)
    except Exception as exc:  # noqa: BLE001
        logger.warning("운영 화면 표를 준비하지 못했습니다(실행 기록 꺼짐): %s / could not prepare the ops tables (ledger off)",
                       type(exc).__name__)
        return False
    if enable:
        rt.RUN_LEDGER = LEDGER
    return True


# ── 역할 · 기간 / roles and periods ─────────────────────────────────────────────────────────────────
def _role(acting_user_id: str) -> str:
    """보기 사용자 번호 → 플랫폼 역할(시험이 바꾼다) / the view-as number → the platform role (tests replace this)"""
    return screen.role_of(acting_user_id)


def _who(acting_user_id: str) -> tuple[str, str]:
    """(역할, 나 = 예시 인물). none = 403 / (role, me as the sample person); none is a 403"""
    role = _role(acting_user_id or "")
    if role not in ROLE_PEOPLE:
        raise HTTPException(403, NO_ACCESS)
    return role, ROLE_PEOPLE[role]


def _day(value: str) -> date:
    if not DAY_RE.match(value or ""):
        raise HTTPException(422, BAD_DATE)
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, BAD_DATE) from None


def period(start: str = "", end: str = "") -> tuple[date, date]:
    """기간(한국 날짜, 둘 다 포함): 둘 다 없으면 오늘까지 7일, to 가 없으면 오늘까지, from 이 없으면 to 까지 7일. 92일까지
    the period (KST dates, inclusive): none = the 7 days up to today; no to = up to today; no from = 7 days up to to; 92 days at most"""
    b = _day(end) if end else kst.today()
    a = _day(start) if start else b - timedelta(days=DEFAULT_DAYS - 1)
    if a > b:
        raise HTTPException(422, BAD_ORDER)
    if (b - a).days + 1 > MAX_SPAN_DAYS:
        raise HTTPException(422, LONG_SPAN)
    return a, b


def bounds(a: date, b: date) -> tuple[str, str]:
    """[a 00:00:00, b+1 00:00:00) 의 KST ISO 글(글 비교로 거른다) / the KST ISO bounds (filtered by text comparison)"""
    return f"{a.isoformat()}T00:00:00", f"{(b + timedelta(days=1)).isoformat()}T00:00:00"


# ── 보이는 모양 / views ────────────────────────────────────────────────────────────────────────────────
def _tool_rows(raw: Any) -> list[list]:
    try:
        items = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return [x for x in items if isinstance(x, list) and len(x) >= 4] if isinstance(items, list) else []


def run_view(row: Any) -> dict:
    """실행 한 줄 → 화면 모양 / one run row → the page's shape"""
    confirms, approved, rejected = int(row["confirms"]), int(row["approved"]), int(row["rejected"])
    return {"id": row["id"], "at": row["started"], "ended": row["ended"], "agent_id": row["agent_id"],
            "agent": row["agent_name"] or row["agent_id"], "who": row["who"], "via": row["via"], "result": row["result"],
            "ms": int(row["ms"]), "calls": int(row["calls"]), "confirms": confirms, "approved": approved, "rejected": rejected,
            "pending": max(0, confirms - approved - rejected), "note": row["note"],
            "tools": [{"code": str(x[0]), "name": str(x[1]), "state": str(x[2]), "ms": x[3] if isinstance(x[3], int) else 0}
                      for x in _tool_rows(row["tools"])],
            "seed": bool(row["seed"])}


def alert_view(row: Any) -> dict:
    return {k: row[k] for k in ("id", "at", "title", "sev", "who", "target", "place", "reason", "state", "assignee", "memo",
                                "handled_at", "updated_at", "updated_by")} | {"seed": bool(row["seed"])}


def _blank() -> dict:
    return {"runs": 0, "ok": 0, "error": 0, "denied": 0, "confirm": 0, "cancel": 0, "calls": 0, "confirms": 0, "approved": 0,
            "rejected": 0, "pending": 0, "ms_sum": 0, "ms_n": 0, "people": set()}


def _add(acc: dict, r: dict) -> None:
    acc["runs"] += 1
    if r["result"] in RESULTS:
        acc[r["result"]] += 1
    acc["calls"] += r["calls"]
    acc["confirms"] += r["confirms"]
    acc["approved"] += r["approved"]
    acc["rejected"] += r["rejected"]
    acc["pending"] += r["pending"]
    if r["result"] != "denied" and r["ms"] > 0:   # 권한 차단은 돌지 않았다 / denied runs never ran
        acc["ms_sum"] += r["ms"]
        acc["ms_n"] += 1
    if r["who"]:
        acc["people"].add(r["who"])


def _close(acc: dict) -> dict:
    out = {k: v for k, v in acc.items() if k not in ("ms_sum", "ms_n", "people")}
    out["avg_ms"] = int(round(acc["ms_sum"] / acc["ms_n"])) if acc["ms_n"] else 0
    out["people"] = len(acc["people"])
    return out


def aggregate(rows: list[dict], a: date, b: date) -> dict:
    """기간의 실행 줄(최근 것부터) → 합계 · 기간별 막대 · 에이전트별 · API별 · 사용자별 / the period's runs (newest first) → totals, buckets, per agent,
    per API and per person.
    하루면 시간별(0~23시), 아니면 날짜별 / hourly (0 to 23) for one day, otherwise daily"""
    hourly = a == b
    if hourly:
        keys = [f"{h:02d}" for h in range(24)]
        labels = {k: f"{int(k)}시" for k in keys}
    else:
        days = [a + timedelta(days=i) for i in range((b - a).days + 1)]
        keys = [d.isoformat() for d in days]
        labels = {d.isoformat(): f"{d.month}/{d.day} {WEEKDAYS[d.weekday()]}" for d in days}
    series = {k: {"key": k, "label": labels[k], "runs": 0, "calls": 0, "ok": 0, "error": 0, "denied": 0} for k in keys}
    totals, agents = _blank(), {}
    apis: dict[str, dict] = {}    # API 코드별 실제 호출(완료 · 오류, 사용량 화면) / calls actually made per API code (the usage page)
    users: dict[str, dict] = {}   # 실행한 사람(예시 인물)별 / per person (the sample person)
    for r in rows:
        for t in r["tools"]:
            if t["state"] in ("ok", "error"):
                ap = apis.get(t["code"])
                if ap is None:            # 처음 본 줄 = 가장 최근 = 그 이름 / the newest row names it
                    ap = apis[t["code"]] = {"code": t["code"], "name": t["name"] or t["code"], "calls": 0, "ok": 0, "error": 0}
                ap["calls"] += 1
                ap[t["state"]] += 1
        if r["who"]:
            u = users.setdefault(r["who"], {"who": r["who"], "runs": 0, "calls": 0})
            u["runs"] += 1
            u["calls"] += r["calls"]
        _add(totals, r)
        key = r["at"][11:13] if hourly else r["at"][:10]
        s = series.get(key)
        if s is not None:
            s["runs"] += 1
            s["calls"] += r["calls"]
            if r["result"] in ("ok", "error", "denied"):
                s[r["result"]] += 1
        ag = agents.get(r["agent_id"])
        if ag is None:   # 처음 본 줄 = 가장 최근 = 그 이름 / the first row seen is the newest, so its name wins
            ag = agents[r["agent_id"]] = {"agent_id": r["agent_id"], "name": r["agent"], "last_at": r["at"], **_blank()}
        _add(ag, r)
    per = [_close(x) for x in agents.values()]
    per.sort(key=lambda x: (-x["runs"], x["name"]))
    return {"bucket": "hour" if hourly else "day", "totals": _close(totals), "series": [series[k] for k in keys], "agents": per,
            "apis": sorted(apis.values(), key=lambda x: (-x["calls"], x["code"])),
            "users": sorted(users.values(), key=lambda x: (-x["runs"], x["who"]))}


# ── 실행 기록 쓰기 / writing run records ────────────────────────────────────────────────────────────────
def _new_id() -> str:
    return f"RUN-{kst.now():%m%d}-{secrets.token_hex(4).upper()}"


def _agent_name(agent_id: str) -> str:
    """저장소의 이름(있으면, 기본 제공은 시드 정의) / the store's name when known (built-ins from the seed definition)"""
    try:
        rec = store.record(agent_id)
    except Exception:  # noqa: BLE001 - 저장소 표가 없으면 요청 이름 / without the store table the request name is used
        return ""
    name = rec.get("name") if isinstance(rec, dict) else None
    return name.strip()[:MAX_NAME] if isinstance(name, str) else ""


def _ms_of(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else 0


class Tracker:
    """실행 한 번(run 턴 하나 또는 홈의 중첩 호출 하나)의 기록. 이벤트를 엿보고(see) 끝날 때 한 번 쓴다(finish)
    one run's record (a run turn or a nested home call): it peeks at the events (see) and writes once at the end (finish)"""

    def __init__(self, *, who: str, agent_id: str, agent_name: str, via: str, approvals: list[str] | None = None,
                 cards: bool = True):
        self.id = _new_id()
        self.started = kst.now_iso()
        self.t0 = time.monotonic()
        self.who, self.agent_id, self.via = who, agent_id, via
        self.agent_name = str(agent_name or "").strip()[:MAX_NAME]
        self.approvals = [x for x in (approvals or []) if isinstance(x, str) and x][:rt.MAX_APPROVALS]
        self.cards = cards                  # 확인 카드를 남기나(홈 중첩 호출은 handoff 라 아니다) / keep confirm cards (not for home handoffs)
        self.calls_by_id: dict[str, tuple[str, str]] = {}
        self.tools: list[list] = []         # [code, 이름, 상태, ms] / [code, name, state, ms]
        self.calls = 0
        self.confirms: list[tuple[str, str, str]] = []   # (승인 id sha256, code, 이름) / (approval id sha256, code, name)
        self.closed = False
        self.lock = threading.Lock()

    def _tool(self, code: str, name: str, state: str, ms: int) -> None:
        if len(self.tools) < MAX_TOOLS:
            self.tools.append([code, name, state, ms])

    def see(self, kind: str, data: Any) -> None:
        """실행 이벤트 하나 엿보기(도구 이름 · 상태 · ms · 확인 카드만, 입력 · 응답은 보지 않는다) / peek at one event (tool names,
        states, ms and confirm cards only; never inputs or responses)"""
        try:
            if not isinstance(data, dict):
                return
            with self.lock:
                if kind == "tool_call":
                    code = str(data.get("code") or "")[:80]
                    name = str(data.get("name") or data.get("fn") or code)[:80]
                    self.calls_by_id[str(data.get("id") or "")] = (code, name)
                    if data.get("state") == "confirm":
                        self._tool(code, name, "confirm", 0)
                elif kind == "tool_result":
                    code, name = self.calls_by_id.get(str(data.get("id") or ""), ("", ""))
                    source = data.get("source")
                    if source in ("refused", "repeat"):
                        state = str(source)
                    else:
                        state = "ok" if data.get("ok") else "error"
                        self.calls += 1
                    self._tool(code, name, state, _ms_of(data.get("ms")))
                elif kind == "confirm" and self.cards:
                    token = data.get("id")
                    if isinstance(token, str) and token:
                        self.confirms.append((_hash(token), str(data.get("code") or "")[:80], str(data.get("name") or "")[:80]))
        except Exception:  # noqa: BLE001 - 기록은 실행을 막지 않는다 / recording never blocks the run
            logger.debug("실행 이벤트를 읽지 못했습니다 / could not read a run event", exc_info=True)

    def finish(self, result: str, note: str = "") -> None:
        """끝난 실행을 한 번 쓴다(두 번째부터는 무시, 실패는 경고 로그만) / writes the finished run once (later calls ignored, failures logged)"""
        with self.lock:
            if self.closed:
                return
            self.closed = True
        ms = 0 if result == "denied" else int((time.monotonic() - self.t0) * 1000)
        try:
            _record(self, result, note[:MAX_NOTE], ms)
        except Exception as exc:  # noqa: BLE001
            logger.warning("실행 기록을 남기지 못했습니다: %s / could not record a run", type(exc).__name__)

    def settle_job(self, ok: bool, pending: list, why: str = "") -> None:
        """홈 중첩 호출이 끝났을 때(오케스트레이터 Job.settle) / when a nested home call settles (the orchestrator's Job.settle)"""
        if pending:
            self.finish("ok", NOTE["handoff"])
        elif why == "cancel":
            self.finish("cancel", NOTE["stopped"])
        elif why in ("timeout", "rounds", "calls", "budget"):
            self.finish("error", NOTE[why])
        elif ok:
            self.finish("ok")
        else:
            self.finish("error", NOTE["model_down"])


def _record(tr: Tracker, result: str, note: str, ms: int) -> None:
    """실행 한 줄 쓰기. 승인한 카드가 있으면 그 카드의 실행을 이어 고친다 / writes one run; approved cards continue their own run"""
    now = kst.now_iso()
    name = _agent_name(tr.agent_id) or tr.agent_name or tr.agent_id
    with _LOCK, _tx() as conn:
        parent, fresh, unrejected = None, [], 0
        if tr.approvals:
            hashes = [_hash(t) for t in tr.approvals]
            rows = conn.execute(f"SELECT token, run_id, decision FROM aplat_run_confirms WHERE token IN ({','.join('?' * len(hashes))})",
                                hashes).fetchall()
            for row in rows:
                cand = conn.execute("SELECT * FROM aplat_runs WHERE id=?", (row["run_id"],)).fetchone()
                if cand is not None and cand["agent_id"] == tr.agent_id:
                    parent = cand
                    break
            if parent is not None:
                mine = [row for row in rows if row["run_id"] == parent["id"] and row["decision"] != "approved"]
                fresh = [row["token"] for row in mine]
                unrejected = sum(1 for row in mine if row["decision"] == "rejected")
                if fresh:
                    conn.execute(f"UPDATE aplat_run_confirms SET decision='approved', decided=? WHERE token IN ({','.join('?' * len(fresh))})",
                                 [now, *fresh])
        if parent is not None:
            tools = (_tool_rows(parent["tools"]) + tr.tools)[-MAX_TOOLS:]
            conn.execute("UPDATE aplat_runs SET ended=?, result=?, ms=?, calls=?, confirms=?, approved=?, rejected=?, note=?, tools=? WHERE id=?",
                         (now, result, int(parent["ms"]) + ms, int(parent["calls"]) + tr.calls, int(parent["confirms"]) + len(tr.confirms),
                          int(parent["approved"]) + len(fresh), max(0, int(parent["rejected"]) - unrejected), note, _dump(tools),
                          parent["id"]))
            run_id = parent["id"]
        else:
            n = len(tr.approvals)   # 기록이 없는 카드의 승인(기록을 켜기 전 등) / approvals of unrecorded cards (e.g. before the ledger)
            conn.execute("INSERT INTO aplat_runs(id, started, ended, agent_id, agent_name, who, via, result, ms, calls, confirms, approved, "
                         "rejected, note, tools, seed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,?,?,0)",
                         (tr.id, tr.started, now, tr.agent_id, name[:MAX_NAME], tr.who, tr.via, result, ms, tr.calls,
                          len(tr.confirms) + n, n, note, _dump(tr.tools[:MAX_TOOLS])))
            run_id = tr.id
        for token, code, cname in tr.confirms:
            conn.execute("INSERT OR IGNORE INTO aplat_run_confirms(token, run_id, who, code, name, decision, at, decided) "
                         "VALUES(?,?,?,?,?,'',?,'')", (token, run_id, tr.who, code, cname, now))


class Ledger:
    """실행 엔진 · 오케스트레이터가 부르는 기록 창구(rt.RUN_LEDGER) / the recording entry point the runtime and orchestrator call"""

    @staticmethod
    def _ok(agent_id: str) -> bool:
        return isinstance(agent_id, str) and bool(store.ID_RE.match(agent_id))

    def denied(self, *, role: str, agent_id: str, agent_name: str, via: str, note: str) -> None:
        """실행할 수 없는 사람의 run 요청(403) 한 줄 / one run request refused with a 403"""
        if self._ok(agent_id):
            Tracker(who=ROLE_PEOPLE.get(role, ""), agent_id=agent_id, agent_name=agent_name, via=via).finish("denied", str(note or ""))

    def turn(self, job: Callable, *, role: str, agent_id: str, agent_name: str, via: str, approvals: list[str]) -> Callable:
        """run 턴 하나를 감싼다: 이벤트를 엿보고 끝(done · 오류 · 멈춤)에 한 줄 / wraps one run turn: peek at events, one row at the end"""
        if not self._ok(agent_id):
            return job
        tr = Tracker(who=ROLE_PEOPLE.get(role, ""), agent_id=agent_id, agent_name=agent_name, via=via, approvals=approvals)

        def wrapped(emit: Callable[[str, dict], None], cancel: Callable[[], bool]) -> dict:
            def tap(kind: str, data: dict) -> None:
                tr.see(kind, data)
                emit(kind, data)
            try:
                out = job(tap, cancel)
            except rt.Cancelled:
                tr.finish("cancel", NOTE["stopped"])
                raise
            except rt.TurnError as exc:
                tr.finish("error", NOTE.get(exc.code or "", NOTE["model_down"]))
                raise
            except Exception:
                tr.finish("error", NOTE["model_down"])
                raise
            stopped = out.get("stopped") if isinstance(out, dict) else ""
            if stopped == "confirm":
                tr.finish("confirm", NOTE["confirm"])
            elif stopped in ("rounds", "calls", "budget"):
                tr.finish("error", NOTE[stopped])
            else:
                tr.finish("ok")
            return out
        return wrapped

    def nested(self, *, role: str, agent_id: str, agent_name: str) -> Tracker | None:
        """홈 오케스트레이터가 부르는 에이전트 하나(확인 카드 없음 = handoff) / one agent called by the home orchestrator (handoffs, no cards)"""
        if not self._ok(agent_id):
            return None
        return Tracker(who=ROLE_PEOPLE.get(role, ""), agent_id=agent_id, agent_name=agent_name, via="home", cards=False)


LEDGER = Ledger()


# ── 시드(가상 기록) / seeds (fictional records) ──────────────────────────────────────────────────────────
PEOPLE = ("u1", "u2", "u3", "u4", "u5", "u6")
SEED_HOURS = (8, 9, 9, 10, 10, 11, 11, 13, 14, 14, 15, 16, 16, 17, 18)
# (에이전트 id, 비중, 실행 허용 사람, 조회 도구, 쓰기 도구, 실행 화면이 있나) / (agent id, weight, allowed people, reads, writes, has a run screen)
SEED_PLAN = (
    ("email-order", 26, ("u1", "u2", "u3", "u5", "u6"),
     (("wa:agent_email:get_work_status", "업무 현황 조회"), ("wa:agent_email:list_mails", "메일 목록 조회"),
      ("wa:agent_email:get_mail", "메일 상세 조회")), (("wa:agent_email:create_order", "ERP 주문등록"),), False),
    ("web-order", 24, ("u1", "u2", "u3", "u6"), (("web.order.list", "웹 주문 점검"),), (("web.order.register", "판매 주문 등록"),), True),
    ("ship-check", 18, ("u1", "u2", "u3", "u5", "u6"), (("order.read", "웹 주문 조회"), ("inventory.read", "재고 조회")),
     (("salesorder.create", "판매 주문 등록"),), True),
    ("demand", 12, ("u2", "u3", "u6"), (("demand.forecast", "품목별 수요 전망"), ("demand.risk", "출하 위험 주문")), (), True),
    ("personal", 16, ("u1", "u2", "u3", "u4", "u5", "u6"),
     (("gw.today", "오늘 업무 요약"), ("gw.calendar.list", "일정 조회"), ("gw.mail.list", "메일 목록")),
     (("gw.calendar.add", "일정 추가"), ("gw.mail.send", "메일 보내기")), True),
)
SEED_NAMES = {"email-order": "이메일 주문 자동화", "web-order": "웹 주문 자동화", "ship-check": "출하 준비 점검", "demand": "영업 수요 예측",
              "personal": "개인 업무 관리", "bank-recon": "은행 입금 대사"}
# (id, 며칠 전, 시각, 제목, 심각도, 사용자, 대상, 위치, 이유, 상태, 담당자, 메모, 처리까지 걸린 분) / the alert seeds
SEED_ALERTS = (
    ("a1", 2, "08:47", "권한 없는 API 호출 시도", "높음", "u5", "웹 주문 조회 (order.read)", "에이전트 API · 출하 준비 점검",
     "호출 권한이 없는 사용자가 에이전트를 통해 API를 호출했습니다.", "new", "", "", 0),
    ("a2", 2, "08:57", "쓰기 확인 누락", "높음", "u1", "판매 주문 등록 (salesorder.create)", "에이전트 API · 이메일 주문 자동화",
     "사용자 확인 없이 쓰기 API 실행이 요청되어 서버가 막았습니다.", "new", "", "", 0),
    ("a3", 3, "18:20", "서비스 연결 변경", "주의", "u6", "조직 조회 (organization.read)", "API 등록 · 호출 주소 변경",
     "호출 주소가 바뀌었습니다. 이 서비스의 권한을 다시 확인하세요.", "new", "", "", 0),
    ("a4", 3, "14:05", "게시되지 않은 에이전트 실행 시도", "주의", "u4", "은행 입금 대사 (초안)", "에이전트 화면 열기",
     "게시 전인 에이전트를 실행하려 했습니다.", "new", "", "", 0),
    ("a5", 6, "11:12", "허용되지 않은 에이전트 실행 시도", "주의", "u4", "영업 수요 예측", "에이전트 대화",
     "실행 허용 사용자가 아닌 사람이 에이전트를 실행하려 해 서버가 막았습니다.", "checking", "u3",
     "재무팀 업무에 수요 전망이 필요한지 팀장에게 확인하는 중입니다.", 130),
    ("a6", 9, "16:40", "짧은 시간에 반복된 쓰기 요청", "주의", "u2", "판매 주문 등록 (web.order.register)", "웹 주문 자동화 · 실행 화면",
     "10분 안에 같은 주문 번호로 쓰기 요청이 여러 번 들어왔습니다.", "done", "u3",
     "단추를 여러 번 누른 것으로 확인했습니다. 같은 주문 번호는 한 번만 등록되어 추가 조치는 없습니다.", 1560),
    ("a7", 14, "09:05", "권한 없는 API 호출 시도", "높음", "u5", "재고 조회 (inventory.read)", "홈 대화",
     "사용자별 제외가 걸린 사용자가 재고 조회를 요청했습니다.", "done", "u6",
     "사용자별 제외를 그대로 둡니다. 필요하면 API 서비스 요청으로 신청하도록 안내했습니다.", 190),
    ("a8", 21, "13:30", "서비스 연결 변경", "주의", "u6", "입금 내역 조회 (bank.deposit.read)", "API 등록 · 호출 주소 변경",
     "호출 주소가 시험 서버 주소로 바뀐 기록이 있습니다.", "ignored", "u6", "연결 시험 중에 바꾼 주소라 바로 되돌렸습니다.", 40),
)


def _seed_names() -> dict[str, str]:
    """시드 파일의 에이전트 이름(못 읽으면 고정 이름) / agent names from the seed file (fixed names on failure)"""
    out = dict(SEED_NAMES)
    try:
        for a in store.seed_agents():
            if isinstance(a.get("name"), str) and a["name"].strip():
                out[a["id"]] = a["name"].strip()[:MAX_NAME]
    except (OSError, ValueError):
        pass
    return out


def _seed_row(rng: random.Random, plan: tuple, names: dict, at: datetime, n: int) -> tuple:
    """시드 실행 한 줄(가상) / one fictional seed run"""
    aid, _, allowed, reads, writes, has_screen = plan
    name = names.get(aid, aid)
    via = rng.choices(VIAS, weights=(45, 35 if has_screen else 0, 20))[0]
    who = rng.choice(allowed)
    tools: list[list] = []
    confirms = approved = rejected = ms = 0
    result, note = "ok", ""
    roll = rng.random()

    def read_tools() -> list[list]:
        k = rng.randint(1, len(reads))
        return [[c, nm, "ok", rng.randint(60, 900)] for c, nm in reads[:k]]

    outsiders = [p for p in PEOPLE if p not in allowed]
    if roll < 0.04 and outsiders and via != "home":
        who = rng.choice(outsiders)
        result = "denied"
        note = f"{name} 에이전트의 실행 허용 사용자가 아닙니다. 고객사 관리자에게 실행 허용을 요청하세요."[:MAX_NOTE]
    elif roll < 0.11:
        tools = read_tools()
        if rng.random() < 0.5:
            tools[-1][2] = "error"
        why = rng.choice(("model_down", "model_down", "model_down", "budget", "rounds") +
                         (("result_invalid", "result_unavailable", "result_unavailable") if via == "screen" else ()))
        result, note = "error", NOTE[why]
        ms = {"budget": rng.randint(120_000, 126_000), "rounds": rng.randint(18_000, 42_000)}.get(why, rng.randint(3_000, 20_000))
    elif writes and roll < 0.42:
        tools = read_tools()
        wcode, wname = rng.choice(writes)
        tools.append([wcode, wname, "confirm", 0])
        if via == "home":
            note = NOTE["handoff"]
        else:
            confirms = 1
            pick = rng.random()
            if pick < 0.18:
                result, note, rejected = "cancel", NOTE["rejected"], 1
            elif pick < 0.28:
                result, note = "confirm", NOTE["confirm"]
            else:
                approved = 1
                tools.append([wcode, wname, "ok", rng.randint(150, 1_200)])
    else:
        tools = read_tools()
    calls = sum(1 for t in tools if t[2] in ("ok", "error"))
    if result != "denied" and not ms:
        ms = rng.randint(1_800, 6_500) + sum(t[3] for t in tools) + (rng.randint(800, 2_500) if approved else 0)
    ended = at + timedelta(milliseconds=ms)
    return (f"RUN-{at:%m%d}-S{n:04d}", _iso(at), _iso(ended), aid, name, who, via, result, ms, calls, confirms, approved, rejected,
            note, _dump(tools))


def _seed_runs(conn: Any, now: datetime) -> int:
    """지난 30일(오늘 포함, 지금 이전만)의 가상 실행 기록, 평일 6~11건 · 주말 1~3건 · 오늘은 4건 이상(08시부터 지금 사이)
    fictional runs over the last 30 days up to now: 6 to 11 on weekdays, 1 to 3 on weekends, at least 4 today (between 08:00 and now)"""
    rng = random.Random(SEED_RNG)
    names = _seed_names()
    weights = [p[1] for p in SEED_PLAN]
    n = 0
    for back in range(SEED_DAYS - 1, -1, -1):
        day = (now - timedelta(days=back)).date()
        count = rng.randint(1, 3) if day.weekday() >= 5 else rng.randint(6, 11)
        first = now.replace(hour=8, minute=0, second=0, microsecond=0)
        if first >= now:   # 아침 8시 전이면 0시부터 / before 08:00 start at midnight
            first = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if back == 0:
            count = max(count, 4)
        for _ in range(count):
            if back == 0:
                span = int((now - first).total_seconds()) - 60
                at = first + timedelta(seconds=rng.randint(0, span)) if span > 0 else now
            else:
                at = datetime(day.year, day.month, day.day, rng.choice(SEED_HOURS), rng.randint(0, 59), rng.randint(0, 59))
            plan = rng.choices(SEED_PLAN, weights=weights)[0]
            if at >= now:   # 오늘 아직 오지 않은 시각 / later today
                continue
            n += 1
            conn.execute("INSERT OR REPLACE INTO aplat_runs(id, started, ended, agent_id, agent_name, who, via, result, ms, calls, confirms, "
                         "approved, rejected, note, tools, seed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)", _seed_row(rng, plan, names, at, n))
    return n


def _seed_alerts(conn: Any, now: datetime) -> int:
    """보안 경고 시드 8건(앞 넷 = 화면의 예시 경고, 뒤 넷 = 처리 흐름을 보이는 지난 경고) / eight alert seeds"""
    for (aid, back, hm, title, sev, who, target, place, reason, state, assignee, memo, took) in SEED_ALERTS:
        hh, mm = (int(x) for x in hm.split(":"))
        d = (now - timedelta(days=back)).date()
        at = datetime(d.year, d.month, d.day, hh, mm)
        changed = _iso(at + timedelta(minutes=took)) if state != "new" else ""
        conn.execute("INSERT OR REPLACE INTO aplat_alerts(id, at, title, sev, who, target, place, reason, state, assignee, memo, handled_at, "
                     "updated_at, updated_by, seed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
                     (aid, _iso(at), title, sev, who, target, place, reason, state, assignee, memo,
                      changed if state in CLOSED_STATES else "", changed, assignee if changed else ""))
    return len(SEED_ALERTS)


# ── 엔드포인트 / endpoints ──────────────────────────────────────────────────────────────────────────
def _alert_counts(conn: Any, where: str = "", args: tuple = ()) -> dict:
    out = {k: 0 for k in ALERT_STATES}
    for row in conn.execute(f"SELECT state, COUNT(*) AS n FROM aplat_alerts {where} GROUP BY state", args).fetchall():
        if row["state"] in out:
            out[row["state"]] = int(row["n"])
    out["total"] = sum(out[k] for k in ALERT_STATES)
    return out


@router.get("/api/agent-platform/ops")
def ops_summary(acting_user_id: str = "", start: str = Query(default="", alias="from"), to: str = "") -> dict:
    """운영 현황 집계(관리자 · 운영자) / the operations summary (admins and operators)"""
    role, _me = _who(acting_user_id)
    if role not in ADMIN_ROLES:
        raise HTTPException(403, OPS_ONLY)
    a, b = period(start, to)
    lo, hi = bounds(a, b)
    with _tx() as conn:
        rows = [run_view(r) for r in conn.execute("SELECT * FROM aplat_runs WHERE started >= ? AND started < ? ORDER BY started DESC, id DESC",
                                                  (lo, hi)).fetchall()]
        alerts = _alert_counts(conn, "WHERE at >= ? AND at < ?", (lo, hi))
        open_all = conn.execute("SELECT COUNT(*) AS n FROM aplat_alerts WHERE state IN ('new', 'checking')").fetchone()["n"]
    out = aggregate(rows, a, b)
    alerts["open_all"] = int(open_all)
    out.update({"from": a.isoformat(), "to": b.isoformat(), "days": (b - a).days + 1, "today": kst.today().isoformat(), "role": role,
                "scope": "all", "alerts": alerts, "recent": rows[:5], "seed_runs": sum(1 for r in rows if r["seed"])})
    return out


@router.get("/api/agent-platform/runs")
def list_runs(acting_user_id: str = "", start: str = Query(default="", alias="from"), to: str = "", agent: str = "",
              limit: str = "") -> dict:
    """실행 이력(실행 사용자 이상: 실행 사용자 · 개발자는 본인 것만) / run history (runners and up; runners and developers their own)"""
    role, me = _who(acting_user_id)
    mine = role not in ADMIN_ROLES
    where, args = [], []
    span = None
    if start or to:
        a, b = period(start, to)
        where += ["started >= ?", "started < ?"]
        args += list(bounds(a, b))
        span = (a.isoformat(), b.isoformat())
    if agent:
        if not store.ID_RE.match(agent):
            raise HTTPException(422, BAD_AGENT)
        where.append("agent_id = ?")
        args.append(agent)
    if mine:
        where.append("who = ?")
        args.append(me)
    if limit and (not limit.isdigit() or not 1 <= int(limit) <= MAX_LIST):
        raise HTTPException(422, BAD_LIMIT)
    cap = int(limit) if limit else DEFAULT_LIST
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    with _tx() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS n FROM aplat_runs {clause}", args).fetchone()["n"]
        rows = conn.execute(f"SELECT * FROM aplat_runs {clause} ORDER BY started DESC, id DESC LIMIT ?", [*args, cap]).fetchall()
    return {"runs": [run_view(r) for r in rows], "total": int(total), "limit": cap, "scope": "mine" if mine else "all", "role": role,
            "from": span[0] if span else "", "to": span[1] if span else ""}


@router.post("/api/agent-platform/runs/reject")
def reject_cards(body: Any = Body(default=None), acting_user_id: str = "") -> dict:
    """쓰기 확인 카드 거절(카드를 받은 사람만, 아직 정하지 않은 카드만). 모든 카드가 거절되면 그 실행은 취소
    rejects write confirm cards (their receiver only, undecided cards only); a run whose cards are all rejected becomes cancelled"""
    _role_name, me = _who(acting_user_id)
    ids = body.get("ids") if isinstance(body, dict) else None
    if (not isinstance(ids, list) or not 1 <= len(ids) <= MAX_REJECT
            or not all(isinstance(x, str) and 0 < len(x) <= rt.MAX_APPROVAL_ID for x in ids)):
        raise HTTPException(422, BAD_IDS)
    hashes = list(dict.fromkeys(_hash(x) for x in ids))
    now = kst.now_iso()
    with _LOCK, _tx() as conn:
        rows = conn.execute(f"SELECT token, run_id FROM aplat_run_confirms WHERE token IN ({','.join('?' * len(hashes))}) "
                            "AND who=? AND decision=''", [*hashes, me]).fetchall()
        by_run: dict[str, int] = {}
        for row in rows:
            by_run[row["run_id"]] = by_run.get(row["run_id"], 0) + 1
        if rows:
            conn.execute(f"UPDATE aplat_run_confirms SET decision='rejected', decided=? WHERE token IN ({','.join('?' * len(rows))})",
                         [now, *[r["token"] for r in rows]])
        for run_id, n in by_run.items():
            run = conn.execute("SELECT result, confirms, approved, rejected FROM aplat_runs WHERE id=?", (run_id,)).fetchone()
            if run is None:
                continue
            rejected = int(run["rejected"]) + n
            if run["result"] == "confirm" and int(run["approved"]) == 0 and rejected >= int(run["confirms"]):
                conn.execute("UPDATE aplat_runs SET rejected=?, result='cancel', note=?, ended=? WHERE id=?", (rejected, NOTE["rejected"], now, run_id))
            else:
                conn.execute("UPDATE aplat_runs SET rejected=? WHERE id=?", (rejected, run_id))
    return {"ok": True, "updated": len(rows)}


def _admin(acting_user_id: str) -> tuple[str, str]:
    role, me = _who(acting_user_id)
    if role not in ADMIN_ROLES:
        raise HTTPException(403, ALERTS_ONLY)
    return role, me


@router.get("/api/agent-platform/alerts")
def list_alerts(acting_user_id: str = "") -> dict:
    """보안 경고(관리자 이상, 최근 것부터 500건) / security alerts (admins and up, newest first, 500 at most)"""
    _admin(acting_user_id)
    with _tx() as conn:
        rows = conn.execute("SELECT * FROM aplat_alerts ORDER BY at DESC, id LIMIT ?", (MAX_ALERTS,)).fetchall()
        counts = _alert_counts(conn)
    return {"alerts": [alert_view(r) for r in rows], "counts": counts}


@router.patch("/api/agent-platform/alerts/{alert_id}")
def update_alert(alert_id: str, body: Any = Body(default=None), acting_user_id: str = "") -> dict:
    """처리 상태 · 담당자 · 메모 바꾸기(관리자 이상). 처리 완료 · 무시로 바꾸면 처리 시각을 적고, 새 경고 · 확인 중으로 되돌리면 지운다
    change the state, assignee and memo (admins and up); done or ignored stamps the handled time, new or checking clears it"""
    _role_name, me = _admin(acting_user_id)
    if not isinstance(body, dict):
        raise HTTPException(422, BAD_ALERT_BODY)
    state = body.get("state")
    if not isinstance(state, str) or state not in ALERT_STATES:
        raise HTTPException(422, BAD_STATE)
    assignee, memo = body.get("assignee"), body.get("memo")
    if assignee is not None and (not isinstance(assignee, str) or (assignee and not PERSON_RE.match(assignee))):
        raise HTTPException(422, BAD_ASSIGNEE)
    if memo is not None:
        if not isinstance(memo, str):
            raise HTTPException(422, LONG_MEMO)
        memo = _CTRL.sub("", memo).strip()
        if len(memo) > MAX_MEMO:
            raise HTTPException(422, LONG_MEMO)
    if not ALERT_ID_RE.match(alert_id or ""):
        raise HTTPException(404, NO_ALERT)
    now = kst.now_iso()
    with _LOCK, _tx() as conn:
        row = conn.execute("SELECT * FROM aplat_alerts WHERE id=?", (alert_id,)).fetchone()
        if row is None:
            raise HTTPException(404, NO_ALERT)
        if state in CLOSED_STATES:
            handled = row["handled_at"] if row["state"] in CLOSED_STATES and row["handled_at"] else now
        else:
            handled = ""
        conn.execute("UPDATE aplat_alerts SET state=?, assignee=?, memo=?, handled_at=?, updated_at=?, updated_by=? WHERE id=?",
                     (state, row["assignee"] if assignee is None else assignee, row["memo"] if memo is None else memo, handled, now, me,
                      alert_id))
        row = conn.execute("SELECT * FROM aplat_alerts WHERE id=?", (alert_id,)).fetchone()
    return {"alert": alert_view(row)}


@router.post("/api/agent-platform/ops/reset")
def reset_ops(acting_user_id: str = "") -> dict:
    """데모 초기화(운영자만): 실행 기록 · 확인 카드 · 보안 경고를 비우고 시드를 다시 / the demo reset (operators only)"""
    role, _me = _who(acting_user_id)
    if role != "operator":
        raise HTTPException(403, RESET_ONLY)
    with _LOCK, _tx() as conn:
        _create(conn)
        conn.execute("DELETE FROM aplat_runs")
        conn.execute("DELETE FROM aplat_run_confirms")
        conn.execute("DELETE FROM aplat_alerts")
        now = kst.now()
        runs = _seed_runs(conn, now)
        alerts = _seed_alerts(conn, now)
    return {"ok": True, "runs": runs, "alerts": alerts}
