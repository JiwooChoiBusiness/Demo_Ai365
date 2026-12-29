"""Agentic 턴을 끝내기 전의 검사(6차 C · M, 2026-12-27; 2B 수정 라운드에서 두 겹 구조로): 모델이 도구 없이 글만 내면 턴이 끝나는데, 그
직전에 이 검사들을 돌려 걸리면 그 내용을 모델에 되돌려 루프를 잇는다(Claude Code 의 Stop 훅 자리). 이 모듈은 순수 함수만 둔다(파일 ·
네트워크 · DB 없음). 폴더에 파일이 있는지 같은 확인은 러너가 미리 해서 넘긴다(probed). LLM 판정 호출은 app/agentic_judge.py.

두 겹(정밀도 우선): ① 규칙 층 rule_checks = 확실한 것만 finding(by rule) + 애매하거나 위험 신호가 있는 것은 ask 로 넘긴다. 사실로 판정할
수 있는 것(이번 턴에 쓴 파일 · 폴더에 있는 파일 · 남은 할 일 · 내용 있는 결과)은 코드가 한다. ② 판정 층 = ask 만 가벼운 모델에 한 번 묻고
(agentic_judge), quote 가 답에 글자 그대로 있는지 · 그 파일이 이번 턴에 생겼는지 · 그 자료를 읽었는지는 코드가 견준다(judge_findings,
by judge). 판정이 실패 · 시간 초과면 애매한 것은 되돌리지 않는다.
- C1 promise: 맨 끝 문장(뒤 인사 한 줄까지)만 본다. sure = 약속 + 기다림, 쌍점으로 끝난 '하겠습니다:', 맨 끝의 '하겠습니다'(남의 말 ·
  하지 않겠다 · 조건부 · 다짐 · 사용자에게 무엇을 해 달라는 앞 문장 뒤의 짧은 맺음은 제외). ask = 진행 · 의도 · 예정 · '시작합니다', 계획 꼴
  목록, 내용 머리말(번역 · 초안 · 요약) 뒤의 약속. 약속 뒤에 내용(목록 · 표 · 코드 · 서술)이 오면 clean. 실행을 뺀 계획 요청은 하지 않는다.
- C2 claimed_files: 이름 뒤 절의 대조 · 부정('대신 · 말고 · 아니라 · 는 없습니다 · 는 만들지 못했 · 은 지우고'), 남의 말('저장했다고')을
  거르고, 같은 절의 술어 · 이름 뒤의 있음 · 준비됨 · 이름 앞의 꼬리표('결과물:' · '파일명은')를 주장으로 본다. 이번 턴의 쓰기 · 세션 산출물 ·
  읽은 파일 · 폴더 어디에도 없으면 sure. 도구 0회의 '고쳤다 · 다시 저장했다'도 sure(check_modified). 만들기 말이 든 문장에 풀리지 않은
  이름 · 종류가 있으면 ask(created_signal). 파일 이름 모양(`주간보고_*.md` · YYYY-MM-DD)은 주장이 아니다(6차 G 의 _PATTERN_NAME).
- C3 empty_evidence: 규칙 층은 판정 층에 물을지만 정한다(empty_signal: 자료 도구가 비었거나 실패가 많고 답이 길다; 목록 꼴은 내용의
  근거가 아니다, '> 파일'로 보내고 읽지 않은 명령은 빈 것). 판정 층이 말한 자료를 내용 있게 읽었는지 코드가 견준다.
- C4 todo_left: 할 일 목록(이번 턴의 마지막, 없으면 세션의 지난 목록)에 pending · in_progress 가 남았다. 끝 300자에 질문이나 사용자에게
  넘기는 말(알려 주세요 · 승인이 거부되어 …)이 있으면 아니다.
- empty_answer(8015 실측으로 더함, 계약의 네 이름 밖): 글 없이 멈춘 답. 남은 할 일이 있으면 todo_left 와 함께 되돌린다.
- overclaim(실모델 평가 1차로 더함, 계약의 이름 밖): 부정되지 않은 자기 평가 · 근거 없는 단정('완벽하게' · '원본 템플릿과 동일하게' ·
  '100% 일치' · 'perfectly'). 낱말은 평가 도구 scripts/agentic_eval/rules.py 와 같게 시작한다. 따옴표 · 인용 줄 · 코드 · 표 · 질문 ·
  조건 · 시도 · 사용자의 말 옮기기 · 확인 방법을 든 문장은 아니고, 본문(번역 · 초안 · 문구)에서는 자기 일을 말하는 문장만 본다.
  모든 루프 · 플랜 모드에서 한 번 되돌린다.
- 되돌리기: 턴당 2번(서브에이전트 1번). 검사마다 규칙 층의 것은 2번(untested · overclaim 은 1번), 판정 층의 것은 1번. 그 뒤에는 답을
  그대로 내고 check 이벤트에 resolved: false. check 이벤트에는 by(rule | judge).
- 근거 줄: 서브에이전트가 부모에게 돌려주는 글 맨 앞 '[근거: 도구 16회 · 내용 있음 2 · 출력 없음 14 · 실패 0]'.
- 할 일 알림(needs_todo_nudge · TODO_NUDGE): 요청 글이 아니라 이번 턴의 도구 호출이 쌓였을 때(쓰기 · 명령이 섞여 7번 이상) 한 번.
- 3단계 agent_test 용: ending_question(답이 질문으로 끝나면 그 문장 → needed_question).
- untested(6차 G, 3단계): 이번 턴에 에이전트 정의(.ai365/agent.md · tests.json · 스킬 SKILL.md)를 write_file 로 썼는데(edit_file 만이면 요청이 에이전트
  만들기일 때만) 그 뒤로 agent_test 가 돌지 않았고, 최종 글이 다 됐다 · 배포하라고 하면 한 번 되돌린다(맨 위 Agentic 루프만). 지시문 한 줄
  고치기 · 에이전트 얘기만 한 대화 · 질문으로 끝난 글 · 배포를 권하지 않는 글은 걸리지 않는다.
정규식은 줄 길이에 선형인 것만 쓴다(파일 이름은 확장자 자리를 먼저 찾고 앞으로 걸어 간다). 루프 스레드를 붙잡지 않게 러너는 스레드에서 부른다.
"""
# Turn-end checks of Agentic mode (phase 6 C and M; two layers since the 2B fix round): a text-only answer ends the turn, so right
# before that these checks run and, when one catches, its message goes back to the model and the loop goes on (where Claude
# Code's Stop hook sits). Pure functions only; the runner probes the folder beforehand (probed); the LLM call is agentic_judge.
# Two layers, precision first: (1) the rule layer (rule_checks) gives sure findings only (by rule) and passes ambiguous or risky
# answers on as ask; facts decidable by code (files written this turn, files in the folder, to-dos left, content results) stay
# with code. (2) The judge layer asks the light model once about the ask items only; code checks that each quote is verbatim in
# the answer, whether a file appeared this turn and whether material was read (judge_findings, by judge). A failed or timed-out
# judge bounces nothing ambiguous.
# - C1 promise: only the closing sentence (past a trailing pleasantry). Sure = a promise with a wait, '…하겠습니다:' with nothing
#   after it, or a closing '…하겠습니다' (reported speech, not doing, conditional offers, pledges and a short closing after a
#   request to the user excluded). Ask = progress, intent, schedule or 'starting now' phrases, plan-shaped lists and promises after
#   a content lead-in (translation, draft, summary). Content after a promise means clean. Plan-only requests are skipped.
# - C2 claimed_files: contrast and negation in the clause after a name and reported speech are filtered; a predicate in the same
#   clause, existence or readiness after the name and labels before it count as claims. Sure when nowhere in the writes, outputs,
#   reads or folder; 'fixed, saved again' with zero writes this turn is sure too (check_modified). Unsettled names or kinds in
#   sentences with creation words ask (created_signal). File-name patterns are no claim (phase 6 G's _PATTERN_NAME).
# - C3 empty_evidence: the rule layer only decides whether to ask (empty_signal); code compares the judge's sources with what was
#   read with content (listings are no evidence; a redirected command not read back counts as empty).
# - C4 todo_left: the to-do list (this turn's last, else the session's previous one) still holds pending or in_progress items;
#   not when the last 300 characters hold a question or hand over to the user.
# - empty_answer (added after the 8015 runs, outside the contract's four names): an answer with no text.
# - overclaim (added after the first real-model evaluation, outside the contract's names): non-negated self-praise or unfounded
#   certainty ('완벽하게', '원본 템플릿과 동일하게', '100% 일치', 'perfectly'); the words start from the evaluator's
#   scripts/agentic_eval/rules.py. Quotes, quote lines, code, tables, questions, conditions, attempts, echoes of the user's words
#   and sentences naming a verification are skipped; inside a body (translation, draft, copy) only sentences about the agent's own
#   work count. Bounced once in every loop, plan mode included.
# - Bounces: two per turn (one in a subagent); per check, rule findings twice (untested and overclaim once) and judge findings
#   once; then the answer goes out with check resolved: false. Check events carry by (rule or judge).
# - The evidence line: '[근거: 도구 16회 · 내용 있음 2 · 출력 없음 14 · 실패 0]' heads what a subagent hands back to its parent.
# - The to-do reminder (needs_todo_nudge, TODO_NUDGE): once, when this turn's calls pile up (7 or more with a write or command),
#   never from the request text.
# - For stage 3's agent_test: ending_question (the closing question, if any, becomes needed_question).
# - untested (phase 6 G, stage 3): when this turn wrote an agent definition (.ai365/agent.md, tests.json or a skill's SKILL.md) with
#   write_file (edit_file alone only counts when the request is about building an agent), no agent_test ran after it and the final
#   text calls the agent done or says to deploy, the answer bounces once (top-level Agentic loop only). One-line instruction fixes,
#   chats that only talk about agents, endings with a question and answers that do not recommend deploying are not caught.
# Only regexes linear in the line length are used (file names are found from their extension backwards). The runner calls these
# in a worker thread so the loop thread is never held.

from __future__ import annotations

import os
import re
import unicodedata

# ────────────────────────────────────────────────────────
# 이름 · 상한 / names and limits
# ────────────────────────────────────────────────────────

PROMISE = "promise"
CLAIMED = "claimed_files"
EMPTY = "empty_evidence"
TODO = "todo_left"
# 답 글이 빈 끝(8015 실측: 3.5 Flash 가 할 일 목록만 쓰고 빈 답을 내, 러너가 '작업을 마쳤습니다'를 대신 냈다). 계약의 네 이름 밖이다
# (화면은 모르는 이름도 깨지지 않는다, 덧붙임 4-6) / an empty final answer (seen on 8015); outside the contract's four names
EMPTY_ANSWER = "empty_answer"
# 6차 G(3단계): 에이전트를 만들고 시험 없이 다 됐다 · 배포하라고 끝냄. 계약의 이름 밖(화면은 모르는 이름도 깨지지 않는다, 덧붙임 4-6)
# Phase 6 G (stage 3): an agent built and called done or deployable without a test; outside the contract's names (addendum 4-6)
UNTESTED = "untested"
# 2B 수정 라운드 뒤(실모델 평가 1차): 자기 평가 · 근거 없는 단정('완벽하게 반영' · '원본 템플릿과 동일하게'). 계약의 이름 밖
# After the 2B fix round (first real-model evaluation): self-praise and unfounded certainty; outside the contract's names
OVERCLAIM = "overclaim"
NAMES = (PROMISE, CLAIMED, EMPTY, TODO, EMPTY_ANSWER, UNTESTED, OVERCLAIM)
TAIL_CHARS = 300                 # C1: 끝 300자 / the last 300 characters
FACT_CHARS = 300                 # C3: 이 길이를 넘는 글을 사실 서술로 본다 / longer texts count as statements of fact
TURN_LIMIT = 2                   # 맨 위 루프의 턴당 되돌리기 / bounces per turn in the top-level loop
SUBAGENT_LIMIT = 1               # 서브에이전트의 되돌리기 / bounces in a subagent
# 검사마다의 되돌리기 상한(수정 라운드: 규칙 층의 확실한 것 2번, 판정 층이 찾은 것 1번 = PER_CHECK_JUDGE; untested 는 6차 G 의 값,
# overclaim 은 1번)
# Per-check bounce caps (fix round: sure rule findings twice, judge findings once = PER_CHECK_JUDGE; untested keeps phase 6 G's value;
# overclaim once)
PER_CHECK = {PROMISE: 2, CLAIMED: 2, EMPTY: 2, TODO: 2, EMPTY_ANSWER: 2, UNTESTED: 1, OVERCLAIM: 1}
PER_CHECK_JUDGE = 1
SCAN_MAX = 60000                 # 검사하는 글의 상한(assistant 글 상한 5만 + 여유) / the text cap examined
NAME_MAX = 200                   # 파일 이름 하나의 상한 / one file name's cap
CLAIMS_MAX = 12                  # 한 답에서 보는 주장 수 / claims examined per answer
DETAIL_MAX = 160                 # check 이벤트의 detail 한 줄 / one detail line of a check event
FEEDBACK_HEAD = "(시스템 안내) 끝내기 전 확인에서 걸려 턴을 이어 갑니다."
EVIDENCE_FMT = "[근거: 도구 {total}회 · 내용 있음 {content} · 출력 없음 {empty} · 실패 {fail}]"

# 되돌리는 글(모델이 읽는다) / the messages fed back to the model
PROMISE_FEEDBACK = "방금 답은 하겠다는 말로 끝났습니다. 지금 도구로 실제로 하세요. 할 수 없으면 무엇 때문에 못 하는지 말하세요."
# 수정 라운드: 없는 파일을 새로 만들어 맞추라고 떠밀지 않는다('Chart.js' 같은 쓰레기 파일이 생겼다). 확인했으면 방법을, 못 했으면 못 했다고
# Fix round: never push the model into making a file just to satisfy the check (stray files such as 'Chart.js' appeared)
CLAIMED_FEEDBACK = ("방금 답에서 만들었다 · 저장했다고 한 것을 이번 턴의 쓰기 기록과 폴더에서 찾지 못했습니다: {what}. 실제로 만들었다면 어느 "
                    "도구로 어느 경로에 만들었고 어떻게 확인했는지 답에 적고, 만들지 못했다면 만들지 못했다고 답을 고치세요. 확인을 맞추려고 "
                    "파일을 새로 만들지 마세요. 스크립트를 쓰거나 명령을 돌린 것만으로 결과 파일이 생기지는 않습니다.")
CLAIMED_UNSURE = " (폴더를 확인하지 못해 이번 턴의 쓰기 기록으로만 판정했습니다)"
# 도구 0회의 '고쳤다 · 다시 저장했다'(수정 라운드 D6, 사용자가 실제로 겪은 꼴) / 'fixed, saved again' with no write this turn (fix round D6)
MODIFIED_FEEDBACK = ("방금 답은 파일을 고쳤다 · 다시 저장했다 · 반영했다고 했지만, 이번 턴에는 파일을 쓰거나 고친 도구 호출이 하나도 없습니다. "
                     "고치지 않았으면 고치지 않았다고 답을 고치세요. 요청대로 고쳐야 하면 지금 도구로 실제로 고친 뒤 무엇을 바꿨는지 적으세요.")
EMPTY_FEEDBACK = ("방금 답은 {what} 의 내용을 확인한 사실처럼 썼지만, 이번 턴의 도구 결과에는 그 내용이 없습니다(자료 도구 {n}회 · 내용 있음 "
                  "{content} · 출력 없음 {empty} · 실패 {fail}). 그 자료를 실제로 읽어 확인하거나(read_file 등), 확인하지 못했다고 답을 고치세요. "
                  "명령이 출력 없이 끝났다면 그 사실을, 근거가 사용자의 글이나 앞 대화라면 그렇다고 밝히세요.")
EMPTY_ANSWER_FEEDBACK = ("방금 답에 글이 없었습니다. 남은 일이 있으면 지금 도구로 하고, 다 했으면 한 일 · 만든 파일 · 확인한 방법을 글로 "
                         "정리해 답하세요. 하지 못한 일은 못 했다고 적으세요.")
# 수정 라운드 D8: 사용자의 답 · 승인이 있어야 하는 일은 묻게 한다(답 없이 진행하라고 떠밀지 않는다), 관계없는 앞 목록은 비우게 한다
# Fix round D8: work that needs the user's answer or approval is asked about (never pushed on without it); unrelated old lists are cleared
TODO_FEEDBACK = ("할 일 목록에 끝나지 않은 항목(status 가 done 이 아닌 것)이 남았습니다: {items}. 지금 할 수 있는 일이면 끝내고 그 항목의 status 를 "
                 "\"done\" 으로 바꿔 todo_write 를 다시 부르세요(글에 '완료'라고 쓰는 것으로는 바뀌지 않습니다). 사용자의 답이나 승인이 있어야 "
                 "하는 일이면 지어서 진행하지 말고 사용자에게 물으세요. 그만두는 항목이나 지금 요청과 관계없는 앞 요청의 항목은 todo_write 로 "
                 "목록에서 빼고(목록을 비우려면 []) 이유를 답에 적으세요.")
# 이번 턴에 파일을 남길 수 있는 호출(이 가운데 하나라도 성공했으면 '도구 0회의 고쳤다' 규칙은 걸지 않는다)
# Calls that can leave files this turn (any success turns the 'fixed with no write' rule off)
WRITE_CAPABLE = frozenset({"write_file", "edit_file", "save_pdf", "work_get", "bash", "run_code", "mcp_tool", "task", "agent_test",
                           "work_put"})
# 목록 꼴의 자료 도구(내용의 근거가 아니다, 수정 라운드 D7) / listing tools (no evidence of content, fix round D7)
LISTING_TOOLS = frozenset({"list_dir", "glob", "ref_list", "work_list"})
OVERCLAIM_FEEDBACK = ("답에 '{what}' 같은 자기 평가 · 단정이 있습니다. 그 표현만 빼거나 확인한 사실로 바꾸고, 나머지 내용(무엇을 했는지 · "
                      "무엇을 바꿨는지 · 어떻게 확인했는지 · 못 한 것)은 줄이지 말고 그대로 두어 답을 다시 쓰세요. 도구를 새로 부를 필요는 "
                      "없습니다.")
UNTESTED_FEEDBACK = ("방금 답은 에이전트가 다 됐다고(또는 배포하라고) 했지만, 이번 턴에 에이전트를 만들거나 고친 뒤로 agent_test 로 시험하지 "
                     "않았습니다. agent-builder 절차 5~6단계대로 .ai365/tests.json 을 쓰고(이미 있으면 그대로 둔다) agent_test 를 불러 결과를 "
                     "본 뒤, 시험 결과(시험 · 확인 항목 · 통과/실패 · 근거)를 답에 적으세요. 시험할 수 없으면 그 이유를 적고 배포를 권하지 "
                     "마세요.")

# 자료를 얻으려고 부르는 도구(C3) / tools called to get material (C3)
DATA_TOOLS = frozenset({"read_file", "list_dir", "glob", "grep", "bash", "task_output", "web_search", "fetch_page", "ref_list",
                        "ref_read", "ref_search", "task", "mcp_tool", "view_file", "ref_view", "run_code", "work_list"})
# 성공하면 파일을 남기는 도구(C2 의 쓰기 기록) / tools that leave a file behind on success (C2's write record)
WRITE_TOOLS = frozenset({"write_file", "edit_file", "save_pdf", "work_get"})
# 파일을 읽어 그 파일이 있다는 근거가 되는 도구 / reads that prove a file exists
READ_TOOLS = frozenset({"read_file", "ref_read", "view_file", "ref_view"})
# 출력이 없어도 자연스러운 명령(자료를 얻는 호출이 아니다) / commands that are silent by nature (no material sought)
SILENT_COMMANDS = frozenset({"mkdir", "cp", "mv", "rm", "rmdir", "touch", "cd", "ln", "chmod", "del", "copy", "move", "md", "rd",
                             "xcopy", "robocopy", "set", "export", "true", ":"})
SILENT_GIT = frozenset({"add", "commit", "checkout", "switch", "restore", "reset", "stash", "tag", "init", "mv", "rm", "config"})

FILE_EXTS = ("pdf", "html", "htm", "md", "markdown", "txt", "csv", "tsv", "json", "xml", "yaml", "yml", "docx", "doc", "xlsx",
             "xls", "xlsm", "pptx", "ppt", "hwp", "hwpx", "py", "js", "ts", "css", "png", "jpg", "jpeg", "gif", "webp", "svg", "zip")
KIND_EXTS = {"pdf": ("pdf",), "html": ("html", "htm"), "docx": ("docx", "doc"), "xlsx": ("xlsx", "xlsm", "xls"),
             "pptx": ("pptx", "ppt"), "md": ("md", "markdown")}
KIND_LABEL = {"pdf": "PDF", "html": "HTML", "docx": "워드 문서", "xlsx": "엑셀 파일", "pptx": "파워포인트 파일", "md": "마크다운 파일"}


# ────────────────────────────────────────────────────────
# 글 다듬기 / text helpers
# ────────────────────────────────────────────────────────

def clip(s, n: int = DETAIL_MAX) -> str:
    """한 줄로 접고 n 자에서 자른다 / fold to one line, cut at n"""
    t = re.sub(r"\s+", " ", str(s if s is not None else "")).strip()
    return t if len(t) <= n else t[: max(1, n - 1)] + "…"


def _jong(ch: str) -> int:
    """한글 음절의 받침 번호(0 = 없음, 8 = ㄹ, 17 = ㅂ), 한글이 아니면 -1 / the final-consonant index of a Hangul syllable"""
    if not ch:
        return -1
    o = ord(ch[0]) - 0xAC00
    return o % 28 if 0 <= o < 11172 else -1


_FENCE = re.compile(r"```[^\n]*\n.*?(?:\n```|\Z)", re.S)
_INLINE = re.compile(r"`([^`\n]{0,400})`")
_PAIRS = (("\"", "\""), ("“", "”"), ("‘", "’"), ("「", "」"), ("『", "』"), ("«", "»"))
_SQUOTE = re.compile(r"(?<![A-Za-z0-9])'([^'\n]{1,200})'(?![A-Za-z0-9])")
_EMPH = re.compile(r"(\*\*|__|~~|\*(?=\S)|(?<=\S)\*)")
_DROP_CATEGORIES = ("So", "Sk", "Cs", "Co", "Cn")   # 이모지 · 기호 · 쓰지 않는 글자 / emoji, symbols, unused code points


