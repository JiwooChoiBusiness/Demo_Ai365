# -*- coding: utf-8 -*-
"""Agentic 6차 E · O' · P(2026-12-27, 2단계 A): 답한 모델과 모델 바닥. 맨 위 루프의 assistant 이벤트에 model, 턴 끝 summary 에 models
[{id, label, rounds}] · fallback · round_log(rid · model · first_ms · ms · skipped · waits), 다음 모델로 넘어갈 때 status note(턴에 한 번, 체인
마지막 모델 · 404 · 서브에이전트는 아니다). 바닥(AGENTIC_MAIN_FLOOR): 맨 위 루프는 체인을 바닥까지만(llm 에서 약한 모델을 부르지 않는다),
서브에이전트는 종전 체인. 바닥 위 모델이 모두 혼잡하면 간격을 늘려 기다렸다 다시(바닥 모델은 쿨다운 무시, 위 모델은 쿨다운대로), 합쳐
AGENTIC_BUSY_WAIT_SEC 를 넘으면 retryable 오류 '모델이 계속 혼잡합니다…', 중단하면 바로 끝난다. 느린 모델의 쿨다운은 턴을 넘어 이어지고 두 배씩
늘며 주기적으로 다시 시험한다(숫자). 가짜 모델 · 가짜 Gemini 클라이언트.
Agentic phase 6 E, O' and P (2026-12-27, stage 2A): the answering model and the model floor. model on top-level assistant events,
models / fallback / round_log in the turn summary, the fallback status note (once a turn; not for the chain's last model, 404s or
subagents). The floor: the top-level loop uses the chain down to the floor only (llm never calls a weaker model), subagents keep
their chain. When every model above the floor is busy the round waits with growing gaps and tries again (the floor model ignores
its cooldown, models above keep theirs) until AGENTIC_BUSY_WAIT_SEC, then a retryable 'still busy' error; a stop ends the wait at
once. A slow model's cooldown outlives the turn and doubles, retesting it periodically (numbers). Fake models and Gemini clients."""
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from google.genai import errors

from agentic6_helpers import Case6, H, F, L, MODELS, write
from app import agentic_runner as runner, agentic_store, llm
from app import settings as app_settings


def api_error(code: int, status: str) -> errors.APIError:
    cls = errors.ServerError if code >= 500 else errors.ClientError
    return cls(code, {"error": {"code": code, "message": "x", "status": status}}, None)


