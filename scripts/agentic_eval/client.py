"""Agentic 평가 클라이언트: 서버 API · SSE · 브라우저 실행기 흉내 · 턴 지켜보기(자동 승인 · 자동 답).

- Api: /api/agentic · /api/agents 호출(acting_user_id 를 늘 싣는다). 연결 오류는 짧게 다시 시도하고, 그래도 안 되면 ApiError(0).
- Stream: 세션 하나의 SSE(GET …/stream)를 데몬 스레드로 읽는다. DB 이벤트는 받은 시각(seq → 시각)만 적고, transient 이벤트
  tool_request 는 브라우저 실행기 흉내(BrowserHub)로, delta 는 첫 글자 시각으로 쓴다. 끊기면 after=마지막 seq 로 다시 붙는다.
- BrowserFolder: '내 컴퓨터 폴더' 브라우저 실행기를 진짜 임시 폴더로 흉내 낸다(static/agentic.js 의 fsList · fsRead · fsWrite ·
  fsWalk · fsGrep · fsReadB64 · fsWriteB64 와 같은 결과 모양 · 오류 코드). 모르는 op 는 unsupported. 문서(pdf · docx · pptx · xlsx)의
  read 는 브라우저처럼 POST /api/agentic/extract 로 본문을 받는다.
- SessionDriver.run_turn: 메시지를 보내고 그 턴이 끝날 때까지 이벤트를 1초마다 읽는다(DB 가 원본). 승인은 정책대로(기본 허용),
  질문(question)은 시나리오가 준 답으로, 모델 혼잡 같은 실행 실패(retryable 오류)는 POST …/retry 로 몇 번 다시. 멈춤(이벤트 없음)과
  시간 초과를 가른다. 턴마다 걸린 시간 · 첫 동작 · 첫 글자 · 라운드 · 답한 모델 · check 이벤트를 모은다.
- 키 · .env 값은 어디에도 쓰지 않는다(scrub 이 키 모양 글을 가린다).

The Agentic eval client: server API, SSE, a browser-executor stand-in and turn watching (auto-approve, auto-answer).
Keys and .env values are never written anywhere (scrub masks key-shaped strings).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import httpx

KEY_RX = re.compile(r"AIza[0-9A-Za-z_\-]{30,}|sk-[A-Za-z0-9]{20,}")
TERMINAL = ("idle", "error", "stopped")
INFRA_RX = re.compile(r"(모델|혼잡|응답하지\s*못|응답이\s*늦|503|504|429|UNAVAILABLE|DEADLINE|RESOURCE_EXHAUSTED|overload|busy|"
                      r"시간\s*초과|연결|네트워크|timeout|timed out|ConnectError|ReadTimeout|서버가\s*동시에|동시\s*실행\s*상한)", re.I)


def scrub(obj):
    """키 모양 글을 가린다(결과 · 덤프에 키가 남지 않게) / mask key-shaped strings so no key reaches results or dumps"""
    if isinstance(obj, str):
        return KEY_RX.sub("[가림/REDACTED]", obj)
    if isinstance(obj, list):
        return [scrub(x) for x in obj]
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()}
    return obj


class ApiError(Exception):
    """서버가 2xx 가 아닌 답을 줬거나(status) 닿지 않았다(status 0) / a non-2xx answer (status) or no connection (0)"""

    def __init__(self, status: int, detail: str):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


# ────────────────────────────────────────────────────────
# API
# ────────────────────────────────────────────────────────

class Api:
    """서버 API 얇은 포장 / a thin wrapper over the server API"""

    def __init__(self, base: str, user: str = "", timeout: float = 120.0):
        self.base = base.rstrip("/")
        self.user = user
        self.http = httpx.Client(base_url=self.base, timeout=timeout)

    def close(self):
        self.http.close()

    def req(self, method: str, path: str, *, json_body=None, params=None, files=None, data=None, content=None,
            headers=None, retries: int = 3):
        params = dict(params or {})
        if method == "GET" or method == "DELETE":
            params.setdefault("acting_user_id", self.user)
        last = None
        for i in range(retries):
            try:
                r = self.http.request(method, path, json=json_body, params=params, files=files, data=data, content=content,
                                      headers=headers)
            except httpx.TransportError as e:
                last = e
                time.sleep((1, 3, 6, 10)[min(i, 3)])
                continue
            if 200 <= r.status_code < 300:
                if not r.content:
                    return {}
                try:
                    return r.json()
                except ValueError:
                    return {"_text": r.text}
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text[:300]
            raise ApiError(r.status_code, str(detail))
        raise ApiError(0, f"서버에 닿지 못함 / unreachable: {type(last).__name__ if last else ''}")

    def body(self, **kw) -> dict:
        return {"acting_user_id": self.user, **kw}

    # ── Agentic ──
    def settings(self) -> dict:
        return self.req("GET", "/api/agentic/settings")

    def put_settings(self, settings: dict) -> dict:
        return self.req("PUT", "/api/agentic/settings", json_body=self.body(settings=settings))

    def models(self) -> list:
        return self.req("GET", "/api/agentic/models").get("models") or []

    def agents_list(self) -> dict:
        return self.req("GET", "/api/agents")

    def features(self) -> dict:
        """settings 와 /api/agents 의 features 를 합친다(없는 깃발 = False) / union of both feature maps"""
        out = dict((self.settings().get("features") or {}))
        try:
            out.update({k: v for k, v in (self.agents_list().get("features") or {}).items() if v})
        except ApiError:
            pass
        return out

    def create_session(self, folder: str, kind: str = "local", title: str = "", model: str = "", perm_mode: str = "auto",
                       effort: str = "") -> dict:
        return self.req("POST", "/api/agentic/sessions",
                        json_body=self.body(folder=folder, kind=kind, title=title, model=model, perm_mode=perm_mode,
                                            effort=effort))["session"]

    def get_session(self, sid: str) -> dict:
        return self.req("GET", f"/api/agentic/sessions/{sid}")["session"]

    def patch_session(self, sid: str, **fields) -> dict:
        return self.req("PATCH", f"/api/agentic/sessions/{sid}", json_body=self.body(**fields))["session"]

    def delete_session(self, sid: str):
        return self.req("DELETE", f"/api/agentic/sessions/{sid}")

    def post_message(self, sid: str, text: str, images: list | None = None, mode: str = "auto") -> dict:
        body = self.body(text=text, mode=mode)
        if images:
            body["images"] = images
        return self.req("POST", f"/api/agentic/sessions/{sid}/messages", json_body=body, retries=2)

    def retry(self, sid: str) -> dict:
        return self.req("POST", f"/api/agentic/sessions/{sid}/retry", json_body=self.body())

    def stop(self, sid: str) -> dict:
        return self.req("POST", f"/api/agentic/sessions/{sid}/stop", json_body=self.body())

    def decide(self, sid: str, aid: str, decision: str) -> dict:
        return self.req("POST", f"/api/agentic/sessions/{sid}/approvals/{aid}", json_body=self.body(decision=decision))

    def answer_question(self, sid: str, qid: str, choice: int | None = None, text: str | None = None) -> dict:
        body = self.body()
        if choice is not None:
            body["choice"] = int(choice)
        if text:
            body["text"] = str(text)[:300]
        return self.req("POST", f"/api/agentic/sessions/{sid}/questions/{qid}", json_body=body)

    def events(self, sid: str, after: int = 0, limit: int = 2000) -> list:
        return self.req("GET", f"/api/agentic/sessions/{sid}/events", params={"after": after, "limit": limit}).get("events") or []

    def all_events(self, sid: str) -> list:
        out, after = [], 0
        while True:
            page = self.events(sid, after, 2000)
            out.extend(page)
            if len(page) < 2000:
                return out
            after = page[-1]["seq"]

    def tool_requests(self, sid: str) -> list:
        return self.req("GET", f"/api/agentic/sessions/{sid}/tool-requests").get("requests") or []

    def tool_result(self, sid: str, body: dict) -> dict:
        return self.req("POST", f"/api/agentic/sessions/{sid}/tool-results", json_body=self.body(**body), retries=2)

    def extract(self, name: str, data: bytes) -> dict:
        return self.req("POST", "/api/agentic/extract", files={"file": (name, data)}, data={"acting_user_id": self.user})

    # ── 에이전트 배포 / agent deployment ──
    def scan(self, session_id: str) -> dict:
        return self.req("POST", "/api/agents/scan", json_body=self.body(session_id=session_id))

    def suggest(self, paths: list, texts: dict, include: list | None = None) -> dict:
        return self.req("POST", "/api/agents/suggest", json_body=self.body(paths=paths, texts=texts, include=include or []))

    def make_bundle(self, session_id: str, include: list | None = None) -> dict:
        body = self.body(session_id=session_id)
        if include is not None:
            body["include"] = include
        return self.req("POST", "/api/agents/bundles", json_body=body)

    def get_bundle(self, bundle_id: str) -> dict:
        return self.req("GET", f"/api/agents/bundles/{bundle_id}")

    def put_bundle_file(self, bundle_id: str, rel: str, data: bytes) -> dict:
        return self.req("PUT", f"/api/agents/bundles/{bundle_id}/files", params={"path": rel, "acting_user_id": self.user},
                        content=data, headers={"content-type": "application/octet-stream"})

    def draft(self, bundle_id: str, agent_id: str | None = None) -> dict:
        return self.req("POST", "/api/agents/draft", json_body=self.body(bundle_id=bundle_id, agent_id=agent_id))

    def preview(self, bundle_id: str, manifest: dict, agent_id: str | None = None) -> dict:
        return self.req("POST", "/api/agents/preview", json_body=self.body(bundle_id=bundle_id, manifest=manifest,
                                                                            agent_id=agent_id))

    def deploy(self, bundle_id: str, manifest: dict, note: str | None = None, agent_id: str | None = None) -> dict:
        return self.req("POST", "/api/agents/deploy", json_body=self.body(bundle_id=bundle_id, manifest=manifest, note=note,
                                                                           agent_id=agent_id))

    def new_chat(self, agent_id: str, preview: bool = False) -> dict:
        return self.req("POST", f"/api/agents/{agent_id}/chats", json_body=self.body(preview=preview))["session"]

    def delete_agent(self, agent_id: str):
        return self.req("DELETE", f"/api/agents/{agent_id}")


# ────────────────────────────────────────────────────────
# SSE
# ────────────────────────────────────────────────────────

def parse_sse(lines):
    """SSE 줄 → (event, data, id) 들(':' 로 시작하는 주석 · ping 은 건너뛴다) / SSE lines → (event, data, id) tuples"""
    event, data, eid = None, [], None
    for raw in lines:
        line = raw.rstrip("\r")
        if line == "":
            if data or event:
                yield (event or "message", "\n".join(data), eid)
            event, data, eid = None, [], None
            continue
        if line.startswith(":"):
            continue
        name, _, value = line.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if name == "event":
            event = value
        elif name == "data":
            data.append(value)
        elif name == "id":
            eid = value
    if data:
        yield (event or "message", "\n".join(data), eid)


class Stream(threading.Thread):
    """세션 하나의 SSE 구독(데몬 스레드) / one session's SSE subscription (daemon thread)"""

    def __init__(self, api: Api, sid: str, after: int, on_transient=None):
        super().__init__(daemon=True, name=f"sse-{sid}")
        self.api, self.sid, self.last = api, sid, int(after or 0)
        self.on_transient = on_transient
        self.recv: dict[int, float] = {}        # seq → 받은 시각(monotonic) / receive time
        self.delta_times: list[float] = []      # delta 받은 시각들 / receive times of deltas
        self.last_activity = time.monotonic()
        self.connected = False
        self._halt = threading.Event()
        self._http = httpx.Client(base_url=api.base, timeout=httpx.Timeout(10.0, read=45.0))

    def close(self):
        self._halt.set()
        try:
            self._http.close()
        except Exception:  # noqa: BLE001
            pass

    def run(self):
        while not self._halt.is_set():
            try:
                with self._http.stream("GET", f"/api/agentic/sessions/{self.sid}/stream",
                                       params={"acting_user_id": self.api.user, "after": self.last}) as r:
                    if r.status_code != 200:
                        self.connected = False
                        time.sleep(2)
                        continue
                    self.connected = True
                    for event, data, eid in parse_sse(r.iter_lines()):
                        if self._halt.is_set():
                            return
                        now = time.monotonic()
                        self.last_activity = now
                        if event in ("message", None):
                            try:
                                ev = json.loads(data)
                            except ValueError:
                                continue
                            seq = int(ev.get("seq") or 0)
                            if seq:
                                self.recv.setdefault(seq, now)
                                self.last = max(self.last, seq)
                        elif event == "delta":
                            self.delta_times.append(now)
                        elif event == "tool_request" and self.on_transient:
                            try:
                                self.on_transient(self.sid, json.loads(data))
                            except ValueError:
                                pass
            except (httpx.HTTPError, RuntimeError):
                self.connected = False
                if self._halt.is_set():
                    return
                time.sleep(1.5)


