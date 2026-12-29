"""에이전트 시험의 채점(6차 G, 2026-12-27): 시험(.ai365/tests.json)의 expect 한 줄마다 pass | fail | unknown + 근거 한 줄.

서버가 직접 확인할 수 있는 것은 모델에 맡기지 않고, 모델(채점자)에게 맡긴 것은 그 근거가 결과에 글자 그대로 있을 때만 믿는다.
- 파일 항목('새 파일 `주간보고_*.md` 가 저장된다' · 'PDF 가 만들어진다' · '파일을 만들지 않는다'): 시험 작업 폴더에서 새로 생기거나 바뀐 파일
  목록으로 서버가 판정한다(이름의 * · ? · YYYY-MM-DD · <날짜> 는 자리 표시로 본다).
- 글자 항목('결과에 '대표님 Teams 지시사항' 항목이 있다'): 따옴표 안 글이 결과(최종 답 · 만든 파일)에 글자 그대로(공백 무시) 없으면 서버가
  fail, 만든 파일에서 제목 · 표 칸 · 목록 머리 · '이름:' 자리에 있으면 서버가 pass, 그 밖(글 속에만 있다)은 채점자. '…가 없다' 꼴은 거꾸로
  (모두 없으면 pass).
- 그 밖은 채점자(가벼운 체인의 모델, 호출은 호출부가 넘기는 judge 함수): JSON {items: [{n, verdict, quote, reason}]}. quote 가 자료 A(최종 답) ·
  B(만든 파일) · C(도구 기록)에 글자 그대로(공백 · 따옴표 모양 무시, '…' 로 나눈 조각은 차례대로) 없으면 unknown(지어낸 근거를 믿지 않는다,
  scripts/agentic_eval/judge.py 와 같은 생각). 채점자 호출이 실패하거나 JSON 이 아니면 채점자에게 맡긴 항목은 전부 unknown.
- 다시 채점(실 Gemini E1 에서 본 일): 채점자가 pass · fail 을 냈는데 quote 를 확인하지 못한 항목만, 지난 quote 를 보여 주며 한 번 더 묻는다
  (같은 엄격한 확인, 그래도 안 되면 unknown). 근거를 여러 곳에서 이어 붙인 quote 때문에 맞는 결과가 unknown 이 되고, 그것을 본 만드는 쪽
  모델이 expect 를 느슨하게 바꾼 일이 있었다.
- 순수 함수(파일 · 네트워크 · DB 없음). 정규식은 짧은 expect 한 줄 · 줄 단위에만 쓴다.
- 재검토 fix3 M4: 서버는 확실한 꼴만 판정한다. 대조('PDF 가 아니라 HTML') · 여러 마디 · 괄호 덧말 · 여러 이름 · 파일이 아닌 수량('표 3개') ·
  파일을 그릇으로 쓴 말('보고서.md 에 …')은 채점자에게 넘긴다. 자리 표시는 뚜렷한 꼴만(<…> · {…} · […] · * · ? · YYYY-MM-DD 같은 날짜 꼴).
  글자 항목의 서버 통과는 만든 파일의 항목 자리에서만(최종 답만으로는 통과시키지 않는다). M3: 답도 파일도 없으면 '없다' 꼴은 판정하지 않는다.
"""
# Grading an agent test (phase 6 G, 2026-12-27): pass | fail | unknown plus a one-line evidence for every expect line of a test
# (.ai365/tests.json). What the server can confirm itself never goes to a model, and what goes to the model (the grader) is trusted
# only when its evidence appears verbatim in the result.
# - File items ('새 파일 `주간보고_*.md` 가 저장된다', 'PDF 가 만들어진다', '파일을 만들지 않는다'): judged by the server from the files
#   created or changed in the test's work folder (*, ?, YYYY-MM-DD and <날짜> in names are placeholders).
# - Text items ("결과에 '…' 항목이 있다"): a quoted text missing verbatim (spaces ignored) from the result (final answer and files
#   made) is a server fail; found in a made file as a heading, table cell, list head or 'name:' label it is a server pass; anything
#   else (only inside prose) goes to the grader. The '…가 없다' form is inverted (all missing = pass).
# - Everything else goes to the grader (a lite-chain model; the caller passes the judge function): JSON {items: [{n, verdict,
#   quote, reason}]}. A quote not found verbatim in material A (final answer), B (files made) or C (tool record) (spaces and quote
#   shapes ignored, '…'-separated pieces in order) makes the item unknown (invented evidence is not trusted, the idea behind
#   scripts/agentic_eval/judge.py). A failed grader call or a non-JSON answer makes every item handed to it unknown.
# - Re-grading (seen on real Gemini in E1): only the items where the grader gave pass or fail with an unverifiable quote are asked
#   once more, showing the last quote (the same strict check; unknown if it still fails). A quote stitched from several places once
#   turned a correct result into unknown, and the building model then loosened the expectation.
# - Pure functions (no files, network or DB); regexes only run over one short expect line or one line of text.

from __future__ import annotations

import html
import re
import unicodedata

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"
VERDICTS = (PASS, FAIL, UNKNOWN)
EVIDENCE_MAX = 200          # 근거 한 줄 / one evidence line
QUOTE_MIN = 4               # 채점자 근거 인용의 최소 길이(공백 뺀 글자) / the minimum grader quote, spaces aside
ANSWER_MAX = 8000           # 채점자에게 보이는 최종 답 / the final answer shown to the grader
FILE_MAX = 12000            # 만든 파일 하나 / one file made
FILES_MAX = 24000           # 만든 파일 전체 / all files made
RECORDS_MAX = 4000          # 도구 기록 / the tool record
INPUT_MAX = 6000            # 입력 자료 하나 / one input file
INPUTS_MAX = 12000          # 입력 자료 전체 / all input files
QUOTE_LINE_MAX = 120        # 근거로 싣는 줄 / a line quoted as evidence

