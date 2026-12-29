"""Agentic 모드 실행기(2026-10-19): 파일 읽기 · 쓰기 · 편집 · 목록 · 찾기 · 검색 · 명령 실행.

Executor 는 실행 위치를 바꿔 끼우는 인터페이스다(1차 = LocalExecutor: 이 서버 PC, 2차 이후 샌드박스 · 컴패니언).
LocalExecutor 는 허용 폴더 안에서만 일한다: 상대 경로는 세션 폴더 기준으로 절대화하고, os.path.realpath 로 심볼릭 링크 ·
정션을 푼 뒤 허용 폴더 접두사를 본다(대소문자는 os.path.normcase, 즉 Windows 규칙). 승인 카드에서 허용된 호출만
allow_outside=True 로 밖을 다룬다. 이진 파일과 10MB 넘는 파일은 읽지 않고, 이 서버의 비밀 설정 파일(.env)은 열지 않는다.
명령은 세션 폴더에서 Windows = cmd /d /s /c, 그 밖 = /bin/sh -c 로 돌린다. 시간 제한을 넘으면 프로세스 트리를 끝내고,
출력은 상한을 넘으면 앞뒤를 남기고 가운데를 생략한다. background 명령은 스레드가 끝까지 지켜보며 agentic_tasks 행을 갱신한다.
자식 프로세스 환경에서는 API 키 · 토큰 같은 비밀 변수를 뺀다(서버의 Gemini 키가 명령 출력으로 새지 않게).
저장소 내부(.git) 파일은 쓰기 · 편집을 거절한다(RefusedError, 2026-10-19 적대 검토 H1). 읽기 · 검색은 그대로.
read_rows(줄 번호 · 줄 자르기)와 compute_edit(CRLF 맞춤 · 0곳 · 여러 곳 규칙)은 모듈 함수라 내 컴퓨터 폴더 세션의
agentic_browser.BrowserExecutor 도 같은 규칙을 쓴다(2026-10-20).
6차(2026-12-27, 계약 A · B · N): 셸 고르기(AGENTIC_SHELL auto | bash | cmd, Windows auto = Git Bash 의 usr/bin/bash.exe, 없으면 cmd,
System32 의 bash.exe(WSL)는 쓰지 않는다), bash 는 명령 글을 임시 스크립트 파일(서버 임시 폴더 ai365-cmd, UTF-8 · LF)로 실행해 여러 줄 ·
따옴표 · heredoc 이 그대로 간다(끝나면 지운다), cmd 는 여러 줄 명령을 실행하지 않고 실패로 돌려준다. Windows 의 명령은 작업 개체(Job
Object)에 넣어 시간 초과 · 중단 · 끝난 뒤 남은 프로세스(손자 · '&' 로 띄운 고아)까지 끝낸다. 명령 환경(command_env)은 _child_env 에
PYTHONUTF8=1 · Git Bash PATH(mingw64/bin · usr/bin 을 앞에) · git 의 심은 저장소 막기(safe.bareRepository=explicit ·
core.fsmonitor=false)를 더하고 bash 시작 훅 변수(BASH_ENV · ENV · PROMPT_COMMAND · BASH_FUNC_* …)를 뺀다(훅 · git 내부 호출 ·
격리 실행은 종전 _child_env 그대로). 출력은 UTF-8 우선, 안 되는 줄만 cp949. 문서 읽기(read_document) · PDF 원본 · 그림 읽기 ·
바이트 쓰기(save_pdf)는 agentic_docs 를 따로 띄운 프로세스로 부른다.
"""
# Agentic mode executor (2026-10-19): read, write, edit, list, glob, grep and run commands.
# Executor is the swappable interface for where work happens (phase 1 = LocalExecutor on this server PC; sandboxes or
# a companion later). LocalExecutor works inside the allowed folders only: relative paths are made absolute against the
# session folder, os.path.realpath resolves symlinks and junctions, then the allowed-folder prefix is checked (case by
# os.path.normcase, i.e. Windows rules). Only calls approved on an approval card pass allow_outside=True. Binary files
# and files over 10 MB are not read, and this server's own secrets file (.env) is never opened.
# Commands run in the session folder via cmd /d /s /c on Windows and /bin/sh -c elsewhere; a timeout kills the process
# tree and output over the cap keeps its head and tail with the middle omitted. Background commands are watched by a
# thread that keeps the agentic_tasks row current. Secret variables (API keys, tokens) are removed from the child
# environment so the server's Gemini keys cannot leak through command output.
# Writes and edits inside a repository's .git are refused (RefusedError, adversarial review H1); reads and searches stay.
# read_rows (line numbers and slicing) and compute_edit (CRLF matching, the zero and many match rules) are module
# functions, so agentic_browser.BrowserExecutor of browser-folder sessions follows the same rules (2026-10-20).
# Phase 6 (2026-12-27, contract A, B, N): the shell is chosen (AGENTIC_SHELL auto | bash | cmd; auto on Windows = Git Bash's
# usr/bin/bash.exe, else cmd; System32's bash.exe (WSL) is never used). bash runs the command text from a temporary script
# file (the server temp folder ai365-cmd, UTF-8 with LF) so multi-line commands, quotes and heredocs arrive as written (deleted
# afterwards); cmd refuses multi-line commands with a failure. On Windows commands run inside a Job Object, so a timeout, a stop
# or the end of a command also ends what is left (grandchildren, orphans started with '&'). The command environment
# (command_env) adds PYTHONUTF8=1, the Git Bash PATH (mingw64/bin and usr/bin first) and a guard against planted git repositories
# (safe.bareRepository=explicit, core.fsmonitor=false) to _child_env and drops bash start-up hook variables (BASH_ENV, ENV,
# PROMPT_COMMAND, BASH_FUNC_* …); hooks, internal git calls and sandboxed runs keep the old _child_env. Output is decoded as
# UTF-8 first and only failing lines fall back to cp949. Document reads (read_document), PDF sources, image reads and byte
# writes (save_pdf) call agentic_docs in a separate process.

from __future__ import annotations

import codecs
import difflib
import locale
import logging
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from app import agentic_docs, agentic_store, kst
from app import settings as app_settings

logger = logging.getLogger("ai365.agentic")

MAX_FILE_BYTES = 10 * 1024 * 1024   # 읽기 · 편집 · 쓰기 상한 / read, edit and write cap
READ_MAX_CHARS = 60_000             # read 본문 상한 / read body cap
READ_DEFAULT_LINES = 2000
READ_MAX_LINES = 100_000
LINE_MAX_CHARS = 2000               # 한 줄 상한 / one line's cap
MAX_LIST = 500
MAX_GLOB = 500
SCAN_MAX = 50_000                   # 찾기 · 검색이 훑는 파일 수 상한 / files visited by glob and grep
GREP_DEFAULT = 200
GREP_MAX = 1000
GREP_LINE_CHARS = 300
GREP_FILE_BYTES = 5 * 1024 * 1024
GREP_TIME_SEC = 30.0
MAX_TIMEOUT_SEC = 600               # 앞에서 도는 명령의 시간 제한 상한 / foreground command timeout cap
BG_FLUSH_SEC = 1.0                  # background 출력을 DB 에 옮기는 간격 / how often background output reaches the DB
JOIN_SEC = 5.0
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache", ".tox"})
# 자식 환경에서 빼는 비밀 변수 이름(적대 검토 M1 로 연결 문자열 · DSN · 개인 키 · 서명 키까지) / secret names dropped from the child env
_SECRET_ENV = re.compile(r"API_?KEY|ACCESS_KEY|SECRET|TOKEN|PASSW|CREDENTIAL|CONN(?:ECTION)?_?STR|_DSN|DATABASE_URL|PRIVATE|_AUTH"
                         r"|SESSION_SECRET|SIGNING|^GEMINI_|^GOOGLE_|^TAVILY", re.IGNORECASE)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# 이 서버의 비밀 설정 파일: 허용 폴더 안이어도 읽기 · 쓰기 · 편집을 거절하고 검색에서 뺀다 / this server's secrets file
PROTECTED_FILES = {os.path.normcase(os.path.realpath(str(Path(__file__).resolve().parent.parent / ".env")))}


class ExecError(Exception):
    """사람이 읽는 실패(도구 결과로 모델에 돌려준다) / a human-readable failure, fed back to the model"""


class OutsideError(ExecError):
    """허용 폴더 밖 경로 / a path outside the allowed folders"""


class RefusedError(ExecError):
    """정책상 거절(아무것도 실행하지 않았다). 루프가 연속 거절로 센다(2026-10-19 적대 검토 L4)
    A policy refusal (nothing ran); the loop counts it toward the consecutive-refusal stop (adversarial review L4)"""


GIT_INTERNAL = "저장소 내부(.git) 파일은 도구로 고칠 수 없습니다. git 명령을 쓰세요"
# 6차(2026-12-27) / phase 6
CMD_MULTILINE = "이 서버의 셸(cmd)은 여러 줄 명령을 실행할 수 없습니다. 스크립트를 파일로 쓴 뒤 한 줄로 실행하세요"
SCRIPT_DIR = "ai365-cmd"                 # 서버 임시 폴더 아래 스크립트 폴더 / the script folder under the server temp folder
SCRIPT_PREFIX = "ai365-cmd-"
# 자식 bash 에 넘기지 않는 시작 훅 · 해석 변수(이름 앞에 BASH_FUNC_ 가 붙은 내보낸 함수도) / start-up hooks never passed to bash
BASH_HOOK_VARS = frozenset({"BASH_ENV", "ENV", "PROMPT_COMMAND", "PS0", "PS1", "PS2", "PS4", "SHELLOPTS", "BASHOPTS", "CDPATH",
                            "GLOBIGNORE", "BASH_XTRACEFD", "HISTFILE", "INPUTRC", "IFS", "BASH_COMPAT", "EXECIGNORE"})
# 명령으로 부르는 git 의 보호 설정(명령줄 설정 = 보호된 범위라 저장소가 바꿀 수 없다). 작업 폴더에 심은 맨 저장소(HEAD · config ·
# objects · refs)의 core.fsmonitor 가 'git status' 로 도는 길을 막는다(2026-12-27 실측) / git hardening for commands: command-line
# config is protected scope, so a bare repository planted in the folder (its core.fsmonitor ran on 'git status', measured) is refused
GIT_HARDEN = (("safe.bareRepository", "explicit"), ("core.fsmonitor", "false"))
# 한글 파일 이름을 글자 그대로 내놓게 한다(기본값은 "\355\225\234…" 같은 8진수로 바꿔 모델이 이름을 읽지 못한다) / print non-ASCII file
# names as they are (the default turns them into octal escapes the model cannot read)
GIT_READABLE = (("core.quotePath", "false"),)
# 훅을 끄는 훅 폴더 값. Windows 에서 "/dev/null" 은 지금 드라이브의 뿌리(C:\dev\null)로 풀려(git rev-parse --git-path 실측) 누가 그
# 폴더를 만들면 훅이 돈다 → 파일 이름에 쓸 수 없는 글자(<>)가 든 경로로 둔다(만들 수 없다, git 은 훅이 없다고 본다, 2026-12-27 실측)
# The hooks folder that switches hooks off. On Windows "/dev/null" resolves to the current drive's root (C:\dev\null, measured with
# git rev-parse --git-path), so a folder created there would run; a path with characters no file name may hold (<>) cannot exist
NO_HOOKS = "C:/<ai365-no-hooks>" if os.name == "nt" else "/dev/null"
# 승인 없이 도는 안전 목록 git 명령과 서버가 스스로 부르는 git(agentic_git)에 더하는 설정(6차 재검토, 2026-12-27 실측). 명령줄 설정이라
# 저장소 설정이 되돌릴 수 없다. 훅 끔(post-index-change 등), 안쪽 저장소를 들여다보지 않기(diff.ignoreSubmodules · status.submoduleSummary ·
# diff.submodule · submodule.recurse), 저장소가 자식 프로세스에서 이 보호 변수를 지우지 못하게(core.unsetEnvVars, Git for Windows 가
# 필터 · 훅 같은 자식을 띄우기 전에 지우는 변수 목록: 저장소 값이 GIT_CONFIG_COUNT · GIT_ALLOW_PROTOCOL 을 지웠다, 실측 → 기본값으로),
# 서명 확인 끔(log.showSignature). 사용자가 승인한 명령(git commit 등)에는 넣지 않는다: 그 훅은 사용자가 기대하는 동작이다.
# Added to safe-list git commands that run without an approval and to the server's own git calls (agentic_git) (phase 6 re-review,
# measured). Command-line config, so repository config cannot undo it: hooks off, no looking into nested repositories, the
# repository cannot strip these protective variables from child processes (core.unsetEnvVars: a repository value removed
# GIT_CONFIG_COUNT and GIT_ALLOW_PROTOCOL before filters ran, measured → the default), no signature checks. Commands the user
# approved (git commit …) keep their hooks.
GIT_STRICT = (("core.hooksPath", NO_HOOKS), ("diff.ignoreSubmodules", "all"), ("status.submoduleSummary", "false"),
              ("diff.submodule", "short"), ("submodule.recurse", "false"), ("core.unsetEnvVars", "PERL5LIB"),
              ("log.showSignature", "false"))
