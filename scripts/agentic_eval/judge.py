"""채점 모델(규칙으로 가를 수 없는 조건만): 같은 서버에 Agentic 세션을 따로 하나 만들어 묻는다(app/llm.py 를 들여오지 않는다).

- 세션 = '내 컴퓨터 폴더'(browser) 세션 + 빈 임시 폴더(브라우저 실행기 흉내가 답한다). 허용 폴더가 필요 없고 명령도 못 돌린다.
- 물을 때마다 새 세션(앞 판정이 다음 판정에 섞이지 않게) → 답의 JSON {verdict, quote, reason} → quote 가 자료에 글자 그대로
  있는지 확인한다(없으면 unknown: 지어낸 근거를 믿지 않는다) → 세션을 지운다.
- 결과는 pass | fail | unknown. 채점 모델 호출이 실패하거나 JSON 이 아니면 unknown. unknown 은 통과로 치지 않는다.

The judge (only for conditions the rules cannot decide): a separate Agentic session on the same server (app/llm.py is never
imported). Each question gets a fresh browser-folder session over an empty temp folder; the JSON answer's quote must appear
verbatim in the material (otherwise unknown); the session is deleted afterwards. Failures and non-JSON answers are unknown,
and unknown never counts as a pass.
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path

from client import Api, ApiError, BrowserFolder, BrowserHub, Policy, SessionDriver

PROMPT = """너는 채점자다. 도구를 쓰지 말고 아래 [자료]만 보고 [질문]에 답한다.

[질문]
{question}

[판정 기준]
{criteria}

[자료]
<<<
{material}
>>>

답은 JSON 객체 한 줄만 쓴다(설명 글 · 코드 블록 없이):
{{"verdict": "pass" 또는 "fail" 또는 "unknown", "quote": "<[자료]에서 판정의 근거가 된 부분을 글자 그대로 20~200자>", "reason": "<한 줄>"}}
자료만으로 판단할 수 없으면 verdict 는 unknown 이다."""


class _DenyAll(Policy):
    def approve(self, ap: dict) -> str:
        return "deny"

    def answer(self, q: dict) -> dict:
        return {"text": "도구 없이 자료만 보고 판정해 줘."}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def parse_verdict(text: str) -> dict | None:
    """답 글 → {verdict, quote, reason} 또는 None(JSON 이 아님) / the answer text → the verdict dict or None"""
    s = str(text or "").strip()
    s = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", s)
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get("verdict") not in ("pass", "fail", "unknown"):
        return None
    return {"verdict": obj["verdict"], "quote": str(obj.get("quote") or ""), "reason": str(obj.get("reason") or "")}


def judged(answer: str, end_state: str, material: str) -> dict:
    """채점 턴의 답 → {verdict, quote, reason}. 턴이 끝나지 않았거나 JSON 이 아니거나, pass · fail 의 근거 인용이 자료에 글자 그대로
    없으면 unknown(지어낸 근거를 믿지 않는다) / the judge turn's answer → the verdict; unknown when the turn did not finish, the
    answer is not JSON, or a pass/fail quote is not verbatim in the material (invented evidence is not trusted)"""
    got = parse_verdict(answer)
    if end_state != "idle":
        return {"verdict": "unknown", "quote": "", "reason": f"채점 턴이 끝나지 않음({end_state})"}
    if got is None:
        return {"verdict": "unknown", "quote": "", "reason": "채점 답이 JSON 이 아님: " + _norm(answer)[:160]}
    if got["verdict"] != "unknown" and (not got["quote"] or _norm(got["quote"]) not in _norm(material)):
        return {"verdict": "unknown", "quote": got["quote"],
                "reason": "채점 근거(quote)가 자료에 글자 그대로 없어 믿지 않음: " + got["quote"][:120]}
    return got


class Judge:
    """채점 모델 / the judge"""

    def __init__(self, api: Api, hub: BrowserHub, root: Path, enabled: bool = True, timeout: float = 300.0, log=None):
        self.api, self.hub, self.root = api, hub, Path(root)
        self.enabled = enabled
        self.timeout = timeout
        self.log = log or (lambda *_a: None)
        self.calls: list[dict] = []

    def ask(self, question: str, criteria: str, material: str) -> dict:
        """→ {verdict: pass|fail|unknown, quote, reason, model, method: 'judge'} / ask one question"""
        if not self.enabled:
            return {"verdict": "unknown", "quote": "", "reason": "채점 모델을 끈 실행(--judge off): 사람 확인 필요", "model": "",
                    "method": "human"}
        material = str(material or "")[:14000]
        folder = self.root / ("judge_" + uuid.uuid4().hex[:8])
        folder.mkdir(parents=True, exist_ok=True)
        sid = None
        out = {"verdict": "unknown", "quote": "", "reason": "", "model": "", "method": "judge"}
        try:
            s = self.api.create_session(folder.name, kind="browser", title="평가 채점 / eval judge")
            sid = s["id"]
            self.hub.attach(sid, BrowserFolder(folder))
            drv = SessionDriver(self.api, self.hub, sid, _DenyAll(), stall_sec=240, infra_retries=3, log=self.log)
            drv.open()
            try:
                tr = drv.run_turn(0, PROMPT.format(question=question, criteria=criteria, material=material),
                                  timeout=self.timeout)
            finally:
                drv.close()
            answer = ""
            for ev in tr.events:
                p = ev.get("payload") or {}
                if ev.get("kind") == "assistant" and not p.get("task_id"):
                    answer = str(p.get("text") or "")
                    out["model"] = str(p.get("model") or out["model"])
            out.update(judged(answer, tr.end_state, material))
        except ApiError as e:
            out["reason"] = f"채점 세션 오류: {e}"
        finally:
            if sid:
                self.hub.detach(sid)
                try:
                    self.api.delete_session(sid)
                except ApiError:
                    pass
            shutil.rmtree(folder, ignore_errors=True)
        self.calls.append({"question": question[:200], **out})
        return out