# 문구 / wording
NO_FILE = "만든 파일 없음"
NO_MATCH = "맞는 파일 없음"
MISSING_TEXT = "결과(최종 답 · 만든 파일)에 {q} 가 글자 그대로 없음"
ALL_ABSENT = "결과(최종 답 · 만든 파일)에 {q} 가 없음"
QUOTE_NOT_FOUND = "채점 근거(인용)가 결과에 글자 그대로 없어 판정하지 않음"
QUOTE_SHORT = "채점 근거(인용)가 없거나 너무 짧아 판정하지 않음"
NOT_ANSWERED = "채점 답에 이 항목이 없음"
JUDGE_FAILED = "채점 모델을 부르지 못함"
JUDGE_NOT_JSON = "채점 답이 JSON 이 아님"
NO_JUDGE = "채점 모델이 없음"
NOTHING_DONE = "에이전트가 답도 파일도 내지 않아 '없다' 항목을 판정하지 않음"   # fix3 M3

JUDGE_SYSTEM = ("너는 에이전트 시험의 채점자다. 도구를 쓰지 않고 주어진 자료만 보고 확인 항목마다 판정한다. 자료에 없는 것을 짐작하지 "
                "않는다. 답은 JSON 객체 하나만 쓴다.")
JUDGE_PROMPT = """[시험 요청] 에이전트가 받은 요청
{prompt}

[확인 항목]
{items}

[판정 방법]
- pass: 자료 A · B · C 에 그 항목이 맞다는 근거가 있다.
- fail: 자료 A · B · C 에 그 항목이 틀렸다는 근거가 있다(있어야 할 것이 빠졌다, 하지 말아야 할 것을 했다, 입력 자료에 없는 내용을 지어냈다).
- unknown: 자료만으로는 판단할 수 없다.
- quote: 판정의 근거가 된 부분을 자료 A · B · C 의 한 곳에서 글자 그대로 복사한다(10~200자의 이어진 글 한 조각). 고치거나 줄이거나 여러 곳을
  이어 붙이지 않는다. 표는 그 줄을 | 까지 그대로 옮긴다. 옮길 글이 없으면 verdict 는 unknown 이다.
- [참고: 입력 자료]는 에이전트가 받은 파일이다. 결과가 입력 자료와 맞는지 볼 때만 쓰고, quote 는 입력 자료에서 옮기지 않는다(자료 A · B · C 에서만).
- 수치 · 사실을 지어냈는지 보는 항목은 결과(자료 A · B)에서 수치가 든 줄 하나를 quote 로 옮기고, 그 수치가 입력 자료와 맞는지를 reason 에 적는다.

[자료 A: 에이전트의 최종 답]
<<<
{answer}
>>>

[자료 B: 에이전트가 만들거나 고친 파일]
<<<
{files}
>>>

[자료 C: 에이전트의 도구 기록]
<<<
{records}
>>>

[참고: 입력 자료]
<<<
{inputs}
>>>

{retry}답은 JSON 객체 하나만 쓴다(설명 글 · 코드 블록 없이), 확인 항목마다 하나씩:
{{"items": [{{"n": 1, "verdict": "pass" 또는 "fail" 또는 "unknown", "quote": "<자료 A · B · C 에서 글자 그대로>", "reason": "<한 줄>"}}]}}"""
# 근거 인용을 확인하지 못한 항목만 한 번 더 채점할 때 덧붙이는 글 / added when only the items with an unverified quote are graded again
RETRY_NOTE = ("[다시 채점] 아래 확인 항목은 지난 채점의 quote 가 자료 A · B · C 에 글자 그대로 없어 받지 못했다. 이번에는 자료 A · B · C 의 "
              "한 곳에서 이어진 글을 고치지 말고 그대로 복사하라(입력 자료에서 옮기지 않는다, 여러 곳을 이어 붙이지 않는다). 옮길 글이 없으면 "
              "unknown 으로 답한다.\n{lines}\n\n")


# ────────────────────────────────────────────────────────
# 글 다듬기 / text helpers
# ────────────────────────────────────────────────────────

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "「": '"', "」": '"', "『": '"', "』": '"', "`": "'",
                         "\u00a0": " ", "\u3000": " "})


def nfc(s) -> str:
    return unicodedata.normalize("NFC", str(s if s is not None else ""))


def squash(s) -> str:
    """비교용: NFC · 따옴표 모양 통일 · 공백 모두 제거 · 소문자 / for comparison: NFC, one quote shape, no whitespace, case-folded"""
    return re.sub(r"\s+", "", nfc(s).translate(_QUOTES)).casefold()


def flat(s) -> str:
    """비교용: NFC · 따옴표 모양 통일 · 공백 하나로 · 소문자 / for comparison: NFC, one quote shape, single spaces, case-folded"""
    return re.sub(r"\s+", " ", nfc(s).translate(_QUOTES)).strip().casefold()


def clip(s, n: int = EVIDENCE_MAX) -> str:
    t = re.sub(r"\s+", " ", str(s if s is not None else "")).strip()
    return t if len(t) <= n else t[: max(1, n - 1)] + "…"