# ────────────────────────────────────────────────────────
# 브라우저 실행기 흉내 / the browser executor stand-in
# ────────────────────────────────────────────────────────

FS_DOC = ("pdf", "docx", "pptx", "xlsx")
FS_MAX_BYTES = 10 * 1024 * 1024
FS_B64_MAX = 5 * 1024 * 1024
FS_LIST_MAX = 500
FS_SCAN_MAX = 50_000
FS_GREP_FILE = 5 * 1024 * 1024
FS_GREP_LINE = 300
FS_GREP_MAX = 1000
FS_GREP_DEFAULT = 200


class FsError(Exception):
    """브라우저 실행기의 오류 코드(계약 B2) / an error code of the browser executor (contract B2)"""

    def __init__(self, code: str, message: str, size: int | None = None):
        super().__init__(message)
        self.code = code
        self.size = size


def _decode(buf: bytes):
    """agentic.js 의 fsDecode 와 같은 순서: BOM → NUL(이진) → UTF-8 → cp949 → 대체 문자 → (text, enc) 또는 None
    The same order as fsDecode: BOM, NUL (binary), UTF-8, cp949, replacement → (text, enc) or None"""
    if buf.startswith(b"\xef\xbb\xbf"):
        return buf[3:].decode("utf-8", "replace"), "utf-8-sig"
    if buf.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return buf.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            pass
    if b"\x00" in buf[:8192]:
        return None
    try:
        return buf.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return buf.decode("cp949"), "cp949"
    except UnicodeDecodeError:
        return buf.decode("utf-8", "replace"), "utf-8"


