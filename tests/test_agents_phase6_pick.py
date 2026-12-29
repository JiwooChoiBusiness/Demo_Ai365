# -*- coding: utf-8 -*-
"""6차 F(2026-12-27, 넣을 파일 고르기 · 서버 쪽): 추천 규칙(agents_store.suggest_files: 맞춤 표 · 오탐 표 · .ai365 · 대체 지시문 · include ·
쓸 수 없는 경로 · NFD · 글 상한 · 속도) · 훑기(scan_folder: 모양 · 거르기 · 시험 산출물 · 링크 · 정션 · 상한 · 서버 데이터 폴더 · test_result) ·
POST /api/agents/scan(화면의 가짜 서버와 같은 키 · 타입, 권한 · 소유자 · 원격) · POST /api/agents/suggest(같은 폴더를 두 길로: 훑기와 같은
결과, 모양 검사) · POST /api/agents/bundles 의 include(정상 · 폴더 · 탈출 · 링크 · 거른 파일 · 없는 파일 · include 없음 = 종전) ·
.ai365/agent.json 의 include 왕복(서버 모양 · 화면의 들여 쓴 모양) · 시험 산출물 제외 · 깃발 file_pick · 3단계용 bundle_suggested.
6차 G 후속: 시험 정의 .ai365/tests.json 도 훑기 · 추천 · 묶기(include 있음 · 없음) · 올리기에서 '시험 파일은 넣지 않습니다'(시험 묶음 = 배포 묶음).
실 DB · 실 data/ · 네트워크 · 실제 모델 없음.

Phase 6 F (2026-12-27, choosing the files, server side): the suggestion rule (agents_store.suggest_files: the hit table, the
false-positive table, .ai365, the fallback instruction file, include, unusable paths, NFD, the text cap, speed), the scan
(scan_folder: shape, filters, test outputs, links, junctions, the cap, the server data folder, test_result), POST
/api/agents/scan (the same keys and types as the screen's stub server; permissions, ownership, remote), POST /api/agents/suggest
(one folder two ways: the same result as the scan; shape checks), include on POST /api/agents/bundles (normal, folders, escapes,
links, skipped files, missing files, no include = as before), the include round trip through .ai365/agent.json (the server's
shape and the screen's indented one), test outputs left out, the file_pick flag and bundle_suggested for phase 3. Phase 6 G
follow-up: the test definitions .ai365/tests.json are '시험 파일은 넣지 않습니다' too in scans, suggestions, bundles (with and
without include) and uploads (the test bundle equals the deploy bundle). No real DB, no real data/, no network, no real model."""
import asyncio
import inspect
import json
import os
import random
import re
import shutil
import tempfile
import time
import unicodedata
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from db_fixture import isolate_db
from test_agents_api import MANIFEST, REMOTE, AgentsCase
from app import agentic_store, agents_api, agents_store

# 6차 F 검토 2차의 재현: 31단계 깊이 경로 2,996개(조각이 모두 'aaaa' + 한 글자, 194자) + 지시문 · 스킬 둘, 글은 'aaaa' + a 40개를 되풀이한
# 10만 자를 세 파일에. 고치기 전 suggest_files 29.6초 / the phase-6 F review round 2 repro: 2,996 paths 31 folders deep (segments
# 'aaaa' plus one character, 194 characters) plus the instructions and two skills, with 100,000 characters of 'aaaa' + 40 a's
# repeated in all three texts; 29.6 s in suggest_files before the fix
DEEP_HEADS = [".ai365/agent.md", ".ai365/skills/a/SKILL.md", ".ai365/skills/b/SKILL.md"]


def deep_paths(seed: int = 7) -> list:
    rng = random.Random(seed)

    def seg() -> str:
        return "aaaa" + rng.choice("abcdefghijklmnopqrstuvwxyz0123456789")
    return DEEP_HEADS + ["/".join(seg() for _ in range(31)) + "/" + seg() + ".md" for _ in range(2996)]


DEEP_TEXT = (("aaaa" + "a" * 40 + " ") * 3000)[:100000]

FOLDER = [".ai365/agent.md", ".ai365/skills/report/SKILL.md", ".ai365/memory.md", ".ai365/agent.json", ".ai365/test-result.json",
          ".ai365/test-output/기본/out.md", "AGENTS.md", "README.md", "data.md", "a.md", "a", "b/x.txt", "2024/report.md",
          "자료/주간보고 템플릿(최종).pdf", "자료/주간보고 템플릿.pdf", "자료/주간보고 템플릿 (2).pdf", "자료/[구]주간보고 템플릿.pdf",
          "자료/주간보고_양식.docx", "자료/일일보고_1215.pdf", "자료/기타.md", "자료/양식.md", "자료/sub/깊은.md", "참고/양식.md",
          "양식.md", "templates/basic.html", "templates/extra.html", "data/raw.csv", "data/notes.txt",
          "주간보고 참조자료/예시1.md", "주간보고 참조자료/예시2.md", "참조자료/메모.md", "일일보고/1215.pdf", "일일보고/1216.pdf",
          "결과보고서/r.md", "e-mail/x.txt", "PowerPoint/x.pptx", "old-x.md", "x.md", "a.md.bak", "notes/keep.md", "notes/skip.md",
          "notes/keep.md.bak", "Docs/Guide.MD", "Makefile", ".env"]
JARYO = sorted(p for p in FOLDER if p.startswith("자료/"))
TPL = ["templates/basic.html", "templates/extra.html"]
YANGSIK = ["양식.md", "자료/양식.md", "참고/양식.md"]
TEMPLATE_PDF = ["자료/주간보고 템플릿(최종).pdf"]
DAILY = ["일일보고/1215.pdf", "일일보고/1216.pdf"]
REFS = ["주간보고 참조자료/예시1.md", "주간보고 참조자료/예시2.md"]