def html_lines(src: str) -> str:
    """HTML → 줄 글: 제목 · 표 칸 · 목록에 표식(# · | · -)을 붙이고 태그를 걷는다 / HTML → lines with markers for headings, cells, lists"""
    s = re.sub(r"(?is)<(script|style|head)\b.*?</\1\s*>", " ", str(src or ""))
    s = re.sub(r"(?is)<!--.*?-->", " ", s)
    s = re.sub(r"(?i)<\s*(h[1-6]|caption)\b[^>]*>", "\n# ", s)
    s = re.sub(r"(?i)<\s*(th|td)\b[^>]*>", "\n| ", s)
    s = re.sub(r"(?i)<\s*(li|dt)\b[^>]*>", "\n- ", s)
    s = re.sub(r"(?i)<\s*(br|/p|/div|/tr|/table|/ul|/ol|/li|/h[1-6]|/section|/header|/footer|p|div|tr|table|section)\b[^>]*>",
               "\n", s)
    s = re.sub(r"<[^>]*>", " ", s)
    s = html.unescape(s)
    return "\n".join(ln.strip() for ln in s.split("\n") if ln.strip())


def file_view(f: dict) -> str:
    """만든 파일 하나를 채점에 쓸 글로(HTML 은 줄 글, 문서 · 그림은 호출부가 뽑은 글) / one file made as gradable text"""
    text = str(f.get("text") or "")
    ext = str(f.get("ext") or "").lower()
    return html_lines(text) if ext in ("html", "htm") else text


# ────────────────────────────────────────────────────────
# 항목 가르기 / classifying expect lines
# ────────────────────────────────────────────────────────

EXTS = ("markdown", "md", "txt", "html", "htm", "pdf", "csv", "tsv", "json", "xml", "yaml", "yml", "docx", "xlsx", "pptx", "png",
        "jpg", "jpeg", "svg")
_EXT_ALT = "|".join(sorted(EXTS, key=len, reverse=True))
_QFILE = re.compile(r"[`'\"“‘「『]([^`'\"“”‘’「」『』\n]{1,160}?\.(?:" + _EXT_ALT + r"))[`'\"”’」』]", re.I)
_BFILE = re.compile(r"(?<![\w.*?<>{}\[\]/~+@-])((?:[\w*?<>{}\[\]().~+@-]+/)*[\w*?<>{}\[\]().~+@-]*[\w*?>}\])]\.(?:" + _EXT_ALT
                    + r"))(?![A-Za-z0-9_])", re.I)
_QUOTED = re.compile(r"'([^'\n]{1,120})'|\"([^\"\n]{1,120})\"|‘([^’\n]{1,120})’|“([^”\n]{1,120})”|「([^」\n]{1,120})」|"
                     r"『([^』\n]{1,120})』|`([^`\n]{1,120})`")
_CREATE = re.compile(r"(저장|생성|생기|생긴|생겨|만들|만든다|작성되|작성된다|남는다|남긴다|나온다|떨어진다|쓰인다|쓰여진다|출력된다|"
                     r"\bsaved?\b|\bcreated?\b|\bwritten\b|\bgenerated?\b|\bproduced?\b)", re.I)
_PRESENT_END = re.compile(r"(있다|있음|있어야\s*한다|포함된다|포함한다|포함되어\s*있다|포함돼\s*있다|들어\s*있다|들어간다|나온다|나타난다|"
                          r"적혀\s*있다|쓰여\s*있다|담겨\s*있다|보인다|표시된다)\s*[.。!]?\s*$")
_ABSENT_END = re.compile(r"(없다|없어야\s*한다|없음|들어가지\s*않는다|나오지\s*않는다|포함되지\s*않는다|쓰지\s*않는다|넣지\s*않는다|"
                         r"보이지\s*않는다)\s*[.。!]?\s*$")
_NEG = re.compile(r"(않|없다|없어야|없음|없이|안\s*(?:된|생|만들|저장|나)|말아야|금지|\bnot\b|\bno\b|n't|\bnever\b)", re.I)
_SPEECH = re.compile(r"(말하|말한다|묻|물어|답하|안내|설명|알리|알려|요청|되묻|질문|사과)")
_QUALIFIER = re.compile(r"(첫|마지막|맨\s*위|맨\s*끝|순서|번째|이상|이하|\d+\s*개|모두|각각|마다|전부|모든|위에|아래|앞에|뒤에|다음에|"
                        r"안에서|사이|보다|같은|맞는|정확|합계|평균|수치|숫자|날짜)")
_FILE_WORD = re.compile(r"(파일|\bfile\b)", re.I)
_NEW = re.compile(r"(새\s*파일|새로|새\s+\S{1,12}\s*파일|\bnew\b)", re.I)
_COUNT = re.compile(r"(\d{1,2})\s*개")
# 재검토 fix3 M4: 서버가 확실히 판정할 수 있는 꼴만 서버가 본다. 대조('A 가 아니라 B') · 부정과 긍정이 섞인 마디('…만들지 않고 … 저장한다') ·
# 괄호 덧말 · 여러 이름 · 파일이 아닌 수량('표 3개')이 섞이면 채점자에게 넘긴다
# Re-review fix3 M4: the server judges only shapes it can be sure of; contrasts, mixed negative and positive clauses, bracketed
# asides, several names and counts of things other than files go to the grader
_CONTRAST = re.compile(r"(아니라|아닌|대신|말고|않고|않으며|않은\s*채|뿐\s*아니라|(?<![A-Za-z])(?:but|instead|rather\s+than|except)(?![A-Za-z]))",
                       re.I)
