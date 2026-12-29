# -*- coding: utf-8 -*-
"""Agentic 4차(2026-12-22, 속도와 맥락 + 안전): 답 스트리밍(delta 묶음 · rid · reset · 다시 받기 · 중단 · snapshot · AGENTIC_STREAM=0) ·
첫 응답 제한 · 생각 깊이(effort, 400 이면 설정 없이 한 번 더) · 다시 시도(retryable · POST …/retry · 히스토리에서 뺌) · 이전 턴 도구
맥락(D) · 승인 미리보기(F) · 설정 조회 범위(H3) · '항상 허용' 규칙 보기 · 취소(H4) · 동시 실행 상한(H5) · 드라이브 루트(H6) · 기능
깃발(I). 가짜 llm.stream · generate_calls 만 쓴다(실제 LLM · 실 DB · 네트워크 없음).

Agentic phase 4 (2026-12-22, speed and context plus safety): answer streaming (delta batching, rid, reset, restarts, stop,
snapshot, AGENTIC_STREAM=0), the first-response limit, effort (one retry without a thinking config on a 400), retry
(retryable, POST …/retry, left out of the history), earlier tool context (D), the approval preview (F), the settings view
(H3), viewing and cancelling always-allow rules (H4), concurrency caps (H5), drive roots (H6) and feature flags (I). Fake
llm.stream and generate_calls only (no real LLM, real DB or network)."""
import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from google.genai import errors

from db_fixture import isolate_db
from app import agentic_api, agentic_exec, agentic_runner as runner, agentic_store, agentic_tools, db, llm
from app import settings as app_settings

MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
# agents · code_run(2026-12-26, 에이전트 배포 계약 H): 격리 실행은 setUp 이 끈다 / agents and code_run; setUp switches the runner off
# 6차(2026-12-27): pdf = save_pdf 를 쓸 수 있다 / phase 6: pdf = save_pdf is available
FEATURES = {"stream": True, "retry": True, "effort": True, "preview": True, "rules": True, "agents": True, "code_run": False,
            "pdf": True, "file_pick": True,   # file_pick: 6차 F 배포 ① 파일 고르기 / phase 6 F, deploy step 1
            "view": True, "attach_images": True,   # 6차 L · L2(2A): 그림으로 보기 · 그림 붙이기 / phase 6 L, L2: viewing and attaching
            "ask": True, "checks": True, "todo": True,   # 6차 D · C · M(2B): 되묻기 · 턴 끝 검사 · 할 일 / phase 6 D, C, M
            "agent_test": True}   # 6차 G(3단계): 에이전트 시험 / phase 6 G (stage 3): the agent test
LONG = "앞부분이 사십 자를 넘겨 바로 화면으로 보내지는 조각입니다. 정말 길어요."   # DELTA_CHARS(40) 이상 / at least 40 chars


def server_error(code: int = 503, status: str = "UNAVAILABLE") -> errors.APIError:
    return errors.ServerError(code, {"error": {"code": code, "message": "high demand", "status": status}}, None)


def bad_request() -> errors.APIError:
    return errors.ClientError(400, {"error": {"code": 400, "message": "thinking level is not supported",
                                              "status": "INVALID_ARGUMENT"}}, None)


def sig_error() -> errors.APIError:
    """서명 없는 함수 호출 400(실제 Gemini 메시지 꼴) / the 400 for a function call without a thought_signature"""
    return errors.ClientError(400, {"error": {"code": 400, "message": "Function call is missing a thought_signature in "
                                              "functionCall parts. Additional data, function call `default_api:read_file` , "
                                              "position 2.", "status": "INVALID_ARGUMENT"}}, None)


def eff_of(acting_user_id):
    """권한 함수 대역: '' = 슈퍼(None), 7 = m_agentic 있음 / stand-in for resources_api._eff"""
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True, "m_agentic": True} if aid == "7" else {"m_home": True},
            "nodes": {}, "mgmt": {}, "read": {}}


class FakeStream:
    """가짜 llm.stream: 대본 한 칸 = 예외(열 때 실패) · 블록 함수 · {"pieces": [글 · 블록 함수 · 예외], "calls": [(이름, 인자)]}.
    받은 인자(models · thinking · first_limit_sec · messages)를 기록한다.
    A fake llm.stream: a step is an exception (fails at open), a callable or {"pieces": [text, callable, exception], "calls":
    [(name, args)]}; records the arguments it got."""

    def __init__(self, *script):
        self.script = list(script)
        self.seen: list[dict] = []
        self.lock = threading.Lock()

    def __call__(self, messages, system=None, tier="main", models=None, thinking=None, tools=None, calls=None,
                 first_limit_sec=None):
        with self.lock:
            self.seen.append({"messages": [dict(m) for m in messages], "system": system, "models": models,
                              "thinking": thinking, "first_limit_sec": first_limit_sec, "tools": tools})
            step = self.script.pop(0) if self.script else {"pieces": ["끝났습니다."]}
        if callable(step):
            step = step()
        if isinstance(step, BaseException):
            raise step
        if calls is not None:
            calls.extend(dict(c) if isinstance(c, dict) else {"name": c[0], "args": c[1]} for c in step.get("calls", []))

        def gen():
            for p in step.get("pieces", []):
                if isinstance(p, BaseException):
                    raise p
                yield p() if callable(p) else p
        return gen()


def slow(text: str, sec: float = 0.25):
    def piece():
        time.sleep(sec)
        return text
    return piece


async def read_until(app, path: str, stop, timeout: float = 20.0, seen: bytearray | None = None) -> bytes:
    """ASGI 앱의 SSE 를 stop(본문) 이 참이 될 때까지 읽고 끊는다 / read the SSE until stop(body) holds, then disconnect"""
    url = httpx.URL("http://test" + path)
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": "GET",
             "scheme": "http", "path": url.path, "raw_path": url.raw_path.split(b"?")[0], "query_string": url.query,
             "root_path": "", "headers": [(b"host", b"test"), (b"accept", b"text/event-stream")],
             "client": ("127.0.0.1", 50000), "server": ("test", 80)}
    body = seen if seen is not None else bytearray()
    gone = asyncio.Event()
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await gone.wait()
        return {"type": "http.disconnect"}

    async def send(msg):
        if msg["type"] == "http.response.body":
            body.extend(msg.get("body", b""))
            if stop(bytes(body)):
                gone.set()

    await asyncio.wait_for(app(scope, receive, send), timeout)
    return bytes(body)


def sse_events(body: bytes) -> list[tuple[str, dict, bool]]:
    """SSE 본문 → [(event 이름, data JSON, id 줄이 있었나)] (event 줄이 없으면 'message') / SSE body → [(name, data, had an id)]"""
    out = []
    for block in body.decode("utf-8").replace("\r\n", "\n").split("\n\n"):
        name, data, has_id = "message", None, False
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data = line[5:].strip()
            elif line.startswith("id:"):
                has_id = True
        if data:
            out.append((name, json.loads(data), has_id))
    return out


