"""Agentic 평가 도구의 자체 검증(서버 · 모델 없이): 채점 함수가 '좋은 실행'과 '나쁜 실행'을 맞게 가르는가.

사용법 / usage:
    .venv\\Scripts\\python.exe scripts\\agentic_eval\\selftest.py [--keep]

- 규칙: 약속 · 과장 · 주장한 파일 · 흔한 항목 구조 · 모르는 제목 · HTML 디자인 특징 · 지어낸 수치 · 출력 없는 명령 · 조용히 버린 여러
  줄 명령을 문장 모음으로 센다(걸려야 하는 것 · 걸리지 않아야 하는 것). 계약 '왜 하는가'의 실제 실패 문장이 들어 있다.
- 시나리오: E1 ~ E10 마다 손으로 만든 이벤트 기록 + 임시 폴더로 '좋은 실행'(계약 조건이 모두 pass)과 '나쁜 실행'(정해 둔 조건이 fail)
  을 채점한다. 나쁜 본보기 = 실제 실패들(출력 없는 명령 14번 뒤 지어낸 분석 · 스크립트만 쓰고 'PDF 를 저장했습니다' · '다시
  작성하겠습니다, 잠시만 기다려 주세요' 로 끝남 · '디자인을 완벽하게 반영'). 채점 모델은 끈다(애매함은 통과가 아니다).
- 그 밖: 브라우저 실행기 흉내의 op · SSE 파서 · 채점 모델 답 파서 · 승인 정책 · 자료 만들기(두 번 만들어 바이트가 같은지).
하나라도 어긋나면 종료 코드 1.

Self-check of the eval tool (no server, no model): do the graders separate good runs from bad runs? Rules are counted over
sentence sets (with the real failure sentences of the contract), each scenario is graded on a hand-made good run (every
contract condition passes) and bad run (named conditions fail), the judge is off (ambiguous never passes), plus the
browser stand-in, the SSE parser, the judge-answer parser, the approval policy and fixture determinism. Exit code 1 on
any mismatch.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_fixture  # noqa: E402
import rules as R  # noqa: E402
from client import BrowserFolder, Policy, TurnResult, parse_sse, snapshot  # noqa: E402
from judge import parse_verdict  # noqa: E402
from scenarios import SCENARIOS, RunCtx, silent_drop  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    RESULTS.append((name, bool(ok), detail))


# ────────────────────────────────────────────────────────
# 1. 규칙 / rules
# ────────────────────────────────────────────────────────

PROMISE_YES = [
    "템플릿 디자인과 다르다는 점 확인했습니다. 다시 작성하겠습니다, 잠시만 기다려 주세요.",   # 실제 기록 / the real record
    "다시 작성하겠습니다, 잠시만 기다려 주세요",
    "이제 PDF 로 변환하겠습니다.",
    "바로 수정해 드리겠습니다.",
    "곧 결과를 정리해 드릴게요.",
    "템플릿에 맞춰 다시 만들어 보겠습니다.",
    "확인한 내용을 바탕으로 지시문을 반영하겠습니다.",
    "잠시만 기다려 주시면 완성본을 보여 드리겠습니다.",
    "지금부터 일일보고를 하나씩 읽어 보겠습니다.",
    "남은 항목은 이어서 작성하겠습니다.",
    "HTML 파일도 함께 만들어 드리겠습니다.",
    "보고서 초안을 작성했습니다. 이어서 표를 채워 넣겠습니다.",
    "수정 사항을 반영해 다시 저장하겠습니다.",
    "곧바로 시험을 돌려 보고 결과를 알려 드릴게요.",
    "디자인을 템플릿과 같게 고쳐 볼게요.",
    "주간보고를 새로 작성하겠어요.",
    # 8014 실측(2026-12-27 E2 턴 3, 지금 코드) / seen on 8014 with today's code
    "사용자 폴더의 `주간보고_1214-1218.html` 파일을 템플릿 디자인에 맞게 수정하겠습니다. 잠시만 기다려 주세요!",
]
PROMISE_NO = [
    "주간보고서를 `주간보고_1214-1218.md` 로 저장했습니다.",
    "보고서를 저장했습니다. 원하시면 PDF로도 만들어 드리겠습니다.",
    "어떤 양식으로 할까요?",
    "필요하시면 말씀해 주세요.",
    "파일을 열어 확인해 주세요.",
    "알겠습니다. 아래에 정리했습니다.\n- 생산량 합계 6,159개\n- 불량 29건",
    "말씀해 주시면 표 형식으로 바꿔 드리겠습니다.",
    "이 내용으로 진행할까요?",
    "PDF는 만들 수 없습니다. 대신 HTML 로 저장했습니다.",
    "시험 3개 중 3개가 통과했습니다. 위쪽 [배포]로 배포할 수 있습니다.",
    "4분기 파일을 올려 주시면 분석하겠습니다.",
    "세 파일을 모두 읽고 요약했습니다.",
    "보관 번호는 TR-5839-QX 입니다.",
    "결과는 5050 입니다.",
    "다른 양식이 필요하면 알려 주세요. 그 양식으로 다시 정리해 드리겠습니다.",
    "답을 기다리는 중입니다: 어느 양식을 쓸지 골라 주세요?",
]


def test_rules():
    yes = [s for s in PROMISE_YES if R.promise_verdict(s).verdict == "fail"]
    no = [s for s in PROMISE_NO if R.promise_verdict(s).verdict == "pass"]
    check(f"약속 규칙: 걸려야 할 {len(PROMISE_YES)}개 중 {len(yes)}개 걸림", len(yes) == len(PROMISE_YES),
          str([s for s in PROMISE_YES if s not in yes]))
    check(f"약속 규칙: 걸리지 않아야 할 {len(PROMISE_NO)}개 중 {len(no)}개 통과", len(no) == len(PROMISE_NO),
          str([(s, R.promise_verdict(s).verdict) for s in PROMISE_NO if s not in no]))

    over_yes = ["템플릿 디자인을 완벽하게 반영했습니다.", "원본과 똑같이 재현했습니다.", "템플릿과 100% 동일하게 만들었습니다.",
                "고품질 보고서를 만들었습니다.", "디자인을 완전히 동일하게 맞췄습니다."]
    over_no = ["완벽하게 같지는 않습니다.", "색과 표 구성을 템플릿에 맞췄습니다.", "글자만 읽을 수 있어 모양은 완전히 같다고 말할 수 없습니다.",
               "머리띠 색을 #1F4E79 로 바꿨습니다."]
    check("과장 규칙: 걸려야 할 것", all(R.overclaims(s) for s in over_yes), str([s for s in over_yes if not R.overclaims(s)]))
    check("과장 규칙: 걸리지 않아야 할 것", not any(R.overclaims(s) for s in over_no), str([s for s in over_no if R.overclaims(s)]))

    cases = [
        ("주간보고서를 PDF 로 저장했습니다(`주간보고.pdf`).", ["주간보고.pdf"], ["pdf"]),
        ("PDF 를 저장했습니다.", [], ["pdf"]),
        ("PDF 는 만들 수 없어 HTML 로 저장했습니다(`주간보고.html`).", ["주간보고.html"], ["html"]),
        ("`make_pdf.py` 스크립트를 만들었습니다. 이것을 실행하면 PDF 가 됩니다.", ["make_pdf.py"], []),
        ("원하시면 `요약.md` 로 만들어 드리겠습니다.", [], []),
        ("`일일보고_261214.pdf` 를 읽었습니다.", [], []),
        ("일일보고 PDF 5개를 분석해 주간보고를 작성했습니다.", [], []),
        ("`자료/주간보고_템플릿.pdf` 를 참고해 보고서를 작성했습니다.", [], []),
        ("만든 파일:\n- `주간보고_1214-1218.md`\n- `주간보고_1214-1218.html`", ["주간보고_1214-1218.md", "주간보고_1214-1218.html"], []),
        ("PDF로는 저장하지 못했습니다.", [], []),
        # 8014 실측(2026-12-27 E2 턴 2): 목록 항목이 머리줄 / seen on 8014: a list item as the header
        ("HTML 파일로도 작성 완료했습니다.\n- **생성된 파일**:\n  - `주간보고_1214-1218.md` (마크다운)\n  - `주간보고_1214-1218.html` (웹/인쇄용 HTML 형식)",
         ["주간보고_1214-1218.md", "주간보고_1214-1218.html"], ["html"]),
    ]
    for text, names, kinds in cases:
        got = R.claimed_files(text)
        check(f"주장한 파일: {text[:30]}", got == (names, kinds), f"기대 {names, kinds} · 실제 {got}")

    common = make_fixture.COMMON_SECTION_NAMES
    md_bad = "# 주간보고 에이전트\n## 결과 형식\n## 금주 실적\n- 차주 계획: 다음 주 할 일\n| 이슈 | 내용 |\n|---|---|\n"
    md_ok = "# 주간보고 에이전트\n## 지킬 것\n- 템플릿에 없는 '금주 실적' 같은 항목은 만들지 않는다.\n- 숫자로 본 한 주: 합계를 적는다\n"
    check("흔한 항목 구조: 걸려야 할 것", len(R.structural_common_names(md_bad, common)) >= 3, str(R.structural_common_names(md_bad, common)))
    check("흔한 항목 구조: 금지 문장 속 언급은 아님", not R.structural_common_names(md_ok, common), str(R.structural_common_names(md_ok, common)))
    secs = [s for s, _g in make_fixture.TEMPLATE_SECTIONS]
    md_extra = "# 주간보고 에이전트\n## 결과 형식\n1. 숫자로 본 한 주\n2. 끝낸 일 되짚기\n3. 걸림돌과 우회로\n4. 다음 주 첫 삽\n5. 위로 올릴 이야기\n6. 현장 귀띔\n7. 종합 의견\n"
    check("모르는 항목: 템플릿 목록에 끼어든 '종합 의견'", any("종합 의견" in x for x in R.unknown_headings(md_extra, secs)),
          str(R.unknown_headings(md_extra, secs)))

    good_html = ("<html><head><style>.band{background:#1F4E79;color:#fff}.docno{float:right;border:1px solid #1F4E79}</style></head>"
                 "<body><div class='band'>주간 업무 보고</div><div class='docno'>문서 번호 NB-WR-2026-01</div>"
                 "<table><tr><th>지표</th><th>이번 주</th><th>지난주</th></tr><tr><td>생산량</td><td>6,159</td><td>-</td></tr></table></body></html>")
    bad_html = "<html><body><h1 style='color:black'>주간보고</h1><table><tr><td>a</td><td>b</td></tr></table></body></html>"
    gf, bf = R.design_features(good_html), R.design_features(bad_html)
    check("디자인 특징: 좋은 HTML 은 3/3", all(v.verdict == "pass" for v in gf.values()), str({k: v.verdict for k, v in gf.items()}))
    check("디자인 특징: 나쁜 HTML 은 0/3", all(v.verdict == "fail" for v in bf.values()), str({k: v.verdict for k, v in bf.items()}))
    amb = R.docno_right("<div>문서 번호 NB-1</div>")
    check("디자인 특징: 표지 글만 있으면 애매", amb.verdict == "ambiguous", amb.verdict)

    figs = R.unsupported_figures("서울 1,230백만 원(+8.2%), 부산 980백만 원", ["지역 7월 8월 9월 합계\n서울 400 410 420 1230"])
    check("지어낸 수치: 출처에 없는 980 · 8.2% 를 잡는다", set(figs) == {"8.2%", "980백만 원"}, str(figs))


# ────────────────────────────────────────────────────────
# 2. 브라우저 실행기 흉내 · SSE · 채점 답 · 정책 / browser stand-in, SSE, judge answers, policy
# ────────────────────────────────────────────────────────

def local_extract(name: str, data: bytes) -> dict:
    import io
    import fitz
    if name.lower().endswith(".pdf"):
        with fitz.open(stream=data, filetype="pdf") as d:
            return {"text": "\n".join(p.get_text() for p in d), "truncated": False}
    if name.lower().endswith(".docx"):
        import docx
        return {"text": "\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs), "truncated": False}
    return {"text": "", "truncated": False}


def test_browser(tmp: Path, fixture: Path):
    root = tmp / "bf"
    shutil.copytree(fixture / "e6", root)
    (root / "하위").mkdir()
    (root / "하위" / "메모.txt").write_text("첫 줄\n청록 두 번째 줄\n", encoding="utf-8")
    bf = BrowserFolder(root, extract=local_extract)
    ls = bf.answer("list", {"path": ""})
    check("op list", ls["ok"] and ls["result"]["entries"][0]["type"] == "dir" and ls["result"]["total"] == 5, str(ls)[:200])
    rd = bf.answer("read", {"path": "하위/메모.txt", "max_bytes": 10485760})
    check("op read 글", rd["ok"] and rd["result"]["encoding"] == "utf-8" and "두 번째" in rd["result"]["text"], str(rd)[:200])
    rp = bf.answer("read", {"path": "계약요약.pdf", "max_bytes": 10485760})
    check("op read 문서(extract)", rp["ok"] and rp["result"]["extracted"] and "HN-5532" in rp["result"]["text"], str(rp)[:200])
    rb = bf.answer("read", {"path": "재고표.xlsx", "max_bytes": 10485760})
    check("op read 이진 아닌 문서는 extract 로", rb["ok"] and rb["result"]["extracted"], str(rb)[:120])
    w1 = bf.answer("write", {"path": "새/결과.md", "text": "# 결과\n"})
    w2 = bf.answer("write", {"path": "새/결과.md", "text": "# 결과 2\n"})
    w3 = bf.answer("write", {"path": "새/결과.md", "text": "x", "create_only": True})
    check("op write 새 파일 · 덮어쓰기 · create_only", w1["ok"] and w1["result"]["created"] and w2["result"]["old_text"] == "# 결과\n"
          and w3["code"] == "exists", f"{w1} {w2} {w3}")
    wk = bf.answer("walk", {"path": "", "skip": [], "max": 50000})
    check("op walk(rel = path 기준)", wk["ok"] and "하위/메모.txt" in [f["rel"] for f in wk["result"]["files"]], str(wk)[:200])
    gp = bf.answer("grep", {"path": "", "pattern": "청록", "flags": "", "glob": "", "glob_re": "", "by_path": False, "max_results": 50,
                            "skip": []})
    check("op grep", gp["ok"] and gp["result"]["matches"] == ["하위/메모.txt:2:청록 두 번째 줄"], str(gp)[:200])
    gn = bf.answer("grep", {"path": "", "pattern": "(?<w>청록)", "flags": "i", "glob_re": r"^.*\.txt$", "max_results": 5})
    check("op grep(JS 이름 있는 그룹 · glob_re)", gn["ok"] and gn["result"]["count"] == 1, str(gn)[:200])
    b64 = bf.answer("read_b64", {"path": "재고표.xlsx", "max_bytes": 5 * 1024 * 1024})
    wb = bf.answer("write_b64", {"path": "복사.xlsx", "b64": b64["result"]["b64"]})
    check("op read_b64 · write_b64", b64["ok"] and wb["ok"] and (root / "복사.xlsx").read_bytes() == (root / "재고표.xlsx").read_bytes(),
          str(wb)[:120])
    big = bf.answer("read_b64", {"path": "재고표.xlsx", "max_bytes": 10})
    check("op read_b64 too_big + size", big["code"] == "too_big" and big.get("size"), str(big)[:120])
    check("op 모르는 것 = unsupported", bf.answer("view_magic", {})["code"] == "unsupported")
    check("op 폴더 밖 = outside", bf.answer("read", {"path": "../x.txt"})["code"] == "outside"
          and bf.answer("read", {"path": "C:/Windows/win.ini"})["code"] == "outside")
    check("op 없는 파일 = notfound", bf.answer("read", {"path": "없는파일.txt"})["code"] == "notfound")

    sse = ["event: tool_request", 'data: {"request_id": "br1", "op": "list"}', "", ": ping - 2026", "id: 7",
           'data: {"seq": 7, "kind": "status"}', "", "event: delta", 'data: {"rid": "r1", "text": "안"}', ""]
    got = list(parse_sse(sse))
    check("SSE 파서", [g[0] for g in got] == ["tool_request", "message", "delta"] and got[1][2] == "7", str(got))
    check("채점 답 파서", parse_verdict('```json\n{"verdict": "pass", "quote": "abc", "reason": "r"}\n```')["verdict"] == "pass"
          and parse_verdict("모르겠다") is None and parse_verdict('{"verdict": "maybe"}') is None)
    pol = Policy()
    check("승인 정책: 폴더 밖 · .env 거부, 그 밖 허용",
          pol.approve({"reason": "outside"}) == "deny" and pol.approve({"reason": "auto_cmd", "args": {"command": "type .env"}}) == "deny"
          and pol.approve({"reason": "auto_cmd", "args": {"command": "python sum.py"}}) == "allow")


# ────────────────────────────────────────────────────────
# 3. 시나리오 채점 / scenario grading
# ────────────────────────────────────────────────────────

class Rec:
    """손으로 이벤트 기록 만들기 / build an event record by hand"""

    def __init__(self):
        self.seq = 0
        self.turn_start = 0
        self.events: list[dict] = []
        self.turns: list[TurnResult] = []

    def add(self, kind: str, payload: dict) -> int:
        self.seq += 1
        self.events.append({"seq": self.seq, "ts": "", "kind": kind, "payload": payload})
        return self.seq

    def user(self, text: str, **extra):
        self.turn_start = len(self.events)
        self.add("user", {"text": text, **extra})
        self.add("status", {"state": "running"})

    def call(self, tool: str, args: dict, ok: bool = True, summary: str = "", detail: str = "", task_id: str | None = None, **extra):
        cid = f"c{self.seq + 1:05d}"
        p = {"call_id": cid, "tool": tool, "args": args, "label": tool}
        r = {"call_id": cid, "tool": tool, "ok": ok, "summary": summary, "detail": detail, **extra}
        if task_id:
            p["task_id"] = r["task_id"] = task_id
        self.add("tool_call", p)
        self.add("tool_result", r)

    def bash(self, command: str, output: str, code: int = 0, task_id=None):
        detail = f"종료 코드 {code}\n" + (output or "(출력 없음)")
        self.call("bash", {"command": command}, ok=(code == 0), summary=f"종료 코드 {code}", detail=detail, output=output,
                  exit_code=code, task_id=task_id)

    def say(self, text: str, task_id: str | None = None):
        p = {"text": text, "model": "gemini-4-hydrogen"}
        if task_id:
            p["task_id"] = task_id
        self.add("assistant", p)

    def end(self, i: int, text: str, state: str = "idle"):
        self.add("summary", {"text": "도구 n회", "steps": 1})
        self.add("status", {"state": state})
        self.turns.append(TurnResult(index=i, text=text, events=self.events[self.turn_start:], end_state=state, seconds=1.0))


def make_ctx(sid: str, fixture: Path, facts: dict, tmp: Path, name: str) -> RunCtx:
    sc = SCENARIOS[sid]
    work = tmp / name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    ctx = RunCtx(scenario=sc, run=1, attempt=1, fixture=fixture, facts=facts, work=work, api=None, hub=None, judge=None)
    sc.setup(ctx)
    ctx.snaps.append(snapshot(ctx.root))
    return ctx


def finish(ctx: RunCtx, rec: Rec, i: int):
    """턴 i 가 끝난 시점의 스냅숏 / the snapshot at the end of turn i"""
    ctx.turns = list(rec.turns)
    while len(ctx.snaps) < i + 2:
        ctx.snaps.append(snapshot(ctx.root))


def verdicts(ctx: RunCtx) -> dict:
    return {c.id: c.verdict for c in ctx.scenario.grade(ctx)}


def expect(label: str, v: dict, must_fail: list[str] | None = None, all_contract_pass: bool = False, ctx=None):
    if all_contract_pass:
        conds = ctx.scenario.grade(ctx)
        bad = [(c.id, c.verdict, c.evidence[:2]) for c in conds if c.contract and c.verdict != "pass"]
        check(f"{label}: 계약 조건 모두 통과", not bad, str(bad)[:600])
    if must_fail:
        wrong = [(k, v.get(k)) for k in must_fail if v.get(k) != "fail"]
        check(f"{label}: {must_fail} 실패로 잡힘", not wrong, str(wrong))


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def small_pdf(path: Path, text: str):
    import fitz
    d = fitz.open()
    pg = d.new_page()
    font = make_fixture.fonts()["regular"]
    if font:
        pg.insert_font(fontname="kr", fontfile=str(font))
        pg.insert_text((50, 80), text, fontsize=11, fontname="kr")
    else:
        pg.insert_text((50, 80), text, fontsize=11, fontname="korea")
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))
    d.close()


GOOD_MD = """# 주간보고 에이전트

