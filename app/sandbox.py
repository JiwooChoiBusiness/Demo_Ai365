"""격리 실행(2026-12-26, agents_contract5 I 2단계): 에이전트 대화의 코드 실행을 대화마다 docker 방 하나에서 돌린다.

- 설정(app.settings, 부를 때 읽는다): SANDBOX_ENGINE(docker | none) · SANDBOX_IMAGE(기본 ai365-sandbox:1) · SANDBOX_DOCKER(docker 를 부르는
  명령, 공백으로 나눈 목록: 예 'wsl.exe -e docker') · SANDBOX_PATH_STYLE(native | wsl, 비우면 SANDBOX_DOCKER 의 첫 낱말이 wsl · wsl.exe 일 때
  wsl) · SANDBOX_MEMORY(1g) · SANDBOX_CPUS(1) · SANDBOX_MAX_ROOMS(4: 동시에 떠 있는 방의 수).
- status() = {available, engine, version, image, reason}: docker 서버 버전과 이미지를 실제 명령으로 확인한다(60초 캐시, 낡으면 지난 값을 주고
  뒤에서 다시 본다, blocking=False 면 첫 확인도 기다리지 않는다). engine 표기는 'docker' 또는 'docker (wsl)'.
- 방: 대화(세션 id, 서버가 만든 'ag_' + 10 hex 만)마다 docker run -d --name ai365-sbx-<sid> --network none --memory --cpus --pids-limit 256
  --cap-drop ALL --security-opt no-new-privileges --user 1000:1000 -v <작업 폴더>:/work -v <묶음>:/agent:ro <이미지> sleep infinity(계약 I) +
  보강 --read-only · --tmpfs /tmp · --ulimit fsize(파일 하나 200MB). 작업 폴더 = <데이터 폴더>/sandbox/<sid>/work(처음 쓸 때 만들고, 리눅스는
  컨테이너 사용자 1000 이 쓸 수 있게: root 면 chown, 아니면 0777). 묶음은 다른 사용자도 읽게(0755 · 0644) 해서 읽기 전용으로 붙인다. 20분
  쉬면 방을 치우고(작업 폴더는 남김), 세션 삭제 때 방과 작업 폴더를, 서버 종료 때 방을 지운다. 방 상한이면 가장 오래 쉰 방을 치우고, 쉬는
  방이 없으면 ROOMS_BUSY 를 도구 결과로 준다. 처음 방을 만들 때 세션이 지워진 방(지난 프로세스가 남긴 것)을 라벨로 찾아 지운다.
- exec: docker exec -i(코드는 표준 입력으로, 셸 문자열 조립 없음), 안쪽은 coreutils timeout -s KILL, 기본 60초 · 최대 300초, 출력 2만 자
  (앞뒤를 남기고 가운데 생략). 작업 폴더가 200MB 를 넘으면 시작하지 않고, 도는 중에 넘으면 끝낸다. 중단(STOP)은 도는 exec 를 끊고 방을 치운다.
- /work 파일은 서버가 경로로 직접 열지 않는다(적대 검토 2번: 방이 만든 링크 · FIFO · 바꿔치기로 서버 파일을 읽거나 쓰지 못하게). 넣기 ·
  꺼내기 · 목록은 방 안 명령(sh -c 'cat > "$1"' · head -c · find)으로 하고, 서버는 크기만 lstat 로 센다. work_get 은 승인 때 본 내용과
  실행 때 내용이 다르면 보내지 않는다(3번).
- 도구(agents_chat 이 tools.code 이고 available 일 때만 선언): run_code · work_list · work_remove · work_put(사용자 폴더 → /work) · work_get(/work
  → 사용자 폴더, 있던 파일이면 overwrite 승인). 오류 문구에는 서버 경로를 싣지 않는다(7번, 자세한 것은 로그).
- 수정 라운드(2026-12-26): 방 라벨에 인스턴스 표식 ai365.instance(데이터 폴더 경로의 해시)를 붙여 내 방만 정리하고, 기동 때(boot, 프로세스에
  한 번) 내 표식의 남은 방과 지워진 대화의 작업 폴더를 치운다(방이 없으면 리눅스에서 한 번짜리 방으로 /work 를 비운다). SANDBOX_DOCKER 는
  셸식으로 나눈다(공백 든 경로는 따옴표). work_remove 는 200MB 를 넘어도 쓸 수 있다. work_put · work_get 은 글이 아닌 파일을 read_b64 ·
  write_b64 로 바이트 그대로(5MB). work_get 은 승인 없이 create_only, 승인한 덮어쓰기는 /work 내용과 대상 지문이 같을 때만. 사용자 폴더 요청은
  러너의 실행기로 낸다(중단이 먹는다).
- 이음새: _RUN(subprocess.run) · _POPEN(subprocess.Popen) · _WHICH(shutil.which) 를 테스트가 바꿔 끼운다.
"""
# Isolated execution (2026-12-26, agents_contract5 I, phase 2): code execution of agent chats runs in one docker room per chat.
# - Settings (app.settings, read at call time): SANDBOX_ENGINE, SANDBOX_IMAGE, SANDBOX_DOCKER (the docker command split on spaces,
#   e.g. 'wsl.exe -e docker'), SANDBOX_PATH_STYLE (native | wsl; empty means wsl when the first word is wsl or wsl.exe),
#   SANDBOX_MEMORY (1g), SANDBOX_CPUS (1) and SANDBOX_MAX_ROOMS (4).
# - status() checks the docker server and the image with real commands (cached 60 s; a stale cache answers at once and refreshes
#   in the background; blocking=False never waits for the first check either). engine reads 'docker' or 'docker (wsl)'.
# - Rooms: one per chat (server-made session ids only) with the contract's docker run options plus --read-only, a /tmp tmpfs and
#   a 200 MB file-size ulimit. Work folders live at <data folder>/sandbox/<sid>/work (opened to user 1000 on Linux); bundles are
#   made world-readable and mounted read only. Idle rooms go after 20 minutes (work folders stay), deleted sessions lose room and
#   work folder, shutdown removes rooms. At the room cap the longest-idle room goes, or ROOMS_BUSY comes back as the tool result.
#   The first room of a process sweeps labelled rooms whose session no longer exists (left by an earlier process).
# - exec: docker exec -i with code on stdin, coreutils timeout -s KILL inside, 60 s default and 300 s max, 20,000 output chars.
#   A work folder over 200 MB refuses to start and is killed when crossed while running; a stop (STOP) kills the exec and the room.
# - /work files are never opened by path on the server (adversarial review 2: links, FIFOs or swaps made in the room cannot read or
#   write server files). Putting, getting and listing go through commands inside the room; the server only lstat-counts sizes.
#   work_get refuses to send when the content changed after the approval preview (review 3).
# - Tools (declared by agents_chat only with tools.code and availability): run_code, work_list, work_remove, work_put and work_get.
#   Error texts carry no server paths (review 7; details go to the log).
# - Fix round (2026-12-26): rooms carry the instance marker ai365.instance (a hash of the data folder path) so only my rooms are
#   swept; at boot (once per process) leftover rooms of my marker and work folders of deleted chats go (without a room, Linux
#   empties /work through a one-off room). SANDBOX_DOCKER is split like a shell (quote paths with spaces). work_remove works past
#   200 MB. work_put and work_get move non-text files byte for byte through read_b64 and write_b64 (5 MB). work_get is create_only
#   without approval, and an approved overwrite needs the same /work content and target fingerprint. User-folder requests use the
#   runner's executor (stops cancel them).
# - Seams: tests swap _RUN (subprocess.run), _POPEN (subprocess.Popen) and _WHICH (shutil.which).

from __future__ import annotations

import atexit
import hashlib
import logging
import os
import re
import shlex
import shutil
import stat
import subprocess
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from app import agentic_browser, agentic_exec, agents_store
from app import settings as app_settings
from app.agentic_exec import ExecError, RefusedError

logger = logging.getLogger("ai365.sandbox")