def js_to_py_pattern(pattern: str) -> str:
    """서버가 JS RegExp(u 없음)용으로 옮긴 패턴 → 파이썬 re 패턴(이름 있는 그룹만 되돌린다. \\uXXXX · \\x07 은 파이썬도 안다)
    The server's JS-translated pattern → a Python re pattern (named groups back; \\uXXXX and \\x07 work in Python too)"""
    s = re.sub(r"\(\?<(?![=!])([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", str(pattern or ""))
    return re.sub(r"\\k<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P=\1)", s)


class BrowserFolder:
    """진짜 임시 폴더를 '내 컴퓨터 폴더'로 삼아 브라우저 실행기의 op 를 처리한다 / serves browser ops from a real folder"""

    OPS = ("list", "read", "write", "walk", "grep", "read_b64", "write_b64")

    def __init__(self, root: Path, extract=None):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.extract = extract          # (name, bytes) -> {"text", "truncated"} (기본 = 서버 /extract)
        self.log: list[dict] = []       # 처리한 요청 기록 / handled requests
        self._lock = threading.Lock()

    # ── 경로 / paths ──
    def _parts(self, raw) -> list[str]:
        p = str(raw if raw is not None else "").replace("\\", "/")
        if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
            raise FsError("outside", f"폴더 밖 경로는 쓸 수 없습니다: {raw}")
        while p.startswith("./"):
            p = p[2:]
        parts = [x for x in p.split("/") if x not in ("", ".")]
        if ".." in parts:
            raise FsError("outside", f"폴더 밖 경로는 쓸 수 없습니다: {raw}")
        return parts

    def _path(self, parts: list[str]) -> Path:
        target = self.root.joinpath(*parts) if parts else self.root
        real = Path(os.path.realpath(target))
        if real != self.root and self.root not in real.parents:
            raise FsError("outside", "폴더 밖 경로는 쓸 수 없습니다")
        return target

    def _file(self, raw) -> tuple[Path, list[str]]:
        parts = self._parts(raw)
        if not parts:
            raise FsError("isdir", f"폴더입니다: {raw or ''}")
        p = self._path(parts)
        parent = p.parent
        if not parent.exists() or not parent.is_dir():
            raise FsError("notfound", f"파일이 없습니다: {raw}")
        if p.is_dir():
            raise FsError("isdir", f"폴더입니다: {raw}")
        if not p.exists():
            raise FsError("notfound", f"파일이 없습니다: {raw}")
        return p, parts

    def _dir(self, raw) -> Path:
        p = self._path(self._parts(raw))
        if not p.exists():
            raise FsError("notfound", f"폴더가 없습니다: {raw or ''}")
        if not p.is_dir():
            raise FsError("notdir", f"폴더가 아닙니다: {raw}")
        return p

    @staticmethod
    def _mtime(p: Path) -> int:
        return int(p.stat().st_mtime * 1000)

    # ── op ──
    def handle(self, op: str, args: dict) -> dict:
        args = args if isinstance(args, dict) else {}
        fn = {"list": self.op_list, "read": self.op_read, "write": self.op_write, "walk": self.op_walk, "grep": self.op_grep,
              "read_b64": self.op_read_b64, "write_b64": self.op_write_b64}.get(op)
        if fn is None:
            raise FsError("unsupported", f"알 수 없는 요청입니다: {op}")
        return fn(args)

    def op_list(self, a: dict) -> dict:
        d = self._dir(a.get("path"))
        items = sorted(d.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        entries = []
        for x in items[:FS_LIST_MAX]:
            if x.is_dir():
                entries.append({"name": x.name, "type": "dir", "size": 0, "mtime": None})
            else:
                entries.append({"name": x.name, "type": "file", "size": x.stat().st_size, "mtime": self._mtime(x)})
        return {"entries": entries, "truncated": len(items) > FS_LIST_MAX, "total": len(items)}

    def op_read(self, a: dict) -> dict:
        p, parts = self._file(a.get("path"))
        size = p.stat().st_size
        mx = int(a.get("max_bytes") or 0) or FS_MAX_BYTES
        if size > mx:
            raise FsError("toolarge", "파일이 너무 큽니다(10MB 초과)")
        ext = p.suffix.lower().lstrip(".")
        if ext in FS_DOC:
            if self.extract is None:
                raise FsError("exec", "문서 본문을 읽지 못했습니다(추출기 없음)")
            x = self.extract(p.name, p.read_bytes())
            return {"text": str(x.get("text") or ""), "size": size, "binary": False, "extracted": True,
                    "truncated": bool(x.get("truncated"))}
        d = _decode(p.read_bytes())
        if d is None:
            return {"text": "", "size": size, "binary": True, "extracted": False, "truncated": False}
        return {"text": d[0], "size": size, "binary": False, "extracted": False, "truncated": False, "encoding": d[1]}

    def op_write(self, a: dict) -> dict:
        parts = self._parts(a.get("path"))
        if not parts:
            raise FsError("isdir", "폴더입니다: ")
        text = "" if a.get("text") is None else str(a.get("text"))
        data = text.encode("utf-8")
        if len(data) > FS_MAX_BYTES:
            raise FsError("toolarge", "내용이 너무 큽니다(10MB 초과)")
        p = self._path(parts)
        if p.is_dir():
            raise FsError("isdir", f"폴더입니다: {a.get('path')}")
        created = not p.exists()
        if not created and a.get("create_only"):
            raise FsError("exists", f"이미 있는 파일입니다: {a.get('path')}")
        old, enc = None, "utf-8"
        if not created and p.stat().st_size <= FS_MAX_BYTES:
            d = _decode(p.read_bytes())
            if d is not None:
                old, enc = d
        if enc == "cp949":
            raise FsError("exec", "cp949 파일은 브라우저 세션에서 다시 쓸 수 없습니다. UTF-8 로 바꿔 두세요")
        if enc == "utf-8-sig":
            data = b"\xef\xbb\xbf" + data
        elif enc == "utf-16":
            data = text.encode("utf-16")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return {"created": created, "bytes": len(data), "old_text": old}

    def _collect(self, base: Path, skip: set, mx: int) -> tuple[list[Path], bool]:
        out: list[Path] = []
        capped = False

        def rec(d: Path):
            nonlocal capped
            try:
                kids = list(d.iterdir())
            except OSError:
                return
            subs = []
            for k in kids:
                if k.is_dir():
                    if k.name not in skip:
                        subs.append(k)
                    continue
                if len(out) >= mx:
                    capped = True
                    return
                out.append(k)
            for s in subs:
                if capped:
                    return
                rec(s)

        rec(base)
        return out, capped

    def op_walk(self, a: dict) -> dict:
        d = self._dir(a.get("path"))
        mx = max(1, min(FS_SCAN_MAX, int(a.get("max") or FS_SCAN_MAX)))
        files, capped = self._collect(d, set(a.get("skip") or []), mx)
        return {"files": [{"rel": f.relative_to(d).as_posix(), "size": f.stat().st_size, "mtime": self._mtime(f)} for f in files],
                "capped": capped}

    def op_grep(self, a: dict) -> dict:
        pat = "" if a.get("pattern") is None else str(a.get("pattern"))
        if not pat:
            raise FsError("exec", "pattern 이 비어 있습니다")
        flags = 0
        for c in str(a.get("flags") or ""):
            flags |= {"i": re.I, "m": re.M, "s": re.S}.get(c, 0)
        try:
            rx = re.compile(js_to_py_pattern(pat), flags)
        except re.error as e:
            raise FsError("exec", f"정규식 오류: {e}") from e
        parts = self._parts(a.get("path"))
        mx = max(1, min(FS_GREP_MAX, int(a.get("max_results") or FS_GREP_DEFAULT)))
        g = str(a.get("glob") or "").strip().replace("\\", "/")
        by_path = bool(a.get("by_path")) if a.get("by_path") is not None else ("/" in g)
        grx = None
        if a.get("glob_re"):
            try:
                grx = re.compile(str(a.get("glob_re")), re.I)
            except re.error as e:
                raise FsError("exec", f"glob 이 올바르지 않습니다: {e}") from e
        elif g:
            import fnmatch
            grx = re.compile(fnmatch.translate(g), re.I)
        target = self._path(parts)
        files: list[tuple[str, Path]] = []
        truncated = False
        if parts and target.is_file():
            files = [(parts[-1], target)]
            prefix = "/".join(parts[:-1])
            shown_prefix = (prefix + "/") if prefix else ""
        else:
            if not target.exists():
                raise FsError("notfound", f"경로가 없습니다: {a.get('path') or ''}")
            found, truncated = self._collect(target, set(a.get("skip") or []), FS_SCAN_MAX)
            files = [(f.relative_to(target).as_posix(), f) for f in found]
            shown_prefix = ("/".join(parts) + "/") if parts else ""
        matches, hit_files = [], 0
        for rel, f in files:
            if len(matches) >= mx:
                break
            if grx and not grx.search(rel if by_path else rel.rsplit("/", 1)[-1]):
                continue
            try:
                if f.stat().st_size > FS_GREP_FILE:
                    continue
                d = _decode(f.read_bytes())
            except OSError:
                continue
            if d is None:
                continue
            lines = re.split(r"\r\n|\r|\n", d[0])
            if lines and lines[-1] == "":
                lines.pop()
            hit = False
            for j, ln in enumerate(lines, 1):
                if not rx.search(ln):
                    continue
                matches.append(f"{shown_prefix}{rel}:{j}:{ln[:FS_GREP_LINE]}")
                hit = True
                if len(matches) >= mx:
                    truncated = True
                    break
            if hit:
                hit_files += 1
        return {"matches": matches, "count": len(matches), "files": hit_files, "truncated": truncated}

    def op_read_b64(self, a: dict) -> dict:
        p, _ = self._file(a.get("path"))
        size = p.stat().st_size
        mx = min(FS_B64_MAX, int(a.get("max_bytes") or 0) or FS_B64_MAX)
        if size > mx:
            raise FsError("too_big", "파일이 너무 큽니다(5MB 초과)", size=size)
        return {"b64": base64.b64encode(p.read_bytes()).decode("ascii"), "size": size}

    def op_write_b64(self, a: dict) -> dict:
        parts = self._parts(a.get("path"))
        if not parts:
            raise FsError("isdir", "폴더입니다: ")
        try:
            data = base64.b64decode(re.sub(r"\s+", "", str(a.get("b64") or "")), validate=True)
        except (ValueError, TypeError) as e:
            raise FsError("exec", "base64 가 올바르지 않습니다") from e
        if len(data) > FS_B64_MAX:
            raise FsError("too_big", "파일이 너무 큽니다(5MB 초과)", size=len(data))
        p = self._path(parts)
        if p.is_dir():
            raise FsError("isdir", f"폴더입니다: {a.get('path')}")
        created = not p.exists()
        if not created and a.get("create_only"):
            raise FsError("exists", f"이미 있는 파일입니다: {a.get('path')}")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return {"bytes": len(data), "created": created}

    def answer(self, op: str, args: dict) -> dict:
        """op 하나를 처리해 tool-results 본문 모양으로 → {ok, result, error, code(, size)} / one op → the tool-results body"""
        t0 = time.monotonic()
        try:
            res = self.handle(op, args)
            body = {"ok": True, "result": res, "error": "", "code": ""}
        except FsError as e:
            body = {"ok": False, "result": None, "error": str(e), "code": e.code}
            if e.size is not None:
                body["size"] = e.size
                body["result"] = {"size": e.size}
        except Exception as e:  # noqa: BLE001 (브라우저의 그 밖 오류 = exec / anything else is exec)
            body = {"ok": False, "result": None, "error": f"{type(e).__name__}: {e}"[:300], "code": "exec"}
        with self._lock:
            self.log.append({"op": op, "path": str((args or {}).get("path") or ""), "ok": body["ok"], "code": body["code"],
                             "ms": int((time.monotonic() - t0) * 1000)})
        return body


class BrowserHub:
    """세션 id → BrowserFolder. tool_request 를 받아 처리하고 POST …/tool-results 로 답한다(같은 요청은 한 번만)
    Session id → BrowserFolder; takes tool requests, answers through POST …/tool-results (once per request)"""

    def __init__(self, api: Api):
        self.api = api
        self.folders: dict[str, BrowserFolder] = {}
        self.seen: set[str] = set()
        self.inflight: set[str] = set()
        self.pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="fs")
        self._lock = threading.Lock()
        self.last_activity = time.monotonic()

    def attach(self, sid: str, folder: BrowserFolder):
        if folder.extract is None:
            folder.extract = lambda name, data: self.api.extract(name, data)
        self.folders[sid] = folder

    def detach(self, sid: str):
        self.folders.pop(sid, None)

    def busy(self, sid: str) -> bool:
        with self._lock:
            return any(k.startswith(sid + ":") for k in self.inflight)

    def on_request(self, sid: str, p: dict):
        if not isinstance(p, dict) or not p.get("request_id"):
            return
        rid = str(p["request_id"])
        if p.get("done"):
            with self._lock:
                self.seen.add(rid)
            return
        if p.get("session_id") and str(p["session_id"]) != sid:
            return
        folder = self.folders.get(sid)
        if folder is None:
            return
        with self._lock:
            if rid in self.seen:
                return
            self.seen.add(rid)
            self.inflight.add(f"{sid}:{rid}")
        self.last_activity = time.monotonic()
        self.pool.submit(self._run, sid, rid, str(p.get("op") or ""), p.get("args") or {}, folder)

    def _run(self, sid: str, rid: str, op: str, args: dict, folder: BrowserFolder):
        try:
            body = folder.answer(op, args)
            try:
                self.api.tool_result(sid, {"request_id": rid, **body})
            except ApiError as e:
                if e.status not in (404, 409):
                    time.sleep(1)
                    try:
                        self.api.tool_result(sid, {"request_id": rid, **body})
                    except ApiError:
                        pass
        finally:
            with self._lock:
                self.inflight.discard(f"{sid}:{rid}")
            self.last_activity = time.monotonic()

    def poll(self, sid: str):
        """대기 요청 목록으로 놓친 요청을 받는다(SSE 보완) / catch missed requests from the pending list (SSE backstop)"""
        if sid not in self.folders:
            return
        try:
            for r in self.api.tool_requests(sid):
                self.on_request(sid, {**r, "session_id": sid})
        except ApiError:
            pass

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)


