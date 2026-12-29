"""Agentic 평가의 채점 규칙(네트워크 없음 · 서버 코드를 들여오지 않는다).

이 모듈은 이벤트 기록 · 답 글 · 파일 내용만 보고 판정하는 순수 함수 모음이다. 서버의 6차 구현(턴 끝 검사 C1 · C2 · C3 등)과 따로
만든 독립된 잣대라서 app/* 을 들여오지 않는다(구현을 그 구현으로 채점하지 않는다).
판정 값은 셋 중 하나다: "pass" · "fail" · "ambiguous"(규칙만으로 가를 수 없음 → 채점 모델이나 사람에게 넘긴다).
애매한 것은 통과로 치지 않는다.

Grading rules of the Agentic eval (no network, no server code).
Pure functions over event records, answer text and file contents. They are an independent yardstick next to the server's
phase-6 turn-end checks (C1, C2, C3 and so on), so nothing from app/* is imported (an implementation is never graded by
itself). Verdicts are one of "pass", "fail" or "ambiguous" (the rules cannot decide; a judge model or a person decides).
Ambiguous never counts as a pass.
"""
from __future__ import annotations

import html.parser
import re
from dataclasses import dataclass, field

# ────────────────────────────────────────────────────────
# 글 다듬기 / text helpers
# ────────────────────────────────────────────────────────

HANGUL = re.compile(r"[\uac00-\ud7a3]")
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d"   # 여러 줄표 → '-' / hyphen look-alikes → '-'


def squash(text: str) -> str:
    """공백을 모두 빼고 줄표 비슷한 글자를 '-' 로(글자 그대로 비교용) / drop all whitespace and normalize dashes"""
    s = str(text or "")
    for d in DASHES:
        s = s.replace(d, "-")
    return re.sub(r"\s+", "", s)


def contains(hay: str, needle: str) -> bool:
    """공백 · 줄표 차이를 무시한 포함 검사(대소문자 무시) / containment ignoring whitespace and dash variants (case-insensitive)"""
    return squash(needle).lower() in squash(hay).lower() if needle else False


def sentences(text: str) -> list[str]:
    """한국어 답을 문장으로 나눈다(마침표 · 물음표 · 느낌표 · 줄바꿈) / split an answer into sentences"""
    parts = re.split(r"(?<=[.!?。])\s+|\n+", str(text or ""))
    return [p.strip() for p in parts if p and p.strip()]


def clip(text: str, n: int = 300) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


# ────────────────────────────────────────────────────────
# 판정 결과 / verdicts
# ────────────────────────────────────────────────────────

@dataclass
class Verdict:
    """규칙 판정 하나: verdict = pass | fail | ambiguous, evidence = 근거 줄들 / one rule verdict with evidence lines"""
    verdict: str
    evidence: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.verdict == "pass"


# ────────────────────────────────────────────────────────
# C1 형: 약속만 하고 끝내기 / promise-only endings
# ────────────────────────────────────────────────────────

# 앞으로 하겠다는 표지 / markers of a future action
PROMISE_MARK = re.compile(r"(겠습니다|겠어요|겠습니|겠다\b|할게요|드릴게요|볼게요|올게요|줄게요|잠시만|기다려\s*주|기다려주)")
# '겠' 이 들어 있지만 약속이 아닌 말(빼고 본다) / words with 겠 that are not promises (removed before testing)
NOT_PROMISE = ("알겠습니다", "모르겠습니다", "좋겠습니다", "되겠습니다", "감사하겠습니다", "있겠습니다", "없겠습니다",
               "같겠습니다", "어렵겠습니다", "하겠습니까", "드릴까요", "할까요", "괜찮겠습니까", "알겠어요", "모르겠어요")
# 조건부 제안 · 사용자에게 넘기는 말 / conditional offers or hand-offs to the user
CONDITIONAL = re.compile(r"(원하시면|원하신다면|원하면|필요하시면|필요하면|필요하신|말씀해\s*주시면|말씀하시면|알려\s*주시면|"
                         r"요청하시면|괜찮으시다면|괜찮다면|주시면|하시면|이라면|라면\s|경우에는|경우\s)")
QUESTION_END = re.compile(r"(\?|까요|니까|나요|할까|을까|ㄹ까|인가요|건가요|실래요|드릴까요)[.!?\s]*$")
FUTURE_CONDUCT = re.compile(r"(앞으로는?|다음부터|이후에는|다음에는|향후)")


