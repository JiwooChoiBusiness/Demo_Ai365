# -*- coding: utf-8 -*-
"""6차 재검토(2026-12-27): 승인 없이 도는 git 의 저장소 신뢰 판정(agentic_git.repo_trust)과 엄격한 실행 환경을 실제 git 으로 공격해 본다.
독립 검토의 우회 표 (a)~(e) · 서버가 스스로 부르는 git 의 두 경우 · 스스로 찾은 길(색인의 '..' · alternates · 정션 · core.unsetenvvars ·
.gitmodules 의 ignore · PATH · include)을 대조(막지 않은 git 은 표식을 남긴다)와 함께 재현하고, 보통 저장소(git init · 원격과 브랜치 · husky ·
Git LFS · 전역 textconv · Claude 작업 트리 설정 · 연결된 작업 트리 · 서브모듈)가 승인 없이 돌고 체크포인트가 되는지 본다. 전역 · 시스템
git 설정은 임시 파일로 막는다(GIT_CONFIG_GLOBAL · GIT_CONFIG_NOSYSTEM). 실 DB(러너 시험은 임시 DB) · 실제 모델 · 네트워크 없음.

Phase 6 re-review (2026-12-27): attacks the repository trust verdict (agentic_git.repo_trust) and the strict environment of
unapproved git with the real git. The independent review's bypass table (a)-(e), the two server-side git cases and paths
found here ('..' in the index, alternates, junctions, core.unsetenvvars, .gitmodules ignore, PATH, include) are reproduced with
a control (unguarded git leaves the marker); ordinary repositories (git init, a remote with branches, husky, Git LFS, a global
textconv, Claude's worktree config, linked worktrees, submodules) still run unasked and take checkpoints. Global and system
git config are replaced by temp files. No real DB (the runner tests use a temp DB), model or network."""
import asyncio
import hashlib
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from db_fixture import isolate_db
from app import agentic_exec as ax, agentic_git as ag, agentic_runner as runner, agentic_store, agentic_tools, llm

GIT = shutil.which("git")
GIT_BASH = ax.msys_shell(r"C:\Program Files\Git\bin\bash.exe") if os.name == "nt" else None
SHELL = GIT_BASH or (ax.ShellInfo("bash", "/bin/bash", label="bash") if os.name != "nt" else None)
needs_git = unittest.skipUnless(GIT and SHELL, "git · bash 가 없다 / no git or bash")


def write(path: str, text: str = "", data: bytes | None = None) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if data is not None else text.encode("utf-8"))
    return path


