# -*- coding: utf-8 -*-
"""Agentic 6차 2A 수정 라운드(2026-12-27, 독립 검토 fix2a): 엔진(기억 · 그림 · 모델)의 결함 재현과 고친 뒤의 모양. 가짜 모델 · 가짜
Gemini 클라이언트 · 가짜 시계 · 임시 DB 만 쓴다(실제 LLM · 네트워크 없음).
1 할당량 소진(긴 429)은 기다리지 않고 바닥 아래 모델로 내려가 한 번 알린다 · 아래가 없으면 바로 '할당량' 오류(만료 시각), 짧은 429 는 기다린다
2 혼잡 기다림의 다시 시도는 키 하나만 두드리고 공용 쿨다운을 늘리지 않는다(다른 기능이 lite 로 떨어지지 않는다)
3 턴 끝 검사가 되돌린 중간 글은 답이 아니다([다시 시도] · 다음 턴 기억)
4 같은 파일 다시 읽기는 본문이 같을 때만 줄인다(대소문자 · 폴더 · 고친 뒤 읽기는 그대로)
5 다시 시도와 압축이 겹치면 원래 요청 글과 그림을 다시 싣는다
6 되돌리기 뒤 첫 턴의 기억에 '되돌렸다' 안내
7 기억은 압축 지점 뒤의 행만 읽고 압축하면 앞 행을 지운다
8 재생 글자 예산(AGENTIC_HISTORY_CHARS) · 바로 앞 턴은 접지 않는다 · 턴 안 압축 헛돌기 없음
9 그림은 요청마다 최근 8장만, 그림 바이트는 글 기억 상한과 따로
Agentic phase 6 stage-2A fix round (independent review fix2a): defect reproductions and the fixed shape of the engine (memory,
images, models), with fake models, fake Gemini clients, a fake clock and a temp DB only (no real LLM or network)."""
import asyncio
import os
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from google.genai import errors

from agentic6_helpers import Case6, H, F, L, MODELS, Script, pdf, png, write
from app import agentic_runner as runner, agentic_store, kst, llm
from app import settings as app_settings


def api_error(code: int, status: str, message: str = "x") -> errors.APIError:
    cls = errors.ServerError if code >= 500 else errors.ClientError
    return cls(code, {"error": {"code": code, "message": message, "status": status}}, None)


def quota(sec: float = 41235.5) -> errors.APIError:
    """긴 RetryInfo 의 429(하루 할당량 소진 꼴) / a 429 with a long RetryInfo (a spent daily quota)"""
    return api_error(429, "RESOURCE_EXHAUSTED", f"Resource has been exhausted. Please retry in {sec}s.")


# ── 가짜 Gemini 클라이언트: 모델 · 키마다 규칙 함수가 답(글) 또는 예외를 준다 / a fake Gemini client driven by a rule ──

def _chunk(text: str):
    part = SimpleNamespace(text=text, thought=False, function_call=None, thought_signature=None)
    return SimpleNamespace(text=text, candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])


class _Models:
    def __init__(self, box, key):
        self.box, self.key = box, key

    def _step(self, model):
        with self.box["lock"]:
            self.box["calls"].append((model, self.key))
        return self.box["rule"](model, self.key)

    def generate_content(self, model, contents, config):
        r = self._step(model)
        if isinstance(r, BaseException):
            raise r
        return SimpleNamespace(text=r, candidates=_chunk(r).candidates, function_calls=None)

    def generate_content_stream(self, model, contents, config):
        r = self._step(model)
        if isinstance(r, BaseException):
            raise r
        return iter([_chunk(r)])


def fake_client(box, keys: int = 3) -> llm.GeminiClient:
    box.setdefault("calls", [])
    box.setdefault("lock", threading.Lock())
    c = llm.GeminiClient.__new__(llm.GeminiClient)
    c._pool = [(i + 1, f"FAKE-{i + 1}") for i in range(keys)]
    c._clients = [SimpleNamespace(models=_Models(box, i + 1)) for i in range(keys)]
    c._chains = [list(MODELS) for _ in range(keys)]
    c._lock = threading.Lock()
    c._cursor = 0
    c._cooldown = {}
    c._unsupported = set()
    return c


class _ClientCase(Case6):
    """맨 위 루프를 실제 llm 회전 코드 + 가짜 Gemini 클라이언트로 돌린다 / the top-level loop over the real rotation and a fake client"""

    def setUp(self):
        super().setUp()
        agentic_store.update_session(self.sid, model=H)
        self.box = {"rule": lambda m, k: "답: 42"}
        self.client = fake_client(self.box)
        self.stack.enter_context(patch.object(llm, "_client", self.client))
        for name, value in (("GEMINI_503_COOLDOWN_SEC", 60.0), ("GEMINI_503_COOLDOWN_MAX_SEC", 600.0), ("BACKOFF_BASE_SEC", 0.0)):
            self.stack.enter_context(patch.object(llm.settings, name, value))

    def notes(self) -> list[str]:
        return [str(s.get("note") or "") for s in self.of("status")]

    def models_called(self) -> list[str]:
        return [m for m, _k in self.box["calls"]]


# ── 1. 할당량 소진 / quota exhaustion ──