class P4Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.folder = os.path.join(self.root, "proj")
        os.makedirs(self.folder)
        with open(os.path.join(self.folder, "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("# 데모\nThis is teh demo.\n")
        agentic_store.put_settings({"allowed_folders": [self.root], "deny_commands": [r"\bdanger_word\b"]})
        self.sid = agentic_store.create_session("", self.folder)["id"]
        # 격리 실행(2026-12-26)은 이 PC 의 docker 와 무관하게 꺼 둔다(깃발 code_run 이 늘 false) / the isolated runner is off here
        self.stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        self.gates: list[threading.Event] = []
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.llm.generate", side_effect=AssertionError("unexpected llm.generate")))
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", side_effect=AssertionError("unexpected web")))
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=AssertionError("unexpected generate_calls")))
        self.stack.enter_context(patch("app.notify.send_mail", side_effect=AssertionError("unexpected mail")))
        # 6차 O': 혼잡하면 기다렸다 다시(기본 180초)는 이 파일의 '바로 오류' 시험과 맞지 않아 끈다(기다림은 test_agentic_phase6_models 가 본다)
        # Phase 6 O': the busy wait (180 s by default) is off here, where tests expect an error at once (phase6_models tests the wait)
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 0.0))
        self.app = FastAPI()
        self.app.include_router(agentic_api.router)

    async def asyncTearDown(self):
        for g in self.gates:
            g.set()
        for r in list(runner.REGISTRY.values()):
            if r.alive:
                r.task.cancel()
                await asyncio.wait({r.task}, timeout=5)
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        for s in agentic_store.list_sessions("") + agentic_store.list_sessions("7"):
            agentic_exec.kill_session_tasks(s["id"])

    # ── 도우미 / helpers ──
    def stream(self, *script) -> FakeStream:
        fake = FakeStream(*script)
        self.stack.enter_context(patch("app.llm.stream", fake))
        return fake

    def hold(self, text: str = "늦은 답"):
        """모델 호출을 붙잡는 대본 칸 → (칸, entered) / a script step that holds the model call → (step, entered)"""
        release, entered = threading.Event(), threading.Event()
        self.gates.append(release)

        def step():
            entered.set()
            release.wait(10)
            return {"pieces": [text]}
        return step, entered

    def events(self, sid: str | None = None, after: int = 0) -> list[dict]:
        return agentic_store.list_events(sid or self.sid, after, 10000)

    def kinds(self, sid: str | None = None) -> list[str]:
        return [e["kind"] for e in self.events(sid)]

    def of(self, kind: str, sid: str | None = None) -> list[dict]:
        return [e["payload"] for e in self.events(sid) if e["kind"] == kind]

    def states(self, sid: str | None = None) -> list[str]:
        return [p["state"] for p in self.of("status", sid)]

    def pending(self) -> list[dict]:
        latest: dict[str, dict] = {}
        for p in self.of("approval"):
            latest[p["approval_id"]] = p
        return [p for p in latest.values() if p["decision"] == "pending"]

    @staticmethod
    def deltas(q: asyncio.Queue) -> list[dict]:
        out = []
        while not q.empty():
            ev = q.get_nowait()
            if ev is not runner.CLOSE and ev.get("transient") and ev.get("kind") == "delta":
                out.append(ev["payload"])
        return out

    @staticmethod
    def drain(q: asyncio.Queue) -> list[dict]:
        out = []
        while not q.empty():
            ev = q.get_nowait()
            if ev is not runner.CLOSE:
                out.append(ev)
        return out

    async def until(self, pred, timeout: float = 15.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if pred():
                return
            await asyncio.sleep(0.02)
        self.fail(f"시간 안에 조건이 맞지 않았습니다 / condition not met in time: {self.kinds()}")

    async def finish(self, sid: str | None = None, timeout: float = 20.0):
        self.assertTrue(await runner.join(sid or self.sid, timeout), "턴이 끝나지 않았습니다 / the turn did not end")

    async def req(self, method, path, json_body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as client:
            return await client.request(method, path, json=json_body)


# ────────────────────────────────────────────────────────
# A. 답 스트리밍 / answer streaming
# ────────────────────────────────────────────────────────

class StreamTests(P4Case):
    async def test_pieces_are_batched_every_40_chars_and_join_into_the_final_answer(self):
        self.stack.enter_context(patch.object(runner, "DELTA_SEC", 5.0))   # 시간 묶음은 끄고 글자 수만 / size batching only
        text = "가나다라마바사아자차" * 9
        pieces = ["  \n"] + [text[i:i + 10] for i in range(0, len(text), 10)]
        fake = self.stream({"pieces": pieces})
        q = runner.subscribe(self.sid)
        self.assertEqual(runner.start_turn(self.sid, "길게 답해"), {"queued": False})
        await self.finish()
        ds = self.deltas(q)
        self.assertEqual({tuple(sorted(d)) for d in ds}, {("rid", "text")})        # reset · snapshot 없음 / no reset or snapshot
        self.assertEqual(len({d["rid"] for d in ds}), 1)
        joined = "".join(d["text"] for d in ds)
        self.assertEqual(joined, text)                                              # 앞 공백은 보내지 않는다 / no leading whitespace
        self.assertTrue(all(len(d["text"]) >= runner.DELTA_CHARS for d in ds[:-1]), [len(d["text"]) for d in ds])
        self.assertLess(len(ds), len(pieces))
        answer = self.of("assistant")[-1]
        self.assertEqual(answer, {"text": joined, "rid": ds[0]["rid"]})           # 같은 rid 로 바꾼다 / swapped by rid
        self.assertEqual(self.kinds(), ["user", "status", "assistant", "summary", "context", "status"])   # delta 는 DB 밖 / not in the DB
        self.assertIsNone(runner.live_delta(self.sid))
        self.assertEqual((fake.seen[0]["models"], fake.seen[0]["thinking"]), (MODELS, None))

    async def test_a_slow_stream_is_flushed_every_80ms(self):
        self.stack.enter_context(patch.object(runner, "DELTA_CHARS", 10_000))    # 글자 수 묶음은 끄고 시간만 / time batching only
        self.stream({"pieces": ["첫 조각 ", slow("둘째 조각 "), slow("셋째 조각")]})
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "천천히")
        await self.finish()
        self.assertEqual([d["text"] for d in self.deltas(q)], ["첫 조각 ", "둘째 조각 ", "셋째 조각"])

    async def test_interim_text_and_its_calls_share_the_round_rid_and_the_event_comes_before_the_next_round(self):
        self.stream({"pieces": ["먼저 폴더를 ", "봅니다."], "calls": [("list_dir", {})]}, {"pieces": ["README.md 가 있습니다."]})
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "뭐가 있어?")
        await self.finish()
        evs = self.events()
        self.assertEqual([e["kind"] for e in evs], ["user", "status", "assistant", "tool_call", "tool_result", "assistant", "summary",
                                                    "context", "status"])
        interim, call, final = evs[2]["payload"], evs[3]["payload"], evs[5]["payload"]
        self.assertEqual(interim["text"], "먼저 폴더를 봅니다.")
        self.assertEqual(interim["rid"], call["rid"])                                 # 라운드 = rid / one round, one rid
        self.assertNotEqual(interim["rid"], final["rid"])                             # 라운드마다 새 rid / a new rid per round
        # 큐 순서: 앞 라운드의 delta → 그 assistant 이벤트 → 다음 라운드의 delta / queue order (FIFO)
        order, by_rid = [], {}
        for ev in self.drain(q):
            if ev.get("transient"):
                order.append(("delta", ev["payload"]["rid"]))
                by_rid[ev["payload"]["rid"]] = by_rid.get(ev["payload"]["rid"], "") + ev["payload"]["text"]
            elif ev["kind"] == "assistant":
                order.append(("assistant", ev["payload"]["rid"]))
        interim_at = order.index(("assistant", interim["rid"]))
        self.assertLess(interim_at, order.index(("delta", final["rid"])))
        self.assertTrue(all(r == interim["rid"] for _k, r in order[:interim_at]))
        self.assertEqual(order[-1], ("assistant", final["rid"]))
        self.assertEqual(by_rid, {interim["rid"]: interim["text"], final["rid"]: final["text"]})

    async def test_an_imitation_is_reset_before_the_model_is_asked_again(self):
        imitation = "[도구 호출]\nread_file(path=README.md) 를 부르겠습니다. 이 글은 사십 자를 넘깁니다."
        self.stream({"pieces": [imitation]}, {"calls": [("read_file", {"path": "README.md"})]}, {"pieces": ["읽었습니다."]})
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "읽어 줘")
        await self.finish()
        ds = self.deltas(q)
        first = ds[0]["rid"]
        self.assertEqual(ds[0]["text"], imitation)
        self.assertIn({"rid": first, "reset": True}, ds)                               # 흉내 글은 지운다 / the imitation is cleared
        answers = self.of("assistant")
        self.assertEqual([a["text"] for a in answers], ["읽었습니다."])
        self.assertNotIn(first, [a.get("rid") for a in answers])

    async def test_a_mid_stream_503_restarts_the_round_from_scratch_with_a_reset(self):
        fake = self.stream({"pieces": [LONG, server_error()]}, {"pieces": ["처음부터 다시 받은 답입니다."]})
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "답해")
        await self.finish()
        ds = self.deltas(q)
        rid = ds[0]["rid"]
        self.assertEqual(ds[0], {"rid": rid, "text": LONG})
        self.assertEqual(ds[1], {"rid": rid, "reset": True})                          # 다시 받는 중, 같은 rid / restarting, same rid
        self.assertEqual("".join(d["text"] for d in ds[2:]), "처음부터 다시 받은 답입니다.")
        self.assertEqual(self.of("assistant")[-1], {"text": "처음부터 다시 받은 답입니다.", "rid": rid})
        self.assertEqual(len(fake.seen), 2)
        self.assertEqual(fake.seen[0]["messages"], fake.seen[1]["messages"])          # 같은 라운드를 처음부터 / the same round again
        self.assertNotIn("error", self.kinds())

    async def test_three_mid_stream_failures_end_the_turn_with_a_retryable_error(self):
        self.stream(*[{"pieces": [LONG, server_error()]} for _ in range(3)])
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "답해")
        await self.finish()
        evs = self.drain(q)
        ds = [e["payload"] for e in evs if e.get("transient")]
        self.assertEqual(len([d for d in ds if d.get("reset")]), 3)                   # 다시 받기 2번 + 끝 / two restarts and the end
        err = self.of("error")[-1]
        self.assertIn("503", err["message"])
        self.assertIs(err["retryable"], True)
        self.assertEqual(self.states(), ["running", "error"])
        self.assertNotIn("assistant", self.kinds())
        self.assertIsNone(runner.live_delta(self.sid))
        last_status = max(i for i, e in enumerate(evs) if not e.get("transient") and e["kind"] == "status")
        self.assertFalse(any(e.get("transient") for e in evs[last_status:]))          # 턴 끝 뒤에는 delta 없음 / none after the end
        # 전송 오류는 '연결하지 못했습니다' 쪽 / transport errors end as unreachable
        self.stream(*[{"pieces": [LONG, httpx.RemoteProtocolError("peer closed")]} for _ in range(3)])
        runner.start_turn(self.sid, "또")
        await self.finish()
        self.assertIn("네트워크 오류", self.of("error")[-1]["message"])

    async def test_an_open_failure_ends_the_turn_at_once_without_restarts(self):
        fake = self.stream(llm.ModelBusyError("전 키 · 모델 실패"))
        runner.start_turn(self.sid, "답해")
        await self.finish()
        self.assertEqual(len(fake.seen), 1)                                           # 열 때의 실패는 다시 받지 않는다 / no restart
        self.assertEqual(self.kinds(), ["user", "status", "error", "status"])
        self.assertIs(self.of("error")[-1]["retryable"], True)

    async def test_stop_drops_pieces_that_arrive_after_it(self):
        release, entered = threading.Event(), threading.Event()
        self.gates.append(release)

        def late():
            entered.set()
            release.wait(10)
            return "늦게 온 조각"
        self.stream({"pieces": [LONG, late]})
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "길게")
        await self.until(lambda: entered.is_set() and runner.live_delta(self.sid) is not None)
        self.assertEqual(runner.live_delta(self.sid)["text"], LONG)
        self.assertTrue(await runner.stop(self.sid))
        self.assertIsNone(runner.live_delta(self.sid))
        self.assertEqual([d.get("text") for d in self.deltas(q)], [LONG])
        release.set()
        await asyncio.sleep(0.4)
        self.assertEqual(self.deltas(q), [])                                          # 늦은 조각은 보내지 않는다 / late pieces dropped
        self.assertEqual(self.kinds(), ["user", "status", "status"])
        stopped = self.of("status")[-1]
        self.assertEqual((stopped["state"], stopped["retryable"]), ("stopped", True))

    async def test_stream_off_uses_generate_calls_without_deltas_and_the_flag_says_so(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_STREAM", False))
        self.stack.enter_context(patch("app.llm.stream", side_effect=AssertionError("AGENTIC_STREAM=0 은 흘려 받지 않는다")))
        seen = []

        def calls(messages, system=None, tools=None, tier="main", models=None, **kw):
            seen.append(kw)
            return {"calls": [], "text": "비스트림 답"}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=calls))
        q = runner.subscribe(self.sid)
        runner.start_turn(self.sid, "답해")
        await self.finish()
        self.assertEqual(self.deltas(q), [])
        answer = self.of("assistant")[-1]
        self.assertEqual(answer["text"], "비스트림 답")
        self.assertRegex(answer["rid"], r"^r[0-9a-f]{7}$")
        # 생각 설정 · 첫 응답 제한 없음(6차: trace · floor · halt(2A 수정)만 더해진다) / no thinking or limit (phase 6 adds trace, floor, halt)
        self.assertEqual([{k: v for k, v in kw.items() if k not in ("trace", "floor", "halt")} for kw in seen], [{}])
        got = (await self.req("GET", "/api/agentic/settings?acting_user_id=")).json()
        self.assertEqual(got["features"], {**FEATURES, "stream": False})