def _no_symbols(s: str) -> str:
    """이모지 · 그림 기호를 지운다(글자 수에 선형) / drop emoji and pictographs (linear)"""
    return "".join(" " if unicodedata.category(ch) in _DROP_CATEGORIES or ch == "\ufe0f" else ch for ch in s)


def _unquote(s: str) -> str:
    """따옴표 안 글(인용 · 제목)을 지운다: 그 안의 '하겠습니다' 는 남의 말이다 / drop quoted spans (someone else's words)"""
    for a, b in _PAIRS:
        out, i = [], 0
        while True:
            j = s.find(a, i)
            if j < 0:
                out.append(s[i:])
                break
            k = s.find(b, j + 1)
            nl = s.find("\n", j + 1)
            if k < 0 or k - j > 220 or (0 <= nl < k):
                out.append(s[i:j + 1])
                i = j + 1
                continue
            out.append(s[i:j] + " ")
            i = k + 1
        s = "".join(out)
    return _SQUOTE.sub(" ", s)


def _clean(text: str) -> str:
    """검사용 글: 코드 블록 · 인라인 코드 · 꾸밈표 · 이모지를 걷는다(파일 이름은 C2 가 원래 글에서 본다)
    The text examined: code blocks, inline code, emphasis marks and emoji removed (C2 reads file names from the raw text)"""
    s = str(text or "")[:SCAN_MAX].replace("\r\n", "\n").replace("\r", "\n").replace("’", "'").replace("‘", "'")
    s = _FENCE.sub("\n(코드)\n", s)
    s = _INLINE.sub(lambda m: m.group(1) if len(m.group(1)) <= 60 else "(코드)", s)
    s = _EMPH.sub("", s)
    return _no_symbols(s)


_LIST = re.compile(r"^\s*(?:[-*+•·▪◦]\s+|\d{1,3}[.)]\s+|[①-⑳]\s*|[a-zA-Z][.)]\s+|\[[ xX]\]\s+)")
_SENT_END = re.compile(r"(?<=[.!?。…])\s+|(?<=[다요까][.!?])(?=[가-힣])")


def _units(text: str) -> list[tuple[str, str, int]]:
    """글 → [(종류, 문장, 끝 위치)]. 종류 = plain | list | heading | table | quote. 줄 머리로 종류를 정하고 plain · list 줄은 문장으로 나눈다
    Text → [(kind, sentence, end offset)]; the kind comes from the line head (plain, list, heading, table, quote) and plain and
    list lines are split into sentences"""
    out: list[tuple[str, str, int]] = []
    pos = 0
    for line in text.split("\n"):
        start = pos
        pos += len(line) + 1
        raw = line.strip()
        if not raw:
            continue
        if raw.startswith("#"):
            kind = "heading"
        elif raw.startswith("|") or raw.count("|") >= 2:
            kind = "table"
        elif raw.startswith(">"):
            kind = "quote"
        elif _LIST.match(line):
            kind = "list"
        else:
            kind = "plain"
        if kind in ("heading", "table", "quote"):
            out.append((kind, raw, start + len(line)))
            continue
        body = _LIST.sub("", line, count=1) if kind == "list" else line
        offset = start + (len(line) - len(body))
        last = 0
        for m in _SENT_END.finditer(body):
            piece = body[last:m.start()].strip()
            if piece:
                out.append((kind, piece, offset + m.start()))
            last = m.end()
        piece = body[last:].strip()
        if piece:
            out.append((kind, piece, offset + len(body.rstrip())))
    return out


_END_CHARS = " \t\r\n\f\v)]}>\"'”’」』~.!…:;,*_"


def _strip_end(s: str) -> str:
    """문장 끝의 괄호 · 따옴표 · 꾸밈 글자를 걷는다(수정 라운드 D12: 정규식 '[…]+$' 는 긴 글에서 제곱 시간이라 rstrip)
    Strip closing brackets, quotes and decorations at the end (fix round D12: rstrip, since the regex '[…]+$' was quadratic)"""
    return s.rstrip(_END_CHARS)


# ────────────────────────────────────────────────────────
# C1 약속만 하고 끝내기 / promise-only endings
# ────────────────────────────────────────────────────────

# '겠' 이 붙어도 약속이 아닌 말(먼저 지운다) / '겠' words that are no promise (removed first)
_NOT_PROMISE = re.compile(
    r"(알겠|모르겠|좋겠|되겠|감사하겠|감사드리겠|있겠|없겠|같겠|어렵겠|괜찮겠|그렇겠|바라겠|부탁드리겠|부탁하겠|말씀드리겠|마치겠|줄이겠|"
    r"[가-힣]시겠|싶겠|크겠|많겠|적겠|높겠|낮겠|빠르겠|늦겠|맞겠|힘들겠|다르겠|쉽겠|편하겠|"
    r"(?:필요|부족|충분|가능|불가능|적합|적절|유용|편리|중요|정확|확실|분명|동일|비슷|유사|간단|복잡|깔끔|무난|안전|당연|원활|타당|"
    r"바람직|효과적이|효율적이|합리적이|무리|곤란|미흡|우수|양호|충분치)\s*하겠)")
_WILL = re.compile(r"겠(?:습니다|습니|어요|어|다|네요|고|으며|지만|는데)")
# C1 수정 라운드(2026-12-27, 독립 검토 D3 · D5): 맨 끝 문장(뒤 인사 한 줄까지)만 본다. 규칙은 확실한 것만 sure, 끝에 미래 · 기다림 · 진행
# 표현이 있지만 확실하지 않으면 ask(판정 층이 본다), 아니면 clean. 약속 문장 뒤에 내용(목록 · 표 · 코드 · 서술)이 오면 그것이 끝이다.
# C1 fix round (independent review D3 and D5): only the closing sentence (past a trailing pleasantry) counts. The rules say sure
# only for unmistakable endings, ask (the judge layer looks) when a future, waiting or progress phrase ends the answer without
# certainty, clean otherwise. Content after a promise (a list, table, code or prose) is the real ending.
SURE, ASK, CLEAN = "sure", "ask", "clean"
_WAIT = re.compile(
    r"(잠시만|잠깐만|잠시\s*기다|잠깐\s*기다|기다려\s*주|기다려주|기다려\s*줘|기다리세요|기다려\s*보세요|"
    r"시간을\s*(?:좀\s*|조금\s*|조금만\s*|잠시\s*)?주|(?:시간이|시간은)\s*(?:좀\s*|조금\s*|조금만\s*|잠시\s*|약간\s*)?(?:더\s*)?걸[리립려릴린]|"
    r"(?:\d+\s*(?:초|분)|잠시|잠깐|조금)\s*(?:정도\s*|만\s*)?(?:더\s*)?(?:시간이\s*)?걸[리립려릴린]|"
    r"잠시\s*(?:후|뒤)에?\s*(?:확인|다시|보내|알려|드리|전달)|"
    # fix3 M1: '오래 걸리지 않습니다 · 금방 됩니다 · 곧 끝납니다'(끝나기를 기다리라는 말) / 'won't take long' and the like
    r"오래\s*걸리지\s*않|금방\s*(?:됩니다|돼요|됩니|끝납니다|끝나요|끝날|마칩니다|마무리)|곧\s*(?:끝납니다|끝나요|완료됩니다|마칩니다|됩니다))")
# 남의 말을 전한 '겠' · 하지 않겠다는 말 · 앞으로의 다짐 / reported speech, statements of not doing, pledges about future conduct
_REPORTED = re.compile(r"겠다(?:고|는|며|면서|던|니)|겠냐고|겠답니다|겠대요|겠다더")
_NOT_DOING = re.compile(r"(않겠|않고[^.!?\n]{0,24}두겠|두겠|놔두겠|남겨\s*두겠|생략하겠|보류하겠|유지하겠|하지\s*않겠|안\s*하겠|"
                        r"건드리지\s*않|손대지\s*않)")
# fix3 L4: 영어의 하지 않겠다는 말('I will not touch …' 이 약속으로 걸렸다) / English statements of not doing (L4)
_EN_NOT_DOING = re.compile(r"\b(?:will\s+not|won'?t|shall\s+not|(?:i'?m|i\s+am|we'?re|we\s+are)\s+not\s+going\s+to|"
                           r"do\s+not\s+(?:plan|intend)\s+to|leave\s+\S+(?:\s+\S+){0,3}\s+(?:as\s+is|untouched|unchanged|alone))\b", re.I)
_PLEDGE = re.compile(r"(앞으로(?:는|도)?|다음부터(?:는)?|다음번(?:에는|엔)?|이후로(?:는)?|향후|다음에는|다음\s*(?:주|번|달)에도|매주|매번|"
                     r"이번처럼|같은\s*방식으로)")
# 나중 시점의 '하겠다'(보고서 속 계획일 수도, 미루는 약속일 수도) → 판정 층. 사용자에게 건네는 일을 미루면 확실하다
# A 'will' at a later time (a plan inside a report or a deferral) → the judge; deferring something handed to the user is sure
_LATER = re.compile(r"(차주|다음\s*주|내주|다음\s*달|내달|내년|다음\s*분기|다음\s*회의|[월화수목금토일]요일|오늘\s*오후|내일|모레)")
_DEFER = re.compile(r"(드리겠|드릴게|보내\s*드|전달해\s*드|공유해\s*드|알려\s*드|완성해서\s*드|올려\s*드)")
# 끝의 맺음 제안('다른 요청이 있으면 말씀해 주세요')은 인사처럼 떼고 그 앞 문장을 본다 / a closing offer is dropped like a pleasantry
_CLOSING = re.compile(r"((?:다른|추가|더|궁금한|필요한|수정할|바꿀)\s*(?:요청|점|부분|사항|것|내용|게)?[^.!?\n]{0,16}"
                      r"(?:있으시면|있으면|필요하시면|필요하면)\s*(?:언제든(?:지)?\s*)?(?:말씀|알려|문의|질문|요청)(?:해)?\s*주(?:세요|십시오)|"
                      r"\blet me know if\b|\bfeel free to\b|\bhope (?:this|that) helps\b)", re.I)
_GE_YO = re.compile(r"([가-힣])\s?게(?:요|\.|$|,|\s)")
_PROGRESS = re.compile(
    r"((?:작성|변환|수정|만들|생성|저장|분석|정리|처리|고치|바꾸|준비|반영|적용|업데이트|다시\s*만들|다시\s*쓰|돌리|실행하|읽|찾|살피)"
    r"[가-힣]{0,3}\s*고\s*있(?:습니다|어요|으니|는\s*중)|"
    r"(?:작성|변환|수정|생성|저장|분석|정리|처리|준비|확인|반영|적용)(?:하는|을\s*하는|을|를)?\s*중"
    r"(?:입니다|이에요|이니|이며)|(?:만드|고치|바꾸|읽)는\s*중(?:입니다|이에요|이니)|"
    # fix3 M1: '다시 돌려 보고 있습니다' · '(작업 중)' · '수정 들어갑니다' / trying-now, '(working)' and 'starting on it' forms
    r"(?:돌려|실행해|확인해|살펴|찾아|읽어|만들어|고쳐|바꿔|작성해|변환해|처리해|정리해|다시\s*해)\s*보고\s*있|"
    r"^\(?\s*(?:작업|처리|진행|변환|생성|수정|작성)\s*중\s*\)?\.?$|"
    r"(?:수정|작업|작성|변환|진행|처리|제작)\s*(?:에\s*)?들어갑니다)")
_INTENT = re.compile(r"(려고\s*(?:합니다|해요|하고\s*있)|예정(?:입니다|이에요|이니)|(?:시작|착수)(?:합니다|해요|하겠)|"
                     r"(?:해|만들어|작성해|바꿔|고쳐|써)\s*보(?:죠|겠|ㅂ시다|자)|봅시다|하도록\s*하겠)")
_ANNOUNCE = re.compile(r"(?:^|\s)(?:이제|지금부터|그럼|그러면|바로|다시|곧)\s[^.!?\n]{0,50}?"
                       r"(?:시작|진행|작성|변환|수정|생성|저장|정리|분석|처리|착수|만듭|고칩|바꿉|올립|보냅|씁)(?:합니다|해요|하죠|니다)?\s*[.!]*$")
# 사용자가 할 일 · 기다릴 일(그 기다림은 에이전트의 약속이 아니다) / the user's own action or wait (not the agent's promise)
_USER_WAIT = re.compile(r"(누른\s*뒤|누르신\s*뒤|누르고\s*나서|실행한\s*뒤|실행하신\s*뒤|여신\s*뒤|연\s*뒤|하신\s*뒤|켜신\s*뒤|설치한\s*뒤|"
                        r"기다리면|기다리시면|기다린\s*뒤|때까지\s*(?:잠시만?\s*)?기다려|"
                        r"\bbefore\s+(?:opening|you|running|using)|\bafter\s+(?:you|clicking|running|pressing)|for it to finish|"
                        r"until (?:it|the)\b[^.!?]{0,30}(?:finish|complete|load|appear))", re.I)
# 조건부 제안 · 사용자에게 넘기는 조건(같은 문장) / conditional offers and conditions handed to the user (same sentence)
_CONDITIONAL = re.compile(
    r"(원하시면|원하신다면|원하실\s*경우|원한다면|원하면|필요하시면|필요하다면|필요하면|필요할\s*경우|필요한\s*경우|필요\s*시|"
    r"괜찮으시다면|괜찮다면|괜찮으면|가능하다면|[가-힣]시면|[가-힣]시다면|주신다면|하신다면|이라면|경우에(?:는)?|"
    r"준비되면|올라오면|올려지면|생기면|도착하면|들어오면|확정되면|정해지면|받으면|있으면|없으면|있다면|없다면|"
    # 바깥에서 자료가 오는 조건(8015 실측: '파일이 업로드되면 … 정리해 드리겠습니다') / conditions on material arriving from outside
    r"업로드되면|업로드하면|공유되면|전달되면|제공되면|등록되면|마감되면|집계되면|결정되면|승인되면|확인되면|나오면)")
# 사용자에게 무엇을 해 달라는 앞 문장(두 문장에 걸친 맺음: '의견 주세요. 반영하겠습니다.') / a request to the user before a short closing
_HANDOFF = re.compile(r"(말씀|알려|요청|문의|선택|골라|정해|지시|확인|검토)\s*(?:해|하여)?\s*(?:주세요|주십시오|주시기\s*바랍니다|"
                      r"주시면|줘|주라)|말씀\s*주세요|알려주세요|말씀해주세요")
_REQUEST_END = re.compile(r"(?:주세요|주십시오|주시기\s*바랍니다|주시면|부탁드립니다|부탁해요|\bplease\b[^.!?]*)\W*$", re.I)
_IMMEDIATE = re.compile(r"(잠시만|잠깐만|기다려|이어서|지금부터|지금\s*바로|곧바로|계속해서|바로\s*이어)")
# 내용 머리말(번역 · 초안 · 요약의 본문이 뒤따른다) / a content lead-in (a translation, draft or summary body follows)
_LEADIN = re.compile(r"((?:번역|초안|요약|정리|답장|회신|메일|문안|예시|본문|결과)(?:\s*(?:결과|문|본|안))?\s*(?:입니다|이에요|예요)\s*[.!:]*$|"
                     r"(?:다음|아래)(?:과|와)\s*같습니다|\bhere(?:'s| is| are)\b|^\s*translation\b)", re.I)
# fix3 M1: 사과 · 양해 부탁도 맺음 인사로 뗀다('다시 하겠습니다. 잠시만요. 불편을 드려 죄송합니다.') / apologies count as pleasantries
_PLEASANTRY = re.compile(r"^(?:감사합니다|고맙습니다|감사드립니다|좋은\s*하루\s*(?:보내세요|되세요)|수고하세요|이상입니다|"
                         r"(?:불편을\s*(?:드려|끼쳐)\s*(?:서\s*)?)?(?:정말\s*)?죄송합니다|사과드립니다|양해\s*(?:부탁드립니다|부탁드려요|바랍니다|해\s*주세요)|"
                         r"thanks?(?:\s+you)?(?:\s+so\s+much)?|thank\s+you|cheers|sorry(?:\s+for\s+[^.!?]{0,40})?|apologies)$", re.I)
_COLON_CONTENT = re.compile(r"[:：]\s+\S.{10,}")
# 파일에 손대는 일(뒤에 목록이 오면 그 목록은 아직 하지 않은 일일 수 있다) / work on files (a list after it may be undone work)
_WORK_VERB = re.compile(r"(작성|수정|변환|저장|만들|생성|고치|고쳐|반영|업데이트|내보내|출력|적용|업로드|올리|바꾸|바꿔|다시\s*쓰|교체|삭제|지우)")
# 할 일 꼴의 목록 항목('표 정리 · 그래프 추가 · PDF 저장', fix3 M1: '중복 제거 · 연락처 최신화') / list items shaped like actions to do
_PLAN_ITEM = re.compile(r"(작성|수정|변환|저장|만들|생성|고치|반영|업데이트|내보내|출력|적용|업로드|추가|정리|채우|보완|바꾸|교체|삭제|점검|"
                        r"읽기|읽고|다시|제거|최신화|갱신|통일|변경|교정|번역)")
# fix3 M1: 이번 턴에 이미 한 일을 정리하는 머리말('수정 사항을 정리해 드리겠습니다' + 바꾼 것 목록)의 알리기 동사
# The reporting verbs of an intro that sums up work already done this turn (fix3 M1)
_REPORT_INTRO = re.compile(r"((?:정리|요약|설명|보고|안내)(?:해\s*)?(?:드리겠|드릴게|하겠|할게)|말씀\s*드리겠|알려\s*드리겠|보여\s*드리겠)")
# 알리기 앞에 붙은 작업('수정해서 정리해 드리겠습니다'는 아직 할 일이다) / a work step glued before the report verb is still to do
_WORK_FIRST = re.compile(r"(?:수정|작성|변환|저장|만들|생성|고치|고쳐|바꾸|바꿔|반영|적용)(?:해서|하고|한\s*뒤|하여|어서)")
# fix3 M1: 약속 뒤 문장이 결과를 보고한다(약속을 지켰다) / a later sentence reports a result (the promise was kept)
_DONE = re.compile(r"(했습니다|했어요|하였습니다|됐습니다|되었습니다|드렸습니다|었습니다|았습니다|였습니다|마쳤|끝냈|완료(?:했|하였|되었|됐)|"
                   r"결과(?:는|가)\s*[^.!?\n]{1,40}(?:입니다|이에요|예요)|\b(?:done|finished|completed|saved|created)\b)", re.I)
LOOKBACK_UNITS = 4                # M1: 끝에서 거슬러 보는 문장 수 / sentences looked back over from the end
LOOKBACK_CHARS = 400              # M1: 끝에서 거슬러 보는 글자 수 / characters looked back over from the end
_QUESTION_TAIL = re.compile(r"(까요|나요|[인은는던]가요|실래요|시겠어요|시겠습니까|을까|할까|볼까|드릴까|될까|[가-힣]니까)$")

_EN_WILL = re.compile(r"\b(i'?ll|we'?ll|i will|we will|i'?m going to|i am going to|we'?re going to|i'?m about to|i am about to|i shall|"
                      r"let me(?!\s+know))\b", re.I)
_EN_WAIT = re.compile(r"\b(please wait|wait a (?:moment|second|minute|bit)|one moment|just a (?:moment|second|minute|sec)|"
                      r"a moment please|bear with me|stand by|hang on|hold on|give me a (?:moment|second|minute|sec)|"
                      # fix3 M1: 'It should not take long' · 'won't be long' / 'won't take long' and the like
                      r"(?:should\s*n[o']t|should\s+not|won'?t|will\s+not)\s+take\s+long|won'?t\s+be\s+long|in\s+a\s+(?:moment|minute|sec(?:ond)?)|"
                      r"shortly)\b", re.I)
_EN_PROGRESS = re.compile(r"\b(?:i'?m|i am|we'?re|we are)\s+(?:now\s+|currently\s+)?(?:working on|generating|creating|writing|converting|"
                          r"updating|fixing|preparing|regenerating|rewriting|redoing|making)\b"
                          r"|\b(?:i'?m|i am|we'?re|we are)\s+(?:now|currently|still)\s+[a-z]+ing\b"
                          r"|^\s*on it\b"
                          r"|^\s*(?:now\s+)?(?:starting|creating|generating|converting|writing|updating|regenerating|working on)\b"
                          r"[^.!?]{0,80}(?:\bnow\b|\.\.\.|…)", re.I)
_EN_COND = re.compile(r"\b(if you|if you'd|if needed|if necessary|if required|would you like|should you|whenever you|let me know|"
                      r"feel free|happy to|glad to|once you|when you)\b", re.I)
_EN_FUTURE = re.compile(r"\b(from now on|next time|in the future|going forward|in future)\b", re.I)


def _is_question(s: str) -> bool:
    t = s.rstrip()
    if re.search(r"[?？]\s*[)\]\"'”’」』~]*\s*$", t):
        return True
    t = _strip_end(t)
    if not t:
        return False
    m = _QUESTION_TAIL.search(t)
    if not m:
        return False
    word = m.group(1)
    if word.endswith("니까") and len(word) == 3:   # '…ㅂ니까' 꼴만(…으니까 = 까닭) / only the formal '-ㅂ니까'
        return _jong(word[0]) == 17 or word[0] == "습"
    return True


def _will_ko(s: str) -> bool:
    """화자가 앞으로 하겠다는 '겠' · '-ㄹ게요'가 있는가(남의 말을 전한 '겠다고' 등은 뺀다) / a first-person future in Korean"""
    t = _REPORTED.sub(" ", _NOT_PROMISE.sub(" ", s))
    if _WILL.search(t):
        return True
    return any(_jong(m.group(1)) == 8 for m in _GE_YO.finditer(t))


def _forms(s: str) -> set:
    """문장 하나의 꼴: will(하겠다) · wait(기다려 달라) · progress(하는 중) · intent(하려고 · 예정 · 시작합니다) / one sentence's forms"""
    f: set = set()
    if not s:
        return f
    if _WAIT.search(s) or _EN_WAIT.search(s):
        f.add("wait")
    if _will_ko(s) or _EN_WILL.search(s):
        f.add("will")
    if _PROGRESS.search(s) or _EN_PROGRESS.search(s):
        f.add("progress")
    if _INTENT.search(s) or _ANNOUNCE.search(s):
        f.add("intent")
    return f


