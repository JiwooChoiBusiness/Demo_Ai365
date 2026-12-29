# -*- coding: utf-8 -*-
"""Agentic 6차 2단계 A(엔진: 기억 · 눈 · 모델) 시험의 공용 도우미: 답한 모델을 CallTrace 에 채우는 가짜 llm.stream · generate_calls 와
시험 바탕(임시 DB · 폴더 · 세션 · API 앱). 실제 LLM · 실 DB · 네트워크 없음.
Shared helpers of the phase-6 stage-2A tests (engine: memory, eyes, models): a fake llm.stream and generate_calls that fill the
CallTrace with the answering model, plus the test base (temp DB, folder, session, API app). No real LLM, DB or network."""
import asyncio
import io
import os
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import agentic_api, agentic_docs, agentic_exec, agentic_runner as runner, agentic_store, llm
from app import settings as app_settings

MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
H, F, L = MODELS


def png(w: int = 64, h: int = 48, color=(220, 20, 20)) -> bytes:
    """작은 PNG 바이트(PIL) / a small PNG"""
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def pdf(pages: int = 3) -> bytes:
    """쪽마다 'PAGE n' 이 쓰인 PDF(PyMuPDF) / a PDF with 'PAGE n' on each page"""
    import fitz
    doc = fitz.open()
    for n in range(1, pages + 1):
        doc.new_page().insert_text((72, 72), f"PAGE {n}")
    data = doc.tobytes()
    doc.close()
    return data


def write(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, (bytes, bytearray)) else "w"
    with open(path, mode, **({} if mode == "wb" else {"encoding": "utf-8", "newline": "\n"})) as f:
        f.write(data)