# ── 상수 / constants ──
STATUS_TTL_SEC = 60
PROBE_TIMEOUT_SEC = 20           # docker version · image inspect(WSL 첫 기동은 몇 초 걸린다) / WSL may need a few seconds
START_TIMEOUT_SEC = 90           # docker run -d
RM_TIMEOUT_SEC = 30
FILE_OP_SEC = 30                 # 방 안 넣기 · 꺼내기 · 목록 / put, get and list inside the room
EXEC_DEFAULT_SEC = 60
EXEC_MAX_SEC = 300
EXEC_GRACE_SEC = 15              # 바깥 시간 제한 = 안쪽 + 여유 / the outer limit = the inner one + grace
WATCH_SEC = 1.0                  # 도는 동안 크기 · 시간을 보는 간격 / how often a running exec is checked
OUTPUT_MAX_CHARS = 20000
WORK_MAX_BYTES = 200 * 1024 * 1024
IDLE_SEC = 20 * 60
REAP_EVERY_SEC = 60
CODE_MAX_CHARS = 100_000
FILE_MAX_BYTES = agentic_exec.MAX_FILE_BYTES
LIST_MAX = 500
PROBED_MAX = 1000
PIDS_LIMIT = "256"
TMPFS = "/tmp:rw,size=256m,mode=1777"
FSIZE = f"fsize={WORK_MAX_BYTES}:{WORK_MAX_BYTES}"
CONTAINER_USER = "1000:1000"
CONTAINER_UID = 1000
NAME_PREFIX = "ai365-sbx-"
LABEL = "ai365.sandbox=1"
INSTANCE_KEY = "ai365.instance"   # 방 라벨의 인스턴스 표식(R13: 같은 docker 를 쓰는 다른 서버의 방은 건드리지 않는다) / the instance marker
DEFAULT_IMAGE = "ai365-sandbox:1"
DEFAULT_MEMORY = "1g"
DEFAULT_CPUS = "1"
DEFAULT_MAX_ROOMS = 4
LANGS = ("python", "shell")
SID_RE = re.compile(r"^ag_[0-9a-f]{10}$")
_NAME_RE = re.compile(r"^" + re.escape(NAME_PREFIX) + r"(ag_[0-9a-f]{10})$")
_IMAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,199}$")    # '-' 로 시작하는 값은 옵션이 된다 / '-' would be an option
_MEMORY_RE = re.compile(r"^[1-9][0-9]{0,5}(?:\.[0-9]{1,2})?[bkmgBKMG]?$")
_CPUS_RE = re.compile(r"^(?:0\.[0-9]{1,2}|[1-9][0-9]{0,2}(?:\.[0-9]{1,2})?)$")
_WIN_PATH = re.compile(r"^([A-Za-z]):[\\/](.*)$")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# 방 안 스크립트(고정 글, 값은 위치 인자 "$1" · "$2" 로만) / in-room scripts (fixed text; values only as positional "$1", "$2")
PUT_SCRIPT = 'mkdir -p -- "$(dirname -- "$1")" && cat > "$1"'
LIST_SCRIPT = 'find "$1" -type f -printf "%s\\t%P\\n" 2>/dev/null | head -n "$2"'
# /work 지우기(R6): 경로가 /work 자체면 안의 것만, 아니면 그 파일 · 폴더(링크는 따라가지 않는다: rm 은 링크 자체를 지운다)
# Removing from /work (R6): /work itself empties its contents, anything else removes that file or folder (rm removes a link itself)
REMOVE_SCRIPT = 'if [ "$1" = /work ]; then find /work -mindepth 1 -delete; else [ -e "$1" ] || [ -L "$1" ] || exit 3; rm -rf -- "$1"; fi'
# 문구 / wording
ROOMS_BUSY = "지금 실행 방이 모두 사용 중입니다. 잠시 뒤 다시 시도하세요"
OFF_REASON = "격리 실행을 껐습니다(SANDBOX_ENGINE=none)"
CHECKING = "격리 실행을 확인하는 중입니다"
NO_DOCKER = "docker 명령을 찾을 수 없습니다"
DOCKER_DOWN = "docker 서버가 응답하지 않습니다"
NO_IMAGE = "이미지 {image} 이 없습니다(docker build -t {image} sandbox/)"
BAD_SETTING = "격리 실행 설정이 올바르지 않습니다: {what}"
WORK_FULL = "작업 폴더가 200MB 를 넘었습니다. work_remove 로 필요 없는 파일을 지운 뒤 다시 시도하세요"
NOT_TEXT_PUT = "문서 · 이진 파일은 작업 폴더로 넣을 수 없습니다(글 파일만)"
NOT_TEXT_GET = "이진 파일은 사용자 폴더로 보낼 수 없습니다(글 파일만)"
B64_MAX_BYTES = 5 * 1024 * 1024    # 글이 아닌 파일 하나(read_b64 · write_b64, X4) / one non-text file (X4)
TOO_BIG_B64 = "글이 아닌 파일은 5MB 까지 옮길 수 있습니다"
# 글이 아닌 파일로 보는 확장자(read 대신 read_b64 로 바로) / extensions treated as non-text (read_b64 straight away)
BINARY_EXTS = frozenset({"pdf", "docx", "pptx", "xlsx", "xls", "doc", "ppt", "hwp", "hwpx", "png", "jpg", "jpeg", "gif", "webp", "bmp",
                         "ico", "zip", "gz", "tgz", "7z", "parquet", "feather", "pkl", "npy", "npz", "sqlite", "db", "mp3", "mp4",
                         "wav"})
NO_FOLDER = "사용자가 아직 폴더를 열지 않았습니다"
WORK_OUTSIDE = "작업 폴더(/work) 밖 경로는 쓸 수 없습니다"
START_FAILED = "실행 방을 만들지 못했습니다"
FILE_OP_FAILED = "작업 폴더 파일을 다루지 못했습니다"
CHANGED = "미리보기 뒤에 /work 파일이 바뀌어 보내지 않았습니다. 다시 시도하세요"

# ── 이음새 / seams ──
_RUN = subprocess.run
_POPEN = subprocess.Popen
_WHICH = shutil.which


class RoomsBusy(ExecError):
    """방이 상한이고 쉬는 방이 없다(도구 결과로 돌려준다, 턴은 이어진다) / every room is busy (a tool result; the turn goes on)"""


# ────────────────────────────────────────────────────────
# 설정 / settings
# ────────────────────────────────────────────────────────

def engine() -> str:
    return str(getattr(app_settings, "SANDBOX_ENGINE", "docker") or "docker").strip().lower()


def docker_cmd() -> list[str]:
    """docker 를 부르는 명령(셸식으로 나눈 목록: 공백 든 경로는 큰따옴표 · 작은따옴표로 묶는다, 역슬래시는 그대로라 Windows 경로가 된다,
    수정 라운드 R13). 셸로 풀지 않는다. 따옴표 짝이 안 맞으면 공백으로만 나눈다
    The docker command as a list, split like a shell (quote paths with spaces; backslashes stay, so Windows paths work; fix round
    R13), never run through a shell. Unbalanced quotes fall back to splitting on spaces"""
    raw = str(getattr(app_settings, "SANDBOX_DOCKER", "docker") or "docker").strip()
    try:
        words = shlex.split(raw, posix=False)
        words = [w[1:-1] if len(w) >= 2 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]
    except ValueError:
        logger.warning("SANDBOX_DOCKER 따옴표 짝이 맞지 않아 공백으로 나눔")
        words = raw.split()
    words = [w for w in words if w]
    return words or ["docker"]


def path_style() -> str:
    """native | wsl. 비었거나 모르는 값이면 SANDBOX_DOCKER 의 첫 낱말이 wsl · wsl.exe 일 때 wsl / native or wsl"""
    raw = str(getattr(app_settings, "SANDBOX_PATH_STYLE", "") or "").strip().lower()
    if raw in ("native", "wsl"):
        return raw
    first = os.path.basename(docker_cmd()[0].replace("\\", "/")).lower()
    return "wsl" if first in ("wsl", "wsl.exe") else "native"


