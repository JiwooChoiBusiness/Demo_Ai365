"""내 보관소 '내 파일'(2026-12-01, docs/file-shell.md) — LLM 으로 만든 파일을 만든 사람의 보관소에 자동으로 모은다.

- 게시판 글 종류(리포트 · 대시보드)에 'file' 을 되살리지 않는다(2026-09-18 결정 유지). 내 보관소 화면 안의 '내 파일' 칸이 따로 읽는다.
- 저장 = 문서 생성이 끝나는 순간 실제 파일을 만들어 data/myfiles/<id>/ 에 **복사**한다 — 채팅이나 생성 기록을 지워도 남는다.
- 같은 문서를 다시 저장하면(그 장만 다시 만들기 등) 같은 항목의 버전이 오르고 파일이 바뀐다.
- 주인 = 뷰애즈 신원(acting_user_id, 빈 값 = 슈퍼) — 게시판 내 보관소와 같은 규약. 다른 사람의 항목은 보이지도 받아지지도 않는다(404).

My files in my library (2026-12-01, docs/file-shell.md): files made with the LLM gather automatically in their maker's library.
- The board post kinds (report, dashboard) do not get a 'file' kind back (the 2026-09-18 decision stands); the "My files" section
  of the library screen reads this store on its own.
- Saving = when generation finishes, the real file is built and **copied** to data/myfiles/<id>/, so it survives deleting the
  chat or the generation record.
- Saving the same document again (for example after regenerating one page) bumps that entry's version and replaces the file.
- Owner = the view-as identity (acting_user_id, '' = super), the board library's contract. Other people's entries are neither
  listed nor downloadable (404).
"""

from __future__ import annotations

import logging
import shutil
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/myfiles")

MYFILES_DIR = Path(__file__).resolve().parent.parent / "data" / "myfiles"
_LOCK = threading.Lock()


def init_myfiles() -> None:
    with db._conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS my_files(
              id TEXT PRIMARY KEY,
              owner TEXT NOT NULL,
              doc_id TEXT NOT NULL,
              chat_id TEXT NOT NULL DEFAULT '',
              filename TEXT NOT NULL,
              format TEXT NOT NULL,
              size INTEGER NOT NULL DEFAULT 0,
              version INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              UNIQUE(owner, doc_id)
            );
            CREATE INDEX IF NOT EXISTS idx_my_files_owner ON my_files(owner, updated_at);
            """
        )


def _row(r) -> dict:
    return dict(r) if r else {}


def _get(file_id: str) -> dict | None:
    with db._conn() as conn:
        r = conn.execute("SELECT * FROM my_files WHERE id=?", (file_id,)).fetchone()
    return _row(r) or None


def _path(entry: dict) -> Path:
    return MYFILES_DIR / entry["id"] / entry["filename"]


def save_doc(doc_id: str, owner: str = "", chat_id: str = "") -> dict | None:
    """문서의 실제 파일을 주인의 보관소로 복사(없으면 새 항목, 있으면 버전 +1). 실패는 None(생성 흐름을 막지 않는다)
    Copy a document's real file into its owner's library (new entry, or version + 1). Failures return None (never block generation)"""
    from app import docgen
    try:
        doc = docgen.get_doc(doc_id)
        if not doc or doc.get("status") not in ("done", "partial"):
            return None
        src = docgen.build_file(doc_id)
        owner = str(owner or "")
        now = db._now()
        with _LOCK:
            with db._conn() as conn:
                cur = conn.execute("SELECT * FROM my_files WHERE owner=? AND doc_id=?", (owner, doc_id)).fetchone()
                entry = _row(cur) if cur else {"id": "mf_" + uuid.uuid4().hex[:12], "version": 0, "created_at": now}
            dest_dir = MYFILES_DIR / entry["id"]
            dest_dir.mkdir(parents=True, exist_ok=True)
            # 이름이 바뀌었을 수 있다 — 옛 파일을 지우고 새로 복사 / the name may have changed: clear the old copy first
            for old in dest_dir.iterdir():
                if old.is_file():
                    old.unlink()
            dest = dest_dir / doc["filename"]
            shutil.copyfile(src, dest)
            size = dest.stat().st_size
            with db._conn() as conn:
                if cur:
                    conn.execute("UPDATE my_files SET filename=?, format=?, size=?, version=version+1, updated_at=?, chat_id=? WHERE id=?",
                                 (doc["filename"], doc["format"], size, now, chat_id or entry.get("chat_id") or doc.get("chat_id", ""), entry["id"]))
                else:
                    conn.execute("INSERT INTO my_files(id, owner, doc_id, chat_id, filename, format, size, version, created_at, updated_at)"
                                 " VALUES(?,?,?,?,?,?,?,?,?,?)",
                                 (entry["id"], owner, doc_id, chat_id or doc.get("chat_id", ""), doc["filename"], doc["format"], size, 1, now, now))
        return _get(entry["id"])
    except Exception:  # noqa: BLE001 — 보관소 저장 실패는 기록만 / a library-save failure is only logged
        logger.exception("내 파일 저장 실패: %s", doc_id)
        return None


def refresh_doc(doc_id: str) -> int:
    """그 문서를 담은 모든 보관소 항목을 새 파일로(그 장만 다시 만들기 뒤) → 갱신한 항목 수
    Refresh every library entry holding the document (after a page was regenerated) → number of entries updated"""
    with db._conn() as conn:
        rows = conn.execute("SELECT owner, chat_id FROM my_files WHERE doc_id=?", (doc_id,)).fetchall()
    n = 0
    for r in rows:
        if save_doc(doc_id, r["owner"], r["chat_id"]):
            n += 1
    return n


def list_files(owner: str = "", q: str = "") -> list[dict]:
    sql = "SELECT * FROM my_files WHERE owner=?"
    args: list = [str(owner or "")]
    if q:
        sql += " AND filename LIKE ? ESCAPE '\\'"
        args.append("%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    sql += " ORDER BY updated_at DESC, id DESC LIMIT 500"
    with db._conn() as conn:
        rows = [_row(r) for r in conn.execute(sql, args).fetchall()]
        chats = {r["id"] for r in conn.execute("SELECT id FROM chats").fetchall()} if rows else set()
    for r in rows:
        r["chat_exists"] = bool(r.get("chat_id")) and r["chat_id"] in chats
    return rows


def delete_file(file_id: str, owner: str = "") -> bool:
    e = _get(file_id)
    if not e or e["owner"] != str(owner or ""):
        return False
    with db._conn() as conn:
        conn.execute("DELETE FROM my_files WHERE id=?", (file_id,))
    shutil.rmtree(MYFILES_DIR / file_id, ignore_errors=True)
    return True


def _mine(file_id: str, owner: str) -> dict:
    e = _get(file_id) if file_id.startswith("mf_") else None
    if not e or e["owner"] != str(owner or ""):
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다")
    return e


@router.get("")
def api_list(acting_user_id: str = "", q: str = Query("", max_length=80)) -> dict:
    return {"files": list_files(acting_user_id, q.strip())}


@router.get("/{file_id}/file")
def api_file(file_id: str, acting_user_id: str = "") -> FileResponse:
    e = _mine(file_id, acting_user_id)
    p = _path(e)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="보관된 파일이 없습니다")
    from app import docgen
    return FileResponse(p, media_type=docgen.MIME.get(e["format"], "application/octet-stream"), filename=e["filename"])


@router.delete("/{file_id}")
def api_delete(file_id: str, acting_user_id: str = "") -> dict:
    _mine(file_id, acting_user_id)
    delete_file(file_id, acting_user_id)
    return {"ok": True}