class Script:
    """가짜 llm.stream · llm.generate_calls(대본 한 칸 = 예외 · 블록 함수 · {"model", "calls", "text", "skip": [(모델, 이유)]}).
    trace 를 받으면 답한 모델(기본 = floor 를 적용한 체인의 첫 모델)과 넘어간 기록을 채운다. 받은 인자를 seen 에 남긴다.
    A fake llm.stream and llm.generate_calls: a step is an exception, a callable or {model, calls, text, skip}; with a trace the
    answering model (default: the first model of the floored chain) and the skips are filled; the arguments land in seen."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.seen: list[dict] = []
        self.lock = threading.Lock()

    def _step(self, kind, messages, system, models, tools, trace, floor, ignore, thinking, first):
        with self.lock:
            self.seen.append({"kind": kind, "messages": [dict(m) for m in messages], "system": system, "models": models,
                              "floor": floor, "ignore": ignore, "thinking": thinking, "first_limit_sec": first,
                              "tools": [t["name"] for t in tools or []]})
            step = self.steps.pop(0) if self.steps else {"text": "끝났습니다."}
        if callable(step):
            step = step()
        if isinstance(step, BaseException):
            raise step
        if trace is not None:
            chain = llm._floor_chain(list(models or []), floor)   # noqa: SLF001
            trace._set_chain(chain)   # noqa: SLF001
            for m, reason in step.get("skip", []):
                trace._skip(m, reason)   # noqa: SLF001
            model = step.get("model") or (chain[0] if chain else "")
            trace._answered(model, chain.index(model) if model in chain else 0)   # noqa: SLF001
        return step

    @staticmethod
    def _calls(step) -> list[dict]:
        out = []
        for c in step.get("calls", []):
            out.append(dict(c) if isinstance(c, dict) else {"name": c[0], "args": c[1]})
        return out

    def stream(self, messages, system=None, tier="main", models=None, thinking=None, tools=None, calls=None, first_limit_sec=None,
               trace=None, floor=None, ignore_cooldown=False):
        step = self._step("stream", messages, system, models, tools, trace, floor, ignore_cooldown, thinking, first_limit_sec)
        if calls is not None:
            calls.extend(self._calls(step))
        text = str(step.get("text") or "")
        return iter([text[i:i + 7] for i in range(0, len(text), 7)])

    def generate_calls(self, messages, system=None, tools=None, tier="main", models=None, thinking=None, trace=None, floor=None,
                       ignore_cooldown=False):
        step = self._step("calls", messages, system, models, tools, trace, floor, ignore_cooldown, thinking, None)
        return {"calls": self._calls(step), "text": str(step.get("text") or "")}

    def top(self) -> list[dict]:
        """맨 위 루프의 호출(흘려 받기)만 / only the top-level (streamed) calls"""
        return [s for s in self.seen if s["kind"] == "stream"]


def eff_of(acting_user_id):
    """권한 함수 대역: '' = 슈퍼 / stand-in for resources_api._eff ('' = super)"""
    aid = (acting_user_id or "").strip()
    if not aid or not aid.isdigit():
        return None
    return {"no": int(aid), "menus": {"m_home": True, "m_agentic": True} if aid == "7" else {"m_home": True},
            "nodes": {}, "mgmt": {}, "read": {}}


class Case6(unittest.IsolatedAsyncioTestCase):
    """임시 DB · 허용 폴더 · 세션 하나 · Agentic API 앱. 문서 처리는 같은 프로세스(ISOLATE=False), 혼잡 기다림은 끔(필요한 시험이 켠다)
    A temp DB, an allowed folder, one session and the Agentic API app; documents run in-process (ISOLATE=False), the busy wait is
    off unless a test turns it on"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        agentic_store.init_agentic()
        self.root = os.path.realpath(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.folder = os.path.join(self.root, "proj")
        os.makedirs(self.folder)
        write(os.path.join(self.folder, "README.md"), "# 데모\nThis is teh demo.\n")
        agentic_store.put_settings({"allowed_folders": [self.root], "deny_commands": [r"\bdanger_word\b"]})
        self.sid = agentic_store.create_session("", self.folder)["id"]
        self.stack.enter_context(patch.object(app_settings, "SANDBOX_ENGINE", "none", create=True))
        self.stack.enter_context(patch.object(app_settings, "AGENTIC_BUSY_WAIT_SEC", 0.0))
        self.stack.enter_context(patch.object(agentic_docs, "ISOLATE", False))
        runner.REGISTRY.clear()
        runner.SUBS.clear()
        runner._BUSY.clear()
        self.gates: list[threading.Event] = []
        self.stack.enter_context(patch("app.resources_api._eff", side_effect=eff_of))
        self.stack.enter_context(patch("app.llm.generate", side_effect=AssertionError("unexpected llm.generate")))
        self.stack.enter_context(patch("app.llm.generate_grounded_meta", side_effect=AssertionError("unexpected web")))
        self.stack.enter_context(patch("app.notify.send_mail", side_effect=AssertionError("unexpected mail")))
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
        for s in agentic_store.list_sessions(""):
            agentic_exec.kill_session_tasks(s["id"])

    # ── 도우미 / helpers ──
    def script(self, *steps) -> Script:
        fake = Script(*steps)
        self.stack.enter_context(patch("app.llm.stream", fake.stream))
        self.stack.enter_context(patch("app.llm.generate_calls", fake.generate_calls))
        return fake

    def events(self, sid: str | None = None, after: int = 0) -> list[dict]:
        return agentic_store.list_events(sid or self.sid, after, 10000)

    def kinds(self, sid: str | None = None) -> list[str]:
        return [e["kind"] for e in self.events(sid)]

    def of(self, kind: str, sid: str | None = None) -> list[dict]:
        return [e["payload"] for e in self.events(sid) if e["kind"] == kind]

    async def until(self, pred, timeout: float = 15.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if pred():
                return
            await asyncio.sleep(0.02)
        self.fail(f"시간 안에 조건이 맞지 않았습니다 / condition not met in time: {self.kinds()}")

    async def finish(self, sid: str | None = None, timeout: float = 30.0):
        self.assertTrue(await runner.join(sid or self.sid, timeout), "턴이 끝나지 않았습니다 / the turn did not end")

    async def turn(self, text: str, **kw):
        runner.start_turn(self.sid, text, **kw)
        await self.finish()

    async def req(self, method, path, json_body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as client:
            return await client.request(method, path, json=json_body)