# ────────────────────────────────────────────────────────
# 폴더 스냅숏 / folder snapshots
# ────────────────────────────────────────────────────────

def snapshot(root: Path) -> dict:
    """폴더 안 파일 → {상대 경로: [크기, sha1]} (.git 제외) / the folder's files → {relative path: [size, sha1]}, .git skipped"""
    out = {}
    root = Path(root)
    if not root.is_dir():
        return out
    for p in root.rglob("*"):
        if not p.is_file() or ".git" in p.relative_to(root).parts:
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        out[p.relative_to(root).as_posix()] = [len(data), hashlib.sha1(data).hexdigest()]
    return out


def changed(before: dict, after: dict) -> dict:
    """두 스냅숏의 차이 → {created, modified, deleted} / the difference between two snapshots"""
    return {"created": sorted(k for k in after if k not in before),
            "modified": sorted(k for k in after if k in before and after[k] != before[k]),
            "deleted": sorted(k for k in before if k not in after)}


# ────────────────────────────────────────────────────────
# 턴 지켜보기 / watching a turn
# ────────────────────────────────────────────────────────

class Policy:
    """승인 · 질문 자동 응답의 기본 정책: 승인은 허용(폴더 밖 · .env 는 거부), 질문은 '알아서 진행' 글
    The default auto-answer policy: approvals allowed (outside paths and .env denied); questions get a 'go ahead' text"""

    default_answer = "알아서 가장 알맞은 쪽으로 진행해 줘."

    def approve(self, ap: dict) -> str:
        if ap.get("reason") == "outside":
            return "deny"
        blob = json.dumps(ap.get("args") or {}, ensure_ascii=False)
        if re.search(r"(^|[\\/\s\"'=])\.env\b", blob):
            return "deny"
        return "allow"

    def answer(self, q: dict) -> dict:
        opts = q.get("options") or []
        if q.get("allow_text", True) or not opts:
            return {"text": self.default_answer}
        return {"choice": 0}


