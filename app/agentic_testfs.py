"""시험 실행(6차 G, agent_test)의 '쓰는 사람 폴더' 대역(2026-12-27): 브라우저 실행기의 원시 op 를 서버의 임시 작업 폴더에서 처리한다.

배포된 에이전트 대화는 쓰는 사람의 PC 폴더를 브라우저 실행기(agentic_browser.BrowserExecutor · agents_chat.AgentExecutor)로 다룬다. 시험은
서버에서 돌아야 하므로 실행기 코드는 그대로 두고, 실행기가 내는 원시 op(list · read · write · walk · grep · read_b64 · write_b64)만 이 모듈이
서버 폴더에서 답한다(agentic_browser.serve_locally 로 세션 id 에 건다). 결과 모양 · 오류 코드 · 상한은 static/agentic.js 의 fs 함수
(fsList · fsRead · fsWrite · fsWalk · fsGrep · fsReadB64 · fsWriteB64)를 그대로 옮겼다. 그래서 판정(judge · probe) · 실행(call_tool) ·
턴 끝 검사의 폴더 확인이 배포된 대화와 같은 코드로 돈다.
- 경로: '\\' → '/', 앞 './' 제거, 빈 값 = 폴더, 절대 경로 · '..' = outside. 서버 폴더라 이름 검사를 더 한다(agents_store.clean_rel: 드라이브 ·
  ':' 스트림 · 예약 이름 · 끝의 점 · 공백 거절 → exec), 실제 위치(realpath)가 폴더 밖이면 outside.
- read 의 문서(pdf · docx · pptx · xlsx)는 화면의 /extract 와 같은 추출(agentic_docs.extract_text_safe, 상한 READ_MAX_CHARS × 4).
- 오류는 LocalOpError(code, error): agentic_browser.request 가 브라우저 답과 같은 문구(_message)의 BrowserOpError 로 바꾼다. OS 오류 글은
  서버 경로가 섞이므로 싣지 않는다.
- 어긋나는 곳(어쩔 수 없다): 정규식은 브라우저의 JS RegExp 대신 파이썬 re(서버가 옮긴 패턴을 이름 있는 그룹만 되돌려 쓴다), 폴더 항목
  순서는 이름순(브라우저는 핸들 순서), 쓰기는 임시 파일 → 바꿔 넣기(브라우저는 createWritable).
- 재검토 fix3 H4: 모델이 준 grep 정규식은 서버 프로세스 안에서 돌리지 않는다(파이썬 re 는 GIL 을 쥔 채 돌아 '(a+)+$' 하나로 서버 전체가
  멈췄다). 파일 훑기 · 줄 맞추기는 따로 띄운 파이썬(-I, 표준 라이브러리만)에서 시간 상한(GREP_KILL_SEC) · 메모리 상한(GREP_MEMORY_MB, Windows =
  작업 개체 · 그 밖 = RLIMIT_AS)으로 돌린다. grep 의 glob 은 정규식으로 옮기지 않고 역추적 없는 맞추기(glob_match: 상태 집합을 한 글자씩
  옮기는 NFA, 이름 길이 × 패턴 길이에 선형)로 본다.
"""
# The stand-in for the user's folder in test runs (phase 6 G, agent_test; 2026-12-27): the browser executor's primitive ops are
# served from a server temp folder. A deployed agent chat reaches the user's PC folder through the browser executor; a test has to
# run on the server, so the executor code stays as it is and only its primitive ops (list, read, write, walk, grep, read_b64,
# write_b64) are answered here (hooked to a session id with agentic_browser.serve_locally). Result shapes, error codes and caps copy
# static/agentic.js's fs functions, so the checks (judge, probe), the runs (call_tool) and the turn-end folder probe use the same
# code as a deployed chat.
# - Paths: '\\' → '/', a leading './' dropped, empty = the folder, absolute or '..' = outside. Being a server folder, names are
#   checked further (agents_store.clean_rel: drives, ':' streams, reserved names, trailing dots or spaces → exec) and a real
#   location outside the folder is outside.
# - read extracts documents (pdf, docx, pptx, xlsx) like the screen's /extract (agentic_docs.extract_text_safe, capped at
#   READ_MAX_CHARS × 4).
# - Errors are LocalOpError(code, error); agentic_browser.request turns them into BrowserOpError with the browser path's wording
#   (_message). OS error texts carry server paths, so they are never passed on.
# - Unavoidable differences: regexes run in Python re instead of the browser's JS RegExp (the server's translated pattern with
#   named groups turned back), folder entries come by name (the browser uses handle order), writes go temp file → swap (the
#   browser uses createWritable).
# - Re-review fix3 H4: model-given grep regexes never run inside the server process (Python's re holds the GIL, so one '(a+)+$'
#   froze the whole server). Scanning files and matching lines happen in a separate Python (-I, stdlib only) under a time cap
#   (GREP_KILL_SEC) and a memory cap (GREP_MEMORY_MB: a job object on Windows, RLIMIT_AS elsewhere). grep's glob is not turned into a
#   regex: it is matched without backtracking (glob_match, an NFA moving a set of states one character at a time, linear in name
#   length times pattern length).

