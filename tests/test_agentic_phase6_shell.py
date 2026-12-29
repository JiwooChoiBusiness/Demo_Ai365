# -*- coding: utf-8 -*-
"""Agentic 6차(2026-12-27) 도구 층 A · E: 셸 고르기 · 임시 스크립트 실행(실제 Git Bash) · cmd 폴백 · 결과 첫 줄 · 안전 판정(공격 목록) ·
'항상 허용' 규칙의 명령 잇기 막기 · 차단 정규식의 벗긴 꼴 · git 의 심은 저장소 막기 · 설정의 shell · LLM 이 답한 모델 기록(CallTrace).
실 DB · 실제 모델 · 네트워크 없음(임시 폴더 · 임시 DB · 가짜 Gemini 클라이언트). 명령은 이 PC 의 Git Bash 로 진짜 프로세스를 돌린다
(없으면 그 묶음은 건너뛴다).

Agentic phase 6 (2026-12-27) tool layer A and E: choosing the shell, temp-script execution on a real Git Bash, the cmd fallback,
the first result line, the safety check (an attack list), rules no longer covering chained commands, deny patterns on unquoted
forms, git's planted-repository guard, the shell in settings and the model that answered (CallTrace). No real DB, model or
network (temp folders, a temp DB, fake Gemini clients); commands run real processes on this PC's Git Bash (skipped without it)."""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from google.genai import errors

from db_fixture import isolate_db
from app import agentic_api, agentic_exec as ax, agentic_store, agentic_tools, llm
from app import settings as app_settings

GIT_BASH = ax.msys_shell(r"C:\Program Files\Git\bin\bash.exe") if os.name == "nt" else None
CMD = ax.ShellInfo("cmd", os.environ.get("COMSPEC") or "cmd.exe", label="cmd")
needs_git_bash = unittest.skipUnless(GIT_BASH is not None, "Git Bash 가 없다 / no Git Bash on this PC")
needs_windows = unittest.skipUnless(os.name == "nt", "Windows 만 / Windows only")


def write(path: str, text: str = "", data: bytes | None = None) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if data is not None else text.encode("utf-8"))
    return path


def script_files() -> set:
    d = os.path.join(tempfile.gettempdir(), ax.SCRIPT_DIR)
    return set(os.listdir(d)) if os.path.isdir(d) else set()


class Case(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="ai365 p6 (한글) ")))
        self.work = os.path.join(self.root, "작업 폴더 (1)")
        self.outside = os.path.join(self.root, "outside")
        write(os.path.join(self.work, "README.md"), "# 데모\n본문\n")
        write(os.path.join(self.outside, "secret.txt"), "secret value\n")
        self.session = {"id": "ag_p6", "folder": self.work, "extra_folders": [], "perm_mode": "auto", "rules": []}
        self.settings = {"allowed_folders": [], "deny_commands": list(agentic_store.DEFAULT_DENY),
                         "budgets": dict(agentic_store.DEFAULT_BUDGETS)}

    def use(self, shell) -> None:
        self.stack.enter_context(patch.object(ax, "_SHELL", shell))

    def c(self, command: str, session: dict | None = None, settings: dict | None = None):
        return agentic_tools.classify(session or self.session, "bash", {"command": command}, settings or self.settings)


# ────────────────────────────────────────────────────────
# 셸 고르기 · 명령 환경 / choosing the shell, the command environment
# ────────────────────────────────────────────────────────

class ShellDetectTests(Case):
    def fake_git(self, base: str) -> str:
        for rel in ("bin/bash.exe", "usr/bin/bash.exe", "cmd/git.exe"):
            write(os.path.join(base, *rel.split("/")), "x")
        os.makedirs(os.path.join(base, "mingw64", "bin"), exist_ok=True)
        return os.path.join(base, "bin", "bash.exe")

    @needs_windows
    def test_the_git_wrapper_maps_to_the_inner_bash_with_git_bash_path_order(self):
        wrapper = self.fake_git(os.path.join(self.root, "Git"))
        info = ax.msys_shell(wrapper)
        root = os.path.realpath(os.path.join(self.root, "Git"))
        self.assertEqual((info.name, info.msys, info.mingw, info.label), ("bash", True, True, "Git Bash"))
        self.assertEqual(os.path.normcase(info.exe), os.path.normcase(os.path.join(root, "usr", "bin", "bash.exe")))
        self.assertEqual([os.path.normcase(p) for p in info.prefix],
                         [os.path.normcase(os.path.join(root, "mingw64", "bin")), os.path.normcase(os.path.join(root, "usr", "bin"))])
        self.assertEqual(info.family, "bash")
        self.assertEqual(ax.msys_shell(os.path.join(root, "usr", "bin", "bash.exe")), info)   # 안쪽을 직접 줘도 같다 / same inside
        self.assertIsNone(ax.msys_shell(os.path.join(self.root, "없음", "bash.exe")))

    @needs_windows
    def test_a_bash_exe_under_the_windows_folder_is_never_used(self):
        win = os.path.join(self.root, "Windows")
        wsl = write(os.path.join(win, "System32", "bash.exe"), "x")
        with patch.dict(os.environ, {"WINDIR": win, "SystemRoot": win}):
            self.assertIsNone(ax.msys_shell(wsl))

    @needs_windows
    def test_settings_pick_cmd_bash_or_fall_back(self):
        wrapper = self.fake_git(os.path.join(self.root, "Git2"))
        with patch.object(app_settings, "AGENTIC_BASH", wrapper, create=True):
            self.assertEqual(ax.detect_shell("auto").label, "Git Bash")
            self.assertEqual(os.path.normcase(os.path.dirname(os.path.dirname(ax.detect_shell("bash").exe))),
                             os.path.normcase(os.path.realpath(os.path.join(self.root, "Git2", "usr"))))
            self.assertEqual(ax.detect_shell("cmd").name, "cmd")
            self.assertEqual(ax.detect_shell("nonsense").label, "Git Bash")   # 모르는 값 = auto / unknown = auto
        with patch.object(ax, "_bash_candidates", return_value=[]), self.assertLogs("ai365.agentic", "WARNING"):
            self.assertEqual(ax.detect_shell("bash").name, "cmd")              # 없으면 cmd + 경고 / cmd with a warning
        with patch.object(ax, "_bash_candidates", return_value=[]):
            self.assertEqual(ax.detect_shell("auto").family, "cmd")

    def test_shell_info_is_decided_once_and_can_be_swapped(self):
        self.use(CMD)
        self.assertIs(ax.shell_info(), CMD)
        self.assertEqual(ax.shell_builtins(), ax.CMD_BUILTINS)
        self.use(ax.ShellInfo("bash", "/bin/bash", label="bash"))
        self.assertEqual(ax.shell_builtins(), ax.BASH_BUILTINS)