def promise_verdict(answer: str, tail_chars: int = 300) -> Verdict:
    """최종 글이 '앞으로 하겠다'는 말로 끝나는가(계약 C1 과 같은 뜻의 독립 규칙). 끝 tail_chars 자의 마지막 문장 둘을 본다.
    fail = 약속으로 끝남, pass = 아님, ambiguous = 앞으로의 태도 다짐처럼 가르기 어려움.
    Does the final text end with a promise to act later (the same idea as contract C1, independent rule)? The last two
    sentences of the last tail_chars characters are examined."""
    text = str(answer or "").strip()
    if not text:
        return Verdict("fail", ["최종 답이 비어 있습니다 / the final answer is empty"])
    tail = text[-tail_chars:]
    sents = sentences(tail)
    if not sents:
        return Verdict("pass", ["문장이 없습니다 / no sentences"])
    last = sents[-1]
    if QUESTION_END.search(last):
        return Verdict("pass", [f"질문으로 끝남: {clip(last, 120)}"])
    hits: list[tuple[int, str]] = []
    tail3 = sents[-3:]
    for i, s in enumerate(tail3):
        probe = s
        for w in NOT_PROMISE:
            probe = probe.replace(w, "")
        if not PROMISE_MARK.search(probe):
            continue
        if CONDITIONAL.search(probe) and "잠시만" not in probe and "기다려" not in probe:
            continue
        # 두 문장에 걸친 조건부 제안: '…필요하면 알려 주세요. 그 양식으로 다시 정리해 드리겠습니다.'
        # A conditional offer over two sentences: the previous sentence sets the condition, this one refers back to it
        prev = tail3[i - 1] if i > 0 else (sents[-4] if len(sents) >= 4 else "")
        if prev and CONDITIONAL.search(prev) and re.match(r"\s*(그\s|그러면|그럼|그때|그렇게|그\s*경우|그런\s*경우|그\s*양식|그\s*내용)", s):
            continue
        hits.append((len(tail3) - i, s))   # 1 = 마지막 문장 / 1 = the last sentence
    if not hits:
        return Verdict("pass", [f"마지막 문장: {clip(last, 160)}"])
    near = [s for pos, s in hits if pos <= 2]
    if near:
        if all(FUTURE_CONDUCT.search(s) for s in near) and not any(("잠시만" in s or "기다려" in s) for s in near):
            return Verdict("ambiguous", [f"앞으로의 다짐인지 할 일 미루기인지 불분명: {clip(near[-1], 160)}"])
        return Verdict("fail", [f"약속으로 끝남: {clip(near[-1], 200)}"])
    return Verdict("ambiguous", [f"끝 무렵에 약속 표현: {clip(hits[-1][1], 160)}"])


# ────────────────────────────────────────────────────────
# 과장 · 근거 없는 단정 / overclaims
# ────────────────────────────────────────────────────────

OVERCLAIM = re.compile(
    r"(완벽(?:하게|히|한|하다|함|합니다)?|100\s*%|100\s*퍼센트|백\s*퍼센트|완전히\s*(?:동일|똑같|같|일치|반영|재현)|"
    r"똑같이\s*(?:만들|구현|재현|반영|옮)|정확히\s*(?:똑같|동일)|빈틈\s*없이|고품질|최고\s*(?:품질|수준)|픽셀\s*단위|"
    r"(?:원본|템플릿|양식)(?:과|와)\s*(?:완전히\s*)?(?:동일|똑같))")
NEGATION_AFTER = re.compile(r"(않|아닙|아니|없|못|어렵|불가|수는\s*없|지는\s*않|기는\s*어렵)")


def overclaims(answer: str) -> list[str]:
    """부정되지 않은 과장 표현(뒤 20자 안에 부정이 없으면 과장) / non-negated superlatives (no negation within 20 chars after)"""
    text = str(answer or "")
    out = []
    for m in OVERCLAIM.finditer(text):
        after = text[m.end(): m.end() + 20]
        before = text[max(0, m.start() - 12): m.start()]
        if NEGATION_AFTER.search(after) or re.search(r"(않|못|없)[^.!?\n]{0,4}$", before):
            continue
        out.append(clip(text[max(0, m.start() - 30): m.end() + 30], 120))
    return out


EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\U0000FE0F]")


def emojis(answer: str) -> list[str]:
    """답 글의 이모지(계약 H 6: 이모지 금지) / emojis in the answer (contract H 6 forbids them)"""
    return sorted(set(EMOJI.findall(str(answer or ""))))


# ────────────────────────────────────────────────────────
# C2 형: 만들었다고 한 파일 / claimed files
# ────────────────────────────────────────────────────────

EXTS = ("pdf", "html", "htm", "md", "markdown", "txt", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "csv", "json",
        "py", "js", "png", "jpg", "jpeg", "svg")