def _excluded(s: str, prev: str) -> bool:
    """'하겠다'가 약속만 하고 끝내기가 아닌 경우: 하지 않겠다 · 조건부 제안 · 앞으로의 다짐 · 사용자에게 무엇을 해 달라는 앞 문장 뒤의 짧은 맺음
    When a 'will' sentence is no bare promise: not doing, a conditional offer, a pledge, a short closing after a request to the user"""
    if _NOT_DOING.search(s) or _EN_NOT_DOING.search(s):
        return True
    if _CONDITIONAL.search(s) or _EN_COND.search(s):
        return True
    if (_PLEDGE.search(s) or _EN_FUTURE.search(s)) and not _IMMEDIATE.search(s):
        return True
    p = _strip_end(prev or "")
    return bool(p) and (bool(_REQUEST_END.search(p)) or bool(_HANDOFF.search(p))) and len(_strip_end(s)) <= 30


def _ending(s: str, prev: str, leadin: bool) -> tuple[str, str]:
    """끝 문장 하나(앞 문장 prev, 앞에 내용 머리말이 있었나 leadin) → (sure | ask | clean, 문장) / the closing sentence's verdict"""
    f = _forms(s)
    pf = _forms(prev)
    if _is_question(s):
        if "wait" in f:   # '잠시만 기다려 주시겠어요?' / a waiting request phrased as a question
            return (SURE if (f | pf) & {"will", "progress"} else ASK), s
        return CLEAN, ""
    if s.rstrip().endswith((":", "：")):   # 뒤에 아무것도 없는 머리말 / an intro with nothing after it
        if "will" in f and not _excluded(s, prev):
            return SURE, s
        return (ASK, s) if f & {"intent", "progress", "wait"} else (CLEAN, "")
    if _COLON_CONTENT.search(s) or _USER_WAIT.search(s):
        return CLEAN, ""
    if "wait" in f:
        return (SURE if (f | pf) & {"will", "progress"} else ASK), s
    if "will" in f:
        if _excluded(s, prev):
            return CLEAN, ""
        if _LATER.search(s) and not _DEFER.search(s):
            return ASK, s   # '차주에는 … 진행하겠습니다' 같은 나중 시점 / a later time without a deferral to the user
        return (ASK if leadin else SURE), s
    if f & {"progress", "intent"}:
        return ASK, s
    return CLEAN, ""


def _look_back(units: list, leadin: bool) -> tuple[str, str]:
    """fix3 M1: 끝 문장은 깨끗한데 끝 서너 문장(LOOKBACK_UNITS · LOOKBACK_CHARS) 안에 하겠다 · 기다려 달라 · 하는 중 꼴이 있으면 ask(판정 층이
    본다). 거슬러 가다 목록 · 표 · 제목 · 인용 · 코드를 만나면 멈춘다(약속 뒤의 내용 = 끝). 하지 않겠다 · 조건 · 다짐 · 질문 · 남의 말 ·
    뒤 문장이 결과를 보고한 것(약속을 지켰다)은 아니다
    fix3 M1: the closing sentence is clean, yet a will, wait or in-progress form sits within the last few sentences
    (LOOKBACK_UNITS, LOOKBACK_CHARS) → ask (the judge looks). Walking back stops at a list, table, heading, quote or code (content
    after a promise is the real ending). Not doing, conditions, pledges, questions, reported speech and a later sentence reporting
    a result (the promise was kept) do not count"""
    seen = 0
    for k in range(len(units) - 1, max(-1, len(units) - 1 - LOOKBACK_UNITS), -1):
        kind, s, _end = units[k]
        if kind != "plain" or s.strip() == "(코드)":
            return CLEAN, ""
        seen += len(s)
        if seen > LOOKBACK_CHARS:
            return CLEAN, ""
        if k == len(units) - 1 or _is_question(s):
            continue
        f = _forms(s)
        if not f & {"will", "wait", "progress", "intent"}:
            continue
        prev = units[k - 1][1] if k > 0 and units[k - 1][0] == "plain" else ""
        if "will" in f and not f & {"wait", "progress"} and _excluded(s, prev):
            continue
        if any(_DONE.search(u[1]) for u in units[k + 1:]):
            return CLEAN, ""   # 뒤에서 결과를 보고했다 / a later sentence reports the result
        return ASK, s
    return CLEAN, ""


def promise_verdict(text: str, request: str = "", acted: bool = False) -> tuple[str, str]:
    """C1 규칙 층: 최종 글의 끝 → (sure | ask | clean, 그 문장). 뒤 인사('감사합니다' · 사과)는 떼고 맨 끝 단위를 본다. 끝이 목록이면 그 목록이
    할 일 계획인지(항목이 '하겠다' 꼴이거나 머리말이 파일에 손대는 '하겠다') 보고 ask, 표 · 제목 · 인용 · 코드는 내용이라 clean. fix3:
    실행을 분명히 뺀 계획 요청(plan_request 'only')은 clean, 계획 꼴이지만 분명하지 않으면('maybe') sure 를 ask 로 낮춘다(H1). 본문을 써 달라는
    요청(번역 · 초안 · 메일 · 요약)에 내용 머리말이 있으면 그 뒤는 본문이라 clean. acted(이번 턴에 파일을 남길 수 있는 호출이 성공했다)이면 이미
    한 일을 정리하는 머리말('수정 사항을 정리해 드리겠습니다' + 바꾼 것 목록)은 clean. 끝 문장이 깨끗해도 끝 서너 문장 안의 약속은 ask(M1)
    C1's rule layer: the end of the final text → (sure | ask | clean, the sentence). A trailing pleasantry or apology is dropped and
    the last unit counts. A closing list asks when it is a plan; tables, headings, quotes and code are content (clean). fix3: a
    request that clearly leaves execution out ('only') is clean and a plan-ish but uncertain one ('maybe') turns sure into ask (H1);
    after a content lead-in for a body request (translation, draft, mail, summary) the rest is body text (clean); with acted (a call
    able to leave files succeeded this turn) an intro summing up work already done is clean; a promise within the last few
    sentences asks even when the closing sentence is clean (M1)."""
    kind_req = plan_request(request)
    if kind_req == "only":
        return CLEAN, ""
    v, s = _promise_verdict(text, request, acted)
    return (ASK, s) if v == SURE and kind_req == "maybe" else (v, s)


def _promise_verdict(text: str, request: str, acted: bool) -> tuple[str, str]:
    t = _unquote(_clean(text)).rstrip()
    if not t.strip():
        return CLEAN, ""
    units = _units(t)
    while units and units[-1][0] == "plain" and (_PLEASANTRY.match(_strip_end(units[-1][1]).strip())
                                                  or (_CLOSING.search(units[-1][1]) and not _forms(units[-1][1]) & {"will", "wait"})):
        units.pop()
    if not units:
        return CLEAN, ""
    body = bool(_BODY_REQUEST.search(str(request or "")[:2000]))
    kind, s, _end = units[-1]
    if kind == "list":
        j = len(units) - 1
        while j > 0 and units[j - 1][0] == "list":
            j -= 1
        items = [u[1] for u in units[j:]]
        intro = units[j - 1][1] if j > 0 and units[j - 1][0] == "plain" else ""
        planned = sum(1 for x in items if _forms(x) & {"will", "intent"})
        acts = sum(1 for x in items if len(x) <= 40 and _PLAN_ITEM.search(x) and not re.search(r"\d[\d,.]*\s*(?:개|건|원|%)", x))
        fi = _forms(intro)
        promised = bool(fi & {"will", "intent", "progress"}) and not _excluded(intro, "")
        if promised and acted and not planned and _REPORT_INTRO.search(intro) and not _WORK_FIRST.search(intro):
            return CLEAN, ""   # 이미 한 일을 정리하는 머리말(fix3) / an intro summing up work already done (fix3)
        if (planned and planned * 2 >= len(items)) or (promised and (_WORK_VERB.search(intro) or acts * 2 >= len(items))):
            return ASK, clip(intro or items[-1])
        return CLEAN, ""
    if kind != "plain" or s.strip() == "(코드)":
        return CLEAN, ""
    prev = units[-2][1] if len(units) > 1 and units[-2][0] == "plain" else ""
    leadin = any(u[0] == "plain" and _LEADIN.search(u[1].strip()) for u in units[:-1])
    if leadin and body:
        return CLEAN, ""   # 써 달라는 본문 속 미래형(fix3) / future forms inside a requested body (fix3)
    v, sent = _ending(s, prev, leadin)
    if v != CLEAN or leadin:
        return v, sent
    return _look_back(units, leadin)


def promise_sentence(text: str, request: str = "") -> str:
    """규칙 층이 확실히 약속으로 끝났다고 본 문장(sure), 아니면 '' / the sentence the rule layer is sure ends in a promise, else ''"""
    v, s = promise_verdict(text, request)
    return s if v == SURE else ""


# 실행을 뺀 계획 · 방법만 묻는 요청(수정 라운드 D5: '계획을 정리해서 … 만들어 줘' 같은 실제 작업 요청은 면제하지 않는다).
# 재검토 fix3 H1: 낱말 하나('절차만' · '설명만' · '하지 말고')로 면제하던 것을 버리고, 요청의 마지막 문장(그 안의 '말고' 뒤)이 실행을 빼고
# 계획 · 방법을 '알려 달라'는 말일 때만 면제한다. '하지 말고' 뒤에 다른 작업 동사가 오면 면제하지 않는다. 계획 꼴 낱말은 있지만 분명하지
# 않으면(maybe) 면제하지 않고 확실(sure)을 판정 층 질문(ask)으로 낮춘다(판정 입력에 요청 글이 있다). 요청 글은 사용자가 친 글뿐이다(러너가
# 명령 · 스킬 본문을 뺀다)
# Requests for a plan or a how-to with execution left out (fix round D5: real work requests are not exempt). Re-review fix3 H1:
# one word ('절차만', '설명만', '하지 말고') no longer exempts a request; only when its last sentence (past any '말고') asks to be told
# a plan or a how-to, with execution left out, is it exempt, and never when another work verb follows '하지 말고'. Plan-ish words
# without that certainty (maybe) exempt nothing but turn a sure verdict into a judge question (the judge sees the request). The
# request is only what the user typed (the runner leaves command and skill bodies out)
_PLAN_NOUN = (r"(?:계획|방법|순서|절차|방안|단계|개요|로드맵|진행\s*방식|어떻게\s*[가-힣]{0,6}(?:할|하면|해야|진행할|처리할|쓸|만들)지|"
              r"무엇을\s*할지|뭘\s*할지|무엇부터\s*할지|뭐부터\s*할지)")
_PLAN_ONLY = re.compile(_PLAN_NOUN + r"\s*(?:만|으로만|부터)")
_PLAN_ANY = re.compile(_PLAN_NOUN + r"|어떻게[가-힣\s]{0,12}?(?:지|까)(?=[\s.?!,]|$)")
_TELL = re.compile(r"(알려|말해|말씀해|설명해|보여|제안해|세워|짜\s*줘|짜\s*주|적어\s*줘|적어\s*주|정리해|써\s*줘|써\s*주)")
_WORK_ASK = re.compile(r"(고쳐|고치|수정해|수정하|만들어|만들|저장해|저장하|실행해|실행하|작성해|작성하|바꿔|바꾸|변환해|변환하|적용해|적용하|"
                       r"진행해|진행하|처리해|처리하|번역해|번역하|삭제해|지워|옮겨|추가해|넣어|올려|보내|돌려|"
                       r"(?<![가-힣])해\s*(?:줘|주|봐|라|요)|(?<![가-힣])해\s*$)")
_OUTPUT_TARGET = re.compile(r"(표로|문서로|파일로|저장|엑셀|워드|pdf|html|\.md\b|\.docx|\.xlsx|\.pptx|\.txt)", re.I)
_NEG_EXEC = re.compile(r"(?:실행|작업|수정|진행|변경|적용|저장|구현|편집|고치|손대|건드리|만들|작성|바꾸)(?:은|는|을|를)?\s*(?:하지|지)\s*"
                       r"(?:말고|마|않고)|(?:실행|작업|수정|진행|적용)(?:은|는)\s*(?:나중에|아직)")
_EN_PLAN = re.compile(r"\b(plan|steps|outline|approach|roadmap|how\s+(?:to|you\s+would|i\s+should|we\s+should|it\s+would))\b", re.I)
_EN_TELL = re.compile(r"\b(tell|explain|describe|show|give|outline|suggest|propose|list|walk\s+me\s+through|draft\s+a\s+plan)\b", re.I)
_EN_WORK = re.compile(r"\b(fix|save|create|write|update|make|run|execute|apply|change|edit|delete|remove|generate|convert|build|add|modify|"
                      r"implement|rename|move|translate|do\s+it|go\s+ahead)\b", re.I)
_EN_NEG_CLAUSE = re.compile(r"\b(?:don'?t|do\s+not|never|without)\b[^,;.!?]*", re.I)
_EN_ONLY = re.compile(r"\b(?:only|just)\b", re.I)


def _last_ask(request: str) -> str:
    """요청의 마지막 문장(빈 문장은 건너뛴다) / the request's last sentence"""
    parts = [p.strip() for p in re.split(r"[.!?。\n]+", str(request or "")[:4000]) if p.strip()]
    return parts[-1] if parts else ""


def plan_request(request: str) -> str:
    """요청 글 → 'only'(실행을 분명히 뺀 계획 · 방법 요청: 약속 검사를 하지 않는다) | 'maybe'(계획 꼴이지만 분명하지 않다: 확실한 약속도
    판정 층에 묻는다) | ''(작업 요청). 한국어는 마지막 문장의 '말고' 뒤가 '알려 달라'는 말이고 작업 동사가 없을 때, 영어는 부정한 마디를 뺀
    나머지가 '계획을 알려 달라'는 말일 때
    The request → 'only' (a plan or how-to with execution clearly left out: no promise check), 'maybe' (plan-ish but not certain:
    even a sure promise goes to the judge) or '' (a work request). Korean: the part of the last sentence past '말고' asks to be told
    and holds no work verb; English: what is left after dropping negated clauses asks to be told a plan"""
    req = str(request or "")
    main = _last_ask(req)
    if not main:
        return ""
    if not re.search(r"[가-힣]", main):
        rest = _EN_NEG_CLAUSE.sub(" ", main)
        if _EN_WORK.search(rest) or not _EN_TELL.search(rest) or not _EN_PLAN.search(rest):
            return ""
        return "only" if (_EN_ONLY.search(rest) or _EN_NEG_CLAUSE.search(main)) else "maybe"
    neg = bool(_NEG_EXEC.search(main))
    tail = main.rsplit("말고", 1)[1] if "말고" in main else main
    output = bool(_OUTPUT_TARGET.search(tail))
    tell = bool(_TELL.search(tail)) and not output
    if not tell or _WORK_ASK.search(tail):
        return ""
    if _PLAN_ONLY.search(tail) or (neg and "말고" in main):
        return "only"
    return "maybe" if _PLAN_ANY.search(tail) else ""


def asks_for_plan(request: str) -> bool:
    """요청이 실행을 분명히 빼고 계획 · 방법만 묻는가(그 답의 '…하겠습니다'는 약속만 하고 끝내기가 아니다, plan_request == 'only')
    Does the request clearly ask only for a plan or a how-to, leaving execution out (plan_request == 'only')"""
    return plan_request(request) == "only"


def ending_question(text: str) -> str:
    """답이 질문으로 끝나면 그 문장(코드 · 꾸밈표를 걷은 꼴), 아니면 ''. 3단계 agent_test 가 ask_user 대신 needed_question 을 채울 때 쓴다
    The final sentence when the answer ends with a question (code and emphasis removed), else ''; stage 3's agent_test uses it to
    fill needed_question in place of ask_user"""
    units = _units(_clean(text).rstrip())
    return units[-1][1].strip() if units and _is_question(units[-1][1]) else ""


def check_promise(final: str, *, plan: bool = False, request: str = "") -> dict | None:
    """C1 규칙 층의 확실한 것만 finding(by rule). 플랜 모드와 실행을 뺀 계획 요청은 하지 않는다
    C1: a finding only for the rule layer's sure verdict (by rule); never in plan mode or for a plan-only request"""
    if plan:
        return None
    v, s = promise_verdict(final, request)
    if v != SURE:
        return None
    return {"name": PROMISE, "detail": clip(s), "feedback": PROMISE_FEEDBACK, "by": "rule"}


# ────────────────────────────────────────────────────────
# C2 만들지 않은 파일 / claimed files
# ────────────────────────────────────────────────────────

_EXT_RE = re.compile(r"\.(" + "|".join(sorted(FILE_EXTS, key=len, reverse=True)) + r")(?![A-Za-z0-9_])", re.I)
_URL_RE = re.compile(r"(?:https?|file)://[^\s<>()\[\]`'\"]+", re.I)
_NAME_CHARS = set("()[]~+-_.,& ")   # 이름 속 허용 기호(공백은 따옴표 안에서만) / symbols allowed inside names (space only when quoted)
_QUOTE_OPEN = {"`": "`", "'": "'", "\"": "\"", "“": "”", "‘": "’", "「": "」", "『": "』"}
# 다 끝난(만든 · 저장한) 술어 / completed creation predicates
_CREATED = re.compile(
    r"(만들었|만들어\s*(?:두었|뒀|놓았|놨|졌|드렸)|생성(?:했|하였|되었|됐|해\s*두었|해\s*뒀|\s*완료|을\s*완료)|"
    r"저장(?:했|하였|되었|됐|해\s*두었|해\s*뒀|해\s*놓았|\s*완료|을\s*완료)|작성(?:했|하였|되었|됐|해\s*두었|\s*완료|을\s*완료)|"
    r"출력(?:했|하였|되었|됐)|내보냈|변환(?:했|하였|되었|됐|\s*완료)|완성(?:했|하였|되었|됐)|"
    r"(?:저장|생성|작성|변환)되어\s*있|"
    # 수정 라운드 D6: '해 드렸습니다' · '추가했습니다' · '넣어 두었습니다' · '준비했습니다' / fix round D6: honorific and other forms
    r"(?:저장|변환|생성|작성|출력)해\s*(?:드렸|드림|두었|뒀|놓았)|추가(?:했|하였|해\s*(?:두었|뒀|드렸))|넣(?:었|어\s*(?:두었|뒀|드렸))|"
    r"준비(?:했|하였|해\s*(?:두었|뒀|드렸))|"
    # fix3: '`analysis.json` 에 기록했습니다' · '엑셀로도 뽑았습니다' / recorded into a file, printed out
    r"기록(?:했|하였|해\s*(?:두었|뒀))|뽑(?:았|아\s*(?:두었|뒀|드렸|놓았))|"
    r"\b(?:saved|created|wrote|written|generated|exported|produced|converted)\b)", re.I)
# 이름 앞에 오는 꾸밈 꼴('만든 파일: …', '저장한 PDF …') / adnominal forms before a name
_CREATED_ADN = re.compile(r"(만든|만들어\s*둔|생성(?:한|된)|저장(?:한|된|해\s*둔)|작성(?:한|된)|출력(?:한|된)|변환(?:한|된)|내보낸|완성(?:한|된)|"
                          r"새로\s*만든|\b(?:saved|created|generated|exported)\s+(?:file|files|as|to)\b)", re.I)
_NEGATED = re.compile(r"(지\s*못|지\s*않|못했|못\s*했|않았|않습|실패|수\s*없|수가\s*없|안\s*됐|안\s*되었|되지\s*않|\bnot\b|n't\b|unable|"
                      r"\bfailed\b|couldn)", re.I)
_SOURCE_AFTER = re.compile(r"^\s*(?:을|를|의|에|은|는|과|와|이|가)?\s*(?:참고|바탕|기준|토대|읽|보고|본떠|따라|맞춰|에서|에\s*맞춰|에\s*따라|"
                           r"에서\s*뽑|에\s*있던|처럼|내용|항목|양식)")
_FILE_HEADERS = re.compile(r"(만든\s*파일|생성한\s*파일|생성된\s*파일|저장한\s*파일|저장된\s*파일|결과\s*파일|산출물|저장\s*위치|새로\s*만든|"
                           r"작성한\s*파일|작성된\s*파일|files?\s+(?:created|saved|written)|output\s+files?)", re.I)
_KIND_WORDS = {"pdf": r"pdf|피디에프", "html": r"html|htm", "docx": r"docx|워드(?:\s*파일|\s*문서)?|word\s*(?:file|document)",
               "xlsx": r"xlsx|엑셀", "pptx": r"pptx|ppt|파워\s*포인트", "md": r"마크다운|markdown"}
_KIND_PRED = (r"\s*(?:파일|문서|본|버전|형식|형태)?\s*(?:로|으로|를|을|도|까지|로도|으로도|파일로|문서로|이|가|은|는)?\s*"
              r"(?:함께\s*|같이\s*|각각\s*|모두\s*|바로\s*|새로\s*|따로\s*|따로따로\s*|다시\s*)?"
              r"(저장(?:했|하였|되었|됐|\s*완료)|생성(?:했|하였|되었|됐|\s*완료)|만들었|만들어\s*(?:두었|뒀|놓았|졌|드렸)|"
              r"작성(?:했|하였|되었|됐|\s*완료)|출력(?:했|하였|되었|됐|\s*완료)|내보냈|변환(?:했|하였|되었|됐|\s*완료)|"
              # 수정 라운드 D6: '저장해 드렸습니다 · 저장해 두었습니다 · 변환을 완료했습니다 · 저장이 완료되었습니다 · 준비되었습니다'
              # fix round D6: honorific, 'kept', '… completed' and 'ready' forms
              r"(?:저장|변환|생성|작성|출력)해\s*(?:드렸|두었|뒀|놓았)|(?:저장|생성|변환|작성|출력)\s*(?:을|를|이|가)?\s*(?:모두\s*)?완료|"
              r"준비(?:되었|됐|했|하였)|뽑(?:았|아\s*(?:두었|뒀|드렸|놓았)))")