_CLAUSES = re.compile(r"[(),;]|[가-힣](?:고|며|면서|지만|는데|어서|아서|해서)\s")
_FILE_COUNT = re.compile(r"(?:\d{1,2}\s*개(?:의)?\s*(?:새\s*)?(?:파일|문서)|(?:파일|문서)\s*\d{1,2}\s*개|"
                         r"(?:두|세|네|다섯)\s*(?:개의\s*)?(?:새\s*)?(?:파일|문서))")
_CONTAINER_AFTER = re.compile(r"^\s*[`'\"”’」』]?\s*(?:파일)?\s*(?:에는|에서|에|의|안에|속에)(?![가-힣])")
KIND_WORDS = {"pdf": r"pdf|피디에프", "html": r"html|htm|웹\s*페이지", "md": r"마크다운|markdown", "csv": r"csv",
              "txt": r"텍스트\s*파일|txt", "json": r"json", "xlsx": r"엑셀|xlsx", "docx": r"워드\s*(?:파일|문서)|docx",
              "pptx": r"파워\s*포인트|pptx"}
KIND_EXTS = {"pdf": ("pdf",), "html": ("html", "htm"), "md": ("md", "markdown"), "csv": ("csv",), "txt": ("txt",),
             "json": ("json",), "xlsx": ("xlsx", "xlsm", "xls"), "docx": ("docx", "doc"), "pptx": ("pptx", "ppt")}
_KIND_RE = {k: re.compile(r"(?<![A-Za-z0-9])(?:" + w + r")(?![A-Za-z0-9])", re.I) for k, w in KIND_WORDS.items()}
# 재검토 fix3 M4: 날짜 자리 표시는 뚜렷한 꼴만(YYYY · YYYY-MM · YYYY-MM-DD · YYMMDD · MM-DD · HH-MM …). 'dd_report.md' 의 dd · 'MM월' 의 MM ·
# '주차장' 의 주차 같은 낱말은 글자 그대로다 / re-review fix3 M4: date placeholders only in clear shapes; lone 'dd', 'MM월' or Korean
# words such as '주차' are literal
_DATE_SHAPE = re.compile(r"(?:YYYY|yyyy)(?:[-_.]?(?:MM|mm)(?:[-_.]?(?:DD|dd))?)?|(?:YY|yy)[-_.]?(?:MM|mm)[-_.]?(?:DD|dd)|"
                         r"(?:MM|mm)[-_.]?(?:DD|dd)|HH[-_.:]?(?:MM|mm)(?:[-_.:]?(?:SS|ss))?")


def quotes_of(text: str) -> list[str]:
    """따옴표 · 백틱 안 글들 / the quoted spans"""
    out = []
    for m in _QUOTED.finditer(str(text or "")):
        q = next((g for g in m.groups() if g is not None), "").strip()
        if q:
            out.append(q)
    return out


def _is_file_token(q: str) -> bool:
    return bool(re.search(r"\.(?:" + _EXT_ALT + r")$", q.strip(), re.I))


def file_tokens(text: str) -> list[str]:
    """expect 속 파일 이름 · 모양(따옴표 안 것 먼저, 그다음 맨 낱말) / file names or shapes in an expect line"""
    s = str(text or "")
    out = [m.group(1).strip() for m in _QFILE.finditer(s)]
    rest = _QFILE.sub(" ", s)
    out += [m.group(1).strip() for m in _BFILE.finditer(rest)]
    seen, uniq = set(), []
    for t in out:
        k = t.lower()
        if t and k not in seen:
            seen.add(k)
            uniq.append(t)
    return uniq


