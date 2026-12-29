"""배포된 에이전트 저장소(2026-12-26, 계약 agents_contract5 A · B · C): Agentic 에서 만든 에이전트를 배포해 AI Agent 에서 쓴다.

- 에이전트(agents): id 'agt_' + hex 10, owner(만든 사람의 신원 키, '' = 슈퍼) · name · description · status(draft | published |
  unpublished) · current_version(없으면 0) · created · updated.
- 판(agent_versions): 에이전트마다 1, 2, 3 …(n = 0 은 써 보기 판, 써 볼 때마다 덮어쓴다). manifest(B 절) · note · files · bytes ·
  created. token 은 화면에 내지 않는 내부 값이다(판을 덮어쓸 때마다 새로, 묶음 캐시의 열쇠).
- 묶음(bundle): 그 판의 폴더 복사본 <데이터 폴더>/agents/<agent_id>/v<n>/files/…(읽기 전용으로 쓴다). 데이터 폴더 = DB 파일이 있는
  폴더(db.DB_PATH 의 부모, 부를 때 읽는다). 테스트는 isolate_db 가 DB 를 임시 폴더로 돌리므로 묶음도 그 옆에 생긴다(이음새 ROOT 도 있다).
- 임시 묶음(staging): <데이터 폴더>/agents/_staging/<bundle_id>/{files/…, meta.json}. bundle_id 는 'bdl_' + 32 hex(추측할 수 없다),
  만든 사람만 쓴다. 1시간(STAGING_TTL_SEC)이 지나면 치운다(요청 때 + 10분마다 도는 스레드). 사람마다 살아 있는 것은 5개까지(넘으면 가장
  오래된 것을 치운다). meta 는 임시 이름으로 쓰고 바꿔 넣으며(Windows 공유 위반은 짧게 다시 시도) 올리기는 임시 파일 → meta → 바꿔 넣기 순서다.
- 거르는 규칙(C · 수정 라운드 X2): 폴더 .git · node_modules · .venv · __pycache__ 제외, 비밀 폴더(.ssh · .aws · .gnupg · .env · .azure ·
  .kube) · 비밀 파일(.env* · id_rsa* · id_ed25519* · id_ecdsa* · id_dsa* · credentials* · secrets.* · *.pem · *.key · *.pfx · *.p12 · *.jks ·
  *.kdbx · *.keystore · *.ppk · *.p8 · .npmrc · .pypirc · .netrc · _netrc · .git-credentials · .pgpass · .my.cnf · .htpasswd · token.json ·
  service-account*.json · client_secret*.json · *-credentials.json · .docker/config.json, secret_file · secret_path) 제외(사유
  '비밀 파일은 넣지 않습니다'), .ai365/agent.json(연결 파일)은 넣지 않는다, 링크(하드 링크 포함) 제외, 파일 하나 5MB · 전체 30MB · 300개.
  경로는 묶음 밖으로 나갈 수 없다(clean_rel: .. · 절대 경로 · 드라이브 · UNC · 역슬래시 · 예약 이름 · 긴 이름 · 제어 문자 거절).
- 지시문(X1): .ai365/agent.md → AGENTS.md → AI365.md(이름은 대소문자 무시, cp949 도 읽는다). 없으면 warnings 한 줄(배포는 된다).
- manifest 정규화(B): 모르는 키는 버리고, 범위 밖은 ManifestError(API 가 422). strict=False(제안 양식용)는 잘라 맞춘다.
- 넣을 파일 고르기(6차 F, 2026-12-27): 배포 ① 단계. scan_folder = 서버 폴더를 복사하지 않고 훑어 파일마다 {path, bytes, skip, suggested}
  (통째로 거른 폴더는 끝이 '/' 인 한 줄, .ai365 를 먼저, 2,000개까지). 추천 규칙은 suggest_files 한 곳(scan · /suggest · 3단계 agent_test 가
  같이 쓴다): .ai365/ 아래 + 지시문 · 스킬 글에 경로나 이름이 나오는 파일 · 폴더(폴더면 그 아래 전부) + 지난 판의 include + .ai365/agent.md 가
  없으면 대체 지시문(AGENTS.md / AI365.md). 시험 파일(.ai365/test-output/ · .ai365/test-result.json, 6차 G 후속부터 시험 정의
  .ai365/tests.json 도)은 훑기 · 묶기 · 올리기 · 추천 모두 '시험 파일은 넣지 않습니다'(배포한 에이전트가 자기 시험의 기대값을 읽지 않게,
  agent_test 의 시험 묶음과 같은 규칙). 고른 목록(include)으로 묶으면 그 파일만 복사하고, 써 보기 · 배포 뒤 .ai365/agent.json 에 include 를
  적는다.
"""
# Deployed-agent store (2026-12-26, contract agents_contract5 sections A, B and C): agents made in Agentic are deployed and used
# in AI Agent.
# - agents: id 'agt_' + 10 hex, owner (the creator's identity key, '' = super), name, description, status (draft | published |
#   unpublished), current_version (0 when none), created, updated.
# - agent_versions: 1, 2, 3 … per agent (n = 0 is the preview version, overwritten on every preview); manifest (section B),
#   note, files, bytes, created. token is an internal value never shown (new on every write of a version, the bundle-cache key).
# - Bundle: the version's folder copy at <data folder>/agents/<agent_id>/v<n>/files/…, used read-only. The data folder is the
#   folder holding the DB file (the parent of db.DB_PATH, read at call time). Tests move the DB to a temp folder through
#   isolate_db, so bundles land next to it too (the ROOT seam exists as well).
# - Staging: <data folder>/agents/_staging/<bundle_id>/{files/…, meta.json}; bundle_id = 'bdl_' + 32 hex (unguessable), used by
#   its creator only and cleaned after one hour (STAGING_TTL_SEC; on requests and by a thread every 10 minutes). Five live bundles
#   per person at most (the oldest goes). meta is written under a temp name and swapped in (short retries on Windows sharing
#   violations); an upload goes temp file → meta → swap.
# - Filter rules (C, fix round X2): the folders .git, node_modules, .venv and __pycache__, secrets folders (.ssh, .aws, .gnupg,
#   .env, .azure, .kube) and secrets files (.env*, id_rsa*, id_ed25519*, id_ecdsa*, id_dsa*, credentials*, secrets.*, *.pem, *.key,
#   *.pfx, *.p12, *.jks, *.kdbx, *.keystore, *.ppk, *.p8, .npmrc, .pypirc, .netrc, _netrc, .git-credentials, .pgpass, .my.cnf,
#   .htpasswd, token.json, service-account*.json, client_secret*.json, *-credentials.json, .docker/config.json; secret_file and
#   secret_path; reason '비밀 파일은 넣지 않습니다') and links (hard links too) are left out, .ai365/agent.json (the link file) is
#   never bundled; 5 MB per file, 30 MB in all, 300 files. Paths cannot leave the bundle (clean_rel refuses .., absolute paths, drives,
#   UNC, backslashes, reserved names, long names and control characters).
# - Instructions (X1): .ai365/agent.md → AGENTS.md → AI365.md (case-insensitive names, cp949 read too); a missing file adds one
#   warnings line (deploying still works).
# - Manifest normalization (B): unknown keys are dropped and out-of-range values raise ManifestError (422 at the API);
#   strict=False (the suggested form) trims values to fit instead.
# - Choosing the files (phase 6 F, 2026-12-27): step 1 of a deploy. scan_folder walks a server folder without copying and gives
#   {path, bytes, skip, suggested} per file (a folder skipped as a whole is one row ending in '/'; .ai365 first; 2,000 files at
#   most). The suggestion rule lives in suggest_files only (scan, /suggest and the phase-3 agent_test share it): everything under
#   .ai365/, plus files and folders whose path or name appears in the instruction and skill texts (a folder brings everything
#   below it), plus the last version's include, plus the fallback instruction file (AGENTS.md / AI365.md) when .ai365/agent.md is
#   missing. Test files (.ai365/test-output/ and .ai365/test-result.json, and since the phase-6 G follow-up the test definitions
#   .ai365/tests.json) are '시험 파일은 넣지 않습니다' everywhere: scans, bundles, uploads and suggestions (a deployed agent never
#   reads the expectations of its own tests; the same rule as agent_test's test bundle). A bundle made from a chosen list (include)
#   copies just those files, and preview or deploy writes that include into .ai365/agent.json.

from __future__ import annotations

import bisect
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import stat
import threading
import time
import unicodedata
import urllib.parse
import uuid
from pathlib import Path

from app import db, kst

logger = logging.getLogger("ai365.agents")

# ── 상수 / constants ──
STATUSES = ("draft", "published", "unpublished")
FOLDERS = ("none", "optional", "required")
NAME_MAX = 40
DESC_MAX = 200
BUTTONS_MAX = 8
LABEL_MAX = 20
PROMPT_MAX = 1000
NOTE_MAX = 200
CONNECTORS_MAX = 20
FILE_MAX_BYTES = 5 * 1024 * 1024        # 파일 하나 / one file
TOTAL_MAX_BYTES = 30 * 1024 * 1024      # 묶음 전체 / the whole bundle
FILES_MAX = 300                         # 파일 수 / files
SKIPPED_MAX = 100                       # skipped 목록 상한(넘으면 '그 밖 n개' 한 줄) / skipped rows kept (then one '그 밖 n개')
STAGING_TTL_SEC = 3600                  # 임시 묶음 보관 / staging lifetime
STAGING_PER_USER = 5                    # 사람마다 살아 있는 임시 묶음 수(넘으면 가장 오래된 것을 치운다) / live staging bundles per person
STAGING_SWEEP_SEC = 600                 # 요청이 없어도 도는 임시 묶음 정리 간격 / the periodic staging sweep, requests or not
REL_MAX = 200                           # 상대 경로 길이 상한(글자) / relative path length cap (chars)
SEGMENT_MAX_BYTES = 255                 # 경로 조각 하나(UTF-8 바이트) / one segment (UTF-8 bytes)
DEPTH_MAX = 32                          # 경로 깊이 / path depth
INCLUDED_MAX = 300                      # included 목록 상한(= FILES_MAX) / the included list cap
WALK_MAX = 20000                        # 서버 폴더 복사가 훑는 항목 상한(넘으면 일찍 끝낸다) / entries a server-folder copy visits at most
RULE_FILES = ("AGENTS.md", "AI365.md")  # Agentic 의 폴더 규칙 파일(= agentic_runner.RULE_FILES) / Agentic's folder rules files
AGENT_MD = ".ai365/agent.md"            # 에이전트 지시문(수정 라운드 X1) / the agent's instructions (fix round X1)
INSTRUCTION_FILES = (AGENT_MD, *RULE_FILES)   # 찾는 순서(대소문자 무시) / lookup order, case-insensitive
NO_INSTRUCTIONS = "지시문 파일(.ai365/agent.md)이 없습니다"
RULES_CHARS = 20000
AGENT_JSON = ".ai365/agent.json"        # 폴더와 에이전트를 잇는 파일(묶음에는 넣지 않는다, X2) / the link file, never bundled (X2)
# 6차 F: agent.json 에 고른 목록(include, 300개 · 경로 200자)이 들어가 4KB 를 넘는다(화면은 들여쓴 JSON 으로 쓴다) → 읽기 상한을 넉넉히
# Phase 6 F: agent.json now carries the chosen list (include: 300 paths of up to 200 chars; the screen writes indented JSON), so
# 4 KB is no longer enough
AGENT_JSON_MAX = 512 * 1024
INCLUDE_READ_MAX = 3000                 # agent.json 의 include 에서 읽는 항목 상한 / include entries read from agent.json at most
# 6차 F: 넣을 파일 고르기 / phase 6 F: choosing the files
TEST_OUTPUT_DIR = ".ai365/test-output"  # agent_test 가 만든 파일을 두는 곳(묶지 않는다) / where agent_test keeps what it made (never bundled)
TEST_RESULT_FILE = ".ai365/test-result.json"   # 마지막 시험 결과(묶지 않는다) / the last test result (never bundled)
TESTS_FILE = ".ai365/tests.json"                # 시험 정의(6차 G 후속: 묶지 않는다) / the test definitions (G follow-up: never bundled)
TEST_RESULT_MAX = 256 * 1024            # test-result.json 읽기 상한 / read cap of test-result.json
TEST_RESULT_TESTS = 50                  # test_result 에 싣는 시험 수 상한 / tests carried in test_result at most
SCAN_FILES_MAX = 2000                   # 훑기가 목록에 싣는 파일 수(거른 파일 포함, 화면의 훑기 상한과 같다) / files a scan lists (skipped included; the screen's cap)
SUGGEST_PATHS_MAX = 3000                # /suggest 가 받는 경로 수 / paths /suggest accepts
SUGGEST_TEXTS_MAX = 1000                # /suggest 가 받는 글 수 / texts /suggest accepts
HINT_FILE_MAX = 1024 * 1024             # 추천에 쓰는 지시문 · 스킬 파일 크기 상한(화면과 같다) / instruction and skill files read for suggestions (as the screen)
HINT_CHARS = 100_000                    # 그 글 하나에서 쓰는 글자 수(화면과 같다) / characters used per text (as the screen)
HINT_TOTAL_CHARS = 300_000              # 맞춰 보는 글 전체 상한(지시문 → 스킬 경로순) / all texts matched, instructions first, then skills by path
SKIP_DIRS = frozenset({".git", "node_modules", ".venv", "__pycache__"})
# 비밀 파일 거르기(X2, 대소문자 무시): 폴더 이름 · 파일 이름 · 파일 이름 앞머리 · 확장자 · 앞머리와 끝 · 경로 끝. 6차 F 검토 2차(2026-12-27)에서
# 흔한 비밀 파일 이름을 넓혔다(id_ecdsa · id_dsa · .git-credentials · _netrc · token.json · service-account*.json · *-credentials.json ·
# client_secret*.json · secrets.* · *.jks · *.ppk · *.p8 · .pgpass · .my.cnf · .htpasswd · .azure/ · .kube/ · .docker/config.json)
# Secret filters (X2, case-insensitive): folder names, file names, name heads, extensions, head-and-tail pairs and path tails;
# widened to the common secret file names in the phase-6 F review, round 2 (2026-12-27)
SECRET_DIRS = frozenset({".ssh", ".aws", ".gnupg", ".env", ".azure", ".kube"})
SECRET_NAMES = frozenset({".npmrc", ".pypirc", ".netrc", "_netrc", ".git-credentials", ".pgpass", ".my.cnf", ".htpasswd",
                          "token.json"})
SECRET_PREFIXES = (".env", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "credentials", "secrets.")
SECRET_EXTS = (".pem", ".key", ".pfx", ".p12", ".jks", ".kdbx", ".keystore", ".ppk", ".p8")
SECRET_WRAPS = (("service-account", ".json"), ("service_account", ".json"), ("serviceaccount", ".json"),
                ("client_secret", ".json"), ("", "-credentials.json"), ("", "_credentials.json"))   # (앞머리, 끝) / (head, tail)
SECRET_PATHS = (".docker/config.json",)   # 경로 끝(그 폴더의 다른 파일은 그대로) / path tails (other files there stay)
AGENT_ID_RE = re.compile(r"^agt_[0-9a-f]{10}$")
BUNDLE_ID_RE = re.compile(r"^bdl_[0-9a-f]{32}$")
# 사유 문구(화면에 보인다) / reasons shown on screen
REASON_DIR = "제외 폴더"
REASON_SECRET = "비밀 파일은 넣지 않습니다"
REASON_ENV = REASON_SECRET              # 종전 이름(.env*) / the earlier name
REASON_LINKFILE = "연결 파일은 묶지 않습니다"   # .ai365/agent.json 을 올렸을 때 / an uploaded .ai365/agent.json
REASON_LINK = "링크"
REASON_BIG = "5MB 초과"
REASON_TOTAL = "전체 30MB 초과"
REASON_COUNT = "300개 초과"
REASON_UNREADABLE = "읽지 못함"
REASON_NAME = "쓸 수 없는 이름"
# 6차 F: .ai365/test-output/ · .ai365/test-result.json, 6차 G 후속: .ai365/tests.json 도(문구도 '시험 결과는' → '시험 파일은')
# Phase 6 F: test outputs; the phase-6 G follow-up adds .ai365/tests.json (and the wording went from '시험 결과는' to '시험 파일은')
REASON_TEST = "시험 파일은 넣지 않습니다"
REASON_MISSING = "없는 파일"                  # 6차 F: 고른 뒤 사라진 파일 / phase 6 F: a chosen file that is gone
SCAN_CAPPED = "파일이 많아 2,000개까지만 살펴봤습니다"   # 6차 F: 훑기 상한(화면의 문구와 같다) / the scan cap (the screen's wording)
# 재검토 fix3 M9: 시험 결과가 지금 지시문 · 시험 정의와 맞지 않을 때 배포 훑기의 경고 / the deploy scan's warning for a stale test result
TEST_STALE = ("시험 결과가 지금의 지시문 · 시험 정의로 돌린 것인지 확인되지 않습니다(시험 뒤에 바뀌었거나, 돌리지 않은 시험이 있거나, 예전 방식으로 "
              "남긴 결과입니다). agent_test 로 다시 시험하세요")