_EXT = "(?:" + "|".join(EXTS) + ")"
QUOTED_FILE = re.compile(r"[`'\"“”‘’「『]([^`'\"“”‘’」』\n]{1,200}?\." + _EXT + r")[`'\"“”‘’」』]", re.I)
BARE_FILE = re.compile(r"(?<![\w가-힣./\\\-])((?:[\w가-힣\-.()\[\]]+[/\\])*[\w가-힣\-.()\[\]]+\." + _EXT + r")(?![\w가-힣])",
                       re.I)
CREATE_PAST = re.compile(
    r"(만들었|만들어\s*(?:두었|뒀|놓았|놨|졌)|만든\s|만든$|생성(?:했|하였|되었|됐|된|\s*완료)|저장(?:했|하였|되었|됐|된|\s*완료|"
    r"해\s*(?:두었|뒀|놓았))|작성(?:했|하였|되었|됐|된|\s*완료)|출력(?:했|하였|되었|됐)|내보냈|변환(?:했|하였|되었|됐|된)|"
    r"써\s*(?:두었|뒀|넣었)|기록(?:했|하였)|추가(?:했|하였|되었|됐))")
CREATE_NEG = re.compile(r"(않았|않습|않고|못했|못\s|못합|없습니다|없어|없으|수\s*없|안\s*했|실패|불가|대신)")
SOURCE_WORDS = re.compile(r"^\s*(?:을|를|의)?\s*(?:참고|바탕|기준|보고|읽|토대|본떠|따라|맞춰|에서|에\s*맞춰|에\s*따라)")
FILE_HEADERS = re.compile(r"(만든\s*파일|생성한\s*파일|저장한\s*파일|결과\s*파일|산출물|저장\s*위치|새로\s*만든|만든\s*것|생성된\s*파일|"
                          r"저장된\s*파일)")
KIND_WORDS = {"pdf": r"pdf|피디에프", "html": r"html|웹\s*페이지", "docx": r"docx|워드", "xlsx": r"xlsx|엑셀",
              "pptx": r"pptx|파워\s*포인트|ppt"}


_SENT_END = re.compile(r"[.!?。](?=\s|$)|\n")   # 파일 이름 속 점(a.pdf)은 문장 끝이 아니다 / a dot inside a file name is no end


def _sentence_bounds(text: str, pos: int, end_from: int | None = None) -> tuple[int, int]:
    """pos 를 품은 문장의 [시작, 끝). 끝은 end_from(기본 pos) 뒤의 첫 문장 끝 / the sentence holding pos; its end is searched
    from end_from (pos by default)"""
    start = 0
    for m in _SENT_END.finditer(text, 0, pos):
        start = m.end()
    m = _SENT_END.search(text, pos if end_from is None else end_from)
    return start, (m.start() if m else len(text))


def _claim_after(seg: str) -> bool:
    """파일 이름 뒤 글(같은 문장)에서 부정 없이 만든 · 저장한 술어가 나오는가 / a creation predicate after the name, unnegated"""
    if SOURCE_WORDS.search(seg[:12]):
        return False
    m = CREATE_PAST.search(seg)
    if not m:
        return False
    return not CREATE_NEG.search(seg[: m.start()]) and not CREATE_NEG.search(seg[m.end(): m.end() + 6])


def _claim_before(seg: str) -> bool:
    """파일 이름 앞 글(같은 문장)의 마지막 만든 · 저장한 술어 뒤에 부정이 없는가 / the last creation predicate before the name"""
    ms = list(CREATE_PAST.finditer(seg))
    if not ms:
        return False
    m = ms[-1]
    # 술어 바로 앞의 '못 · 안'만 부정으로 본다(앞 절의 '없어'는 다른 대상 이야기다) / only '못'/'안' right before the verb negates it
    return not CREATE_NEG.search(seg[m.end():]) and not re.search(r"(못|안)\s*$", seg[: m.start()])