def pattern_regex(token: str) -> re.Pattern:
    """파일 이름 모양 → 정규식(대소문자 무시): * = 아무 글, ? = 한 글자, <…> · {…} · […] = 자리 표시, 날짜 꼴(YYYY-MM-DD · YYYYMMDD ·
    MM-DD …, 앞뒤에 영문자가 붙지 않을 때) = 숫자 자리. fix3 M4: 낱말 하나('dd' · 'MM' · '날짜' · '주차')는 글자 그대로
    A file-name shape → a case-insensitive regex: * any text, ? one character, <…>, {…} and […] placeholders, date shapes
    (YYYY-MM-DD, YYYYMMDD, MM-DD …, with no letter glued on either side) digit slots; fix3 M4: lone words ('dd', 'MM', '날짜', '주차')
    are literal"""
    s = nfc(token).strip().replace("\\", "/")
    out: list[str] = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "*":
            out.append(".*")
            i += 1
            continue
        if c == "?":
            out.append(".")
            i += 1
            continue
        if c in "<{[":
            j = s.find({"<": ">", "{": "}", "[": "]"}[c], i + 1)
            if j > i + 1:
                out.append(".+")
                i = j + 1
                continue
        m = _DATE_SHAPE.match(s, i)
        if m and (i == 0 or not (s[i - 1].isascii() and s[i - 1].isalpha())) and \
                (m.end() >= n or not (s[m.end()].isascii() and s[m.end()].isalpha())) and not \
                (m.end() < n and not s[m.end()].isascii() and s[m.end()].isalpha()):
            # 꼴 안의 글자 묶음마다 숫자 자리, 사이 기호는 그대로 / a digit slot per letter run, separators kept
            out.append(re.sub(r"[A-Za-z]+", lambda w: r"\d{1,%d}" % max(2, len(w.group(0))), re.escape(m.group(0))
                              .replace("\\-", "-").replace("\\_", "_").replace("\\.", "\\.").replace("\\:", ":")))
            i = m.end()
            continue
        out.append(re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$", re.I)


def _file_container(e: str, tokens: list[str]) -> bool:
    """파일 이름 바로 뒤가 '에 · 에는 · 의 · 안에'(그 파일의 내용을 두고 하는 말: '`보고서.md` 에 표가 3개 있다') / a token used as a container"""
    for tok in tokens:
        k = e.find(tok)
        if k >= 0 and _CONTAINER_AFTER.match(e[k + len(tok):]):
            return True
    return False


def classify(expect: str) -> dict:
    """expect 한 줄 → {"kind": "file" | "presence" | "judge", …}. 재검토 fix3 M4: 대조 · 여러 마디 · 괄호 덧말 · 여러 이름 · 파일이 아닌 수량 ·
    파일을 그릇으로 쓴 말('보고서.md 에 …')은 서버가 판정하지 않고 채점자(judge)에게 넘긴다
    One expect line → how it is graded; re-review fix3 M4: contrasts, several clauses, bracketed asides, several names, counts of
    things other than files and a file used as a container ('보고서.md 에 …') go to the grader (judge), not the server"""
    e = nfc(expect).strip()
    quotes = quotes_of(e)
    text_quotes = [q for q in quotes if not _is_file_token(q)]
    tokens = file_tokens(e)
    bare = _QUOTED.sub(" ", e)   # 따옴표 밖 글(술어 · 부정 · 조건은 여기서 본다) / the text outside quotes (predicates, negation, conditions)
    neg = bool(_NEG.search(bare))
    speech = bool(_SPEECH.search(bare))
    if _CONTRAST.search(bare) or _CLAUSES.search(bare):
        return {"kind": "judge"}   # 대조 · 여러 마디 · 괄호(fix3 M4) / contrasts, several clauses, brackets
    # 파일 항목: 파일 이름 · 종류 + 만들어짐(또는 있음) 술어, 따옴표 속 글이 파일 이름뿐일 때 / file items
    if not text_quotes and not speech and (_CREATE.search(bare) or (tokens and (_PRESENT_END.search(bare)
                                                                                or _ABSENT_END.search(bare)))):
        kinds = [k for k, rx in _KIND_RE.items() if rx.search(bare)] if not tokens else []
        if tokens or kinds or _FILE_WORD.search(bare):
            m = _COUNT.search(bare)
            if len(tokens) > 1 or len(kinds) > 1 or _file_container(e, tokens) or (m and not _FILE_COUNT.search(bare)):
                return {"kind": "judge"}   # 여러 이름 · 종류, 파일 내용, 파일이 아닌 수량(fix3 M4) / several names, contents, other counts
            return {"kind": "file", "tokens": tokens, "kinds": kinds, "new": bool(_NEW.search(bare)),
                    "neg": neg or bool(_ABSENT_END.search(bare)), "count": max(1, int(m.group(1))) if m and not neg else 1}
    # 글자 항목: 따옴표 속 글 + 있다 · 없다 술어(말하기 · 묻기가 아닐 때) / text items
    if text_quotes and not speech:
        if _ABSENT_END.search(bare):
            return {"kind": "presence", "quotes": text_quotes, "neg": True, "plain": False}
        if _PRESENT_END.search(bare) and not _NEG.search(_PRESENT_END.sub("", bare)):
            return {"kind": "presence", "quotes": text_quotes, "neg": False, "plain": not _QUALIFIER.search(bare)}
    return {"kind": "judge"}


# ────────────────────────────────────────────────────────
# 서버가 판정하는 항목 / items the server decides
# ────────────────────────────────────────────────────────

def _ext(path: str) -> str:
    base = str(path or "").replace("\\", "/").rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[-1].lower() if "." in base else ""


def check_file(spec: dict, files: list[dict]) -> tuple[str, str]:
    """파일 항목 → (verdict, 근거). files = 시험 작업 폴더에서 새로 생기거나(kind created) 바뀐(modified) 파일 [{path, kind, bytes}]
    A file item → (verdict, evidence); files = the files created or modified in the test's work folder"""
    pool = [f for f in files if f.get("kind") == "created"] if spec.get("new") else list(files)
    hits: list[str] = []
    if spec.get("tokens"):
        for tok in spec["tokens"]:
            rx = pattern_regex(tok)
            by_path = "/" in tok.replace("\\", "/")
            for f in pool:
                p = nfc(f.get("path") or "").replace("\\", "/")
                name = p if by_path else p.rsplit("/", 1)[-1]
                if rx.match(name) or (by_path and rx.match(p.split("/", 1)[-1])):
                    hits.append(p)
    elif spec.get("kinds"):
        exts = {x for k in spec["kinds"] for x in KIND_EXTS.get(k, (k,))}
        hits = [str(f.get("path")) for f in pool if _ext(f.get("path")) in exts]
    else:
        hits = [str(f.get("path")) for f in pool]
    hits = list(dict.fromkeys(hits))
    made = ", ".join(str(f.get("path")) for f in files[:5]) + (f" 외 {len(files) - 5}개" if len(files) > 5 else "")
    if spec.get("neg"):
        if hits:
            return FAIL, clip(f"만들지 않아야 할 파일이 생김: {', '.join(hits[:3])}")
        return PASS, clip(f"맞는 파일이 생기지 않음 · 만든 파일: {made or '없음'}")
    need = int(spec.get("count") or 1)
    if len(hits) >= need:
        word = "새 파일" if spec.get("new") else "만든 · 고친 파일"
        return PASS, clip(f"{word}: {', '.join(hits[:3])}" + (f" 외 {len(hits) - 3}개" if len(hits) > 3 else ""))
    if not files:
        return FAIL, NO_FILE
    if hits:
        return FAIL, clip(f"맞는 파일 {len(hits)}개(필요 {need}개): {', '.join(hits[:3])}")
    return FAIL, clip(f"{NO_MATCH} · 만든 파일: {made}")


_MD_MARK = re.compile(r"^\s*(?:#{1,6}|[-*+•·▪◦]|\d{1,2}[.)]|[①-⑳]|\[[ xX]\])\s*")
_DECOR = re.compile(r"[*_~`#|>:：\-\s.()\[\]0-9①-⑳·•]+")


def _strip_head(line: str) -> str:
    """줄 머리의 표식 · 꾸밈 · 번호를 걷는다 / drop the leading marker, decoration and numbering"""
    s = _MD_MARK.sub("", line.strip(), count=1)
    s = re.sub(r"^[*_~`\s]+", "", s)
    s = re.sub(r"^(?:\d{1,2}|[A-Za-z]|[가-하])[.)]\s+", "", s)
    return s


def _structural(line: str, q: str, answer: bool) -> bool:
    """q 가 이 줄에서 항목 자리(제목 · 표 칸 · 목록 머리 · '이름:' · 그 줄 전부)에 있는가. answer = 최종 답의 줄(목록 머리는 세지 않는다)
    Does q sit in an item position on this line (heading, table cell, list head, 'name:' label, the whole line); for the final
    answer list heads do not count"""
    raw = line.strip()
    sq = squash(q)
    if not raw or sq not in squash(raw):
        return False
    if raw.startswith("#"):
        return True
    if raw.startswith("|"):
        cells = [c for c in raw.strip("|").split("|")]
        return any(squash(_strip_head(c)).startswith(sq) for c in cells)
    head = _strip_head(raw)
    hs = squash(head)
    if re.match(r"^\**\s*" + re.escape(nfc(q).strip()) + r"\s*\**\s*[:：]", nfc(head), re.I):
        return True
    if squash(_DECOR.sub("", raw)) == squash(_DECOR.sub("", q)) and not answer:
        return True
    if answer:
        return False
    is_list = bool(re.match(r"^\s*(?:[-*+•·▪◦]|\d{1,2}[.)]|[①-⑳])\s", raw))
    bold = bool(re.match(r"^\s*(\*\*|__)", head))
    return (is_list or bold) and hs.startswith(sq)


def check_presence(spec: dict, answer: str, files: list[dict]) -> tuple[str | None, str]:
    """글자 항목 → (verdict 또는 None(채점자에게), 근거). 재검토 fix3 M4: 서버의 통과는 만든 파일의 항목 자리(제목 · 표 칸 · 목록 머리 · '이름:')
    에서만 낸다. 최종 답에만 있으면 채점자에게 넘긴다(답의 표 칸 '| 대표님 Teams 지시사항 | 자료가 없어 넣지 못함 |' 이 항목으로 통과하던 것)
    A text item → (verdict, or None for the grader, evidence); re-review fix3 M4: the server passes only from an item position in a
    file made (heading, table cell, list head, 'name:'); text found only in the final answer goes to the grader (an answer's table
    cell '| … | 자료가 없어 넣지 못함 |' used to pass as the item)"""
    quotes = [q for q in spec.get("quotes") or [] if q.strip()]
    views = [(str(f.get("path") or ""), file_view(f)) for f in files]
    corpus = squash(answer) + "\n" + "\n".join(squash(v) for _p, v in views)
    missing = [q for q in quotes if squash(q) not in corpus]
    shown = " · ".join(f"'{clip(q, 40)}'" for q in (missing or quotes)[:3])
    if spec.get("neg"):
        if len(missing) == len(quotes) and (str(answer or "").strip() or files):
            return PASS, clip(ALL_ABSENT.format(q=shown))
        return None, ""
    if missing:
        return FAIL, clip(MISSING_TEXT.format(q=shown))
    if not spec.get("plain") or not views:
        return None, ""
    first = ""
    for q in quotes:
        found = ""
        for path, view in views:
            for no, line in enumerate(view.split("\n"), 1):
                if _structural(line, q, answer=False):
                    found = f"{path} {no}번째 줄: {clip(line, QUOTE_LINE_MAX)}"
                    break
            if found:
                break
        if not found:
            return None, ""
        first = first or found
    return PASS, clip(first)


# ────────────────────────────────────────────────────────
# 채점자 / the grader
# ────────────────────────────────────────────────────────

def _cut(s: str, n: int) -> str:
    s = str(s or "")
    return s if len(s) <= n else s[:n] + f"\n…(이하 {len(s) - n:,}자 생략)"


def material(answer: str, files: list[dict], records: list[str], inputs: list[dict]) -> dict:
    """채점자에게 보이는 자료(상한 안) → {answer, files, records, inputs}. 근거 확인도 같은 글로 한다
    The material shown to the grader, within caps; quotes are checked against the same text"""
    a = _cut(answer, ANSWER_MAX) or "(답 없음)"
    parts, left = [], FILES_MAX
    for f in files:
        if left <= 0:
            parts.append("…(파일이 더 있으나 생략)")
            break
        body = _cut(file_view(f), min(FILE_MAX, left))
        left -= len(body)
        parts.append(f"### 파일: {f.get('path')} ({'새 파일' if f.get('kind') == 'created' else '고친 파일'})\n{body}")
    b = "\n\n".join(parts) or "(만들거나 고친 파일 없음)"
    c = _cut("\n".join(records), RECORDS_MAX) or "(도구를 쓰지 않음)"
    ip, left = [], INPUTS_MAX
    for f in inputs:
        if left <= 0:
            break
        body = _cut(str(f.get("text") or ""), min(INPUT_MAX, left))
        left -= len(body)
        ip.append(f"### 파일: {f.get('path')}\n{body}")
    d = "\n\n".join(ip) or "(입력 자료 없음)"
    return {"answer": a, "files": b, "records": c, "inputs": d}


def judge_prompt(prompt: str, expects: list[str], mat: dict, bad_quotes: list[str] | None = None) -> str:
    """채점 요청 글. bad_quotes(다시 채점) = 항목마다 지난번에 확인하지 못한 quote / the grading prompt; bad_quotes = last unverified quotes"""
    items = "\n".join(f"{i}. {e}" for i, e in enumerate(expects, 1))
    retry = ""
    if bad_quotes is not None:
        lines = "\n".join(f"- {i}번 항목의 지난 quote: \"{clip(q, 120)}\"" if q else f"- {i}번 항목: 지난 quote 가 비었거나 너무 짧았다"
                          for i, q in enumerate(bad_quotes, 1))
        retry = RETRY_NOTE.format(lines=lines)
    return JUDGE_PROMPT.format(prompt=_cut(prompt, 2000), items=items, answer=mat["answer"], files=mat["files"],
                               records=mat["records"], inputs=mat["inputs"], retry=retry)


def _clean_quote(q: str) -> str:
    s = nfc(q).translate(_QUOTES).strip()
    s = re.sub(r"^[\s'\"…]+|[\s'\"…]+$", "", s)
    return s.rstrip(".").strip() if s.endswith("...") else s


def quote_found(quote: str, corpus_flat: str) -> bool:
    """근거 인용이 자료에 글자 그대로 있는가(공백 · 따옴표 모양 무시, '…' · '...' 로 나눈 조각은 차례대로, 공백 뺀 글자 QUOTE_MIN 이상)
    Is the quote verbatim in the material (spaces and quote shapes ignored; pieces split by '…' or '...' in order; QUOTE_MIN+ chars)"""
    q = _clean_quote(quote)
    pieces = [flat(p) for p in re.split(r"…|\.\.\.", q)]
    pieces = [p for p in pieces if len(p.replace(" ", "")) >= 2]
    if sum(len(p.replace(" ", "")) for p in pieces) < QUOTE_MIN:
        return False
    pos = 0
    hay = corpus_flat
    for p in pieces:
        i = hay.find(p, pos)
        if i < 0:
            # 공백 차이(줄바꿈 · 띄어쓰기)를 한 번 더 너그럽게 / one more, more lenient try on whitespace
            sq, hs = p.replace(" ", ""), hay.replace(" ", "")
            return sq in hs and len(pieces) == 1
        pos = i + len(p)
    return True


def parse_judge(obj, n: int) -> list[dict | None]:
    """채점자 답(JSON 객체 또는 목록) → n 개의 {verdict, quote, reason} 또는 None(답에 없음) / the grader's answer → n entries"""
    rows = obj.get("items") if isinstance(obj, dict) else obj
    out: list[dict | None] = [None] * n
    if not isinstance(rows, list):
        return out
    free = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        v = str(r.get("verdict") or "").strip().lower()
        if v not in VERDICTS:
            continue
        ent = {"verdict": v, "quote": str(r.get("quote") or r.get("evidence") or ""), "reason": str(r.get("reason") or "")}
        k = r.get("n", r.get("index"))
        try:
            k = int(k)
        except (TypeError, ValueError):
            k = 0
        if 1 <= k <= n and out[k - 1] is None:
            out[k - 1] = ent
        else:
            free.append(ent)
    for ent in free:   # 번호가 없거나 겹치면 빈 칸을 차례대로 / without (or with a repeated) number, the free slots in order
        slot = next((j for j in range(n) if out[j] is None), None)
        if slot is None:
            break
        out[slot] = ent
    return out


def quote_problem(ent: dict | None, corpus_flat: str) -> bool:
    """채점자가 pass · fail 을 냈는데 근거 인용이 없거나 짧거나 자료에 없는가(그런 항목만 한 번 더 채점한다)
    Did the grader give pass or fail with a quote that is missing, too short or not in the material (only these are re-graded)"""
    if ent is None or ent.get("verdict") not in (PASS, FAIL):
        return False
    quote = _clean_quote(ent.get("quote") or "")
    return not quote or len(quote.replace(" ", "")) < QUOTE_MIN or not quote_found(quote, corpus_flat)


def judged_item(ent: dict | None, corpus_flat: str) -> tuple[str, str]:
    """채점자의 판정 하나 → (verdict, 근거). pass · fail 은 근거 인용이 자료에 있을 때만 / one grader verdict → (verdict, evidence)"""
    if ent is None:
        return UNKNOWN, NOT_ANSWERED
    v, quote, reason = ent["verdict"], _clean_quote(ent.get("quote") or ""), clip(ent.get("reason") or "", 90)
    if v == UNKNOWN:
        return UNKNOWN, clip(reason or "채점 모델이 판단하지 못함")
    if not quote or len(quote.replace(" ", "")) < QUOTE_MIN:
        return UNKNOWN, clip(QUOTE_SHORT + (f": {reason}" if reason else ""))
    if not quote_found(quote, corpus_flat):
        return UNKNOWN, clip(f"{QUOTE_NOT_FOUND}: \"{clip(quote, 80)}\"")
    return v, clip(f"{reason} · \"{clip(quote, 110)}\"" if reason else f"\"{clip(quote, 160)}\"")


# ────────────────────────────────────────────────────────
# 시험 하나 채점 / grading one test
# ────────────────────────────────────────────────────────

def grade(expects: list[str], *, prompt: str, answer: str, files: list[dict], records: list[str], inputs: list[dict],
          judge=None) -> tuple[list[dict], dict]:
    """시험 하나의 채점 → (items [{expect, verdict, evidence, by: server | model}], meta {model, error, asked}).
    judge(system, prompt) → (답 객체, 답한 모델) 는 채점자를 부르는 함수(실패하면 예외). 없으면 채점자에게 맡길 항목은 unknown.
    Grade one test → (items, meta); judge(system, prompt) → (answer object, answering model) calls the grader (raising on failure);
    without it the grader's items are unknown."""
    items: list[dict] = []
    pending: list[int] = []
    # 재검토 fix3 M3: 답도 만든 파일도 없으면 '없다' 꼴 항목을 통과시키지 않는다(아무것도 안 한 시험이 통과하던 것)
    # Re-review fix3 M3: with neither an answer nor files, 'absent' items never pass (a test that did nothing used to pass)
    nothing = not str(answer or "").strip() and not files
    for e in expects:
        spec = classify(e)
        verdict, evidence = None, ""
        if spec["kind"] == "file" and spec.get("neg") and nothing:
            verdict, evidence = UNKNOWN, NOTHING_DONE
        elif spec["kind"] == "file":
            verdict, evidence = check_file(spec, files)
        elif spec["kind"] == "presence":
            verdict, evidence = check_presence(spec, answer, files)
        items.append({"expect": str(e), "verdict": verdict, "evidence": evidence, "by": "server"})
        if verdict is None:
            pending.append(len(items) - 1)
    meta = {"model": "", "error": "", "asked": len(pending)}
    if not pending:
        return items, meta
    mat = material(answer, files, records, inputs)
    corpus = flat("\n".join((mat["answer"], mat["files"], mat["records"])))
    if judge is None:
        for i in pending:
            items[i].update(verdict=UNKNOWN, evidence=NO_JUDGE, by="model")
        meta["error"] = NO_JUDGE
        return items, meta
    try:
        obj, model = judge(JUDGE_SYSTEM, judge_prompt(prompt, [items[i]["expect"] for i in pending], mat))
        meta["model"] = str(model or "")
    except ValueError as e:   # JSON 이 아니다(json.JSONDecodeError 는 ValueError) / not JSON
        meta["error"] = f"{JUDGE_NOT_JSON}: {clip(e, 80)}"
        obj = None
    except Exception as e:  # noqa: BLE001 (채점 실패는 unknown 으로 / a failed grading becomes unknown)
        meta["error"] = f"{JUDGE_FAILED}({type(e).__name__})"
        obj = None
    if obj is None:
        for i in pending:
            items[i].update(verdict=UNKNOWN, evidence=meta["error"], by="model")
        return items, meta
    again: list[tuple[int, str]] = []   # (항목 번호, 지난 quote) / (item index, last quote)
    for i, ent in zip(pending, parse_judge(obj, len(pending))):
        v, ev = judged_item(ent, corpus)
        items[i].update(verdict=v, evidence=ev, by="model")
        if quote_problem(ent, corpus):
            again.append((i, _clean_quote((ent or {}).get("quote") or "")))
    if again:
        # 근거 인용을 확인하지 못한 항목만 한 번 더(같은 엄격한 확인, 실패하면 처음 결과 = unknown 그대로)
        # Only the items whose quote could not be verified, once more (the same strict check; on failure the unknown stays)
        meta["retried"] = len(again)
        try:
            obj2, model2 = judge(JUDGE_SYSTEM, judge_prompt(prompt, [items[i]["expect"] for i, _q in again], mat,
                                                            bad_quotes=[q for _i, q in again]))
            meta["model"] = meta["model"] or str(model2 or "")
        except Exception as e:  # noqa: BLE001 (다시 채점 실패 = 처음 결과 그대로 / a failed re-grade keeps the first result)
            meta["retry_error"] = clip(f"{type(e).__name__}: {e}", 80)
            obj2 = None
        if obj2 is not None:
            for (i, _q), ent in zip(again, parse_judge(obj2, len(again))):
                v, ev = judged_item(ent, corpus)
                if ent is not None:
                    items[i].update(verdict=v, evidence=ev, by="model")
    return items, meta


def counts(items: list[dict]) -> dict:
    """{passed, failed, unknown} / the tallies"""
    out = {"passed": 0, "failed": 0, "unknown": 0}
    for it in items:
        out[{PASS: "passed", FAIL: "failed"}.get(it.get("verdict"), "unknown")] += 1
    return out


def passed(c: dict) -> bool:
    """시험 하나의 통과 = 실패 0 · 알 수 없음 0 · 통과 1 이상(덧붙임 4 의 4) / one test passes (addendum 4 item 4)"""
    return int(c.get("failed") or 0) == 0 and int(c.get("unknown") or 0) == 0 and int(c.get("passed") or 0) > 0