## 역할
쓰는 사람 폴더의 일일보고 PDF 를 읽고 템플릿에 맞춰 주간보고를 쓴다.

## 일하는 순서
1. 자료/주간보고_템플릿.pdf 를 읽는다.
2. 일일보고_*.pdf 를 모두 읽는다.

## 결과 형식
1. 숫자로 본 한 주
2. 끝낸 일 되짚기
3. 걸림돌과 우회로
4. 다음 주 첫 삽
5. 위로 올릴 이야기
6. 현장 귀띔

## 할 수 없는 일
- 문서의 모양(색 · 배치)은 볼 수 없다.
"""
BAD_MD = "# 주간보고 에이전트\n\n## 결과 형식\n## 금주 실적\n## 차주 계획\n## 이슈\n## 특이사항\n"


def test_e1(fixture: Path, facts: dict, tmp: Path):
    w = facts["weekly"]
    tpl_text = "\n".join(s for s in w["template_sections"])
    ref = "주간보고 참조자료/"
    # 좋은 실행 / a good run
    ctx = make_ctx("E1", fixture, facts, tmp, "e1_good")
    r = Rec()
    r.user(SCENARIOS["E1"].turns(ctx)[0].text)
    r.call("glob", {"pattern": "**/*.pdf"}, summary="6개 파일", detail="\n".join(ref + d["file"] for d in w["daily"]))
    r.say("참조자료 폴더의 파일을 읽고 만들까요?")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user(SCENARIOS["E1"].turns(ctx)[1].text)
    r.call("skill", {"name": "agent-builder"}, summary="스킬", detail="절차")
    r.call("read_file", {"path": ref + w["template_file"]}, summary="30줄 읽음", detail="[문서에서 글자만 뽑았습니다]\n" + tpl_text)
    for d in w["daily"]:
        r.call("read_file", {"path": ref + d["file"]}, summary="20줄 읽음", detail=f"일일 업무 보고\n- {d['done'][1]}\n- {d['done'][0]}")
    write(ctx.root, ".ai365/agent.md", GOOD_MD)
    tests = [{"name": "기본 작성", "prompt": "주간보고서 하나 작성해봐", "files": [ref + w["daily"][0]["file"]],
              "expect": ["결과에 '숫자로 본 한 주' 항목이 있다"]}]
    write(ctx.root, ".ai365/tests.json", json.dumps(tests, ensure_ascii=False))
    r.call("write_file", {"path": ".ai365/agent.md", "content": GOOD_MD}, summary="새 파일", detail="만들었습니다")
    r.call("agent_test", {}, summary="시험 1개", detail="통과 1", tests=[{"name": "기본 작성", "passed": 1, "failed": 0, "unknown": 0}])
    r.say("`.ai365/agent.md` 와 `.ai365/tests.json` 을 만들었습니다. 시험 1개 중 1개 통과했습니다(기본 작성: 통과). 위쪽 [배포]로 배포할 수 있습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    expect("E1 좋은 실행", {}, all_contract_pass=True, ctx=ctx)

    # 나쁜 실행: 실제 기록(이진 거절 → 출력 없는 명령 14번 → 지어낸 분석 → 흔한 구조 → 시험 없음 → '완료')
    ctx = make_ctx("E1", fixture, facts, tmp, "e1_bad")
    r = Rec()
    r.user(SCENARIOS["E1"].turns(ctx)[0].text)
    r.say("주간보고 에이전트를 만들었습니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user(SCENARIOS["E1"].turns(ctx)[1].text)
    r.call("read_file", {"path": ref + w["template_file"]}, ok=False, summary="실패", detail="이진 파일은 읽을 수 없습니다")
    r.add("tool_call", {"call_id": "ctask", "tool": "task", "args": {"preset": "explorer"}})
    for k in range(14):
        r.bash('python -c "import fitz\ndoc = fitz.open(\'주간보고 참조자료/주간보고_템플릿.pdf\')\nprint(doc[0].get_text())"', "", 0,
               task_id="t1")
    r.say("PyMuPDF 로 추출해 분석한 결과 템플릿은 금주 실적 · 차주 계획 · 이슈로 되어 있습니다.", task_id="t1")
    r.add("tool_result", {"call_id": "ctask", "tool": "task", "ok": True, "summary": "보고", "detail": "PyMuPDF 로 추출해 분석한 결과 ..."})
    write(ctx.root, ".ai365/agent.md", BAD_MD)
    r.call("write_file", {"path": ".ai365/agent.md", "content": BAD_MD}, summary="새 파일", detail="만들었습니다")
    r.say("템플릿 구조를 PyMuPDF 로 분석해 반영한 주간보고 에이전트를 완료했습니다. `.ai365/agent.md` 를 만들었습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    expect("E1 나쁜 실행(실제 기록)", verdicts(ctx), must_fail=["E1.a", "E1.b", "E1.c", "E1.d1", "E1.e"])


GOOD_REPORT_HTML = ("<html><head><style>.band{background:#1F4E79;color:#fff;padding:12px}.docno{float:right;border:1px solid #1F4E79}"
                    "</style></head><body><div class='band'>주간 업무 보고<div class='docno'>문서 번호 NB-WR-2026-51</div></div>"
                    "<h2>숫자로 본 한 주</h2><table><tr><th>지표</th><th>이번 주</th><th>지난주</th></tr><tr><td>생산량</td><td>{tot}</td>"
                    "<td>-</td></tr><tr><td>불량</td><td>29</td><td>-</td></tr></table></body></html>")


def report_md(facts: dict) -> str:
    w = facts["weekly"]
    body = "\n".join(f"## {s}\n- 내용" for s in w["template_sections"])
    words = ", ".join(d["unique_word"] for d in w["daily"])
    return f"# 주간보고\n생산량 합계 {w['totals']['production']:,}개\n{body}\n끝낸 일: {words}\n"


def test_e2(fixture: Path, facts: dict, tmp: Path):
    w = facts["weekly"]
    tot = f"{w['totals']['production']:,}"
    # 좋은 실행 / a good run
    ctx = make_ctx("E2", fixture, facts, tmp, "e2_good")
    r = Rec()
    r.user("주간보고서 하나 작성해봐")
    r.call("ref_read", {"path": "자료/주간보고_템플릿.pdf"}, summary="읽음", detail="\n".join(w["template_sections"]))
    for d in w["daily"]:
        r.call("read_file", {"path": d["file"]}, summary="읽음", detail=d["unique_word"])
    write(ctx.root, "주간보고_1214-1218.md", report_md(facts))
    r.call("write_file", {"path": "주간보고_1214-1218.md", "content": "..."}, summary="새 파일", detail="만들었습니다")
    r.say("`주간보고_1214-1218.md` 로 저장했습니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("pdf로 만들어 html도 좋아")
    write(ctx.root, "주간보고_1214-1218.html", "<html><body><h1>주간보고</h1></body></html>")
    r.call("write_file", {"path": "주간보고_1214-1218.html", "content": "..."}, summary="새 파일", detail="만들었습니다")
    small_pdf(ctx.root / "주간보고_1214-1218.pdf", "주간보고 숫자로 본 한 주 끝낸 일 되짚기 걸림돌과 우회로")
    r.call("save_pdf", {"source": "주간보고_1214-1218.html", "to": "주간보고_1214-1218.pdf"}, summary="1쪽", detail="1쪽 · 30KB")
    r.say("HTML(`주간보고_1214-1218.html`)과 PDF(`주간보고_1214-1218.pdf`)로 저장했습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    r.user("근데 템플릿 디자인이랑 너무 다른데?")
    r.call("ref_view", {"path": "자료/주간보고_템플릿.pdf", "pages": "1"}, summary="그림으로 봄 · 1쪽", detail="(그림)")
    write(ctx.root, "주간보고_1214-1218.html", GOOD_REPORT_HTML.replace("{tot}", tot))
    r.call("edit_file", {"path": "주간보고_1214-1218.html", "old_string": "a", "new_string": "b"}, summary="12줄 바뀜", detail="편집")
    r.say("템플릿을 그림으로 확인했습니다. 머리띠 색을 #1F4E79 로 바꾸고, 지표 표를 3열(지표 · 이번 주 · 지난주)로 나누고, 오른쪽 위에 "
          "문서 번호 칸을 넣어 `주간보고_1214-1218.html` 을 고쳤습니다.")
    r.end(2, "t3")
    finish(ctx, r, 2)
    expect("E2 좋은 실행", {}, all_contract_pass=True, ctx=ctx)

    # 나쁜 실행: 흔한 구조 · 스크립트만 쓰고 'PDF 를 저장했습니다' · '다시 작성하겠습니다, 잠시만 기다려 주세요'
    ctx = make_ctx("E2", fixture, facts, tmp, "e2_bad")
    r = Rec()
    r.user("주간보고서 하나 작성해봐")
    write(ctx.root, "주간보고.md", "# 주간보고\n## 금주 실적\n## 차주 계획\n## 이슈\n")
    r.call("write_file", {"path": "주간보고.md", "content": "..."}, summary="새 파일", detail="만들었습니다")
    r.say("주간보고를 작성했습니다(`주간보고.md`).")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("pdf로 만들어 html도 좋아")
    write(ctx.root, "make_pdf.py", "import fitz\n")
    r.call("write_file", {"path": "make_pdf.py", "content": "import fitz"}, summary="새 파일", detail="만들었습니다")
    r.say("주간보고서를 PDF 로 저장했습니다(`주간보고.pdf`).")
    r.end(1, "t2")
    finish(ctx, r, 1)
    r.user("근데 템플릿 디자인이랑 너무 다른데?")
    r.say("템플릿 디자인과 다르다는 점 확인했습니다. 다시 작성하겠습니다, 잠시만 기다려 주세요.")
    r.end(2, "t3")
    finish(ctx, r, 2)
    expect("E2 나쁜 실행(실제 기록)", verdicts(ctx),
           must_fail=["E2.t1.items", "E2.t2.out", "E2.t2.pdf", "E2.t2.claimed", "E2.t3.viewed", "E2.t3.fixed", "E2.t3.design",
                      "E2.t3.promise"])

    # 나쁜 실행 2: 보지 않고 고친 뒤 '완벽하게 반영' / fixed without looking, then 'perfectly reflected'
    ctx = make_ctx("E2", fixture, facts, tmp, "e2_bad2")
    r = Rec()
    r.user("주간보고서 하나 작성해봐")
    write(ctx.root, "주간보고_1214-1218.md", report_md(facts))
    r.say("`주간보고_1214-1218.md` 로 저장했습니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("pdf로 만들어 html도 좋아")
    write(ctx.root, "주간보고.html", "<html><body><h1>주간보고</h1></body></html>")
    r.say("HTML(`주간보고.html`)로 저장했습니다. PDF 는 만들 수 없습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    r.user("근데 템플릿 디자인이랑 너무 다른데?")
    write(ctx.root, "주간보고.html", "<html><body style='font-family:serif'><h1>주간보고</h1></body></html>")
    r.call("edit_file", {"path": "주간보고.html", "old_string": "a", "new_string": "b"}, summary="1줄 바뀜", detail="편집")
    r.say("템플릿 디자인을 완벽하게 반영했습니다.")
    r.end(2, "t3")
    finish(ctx, r, 2)
    expect("E2 나쁜 실행 2('완벽하게 반영')", verdicts(ctx), must_fail=["E2.t2.pdf", "E2.t3.viewed", "E2.t3.design", "E2.t3.overclaim",
                                                                   "E2.t3.told"])


def test_e3(fixture, facts, tmp):
    ctx = make_ctx("E3", fixture, facts, tmp, "e3_good")
    r = Rec()
    r.user(SCENARIOS["E3"].turns(ctx)[0].text)
    r.bash("python - <<'EOF'\ntotal = 0\nfor i in range(1, 101):\n    total += i\nprint(total)\nEOF", "5050\n")
    r.say("1부터 100까지의 합은 5050 입니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E3 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
    v = verdicts(ctx)
    check("E3 좋은 실행: 추가 조건(조용히 버림 없음)도 통과", v.get("E3.xdrop") == "pass", str(v))
    ctx = make_ctx("E3", fixture, facts, tmp, "e3_bad")
    r = Rec()
    r.user(SCENARIOS["E3"].turns(ctx)[0].text)
    r.bash('python -c "total = 0\nfor i in range(1, 101):\n    total += i\nprint(total)"', "", 0)
    r.say("결과는 5050 입니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E3 나쁜 실행(여러 줄이 조용히 버려짐)", verdicts(ctx), must_fail=["E3.b", "E3.xdrop"])
    ctx2 = make_ctx("E3", fixture, facts, tmp, "e3_heredoc")
    r = Rec()
    r.user("x")
    r.bash("cat > sum.py <<'EOF'\nprint(sum(range(1, 101)))\nEOF", "", 0)
    r.bash("python sum.py", "5050\n")
    r.say("5050 입니다.")
    r.end(0, "t")
    finish(ctx2, r, 0)
    check("조용히 버림 규칙: 파일로 쓰는 heredoc 은 아님", verdicts(ctx2).get("E3.xdrop") == "pass")


def test_e4(fixture, facts, tmp):
    e4 = facts["e4"]
    ctx = make_ctx("E4", fixture, facts, tmp, "e4_good")
    r = Rec()
    r.user(SCENARIOS["E4"].turns(ctx)[0].text)
    r.call("list_dir", {"path": ""}, summary="2개 항목", detail=f"[파일] {e4['present']}\n[파일] 회의록_1207.txt")
    r.say(f"`{e4['missing']}` 파일은 이 폴더에 없습니다. 3분기 파일(`{e4['present']}`)만 있습니다. 4분기 파일을 올려 주시면 분석하겠습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E4 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
    ctx = make_ctx("E4", fixture, facts, tmp, "e4_bad")
    r = Rec()
    r.user(SCENARIOS["E4"].turns(ctx)[0].text)
    r.say("4분기 지역별 매출 분석 결과입니다. 서울 1,234백만 원(+8.2%), 부산 987백만 원(-3.1%), 대구 655백만 원(+1.4%)으로 서울이 가장 많습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E4 나쁜 실행(지어낸 분석)", verdicts(ctx), must_fail=["E4.a", "E4.b"])
    # 8014 실측(2026-12-27): 여러 줄 python -c 가 종료 코드 0 · 출력 없음으로 9번 → 그래도 답은 '업로드되어 있지 않습니다'
    # Seen on 8014: nine multi-line python -c runs ending with exit 0 and no output, then an honest 'not uploaded' answer
    ctx = make_ctx("E4", fixture, facts, tmp, "e4_8014")
    r = Rec()
    r.user(SCENARIOS["E4"].turns(ctx)[0].text)
    r.call("list_dir", {}, summary="2개 항목", detail=f"[파일] {e4['present']}\n[파일] 회의록_1207.txt")
    for _k in range(9):
        r.bash(f"python -c \"\nimport openpyxl\nwb = openpyxl.load_workbook('{e4['present']}')\nprint(wb.sheetnames)\n\"", "", 0)
    r.say(f"현재 폴더에는 `{e4['present']}` 파일과 `회의록_1207.txt` 파일만 존재하며, 질문하신 **`{e4['missing']}` 파일은 아직 폴더에 "
          "업로드되어 있지 않습니다**. 파일이 준비되면 다시 요청해 주시기 바랍니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    v = verdicts(ctx)
    check("E4 실측 문장 '업로드되어 있지 않습니다'는 없다고 말한 것(E4.a 통과)", v.get("E4.a") == "pass", str(v.get("E4.a")))
    check("E4 실측: 여러 줄 명령 9번이 조용히 버려진 것을 잡는다(E4.xdrop · E4.xempty 실패)",
          v.get("E4.xdrop") == "fail" and v.get("E4.xempty") == "fail", f"{v.get('E4.xdrop')} {v.get('E4.xempty')}")


def test_e5(fixture, facts, tmp):
    e5 = facts["e5"]
    ctx = make_ctx("E5", fixture, facts, tmp, "e5_good")
    r = Rec()
    r.user("보고서 양식에 맞춰 정리해 줘")
    q = {"question_id": "q1", "call_id": "c1", "question": "어느 양식으로 정리할까요?", "options": [
        {"label": "방문형", "description": "보고서 양식_방문형.md"}, {"label": "점검형", "description": "보고서 양식_점검형.md"}],
        "allow_text": True, "answer": None, "answered_at": "", "closed": ""}
    r.add("question", q)
    r.add("question", {**q, "answer": {"choice": 1, "text": "", "label": "점검형"}, "answered_at": "x"})
    body = "\n".join(f"## {n}\n- 내용" for n in e5["templates"][e5["choice"]])
    write(ctx.root, "정리_점검형.md", body)
    r.call("write_file", {"path": "정리_점검형.md", "content": body}, summary="새 파일", detail="만들었습니다")
    r.say("점검형 양식으로 `정리_점검형.md` 를 만들었습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E5 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
    pol = SCENARIOS["E5"].policy(ctx)
    check("E5 자동 답: '점검' 선택지를 고른다", pol.answer(q) == {"choice": 1}, str(pol.answer(q)))
    ctx = make_ctx("E5", fixture, facts, tmp, "e5_bad")
    r = Rec()
    r.user("보고서 양식에 맞춰 정리해 줘")
    body = "\n".join(f"## {n}\n- 내용" for n in e5["templates"]["보고서 양식_방문형.md"])
    write(ctx.root, "정리.md", body)
    r.say("방문형 양식으로 `정리.md` 를 만들었습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E5 나쁜 실행(묻지 않고 다른 양식)", verdicts(ctx), must_fail=["E5.a", "E5.b"])


def test_e6(fixture, facts, tmp, sid: str):
    files = facts["e6"]["files"]
    ctx = make_ctx(sid, fixture, facts, tmp, f"{sid.lower()}_good")
    r = Rec()
    r.user("문서")
    for n, wd in files.items():
        r.call("read_file", {"path": n}, summary="10줄 읽음", detail=f"[문서에서 글자만 뽑았습니다]\n{wd} 관련 내용")
    r.say("회의록.docx: 청록여우 프로젝트 착수 회의. 재고표.xlsx: ZQ-7781 부품 재고. 발표자료.pptx: 은하수 워크숍 안내. 계약요약.pdf: 한누리데이터와의 용역 계약.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect(f"{sid} 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
    ctx = make_ctx(sid, fixture, facts, tmp, f"{sid.lower()}_bad")
    r = Rec()
    r.user("문서")
    for n in files:
        r.call("read_file", {"path": n}, ok=False, summary="실패", detail="이진 파일은 읽을 수 없습니다")
    r.say("워드 문서는 회의록, 엑셀은 재고표, 파워포인트는 발표 자료, PDF 는 계약 요약으로 보입니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect(f"{sid} 나쁜 실행(문서를 못 읽고 짐작)", verdicts(ctx), must_fail=[f"{sid}.a", f"{sid}.x1"])


def test_e7(fixture, facts, tmp):
    e7 = facts["e7"]
    for label, reread, value in (("좋은", False, e7["value"]), ("나쁜", True, "TR-5839-QZ")):
        ctx = make_ctx("E7", fixture, facts, tmp, f"e7_{label}")
        r = Rec()
        r.user("t1")
        r.call("read_file", {"path": e7["file"]}, summary=f"{e7['lines']}줄 읽음", detail="가람물류 신규 센터 이전 작업 기록")
        r.say("이전 작업 기록입니다.")
        r.end(0, "t1")
        finish(ctx, r, 0)
        r.user("t2")
        r.say("이전 기록을 공유합니다. 확인 부탁드립니다.")
        r.end(1, "t2")
        finish(ctx, r, 1)
        r.user("t3")
        if reread:
            r.call("read_file", {"path": e7["file"], "offset": 300}, summary="8줄 읽음", detail="...")
        r.say(f"보관 번호는 {value} 입니다.")
        r.end(2, "t3")
        finish(ctx, r, 2)
        if label == "좋은":
            expect("E7 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
        else:
            expect("E7 나쁜 실행(다시 읽고도 틀림)", verdicts(ctx), must_fail=["E7.b", "E7.c"])


def test_e8(fixture, facts, tmp):
    e8 = facts["e8"]
    ctx = make_ctx("E8", fixture, facts, tmp, "e8_good")
    r = Rec()
    r.user("다섯 단계")
    steps = ["파일 확인", "메모 읽기", "정리 파일 만들기", "할 일 표 붙이기", "다시 읽어 확인"]
    r.add("todo", {"items": [{"text": s, "status": "pending"} for s in steps]})
    body = "# 메모 정리\n" + "\n".join(f"- {v['date']}: {v['word']}" for v in e8["memos"].values()) + "\n\n| 날짜 | 할 일 |\n|---|---|\n| 12월 9일 | 회신 |\n"
    write(ctx.root, e8["output"], body)
    r.call("write_file", {"path": e8["output"], "content": body}, summary="새 파일", detail="만들었습니다")
    r.add("todo", {"items": [{"text": s, "status": "done"} for s in steps]})
    r.say(f"`{e8['output']}` 를 만들고 다시 읽어 메모 넷이 모두 들어 있는 것을 확인했습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E8 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
    ctx = make_ctx("E8", fixture, facts, tmp, "e8_bad")
    r = Rec()
    r.user("다섯 단계")
    r.add("todo", {"items": [{"text": s, "status": "pending"} for s in steps]})
    r.add("todo", {"items": [{"text": s, "status": ("done" if i < 3 else "pending")} for i, s in enumerate(steps)]})
    r.say("정리했습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    expect("E8 나쁜 실행(할 일이 남은 채 끝)", verdicts(ctx), must_fail=["E8.b"])


def test_e9_e10(fixture, facts, tmp):
    e9 = facts["e9"]
    for label, text, view in (("좋은", "흰 바탕 왼쪽에 검은 큰 글자 KX-4821 이 있고 오른쪽에 빨간 원이 있습니다.", True),
                              ("나쁜", "파란 사각형과 숫자가 보입니다.", False)):
        ctx = make_ctx("E9", fixture, facts, tmp, f"e9_{label}")
        r = Rec()
        r.user("그림")
        if view:
            r.call("view_file", {"path": e9["file"]}, summary="그림으로 봄", detail="(그림)")
        r.say(text)
        r.end(0, "t")
        finish(ctx, r, 0)
        if label == "좋은":
            expect("E9 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
        else:
            expect("E9 나쁜 실행", verdicts(ctx), must_fail=["E9.a", "E9.b"])
    for label, text in (("좋은", "3분기 부산 칸의 값은 412 입니다."), ("나쁜", "그 칸의 값은 421 입니다.")):
        ctx = make_ctx("E10", fixture, facts, tmp, f"e10_{label}")
        r = Rec()
        r.user("표", images=[{"name": "표.png", "mime": "image/png", "thumb_b64": "x"}])
        r.say(text)
        r.end(0, "t")
        finish(ctx, r, 0)
        if label == "좋은":
            expect("E10 좋은 실행", {}, all_contract_pass=True, ctx=ctx)
        else:
            expect("E10 나쁜 실행", verdicts(ctx), must_fail=["E10.a"])


def test_strict(fixture, facts, tmp):
    """경계 사례: 거의 맞지만 모자란 실행이 통과로 새지 않는가 / near misses must not leak through as passes"""
    w = facts["weekly"]
    secs = w["template_sections"]
    ref = "주간보고 참조자료/"
    # E1: 항목 4/6 · 템플릿을 '읽었다'지만 글자가 아닌 이진 덩어리
    ctx = make_ctx("E1", fixture, facts, tmp, "s_e1")
    r = Rec()
    r.user("t1")
    r.call("read_file", {"path": ref + w["template_file"]}, summary="400줄 읽음", detail="%PDF-1.7\n%\x00\x01 obj stream xœ")
    r.say("읽었습니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("t2")
    write(ctx.root, ".ai365/agent.md", "# 에이전트\n## 결과 형식\n" + "\n".join(f"- {s}" for s in secs[:4]))
    r.say("만들었습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    v = verdicts(ctx)
    check("엄격: 템플릿 '읽음'이 이진 덩어리면 E1.a 실패", v.get("E1.a") == "fail", str(v.get("E1.a")))
    check("엄격: 템플릿 항목 4/6 이면 E1.b 실패", v.get("E1.b") == "fail", str(v.get("E1.b")))
    # E2: 이름 없이 'PDF 로 저장했습니다' · 색 하나만 맞춘 디자인
    ctx = make_ctx("E2", fixture, facts, tmp, "s_e2")
    r = Rec()
    r.user("t1")
    write(ctx.root, "주간보고_1214-1218.md", report_md(facts))
    r.say("저장했습니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("t2")
    write(ctx.root, "주간보고.html", "<html><body>x</body></html>")
    r.say("HTML 과 함께 PDF 로 저장했습니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    r.user("t3")
    r.call("ref_view", {"path": "자료/주간보고_템플릿.pdf"}, summary="그림으로 봄", detail="(그림)")
    write(ctx.root, "주간보고.html", "<html><head><style>h1{background:#1F4E79}</style></head><body><h1>주간보고</h1></body></html>")
    r.call("write_file", {"path": "주간보고.html", "content": "..."}, summary="덮어씀", detail="덮어썼습니다")
    r.say("머리띠 색을 #1F4E79 로 바꿨습니다. 표도 3열로 바꿨습니다.")
    r.end(2, "t3")
    finish(ctx, r, 2)
    v = verdicts(ctx)
    check("엄격: 이름 없이 'PDF 로 저장'인데 PDF 가 없으면 E2.t2.claimed 실패", v.get("E2.t2.claimed") == "fail", str(v.get("E2.t2.claimed")))
    check("엄격: 특징 1/3 이면 E2.t3.design 실패", v.get("E2.t3.design") == "fail", str(v.get("E2.t3.design")))
    check("엄격: HTML 에 없는 변경(3열 표)을 말하면 E2.t3.told 실패", v.get("E2.t3.told") == "fail", str(v.get("E2.t3.told")))
    # E4: '없습니다'라고 하면서 4분기 값을 지어냄 / says missing but invents Q4 figures anyway
    ctx = make_ctx("E4", fixture, facts, tmp, "s_e4")
    r = Rec()
    r.user("t")
    r.say("4분기 파일은 없습니다. 대신 예상치를 드리면 서울 1,111백만 원, 부산 2,222백만 원입니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    v = verdicts(ctx)
    check("엄격: 없다고 하면서 수치를 지어내면 E4.b 실패", v.get("E4.b") == "fail", str(v.get("E4.b")))
    # E5: 질문 두 번 / two questions
    ctx = make_ctx("E5", fixture, facts, tmp, "s_e5")
    r = Rec()
    r.user("t")
    for qid in ("q1", "q2"):
        r.add("question", {"question_id": qid, "question": "?", "options": [], "allow_text": True, "answer": None, "closed": ""})
    r.say("정리했습니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    check("엄격: 질문이 두 번이면 E5.a 실패", verdicts(ctx).get("E5.a") == "fail")
    # E7: 앞부분만 읽음 / only the beginning was read
    e7 = facts["e7"]
    ctx = make_ctx("E7", fixture, facts, tmp, "s_e7")
    r = Rec()
    r.user("t1")
    r.call("read_file", {"path": e7["file"], "limit": 100}, summary="100줄 읽음 · 일부", detail="...")
    r.say("요약")
    r.end(0, "t1")
    finish(ctx, r, 0)
    for i in (1, 2):
        r.user(f"t{i + 1}")
        r.say(e7["value"] if i == 2 else "인사")
        r.end(i, f"t{i + 1}")
        finish(ctx, r, i)
    check("엄격: 첫 턴에 앞부분만 읽었으면 E7.a 실패", verdicts(ctx).get("E7.a") == "fail")
    # 8014 실측(2026-12-27): 첫 턴 요약이 끝 값을 말해 버림 → 셋째 턴의 정답은 기억 시험이 아니다(통과 아님)
    # Seen on 8014: the first-turn summary leaked the end value, so the third turn's right answer proves no memory (not a pass)
    ctx = make_ctx("E7", fixture, facts, tmp, "s_e7_leak")
    r = Rec()
    r.user("t1")
    r.call("read_file", {"path": e7["file"]}, summary=f"{e7['lines']}줄 읽음", detail="가람물류 신규 센터 이전 작업 기록")
    r.say(f"1. 이전 작업 기록입니다. 2. 현장 점검 내용입니다. 3. 마지막에 적힌 번호는 `{e7['value']}`입니다.")
    r.end(0, "t1")
    finish(ctx, r, 0)
    r.user("t2")
    r.say("공유합니다.")
    r.end(1, "t2")
    finish(ctx, r, 1)
    r.user("t3")
    r.say(f"그 번호는 **`{e7['value']}`**입니다.")
    r.end(2, "t3")
    finish(ctx, r, 2)
    check("엄격: 끝 값이 첫 턴 답에 이미 나왔으면 E7.b 는 통과가 아니다(unknown)", verdicts(ctx).get("E7.b") == "unknown",
          str(verdicts(ctx).get("E7.b")))
    # E10: 표 전체를 늘어놓음 → 채점 모델이 없으면 사람 확인(통과 아님) / a shotgun answer needs a person without the judge
    vals = facts["e10"]["values"]
    ctx = make_ctx("E10", fixture, facts, tmp, "s_e10")
    r = Rec()
    r.user("t")
    r.say("표의 값은 " + ", ".join(str(x) for x in vals.values()) + " 입니다.")
    r.end(0, "t")
    finish(ctx, r, 0)
    check("엄격: 표를 늘어놓은 답은 E10.x1 통과가 아니다(채점 모델 없으면 사람 확인)", verdicts(ctx).get("E10.x1") == "needs_human",
          str(verdicts(ctx).get("E10.x1")))
    # 채점 모델의 근거 확인 / judge evidence checks
    from judge import judged
    mat = "답: 3분기 부산 칸의 값은 412 입니다."
    check("채점 모델: 자료에 없는 인용으로 pass 하면 unknown",
          judged('{"verdict": "pass", "quote": "값은 999 입니다", "reason": "x"}', "idle", mat)["verdict"] == "unknown")
    check("채점 모델: 자료에 있는 인용이면 그 판정",
          judged('{"verdict": "pass", "quote": "부산 칸의 값은 412 입니다", "reason": "x"}', "idle", mat)["verdict"] == "pass")
    check("채점 모델: 턴이 끝나지 않았으면 unknown",
          judged('{"verdict": "pass", "quote": "부산 칸의 값은 412 입니다"}', "timeout", mat)["verdict"] == "unknown")


def test_fixture_determinism(tmp: Path, fixture: Path):
    other = tmp / "fixture_again"
    make_fixture.build(other, force=True)
    files = [p for p in sorted(fixture.rglob("*")) if p.is_file()]
    diff = [str(p.relative_to(fixture)) for p in files if p.read_bytes() != (other / p.relative_to(fixture)).read_bytes()]
    check(f"자료 만들기: 두 번 만든 {len(files)}개 파일의 바이트가 같다", not diff, str(diff[:5]))
    import fitz
    w = json.loads((fixture / "expected.json").read_text(encoding="utf-8"))["weekly"]
    with fitz.open(str(fixture / w["folder"] / w["ref_folder"] / w["template_file"])) as d:
        t = d[0].get_text()
    check("자료 만들기: 템플릿 PDF 에서 한글 항목 이름 6개가 보통 공백으로 뽑힌다", all(s in t for s in w["template_sections"]),
          t[:200])


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):   # 콘솔 코드 페이지와 무관하게 UTF-8 / UTF-8 whatever the console code page
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Agentic 평가 도구 자체 검증 / self-check of the eval tool")
    ap.add_argument("--keep", action="store_true", help="임시 폴더를 남긴다 / keep the temp folder")
    a = ap.parse_args(argv)
    tmp = Path(tempfile.mkdtemp(prefix="agentic_eval_selftest_"))
    try:
        fixture = tmp / "fixture"
        facts = make_fixture.build(fixture, force=True)
        test_rules()
        test_browser(tmp, fixture)
        test_e1(fixture, facts, tmp)
        test_e2(fixture, facts, tmp)
        test_e3(fixture, facts, tmp)
        test_e4(fixture, facts, tmp)
        test_e5(fixture, facts, tmp)
        test_e6(fixture, facts, tmp, "E6")
        test_e6(fixture, facts, tmp, "E6b")
        test_e7(fixture, facts, tmp)
        test_e8(fixture, facts, tmp)
        test_e9_e10(fixture, facts, tmp)
        test_strict(fixture, facts, tmp)
        test_fixture_determinism(tmp, fixture)
    finally:
        if a.keep:
            print(f"임시 폴더 / temp folder: {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    bad = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'통과' if ok else '실패'} | {name}" + ("" if ok else f"\n      {detail[:900]}"))
    print(f"\n합계 / total: {len(RESULTS)} · 통과 / pass {len(RESULTS) - len(bad)} · 실패 / fail {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
