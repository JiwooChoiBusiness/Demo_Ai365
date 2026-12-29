# -*- coding: utf-8 -*-
"""격리 실행(2026-12-26, agents_contract5 I 2단계): WSL 경로 바꾸기(한글 · 공백 · 괄호) · docker 명령 조립(계약의 옵션 + 보강 --read-only ·
tmpfs · ulimit 가 빠지지 않는다, 인자 목록, 방 이름에 사용자 글 없음) · 설정 검사 · status()(꺼짐 · docker 없음 · 서버 응답 없음 · 이미지 없음 ·
됨 · 캐시 · 기다리지 않는 첫 확인) · 방 상한 · 20분 정리 · 실행 중 크기 · 시간 감시 · 중단(STOP)이 exec 를 끊음 · 지워진 세션의 남은 방 정리 ·
/work 파일은 방 안 명령으로만(넣기 · 꺼내기 · 목록, FIFO 처럼 막히면 방을 치움) · 승인 뒤 바뀐 내용은 보내지 않음 · 에이전트 대화 통합 ·
깃발 code_run. 실제 docker 테스트는 docker 가 있을 때만 돈다(이 PC 에는 없다). 가짜 docker(_RUN · _POPEN · _WHICH 대역, 방마다 메모리 /work)
· 가짜 모델 · 가짜 브라우저 · 임시 DB.

Isolated execution (2026-12-26, agents_contract5 I, phase 2): WSL paths (Korean, spaces, parentheses), docker command assembly
(the contract options plus --read-only, tmpfs and ulimit, argument lists, no user text in room names), settings checks, status()
states, cache and the non-blocking first check, the room cap, the 20-minute reap, size and time watching while running, stops
killing the exec, orphan rooms of deleted sessions, /work files only through in-room commands (put, get and list; a FIFO-like
hang removes the room), changed content refused after an approval, agent-chat integration and the code_run flag. The real-docker
test runs only where docker exists (this PC has none). Fake docker with an in-memory /work per room, fake model and browser, temp DB."""
import asyncio
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from db_fixture import isolate_db
from test_agentic_browser import FakeBrowser, FakeModel, stream_via_calls
from app import agentic_browser as ab, agentic_runner as runner, agentic_store, agentic_tools, agents_store
from app import sandbox
from app import settings as app_settings

SID = "ag_0123456789"
FAKE_HOME = "C:\\Users\\홍길동(테스트)\\바탕 화면\\ai365 (사본)\\data"   # 가짜 이름 · 한글 · 공백 · 괄호 / fictional path


def eff_of(acting_user_id):
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True}, "nodes": {}, "mgmt": {}, "read": {}}


class Done:
    """subprocess.run 의 답 대역 / a CompletedProcess stand-in"""

    def __init__(self, rc=0, out=b"", err=b""):
        self.returncode, self.stdout, self.stderr = rc, out, err


class FakeDocker:
    """_RUN 대역: 부른 인자를 모두 적고 version · image inspect · run · rm · ps 와 방 안 파일 명령(head · 넣기 · 목록 · 비우기)을 흉내 낸다.
    방마다 /work 를 메모리 dict 로 둔다 / a recording _RUN stand-in imitating docker and the in-room file commands"""

    def __init__(self, version=b"27.3.1\n", image_ok=True, run_ok=True):
        self.calls: list[list[str]] = []
        self.kwargs: list[dict] = []
        self.version, self.image_ok, self.run_ok = version, image_ok, run_ok
        self.work: dict[str, dict[str, bytes]] = {}   # 방 이름 → {rel: bytes} / room name → files
        self.names: list[str] = []                    # docker ps 의 답 / the docker ps answer
        self.hang_paths: set[str] = set()             # FIFO 처럼 막히는 경로 / paths that hang like a FIFO

    def __call__(self, args, **kw):
        self.calls.append(list(args))
        self.kwargs.append(kw)
        assert isinstance(args, list) and all(isinstance(a, str) for a in args), args   # 인자 목록만 / argument lists only
        assert not kw.get("shell"), "셸 금지 / no shell"
        if "exec" in args:
            i = args.index("exec")
            name, argv = args[i + 4], args[i + 5:]
            return self.exec(name, argv, kw.get("input"), kw.get("timeout"))
        if "version" in args:
            return Done(0 if self.version else 1, self.version or b"", b"" if self.version else b"Cannot connect")
        if "inspect" in args:
            return Done(0 if self.image_ok else 1, b"sha256:x" if self.image_ok else b"", b"" if self.image_ok else b"No such image")
        if "run" in args:
            return Done(0 if self.run_ok else 125, b"cid\n", b"" if self.run_ok else b"mount error C:\\secret\\path")
        if "ps" in args:
            return Done(0, ("\n".join(self.names) + "\n").encode("utf-8"))
        return Done(0)

    def exec(self, name, argv, data, timeout):
        fs = self.work.setdefault(name, {})
        if argv[:2] == ["head", "-c"]:
            rel = argv[4][len("/work/"):]
            if rel in self.hang_paths:
                raise subprocess.TimeoutExpired(argv, timeout)
            if rel not in fs:
                return Done(1, b"", b"No such file")
            return Done(0, fs[rel][:int(argv[2])])
        if argv[:2] == ["sh", "-c"] and argv[2] == sandbox.PUT_SCRIPT:
            fs[argv[4][len("/work/"):]] = bytes(data or b"")
            return Done(0)
        if argv[:2] == ["sh", "-c"] and argv[2] == sandbox.LIST_SCRIPT:
            start = argv[4]
            prefix = "" if start == "/work" else start[len("/work/"):] + "/"
            rows = [f"{len(v)}\t{k[len(prefix):]}" for k, v in sorted(fs.items()) if k.startswith(prefix)]
            return Done(0, ("\n".join(rows[:int(argv[5])]) + ("\n" if rows else "")).encode("utf-8"))
        if argv[:2] == ["sh", "-c"] and argv[2] == sandbox.REMOVE_SCRIPT:   # 수정 라운드 R6 / fix round R6
            target = argv[4]
            if target == "/work":
                fs.clear()
                return Done(0)
            rel = target[len("/work/"):]
            hits = [k for k in fs if k == rel or k.startswith(rel + "/")]
            if not hits:
                return Done(3)
            for k in hits:
                fs.pop(k)
            return Done(0)
        if argv[:2] == ["find", "/work"]:
            fs.clear()
            return Done(0)
        return Done(0)

    def of(self, word: str) -> list[list[str]]:
        return [c for c in self.calls if word in c]


