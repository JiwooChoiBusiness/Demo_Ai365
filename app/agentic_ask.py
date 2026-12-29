"""Agentic 되묻기 · 할 일 목록 도구(6차 D · M, 2026-12-27): ask_user · todo_write 의 함수 선언, 인자 검사, 이벤트 · 결과 모양.
실행(질문 대기 · 이벤트 쓰기)은 agentic_runner 가 맡고, 이 모듈은 순수 함수만 둔다.

- ask_user {question(300자), options: [{label(40자), description?(120자)}] 2~4개, allow_text?(기본 true)}: 맨 위 루프만(서브에이전트 ·
  시험 실행에는 선언하지 않는다), 플랜 모드에서도. 이벤트 question = {question_id, call_id, question, options, allow_text, answer: null,
  answered_at: "", closed: ""}, 답하거나 닫히면 같은 question_id 로 다시 낸다(answer = {choice, text, label}, closed = stopped | timeout).
- 답 검사(answer_of): choice(0부터 번호) 또는 text(300자까지, allow_text 일 때만). 둘 다 없거나 틀리면 ValueError(API 400).
- todo_write {items: [{text(80자), status: pending | in_progress | done}] 20개까지}: 늘 전체 목록. 이벤트 todo = {items}. 80자를 넘는 글은
  자르고 결과에 알린다(조용히 버리지 않는다). 상태가 틀리거나 20개를 넘으면 ValueError(도구 실패 결과).
"""
# Agentic ask and to-do tools (phase 6 D and M, 2026-12-27): the declarations, argument checks and event and result shapes of
# ask_user and todo_write. The runner does the waiting and writes the events; this module is pure.
# - ask_user {question (300 chars), options [{label (40), description? (120)}] two to four, allow_text? (default true)}: top-level
#   loop only (never declared to subagents or test runs), plan mode included. The question event is {question_id, call_id,
#   question, options, allow_text, answer: null, answered_at: "", closed: ""}; an answer or a close re-emits it under the same
#   question_id (answer = {choice, text, label}, closed = stopped | timeout).
# - Answer check (answer_of): choice (a 0-based index) or text (300 chars, only with allow_text). Neither, or a wrong one, is a
#   ValueError (the API's 400).
# - todo_write {items [{text (80 chars), status pending | in_progress | done}] up to 20}: always the whole list; the todo event is
#   {items}. Longer texts are cut and the result says so (nothing dropped silently). A bad status or more than 20 items is a
#   ValueError (a failed tool result).

from __future__ import annotations

import re

QUESTION_MAX = 300
OPTION_MIN = 2
OPTION_MAX = 4
LABEL_MAX = 40
DESC_MAX = 120
ANSWER_MAX = 300
TODO_MAX = 20
TODO_TEXT_MAX = 80
STATUSES = ("pending", "in_progress", "done")
STATUS_WORD = {"pending": "할 일", "in_progress": "하는 중", "done": "끝남"}
# 상태의 흔한 다른 이름(모델이 자주 쓴다) → 계약의 이름 / common synonyms models use → the contract's names
STATUS_ALIAS = {"todo": "pending", "to_do": "pending", "not_started": "pending", "open": "pending", "waiting": "pending",
                "inprogress": "in_progress", "in-progress": "in_progress", "doing": "in_progress", "active": "in_progress",
                "started": "in_progress", "working": "in_progress", "completed": "done", "complete": "done", "finished": "done",
                "closed": "done"}

