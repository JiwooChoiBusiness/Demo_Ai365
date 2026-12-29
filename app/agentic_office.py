"""Temporary Office preview for Agentic view_file. No writes to the selected folder."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import zipfile

from app import agentic_docs as docs, agentic_exec as ex

EXTENSIONS = ("docx", "pptx", "xlsx")


def executable():
    # Only machine installations. Do not search the session folder or a user-supplied PATH.
    candidates = [Path("/usr/bin/libreoffice"), Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")]
    if os.name == "nt":
        candidates = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LibreOffice/program/soffice.exe"]
    return next((p for p in candidates if p.is_absolute() and p.is_file()), None)


def _check_package(data, ext):
    if ext not in EXTENSIONS or len(data) > docs.DOC_MAX_BYTES:
        raise ex.ExecError("지원하지 않는 Office 형식이나 크기입니다.")
    with docs._zip_open(data, "Office 문서") as z:
        if len(z.namelist()) != len(set(z.namelist())) or "[Content_Types].xml" not in z.namelist():
            raise ex.ExecError("Office 문서 구조를 확인할 수 없습니다.")
        for item in z.infolist():
            key = item.filename.lower()
            if (item.flag_bits & 1 or key.startswith(("/", "\\")) or ".." in key.split("/") or
                    any(part in key for part in ("vba", "activex", "embeddings/", "externallinks/", "connections.xml",
                                                 "querytables/", "customui/", "macrosheets/", "oleobject"))):
                raise ex.ExecError("매크로나 외부 연결 등이 있는 문서는 미리 보지 않습니다.")
            if key.endswith(".rels"):
                for link in docs._xml(z, item.filename):
                    url = str(link.get("Target") or "")
                    if (str(link.get("TargetMode") or "").lower() == "external" or ":" in url
                            or url.startswith(("//", "\\"))):
                        raise ex.ExecError("외부 참조가 있는 문서는 미리 보지 않습니다.")
            if key.endswith(".xml"):
                if item.file_size > docs.XML_PART_MAX:
                    raise ex.ExecError("문서 구성 요소가 너무 큽니다.")
                raw = z.read(item).lower().replace(b"\0", b"")
                if any(s in raw for s in (b"macroenabled", b"<!doctype", b"<!entity", b"ddeauto", b"webservice(",
                                          b"file://", b"includetext ", b"includepicture ", b"dde(")):
                    raise ex.ExecError("외부 데이터나 실행 요소가 있는 문서는 미리 보지 않습니다.")


def preview(data: bytes, ext: str) -> bytes:
    binary = executable()
    if not binary:
        raise ex.ExecError("LibreOffice가 없어 시각 검수는 미확인입니다. read_file로 내용만 점검하세요.")
    try:
        _check_package(data, ext)
        with tempfile.TemporaryDirectory(prefix="ai365-preview-") as temp:
            root = Path(temp).resolve()
            src = root / ("input." + ext)
            src.write_bytes(data)
            profile = root / "profile"
            (profile / "user").mkdir(parents=True)
            (profile / "user/registrymodifications.xcu").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
                '<item oor:path="/org.openoffice.Office.Common/Security/Scripting">'
                '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>',
                encoding="utf-8")
            env = ex._child_env()
            env.update(HOME=temp, TMPDIR=temp, TMP=temp, TEMP=temp)
            args = [str(binary), "-env:UserInstallation=" + profile.as_uri(), "--headless", "--norestore",
                    "--nodefault", "--nofirststartwizard", "--convert-to", "pdf", "--outdir", temp, str(src)]
            code, _, _, timeout = ex.run_contained(args, timeout=35, cwd=temp, env=env, mem_mb=1024)
            pdf = root / "input.pdf"
            if timeout or code or not pdf.is_file() or pdf.stat().st_size > docs.DOC_MAX_BYTES:
                raise ex.ExecError("Office 렌더링 실패 또는 시간·크기 초과로 시각 검수를 마치지 못했습니다.")
            return pdf.read_bytes()
    except (OSError, ValueError, zipfile.BadZipFile, docs.DocError) as e:
        raise ex.ExecError("Office 미리보기를 만들 수 없습니다. 원본은 변경하지 않았습니다.") from e