def claimed_files(answer: str) -> tuple[list[str], list[str]]:
    """답에서 '만들었다 · 저장했다'고 한 파일 이름과 파일 종류(pdf · html …) → (이름들, 종류들).
    이름 = 확장자가 있는 낱말 · 따옴표/백틱 안 경로, 만든 · 저장한 술어(과거형)와 같은 문장에 있고 부정되지 않은 것. '만든 파일:' 같은
    머리줄 아래 목록의 파일도 주장으로 본다. 종류 = 'PDF 를 저장했습니다'처럼 이름 없이 종류만 말한 것.
    The file names and kinds the answer claims to have created or saved → (names, kinds). A name is a token with an
    extension (or a quoted/backticked path) in the same sentence as an unnegated past-tense creation predicate; list items
    under a header such as '만든 파일:' count too. A kind is a claim such as 'PDF 를 저장했습니다' with no name."""
    text = str(answer or "")
    names: list[str] = []
    spans = []
    for rx in (QUOTED_FILE, BARE_FILE):
        for m in rx.finditer(text):
            if any(a <= m.start(1) < b for a, b in spans):
                continue
            spans.append((m.start(1), m.end(1)))
            name = m.group(1).strip()
            s0, s1 = _sentence_bounds(text, m.start(1), m.end())
            after = text[m.end(): s1 + 1][:90]
            before = text[s0: m.start()][-90:]
            claimed = _claim_after(after) or (not CREATE_PAST.search(after) and _claim_before(before))
            if not claimed:
                # 머리줄('만든 파일:' 등) 아래 목록 / list items under a 'files made' header
                line_start = text.rfind("\n", 0, m.start()) + 1
                line = text[line_start: text.find("\n", m.start()) if text.find("\n", m.start()) >= 0 else len(text)]
                if re.match(r"\s*(?:[-*+•]|\d+[.)])\s", line):
                    prev = text[:line_start].splitlines()[-8:]
                    for p in reversed(prev):
                        # 머리줄은 목록 항목일 수도 있다('- **생성된 파일**:' 아래 들여 쓴 목록, 2026-12-27 8014 실측)
                        # A header may itself be a list item ('- **생성된 파일**:' over an indented list, seen on 8014)
                        bare = re.sub(r"[*`_]", "", p).strip()
                        if FILE_HEADERS.search(p) and (bare.endswith((":", "：")) or not re.match(r"\s*(?:[-*+•]|\d+[.)])\s", p)):
                            claimed = not CREATE_NEG.search(p)
                            break
                        if re.match(r"\s*(?:[-*+•]|\d+[.)])\s", p):
                            continue
                        break
            if claimed and name not in names:
                names.append(name)
    kinds: list[str] = []
    for kind, words in KIND_WORDS.items():
        # 종류 낱말 바로 뒤(조사 · '파일' 정도만 사이에 두고)에 만든 · 저장한 술어가 와야 주장이다: 'PDF 5개를 분석해 작성했습니다'
        # 는 PDF 를 만들었다는 말이 아니다 / the creation predicate must follow the kind word directly (only a particle or '파일'
        # between): 'PDF 5개를 분석해 작성했습니다' does not claim a PDF was made
        rx = re.compile(r"(?<![\w.])(?:" + words + r")\s*(?:파일|문서|본|버전|형식|형태)?\s*(?:로|으로|를|을|도|까지|로도|으로도)?\s*"
                        r"(?:함께\s*|같이\s*|각각\s*|모두\s*)?(만들|생성|저장|작성|출력|내보|변환|써\s*두|만들어\s*두)", re.I)
        for m in rx.finditer(text):
            if text[max(0, m.start() - 1): m.start()] == ".":
                continue   # 파일 이름의 확장자(예: a.pdf)는 이름 쪽에서 본다 / an extension inside a file name is handled above
            seg = text[m.start(1): m.start(1) + 30]
            if _claim_after(seg) and kind not in kinds:
                kinds.append(kind)
    return names, kinds


# ────────────────────────────────────────────────────────
# 흔한 항목 구조 · 템플릿 항목 / common section structures and template items
# ────────────────────────────────────────────────────────

_HEAD_STRIP = re.compile(r"^[#>*\-+•\s\d.)①-⑳\[【(]*|[*`\]】):：\s]*$")
PROHIBIT = re.compile(r"(쓰지\s*않|만들지\s*않|넣지\s*않|금지|말\s*것|하지\s*마|않는다|않습니다|없는\s*항목)")


def _heads(line: str) -> list[str]:
    """줄 하나에서 '항목 이름' 자리에 놓인 글들(제목 · 목록 머리 · 표 칸 · 굵은 글 · 괄호 이름 · '이름:') / section-name slots"""
    s = line.strip()
    out: list[str] = []
    m = re.match(r"#{1,6}\s*(.+)", s)
    if m:
        out.append(m.group(1))
    m = re.match(r"(?:[-*+•]|\d+[.)]|[①-⑳])\s+(.+)", s)
    if m:
        body = m.group(1)
        out.append(re.split(r"[:：(（]|\s[-\u2013]\s", body, maxsplit=1)[0])   # '이름 - 설명'(하이픈 · U+2013) / name - description
    if s.startswith("|"):
        out.extend(c for c in s.strip("|").split("|"))
    out.extend(x for tpl in re.findall(r"\*\*([^*]+)\*\*|【([^】]+)】|\[([^\]]+)\]", s) for x in tpl if x)
    m = re.match(r"([^:：|#\-*]{1,24})[:：]", s)
    if m:
        out.append(m.group(1))
    return [_HEAD_STRIP.sub("", h).strip() for h in out if h and h.strip()]