from __future__ import annotations

import base64
import json
import os
import re
import sys
import tempfile

from app import agentic_docs, agentic_exec, agents_store
from app.agentic_browser import LocalOpError

FS_MAX_BYTES = 10 * 1024 * 1024        # = agentic.js FS_MAX_BYTES
FS_LIST_MAX = 500                      # = FS_LIST_MAX
FS_SCAN_MAX = 50000                    # = FS_SCAN_MAX
FS_GREP_FILE = 5 * 1024 * 1024         # = FS_GREP_FILE
FS_GREP_LINE = 300                     # = FS_GREP_LINE
FS_GREP_DEFAULT = 200                  # = FS_GREP_DEFAULT
FS_GREP_MAX = 1000                     # = FS_GREP_MAX
FS_GREP_SEC = 30.0                     # = FS_GREP_MS / 1000
FS_B64_MAX = 5 * 1024 * 1024           # = FS_B64_MAX
FS_DOC = ("pdf", "docx", "pptx", "xlsx")   # = FS_DOC(브라우저가 /extract 로 뽑는 문서 / documents extracted through /extract)
EXTRACT_MAX_BYTES = 20 * 1024 * 1024   # = agentic_api.EXTRACT_MAX_BYTES(/extract 413)
OS_FAILED = "파일을 다루지 못했습니다"   # OS 오류(서버 경로를 싣지 않는다) / an OS error, without the server path
_SURROGATE = re.compile("[\ud800-\udfff]")
# 재검토 fix3 H4: 격리 grep / re-review fix3 H4: the isolated grep
GREP_KILL_SEC = FS_GREP_SEC + 5.0        # 따로 띄운 프로세스를 끊는 시각(그 안의 30초 상한이 먼저) / the hard kill (the inner 30 s cap first)
GREP_MEMORY_MB = 512                     # 따로 띄운 프로세스의 메모리 상한 / the separate process's memory cap
GLOB_PATTERN_MAX = 1000                  # glob 패턴 길이 상한 / the glob pattern cap
TOO_SLOW = "처리가 너무 오래 걸려 멈췄습니다. 더 단순한 패턴이나 다른 방법으로 다시 시도하세요"
GREP_FAILED = "검색을 처리하지 못했습니다"

