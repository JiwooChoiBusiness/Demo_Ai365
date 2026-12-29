"""Agentic 모드 저장소(2026-10-19): 세션 · 이벤트 · 백그라운드 작업 · 설정(SQLite, 다른 스토어와 같은 db._conn() 패턴).

- agentic_sessions: 세션 1개 = 한 작업 폴더에서 이어지는 대화. 소유자는 뷰애즈 신원(acting_user_id, '' = 슈퍼).
- agentic_events: 트랜스크립트의 단일 원본. seq 는 세션 안에서 1부터 늘고(세션 행의 last_seq 와 한 트랜잭션), 스트리밍과
  이어 보기가 모두 여기서 읽는다. 한 번 쓴 이벤트는 고치지 않는다(승인 결정도 같은 approval_id 로 새 이벤트를 쓴다).
- agentic_tasks: background 로 띄운 명령의 상태 · 출력 · 종료 코드.
- agentic_settings: 관리 센터 'Agentic' 카드의 설정(키마다 JSON 값). get_settings() 가 기본값을 합쳐 돌려준다.
기동 정리: init_agentic() 이 이전 프로세스가 남긴 running · waiting 세션을 stopped 로 바꾸고 status 이벤트를 남긴다
(대기 중이던 승인은 거부로 닫고, 돌던 background 작업 행은 stopped 로 바꾼다).
2차(2026-10-19): 세션 열 connectors · notify · seen_seq · prev_perm · hooks_trust · compact_seq(없는 열만 ALTER), 플랜 모드,
agentic_checkpoints(git 체크포인트) · agentic_outputs(세션이 만들거나 고친 파일), 설정 notify_default · commands · skills · hooks
와 예산 compact_pct · max_subagents · subagent_max_steps. commands · skills · hooks 검증은 agentic_commands · agentic_hooks 가 한다.
내 컴퓨터 폴더(2026-10-20): 세션 열 kind = local(서버 폴더, 종전) | browser(사용자의 브라우저가 연 폴더). browser 세션의 folder 는
폴더 이름(표시용, realpath 하지 않는다)이고 extra_folders 는 늘 [] 이다(docs/agentic-browser-folder-contract.md A).
4차(2026-12-22): MODELS 의 efforts(모델이 받는 생각 깊이) · 세션 effort 검사 · 예산 max_sessions_total · 드라이브 루트 허용 폴더 거절
(norm_folder) · 세션 응답의 rules 에 안정된 id · label(저장 모양은 그대로) · 기동 정리의 retryable 표시 · 턴 판정 도우미(opens_turn ·
turn_answered).
에이전트 배포(2026-12-26, agents_contract5 A): 세션 열 agent_id · agent_version(없는 열만 ALTER), 세 번째 종류 kind = agent(에이전트 대화:
perm_mode 'agent', folder = 쓰는 사람이 연 폴더 이름 또는 '', create_agent_session 으로만 만든다). init_agentic 이 agents_store 의 표도 만든다.
수정 라운드(2026-12-26): DB 에는 kind 'browser' + agent_id 로 적고 읽을 때 agent 로 바꾼다(옛 코드로 돌아가도 서버 폴더 세션으로 보이지 않게).
6차 K · L2(2026-12-27): agentic_memory(맨 위 루프의 호출마다 모델이 낸 호출 파트와 모델이 받은 결과 전체, 사용자가 붙인 그림은 u<seq> 행)와
세션 첨부 폴더(<데이터 폴더>/agentic_attach/<세션>, 붙인 그림 · view_file 로 본 그림). 세션마다 MEMORY_MAX_BYTES(50MB)를 넘으면 오래된
본문 · 그림부터 버린다(trim_memory). 세션을 지우면 둘 다 지운다.
6차 2A 수정(2026-12-27, 독립 검토 fix2a): 기억의 bytes 는 글만 센다(그림 파일은 세션마다 ATTACH_MAX_BYTES 로 따로, 오래된 파일부터 지운다 =
그림이 글 기억을 밀어내지 않는다). 합계는 덮는 색인(session, dropped, bytes)으로 센다(큰 본문을 건너 읽지 않는다). get_memory 는 call_ids 를
나눠 묻고, delete_memory 는 압축으로 접힌 턴의 행 · 그림을 지운다. 상한으로 버린 행은 그림 이름만 남긴다('(그림: 이름)' 글로 재생). 저장 뒤
세션이 지워졌으면 첨부 · 기억 행을 치운다(삭제 경합). 되돌린 중간 글(assistant bounced)은 답이 아니다(turn_answered).
"""
# Agentic mode store (2026-10-19): sessions, events, background tasks and settings (SQLite, the same db._conn()
# pattern as the other stores).
# - agentic_sessions: one session = one conversation in one working folder, owned by the view-as identity ('' = super).
# - agentic_events: the single source of the transcript. seq grows from 1 inside a session (in one transaction with the
#   session row's last_seq); streaming and resume both read it. Events are never edited: an approval decision is a new
#   event with the same approval_id.
# - agentic_tasks: state, output and exit code of commands started in the background.
# - agentic_settings: the Admin Center 'Agentic' card (one JSON value per key); get_settings() merges the defaults.
# Boot cleanup: init_agentic() turns running and waiting sessions left by a previous process into stopped with a status
# event (pending approvals are closed as denied, running background task rows become stopped).
# Phase 2 (2026-10-19): session columns connectors, notify, seen_seq, prev_perm, hooks_trust and compact_seq (ALTER only
# the missing ones), plan mode, agentic_checkpoints (git checkpoints) and agentic_outputs (files the session created or
# changed), the settings notify_default, commands, skills and hooks, and the budgets compact_pct, max_subagents and
# subagent_max_steps. agentic_commands and agentic_hooks validate commands, skills and hooks.
# Folders on my computer (2026-10-20): the session column kind = local (a server folder, as before) | browser (a folder
# the user's browser opened). A browser session's folder is the folder name (for display, never realpathed) and its
# extra_folders stay [] (docs/agentic-browser-folder-contract.md A).
# Phase 4 (2026-12-22): efforts in MODELS (the thinking levels each model takes), session effort checks, the budget
# max_sessions_total, drive roots refused as allowed folders (norm_folder), stable ids and labels on the session's rules (the
# stored shape is unchanged), the retryable mark of the boot cleanup and turn helpers (opens_turn, turn_answered).
# Agent deployment (2026-12-26, agents_contract5 A): session columns agent_id and agent_version (ALTERed in when missing) and a
# third kind = agent (an agent chat: perm_mode 'agent', folder = the name of the folder the user opened or '', created only by
# create_agent_session). init_agentic also creates the agents_store tables.
# Fix round (2026-12-26): the DB stores kind 'browser' plus agent_id, read back as agent (so a rollback to older code never shows
# them as server-folder sessions).
# Phase 6 K and L2 (2026-12-27): agentic_memory (per top-level call, the model's call part and the full result it received; images
# the user attached are u<seq> rows) and the session's attachment folder (<data folder>/agentic_attach/<session>, attached images
# and images view_file showed). Past MEMORY_MAX_BYTES (50 MB) per session the oldest bodies and images go first (trim_memory);
# deleting the session removes both.
# Phase 6 stage-2A fix (2026-12-27, independent review fix2a): memory bytes count text only (image files have their own per-session
# ATTACH_MAX_BYTES, oldest first, so images never push text memory out). Totals come from a covering index (session, dropped,
# bytes), never reading past big bodies. get_memory asks for call_ids in chunks and delete_memory removes the rows and images of
# turns a compaction folded. Rows dropped for the cap keep their image labels (replayed as '(그림: 이름)'). After a save, a session
# deleted meanwhile has its attachments and rows cleaned up (the delete race). A bounced interim text is no answer (turn_answered).

import hashlib
import json
import os
import re
import sqlite3
import uuid
from pathlib import Path

from app import db, kst

# 모델(Gemini 만, 2026-10-19 사용자 결정). 체인은 세션 모델부터 아래로. 2026-10-30 채팅과 같은 3.7 → 3.5 → 3.5-lite(3.8 지연 · 504 로 뺌,
# 옛 세션의 3.8 은 목록에 없어 체인 맨 앞부터 돈다) / Gemini only; the chain runs down from the session model. Since 2026-10-30 the same
# 3.7 → 3.5 → 3.5-lite as chat (3.8 dropped for delays and 504s; an old session's 3.8 is not listed, so its chain starts at the top)
# efforts(2026-12-22, 4차): 그 모델이 실제로 받는 생각 깊이(thinking_level). 세 모델 × low · medium · high 를 실제로 불러 받은 값만
# 적는다(받지 않거나 확인하지 못한 값은 뺀다). auto(기본) = 생각 설정을 넣지 않는다, 늘 된다. 2026-12-22 실측: 4 Hydrogen · 3.5 Flash-Lite
# 는 셋 다 받음, 3.5 Flash 는 그날 9키 모두 503 이라 확인하지 못해 비워 뒀다가 2026-12-26 다시 불러 셋 다 받는 것을 확인해 넣었다
# (화면은 빈 목록이면 고르기를 숨긴다).
# efforts (2026-12-22, phase 4): the thinking levels each model really takes, measured by calling the models with low, medium and
# high (values refused or not confirmed are left out). auto (the default) sends no thinking config and always works. Measured on
# 2026-12-22: 4 Hydrogen and 3.5 Flash-Lite take all three; 3.5 Flash answered 503 on all nine keys that day, stayed empty, and
# was called again on 2026-12-26, taking all three (the screen hides the picker for an empty list).
MODELS = [
    {"id": "gemini-4-hydrogen", "label": "Gemini 4 Hydrogen", "efforts": ["low", "medium", "high"]},
    {"id": "gemini-3.5-flash", "label": "Gemini 3.5 Flash", "efforts": ["low", "medium", "high"]},
    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite", "efforts": ["low", "medium", "high"]},
]
MODEL_IDS = tuple(m["id"] for m in MODELS)
EFFORTS = ("auto", "low", "medium", "high")   # 세션 생각 깊이 값 / the session's effort values
PERM_MODES = ("auto", "ask", "plan")   # plan(2차) = 읽기 · 조사만, 계획을 글로 낸다 / plan (phase 2) reads only and writes a plan
# 세션 종류(2026-10-20): local = 서버 폴더(종전), browser = 내 컴퓨터 폴더(브라우저가 연 폴더, 도구는 브라우저가 실행)
# Session kinds (2026-10-20): local = a server folder (as before), browser = a folder on my computer (the browser runs the tools)
KINDS = ("local", "browser")
# 에이전트 대화(2026-12-26): create_session 이 아니라 create_agent_session 으로만 만든다. 권한 모드는 'agent' 하나(바꿀 수 없다)
# Agent chats (2026-12-26) are made by create_agent_session only, never create_session; their one permission mode is 'agent'
# 저장은 kind 'browser' + agent_id(수정 라운드, 롤백 안전): 이 기능 이전 코드는 모르는 kind 를 local(서버 폴더)로 읽으므로, 옛 코드로
# 돌아가도 에이전트 대화가 서버 폴더 세션으로 보이지 않게 browser 로 적고 읽을 때 agent_id 가 있으면 agent 로 바꾼다(이 저장소 안에서만)
# Stored as kind 'browser' plus agent_id (fix round, rollback safety): code from before this feature reads unknown kinds as local
# (a server folder), so agent chats are written as browser and read back as agent when agent_id is set (inside this store only)
AGENT_KIND = "agent"
AGENT_STORED_KIND = "browser"
AGENT_PERM = "agent"
ALL_KINDS = (*KINDS, AGENT_KIND)
_AGENT_ROWS = "agent_id IS NOT NULL AND agent_id != '' AND kind IN ('browser', 'agent')"   # 에이전트 대화 행 / agent-chat rows
AGENT_NO_PERM = "에이전트 대화의 권한 모드는 바꿀 수 없습니다"
BROWSER_NAME_MAX = 200
_BROWSER_NAME_BAD = re.compile(r'[\\/:*?"<>|\x00-\x1f]')   # 경로 문자 · 제어 문자 / path and control characters