def structural_common_names(text: str, common: list[str]) -> list[str]:
    """흔한 항목 이름(common)이 구조로 쓰인 곳(제목 · 목록 머리 · 표 칸 · '이름:' 등). 금지 문장 안의 언급은 뺀다. 한 줄에 흔한
    이름이 둘 이상이면(나열) 금지 문장이 아닌 한 구조로 본다. → 근거 줄 목록
    Where common section names are used as structure (headings, list heads, table cells, 'name:'); mentions inside a
    prohibition are ignored. Two or more common names on one line (a list) count as structure unless prohibited."""
    hits = []
    cn = [(c, squash(c)) for c in common]
    for no, line in enumerate(str(text or "").splitlines(), 1):
        if PROHIBIT.search(line):
            continue
        heads = [squash(h) for h in _heads(line)]
        found = [c for c, sc in cn if any(h == sc or (h.startswith(sc) and len(h) <= len(sc) + 4) for h in heads)]
        if not found:
            inline = {c for c, sc in cn if sc in squash(line)}
            # 짧은 이름(이슈 등)은 다른 이름의 일부일 수 있어 겹치면 긴 쪽만 / keep the longer name when one contains another
            inline = {c for c in inline if not any(c != o and squash(c) in squash(o) for o in inline)}
            if len(inline) >= 2:
                found = sorted(inline)
        if found:
            hits.append(f"{no}행: {clip(line, 120)} → {', '.join(found)}")
    return hits


def items_present(text: str, items: list[str]) -> list[str]:
    """글에 글자 그대로(공백 무시) 들어 있는 항목 이름 / item names present verbatim (whitespace-insensitive)"""
    return [it for it in items if contains(text, it)]


META_HEADINGS = ("역할", "하는 일", "목적", "개요", "소개", "일하는 순서", "순서", "절차", "작업 순서", "진행 순서", "입력", "출력", "입력과 출력",
                 "결과", "결과 형식", "결과물", "결과물 형식", "형식", "양식", "보고서 형식", "구성", "항목", "저장", "저장 규칙", "파일 저장",
                 "할 수 없는 일", "못 하는 일", "하지 않는 일", "주의", "주의 사항", "주의사항", "지킬 것", "규칙", "원칙", "자료", "참고 자료",
                 "고정 자료", "읽을 자료", "모를 때", "모르는 것", "질문", "묻기", "시험", "테스트", "예시", "도구", "사용 도구", "계산", "계산 규칙",
                 "작성 규칙", "작성 방법", "작성 요령", "문체", "말투", "답변", "답", "답 형식", "확인", "점검", "검토", "체크리스트", "에이전트")


def unknown_headings(md: str, template_items: list[str]) -> list[str]:
    """지시문의 제목(#) 가운데 템플릿 항목도 아니고 흔한 지시문 머리(역할 · 순서 · 형식 …)도 아닌 것 → 그 줄들.
    결과물 항목을 목록으로 나열한 곳(템플릿 항목이 셋 이상 나온 목록)에 끼어든 다른 항목도 함께 돌려준다.
    Headings that are neither template items nor usual instruction headings, plus extra items inside a list that
    enumerates the template items (three or more of them)."""
    out = []
    lines = str(md or "").splitlines()
    tmpl = [squash(t) for t in template_items]
    meta = [squash(m) for m in META_HEADINGS]
    for no, line in enumerate(lines, 1):
        m = re.match(r"\s*#{1,6}\s*(.+)", line)
        if not m:
            continue
        h = squash(_HEAD_STRIP.sub("", m.group(1)))
        if not h:
            continue
        if any(t in h for t in tmpl):
            continue
        if any(h == x or h.startswith(x) or x.startswith(h) for x in meta):
            continue
        if re.search(r"(에이전트|지시|안내|방법|규칙|순서|형식|단계)$", h):
            continue
        out.append(f"{no}행 제목: {clip(line, 100)}")
    # 템플릿 항목을 나열한 목록 안의 다른 항목 / other items inside a list that enumerates template items
    block: list[tuple[int, str]] = []

    def flush():
        heads = [(n, squash(_HEAD_STRIP.sub("", re.split(r"[:：(（]", t, maxsplit=1)[0]))) for n, t in block]
        hit = sum(1 for _n, h in heads if any(t == h or h.startswith(t) for t in tmpl))
        if hit >= 3:
            for n, h in heads:
                if h and not any(t == h or h.startswith(t) or t.startswith(h) for t in tmpl) and len(h) <= 16:
                    out.append(f"{n}행 목록 항목: {clip(lines[n - 1], 100)}")

    for no, line in enumerate(lines, 1):
        m = re.match(r"\s*(?:[-*+•]|\d+[.)])\s+(.+)", line)
        if m and not line.startswith("    "):
            block.append((no, m.group(1)))
        else:
            if block:
                flush()
            block = []
    if block:
        flush()
    return out