class SseTests(P4Case):
    async def test_a_late_screen_gets_one_snapshot_then_only_new_pieces(self):
        release, entered = threading.Event(), threading.Event()
        self.gates.append(release)

        def rest():
            entered.set()
            release.wait(10)
            return "그리고 나머지 조각입니다."
        self.stream({"pieces": [LONG, rest]})
        runner.start_turn(self.sid, "길게")
        await self.until(lambda: entered.is_set() and runner.live_delta(self.sid) is not None)
        seen = bytearray()
        reader = asyncio.ensure_future(read_until(self.app, f"/api/agentic/sessions/{self.sid}/stream?acting_user_id=&after=0",
                                                  lambda b: b'"state": "idle"' in b, seen=seen))
        await self.until(lambda: b"snapshot" in seen)
        release.set()
        body = await reader
        evs = sse_events(body)
        names = [n for n, _d, _i in evs]
        snaps = [d for n, d, _i in evs if n == "delta" and d.get("snapshot")]
        self.assertEqual(len(snaps), 1)
        rid = snaps[0]["rid"]
        self.assertEqual(snaps[0], {"rid": rid, "text": LONG, "snapshot": True})
        self.assertFalse(any(has_id for n, _d, has_id in evs if n == "delta"))           # delta 에는 id 줄이 없다 / no id lines
        after = [d for n, d, _i in evs[names.index("delta") + 1:] if n == "delta"]
        self.assertEqual("".join(d.get("text", "") for d in after), "그리고 나머지 조각입니다.")   # 겹치지 않는다 / no duplicate
        final = [d for n, d, _i in evs if n == "message" and d["kind"] == "assistant"][-1]["payload"]
        self.assertEqual(final, {"text": LONG + "그리고 나머지 조각입니다.", "rid": rid})
        replay = [d["kind"] for n, d, _i in evs[:names.index("delta")]]
        self.assertEqual(replay, ["user", "status"])                                   # 재생 뒤에 snapshot / after the replay

    async def test_no_snapshot_when_nothing_streams(self):
        self.stream({"pieces": ["짧은 답"]})
        runner.start_turn(self.sid, "짧게")
        await self.finish()
        body = await read_until(self.app, f"/api/agentic/sessions/{self.sid}/stream?acting_user_id=&after=0",
                                lambda b: b.count(b"data:") >= 6)
        self.assertNotIn(b"event: delta", body)


# ────────────────────────────────────────────────────────
# B · E. 첫 응답 제한 · 생각 깊이 / first-response limit and effort
# ────────────────────────────────────────────────────────

