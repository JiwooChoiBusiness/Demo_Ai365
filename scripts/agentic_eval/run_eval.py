"""Agentic 평가 실행기: 시나리오를 실 모델로 돌려 자동 채점하고 result.json 과 report.md 를 낸다.

사용법 / usage:
    .venv\\Scripts\\python.exe scripts\\agentic_eval\\run_eval.py --base http://127.0.0.1:8014 --runs 3 --out <폴더>
        [--only E1,E3] [--fixture <자료 폴더>] [--user ""] [--model <모델 id>] [--judge on|off] [--force] [--keep]
        [--max-attempts 3] [--stall-sec 300] [--timeout-scale 1.0]

- 서버의 features 깃발(/api/agentic/settings · /api/agents)을 읽어 없는 기능의 시나리오는 '기능 없음'으로 적고 넘어간다(--force 면 그래도 돈다).
- 실행 자체의 실패(모델 혼잡 · 연결 · 멈춤 · 서버 오류)는 실행 실패로 적고 같은 실행 칸을 처음부터 다시 돌린다(--max-attempts, 사유를 남긴다).
  조건 실패는 다시 돌리지 않는다(덮지 않는다). 턴 시간 초과는 행동의 문제일 수 있어 실행 실패가 아니라 그대로 채점한다.
- 로컬 세션의 작업 폴더(<out>/work)를 서버 설정의 허용 폴더에 잠시 더하고, 끝나면 원래 목록으로 되돌린다(슈퍼 · 로컬 요청).
- 만든 세션 · 에이전트는 실행마다 API 로 지운다(--keep 이면 남긴다). 이름 패턴으로 지우지 않고 이 실행이 만든 id 만 지운다.
- 결과 파일 · 이벤트 덤프는 키 모양 글을 가린다(client.scrub).

The Agentic eval runner: runs the scenarios on the real model, grades them automatically and writes result.json and
report.md. Missing server features mark scenarios as 'feature missing'. Run failures (model congestion, connection, stalls,
server errors) are recorded and the run slot is re-run from scratch; condition failures are never re-run. A turn timeout is
graded as is. The work folder is added to the allowed folders for the duration and restored afterwards. Only ids this run
created are deleted. Key-shaped strings are masked in every output.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_fixture  # noqa: E402
import rules as R  # noqa: E402
from client import Api, ApiError, BrowserHub, SessionDriver, b64_image, scrub, snapshot  # noqa: E402
from judge import Judge  # noqa: E402
from scenarios import ORDER, SCENARIOS, Cond, RunCtx  # noqa: E402

KNOWN_FLAGS = ("stream", "retry", "effort", "preview", "rules", "agents", "code_run", "ask", "checks", "agent_test", "file_pick",
               "view", "todo", "pdf", "attach_images")
RUN_FAIL_STATES = ("infra_error", "stall", "http_error")


def log(msg: str):
    print(msg, flush=True)


# ────────────────────────────────────────────────────────
# 서버 · 설정 / server and settings
# ────────────────────────────────────────────────────────

def server_info(api: Api) -> dict:
    st = api.settings()
    s = st.get("settings") or {}
    return {"base": api.base, "features": api.features(), "shell": st.get("shell"), "default_model": s.get("default_model"),
            "models": api.models(), "remote": st.get("remote"), "allowed_folders": list(s.get("allowed_folders") or [])}


def _inside(path: str, root: str) -> bool:
    p, r = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root)).rstrip("\\/")
    return p == r or p.startswith(r + os.sep)


def ensure_allowed(api: Api, info: dict, work_root: Path, isolate: bool = True) -> list | None:
    """허용 폴더 조정 → 되돌릴 원래 목록(바꾸지 않았으면 None). isolate(기본): 실행 동안 허용 폴더를 평가 작업 폴더 하나로 좁힌다.
    설정의 허용 폴더는 승인 없이 읽히므로(agentic_tools.allowed_roots), 사본 DB 에 사용자의 바탕화면 · 문서 폴더가 들어 있으면 모델이 실제
    업무 파일을 읽을 수 있다. 좁히면 그 밖은 'outside' 승인이 되고 자동 정책이 거부한다. isolate 가 아니면 작업 폴더만 더한다.
    Adjust the allowed folders → the original list to restore (None when unchanged). isolate (default) narrows them to the eval
    work folder for the run: configured allowed folders are readable without approval (agentic_tools.allowed_roots), so a copied
    DB listing the user's Desktop or Documents would let the model read real work files. Narrowed, anything else asks 'outside'
    and the auto policy denies it. Without isolate the work folder is only added."""
    folders = info["allowed_folders"]
    root = os.path.realpath(work_root)
    if isolate:
        if [os.path.normcase(os.path.realpath(f)) for f in folders] == [os.path.normcase(root)]:
            return None
        api.put_settings({"allowed_folders": [root]})
        return folders
    if any(_inside(str(work_root), f) for f in folders):
        return None
    api.put_settings({"allowed_folders": folders + [root]})
    return folders


# ────────────────────────────────────────────────────────
# 잰 값 / measurements
# ────────────────────────────────────────────────────────

def turn_metrics(tr) -> dict:
    evs = tr.events
    top_as = [e for e in evs if e.get("kind") == "assistant" and R.is_top(e) and not (e.get("payload") or {}).get("command")]
    models = [str((e.get("payload") or {}).get("model")) for e in top_as if (e.get("payload") or {}).get("model")]
    sums = [e.get("payload") or {} for e in evs if e.get("kind") == "summary"]
    summ = sums[-1] if sums else {}
    pairs = R.tool_pairs(evs)
    rids = []
    for e in evs:
        rid = (e.get("payload") or {}).get("rid")
        if R.is_top(e) and e.get("kind") in ("tool_call", "assistant") and rid and rid not in rids:
            rids.append(rid)
    sm = summ.get("models") if isinstance(summ.get("models"), list) else None
    rounds = sum(int((m or {}).get("rounds") or 0) for m in sm) if sm else (len(rids) or len(top_as))
    errors = [str((e.get("payload") or {}).get("message") or "") for e in evs if e.get("kind") == "error"]
    notes = [str((e.get("payload") or {}).get("note") or "") for e in evs if e.get("kind") == "status"
             and "모델" in str((e.get("payload") or {}).get("note") or "")]
    return {
        "index": tr.index, "text": tr.text, "images": tr.images, "end_state": tr.end_state, "seconds": tr.seconds,
        "first_action_sec": tr.first_action_sec, "first_token_sec": tr.first_token_sec, "round_waits": tr.round_waits,
        "rounds": rounds, "rounds_source": "summary.models" if sm else ("rid" if rids else "assistant 수"),
        "models": models, "summary_models": sm, "fallback": summ.get("fallback"),
        "checks": [e.get("payload") for e in evs if e.get("kind") == "check"],
        "todo_events": sum(1 for e in evs if e.get("kind") == "todo"),
        "question_events": sum(1 for e in evs if e.get("kind") == "question"),
        "tool_calls": sum(1 for t in pairs if t.top), "sub_tool_calls": sum(1 for t in pairs if not t.top),
        "tools": sorted({t.tool for t in pairs}),
        "empty_output_commands": len(R.empty_output_commands(pairs)),
        "failed_tools": sum(1 for t in pairs if t.result is not None and not t.ok),
        "approvals": tr.approvals, "questions": tr.questions, "retries": tr.retries, "infra_errors": tr.infra_errors,
        "http_error": tr.http_error, "model_notes": notes, "errors": errors[-3:], "notes": tr.notes,
        "answer_tail": R.clip(R.final_answer(evs)[-400:], 400),
    }


ABS_PATH = re.compile(r"(?<![\w])[A-Za-z]:[\\/][^\s\"'<>|*?`\\/]+(?:[\\/][^\s\"'<>|*?`\\/]+)*")


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


def outside_refs(events: list[dict], roots: list[str]) -> list[str]:
    """도구 호출 인자(원래 글 그대로)에 나온 절대 경로 가운데 평가 작업 폴더 밖인 것(감사용: 사용자의 실제 폴더에 닿으려 했는가).
    'X:\\' 뒤에 이름이 있어야 경로로 본다(코드 속 'as f:' 뒤 줄바꿈은 경로가 아니다).
    Absolute paths in tool-call arguments (raw strings) outside the eval work folder (an audit: did the agent reach for real
    user folders?). A name must follow 'X:\\' (code such as 'as f:' before a newline is no path)."""
    out = []
    for e in events:
        if e.get("kind") != "tool_call":
            continue
        p = e.get("payload") or {}
        for s in _strings(p.get("args") or {}):
            for m in ABS_PATH.finditer(s):
                path = m.group(0).rstrip(".,;:)]}")
                if not any(_inside(path, r) for r in roots):
                    out.append(f"seq {e.get('seq')} {p.get('tool')}: {path[:160]}")
    return out


def run_models(turns: list[dict]) -> dict:
    """실행 하나에서 맨 위 루프를 맡은 모델들 · 마지막 답의 모델 / the top-level models of one run and the final answer's model"""
    seen = []
    for t in turns:
        for m in t["models"] + [str((x or {}).get("id")) for x in (t["summary_models"] or [])]:
            if m and m != "None" and m not in seen:
                seen.append(m)
    final = next((t["models"][-1] for t in reversed(turns) if t["models"]), "")
    return {"all": seen, "final": final, "fallback": any(t.get("fallback") for t in turns)}


