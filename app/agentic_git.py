"""Agentic 모드 git(2026-10-19, 2차): 체크포인트 · 되돌리기 · 변경 목록 · diff · 커밋 · 커밋 메시지 제안.

- 체크포인트 = 임시 인덱스(GIT_INDEX_FILE=<git 폴더>/ai365-index-<pid>-<n>, 끝나면 지운다. 1시간 넘게 남은 것은 다음 스냅샷이
  지운다)에 read-tree HEAD(HEAD 가 없으면 --empty) → add -A --ignore-errors .(읽을 수 없는 파일 하나가 전체를 깨지 않게, 건너뛴
  파일은 로그) → 저장소 밖을 가리키는 링크(정션 · 심볼릭 링크) 아래 파일과 이 서버의 비밀 설정 파일(.env)을 인덱스에서 뺀다 →
  write-tree → commit-tree(-p HEAD, 메시지 "ai365 checkpoint: <이름>") → update-ref refs/ai365/checkpoints/<세션>/<n>
  (n = 그 세션 ref 의 최대 번호 + 1). 실제 인덱스 · 브랜치 · HEAD 는 그대로다.
- 되돌리기 = 임시 인덱스에 read-tree HEAD → 체크포인트의 .gitignore 를 먼저 작업 트리에 써 두고(트리에 없는데 지금 규칙상 보이는
  .gitignore 는 지운다) → add -A --ignore-errors . → 위와 같이 링크 아래 · 비밀 파일을 뺀다 → 바뀔 경로(diff-index + diff-files)가
  저장소 밖 링크를 지나거나 다른 프로그램이 열어 둔 파일이면 아무것도 바꾸지 않고(써 둔 .gitignore 도 원래대로) 거절 →
  read-tree -u --reset <커밋>. 무시 규칙이 체크포인트 시점 것이라, 스냅샷 때 무시되던 파일(.env · node_modules 등)은 그 뒤
  .gitignore 가 바뀌었어도 지우지 않고, 스냅샷 뒤에 생긴 파일은 지운다. 그래도 read-tree 가 중간에 실패하면 일부만 되돌렸을
  수 있다고 알린다.
- 스냅샷 · 되돌리기 안의 호출은 core.autocrlf=false(바이트 그대로 저장 · 복원), 모든 호출은 submodule.recurse=false 이고
  read-tree 는 --no-recurse-submodules(서브모듈 HEAD · 작업 파일을 건드리지 않는다).
- 변경 목록은 HEAD 대비: 파일 상태 = git status --porcelain=v1 -z(이름의 공백 · 한글 안전), 줄 수 = git diff --numstat HEAD,
  추적 안 된 파일은 줄 수를 더한 줄로 센다(이진 = binary). HEAD 가 없는 저장소는 전부 추가로 센다.
- diff 는 git diff HEAD -- <경로>, 추적 안 된 파일은 파일을 읽어 + 줄로 직접 만든다(Windows 에 /dev/null 이 없다).
- 커밋만 실제 인덱스를 바꾼다(add -A . + commit, 사용자 git 설정 그대로). user.name/email 이 없으면 Ai365 Agentic 신원으로.
- 모든 git 호출: -c core.safecrlf=false -c core.quotepath=off, 창 없음, 자식 환경 = agentic_exec._child_env()(비밀 변수 제외,
  GIT_DIR 같은 저장소 바꾸기 변수도 뺀다), 선택적 잠금 끔(GIT_OPTIONAL_LOCKS=0), 심은 맨 저장소 거절 · fsmonitor 끔(GIT_HARDEN).
  커밋이 아닌 호출은 엄격한 환경(agentic_exec.GIT_STRICT · GIT_STRICT_ENV: 훅 끔 · 안쪽 저장소 안 보기 · 전송 · 지연 받기 막기)으로
  돈다. 시간 제한을 넘으면 git 의 프로세스 트리째 끝낸다(Windows 에서 훅이 매달려도 제한 안에 돌아온다).
  인자에 '^' 를 쓰지 않는다(git 이 .bat 껍데기일 때 cmd 가 지운다). 함수는 동기(호출부가 스레드에서 부른다).
  git 이 없거나 실패하면 GitError(사람이 읽는 한 줄), 시간 초과는 그 하위 GitTimeout.
- 저장소 신뢰 판정(6차 재검토, 2026-12-27): repo_trust 가 저장소 설정을 허용 목록으로 본다(아래 '저장소 신뢰 판정' 절). 승인 없이 도는
  bash 의 안전 목록 git(agentic_tools.classify)과 이 모듈이 같은 판정을 쓴다. 믿지 못하면 이 모듈은 그 폴더를 저장소가 아닌 것처럼
  다룬다(GitUntrusted: 체크포인트 · 변경 목록 · 되돌리기 · 커밋이 꺼진다).
"""
# Agentic mode git (2026-10-19, phase 2): checkpoints, restore, change list, diff, commit and commit-message suggestions.
# - A checkpoint uses a temporary index (GIT_INDEX_FILE=<git dir>/ai365-index-<pid>-<n>, removed afterwards; leftovers
#   older than an hour are swept by the next snapshot): read-tree HEAD (--empty without a HEAD) → add -A --ignore-errors .
#   (one unreadable file never breaks the whole snapshot; skipped files are logged) → files below a link (junction or
#   symlink) that points outside the repository and this server's secrets file (.env) are removed from the index →
#   write-tree → commit-tree (-p HEAD, "ai365 checkpoint: <label>") → update-ref refs/ai365/checkpoints/<session>/<n>.
#   The real index, branch and HEAD stay untouched.
# - Restore uses a temporary index too: read-tree HEAD → the checkpoint's .gitignore files are written into the work tree
#   first (and .gitignore files the checkpoint lacks but the current rules would read are removed) → add -A --ignore-errors
#   → the same link and secrets filtering → if any path about to change (diff-index plus diff-files) runs through an
#   outside link or is held open by another program, nothing is changed (the pre-written .gitignore files are put back)
#   and the restore is refused → read-tree -u --reset <commit>. Because the ignore rules are the checkpoint's, files that
#   were ignored at snapshot time (.env, node_modules ...) survive even when .gitignore changed later, while files created
#   after the snapshot are removed. If read-tree still fails midway, the error says the restore may be partial.
# - Calls inside snapshot and restore use core.autocrlf=false (bytes stored and restored as they are); every call uses
#   submodule.recurse=false and read-tree gets --no-recurse-submodules (submodule HEADs and files are never touched).
# - The change list is against HEAD (porcelain v1 -z states, numstat line counts, untracked files count every line as
#   added); diff is git diff HEAD -- <path>, untracked files become + lines read directly.
# - Only commit() touches the real index (add -A . + commit with the user's own git config); a missing identity falls
#   back to Ai365 Agentic <agentic@ai365.local>.
# - Every call: core.safecrlf=false, core.quotepath=off, no window, the child env from agentic_exec._child_env() without
#   repository-redirecting variables, GIT_OPTIONAL_LOCKS=0, planted bare repositories refused and fsmonitor off (GIT_HARDEN).
#   Calls other than commit run in the strict environment (agentic_exec.GIT_STRICT and GIT_STRICT_ENV: hooks off, nested
#   repositories ignored, no transport, no lazy fetch). A timeout kills git's whole process tree (so a hanging hook returns
#   within the limit on Windows). No '^' in arguments (cmd strips it when git is a .bat shim). Synchronous; failures raise
#   GitError, timeouts GitTimeout.
# - Repository trust (phase 6 re-review, 2026-12-27): repo_trust checks the repository config against an allow list (the
#   'repository trust' section below). Unapproved safe-list git in bash (agentic_tools.classify) and this module share the
#   verdict; an untrusted folder is treated here as no repository (GitUntrusted: checkpoints, changes, restore and commit
#   switch off).

from __future__ import annotations

import glob
import hashlib
import itertools
import logging
import os
import posixpath
import re
import shlex
import shutil
import struct
import subprocess
import threading
import time
from dataclasses import dataclass

from app import llm

logger = logging.getLogger("ai365.agentic")

CHECKPOINT_PREFIX = "refs/ai365/checkpoints/"
GIT_TIMEOUT = 60                       # 보통 호출 / ordinary calls
LONG_TIMEOUT = 120                     # add · read-tree -u · commit
JOIN_SEC = 5.0                         # 끝난 뒤 출력 스레드를 기다리는 시간 / wait for the output threads after exit
STALE_INDEX_SEC = 3600                 # 이보다 오래 남은 임시 인덱스는 지운다 / temp indexes older than this are swept
IGNORE_ROUNDS = 10                     # .gitignore 맞추기 반복 상한 / rounds for aligning .gitignore files
MAX_STATUS_FILES = 2000                # 변경 목록에 싣는 파일 수 상한 / files listed in the change list
COUNT_MAX_BYTES = 20 * 1024 * 1024     # 줄 수를 세는 추적 안 된 파일 크기 상한 / untracked files larger than this count 0 lines
NEW_FILE_MAX_BYTES = 10 * 1024 * 1024  # 추적 안 된 파일 diff 로 읽는 상한 / bytes read for an untracked file's diff
BINARY_SNIFF = 8000                    # git 과 같은 이진 판정 범위 / same binary sniff window as git
SUGGEST_DIFF_CHARS = 20_000            # 메시지 제안에 보내는 diff 앞부분 / diff head sent for a suggestion
SUGGEST_FILES = 100
MESSAGE_MAX = 200
LABEL_MAX = 200
FALLBACK_NAME = "Ai365 Agentic"
FALLBACK_EMAIL = "agentic@ai365.local"
NOT_REPO = "git 저장소가 아닙니다"
LINK_ERR = "저장소 밖을 가리키는 링크(정션)가 있어 되돌릴 수 없습니다: "
LOCKED_ERR = "다른 프로그램이 열어 둔 파일이 있어 되돌릴 수 없습니다: "
PARTIAL_NOTE = "일부만 되돌렸을 수 있습니다. '되돌리기 전 자동 저장' 체크포인트로 돌아갈 수 있습니다"