class EventModelTests(Case6):
    def setUp(self):
        super().setUp()
        agentic_store.update_session(self.sid, model=H)

    async def test_assistant_events_and_the_summary_record_the_models_and_round_timings(self):
        self.script({"model": F, "skip": [(H, "first_limit")], "calls": [{"name": "read_file", "args": {"path": "README.md"}}],
                     "text": "읽겠습니다"},
                    {"model": F, "skip": [(H, "cooling")], "text": "다 읽었습니다."})
        await self.turn("읽어")
        self.assertEqual([a.get("model") for a in self.of("assistant")], [F, F])
        summary = self.of("summary")[-1]
        self.assertEqual((summary["models"], summary["fallback"]), ([{"id": F, "label": "Gemini 3.5 Flash", "rounds": 2}], True))
        log = summary["round_log"]
        self.assertEqual([(r["model"], r["skipped"][0]["model"], r["skipped"][0]["reason"]) for r in log],
                         [(F, H, "first_limit"), (F, H, "cooling")])
        for r in log:
            self.assertRegex(r["rid"], r"^r[0-9a-f]{7}$")
            self.assertGreaterEqual(r["ms"], r["first_ms"])
            self.assertGreaterEqual(r["first_ms"], 0)
        notes = [s.get("note") for s in self.of("status")]
        self.assertEqual(notes.count(runner.FALLBACK_NOTE), 1)                           # 턴에 한 번 / once a turn
        # 다음 턴은 다시 한 번 낼 수 있다(턴마다). 2A 수정: 503 은 '늦어' 가 아니라 '쓸 수 없어' 문구
        # The next turn may note again (per turn); stage-2A fix: a 503 says 'unavailable', not 'slow'
        self.script({"model": F, "skip": [(H, "503")], "text": "또"})
        await self.turn("또")
        notes = [s.get("note") for s in self.of("status")]
        self.assertEqual((notes.count(runner.FALLBACK_NOTE), notes.count(runner.UNAVAILABLE_NOTE)), (1, 1))

    async def test_no_note_without_a_real_move_and_no_fallback_when_the_chosen_model_answers(self):
        # 바닥 체인 [H, F] 의 마지막(F)의 실패 · 404 는 '다음 모델로' 가 아니다 / the floored chain's last model and 404s are no move
        self.script({"model": H, "skip": [(H, "404"), (F, "503")], "text": "답"})
        await self.turn("안녕")
        self.assertNotIn(runner.FALLBACK_NOTE, [s.get("note") for s in self.of("status")])
        summary = self.of("summary")[-1]
        self.assertEqual((summary["models"], summary["fallback"]), ([{"id": H, "label": "Gemini 4 Hydrogen", "rounds": 1}], False))

    async def test_subagents_take_no_floor_and_write_no_fallback_note(self):
        fake = self.script({"model": H, "calls": [{"name": "task", "args": {"description": "조사", "prompt": "README 를 봐",
                                                                           "preset": "explorer"}}]},
                           {"model": L, "skip": [(F, "503")], "text": "자식 끝"},
                           {"model": H, "text": "부모 끝"})
        await self.turn("맡겨")
        child = [s for s in fake.seen if s["kind"] == "calls"]
        self.assertEqual((child[0]["models"], child[0]["floor"]), (["gemini-3.5-flash-lite"], None))
        self.assertEqual([s["floor"] for s in fake.top()], [app_settings.AGENTIC_MAIN_FLOOR] * 2)
        self.assertNotIn(runner.FALLBACK_NOTE, [s.get("note") for s in self.of("status")])
        self.assertEqual(self.of("summary")[-1]["models"], [{"id": H, "label": "Gemini 4 Hydrogen", "rounds": 2}])


class FloorTests(Case6):
    def test_floor_settings_and_the_chain(self):
        self.assertEqual(app_settings.AGENTIC_MAIN_FLOOR, "gemini-3.5-flash")            # 계약의 기본값 / the contract default
        self.assertEqual(runner.floor_chain(MODELS), [H, F])
        self.assertEqual(runner.floor_chain([L]), [L])                                   # 더 약한 모델을 고른 세션 / a weaker choice stays
        self.assertEqual(runner.floor_chain(MODELS, floored=False), MODELS)
        with patch.object(app_settings, "AGENTIC_MAIN_FLOOR", "gemini-3.5-flash-lite"):
            self.assertEqual(runner.floor_chain(MODELS), MODELS)                         # lite 까지 = 종전 / down to lite = as before
        for bad in ("", "gemini-9-unknown"):
            with patch.object(app_settings, "AGENTIC_MAIN_FLOOR", bad):
                self.assertIsNone(runner.main_floor())
                self.assertEqual(runner.floor_chain(MODELS), MODELS)
        lp = runner._Loop(task_id="tk", convo=[], history=[])   # noqa: SLF001
        self.assertFalse(runner._floored(lp))   # noqa: SLF001
        lp.floor = True                                                                  # 3단계 agent_test 의 안쪽 루프 / stage 3
        self.assertTrue(runner._floored(lp))   # noqa: SLF001

    async def test_the_top_level_passes_the_floor_and_a_session_on_lite_stays_on_lite(self):
        agentic_store.update_session(self.sid, model=L)
        fake = self.script({"model": L, "text": "lite 답"})
        await self.turn("안녕")
        # 2A 수정: 바닥보다 약한 세션 모델은 그 모델이 바닥(round_floor) / stage-2A fix: a weaker session model is its own floor
        self.assertEqual((fake.top()[0]["models"], fake.top()[0]["floor"]), ([L], L))
        self.assertEqual(self.of("summary")[-1]["fallback"], False)


# ── llm 수준: 가짜 Gemini 클라이언트(키 2개) / llm level: a fake Gemini client with two keys ──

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
        return SimpleNamespace(text="ok", candidates=None, function_calls=None)

    def generate_content_stream(self, model, contents, config):
        step = self._take(model)

        def it():
            if isinstance(step, BaseException):
                raise step
            yield SimpleNamespace(text="ok", candidates=None)
        return it()