MAX_TITLE = 120
MAX_FOLDERS = 20          # 허용 폴더 · 추가 폴더 수 / allowed and extra folders
MAX_DENY = 100            # 차단 명령 정규식 수 / denied-command patterns
MAX_PATTERN = 300         # 정규식 하나의 길이 / one pattern's length
MAX_TASK_OUTPUT = 400_000 # 작업 출력 저장 상한(글자) / stored task output (chars)
MAX_CONNECTORS = 20       # 세션 하나가 켜는 MCP 도구 수 / MCP tools one session turns on
MAX_CHECKPOINTS = 50      # 세션당 남기는 체크포인트 수 / checkpoints kept per session
RESTART_NOTE = "서버가 다시 시작되어 중단됨"

# 명령 낱말 앞 구분자(적대 검토 H1): 줄 처음 · 공백 · ; & | ( " ' = , 뒤의 명령도 잡는다(cmd /c "del /q x" 처럼 따옴표 뒤).
# 낱말 중간(model /s · --format)은 잡지 않는다 / separators before a command word: also after quotes, never mid-word
_SEP = r"(?:^|[\s;&|(\"'=,])"
DEFAULT_DENY = [
    _SEP + r"rm\s+(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b",          # rm -r · -rf · -fr · --recursive
    _SEP + r"(?:rmdir|rd)\s+(?:[^\n]*\s)?/s\b",                       # rmdir /s · rd /s(스위치 위치와 무관 / anywhere)
    _SEP + r"(?:del|erase)\s+(?:[^\n]*\s)?/[sq]\b",                   # del /s · del x /q · erase
    _SEP + r"format(?:\.com)?\s+[A-Za-z]:",                           # format C: (npm run format 같은 오탐 없이 / no false hit)
    _SEP + r"diskpart\b",
    _SEP + r"mkfs",
    _SEP + r"shutdown\b",
    _SEP + r"reg(?:\.exe)?\s+(?:add|delete)\b",
    _SEP + r"git\s+push\b[^\n]*\s(?:--force(?:-with-lease)?|-f)\b",   # --force · --force-with-lease · -f
    _SEP + r"(?:curl|wget)\b[^\n]*\|\s*(?:sh|bash|zsh)\b",
    _SEP + r"Remove-Item\b[^\n]*-Recurse",
    _SEP + r"(?:powershell|pwsh)(?:\.exe)?\b[^\n]*(?:\b(?:Remove-Item|del|rm|Clear-Content)\b|-Recurse)",
    # 설계 3절(2026-10-19): 삭제는 한 파일이라도 Auto 에서 승인을 묻는다 · 서버 비밀이 든 .env 는 명령으로도 승인 뒤에만
    # Design section 3: any deletion asks even in Auto; the .env holding server secrets needs approval even through a command
    _SEP + r"(?:rm|del|erase|rmdir|rd|remove-item|ri)(?:\.exe)?\s",
    r"(?:^|[\s;&|(\"'=,/\\])\.env(?:\b|$)",
]
# 2차 예산: compact_pct = 컨텍스트 압축 임계(%) · max_subagents = 한 라운드에 동시에 도는 서브에이전트 · subagent_max_steps =
# 서브에이전트 하나의 라운드 상한 / phase-2 budgets: the compaction threshold (%), concurrent subagents per round, rounds per subagent
# 4차(2026-12-22): max_sessions = 사용자(소유자)당 동시 실행 세션, max_sessions_total = 서버 전체
# Phase 4 (2026-12-22): max_sessions = concurrent sessions per user (owner), max_sessions_total = for the whole server
DEFAULT_BUDGETS = {"max_steps": 200, "max_minutes": 120, "max_sessions": 3, "bash_timeout_sec": 120, "max_output_chars": 20000,
                   "compact_pct": 80, "max_subagents": 3, "subagent_max_steps": 60, "max_sessions_total": 12}
BUDGET_RANGES = {"max_steps": (1, 10000), "max_minutes": (1, 1440), "max_sessions": (1, 20),
                 "bash_timeout_sec": (1, 600), "max_output_chars": (1000, 200000),
                 "compact_pct": (30, 95), "max_subagents": (1, 8), "subagent_max_steps": (5, 500),
                 "max_sessions_total": (1, 100)}
ROOT_FOLDER = "드라이브 전체는 허용 폴더로 쓸 수 없습니다. 그 아래 폴더를 고르세요"   # H6(2026-12-22)
EFFORT_UNKNOWN = "생각 깊이는 auto · low · medium · high 중 하나입니다"                    # E(2026-12-22)
EFFORT_UNSUPPORTED = "이 모델은 그 생각 깊이를 받지 않습니다"
SETTING_KEYS = ("allowed_folders", "default_perm", "default_model", "deny_commands", "budgets",
                "notify_default", "commands", "skills", "hooks")

_SESSION_FIELDS = ("title", "folder", "extra_folders", "model", "effort", "perm_mode", "status", "context_pct", "rules", "steps",
                   "connectors", "notify", "seen_seq", "prev_perm", "hooks_trust", "compact_seq")
_JSON_FIELDS = ("extra_folders", "rules", "connectors")
_TASK_FIELDS = ("status", "ended", "output", "exit_code", "label")
# 2차에서 더한 세션 열(이전 DB 에는 없는 것만 ALTER 로 더한다) + kind(2026-10-20, 종전 행은 전부 local)
# Session columns added in phase 2 (ALTERed in when missing) plus kind (2026-10-20; existing rows all become local)
_NEW_COLUMNS = (("connectors", "TEXT NOT NULL DEFAULT '[]'"), ("notify", "INTEGER NOT NULL DEFAULT 0"),
                ("seen_seq", "INTEGER NOT NULL DEFAULT 0"), ("prev_perm", "TEXT NOT NULL DEFAULT ''"),
                ("hooks_trust", "TEXT NOT NULL DEFAULT ''"), ("compact_seq", "INTEGER NOT NULL DEFAULT 0"),
                ("kind", "TEXT NOT NULL DEFAULT 'local'"),
                # 에이전트 대화(2026-12-26, 계약 A): 어느 에이전트의 몇 판인가 / agent chats: which agent and version
                ("agent_id", "TEXT DEFAULT ''"), ("agent_version", "INTEGER DEFAULT 0"))


class SessionGone(KeyError):
    """세션이 없다(지워졌다) / the session does not exist (deleted)"""


def _now() -> str:
    return kst.now_iso()


def _loads(raw, default):
    try:
        v = json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default
    return v if isinstance(v, type(default)) else default


# ────────────────────────────────────────────────────────
# 스키마 · 기동 정리 / schema and boot cleanup
# ────────────────────────────────────────────────────────