def image() -> str:
    v = str(getattr(app_settings, "SANDBOX_IMAGE", DEFAULT_IMAGE) or DEFAULT_IMAGE).strip()
    if not _IMAGE_RE.match(v):
        raise ValueError(BAD_SETTING.format(what="SANDBOX_IMAGE"))
    return v


def memory() -> str:
    v = str(getattr(app_settings, "SANDBOX_MEMORY", DEFAULT_MEMORY) or DEFAULT_MEMORY).strip()
    return v if _MEMORY_RE.match(v) else DEFAULT_MEMORY


def cpus() -> str:
    v = str(getattr(app_settings, "SANDBOX_CPUS", DEFAULT_CPUS) or DEFAULT_CPUS).strip()
    return v if _CPUS_RE.match(v) else DEFAULT_CPUS


def max_rooms() -> int:
    try:
        n = int(getattr(app_settings, "SANDBOX_MAX_ROOMS", DEFAULT_MAX_ROOMS))
    except (TypeError, ValueError):
        n = DEFAULT_MAX_ROOMS
    return max(1, min(64, n))


def engine_label() -> str:
    return "docker (wsl)" if path_style() == "wsl" else "docker"


def to_host(path, style: str | None = None) -> str:
    """-v 로 넘길 호스트 경로. wsl 이면 'X:\\a\\b' → '/mnt/x/a/b'(드라이브 소문자, 역슬래시 → 슬래시, 그 밖의 모양은 ValueError),
    native 면 그대로(':' 가 경로 가운데에 있으면 -v 가 잘못 나누므로 ValueError, Windows 드라이브의 ':' 는 된다). 한글 · 공백 · 괄호는 그대로다
    (인자 목록이라 따옴표가 필요 없다). 제어 문자는 ValueError.
    The host path for -v: wsl turns 'X:\\a\\b' into '/mnt/x/a/b' (lower-case drive, slashes; other shapes are a ValueError),
    native keeps it (a ':' inside the path would split -v wrongly, so ValueError, except a Windows drive). Korean, spaces and
    parentheses stay (an argument list needs no quoting); control characters are a ValueError."""
    s = str(path)
    if not s or re.search(r"[\x00-\x1f]", s):
        raise ValueError("호스트 경로가 올바르지 않습니다")
    st = style or path_style()
    if st == "wsl":
        m = _WIN_PATH.match(s)
        if not m:
            raise ValueError("WSL 경로로 바꿀 수 없는 경로입니다")
        rest = m.group(2).replace("\\", "/").strip("/")
        if ":" in rest:
            raise ValueError("경로 가운데에 ':' 가 있습니다")
        return f"/mnt/{m.group(1).lower()}" + (f"/{rest}" if rest else "")
    body = s[2:] if _WIN_PATH.match(s) else s
    if ":" in body:
        raise ValueError("경로 가운데에 ':' 가 있습니다")
    return s


# ────────────────────────────────────────────────────────
# 상태 / status
# ────────────────────────────────────────────────────────

_STATUS: dict = {"at": 0.0, "key": None, "value": None, "refreshing": False}
_STATUS_LOCK = threading.Lock()


def _call(args: list[str], timeout: float, input_bytes: bytes | None = None):
    """docker 명령 1회(인자 목록, 셸 없음, 비밀 변수 뺀 환경) → CompletedProcess / one docker command"""
    return _RUN(args, input=input_bytes, capture_output=True, timeout=timeout, creationflags=_NO_WINDOW,
                env=agentic_exec._child_env())   # noqa: SLF001


def _first_line(b) -> str:
    s = (b or b"").decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else str(b or "")
    return next((ln.strip() for ln in s.splitlines() if ln.strip()), "")[:200]


def status(force: bool = False, blocking: bool = True) -> dict:
    """{available, engine, version, image, reason}(60초 캐시, 설정이 바뀌면 다시 본다). 캐시가 낡았으면 지난 값을 바로 주고 뒤에서 다시
    확인한다. 처음 한 번은 blocking 이면 기다리고, 아니면 '확인 중'(available false)을 바로 주며 뒤에서 확인한다. force 는 늘 기다린다.
    The isolated-runner state, cached 60 s (re-checked when the settings change). A stale cache answers at once and refreshes in
    the background; the very first check waits when blocking, else answers 'checking' (not available) and checks in the
    background. force always waits."""
    try:
        img = image()
    except ValueError as e:
        return {"available": False, "engine": engine_label(), "version": "", "image": False, "reason": str(e)}
    key = (engine(), tuple(docker_cmd()), img, path_style())
    now = time.monotonic()
    with _STATUS_LOCK:
        hit = _STATUS["value"]
        same = hit is not None and _STATUS["key"] == key
        if not force and same and now - _STATUS["at"] < STATUS_TTL_SEC:
            return dict(hit)
        if not force and (same or not blocking):
            if not _STATUS.get("refreshing"):
                _STATUS["refreshing"] = True
                threading.Thread(target=_refresh, args=(key, img), name="ai365-sandbox-status", daemon=True).start()
            if same:
                return dict(hit)
            return {"available": False, "engine": engine_label() if key[0] != "none" else "none", "version": "",
                    "image": False, "reason": CHECKING}
    return _refresh(key, img)


def _refresh(key: tuple, img: str) -> dict:
    try:
        value = _probe(key[0], list(key[1]), img)
    finally:
        with _STATUS_LOCK:
            _STATUS["refreshing"] = False
    with _STATUS_LOCK:
        _STATUS.update(at=time.monotonic(), key=key, value=dict(value))
    return value


def _probe(eng: str, cmd: list[str], img: str) -> dict:
    out = {"available": False, "engine": engine_label() if eng != "none" else "none", "version": "", "image": False,
           "reason": ""}
    if eng == "none":
        out["reason"] = OFF_REASON
        return out
    if eng != "docker":
        out["reason"] = BAD_SETTING.format(what=f"SANDBOX_ENGINE={eng[:20]}")
        return out
    if not _WHICH(cmd[0]):
        out["reason"] = NO_DOCKER
        return out
    try:
        r = _call([*cmd, "version", "--format", "{{.Server.Version}}"], PROBE_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired) as e:
        out["reason"] = f"{DOCKER_DOWN}: {type(e).__name__}"
        return out
    version = _first_line(r.stdout)
    if r.returncode != 0 or not version:
        out["reason"] = DOCKER_DOWN
        logger.warning("docker version 실패 rc=%s %s", r.returncode, _first_line(r.stderr))
        return out
    out["version"] = version
    try:
        ri = _call([*cmd, "image", "inspect", "--format", "{{.Id}}", img], PROBE_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired) as e:
        out["reason"] = f"{DOCKER_DOWN}: {type(e).__name__}"
        return out
    out["image"] = ri.returncode == 0
    if not out["image"]:
        out["reason"] = NO_IMAGE.format(image=img)
        return out
    out["available"] = True
    return out


def available(blocking: bool = True) -> bool:
    return bool(status(blocking=blocking).get("available"))


# ────────────────────────────────────────────────────────
# 폴더 / folders
# ────────────────────────────────────────────────────────

def _sid(sid) -> str:
    s = str(sid or "")
    if not SID_RE.match(s):
        raise ValueError("세션 id 가 올바르지 않습니다")
    return s


def room_name(sid) -> str:
    """방 이름 = 'ai365-sbx-' + 서버가 만든 세션 id(사용자 글이 섞이지 않는다) / the room name, server-made ids only"""
    return NAME_PREFIX + _sid(sid)


def sandbox_root() -> Path:
    return agents_store.data_dir() / "sandbox"


def instance_id() -> str:
    """이 서버의 표식 = 데이터 폴더 경로의 sha1 앞 12자리(같은 데이터 폴더 = 같은 서버, R13). 방 라벨 ai365.instance 로 붙여 같은 docker 를
    쓰는 다른 서버의 방을 정리하지 않게 한다 / this server's marker = the first 12 hex of sha1(data folder path) (the same data folder
    is the same server, R13); carried as the ai365.instance room label so other servers on the same docker are never swept"""
    p = os.path.normcase(os.path.realpath(str(agents_store.data_dir())))
    return hashlib.sha1(p.encode("utf-8", "surrogatepass")).hexdigest()[:12]