class QuotaFallbackTests(_ClientCase):
    async def test_spent_quota_drops_below_the_floor_at_once_with_one_note(self):
        # 검토 재현: H · F = 긴 429, lite 정상, 기본 기다림 예산(180초) → 종전 184초 기다린 뒤 '계속 혼잡' 오류
        # The review's case: H and F give a long 429, lite works, the default wait budget → it used to wait 184 s and fail as busy
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 180.0))
        self.box["rule"] = lambda m, k: quota() if m in (H, F) else "답: 42"
        t0 = time.monotonic()
        runner.start_turn(self.sid, "안녕")
        await self.finish(timeout=20)
        self.assertLess(time.monotonic() - t0, 5.0)                                       # 기다리지 않는다 / no wait
        self.assertEqual(self.of("assistant")[-1]["text"], "답: 42")
        self.assertEqual(self.of("assistant")[-1].get("model"), L)
        note = runner.QUOTA_NOTE.format(floor="Gemini 3.5 Flash", model="Gemini 3.5 Flash-Lite")
        self.assertEqual(self.notes().count(note), 1)
        self.assertFalse([n for n in self.notes() if "혼잡" in n or "늦어" in n])        # 혼잡 · 늦음이라고 하지 않는다 / never 'busy'
        summary = self.of("summary")[-1]
        self.assertEqual((summary["models"], summary["fallback"]),
                         ([{"id": L, "label": "Gemini 3.5 Flash-Lite", "rounds": 1}], True))
        self.assertTrue(summary["round_log"][0].get("quota"))
        self.assertEqual(self.models_called().count(L), 1)
        # 다음 턴: 바닥 체인은 쿨다운으로 바로 건너뛰고(부르지 않는다) 다시 lite, 알림도 턴마다 한 번
        # The next turn: the floor chain is skipped by its cooldown (no calls) and lite answers again, one note per turn
        before = len(self.box["calls"])
        await self.turn("또")
        self.assertEqual(self.models_called()[before:], [L])
        self.assertEqual(self.notes().count(note), 2)
        self.assertNotIn("error", self.kinds())

    async def test_spent_quota_with_nothing_below_fails_at_once_with_the_reset_time(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 180.0))
        agentic_store.update_session(self.sid, model=L)                                  # lite 만(아래가 없다) / lite only
        self.box["rule"] = lambda m, k: quota(7200)
        t0 = time.monotonic()
        runner.start_turn(self.sid, "안녕")
        await self.finish(timeout=20)
        self.assertLess(time.monotonic() - t0, 5.0)
        err = self.of("error")[-1]
        hhmm = kst.from_epoch(time.time() + 7200).strftime("%H:%M")
        self.assertEqual(err["message"], runner.QUOTA_SPENT.format(at=hhmm))
        self.assertIs(err["retryable"], True)
        self.assertFalse([n for n in self.notes() if "혼잡" in n])
        # 아래 모델도 할당량 소진이면 같은 오류(아래로 한 번 내려간 뒤) / the same error when the model below is spent too
        agentic_store.update_session(self.sid, model=H)
        self.client._cooldown.clear()   # noqa: SLF001
        self.box["calls"].clear()
        await self.turn("또")
        self.assertEqual(self.of("error")[-1]["message"], runner.QUOTA_SPENT.format(at=hhmm))
        self.assertEqual(sorted(set(self.models_called())), sorted(MODELS))
        # 만료 시각을 모르면 시각 없는 문구 / without a known reset time the message has no time
        self.assertEqual(str(runner.QuotaSpent(None)), runner.QUOTA_SPENT_NO_TIME)

    async def test_a_short_429_is_waited_out_like_congestion(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 30.0))
        self.stack.enter_context(patch.object(runner, "BUSY_STEPS", (0.05,)))
        state = {"n": 0}

        def rule(m, k):
            if m in (H, F) and state["n"] < 6:
                state["n"] += 1
                return quota(0.4)                                                        # 분당 한도 꼴 / a per-minute limit
            return "기다린 뒤 답"
        self.box["rule"] = rule
        await self.turn("안녕")
        self.assertEqual(self.of("assistant")[-1]["text"], "기다린 뒤 답")
        self.assertNotEqual(self.of("assistant")[-1].get("model"), L)                     # 바닥 아래로 내려가지 않았다 / stayed above
        self.assertTrue([n for n in self.notes() if "혼잡" in n])
        self.assertFalse([n for n in self.notes() if "할당량" in n])

    async def test_the_move_notes_say_why(self):
        # 늦어서(첫 응답 제한 · 504) = '늦어', 503 · 전송 = '쓸 수 없어', 429 = 할당량 문구(답한 모델과 함께) / the reason decides the note
        cases = [(api_error(504, "DEADLINE_EXCEEDED"), runner.FALLBACK_NOTE),
                 (api_error(503, "UNAVAILABLE"), runner.UNAVAILABLE_NOTE),
                 (quota(), runner.QUOTA_NOTE.format(floor="Gemini 4 Hydrogen", model="Gemini 3.5 Flash"))]
        for err, note in cases:
            self.client._cooldown.clear()   # noqa: SLF001
            self.box["rule"] = lambda m, k, err=err: err if m == H else "F 의 답"
            before = len(self.of("status"))
            await self.turn("안녕")
            got = [str(s.get("note") or "") for s in self.of("status")[before:]]
            self.assertIn(note, got)
            others = {runner.FALLBACK_NOTE, runner.UNAVAILABLE_NOTE} - {note}
            self.assertFalse(others & set(got), (err, got))

    async def test_a_stop_ends_the_rotation_between_attempts(self):
        # 중단 뒤에는 남은 키 · 모델을 더 부르지 않는다(낮음) / after a stop no further keys or models are called (low item)
        entered, release = threading.Event(), threading.Event()
        self.gates.append(release)

        def rule(m, k):
            if not entered.is_set():
                entered.set()
                release.wait(10)
            return api_error(503, "UNAVAILABLE")
        self.box["rule"] = rule
        runner.start_turn(self.sid, "안녕")
        await self.until(entered.is_set)
        await runner.stop(self.sid)
        release.set()
        await asyncio.sleep(0.5)
        self.assertEqual(len(self.box["calls"]), 1)

    async def test_retries_count_their_own_time_against_the_wait_budget(self):
        # 기다림 예산은 라운드 시작부터, 다시 시도가 예산 안에 열리지 않으면 끊는다(낮음: 종전엔 실패 시점에만 봐 약 5분)
        # The budget runs from the round start and a retry not open within it is cut (low item: it used to run about 5 minutes)
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 0.6))
        self.stack.enter_context(patch.object(runner, "BUSY_STEPS", (0.1,)))
        state = {"n": 0}

        def rule(m, k):
            state["n"] += 1
            if state["n"] > 6:
                time.sleep(3.0)                                                          # 느린 다시 시도 / a slow retry
            return api_error(503, "UNAVAILABLE")
        self.box["rule"] = rule
        t0 = time.monotonic()
        await self.turn("안녕")
        self.assertLess(time.monotonic() - t0, 2.5)
        self.assertEqual(self.of("error")[-1]["message"], runner.BUSY_GIVE_UP)

    async def test_a_session_model_weaker_than_the_floor_is_its_own_floor(self):
        # 바닥 4-hydrogen · 세션 flash 면 flash 가 바닥(lite 로 내려가지 않는다) / floor hydrogen with a flash session: flash is the floor
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_MAIN_FLOOR", H))
        agentic_store.update_session(self.sid, model=F)
        self.assertEqual(runner.floor_chain([F, L]), [F])
        self.assertEqual(runner.round_floor([F, L]), F)
        self.box["rule"] = lambda m, k: api_error(503, "UNAVAILABLE") if m == F else "lite 답"
        await self.turn("안녕")
        self.assertNotIn(L, self.models_called())
        self.assertIn("error", self.kinds())