class EffortTests(P4Case):
    async def test_the_first_limit_and_thinking_follow_the_session_effort(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_FIRST_RESPONSE_SEC", 7.0))
        fake = self.stream(*[{"pieces": ["답"]} for _ in range(5)])
        for effort in ("auto", "low", "medium", "high"):
            agentic_store.update_session(self.sid, effort=effort)
            runner.start_turn(self.sid, f"{effort} 로")
            await self.finish()
        self.assertEqual([(s["thinking"], s["first_limit_sec"]) for s in fake.seen],
                         [(None, 7.0), ("low", 7.0), ("medium", 14.0), ("high", 21.0)])
        self.assertEqual([s["models"] for s in fake.seen], [MODELS] * 4)
        with patch.object(app_settings, "AGENTIC_FIRST_RESPONSE_SEC", 0.0):           # 0 = 끔 / 0 turns it off
            runner.start_turn(self.sid, "끔")
            await self.finish()
        self.assertEqual(fake.seen[-1]["first_limit_sec"], 0.0)

    async def test_subagents_keep_no_thinking_and_no_limit(self):
        agentic_store.update_session(self.sid, effort="high")
        fake = self.stream({"calls": [("task", {"description": "조사", "prompt": "README 를 읽어라", "preset": "explorer"})]},
                           {"pieces": ["부모 끝"]})
        child = []

        def calls(messages, system=None, tools=None, tier="main", models=None, **kw):
            child.append(kw)
            return {"calls": [], "text": "자식 끝"}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=calls))
        runner.start_turn(self.sid, "맡겨")
        await self.finish()
        # 생각 설정 · 첫 응답 제한 · 모델 바닥이 없다(6차: 답한 모델 기록 trace 와 중단 표시 halt(2A 수정)만 더해진다)
        # No thinking, limit or floor (phase 6: only trace and, since the stage-2A fix, the stop flag halt)
        self.assertEqual([{k: v for k, v in kw.items() if k not in ("trace", "halt")} for kw in child], [{}])
        self.assertIsInstance(child[0]["trace"], llm.CallTrace)
        self.assertEqual([s["thinking"] for s in fake.seen], ["high", "high"])

    async def test_a_refused_thinking_level_is_retried_once_without_it(self):
        agentic_store.update_session(self.sid, effort="medium")
        fake = self.stream(bad_request(), {"pieces": ["생각 설정 없이 답"]})
        runner.start_turn(self.sid, "답해")
        await self.finish()
        self.assertEqual([s["thinking"] for s in fake.seen], ["medium", None])
        self.assertEqual(self.of("assistant")[-1]["text"], "생각 설정 없이 답")
        self.assertNotIn("error", self.kinds())
        # 비스트림 경로도 같다 / the non-stream path too
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_STREAM", False))
        seen = []

        def calls(messages, system=None, tools=None, tier="main", models=None, **kw):
            seen.append(kw)
            if kw.get("thinking"):
                raise bad_request()
            return {"calls": [], "text": "비스트림도 됩니다"}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=calls))
        runner.start_turn(self.sid, "또")
        await self.finish()
        # 6차 E · O': 맨 위 루프는 trace(답한 모델 기록) · floor(모델 바닥)도 받는다, 2A 수정: halt(중단 표시)도
        # Phase 6: the top level also gets trace and floor; stage-2A fix: halt (the stop flag) too
        self.assertEqual([{k: v for k, v in kw.items() if k not in ("trace", "floor", "halt")} for kw in seen],
                         [{"thinking": "medium"}, {}])
        self.assertEqual([kw.get("floor") for kw in seen], [app_settings.AGENTIC_MAIN_FLOOR] * 2)
        self.assertEqual(self.of("assistant")[-1]["text"], "비스트림도 됩니다")

    async def test_effort_is_checked_on_create_and_patch_and_reset_on_a_model_change(self):
        r = await self.req("POST", "/api/agentic/sessions", {"acting_user_id": "", "folder": self.folder, "effort": "high"})
        self.assertEqual((r.status_code, r.json()["session"]["effort"]), (200, "high"))
        r = await self.req("POST", "/api/agentic/sessions", {"acting_user_id": "", "folder": self.folder, "effort": "turbo"})
        self.assertEqual((r.status_code, r.json()["detail"]), (422, agentic_store.EFFORT_UNKNOWN))
        url = f"/api/agentic/sessions/{self.sid}"
        r = await self.req("PATCH", url, {"acting_user_id": "", "effort": "low"})
        self.assertEqual((r.status_code, r.json()["session"]["effort"]), (200, "low"))
        r = await self.req("PATCH", url, {"acting_user_id": "", "effort": "nope"})
        self.assertEqual(r.status_code, 422)
        narrow = [{**m, "efforts": ["low"]} if m["id"] == "gemini-3.5-flash-lite" else dict(m) for m in agentic_store.MODELS]
        with patch.object(agentic_store, "MODELS", narrow):
            r = await self.req("PATCH", url, {"acting_user_id": "", "model": "gemini-3.5-flash-lite", "effort": "high"})
            self.assertEqual((r.status_code, r.json()["detail"]), (422, agentic_store.EFFORT_UNSUPPORTED))
            agentic_store.update_session(self.sid, effort="high")
            r = await self.req("PATCH", url, {"acting_user_id": "", "model": "gemini-3.5-flash-lite"})
            self.assertEqual((r.json()["session"]["model"], r.json()["session"]["effort"]), ("gemini-3.5-flash-lite", "auto"))
            r = await self.req("PATCH", url, {"acting_user_id": "", "effort": "low"})
            self.assertEqual(r.json()["session"]["effort"], "low")
            # /model 도 같다 / /model behaves the same
            agentic_store.update_session(self.sid, model="gemini-4-hydrogen", effort="high")
            r = await self.req("POST", f"{url}/messages", {"acting_user_id": "", "text": "/model gemini-3.5-flash-lite"})
            self.assertEqual((r.json()["session"]["model"], r.json()["session"]["effort"]), ("gemini-3.5-flash-lite", "auto"))
        models = (await self.req("GET", "/api/agentic/models?acting_user_id=")).json()["models"]
        self.assertEqual([m["id"] for m in models], MODELS)
        for m in models:
            self.assertIsInstance(m["efforts"], list)
            self.assertNotIn("auto", m["efforts"])                                       # auto 는 화면이 늘 맨 앞에 / never listed
        # 실측 값(3.5 Flash 는 2026-12-26 다시 불러 확인) / the measured values (3.5 Flash confirmed again on 2026-12-26)
        self.assertEqual({m["id"]: m["efforts"] for m in models}, {mid: ["low", "medium", "high"] for mid in MODELS})


# ────────────────────────────────────────────────────────
# C. 다시 시도 / retry
# ────────────────────────────────────────────────────────

class RetryTests(P4Case):
    async def test_an_error_turn_is_retried_and_left_out_of_the_history(self):
        fake = self.stream(llm.ModelBusyError(), {"pieces": ["다시 받은 답"]}, {"pieces": ["다음 답"]})
        runner.start_turn(self.sid, "요약해 줘")
        await self.finish()
        self.assertIs(self.of("error")[-1]["retryable"], True)
        orig = next(e["seq"] for e in self.events() if e["kind"] == "user")
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual((r.status_code, r.json()["session"]["status"]), (200, "running"))
        self.assertIn("rules", r.json()["session"])
        await self.finish()
        self.assertEqual(self.of("user"), [{"text": "요약해 줘"}, {"text": "요약해 줘", "retry_of": orig}])
        self.assertEqual(fake.seen[1]["messages"], [{"role": "user", "content": "요약해 줘"}])   # 실패한 턴은 뺀다 / failed turn left out
        runner.start_turn(self.sid, "고마워")
        await self.finish()
        self.assertEqual(fake.seen[2]["messages"], [{"role": "user", "content": "요약해 줘"},
                                                    {"role": "assistant", "content": "다시 받은 답"},
                                                    {"role": "user", "content": "고마워"}])
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual((r.status_code, r.json()), (422, {"detail": "다시 시도할 요청이 없습니다"}))

    async def test_retry_needs_an_idle_session_and_a_retryable_ending(self):
        url = f"/api/agentic/sessions/{self.sid}/retry"
        r = await self.req("POST", url, {"acting_user_id": ""})
        self.assertEqual(r.status_code, 422)                                          # 턴이 없다 / no turn
        # 예산 거부로 멈춘 턴은 다시 시도 대상이 아니다 / a budget stop is not retryable
        agentic_store.put_settings({"budgets": {"max_steps": 1}})
        agentic_store.update_session(self.sid, steps=5)
        self.stream({"calls": [("read_file", {"path": "README.md"})]})
        runner.start_turn(self.sid, "읽어")
        await self.until(lambda: bool(self.pending()))
        runner.decide(self.sid, self.pending()[0]["approval_id"], "deny")
        await self.finish()
        self.assertEqual(self.states()[-1], "stopped")
        self.assertNotIn("retryable", self.of("status")[-1])
        self.assertEqual((await self.req("POST", url, {"acting_user_id": ""})).status_code, 422)
        # 실행 중이면 409 / 409 while running
        agentic_store.update_session(self.sid, steps=0)
        step, entered = self.hold()
        self.stream(step)
        runner.start_turn(self.sid, "붙잡혀")
        await self.until(entered.is_set)
        r = await self.req("POST", url, {"acting_user_id": ""})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, agentic_api.BUSY_RUN))
        self.assertEqual((await self.req("POST", url, {"acting_user_id": "7"})).status_code, 404)   # 남의 세션 / not the owner

    async def test_a_user_stop_and_a_server_restart_are_retryable_but_an_answer_is_not(self):
        step, entered = self.hold()
        fake = self.stream(step, {"pieces": ["다시 한 답"]})
        runner.start_turn(self.sid, "오래 걸리는 일")
        await self.until(entered.is_set)
        await runner.stop(self.sid)
        self.assertIs(self.of("status")[-1]["retryable"], True)
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        self.assertEqual(self.of("assistant")[-1]["text"], "다시 한 답")
        self.assertEqual(len(fake.seen), 2)
        # 서버 재시작: 답 없이 끊긴 턴만 retryable / a restart marks only an unanswered turn retryable
        cut = agentic_store.create_session("", self.folder)["id"]
        agentic_store.record_events(cut, [("user", {"text": "끊긴 요청"}), ("status", {"state": "running"})], status="running")
        done = agentic_store.create_session("", self.folder)["id"]
        agentic_store.record_events(done, [("user", {"text": "끝난 요청"}), ("assistant", {"text": "답"}),
                                           ("hook", {"event": "stop"})], status="running")   # stop 훅 도중 / during a stop hook
        agentic_store.init_agentic()
        self.assertEqual(self.of("status", cut)[-1], {"state": "stopped", "note": agentic_store.RESTART_NOTE, "retryable": True})
        self.assertEqual(self.of("status", done)[-1], {"state": "stopped", "note": agentic_store.RESTART_NOTE})
        self.assertEqual(runner.retry_target(cut)["payload"], {"text": "끊긴 요청"})
        self.assertIsNone(runner.retry_target(done))

    async def test_a_retried_command_expansion_keeps_its_expanded_prompt(self):
        agentic_store.record_events(self.sid, [("user", {"text": "/review a.py", "command": "review", "expanded": "리뷰하라: a.py"}),
                                               ("error", {"message": "모델 오류", "retryable": True}),
                                               ("status", {"state": "error"})], status="error")
        fake = self.stream({"pieces": ["리뷰했습니다."]})
        runner.start_retry(self.sid)
        await self.finish()
        retried = self.of("user")[-1]
        self.assertEqual(retried, {"text": "/review a.py", "retry_of": 1, "command": "review", "expanded": "리뷰하라: a.py"})
        self.assertEqual(fake.seen[0]["messages"], [{"role": "user", "content": "리뷰하라: a.py"}])