_SID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_REF_RE = re.compile(r"^refs/ai365/checkpoints/[A-Za-z0-9_-]{1,64}/[0-9]{1,9}$")
_BINARY_RE = re.compile(r"^Binary files .* differ$", re.MULTILINE)
_HANGUL_RE = re.compile(r"[가-힣]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_SEQ = itertools.count(1)
# 자식 git 이 다른 저장소 · 인덱스를 보게 만드는 서버 환경 변수는 뺀다 / server variables that would redirect the child git
_DROP_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
             "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS",
             "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
_LOCK_ERRORS = (32, 33)   # ERROR_SHARING_VIOLATION · ERROR_LOCK_VIOLATION

SUGGEST_SYSTEM = ("너는 git 커밋 메시지를 쓰는 도우미다. 아래 변경 내용을 보고 커밋 메시지 제목 한 줄만 쓴다. 형식은 "
                  "'한국어 요약 / English summary' 이고(가운데 ' / '), 합쳐 100자 안쪽으로, 마침표 · 따옴표 · 코드 블록 · 설명 "
                  "없이 그 한 줄만 답한다.")


class GitError(Exception):
    """사람이 읽는 한 줄(API 가 422 로 돌려준다) / a human-readable one-liner (the API answers 422)"""


class GitTimeout(GitError):
    """시간 제한을 넘겨 git 프로세스 트리를 끝냈다 / git ran past its time limit and its process tree was killed"""


class GitUntrusted(GitError):
    """저장소 설정을 믿을 수 없어 이 모듈의 git 기능을 껐다(글 = 사람에게 보여 줄 까닭, 6차 재검토)
    The repository config is not trusted, so this module's git features are off (the text is the reason shown to people)"""


def _ex():
    """agentic_exec 지연 import(agentic_exec → agentic_store 순환을 import 시점에 만들지 않는다) / lazy import, no cycle"""
    from app import agentic_exec
    return agentic_exec


# ────────────────────────────────────────────────────────
# git 실행 / running git
# ────────────────────────────────────────────────────────

def _git_exe() -> str:
    # shutil.which 는 Windows 에서 현재 폴더(서버 폴더)를 먼저 본다: 에이전트가 그곳에 git.bat 을 심으면 체크포인트 때 돈다.
    # PATH 만 보는 find_program 으로 찾는다(2026-12-22 4차 H1 보강) / shutil.which looks in the server's current folder first on
    # Windows, where a planted git.bat would run at the next checkpoint; find_program walks PATH only (phase 4 H1 follow-up)
    git = _ex().find_program("git")
    if not git:
        raise GitError("git 을 찾을 수 없습니다(설치되어 있지 않거나 PATH 에 없습니다)")
    return git


def _env(index: str | None = None, literal: bool = False, strict: bool = True) -> dict:
    """자식 환경: 비밀 변수 · 저장소 바꾸기 변수 빼기 + 묻지 않기 + 선택적 잠금 끔 + 심은 맨 저장소 거절 · fsmonitor 끔(GIT_HARDEN)
    + strict 면 엄격한 환경(GIT_STRICT · GIT_STRICT_ENV, 6차 재검토) (+ 임시 인덱스 · 글자 그대로 경로). strict=False 는 commit 만(사용자의
    훅 · 전송이 그대로 돈다)
    The child env: no secrets or redirecting variables, no prompts, no optional locks, GIT_HARDEN, plus the strict environment
    when strict (GIT_STRICT and GIT_STRICT_ENV, phase 6 re-review) (+ temp index, literal pathspecs). strict=False is for commit
    only (the user's hooks and transports keep working)"""
    ex = _ex()
    env = ex._child_env()
    for k in _DROP_ENV:
        env.pop(k, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    ex.add_git_config(env, ex.GIT_HARDEN)
    if strict:
        ex.strict_git_env(env)
    if index:
        env["GIT_INDEX_FILE"] = index
    if literal:
        env["GIT_LITERAL_PATHSPECS"] = "1"
    return env


def _decode(b: bytes | None) -> str:
    return (b or b"").decode("utf-8", errors="replace")


def _verb(args) -> str:
    """'-c 키=값' 을 건너뛴 git 하위 명령 이름 / the subcommand, skipping '-c key=value' pairs"""
    skip = False
    for a in args:
        if skip:
            skip = False
            continue
        if a == "-c":
            skip = True
            continue
        if not str(a).startswith("-"):
            return str(a)
    return "git"


def _first_line(r: subprocess.CompletedProcess) -> str:
    """실패 출력에서 사람이 읽을 한 줄(fatal · error 줄 먼저, hint · warning 은 뒤로) / the most telling line of a failure"""
    lines = []
    for raw in (r.stderr, r.stdout):
        lines += [ln.strip() for ln in _decode(raw).splitlines() if ln.strip()]
    for ln in lines:
        if re.match(r"^(?:fatal|error):", ln, re.IGNORECASE):
            return re.sub(r"^(?:fatal|error):\s*", "", ln, flags=re.IGNORECASE)[:300]
    for ln in lines:
        if not re.match(r"^(?:hint|warning):", ln, re.IGNORECASE):
            return ln[:300]
    return lines[0][:300] if lines else f"종료 코드 {r.returncode}"


def _drain(stream, buf: bytearray) -> None:
    """파이프를 끝까지 읽어 buf 에 모은다 / read a pipe to its end into buf"""
    try:
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                break
            buf += chunk
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _feed(stream, data: bytes) -> None:
    """stdin 에 쓰고 닫는다(스레드에서: 큰 입력 · 큰 출력이 서로 막지 않게) / write stdin on a thread so pipes never deadlock"""
    try:
        stream.write(data)
        stream.flush()
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except (OSError, ValueError):
            pass


def _run(folder: str, args, *, index: str | None = None, timeout: float = GIT_TIMEOUT, ok=(0,), data: bytes | None = None,
         hooks: bool = False, literal: bool = False, internal: bool = False) -> subprocess.CompletedProcess:
    """git 한 번 실행(Popen + 출력 스레드 + wait). 시간 제한을 넘으면 agentic_exec._kill_tree 로 프로세스 트리째 끝내고 GitTimeout.
    ok=None 이면 종료 코드를 보지 않는다. hooks=False 면 엄격한 환경(훅 끔 · 안쪽 저장소 안 보기 · 전송 막기, 6차 재검토)으로 돌고
    hooks=True(commit 만)면 사용자의 훅 · 전송이 그대로 돈다. internal=True(스냅샷 · 되돌리기 안) 면 core.autocrlf=false 로 바이트
    그대로 다룬다.
    Run git once (Popen, output threads, wait). Past the limit the whole process tree is killed (agentic_exec._kill_tree)
    and GitTimeout raised. ok=None skips the exit-code check; hooks=False runs in the strict environment (hooks off, nested
    repositories ignored, no transport; phase 6 re-review) while hooks=True (commit only) keeps the user's hooks and
    transports; internal=True (inside snapshot and restore) adds core.autocrlf=false so bytes pass through unchanged."""
    ex = _ex()
    cmd = [_git_exe(), "-c", "core.safecrlf=false", "-c", "core.quotepath=off", "-c", "submodule.recurse=false"]
    if internal:
        cmd += ["-c", "core.autocrlf=false"]
    cmd += [str(a) for a in args]
    extra = {"creationflags": ex._NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    try:
        proc = subprocess.Popen(cmd, cwd=folder, env=_env(index, literal, strict=not hooks),
                                stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, **extra)
    except (OSError, ValueError) as e:
        raise GitError(f"git 을 실행하지 못했습니다: {e}") from e
    out, err = bytearray(), bytearray()
    threads = [threading.Thread(target=_drain, args=(proc.stdout, out), daemon=True, name="ai365-git-out"),
               threading.Thread(target=_drain, args=(proc.stderr, err), daemon=True, name="ai365-git-err")]
    if data is not None:
        threads.append(threading.Thread(target=_feed, args=(proc.stdin, data), daemon=True, name="ai365-git-in"))
    for t in threads:
        t.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        ex._kill_tree(proc)
        try:
            proc.wait(timeout=JOIN_SEC)
        except subprocess.TimeoutExpired:
            pass
        for t in threads:
            t.join(timeout=1.0)
        raise GitTimeout(f"git {_verb(args)} 이(가) {timeout:g}초 안에 끝나지 않아 멈췄습니다") from None
    for t in threads:
        t.join(timeout=JOIN_SEC)   # 훅이 띄운 손자 프로세스가 파이프를 쥐고 있어도 오래 기다리지 않는다 / never wait long
    r = subprocess.CompletedProcess(cmd, proc.returncode, bytes(out), bytes(err))
    if ok is not None and r.returncode not in ok:
        raise GitError(f"git {_verb(args)} 실패: {_first_line(r)}")
    return r


def _split_z(b: bytes | None) -> list[bytes]:
    return [x for x in (b or b"").split(b"\0") if x]


def _repo(folder) -> tuple[str, str]:
    """(작업 트리 맨 위 폴더, git 폴더). 폴더에 .git 이 있고 그 폴더가 저장소의 맨 위일 때만(빈 .git 때문에 부모 저장소를
    잡지 않게). 아니면 GitError.
    (work-tree root, git dir), only when the folder holds .git and is the repository's top level (so a stray .git never
    makes us act on a parent repository); GitError otherwise. 6차 재검토: 저장소 설정을 믿을 수 없으면(repo_trust) GitUntrusted
    (저장소가 아닌 폴더처럼 다룬다) / phase 6 re-review: an untrusted repository config raises GitUntrusted (treated as no repository)."""
    raw = str(folder if folder is not None else "").strip()
    if not raw or "\x00" in raw:
        raise GitError(NOT_REPO)
    try:
        root = os.path.realpath(raw)
    except (OSError, ValueError) as e:
        raise GitError(NOT_REPO) from e
    if not os.path.isdir(root) or not os.path.exists(os.path.join(root, ".git")):
        raise GitError(NOT_REPO)
    pre = _precheck(root)   # include · 네트워크 gitdir 면 git 을 부르지 않는다 / no git at all for includes or network gitdirs
    if pre:
        raise GitUntrusted(Trust(repo=True, items=(pre,)).off_note())
    r = _run(root, ["rev-parse", "--show-toplevel", "--absolute-git-dir"], ok=None, timeout=15)
    if r.returncode != 0:
        raise GitError(f"git 저장소를 열 수 없습니다: {_first_line(r)}")
    lines = [ln.strip() for ln in _decode(r.stdout).splitlines() if ln.strip()]
    if len(lines) < 2:
        raise GitError(NOT_REPO)
    if os.path.normcase(os.path.realpath(lines[0])) != os.path.normcase(root):
        raise GitError("작업 폴더가 git 저장소의 맨 위 폴더가 아닙니다")
    t = repo_trust(root)   # 판정은 캐시된다(설정 파일 · 색인이 그대로면 git 을 다시 부르지 않는다) / cached while the files are unchanged
    if not t.server_ok:
        raise GitUntrusted(t.off_note())
    return root, os.path.realpath(lines[1])


def _head(root: str) -> str | None:
    """HEAD 커밋 해시(전체), 첫 커밋 전이면 None('^' 없이) / the full HEAD hash, None before the first commit (no '^')"""
    r = _run(root, ["rev-parse", "--verify", "-q", "HEAD"], ok=None)
    out = _decode(r.stdout).strip()
    return out if r.returncode == 0 and out else None


def _branch(root: str) -> str | None:
    """지금 브랜치 이름(첫 커밋 전이어도), 분리된 HEAD 면 None / the current branch (also before the first commit), None when detached"""
    r = _run(root, ["symbolic-ref", "--short", "-q", "HEAD"], ok=None)
    out = _decode(r.stdout).strip()
    return out if r.returncode == 0 and out else None


def _temp_index(gitdir: str) -> str:
    path = os.path.join(gitdir, f"ai365-index-{os.getpid()}-{next(_SEQ)}")
    _drop_index(path)   # 이전 프로세스가 남긴 같은 이름 / a leftover with the same name
    return path


def _drop_index(path: str) -> None:
    for p in (path, path + ".lock"):
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
        except OSError:
            logger.warning("임시 인덱스를 지우지 못했습니다: %s", p)


def _sweep_indexes(gitdir: str) -> None:
    """한 시간 넘게 남은 임시 인덱스(멈춘 프로세스의 것)를 지운다 / remove temp indexes left for over an hour"""
    cutoff = time.time() - STALE_INDEX_SEC
    try:
        names = os.listdir(gitdir)
    except OSError:
        return
    for n in names:
        if not n.startswith("ai365-index-"):
            continue
        p = os.path.join(gitdir, n)
        try:
            if os.path.isfile(p) and os.path.getmtime(p) < cutoff:
                os.remove(p)
        except OSError:
            continue


def _read_tree(head: str | None) -> list[str]:
    return ["read-tree", "--no-recurse-submodules", head] if head else ["read-tree", "--no-recurse-submodules", "--empty"]


def _add_all(root: str, index: str) -> None:
    """임시 인덱스에 작업 트리 전부(무시 파일 제외). 읽을 수 없는 경로(잠긴 파일 · 커밋 없는 안쪽 저장소)는 건너뛰고 로그만.
    The whole work tree into the temp index (ignored files excluded); unreadable paths are skipped and only logged."""
    r = _run(root, ["add", "-A", "--ignore-errors", "."], index=index, timeout=LONG_TIMEOUT, ok=(0, 1), internal=True)
    if r.returncode == 1:
        lines = [ln.strip() for ln in _decode(r.stderr).splitlines() if ln.strip()]
        logger.warning("체크포인트: 읽지 못한 경로를 건너뛰었습니다: %s", " / ".join(lines[:6])[:600])


def _paths(b: bytes | None) -> list[str]:
    return [_decode(p) for p in _split_z(b)]


def _outside(root: str, paths) -> list[str]:
    """부모 폴더의 실제 경로(링크 · 정션을 푼 것, agentic_exec.inside)가 저장소 밖인 경로. 폴더마다 한 번만 본다.
    Paths whose parent folder really lives outside the repository (links resolved, agentic_exec.inside); one check per folder."""
    ex = _ex()
    seen: dict[str, bool] = {}
    out = []
    for p in paths:
        parent = posixpath.dirname(p)
        if not parent:
            continue
        ok = seen.get(parent)
        if ok is None:
            ok = seen[parent] = ex.inside(os.path.join(root, *parent.split("/")), [root])
        if not ok:
            out.append(p)
    return out


def _drop_unsafe(root: str, index: str) -> list[str]:
    """임시 인덱스에서 저장소 밖을 가리키는 링크 아래 경로와 이 서버의 비밀 설정 파일을 뺀다 → 뺀 경로
    Remove paths below outside-pointing links and this server's secrets file from the temp index → the removed paths"""
    ex = _ex()
    raw = _split_z(_run(root, ["ls-files", "-z", "--cached"], index=index, timeout=LONG_TIMEOUT, internal=True).stdout)
    by_path = {_decode(b): b for b in raw}
    drop = set(_outside(root, list(by_path)))
    drop |= {p for p in by_path if ex._maybe_protected(os.path.join(root, *p.split("/")))}
    if drop:
        body = b"".join(by_path[p] + b"\0" for p in sorted(drop))
        _run(root, ["update-index", "--force-remove", "-z", "--stdin"], index=index, data=body, internal=True)
    return sorted(drop)


def _sid(session_id) -> str:
    sid = str(session_id or "").strip()
    if not _SID_RE.match(sid):
        raise GitError("세션 id 가 올바르지 않습니다")
    return sid


def _one_line(s, cap: int) -> str:
    return re.sub(r"\s+", " ", str(s if s is not None else "")).strip()[:cap]


def _read(full: str) -> bytes:
    with open(full, "rb") as f:
        return f.read()


def _tree_entries(root: str, treeish: str) -> list[tuple[str, str, str, str]]:
    """트리의 모든 항목 (모드, 종류, 해시, 경로), ls-tree -r -z / every entry of a tree (mode, type, oid, path)"""
    r = _run(root, ["ls-tree", "-r", "-z", "--full-tree", treeish], timeout=LONG_TIMEOUT)
    out = []
    for rec in _split_z(r.stdout):
        meta, _sep, path = rec.partition(b"\t")
        parts = meta.split()
        if len(parts) == 3 and path:
            out.append((_decode(parts[0]), _decode(parts[1]), _decode(parts[2]), _decode(path)))
    return out


# ────────────────────────────────────────────────────────
# 저장소 신뢰 판정(6차 재검토, 2026-12-27) / repository trust (phase 6 re-review)
# ────────────────────────────────────────────────────────
# 지키려는 것: 승인 없이 도는 git(bash 의 안전 목록 git · 이 모듈의 호출)이 (1) 에이전트가 쓸 수 있는 파일이나 저장소 설정이 지정한
# 프로그램을 돌리지 않고 (2) 허용 폴더 밖을 읽지 않는다. 저장소 설정(.git/config · 그 include · 안쪽 저장소의 설정)은 받아 온 압축 파일 ·
# 복제한 저장소처럼 적대적일 수 있다. 그래서 금지 목록이 아니라 허용 목록이다: 저장소 범위의 설정(local · worktree, 그리고 에이전트가 쓸 수
# 있는 곳에 놓인 전역 · 시스템 설정 파일)의 모든 키가 TRUST_* 의 '무해하다고 아는 키'여야 믿는다. 드라이버는 Git LFS 가 쓰는 값과 글자
# 그대로 같을 때만. 전역 · 시스템 설정은 사용자의 것이라 믿는다. 그 밖에 .git 의 위치(링크 · gitdir 파일 · commondir), 안쪽 저장소(색인의
# gitlink, 그 설정도 같은 규칙으로), 색인 경로의 '..', 명령 PATH 의 에이전트가 쓸 수 있는 폴더를 본다. bash 판정은 여기에 더해 맨 위
# 폴더 · alternates · 맨 위의 바깥 링크가 허용 폴더 밖을 읽게 하지 않는지 본다(Trust.auto_ok). 판정은 지켜보는 파일의 (mtime · 크기 ·
# 번호)가 그대로이고 TRUST_TTL_SEC 안이면 캐시를 쓴다.
# What it protects: git that runs without an approval (safe-list git in bash and this module's calls) must (1) never run a
# program named by files the agent can write or by repository config, and (2) never read outside the allowed folders.
# Repository config (.git/config, its includes, nested repositories' config) may be hostile, like a downloaded archive or a
# cloned repository, so this is an allow list, not a deny list: every key of the repository-scope config (local and worktree,
# plus global or system config files lying where the agent can write) must be a key known to be harmless (TRUST_*); drivers
# only when the value is exactly what Git LFS writes. Global and system config belongs to the user and is trusted. The .git
# location (links, gitdir files, commondir), nested repositories (index gitlinks, their config under the same rules), '..'
# in index paths and agent-writable PATH folders are checked too. The bash check also needs the top folder, alternates and
# outside links at the top to keep reads inside the allowed folders (Trust.auto_ok). A verdict is cached while its watched
# files keep their (mtime, size, id), for TRUST_TTL_SEC at most.

TRUST_TTL_SEC = 30.0          # 캐시 최대 수명 / the longest a cached verdict lives
TRUST_CALL_SEC = 10           # 판정용 git 호출 하나의 시간 제한 / the time limit of one verdict git call
TRUST_CACHE_MAX = 256
NESTED_DEPTH = 3              # 안쪽 저장소를 따라 들어가는 깊이 / how deep nested repositories are followed
NESTED_MAX = 32               # 한 판정에서 보는 안쪽 저장소 수 상한(넘으면 믿지 않는다) / nested repositories checked at most
ALT_DEPTH = 5                 # alternates 를 따라가는 깊이(git 과 같다) / alternates depth, as git
INDEX_SCAN_MAX = 256 * 1024 * 1024   # 이보다 큰 색인은 훑지 않고 git ls-files 로 / larger indexes go straight to git ls-files

# 값과 상관없이 믿는 두 마디 키(프로그램 · 경로 · 원격 동작을 정하지 않는다). 아래 '덮어 끄는 키'는 GIT_HARDEN · GIT_STRICT 가 명령줄
# 설정으로 다시 정해 저장소 값이 쓰이지 않는다(commit 은 사용자의 훅을 그대로 쓴다)
# Two-part keys trusted whatever their value (no program, path or remote behaviour). The 'overridden' keys are set again on the
# command line by GIT_HARDEN and GIT_STRICT, so the repository value is never used (commit keeps the user's hooks)
TRUST_KEYS = frozenset({
    "core.filemode", "core.logallrefupdates", "core.symlinks", "core.ignorecase", "core.autocrlf", "core.eol", "core.safecrlf",
    "core.precomposeunicode", "core.quotepath", "core.longpaths", "core.fscache", "core.untrackedcache", "core.protectntfs",
    "core.protecthfs", "core.sparsecheckout", "core.sparsecheckoutcone", "core.whitespace", "core.abbrev", "core.commentchar",
    "core.commentstring", "core.trustctime", "core.checkstat", "core.preloadindex", "core.splitindex", "core.multipackindex",
    "core.commitgraph", "core.hidedotfiles", "core.compression", "core.loosecompression", "core.bigfilethreshold",
    "core.warnambiguousrefs", "core.sharedrepository", "core.filesreflocktimeout", "core.packedrefstimeout",
    "core.checkroundtripencoding", "core.restrictinheritedhandles", "core.fsync", "core.fsyncmethod", "core.fsyncobjectfiles",
    "core.maxtreedepth", "core.createobject", "core.packedgitwindowsize", "core.packedgitlimit", "core.deltabasecachelimit",
    "core.notesref",
    # 덮어 끄는 키 / overridden keys
    "core.hookspath", "core.fsmonitor", "core.fsmonitorhookversion", "diff.ignoresubmodules", "diff.submodule",
    "status.submodulesummary", "submodule.recurse", "log.showsignature",
    "init.defaultbranch", "remote.pushdefault", "branch.autosetupmerge", "branch.autosetuprebase", "branch.sort",
    "merge.ff", "merge.conflictstyle", "merge.renames", "merge.renormalize", "merge.stat", "merge.log", "merge.verbosity",
    "merge.directoryrenames", "merge.autostash", "merge.defaulttoupstream", "merge.branchdesc",
    "fetch.prune", "fetch.prunetags", "fetch.recursesubmodules", "fetch.writecommitgraph", "fetch.parallel",
    "fetch.fsckobjects", "fetch.output", "fetch.showforcedupdates", "fetch.unpacklimit", "fetch.all",
    "diff.renames", "diff.algorithm", "diff.colormoved", "diff.colormovedws", "diff.mnemonicprefix", "diff.noprefix",
    "diff.context", "diff.interhunkcontext", "diff.indentheuristic", "diff.renamelimit", "diff.statgraphwidth",
    "diff.statnamewidth", "diff.wordregex", "diff.suppressblankempty", "diff.relative", "diff.dirstat",
    "diff.autorefreshindex", "diff.srcprefix", "diff.dstprefix",
    "blame.coloring", "blame.date", "blame.showemail", "blame.blankboundary", "blame.showroot", "blame.markunblamablelines",
    "blame.markignoredlines", "commit.gpgsign", "commit.verbose", "commit.cleanup", "commit.status", "tag.gpgsign",
    "tag.sort", "tag.forcesignannotated", "gpg.format", "submodule.active", "submodule.fetchjobs",
    "submodule.propagatebranches", "maintenance.auto", "maintenance.strategy", "i18n.commitencoding",
    "i18n.logoutputencoding", "worktree.guessremote", "notes.displayref", "notes.rewriteref", "notes.rewritemode",
})
# 두 마디 키를 변수와 상관없이 믿는 섹션(TRUST_DENY 빼고) / sections whose two-part keys are trusted (minus TRUST_DENY)
TRUST_SECTIONS = frozenset({"user", "pull", "push", "color", "gui", "advice", "gc", "pack", "index", "status", "log", "rebase",
                            "feature", "rerere", "gitflow"})
# 그 섹션 안에서도 프로그램을 정하는 키(병합 전략 = git-merge-<이름> 실행, gc 의 훅) / keys there that name a program
TRUST_DENY = frozenset({"pull.twohead", "pull.octopus", "gc.recentobjectshook"})
# remote.<이름>.<변수>: 주소 · 가져오기 규칙 등(uploadpack · receivepack · vcs · proxy · promisor 는 아니다)
# remote.<name>.<var>: addresses and fetch rules (not uploadpack, receivepack, vcs, proxy or promisor)
TRUST_REMOTE = frozenset({"url", "pushurl", "fetch", "push", "tagopt", "prune", "prunetags", "mirror", "skipdefaultupdate",
                          "skipfetchall", "followremotehead", "gh-resolved", "lfsurl", "lfspushurl"})
TRUST_SUBMODULE = frozenset({"url", "active", "branch", "fetchrecursesubmodules", "shallow"})   # + update = none | checkout
TRUST_LFS = frozenset({"repositoryformatversion", "url", "pushurl", "locksverify", "fetchinclude", "fetchexclude",
                       "allowincompletepush", "skipdownloaderrors", "batch", "concurrenttransfers", "activitytimeout",
                       "dialtimeout", "tlstimeout", "keepalive", "pruneoffsetdays", "fetchrecentrefsdays",
                       "fetchrecentcommitsdays", "fetchrecentalways", "fetchrecentremoterefs", "setlockablereadonly"})
TRUST_LFS_TRANSFER = frozenset({"maxretries", "maxretrydelay", "maxverifies"})
# Git LFS 가 저장소 · 전역 설정에 쓰는 드라이버 값(글자 그대로만, 경로 · 셸 문법이 끼면 아니다)
# The driver values Git LFS writes into repository or global config (exactly; any path or shell syntax fails)
TRUST_DRIVERS = {"filter.lfs.clean": frozenset({"git-lfs clean -- %f"}),
                 "filter.lfs.smudge": frozenset({"git-lfs smudge -- %f", "git-lfs smudge --skip -- %f"}),
                 "filter.lfs.process": frozenset({"git-lfs filter-process", "git-lfs filter-process --skip"}),
                 "filter.lfs.required": frozenset({"true"}),
                 "diff.lfs.textconv": frozenset({"cat"})}
_FALSE = frozenset({"false", "no", "off", "0", ""})
_BOOL = _FALSE | {"true", "yes", "on", "1"}
# 판정 항목의 분류 / item categories
_CONFIG_CATS = frozenset({"config", "nested", "path", "error"})     # 프로그램을 돌릴 수 있다 / could run a program
_LAYOUT_CATS = frozenset({"layout", "index", "error"})              # 저장소 자료가 다른 곳을 가리킨다 / the repository data points elsewhere
_INSIDE_CATS = frozenset({"top", "alternates", "junction"})         # 읽기가 허용 폴더 밖으로 간다(bash 만) / reads leave (bash only)
_NOT_REPO_RE = re.compile(r"not a git repository|cannot use bare repository", re.IGNORECASE)
_DOTDOT_RE = re.compile(rb"\.\.(?:[\\/]|\x00)")
_GITLINK_MODE = b"\x00\x00\xe0\x00"     # 색인 항목의 모드 160000(big-endian) / mode 160000 in an index entry
_SHOW_SUB_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_HIDE_SUB = frozenset({"http", "url", "credential", "includeif", "lfs"})   # 하위 이름이 주소인 섹션 / subsections holding addresses
CHECK_FAILED = "설정 확인 실패"
# 저장소 설정 파일의 include 절: git 을 부르기 전에 글로 먼저 본다. git 은 모든 명령에서 include 를 따라 읽고, Windows 에서 네트워크 경로
# (//호스트/공유)면 그 호스트에 접속하며 로그인 정보(NTLM)를 보낸다(스스로 공격해 찾음) → 이런 저장소에서는 판정용 git 도 부르지 않는다
# An include section in a repository config file, looked for as text before git starts: git follows includes in every command,
# and on Windows a network path (//host/share) connects to that host and sends login credentials (NTLM) (found in the
# self-attack), so not even the verdict's git runs in such a repository
# 6차 재검토(2026-12-27): 줄 맨 앞의 [include 만 보면 같은 줄에 붙인 헤더([core][include]) · BOM 뒤 · CR 로 나눈 줄이 지나간다(실측: git 은
# 셋 다 따라 읽었다) → 글 어디에 있든 '[include' 가 보이면 걸고, 값이 네트워크 경로(// · \\\\)로 시작하는 줄도 건다(include 가 아니어도
# 그런 저장소에서는 git 을 부르지 않는다). 값 속에 '[include' 글자가 든 정상 설정은 묻게 되지만 닫힌 쪽이다.
# Phase 6 re-review: matching only a line-leading [include let a same-line header ([core][include]), a header after a BOM and
# CR-separated lines through (git followed all three, measured). So '[include' anywhere in the text is a hit, and so is any value
# starting with a network path (// or \\\\): git is never started in such a repository. A value that merely contains '[include'
# now asks too, which fails closed.
_INCLUDE_RE = re.compile(rb"\[[ \t]*include", re.IGNORECASE)
_UNC_VALUE_RE = re.compile(rb"=[ \t]*\"?(?://|\\\\)")
CONFIG_SCAN_MAX = 4 * 1024 * 1024
# 사용자의 전역 · 시스템 설정 가운데 프로그램을 돌리는 키(읽기 명령 · 이 모듈의 호출이 돌린다): 값 속 경로가 허용 폴더 안이면 에이전트가
# 그 프로그램을 바꿔 끼울 수 있다 / program-running keys in the user's global or system config (run by read commands and this module):
# a path inside the allowed folders in the value lets the agent swap that program
_PROGRAM_KEY_RE = re.compile(r"^(?:diff\.external|diff\..+\.(?:command|textconv)|filter\..+\.(?:clean|smudge|process)"
                             r"|gpg\.program|gpg\..+\.program)$", re.IGNORECASE)
_MSYS_DRIVE_RE = re.compile(r"^/([A-Za-z])(?=/|$)")


def key_trusted(key: str, value) -> bool:
    """저장소 범위 설정 키 하나를 믿는가(git config --list 의 꼴: 섹션 · 변수는 소문자, 하위 이름은 그대로). value None = 값 없는 키(참).
    core.worktree 는 여기서 보지 않는다(판정이 맨 위 폴더 일치로 본다). extensions 는 worktreeconfig 만(이 PC 의 실제 저장소 2곳, Claude 의
    작업 트리 도구가 쓴다), core.repositoryformatversion 은 0 · 1, core.bare 는 거짓만.
    Is one repository-scope config key trusted (git config --list form: lower-case section and variable, subsection as is)?
    value None = a key without a value (true). core.worktree is not judged here (the verdict checks the top folder match).
    extensions: worktreeconfig only (two real repositories on this PC, written by Claude's worktree tooling);
    core.repositoryformatversion 0 or 1; core.bare false only."""
    parts = str(key or "").split(".")
    if len(parts) < 2:
        return False
    sec, var = parts[0].lower(), parts[-1].lower()
    val = None if value is None else str(value)
    low = (val or "").strip().lower()
    if len(parts) == 2:
        name = f"{sec}.{var}"
        if name == "core.repositoryformatversion":
            return low in ("0", "1")
        if name == "core.bare":
            return val is not None and low in _FALSE
        if name == "extensions.worktreeconfig":
            return val is None or low in _BOOL
        if name in TRUST_KEYS:
            return True
        if sec == "lfs":
            return var in TRUST_LFS
        return sec in TRUST_SECTIONS and name not in TRUST_DENY
    sub = ".".join(parts[1:-1])
    if sec == "remote":
        return var in TRUST_REMOTE
    if sec == "branch":
        return var != "mergeoptions"          # 병합 옵션은 전략 프로그램을 고를 수 있다 / may pick a strategy program
    if sec == "submodule":
        if var == "update":
            return low in ("none", "checkout")   # '!명령' 은 아니다 / never '!command'
        return var in TRUST_SUBMODULE
    if sec in ("filter", "diff"):
        allowed = TRUST_DRIVERS.get(f"{sec}.{sub}.{var}")
        return allowed is not None and val in allowed
    if sec == "lfs":
        if sub.lower() == "transfer":
            return var in TRUST_LFS_TRANSFER
        return var in ("access", "locksverify") and sub.split(".")[0].lower() not in ("customtransfer", "extension")
    if sec == "color":
        return True
    if sec == "maintenance":
        return var in ("enabled", "schedule")
    if sec == "notes":
        return sub.lower() == "rewrite"
    return sec == "gitflow"


def show_key(key: str) -> str:
    """화면 · 로그에 보일 키 이름(하위 이름이 주소일 수 있는 섹션 · 이상한 하위 이름은 * 로) / a key name to show, risky subsections as *"""
    parts = str(key or "").split(".")
    if len(parts) < 3:
        return str(key or "")[:60]
    sec, var, sub = parts[0], parts[-1], ".".join(parts[1:-1])
    if sec.lower() in _HIDE_SUB or not _SHOW_SUB_RE.match(sub):
        sub = "*"
    return f"{sec}.{sub}.{var}"[:80]


@dataclass(frozen=True)
class Trust:
    """저장소 신뢰 판정. repo = 저장소 안인가(아니면 돌릴 설정이 없어 늘 믿는다), items = ((분류, 이름), …) 확인되지 않은 것들,
    top = 작업 트리 맨 위 폴더. server_ok = 이 모듈이 git 을 불러도 된다, auto_ok = bash 의 안전 목록 git 이 승인 없이 돌아도 된다.
    A repository trust verdict: repo = inside a repository (outside one there is no config to run, so always trusted), items =
    ((category, label), …) of what failed, top = the work tree top. server_ok = this module may call git; auto_ok = a safe-list
    git command in bash may run without an approval."""
    repo: bool
    items: tuple = ()
    top: str = ""

    def _has(self, cats) -> bool:
        return any(c in cats for c, _ in self.items)

    @property
    def config_ok(self) -> bool:
        return not self._has(_CONFIG_CATS)

    @property
    def layout_ok(self) -> bool:
        return not self._has(_LAYOUT_CATS)

    @property
    def inside_ok(self) -> bool:
        return not self._has(_INSIDE_CATS)

    @property
    def server_ok(self) -> bool:
        return self.config_ok and self.layout_ok

    @property
    def auto_ok(self) -> bool:
        return not self.items

    def names(self, cats=None, limit: int = 3) -> list[str]:
        out: list[str] = []
        for c, label in self.items:
            if (cats is None or c in cats) and label not in out:
                out.append(label)
        return out[:limit]

    def ask_note(self) -> str:
        """승인 카드에 실을 까닭(bash) / the reason for the approval card (bash)"""
        if self._has(_CONFIG_CATS):
            return f"이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다({', '.join(self.names(_CONFIG_CATS))})"
        if self.items:
            return f"이 저장소가 허용 폴더 밖을 가리키는 부분이 있어 묻습니다({', '.join(self.names())})"
        return ""

    def off_note(self) -> str:
        """이 모듈의 git 기능을 끈 까닭(세션에 한 번 알린다) / why this module's git features are off (told once a session)"""
        names = ", ".join(self.names(_CONFIG_CATS | _LAYOUT_CATS) or self.names())
        return (f"이 폴더의 git 저장소에 확인되지 않은 설정이 있어({names}) 이 세션에서는 체크포인트 · 변경 목록 · 되돌리기 · 커밋을 "
                "끕니다. git 명령은 실행할 때마다 승인을 받습니다.")


class _CheckFailed(Exception):
    """판정용 git 호출이 실패 · 시간 초과(믿지 않는다) / a verdict git call failed or timed out (not trusted)"""


_TRUST_CACHE: dict[tuple, tuple[float, tuple, Trust]] = {}
_TRUST_LOCK = threading.Lock()
_ROOTS_SEEN: dict[str, tuple[str, ...]] = {}   # 폴더 → bash 판정이 쓴 허용 폴더(이 모듈의 기본 허용 폴더에 더한다) / roots seen per folder


def _sig(path: str):
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return None
    return st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0)


def _watch(watch: dict, path: str) -> None:
    """판정이 기대는 파일 · 폴더를 적는다(처음 본 때의 상태, 없음도) / note a file or folder the verdict depends on (absence too)"""
    if path and path not in watch:
        watch[path] = _sig(path)


def _call(git: str, args, cwd: str, env: dict) -> tuple[int, bytes, bytes]:
    """판정용 git 한 번(작업 개체 · 시간 제한, 오류 글은 영어로) / one verdict git call (contained, time-limited, English errors)"""
    e = dict(env)
    e["LC_ALL"] = "C"
    e["LANGUAGE"] = "C"
    try:
        rc, out, err, timed_out = _ex().run_contained([git, *args], timeout=TRUST_CALL_SEC, cwd=cwd, env=e)
    except (OSError, ValueError) as exc:
        raise _CheckFailed(f"git 을 실행하지 못함: {exc}") from exc
    if timed_out:
        raise _CheckFailed(f"git {args[0]} 시간 초과")
    return (rc if rc is not None else -1), out or b"", err or b""


def _parse_config(out: bytes) -> list[tuple[str, str, str, str | None]]:
    """git config --list --show-scope --show-origin --null → [(범위, 출처, 키, 값|None)] / the listing as tuples"""
    toks = out.split(b"\0")
    entries, i = [], 0
    while i + 2 < len(toks):
        scope, origin, kv = toks[i], toks[i + 1], toks[i + 2]
        i += 3
        key, sep, val = kv.partition(b"\n")
        entries.append((_decode(scope), _decode(origin), _decode(key), _decode(val) if sep else None))
    if any(toks[i:]):
        raise _CheckFailed("git config 목록을 읽지 못함")
    return entries


def _agent_writable(path: str, roots) -> bool:
    """설정 파일이 에이전트가 쓸 수 있는 곳(허용 폴더 안, .git 밖)인가. 어디인지 모르면 쓸 수 있다고 본다
    Does a config file lie where the agent can write (inside the allowed folders, outside .git)? Unknown counts as writable"""
    if not path or not os.path.isabs(path) or _unc(path):
        return True
    real = os.path.realpath(path)
    return _ex().inside(real, roots) and not _ex().in_git_dir(real)


def _unc(path) -> bool:
    """네트워크 · 장치 경로(\\\\ · // 로 시작)인가. 파일 시스템에 묻지 않는다: 묻는 순간 그 호스트에 접속한다(Windows 는 로그인 정보도 보낸다)
    A network or device path (starting with \\\\ or //)? Never asked of the file system: asking connects to that host (and Windows
    sends login credentials)"""
    s = str(path or "").strip().strip("\"'")
    return s.startswith(("\\\\", "//"))


def _program_inside(value, folder: str, roots) -> bool:
    """사용자 설정의 프로그램 값(셸이 도는 명령 글)에 허용 폴더 안 경로 · 작업 폴더 기준 상대 경로 · 네트워크 경로가 있는가(Git Bash 꼴
    /c/… 은 C:/… 로 본다). 경로 조각이 없는 이름(pdftotext · git-lfs)은 PATH 로 찾고 PATH 는 따로 본다
    Does a program value from the user's config hold a path inside the allowed folders, one relative to the work folder or a
    network path (Git Bash /c/… counts as C:/…)? Bare names (pdftotext, git-lfs) are found on PATH, which is checked apart"""
    text = str(value or "").strip()
    try:
        words = shlex.split(text, posix=False)
    except ValueError:
        return True
    # 값 전체도 경로 하나로 본다(설정 파일의 따옴표는 git 이 벗겨 공백 든 경로가 한 낱말로 오지 않는다)
    # the whole value counts as one path too (git strips config-file quotes, so a path with spaces is not one word)
    for w in [text, *words]:
        w = w.strip("\"'")
        if not w or not re.search(r"[\\/]", w):
            continue
        if _unc(w):
            return True
        m = _MSYS_DRIVE_RE.match(w)
        if m:
            w = f"{m.group(1)}:{w[2:] or '/'}"
        if _ex().inside(w if os.path.isabs(w) else os.path.join(folder, w), roots):
            return True
    return False


def _precheck(anchor) -> tuple[str, str] | None:
    """git 을 부르기 전에 글로 보는 것 → (분류, 이름) 또는 None: 저장소 설정 파일(config · config.worktree, gitdir 파일 · commondir 를 따라)의
    include 절, 네트워크 경로를 가리키는 gitdir · commondir. 걸리면 판정용 git 도 부르지 않는다
    What is read as text before git starts → (category, label) or None: include sections in the repository's config files
    (config, config.worktree, following a gitdir file and commondir) and a gitdir or commondir pointing at a network path. A hit
    means not even the verdict's git runs"""
    if anchor is None:
        return None
    dot = os.path.join(anchor, ".git")
    dirs: list[str] = []
    if os.path.isdir(dot):
        dirs.append(dot)
    else:
        first = (_read_small(dot).splitlines() or [""])[0]
        m = re.match(r"^gitdir:\s*(.+)$", first)
        if not m:
            return None   # git 이 다룬다(저장소가 아니라고 본다) / git deals with it (not a repository)
        gd = m.group(1).strip()
        if _unc(gd):
            return ("layout", ".git 위치")
        dirs.append(gd if os.path.isabs(gd) else os.path.join(anchor, gd))
    cd = _read_small(os.path.join(dirs[0], "commondir"))
    if cd:
        if _unc(cd):
            return ("layout", ".git 위치")
        dirs.append(cd if os.path.isabs(cd) else os.path.join(dirs[0], cd))
    for d in dirs:
        for name in ("config", "config.worktree"):
            f = os.path.join(d, name)
            try:
                if os.path.getsize(f) > CONFIG_SCAN_MAX:
                    return ("config", "include")
                with open(f, "rb") as fh:
                    data = fh.read()
            except OSError:
                continue
            if _INCLUDE_RE.search(data):
                return ("config", "include")
            if _UNC_VALUE_RE.search(data):
                return ("config", "네트워크 경로")
    return None


def _path_writable(env: dict, roots) -> bool:
    """명령 PATH 에 에이전트가 쓸 수 있는 폴더(상대 항목 = 작업 폴더 기준, 허용 폴더 안)가 있는가: git 이 부르는 드라이버(git-lfs · 사용자의
    textconv · gpg …)를 거기 심을 수 있다 / does the command PATH hold an agent-writable folder (relative entries count from the work
    folder, or inside the allowed folders)? Drivers git starts (git-lfs, the user's textconv, gpg …) could be planted there"""
    raw = next((v for k, v in env.items() if str(k).upper() == "PATH"), "") or ""
    for d in str(raw).split(os.pathsep):
        d = d.strip().strip('"')
        if d and (not os.path.isabs(d) or _ex().inside(d, roots)):
            return True
    return False


def _is_link(path: str) -> bool:
    """심볼릭 링크 · 정션인가(없으면 False) / a symlink or junction (False when missing)"""
    try:
        return os.path.islink(path) or bool(getattr(os.path, "isjunction", lambda _p: False)(path))
    except (OSError, ValueError):
        return False


def _read_small(path: str) -> str:
    try:
        with open(path, "rb") as f:
            return f.read(4096).decode("utf-8", "replace").strip()
    except OSError:
        return ""


def _layout(anchor, top: str, gitdir: str, common: str, objects: str, roots, worktree_set: bool) -> list[tuple[str, str]]:
    """.git 이 제자리인가: 맨 위 폴더 = .git 이 있는 폴더(core.worktree 가 다른 곳이면 아니다), .git 폴더면 git 폴더 · 공용 폴더가 그것이고
    허용 폴더 안, gitdir 파일이면 연결된 작업 트리(<공용>/worktrees/<이름> + 그 gitdir 파일이 이 .git 을 가리킨다) 또는 흡수된 서브모듈
    (core.worktree 가 여기) 또는 허용 폴더 안. 객체 폴더는 공용 폴더 안(링크로 옮기지 않았다).
    Is .git where it should be: the top folder is the one holding .git (not when core.worktree points elsewhere); a .git folder
    is the git and common dir and inside the allowed folders; a gitdir file is a linked worktree (<common>/worktrees/<name>
    whose gitdir file points back here), an absorbed submodule (core.worktree back here) or inside the allowed folders. The
    objects folder lives in the common dir (not moved through a link). .git 자체나 설정 파일이 링크 · 정션이면 아니다: 이름이 .git 이 아닌
    곳으로 이어져 에이전트가 쓸 수 있다(.git 쓰기 막기는 실제 경로의 이름을 본다, 스스로 공격해 찾음) / .git itself or a config file being a
    link or junction fails too: it leads somewhere not named .git that the agent may write (the .git write guard looks at the real
    path's names; found in the self-attack)."""
    ex = _ex()

    def nc(p: str) -> str:
        return os.path.normcase(os.path.realpath(p))
    if anchor is None:
        return [("layout", ".git 위치")]
    if nc(top) != nc(anchor):
        return [("layout", "core.worktree" if worktree_set else ".git 위치")]
    dot = os.path.join(anchor, ".git")
    if _is_link(dot):
        return [("layout", ".git 링크")]
    for f in (os.path.join(common, "config"), os.path.join(gitdir, "config.worktree")):
        if _is_link(f):
            return [("layout", "config 링크")]
    if os.path.isdir(dot):
        if nc(dot) != nc(gitdir) or nc(gitdir) != nc(common) or not ex.inside(gitdir, roots):
            return [("layout", ".git 위치")]
    elif nc(gitdir) != nc(common):
        parent = os.path.dirname(nc(gitdir))
        back = _read_small(os.path.join(gitdir, "gitdir"))
        if os.path.basename(parent).lower() != "worktrees" or os.path.dirname(parent) != nc(common) or not back \
                or _unc(back) or nc(back) != nc(dot):
            return [("layout", ".git 위치")]
    elif not (worktree_set or ex.inside(gitdir, roots)):
        return [("layout", ".git 위치")]
    if not nc(objects).startswith(nc(common).rstrip("\\/") + os.sep):
        return [("layout", "objects")]
    return []


def _index_suspect(index: str, gitdir: str, watch: dict) -> bool:
    """색인(과 split index 의 sharedindex)에 gitlink(모드 160000) 나 '..' 경로가 있을 수 있는가. 바이트를 훑는 빠른 거름(100만 항목도
    수십 ms), 걸리면 git ls-files 로 정확히 본다. 색인 4판(경로 앞부분 압축)은 늘 정확히 본다
    Could the index (and split-index sharedindex files) hold a gitlink (mode 160000) or a '..' path? A fast byte scan; a hit
    is settled exactly with git ls-files. Index version 4 (prefix-compressed paths) is always checked exactly"""
    for f in [index, *sorted(glob.glob(os.path.join(glob.escape(gitdir), "sharedindex.*")))]:
        _watch(watch, f)
        try:
            if os.path.getsize(f) > INDEX_SCAN_MAX:
                return True   # 아주 큰 색인은 메모리로 읽지 않고 git 에 맡긴다 / a huge index is left to git, never read whole
            with open(f, "rb") as fh:
                data = fh.read()
        except FileNotFoundError:
            continue
        except OSError:
            return True
        if len(data) < 12 or data[:4] != b"DIRC" or struct.unpack(">I", data[4:8])[0] >= 4:
            return True
        if _GITLINK_MODE in data or _DOTDOT_RE.search(data) or _index_absolute(data):
            return True
    return False


INDEX_PARSE_MAX = 400_000   # 이보다 항목이 많으면 파이썬으로 훑지 않고 git 에 맡긴다 / beyond this git checks instead of a Python walk


def _index_absolute(data: bytes) -> bool:
    """색인(2 · 3판) 항목 가운데 절대 경로(/ · \\ 로 시작 · 드라이브 X:)가 있을 수 있는가. 6차 재검토(2026-12-27) 실측: 항목 경로가
    'C:/밖/secret.txt' · 'C:\\밖\\secret.txt' · '/Users/…/secret.txt' 면 '..' 가 없어도 git diff 가 그 폴더 밖 파일 내용을 내놓았다. 항목 머리
    (62바이트 + 3판의 확장 깃발 2바이트) 뒤의 이름 첫 글자만 본다. 모양이 틀리거나 항목이 아주 많으면 True(git ls-files 가 정확히 본다)
    Could an index (version 2 or 3) entry be an absolute path (leading / or \\, or a drive)? Measured in the phase 6 re-review:
    with such an entry git diff printed a file outside the folder although the path has no '..'. Only the first characters of each
    name are read; a malformed index or a very large one answers True so that git ls-files settles it"""
    try:
        ver, count = struct.unpack(">II", data[4:12])
    except struct.error:
        return True
    if count > INDEX_PARSE_MAX:
        return True
    pos, size = 12, len(data)
    for _ in range(count):
        if pos + 62 > size:
            return True
        flags = (data[pos + 60] << 8) | data[pos + 61]
        start = pos + 62 + (2 if (ver >= 3 and flags & 0x4000) else 0)
        n = flags & 0x0FFF
        if n == 0x0FFF:
            end = data.find(b"\0", start)
            if end < 0:
                return True
            n = end - start
        head = data[start:start + 2]
        if head[:1] in (b"/", b"\\") or head[1:2] == b":":
            return True
        # 항목 길이 = 머리 62 + 확장 깃발 + 이름, 널 1~8개로 8의 배수까지 채운다 / entry length padded with 1 to 8 NULs to a multiple of 8
        pos += (start - pos + n + 8) & ~7
    return False


def _list_index(git: str, top: str, env: dict) -> tuple[list[str], list[str]]:
    """색인 전체 → (gitlink 경로들, '..' 조각으로 저장소 밖을 가리키는 경로들). 실측: 색인 항목 '../x' · 'a/../../x' · '..\\x' 는 git diff
    가 폴더 밖 파일 내용을 내놓았다 / the whole index → (gitlink paths, paths escaping through a '..' component); measured: index
    entries '../x', 'a/../../x' and '..\\x' made git diff print a file outside the folder"""
    rc, out, _err = _call(git, ["ls-files", "--stage", "-z"], top, env)
    if rc != 0:
        raise _CheckFailed("git ls-files 실패")
    links, escapes = [], []
    for rec in out.split(b"\0"):
        # 대부분의 항목은 두 번의 바이트 검사로 넘긴다(10만 항목에서 파싱 시간을 줄인다) / most records pass two byte tests
        link = rec.startswith(b"160000 ")
        head = rec.partition(b"\t")[2][:2]
        # 절대 경로 항목(/ · \\ 로 시작 · 드라이브)도 저장소 밖을 가리킨다(6차 재검토) / absolute entries leave the repository too
        absolute = head[:1] in (b"/", b"\\") or head[1:2] == b":"
        if not link and not absolute and b".." not in rec:
            continue
        path = _decode(rec.partition(b"\t")[2])
        if link and path not in links:
            links.append(path)
        if absolute or ".." in path.replace("\\", "/").split("/"):
            escapes.append(path)
    return links, escapes


def _alternates_outside(objects: str, roots, watch: dict, depth: int = 0) -> bool:
    """objects/info/alternates 가 허용 폴더 밖 객체 저장소를 가리키는가(그 안의 alternates 도). 실측: 밖의 저장소 객체를 git show <해시> ·
    4자 앞부분으로 읽었다 / do objects/info/alternates (and theirs) point at an object store outside the allowed folders?
    Measured: git show <hash> and a 4-hex prefix read an outside repository's objects"""
    f = os.path.join(objects, "info", "alternates")
    _watch(watch, f)
    try:
        with open(f, "rb") as fh:
            text = fh.read(1 << 20).decode("utf-8", "replace")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith('"'):
            if len(s) < 2 or not s.endswith('"') or "\\" in s:
                return True   # C 따옴표 꼴은 풀지 않는다(닫힌 쪽) / C-quoted entries are not decoded (fails closed)
            s = s[1:-1]
        if _unc(s):
            return True   # 네트워크 경로는 풀지 않는다(접속한다) / a network path is never resolved (it would connect)
        p = s if os.path.isabs(s) else os.path.join(objects, s)
        if not _ex().inside(p, roots):
            return True
        if depth < ALT_DEPTH and _alternates_outside(os.path.realpath(p), roots, watch, depth + 1):
            return True
    return False


def _outside_links(top: str, roots) -> list[str]:
    """맨 위 폴더 바로 아래의 링크 · 정션 중 허용 폴더 밖을 가리키는 것. 실측: 정션 아래 추적 파일을 git diff 가 따라가 밖의 내용을 내놓았다
    (더 깊은 곳의 링크는 보지 않는다: 남은 위험) / links and junctions right under the top folder pointing outside; measured: git
    diff followed a junction to a tracked file and printed outside content (deeper links are not checked: a known gap)"""
    out = []
    try:
        with os.scandir(top) as it:
            for e in it:
                if e.name.lower() == ".git":
                    continue
                try:
                    link = e.is_symlink() or bool(getattr(e, "is_junction", lambda: False)())
                except OSError:
                    link = False
                if link and not _ex().inside(e.path, roots):
                    out.append(e.name)
    except OSError:
        pass
    return out


def _tracked_under(git: str, top: str, env: dict, name: str) -> bool:
    rc, out, _err = _call(git, ["ls-files", "-z", "--", ":(literal)" + name], top, env)
    return rc != 0 or bool(out.strip(b"\0"))


def _assess(folder: str, roots, git: str, env: dict, watch: dict, depth: int) -> Trust:
    """한 폴더의 판정(depth > 0 = 안쪽 저장소: PATH · 읽기 범위는 보지 않는다) / the verdict of one folder (depth > 0 = nested)"""
    ex = _ex()
    items: list[tuple[str, str]] = []
    anchor, p = None, folder
    while True:   # .git 을 가진 가장 가까운 폴더(없음도 지켜본다) / the nearest folder holding .git (absence watched too)
        dot = os.path.join(p, ".git")
        _watch(watch, dot)
        if os.path.lexists(dot):
            anchor = p
            break
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    # 두 호출은 서로 기대지 않아 함께 돌린다(첫 판정 시간을 줄인다). 설정 파일은 git 이 읽기 전의 상태를 적어 둔다
    # The two calls are independent, so they run together; the config file's state is noted before git reads it
    if anchor is not None and os.path.isdir(os.path.join(anchor, ".git")):
        for name in ("config", "config.worktree", "commondir"):
            _watch(watch, os.path.join(anchor, ".git", name))
    pre = _precheck(anchor)   # include · 네트워크 gitdir 는 git 을 부르기 전에 / includes and network gitdirs before any git
    if pre:
        return Trust(repo=True, items=(pre,))
    box: dict = {}

    def list_config() -> None:
        try:
            box["cfg"] = _call(git, ["config", "--list", "--show-scope", "--show-origin", "--null", "--includes"], folder, env)
        except BaseException as exc:  # noqa: BLE001 (아래에서 다시 올린다 / re-raised below)
            box["exc"] = exc
    th = threading.Thread(target=list_config, daemon=True, name="ai365-git-trust")
    th.start()
    try:
        rc, out, err = _call(git, ["rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir", "--git-common-dir",
                                   "--git-path", "index", "--git-path", "objects"], folder, env)
    finally:
        th.join(TRUST_CALL_SEC + JOIN_SEC)
    if rc != 0:
        if _NOT_REPO_RE.search(_decode(err)):
            return Trust(repo=False)   # 저장소가 아니거나 심은 맨 저장소를 git 이 거절한다: 돌 것이 없다 / nothing can run
        logger.warning("git 저장소 판정: rev-parse 실패 folder=%s: %s", folder, _decode(err).strip()[:300])
        return Trust(repo=True, items=(("error", CHECK_FAILED),))
    lines = _decode(out).splitlines()
    if len(lines) != 5 or not all(ln.strip() for ln in lines):
        return Trust(repo=True, items=(("error", CHECK_FAILED),))
    top, gitdir, common, index, objects = (os.path.realpath(ln.strip()) for ln in lines)
    for f in (os.path.join(common, "config"), os.path.join(gitdir, "config.worktree"), os.path.join(gitdir, "commondir"),
              os.path.join(gitdir, "gitdir")):
        _watch(watch, f)
    if "exc" in box:
        raise _CheckFailed(f"git config 목록: {box['exc']}")
    if "cfg" not in box:
        raise _CheckFailed("git config 목록 시간 초과")
    rc, out, err = box["cfg"]
    if rc != 0:
        logger.warning("git 저장소 판정: config 목록 실패 folder=%s: %s", folder, _decode(err).strip()[:300])
        return Trust(repo=True, top=top, items=(("error", CHECK_FAILED),))
    worktree_set = False
    for scope, origin, key, value in _parse_config(out):
        if scope == "command":
            continue   # 명령줄 설정 = 이 서버의 보호 설정 / command-line config = this server's own guard
        path = origin[5:] if origin.startswith("file:") else ""
        if path and os.path.isabs(path):
            _watch(watch, path)
        if scope in ("system", "global") and not _agent_writable(path, roots):
            # 사용자의 설정은 믿는다. 다만 돌릴 프로그램이 에이전트가 쓸 수 있는 곳에 있으면 아니다(스스로 공격해 찾음)
            # The user's own config is trusted, unless the program it runs lies where the agent can write (self-attack)
            if _PROGRAM_KEY_RE.match(key) and _program_inside(value, folder, roots):
                items.append(("config", "전역 " + show_key(key)))
            continue
        if key.lower() == "core.worktree":
            worktree_set = True   # 맨 위 폴더 일치로 본다(_layout) / judged by the top folder match (_layout)
            continue
        if not key_trusted(key, value):
            items.append(("config", show_key(key)))
    items += _layout(anchor, top, gitdir, common, objects, roots, worktree_set)
    if depth == 0 and _path_writable(env, roots):
        items.append(("path", "명령 PATH"))
    links: list[str] = []
    if _index_suspect(index, gitdir, watch):
        links, escapes = _list_index(git, top, env)
        if escapes:
            items.append(("index", "색인 경로 " + escapes[0][:60]))
    populated = [g for g in links if os.path.lexists(os.path.join(top, *g.split("/"), ".git"))]
    if populated and (depth >= NESTED_DEPTH or len(populated) > NESTED_MAX):
        items.append(("nested", "안쪽 저장소 " + populated[0][:60]))
    elif populated:
        for g in populated:
            n = os.path.realpath(os.path.join(top, *g.split("/")))
            sub = _assess(n, roots, git, env, watch, depth + 1)
            bad = sub.names(_CONFIG_CATS | _LAYOUT_CATS, limit=1)
            if not bad and (not sub.repo or os.path.normcase(os.path.realpath(sub.top or folder)) != os.path.normcase(n)):
                bad = [".git 위치"]
            if bad:
                items.append(("nested", f"안쪽 저장소 {g[:40]}: {bad[0]}"))
                break
    if depth == 0:
        if not ex.inside(top, roots):
            items.append(("top", "저장소 맨 위 폴더"))
        if _alternates_outside(objects, roots, watch):
            items.append(("alternates", "objects/info/alternates"))
        for name in _outside_links(top, roots):
            if _tracked_under(git, top, env, name):
                items.append(("junction", "링크 " + name[:40]))
                break
    return Trust(repo=True, items=tuple(items), top=top)


def _global_files(env: dict) -> list[str]:
    """전역 설정 파일 후보(새로 생기면 판정을 다시 한다) / global config candidates (a new one re-runs the verdict)"""
    out = []
    for k in ("HOME", "USERPROFILE"):
        h = env.get(k)
        if h:
            out += [os.path.join(h, ".gitconfig"), os.path.join(h, ".config", "git", "config")]
    if env.get("XDG_CONFIG_HOME"):
        out.append(os.path.join(env["XDG_CONFIG_HOME"], "git", "config"))
    for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        if env.get(k):
            out.append(env[k])
    return out


def _env_key(env: dict) -> str:
    parts = sorted(f"{str(k).upper()}={v}" for k, v in env.items()
                   if str(k).upper() in ("PATH", "HOME", "USERPROFILE", "XDG_CONFIG_HOME", "HOMEDRIVE", "HOMEPATH")
                   or str(k).upper().startswith("GIT_"))
    return hashlib.sha1("\n".join(parts).encode("utf-8", "replace")).hexdigest()


def _default_roots(folder: str) -> list[str]:
    """이 모듈이 판정할 때의 허용 폴더: 그 폴더 + 기본 허용 폴더(바탕화면 · 문서) + bash 판정이 그 폴더에 쓴 허용 폴더(설정 · 세션의 것)
    The allowed folders this module judges with: the folder, the default allowed folders (Desktop, Documents) and those the
    bash checks used for this folder (from the settings and the session)"""
    roots = [folder]
    try:
        from app import agentic_store   # 지연 임포트(DB 는 읽지 않는다) / lazy import, no DB read
        roots += agentic_store.default_folders()
    except Exception:  # noqa: BLE001
        pass
    with _TRUST_LOCK:
        roots += list(_ROOTS_SEEN.get(os.path.normcase(folder), ()))
    return roots


def repo_trust(folder, roots=None, git: str | None = None, env: dict | None = None) -> Trust:
    """폴더(그 안에서 git 이 돈다)의 저장소 신뢰 판정. roots = 허용 폴더(없으면 _default_roots), git = 돌 git(없으면 이 모듈의 git),
    env = 그 git 의 환경(없으면 이 모듈의 엄격한 환경). 첫 판정의 git 호출 = rev-parse · config 두 번(+ 색인이 수상하면 ls-files, 안쪽
    저장소마다 두 번), 그 뒤는 지켜보는 파일이 그대로인 동안 캐시. 실패 · 시간 초과는 믿지 않는다(닫힌 쪽).
    The trust verdict of a folder git runs in. roots = the allowed folders (default _default_roots), git = the git that would
    run (default this module's), env = its environment (default this module's strict one). The first verdict calls git twice
    (rev-parse, config; plus ls-files when the index looks suspicious and two per nested repository); after that it is cached
    while the watched files stay the same. Failures and timeouts are untrusted (fails closed)."""
    real = os.path.realpath(str(folder))
    key_folder = os.path.normcase(real)
    if roots is None:
        use = _default_roots(real)
    else:
        use = [str(r) for r in roots if r]
        with _TRUST_LOCK:
            if len(_ROOTS_SEEN) >= TRUST_CACHE_MAX and key_folder not in _ROOTS_SEEN:
                _ROOTS_SEEN.pop(next(iter(_ROOTS_SEEN)))
            _ROOTS_SEEN[key_folder] = tuple(dict.fromkeys([*_ROOTS_SEEN.get(key_folder, ()), *use]))[:32]
    git = git or _git_exe()
    env = dict(env) if env is not None else _env()
    key = (key_folder, os.path.normcase(git), tuple(sorted({os.path.normcase(os.path.realpath(r)) for r in use})), _env_key(env))
    now = time.monotonic()
    with _TRUST_LOCK:
        hit = _TRUST_CACHE.get(key)
    if hit is not None and now - hit[0] < TRUST_TTL_SEC and all(_sig(p) == s for p, s in hit[1]):
        return hit[2]
    watch: dict = {}
    for f in _global_files(env):
        _watch(watch, f)
    _watch(watch, real)   # 맨 위 항목(링크 포함)이 생기거나 사라지면 다시 / re-check when a top-level entry (a link too) changes
    try:
        verdict = _assess(real, use, git, env, watch, 0)
    except _CheckFailed as e:
        logger.warning("git 저장소 판정 실패 folder=%s: %s", real, e)
        verdict = Trust(repo=True, items=(("error", CHECK_FAILED),))
    except Exception:  # noqa: BLE001 (판정 오류는 믿지 않는 쪽으로 / a verdict error fails closed)
        logger.warning("git 저장소 판정 오류 folder=%s", real, exc_info=True)
        verdict = Trust(repo=True, items=(("error", CHECK_FAILED),))
    if verdict.top:
        _watch(watch, verdict.top)
    with _TRUST_LOCK:
        if len(_TRUST_CACHE) >= TRUST_CACHE_MAX:
            _TRUST_CACHE.pop(next(iter(_TRUST_CACHE)))
        _TRUST_CACHE[key] = (now, tuple(watch.items()), verdict)
    if verdict.items:
        logger.info("git 저장소를 믿지 않음 folder=%s items=%s", real, verdict.names(limit=6))
    return verdict


def untrusted_note(folder) -> str:
    """설정을 믿지 못해 이 모듈의 git 기능을 끈 저장소면 그 까닭(사람에게 보일 글), 아니면 ""(저장소가 아니거나 믿는다)
    Why this module's git features are off for the folder (text for people), or "" (no repository, or trusted)"""
    try:
        _repo(folder)
    except GitUntrusted as e:
        return str(e)
    except GitError:
        return ""
    return ""


# ────────────────────────────────────────────────────────
# 저장소 정보 / repository info
# ────────────────────────────────────────────────────────

def is_repo(folder) -> bool:
    """폴더에 .git 이 있고 git 을 실행할 수 있으며 그 폴더가 저장소의 맨 위인가 / .git present, git runnable, folder is the top level"""
    try:
        _repo(folder)
    except GitError:
        return False
    return True


def info(folder) -> dict:
    """{"repo", "branch", "head": "<7자>"|""}. 저장소가 아니거나 git 이 없으면 repo=False / repo=False when not a repository"""
    try:
        root, _gitdir = _repo(folder)
        head = _head(root)
        return {"repo": True, "branch": _branch(root), "head": head[:7] if head else ""}
    except GitError:
        return {"repo": False, "branch": None, "head": ""}


# ────────────────────────────────────────────────────────
# 체크포인트 / checkpoints
# ────────────────────────────────────────────────────────

def _refs(root: str, sid: str) -> list[tuple[int, str]]:
    """세션의 체크포인트 ref (번호, 이름), 번호 오름차순 / the session's checkpoint refs (number, name), ascending"""
    r = _run(root, ["for-each-ref", "--format=%(refname)", f"{CHECKPOINT_PREFIX}{sid}/"])
    out = []
    for line in _decode(r.stdout).splitlines():
        ref = line.strip()
        tail = ref.rsplit("/", 1)[-1]
        if ref.startswith(f"{CHECKPOINT_PREFIX}{sid}/") and tail.isdigit():
            out.append((int(tail), ref))
    return sorted(out)


def _new_ref(root: str, sid: str, commit: str) -> str:
    """refs/ai365/checkpoints/<세션>/<최대+1> 을 '없을 때만' 만든다(빈 이전 값). 동시에 같은 번호가 생기면 다음 번호로.
    Create refs/ai365/checkpoints/<session>/<max+1> only if absent (empty old value); retry with the next number on a race."""
    for _ in range(5):
        n = max((k for k, _ref in _refs(root, sid)), default=0) + 1
        ref = f"{CHECKPOINT_PREFIX}{sid}/{n}"
        r = _run(root, ["update-ref", ref, commit, ""], ok=None)
        if r.returncode == 0:
            return ref
        if _run(root, ["rev-parse", "--verify", "-q", ref], ok=None).returncode != 0:
            raise GitError(f"git update-ref 실패: {_first_line(r)}")
    raise GitError("체크포인트 ref 를 만들지 못했습니다")


def snapshot(folder, session_id, label="") -> dict:
    """지금 작업 트리(무시 파일 · 저장소 밖 링크 아래 파일 · 서버 비밀 파일 제외)를 체크포인트 커밋으로 남긴다 →
    {"ref", "commit", "tree", "files": 트리의 파일 수, "label"}. 같은 tree 여도 commit-tree 는 한 번 새로 만든다(재사용 판단은
    호출자가 tree 로). 읽을 수 없는 파일은 건너뛴다. 실제 인덱스 · 브랜치 · HEAD 는 그대로.
    Record the current work tree (no ignored files, nothing below outside links, no server secrets file) as a checkpoint
    commit. A new commit is made even for an unchanged tree (the caller may compare `tree`); unreadable files are skipped;
    the real index, branch and HEAD are untouched."""
    root, gitdir = _repo(folder)
    sid = _sid(session_id)
    text = _one_line(label, LABEL_MAX)
    head = _head(root)
    _sweep_indexes(gitdir)
    index = _temp_index(gitdir)
    try:
        _run(root, _read_tree(head), index=index, internal=True)
        _add_all(root, index)
        dropped = _drop_unsafe(root, index)
        if dropped:
            logger.info("체크포인트: 저장소 밖 링크 아래 · 비밀 파일 %d개를 뺐습니다", len(dropped))
        tree = _decode(_run(root, ["write-tree"], index=index, internal=True).stdout).strip()
    finally:
        _drop_index(index)
    if not tree:
        raise GitError("git write-tree 가 트리를 돌려주지 않았습니다")
    files = len(_tree_entries(root, tree))
    message = f"ai365 checkpoint: {text}" if text else "ai365 checkpoint"
    # 체크포인트는 내부 ref 라 서명하지 않는다(서명 설정이 있으면 매 턴 암호 창이 뜰 수 있다) / internal refs are never signed
    args = ["-c", f"user.name={FALLBACK_NAME}", "-c", f"user.email={FALLBACK_EMAIL}", "commit-tree", "--no-gpg-sign"]
    if head:
        args += ["-p", head]
    commit = _decode(_run(root, [*args, tree], data=(message + "\n").encode("utf-8")).stdout).strip()
    if not commit:
        raise GitError("git commit-tree 가 커밋을 돌려주지 않았습니다")
    ref = _new_ref(root, sid, commit)
    return {"ref": ref, "commit": commit, "tree": tree, "files": files, "label": text}


def _resolve_commit(root: str, commit) -> str:
    """체크포인트 커밋 해시 확인('^{commit}' 대신 cat-file -t: 인자에 '^' 를 쓰지 않는다) / verify a commit without '^'"""
    s = str(commit if commit is not None else "").strip()
    if not s or s.startswith("-") or "\x00" in s or any(c.isspace() for c in s) or "^" in s:
        raise GitError("체크포인트 커밋이 올바르지 않습니다")
    r = _run(root, ["rev-parse", "--verify", "-q", s], ok=None)
    out = _decode(r.stdout).strip()
    if r.returncode != 0 or not out:
        raise GitError(f"체크포인트 커밋을 찾을 수 없습니다: {s[:12]}")
    if _decode(_run(root, ["cat-file", "-t", out], ok=None).stdout).strip() != "commit":
        raise GitError(f"체크포인트 커밋이 아닙니다: {s[:12]}")
    return out


class _Undo:
    """되돌리기 전에 미리 바꾼 파일(.gitignore)을 원래대로 돌리는 기록 / a journal that puts pre-written files back"""

    def __init__(self, root: str):
        self.root = root
        self.ops: list[tuple[str, bytes | None, list[str]]] = []   # (경로, 원래 바이트|None, 새로 만든 폴더들)

    def _rel(self, full: str) -> str:
        return os.path.relpath(full, self.root).replace("\\", "/")

    def write(self, full: str, data: bytes) -> None:
        old = _read(full) if os.path.isfile(full) else None
        created, d = [], os.path.dirname(full)
        while not os.path.isdir(d):
            created.append(d)
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
        self.ops.append((full, old, created))   # 쓰기 전에 적는다(중간에 실패해도 되돌린다) / journal first
        try:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as f:
                f.write(data)
        except OSError as e:
            raise GitError(f"{LOCKED_ERR}{self._rel(full)}" if isinstance(e, PermissionError)
                           else f"{self._rel(full)} 을(를) 쓰지 못했습니다: {e}") from e

    def remove(self, full: str) -> None:
        try:
            old = _read(full)
        except OSError as e:
            raise GitError(f"{self._rel(full)} 을(를) 읽지 못했습니다: {e}") from e
        self.ops.append((full, old, []))
        try:
            os.remove(full)
        except OSError as e:
            raise GitError(f"{LOCKED_ERR}{self._rel(full)}" if isinstance(e, PermissionError)
                           else f"{self._rel(full)} 을(를) 지우지 못했습니다: {e}") from e

    def rollback(self) -> None:
        for full, old, created in reversed(self.ops):
            try:
                if old is None:
                    if os.path.lexists(full):
                        os.remove(full)
                else:
                    with open(full, "wb") as f:
                        f.write(old)
            except OSError:
                logger.warning("되돌리기 취소 중 파일을 원래대로 돌리지 못했습니다: %s", full)
            for d in created:   # 깊은 폴더부터 / deepest first
                try:
                    os.rmdir(d)
                except OSError:
                    pass
        self.ops.clear()


def _apply_ignores(root: str, index: str, entries, undo: _Undo) -> None:
    """체크포인트의 무시 규칙으로 맞춘다(add -A 전에): 트리의 .gitignore 를 그 내용으로 쓰고, 트리에 없는데 지금 규칙으로 git 이
    읽을 .gitignore 는 지운다(지우면 새로 보이는 것이 있어 몇 번 되풀이). 링크인 .gitignore · 밖을 가리키는 폴더는 거절.
    Align the work tree with the checkpoint's ignore rules before add -A: write the tree's .gitignore files and remove
    the .gitignore files git would read that the tree lacks (repeated, since a removal can reveal more). A .gitignore
    that is a link, or a folder pointing outside, refuses the restore."""
    want = {path: oid for _mode, typ, oid, path in entries if typ == "blob" and posixpath.basename(path) == ".gitignore"
            and ".git" not in [part.lower() for part in path.split("/")[:-1]]}   # .git 안은 쓰지 않는다 / never inside .git
    bad = _outside(root, list(want))
    if bad:
        raise GitError(LINK_ERR + bad[0])
    for path in sorted(want):
        full = os.path.join(root, *path.split("/"))
        if os.path.islink(full):
            raise GitError(LINK_ERR + path)
        data = _run(root, ["cat-file", "blob", want[path]]).stdout
        if os.path.isfile(full) and _read(full) == data:
            continue
        undo.write(full, data)
    for _ in range(IGNORE_ROUNDS):
        listed = _paths(_run(root, ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", ":(glob)**/.gitignore"],
                             index=index, timeout=LONG_TIMEOUT, internal=True).stdout)
        extra = sorted(p for p in set(listed) - set(want)
                       if posixpath.basename(p) == ".gitignore" and os.path.lexists(os.path.join(root, *p.split("/"))))
        if not extra:
            return
        bad = _outside(root, extra)
        if bad:
            raise GitError(LINK_ERR + bad[0])
        for p in extra:
            full = os.path.join(root, *p.split("/"))
            if os.path.islink(full) or not os.path.isfile(full):
                raise GitError(LINK_ERR + p)
            undo.remove(full)


_CREATE_FILE = None


def _create_file_fn():
    """kernel32.CreateFileW(한 번만 준비) / kernel32.CreateFileW, prepared once"""
    global _CREATE_FILE
    if _CREATE_FILE is None:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        fn = k32.CreateFileW
        fn.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                       wintypes.HANDLE]
        fn.restype = wintypes.HANDLE
        close = k32.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        _CREATE_FILE = (fn, close, ctypes)
    return _CREATE_FILE


def _locked(full: str) -> bool:
    """다른 프로그램이 지우기 · 바꾸기를 막고 있는가. Windows 에서 DELETE 권한으로 열어 보기만 한다(아무것도 바꾸지 않는다,
    공유 위반 · 잠금 위반이면 잠김). 그 밖의 OS 는 열린 파일도 지울 수 있어 늘 False.
    Is the file held so it cannot be removed or replaced? On Windows it is only opened with DELETE access (nothing is
    changed); a sharing or lock violation means locked. Elsewhere open files can be unlinked, so False."""
    if os.name != "nt" or os.path.islink(full) or not os.path.isfile(full):
        return False
    try:
        fn, close, ctypes = _create_file_fn()
    except (OSError, AttributeError, ImportError):
        return False
    path = os.path.abspath(full)
    if len(path) >= 240 and not path.startswith("\\\\?\\"):
        path = "\\\\?\\" + path
    h = fn(path, 0x00010000, 0x7, None, 3, 0x80, None)   # DELETE · 모두 공유 · OPEN_EXISTING · NORMAL
    if h is None or h == ctypes.c_void_p(-1).value:
        return ctypes.get_last_error() in _LOCK_ERRORS
    close(h)
    return False


def restore(folder, commit) -> dict:
    """작업 트리를 체크포인트 커밋으로 되돌린다 → {"commit": 전체 해시, "files": 바뀐(쓰거나 지운) 파일 수}.
    체크포인트 시점의 무시 규칙으로 돌아(스냅샷 때 무시되던 파일은 남는다) 스냅샷 뒤에 생긴 파일은 지운다. 바뀔 경로가 저장소
    밖 링크를 지나거나 다른 프로그램이 열어 둔 파일이면 아무것도 바꾸지 않고 GitError. 실제 인덱스 · 브랜치 · HEAD · 서브모듈은
    그대로 둔다.
    Bring the work tree back to a checkpoint commit → {"commit": full hash, "files": paths written or removed}. The
    checkpoint's ignore rules apply (files ignored at snapshot time survive) and files created after the snapshot are
    removed. A path that runs through an outside link or is held open by another program refuses the restore without
    changing anything. The real index, branch, HEAD and submodules stay as they are."""
    root, gitdir = _repo(folder)
    target = _resolve_commit(root, commit)
    entries = _tree_entries(root, target)
    head = _head(root)
    index = _temp_index(gitdir)
    undo = _Undo(root)
    try:
        try:
            _run(root, _read_tree(head), index=index, internal=True)
            _apply_ignores(root, index, entries, undo)
            _add_all(root, index)
            _drop_unsafe(root, index)
            changed = _paths(_run(root, ["diff-index", "--cached", "--name-only", "-z", "--no-renames", target],
                                  index=index, timeout=LONG_TIMEOUT, internal=True).stdout)
            # 내용은 같아도 add 가 새로 읽지 못한 항목(잠김 등)은 read-tree --reset 이 다시 쓴다 / stale entries get rewritten too
            stale = _paths(_run(root, ["diff-files", "--name-only", "-z", "--ignore-submodules"], index=index,
                                timeout=LONG_TIMEOUT, internal=True).stdout)
            touched = sorted(set(changed) | set(stale))
            bad = _outside(root, touched)
            if bad:
                raise GitError(LINK_ERR + bad[0])
            secret = [p for p in touched if _ex()._maybe_protected(os.path.join(root, *p.split("/")))]
            if secret:   # 예전 체크포인트에 들어 있던 서버 비밀 파일은 덮지 않는다 / never overwrite the server's secrets file
                raise GitError("이 서버의 비밀 설정 파일은 되돌릴 수 없습니다: " + secret[0])
            held = [p for p in touched if _locked(os.path.join(root, *p.split("/")))]
            if held:
                raise GitError(LOCKED_ERR + held[0])
        except BaseException:
            undo.rollback()   # 아무것도 바꾸지 않은 상태로 / back to an unchanged work tree
            raise
        try:
            _run(root, ["read-tree", "-u", "--reset", "--no-recurse-submodules", target], index=index,
                 timeout=LONG_TIMEOUT, internal=True)
        except GitError as e:
            raise GitError(f"{e}. {PARTIAL_NOTE}") from e
    finally:
        _drop_index(index)
    return {"commit": target, "files": len(changed)}


def list_refs(folder, session_id) -> list[str]:
    """세션의 체크포인트 ref 이름(번호 오름차순). 저장소가 아니거나 세션 id 가 이상하면 [] / [] for a non-repository"""
    try:
        root, _gitdir = _repo(folder)
        sid = _sid(session_id)
    except GitError:
        return []
    return [ref for _n, ref in _refs(root, sid)]


def drop_ref(folder, ref) -> None:
    """체크포인트 ref 하나를 지운다(refs/ai365/checkpoints/ 아래만, 없으면 그대로). 저장소가 아니면 아무것도 안 한다.
    Delete one checkpoint ref (only under refs/ai365/checkpoints/; a missing ref is fine); no-op outside a repository."""
    r = str(ref if ref is not None else "").strip()
    if not _REF_RE.match(r):
        raise GitError("체크포인트 ref 가 아닙니다")
    try:
        root, _gitdir = _repo(folder)
    except GitError:
        return
    _run(root, ["update-ref", "-d", r])


def drop_refs(folder, session_id) -> int:
    """세션의 체크포인트 ref 를 모두 지우고 지운 수를 돌려준다(한 번의 update-ref --stdin) / delete all of a session's refs"""
    try:
        root, _gitdir = _repo(folder)
        sid = _sid(session_id)
    except GitError:
        return 0
    refs = [ref for _n, ref in _refs(root, sid)]
    if not refs:
        return 0
    _run(root, ["update-ref", "--stdin"], data="".join(f"delete {ref}\n" for ref in refs).encode("utf-8"))
    return len(refs)


# ────────────────────────────────────────────────────────
# 변경 목록 · diff / change list and diffs
# ────────────────────────────────────────────────────────

def _letter(xy: str, path: str, orig: str) -> tuple[str | None, str]:
    """porcelain 두 글자 → HEAD 대비 한 글자(M · A · D · R · ? · !) 와 보여 줄 경로. None = HEAD 대비 바뀐 것이 없다.
    충돌(병합 안 됨)은 M, ' A'(git add -N 의 추가 예정)는 A 로 본다.
    The porcelain XY pair → one letter against HEAD plus the path to show; None = nothing changed against HEAD.
    Unmerged entries count as M and ' A' (intent to add, git add -N) as A."""
    x, y = xy[0], xy[1]
    if xy == "??":
        return "?", path
    if xy == "!!":
        return "!", path
    if "U" in xy or xy in ("AA", "DD"):
        return "M", path
    if x in "RC":
        if y == "D":   # 이름을 바꾼(복사한) 뒤 지웠다 / renamed (copied) and then deleted
            return ("D", orig) if x == "R" and orig else (None, path)
        return ("R" if x == "R" else "A"), path
    if y in "RC":
        return "R", path
    if x == "A" or y == "A":
        return (None, path) if y == "D" else ("A", path)
    if x == "D" or y == "D":
        return "D", path
    return "M", path


def _changes(root: str) -> list[tuple[str, str, str]]:
    """HEAD 대비 바뀐 파일 [(글자, 경로, 원래 경로)], 경로순 · 경로마다 한 번 / changed files against HEAD, by path, each once"""
    # --ignore-submodules=dirty: 안쪽 저장소의 바뀐 커밋은 보이고 그 안을 들여다보는 자식 git 은 돌지 않는다(.gitmodules 의 ignore 도 못 바꾼다,
    # 6차 재검토 실측) / submodule commit changes still show, no child git looks inside (.gitmodules cannot override it, measured)
    r = _run(root, ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignore-submodules=dirty"], timeout=LONG_TIMEOUT)
    parts = r.stdout.split(b"\0")
    out, seen, i = [], set(), 0
    while i < len(parts):
        rec = parts[i]
        i += 1
        if len(rec) < 4:
            continue
        xy = rec[:2].decode("ascii", errors="replace")
        path = _decode(rec[3:])
        orig = ""
        if "R" in xy or "C" in xy:   # -z 에서는 원래 경로가 다음 칸에 온다 / with -z the original path follows
            if i < len(parts):
                orig = _decode(parts[i])
                i += 1
        letter, shown = _letter(xy, path, orig)
        if letter is None or shown in seen:
            continue
        seen.add(shown)
        out.append((letter, shown, orig))
    out.sort(key=lambda e: e[1])
    return out


def _numstat(root: str) -> dict[str, tuple[int | None, int | None]]:
    """git diff --numstat -z -M HEAD → {경로: (더한 줄, 뺀 줄)}, 이진은 (None, None). 이름 바꿈은 새 경로로.
    git diff --numstat -z -M HEAD → {path: (added, removed)}; binary = (None, None); renames under the new path."""
    r = _run(root, ["diff", "--numstat", "-z", "-M", "--no-color", "--no-ext-diff", "--ignore-submodules=dirty", "HEAD", "--"],
             timeout=LONG_TIMEOUT)
    parts = r.stdout.split(b"\0")
    out, i = {}, 0
    while i < len(parts):
        rec = parts[i]
        i += 1
        fields = rec.split(b"\t", 2)
        if len(fields) < 3:
            continue
        a, d, p = fields
        if p == b"":   # 이름 바꿈: 원래 경로 · 새 경로가 다음 두 칸 / a rename: old and new paths follow
            new = parts[i + 1] if i + 1 < len(parts) else b""
            i += 2
            path = _decode(new)
        else:
            path = _decode(p)
        out[path] = (_count(a), _count(d))
    return out


def _count(b: bytes) -> int | None:
    """numstat 의 수 칸: '-' = 이진(None), 숫자가 아니면 0 / a numstat count: '-' means binary (None)"""
    if b == b"-":
        return None
    try:
        return int(b or b"0")
    except ValueError:
        return 0


def _count_lines(full: str) -> tuple[int, bool]:
    """(줄 수, 이진). 앞 8000바이트에 NUL 이 있으면 이진(git 과 같은 판정), 너무 크거나 못 읽으면 (0, False).
    (lines, binary): a NUL in the first 8000 bytes means binary (git's rule); too big or unreadable gives (0, False)."""
    try:
        if not os.path.isfile(full) or os.path.getsize(full) > COUNT_MAX_BYTES:
            return 0, False
        n, last = 0, b""
        with open(full, "rb") as f:
            head = f.read(BINARY_SNIFF)
            if b"\x00" in head:
                return 0, True
            chunk = head
            while chunk:
                n += chunk.count(b"\n")
                last = chunk[-1:]
                chunk = f.read(1 << 20)
        if last and last != b"\n":
            n += 1
        return n, False
    except OSError:
        return 0, False


def status(folder) -> dict:
    """HEAD 대비 변경 → {"repo", "branch", "files": [{"path", "status": M|A|D|R|?|!, "added", "removed", "binary"}],
    "added", "removed", "count", "truncated"}. 저장소가 아니면 repo=False · files=[]. 추적 안 된 파일은 줄 수 = added.
    Changes against HEAD in the /changes shape; repo=False and no files outside a repository. Untracked files count
    their lines as added. "count" is the full number of changed files even when the list is capped."""
    try:
        root, _gitdir = _repo(folder)
    except GitError:
        return {"repo": False, "branch": None, "files": [], "added": 0, "removed": 0, "count": 0, "truncated": False}
    branch = _branch(root)
    head = _head(root)
    entries = _changes(root)
    nums = _numstat(root) if head and entries else {}
    files, added, removed = [], 0, 0
    for letter, path, _orig in entries[:MAX_STATUS_FILES]:
        own_count = letter == "?" or (head is None and letter != "D") or (letter == "A" and path not in nums)
        if own_count:
            a, binary = (0, False) if path.endswith("/") else _count_lines(os.path.join(root, *path.split("/")))
            d = 0
        else:
            a0, d0 = nums.get(path, (0, 0))
            binary = a0 is None or d0 is None
            a, d = (0, 0) if binary else (int(a0), int(d0))
        files.append({"path": path, "status": letter, "added": a, "removed": d, "binary": binary})
        added += a
        removed += d
    return {"repo": True, "branch": branch, "files": files, "added": added, "removed": removed, "count": len(entries),
            "truncated": len(entries) > len(files)}


def _rel(root: str, path) -> str:
    """저장소 안의 상대 경로('/' 구분)로. 밖이거나 밖을 가리키는 링크면 GitError / a repo-relative path; GitError when outside"""
    s = str(path if path is not None else "").strip()
    if not s or "\x00" in s:
        raise GitError("경로가 비어 있습니다")
    s = s.replace("\\", "/")
    if os.path.isabs(s) or re.match(r"^[A-Za-z]:", s) or s.startswith("/"):
        if not _ex().inside(s, [root]):
            raise GitError("저장소 밖 경로입니다")
        s = os.path.relpath(os.path.abspath(s), root).replace("\\", "/")
    rel = posixpath.normpath(s)
    if rel in ("", ".", "..") or rel.startswith("../") or rel.startswith("/"):
        raise GitError("저장소 밖 경로입니다")
    full = os.path.join(root, *rel.split("/"))
    if os.path.lexists(full) and not _ex().inside(full, [root]):
        raise GitError("저장소 밖을 가리키는 경로입니다")
    return rel


def _new_file_diff(root: str, rel: str) -> tuple[str, bool, bool]:
    """추적 안 된(또는 첫 커밋 전) 파일 → (unified, 이진, 잘림). 전체를 + 줄로 / an untracked file as all-added lines"""
    full = os.path.join(root, *rel.split("/"))
    if not os.path.isfile(full):
        return "", False, False
    try:
        size = os.path.getsize(full)
        with open(full, "rb") as f:
            data = f.read(NEW_FILE_MAX_BYTES)
    except OSError as e:
        raise GitError(f"파일을 읽지 못했습니다: {e}") from e
    if b"\x00" in data[:BINARY_SNIFF]:
        return "", True, False
    try:
        text = _ex()._decode_text(data)[0]
    except Exception:  # noqa: BLE001 (이진으로 본다 / treated as binary)
        return "", True, False
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if text.endswith("\n"):
        lines = lines[:-1]
    out = [f"diff --git a/{rel} b/{rel}\n", "new file mode 100644\n", "--- /dev/null\n", f"+++ b/{rel}\n"]
    if text:
        out.append(f"@@ -0,0 +1,{len(lines)} @@\n")
        out += ["+" + ln + "\n" for ln in lines]
        if not text.endswith("\n"):
            out.append("\\ No newline at end of file\n")
    return "".join(out), False, size > len(data)


def diff(folder, path, max_chars=200_000) -> dict:
    """한 파일의 HEAD 대비 diff → {"path", "status", "unified", "binary", "truncated"}. 추적 안 된 파일은 전체를 + 줄로,
    이진은 binary=True(본문 없음), 바뀐 것이 없으면 status "" · unified "". max_chars 를 넘으면 줄 경계에서 자른다.
    One file's diff against HEAD in the /changes/diff shape: untracked files as all-added lines, binary=True without a
    body for binaries, status "" and an empty diff when unchanged; cut at a line boundary past max_chars."""
    root, _gitdir = _repo(folder)
    rel = _rel(root, path)
    if _ex()._maybe_protected(os.path.join(root, *rel.split("/"))):
        raise GitError("이 서버의 비밀 설정 파일은 열 수 없습니다")
    cap = max(1, int(max_chars or 200_000))
    out = {"path": rel, "status": "", "unified": "", "binary": False, "truncated": False}
    entry = next((e for e in _changes(root) if e[1] == rel or (e[0] == "R" and e[2] == rel)), None)
    if entry is None:
        return out
    letter, shown, orig = entry
    out.update(path=shown, status=letter)
    if letter == "?" or (_head(root) is None and letter != "D"):
        text, binary, truncated = _new_file_diff(root, shown)
    else:
        paths = [orig, shown] if letter == "R" and orig else [shown]
        r = _run(root, ["diff", "--no-color", "--no-ext-diff", "--ignore-submodules=dirty", "-M", "HEAD", "--", *paths], literal=True,
                 timeout=LONG_TIMEOUT)
        text = _ex()._decode_out(r.stdout).replace("\r\n", "\n")
        binary, truncated = bool(_BINARY_RE.search(text)), False
        if binary:
            text = ""
        elif not text and letter == "A":   # 추가 예정(git add -N) 등 diff 가 비면 파일로 / an empty diff for an added file
            text, binary, truncated = _new_file_diff(root, shown)
    if len(text) > cap:
        cut = text.rfind("\n", 0, cap)
        text = text[:cut + 1] if cut > 0 else text[:cap]
        truncated = True
    out.update(unified=text, binary=binary, truncated=truncated)
    return out


# ────────────────────────────────────────────────────────
# 커밋 · 메시지 제안 / commit and message suggestions
# ────────────────────────────────────────────────────────

def _config(root: str, key: str) -> str:
    r = _run(root, ["config", "--get", key], ok=(0, 1))
    return _decode(r.stdout).strip() if r.returncode == 0 else ""


def _drop_stale_lock(gitdir: str, since: float) -> None:
    """시간 초과로 끝낸 git 이 남긴 index.lock(이번 호출이 시작된 뒤 생긴 것만) 정리 / remove the index.lock a killed git left"""
    lock = os.path.join(gitdir, "index.lock")
    try:
        if os.path.isfile(lock) and os.path.getmtime(lock) >= since - 1:
            os.remove(lock)
            logger.warning("시간 초과로 멈춘 git 의 index.lock 을 지웠습니다: %s", lock)
    except OSError:
        logger.warning("index.lock 을 지우지 못했습니다: %s", lock)


def commit(folder, message) -> dict:
    """add -A . + commit(실제 인덱스 · 브랜치를 바꾸는 유일한 함수, 사용자 git 설정 · 저장소 훅은 그대로) → {"commit": "<7자>",
    "files": n}. 빈 메시지 · 변경 없음 → GitError. user.name/email 이 없으면 -c user.name=Ai365 Agentic -c user.email=
    agentic@ai365.local. 훅이 매달려 시간을 넘기면 프로세스 트리를 끝내고 남은 index.lock 을 지운 뒤 GitTimeout.
    add -A . + commit (the only function that changes the real index and branch; the user's git config and the
    repository's hooks apply) → {"commit": "<7 chars>", "files": n}. An empty message or nothing to commit raises
    GitError; a missing identity falls back to Ai365 Agentic. A hanging hook past the limit kills the process tree,
    removes the index.lock it left and raises GitTimeout."""
    msg = str(message if message is not None else "").strip()
    if not msg:
        raise GitError("커밋 메시지가 비어 있습니다")
    root, gitdir = _repo(folder)
    started = time.time()
    try:
        _run(root, ["add", "-A", "."], timeout=LONG_TIMEOUT)
        staged = _split_z(_run(root, ["diff", "--cached", "--name-only", "-z", "-M"]).stdout)
        if not staged:
            raise GitError("커밋할 변경이 없습니다")
        ident = []
        if not _config(root, "user.name"):
            ident += ["-c", f"user.name={FALLBACK_NAME}"]
        if not _config(root, "user.email"):
            ident += ["-c", f"user.email={FALLBACK_EMAIL}"]
        _run(root, [*ident, "commit", "-q", "-F", "-"], data=(msg + "\n").encode("utf-8"), timeout=LONG_TIMEOUT,
             hooks=True)
    except GitTimeout:
        _drop_stale_lock(gitdir, started)
        raise
    head = _head(root)
    if not head:
        raise GitError("커밋한 뒤 HEAD 를 읽지 못했습니다")
    return {"commit": head[:7], "files": len(staged)}


def _rule_message(n: int) -> str:
    return f"파일 {n}개 변경 / {n} file{'' if n == 1 else 's'} changed"


def _clean_suggestion(raw) -> str:
    """모델 답 → 커밋 제목 한 줄('한국어 / English' 꼴이 아니면 ""). 줄표(em dash)는 '-' 로.
    The model's answer → one subject line, "" unless it reads 'Korean / English'; dashes become '-'."""
    line = ""
    for ln in str(raw if raw is not None else "").replace("\r\n", "\n").split("\n"):
        s = ln.strip()
        if not s or s.startswith("```"):
            continue
        s = re.sub(r"^(?:[-*•]\s+|커밋\s*메시지\s*[:：]\s*|commit\s+message\s*[:：]\s*)", "", s, flags=re.IGNORECASE)
        s = s.strip().strip("`\"'“”‘’").strip()
        if s:
            line = s
            break
    line = re.sub(r"\s+", " ", line.replace(chr(0x2014), "-").replace(chr(0x2013), "-")).strip()   # 줄표 · 짧은 줄표 / dashes
    if " / " not in line:
        return ""
    ko, en = line.split(" / ", 1)
    if not _HANGUL_RE.search(ko) or not _LATIN_RE.search(en):
        return ""
    return line[:MESSAGE_MAX].rstrip()


def _drop_protected(root: str, text: str) -> str:
    """diff 글에서 이 서버의 비밀 설정 파일 블록을 뺀다 / drop this server's secrets-file blocks from a diff"""
    ex = _ex()
    rels = []
    for p in ex.PROTECTED_FILES:
        if ex.inside(p, [root]):
            rels.append(os.path.relpath(p, root).replace("\\", "/").lower())
    if not rels:
        return text
    blocks = re.split(r"(?m)^(?=diff --git )", text)
    keep = [b for b in blocks if not any(b.split("\n", 1)[0].lower().endswith(" b/" + r) for r in rels)]
    return "".join(keep)


def suggest_message(folder) -> dict:
    """커밋 메시지 제안 → {"message": "한국어 / English" 한 줄, "files": n}. 경량 모델(lite) 1회, 실패하거나 꼴이 틀리면
    "파일 n개 변경 / n files changed". 바뀐 것이 없으면 {"message": "", "files": 0}(모델을 부르지 않는다).
    Suggest a commit message → one 'Korean / English' line and the file count. One lite-model call; on failure or a
    malformed answer the rule sentence. Nothing changed → {"message": "", "files": 0} without calling the model."""
    st = status(folder)
    if not st["repo"]:
        raise GitError(NOT_REPO)
    n = int(st["count"])
    if n == 0:
        return {"message": "", "files": 0}
    root = os.path.realpath(str(folder))
    rule = _rule_message(n)
    stat_text = diff_text = ""
    if _head(root):
        stat_text = _decode(_run(root, ["diff", "HEAD", "--stat", "--no-color", "--no-ext-diff", "--ignore-submodules=dirty",
                                        "--"]).stdout).strip()
        raw = _ex()._decode_out(_run(root, ["diff", "HEAD", "--no-color", "--no-ext-diff", "--ignore-submodules=dirty", "--"],
                                     timeout=LONG_TIMEOUT).stdout)
        diff_text = _drop_protected(root, raw.replace("\r\n", "\n"))[:SUGGEST_DIFF_CHARS]
    rows = [f"{f['status']} {f['path']}" + ("" if f["binary"] else f" (+{f['added']} -{f['removed']})")
            for f in st["files"][:SUGGEST_FILES]]
    prompt = (f"[변경 파일 {n}개]\n" + "\n".join(rows)
              + ("\n\n[git diff --stat]\n" + stat_text if stat_text else "")
              + ("\n\n[diff 앞부분]\n" + diff_text if diff_text else ""))
    try:
        answer = llm.generate(prompt, system=SUGGEST_SYSTEM, tier="lite")
    except Exception:  # noqa: BLE001 (제안 실패는 규칙 문장으로 / a failed suggestion falls back to the rule sentence)
        logger.warning("커밋 메시지 제안 실패, 규칙 문장으로 대신합니다", exc_info=True)
        return {"message": rule, "files": n}
    return {"message": _clean_suggestion(answer) or rule, "files": n}