# 글에 붙인 상태 표시(8015 실측: 3.5 Flash-Lite 가 status 는 pending 인 채 글 끝에 '(완료)'를 붙였다) → 상태로 읽고 알린다.
# 수정 라운드 D8: 글 끝의 괄호 꼴 '(완료)' · '(done)' 만 본다('[x] 표시가 든 칸 세기' · '✓ 표시 넣기' 는 할 일의 내용이다)
# A status written into the text (seen on 8015) → read as the status. Fix round D8: only a bracketed '(완료)' or '(done)' at the end
# counts ('[x] 표시가 든 칸 세기' and '✓ 표시 넣기' are what the to-do is about)
_DONE_MARK = re.compile(r"\s*[(\[]\s*(?:완료|끝|끝남|done|completed?|finished)\s*[)\]]\s*[.!]?\s*$", re.I)
_DOING_MARK = re.compile(r"\s*[(\[]\s*(?:진행\s*중|하는\s*중|in\s*progress|doing)\s*[)\]]\s*[.!]?\s*$", re.I)
# 제어 문자 · 방향 바꾸기 · 폭 없는 문자(수정 라운드 D13: 질문 · 선택지 · 답 · 할 일 글에서 지운다)
# Control, bidirectional-override and zero-width characters (fix round D13: removed from questions, options, answers and to-dos)
_HIDDEN = re.compile("[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
QUESTION_TURN_MAX = 3            # 한 턴에 물을 수 있는 질문 수(수정 라운드 D13) / questions allowed per turn (fix round D13)
TURN_QUESTIONS_SPENT = "이번 턴에는 더 물을 수 없습니다. 지금까지의 답으로 진행하거나 가정을 적으세요"
ASK_LABEL = "질문"
ASK_FAILED = "질문하지 못함"   # 인자가 틀리거나 한 라운드의 두 번째 질문 / bad arguments or a second question in one round
TODO_LABEL = "할 일 목록"
WAIT_NOTE = "답을 기다리는 중"
ANSWERED_NOTE = "답을 받아 이어서 진행합니다"
NO_ANSWER = "답을 받지 못했습니다"
TIMEOUT_DETAIL = ("보는 화면이 없어 10분 동안 답을 받지 못해 질문을 닫았습니다. 질문 없이 할 수 있는 만큼 하고, 정한 가정을 답에 적으세요. "
                  "꼭 필요한 답이면 무엇이 필요한지 답에 적고 끝내세요.")
ONE_AT_A_TIME = "질문은 한 번에 하나만 할 수 있습니다. 앞 질문의 답을 본 뒤 필요하면 다시 물으세요"
SUBAGENT_ONLY_TOP = "서브에이전트에서는 쓸 수 없는 도구입니다(사용자에게 묻기 · 할 일 목록은 맨 위 에이전트만 씁니다). 필요한 것은 결과 글에 적으세요"

ASK_USER_SPEC = {
    "name": "ask_user",
    "description": ("사용자에게 질문 하나를 하고 답을 기다린다(화면에 선택지 버튼과 직접 쓰는 칸이 뜨고, 답은 이 도구의 결과로 온다). 스스로 알아낼 "
                    "수 있는 것(폴더에 무엇이 있는지 · 파일 내용 · 명령이 되는지)은 묻지 말고 도구로 확인한다. 사용자만 아는 것이고 답에 따라 "
                    "결과가 크게 달라질 때만 쓴다(예: 양식 후보가 둘이다 · 찾으라는 파일이 없다 · 덮어쓸지 새로 만들지 · 요청이 두 가지로 "
                    "읽힌다). 한 번에 하나만 묻는다."),
    "parameters": {"type": "OBJECT", "properties": {
        "question": {"type": "STRING", "description": f"질문 한 문장({QUESTION_MAX}자까지). 무엇을 왜 묻는지 분명히"},
        "options": {"type": "ARRAY", "description": f"고를 수 있는 답 {OPTION_MIN}~{OPTION_MAX}개(서로 겹치지 않게)",
                    "items": {"type": "OBJECT", "properties": {
                        "label": {"type": "STRING", "description": f"선택지({LABEL_MAX}자까지)"},
                        "description": {"type": "STRING", "description": f"선택지 설명({DESC_MAX}자까지, 없어도 된다)"}},
                        "required": ["label"]}},
        "allow_text": {"type": "BOOLEAN", "description": "선택지 밖의 답을 직접 쓸 수 있게 한다(기본 true)"}},
        "required": ["question", "options"]}}

TODO_WRITE_SPEC = {
    "name": "todo_write",
    "description": ("할 일 목록을 쓴다(늘 전체 목록을 보낸다, 화면 입력줄 위에 보인다). 세 단계가 넘는 일을 시작할 때 만들고, 하나를 시작하면 "
                    "그 항목의 status 를 in_progress, 끝내면 status 를 done 으로 바꿔 다시 보낸다(진행 중은 하나만, 글에 '완료'라고 덧붙이지 "
                    "않는다). 끝내기 전에 모든 항목을 done 으로 만들거나, 못 하는 항목은 목록에서 빼고 그 이유를 답에 적는다."),
    "parameters": {"type": "OBJECT", "properties": {
        "items": {"type": "ARRAY", "description": f"할 일 전체({TODO_MAX}개까지, 순서대로)",
                  "items": {"type": "OBJECT", "properties": {
                      "text": {"type": "STRING", "description": f"할 일 한 줄({TODO_TEXT_MAX}자까지)"},
                      "status": {"type": "STRING", "enum": list(STATUSES), "description": "pending | in_progress | done"}},
                      "required": ["text", "status"]}}},
        "required": ["items"]}}

SPECS = {"ask_user": ASK_USER_SPEC, "todo_write": TODO_WRITE_SPEC}
NAMES = tuple(SPECS)


def _text(v) -> str:
    """한 줄로 접은 글(제어 · 방향 바꾸기 · 폭 없는 문자는 지운다) / one folded line, hidden characters removed"""
    return re.sub(r"\s+", " ", _HIDDEN.sub("", str(v if v is not None else ""))).strip()


def _flag(v, default: bool) -> bool:
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(v)


def parse_question(args: dict | None) -> dict:
    """ask_user 인자 → {question, options: [{label, description}], allow_text}. 틀리면 ValueError(사람이 읽는 까닭, 모델이 고쳐 다시 부른다)
    ask_user arguments → {question, options, allow_text}; ValueError with a readable reason otherwise (the model retries)"""
    a = args if isinstance(args, dict) else {}
    q = _text(a.get("question"))
    if not q:
        raise ValueError("question(질문)이 비어 있습니다")
    if len(q) > QUESTION_MAX:
        raise ValueError(f"question 은 {QUESTION_MAX}자까지입니다(지금 {len(q)}자). 줄여서 다시 부르세요")
    raw = a.get("options")
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raw = []
    opts: list[dict] = []
    for i, o in enumerate(raw, 1):
        if isinstance(o, str):
            o = {"label": o}
        if not isinstance(o, dict):
            raise ValueError(f"options 의 {i}번째 항목이 {{label, description}} 모양이 아닙니다")
        label = _text(o.get("label"))
        desc = _text(o.get("description"))
        if not label:
            raise ValueError(f"options 의 {i}번째 항목에 label 이 없습니다")
        if len(label) > LABEL_MAX:
            raise ValueError(f"options 의 {i}번째 label 은 {LABEL_MAX}자까지입니다(지금 {len(label)}자). 설명은 description 에 쓰세요")
        if len(desc) > DESC_MAX:
            raise ValueError(f"options 의 {i}번째 description 은 {DESC_MAX}자까지입니다(지금 {len(desc)}자)")
        if any(x["label"] == label for x in opts):
            raise ValueError(f"options 에 같은 label 이 두 번 있습니다: {label}")
        opts.append({"label": label, "description": desc})
    if not (OPTION_MIN <= len(opts) <= OPTION_MAX):
        raise ValueError(f"options 는 {OPTION_MIN}~{OPTION_MAX}개여야 합니다(지금 {len(opts)}개). 선택지 밖의 답은 allow_text 로 받습니다")
    return {"question": q, "options": opts, "allow_text": _flag(a.get("allow_text"), True)}


def question_payload(qid: str, call_id: str, q: dict) -> dict:
    """question 이벤트 payload(대기 중) / the pending question event payload"""
    return {"question_id": qid, "call_id": call_id, "question": q["question"], "options": [dict(o) for o in q["options"]],
            "allow_text": bool(q["allow_text"]), "answer": None, "answered_at": "", "closed": ""}


def answer_of(payload: dict, choice=None, text=None) -> dict:
    """화면의 답 → answer {choice, text, label}. choice 가 있으면 그 선택지(text 는 덧붙인 말), 없으면 text(allow_text 일 때만, 300자).
    둘 다 없거나 번호 · 글이 틀리면 ValueError(API 400)
    The screen's answer → {choice, text, label}: a choice picks that option (text rides along as a note), else text (only with
    allow_text, 300 chars). Neither, or a bad index or text, is a ValueError (the API's 400)"""
    opts = list((payload or {}).get("options") or [])
    note = _text(text) if text is not None else ""
    if len(note) > ANSWER_MAX:
        raise ValueError(f"답은 {ANSWER_MAX}자까지입니다(지금 {len(note)}자)")
    if choice is not None and not isinstance(choice, bool):
        # 정수나 숫자 글('1')만 받는다(수정 라운드 D13: '1.5' · [0] · 'abc' 는 400) / only an int or a digit string (fix round D13)
        if isinstance(choice, int):
            idx = choice
        elif isinstance(choice, str) and choice.strip().isdigit():
            idx = int(choice.strip())
        else:
            raise ValueError("choice 는 선택지 번호(0부터)여야 합니다")
        if not (0 <= idx < len(opts)):
            raise ValueError(f"choice 는 0~{max(0, len(opts) - 1)} 가운데 하나여야 합니다")
        return {"choice": idx, "text": note, "label": str(opts[idx].get("label") or "")}
    if isinstance(choice, bool):
        raise ValueError("choice 는 선택지 번호(0부터)여야 합니다")
    if not note:
        raise ValueError("답이 비어 있습니다(choice 또는 text 가 필요합니다)")
    if not (payload or {}).get("allow_text", True):
        raise ValueError("이 질문은 선택지로만 답할 수 있습니다")
    return {"choice": None, "text": note, "label": note}


def answer_text(payload: dict, answer: dict) -> tuple[str, str]:
    """모델에 줄 결과 (summary, detail) / the (summary, detail) handed to the model"""
    label = str((answer or {}).get("label") or "")
    summary = f"사용자의 답: {label}"
    lines = [f"질문: {payload.get('question') or ''}", f"사용자의 답: {label}"]
    if (answer or {}).get("choice") is None:
        lines.append("(선택지가 아니라 직접 쓴 답입니다)")
    elif (answer or {}).get("text"):
        lines.append(f"덧붙인 말: {answer['text']}")
    return summary, "\n".join(lines)


def parse_todo(args: dict | None) -> tuple[list[dict], list[str]]:
    """todo_write 인자 → (items [{text, status}], 알림 글들). 80자 넘는 글은 잘라 알린다, 빈 글 항목은 빼고 알린다. 상태가 틀리거나 20개를
    넘으면 ValueError. 흔한 다른 상태 이름(completed · todo …)은 계약의 이름으로 바꾼다
    todo_write arguments → (items, notes). Texts over 80 chars are cut and noted, empty items dropped and noted. A bad status or
    more than 20 items is a ValueError; common status synonyms (completed, todo …) map to the contract's names"""
    a = args if isinstance(args, dict) else {}
    raw = a.get("items")
    if isinstance(raw, dict):
        raw = [raw]
    if raw is None:
        raise ValueError("items(할 일 목록)가 필요합니다. 목록을 비우려면 빈 목록 [] 을 보내세요")
    if not isinstance(raw, list):
        raise ValueError("items 는 [{text, status}] 목록이어야 합니다")
    if len(raw) > TODO_MAX:
        raise ValueError(f"할 일은 {TODO_MAX}개까지입니다(지금 {len(raw)}개). 묶어서 줄이세요")
    items: list[dict] = []
    notes: list[str] = []
    for i, it in enumerate(raw, 1):
        if isinstance(it, str):
            it = {"text": it, "status": "pending"}
        if not isinstance(it, dict):
            raise ValueError(f"{i}번째 항목이 {{text, status}} 모양이 아닙니다")
        text = _text(it.get("text") or it.get("content") or it.get("title"))
        st = _text(it.get("status") or "pending").lower().replace(" ", "_")
        st = STATUS_ALIAS.get(st, st)
        if st not in STATUSES:
            raise ValueError(f"{i}번째 항목의 status 는 pending · in_progress · done 가운데 하나여야 합니다(지금 '{st}')")
        # 글에 적은 상태 표시는 상태로 읽는다(알림을 남긴다) / a status written into the text is read as the status (with a note)
        marked = ""
        if _DONE_MARK.search(text):
            text, marked = _DONE_MARK.sub("", text).strip(), "done"
        elif _DOING_MARK.search(text):
            text, marked = _DOING_MARK.sub("", text).strip(), "in_progress"
        if marked and marked != st:
            notes.append(f"{i}번째 항목은 글에 '{STATUS_WORD[marked]}' 표시가 있어 status 를 {marked} 로 읽었습니다(다음부터는 status 를 바꿔 "
                         f"보내세요. 글에 적는 것으로는 상태가 바뀌지 않습니다)")
            st = marked
        if not text:
            notes.append(f"{i}번째 항목은 글이 비어 빼었습니다")
            continue
        if len(text) > TODO_TEXT_MAX:
            notes.append(f"{i}번째 항목은 {TODO_TEXT_MAX}자로 줄였습니다")
            text = text[:TODO_TEXT_MAX - 1] + "…"
        items.append({"text": text, "status": st})
    if sum(1 for x in items if x["status"] == "in_progress") > 1:
        notes.append("진행 중(in_progress)이 둘 이상입니다. 지금 하는 일 하나만 in_progress 로 두세요")
    return items, notes


def todo_summary(items: list[dict]) -> str:
    """도구 결과 한 줄 '할 일 5개 · 끝 2' / the one-line tool summary"""
    done = sum(1 for x in items if x["status"] == "done")
    return f"할 일 {len(items)}개 · 끝 {done}" if items else "할 일 목록을 비웠습니다"


def todo_detail(items: list[dict], notes: list[str]) -> str:
    """모델에 줄 결과 글(목록 + 알림) / the result text for the model (the list and notes)"""
    if not items:
        head = "할 일 목록을 비웠습니다."
    else:
        mark = {"pending": "[ ]", "in_progress": "[>]", "done": "[x]"}
        head = "할 일 목록을 저장했습니다(화면에 보입니다).\n" + "\n".join(f"{mark[x['status']]} {x['text']} (status={x['status']})"
                                                                         for x in items)
        left = [x for x in items if x["status"] != "done"]
        if left:
            head += (f"\n남은 일 {len(left)}개: 하나를 끝낼 때마다 그 항목의 status 를 \"done\" 으로 바꿔 todo_write 를 다시 부르세요"
                     "(글에 '완료'라고 쓰는 것으로는 바뀌지 않습니다).")
    return head + ("\n" + "\n".join(f"(알림) {n}" for n in notes) if notes else "")