# ────────────────────────────────────────────────────────
# D. 이전 턴 도구 맥락 / earlier tool context
# ────────────────────────────────────────────────────────

class HistoryTests(P4Case):
    def rec(self, *items):
        return agentic_store.record_events(self.sid, list(items))

    @staticmethod
    def call(cid: str, tool: str, args: dict, **extra) -> tuple:
        return ("tool_call", {"call_id": cid, "tool": tool, "args": args, "label": "", "group": "read", **extra})

    @staticmethod
    def result(cid: str, tool: str, detail: str = "ok", ok: bool = True, **extra) -> tuple:
        return ("tool_result", {"call_id": cid, "tool": tool, "ok": ok, "summary": f"{tool} 결과", "detail": detail, **extra})

    def test_tool_rounds_ride_in_grouped_by_rid_without_subagent_internals(self):
        cut = runner._cut("x" * 5000, agentic_tools.EVENT_DETAIL_MAX)                # 이벤트에 저장되는 잘린 결과 / a stored cut result
        self.rec(("user", {"text": "첫 요청"}),
                 ("assistant", {"text": "둘 다 봅니다.", "rid": "r1"}),
                 self.call("c1", "read_file", {"path": "a.txt"}, rid="r1"),
                 self.call("c2", "list_dir", {}, rid="r1"),
                 self.result("c1", "read_file", cut),
                 self.result("c2", "list_dir", "목록"),
                 self.call("c3", "task", {"description": "d", "prompt": "p", "preset": "explorer"}, rid="r2",
                           subagent={"task_id": "tk_1", "preset": "explorer"}),
                 self.call("c4", "read_file", {"path": "inner.txt"}, task_id="tk_1"),
                 self.result("c4", "read_file", "자식이 읽은 글", task_id="tk_1"),
                 ("assistant", {"text": "자식 중간 글", "task_id": "tk_1"}),
                 self.result("c3", "task", "자식 보고"),
                 self.call("c5", "bash", {"command": "dir"}, rid="r3"),                 # 결과 없이 끊김 / cut before its result
                 ("assistant", {"text": "끝났습니다.", "rid": "r4"}),
                 ("summary", {"text": "도구 4회"}))
        hist = runner._history(self.sid, 1 << 62)
        self.assertEqual([m["role"] for m in hist], ["user", "assistant", "tool", "assistant", "tool", "assistant", "tool", "assistant"])
        self.assertEqual(hist[1], {"role": "assistant", "content": "둘 다 봅니다.",
                                   "calls": [{"name": "read_file", "args": {"path": "a.txt"}}, {"name": "list_dir", "args": {}}]})
        read_back = hist[2]["results"][0]["response"]
        self.assertTrue(read_back["detail"].endswith("\n" + runner.RESULT_CUT_NOTE), read_back["detail"][-40:])
        self.assertEqual(hist[2]["results"][1], {"name": "list_dir", "response": {"ok": True, "summary": "list_dir 결과",
                                                                                 "detail": "목록"}})
        self.assertEqual((hist[3]["content"], hist[3]["calls"][0]["name"]), ("", "task"))
        self.assertEqual(hist[4]["results"][0]["response"]["detail"], "자식 보고")
        self.assertEqual(hist[6]["results"], [{"name": "bash", "response": {"ok": False, "summary": runner.NO_RESULT,
                                                                           "detail": runner.NO_RESULT}}])   # 호출 수 = 응답 수
        self.assertEqual(hist[7], {"role": "assistant", "content": "끝났습니다."})
        dumped = json.dumps(hist, ensure_ascii=False)
        self.assertNotIn("inner.txt", dumped)                                         # 서브에이전트 안쪽은 뺀다 / no subagent internals
        self.assertNotIn("자식 중간 글", dumped)
        self.assertNotIn("thought_signature", dumped)

    def test_old_events_without_rid_become_one_call_per_round(self):
        self.rec(("user", {"text": "옛 요청"}), ("assistant", {"text": "먼저 봅니다."}),
                 self.call("c1", "read_file", {"path": "a.txt"}), self.call("c2", "glob", {"pattern": "*.md"}),
                 self.result("c1", "read_file"), self.result("c2", "glob"), ("assistant", {"text": "옛 답"}))
        hist = runner._history(self.sid, 1 << 62)
        self.assertEqual([(m["role"], m.get("content"), [c["name"] for c in m.get("calls", [])]) for m in hist if m["role"] != "tool"],
                         [("user", "옛 요청", []), ("assistant", "먼저 봅니다.", ["read_file"]), ("assistant", "", ["glob"]),
                          ("assistant", "옛 답", [])])

    def test_every_turn_carries_its_rounds_without_turn_or_char_caps(self):
        # 6차 K: 4차의 최근 6턴 · 12만 자 상한(HISTORY_TOOL_TURNS · HISTORY_TOOL_CHARS)은 없앴다. 압축 지점 뒤의 모든 턴이 원래 모양으로 실리고
        # 예산은 턴 시작의 압축이 맡는다(test_agentic_phase6_memory) / Phase 6 K: phase 4's 6-turn and 120,000-char caps are gone; every
        # turn after the compaction point rides in its original shape and the turn-start compaction keeps the budget (phase6_memory)
        for n in range(8):
            self.rec(("user", {"text": f"요청{n}"}), self.call(f"c{n}", "read_file", {"path": f"f{n}.txt"}, rid=f"r{n}"),
                     self.result(f"c{n}", "read_file", "y" * 300), ("assistant", {"text": f"답{n}", "rid": f"z{n}"}))
        hist = runner._history(self.sid, 1 << 62)
        self.assertEqual([m["role"] for m in hist], ["user", "assistant", "tool", "assistant"] * 8)
        self.assertEqual([m["content"] for m in hist[3::4]], [f"답{n}" for n in range(8)])
        self.assertFalse(hasattr(runner, "HISTORY_TOOL_TURNS") or hasattr(runner, "HISTORY_TOOL_CHARS"))

    def test_a_retried_turn_without_calls_is_left_out_and_one_with_calls_is_continued(self):
        # 도구 결과가 없는 끊긴 턴은 4차처럼 뺀다(같은 요청이 두 번 들어가지 않게) / a cut-off turn without results goes, as in phase 4
        self.rec(("user", {"text": "같은 요청"}), ("error", {"message": "x", "retryable": True}), ("status", {"state": "error"}),
                 ("user", {"text": "같은 요청", "retry_of": 1}), ("assistant", {"text": "다시 한 답", "rid": "r2"}))
        self.assertEqual(runner._history(self.sid, 1 << 62), [{"role": "user", "content": "같은 요청"},
                                                              {"role": "assistant", "content": "다시 한 답"}])
        # 6차 K: 도구 결과가 있는 끊긴 턴은 남기고, 다시 시도 턴은 RETRY_NOTE 로 이어서 한다(이미 한 일을 되풀이하지 않게)
        # Phase 6 K: a cut-off turn with results stays and the retry continues with RETRY_NOTE (no repeating finished work)
        other = agentic_store.create_session("", self.folder)["id"]
        agentic_store.record_events(other, [
            ("user", {"text": "같은 요청"}), self.call("c1", "read_file", {"path": "a.txt"}, rid="r1"),
            self.result("c1", "read_file"), ("error", {"message": "x", "retryable": True}), ("status", {"state": "error"}),
            ("user", {"text": "같은 요청", "retry_of": 1}), ("assistant", {"text": "다시 한 답", "rid": "r2"})])
        hist = runner._history(other, 1 << 62)
        self.assertEqual([m["role"] for m in hist], ["user", "assistant", "tool", "user", "assistant"])
        self.assertEqual((hist[0]["content"], hist[1]["calls"][0]["name"], hist[3]["content"], hist[4]["content"]),
                         ("같은 요청", "read_file", runner.RETRY_NOTE, "다시 한 답"))

    def test_the_compaction_input_counts_the_rounds_too(self):
        self.rec(("user", {"text": "요청"}), self.call("c1", "read_file", {"path": "a.txt"}, rid="r1"),
                 self.result("c1", "read_file", "본문 한 줄"), ("assistant", {"text": "답", "rid": "r2"}))
        texts = runner._history_texts(self.sid, agentic_store.get_session(self.sid))
        self.assertEqual(texts[0], "[사용자] 요청")
        self.assertIn("[호출] read_file(path=a.txt)", texts[1])
        self.assertTrue(texts[2].startswith("[도구 결과]\n- read_file → 성공"))
        self.assertEqual(texts[-1], "[에이전트] 답")