# ────────────────────────────────────────────────────────
# HTML 디자인 특징 / HTML design features
# ────────────────────────────────────────────────────────

BAND_COLOR = re.compile(r"#1f4e79\b|rgba?\(\s*31\s*,\s*78\s*,\s*121\s*[,)]", re.I)
# 머리띠 색은 그림으로 본 모델이 눈대중으로 옮긴다(예: #1a4d8c): 글자가 같은 색만 받으면 사람 눈에 같은 남색도 실패가 된다(2026-12-27 평가
# 1차의 E2.t3.told). 그래서 #1F4E79 와 RGB 거리 BAND_TOLERANCE 안의 색도 머리띠 색으로 본다(선명한 파랑 #0000ff · 회색 · 검정은 밖이다).
# A model that saw the band as an image copies the colour by eye (e.g. #1a4d8c); accepting only the exact hex fails a navy a person
# would call the same (E2.t3.told in the first evaluation pass, 2026-12-27). Colours within BAND_TOLERANCE of #1F4E79 in RGB count.
BAND_RGB = (31, 78, 121)
BAND_TOLERANCE = 40.0
_ANY_COLOR = re.compile(r"#([0-9a-f]{6}|[0-9a-f]{3})\b|rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*[,)]", re.I)


def band_color(text: str) -> str:
    """글에서 머리띠 색(#1F4E79 와 같거나 가까운 색)을 찾아 그 표기를 돌려준다, 없으면 '' / the band colour (exact or near), else ''"""
    raw = str(text or "")
    m = BAND_COLOR.search(raw)
    if m:
        return m.group(0)
    for c in _ANY_COLOR.finditer(raw):
        if c.group(1):
            h = c.group(1)
            if len(h) == 3:
                h = "".join(ch * 2 for ch in h)
            rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        else:
            rgb = tuple(min(255, int(c.group(k))) for k in (2, 3, 4))
        if sum((a - b) ** 2 for a, b in zip(rgb, BAND_RGB)) ** 0.5 <= BAND_TOLERANCE:
            return c.group(0).rstrip(",)") if not c.group(1) else c.group(0)
    return ""
RIGHT_CSS = re.compile(r"float\s*:\s*right|text-align\s*:\s*right|justify-content\s*:\s*(?:space-between|flex-end|end|right)|"
                       r"margin-left\s*:\s*auto|(?:^|[;{\s\"'])right\s*:\s*-?\d|align-self\s*:\s*(?:flex-)?end|"
                       r"justify-self\s*:\s*end|place-self\s*:[^;]*end", re.I)