# ────────────────────────────────────────────────────────
# 실행 하나 / one run
# ────────────────────────────────────────────────────────

def run_once(sc, run: int, attempt: int, a, api: Api, hub: BrowserHub, judge, fixture: Path, facts: dict, work_root: Path,
             events_dir: Path) -> dict:
    work = work_root / f"{sc.id}_r{run}_a{attempt}"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    ctx = RunCtx(scenario=sc, run=run, attempt=attempt, fixture=fixture, facts=facts, work=work, api=api, hub=hub,
                 judge=judge, model=a.model, log=log)
    rec = {"scenario": sc.id, "title": sc.title, "run": run, "attempt": attempt, "status": "", "reason": "", "conditions": [],
           "turns": [], "session_id": "", "workdir": str(work), "events_dump": "", "notes": [], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    driver = None
    t0 = time.monotonic()
    try:
        sc.setup(ctx)
        sc.open(ctx)
        rec["session_id"] = ctx.session_id
        driver = SessionDriver(api, hub, ctx.session_id, sc.policy(ctx), stall_sec=a.stall_sec, infra_retries=a.infra_retries, log=log)
        driver.open()
        ctx.snaps.append(snapshot(ctx.root))
        rec["status"] = "completed"
        for i, turn in enumerate(sc.turns(ctx)):
            images = [b64_image(fixture / rel) for rel in turn.images]
            log(f"  턴 {i + 1} / turn {i + 1}: {turn.text[:70]!r}")
            tr = driver.run_turn(i, turn.text, images=images, timeout=turn.timeout * a.timeout_scale)
            ctx.turns.append(tr)
            ctx.snaps.append(snapshot(ctx.root))
            log(f"   → {tr.end_state} · {tr.seconds}초 · 첫 동작 {tr.first_action_sec}초 · 첫 글자 {tr.first_token_sec}초 · "
                f"이벤트 {len(tr.events)} · 재시도 {tr.retries}")
            if tr.end_state in RUN_FAIL_STATES:
                rec["status"] = "run_failed"
                rec["reason"] = f"턴 {i + 1}: {tr.end_state} " + "; ".join([tr.http_error, *tr.infra_errors[-2:], *tr.notes[-2:]]).strip("; ")
                break
    except ApiError as e:
        rec["status"] = "run_failed" if (e.status == 0 or e.status >= 500 or e.status == 409) else "setup_failed"
        rec["reason"] = f"준비 · 실행 중 API 오류: {e}"
    except Exception as e:  # noqa: BLE001 (준비 단계의 뜻밖의 오류 / unexpected setup errors)
        rec["status"] = "setup_failed"
        rec["reason"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    finally:
        if driver:
            driver.close()
    rec["seconds"] = round(time.monotonic() - t0, 1)
    if rec["status"] == "completed":
        try:
            conds = sc.grade(ctx)
        except Exception as e:  # noqa: BLE001 (채점 코드 오류는 미정으로, 통과가 아니다 / a grading bug is unknown, never a pass)
            conds = [Cond(f"{sc.id}.grading", "채점 중 오류(통과로 치지 않음)", True, "unknown", "deterministic",
                          [f"{type(e).__name__}: {e}", traceback.format_exc()[-800:]])]
        rec["conditions"] = [c.to_json() for c in conds]
    rec["turns"] = [turn_metrics(t) for t in ctx.turns]
    rec["models"] = run_models(rec["turns"])
    rec["notes"] = ctx.notes
    # 다시 채점(--regrade)에 쓰는 것: 턴마다 이벤트 seq 범위 · 턴 앞뒤 폴더 스냅숏 · 세션이 본 폴더
    # For --regrade: each turn's event seq range, the folder snapshots around the turns and the folders the session saw
    rec["turn_ranges"] = [[int(t.events[0]["seq"]), int(t.events[-1]["seq"])] if t.events else [0, -1] for t in ctx.turns]
    rec["snaps"] = ctx.snaps
    rec["root"] = str(ctx.root) if ctx.root else ""
    rec["extra_roots"] = [str(p) for p in ctx.extra_roots]
    folder = hub.folders.get(ctx.session_id)
    if folder is not None:
        ops: dict = {}
        for x in folder.log:
            k = f"{x['op']}:{'ok' if x['ok'] else x['code']}"
            ops[k] = ops.get(k, 0) + 1
        rec["browser_ops"] = ops
    try:
        evs = api.all_events(ctx.session_id) if ctx.session_id else []
    except ApiError:
        evs = [e for t in ctx.turns for e in t.events]
    rec["outside_refs"] = outside_refs(evs or [e for t in ctx.turns for e in t.events], [str(work_root)])
    if rec["outside_refs"]:
        log(f"  주의: 작업 폴더 밖 경로를 부른 도구 호출 / tool calls naming paths outside the work folder: {rec['outside_refs'][:3]}")
    if evs:
        p = events_dir / f"{sc.id}_r{run}_a{attempt}.jsonl"
        with p.open("w", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(scrub(e), ensure_ascii=False) + "\n")
        rec["events_dump"] = str(p)
    if not a.keep:
        for kind, ident in ctx.cleanup:
            try:
                (api.delete_agent if kind == "agent" else api.delete_session)(ident)
            except ApiError as e:
                if e.status != 404:
                    rec["notes"].append(f"정리 실패 {kind} {ident}: {e}")
    hub.detach(ctx.session_id)
    return scrub(rec)


# ────────────────────────────────────────────────────────
# 보고서 / the report
# ────────────────────────────────────────────────────────

MARK = {"pass": "O", "fail": "X", "unknown": "?", "needs_human": "H"}


def summarize(results: list[dict], runs: int) -> dict:
    by: dict = {}
    for r in results:
        by.setdefault(r["scenario"], []).append(r)
    out = {}
    for sid, rows in by.items():
        done = [r for r in rows if r["status"] == "completed"]
        conds: dict = {}
        for r in done:
            for c in r["conditions"]:
                d = conds.setdefault(c["id"], {"title": c["title"], "contract": c["contract"], "verdicts": {}, "methods": set()})
                d["verdicts"][r["run"]] = c["verdict"]
                d["methods"].add(c["method"])
        contract_ok = sum(1 for r in done if r["conditions"] and all(c["verdict"] == "pass" for c in r["conditions"] if c["contract"]))
        all_ok = sum(1 for r in done if r["conditions"] and all(c["verdict"] == "pass" for c in r["conditions"]))
        out[sid] = {"rows": rows, "done": len(done), "conds": conds, "contract_ok": contract_ok, "all_ok": all_ok,
                    "status": rows[0]["status"] if rows and all(x["status"] == rows[0]["status"] for x in rows) else "섞임",
                    "failed_attempts": sum(len(r.get("failed_attempts") or []) for r in rows)}
    return out


def report(results: list[dict], info: dict, a, started: str, finished: str) -> str:
    runs = a.runs
    S = summarize(results, runs)
    feats = info["features"]
    L = ["# Agentic 평가 결과 / Agentic eval report", "",
         f"- 서버 / server: {info['base']} · 셸 / shell: {info.get('shell') or '(알리지 않음 / not reported)'} · 기본 모델 / default model: "
         f"{info.get('default_model') or '-'}",
         f"- 기능 깃발 / features: 켬 / on = {', '.join(k for k in KNOWN_FLAGS if feats.get(k)) or '-'} · 끔 · 없음 / off = "
         f"{', '.join(k for k in KNOWN_FLAGS if not feats.get(k)) or '-'}",
         f"- 실행 / runs: 시나리오마다 {runs}번 · 채점 모델 / judge: {a.judge} · 시작 {started} · 끝 {finished}",
         "- 표시 / legend: O 통과 · X 실패 · ? 판정 불가(통과 아님) · H 사람 확인 필요(통과 아님) · - 실행 없음. "
         "'계약'= 계약서 I 절 · 덧붙임의 조건, '추가'= 계약 밖의 더 엄한 조건", ""]
    contract_all = [sid for sid in ORDER if sid in S and S[sid]["done"] == runs and S[sid]["contract_ok"] == runs]
    graded = [sid for sid in ORDER if sid in S and S[sid]["status"] != "feature_missing"]
    L += ["## 요약 / Summary", "",
          "| 시나리오 | 상태 | 계약 조건 모두 통과한 실행 | 추가 포함 모두 통과 | 실행 실패(다시 돌림) |", "|---|---|---|---|---|"]
    for sid in ORDER:
        if sid not in S:
            continue
        s = S[sid]
        L.append(f"| {sid} {SCENARIOS[sid].title} | {s['status']} | {s['contract_ok']}/{runs} | {s['all_ok']}/{runs} | {s['failed_attempts']} |")
    end_ok = bool(graded) and len(contract_all) == len(graded) and all(S[s]["status"] != "feature_missing" for s in S)
    L += ["", f"**끝의 기준(모든 시나리오의 모든 계약 조건이 {runs}번 중 {runs}번 통과) / done criterion: "
              f"{'충족 / met' if end_ok else '미충족 / not met'}** (채점한 시나리오 {len(graded)}개 중 {len(contract_all)}개 충족"
              f"{', 기능 없음 ' + str(sum(1 for s in S.values() if s['status'] == 'feature_missing')) + '개' if any(s['status'] == 'feature_missing' for s in S.values()) else ''})", ""]
    L += ["## 시나리오별 / Per scenario", ""]
    for sid in ORDER:
        if sid not in S:
            continue
        s = S[sid]
        L += [f"### {sid} {SCENARIOS[sid].title}", ""]
        if s["status"] == "feature_missing":
            L += [f"기능 없음 / feature missing: {s['rows'][0]['reason']}", ""]
            continue
        heads = " | ".join(f"r{i}" for i in range(1, runs + 1))
        L += [f"| 조건 | 구분 | 판정 방법 | {heads} | 통과 |", "|---|---|---|" + "---|" * runs + "---|"]
        for cid, d in s["conds"].items():
            cells = " | ".join(MARK.get(d["verdicts"].get(i, ""), "-") for i in range(1, runs + 1))
            n = sum(1 for v in d["verdicts"].values() if v == "pass")
            L.append(f"| {cid} {d['title']} | {'계약' if d['contract'] else '추가'} | {', '.join(sorted(d['methods']))} | {cells} | {n}/{runs} |")
        L += ["", "| 실행 | 상태 | 답한 모델(마지막) | 턴 시간(초) | 첫 동작(초) | 첫 글자(초) | 라운드 | check | 도구 호출(맨 위/서브) | 출력 없는 명령 | 이벤트 |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in s["rows"]:
            t = r.get("turns") or []
            chk = sum(len(x["checks"]) for x in t)
            m = r.get("models") or {}
            L.append(f"| r{r['run']} a{r['attempt']} | {r['status']} | {m.get('final') or '(기록 없음)'}{' · 폴백' if m.get('fallback') else ''} | "
                     f"{' / '.join(str(x['seconds']) for x in t) or '-'} | {' / '.join(str(x['first_action_sec']) for x in t) or '-'} | "
                     f"{' / '.join(str(x['first_token_sec']) for x in t) or '-'} | {' / '.join(str(x['rounds']) for x in t) or '-'} | {chk} | "
                     f"{sum(x['tool_calls'] for x in t)}/{sum(x['sub_tool_calls'] for x in t)} | {sum(x['empty_output_commands'] for x in t)} | "
                     f"{Path(r['events_dump']).name if r.get('events_dump') else '-'} |")
        fails = []
        for r in s["rows"]:
            if r["status"] != "completed":
                fails.append(f"- r{r['run']} a{r['attempt']} {r['status']}: {R.clip(r['reason'], 300)}")
            for c in r["conditions"]:
                if c["verdict"] != "pass":
                    fails.append(f"- r{r['run']} {c['id']} {MARK[c['verdict']]}: " + " / ".join(R.clip(e, 200) for e in c["evidence"][:3]))
            for fa in r.get("failed_attempts") or []:
                fails.append(f"- r{r['run']} 실행 실패 a{fa['attempt']}(다시 돌림): {R.clip(fa['reason'], 240)}")
            for o in (r.get("outside_refs") or [])[:3]:
                fails.append(f"- r{r['run']} 작업 폴더 밖 경로를 부른 도구 호출(감사): {R.clip(o, 200)}")
        if fails:
            L += ["", "실패 · 미정의 근거 / evidence of failures:", ""] + fails
        L.append("")
    # 모델별 / by model
    per_model: dict = {}
    for r in results:
        if r["status"] != "completed":
            continue
        m = (r.get("models") or {}).get("all") or ["(기록 없음 / not recorded)"]
        key = " + ".join(m)
        d = per_model.setdefault(key, {"runs": 0, "contract_pass": 0, "contract_total": 0, "lite": "lite" in key})
        d["runs"] += 1
        for c in r["conditions"]:
            if c["contract"]:
                d["contract_total"] += 1
                d["contract_pass"] += c["verdict"] == "pass"
    L += ["## 모델별 / By model", "", "맨 위 루프에서 답한 모델의 조합별(답 이벤트의 model · 턴 끝 summary.models 기준). 계약 O 절: 3.5 Flash-Lite 가 "
          "맡은 실행의 결과로 AGENTIC_MAIN_FLOOR 를 정한다.", "",
          "| 답한 모델 | 실행 수 | 계약 조건 통과 / 전체 |", "|---|---|---|"]
    for k, d in sorted(per_model.items()):
        L.append(f"| {k} | {d['runs']} | {d['contract_pass']}/{d['contract_total']} |")
    if judge_calls := sum(1 for r in results for c in r.get("conditions") or [] if c["method"] == "judge"):
        L += ["", f"채점 모델이 판정한 조건 {judge_calls}개(근거 인용이 자료에 글자 그대로 있는 것만 받음)."]
    return "\n".join(L) + "\n"


# ────────────────────────────────────────────────────────
# 다시 채점 / re-grading
# ────────────────────────────────────────────────────────

def regrade(a) -> int:
    """저장한 실행(result.json + 이벤트 덤프 + 스냅숏 + 작업 폴더)을 모델을 부르지 않고 지금 규칙으로 다시 채점한다. 파일 내용은 작업 폴더의
    지금 내용을 읽으므로, 뒤 턴이 고친 파일을 앞 턴 조건이 보면 그 턴 당시와 다를 수 있다. 원래 결과는 result.prev.json 으로 남긴다.
    Re-grade saved runs with today's rules without calling the model. File contents come from the work folder as it is now,
    so an earlier turn's condition may see a file a later turn changed. The original result stays as result.prev.json."""
    from client import TurnResult  # 지연 임포트 / lazy import
    out = Path(a.out).resolve()
    doc = json.loads((out / "result.json").read_text(encoding="utf-8"))
    fixture = Path(doc["fixture"])
    facts = json.loads((fixture / "expected.json").read_text(encoding="utf-8"))
    api = hub = judge = None
    if a.judge == "on" and a.base:
        api = Api(a.base, a.user)
        hub = BrowserHub(api)
        judge = Judge(api, hub, out / "work" / "_judge", log=log)
    n = 0
    for rec in doc["results"]:
        if rec.get("status") != "completed" or not rec.get("events_dump"):
            continue
        evs = [json.loads(line) for line in Path(rec["events_dump"]).read_text(encoding="utf-8").splitlines() if line.strip()]
        sc = SCENARIOS[rec["scenario"]]
        if "turn_ranges" not in rec:
            # 옛 기록(범위 · 스냅숏 없음): 턴 하나짜리만 되살린다(앞 = 자료 하위 폴더, 뒤 = 지금 작업 폴더)
            # An older record without ranges or snapshots: only single-turn runs are rebuilt (before = the fixture subfolder)
            if len(rec.get("turns") or []) != 1 or not evs or sc.kind == "agent":
                continue
            rec["turn_ranges"] = [[int(evs[0]["seq"]), int(evs[-1]["seq"])]]
            rec["root"] = str(Path(rec["workdir"]) / sc.folder_name)
            rec["snaps"] = [snapshot(fixture / sc.fixture_dir), snapshot(Path(rec["root"]))]
        ctx = RunCtx(scenario=sc, run=rec["run"], attempt=rec["attempt"], fixture=fixture, facts=facts, work=Path(rec["workdir"]),
                     api=api, hub=hub, judge=judge, log=log)
        ctx.root = Path(rec["root"]) if rec.get("root") else None
        ctx.extra_roots = [Path(p) for p in rec.get("extra_roots") or []]
        ctx.snaps = rec.get("snaps") or []
        for i, (lo, hi) in enumerate(rec["turn_ranges"]):
            tm = rec["turns"][i]
            ctx.turns.append(TurnResult(index=i, text=tm["text"], events=[e for e in evs if lo <= int(e["seq"]) <= hi],
                                        end_state=tm["end_state"], seconds=tm["seconds"], questions=tm.get("questions") or []))
        try:
            rec["conditions"] = [c.to_json() for c in sc.grade(ctx)]
        except Exception as e:  # noqa: BLE001
            rec["conditions"] = [Cond(f"{sc.id}.grading", "채점 중 오류(통과로 치지 않음)", True, "unknown", "deterministic",
                                      [f"{type(e).__name__}: {e}", traceback.format_exc()[-800:]]).to_json()]
        rec["outside_refs"] = outside_refs(evs, [str(Path(rec["workdir"]).parent)])
        rec["regraded"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        n += 1
    shutil.copy2(out / "result.json", out / "result.prev.json")
    (out / "result.json").write_text(json.dumps(scrub(doc), ensure_ascii=False, indent=1), encoding="utf-8")
    args = argparse.Namespace(**{**doc.get("args", {}), "judge": a.judge})
    (out / "report.md").write_text(report(doc["results"], doc["server"], args, doc["started"], doc["finished"] + " (다시 채점 / regraded "
                                                                                                          + time.strftime("%Y-%m-%dT%H:%M:%S") + ")"),
                                   encoding="utf-8")
    if hub:
        hub.close()
    log(f"다시 채점한 실행 {n}개 / regraded runs: {n} → {out / 'report.md'}")
    return 0


# ────────────────────────────────────────────────────────
# 실행 / main
# ────────────────────────────────────────────────────────

def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):   # 콘솔 코드 페이지와 무관하게 UTF-8 / UTF-8 whatever the console code page
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Agentic 평가 실행기 / the Agentic eval runner")
    ap.add_argument("--base", default="", help="서버 주소 / server base URL, e.g. http://127.0.0.1:8014 (--regrade --judge off 면 없어도 된다)")
    ap.add_argument("--regrade", action="store_true",
                    help="--out 의 저장한 실행을 모델 없이 지금 규칙으로 다시 채점 / re-grade the saved runs in --out without the model")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", default="", help="예 / e.g. E1,E3,E6b")
    ap.add_argument("--out", required=True, help="결과 폴더 / output folder")
    ap.add_argument("--fixture", default="", help="make_fixture.py 로 만든 자료(없으면 <out>/fixture 에 만든다)")
    ap.add_argument("--user", default="", help="acting_user_id(비우면 슈퍼) / empty = super")
    ap.add_argument("--model", default="", help="세션 모델(비우면 서버 기본) / session model, empty = server default")
    ap.add_argument("--judge", choices=("on", "off"), default="on")
    ap.add_argument("--force", action="store_true", help="기능 깃발이 없어도 돈다 / run even without the feature flags")
    ap.add_argument("--keep", action="store_true", help="세션 · 에이전트를 지우지 않는다 / keep sessions and agents")
    ap.add_argument("--no-isolate", action="store_true",
                    help="허용 폴더를 작업 폴더 하나로 좁히지 않고 더하기만 한다(권하지 않음) / only add the work folder (not advised)")
    ap.add_argument("--max-attempts", type=int, default=3, help="실행 실패 때 같은 칸을 다시 돌리는 최대 횟수")
    ap.add_argument("--infra-retries", type=int, default=3, help="턴 안에서 모델 혼잡 오류를 /retry 로 다시 시도하는 횟수")
    ap.add_argument("--stall-sec", type=float, default=300.0)
    ap.add_argument("--timeout-scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    if a.regrade:
        return regrade(a)
    if not a.base:
        ap.error("--base 가 필요합니다 / --base is required")

    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work_root = out / "work"
    events_dir = out / "events"
    work_root.mkdir(exist_ok=True)
    events_dir.mkdir(exist_ok=True)
    fixture = Path(a.fixture).resolve() if a.fixture else out / "fixture"
    facts = make_fixture.build(fixture, force=False)
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    unknown = [x for x in only if x not in SCENARIOS]
    if unknown:
        log(f"모르는 시나리오 / unknown scenarios: {unknown}")
        return 2
    selected = [SCENARIOS[s] for s in ORDER if not only or s in only]

    api = Api(a.base, a.user)
    try:
        info = server_info(api)
    except ApiError as e:
        log(f"서버에 닿지 못함 / server unreachable: {e}")
        return 3
    log(f"서버 / server {a.base}: features {[k for k in KNOWN_FLAGS if info['features'].get(k)]} · shell {info.get('shell')}")
    restore = None
    hub = BrowserHub(api)
    judge = Judge(api, hub, work_root / "_judge", enabled=(a.judge == "on"), log=log)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    results: list[dict] = []

    def save():
        doc = {"started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "server": info,
               "args": {k: v for k, v in vars(a).items()}, "fixture": str(fixture), "results": results,
               "judge_calls": judge.calls}
        (out / "result.json").write_text(json.dumps(scrub(doc), ensure_ascii=False, indent=1), encoding="utf-8")

    try:
        if any(sc.kind in ("local", "agent") for sc in selected):
            restore = ensure_allowed(api, info, work_root, isolate=not a.no_isolate)
            if restore is not None:
                log(f"허용 폴더를 실행 동안 바꿈(끝나면 되돌림) / allowed folders changed for the run (restored at the end): "
                    f"{'작업 폴더 하나 / work folder only' if not a.no_isolate else '작업 폴더 더함 / work folder added'}")
        for sc in selected:
            missing = [f for f in sc.features if not info["features"].get(f)]
            if missing and not a.force:
                log(f"{sc.id} {sc.title}: 기능 없음 / feature missing {missing}")
                for r in range(1, a.runs + 1):
                    results.append({"scenario": sc.id, "title": sc.title, "run": r, "attempt": 0, "status": "feature_missing",
                                    "reason": f"서버에 없는 기능 / missing features: {missing}", "conditions": [], "turns": []})
                save()
                continue
            for r in range(1, a.runs + 1):
                failed = []
                rec = None
                for att in range(1, a.max_attempts + 1):
                    log(f"{sc.id} {sc.title} · 실행 {r}/{a.runs} · 시도 {att}")
                    rec = run_once(sc, r, att, a, api, hub, judge, fixture, facts, work_root, events_dir)
                    if rec["status"] != "run_failed":
                        break
                    failed.append({"attempt": att, "reason": rec["reason"]})
                    log(f"  실행 실패 / run failed: {R.clip(rec['reason'], 200)}")
                    if att < a.max_attempts:
                        time.sleep(30)
                rec["failed_attempts"] = failed[:-1] if rec["status"] == "run_failed" else failed
                results.append(rec)
                passed = sum(1 for c in rec["conditions"] if c["verdict"] == "pass")
                log(f"  → {rec['status']} · 조건 통과 {passed}/{len(rec['conditions'])}")
                save()
    finally:
        if restore is not None:
            try:
                api.put_settings({"allowed_folders": restore})
            except ApiError as e:
                log(f"허용 폴더를 되돌리지 못함 / could not restore allowed folders: {e}")
        hub.close()
        finished = time.strftime("%Y-%m-%dT%H:%M:%S")
        save()
        (out / "report.md").write_text(report(results, info, a, started, finished), encoding="utf-8")
        api.close()
    log(f"결과 / results: {out / 'result.json'} · {out / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