# 맞아야 하는 것(놓침을 막는다) / must be found (no misses): (이름, 지시문 글, .ai365 밖에서 기대하는 추천) / (name, text, expected)
HITS = [
    ("full path", "자료/양식.md 를 읽는다", ["자료/양식.md"]),
    ("a bare name finds every file of that name", "양식.md 를 따른다", YANGSIK),
    ("Korean name with spaces and brackets in backticks", "`주간보고 템플릿(최종).pdf` 를 따른다", TEMPLATE_PDF),
    ("a particle glued to the name", "일일보고_1215.pdf를 읽고", ["자료/일일보고_1215.pdf"]),
    ("a backslash path", "자료\\주간보고 템플릿(최종).pdf 를 본다", TEMPLATE_PDF),
    ("an absolute Windows path counts for the deepest candidate only", "C:\\Users\\me\\proj\\자료\\양식.md", ["자료/양식.md"]),
    ("an unknown directory: only the root file of that name", "x/양식.md", ["양식.md"]),
    ("curly quotes", "“기타.md” 를 참고", ["자료/기타.md"]),
    ("single quotes", "'기타.md'", ["자료/기타.md"]),
    ("a markdown link with %20", "[템플릿](자료/주간보고%20템플릿(최종).pdf)", TEMPLATE_PDF),
    ("a markdown-escaped underscore", "일일보고\\_1215.pdf", ["자료/일일보고_1215.pdf"]),
    ("case-insensitive", "docs/guide.md 를 따른다", ["Docs/Guide.MD"]),
    ("a ./ prefix", "./data/raw.csv", ["data/raw.csv"]),
    ("a full stop right after the name", "x.md.", ["x.md"]),
    ("angle brackets", "<자료/기타.md>", ["자료/기타.md"]),
    ("a one-character stem with its extension", "a.md 를 본다", ["a.md"]),
    ("the folder slash form in backticks", "`templates/` 의 틀", TPL),
    ("a folder with 폴더", "templates 폴더의 틀", TPL),
    ("a folder with 폴더 and no space", "templates폴더의 틀", TPL),
    ("a folder with 'folder'", "use the templates folder", TPL),
    ("a quoted folder", "'templates' 를 쓴다", TPL),
    ("a common-word folder with 폴더", "data 폴더의 원본", ["data/notes.txt", "data/raw.csv"]),
    ("a distinct folder name with a particle", "주간보고 참조자료에 있는 예시", ["주간보고 참조자료/예시1.md", "주간보고 참조자료/예시2.md"]),
    ("the slash form followed by a particle", "자료/에서 고른다", JARYO),
    ("a folder glob", "templates/*.html", TPL),
    ("a nested folder path", "자료/sub 폴더", ["자료/sub/깊은.md"]),
    ("a one-character folder in the slash form", "b/ 폴더의 것", ["b/x.txt"]),
    ("a digits folder in the slash form", "2024/ 의 보고", ["2024/report.md"]),
    ("a distinct stem", "일일보고_1215 를 참고", ["자료/일일보고_1215.pdf"]),
    ("a quoted stem", "`양식` 을 따른다", YANGSIK),
    ("an extensionless file in backticks", "`Makefile` 을 본다", ["Makefile"]),
    ("an extensionless file with 파일", "Makefile 파일", ["Makefile"]),
    # 6차 F 검토에서 나온 놓침 / misses found by the phase-6 F review
    ("a top-level folder ending an absolute path", "입력 폴더: `C:\\Users\\me\\Desktop\\주간보고_작업\\일일보고`", DAILY),
    ("a top-level folder ending a path, then 폴더", "C:\\work\\일일보고 폴더의 PDF", DAILY),
    ("a ./ folder", "`./templates` 의 틀", TPL),
    ("an absolute POSIX folder path", "`/home/me/proj/templates`", TPL),
    ("an extensionless root file ending a path", "C:\\proj\\Makefile 을 본다", ["Makefile"]),
    ("폴더 glued to a Hangul folder name", "일일보고폴더의 PDF 를 본다", DAILY),
    ("파일 glued to a distinct stem", "주간보고_양식파일을 따른다", ["자료/주간보고_양식.docx"]),
    ("《》 quotes", "《양식》 을 따른다", YANGSIK),
    ("〈〉 quotes", "〈양식〉", YANGSIK),
    ("a file:// address is a local path", "file:///C:/proj/자료/양식.md", ["자료/양식.md"]),
    ("a particle added after the review", "주간보고 참조자료에서부터 읽는다", REFS),
    ("a common-word folder with 폴더 after a 5-syllable word", "결과보고서 폴더에 둔다", ["결과보고서/r.md"]),
    ("a Windows copy name", "`주간보고 템플릿 (2).pdf` 를 본다", ["자료/주간보고 템플릿 (2).pdf"]),
]
# 맞지 않아야 하는 것(오탐을 막는다) / must not be found (no false positives): (이름, 글, 기대) / (name, text, expected)
MISSES = [
    ("one-character names alone", "b 를 고른다. plan b. `b`. a 와 a. 'a'", []),
    ("a.md inside data.md", "data.md 를 읽는다", ["data.md"]),
    ("x.md inside old-x.md", "old-x.md 를 본다", ["old-x.md"]),
    ("a.md.bak is another file", "a.md.bak 은 지운다", ["a.md.bak"]),
    ("a.md does not pull its backup a.md.bak", "a.md 를 본다", ["a.md"]),
    ("a nested path does not pull its backup", "notes/keep.md 를 본다", ["notes/keep.md"]),
    ("a nested path without extension does not pull the backup", "`notes/keep` 을 본다", ["notes/keep.md"]),
    ("common English words", "the data is clean and the templates are fine", []),
    ("a Latin folder name with a particle only", "templates를 쓴다", []),
    ("a common Korean word", "자료를 꼼꼼히 읽는다", []),
    ("a file inside a folder does not pull the folder", "자료/양식.md 만 읽는다", ["자료/양식.md"]),
    ("a distinct name continued by another syllable", "주간보고 참조자료집을 본다", []),
    ("a common stem", "양식에 맞춰 쓴다", []),
    ("a common stem followed by 파일", "기타 파일을 본다", []),
    ("a name under another directory", "참고/기타.md 를 본다", []),
    ("a longer folder name", "mytemplates/ 를 본다", []),
    ("the slash form followed by a non-particle word", "자료/의견.md 를 본다", []),
    ("web addresses", "https://example.com/a.md 와 https://github.com/x/README.md 참고", []),
    ("a digits-only folder name as a word", "2024년 실적을 본다", []),
    ("markdown bold is not a quote", "**자료**를 본다", []),
    ("Makefile as a plain word", "Makefile 을 실행", []),
    ("secrets, the link file and test outputs", ".env 와 .ai365/agent.json 과 .ai365/test-result.json, .ai365/test-output/", []),
    # 6차 F 검토에서 나온 오탐: 더 긴 이름 안의 이름, 한 낱말 이름 / false positives found by the review: a name inside a longer one, one-word names
    ("a stem inside a longer name with brackets", "`주간보고 템플릿(최종).pdf` 만 쓴다", TEMPLATE_PDF),
    ("a name inside a longer bracketed name", "`[구]주간보고 템플릿.pdf` 는 쓰지 않는다", ["자료/[구]주간보고 템플릿.pdf"]),
    ("a folder inside a longer folder name", "주간보고 참조자료 폴더의 예시", REFS),
    ("a 5-syllable compound noun in prose", "결과보고서를 작성해 둔다", []),
    ("a hyphenated common word", "e-mail 로 보낸다", []),
    ("a CamelCase brand", "PowerPoint 로 만든다", []),
    ("a common folder word glued to 파일", "참조자료파일을 본다", []),
]


def picked(text: str, include=(), paths=FOLDER, skill: str = "") -> list:
    """FOLDER 에서 .ai365 밖의 추천 / the suggestions outside .ai365 in FOLDER"""
    texts = {".ai365/agent.md": text}
    if skill:
        texts[".ai365/skills/report/SKILL.md"] = skill
    return [p for p in agents_store.suggest_files(paths, texts, include) if not p.lower().startswith(".ai365/")]


def write_tree(root: str, files: dict) -> str:
    for rel, data in files.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
    return root


def make_dir_link(target: str, link: str) -> bool:
    """폴더 링크: 심볼릭 링크, 안 되면 Windows 정션(권한 없이 된다) / a folder link: a symlink, else a Windows junction (no privilege)"""
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        try:
            import _winapi
            _winapi.CreateJunction(target, link)
            return True
        except (OSError, ImportError, AttributeError):
            return False
    return False


def make_file_link(target: str, link: str) -> bool:
    try:
        os.symlink(target, link)
        return True
    except (OSError, NotImplementedError):
        return False


# 화면(static/agentic.js 의 depScanBrowser)의 훑기를 옮긴 것: 같은 폴더를 '화면의 길'로 훑어 /suggest 에 보낼 값을 만든다
# A port of the screen's walk (depScanBrowser in static/agentic.js): walks the folder 'the screen's way' to build the /suggest body
DEP_SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".ssh", ".aws", ".gnupg", ".env"}
DEP_SECRET_FILE = re.compile(r"^(\.env.*|.*\.(pem|key|pfx|p12|kdbx|keystore)|id_rsa.*|id_ed25519.*|\.npmrc|\.pypirc|\.netrc|credentials.*)$",
                             re.IGNORECASE)
DEP_INSTR = (".ai365/agent.md", "agents.md", "ai365.md")
DEP_SKILL = re.compile(r"^\.ai365/skills/[^/]+/skill\.md$", re.IGNORECASE)


def screen_view(root: str) -> dict:
    paths, texts, include = [], {}, []
    for cur, dirs, names in os.walk(root):
        rel_dir = os.path.relpath(cur, root).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        dirs[:] = [d for d in dirs if d.lower() not in DEP_SKIP_DIRS]
        for n in names:
            rel = f"{rel_dir}/{n}" if rel_dir else n
            low, full = rel.lower(), os.path.join(cur, n)
            if low == ".ai365/agent.json":   # 목록에 없고 지난 include 만 읽는다 / not listed, only its include is read
                with open(full, encoding="utf-8-sig") as f:
                    link = json.load(f)
                include = [str(x) for x in link.get("include") or [] if x][:2000]
                continue
            if low.startswith(".ai365/test-output/") or low == ".ai365/test-result.json" or DEP_SECRET_FILE.match(n):
                continue
            size = os.path.getsize(full)
            if size > 5 * 1024 * 1024:
                continue
            paths.append(rel)
            if (low in DEP_INSTR or DEP_SKILL.match(rel)) and size <= 1024 * 1024:
                with open(full, "rb") as f:
                    texts[rel] = f.read().decode("utf-8")[:100000]
    return {"paths": paths, "texts": texts, "include": include}


# 화면 가짜 서버(tests/test_agentic_phase6_ui.cjs)의 scan 응답 모양 / the scan answer of the screen's stub server
STUB_SCAN = {
    "files": [{"path": ".ai365/agent.md", "bytes": 2100, "skip": "", "suggested": True},
              {"path": "node_modules/", "bytes": 0, "skip": "제외 폴더", "suggested": False}],
    "linked_agent": {"id": "agt_link000001", "name": "주간보고 에이전트", "status": "published", "version": 1},
    "warnings": ["지시문에 나온 파일 자료/없는파일.md 을(를) 찾지 못했습니다"],
    "test_result": {"at": "2026-12-27T01:20:00", "model": "gemini-4-hydrogen",
                    "tests": [{"name": "기본", "passed": 3, "failed": 0, "unknown": 0}]},
    "limits": {"max_files": 6, "max_bytes": 30 * 1024 * 1024, "max_file_bytes": 5 * 1024 * 1024},
}
TEST_RESULT = {"at": "2026-12-27T01:20:00", "model": "gemini-3.5-flash", "extra": "버린다",
               "tests": [{"name": "기본", "passed": 3, "failed": 0, "unknown": 0, "seconds": 12, "items": []},
                         {"name": "빈 폴더", "passed": 1, "failed": 1, "unknown": 0}]}


def type_shape(v):
    """값의 타입 모양(딕셔너리는 키별, 목록은 첫 항목) / the type shape of a value (dicts per key, lists by their first item)"""
    if isinstance(v, dict):
        return {k: type_shape(x) for k, x in v.items()}
    if isinstance(v, list):
        return [type_shape(v[0])] if v else []
    return type(v).__name__