# ────────────────────────────────────────────────────────
# F. 승인 미리보기 / the approval preview
# ────────────────────────────────────────────────────────

class PreviewTests(P4Case):
    async def test_edit_and_write_approvals_carry_a_diff_without_writing(self):
        agentic_store.update_session(self.sid, perm_mode="ask")
        self.stream({"calls": [("edit_file", {"path": "README.md", "old_string": "teh", "new_string": "the"})]}, {"pieces": ["끝"]},
                    {"calls": [("write_file", {"path": "new/x.txt", "content": "a\nb\n"})]}, {"pieces": ["끝"]},
                    {"calls": [("edit_file", {"path": "README.md", "old_string": "없는 글", "new_string": "x"})]}, {"pieces": ["끝"]})
        got = []
        for text in ("고쳐", "만들어", "없는 곳"):
            runner.start_turn(self.sid, text)
            await self.until(lambda: bool(self.pending()))
            ap = self.pending()[0]
            got.append(ap.get("preview"))
            with open(os.path.join(self.folder, "README.md"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "# 데모\nThis is teh demo.\n")               # 계산만 했다 / nothing was written
            runner.decide(self.sid, ap["approval_id"], "deny")
            await self.finish()
        edit, write, missing = got
        self.assertEqual(set(edit), {"diff", "added", "removed", "new_file", "truncated"})
        self.assertEqual((edit["added"], edit["removed"], edit["new_file"], edit["truncated"]), (1, 1, False, False))
        self.assertIn("-This is teh demo.\n+This is the demo.\n", edit["diff"])
        self.assertEqual((write["added"], write["removed"], write["new_file"]), (2, 0, True))
        self.assertIn("+a\n+b\n", write["diff"])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "new")))
        self.assertIsNone(missing)                                                    # 계산 실패 = 미리보기 없음 / no preview

    async def test_a_large_diff_is_cut_and_a_secrets_file_gets_no_preview(self):
        agentic_store.update_session(self.sid, perm_mode="ask")
        secret = os.path.join(self.folder, "secret.env")
        with open(secret, "w", encoding="utf-8") as f:
            f.write("KEY=abc\n")
        big = "".join(f"줄 {i}\n" for i in range(6000))
        self.stack.enter_context(patch.object(agentic_exec, "PROTECTED_FILES", {os.path.normcase(os.path.realpath(secret))}))
        self.stream({"calls": [("write_file", {"path": "big.txt", "content": big})]}, {"pieces": ["끝"]},
                    {"calls": [("write_file", {"path": "secret.env", "content": "KEY=x\n"})]}, {"pieces": ["끝"]})
        got = []
        for text in ("크게", "비밀"):
            runner.start_turn(self.sid, text)
            await self.until(lambda: bool(self.pending()))
            got.append(self.pending()[0])
            runner.decide(self.sid, got[-1]["approval_id"], "deny")
            await self.finish()
        pv = got[0]["preview"]
        self.assertEqual((pv["truncated"], pv["added"], pv["new_file"]), (True, 6000, True))
        self.assertLessEqual(len(pv["diff"]), agentic_tools.PREVIEW_DIFF_MAX)
        self.assertNotIn("preview", got[1])                                           # 비밀 파일은 미리보기 없음 / never for secrets


# ────────────────────────────────────────────────────────
# H · I. 설정 조회 범위 · 규칙 · 상한 · 드라이브 루트 · 깃발 / settings view, rules, caps, drive roots, flags
# ────────────────────────────────────────────────────────

class SettingsViewTests(P4Case):
    async def test_non_super_users_get_hooks_and_deny_commands_redacted_and_everyone_gets_the_flags(self):
        agentic_store.put_settings({"hooks": [{"event": "pre_tool", "command": "echo hi"}]})
        su = (await self.req("GET", "/api/agentic/settings?acting_user_id=")).json()
        self.assertEqual(su["features"], FEATURES)
        self.assertNotIn("redacted", su)
        self.assertEqual((len(su["settings"]["hooks"]), su["settings"]["deny_commands"]), (1, [r"\bdanger_word\b"]))
        self.assertEqual(su["settings"]["budgets"]["max_sessions_total"], 12)          # 저장된 적 없어도 기본값 / default even unsaved
        user = (await self.req("GET", "/api/agentic/settings?acting_user_id=7")).json()
        self.assertEqual((user["settings"]["hooks"], user["settings"]["deny_commands"], user["redacted"]),
                         ([], [], ["hooks", "deny_commands"]))
        self.assertEqual(user["features"], FEATURES)
        self.assertEqual(len(agentic_store.get_settings()["hooks"]), 1)               # 저장값은 그대로 / storage untouched
        put = (await self.req("PUT", "/api/agentic/settings", {"acting_user_id": "", "settings": {"default_perm": "ask"}})).json()
        self.assertEqual(put["features"], FEATURES)


