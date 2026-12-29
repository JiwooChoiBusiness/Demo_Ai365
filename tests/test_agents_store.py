# -*- coding: utf-8 -*-
"""배포된 에이전트 저장소(2026-12-26, agents_contract5 A · B · C): 올릴 경로 검사(공격 입력) · 거르는 규칙 · 서버 폴더 복사(제외 폴더 · .env ·
크기 · 개수 · 합계 상한) · 브라우저 올리기(덮어쓰기 · 대소문자 · 남의 묶음 · 1시간) · manifest 정규화(엄격 · 너그러운) · 판 쓰기(써 보기 덮어쓰기 ·
token) · agent.json 연결 · 임시 묶음 정리 · 묶음이 임시 데이터 폴더에 생기는지. 실 DB · 실 data/ · 네트워크 없음.

Deployed-agent store (2026-12-26, agents_contract5 A, B and C): upload path checks (hostile input), filter rules, server-folder
copies (excluded folders, .env, size, count and total caps), browser uploads (overwrites, case, foreign bundles, one hour),
manifest normalization (strict and lenient), versions (preview overwrite, token), agent.json links, staging cleanup and that
bundles land in the temp data folder. No real DB, no real data/ and no network."""
import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from db_fixture import isolate_db
from app import agentic_store, agents_store, db

REPO_DATA = Path(__file__).resolve().parent.parent / "data"


def eff_of(acting_user_id):
    """권한 함수 대역: '' = 슈퍼(None), 7 = m_agentic 있음, 그 밖 숫자 = 없음 / stand-in for resources_api._eff"""
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True, "m_agentic": True} if aid == "7" else {"m_home": True},
            "nodes": {}, "mgmt": {}, "read": {}}


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.tmp = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))

    def tree(self, files: dict) -> str:
        root = os.path.join(self.tmp, "proj")
        for rel, data in files.items():
            p = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data.encode("utf-8") if isinstance(data, str) else data)
        return root


class PathTests(StoreCase):
    def test_hostile_paths_are_refused(self):
        bad = ["", "   ", "../a", "a/../b", "..", ".", "/abs", "//server/share/x", "\\\\server\\share\\x", "C:/x", "C:x", "c:",
               "a\\b", "a/b\\..\\c", "a//b", "a/", "./a", "a/./b", "CON", "con.txt", "a/NUL.md", "lpt1", "COM9.log", "aux.tar.gz",
               "a.", "a ", "sub. /x", "a:b", "x::$DATA", "x\x00y", "a\nb", "<x>", 'a"b', "a|b", "a?b", "a*b", "x" * 201,
               "가" * 90, "/".join(["d"] * 33), None, 5]
        for raw in bad:
            with self.assertRaises(agents_store.PathError, msg=repr(raw)):
                agents_store.clean_rel(raw)

    def test_ordinary_paths_pass_unchanged(self):
        for good in ("AGENTS.md", "양식.md", "a/b/c.txt", ".ai365/skills/report/SKILL.md", "my file (1).txt", "conference.txt",
                     "CONSOLE.txt", "com10.txt", ".gitignore", "가" * 80, "/".join(["d"] * 32)):
            self.assertEqual(agents_store.clean_rel(good), good)

    def test_skip_reasons(self):
        secret = agents_store.REASON_SECRET
        cases = {".git/config": agents_store.REASON_DIR, "a/node_modules/x.js": agents_store.REASON_DIR,
                 "x/.venv/y": agents_store.REASON_DIR, "__pycache__/a.pyc": agents_store.REASON_DIR,
                 "Sub/.GIT/HEAD": agents_store.REASON_DIR, ".env": secret,
                 ".env.local": secret, "sub/.ENV": secret, "env.txt": None,
                 ".gitignore": None, "node_modules.txt": None,
                 # 수정 라운드 X2: 비밀 폴더 · 비밀 파일(대소문자 무시) · 연결 파일 / fix round X2: secrets and the link file
                 ".ssh/config": secret, "Home/.AWS/credentials": secret, ".gnupg/pubring.kbx": secret, ".env/prod.txt": secret,
                 "cert.PEM": secret, "keys/server.key": secret, "a.pfx": secret, "b.P12": secret, "vault.kdbx": secret,
                 "id_rsa": secret, "id_rsa.pub": secret, "ID_ED25519": secret, ".npmrc": secret, ".PyPIrc": secret,
                 ".netrc": secret, "credentials.json": secret, "Credentials": secret, "app.keystore": secret,
                 "keyboard.md": None, "monkey.txt": None, "sshnotes.md": None, "my.pem.md": None,
                 ".ai365/agent.json": agents_store.REASON_LINKFILE, ".AI365/Agent.JSON": agents_store.REASON_LINKFILE,
                 ".ai365/agent.md": None}
        for rel, want in cases.items():
            self.assertEqual(agents_store.skip_reason(rel), want, rel)
        self.assertEqual(agents_store.REASON_ENV, "비밀 파일은 넣지 않습니다")

    def test_unencodable_names_are_refused_not_crashing(self):
        # 리눅스의 깨진 바이트 이름(서로게이트)은 다른 예외가 아니라 PathError(수정 라운드 R14) / surrogate names raise PathError
        for raw in ("a\ud800b", "\udcff.txt", "d/\udc80/x.md"):
            with self.assertRaises(agents_store.PathError, msg=repr(raw)):
                agents_store.clean_rel(raw)