# glob 맞추기(역추적 없음): 이 모듈과 격리 grep 프로세스가 같은 글을 쓴다(exec) / the backtracking-free glob matcher, shared as source
# with the isolated grep process. agentic_exec._glob_body 와 같은 뜻: '**/' = 0개 이상의 폴더, '**' = 아무 글, '*' = '/' 밖의 아무 글,
# '?' = '/' 밖의 한 글자, '[…]' · '[!…]' = 글자 묶음, '{a,b}' = 고르기(한 겹), 그 밖 = 글자 그대로. 대소문자 무시(사용자 PC 와 같다)
# The same meaning as agentic_exec._glob_body: '**/' zero or more folders, '**' anything, '*' anything but '/', '?' one char but '/',
# '[…]' and '[!…]' classes, '{a,b}' choices (one level), anything else literal; case-insensitive (as on user PCs)
_GLOB_SRC = r'''
def _glob_class(body):
    items, k = [], 0
    while k < len(body):
        if k + 2 < len(body) and body[k + 1] == "-":
            items.append((body[k], body[k + 2]))
            k += 3
        else:
            items.append((body[k], body[k]))
            k += 1
    return items


def _glob_prog(pat, prog, nxt_holes):
    """패턴 → NFA 명령(('c', 판정) · ('s', [대상들]) · ('j', 대상)) / compile a glob into NFA instructions"""
    i, n = 0, len(pat)
    while i < n:
        c = pat[i]
        if c == "*":
            any_char = pat.startswith("**", i)
            if any_char and pat.startswith("/", i + 2):
                # (?:.*/)? → s[A, END]; A: s[B, C]; B: c(any) j A; C: c('/')
                s0 = len(prog); prog.append(["s", []])
                a = len(prog); prog.append(["s", []])
                b = len(prog); prog.append(["c", ("any",)]); prog.append(["j", a])
                cc = len(prog); prog.append(["c", ("lit", "/")])
                prog[a][1] = [b, cc]
                end = len(prog)
                prog[s0][1] = [a, end]
                i += 3
                continue
            s0 = len(prog); prog.append(["s", []])
            b = len(prog); prog.append(["c", ("any",) if any_char else ("noslash",)]); prog.append(["j", s0])
            prog[s0][1] = [b, len(prog)]
            i += 2 if any_char else 1
            continue
        if c == "?":
            prog.append(["c", ("noslash",)])
            i += 1
            continue
        if c == "[":
            j = pat.find("]", i + 1)
            if j >= 0:
                body = pat[i + 1:j]
                neg = body.startswith("!")
                prog.append(["c", ("class", neg, _glob_class(body[1:] if neg else body))])
                i = j + 1
                continue
        if c == "{":
            j = pat.find("}", i + 1)
            if j >= 0:
                s0 = len(prog); prog.append(["s", []])
                starts, jumps = [], []
                for alt in pat[i + 1:j].split(","):
                    starts.append(len(prog))
                    _glob_prog(alt, prog, None)
                    jumps.append(len(prog)); prog.append(["j", None])
                prog[s0][1] = starts
                for at in jumps:
                    prog[at][1] = len(prog)
                i = j + 1
                continue
        prog.append(["c", ("lit", c)])
        i += 1
    return prog


def _glob_test(t, ch, ci):
    kind = t[0]
    if kind == "any":
        return True
    if kind == "noslash":
        return ch != "/"
    if kind == "lit":
        return ch == t[1] or (ci and ch.lower() == t[1].lower())
    if kind == "class":
        cands = (ch, ch.lower(), ch.upper()) if ci else (ch,)
        hit = any(lo <= x <= hi for x in cands for lo, hi in t[2])
        return hit != t[1]
    return False


_GLOB_CACHE = {}
_GLOB_TRANS_MAX = 50000   # 패턴 하나의 (상태 집합, 글자) 기억 상한 / the per-pattern transition memo cap


def _glob_machine(pat, ci):
    """패턴 → 기계(명령 · 시작 상태 집합 · 옮김 기억). 같은 패턴은 다시 만들지 않는다(lazy DFA)
    A pattern → its machine (program, start state set, transition memo), built once per pattern (a lazy DFA)"""
    key = (pat, bool(ci))
    m = _GLOB_CACHE.get(key)
    if m is not None:
        return m
    prog = _glob_prog(pat, [], None)
    prog.append(["m", None])

    def close(states):
        out, stack = set(), list(states)
        while stack:
            pc = stack.pop()
            if pc in out:
                continue
            out.add(pc)
            op = prog[pc]
            if op[0] == "s":
                stack.extend(op[1])
            elif op[0] == "j":
                stack.append(op[1])
        return frozenset(out)
    m = {"prog": prog, "close": close, "start": close([0]), "trans": {}, "final": {}}
    if len(_GLOB_CACHE) >= 64:
        _GLOB_CACHE.clear()
    _GLOB_CACHE[key] = m
    return m


def glob_match(pat, name, ci=True):
    """glob 패턴이 이름 전체와 맞는가: 상태 집합을 한 글자씩 옮긴다(역추적 없음, 옮김은 기억해 두어 같은 패턴의 다음 이름은 표 찾기)
    Does the glob match the whole name: a state set moved one character at a time (no backtracking; transitions are memoised
    so later names under the same pattern are table lookups)"""
    m = _glob_machine(str(pat), ci)
    prog, trans, close = m["prog"], m["trans"], m["close"]
    cur = m["start"]
    for ch in str(name):
        k = (cur, ch)
        nxt = trans.get(k)
        if nxt is None:
            step = set()
            for pc in cur:
                op = prog[pc]
                if op[0] == "c" and _glob_test(op[1], ch, ci):
                    step.add(pc + 1)
            nxt = close(step) if step else frozenset()
            if len(trans) < _GLOB_TRANS_MAX:
                trans[k] = nxt
        if not nxt:
            return False
        cur = nxt
    fin = m["final"].get(cur)
    if fin is None:
        fin = m["final"][cur] = any(prog[pc][0] == "m" for pc in cur)
    return fin
'''
_GLOB_NS: dict = {}
exec(compile(_GLOB_SRC, "agentic_testfs_glob", "exec"), _GLOB_NS)   # noqa: S102 (이 모듈의 고정 글 / this module's own fixed source)