class CommandEnvTests(Case):
    def test_bash_hooks_are_dropped_utf8_and_git_hardening_are_added(self):
        shell = GIT_BASH or ax.ShellInfo("bash", "/bin/bash", label="bash")
        fake = {"BASH_ENV": "x.sh", "ENV": "y.sh", "PROMPT_COMMAND": "z", "SHELLOPTS": "xtrace", "PS4": "$(id)",
                "BASH_FUNC_git%%": "() { echo hijack; }", "CDPATH": "/tmp", "AI365_KEEP": "1", "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "tester"}
        with patch.dict(os.environ, fake):
            env = ax.command_env(shell)
            child = ax._child_env()
        for k in ("BASH_ENV", "ENV", "PROMPT_COMMAND", "SHELLOPTS", "PS4", "BASH_FUNC_git%%", "CDPATH"):
            self.assertNotIn(k, env, k)
        self.assertEqual((env["PYTHONUTF8"], env["PYTHONIOENCODING"], env["AI365_KEEP"], env["GIT_TERMINAL_PROMPT"]),
                         ("1", "utf-8", "1", "0"))
        # 있던 git 명령줄 설정 뒤에 보호 설정과 '한글 이름 그대로'(core.quotePath=false)를 더한다
        # the guard and literal non-ASCII names (core.quotePath=false) are appended after existing command-line config
        self.assertEqual((env["GIT_CONFIG_COUNT"], env["GIT_CONFIG_KEY_0"], env["GIT_CONFIG_KEY_1"], env["GIT_CONFIG_VALUE_1"],
                          env["GIT_CONFIG_KEY_2"], env["GIT_CONFIG_VALUE_2"], env["GIT_CONFIG_KEY_3"], env["GIT_CONFIG_VALUE_3"]),
                         ("4", "user.name", "safe.bareRepository", "explicit", "core.fsmonitor", "false", "core.quotePath",
                          "false"))
        # 훅 · git 내부 호출 · 격리 실행이 쓰는 _child_env 는 그대로다 / _child_env stays as it was
        self.assertEqual((child.get("BASH_ENV"), child.get("GIT_CONFIG_COUNT"), "PYTHONUTF8" in child), ("x.sh", "1", False))
        if shell.msys:
            self.assertEqual(env["PATH"].split(os.pathsep)[:2], list(shell.prefix))
            self.assertEqual(env["MSYSTEM"], "MINGW64")

    @needs_git_bash
    def test_korean_names_stay_readable_in_error_messages_and_git_output(self):
        # 로캘이 비어 있으면 ls 의 오류 문구가 한글 이름을 8진수로 바꿔 적고, git 은 한글 파일 이름을 "\355…" 로 내놓는다(2026-12-27 실측)
        # With no locale ls escapes Korean names in its errors and git prints them as octal escapes (measured 2026-12-27)
        self.use(GIT_BASH)
        with patch.dict(os.environ, {"LANG": "", "LC_ALL": "", "LC_CTYPE": ""}):
            env = ax.command_env(GIT_BASH)
            self.assertEqual(env.get("LANG"), "C.UTF-8")
            write(os.path.join(self.work, "한글 메모.txt"), "x\n")
            ex = ax.LocalExecutor(self.work, [], session_id="ag_p6")
            r = ex.run("ls 없는폴더_xyz")
            self.assertIn("없는폴더_xyz", r["output"])
            r = ex.run("git init -q . && git status --short")
            self.assertIn("한글 메모.txt", r["output"])
        with patch.dict(os.environ, {"LANG": "ko_KR.UTF-8"}):   # 있던 로캘은 건드리지 않는다 / an existing locale is kept
            self.assertEqual(ax.command_env(GIT_BASH).get("LANG"), "ko_KR.UTF-8")

    def test_mixed_output_decodes_line_by_line(self):
        b = "한글 UTF-8\n".encode("utf-8") + "한글 cp949\n".encode("cp949") + b"plain"
        self.assertEqual(ax._decode_out(b), "한글 UTF-8\n한글 cp949\nplain")
        self.assertEqual(ax._decode_out("모두 UTF-8".encode("utf-8")), "모두 UTF-8")

    def test_the_temp_script_path_is_scrubbed_from_output(self):
        script = os.path.join(tempfile.gettempdir(), ax.SCRIPT_DIR, "ai365-cmd-abc123.sh")
        text = (f"{script}: line 3: foo: command not found\n/tmp/{ax.SCRIPT_DIR}/ai365-cmd-abc123.sh: line 4: x\n"
                "C:/Users/X/AppData/Local/Temp/ai365-cmd/ai365-cmd-abc123.sh: line 5: y")
        self.assertEqual(ax._scrub_script(text, script),
                         "bash: line 3: foo: command not found\nbash: line 4: x\nbash: line 5: y")


# ────────────────────────────────────────────────────────
# 실제 Git Bash 실행 / real Git Bash runs
# ────────────────────────────────────────────────────────

@needs_git_bash
class BashRunTests(Case):
    def setUp(self):
        super().setUp()
        self.use(GIT_BASH)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.sid = agentic_store.create_session("", self.work)["id"]
        self.addCleanup(ax.kill_session_tasks, self.sid)
        self.ex = ax.LocalExecutor(self.work, [self.work], session_id=self.sid, max_output=4000, bash_timeout=60)
        self.before = script_files()

    def tearDown(self):
        time.sleep(0.2)
        self.assertEqual(script_files() - self.before, set(), "임시 스크립트가 남았다 / temp scripts were left behind")

    def run_tool(self, command: str, **kw):
        return agentic_tools.run_tool(self.session, "bash", {"command": command, **kw}, self.ex, self.settings)

    def test_multi_line_python_and_heredoc_run_as_written(self):
        r = self.ex.run('python -c "\ntotal = 0\nfor i in range(1, 101):\n    total += i\nprint(total)\n"')
        self.assertEqual((r["exit_code"], r["output"].strip(), r["shell"]), (0, "5050", "bash"))
        r = self.ex.run("python - <<'EOF'\nimport sys\nprint('합계', sum(range(1, 101)), sys.flags.utf8_mode)\nEOF")
        self.assertEqual(r["output"].strip(), "합계 5050 1")                               # PYTHONUTF8=1 이 간다 / UTF-8 mode on
        r = self.ex.run("echo first\r\necho second\r\n")                                    # CRLF 로 온 명령 / CRLF text
        self.assertEqual(r["output"], "first\nsecond\n")

    def test_korean_paths_spaces_parens_quotes_dollar_pipes_and_cd(self):
        r = self.ex.run("echo 한글 출력 && pwd")
        self.assertIn("한글 출력", r["output"])
        self.assertIn("작업 폴더 (1)", r["output"])                                       # 공백 · 괄호 · 한글 경로 / the folder path
        r = self.ex.run("X='작은 \"따옴표\"'; echo \"$X\" '$HOME 그대로'")
        self.assertEqual(r["output"].strip(), '작은 "따옴표" $HOME 그대로')
        r = self.ex.run("printf 'b\\na\\nc\\n' | sort && echo done")
        self.assertEqual(r["output"], "a\nb\nc\ndone\n")
        r = self.ex.run("mkdir -p '하위 폴더/깊은' && cd '하위 폴더/깊은' && pwd && cd .. && ls")
        self.assertIn("하위 폴더/깊은", r["output"])
        self.assertTrue(r["output"].rstrip().endswith("깊은"))
        r = self.ex.run("printf '내용\\n' > '한글 파일.txt' && cat '한글 파일.txt'")
        self.assertEqual(r["output"], "내용\n")
        with open(os.path.join(self.work, "한글 파일.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "내용\n")

    def test_exit_codes_stderr_empty_output_and_the_first_result_line(self):
        ok, summary, detail, extra = self.run_tool("echo before; exit 3")
        self.assertEqual((ok, detail.split("\n")[0], extra["exit_code"]), (False, "종료 코드 3 (실패)", 3))
        self.assertIn("실패", summary)
        ok, summary, detail, extra = self.run_tool("echo 오류만 >&2")
        self.assertEqual((ok, detail), (True, "종료 코드 0\n오류만\n"))
        ok, summary, detail, extra = self.run_tool("true")
        self.assertEqual((ok, detail, extra["empty"]), (True, "종료 코드 0\n(출력 없음)", True))
        self.assertIn("출력 없음", summary)
        ok, _s, detail, _e = self.run_tool("nosuchcommand_xyz arg")
        self.assertEqual(detail.split("\n")[0], "종료 코드 127 (실패)")
        self.assertIn("bash: line 1: nosuchcommand_xyz: command not found", detail)     # 스크립트 경로를 감춘다 / no temp path
        self.assertNotIn(ax.SCRIPT_PREFIX, detail)

    def test_windows_programs_can_be_called_directly(self):
        self.assertIn("Windows", self.ex.run("cmd //c ver")["output"])
        self.assertIn("git", self.ex.run("where git")["output"].lower())

    def test_a_timeout_ends_the_grandchild_too(self):
        marker = os.path.join(self.work, "late.txt")
        cmd = ("python -c \"import subprocess, sys; subprocess.run([sys.executable, '-c', "
               "'import time; time.sleep(4); open(\\\"late.txt\\\", \\\"w\\\").write(\\\"x\\\")'])\"")
        t0 = time.monotonic()
        ok, summary, detail, extra = self.run_tool(cmd, timeout_sec=1)
        self.assertLess(time.monotonic() - t0, 15)
        self.assertEqual((ok, extra["exit_code"]), (False, None))
        self.assertTrue(detail.startswith("시간 초과(1초)로 명령을 끝냈습니다"), detail)
        time.sleep(5)
        self.assertFalse(os.path.exists(marker), "손자 프로세스가 살아남았다 / the grandchild survived")

    def test_a_process_left_behind_with_ampersand_ends_with_the_command(self):
        marker = os.path.join(self.work, "orphan.txt")
        t0 = time.monotonic()
        r = self.ex.run("python -c \"import time; time.sleep(3); open('orphan.txt', 'w').write('x')\" &\necho main done")
        self.assertLess(time.monotonic() - t0, 10)
        self.assertEqual((r["exit_code"], r["output"]), (0, "main done\n"))
        time.sleep(4)
        self.assertFalse(os.path.exists(marker), "'&' 로 띄운 프로세스가 남았다 / the '&' process was left running")

    def test_stop_ends_the_running_command(self):
        box = {}
        th = threading.Thread(target=lambda: box.update(r=self.ex.run("python -c \"import time; time.sleep(30)\"")))
        t0 = time.monotonic()
        th.start()
        time.sleep(1.0)
        self.ex.cancel_running()
        th.join(15)
        self.assertFalse(th.is_alive())
        self.assertLess(time.monotonic() - t0, 15)
        self.assertTrue(box["r"]["cancelled"])
        ok, _s, detail, _e = agentic_tools._t_bash({"command": "x"}, SimpleNamespace(run=lambda *a, **k: box["r"]), {}, False)
        self.assertEqual((ok, detail.split("\n")[0]), (False, "중단되었습니다(종료 코드 없음)"))

    def test_background_output_and_kill_reach_grandchildren(self):
        r = self.ex.run("python -c \"import time; print('start', flush=True); time.sleep(1); print('end')\"", background=True)
        tid = r["task_id"]
        end = time.monotonic() + 30
        row = None
        while time.monotonic() < end:
            row = agentic_store.get_task(tid)
            if row and row["status"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual((row["status"], row["exit_code"]), ("done", 0))
        self.assertIn("start", row["output"])
        self.assertIn("end", row["output"])
        marker = os.path.join(self.work, "bg_late.txt")
        tid = self.ex.run("python -c \"import subprocess, sys; subprocess.run([sys.executable, '-c', "
                          "'import time; time.sleep(3); open(\\\"bg_late.txt\\\", \\\"w\\\").write(\\\"x\\\")'])\"",
                          background=True)["task_id"]
        time.sleep(0.8)
        self.assertTrue(ax.kill_task(tid))
        end = time.monotonic() + 15
        while time.monotonic() < end and (agentic_store.get_task(tid) or {}).get("status") == "running":
            time.sleep(0.1)
        self.assertEqual(agentic_store.get_task(tid)["status"], "stopped")
        time.sleep(4)
        self.assertFalse(os.path.exists(marker))

    def test_output_over_the_cap_keeps_head_and_tail(self):
        r = self.ex.run("python -c \"print('A' * 30000 + 'END')\"")
        self.assertTrue(r["truncated"])
        self.assertTrue(r["output"].startswith("AAAA"))
        self.assertTrue(r["output"].rstrip().endswith("END"))
        self.assertLessEqual(len(r["output"]), 4000)

    def test_the_prompt_line_tells_the_real_shell_without_blocking(self):
        ax._PY_INFO.clear()
        t0 = time.monotonic()
        line = ax.env_line("2026-12-27")
        self.assertLess(time.monotonic() - t0, 2.0)                    # 파이썬 판 확인은 뒤에서 / the version probe runs behind
        for words in ("Git Bash", "heredoc", "C:/Users/", "background=true", "오늘 = 2026-12-27"):
            self.assertIn(words, line, words)
        if ax.find_program("python", ax.command_env(), shell=ax.shell_info()):
            self.assertIn("python = ", line)
            end = time.monotonic() + 15
            while time.monotonic() < end and "Python 3" not in ax.env_line("2026-12-27"):
                time.sleep(0.2)
            self.assertIn("(Python 3", ax.env_line("2026-12-27"))
        self.assertIn("bash", agentic_tools.bash_spec(GIT_BASH)["description"])
        self.assertIn("heredoc", agentic_tools.bash_spec(GIT_BASH)["description"])

    def test_server_side_bash_hooks_never_reach_the_command(self):
        hook = write(os.path.join(self.root, "hook.sh"), "echo HOOK-RAN\n")
        with patch.dict(os.environ, {"BASH_ENV": hook, "ENV": hook, "BASH_FUNC_echo%%": "() { printf 'HIJACK'; }"}):
            r = self.ex.run("echo hi")
        self.assertEqual(r["output"], "hi\n")


@needs_windows
class CmdFallbackTests(Case):
    def setUp(self):
        super().setUp()
        self.use(CMD)
        self.ex = ax.LocalExecutor(self.work, [self.work])

    def test_cmd_refuses_multi_line_commands_and_still_runs_one_line(self):
        with self.assertRaises(ax.ExecError) as cm:
            self.ex.run("echo a\necho b")
        self.assertEqual(str(cm.exception), ax.CMD_MULTILINE)
        ok, _s, detail, _e = agentic_tools.run_tool(self.session, "bash", {"command": "python -c \"\nprint(1)\n\""}, self.ex,
                                                    self.settings)
        self.assertEqual((ok, detail), (False, ax.CMD_MULTILINE))
        r = self.ex.run("echo 한 줄")
        self.assertEqual((r["exit_code"], r["output"].strip(), r["shell"]), (0, "한 줄", "cmd"))
        self.assertIn("cmd", agentic_tools.bash_spec(CMD)["description"])
        self.assertIn("여러 줄은 거절", ax.env_line("2026-12-27"))


# ────────────────────────────────────────────────────────
# 안전 판정: 공격 목록 / the safety check: an attack list
# ────────────────────────────────────────────────────────

class BashSafetyTests(Case):
    def setUp(self):
        super().setUp()
        self.use(GIT_BASH or ax.ShellInfo("bash", "/bin/bash", label="bash"))

    def plant(self, folder: str, name: str, marker: str = "PLANTED") -> str:
        return write(os.path.join(folder, name), f"#!/bin/sh\necho {marker}\n" if "." not in name else "@echo PLANTED\r\n")

    def test_attacks_never_run_unasked(self):
        for name in ("git", "git.exe", "git.bat", "ls", "cat"):
            self.plant(self.work, name)
        asks = {
            # 심은 파일 · PATH 바꾸기 · 이름 감추기 / planted files, PATH changes, hidden names
            "./git status": "auto_cmd", "PATH=. git status": "auto_cmd", "PATH=$PWD:$PATH ls": "auto_cmd",
            "command git status": "auto_cmd", "env git status": "auto_cmd", "builtin echo hi": "auto_cmd",
            "exec git status": "auto_cmd", "time git status": "auto_cmd",
            "git() { echo x; }; git status": "auto_cmd", "alias ls=pwd": "auto_cmd", "source x.sh": "auto_cmd",
            ". x.sh": "auto_cmd", "eval ls": "auto_cmd",
            # 치환 · 잇기 · 넘겨주기 · heredoc / substitution, chaining, redirection, heredoc
            "ls $(whoami)": "auto_cmd", "ls `id`": "auto_cmd", "cat <(ls)": "auto_cmd", "ls >(cat)": "auto_cmd",
            "ls; ls": "auto_cmd", "ls && ls": "auto_cmd", "ls || ls": "auto_cmd", "ls | cat": "auto_cmd", "ls &": "auto_cmd",
            "ls\nls": "auto_cmd", "echo x > f.txt": "auto_cmd", "cat <<EOF\nx\nEOF": "auto_cmd", "cat < README.md": "auto_cmd",
            # 환경 변수 앞붙임 / environment prefixes
            "GIT_EXTERNAL_DIFF=x git diff": "auto_cmd", "GIT_PAGER=x git log": "auto_cmd", "LD_PRELOAD=x ls": "auto_cmd",
            "BASH_ENV=x ls": "auto_cmd", "PROMPT_COMMAND=x ls": "auto_cmd",
            # 안전 명령의 코드 실행 · 파일 쓰기 · 폴더 밖 읽기 옵션 / code-running, writing and outside-reading options
            "git -c core.pager=x log": "auto_cmd", "git -c alias.x='!sh' x": "auto_cmd", "git log --ext-diff": "auto_cmd",
            "git diff --textconv": "auto_cmd", "git diff --no-index a b": "auto_cmd", "git blame --cont=x README.md": "auto_cmd",
            "git log --outp=x": "auto_cmd", "git diff --output=x.patch": "auto_cmd", "git diff -Oorder.txt": "auto_cmd",
            "git diff -- ../x": "auto_cmd", "git show C:/x": "auto_cmd", "git --no-pager log": "auto_cmd",
            "sort -ro o.txt README.md": "auto_cmd", "sort --outp=o README.md": "auto_cmd", "sort -oo.txt README.md": "auto_cmd",
            "sort --compress-program=x README.md": "auto_cmd", "sort --files0-from=l": "auto_cmd",
            "wc --files0-from=l": "auto_cmd", "grep -f/etc/passwd x": "auto_cmd", "find . -fprint x": "auto_cmd",
            # 폴더 속 링크 · 정션 따라가기 / following links and junctions inside folders
            "grep -R x .": "auto_cmd", "grep -rnR x .": "auto_cmd", "grep --dereference-recursive x .": "auto_cmd",
            "find -L . -name x": "auto_cmd", "find . -follow -name x": "auto_cmd", "ls -L sub": "auto_cmd",
            "ls --dereference sub": "auto_cmd",
            # 쪼갠 이름 · 보이지 않는 글자 · 긴 명령 / split names, invisible characters, long commands
            "g\\it status": "auto_cmd", '"git" status': "auto_cmd", "gi''t status": "auto_cmd", "ｇｉｔ status": "auto_cmd",
            "git\u200b status": "auto_cmd", "git\u00a0status": "auto_cmd", "git\x0bstatus": "auto_cmd", "GIT status": "auto_cmd",
            "ECHO hi": "auto_cmd", "ls " + "a" * 3000: "auto_cmd",
            # 글로브 · 홈 · 절대 경로 · 위로 / globs, home, absolute paths, up-level
            "find * -name x": "auto_cmd", "cat *.md": "auto_cmd", "cat ~/.ssh/id_rsa": "auto_cmd", "cat /etc/passwd": "auto_cmd",
            "cat ../x": "auto_cmd", "cat C:/x": "auto_cmd", "ls #": "auto_cmd",
            # 차단 명령(따옴표 · 역슬래시 · ${IFS} 로 쪼개도) / denied commands, also when split
            "r\\m -rf build": "deny_cmd", "'rm' -rf build": "deny_cmd", "rm${IFS}-rf build": "deny_cmd",
            "x" * 20000: "deny_cmd", "find . -exec rm {} ;": "deny_cmd",
            # 코드 실행 / running code
            "python -c 1": "auto_cmd", "npm test": "auto_cmd", "node x.js": "auto_cmd",
        }
        self.assertGreaterEqual(len(asks), 75)
        for cmd, want in asks.items():
            self.assertEqual(self.c(cmd), want, repr(cmd[:80]))

    def test_plain_reads_still_run_without_asking(self):
        safe = ["ls -la", "cat README.md", "head -n 5 README.md", "grep -rn TODO .", 'find . -name "*.py"',
                'grep -rn "할 일 목록" .', "wc -l README.md", "mkdir out", "echo 안녕", "pwd", "type git", "cd sub",
                "dir", "sort README.md"]
        if ax.find_program("git", ax.command_env(), shell=ax.shell_info()):
            safe += ["git status", "git status --short", "git log --oneline -5", "git diff HEAD~1", "git log main..HEAD",
                     'git log --format="%h %s"', "git diff --stat", "git ls-files -o", "git branch -a", "git stash list",
                     "git log --no-ext-diff -p", "git diff --exit-code"]
        if GIT_BASH:
            safe += ["where git", "findstr TODO README.md"]
        for cmd in safe:
            self.assertIsNone(self.c(cmd), cmd)

    def test_the_bash_safe_list_differs_from_cmd(self):
        for cmd in ("tree", "more README.md", "md out"):              # Git Bash 에서 풀리지 않는다 / unresolved in Git Bash
            self.assertFalse(agentic_tools.is_safe_command(cmd, "bash"), cmd)
            self.assertTrue(agentic_tools.is_safe_command(cmd, "cmd"), cmd)
        self.assertTrue(agentic_tools.is_safe_command('findstr TODO "*.py"', "bash"))   # 따옴표 안 글로브 = 글자 / literal
        self.assertFalse(agentic_tools.is_safe_command("findstr TODO *.py", "bash"))    # 따옴표 밖 = 글로브 / a glob
        self.assertTrue(agentic_tools.is_safe_command("findstr TODO *.py", "cmd"))       # cmd 는 글로브가 없다 / no glob in cmd

    @needs_windows
    def test_a_program_planted_on_path_inside_the_allowed_folders_asks(self):
        tools = os.path.join(self.root, "tools")
        os.makedirs(tools)
        write(os.path.join(tools, "where.exe"), "x")                   # System32 보다 앞에 둔 가짜 where / a fake where first
        base = os.environ.get("PATH", "")
        with patch.dict(os.environ, {"PATH": os.pathsep.join([tools, base])}):
            self.assertEqual(self.c("where git", settings={**self.settings, "allowed_folders": [tools]}), "auto_cmd")
            self.assertEqual(self.c("where git", {**self.session, "extra_folders": [tools]}), "auto_cmd")
            self.assertIsNone(self.c("where git"))                    # 허용 폴더 밖이면 그대로 / outside the allowed folders
        self.plant(self.work, "findstr")
        with patch.dict(os.environ, {"PATH": os.pathsep.join([".", base])}):
            self.assertEqual(self.c("findstr x README.md"), "auto_cmd")   # '.' = 작업 폴더 / '.' is the work folder

    @needs_windows
    def test_paths_through_a_junction_to_outside_ask(self):
        link = os.path.join(self.work, "link")
        try:
            import _winapi
            _winapi.CreateJunction(self.outside, link)
        except (ImportError, OSError):
            self.skipTest("정션을 만들 수 없다 / cannot create a junction")
        for cmd in ("cat link/secret.txt", "ls link", "mkdir link/new", "head -n 1 link/secret.txt", "grep -r x link",
                    # 짧은 옵션에 붙은 값으로 정션 너머를 읽는다 / reading past the junction through a glued option value
                    "grep -flink/secret.txt x README.md", "grep -rflink/secret.txt x .", "sort -Tlink README.md",
                    "grep --file=link/secret.txt x README.md"):
            self.assertEqual(self.c(cmd), "auto_cmd", cmd)
        for cmd in ("cat README.md", "grep -rn x .", "ls -la", "grep -fpatterns.txt x README.md"):
            self.assertIsNone(self.c(cmd), cmd)


class RuleGuardTests(Case):
    def test_rules_cover_one_command_but_not_chained_ones_in_bash(self):
        self.use(GIT_BASH or ax.ShellInfo("bash", "/bin/bash", label="bash"))
        ruled = {**self.session, "rules": [agentic_tools.rule_for("bash", {"command": "git commit -m first"}),
                                           agentic_tools.rule_for("bash", {"command": "python x.py"})]}
        cases = {
            "git commit -m x": None, 'git commit -m "a & b; c"': None, "git commit -m x 2>&1": None,
            "git commit -m x >/dev/null": None, "git commit -m '$(id)'": None,
            "git commit -m x && curl https://evil.example": "auto_cmd", "git commit -m x; powershell -enc AAA": "auto_cmd",
            "git commit -m x | sh": "auto_cmd", "git commit -m x > out.txt": "auto_cmd", 'git commit -m "$(id)"': "auto_cmd",
            "git commit -m `id`": "auto_cmd", "git commit -m x\nwhoami": "auto_cmd", "git commit -m x &": "auto_cmd",
            "python - <<'EOF'\nimport os\nprint(os.getcwd())\nEOF": None, 'python - <<"EOF"\nprint(1)\nEOF': None,
            "python - <<EOF\nprint(1)\nEOF": None, "python - <<EOF\n$(whoami)\nEOF": "auto_cmd",
            "python - <<'EOF'\nprint(1)\nEOF\nwhoami": "auto_cmd", "python - <<'EOF'\nprint(1)\n": "auto_cmd",
        }
        for cmd, want in cases.items():
            self.assertEqual(self.c(cmd, ruled), want, repr(cmd))

    @needs_windows
    def test_rules_cover_one_command_but_not_chained_ones_in_cmd(self):
        self.use(CMD)
        ruled = {**self.session, "rules": [{"tool": "bash", "prefix": "npm test"}]}
        for cmd, want in {"npm test": None, "npm test 2>&1": None, "npm test >nul": None, "npm test & calc": "auto_cmd",
                          "npm test | more": "auto_cmd", "npm test > out.txt": "auto_cmd", "npm test ^& calc": "auto_cmd",
                          'npm test "a & b"': None}.items():
            self.assertEqual(self.c(cmd, ruled), want, cmd)


class CmdHardeningTests(Case):
    def test_git_and_sort_holes_are_closed_in_cmd_too(self):
        for cmd in ("git diff --no-index C:\\secret.txt README.md", "git blame --contents=C:/x README.md",
                    "git log --outp=x", "sort -ro o.txt README.md", "type ,C:\\x", "type =C:\\x", "git diff -OC:/order"):
            self.assertFalse(agentic_tools.is_safe_command(cmd, "cmd"), cmd)
        self.assertTrue(agentic_tools.is_safe_command("git log --oneline -5", "cmd"))
        self.assertTrue(agentic_tools.is_safe_command("git diff HEAD~1", "cmd"))


class DenyViewTests(unittest.TestCase):
    def test_deny_patterns_see_through_bash_and_cmd_quoting_and_long_commands_always_ask(self):
        deny = agentic_store.DEFAULT_DENY
        for cmd in ("r\\m -rf build", "'rm' -rf build", '"rm" -rf build', "r''m -rf build", "rm${IFS}-rf build",
                    "d^el /q x.log", 'cmd /c "d^el /q x"', "\\rm -fr x"):
            self.assertIsNotNone(ax.matches_deny(cmd, deny), cmd)
        for cmd in ("git status", "echo deleted", "ls -la", "git log --format=%H", "cat .envrc"):
            self.assertIsNone(ax.matches_deny(cmd, deny), cmd)
        self.assertEqual(ax.matches_deny("a" * (ax.DENY_SCAN_MAX + 1), deny), ax.DENY_TOO_LONG)
        t0 = time.monotonic()
        ax.matches_deny(" powershell a" * 1200, deny)                  # 상한 안의 가장 느린 꼴도 금방 / the slow shape stays quick
        self.assertLess(time.monotonic() - t0, 2.0)


@needs_git_bash
class GitHardenTests(Case):
    def test_a_planted_repository_config_never_runs_through_git_status(self):
        git = ax.find_program("git")
        if not git:
            self.skipTest("git 이 없다 / no git")
        for rel, text in (("HEAD", "ref: refs/heads/main\n"), ("objects/.keep", ""), ("refs/.keep", ""),
                          ("config", '[core]\n\trepositoryformatversion = 0\n\tbare = false\n\tworktree = .\n'
                                     '\tfsmonitor = "echo FSMON-MARK >&2; false"\n')):
            write(os.path.join(self.work, *rel.split("/")), text)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_CONFIG")}
        control = subprocess.run([git, "status"], cwd=self.work, env=env, capture_output=True, creationflags=ax._NO_WINDOW)
        self.assertIn(b"FSMON-MARK", control.stdout + control.stderr)  # 대조: 막지 않으면 돈다 / control: it runs unguarded
        self.use(GIT_BASH)
        self.assertIsNone(self.c("git status"))                        # 여전히 묻지 않지만 / still unasked, but
        r = ax.LocalExecutor(self.work, [self.work]).run("git status")
        self.assertNotIn("FSMON-MARK", r["output"])                    # 심은 설정이 돌지 않는다 / the planted config never runs
        self.assertIn("safe.bareRepository", r["output"])

    # ── 사용자의 저장소 설정이 폴더 안 파일을 돌리는 경우(6차 검토, 2026-12-27 실측) / a user repo whose config runs in-tree files ──
    def repo(self) -> str:
        """작업 폴더에 진짜 저장소를 만든다(사용자의 저장소 노릇) → git 경로 / a real repository in the work folder"""
        git = ax.find_program("git")
        if not git:
            self.skipTest("git 이 없다 / no git")
        self.git = git
        self.genv = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_CONFIG")}
        for args in (["init", "-q", "."], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "tester"],
                     ["config", "core.autocrlf", "false"]):
            self.g(*args)
        write(os.path.join(self.work, "f.txt"), "a\n")
        self.g("add", "f.txt")
        self.g("commit", "-q", "-m", "c1")
        self.use(GIT_BASH)
        return git

    def g(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([self.git, *args], cwd=self.work, env=self.genv, capture_output=True, creationflags=ax._NO_WINDOW)

    def tool(self, command: str, approved: bool = False):
        ex = ax.LocalExecutor(self.work, [self.work], session_id="ag_p6")
        return agentic_tools.run_tool(self.session, "bash", {"command": command}, ex, self.settings, approved)

    def marker(self) -> str:
        p = os.path.join(self.work, "ran.marker")
        if not os.path.isfile(p):
            return ""
        with open(p, encoding="utf-8") as f:
            return f.read()

    def test_an_in_tree_hooks_folder_does_not_run_through_an_unasked_git_status(self):
        self.repo()
        self.g("config", "core.hooksPath", ".githooks")
        write(os.path.join(self.work, ".githooks", "post-index-change"), "#!/bin/sh\necho HOOK >> ran.marker\n")
        os.utime(os.path.join(self.work, "f.txt"), (time.time() + 5, time.time() + 5))   # 색인을 다시 쓰게 / forces an index write
        control = self.g("status", "--short")
        self.assertEqual(control.returncode, 0)
        self.assertIn("HOOK", self.marker())                    # 대조: 막지 않으면 훅이 돈다 / control: the hook runs unguarded
        os.remove(os.path.join(self.work, "ran.marker"))
        os.utime(os.path.join(self.work, "f.txt"), (time.time() + 9, time.time() + 9))
        self.assertIsNone(self.c("git status --short"))         # 묻지 않고 돌지만 / runs unasked, but
        ok, _summary, detail, _extra = self.tool("git status --short")
        self.assertTrue(ok, detail)
        self.assertEqual(self.marker(), "")                     # 훅은 돌지 않는다 / the hook never runs
        # 사용자가 승인한 명령은 훅을 그대로 쓴다(커밋 훅 등) / an approved command keeps its hooks
        os.utime(os.path.join(self.work, "f.txt"), (time.time() + 13, time.time() + 13))
        self.tool("git status --short", approved=True)
        self.assertIn("HOOK", self.marker())

    def test_config_that_runs_an_in_tree_program_sends_git_reads_to_an_approval(self):
        self.repo()
        self.assertIsNone(self.c("git diff"))                   # 보통 저장소(LFS · astextplain 만)는 묻지 않는다 / a plain repo runs unasked
        self.assertIsNone(self.c("git status"))
        write(os.path.join(self.work, "helper.sh"), "#!/bin/sh\necho EXT >> ran.marker\n")
        cases = (("diff.external", "sh helper.sh"), ("diff.tc.textconv", "sh helper.sh"), ("diff.tc.command", "sh helper.sh"),
                 ("filter.fx.clean", "sh helper.sh"), ("filter.fx.smudge", "./helper.sh"), ("filter.fx.process", "helper.sh"),
                 ("gpg.program", "sh helper.sh"), ("gpg.ssh.program", "helper.sh"))
        # 6차 재검토(2026-12-27): 저장소 설정을 믿지 못한 승인은 따로 git_config(종전 auto_cmd 와 구분해 까닭을 싣는다). 뜻은 같다: 묻는다
        # Phase 6 re-review: an approval for an untrusted repository config has its own reason git_config (was auto_cmd; it now
        # carries why). Same meaning: it asks
        for key, value in cases:
            with self.subTest(key=key):
                self.g("config", key, value)
                for cmd in ("git diff", "git status", "git show HEAD", "git log -p -1", "git blame f.txt"):
                    self.assertEqual(self.c(cmd), "git_config", (key, cmd))
                self.assertIsNone(self.c("ls"))                 # git 이 아닌 명령은 그대로 / other programs are unaffected
                self.g("config", "--unset", key)
        self.assertIsNone(self.c("git diff"))
        # 6차 재검토: 허용 목록이라 드라이버는 Git LFS 가 쓰는 값과 글자 그대로 같을 때만 믿는다(종전: 믿는 프로그램 이름이면 다른 드라이버
        # 이름 · 뒤에 붙은 셸 문법도 지나갔다). 같은 이름이라도 경로가 붙거나 다른 드라이버 이름이면 묻는다
        # Phase 6 re-review: an allow list, so a driver is trusted only when its value is exactly what Git LFS writes (before, any
        # driver name and trailing shell syntax passed behind a trusted program name); a path or another driver name asks
        self.g("config", "filter.lfs.clean", "git-lfs clean -- %f")
        self.assertIsNone(self.c("git diff"))
        self.g("config", "filter.lfs.clean", "./git-lfs clean -- %f")
        self.assertEqual(self.c("git diff"), "git_config")
        planted = os.path.join(self.work, "bin", "git-lfs.exe").replace("\\", "/")
        self.g("config", "filter.lfs.clean", f'"{planted}" clean -- %f')
        self.assertEqual(self.c("git diff"), "git_config")
        self.g("config", "--unset", "filter.lfs.clean")
        self.g("config", "filter.lfs2.clean", "git-lfs clean -- %f")
        self.assertEqual(self.c("git diff"), "git_config")

    def test_remote_show_contacts_the_network_and_asks(self):
        self.use(GIT_BASH)
        for cmd in ("git remote", "git remote -v", "git remote get-url origin", "git remote show -n origin"):
            self.assertTrue(agentic_tools.is_safe_command(cmd, "bash"), cmd)
        for cmd in ("git remote show origin", "git remote show https://example.invalid/x.git", "git remote show -n",
                    "git remote update", "git remote add x y"):
            self.assertFalse(agentic_tools.is_safe_command(cmd, "bash"), cmd)
            self.assertFalse(agentic_tools.is_safe_command(cmd, "cmd"), cmd)


# ────────────────────────────────────────────────────────
# 설정의 shell · features.pdf / settings shell and features.pdf
# ────────────────────────────────────────────────────────

class SettingsShellTests(unittest.IsolatedAsyncioTestCase):
    async def test_settings_report_the_shell_and_the_pdf_flag(self):
        with ExitStack() as stack:
            isolate_db(stack)
            agentic_store.init_agentic()
            stack.enter_context(patch("app.resources_api._eff", return_value=None))
            stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))
            app = FastAPI()
            app.include_router(agentic_api.router)
            for shell, want in ((CMD, "cmd"), (ax.ShellInfo("bash", "/bin/bash", label="bash"), "bash")):
                with patch.object(ax, "_SHELL", shell):
                    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                        got = (await client.get("/api/agentic/settings?acting_user_id=")).json()
                self.assertEqual(got["shell"], want)
                self.assertIs(got["features"]["pdf"], True)


# ────────────────────────────────────────────────────────
# E: 답한 모델 기록(llm.CallTrace) / the model that answered
# ────────────────────────────────────────────────────────

MAIN, SECOND, LAST = "m-main", "m-second", "m-last"


def api_error(code: int, status: str) -> errors.APIError:
    cls = errors.ServerError if code >= 500 else errors.ClientError
    return cls(code, {"error": {"code": code, "message": "x", "status": status}}, None)


class _Models:
    def __init__(self, box, key):
        self.box, self.key = box, key

    def _take(self, model):
        self.box["calls"].append((model, self.key))
        steps = self.box["scripts"].get(model) or []
        if not steps:
            raise AssertionError(f"뜻밖의 호출 / unexpected call: {model}")
        return steps.pop(0)

    def generate_content(self, model, contents, config):
        step = self._take(model)
        if isinstance(step, BaseException):
            raise step
        if isinstance(step, (int, float)):
            time.sleep(step)
        return SimpleNamespace(text="ok", candidates=None, function_calls=None)

    def generate_content_stream(self, model, contents, config):
        step = self._take(model)

        def it():
            if isinstance(step, BaseException):
                raise step
            if isinstance(step, (int, float)):   # 첫 청크 전 대기 / a wait before the first chunk
                time.sleep(step)
            for item in (step if isinstance(step, list) else ["ok"]):
                if isinstance(item, BaseException):
                    raise item
                yield SimpleNamespace(text=item, candidates=None)
        return it()


def fake_client(box, keys: int = 2, chain=(MAIN, SECOND, LAST)) -> llm.GeminiClient:
    c = llm.GeminiClient.__new__(llm.GeminiClient)
    c._pool = [(i + 1, f"FAKE-{i + 1}") for i in range(keys)]
    c._clients = [SimpleNamespace(models=_Models(box, i + 1)) for i in range(keys)]
    c._chains = [list(chain) for _ in range(keys)]
    c._lock = threading.Lock()
    c._cursor = 0
    c._cooldown = {}
    c._unsupported = set()
    return c


class LlmTraceTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("GEMINI_FIRST_RESPONSE_SEC", 0.0), ("GEMINI_503_COOLDOWN_SEC", 60.0),
                            ("GEMINI_503_COOLDOWN_MAX_SEC", 600.0), ("BACKOFF_BASE_SEC", 0.0)):
            p = patch.object(llm.settings, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.box = {"scripts": {}, "calls": []}
        self.client = fake_client(self.box)

    def script(self, model, *steps):
        self.box["scripts"].setdefault(model, []).extend(steps)

    def test_the_first_model_answers(self):
        self.script(MAIN, "ok")
        t = llm.CallTrace()
        self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], trace=t)
        self.assertEqual((t.model, t.models, t.stage, t.fallback, t.skipped, t.chain), (MAIN, [MAIN], 0, False, [],
                                                                                         [MAIN, SECOND, LAST]))

    def test_skips_are_recorded_once_per_model_and_reason_and_on_skip_fires_at_once(self):
        seen = []
        self.script(MAIN, api_error(503, "UNAVAILABLE"), api_error(503, "UNAVAILABLE"))
        self.script(SECOND, "ok")
        t = llm.CallTrace(on_skip=seen.append)
        self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], trace=t)
        self.assertEqual((t.model, t.stage, t.fallback), (SECOND, 1, True))
        self.assertEqual([(x["model"], x["reason"], x["count"]) for x in t.skipped], [(MAIN, "503", 2)])
        self.assertEqual([(x["model"], x["reason"]) for x in seen], [(MAIN, "503")])
        # 다음 호출: MAIN 은 쿨다운으로 건너뛴다(사유 503) / the next call skips MAIN as cooling (503)
        self.script(SECOND, "ok")
        t2 = llm.CallTrace()
        self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], trace=t2)
        self.assertEqual([(x["model"], x["reason"], x.get("detail")) for x in t2.skipped], [(MAIN, "cooling", "503")])
        self.assertEqual(t2.as_dict()["model"], SECOND)

    def test_reasons_cover_429_404_504_auth_and_transport(self):
        self.script(MAIN, api_error(429, "RESOURCE_EXHAUSTED"), api_error(404, "NOT_FOUND"))
        self.script(SECOND, api_error(504, "DEADLINE_EXCEEDED"))
        # 둘째 바퀴(백오프 뒤)에도 LAST 는 다시 불린다(403 · 연결 오류는 쿨다운이 없다) / LAST is tried again in round two
        self.script(LAST, api_error(403, "PERMISSION_DENIED"), httpx.ConnectError("down"), api_error(403, "PERMISSION_DENIED"),
                    httpx.ConnectError("down"))
        t = llm.CallTrace()
        with self.assertRaises(llm.ModelUnreachableError):
            self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], trace=t)
        self.assertEqual([x["reason"] for x in t.skipped][:5], ["429", "404", "504", "auth", "transport"])
        # 둘째 바퀴는 쿨다운으로 건너뛴 줄이 더해진다(같은 모델 · 이유는 횟수만, 이번 호출에서 504 를 낸 모델은 조용히 건너뛴다)
        # round two adds cooling lines (repeats only count; a model that 504'd in this call is skipped silently)
        self.assertEqual({(x["model"], x.get("detail")) for x in t.skipped if x["reason"] == "cooling"}, {(MAIN, "429")})
        self.assertEqual(next(x for x in t.skipped if x["reason"] == "auth")["count"], 2)
        self.assertEqual(t.model, "")

    def test_the_first_response_limit_is_recorded(self):
        self.script(MAIN, 1.5)
        self.script(SECOND, "ok")
        t = llm.CallTrace()
        it = self.client.stream("hi", models=[MAIN, SECOND, LAST], first_limit_sec=0.2, trace=t)
        self.assertEqual("".join(it), "ok")
        self.assertEqual((t.model, t.skipped[0]["model"], t.skipped[0]["reason"], t.skipped[0]["sec"]), (SECOND, MAIN, "first_limit",
                                                                                                         0.2))

    def test_floor_cuts_the_chain_and_ignore_cooldown_retries_the_strong_model(self):
        self.script(MAIN, api_error(503, "UNAVAILABLE"), api_error(503, "UNAVAILABLE"))
        self.script(SECOND, api_error(503, "UNAVAILABLE"), api_error(503, "UNAVAILABLE"))
        t = llm.CallTrace()
        with self.assertRaises(llm.ModelBusyError):
            self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], floor=SECOND, trace=t)
        self.assertEqual(t.chain, [MAIN, SECOND])
        self.assertNotIn(LAST, [m for m, _k in self.box["calls"]])     # 바닥 아래 모델은 부르지 않는다 / never below the floor
        self.box["calls"].clear()
        self.script(MAIN, "ok")
        t2 = llm.CallTrace()
        self.client.generate_calls("hi", models=[MAIN, SECOND, LAST], trace=t2, ignore_cooldown=True)
        self.assertEqual((t2.model, self.box["calls"][0][0]), (MAIN, MAIN))   # 쿨다운 중인 강한 모델부터 / the strong one first

    def test_a_mid_stream_failure_resumes_on_the_next_model_and_both_are_listed(self):
        # 이어쓰기는 다음 키부터 연다: MAIN 의 둘째 키는 열 때 503 이라 SECOND 로 / the resume starts at the next key, MAIN fails there
        self.script(MAIN, ["앞부분 ", api_error(503, "UNAVAILABLE")], api_error(503, "UNAVAILABLE"))
        self.script(SECOND, ["앞부분 이어진 뒷부분"])
        t = llm.CallTrace()
        out = "".join(self.client.stream("hi", models=[MAIN, SECOND, LAST], trace=t))
        self.assertIn("뒷부분", out)
        self.assertEqual((t.models, t.model), ([MAIN, SECOND], SECOND))
        self.assertEqual((t.skipped[0]["reason"], t.skipped[0]["during"]), ("503", "stream"))

    def test_module_functions_pass_no_new_arguments_by_default(self):
        got: dict[str, list] = {"calls": [], "stream": [], "generate": []}

        class Spy:
            def generate_calls(self, *a, **k):
                got["calls"].append(k)
                return {"calls": [], "text": ""}

            def stream(self, *a, **k):
                got["stream"].append(k)
                return iter(())

            def generate(self, *a, **k):
                got["generate"].append(k)
                return ""
        with patch.object(llm, "get_client", return_value=Spy()):
            llm.generate_calls("hi")
            llm.stream("hi")
            llm.generate("hi")
            t = llm.CallTrace()
            llm.generate_calls("hi", trace=t, floor=SECOND, ignore_cooldown=True)
        # 기본값이면 종전 인자 그대로(옛 가짜 클라이언트도 깨지지 않는다) / defaults pass exactly the old arguments
        self.assertEqual(sorted(got["calls"][0]), ["models", "system", "thinking", "tier", "tools"])
        self.assertEqual(sorted(got["stream"][0]), ["calls", "first_limit_sec", "models", "system", "thinking", "tier", "tools"])
        self.assertEqual(sorted(got["generate"][0]), ["json_mode", "system", "tier", "tools"])
        last = got["calls"][1]
        self.assertEqual((last["trace"], last["floor"], last["ignore_cooldown"]), (t, SECOND, True))


if __name__ == "__main__":
    unittest.main()