class BundleTests(StoreCase):
    def test_bundles_live_next_to_the_temp_db(self):
        self.assertEqual(agents_store.agents_root(), Path(db.DB_PATH).resolve().parent / "agents")
        self.assertFalse(str(agents_store.agents_root()).lower().startswith(str(REPO_DATA).lower()))
        meta = agents_store.new_staging("", "ag_x", "browser", "proj")
        self.assertTrue(agents_store.staging_files_dir(meta["id"]).is_dir())
        self.assertRegex(meta["id"], r"^bdl_[0-9a-f]{32}$")
        self.assertTrue(str(agents_store.staging_files_dir(meta["id"])).startswith(str(agents_store.agents_root())))

    def test_copy_folder_filters_and_caps(self):
        # os.walk 는 뿌리 파일 → 하위 폴더(이름순) 순서다 / os.walk yields the root files, then subfolders by name
        root = self.tree({"AGENTS.md": "# 지시\n", "양식.md": "1. 제목\n", ".env": "SECRET=1\n", ".env.local": "x",
                          ".git/config": "[core]", "node_modules/a.js": "x", "sub/__pycache__/x.pyc": "x",
                          ".venv/lib.py": "x", ".ai365/skills/report/SKILL.md": "# 보고\n절차", "big.bin": b"0" * 600,
                          "data/a1.txt": "1" * 100, "data/a2.txt": "2" * 100, "data/a3.txt": "3" * 100,
                          "data/z.txt": "z" * 50, "data/zz.txt": "y" * 10})
        meta = agents_store.new_staging("", "ag_x", "local", "proj")
        with patch.object(agents_store, "FILE_MAX_BYTES", 500), patch.object(agents_store, "TOTAL_MAX_BYTES", 200), \
                patch.object(agents_store, "FILES_MAX", 5):
            meta = agents_store.copy_folder(meta["id"], root)
        summary = agents_store.staging_summary(meta)
        reasons = {s["path"]: s["reason"] for s in summary["skipped"]}
        # 개수 한도(5개)에 닿으면 남은 것은 훑지 않는다(수정 라운드 R14: sub 폴더는 보지 않았다, 사유는 화면이 아는 '300개 초과')
        # the walk stops at the count cap (R14: sub is never visited; the reason is the count wording the screen knows)
        self.assertEqual(reasons, {".env": agents_store.REASON_ENV, ".env.local": agents_store.REASON_ENV,
                                   ".git": agents_store.REASON_DIR, "node_modules": agents_store.REASON_DIR,
                                   ".venv": agents_store.REASON_DIR,
                                   "big.bin": agents_store.REASON_BIG, "data/a2.txt": agents_store.REASON_TOTAL,
                                   "data/a3.txt": agents_store.REASON_TOTAL, "data/zz.txt": agents_store.REASON_COUNT})
        files_dir = agents_store.staging_files_dir(meta["id"])
        copied = sorted(p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file())
        self.assertEqual(copied, [".ai365/skills/report/SKILL.md", "AGENTS.md", "data/a1.txt", "data/z.txt", "양식.md"])
        self.assertEqual((summary["files"], summary["bytes"]), (5, 9 + 10 + 15 + 100 + 50))
        self.assertEqual([r["path"] for r in summary["included"]], copied)   # X2: 경로순 / X2: by path
        self.assertEqual(summary["included"][1], {"path": "AGENTS.md", "bytes": 9})

    def test_copy_folder_skips_secrets_and_the_link_file(self):
        root = self.tree({".ai365/agent.md": "지시", ".ai365/agent.json": '{"id": "agt_0123456789"}', "id_rsa": "KEY",
                          ".ssh/known_hosts": "x", "cert.pem": "x", "credentials.json": "{}", "notes.md": "ok",
                          ".AWS/config": "x"})
        meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        files_dir = agents_store.staging_files_dir(meta["id"])
        copied = sorted(p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file())
        self.assertEqual(copied, [".ai365/agent.md", "notes.md"])
        reasons = {s["path"]: s["reason"] for s in meta["skipped"]}
        self.assertEqual(reasons, {".ssh": agents_store.REASON_SECRET, ".AWS": agents_store.REASON_SECRET,
                                   "id_rsa": agents_store.REASON_SECRET, "cert.pem": agents_store.REASON_SECRET,
                                   "credentials.json": agents_store.REASON_SECRET})   # agent.json 은 알리지도 않는다 / not listed

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO 가 없는 OS / no FIFOs here")
    def test_copy_folder_never_opens_a_fifo(self):
        root = self.tree({"a.md": "a"})
        os.mkfifo(os.path.join(root, "pipe"))
        t0 = time.monotonic()
        meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        self.assertLess(time.monotonic() - t0, 5)
        self.assertIn({"path": "pipe", "reason": agents_store.REASON_UNREADABLE}, meta["skipped"])

    def test_copy_folder_stops_walking_at_the_entry_cap(self):
        root = self.tree({f"d{i}/f{j}.txt": "x" for i in range(3) for j in range(4)})
        with patch.object(agents_store, "WALK_MAX", 5):
            meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        self.assertEqual(len(meta["files"]), 5)
        self.assertEqual([s["reason"] for s in meta["skipped"]], [agents_store.REASON_COUNT])
        with patch.object(agents_store, "TOTAL_MAX_BYTES", 3):   # 크기 한도면 '전체 30MB 초과' / the size cap gives the total wording
            meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        self.assertEqual((len(meta["files"]), [s["reason"] for s in meta["skipped"]]), (3, [agents_store.REASON_TOTAL]))

    def test_copy_folder_leaves_out_the_server_data_folder(self):
        root = self.tree({"AGENTS.md": "a", "data/ai365.db": "DB", "data/agents/x.txt": "x", "docs/a.md": "d"})
        # 묶음 뿌리는 그대로 두고(ROOT 이음새) 서버 데이터 폴더만 이 프로젝트의 data 로 본다 / only the data folder moves
        with patch.object(agents_store, "ROOT", str(agents_store.agents_root())), \
                patch.object(agents_store, "data_dir", return_value=Path(root) / "data"):
            meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
            files_dir = agents_store.staging_files_dir(meta["id"])
            copied = sorted(p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file())
        self.assertEqual(copied, ["AGENTS.md", "docs/a.md"])
        self.assertIn({"path": "data", "reason": agents_store.REASON_DIR}, meta["skipped"])

    def test_copy_folder_skips_links_leaving_the_folder(self):
        root = self.tree({"AGENTS.md": "a"})
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        with open(os.path.join(outside, "secret.txt"), "w", encoding="utf-8") as f:
            f.write("밖")
        try:
            os.symlink(outside, os.path.join(root, "linkdir"), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("이 PC 에서는 심볼릭 링크를 만들 수 없습니다 / symlinks unavailable")
        meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        files_dir = agents_store.staging_files_dir(meta["id"])
        self.assertFalse((files_dir / "linkdir" / "secret.txt").exists())
        self.assertIn({"path": "linkdir", "reason": agents_store.REASON_LINK}, meta["skipped"])

    def test_put_file_rules_overwrite_and_owner(self):
        meta = agents_store.new_staging("7", "ag_x", "browser", "proj")
        bid = meta["id"]
        self.assertEqual(agents_store.put_file(bid, "7", "Report.md", b"12345"), {"ok": True, "bytes": 5})
        self.assertEqual(agents_store.put_file(bid, "7", "report.md", b"12"), {"ok": True, "bytes": 2})   # 같은 파일 / same file
        st = agents_store.staging_summary(agents_store.get_staging(bid, "7"))
        self.assertEqual((st["files"], st["bytes"]), (1, 2))
        self.assertEqual((agents_store.staging_files_dir(bid) / "Report.md").read_bytes(), b"12")   # 처음 이름 / first name kept
        self.assertEqual(agents_store.put_file(bid, "7", ".env", b"x")["reason"], agents_store.REASON_ENV)
        self.assertEqual(agents_store.put_file(bid, "7", "node_modules/a.js", b"x")["reason"], agents_store.REASON_DIR)
        with patch.object(agents_store, "FILE_MAX_BYTES", 10):
            self.assertEqual(agents_store.put_file(bid, "7", "big.txt", b"x" * 11),
                             {"ok": False, "bytes": 0, "reason": agents_store.REASON_BIG})
        with patch.object(agents_store, "FILES_MAX", 2):
            self.assertTrue(agents_store.put_file(bid, "7", "b.txt", b"b")["ok"])
            self.assertEqual(agents_store.put_file(bid, "7", "c.txt", b"c")["reason"], agents_store.REASON_COUNT)
            self.assertTrue(agents_store.put_file(bid, "7", "B.TXT", b"bb")["ok"])   # 덮어쓰기는 개수에 안 든다 / overwrite
        with patch.object(agents_store, "TOTAL_MAX_BYTES", 6):
            self.assertEqual(agents_store.put_file(bid, "7", "d.txt", b"dddd")["reason"], agents_store.REASON_TOTAL)
        with self.assertRaises(LookupError):
            agents_store.put_file(bid, "", "x.txt", b"x")   # 남의 묶음 / someone else's bundle
        skipped = agents_store.staging_summary(agents_store.get_staging(bid, "7"))["skipped"]
        self.assertIn({"path": ".env", "reason": agents_store.REASON_ENV}, skipped)
        self.assertFalse((agents_store.staging_files_dir(bid) / ".env").exists())

    def test_put_file_refuses_the_link_file_without_listing_it(self):
        bid = agents_store.new_staging("7", "ag_x", "browser", "proj")["id"]
        out = agents_store.put_file(bid, "7", ".ai365/agent.json", b'{"id": "agt_0123456789"}')
        self.assertEqual(out, {"ok": False, "bytes": 0, "reason": agents_store.REASON_LINKFILE})
        self.assertFalse((agents_store.staging_files_dir(bid) / ".ai365" / "agent.json").exists())
        self.assertEqual(agents_store.staging_summary(agents_store.get_staging(bid, "7"))["skipped"], [])

    def test_four_concurrent_uploads_with_readers_keep_disk_and_meta_together(self):
        # 수정 라운드 R4(검토자 t_race · t_race2): 화면처럼 4개가 동시에 올리고, 다른 요청의 사전 확인(잠금 안)이 함께 돈다
        # Fix round R4 (the reviewer's t_race and t_race2): four uploads at once, like the screen, with locked pre-checks alongside
        import collections
        import threading
        bid = agents_store.new_staging("7", "ag_x", "browser", "proj")["id"]
        names = [f"dir{i % 7}/f{i:04d}.txt" for i in range(300)]
        idx, lk, res = [0], threading.Lock(), collections.Counter()
        stop = threading.Event()

        def reader():
            while not stop.is_set():
                res["read-none" if agents_store.get_staging_locked(bid, "7") is None else "read-ok"] += 1

        def worker():
            while True:
                with lk:
                    if idx[0] >= len(names):
                        return
                    rel = names[idx[0]]
                    idx[0] += 1
                if agents_store.get_staging_locked(bid, "7") is None:
                    res["404"] += 1
                    continue
                try:
                    out = agents_store.put_file(bid, "7", agents_store.clean_rel(rel), b"x" * 2000)
                    res["ok" if out.get("ok") else "rule"] += 1
                except OSError as e:
                    res["oserror " + str(getattr(e, "winerror", ""))] += 1
        readers = [threading.Thread(target=reader) for _ in range(2)]
        workers = [threading.Thread(target=worker) for _ in range(4)]
        for t in readers + workers:
            t.start()
        for t in workers:
            t.join(60)
        stop.set()
        for t in readers:
            t.join(10)
        self.assertEqual((res["ok"], res["404"], res["rule"], res["read-none"]), (300, 0, 0, 0), dict(res))
        d = agents_store.staging_files_dir(bid)
        disk = sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file())
        meta = agents_store.get_staging(bid, "7")
        self.assertEqual(len(disk), 300)
        self.assertEqual(sorted(v["path"] for v in meta["files"].values()), disk)
        self.assertEqual(meta["bytes"], 300 * 2000)
        self.assertEqual([p.name for p in d.parent.iterdir() if p.name.endswith((".tmp", ".part"))], [])

    def test_meta_swap_retries_sharing_violations_and_a_failed_meta_write_leaves_no_file(self):
        bid = agents_store.new_staging("7", "ag_x", "browser", "proj")["id"]
        real = os.replace
        fails = {"n": 2}

        def flaky(src, dst):
            if str(dst).endswith("meta.json") and fails["n"] > 0:
                fails["n"] -= 1
                raise PermissionError(13, "sharing violation")
            return real(src, dst)
        with patch("app.agents_store.os.replace", side_effect=flaky), patch.object(agents_store, "REPLACE_WAIT_SEC", 0.001):
            self.assertEqual(agents_store.put_file(bid, "7", "a.txt", b"aaa"), {"ok": True, "bytes": 3})   # 두 번 실패 뒤 성공
        self.assertEqual(fails["n"], 0)
        with patch.object(agents_store, "_write_meta", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                agents_store.put_file(bid, "7", "b.txt", b"bbb")
        d = agents_store.staging_files_dir(bid)
        self.assertEqual(sorted(p.name for p in d.rglob("*") if p.is_file()), ["a.txt"])   # b.txt · 임시 파일 없음 / no b.txt nor temp
        self.assertEqual(list(agents_store.get_staging(bid, "7")["files"]), ["a.txt"])

        def swap_fails(src, dst):
            if str(src).endswith(".part"):
                raise PermissionError(13, "held")
            return real(src, dst)
        with patch("app.agents_store.os.replace", side_effect=swap_fails), patch.object(agents_store, "REPLACE_WAIT_SEC", 0.001):
            with self.assertRaises(OSError):
                agents_store.put_file(bid, "7", "c.txt", b"ccc")
        self.assertEqual(sorted(agents_store.get_staging(bid, "7")["files"]), ["a.txt"])   # meta 를 되돌렸다 / meta restored
        self.assertEqual(sorted(p.name for p in d.rglob("*") if p.is_file()), ["a.txt"])

    def test_each_person_keeps_five_live_staging_bundles(self):
        made = []
        for i in range(agents_store.STAGING_PER_USER):
            made.append(agents_store.new_staging("7", "ag_x", "browser", "proj")["id"])
            time.sleep(0.002)
        other = agents_store.new_staging("8", "ag_y", "browser", "proj")["id"]
        newest = agents_store.new_staging("7", "ag_x", "browser", "proj")["id"]
        self.assertIsNone(agents_store.get_staging(made[0], "7"))                      # 가장 오래된 것을 치웠다 / the oldest went
        self.assertTrue(all(agents_store.get_staging(b, "7") for b in made[1:] + [newest]))
        self.assertIsNotNone(agents_store.get_staging(other, "8"))                     # 남의 것은 그대로 / others untouched
        live = [b for _t, b in agents_store._live_staging("7")]   # noqa: SLF001
        held = [agents_store.lock_for("bdl:" + b) for b in live]
        for lk in held:
            lk.acquire()
        try:
            with self.assertRaises(agents_store.StagingFull):
                agents_store.new_staging("7", "ag_x", "browser", "proj")
        finally:
            for lk in held:
                lk.release()

    def test_the_periodic_staging_sweeper_runs_in_the_background(self):
        self.assertIsNotNone(agents_store._SWEEPER)   # noqa: SLF001
        self.assertTrue(agents_store._SWEEPER.is_alive())   # noqa: SLF001
        self.assertTrue(agents_store._SWEEPER.daemon)   # noqa: SLF001

    def test_staging_expires_after_an_hour_and_is_cleaned(self):
        meta = agents_store.new_staging("", "ag_x", "browser", "proj")
        self.assertIsNotNone(agents_store.get_staging(meta["id"], ""))
        self.assertIsNone(agents_store.get_staging(meta["id"], "7"))
        self.assertIsNone(agents_store.get_staging("bdl_" + "0" * 32, ""))
        self.assertIsNone(agents_store.get_staging("../../etc", ""))
        later = time.time() + agents_store.STAGING_TTL_SEC + 5
        with patch("app.agents_store.time.time", return_value=later):
            self.assertIsNone(agents_store.get_staging(meta["id"], ""))
        self.assertEqual(agents_store.cleanup_staging(now=later), 1)
        self.assertFalse(agents_store.staging_files_dir(meta["id"]).exists())


class ManifestTests(StoreCase):
    GOOD = {"name": "사업부 자료 조사", "description": "경쟁사를 조사합니다",
            "buttons": [{"label": "경쟁사 조사", "prompt": "경쟁사를 조사해 줘", "x": 1}],
            "tools": {"web": True, "files": True, "connectors": [], "code": False, "zzz": 1},
            "folder": "optional", "model": "", "effort": "auto", "unknown": "drop"}

    def test_strict_normalizes_and_drops_unknown_keys(self):
        m = agents_store.normalize_manifest(self.GOOD, "")
        self.assertEqual(m, {"name": "사업부 자료 조사", "description": "경쟁사를 조사합니다",
                             "buttons": [{"label": "경쟁사 조사", "prompt": "경쟁사를 조사해 줘"}],
                             "tools": {"web": True, "files": True, "connectors": [], "code": False},
                             "folder": "optional", "model": "", "effort": "auto"})
        off = agents_store.normalize_manifest({**self.GOOD, "tools": {"web": False, "files": False}, "folder": "required"}, "")
        self.assertEqual(off["folder"], "none")   # files false → none
        self.assertEqual(agents_store.normalize_manifest({"name": "a", "tools": {"files": True}}, "")["folder"], "optional")

    def test_strict_refuses_out_of_range(self):
        bad = [None, [], {"name": ""}, {"name": "가" * 41}, {**self.GOOD, "description": "x" * 201},
               {**self.GOOD, "buttons": [{"label": "a", "prompt": "b"}] * 9},
               {**self.GOOD, "buttons": [{"label": "가" * 21, "prompt": "b"}]},
               {**self.GOOD, "buttons": [{"label": "a", "prompt": "x" * 1001}]},
               {**self.GOOD, "buttons": [{"label": "", "prompt": "b"}]}, {**self.GOOD, "buttons": ["x"]},
               {**self.GOOD, "buttons": "x"}, {**self.GOOD, "tools": {"web": "yes"}}, {**self.GOOD, "tools": []},
               {**self.GOOD, "tools": {"connectors": "x"}}, {**self.GOOD, "tools": {"connectors": ["cn_nope"]}},
               {**self.GOOD, "folder": "sometimes"}, {**self.GOOD, "model": "gpt-9"}, {**self.GOOD, "effort": "max"},
               {**self.GOOD, "name": 5}]
        for raw in bad:
            with self.assertRaises(agents_store.ManifestError, msg=repr(raw)[:120]):
                agents_store.normalize_manifest(raw, "")

    def test_connectors_need_an_enabled_tool_the_owner_may_use(self):
        known = {"cn_a": {"id": "cn_a"}, "cn_b": {"id": "cn_b"}}
        with patch("app.agentic_mcp.get", side_effect=lambda cid: known.get(cid)), \
                patch("app.agentic_tools.allowed_connector_ids", side_effect=lambda o: None if o == "" else {"cn_a"}):
            m = agents_store.normalize_manifest({**self.GOOD, "tools": {"connectors": ["cn_a", "cn_b", "cn_a"]}}, "")
            self.assertEqual(m["tools"]["connectors"], ["cn_a", "cn_b"])
            with self.assertRaises(agents_store.ManifestError):
                agents_store.normalize_manifest({**self.GOOD, "tools": {"connectors": ["cn_b"]}}, "7")
            lenient = agents_store.normalize_manifest({**self.GOOD, "tools": {"connectors": ["cn_b", "cn_a"]}}, "7", strict=False)
            self.assertEqual(lenient["tools"]["connectors"], ["cn_a"])

    def test_lenient_trims_instead_of_refusing(self):
        m = agents_store.normalize_manifest({"name": "", "description": "x" * 300, "buttons": [{"label": "가" * 30, "prompt": "p"},
                                                                                             {"label": "", "prompt": "p"}, "x"],
                                             "tools": {"web": 1}, "folder": "odd", "model": "gpt-9", "effort": "max"},
                                            "", strict=False, default_name="샘플 폴더")
        self.assertEqual(m["name"], "샘플 폴더")
        self.assertEqual(len(m["description"]), 200)
        self.assertEqual(m["buttons"], [{"label": "가" * 20, "prompt": "p"}])
        self.assertEqual((m["tools"]["web"], m["folder"], m["model"], m["effort"]), (True, "none", "", "auto"))


class VersionTests(StoreCase):
    def staged(self, files: dict, owner: str = "") -> str:
        meta = agents_store.new_staging(owner, "ag_x", "browser", "proj")
        for rel, data in files.items():
            agents_store.put_file(meta["id"], owner, rel, data.encode("utf-8"))
        return meta["id"]

    def test_versions_preview_overwrite_and_numbering(self):
        ag = agents_store.create_agent("", "에이전트", "설명")
        self.assertRegex(ag["id"], r"^agt_[0-9a-f]{10}$")
        self.assertEqual((ag["status"], ag["current_version"]), ("draft", 0))
        m = agents_store.normalize_manifest({"name": "에이전트"}, "")
        v0 = agents_store.write_version(ag["id"], 0, self.staged({"AGENTS.md": "첫 써 보기"}), m)
        v0b = agents_store.write_version(ag["id"], 0, self.staged({"AGENTS.md": "둘째 써 보기", "b.md": "b"}), m)
        self.assertNotEqual(v0["token"], v0b["token"])
        self.assertEqual((v0b["files"], agents_store.read_instructions(agents_store.bundle_dir(ag["id"], 0))[1]), (2, "둘째 써 보기"))
        self.assertEqual(agents_store.next_version_number(ag["id"]), 1)
        agents_store.write_version(ag["id"], 1, self.staged({"AGENTS.md": "v1"}), m, "첫 배포")
        self.assertEqual(agents_store.next_version_number(ag["id"]), 2)
        self.assertEqual([v["n"] for v in agents_store.list_versions(ag["id"])], [1])
        self.assertTrue(str(agents_store.bundle_dir(ag["id"], 1)).startswith(str(agents_store.agents_root())))
        with self.assertRaises(ValueError):
            agents_store.bundle_dir("../x", 1)

    def test_write_version_rechecks_the_limits_on_disk(self):
        ag = agents_store.create_agent("", "에이전트", "")
        m = agents_store.normalize_manifest({"name": "에이전트"}, "")
        bid = self.staged({"a.md": "a"})
        (agents_store.staging_files_dir(bid) / "extra.md").write_text("몰래 넣은 파일", encoding="utf-8")   # meta 밖 / outside meta
        with patch.object(agents_store, "FILES_MAX", 1):
            with self.assertRaises(agents_store.BundleLimitError):
                agents_store.write_version(ag["id"], 1, bid, m)
        self.assertFalse(agents_store.bundle_dir(ag["id"], 1).exists())
        self.assertIsNone(agents_store.get_version(ag["id"], 1))

    def test_preview_overwrite_moves_the_old_folder_aside_and_never_half_deletes(self):
        # 수정 라운드 R8(검토자 t_copy): 옛 판 폴더를 옆으로 옮기지 못하면(쥔 파일) 옛 판은 그대로, 새 판을 못 넣으면 옛 판을 되돌린다
        # Fix round R8 (the reviewer's t_copy): an old folder that cannot move aside stays intact; a failed swap puts it back
        ag = agents_store.create_agent("", "에이전트", "")
        m = agents_store.normalize_manifest({"name": "에이전트"}, "")
        agents_store.write_version(ag["id"], 0, self.staged({"AGENTS.md": "OLD", "a/1.md": "1", "z.md": "z"}), m)
        dst = agents_store.bundle_dir(ag["id"], 0)

        def tree():
            return sorted(p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file())
        real = os.replace
        new_bid = self.staged({"AGENTS.md": "NEW"})
        with patch("app.agents_store.os.replace", side_effect=PermissionError(5, "held")), \
                patch.object(agents_store, "REPLACE_WAIT_SEC", 0.001):
            with self.assertRaises(OSError):
                agents_store.write_version(ag["id"], 0, new_bid, m)
        self.assertEqual(tree(), ["AGENTS.md", "a/1.md", "z.md"])
        self.assertEqual((dst / "AGENTS.md").read_text(encoding="utf-8"), "OLD")
        calls = {"n": 0}

        def second_fails(src, d):
            calls["n"] += 1
            if calls["n"] == 2:   # 옛 판은 옮겼고 새 판을 넣다 실패 / the old moved aside, the new one fails to go in
                raise PermissionError(5, "held")
            return real(src, d)
        with patch("app.agents_store.os.replace", side_effect=second_fails), \
                patch.object(agents_store, "REPLACE_TRIES", 1):
            with self.assertRaises(OSError):
                agents_store.write_version(ag["id"], 0, new_bid, m)
        self.assertEqual((dst / "AGENTS.md").read_text(encoding="utf-8"), "OLD")
        agents_store.write_version(ag["id"], 0, self.staged({"AGENTS.md": "NEW", "b.md": "b"}), m)
        self.assertEqual(tree(), ["AGENTS.md", "b.md"])
        self.assertEqual([p.name for p in dst.parent.iterdir() if p.name != "files"], [])   # 임시 · 옛 폴더 없음 / no leftovers

    def test_instructions_prefer_agent_md_case_insensitive_and_read_cp949(self):
        root = os.path.join(self.tmp, "inst")
        os.makedirs(os.path.join(root, ".AI365"))
        Path(root, "AGENTS.md").write_text("에이전틱 규칙", encoding="utf-8")
        Path(root, ".AI365", "Agent.MD").write_bytes("에이전트 지시".encode("cp949"))
        self.assertEqual(agents_store.read_instructions(root), (".AI365/Agent.MD", "에이전트 지시"))
        self.assertEqual(agents_store.instruction_warnings(root), [])
        os.remove(os.path.join(root, ".AI365", "Agent.MD"))
        self.assertEqual(agents_store.read_instructions(root), ("AGENTS.md", "에이전틱 규칙"))
        os.remove(os.path.join(root, "AGENTS.md"))
        Path(root, "ai365.MD").write_text("\ufeff오래된 지시", encoding="utf-8")
        self.assertEqual(agents_store.read_instructions(root), ("ai365.MD", "오래된 지시"))
        os.remove(os.path.join(root, "ai365.MD"))
        self.assertEqual(agents_store.read_instructions(root), ("", ""))
        self.assertEqual(agents_store.instruction_warnings(root), ["지시문 파일(.ai365/agent.md)이 없습니다"])

    def test_agent_json_link_is_mine_only(self):
        mine = agents_store.create_agent("7", "내 것", "")
        other = agents_store.create_agent("", "남의 것", "")
        folder = os.path.join(self.tmp, "f")
        os.makedirs(folder)
        self.assertTrue(agents_store.write_agent_json(folder, mine["id"]))
        self.assertEqual(json.loads(Path(folder, ".ai365", "agent.json").read_text(encoding="utf-8")), {"id": mine["id"]})
        self.assertEqual(agents_store.linked_agent(agents_store.read_agent_json(folder), "7"),
                         {"id": mine["id"], "name": "내 것", "status": "draft", "current_version": 0})
        self.assertIsNone(agents_store.linked_agent(agents_store.read_agent_json(folder), ""))
        agents_store.write_agent_json(folder, other["id"])
        self.assertIsNone(agents_store.linked_agent(agents_store.read_agent_json(folder), "7"))
        Path(folder, ".ai365", "agent.json").write_text("{bad json", encoding="utf-8")
        self.assertIsNone(agents_store.read_agent_json(folder))
        Path(folder, ".ai365", "agent.json").write_text(json.dumps({"id": "../../x"}), encoding="utf-8")
        self.assertIsNone(agents_store.read_agent_json(folder))
        self.assertFalse(agents_store.write_agent_json(folder, "not-an-id"))


if __name__ == "__main__":
    unittest.main()