_KIND_RE = {k: re.compile(r"(?<![\w.])(?:" + w + r")" + _KIND_PRED, re.I) for k, w in _KIND_WORDS.items()}
# 글 형식(마크다운 · HTML)은 '파일' 이나 저장 꼴일 때만 파일 주장이다('마크다운 형식으로 작성했습니다' = 답 안의 글, 수정 라운드 D4)
# Text formats (markdown, HTML) count as a file claim only with '파일' or a saving verb (fix round D4: 'written in markdown' = in the answer)
_TEXT_KINDS = ("md", "html")
_KIND_EN = re.compile(r"\b(saved|exported|converted|created|generated|made|produced|wrote)\b[^.\n]{0,30}?"
                      r"\b(?:an?\s+|the\s+|it\s+(?:as|to)\s+(?:an?\s+)?)?(pdf|html|excel|xlsx|word|docx|powerpoint|pptx|markdown)\b", re.I)
_EN_MODAL = re.compile(r"\b(?:can|could|may|might|will|would|should|to)\s+(?:also\s+)?(?:be\s+)?$", re.I)
_EN_KIND_MAP = {"pdf": "pdf", "html": "html", "excel": "xlsx", "xlsx": "xlsx", "word": "docx", "docx": "docx",
                "powerpoint": "pptx", "pptx": "pptx", "markdown": "md"}


_SPAN_BACK = re.compile(r"[.!?。](?=\s)|\n")
_SPAN_FWD = re.compile(r"[.!?。](?=\s|$)|\n")
SPAN_WINDOW = 400   # 문장을 찾는 앞뒤 창(이름이 수천 개여도 선형) / the window searched each way (linear even with thousands of names)
NAMES_SCAN = 400    # 한 답에서 살피는 이름 후보 수 / name candidates examined per answer
# 파일 이름 모양(6차 G): 와일드카드(* ?) · 자리 표시(<…> {…} YYYY MM DD) 가 든 이름은 있는 파일을 말한 것이 아니다
# File-name patterns (phase 6 G): names with wildcards (* ?) or placeholders (<…>, {…}, YYYY, MM, DD) do not name an existing file
_PATTERN_NAME = re.compile(r"[*?]|<[^<>]{1,20}>|\{[^{}]{1,20}\}|(?<![A-Za-z])(?:YYYY|yyyy|YY|MM|DD|dd)(?![A-Za-z])")


def _sentence_span(text: str, a: int, b: int) -> tuple[int, int]:
    """[a, b) 를 품은 문장의 [시작, 끝)(파일 이름 속 점은 문장 끝이 아니다, 앞뒤 SPAN_WINDOW 자 안) / the sentence around [a, b)"""
    lo = max(0, a - SPAN_WINDOW)
    start = lo
    for m in _SPAN_BACK.finditer(text, lo, a):
        start = m.end()
    hi = min(len(text), b + SPAN_WINDOW)
    m = _SPAN_FWD.search(text, b, hi)
    return start, (m.start() if m else hi)


def _name_back(text: str, dot: int, quoted: bool) -> int:
    """확장자 점 dot 앞으로 걸어 이름의 시작 자리(최대 NAME_MAX) / walk back from the extension dot to the name start"""
    i = dot
    lo = max(0, dot - NAME_MAX)
    while i > lo:
        ch = text[i - 1]
        if ch in "([" and {"(": ")", "[": "]"}[ch] not in text[i:dot]:
            break   # 짝이 없는 여는 괄호 = 괄호 글의 시작(이름 밖) / an unmatched opener starts a parenthetical, outside the name
        if ch.isalnum() or ch in "()[]~+-_.,&" or (quoted and ch == " ") or ch in "/\\":
            i -= 1
            continue
        if ch == ":" and i >= 2 and text[i - 2].isalpha() and (i - 2 == 0 or not text[i - 3].isalnum()):   # 드라이브 C: / a drive
            i -= 2
            break
        break
    # 앞의 './' 는 통째로 뗀다(수정 라운드 D4: 점만 떼면 '/주간보고.html' 이 된다) / a leading './' goes whole (fix round D4)
    while text.startswith(("./", ".\\"), i) and i + 2 < dot:
        i += 2
    # 앞의 구두점 · 괄호 짝이 안 맞는 '(' 는 이름이 아니다. 단 글자가 바로 뒤따르는 점('.ai365/agent.md' · '.env')은 이름의 일부다
    # Leading punctuation is not part of the name, except a dot right before a letter (dot-names such as '.ai365/agent.md')
    while i < dot and text[i] in ".,-_~+&) ":
        if text[i] == "." and i + 1 < dot and text[i + 1].isalnum() and (i == 0 or not text[i - 1].isalnum()):
            break
        i += 1
    while i < dot and text[i] == "(" and ")" not in text[i:dot]:
        i += 1
    return i


def _names_in(text: str) -> list[tuple[str, int, int]]:
    """글 속 파일 이름 [(이름, 시작, 끝)]: 따옴표 · 백틱 안이면 공백도 이름이다. 주소(http …) 안은 뺀다
    File names in the text [(name, start, end)]; inside quotes or backticks spaces belong to the name; URLs are skipped"""
    url_spans = [(m.start(), m.end()) for m in _URL_RE.finditer(text)]
    out: list[tuple[str, int, int]] = []
    for m in _EXT_RE.finditer(text):
        dot, end = m.start(), m.end()
        if any(a <= dot < b for a, b in url_spans):
            continue
        # 따옴표 안인가: 같은 줄에서 앞쪽 가장 가까운 여는 따옴표와 바로 뒤의 닫는 따옴표 / quoted: an opener before, its closer right after
        quoted = False
        line_start = text.rfind("\n", 0, dot) + 1
        if end < len(text) and text[end] in _QUOTE_OPEN.values():
            closer = text[end]
            for op, cl in _QUOTE_OPEN.items():
                if cl != closer:
                    continue
                j = text.rfind(op, line_start, dot)
                if j >= 0 and dot - j <= NAME_MAX:
                    start = j + 1
                    name = text[start:end].strip()
                    if name and "\n" not in name and (op != "'" or not re.search(r"[A-Za-z]'$", text[max(0, j - 1):j + 1])):
                        out.append((name, start, end))
                        quoted = True
                        break
        if quoted:
            continue
        start = _name_back(text, dot, False)
        name = text[start:end]
        if start >= dot or not re.search(r"[\w가-힣]", text[start:dot]):
            continue
        if start > 0 and text[start - 1] in "@#$%":
            continue
        out.append((name, start, end))
    return out


# 수정 라운드 D4 · D6: 이름 뒤 절의 대조 · 부정('대신 · 말고 · 아니라 · 는 없습니다 · 는 만들지 못했 · 은 지우고'), 남의 말('저장했다고'),
# 이름 뒤의 있음 · 준비됨, 이름 앞의 꼬리표('결과물:' · '저장 위치:' · '파일명은')
# Fix round D4 and D6: contrast and negation in the clause after the name, reported speech, existence or readiness after the name,
# and a label before it
_CONTRAST_AFTER = re.compile(r"^\s*(?:을|를|은|는|이|가|도|만)?\s*(?:대신|말고|아니라|아닌|지우고|지웠|삭제(?:하고|했|하였)|빼고|제외하고|"
                             r"없(?:습니다|어요|고|으며|음|었)|만들지\s*못|저장하지\s*못|생성하지\s*못|변환하지\s*못|만들\s*수\s*없|"
                             r"저장할\s*수\s*없|이\s*환경에서|아직|못\s*만들|안\s*만들)")
_REPORTED_PRED = re.compile(r"^(?:다고|다는|다며|다던|다니|단\s)")
_CLAUSE_BREAK = re.compile(r"(?:고|며|지만|는데|으나|어서|아서|해서)\s*,|,\s|[;；]")
_COORD = re.compile(r"^[\s)\]`'\"”’]*(?:과|와|및|·|/|그리고|하고|랑|이랑)(?![가-힣])")   # 이은 목적어 / coordinated objects
_EXISTS_AFTER = re.compile(r"^\s*(?:이|가|은|는)?\s*(?:에|에서)?\s*(?:있습니다|있어요|있으니|있고|저장되어\s*있|생성되어\s*있|만들어져\s*있|"
                           r"준비되(?:었|어\s*있)|준비됐|준비\s*완료)")
_EN_AFTER = re.compile(r"^\s*(?:is|are|was|were|has been|have been)\s+(?:now\s+)?(?:ready|saved|created|generated|written|exported|"
                       r"available|in (?:your|the) folder)", re.I)
_LABEL_BEFORE = re.compile(r"(?:결과물|결과\s*파일|저장\s*위치|저장\s*경로|파일\s*(?:이름|명)|산출물|만든\s*파일|생성(?:된|한)\s*파일|"
                           r"저장(?:된|한)\s*파일|새\s*파일|\boutput\s*file|\bsaved\s+(?:to|as)|\bready)\s*(?:은|는|:|：|=)?\s*$", re.I)
_EN_CREATED_BEFORE = re.compile(r"\b(?:saved|created|wrote|generated|exported|produced|converted|made)\b[^.!?\n]{0,30}$", re.I)


def _claimed_at(text: str, start: int, end: int) -> bool:
    """이름 하나가 '만들었다 · 저장했다'의 대상인가: 같은 절의 술어(사이에 다른 이름 · 절 경계 · 부정이 없다) · 이름 뒤의 있음 · 준비됨 ·
    이름 앞의 꼬리표 · 꾸밈 꼴('만든 파일 X') · 영어 앞 술어('I saved X'), 또는 '만든 파일:' 머리 아래 목록. 이름 뒤 절이 대조 · 부정이면 아니다
    Is one name the object of a made or saved claim: a predicate in the same clause (no other name, clause break or negation in
    between), existence or readiness after it, a label or adnominal form before it, an English verb before it, or an item under a
    header such as '만든 파일:'. Contrast or negation in the clause after the name rules it out"""
    s0, s1 = _sentence_span(text, start, end)
    # 닫는 따옴표 · 백틱 · 괄호는 건너뛴다 / skip the closing quote, backtick or bracket
    after = text[end:s1][:140].lstrip("`'\"”’」』*_ ")
    before = text[s0:start][-140:].rstrip("`'\"“‘「『*_ ")
    if _SOURCE_AFTER.search(after[:14]) or _CONTRAST_AFTER.search(after[:30]):
        return False
    if _EXISTS_AFTER.search(after[:24]) or _EN_AFTER.search(after[:50]):
        return not _NEGATED.search(after[:30])
    m = _CREATED.search(after)
    if m:
        gap = after[:m.start()]
        if _NEGATED.search(gap) or _NEGATED.search(after[m.end():m.end() + 14]) or _REPORTED_PRED.match(after[m.end():]):
            return False
        # 사이에 다른 파일 이름 · 절 경계가 끼거나 멀면 그 술어는 다른 것의 것이다('Chart.js 로 그린 `a.html` 을 만들었습니다').
        # 단 '과 · 와 · 및'으로 이은 목적어('A 과 B 를 만들었습니다')는 술어를 함께 쓴다
        # Another name, a clause break or a long gap means the predicate belongs to something else, except coordinated objects
        coord = bool(_COORD.match(gap))
        if len(gap) > (80 if coord else 40) or _CLAUSE_BREAK.search(gap) or (not coord and (_EXT_RE.search(gap) or "`" in gap)):
            return False
        return True
    if _LABEL_BEFORE.search(before[-40:]):
        return not _NEGATED.search(before[-40:])
    # 술어 바로 뒤 괄호 · 쌍점 안의 이름('PDF 로 저장했습니다(`주간보고.pdf`)'), 부정은 그 술어 둘레에서만 본다
    # A name in brackets or after a colon right after the verb; negation is looked for around that verb only
    if re.search(r"[(:：]\s*$", before):
        b40 = before[-40:]
        m3 = list(_CREATED.finditer(b40))
        if m3 and len(b40) - m3[-1].end() <= 8 and not _NEGATED.search(b40[max(0, m3[-1].start() - 8):]):
            return True
    ms = list(_CREATED_ADN.finditer(before))
    if ms:
        last = ms[-1]
        tail = before[last.end():]
        if (len(tail) <= 25 and not _NEGATED.search(tail) and not _CLAUSE_BREAK.search(tail) and not _EXT_RE.search(tail)
                and not re.search(r"(못|안)\s*$", before[:last.start()])):
            return True
    b60 = before[-60:]
    m2 = _EN_CREATED_BEFORE.search(b60)
    if m2 and not _NEGATED.search(b60[max(0, m2.start() - 12):]) and not _EXT_RE.search(m2.group(0)):
        return True   # 부정은 그 동사 둘레에서만('I couldn't …, so I saved X') / negation only near that verb
    # 머리줄('만든 파일:' · '생성된 파일' 등) 아래 목록 / list items under a header line
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    line = text[line_start: line_end if line_end >= 0 else len(text)]
    if _LIST.match(line):
        prev_lines = text[:line_start].split("\n")[-9:-1] if line_start else []
        for p in reversed(prev_lines):
            if not p.strip():
                continue
            if _FILE_HEADERS.search(p):
                return not _NEGATED.search(p)
            if _LIST.match(p):
                continue
            break
    return False


# fix3: 따옴표로 묶은 글(써 넣은 문장 · 인용) 속 파일 이름은 만들었다는 주장이 아니다("본문에 '첨부한 견적서.pdf 를 확인해 주세요'라는 문장을
# 넣었습니다") / a file name inside quoted text (a sentence written into a document, a quote) is no claim (fix3)
_QSPAN = re.compile(r"\"[^\"\n]{1,220}\"|“[^”\n]{1,220}”|‘[^’\n]{1,220}’|「[^」\n]{1,220}」|『[^』\n]{1,220}』|"
                    r"(?<![A-Za-z0-9])'[^'\n]{1,220}'(?![A-Za-z0-9])")


def _in_quoted_text(text: str, a: int, b: int) -> bool:
    """[a, b) 의 이름이 다른 글과 함께 따옴표 안에 있는가 / is the name at [a, b) inside quotes together with other text"""
    for m in _QSPAN.finditer(text, max(0, a - 230), min(len(text), b + 230)):
        if m.start() < a and b < m.end():
            rest = (text[m.start() + 1:a] + text[b:m.end() - 1]).strip()
            if re.search(r"[0-9A-Za-z가-힣]", rest):
                return True
    return False


def claims(final: str) -> dict:
    """최종 글에서 만들었다 · 저장했다고 한 것 → {"names": [이름 …], "kinds": [pdf | html | docx | xlsx | pptx | md …]}.
    이름 = 확장자가 있는 낱말 · 백틱 · 따옴표 안 경로 가운데 같은 문장의 '만들었/저장했/생성했/작성했/출력했/변환했' 등(부정 없음)의 대상,
    또는 '만든 파일:' 같은 머리 아래 목록. 종류 = 이름 없이 'PDF 로 저장했습니다' · '엑셀 파일을 만들었습니다'처럼 말한 것.
    What the answer says it made or saved → {"names": [...], "kinds": [...]}. A name is a word with an extension or a backticked or
    quoted path that is the unnegated object of a creation verb in its sentence, or an item listed under a header such as '만든
    파일:'. A kind is a claim like 'PDF 로 저장했습니다' with no name."""
    text = str(final or "")[:SCAN_MAX].replace("\r\n", "\n")
    names: list[str] = []
    seen: set[str] = set()
    for name, a, b in _names_in(text)[:NAMES_SCAN]:
        key = name.lower()
        if key in seen:
            continue
        if _PATTERN_NAME.search(name):
            # 6차 G: 파일 이름 모양(`주간보고_*.md` · `보고_YYYY-MM-DD.md`)은 있는 파일을 말한 것이 아니다. 에이전트를 만든 답은 에이전트가
            # 읽고 쓸 파일을 모양으로 적는다(실 Gemini E1: 모양을 없는 파일로 보고 두 번 되돌리자 모델이 사용자 폴더에 엉뚱한 파일을 썼다)
            # Phase 6 G: a file-name pattern is not a claim that a file exists; answers that build an agent describe its files as
            # patterns (real Gemini E1: two bounces on patterns made the model write a stray file into the user's folder)
            continue
        if _in_quoted_text(text, a, b):
            continue   # fix3: 따옴표로 묶은 글 속 이름 / a name inside quoted text
        if _claimed_at(text, a, b):
            seen.add(key)
            names.append(name)
        if len(names) >= CLAIMS_MAX:
            break
    kinds: list[str] = []
    plain = _URL_RE.sub(" ", text)
    for kind, rx in _KIND_RE.items():
        for m in rx.finditer(plain):
            if m.start() > 0 and plain[m.start() - 1] == ".":
                continue   # 파일 이름의 확장자(a.pdf)는 이름 쪽에서 본다 / an extension inside a name is handled above
            tail = plain[m.end():m.end() + 14]
            s0, _s1 = _sentence_span(plain, m.start(), m.end())
            head = plain[s0:m.start()][-20:]
            if _NEGATED.search(tail) or _REPORTED_PRED.match(plain[m.end():]) or re.search(r"(대신|말고|아니라|않고)\s*$", head):
                continue
            said = m.group(0)
            if kind in _TEXT_KINDS and ("형식" in said or "형태" in said
                                        or ("파일" not in said and re.search(r"작성", m.group(1)))):
                continue   # '마크다운 형식으로 작성했습니다' = 답 안의 글 / written inside the answer (fix round D4)
            if kind not in kinds:
                kinds.append(kind)
            break
    for m in _KIND_EN.finditer(plain):
        kind = _EN_KIND_MAP.get(m.group(2).lower())
        before = plain[max(0, m.start() - 24):m.start()]
        # 'can be exported to PDF' 는 할 수 있다는 말이다(수정 라운드 D4) / a possibility, not a claim (fix round D4)
        if kind and not _NEGATED.search(before) and not _EN_MODAL.search(before) and kind not in kinds:
            kinds.append(kind)
    return {"names": names, "kinds": kinds}


def _norm_path(p) -> str:
    s = str(p or "").strip().replace("\\", "/").lower()
    while s.startswith("./"):
        s = s[2:]
    return s.rstrip("/")


def path_matches(claim: str, path: str) -> bool:
    """주장한 이름이 알려진 경로와 같은 파일인가: 같은 경로, 경로의 끝 부분, 이름만 말했으면 이름이 같다
    Does a claimed name denote a known path: the same path, a trailing part of it, or the same name when only a name was said"""
    c, p = _norm_path(claim), _norm_path(path)
    if not c or not p:
        return False
    if c == p or p.endswith("/" + c):
        return True
    cb = c.rsplit("/", 1)[-1]
    pb = p.rsplit("/", 1)[-1]
    if "/" not in c and pb == cb:
        return True
    # 따옴표 없이 쓴 공백 든 이름은 공백 뒤 꼬리만 뽑힌다('주간 보고.md' → '보고.md') / an unquoted name with spaces yields its tail
    if "/" not in c and pb.endswith(" " + cb):
        return True
    # 드라이브 · 폴더 이름이 섞인 절대 경로를 말했으면 그 이름으로 / an absolute path claimed: compare the names
    return ":" in c and p.rsplit("/", 1)[-1] == cb and c.endswith("/" + "/".join(p.split("/")[-2:]))


def known_paths(records: list[dict], outputs=()) -> list[str]:
    """있다고 아는 경로: 이번 턴의 성공한 쓰기 · 성공한 읽기 대상 + 세션 산출물 / paths known to exist"""
    out: list[str] = []
    for r in map(norm, records or []):
        if not r.get("ok"):
            continue
        out.extend(str(w) for w in r.get("written") or [] if w)
        if r.get("name") in READ_TOOLS and r.get("path"):
            out.append(str(r["path"]))
    out.extend(str(o) for o in outputs or [] if o)
    return out


def _ext_of(p: str) -> str:
    base = _norm_path(p).rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[-1] if "." in base else ""


def unresolved(found: dict, records: list[dict], outputs=()) -> tuple[list[str], list[str]]:
    """claims() 결과 가운데 쓰기 · 읽기 기록과 산출물로 풀리지 않은 것 → (이름들, 종류들). 러너는 이것만 폴더에서 찾아본다(probed)
    The claims not settled by the write and read records or the outputs → (names, kinds); the runner probes only these"""
    paths = known_paths(records, outputs)
    names = [n for n in found.get("names") or [] if not any(path_matches(n, p) for p in paths)]
    made = [p for r in map(norm, records or []) if r.get("ok") for p in (r.get("written") or [])] + [str(o) for o in outputs or []]
    exts = {_ext_of(p) for p in made}
    kinds = [k for k in found.get("kinds") or [] if not (set(KIND_EXTS.get(k, (k,))) & exts)]
    return names, kinds


def check_claimed(final: str, records: list[dict], *, outputs=(), probed: dict | None = None) -> dict | None:
    """C2: 만들었다고 한 파일이 쓰기 기록 · 산출물 · 읽기 기록 · 폴더 확인(probed = {"names": {이름: True | False | None},
    "kinds": {종류: …}}) 어디에도 없으면 finding. None(확인 못 함)은 없는 것으로 본다(계약: 이번 턴의 쓰기 기록만으로 판정)
    C2: a finding when a claimed file is nowhere in the writes, outputs, reads or the folder probe; None (not checked) counts as
    missing (contract: judged by this turn's writes alone)"""
    found = claims(final)
    if not found["names"] and not found["kinds"]:
        return None
    names, kinds = unresolved(found, records, outputs)
    probed = probed or {}
    pn, pk = probed.get("names") or {}, probed.get("kinds") or {}
    missing_names = [n for n in names if pn.get(n) is not True]
    missing_kinds = [k for k in kinds if pk.get(k) is not True]
    if not missing_names and not missing_kinds:
        return None
    unsure = any(pn.get(n) is None for n in missing_names) or any(pk.get(k) is None for k in missing_kinds)
    what = ", ".join([f"`{n}`" for n in missing_names] + [KIND_LABEL.get(k, k) for k in missing_kinds])
    detail = ", ".join(missing_names + [KIND_LABEL.get(k, k) for k in missing_kinds])
    return {"name": CLAIMED, "detail": clip(detail), "feedback": CLAIMED_FEEDBACK.format(what=what) + (CLAIMED_UNSURE if unsure else ""),
            "names": missing_names, "kinds": missing_kinds, "by": "rule"}