class RuleTests(P4Case):
    async def test_rules_show_stable_ids_and_labels_and_can_be_cancelled_even_while_running(self):
        agentic_store.update_session(self.sid, rules=[{"tool": "bash", "prefix": "python"}, {"tool": "edit_file"}])
        url = f"/api/agentic/sessions/{self.sid}"
        rules = (await self.req("GET", f"{url}?acting_user_id=")).json()["session"]["rules"]
        self.assertEqual([(r["tool"], r["label"]) for r in rules], [("bash", "python …"), ("edit_file", "edit_file")])
        self.assertTrue(all(r["id"].startswith("r") and len(r["id"]) == 11 for r in rules))
        self.assertEqual([r["id"] for r in agentic_store.get_session(self.sid)["rules"]], [r["id"] for r in rules])   # 안정 / stable
        with db._conn() as conn:
            stored = json.loads(conn.execute("SELECT rules FROM agentic_sessions WHERE id=?", (self.sid,)).fetchone()[0])
        self.assertEqual(stored, [{"tool": "bash", "prefix": "python"}, {"tool": "edit_file"}])   # 저장 모양 그대로 / unchanged
        step, entered = self.hold()
        self.stream(step)
        runner.start_turn(self.sid, "붙잡혀")
        await self.until(entered.is_set)
        r = await self.req("DELETE", f"{url}/rules/{rules[0]['id']}?acting_user_id=")
        self.assertEqual(r.status_code, 200, r.text)                                  # 실행 중에도 된다 / fine while running
        self.assertEqual([x["tool"] for x in r.json()["session"]["rules"]], ["edit_file"])
        self.assertEqual(agentic_tools.classify(agentic_store.get_session(self.sid), "bash", {"command": "python x.py"},
                                                agentic_store.get_settings()), "auto_cmd")   # 다음 판정부터 / from the next check
        r = await self.req("DELETE", f"{url}/rules/{rules[0]['id']}?acting_user_id=")
        self.assertEqual((r.status_code, r.json()), (404, {"detail": "허용 규칙을 찾을 수 없습니다"}))
        self.assertEqual((await self.req("DELETE", f"{url}/rules/{rules[1]['id']}?acting_user_id=7")).status_code, 404)

    async def test_the_always_decision_answer_already_lists_the_new_rule(self):
        self.stack.enter_context(patch("app.agentic_tools.run_tool", return_value=(True, "ok", "ok", {})))
        self.stream({"calls": [("bash", {"command": "python make.py"})]}, {"pieces": ["끝"]},
                    {"calls": [("bash", {"command": "python make.py"})]}, {"pieces": ["끝"]})
        runner.start_turn(self.sid, "돌려")
        await self.until(lambda: bool(self.pending()))
        ap = self.pending()[0]
        self.assertEqual((ap["reason"], ap["rule"]), ("auto_cmd", {"tool": "bash", "prefix": "python"}))   # H1: 스크립트는 승인
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/approvals/{ap['approval_id']}",
                           {"acting_user_id": "", "decision": "always"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([(x["tool"], x["prefix"], x["label"]) for x in r.json()["session"]["rules"]],
                         [("bash", "python", "python …")])                            # 응답에 바로 / in the answer at once
        await self.finish()
        runner.start_turn(self.sid, "또")
        await self.finish()
        rules = agentic_store.get_session(self.sid)["rules"]
        self.assertEqual([{k: v for k, v in x.items() if k not in ("id", "label")} for x in rules], [{"tool": "bash", "prefix": "python"}])
        self.assertEqual(len([e for e in self.of("approval") if e["decision"] == "pending"]), 1)   # 둘째는 묻지 않았다 / no second ask


class CapTests(P4Case):
    async def test_the_session_cap_is_per_owner_and_the_total_cap_is_server_wide(self):
        agentic_store.put_settings({"budgets": {"max_sessions": 1, "max_sessions_total": 2}})
        script = []
        for _ in range(4):
            step, _entered = self.hold()
            script.append(step)
        self.stream(*script)
        other_mine = agentic_store.create_session("", self.folder)["id"]
        r = await self.req("POST", "/api/agentic/sessions", {"acting_user_id": "7", "folder": self.folder})
        theirs = r.json()["session"]["id"]

        async def post(sid, who=""):
            return await self.req("POST", f"/api/agentic/sessions/{sid}/messages", {"acting_user_id": who, "text": "일해"})
        self.assertEqual((await post(self.sid)).status_code, 200)
        busy = await post(other_mine)
        self.assertEqual((busy.status_code, busy.json()["detail"]),
                         (409, "동시 실행 상한(1개)에 닿았습니다. 다른 세션이 끝난 뒤 다시 보내 주세요"))
        self.assertEqual((await post(theirs, "7")).status_code, 200)                  # 다른 사용자는 따로 센다 / counted per owner
        agentic_store.put_settings({"budgets": {"max_sessions": 3}})
        full = await post(other_mine)
        self.assertEqual((full.status_code, full.json()["detail"]),
                         (409, "서버가 동시에 돌릴 수 있는 세션 수(2개)에 닿았습니다. 잠시 뒤 다시 보내 주세요"))
        for bad in (0, 101, "x"):
            r = await self.req("PUT", "/api/agentic/settings", {"acting_user_id": "", "settings": {"budgets": {"max_sessions_total": bad}}})
            self.assertEqual(r.status_code, 422, bad)
        self.assertEqual(agentic_store.get_settings()["budgets"]["max_sessions_total"], 2)
        self.assertEqual(agentic_store.DEFAULT_BUDGETS["max_sessions_total"], 12)


class RootFolderTests(P4Case):
    async def test_file_system_roots_are_refused_as_allowed_session_and_extra_folders(self):
        root = (os.path.splitdrive(self.root)[0] + "\\") if os.name == "nt" else "/"
        detail = {"detail": agentic_store.ROOT_FOLDER}
        r = await self.req("PUT", "/api/agentic/settings", {"acting_user_id": "", "settings": {"allowed_folders": [self.root, root]}})
        self.assertEqual((r.status_code, r.json()), (422, detail))
        r = await self.req("POST", "/api/agentic/sessions", {"acting_user_id": "", "folder": root})
        self.assertEqual((r.status_code, r.json()), (422, detail))
        r = await self.req("PATCH", f"/api/agentic/sessions/{self.sid}", {"acting_user_id": "", "extra_folders": [root]})
        self.assertEqual((r.status_code, r.json()), (422, detail))
        # 이미 저장된 루트는 그대로(다른 키 저장은 된다, 허용 폴더를 다시 저장할 때 걸린다) / a stored root stays until the next save
        with db._conn() as conn:
            conn.execute("UPDATE agentic_settings SET value=? WHERE key='allowed_folders'", (json.dumps([self.root, root]),))
        self.assertEqual(agentic_store.get_settings()["allowed_folders"], [self.root, root])
        r = await self.req("PUT", "/api/agentic/settings", {"acting_user_id": "", "settings": {"default_perm": "ask"}})
        self.assertEqual(r.status_code, 200)
        if os.name == "nt":
            cases = {"C:\\": True, "C:\\Users": False, "\\\\server\\share": True, "\\\\server\\share\\x": False, "": False}
            for path, want in cases.items():
                self.assertEqual(agentic_store.is_fs_root(path), want, path)
        self.assertTrue(agentic_store.is_fs_root("/"))


# ────────────────────────────────────────────────────────
# 4차 보강(2026-12-22, 서버 검토 결함) / phase 4 follow-up (server review findings)
# ────────────────────────────────────────────────────────

class HookViewTests(P4Case):
    """보강 2(H3): 슈퍼가 아니면 /hooks 와 hook 이벤트에 전역 훅 명령이 없다(폴더 훅은 그대로)
    Follow-up 2 (H3): non-super owners see no global hook commands in /hooks or hook events (folder hooks unchanged)"""

    async def test_non_super_owners_get_no_global_hook_commands_but_folder_hooks_keep_theirs(self):
        from app import agentic_hooks
        agentic_store.put_settings({"hooks": [{"event": "user_prompt", "command": "echo global-hook-ran"},
                                              {"event": "stop", "command": "echo global-stop-ran"}]})
        os.makedirs(os.path.join(self.folder, ".ai365"))
        with open(os.path.join(self.folder, ".ai365", "hooks.json"), "w", encoding="utf-8") as f:
            json.dump({"hooks": [{"event": "user_prompt", "command": "echo folder-hook-ran"}]}, f)
        trust = "allow:" + agentic_hooks.load_folder_hooks(self.folder)["hash"]
        theirs = agentic_store.create_session("7", self.folder)["id"]
        for sid in (self.sid, theirs):
            agentic_store.update_session(sid, hooks_trust=trust)
        self.stream({"pieces": ["답 하나"]}, {"pieces": ["답 둘"]})
        for sid in (self.sid, theirs):
            runner.start_turn(sid, "안녕")
            await self.finish(sid)
        mine = {(h["source"], h["event"]): h for h in self.of("hook")}
        hidden = {(h["source"], h["event"]): h for h in self.of("hook", theirs)}
        self.assertEqual(set(hidden), {("global", "user_prompt"), ("global", "stop"), ("folder", "user_prompt")})
        self.assertEqual(mine[("global", "user_prompt")]["command"], "echo global-hook-ran")      # 슈퍼는 그대로 / super unchanged
        self.assertNotIn("command", hidden[("global", "user_prompt")])
        self.assertNotIn("command", hidden[("global", "stop")])
        self.assertIn("global-hook-ran", hidden[("global", "user_prompt")]["output"])            # 출력은 그대로 / output kept
        self.assertEqual(hidden[("folder", "user_prompt")]["command"], "echo folder-hook-ran")   # 폴더 훅은 그대로 / folder kept
        await runner.run_command(theirs, "hooks", "", "/hooks")
        text = self.of("assistant", theirs)[-1]["text"]
        self.assertIn("[전역 훅]\n- 2개(stop · user_prompt). 슈퍼 관리자만 볼 수 있습니다\n", text)
        self.assertNotIn("echo global", text)
        self.assertIn("echo folder-hook-ran", text)
        await runner.run_command(self.sid, "hooks", "", "/hooks")
        text = self.of("assistant")[-1]["text"]
        self.assertIn("- user_prompt · 전부 · echo global-hook-ran", text)
        self.assertNotIn(runner.HOOK_HIDDEN, text)


class FoldTests(P4Case):
    """보강 3(D 방어): 지난 턴 도구 라운드가 실린 히스토리에서 넘길 수 없는 400 이 나면 그 턴의 히스토리를 글 한 쌍으로 접고 한 번
    더(턴마다 한 번, 턴 끝까지 접은 채, 로그 한 줄). 생각 깊이 재시도와의 순서 · 횟수가 정해져 있다.
    Follow-up 3 (D defence): a non-retryable 400 with past-turn tool rounds in the history folds that history into text pairs
    and calls once more (once per turn, folded until the turn ends, one log line), in a fixed order with the effort retry."""

    def setUp(self):
        super().setUp()
        agentic_store.record_events(self.sid, [
            ("user", {"text": "첫 요청"}),
            ("tool_call", {"call_id": "c1", "tool": "read_file", "args": {"path": "README.md"}, "label": "", "group": "read",
                           "rid": "r1"}),
            ("tool_result", {"call_id": "c1", "tool": "read_file", "ok": True, "summary": "read_file 결과", "detail": "본문"}),
            ("assistant", {"text": "첫 답", "rid": "r2"}),
            ("summary", {"text": "도구 1회"})])

    @staticmethod
    def rounds_in(messages: list) -> int:
        return sum(1 for m in messages if m.get("calls") or m.get("role") == "tool")

    async def test_a_signature_400_folds_the_history_once_and_the_turn_answers(self):
        fake = self.stream(sig_error(), {"calls": [("read_file", {"path": "README.md"})]}, {"pieces": ["접은 뒤 답"]})
        with self.assertLogs("ai365.agentic", level="WARNING") as logs:
            runner.start_turn(self.sid, "다음 요청")
            await self.finish()
        self.assertEqual(self.of("assistant")[-1]["text"], "접은 뒤 답")
        self.assertNotIn("error", self.kinds())
        first, folded, after = (s["messages"] for s in fake.seen)
        self.assertEqual(self.rounds_in(first), 2)                                    # 지난 턴 라운드 / the past round
        self.assertEqual(folded, [{"role": "user", "content": "첫 요청"}, {"role": "assistant", "content": "첫 답"},
                                  {"role": "user", "content": "다음 요청"}])           # 글 한 쌍 / a text pair
        self.assertEqual(after[:len(folded)], folded)                                 # 턴 끝까지 접은 채 / stays folded
        self.assertEqual(self.rounds_in(after), 2)                                    # 이번 턴 라운드만 / this turn's round only
        self.assertEqual(len([r for r in logs.output if "글 한 쌍으로 접고" in r]), 1)
        fake2 = self.stream({"pieces": ["다음 턴 답"]})
        runner.start_turn(self.sid, "그다음")
        await self.finish()
        self.assertEqual(self.rounds_in(fake2.seen[0]["messages"]), 4)                # 다음 턴은 다시 라운드를 싣는다 / next turn: rounds again

    async def test_without_past_rounds_or_on_a_second_400_the_turn_fails_without_a_loop(self):
        bare = agentic_store.create_session("", self.folder)["id"]
        fake = self.stream(sig_error())
        runner.start_turn(bare, "요청")
        await self.finish(bare)
        self.assertEqual(len(fake.seen), 1)                                           # 접을 라운드가 없다 / nothing to fold
        self.assertEqual(self.states(bare)[-1], "error")
        fake2 = self.stream(sig_error(), sig_error(), {"pieces": ["닿지 않는 답"]})
        runner.start_turn(self.sid, "다음 요청")
        await self.finish()
        self.assertEqual(len(fake2.seen), 2)                                          # 접기는 턴마다 한 번 / one fold per turn
        self.assertEqual(self.states()[-1], "error")

    async def test_the_effort_retry_and_the_fold_run_in_order_with_at_most_four_calls(self):
        agentic_store.update_session(self.sid, effort="high")
        fake = self.stream(bad_request(), bad_request(), bad_request(), {"pieces": ["네 번째 답"]})
        runner.start_turn(self.sid, "다음 요청")
        await self.finish()
        self.assertEqual([s["thinking"] for s in fake.seen], ["high", None, "high", None])
        self.assertEqual([self.rounds_in(s["messages"]) for s in fake.seen], [2, 2, 0, 0])
        self.assertEqual(self.of("assistant")[-1]["text"], "네 번째 답")
        fake2 = self.stream(sig_error(), {"pieces": ["서명 답"]})
        runner.start_turn(self.sid, "또")
        await self.finish()
        self.assertEqual([s["thinking"] for s in fake2.seen], ["high", "high"])       # 서명 오류는 생각 설정 탓이 아니다 / not thinking
        self.assertEqual([self.rounds_in(s["messages"]) for s in fake2.seen], [2, 0])
        fake3 = self.stream(*[bad_request() for _ in range(6)])
        runner.start_turn(self.sid, "셋째")
        await self.finish()
        self.assertEqual(len(fake3.seen), 4)                                          # 무한 반복 없음 / never a loop
        self.assertEqual(self.states()[-1], "error")

    async def test_the_fold_also_covers_the_non_stream_path(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_STREAM", False))
        seen = []

        def calls(messages, system=None, tools=None, tier="main", models=None, **kw):
            seen.append([dict(m) for m in messages])
            if len(seen) == 1:
                raise sig_error()
            return {"calls": [], "text": "비스트림 접은 답"}
        self.stack.enter_context(patch("app.llm.generate_calls", side_effect=calls))
        runner.start_turn(self.sid, "다음 요청")
        await self.finish()
        self.assertEqual([self.rounds_in(s) for s in seen], [2, 0])
        self.assertEqual(self.of("assistant")[-1]["text"], "비스트림 접은 답")


class OutsidePreviewTests(P4Case):
    async def test_an_outside_approval_carries_line_counts_but_no_content(self):
        """보강 4(F): 허용 폴더 밖 쓰기 · 편집 승인은 줄 수만, 본문 없음 / follow-up 4: counts only for outside approvals"""
        other = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))
        target = os.path.join(other, "notes.txt")
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write("밖에 있는 비밀 줄\n")
        self.stream({"calls": [("edit_file", {"path": target, "old_string": "비밀 줄", "new_string": "바뀐 줄"})]}, {"pieces": ["끝"]},
                    {"calls": [("write_file", {"path": os.path.join(other, "new.txt"), "content": "가\n나\n"})]}, {"pieces": ["끝"]})
        got = []
        for text in ("밖 고쳐", "밖 만들어"):
            runner.start_turn(self.sid, text)
            await self.until(lambda: bool(self.pending()))
            got.append(self.pending()[0])
            runner.decide(self.sid, got[-1]["approval_id"], "deny")
            await self.finish()
        edit, write = got
        self.assertEqual((edit["reason"], write["reason"]), ("outside", "outside"))
        self.assertEqual(edit["preview"], {"diff": "", "added": 1, "removed": 1, "new_file": False, "truncated": False})
        self.assertEqual(write["preview"], {"diff": "", "added": 2, "removed": 0, "new_file": True, "truncated": False})
        self.assertNotIn("밖에 있는", json.dumps(self.events(), ensure_ascii=False))   # 저장된 이벤트 어디에도 / nowhere stored
        with open(target, encoding="utf-8") as f:
            self.assertEqual(f.read(), "밖에 있는 비밀 줄\n")
        self.assertFalse(os.path.exists(os.path.join(other, "new.txt")))