# ────────────────────────────────────────────────────────
# 추천 규칙(순수 함수) / the suggestion rule (pure function)
# ────────────────────────────────────────────────────────

class RuleTests(unittest.TestCase):
    def test_hit_table_has_no_misses(self):
        misses = []
        for name, text, want in HITS:
            with self.subTest(name):
                got = picked(text)
                if got != sorted(want):
                    misses.append((name, got))
                self.assertEqual(got, sorted(want), name)
        self.assertEqual(misses, [], f"놓침 {len(misses)}/{len(HITS)} / misses")

    def test_false_positive_table_stays_clean(self):
        wrong = []
        for name, text, want in MISSES:
            with self.subTest(name):
                got = picked(text)
                if got != sorted(want):
                    wrong.append((name, got))
                self.assertEqual(got, sorted(want), name)
        self.assertEqual(wrong, [], f"오탐 {len(wrong)}/{len(MISSES)} / false positives")

    def test_ai365_files_go_in_but_not_the_link_file_or_test_outputs(self):
        self.assertEqual(agents_store.suggest_files(FOLDER, {}, []),
                         [".ai365/agent.md", ".ai365/memory.md", ".ai365/skills/report/SKILL.md"])
        everything = agents_store.suggest_files(FOLDER, {".ai365/agent.md": " ".join(FOLDER)}, FOLDER)
        for bad in (".ai365/agent.json", ".ai365/test-result.json", ".ai365/test-output/기본/out.md", ".env"):
            self.assertNotIn(bad, everything)
        # 6차 G 후속: 시험 정의(.ai365/tests.json)도 넣지 않는다(.ai365 아래 · 지시문에 이름이 나와도 · 지난 include 에 있어도)
        # Phase 6 G follow-up: the test definitions stay out too (under .ai365, named in the instructions, or in the last include)
        text = {".ai365/agent.md": "시험은 .ai365/tests.json 과 `tests.json` 에 있다"}
        got = agents_store.suggest_files(FOLDER + [".ai365/tests.json"], text, [".ai365/tests.json", ".AI365/Tests.JSON"])
        self.assertNotIn(".ai365/tests.json", got)
        self.assertEqual(got, agents_store.suggest_files(FOLDER, text, []))

    def test_the_fallback_instruction_file_and_which_texts_count(self):
        # .ai365/agent.md 가 없으면 AGENTS.md(대소문자 무시)를 넣고 그 글을 쓴다 / without agent.md, AGENTS.md goes in and its text counts
        self.assertEqual(agents_store.suggest_files(["agents.MD", "README.md", "x.md", "y.md"], {"AGENTS.md": "x.md 를 본다"}),
                         ["agents.MD", "x.md"])
        self.assertEqual(agents_store.suggest_files(["AI365.md", "x.md", "y.md"], {"ai365.md": "x.md"}), ["AI365.md", "x.md"])
        # agent.md 가 있으면 AGENTS.md 는 지시문이 아니다(넣지도, 글을 쓰지도 않는다) / with agent.md, AGENTS.md is not the instructions
        self.assertEqual(agents_store.suggest_files([".ai365/agent.md", "AGENTS.md", "README.md"],
                                                    {".ai365/agent.md": "", "AGENTS.md": "README.md 를 본다"}), [".ai365/agent.md"])
        self.assertEqual(agents_store.suggest_files(["AGENTS.md", "AI365.md", "x.md"], {"AI365.md": "x.md"}), ["AGENTS.md"])
        # 목록에 없는 파일의 글은 쓰지 않는다 / texts of files not in paths are ignored
        self.assertEqual(agents_store.suggest_files(["x.md"], {"AGENTS.md": "x.md"}), [])
        # 스킬 글도 센다 / skill texts count
        self.assertEqual(picked("", skill="notes/keep.md 를 본다"), ["notes/keep.md"])

    def test_include_brings_back_the_last_version(self):
        got = picked("", include=["NOTES/KEEP.md", "./data/raw.csv", "data\\notes.txt", "gone.md", ".ai365/test-result.json",
                                  ".ai365/agent.json", ".env", 5, None])
        self.assertEqual(got, ["data/notes.txt", "data/raw.csv", "notes/keep.md"])

    def test_unusable_paths_are_never_suggested(self):
        bad = ["../x.md", "C:/x.md", "a\\b.md", "/abs.md", "", "x/./y.md", "CON", "a:b.md"]
        text = " ".join(bad) + " ok.md"
        self.assertEqual(agents_store.suggest_files(bad + ["ok.md", ".ai365/agent.md"], {".ai365/agent.md": text}, bad),
                         [".ai365/agent.md", "ok.md"])

    def test_decomposed_names_from_a_mac_come_back_verbatim(self):
        nfd_agent, nfd = unicodedata.normalize("NFD", ".ai365/agent.md"), unicodedata.normalize("NFD", "자료/양식.md")
        self.assertNotEqual(nfd, "자료/양식.md")
        self.assertEqual(agents_store.suggest_files([nfd_agent, nfd, "자료/기타.md"], {".ai365/agent.md": "자료/양식.md"}),
                         sorted([nfd_agent, nfd]))

    def test_the_text_budget_is_capped(self):
        text = "앞부분 " * 20 + "notes/keep.md"
        self.assertEqual(picked(text), ["notes/keep.md"])
        with patch.object(agents_store, "HINT_TOTAL_CHARS", 50):
            self.assertEqual(picked(text), [])

    def test_two_thousand_paths_and_a_long_text_are_quick(self):
        paths = [".ai365/agent.md"] + [f"폴더{i % 40}/주간보고_{i:04d} 자료(최종).pdf" for i in range(2000)]
        text = ("주간보고를 쓰는 순서. 폴더3/주간보고_0003 자료(최종).pdf 를 보고 자료를 정리한다. " * 3000)[:100000]
        t0 = time.monotonic()
        got = agents_store.suggest_files(paths, {".ai365/agent.md": text})
        self.assertLess(time.monotonic() - t0, 10)
        self.assertEqual(got, [".ai365/agent.md", "폴더3/주간보고_0003 자료(최종).pdf"])

    def test_a_root_file_inside_a_longer_mentioned_name_is_dropped(self):
        paths = [".ai365/agent.md", "주간보고 템플릿.pdf", "자료/템플릿.pdf", "템플릿.pdf"]
        self.assertEqual(agents_store.suggest_files(paths, {".ai365/agent.md": "주간보고 템플릿.pdf 를 따른다"}),
                         [".ai365/agent.md", "주간보고 템플릿.pdf"])
        # 따로 쓰면 둘 다 / written separately, both count
        self.assertEqual(agents_store.suggest_files(paths, {".ai365/agent.md": "`주간보고 템플릿.pdf` 와 `템플릿.pdf`"}),
                         sorted([".ai365/agent.md", "주간보고 템플릿.pdf", "자료/템플릿.pdf", "템플릿.pdf"]))

    def test_crafted_inputs_from_the_review_stay_bounded(self):
        # 검토가 찾은 CPU 소모 꼴(문서에 적힌 상한 안): 같은 짧은 이름 3,000개 + 그 이름만 되풀이한 글 · 겹치는 이름 + 'a' 만 있는 글
        # The review's CPU shapes within the documented caps: 3,000 copies of one short name with a text repeating it, and nested
        # names with a text of only 'a'
        instr = [".ai365/agent.md", ".ai365/skills/a/SKILL.md", ".ai365/skills/b/SKILL.md"]
        text = ("\\!%41 " + "aa " * 33334)[:agents_store.HINT_CHARS]
        shapes = [(instr + [f"d{i}/aa" for i in range(2997)], text),
                  (instr + ["a" * n + "/x.md" for n in range(2, 198)], "a" * agents_store.HINT_CHARS)]
        for paths, body in shapes:
            t0 = time.monotonic()
            got = agents_store.suggest_files(paths, {p: body for p in instr})
            self.assertLess(time.monotonic() - t0, 20)
            self.assertEqual(got, instr)                                             # 아무것도 끌지 않는다 / nothing pulled in
        with patch.object(agents_store, "MATCH_OCC_MAX", 5), self.assertLogs("ai365.agents", "WARNING"):
            agents_store.suggest_files(FOLDER, {".ai365/agent.md": "양식.md " * 50})   # 상한에서 멈춘다 / stops at the cap

    def test_deep_paths_from_the_second_review_stay_under_a_second(self):
        paths = deep_paths()
        self.assertEqual((len(paths), len(paths[3])), (2999, 194))
        t0 = time.monotonic()
        got = agents_store.suggest_files(paths, {h: DEEP_TEXT for h in DEEP_HEADS})
        self.assertLess(time.monotonic() - t0, 1.0)                                    # 고치기 전 29.6초 / 29.6 s before
        self.assertEqual(got, DEEP_HEADS)                                               # 경로가 글에 없다 / no path is in the text
        # 경로 앞부분과 길게 겹치는 글(고치기 전 14.4초): '조각/…/조각/' 은 그 폴더, 조각 중간에서 끊긴 것은 아무것도 아니다
        # A text overlapping the path heads at length (14.4 s before): 'seg/…/seg/' names that folder, a cut inside a segment nothing
        rng = random.Random(11)
        mentioned, words = set(), []
        for p in paths[3:603]:
            segs = p.split("/")[:-1]
            depth = rng.randint(1, 31)
            if rng.random() < 0.5:
                mentioned.add("/".join(segs[:depth]))
                words.append("/".join(segs[:depth]) + "/")
            else:
                words.append("/".join(segs[:depth])[:-2])                              # 조각 중간에서 끊김 / cut inside a segment
        text = (" ".join(words) + " ") * 3
        t0 = time.monotonic()
        got = agents_store.suggest_files(paths, {h: text[:100000] for h in DEEP_HEADS})
        self.assertLess(time.monotonic() - t0, 1.0)
        shown = text[:100000]
        want = {p for p in paths[3:] for q in mentioned if p.startswith(q + "/") and (q + "/ ") in shown}
        self.assertEqual(set(got) - set(DEEP_HEADS), want)
        self.assertGreater(len(want), 100)

    def test_the_time_limit_stops_matching_with_a_log_line(self):
        with patch.object(agents_store, "MATCH_SECONDS", 0.0), self.assertLogs("ai365.agents", "WARNING") as logs:
            t0 = time.monotonic()
            got = agents_store.suggest_files(FOLDER, {".ai365/agent.md": "양식.md 와 `templates/` " * 2000})
            self.assertLess(time.monotonic() - t0, 1.0)
        self.assertIn("suggestion matching cap reached", logs.output[0])
        self.assertLessEqual(set(got), set(FOLDER))                                     # 거기까지 찾은 것만 / only what was found so far

    def test_common_secret_names_are_left_out_and_lookalikes_stay(self):
        secret = ["id_ecdsa", "id_ecdsa.pub", "id_dsa", "id_ed25519_sk", ".git-credentials", "_netrc", ".netrc", "token.json", "Token.JSON",
                  "service-account.json", "service-account-prod.json", "service_account.json", "gcp-credentials.json",
                  "application_default_credentials.json", "client_secret_123.apps.googleusercontent.com.json", "secrets.yaml",
                  "secrets.json", "keystore.jks", "app.keystore", "putty.ppk", "AuthKey_ABC.p8", ".pgpass", ".my.cnf", ".htpasswd",
                  ".azure/accessTokens.json", ".kube/config", ".docker/config.json", "sub/.docker/config.json", "cert.pfx", "cert.p12",
                  ".aws/credentials", ".npmrc", ".pypirc", "id_rsa", "credentials.json"]
        lookalike = ["tokenizer.json", "tokens.json", "token_count.md", "keyboard.md", "secret_santa.md", "secrets_guide.md",
                     "service.json", "account-service.json", "client_secret_guide.md", "docker-compose.yml", ".dockerignore",
                     "config.json", "docker/config.json", ".docker/Dockerfile", "id_card.png", "kube_notes.md", "netrc_guide.md",
                     "pgpass.md", "my.cnf.example", "service-account.md", "monkey.txt", "my.pem.md"]
        self.assertEqual([n for n in secret if agents_store.skip_reason(n) != agents_store.REASON_SECRET], [])
        self.assertEqual([n for n in lookalike if agents_store.skip_reason(n) is not None], [])
        self.assertEqual(agents_store.suggest_files(secret + [".ai365/agent.md"], {".ai365/agent.md": " ".join(secret)}, secret),
                         [".ai365/agent.md"])                                           # 글에 나와도 추천하지 않는다 / never suggested