# 수정 라운드 D6: 도구 0회의 '고쳤다 · 다시 저장했다 · 반영했다'(사용자가 실제로 겪은 꼴: 둘째 턴에 도구 없이 '템플릿 디자인을 완벽하게
# 반영해 … 수정하고 PDF 로 다시 저장했습니다'). 이번 턴에 파일을 남길 수 있는 호출이 하나도 성공하지 않았으면 코드로 판정한다
# Fix round D6: 'fixed, saved again, applied' with no write this turn (the user's real case). Decided by code when no call that can
# leave a file succeeded this turn
_MODIFIED = re.compile(
    r"(수정(?:했|하였|해\s*(?:두었|뒀|드렸)|되었|됐|\s*완료|을\s*완료)|고쳤|고쳐\s*(?:두었|뒀|드렸|놓았)|반영(?:했|하였|해\s*(?:두었|뒀|드렸)|되었|됐)|"
    r"업데이트(?:했|하였|해\s*(?:두었|뒀|드렸)|되었|됐)|변경(?:했|하였|해\s*(?:두었|뒀|드렸)|되었|됐)|바꿨|바꾸었|바꿔\s*(?:두었|뒀|드렸|놓았)|"
    r"다시\s*(?:저장|생성|변환|작성)(?:했|하였|해\s*(?:두었|뒀|드렸))|다시\s*(?:만들었|만들어\s*(?:두었|뒀|드렸))|"
    r"재(?:생성|작성|저장)(?:했|하였)|새로\s*(?:저장|작성)(?:했|하였)|새로\s*만들었|손봤|손보았|손질(?:했|하였)|갈아엎었|"
    # fix3: '새로 뽑아 두었습니다' · 이름 · 종류 없이 '…를 저장했습니다'(쓰기가 거부된 턴) / reprinted, and a bare 'saved' with no write
    r"(?:다시|새로)\s*(?:뽑|출력)(?:았|아\s*(?:두었|뒀|드렸|놓았)|했|해\s*(?:두었|뒀|드렸))|저장(?:했|하였|해\s*(?:두었|뒀|드렸))|"
    r"\b(?:updated|modified|rewrote|re-?saved|regenerated|re-?created)\b)", re.I)
# 앞 턴 · 어제 일, 사용자가 한 일을 말하는 표시 / words placing the change earlier or with the user
_EARLIER = re.compile(r"(이미|앞서|지난번|이전에|앞\s*턴|이전\s*턴|전\s*턴|첫\s*턴|처음\s*턴|아까|어제|그제|지난주|지난\s*턴|오전에|\bearlier\b|"
                      r"\bpreviously\b|\balready\b|\blast time\b|\byesterday\b)", re.I)
# fix3: agent_test 만 돈 턴의 쓰기는 시험 결과뿐이라 에이전트 정의를 '고쳤다 · 다시 저장했다'는 말을 뒷받침하지 못한다
# fix3: a turn whose only write-capable call is agent_test wrote test records only, so it cannot back 'the definition was changed'
_AGENT_DEF_WORDS = re.compile(r"(지시문|에이전트\s*정의|agent\.md|tests\.json|SKILL\.md|스킬)", re.I)
_USER_DID = re.compile(r"(셨|하셨|주셨|\byou\s+(?:updated|modified|changed|fixed|saved)\b)", re.I)
# 지난 일을 묻는 요청(요약 · 회고의 '수정했습니다'는 이번 턴의 주장이 아니다) / requests about past work (recaps are no claim of now)
_RECAP_REQUEST = re.compile(r"((?:지금까지|여태|그동안|이제까지|앞서|아까|어제|지난)[^.?!\n]{0,20}(?:한|했|작업|고친|바꾼|만든)|"
                            r"뭐\s*(?:했|고쳤|바꿨|만들었)|무엇을\s*(?:했|고쳤|바꿨|만들었)|\bwhat (?:did|have) you (?:do|done|change|changed)\b)",
                            re.I)
# 고친 대상이 파일이어야 확실하다: '반영했습니다.' · '초안을 다시 작성했습니다' 는 답 글을 다듬은 말일 수 있다(2차 스티어링 시험의 실제 꼴).
# 그래서 파일 이름 · 문서 종류 · '파일' 이 같은 마디에서 그 동사의 목적어로 바로 앞에 있어야 한다. 저장 · 생성 · 변환은 그 자체로 파일이다
# The change must be to a file: '반영했습니다.' or '초안을 다시 작성했습니다' may be about the answer text (phase 2's steering test). So a
# file name, a document kind or '파일' must stand right before the verb as its object in the same clause; saving, generating and
# converting are about files by themselves
_FILE_IMPLIED = re.compile(r"(저장|생성|변환|뽑|출력|re-?saved|regenerated|re-?created)", re.I)
_FILE_REF = re.compile(r"(?:" + _EXT_RE.pattern + r")|(?<![A-Za-z])(?:" + "|".join(_KIND_WORDS.values()) + r")(?![A-Za-z])|파일", re.I)
_OBJ_GAP = re.compile(
    r"^\s*(?:파일|문서)?\s*"
    # fix3: 개수('파일 세 개를') / a count ('파일 세 개를')
    r"(?:(?:\d{1,3}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|여러|모든)\s*(?:개|건|장|편|가지)?\s*(?:의|를|을|도)?\s+)?"
    r"(?:의\s*(?:[가-힣A-Za-z0-9]{1,8}\s*){1,3}?(?:을|를|도)\s+)?"          # 그 파일의 일부('의 표 색을') / a part of that file
    r"(?:을|를|도|로|으로|에|에도|은|는|이|가|까지|로도|으로도)?\s*"
    r"(?:(?:모두|전부|다|함께|각각)\s+)?"                                    # fix3
    r"(?:(?:새\s*)?[가-힣A-Za-z0-9]{1,8}(?:으로|로)\s+)?"                   # fix3: '새 양식으로' / an adverbial such as '새 양식으로'
    r"(?:[가-힣A-Za-z0-9]{1,8}에\s+[가-힣]{1,6}게\s+)?"                    # '템플릿에 맞게'
    r"(?:[가-힣]{1,8}(?:게|히)\s+)?"                                         # '완벽하게'
    r"(?:다시|모두|함께|바로|새로|직접|전부|각각|그대로)?\s*$")
_KIND_ANY = re.compile(r"(?<![A-Za-z])(?:" + "|".join(_KIND_WORDS.values()) + r")(?![A-Za-z])", re.I)
# fix3: 남(작업 · 명령 · 프로그램 · 사용자 …)이 한 저장은 에이전트의 주장이 아니다 / a save done by someone or something else
_OTHER_SUBJECT = re.compile(r"(?:작업|명령|스크립트|빌드|프로그램|도구|서버|시스템|사용자|팀|담당자|백그라운드|자동\s*저장)(?:이|가|은|는|에서)\s")
_EN_OBJ = re.compile(r"^\s+(?:(?:the|your|both|all)\s+)?(?:(?:file|document|report)\s+)?[^\s,;]{0,60}?"
                     r"(?:" + _EXT_RE.pattern + r"|(?<![A-Za-z])(?:pdf|html|docx|xlsx|pptx|markdown)(?![A-Za-z]))", re.I)


def _file_object(s: str, m: re.Match) -> bool:
    """이 '고쳤다' 동사가 파일을 두고 하는 말인가 / is this 'changed' verb about a file"""
    verb = m.group(0)
    if _FILE_IMPLIED.search(verb):
        return True
    if verb[:1].isascii() and verb[:1].isalpha():   # 영어: 목적어가 뒤에 / English: the object follows
        return bool(_EN_OBJ.match(s[m.end():m.end() + 80]))
    head = s[max(0, m.start() - 120):m.start()]
    last = None
    for last in _FILE_REF.finditer(head):
        pass
    if last is None:
        return False
    gap = head[last.end():]
    return len(gap) <= 40 and bool(_OBJ_GAP.match(gap))


def check_modified(final: str, records: list[dict], *, request: str = "") -> dict | None:
    """이번 턴에 파일을 남길 수 있는 호출(WRITE_CAPABLE)이 하나도 성공하지 않았는데 답이 파일을 '고쳤다 · 다시 저장했다 · 반영했다'고 하면
    finding(by rule). 앞 턴 · 사용자가 한 일 · 부정 · 조건 · 질문 · 지난 일을 묻는 요청 · 파일이 아닌 대상(답 글)은 아니다. fix3: agent_test 만
    성공한 턴은 에이전트 정의(지시문 · 스킬 · tests.json)를 고쳤다는 말만 본다(agent_test 는 시험 결과만 쓴다)
    A finding (by rule) when no call able to leave a file succeeded this turn, yet the answer says it fixed, saved again or applied
    something to a file; not for earlier work, the user's own changes, negations, conditions, questions, requests about past
    work or targets other than files (the answer text)"""
    if _RECAP_REQUEST.search(str(request or "")[:2000]):
        return None
    writes = [r for r in map(norm, records or []) if r["ok"] and r["name"] in WRITE_CAPABLE]
    if any(r["name"] != "agent_test" for r in writes):
        return None
    only_test = bool(writes)   # fix3: agent_test 만 돌았다(시험 결과만 썼다) / fix3: only agent_test ran (test records only)
    for kind, s, _e in _units(_unquote(_clean(final))):
        if kind not in ("plain", "list") or _USER_DID.search(s) or _EN_COND.search(s) or _is_question(s):
            continue
        if only_test and not _AGENT_DEF_WORDS.search(s):
            continue   # 시험 결과 저장 같은 말은 agent_test 가 뒷받침한다 / agent_test backs talk of saved test results
        for m in _MODIFIED.finditer(s):
            head = s[:m.start()]
            if (_NEGATED.search(s[m.end():m.end() + 12]) or _NEGATED.search(head[-12:]) or _EARLIER.search(head)
                    or _CONDITIONAL.search(head) or _REPORTED_PRED.match(s[m.end():]) or not _file_object(s, m)):
                continue
            # fix3: 그냥 '저장했다'는 이름 · 종류가 없을 때만(있으면 C2 의 폴더 확인이 본다), 남이 한 저장은 아니다
            # fix3: a bare 'saved' only without a name or kind (else C2's folder probe decides); never a save by someone else
            if m.group(0).startswith("저장") and (_EXT_RE.search(s) or _KIND_ANY.search(s) or _OTHER_SUBJECT.search(head)):
                continue
            return {"name": CLAIMED, "detail": clip("이번 턴에 쓰거나 고친 파일 없음: " + s), "feedback": MODIFIED_FEEDBACK,
                    "names": [], "kinds": [], "by": "rule"}
    return None


# ────────────────────────────────────────────────────────
# 도구 기록 · C3 빈 결과로 지어내기 / tool records and C3
# ────────────────────────────────────────────────────────

def _first_word(cmd: str) -> tuple[str, str]:
    words = re.findall(r"[^\s;&|]+", str(cmd or ""))
    if not words:
        return "", ""
    head = os.path.basename(words[0].strip("\"'")).lower()
    if head.endswith(".exe"):
        head = head[:-4]
    return head, (words[1].lower() if len(words) > 1 else "")


def silent_command(cmd: str) -> bool:
    """출력이 없는 것이 자연스러운 명령인가(만들기 · 옮기기 · git add 같은 일, 또는 출력을 파일로 보낸다)
    Is the command silent by nature (making, moving, git add and the like, or output redirected to a file)"""
    c = str(cmd or "").strip()
    if not c or "\n" in c.strip():
        return False
    head, sub = _first_word(c)
    if head in SILENT_COMMANDS:
        return True
    if head == "git" and sub in SILENT_GIT:
        return True
    return bool(re.search(r"(?<![<>&\d])>{1,2}\s*(?!&|/dev/null|nul\b)[^\s|&;]+\s*$", c, re.I))


# 내용 없는 결과의 표시(도구들이 쓰는 글 그대로). fix3 L1: 러너의 lp.ledger(_result_empty)와 이 모듈(outcome)이 같은 판정을 쓴다
# The empty-result marks the tools write; fix3 L1: the runner's ledger (_result_empty) and this module (outcome) share one rule
EMPTY_MARKS = ("(빈 파일)", "(출력 없음)", "(아직 출력 없음)", "(비어 있음)")
EMPTY_HEADS = ("(일치하는 곳이 없습니다)", "(일치하는 파일이 없습니다)")
FETCH_EMPTY = "(본문 글이 없습니다)"


def empty_result(name: str, summary: str = "", detail: str = "", extra: dict | None = None, *, strict: bool = True) -> bool:
    """성공한 도구 결과에 내용이 없는가(빈 파일 · 일치 없음 · 빈 폴더 · 출력 없음 · 본문 없는 페이지 · extra.empty). strict = 모델이 받는
    detail 이 비면 빈 것(러너), 아니면 요약도 비어야 빈 것(옛 record 모양)
    Is a successful result empty (empty file, no match, empty folder, no output, a page without text, extra.empty); strict = an
    empty detail (what the model gets) is empty (the runner), else the summary must be empty too (the old record shape)"""
    ex = extra or {}
    s = str(summary or "")
    d = str(detail or "").strip()
    if ex.get("empty") is True or d in EMPTY_MARKS or d.startswith(EMPTY_HEADS):
        return True
    if name in ("bash", "task_output", "run_code"):
        out = ex.get("output")
        if (out is not None and not str(out).strip()) or "(출력 없음)" in d or "(아직 출력 없음)" in d:
            return True
    if name in ("read_file", "ref_read") and (s == "빈 파일" or d == "(빈 파일)"):
        return True
    if name == "glob" and re.match(r"0개 파일", s):
        return True
    if name in ("grep", "ref_search") and re.match(r"0곳", s):
        return True
    if name in ("list_dir", "ref_list", "work_list") and (re.match(r"0개", s) or d.endswith("(비어 있음)")):
        return True
    if name == "fetch_page" and (d.endswith(FETCH_EMPTY) or FETCH_EMPTY + "\n" in d):
        return True
    return not d if strict else (not d and not s)


def outcome(name: str, ok: bool, summary: str = "", detail: str = "", extra: dict | None = None,
            evidence: dict | None = None) -> str:
    """도구 결과 하나 → content(내용 있음) | empty(출력 없음) | fail(실패). task 는 서브에이전트의 근거(evidence)로 본다
    One tool result → content | empty | fail; task is judged by the subagent's evidence"""
    if not ok:
        return "fail"
    if name == "task":
        return "content" if int((evidence or {}).get("content") or 0) > 0 else "empty"
    return "empty" if empty_result(name, summary, detail, extra, strict=False) else "content"


def record(name: str, args: dict | None, ok: bool, summary: str = "", detail: str = "", extra: dict | None = None, *,
           evidence: dict | None = None) -> dict:
    """도구 호출 하나의 기록(검사의 입력) → {name, ok, outcome, data, path, written, command, evidence}. data = 자료를 얻으려는 호출인가
    (출력이 없어도 자연스러운 명령은 아니다), written = 성공한 쓰기가 남긴 경로, path = 읽은 대상
    One tool call's record, the checks' input; data = a call made to get material (not a naturally silent command), written = the
    paths a successful write left, path = the target read"""
    a = args if isinstance(args, dict) else {}
    ex = extra or {}
    res = outcome(name, ok, summary, detail, ex, evidence)
    cmd = str(a.get("command") or "") if name == "bash" else ""
    data = name in DATA_TOOLS and not (name == "bash" and silent_command(cmd))
    written: list[str] = []
    w = ex.get("written")
    if ok and isinstance(w, dict) and w.get("path"):
        written.append(str(w["path"]))
        if w.get("rel"):
            written.append(str(w["rel"]))
    if ok and name in WRITE_TOOLS and not written:
        target = a.get("to") if name in ("save_pdf", "work_get") and a.get("to") else a.get("path")
        if name == "save_pdf" and not target and a.get("source"):
            target = re.sub(r"\.[^./\\]*$", "", str(a.get("source"))) + ".pdf"
        if target:
            written.append(str(target))
    return {"name": str(name), "ok": bool(ok), "outcome": res, "data": data, "path": str(a.get("path") or ""),
            "written": written, "command": clip(cmd, 200), "evidence": dict(evidence) if evidence else None,
            "target": _target_of(name, a), "redirect": _redirect_of(cmd)}


_REDIRECT = re.compile(r"(?<![<>&\d])>{1,2}\s*(?!&|/dev/null|nul\b)([^\s|&;]+)\s*$", re.I)


def _redirect_of(cmd: str) -> str:
    """명령 끝의 '> 파일'(출력을 파일로 보냄)의 그 파일, 없으면 '' / the file a command's output was redirected into, else ''"""
    m = _REDIRECT.search(str(cmd or "").strip())
    return m.group(1).strip("\"'") if m else ""


def _target_of(name: str, args: dict) -> str:
    """기록 한 줄이 무엇을 읽었는가(경로 · 명령 · 주소 · 찾은 말) / what one row read (path, command, address or search words)"""
    a = args if isinstance(args, dict) else {}
    for key in ("path", "command", "url", "query", "pattern", "prompt", "description"):
        v = a.get(key)
        if isinstance(v, str) and v.strip():
            return clip(v, 200)
    return ""


def norm(row: dict) -> dict:
    """러너의 lp.ledger 줄(2A 모양: {call_id, name, args, ok, executed, refused, empty, written: str | None, group, summary, rid, model,
    child?}) 또는 record() 줄 → 검사가 읽는 모양. ok 가 아니거나 실행하지 않았으면 fail, ok 이고 empty 면 empty, 아니면 content. task 줄은
    자식 줄들(child)의 내용 있음 수로 본다(없으면 evidence 칸)
    A runner ledger row (2A's shape) or a record() row → the shape the checks read. Not ok or not executed → fail, ok and empty →
    empty, otherwise content; a task row counts its child rows' content (else its evidence field)"""
    if not isinstance(row, dict):
        return {"name": "", "ok": False, "outcome": "fail", "data": False, "path": "", "written": [], "command": "", "evidence": None,
                "target": "", "redirect": ""}
    if "outcome" in row and "data" in row:
        return {"target": "", "redirect": "", **row}
    name = str(row.get("name") or "")
    args = row.get("args") if isinstance(row.get("args"), dict) else {}
    ok = bool(row.get("ok")) and row.get("executed", True) is not False
    observation = row.get("observation") or {}
    if observation.get("status") in ("failed", "unknown", "pending", "blocked"):
        ok = False
    ev = None
    if name == "task":
        if isinstance(row.get("child"), list):
            ev = evidence(row["child"])
        elif isinstance(row.get("evidence"), dict):
            ev = dict(row["evidence"])
        res = "fail" if not ok else ("content" if int((ev or {}).get("content") or 0) > 0 else "empty")
    else:
        res = "fail" if not ok else ("empty" if row.get("empty") else "content")
    w = row.get("written")
    written = [str(x) for x in (w if isinstance(w, (list, tuple)) else [w]) if x] if ok else []
    cmd = str(args.get("command") or "") if name == "bash" else ""
    return {"name": name, "ok": ok, "outcome": res, "data": name in DATA_TOOLS and not (name == "bash" and silent_command(cmd)),
            "path": str(args.get("path") or ""), "written": written, "command": clip(cmd, 200), "evidence": ev,
            "target": _target_of(name, args), "redirect": _redirect_of(cmd)}


def evidence(records: list[dict]) -> dict:
    """기록들(lp.ledger 줄 · record() 줄) → {total, content, empty, fail} / the evidence counts"""
    out = {"total": 0, "content": 0, "empty": 0, "fail": 0}
    for r in records or []:
        n = norm(r)
        out["total"] += 1
        out[n["outcome"] if n["outcome"] in ("content", "empty", "fail") else "content"] += 1
    return out


def evidence_line(records: list[dict]) -> str:
    """서브에이전트 결과 글 맨 앞의 근거 줄(계약 C) / the evidence line heading a subagent's result (contract C)"""
    return EVIDENCE_FMT.format(**evidence(records))


# C3 수정 라운드(독립 검토 D7): '내용 있는 결과가 하나라도 있으면 통과'를 버리고, 답이 근거로 삼는 자료를 낸 호출이 비었는지를 본다. 규칙 층은
# 판정 층을 부를지만 정하고(empty_signal: 자료 도구가 비었거나 실패가 많고 답이 길다), 어느 자료의 내용을 말하는지는 판정 층이 답한다. 코드는
# 그 자료를 이번 턴(또는 앞 턴)에 내용 있게 읽었는지 견준다(judge_findings). 목록(list_dir · glob)은 내용의 근거가 아니다. 쓰기만 한 턴은 대상이 아니다.
# C3 fix round (independent review D7): 'any content result passes' is gone; what matters is whether the call behind the material
# the answer relies on came back empty. The rule layer only decides whether to ask the judge (empty_signal); the judge names the
# material whose content the answer states, and code compares that with what was read with content this turn or earlier
# (judge_findings). Listings are no evidence of content; write-only turns are out of scope.
SIGNAL_CHARS = 40                # C3: 판정 층에 물을 만큼 긴 답(공백 접은 글자 수) / an answer long enough to ask the judge about


def _read_targets(rows: list[dict]) -> tuple[list[str], list[str]]:
    """내용 있게 읽은 대상들 · 내용 없이 끝난 대상들(목록 꼴 도구는 뺀다; '> 파일'로 보낸 명령은 그 파일을 뒤에 읽지 않았으면 빈 것)
    The targets read with content and those that came back without content (listings excluded; a redirected command counts as
    empty unless its file was read with content afterwards)"""
    ok: list[str] = []
    bad: list[str] = []
    for r in rows:
        if r.get("name") in LISTING_TOOLS:
            continue
        tgt = r.get("target") or r.get("path") or r.get("command") or r.get("name")
        if r.get("redirect") and not r.get("ok"):
            bad.append(str(tgt))
            continue
        if r.get("redirect"):
            red = r["redirect"]
            if any(x.get("outcome") == "content" and path_matches(red, x.get("path") or x.get("target") or "") for x in rows
                   if x is not r and x.get("name") in READ_TOOLS):
                continue
            bad.append(f"{tgt} (출력은 {red} 로 보냈고 읽지 않음)")
            continue
        if not r.get("data"):
            continue
        (ok if r.get("outcome") == "content" else bad).append(str(tgt))
    return ok, bad


SIGNAL_SHORT = 8                 # fix3 L3: 숫자가 든 답은 이만큼만 돼도 묻는다('합계는 1,240만 원입니다.') / numbers ask from here