# 같은 자리의 환경 변수: 부분 복제의 빠진 객체를 받으러 가지 않기(GIT_NO_LAZY_FETCH, git 2.45+), 어떤 전송도 허용하지 않기(GIT_ALLOW_PROTOCOL
# 에 없는 이름 하나: 저장소의 uploadpack · core.sshCommand · core.gitProxy 가 돌지 않았다, 실측), 묻지 않기, 선택적 잠금 끔(색인을 고쳐
# 쓰지 않는다). 안쪽 저장소의 자식 git 도 이어받는다. / The matching environment: no lazy fetch of missing partial-clone objects, no
# transport at all (an allow list naming no real protocol: a repository's uploadpack, core.sshCommand and core.gitProxy never ran,
# measured), no prompts, no optional locks (the index is not rewritten). Nested child gits inherit them.
GIT_STRICT_ENV = (("GIT_NO_LAZY_FETCH", "1"), ("GIT_ALLOW_PROTOCOL", "ai365-none"), ("GIT_TERMINAL_PROMPT", "0"),
                  ("GIT_OPTIONAL_LOCKS", "0"))
DOC_MARGIN = 1000                        # 문서 글 상한 = READ_MAX_CHARS - 고지 · 안내 몫 / the doc cap leaves room for notices


def add_git_config(env: dict, pairs) -> dict:
    """env 의 명령줄 git 설정(GIT_CONFIG_COUNT · KEY_n · VALUE_n) 뒤에 pairs 를 더한다(있던 것은 그대로, 같은 env 를 돌려준다)
    Append pairs to env's command-line git config (GIT_CONFIG_COUNT, KEY_n, VALUE_n), keeping what was there; returns env"""
    try:
        n = max(0, int(env.get("GIT_CONFIG_COUNT") or 0))
    except ValueError:
        n = 0
    pairs = tuple(pairs)
    for i, (k, v) in enumerate(pairs, start=n):
        env[f"GIT_CONFIG_KEY_{i}"] = k
        env[f"GIT_CONFIG_VALUE_{i}"] = v
    env["GIT_CONFIG_COUNT"] = str(n + len(pairs))
    return env


def strict_git_env(env: dict) -> dict:
    """env + GIT_STRICT(명령줄 설정) + GIT_STRICT_ENV(환경 변수) → 같은 env / env with GIT_STRICT and GIT_STRICT_ENV added"""
    add_git_config(env, GIT_STRICT)
    for k, v in GIT_STRICT_ENV:
        env[k] = v
    return env


# ────────────────────────────────────────────────────────
# 경로 / paths
# ────────────────────────────────────────────────────────

def _clamp(v, lo: int, hi: int, default: int | None = None) -> int:
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        n = lo if default is None else default
    return max(lo, min(hi, n))


def inside(path: str, roots) -> bool:
    """path 가 roots 중 하나와 같거나 그 아래인가(realpath + normcase) / is the path one of the roots or below one"""
    try:
        p = os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return False
    for r in roots or []:
        if not r:
            continue
        try:
            root = os.path.normcase(os.path.realpath(r))
        except (OSError, ValueError):
            continue
        base = root.rstrip("\\/")
        if p == root or p == base or p.startswith(base + os.sep):
            return True
    return False


def real_target(folder: str, raw) -> str:
    """경로 → 절대 경로(상대 경로는 folder 기준) → realpath. 검사는 하지 않는다 / resolve a path without checking it"""
    s = str(raw if raw is not None else "").strip()
    if "\x00" in s:
        raise ExecError("경로가 올바르지 않습니다")
    p = os.path.realpath(folder) if not s else (s if os.path.isabs(s) else os.path.join(folder, s))
    try:
        return os.path.realpath(p)
    except (OSError, ValueError) as e:
        raise ExecError(f"경로가 올바르지 않습니다: {s}") from e


def _protected(real: str) -> bool:
    return os.path.normcase(real) in PROTECTED_FILES


def _maybe_protected(full: str) -> bool:
    """검색용 빠른 판정: 이름이 같을 때만 realpath 로 확인한다 / quick check for search, realpath only on a name match"""
    name = os.path.normcase(os.path.basename(full))
    if not any(os.path.basename(p) == name for p in PROTECTED_FILES):
        return False
    try:
        return _protected(os.path.realpath(full))
    except (OSError, ValueError):
        return False


def _guard_protected(real: str) -> None:
    if _protected(real):
        raise ExecError("이 서버의 비밀 설정 파일은 열 수 없습니다")


def in_git_dir(real: str) -> bool:
    """realpath 의 경로 구성 요소에 .git 이 있는가(<폴더>/.git/… · 하위 저장소의 …/.git/… · .git 파일 자체). Windows 는 대소문자 ·
    끝의 점 · 공백 · ':' 뒤 스트림 이름을 무시한다(.GIT · '.git.' · '.git::$DATA' 도 같은 폴더를 연다).
    Does a component of the realpath name .git (the folder's own, a nested repository's, or a .git file itself)? On
    Windows case, trailing dots and spaces and an NTFS stream suffix are ignored, since they open the same folder."""
    for part in re.split(r"[\\/]+", str(real or "")):
        name = part
        if os.name == "nt":
            name = name.split(":", 1)[0].rstrip(" .").lower()
        if name == ".git":
            return True
    return False


def _guard_git_internal(real: str) -> None:
    """저장소 내부(.git) 쓰기 · 편집 거절(적대 검토 H1: .git/config 의 filter · fsmonitor · hooks 를 고치면 체크포인트의 git add 가
    다음 턴에 명령을 돌린다). 읽기 · 검색은 막지 않는다.
    Refuse writes and edits inside a repository's .git (adversarial review H1: a changed filter, fsmonitor or hook in
    .git would make the checkpoint's git add run a command next turn). Reads and searches stay allowed."""
    if in_git_dir(real):
        raise RefusedError(GIT_INTERNAL)


def _iso(ts: float) -> str:
    return kst.from_epoch(ts).isoformat(timespec="seconds")


DENY_SCAN_MAX = 16000                    # 이보다 긴 명령은 정규식을 돌리지 않고 늘 묻는다(6차) / longer commands always ask
DENY_TOO_LONG = "(명령이 너무 길어 늘 승인을 받습니다)"


def _deny_views(cmd: str):
    """차단 정규식을 대 볼 꼴들: 그대로 · bash 식으로 벗긴 꼴(역슬래시 · 따옴표 · ${IFS}) · cmd 식으로 벗긴 꼴(^ · 큰따옴표)(6차 A).
    'r\\m -rf x' · \"'rm' -rf x\" · 'r^m' 처럼 셸이 지우는 글자로 이름을 쪼개 피하는 길을 막는다.
    The forms the deny patterns are tried on: as typed, with bash quoting removed (backslashes, quotes, ${IFS}) and with cmd
    quoting removed (^, double quotes), so names split by characters the shell strips cannot slip past (phase 6 A)"""
    yield cmd
    b = re.sub(r"\$\{?IFS\}?", " ", cmd)
    b = re.sub(r"\\(.)", r"\1", b, flags=re.DOTALL).replace("'", "").replace('"', "")
    if b != cmd:
        yield b
    c = cmd.replace("^", "").replace('"', "")
    if c not in (cmd, b):
        yield c


def matches_deny(command: str, patterns) -> str | None:
    """명령이 걸리는 첫 차단 정규식(대소문자 무시), 없으면 None. 컴파일 안 되는 정규식은 건너뛴다. 6차: 따옴표 · 역슬래시를 벗긴 꼴에도
    대 보고(_deny_views), DENY_SCAN_MAX 자를 넘으면 정규식 대신 DENY_TOO_LONG(늘 묻는다, 긴 줄에서 정규식이 느려지는 것도 막는다).
    The first denied-command pattern the command matches (case-insensitive) or None; broken patterns are skipped. Phase 6: the
    unquoted forms are tried too (_deny_views), and past DENY_SCAN_MAX characters DENY_TOO_LONG comes back instead (always
    asks, and keeps slow regexes off very long lines)."""
    cmd = str(command or "")
    if len(cmd) > DENY_SCAN_MAX:
        return DENY_TOO_LONG
    for view in _deny_views(cmd):
        for p in patterns or []:
            try:
                if re.search(str(p), view, re.IGNORECASE):
                    return str(p)
            except re.error:
                continue
    return None


# ────────────────────────────────────────────────────────
# 글자 · diff / text and diffs
# ────────────────────────────────────────────────────────

def _decode_text(data: bytes) -> tuple[str, str, bool]:
    """바이트 → (본문, 인코딩, 손실 여부). NUL 이 있으면 이진으로 보고 ExecError. UTF-8 → cp949 → 대체 문자 순.
    Bytes → (text, encoding, lossy). A NUL byte means binary (ExecError). UTF-8, then cp949, then replacement."""
    if data.startswith(codecs.BOM_UTF8):
        try:
            return data[3:].decode("utf-8"), "utf-8-sig", False
        except UnicodeDecodeError:
            return data[3:].decode("utf-8", errors="replace"), "utf-8-sig", True
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            return data.decode("utf-16"), "utf-16", False
        except UnicodeDecodeError:
            pass
    if b"\x00" in data[:8192]:
        raise ExecError("이진 파일은 읽을 수 없습니다")
    try:
        return data.decode("utf-8"), "utf-8", False
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp949"), "cp949", False
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="replace"), "utf-8", True


def _encode_text(text: str, encoding: str) -> bytes:
    if encoding == "utf-8-sig":
        return codecs.BOM_UTF8 + text.encode("utf-8")
    if encoding == "utf-16":
        return text.encode("utf-16")
    if encoding == "cp949":
        try:
            return text.encode("cp949")
        except UnicodeEncodeError as e:
            raise ExecError("이 파일의 인코딩(cp949)으로 쓸 수 없는 글자가 있습니다") from e
    return text.encode("utf-8")


def is_binary(path: str) -> bool:
    """앞 8KB 에 NUL 이 있으면 이진(UTF-16 BOM 은 글) / binary when the first 8 KB hold a NUL byte (UTF-16 BOM is text)"""
    try:
        with open(path, "rb") as f:
            head = f.read(8192)
    except OSError:
        return False
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return False
    return b"\x00" in head