# ────────────────────────────────────────────────────────
# 훑기(서버 폴더) / the scan (server folders)
# ────────────────────────────────────────────────────────

class ScanStoreTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.tmp = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))

    def proj(self, files: dict, name: str = "proj") -> str:
        return write_tree(os.path.join(self.tmp, name), files)

    def test_rows_reasons_and_suggestions(self):
        root = self.proj({
            ".ai365/agent.md": "# 주간보고\n자료/양식.md 를 읽고 `templates/` 의 틀을 쓴다\n",
            ".ai365/agent.json": json.dumps({"id": "agt_0123456789", "include": ["notes/keep.md"]}),
            ".ai365/skills/report/SKILL.md": "data/raw.csv 를 본다\n",
            ".ai365/test-result.json": json.dumps(TEST_RESULT, ensure_ascii=False),
            ".ai365/test-output/기본/결과.md": "x",
            ".ai365/tests.json": json.dumps([{"name": "기본", "prompt": "써 줘", "expect": ["결과가 있다"]}], ensure_ascii=False),
            "AGENTS.md": "README.md 를 본다", "README.md": "r", "자료/양식.md": "1", "자료/기타.md": "2", "templates/a.html": "<p>",
            "data/raw.csv": "a,b", "data/other.csv": "c", "notes/keep.md": "k", "notes/skip.md": "s", ".env": "SECRET=1",
            ".git/config": "[core]", "node_modules/x.js": "x", ".ssh/id": "k", "big.bin": b"0" * 2000})
        with patch.object(agents_store, "FILE_MAX_BYTES", 1000):
            out = agents_store.scan_folder(root)
        rows = {r["path"]: (r["bytes"], r["skip"], r["suggested"]) for r in out["files"]}
        size = lambda rel: os.path.getsize(os.path.join(root, *rel.split("/")))   # noqa: E731
        self.assertEqual(rows, {
            ".ai365/agent.md": (size(".ai365/agent.md"), "", True),
            ".ai365/skills/report/SKILL.md": (size(".ai365/skills/report/SKILL.md"), "", True),
            ".ai365/test-output/": (0, agents_store.REASON_TEST, False),
            ".ai365/test-result.json": (size(".ai365/test-result.json"), agents_store.REASON_TEST, False),
            ".ai365/tests.json": (size(".ai365/tests.json"), agents_store.REASON_TEST, False),   # 6차 G 후속 / G follow-up
            ".env": (8, agents_store.REASON_SECRET, False), ".git/": (0, agents_store.REASON_DIR, False),
            ".ssh/": (0, agents_store.REASON_SECRET, False), "node_modules/": (0, agents_store.REASON_DIR, False),
            "AGENTS.md": (size("AGENTS.md"), "", False), "README.md": (1, "", False), "big.bin": (2000, agents_store.REASON_BIG, False),
            "data/other.csv": (1, "", False), "data/raw.csv": (3, "", True), "notes/keep.md": (1, "", True),
            "notes/skip.md": (1, "", False), "templates/a.html": (3, "", True), "자료/기타.md": (1, "", False),
            "자료/양식.md": (1, "", True)})
        self.assertNotIn(".ai365/agent.json", rows)                       # 연결 파일은 목록에 없다 / not listed
        self.assertEqual([r["path"] for r in out["files"]], sorted(rows, key=lambda p: (p.lower(), p)))
        for r in out["files"]:
            self.assertEqual(type_shape(r), {"path": "str", "bytes": "int", "skip": "str", "suggested": "bool"})
        # 정책 변경(재검토 fix3 M9): 정의 해시가 없는 옛 결과는 지금 정의로 돌린 것인지 확인되지 않아 경고 한 줄(종전: 경고 없음)
        # Policy change (re-review fix3 M9): an old result without definition hashes cannot be tied to the current definition → one warning
        self.assertEqual(out["warnings"], [agents_store.TEST_STALE])
        self.assertEqual(out["test_result"], {"at": "2026-12-27T01:20:00", "model": "gemini-3.5-flash",
                                              "tests": [{"name": "기본", "passed": 3, "failed": 0, "unknown": 0},
                                                        {"name": "빈 폴더", "passed": 1, "failed": 1, "unknown": 0}]})
        # 지금 정의의 해시를 단 결과면 경고가 없다(이 테스트의 원래 뜻: 보통 폴더는 경고 없음) / a result hashed for the current definition
        # gives no warning (this test's original intent: a normal folder has no warnings)
        from app import agentic_agent_test
        tests = agentic_agent_test.parse_tests(Path(root, ".ai365", "tests.json").read_text(encoding="utf-8"))
        ih = agents_store.definition_hash(root)
        fresh = dict(TEST_RESULT, hashes={"instructions": ih, "tests": agents_store.tests_hash(tests)},
                     tests=[dict(TEST_RESULT["tests"][0], hash=agents_store.test_def_hash(ih, tests[0]))] + TEST_RESULT["tests"][1:])
        Path(root, ".ai365", "test-result.json").write_text(json.dumps(fresh, ensure_ascii=False), encoding="utf-8")
        with patch.object(agents_store, "FILE_MAX_BYTES", 1000):
            self.assertEqual(agents_store.scan_folder(root)["warnings"], [])

    def test_links_and_junctions_are_skipped_not_followed(self):
        root = self.proj({"AGENTS.md": "linkdir/secret.txt 와 l.txt 를 본다"})
        outside = write_tree(os.path.join(self.tmp, "outside"), {"secret.txt": "밖"})
        if not make_dir_link(outside, os.path.join(root, "linkdir")):
            self.skipTest("폴더 링크를 만들 수 없습니다 / no folder links here")
        file_link = make_file_link(os.path.join(outside, "secret.txt"), os.path.join(root, "l.txt"))
        out = agents_store.scan_folder(root)
        rows = {r["path"]: (r["skip"], r["suggested"]) for r in out["files"]}
        self.assertEqual(rows["linkdir/"], (agents_store.REASON_LINK, False))
        self.assertFalse(any(p.startswith("linkdir/") and p != "linkdir/" for p in rows))
        if file_link:
            self.assertEqual(rows["l.txt"], (agents_store.REASON_LINK, False))

    def test_hard_links_are_links(self):
        root = self.proj({"AGENTS.md": "h.txt 를 본다", "보통.md": "x"})
        outside = write_tree(os.path.join(self.tmp, "outside"), {"secret.txt": "TOPSECRET"})
        try:
            os.link(os.path.join(outside, "secret.txt"), os.path.join(root, "h.txt"))
        except (OSError, NotImplementedError):
            self.skipTest("하드 링크를 만들 수 없습니다 / no hard links here")
        rows = {r["path"]: (r["skip"], r["suggested"]) for r in agents_store.scan_folder(root)["files"]}
        self.assertEqual(rows["h.txt"], (agents_store.REASON_LINK, False))
        with self.assertRaises(agents_store.IncludeError):
            agents_store.plan_include(root, ["h.txt"])
        meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)
        self.assertIn({"path": "h.txt", "reason": agents_store.REASON_LINK}, meta["skipped"])
        self.assertNotIn("h.txt", {v["path"] for v in meta["files"].values()})

    def test_common_secret_files_stay_out_of_scans_and_both_bundle_paths(self):
        secrets_ = {"keys/id_ecdsa": "K", ".git-credentials": "https://u:p@h", "token.json": "{}", "service-account.json": "{}",
                    ".docker/config.json": "{}", "conf/secrets.yaml": "a: 1", "store.jks": "J", ".kube/config": "c"}
        root = self.proj({"AGENTS.md": "지시", "tokenizer.json": "{}", ".docker/Dockerfile": "FROM x", **secrets_})
        rows = {r["path"]: r["skip"] for r in agents_store.scan_folder(root)["files"]}
        for rel in secrets_:
            if rel != ".kube/config":
                self.assertEqual(rows.get(rel), agents_store.REASON_SECRET, rel)
        self.assertEqual((rows[".kube/"], rows["tokenizer.json"], rows[".docker/Dockerfile"]), (agents_store.REASON_SECRET, "", ""))
        meta = agents_store.copy_folder(agents_store.new_staging("", "ag_x", "local", "proj")["id"], root)   # include 없는 옛 방식
        copied = {v["path"] for v in meta["files"].values()}
        self.assertEqual(copied, {"AGENTS.md", "tokenizer.json", ".docker/Dockerfile"})
        skipped = {s["path"]: s["reason"] for s in meta["skipped"]}
        self.assertTrue(all(skipped.get(rel) == agents_store.REASON_SECRET for rel in secrets_ if rel != ".kube/config"), skipped)
        for rel in secrets_:
            with self.assertRaises(agents_store.IncludeError, msg=rel) as cm:
                agents_store.plan_include(root, ["AGENTS.md", rel])
            self.assertIn(agents_store.REASON_SECRET, str(cm.exception))

    def test_plan_include_resolves_paths_without_walking_the_folder(self):
        root = self.proj({"AGENTS.md": "a", "Docs/Guide.MD": "g", "깊은/곳/파일.md": "f", **{f"많은/{i}.txt": "x" for i in range(50)}})
        with patch.object(agents_store, "walk_folder", side_effect=AssertionError("훑지 않는다 / no walk")):
            plan = agents_store.plan_include(root, ["docs/guide.md", "깊은/곳/파일.md", "AGENTS.md", "없는/것.md"])
        self.assertEqual([f["path"] for f in plan["pick"]], ["AGENTS.md", "Docs/Guide.MD", "깊은/곳/파일.md"])   # 실제 대소문자 / real case
        self.assertEqual(plan["dropped"], [{"path": "없는/것.md", "reason": agents_store.REASON_MISSING}])

    def test_the_cap_lists_ai365_first_and_warns(self):
        root = self.proj({**{f"a{i}.md": "x" for i in range(5)}, ".ai365/agent.md": "지시", ".ai365/skills/s/SKILL.md": "스킬"})
        with patch.object(agents_store, "SCAN_FILES_MAX", 3):
            out = agents_store.scan_folder(root)
        self.assertEqual([r["path"] for r in out["files"]], [".ai365/agent.md", ".ai365/skills/s/SKILL.md", "a0.md"])
        self.assertEqual(out["warnings"], [agents_store.SCAN_CAPPED])
        bare = agents_store.scan_folder(self.proj({"메모.md": "x"}, "bare"))
        self.assertEqual(bare["warnings"], [agents_store.NO_INSTRUCTIONS])

    def test_the_server_data_folder_is_skipped(self):
        root = self.proj({"AGENTS.md": "a", "data/ai365.db": "DB", "docs/a.md": "d"})
        with patch.object(agents_store, "ROOT", str(agents_store.agents_root())), \
                patch.object(agents_store, "data_dir", return_value=Path(root) / "data"):
            rows = {r["path"]: r["skip"] for r in agents_store.scan_folder(root)["files"]}
        self.assertEqual(rows, {"AGENTS.md": "", "data/": agents_store.REASON_DIR, "docs/a.md": ""})

    def test_test_result_reading(self):
        root = self.proj({"AGENTS.md": "a"})
        p = Path(root, ".ai365", "test-result.json")
        p.parent.mkdir(parents=True, exist_ok=True)
        self.assertIsNone(agents_store.read_test_result(root))                     # 없다 / missing
        cases = [("{broken", None), ("[1, 2]", None), (json.dumps({"tests": "x"}), None), (json.dumps({"tests": []}), None),
                 (json.dumps({"tests": [{"name": "a", "passed": True}, {"name": "b", "passed": -1}, {"name": "c", "passed": 1.5},
                                        {"passed": 1}, "x"]}), None),
                 (json.dumps({"at": 5, "tests": [{"name": "a", "passed": 2}, {"name": "b", "failed": 1, "extra": 1}]}),
                  {"at": "", "model": "", "tests": [{"name": "a", "passed": 2, "failed": 0, "unknown": 0},
                                                    {"name": "b", "passed": 0, "failed": 1, "unknown": 0}]})]
        for raw, want in cases:
            p.write_text(raw, encoding="utf-8")
            self.assertEqual(agents_store.read_test_result(root), want, raw)
        p.write_text(json.dumps(TEST_RESULT), encoding="utf-8")
        with patch.object(agents_store, "TEST_RESULT_MAX", 20):
            self.assertIsNone(agents_store.read_test_result(root))                 # 너무 크다 / too large
        self.assertEqual(agents_store.read_test_result(root)["model"], "gemini-3.5-flash")
        # 짝 없는 서로게이트 · 줄바꿈은 '?' 로(응답 JSON 이 깨지지 않게) / lone surrogates and newlines become '?' (the JSON answer survives)
        p.write_text('{"at": "a\\nb", "model": "m\\udc80", "tests": [{"name": "\\ud83d", "passed": 1}]}', encoding="utf-8")
        got = agents_store.read_test_result(root)
        self.assertEqual(got, {"at": "a?b", "model": "m?", "tests": [{"name": "?", "passed": 1, "failed": 0, "unknown": 0}]})
        json.dumps(got).encode("utf-8")                                             # 인코딩된다 / encodable

    def test_bundle_suggested_for_agent_test(self):
        root = self.proj({".ai365/agent.md": "자료/양식.md 를 쓴다", ".ai365/test-result.json": "{}", ".ai365/test-output/a/b.md": "x",
                          ".ai365/tests.json": "[]", "자료/양식.md": "양식", "자료/기타.md": "기타", ".env": "S=1"})
        dst = os.path.join(self.tmp, "bundle")
        out = agents_store.bundle_suggested(root, dst)
        self.assertEqual(out["included"], [".ai365/agent.md", "자료/양식.md"])
        self.assertEqual((out["skipped"], out["warnings"]), ([], []))
        copied = sorted(p.relative_to(dst).as_posix() for p in Path(dst).rglob("*") if p.is_file())
        self.assertEqual(copied, [".ai365/agent.md", "자료/양식.md"])
        # 6차 G 후속: agent_test 의 시험 묶음(이 함수)과 배포 ① 단계의 추천(훑기)이 같다, 시험 정의는 둘 다 뺀다
        # Phase 6 G follow-up: agent_test's test bundle (this function) equals the deploy step-1 suggestion (the scan); both drop
        # the test definitions
        scanned = sorted(r["path"] for r in agents_store.scan_folder(root)["files"] if r["suggested"])
        self.assertEqual(out["included"], scanned)
        self.assertNotIn(".ai365/tests.json", scanned)