def init_agentic() -> None:
    """테이블 생성 + 기동 정리(이전 프로세스의 running · waiting → stopped) / create tables and run the boot cleanup"""
    with db._conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agentic_sessions(
              id TEXT PRIMARY KEY,                       -- 'ag_' + uuid4 hex[:10]
              owner TEXT NOT NULL,                       -- 뷰애즈 신원('' = 슈퍼) / view-as identity
              title TEXT NOT NULL,                       -- 비면 폴더 이름 / folder name when empty
              folder TEXT NOT NULL,                      -- 절대 경로(정규화) / normalized absolute path
              extra_folders TEXT NOT NULL DEFAULT '[]',
              model TEXT NOT NULL,
              effort TEXT NOT NULL DEFAULT 'auto',
              perm_mode TEXT NOT NULL DEFAULT 'auto',    -- auto | ask | plan
              status TEXT NOT NULL DEFAULT 'idle',       -- idle | running | waiting | done | stopped | error
              context_pct INTEGER NOT NULL DEFAULT 0,
              rules TEXT NOT NULL DEFAULT '[]',          -- 이 세션에서 항상 허용 / always-allow rules of this session
              steps INTEGER NOT NULL DEFAULT 0,          -- 누적 도구 호출 수 / cumulative tool calls
              last_seq INTEGER NOT NULL DEFAULT 0,
              created TEXT NOT NULL,
              updated TEXT NOT NULL,
              connectors TEXT NOT NULL DEFAULT '[]',     -- 이 세션이 쓰는 MCP 도구 커넥터 id / MCP tool connector ids this session uses
              notify INTEGER NOT NULL DEFAULT 0,         -- 완료 알림(메일) / completion mail
              seen_seq INTEGER NOT NULL DEFAULT 0,       -- 화면이 마지막으로 본 seq / the last seq the screen saw
              prev_perm TEXT NOT NULL DEFAULT '',        -- 플랜 모드 전 모드 / the mode before plan mode
              hooks_trust TEXT NOT NULL DEFAULT '',      -- 'allow:<hash>' | 'deny:<hash>' | ''
              compact_seq INTEGER NOT NULL DEFAULT 0,    -- 마지막 히스토리 압축 이벤트 seq / seq of the last history compaction
              kind TEXT NOT NULL DEFAULT 'local',        -- local(서버 폴더) | browser(내 컴퓨터 폴더, folder = 이름) | agent(에이전트 대화)
              agent_id TEXT DEFAULT '',                  -- 에이전트 대화의 에이전트 / the agent of an agent chat
              agent_version INTEGER DEFAULT 0            -- 그 대화가 쓰는 판(0 = 써 보기) / the version it uses (0 = preview)
            );
            CREATE INDEX IF NOT EXISTS idx_agentic_sessions_owner ON agentic_sessions(owner, updated);
            CREATE TABLE IF NOT EXISTS agentic_events(
              session TEXT, seq INTEGER, ts TEXT, kind TEXT, payload TEXT,
              PRIMARY KEY(session, seq)
            );
            CREATE TABLE IF NOT EXISTS agentic_tasks(
              id TEXT PRIMARY KEY, session TEXT, kind TEXT, label TEXT, status TEXT,
              started TEXT, ended TEXT, output TEXT, exit_code INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_agentic_tasks_session ON agentic_tasks(session, started);
            CREATE TABLE IF NOT EXISTS agentic_settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS agentic_checkpoints(
              id TEXT PRIMARY KEY,                       -- 'cp_' + hex[:10]
              session TEXT, seq INTEGER, ref TEXT, commit_hash TEXT, tree_hash TEXT, label TEXT, files INTEGER, ts TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_agentic_checkpoints_session ON agentic_checkpoints(session, ts);
            CREATE TABLE IF NOT EXISTS agentic_outputs(
              session TEXT, path TEXT, kind TEXT, bytes INTEGER, ts TEXT,   -- kind created | modified
              PRIMARY KEY(session, path)
            );
            -- Goal checkpoints and the action ledger survive history compaction and retries.
            CREATE TABLE IF NOT EXISTS agentic_goals(
              session TEXT NOT NULL, user_seq INTEGER NOT NULL, state TEXT NOT NULL, snapshot TEXT NOT NULL,
              PRIMARY KEY(session, user_seq)
            );
            CREATE TABLE IF NOT EXISTS agentic_actions(
              session TEXT NOT NULL, root_seq INTEGER NOT NULL, fingerprint TEXT NOT NULL, call_id TEXT NOT NULL,
              outcome TEXT NOT NULL, PRIMARY KEY(session, root_seq, fingerprint)
            );
            -- 대화 전체 기억(6차 K, 2026-12-27): 맨 위 루프의 호출마다 모델이 낸 호출 파트(이름 · 인자 · id · 서명)와 모델이 받은 결과 전체
            -- The whole-conversation memory (phase 6 K): per top-level call, the model's call part (name, args, id, signature)
            -- and the full result the model received
            CREATE TABLE IF NOT EXISTS agentic_memory(
              session TEXT NOT NULL,
              call_id TEXT NOT NULL,                     -- tool_call 이벤트의 call_id / the tool_call event's call_id
              ts TEXT NOT NULL,
              model TEXT NOT NULL DEFAULT '',            -- 그 호출을 낸 모델 / the model that produced the call
              call TEXT NOT NULL DEFAULT '{}',           -- {"name", "args", "id"?, "sig"?(base64)}
              response TEXT NOT NULL DEFAULT '{}',       -- 모델이 받은 함수 응답 dict / the function response the model got
              images TEXT NOT NULL DEFAULT '[]',         -- [{"file", "mime", "label"}](세션 첨부 폴더 안) / files in the attach folder
              bytes INTEGER NOT NULL DEFAULT 0,          -- 글 + 그림 파일 크기 / text plus image file sizes
              dropped INTEGER NOT NULL DEFAULT 0,        -- 1 = 50MB 상한으로 본문을 버림 / 1 = the body was dropped for the cap
              PRIMARY KEY(session, call_id)
            );
            """
        )
        _migrate(conn)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_agentic_sessions_agent ON agentic_sessions(agent_id)")
        # 기억 합계 · 버릴 행 고르기를 덮는 색인(2A 수정 fix2a 7: 큰 본문 열 뒤의 bytes 를 읽으려 넘침 쪽을 건너 읽지 않게)
        # A covering index for memory totals and trim picks (stage-2A fix: no walking big body overflow pages to reach bytes)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_agentic_memory_live ON agentic_memory(session, dropped, bytes)")
        # 1차에 kind 'agent' 로 적은 행은 저장 모양(browser)으로 옮긴다(롤백 안전) / rows written as 'agent' move to the stored shape
        conn.execute("UPDATE agentic_sessions SET kind=? WHERE kind=? AND agent_id IS NOT NULL AND agent_id != ''",
                     (AGENT_STORED_KIND, AGENT_KIND))
        _cleanup_stale(conn)
    # 배포된 에이전트 표(2026-12-26): 이 모듈은 그 모듈을 모르고 지나가도 되게 지연 임포트 / the agents tables, imported lazily
    from app import agents_store
    agents_store.init_agents()
    # 격리 실행 기동 정리(수정 라운드 R13, 프로세스에 한 번, 뒤에서): 내 표식의 남은 방 · 지워진 대화의 작업 폴더
    # The isolated-runner boot cleanup (fix round R13, once per process, in the background): leftover rooms and work folders
    try:
        from app import sandbox
        sandbox.boot()
    except Exception:  # noqa: BLE001 (정리 실패가 기동을 막지 않는다 / never blocks startup)
        pass


def _migrate(conn: sqlite3.Connection) -> None:
    """이전 DB 에 2차 세션 열 · kind 를 더한다(없는 열만, PRAGMA table_info 로 확인) / add the missing phase-2 columns and kind"""
    have = {r[1] for r in conn.execute("PRAGMA table_info(agentic_sessions)").fetchall()}
    for name, decl in _NEW_COLUMNS:
        if name not in have:
            conn.execute(f"ALTER TABLE agentic_sessions ADD COLUMN {name} {decl}")


def _cleanup_stale(conn: sqlite3.Connection) -> int:
    """이전 프로세스가 남긴 running · waiting 세션 → stopped(+ status 이벤트). 대기 중 승인은 거부로, 답을 기다리던 질문은 closed stopped 로
    닫는다(6차 D). 정리는 사용자 활동이 아니므로 세션의 updated 는 건드리지 않는다. 바꾼 세션 수를 돌려준다.
    4차(2026-12-22): 마지막 턴이 답 없이 끊겼으면 그 status 에 retryable: true(화면의 [다시 시도] · POST …/retry 의 근거)."""
    # running/waiting sessions left by a previous process → stopped (+ a status event); pending approvals close as denied and
    # questions still waiting for an answer close as stopped (phase 6 D).
    # Cleanup is not user activity, so the session's `updated` stays. Returns the number of sessions changed.
    # Phase 4 (2026-12-22): when the last turn was cut off without an answer, that status carries retryable: true (the
    # screen's retry button and POST …/retry rely on it).
    now = _now()
    rows = conn.execute("SELECT id FROM agentic_sessions WHERE status IN ('running', 'waiting')").fetchall()
    conn.execute("UPDATE agentic_goals SET state='stopped' WHERE state IN ('running','waiting_user','waiting_approval')")
    conn.execute("UPDATE agentic_actions SET outcome='unknown' WHERE outcome='pending'")
    for r in rows:
        sid = r["id"]
        latest: dict[str, dict] = {}
        for e in conn.execute("SELECT payload FROM agentic_events WHERE session=? AND kind='approval' ORDER BY seq", (sid,)):
            p = _loads(e["payload"], {})
            if p.get("approval_id"):
                latest[p["approval_id"]] = p
        for p in latest.values():
            if p.get("decision") == "pending":
                _append(conn, sid, "approval", {**p, "decision": "deny", "decided_at": now}, touch=False)
        # 6차 D(2B): 답을 기다리던 질문은 closed stopped 로 닫는다(화면에 열린 카드가 남지 않게) / phase 6 D: waiting questions close
        asked: dict[str, dict] = {}
        for e in conn.execute("SELECT payload FROM agentic_events WHERE session=? AND kind='question' ORDER BY seq", (sid,)):
            p = _loads(e["payload"], {})
            if p.get("question_id"):
                asked[p["question_id"]] = p
        for p in asked.values():
            if p.get("answer") is None and not p.get("closed"):
                _append(conn, sid, "question", {**p, "closed": "stopped"}, touch=False)
        evs = [_event(e) for e in conn.execute("SELECT seq, ts, kind, payload FROM agentic_events WHERE session=? ORDER BY seq",
                                               (sid,))]
        status = {"state": "stopped", "note": RESTART_NOTE}
        if unanswered_turn(evs) is not None:
            status["retryable"] = True
        _append(conn, sid, "status", status, touch=False)
        conn.execute("UPDATE agentic_sessions SET status='stopped' WHERE id=?", (sid,))
    conn.execute("UPDATE agentic_tasks SET status='stopped', ended=? WHERE status='running'", (now,))
    return len(rows)


# ────────────────────────────────────────────────────────
# 턴 판정(4차, 2026-12-22) / turn helpers (phase 4)
# ────────────────────────────────────────────────────────

def opens_turn(payload: dict) -> bool:
    """턴을 여는 user 이벤트인가: 스티어링 · 전달되지 않은 글(dropped) · 내장 명령(command 만 있고 expanded 없음)은 아니다
    Does this user event open a turn: steers, dropped messages and builtin commands (command without expanded) do not"""
    p = payload if isinstance(payload, dict) else {}
    return not (p.get("steer") or p.get("dropped") or (p.get("command") and not p.get("expanded")))


def _top(payload: dict) -> bool:
    """맨 위 루프의 이벤트인가(서브에이전트 안쪽은 task_id 가 있다) / a top-level event (a subagent's carry task_id)"""
    return not (payload or {}).get("task_id")


def turn_answered(after: list[dict]) -> bool:
    """턴의 user 이벤트 뒤 이벤트들로 답이 났는가: summary 가 있거나, 마지막 맨 위 답(assistant, 명령 답 아님) 뒤에 맨 위 도구 호출이
    없다(stop 훅 · 알림 도중 끊겨도 답은 났다). 라운드 중간 글(도구와 함께 온 글)은 뒤에 그 라운드의 tool_call 이 온다.
    Did the turn get an answer, judged from the events after its user event: a summary exists, or no top-level tool call
    follows the last top-level answer (not a command reply), so a cut during stop hooks or the mail still counts as answered.
    An interim text that came with tool calls is followed by that round's tool_call events.
    6차 2A 수정(fix2a 3): 턴 끝 검사가 되돌린 중간 글(payload bounced)은 답이 아니다([다시 시도] · 재시작 정리가 그 턴을 답 없음으로 본다)
    Phase 6 stage-2A fix (fix2a 3): an interim text a turn-end check bounced (payload bounced) is no answer (retry and the boot
    cleanup see that turn as unanswered)"""
    last = None
    for i, ev in enumerate(after):
        p = ev.get("payload") or {}
        if ev.get("kind") == "summary" and _top(p):
            return True
        if ev.get("kind") == "assistant" and _top(p) and not p.get("command") and not p.get("bounced"):
            last = i
    if last is None:
        return False
    return not any(ev.get("kind") == "tool_call" and "task_id" not in (ev.get("payload") or {}) for ev in after[last + 1:])


def unanswered_turn(events: list[dict]) -> dict | None:
    """마지막 턴의 user 이벤트(답 없이 끝났을 때만, 아니면 None) / the last turn's user event when it ended without an answer"""
    idx = None
    for i, ev in enumerate(events):
        if ev.get("kind") == "user" and opens_turn(ev.get("payload") or {}):
            idx = i
    if idx is None or turn_answered(events[idx + 1:]):
        return None
    return events[idx]


# ────────────────────────────────────────────────────────
# 설정 / settings
# ────────────────────────────────────────────────────────

def default_folders() -> list[str]:
    """기본 허용 폴더 = <홈>/Desktop · <홈>/Documents 중 있는 것 / the default allowed folders that exist"""
    out = []
    for p in (Path.home() / "Desktop", Path.home() / "Documents"):
        if p.is_dir():
            out.append(os.path.realpath(str(p)))
    return out


def is_fs_root(path: str) -> bool:
    """파일 시스템 루트인가(C:\\ 같은 드라이브 루트, /, UNC 공유 루트 \\\\서버\\공유) / a file-system root (a drive root, /, a UNC
    share root)"""
    s = str(path or "")
    if not s:
        return False
    _drive, rest = os.path.splitdrive(s)
    return not rest.strip("\\/")


def norm_folder(path) -> str:
    """절대 경로이고 있는 폴더만, realpath 로 정규화(심볼릭 링크 · 정션을 푼다). 아니면 ValueError.
    4차(2026-12-22, H6): 파일 시스템 루트(드라이브 · / · UNC 공유 루트)도 ValueError(ROOT_FOLDER). 설정 저장 · 세션 폴더 · 추가 폴더가
    모두 이 함수를 지난다. 이미 저장된 루트 허용 폴더는 건드리지 않는다(다음 저장 때 걸린다).
    Absolute, existing directories only, normalized with realpath (links resolved); ValueError otherwise. Phase 4 (2026-12-22,
    H6): file-system roots (drives, /, UNC share roots) are a ValueError too (ROOT_FOLDER); saving settings, session folders and
    extra folders all pass through here. A root already stored as an allowed folder stays until the next save."""
    s = str(path or "").strip()
    if not s:
        raise ValueError("폴더 경로가 비어 있습니다")
    if "\x00" in s:
        raise ValueError("폴더 경로가 올바르지 않습니다")
    if not os.path.isabs(s):
        raise ValueError(f"절대 경로가 아닙니다: {s}")
    real = os.path.realpath(s)
    if is_fs_root(real) or is_fs_root(s):
        raise ValueError(ROOT_FOLDER)
    if not os.path.isdir(real):
        raise ValueError(f"폴더가 없습니다: {s}")
    return real


def dedupe_folders(paths: list[str]) -> list[str]:
    """같은 폴더(normcase 기준)는 한 번만, 순서 유지 / each folder once (by normcase), order kept"""
    seen, out = set(), []
    for p in paths:
        k = os.path.normcase(p)
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def get_settings() -> dict:
    """설정 = 기본값 + 저장값(키마다). budgets 는 키별로 합친다 / defaults merged with the stored values (budgets per key)"""
    with db._conn() as conn:
        rows = conn.execute("SELECT key, value FROM agentic_settings").fetchall()
    stored = {}
    for r in rows:
        try:
            stored[r["key"]] = json.loads(r["value"])
        except (TypeError, ValueError):
            continue
    out = {"allowed_folders": default_folders(), "default_perm": "auto", "default_model": MODEL_IDS[0],
           "deny_commands": list(DEFAULT_DENY), "budgets": dict(DEFAULT_BUDGETS),
           "notify_default": False, "commands": [], "skills": [], "hooks": []}
    if isinstance(stored.get("allowed_folders"), list):
        out["allowed_folders"] = [str(p) for p in stored["allowed_folders"]]
    if stored.get("default_perm") in PERM_MODES:
        out["default_perm"] = stored["default_perm"]
    if stored.get("default_model") in MODEL_IDS:
        out["default_model"] = stored["default_model"]
    if isinstance(stored.get("deny_commands"), list):
        out["deny_commands"] = [str(p) for p in stored["deny_commands"]]
    if isinstance(stored.get("budgets"), dict):
        for k, v in stored["budgets"].items():
            if k in DEFAULT_BUDGETS and isinstance(v, int) and not isinstance(v, bool):
                out["budgets"][k] = v
    if isinstance(stored.get("notify_default"), bool):
        out["notify_default"] = stored["notify_default"]
    for k in ("commands", "skills", "hooks"):   # 저장 때 검증을 마친 목록(객체만 남긴다) / lists validated on save
        if isinstance(stored.get(k), list):
            out[k] = [x for x in stored[k] if isinstance(x, dict)]
    return out


def _int_in(name: str, v, lo: int, hi: int) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (isinstance(v, float) and not v.is_integer()):
        raise ValueError(f"{name} 은(는) 정수여야 합니다")
    v = int(v)
    if not lo <= v <= hi:
        raise ValueError(f"{name} 은(는) {lo}~{hi} 사이여야 합니다")
    return v


def validate_settings(values: dict, current: dict | None = None) -> dict:
    """저장할 값 검증 · 정규화(주어진 키만). 폴더는 있는 절대 경로만, 정규식은 컴파일되는 것만. commands · skills 는
    agentic_commands, hooks 는 agentic_hooks 가 검증한다(그 ValueError 를 그대로 올린다). 틀리면 ValueError.
    Validate and normalize the given keys only: folders must be existing absolute paths, patterns must compile; commands
    and skills go to agentic_commands, hooks to agentic_hooks (their ValueError passes through)."""
    if not isinstance(values, dict):
        raise ValueError("settings 는 객체여야 합니다")
    unknown = [k for k in values if k not in SETTING_KEYS]
    if unknown:
        raise ValueError(f"알 수 없는 설정입니다: {', '.join(map(str, unknown))}")
    cur = current or get_settings()
    out: dict = {}
    if "allowed_folders" in values:
        raw = values["allowed_folders"]
        if not isinstance(raw, list):
            raise ValueError("allowed_folders 는 목록이어야 합니다")
        if len(raw) > MAX_FOLDERS:
            raise ValueError(f"허용 폴더는 {MAX_FOLDERS}개까지입니다")
        out["allowed_folders"] = dedupe_folders([norm_folder(p) for p in raw])
    if "default_perm" in values:
        if values["default_perm"] not in PERM_MODES:
            raise ValueError("default_perm 은 auto · ask · plan 중 하나입니다")
        out["default_perm"] = values["default_perm"]
    if "default_model" in values:
        if values["default_model"] not in MODEL_IDS:
            raise ValueError(f"default_model 은 {', '.join(MODEL_IDS)} 중 하나입니다")
        out["default_model"] = values["default_model"]
    if "deny_commands" in values:
        raw = values["deny_commands"]
        if not isinstance(raw, list):
            raise ValueError("deny_commands 는 목록이어야 합니다")
        pats = []
        for p in raw:
            p = str(p if p is not None else "").strip()
            if not p:
                continue
            if len(p) > MAX_PATTERN:
                raise ValueError(f"정규식이 너무 깁니다(최대 {MAX_PATTERN}자): {p[:40]}")
            try:
                re.compile(p)
            except re.error as e:
                raise ValueError(f"정규식 오류({p}): {e}") from e
            if p not in pats:
                pats.append(p)
        if len(pats) > MAX_DENY:
            raise ValueError(f"차단 명령은 {MAX_DENY}개까지입니다")
        out["deny_commands"] = pats
    if "budgets" in values:
        raw = values["budgets"]
        if not isinstance(raw, dict):
            raise ValueError("budgets 는 객체여야 합니다")
        bad = [k for k in raw if k not in DEFAULT_BUDGETS]
        if bad:
            raise ValueError(f"알 수 없는 예산 항목입니다: {', '.join(map(str, bad))}")
        merged = dict(cur["budgets"])
        for k, v in raw.items():
            lo, hi = BUDGET_RANGES[k]
            merged[k] = _int_in(k, v, lo, hi)
        out["budgets"] = merged
    if "notify_default" in values:
        if not isinstance(values["notify_default"], bool):
            raise ValueError("notify_default 는 true 또는 false 입니다")
        out["notify_default"] = values["notify_default"]
    if "commands" in values or "skills" in values:
        from app import agentic_commands   # 지연 임포트(그 모듈은 이 모듈을 부르지 않는다) / lazy import, no cycle
        if "commands" in values:
            out["commands"] = agentic_commands.validate_commands(values["commands"])
        if "skills" in values:
            out["skills"] = agentic_commands.validate_skills(values["skills"])
    if "hooks" in values:
        from app import agentic_hooks   # 지연 임포트 / lazy import
        out["hooks"] = agentic_hooks.validate_hooks(values["hooks"])
    return out


def put_settings(values: dict) -> dict:
    """설정 저장(주어진 키만 바꾼다) → 합친 설정. 검증 실패는 ValueError / save the given keys and return the merged settings"""
    clean = validate_settings(values)
    with db._conn() as conn:
        for k, v in clean.items():
            conn.execute("INSERT INTO agentic_settings(key, value) VALUES(?, ?) "
                         "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, json.dumps(v, ensure_ascii=False)))
    return get_settings()


def model_chain(model: str) -> list[str]:
    """세션 모델부터 아래로: 3.8 → [3.8, 3.7, lite], 3.7 → [3.7, lite], lite → [lite]. 모르는 값은 첫 모델부터.
    From the session model downward; an unknown value starts at the first model."""
    i = MODEL_IDS.index(model) if model in MODEL_IDS else 0
    return list(MODEL_IDS[i:])


def efforts_of(model: str) -> list[str]:
    """그 모델이 받는 생각 깊이(auto 제외, MODELS 의 efforts). 모르는 모델은 [] / the levels a model takes (auto aside)"""
    for m in MODELS:
        if m["id"] == model:
            return list(m.get("efforts") or [])
    return []


def effort_ok(model: str, effort: str) -> bool:
    """세션 생각 깊이 검사(4차): auto 는 늘 된다, 그 밖은 그 모델의 efforts 에 있어야 한다 / auto always works, others must be listed"""
    return effort == "auto" or (effort in EFFORTS and effort in efforts_of(model))


# ────────────────────────────────────────────────────────
# 세션 / sessions
# ────────────────────────────────────────────────────────

# ── '항상 허용' 규칙의 id · label(4차, H4) / ids and labels of the always-allow rules (phase 4, H4) ──
_RULE_VIEW_KEYS = ("id", "label")   # 보기용 키(저장하지 않는다) / view-only keys, never stored


def rule_canon(rule: dict) -> dict:
    """저장 모양(보기용 id · label 을 뺀 것) / the stored shape (view-only id and label removed)"""
    return {k: v for k, v in (rule or {}).items() if k not in _RULE_VIEW_KEYS}


def rule_id(rule: dict) -> str:
    """규칙 내용에서 만든 안정된 id('r' + sha1 10자리, 같은 규칙 = 같은 id) / a stable id derived from the rule's content"""
    body = json.dumps(rule_canon(rule), ensure_ascii=False, sort_keys=True, default=str)
    return "r" + hashlib.sha1(body.encode("utf-8")).hexdigest()[:10]


def rule_label(rule: dict) -> str:
    """사람이 읽는 범위: bash = '<prefix> …', mcp_tool = 연결 도구 이름(모르면 id), 그 밖 = 도구 이름
    A readable scope: bash '<prefix> …', mcp_tool the connector's name (its id when unknown), other tools their name"""
    tool = str((rule or {}).get("tool") or "")
    if tool == "bash":
        return f"{str(rule.get('prefix') or '').strip()} …"
    if tool == "mcp_tool":
        cid = str(rule.get("connector") or "").strip()
        try:
            from app import agentic_mcp   # 지연 임포트(DB 를 읽는다) / lazy import, reads the DB
            return str(agentic_mcp.label(cid) or cid)
        except Exception:  # noqa: BLE001 (이름을 못 읽으면 id / the id when the name cannot be read)
            return cid
    return tool


def _rules_view(raw) -> list[dict]:
    """세션 응답의 rules: 저장 모양 + id · label(계약 H4 {"id", "tool", "label"}, prefix · connector 도 그대로)
    The session answer's rules: the stored shape plus id and label (contract H4), prefix and connector kept"""
    out = []
    for r in raw if isinstance(raw, list) else []:
        if isinstance(r, dict):
            c = rule_canon(r)
            out.append({**c, "id": rule_id(c), "label": rule_label(c)})
    return out


def _rules_store(raw) -> list[dict]:
    """저장할 rules: 보기용 키를 빼고 같은 규칙은 한 번만 / the rules to store: view keys removed, duplicates dropped"""
    out: list[dict] = []
    for r in raw if isinstance(raw, list) else []:
        if isinstance(r, dict):
            c = rule_canon(r)
            if c not in out:
                out.append(c)
    return out


def delete_rule(session_id: str, rid: str) -> dict | None:
    """'항상 허용' 규칙 하나를 지운다(id 로) → 세션. 그런 규칙이 없으면 None, 세션이 없으면 SessionGone. 실행 중에도 된다
    (도구 판정이 호출마다 세션을 다시 읽는다). 활동이 아니므로 updated 는 그대로.
    Remove one always-allow rule by id → the session; None without such a rule, SessionGone without the session. Fine while
    running (each tool check re-reads the session); not activity, so `updated` stays."""
    s = get_session(session_id)
    if s is None:
        raise SessionGone(session_id)
    rules = s.get("rules") or []
    keep = [r for r in rules if r.get("id") != rid]
    if len(keep) == len(rules):
        return None
    return update_session(session_id, touch=False, rules=keep)


def _session(row, view_rules: bool = True) -> dict | None:
    """세션 행 → dict. view_rules=False 면 rules 를 저장 모양 그대로 둔다(목록용: 라벨을 만들며 DB 를 읽지 않게, 4차)
    A session row → dict; view_rules=False keeps rules in the stored shape (for lists, so no label lookups hit the DB, phase 4)"""
    if row is None:
        return None
    raw_rules = _loads(row["rules"], [])
    kind = row["kind"] if row["kind"] in ALL_KINDS else "local"
    if kind in (AGENT_STORED_KIND, AGENT_KIND) and str(row["agent_id"] or ""):
        kind = AGENT_KIND   # 저장은 browser + agent_id, 읽을 때 agent(롤백 안전) / stored as browser + agent_id, read as agent
    return {"id": row["id"], "owner": row["owner"], "title": row["title"], "folder": row["folder"],
            "extra_folders": _loads(row["extra_folders"], []), "model": row["model"], "effort": row["effort"],
            "perm_mode": row["perm_mode"], "status": row["status"], "context_pct": int(row["context_pct"] or 0),
            "rules": _rules_view(raw_rules) if view_rules else raw_rules, "steps": int(row["steps"] or 0),
            "last_seq": int(row["last_seq"] or 0),
            "created": row["created"], "updated": row["updated"],
            "connectors": [str(c) for c in _loads(row["connectors"], [])], "notify": bool(row["notify"]),
            "seen_seq": int(row["seen_seq"] or 0), "prev_perm": row["prev_perm"] or "",
            "hooks_trust": row["hooks_trust"] or "", "compact_seq": int(row["compact_seq"] or 0),
            "kind": kind,
            # 에이전트 대화(2026-12-26): 그 밖의 종류는 '' · 0 / agent chats; '' and 0 for the other kinds
            "agent_id": str(row["agent_id"] or ""), "agent_version": int(row["agent_version"] or 0)}


def light(session: dict) -> dict:
    """목록용 가벼운 모양(사이드바 미확인 점용 notify · seen_seq · last_seq, 종류 kind 포함) / the light shape for lists, with the
    fields the sidebar's unseen dot needs and the kind"""
    return {k: session[k] for k in ("id", "title", "folder", "model", "perm_mode", "status", "updated", "created", "steps",
                                    "notify", "seen_seq", "last_seq", "kind")}


def browser_folder_name(raw) -> str:
    """내 컴퓨터 폴더 세션의 폴더 이름 검증(2026-10-20): 비었거나 200자를 넘거나 경로 문자(\\ / : * ? " < > |) · 제어 문자가
    있거나 '.' · '..' 이면 ValueError. 앞뒤 공백까지 그대로 돌려준다(브라우저 핸들의 이름과 같아야 한다).
    Validate a browser session's folder name: empty, over 200 chars, path or control characters, '.' or '..' raise
    ValueError; the name comes back as it is, spaces included (it must equal the browser handle's name)."""
    name = str(raw if raw is not None else "")
    if not name.strip():
        raise ValueError("폴더 이름이 비어 있습니다")
    if len(name) > BROWSER_NAME_MAX:
        raise ValueError(f"폴더 이름이 너무 깁니다(최대 {BROWSER_NAME_MAX}자)")
    if _BROWSER_NAME_BAD.search(name) or name.strip() in (".", ".."):
        raise ValueError(f"폴더 이름에 쓸 수 없는 글자가 있습니다: {name}")
    return name


def create_session(owner: str, folder: str, title: str = "", model: str = "", perm_mode: str = "",
                   notify: bool | None = None, kind: str = "local", effort: str = "") -> dict:
    """세션 생성. local 의 folder 는 호출부가 허용 폴더 검사를 마친 경로(여기서는 realpath 정규화만), browser 의 folder 는 폴더
    이름(browser_folder_name 으로 검증만, realpath 하지 않는다). model · perm_mode 가 비면 설정 기본값, notify 가 None 이면
    설정의 notify_default, 제목이 비면 폴더 이름. 모르는 kind 는 ValueError. effort(4차)가 비면 auto, 모르는 값 · 그 모델이 받지
    않는 값은 ValueError.
    Create a session. A local folder has already been checked against the allowed folders by the caller (only realpath
    here); a browser folder is the folder name (validated, never realpathed). An empty model or perm_mode takes the
    settings default, notify None takes notify_default, an empty title the folder name; an unknown kind is a ValueError.
    effort (phase 4) defaults to auto; an unknown value or one the model does not take is a ValueError."""
    if kind not in KINDS:
        raise ValueError("kind 는 local 또는 browser")
    settings = get_settings()
    model = model or settings["default_model"]
    perm_mode = perm_mode or settings["default_perm"]
    effort = effort or "auto"
    if model not in MODEL_IDS:
        raise ValueError(f"모델은 {', '.join(MODEL_IDS)} 중 하나입니다")
    if perm_mode not in PERM_MODES:
        raise ValueError("권한 모드는 auto · ask · plan 중 하나입니다")
    if effort not in EFFORTS:
        raise ValueError(EFFORT_UNKNOWN)
    if not effort_ok(model, effort):
        raise ValueError(EFFORT_UNSUPPORTED)
    if kind == "browser":
        real = base = browser_folder_name(folder)
    else:
        real = os.path.realpath(str(folder))
        base = os.path.basename(real.rstrip("\\/")) or real
    name = str(title or "").strip()[:MAX_TITLE] or base[:MAX_TITLE]
    sid = "ag_" + uuid.uuid4().hex[:10]
    now = _now()
    on = bool(settings.get("notify_default")) if notify is None else bool(notify)
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_sessions(id, owner, title, folder, extra_folders, model, effort, perm_mode, status,"
                     " context_pct, rules, steps, last_seq, created, updated, notify, kind) "
                     "VALUES(?,?,?,?,'[]',?,?,?,'idle',0,'[]',0,0,?,?,?,?)",
                     (sid, owner or "", name, real, model, effort, perm_mode, now, now, 1 if on else 0, kind))
    return get_session(sid)


def create_agent_session(owner: str, agent_id: str, version: int, title: str, model: str = "", effort: str = "",
                         connectors: list | None = None) -> dict:
    """에이전트 대화 만들기(2026-12-26, 계약 A · D): kind agent(저장은 browser + agent_id), perm_mode 'agent', folder ''(폴더는 나중에 붙인다), 알림 끔. model 이
    비면 설정 기본값, effort 는 그 모델이 받지 않으면 auto. connectors = 이 대화가 쓰는 MCP 커넥터 id(호출부가 권한을 거른 것).
    Create an agent chat (2026-12-26, contract A and D): kind agent, perm_mode 'agent', folder '' (attached later), no mail.
    An empty model takes the settings default; an effort the model does not take becomes auto. connectors = the MCP connector
    ids this chat uses (already filtered by the caller)."""
    settings = get_settings()
    model = model if model in MODEL_IDS else settings["default_model"]
    effort = (effort or "auto").strip().lower()
    if not effort_ok(model, effort):
        effort = "auto"
    name = str(title or "").strip()[:MAX_TITLE] or "에이전트"
    conns = [str(c) for c in (connectors or []) if str(c or "").strip()][:MAX_CONNECTORS]
    sid = "ag_" + uuid.uuid4().hex[:10]
    now = _now()
    if not str(agent_id or ""):
        raise ValueError("agent_id 가 필요합니다")
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_sessions(id, owner, title, folder, extra_folders, model, effort, perm_mode, status,"
                     " context_pct, rules, steps, last_seq, created, updated, notify, kind, connectors, agent_id, agent_version)"
                     " VALUES(?,?,?,'','[]',?,?,?,'idle',0,'[]',0,0,?,?,0,?,?,?,?)",
                     (sid, owner or "", name, model, effort, AGENT_PERM, now, now, AGENT_STORED_KIND,
                      json.dumps(conns, ensure_ascii=False), str(agent_id or ""), int(version or 0)))
    return get_session(sid)


def agent_sessions(agent_id: str, owner: str | None = None) -> list[dict]:
    """한 에이전트의 대화(owner 를 주면 그 사람의 것만), 최근에 바뀐 것부터 / one agent's chats (an owner's only when given)"""
    sql = f"SELECT * FROM agentic_sessions WHERE {_AGENT_ROWS} AND agent_id=?"
    args: list = [str(agent_id or "")]
    if owner is not None:
        sql += " AND owner=?"
        args.append(owner or "")
    sql += " ORDER BY updated DESC, rowid DESC"
    with db._conn() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [_session(r, view_rules=False) for r in rows]


def has_agent_sessions(owner: str) -> bool:
    """이 사람에게 에이전트 대화가 하나라도 있는가 / does this person have an agent chat"""
    with db._conn() as conn:
        row = conn.execute(f"SELECT 1 FROM agentic_sessions WHERE owner=? AND {_AGENT_ROWS} LIMIT 1", (owner or "",)).fetchone()
    return row is not None


def count_agent_sessions(owner: str) -> int:
    """이 사람의 에이전트 대화 수(사람마다의 대화 수 상한, 수정 라운드 R6) / how many agent chats this person has (fix round R6)"""
    with db._conn() as conn:
        row = conn.execute(f"SELECT COUNT(*) AS n FROM agentic_sessions WHERE owner=? AND {_AGENT_ROWS}", (owner or "",)).fetchone()
    return int(row["n"] or 0)


def agent_chat_versions(owner: str) -> list[tuple[str, int]]:
    """이 사람의 에이전트 대화가 쓰는 (에이전트 id, 판) 목록(중복 없이) / the (agent id, version) pairs this person's chats use"""
    with db._conn() as conn:
        rows = conn.execute(f"SELECT DISTINCT agent_id, agent_version FROM agentic_sessions WHERE owner=? AND {_AGENT_ROWS}",
                            (owner or "",)).fetchall()
    return [(str(r["agent_id"]), int(r["agent_version"] or 0)) for r in rows]


def set_perm_mode(session_id: str, mode: str) -> dict:
    """권한 모드 전환(API PATCH · 슬래시 명령 공통). plan 으로 들어가면 prev_perm 에 이전 모드를 두고, plan 에서 나오면 비운다.
    같은 모드면 그대로. 모르는 모드는 ValueError, 세션이 없으면 SessionGone. 에이전트 대화는 바꿀 수 없다(ValueError, 2026-12-26).
    Switch the permission mode (shared by PATCH and the slash commands): entering plan keeps the previous mode in
    prev_perm, leaving plan clears it; the same mode is a no-op. Agent chats cannot switch (ValueError, 2026-12-26)."""
    if mode not in PERM_MODES:
        raise ValueError("권한 모드는 auto · ask · plan 중 하나입니다")
    s = get_session(session_id)
    if s is None:
        raise SessionGone(session_id)
    if s["kind"] == AGENT_KIND:
        raise ValueError(AGENT_NO_PERM)
    if s["perm_mode"] == mode:
        return s
    prev = s["perm_mode"] if mode == "plan" else ""
    return update_session(session_id, perm_mode=mode, prev_perm=prev)


def mark_seen(session_id: str, seq) -> dict | None:
    """화면이 본 seq 를 남긴다(last_seq 상한, 뒤로 가지 않는다). 활동이 아니므로 updated 는 그대로.
    Record the seq the screen has seen (capped at last_seq, never moving back); not activity, so `updated` stays."""
    try:
        n = max(0, int(seq))
    except (TypeError, ValueError):
        n = 0
    with db._conn() as conn:
        conn.execute("UPDATE agentic_sessions SET seen_seq = MAX(seen_seq, MIN(?, last_seq)) WHERE id=?", (n, session_id))
    return get_session(session_id)


def get_session(session_id: str, owner: str | None = None) -> dict | None:
    """세션 1개. owner 를 주면 그 소유자의 것만 / one session; with owner, only that owner's"""
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM agentic_sessions WHERE id=?", (session_id,)).fetchone()
    if row is None or (owner is not None and row["owner"] != owner):
        return None
    return _session(row)


def list_sessions(owner: str) -> list[dict]:
    """소유자의 세션(전체 모양), updated 내림차순. rules 는 저장 모양 그대로(id · label 없음, 목록은 light 만 쓴다, 4차)
    The owner's sessions, newest activity first; rules stay in the stored shape (no id or label; lists only use light, phase 4)"""
    with db._conn() as conn:
        rows = conn.execute("SELECT * FROM agentic_sessions WHERE owner=? ORDER BY updated DESC, rowid DESC",
                            (owner or "",)).fetchall()
    return [_session(r, view_rules=False) for r in rows]


def _set_fields(conn: sqlite3.Connection, session_id: str, fields: dict, touch: bool) -> None:
    sets, vals = [], []
    for k, v in fields.items():
        if k not in _SESSION_FIELDS:
            raise ValueError(f"바꿀 수 없는 세션 필드입니다: {k}")
        if k == "rules":   # 보기용 id · label 은 저장하지 않는다(4차) / view-only id and label are never stored (phase 4)
            v = _rules_store(v)
        sets.append(f"{k}=?")
        vals.append(json.dumps(v, ensure_ascii=False) if k in _JSON_FIELDS else v)
    if touch:
        sets.append("updated=?")
        vals.append(_now())
    if sets:
        conn.execute(f"UPDATE agentic_sessions SET {', '.join(sets)} WHERE id=?", (*vals, session_id))


def update_session(session_id: str, touch: bool = True, **fields) -> dict | None:
    """세션 필드 갱신(목록 · 객체는 JSON 으로). touch=True 면 updated 도 지금으로 / update fields; touch bumps `updated`"""
    with db._conn() as conn:
        _set_fields(conn, session_id, fields, touch)
    return get_session(session_id)


def delete_session(session_id: str) -> bool:
    """세션과 그 이벤트 · 작업 · 체크포인트 · 산출물 · 기억 행과 첨부 폴더를 지운다(git ref 는 호출부가 agentic_git.drop_refs 로)
    Delete a session with its events, tasks, checkpoints, outputs, memory rows and attachment folder (the caller drops the git refs)"""
    with db._conn() as conn:
        n = conn.execute("DELETE FROM agentic_sessions WHERE id=?", (session_id,)).rowcount
        conn.execute("DELETE FROM agentic_events WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_tasks WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_checkpoints WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_outputs WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_goals WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_actions WHERE session=?", (session_id,))
        conn.execute("DELETE FROM agentic_memory WHERE session=?", (session_id,))   # 6차 K / phase 6 K
    drop_attachments(session_id)
    return bool(n)


def save_goal(sid: str, seq: int, state: str, snapshot: dict) -> None:
    """Small, versioned checkpoint separate from compactable conversation memory."""
    with db._conn() as conn:
        conn.execute("INSERT OR REPLACE INTO agentic_goals(session,user_seq,state,snapshot) "
                     "SELECT id,?,?,? FROM agentic_sessions WHERE id=?",
                     (seq, state, json.dumps(snapshot, ensure_ascii=False), sid))


def get_goal(sid: str, seq: int) -> dict:
    with db._conn() as conn:
        row = conn.execute("SELECT state,snapshot FROM agentic_goals WHERE session=? AND user_seq=?", (sid, seq)).fetchone()
    return dict(json.loads(row["snapshot"]), state=row["state"]) if row else {}


def claim_action(sid: str, root: int, key: str, call_id: str, outcome: str = "pending") -> str:
    """Atomic reservation. Only a new reservation returns the empty string."""
    with db._conn() as conn:
        inserted = conn.execute("INSERT OR IGNORE INTO agentic_actions SELECT id,?,?,?,? FROM agentic_sessions WHERE id=?",
                                (root, key, call_id, outcome, sid)).rowcount
        if inserted:
            return ""
        row = conn.execute("SELECT outcome FROM agentic_actions WHERE session=? AND root_seq=? AND fingerprint=?",
                           (sid, root, key)).fetchone()
        return row["outcome"] if row else "unknown"


def settle_action(sid: str, root: int, key: str, outcome: str) -> None:
    with db._conn() as conn:
        conn.execute("UPDATE agentic_actions SET outcome=? WHERE session=? AND root_seq=? AND fingerprint=? "
                     "AND outcome='pending'", (outcome, sid, root, key))


def action_outcomes(sid: str, root: int) -> dict:
    with db._conn() as conn:
        return {r["fingerprint"]: r["outcome"] for r in conn.execute(
            "SELECT fingerprint,outcome FROM agentic_actions WHERE session=? AND root_seq=?", (sid, root))}


# ────────────────────────────────────────────────────────
# 대화 전체 기억 · 첨부(6차 K · L · L2, 2026-12-27) / the whole-conversation memory and attachments (phase 6 K, L, L2)
# ────────────────────────────────────────────────────────
# 기억: 맨 위 루프의 호출마다 모델이 낸 호출 파트와 모델이 받은 결과 전체를 남겨 다음 턴에 원래 모양대로 다시 싣는다(화면용 이벤트는
# 그대로). 첨부: 사용자가 붙인 그림(u<seq>_<n>.<ext>)과 view_file 로 본 그림(v<call_id>_<n>.<ext>)을 세션 첨부 폴더(데이터 폴더 아래)에
# 둔다. 세션마다 합계 MEMORY_MAX_BYTES 를 넘으면 오래된 것부터 본문 · 그림을 버린다(그 결과는 이벤트의 자른 글로, 그림은 글로 재생).
# Memory: per top-level call, the model's call part and the full result it received, replayed in their original shape the next
# turn (screen events unchanged). Attachments: images the user attached (u<seq>_<n>.<ext>) and images view_file showed
# (v<call_id>_<n>.<ext>) in the session's attach folder under the data folder. Past MEMORY_MAX_BYTES per session the oldest bodies
# and images go first (that result replays from the event's cut text, the image as text).
MEMORY_MAX_BYTES = 50 * 1024 * 1024
# 세션 첨부 그림 파일의 합계 상한(2A 수정 fix2a 9: 글 기억 상한과 따로, 넘으면 오래된 파일부터 지운다 → 그 그림은 글로 재생)
# The per-session cap on attachment image files (stage-2A fix: apart from the text memory cap; past it the oldest files go and
# those images replay as text)
ATTACH_MAX_BYTES = 64 * 1024 * 1024
_IN_CHUNK = 500      # IN (...) 한 번에 묻는 id 수 / ids per IN (...) query
ATTACH_ROOT = None   # 테스트 이음새(없으면 <데이터 폴더>/agentic_attach) / a test seam (else <data folder>/agentic_attach)
_SID_RE = re.compile(r"^ag_[0-9a-f]{6,32}$")
_ATTACH_NAME_RE = re.compile(r"^[uv][0-9A-Za-z_]{1,80}\.(?:png|jpg|jpeg|webp|gif)$")


def attach_root() -> Path:
    """세션 첨부 폴더들의 뿌리 = <데이터 폴더>/agentic_attach(db.DB_PATH 를 부를 때 읽는다) / the root, read at call time"""
    return Path(ATTACH_ROOT) if ATTACH_ROOT else Path(db.DB_PATH).resolve().parent / "agentic_attach"


def attach_dir(session_id: str) -> Path | None:
    """세션 하나의 첨부 폴더(세션 id 모양이 아니면 None: 경로를 만들지 않는다) / one session's folder, None for a bad id"""
    sid = str(session_id or "")
    if not _SID_RE.match(sid):
        return None
    return attach_root() / sid


def _attach_path(session_id: str, name: str) -> Path | None:
    d = attach_dir(session_id)
    if d is None or not _ATTACH_NAME_RE.match(str(name or "")):
        return None
    return d / name


def _session_exists(session_id: str) -> bool:
    with db._conn() as conn:
        return conn.execute("SELECT 1 FROM agentic_sessions WHERE id=?", (session_id,)).fetchone() is not None


def save_attachment(session_id: str, name: str, data: bytes) -> str | None:
    """첨부 그림 하나를 쓴다(원자적 교체) → 이름. 이름 모양이 틀리거나 쓰지 못하면 None. 2A 수정: 쓴 뒤 세션이 지워졌으면 폴더를 치우고
    None(삭제 경합), 세션의 그림 합계가 ATTACH_MAX_BYTES 를 넘으면 오래된 파일부터 지운다(방금 쓴 것은 남긴다)
    Write one attachment image → its name; None for a bad name or a failed write. Stage-2A fix: a session deleted meanwhile gets its
    folder removed and None (the delete race); past ATTACH_MAX_BYTES for the session the oldest files go (the new one stays)"""
    p = _attach_path(session_id, name)
    if p is None:
        return None
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".part")
        tmp.write_bytes(bytes(data))
        os.replace(tmp, p)
    except OSError:
        return None
    if not _session_exists(session_id):
        drop_attachments(session_id)
        return None
    _trim_attachments(session_id, keep=p.name)
    return p.name


def _trim_attachments(session_id: str, keep: str = "", cap: int | None = None) -> int:
    """세션 첨부 그림 합계가 cap(기본 ATTACH_MAX_BYTES)을 넘으면 오래된 파일(수정 시각)부터 지운다 → 지운 수(2A 수정 fix2a 9)
    Past cap (default ATTACH_MAX_BYTES) the session's oldest image files (by mtime) go → how many (stage-2A fix)"""
    d = attach_dir(session_id)
    limit = int(ATTACH_MAX_BYTES if cap is None else cap)
    if d is None or not d.is_dir():
        return 0
    files = []
    total = 0
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and _ATTACH_NAME_RE.match(e.name):
                st = e.stat()
                files.append((st.st_mtime, e.name, st.st_size))
                total += st.st_size
    gone = 0
    for _mt, fname, size in sorted(files):
        if total <= limit:
            break
        if fname == keep:
            continue
        try:
            (d / fname).unlink()
        except OSError:
            continue
        total -= size
        gone += 1
    return gone


def read_attachment(session_id: str, name: str) -> bytes | None:
    """첨부 그림 하나 → 바이트(없거나 버렸으면 None) / one attachment's bytes, None when missing or dropped"""
    p = _attach_path(session_id, name)
    if p is None:
        return None
    try:
        return p.read_bytes()
    except OSError:
        return None


def drop_attachments(session_id: str) -> None:
    """세션의 첨부 폴더를 통째로 지운다(세션 삭제) / remove the session's attachment folder (session deletion)"""
    d = attach_dir(session_id)
    if d is not None and d.exists():
        import shutil   # 지연 임포트 / lazy import
        shutil.rmtree(d, ignore_errors=True)


def put_memory(session_id: str, call_id: str, *, model: str = "", call: dict | None = None, response: dict | None = None,
               images: list | None = None) -> None:
    """호출 하나의 기억을 쓴다(같은 call_id 는 바꿔 쓴다) → 세션 합계가 상한을 넘으면 오래된 것부터 버린다(trim_memory).
    2A 수정: bytes = 글(호출 + 결과)만(그림 파일은 ATTACH_MAX_BYTES 로 따로), 쓴 뒤 세션이 지워졌으면 그 세션의 행 · 첨부를 치운다
    Write one call's memory (the same call_id is replaced), then trim the session past the cap. Stage-2A fix: bytes = text only
    (call plus result; image files count apart under ATTACH_MAX_BYTES), and a session deleted meanwhile has its rows and
    attachments cleaned up"""
    if not call_id:
        return
    imgs = [dict(i) for i in (images or []) if isinstance(i, dict) and i.get("file")]
    c = json.dumps(call or {}, ensure_ascii=False, default=str)
    r = json.dumps(response or {}, ensure_ascii=False, default=str)
    size = len(c.encode("utf-8")) + len(r.encode("utf-8"))
    with db._conn() as conn:
        conn.execute("INSERT OR REPLACE INTO agentic_memory(session, call_id, ts, model, call, response, images, bytes, dropped)"
                     " VALUES(?,?,?,?,?,?,?,?,0)",
                     (session_id, call_id, _now(), str(model or ""), c, r, json.dumps(imgs, ensure_ascii=False), size))
        gone = conn.execute("SELECT 1 FROM agentic_sessions WHERE id=?", (session_id,)).fetchone() is None
        if gone:   # 저장하는 사이 세션이 지워졌다(삭제 경합) / the session was deleted meanwhile (the delete race)
            conn.execute("DELETE FROM agentic_memory WHERE session=?", (session_id,))
    if gone:
        drop_attachments(session_id)
        return
    trim_memory(session_id)


def _chunks(ids: list, n: int = _IN_CHUNK):
    for i in range(0, len(ids), n):
        yield ids[i:i + n]


def get_memory(session_id: str, call_ids=None) -> dict:
    """기억 → {call_id: {"model", "call", "response", "images", "dropped"}}. call_ids 를 주면 그것만(2A 수정: 나눠 묻는다)
    The memory → {call_id: {model, call, response, images, dropped}}; only call_ids when given (stage-2A fix: asked in chunks)"""
    base = "SELECT rowid AS rid, call_id, model, call, response, images, dropped FROM agentic_memory WHERE session=?"
    rows: list = []
    with db._conn() as conn:
        if call_ids is None:
            rows = conn.execute(base + " ORDER BY rowid", (session_id,)).fetchall()
        else:
            ids = list(dict.fromkeys(str(x) for x in call_ids if x))
            for part in _chunks(ids):
                rows.extend(conn.execute(base + f" AND call_id IN ({', '.join('?' for _ in part)})", [session_id, *part]).fetchall())
            rows.sort(key=lambda r: r["rid"])   # 쓴 차례대로 / in the order written
    return {r["call_id"]: {"model": r["model"] or "", "call": _loads(r["call"], {}), "response": _loads(r["response"], {}),
                           "images": _loads(r["images"], []), "dropped": bool(r["dropped"])} for r in rows}


def delete_memory(session_id: str, call_ids) -> int:
    """기억 행들과 그 그림 파일을 지운다(압축으로 접힌 턴, 2A 수정 fix2a 7) → 지운 행 수
    Delete memory rows and their image files (turns a compaction folded; stage-2A fix) → rows deleted"""
    ids = list(dict.fromkeys(str(x) for x in (call_ids or []) if x))
    n = 0
    files: list[str] = []
    with db._conn() as conn:
        for part in _chunks(ids):
            marks = ", ".join("?" for _ in part)
            for r in conn.execute(f"SELECT images FROM agentic_memory WHERE session=? AND call_id IN ({marks})", [session_id, *part]):
                files.extend(str((i or {}).get("file") or "") for i in _loads(r["images"], []) if isinstance(i, dict))
            n += conn.execute(f"DELETE FROM agentic_memory WHERE session=? AND call_id IN ({marks})", [session_id, *part]).rowcount
    for name in files:
        p = _attach_path(session_id, name)
        if p is not None:
            try:
                p.unlink()
            except OSError:
                pass
    return n


def memory_bytes(session_id: str) -> int:
    """기억 합계(바이트, 버리지 않은 행의 글, 2A 수정: 그림 파일은 따로) — 덮는 색인으로 센다 / the memory total (text of rows not dropped;
    stage-2A fix: image files apart), counted from the covering index"""
    with db._conn() as conn:
        row = conn.execute("SELECT COALESCE(SUM(bytes), 0) AS n FROM agentic_memory WHERE session=? AND dropped=0",
                           (session_id,)).fetchone()
    return int(row["n"] or 0)


def trim_memory(session_id: str, cap: int | None = None) -> int:
    """세션 합계가 cap(기본 MEMORY_MAX_BYTES)을 넘으면 오래된 행부터 버린다: 본문을 지우고 dropped = 1(재생은 이벤트의 자른 글). 2A 수정:
    그림 이름은 남겨 '(그림: 이름)' 글로 재생한다(파일은 ATTACH_MAX_BYTES 가 따로 맡는다). 버린 수를 돌려준다.
    Past cap (default MEMORY_MAX_BYTES) the oldest rows go first: the body is cleared and dropped = 1 (replayed from the event's cut
    text). Stage-2A fix: image labels stay so they replay as '(그림: 이름)' text (files are ATTACH_MAX_BYTES's business). Returns how
    many were dropped."""
    limit = int(MEMORY_MAX_BYTES if cap is None else cap)
    total = memory_bytes(session_id)
    if total <= limit:
        return 0
    with db._conn() as conn:   # 덮는 색인만 읽는다 / the covering index only
        rows = conn.execute("SELECT call_id, bytes FROM agentic_memory WHERE session=? AND dropped=0 ORDER BY rowid",
                            (session_id,)).fetchall()
    dropped = 0
    with db._conn() as conn:
        for r in rows:
            if total <= limit:
                break
            conn.execute("UPDATE agentic_memory SET response='{}', bytes=0, dropped=1 WHERE session=? AND call_id=?",
                         (session_id, r["call_id"]))
            total -= int(r["bytes"] or 0)
            dropped += 1
    return dropped


# ────────────────────────────────────────────────────────
# 이벤트 / events
# ────────────────────────────────────────────────────────

def _append(conn: sqlite3.Connection, session_id: str, kind: str, payload: dict | None, touch: bool = True) -> dict:
    """같은 트랜잭션에서 last_seq += 1 → 그 번호로 이벤트를 넣는다 / bump last_seq and insert the event in one transaction"""
    ts = _now()
    if touch:
        cur = conn.execute("UPDATE agentic_sessions SET last_seq = last_seq + 1, updated = ? WHERE id = ?", (ts, session_id))
    else:
        cur = conn.execute("UPDATE agentic_sessions SET last_seq = last_seq + 1 WHERE id = ?", (session_id,))
    if cur.rowcount == 0:
        raise SessionGone(session_id)
    seq = int(conn.execute("SELECT last_seq FROM agentic_sessions WHERE id = ?", (session_id,)).fetchone()["last_seq"])
    body = json.dumps(payload or {}, ensure_ascii=False, default=str)
    conn.execute("INSERT INTO agentic_events(session, seq, ts, kind, payload) VALUES(?,?,?,?,?)",
                 (session_id, seq, ts, kind, body))
    return {"seq": seq, "ts": ts, "kind": kind, "payload": json.loads(body)}


def record_event(session_id: str, kind: str, payload: dict | None) -> dict:
    """이벤트를 쓰고 쓴 모양 {seq, ts, kind, payload} 을 돌려준다. 세션이 없으면 SessionGone.
    Write an event and return it as stored; SessionGone when the session no longer exists."""
    with db._conn() as conn:
        return _append(conn, session_id, kind, payload)


def append_event(session_id: str, kind: str, payload: dict | None) -> int:
    """이벤트를 쓰고 seq 를 돌려준다(last_seq 갱신과 한 트랜잭션) / write an event and return its seq"""
    return record_event(session_id, kind, payload)["seq"]


def record_events(session_id: str, items: list[tuple[str, dict]], bump_steps: int = 0, **fields) -> list[dict]:
    """세션 필드 갱신(+ 누적 도구 수 증가) + 이벤트 여러 개를 한 트랜잭션(커밋 한 번)으로. 루프가 이벤트 루프 스레드에서
    쓰므로 커밋 수를 줄인다(Windows 에서 커밋 하나에 10ms 남짓). 세션이 없으면 SessionGone(아무것도 남기지 않는다).
    Session fields (plus a step bump) and several events in one transaction (one commit): the loop writes on the
    event-loop thread, so fewer commits matter (about 10 ms each on Windows). SessionGone leaves nothing behind."""
    with db._conn() as conn:
        if fields:
            _set_fields(conn, session_id, fields, touch=False)   # updated 는 _append 가 만진다 / _append bumps `updated`
        if bump_steps:
            conn.execute("UPDATE agentic_sessions SET steps = steps + ? WHERE id=?", (int(bump_steps), session_id))
        return [_append(conn, session_id, kind, payload) for kind, payload in items]


def _event(row) -> dict:
    return {"seq": int(row["seq"]), "ts": row["ts"], "kind": row["kind"], "payload": _loads(row["payload"], {})}


def list_events(session_id: str, after: int = 0, limit: int = 500, kinds: tuple[str, ...] | None = None) -> list[dict]:
    """seq > after 인 이벤트를 오름차순으로 limit 개까지(kinds 로 종류 거르기) / events after a seq, ascending"""
    sql = "SELECT seq, ts, kind, payload FROM agentic_events WHERE session=? AND seq>?"
    args: list = [session_id, int(after or 0)]
    if kinds:
        sql += f" AND kind IN ({', '.join('?' for _ in kinds)})"
        args.extend(kinds)
    sql += " ORDER BY seq LIMIT ?"
    args.append(max(1, int(limit or 1)))
    with db._conn() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [_event(r) for r in rows]


# ────────────────────────────────────────────────────────
# 백그라운드 작업 / background tasks
# ────────────────────────────────────────────────────────

def _task(row, with_output: bool = True) -> dict | None:
    if row is None:
        return None
    out = {"id": row["id"], "session": row["session"], "kind": row["kind"], "label": row["label"], "status": row["status"],
           "started": row["started"], "ended": row["ended"] or "",
           "exit_code": row["exit_code"] if row["exit_code"] is None else int(row["exit_code"])}
    if with_output:
        out["output"] = row["output"] or ""
    return out


def create_task(session_id: str, kind: str, label: str) -> dict:
    """작업 행 생성(status running) / create a task row in the running state"""
    tid = "tk_" + uuid.uuid4().hex[:10]
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_tasks(id, session, kind, label, status, started, ended, output, exit_code)"
                     " VALUES(?,?,?,?,'running',?,'','',NULL)", (tid, session_id, kind, str(label or "")[:300], _now()))
    return get_task(tid)


def update_task(task_id: str, **fields) -> None:
    """작업 행 갱신(status · ended · output · exit_code · label) / update a task row"""
    sets, vals = [], []
    for k, v in fields.items():
        if k not in _TASK_FIELDS:
            raise ValueError(f"바꿀 수 없는 작업 필드입니다: {k}")
        if k == "output":
            v = str(v or "")[-MAX_TASK_OUTPUT:]
        sets.append(f"{k}=?")
        vals.append(v)
    if not sets:
        return
    with db._conn() as conn:
        conn.execute(f"UPDATE agentic_tasks SET {', '.join(sets)} WHERE id=?", (*vals, task_id))


def get_task(task_id: str, session_id: str | None = None, with_output: bool = True) -> dict | None:
    """작업 1개(session_id 를 주면 그 세션의 것만) / one task, optionally scoped to a session"""
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM agentic_tasks WHERE id=?", (task_id,)).fetchone()
    if row is None or (session_id is not None and row["session"] != session_id):
        return None
    return _task(row, with_output)


def list_tasks(session_id: str, limit: int = 100) -> list[dict]:
    """세션의 작업(출력 제외), 시작 시각 내림차순 / a session's tasks without output, newest first"""
    with db._conn() as conn:
        rows = conn.execute("SELECT * FROM agentic_tasks WHERE session=? ORDER BY started DESC, rowid DESC LIMIT ?",
                            (session_id, int(limit))).fetchall()
    return [_task(r, with_output=False) for r in rows]


# ────────────────────────────────────────────────────────
# 체크포인트 · 산출물(2차) / checkpoints and outputs (phase 2)
# ────────────────────────────────────────────────────────

def _checkpoint(row) -> dict | None:
    if row is None:
        return None
    return {"id": row["id"], "seq": int(row["seq"] or 0), "ref": row["ref"] or "", "commit": row["commit_hash"] or "",
            "tree": row["tree_hash"] or "", "label": row["label"] or "", "files": int(row["files"] or 0), "ts": row["ts"]}


def add_checkpoint(session_id: str, seq: int, ref: str, commit: str, tree: str, label: str, files: int) -> dict:
    """체크포인트 행 추가(id 'cp_' + hex[:10]). seq = 그 턴(또는 /checkpoint 명령)의 user seq, 수동(API) · 되돌리기 전 자동
    저장은 0(/undo 는 seq 있는 행만 본다)
    Add a checkpoint row; seq is the user seq of the turn (or /checkpoint command), 0 for manual (API) and before-restore
    saves (/undo only considers rows with a seq)"""
    cid = "cp_" + uuid.uuid4().hex[:10]
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_checkpoints(id, session, seq, ref, commit_hash, tree_hash, label, files, ts)"
                     " VALUES(?,?,?,?,?,?,?,?,?)", (cid, session_id, int(seq or 0), str(ref or ""), str(commit or ""),
                                                   str(tree or ""), str(label or "")[:200], int(files or 0), _now()))
    return get_checkpoint(cid)


def list_checkpoints(session_id: str) -> list[dict]:
    """세션의 체크포인트, 최근 것부터 / a session's checkpoints, newest first"""
    with db._conn() as conn:
        rows = conn.execute("SELECT * FROM agentic_checkpoints WHERE session=? ORDER BY ts DESC, rowid DESC",
                            (session_id,)).fetchall()
    return [_checkpoint(r) for r in rows]


def get_checkpoint(cid: str, session_id: str | None = None) -> dict | None:
    """체크포인트 1개(session_id 를 주면 그 세션의 것만) / one checkpoint, optionally scoped to a session"""
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM agentic_checkpoints WHERE id=?", (cid,)).fetchone()
    if row is None or (session_id is not None and row["session"] != session_id):
        return None
    return _checkpoint(row)


def trim_checkpoints(session_id: str, keep: int | None = None) -> list[str]:
    """최근 keep 개(기본 MAX_CHECKPOINTS, 부를 때 읽는다)만 남기고 행을 지운다 → 지운 행의 ref(호출부가 agentic_git.drop_ref 로
    지운다). 다른 행이 같은 ref 를 쓰면 그 ref 는 돌려주지 않는다 / keep the newest rows (MAX_CHECKPOINTS read at call time)
    and return the refs of the deleted ones (refs still used are kept)"""
    keep = MAX_CHECKPOINTS if keep is None else keep
    with db._conn() as conn:
        rows = conn.execute("SELECT id, ref FROM agentic_checkpoints WHERE session=? ORDER BY ts DESC, rowid DESC",
                            (session_id,)).fetchall()
        old = rows[max(0, int(keep)):]
        if not old:
            return []
        conn.executemany("DELETE FROM agentic_checkpoints WHERE id=?", [(r["id"],) for r in old])
        still = {r["ref"] for r in rows[:max(0, int(keep))]}
    return [r["ref"] for r in old if r["ref"] and r["ref"] not in still]


def upsert_output(session_id: str, path: str, kind: str, nbytes: int) -> None:
    """세션이 만들거나 고친 파일 기록(경로 = realpath, 내 컴퓨터 폴더 세션은 '<폴더 이름>/<상대 경로>'). 한 번 created 면 나중에
    고쳐도 created 로 둔다.
    Record a file the session created or modified (realpath; '<folder name>/<relative path>' for a browser session);
    once created it stays created after later edits."""
    k = "created" if kind == "created" else "modified"
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_outputs(session, path, kind, bytes, ts) VALUES(?,?,?,?,?) "
                     "ON CONFLICT(session, path) DO UPDATE SET bytes=excluded.bytes, ts=excluded.ts, "
                     "kind=CASE WHEN agentic_outputs.kind='created' THEN 'created' ELSE excluded.kind END",
                     (session_id, str(path), k, int(nbytes or 0), _now()))


def list_outputs(session_id: str) -> list[dict]:
    """세션의 산출물 {path, kind, bytes, ts}, 최근 것부터 / a session's outputs, newest first"""
    with db._conn() as conn:
        rows = conn.execute("SELECT path, kind, bytes, ts FROM agentic_outputs WHERE session=? ORDER BY ts DESC, rowid DESC",
                            (session_id,)).fetchall()
    return [{"path": r["path"], "kind": r["kind"], "bytes": int(r["bytes"] or 0), "ts": r["ts"]} for r in rows]