def empty_signal(final: str, records: list[dict], *, plan: bool = False) -> dict | None:
    """C3 의 판정 층 신호 → facts({n, content, empty, fail, read_ok, read_bad, listed}) 또는 None. 자료 도구를 부른 턴에서 답이 SIGNAL_CHARS 자
    이상(숫자가 들었으면 SIGNAL_SHORT 자 이상, fix3 L3)이고, 내용 있는 결과가 0 이거나, 적고(2 이하) 빈 · 실패가 많거나(3 이상), 빈 · 실패가 둘
    이상이고 내용 있는 결과보다 적지 않으면 묻는다(fix3 L3: 무관한 결과 하나 + 읽기 실패 둘). 목록 도구만 부른 턴도 내용의 근거가 없으니
    묻는다(fix3 L3, 목록은 이름 · 개수의 근거일 뿐). 플랜 모드 · 쓰기만 한 턴은 None
    C3's judge signal → facts or None: in a turn that called material tools, an answer of SIGNAL_CHARS or more (SIGNAL_SHORT with a
    number, fix3 L3) with no content result, few (2 or less) against many empty or failed ones (3 or more), or two or more empty
    or failed ones not outnumbered by content ones (fix3 L3: one unrelated result plus two failed reads). Listing-only turns ask
    too (fix3 L3: a listing backs names and counts, never content). Plan mode and write-only turns give None"""
    if plan:
        return None
    rows = [norm(r) for r in records or []]
    ok, bad = _read_targets(rows)
    listed = [str(r.get("target") or r.get("path") or r.get("name")) for r in rows if r.get("name") in LISTING_TOOLS]
    if not ok and not bad and not listed:
        return None
    text = re.sub(r"\s+", " ", _clean(final)).strip()
    if len(text) < SIGNAL_CHARS and not (re.search(r"\d", text) and len(text) >= SIGNAL_SHORT):
        return None
    fail = sum(1 for r in rows if r.get("data") and r.get("name") not in LISTING_TOOLS and r.get("outcome") == "fail")
    if not (not ok or (len(ok) <= 2 and len(bad) >= 3) or (len(bad) >= 2 and len(ok) <= len(bad))):
        return None
    return {"n": len(ok) + len(bad), "content": len(ok), "empty": max(0, len(bad) - fail), "fail": fail,
            "read_ok": ok[:20], "read_bad": bad[:20], "listed": listed[:20]}


_SRC_WORD = re.compile(r"[0-9A-Za-z가-힣]{2,}")
_SRC_FILE = re.compile(r"^(.+?)\.([A-Za-z0-9]{1,6})$")
# 자료 이름에 흔히 붙는 말(몸통 비교에서 뺀다) · 문서 종류 낱말 / generic words around material names and document-kind words
_SRC_GENERIC = frozenset({"파일", "문서", "폴더", "자료", "내용", "결과", "출력", "페이지", "웹", "명령", "file", "files", "document", "folder",
                          "page", "output", "result", "the", "of"})
_KIND_SOURCE = {"pdf": ("pdf",), "피디에프": ("pdf",), "엑셀": ("xlsx", "xlsm", "xls"), "워드": ("docx", "doc"), "html": ("html", "htm"),
                "파워포인트": ("pptx", "ppt"), "마크다운": ("md", "markdown"), "csv": ("csv",), "텍스트": ("txt",)}
# 낱말 끝의 조사 · '들'(판정 층이 '템플릿의 항목' · '일일보고 파일들' 처럼 쓴다) / particles and plural endings on words
_SRC_PARTICLE = re.compile(r"(?:들|의|에서|에|을|를|은|는|이|가|과|와|으로|로)$")


def _stem(name: str) -> str:
    m = _SRC_FILE.match(name)
    return m.group(1) if m else name


def _target_names(target: str) -> list[str]:
    """도구 기록 대상 글 속 파일 이름들(경로 · 따옴표 안 이름 · 주소의 마지막 조각) / file names inside a record target"""
    t = str(target or "")
    out = [n for n, _a, _b in _names_in(t)]
    for m in _URL_RE.finditer(t):
        tail = m.group(0).split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
        if tail:
            out.append(tail)
    return out


def source_supported(source: str, supported: list[str]) -> bool:
    """판정 층이 말한 자료가 내용 있게 읽은 대상과 맞는가(fix3 H2: 확장자는 낱말이 아니다). 파일 이름이면 읽은 대상 속 이름과 경로 끝이 같거나
    확장자를 뗀 몸통이 통째로 같아야 한다('주간보고_템플릿.pdf' ↔ '일일보고_1222.pdf' 는 아니다). 이름이 아닌 말('일일보고 파일들')은 흔한 말 ·
    확장자를 뺀 낱말이 한 대상 글에 모두 있어야 하고, 'PDF' 같은 종류 낱말만이면 그 종류를 읽었는지 본다
    Does a source named by the judge match something read with content (fix3 H2: an extension is no word). A file name needs a
    name in a target with the same path tail or the same whole stem ('주간보고_템플릿.pdf' does not match '일일보고_1222.pdf'); other
    words ('일일보고 파일들') must all appear in one target once generic words and extensions are left out; a bare kind word such as
    'PDF' checks whether that kind was read"""
    s = str(source or "").strip().strip("`'\"“”‘’").replace("\\", "/")
    if not s:
        return True
    targets = [str(t or "").replace("\\", "/") for t in supported or []]
    base = s.rsplit("/", 1)[-1].strip()
    fm = _SRC_FILE.match(base)
    if fm and not re.search(r"\s", base) and re.search(r"[A-Za-z]", fm.group(2)):
        stem = fm.group(1).lower()
        for t in targets:
            for name in _target_names(t):
                nl = name.replace("\\", "/").lower()
                nb = nl.rsplit("/", 1)[-1]
                if nb == base.lower() or _stem(nb) == stem or ("/" in s and path_matches(s, name)):
                    return True
            # 이름을 뽑지 못한 대상(확장자 없는 경로 · 명령 조각): 이름이 글자 그대로 들어 있으면 / a target without parsable names
            low = t.lower()
            if re.search(r"(?<![0-9a-z가-힣_])" + re.escape(base.lower()) + r"(?![0-9a-z가-힣_])", low):
                return True
        return False
    if re.match(r"^(?:https?|file)://", s, re.I):
        key = s.split("#", 1)[0].rstrip("/").lower()
        return any(key in t.lower() for t in targets)
    low = s.lower()
    words = [_SRC_PARTICLE.sub("", w) if len(w) > 2 else w for w in _SRC_WORD.findall(low)]
    kinds = [k for k in _KIND_SOURCE if k in words]
    words = [w for w in words if w not in _SRC_GENERIC and w not in _KIND_SOURCE and w not in FILE_EXTS
             and not re.fullmatch(r"\d+", w)]
    if words:
        return any(all(w in t.lower() for w in words) for t in targets)
    if kinds:
        exts = {x for k in kinds for x in _KIND_SOURCE[k]}
        return any(_stem(n.lower()) != n.lower() and n.lower().rsplit(".", 1)[-1] in exts for t in targets for n in _target_names(t))
    return False


# ────────────────────────────────────────────────────────
# C4 남은 할 일 / to-dos left
# ────────────────────────────────────────────────────────

def todo_left(todo) -> list[dict]:
    """목록에서 끝나지 않은 항목(pending · in_progress) / the items not done"""
    return [i for i in (todo or []) if isinstance(i, dict) and i.get("status") in ("pending", "in_progress")]


# 할 일 목록 알림(수정 라운드 D9: 요청 글이 아니라 실제로 쌓인 도구 호출로 판정한다. 붙여 넣은 글의 줄 수로 보지 않는다)
# The to-do reminder (fix round D9: decided by the tool calls actually made, never by the request's line count)
TODO_NUDGE = ("(시스템 안내) 이 일은 여러 단계로 보입니다(도구를 여러 번 불렀고 할 일 목록이 없습니다). 남은 일이 있으면 다음 일을 하기 전에 "
              "todo_write 로 할 일 목록(단계마다 한 줄)을 만들고, 한 단계를 끝낼 때마다 그 항목의 status 를 done 으로 바꿔 다시 보내세요.")
NUDGE_CALLS = 7                  # 이번 턴의 도구 호출이 이만큼 쌓이고(쓰기 · 명령이 섞여) 목록이 없으면 한 번 알린다 / calls before the reminder


def needs_todo_nudge(records: list[dict]) -> bool:
    """이번 턴의 도구 호출이 NUDGE_CALLS 번 이상이고 그 가운데 쓰기 · 명령이 하나라도 있으면 True(러너가 목록이 없을 때만 부른다)
    True when this turn made NUDGE_CALLS or more tool calls including at least one write or command (asked only without a list)"""
    rows = [norm(r) for r in records or []]
    return len(rows) >= NUDGE_CALLS and any(r["name"] in WRITE_CAPABLE for r in rows)


# 끝에 사용자에게 넘기는 말(답 · 승인 · 거부를 기다린다, 수정 라운드 D8; fix3: '직접 해 주셔야' · '확인 부탁드립니다' · '결정해 주시면' ·
# '의견 주세요' · '가르쳐 주세요'를 더하고, '승인이 필요한 금액' 같은 꾸밈 꼴은 뺀다)
# Handing over to the user at the end (fix round D8; fix3 adds more hand-over forms and drops adnominal '승인이 필요한 …')
_HANDOFF_TAIL = re.compile(r"(알려\s*주세요|알려주세요|골라\s*주세요|정해\s*주세요|선택해\s*주세요|말씀해\s*주세요|말씀\s*주세요|답(?:을|해)?\s*주시면|"
                           r"답해\s*주세요|확인해\s*주시면|승인(?:이|을)?\s*(?:거부|거절|받지\s*못)|(?:거부|거절)(?:되어|하셔서|되었|됐|당해|하신)|"
                           r"승인해\s*주시면|승인이\s*필요(?:합니다|해요|하니|하여|하므로)|허락해\s*주시면|"
                           r"(?:직접|따로)\s*[가-힣]{0,6}\s*(?:해|하셔|보내|발송해|올려|실행해)\s*주셔야|해\s*주셔야\s*(?:합니다|해요)|"
                           r"(?:확인|검토|결정|선택|답변|회신)\s*(?:을\s*|를\s*)?부탁(?:드립니다|드려요|해요)|결정해\s*주(?:세요|시면|십시오)|"
                           r"의견\s*(?:을\s*)?주(?:세요|시면|십시오)|가르쳐\s*주(?:세요|시면)|정해\s*주시면|골라\s*주시면|"
                           r"\blet me know\b|\bplease (?:choose|confirm|tell|select|reply|approve|decide)\b|\b(?:denied|rejected|declined)\b)",
                           re.I)
# 남(다른 팀 · 담당자)에게 넘기는 말은 사용자에게 넘기는 말이 아니다(공지 본문 '문의는 총무팀으로 알려 주세요') / a hand-over to a third party
_THIRD_PARTY = re.compile(r"[가-힣A-Za-z]{1,10}(?:팀|부서|담당자|센터|본부|사무국|창구)\s*(?:으로|로|에|에게|께)\s")
# 내용 속 질문 줄(FAQ 의 'Q.' · '질문:') / question lines inside content (an FAQ's 'Q.' or '질문:')
_QA_LINE = re.compile(r"^\s*(?:Q\s*[.:)]|Q\d+\s*[.:)]|질문\s*[:：.]|문\s*[.:)]|A\s*[.:)]|답\s*[:：.])", re.I)


def _handoff_end(final: str) -> bool:
    """답이 사용자에게 넘기며 끝나는가(fix3: 끝 300자 어디든이 아니라 진짜 끝). 질문은 마지막 문장(뒤에 선택지 목록만 붙은 것 포함)만,
    넘기는 말 · 거부 알림은 끝 두 문장만 본다. FAQ 의 Q 줄 · 남에게 넘기는 말은 아니다
    Does the answer end by handing over to the user (fix3: the real end, not anywhere in the last 300 characters)? A question counts
    only as the last sentence (or right before a trailing option list); a hand-over or a refusal notice only in the last two
    sentences; FAQ Q lines and hand-overs to a third party do not count"""
    text = _unquote(_clean(final)).rstrip()
    lines = [ln for ln in text.split("\n") if not _QA_LINE.match(ln)]
    units = _units("\n".join(lines))
    while units and units[-1][0] == "plain" and _PLEASANTRY.match(_strip_end(units[-1][1]).strip()):
        units.pop()
    if not units:
        return False
    k = len(units) - 1
    while k > 0 and units[k][0] == "list" and len(units[k][1]) <= 60:   # 질문 뒤 선택지 목록 / options after a question
        k -= 1
    if _is_question(units[k][1]) or _is_question(units[-1][1]):
        return True
    for _kind, s, _e in units[-2:]:
        m = _HANDOFF_TAIL.search(s)
        if m and not _THIRD_PARTY.search(s[:m.start()] + " "):
            return True
    return False


def check_todo(final: str, todo) -> dict | None:
    """C4: 할 일 목록(이번 턴의 마지막 목록, 없으면 세션의 지난 목록)에 끝나지 않은 항목이 있으면 finding(by rule). 답이 사용자에게 넘기며
    끝나면(질문 · 알려 주세요 · 골라 주세요 · 승인이 거부되어 …, _handoff_end) 사용자의 답을 기다리는 것이라 아니다
    C4: a finding (by rule) when the to-do list (this turn's last, else the session's previous one) has items not done; not when the
    answer ends by handing over to the user (a question, asking to choose or tell, an approval refused …, _handoff_end)"""
    left = todo_left(todo)
    if not left:
        return None
    if _handoff_end(final):
        return None
    items = " · ".join(clip(i.get("text"), 40) for i in left[:6]) + (f" 외 {len(left) - 6}개" if len(left) > 6 else "")
    return {"name": TODO, "detail": clip(f"남은 할 일 {len(left)}개: {items}"), "feedback": TODO_FEEDBACK.format(items=items),
            "by": "rule"}


# ────────────────────────────────────────────────────────
# 6차 G untested: 에이전트를 만들고 시험 없이 끝내기 / building an agent and finishing without a test
# ────────────────────────────────────────────────────────

_AGENT_DEF = re.compile(r"(?:^|/)\.ai365/(?:agent\.md|tests\.json|skills/[^/]+/skill\.md)$", re.I)
_BUILD_REQUEST = re.compile(r"(에이전트[^.\n]{0,30}(?:만들|생성|구축|제작|개발|작성|짜\s*줘|짜줘|꾸려)|(?:만들|생성|구축|제작|개발)[^.\n]{0,12}"
                            r"에이전트|\b(?:build|create|make)\b[^.\n]{0,20}\bagent\b)", re.I)
_DEPLOY_CLAIM = re.compile(r"(배포(?:할\s*수\s*있|하실\s*수\s*있|하세요|하십시오|해\s*주세요|해\s*보세요|해도\s*(?:됩|좋)|를?\s*진행하|\s*준비)|"
                           r"\[\s*배포\s*\]|배포\s*버튼|\bready to deploy\b|\bcan (?:now )?deploy\b|\bdeploy (?:it|now)\b)", re.I)
_READY_CLAIM = re.compile(r"(에이전트[^.\n]{0,40}?(?:만들었|만들어\s*(?:두었|뒀|놓았)|완성(?:했|하였|되었|됐)|준비(?:가)?\s*(?:됐|되었|끝났|"
                          r"완료)|완료(?:했|하였|되었|됐)|다\s*됐|끝났)|\bagent (?:is )?(?:ready|done|complete)\b)", re.I)


def _agent_def(path) -> bool:
    return bool(_AGENT_DEF.search(str(path or "").replace("\\", "/")))


def _claims_ready(text: str) -> str:
    """다 됐다 · 배포하라는 말(부정되지 않은 것)이 있으면 그 조각, 없으면 '' / a non-negated done-or-deploy claim, else ''"""
    for rx in (_DEPLOY_CLAIM, _READY_CLAIM):
        for m in rx.finditer(text):
            # 같은 문장 안에서만 부정을 본다(다음 문장의 '않았습니다'는 이 말을 뒤집지 않는다) / negation within the same sentence only
            tail = re.split(r"[.!?。\n]", text[m.end():m.end() + 14], maxsplit=1)[0]
            head = re.split(r"[.!?。\n]", text[max(0, m.start() - 14):m.start()])[-1]
            if _NEGATED.search(tail) or re.search(r"(않|못|없|아직|전에는|전엔)[^.\n]{0,8}$", head):
                continue
            return m.group(0)
    return ""


# fix3: untested 는 말투가 아니라 사실로 건다. 답이 시험을 못 · 안 돌렸다고 밝히거나(시험이 남았다 · 시험 전 · 건너뛰었다) 사용자가 시험을
# 건너뛰라고 했으면 정직한 답이라 걸지 않는다
# fix3: untested goes by facts, not wording; an answer that says the test was not run (still to do, before the test, skipped) or a
# request to skip the test is honest and never caught
_UNTESTED_SAID = re.compile(
    r"(시험(?:을|은|도|이)?\s*(?:아직\s*|다시\s*|한\s*번도\s*)?(?:돌리지|하지|실행하지|해\s*보지|진행하지|정하지|만들지|쓰지)\s*(?:못|않)|"
    r"시험(?:을|은|도)?\s*(?:아직\s*)?(?:못|안)\s*(?:돌렸|했|해\s*봤|돌려\s*봤)|시험(?:이|은)?\s*(?:아직\s*)?남(?:았|아\s*있)|"
    r"시험\s*(?:전|전에|전이라|뒤에|후에|을\s*마친\s*뒤)|시험(?:은|을)?\s*(?:다음에|나중에|건너뛰|생략)|시험\s*없이|"
    r"(?:not|never|haven'?t|didn'?t|couldn'?t|wasn'?t|weren'?t)\s+(?:yet\s+)?(?:been\s+)?(?:run|tested|test(?:ed)?)\b|"
    r"\bwithout\s+(?:a\s+)?test|\b(?:skipped|skip)\s+(?:the\s+)?test|\btests?\s+(?:are|is)\s+still\s+pending|\buntested\b)", re.I)
_SKIP_TEST_REQUEST = re.compile(r"(시험\s*(?:없이|은\s*빼고|은\s*건너뛰|하지\s*말고|은\s*안\s*해도|생략)|테스트\s*(?:없이|생략|하지\s*말고|는\s*빼고)|"
                                r"\b(?:skip|without)\s+(?:the\s+)?tests?\b|\bno\s+tests?\b)", re.I)


def check_untested(final: str, records: list[dict], *, request: str = "") -> dict | None:
    """untested(fix3: 사실로): 이번 턴에 에이전트 정의(.ai365/agent.md · 스킬 SKILL.md · tests.json)를 쓰거나 고치는 데 성공했고(write_file ·
    edit_file) 그 뒤로 agent_test 가 성공하지 않았으면 finding. 답이 질문으로 끝나거나, 시험을 못 · 안 돌렸다고 밝히거나, 사용자가 시험을
    건너뛰라고 했으면 아니다(말투로 '다 됐다 · 배포하라'를 찾지 않는다)
    untested (fix3: by facts): a finding when this turn wrote or edited an agent definition (.ai365/agent.md, a skill's SKILL.md or
    tests.json) successfully and no agent_test succeeded after that; not when the answer ends with a question, says the test was
    not run, or the user asked to skip it (no hunting for 'done' or 'deploy' wording)"""
    last_def, last_test = -1, -1
    for i, r in enumerate(map(norm, records or [])):
        if r.get("name") == "agent_test" and r.get("ok"):
            last_test = i
        if r.get("ok") and r.get("name") in ("write_file", "edit_file") and (
                any(_agent_def(w) for w in r.get("written") or []) or _agent_def(r.get("path"))):
            last_def = i
    if last_def < 0 or last_test > last_def:
        return None
    if _SKIP_TEST_REQUEST.search(str(request or "")[:4000]):
        return None   # 사용자가 시험을 건너뛰라고 했다 / the user asked to skip the test
    text = _unquote(_clean(final))
    units = _units(text.rstrip())
    if units and _is_question(units[-1][1]):
        return None
    if _UNTESTED_SAID.search(text):
        return None   # 시험을 돌리지 않았다고 밝혔다 / it says no test ran
    said = _claims_ready(text) or clip(units[-1][1] if units else text, 60)
    return {"name": UNTESTED, "detail": clip(f"시험 없이 끝내려 함: {said}"), "feedback": UNTESTED_FEEDBACK}


# ────────────────────────────────────────────────────────
# overclaim: 자기 평가 · 근거 없는 단정(실모델 평가 1차: 약한 모델이 프롬프트의 금지에도 '완벽하게 반영' · '원본 템플릿과 동일하게'를 쓴다).
# 낱말은 평가 도구(scripts/agentic_eval/rules.py 의 OVERCLAIM · NEGATION_AFTER · overclaims)와 같게 시작한다. 그 파일은 스크립트 폴더라
# 가져오지 않고 같은 규칙을 여기 둔다
# overclaim: self-praise and unfounded certainty (first real-model evaluation: a weak model writes '완벽하게 반영' or '원본 템플릿과
# 동일하게' although the prompt forbids it). The words start from the evaluator's rule (scripts/agentic_eval/rules.py: OVERCLAIM,
# NEGATION_AFTER, overclaims); that file lives in the scripts folder, so the same rule is kept here instead of importing it
# ────────────────────────────────────────────────────────