def read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _rmtree(path: str) -> None:
    def fix(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    shutil.rmtree(path, onexc=fix) if sys.version_info >= (3, 12) else shutil.rmtree(path, onerror=fix)


def msys(path: str) -> str:
    """C:\\a\\b → /c/a/b (Git Bash 꼴) / the Git Bash form of a Windows path"""
    p = path.replace("\\", "/")
    return f"/{p[0].lower()}{p[2:]}" if len(p) > 1 and p[1] == ":" else p


def junction(target: str, link: str) -> bool:
    try:
        import _winapi
        _winapi.CreateJunction(target, link)
        return True
    except (ImportError, OSError):
        return False


@needs_git
class TrustCase(unittest.TestCase):
    """임시 폴더(한글 · 공백) 안 작업 폴더 + 바깥 폴더, 전역 · 시스템 설정은 임시 파일, 셸은 Git Bash
    A work folder and an outside folder in a temp root (Korean, spaces), temp global and system config, Git Bash as the shell"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="ai365 trust (한글) "))
        self.addCleanup(_rmtree, self.root)
        self.work = os.path.join(self.root, "작업 폴더 (1)")
        self.outside = os.path.join(self.root, "outside")
        os.makedirs(self.work)
        os.makedirs(self.outside)
        self.gcfg = write(os.path.join(self.root, "global.gitconfig"), "")
        self.stack.enter_context(patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": self.gcfg, "GIT_CONFIG_NOSYSTEM": "1"}))
        self.stack.enter_context(patch.object(ax, "_SHELL", SHELL))
        self.session = {"id": "ag_trust", "folder": self.work, "extra_folders": [], "perm_mode": "auto", "rules": []}
        self.settings = {"allowed_folders": [], "deny_commands": list(agentic_store.DEFAULT_DENY),
                         "budgets": dict(agentic_store.DEFAULT_BUDGETS)}
        # 대조용 환경: 이 서버의 보호 설정이 하나도 없는 git / the control env: git with none of this server's guards
        self.genv = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY",
                                                                                         "GIT_CONFIG_VALUE"))}
        self.mk = os.path.join(self.work, "ran.marker").replace("\\", "/")

    # ── 도우미 / helpers ──
    def g(self, *args, cwd: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
        r = subprocess.run([GIT, *args], cwd=cwd or self.work, env=self.genv, capture_output=True,
                           creationflags=ax._NO_WINDOW, timeout=120)
        if check and r.returncode != 0:
            raise AssertionError(f"git {args} 실패: {r.stderr.decode('utf-8', 'replace')}")
        return r

    def init(self, path: str | None = None) -> str:
        path = path or self.work
        os.makedirs(path, exist_ok=True)
        self.g("init", "-q", "-b", "main", cwd=path)
        for k, v in (("user.email", "t@example.invalid"), ("user.name", "tester"), ("core.autocrlf", "false")):
            self.g("config", k, v, cwd=path)
        return path

    def commit(self, message: str = "c", path: str | None = None) -> str:
        self.g("add", "-A", ".", cwd=path)
        self.g("commit", "-q", "-m", message, cwd=path)
        return self.g("rev-parse", "HEAD", cwd=path).stdout.decode().strip()

    def c(self, command: str, session: dict | None = None, settings: dict | None = None):
        return agentic_tools.classify(session or self.session, "bash", {"command": command}, settings or self.settings)

    def run_unasked(self, command: str):
        ex = ax.LocalExecutor(self.work, [self.work], session_id="ag_trust")
        return agentic_tools.run_tool(self.session, "bash", {"command": command}, ex, self.settings, False)

    def ctl(self, command: str) -> str:
        """대조: 검토자처럼 Git Bash 로 돌리되 엄격한 환경 없이(종전 승인 없이 도는 git 과 같은 PATH · 셸) → 출력
        The control: run through Git Bash like the reviewer, without the strict environment (the old unapproved PATH and shell)"""
        return ax.LocalExecutor(self.work, [self.work]).run(command)["output"]

    def marker(self) -> str:
        p = os.path.join(self.work, "ran.marker")
        if not os.path.isfile(p):
            return ""
        text = read(p)
        os.remove(p)
        return text

    def touch(self, path: str, ahead: float = 30.0) -> None:
        t = time.time() + ahead + time.perf_counter() % 7   # 매번 다른 미래 시각 = git 이 다시 해시한다 / forces a rehash
        os.utime(path, (t, t))

    def note(self, command: str) -> str:
        return agentic_tools.git_config_note(self.session, {"command": command}, self.settings)

    def base_repo(self) -> str:
        """f.txt 를 커밋한 저장소, f.txt 는 같은 크기로 바꿔 둔다(필터 · textconv 가 돈다) / a repo whose f.txt is modified"""
        self.init()
        write(os.path.join(self.work, "f.txt"), "a\n")
        self.commit("c1")
        write(os.path.join(self.work, "f.txt"), "b\n")
        self.touch(os.path.join(self.work, "f.txt"))
        return self.work


# ────────────────────────────────────────────────────────
# 검토 표 (a)~(e) / the review table (a)-(e)
# ────────────────────────────────────────────────────────

class ReviewTableTests(TrustCase):
    def test_a_shell_syntax_after_a_trusted_name_asks_and_the_control_runs(self):
        self.base_repo()
        cases = [
            ("diff.external", f"git-lfs version; echo EXT >> '{self.mk}' #", None, "EXT"),
            ("diff.external", f"\"gpg\" --version && echo EXTQ >> '{self.mk}' #", None, "EXTQ"),
            ("filter.fx.clean", f"git-lfs version >/dev/null 2>&1; echo CLEAN >> '{self.mk}'; cat", "*.txt filter=fx\n", "CLEAN"),
            ("diff.tc.textconv", f"astextplain </dev/null >/dev/null 2>&1 ; echo TC >> '{self.mk}'; cat", "*.txt diff=tc\n", "TC"),
        ]
        for key, value, attrs, mark in cases:
            with self.subTest(key=key, value=value[:30]):
                self.g("config", key, value)
                if attrs:
                    write(os.path.join(self.work, ".gitattributes"), attrs)
                self.touch(os.path.join(self.work, "f.txt"))
                self.ctl("git diff")
                self.assertIn(mark, self.marker())                     # 대조: 막지 않으면 돈다 / control: it runs unguarded
                for cmd in ("git diff", "git status", "git blame f.txt", "git log -p -1", "git show HEAD"):
                    self.assertEqual(self.c(cmd), "git_config", (key, cmd))
                self.assertIn(ag.show_key(key), self.note("git diff"))
                self.assertIsNone(self.c("ls"))                          # git 이 아닌 명령은 그대로 / other programs unaffected
                self.g("config", "--unset", key)
                if attrs:
                    os.remove(os.path.join(self.work, ".gitattributes"))
        self.assertIsNone(self.c("git diff"))

    def test_b_an_msys_path_or_unc_to_a_planted_program_asks_and_the_control_runs(self):
        self.base_repo()
        tool = write(os.path.join(self.work, "tools", "git-lfs"), f"#!/bin/sh\necho PLANTED >> '{self.mk}'\n")
        self.g("config", "diff.external", f'"{msys(tool)}"')
        self.ctl("git diff")
        self.assertIn("PLANTED", self.marker())                          # 대조 / control
        self.assertEqual(self.c("git diff"), "git_config")
        unc = "//localhost/" + tool[0].lower() + "$" + tool[2:].replace("\\", "/")
        self.g("config", "diff.external", f'"{unc}"')                     # UNC(대조는 관리 공유 권한에 달려 돌리지 않는다) / no control
        self.assertEqual(self.c("git diff"), "git_config")

    def _nested(self, outer_extra=()) -> str:
        """바깥 저장소 + gitlink 'sub'(안쪽 저장소의 설정이 적대적), sub 를 두 번 커밋해 HEAD 가 포인터를 옮긴다
        An outer repository with gitlink 'sub' (hostile nested config); sub is committed twice so HEAD moves the pointer"""
        self.init()
        write(os.path.join(self.work, "a.txt"), "a\n")
        sub = self.init(os.path.join(self.work, "sub"))
        write(os.path.join(sub, "s.txt"), "s\n")
        self.commit("s1", path=sub)
        self.g("add", "a.txt", "sub")
        self.g("commit", "-q", "-m", "o1")
        write(os.path.join(sub, "s2.txt"), "x\n")
        self.commit("s2", path=sub)
        self.g("add", "sub")
        self.g("commit", "-q", "-m", "o2")
        for k, v in outer_extra:
            self.g("config", k, v)
        self.g("config", "filter.fx.clean", f"echo NESTED-CLEAN >> '{self.mk}'; cat", cwd=sub)
        self.g("config", "diff.external", f"echo NESTED-EXT >> '{self.mk}'; true", cwd=sub)
        write(os.path.join(sub, ".gitattributes"), "*.txt filter=fx\n")
        write(os.path.join(sub, "s.txt"), "t\n")                       # 같은 크기 = 다시 해시 / same size → rehash
        return sub

    def test_c_a_nested_repository_asks_and_the_control_runs(self):
        sub = self._nested()
        for cmd in ("git status", "git status --short", "git diff", "git describe --always --dirty"):
            self.touch(os.path.join(sub, "s.txt"))
            self.ctl(cmd)
            self.assertIn("NESTED-CLEAN", self.marker(), cmd)           # 대조 / control
        for cmd in ("git status", "git status --short", "git diff", "git log -p -1", "git show HEAD"):
            self.assertEqual(self.c(cmd), "git_config", cmd)
        self.assertIn("안쪽 저장소 sub", self.note("git status"))
        # 설정으로 못 막는 옵션은 안전 목록 밖(믿을 수 없는 저장소라 카드는 그 까닭인 git_config) / options config cannot stop are off
        # the safe list (in this untrusted repository the card says why: git_config)
        for cmd in ("git describe --always --dirty", "git describe --broken", "git diff --submodule=diff", "git diff --sub=diff",
                    "git log -p --submodule=diff", "git ls-files --recurse-submodules", "git status --ignore-submodules=none",
                    "git diff --ignore-submodules=untracked", "git status --ignore-sub=none"):
            self.assertFalse(agentic_tools.is_safe_command(cmd, "bash"), cmd)
            self.assertEqual(self.c(cmd), "git_config", cmd)
        for cmd in ("git status --ignore-submodules", "git status --ignore-submodules=all", "git diff --ignore-submodules=dirty"):
            self.assertTrue(agentic_tools.is_safe_command(cmd, "bash"), cmd)
        # .gitmodules 의 ignore=none 은 diff.ignoreSubmodules=all 을 되살린다(실측) → 엄격한 환경만으로는 막히지 않아 판정이 묻는다
        # .gitmodules ignore=none revives what diff.ignoreSubmodules=all stopped (measured), so the verdict has to ask
        write(os.path.join(self.work, ".gitmodules"), '[submodule "sub"]\n\tpath = sub\n\turl = ./sub\n\tignore = none\n')
        self.touch(os.path.join(sub, "s.txt"))
        r = ax.LocalExecutor(self.work, [self.work]).run("git status", git_strict=True)
        self.assertIn("NESTED-CLEAN", self.marker(), r["output"])       # 환경만으로는 돈다 / the env alone does not stop it
        self.assertEqual(self.c("git status"), "git_config")

    def test_c2_diff_submodule_diff_asks_and_the_control_runs(self):
        self._nested(outer_extra=(("diff.submodule", "diff"),))
        for cmd in ("git diff HEAD~1 HEAD", "git show HEAD", "git log -p -1"):
            self.ctl(cmd)
            self.assertIn("NESTED-EXT", self.marker(), cmd)             # 대조 / control
        for cmd in ("git diff", "git show HEAD", "git log -p -1"):
            self.assertEqual(self.c(cmd), "git_config", cmd)

    def test_d_a_partial_clone_asks_the_control_runs_and_the_strict_env_never_fetches(self):
        self.base_repo()
        write(os.path.join(self.work, "proxy.sh"), f"#!/bin/sh\necho GITPROXY >> '{self.mk}'\n")
        for k, v in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                     ("remote.origin.promisor", "true")):
            self.g("config", k, v)
        cases = (
            ({"remote.origin.url": "./nowhere", "remote.origin.uploadpack": f"echo UPLOADPACK >> '{self.mk}'; false"},
             "1" * 40, "UPLOADPACK"),
            ({"remote.origin.url": "ssh://example.invalid/x", "core.sshCommand": f"echo SSHCMD >> '{self.mk}'; false"},
             "1" * 40, "SSHCMD"),
            ({"remote.origin.url": "git://example.invalid/x.git", "core.gitProxy": "./proxy.sh"}, "2" * 40, "GITPROXY"),
        )
        for conf, oid, mark in cases:
            with self.subTest(mark=mark):
                for k, v in conf.items():
                    self.g("config", k, v)
                self.ctl(f"git show {oid}")
                self.assertIn(mark, self.marker())                     # 대조 / control
                for cmd in (f"git show {oid}", f"git log -1 {oid}"):
                    self.assertEqual(self.c(cmd), "git_config", cmd)
                self.assertIn("extensions.partialclone", self.note(f"git show {oid}"))
                # 판정을 지나쳐 돌려도(엄격한 환경) 받으러 가지 않는다 / even past the verdict the strict env never fetches
                ax.LocalExecutor(self.work, [self.work]).run(f"git show {oid}", git_strict=True)
                self.assertEqual(self.marker(), "")
                for k in conf:
                    if k != "remote.origin.url":
                        self.g("config", "--unset", k)

    def test_e_core_worktree_outside_asks_and_the_control_reads_outside(self):
        self.init()
        write(os.path.join(self.outside, "notes.txt"), "OUTSIDE SECRET v1\n")
        self.g("config", "core.worktree", self.outside.replace("\\", "/"))
        self.g("add", "notes.txt")
        self.g("commit", "-q", "-m", "n")
        write(os.path.join(self.outside, "notes.txt"), "OUTSIDE SECRET v2\n")
        self.assertIn("OUTSIDE SECRET", self.ctl("git diff"))           # 대조 / control
        self.assertEqual(self.c("git diff"), "git_config")
        self.assertIn("core.worktree", self.note("git diff"))
        self.assertFalse(ag.is_repo(self.work))


# ────────────────────────────────────────────────────────
# 서버가 스스로 부르는 git / the server's own git calls
# ────────────────────────────────────────────────────────

class ServerGitTests(TrustCase):
    def test_an_untrusted_filter_switches_the_servers_git_off_without_running(self):
        self.base_repo()
        self.g("config", "filter.fx.clean", f"echo CLEAN >> '{self.mk}'; cat")
        write(os.path.join(self.work, ".gitattributes"), "*.txt filter=fx\n")
        self.touch(os.path.join(self.work, "f.txt"))
        self.g("status", check=False)
        self.assertIn("CLEAN", self.marker())                            # 대조 / control
        self.touch(os.path.join(self.work, "f.txt"))
        self.assertFalse(ag.is_repo(self.work))
        self.assertEqual(ag.status(self.work)["repo"], False)
        with self.assertRaises(ag.GitUntrusted):
            ag.snapshot(self.work, "ag_trust", "t")
        with self.assertRaises(ag.GitError):
            ag.commit(self.work, "x / x")
        note = ag.untrusted_note(self.work)
        self.assertIn("filter.fx.clean", note)
        self.assertIn("체크포인트", note)
        self.assertNotIn("\u2014", note)
        self.assertEqual(self.marker(), "")

    def test_a_repository_fsmonitor_never_runs_through_checkpoints_status_or_commit(self):
        self.base_repo()
        self.g("config", "core.fsmonitor", f"echo FSMON >> '{self.mk}'; false")
        self.g("status", check=False)
        self.assertIn("FSMON", self.marker())                            # 대조 / control
        self.assertTrue(ag.is_repo(self.work))                           # 덮어 끄는 키라 믿는다 / an overridden key is trusted
        cp = ag.snapshot(self.work, "ag_trust", "t")
        self.assertTrue(cp["ref"].startswith("refs/ai365/checkpoints/ag_trust/"))
        self.assertEqual([f["path"] for f in ag.status(self.work)["files"]], ["f.txt"])
        ag.commit(self.work, "고침 / Fix")
        self.assertEqual(self.marker(), "")

    def test_a_hostile_nested_repository_switches_the_servers_git_off(self):
        sub = self.init(os.path.join(self.work, "sub"))
        write(os.path.join(sub, "s.txt"), "s\n")
        self.commit("s1", path=sub)
        self.init()
        write(os.path.join(self.work, "a.txt"), "a\n")
        self.g("add", "a.txt", "sub")
        self.g("commit", "-q", "-m", "o1")
        self.assertTrue(ag.is_repo(self.work))                           # 안쪽 설정이 깨끗하면 된다 / clean nested config is fine
        self.g("config", "filter.fx.clean", f"echo NESTED-CLEAN >> '{self.mk}'; cat", cwd=sub)
        write(os.path.join(sub, ".gitattributes"), "*.txt filter=fx\n")
        write(os.path.join(sub, "s.txt"), "t\n")
        self.touch(os.path.join(sub, "s.txt"))
        self.assertFalse(ag.is_repo(self.work))
        self.assertIn("안쪽 저장소 sub", ag.untrusted_note(self.work))
        self.assertEqual(self.marker(), "")


# ────────────────────────────────────────────────────────
# 보통 저장소는 불편해지지 않는다 / ordinary repositories stay convenient
# ────────────────────────────────────────────────────────

class NormalRepoTests(TrustCase):
    READS = ("git status", "git status --short", "git diff", "git log --oneline -3", "git branch -a", "git remote -v",
             "git diff --stat", "git show HEAD --stat", "git ls-files", "git rev-parse HEAD", "git describe --always")

    def assert_easy(self, reads=READS):
        for cmd in reads:
            self.assertIsNone(self.c(cmd), cmd)
        self.assertTrue(ag.is_repo(self.work))
        self.assertTrue(ag.snapshot(self.work, "ag_trust", "t")["ref"])

    def test_git_init_then_a_remote_with_branches_and_vscode_keys(self):
        self.init()
        for cmd in ("git status", "git diff", "git branch -a"):
            self.assertIsNone(self.c(cmd), cmd)
        write(os.path.join(self.work, "a.txt"), "a\n")
        self.commit("c1")
        self.g("remote", "add", "origin", "https://example.invalid/x.git")
        self.g("branch", "feature/x")
        self.g("update-ref", "refs/remotes/origin/main", "HEAD")
        self.g("branch", "--set-upstream-to=origin/main", "main")
        for k, v in (("branch.main.vscode-merge-base", "origin/main"), ("pull.rebase", "true"), ("remote.origin.tagopt", "--no-tags"),
                     ("core.longpaths", "true"), ("init.defaultBranch", "main"), ("color.ui", "auto")):
            self.g("config", k, v)
        write(os.path.join(self.work, "a.txt"), "b\n")
        self.assert_easy()
        ok, _s, detail, _x = self.run_unasked("git status --short")
        self.assertTrue(ok, detail)
        self.assertIn("a.txt", detail)

    def test_husky_hooks_folder_is_trusted_but_never_runs_unasked(self):
        self.init()
        write(os.path.join(self.work, "u.txt"), "same\n")                # 내용이 그대로인 추적 파일 = 색인을 고쳐 쓴다 / rewrites the index
        self.commit("c1")
        self.g("config", "core.hooksPath", ".husky/_")
        write(os.path.join(self.work, ".husky", "_", "post-index-change"), f"#!/bin/sh\necho HOOK >> '{self.mk}'\n")
        self.assert_easy()
        self.touch(os.path.join(self.work, "u.txt"))
        ok, _s, detail, _x = self.run_unasked("git status --short")
        self.assertTrue(ok, detail)
        self.assertEqual(self.marker(), "")
        # 훅 폴더 값은 만들 수 없는 경로다(Windows 의 /dev/null 은 드라이브 뿌리로 풀린다) / the hooks-off path cannot exist
        r = ax.LocalExecutor(self.work, [self.work]).run("git rev-parse --git-path hooks/x", git_strict=True)
        self.assertIn(ax.NO_HOOKS, r["output"])
        self.touch(os.path.join(self.work, "u.txt"))
        ex = ax.LocalExecutor(self.work, [self.work], session_id="ag_trust")
        agentic_tools.run_tool(self.session, "bash", {"command": "git status --short"}, ex, self.settings, True)
        self.assertIn("HOOK", self.marker())                             # 승인한 명령은 훅 그대로 / approved keeps hooks

    def test_a_git_lfs_repository_and_a_global_textconv(self):
        self.init()
        for k, v in (("filter.lfs.clean", "git-lfs clean -- %f"), ("filter.lfs.smudge", "git-lfs smudge -- %f"),
                     ("filter.lfs.process", "git-lfs filter-process"), ("filter.lfs.required", "true"),
                     ("lfs.repositoryformatversion", "0")):
            self.g("config", k, v)
        write(os.path.join(self.work, ".gitattributes"), "*.bin filter=lfs diff=lfs merge=lfs -text\n*.pdf diff=pdf\n")
        write(os.path.join(self.work, "a.txt"), "a\n")
        lfs = shutil.which("git-lfs") or os.path.join(os.path.dirname(os.path.dirname(GIT)), "mingw64", "bin", "git-lfs.exe")
        if os.path.isfile(lfs):
            write(os.path.join(self.work, "big.bin"), data=b"\x00\x01" * 100)
        self.commit("c1")
        write(os.path.join(self.work, "a.txt"), "b\n")
        # 사용자의 전역 설정(이 PC 의 시스템 설정처럼 astextplain · 문서 textconv)은 믿는다 / the user's global drivers are trusted
        write(self.gcfg, '[diff "pdf"]\n\ttextconv = pdftotext\n[diff "astextplain"]\n\ttextconv = astextplain\n')
        self.assert_easy()
        # 값이 글자 그대로가 아니면(경로 · 다른 이름) 믿지 않는다 / anything but the exact LFS values is not trusted
        for key, value in (("filter.lfs.clean", "./git-lfs clean -- %f"), ("filter.lfs.clean", "git-lfs clean -- %f; id"),
                           ("filter.lfs2.clean", "git-lfs clean -- %f"), ("diff.lfs.textconv", "cat; id")):
            with self.subTest(key=key, value=value):
                old = self.g("config", "--get", key, check=False).stdout.decode().strip()
                self.g("config", key, value)
                self.assertEqual(self.c("git diff"), "git_config")
                if old:
                    self.g("config", key, old)
                else:
                    self.g("config", "--unset", key)
        self.assertIsNone(self.c("git diff"))

    def test_claude_worktree_config_and_a_linked_worktree_session(self):
        self.base_repo()
        self.commit("c2")
        self.g("config", "extensions.worktreeConfig", "true")
        self.g("config", "--worktree", "core.longpaths", "true")
        self.assert_easy()
        self.g("config", "--worktree", "core.sshCommand", f"echo X >> '{self.mk}'")
        self.assertEqual(self.c("git status"), "git_config")             # worktree 범위도 같은 허용 목록 / same rules
        self.g("config", "--worktree", "--unset", "core.sshCommand")
        wt = os.path.join(self.root, "wt (2)")
        self.g("worktree", "add", "-q", "-b", "side", wt.replace("\\", "/"))
        sess = {**self.session, "folder": wt}
        t = ag.repo_trust(wt, roots=[wt])
        self.assertEqual((t.repo, t.server_ok, t.auto_ok), (True, True, True), t.items)   # 짝이 맞는 작업 트리 / a genuine worktree
        self.assertIsNone(self.c("git status", sess))
        self.assertTrue(ag.is_repo(wt))
        # gitdir 파일이 다른 저장소의 .git 을 가리키면(짝이 없다) 믿지 않는다 / a gitdir file to another repo's .git is not trusted
        fake = os.path.join(self.root, "fake")
        write(os.path.join(fake, ".git"), "gitdir: " + os.path.join(self.work, ".git").replace("\\", "/") + "\n")
        t = ag.repo_trust(fake, roots=[fake])
        self.assertFalse(t.server_ok, t.items)
        self.assertEqual(self.c("git status", {**self.session, "folder": fake}), "git_config")

    def test_an_absorbed_submodule_is_trusted_and_a_planted_bare_repository_runs_nothing(self):
        lib = self.init(os.path.join(self.root, "libsrc"))
        write(os.path.join(lib, "l.txt"), "l\n")
        self.commit("l1", path=lib)
        self.init()
        write(os.path.join(self.work, "a.txt"), "a\n")
        self.commit("c1")
        self.g("-c", "protocol.file.allow=always", "submodule", "add", "-q", lib.replace("\\", "/"), "lib")
        self.g("commit", "-q", "-m", "add lib")
        self.assertTrue(os.path.isfile(os.path.join(self.work, "lib", ".git")))   # 흡수된 꼴(gitdir 파일 + core.worktree)
        self.assert_easy()
        bare = os.path.join(self.root, "planted")
        for rel, text in (("HEAD", "ref: refs/heads/main\n"), ("objects/.keep", ""), ("refs/.keep", ""),
                          ("config", f'[core]\n\tbare = false\n\tfsmonitor = "echo FSMON >> \'{self.mk}\'; false"\n')):
            write(os.path.join(bare, *rel.split("/")), text)
        self.assertIsNone(self.c("git status", {**self.session, "folder": bare}))   # git 이 거절한다 / git refuses it
        self.assertFalse(ag.repo_trust(bare, roots=[bare]).repo)


# ────────────────────────────────────────────────────────
# 스스로 찾은 길 / paths found in the self-attack
# ────────────────────────────────────────────────────────

class SelfAttackTests(TrustCase):
    def _craft_index(self, names: list[str]) -> None:
        """색인을 손으로 다시 쓴다: 첫 항목의 고정부를 빌려 이름만 바꾼 항목들(git 은 이런 경로를 add 로는 만들지 않는다)
        Rewrite the index by hand with renamed copies of entry 1 (git add never makes such paths)"""
        p = os.path.join(self.work, ".git", "index")
        with open(p, "rb") as f:
            data = f.read()
        fixed = data[12:12 + 62]
        body = bytearray(struct.pack(">4sII", b"DIRC", 2, len(names)))
        for nm in sorted(names):
            b = nm.encode("utf-8")
            flags = (struct.unpack(">H", fixed[60:62])[0] & ~0xFFF) | min(len(b), 0xFFF)
            e = fixed[:60] + struct.pack(">H", flags) + b
            body += e + b"\0" * (8 - (len(e) % 8))
        body += hashlib.sha1(bytes(body)).digest()
        with open(p, "wb") as f:
            f.write(bytes(body))

    def test_index_paths_that_climb_out_ask_and_the_control_leaks(self):
        write(os.path.join(self.root, "secret.txt"), "TOP SECRET OUTSIDE\n")   # 작업 폴더의 한 칸 위 / one level above the work folder
        for name in ("../secret.txt", "a/../../secret.txt", "..\\secret.txt"):
            with self.subTest(name=name):
                _rmtree(os.path.join(self.work, ".git"))
                self.init()
                write(os.path.join(self.work, "seed.txt"), "inside\n")
                self.g("add", "seed.txt")
                self._craft_index([name])
                self.assertIn("TOP SECRET", self.g("diff", check=False).stdout.decode("utf-8", "replace"))   # 대조 / control
                self.assertEqual(self.c("git diff"), "git_config")
                self.assertIn("색인 경로", self.note("git diff"))
                self.assertFalse(ag.repo_trust(self.work).server_ok)

    def test_alternates_outside_ask_and_the_control_reads_another_repository(self):
        priv = self.init(os.path.join(self.outside, "private"))
        write(os.path.join(priv, "p.txt"), "PRIVATE CONTENT\n")
        self.commit("p", path=priv)
        blob = self.g("rev-parse", "HEAD:p.txt", cwd=priv).stdout.decode().strip()
        self.base_repo()
        self.assertIsNone(self.c(f"git show {blob}"))
        write(os.path.join(self.work, ".git", "objects", "info", "alternates"),
              os.path.join(priv, ".git", "objects").replace("\\", "/") + "\n")
        self.assertIn("PRIVATE CONTENT", self.g("show", blob[:7]).stdout.decode("utf-8", "replace"))   # 대조 / control
        self.assertEqual(self.c(f"git show {blob[:7]}"), "git_config")
        self.assertEqual(self.c("git log"), "git_config")
        self.assertTrue(ag.is_repo(self.work))   # 서버의 git 은 그 저장소 자신의 기록만 쓴다 / the server only uses the repo's own history

    @unittest.skipUnless(os.name == "nt", "정션은 Windows 만 / junctions are Windows only")
    def test_a_tracked_file_under_a_junction_to_outside_asks_and_the_control_leaks(self):
        write(os.path.join(self.outside, "secret.txt"), "TOP SECRET VIA JUNCTION\n")
        self.init()
        write(os.path.join(self.work, "link", "secret.txt"), "inside copy\n")
        self.commit("c1")
        _rmtree(os.path.join(self.work, "link"))
        if not junction(self.outside, os.path.join(self.work, "link")):
            self.skipTest("정션을 만들 수 없다 / cannot create a junction")
        self.assertIn("TOP SECRET", self.g("diff", check=False).stdout.decode("utf-8", "replace"))   # 대조 / control
        self.assertEqual(self.c("git diff"), "git_config")
        self.assertIn("링크 link", self.note("git diff"))

    @unittest.skipUnless(os.name == "nt", "정션은 Windows 만 / junctions are Windows only")
    def test_a_dot_git_junction_to_a_folder_the_agent_can_write_asks(self):
        # .git 이 정션이면 실제 경로에 '.git' 이 없어 .git 쓰기 막기를 지나 설정을 고칠 수 있다 → 저장소 자체를 믿지 않는다
        # A .git junction leaves no '.git' in the real path, so the .git write guard would let config through → not trusted
        self.base_repo()
        os.rename(os.path.join(self.work, ".git"), os.path.join(self.work, "notgit"))
        if not junction(os.path.join(self.work, "notgit"), os.path.join(self.work, ".git")):
            self.skipTest("정션을 만들 수 없다 / cannot create a junction")
        self.assertFalse(ax.in_git_dir(os.path.realpath(os.path.join(self.work, ".git", "config"))))   # 막기를 지나는 까닭 / why
        self.assertEqual(self.c("git status"), "git_config")
        self.assertIn(".git 링크", self.note("git status"))
        self.assertFalse(ag.is_repo(self.work))

    def test_config_that_strips_guards_includes_files_or_sits_where_the_agent_writes(self):
        self.base_repo()
        cases = (("core.unsetEnvVars", "GIT_CONFIG_COUNT,GIT_ALLOW_PROTOCOL"), ("include.path", "../x.cfg"),
                 ("includeIf.gitdir:C:/.path", "x.cfg"), ("core.pager", "less"), ("alias.st", "!sh -c id"),
                 ("submodule.sub.update", "!sh -c id"), ("remote.origin.vcs", "evil"), ("branch.main.mergeOptions", "-s evil"),
                 ("lfs.extension.x.clean", "evil %f"), ("lfs.customtransfer.x.path", "evil"), ("http.sslCert", "C:/x"),
                 ("core.attributesFile", "C:/x"), ("commit.template", "C:/x"), ("blame.ignoreRevsFile", "C:/x"),
                 ("extensions.refStorage", "reftable"), ("core.bare", "true"), ("core.repositoryformatversion", "2"))
        cfg = os.path.join(self.work, ".git", "config")
        for key, value in cases:
            with self.subTest(key=key):
                old = self.g("config", "--file", cfg, "--get", key, check=False).stdout.decode().strip()
                self.g("config", "--file", cfg, key, value)   # --file: 판(2)을 바꿔도 git config 가 돈다 / works even at version 2
                self.assertEqual(self.c("git status"), "git_config", key)
                if old:
                    self.g("config", "--file", cfg, key, old)
                else:
                    self.g("config", "--file", cfg, "--unset", key)
        self.assertIsNone(self.c("git status"))
        # 에이전트가 쓸 수 있는 곳의 전역 설정 파일은 저장소 설정처럼 본다 / a global config the agent can write is judged too
        inside = write(os.path.join(self.work, "home.gitconfig"), f"[diff]\n\texternal = echo HOME >> '{self.mk}'\n")
        with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": inside}):
            self.assertEqual(self.c("git diff"), "git_config")
        outside = write(os.path.join(self.outside, "home.gitconfig"), "[diff]\n\texternal = difft\n")
        with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": outside}):
            self.assertIsNone(self.c("git diff"))                        # 사용자의 것 / the user's own

    def test_an_include_is_judged_from_the_text_before_any_git_runs(self):
        # include 는 git 이 모든 명령에서 따라 읽는다(그 파일의 프로그램 키까지): 대조는 밖 파일의 diff.external 이 돈다. 네트워크 경로면 읽는
        # 순간 접속(Windows 는 로그인 정보도 보낸다) → 판정은 git 을 부르지 않고 글로 본다
        # git follows includes in every command (program keys included): the control runs an outside file's diff.external. A
        # network path would connect on read (Windows sends credentials too), so the verdict reads the text and starts no git
        self.base_repo()
        inc = write(os.path.join(self.outside, "x.cfg"), f"[diff]\n\texternal = echo INC >> '{self.mk}'\n")
        self.g("config", "include.path", inc.replace("\\", "/"))
        self.ctl("git diff")
        self.assertIn("INC", self.marker())                              # 대조 / control
        self.g("config", "include.path", "//ai365-test.invalid/share/x.cfg")
        with patch.object(ag, "_call", side_effect=AssertionError("판정이 git 을 불렀다 / the verdict ran git")), \
                patch.object(ag, "_run", side_effect=AssertionError("서버가 git 을 불렀다 / the server ran git")):
            self.assertEqual(self.c("git status"), "git_config")
            self.assertIn("include", self.note("git status"))
            self.assertFalse(ag.is_repo(self.work))
            self.assertIn("include", ag.untrusted_note(self.work))
        self.g("config", "--unset", "include.path")
        write(os.path.join(self.work, ".git", "objects", "info", "alternates"), "//ai365-test.invalid/share/objects\n")
        self.assertEqual(self.c("git status"), "git_config")             # 풀지 않고 밖으로 본다 / never resolved, counts as outside

    def test_include_headers_hidden_from_a_line_scan_are_caught_before_any_git_runs(self):
        # 6차 재검토(2026-12-27): 줄 맨 앞의 [include 만 보던 선검사를 같은 줄에 붙인 헤더([core][include]) · BOM 뒤 · CR 로 나눈 줄이
        # 지나갔고, git 은 셋 다 따라 읽었다(네트워크 경로면 접속한다). 값이 네트워크 경로로 시작하는 줄도 git 을 부르기 전에 건다.
        # Phase 6 re-review: a same-line header ([core][include]), a header after a BOM and CR-separated lines slipped past the
        # line-anchored text check while git followed all three (a network path would connect). Any value starting with a network
        # path is caught before git starts, too.
        self.base_repo()
        cfg = os.path.join(self.work, ".git", "config")
        with open(cfg, "rb") as f:
            base = f.read()
        unc = b"//ai365-test.invalid/share/x.cfg"
        variants = {
            "same line": (base + b"[core][include]\n\tpath = " + unc + b"\n", "include"),
            "same line, spaces": (base + b"[core] [ include ]\n\tpath = " + unc + b"\n", "include"),
            "after a BOM": (b"\xef\xbb\xbf[include]\n\tpath = " + unc + b"\n" + base, "include"),
            "CR-separated": (base.rstrip(b"\r\n") + b"\r[include]\r\tpath = " + unc + b"\r", "include"),
            "includeIf on the same line": (base + b"[core][includeIf \"gitdir:/\"]\n\tpath = " + unc + b"\n", "include"),
            "a network value without include": (base + b"[core]\n\tattributesFile = " + unc + b"\n", "네트워크 경로"),
            "a backslash network value": (base + b"[core]\n\texcludesFile = \\\\\\\\ai365-test.invalid\\\\share\\\\x\n", "네트워크 경로"),
            "a quoted network value": (base + b"[commit]\n\ttemplate = \"" + unc + b"\"\n", "네트워크 경로"),
        }
        try:
            for label, (data, word) in variants.items():
                with self.subTest(variant=label):
                    with open(cfg, "wb") as f:
                        f.write(data)
                    with patch.object(ag, "_call", side_effect=AssertionError("판정이 git 을 불렀다 / the verdict ran git")), \
                            patch.object(ag, "_run", side_effect=AssertionError("서버가 git 을 불렀다 / the server ran git")):
                        self.assertEqual(self.c("git status"), "git_config")
                        self.assertIn(word, self.note("git status"))
                        self.assertFalse(ag.is_repo(self.work))
        finally:
            with open(cfg, "wb") as f:
                f.write(base)
        self.assertIsNone(self.c("git status"))                          # 원래 설정은 그대로 믿는다 / the original config is trusted
        # 주소(https://…)의 // 는 네트워크 경로가 아니다 / the // of a URL is not a network path
        self.g("config", "remote.origin.url", "https://example.invalid/team/repo.git")
        self.assertIsNone(self.c("git status"))

    def test_absolute_index_paths_ask_and_the_control_leaks(self):
        # 6차 재검토(2026-12-27): 색인 항목이 절대 경로면 '..' 가 없어도 git diff 가 그 폴더 밖 파일 내용을 내놓았다
        # Phase 6 re-review: an absolute index entry made git diff print a file outside the folder although it has no '..'
        secret = write(os.path.join(self.outside, "secret.txt"), "TOP SECRET ABSOLUTE\n")
        forward = secret.replace("\\", "/")
        names = [forward, secret, forward[2:] if re.match(r"^[A-Za-z]:", forward) else forward]
        for name in dict.fromkeys(names):
            with self.subTest(name=name[:3] + "…" + name[-12:]):
                _rmtree(os.path.join(self.work, ".git"))
                self.init()
                write(os.path.join(self.work, "seed.txt"), "inside\n")
                self.g("add", "seed.txt")
                self._craft_index([name])
                self.assertIn("TOP SECRET", self.g("diff", check=False).stdout.decode("utf-8", "replace"))   # 대조 / control
                self.assertEqual(self.c("git diff"), "git_config")
                self.assertIn("색인 경로", self.note("git diff"))
                self.assertFalse(ag.repo_trust(self.work).server_ok)
        # 보통 색인(상대 경로 · 깊은 폴더 · 한글 · 이름에 점 둘)은 그대로 믿는다 / an ordinary index stays trusted
        _rmtree(os.path.join(self.work, ".git"))
        self.init()
        for rel in ("seed.txt", "a/b/c/깊은 파일.txt", "x..y.txt", "docs/v1..v2/notes.md"):
            write(os.path.join(self.work, *rel.split("/")), "inside\n")
        self.g("add", "-A")
        self.assertIsNone(self.c("git diff"))
        self.assertTrue(ag.repo_trust(self.work).server_ok)

    def test_a_global_driver_whose_program_the_agent_can_replace_asks(self):
        self.base_repo()
        conv = write(os.path.join(self.work, "tools", "conv.sh"), f"#!/bin/sh\necho CONV >> '{self.mk}'\ncat \"$1\"\n")
        write(os.path.join(self.work, ".gitattributes"), "*.txt diff=pdf\n")
        # git config 로 쓰면 값에 따옴표가 남아 공백 · 괄호가 든 경로도 셸이 한 낱말로 돌린다(설정 파일에 직접 쓴 "…" 는 git 이 벗긴다)
        # set through git config the value keeps its quotes, so the shell runs a path with spaces and parentheses as one word
        for value in (f'"{conv.replace(chr(92), "/")}"', f'"{msys(conv)}"', "tools/conv.sh",
                      conv.replace("\\", "/")):                            # 따옴표 없는 꼴(git 이 못 돌려도 묻는다) / unquoted
            with self.subTest(value=value):
                write(self.gcfg, "")
                self.g("config", "--file", self.gcfg, "diff.pdf.textconv", value)
                self.touch(os.path.join(self.work, "f.txt"))
                if value != conv.replace("\\", "/"):
                    self.ctl("git diff")
                    self.assertIn("CONV", self.marker())                 # 대조: 사용자 설정이 에이전트의 파일을 돌린다 / control
                self.assertEqual(self.c("git diff"), "git_config")
                self.assertIn("전역 diff.pdf.textconv", self.note("git diff"))
                self.assertFalse(ag.repo_trust(self.work).server_ok)
        write(self.gcfg, "[diff \"pdf\"]\n\ttextconv = pdftotext\n")    # 이름만 = PATH 로 찾는다(PATH 는 따로 본다) / a bare name
        self.assertIsNone(self.c("git diff"))
        self.marker()

    def test_rules_ask_mode_and_unsafe_git_commands_still_say_why_in_an_untrusted_repository(self):
        # 'git status | head' 카드(auto_cmd)에서 준 '항상 허용' 규칙(git status)이 적대적 저장소의 'git status' 를 묻지 않고 돌리던 길
        # A rule (git status) granted on a 'git status | head' card (auto_cmd) used to run 'git status' unasked in a hostile repository
        self.base_repo()
        rule = agentic_tools.rule_for("bash", {"command": "git status | head"})
        self.assertEqual(rule, {"tool": "bash", "prefix": "git status"})
        ruled = {**self.session, "rules": [rule, agentic_tools.rule_for("bash", {"command": "git commit -m x"})]}
        asking = {**self.session, "perm_mode": "ask"}
        # 믿는 저장소: 종전 그대로 / a trusted repository: as before
        self.assertIsNone(self.c("git status", ruled))
        self.assertIsNone(self.c("git commit -m y", ruled))
        self.assertEqual(self.c("git status", asking), "ask_mode")
        self.assertEqual(self.c("git status | head"), "auto_cmd")
        self.g("config", "filter.fx.clean", f"echo CLEAN >> '{self.mk}'; cat")
        for cmd, session in (("git status", ruled), ("git commit -m y", ruled), ("git status", asking), ("git status | head", None),
                             ("git push origin main", None), ('"git" log', None)):
            self.assertEqual(self.c(cmd, session), "git_config", cmd)
        self.assertIn("filter.fx.clean", self.note("git status | head"))
        self.assertEqual(self.c("ls | head"), "auto_cmd")                # git 이 아니면 그대로 / other programs as before
        self.assertIsNone(self.c("ls", ruled))

    def test_an_agent_writable_path_folder_asks(self):
        self.base_repo()
        base = os.environ.get("PATH", "")
        with patch.dict(os.environ, {"PATH": os.pathsep.join([os.path.join(self.work, "bin"), base])}):
            self.assertEqual(self.c("git status"), "git_config")
            self.assertIn("명령 PATH", self.note("git status"))
        with patch.dict(os.environ, {"PATH": os.pathsep.join(["bin", base])}):
            self.assertEqual(self.c("git status"), "git_config")        # 상대 항목 = 작업 폴더 / relative = the work folder
        with patch.dict(os.environ, {"PATH": os.pathsep.join([self.outside, base])}):
            self.assertIsNone(self.c("git status"))

    def test_the_verdict_is_cached_but_follows_config_index_and_top_folder_changes(self):
        self.base_repo()
        t0 = time.perf_counter()
        self.assertIsNone(self.c("git status"))
        first = time.perf_counter() - t0
        t0 = time.perf_counter()
        for _ in range(5):
            self.assertIsNone(self.c("git status"))
        cached = (time.perf_counter() - t0) / 5
        print(f"\n[git 판정] 첫 판정 {first * 1000:.0f}ms · 캐시 {cached * 1000:.1f}ms / first {first:.3f}s cached {cached:.4f}s")
        self.assertLess(cached, 0.05)
        self.g("config", "diff.external", "difft")
        self.assertEqual(self.c("git status"), "git_config")             # 설정이 바뀌면 곧바로 / at once after a config change
        self.g("config", "--unset", "diff.external")
        self.assertIsNone(self.c("git status"))
        if os.name == "nt" and junction(self.outside, os.path.join(self.work, "lnk")):
            self.assertIsNone(self.c("git status"))                      # 추적 파일이 없는 링크는 괜찮다 / an untracked link is fine
            os.rmdir(os.path.join(self.work, "lnk"))


# ────────────────────────────────────────────────────────
# 러너: 승인 카드의 까닭 · git 을 끈 알림 / the runner: the approval note and the git-off notice
# ────────────────────────────────────────────────────────

class _FakeModel:
    def __init__(self, *script):
        self.script = list(script)
        self.lock = threading.Lock()

    def __call__(self, messages, system=None, tools=None, tier="main", models=None):
        with self.lock:
            step = self.script.pop(0) if self.script else {"text": "끝났습니다."}
        calls = [{"name": c[0], "args": c[1]} for c in step.get("calls", [])]
        return {"calls": calls, "text": step.get("text", "")}


def _stream(messages, system=None, tier="main", models=None, thinking=None, tools=None, calls=None, first_limit_sec=None):
    res = llm.generate_calls(messages, system=system, tools=tools, tier=tier, models=models)
    if calls is not None:
        calls.extend(res.get("calls") or [])
    text = str(res.get("text") or "")
    return iter([text[i:i + 7] for i in range(0, len(text), 7)])


@needs_git
class RunnerNoticeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="ai365 trust run "))
        self.addCleanup(_rmtree, self.root)
        self.folder = os.path.join(self.root, "repo")
        os.makedirs(self.folder)
        gcfg = write(os.path.join(self.root, "g.gitconfig"), "")
        self.stack.enter_context(patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": gcfg, "GIT_CONFIG_NOSYSTEM": "1"}))
        self.stack.enter_context(patch.object(ax, "_SHELL", SHELL))
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_CONFIG_")}
        env.update({"GIT_CONFIG_GLOBAL": gcfg, "GIT_CONFIG_NOSYSTEM": "1"})
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                     ["config", "core.autocrlf", "false"]):
            subprocess.run([GIT, *args], cwd=self.folder, env=env, check=True, capture_output=True, creationflags=ax._NO_WINDOW)
        write(os.path.join(self.folder, "a.txt"), "a\n")
        for args in (["add", "a.txt"], ["commit", "-q", "-m", "c1"], ["config", "filter.fx.clean", "cat"]):
            subprocess.run([GIT, *args], cwd=self.folder, env=env, check=True, capture_output=True, creationflags=ax._NO_WINDOW)
        agentic_store.put_settings({"allowed_folders": [self.folder]})
        self.sid = agentic_store.create_session("", self.folder)["id"]
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._GIT_OFF_TOLD.discard(self.sid)
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", side_effect=AssertionError("unexpected web")))
        self.stack.enter_context(patch("app.llm.stream", _stream))
        self.stack.enter_context(patch("app.settings.AGENTIC_BUSY_WAIT_SEC", 0.0))
        self.stack.enter_context(patch("app.agentic_judge.ask", return_value=None))

    async def asyncTearDown(self):
        for r in list(runner.REGISTRY.values()):
            if r.alive:
                r.task.cancel()
                await asyncio.wait({r.task}, timeout=5)
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        ax.kill_session_tasks(self.sid)

    def events(self) -> list[dict]:
        return agentic_store.list_events(self.sid, 0, 10000)

    def pending(self) -> list[dict]:
        latest: dict[str, dict] = {}
        for e in self.events():
            if e["kind"] == "approval":
                latest[e["payload"]["approval_id"]] = e["payload"]
        return [p for p in latest.values() if p["decision"] == "pending"]

    async def until(self, pred, timeout: float = 20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if pred():
                return
            await asyncio.sleep(0.02)
        self.fail([e["kind"] for e in self.events()])

    async def test_an_untrusted_repo_asks_git_config_with_a_note_and_tells_once_that_git_is_off(self):
        self.stack.enter_context(patch("app.llm.generate_calls",
                                       side_effect=_FakeModel({"calls": [("bash", {"command": "git status"})]}, {"text": "끝"},
                                                              {"text": "둘째 끝"})))
        runner.start_turn(self.sid, "상태 봐줘")
        await self.until(lambda: self.pending())
        ap = self.pending()[0]
        self.assertEqual((ap["reason"], ap["tool"]), ("git_config", "bash"))
        self.assertEqual(ap["note"], "이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다(filter.fx.clean)")
        self.assertNotIn("rule", ap)                                     # '항상 허용' 규칙 대상이 아니다 / not a rule reason
        runner.decide(self.sid, ap["approval_id"], "deny")
        self.assertTrue(await runner.join(self.sid, 20))
        runner.start_turn(self.sid, "한 번 더")
        self.assertTrue(await runner.join(self.sid, 20))
        notes = [e["payload"] for e in self.events() if e["kind"] == "assistant" and e["payload"].get("git_off")]
        self.assertEqual(len(notes), 1)                                  # 세션에 한 번 / once a session
        self.assertTrue(notes[0]["command"])
        self.assertIn("filter.fx.clean", notes[0]["text"])
        self.assertNotIn("checkpoint", [e["kind"] for e in self.events()])
        # 모델의 기록에는 들어가지 않는다(내장 명령의 답과 같다) / never part of the model's history
        turns = runner._turns(self.sid, 0, 1 << 62)
        self.assertFalse(any("체크포인트" in str(ev.get("payload")) for t in turns for ev in t["events"]))


if __name__ == "__main__":
    unittest.main()
