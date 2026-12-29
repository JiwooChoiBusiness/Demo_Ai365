"""Agentic execution facts. Transport success and business completion are independent."""
from __future__ import annotations

import hashlib
import json
import os
import re

WRITES = {"write_file", "edit_file", "save_pdf"}
READS = {"read_file", "view_file", "mcp_tool", "fetch_page", "web_search", "grep", "glob", "list_dir"}
TEST_CMD = re.compile(r"\b(?:pytest|unittest|vitest|jest|go test|cargo test|dotnet test|npm (?:run )?test|mvn test)\b", re.I)


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf8", "replace")).hexdigest()


def action_key(args: dict) -> str:
    raw = args.get("inputs_json")
    try:
        inputs = json.loads(raw.strip() or "{}") if isinstance(raw, str) else ({} if raw is None else raw)
    except (ValueError, RecursionError):
        return ""
    if not isinstance(inputs, dict):
        return ""
    return digest([str(args.get("connector_id") or "").strip(), inputs])


def target(name, args, folder=""):
    from app.agentic_tools import save_pdf_target
    p = save_pdf_target(args) if name == "save_pdf" else str(args.get("path") or "")
    if not p:
        return ""
    if not folder:
        # Browser file handles can be case-sensitive even on a Windows-hosted server.
        import posixpath
        return posixpath.normpath(p.replace("\\", "/"))
    return os.path.normcase(os.path.normpath(os.path.join(folder, p)))


def result_status(row, extra):
    if row["refused"]:
        return "blocked"
    if extra.get("action"):
        return extra["action"]
    if not row["ok"] or not row["executed"] or extra.get("rejected"):
        return "failed"
    if extra.get("pending"):
        return "pending"
    name = row["name"]
    if name == "agent_test":
        from app.agentic_test_grade import passed
        tests = extra.get("tests") or []
        if any(t.get("failed") for t in tests):
            return "failed"
        return "verified" if tests and all(passed(t) for t in tests) else "unknown"
    if name in ("bash", "task_output"):
        job = extra.get("job_status")
        if job == "running":
            return "pending"
        if job in ("stopped", "error"):
            return "failed"
        if extra.get("exit_code") is None:
            return "unknown"
        if extra["exit_code"] != 0:
            return "failed"
        if extra.get("truncated"):
            return "partial"
        return "verified"
    if name in WRITES:
        if not row["written"] or not (extra.get("written") or {}).get("bytes"):
            return "empty"
        return "written"
    if name == "task":
        return "partial" if extra.get("unresolved") else "reported"
    if row["empty"] or extra.get("empty"):
        return "empty"
    if extra.get("more") or extra.get("truncated") or (extra.get("doc") or {}).get("next"):
        return "partial"
    return "observed"


def observe(row: dict, detail: str, extra: dict, folder: str) -> dict:
    """No tool body, command, absolute path or raw arguments in the persisted observation."""
    name, a = row["name"], row["args"]
    path = target(name, a, folder) if name in WRITES | {"read_file", "view_file"} else ""
    status = result_status(row, extra)
    doc = extra.get("doc") or {}
    viewed = extra.get("viewed") or {}
    pdf = extra.get("pdf") or {}
    fields = {
        "id": row["call_id"], "tool": name, "status": status,
        "key": digest([name, a]), "result": digest([detail, status, doc.get("shown"), viewed.get("pages")]),
        "path": digest(path) if path else "", "file": os.path.basename(path)[:180],
        "job": str(extra.get("task_id") or a.get("task_id") or "")[:80],
        "action": bool(extra.get("action")), "test": bool(name == "agent_test" or (
            name == "bash" and TEST_CMD.search(str(a.get("command") or "")))),
        "subset": bool(name == "agent_test" and a.get("name")),
        "lines": extra.get("lines"), "units": doc.get("units") or pdf.get("pages"),
        "shown": (doc.get("shown") or viewed.get("pages") or [])[:200],
        "warning": bool(pdf.get("warnings")), "cut": bool(extra.get("truncated")),
        "integrity": extra.get("integrity"), "next": str(doc.get("next") or "")[:120],
        "deferred": bool(extra.get("deferred")), "fresh": bool(extra.get("fresh")),
        "delivery": extra.get("delivery"),
        "connector": digest(str(a.get("connector_id") or "")) if name == "mcp_tool" else "",
        "scope": digest(str(a.get("command") or "").strip()) if name == "bash" else "",
        "test_cases": {digest(t["name"]): (not t.get("failed") and not t.get("unknown") and bool(t.get("passed")))
                       for t in extra.get("tests", []) if t.get("name")},
        "missing": status == "failed" and bool(re.search(r"존재하지|찾을 수 없|없는 파일|no such file|not found", detail, re.I)),
    }
    return {k: v for k, v in fields.items() if v}


def delivery_type(connector_id):
    """Only a delivery tool can satisfy a send request. An ERP mutation is separate work."""
    from app import agentic_mcp
    meta = agentic_mcp.get(connector_id) or {}
    name = " ".join(str(meta.get(k) or "") for k in ("name", "tool", "server_name"))
    name = name.strip() or str(connector_id)
    if not re.search(r"발송|전송|보내|send|publish|post[_ .-]?(?:message|chat)", name, re.I):
        return ""
    if re.search(r"teams|팀즈", name, re.I):
        return "teams"
    if re.search(r"mail|메일|outlook|아웃룩", name, re.I):
        return "mail"
    return "send"


def action_result(ok, extra, detail):
    """An unacknowledged write is never safe to replay automatically."""
    if extra.get("refused"):
        return "blocked"
    if extra.get("rejected"):
        return "failed"
    if (not ok or extra.get("pending") or extra.get("empty") or not detail.strip() or detail.strip() == "(결과 없음)"
            or re.search(r"실패|시간 초과|거절|미확인|미발송|미전송|하지 않|처리 중|대기 중|not (?:sent|delivered|completed)"
                         r"|timeout|failed|pending|rejected|queued|accepted|draft|초안", detail, re.I)):
        return "unknown"
    if extra.get("confirmed") or re.search(r"^(?:성공|(?:메일\s*)?(?:발송|전송|처리)\s*(?:성공|완료|했|되었)|보냈"
                                            r"|(?:message |mail |email )?(?:sent|delivered|succeeded|completed)\b)",
                                            detail.strip(), re.I):
        return "acknowledged"
    return "unknown"