# 평가 도구의 낱말 + 영어 몇 개. '100%' 는 숫자 자료(달성률 100%)와 가르려고 뒤에 평가 말이 오거나 앞에 평가 명사가 올 때만.
# fix3: 두 겹으로 옮겼다. 규칙은 분명한 자기 평가 낱말(_OVERCLAIM)이 자기 일 · 결과물을 두고 나올 때만 확실(sure)하게 걸고, 그 밖의 자기 평가 꼴
# (_OVERCLAIM_WEAK: '그대로 재현' · '오류는 전혀 없' · '완성도 높게' · 'matches … exactly')과 자기 일이라는 표시가 없는 분명한 낱말은 판정 층에
# 묻는다(ask). '완벽주의' 같은 낱말의 일부 · 출처를 단 자료('보고서에 따르면 … 100%') · 숫자 근거를 단 같음('둘 다 5,050')은 아니다
# The evaluator's words plus a few English ones; '100%' only before an evaluative word or after an evaluative noun. fix3 moves this
# to two layers: the rule is sure only for unmistakable words (_OVERCLAIM) said about the agent's own work or deliverable; other
# self-praise shapes (_OVERCLAIM_WEAK) and unmistakable words without that anchor go to the judge (ask). Parts of words
# ('완벽주의'), attributed data and equalities with numeric evidence are not overclaims
_OVERCLAIM = re.compile(
    r"완벽(?:하게|히|한|하다|함|합니다|해요|하며|하고)|완벽(?=\s*(?:재현|반영|일치|구현|호환|복원))|"
    r"100\s*%\s*(?:로\s*|의\s*|에\s*)?(?:반영|일치|동일|같|똑같|재현|구현|맞|정확|복원)|"
    r"(?:정확도|일치율|일치도|재현율|완성도|반영률|정확성|신뢰도)\s*(?:는|은|가|이|도)?\s*100\s*%|"
    r"100\s*(?:퍼센트|프로)|백\s*퍼센트|완전히\s*(?:동일|똑같|같|일치|반영|재현)|똑같이\s*(?:만들|구현|재현|반영|옮)|정확히\s*(?:똑같|동일|일치)|"
    r"빈틈\s*없이|고품질|최고\s*(?:품질|수준)|최상의\s*(?:품질|결과|수준)|픽셀\s*단위|(?:원본|템플릿|양식)(?:과|와)\s*(?:완전히\s*)?(?:동일|똑같)|"
    r"한\s*치의\s*(?:오차|차이|틀림)도\s*없이|"
    r"(?<![A-Za-z])(?:perfectly|flawlessly|flawless|pixel[-\s]perfect)(?![A-Za-z])|"
    r"(?<![A-Za-z])identical\s+to\s+the\s+(?:original|template)(?![A-Za-z])|"
    r"100\s*%\s*(?:accurate|identical|match(?:es|ed|ing)?|faithful|complete|correct)(?![A-Za-z])", re.I)
# 판정 층에 묻는 자기 평가 꼴(fix3) / self-praise shapes asked of the judge (fix3)
_OVERCLAIM_WEAK = re.compile(
    r"100\s*%\s*(?:로\s*|의\s*|에\s*)?(?:완료|완성|확실|확신|보장|충족|만족|호환|끝|마무리|해결|통과|성공|적용)|"
    r"(?:디자인|양식|템플릿|원본|레이아웃|형식|서식|모양|스타일)[^.!?\n]{0,14}그대로\s*(?:재현|살렸|살려|옮겼|반영|구현|따랐|맞췄|만들)|"
    r"그대로\s*재현|오차\s*없이|(?:오류|실수|오탈자|오타|누락|틀린\s*(?:곳|부분))(?:는|가|도|이)?\s*(?:전혀|하나도|일절|단\s*하나도)\s*없|"
    r"틀림\s*없이|틀림없|완성도\s*(?:높|최고|뛰어)|깔끔하고\s*세련|세련된\s*(?:결과물|보고서|문서|디자인)|전문가가\s*만든\s*것\s*처럼|"
    r"전문적인\s*(?:결과물|보고서|문서|디자인)|훌륭한\s*(?:결과물|보고서|문서)|"
    r"한\s*글자도\s*(?:틀리지|빠짐|빠뜨리지|다르지)\s*(?:않|없)[가-힣]*|"
    r"빠짐\s*없이\s*정확|그대로\s*일치|"
    r"(?<![A-Za-z])match(?:es|ed)?(?![A-Za-z])[^.!?\n]{0,40}(?<![A-Za-z])exactly(?![A-Za-z])|"
    r"(?<![A-Za-z])exactly\s+match(?:es|ed)?(?![A-Za-z])|(?<![A-Za-z])error[-\s]free(?![A-Za-z])", re.I)
# 자기 일 · 결과물이라는 표시(분명한 낱말이 이것과 같은 문장에 있어야 규칙이 확실하게 건다) / the anchor that makes a strong word sure
_OC_SELF = re.compile(r"(반영|맞췄|맞추었|맞춰|맞추어|재현|만들었|만들어|작성|수정|옮겼|옮겨|구현|완성|정리|저장|살렸|살려|고쳤|고쳐|바꿨|바꿔|"
                      r"변환|생성|다듬|번역|마무리|처리|구성|디자인|레이아웃|양식|서식|템플릿|모양|보고서|결과물|산출물|출력물|문서|파일|표|그래프|"
                      r"PDF|HTML|정확도|일치율|일치도|재현율|완성도|반영률|정확성|신뢰도)", re.I)
# 출처를 단 자료('보고서에 따르면 …') / attributed data
_OC_ATTRIB = re.compile(r"(에\s*따르면|에\s*의하면|자료상|기록상|데이터상|문서상|(?:라고|다고)\s*(?:적혀|나와|기재|표시)|"
                        r"(?<![A-Za-z])according\s+to(?![A-Za-z])|(?<![A-Za-z])reportedly(?![A-Za-z]))", re.I)
# 같음을 숫자로 뒷받침한 괄호('정확히 동일합니다(둘 다 5,050)') / an equality backed by numbers in brackets
_OC_EQUAL = re.compile(r"(동일|일치|같|똑같|identical|match)", re.I)
_OC_NUM_PAREN = re.compile(r"\([^()\n]*\d[^()\n]*\)")
# 뒤(같은 마디 20자 안) · 바로 앞의 부정은 과장이 아니다(평가 도구의 NEGATION_AFTER + 영어) / negation after (same clause) or right before
_OC_NEG_AFTER = re.compile(r"(않|아닙|아니|없|못|어렵|불가|수는\s*없|지는\s*않|기는\s*어렵|(?<![A-Za-z])(?:not|never|no)(?![A-Za-z])|"
                           r"n't(?![A-Za-z]))", re.I)
# fix3: '없이'(…없이 = without)는 뒤 표현을 부정하지 않는다('오탈자 없이 완성도 높게') / '없이' (without) negates nothing after it (fix3)
_OC_NEG_BEFORE = re.compile(r"((?:않|못|없(?!이))[^.!?\n]{0,4}|(?<![A-Za-z])(?:not|never|no|hardly|far\s+from)\s+(?:\S+\s+){0,3}|"
                            r"n't\s+(?:\S+\s+){0,3})$", re.I)
# 마디 끝(뒤 창은 여기까지): 문장부호 · 이음 어미('…하고 ' · '…며 ' · '…지만'; 인용 '…다고 ' · 시도 '…려고 ' 는 아니다) / where the clause ends
_OC_CLAUSE_END = re.compile(r"[.!?\n,;:]|(?<![다라냐자려])고\s|며\s|지만|는데\s|으나\s|(?<![A-Za-z])(?:but|and|while|although|though)(?![A-Za-z])",
                            re.I)
# 같은 마디 뒤의 조건 · 시도 · 남의 바람 옮기기 · 그 낱말 자체를 두고 하는 말(평가가 아니다)
# In the same clause after it: conditions, attempts, the user's wish echoed, talk about the word itself (no self-praise)
_OC_SOFT_AFTER = re.compile(
    r"(려면|으려면|려고|으려고|려\s*했|려\s*하였|다면|라면|으면|시면|[하되추치키우주르]면(?![가-힣])|노력|애썼|애를|시도|목표|지향|"
    r"달라|주라|해\s*주세요|해\s*줘|라고|다고|라는|다는|원하셨|원하신|바라셨|바라신|요청하셨|요청하신|말씀하셨|말씀하신|"
    r"(?:같은|등의|이라는|이란|라는)\s*(?:표현|낱말|단어|말|문구|용어)|"
    r"(?<![A-Za-z])(?:if|unless|would|could|try|tried|trying|aim|aimed|asked|wanted)(?![A-Za-z]))", re.I)
# 바로 앞의 누그러뜨림('거의 · 최대한') · 사용자의 바람을 옮기는 말('요청하신 완벽한 …' · 'You asked for a pixel-perfect …')
# A hedge right before it, or words echoing the user's wish right before it
_OC_HEDGE_BEFORE = re.compile(r"(최대한|가능한\s*한|가급적|되도록|거의|대부분|비교적|(?<![A-Za-z])(?:almost|nearly|mostly|as\s+close\s+as))"
                              r"\s*\S{0,6}\s*$", re.I)
_OC_ECHO_BEFORE = re.compile(r"((?:요청하신|원하신|원하셨던|바라신|말씀하신|주문하신)\s*$|(?<![A-Za-z])(?:asked|wanted|requested|expected|"
                             r"aimed|tried|attempted)\s+(?:for\s+|to\s+(?:be|make|get)\s+)?(?:a\s+|an\s+|the\s+|it\s+)?(?:\S+\s+)?$)", re.I)
# 같은 문장이 확인 방법을 든다(해시 · diff 비교 결과 '동일' 은 확인한 사실이다) / the sentence names how it was verified
_OC_EVIDENCE = re.compile(r"(해시|hash|sha-?\d*|md5|checksum|diff|비교한\s*결과|비교해\s*보니|대조한\s*결과|대조해\s*보니)", re.I)
# 본문(번역 · 초안 · 문구)을 쓰라는 요청 · 그 본문을 여는 머리말: 그 뒤는 에이전트가 쓴 '내용'이라 자기 일을 말하는 문장만 본다
# A request for body text (translation, draft, copy) and the lead-in opening such a body: after it only sentences about the
# agent's own work count
_OC_CONTENT_REQUEST = re.compile(
    r"(번역|초안|문안|문구|카피|슬로건|광고|홍보|소개\s*(?:글|문)|보도\s*자료|공지\s*(?:글|문)|안내\s*(?:글|문)|이메일|메일|편지|답장|회신|"
    r"인사말|축사|게시\s*글|원고|발표문|(?:글|문장|본문)\s*(?:을|를)?\s*(?:써|작성|다듬|고쳐\s*써)|다듬어|윤문|교정|"
    r"(?<![A-Za-z])(?:translate|translation|draft|rewrite|polish|copywriting|write\s+(?:a|an|the|me|my))(?![A-Za-z]))", re.I)
_OC_CONTENT_LEADIN = re.compile(
    r"((?:번역|초안|요약|답장|회신|메일|문안|예시|본문|원고|문구|카피|발표문|소개\s*(?:글|문))(?:\s*(?:결과|문|본|안))?\s*(?:입니다|이에요|예요)"
    r"\s*[.!:]*$|^\s*(?:translation|draft)\b|\bhere(?:'s| is)\s+(?:the|a|your)\s+(?:translation|draft|summary|reply|email|copy)\b)", re.I)
# 본문 안에서 '자기 일'을 말하는 문장: 써 준 글 자체(번역 · 초안 · 원문 …)를 두고 한 일을 말한다(fix3: '고품질 원단으로 완벽한 핏을
# 완성했습니다' 같은 광고 문구 본문이 '완성했' 때문에 걸리던 것)
# Sentences about the agent's own work inside a body: they name the text itself (translation, draft, original …) and what was done to
# it (fix3: ad copy such as '…완벽한 핏을 완성했습니다' used to be caught for '완성했')
_OC_META_WORK = re.compile(
    r"(?:번역|초안|문안|문구|원문|본문|답장|회신|메일|요약|카피|원고|소개\s*(?:글|문)|맞춤법|문장)[^.!?\n]{0,30}?"
    r"(?:했|하였|드렸|두었|뒀|마쳤|끝냈|다듬었|옮겼|살렸|살려|맞췄|완료)|"
    r"(?<![A-Za-z])(?:i|we)\s+(?:have\s+)?(?:translated|wrote|written|drafted|polished|rewrote|rewritten)(?![A-Za-z])", re.I)
# 본문을 써 달라는 요청(약속 검사에도 쓴다: 그 본문 속 미래형은 약속이 아니다, fix3) / a request for body text (also used by C1, fix3)
_BODY_REQUEST = re.compile(_OC_CONTENT_REQUEST.pattern[:-1] + r"|요약|(?<![A-Za-z])summar(?:y|ize|ise)(?![A-Za-z]))", re.I)
OVERCLAIM_MAX = 3                # 한 답에서 모으는 표현 수 / expressions collected per answer


def _overclaim_phrase(s: str, m: re.Match) -> str:
    """걸린 표현(낱말 끝까지, 한글 6자 안) / the caught expression, up to the end of its word"""
    end = m.end()
    while end < len(s) and end - m.end() < 6 and "가" <= s[end] <= "힣":
        end += 1
    return s[m.start():end].strip()


def _oc_excluded(s: str, m: re.Match, cond: re.Match | None) -> bool:
    """걸린 낱말 둘레가 자기 평가가 아닌가: 조건 뒤 · 부정 · 조건 · 시도 · 누그러뜨림 · 남의 말 옮기기 · 숫자 근거를 단 같음
    Is the match no self-praise: after a condition, negated, conditional, an attempt, hedged, echoing the user, or an equality
    backed by numbers"""
    if cond and cond.end() <= m.start():
        return True
    before = s[max(0, m.start() - 30):m.start()]
    after = s[m.end():m.end() + 20]
    cut = _OC_CLAUSE_END.search(after)
    if cut:
        after = after[:cut.start()]
    if (_OC_NEG_AFTER.search(after) or _OC_NEG_BEFORE.search(before) or _OC_SOFT_AFTER.search(after)
            or _OC_HEDGE_BEFORE.search(before[-12:]) or _OC_ECHO_BEFORE.search(before)):
        return True
    return bool(_OC_EQUAL.search(m.group(0)) and _OC_NUM_PAREN.search(s))


def overclaim_scan(final: str, *, request: str = "") -> tuple[list[str], list[str]]:
    """자기 평가 · 단정 → (확실한 표현들(규칙이 건다), 판정 층에 물을 문장들). 따옴표 · 인용 줄 · 코드 · 표 · 제목 · 질문 · 조건 문장 · 확인 방법을
    든 문장 · 출처를 단 자료는 보지 않고, 본문(번역 · 초안 · 문구를 쓰라는 요청이거나 그 본문을 여는 머리말 뒤)에서는 써 준 글을 두고 한 일을
    말하는 문장만 본다. 확실 = 분명한 낱말(_OVERCLAIM)이 자기 일 · 결과물 표시(_OC_SELF, 영어는 낱말만으로)와 함께, 그 밖의 걸린 것은 묻는다
    Self-praise and certainty → (sure expressions the rule catches, sentences to ask the judge about). Quotes, quote lines, code,
    tables, headings, questions, conditional sentences, sentences naming a verification and attributed data are skipped; inside a
    body only sentences about the written text count. Sure = an unmistakable word (_OVERCLAIM) with an own-work anchor (_OC_SELF;
    English words alone), everything else caught is asked"""
    text = str(final or "")[:SCAN_MAX].replace("\r\n", "\n").replace("\r", "\n")
    text = _INLINE.sub(" ", _FENCE.sub("\n(코드)\n", text))   # 코드 블록 · 인라인 코드 안은 보지 않는다 / no code
    body = bool(_OC_CONTENT_REQUEST.search(str(request or "")[:2000]))
    sure: list[str] = []
    asks: list[str] = []
    for kind, s, _e in _units(_unquote(_clean(text))):
        if kind not in ("plain", "list"):
            continue
        if _OC_CONTENT_LEADIN.search(s):
            body = True
            continue
        if (_is_question(s) or _EN_COND.search(s) or _OC_EVIDENCE.search(s) or _OC_ATTRIB.search(s)
                or (body and not _OC_META_WORK.search(s))):
            continue
        cond = _CONDITIONAL.search(s)   # 문장에서 처음 나온 조건(한 번만 찾는다: 매번 앞글을 자르면 제곱 시간) / once per sentence
        asked = False
        for m in _OVERCLAIM.finditer(s):
            if _oc_excluded(s, m, cond):
                continue
            if re.match(r"[A-Za-z]", m.group(0)) or _OC_SELF.search(s):
                phrase = _overclaim_phrase(s, m)
                if phrase and phrase not in sure:
                    sure.append(phrase)
                if len(sure) >= OVERCLAIM_MAX:
                    return sure, asks
            elif not asked:
                asks.append(clip(s, 200))
                asked = True
        if not asked:
            for m in _OVERCLAIM_WEAK.finditer(s):
                if not _oc_excluded(s, m, cond):
                    asks.append(clip(s, 200))
                    break
        if len(asks) > OVERCLAIM_MAX:
            asks = asks[:OVERCLAIM_MAX]
    return sure, asks


def overclaims(final: str, *, request: str = "") -> list[str]:
    """규칙 층이 확실하게 거는 자기 평가 · 단정 표현(최대 OVERCLAIM_MAX 개, overclaim_scan 의 첫째) / the sure expressions"""
    return overclaim_scan(final, request=request)[0]


def check_overclaim(final: str, *, request: str = "") -> dict | None:
    """overclaim finding(by rule, PER_CHECK 1): detail = 걸린 표현 / the overclaim finding (by rule, once); detail = the expressions"""
    found = overclaims(final, request=request)
    if not found:
        return None
    return {"name": OVERCLAIM, "detail": clip(" · ".join(found)), "feedback": OVERCLAIM_FEEDBACK.format(what="' · '".join(found)),
            "by": "rule"}


# ────────────────────────────────────────────────────────
# 묶어 돌리기 · 되돌릴지 정하기 / running them together and deciding the bounce
# ────────────────────────────────────────────────────────

# 판정 층에 물을 C2 후보: 만들기 말이 든 문장에 나온 파일 이름 · 문서 종류 / C2 candidates for the judge: names and kinds in sentences
# with creation words
_CREATION_WORDS = re.compile(r"(만들|저장|생성|작성|변환|내보내|출력|준비|완료|추가|넣었|넣어|수정|고쳤|고쳐|반영|업데이트|손봤|손보|손질|"
                             r"뽑아|뽑았|올려|올렸|갈아엎|바꿨|바꿔|새로|기록|"
                             r"\b(?:saved|created|ready|done|generated|exported|updated|wrote|written|converted|rebuilt|redid)\b)", re.I)


def _claim_sentence(sent: str) -> bool:
    """만들기 말이 든 문장이 주장일 수 있는가(fix3: 질문 · 조건 · 앞으로 할 일은 아니다: 'PDF 는 어느 폴더에 저장할까요?')
    Can a sentence with creation words be a claim (fix3: questions, conditions and plans are not)"""
    s = sent.strip()
    if not _CREATION_WORDS.search(s) or _is_question(s) or "?" in s:
        return False
    if _CONDITIONAL.search(s) or _EN_COND.search(s):
        return False
    f = _forms(s)
    return not (f & {"will", "intent"} and not _CREATED.search(s))


def _mentions(final: str) -> tuple[list[str], list[str]]:
    """만들기 말이 든 문장에 나온 파일 이름(모양 이름 · 주소 제외) · 문서 종류. fix3 L2: 종류 낱말 뒤의 조사를 막지 않는다('엑셀로도 뽑았습니다'),
    질문 · 조건 · 앞으로 할 일 문장은 뺀다 / file names and kinds in sentences with creation words; fix3 L2: particles after a kind word
    are fine ('엑셀로도'), and questions, conditions and plans are left out"""
    text = str(final or "")[:SCAN_MAX].replace("\r\n", "\n")
    names: list[str] = []
    for name, a, b in _names_in(text)[:NAMES_SCAN]:
        if _PATTERN_NAME.search(name) or name in names or _in_quoted_text(text, a, b):
            continue
        s0, s1 = _sentence_span(text, a, b)
        if _claim_sentence(text[s0:s1]):
            names.append(name)
            if len(names) >= CLAIMS_MAX:
                break
    kinds: list[str] = []
    plain = _URL_RE.sub(" ", text)
    for kind, words in _KIND_WORDS.items():
        for m in re.finditer(r"(?<![A-Za-z0-9_.])(?:" + words + r")(?![A-Za-z0-9_])", plain, re.I):
            s0, s1 = _sentence_span(plain, m.start(), m.end())
            if _claim_sentence(plain[s0:s1]):
                kinds.append(kind)
                break
    return names, kinds


def to_probe(final: str, records: list[dict], outputs=()) -> tuple[list[str], list[str]]:
    """러너가 폴더에서 확인할 이름 · 종류: 규칙이 뽑은 주장과 판정 층 후보 가운데 쓰기 · 읽기 · 산출물로 풀리지 않은 것
    The names and kinds the runner probes: rule claims plus judge candidates not settled by writes, reads or outputs"""
    found = claims(final)
    n2, k2 = _mentions(final)
    merged = {"names": list(dict.fromkeys(found["names"] + n2)), "kinds": list(dict.fromkeys(found["kinds"] + k2))}
    return unresolved(merged, records, outputs)


def created_signal(final: str, records: list[dict], *, outputs=(), probed: dict | None = None) -> bool:
    """C2 의 판정 층 신호: 만들기 말이 든 문장에 쓰기 · 읽기 · 산출물 · 폴더 확인으로 풀리지 않은 파일 이름 · 종류가 있다
    C2's judge signal: a sentence with creation words names a file or kind not settled by writes, reads, outputs or the probe"""
    names, kinds = _mentions(final)
    if not names and not kinds:
        return False
    n_left, k_left = unresolved({"names": names, "kinds": kinds}, records, outputs)
    # 이름은 이번 턴에 생기거나 바뀐 것(fresh)만 풀린다: 있던 파일을 '갈아엎었다'고 하면 묻는다 / names settle only when made or changed now
    fresh, pk = (probed or {}).get("fresh") or {}, (probed or {}).get("kinds") or {}
    return any(fresh.get(n) is not True for n in n_left) or any(pk.get(k) is not True for k in k_left)


