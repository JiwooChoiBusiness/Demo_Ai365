"""예시 에이전트(2026-12-27, docs/agent-deploy.md '예시 에이전트'): 서버가 켜질 때 AI Agent 에 기본 예시 여섯 개를 넣는다.

- 소스: app/agent_samples/<slug>/manifest.json + files/…(.ai365/agent.md 지시문과 참고 자료). 쓰는 사람이 [폴더 열기]로 골라 써 볼 예시
  폴더는 example_folders/(글 파일만).
- seed(): 설정 AGENT_SAMPLES(기본 켬, 환경 변수 0 이면 끔). 예시마다 한 번만: 넣은 slug 를 agentic_settings 의 agent_samples_seeded 에
  적고, 그 표식만 보고 판단한다(사용자가 지운 예시는 다음 기동 때 되살아나지 않는다; 사용자가 만든 에이전트가 이미 있어도 예시는 넣는다).
  만든 사람 = 슈퍼(''), status published, 1판, note '기본 예시'. manifest 는 엄격 정규화를 통과해야 한다.
- ERP 예시의 연결 도구: 켜진 MCP 도구 커넥터 중 도구 이름이 erp_sales_summary · erp_inventory 이고 조회형(read)인 것을 한 서버에서 찾는다
  (관리 센터에서 등록한 '데모 MCP 서버(ERP · EMS)' = 앱 안의 /mock/mcp). 없으면 그 예시는 넣지 않고 표식도 남기지 않아 다음 기동 때 다시
  본다. 실행형 도구(주문 승인 등)는 넣지 않는다.
- 실패해도 서버 기동을 막지 않는다(로그 한 줄). app/main.py 의 기동 경로에서만 부른다(테스트 DB 마다 예시가 생기지 않게).
"""
# Sample agents (2026-12-27, docs/agent-deploy.md 'Sample agents'): six built-in examples go into AI Agent at boot.
# - Sources: app/agent_samples/<slug>/manifest.json plus files/… (the .ai365/agent.md instructions and references). Example
#   folders users can open to try them live in example_folders/ (text files only).
# - seed(): the AGENT_SAMPLES setting (on by default; the env value 0 turns it off). Once per sample: seeded slugs go into the
#   agentic_settings key agent_samples_seeded and only that mark decides (a sample the user deleted never comes back; samples are
#   added even when the user already made agents). Owner = super (''), published, version 1, note '기본 예시'; manifests pass
#   strict normalization.
# - The ERP sample's connectors: enabled read-kind MCP tool connectors named erp_sales_summary and erp_inventory, from one server
#   (the 'demo MCP server (ERP and EMS)' registered in the Admin Center, i.e. the in-app /mock/mcp). Without them that sample is
#   skipped and not marked, so the next boot looks again. Action tools (order approval and the like) are never added.
# - Failures never block startup (one log line). Called only from app/main.py's boot path (so test DBs never get samples).

from __future__ import annotations

import json
import logging
from pathlib import Path

from app import db
from app import settings as app_settings

logger = logging.getLogger("ai365.agents")

SAMPLES_DIR = Path(__file__).resolve().parent
EXAMPLE_FOLDERS = SAMPLES_DIR / "example_folders"
# 화면의 표 순서(카드는 최근 것부터 보이므로 넣을 때는 거꾸로) / the table order (cards show newest first, so seeding goes in reverse)
SLUGS = ("meeting_minutes", "doc_review", "erp_sales_briefing", "market_research", "weekly_report", "polish_translate")
MARK_KEY = "agent_samples_seeded"
NOTE = "기본 예시"
OWNER = ""


class SampleSkipped(Exception):
    """지금은 넣을 수 없는 예시(다음 기동 때 다시 본다) / a sample that cannot go in now (retried at the next boot)"""


def enabled() -> bool:
    return bool(getattr(app_settings, "AGENT_SAMPLES", True))


def marks() -> list[str]:
    """넣은 예시의 slug 목록(agentic_settings 의 agent_samples_seeded) / the seeded slugs"""
    with db._conn() as conn:
        row = conn.execute("SELECT value FROM agentic_settings WHERE key=?", (MARK_KEY,)).fetchone()
    try:
        v = json.loads(row["value"]) if row else []
    except (TypeError, ValueError):
        v = []
    return [str(x) for x in v] if isinstance(v, list) else []