INCLUDE_SHAPE = "include 는 파일 경로(글) 목록입니다"
INCLUDE_EMPTY = "넣을 파일을 하나 이상 고르세요"
INCLUDE_NONE_LEFT = "고른 파일을 하나도 넣지 못했습니다. 폴더가 바뀌었으면 닫고 다시 살펴보세요"
INCLUDE_DROPPED = "고른 파일 {n}개를 넣지 못했습니다. 거른 파일에서 이유를 보세요"
TOO_MANY_STAGING = "임시 묶음이 너무 많습니다. 잠시 뒤 다시 시도하세요"
REPLACE_TRIES = 10                      # Windows 공유 위반(WinError 5 · 32)에 다시 시도하는 횟수 / retries on Windows sharing violations
REPLACE_WAIT_SEC = 0.05
# 경로 검사 / path checks
_BAD_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"|?*]')
_SURROGATE = re.compile("[\ud800-\udfff]")
_PART_RE = re.compile(r"^\.upload-[0-9a-f]{12}\.part$")   # put_file 의 임시 파일 / put_file's temp files
_RESERVED = frozenset({"con", "prn", "aux", "nul", "conin$", "conout$",
                       *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10)),
                       "com\u00b9", "com\u00b2", "com\u00b3", "lpt\u00b9", "lpt\u00b2", "lpt\u00b3"})

ROOT: str | None = None                 # 테스트 이음새: None = <DB 폴더>/agents / test seam; None = <DB folder>/agents
_LOCKS: dict[str, threading.Lock] = {}  # 묶음 · 에이전트별 잠금 / per bundle or agent locks
_LOCKS_GUARD = threading.Lock()


class ManifestError(ValueError):
    """manifest 형식 · 범위 오류(API 가 422) / a manifest shape or range error (422 at the API)"""


class PathError(ValueError):
    """올릴 파일의 경로가 올바르지 않다(API 가 422) / an upload path is invalid (422 at the API)"""


class StagingFull(RuntimeError):
    """사람마다의 임시 묶음 상한에 닿았고 치울 수 있는 것이 없다(API 가 409) / the per-person staging cap with nothing evictable (409)"""


class BundleLimitError(ValueError):
    """디스크의 묶음이 한도(파일 수 · 크기)를 넘었다(API 가 422) / the bundle on disk is over the limits (422 at the API)"""


class IncludeError(ValueError):
    """묶을 파일 목록(include)을 받을 수 없다: 모양 · 경로 · 거르는 규칙 · 폴더(API 가 422, 6차 F)
    The chosen list (include) cannot be taken: its shape, a path, a filter rule or a folder (422 at the API, phase 6 F)"""


def retry_replace(src, dst) -> None:
    """os.replace 를 Windows 공유 위반(다른 스레드 · 백신이 잠깐 연 파일, WinError 5 · 32)에 짧게 다시 시도한다(수정 라운드 R4)
    os.replace with short retries on Windows sharing violations (a file another thread or antivirus holds briefly; fix round R4)"""
    for i in range(REPLACE_TRIES):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == REPLACE_TRIES - 1:
                raise
            time.sleep(REPLACE_WAIT_SEC)


def _now() -> str:
    return kst.now_iso()


def lock_for(key: str) -> threading.Lock:
    """묶음 · 에이전트 하나의 잠금(동시에 오는 올리기 · 배포가 합계를 어긋나게 하지 않게) / one bundle's or agent's lock"""
    with _LOCKS_GUARD:
        lk = _LOCKS.get(key)
        if lk is None:
            lk = _LOCKS[key] = threading.Lock()
        return lk


# ────────────────────────────────────────────────────────
# 폴더 / folders
# ────────────────────────────────────────────────────────

def data_dir() -> Path:
    """데이터 폴더 = DB 파일이 있는 폴더(db.DB_PATH 를 부를 때 읽는다) / the folder holding the DB file, read at call time"""
    return Path(db.DB_PATH).resolve().parent


def agents_root() -> Path:
    """<데이터 폴더>/agents(ROOT 이음새가 있으면 그것) / <data folder>/agents, or the ROOT seam"""
    return Path(ROOT) if ROOT else data_dir() / "agents"


def staging_root() -> Path:
    return agents_root() / "_staging"


def valid_agent_id(agent_id) -> bool:
    return isinstance(agent_id, str) and bool(AGENT_ID_RE.match(agent_id))


def valid_bundle_id(bundle_id) -> bool:
    return isinstance(bundle_id, str) and bool(BUNDLE_ID_RE.match(bundle_id))


def agent_dir(agent_id: str) -> Path:
    if not valid_agent_id(agent_id):
        raise ValueError("에이전트 id 가 올바르지 않습니다")
    return agents_root() / agent_id


def bundle_dir(agent_id: str, n: int) -> Path:
    """판 n 의 묶음 폴더(있는지는 보지 않는다) / version n's bundle folder (existence not checked)"""
    return agent_dir(agent_id) / f"v{int(n)}" / "files"


# ────────────────────────────────────────────────────────
# 스키마 / schema
# ────────────────────────────────────────────────────────

def init_agents() -> None:
    """표 만들기(추가만) + 오래된 임시 묶음 정리. agentic_store.init_agentic() 이 부른다 / create the tables (additive only) and
    clean old staging bundles; called by agentic_store.init_agentic()"""
    with db._conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agents(
              id TEXT PRIMARY KEY,                       -- 'agt_' + hex 10
              owner TEXT NOT NULL,                       -- 만든 사람의 신원 키('' = 슈퍼) / the creator's identity key
              name TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '',
              status TEXT NOT NULL DEFAULT 'draft',      -- draft | published | unpublished
              current_version INTEGER NOT NULL DEFAULT 0,
              created TEXT NOT NULL,
              updated TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_agents_owner ON agents(owner, updated);
            CREATE TABLE IF NOT EXISTS agent_versions(
              agent_id TEXT NOT NULL,
              n INTEGER NOT NULL,                        -- 1, 2, 3 …(0 = 써 보기 판 / the preview version)
              manifest TEXT NOT NULL,
              note TEXT NOT NULL DEFAULT '',
              files INTEGER NOT NULL DEFAULT 0,
              bytes INTEGER NOT NULL DEFAULT 0,
              created TEXT NOT NULL,
              token TEXT NOT NULL DEFAULT '',            -- 내부 값(묶음 캐시 열쇠) / internal (bundle-cache key)
              PRIMARY KEY(agent_id, n)
            );
            """
        )
    try:
        cleanup_staging()
    except OSError:
        logger.warning("임시 묶음 정리 실패", exc_info=True)
    _start_sweeper()


_SWEEPER: threading.Thread | None = None


def _start_sweeper() -> None:
    """요청이 없어도 STAGING_SWEEP_SEC 마다 임시 묶음을 치우는 스레드(프로세스에 하나, 수정 라운드 R16). 그때의 데이터 폴더를 본다
    One thread per process that cleans staging bundles every STAGING_SWEEP_SEC, requests or not (fix round R16); it looks at the data
    folder of that moment"""
    global _SWEEPER
    with _LOCKS_GUARD:
        if _SWEEPER is not None and _SWEEPER.is_alive():
            return
        _SWEEPER = threading.Thread(target=_sweep_loop, name="ai365-agents-staging", daemon=True)
        _SWEEPER.start()


def _sweep_loop() -> None:
    while True:
        time.sleep(STAGING_SWEEP_SEC)
        try:
            cleanup_staging()
        except Exception:  # noqa: BLE001 (정리 실패가 스레드를 죽이지 않는다 / never kills the thread)
            logger.warning("임시 묶음 주기 정리 실패", exc_info=True)


def _agent(row) -> dict | None:
    if row is None:
        return None
    status = row["status"] if row["status"] in STATUSES else "draft"
    return {"id": row["id"], "owner": row["owner"], "name": row["name"], "description": row["description"] or "",
            "status": status, "current_version": int(row["current_version"] or 0), "created": row["created"],
            "updated": row["updated"]}


def _loads(raw, default):
    try:
        v = json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default
    return v if isinstance(v, type(default)) else default


def _version(row) -> dict | None:
    if row is None:
        return None
    return {"agent_id": row["agent_id"], "n": int(row["n"]), "manifest": _loads(row["manifest"], {}), "note": row["note"] or "",
            "files": int(row["files"] or 0), "bytes": int(row["bytes"] or 0), "created": row["created"],
            "token": row["token"] or ""}


def get_agent(agent_id) -> dict | None:
    if not valid_agent_id(agent_id):
        return None
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM agents WHERE id=?", (agent_id,)).fetchone()
    return _agent(row)


def list_agents() -> list[dict]:
    """모든 에이전트, 최근에 바뀐 것부터(보이는 범위는 API 가 거른다) / every agent, newest first (the API filters visibility)"""
    with db._conn() as conn:
        rows = conn.execute("SELECT * FROM agents ORDER BY updated DESC, rowid DESC").fetchall()
    return [_agent(r) for r in rows]


def get_version(agent_id, n) -> dict | None:
    if not valid_agent_id(agent_id):
        return None
    try:
        n = int(n)
    except (TypeError, ValueError):
        return None
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM agent_versions WHERE agent_id=? AND n=?", (agent_id, n)).fetchone()
    return _version(row)


def list_versions(agent_id) -> list[dict]:
    """판 목록(n = 0 제외), 최신순 / the versions (n = 0 left out), newest first"""
    if not valid_agent_id(agent_id):
        return []
    with db._conn() as conn:
        rows = conn.execute("SELECT * FROM agent_versions WHERE agent_id=? AND n>0 ORDER BY n DESC", (agent_id,)).fetchall()
    return [_version(r) for r in rows]


def create_agent(owner: str, name: str, description: str) -> dict:
    """새 에이전트(status draft, current_version 0) / a new agent (draft, version 0)"""
    aid = "agt_" + uuid.uuid4().hex[:10]
    now = _now()
    with db._conn() as conn:
        conn.execute("INSERT INTO agents(id, owner, name, description, status, current_version, created, updated) "
                     "VALUES(?,?,?,?, 'draft', 0, ?, ?)", (aid, owner or "", name, description or "", now, now))
    return get_agent(aid)


def update_agent(agent_id: str, **fields) -> dict | None:
    """에이전트 필드 갱신(name · description · status · current_version) + updated / update fields and bump updated"""
    allowed = ("name", "description", "status", "current_version")
    sets, vals = [], []
    for k, v in fields.items():
        if k not in allowed:
            raise ValueError(f"바꿀 수 없는 필드입니다: {k}")
        sets.append(f"{k}=?")
        vals.append(v)
    sets.append("updated=?")
    vals.append(_now())
    with db._conn() as conn:
        conn.execute(f"UPDATE agents SET {', '.join(sets)} WHERE id=?", (*vals, agent_id))
    return get_agent(agent_id)


def delete_agent_rows(agent_id: str) -> None:
    """에이전트 · 판 행을 지운다(묶음 폴더 · 대화는 호출부가) / delete the agent and version rows"""
    with db._conn() as conn:
        conn.execute("DELETE FROM agent_versions WHERE agent_id=?", (agent_id,))
        conn.execute("DELETE FROM agents WHERE id=?", (agent_id,))


def remove_agent_files(agent_id: str) -> None:
    """에이전트의 묶음 폴더 전체를 지운다 / remove the agent's whole bundle folder"""
    d = agent_dir(agent_id)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)


# ────────────────────────────────────────────────────────
# 경로 검사 · 거르기 / path checks and filters
# ────────────────────────────────────────────────────────

def clean_rel(raw) -> str:
    """올릴 파일의 상대 경로 검사(공격 입력으로 다룬다) → '/' 로 이은 경로. 틀리면 PathError.
    거절: 빈 값 · 200자 초과 · 역슬래시 · 앞 '/'(절대 경로 · UNC) · 빈 조각('//' · 끝 '/') · '.' · '..' · 제어 문자 · <>:"|?* (드라이브 ·
    NTFS 스트림 포함) · 끝의 점 · 공백(Windows 가 떼어 다른 이름이 같은 파일이 된다) · 예약 이름(CON · NUL · COM1 …, 확장자가 있어도) ·
    조각 하나 255바이트 초과 · 깊이 32 초과.
    Check an upload's relative path (treated as hostile) → the '/'-joined path; PathError otherwise. Refused: empty, over 200
    chars, backslashes, a leading '/' (absolute or UNC), empty segments, '.' and '..', control characters, <>:"|?* (drives and
    NTFS streams included), trailing dots or spaces (Windows strips them, aliasing another name), reserved names (CON, NUL,
    COM1 …, with an extension too), a segment over 255 bytes, more than 32 levels."""
    if not isinstance(raw, str):
        raise PathError("경로가 올바르지 않습니다")
    s = raw
    if not s.strip():
        raise PathError("경로가 비어 있습니다")
    if len(s) > REL_MAX:
        raise PathError(f"경로가 너무 깁니다(최대 {REL_MAX}자)")
    if "\\" in s:
        raise PathError("경로에 역슬래시(\\)를 쓸 수 없습니다. '/' 로 나눕니다")
    if s.startswith("/"):
        raise PathError("절대 경로는 쓸 수 없습니다")
    parts = s.split("/")
    if len(parts) > DEPTH_MAX:
        raise PathError(f"폴더가 너무 깊습니다(최대 {DEPTH_MAX}단계)")
    for p in parts:
        if p in ("", ".", ".."):
            raise PathError("경로에 빈 조각 · '.' · '..' 을 쓸 수 없습니다")
        if _BAD_CHARS.search(p):
            raise PathError(f"경로에 쓸 수 없는 글자가 있습니다: {p[:40]}")
        if _SURROGATE.search(p):   # 인코딩할 수 없는 이름(리눅스의 깨진 바이트 이름 등, 수정 라운드 R14) / unencodable names
            raise PathError("이름의 글자를 읽을 수 없습니다")
        if p != p.rstrip(" ."):
            raise PathError(f"이름 끝에 점이나 공백을 쓸 수 없습니다: {p[:40]}")
        if p.split(".", 1)[0].strip().lower() in _RESERVED:
            raise PathError(f"예약된 이름은 쓸 수 없습니다: {p[:40]}")
        if len(p.encode("utf-8")) > SEGMENT_MAX_BYTES:
            raise PathError("이름이 너무 깁니다")
    return "/".join(parts)


def secret_dir(name: str) -> bool:
    """비밀 폴더(.ssh · .aws · .gnupg · .env · .azure · .kube 라는 폴더)인가(대소문자 무시) / a secrets folder (case-insensitive)"""
    return str(name or "").casefold() in SECRET_DIRS


def secret_file(name: str) -> bool:
    """비밀 파일인가(대소문자 무시, X2 · 6차 F 검토 2차): .env* · id_rsa* · id_ed25519* · id_ecdsa* · id_dsa* · credentials* · secrets.* ·
    *.pem · *.key · *.pfx · *.p12 · *.jks · *.kdbx · *.keystore · *.ppk · *.p8 · .npmrc · .pypirc · .netrc · _netrc · .git-credentials ·
    .pgpass · .my.cnf · .htpasswd · token.json · service-account*.json · service_account*.json · client_secret*.json ·
    *-credentials.json · *_credentials.json. tokenizer.json · tokens.json · secrets_guide.md 같은 이름은 아니다
    A secrets file (case-insensitive, X2 and the phase-6 F review round 2); names such as tokenizer.json, tokens.json or
    secrets_guide.md are not"""
    n = str(name or "").casefold()
    return (n in SECRET_NAMES or n.startswith(SECRET_PREFIXES) or n.endswith(SECRET_EXTS)
            or any(n.startswith(head) and n.endswith(tail) for head, tail in SECRET_WRAPS))


def secret_path(rel: str) -> bool:
    """경로 끝이 비밀 파일인가(.docker/config.json, 대소문자 무시): 그 폴더의 다른 파일은 그대로 둔다 / does the path end in a secrets file
    (.docker/config.json, case-insensitive); other files in that folder stay"""
    low = str(rel or "").casefold()
    return any(low == p or low.endswith("/" + p) for p in SECRET_PATHS)


def is_test_output(rel: str) -> bool:
    """시험 파일인가(6차 F, 대소문자 무시): .ai365/test-output 폴더와 그 아래 · .ai365/test-result.json · .ai365/tests.json(6차 G 후속)
    Is this a test file (phase 6 F, case-insensitive): the .ai365/test-output folder and anything below it,
    .ai365/test-result.json, or .ai365/tests.json (phase 6 G follow-up)"""
    low = str(rel or "").lower().rstrip("/")
    return low in (TEST_RESULT_FILE, TESTS_FILE) or low == TEST_OUTPUT_DIR or low.startswith(TEST_OUTPUT_DIR + "/")


def skip_reason(rel: str) -> str | None:
    """거르는 규칙(C · X2): 시험 산출물 → 시험 결과(6차 F), 제외 폴더 조각 → 제외 폴더, 비밀 폴더 조각 · 비밀 파일 → 비밀 파일,
    .ai365/agent.json → 연결 파일, 아니면 None(크기 · 개수는 따로) / the test-output (phase 6 F), folder, secrets and link-file rules
    (sizes and counts are separate)"""
    if is_test_output(rel):
        return REASON_TEST
    parts = rel.split("/")
    for p in parts[:-1]:
        if p.casefold() in SKIP_DIRS:
            return REASON_DIR
        if secret_dir(p):
            return REASON_SECRET
    if secret_file(parts[-1]) or secret_path(rel):
        return REASON_SECRET
    if rel.lower() == AGENT_JSON:
        return REASON_LINKFILE
    return None


