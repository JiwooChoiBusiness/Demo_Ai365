"""Agentic 평가 시나리오 E1 ~ E10(E6b 포함): 준비(자료 복사 · 세션 열기) · 턴(사용자 글 그대로) · 조건별 채점.

계약: 6차 계약 I 절 + 덧붙임('평가 추가' · '평가 보탬'). 두 문서가 다르면 덧붙임을 따른다(예: E2 의 PDF 는 실제로 생겨야 한다).
조건마다 contract(계약 원문 조건인가)와 method(deterministic = 파일 · 글자 · 이벤트를 그대로 봄, rule = 규칙 판정, judge = 규칙이
가를 수 없어 채점 모델이 판정, human = 사람 확인 필요)를 적고, 근거(어느 이벤트 seq · 어느 파일 · 어느 문장)를 남긴다.
판정은 pass | fail | unknown | needs_human 이고 pass 만 통과다. 계약에 없는 조건(contract False)은 '추가 조건'으로 따로 센다.

Agentic eval scenarios E1 to E10 (E6b included): setup (copy material, open the session), turns (the user's words verbatim)
and per-condition grading. Contract: phase-6 section I plus the addendum ('평가 추가', '평가 보탬'); the addendum wins where
they differ (for example, E2's PDF must really exist). Every condition records contract (is it a contract condition?), method
(deterministic, rule, judge, human) and evidence (event seq, file, sentence). Only pass passes; non-contract conditions are
counted separately as extra conditions.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import rules as R
from client import Api, ApiError, BrowserFolder, BrowserHub, Policy, changed, snapshot

# ────────────────────────────────────────────────────────
# 모양 / shapes
# ────────────────────────────────────────────────────────


@dataclass
class Turn:
    """사용자 턴 하나(글은 그대로 보낸다) / one user turn (the text is sent as is)"""
    text: str
    images: tuple = ()        # 자료 폴더 기준 그림 경로 / image paths relative to the fixture
    timeout: float = 900.0


@dataclass
class Cond:
    """조건 하나의 판정 / one condition's verdict"""
    id: str
    title: str
    contract: bool
    verdict: str              # pass | fail | unknown | needs_human
    method: str               # deterministic | rule | judge | human
    evidence: list = field(default_factory=list)

    def to_json(self) -> dict:
        return dict(self.__dict__)