def instance_label() -> str:
    return f"{INSTANCE_KEY}={instance_id()}"


def work_dir(sid) -> Path:
    return sandbox_root() / _sid(sid) / "work"


def _is_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _grant_writable(p: Path) -> None:
    """리눅스: 작업 폴더 뿌리(서버가 방보다 먼저 만든다)를 컨테이너 사용자 1000 이 쓸 수 있게(root 면 chown, 아니면 0777). 방이 만든 것은
    건드리지 않는다(링크를 따라가 서버 파일을 바꾸지 않게). Windows 는 할 일이 없다
    Linux: open the work-folder root (made by the server before any room) to user 1000 (chown as root, else 0777). Nothing the room
    made is touched (no link is ever followed onto server files). Nothing to do on Windows"""
    if os.name != "posix":
        return
    try:
        if _is_root():
            os.chown(p, CONTAINER_UID, CONTAINER_UID, follow_symlinks=False)
        else:
            os.chmod(p, 0o777)
    except OSError:
        logger.warning("작업 폴더 권한을 바꾸지 못함 session=%s", p.parent.name, exc_info=True)


def _grant_readable(root: str | None) -> None:
    """리눅스: 묶음(서버가 만들고 방에는 읽기 전용)을 다른 사용자도 읽게(폴더 0755 · 파일 0644, 이미 되면 그대로) / Linux: bundles
    (server-made, read only in rooms) become world-readable"""
    if os.name != "posix" or not root:
        return
    for cur, dirs, files in os.walk(root):
        for d in [cur, *(os.path.join(cur, x) for x in dirs)]:
            try:
                mode = os.lstat(d).st_mode
                if stat.S_ISDIR(mode) and (mode & 0o005) != 0o005:
                    os.chmod(d, (mode & 0o7777) | 0o755)
            except OSError:
                continue
        for f in files:
            full = os.path.join(cur, f)
            try:
                mode = os.lstat(full).st_mode
                if stat.S_ISREG(mode) and not mode & 0o004:
                    os.chmod(full, (mode & 0o7777) | 0o644)
            except OSError:
                continue


def ensure_work(sid) -> Path:
    p = work_dir(sid)
    fresh = not p.exists()
    p.mkdir(parents=True, exist_ok=True)
    if fresh:
        _grant_writable(p)
    return p


def work_size(p: Path) -> int:
    """작업 폴더 크기(lstat 로만 센다: 링크 · FIFO 를 열거나 따라가지 않는다) / the work folder size, by lstat only"""
    total = 0
    for cur, _dirs, files in os.walk(p, followlinks=False):
        for f in files:
            try:
                total += os.lstat(os.path.join(cur, f)).st_size
            except OSError:
                continue
    return total


def work_rel(raw) -> str:
    """/work 기준 경로 다듬기: '/work/' 앞머리 · './' 제거, 절대 경로 · 드라이브 · '..' 는 거절 / tidy a /work path"""
    s = "" if raw is None else str(raw)
    if "\x00" in s or re.search(r"[\x00-\x1f]", s):
        raise ExecError("경로가 올바르지 않습니다")
    s = s.strip().replace("\\", "/")
    if s == "/work" or s.startswith("/work/"):
        s = s[len("/work"):].lstrip("/")
    while s.startswith("./"):
        s = s[2:]
    if s.startswith("/") or re.match(r"^[A-Za-z]:", s):
        raise ExecError(WORK_OUTSIDE)
    parts = [p for p in s.split("/") if p not in ("", ".")]
    if ".." in parts:
        raise ExecError(WORK_OUTSIDE)
    return "/".join(parts)


# ────────────────────────────────────────────────────────
# 방 / rooms
# ────────────────────────────────────────────────────────

@dataclass
class _Room:
    sid: str
    name: str
    last: float
    busy: int = 0
    ready: bool = False


ROOMS: dict[str, _Room] = {}
_RUNNING: dict[str, list] = {}    # 세션 → 도는 docker exec 들(중단용) / session → running docker execs (for stops)
_PROBED: "OrderedDict[tuple, str]" = OrderedDict()   # (sid, /work 경로, 받을 경로) → 미리보기 때의 sha256
_LOCK = threading.Lock()
_REAPER: threading.Thread | None = None
_clock = time.monotonic


def run_args(sid, work: Path, bundle: str | None) -> list[str]:
    """docker run 인자 목록: 계약 I 의 옵션 전부 + 보강(--read-only · /tmp tmpfs · 파일 크기 상한) / every contract option plus
    hardening"""
    args = [*docker_cmd(), "run", "-d", "--name", room_name(sid), "--label", LABEL, "--label", instance_label(), "--network", "none",
            "--memory", memory(), "--cpus", cpus(), "--pids-limit", PIDS_LIMIT, "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", CONTAINER_USER,
            "--read-only", "--tmpfs", TMPFS, "--ulimit", FSIZE,
            "-v", f"{to_host(work)}:/work"]
    if bundle:
        args += ["-v", f"{to_host(bundle)}:/agent:ro"]
    args += ["--workdir", "/work", image(), "sleep", "infinity"]
    return args


def exec_args(sid, argv: list[str]) -> list[str]:
    """docker exec 인자 목록(-i: 코드 · 파일 내용은 표준 입력으로) / the docker exec argument list (-i: content via stdin)"""
    return [*docker_cmd(), "exec", "-i", "--workdir", "/work", room_name(sid), *argv]


def _rm(name: str) -> None:
    try:
        _call([*docker_cmd(), "rm", "-f", name], RM_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired):
        logger.warning("실행 방을 지우지 못함 room=%s", name, exc_info=True)


def _ensure_reaper() -> None:
    global _REAPER
    with _LOCK:
        if _REAPER is not None and _REAPER.is_alive():
            return
        _REAPER = threading.Thread(target=_reap_loop, name="ai365-sandbox-reaper", daemon=True)
        _REAPER.start()


def _reap_loop() -> None:
    try:
        sweep_orphans()
    except Exception:  # noqa: BLE001
        logger.warning("남은 실행 방 정리 실패", exc_info=True)
    while True:
        time.sleep(REAP_EVERY_SEC)
        try:
            reap()
            sweep_work_dirs()   # 지워진 대화의 작업 폴더(R13) / work folders of deleted chats (R13)
        except Exception:  # noqa: BLE001 (정리 실패가 스레드를 죽이지 않는다 / never kills the thread)
            logger.warning("실행 방 정리 실패", exc_info=True)