def _add_mark(slug: str) -> None:
    done = marks()
    if slug not in done:
        done.append(slug)
    with db._conn() as conn:
        conn.execute("INSERT INTO agentic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (MARK_KEY, json.dumps(done, ensure_ascii=False)))


def source(slug: str) -> tuple[dict, Path]:
    """예시 하나의 (manifest 원본, files 폴더) / one sample's raw manifest and its files folder"""
    base = SAMPLES_DIR / slug
    raw = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"manifest.json 이 객체가 아닙니다: {slug}")
    return raw, base / "files"


def find_connectors(tool_names: list[str]) -> list[str] | None:
    """켜진 MCP 도구 커넥터 중 도구 이름이 tool_names 이고 모두 조회형인 것을 한 서버에서 찾는다(관리 센터 순서로 첫 서버) → 그 순서의 id,
    없으면 None / find enabled read-kind MCP tool connectors with these tool names on one server (the first in Admin Center order)"""
    from app import connectors   # 지연 임포트 / lazy import
    by_server: dict[str, dict[str, str]] = {}
    order: list[str] = []
    for c in connectors.list_connectors():
        if c.get("source") != "mcp" or not c.get("enabled") or c.get("kind") != "read":
            continue
        m = (c.get("api") or {}).get("mcp") or {}
        sid, tool = str(m.get("server_id") or ""), str(m.get("tool") or "")
        if not sid or tool not in tool_names:
            continue
        if sid not in by_server:
            by_server[sid] = {}
            order.append(sid)
        by_server[sid].setdefault(tool, c["id"])
    for sid in order:
        tools = by_server[sid]
        if all(t in tools for t in tool_names):
            return [tools[t] for t in tool_names]
    return None


def manifest_of(slug: str) -> tuple[dict, Path]:
    """엄격 정규화를 거친 manifest 와 files 폴더(ERP 는 연결 도구를 채운다). 지금 넣을 수 없으면 SampleSkipped
    The strictly normalized manifest and the files folder (the ERP sample gets its connectors); SampleSkipped when not possible now"""
    from app import agents_store   # 지연 임포트 / lazy import
    raw, files = source(slug)
    tool_names = raw.pop("connector_tools", None)
    if tool_names:
        ids = find_connectors([str(t) for t in tool_names])
        if not ids:
            raise SampleSkipped(f"연결 도구가 없습니다: {', '.join(map(str, tool_names))}")
        raw.setdefault("tools", {})["connectors"] = ids
    return agents_store.normalize_manifest(raw, OWNER, strict=True), files


def seed_one(slug: str) -> dict:
    """예시 하나를 넣는다 → 에이전트. 판을 쓰다 실패하면 만든 행을 되돌리고 예외를 올린다 / seed one sample → the agent"""
    from app import agents_store   # 지연 임포트 / lazy import
    manifest, files = manifest_of(slug)
    ag = agents_store.create_agent(OWNER, manifest["name"], manifest["description"])
    try:
        agents_store.write_version_from(ag["id"], 1, files, manifest, NOTE)
        return agents_store.update_agent(ag["id"], status="published", current_version=1)
    except Exception:
        agents_store.delete_agent_rows(ag["id"])
        agents_store.remove_agent_files(ag["id"])
        raise


def seed() -> list[str]:
    """서버 기동 때 예시 에이전트를 넣는다 → 이번에 넣은 slug. 표식이 있는 예시는 건너뛰고, 넣을 수 없는 예시(연결 도구 없음)는 표식 없이
    다음 기동으로 미룬다. 어떤 실패도 올리지 않는다 / seed the sample agents at boot → the slugs added now; never raises"""
    if not enabled():
        return []
    added: list[str] = []
    try:
        done = set(marks())
    except Exception:  # noqa: BLE001 (표가 없거나 DB 오류: 다음 기동 때 / no table or a DB error: next boot)
        logger.warning("예시 에이전트 표식을 읽지 못함", exc_info=True)
        return []
    for slug in reversed(SLUGS):
        if slug in done:
            continue
        try:
            seed_one(slug)
            _add_mark(slug)
            added.append(slug)
        except SampleSkipped as e:
            logger.info("예시 에이전트 %s 를 이번에는 넣지 않음: %s", slug, e)
        except Exception:  # noqa: BLE001 (기동을 막지 않는다 / never blocks startup)
            logger.warning("예시 에이전트 %s 를 넣지 못함", slug, exc_info=True)
    if added:
        logger.info("예시 에이전트를 넣음: %s", ", ".join(added))
    return added