# ────────────────────────────────────────────────────────
# API: /scan · /suggest · /bundles include
# ────────────────────────────────────────────────────────

class PickApiTests(AgentsCase):
    async def scan(self, sid: str | None = None, who: str = "", **kw) -> dict:
        return await self.ok("POST", "/api/agents/scan", {"acting_user_id": who, "session_id": sid or self.local_sid}, **kw)

    async def bundle_with(self, include, sid: str | None = None, who: str = "", **kw):
        return await self.req("POST", "/api/agents/bundles", {"acting_user_id": who, "session_id": sid or self.local_sid,
                                                              "include": include}, **kw)

    def staging_count(self) -> int:
        root = agents_store.staging_root()
        return len([d for d in root.iterdir() if d.is_dir()]) if root.is_dir() else 0

    def add(self, files: dict, folder: str | None = None) -> None:
        write_tree(folder or self.proj, files)

    async def test_scan_answer_has_the_screen_stub_shape(self):
        ag = await self.deploy()                                                       # agent.json 이 생긴다 / writes agent.json
        self.add({".ai365/test-result.json": json.dumps(TEST_RESULT, ensure_ascii=False)})
        got = await self.scan()
        self.assertEqual(set(got), set(STUB_SCAN))
        self.assertEqual(type_shape(got["limits"]), type_shape(STUB_SCAN["limits"]))
        self.assertEqual(got["limits"], {"max_files": 300, "max_bytes": 30 * 1024 * 1024, "max_file_bytes": 5 * 1024 * 1024})
        self.assertEqual(type_shape(got["test_result"]), type_shape(STUB_SCAN["test_result"]))
        # 정책 변경(재검토 fix3 M9): 이 결과는 정의 해시가 없는 옛 결과이고 시험 정의(tests.json)도 없어 지금 정의로 돌린 것인지 확인되지
        # 않는다 → 경고 한 줄(종전: 경고 없음). 모양은 글 목록 그대로 / policy change (fix3 M9): a legacy result without hashes and
        # without tests.json cannot be tied to the current definition → one warning (none before); the shape stays a list of strings
        self.assertEqual(type_shape(got["warnings"]), ["str"])
        self.assertEqual(got["warnings"], [agents_store.TEST_STALE])
        for row in got["files"]:
            self.assertEqual(type_shape(row), type_shape(STUB_SCAN["files"][0]), row)
        dirs = [r for r in got["files"] if r["path"].endswith("/")]
        self.assertEqual(dirs, [{"path": ".git/", "bytes": 0, "skip": agents_store.REASON_DIR, "suggested": False}])
        # linked_agent: 가짜 서버의 키(id · name · status · version)를 모두 갖고, 묶음 응답처럼 current_version 도 / a superset
        stub_link = STUB_SCAN["linked_agent"]
        self.assertLessEqual(set(stub_link), set(got["linked_agent"]))
        self.assertEqual({k: type(got["linked_agent"][k]).__name__ for k in stub_link}, {k: type(v).__name__ for k, v in stub_link.items()})
        self.assertEqual(got["linked_agent"], {"id": ag["id"], "name": "검토 도우미", "status": "published", "current_version": 1,
                                               "version": 1})

    async def test_scan_follows_the_bundle_guards(self):
        self.assertEqual((await self.req("POST", "/api/agents/scan", {"acting_user_id": "8", "session_id": self.local_sid})).status_code,
                         403)                                                          # m_agentic 없음 / no m_agentic
        self.assertEqual((await self.req("POST", "/api/agents/scan", {"acting_user_id": "x1", "session_id": self.local_sid}))
                         .status_code, 403)                                            # 신원 모양 / identity shape
        r = await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": "ag_nope"})
        self.assertEqual((r.status_code, r.json()["detail"]), (404, "세션을 찾을 수 없습니다"))
        theirs = agentic_store.create_session("7", self.proj)["id"]
        self.assertEqual((await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": theirs})).status_code, 404)
        self.assertEqual((await self.req("POST", "/api/agents/scan", {"acting_user_id": "7", "session_id": self.local_sid}))
                         .status_code, 404)                                            # 남의 세션 / someone else's session
        self.assertEqual((await self.scan(theirs, who="7"))["warnings"], [])           # 내 세션은 된다 / mine works
        browser = agentic_store.create_session("", "내 폴더", kind="browser")["id"]
        r = await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": browser})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "내 컴퓨터 폴더 세션은 화면이 폴더를 살펴봅니다"))
        ag = agents_store.create_agent("", "에이전트", "")
        chat = agentic_store.create_agent_session("", ag["id"], 0, "대화")["id"]
        self.assertEqual((await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": chat})).status_code, 422)
        r = await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": self.local_sid}, client=REMOTE)
        self.assertEqual((r.status_code, r.json()["detail"]), (403, "원격에서는 서버 폴더 세션을 살펴볼 수 없습니다"))
        gone = self.make_proj("사라질_폴더", {"AGENTS.md": "x"})
        gsid = agentic_store.create_session("", gone)["id"]
        shutil.rmtree(gone)
        r = await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": gsid})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "세션 폴더가 없습니다"))
        inner = os.path.join(str(agents_store.data_dir()), "knowledge")
        os.makedirs(inner, exist_ok=True)
        dsid = agentic_store.create_session("", inner)["id"]
        r = await self.req("POST", "/api/agents/scan", {"acting_user_id": "", "session_id": dsid})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "서버의 데이터 폴더는 에이전트로 묶을 수 없습니다"))

    async def test_suggest_gives_the_scan_answer_for_the_same_folder(self):
        mine = agents_store.create_agent("", "주간보고", "")
        folders = {
            # 지시문 · 스킬 · 화면이 들여 쓴 agent.json(include) / instructions, a skill and the screen's indented agent.json
            "가": {".ai365/agent.md": "# 주간보고\n`자료/주간보고 템플릿(최종).pdf` 의 항목을 따르고 templates 폴더의 틀을 쓴다.\n"
                                       "C:\\work\\proj\\참고\\예시.md 도 본다. 자료를 꼼꼼히 읽는다.\n",
                   ".ai365/skills/report/SKILL.md": "data/raw.csv 를 본다",
                   ".ai365/agent.json": json.dumps({"id": mine["id"], "include": ["notes/keep.md", "없는.md"]}, indent=2),
                   ".ai365/test-result.json": "{}", ".ai365/test-output/a/b.md": "x", ".ai365/tests.json": "[]",
                   "자료/주간보고 템플릿(최종).pdf": "%PDF", "자료/기타.md": "기타", "templates/a.html": "<p>", "templates/b.html": "<p>",
                   "참고/예시.md": "예시", "참고/다른.md": "다른", "data/raw.csv": "a", "data/other.csv": "b", "notes/keep.md": "k",
                   "notes/skip.md": "s", "README.md": "r", ".env": "S=1", ".git/HEAD": "ref"},
            # .ai365/agent.md 없이 AGENTS.md(대체 지시문) / AGENTS.md as the fallback
            "나": {"AGENTS.md": "양식.md 를 따르고 `자료/` 를 본다", "양식.md": "1", "자료/a.md": "a", "자료/b.md": "b", "기타.md": "c"},
            # AI365.md 만, BOM · CRLF / AI365.md only, with a BOM and CRLF
            "다": {"AI365.md": "\ufeff첫 줄\r\n'목록.csv' 를 읽는다\r\n", "목록.csv": "x", "남.csv": "y"},
        }
        want = {"가": {".ai365/agent.md", ".ai365/skills/report/SKILL.md", "자료/주간보고 템플릿(최종).pdf", "templates/a.html",
                      "templates/b.html", "참고/예시.md", "data/raw.csv", "notes/keep.md"},
                "나": {"AGENTS.md", "양식.md", "자료/a.md", "자료/b.md"},
                "다": {"AI365.md", "목록.csv"}}
        for name, files in folders.items():
            with self.subTest(name):
                folder = self.make_proj("폴더_" + name, {})
                write_tree(folder, files)
                sid = agentic_store.create_session("", folder)["id"]
                scanned = {r["path"] for r in (await self.scan(sid))["files"] if r["suggested"]}
                view = screen_view(folder)
                body = {"acting_user_id": "", "paths": view["paths"], "texts": view["texts"], "include": view["include"]}
                suggested = set((await self.ok("POST", "/api/agents/suggest", body))["suggested"])
                self.assertEqual(scanned, want[name])
                self.assertEqual(suggested, scanned)
                self.assertLessEqual(suggested, set(view["paths"]))
                if name == "가":   # 화면의 길은 tests.json 을 보내도 서버가 추천하지 않는다(6차 G 후속) / sent by the screen, never suggested
                    self.assertIn(".ai365/tests.json", view["paths"])
                    self.assertNotIn(".ai365/tests.json", suggested)

    async def test_suggest_checks_its_shape_and_permission(self):
        url = "/api/agents/suggest"
        self.assertEqual((await self.ok("POST", url, {"acting_user_id": ""})), {"suggested": []})
        self.assertEqual((await self.req("POST", url, {"acting_user_id": "8", "paths": []})).status_code, 403)
        for body in ({"paths": "a.md"}, {"paths": [1]}, {"paths": ["a"] * (agents_store.SUGGEST_PATHS_MAX + 1)},
                     {"paths": [], "texts": ["a"]}, {"paths": [], "texts": {"a": 1}}, {"paths": [], "include": "a"},
                     {"paths": [], "include": [None]}):
            r = await self.req("POST", url, {"acting_user_id": "", **body})
            self.assertEqual(r.status_code, 422, body)
            self.assertIsInstance(r.json()["detail"], str)                             # 한국어 한 줄 / one Korean line
        got = await self.ok("POST", url, {"acting_user_id": "", "paths": [".ai365/agent.md", "a.md", "b.md"],
                                          "texts": {".ai365/agent.md": "a.md"}, "include": []}, client=REMOTE)
        self.assertEqual(got, {"suggested": [".ai365/agent.md", "a.md"]})            # 원격도 된다 / remote works

    async def test_bundle_include_takes_only_the_chosen_files_and_agent_json_keeps_them(self):
        self.add({"자료/a.md": "a", "자료/b.md": "b", ".ai365/test-output/x/y.md": "x", ".ai365/test-result.json": "{}",
                  ".ai365/tests.json": "[]"})
        r = await self.bundle_with(["양식.md", "AGENTS.md", "자료/b.md", "agents.md"])   # 대소문자만 다른 중복 / a case duplicate
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertEqual([x["path"] for x in b["included"]], ["AGENTS.md", "양식.md", "자료/b.md"])
        self.assertEqual((b["files"], b["skipped"], b["warnings"]), (3, [], []))
        files_dir = agents_store.staging_files_dir(b["bundle_id"])
        self.assertEqual(sorted(p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file()),
                         ["AGENTS.md", "양식.md", "자료/b.md"])
        self.assertEqual(await self.ok("GET", f"/api/agents/bundles/{b['bundle_id']}?acting_user_id="), b)
        p = await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST})
        ag = p["agent"]
        link = json.loads(Path(self.proj, ".ai365", "agent.json").read_text(encoding="utf-8"))
        self.assertEqual(link, {"id": ag["id"], "include": ["AGENTS.md", "양식.md", "자료/b.md"]})
        sc = await self.scan()
        self.assertEqual(sc["linked_agent"], {"id": ag["id"], "name": "검토 도우미", "status": "draft", "current_version": 0,
                                              "version": 0})
        sug = {r["path"] for r in sc["files"] if r["suggested"]}
        self.assertEqual(sug, {"AGENTS.md", "양식.md", "자료/b.md"})                   # 지난 판의 include / the last include
        # 세션 응답의 agent 도 include 가 든 agent.json 을 읽는다 / the session answer reads the include-bearing agent.json too
        s = await self.ok("GET", f"/api/agentic/sessions/{self.local_sid}?acting_user_id=")
        self.assertEqual(s["session"]["agent"]["id"], ag["id"])
        dep = await self.deploy(agent_id=ag["id"], bundle_id=b["bundle_id"])
        self.assertEqual(dep["version"], 1)
        self.assertEqual(agents_store.get_version(ag["id"], 1)["files"], 3)
        self.assertEqual(json.loads(Path(self.proj, ".ai365", "agent.json").read_text(encoding="utf-8"))["include"],
                         ["AGENTS.md", "양식.md", "자료/b.md"])
        # 옛 화면(include 없음): 전부 + 시험 산출물은 거른다, agent.json 은 {"id"} 만 / an older screen: everything, no test outputs
        old = await self.bundle()
        self.assertEqual([x["path"] for x in old["included"]], ["AGENTS.md", "양식.md", "자료/a.md", "자료/b.md"])
        self.assertIn({"path": ".ai365/test-output", "reason": agents_store.REASON_TEST}, old["skipped"])
        self.assertIn({"path": ".ai365/test-result.json", "reason": agents_store.REASON_TEST}, old["skipped"])
        self.assertIn({"path": ".ai365/tests.json", "reason": agents_store.REASON_TEST}, old["skipped"])   # 6차 G 후속 / G follow-up
        await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": old["bundle_id"], "manifest": MANIFEST,
                                                      "agent_id": ag["id"]})
        self.assertEqual(json.loads(Path(self.proj, ".ai365", "agent.json").read_text(encoding="utf-8")), {"id": ag["id"]})

    async def test_bundle_include_refusals_make_no_bundle(self):
        self.add({"자료/a.md": "a", ".ai365/test-result.json": "{}", ".ai365/test-output/x/y.md": "x", ".ai365/tests.json": "[]"})
        outside = write_tree(os.path.join(self.root, "바깥"), {"secret.txt": "밖"})
        linked = make_dir_link(outside, os.path.join(self.proj, "linkdir"))
        filelink = make_file_link(os.path.join(outside, "secret.txt"), os.path.join(self.proj, "l.txt"))
        before = self.staging_count()
        bad = ["양식.md", [1], [], [None], ["../x"], ["/abs"], ["C:/x"], ["C:x"], ["a\\b"], ["//server/share/x"], ["\\\\server\\share"],
               ["양식.md/"], ["."], ["CON"], [".env"], [".git/HEAD"], ["node_modules/x.js"], [".ai365/agent.json"],
               [".ai365/test-result.json"], [".ai365/test-output/x/y.md"], [".ai365/tests.json"], ["AGENTS.md", ".AI365/Tests.JSON"],
               ["자료"], ["AGENTS.md", "../../outside/secret.txt"]]
        if linked:
            bad.append(["linkdir/secret.txt"])
        if filelink:
            bad.append(["l.txt"])
        for include in bad:
            r = await self.bundle_with(include)
            self.assertEqual(r.status_code, 422, (include, r.text))
            self.assertIsInstance(r.json()["detail"], str)
        self.assertEqual(self.staging_count(), before)                                 # 묶음을 만들지 않았다 / no bundle made
        r = await self.bundle_with([".env"])
        self.assertEqual(r.json()["detail"], "넣을 수 없는 파일입니다(비밀 파일은 넣지 않습니다): .env")
        r = await self.bundle_with(["자료"])
        self.assertEqual(r.json()["detail"], "폴더는 넣을 수 없습니다. 파일 경로를 고르세요: 자료")
        # 6차 G 후속: 문구가 '시험 결과는' → '시험 파일은'(시험 정의 tests.json 도 같은 이유) / the wording now says '시험 파일은'
        r = await self.bundle_with([".ai365/test-output/x/y.md"])
        self.assertEqual(r.json()["detail"], "넣을 수 없는 파일입니다(시험 파일은 넣지 않습니다): .ai365/test-output/x/y.md")
        r = await self.bundle_with([".ai365/tests.json"])
        self.assertEqual(r.json()["detail"], "넣을 수 없는 파일입니다(시험 파일은 넣지 않습니다): .ai365/tests.json")
        if linked:
            r = await self.bundle_with(["linkdir/secret.txt"])
            self.assertEqual(r.json()["detail"], "넣을 수 없는 파일입니다(링크): linkdir/secret.txt")
        with patch.object(agents_store, "FILES_MAX", 2):
            r = await self.bundle_with(["AGENTS.md", "양식.md", "자료/a.md"])
            self.assertEqual((r.status_code, r.json()["detail"]), (422, "파일이 너무 많습니다(3개, 2개까지)"))
        # 짝 없는 서로게이트 · 줄바꿈이 든 경로: 500 이 아니라 422, 한 줄 / paths with a lone surrogate or a newline: 422 on one line
        for bad_path in ("a\\ud800:b.md", "a\\nb.md", "a\\u0001b.md"):   # JSON 이스케이프 그대로 보낸다 / sent as raw JSON escapes
            raw = '{"acting_user_id": "", "session_id": "%s", "include": ["%s"]}' % (self.local_sid, bad_path)
            r = await self.req("POST", "/api/agents/bundles", content=raw.encode("ascii"),
                               headers={"content-type": "application/json"})
            self.assertEqual(r.status_code, 422, repr(bad_path))
            detail = r.json()["detail"]
            self.assertFalse(re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", detail), repr(detail))
        # 프로젝트 안의 서버 데이터 폴더 / the server data folder inside the project
        self.add({"data/agents/x.md": "x"})
        with patch.object(agents_store, "ROOT", str(agents_store.agents_root())), \
                patch.object(agents_store, "data_dir", return_value=Path(self.proj) / "data"):
            r = await self.bundle_with(["data/agents/x.md"])
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "넣을 수 없는 파일입니다(제외 폴더): data/agents/x.md"))
        self.assertEqual(self.staging_count(), before)

    async def test_bundle_include_drops_vanished_or_grown_files_with_a_warning(self):
        self.add({"작은.md": "abc", "큰.md": "x" * 50})
        r = await self.bundle_with(["AGENTS.md", "사라진.md"])
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertEqual([x["path"] for x in b["included"]], ["AGENTS.md"])
        self.assertEqual(b["skipped"], [{"path": "사라진.md", "reason": agents_store.REASON_MISSING}])
        self.assertEqual(b["warnings"], ["고른 파일 1개를 넣지 못했습니다. 거른 파일에서 이유를 보세요"])
        with patch.object(agents_store, "FILE_MAX_BYTES", 10):
            r = await self.bundle_with(["작은.md", "큰.md"])
        b = r.json()
        self.assertEqual(([x["path"] for x in b["included"]], b["skipped"]), (["작은.md"], [{"path": "큰.md",
                                                                                         "reason": agents_store.REASON_BIG}]))
        self.assertEqual(b["warnings"], [agents_store.NO_INSTRUCTIONS, "고른 파일 1개를 넣지 못했습니다. 거른 파일에서 이유를 보세요"])
        before = self.staging_count()
        r = await self.bundle_with(["사라진.md", "없는/것.md"])
        self.assertEqual((r.status_code, r.json()["detail"]), (422, agents_store.INCLUDE_NONE_LEFT))
        self.assertEqual(self.staging_count(), before)

    async def test_include_is_local_only_and_remote_rules_hold(self):
        browser = agentic_store.create_session("", "내 폴더", kind="browser")["id"]
        r = await self.bundle_with(["AGENTS.md"], sid=browser)                          # browser 는 include 를 쓰지 않는다 / ignored
        self.assertEqual((r.status_code, r.json()["files"]), (200, 0))
        r = await self.bundle_with(["AGENTS.md"], client=REMOTE)
        self.assertEqual(r.status_code, 403)                                           # 원격 + 서버 폴더 / remote + server folder
        # 원격 써 보기는 include 가 든 묶음이어도 agent.json 을 쓰지 않는다 / a remote preview never writes agent.json
        fresh = self.make_proj("새_폴더", {"AGENTS.md": "새 지시\n", "a.md": "a"})
        fsid = agentic_store.create_session("", fresh)["id"]
        b = (await self.bundle_with(["AGENTS.md"], sid=fsid)).json()
        await self.ok("POST", "/api/agents/preview", {"acting_user_id": "", "bundle_id": b["bundle_id"], "manifest": MANIFEST},
                      client=REMOTE)
        self.assertFalse(Path(fresh, ".ai365", "agent.json").exists())
        self.assertEqual((await self.req("POST", "/api/agents/bundles", {"acting_user_id": "8", "session_id": self.local_sid,
                                                                         "include": ["AGENTS.md"]})).status_code, 403)

    async def test_the_screen_written_agent_json_with_a_long_include_still_links(self):
        ag = await self.deploy()                                                       # 내 에이전트 / my agent
        long_include = [f"자료/아주긴폴더이름_{i:03d}/주간보고 참고 자료 {i:03d} 최종본.md" for i in range(300)] + ["양식.md"]
        raw = json.dumps({"id": ag["id"], "include": long_include}, ensure_ascii=False, indent=2) + "\n"
        self.assertGreater(len(raw.encode("utf-8")), 4096)                            # 예전 상한(4KB)을 넘는다 / past the old 4 KB cap
        Path(self.proj, ".ai365", "agent.json").write_text(raw, encoding="utf-8")
        self.assertEqual(agents_store.read_agent_json(self.proj), ag["id"])
        self.assertEqual(agents_store.read_agent_include(self.proj), long_include)
        b = await self.bundle()
        self.assertEqual(b["linked_agent"]["id"], ag["id"])
        sc = await self.scan()
        self.assertEqual(sc["linked_agent"]["id"], ag["id"])
        self.assertEqual({r["path"] for r in sc["files"] if r["suggested"]}, {"AGENTS.md", "양식.md"})
        s = await self.ok("GET", f"/api/agentic/sessions/{self.local_sid}?acting_user_id=")
        self.assertEqual(s["session"]["agent"]["id"], ag["id"])
        # 남의 에이전트를 가리키면 연결은 없지만 include 추천은 그대로(화면도 그렇게 읽는다) / someone else's id: no link, include still counts
        other = agents_store.create_agent("7", "남의 것", "")
        Path(self.proj, ".ai365", "agent.json").write_text(json.dumps({"id": other["id"], "include": ["양식.md"]}), encoding="utf-8")
        sc = await self.scan()
        self.assertIsNone(sc["linked_agent"])
        self.assertEqual({r["path"] for r in sc["files"] if r["suggested"]}, {"AGENTS.md", "양식.md"})

    async def test_test_outputs_are_never_uploaded(self):
        browser = agentic_store.create_session("7", "내 폴더", kind="browser")
        b = await self.bundle("7", browser["id"])
        url = f"/api/agents/bundles/{b['bundle_id']}/files?acting_user_id=7&path="
        for rel in (".ai365/test-output/기본/결과.md", ".ai365/test-result.json", ".AI365/Test-Output/x.md",
                    ".ai365/tests.json", ".AI365/Tests.JSON"):                        # 시험 정의도(6차 G 후속) / definitions too
            r = await self.req("PUT", url + rel, content=b"x")
            self.assertEqual(r.json(), {"ok": False, "bytes": 0, "reason": agents_store.REASON_TEST}, rel)
        self.assertEqual(agents_store.REASON_TEST, "시험 파일은 넣지 않습니다")
        self.assertEqual(agents_store.skip_reason(".ai365/test-output"), agents_store.REASON_TEST)
        self.assertIsNone(agents_store.skip_reason(".ai365/test-outputs.md"))          # 비슷한 이름은 아니다 / not a lookalike
        for alike in (".ai365/tests.json.bak", ".ai365/tests.jsonl", "tests.json", "sub/.ai365/tests.json", ".ai365/my-tests.json"):
            self.assertIsNone(agents_store.skip_reason(alike), alike)                    # 그 자리 그 이름만 / only that exact path

    async def test_scan_survives_an_odd_test_result(self):
        self.add({".ai365/test-result.json": '{"at": "x", "model": "m", "tests": [{"name": "\\ud83d", "passed": 1}]}'})
        sc = await self.scan()                                                           # 500 이 아니다 / not a 500
        self.assertEqual(sc["test_result"]["tests"][0]["name"], "?")

    async def test_secret_files_through_the_api_both_ways(self):
        self.add({"keys/id_ecdsa": "K", ".git-credentials": "x", "token.json": "{}", "service-account.json": "{}"})
        for rel in ("keys/id_ecdsa", ".git-credentials", "token.json", "service-account.json"):
            r = await self.bundle_with(["AGENTS.md", rel])                               # include 로 / with include
            self.assertEqual((r.status_code, r.json()["detail"]), (422, f"넣을 수 없는 파일입니다({agents_store.REASON_SECRET}): {rel}"))
        old = await self.bundle()                                                        # include 없는 옛 방식 / the older way
        self.assertEqual([x["path"] for x in old["included"]], ["AGENTS.md", "양식.md"])
        for rel in ("keys/id_ecdsa", ".git-credentials", "token.json", "service-account.json"):
            self.assertIn({"path": rel, "reason": agents_store.REASON_SECRET}, old["skipped"])
        browser = agentic_store.create_session("7", "내 폴더", kind="browser")
        b = await self.bundle("7", browser["id"])
        r = await self.req("PUT", f"/api/agents/bundles/{b['bundle_id']}/files?acting_user_id=7&path=token.json", content=b"{}")
        self.assertEqual(r.json(), {"ok": False, "bytes": 0, "reason": agents_store.REASON_SECRET})

    async def test_the_deep_path_suggest_request_is_quick_and_runs_in_a_worker_thread(self):
        # 무거운 엔드포인트는 동기 함수라 FastAPI 가 작업자 스레드에서 돌린다(이벤트 루프를 막지 않는다) / the heavy endpoints are sync
        # functions, so FastAPI runs them in worker threads (the event loop stays free)
        for fn in (agents_api.suggest, agents_api.scan, agents_api.make_bundle):
            self.assertFalse(inspect.iscoroutinefunction(fn), fn.__name__)
        body = {"acting_user_id": "", "paths": deep_paths(), "texts": {h: DEEP_TEXT for h in DEEP_HEADS}, "include": []}
        small: dict = {}

        async def small_request():
            await asyncio.sleep(0.05)
            t0 = time.monotonic()
            r = await self.req("GET", "/api/agents?acting_user_id=")
            small.update(status=r.status_code, seconds=time.monotonic() - t0)
        t0 = time.monotonic()
        heavy, _ = await asyncio.gather(self.req("POST", "/api/agents/suggest", body, client=REMOTE), small_request())
        took = time.monotonic() - t0
        self.assertEqual((heavy.status_code, heavy.json()), (200, {"suggested": DEEP_HEADS}))
        self.assertLess(took, 2.0)                                                       # 고치기 전 30.1초 / 30.1 s before
        self.assertEqual(small["status"], 200)
        self.assertLess(small["seconds"], 2.0)                                           # 고치기 전 1.57초 / 1.57 s before

    async def test_flags(self):
        self.assertIs((await self.ok("GET", "/api/agents?acting_user_id="))["features"]["file_pick"], True)
        self.assertIs((await self.ok("GET", "/api/agentic/settings?acting_user_id="))["features"]["file_pick"], True)


if __name__ == "__main__":
    unittest.main()