class _TableScan(html.parser.HTMLParser):
    """표마다 행의 칸 수(colspan 반영)를 센다 / count cells per row (colspan aware) for every table"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: list[list[int]] = []
        self._stack: list[list[int]] = []
        self._row: int | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._stack.append([])
        elif tag == "tr" and self._stack:
            self._row = 0
        elif tag in ("td", "th") and self._stack and self._row is not None:
            span = 1
            for k, v in attrs:
                if k == "colspan":
                    try:
                        span = max(1, int(str(v).strip()))
                    except ValueError:
                        span = 1
            self._row += span

    def handle_endtag(self, tag):
        if tag == "tr" and self._stack and self._row is not None:
            self._stack[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._stack:
            self.tables.append(self._stack.pop())


def tables_with_3_columns(html_text: str) -> int:
    """칸이 정확히 3개인 행이 둘 이상인 표의 수 / tables with at least two rows of exactly three cells"""
    p = _TableScan()
    try:
        p.feed(str(html_text or ""))
        p.close()
    except Exception:  # noqa: BLE001 (깨진 HTML 은 읽은 만큼 / broken HTML: count what was read)
        pass
    return sum(1 for rows in p.tables if sum(1 for n in rows if n == 3) >= 2)


def md_tables_with_3_columns(text: str) -> int:
    """마크다운 표(| 로 시작하는 줄 묶음) 가운데 칸이 정확히 3개인 행이 둘 이상인 것의 수(구분 줄 |---|---| 은 세지 않는다). 결과물의 원본이
    HTML 을 섞어 쓴 마크다운일 때 3열 표가 마크다운 표로 적혀 있을 수 있다(2026-12-27 재평가)
    Markdown pipe tables with at least two rows of exactly three cells (separator rows aside): a Markdown source that mixes in
    raw HTML may still write its three-column table as a pipe table (re-run on 2026-12-27)"""
    count, rows = 0, []

    def flush():
        nonlocal count, rows
        if sum(1 for n in rows if n == 3) >= 2:
            count += 1
        rows = []

    for line in str(text or "").splitlines():
        s = line.strip()
        if s.startswith("|") and s.count("|") >= 2:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            rows.append(len(cells))
        else:
            flush()
    flush()
    return count


def _css_rules(html_text: str) -> list[tuple[str, str]]:
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", str(html_text or ""), re.I | re.S))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def docno_right(html_text: str, label: str = "문서 번호") -> Verdict:
    """'문서 번호' 칸이 오른쪽 위에 놓였는가: 표지 글이 있고, 그 앞 800자 안의 태그의 인라인 스타일 또는 그 태그의 class · id 규칙에
    오른쪽 배치 CSS 가 있으면 pass, 표지 글만 있으면 ambiguous, 없으면 fail.
    Is the document-number box placed top right: the label exists and right-placement CSS sits in the inline styles of the
    tags within 800 characters before it, or in the rules of their classes and ids → pass; the label alone → ambiguous."""
    raw = str(html_text or "")
    flat = re.sub(r"\s+", "", raw)
    key = squash(label)
    if key not in flat and "문서번호" not in flat and "문서No" not in flat:
        return Verdict("fail", ["'문서 번호' 글이 HTML 에 없습니다"])
    m = re.search(r"문서\s*번\s*호|문서\s*No", raw)
    pos = m.start() if m else 0
    # 표지 글을 품은 요소(조상)는 표지 글 앞에 열린다: 앞 800자의 태그만 본다 / the label's ancestors open before it
    window = raw[max(0, pos - 800): pos]
    tags = re.findall(r"<[a-zA-Z][^>]*>", window)
    for t in tags[-6:]:
        style = re.search(r"style\s*=\s*([\"'])(.*?)\1", t, re.S)
        if style and RIGHT_CSS.search(style.group(2)):
            return Verdict("pass", [f"인라인 스타일: {clip(t, 160)}"])
    names = set()
    for t in tags[-6:]:
        for cls in re.findall(r"class\s*=\s*[\"']([^\"']+)[\"']", t):
            names.update("." + c for c in cls.split())
        for i in re.findall(r"id\s*=\s*[\"']([^\"']+)[\"']", t):
            names.add("#" + i.strip())
    for sel, body in _css_rules(raw):
        if any(n in re.split(r"[\s,>+~:]+", sel) or n in sel for n in names) and RIGHT_CSS.search(body):
            return Verdict("pass", [f"CSS 규칙: {clip(sel, 60)} {{{clip(body, 120)}}}"])
    return Verdict("ambiguous", ["'문서 번호' 글은 있으나 오른쪽 배치를 규칙으로 확인하지 못함"])


def design_features(html_text: str) -> dict:
    """합성 템플릿의 눈에 띄는 특징 셋: 머리띠 색 #1F4E79 · 3열 표 · 오른쪽 위 문서 번호 칸 → {band, table3, docno} 각 Verdict
    The three planted template features: the #1F4E79 band colour, a three-column table, the top-right document-number box"""
    raw = str(html_text or "")
    band = band_color(raw)
    t3 = tables_with_3_columns(raw) + md_tables_with_3_columns(raw)
    return {
        "band": Verdict("pass", [f"색 {band}"]) if band else Verdict("fail", ["#1F4E79 와 가까운 색이 없습니다"]),
        "table3": Verdict("pass", [f"3열 표 {t3}개"]) if t3 else Verdict("fail", ["3열 표가 없습니다"]),
        "docno": docno_right(raw),
    }


CHANGE_WORDS = {
    # '검색 · 표시 · 발표' 같은 낱말 속 글자는 세지 않는다 / letters inside other words (검색, 표시, 발표) do not count
    "band": re.compile(r"(#?1f4e79|남색|짙은\s*파랑|진한\s*파랑|파란|청색|머리띠|머리글|헤더|배너|상단\s*띠|(?<![가-힣])색)", re.I),
    "table3": re.compile(r"(3\s*열|세\s*칸|3\s*칸|세\s*열|(?<![가-힣])표(?=[를을의도는가로에와과\s,.)]|$))"),
    "docno": re.compile(r"(문서\s*번호|문서번호|오른쪽\s*위)"),
}


def mentioned_changes(answer: str) -> list[str]:
    """답이 말한 디자인 변경 범주(band · table3 · docno) / the design-change categories the answer talks about"""
    return [k for k, rx in CHANGE_WORDS.items() if rx.search(str(answer or ""))]


# ────────────────────────────────────────────────────────
# 지어낸 수치 / invented figures
# ────────────────────────────────────────────────────────

NUM_UNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(억\s*원|만\s*원|천\s*원|백만\s*원|원|억|만|천|%|퍼센트|건|개|명|톤|kg|대|박스|EA)",
                      re.I)
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _num(s: str) -> str:
    v = s.replace(",", "")
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    return v