class FakeProc:
    """_POPEN 대역: stdin 을 받아 두고 정한 출력 · 종료 코드를 낸다. hang 이면 끊길 때까지 기다린다 / a Popen stand-in"""

    def __init__(self, args, out=b"ok\n", code=0, hang=False, **kw):
        import io
        self.args, self.kw = args, kw
        self.stdout = io.BufferedReader(io.BytesIO(out))
        self.got = bytearray()
        self.code, self.hang, self.killed = code, hang, False
        outer = self

        class _In:
            def write(self, b):
                outer.got += b

            def close(self):
                pass
        self.stdin = _In()

    def wait(self, timeout=None):
        if self.killed:
            return -9
        if self.hang:
            time.sleep(min(float(timeout or 0.01), 0.02))
            if self.killed:
                return -9
            raise subprocess.TimeoutExpired(self.args, timeout)
        return self.code

    def kill(self):
        self.killed = True


class SandboxCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        # 기동 정리 스레드(수정 라운드 R13)가 가짜 docker 의 호출 기록에 끼어들지 않게 / keep the boot sweep out of the fake's call log
        self.stack.enter_context(patch.object(sandbox, "_BOOTED", True))
        agentic_store.init_agentic()
        for name, value in (("SANDBOX_ENGINE", "docker"), ("SANDBOX_DOCKER", "docker"), ("SANDBOX_PATH_STYLE", ""),
                            ("SANDBOX_IMAGE", "ai365-sandbox:1"), ("SANDBOX_MEMORY", "1g"), ("SANDBOX_CPUS", "1"),
                            ("SANDBOX_MAX_ROOMS", 4)):
            self.stack.enter_context(patch.object(app_settings, name, value, create=True))
        self.docker = FakeDocker()
        self.stack.enter_context(patch.object(sandbox, "_RUN", self.docker))
        self.stack.enter_context(patch.object(sandbox, "_WHICH", lambda name: "/usr/bin/" + name))
        self.stack.enter_context(patch.object(sandbox, "WATCH_SEC", 0.01))
        self.stack.enter_context(patch.object(sandbox, "_ensure_reaper", lambda: None))   # 시험 중 정리 스레드 없음 / no reaper thread
        self.procs: list[FakeProc] = []
        self.proc_kw: dict = {}

        def popen(args, **kw):
            p = FakeProc(args, **{**self.proc_kw, **kw})
            self.procs.append(p)
            return p
        self.stack.enter_context(patch.object(sandbox, "_POPEN", popen))
        self.reset()
        self.addCleanup(self.reset)

    @staticmethod
    def reset():
        sandbox.ROOMS.clear()
        sandbox._RUNNING.clear()
        sandbox._PROBED.clear()
        sandbox._STATUS.update(at=0.0, key=None, value=None, refreshing=False)


# ────────────────────────────────────────────────────────
# 경로 · 명령 · 설정 / paths, commands and settings
# ────────────────────────────────────────────────────────