def _key(rel: str) -> str:
    """같은 파일인지 가르는 열쇠(대소문자 무시: Windows · macOS 는 같은 파일이다). casefold 가 아니라 lower(NTFS 처럼 'ß' 를 'ss'
    로 펴지 않는다) / the same-file key (case-insensitive); lower, not casefold, so 'ß' is not folded to 'ss' (as on NTFS)"""
    return rel.lower()


def _add_skip(skipped: list, path: str, reason: str, extra: dict) -> None:
    if len(skipped) < SKIPPED_MAX:
        skipped.append({"path": path, "reason": reason})
    else:
        extra["more"] = extra.get("more", 0) + 1


def _finish_skipped(skipped: list, extra: dict) -> list:
    out = list(skipped)
    if extra.get("more"):
        out.append({"path": "…", "reason": f"그 밖 {extra['more']}개"})
    return out


# ────────────────────────────────────────────────────────
# 임시 묶음 / staging bundles
# ────────────────────────────────────────────────────────

def _staging_path(bundle_id: str) -> Path:
    if not valid_bundle_id(bundle_id):
        raise ValueError("묶음 id 가 올바르지 않습니다")
    return staging_root() / bundle_id


def _write_meta(bundle_id: str, meta: dict) -> None:
    """meta.json 을 임시 이름으로 쓴 뒤 바꿔 넣는다(Windows 공유 위반은 짧게 다시 시도, 실패하면 임시 파일을 지우고 OSError)
    Write meta.json through a temp name and swap it in (short retries on Windows sharing violations; on failure the temp goes)"""
    p = _staging_path(bundle_id) / "meta.json"
    tmp = p.with_name(f"meta.json.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        retry_replace(tmp, p)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _read_meta(bundle_id: str) -> dict | None:
    try:
        p = _staging_path(bundle_id) / "meta.json"
    except ValueError:
        return None
    for i in range(REPLACE_TRIES):
        try:
            meta = json.loads(p.read_text(encoding="utf-8"))
            break
        except PermissionError:   # 바꿔 넣는 순간의 공유 위반(Windows) / a sharing violation at the swap (Windows)
            if i == REPLACE_TRIES - 1:
                return None
            time.sleep(REPLACE_WAIT_SEC)
        except (OSError, ValueError):
            return None
    return meta if isinstance(meta, dict) else None


def get_staging(bundle_id, owner: str) -> dict | None:
    """임시 묶음 meta(만든 사람의 것이고 1시간 안일 때만), 아니면 None / the staging meta, owner and age checked"""
    if not valid_bundle_id(bundle_id):
        return None
    meta = _read_meta(bundle_id)
    if meta is None or str(meta.get("owner", "")) != str(owner or ""):
        return None
    if time.time() - float(meta.get("created_epoch") or 0) > STAGING_TTL_SEC:
        return None
    return meta


def get_staging_locked(bundle_id, owner: str) -> dict | None:
    """get_staging 을 그 묶음의 잠금 안에서(올리기 · 배포의 사전 확인, 수정 라운드 R4: 바꿔 넣는 중인 meta 를 읽지 않게)
    get_staging under the bundle's lock (the pre-check of uploads and deploys, fix round R4: never reads a meta mid-swap)"""
    if not valid_bundle_id(bundle_id):
        return None
    with lock_for("bdl:" + bundle_id):
        return get_staging(bundle_id, owner)


def staging_files_dir(bundle_id: str) -> Path:
    return _staging_path(bundle_id) / "files"


def cleanup_staging(now: float | None = None) -> int:
    """1시간이 지난 임시 묶음을 지운다 → 지운 수 / remove staging bundles older than an hour → how many"""
    root = staging_root()
    if not root.is_dir():
        return 0
    t = time.time() if now is None else now
    n = 0
    for d in root.iterdir():
        if not d.is_dir():
            continue
        meta = _read_meta(d.name) if valid_bundle_id(d.name) else None
        born = float((meta or {}).get("created_epoch") or 0)
        if not born:
            try:
                born = d.stat().st_mtime
            except OSError:
                continue
        if t - born > STAGING_TTL_SEC:
            lk = lock_for("bdl:" + d.name)   # 배포 · 올리기가 쥐고 있으면 다음에 / skipped while a deploy or upload holds it
            if not lk.acquire(blocking=False):
                continue
            try:
                shutil.rmtree(d, ignore_errors=True)
            finally:
                lk.release()
            n += 1
    return n


def remove_staging(bundle_id: str) -> None:
    try:
        d = _staging_path(bundle_id)
    except ValueError:
        return
    shutil.rmtree(d, ignore_errors=True)


def _live_staging(owner: str) -> list[tuple[float, str]]:
    """이 사람의 살아 있는(1시간 안) 임시 묶음 [(만든 때, id)], 오래된 것부터 / this person's live staging bundles, oldest first"""
    root = staging_root()
    if not root.is_dir():
        return []
    now = time.time()
    out = []
    for d in root.iterdir():
        if not d.is_dir() or not valid_bundle_id(d.name):
            continue
        meta = _read_meta(d.name)
        if meta is None or str(meta.get("owner", "")) != str(owner or ""):
            continue
        born = float(meta.get("created_epoch") or 0)
        if now - born <= STAGING_TTL_SEC:
            out.append((born, d.name))
    out.sort()
    return out


def _make_room(owner: str) -> None:
    """사람마다 STAGING_PER_USER 개까지: 넘으면 가장 오래된 것부터 치운다(올리기 · 배포가 쥔 묶음은 건너뛴다). 치울 수 있는 것이 없으면
    StagingFull(수정 라운드 R16) / at most STAGING_PER_USER per person: the oldest go first (bundles held by an upload or a deploy are
    skipped); StagingFull when none can go (fix round R16)"""
    live = _live_staging(owner)
    extra = len(live) - (STAGING_PER_USER - 1)
    for _born, bid in live:
        if extra <= 0:
            return
        lk = lock_for("bdl:" + bid)
        if not lk.acquire(blocking=False):
            continue
        try:
            remove_staging(bid)
        finally:
            lk.release()
        extra -= 1
    if extra > 0:
        raise StagingFull(TOO_MANY_STAGING)


def new_staging(owner: str, session_id: str, kind: str, folder_name: str, linked: str = "") -> dict:
    """빈 임시 묶음(meta 만) → meta. 사람마다 살아 있는 것은 STAGING_PER_USER 개까지(_make_room). linked = 서버가 아는 연결(local 세션 폴더의
    .ai365/agent.json 이 가리키는 내 에이전트 id, X2) / an empty staging bundle (meta only), at most STAGING_PER_USER live per person;
    linked = the link the server knows (my agent id named by the local session folder's .ai365/agent.json, X2)"""
    _make_room(owner)
    bid = "bdl_" + secrets.token_hex(16)
    d = _staging_path(bid)
    (d / "files").mkdir(parents=True, exist_ok=False)
    meta = {"id": bid, "owner": owner or "", "session_id": session_id, "kind": kind, "folder_name": folder_name,
            "created_epoch": time.time(), "files": {}, "bytes": 0, "skipped": [],
            "linked": linked if valid_agent_id(linked) else ""}
    _write_meta(bid, meta)
    return meta


def included(meta: dict) -> list[dict]:
    """묶음에 든 파일 [{path, bytes}], 경로순 · INCLUDED_MAX 개까지(X2) / the bundled files, by path, INCLUDED_MAX at most (X2)"""
    files = meta.get("files") if isinstance(meta.get("files"), dict) else {}
    rows = [{"path": str(v.get("path") or ""), "bytes": int(v.get("bytes") or 0)} for v in files.values() if isinstance(v, dict)]
    rows = [r for r in rows if r["path"]]
    rows.sort(key=lambda r: r["path"])
    return rows[:INCLUDED_MAX]


def staging_summary(meta: dict) -> dict:
    """{files, bytes, skipped, included} / counts, skipped rows and the included files (X2)"""
    files = meta.get("files") if isinstance(meta.get("files"), dict) else {}
    return {"files": len(files), "bytes": int(meta.get("bytes") or 0), "skipped": list(meta.get("skipped") or []),
            "included": included(meta)}


def _inside(path: str, root: str) -> bool:
    from app import agentic_exec   # 지연 임포트 / lazy import
    return agentic_exec.inside(path, [root])


def _shown_rel(rel: str) -> str:
    """skipped 줄에 싣는 경로: 인코딩할 수 없는 글자는 '?' 로(응답 JSON 이 깨지지 않게) / the skipped-row path with unencodable chars as '?'"""
    return _SURROGATE.sub("?", rel)


def _read_regular(full: str) -> bytes | None:
    """일반 파일만 연다(FIFO · 장치 · 소켓은 None: 여는 순간 멈추지 않게 O_NONBLOCK, 연 뒤 fstat 로 다시 본다, 수정 라운드 R14). 링크는 따라가지
    않는다(O_NOFOLLOW 가 있는 곳). FILE_MAX_BYTES + 1 바이트까지 / regular files only (FIFOs, devices and sockets give None: O_NONBLOCK so the
    open never hangs, fstat after opening; fix round R14); links are not followed where O_NOFOLLOW exists"""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(full, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        chunks, left = [], FILE_MAX_BYTES + 1
        while left > 0:
            b = os.read(fd, min(left, 1 << 20))
            if not b:
                break
            chunks.append(b)
            left -= len(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


_OMIT = "\x00omit"   # 목록에도 싣지 않는 파일(연결 파일) / a file not even listed (the link file)


def _lsize(full: str) -> int:
    """일반 파일이면 크기(링크는 따라가지 않는다), 아니면 0 / the size of a regular file (links not followed), else 0"""
    try:
        st = os.lstat(full)
    except OSError:
        return 0
    return st.st_size if stat.S_ISREG(st.st_mode) else 0


def _hardlinked(full: str) -> bool:
    """하드 링크가 걸린 일반 파일인가(링크 수 2 이상): 폴더 밖 파일(서버의 .env · DB 등)과 같은 내용일 수 있어 링크로 다룬다(6차 F 검토)
    Is this a regular file with more than one hard link: it may be the same file as something outside the folder (the server's
    .env or DB), so it is treated as a link (phase 6 F review)"""
    try:
        st = os.lstat(full)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_nlink > 1


def _real_nc(path: str) -> str | None:
    """realpath + normcase(못 하면 None) / realpath plus normcase (None when it fails)"""
    try:
        return os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return None


def _under(real_nc: str | None, root: str) -> bool:
    """정규화한 실제 경로가 root(실제 경로) 이거나 그 아래인가: agentic_exec.inside 와 같은 비교를 realpath 한 번으로(훑기에서 Windows 의
    realpath 가 비싸다) / is the normalized real path root (a real path) or below it: agentic_exec.inside's comparison with a single
    realpath (realpath is expensive on Windows during walks)"""
    if real_nc is None:
        return False
    r = os.path.normcase(root)
    base = r.rstrip("\\/")
    return real_nc == r or real_nc == base or real_nc.startswith(base + os.sep)


def _dir_reason(name: str, rel: str, full: str, root: str, data_real: str) -> str | None:
    """폴더 하나를 거르는 이유(없으면 None): 제외 폴더 → 비밀 폴더 → 시험 산출물(6차 F) → 서버 데이터 폴더 → 링크 · 정션 · 폴더 밖.
    copy_folder · walk_folder · plan_include 가 같이 쓴다(규칙은 한 곳에). root 는 realpath 를 지난 경로 / why a folder is skipped (None
    when kept): excluded, secrets, test outputs (phase 6 F), the server data folder, then links, junctions and anything outside;
    shared by copy_folder, walk_folder and plan_include. root is already a real path"""
    if name.casefold() in SKIP_DIRS:
        return REASON_DIR
    if secret_dir(name):
        return REASON_SECRET
    if is_test_output(rel):
        return REASON_TEST
    real = _real_nc(full)
    if real == data_real:   # 저장소 뿌리를 묶어도 서버 data 는 빠진다 / never the server data
        return REASON_DIR
    junction = getattr(os.path, "isjunction", None)
    if os.path.islink(full) or (junction is not None and junction(full)) or not _under(real, root):
        return REASON_LINK
    return None


def _file_check(name: str, rel: str, full: str, root: str, protected) -> tuple[str | None, str, int]:
    """파일 하나 → (거른 이유 | None | _OMIT, 목록에 싣는 경로, 크기). 순서: 연결 파일(싣지 않음) → 시험 산출물(6차 F) → 비밀 파일 →
    쓸 수 없는 이름 → 링크 · 폴더 밖 · 서버 비밀 파일 → 읽지 못함 · 일반 파일 아님 → 5MB 초과. 전체 크기 · 개수는 부르는 쪽이 센다
    One file → (skip reason | None | _OMIT, the listed path, size). Order: the link file (not listed), test outputs (phase 6 F),
    secrets, unusable names, links, outside or the server's secrets file, unreadable or non-regular, over 5 MB. Totals and counts
    are the caller's"""
    if rel.lower() == AGENT_JSON:   # 연결 파일은 묶지 않는다(X2) / the link file is never bundled (X2)
        return _OMIT, rel, 0
    if is_test_output(rel):
        return REASON_TEST, _shown_rel(rel), _lsize(full)
    if secret_file(name) or secret_path(rel):
        return REASON_SECRET, _shown_rel(rel), _lsize(full)
    try:
        rel = clean_rel(rel)
    except PathError:
        return REASON_NAME, _shown_rel(rel), _lsize(full)
    real = _real_nc(full)
    if os.path.islink(full) or not _under(real, root) or real in protected:
        return REASON_LINK, rel, 0
    try:
        st = os.lstat(full)
    except OSError:
        return REASON_UNREADABLE, rel, 0
    if not stat.S_ISREG(st.st_mode):   # FIFO · 장치 · 소켓은 열지 않는다(R14) / never opened
        return REASON_UNREADABLE, rel, 0
    if st.st_nlink > 1:   # 하드 링크: 폴더 밖 파일과 같은 내용일 수 있다(6차 F) / a hard link may be a file outside the folder (phase 6 F)
        return REASON_LINK, rel, 0
    if st.st_size > FILE_MAX_BYTES:
        return REASON_BIG, rel, st.st_size
    return None, rel, st.st_size


def copy_folder(bundle_id: str, src: str) -> dict:
    """서버 폴더(local 세션)를 임시 묶음으로 복사(거르는 규칙 적용, 링크 · 정션 · 폴더 밖 · 일반 파일이 아닌 것은 건너뜀) → 갱신한 meta.
    파일 수 · 전체 크기 한도에 닿거나 WALK_MAX 항목을 훑으면 일찍 끝낸다(남은 것은 한 줄, 사유는 '전체 30MB 초과' 또는 '300개 초과').
    .ai365/agent.json 은 넣지도 알리지도 않는다(X2). 인코딩할 수 없는 이름은 '쓸 수 없는 이름'(R14).
    Copy a server folder (local session) into the staging bundle with the filter rules (links, junctions, anything outside and
    non-regular files are skipped) → the updated meta. The walk ends early at the file or size cap or after WALK_MAX entries
    (the rest is one row with the total-size or count reason). .ai365/agent.json is neither copied nor listed (X2); unencodable
    names are REASON_NAME (R14). Test outputs are REASON_TEST (phase 6 F). The checks are _dir_reason and _file_check, shared with
    walk_folder."""
    root = os.path.realpath(src)
    dst_root = staging_files_dir(bundle_id)
    meta = _read_meta(bundle_id) or {}
    files: dict = {}
    total = 0
    skipped: list = []
    extra: dict = {}
    from app import agentic_exec   # 지연 임포트 / lazy import
    protected = agentic_exec.PROTECTED_FILES
    data_real = os.path.normcase(os.path.realpath(str(data_dir())))   # 서버 자신의 데이터 폴더(DB · 묶음) / the server's own data
    seen = 0
    stopped = False
    for cur, dirs, names in os.walk(root, followlinks=False):
        if stopped:
            break
        rel_dir = os.path.relpath(cur, root)
        rel_dir = "" if rel_dir == "." else rel_dir.replace("\\", "/")
        keep = []
        for d in sorted(dirs):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            why = _dir_reason(d, rel, os.path.join(cur, d), root, data_real)
            if why:
                _add_skip(skipped, _shown_rel(rel), why, extra)
                continue
            keep.append(d)
        dirs[:] = keep
        for name in sorted(names):
            seen += 1
            full = os.path.join(cur, name)
            rel = f"{rel_dir}/{name}" if rel_dir else name
            if len(files) >= FILES_MAX or total >= TOTAL_MAX_BYTES or seen > WALK_MAX:
                # 한도에 닿았다: 남은 것은 훑지 않는다(R14). 사유는 화면이 아는 문구로(크기면 전체 30MB 초과, 그 밖은 300개 초과)
                # A cap is reached: the rest is not walked (R14); the reason uses wording the screen knows (total size, else count)
                _add_skip(skipped, _shown_rel(rel), REASON_TOTAL if total >= TOTAL_MAX_BYTES else REASON_COUNT, extra)
                stopped = True
                break
            why, rel, size = _file_check(name, rel, full, root, protected)
            if why == _OMIT:
                continue
            if why:
                _add_skip(skipped, rel, why, extra)
                continue
            if total + size > TOTAL_MAX_BYTES:
                _add_skip(skipped, rel, REASON_TOTAL, extra)
                continue
            n, why = _copy_one(full, rel, dst_root, total)
            if why:
                _add_skip(skipped, rel, why, extra)
                continue
            files[_key(rel)] = {"path": rel, "bytes": n}
            total += n
    meta.update(files=files, bytes=total, skipped=_finish_skipped(skipped, extra))
    _write_meta(bundle_id, meta)
    return meta


def _copy_one(full: str, rel: str, dst_root: Path, total: int) -> tuple[int, str | None]:
    """파일 하나를 dst_root/rel 로 복사(일반 파일만 열고, 5MB · 전체 30MB 를 읽은 크기로 다시 본다) → (쓴 바이트, 거른 이유 | None).
    copy_folder 와 고른 목록 복사가 같이 쓴다 / copy one file to dst_root/rel (regular files only; 5 MB and the 30 MB total checked again
    on the bytes read) → (bytes written, skip reason | None); shared by copy_folder and the chosen-list copy"""
    target = dst_root.joinpath(*rel.split("/"))
    try:
        data = _read_regular(full)
        if data is None:
            return 0, REASON_UNREADABLE
        if len(data) > FILE_MAX_BYTES:
            return 0, REASON_BIG
        if total + len(data) > TOTAL_MAX_BYTES:
            return 0, REASON_TOTAL
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    except OSError:
        return 0, REASON_UNREADABLE
    return len(data), None


def put_file(bundle_id: str, owner: str, rel: str, data: bytes) -> dict:
    """임시 묶음에 파일 하나(브라우저 세션). rel 은 clean_rel 을 지난 경로. 규칙에 걸리면 {ok: False, bytes: 0, reason}, 쓰면
    {ok: True, bytes}. 같은 경로(대소문자 무시)는 덮어쓰고 합계를 다시 센다. 묶음이 없거나 남의 것이면 LookupError.
    One file into a staging bundle (browser sessions); rel has passed clean_rel. A rule hit gives {ok: False, bytes: 0,
    reason}, a write {ok: True, bytes}. The same path (case-insensitive) is overwritten with the totals recounted. LookupError
    for a missing or foreign bundle."""
    with lock_for("bdl:" + bundle_id):
        meta = get_staging(bundle_id, owner)
        if meta is None:
            raise LookupError(bundle_id)
        files = meta.get("files") if isinstance(meta.get("files"), dict) else {}
        skipped = list(meta.get("skipped") or [])
        reason = skip_reason(rel)
        if reason == REASON_LINKFILE:   # 연결 파일은 묶지도 skipped 에 싣지도 않는다(X2) / never bundled nor listed (X2)
            return {"ok": False, "bytes": 0, "reason": reason}
        k = _key(rel)
        old = files.get(k)
        old_bytes = int((old or {}).get("bytes") or 0)
        size = len(data)
        if reason is None and size > FILE_MAX_BYTES:
            reason = REASON_BIG
        if reason is None and old is None and len(files) >= FILES_MAX:
            reason = REASON_COUNT
        if reason is None and int(meta.get("bytes") or 0) - old_bytes + size > TOTAL_MAX_BYTES:
            reason = REASON_TOTAL
        if reason is not None:
            if len(skipped) < SKIPPED_MAX and {"path": rel, "reason": reason} not in skipped:
                skipped.append({"path": rel, "reason": reason})
            meta["skipped"] = skipped
            _write_meta(bundle_id, meta)
            return {"ok": False, "bytes": 0, "reason": reason}
        path = (old or {}).get("path") or rel   # 처음 올린 이름의 대소문자를 지킨다 / keep the first upload's case
        target = staging_files_dir(bundle_id).joinpath(*path.split("/"))
        root = staging_files_dir(bundle_id)
        if not _inside(str(target.parent if target.parent.exists() else root), str(root)):
            raise PathError("묶음 밖 경로입니다")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not _inside(str(target.parent), str(root)):   # 만든 뒤에도 다시 본다 / checked again once created
            raise PathError("묶음 밖 경로입니다")
        # 수정 라운드 R4: 임시 파일 → meta → 바꿔 넣기. meta 를 못 쓰면 대상은 그대로(임시만 지운다), 바꿔 넣기를 못 하면 meta 를 되돌린다:
        # 디스크와 meta 가 어긋나 한도 계산에서 빠지는 파일이 생기지 않게 / fix round R4: temp file → meta → swap. A failed meta write
        # leaves the target untouched (only the temp goes); a failed swap restores the meta, so disk and meta never drift apart
        tmp = target.with_name(f".upload-{secrets.token_hex(6)}.part")
        before = {**meta, "files": dict(files)}
        try:
            tmp.write_bytes(data)
            files[k] = {"path": path, "bytes": size}
            meta.update(files=files, bytes=int(meta.get("bytes") or 0) - old_bytes + size)
            _write_meta(bundle_id, meta)
            try:
                retry_replace(tmp, target)
            except OSError:
                try:
                    _write_meta(bundle_id, before)
                except OSError:
                    logger.warning("임시 묶음 meta 를 되돌리지 못함 bundle=%s", bundle_id, exc_info=True)
                raise
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    logger.warning("올리기 임시 파일을 지우지 못함 bundle=%s", bundle_id)
        return {"ok": True, "bytes": size}


# ────────────────────────────────────────────────────────
# 묶음 읽기 · 판 만들기 / reading bundles and making versions
# ────────────────────────────────────────────────────────

def bundle_stats(path: Path) -> tuple[int, int]:
    """(파일 수, 바이트) / (files, bytes)"""
    n = total = 0
    if not path.is_dir():
        return 0, 0
    for cur, _dirs, names in os.walk(path):
        for name in names:
            if _PART_RE.match(name):   # 올리기 임시 파일 / upload temp files
                continue
            try:
                total += os.path.getsize(os.path.join(cur, name))
                n += 1
            except OSError:
                continue
    return n, total


def file_index(path: Path) -> dict[str, tuple[int, str]]:
    """{상대 경로: (크기, sha1)}: 다시 배포의 바뀐 파일 비교용 / per-file size and sha1, for the redeploy change list"""
    out: dict[str, tuple[int, str]] = {}
    if not path.is_dir():
        return out
    for cur, _dirs, names in os.walk(path):
        for name in names:
            if _PART_RE.match(name):   # 올리기 임시 파일 / upload temp files
                continue
            full = os.path.join(cur, name)
            rel = os.path.relpath(full, path).replace("\\", "/")
            try:
                with open(full, "rb") as f:
                    data = f.read()
            except OSError:
                continue
            out[rel] = (len(data), hashlib.sha1(data).hexdigest())
    return out


def _find_ci(folder: str, name: str) -> str | None:
    """폴더 안에서 이름을 대소문자 무시로 찾는다(같은 이름이 여럿이면 정확히 같은 것 → 이름순 첫째) → 실제 이름 / a case-insensitive
    lookup in one folder (an exact match first, else the first by name) → the actual name"""
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    if name in names:
        return name
    low = name.lower()
    hits = sorted(n for n in names if n.lower() == low)
    return hits[0] if hits else None


def decode_text(data: bytes) -> str:
    """지시문 · 참고 글 읽기: UTF-8(BOM 포함) → UTF-16(BOM) → cp949 → UTF-8(깨진 글자는 대체) / decode instruction text"""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp949")
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="replace")


def instruction_file(folder) -> str | None:
    """묶음 지시문 파일의 실제 상대 경로(X1): .ai365/agent.md → AGENTS.md → AI365.md, 이름은 대소문자 무시, 폴더 밖으로 나가는 링크는
    건너뛴다. 없으면 None / the bundle's instruction file (X1), case-insensitive names, links leaving the folder skipped"""
    if not folder:
        return None
    root = os.path.realpath(str(folder))
    for want in INSTRUCTION_FILES:
        cur, rel_parts = root, []
        for seg in want.split("/"):
            got = _find_ci(cur, seg)
            if got is None:
                break
            cur = os.path.join(cur, got)
            rel_parts.append(got)
        else:
            try:
                if os.path.isfile(cur) and _inside(os.path.realpath(cur), root):
                    return "/".join(rel_parts)
            except OSError:
                pass
    return None


def read_instructions(folder) -> tuple[str, str]:
    """묶음의 지시문(.ai365/agent.md, 없으면 AGENTS.md, 없으면 AI365.md; 대소문자 무시 · cp949 도 읽는다, X1) → (실제 상대 경로, 본문 2만 자
    상한). 없으면 ("", "") / the bundle's instructions (.ai365/agent.md, else AGENTS.md, else AI365.md; case-insensitive, cp949 too, X1)
    → (the actual relative path, text capped at 20,000 chars); ("", "") when missing"""
    rel = instruction_file(folder)
    if rel is None:
        return "", ""
    p = os.path.join(os.path.realpath(str(folder)), *rel.split("/"))
    try:
        with open(p, "rb") as f:
            data = f.read(RULES_CHARS * 4 + 4)
    except OSError:
        return "", ""
    text = decode_text(data).lstrip("\ufeff").strip()
    if len(text) > RULES_CHARS:
        text = text[:RULES_CHARS] + "\n…(지시문이 길어 잘림)"
    return rel, text


def instruction_warnings(folder) -> list[str]:
    """POST /bundles · /draft 의 warnings(X1): 지시문 파일이 없으면 한 줄(배포는 막지 않는다) / the warnings of the bundle and draft
    answers (X1): one line when no instruction file exists (deploying is not blocked)"""
    return [] if instruction_file(folder) else [NO_INSTRUCTIONS]


def _read_agent_obj(folder) -> dict | None:
    """폴더의 .ai365/agent.json 객체(폴더 밖으로 나가는 링크 · AGENT_JSON_MAX 초과 · 깨진 JSON 이면 None). 서버가 쓴 {"id", "include"} 와
    화면(브라우저 세션)이 들여 쓴 {id, include} 를 같이 읽는다(6차 F) / the .ai365/agent.json object (None through a link leaving the
    folder, past AGENT_JSON_MAX or broken); reads both the server's {"id", "include"} and the screen's indented {id, include} (phase 6 F)"""
    if not folder:
        return None
    root = os.path.realpath(str(folder))
    p = os.path.join(root, *AGENT_JSON.split("/"))
    try:
        if not os.path.isfile(p) or not _inside(os.path.realpath(p), root):
            return None
        with open(p, "rb") as f:
            raw = f.read(AGENT_JSON_MAX + 1)
    except OSError:
        return None
    if len(raw) > AGENT_JSON_MAX:
        return None
    try:
        obj = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    return obj if isinstance(obj, dict) else None


def read_agent_json(folder) -> str | None:
    """폴더의 .ai365/agent.json 이 가리키는 에이전트 id(형식이 맞을 때만), 없으면 None / the agent id in .ai365/agent.json"""
    obj = _read_agent_obj(folder)
    aid = obj.get("id") if obj is not None else None
    return aid if valid_agent_id(aid) else None


def read_agent_include(folder) -> list[str]:
    """폴더의 .ai365/agent.json 의 include(지난 판에 넣었던 파일, 6차 F): 글 항목만 INCLUDE_READ_MAX 개까지, 없거나 깨졌으면 []. id 가
    맞는지와 상관없이 읽는다(화면도 그렇게 읽어 /suggest 로 보낸다: 두 길이 같은 추천을 내게) / the include of .ai365/agent.json (the
    files of the last version, phase 6 F): string entries up to INCLUDE_READ_MAX, [] when missing or broken. Read whatever the id
    is, as the screen does before /suggest, so both paths suggest the same"""
    obj = _read_agent_obj(folder)
    inc = obj.get("include") if obj is not None else None
    if not isinstance(inc, list):
        return []
    return [x for x in inc[:INCLUDE_READ_MAX] if isinstance(x, str) and 0 < len(x) <= 1000]


def write_agent_json(folder: str, agent_id: str, include: list | None = None) -> bool:
    """서버 폴더(local 세션)에 .ai365/agent.json = {"id": …} 을 적는다. include(고른 목록, 6차 F)를 주면 {"id", "include": 정렬}. 임시
    이름으로 쓴 뒤 바꿔 넣는다(읽는 쪽이 반쯤 쓴 파일을 보지 않게). 폴더 밖으로 나가는 링크면 쓰지 않는다 → 적었나
    Write .ai365/agent.json = {"id": …} into a server folder (local session); with include (the chosen list, phase 6 F) it is
    {"id", "include": sorted}. Written under a temp name and swapped in (readers never see half a file); never through a link
    leaving the folder → written?"""
    if not valid_agent_id(agent_id):
        return False
    root = os.path.realpath(str(folder))
    d = os.path.join(root, ".ai365")
    obj: dict = {"id": agent_id}
    if include is not None:
        obj["include"] = sorted({str(x) for x in include if isinstance(x, str) and x})
    tmp = None
    try:
        os.makedirs(d, exist_ok=True)
        if not _inside(os.path.realpath(d), root):
            return False
        p = os.path.join(d, "agent.json")
        if os.path.exists(p) and not _inside(os.path.realpath(p), root):
            return False
        tmp = os.path.join(d, f".agent.json.{secrets.token_hex(4)}.tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        retry_replace(tmp, p)
        return True
    except OSError:
        logger.warning("agent.json 을 쓰지 못함 folder=%s", folder, exc_info=True)
        return False
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def linked_agent(agent_id, owner: str) -> dict | None:
    """agent.json 이 가리키는 에이전트가 내 것이면 {id, name, status, current_version}, 아니면 None / my linked agent or None"""
    ag = get_agent(agent_id) if agent_id else None
    if ag is None or ag["owner"] != (owner or ""):
        return None
    return {"id": ag["id"], "name": ag["name"], "status": ag["status"], "current_version": ag["current_version"]}


def staging_linked(bundle_id: str, owner: str) -> dict | None:
    """임시 묶음이 아는 내 에이전트: meta.linked = 묶을 때 서버 폴더(local 세션)의 .ai365/agent.json 이 가리킨 에이전트(X2: agent.json 은
    묶음에 넣지 않는다, 브라우저 세션은 화면이 agent_id 로 넘긴다) / my agent the staging bundle knows: meta.linked = the agent the
    server folder's .ai365/agent.json named at bundling (X2: agent.json is never bundled; browser screens pass agent_id)"""
    meta = _read_meta(bundle_id) if valid_bundle_id(bundle_id) else None
    return linked_agent((meta or {}).get("linked") or None, owner)


# ────────────────────────────────────────────────────────
# 넣을 파일 고르기(6차 F) / choosing the files to bundle (phase 6 F)
# ────────────────────────────────────────────────────────
# 추천 규칙(suggest_files, 규칙은 이 한 곳) / the suggestion rule (suggest_files, the only place it lives):
#  1) .ai365/ 아래 전부(연결 파일 · 시험 산출물 제외) / everything under .ai365/ (no link file, no test outputs)
#  2) 지시문(.ai365/agent.md → AGENTS.md → AI365.md 가운데 있는 첫 파일) · 스킬(.ai365/skills/*/SKILL.md) 글에 나오는 파일 · 폴더(폴더면
#     그 아래 전부) / files and folders mentioned in the instructions (the first of .ai365/agent.md, AGENTS.md, AI365.md that exists)
#     and the skills (a folder brings everything below it)
#  3) 지난 판의 include / the last version's include
#  4) .ai365/agent.md 가 없으면 대체 지시문 파일 / without .ai365/agent.md, the fallback instruction file
# '나온다'의 뜻(tests/test_agents_phase6_pick.py 가 정한다) / what 'mentioned' means (pinned by tests/test_agents_phase6_pick.py):
#  - 파일: 상대 경로(절대 경로 · './' · 역슬래시 경로의 끝이어도 된다), 또는 디렉터리 부분 없이 쓴 이름(확장자가 있을 때). 디렉터리 부분이
#    붙은 이름은 그 경로가 맞아야 한다. Files: the relative path (also at the end of an absolute, './' or backslash path), or the
#    bare name with no directory part (names with an extension); a name with a directory part needs that path to match.
#  - 폴더: '자료/' 꼴(뒤가 조사 · 따옴표 · 공백 · '*' 일 때), '/' 가 든 폴더 경로, 경로 끝에 온 뿌리의 폴더(C:\…\일일보고), 또는 이름이
#    따옴표 · 백틱 안이거나 뒤에 '폴더'(folder)가 올 때(붙여 써도). 표식 없는 이름은 글 속 흔한 낱말과 겹치지 않을 만큼 뚜렷할 때만(공백 ·
#    '_' · 괄호 · 점이 들었거나, '-' 로 나뉜 조각이 모두 3자 이상이거나, 한글과 영문이 섞였을 때. 결과보고서 · PowerPoint · e-mail 같은 한
#    낱말은 아니다). Folders: the 'name/' form (followed by a particle, quote, space or '*'), a folder path containing '/', a
#    top-level folder ending a path (C:\…\일일보고), or the name in quotes or backticks or followed by '폴더' (folder), glued or
#    not; an unmarked name only when distinct enough not to clash with common words in prose (spaces, '_', brackets or dots
#    inside, '-' splitting it into parts of 3+ characters, or Hangul mixed with Latin; one word such as 결과보고서, PowerPoint or
#    e-mail is not).
#  - 확장자를 뺀 이름(줄기)은 따옴표 안이거나 뚜렷할 때만, 확장자 없는 파일 이름은 폴더 이름과 같은 조건('파일'(file) 표식, 경로 끝). 한 글자
#    이름은 이름만으로는 맞추지 않는다. Stems need quotes or a distinct name; extensionless file names follow the folder-name
#    conditions (the '파일' (file) marker, the end of a path); one-character names never match by name alone.
#  - 더 긴 맞춤 안에 든 맞춤은 버린다(주간보고_템플릿(최종).pdf 속의 주간보고_템플릿, 「주간보고 템플릿 (2).pdf」 속의 주간보고 템플릿,
#    a/양식.md 속의 양식.md, '주간보고 참조자료' 속의 참조자료). 앞뒤가 이름 글자로 이어지면 아니다(data.md 속의 a.md, old-x.md 속의 x.md,
#    a.md.bak). 한글 조사(를 · 에서 · 의 · 에서부터 …)는 경계로 본다. 웹 주소(https:// 등) 안은 보지 않는다(file:// 은 본다). 대소문자 ·
#    NFC(맥의 풀어 쓴 한글) 차이, 마크다운 이스케이프(\_) · %20 은 무시한다.
#    A match inside a longer match is dropped (주간보고_템플릿 inside 주간보고_템플릿(최종).pdf, 주간보고 템플릿 inside 주간보고 템플릿
#    (2).pdf, 양식.md inside a/양식.md, 참조자료 inside 주간보고 참조자료). A hit continued by name characters is not one (a.md
#    inside data.md, x.md inside old-x.md, a.md.bak). Korean particles (를, 에서, 의, 에서부터 …) are a boundary; web addresses
#    (https:// and the like) are ignored, file:// is not; case, NFC (macOS decomposed Hangul), markdown escapes (\_) and %20 are
#    ignored.

_INSTR_KEYS = tuple(x.lower() for x in INSTRUCTION_FILES)   # (".ai365/agent.md", "agents.md", "ai365.md")
_SKILL_KEY = re.compile(r"^\.ai365/skills/[^/]+/skill\.md$")
HINT_SKILLS_MAX = 100                                        # 추천에 쓰는 스킬 글 수(경로순) / skill texts used, by path
MATCH_OCC_MAX = 400_000                                      # 추천 한 번에 하는 일(찾기 · 맞은 자리 · 나무 걸음) 상한 / work units per suggestion
MATCH_OCC_PER_NEEDLE = 20_000                                # 바늘 하나의 맞은 자리 상한 / per needle
MATCH_SECONDS = 0.6                                          # 추천 맞추기 시간 상한(넘으면 거기까지, 기록 한 줄) / the matching time limit
BARE_FOLDER_DEPTH = 6                                        # 이름만으로 맞추는 폴더의 깊이 상한(경로 꼴은 깊이 상관없다) / deepest
#                                                              folders matched by bare name (path forms match at any depth)
_MD_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")              # 마크다운 이스케이프(\_ \* …) / markdown escapes
_PCT = re.compile(r"%[0-9a-fA-F]{2}")                        # %XX(링크 주소의 %20 등) / %XX such as %20 in link targets
_NONNAME = re.compile(r"[^\w\-.+@~$]")                       # 이름에 이어지지 않는 글자(_name_char 의 반대) / not a name character
_NAME_EXTRA = frozenset("_-.+@~$")                           # 이름에 이어지는 기호 / symbols that continue a name
_QUOTE_OPEN = frozenset("`'\"“‘「『«《〈")
_QUOTE_CLOSE = frozenset("`'\"”’」』»》〉")
_TOKEN_STOP = frozenset(" \t\r\n`'\"“”‘’「」『』《》〈〉<>()[]{}|")   # 웹 주소를 가를 때 낱말의 끝 / token ends when spotting web addresses
_SEP_CHARS = frozenset(" _()[].,&+")                         # 이름을 뚜렷하게 하는 기호('-' 는 따로) / symbols that make a name distinct
_FOLDER_WORDS = ("폴더", "디렉터리", "디렉토리", "folders", "folder", "directories", "directory", "dirs", "dir")
_FILE_WORDS = ("파일", "files", "file")
_GLUED_MARKERS = ("파일", "폴더", "디렉터리", "디렉토리")      # 이름에 붙여 쓴 표식(+ 조사)도 경계 / glued markers (plus a particle) end a name too
# 이름 바로 뒤에 붙는 한글 조사 · 어미(뒤따르는 한글 덩어리 전체가 이 중 하나여야 경계) / Korean particles and endings right after a
# name (the whole following Hangul run must be one of these to count as a boundary)
_PARTICLES = frozenset("""
은 는 이 가 을 를 의 에 께 로 와 과 도 만 나 랑 엔 엘 요 들 등 및 안 속 내 뿐 란 인 라 야 든
에서 에게 께서 으로 하고 까지 부터 처럼 보다 같이 마다 대로 밖에 조차 마저 이나 이랑 이며 이고 이다 이라 이란 이면 인데 인지 이니
에는 에도 에만 에선 에서는 에서도 에서의 에서만 에게는 에게도 으로는 으로도 으로만 으로서 으로써 로는 로도 로만 로서 로써 로부터
와는 과는 와도 과도 와의 과의 까지는 까지도 부터는 부터도 만을 만은 만이 만의 이라는 이라고 라는 라고 이에요 예요 입니다 이요
를요 을요 들은 들이 들을 들의 들에 들에서 들도 들과 들로 들만 안에 안의 안에서 안에는 속의 속에 내의 내에 내에서 등을 등의 등이 등은
에서부터 만큼 만큼은 만큼의 에다 에다가 였다 였고 였으며 이었다 이었고 이라서 라서 이므로 므로 이지만 지만 이거나 거나 이든 이든지
든지 이야 에게서 한테 한테서 께는 보다는 처럼은 까지의 부터의 으로의 로의 에의 이랑은 하고는 에서처럼 처럼만
""".split())


def _fold(s: str) -> str:
    """맞춰 보기용 정규화: NFC(맥의 풀어 쓴 한글 이름) · 소문자 · 줄바꿈 없는 공백 → 공백 / matching normalization: NFC (macOS
    decomposed Hangul names), lower case, no-break spaces as spaces"""
    return unicodedata.normalize("NFC", s).lower().replace("\u00a0", " ").replace("\u3000", " ")


def _name_char(c: str) -> bool:
    return c.isalnum() or c in _NAME_EXTRA


def _ascii_word(c: str) -> bool:
    return c.isascii() and (c.isalnum() or c == "_")


def _hangul(c: str) -> bool:
    return "\uac00" <= c <= "\ud7a3"


def _has_ext(name: str) -> bool:
    i = name.rfind(".")
    return 0 < i < len(name) - 1


def _particle_at(t: str, e: int) -> bool:
    """t[e:] 의 한글 덩어리 전체가 조사 · 어미이거나, 붙여 쓴 표식('파일' · '폴더' …) 뒤에 조사가 오거나 아무것도 없는가(8자까지)
    Is the whole Hangul run at t[e:] a particle or ending, or a glued marker ('파일', '폴더' …) optionally followed by one (8 at most)"""
    j = e
    while j < len(t) and j - e < 8 and _hangul(t[j]):
        j += 1
    if j < len(t) and _hangul(t[j]):
        return False
    run = t[e:j]
    if run in _PARTICLES:
        return True
    return any(run.startswith(m) and (run == m or run[len(m):] in _PARTICLES) for m in _GLUED_MARKERS)


def _right_ok(t: str, e: int, needle: str, rule: str) -> bool:
    """맞은 끝(e) 뒤가 경계인가. rule: file(파일 이름 · 경로) · word(줄기 · 폴더 이름 · '/' 없이 끝난 폴더 경로) · slash('자료/' 꼴)
    Is what follows the hit end (e) a boundary; rule: file (file names and paths), word (stems, folder names, folder paths without
    the trailing '/') or slash (the 'name/' form)"""
    if e >= len(t):
        return True
    c = t[e]
    if c == ".":   # 문장 끝 마침표는 되고, 확장자 · 이름이 더 이어지면 아니다 / a full stop yes, a further extension or name no
        nx = t[e + 1:e + 2]
        return not nx or not _name_char(nx)
    if rule == "slash":
        if c == "*":   # '자료/*' · '자료/*.pdf' = 그 폴더 / the folder
            return True
        if _hangul(c):
            return _particle_at(t, e)
        return not _name_char(c) and c != "/"
    if c == "/" or c in _NAME_EXTRA:
        return False
    if c.isalnum():
        if _ascii_word(c):
            return False
        last = needle[-1]
        if _ascii_word(last) or not last.isalnum():   # 영문 · 기호로 끝난 이름 뒤의 한글 등 = 조사 / Hangul after an ASCII or symbol end
            return True
        return _hangul(c) and _particle_at(t, e)
    return True


def _url_zones(t: str) -> tuple[list, list]:
    """글 안의 웹 주소 구간 [scheme 시작, 낱말 끝)(file:// 은 이 PC 의 경로라 빼고), 글마다 한 번 → (시작들, 끝들). '://' 를 str.find 로
    찾고 scheme 은 왼쪽으로 32자까지만 본다(정규식 되짚기로 긴 글에서 느려지지 않게, 글 길이에 비례)
    The web-address spans [scheme start, token end) in the text (file:// is a local path and left out), once per text → (starts,
    ends). '://' is found with str.find and the scheme is read at most 32 characters to the left (no regex backtracking on long
    texts; linear in the text)"""
    starts, ends = [], []
    n = len(t)
    i = t.find("://")
    while i >= 0:
        a = i
        while a > 0 and i - a < 32 and t[a - 1].isascii() and (t[a - 1].isalnum() or t[a - 1] in "+.-"):
            a -= 1
        b = i + 3
        if a < i and not t[a:i].endswith("file"):
            while b < n and t[b] not in _TOKEN_STOP:
                b += 1
            starts.append(a)
            ends.append(b)
        i = t.find("://", b)
    return starts, ends


def _in_url(zones: tuple, s: int) -> bool:
    """맞은 자리가 웹 주소 구간 안인가 / is the hit inside a web-address span"""
    k = bisect.bisect_right(zones[0], s) - 1
    return k >= 0 and s < zones[1][k]


def _quoted(t: str, s: int, e: int) -> bool:
    return s > 0 and e < len(t) and t[s - 1] in _QUOTE_OPEN and t[e] in _QUOTE_CLOSE


def _marked(t: str, e: int, words) -> bool:
    """이름 뒤(공백 2칸까지)에 표식 낱말('폴더' · 'folder' · '파일' …)이 오는가 / does a marker word follow the name (2 spaces at most)"""
    j, n = e, len(t)
    while j < n and j - e < 2 and t[j] in " \t":
        j += 1
    for w in words:
        if t.startswith(w, j):
            if w.isascii() and j + len(w) < n and _ascii_word(t[j + len(w)]):
                continue
            return True
    return False


def _distinctive(name: str) -> bool:
    """표식 없이 맞춰도 될 만큼 뚜렷한 이름인가(글 속의 흔한 낱말과 겹치지 않게): 4자 이상 · 글자가 있고, 공백 · '_' · 괄호 · 점 · 쉼표 · '&' ·
    '+' 가 들었거나, '-' 로 나뉜 조각이 모두 3자 이상이거나(e-mail · to-do 는 아니다), 한글과 영문이 섞였을 때. 한글만 · 영문만인 한 낱말
    (결과보고서 · PowerPoint)과 숫자만 섞인 이름(2024년 · v2)은 아니다
    Is the name distinct enough to match without a marker (no clash with common words in prose): 4+ characters with letters, and
    spaces, '_', brackets, dots, commas, '&' or '+' inside, or '-' splitting it into parts of 3+ characters each (not e-mail or
    to-do), or Hangul mixed with Latin. A single all-Hangul or all-Latin word (결과보고서, PowerPoint) and names that only add digits
    (2024년, v2) are not."""
    n = name.strip()
    if len(n) < 4 or not any(c.isalpha() for c in n):
        return False
    if any(c in _SEP_CHARS or c.isspace() for c in n):
        return True
    if "-" in n and all(len(p) >= 3 for p in n.split("-")):
        return True
    return any(_hangul(c) for c in n) and any(c.isascii() and c.isalpha() for c in n)


def _starts(t: str) -> list[int]:
    """맞춤이 시작할 수 있는 자리(글 처음 · 이름 글자가 아닌 글자 바로 뒤), 오름차순 / where a match may begin (the start, or right after a
    character that is not a name character), ascending"""
    return [0] + [m.end() for m in _NONNAME.finditer(t)]


def _text_variants(texts) -> list[str]:
    """맞춰 볼 글: 정규화한 글(역슬래시 → '/') + 마크다운 이스케이프가 든 줄만 푼 글 + %XX 가 든 줄만 푼 글(경로는 줄을 넘지 않는다)
    The texts to match: the normalized text (backslashes as '/'), plus only the lines with markdown escapes unescaped, plus only
    the lines with %XX decoded (a path never crosses a line)"""
    base = _fold("\n".join(texts))
    out = [base.replace("\\", "/")]
    lines = base.split("\n")
    esc = [ln for ln in lines if _MD_ESCAPE.search(ln)]
    if esc:
        out.append("\n".join(_MD_ESCAPE.sub(r"\1", ln) for ln in esc).replace("\\", "/"))
    pct = [ln for ln in lines if _PCT.search(ln)]
    if pct:
        out.append("\n".join(_fold(urllib.parse.unquote(ln)) for ln in pct).replace("\\", "/"))
    return out


class _Budget:
    """한 번의 맞추기가 쓰는 일 · 시간의 상한: 찾기 · 맞은 자리 · 나무 걸음을 하나씩 세고, MATCH_OCC_MAX 나 MATCH_SECONDS 를 넘으면 거기서
    그친다(그때까지 찾은 것만, 기록 한 줄) / the work and time caps of one matching run: searches, hit positions and tree steps are
    counted one by one; past MATCH_OCC_MAX or MATCH_SECONDS it stops (only what was found so far, with one log line)"""
    __slots__ = ("deadline", "work", "over")

    def __init__(self) -> None:
        self.deadline = time.monotonic() + MATCH_SECONDS
        self.work = 0
        self.over = False

    def tick(self) -> bool:
        """일 하나를 센다 → 더 해도 되나 / count one unit of work → may it go on"""
        if self.over:
            return False
        self.work += 1
        if self.work > MATCH_OCC_MAX or time.monotonic() > self.deadline:
            self.over = True
            logger.warning("추천 맞추기 상한(일 %s · %s초)에 닿아 거기까지만 봤습니다 / suggestion matching cap reached",
                           MATCH_OCC_MAX, MATCH_SECONDS)
        return not self.over


class _Tree:
    """후보 열쇠(정렬)로 된 폴더 나무. 마디는 걸음이 닿을 때만 만든다(열쇠 하나는 조상 마디마다 한 번씩만 훑인다)
    The folder tree over the sorted candidate keys; a node is built only when a walk reaches it (each key is visited once per
    ancestor node at most)"""
    __slots__ = ("keys", "nodes")

    def __init__(self, keys) -> None:
        self.keys = sorted(keys)
        self.nodes: dict = {}

    def _range(self, q: str) -> tuple[int, int]:
        # q + '0' 은 q + '/' 로 시작하는 모든 열쇠 바로 뒤('0' 은 '/' 다음 글자) / q + '0' sorts right after every key starting with q + '/'
        return bisect.bisect_left(self.keys, q + "/"), bisect.bisect_left(self.keys, q + "0")

    def node(self, q: str) -> tuple:
        """폴더 q(뿌리 = '') 바로 아래 → (파일 이름 → 열쇠, 줄기 → [열쇠], 폴더 이름 집합, 이름 길이들(오름차순))
        Directly below folder q (root = '') → (file name → key, stem → [keys], folder names, name lengths ascending)"""
        got = self.nodes.get(q)
        if got is not None:
            return got
        lo, hi = self._range(q) if q else (0, len(self.keys))
        cut = len(q) + 1 if q else 0
        files: dict = {}
        stems: dict = {}
        dirs: set = set()
        for k in self.keys[lo:hi]:
            rest = k[cut:]
            j = rest.find("/")
            if j >= 0:
                dirs.add(rest[:j])
                continue
            files[rest] = k
            if _has_ext(rest) and not _has_ext(rest[:rest.rfind(".")]):   # a.md.bak 의 a.md 는 다른 파일 / that is another file
                stems.setdefault(rest[:rest.rfind(".")], []).append(k)
        lens = sorted({len(n) for n in files} | {len(n) for n in stems} | {len(n) for n in dirs})
        got = self.nodes[q] = (files, stems, dirs, lens)
        return got

    def under(self, q: str) -> list:
        """폴더 q 아래의 모든 파일 열쇠 / every file key below folder q"""
        lo, hi = self._range(q)
        return self.keys[lo:hi]


def _name_needles(cands: dict) -> list:
    """이름 하나로 된 바늘 [(글, 오른쪽 규칙, 자리, {무리: frozenset(대상)})], 먼저 찾을 것이 앞(뿌리 파일 · 파일 이름 → 뿌리 폴더 · 줄기 →
    폴더 이름, 얕은 것부터). 대상 = ("f", 파일 열쇠) · ("d", 폴더 열쇠). 자리: path(경계 뒤 어디서나, '/' 뒤도) · tail('/' 바로 뒤만: 경로
    끝에 온 뿌리의 폴더 · 확장자 없는 파일) · bare('/' 바로 뒤는 아니다: 디렉터리 부분 없이 쓴 이름). 무리: free(조건 없음) · quote(따옴표
    안일 때) · file(따옴표 또는 '파일' 표식) · folder(따옴표 또는 '폴더' 표식). 줄기는 따옴표나 뚜렷한 이름일 때만('기타 파일' 같은 흔한 말이
    기타.md 를 끌지 않게), 줄기가 또 확장자를 가진 꼴이면(a.md.bak 의 a.md) 줄기로 맞추지 않는다. 폴더 이름은 BARE_FOLDER_DEPTH 깊이까지.
    둘 이상의 조각으로 된 경로는 여기 없다: _mentioned 가 폴더 나무를 따라 맞춘다(폴더 접두마다 바늘을 만들면 깊은 폴더에서 바늘이 수십만이
    된다, 6차 F 검토 2차)
    Single-name needles [(text, right rule, place, {group: frozenset(targets)})], the ones to search first in front (root files and
    file names, then top-level folders and stems, then folder names from shallow to deep). Targets: ("f", file key), ("d", folder
    key). Places: path (after any boundary, '/' included), tail (only right after '/': a top-level folder or an extensionless root
    file ending a path), bare (never right after '/': a name without a directory part). Groups: free (no condition), quote (in
    quotes), file (quotes or the '파일' marker), folder (quotes or the '폴더' marker). Stems need quotes or a distinct name (a common
    phrase like '기타 파일' must not pull 기타.md); a stem that itself has an extension (a.md of a.md.bak) never matches as a stem.
    Folder names go down to BARE_FOLDER_DEPTH. Multi-segment paths are not here: _mentioned walks the folder tree for them (one
    needle per folder prefix turned deep folders into hundreds of thousands of needles; phase 6 F review, round 2)"""
    raw: dict = {}
    rank: dict = {}

    def add(x: str, rule: str, place: str, group: str, target: tuple, prio: int) -> None:
        key = (x, rule, place)
        raw.setdefault(key, {}).setdefault(group, set()).add(target)
        rank[key] = min(rank.get(key, prio), prio)

    for k, orig in cands.items():
        parts, oparts = k.split("/"), orig.split("/")
        if len(oparts) != len(parts):
            oparts = parts
        name, oname = parts[-1], oparts[-1]
        ext, nested = _has_ext(name), len(parts) > 1
        target = ("f", k)
        if ext and not nested:
            add(name, "file", "path", "free", target, 0)          # 뿌리 파일: 이름이 곧 경로 / a root file: its name is its path
        if ext and nested:
            add(name, "file", "bare", "free", target, 1)          # 디렉터리 없이 쓴 이름 / the bare name
        if not ext and not nested and len(name) >= 2:
            add(name, "file", "tail", "free", target, 1)          # C:\…\Makefile 처럼 경로의 끝 / the end of a path
        word = name[:name.rfind(".")] if ext else name
        oword = oname[:oname.rfind(".")] if ext and _has_ext(oname) else oname
        if len(word) >= 2 and not (ext and _has_ext(word)):
            add(word, "word", "bare", "free" if _distinctive(oword) else ("quote" if ext else "file"), target, 2)
        for i in range(1, min(len(parts), BARE_FOLDER_DEPTH + 1)):
            dn = parts[i - 1]
            if len(dn) < 2:
                continue
            q = "/".join(parts[:i])
            add(dn, "word", "bare", "free" if _distinctive(oparts[i - 1]) else "folder", ("d", q), 2 + i)
            if i == 1:
                add(dn, "word", "tail", "free", ("d", q), 2)       # C:\…\일일보고 처럼 경로의 끝 / the end of a path
    order = sorted(raw, key=lambda key: (rank[key], key))
    return [(x, rule, place, {g: frozenset(v) for g, v in raw[(x, rule, place)].items()}) for (x, rule, place) in order]


def _mentioned(cands: dict, texts: list) -> set:
    """글에 나오는 후보 파일의 열쇠(폴더가 나오면 그 아래 파일 전부). cands = {정규화한 열쇠: 원래 경로}.
    - 둘 이상의 조각으로 된 경로(a/양식.md · 자료/sub · 자료/ · 확장자 뺀 경로)는 '뿌리 폴더 이름 + /' 가 경계 뒤에 나온 자리에서만 폴더 나무를
      따라 맞춘다(마디마다 자식 이름 길이로 바로 찾는다). 폴더 접두마다 글 전체를 찾지 않는다.
    - 이름 하나로 된 바늘은 4글자 머리가 글의 어느 경계 뒤에 있을 때만 찾고, 맞춤은 경계 뒤에서만 시작한다(낱말 안의 겹친 자리는 건너뛴다).
    - 받아들인 맞춤 가운데 더 긴 맞춤 안에 든 것은 버린다(주간보고_템플릿(최종).pdf 속의 주간보고_템플릿, a/양식.md 속의 양식.md).
    - 일 · 시간은 _Budget(MATCH_OCC_MAX · MATCH_SECONDS)과 MATCH_OCC_PER_NEEDLE 로 막는다: 어떤 입력이든 1초 안쪽, 넘으면 거기까지.
    The keys of the candidate files mentioned in the texts (a mentioned folder brings every file below it); cands = {folded key:
    original path}.
    - Multi-segment paths (a/양식.md, 자료/sub, 자료/, a path without its extension) are matched by walking the folder tree only from
      where 'a top-level folder name + /' follows a boundary (each node looks its children up by name length); no whole-text
      search per folder prefix.
    - Single-name needles are searched only when their 4-character head follows some boundary in the text, and matches only begin
      after a boundary (overlaps inside a word are skipped).
    - A kept match inside a longer kept match is dropped (주간보고_템플릿 inside 주간보고_템플릿(최종).pdf, 양식.md inside a/양식.md).
    - Work and time are capped by _Budget (MATCH_OCC_MAX, MATCH_SECONDS) and MATCH_OCC_PER_NEEDLE: any input stays under a second;
      past the caps, only what was found so far."""
    if not texts or not cands:
        return set()
    budget = _Budget()
    tree = _Tree(cands)
    tops = sorted(tree.node("")[2])
    names = _name_needles(cands)
    kept_groups: dict = {}     # id → frozenset(대상): 남은 맞춤의 대상 무리 / target groups of the matches that stay
    kept_one: set = set()      # 남은 맞춤의 대상 하나 / single targets of the matches that stay
    for t in _text_variants(texts):
        if budget.over:
            break
        starts = _starts(t)
        zones = _url_zones(t)
        heads4 = {t[s:s + 4] for s in starts}
        heads = {4: heads4, 3: {h[:3] for h in heads4}, 2: {h[:2] for h in heads4}}
        spans: dict = {}       # (시작, 끝) → [frozenset(대상) 또는 대상 하나] / (start, end) → target groups or single targets

        def head_ok(x: str) -> bool:
            return len(x) >= 2 and x[:4] in heads[min(len(x), 4)]

        def finds(x: str):
            """x 가 경계 뒤에서 시작하는 자리(일을 센다, 바늘마다 MATCH_OCC_PER_NEEDLE 까지) / positions of x right after a boundary"""
            i = t.find(x)
            seen = 0
            while i >= 0 and budget.tick():
                k = bisect.bisect_left(starts, i)
                if k >= len(starts):
                    return
                if starts[k] != i:   # 낱말 안: 다음 시작 자리로 / inside a word: on to the next start
                    i = t.find(x, starts[k])
                    continue
                yield i
                seen += 1
                if seen >= MATCH_OCC_PER_NEEDLE:
                    return
                i = t.find(x, i + 1)

        def walk(q: str, pos: int, s: int) -> None:
            """폴더 q 의 경로가 t[s:pos] 에 나왔다: 그 아래 이름을 이어서 맞춘다 / folder q's path appears as t[s:pos]: match the names below"""
            files, stems, dirs, lens = tree.node(q)
            for size in lens:
                if not budget.tick():
                    return
                seg = t[pos:pos + size]
                if len(seg) < size:   # 글 끝(길이는 오름차순) / end of the text (lengths ascend)
                    return
                e = pos + size
                k = files.get(seg)
                if k is not None and _right_ok(t, e, seg, "file"):
                    spans.setdefault((s, e), []).append(("f", k))
                for k in stems.get(seg, ()):
                    if _right_ok(t, e, seg, "word"):
                        spans.setdefault((s, e), []).append(("f", k))
                if seg in dirs:
                    sub = q + "/" + seg
                    if _right_ok(t, e, seg, "word"):
                        spans.setdefault((s, e), []).append(("d", sub))
                    if e < len(t) and t[e] == "/":
                        if _right_ok(t, e + 1, seg, "slash"):
                            spans.setdefault((s, e + 1), []).append(("d", sub))
                        walk(sub, e + 1, s)

        # 1) 둘 이상의 조각으로 된 경로: 뿌리 폴더 이름 + '/' 가 나온 자리에서 나무를 따라 / multi-segment paths, walked from each top + '/'
        for top in tops:
            if budget.over:
                break
            x = top + "/"
            if not head_ok(x):
                continue
            for s in finds(x):
                if _in_url(zones, s):
                    continue
                e = s + len(x)
                if _right_ok(t, e, x, "slash"):
                    spans.setdefault((s, e), []).append(("d", top))
                walk(top, e, s)
        # 2) 이름 하나로 된 바늘 / single-name needles
        for x, rule, place, groups in names:
            if budget.over:
                break
            if not head_ok(x):
                continue
            free = groups.get("free")
            other = [g for g in ("quote", "file", "folder") if g in groups]
            for s in finds(x):
                after_slash = s > 0 and t[s - 1] == "/"
                if (place == "tail" and not after_slash) or (place == "bare" and after_slash):
                    continue
                e = s + len(x)
                if not _right_ok(t, e, x, rule):
                    continue
                sat = [free] if free else []
                if other:
                    if _quoted(t, s, e):
                        sat += [groups[g] for g in other]
                    else:
                        if "file" in groups and _marked(t, e, _FILE_WORDS):
                            sat.append(groups["file"])
                        if "folder" in groups and _marked(t, e, _FOLDER_WORDS):
                            sat.append(groups["folder"])
                if sat and not _in_url(zones, s):
                    spans.setdefault((s, e), []).extend(sat)
        # 3) 더 긴 맞춤 안에 든 맞춤은 버린다 / drop matches inside a longer match
        reach = -1
        for s, e in sorted(spans, key=lambda se: (se[0], -se[1])):   # 앞에서부터, 같은 시작이면 긴 것 먼저 / by start, longer first
            if e <= reach:
                continue
            reach = e
            for g in spans[(s, e)]:
                if isinstance(g, frozenset):
                    kept_groups[id(g)] = g
                else:
                    kept_one.add(g)
    out: set = set()
    for kind, key in kept_one.union(*kept_groups.values()):
        if kind == "f":
            out.add(key)
        else:
            out.update(tree.under(key))
    return out


def suggest_files(paths, texts=None, include=()) -> list[str]:
    """F 절의 추천 규칙(순수 함수, 규칙은 여기 한 곳): 훑기(local) · POST /suggest(browser) · 3단계 agent_test 가 같이 쓴다.
    paths = 넣을 수 있는 파일의 '/' 상대 경로(거른 파일은 빼고 넘긴다), texts = {지시문 · 스킬 경로: 글}(지시문은 있는 첫 파일의 글만, 스킬은
    .ai365/skills/<이름>/SKILL.md, 각 10만 자 · 합 30만 자까지), include = 지난 판의 파일 → paths 의 원소 그대로(정렬). 쓸 수 없는 경로 ·
    거르는 규칙(제외 · 비밀 · 연결 파일 · 시험 산출물)에 걸리는 경로는 추천하지 않는다.
    The F-section suggestion rule (a pure function; the rule lives here only), shared by the scan (local), POST /suggest (browser)
    and the phase-3 agent_test. paths = the '/'-relative paths of the files that may go in (skipped files left out); texts =
    {instruction or skill path: text} (only the first existing instruction file's text; skills are .ai365/skills/<name>/SKILL.md;
    100,000 characters each, 300,000 in all); include = the last version's files → elements of paths as given (sorted). Unusable
    paths and paths a filter rule catches (excluded, secrets, the link file, test outputs) are never suggested."""
    cands: dict = {}
    for p in paths or ():
        if not isinstance(p, str):
            continue
        try:
            rel = clean_rel(p)
        except PathError:
            continue
        if skip_reason(rel) is not None:
            continue
        cands.setdefault(_fold(rel), p)
    if not cands:
        return []
    out = {p for k, p in cands.items() if k.startswith(".ai365/")}
    instr = next((k for k in _INSTR_KEYS if k in cands), None)
    if instr is not None and instr != _INSTR_KEYS[0]:
        out.add(cands[instr])   # .ai365/agent.md 가 없을 때의 대체 지시문 / the fallback instruction file
    tmap: dict = {}
    for tk, tv in dict(texts or {}).items():
        if isinstance(tk, str) and isinstance(tv, str):
            tmap.setdefault(_fold(tk.replace("\\", "/")), tv)
    chosen = [tmap[instr][:HINT_CHARS]] if instr is not None and instr in tmap else []
    skills = [k for k in sorted(cands) if _SKILL_KEY.match(k)][:HINT_SKILLS_MAX]   # 경로순 100개까지 / by path, 100 at most
    chosen += [tmap[k][:HINT_CHARS] for k in skills if k in tmap]
    used, budget = [], HINT_TOTAL_CHARS
    for x in chosen:
        if budget <= 0:
            break
        used.append(x[:budget])
        budget -= len(used[-1])
    out.update(cands[k] for k in _mentioned(cands, used))
    for x in include or ():
        if isinstance(x, str):
            k = _fold(x.replace("\\", "/"))
            while k.startswith("./"):
                k = k[2:]
            if k in cands:
                out.add(cands[k])
    return sorted(out)


def _is_dir(full: str) -> bool:
    try:
        return os.path.isdir(full)
    except (OSError, ValueError):
        return False


def walk_folder(src: str, max_files: int | None = None) -> dict:
    """서버 폴더를 거르는 규칙대로 훑는다(복사하지 않는다, 6차 F). 규칙은 copy_folder 와 같은 _dir_reason · _file_check. 순서: .ai365 →
    뿌리 파일 → 하위 폴더(이름순, 폴더마다 파일 먼저). max_files = 목록에 싣는 파일 수(거른 파일 포함, 넘으면 멈추고 capped), 항목은
    WALK_MAX 까지 → {"files": [{path, full, bytes, skip}], "dirs": [{path(끝 '/'), skip}], "walked": {들어간 폴더의 열쇠}, "capped"}
    Walk a server folder by the filter rules without copying (phase 6 F); the rules are copy_folder's _dir_reason and _file_check.
    Order: .ai365, the root files, then subfolders by name (files first in each). max_files = files listed (skipped included; past
    it the walk stops and capped is set), WALK_MAX entries at most → {"files", "dirs" (paths ending in '/'), "walked" (keys of the
    folders entered), "capped"}"""
    root = os.path.realpath(src)
    from app import agentic_exec   # 지연 임포트 / lazy import
    protected = agentic_exec.PROTECTED_FILES
    data_real = os.path.normcase(os.path.realpath(str(data_dir())))
    files: list = []
    dirs: list = []
    walked: set = set()
    st = {"seen": 0, "capped": False}

    def listing(cur: str) -> tuple[list, list]:
        try:
            names = sorted(os.listdir(cur))
        except OSError:
            return [], []
        ds, fs = [], []
        for n in names:
            (ds if _is_dir(os.path.join(cur, n)) else fs).append(n)
        return ds, fs

    def count() -> bool:
        st["seen"] += 1
        if st["seen"] > WALK_MAX:
            st["capped"] = True
        return not st["capped"]

    def take_file(cur: str, rel_dir: str, name: str) -> bool:
        rel = f"{rel_dir}/{name}" if rel_dir else name
        if rel.lower() == AGENT_JSON:   # 연결 파일은 세지도 싣지도 않는다 / the link file is neither counted nor listed
            return True
        if max_files is not None and len(files) >= max_files:
            st["capped"] = True
            return False
        if not count():
            return False
        full = os.path.join(cur, name)
        why, path, size = _file_check(name, rel, full, root, protected)
        if why != _OMIT:
            files.append({"path": path, "full": full, "bytes": int(size), "skip": why or ""})
        return True

    def take_dir(cur: str, rel_dir: str, name: str):
        if not count():
            return None
        rel = f"{rel_dir}/{name}" if rel_dir else name
        full = os.path.join(cur, name)
        why = _dir_reason(name, rel, full, root, data_real)
        if why:
            dirs.append({"path": _shown_rel(rel) + "/", "skip": why})
            return None
        walked.add(_key(rel))
        return full, rel

    def run(stack: list) -> None:
        while stack and not st["capped"]:
            cur, rel_dir = stack.pop()
            ds, fs = listing(cur)
            for n in fs:
                if not take_file(cur, rel_dir, n):
                    return
            nxt = []
            for n in ds:
                d = take_dir(cur, rel_dir, n)
                if st["capped"]:
                    return
                if d:
                    nxt.append(d)
            stack.extend(reversed(nxt))

    top_dirs, top_files = listing(root)
    for n in [x for x in top_dirs if x.lower() == ".ai365"]:   # .ai365 먼저(상한에 걸려도 지시문 · 스킬이 남게) / .ai365 first
        d = take_dir(root, "", n)
        if d:
            run([d])
    if not st["capped"]:
        for n in top_files:
            if not take_file(root, "", n):
                break
    if not st["capped"]:
        nxt = []
        for n in top_dirs:
            if n.lower() == ".ai365":
                continue
            d = take_dir(root, "", n)
            if st["capped"]:
                break
            if d:
                nxt.append(d)
        run(list(reversed(nxt)))
    return {"files": files, "dirs": dirs, "walked": walked, "capped": st["capped"]}


def _read_hint(full: str) -> str:
    """추천에 쓰는 지시문 · 스킬 글(화면과 같은 규칙: 1MB 넘는 파일은 비우고, BOM 없이 앞 8KB 에 NUL 이 있으면 이진, 10만 자까지)
    An instruction or skill text for suggestions (the screen's rules: over 1 MB is empty, a NUL in the first 8 KB without a BOM is
    binary, 100,000 characters at most)"""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        if _lsize(full) > HINT_FILE_MAX:
            return ""
        fd = os.open(full, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return ""
            head = os.read(fd, 8192)   # 이진이면 앞 8KB 만 읽고 그친다 / a binary file stops after its first 8 KB
            if not head or (not head.startswith((b"\xff\xfe", b"\xfe\xff")) and b"\x00" in head):
                return ""
            chunks, left = [head], HINT_FILE_MAX + 1 - len(head)
            while left > 0:
                b = os.read(fd, min(left, 1 << 20))
                if not b:
                    break
                chunks.append(b)
                left -= len(b)
        finally:
            os.close(fd)
    except OSError:
        return ""
    return decode_text(b"".join(chunks))[:HINT_CHARS]


def _scan(src: str) -> dict:
    """훑기 + 추천(scan_folder · bundle_suggested 의 몸통). 지시문 · 스킬 글은 suggest_files 가 쓰는 만큼만 읽는다(같은 순서 · 같은 상한:
    지시문 → 스킬 경로순 100개, 합 30만 자) / the walk plus the suggestion (the body of scan_folder and bundle_suggested); the
    instruction and skill texts are read only as far as suggest_files uses them (same order and caps: the instructions, then up to
    100 skills by path, 300,000 characters in all)"""
    w = walk_folder(src, max_files=SCAN_FILES_MAX)
    cands = [f for f in w["files"] if not f["skip"]]
    by = {}
    for f in cands:
        by.setdefault(_fold(f["path"]), f)
    instr = next((by[k] for k in _INSTR_KEYS if k in by), None)
    order = ([instr] if instr is not None else []) + [by[k] for k in sorted(by) if _SKILL_KEY.match(k)][:HINT_SKILLS_MAX]
    texts, budget = {}, HINT_TOTAL_CHARS
    for f in order:
        if budget <= 0:
            break
        texts[f["path"]] = _read_hint(f["full"])
        budget -= len(texts[f["path"]])
    sug = set(suggest_files([f["path"] for f in cands], texts, read_agent_include(src)))
    return {"walk": w, "cands": cands, "suggested": sug, "instruction": instr["path"] if instr else ""}


def read_test_result(folder) -> dict | None:
    """폴더의 .ai365/test-result.json(3단계 agent_test 가 쓴다) → {at, model, tests: [{name, passed, failed, unknown}]}. 없거나 깨졌거나
    모양이 다르면 None(이름은 대소문자 무시, 링크 · 폴더 밖 · 256KB 초과도 None). 그 모양만 남기고 나머지 키는 버린다
    The folder's .ai365/test-result.json (written by the phase-3 agent_test) → {at, model, tests: [{name, passed, failed,
    unknown}]}; None when missing, broken or shaped otherwise (case-insensitive names; links, outside paths and files over 256 KB
    give None too). Only that shape is kept; other keys are dropped"""
    if not folder:
        return None
    root = os.path.realpath(str(folder))
    cur = root
    for seg in TEST_RESULT_FILE.split("/"):
        got = _find_ci(cur, seg)
        if got is None:
            return None
        cur = os.path.join(cur, got)
    try:
        if os.path.islink(cur) or not os.path.isfile(cur) or not _inside(os.path.realpath(cur), root) or _hardlinked(cur):
            return None
        with open(cur, "rb") as f:
            raw = f.read(TEST_RESULT_MAX + 1)
    except OSError:
        return None
    if len(raw) > TEST_RESULT_MAX:
        return None
    try:
        obj = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    return normalize_test_result(obj)


def _clean_text(s: str, cap: int) -> str:
    """응답에 싣는 글: 짝 없는 서로게이트 · 제어 문자는 '?' 로(JSON 응답이 깨지지 않게, 한 줄로) / text for an answer: lone surrogates and
    control characters become '?' (so the JSON answer never breaks, and it stays one line)"""
    return re.sub(r"[\x00-\x1f\x7f]", "?", _SURROGATE.sub("?", s))[:cap]


def normalize_test_result(obj) -> dict | None:
    """시험 결과 모양 맞추기: tests 의 항목은 이름(글)과 0 이상의 정수 passed · failed · unknown(빠지면 0)일 때만, 50개까지. 남는 것이 없으면
    None / shape a test result: test entries need a string name and non-negative integer passed, failed and unknown (missing is
    0), 50 at most; None when nothing is left"""
    if not isinstance(obj, dict) or not isinstance(obj.get("tests"), list):
        return None
    tests = []
    for t in obj["tests"]:
        if len(tests) >= TEST_RESULT_TESTS:
            break
        if not isinstance(t, dict) or not isinstance(t.get("name"), str):
            continue
        nums = [t.get(k, 0) for k in ("passed", "failed", "unknown")]
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in nums):
            continue
        tests.append({"name": _clean_text(t["name"], 200), "passed": nums[0], "failed": nums[1], "unknown": nums[2]})
    if not tests:
        return None
    at, model = obj.get("at"), obj.get("model")
    return {"at": _clean_text(at, 40) if isinstance(at, str) else "", "model": _clean_text(model, 80) if isinstance(model, str) else "",
            "tests": tests}


DEF_HASH_BYTES = 1024 * 1024     # 정의 해시에 읽는 파일 하나 / bytes read per file for the definition hash


def _skill_files(root: str) -> list[str]:
    """폴더의 .ai365/skills/<이름>/SKILL.md 상대 경로들(대소문자 무시, 이름순) / the skill files' relative paths (case-insensitive)"""
    out: list[str] = []
    a = _find_ci(root, ".ai365")
    s = _find_ci(os.path.join(root, a), "skills") if a else None
    if not a or not s:
        return out
    base = os.path.join(root, a, s)
    try:
        names = sorted(os.listdir(base), key=str.lower)
    except OSError:
        return out
    for n in names:
        d = os.path.join(base, n)
        if os.path.islink(d) or not os.path.isdir(d):
            continue
        f = _find_ci(d, "SKILL.md")
        if f:
            out.append(f"{a}/{s}/{n}/{f}")
    return out


def definition_hash(folder) -> str:
    """에이전트 정의(지시문 instruction_file + .ai365/skills/*/SKILL.md)의 해시(재검토 fix3 M9: 시험 결과가 지금 정의로 돈 것인지 견준다).
    글은 BOM · 줄끝을 맞춰 견준다(묶음 사본과 원본이 같은 값) / the agent definition's hash (the instruction file plus the skills'
    SKILL.md; re-review fix3 M9: was the test result produced by the current definition); BOM and line ends are normalised so a
    bundle copy and its original agree"""
    root = os.path.realpath(str(folder))
    rels = [r for r in [instruction_file(root)] if r] + _skill_files(root)
    h = hashlib.sha256()
    for rel in rels:
        p = os.path.join(root, *rel.split("/"))
        try:
            if os.path.islink(p) or not _inside(os.path.realpath(p), root):
                continue
            with open(p, "rb") as f:
                data = f.read(DEF_HASH_BYTES)
        except OSError:
            continue
        text = decode_text(data).lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        h.update(rel.lower().encode("utf-8") + b"\0" + text.encode("utf-8", "surrogatepass") + b"\0")
    return h.hexdigest()[:16]


def tests_hash(tests) -> str:
    """시험 정의(agentic_agent_test.parse_tests 결과) 전체의 해시 / the hash of the whole parsed test definition"""
    return hashlib.sha256(json.dumps(tests, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def test_def_hash(instructions_hash: str, test: dict) -> str:
    """시험 하나의 정의 해시(지시문 해시 + 그 시험의 name · prompt · files · expect) / one test's definition hash"""
    body = json.dumps({k: (test or {}).get(k) for k in ("name", "prompt", "files", "expect")}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256((str(instructions_hash or "") + "\n" + body).encode("utf-8")).hexdigest()[:16]


def test_result_stale(folder) -> bool | None:
    """서버 폴더의 시험 결과가 지금 정의와 어긋나는가(재검토 fix3 M9): 지금 tests.json 의 시험마다 결과 파일에 같은 이름 · 같은 정의 해시의
    항목이 있어야 한다(지시문을 고쳤거나, 기준 · 이름을 바꿨거나, 돌리지 않은 시험이 있거나, 해시가 없는 옛 결과면 True). 결과 파일이 없으면 None
    Is the server folder's test result out of step with the current definition (re-review fix3 M9)? Every test now in tests.json
    needs an entry with the same name and definition hash (True after an instruction edit, changed expectations or names, an unrun
    test, or an old result without hashes); None without a result file"""
    if not folder:
        return None
    root = os.path.realpath(str(folder))
    cur = root
    for seg in TEST_RESULT_FILE.split("/"):
        got = _find_ci(cur, seg)
        if got is None:
            return None
        cur = os.path.join(cur, got)
    try:
        if os.path.islink(cur) or not os.path.isfile(cur) or not _inside(os.path.realpath(cur), root):
            return None
        with open(cur, "rb") as f:
            obj = json.loads(f.read(TEST_RESULT_MAX + 1).decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return True
    entries = {str(t.get("name")).lower(): t for t in (obj.get("tests") or []) if isinstance(t, dict)} if isinstance(obj, dict) else {}
    a = _find_ci(root, ".ai365")
    tp = _find_ci(os.path.join(root, a), "tests.json") if a else None
    if not tp:
        return True   # 시험 정의가 없어졌다 / the test definition is gone
    try:
        from app import agentic_agent_test   # 지연 임포트(같은 tests.json 해석) / lazy import, the same tests.json parsing
        p = os.path.join(root, a, tp)
        if os.path.islink(p) or not _inside(os.path.realpath(p), root):
            return True
        with open(p, "rb") as f:
            tests = agentic_agent_test.parse_tests(f.read(agentic_agent_test.TESTS_JSON_MAX + 1).decode("utf-8-sig"))
    except Exception:  # noqa: BLE001 (시험 정의를 읽지 못하면 견줄 수 없다 = 어긋남 / unreadable tests cannot match)
        return True
    ih = definition_hash(root)
    return any(str((entries.get(t["name"].lower()) or {}).get("hash") or "") != test_def_hash(ih, t) for t in tests)


def limits() -> dict:
    """묶음 한도(scan 응답의 limits, 화면이 고르는 동안 센다) / the bundle limits (the scan answer's limits; the screen counts while choosing)"""
    return {"max_files": FILES_MAX, "max_bytes": TOTAL_MAX_BYTES, "max_file_bytes": FILE_MAX_BYTES}


def scan_folder(src: str) -> dict:
    """서버 폴더(local 세션) 훑기 = POST /api/agents/scan 의 몸통(복사하지 않는다) → {files: [{path, bytes, skip, suggested}], warnings,
    test_result, suggested}. files 는 경로순(대소문자 무시), 통째로 거른 폴더는 끝이 '/' 인 한 줄(bytes 0), 연결 파일은 싣지 않는다.
    warnings = 지시문 파일이 없으면 한 줄 · 2,000개 상한에 닿으면 한 줄
    Scan a server folder (local session), the body of POST /api/agents/scan (no copying) → {files: [{path, bytes, skip,
    suggested}], warnings, test_result, suggested}. files are by path (case-insensitive); a folder skipped as a whole is one row
    ending in '/' (bytes 0); the link file is not listed. warnings: one line without an instruction file, one at the 2,000 cap"""
    sc = _scan(src)
    w, sug = sc["walk"], sc["suggested"]
    rows = [{"path": f["path"], "bytes": f["bytes"], "skip": f["skip"], "suggested": bool(not f["skip"] and f["path"] in sug)}
            for f in w["files"]]
    rows += [{"path": d["path"], "bytes": 0, "skip": d["skip"], "suggested": False} for d in w["dirs"]]
    rows.sort(key=lambda r: (r["path"].lower(), r["path"]))
    warnings = []
    if not sc["instruction"]:
        warnings.append(NO_INSTRUCTIONS)
    if w["capped"]:
        warnings.append(SCAN_CAPPED)
    tr = read_test_result(src)
    # 재검토 fix3 M9: 결과가 지금 정의로 돈 것인지 확인되지 않으면 경고 한 줄(test_result 모양은 화면 계약 그대로 둔다)
    # Re-review fix3 M9: one warning when the result cannot be tied to the current definition (test_result keeps the screen shape)
    if tr is not None and test_result_stale(src):
        warnings.append(TEST_STALE)
    return {"files": rows, "warnings": warnings, "test_result": tr, "suggested": sorted(sug)}


def _prio(rel: str) -> tuple:
    """복사 순서: 지시문(.ai365/agent.md → AGENTS.md → AI365.md) → .ai365/ → 나머지(경로순). 한도에 걸려도 지시문이 남게(화면과 같은 순서)
    The copy order: instructions, then .ai365/, then the rest by path, so the instructions survive the caps (the screen's order)"""
    low = rel.lower()
    if low in _INSTR_KEYS:
        return (_INSTR_KEYS.index(low), low)
    return (3 if low.startswith(".ai365/") else 4, low)


def plan_include(src: str, include) -> dict:
    """고른 목록(include)을 서버 폴더에 맞춰 본다(복사하지 않는다, 6차 F) → {"pick": [walk 항목 꼴], "dropped": [{path, reason}]}.
    폴더 전체를 훑지 않고 고른 경로마다 뿌리에서 한 조각씩 찾아 내려간다(폴더 조각은 _dir_reason, 파일은 _file_check: 훑기와 같은 규칙,
    이름은 실제 대소문자로). 거절(IncludeError → API 422, 한 줄): 목록이 아님 · 글이 아닌 항목 · 비었음 · FILES_MAX 초과 · 쓸 수 없는
    경로(.. · 절대 경로 · 드라이브 · UNC · 역슬래시 …) · 거르는 규칙(제외 · 비밀 · 연결 파일 · 시험 산출물 · 서버 데이터 폴더) · 링크 · 정션 ·
    하드 링크 · 폴더 밖 · 폴더 경로. 그사이 바뀐 것(없어짐 · 5MB 초과 · 읽지 못함)은 dropped(묶음의 skipped 와 warnings 한 줄). 같은
    파일(대소문자 무시)은 한 번.
    Check the chosen list against the server folder (no copying, phase 6 F) → {"pick": [walk-shaped entries], "dropped": [{path,
    reason}]}. No full walk: each chosen path is resolved one segment at a time from the root (folders through _dir_reason, the
    file through _file_check: the scan's rules, with the real letter case). Refused (IncludeError → 422 at the API, one line): not
    a list, non-string entries, empty, past FILES_MAX, unusable paths (.., absolute, drives, UNC, backslashes …), the filter rules
    (excluded, secrets, the link file, test outputs, the server data folder), links, junctions, hard links, anything outside and
    folder paths. What changed meanwhile (gone, over 5 MB, unreadable) is dropped (the bundle's skipped plus one warnings line). The
    same file (case-insensitive) counts once."""
    if not isinstance(include, list):
        raise IncludeError(INCLUDE_SHAPE)
    rels, seen = [], set()
    for raw in include:
        if not isinstance(raw, str):
            raise IncludeError(INCLUDE_SHAPE)
        try:
            rel = clean_rel(raw)
        except PathError as e:
            raise IncludeError(_clean_text(f"고른 파일의 경로가 올바르지 않습니다({e}): {raw[:80]}", 300)) from e
        why = skip_reason(rel)
        if why:
            raise IncludeError(f"넣을 수 없는 파일입니다({why}): {rel}")
        k = _key(rel)
        if k not in seen:
            seen.add(k)
            rels.append(rel)
    if not rels:
        raise IncludeError(INCLUDE_EMPTY)
    if len(rels) > FILES_MAX:
        raise IncludeError(f"파일이 너무 많습니다({len(rels)}개, {FILES_MAX}개까지)")
    root = os.path.realpath(src)
    from app import agentic_exec   # 지연 임포트 / lazy import
    protected = agentic_exec.PROTECTED_FILES
    data_real = os.path.normcase(os.path.realpath(str(data_dir())))
    listings: dict = {}

    def real_name(folder: str, seg: str) -> str | None:
        """폴더 안의 실제 이름(같으면 그대로, 아니면 대소문자 무시) / the real name in a folder (exact first, else case-insensitive)"""
        got = listings.get(folder)
        if got is None:
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                names = []
            low: dict = {}
            for n in names:
                low.setdefault(n.lower(), n)
            got = listings[folder] = (set(names), low)
        return seg if seg in got[0] else got[1].get(seg.lower())

    pick, dropped = [], []
    for rel in rels:
        segs = rel.split("/")
        cur, real = root, []
        gone = False
        for seg in segs[:-1]:
            got = real_name(cur, seg)
            full = os.path.join(cur, got) if got is not None else ""
            if got is None or not _is_dir(full):   # 없거나 폴더 자리에 파일 / missing, or a file where a folder should be
                gone = True
                break
            why = _dir_reason(got, "/".join(real + [got]), full, root, data_real)
            if why:
                raise IncludeError(f"넣을 수 없는 파일입니다({why}): {rel}")
            real.append(got)
            cur = full
        got = None if gone else real_name(cur, segs[-1])
        if got is None:
            dropped.append({"path": rel, "reason": REASON_MISSING})
            continue
        full, path = os.path.join(cur, got), "/".join(real + [got])
        if _is_dir(full):
            why = _dir_reason(got, path, full, root, data_real)
            raise IncludeError(f"넣을 수 없는 파일입니다({why}): {rel}" if why else f"폴더는 넣을 수 없습니다. 파일 경로를 고르세요: {rel}")
        why, path, size = _file_check(got, path, full, root, protected)
        if why == _OMIT:
            raise IncludeError(f"넣을 수 없는 파일입니다({REASON_LINKFILE}): {rel}")
        if why in (REASON_BIG, REASON_UNREADABLE):   # 그사이 커졌거나 읽을 수 없게 됐다 / grew or became unreadable meanwhile
            dropped.append({"path": path, "reason": why})
            continue
        if why:
            raise IncludeError(_clean_text(f"넣을 수 없는 파일입니다({why}): {path}", 300))
        pick.append({"path": path, "full": full, "bytes": int(size), "skip": ""})
    pick.sort(key=lambda f: _prio(f["path"]))
    return {"pick": pick, "dropped": dropped}


def _copy_entries(entries: list, dst_root: Path, root: str) -> tuple[dict, int, list]:
    """walk 항목을 dst_root 로 복사(파일 수 · 전체 크기 한도, 복사 직전에 링크 · 폴더 밖 · 사라짐을 다시 본다) → (files meta, 바이트, 거른 줄)
    Copy walk entries into dst_root (file-count and total caps; links, outside paths and vanished files re-checked right before)
    → (files meta, bytes, skipped rows)"""
    files: dict = {}
    total = 0
    rows: list = []
    for f in entries:
        rel, full = f["path"], f["full"]
        if len(files) >= FILES_MAX:
            rows.append({"path": rel, "reason": REASON_COUNT})
            continue
        if not os.path.lexists(full):
            rows.append({"path": rel, "reason": REASON_MISSING})
            continue
        if os.path.islink(full) or not _under(_real_nc(full), root) or _hardlinked(full):
            rows.append({"path": rel, "reason": REASON_LINK})
            continue
        if total + _lsize(full) > TOTAL_MAX_BYTES:
            rows.append({"path": rel, "reason": REASON_TOTAL})
            continue
        n, why = _copy_one(full, rel, dst_root, total)
        if why:
            rows.append({"path": rel, "reason": why})
            continue
        files[_key(rel)] = {"path": rel, "bytes": n}
        total += n
    return files, total, rows


def copy_include(bundle_id: str, src: str, plan: dict) -> tuple[dict, int]:
    """고른 파일만 임시 묶음으로(plan_include 의 결과) → (갱신한 meta, 넣지 못한 수). meta.include = 넣은 파일(정렬, 써 보기 · 배포 뒤
    .ai365/agent.json 에 적는다), skipped = 고른 것 가운데 넣지 못한 것(이유와 함께)
    Copy only the chosen files into the staging bundle (plan_include's result) → (updated meta, how many did not go in).
    meta.include = the files that went in (sorted; written into .ai365/agent.json after preview or deploy); skipped = the chosen
    files that did not go in, with reasons"""
    meta = _read_meta(bundle_id) or {}
    files, total, rows = _copy_entries(plan["pick"], staging_files_dir(bundle_id), os.path.realpath(src))
    lost = list(plan.get("dropped") or []) + rows
    skipped: list = []
    extra: dict = {}
    for r in lost:
        _add_skip(skipped, r["path"], r["reason"], extra)
    meta.update(files=files, bytes=total, skipped=_finish_skipped(skipped, extra),
                include=sorted(v["path"] for v in files.values()))
    _write_meta(bundle_id, meta)
    return meta, len(lost)


def bundle_suggested(src: str, dst) -> dict:
    """3단계 agent_test 의 묶음: 지금 서버 폴더에서 추천 규칙(suggest_files)으로 고른 파일을 dst 폴더로 복사한다(묶음과 같은 거르기 ·
    한도 · 순서) → {"included": [경로], "skipped": [{path, reason}], "bytes": n, "warnings": [...]}. dst 는 새로 만든 빈 폴더를 준다.
    브라우저 세션이면 화면 실행기로 훑은 경로(skip_reason 이 None 이고 5MB 이하)와 지시문 · 스킬 글로 suggest_files 를 직접 부른다
    The phase-3 agent_test bundle: copy the files the suggestion rule picks in this server folder now into dst (the bundle's
    filters, caps and order) → {"included", "skipped", "bytes", "warnings"}; pass a fresh empty dst. Browser sessions call
    suggest_files directly with the paths walked through the screen's runner (skip_reason None, 5 MB at most) and the texts"""
    sc = _scan(src)
    entries = sorted((f for f in sc["cands"] if f["path"] in sc["suggested"]), key=lambda f: _prio(f["path"]))
    dst_root = Path(dst)
    dst_root.mkdir(parents=True, exist_ok=True)
    files, total, rows = _copy_entries(entries, dst_root, os.path.realpath(src))
    warnings = []
    if not sc["instruction"]:
        warnings.append(NO_INSTRUCTIONS)
    if sc["walk"]["capped"]:
        warnings.append(SCAN_CAPPED)
    return {"included": sorted(v["path"] for v in files.values()), "skipped": rows, "bytes": total, "warnings": warnings}


def _skip_parts(_dir, names) -> set:
    """복사에서 뺄 이름: 올리기 도중 남은 임시 파일(.upload-….part) / names left out of a copy: upload temp files"""
    return {n for n in names if _PART_RE.match(n)}


def check_limits(path: Path) -> tuple[int, int]:
    """디스크 기준 한도 검사(수정 라운드 R4): 파일 하나 5MB · 전체 30MB · 300개를 넘으면 BundleLimitError → (파일 수, 바이트). 올리기 임시
    파일은 세지 않는다 / the on-disk limit check (fix round R4): 5 MB per file, 30 MB in all, 300 files → (files, bytes); upload temp
    files are not counted"""
    n = total = 0
    if not path.is_dir():
        return 0, 0
    for cur, _dirs, names in os.walk(path):
        for name in names:
            if _PART_RE.match(name):
                continue
            try:
                size = os.lstat(os.path.join(cur, name)).st_size
            except OSError:
                continue
            n += 1
            total += size
            if size > FILE_MAX_BYTES or n > FILES_MAX or total > TOTAL_MAX_BYTES:
                raise BundleLimitError(f"묶음이 한도(파일 하나 5MB · 전체 30MB · {FILES_MAX}개)를 넘었습니다. 다시 묶어 주세요")
    return n, total


def _copy_bundle(src: Path, dst: Path) -> None:
    """임시 묶음 files → 판 폴더. 임시 이름으로 복사한 뒤, 옛 폴더가 있으면 먼저 이름을 바꿔 치우고(지우다 마는 일 없이) 새 폴더를 넣은 뒤
    옛 것을 지운다(수정 라운드 R8: 도는 대화 · 백신이 쥔 파일 때문에 rmtree 가 반쯤 지운 판이 남지 않게). 바꾸기는 Windows 공유 위반에 짧게
    다시 시도하고, 그래도 안 되면 옛 판을 그대로 두고 OSError. 원본이 없으면 FileNotFoundError(빈 판을 만들지 않는다, 적대 검토 4번).
    Staging files → the version folder: copy under a temp name, move an existing old folder aside by renaming (never half
    deleted), put the new one in place, then delete the old one (fix round R8: a file held by a running chat or antivirus can no
    longer leave a half-deleted version behind). Renames retry briefly on Windows sharing violations; when they still fail the old
    version stays as it was and OSError rises. A missing source raises FileNotFoundError (never an empty version)."""
    if not src.is_dir():
        raise FileNotFoundError("staging bundle is gone")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.parent / f"files.tmp-{secrets.token_hex(4)}"
    old = dst.parent / f"files.old-{secrets.token_hex(4)}"
    try:
        shutil.copytree(src, tmp, symlinks=False, ignore=_skip_parts)
        if dst.exists():
            retry_replace(dst, old)        # 옛 판을 통째로 옆으로(실패하면 옛 판 그대로) / the old version aside, intact on failure
            try:
                retry_replace(tmp, dst)
            except OSError:
                retry_replace(old, dst)    # 새 판을 못 넣으면 옛 판을 되돌린다 / put the old version back
                raise
        else:
            retry_replace(tmp, dst)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)   # 쥔 파일이 있으면 남는다(다음 정리 때) / left while a file is held


def write_version(agent_id: str, n: int, bundle_id: str, manifest: dict, note: str = "") -> dict:
    """판 n 을 만든다(있으면 덮어쓴다: n = 0 써 보기). 임시 묶음의 디스크 한도를 다시 본 뒤(R4) files 를 복사하고 행을 쓴다 → 판
    Write version n (overwriting it: n = 0, the preview): re-check the staging folder's limits on disk (R4), copy the files and
    write the row → the version"""
    return write_version_from(agent_id, n, staging_files_dir(bundle_id), manifest, note)


def write_version_from(agent_id: str, n: int, src: Path, manifest: dict, note: str = "") -> dict:
    """판 n 을 폴더 src 에서 만든다(write_version 의 본체, 예시 에이전트 시드도 쓴다, 2026-12-27): 디스크 한도 → 복사 → 행
    Write version n from the folder src (write_version's body; the sample-agent seed uses it too, 2026-12-27): limits, copy, row"""
    dst = bundle_dir(agent_id, n)
    check_limits(Path(src))
    _copy_bundle(Path(src), dst)
    files, total = bundle_stats(dst)
    token = secrets.token_hex(8)
    with db._conn() as conn:
        conn.execute("INSERT INTO agent_versions(agent_id, n, manifest, note, files, bytes, created, token) "
                     "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(agent_id, n) DO UPDATE SET manifest=excluded.manifest, "
                     "note=excluded.note, files=excluded.files, bytes=excluded.bytes, created=excluded.created, "
                     "token=excluded.token",
                     (agent_id, int(n), json.dumps(manifest, ensure_ascii=False), str(note or "")[:NOTE_MAX], files, total,
                      _now(), token))
    return get_version(agent_id, n)


def next_version_number(agent_id: str) -> int:
    with db._conn() as conn:
        row = conn.execute("SELECT COALESCE(MAX(n), 0) AS m FROM agent_versions WHERE agent_id=? AND n>0",
                           (agent_id,)).fetchone()
    return int(row["m"] or 0) + 1


# ────────────────────────────────────────────────────────
# manifest(B 절) / manifest (section B)
# ────────────────────────────────────────────────────────

def _one_line(v) -> str:
    return re.sub(r"\s+", " ", v).strip()


def _string(raw, key: str, strict: bool, *, multiline: bool = False) -> str:
    v = raw.get(key, "")
    if v is None:
        v = ""
    if not isinstance(v, str):
        if strict:
            raise ManifestError(f"{key} 는 글이어야 합니다")
        v = str(v)
    if multiline:
        return v.replace("\r\n", "\n").replace("\r", "\n").strip()
    return _one_line(v)


def _bool(tools: dict, key: str, strict: bool) -> bool:
    v = tools.get(key, False)
    if v is None:
        return False
    if not isinstance(v, bool):
        if strict:
            raise ManifestError(f"tools.{key} 는 true 또는 false 입니다")
        return bool(v)
    return v


def _connectors(raw, owner: str, strict: bool) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        if strict:
            raise ManifestError("tools.connectors 는 목록이어야 합니다")
        return []
    ids: list[str] = []
    for c in raw:
        if not isinstance(c, str):
            if strict:
                raise ManifestError("tools.connectors 의 항목은 글(id)이어야 합니다")
            continue
        cid = c.strip()
        if cid and cid not in ids:
            ids.append(cid)
    if len(ids) > CONNECTORS_MAX:
        if strict:
            raise ManifestError(f"연결 도구는 {CONNECTORS_MAX}개까지입니다")
        ids = ids[:CONNECTORS_MAX]
    if not ids:
        return []
    from app import agentic_mcp, agentic_tools   # 지연 임포트 / lazy imports
    allowed = agentic_tools.allowed_connector_ids(owner)
    out = []
    for cid in ids:
        ok = agentic_mcp.get(cid) is not None and (allowed is None or cid in allowed)
        if not ok:
            if strict:
                raise ManifestError(f"쓸 수 없는 연결 도구입니다: {cid}")
            continue
        out.append(cid)
    return out


def normalize_manifest(raw, owner: str, *, strict: bool = True, default_name: str = "") -> dict:
    """manifest 검사 · 정규화(B 절) → {name, description, buttons, tools{web, files, connectors, code}, folder, model, effort}.
    모르는 키는 버린다. strict 면 범위 밖 · 형식 오류가 ManifestError, 아니면(제안 양식) 잘라 맞춘다. 연결 도구는 켜진 MCP 커넥터이고
    owner 가 권한 축 p_conn 으로 쓸 수 있어야 한다. tools.files 가 false 면 folder = none.
    Check and normalize a manifest (section B) → {name, description, buttons, tools{web, files, connectors, code}, folder, model,
    effort}. Unknown keys are dropped; strict raises ManifestError for range or shape errors, otherwise (the suggested form) values
    are trimmed to fit. Connectors must be enabled MCP connectors the owner may use on the p_conn axis. tools.files false forces
    folder = none."""
    if not isinstance(raw, dict):
        if strict:
            raise ManifestError("manifest 는 객체여야 합니다")
        raw = {}
    from app import agentic_store   # 지연 임포트(모델 목록) / lazy import, the model list
    name = _string(raw, "name", strict)
    if strict and not 1 <= len(name) <= NAME_MAX:
        raise ManifestError(f"이름은 1~{NAME_MAX}자입니다")
    if not strict:
        name = (name or _one_line(default_name or "") or "새 에이전트")[:NAME_MAX]
    desc = _string(raw, "description", strict)
    if len(desc) > DESC_MAX:
        if strict:
            raise ManifestError(f"설명은 {DESC_MAX}자까지입니다")
        desc = desc[:DESC_MAX]
    buttons_raw = raw.get("buttons")
    if buttons_raw is None:
        buttons_raw = []
    if not isinstance(buttons_raw, list):
        if strict:
            raise ManifestError("buttons 는 목록이어야 합니다")
        buttons_raw = []
    if len(buttons_raw) > BUTTONS_MAX and strict:
        raise ManifestError(f"버튼은 {BUTTONS_MAX}개까지입니다")
    buttons = []
    for i, b in enumerate(buttons_raw, 1):
        if len(buttons) >= BUTTONS_MAX:
            break
        if not isinstance(b, dict):
            if strict:
                raise ManifestError(f"버튼 {i}: 객체여야 합니다")
            continue
        label = _string(b, "label", strict)
        prompt = _string(b, "prompt", strict, multiline=True)
        if strict:
            if not 1 <= len(label) <= LABEL_MAX:
                raise ManifestError(f"버튼 {i}: 이름은 1~{LABEL_MAX}자입니다")
            if not 1 <= len(prompt) <= PROMPT_MAX:
                raise ManifestError(f"버튼 {i}: 요청 글은 1~{PROMPT_MAX:,}자입니다")
        else:
            label, prompt = label[:LABEL_MAX], prompt[:PROMPT_MAX]
            if not label or not prompt:
                continue
        buttons.append({"label": label, "prompt": prompt})
    tools_raw = raw.get("tools")
    if tools_raw is None:
        tools_raw = {}
    if not isinstance(tools_raw, dict):
        if strict:
            raise ManifestError("tools 는 객체여야 합니다")
        tools_raw = {}
    tools = {"web": _bool(tools_raw, "web", strict), "files": _bool(tools_raw, "files", strict),
             "connectors": _connectors(tools_raw.get("connectors"), owner, strict), "code": _bool(tools_raw, "code", strict)}
    folder = raw.get("folder")
    if folder is None or folder == "":
        folder = "optional" if tools["files"] else "none"
    if not isinstance(folder, str) or folder not in FOLDERS:
        if strict:
            raise ManifestError("folder 는 none · optional · required 중 하나입니다")
        folder = "optional"
    if not tools["files"]:
        folder = "none"
    model = raw.get("model")
    if model is None:
        model = ""
    if not isinstance(model, str) or (model and model not in agentic_store.MODEL_IDS):
        if strict:
            raise ManifestError(f"model 은 비우거나 {', '.join(agentic_store.MODEL_IDS)} 중 하나입니다")
        model = ""
    effort = raw.get("effort")
    if effort is None or effort == "":
        effort = "auto"
    if isinstance(effort, str):
        effort = effort.strip().lower()
    base = model or agentic_store.get_settings()["default_model"]
    if not isinstance(effort, str) or effort not in agentic_store.EFFORTS:
        if strict:
            raise ManifestError(agentic_store.EFFORT_UNKNOWN)
        effort = "auto"
    elif not agentic_store.effort_ok(base, effort):
        if strict:
            raise ManifestError(agentic_store.EFFORT_UNSUPPORTED)
        effort = "auto"
    return {"name": name, "description": desc, "buttons": buttons, "tools": tools, "folder": folder, "model": model,
            "effort": effort}


def owner_name(owner: str) -> str:
    """만든 사람 표시 이름: '' = 관리자, 숫자 = 조직도 이름(없으면 '사용자') / the creator's display name"""
    s = str(owner or "").strip()
    if not s:
        return "관리자"
    if s.isdigit():
        try:
            from app import access   # 지연 임포트 / lazy import
            m = next((x for x in access.list_members() if str(x.get("no")) == s), None)
        except (sqlite3.Error, OSError, ValueError):
            m = None
        if m and m.get("name"):
            return str(m["name"])
    return "사용자"