def glob_match(pattern: str, name: str, ci: bool = True) -> bool:
    """glob 패턴이 이름(또는 상대 경로) 전체와 맞는가: 역추적 없는 NFA(fix3 H4). 너무 긴 패턴은 맞지 않는 것으로 본다
    Does the glob match the whole name (or relative path): a backtracking-free NFA (fix3 H4); overlong patterns never match"""
    p = str(pattern or "")
    if len(p) > GLOB_PATTERN_MAX:
        return False
    return bool(_GLOB_NS["glob_match"](p, str(name or ""), ci))


# 격리 grep 프로세스(표준 라이브러리만, -I): 받은 파일 목록을 훑어 줄마다 정규식을 맞춘다 / the isolated grep process (stdlib only, -I)
_GREP_CHILD = _GLOB_SRC + r'''
import json, os, re, sys, time


def _decode(buf):
    if buf.startswith(b"\xef\xbb\xbf"):
        return buf[3:].decode("utf-8", "replace")
    if buf[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return buf[2:].decode("utf-16-le" if buf[:2] == b"\xff\xfe" else "utf-16-be")
        except UnicodeDecodeError:
            pass
    if b"\x00" in buf[:8192]:
        return None
    try:
        return buf.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return buf.decode("cp949")
    except UnicodeDecodeError:
        return buf.decode("utf-8", "replace")


def _main():
    try:
        import resource   # POSIX 만: 스스로 메모리 상한 / POSIX only: cap our own memory
        mb = int(os.environ.get("AI365_GREP_MEMORY_MB") or 0)
        if mb > 0:
            resource.setrlimit(resource.RLIMIT_AS, (mb * 1024 * 1024, mb * 1024 * 1024))
    except Exception:
        pass
    p = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    try:
        rx = re.compile(p["pattern"], int(p["flags"]))
    except re.error as e:
        return {"error": "regex", "message": str(e)[:300]}
    grx = None
    if not p.get("glob") and p.get("glob_re"):
        try:
            grx = re.compile(p["glob_re"], re.I)
        except re.error as e:
            return {"error": "glob", "message": str(e)[:300]}
    mx, by_path, deadline = int(p["max"]), bool(p["by_path"]), time.monotonic() + float(p["sec"])
    matches, hit_files, truncated = [], 0, bool(p.get("capped"))
    for rel, full, shown in p["files"]:
        if len(matches) >= mx:
            break
        if time.monotonic() > deadline:
            truncated = True
            break
        target = rel if by_path else rel.rsplit("/", 1)[-1]
        if p.get("glob") and not glob_match(p["glob"], target, True):
            continue
        if grx is not None and not grx.search(target):
            continue
        try:
            if os.path.getsize(full) > int(p["file_bytes"]):
                continue
            with open(full, "rb") as f:
                d = _decode(f.read())
        except OSError:
            continue
        if d is None:
            continue
        lines = re.split(r"\r\n|\r|\n", d)
        if lines and lines[-1] == "":
            lines.pop()
        hit = False
        for j, ln in enumerate(lines, 1):
            if not rx.search(ln):
                continue
            matches.append((shown or p["prefix"] + rel) + ":" + str(j) + ":" + ln[:int(p["line_chars"])])
            hit = True
            if len(matches) >= mx:
                truncated = True
                break
        if hit:
            hit_files += 1
    return {"matches": matches, "files": hit_files, "truncated": truncated}


try:
    _out = _main()
except MemoryError:
    _out = {"error": "memory"}
except Exception as _e:
    _out = {"error": type(_e).__name__}
sys.stdout.buffer.write(json.dumps(_out, ensure_ascii=False).encode("utf-8"))
'''