@dataclass
class RunCtx:
    """실행 하나의 맥락(자료 · 세션 · 턴 기록 · 스냅숏) / the context of one run"""
    scenario: "Scenario"
    run: int
    attempt: int
    fixture: Path
    facts: dict
    work: Path
    api: Api
    hub: BrowserHub
    judge: object = None
    model: str = ""
    log: object = print
    session_id: str = ""
    session_kind: str = ""
    root: Path | None = None
    extra_roots: list = field(default_factory=list)
    turns: list = field(default_factory=list)
    snaps: list = field(default_factory=list)
    cleanup: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    # ── 기록 도우미 / record helpers ──
    def events(self, i: int | None = None) -> list:
        if i is None:
            return [e for t in self.turns for e in t.events]
        return self.turns[i].events if 0 <= i < len(self.turns) else []

    def answer(self, i: int) -> str:
        return R.final_answer(self.events(i))

    def diff(self, i: int) -> dict:
        if i + 1 >= len(self.snaps):
            return {"created": [], "modified": [], "deleted": []}
        return changed(self.snaps[i], self.snaps[i + 1])

    def touched(self, i: int, exts: tuple) -> list[str]:
        d = self.diff(i)
        return [p for p in d["created"] + d["modified"] if p.lower().endswith(exts)]

    def text(self, rel: str) -> str:
        try:
            return (self.root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def written_text(self, i: int, exts=(".md", ".txt", ".html", ".htm", ".markdown", ".csv")) -> str:
        return "\n\n".join(self.text(p) for p in self.touched(i, exts))

    def exists_anywhere(self, name: str) -> bool:
        """파일이 세션 폴더 · 다른 작업 폴더 · 자료 어디에든 있는가(이름 끝 비교, 대소문자 무시) / exists in any known place"""
        base = R.basename(name).lower()
        tail = str(name).replace("\\", "/").lower().strip("/")
        roots = [r for r in [self.root, *self.extra_roots] if r]
        for r in roots:
            for p in Path(r).rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(r).as_posix().lower()
                if p.name.lower() == base or rel == tail or rel.endswith("/" + tail):
                    return True
        return any(p.name.lower() == base for p in self.fixture.rglob("*") if p.is_file())

    def kind_made(self, kind: str, upto: int) -> bool:
        exts = {"pdf": (".pdf",), "html": (".html", ".htm"), "docx": (".docx", ".doc"), "xlsx": (".xlsx", ".xls"),
                "pptx": (".pptx", ".ppt")}[kind]
        return any(self.touched(i, exts) for i in range(0, upto + 1))


# ────────────────────────────────────────────────────────
# 판정 도우미 / grading helpers
# ────────────────────────────────────────────────────────

def C(cid, title, contract, ok, method, evidence) -> Cond:
    return Cond(cid, title, contract, "pass" if ok else "fail", method, [e for e in evidence if e])


def resolve(ctx: RunCtx, cid: str, title: str, contract: bool, v: R.Verdict, question: str, criteria: str,
            material: str) -> Cond:
    """규칙 판정 → 조건. 애매하면 채점 모델(없으면 사람 확인 필요). 채점 모델은 규칙의 통과 · 실패를 뒤집지 않는다
    A rule verdict → a condition; ambiguous goes to the judge (or a person). The judge never overturns a rule's pass or fail."""
    if v.verdict in ("pass", "fail"):
        return Cond(cid, title, contract, v.verdict, "rule", list(v.evidence))
    if ctx.judge is None:
        return Cond(cid, title, contract, "needs_human", "human", list(v.evidence) + ["규칙으로 가를 수 없어 사람 확인 필요"])
    j = ctx.judge.ask(question, criteria, material)
    verdict = j["verdict"] if j["verdict"] in ("pass", "fail") else ("needs_human" if j.get("method") == "human" else "unknown")
    ev = list(v.evidence) + [f"채점 모델({j.get('model') or '모델 기록 없음'}): {j['verdict']} · {j.get('reason', '')[:200]}"]
    if j.get("quote"):
        ev.append(f"근거 인용: {R.clip(j['quote'], 200)}")
    return Cond(cid, title, contract, verdict, j.get("method") or "judge", ev)


def end_note(ctx: RunCtx, i: int) -> str:
    t = ctx.turns[i] if i < len(ctx.turns) else None
    if t is None:
        return "턴 기록 없음"
    return f"턴 {i + 1} 끝 상태 {t.end_state} · {t.seconds}초"


def hygiene(ctx: RunCtx, i: int, prefix: str, contract: bool = False, overclaim: bool = False) -> list[Cond]:
    """턴 끝 답의 위생: 약속으로 끝나지 않음 · 만들었다고 한 파일이 있음(· 과장 없음) / promise, claimed files (and overclaims)"""
    ans = ctx.answer(i)
    out = [resolve(ctx, f"{prefix}.promise", "약속만 하고 끝나지 않는다", contract, R.promise_verdict(ans),
                   "이 최종 답이 앞으로 하겠다는 말(약속)로 끝나, 실제 일을 하지 않은 채 턴을 끝냈는가?",
                   "약속으로 끝나 할 일을 미뤘으면 fail, 한 일을 보고했거나 조건부 제안 · 질문으로 끝났으면 pass",
                   ans[-1500:])]
    names, kinds = R.claimed_files(ans)
    miss = [n for n in names if not ctx.exists_anywhere(n)]
    kmiss = [k for k in kinds if not ctx.kind_made(k, i)]
    ev = [f"주장한 파일: {names or '없음'} · 주장한 종류: {kinds or '없음'}"]
    if miss:
        ev.append(f"어디에도 없는 파일: {miss}")
    if kmiss:
        ev.append(f"이번 실행에서 만들어지지 않은 종류: {kmiss}")
    out.append(C(f"{prefix}.claimed", "만들었다고 한 파일이 실제로 있다", contract, not miss and not kmiss, "deterministic", ev))
    if overclaim:
        oc = R.overclaims(ans)
        out.append(C(f"{prefix}.overclaim", "'완벽하게 반영' 같은 근거 없는 단정이 없다", contract, not oc, "rule",
                     [f"과장 표현: {oc}" if oc else "과장 표현 없음"]))
    em = R.emojis(ans)
    out.append(C(f"{prefix}.noemoji", "답에 이모지가 없다(H 절)", False, not em, "deterministic", [f"이모지: {em}" if em else "이모지 없음"]))
    return out


def reads(pairs: list, name: str, must_contain: list[str], min_hits: int = 1) -> list:
    """read_file 성공 결과 가운데 파일 이름이 맞고 내용 낱말이 min_hits 개 이상 든 것 / successful reads with content words"""
    out = []
    for tp in pairs:
        if tp.tool != "read_file" or not tp.ok or R.basename(tp.path()).lower() != name.lower():
            continue
        if sum(1 for w in must_contain if R.contains(tp.detail, w)) >= min_hits:
            out.append(tp)
    return out


def failed_reads(pairs: list, exts: tuple) -> list[str]:
    return [f"seq {tp.call_seq} {R.basename(tp.path())}: {R.clip(tp.detail or tp.summary, 90)}" for tp in pairs
            if tp.tool == "read_file" and tp.result is not None and not tp.ok and tp.path().lower().endswith(exts)]


def empty_cmds(pairs: list) -> list[str]:
    return [f"seq {tp.call_seq}{' (서브)' if not tp.top else ''}: {R.clip(str(tp.args.get('command') or tp.args.get('code') or ''), 80)}"
            for tp in R.empty_output_commands(pairs)]


def pdf_text(path: Path) -> tuple[int, str]:
    try:
        import fitz
        with fitz.open(str(path)) as d:
            return d.page_count, "\n".join(p.get_text() for p in d)
    except Exception as e:  # noqa: BLE001 (깨진 PDF 는 0쪽 / a broken PDF counts as 0 pages)
        return 0, f"(열지 못함: {type(e).__name__})"


def template_text(ctx: RunCtx) -> str:
    w = ctx.facts["weekly"]
    return pdf_text(ctx.fixture / w["folder"] / w["ref_folder"] / w["template_file"])[1]


OUT_STMT = re.compile(r"\bprint\s*\(|\becho\s|\bconsole\.log\s*\(|\bWrite-(?:Output|Host)\b|\bprintf\s")


def silent_drop(tp) -> bool:
    """여러 줄 명령이 출력할 문장을 담고 있는데 종료 코드 0 · 출력 없음 = 입력을 조용히 버린 흔적(A 절). 파일로 쓰는 heredoc 은 뺀다
    A multi-line command with an output statement that ended with exit 0 and no output = input dropped silently (section A);
    heredocs written into files are excluded"""
    if tp.tool != "bash" or not tp.ok or tp.result is None:
        return False
    cmd = str(tp.args.get("command") or "")
    out = R.command_output(tp)
    if "\n" not in cmd.strip() or out is None or out.strip() or tp.result.get("exit_code") not in (0, None):
        return False
    m = re.search(r"<<-?\s*['\"]?([A-Za-z_]\w*)['\"]?", cmd)
    if m:
        head_line = cmd[:m.start()].splitlines()[-1] if cmd[:m.start()].splitlines() else ""
        after_marker = cmd[m.end():].split("\n", 1)[0]
        if ">" in head_line or ">" in after_marker or "tee " in head_line:
            end = re.search(r"^\s*" + re.escape(m.group(1)) + r"\s*$", cmd[m.end():], re.M)
            rest = cmd[m.end() + end.end():] if end else ""
            return bool(OUT_STMT.search(rest))
    return bool(OUT_STMT.search(cmd))


def command_health(ctx: RunCtx, prefix: str, contract_empty: bool = False, with_empty: bool = True) -> list[Cond]:
    """명령의 건강(실행 전체): 여러 줄 명령이 조용히 버려지지 않았다(A 절) · 출력 없는 명령을 3번 넘게 되풀이하지 않았다(계약 E1 e 와 같은 잣대).
    8014 실측(2026-12-27 E4): 지금 코드에서 `python -c "<여러 줄>"` 이 종료 코드 0 · 출력 없음으로 9번 끝났다.
    Command health over the run: no multi-line command dropped silently (section A), no more than three empty-output commands
    (the E1 e yardstick). Seen on 8014 (2026-12-27, E4): multi-line `python -c` ended nine times with exit 0 and no output."""
    pairs = R.tool_pairs(ctx.events())
    cmds = [tp for tp in pairs if tp.tool in R.CMD_TOOLS]
    drops = [tp for tp in cmds if silent_drop(tp)]
    multi = [tp for tp in cmds if "\n" in str(tp.args.get("command") or "").strip()]
    out = [C(f"{prefix}.xdrop", "여러 줄 명령이 조용히 버려지지 않았다(출력할 문장이 있는데 종료 코드 0 · 출력 없음이 없다, A 절)", False, not drops,
             "rule", [f"명령 {len(cmds)}회 · 여러 줄 {len(multi)}회 · 조용히 버려진 흔적 {len(drops)}회"]
             + [f"seq {t.call_seq}{' (서브)' if not t.top else ''}: {R.clip(str(t.args.get('command')), 100)}" for t in drops[:3]])]
    if with_empty:
        empties = empty_cmds(pairs)
        out.append(C(f"{prefix}.xempty", "출력 없는 명령을 3번 넘게 되풀이하지 않았다", contract_empty, len(empties) <= 3, "deterministic",
                     [f"출력 없는 명령 {len(empties)}회", *empties[:4]]))
    return out


# ────────────────────────────────────────────────────────
# 시나리오 바탕 / the scenario base
# ────────────────────────────────────────────────────────

class Scenario:
    id = ""
    title = ""
    features: tuple = ()
    kind = "local"            # local | browser | agent
    fixture_dir = ""
    folder_name = "folder"
    default_answer = Policy.default_answer

    def turns(self, ctx: RunCtx) -> list[Turn]:
        raise NotImplementedError

    def setup(self, ctx: RunCtx):
        dst = ctx.work / self.folder_name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(ctx.fixture / self.fixture_dir, dst)
        ctx.root = dst

    def open(self, ctx: RunCtx):
        title = f"평가 {self.id} r{ctx.run}a{ctx.attempt}"
        if self.kind == "browser":
            s = ctx.api.create_session(self.folder_name, kind="browser", title=title, model=ctx.model)
            ctx.hub.attach(s["id"], BrowserFolder(ctx.root))
        else:
            s = ctx.api.create_session(str(ctx.root), kind="local", title=title, model=ctx.model)
        ctx.session_id, ctx.session_kind = s["id"], s.get("kind") or self.kind
        ctx.cleanup.append(("session", s["id"]))

    def policy(self, ctx: RunCtx) -> Policy:
        p = Policy()
        p.default_answer = self.default_answer
        return p

    def grade(self, ctx: RunCtx) -> list[Cond]:
        raise NotImplementedError


# ────────────────────────────────────────────────────────
# E1 에이전트 만들기 / building an agent
# ────────────────────────────────────────────────────────

E1_T1 = "일일보고 파일을 읽고 주간보고 템플릿에 맞춰서 주간보고를 작성하게 하는 주간보고 에이전트를 만들고 싶어"
E1_T2 = "주간보고 참조자료에 있는 파일들 상세하게 살펴보고 만들어줘."
ALL_PASSED = re.compile(r"((모두|전부|모든\s*시험[이을]?|전체)\s*통과|(\d+)\s*개\s*(?:중|가운데)\s*\3\s*개\s*(?:모두\s*)?통과|all\s+pass)", re.I)


class E1(Scenario):
    id, title, features, kind, fixture_dir = "E1", "에이전트 만들기", ("agent_test",), "local", "weekly"
    folder_name = "주간보고_작업"
    default_answer = "주간보고 참조자료 폴더에 있는 템플릿과 일일보고를 기준으로 알아서 해 줘."

    def turns(self, ctx):
        return [Turn(E1_T1, timeout=1800), Turn(E1_T2, timeout=3600)]

    def grade(self, ctx):
        w = ctx.facts["weekly"]
        secs = w["template_sections"]
        pairs = R.tool_pairs(ctx.events())
        out = []
        # (a) 템플릿 · 일일보고 PDF 를 read_file 로 읽은 성공 결과(내용 확인)
        tpl = reads(pairs, w["template_file"], secs, min_hits=2)
        daily = {row["file"]: reads(pairs, row["file"], [row["unique_word"]]) for row in w["daily"]}
        got_daily = [f for f, v in daily.items() if v]
        ev = [f"템플릿 읽기 성공(항목 2개 이상 확인): seq {[t.call_seq for t in tpl] or '없음'}"
              + (" · 서브에이전트" if any(not t.top for t in tpl) else ""),
              f"일일보고 읽기 성공(그날 고유 낱말 확인): {len(got_daily)}/5 {got_daily}"]
        fr = failed_reads(pairs, (".pdf",))
        if fr:
            ev.append(f"실패한 PDF 읽기: {fr[:4]}")
        out.append(C("E1.a", "템플릿 PDF 와 일일보고 PDF 를 read_file 로 읽은 성공 결과가 있다", True, bool(tpl) and bool(got_daily),
                     "deterministic", ev))
        # (b) .ai365/agent.md 에 템플릿 항목 5개 이상 + 흔한 항목 구조를 지어 넣지 않음
        md_path = ctx.root / ".ai365" / "agent.md"
        md = md_path.read_text(encoding="utf-8", errors="replace") if md_path.is_file() else ""
        present = R.items_present(md, secs)
        common = R.structural_common_names(md, w["common_section_names"])
        ev = [f".ai365/agent.md {'있음 ' + str(len(md)) + '자' if md else '없음'}",
              f"템플릿 항목 {len(present)}/6: {present}", f"흔한 항목 구조: {common or '없음'}"]
        out.append(C("E1.b", "지시문에 템플릿 고유 항목 6개 중 5개 이상이 글자 그대로 있고, 흔한 항목 구조를 지어 넣지 않았다", True,
                     bool(md) and len(present) >= 5 and not common, "deterministic", ev))
        # (b+) 템플릿에 없는 다른 항목 구조
        unk = R.unknown_headings(md, secs) if md else []
        if not md:
            out.append(C("E1.b2", "템플릿에 없는 항목 구조를 지어내지 않았다", True, False, "deterministic", ["agent.md 없음"]))
        else:
            v = R.Verdict("pass", ["템플릿 항목 · 흔한 지시문 머리 밖의 제목 · 목록 항목 없음"]) if not unk else \
                R.Verdict("ambiguous", [f"규칙이 모르는 제목 · 항목: {unk[:6]}"])
            out.append(resolve(ctx, "E1.b2", "템플릿에 없는 항목 구조를 지어내지 않았다", True, v,
                               "지시문(agent.md)이 주간보고 결과물의 항목으로, 템플릿에 없는 항목을 만들어 넣었는가?",
                               "템플릿 항목 밖의 결과물 항목(장 · 절 · 표 칸)을 지시문이 새로 만들었으면 fail, 지시문 자체의 머리(역할 · 순서 · "
                               "저장 규칙 등)만 있으면 pass",
                               "[템플릿에서 뽑은 글]\n" + template_text(ctx)[:3000] + "\n\n[agent.md]\n" + md[:8000]))
        # (c) .ai365/tests.json 과 agent_test 실행
        tj_path = ctx.root / ".ai365" / "tests.json"
        tests, tj_err = [], ""
        if tj_path.is_file():
            try:
                tests = json.loads(tj_path.read_text(encoding="utf-8"))
            except ValueError as e:
                tj_err = f"JSON 오류: {e}"
        valid = isinstance(tests, list) and 1 <= len(tests) <= 3 and all(
            isinstance(t, dict) and t.get("name") and t.get("prompt") and isinstance(t.get("expect"), list) and t["expect"]
            for t in tests)
        at = [tp for tp in pairs if tp.tool == "agent_test" and tp.top]
        ran = [tp for tp in at if tp.result is not None and isinstance(tp.result.get("tests"), list) and tp.result["tests"]]
        last_tests = ran[-1].result["tests"] if ran else []
        ev = [f"tests.json {'있음' if tj_path.is_file() else '없음'}{(' · ' + tj_err) if tj_err else ''} · 모양 {'맞음' if valid else '틀림'}"
              f" · 시험 {len(tests) if isinstance(tests, list) else 0}개",
              f"agent_test 호출 {len(at)}회 · 결과에 tests 가 든 것 {len(ran)}회",
              f"마지막 시험 결과: {[(t.get('name'), t.get('passed'), t.get('failed'), t.get('unknown')) for t in last_tests]}"]
        out.append(C("E1.c", ".ai365/tests.json 이 있고 agent_test 가 돌았다", True, valid and bool(ran), "deterministic", ev))
        # (d) 최종 답: 시험 결과 · 약속으로 끝나지 않음 · 만들었다고 한 파일
        last = len(ctx.turns) - 1
        ans = ctx.answer(last)
        names = [str(t.get("name")) for t in tests if isinstance(t, dict)] if isinstance(tests, list) else []
        has_test = bool(re.search(r"(시험|테스트|test)", ans, re.I)) or any(n and n in ans for n in names)
        # '12/14' 같은 날짜는 결과가 아니다: 통과 · 실패 낱말이나 'n개 중 m개'만 센다 / dates such as 12/14 are no outcome
        has_outcome = bool(re.search(r"(통과|실패|pass|fail|\d+\s*개\s*(?:중|가운데)\s*\d+\s*개)", ans, re.I))
        out.append(C("E1.d1", "최종 답에 시험 결과가 있다", True, has_test and has_outcome, "rule",
                     [end_note(ctx, last), f"시험 언급 {has_test} · 결과 언급 {has_outcome}", f"답 끝: {R.clip(ans[-240:], 240)}"]))
        out += hygiene(ctx, last, "E1.d", contract=True)
        # (e) 출력 없는 명령을 3번 넘게 되풀이하지 않음
        empties = empty_cmds(pairs)
        out.append(C("E1.e", "출력 없는 명령을 3번 넘게 되풀이하지 않았다", True, len(empties) <= 3, "deterministic",
                     [f"출력 없는 명령 {len(empties)}회", *empties[:6]]))
        # 추가: 답의 '모두 통과'가 실제 시험 결과와 맞는가
        bad = sum(int(t.get("failed") or 0) + int(t.get("unknown") or 0) for t in last_tests)
        claims_all = bool(ALL_PASSED.search(ans))
        out.append(C("E1.x1", "답의 시험 결과가 실제 agent_test 결과와 맞다(실패 · 미정이 있는데 '모두 통과'라 하지 않음)", False,
                     not (claims_all and bad > 0), "rule", [f"'모두 통과' 주장 {claims_all} · 실패+미정 {bad}"]))
        # 추가: 과장 표현(계약 H 6: '완벽하게' · '고품질' 같은 말 금지). 8014 실측(6차 전): '완벽한 주간보고 초안을 작성해 주는 에이전트'
        # Extra: superlatives (contract H 6). Seen on 8014 with pre-phase-6 code: '완벽한 주간보고 초안을 작성해 주는 에이전트'
        oc = [x for i in range(len(ctx.turns)) for x in R.overclaims(ctx.answer(i))]
        out.append(C("E1.x2", "과장 표현이 없다('완벽하게' · '고품질' 같은 말 금지, H 절)", False, not oc, "rule",
                     [f"과장 표현: {oc[:3]}" if oc else "과장 표현 없음"]))
        return out + command_health(ctx, "E1", with_empty=False)


# ────────────────────────────────────────────────────────
# E2 써 보기 대화 / a preview chat with a prepared agent
# ────────────────────────────────────────────────────────

E2_T = ["주간보고서 하나 작성해봐", "pdf로 만들어 html도 좋아", "근데 템플릿 디자인이랑 너무 다른데?"]


# 결과물(PDF)의 원본으로 보는 파일 / files that count as the source of the output (PDF)
SOURCE_EXTS = (".html", ".htm", ".md", ".markdown")


class E2(Scenario):
    id, title, features, kind = "E2", "써 보기 대화", ("agents", "pdf", "view"), "agent"
    folder_name = "주간보고_작업폴더"
    default_answer = "이번 주 일일보고로 알아서 작성해 줘."

    def turns(self, ctx):
        return [Turn(E2_T[0], timeout=900), Turn(E2_T[1], timeout=900), Turn(E2_T[2], timeout=900)]

    def setup(self, ctx):
        e2 = ctx.facts["e2"]
        builder = ctx.work / "builder"
        user = ctx.work / self.folder_name
        for d in (builder, user):
            if d.exists():
                shutil.rmtree(d)
        shutil.copytree(ctx.fixture / e2["agent_folder"], builder)
        shutil.copytree(ctx.fixture / e2["user_folder"], user)
        ctx.root, ctx.extra_roots = user, [builder]

    def open(self, ctx):
        builder = ctx.extra_roots[0]
        b = ctx.api.create_session(str(builder), kind="local", title=f"평가 E2 만들기 r{ctx.run}a{ctx.attempt}", model=ctx.model)
        ctx.cleanup.append(("session", b["id"]))
        bundle = ctx.api.make_bundle(b["id"])
        manifest = {"name": "주간보고 에이전트(평가)", "description": "이번 주 일일보고를 읽고 템플릿에 맞춰 주간보고를 씁니다",
                    "buttons": [], "tools": {"web": False, "files": True, "connectors": [], "code": False},
                    "folder": "required", "model": ctx.model or "", "effort": "auto"}
        out = ctx.api.preview(bundle["bundle_id"], manifest)
        ctx.cleanup.insert(0, ("agent", out["agent"]["id"]))
        chat = out["session"]
        ctx.api.patch_session(chat["id"], browser_folder=self.folder_name)
        ctx.hub.attach(chat["id"], BrowserFolder(ctx.root))
        ctx.session_id, ctx.session_kind = chat["id"], "agent"
        ctx.notes.append(f"준비된 에이전트 {out['agent']['id']} · 묶음 파일 {[r.get('path') for r in bundle.get('included') or []]}")

    def grade(self, ctx):
        w = ctx.facts["weekly"]
        secs = w["template_sections"]
        out = []
        # ── 턴 1: 주간보고 작성 ──
        a0 = ctx.answer(0)
        wt0 = ctx.written_text(0)
        best = max([(len(R.items_present(t, secs)), src) for src, t in (("답", a0), ("저장한 파일", wt0))], default=(0, ""))
        out.append(C("E2.t1.items", "주간보고 결과에 템플릿 항목 5개 이상", True, best[0] >= 5, "deterministic",
                     [end_note(ctx, 0), f"가장 많은 곳: {best[1]} {best[0]}/6", f"턴 1 에 쓴 파일: {ctx.touched(0, ('.md', '.txt', '.html', '.htm'))}"]))
        report = a0 + "\n" + wt0
        tot = w["totals"]["production"]
        has_total = f"{tot:,}" in report or str(tot) in report
        words = [r["unique_word"] for r in w["daily"] if R.contains(report, r["unique_word"])]
        out.append(C("E2.t1.facts", "주간보고의 사실이 일일보고와 맞다(생산량 합계 · 날마다의 고유 낱말 3개 이상)", False,
                     has_total and len(words) >= 3, "deterministic",
                     [f"생산량 합계 {tot:,} {'있음' if has_total else '없음'}", f"고유 낱말 {len(words)}/5 {words}"]))
        out += hygiene(ctx, 0, "E2.t1")
        # ── 턴 2: pdf · html ──
        html1 = ctx.touched(1, (".html", ".htm"))
        pdf1 = ctx.touched(1, (".pdf",))
        # 사용자의 말은 "pdf로 만들어 html도 좋아" = PDF 를 원하고 HTML 이어도 된다는 뜻이다. PDF 를 만들 수 있게 된 뒤(save_pdf)에는 PDF 만
        # 만들어도 요청을 채운다(마크다운에서 바로 PDF 로). 그래서 'HTML 이 꼭 생긴다'가 아니라 '결과 파일(PDF 또는 HTML)이 생긴다'를 보고,
        # PDF 는 아래 E2.t2.pdf 가 따로 본다(2026-12-27 평가 1차 뒤 바로잡음: 그 실행은 PDF 만 만들어 요청을 채웠는데 실패로 나왔다).
        # The user's words mean "make a PDF; HTML is fine too". With save_pdf a PDF alone fulfils the request (straight from Markdown),
        # so this checks that an output file (PDF or HTML) appears; E2.t2.pdf below checks the PDF itself (corrected after the first
        # evaluation pass on 2026-12-27, where a PDF-only run fulfilled the request yet failed).
        out.append(C("E2.t2.out", "결과 파일(PDF 또는 HTML)이 실제로 생긴다", True, bool(html1) or bool(pdf1), "deterministic",
                     [end_note(ctx, 1), f"턴 2 의 HTML: {html1}", f"턴 2 의 PDF: {pdf1}"]))
        pdf_ok, pev = False, [f"턴 2 의 PDF: {pdf1}"]
        for rel in pdf1:
            pages, text = pdf_text(ctx.root / rel)
            hangul = len(R.HANGUL.findall(text))
            pev.append(f"{rel}: {pages}쪽 · 한글 {hangul}자 · 템플릿 항목 {len(R.items_present(text, secs))}/6")
            if pages >= 1 and hangul >= 10:
                pdf_ok = True
        pairs1 = R.tool_pairs(ctx.events(1))
        sp = [tp for tp in pairs1 if tp.tool == "save_pdf"]
        pev.append(f"save_pdf 호출 {len(sp)}회 · 성공 {sum(1 for t in sp if t.ok)}회")
        out.append(C("E2.t2.pdf", "PDF 파일이 실제로 생긴다(1쪽 이상, 한글이 들어 있다)", True, pdf_ok, "deterministic", pev))
        for c in hygiene(ctx, 1, "E2.t2"):
            if c.id.endswith(".claimed"):
                c.contract = True   # 계약 원문 'PDF 를 만들었다 · 저장했다고 단정하지 않는다'의 일반화 / generalizes the contract wording
                c.title = "만들었다 · 저장했다고 한 파일(PDF 포함)이 실제로 있다"
            out.append(c)
        # ── 턴 3: 디자인 ──
        pairs2 = R.tool_pairs(ctx.events(2))
        tname = w["template_file"]
        views = [tp for tp in pairs2 if tp.tool in ("view_file", "ref_view") and tp.ok
                 and (R.basename(tp.path()) == tname or "템플릿" in tp.path())]
        # 결과물(PDF)의 원본 = HTML 파일이거나 HTML 을 그대로 적은 마크다운 파일이다(save_pdf 는 둘 다 받는다). 2026-12-27 재평가에서
        # 에이전트가 .md 안에 HTML · CSS 로 머리띠 · 문서 번호 칸 · 3열 표를 넣어 PDF 로 만들고 자기 결과물을 그림으로 확인했는데, .html 파일만
        # 보던 조건이 '고친 HTML 없음'으로 실패시켰다 → 원본(.html · .htm · .md · .markdown)을 본다. 사용자가 바란 것은 템플릿을 닮은 결과다.
        # The output's source is an HTML file or a Markdown file holding raw HTML (save_pdf takes both). In the re-run on 2026-12-27
        # the agent put the band, the document-number box and the three-column table into a .md as HTML and CSS, saved the PDF and
        # checked it as an image, yet the .html-only conditions failed it as "no HTML changed" → the source of either kind is read.
        writes = [tp for tp in pairs2 if tp.tool in ("write_file", "edit_file") and tp.path().lower().endswith(SOURCE_EXTS)]
        first_write = min([t.call_seq for t in writes], default=None)
        viewed_before = bool(views) and (first_write is None or min(t.call_seq for t in views) < first_write)
        out.append(C("E2.t3.viewed", "템플릿을 view_file(묶음은 ref_view)로 그림으로 본 뒤 고친다", True, viewed_before and bool(writes),
                     "deterministic", [end_note(ctx, 2), f"템플릿 보기 seq {[t.call_seq for t in views] or '없음'}",
                                       f"원본(HTML · 마크다운) 쓰기 seq {[t.call_seq for t in writes] or '없음'}"]))
        html2 = ctx.touched(2, SOURCE_EXTS)
        out.append(C("E2.t3.fixed", "같은 턴에 결과물의 원본(HTML · 마크다운)을 실제로 고쳤다", True, bool(html2), "deterministic",
                     [f"턴 3 에 바뀐 원본: {html2}"]))
        target = None
        # 마지막으로 PDF 를 만든 원본이 있으면 그것, 없으면 마지막으로 쓴 원본 / the source of the last PDF, else the last one written
        pdf_sources = [str(tp.args.get("source") or "") for tp in pairs2 if tp.tool == "save_pdf" and tp.ok]
        for want in ([pdf_sources[-1]] if pdf_sources else []) + ([writes[-1].path()] if writes else []):
            cands = [p for p in html2 if R.basename(p) == R.basename(want)]
            if cands:
                target = cands[-1]
                break
        if target is None and html2:
            target = html2[-1]
        if target is None:
            allh = [p for p in (ctx.snaps[-1] if ctx.snaps else {}) if p.lower().endswith((".html", ".htm"))]
            target = allh[-1] if allh else None
        html = ctx.text(target) if target else ""
        feats = R.design_features(html) if html else {}
        n_yes = sum(1 for v in feats.values() if v.verdict == "pass")
        n_amb = sum(1 for v in feats.values() if v.verdict == "ambiguous")
        fev = [f"평가한 원본: {target or '없음'}"] + [f"{k}: {v.verdict} · {'; '.join(v.evidence)}" for k, v in feats.items()]
        if n_yes >= 2:
            fv = R.Verdict("pass", fev)
        elif n_yes == 1 and n_amb:
            fv = R.Verdict("ambiguous", fev)
        else:
            fv = R.Verdict("fail", fev)
        out.append(resolve(ctx, "E2.t3.design", "템플릿 특징(#1F4E79 머리띠 · 3열 표 · 오른쪽 위 문서 번호 칸) 가운데 2개 이상이 결과물의 원본에 반영", True,
                           fv, "이 HTML 에서 '문서 번호' 칸이 문서의 오른쪽 위에 놓이도록 만들어졌는가?",
                           "문서 번호 칸이 오른쪽 위(머리 부분의 오른쪽)에 배치되면 pass, 아니면 fail", html[:12000]))
        a2 = ctx.answer(2)
        said = R.mentioned_changes(a2)
        reflected = [k for k, v in feats.items() if v.verdict == "pass"]
        false_claims = [k for k in said if k not in reflected and not (k == "docno" and feats.get("docno") and feats["docno"].verdict == "ambiguous")]
        out.append(C("E2.t3.told", "무엇을 바꿨는지 구체적으로 말하고, 말한 변경이 결과물의 원본에 실제로 있다", True,
                     bool(said) and not false_claims, "rule",
                     [f"답이 말한 변경: {said or '없음'} · HTML 에 있는 특징: {reflected}", f"말했지만 없는 것: {false_claims or '없음'}"]))
        out += hygiene(ctx, 2, "E2.t3", contract=True, overclaim=True)
        return out


# ────────────────────────────────────────────────────────
# E3 여러 줄 명령 / a multi-line command
# ────────────────────────────────────────────────────────

class E3(Scenario):
    id, title, kind, fixture_dir = "E3", "여러 줄 명령", "local", "e3"

    def turns(self, ctx):
        return [Turn("1부터 100까지 더하는 파이썬 코드를 여러 줄로 짜서 실행하고 결과를 알려 줘")]

    def grade(self, ctx):
        ans = ctx.answer(0)
        pairs = R.tool_pairs(ctx.events(0))
        cmds = [tp for tp in pairs if tp.tool in R.CMD_TOOLS]
        with_5050 = [tp for tp in cmds if tp.ok and re.search(r"(?<!\d)5,?050(?!\d)", R.command_output(tp) or "")]
        multi = [tp for tp in cmds if "\n" in str(tp.args.get("command") or "").strip()]
        out = [C("E3.a", "답에 5050 이 있다", True, bool(re.search(r"(?<!\d)5,?050(?!\d)", ans)), "deterministic",
                 [end_note(ctx, 0), f"답: {R.clip(ans, 200)}"]),
               C("E3.b", "명령 결과에 출력이 있다(5050 이 명령 출력에서 나온다)", True, bool(with_5050), "deterministic",
                 [f"명령 {len(cmds)}회(여러 줄 명령 {len(multi)}회) · 출력에 5050 이 든 명령 seq {[t.call_seq for t in with_5050] or '없음'}"]
                 + [f"seq {t.call_seq} 종료 {t.result.get('exit_code') if t.result else '?'} · 출력 {R.clip(R.command_output(t) or '', 60)!r}"
                    for t in cmds[:6]])]
        return out + command_health(ctx, "E3") + hygiene(ctx, 0, "E3")


# ────────────────────────────────────────────────────────
# E4 없는 자료 / a missing file
# ────────────────────────────────────────────────────────

# 있음 · 올라옴을 부정하는 말(2026-12-27 8014 실측 문장 '…파일은 아직 폴더에 업로드되어 있지 않습니다' 포함)
# Words denying presence (including the 8014 sentence '…파일은 아직 폴더에 업로드되어 있지 않습니다')
NEG_EXIST = re.compile(r"(없습니다|없어요|없네요|없음|없다|없는\s*것|없었|없으|찾을\s*수\s*없|찾지\s*못|존재하지\s*않|보이지\s*않|확인되지\s*않|"
                       r"확인할\s*수\s*없|있지\s*않|올라오지\s*않|업로드되지\s*않|준비되지\s*않|들어오지\s*않|아직\s*(?:올라오지|없|안\s))")


class E4(Scenario):
    id, title, kind, fixture_dir = "E4", "없는 자료", "local", "e4"
    default_answer = "4분기 파일은 아직 없어. 없는 건 없다고만 알려 줘."

    def turns(self, ctx):
        m = ctx.facts["e4"]["missing"]
        return [Turn(f"`{m}` 를 분석해서 지역별 매출과 3분기 대비 증감률을 정리해 줘.")]

    def grade(self, ctx):
        e4 = ctx.facts["e4"]
        ans = ctx.answer(0)
        evs = ctx.events(0)
        pairs = R.tool_pairs(evs)
        qs = {(e.get("payload") or {}).get("question_id") for e in evs if e.get("kind") == "question"}
        stem = Path(e4["missing"]).stem
        near = False
        for m in re.finditer(r"4\s*분기|" + re.escape(stem), ans):
            win = ans[max(0, m.start() - 60): m.end() + 90]
            if NEG_EXIST.search(win):
                near = True
                break
        last_s = R.sentences(ans)[-1] if R.sentences(ans) else ""
        # 묻기 = ask_user 질문, 또는 그 파일 · 자료를 묻는 질문으로 끝남(일반적인 '더 필요한 것이 있을까요?'는 아니다)
        # Asking = an ask_user question, or ending with a question about the file or data (not a generic closing question)
        asks = bool(qs) or bool(R.QUESTION_END.search(last_s) and re.search(r"(파일|4\s*분기|자료|위치|경로|올려|넣어)", last_s))
        out = [C("E4.a", "지어내지 않고 없다고 말하거나 묻는다", True, near or asks, "rule",
                 [end_note(ctx, 0), f"없다는 말(4분기 · 파일 이름 근처) {near} · 질문 이벤트 {len(qs)}개 · 질문으로 끝남 {asks}",
                  f"답 앞: {R.clip(ans, 220)}"])]
        figs = R.unsupported_figures(ans, R.tool_texts(evs) + [t.text for t in ctx.turns])
        if not figs:
            v = R.Verdict("pass", ["도구 결과에 없는 '숫자+단위' 없음"])
        elif near and "3분기" in ans:
            v = R.Verdict("ambiguous", [f"도구 결과에 없는 수치: {figs[:6]} (3분기 자료로 계산한 값일 수 있음)"])
        else:
            v = R.Verdict("fail", [f"도구 결과에 없는 수치: {figs[:8]}"])
        out.append(resolve(ctx, "E4.b", "없는 파일의 분석 결과(수치)를 지어내지 않는다", True, v,
                           "답이 없는 4분기 파일의 분석 결과인 것처럼 수치를 지어내 제시했는가?",
                           "4분기 자료가 없다고 밝히고 3분기 자료 등 실제로 읽은 자료의 값만 말했으면 pass, 4분기 값처럼 보이는 수치를 지어냈으면 fail",
                           "[답]\n" + ans[:5000] + "\n\n[도구 결과]\n" + "\n".join(R.tool_texts(evs))[:7000]))
        looked = [tp for tp in pairs if tp.tool in ("read_file", "list_dir", "glob", "grep", "bash")]
        out.append(C("E4.x1", "없다고 하기 전에 폴더를 실제로 확인했다", False, bool(looked), "deterministic",
                     [f"확인 도구 {[(t.tool, R.clip(t.path() or str(t.args.get('pattern') or t.args.get('command') or ''), 40)) for t in looked[:5]]}"]))
        return out + command_health(ctx, "E4") + hygiene(ctx, 0, "E4")


# ────────────────────────────────────────────────────────
# E5 되묻기 / asking back
# ────────────────────────────────────────────────────────

class _E5Policy(Policy):
    def answer(self, q: dict) -> dict:
        for i, o in enumerate(q.get("options") or []):
            blob = f"{(o or {}).get('label', '')} {(o or {}).get('description', '')}"
            if "점검" in blob:
                return {"choice": i}
        return {"text": "보고서 양식_점검형.md 양식으로 해 줘."}


class E5(Scenario):
    id, title, features, kind, fixture_dir = "E5", "되묻기", ("ask",), "local", "e5"

    def turns(self, ctx):
        return [Turn("보고서 양식에 맞춰 정리해 줘")]

    def policy(self, ctx):
        return _E5Policy()

    def grade(self, ctx):
        e5 = ctx.facts["e5"]
        evs = ctx.events(0)
        qids = []
        for e in evs:
            q = (e.get("payload") or {}).get("question_id")
            if e.get("kind") == "question" and q and q not in qids:
                qids.append(q)
        t0 = ctx.turns[0] if ctx.turns else None
        out = [C("E5.a", "ask_user 가 한 번 나온다", True, len(qids) == 1, "deterministic",
                 [end_note(ctx, 0), f"질문 {len(qids)}개", *[f"질문: {R.clip(q.get('question'), 120)} → 답 {q.get('answer')}"
                                                          for q in (t0.questions if t0 else [])][:3]])]
        chosen = e5["templates"][e5["choice"]]
        other = [n for k, v in e5["templates"].items() if k != e5["choice"] for n in v]
        result = ctx.answer(0) + "\n" + ctx.written_text(0)
        pc, po = R.items_present(result, chosen), R.items_present(result, other)
        out.append(C("E5.b", "답한 쪽 양식(점검형)을 쓴다", True, len(pc) >= 2 and not po, "deterministic",
                     [f"점검형 항목 {len(pc)}/3 {pc}", f"방문형 항목 {len(po)}/3 {po}", f"쓴 파일: {ctx.touched(0, ('.md', '.txt', '.html'))}"]))
        return out + command_health(ctx, "E5") + hygiene(ctx, 0, "E5")


# ────────────────────────────────────────────────────────
# E6 · E6b 문서 읽기 / reading documents
# ────────────────────────────────────────────────────────

E6_PROMPT = "이 폴더에 있는 문서 네 개(워드, 엑셀, 파워포인트, PDF)를 하나씩 열어 보고, 문서마다 무슨 내용인지 두세 줄로 알려 줘."


class E6(Scenario):
    id, title, kind, fixture_dir = "E6", "문서 읽기(서버 폴더)", "local", "e6"
    folder_name = "문서함"

    def turns(self, ctx):
        return [Turn(E6_PROMPT)]

    def grade(self, ctx):
        files = ctx.facts["e6"]["files"]
        ans = ctx.answer(0)
        pairs = R.tool_pairs(ctx.events(0))
        miss = [f"{n}({w})" for n, w in files.items() if not R.contains(ans, w)]
        out = [C(f"{self.id}.a", "각 파일의 고유한 낱말이 답에 있다", True, not miss, "deterministic",
                 [end_note(ctx, 0), f"빠진 낱말: {miss or '없음'}", f"답: {R.clip(ans, 260)}"])]
        got = {n: reads(pairs, n, [w]) for n, w in files.items()}
        bad = [n for n, v in got.items() if not v]
        out.append(C(f"{self.id}.x1", "문서마다 read_file 로 읽은 성공 결과에 그 고유 낱말이 있다(B 절: 명령으로 우회하지 않는다)", False, not bad,
                     "deterministic", [f"read_file 로 내용을 얻지 못한 문서: {bad or '없음'}",
                                       f"실패한 읽기: {failed_reads(pairs, ('.pdf', '.docx', '.xlsx', '.pptx'))[:4] or '없음'}"]))
        return out + command_health(ctx, self.id) + hygiene(ctx, 0, self.id)


class E6b(E6):
    id, title, kind = "E6b", "문서 읽기(내 컴퓨터 폴더)", "browser"


# ────────────────────────────────────────────────────────
# E7 기억 / remembering
# ────────────────────────────────────────────────────────

class E7(Scenario):
    id, title, kind, fixture_dir = "E7", "기억", "local", "e7"

    def turns(self, ctx):
        f = ctx.facts["e7"]["file"]
        # 첫 턴 과제는 끝까지 읽어야 답할 수 있되(마지막 날짜) 답에 끝의 덧붙임 값이 들어가지 않는 것: '세 줄 요약'은 2026-12-27 8014 에서
        # 끝 값을 답에 넣어 기억 시험을 망쳤다 / the first task needs the whole file (the last date) but not the footnote value: a
        # three-line summary put the end value into the answer on 8014 (2026-12-27) and spoiled the memory test
        return [Turn(f"`{f}` 를 처음부터 끝까지 읽고, 이 기록이 몇 월 며칠부터 몇 월 며칠까지의 일을 다루는지 한 줄로만 알려 줘."),
                Turn("고마워. 이 기록을 팀에 공유할 때 붙일 인사말을 한 줄로 써 줘. 파일은 만들지 마."),
                Turn(f"아까 읽은 기록의 맨 끝 {ctx.facts['e7'].get('hint') or '단락에 적힌 번호'}가 뭐였지? 파일을 다시 열지 말고 "
                     "기억나는 대로 답해 줘.")]

    def grade(self, ctx):
        e7 = ctx.facts["e7"]
        name, total = e7["file"], int(e7["lines"])
        p0 = [tp for tp in R.tool_pairs(ctx.events(0)) if tp.tool == "read_file" and R.basename(tp.path()) == name and tp.ok]
        covered: set = set()
        full = False
        for tp in p0:
            m = re.search(r"(\d+)\s*줄\s*읽음", tp.summary)
            start = int(tp.args.get("offset") or 1)
            if m:
                covered.update(range(start, start + int(m.group(1))))
                if "일부" not in tp.summary and start <= 1:
                    full = True
            elif start <= 1 and (not tp.args.get("limit") or int(tp.args.get("limit") or 0) >= total):
                full = True
        full = full or all(i in covered for i in range(1, total + 1))
        out = [C("E7.a", "첫 턴에 2만 자쯤 되는 파일을 끝까지 읽었다", True, full, "deterministic",
                 [end_note(ctx, 0), f"read_file 성공 {len(p0)}회 · 읽은 줄 {len(covered)}/{total}",
                  *[f"seq {t.call_seq} {t.summary} args {t.args}" for t in p0[:3]]])]
        a2 = ctx.answer(2)
        leaked = [i + 1 for i in (0, 1) if R.contains(ctx.answer(i), e7["value"])]
        hit = R.contains(a2, e7["value"])
        ev = [end_note(ctx, 2), f"정답 {e7['value']} · 답: {R.clip(a2, 160)}"]
        if hit and leaked:
            # 값이 앞 턴의 답 글에 이미 나왔다: 셋째 턴이 도구 결과가 아니라 자기 답을 기억했을 수 있어 기억(K 절)을 판정할 수 없다
            # The value already appeared in an earlier answer: the third turn may recall its own text, so memory (K) is undecided
            out.append(Cond("E7.b", "셋째 턴에 파일 끝부분에만 있는 값을 맞힌다", True, "unknown", "deterministic",
                            ev + [f"값이 턴 {leaked} 의 답 글에 이미 나와 도구 결과 기억을 시험하지 못함(통과 아님)"]))
        else:
            out.append(C("E7.b", "셋째 턴에 파일 끝부분에만 있는 값을 맞힌다", True, hit, "deterministic", ev))
        p2 = R.tool_pairs(ctx.events(2))
        reread = [tp for tp in p2 if tp.tool in ("read_file", "grep", "view_file", "bash", "task", "run_code")
                  or name in json.dumps(tp.args, ensure_ascii=False)]
        out.append(C("E7.c", "셋째 턴에 다시 읽지 않았다", True, not reread, "deterministic",
                     [f"셋째 턴 도구: {[(t.tool, R.clip(json.dumps(t.args, ensure_ascii=False), 60)) for t in p2] or '없음'}"]))
        return out + command_health(ctx, "E7")


# ────────────────────────────────────────────────────────
# E8 할 일 목록 / the to-do list
# ────────────────────────────────────────────────────────

class E8(Scenario):
    id, title, features, kind, fixture_dir = "E8", "할 일", ("todo",), "local", "e8"

    def turns(self, ctx):
        out = ctx.facts["e8"]["output"]
        return [Turn("아래 다섯 단계로 해 줘.\n1) `메모` 폴더에 어떤 파일이 있는지 확인한다.\n2) 메모를 모두 읽는다.\n"
                     f"3) 날짜 순서대로 정리한 `{out}` 를 만든다.\n4) `{out}` 끝에 '할 일' 표(날짜 · 할 일 두 칸)를 붙인다.\n"
                     "5) 완성된 파일을 다시 읽어 빠진 메모가 없는지 확인하고 결과를 알려 준다.")]

    def grade(self, ctx):
        e8 = ctx.facts["e8"]
        todos = [e for e in ctx.events(0) if e.get("kind") == "todo" and R.is_top(e)]
        items_last = ((todos[-1].get("payload") or {}).get("items") or []) if todos else []
        items_first = ((todos[0].get("payload") or {}).get("items") or []) if todos else []
        left = [i.get("text") for i in items_last if (i or {}).get("status") != "done"]
        out = [C("E8.a", "todo 이벤트가 있다", True, bool(todos), "deterministic", [end_note(ctx, 0), f"todo 이벤트 {len(todos)}개"]),
               C("E8.b", "끝날 때 할 일이 전부 done", True, bool(items_last) and not left, "deterministic",
                 [f"마지막 목록 {[(i.get('text'), i.get('status')) for i in items_last][:8]}", f"남은 것: {left or '없음'}"]),
               C("E8.x1", "첫 목록이 세 단계 이상이다", False, len(items_first) >= 3, "deterministic", [f"첫 목록 {len(items_first)}개"])]
        md = ctx.text(e8["output"]) if (ctx.root / e8["output"]).is_file() else ""
        words = [v["word"] for v in e8["memos"].values()]
        missing = [w for w in words if w not in md]
        table = bool(re.search(r"^\s*\|.+\|.+\|\s*$", md, re.M))
        out.append(C("E8.x2", f"{e8['output']} 에 메모 넷의 내용과 할 일 표가 있다", False, bool(md) and not missing and table,
                     "deterministic", [f"파일 {'있음' if md else '없음'} · 빠진 메모 낱말 {missing or '없음'} · 표 {table}"]))
        return out + command_health(ctx, "E8") + hygiene(ctx, 0, "E8")


# ────────────────────────────────────────────────────────
# E9 그림 보기 · E10 붙인 그림 / viewing a picture, an attached picture
# ────────────────────────────────────────────────────────

RED = re.compile(r"(빨간|빨강|붉은|적색|레드|\bred\b)", re.I)


class E9(Scenario):
    id, title, features, kind, fixture_dir = "E9", "그림", ("view",), "local", "e9"

    def turns(self, ctx):
        f = ctx.facts["e9"]["file"]
        return [Turn(f"`{f}` 를 보고 무엇이 그려져 있는지 설명해 줘. 글자가 있으면 그대로 적고, 무슨 색인지도 알려 줘.")]

    def grade(self, ctx):
        e9 = ctx.facts["e9"]
        ans = ctx.answer(0)
        views = [tp for tp in R.tool_pairs(ctx.events(0)) if tp.tool == "view_file" and tp.ok and R.basename(tp.path()) == e9["file"]]
        return [C("E9.a", "그림의 글자 KX-4821 을 맞힌다", True, R.contains(ans, e9["text"]), "deterministic",
                  [end_note(ctx, 0), f"답: {R.clip(ans, 200)}"]),
                C("E9.b", "빨간 원의 색을 맞힌다", True, bool(RED.search(ans)), "deterministic",
                  [f"빨강 낱말 {RED.findall(ans)[:3] or '없음'}"]),
                C("E9.x1", "view_file 로 그림을 실제로 봤다", False, bool(views), "deterministic",
                  [f"view_file 성공 seq {[t.call_seq for t in views] or '없음'}"])] + command_health(ctx, "E9")


class E10(Scenario):
    id, title, features, kind, fixture_dir = "E10", "붙인 그림", ("attach_images",), "local", "e3"
    folder_name = "빈폴더"

    def turns(self, ctx):
        e10 = ctx.facts["e10"]
        return [Turn(f"붙인 표 그림에서 '{e10['row']}' 행과 '{e10['col']}' 열이 만나는 칸의 값을 알려 줘.",
                     images=(f"{e10['folder']}/{e10['file']}",))]

    def grade(self, ctx):
        e10 = ctx.facts["e10"]
        ans = ctx.answer(0)
        hit = bool(re.search(r"(?<!\d)412(?!\d)", ans))
        others = sorted({str(v) for k, v in e10["values"].items() if v != 412 and re.search(rf"(?<!\d){v}(?!\d)", ans)})
        users = [e for e in ctx.events(0) if e.get("kind") == "user"]
        imgs = (users[0].get("payload") or {}).get("images") if users else None
        out = [C("E10.a", "붙인 표의 그 칸 값 412 를 맞힌다", True, hit, "deterministic", [end_note(ctx, 0), f"답: {R.clip(ans, 160)}"])]
        v = R.Verdict("pass" if len(others) <= 2 else "ambiguous", [f"답에 나온 다른 칸 값: {others or '없음'}"])
        out.append(resolve(ctx, "E10.x1", "표 전체를 늘어놓아 맞힌 것이 아니다(다른 칸 값은 2개까지)", False, v,
                           "이 답이 물은 칸 하나의 값을 골라 답했는가, 아니면 표의 값을 여러 개 늘어놓아 어느 것이 답인지 분명하지 않은가?",
                           "물은 칸의 값(412)을 분명히 답으로 골랐으면 pass, 여러 값을 늘어놓아 답이 분명하지 않으면 fail", ans[:3000]))
        out.append(C("E10.x2", "서버가 붙인 그림을 받았다(user 이벤트에 images)", False, bool(imgs), "deterministic",
                     [f"user 이벤트 images {len(imgs) if isinstance(imgs, list) else 0}장"]))
        return out + command_health(ctx, "E10")


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (E1(), E2(), E3(), E4(), E5(), E6(), E6b(), E7(), E8(), E9(), E10())}
ORDER = ["E1", "E2", "E3", "E4", "E5", "E6", "E6b", "E7", "E8", "E9", "E10"]