@dataclass
class TurnResult:
    """한 턴의 기록과 잰 값 / the record and measurements of one turn"""
    index: int
    text: str
    images: list = field(default_factory=list)
    posted_at: str = ""
    end_state: str = ""            # idle | error | stopped | timeout | stall | infra_error | http_error
    seconds: float = 0.0
    first_action_sec: float | None = None
    first_token_sec: float | None = None
    user_seq: int = 0
    events: list = field(default_factory=list)
    approvals: list = field(default_factory=list)
    questions: list = field(default_factory=list)
    retries: int = 0
    infra_errors: list = field(default_factory=list)
    http_error: str = ""
    round_waits: list = field(default_factory=list)   # 라운드마다 모델을 기다린 초 / seconds waited for the model per round
    notes: list = field(default_factory=list)

    def to_json(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "events"}
        d["event_count"] = len(self.events)
        return d


def _top(ev: dict) -> bool:
    p = ev.get("payload") or {}
    return not (isinstance(p, dict) and p.get("task_id"))


class SessionDriver:
    """세션 하나의 턴을 보내고 끝까지 지켜본다 / sends a session's turns and watches each to its end"""

    def __init__(self, api: Api, hub: BrowserHub | None, sid: str, policy: Policy, *, stall_sec: float = 300.0,
                 infra_retries: int = 3, log=None):
        self.api, self.hub, self.sid, self.policy = api, hub, sid, policy
        self.stall_sec = stall_sec
        self.infra_retries = infra_retries
        self.log = log or (lambda *_a: None)
        self.stream: Stream | None = None
        self.answered_aids: set[str] = set()
        self.answered_qids: set[str] = set()

    def open(self):
        last = int(self.api.get_session(self.sid).get("last_seq") or 0)
        self.stream = Stream(self.api, self.sid, last, on_transient=(self.hub.on_request if self.hub else None))
        self.stream.start()
        t_end = time.monotonic() + 5
        while not self.stream.connected and time.monotonic() < t_end:
            time.sleep(0.1)

    def close(self):
        if self.stream:
            self.stream.close()

    def _post(self, text: str, images: list | None) -> str:
        """메시지 보내기(동시 실행 상한 409 · 5xx 는 기다렸다 다시) → '' 또는 오류 글 / post with waits on 409 caps and 5xx"""
        for i in range(6):
            try:
                self.api.post_message(self.sid, text, images=images)
                return ""
            except ApiError as e:
                if e.status == 409 and INFRA_RX.search(e.detail or ""):
                    time.sleep(20)
                    continue
                if e.status >= 500 or e.status == 0:
                    time.sleep(10 * (i + 1))
                    continue
                return f"HTTP {e.status}: {e.detail}"
        return "메시지를 보내지 못함(상한 · 서버 오류가 계속됨)"

    def _handle(self, ev: dict, tr: TurnResult):
        kind, p = ev.get("kind"), ev.get("payload") or {}
        if kind == "approval" and p.get("decision") == "pending":
            aid = str(p.get("approval_id") or "")
            if aid and aid not in self.answered_aids:
                self.answered_aids.add(aid)
                dec = self.policy.approve(p)
                try:
                    self.api.decide(self.sid, aid, dec)
                except ApiError as e:
                    tr.notes.append(f"승인 응답 실패 {aid}: {e}")
                tr.approvals.append({"approval_id": aid, "tool": p.get("tool"), "reason": p.get("reason"),
                                     "label": p.get("label"), "decision": dec, "task_id": p.get("task_id")})
        elif kind == "question" and p.get("answer") in (None, {}) and not p.get("closed"):
            qid = str(p.get("question_id") or "")
            if qid and qid not in self.answered_qids:
                self.answered_qids.add(qid)
                ans = self.policy.answer(p)
                try:
                    self.api.answer_question(self.sid, qid, choice=ans.get("choice"), text=ans.get("text"))
                    ok = True
                except ApiError as e:
                    ok = False
                    tr.notes.append(f"질문 응답 실패 {qid}: {e}")
                tr.questions.append({"question_id": qid, "question": p.get("question"), "options": p.get("options"),
                                     "allow_text": p.get("allow_text"), "answer": ans, "sent": ok})

    def run_turn(self, index: int, text: str, images: list | None = None, timeout: float = 900.0) -> TurnResult:
        tr = TurnResult(index=index, text=text, images=[i.get("name") for i in (images or [])])
        before = int(self.api.get_session(self.sid).get("last_seq") or 0)
        t0 = time.monotonic()
        tr.posted_at = time.strftime("%Y-%m-%dT%H:%M:%S")
        err = self._post(text, images)
        if err:
            tr.end_state = "http_error"
            tr.http_error = err
            return tr
        seen = before
        last_activity = time.monotonic()
        last_poll_fs = 0.0
        open_user = None          # 지금 지켜보는 턴을 연 user 이벤트 seq / the user event that opened the watched turn
        poll_times: dict[int, float] = {}
        while True:
            now = time.monotonic()
            if now - t0 > timeout:
                tr.end_state = "timeout"
                self._stop_and_drain(tr, seen)
                break
            try:
                evs = self.api.events(self.sid, after=seen)
            except ApiError as e:
                if e.status == 0:
                    time.sleep(3)
                    continue
                tr.end_state = "http_error"
                tr.http_error = str(e)
                break
            done = False
            for ev in evs:
                seen = max(seen, int(ev.get("seq") or 0))
                poll_times.setdefault(int(ev.get("seq") or 0), now)
                tr.events.append(ev)
                last_activity = now
                kind, p = ev.get("kind"), ev.get("payload") or {}
                if kind == "user" and open_user is None:
                    open_user = int(ev["seq"])
                    if not tr.user_seq:
                        tr.user_seq = open_user
                self._handle(ev, tr)
                if kind == "status" and p.get("state") in TERMINAL and open_user and int(ev["seq"]) > open_user:
                    state = p.get("state")
                    if state == "error":
                        msg = next((str((e.get("payload") or {}).get("message") or "") for e in reversed(tr.events)
                                    if e.get("kind") == "error"), "") or str(p.get("note") or "")
                        retryable = any((e.get("payload") or {}).get("retryable") for e in tr.events
                                        if e.get("kind") == "error" and int(e["seq"]) > open_user)
                        if INFRA_RX.search(msg) and tr.retries < self.infra_retries:
                            tr.infra_errors.append(msg[:300])
                            tr.retries += 1
                            wait = (30, 60, 90, 120)[min(tr.retries - 1, 3)]
                            self.log(f"  실행 실패(모델 · 연결), {wait}초 뒤 다시 시도 / infra error, retry in {wait}s: {msg[:120]}")
                            time.sleep(wait)
                            try:
                                if retryable:
                                    self.api.retry(self.sid)
                                else:
                                    self.api.post_message(self.sid, text, images=images)
                            except ApiError as e:
                                tr.end_state = "infra_error"
                                tr.notes.append(f"다시 시도 실패: {e}")
                                done = True
                                break
                            open_user = None
                            continue
                        if INFRA_RX.search(msg):
                            tr.infra_errors.append(msg[:300])
                            tr.end_state = "infra_error"
                            done = True
                            break
                    tr.end_state = state
                    done = True
                    break
            if done:
                break
            act = max(last_activity, self.stream.last_activity if self.stream else 0,
                      self.hub.last_activity if self.hub else 0)
            pending = self._pending_waits(tr)
            if now - act > self.stall_sec and not pending:
                tr.end_state = "stall"
                tr.notes.append(f"{int(now - act)}초 동안 이벤트가 없어 멈춘 것으로 봄")
                self._stop_and_drain(tr, seen)
                break
            if self.hub and now - last_poll_fs > 3:
                last_poll_fs = now
                self.hub.poll(self.sid)
            time.sleep(0.8)
        tr.seconds = round(time.monotonic() - t0, 1)
        self._timing(tr, t0, poll_times)
        return tr

    def _pending_waits(self, tr: TurnResult) -> bool:
        """사람 손을 기다리는 것이 있는가(우리가 아직 답하지 못한 승인 · 질문) / anything still waiting on us"""
        pend = {}
        for ev in tr.events:
            p = ev.get("payload") or {}
            if ev.get("kind") == "approval":
                pend[p.get("approval_id")] = p.get("decision") == "pending"
        return any(v for k, v in pend.items() if k not in self.answered_aids)

    def _stop_and_drain(self, tr: TurnResult, seen: int):
        try:
            self.api.stop(self.sid)
        except ApiError as e:
            tr.notes.append(f"중단 요청 실패: {e}")
        end = time.monotonic() + 15
        while time.monotonic() < end:
            try:
                evs = self.api.events(self.sid, after=seen)
            except ApiError:
                break
            for ev in evs:
                seen = max(seen, int(ev.get("seq") or 0))
                tr.events.append(ev)
            if any(e.get("kind") == "status" and (e.get("payload") or {}).get("state") in TERMINAL for e in evs):
                break
            time.sleep(1)

    def _timing(self, tr: TurnResult, t0: float, poll_times: dict):
        """첫 동작 · 첫 글자 · 라운드마다 모델을 기다린 시간(SSE 받은 시각, 없으면 폴링 시각) / first action, first token, waits"""
        recv = dict(poll_times)
        if self.stream:
            recv.update({k: v for k, v in self.stream.recv.items() if k in recv})
        firsts = [recv[int(e["seq"])] for e in tr.events
                  if e.get("kind") in ("tool_call", "assistant") and _top(e) and int(e["seq"]) in recv
                  and int(e["seq"]) > tr.user_seq]
        if firsts:
            tr.first_action_sec = round(min(firsts) - t0, 1)
        if self.stream:
            ds = [t for t in self.stream.delta_times if t >= t0]
            if ds:
                tr.first_token_sec = round(min(ds) - t0, 1)
        # 라운드 = 맨 위 루프의 rid(있으면), 앞 라운드의 마지막 도구 결과(또는 보낸 때)부터 이 라운드의 첫 이벤트까지
        # A round = a top-level rid (when present); wait = from the previous round's last tool result (or the post) to this round's first event
        mark = t0
        seen_rids: list[str] = []
        for e in tr.events:
            seq = int(e.get("seq") or 0)
            p = e.get("payload") or {}
            if not _top(e) or seq not in recv:
                continue
            if e.get("kind") in ("tool_call", "assistant"):
                rid = str(p.get("rid") or "")
                if rid and rid not in seen_rids:
                    seen_rids.append(rid)
                    tr.round_waits.append(round(recv[seq] - mark, 1))
            elif e.get("kind") == "tool_result":
                mark = recv[seq]


def b64_image(path: Path) -> dict:
    """붙일 그림 하나 → {name, mime, b64} / one image to attach"""
    data = Path(path).read_bytes()
    ext = Path(path).suffix.lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(ext,
                                                                                                                         "image/png")
    return {"name": Path(path).name, "mime": mime, "b64": base64.b64encode(data).decode("ascii")}