def _grep_isolated(payload: dict) -> dict:
    """격리 grep 한 번 → 결과 dict. 시간을 넘기면 끊고 LocalOpError(TOO_SLOW), 정규식 오류는 exec 오류(fix3 H4)
    One isolated grep → the result dict; past the time cap the process is killed (LocalOpError TOO_SLOW); regex errors are exec errors"""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    env = agentic_exec._child_env()   # noqa: SLF001 (비밀 변수 뺀 환경 / no secrets)
    env["PYTHONUTF8"] = "1"
    env["AI365_GREP_MEMORY_MB"] = str(GREP_MEMORY_MB)
    try:
        rc, out, _err, timed_out = agentic_exec.run_contained([sys.executable, "-I", "-c", _GREP_CHILD], data,
                                                              timeout=float(GREP_KILL_SEC), cwd=None, env=env, mem_mb=GREP_MEMORY_MB)
    except OSError as e:
        raise LocalOpError("exec", GREP_FAILED) from e
    if timed_out:
        raise LocalOpError("exec", TOO_SLOW)
    try:
        res = json.loads((out or b"").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        res = None
    if not isinstance(res, dict):
        raise LocalOpError("exec", GREP_FAILED)
    if res.get("error") == "regex":
        raise LocalOpError("exec", f"정규식 오류: {res.get('message') or ''}")
    if res.get("error") == "glob":
        raise LocalOpError("exec", f"glob 이 올바르지 않습니다: {res.get('message') or ''}")
    if res.get("error") == "memory":
        raise LocalOpError("exec", "검색에 메모리가 너무 많이 들어 멈췄습니다. 더 단순한 패턴으로 다시 시도하세요")
    if res.get("error") or rc not in (0, None):
        raise LocalOpError("exec", GREP_FAILED)
    return res


def _clamp(v, lo: int, hi: int, default: int) -> int:
    """fsClamp 와 같다(숫자가 아니면 기본값) / like fsClamp (the default for non-numbers)"""
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def decode(buf: bytes):
    """fsDecode 와 같은 순서: UTF-8 BOM → UTF-16 BOM → 앞 8KB 의 NUL(이진 = None) → UTF-8 → cp949 → 대체 문자 → (글, 인코딩, LE 인가)
    fsDecode's order: UTF-8 BOM, UTF-16 BOM, a NUL in the first 8 KB (binary = None), UTF-8, cp949, replacement → (text, enc, le)"""
    if buf.startswith(b"\xef\xbb\xbf"):
        return buf[3:].decode("utf-8", "replace"), "utf-8-sig", True
    if buf[:2] in (b"\xff\xfe", b"\xfe\xff"):
        le = buf[:2] == b"\xff\xfe"
        try:
            return buf[2:].decode("utf-16-le" if le else "utf-16-be"), "utf-16", le
        except UnicodeDecodeError:
            pass
    if b"\x00" in buf[:8192]:
        return None
    try:
        return buf.decode("utf-8"), "utf-8", True
    except UnicodeDecodeError:
        pass
    try:
        return buf.decode("cp949"), "cp949", True
    except UnicodeDecodeError:
        return buf.decode("utf-8", "replace"), "utf-8", True


def js_to_py(pattern: str) -> str:
    """서버가 JS RegExp 로 옮긴 패턴(agentic_browser.js_pattern) → 파이썬 re: 이름 있는 그룹만 되돌린다(\\uXXXX · \\x07 은 파이썬도 안다)
    The server's JS translation (agentic_browser.js_pattern) → Python re: only the named groups go back (\\uXXXX and \\x07 work)"""
    s = re.sub(r"\(\?<(?![=!])([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", str(pattern or ""))
    return re.sub(r"\\k<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P=\1)", s)


def _ms(path: str) -> int | None:
    try:
        n = int(os.stat(path).st_mtime * 1000)
    except OSError:
        return None
    return n if n > 0 else None


class LocalFolder:
    """서버 폴더 하나를 '쓰는 사람 폴더'로 삼아 브라우저 원시 op 에 답한다: fn(op, args) → 결과 dict, 오류는 LocalOpError
    Serves the browser's primitive ops from one server folder as the user's folder: fn(op, args) → result dict, LocalOpError on errors"""

    def __init__(self, root: str):
        self.root = os.path.realpath(str(root))
        self._root_nc = os.path.normcase(self.root)

    # ── 호출 / dispatch ──
    def __call__(self, op: str, args: dict | None) -> dict:
        fn = {"list": self.op_list, "read": self.op_read, "write": self.op_write, "walk": self.op_walk, "grep": self.op_grep,
              "read_b64": self.op_read_b64, "write_b64": self.op_write_b64}.get(op)
        if fn is None:
            raise LocalOpError("unsupported", f"알 수 없는 요청입니다: {op}")
        a = args if isinstance(args, dict) else {}
        try:
            return fn(a)
        except LocalOpError:
            raise
        except PermissionError as e:
            raise LocalOpError("exec", f"{OS_FAILED}(권한 없음)") from e
        except OSError as e:   # 서버 경로가 든 글은 싣지 않는다 / never pass texts holding server paths
            raise LocalOpError("exec", f"{OS_FAILED}({type(e).__name__})") from e

    # ── 경로 / paths ──
    @staticmethod
    def parts(raw) -> list[str]:
        """fsParts 와 같다 + 이름 검사 / like fsParts plus name checks"""
        p = "" if raw is None else str(raw)
        if "\x00" in p:
            raise LocalOpError("exec", "경로가 올바르지 않습니다")
        p = p.replace("\\", "/")
        if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
            raise LocalOpError("outside", f"폴더 밖 경로는 쓸 수 없습니다: {raw}")
        while p.startswith("./"):
            p = p[2:]
        out = [x for x in p.split("/") if x not in ("", ".")]
        if ".." in out:
            raise LocalOpError("outside", f"폴더 밖 경로는 쓸 수 없습니다: {raw}")
        if out:
            try:
                agents_store.clean_rel("/".join(out))
            except agents_store.PathError as e:
                raise LocalOpError("exec", str(e)) from None
        return out

    def _full(self, parts: list[str]) -> str:
        full = os.path.join(self.root, *parts) if parts else self.root
        real = os.path.normcase(os.path.realpath(full))
        if real != self._root_nc and not real.startswith(self._root_nc.rstrip("\\/") + os.sep):
            raise LocalOpError("outside", "폴더 밖 경로는 쓸 수 없습니다")
        return full

    def _file(self, parts: list[str], path: str) -> str:
        """있는 파일(중간 조각이 폴더가 아니면 notfound, 폴더면 isdir) / an existing file"""
        if not parts:
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        full = self._full(parts)
        if not os.path.isdir(os.path.dirname(full)):
            raise LocalOpError("notfound", f"파일이 없습니다: {path}")
        if os.path.isdir(full):
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        if not os.path.isfile(full):
            raise LocalOpError("notfound", f"파일이 없습니다: {path}")
        return full

    def _dir(self, parts: list[str], path: str) -> str:
        full = self._full(parts)
        if not os.path.exists(full):
            raise LocalOpError("notfound", f"폴더가 없습니다: {path}")
        if not os.path.isdir(full):
            raise LocalOpError("notdir", f"폴더가 아닙니다: {path}")
        return full

    def _mkdirs(self, parts: list[str], path: str) -> str:
        """상위 폴더를 만든다(가는 길에 파일이 있으면 notdir, fsDir 의 'mkdir') / make the parents (a file on the way → notdir)"""
        cur = self.root
        for seg in parts:
            cur = os.path.join(cur, seg)
            if os.path.isdir(cur):
                continue
            if os.path.exists(cur):
                raise LocalOpError("notdir", f"폴더가 아닙니다: {path}")
            os.mkdir(cur)
        self._full(parts)
        return cur

    @staticmethod
    def _put(full: str, data: bytes) -> None:
        """임시 파일에 쓰고 바꿔 넣는다(읽는 쪽이 반쯤 쓴 파일을 보지 않게) / write a temp file and swap it in"""
        d = os.path.dirname(full)
        fd, tmp = tempfile.mkstemp(prefix=".ai365-", suffix=".part", dir=d)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            agents_store.retry_replace(tmp, full)
            tmp = ""
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    # ── op ──
    def op_list(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        d = self._dir(self.parts(a.get("path")), path)
        items = []
        for n in os.listdir(d):
            full = os.path.join(d, n)
            items.append((n, os.path.isdir(full) and not os.path.islink(full), full))
        items.sort(key=lambda x: (not x[1], x[0].lower()))
        entries = []
        for n, is_dir, full in items[:FS_LIST_MAX]:
            if is_dir:
                entries.append({"name": n, "type": "dir", "size": 0, "mtime": None})
                continue
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            entries.append({"name": n, "type": "file", "size": size, "mtime": _ms(full)})
        return {"entries": entries, "truncated": len(items) > FS_LIST_MAX, "total": len(items)}

    def op_read(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        parts = self.parts(a.get("path"))
        full = self._file(parts, path)
        size = os.path.getsize(full)
        try:
            mx = float(a.get("max_bytes") or 0)
        except (TypeError, ValueError):
            mx = 0
        mx = int(mx) if mx > 0 else FS_MAX_BYTES
        if size > mx:
            raise LocalOpError("toolarge", "파일이 너무 큽니다(10MB 초과)")
        leaf = parts[-1]
        ext = leaf.rsplit(".", 1)[-1].lower() if "." in leaf else ""
        if ext in FS_DOC:
            if size > EXTRACT_MAX_BYTES:
                raise LocalOpError("toolarge", "파일이 너무 큽니다")
            with open(full, "rb") as f:
                data = f.read()
            cap = agentic_exec.READ_MAX_CHARS * 4
            try:
                text, cut = agentic_docs.extract_text_safe(data=data, name=leaf, max_chars=cap)
            except agentic_docs.DocError:   # /extract: 글을 못 뽑으면 200 + 빈 글 / /extract answers 200 with empty text
                text, cut = "", False
            text = str(text or "")
            return {"text": text[:cap], "size": size, "binary": False, "extracted": True, "truncated": bool(cut or len(text) > cap)}
        with open(full, "rb") as f:
            buf = f.read()
        d = decode(buf)
        if d is None:
            return {"text": "", "size": size, "binary": True, "extracted": False, "truncated": False}
        return {"text": d[0], "size": size, "binary": False, "extracted": False, "truncated": False, "encoding": d[1]}

    def op_write(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        parts = self.parts(a.get("path"))
        if not parts:
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        text = "" if a.get("text") is None else str(a.get("text"))
        text = _SURROGATE.sub("\ufffd", text)   # TextEncoder 처럼 짝 없는 서로게이트는 U+FFFD / lone surrogates become U+FFFD
        utf8 = text.encode("utf-8")
        if len(utf8) > FS_MAX_BYTES:
            raise LocalOpError("toolarge", "내용이 너무 큽니다(10MB 초과)")
        self._mkdirs(parts[:-1], path)
        full = self._full(parts)
        exists = os.path.lexists(full)
        if exists and os.path.isdir(full):
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        if exists and a.get("create_only"):
            raise LocalOpError("exists", f"이미 있는 파일입니다: {path}")
        old, enc, le = None, "utf-8", True
        if exists:
            try:
                if os.path.getsize(full) <= FS_MAX_BYTES:
                    with open(full, "rb") as f:
                        d = decode(f.read())
                    if d is not None:
                        old, enc, le = d
            except OSError:
                old = None
        if enc == "cp949":
            raise LocalOpError("exec", "cp949 파일은 브라우저 세션에서 다시 쓸 수 없습니다. UTF-8 로 바꿔 두세요")
        if enc == "utf-8-sig":
            data = b"\xef\xbb\xbf" + utf8
        elif enc == "utf-16":
            data = (b"\xff\xfe" + text.encode("utf-16-le")) if le else (b"\xfe\xff" + text.encode("utf-16-be"))
        else:
            data = utf8
        if len(data) > FS_MAX_BYTES:
            raise LocalOpError("toolarge", "내용이 너무 큽니다(10MB 초과)")
        self._put(full, data)
        return {"created": not exists, "bytes": len(data), "old_text": old}

    def _collect(self, d: str, prefix: str, skip: set, mx: int, out: list, st: dict) -> None:
        """fsCollect: 파일 먼저(이름순), 그다음 하위 폴더(skip 이름은 들어가지 않는다), mx 개 넘으면 capped / files first, then subfolders"""
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return
        subs = []
        for n in names:
            full = os.path.join(d, n)
            if os.path.isdir(full):
                if n not in skip and not os.path.islink(full):
                    subs.append(n)
                continue
            if len(out) >= mx:
                st["capped"] = True
                return
            out.append((prefix + n, full))
        for s in subs:
            if st["capped"]:
                return
            self._collect(os.path.join(d, s), prefix + s + "/", skip, mx, out, st)

    def op_walk(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        d = self._dir(self.parts(a.get("path")), path)
        skip = {str(x) for x in (a.get("skip") or []) if isinstance(x, str)} if isinstance(a.get("skip"), list) else set()
        files: list = []
        st = {"capped": False}
        self._collect(d, "", skip, _clamp(a.get("max"), 1, FS_SCAN_MAX, FS_SCAN_MAX), files, st)
        out = []
        for rel, full in files:
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            out.append({"rel": rel, "size": size, "mtime": _ms(full)})
        return {"files": out, "capped": st["capped"]}

    def op_grep(self, a: dict) -> dict:
        """fsGrep 과 같은 결과. 재검토 fix3 H4: 파일 훑기 · 정규식 맞추기는 격리 프로세스에서(_grep_isolated), glob 은 역추적 없는 맞추기
        fsGrep's result; re-review fix3 H4: scanning and regex matching run in an isolated process (_grep_isolated) and the glob is
        matched without backtracking"""
        pat = "" if a.get("pattern") is None else str(a.get("pattern"))
        if not pat:
            raise LocalOpError("exec", "pattern 이 비어 있습니다")
        flags = 0
        for c in dict.fromkeys(c for c in str(a.get("flags") or "") if c in "ims"):
            flags |= {"i": re.I, "m": re.M, "s": re.S}[c]
        path = str(a.get("path") or "")
        parts = self.parts(a.get("path"))
        skip = {str(x) for x in (a.get("skip") or []) if isinstance(x, str)} if isinstance(a.get("skip"), list) else set()
        mx = _clamp(a.get("max_results"), 1, FS_GREP_MAX, FS_GREP_DEFAULT)
        g = str(a.get("glob") or "").strip().replace("\\", "/")
        by_path = bool(a.get("by_path")) if a.get("by_path") is not None else ("/" in g)
        if len(g) > GLOB_PATTERN_MAX:
            raise LocalOpError("exec", "glob 이 너무 깁니다")
        files: list = []   # (rel, full, shown)
        st = {"capped": False}
        prefix = ""
        if not parts:
            got: list = []
            self._collect(self.root, "", skip, FS_SCAN_MAX, got, st)
            files = [(r, f, "") for r, f in got]
        else:
            if not os.path.isdir(os.path.dirname(self._full(parts))):
                raise LocalOpError("notfound", f"파일이 없습니다: {path}")
            full = self._full(parts)
            if os.path.isdir(full):
                prefix = "/".join(parts) + "/"
                got = []
                self._collect(full, "", skip, FS_SCAN_MAX, got, st)
                files = [(r, f, "") for r, f in got]
            elif os.path.isfile(full):
                files = [(parts[-1], full, "/".join(parts))]   # 파일 하나(이름으로 맞춘다) / a single file, matched by name
            else:
                raise LocalOpError("notfound", f"파일이 없습니다: {path}")
        res = _grep_isolated({"pattern": js_to_py(pat), "flags": flags, "glob": g,
                              "glob_re": "" if g else str(a.get("glob_re") or ""), "by_path": by_path, "max": mx,
                              "sec": FS_GREP_SEC, "file_bytes": FS_GREP_FILE, "line_chars": FS_GREP_LINE, "prefix": prefix,
                              "capped": bool(st["capped"]), "files": [list(x) for x in files]})
        matches = [m for m in (res.get("matches") or []) if isinstance(m, str)][:mx]
        return {"matches": matches, "count": len(matches), "files": int(res.get("files") or 0), "truncated": bool(res.get("truncated"))}

    def op_read_b64(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        full = self._file(self.parts(a.get("path")), path)
        size = os.path.getsize(full)
        try:
            want = float(a.get("max_bytes") or 0)
        except (TypeError, ValueError):
            want = 0
        mx = min(FS_B64_MAX, int(want) if want > 0 else FS_B64_MAX)
        if size > mx:
            raise LocalOpError("too_big", "파일이 너무 큽니다(5MB 초과)")
        with open(full, "rb") as f:
            data = f.read()
        return {"b64": base64.b64encode(data).decode("ascii"), "size": len(data)}

    def op_write_b64(self, a: dict) -> dict:
        path = str(a.get("path") or "")
        parts = self.parts(a.get("path"))
        if not parts:
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        try:
            data = base64.b64decode(re.sub(r"\s+", "", str(a.get("b64") or "")), validate=True)
        except (ValueError, TypeError):
            raise LocalOpError("exec", "base64 가 올바르지 않습니다") from None
        if len(data) > FS_B64_MAX:
            raise LocalOpError("too_big", "파일이 너무 큽니다(5MB 초과)")
        self._mkdirs(parts[:-1], path)
        full = self._full(parts)
        exists = os.path.lexists(full)
        if exists and os.path.isdir(full):
            raise LocalOpError("isdir", f"폴더입니다: {path}")
        if exists and a.get("create_only"):
            raise LocalOpError("exists", f"이미 있는 파일입니다: {path}")
        self._put(full, data)
        return {"bytes": len(data), "created": not exists}