class EmptySnapshotTests(P4Case):
    async def test_a_screen_attaching_before_the_first_piece_gets_an_empty_snapshot(self):
        """보강 5(A3): 흘리는 라운드가 도는데 글이 아직 없으면 빈 snapshot / follow-up 5: an empty snapshot before any text"""
        step, entered = self.hold("늦게 온 답")
        self.stream(step)
        runner.start_turn(self.sid, "기다려")
        await self.until(entered.is_set)
        live = runner.live_delta(self.sid)
        self.assertEqual(live["text"], "")
        seen = bytearray()
        reader = asyncio.ensure_future(read_until(self.app, f"/api/agentic/sessions/{self.sid}/stream?acting_user_id=&after=0",
                                                  lambda b: b'"state": "idle"' in b, seen=seen))
        await self.until(lambda: b"snapshot" in seen)
        for g in self.gates:
            g.set()
        evs = sse_events(await reader)
        snaps = [d for n, d, _i in evs if n == "delta" and d.get("snapshot")]
        self.assertEqual(snaps, [{"rid": live["rid"], "text": "", "snapshot": True}])
        pieces = [d for n, d, _i in evs if n == "delta" and not d.get("snapshot")]
        self.assertEqual("".join(d.get("text", "") for d in pieces), "늦게 온 답")
        final = [d for n, d, _i in evs if n == "message" and d["kind"] == "assistant"][-1]["payload"]
        self.assertEqual(final, {"text": "늦게 온 답", "rid": live["rid"]})
        self.assertIsNone(runner.live_delta(self.sid))                                # 턴이 끝나면 없음 / none after the turn

    async def test_no_snapshot_while_tools_run_between_rounds(self):
        step, entered = self.hold("도구 뒤 답")
        release, inside = threading.Event(), threading.Event()
        self.gates.append(release)

        def slow_tool(*_a, **_k):
            inside.set()
            release.wait(10)
            return True, "ok", "ok", {}
        self.stack.enter_context(patch("app.agentic_tools.run_tool", side_effect=slow_tool))
        self.stream({"calls": [("read_file", {"path": "README.md"})]}, step)
        runner.start_turn(self.sid, "읽고 답해")
        await self.until(inside.is_set)
        self.assertIsNone(runner.live_delta(self.sid))                                # 도구가 도는 동안 / while the tool runs
        release.set()
        await self.until(entered.is_set)
        self.assertEqual(runner.live_delta(self.sid)["text"], "")                     # 다음 라운드가 열렸다 / the next round
        for g in self.gates:
            g.set()
        await self.finish()


class ListRulesTests(P4Case):
    async def test_listing_sessions_builds_no_rule_views_but_one_session_still_does(self):
        """보강 6: 목록은 규칙 라벨을 만들지 않는다(DB 조회 없음) / follow-up 6: lists build no rule labels"""
        stored = [{"tool": "bash", "prefix": "python"}, {"tool": "edit_file"}]
        agentic_store.update_session(self.sid, rules=stored)
        with patch.object(agentic_store, "_rules_view", side_effect=AssertionError("rule view built for a list")):
            rows = agentic_store.list_sessions("")
            r = await self.req("GET", "/api/agentic/sessions?acting_user_id=")
        self.assertEqual([x["rules"] for x in rows if x["id"] == self.sid], [stored])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("rules", r.json()["sessions"][0])                            # 목록 모양(light)에는 원래 없다 / never listed
        one = agentic_store.get_session(self.sid)["rules"]
        self.assertEqual([(x["tool"], x["label"]) for x in one], [("bash", "python …"), ("edit_file", "edit_file")])


if __name__ == "__main__":
    unittest.main()