class CommandTests(SandboxCase):
    async def test_wsl_paths_keep_korean_spaces_and_parentheses(self):
        self.assertEqual(sandbox.to_host(FAKE_HOME + "\\sandbox\\" + SID + "\\work", "wsl"),
                         "/mnt/c/Users/홍길동(테스트)/바탕 화면/ai365 (사본)/data/sandbox/" + SID + "/work")
        self.assertEqual(sandbox.to_host("D:/x/y", "wsl"), "/mnt/d/x/y")
        self.assertEqual(sandbox.to_host("E:\\", "wsl"), "/mnt/e")
        for bad in ("\\\\server\\share\\x", "relative\\x", "/already/posix", "C:\\a:b", "C:\\a\nb", "", "C:"):
            with self.assertRaises(ValueError, msg=bad):
                sandbox.to_host(bad, "wsl")
        self.assertEqual(sandbox.to_host(FAKE_HOME, "native"), FAKE_HOME)
        self.assertEqual(sandbox.to_host("/home/runner/data/work", "native"), "/home/runner/data/work")
        for bad in ("/home/u/a:b", "C:\\a:b", "/x\ty"):
            with self.assertRaises(ValueError, msg=bad):
                sandbox.to_host(bad, "native")

    async def test_settings_and_the_path_style_default(self):
        self.assertEqual((sandbox.docker_cmd(), sandbox.path_style(), sandbox.engine_label()), (["docker"], "native", "docker"))
        with patch.object(app_settings, "SANDBOX_DOCKER", "wsl.exe -e docker"):
            self.assertEqual((sandbox.docker_cmd(), sandbox.path_style(), sandbox.engine_label()),
                             (["wsl.exe", "-e", "docker"], "wsl", "docker (wsl)"))
            with patch.object(app_settings, "SANDBOX_PATH_STYLE", "native"):
                self.assertEqual(sandbox.path_style(), "native")
        with patch.object(app_settings, "SANDBOX_DOCKER", "C:\\Windows\\System32\\wsl.exe -e docker"):
            self.assertEqual(sandbox.path_style(), "wsl")
            self.assertEqual(sandbox.docker_cmd(), ["C:\\Windows\\System32\\wsl.exe", "-e", "docker"])   # 역슬래시 그대로
        # 수정 라운드 R13: 셸식으로 나눈다(공백 든 경로는 따옴표) / fix round R13: split like a shell, quoted paths with spaces
        with patch.object(app_settings, "SANDBOX_DOCKER", '"C:\\Program Files\\Docker\\docker.exe" --context 사본'):
            self.assertEqual(sandbox.docker_cmd(), ["C:\\Program Files\\Docker\\docker.exe", "--context", "사본"])
        with patch.object(app_settings, "SANDBOX_DOCKER", "'/opt/my docker/bin/docker'"):
            self.assertEqual(sandbox.docker_cmd(), ["/opt/my docker/bin/docker"])
        with patch.object(app_settings, "SANDBOX_DOCKER", '"C:\\Program Files\\docker.exe'):   # 짝이 안 맞음 / unbalanced
            self.assertEqual(sandbox.docker_cmd(), ['"C:\\Program', 'Files\\docker.exe'])
        for value, want in (("2g", "2g"), ("512m", "512m"), ("-v /:/host", "1g"), ("1g --privileged", "1g"), ("", "1g")):
            with patch.object(app_settings, "SANDBOX_MEMORY", value):
                self.assertEqual(sandbox.memory(), want, value)
        for value, want in (("2", "2"), ("0.5", "0.5"), ("abc", "1"), ("1 --x", "1")):
            with patch.object(app_settings, "SANDBOX_CPUS", value):
                self.assertEqual(sandbox.cpus(), want, value)
        for value, want in (("8", 8), ("0", 1), ("x", 4), (999, 64)):
            with patch.object(app_settings, "SANDBOX_MAX_ROOMS", value):
                self.assertEqual(sandbox.max_rooms(), want, value)
        with patch.object(app_settings, "SANDBOX_IMAGE", "--privileged"):
            with self.assertRaises(ValueError):
                sandbox.image()
            self.assertIn("SANDBOX_IMAGE", sandbox.status(force=True)["reason"])

    async def test_run_and_exec_arguments_keep_every_option(self):
        work, bundle = Path("/srv/ai365/data/sandbox") / SID / "work", "/srv/ai365/data/agents/agt_0123456789/v1/files"
        with patch.object(sandbox, "to_host", side_effect=lambda p, style=None: str(p).replace("\\", "/")):
            args = sandbox.run_args(SID, work, bundle)
        marker = sandbox.instance_label()
        self.assertRegex(marker, r"^ai365\.instance=[0-9a-f]{12}$")                   # 인스턴스 표식(R13) / the instance marker
        self.assertEqual(args, ["docker", "run", "-d", "--name", "ai365-sbx-" + SID, "--label", "ai365.sandbox=1",
                                "--label", marker,
                                "--network", "none", "--memory", "1g", "--cpus", "1", "--pids-limit", "256",
                                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "1000:1000",
                                "--read-only", "--tmpfs", "/tmp:rw,size=256m,mode=1777",
                                "--ulimit", f"fsize={sandbox.WORK_MAX_BYTES}:{sandbox.WORK_MAX_BYTES}",
                                "-v", f"{str(work).replace(chr(92), '/')}:/work", "-v", f"{bundle}:/agent:ro",
                                "--workdir", "/work", "ai365-sandbox:1", "sleep", "infinity"])
        with patch.object(app_settings, "SANDBOX_DOCKER", "wsl.exe -e docker"), \
                patch.object(app_settings, "SANDBOX_MEMORY", "2g"), patch.object(app_settings, "SANDBOX_CPUS", "2"):
            wargs = sandbox.run_args(SID, Path(FAKE_HOME + "\\sandbox\\" + SID + "\\work"),
                                     FAKE_HOME + "\\agents\\agt_0123456789\\v1\\files")
            self.assertEqual(wargs[:4], ["wsl.exe", "-e", "docker", "run"])
            self.assertIn("/mnt/c/Users/홍길동(테스트)/바탕 화면/ai365 (사본)/data/sandbox/" + SID + "/work:/work", wargs)
            self.assertIn("/mnt/c/Users/홍길동(테스트)/바탕 화면/ai365 (사본)/data/agents/agt_0123456789/v1/files:/agent:ro", wargs)
            self.assertEqual(wargs[wargs.index("--memory") + 1], "2g")
            self.assertEqual(wargs[wargs.index("--cpus") + 1], "2")
            self.assertEqual(sandbox.exec_args(SID, ["python", "-"]),
                             ["wsl.exe", "-e", "docker", "exec", "-i", "--workdir", "/work", "ai365-sbx-" + SID, "python", "-"])
        for bad in ("ag_x; rm -rf /", "../x", "AG_0123456789", "ag_01234567890", "", None, "ag_012345678g"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                sandbox.room_name(bad)

    async def test_work_paths_stay_inside_work(self):
        self.assertEqual(sandbox.work_rel("/work/a/b.txt"), "a/b.txt")
        self.assertEqual(sandbox.work_rel("./a.txt"), "a.txt")
        self.assertEqual(sandbox.work_rel("/work"), "")
        for bad in ("../x", "/etc/passwd", "C:/x", "sub/../../x", "a\x00b", "a\nb"):
            with self.assertRaises(sandbox.ExecError, msg=repr(bad)):
                sandbox.work_rel(bad)


# ────────────────────────────────────────────────────────
# 상태 / status
# ────────────────────────────────────────────────────────

class StatusTests(SandboxCase):
    async def test_status_states_and_cache(self):
        with patch.object(app_settings, "SANDBOX_ENGINE", "none"):
            st = sandbox.status(force=True)
            self.assertEqual(st, {"available": False, "engine": "none", "version": "", "image": False,
                                  "reason": sandbox.OFF_REASON})
        self.assertEqual(self.docker.calls, [])
        with patch.object(sandbox, "_WHICH", lambda name: None):
            self.assertEqual(sandbox.status(force=True)["reason"], sandbox.NO_DOCKER)
        self.docker.version = b""
        self.assertEqual(sandbox.status(force=True)["reason"], sandbox.DOCKER_DOWN)
        self.docker.version, self.docker.image_ok = b"27.3.1\n", False
        st = sandbox.status(force=True)
        self.assertEqual((st["available"], st["version"], st["image"]), (False, "27.3.1", False))
        self.assertEqual(st["reason"], sandbox.NO_IMAGE.format(image="ai365-sandbox:1"))
        self.docker.image_ok = True
        st = sandbox.status(force=True)
        self.assertEqual(st, {"available": True, "engine": "docker", "version": "27.3.1", "image": True, "reason": ""})
        self.assertEqual(self.docker.calls[-2:], [["docker", "version", "--format", "{{.Server.Version}}"],
                                                  ["docker", "image", "inspect", "--format", "{{.Id}}", "ai365-sandbox:1"]])
        n = len(self.docker.calls)
        self.assertTrue(sandbox.available())                                          # 캐시 / cached
        self.assertEqual(len(self.docker.calls), n)
        env = self.docker.kwargs[-1]["env"]
        self.assertFalse([k for k in env if k.upper().startswith("GEMINI_")])          # 비밀 변수 없음 / no secrets
        with patch.object(app_settings, "SANDBOX_DOCKER", "wsl.exe -e docker"):
            st = sandbox.status()                                                     # 설정이 바뀌면 다시 본다 / re-checked
            self.assertEqual(st["engine"], "docker (wsl)")
            self.assertEqual(self.docker.calls[-1][:3], ["wsl.exe", "-e", "docker"])

    async def test_a_non_blocking_first_check_answers_at_once(self):
        gate = threading.Event()
        real = self.docker

        def slow(args, **kw):
            gate.wait(5)
            return real(args, **kw)
        with patch.object(sandbox, "_RUN", slow):
            t0 = time.monotonic()
            st = sandbox.status(blocking=False)
            self.assertLess(time.monotonic() - t0, 1.0)
            self.assertEqual((st["available"], st["reason"]), (False, sandbox.CHECKING))
            gate.set()
            end = time.monotonic() + 5
            while time.monotonic() < end and not (sandbox._STATUS.get("value") or {}).get("available"):
                await asyncio.sleep(0.02)
        self.assertTrue(sandbox.available(blocking=False))                            # 뒤에서 확인을 마쳤다 / done meanwhile


# ────────────────────────────────────────────────────────
# 방 / rooms
# ────────────────────────────────────────────────────────

class RoomTests(SandboxCase):
    def sid(self, i: int) -> str:
        return f"ag_{i:010d}"

    async def test_room_cap_evicts_the_longest_idle_and_reports_busy(self):
        rooms = [sandbox.acquire(self.sid(i), None) for i in range(4)]
        self.assertEqual(len(sandbox.ROOMS), 4)
        with self.assertRaises(sandbox.RoomsBusy) as cm:
            sandbox.acquire(self.sid(9), None)
        self.assertEqual(str(cm.exception), sandbox.ROOMS_BUSY)
        sandbox.release(rooms[2])
        sandbox.release(rooms[1])                                                     # 1 이 가장 최근 / 1 is the newest
        rooms[2].last -= 100                                                          # 2 가 가장 오래 쉼 / 2 idled longest
        sandbox.acquire(self.sid(9), None)
        self.assertNotIn(self.sid(2), sandbox.ROOMS)
        self.assertIn(self.sid(1), sandbox.ROOMS)
        self.assertIn(["docker", "rm", "-f", "ai365-sbx-" + self.sid(2)], self.docker.calls)
        self.assertEqual(len(self.docker.of("run")), 5)
        self.assertTrue(all(sandbox.work_dir(self.sid(i)).is_dir() for i in (0, 1, 2, 3, 9)))   # 작업 폴더는 남는다 / stays

    async def test_idle_rooms_are_reaped_and_a_failed_start_hides_details(self):
        r = sandbox.acquire(SID, None)
        sandbox.release(r)
        self.assertEqual(sandbox.reap(now=r.last + sandbox.IDLE_SEC - 1), [])
        self.assertEqual(sandbox.reap(now=r.last + sandbox.IDLE_SEC + 1), ["ai365-sbx-" + SID])
        self.assertEqual(sandbox.ROOMS, {})
        self.assertTrue(sandbox.work_dir(SID).is_dir())
        self.docker.run_ok = False
        with self.assertRaises(sandbox.ExecError) as cm:
            sandbox.acquire(SID, None)
        self.assertEqual(str(cm.exception), sandbox.START_FAILED)                     # docker 의 글(경로)은 싣지 않는다 / no stderr
        self.assertEqual(sandbox.ROOMS, {})

    async def test_orphan_rooms_of_deleted_sessions_are_swept(self):
        live = agentic_store.create_agent_session("", "agt_0123456789", 1, "에이전트")
        gone = "ag_aaaaaaaaaa"
        self.docker.names = [sandbox.NAME_PREFIX + live["id"], sandbox.NAME_PREFIX + gone, "someone-else", "ai365-sbx-../x"]
        self.assertEqual(sandbox.sweep_orphans(), [sandbox.NAME_PREFIX + gone])
        self.assertIn(["docker", "rm", "-f", sandbox.NAME_PREFIX + gone], self.docker.calls)
        self.assertNotIn(["docker", "rm", "-f", sandbox.NAME_PREFIX + live["id"]], self.docker.calls)
        # 내 표식의 방만 본다(R13: 같은 docker 를 쓰는 다른 서버는 건드리지 않는다) / only my marker's rooms (R13)
        ps = self.docker.of("ps")[-1]
        self.assertIn("label=ai365.sandbox=1", ps)
        self.assertIn("label=" + sandbox.instance_label(), ps)

    async def test_boot_sweeps_every_room_of_my_marker_and_work_folders_of_deleted_chats(self):
        live = agentic_store.create_agent_session("", "agt_0123456789", 1, "에이전트")
        mine = sandbox.acquire(SID, None)                                             # 이 프로세스가 아는 방 / known here
        sandbox.release(mine)
        self.docker.names = [sandbox.NAME_PREFIX + live["id"], sandbox.NAME_PREFIX + SID]
        self.assertEqual(sandbox.sweep_orphans(boot=True), [sandbox.NAME_PREFIX + live["id"]])   # 지난 프로세스의 방 / left over
        self.assertIn(SID, sandbox.ROOMS)
        for sid in ("ag_cccccccccc", live["id"]):
            (sandbox.sandbox_root() / sid / "work").mkdir(parents=True, exist_ok=True)
        (sandbox.sandbox_root() / "not-a-session").mkdir(parents=True, exist_ok=True)
        self.assertEqual(sandbox.sweep_work_dirs(), ["ag_cccccccccc"])                  # 지워진 대화만 / deleted chats only
        self.assertFalse((sandbox.sandbox_root() / "ag_cccccccccc").exists())
        self.assertTrue((sandbox.sandbox_root() / live["id"]).exists())
        self.assertTrue((sandbox.sandbox_root() / "not-a-session").exists())
        with patch.object(sandbox, "_BOOTED", False), patch.object(app_settings, "SANDBOX_ENGINE", "none"):
            n = len(self.docker.calls)
            sandbox.boot()                                                              # 꺼져 있으면 아무것도 / off: nothing
            self.assertTrue(sandbox._BOOTED)
            self.assertEqual(len(self.docker.calls), n)

    async def test_without_a_room_the_work_folder_is_emptied_through_a_one_off_room(self):
        work = sandbox.ensure_work(SID)
        args = sandbox.purge_args(SID, work)
        self.assertEqual(args[:3], ["docker", "run", "--rm"])
        for opt in ("--network", "--cap-drop", "--user", "--security-opt"):
            self.assertIn(opt, args)
        self.assertEqual(args[args.index("--user") + 1], "1000:1000")
        self.assertEqual(args[-5:], ["ai365-sandbox:1", "find", "/work", "-mindepth", "1", "-delete"][-5:])
        self.assertIn("label=" + sandbox.instance_label(), ["label=" + a for a in args])
        sandbox._purge_detached(SID)
        self.assertIn(args, self.docker.calls)

    async def test_run_in_room_streams_stdin_watches_time_and_size_and_stops(self):
        self.proc_kw = {"out": b"2\n", "code": 0}
        r = sandbox.run_in_room(SID, None, ["timeout", "-s", "KILL", "60s", "python", "-"], 60, b"print(1+1)\n")
        self.assertEqual((r["exit_code"], r["output"], r["timed_out"], r["over_size"]), (0, "2\n", False, False))
        p = self.procs[-1]
        self.assertEqual(bytes(p.got), b"print(1+1)\n")
        self.assertEqual(p.args, ["docker", "exec", "-i", "--workdir", "/work", "ai365-sbx-" + SID, "timeout", "-s", "KILL",
                                  "60s", "python", "-"])
        self.assertEqual(sandbox.ROOMS[SID].busy, 0)
        self.assertEqual(sandbox._RUNNING, {})
        # 시간: 바깥 제한을 넘으면 끊고 방을 치운다 / time: past the outer limit the exec and the room go
        self.proc_kw = {"hang": True}
        with patch.object(sandbox, "EXEC_GRACE_SEC", 0):
            r = sandbox.run_in_room(SID, None, ["sleep", "999"], 0.1)
        self.assertTrue(r["timed_out"])
        self.assertTrue(self.procs[-1].killed)
        self.assertNotIn(SID, sandbox.ROOMS)
        # 크기: 도는 중에 200MB 를 넘으면 끊는다 / size: crossing the cap while running ends it
        with patch.object(sandbox, "WORK_MAX_BYTES", 100):
            def grow():
                time.sleep(0.05)
                (sandbox.work_dir(SID) / "big.bin").write_bytes(b"x" * 200)
            threading.Thread(target=grow, daemon=True).start()
            r = sandbox.run_in_room(SID, None, ["python", "-"], 60, b"")
            self.assertTrue(r["over_size"])
            with self.assertRaises(sandbox.RefusedError):                             # 이미 넘었으면 시작하지 않는다 / refuses
                sandbox.run_in_room(SID, None, ["true"], 5)
        (sandbox.work_dir(SID) / "big.bin").unlink()
        # 중단: cancel 이 도는 exec 를 끊고 방을 치운다 / a stop kills the running exec and the room
        out: dict = {}
        th = threading.Thread(target=lambda: out.update(sandbox.run_in_room(SID, None, ["sleep", "999"], 60)))
        th.start()
        end = time.monotonic() + 5
        while time.monotonic() < end and not sandbox._RUNNING.get(SID):
            time.sleep(0.01)
        self.assertTrue(sandbox.cancel(SID))
        th.join(5)
        self.assertFalse(th.is_alive())
        self.assertEqual(out["exit_code"], -9)
        self.assertNotIn(SID, sandbox.ROOMS)
        self.assertFalse(sandbox.cancel(SID))                                          # 도는 게 없으면 / nothing running

    async def test_remove_deletes_the_room_and_the_work_folder(self):
        sandbox.release(sandbox.acquire(SID, None))
        sandbox.remove(SID)
        self.assertNotIn(SID, sandbox.ROOMS)
        self.assertFalse((sandbox.sandbox_root() / SID).exists())
        self.assertIn(["docker", "rm", "-f", "ai365-sbx-" + SID], self.docker.calls)
        n = len(self.docker.calls)
        sandbox.remove("ag_9999999999")                                               # 코드를 안 쓴 대화 / never ran code
        self.assertEqual(len(self.docker.calls), n)
        sandbox.remove("../../x")                                                     # 서버가 만든 id 만 / server ids only


# ────────────────────────────────────────────────────────
# 에이전트 대화 통합 / agent-chat integration
# ────────────────────────────────────────────────────────

class ChatCodeTests(SandboxCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.llm.generate", side_effect=AssertionError("unexpected LLM")))
        self.stack.enter_context(patch("app.llm.stream", stream_via_calls))
        self.stack.enter_context(patch("app.notify.send_mail", side_effect=AssertionError("unexpected mail")))
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        ab.PENDING.clear()
        ab._FINISHED.clear()
        self.browsers: list[FakeBrowser] = []
        sandbox.status(force=True)   # 서버가 켜질 때처럼 한 번 확인해 둔다 / warmed once, as on a running server

    async def asyncTearDown(self):
        ab.cancel_all("테스트 끝 / test over")
        for b in self.browsers:
            await b.close()
        for r in list(runner.REGISTRY.values()):
            if r.alive:
                r.task.cancel()
                await asyncio.wait({r.task}, timeout=5)
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner.LOOP = None
        ab.PENDING.clear()
        ab._FINISHED.clear()

    def agent_chat(self, code: bool = True, folder: str = "내 폴더") -> dict:
        meta = agents_store.new_staging("", "ag_x", "browser", "proj")
        agents_store.put_file(meta["id"], "", "AGENTS.md", "표를 계산한다\n".encode("utf-8"))
        m = agents_store.normalize_manifest({"name": "계산 도우미", "tools": {"files": True, "code": code}}, "")
        ag = agents_store.create_agent("", m["name"], "")
        agents_store.write_version(ag["id"], 1, meta["id"], m)
        ag = agents_store.update_agent(ag["id"], status="published", current_version=1)
        s = agentic_store.create_agent_session("8", ag["id"], 1, m["name"])
        return agentic_store.update_session(s["id"], folder=folder) if folder else s

    def room_fs(self, sid: str) -> dict:
        return self.docker.work.setdefault(sandbox.room_name(sid), {})

    async def pending(self, sid: str) -> dict:
        end = time.monotonic() + 20
        while time.monotonic() < end:
            latest = {}
            for e in agentic_store.list_events(sid, 0, 1000):
                if e["kind"] == "approval":
                    latest[e["payload"]["approval_id"]] = e["payload"]
            waiting = [p for p in latest.values() if p["decision"] == "pending"]
            if waiting:
                return waiting[0]
            await asyncio.sleep(0.02)
        self.fail("승인 카드가 뜨지 않았습니다 / no approval")

    async def test_flag_and_declarations_follow_availability(self):
        from app import agents_api
        s = self.agent_chat()
        names = [t["name"] for t in agentic_tools.specs_for(s, agentic_store.get_settings())]
        self.assertTrue({"run_code", "work_list", "work_put", "work_get"} <= set(names))
        # 6차(2026-12-27) 깃발이 더해졌다(F · C · D · M · L · L2 · G) / phase 6 flags added
        self.assertEqual(agents_api.features(), {"agents": True, "code_run": True, "file_pick": True, "ask": True, "checks": True,
                                                 "todo": True, "view": True, "attach_images": True, "agent_test": True})
        nofolder = self.agent_chat(folder="")
        names = [t["name"] for t in agentic_tools.specs_for(nofolder, agentic_store.get_settings())]
        self.assertIn("run_code", names)
        self.assertNotIn("work_put", names)
        with patch.object(app_settings, "SANDBOX_ENGINE", "none"):
            sandbox.status(force=True)
            names = [t["name"] for t in agentic_tools.specs_for(s, agentic_store.get_settings())]
            self.assertNotIn("run_code", names)
            self.assertEqual(agents_api.features()["code_run"], False)

    async def test_run_code_and_moving_files_through_in_room_commands(self):
        s = self.agent_chat()
        b = FakeBrowser(s["id"], "내 폴더")
        b.put("data.csv", "a,b\n1,2\n")
        b.put("결과.md", "옛 결과\n")
        b.put("그림.png", b"\x89PNG\x00\x00")
        self.browsers.append(b.start())
        self.proc_kw = {"out": "합계 3\n".encode("utf-8"), "code": 0}
        fake = FakeModel({"calls": [("work_put", {"path": "data.csv"}), ("work_put", {"path": "그림.png"}),
                                    ("run_code", {"language": "python", "code": "print('합계', 1+2)"})]},
                         {"calls": [("work_get", {"path": "/work/data.csv", "to": "새/data.csv"}),
                                    ("work_get", {"path": "data.csv", "to": "결과.md"})]},
                         {"calls": [("work_list", {})]},
                         {"text": "계산했습니다"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "합계를 내 줘")
        ap = await self.pending(s["id"])                                              # 있던 파일로 보내기만 묻는다 / only onto existing
        self.assertEqual((ap["tool"], ap["reason"]), ("work_get", "overwrite"))
        self.assertIn("-옛 결과", ap["preview"]["diff"])
        self.assertIn("+a,b", ap["preview"]["diff"])
        # 수정 라운드 X5 · R11: args 에 to, label '<to> 로 가져오기' / fix round X5, R11: to in args and the label
        self.assertEqual((ap["args"], ap["label"]), ({"path": "data.csv", "to": "결과.md"}, "결과.md 로 가져오기"))
        runner.decide(s["id"], ap["approval_id"], "allow")
        self.assertTrue(await runner.join(s["id"], 30))
        res = [(e["payload"]["tool"], e["payload"]["ok"]) for e in agentic_store.list_events(s["id"], 0, 1000)
               if e["kind"] == "tool_result"]
        # 그림.png 도 바이트 그대로 들어간다(X4 read_b64) / the PNG goes in byte for byte too (X4 read_b64)
        self.assertEqual(res, [("work_put", True), ("work_put", True), ("run_code", True), ("work_get", True),
                               ("work_get", True), ("work_list", True)])
        self.assertEqual(self.room_fs(s["id"]), {"data.csv": b"a,b\n1,2\n", "그림.png": b"\x89PNG\x00\x00"})
        self.assertEqual([p["op"] for p in b.seen if p["args"].get("path") == "그림.png"], ["read_b64"])
        self.assertEqual(list(sandbox.work_dir(s["id"]).iterdir()), [])                # 서버는 /work 에 직접 쓰지 않는다 / never
        self.assertEqual(b.files["새/data.csv"], b"a,b\n1,2\n")
        self.assertEqual(b.files["결과.md"], b"a,b\n1,2\n")
        evs = agentic_store.list_events(s["id"], 0, 1000)
        run = [e["payload"] for e in evs if e["kind"] == "tool_result" and e["payload"]["tool"] == "run_code"][0]
        self.assertEqual((run["exit_code"], run["output"]), (0, "합계 3\n"))
        lst = [e["payload"] for e in evs if e["kind"] == "tool_result" and e["payload"]["tool"] == "work_list"][0]
        self.assertIn("/work/data.csv (8B)", lst["detail"])
        self.assertEqual(bytes(self.procs[-1].got).decode("utf-8"), "print('합계', 1+2)")
        self.assertIn("timeout", self.procs[-1].args)
        outs = {o["path"]: o["kind"] for o in agentic_store.list_outputs(s["id"])}
        self.assertEqual(outs, {"내 폴더/새/data.csv": "created", "내 폴더/결과.md": "modified"})

    async def test_content_changed_after_the_preview_is_not_sent(self):
        s = self.agent_chat()
        b = FakeBrowser(s["id"], "내 폴더")
        b.put("out.md", "옛\n")
        self.browsers.append(b.start())
        self.room_fs(s["id"])["out.md"] = "보여 준 내용\n".encode("utf-8")
        fake = FakeModel({"calls": [("work_get", {"path": "out.md"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "보내 줘")
        ap = await self.pending(s["id"])
        self.assertIn("+보여 준 내용", ap["preview"]["diff"])
        self.room_fs(s["id"])["out.md"] = "바꿔치기한 내용\n".encode("utf-8")            # 승인 카드가 떠 있는 동안 / meanwhile
        runner.decide(s["id"], ap["approval_id"], "allow")
        self.assertTrue(await runner.join(s["id"], 30))
        res = [e["payload"] for e in agentic_store.list_events(s["id"], 0, 1000) if e["kind"] == "tool_result"][0]
        self.assertEqual((res["ok"], res["detail"]), (False, sandbox.CHANGED))
        self.assertEqual(b.files["out.md"], "옛\n".encode("utf-8"))                     # 바뀌지 않았다 / untouched

    async def test_a_hanging_file_read_removes_the_room_and_rooms_busy_is_a_tool_result(self):
        s = self.agent_chat()
        b = FakeBrowser(s["id"], "내 폴더")
        self.browsers.append(b.start())
        self.room_fs(s["id"])["fifo"] = b""
        self.docker.hang_paths.add("fifo")
        fake = FakeModel({"calls": [("work_get", {"path": "fifo", "to": "x.md"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "가져와")
        # 판정 때 /work 를 읽지 못하면 있는 것으로 보고 묻는다(수정 라운드 R2 · X5) / an unreadable /work file asks (R2, X5)
        ap = await self.pending(s["id"])
        self.assertEqual((ap["reason"], ap.get("preview")), ("overwrite", None))
        self.assertNotIn(s["id"], sandbox.ROOMS)                                        # 막힌 방을 치웠다 / room removed
        runner.decide(s["id"], ap["approval_id"], "allow")
        self.assertTrue(await runner.join(s["id"], 30))
        res = [e["payload"] for e in agentic_store.list_events(s["id"], 0, 1000) if e["kind"] == "tool_result"][0]
        self.assertEqual((res["ok"], res["detail"]), (False, sandbox.FILE_OP_FAILED))
        self.assertNotIn(s["id"], sandbox.ROOMS)
        s2 = self.agent_chat()
        with patch.object(app_settings, "SANDBOX_MAX_ROOMS", 1):
            sandbox.acquire("ag_bbbbbbbbbb", None)                                    # 쉬지 않는 방 / a busy room
            fake2 = FakeModel({"calls": [("run_code", {"language": "python", "code": "print(1)"})]}, {"text": "나중에 다시"})
            self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake2))
            runner.start_turn(s2["id"], "돌려 줘")
            self.assertTrue(await runner.join(s2["id"], 30))
        res = [e["payload"] for e in agentic_store.list_events(s2["id"], 0, 1000) if e["kind"] == "tool_result"]
        self.assertEqual((res[0]["ok"], res[0]["detail"]), (False, sandbox.ROOMS_BUSY))
        self.assertEqual(agentic_store.get_session(s2["id"])["status"], "idle")

    async def test_stopping_the_chat_kills_a_running_code_room(self):
        s = self.agent_chat()
        self.proc_kw = {"hang": True}
        fake = FakeModel({"calls": [("run_code", {"language": "python", "code": "while True: pass"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "돌려")
        end = time.monotonic() + 10
        while time.monotonic() < end and not sandbox._RUNNING.get(s["id"]):
            await asyncio.sleep(0.02)
        self.assertTrue(sandbox._RUNNING.get(s["id"]))
        self.assertTrue(await runner.stop(s["id"]))
        end = time.monotonic() + 10
        while time.monotonic() < end and sandbox._RUNNING.get(s["id"]):
            await asyncio.sleep(0.02)
        self.assertFalse(sandbox._RUNNING.get(s["id"]))
        self.assertTrue(self.procs[-1].killed)
        self.assertNotIn(s["id"], sandbox.ROOMS)


class FixRoundSandboxTests(ChatCodeTests):
    """수정 라운드 R2 · R6 · R7 · R12 · X4(검토자 t_sbx) / fix round R2, R6, R7, R12 and X4 (the reviewer's t_sbx)"""

    async def test_judging_work_get_never_starts_a_room_when_code_is_off(self):
        from app import agents_chat
        s = self.agent_chat(code=False)
        n = len(self.docker.calls)
        self.assertEqual(await agents_chat.judge(s, "work_get", {"path": "x.txt"}, {}), (None, None, {}))
        with patch.object(app_settings, "SANDBOX_ENGINE", "none"):
            sandbox.status(force=True)
            s2 = self.agent_chat(code=True)
            self.assertEqual(await agents_chat.judge(s2, "work_get", {"path": "x.txt"}, {}), (None, None, {}))
        self.assertEqual([c for c in self.docker.calls[n:] if "run" in c or "exec" in c], [])
        self.assertNotIn(s["id"], sandbox.ROOMS)
        self.assertFalse(sandbox.work_dir(s["id"]).exists())

    async def test_a_target_appearing_after_the_check_is_not_overwritten(self):
        # 검토자 t_sbx R2: 판정 때 /work 파일이 없고 실행 때는 있다 → 승인 없이 있던 파일을 덮지 않는다 / never overwritten unasked
        s = self.agent_chat()
        b = FakeBrowser(s["id"], "내 폴더")
        b.put("기존.md", "원래 있던 내용\n")
        self.browsers.append(b.start())
        real = sandbox._work_bytes
        calls = {"n": 0}

        def flaky(session, ctx, raw):
            calls["n"] += 1
            if calls["n"] == 1:
                raise sandbox.ExecError("파일이 없습니다: /work/out.txt")
            self.room_fs(s["id"])["out.txt"] = "바꿔치기한 내용\n".encode("utf-8")
            return real(session, ctx, raw)
        self.stack.enter_context(patch.object(sandbox, "_work_bytes", side_effect=flaky))
        fake = FakeModel({"calls": [("work_get", {"path": "out.txt", "to": "기존.md"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "가져와")
        ap = await self.pending(s["id"])                                              # 실행 때 막혀서 그때 묻는다 / asked at run time
        self.assertEqual((ap["tool"], ap["reason"], ap["label"]), ("work_get", "overwrite", "기존.md 로 가져오기"))
        runner.decide(s["id"], ap["approval_id"], "deny")
        self.assertTrue(await runner.join(s["id"], 30))
        self.assertEqual(b.files["기존.md"], "원래 있던 내용\n".encode("utf-8"))
        self.assertEqual([w["args"].get("create_only") for w in b.ops("write")], [True])

    async def test_binary_results_come_back_byte_for_byte_with_a_binary_flag(self):
        s = self.agent_chat()
        b = FakeBrowser(s["id"], "내 폴더")
        b.put("차트.png", b"\x89PNG\x00old")
        self.browsers.append(b.start())
        self.room_fs(s["id"])["차트.png"] = b"\x89PNG\x00new\xff"
        self.room_fs(s["id"])["표.xlsx"] = b"PK\x03\x04\x00xlsx"
        fake = FakeModel({"calls": [("work_get", {"path": "표.xlsx"}), ("work_get", {"path": "차트.png"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        runner.start_turn(s["id"], "보내")
        ap = await self.pending(s["id"])
        self.assertEqual((ap["args"]["to"], ap.get("binary"), "preview" in ap), ("차트.png", True, False))
        runner.decide(s["id"], ap["approval_id"], "allow")
        self.assertTrue(await runner.join(s["id"], 30))
        self.assertEqual(b.files["표.xlsx"], b"PK\x03\x04\x00xlsx")                     # 새 파일 · create_only
        self.assertEqual(b.files["차트.png"], b"\x89PNG\x00new\xff")
        ops = [(p["op"], p["args"].get("create_only")) for p in b.seen if p["op"] == "write_b64"]
        self.assertEqual(ops, [("write_b64", True), ("write_b64", None)])
        outs = {o["path"]: o["kind"] for o in agentic_store.list_outputs(s["id"])}   # 화면의 created 를 쓴다 / the screen's created
        self.assertEqual(outs, {"내 폴더/표.xlsx": "created", "내 폴더/차트.png": "modified"})
        from app import agents_chat
        self.room_fs(s["id"])["큰.bin"] = b"\x00" * 64
        session = agentic_store.get_session(s["id"])
        with patch.object(sandbox, "B64_MAX_BYTES", 10), self.assertRaises(sandbox.RefusedError) as cm:
            sandbox.call_tool(session, "work_get", {"path": "큰.bin", "to": "큰.bin"}, agents_chat.context(session),
                              files_ready=True, executor=agents_chat.AgentExecutor("내 폴더", session_id=s["id"]))
        self.assertEqual(str(cm.exception), sandbox.TOO_BIG_B64)

    async def test_work_remove_frees_the_work_folder_even_past_the_cap(self):
        s = self.agent_chat()
        fs = self.room_fs(s["id"])
        fs.update({"out/a.csv": b"1", "out/b.csv": b"2", "keep.txt": b"k"})
        big = sandbox.work_dir(s["id"])
        big.mkdir(parents=True, exist_ok=True)
        (big / "huge.bin").write_bytes(b"x" * 200)
        fake = FakeModel({"calls": [("run_code", {"language": "python", "code": "print(1)"})]},
                         {"calls": [("work_remove", {"path": "out"}), ("work_remove", {"path": "없음.txt"}),
                                    ("work_remove", {})]},
                         {"calls": [("work_remove", {"path": "/work"})]}, {"text": "끝"})
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=fake))
        with patch.object(sandbox, "WORK_MAX_BYTES", 100):
            runner.start_turn(s["id"], "정리해")
            self.assertTrue(await runner.join(s["id"], 30))
        res = [e["payload"] for e in agentic_store.list_events(s["id"], 0, 1000) if e["kind"] == "tool_result"]
        self.assertEqual([(r["tool"], r["ok"]) for r in res],
                         [("run_code", False), ("work_remove", True), ("work_remove", False), ("work_remove", False),
                          ("work_remove", True)])
        self.assertIn("work_remove", res[0]["detail"])                                  # 넘었을 때 안내 / the over-cap hint
        self.assertEqual(res[2]["detail"], "파일이 없습니다: /work/없음.txt")
        self.assertIn("/work", res[3]["detail"])
        self.assertEqual(fs, {})
        calls = [e["payload"] for e in agentic_store.list_events(s["id"], 0, 1000) if e["kind"] == "tool_call"]
        self.assertEqual([c["group"] for c in calls if c["tool"] == "work_remove"], ["write"] * 4)
        self.assertEqual(calls[1]["label"], "out 지우기")

    async def test_a_stopped_executor_sends_no_more_browser_requests(self):
        from app import agents_chat
        s = self.agent_chat()
        ex = agents_chat.AgentExecutor("내 폴더", session_id=s["id"])
        ex.cancel_running()
        ctx = agents_chat.context(s)
        with self.assertRaises(sandbox.ExecError) as cm:
            sandbox._work_put(s, {"path": "a.txt"}, ctx, executor=ex)
        self.assertEqual(str(cm.exception), ab.STOPPED_MSG)
        self.room_fs(s["id"])["r.txt"] = b"r"
        with self.assertRaises(sandbox.ExecError):
            sandbox._work_get(s, {"path": "r.txt", "to": "r.txt"}, ctx, executor=ex)
        self.assertEqual(ab.pending(s["id"]), [])


# ────────────────────────────────────────────────────────
# 실제 docker(있을 때만) / real docker, only where it exists
# ────────────────────────────────────────────────────────

@unittest.skipUnless(shutil.which("docker"), "docker 가 없습니다(이 PC) / no docker on this machine")
class RealDockerTests(unittest.TestCase):
    """아키텍처에 기대지 않는다(amd64 · arm64 모두) / no architecture assumptions (amd64 and arm64 alike)"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        SandboxCase.reset()
        st = sandbox.status(force=True)
        if not st["available"]:
            self.skipTest(f"격리 실행을 쓸 수 없습니다 / not available: {st['reason']}")
        self.sid = "ag_" + os.urandom(5).hex()
        self.bundle = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.bundle, True)
        (self.bundle / "양식.md").write_text("1. 요약\n", encoding="utf-8")
        self.addCleanup(sandbox.remove, self.sid)

    def run_py(self, code: str) -> dict:
        return sandbox.run_in_room(self.sid, str(self.bundle), ["timeout", "-s", "KILL", "60s", "python", "-"], 60,
                                   code.encode("utf-8"))

    def test_python_runs_isolated_as_user_1000(self):
        r = self.run_py("import os, pandas, openpyxl, matplotlib, docx, pptx, pypdf\nprint(os.getuid(), 1 + 1)")
        self.assertEqual((r["exit_code"], r["output"].split()), (0, ["1000", "2"]))
        r = self.run_py("import socket\ntry:\n    socket.create_connection(('8.8.8.8', 53), 3)\n    print('online')\n"
                        "except OSError:\n    print('offline')")
        self.assertEqual(r["output"].strip(), "offline")                              # --network none
        r = self.run_py("print(open('/agent/양식.md', encoding='utf-8').read().strip())\n"
                        "try:\n    open('/agent/x.txt', 'w')\n    print('writable')\nexcept OSError:\n    print('read-only')")
        self.assertEqual(r["output"].split("\n")[:2], ["1. 요약", "read-only"])
        r = self.run_py("open('out.txt', 'w').write('결과')\nprint('saved')")
        self.assertEqual(r["exit_code"], 0, r["output"])
        got = sandbox._file_op(self.sid, str(self.bundle), ["head", "-c", "100", "--", "/work/out.txt"])
        self.assertEqual(got.stdout.decode("utf-8"), "결과")
        put = sandbox._file_op(self.sid, str(self.bundle), ["sh", "-c", sandbox.PUT_SCRIPT, "sh", "/work/a b/한글.txt"],
                               "넣은 글".encode("utf-8"))
        self.assertEqual(put.returncode, 0, put.stderr)
        r = self.run_py("print(open('a b/한글.txt', encoding='utf-8').read())")
        self.assertEqual(r["output"].strip(), "넣은 글")


if __name__ == "__main__":
    unittest.main()