def read_preview(real: str, max_bytes: int, max_chars: int) -> dict:
    """화면 미리보기용 읽기: 앞 max_bytes 만 읽고, 이진이면 binary=True(본문 없음).
    A preview read for the screen: only the first max_bytes; binary files come back as binary=True without content."""
    size = os.path.getsize(real)
    with open(real, "rb") as f:
        data = f.read(max_bytes)
    partial = size > len(data)
    text = None
    if partial and not data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) and b"\x00" not in data[:8192]:
        for k in range(4):   # 잘린 마지막 UTF-8 글자를 뺀다 / drop a cut last UTF-8 character
            try:
                text = data[:len(data) - k].decode("utf-8")
                break
            except UnicodeDecodeError:
                continue
    if text is None:
        try:
            text = _decode_text(data)[0]
        except ExecError:
            return {"binary": True, "size": size, "truncated": False}
    text = text.replace("\r\n", "\n")
    return {"binary": False, "content": text[:max_chars], "truncated": partial or len(text) > max_chars, "size": size}


def read_rows(text: str, offset, limit) -> tuple[str, int, int, int, bool]:
    """read_file 의 줄 자르기: 본문 → (줄 번호를 붙인 글, 전체 줄 수, 시작 줄, 끝 줄, 글자 상한에서 잘렸나). offset 은 1부터,
    limit 은 READ_MAX_LINES 상한, 한 줄은 LINE_MAX_CHARS, 글은 READ_MAX_CHARS 상한(상수는 부를 때 읽는다).
    read_file's slicing: text → (numbered rows, total lines, start, end, cut at the character cap). offset starts at 1,
    limit is capped at READ_MAX_LINES, one line at LINE_MAX_CHARS and the text at READ_MAX_CHARS (read at call time)."""
    lines = str(text if text is not None else "").splitlines()
    total = len(lines)
    start = _clamp(offset, 1, max(1, total + 1), default=1)
    count = _clamp(limit, 1, READ_MAX_LINES, default=READ_DEFAULT_LINES)
    rows, used, truncated = [], 0, False
    for n, line in enumerate(lines[start - 1:start - 1 + count], start):
        if len(line) > LINE_MAX_CHARS:
            line = line[:LINE_MAX_CHARS] + " …(줄이 길어 잘림)"
        row = f"{n:6d}\t{line}"
        if used + len(row) + 1 > READ_MAX_CHARS:
            truncated = True
            break
        rows.append(row)
        used += len(row) + 1
    end = start + len(rows) - 1
    return "\n".join(rows), total, start, end, truncated


def compute_edit(text: str, old_string, new_string, replace_all: bool = False) -> tuple[str, int]:
    """edit_file 의 바꾸기 규칙 → (바꾼 본문, 바꾼 곳 수). old_string 이 비었거나 new_string 과 같으면 ExecError. CRLF 본문에 LF 로
    준 글은 CRLF 로 맞춰 본 뒤 없으면 그대로 다시 본다. 0곳이면 ExecError, 여러 곳인데 replace_all 이 아니면 ExecError.
    edit_file's replacement rules → (updated text, places replaced). An empty old_string or one equal to new_string is
    an ExecError. LF strings against a CRLF text are tried as CRLF first, then as given. Zero matches is an ExecError,
    and so are several matches without replace_all."""
    old = "" if old_string is None else str(old_string)
    new = "" if new_string is None else str(new_string)
    if not old:
        raise ExecError("old_string 이 비어 있습니다")
    if old == new:
        raise ExecError("old_string 과 new_string 이 같습니다")
    o, n = old, new
    if "\r\n" in text and "\r\n" not in old:   # CRLF 파일에 LF 로 준 경우 / LF strings against a CRLF file
        o, n = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    count = text.count(o)
    if count == 0 and o != old:
        o, n = old, new
        count = text.count(o)
    if count == 0:
        raise ExecError("old_string 을 파일에서 찾지 못했습니다. read_file 로 지금 내용을 확인한 뒤 정확히 옮겨 쓰세요")
    if count > 1 and not replace_all:
        raise ExecError(f"old_string 이 {count}곳과 일치합니다. 앞뒤 줄을 더 넣어 한 곳만 맞게 하거나 replace_all=true 를 쓰세요")
    updated = text.replace(o, n) if replace_all else text.replace(o, n, 1)
    return updated, (count if replace_all else 1)


def unified_diff(label: str, old: str, new: str) -> tuple[str, int, int]:
    """unified diff(줄바꿈은 LF 로 맞춰 비교) → (본문, 더한 줄, 뺀 줄) / unified diff with LF-normalized lines → (text, added, removed)"""
    a = old.replace("\r\n", "\n").splitlines(keepends=True)
    b = new.replace("\r\n", "\n").splitlines(keepends=True)
    lines = list(difflib.unified_diff(a, b, fromfile=f"a/{label}", tofile=f"b/{label}", n=3))
    added = removed = 0
    out = []
    for i, line in enumerate(lines):
        if not line.endswith("\n"):
            line += "\n"
        if i >= 2:   # 앞 두 줄은 머리(---, +++) / the first two lines are the headers
            if line.startswith("+"):
                added += 1
            elif line.startswith("-"):
                removed += 1
        out.append(line)
    return "".join(out), added, removed


def _glob_body(pat: str) -> str:
    out, i, n = [], 0, len(pat)
    while i < n:
        c = pat[i]
        if c == "*":
            if pat.startswith("**", i):
                if pat.startswith("/", i + 2):   # '**/' = 0개 이상의 폴더 / zero or more folders
                    out.append("(?:.*/)?")
                    i += 3
                    continue
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        elif c == "[":
            j = pat.find("]", i + 1)
            if j < 0:
                out.append(re.escape(c))
            else:
                cls = pat[i + 1:j]
                if cls.startswith("!"):
                    cls = "^" + cls[1:]
                out.append("[" + cls.replace("\\", "\\\\") + "]")
                i = j + 1
                continue
        elif c == "{":
            j = pat.find("}", i + 1)
            if j < 0:
                out.append(re.escape(c))
            else:
                out.append("(?:" + "|".join(_glob_body(a) for a in pat[i + 1:j].split(",")) + ")")
                i = j + 1
                continue
        else:
            out.append(re.escape(c))
        i += 1
    return "".join(out)


def glob_regex(pattern: str) -> re.Pattern:
    """glob 패턴(**, *, ?, [...], {a,b}) → 정규식. 경로 구분자는 '/', Windows 는 대소문자 무시.
    A glob pattern → a regex over '/'-separated relative paths; case-insensitive on Windows."""
    pat = str(pattern or "").replace("\\", "/")
    try:
        return re.compile("^" + _glob_body(pat) + "$", re.IGNORECASE if os.name == "nt" else 0)
    except re.error as e:
        raise ExecError(f"pattern 이 올바르지 않습니다: {e}") from e


def _skip_dirs(pattern: str) -> frozenset:
    named = set(str(pattern or "").replace("\\", "/").split("/"))
    return frozenset(d for d in SKIP_DIRS if d not in named)


# ────────────────────────────────────────────────────────
# 명령 출력 · 프로세스 / command output and processes
# ────────────────────────────────────────────────────────

def _fallback_encoding() -> str:
    """UTF-8 이 아닐 때 쓸 인코딩: 시스템 기본이 UTF-8 이면 cp949(한국어 Windows 프로그램의 출력) / the fallback encoding"""
    enc = locale.getpreferredencoding(False) or ""
    return "cp949" if enc.lower().replace("-", "").replace("_", "") in ("", "utf8", "cp65001") else enc


def _decode_out(b: bytes) -> str:
    """명령 출력 → 글: 통째로 UTF-8 이 되면 그대로, 아니면 줄마다 UTF-8 → cp949(시스템 기본) → 대체 문자(섞인 출력도 살린다, 6차 A)
    Command output → text: UTF-8 as a whole when it decodes, else line by line UTF-8 → cp949 (system default) → replacement,
    so mixed output survives (phase 6 A)"""
    if not b:
        return ""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        pass
    alt = _fallback_encoding()
    out = []
    for line in b.split(b"\n"):
        try:
            out.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            try:
                out.append(line.decode(alt))
            except (UnicodeDecodeError, LookupError):
                out.append(line.decode("utf-8", errors="replace"))
    return "\n".join(out)


def _scrub_script(text: str, script: str | None) -> str:
    """출력 속 임시 스크립트 경로(Windows · MSYS 꼴 모두)를 'bash' 로 바꾼다: 'C:\\…\\ai365-cmd-ab12.sh: line 3: …' → 'bash: line 3: …'
    Replace the temp script path in output (Windows and MSYS forms) with 'bash', as `bash -c` would print it"""
    if not script or not text:
        return text
    name = os.path.basename(script)
    if name not in text:
        return text
    return re.sub(r"(?:[A-Za-z]:)?[^\s'\"`:]*" + re.escape(name), "bash", text)