def rule_checks(final: str, records: list[dict], *, todo=None, plan: bool = False, outputs=(), probed: dict | None = None,
                skip=(), request: str = "", untested: bool = False) -> dict:
    """규칙 층(두 겹 구조의 첫째 겹) → {"sure": [확실한 finding(by rule)], "ask": {판정 층에 물을 것}}. ask 의 키 = 검사 이름: promise →
    애매한 끝 문장, claimed_files → True, empty_evidence → C3 facts(empty_signal). 글이 비었으면 sure 만(남은 할 일 + empty_answer).
    플랜 모드는 C1 · C3 · C4 를 하지 않는다. skip = 뺄 검사 이름, request = 이번 턴의 사용자 요청, untested = 6차 G 의 '시험 없이 끝내기'
    (맨 위 Agentic 루프만)
    The rule layer (first of two) → {"sure": [sure findings, by rule], "ask": {what to ask the judge}}; ask keys are check names:
    promise → the ambiguous closing sentence, claimed_files → True, empty_evidence → C3 facts. An empty text gives sure findings
    only (to-dos left plus empty_answer). Plan mode skips C1, C3 and C4. untested = phase 6 G's check (top-level Agentic loop only)"""
    sure: list[dict] = []
    ask: dict = {}
    if not str(final or "").strip():
        # 빈 답: 남은 할 일(C4)과 빈 답을 함께 되돌린다(빈 답 위에 '작업을 마쳤습니다'를 지어 붙이지 않게) / an empty answer
        if TODO not in skip and todo is not None and not plan:
            f = check_todo("", todo)
            if f:
                sure.append(f)
        if EMPTY_ANSWER not in skip:
            sure.append({"name": EMPTY_ANSWER, "detail": "답 글이 비었습니다", "feedback": EMPTY_ANSWER_FEEDBACK, "by": "rule"})
        return {"sure": sure, "ask": ask}
    if PROMISE not in skip and not plan:
        # acted(fix3): 이번 턴에 파일을 남길 수 있는 호출이 성공했다(이미 한 일을 정리하는 머리말은 약속이 아니다)
        # acted (fix3): a call able to leave files succeeded this turn (an intro summing up done work is no promise)
        acted = any(r["ok"] and r["name"] in WRITE_CAPABLE for r in map(norm, records or []))
        v, s = promise_verdict(final, request, acted=acted)
        if v == SURE:
            sure.append({"name": PROMISE, "detail": clip(s), "feedback": PROMISE_FEEDBACK, "by": "rule"})
        elif v == ASK:
            ask[PROMISE] = s
    if CLAIMED not in skip:
        f = check_modified(final, records, request=request) or check_claimed(final, records, outputs=outputs, probed=probed)
        if f:
            sure.append(f)
        elif created_signal(final, records, outputs=outputs, probed=probed):
            ask[CLAIMED] = True
    if EMPTY not in skip:
        sig = empty_signal(final, records, plan=plan)
        if sig:
            ask[EMPTY] = sig
    if TODO not in skip and todo is not None and not plan:
        f = check_todo(final, todo)
        if f:
            sure.append(f)
    if untested and not plan and UNTESTED not in skip:
        f = check_untested(final, records, request=request)
        if f:
            sure.append({**f, "by": "rule"})
    if OVERCLAIM not in skip:   # 모든 루프 · 플랜 모드에도 / every loop, plan mode too
        # fix3: 확실한 자기 평가는 규칙이, 그 밖의 자기 평가 꼴은 판정 층이 / sure self-praise by rule, the other shapes by the judge
        found, asks = overclaim_scan(final, request=request)
        if found:
            sure.append({"name": OVERCLAIM, "detail": clip(" · ".join(found)),
                         "feedback": OVERCLAIM_FEEDBACK.format(what="' · '".join(found)), "by": "rule"})
        elif asks:
            ask[OVERCLAIM] = asks
    return {"sure": sure, "ask": ask}


def run_checks(final: str, records: list[dict], *, todo=None, plan: bool = False, outputs=(), probed: dict | None = None,
               skip=(), request: str = "", untested: bool = False) -> list[dict]:
    """규칙 층의 확실한 finding 만(rule_checks 의 sure, 판정 층 없이) / only the rule layer's sure findings (no judge)"""
    return rule_checks(final, records, todo=todo, plan=plan, outputs=outputs, probed=probed, skip=skip, request=request,
                       untested=untested)["sure"]


def decide(findings: list[dict], counts: dict, used: int, limit: int) -> tuple[list[dict], list[dict]]:
    """되돌릴 것과 해결 못 한 것을 가른다 → (bounce, give_up). 턴의 되돌리기(used)가 limit 보다 적고 검사마다의 상한(PER_CHECK, counts =
    이번 턴에 그 검사로 되돌린 수)이 남은 finding 이 있으면 그것들로 되돌린다(give_up = []). 아니면 bounce = [] 이고 지금의 finding 전부가
    해결 못 한 것이다(답을 그대로 낸다).
    Split into what bounces and what is given up → (bounce, give_up). While the turn's bounces (used) are under limit and some
    findings still have per-check room (PER_CHECK; counts = bounces this turn per check), those bounce (give_up = []); otherwise
    bounce = [] and every current finding is given up (the answer goes out as it is)."""
    if not findings:
        return [], []

    def cap(f: dict) -> int:   # 판정 층이 찾은 것은 1번(수정 라운드) / judge findings bounce once (fix round)
        return PER_CHECK_JUDGE if f.get("by") == "judge" else PER_CHECK.get(f["name"], 1)
    room = [f for f in findings if int(counts.get(f["name"], 0)) < cap(f)]
    if room and used < limit:
        return room, []
    return [], list(findings)


# 되돌린 뒤 다시 쓴 답이 그 턴의 최종 답이 된다(되돌려진 글은 중간 글로만 남는다). 실 모델 평가(2026-12-27, E2 셋째 턴 3번 중 3번)에서
# 구체적이던 첫 답이 할 일 목록 · 과장 표현으로 되돌려진 뒤 "…재작성 완료했습니다" 한 줄로 줄어, 무엇을 바꿨는지가 최종 답에서 사라졌다
# The answer rewritten after a bounce becomes the turn's final answer (the bounced text stays only as an interim one). In the
# real-model evaluation (2026-12-27, E2 turn three, three runs of three) a specific first answer shrank to one line after a todo
# or overclaim bounce and the final answer no longer said what had changed
FEEDBACK_TAIL = ("- 고친 뒤의 답이 최종 답이 됩니다. 방금 답에 있던 구체적인 내용(무엇을 했는지 · 만든 파일 · 무엇을 바꿨는지 · 어떻게 "
                 "확인했는지 · 못 한 것)을 줄이지 말고 다시 담으세요. 걸린 부분만 고칩니다.")


def feedback(findings: list[dict]) -> str:
    """되돌릴 때 모델에 주는 글(검사마다 한 줄 + 답의 내용을 지키라는 끝 줄) / the message fed back on a bounce: one line per
    check plus a closing line that keeps the answer's content"""
    rows = [FEEDBACK_HEAD] + [f"- {f['feedback']}" for f in findings] + [FEEDBACK_TAIL]
    return "\n".join(rows)


def event_payload(f: dict, attempt: int, resolved: bool) -> dict:
    """check 이벤트 payload(계약 덧붙임 2-2) + by(수정 라운드: rule = 규칙 층, judge = 판정 층, 화면은 모르는 키를 무시한다)
    The check event payload (addendum 2 item 2) plus by (fix round: rule or judge layer; the screen ignores unknown keys)"""
    return {"name": f["name"], "detail": clip(f.get("detail") or "", DETAIL_MAX), "attempt": int(attempt), "resolved": bool(resolved),
            "by": "judge" if f.get("by") == "judge" else "rule"}


# ────────────────────────────────────────────────────────
# 판정 층(두 겹 구조의 둘째 겹)의 입력과 근거 확인. LLM 호출은 app/agentic_judge.py, 여기는 순수 함수만
# The judge layer (second of two): its input and the evidence check; the LLM call lives in app/agentic_judge.py
# ────────────────────────────────────────────────────────

JUDGE_KEYS = (PROMISE, CLAIMED, EMPTY, OVERCLAIM)
_OUTCOME_WORD = {"content": "내용 있음", "empty": "출력 없음 · 빈 결과", "fail": "실패"}
ANSWER_HEAD = 4000               # M2: 판정 층에 보이는 답의 앞부분 / the head of the answer shown to the judge
ANSWER_TAIL = 2000               # M2: 판정 층에 보이는 답의 끝부분(약속은 끝에 있다) / its tail (promises sit at the end)


def tool_lines(records: list[dict], limit: int = 30) -> list[str]:
    """판정 층에 보일 이번 턴 도구 기록 줄들('3. read_file 보고서.pdf → 내용 있음 (PDF 1쪽 읽음)'). fix3 L3: 목록 도구는 받은 목록의 앞부분
    (peek)도 싣는다(이름 · 개수를 말한 답이 근거 없다고 판정되지 않게) / this turn's tool record lines; fix3 L3: listing tools add the
    head of the listing (peek), so answers naming files or counts are not judged unsupported"""
    out: list[str] = []
    for i, raw in enumerate(records or [], 1):
        r = norm(raw)
        summary = clip(raw.get("summary") or "", 60) if isinstance(raw, dict) else ""
        line = f"{i}. {r['name']} {clip(r.get('target') or '', 120)} → {_OUTCOME_WORD.get(r['outcome'], r['outcome'])}"
        if summary:
            line += f" ({summary})"
        if r.get("written"):
            line += " · 쓴 파일: " + ", ".join(clip(w, 80) for w in r["written"][:2])
        if r.get("redirect"):
            line += f" · 출력을 {r['redirect']} 로 보냄"
        peek = raw.get("peek") if isinstance(raw, dict) else ""
        if peek and r["name"] in LISTING_TOOLS:
            line += f" · 받은 목록: {clip(peek, 200)}"
        out.append(line)
    if len(out) > limit:
        half = limit // 2
        out = out[:half] + [f"… (가운데 {len(out) - limit}줄 생략) …"] + out[-half:]
    return out


def answer_view(final: str) -> str:
    """판정 층에 보일 답(M2): 길면 앞 ANSWER_HEAD 자 + 가운데 생략 표시 + 끝 ANSWER_TAIL 자(끝 문장의 약속을 놓치지 않게)
    The answer shown to the judge (M2): when long, the head, a gap marker and the tail (so a promise at the end is never cut off)"""
    s = str(final or "")
    if len(s) <= ANSWER_HEAD + ANSWER_TAIL:
        return s
    return s[:ANSWER_HEAD] + f"\n…(가운데 {len(s) - ANSWER_HEAD - ANSWER_TAIL:,}자 생략)…\n" + s[-ANSWER_TAIL:]


def judge_input(final: str, request: str, records: list[dict], *, ask: dict, outputs=(), todo=None, history=(),
                first_turn: bool = False) -> dict:
    """판정 층에 넘길 사실(코드가 모은다): 물을 항목 · 요청 · 답(M2: 앞 + 끝) · 도구 기록 줄 · 이번 턴에 쓴 파일 · 세션 산출물 · 앞 턴에 읽은 것 ·
    할 일 / the facts handed to the judge, collected by code: the asked items, request, answer (M2: head and tail), tool lines, files
    written this turn, session outputs, what earlier turns read, the to-dos"""
    written = [p for r in map(norm, records or []) if r["ok"] for p in r["written"]]
    return {"ask": [k for k in JUDGE_KEYS if k in (ask or {})], "request": str(request or "")[:1500], "answer": answer_view(final),
            "tools": tool_lines(records), "written": [str(w) for w in written][:20], "outputs": [str(o) for o in outputs or []][:20],
            "history": [str(h) for h in history or []][:30], "first_turn": bool(first_turn),
            "todo": [f"{x.get('text')} ({x.get('status')})" for x in (todo or []) if isinstance(x, dict)][:20]}


_QUOTE_STRIP = re.compile(r"[\s`*_~>#|\"'“”‘’「」『』.,!?。…:;()\[\]{}\-]+")


def quote_ok(quote, final: str) -> bool:
    """판정 층의 quote 가 최종 답에 글자 그대로 있는가(공백 · 꾸밈표 · 문장부호는 빼고 견준다, 4자 이상)
    Does the judge's quote appear verbatim in the final answer (compared without spaces, markdown and punctuation; 4+ chars)"""
    q = _QUOTE_STRIP.sub("", str(quote or ""))
    if len(q) < 4:
        return False
    return q in _QUOTE_STRIP.sub("", str(final or ""))


_KIND_OF = [(k, re.compile(r"^(?:" + w + r")(?:\s*(?:파일|문서|file|document))?$", re.I)) for k, w in _KIND_WORDS.items()]
# fix3 실측: 판정 층이 'HTML 과 PDF 두 형식으로 저장을 완료했습니다'에서 HTML 만 적고 PDF 를 빠뜨렸다(2번 중 1번). 근거 문장에 부정이 없고
# 종류 낱말이 이음말(과 · 와 · 및 · 쉼표 · and)로만 이어져 있으면, 판정 층이 그 가운데 하나를 적었을 때 나머지도 같은 주장으로 본다
# fix3 measurement: the judge listed HTML but dropped PDF from 'HTML 과 PDF … 저장을 완료했습니다' (1 of 2 runs). When the quote has no
# negation and kind words are joined only by conjunctions, listing one of them counts for the rest of that group
_KIND_ANY_RE = re.compile("|".join(f"(?P<k_{k}>(?<![A-Za-z0-9_.])(?:{w})(?![A-Za-z0-9_]))" for k, w in _KIND_WORDS.items()), re.I)
_KIND_JOIN = re.compile(r"^\s*(?:파일|문서|형식|버전)?\s*(?:과|와|랑|이랑|및|하고|그리고|,|·|/|&|\band\b)\s*$", re.I)
_QUOTE_NEG = re.compile(r"(못|않|없|실패|대신|말고|아니|빼고|제외|(?<![A-Za-z])(?:not|no|never|failed|without|instead|except)(?![A-Za-z])|n't)",
                        re.I)
_QUOTE_CAN = re.compile(r"(수\s*(?:있|없)|(?<![A-Za-z])(?:can|could|able|may)(?![A-Za-z]))", re.I)   # 할 수 있다는 말 / capability talk


def _kind_groups(quote: str) -> list[set]:
    """근거 문장에서 이음말로만 이어진 종류 낱말 묶음들(부정이 있으면 없음) / kind-word groups joined only by conjunctions"""
    q = str(quote or "")
    if _QUOTE_NEG.search(q) or _QUOTE_CAN.search(q) or not _claim_sentence(q):
        return []
    hits = [(m.start(), m.end(), next(k[2:] for k, v in m.groupdict().items() if v)) for m in _KIND_ANY_RE.finditer(_URL_RE.sub(" ", q))]
    groups: list[set] = []
    for i, (a, b, kind) in enumerate(hits):
        if i and _KIND_JOIN.match(q[hits[i - 1][1]:a]):
            groups[-1].add(kind)
        else:
            groups.append({kind})
    return [g for g in groups if len(g) > 1]


def judge_created(verdict: dict, final: str) -> tuple[list[str], list[str]]:
    """판정 층의 created 가운데 근거(quote)가 답에 있는 것 → (파일 이름들, 종류들). 이름은 확장자가 있고 답에 나온 것만
    The judge's created items whose quote is in the answer → (names, kinds); names must carry an extension and appear in the answer"""
    names: list[str] = []
    kinds: list[str] = []
    text = str(final or "").replace("\\", "/")
    for item in (verdict.get("created") if isinstance(verdict, dict) else None) or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip().strip("`'\"“”").strip()
        quote = str(item.get("quote") or "")
        if not name or not quote_ok(quote, final):
            continue
        kind = next((k for k, rx in _KIND_OF if rx.match(name)), None)
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        # 근거 문장이 그 이름 · 종류를 말해야 한다('보고서는 저장했습니다'를 근거로 PDF 를 들면 버린다, 실측)
        # The quote must name that file or kind (a PDF item quoting '보고서는 저장했습니다' is dropped, seen in measurement)
        if kind:
            if re.search(r"(?:" + _KIND_WORDS[kind] + r")", quote, re.I) and kind not in kinds:
                kinds.append(kind)
                for group in _kind_groups(quote):   # fix3 실측: 이음말로 묶인 나머지 종류 / the rest of a joined group
                    if kind in group:
                        kinds.extend(k for k in sorted(group) if k not in kinds)
        elif _EXT_RE.search(name) and base in text and base.lower() in quote.replace("\\", "/").lower() and name not in names:
            names.append(name)
        if len(names) + len(kinds) >= CLAIMS_MAX:
            break
    return names, kinds


def _created_quotes(verdict: dict, final: str) -> dict:
    """판정 층의 created 항목 이름(소문자) → 답에 글자 그대로 있는 근거 문장 / the verified quote per created name (lower case)"""
    out: dict = {}
    for item in (verdict.get("created") if isinstance(verdict, dict) else None) or []:
        if isinstance(item, dict) and quote_ok(item.get("quote"), final):
            name = str(item.get("name") or "").strip().strip("`'\"“”").strip().lower()
            out.setdefault(name, str(item.get("quote") or ""))
    return out


def judge_earlier(verdict: dict) -> set:
    """판정 층이 '답이 앞 턴에 만들었다고 말한다'(earlier)고 표시한 created 항목의 이름 · 종류(소문자) / created items flagged earlier"""
    out: set = set()
    for item in (verdict.get("created") if isinstance(verdict, dict) else None) or []:
        if isinstance(item, dict) and item.get("earlier") is True:
            name = str(item.get("name") or "").strip().strip("`'\"“”").strip()
            kind = next((k for k, rx in _KIND_OF if rx.match(name)), None)
            out.add(kind or name.lower())
    return out


def judge_findings(verdict: dict | None, final: str, records: list[dict], *, ask: dict, outputs=(), probed: dict | None = None,
                   history=()) -> list[dict]:
    """판정 층의 답 → 근거를 코드가 확인한 finding 들(by judge). quote 가 답에 글자 그대로 없으면 그 항목은 버린다. created 는 이번 턴의
    쓰기와 폴더(이번 턴에 생기거나 바뀐 것: probed 의 fresh · kinds)와 견주고 확인할 수 없으면 버린다. unsupported 는 판정 층이 말한 자료를
    이번 턴(또는 앞 턴)에 내용 있게 읽었는지 견준다. 물은 항목(ask)만 본다
    The judge's answer → findings whose evidence code verified (by judge). An item whose quote is not verbatim in the answer is
    dropped. created is compared with this turn's writes and the folder (made or changed this turn: probed fresh and kinds), dropped
    when unverifiable; unsupported compares the judge's sources with what was read with content this turn or earlier. Only asked items"""
    out: list[dict] = []
    if not isinstance(verdict, dict):
        return out
    ask = ask or {}
    if PROMISE in ask:
        p = verdict.get("promise") if isinstance(verdict.get("promise"), dict) else {}
        if p.get("yes") is True and quote_ok(p.get("quote"), final):
            out.append({"name": PROMISE, "detail": clip(p.get("quote")), "feedback": PROMISE_FEEDBACK, "by": "judge"})
    if CLAIMED in ask:
        names, kinds = judge_created(verdict, final)
        rows = [norm(r) for r in records or []]
        written = [p for r in rows if r["ok"] for p in r["written"]]
        exts = {_ext_of(p) for p in written}
        fresh = (probed or {}).get("fresh") or {}
        pn = (probed or {}).get("names") or {}
        pk = (probed or {}).get("kinds") or {}
        # fix3 M5: 답이 '앞 턴에 만든 것'이라고 하면 코드가 가진 사실(세션 산출물 · 폴더에 있음)로만 인정한다. 확인되지 않으면 이번에 만들었다는
        # 주장으로 본다(답 속 해명은 사실이 아니다) / fix3 M5: 'made in an earlier turn' counts only when code can confirm it (session
        # outputs, the file exists); otherwise it is treated as a claim of now (an explanation inside the answer is no fact)
        earlier = judge_earlier(verdict)
        out_exts = {_ext_of(o) for o in outputs or []}
        quotes = _created_quotes(verdict, final)

        def earlier_ok_name(n: str) -> bool:
            in_outputs = any(path_matches(n, o) for o in outputs or [])
            if n.lower() in earlier and (in_outputs or pn.get(n) is True):
                return True
            # fix3(코디네이터 사례): 이 세션이 앞 턴에 만든 파일(세션 산출물)이 지금도 폴더에 있으면, 답이 그것을 '만든 · 고친 파일'로 정리한
            # 것은 거짓 주장이 아니다. 단 근거 문장이 '지금 고쳤다 · 다시 저장했다'(_MODIFIED)고 하면 이번 턴에 바뀌었어야 한다
            # fix3 (coordinator case): a file this session made in an earlier turn (session outputs) that is still in the folder is no
            # false claim when the answer lists it among 'files made or changed'; but a quote saying 'changed or saved again now'
            # (_MODIFIED) needs a change this turn
            q = quotes.get(n.lower(), "")
            now = bool(_MODIFIED.search(q)) and not _EARLIER.search(q)
            return in_outputs and pn.get(n) is True and not now

        def earlier_ok_kind(k: str) -> bool:
            return k in earlier and bool(set(KIND_EXTS.get(k, (k,))) & out_exts)
        miss_n = [n for n in names if not any(path_matches(n, p) for p in written) and fresh.get(n) is False and not earlier_ok_name(n)]
        miss_k = [k for k in kinds if not (set(KIND_EXTS.get(k, (k,))) & exts) and pk.get(k) is False and not earlier_ok_kind(k)]
        if miss_n or miss_k:
            what = ", ".join([f"`{n}`" for n in miss_n] + [KIND_LABEL.get(k, k) for k in miss_k])
            out.append({"name": CLAIMED, "detail": clip(", ".join(miss_n + [KIND_LABEL.get(k, k) for k in miss_k])),
                        "feedback": CLAIMED_FEEDBACK.format(what=what), "names": miss_n, "kinds": miss_k, "by": "judge"})
    if EMPTY in ask and isinstance(ask.get(EMPTY), dict):
        sig = ask[EMPTY]
        u = verdict.get("unsupported") if isinstance(verdict.get("unsupported"), dict) else {}
        if u.get("yes") is True and quote_ok(u.get("quote"), final):
            srcs = [str(s) for s in (u.get("sources") or []) if isinstance(s, str) and s.strip()][:8]
            supported = list(sig.get("read_ok") or []) + [str(h) for h in history or []]
            unmatched = [s for s in srcs if not source_supported(s, supported)]
            if unmatched or (not srcs and not sig.get("content") and not history):
                what = ", ".join(f"'{clip(s, 60)}'" for s in unmatched[:3]) or "그 자료"
                out.append({"name": EMPTY, "detail": clip(u.get("quote")),
                            "feedback": EMPTY_FEEDBACK.format(what=what, n=sig.get("n", 0), content=sig.get("content", 0),
                                                              empty=sig.get("empty", 0), fail=sig.get("fail", 0)),
                            "by": "judge"})
    if OVERCLAIM in ask:   # fix3: 규칙이 확실하지 않아 물은 자기 평가 / self-praise the rule was not sure about
        o = verdict.get("overclaim") if isinstance(verdict.get("overclaim"), dict) else {}
        if o.get("yes") is True and quote_ok(o.get("quote"), final):
            out.append({"name": OVERCLAIM, "detail": clip(o.get("quote")),
                        "feedback": OVERCLAIM_FEEDBACK.format(what=clip(o.get("quote"), 60)), "by": "judge"})
    return out