def fake_client(box, keys: int = 2, chain=tuple(MODELS)) -> llm.GeminiClient:
    c = llm.GeminiClient.__new__(llm.GeminiClient)
    c._pool = [(i + 1, f"FAKE-{i + 1}") for i in range(keys)]
    c._clients = [SimpleNamespace(models=_Models(box, i + 1)) for i in range(keys)]
    c._chains = [list(chain) for _ in range(keys)]
    c._lock = threading.Lock()
    c._cursor = 0
    c._cooldown = {}
    c._unsupported = set()
    return c


class LlmFloorTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("GEMINI_FIRST_RESPONSE_SEC", 0.0), ("GEMINI_503_COOLDOWN_SEC", 60.0),
                            ("GEMINI_503_COOLDOWN_MAX_SEC", 600.0), ("BACKOFF_BASE_SEC", 0.0)):
            p = patch.object(llm.settings, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.box = {"scripts": {}, "calls": []}
        self.client = fake_client(self.box)

    def test_with_the_floor_the_weaker_model_is_never_called(self):
        busy = api_error(503, "UNAVAILABLE")
        self.box["scripts"] = {H: [busy, busy, busy, busy], F: [busy, busy, busy, busy]}
        t = llm.CallTrace()
        with self.assertRaises(llm.ModelBusyError) as cm:
            self.client.stream("hi", models=MODELS, floor=F, tools=[{"name": "x", "parameters": {"type": "OBJECT"}}], calls=[],
                               trace=t)
        self.assertTrue(llm.busy_error(cm.exception))
        self.assertNotIn(L, {m for m, _k in self.box["calls"]})                          # lite 는 부르지 않았다 / lite never called
        self.assertEqual(t.chain, [H, F])
        # 기다린 뒤 다시: 바닥 모델(F)만 쿨다운을 무시하고, H 는 쿨다운대로 건너뛴다 / the retry ignores F's cooldown only
        self.box["calls"].clear()
        self.box["scripts"] = {F: ["ok"]}
        it = self.client.stream("hi", models=MODELS, floor=F, ignore_cooldown=frozenset({F}))
        self.assertEqual(list(it), ["ok"])
        self.assertEqual([m for m, _k in self.box["calls"]], [F])

    def test_busy_errors_are_told_apart_from_other_failures(self):
        self.assertTrue(llm.busy_error(llm.ModelBusyError()))
        self.assertTrue(llm.busy_error(llm.QuotaCoolingError("모든 모델·키가 쿨다운 중입니다(쿼터 소진)")))
        self.assertTrue(llm.busy_error(api_error(429, "RESOURCE_EXHAUSTED")))
        self.assertTrue(llm.busy_error(api_error(504, "DEADLINE_EXCEEDED")))
        self.assertFalse(llm.busy_error(llm.ModelUnreachableError()))
        self.assertFalse(llm.busy_error(api_error(400, "INVALID_ARGUMENT")))
        self.assertFalse(llm.busy_error(RuntimeError("503")))
        self.assertTrue(isinstance(llm.QuotaCoolingError("x"), RuntimeError))           # 종전 except RuntimeError 그대로 / still a RuntimeError

    def test_a_slow_models_cooldown_outlives_the_turn_and_doubles_until_retested(self):
        # 첫 응답 제한에 걸린 모델은 모든 키에서 쉬고(턴 사이에도 프로세스 안에 남는다), 걸릴 때마다 60 → 120 → 240 → 480 → 600초로 늘며
        # 쿨다운이 풀리면 다시 시험한다. 성공하면 연속 횟수가 0 으로 / a first-limit miss rests the model on every key, across turns, with
        # 60 → 120 → 240 → 480 → 600 s, and it is tried again after each cooldown; a success resets the streak
        now = [1000.0]
        with patch.object(llm.time, "monotonic", lambda: now[0]):
            spans = []
            for _ in range(6):
                self.client._set_model_cooldown("gen", H, 0, llm.FirstResponseTimeout(20.0, H), waited=20.0)   # noqa: SLF001
                until = self.client._cooldown[("gen", H, 1)][0]   # noqa: SLF001
                spans.append(round(until - now[0]))
                self.assertEqual({self.client._cooling_reason("gen", H, p) for p in (0, 1)}, {"504"})   # noqa: SLF001
                now[0] = until + 1                                                       # 쿨다운이 풀린 뒤 다시 시험 / retest after it
                self.assertEqual(self.client._cooling_reason("gen", H, 0), "")   # noqa: SLF001
            self.assertEqual(spans, [60, 120, 240, 480, 600, 600])
            self.client._strike("gen", H, -1, clear=True)   # noqa: SLF001 (성공 / a success)
            self.client._set_model_cooldown("gen", H, 0, llm.FirstResponseTimeout(20.0, H), waited=20.0)   # noqa: SLF001
            self.assertEqual(round(self.client._cooldown[("gen", H, 0)][0] - now[0]), 60)   # noqa: SLF001


class BusyWaitTests(Case6):
    def setUp(self):
        super().setUp()
        agentic_store.update_session(self.sid, model=H)
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 180.0))
        self.stack.enter_context(patch.object(runner, "BUSY_STEPS", (0.01, 0.02)))

    async def test_busy_models_are_waited_out_and_the_floor_model_retried(self):
        fake = self.script(llm.ModelBusyError("전 키 실패"), api_error(429, "RESOURCE_EXHAUSTED"), {"model": F, "text": "기다린 뒤 답"})
        await self.turn("안녕")
        self.assertEqual(self.of("assistant")[-1]["text"], "기다린 뒤 답")
        notes = [s.get("note") for s in self.of("status") if "혼잡" in (s.get("note") or "")]
        self.assertEqual(notes, ["모델이 혼잡해 기다리는 중입니다 (다시 시도 1번째)", "모델이 혼잡해 기다리는 중입니다 (다시 시도 2번째)"])
        self.assertEqual([s["ignore"] for s in fake.top()], [False, frozenset({F}), frozenset({F})])
        self.assertEqual(self.of("summary")[-1]["round_log"][0]["waits"], 2)
        self.assertNotIn("error", self.kinds())

    async def test_still_busy_after_the_wait_ends_retryable_and_keeps_the_finished_tool_results(self):
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 0.05))
        self.stack.enter_context(patch.object(runner, "BUSY_STEPS", (0.02,)))
        busy = llm.ModelBusyError("전 키 실패")
        self.script({"model": H, "calls": [{"name": "read_file", "args": {"path": "README.md"}}]}, *([busy] * 20))
        await self.turn("고쳐")
        err = self.of("error")[-1]
        self.assertEqual((err["message"], err["retryable"]), (runner.BUSY_GIVE_UP, True))
        self.assertEqual(err["models"], [{"id": H, "label": "Gemini 4 Hydrogen", "rounds": 1}])   # 오류에도 모델 기록 / on errors too
        self.assertEqual(len(err["round_log"]), 1)
        self.assertEqual(self.of("tool_result")[0]["ok"], True)                          # 이미 한 일은 남는다 / finished work stays
        fake = self.script({"model": H, "text": "이어서 끝"})
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        self.assertEqual(fake.top()[0]["messages"][-1]["content"], runner.RETRY_NOTE)

    async def test_transport_errors_do_not_wait_and_a_stop_cuts_the_wait(self):
        self.script(llm.ModelUnreachableError("연결 실패"))
        await self.turn("안녕")
        self.assertNotIn("혼잡", " ".join(s.get("note") or "" for s in self.of("status")))
        self.assertIn("네트워크", self.of("error")[-1]["message"])
        self.stack.enter_context(patch.object(runner, "BUSY_STEPS", (30.0,)))
        self.script(*([llm.ModelBusyError("x")] * 3))
        runner.start_turn(self.sid, "또")
        await self.until(lambda: any("혼잡" in (s.get("note") or "") for s in self.of("status")))
        t0 = time.monotonic()
        await runner.stop(self.sid)
        self.assertLess(time.monotonic() - t0, 3.0)
        last = self.of("status")[-1]
        self.assertEqual((last["state"], last.get("retryable")), ("stopped", True))


if __name__ == "__main__":
    unittest.main()