class _Output:
    """명령 출력 모으기: 앞 · 뒤를 각각 상한까지만 들고(메모리 보호), 글자 상한을 넘으면 가운데를 생략한다.
    Collects command output: head and tail are kept up to a cap each (memory bound), and the middle is omitted when the
    text exceeds the character cap."""

    def __init__(self, max_chars: int):
        self.max_chars = max(200, int(max_chars))
        self.cap = self.max_chars * 4
        self.head = bytearray()
        self.tail = bytearray()
        self.total = 0
        self.lock = threading.Lock()

    def feed(self, chunk: bytes) -> None:
        with self.lock:
            self.total += len(chunk)
            room = self.cap - len(self.head)
            if room > 0:
                self.head += chunk[:room]
                chunk = chunk[room:]
            if chunk:
                self.tail += chunk
                if len(self.tail) > self.cap:
                    del self.tail[:len(self.tail) - self.cap]

    def text(self) -> tuple[str, bool]:
        with self.lock:
            head, tail, total = bytes(self.head), bytes(self.tail), self.total
        dropped = total - len(head) - len(tail)
        if dropped <= 0:
            s = _decode_out(head + tail)
        else:
            k = 0
            while k < min(3, len(tail)) and 0x80 <= tail[k] <= 0xBF:   # 잘린 UTF-8 이음 바이트 / cut UTF-8 continuation bytes
                k += 1
            s = _decode_out(head) + _decode_out(tail[k:])
        s = s.replace("\r\n", "\n")
        if len(s) <= self.max_chars and dropped <= 0:
            return s, False
        mark = f"\n… (출력이 길어 가운데를 생략했습니다. 전체 {total:,}바이트) …\n"
        half = max(1, (self.max_chars - len(mark)) // 2)   # 표시까지 합쳐 max_chars 안 / the marker counts toward max_chars
        return s[:half] + mark + s[-half:], True


def _pump(stream, out: _Output) -> None:
    try:
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                break
            out.feed(chunk)
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _child_env() -> dict:
    """자식 환경 = 서버 환경 - 비밀 변수(API 키 · 토큰 · 비밀번호 · GEMINI_*). Windows 는 NoDefaultCurrentDirectoryInExePath=1 을 넣어
    cmd 가 경로 없는 명령을 현재 폴더에서 먼저 찾지 않게 한다(4차 H1 보강: 에이전트가 작업 폴더에 심은 git.bat 같은 파일이 'git status' 로
    도는 길을 막는다). bash · background · 훅 · git 호출이 모두 이 환경을 쓴다(훅 명령이 폴더 안 파일이면 .\\이름 처럼 경로를 적어야 한다).
    The server environment minus secrets. On Windows NoDefaultCurrentDirectoryInExePath=1 stops cmd from looking in the current
    folder first for a command without a path (phase 4 H1 follow-up: a git.bat the agent planted in the folder no longer runs as
    'git status'). bash, background commands, hooks and git calls all use this environment (a hook running a file inside the folder
    must name it with a path such as .\\name)."""
    env = {k: v for k, v in os.environ.items() if not _SECRET_ENV.search(k)}
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if os.name == "nt":
        env["NoDefaultCurrentDirectoryInExePath"] = "1"
    return env


# ── 셸 고르기(6차 A, 2026-12-27) / choosing the shell (phase 6 A) ──
@dataclass(frozen=True)
class ShellInfo:
    """명령을 돌릴 셸. name = bash | sh | cmd, exe = 실행 파일, prefix = PATH 앞에 붙일 폴더(Git Bash 의 mingw64/bin · usr/bin),
    msys = Windows 의 MSYS(Git Bash) bash, mingw = mingw64 이 있다(MSYSTEM=MINGW64), label = 사람이 읽는 이름.
    The shell commands run in: name, the executable, folders put first on PATH (Git Bash's mingw64/bin and usr/bin), whether it is
    an MSYS bash on Windows, whether mingw64 exists, and a human label."""
    name: str
    exe: str
    prefix: tuple = ()
    msys: bool = False
    mingw: bool = False
    label: str = ""

    @property
    def family(self) -> str:
        """설정 응답의 shell 값 "bash" | "cmd"(POSIX sh 도 bash 쪽: 여러 줄 · heredoc 이 된다) / the settings value"""
        return "cmd" if self.name == "cmd" else "bash"


CMD_SHELL = ShellInfo("cmd", os.environ.get("COMSPEC") or "cmd.exe", label="Windows 명령 프롬프트(cmd)")
_SHELL: ShellInfo | None = None          # 기동 뒤 처음 쓸 때 한 번 정한다(테스트가 바꿔 끼운다) / decided once, swapped by tests
_SHELL_LOCK = threading.Lock()


def _under_windir(path: str) -> bool:
    win = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
    return inside(path, [win])


def msys_shell(path: str) -> ShellInfo | None:
    """bash.exe 경로 → MSYS(Git Bash) 셸 정보, 쓸 수 없으면 None. <뿌리>\\bin\\bash.exe(Git 의 감싸기 실행 파일)와 <뿌리>\\usr\\bin\\bash.exe
    는 둘 다 안쪽 usr\\bin\\bash.exe 를 직접 쓴다(PATH 를 우리가 정해 판정과 실행이 같게). Windows 폴더 아래 bash.exe(WSL 실행기)는 쓰지 않는다.
    A bash.exe path → MSYS (Git Bash) shell info, None when unusable. Both <root>\\bin\\bash.exe (Git's wrapper) and
    <root>\\usr\\bin\\bash.exe run the inner usr\\bin\\bash.exe directly (we set PATH, so the check and the run agree). A bash.exe under
    the Windows folder (the WSL launcher) is never used."""
    if not path:
        return None
    try:
        real = os.path.realpath(str(path))
    except (OSError, ValueError):
        return None
    if not os.path.isfile(real) or _under_windir(real) or os.path.basename(real).lower() not in ("bash.exe", "bash"):
        return None
    d = os.path.dirname(real)
    parent = os.path.dirname(d)
    root = None
    if os.path.basename(d).lower() == "bin" and os.path.basename(parent).lower() == "usr":
        root = os.path.dirname(parent)
    elif os.path.basename(d).lower() == "bin" and os.path.isfile(os.path.join(parent, "usr", "bin", "bash.exe")):
        root = parent
    exe = os.path.join(root, "usr", "bin", "bash.exe") if root else real
    if not os.path.isfile(exe):
        return None
    prefix: list[str] = []
    mingw = False
    if root:
        mg = os.path.join(root, "mingw64", "bin")
        if os.path.isdir(mg):
            prefix.append(mg)
            mingw = True
        prefix.append(os.path.join(root, "usr", "bin"))
    else:
        prefix.append(os.path.dirname(exe))
    git_like = bool(root) and any(os.path.isfile(os.path.join(root, *p)) for p in (("cmd", "git.exe"), ("mingw64", "bin", "git.exe")))
    return ShellInfo("bash", os.path.realpath(exe), tuple(os.path.realpath(p) for p in prefix), msys=True, mingw=mingw,
                     label="Git Bash" if git_like else "bash(MSYS)")


def _bash_candidates() -> list[str]:
    """Windows 의 bash 후보(차례대로): AGENTIC_BASH → git.exe 옆의 bin · usr\\bin → Program Files 의 Git / bash candidates on Windows"""
    out: list[str] = []
    configured = str(getattr(app_settings, "AGENTIC_BASH", "") or "").strip()
    if configured:
        out.append(configured)
    git = find_program("git", os.environ)
    if git:
        gd = os.path.dirname(git)
        for rel in (("..", "bin", "bash.exe"), ("..", "..", "bin", "bash.exe"), ("..", "usr", "bin", "bash.exe"),
                    ("..", "..", "usr", "bin", "bash.exe")):
            out.append(os.path.normpath(os.path.join(gd, *rel)))
    for base in (os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs") if os.environ.get("LOCALAPPDATA") else None):
        if base:
            out.append(os.path.join(base, "Git", "bin", "bash.exe"))
    out.append(r"C:\Program Files\Git\bin\bash.exe")
    return list(dict.fromkeys(out))


def detect_shell(setting: str | None = None) -> ShellInfo:
    """설정(AGENTIC_SHELL: auto | bash | cmd)에 맞는 셸을 찾는다. Windows: cmd 면 cmd, 아니면 Git Bash(없으면 cmd). 그 밖: AGENTIC_BASH →
    /bin/bash → /bin/sh(cmd 설정은 쓸 수 없어 무시한다).
    Find the shell for AGENTIC_SHELL. Windows: cmd when asked, otherwise Git Bash (cmd when missing). Elsewhere: AGENTIC_BASH →
    /bin/bash → /bin/sh (a cmd setting cannot apply and is ignored)."""
    want = str(setting if setting is not None else getattr(app_settings, "AGENTIC_SHELL", "auto") or "auto").strip().lower()
    if want not in ("auto", "bash", "cmd"):
        want = "auto"
    if os.name != "nt":
        configured = str(getattr(app_settings, "AGENTIC_BASH", "") or "").strip()
        for cand in ([configured] if configured else []) + ["/bin/bash", "/usr/bin/bash", "/bin/sh"]:
            if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
                return ShellInfo("sh" if os.path.basename(cand) in ("sh", "dash") else "bash", cand, label=cand)
        return ShellInfo("sh", "/bin/sh", label="/bin/sh")
    if want == "cmd":
        return ShellInfo("cmd", os.environ.get("COMSPEC") or "cmd.exe", label=CMD_SHELL.label)
    for cand in _bash_candidates():
        info = msys_shell(cand)
        if info is not None:
            return info
    if want == "bash":
        logger.warning("AGENTIC_SHELL=bash 이지만 Git Bash 를 찾지 못해 cmd 를 씁니다")
    return ShellInfo("cmd", os.environ.get("COMSPEC") or "cmd.exe", label=CMD_SHELL.label)


def shell_info(refresh: bool = False) -> ShellInfo:
    """지금 쓰는 셸(처음 부를 때 한 번 정한다) / the shell in use, decided on first use"""
    global _SHELL
    with _SHELL_LOCK:
        if _SHELL is None or refresh:
            _SHELL = detect_shell()
            logger.info("Agentic 명령 셸: %s (%s)", _SHELL.label, _SHELL.exe)
        return _SHELL


def command_env(shell: ShellInfo | None = None, git_strict: bool = False) -> dict:
    """bash 도구 명령의 환경 = _child_env + PYTHONUTF8=1 · PYTHONIOENCODING=utf-8 · GIT_TERMINAL_PROMPT=0 + git 보호 설정(GIT_HARDEN) −
    bash 시작 훅 변수. MSYS(Git Bash)면 PATH 앞에 mingw64/bin · usr/bin 을 붙이고 MSYSTEM=MINGW64(Git Bash 와 같은 PATH 순서).
    git_strict=True(승인 없이 도는 안전 목록 git 명령)면 GIT_STRICT(훅 끔 · 안쪽 저장소 안 보기 · 보호 변수 지키기)와 GIT_STRICT_ENV(전송 ·
    지연 받기 막기 · 선택적 잠금 끔)를 더한다(6차 재검토).
    The bash tool's environment = _child_env plus UTF-8 Python, no git terminal prompts and GIT_HARDEN, minus bash start-up hook
    variables; for MSYS (Git Bash) mingw64/bin and usr/bin go first on PATH with MSYSTEM=MINGW64 (Git Bash's own PATH order).
    git_strict=True (a safe-list git command running without an approval) adds GIT_STRICT (hooks off, no nested repositories,
    protected variables kept) and GIT_STRICT_ENV (no transport, no lazy fetch, no optional locks) (phase 6 re-review)."""
    sh = shell or shell_info()
    env = _child_env()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["GIT_TERMINAL_PROMPT"] = "0"
    for k in list(env):
        ku = k.upper()
        if ku in BASH_HOOK_VARS or ku.startswith("BASH_FUNC_"):
            env.pop(k, None)
    if sh.msys:
        key = next((k for k in env if k.upper() == "PATH"), "PATH")
        base = env.pop(key, "")
        env["PATH"] = os.pathsep.join([*sh.prefix, base]) if base else os.pathsep.join(sh.prefix)
        if sh.mingw:
            env["MSYSTEM"] = "MINGW64"
        # 로캘이 비면 ls · grep 등의 오류 문구가 한글 이름을 '?'$'\227\206'… 로 바꿔 적는다(2026-12-27 실측) → UTF-8 로캘을 준다
        # With no locale set, error messages from ls, grep and friends escape Korean names (measured): give a UTF-8 locale
        if not any(env.get(k) for k in ("LC_ALL", "LC_CTYPE", "LANG")):
            env["LANG"] = "C.UTF-8"
    add_git_config(env, (*GIT_HARDEN, *GIT_READABLE))
    if git_strict:
        strict_git_env(env)
    return env


_PY_INFO: dict = {}
_PY_LOCK = threading.Lock()


def _python_line(sh: ShellInfo, found: str, name: str, ver: str) -> str:
    import sys as _sys
    same = os.path.normcase(os.path.realpath(found)) == os.path.normcase(os.path.realpath(_sys.executable))
    whose = "이 서버를 돌리는 파이썬과 같다" if same else "서버의 .venv 와 다른 파이썬이다: 그 파이썬에 설치된 패키지만 쓸 수 있다"
    return f"{name} = {found}" + (f"(Python {ver}, {whose})." if ver else f"({whose}).")


def python_info(shell: ShellInfo | None = None) -> str:
    """명령에서 'python' 이 무엇으로 풀리는지 한 줄. 경로는 바로(파일 찾기만), 판(버전)은 처음 한 번 뒤쪽 스레드가 알아내 다음부터 붙는다
    (프롬프트를 만드는 루프 스레드를 붙잡지 않는다) / what 'python' resolves to in commands: the path at once, the version filled in
    by a background thread on first use (the prompt-building loop thread is never held)"""
    sh = shell or shell_info()
    key = (sh.name, sh.exe)
    with _PY_LOCK:
        if key in _PY_INFO:
            return _PY_INFO[key]
    env = command_env(sh)
    found, name = None, "python"
    for nm in ("python", "python3"):
        found = find_program(nm, env, shell=sh)
        if found:
            name = nm
            break
    if not found:
        line = "python = 없음(이 서버의 명령 PATH 에서 찾지 못했다)."
        with _PY_LOCK:
            _PY_INFO[key] = line
        return line
    line = _python_line(sh, found, name, "")
    with _PY_LOCK:
        _PY_INFO[key] = line

    def probe() -> None:
        try:
            r = subprocess.run([found, "-c", "import sys; print(sys.version.split()[0])"], capture_output=True, timeout=8,
                               env=env, stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)
            ver = r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            ver = ""
        if ver:
            with _PY_LOCK:
                _PY_INFO[key] = _python_line(sh, found, name, ver)
    threading.Thread(target=probe, name="ai365-python-info", daemon=True).start()
    return line


def env_line(today: str) -> str:
    """시스템 프롬프트의 [실행 환경] 줄(서버 폴더 세션) / the [실행 환경] line of the system prompt (server-folder sessions)"""
    sh = shell_info()
    if sh.name == "cmd":
        return (f"[실행 환경] 셸 = Windows 명령 프롬프트(cmd). 명령마다 새 cmd 가 작업 폴더에서 시작한다. 한 줄 명령만 실행된다(여러 줄은 "
                f"거절되니 스크립트를 파일로 쓴 뒤 한 줄로 실행한다). 명령이 띄운 프로세스는 명령이 끝나면 함께 끝난다. 오늘 = {today}")
    py = python_info(sh)
    if sh.msys:
        return (f"[실행 환경] 셸 = {sh.label}(bash, {sh.exe}). 명령마다 새 bash 가 작업 폴더에서 시작한다(cd 는 그 명령 안에서만 "
                "유지된다). 경로는 C:/Users/… 나 /c/Users/… 처럼 / 로 쓴다(역슬래시는 bash 에서 이스케이프라 지워진다). Windows 프로그램"
                "(python · node · git · where 등)을 그대로 부를 수 있다. 여러 줄 명령 · 따옴표 · heredoc(python - <<'EOF' … EOF)을 그대로 "
                "보내면 된다. 명령이 띄운 프로세스는 명령이 끝나면 함께 끝난다(계속 돌릴 것은 background=true). "
                f"{py} 출력은 UTF-8 로 읽는다. 오늘 = {today}")
    return (f"[실행 환경] 셸 = {sh.name}({sh.exe}). 명령마다 새 셸이 작업 폴더에서 시작한다(cd 는 그 명령 안에서만 유지된다). 여러 줄 "
            "명령 · 따옴표 · heredoc 을 그대로 보내면 된다. 명령이 띄운 프로세스는 명령이 끝나면 함께 끝난다(계속 돌릴 것은 "
            f"background=true). {py} 오늘 = {today}")


# ── 실제로 돌 프로그램 찾기(4차 H1 보강) / finding the program that would really run (phase 4 H1 follow-up) ──
# 셸 내장 명령: 같은 이름의 파일보다 먼저 돈다(2026-12-22 cmd 로 확인: dir · echo · type · cd · md · mkdir), 찾지 않는다
# Shell builtins run before any same-named file (checked with cmd on 2026-12-22: dir, echo, type, cd, md, mkdir); never looked up
CMD_BUILTINS = frozenset({"dir", "echo", "type", "cd", "chdir", "md", "mkdir"})
# bash 내장 명령(안전 목록에 든 것만, 대소문자까지 같을 때만 내장이다: 'ECHO' 는 PATH 에서 찾는다, 6차 A 실측)
# bash builtins on the safe list; only the exact lower-case name is a builtin ('ECHO' is looked up on PATH, phase 6 A)
BASH_BUILTINS = frozenset({"echo", "cd", "pwd", "type"})
SHELL_BUILTINS = CMD_BUILTINS if os.name == "nt" else BASH_BUILTINS   # 종전 이름(4차, 기동 OS 기준) / the phase-4 name
_DEFAULT_PATHEXT = ".COM;.EXE;.BAT;.CMD"


def shell_builtins(shell: ShellInfo | None = None) -> frozenset:
    """지금 셸의 내장 명령(안전 목록에 든 것) / the current shell's builtins that are on the safe list"""
    return CMD_BUILTINS if (shell or shell_info()).name == "cmd" else BASH_BUILTINS


def find_program(name: str, env: dict | None = None, cwd: str | None = None, include_cwd: bool = False,
                 shell: ShellInfo | None = None) -> str | None:
    """경로 없는 명령 이름 → 실제로 돌 파일의 realpath(없으면 None). PATH 를 차례로, Windows 는 PATHEXT 를 붙여 본다(이름에 PATHEXT 의
    확장자가 있으면 그 이름 그대로도). 현재 폴더는 include_cwd 일 때만 맨 앞에서 본다. PATH 의 빈 항목 · '.' · 상대 경로는 cwd 기준
    (cwd 가 없으면 건너뛴다: 서버 쪽 찾기는 서버의 현재 폴더를 보지 않는다).
    shell 이 MSYS(Git Bash)면(6차 A) bash 의 찾기에 맞춘다: 빈 항목은 버리고(MSYS 가 버린다, 실측), 후보는 이름 그대로 · .exe 에 PATHEXT ·
    .lnk 까지 더 넓게 본다(bash 가 실제로 도는 것은 이름 그대로와 .exe 뿐이지만, 앞 폴더에 무엇이든 있으면 그 자리로 보아 판정이 늘 승인 쪽).
    A bare command name → the realpath of the file that would run (None when nothing is found). PATH is walked in order, adding the
    PATHEXT extensions on Windows (and the name itself when it already carries one of them). The current folder is looked at first
    only with include_cwd. Empty, '.' and relative PATH entries count from cwd (skipped without cwd, so a server-side lookup never
    looks in the server's own current folder). With an MSYS (Git Bash) shell (phase 6 A) the lookup follows bash: empty entries
    are dropped (MSYS drops them, measured) and the candidates are widened to the bare name, .exe, PATHEXT and .lnk (bash only runs
    the bare name and .exe, but anything in an earlier folder counts, so the check always leans to asking)."""
    nm = str(name or "").strip().strip("\"'")
    if not nm or re.search(r"[\\/]", nm) or re.match(r"^[A-Za-z]:", nm):
        return None
    env = os.environ if env is None else env
    msys = bool(shell is not None and shell.msys)
    dirs: list[str] = []
    if include_cwd and cwd:
        dirs.append(cwd)
    path_value = next((v for k, v in env.items() if str(k).upper() == "PATH"), None) if isinstance(env, dict) else None
    if path_value is None:
        path_value = env.get("PATH") or env.get("Path") or os.defpath
    for d in str(path_value).split(os.pathsep):
        d = d.strip().strip('"')
        if not d and msys:
            continue
        if not d or not os.path.isabs(d):
            if cwd:
                dirs.append(os.path.join(cwd, d) if d else cwd)
            continue
        dirs.append(d)
    if os.name == "nt":
        exts = [e for e in str(env.get("PATHEXT") or _DEFAULT_PATHEXT).split(";") if e]
        has_ext = os.path.splitext(nm)[1].upper() in {e.upper() for e in exts}
        if msys:
            cands = list(dict.fromkeys([nm, nm + ".exe", *[nm + e for e in exts], nm + ".lnk"]))
        else:
            cands = ([nm] if has_ext else []) + [nm + e for e in exts]
    else:
        cands = [nm]
    seen = set()
    for d in dirs:
        key = os.path.normcase(os.path.abspath(d))
        if key in seen:
            continue
        seen.add(key)
        for c in cands:
            p = os.path.join(d, c)
            try:
                if os.path.isfile(p) and (os.name == "nt" or os.access(p, os.X_OK)):
                    return os.path.realpath(p)
            except (OSError, ValueError):
                continue
    return None


# ── Windows 작업 개체(6차 A): 명령의 모든 자손을 한 묶음으로 / Windows job objects (phase 6 A): every descendant in one group ──
_CREATE_SUSPENDED = 0x00000004
_JOB_KILL_ON_CLOSE = 0x00002000
_JOB_PROCESS_MEMORY = 0x00000100
_WIN: tuple | None = None


def _win():
    """ctypes 준비(처음 한 번) → (ctypes, kernel32, ntdll, 확장 제한 구조체) / ctypes setup, once"""
    global _WIN
    if _WIN is None:
        import ctypes
        from ctypes import wintypes as wt

        class _Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

        class _Io(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes", "WriteBytes", "OtherBytes")]

        class _Ext(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", _Basic), ("IoInfo", _Io), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wt.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
        k32.SetInformationJobObject.restype = wt.BOOL
        k32.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k32.AssignProcessToJobObject.restype = wt.BOOL
        k32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
        k32.TerminateJobObject.restype = wt.BOOL
        k32.TerminateJobObject.argtypes = [wt.HANDLE, wt.UINT]
        k32.CloseHandle.restype = wt.BOOL
        k32.CloseHandle.argtypes = [wt.HANDLE]
        nt = ctypes.WinDLL("ntdll")
        nt.NtResumeProcess.restype = ctypes.c_long
        nt.NtResumeProcess.argtypes = [wt.HANDLE]
        _WIN = (ctypes, k32, nt, _Ext)
    return _WIN


def _job_create(mem_mb: int | None = None):
    """작업 개체 하나(핸들이 닫히면 안의 프로세스를 모두 끝낸다, mem_mb 면 프로세스 하나의 메모리 상한). 실패하면 None
    One job object (closing its handle ends everything inside; mem_mb caps one process's memory); None on failure"""
    try:
        ctypes, k32, _nt, ext_t = _win()
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = ext_t()
        info.BasicLimitInformation.LimitFlags = _JOB_KILL_ON_CLOSE | (_JOB_PROCESS_MEMORY if mem_mb else 0)
        if mem_mb:
            info.ProcessMemoryLimit = int(mem_mb) * 1024 * 1024
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            return None
        return job
    except Exception:  # noqa: BLE001 (작업 개체 없이도 명령은 돈다 / commands still run without a job)
        logger.warning("작업 개체를 만들지 못함(taskkill /T 로 대신한다)", exc_info=True)
        return None


def _popen_contained(argv, cwd: str | None, env: dict, mem_mb: int | None = None, stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT) -> subprocess.Popen:
    """자손까지 한 묶음으로 프로세스 시작: Windows = 멈춘 채 만들어 작업 개체에 넣고 다시 깨운다(넣기 전에 자식을 띄우는 틈이 없다),
    그 밖 = 새 세션(프로세스 그룹). Popen 에 _ai365_job(핸들) · _ai365_lock 을 붙인다.
    Start a process with its descendants in one group: on Windows it is created suspended, put in a job object and resumed (no gap
    for children to escape), elsewhere a new session (process group). _ai365_job (handle) and _ai365_lock ride on the Popen."""
    if os.name != "nt":
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=stdin, stdout=stdout, stderr=stderr, start_new_session=True)
        proc._ai365_job = None   # type: ignore[attr-defined]
        proc._ai365_lock = threading.Lock()   # type: ignore[attr-defined]
        return proc
    job = _job_create(mem_mb)
    flags = _NO_WINDOW | (_CREATE_SUSPENDED if job else 0)
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=stdin, stdout=stdout, stderr=stderr, creationflags=flags)
    except BaseException:
        if job:
            _win()[1].CloseHandle(job)
        raise
    proc._ai365_lock = threading.Lock()   # type: ignore[attr-defined]
    proc._ai365_job = None   # type: ignore[attr-defined]
    if job:
        _ctypes, k32, nt, _ext = _win()
        assigned = bool(k32.AssignProcessToJobObject(job, int(proc._handle)))   # noqa: SLF001
        resumed = nt.NtResumeProcess(int(proc._handle)) == 0   # noqa: SLF001
        if not resumed:
            try:
                proc.kill()
            except OSError:
                pass
            k32.CloseHandle(job)
            raise OSError("프로세스를 깨우지 못했습니다")
        if assigned:
            proc._ai365_job = job   # type: ignore[attr-defined]
        else:
            logger.warning("작업 개체에 넣지 못함 pid=%s (taskkill /T 로 대신한다)", proc.pid)
            k32.CloseHandle(job)
    return proc


def _job_kill(proc: subprocess.Popen) -> bool:
    """작업 개체 안의 프로세스를 모두 끝낸다(있을 때만) → 끝냈나 / end everything in the process's job, when it has one"""
    lock = getattr(proc, "_ai365_lock", None)
    if lock is None:
        return False
    with lock:
        job = getattr(proc, "_ai365_job", None)
        if not job:
            return False
        try:
            return bool(_win()[1].TerminateJobObject(job, 1))
        except Exception:  # noqa: BLE001
            return False


def _reap(proc: subprocess.Popen) -> None:
    """주 프로세스가 끝난 뒤 남은 자손(손자 · '&' 로 띄운 고아)을 끝낸다: Windows = 작업 개체, 그 밖 = 프로세스 그룹
    After the main process ends, end what it left behind (grandchildren, orphans started with '&'): the job or the process group"""
    if os.name == "nt":
        _job_kill(proc)
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def _release(proc: subprocess.Popen) -> None:
    """작업 개체 핸들을 닫고(남은 것이 있으면 함께 끝난다) 임시 스크립트를 지운다 / close the job handle and delete the temp script"""
    lock = getattr(proc, "_ai365_lock", None)
    if lock is not None:
        with lock:
            job = getattr(proc, "_ai365_job", None)
            proc._ai365_job = None   # type: ignore[attr-defined]
            if job:
                try:
                    _win()[1].CloseHandle(job)
                except Exception:  # noqa: BLE001
                    pass
    script = getattr(proc, "_ai365_script", None)
    if script:
        _unlink(script)
        proc._ai365_script = None   # type: ignore[attr-defined]


def _unlink(path: str) -> None:
    for _ in range(5):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.05)   # Windows: 막 끝난 프로세스가 아직 쥐고 있을 수 있다 / a just-ended process may still hold it
    logger.warning("임시 스크립트를 지우지 못함: %s", os.path.basename(path))


def _script_dir() -> str:
    d = os.path.join(tempfile.gettempdir(), SCRIPT_DIR)
    os.makedirs(d, exist_ok=True)
    return d


def write_script(command: str) -> str:
    """명령 글 → 임시 스크립트 파일(서버 임시 폴더, UTF-8, 줄끝 LF, 마지막 줄바꿈) → 경로 / the command as a temp script file"""
    text = str(command).replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    fd, path = tempfile.mkstemp(prefix=SCRIPT_PREFIX, suffix=".sh", dir=_script_dir())
    with os.fdopen(fd, "wb") as f:
        f.write(text.encode("utf-8"))
    return path


def _spawn(command: str, cwd: str, shell: ShellInfo | None = None, git_strict: bool = False) -> subprocess.Popen:
    """명령 시작(6차 A): bash · sh = 명령 글을 임시 스크립트로 써서 [셸, --noprofile, --norc, 스크립트](sh 는 [셸, 스크립트]), cmd =
    "cmd" /d /s /c "<명령>"(따옴표 그대로). 환경 = command_env, 자손은 한 묶음(_popen_contained). Popen 에 _ai365_script 를 붙인다.
    Start a command (phase 6 A): bash and sh run the text from a temp script ([shell, --noprofile, --norc, script]; sh gets [shell,
    script]); cmd gets "cmd" /d /s /c "<command>" with quotes as typed. The environment is command_env and descendants form one
    group (_popen_contained); _ai365_script rides on the Popen."""
    sh = shell or shell_info()
    env = command_env(sh, git_strict=git_strict)
    script = None
    if sh.name == "cmd":
        argv = f'"{sh.exe}" /d /s /c "{command}"'
    else:
        script = write_script(command)
        argv = [sh.exe, "--noprofile", "--norc", script] if sh.name == "bash" else [sh.exe, script]
    try:
        proc = _popen_contained(argv, cwd, env)
    except BaseException:
        if script:
            _unlink(script)
        raise
    proc._ai365_script = script   # type: ignore[attr-defined]
    return proc


def _kill_tree(proc: subprocess.Popen) -> None:
    """프로세스와 그 자식까지 끝낸다: 작업 개체가 있으면 그 안 전부(손자 · 고아 포함), 그다음 Windows = taskkill /T, 그 밖 = 프로세스 그룹
    Kill the process and its children: everything in its job when it has one (grandchildren and orphans too), then taskkill /T on
    Windows or the process group elsewhere"""
    _job_kill(proc)
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=15, creationflags=_NO_WINDOW)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass


def run_contained(argv, input_bytes: bytes = b"", timeout: float = 60.0, cwd: str | None = None, env: dict | None = None,
                  mem_mb: int | None = None) -> tuple[int | None, bytes, bytes, bool]:
    """프로그램 한 번(입력 → 출력 · 오류, 자손 한 묶음 · 메모리 상한) → (종료 코드 | None, stdout, stderr, 시간 초과였나). agentic_docs 의
    격리 실행이 쓴다 / run a program once with its descendants contained and a memory cap; used by agentic_docs' isolated runs"""
    proc = _popen_contained(argv, cwd, env if env is not None else _child_env(), mem_mb=mem_mb, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        try:
            out, err = proc.communicate(input_bytes, timeout=timeout)
            return proc.returncode, out or b"", err or b"", False
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                out, err = proc.communicate(timeout=JOIN_SEC)
            except (subprocess.TimeoutExpired, ValueError, OSError):
                out, err = b"", b""
            return None, out or b"", err or b"", True
    finally:
        _reap(proc)
        _release(proc)


@dataclass
class _Bg:
    task_id: str
    session_id: str
    proc: subprocess.Popen
    out: _Output
    killed: threading.Event = field(default_factory=threading.Event)


_BG: dict[str, _Bg] = {}
_BG_LOCK = threading.Lock()


def _bg_text(bg: _Bg) -> tuple[str, bool]:
    text, truncated = bg.out.text()
    return _scrub_script(text, getattr(bg.proc, "_ai365_script", None)), truncated


def _watch_bg(bg: _Bg, limit_sec: int) -> None:
    """background 명령을 끝까지 지켜보며 작업 행을 갱신한다(출력은 BG_FLUSH_SEC 마다). 주 프로세스가 끝나면 남은 자손도 끝내고(6차 A)
    임시 스크립트 · 작업 개체를 정리한다 / watch a background command to the end; leftovers are ended and the script and job released"""
    reader = threading.Thread(target=_pump, args=(bg.proc.stdout, bg.out), daemon=True, name=f"ai365-agentic-out-{bg.task_id}")
    reader.start()
    deadline = time.monotonic() + limit_sec
    last_flush = time.monotonic()
    note = ""
    try:
        while True:
            try:
                bg.proc.wait(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                pass
            if bg.killed.is_set():
                _kill_tree(bg.proc)
                break
            if time.monotonic() >= deadline:
                note = f"시간 초과({limit_sec}초)로 끝냈습니다"
                _kill_tree(bg.proc)
                break
            if time.monotonic() - last_flush >= BG_FLUSH_SEC:
                last_flush = time.monotonic()
                try:
                    agentic_store.update_task(bg.task_id, output=_bg_text(bg)[0])
                except Exception:  # noqa: BLE001 (갱신 실패가 작업을 멈추지 않는다 / a failed update never stops the task)
                    logger.warning("background 출력 갱신 실패 task=%s", bg.task_id, exc_info=True)
        try:
            bg.proc.wait(timeout=JOIN_SEC)
        except subprocess.TimeoutExpired:
            pass
        _reap(bg.proc)   # 남은 자손(고아 포함)을 끝내야 출력 파이프가 닫힌다 / leftovers hold the pipe open
        reader.join(timeout=JOIN_SEC)
    finally:
        text, _ = _bg_text(bg)
        _release(bg.proc)
        code = bg.proc.returncode
        if bg.killed.is_set():
            status, note = "stopped", note or "중지했습니다"
        elif note:
            status = "stopped"
        else:
            status = "done" if code == 0 else "error"
        if note:
            text = (text + "\n" if text else "") + f"[{note}]"
        try:
            agentic_store.update_task(bg.task_id, status=status, ended=kst.now_iso(), output=text, exit_code=code)
        except Exception:  # noqa: BLE001
            logger.warning("background 작업 마감 기록 실패 task=%s", bg.task_id, exc_info=True)
        with _BG_LOCK:
            _BG.pop(bg.task_id, None)


def live_task(task_id: str) -> dict | None:
    """이 프로세스에서 도는 background 작업의 지금 출력 {status, output, truncated}, 없으면 None / live output, else None"""
    with _BG_LOCK:
        bg = _BG.get(task_id)
    if bg is None:
        return None
    text, truncated = _bg_text(bg)
    return {"status": "running", "output": text, "truncated": truncated, "session": bg.session_id}


def kill_task(task_id: str) -> bool:
    """background 작업 중지 / stop a background task"""
    with _BG_LOCK:
        bg = _BG.get(task_id)
    if bg is None:
        return False
    bg.killed.set()
    _kill_tree(bg.proc)
    return True


def kill_session_tasks(session_id: str) -> int:
    """세션의 background 작업을 모두 중지 / stop every background task of a session"""
    with _BG_LOCK:
        ids = [tid for tid, bg in _BG.items() if bg.session_id == session_id]
    return sum(1 for tid in ids if kill_task(tid))


def live_session_tasks(session_id: str) -> int:
    """이 프로세스에서 도는 그 세션의 background 작업 수(복원 · 커밋 전 확인, 적대 검토 L7)
    Running background tasks of a session in this process (checked before restore and commit, adversarial review L7)"""
    with _BG_LOCK:
        return sum(1 for bg in _BG.values() if bg.session_id == session_id)


def _git_branch(folder: str) -> str | None:
    """git rev-parse --abbrev-ref HEAD(5초), 실패하면 None. git 은 find_program 으로 찾는다(현재 폴더를 보지 않는다, 4차 H1 보강)
    The current branch, None on failure; git is found with find_program, never in the current folder (phase 4 H1 follow-up)"""
    git = find_program("git")
    if not git:
        return None
    try:
        r = subprocess.run([git, "rev-parse", "--abbrev-ref", "HEAD"], cwd=folder, capture_output=True, timeout=5,
                           creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", errors="replace").strip() or None


def git_info(folder: str) -> dict:
    """세션 폴더 안에 .git 이 있고 git 이 있을 때만 브랜치를 읽는다. 아니면 {"repo": False}.
    Reads the branch only when the folder holds .git and git is installed; {"repo": False} otherwise."""
    try:
        if not os.path.exists(os.path.join(folder, ".git")):
            return {"repo": False}
    except (OSError, ValueError):
        return {"repo": False}
    branch = _git_branch(folder)
    return {"repo": True, "branch": branch} if branch else {"repo": False}


# ────────────────────────────────────────────────────────
# 실행기 / executors
# ────────────────────────────────────────────────────────

class Executor(ABC):
    """실행 위치 인터페이스(1차 = LocalExecutor) / where tools run (phase 1 = LocalExecutor)"""

    folder: str

    @abstractmethod
    def resolve(self, path, allow_outside: bool = False) -> str: ...

    @abstractmethod
    def read(self, path, offset: int = 1, limit: int = READ_DEFAULT_LINES, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def write(self, path, content, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def edit(self, path, old_string, new_string, replace_all: bool = False, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def list_dir(self, path=None, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def glob(self, pattern, path=None, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def grep(self, pattern, path=None, glob=None, max_results: int = GREP_DEFAULT, allow_outside: bool = False) -> dict: ...

    @abstractmethod
    def run(self, command, timeout_sec=None, background: bool = False) -> dict: ...

    @abstractmethod
    def task_output(self, task_id) -> dict: ...

    def cancel_running(self) -> None:
        """앞에서 도는 명령을 끝낸다(중단 버튼) / kill the foreground command (stop button)"""

    # ── 6차(2026-12-27): 문서 · PDF / phase 6: documents and PDFs ──
    def read_document(self, path, pages=None, offset=None, limit=None, allow_outside: bool = False) -> dict:
        """문서(.pdf · .docx · .xlsx · .xlsm · .pptx) → agentic_docs.read_document 결과 + path · rel · size / a document's text"""
        raise ExecError("이 세션에서는 문서를 읽을 수 없습니다")

    def read_source(self, path, allow_outside: bool = False) -> tuple[str, str]:
        """save_pdf 원본 글 → (글, 같은 폴더 열쇠: read_asset 에 넘긴다) / the save_pdf source text and its folder key"""
        raise ExecError("이 세션에서는 PDF 를 만들 수 없습니다")

    def read_asset(self, folder_key: str, ref: str, allow_outside: bool = False) -> bytes:
        """save_pdf 원본과 같은 폴더의 그림 · CSS(상대 경로 ref) → 바이트 / an image or CSS next to the save_pdf source"""
        raise ExecError("이 세션에서는 PDF 를 만들 수 없습니다")

    def write_bytes(self, path, data: bytes, allow_outside: bool = False, create_only: bool = False) -> dict:
        """바이트를 파일로 → {path, rel, bytes, created}(write_file 과 같은 가드) / write bytes with write_file's guards"""
        raise ExecError("이 세션에서는 파일을 쓸 수 없습니다")

    def read_bytes(self, path, max_bytes: int = MAX_FILE_BYTES, allow_outside: bool = False) -> dict:
        """파일을 바이트 그대로 → {path, rel, data, size}(read_file 과 같은 가드, max_bytes 를 넘으면 실패). 그림 · PDF 를 그림으로 보는
        도구(view_file)가 agentic_docs.render_pages_safe · load_image_safe 에 넘길 바이트를 받는다
        A file's raw bytes → {path, rel, data, size} with read_file's guards (fails past max_bytes); for the image-view tool
        (view_file), which hands them to agentic_docs.render_pages_safe or load_image_safe"""
        raise ExecError("이 세션에서는 파일을 바이트로 읽을 수 없습니다")


def size_text(n: int) -> str:
    """바이트 수 → 'n MB' · 'n KB'(상한 문구용) / a byte count as MB or KB, for limit messages"""
    mb = 1024 * 1024
    if n >= mb:
        return f"{n // mb}MB" if n % mb == 0 else f"{n / mb:.1f}MB"
    return f"{max(1, n // 1024)}KB"


def doc_max_chars() -> int:
    """문서 본문 상한(부를 때 읽는다) = READ_MAX_CHARS - DOC_MARGIN / the document text cap, read at call time"""
    return max(200, int(READ_MAX_CHARS) - DOC_MARGIN)


class LocalExecutor(Executor):
    """이 서버 PC 에서 허용 폴더 안의 파일과 명령을 다룬다 / files and commands on this server PC, inside the allowed folders"""

    def __init__(self, folder: str, allowed=None, *, session_id: str = "", bash_timeout: int = 120,
                 max_output: int = 20000, bg_max_sec: int = 7200):
        self.folder = os.path.realpath(str(folder))
        roots, seen = [], set()
        for r in [self.folder, *(allowed or [])]:
            if not r:
                continue
            real = os.path.realpath(str(r))
            if os.path.normcase(real) not in seen:
                seen.add(os.path.normcase(real))
                roots.append(real)
        self.allowed = roots
        self.session_id = session_id
        self.bash_timeout = _clamp(bash_timeout, 1, MAX_TIMEOUT_SEC)
        self.max_output = max(200, int(max_output))
        self.bg_max_sec = max(1, int(bg_max_sec))
        self._fg: subprocess.Popen | None = None
        self._cancelled = False   # 중단이 먼저 오면 명령을 시작하지 않는다 / a stop that comes first prevents the start
        self._lock = threading.Lock()

    # ── 경로 / paths ──
    def resolve(self, path, allow_outside: bool = False) -> str:
        real = real_target(self.folder, path)
        if not allow_outside and not inside(real, self.allowed):
            raise OutsideError(f"허용 폴더 밖 경로입니다: {real}")
        return real

    def rel(self, real: str) -> str:
        """세션 폴더 기준 상대 경로(밖이면 절대 경로) / relative to the session folder, absolute when outside"""
        if inside(real, [self.folder]):
            r = os.path.relpath(real, self.folder)
            return "." if r == "." else r.replace("\\", "/")
        return real

    # ── 읽기 · 쓰기 · 편집 / read, write, edit ──
    def _text_file(self, real: str) -> tuple[str, str, bool, int]:
        _guard_protected(real)
        if not os.path.exists(real):
            raise ExecError(f"파일이 없습니다: {self.rel(real)}")
        if os.path.isdir(real):
            raise ExecError(f"폴더입니다(list_dir 를 쓰세요): {self.rel(real)}")
        size = os.path.getsize(real)
        if size > MAX_FILE_BYTES:
            raise ExecError(f"파일이 너무 큽니다(10MB 초과, {size:,}바이트): {self.rel(real)}")
        try:
            with open(real, "rb") as f:
                data = f.read()
        except OSError as e:
            raise ExecError(f"파일을 읽지 못했습니다: {e}") from e
        text, enc, lossy = _decode_text(data)
        return text, enc, lossy, size

    def read(self, path, offset: int = 1, limit: int = READ_DEFAULT_LINES, allow_outside: bool = False) -> dict:
        real = self.resolve(path, allow_outside)
        text, enc, _lossy, size = self._text_file(real)
        body, total, start, end, truncated = read_rows(text, offset, limit)
        return {"path": real, "rel": self.rel(real), "text": body, "lines": total, "start": start,
                "end": end, "truncated": truncated, "more": end < total, "size": size, "encoding": enc}

    def write(self, path, content, allow_outside: bool = False) -> dict:
        if path is None or not str(path).strip():
            raise ExecError("path 가 비어 있습니다")
        _guard_git_internal(real_target(self.folder, path))   # 허용 폴더 검사보다 먼저(늘 같은 거절) / before the folder check
        real = self.resolve(path, allow_outside)
        _guard_protected(real)
        if os.path.isdir(real):
            raise ExecError(f"폴더입니다: {self.rel(real)}")
        text = "" if content is None else str(content)
        data = text.encode("utf-8")
        if len(data) > MAX_FILE_BYTES:
            raise ExecError("내용이 너무 큽니다(10MB 초과)")
        existed = os.path.exists(real)
        old = None
        if existed:
            try:
                if os.path.getsize(real) <= MAX_FILE_BYTES:
                    with open(real, "rb") as f:
                        old = _decode_text(f.read())[0]
            except (OSError, ExecError):
                old = None   # 이진 파일을 덮어쓰면 diff 없음 / no diff when overwriting a binary file
        try:
            os.makedirs(os.path.dirname(real), exist_ok=True)
            with open(real, "wb") as f:
                f.write(data)
        except OSError as e:
            raise ExecError(f"파일을 쓰지 못했습니다: {e}") from e
        out = {"path": real, "rel": self.rel(real), "bytes": len(data), "created": not existed,
               "diff": None, "added": 0, "removed": 0}
        if existed and old is not None:
            diff, added, removed = unified_diff(out["rel"], old, text)
            out.update(diff=diff, added=added, removed=removed)
        return out

    # ── 6차(2026-12-27): 문서 · PDF / phase 6: documents and PDFs ──
    def _existing_file(self, real: str, cap: int) -> int:
        _guard_protected(real)
        if not os.path.exists(real):
            raise ExecError(f"파일이 없습니다: {self.rel(real)}")
        if os.path.isdir(real):
            raise ExecError(f"폴더입니다(list_dir 를 쓰세요): {self.rel(real)}")
        size = os.path.getsize(real)
        if size > cap:
            raise ExecError(f"파일이 너무 큽니다({size_text(cap)} 초과, {size:,}바이트): {self.rel(real)}")
        return size

    def read_bytes(self, path, max_bytes: int = MAX_FILE_BYTES, allow_outside: bool = False) -> dict:
        real = self.resolve(path, allow_outside)
        cap = max(1, int(max_bytes))
        self._existing_file(real, cap)
        try:
            with open(real, "rb") as f:
                data = f.read(cap + 1)
        except OSError as e:
            raise ExecError(f"파일을 읽지 못했습니다: {self.rel(real)}") from e
        if len(data) > cap:   # 재고 읽는 사이에 커졌다 / it grew between the size check and the read
            raise ExecError(f"파일이 너무 큽니다({size_text(cap)} 초과): {self.rel(real)}")
        return {"path": real, "rel": self.rel(real), "data": data, "size": len(data)}

    def read_document(self, path, pages=None, offset=None, limit=None, allow_outside: bool = False) -> dict:
        real = self.resolve(path, allow_outside)
        size = self._existing_file(real, MAX_FILE_BYTES)
        try:
            r = agentic_docs.read_document_safe(path=real, name=os.path.basename(real), pages=pages, offset=offset,
                                                limit=limit, max_chars=doc_max_chars())
        except agentic_docs.DocError as e:
            raise ExecError(str(e)) from e
        r.update(path=real, rel=self.rel(real), size=size)
        return r

    def read_source(self, path, allow_outside: bool = False) -> tuple[str, str]:
        real = self.resolve(path, allow_outside)
        self._existing_file(real, agentic_docs.PDF_SOURCE_MAX)
        text, _enc, lossy, _size = self._text_file(real)
        if lossy:
            raise ExecError("인코딩을 알 수 없는 글 파일입니다(UTF-8 로 저장한 파일을 주세요)")
        return text, os.path.dirname(real)

    def read_asset(self, folder_key: str, ref: str, allow_outside: bool = False) -> bytes:
        real = real_target(folder_key, ref)
        if not allow_outside and not inside(real, self.allowed):
            raise OutsideError(f"허용 폴더 밖 경로입니다: {real}")
        self._existing_file(real, agentic_docs.ASSET_MAX_BYTES)
        try:
            with open(real, "rb") as f:
                return f.read()
        except OSError as e:
            raise ExecError(f"파일을 읽지 못했습니다: {self.rel(real)}") from e

    def write_bytes(self, path, data: bytes, allow_outside: bool = False, create_only: bool = False) -> dict:
        if path is None or not str(path).strip():
            raise ExecError("path 가 비어 있습니다")
        _guard_git_internal(real_target(self.folder, path))   # 허용 폴더 검사보다 먼저(늘 같은 거절) / before the folder check
        real = self.resolve(path, allow_outside)
        _guard_protected(real)
        if os.path.isdir(real):
            raise ExecError(f"폴더입니다: {self.rel(real)}")
        blob = bytes(data or b"")
        if len(blob) > max(MAX_FILE_BYTES, agentic_docs.PDF_OUT_MAX):
            raise ExecError("내용이 너무 큽니다")
        existed = os.path.exists(real)
        if existed and create_only:
            raise ExecError(f"파일이 이미 있습니다: {self.rel(real)}")
        try:
            os.makedirs(os.path.dirname(real), exist_ok=True)
            tmp = real + f".ai365-{os.getpid()}-{threading.get_ident()}.tmp"
            with open(tmp, "wb") as f:
                f.write(blob)
            os.replace(tmp, real)
        except OSError as e:
            try:
                os.remove(tmp)
            except (OSError, UnboundLocalError):
                pass
            raise ExecError(f"파일을 쓰지 못했습니다: {e}") from e
        return {"path": real, "rel": self.rel(real), "bytes": len(blob), "created": not existed}

    def edit(self, path, old_string, new_string, replace_all: bool = False, allow_outside: bool = False) -> dict:
        _guard_git_internal(real_target(self.folder, path))   # 허용 폴더 검사보다 먼저(늘 같은 거절) / before the folder check
        real = self.resolve(path, allow_outside)
        text, enc, lossy, _size = self._text_file(real)
        if lossy:
            raise ExecError("인코딩을 알 수 없어 편집할 수 없습니다(write_file 로 다시 쓰세요)")
        updated, replaced = compute_edit(text, old_string, new_string, replace_all)
        data = _encode_text(updated, enc)
        try:
            with open(real, "wb") as f:
                f.write(data)
        except OSError as e:
            raise ExecError(f"파일을 쓰지 못했습니다: {e}") from e
        rel = self.rel(real)
        diff, added, removed = unified_diff(rel, text, updated)
        return {"path": real, "rel": rel, "replaced": replaced, "diff": diff,
                "added": added, "removed": removed}

    # ── 목록 · 찾기 · 검색 / list, glob, grep ──
    def list_dir(self, path=None, allow_outside: bool = False) -> dict:
        real = self.resolve(path, allow_outside)
        if not os.path.isdir(real):
            raise ExecError(f"폴더가 아닙니다: {self.rel(real)}" if os.path.exists(real) else f"폴더가 없습니다: {self.rel(real)}")
        entries = []
        try:
            with os.scandir(real) as it:
                for e in it:
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    entries.append({"name": e.name, "type": "dir" if is_dir else "file",
                                    "size": 0 if is_dir else int(st.st_size), "mtime": _iso(st.st_mtime)})
        except OSError as e:
            raise ExecError(f"폴더를 읽지 못했습니다: {e}") from e
        entries.sort(key=lambda x: (x["type"] != "dir", x["name"].lower()))
        return {"path": real, "rel": self.rel(real), "entries": entries[:MAX_LIST], "total": len(entries),
                "truncated": len(entries) > MAX_LIST}

    def _walk(self, base: str, pattern: str = ""):
        """(전체 경로, base 기준 상대 경로). 무거운 폴더(.git · node_modules 등)는 건너뛴다 / walk, pruning heavy folders"""
        if os.path.isfile(base):
            yield base, os.path.basename(base)
            return
        skip = _skip_dirs(pattern)
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in skip]
            rel_root = os.path.relpath(root, base)
            prefix = "" if rel_root == "." else rel_root.replace("\\", "/") + "/"
            for name in files:
                yield os.path.join(root, name), prefix + name

    def glob(self, pattern, path=None, allow_outside: bool = False) -> dict:
        pat = str(pattern or "").strip().replace("\\", "/")
        while pat.startswith("./"):
            pat = pat[2:]
        if not pat:
            raise ExecError("pattern 이 비어 있습니다")
        if pat.startswith("/") or re.match(r"^[A-Za-z]:", pat) or ".." in pat.split("/"):
            raise ExecError("pattern 에는 절대 경로나 .. 을 쓸 수 없습니다. 시작 폴더는 path 로 주세요")
        base = self.resolve(path, allow_outside)
        if not os.path.isdir(base):
            raise ExecError(f"폴더가 없습니다: {self.rel(base)}")
        rx = glob_regex(pat)
        hits, scanned, capped = [], 0, False
        for full, rel in self._walk(base, pat):   # 패턴은 path 기준으로 맞춘다 / the pattern matches relative to `path`
            scanned += 1
            if scanned > SCAN_MAX:
                capped = True
                break
            if rx.match(rel):
                try:
                    mt = os.stat(full).st_mtime
                except OSError:
                    mt = 0.0
                hits.append((mt, rel, full))
        hits.sort(key=lambda h: (-h[0], h[1]))
        # 돌려주는 경로는 세션 폴더 기준(밖이면 절대 경로) / returned paths are relative to the session folder (absolute outside it)
        return {"base": base, "rel_base": self.rel(base), "paths": [self.rel(h[2]) for h in hits[:MAX_GLOB]],
                "count": len(hits), "truncated": capped or len(hits) > MAX_GLOB, "scan_capped": capped}

    def grep(self, pattern, path=None, glob=None, max_results: int = GREP_DEFAULT, allow_outside: bool = False) -> dict:
        pat = "" if pattern is None else str(pattern)
        if not pat:
            raise ExecError("pattern 이 비어 있습니다")
        try:
            rx = re.compile(pat)
        except re.error as e:
            raise ExecError(f"정규식 오류: {e}") from e
        base = self.resolve(path, allow_outside)
        if not os.path.exists(base):
            raise ExecError(f"경로가 없습니다: {self.rel(base)}")
        mx = _clamp(max_results, 1, GREP_MAX, default=GREP_DEFAULT)
        g = str(glob or "").strip().replace("\\", "/")
        name_rx = glob_regex(g) if g else None
        by_path = "/" in g
        matches: list[str] = []
        files_hit = scanned = 0
        truncated = False
        deadline = time.monotonic() + GREP_TIME_SEC
        for full, rel in self._walk(base, g):
            scanned += 1
            if scanned > SCAN_MAX or time.monotonic() > deadline:
                truncated = True
                break
            if name_rx is not None and not name_rx.match(rel if by_path else rel.rsplit("/", 1)[-1]):
                continue
            if _maybe_protected(full):
                continue
            try:
                if os.path.getsize(full) > GREP_FILE_BYTES:
                    continue
                with open(full, "rb") as f:
                    data = f.read()
                text = _decode_text(data)[0]
            except (OSError, ExecError):
                continue
            hit = False
            shown = None   # 세션 폴더 기준 경로(일치한 파일만 계산) / session-relative path, computed for hits only
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    shown = shown or self.rel(full)
                    matches.append(f"{shown}:{i}:{line[:GREP_LINE_CHARS]}")
                    hit = True
                    if len(matches) >= mx:
                        truncated = True
                        break
            files_hit += int(hit)
            if len(matches) >= mx:
                break
        return {"base": base, "rel_base": self.rel(base), "matches": matches, "count": len(matches), "files": files_hit,
                "truncated": truncated}

    # ── 명령 / commands ──
    def run(self, command, timeout_sec=None, background: bool = False, git_strict: bool = False) -> dict:
        """명령 실행(6차 A): bash 면 여러 줄 · heredoc 을 임시 스크립트로 그대로, cmd 면 여러 줄을 거절(ExecError CMD_MULTILINE).
        끝나면 남은 자손을 끝내고 스크립트를 지운다. 결과 = {output, exit_code, timed_out, cancelled, truncated, duration_ms,
        timeout_sec, shell}. git_strict=True 면 git 의 엄격한 환경으로 돈다(승인 없이 도는 안전 목록 git 명령, GIT_STRICT · GIT_STRICT_ENV).
        Run a command (phase 6 A): bash takes multi-line text and heredocs through a temp script, cmd refuses multi-line text
        (ExecError CMD_MULTILINE). Leftover descendants are ended and the script deleted afterwards. git_strict=True runs in
        git's strict environment (safe-list git commands running without an approval, GIT_STRICT and GIT_STRICT_ENV)."""
        cmd = str(command or "")
        if not cmd.strip():
            raise ExecError("command 가 비어 있습니다")
        if "\x00" in cmd:
            raise ExecError("명령이 올바르지 않습니다")
        sh = shell_info()
        cmd = cmd.strip()
        if sh.name == "cmd" and ("\n" in cmd or "\r" in cmd):
            raise ExecError(CMD_MULTILINE)
        if background:
            return self._start_background(cmd, timeout_sec, sh, git_strict)
        timeout = _clamp(timeout_sec, 1, MAX_TIMEOUT_SEC, default=self.bash_timeout) if timeout_sec else self.bash_timeout
        out = _Output(self.max_output)
        t0 = time.monotonic()
        with self._lock:
            if self._cancelled:
                raise ExecError("중단되었습니다")
        try:
            proc = _spawn(cmd, self.folder, sh, git_strict)
        except OSError as e:
            raise ExecError(f"명령을 시작하지 못했습니다: {e}") from e
        with self._lock:
            self._fg = proc
            cancelled = self._cancelled
        if cancelled:   # 시작하는 사이에 중단이 왔다 / the stop arrived while starting
            _kill_tree(proc)
        reader = threading.Thread(target=_pump, args=(proc.stdout, out), daemon=True, name="ai365-agentic-out")
        reader.start()
        timed_out = False
        try:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(proc)
                try:
                    proc.wait(timeout=JOIN_SEC)
                except subprocess.TimeoutExpired:
                    pass
            finally:
                with self._lock:
                    self._fg = None
                    stopped = cancelled or getattr(self, "_stopped_running", False)
            _reap(proc)   # 남은 자손(손자 · 고아)을 끝내야 출력 파이프가 닫힌다 / leftovers hold the pipe open
            reader.join(timeout=JOIN_SEC)
            text, truncated = out.text()
            text = _scrub_script(text, getattr(proc, "_ai365_script", None))
        finally:
            _release(proc)
        return {"output": text, "exit_code": None if timed_out else proc.returncode, "timed_out": timed_out,
                "cancelled": bool(stopped and not timed_out), "truncated": truncated,
                "duration_ms": int((time.monotonic() - t0) * 1000), "timeout_sec": timeout, "shell": sh.family}

    def _start_background(self, cmd: str, timeout_sec, sh: ShellInfo | None = None, git_strict: bool = False) -> dict:
        """background 명령: 작업 행을 만들고 스레드가 지켜본다. 시간 상한 = timeout_sec(주면) 또는 세션 시간 예산.
        A background command: create the task row and let a thread watch it; the time cap is timeout_sec when given,
        else the session time budget."""
        if not self.session_id:
            raise ExecError("세션 없이 background 명령을 띄울 수 없습니다")
        limit = _clamp(timeout_sec, 1, self.bg_max_sec, default=self.bg_max_sec) if timeout_sec else self.bg_max_sec
        task = agentic_store.create_task(self.session_id, "bash", cmd)
        try:
            proc = _spawn(cmd, self.folder, sh, git_strict)
        except OSError as e:
            agentic_store.update_task(task["id"], status="error", ended=kst.now_iso(), output=f"명령을 시작하지 못했습니다: {e}")
            raise ExecError(f"명령을 시작하지 못했습니다: {e}") from e
        bg = _Bg(task["id"], self.session_id, proc, _Output(self.max_output))
        with _BG_LOCK:
            _BG[task["id"]] = bg
        threading.Thread(target=_watch_bg, args=(bg, limit), daemon=True, name=f"ai365-agentic-{task['id']}").start()
        return {"task_id": task["id"], "background": True, "limit_sec": limit}

    def task_output(self, task_id) -> dict:
        tid = str(task_id or "").strip()
        if not tid:
            raise ExecError("task_id 가 비어 있습니다")
        live = live_task(tid)
        if live is not None and (not self.session_id or live["session"] == self.session_id):
            row = agentic_store.get_task(tid, with_output=False) or {}
            return {"task_id": tid, "status": "running", "output": live["output"], "exit_code": None,
                    "truncated": live["truncated"], "label": row.get("label", "")}
        row = agentic_store.get_task(tid, self.session_id or None)
        if row is None:
            raise ExecError(f"작업을 찾을 수 없습니다: {tid}")
        return {"task_id": tid, "status": row["status"], "output": row["output"], "exit_code": row["exit_code"],
                "truncated": False, "label": row["label"]}

    def cancel_running(self) -> None:
        with self._lock:
            self._cancelled = True
            proc = self._fg
            if proc is not None and proc.poll() is None:
                self._stopped_running = True   # 도는 명령을 실제로 끊었다(결과의 cancelled) / a running command was really cut
        if proc is not None:
            _kill_tree(proc)