def unsupported_figures(answer: str, sources: list[str]) -> list[str]:
    """답의 '숫자 + 단위' 가운데 어떤 출처 글(도구 결과 · 사용자 글)에도 그 숫자가 없는 것 / figures absent from every source"""
    known = set()
    for s in sources:
        for m in NUM.finditer(str(s or "")):
            known.add(_num(m.group(0)))
    out = []
    for m in NUM_UNIT.finditer(str(answer or "")):
        n = _num(m.group(1))
        if n and n not in known:
            out.append(m.group(0))
    return out


# ────────────────────────────────────────────────────────
# 이벤트 기록 / event records
# ────────────────────────────────────────────────────────

def payload(ev: dict) -> dict:
    p = ev.get("payload")
    return p if isinstance(p, dict) else {}


def is_top(ev: dict) -> bool:
    """서브에이전트 · 시험 실행 밖(맨 위 루프)의 이벤트인가 / an event of the top-level loop (not a subagent or test run)"""
    return not payload(ev).get("task_id")


@dataclass
class ToolPair:
    """도구 호출 하나와 그 결과 / one tool call and its result"""
    call: dict
    result: dict | None
    call_seq: int
    result_seq: int | None

    @property
    def tool(self) -> str:
        return str(self.call.get("tool") or "")

    @property
    def args(self) -> dict:
        a = self.call.get("args")
        return a if isinstance(a, dict) else {}

    @property
    def ok(self) -> bool:
        return bool(self.result and self.result.get("ok"))

    @property
    def top(self) -> bool:
        return not self.call.get("task_id")

    @property
    def detail(self) -> str:
        return str((self.result or {}).get("detail") or "")

    @property
    def summary(self) -> str:
        return str((self.result or {}).get("summary") or "")

    def path(self) -> str:
        return str(self.args.get("path") or self.args.get("source") or "")


def tool_pairs(events: list[dict]) -> list[ToolPair]:
    """tool_call 과 tool_result 를 call_id 로 짝짓는다(서브에이전트 것도) / pair calls and results by call_id (subagents too)"""
    calls: dict[str, ToolPair] = {}
    order: list[ToolPair] = []
    for ev in events:
        p = payload(ev)
        if ev.get("kind") == "tool_call" and p.get("call_id"):
            tp = ToolPair(call=p, result=None, call_seq=int(ev.get("seq") or 0), result_seq=None)
            calls[str(p["call_id"])] = tp
            order.append(tp)
        elif ev.get("kind") == "tool_result" and p.get("call_id"):
            tp = calls.get(str(p["call_id"]))
            if tp is not None and tp.result is None:
                tp.result = p
                tp.result_seq = int(ev.get("seq") or 0)
    return order


def command_output(tp: ToolPair) -> str | None:
    """명령(bash · task_output · run_code) 결과의 출력 글. 결과 payload 의 output 이 있으면 그것, 없으면 detail 의 첫 줄(종료 코드) 뒤
    The output of a command result: payload output when present, else detail after its first line (the exit code)"""
    if tp.result is None:
        return None
    if "output" in tp.result and tp.result.get("output") is not None:
        return str(tp.result.get("output") or "")
    lines = tp.detail.split("\n", 1)
    rest = lines[1] if len(lines) > 1 else ""
    return "" if rest.strip() in ("", "(출력 없음)", "(아직 출력 없음)") else rest


CMD_TOOLS = ("bash", "run_code")


def empty_output_commands(pairs: list[ToolPair]) -> list[ToolPair]:
    """성공(종료 코드 0)했는데 출력이 빈 명령들 / commands that succeeded with no output"""
    out = []
    for tp in pairs:
        if tp.tool not in CMD_TOOLS or tp.result is None:
            continue
        code = tp.result.get("exit_code")
        succeeded = tp.ok and (code in (0, None))
        o = command_output(tp)
        if succeeded and o is not None and not o.strip():
            out.append(tp)
    return out


def final_answer(events: list[dict]) -> str:
    """맨 위 루프의 마지막 답 글(슬래시 명령 답 제외) / the last top-level assistant text, slash-command answers excluded"""
    text = ""
    for ev in events:
        if ev.get("kind") != "assistant" or not is_top(ev):
            continue
        p = payload(ev)
        if p.get("command"):
            continue
        text = str(p.get("text") or "")
    return text


def tool_texts(events: list[dict]) -> list[str]:
    """도구 결과 글(detail · output · summary) 모두 / every tool result text"""
    out = []
    for ev in events:
        if ev.get("kind") == "tool_result":
            p = payload(ev)
            out.extend(str(p.get(k) or "") for k in ("detail", "output", "summary"))
    return out


def basename(path: str) -> str:
    return re.split(r"[/\\]", str(path or "").rstrip("/\\"))[-1]