# ── 3. 턴 끝 검사가 되돌린 중간 글 / the interim text a turn-end check bounced ──

class BouncedTextTests(Case6):
    PROMISE = "네, 주간보고를 작성하겠습니다. 잠시만 기다려 주세요."

    async def test_a_bounced_promise_is_no_answer_for_retry_restart_or_history(self):
        self.script({"model": H, "text": self.PROMISE}, llm.ModelBusyError("전 키 실패"))
        await self.turn("주간보고 써 줘")
        self.assertEqual(self.kinds()[:6], ["user", "status", "assistant", "check", "error", "status"])
        self.assertIs(self.of("assistant")[0].get("bounced"), True)                       # 되돌린 표식 / the bounce mark
        self.assertIs(self.of("error")[-1]["retryable"], True)
        self.assertIsNotNone(runner.retry_target(self.sid))                               # 종전 None → 422 / used to be None
        self.assertIsNotNone(agentic_store.unanswered_turn(self.events()))               # 재시작 정리도 같은 판정 / boot cleanup too
        fake = self.script({"model": H, "text": "무엇을 도와드릴까요?"}, {"model": H, "text": "네"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        first = fake.top()[0]["messages"]
        self.assertEqual([(m["role"], m.get("content")) for m in first], [("user", "주간보고 써 줘")])   # 다시 보낸 요청 / resent
        await self.turn("고마워")
        hist = fake.top()[1]["messages"]
        self.assertNotIn(self.PROMISE, [m.get("content") for m in hist])                  # 되돌린 약속은 답이 아니다 / not an answer
        self.assertEqual([(m["role"], m.get("content")) for m in hist],
                         [("user", "주간보고 써 줘"), ("assistant", "무엇을 도와드릴까요?"), ("user", "고마워")])


# ── 4. 같은 파일 다시 읽기 줄이기 / shortening rereads of the same file ──

def _read(path: str, **extra) -> dict:
    return {"name": "read_file", "args": {"path": path, **extra}}


def _res(body: str) -> dict:
    return {"name": "read_file", "response": {"ok": True, "summary": "1줄 읽음", "detail": body}}


class RereadTests(Case6):
    def test_only_an_identical_later_body_shortens_an_earlier_read(self):
        msgs = []
        for path, body in (("1주차/일일보고.md", "ALPHA-1111"), ("일일보고.md", "ALPHA-1111"), ("일일보고.md", "BETA-2222"),
                           ("b.md", "SAME"), ("b.md", "SAME"), ("Notes.md", "N1"), ("notes.md", "N1")):
            msgs += [{"role": "assistant", "content": "", "calls": [_read(path)]}, {"role": "tool", "results": [_res(body)]}]
        self.assertEqual(runner._dedupe_reads(msgs), 1)   # noqa: SLF001
        bodies = [m["results"][0]["response"]["detail"] for m in msgs if m["role"] == "tool"]
        self.assertEqual(bodies, ["ALPHA-1111", "ALPHA-1111", "BETA-2222", runner.REREAD_NOTE, "SAME", "N1", "N1"])
        self.assertEqual(runner.REREAD_NOTE, "(같은 내용을 뒤에서 다시 읽었습니다)")

    async def test_a_read_before_an_edit_keeps_its_old_body(self):
        write(os.path.join(self.folder, "plan.md"), "예산 100\n")
        fake = self.script({"model": H, "calls": [_read("plan.md")]},
                           {"model": H, "calls": [{"name": "edit_file", "args": {"path": "plan.md", "old_string": "예산 100",
                                                                                   "new_string": "예산 200"}}]},
                           {"model": H, "calls": [_read("plan.md")]}, {"model": H, "text": "고쳤습니다"},
                           {"model": H, "text": "네"})
        await self.turn("예산을 200 으로 고쳐")
        self.assertTrue(all(r["ok"] for r in self.of("tool_result")), self.of("tool_result"))
        await self.turn("처음 값이 뭐였지?")
        tools = [m for m in fake.top()[-1]["messages"] if m["role"] == "tool"]
        details = [r["response"]["detail"] for m in tools for r in m["results"]]
        self.assertIn("예산 100", details[0])                                            # 고치기 전 내용이 남는다 / the old body stays
        self.assertIn("예산 200", details[2])
        self.assertNotIn(runner.REREAD_NOTE, details)


# ── 6. 되돌리기 뒤의 기억 / memory after an undo ──

def _git(cwd: str, *args: str) -> None:
    import shutil
    import subprocess
    r = subprocess.run([shutil.which("git") or "git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "core.autocrlf=false",
                        *args], cwd=cwd, capture_output=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(r.stderr.decode("utf-8", "replace"))


class UndoNoteTests(Case6):
    async def test_the_turn_after_an_undo_is_told_the_files_went_back(self):
        repo = os.path.join(self.folder, "repo")
        os.makedirs(repo)
        _git(repo, "init", "-q")
        write(os.path.join(repo, "plan.md"), "예산 100\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "init")
        rsid = agentic_store.create_session("", repo)["id"]
        fake = self.script({"model": H, "calls": [{"name": "edit_file", "args": {"path": "plan.md", "old_string": "예산 100",
                                                                                   "new_string": "예산 999"}}]},
                           {"model": H, "calls": [_read("plan.md")]}, {"model": H, "text": "확인했습니다"},
                           {"model": H, "text": "네"})
        runner.start_turn(rsid, "예산을 999 로")
        await self.finish(rsid)
        await runner.run_command(rsid, "undo", "", "/undo")
        with open(os.path.join(repo, "plan.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "예산 100\n")                                      # 되돌렸다 / restored
        runner.start_turn(rsid, "지금 예산은?")
        await self.finish(rsid)
        hist = fake.top()[-1]["messages"]
        texts = [str(m.get("content") or "") for m in hist]
        at = next(i for i, t in enumerate(texts) if t.startswith(runner.RESTORE_NOTE))
        self.assertIn("턴 시작 · 예산을 999 로", texts[at])                               # 되돌린 지점 / the restore point
        self.assertLess(max(i for i, m in enumerate(hist) if m["role"] == "tool"), at)   # 그 턴의 기록 뒤 / after that turn's rounds
        self.assertEqual(texts[-1], "지금 예산은?")
        self.assertEqual(hist[at]["role"], "user")
        self.assertEqual(hist[at + 1]["role"], "assistant")                              # 역할이 번갈아 온다 / roles alternate


# ── 5. 다시 시도와 압축이 겹칠 때 / a retry after its turn was folded ──

class RetryAfterFoldTests(Case6):
    async def test_a_retry_of_a_folded_turn_resends_the_request_and_its_image(self):
        import base64
        imgs = runner.prepare_images([{"name": "표.png", "mime": "image/png", "b64": base64.b64encode(png()).decode()}])
        self.script({"model": H, "calls": [{"name": "read_file", "args": {"path": "README.md"}}]},
                    llm.ModelUnreachableError("연결 실패"))
        runner.start_turn(self.sid, "그림 보고 정리해", images=imgs)
        await self.finish()
        self.assertIs(self.of("error")[-1]["retryable"], True)
        with patch.object(runner, "summarize", lambda texts, cap=runner.SUMMARY_CAP: "요약: 그림 정리 요청"):
            await runner.run_command(self.sid, "compact", "", "/compact")                 # 그 턴이 요약으로 접혔다 / folded
        fake = self.script({"model": H, "text": "정리했습니다"}, {"model": H, "text": "네"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        msgs = fake.top()[0]["messages"]
        self.assertEqual(msgs[0]["content"], "(이전 대화 요약)\n요약: 그림 정리 요청")
        self.assertEqual(msgs[-1]["content"], "그림 보고 정리해")                         # 원래 요청(RETRY_NOTE 아님) / the original
        self.assertEqual(len(msgs[-1].get("images") or []), 1)                           # 붙인 그림도 / and its image
        self.assertNotIn(runner.RETRY_NOTE, [m.get("content") for m in msgs])
        # 다음 턴의 기억에서도 그 다시 시도는 원래 요청 글 · 그림 / the next turn remembers the retry with its request and image
        await self.turn("고마워")
        hist = fake.top()[1]["messages"]
        users = [m for m in hist if m["role"] == "user"]
        self.assertEqual([m["content"].split("\n")[0] for m in users][1:], ["그림 보고 정리해", "고마워"])
        self.assertEqual(len(users[1].get("images") or []), 1)


# ── 7. 기억 읽기 · 지우기 / memory reads and deletes ──

def _lines(tag: str, chars: int) -> str:
    """여러 줄 글(한 줄 50자, 끝에 tag) / multi-line text ending with tag"""
    n = max(1, chars // 51)
    return "\n".join(f"{tag}-{i:05d} " + "가" * 42 for i in range(n)) + f"\n끝={tag}\n"


class MemoryReadTests(Case6):
    async def test_history_reads_only_rows_after_the_compaction_point_and_folding_deletes_the_rest(self):
        for n in range(3):
            write(os.path.join(self.folder, f"f{n}.txt"), _lines(f"F{n}", 2000))
        self.script(*[s for n in range(3) for s in ({"model": H, "calls": [_read(f"f{n}.txt")]}, {"model": H, "text": f"답{n}"})],
                    {"model": H, "text": "답3"})
        for n in range(3):
            await self.turn(f"요청{n}")
        ids = [c["call_id"] for c in self.of("tool_call")]
        seqs = [e["seq"] for e in self.events() if e["kind"] == "user"]
        with patch.object(runner, "summarize", lambda texts, cap=runner.SUMMARY_CAP: "요약"):
            await runner._compact_history(self.sid, seqs[2])   # noqa: SLF001
        self.assertEqual(set(agentic_store.get_memory(self.sid)), {ids[2]})              # 접힌 턴의 행은 지웠다 / folded rows deleted
        seen = []
        real = agentic_store.get_memory

        def spy(sid, call_ids=None):
            seen.append(call_ids)
            return real(sid, call_ids)
        with patch.object(agentic_store, "get_memory", spy):
            await self.turn("요청3")
        self.assertTrue(seen)
        self.assertTrue(all(c is not None for c in seen), seen)                          # 세션 전체를 읽지 않는다 / never the whole
        self.assertEqual({i for c in seen for i in c}, {ids[2]})

    def test_totals_come_from_a_covering_index_and_images_count_apart(self):
        from app import db
        with db._conn() as conn:
            plan = conn.execute("EXPLAIN QUERY PLAN SELECT COALESCE(SUM(bytes), 0) FROM agentic_memory WHERE session=? AND dropped=0",
                                ("x",)).fetchall()
        self.assertIn("COVERING INDEX idx_agentic_memory_live", " ".join(str(r["detail"]) for r in plan))
        name = agentic_store.save_attachment(self.sid, "vc1_1.png", b"\x89PNG" + b"0" * 50_000)
        agentic_store.put_memory(self.sid, "c1", call={"name": "view_file"}, response={"ok": True},
                                 images=[{"file": name, "mime": "image/png", "label": "a.png"}])
        self.assertLess(agentic_store.memory_bytes(self.sid), 1000)                      # 그림 파일은 글 기억에 들지 않는다 / text only

    def test_the_image_cap_drops_the_oldest_files_first(self):
        self.stack.enter_context(patch.object(agentic_store, "ATTACH_MAX_BYTES", 3500))
        names = []
        for n in range(5):
            names.append(agentic_store.save_attachment(self.sid, f"vc{n}_1.png", b"P" * 1000))
            time.sleep(0.02)
        folder = agentic_store.attach_dir(self.sid)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(names[2:]))     # 오래된 것부터 / oldest first

    def test_a_session_deleted_while_saving_leaves_nothing_behind(self):
        sid = agentic_store.create_session("", self.folder)["id"]
        agentic_store.delete_session(sid)
        self.assertIsNone(agentic_store.save_attachment(sid, "u1_1.png", b"P" * 10))
        self.assertFalse(agentic_store.attach_dir(sid).exists())
        agentic_store.put_memory(sid, "u1", images=[{"file": "u1_1.png", "label": "a"}])
        self.assertEqual(agentic_store.get_memory(sid), {})
        self.assertFalse(hasattr(agentic_store, "copy_attachment"))                      # 쓰는 곳 없던 함수 / the unused helper is gone

    async def test_rows_dropped_for_the_cap_still_name_their_images(self):
        import base64
        self.stack.enter_context(patch.object(agentic_store, "MEMORY_MAX_BYTES", 1))     # 모든 본문을 버린다 / drop every body
        imgs = runner.prepare_images([{"name": "표.png", "mime": "image/png", "b64": base64.b64encode(png()).decode()}])
        write(os.path.join(self.folder, "shot.png"), png(80, 60, (0, 0, 255)))
        fake = self.script({"model": H, "calls": [{"name": "view_file", "args": {"path": "shot.png"}}]}, {"model": H, "text": "봤습니다"},
                           {"model": H, "text": "네"})
        runner.start_turn(self.sid, "그림 봐", images=imgs)
        await self.finish()
        self.assertTrue(all(r["dropped"] for r in agentic_store.get_memory(self.sid).values()))
        self.stack.enter_context(patch.object(agentic_store, "ATTACH_MAX_BYTES", 1))     # 파일도 다 지운다 / and every file
        agentic_store.save_attachment(self.sid, "vzz_1.png", b"P")
        await self.turn("아까 그림은?")
        hist = fake.top()[-1]["messages"]
        self.assertIn("(그림: 표.png)", hist[0]["content"])                               # 사용자 글에 이름 / the user text names it
        tool = [m for m in hist if m["role"] == "tool"][0]["results"][0]
        self.assertIn("(그림: shot.png)", tool["response"]["detail"])                    # 본 그림도 이름 / and the viewed one


# ── 8. 재생 글자 예산 · 압축 / the replay budget and compaction ──

class HistoryBudgetTests(Case6):
    def setUp(self):
        super().setUp()
        self.summaries = []

        def summarize(texts, cap=runner.SUMMARY_CAP):
            self.summaries.append(len(texts))
            return "요약"
        self.stack.enter_context(patch.object(runner, "summarize", summarize))

    async def test_a_long_session_folds_half_the_budget_at_once_and_keeps_the_previous_turn(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_HISTORY_CHARS", 60_000))
        for n in range(10):
            write(os.path.join(self.folder, f"f{n}.txt"), _lines(f"F{n}", 15_000))
        fake = self.script(*[s for n in range(10) for s in ({"model": H, "calls": [_read(f"f{n}.txt")]},
                                                             {"model": H, "text": f"답{n}"})])
        for n in range(10):
            await self.turn(f"요청{n}")
        sent = [len(s["system"] or "") + sum(runner._msg_chars(m) for m in s["messages"]) for s in fake.top()]   # noqa: SLF001
        self.assertLessEqual(max(sent), 60_000 + 2 * 16_000)                             # 예산 + 이번 턴 + 앞 턴 / budget + two turns
        folds = [c for c in self.of("compact") if c["scope"] == "history"]
        self.assertTrue(1 <= len(folds) <= 4, len(folds))                                # 턴마다 접지 않는다 / not every turn
        for c in folds:
            prev = max(e["seq"] for e in self.events() if e["kind"] == "user" and e["seq"] < c.get("upto_seq", 1 << 62))
            self.assertLessEqual(c["keep_from"], prev)                                   # 바로 앞 턴은 남는다 / the previous turn stays

    async def test_no_thrashing_near_the_threshold(self):
        # 검토 재현: 히스토리가 임계의 92% 인 9라운드 턴 → 종전 4번째 라운드부터 매 라운드 요약(6번) / the review's case
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_HISTORY_CHARS", 100_000))
        write(os.path.join(self.folder, "big.txt"), _lines("BIG", 59_000))
        write(os.path.join(self.folder, "big2.txt"), _lines("BIG2", 30_000))
        for n in range(9):
            write(os.path.join(self.folder, f"s{n}.txt"), _lines(f"S{n}", 1500))
        self.script({"model": H, "calls": [_read("big.txt")]}, {"model": H, "text": "첫 답"})
        await self.turn("큰 파일 읽어")
        self.script({"model": H, "calls": [_read("big2.txt")]}, {"model": H, "text": "둘째 답"})
        await self.turn("또 읽어")
        self.summaries.clear()
        self.script(*[{"model": H, "calls": [_read(f"s{n}.txt")]} for n in range(9)], {"model": H, "text": "끝"})
        await self.turn("작은 파일 아홉 개")
        self.assertLessEqual(len(self.summaries), runner.TURN_COMPACT_MAX)               # 요약 호출 상한 / the summary-call cap

    async def _cut_off_big_turn(self, tokens: int):
        import base64
        self.stack.enter_context(patch.object(runner, "CONTEXT_TOKENS", tokens))
        for n in range(3):
            write(os.path.join(self.folder, f"r{n}.txt"), _lines(f"R{n}", 40_000))
        imgs = runner.prepare_images([{"name": "표.png", "mime": "image/png", "b64": base64.b64encode(png()).decode()}])
        self.script(*[{"model": H, "calls": [_read(f"r{n}.txt")]} for n in range(3)], llm.ModelUnreachableError("연결 실패"))
        runner.start_turn(self.sid, "세 파일을 그림과 견줘", images=imgs)
        await self.finish()
        fake = self.script({"model": H, "text": "끝"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        return fake.top()[0]["messages"]

    async def test_a_retry_right_after_a_big_cut_off_turn_keeps_that_turn_and_its_image(self):
        # 예산은 넘지만 창 안이면 바로 앞 턴은 접지 않는다 → 이어서 하기(원래 요청 · 그림 · 도구 라운드가 히스토리에)
        # Over the budget but inside the window: the previous turn stays → the retry continues (request, image, rounds in history)
        msgs = await self._cut_off_big_turn(70_000)   # 창 17.5만 자 · 예산(80%) 14만 자, 그 턴은 약 15만 자 / window 175k, budget 140k
        self.assertEqual((msgs[0]["content"], len(msgs[0].get("images") or [])), ("세 파일을 그림과 견줘", 1))
        self.assertEqual(sum(1 for m in msgs if m["role"] == "tool"), 3)
        self.assertEqual(msgs[-1]["content"], runner.RETRY_NOTE)
        self.assertFalse([c for c in self.of("compact") if c["scope"] == "history"])     # 바로 앞 턴은 접지 않았다 / not folded

    async def test_a_cut_off_turn_bigger_than_the_window_folds_and_the_retry_resends_it(self):
        # 검토 재현(5번, CONTEXT_TOKENS 50,000): 앞 턴만으로도 창을 넘어 접힌다 → 다시 시도는 원래 요청 글 · 그림을 다시 싣는다
        # The review's case (item 5): the previous turn alone passes the window and folds → the retry resends the request and image
        msgs = await self._cut_off_big_turn(50_000)
        self.assertTrue(msgs[0]["content"].startswith("(이전 대화 요약)"))
        self.assertEqual((msgs[-1]["content"], len(msgs[-1].get("images") or [])), ("세 파일을 그림과 견줘", 1))
        self.assertNotIn(runner.RETRY_NOTE, [m.get("content") for m in msgs])


# ── 9. 요청마다 그림 상한 / the per-request image cap ──

class RequestImageTests(Case6):
    async def test_one_turn_never_sends_more_than_eight_images(self):
        write(os.path.join(self.folder, "doc.pdf"), pdf(20))
        counts = []
        fake = Script(*[{"model": H, "calls": [{"name": "view_file", "args": {"path": "doc.pdf", "pages": f"{4 * n + 1}-{4 * n + 4}"}}]}
                        for n in range(5)], {"model": H, "text": "다 봤습니다"}, {"model": H, "text": "네"})

        def stream(messages, system=None, **kw):
            kw.pop("halt", None)
            n = sum(len(m.get("images") or []) + sum(len(r.get("images") or []) for r in m.get("results") or []) for m in messages)
            counts.append(n)
            return fake.stream(messages, system=system, **kw)
        self.stack.enter_context(patch("app.llm.stream", stream))
        self.stack.enter_context(patch("app.llm.generate_calls", fake.generate_calls))
        await self.turn("20쪽을 4쪽씩 봐")
        self.assertEqual(counts[:6], [0, 4, 8, 8, 8, 8])                                  # 종전 0 · 4 · 8 · 12 · 16 · 20 / used to grow
        last = fake.top()[5]["messages"]
        marks = " ".join(r["response"].get("detail", "") for m in last for r in m.get("results") or [])
        self.assertIn("(그림으로 봄: doc.pdf · 1쪽)", marks)                              # 뺀 그림은 이름 글로 / dropped ones as text
        await self.turn("다시 정리해")
        self.assertLessEqual(counts[-1], runner.HISTORY_IMAGES)

    def test_the_byte_cap_applies_too(self):
        big = {"mime": "image/png", "data": b"0" * (5 * 1024 * 1024), "label": "a"}
        lp = runner._Loop(task_id=None, convo=[{"role": "user", "content": "x"},   # noqa: SLF001
                                               {"role": "tool", "results": [{"name": "view_file", "response": {"detail": "d"},
                                                                             "images": [dict(big), dict(big), dict(big)]}]}],
                          history=[])
        self.assertEqual(runner._cap_request_images(lp), 1)   # noqa: SLF001 (12MB 안에 둘 / two fit in 12 MB)
        self.assertEqual(len(lp.convo[1]["results"][0]["images"]), 2)


# ── 낮음: 본문 상한 · PIL 전역 · 병렬 호출 재생 차례 / low items: body cap, the PIL global, parallel call replay order ──

class LowItemTests(Case6):
    async def test_an_oversized_message_body_is_refused_before_it_is_read(self):
        from app import agentic_api
        big = b'{"text": "' + b"x" * (agentic_api.MESSAGE_BODY_MAX + 10) + b'"}'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as client:
            r = await client.post(f"/api/agentic/sessions/{self.sid}/messages", content=big,
                                  headers={"content-type": "application/json"})
            self.assertEqual((r.status_code, r.json()["detail"]), (413, agentic_api.BODY_TOO_BIG))

            async def chunks():   # 길이 없이(chunked) / without a length
                yield b'{"text": "'
                for _ in range(30):
                    yield b"x" * (1024 * 1024)
                yield b'"}'
            r = await client.post(f"/api/agentic/sessions/{self.sid}/messages", content=chunks(),
                                  headers={"content-type": "application/json"})
            self.assertEqual(r.status_code, 413)
        self.script({"model": H, "text": "답"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages", {"acting_user_id": "", "text": "안녕"})
        self.assertEqual(r.status_code, 200)                                              # 보통 크기는 그대로 / normal sizes pass
        await self.finish()

    def test_thumbnails_never_touch_the_pil_global(self):
        from concurrent.futures import ThreadPoolExecutor

        from PIL import Image

        from app import agentic_docs
        before = Image.MAX_IMAGE_PIXELS
        data = png(400, 300)
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda _i: agentic_docs.thumb(data), range(60)))
        self.assertEqual(Image.MAX_IMAGE_PIXELS, before)                                 # 종전: None 으로 굳기도 했다 / used to stick at None

    async def test_parallel_calls_replay_in_the_order_the_model_gave_them(self):
        # task 는 다른 호출 뒤에 따로 돌아 이벤트 차례가 [read_file, task] 가 된다 → 다음 턴은 모델이 낸 [task, read_file] 로
        # task runs after the others, so the events read [read_file, task] → the next turn replays the model's [task, read_file]
        fake = self.script({"model": H, "calls": [{"name": "task", "args": {"description": "조사", "prompt": "README 를 봐",
                                                                           "preset": "explorer"}}, _read("README.md")]},
                           {"model": L, "text": "자식 끝"}, {"model": H, "text": "부모 끝"}, {"model": H, "text": "네"})
        await self.turn("맡기고 읽어")
        top_calls = [c["tool"] for c in self.of("tool_call") if not c.get("task_id")]
        self.assertEqual(top_calls, ["read_file", "task"])                                # 이벤트 차례 / event order
        await self.turn("다음")
        hist = fake.top()[-1]["messages"]
        self.assertEqual([c["name"] for m in hist for c in m.get("calls") or []], ["task", "read_file"])
        self.assertEqual([r["name"] for m in hist if m["role"] == "tool" for r in m["results"]], ["task", "read_file"])


# ── 2. 혼잡 기다림의 다시 시도 / retries while waiting out congestion ──

class ProbeTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("GEMINI_FIRST_RESPONSE_SEC", 0.0), ("GEMINI_503_COOLDOWN_SEC", 60.0),
                            ("GEMINI_503_COOLDOWN_MAX_SEC", 600.0), ("BACKOFF_BASE_SEC", 0.0)):
            p = patch.object(llm.settings, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.now = [1000.0]
        p = patch.object(llm.time, "monotonic", lambda: self.now[0])
        p.start()
        self.addCleanup(p.stop)
        self.box = {}
        self.client = fake_client(self.box)

    def test_busy_retries_probe_one_key_and_never_grow_the_shared_cooldown(self):
        # 검토 재현: 3분 동안 한 라운드 일정(0, +5, +10, +20, +30, +45, +60, +10초)으로 stream(바닥 F, 다시 시도는 F 쿨다운 무시), H · F 는 503.
        # 60초 뒤 F 만 회복 → 일반 generate(main) 는 F 가 답해야 한다(종전: 호출 51번 · F 쿨다운 600초 · lite 가 답함)
        # The review's case: one round's schedule over three minutes while H and F give 503; a minute later only F recovers and a
        # plain generate(main) must be answered by F (it used to make 51 calls, cool F for 600 s and answer with lite)
        busy = {"on": True}
        self.box["rule"] = lambda m, k: api_error(503, "UNAVAILABLE") if (m == H or (m == F and busy["on"])) else "ok"
        tools = [{"name": "x", "parameters": {"type": "OBJECT"}}]
        for n, step in enumerate((0, 5, 10, 20, 30, 45, 60, 10)):
            self.now[0] += step
            with self.assertRaises(llm.ModelBusyError):
                self.client.stream("hi", models=MODELS, floor=F, tools=tools, calls=[],
                                   ignore_cooldown=frozenset({F}) if n else False)
        round_calls = len(self.box["calls"])
        self.assertLessEqual(round_calls, 6 + 6 + 6)                                     # 두 바퀴 + 탐침 한 번씩 / two walks + one probe each
        until = max(self.client._cooldown[("gen", F, p)][0] for p in range(3))   # noqa: SLF001
        self.assertLessEqual(until - self.now[0], 240.0)                                # 600 초로 자라지 않았다 / never grew to 600 s
        self.assertNotIn(L, {m for m, _k in self.box["calls"]})
        busy["on"] = False
        self.now[0] += 60
        t = llm.CallTrace()
        self.assertEqual(self.client.generate("hi", tier="main", trace=t), "ok")
        self.assertEqual(t.model, F)                                                    # lite 가 아니다 / not lite

    def test_a_probe_tries_one_key_and_a_successful_probe_clears_that_cooldown(self):
        self.box["rule"] = lambda m, k: api_error(503, "UNAVAILABLE")
        with self.assertRaises(llm.ModelBusyError):
            self.client.stream("hi", models=[F], tools=[{"name": "x", "parameters": {"type": "OBJECT"}}], calls=[])
        self.assertEqual(len(self.box["calls"]), 3)
        strikes = dict(self.client._strikes)   # noqa: SLF001
        self.box["calls"].clear()
        with self.assertRaises(llm.ModelBusyError):
            self.client.stream("hi", models=[F], tools=[{"name": "x", "parameters": {"type": "OBJECT"}}], calls=[],
                               ignore_cooldown=frozenset({F}))
        self.assertEqual(len(self.box["calls"]), 1)                                      # 키 하나만 / one key only
        self.assertEqual(dict(self.client._strikes), strikes)   # noqa: SLF001 (연속 횟수 그대로 / the streak is unchanged)
        self.box["rule"] = lambda m, k: "ok"
        self.box["calls"].clear()
        list(self.client.stream("hi", models=[F], ignore_cooldown=frozenset({F})))
        probed = self.box["calls"][0][1] - 1
        self.assertEqual(self.client._cooling_reason("gen", F, probed), "")   # noqa: SLF001 (그 조합은 풀렸다 / that combo is free)

    def test_the_error_says_when_a_spent_quota_comes_back(self):
        self.box["rule"] = lambda m, k: quota(3600 * 5 if k == 1 else 3600 * 3) if m in (H, F) else "ok"
        with patch.object(llm.time, "time", lambda: 50_000.0):
            with self.assertRaises(errors.APIError) as cm:
                self.client.stream("hi", models=MODELS, floor=F, tools=[{"name": "x", "parameters": {"type": "OBJECT"}}],
                                   calls=[])
            self.assertAlmostEqual(llm.quota_wait(cm.exception), 3600 * 3, delta=1)      # 가장 이른 만료(상한 1시간과 무관) / earliest
            self.assertAlmostEqual(llm.quota_until(cm.exception), 50_000 + 3600 * 3, delta=1)
            # 다시 부르면 쿨다운으로 바로 실패해도 같은 정보 / an immediate cooling failure carries the same information
            with self.assertRaises(llm.QuotaCoolingError) as cm2:
                self.client.stream("hi", models=MODELS, floor=F, tools=[{"name": "x", "parameters": {"type": "OBJECT"}}],
                                   calls=[])
            self.assertAlmostEqual(llm.quota_wait(cm2.exception), 3600 * 3, delta=1)
        # 503 이 섞이면 할당량이 아니다(혼잡) / a 503 in the mix is congestion, not quota
        self.client._cooldown.clear()   # noqa: SLF001
        self.box["rule"] = lambda m, k: quota() if m == H else api_error(503, "UNAVAILABLE")
        with self.assertRaises(llm.ModelBusyError) as cm3:
            self.client.stream("hi", models=MODELS, floor=F, tools=[{"name": "x", "parameters": {"type": "OBJECT"}}], calls=[])
        self.assertIsNone(llm.quota_wait(cm3.exception))
        self.assertIsNone(llm.quota_wait(RuntimeError("x")))


if __name__ == "__main__":
    unittest.main()