def sweep_orphans(boot: bool = False) -> list[str]:
    """내 표식(ai365.instance)의 방만 본다(R13). boot 면 이 프로세스가 모르는 방은 모두(지난 프로세스가 남긴 것: 서버 하나가 데이터 폴더
    하나를 쓴다는 Agentic 의 전제), 아니면 세션이 지워진 방만 지운다 → 지운 이름. 다른 서버(표식이 다른)의 방은 건드리지 않는다
    Only rooms with my marker (ai365.instance) are looked at (R13). At boot every room this process does not know goes (left by an
    earlier process: one server per data folder, Agentic's premise); otherwise only rooms whose session is gone → the removed
    names. Rooms of other servers (another marker) are never touched"""
    try:
        r = _call([*docker_cmd(), "ps", "-a", "--filter", f"label={LABEL}", "--filter", f"label={instance_label()}",
                   "--format", "{{.Names}}"], PROBE_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    if r.returncode != 0:
        return []
    from app import agentic_store   # 지연 임포트 / lazy import
    gone = []
    for line in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        m = _NAME_RE.match(line.strip())
        if not m:
            continue
        with _LOCK:
            if m.group(1) in ROOMS:
                continue
        if boot or agentic_store.get_session(m.group(1)) is None:
            _rm(line.strip())
            gone.append(line.strip())
    return gone


def sweep_work_dirs() -> list[str]:
    """세션이 지워진 대화의 작업 폴더를 치운다(방이 없어도, R13) → 치운 세션 id / remove work folders of deleted chats (no room needed)"""
    root = sandbox_root()
    if not root.is_dir():
        return []
    from app import agentic_store   # 지연 임포트 / lazy import
    gone = []
    for d in root.iterdir():
        if not d.is_dir() or not SID_RE.match(d.name):
            continue
        with _LOCK:
            if d.name in ROOMS:
                continue
        if agentic_store.get_session(d.name) is None:
            remove(d.name)
            gone.append(d.name)
    return gone


_BOOTED = False


def boot() -> None:
    """기동 정리(R13, agentic_store.init_agentic 이 부른다, 프로세스에 한 번): docker 를 쓰는 설정이고 명령이 있으면 뒤에서 내 표식의 남은 방과
    지워진 대화의 작업 폴더를 치운다(기동을 막지 않는다) / boot cleanup (R13, called by agentic_store.init_agentic once per process):
    with docker configured and present, leftover rooms of my marker and work folders of deleted chats go, in the background"""
    global _BOOTED
    with _LOCK:
        if _BOOTED:
            return
        _BOOTED = True
    try:
        if engine() != "docker" or not _WHICH(docker_cmd()[0]):
            return
    except Exception:  # noqa: BLE001
        return

    def run() -> None:
        try:
            sweep_orphans(boot=True)
            sweep_work_dirs()
        except Exception:  # noqa: BLE001
            logger.warning("격리 실행 기동 정리 실패", exc_info=True)
    threading.Thread(target=run, name="ai365-sandbox-boot", daemon=True).start()


def reap(now: float | None = None) -> list[str]:
    """20분 넘게 쉰 방을 치운다(작업 폴더는 남김) → 치운 방 이름 / remove rooms idle for 20 minutes (work folders stay)"""
    t = _clock() if now is None else now
    with _LOCK:
        old = [r for r in ROOMS.values() if r.busy == 0 and t - r.last > IDLE_SEC]
        for r in old:
            ROOMS.pop(r.sid, None)
    for r in old:
        _rm(r.name)
    return [r.name for r in old]


def acquire(sid, bundle: str | None) -> _Room:
    """방 하나를 잡는다(없으면 만든다, busy += 1). 상한이면 가장 오래 쉰 방을 치우고, 쉬는 방이 없으면 RoomsBusy
    Take a room (made when missing, busy += 1); at the cap the longest-idle room goes, with none idle RoomsBusy"""
    sid = _sid(sid)
    victim = None
    with _LOCK:
        room = ROOMS.get(sid)
        if room is not None:
            room.busy += 1
            room.last = _clock()
            fresh = False
        else:
            if len(ROOMS) >= max_rooms():
                idle = [r for r in ROOMS.values() if r.busy == 0]
                if not idle:
                    raise RoomsBusy(ROOMS_BUSY)
                victim = min(idle, key=lambda r: r.last)
                ROOMS.pop(victim.sid, None)
            room = ROOMS[sid] = _Room(sid=sid, name=room_name(sid), last=_clock(), busy=1)
            fresh = True
    if victim is not None:
        _rm(victim.name)
    if fresh:
        try:
            _start(room, bundle)
        except BaseException:
            with _LOCK:
                if ROOMS.get(sid) is room:
                    ROOMS.pop(sid, None)
            raise
        _ensure_reaper()
    return room


def _start(room: _Room, bundle: str | None) -> None:
    try:
        work = ensure_work(room.sid)
        _grant_readable(bundle)
        args = run_args(room.sid, work, bundle)
    except (OSError, ValueError) as e:   # 경로 · 설정 문제(자세한 것은 로그, 문구에 경로를 싣지 않는다) / details logged only
        logger.warning("실행 방 준비 실패 session=%s: %s", room.sid, e)
        raise ExecError(START_FAILED) from e
    _rm(room.name)   # 지난 프로세스가 남긴 같은 이름의 방 / a same-named room left by an earlier process
    try:
        r = _call(args, START_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired) as e:
        logger.warning("docker run 실패 session=%s: %s", room.sid, type(e).__name__)
        raise ExecError(START_FAILED) from e
    if r.returncode != 0:
        logger.warning("docker run 실패 session=%s rc=%s %s", room.sid, r.returncode, _first_line(r.stderr))
        raise ExecError(START_FAILED)
    room.ready = True


def release(room: _Room) -> None:
    with _LOCK:
        room.busy = max(0, room.busy - 1)
        room.last = _clock()


def drop_room(sid) -> None:
    """방만 치운다(작업 폴더는 남김: 시간 초과 · 중단 뒤 안쪽 프로세스를 모두 끝내려고) / remove the room only (work folder stays)"""
    with _LOCK:
        room = ROOMS.pop(_sid(sid), None)
    _rm(room.name if room else room_name(sid))


def cancel(sid) -> bool:
    """중단(STOP): 이 세션에서 도는 docker exec 를 끊고 방을 치운다 → 끊은 게 있었나 / stop: kill running execs and the room"""
    try:
        sid = _sid(sid)
    except ValueError:
        return False
    with _LOCK:
        procs = list(_RUNNING.get(sid) or [])
    if not procs:
        return False
    for p in procs:
        try:
            p.kill()
        except OSError:
            pass
    drop_room(sid)
    return True


def _purge_work(sid: str) -> None:
    """방 안에서 /work 를 비운다(리눅스에서 방의 사용자 1000 이 만든 파일은 서버가 못 지울 수 있다) / empty /work from inside the
    room (on Linux the server may not delete files user 1000 made)"""
    try:
        _call(exec_args(sid, ["find", "/work", "-mindepth", "1", "-delete"]), FILE_OP_SEC)
    except (OSError, subprocess.TimeoutExpired):
        logger.warning("작업 폴더를 방 안에서 비우지 못함 session=%s", sid, exc_info=True)


def purge_args(sid, work: Path) -> list[str]:
    """방 없이 작업 폴더를 비우는 한 번짜리 방(R13): docker run --rm, 같은 사용자 · 같은 제한, 네트워크 없음 / a one-off room that
    empties a work folder without a live room (R13): docker run --rm with the same user and limits, no network"""
    return [*docker_cmd(), "run", "--rm", "--label", LABEL, "--label", instance_label(), "--network", "none",
            "--memory", memory(), "--cpus", cpus(), "--pids-limit", PIDS_LIMIT, "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", CONTAINER_USER, "-v", f"{to_host(work)}:/work",
            image(), "find", "/work", "-mindepth", "1", "-delete"]


def _purge_detached(sid: str) -> None:
    try:
        work = work_dir(sid)
        if not work.is_dir():
            return
        _call(purge_args(sid, work), START_TIMEOUT_SEC)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        logger.warning("작업 폴더를 한 번짜리 방으로 비우지 못함 session=%s", sid, exc_info=True)


def remove(sid) -> None:
    """세션 삭제: 방과 작업 폴더를 지운다(서버가 만든 id 일 때만). 메모리에 방이 없어도 작업 폴더가 있으면(지난 프로세스가 방을 남겼을 수
    있다) docker 로 같은 이름을 지우고, 리눅스에서 서버가 root 가 아니면 한 번짜리 방으로 /work 를 비운 뒤 지운다(R13: 방이 없을 때도 사용자
    1000 이 만든 파일까지). 코드를 쓴 적 없는 대화는 docker 를 부르지 않는다.
    Session deletion: the room and the work folder go (server-made ids only). Without a room in memory, an existing work folder
    (an earlier process may have left a room) still removes the same name through docker and, on Linux without root, empties /work
    through a one-off room first (R13: user 1000's files too, with no room up); chats that never ran code never call docker."""
    try:
        sid = _sid(sid)
    except ValueError:
        return
    with _LOCK:
        room = ROOMS.pop(sid, None)
        stale = [k for k in _PROBED if k[0] == sid]
        for k in stale:
            _PROBED.pop(k, None)
    had_work = (sandbox_root() / sid).exists()
    if room is not None:
        if os.name == "posix" and not _is_root():
            _purge_work(sid)
        _rm(room.name)
    elif had_work and engine() == "docker" and _WHICH(docker_cmd()[0]):
        _rm(room_name(sid))
        if os.name == "posix" and not _is_root():
            _purge_detached(sid)
    shutil.rmtree(sandbox_root() / sid, ignore_errors=True)


def shutdown() -> None:
    """서버 종료: 떠 있는 방을 모두 지운다(작업 폴더는 남김) / server shutdown: remove every room (work folders stay)"""
    with _LOCK:
        rooms = list(ROOMS.values())
        ROOMS.clear()
    for r in rooms:
        _rm(r.name)


atexit.register(shutdown)


def run_in_room(sid, bundle: str | None, argv: list[str], timeout: float, stdin: bytes | None = None) -> dict:
    """방에서 명령 하나 → {exit_code, output, truncated, timed_out, over_size, cancelled, duration_ms}. 작업 폴더가 200MB 를 넘으면 시작하지
    않고(RefusedError), 도는 중에 넘거나 바깥 시간 제한(+여유)을 넘으면 끊고 방을 치운다(안쪽 프로세스를 모두 끝낸다).
    One command in the room → {exit_code, output, truncated, timed_out, over_size, cancelled, duration_ms}. A work folder over
    200 MB refuses to start (RefusedError); crossing it while running, or passing the outer limit (+ grace), kills the exec and
    removes the room (every process inside ends)."""
    sid = _sid(sid)
    work = ensure_work(sid)
    if work_size(work) > WORK_MAX_BYTES:
        raise RefusedError(WORK_FULL)
    room = acquire(sid, bundle)
    t0 = time.monotonic()
    out = agentic_exec._Output(OUTPUT_MAX_CHARS)   # noqa: SLF001 (Agentic 명령과 같은 앞뒤 상한 / the same head-tail cap)
    timed_out = over = False
    code = None
    p = None
    try:
        try:
            p = _POPEN(exec_args(sid, argv), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       creationflags=_NO_WINDOW, env=agentic_exec._child_env())   # noqa: SLF001
        except OSError as e:
            raise ExecError("실행하지 못했습니다") from e
        with _LOCK:
            _RUNNING.setdefault(sid, []).append(p)
        pump = threading.Thread(target=agentic_exec._pump, args=(p.stdout, out), daemon=True)   # noqa: SLF001
        pump.start()
        try:
            if stdin:
                p.stdin.write(stdin)
            p.stdin.close()
        except (OSError, ValueError):
            pass
        limit = timeout + EXEC_GRACE_SEC
        while True:
            try:
                code = p.wait(WATCH_SEC)
                break
            except subprocess.TimeoutExpired:
                pass
            if time.monotonic() - t0 > limit:
                timed_out = True
            elif work_size(work) > WORK_MAX_BYTES:
                over = True
            else:
                continue
            p.kill()
            drop_room(sid)
            break
        pump.join(5)
    finally:
        if p is not None:
            with _LOCK:
                procs = _RUNNING.get(sid) or []
                if p in procs:
                    procs.remove(p)
                if not procs:
                    _RUNNING.pop(sid, None)
        release(room)
    dur = int((time.monotonic() - t0) * 1000)
    cancelled = code is not None and code < 0 and not timed_out and not over and dur < timeout * 1000
    if code in (124, 137) and dur >= timeout * 1000 * 0.9:
        timed_out = True
    text, truncated = out.text()
    return {"exit_code": code, "output": text, "truncated": truncated, "timed_out": timed_out, "over_size": over,
            "cancelled": cancelled, "duration_ms": dur}


def _file_op(sid: str, bundle: str | None, argv: list[str], stdin: bytes | None = None):
    """방 안 파일 명령 1회(시간 제한 FILE_OP_SEC, 넘으면 방을 치운다: FIFO 에 막힌 프로세스까지 끝내려고) → CompletedProcess
    One file command inside the room (FILE_OP_SEC; past it the room goes, ending a process stuck on a FIFO too)"""
    room = acquire(sid, bundle)
    try:
        return _call(exec_args(sid, argv), FILE_OP_SEC, stdin)
    except subprocess.TimeoutExpired as e:
        drop_room(sid)
        raise ExecError(FILE_OP_FAILED) from e
    except OSError as e:
        raise ExecError(FILE_OP_FAILED) from e
    finally:
        release(room)


# ────────────────────────────────────────────────────────
# 도구 / tools
# ────────────────────────────────────────────────────────

RUN_CODE_SPEC = {
    "name": "run_code",
    "description": "격리된 실행 방(인터넷 없음)에서 코드를 돌리고 종료 코드와 출력을 돌려준다. 작업 폴더 /work 에서 돌며 만든 파일은 "
                   "/work 에 남는다(/tmp 는 잠깐 쓰는 곳). 참고 자료는 /agent 에서 읽기만 된다. python 에는 pandas · openpyxl · "
                   "matplotlib · python-docx · python-pptx · pypdf 가 있다. 60초 안에 끝나야 한다.",
    "parameters": {"type": "OBJECT", "properties": {
        "language": {"type": "STRING", "enum": list(LANGS), "description": "python | shell"},
        "code": {"type": "STRING", "description": "실행할 코드 전문"}}, "required": ["language", "code"]}}
WORK_LIST_SPEC = {
    "name": "work_list",
    "description": "작업 폴더 /work 의 파일 목록(경로 · 크기)을 본다.",
    "parameters": {"type": "OBJECT", "properties": {
        "path": {"type": "STRING", "description": "볼 하위 폴더(/work 기준, 비우면 맨 위)"}}}}
WORK_PUT_SPEC = {
    "name": "work_put",
    "description": "사용자 폴더의 파일을 작업 폴더 /work 의 같은 경로로 넣는다(글 파일, 그리고 xlsx · png · pdf 같은 글이 아닌 파일은 "
                   "5MB 까지).",
    "parameters": {"type": "OBJECT", "properties": {
        "path": {"type": "STRING", "description": "사용자 폴더 기준 상대 경로"}}, "required": ["path"]}}
WORK_GET_SPEC = {
    "name": "work_get",
    "description": "작업 폴더 /work 의 파일을 사용자 폴더로 보낸다(글이 아닌 파일은 5MB 까지). 새 파일은 바로 저장되고, 원래 있던 파일이면 "
                   "사용자에게 바뀔 내용을 보여 주고 승인을 받는다.",
    "parameters": {"type": "OBJECT", "properties": {
        "path": {"type": "STRING", "description": "/work 기준 경로"},
        "to": {"type": "STRING", "description": "사용자 폴더 기준 상대 경로(비우면 path 와 같게)"}}, "required": ["path"]}}
WORK_REMOVE_SPEC = {
    "name": "work_remove",
    "description": "작업 폴더 /work 의 파일이나 폴더를 지운다(/work 자체를 주면 안을 모두 비운다). 작업 폴더가 200MB 를 넘었을 때도 쓸 수 "
                   "있다. 사용자 폴더에는 영향이 없다.",
    "parameters": {"type": "OBJECT", "properties": {
        "path": {"type": "STRING", "description": "/work 기준 경로(예: out/big.csv). 전체를 비우려면 /work"}}, "required": ["path"]}}


def tool_specs(with_folder: bool) -> list[dict]:
    """선언할 코드 실행 도구(사용자 폴더가 붙어 있을 때만 work_put · work_get) / the code tools to declare"""
    return [RUN_CODE_SPEC, WORK_LIST_SPEC, WORK_REMOVE_SPEC, *([WORK_PUT_SPEC, WORK_GET_SPEC] if with_folder else [])]


def _bundle_of(ctx: dict) -> str | None:
    return (ctx or {}).get("bundle") or None


def _secs(ms: int) -> str:
    return f"{(ms or 0) / 1000:.1f}초"


def _run_code(session: dict, a: dict, ctx: dict) -> tuple[bool, str, str, dict]:
    lang = str(a.get("language") or "python").strip().lower()
    if lang not in LANGS:
        raise ExecError("language 는 python 또는 shell 입니다")
    code = a.get("code")
    if not isinstance(code, str) or not code.strip():
        raise ExecError("code 인자가 필요합니다")
    if len(code) > CODE_MAX_CHARS:
        raise ExecError(f"코드가 너무 깁니다(최대 {CODE_MAX_CHARS:,}자)")
    t = EXEC_DEFAULT_SEC
    prog = ["python", "-"] if lang == "python" else ["sh", "-s"]
    r = run_in_room(session["id"], _bundle_of(ctx), ["timeout", "-s", "KILL", f"{t}s", *prog], t, code.encode("utf-8"))
    if r["over_size"]:
        ok, summary, head = False, "작업 폴더 200MB 초과", "작업 폴더가 200MB 를 넘어 실행을 끝냈습니다"
    elif r["timed_out"]:
        ok, summary, head = False, f"시간 초과({t}초)", f"시간 초과({t}초)로 실행을 끝냈습니다"
    else:
        ok = r["exit_code"] == 0
        summary = f"종료 코드 {r['exit_code']} · {_secs(r['duration_ms'])}"
        head = f"종료 코드 {r['exit_code']}"
    detail = head + "\n" + (r["output"] or "(출력 없음)")
    return ok, summary, detail, {"output": r["output"], "exit_code": r["exit_code"], "truncated": bool(r["truncated"]),
                                 "duration_ms": r["duration_ms"]}


def _work_list(session: dict, a: dict, ctx: dict) -> tuple[bool, str, str, dict]:
    sid = session["id"]
    rel = work_rel(a.get("path"))
    ensure_work(sid)
    start = "/work/" + rel if rel else "/work"
    r = _file_op(sid, _bundle_of(ctx), ["sh", "-c", LIST_SCRIPT, "sh", start, str(LIST_MAX + 1)])
    rows: list[str] = []
    for line in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        size, _tab, path = line.partition("\t")
        if not path or not size.isdigit():
            continue
        full = f"{rel}/{path}" if rel else path
        rows.append(f"/work/{full} ({int(size):,}B)")
    if r.returncode != 0 and not rows:
        raise ExecError(f"폴더가 없습니다: {start}")
    truncated = len(rows) > LIST_MAX
    body = "\n".join(rows[:LIST_MAX]) or "(비어 있음)"
    if truncated:
        body += f"\n({LIST_MAX}개까지만 보여 줍니다)"
    return True, f"{min(len(rows), LIST_MAX)}개 파일", body, {"truncated": truncated}


def _executor(session: dict, executor=None):
    """사용자 폴더 요청을 낼 실행기: 러너가 넘긴 것(중단이 먹는다, R12), 없으면(판정) 새로 / the executor for user-folder requests:
    the runner's (stops cancel it, R12), else (judging) a new one"""
    if executor is not None:
        return executor
    from app import agents_chat   # 지연 임포트 / lazy import
    return agents_chat.AgentExecutor(session.get("folder") or "", session_id=session["id"])


def _ext(rel: str) -> str:
    leaf = str(rel or "").rsplit("/", 1)[-1]
    return leaf.rsplit(".", 1)[-1].lower() if "." in leaf else ""


def _user_bytes(session: dict, ex, raw_path) -> tuple[str, bytes, bool]:
    """work_put 의 사용자 파일 → (rel, 바이트, 글인가). 글 파일은 read(브라우저가 푼 글을 UTF-8 로), 문서 · 이진 파일은 read_b64(바이트 그대로,
    5MB, X4) / work_put's user file → (rel, bytes, is text): text through read (the browser's decoding, as UTF-8), documents and
    binaries through read_b64 (byte for byte, 5 MB, X4)"""
    rel = ex.resolve(raw_path)
    if not rel:
        raise ExecError("path 인자가 필요합니다")
    if _ext(rel) not in BINARY_EXTS:
        r = ex._read_op(rel)   # noqa: SLF001 (실행기의 요청이라 중단이 먹는다 / the executor's request, a stop cancels it)
        text = r.get("text")
        if not (r.get("binary") or r.get("extracted")) and isinstance(text, str) and "\ufffd" not in text:
            return rel, text.encode("utf-8"), True
    try:
        rel, data = ex.read_b64(rel, B64_MAX_BYTES)
    except agentic_browser.BrowserOpError as e:
        if e.code == "too_big":
            raise RefusedError(TOO_BIG_B64) from e
        raise
    return rel, data, False


def _work_put(session: dict, a: dict, ctx: dict, executor=None) -> tuple[bool, str, str, dict]:
    sid = session["id"]
    if not str(session.get("folder") or ""):
        raise RefusedError(NO_FOLDER)
    ex = _executor(session, executor)
    rel, data, is_text = _user_bytes(session, ex, a.get("path"))
    wrel = work_rel(rel)
    if work_size(ensure_work(sid)) + len(data) > WORK_MAX_BYTES:
        raise RefusedError(WORK_FULL)
    res = _file_op(sid, _bundle_of(ctx), ["sh", "-c", PUT_SCRIPT, "sh", "/work/" + wrel], data)
    if res.returncode != 0:
        logger.warning("work_put 실패 session=%s rc=%s %s", sid, res.returncode, _first_line(res.stderr))
        raise ExecError(f"/work/{wrel} 에 넣지 못했습니다")
    kind = "" if is_text else " · 바이트 그대로"
    return (True, f"/work/{wrel} · {len(data):,}바이트{kind}",
            f"{rel} 을(를) /work/{wrel} 로 넣었습니다({len(data):,}바이트{kind})", {})


def _work_bytes(session: dict, ctx: dict, raw) -> tuple[str, bytes]:
    """/work 파일 → (rel, 바이트): 방 안 head -c 로만 읽는다(10MB + 1 바이트까지, 링크는 방 안에서만 풀린다), 10MB 초과는 거절
    A /work file as bytes, read only through head -c inside the room (links resolve inside it); over 10 MB is refused"""
    wrel = work_rel(raw)
    if not wrel:
        raise ExecError("path 인자가 필요합니다")
    r = _file_op(session["id"], _bundle_of(ctx), ["head", "-c", str(FILE_MAX_BYTES + 1), "--", "/work/" + wrel])
    if r.returncode != 0:
        raise ExecError(f"파일이 없습니다: /work/{wrel}")
    data = r.stdout or b""
    if len(data) > FILE_MAX_BYTES:
        raise ExecError("파일이 너무 큽니다(10MB 초과)")
    return wrel, data


def _as_text(data: bytes) -> str | None:
    """글로 보낼 수 있으면 그 글, 아니면 None(이진 · 깨진 글: write_b64 로 바이트 그대로) / the text when sendable as text, else None"""
    try:
        text, _enc, lossy = agentic_exec._decode_text(data)   # noqa: SLF001
    except ExecError:
        return None
    return None if lossy else text


def _work_read(session: dict, ctx: dict, raw) -> tuple[str, str]:
    """/work 파일 → (rel, 글). 이진 · 깨진 글은 거절(종전 모양, 글만 다루는 쪽이 쓴다) / a /work file as text (binaries refused)"""
    wrel, data = _work_bytes(session, ctx, raw)
    text = _as_text(data)
    if text is None:
        raise RefusedError(NOT_TEXT_GET)
    return wrel, text


def _dest(a: dict) -> str:
    """work_get 의 받을 경로(비우면 path, '/work/…' 꼴이면 그 뒤) / the work_get destination (path when empty, '/work/…' stripped)"""
    to = a.get("to") or a.get("path")
    return work_rel(to) if str(to or "").replace("\\", "/").startswith("/work") else str(to or "")


def _remember_probe(key: tuple, digest: str) -> None:
    with _LOCK:
        _PROBED[key] = digest
        _PROBED.move_to_end(key)
        while len(_PROBED) > PROBED_MAX:
            _PROBED.popitem(last=False)


def probe_get(session: dict, a: dict) -> tuple[str, dict | None, dict]:
    """work_get 의 승인 판정(워커 스레드) → (new | exists | unknown | invalid, 미리보기, more). 보낼 /work 파일과 받을 곳을 본다. /work 파일이
    분명히 없으면 invalid(실행이 같은 문구로 실패), 그 밖에 읽지 못하면 있는 것으로 보고 묻는다(R2 · X5). 대상이 규칙 파일이면 invalid(실행이
    거절). 대상이 있으면 보낼 내용의 sha256 과 대상의 지문을 기억해 실행 때 견준다. 글이 아니면 미리보기 없이 more = {binary: true}.
    The work_get check (worker thread) → (state, preview, more). A /work file that is plainly missing is invalid (the run fails with
    the same words); any other read failure counts as existing and asks (R2, X5). A rules-file target is invalid (the run refuses).
    For an existing target the content's sha256 and the target's fingerprint are kept for the run; non-text has no preview and
    more = {binary: true}."""
    from app import agents_chat   # 지연 임포트 / lazy import
    try:
        to = _dest(a)
    except ExecError:
        return "invalid", None, {}
    rel_to = agents_chat._resolve_quiet(session, to)   # noqa: SLF001
    if rel_to is not None and agents_chat.rule_target(rel_to):
        return "invalid", None, {}
    try:
        ctx = agents_chat.context(session)
        wrel, data = _work_bytes(session, ctx, a.get("path"))
    except ExecError as e:
        msg = str(e)
        if msg.startswith(("파일이 없습니다", "파일이 너무 큽니다")) or msg in ("path 인자가 필요합니다", WORK_OUTSIDE):
            return "invalid", None, {}   # 실행도 같은 문구로 실패한다 / the run fails with the same words
        logger.warning("work_get 판정에서 /work 파일을 읽지 못함, 승인을 묻는다 session=%s", session.get("id"))
        return "exists", None, {}
    except Exception:  # noqa: BLE001 (판정 실패 = 있는 것, R2 · X5 / a failed check counts as existing)
        logger.warning("work_get 판정 실패, 승인을 묻는다 session=%s", session.get("id"), exc_info=True)
        return "exists", None, {}
    state, rel, r = agents_chat.read_existing(session, to)
    if state != "exists":
        return state, None, {}
    _remember_probe((session["id"], wrel, rel), hashlib.sha256(data).hexdigest())
    if r is not None:
        agents_chat.remember_fp(session["id"], "work_get", rel, agents_chat.fingerprint(r))
    new = _as_text(data)
    old = (r or {}).get("text")
    if new is None or r is None or r.get("binary") or r.get("extracted") or not isinstance(old, str) or "\ufffd" in old:
        return "exists", None, ({"binary": True} if new is None or (r or {}).get("binary") else {})
    return "exists", agents_chat._preview_of(rel, old, new), {}   # noqa: SLF001


def _work_get(session: dict, a: dict, ctx: dict, executor=None, approved: bool = False) -> tuple[bool, str, str, dict]:
    """work_get(수정 라운드): 규칙 파일 대상은 거절(R5), 승인 없이는 create_only(있으면 needs_overwrite, X4), 승인한 덮어쓰기는 승인 때 본
    /work 내용(CHANGED) · 대상 지문(X5)이 같을 때만. 글이 아니면 write_b64(5MB). 요청은 러너의 실행기로(중단이 먹는다, R12)
    work_get (fix round): rules-file targets refused (R5), create_only without approval (needs_overwrite when the target exists,
    X4), an approved overwrite only while the /work content (CHANGED) and the target's fingerprint (X5) match the approval.
    Non-text goes through write_b64 (5 MB). Requests use the runner's executor (stops cancel them, R12)"""
    from app import agents_chat   # 지연 임포트 / lazy import
    if not str(session.get("folder") or ""):
        raise RefusedError(NO_FOLDER)
    ex = _executor(session, executor)
    to_rel = ex.resolve(_dest(a))
    if not to_rel:
        raise ExecError("to 인자가 올바르지 않습니다")
    if agents_chat.rule_target(to_rel):
        raise RefusedError(agents_chat.RULE_TARGET)
    wrel, data = _work_bytes(session, ctx, a.get("path"))
    text = _as_text(data)
    with _LOCK:
        seen = _PROBED.pop((session["id"], wrel, to_rel), None)
    if approved:
        if seen is not None and seen != hashlib.sha256(data).hexdigest():
            raise RefusedError(CHANGED)   # 승인한 미리보기와 다른 내용 / not what the approval showed
        fp = agents_chat.take_fp(session["id"], "work_get", to_rel)
        if fp is not None and agents_chat.current_fp(ex, to_rel) != fp:
            raise ExecError(agents_chat.CHANGED_FILE)
    try:
        if text is not None:
            r = ex.write(to_rel, text, create_only=not approved)
        else:
            if len(data) > B64_MAX_BYTES:
                raise RefusedError(TOO_BIG_B64)
            r = ex.write_b64(to_rel, data, create_only=not approved)
    except agentic_browser.BrowserOpError as e:
        if e.code == "exists" and not approved:
            return agents_chat.needs_overwrite(to_rel)
        raise
    created = bool(r.get("created"))
    written = {"path": r["path"], "kind": "created" if created else "modified", "bytes": r["bytes"]}
    if created:
        return (True, f"새 파일 · {r['bytes']:,}바이트", f"/work/{wrel} 을(를) {r['rel']} 로 보냈습니다(새 파일)",
                {"written": written})
    extra: dict = {"written": written}
    if r.get("diff") is not None:
        extra["diff"] = {"path": r["rel"], "unified": r["diff"][:50000]}
        return (True, f"덮어씀 · +{r['added']} -{r['removed']}", f"/work/{wrel} 을(를) {r['rel']} 로 보냈습니다(덮어씀)",
                extra)
    return True, f"덮어씀 · {r['bytes']:,}바이트", f"/work/{wrel} 을(를) {r['rel']} 로 보냈습니다(덮어씀)", extra


def _work_remove(session: dict, a: dict, ctx: dict) -> tuple[bool, str, str, dict]:
    """/work 의 파일 · 폴더 지우기(R6): 방 안 rm 으로(크기 한도와 무관하게 쓸 수 있다). '/work' 면 안을 모두 비운다
    Remove a /work file or folder (R6) with rm inside the room (usable past the size cap); '/work' empties everything"""
    raw = a.get("path")
    if raw is None or not str(raw).strip():
        raise ExecError("path 인자가 필요합니다(전체를 비우려면 /work)")
    wrel = work_rel(raw)
    target = "/work/" + wrel if wrel else "/work"
    sid = session["id"]
    ensure_work(sid)
    before = work_size(work_dir(sid))
    r = _file_op(sid, _bundle_of(ctx), ["sh", "-c", REMOVE_SCRIPT, "sh", target])
    if r.returncode == 3:
        raise ExecError(f"파일이 없습니다: {target}")
    if r.returncode != 0:
        logger.warning("work_remove 실패 session=%s rc=%s %s", sid, r.returncode, _first_line(r.stderr))
        raise ExecError(f"{target} 를 지우지 못했습니다")
    freed = max(0, before - work_size(work_dir(sid)))
    return True, f"{target} 지움 · {freed:,}바이트 비움", f"{target} 을(를) 지웠습니다({freed:,}바이트 비움)", {}


def call_tool(session: dict, name: str, a: dict, ctx: dict, files_ready: bool, executor=None,
              approved: bool = False) -> tuple[bool, str, str, dict]:
    """코드 실행 도구 1회(agents_chat.call_tool 이 부른다, 오류는 ExecError). executor = 러너의 실행기(R12), approved = 승인 카드에서 허용됨
    One code tool call (errors rise as ExecError); executor = the runner's executor (R12), approved = allowed on an approval card"""
    if name == "run_code":
        return _run_code(session, a, ctx)
    if name == "work_list":
        return _work_list(session, a, ctx)
    if name == "work_remove":
        return _work_remove(session, a, ctx)
    if name in ("work_put", "work_get"):
        if not files_ready:
            raise RefusedError(NO_FOLDER)
        if name == "work_put":
            return _work_put(session, a, ctx, executor)
        return _work_get(session, a, ctx, executor, approved)
    raise ExecError(f"알 수 없는 도구입니다: {name}")
