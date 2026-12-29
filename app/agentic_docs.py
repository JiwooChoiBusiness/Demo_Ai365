"""Agentic 문서 처리(2026-12-27, 6차 B · L · N): 문서 글 뽑기 · 쪽 그림 · 그림 줄이기 · HTML/마크다운 → PDF.

- 글 뽑기(read_document · extract_text): .pdf(PyMuPDF, 쪽 범위) · .docx(본문 XML 을 순서대로: 문단 · 표(칸 = 탭) · 머리글 · 바닥글 · 각주) ·
  .xlsx/.xlsm(openpyxl, 저장된 계산 값, 시트마다 [시트: 이름], 숨긴 시트 표시) · .pptx(python-pptx, 슬라이드마다 머리 · 표 · 메모).
  결과 첫 줄은 고지(무엇이 빠졌는지와 '5쪽 중 1~5쪽' 같은 범위), 글자 상한을 넘으면 다음에 읽을 범위(pages="6-10" 또는 offset=N)를 준다.
  암호 · 깨진 파일 · 확장자만 문서인 파일 · 빈 파일 · 글자가 없는 문서는 이유를 담은 DocError 다.
- 그림(render_pages · load_image · thumb): PDF 쪽을 PNG 로(긴 변 1,600px · 4쪽 · 한 장 4MB 안), 그림 파일을 1,600px 안으로(깨진 파일 ·
  너무 큰 파일 · 그림 폭탄 거절), 썸네일(긴 변 320px). 모델에 싣는 일은 루프 쪽(2단계)이 한다.
- PDF 만들기(make_pdf): HTML · 마크다운 · 글 파일 → A4 PDF(PyMuPDF Story). 한글 글꼴은 TrueType 만 쓴다(저장소의 Pretendard OTF 는 CFF
  글꼴이라 MuPDF 의 HTML 배치에서 괄호 · % · - · 따옴표가 다른 글자로 그려져 쓰지 않는다, 2026-12-27 실측): AGENTIC_PDF_FONT → 맑은 고딕 →
  나눔고딕 → PyMuPDF 내장(라틴 Nimbus Sans + 한글 Droid Sans Fallback, 한글 굵게 없음). 바깥 자원(원격 그림 · 글꼴 · CSS · file:)은
  불러오지 않고 호출한 쪽이 건넨 같은 폴더의 그림 · CSS 만 넣는다. MuPDF 가 그리지 못하는 CSS(flex · grid · position · float · 그림자 ·
  배경 그림 등)는 경고로 돌려주고, var() · rgba() · hsl() · @media print · 일부만 % 너비인 표는 미리 풀어 준다. page-break-before 는
  MuPDF 가 끝없이 돌아서(실측) 뺀다.
- 격리(call_isolated · *_safe): 문서 · 그림 해석은 따로 띄운 파이썬(-I, 비밀 변수 뺀 환경, 시간 제한, Windows 는 작업 개체 메모리 상한)에서
  돌린다. 깨진 문서가 C 라이브러리를 죽이거나 오래 붙잡아도 서버는 그대로다. 순수 함수는 같은 이름으로 바로 부를 수도 있다(테스트).
- 이 모듈은 표준 라이브러리만 맨 위에서 임포트한다(자식 프로세스가 가볍게 뜨게). fitz · openpyxl · pptx · PIL 은 함수 안에서.
"""
# Agentic document handling (2026-12-27, phase 6 B, L, N): document text, page images, image shrinking, HTML/Markdown → PDF.
# - Text (read_document, extract_text): .pdf (PyMuPDF, page ranges), .docx (the body XML in order: paragraphs, tables with tab
#   separated cells, headers, footers, footnotes), .xlsx/.xlsm (openpyxl, stored calculated values, [시트: name] per sheet, hidden
#   sheets marked), .pptx (python-pptx, a header per slide, tables, notes). The first line is a notice (what is missing and a range
#   such as '5쪽 중 1~5쪽'); past the character cap the next range to read is given (pages="6-10" or offset=N). Password-protected,
#   broken, fake (extension only), empty and text-less documents raise DocError with the reason.
# - Images (render_pages, load_image, thumb): PDF pages as PNG (long side 1,600 px, 4 pages, 4 MB each), image files shrunk to
#   1,600 px (broken, oversized and decompression-bomb images refused), thumbnails (long side 320 px). Feeding them to the model is
#   the loop's job (phase 2).
# - PDF making (make_pdf): HTML, Markdown and text files → A4 PDF (PyMuPDF Story). Korean fonts are TrueType only (the repository's
#   Pretendard OTF is a CFF font and MuPDF's HTML layout draws parentheses, %, - and quotes as other glyphs, measured 2026-12-27):
#   AGENTIC_PDF_FONT → Malgun Gothic → NanumGothic → PyMuPDF built-ins (Nimbus Sans for Latin plus Droid Sans Fallback for Hangul,
#   no Hangul bold). Outside resources (remote images, fonts, CSS, file:) are never loaded; only images and CSS from the same
#   folder handed over by the caller go in. CSS MuPDF cannot draw (flex, grid, position, float, shadows, background images …)
#   comes back as warnings, and var(), rgba(), hsl(), @media print and tables with partial % widths are resolved beforehand.
#   page-break-before is removed because MuPDF loops forever on it (measured).
# - Isolation (call_isolated, *_safe): documents and images are parsed in a separate Python (-I, secrets removed, a time limit and,
#   on Windows, a job-object memory cap), so a broken document that crashes or stalls the C libraries never touches the server.
#   The pure functions can also be called directly under the same names (tests).
# - Only the standard library is imported at the top (the child starts light); fitz, openpyxl, pptx and PIL load inside functions.

from __future__ import annotations

import base64
import colorsys
import html as _html
import io
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from urllib.parse import unquote

logger = logging.getLogger("ai365.agentic")

# ── 형식 / formats ──
DOC_KINDS = {"pdf": "pdf", "docx": "docx", "xlsx": "xlsx", "xlsm": "xlsx", "pptx": "pptx"}
LEGACY_EXTS = frozenset({"doc", "xls", "ppt", "hwp", "hwpx", "odt", "ods", "odp", "pages", "numbers", "key", "docm", "pptm"})
IMAGE_MIMES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
               "bmp": "image/bmp"}
OTHER_IMAGE_EXTS = frozenset({"tif", "tiff", "ico", "heic", "heif", "avif", "psd"})
PDF_SOURCES = {"html": "html", "htm": "html", "md": "md", "markdown": "md", "txt": "txt"}
LABELS = {"pdf": "PDF", "docx": "워드 문서", "xlsx": "엑셀", "pptx": "파워포인트"}

# ── 상한 / caps ──
DOC_MAX_BYTES = 10 * 1024 * 1024        # 문서 하나(= agentic_exec.MAX_FILE_BYTES) / one document
TEXT_MAX_CHARS = 59_000                 # 기본 글자 상한(read_file 60,000자 - 고지 · 안내) / default cap, read_file's minus notices
LINE_MAX_CHARS = 2000
ZIP_MAX_TOTAL = 200 * 1024 * 1024       # 압축 문서의 풀린 크기 합 / unzipped total of an OOXML file
ZIP_MAX_ENTRIES = 20_000
XML_PART_MAX = 64 * 1024 * 1024
RENDER_SIDE = 1600
RENDER_PAGES = 4
RENDER_BYTES = 4 * 1024 * 1024
THUMB_SIDE = 320
IMAGE_MAX_BYTES = 20 * 1024 * 1024
IMAGE_MAX_PIXELS = 40_000_000           # 그림 폭탄 상한(가로 × 세로) / decompression-bomb cap (width × height)
PDF_SOURCE_MAX = 5 * 1024 * 1024        # save_pdf 의 원본 글 / the save_pdf source text
PDF_MAX_PAGES = 300
PDF_OUT_MAX = 20 * 1024 * 1024
PDF_MARGIN = 40                         # 쪽 여백(pt) / page margin in points
ASSET_MAX_FILES = 20
ASSET_MAX_BYTES = 5 * 1024 * 1024
ASSET_MAX_TOTAL = 30 * 1024 * 1024
# 격리 실행 / isolated runs
ISOLATE = True                          # 테스트 이음새: False 면 같은 프로세스에서 / test seam: False runs in-process
CHILD_TIMEOUT_SEC = 60
PDF_TIMEOUT_SEC = 90
CHILD_MEMORY_MB = 1536
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CHILD_BOOT = "import sys; sys.path.insert(0, sys.argv[1]); from app import agentic_docs; agentic_docs._child_main()"

# 글꼴 후보(TrueType 만, 굵게는 없어도 된다) / font candidates (TrueType only; bold optional)
_WINDIR = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
FONT_CANDIDATES = (
    (os.path.join(_WINDIR, "Fonts", "malgun.ttf"), os.path.join(_WINDIR, "Fonts", "malgunbd.ttf"), "맑은 고딕"),
    ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf", "나눔고딕"),
    ("/usr/share/fonts/nanum/NanumGothic.ttf", "/usr/share/fonts/nanum/NanumGothicBold.ttf", "나눔고딕"),
    ("/usr/share/fonts/truetype/NanumGothic.ttf", "/usr/share/fonts/truetype/NanumGothicBold.ttf", "나눔고딕"),
    ("/Library/Fonts/NanumGothic.ttf", "/Library/Fonts/NanumGothicBold.ttf", "나눔고딕"),
)
BUILTIN_FONT_LABEL = "내장 글꼴(한글은 굵게 표시가 되지 않습니다)"


class DocError(Exception):
    """사람이 읽는 문서 처리 실패(code: notdoc · broken · encrypted · empty · no_text · too_big · unsupported · bad_pages ·
    too_many · notimage · timeout · crashed · failed) / a human-readable document failure with a code"""

    def __init__(self, message: str, code: str = "failed"):
        super().__init__(message)
        self.code = code


# ────────────────────────────────────────────────────────
# 형식 · 범위 / formats and ranges
# ────────────────────────────────────────────────────────

def ext_of(name) -> str:
    """파일 이름의 확장자(소문자, 점 없이) / the lower-cased extension without the dot"""
    base = re.split(r"[\\/]", str(name or ""))[-1]
    return base.rsplit(".", 1)[-1].lower() if "." in base.strip(".") else ""


def kind_of(name) -> str:
    """'pdf' | 'docx' | 'xlsx' | 'pptx' | 'legacy'(옛 형식 · 한글 등 못 읽는 문서) | 'image' | ''(그 밖) / the document kind of a name"""
    ext = ext_of(name)
    if ext in DOC_KINDS:
        return DOC_KINDS[ext]
    if ext in LEGACY_EXTS:
        return "legacy"
    if ext in IMAGE_MIMES or ext in OTHER_IMAGE_EXTS:
        return "image"
    return ""


def is_document(name) -> bool:
    return kind_of(name) in ("pdf", "docx", "xlsx", "pptx")


def write_refusal(name) -> str | None:
    """write_file · edit_file 이 고칠 수 없는 형식이면 그 문구, 아니면 None / the refusal for formats the write tools cannot change"""
    ext = ext_of(name)
    if ext == "pdf":
        return ("이 형식(.pdf)은 write_file · edit_file 로 만들거나 고칠 수 없습니다. 글 파일(.md · .html · .txt …)로 쓴 뒤 save_pdf 로 "
                "PDF 를 만드세요")
    if ext in DOC_KINDS or ext in LEGACY_EXTS:
        return f"이 형식(.{ext})은 고칠 수 없습니다. 글 파일(.md · .html · .txt …)로 만드세요"
    return None


def parse_pages(spec, total: int, word: str = "쪽") -> list[int]:
    """'1-3' · '2' · '1,3,5-7' · 3 → 1부터의 쪽 번호(정렬 · 중복 없음). 형식이 틀리거나 범위를 벗어나면 DocError(bad_pages)
    '1-3', '2', '1,3,5-7' or 3 → sorted unique 1-based numbers; DocError(bad_pages) on a bad form or out of range"""
    if spec is None or (isinstance(spec, str) and not spec.strip()):
        return list(range(1, total + 1))
    if isinstance(spec, bool):
        raise DocError(f"pages 가 올바르지 않습니다: {spec}", "bad_pages")
    if isinstance(spec, (int, float)):
        spec = str(int(spec))
    if isinstance(spec, (list, tuple)):
        spec = ",".join(str(x) for x in spec)
    out: set[int] = set()
    for part in str(spec).replace("~", "-").replace("–", "-").split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*(?:-\s*(\d*))?", part)
        if not m:
            raise DocError(f'pages 가 올바르지 않습니다: {spec} (예: "1-3", "2,5")', "bad_pages")
        a = int(m.group(1))
        b = a if m.group(2) is None else (int(m.group(2)) if m.group(2) else total)
        if a < 1 or b < a:
            raise DocError(f'pages 가 올바르지 않습니다: {spec} (예: "1-3", "2,5")', "bad_pages")
        if a > total:
            raise DocError(f"이 문서는 {total}{word}까지 있습니다(요청: {spec})", "bad_pages")
        out.update(range(a, min(b, total) + 1))
    if not out:
        raise DocError(f'pages 가 올바르지 않습니다: {spec} (예: "1-3", "2,5")', "bad_pages")
    return sorted(out)


def compact_ranges(nums) -> str:
    """[1, 2, 3, 5] → '1~3, 5' / runs of numbers as ranges"""
    nums = sorted(set(int(n) for n in nums))
    if not nums:
        return ""
    out, start, prev = [], nums[0], nums[0]
    for n in nums[1:] + [None]:
        if n is not None and n == prev + 1:
            prev = n
            continue
        out.append(f"{start}~{prev}" if prev > start else str(start))
        if n is not None:
            start = prev = n
    return ", ".join(out)


def _dash_ranges(nums) -> str:
    """pages 인자로 다시 쓸 꼴('6-10,12') / the form to pass back as the pages argument"""
    return compact_ranges(nums).replace("~", "-").replace(" ", "")


# ────────────────────────────────────────────────────────
# 바이트 · 압축 검사 / bytes and zip checks
# ────────────────────────────────────────────────────────

def _bytes_of(path=None, data=None, cap: int = DOC_MAX_BYTES) -> bytes:
    if data is not None:
        b = bytes(data)
    else:
        try:
            size = os.path.getsize(path)
        except OSError as e:
            raise DocError("파일을 읽지 못했습니다", "failed") from e
        if size > cap:
            raise DocError(f"파일이 너무 큽니다({cap // (1024 * 1024)}MB 초과, {size:,}바이트)", "too_big")
        with open(path, "rb") as f:
            b = f.read(cap + 1)
    if len(b) > cap:
        raise DocError(f"파일이 너무 큽니다({cap // (1024 * 1024)}MB 초과)", "too_big")
    if not b:
        raise DocError("빈 파일입니다(0바이트)", "empty")
    return b


_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"   # 옛 오피스 · 암호 걸린 OOXML 의 겉봉 / legacy Office or encrypted OOXML


def _zip_open(data: bytes, label: str) -> zipfile.ZipFile:
    if data.startswith(_OLE):
        raise DocError(f"암호가 걸린 {label}이거나 옛 형식 파일입니다. 암호를 풀거나 새 형식으로 저장한 파일을 주세요", "encrypted")
    if not data.startswith(b"PK"):
        raise DocError(f"{label} 파일이 아닙니다(확장자만 문서입니다)", "notdoc")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, ValueError, OSError, EOFError) as e:
        raise DocError(f"{label}를 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    if len(infos) > ZIP_MAX_ENTRIES or sum(i.file_size for i in infos) > ZIP_MAX_TOTAL:
        raise DocError(f"{label}의 풀린 크기가 너무 큽니다(압축 폭탄일 수 있습니다)", "too_big")
    return z


def _xml(z: zipfile.ZipFile, name: str):
    """압축 안 XML 한 부분 → lxml 요소(엔티티 · 네트워크 없음, DOCTYPE 있는 부분은 거절) / one XML part, hardened"""
    from lxml import etree
    info = z.getinfo(name)
    if info.file_size > XML_PART_MAX:
        raise DocError("문서 안의 한 부분이 너무 큽니다", "too_big")
    raw = z.read(info)
    if b"<!DOCTYPE" in raw[:4096].upper():
        raise DocError("문서 구조가 안전하지 않아 읽지 않았습니다(DOCTYPE)", "broken")
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, recover=False)
    try:
        return etree.fromstring(raw, parser=parser)
    except etree.XMLSyntaxError as e:
        raise DocError("문서를 읽을 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e


def _clean_line(s: str) -> str:
    s = str(s or "").replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n").replace("\x00", "")
    return s.rstrip()


def _squeeze(lines: list[str]) -> list[str]:
    """빈 줄이 셋 이상 이어지면 하나로, 앞뒤 빈 줄 제거 / collapse runs of blank lines and trim the ends"""
    out: list[str] = []
    blank = 0
    for ln in lines:
        if ln.strip():
            blank = 0
            out.append(ln)
        else:
            blank += 1
            if blank == 1:
                out.append("")
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


# ────────────────────────────────────────────────────────
# 형식별 단위(쪽 · 슬라이드 · 시트) / units per format (pages, slides, sheets)
# ────────────────────────────────────────────────────────

class _Doc:
    """한 문서: kind · total(단위 수) · word(단위 이름) · unit(n) → (머리 줄, 본문 줄들, 글자가 없나) · hidden(숨긴 단위 번호)
    One document: kind, total units, the unit word, unit(n) → (header, lines, text-less) and hidden unit numbers"""

    def __init__(self, kind: str, total: int, word: str, loader, headers: bool = True, hidden=(), closer=None):
        self.kind, self.total, self.word, self._load = kind, total, word, loader
        self.headers = headers
        self.hidden = set(hidden)
        self._closer = closer

    def unit(self, n: int) -> tuple[str, list[str]]:
        return self._load(n)

    def close(self) -> None:
        if self._closer:
            try:
                self._closer()
            except Exception:  # noqa: BLE001 (닫기 실패는 무시 / a failed close is ignored)
                pass


def _open_pdf(data: bytes):
    import fitz
    if b"%PDF-" not in data[:1024]:
        raise DocError("PDF 파일이 아닙니다(확장자만 .pdf 입니다)", "notdoc")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as e:  # noqa: BLE001 (MuPDF 의 여러 예외 / MuPDF raises several kinds)
        raise DocError("PDF 를 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    if doc.needs_pass and not doc.authenticate(""):
        doc.close()
        raise DocError("암호가 걸린 PDF 입니다. 암호를 푼 파일을 주세요", "encrypted")
    try:
        total = doc.page_count
    except Exception as e:  # noqa: BLE001
        raise DocError("PDF 를 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    if total <= 0:
        doc.close()
        raise DocError("쪽이 없는 PDF 입니다", "empty")
    return doc


def _pdf_doc(data: bytes) -> _Doc:
    doc = _open_pdf(data)

    def load(n: int):
        try:
            page = doc[n - 1]
            text = page.get_text("text")
        except Exception as e:  # noqa: BLE001
            raise DocError(f"PDF 의 {n}쪽을 읽지 못했습니다(손상된 쪽일 수 있습니다)", "broken") from e
        lines = [_clean_line(x) for x in str(text or "").split("\n")]
        lines = _squeeze(lines)
        if not lines:
            try:
                has_img = bool(page.get_images())
            except Exception:  # noqa: BLE001
                has_img = False
            lines = ["(이 쪽에서는 글자를 찾지 못했습니다" + (". 그림만 있습니다)" if has_img else ")")]
            return f"[{n}쪽]", lines, True
        return f"[{n}쪽]", lines, False

    return _Doc("pdf", doc.page_count, "쪽", load, closer=doc.close)


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _w_text(el) -> str:
    out = []
    for node in el.iter():
        tag = node.tag
        if tag == _W + "t":
            out.append(node.text or "")
        elif tag == _W + "tab":
            out.append("\t")
        elif tag in (_W + "br", _W + "cr"):
            out.append("\n")
        elif tag == _W + "noBreakHyphen":
            out.append("-")
    return "".join(out)


def _docx_cell(tc) -> str:
    parts = []
    for child in tc:
        if child.tag == _W + "p":
            t = _w_text(child).strip()
            if t:
                parts.append(t)
        elif child.tag == _W + "tbl":
            for tr in child.findall(_W + "tr"):
                inner = [_docx_cell(c) for c in tr.findall(_W + "tc")]
                parts.append(" | ".join(x for x in inner if x))
        elif child.tag == _W + "sdt":
            content = child.find(_W + "sdtContent")
            if content is not None:
                parts.append(_docx_cell(content))
    return " / ".join(p for p in parts if p).replace("\t", " ").replace("\n", " / ")


def _docx_table(tbl, lines: list[str]) -> int:
    rows = 0
    for tr in tbl.findall(_W + "tr"):
        cells = []
        for tc in tr.findall(_W + "tc"):
            pr = tc.find(_W + "tcPr")
            vmerge = pr.find(_W + "vMerge") if pr is not None else None
            span_el = pr.find(_W + "gridSpan") if pr is not None else None
            try:
                span = max(1, int(span_el.get(_W + "val") or 1)) if span_el is not None else 1
            except ValueError:
                span = 1
            merged_below = vmerge is not None and (vmerge.get(_W + "val") or "continue") != "restart"
            cells.append("" if merged_below else _docx_cell(tc))
            cells.extend([""] * (span - 1))
        while cells and not cells[-1]:
            cells.pop()
        if cells:
            lines.append("\t".join(cells))
            rows += 1
    lines.append("")
    return rows


def _docx_walk(container, lines: list[str], counts: dict) -> None:
    for child in container:
        tag = child.tag
        if tag == _W + "p":
            text = _clean_line(_w_text(child))
            pr = child.find(_W + "pPr")
            listed = pr is not None and pr.find(_W + "numPr") is not None
            for i, piece in enumerate(text.split("\n") if text else [""]):
                lines.append(("- " if listed and i == 0 and piece.strip() else "") + piece.rstrip())
            counts["p"] += 1
        elif tag == _W + "tbl":
            lines.append("")
            _docx_table(child, lines)
            counts["t"] += 1
        elif tag in (_W + "sdt",):
            content = child.find(_W + "sdtContent")
            if content is not None:
                _docx_walk(content, lines, counts)
        elif tag in (_W + "customXml", _W + "smartTag", _W + "ins"):
            _docx_walk(child, lines, counts)


def _docx_doc(data: bytes) -> _Doc:
    z = _zip_open(data, "워드 문서")
    names = set(z.namelist())
    if "word/document.xml" not in names:
        raise DocError("워드 문서가 아닙니다(손상된 파일일 수 있습니다)", "broken")
    root = _xml(z, "word/document.xml")
    body = root.find(_W + "body")
    lines: list[str] = []
    counts = {"p": 0, "t": 0}
    if body is not None:
        _docx_walk(body, lines, counts)
    extra: list[str] = []
    for kind, word in (("header", "머리글"), ("footer", "바닥글")):
        seen = []
        for name in sorted(n for n in names if re.fullmatch(rf"word/{kind}\d*\.xml", n)):
            try:
                part = _xml(z, name)
            except DocError:
                continue
            for p in part.iter(_W + "p"):
                t = _clean_line(_w_text(p)).strip()
                if t and t not in seen:
                    seen.append(t)
        if seen:
            extra.append(f"[{word}] " + " / ".join(seen))
    notes = []
    if "word/footnotes.xml" in names:
        try:
            part = _xml(z, "word/footnotes.xml")
            for fn in part.findall(_W + "footnote"):
                if fn.get(_W + "type") in ("separator", "continuationSeparator", "continuationNotice"):
                    continue
                t = " ".join(_clean_line(_w_text(p)).strip() for p in fn.iter(_W + "p")).strip()
                if t:
                    notes.append(t)
        except DocError:
            notes = []
    head = [x for x in extra if x.startswith("[머리글]")]
    tail = [x for x in extra if x.startswith("[바닥글]")] + ([f"[각주] {n}" for n in notes[:200]])
    all_lines = _squeeze(head + ([""] if head else []) + lines + ([""] if tail else []) + tail)
    z.close()
    meta = {"paragraphs": counts["p"], "tables": counts["t"]}

    def load(_n: int):
        return "", all_lines, not any(x.strip() for x in all_lines)

    d = _Doc("docx", 1, "", load, headers=False)
    d.meta = meta
    return d


def _cell_text(v) -> str:
    import datetime as _dt
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v:   # NaN
            return ""
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        return f"{v:.15g}"
    if isinstance(v, _dt.datetime):
        return v.date().isoformat() if (v.hour, v.minute, v.second, v.microsecond) == (0, 0, 0, 0) else v.isoformat(sep=" ")
    if isinstance(v, (_dt.date, _dt.time)):
        return v.isoformat()
    if isinstance(v, _dt.timedelta):
        return str(v)
    s = str(v).replace("\r\n", "\n").replace("\r", "\n")
    return s.replace("\t", " ").replace("\n", " / ").strip()


def _xlsx_doc(data: bytes) -> _Doc:
    z = _zip_open(data, "엑셀 파일")
    if "xl/workbook.xml" not in set(z.namelist()):
        raise DocError("엑셀 파일이 아닙니다(손상된 파일일 수 있습니다)", "broken")
    z.close()
    try:
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheets = list(wb.worksheets)
    except DocError:
        raise
    except Exception as e:  # noqa: BLE001 (openpyxl 의 여러 예외 / openpyxl raises several kinds)
        raise DocError("엑셀 파일을 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    if not sheets:
        raise DocError("시트가 없는 엑셀 파일입니다", "empty")
    hidden = [i for i, ws in enumerate(sheets, 1) if getattr(ws, "sheet_state", "visible") != "visible"]

    def load(n: int):
        ws = sheets[n - 1]
        state = getattr(ws, "sheet_state", "visible")
        head = f"[시트: {ws.title}]" + (" (숨긴 시트)" if state != "visible" else "")
        rows: list[str] = []
        try:
            for row in ws.iter_rows(values_only=True):
                vals = [_cell_text(v) for v in row]
                while vals and not vals[-1]:
                    vals.pop()
                if vals:
                    rows.append("\t".join(vals))
                if sum(len(r) for r in rows) > 4 * TEXT_MAX_CHARS:   # 다 읽어도 못 싣는다 / more than can ever be shown
                    rows.append("(행이 많아 여기서 줄였습니다)")
                    break
        except Exception as e:  # noqa: BLE001
            raise DocError(f"엑셀의 '{ws.title}' 시트를 읽지 못했습니다(손상된 파일일 수 있습니다)", "broken") from e
        if not rows:
            return head, ["(값이 있는 칸이 없습니다)"], True
        return head, rows, False

    return _Doc("xlsx", len(sheets), "번째 시트", load, hidden=hidden, closer=wb.close)


def _pptx_shapes(shapes):
    """도형을 차례로(묶음 도형은 안으로 들어간다, MSO_SHAPE_TYPE.GROUP = 6) / shapes in order, descending into groups"""
    for sh in shapes:
        try:
            group = getattr(sh, "shape_type", None) == 6
        except Exception:  # noqa: BLE001 (모양 종류를 모르는 도형 / a shape of unknown type)
            group = False
        if group:
            yield from _pptx_shapes(sh.shapes)
            continue
        yield sh


def _pptx_doc(data: bytes) -> _Doc:
    z = _zip_open(data, "파워포인트 파일")
    if "ppt/presentation.xml" not in set(z.namelist()):
        raise DocError("파워포인트 파일이 아닙니다(손상된 파일일 수 있습니다)", "broken")
    z.close()
    try:
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        slides = list(prs.slides)
    except Exception as e:  # noqa: BLE001
        raise DocError("파워포인트 파일을 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    if not slides:
        raise DocError("슬라이드가 없는 파워포인트 파일입니다", "empty")
    hidden = [i for i, s in enumerate(slides, 1) if str(s._element.get("show", "1")) in ("0", "false")]

    def load(n: int):
        slide = slides[n - 1]
        head = f"[슬라이드 {n}]" + (" (숨긴 슬라이드)" if n in hidden else "")
        lines: list[str] = []
        try:
            title = slide.shapes.title
            title_id = title.shape_id if title is not None else None
            if title is not None and title.has_text_frame and title.text_frame.text.strip():
                lines.append("제목: " + _clean_line(title.text_frame.text).replace("\n", " "))
            for sh in _pptx_shapes(slide.shapes):
                if title_id is not None and getattr(sh, "shape_id", None) == title_id:
                    continue
                if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                    for ln in _clean_line(sh.text_frame.text).split("\n"):
                        if ln.strip():
                            lines.append(ln.rstrip())
                if getattr(sh, "has_table", False) and sh.has_table:
                    for row in sh.table.rows:
                        cells = [_cell_text(c.text) for c in row.cells]
                        while cells and not cells[-1]:
                            cells.pop()
                        if cells:
                            lines.append("\t".join(cells))
            if slide.has_notes_slide:
                notes = _clean_line(slide.notes_slide.notes_text_frame.text if slide.notes_slide.notes_text_frame else "")
                if notes.strip():
                    lines.append("[메모] " + notes.replace("\n", " / "))
        except Exception as e:  # noqa: BLE001
            raise DocError(f"파워포인트의 {n}번째 슬라이드를 읽지 못했습니다", "broken") from e
        if not lines:
            return head, ["(글자가 없는 슬라이드입니다)"], True
        return head, lines, False

    return _Doc("pptx", len(slides), "번째 슬라이드", load, hidden=hidden)


def _open_doc(data: bytes, name: str) -> _Doc:
    kind = kind_of(name)
    if kind == "pdf":
        return _pdf_doc(data)
    if kind == "docx":
        return _docx_doc(data)
    if kind == "xlsx":
        return _xlsx_doc(data)
    if kind == "pptx":
        return _pptx_doc(data)
    if kind == "legacy":
        raise DocError(f"이 형식(.{ext_of(name)})은 읽을 수 없습니다. .docx · .xlsx · .pptx · .pdf 로 저장한 파일을 주세요",
                       "unsupported")
    raise DocError(f"문서 형식이 아닙니다: {name}", "unsupported")


# ────────────────────────────────────────────────────────
# 글 뽑기 / text extraction
# ────────────────────────────────────────────────────────

def _shown_text(doc: _Doc, units: list[int], partial: int | None) -> str:
    if doc.kind == "docx":
        return ""
    base = compact_ranges(units)
    if doc.kind == "pdf":
        s = f"PDF {doc.total}쪽 중 {base}쪽"
    elif doc.kind == "xlsx":
        s = f"시트 {doc.total}개 중 {base}번째"
    else:
        s = f"슬라이드 {doc.total}장 중 {base}번째"
    if partial is not None:
        s += f"({partial}{'쪽' if doc.kind == 'pdf' else '번째'}은 일부)"
    return s


def notice(doc: _Doc, units: list[int], partial: int | None = None) -> str:
    """결과 첫 줄의 고지 / the notice on the first line of a result"""
    shown = _shown_text(doc, units, partial)
    if doc.kind == "pdf":
        return f"[문서에서 글자만 뽑았습니다. 표의 칸 구분 · 그림 · 색 · 배치는 들어 있지 않습니다. {shown}]"
    if doc.kind == "docx":
        return "[워드 문서에서 글자만 뽑았습니다. 표는 칸을 탭으로 나눴고, 그림 · 색 · 글꼴 · 배치는 들어 있지 않습니다]"
    if doc.kind == "xlsx":
        hid = [n for n in units if n in doc.hidden]
        more = f" · 숨긴 시트 {len(hid)}개 포함" if hid else ""
        return (f"[엑셀에서 칸의 값만 뽑았습니다(칸은 탭, 수식은 저장된 계산 값). 서식 · 색 · 그림 · 차트는 들어 있지 않습니다. "
                f"{shown}{more}]")
    return f"[파워포인트에서 글자만 뽑았습니다. 그림 · 색 · 배치는 들어 있지 않습니다. {shown}]"


def _cut_line(s: str) -> str:
    return s if len(s) <= LINE_MAX_CHARS else s[:LINE_MAX_CHARS] + " …(줄이 길어 잘림)"


def _int_or(v, default):
    if v is None or isinstance(v, bool) or (isinstance(v, str) and not v.strip()):
        return default
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def read_document(path: str | None = None, data: bytes | None = None, name: str = "", pages=None, offset=None, limit=None,
                  max_chars: int = TEXT_MAX_CHARS) -> dict:
    """문서 → read_file 결과 dict(세 경로가 같은 모양):
    {"kind", "label", "units", "word", "shown": [단위 번호…], "notice", "text", "truncated", "next"('' | 'pages="6-10"' |
     'offset=1201' | 'pages="3" offset=57'), "chars", "hidden": [숨긴 단위 번호], "empty": False}.
    pages = 단위(PDF 쪽 · 슬라이드 · 시트) 범위, offset · limit = 고른 범위 안의 줄(1부터). 워드는 단위가 하나라 pages 를 쓰지 않는다.
    고른 범위에 글자가 하나도 없으면 DocError(no_text). 실패는 모두 DocError.
    A document → the read_file result dict (the same shape on all three paths). pages picks units (PDF pages, slides, sheets),
    offset and limit pick lines inside that selection (from 1). Word files have one unit, so pages does not apply. No text in the
    selection raises DocError(no_text); every failure is a DocError."""
    if not name:
        name = os.path.basename(path or "")
    raw = _bytes_of(path, data)
    doc = _open_doc(raw, name)
    try:
        return _read_units(doc, pages, offset, limit, max_chars)
    finally:
        doc.close()


def _read_units(doc: _Doc, pages, offset, limit, max_chars: int) -> dict:
    note_pages = ""
    if doc.kind == "docx":
        if pages not in (None, "") and not (isinstance(pages, str) and not pages.strip()):
            note_pages = "(워드 문서는 쪽 구분이 없어 pages 를 쓰지 않았습니다. 긴 문서는 offset 으로 나눠 읽으세요)"
        chosen = [1]
    else:
        chosen = parse_pages(pages, doc.total, "쪽" if doc.kind == "pdf" else doc.word)
    start = max(1, _int_or(offset, 1))
    lim = _int_or(limit, 0)
    lim = lim if lim > 0 else None
    cap = max(20, int(max_chars))
    out: list[str] = []
    used = 0
    line_no = 0               # 고른 범위 안 줄 번호 / line number inside the selection
    shown: list[int] = []
    partial = None
    next_hint = ""
    any_text = False
    done = False
    for idx, n in enumerate(chosen):
        head, lines, empty = doc.unit(n)
        any_text = any_text or not empty
        block = ([head] if (doc.headers and head) else []) + [_cut_line(x) for x in lines]
        unit_start_line = line_no + 1
        unit_lines_out = 0
        for ln in block:
            line_no += 1
            if line_no < start:
                continue
            if (lim is not None and len(out) >= lim) or used + len(ln) + 1 > cap:
                if out or (lim is not None and len(out) >= lim):
                    done = True
                    break
                ln = ln[:max(1, cap - 1)]   # 한 줄도 못 실으면 잘라서라도 싣는다(같은 자리를 되풀이하지 않게) / never an empty page
            out.append(ln)
            used += len(ln) + 1
            unit_lines_out += 1
        if done and unit_lines_out and shown and doc.kind != "docx" and start <= unit_start_line:
            # 앞 단위가 이미 실렸으면 이 단위의 일부는 되돌려 쪽 경계에서 끊는다(다음은 pages 로 깔끔하게)
            # with earlier units shown, roll this unit back so the cut sits on a unit boundary (the next read uses pages)
            for ln in out[-unit_lines_out:]:
                used -= len(ln) + 1
            del out[-unit_lines_out:]
            unit_lines_out = 0
            line_no = unit_start_line
        if unit_lines_out:
            shown.append(n)
        if done:
            # 다음 범위: 단위 경계에서 끊겼고 처음부터 읽은 경우는 pages, 아니면 offset / pages at a unit boundary, else offset
            cut_at_boundary = unit_lines_out == 0 and line_no == unit_start_line
            rest = chosen[idx:]
            if doc.kind != "docx" and cut_at_boundary and start <= unit_start_line and shown:
                next_hint = f'pages="{_dash_ranges(rest)}"'
            else:
                if unit_lines_out:
                    partial = n
                given = (f'pages="{_dash_ranges(chosen)}" ' if (doc.kind != "docx" and pages not in (None, "")) else "")
                next_hint = f"{given}offset={line_no}"
            break
    if not any_text:
        where = ""
        if doc.kind == "pdf":
            where = "" if len(chosen) == doc.total else f"이 범위({compact_ranges(chosen)}쪽)에서 "
            raise DocError(f"{where}글자를 찾지 못했습니다(스캔한 문서일 수 있습니다)", "no_text")
        raise DocError("빈 문서입니다(글자가 없습니다)" if doc.kind != "xlsx" else "빈 문서입니다(값이 있는 칸이 없습니다)",
                       "no_text")
    if not out and start > 1:
        out = [f"(offset {start} 은 끝을 넘었습니다. 고른 범위는 {line_no}줄입니다)"]
    text = "\n".join(out)
    nt = notice(doc, shown or chosen[:1], partial)
    if note_pages:
        nt = nt + " " + note_pages
    return {"kind": doc.kind, "label": LABELS[doc.kind], "units": doc.total, "word": doc.word, "shown": shown,
            "notice": nt, "text": text, "truncated": bool(next_hint), "next": next_hint, "chars": len(text),
            "hidden": sorted(doc.hidden), "empty": False, "lines": line_no, **({"meta": doc.meta} if hasattr(doc, "meta") else {})}


def extract_text(path: str | None = None, data: bytes | None = None, name: str = "",
                 max_chars: int = TEXT_MAX_CHARS * 4) -> tuple[str, bool]:
    """문서 전체 글(단위 머리 포함, 워드는 본문 그대로) → (글, 잘렸나). /extract(내 컴퓨터 폴더의 옛 경로)가 쓴다. 실패 = DocError
    The whole text (unit headers included, Word body as is) → (text, truncated); used by /extract (the browser's older path)"""
    if not name:
        name = os.path.basename(path or "")
    raw = _bytes_of(path, data)
    doc = _open_doc(raw, name)
    try:
        parts: list[str] = []
        used = 0
        cap = max(1, int(max_chars))
        any_text = False
        for n in range(1, doc.total + 1):
            head, lines, empty = doc.unit(n)
            any_text = any_text or not empty
            block = "\n".join(([head] if (doc.headers and head) else []) + lines)
            parts.append(block)
            used += len(block) + 1
            if used > cap:
                break
        text = "\n".join(parts)
        if not any_text:
            raise DocError("글자를 찾지 못했습니다(스캔한 문서일 수 있습니다)", "no_text")
        return text[:cap], len(text) > cap
    finally:
        doc.close()


def from_plain_text(text: str, name: str, pages=None, offset=None, limit=None, max_chars: int = TEXT_MAX_CHARS,
                    reason: str = "") -> dict:
    """미리 뽑아 둔 글(브라우저의 /extract) → read_document 와 같은 모양(쪽 나누기 없이 줄로). reason = 고지에 덧붙일 사정
    Text extracted elsewhere (the browser's /extract) → the read_document shape, split by lines only; reason joins the notice"""
    kind = kind_of(name)
    if kind not in LABELS:
        kind = "docx"
    lines = [_cut_line(_clean_line(x)) for x in str(text or "").split("\n")]
    if not any(x.strip() for x in lines):
        raise DocError("글자를 찾지 못했습니다(스캔한 문서이거나 암호가 걸린 문서일 수 있습니다)", "no_text")
    start = max(1, _int_or(offset, 1))
    lim = _int_or(limit, 0)
    lim = lim if lim > 0 else None
    cap = max(20, int(max_chars))
    out, used, next_hint = [], 0, ""
    for i, ln in enumerate(lines, 1):
        if i < start:
            continue
        if (lim is not None and len(out) >= lim) or used + len(ln) + 1 > cap:
            next_hint = f"offset={i}"
            break
        out.append(ln)
        used += len(ln) + 1
    note = f"[{LABELS[kind]}에서 글자만 뽑았습니다. 표의 칸 구분 · 그림 · 색 · 배치는 들어 있지 않습니다. 쪽 나누기 없이 앞에서부터 읽었습니다"
    if pages not in (None, "") and not (isinstance(pages, str) and not pages.strip()):
        note += ". pages 는 쓰지 못했습니다"
    note += (f". {reason}" if reason else "") + "]"
    return {"kind": kind, "label": LABELS[kind], "units": 0, "word": "", "shown": [], "notice": note,
            "text": "\n".join(out) or f"(offset {start} 은 끝을 넘었습니다)", "truncated": bool(next_hint), "next": next_hint,
            "chars": used, "hidden": [], "empty": False, "lines": len(lines)}


def format_result(r: dict) -> str:
    """read_document 결과 → 모델에 줄 글(고지 + 본문 + 다음 범위 안내) / the result as the text fed to the model"""
    body = f"{r['notice']}\n{r['text']}"
    if r.get("next"):
        body += f"\n(문서가 길어 여기까지 보여 줍니다. 다음 부분은 {r['next']} 로 읽으세요)"
    return body


# ────────────────────────────────────────────────────────
# 그림 / images
# ────────────────────────────────────────────────────────

def _sniff_image(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:2] == b"BM":
        return "bmp"
    return ""


def _open_image(data: bytes):
    from PIL import Image
    fmt = _sniff_image(data)
    if not fmt:
        raise DocError("그림 파일이 아니거나 지원하지 않는 형식입니다(png · jpg · gif · webp · bmp)", "notimage")
    # 크기는 아래에서 직접 본다(분명한 거절). PIL 전역 MAX_IMAGE_PIXELS 는 바꾸지 않는다(2A 수정: 여러 스레드가 바꿨다 되돌리면 None 으로 굳어
    # 다른 PIL 사용처의 그림 폭탄 방어가 꺼졌다). PIL 이 먼저 그림 폭탄으로 거절하면 같은 too_big 으로
    # The size is checked below (a clear refusal). PIL's global MAX_IMAGE_PIXELS is left alone (stage-2A fix: threads swapping and
    # restoring it left it stuck at None, turning off the bomb guard of other PIL users); PIL's own bomb refusal maps to too_big
    try:
        im = Image.open(io.BytesIO(data))
        w, h = im.size
        if w <= 0 or h <= 0:
            raise DocError("그림 크기를 알 수 없습니다(손상된 파일일 수 있습니다)", "broken")
        if w * h > IMAGE_MAX_PIXELS:
            raise DocError(f"그림이 너무 큽니다({w:,}×{h:,}픽셀, {IMAGE_MAX_PIXELS // 10_000:,}만 픽셀까지)", "too_big")
        try:
            im.seek(0)
        except EOFError:
            pass
        im.load()
    except DocError:
        raise
    except Image.DecompressionBombError as e:
        raise DocError(f"그림이 너무 큽니다({IMAGE_MAX_PIXELS // 10_000:,}만 픽셀까지)", "too_big") from e
    except Exception as e:  # noqa: BLE001 (PIL 의 여러 예외 / PIL raises several kinds)
        raise DocError("그림을 열 수 없습니다(손상된 파일일 수 있습니다)", "broken") from e
    return im, fmt


def _fit(im, side: int):
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:  # noqa: BLE001 (EXIF 가 깨져도 그림은 쓴다 / a broken EXIF still keeps the image)
        pass
    if im.mode not in ("RGB", "RGBA", "L", "LA"):
        has_alpha = im.mode in ("PA", "RGBa", "La") or (im.mode == "P" and "transparency" in im.info)
        im = im.convert("RGBA" if has_alpha else "RGB")
    w, h = im.size
    if max(w, h) > side:
        im = im.copy()
        im.thumbnail((side, side), Image.LANCZOS)
    return im


def _encode(im, prefer: str, max_bytes: int) -> tuple[str, bytes]:
    from PIL import Image
    has_alpha = im.mode in ("RGBA", "LA")
    for _ in range(8):
        buf = io.BytesIO()
        if prefer == "jpeg" and not has_alpha:
            im.convert("RGB").save(buf, "JPEG", quality=88, optimize=True)
            mime = "image/jpeg"
        else:
            im.save(buf, "PNG", optimize=True)
            mime = "image/png"
        data = buf.getvalue()
        if len(data) <= max_bytes:
            return mime, data
        w, h = im.size
        im = im.resize((max(1, int(w * 0.8)), max(1, int(h * 0.8))), Image.LANCZOS)
    raise DocError("그림을 줄여도 너무 큽니다", "too_big")


def load_image(source, max_side: int = RENDER_SIDE, max_bytes: int = RENDER_BYTES) -> tuple[str, bytes]:
    """그림 파일(경로 또는 바이트; png · jpg · gif · webp · bmp) → (mime, 바이트). 긴 변 max_side 안 · max_bytes 안으로 줄이고(사진은
    JPEG, 그 밖은 PNG), 깨진 파일 · 20MB 넘는 파일 · 4천만 픽셀 넘는 그림(그림 폭탄)은 DocError. 움직이는 GIF 는 첫 장.
    An image (path or bytes; png, jpg, gif, webp, bmp) → (mime, bytes), shrunk to max_side and max_bytes (JPEG for photos, PNG
    otherwise); broken files, files over 20 MB and images over 40 megapixels (bombs) raise DocError. Animated GIFs give frame one."""
    data = _bytes_of(None if isinstance(source, (bytes, bytearray)) else source,
                     source if isinstance(source, (bytes, bytearray)) else None, cap=IMAGE_MAX_BYTES)
    im, fmt = _open_image(data)
    im = _fit(im, max_side)
    return _encode(im, "jpeg" if fmt == "jpeg" else "png", max_bytes)


def thumb(data, side: int = THUMB_SIDE) -> tuple[str, str]:
    """그림 바이트(또는 경로) → (mime, base64) 썸네일(긴 변 side, 투명하지 않으면 JPEG) / a thumbnail as (mime, base64)"""
    raw = _bytes_of(None if isinstance(data, (bytes, bytearray)) else data,
                    data if isinstance(data, (bytes, bytearray)) else None, cap=IMAGE_MAX_BYTES)
    im, _fmt = _open_image(raw)
    im = _fit(im, side)
    mime, out = _encode(im, "jpeg", 512 * 1024)
    return mime, base64.b64encode(out).decode("ascii")


def render_pages(source, pages=None, max_side: int = RENDER_SIDE, max_pages: int = RENDER_PAGES,
                 max_bytes: int = RENDER_BYTES) -> list[tuple[int, bytes]]:
    """PDF(경로 또는 바이트)의 쪽 → [(쪽 번호, PNG 바이트)]. pages 가 없으면 1쪽부터 max_pages 쪽까지. 긴 변 max_side 안, 한 장이
    max_bytes 를 넘으면 줄여 다시 그린다. max_pages 를 넘게 고르면 DocError(too_many). 암호 · 깨진 · 가짜 PDF 도 DocError.
    PDF pages (path or bytes) → [(page number, PNG bytes)]. Without pages, page 1 up to max_pages. The long side stays within
    max_side and a page over max_bytes is drawn again smaller. More than max_pages raises DocError(too_many); password-protected,
    broken and fake PDFs raise DocError too."""
    import fitz
    raw = _bytes_of(None if isinstance(source, (bytes, bytearray)) else source,
                    source if isinstance(source, (bytes, bytearray)) else None)
    doc = _open_pdf(raw)
    try:
        if pages in (None, "") or (isinstance(pages, str) and not pages.strip()):
            nums = list(range(1, min(doc.page_count, max_pages) + 1))
        else:
            nums = parse_pages(pages, doc.page_count)
        if len(nums) > max_pages:
            raise DocError(f"한 번에 {max_pages}쪽까지 볼 수 있습니다(고른 쪽: {len(nums)}쪽). pages 를 나눠 주세요", "too_many")
        out = []
        for n in nums:
            page = doc[n - 1]
            rect = page.rect
            longest = max(rect.width, rect.height) or 1.0
            zoom = min(4.0, max(0.05, max_side / longest))
            for _ in range(10):
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                png = pix.tobytes("png")
                if len(png) <= max_bytes:
                    break
                zoom *= 0.8
            else:
                raise DocError(f"{n}쪽 그림을 {max_bytes // (1024 * 1024)}MB 안으로 줄이지 못했습니다", "too_big")
            out.append((n, png))
        return out
    finally:
        doc.close()


# ────────────────────────────────────────────────────────
# 마크다운 · 글 → HTML / Markdown and text → HTML
# ────────────────────────────────────────────────────────

MD_CSS = (
    "body { font-family: sans-serif; font-size: 10.5pt; line-height: 1.55; color: #1f2328; }"
    "h1 { font-size: 20pt; color: #1F4E79; margin: 0 0 10pt 0; padding-bottom: 4pt; border-bottom: 2px solid #1F4E79; }"
    "h2 { font-size: 15pt; color: #1F4E79; margin: 16pt 0 6pt 0; }"
    "h3 { font-size: 12.5pt; margin: 12pt 0 4pt 0; }"
    "h4, h5, h6 { font-size: 11pt; margin: 10pt 0 4pt 0; }"
    "p { margin: 0 0 7pt 0; }"
    "table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt 0; }"
    "th, td { border: 1px solid #9aa4b2; padding: 4pt 6pt; vertical-align: top; }"
    "th { background-color: #e8eef6; font-weight: bold; }"
    "code { font-family: monospace; background-color: #f1f3f5; }"
    "pre { font-family: monospace; font-size: 9pt; background-color: #f1f3f5; padding: 6pt; }"
    "blockquote { background-color: #f6f8fa; color: #444; margin: 6pt 0 8pt 0; padding: 4pt 10pt; }"
    "hr { border: 0; border-top: 1px solid #c5ccd6; }"
    "ul, ol { margin: 0 0 7pt 0; }"
)
_MD_INLINE_HTML = re.compile(r"&lt;(/?)(br|b|strong|i|em|u|sup|sub|small|mark|span)(\s*/?)&gt;", re.IGNORECASE)


def _md_inline(text: str) -> str:
    """마크다운 줄 안 꾸밈 → HTML(글은 먼저 이스케이프) / inline Markdown → HTML, text escaped first"""
    codes: list[str] = []

    def keep_code(m):
        codes.append(f"<code>{_html.escape(m.group(2))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"(`+)(.+?)\1", keep_code, text)
    s = _html.escape(s, quote=False)
    s = _MD_INLINE_HTML.sub(lambda m: f"<{m.group(1)}{m.group(2).lower()}{'/' if '/' in m.group(3) else ''}>", s)
    s = re.sub(r"!\[([^\]]*)\]\(\s*([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\s*\)",
               lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}">', s)
    s = re.sub(r"\[([^\]]+)\]\(\s*([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\s*\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
    s = re.sub(r"&lt;(https?://[^\s&]+)&gt;", r'<a href="\1">\1</a>', s)
    s = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"<b>\2</b>", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"(?<![\w_])_(?=\S)(.+?)(?<=\S)_(?![\w_])", r"<i>\1</i>", s)
    s = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<s>\1</s>", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)
    return s


_MD_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")
_MD_LIST = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$")
_MD_BLOCK_HTML = re.compile(r"^\s*<(/?)(div|table|thead|tbody|tr|td|th|p|section|article|header|footer|figure|img|hr|br|h[1-6]|ul|ol|li|"
                            r"blockquote|pre|span|style|!--)\b", re.IGNORECASE)


def _md_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, cur, i = [], [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if s[i] == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(s[i])
        i += 1
    cells.append("".join(cur).strip())
    return cells


def _md_blocks(lines: list[str]) -> list[str]:
    out: list[str] = []
    i, n = 0, len(lines)
    para: list[str] = []

    def flush():
        if para:
            joined = ""
            for k, ln in enumerate(para):
                piece = _md_inline(ln.strip())
                hard = ln.endswith("  ") or ln.rstrip().endswith("\\")
                if hard and piece.endswith("\\"):
                    piece = piece[:-1]
                joined += piece + ("<br>" if hard and k < len(para) - 1 else (" " if k < len(para) - 1 else ""))
            out.append(f"<p>{joined}</p>")
            para.clear()

    while i < n:
        line = lines[i]
        stripped = line.strip()
        fence = re.match(r"^\s*(```+|~~~+)", line)
        if fence:
            flush()
            mark = fence.group(1)
            body = []
            i += 1
            while i < n and not lines[i].strip().startswith(mark[:3]):
                body.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + _html.escape("\n".join(body)) + "</code></pre>")
            continue
        if not stripped:
            flush()
            i += 1
            continue
        h = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if h:
            flush()
            lvl = len(h.group(1))
            out.append(f"<h{lvl}>{_md_inline(h.group(2))}</h{lvl}>")
            i += 1
            continue
        if re.match(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if i + 1 < n and "|" in line and _MD_TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
            flush()
            head = _md_cells(line)
            aligns = []
            for c in _md_cells(lines[i + 1]):
                c = c.strip()
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else
                              "left" if c.startswith(":") else "")
            i += 2
            rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(_md_cells(lines[i]))
                i += 1

            def cell(tag, text, k):
                al = aligns[k] if k < len(aligns) else ""
                st = f' style="text-align:{al}"' if al else ""
                return f"<{tag}{st}>{_md_inline(text)}</{tag}>"
            html_rows = ["<tr>" + "".join(cell("th", c, k) for k, c in enumerate(head)) + "</tr>"]
            for r in rows:
                r = (r + [""] * len(head))[:max(len(head), 1)]
                html_rows.append("<tr>" + "".join(cell("td", c, k) for k, c in enumerate(r)) + "</tr>")
            out.append("<table>" + "".join(html_rows) + "</table>")
            continue
        if stripped.startswith(">"):
            flush()
            quote = []
            while i < n and lines[i].strip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append("<blockquote>" + "".join(_md_blocks(quote)) + "</blockquote>")
            continue
        if _MD_LIST.match(line):
            flush()
            items: list[tuple[int, bool, str]] = []
            while i < n and lines[i].strip():
                m = _MD_LIST.match(lines[i])
                if m:
                    items.append((len(m.group(1).replace("\t", "    ")), m.group(2)[0].isdigit(), m.group(3)))
                elif items:
                    ind, num, txt = items[-1]
                    items[-1] = (ind, num, txt + " " + lines[i].strip())
                else:
                    break
                i += 1
            out.append(_md_list(items))
            continue
        if _MD_BLOCK_HTML.match(line):
            flush()
            out.append(line)
            i += 1
            continue
        para.append(line)
        i += 1
    flush()
    return out


def _md_list(items: list[tuple[int, bool, str]]) -> str:
    html_parts: list[str] = []
    stack: list[tuple[int, str]] = []
    for indent, numbered, text in items:
        tag = "ol" if numbered else "ul"
        task = re.match(r"^\[([ xX])\]\s+(.*)$", text)
        body = (("☑ " if task.group(1).lower() == "x" else "☐ ") + _md_inline(task.group(2))) if task else _md_inline(text)
        while stack and indent < stack[-1][0]:
            html_parts.append(f"</li></{stack.pop()[1]}>")
        if not stack or indent > stack[-1][0]:
            stack.append((indent, tag))
            html_parts.append(f"<{tag}><li>{body}")
        else:
            html_parts.append(f"</li><li>{body}")
    while stack:
        html_parts.append(f"</li></{stack.pop()[1]}>")
    return "".join(html_parts)


def markdown_to_html(md: str, title: str = "") -> str:
    """작은 마크다운 → HTML(제목 · 문단 · 목록(겹침 · 할 일) · 표(정렬) · 굵게 · 기울임 · 취소선 · 코드 · 코드 묶음 · 인용 · 가로줄 · 링크 ·
    그림, 줄 시작의 블록 HTML 은 그대로). 기본 모양(MD_CSS)을 붙인 완성 문서를 돌려준다.
    A small Markdown → HTML (headings, paragraphs, nested and task lists, aligned tables, bold, italic, strikethrough, code spans and
    blocks, quotes, rules, links, images; block HTML at a line start passes through), returned as a full document with MD_CSS."""
    lines = str(md or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    body = "\n".join(_md_blocks(lines))
    t = _html.escape(title or "")
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{t}</title><style>{MD_CSS}</style></head>'
            f"<body>{body}</body></html>")


def text_to_html(text: str, title: str = "") -> str:
    """글 파일 → HTML(빈 줄 = 문단, 줄바꿈 = <br>) / a plain text file → HTML (blank lines split paragraphs)"""
    paras = re.split(r"\n\s*\n", str(text or "").replace("\r\n", "\n").replace("\r", "\n"))
    body = "".join("<p>" + "<br>".join(_html.escape(ln) for ln in p.split("\n")) + "</p>" for p in paras if p.strip())
    t = _html.escape(title or "")
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{t}</title><style>{MD_CSS}</style></head>'
            f"<body>{body}</body></html>")


# ────────────────────────────────────────────────────────
# HTML → PDF 준비(CSS 풀기 · 경고) / preparing HTML for PDF (CSS rewriting and warnings)
# ────────────────────────────────────────────────────────

_STYLE_BLOCK = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.IGNORECASE | re.DOTALL)
_STYLE_ATTR = re.compile(r"(\sstyle\s*=\s*)(\"([^\"]*)\"|'([^']*)')", re.IGNORECASE)
_DECL = re.compile(r"([A-Za-z-]+)\s*:\s*([^;{}]*)")
_VAR_DEF = re.compile(r"(--[\w-]+)\s*:\s*([^;{}]+)")      # 이름에 한글도 된다 / names may hold Korean too
_VAR_USE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)")
_RGBA = re.compile(r"rgba?\(\s*([\d.]+%?)\s*[, ]\s*([\d.]+%?)\s*[, ]\s*([\d.]+%?)\s*(?:[,/]\s*([\d.]+%?)\s*)?\)", re.IGNORECASE)
_HSL = re.compile(r"hsla?\(\s*([\d.]+)(?:deg)?\s*[, ]\s*([\d.]+)%\s*[, ]\s*([\d.]+)%\s*(?:[,/]\s*([\d.]+%?)\s*)?\)", re.IGNORECASE)
_FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;{}\"']*(?:(?:\"[^\"]*\"|'[^']*')[^;{}\"']*)*)", re.IGNORECASE)
_MONO_HINT = re.compile(r"mono|courier|consol|menlo|code|d2coding|fixed", re.IGNORECASE)
GENERIC_FAMILIES = ("sans-serif", "serif", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif", "-apple-system")

# 경고 낱말(사람이 읽는 이름) / warning labels
_WARN = {
    "flex": "가로 배치(display:flex · grid)는 반영되지 않아 위아래로 쌓입니다",
    "position": "위치 고정(position:absolute · fixed)은 반영하지 않았습니다(본문 흐름에 넣었습니다)",
    "float": "띄우기(float)는 반영하지 않았습니다",
    "shadow": "그림자 · 둥근 모서리(box-shadow · border-radius)는 반영되지 않습니다",
    "bgimage": "배경 그림 · 그라데이션은 반영되지 않습니다",
    "transform": "회전 · 이동(transform)은 반영되지 않습니다",
    "columns": "여러 단(column-count)은 반영되지 않습니다",
    "opacity": "투명도(opacity · filter)는 반영되지 않습니다",
    "texttransform": "대소문자 바꾸기(text-transform)는 반영되지 않습니다",
    "pagebreak": "앞쪽 나누기(page-break-before · break-before)는 반영하지 않았습니다(page-break-after 는 됩니다)",
    "var": "풀지 못한 CSS 변수(var)가 있어 그 설정은 빠졌습니다",
    "fontface": "문서의 글꼴 설정(@font-face)은 쓰지 않고 한글 글꼴로 바꿨습니다",
    "import": "바깥 CSS(@import)는 불러오지 않았습니다",
    "link": "바깥 CSS 파일(link)은 불러오지 않았습니다",
    "script": "스크립트는 실행하지 않습니다(스크립트로 그리는 내용 · 차트는 빠집니다)",
    "canvas": "canvas 그림은 그려지지 않습니다",
    "media": "iframe · video · audio · object 는 넣지 않았습니다",
    "remote_img": "원격 그림(http · https)은 불러오지 않았습니다",
    "missing_img": "그림 파일을 찾지 못했습니다",
    "outside_img": "폴더 밖 · 절대 경로 그림은 불러오지 않았습니다",
}


def _num(v: str, scale: float) -> float:
    v = v.strip()
    if v.endswith("%"):
        return float(v[:-1]) / 100.0 * scale
    return float(v)


def _hex(r: float, g: float, b: float) -> str:
    c = lambda x: max(0, min(255, int(round(x))))   # noqa: E731
    return "#{:02x}{:02x}{:02x}".format(c(r), c(g), c(b))


def _fix_colors(s: str) -> str:
    def rgba(m):
        try:
            r, g, b = _num(m.group(1), 255), _num(m.group(2), 255), _num(m.group(3), 255)
            a = 1.0 if m.group(4) is None else _num(m.group(4), 1.0)
        except ValueError:
            return m.group(0)
        a = max(0.0, min(1.0, a))
        return _hex(r * a + 255 * (1 - a), g * a + 255 * (1 - a), b * a + 255 * (1 - a))

    def hsl(m):
        try:
            h, sat, lig = float(m.group(1)) % 360 / 360.0, float(m.group(2)) / 100.0, float(m.group(3)) / 100.0
            a = 1.0 if m.group(4) is None else _num(m.group(4), 1.0)
        except ValueError:
            return m.group(0)
        r, g, b = colorsys.hls_to_rgb(h, lig, sat)
        a = max(0.0, min(1.0, a))
        return _hex(r * 255 * a + 255 * (1 - a), g * 255 * a + 255 * (1 - a), b * 255 * a + 255 * (1 - a))

    return _HSL.sub(hsl, _RGBA.sub(rgba, s))


def _resolve_vars(s: str, defs: dict, issues: set) -> str:
    for _ in range(4):
        if "var(" not in s:
            break

        def sub(m):
            name, fallback = m.group(1), m.group(2)
            if name in defs:
                return defs[name]
            if fallback is not None and fallback.strip():
                return fallback.strip()
            issues.add("var")
            return "\x01"   # 이 값을 쓰는 선언을 뺀다(아래) / marks the declaration for removal
        s = _VAR_USE.sub(sub, s)
    return s


def _decls(text: str, defs: dict, counts: dict, issues: set) -> str:
    """선언 목록(규칙 몸통 · style 속성) 다듬기 / rewrite one declaration list (a rule body or a style attribute)"""
    text = _fix_colors(_resolve_vars(text, defs, issues))
    out = []
    for raw in text.split(";"):
        if not raw.strip():
            continue
        m = re.match(r"\s*([A-Za-z-]+)\s*:\s*(.*)$", raw, re.DOTALL)
        if not m:
            out.append(raw)
            continue
        prop, val = m.group(1).lower(), m.group(2).strip()
        low = val.lower()
        if "\x01" in val:
            continue
        if prop.startswith("--"):
            continue
        key = None
        drop = False
        if prop == "display" and re.search(r"\b(inline-)?(flex|grid)\b", low):
            key = "flex"
        elif prop in ("grid-template-columns", "grid-template-rows", "grid-template-areas", "grid-area", "grid-column",
                      "justify-content", "align-items", "flex-direction", "flex-wrap"):
            drop = True   # flex · grid 의 딸린 설정: display 에서 이미 센다 / companions of flex and grid, counted on display
        elif prop == "position" and re.search(r"\b(absolute|fixed|sticky)\b", low):
            key, drop = "position", True
        elif prop in ("top", "left", "right", "bottom", "z-index", "inset") and "position" in counts.get("_pos_ctx", ""):
            drop = True
        elif prop == "float" and low in ("left", "right", "inline-start", "inline-end"):
            key, drop = "float", True
        elif prop in ("box-shadow", "border-radius", "text-shadow") or prop.startswith("border-") and prop.endswith("-radius"):
            key = "shadow"
        elif prop == "background-image" or (prop == "background" and re.search(r"url\(|gradient\(", low)):
            key = "bgimage"
            if prop == "background":
                colors = re.findall(r"#[0-9a-fA-F]{3,8}\b|\b(?:white|black|red|blue|green|gray|grey|yellow|orange|navy)\b", val)
                if colors:
                    out.append(f"background-color: {colors[0]}")
                drop = True
        elif prop in ("transform", "rotate", "translate", "scale"):
            key = "transform"
        elif prop in ("column-count", "columns", "column-width"):
            key = "columns"
        elif prop in ("opacity", "filter", "backdrop-filter", "mix-blend-mode"):
            key = "opacity"
        elif prop == "text-transform" and low not in ("none", ""):
            key = "texttransform"
        elif prop in ("page-break-before", "break-before") and low not in ("auto", "", "avoid"):
            key, drop = "pagebreak", True
        if key:
            counts[key] = counts.get(key, 0) + 1
        if not drop:
            out.append(f"{prop}: {val}")
    return "; ".join(out)


def _rules(css: str, defs: dict, counts: dict, issues: set) -> str:
    """스타일 블록 안 규칙들 다듬기(@media print 는 풀고, @font-face · @import 는 뺀다) / rewrite the rules of a style block"""
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.DOTALL)

    def at_statement(m):   # 몸통 없는 @규칙(@import · @charset · @namespace)은 뺀다 / block-less at-rules are dropped
        if m.group(1).lower() == "import":
            counts["import"] = counts.get("import", 0) + 1
        return " "
    css = re.sub(r"@(import|charset|namespace)\b[^;{}]*;", at_statement, css, flags=re.IGNORECASE)
    out = []
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        sel = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        body = css[j + 1:k - 1]
        low = sel.lower()
        if low.startswith("@media"):
            if re.search(r"\bprint\b", low) and not re.search(r"\bnot\b", low):
                out.append(_rules(body, defs, counts, issues))   # 인쇄용 규칙은 적용한다 / print rules apply
        elif low.startswith("@font-face"):
            counts["fontface"] = counts.get("fontface", 0) + 1
        elif low.startswith("@page") or low.startswith("@keyframes") or low.startswith("@supports") or low.startswith("@"):
            pass
        elif sel:
            ctx = {"_pos_ctx": "position" if re.search(r"position\s*:\s*(absolute|fixed|sticky)", body, re.IGNORECASE) else ""}
            sub_counts = dict(counts, **ctx)
            new_body = _decls(body, defs, sub_counts, issues)
            for kk, vv in sub_counts.items():
                if not kk.startswith("_"):
                    counts[kk] = vv
            out.append(f"{sel} {{ {new_body} }}")
        i = k
    return "\n".join(out)


def _table_full_width(table: str) -> str:
    """% 너비 칸이 있는 표에 너비가 없으면 width:100% 를 준다(너비 없는 표의 % 칸도 한 글자 폭으로 찌그러진다, 실측)
    Give a table with % cells width:100% when it has none (% cells of a width-less table collapse too, measured)"""
    head = re.match(r"<table\b[^>]*>", table, re.IGNORECASE)
    if not head or re.search(r"width", head.group(0), re.IGNORECASE):
        return table
    tag = head.group(0)
    if re.search(r"\sstyle\s*=\s*[\"']", tag, re.IGNORECASE):
        new = re.sub(r"(\sstyle\s*=\s*[\"'])", r"\1width:100%;", tag, count=1, flags=re.IGNORECASE)
    else:
        new = tag[:-1] + ' style="width:100%">'
    return new + table[len(tag):]


def _table_widths(html_text: str) -> str:
    """첫 줄의 칸 일부만 % 너비면 남은 %를 나머지 칸에 똑같이 나눠 주고, 너비 없는 표에는 width:100% 를 준다(MuPDF 는 일부만 % 인 표 ·
    너비 없는 표의 % 칸을 한 글자 폭으로 찌그러뜨린다, 실측)
    When only some first-row cells carry % widths, share the rest equally, and give width-less tables width:100% (MuPDF squeezes
    both to one character per line, measured)"""
    def fix_table(m):
        table = m.group(0)
        tr = re.search(r"<tr\b[^>]*>(.*?)</tr\s*>", table, re.IGNORECASE | re.DOTALL)
        if not tr:
            return table
        cells = list(re.finditer(r"<(th|td)\b([^>]*)>", tr.group(1), re.IGNORECASE))
        if len(cells) < 2:
            return table
        widths = []
        for c in cells:
            attrs = c.group(2)
            w = re.search(r"width\s*:\s*([\d.]+)%", attrs, re.IGNORECASE) or re.search(r"\bwidth\s*=\s*[\"']?([\d.]+)%", attrs,
                                                                                      re.IGNORECASE)
            widths.append(float(w.group(1)) if w else None)
        given = [w for w in widths if w is not None]
        if not given:
            return table
        table = _table_full_width(table)
        tr = re.search(r"<tr\b[^>]*>(.*?)</tr\s*>", table, re.IGNORECASE | re.DOTALL)
        cells = list(re.finditer(r"<(th|td)\b([^>]*)>", tr.group(1), re.IGNORECASE))
        if len(given) == len(widths):
            return table
        rest = max(0.0, 100.0 - sum(given))
        share = rest / (len(widths) - len(given)) if rest > 0 else 0
        if share <= 0:
            return table
        row = tr.group(1)
        offset = 0
        for c, w in zip(cells, widths):
            if w is not None:
                continue
            tag_txt = c.group(0)
            if re.search(r"\sstyle\s*=", tag_txt, re.IGNORECASE):
                new = re.sub(r"(\sstyle\s*=\s*[\"'])", rf"\1width:{share:.1f}%;", tag_txt, count=1, flags=re.IGNORECASE)
            else:
                new = tag_txt[:-1] + f' style="width:{share:.1f}%">'
            a, b = c.start() + offset, c.end() + offset
            row = row[:a] + new + row[b:]
            offset += len(new) - len(tag_txt)
        return table[:tr.start(1)] + row + table[tr.end(1):]

    return re.sub(r"<table\b.*?</table\s*>", fix_table, html_text, flags=re.IGNORECASE | re.DOTALL)


def _local_ref(ref: str) -> str | None:
    """HTML 의 src · href → 같은 폴더 기준 상대 경로(원격 · 절대 · 폴더 밖 · data: 는 None) / a same-folder relative path or None"""
    s = _html.unescape(str(ref or "")).strip()
    if not s or s.startswith("#"):
        return None
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", s) or s.startswith(("//", "\\\\", "/", "\\")):
        return None
    s = s.split("#", 1)[0].split("?", 1)[0]
    s = unquote(s).replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    parts = [p for p in s.split("/") if p not in ("", ".")]
    if not parts or ".." in parts or re.match(r"^[A-Za-z]:", s):
        return None
    return "/".join(parts)


_IMG_SRC = re.compile(r"(<img\b[^>]*?\ssrc\s*=\s*)([\"'])(.*?)\2", re.IGNORECASE | re.DOTALL)
_LINK_CSS = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
# 따옴표 없는 src · href(<img src=pic.png>, <link href=a.css>)에 따옴표를 붙인다(6차 검토: 따옴표가 없으면 그림이 경고 없이 빠졌다)
# Quote bare src and href values (phase 6 review: an unquoted image used to vanish without a warning)
_BARE_REF = re.compile(r"(<(?:img|link)\b[^>]*?\s(?:src|href)\s*=\s*)([^\s\"'>=]+)", re.IGNORECASE | re.DOTALL)


def _quote_refs(html_text: str) -> str:
    return _BARE_REF.sub(lambda m: f'{m.group(1)}"{m.group(2)}"', str(html_text or ""))


def pdf_refs(text: str, kind: str = "html") -> dict:
    """PDF 로 만들 글이 가리키는 같은 폴더의 파일 → {"images": [...], "styles": [...]}(원격 · 절대 · 폴더 밖은 뺀다, 그림 20개 · CSS 5개)
    Same-folder files a PDF source points at → {"images", "styles"} (remote, absolute and outside refs left out)"""
    src = _quote_refs(markdown_to_html(text) if kind == "md" else (str(text or "") if kind == "html" else ""))
    images, styles = [], []
    for m in _IMG_SRC.finditer(src):
        ref = _local_ref(m.group(3))
        if ref and ref not in images and ext_of(ref) in ("png", "jpg", "jpeg", "gif", "bmp", "svg", "webp"):
            images.append(ref)
    for m in _LINK_CSS.finditer(src):
        tag = m.group(0)
        if not re.search(r"rel\s*=\s*[\"']?stylesheet", tag, re.IGNORECASE):
            continue
        h = re.search(r"href\s*=\s*([\"'])(.*?)\1", tag, re.IGNORECASE | re.DOTALL)
        ref = _local_ref(h.group(2)) if h else None
        if ref and ref not in styles and ext_of(ref) == "css":
            styles.append(ref)
    return {"images": images[:ASSET_MAX_FILES], "styles": styles[:5]}


def prepare_html(html_text: str, assets: dict | None = None, missing=()) -> tuple[str, list[str], list[str], bool]:
    """HTML → (MuPDF 에 줄 HTML, 경고 문구들, 글꼴 이름들, 가로 쪽인가). assets = {같은 폴더 상대 경로: 바이트}(그림 · CSS)
    HTML → (HTML for MuPDF, warnings, font family names, landscape). assets = {same-folder relative path: bytes} (images, CSS)"""
    assets = dict(assets or {})
    counts: dict = {}
    issues: set = set()
    s = _quote_refs(html_text)
    # 스크립트 · 끼워 넣는 요소 / scripts and embedded media
    s, k = re.subn(r"<script\b.*?</script\s*>", "", s, flags=re.IGNORECASE | re.DOTALL)
    if k:
        counts["script"] = k
    if re.search(r"<canvas\b", s, re.IGNORECASE):
        counts["canvas"] = len(re.findall(r"<canvas\b", s, re.IGNORECASE))
    s, k = re.subn(r"<(iframe|video|audio|object|embed)\b.*?(</\1\s*>|/>)", "", s, flags=re.IGNORECASE | re.DOTALL)
    s, k2 = re.subn(r"<(iframe|video|audio|object|embed)\b[^>]*>", "", s, flags=re.IGNORECASE)
    if k + k2:
        counts["media"] = k + k2

    # 바깥 CSS 파일: 같은 폴더 파일이면 안에 넣는다 / linked CSS: inline same-folder files
    def link(m):
        tag = m.group(0)
        if not re.search(r"rel\s*=\s*[\"']?stylesheet", tag, re.IGNORECASE):
            return tag
        h = re.search(r"href\s*=\s*([\"'])(.*?)\1", tag, re.IGNORECASE | re.DOTALL)
        ref = _local_ref(h.group(2)) if h else None
        if ref and ref in assets:
            try:
                css = assets[ref].decode("utf-8-sig") if isinstance(assets[ref], (bytes, bytearray)) else str(assets[ref])
            except UnicodeDecodeError:
                css = assets[ref].decode("cp949", "replace")
            return f"<style>{css}</style>"
        counts["link"] = counts.get("link", 0) + 1
        return ""
    s = _LINK_CSS.sub(link, s)
    # CSS 변수 정의 모으기(스타일 블록과 속성 전체) / gather custom property definitions everywhere
    defs: dict = {}
    for m in _STYLE_BLOCK.finditer(s):
        for d in _VAR_DEF.finditer(m.group(2)):
            defs[d.group(1)] = d.group(2).strip()
    for m in _STYLE_ATTR.finditer(s):
        for d in _VAR_DEF.finditer(m.group(3) if m.group(3) is not None else (m.group(4) or "")):
            defs[d.group(1)] = d.group(2).strip()
    for _ in range(3):   # 정의 안의 var() 도 푼다 / resolve var() inside definitions too
        for name, val in list(defs.items()):
            if "var(" in val:
                defs[name] = _VAR_USE.sub(lambda m: defs.get(m.group(1), (m.group(2) or "").strip()), val)
    landscape = bool(re.search(r"@page[^{]*\{[^}]*size\s*:[^;}]*landscape", s, re.IGNORECASE))
    families: list[str] = []

    def take_families(text: str) -> None:
        for fm in _FONT_FAMILY.finditer(text):
            for name in fm.group(1).split(","):
                nm = name.strip().strip("\"'").strip()
                if nm and nm.lower() not in GENERIC_FAMILIES and nm.lower() != "monospace" and nm not in families:
                    families.append(nm)

    def style_block(m):
        take_families(m.group(2))
        return m.group(1) + _rules(m.group(2), defs, counts, issues) + m.group(3)
    s = _STYLE_BLOCK.sub(style_block, s)

    def style_attr(m):
        body = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        take_families(body)
        ctx = {"_pos_ctx": "position" if re.search(r"position\s*:\s*(absolute|fixed|sticky)", body, re.IGNORECASE) else ""}
        sub_counts = dict(counts, **ctx)
        new = _decls(_html.unescape(body), defs, sub_counts, issues)
        for kk, vv in sub_counts.items():
            if not kk.startswith("_"):
                counts[kk] = vv
        return f'{m.group(1)}"{_html.escape(new, quote=True)}"'
    s = _STYLE_ATTR.sub(style_attr, s)
    # 그림: 같은 폴더(넘겨받은 것)만 / images: same-folder ones handed over only
    remote = outside = 0
    missing_found: list[str] = []

    def img(m):
        nonlocal remote, outside
        raw = m.group(3)
        low = raw.strip().lower()
        if low.startswith("data:"):
            return m.group(0)
        ref = _local_ref(raw)
        if ref is None:
            if low.startswith(("http:", "https:", "//")):
                remote += 1
            else:
                outside += 1
            return f"{m.group(1)}{m.group(2)}{m.group(2)}"
        if ref not in assets:
            if ref not in missing_found:
                missing_found.append(ref)
            return f"{m.group(1)}{m.group(2)}{m.group(2)}"
        return f"{m.group(1)}{m.group(2)}{ref}{m.group(2)}"
    s = _IMG_SRC.sub(img, s)
    s = _table_widths(s)
    warnings: list[str] = []
    order = ("flex", "position", "float", "shadow", "bgimage", "transform", "columns", "opacity", "texttransform", "pagebreak",
             "fontface", "import", "link", "script", "canvas", "media")
    for key in order:
        if counts.get(key):
            warnings.append(f"{_WARN[key]}({counts[key]}곳)")
    if "var" in issues:
        warnings.append(_WARN["var"])
    if remote:
        warnings.append(f"{_WARN['remote_img']}({remote}개)")
    if outside:
        warnings.append(f"{_WARN['outside_img']}({outside}개)")
    gone = [x for x in list(missing) + missing_found if x]
    if gone:
        uniq = list(dict.fromkeys(gone))
        warnings.append(f"{_WARN['missing_img']}: " + ", ".join(uniq[:5]) + (f" 외 {len(uniq) - 5}개" if len(uniq) > 5 else ""))
    return s, warnings, families, landscape


def pick_font(env_regular: str = "", env_bold: str = "") -> dict | None:
    """PDF 한글 글꼴 고르기 → {"regular", "bold"(없을 수 있다), "label"} 또는 None(내장 글꼴). TrueType(.ttf)만 / pick the Korean font"""
    cands = []
    if env_regular:
        cands.append((env_regular, env_bold, "지정 글꼴"))
    cands.extend(FONT_CANDIDATES)
    for reg, bold, label in cands:
        try:
            if reg and os.path.isfile(reg) and reg.lower().endswith(".ttf"):
                return {"regular": reg, "bold": bold if bold and os.path.isfile(bold) else "", "label": label}
        except (OSError, ValueError):
            continue
    return None


def make_pdf(text: str, kind: str = "html", assets: dict | None = None, missing=(), title: str = "",
             font: dict | None = None) -> dict:
    """HTML · 마크다운 · 글 → PDF → {"pdf": 바이트, "pages", "bytes", "warnings", "font"(글꼴 이름), "hangul": 한글이 PDF 글에 있는가}.
    font = pick_font() 의 결과(None = 내장 글꼴). 바깥 자원은 불러오지 않는다(assets 만). 300쪽 · 배치가 멈추면 경고와 함께 끊는다.
    HTML, Markdown or text → a PDF dict. font = pick_font()'s result (None = built-ins). Nothing outside assets is loaded; 300
    pages or a stalled layout stop with a warning."""
    import fitz
    raw = str(text or "")
    if len(raw.encode("utf-8")) > PDF_SOURCE_MAX:
        raise DocError(f"원본이 너무 큽니다({PDF_SOURCE_MAX // (1024 * 1024)}MB 까지)", "too_big")
    if kind == "md":
        doc_html = markdown_to_html(raw, title)
    elif kind == "txt":
        doc_html = text_to_html(raw, title)
    else:
        doc_html = raw
    doc_html, warnings, families, landscape = prepare_html(doc_html, assets, missing)
    arch = fitz.Archive()
    css = []
    label = BUILTIN_FONT_LABEL
    if font and font.get("regular"):
        with open(font["regular"], "rb") as f:
            arch.add((f.read(), "ai365-kr.ttf"))
        bold = ""
        if font.get("bold"):
            with open(font["bold"], "rb") as f:
                arch.add((f.read(), "ai365-kr-bold.ttf"))
            bold = "ai365-kr-bold.ttf"
        label = str(font.get("label") or "한글 글꼴")
        names = [*GENERIC_FAMILIES, *[f for f in families if not _MONO_HINT.search(f)]]
        for fam in names:
            q = fam.replace('"', "")
            css.append(f'@font-face {{ font-family: "{q}"; src: url(ai365-kr.ttf); }}')
            if bold:
                css.append(f'@font-face {{ font-family: "{q}"; src: url({bold}); font-weight: bold; }}')
    for ref, data in (assets or {}).items():
        if ext_of(ref) == "css":
            continue
        variants = {ref, "./" + ref}
        for v in variants:
            arch.add((bytes(data), v))
    # 기본 모양은 문서 맨 앞에(저자 CSS 가 이긴다) / the defaults go first so author CSS wins
    base = "<style>body { font-family: sans-serif; font-size: 10.5pt; line-height: 1.45; } img { max-width: 100%; }</style>"
    if re.search(r"<head\b[^>]*>", doc_html, re.IGNORECASE):
        doc_html = re.sub(r"(<head\b[^>]*>)", lambda m: m.group(1) + base, doc_html, count=1, flags=re.IGNORECASE)
    else:
        doc_html = base + doc_html
    try:
        story = fitz.Story(html=doc_html, user_css="\n".join(css), archive=arch)
    except Exception as e:  # noqa: BLE001
        raise DocError("HTML 을 읽지 못했습니다(문법이 크게 깨졌을 수 있습니다)", "broken") from e
    rect = fitz.paper_rect("a4-l" if landscape else "a4")
    where = rect + (PDF_MARGIN, PDF_MARGIN, -PDF_MARGIN, -PDF_MARGIN)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    pages, stalls, more = 0, 0, 1
    deadline = time.monotonic() + PDF_TIMEOUT_SEC - 10
    while more:
        if pages >= PDF_MAX_PAGES:
            warnings.append(f"쪽이 너무 많아 {PDF_MAX_PAGES}쪽에서 멈췄습니다")
            break
        if time.monotonic() > deadline:
            warnings.append(f"배치가 오래 걸려 {pages}쪽에서 멈췄습니다")
            break
        dev = writer.begin_page(rect)
        more, filled = story.place(where)
        story.draw(dev)
        writer.end_page()
        pages += 1
        filled = fitz.Rect(filled) if filled is not None else None   # 판에 따라 튜플로 온다 / a tuple on some versions
        if more and (filled is None or filled.is_empty or filled.height <= 0.5):
            stalls += 1
            if stalls >= 3:
                warnings.append("배치할 수 없는 내용이 있어 거기서 멈췄습니다")
                break
        else:
            stalls = 0
    writer.close()
    out = fitz.open("pdf", buf.getvalue())
    try:
        meta = dict(out.metadata or {})
        meta.update({"title": title or meta.get("title") or "", "creator": "Ai365 Agentic", "producer": "PyMuPDF"})
        out.set_metadata(meta)
    except Exception:  # noqa: BLE001 (메타데이터는 덤 / metadata is optional)
        pass
    try:
        out.subset_fonts()
    except Exception:  # noqa: BLE001 (서브셋 실패는 용량만 손해 / a failed subset only costs size)
        warnings.append("글꼴을 줄이지 못해 파일이 큽니다")
    data = out.tobytes(garbage=3, deflate=True)
    try:
        text_out = "".join(p.get_text() for p in out)
    except Exception:  # noqa: BLE001
        text_out = ""
    n_pages = out.page_count
    out.close()
    if len(data) > PDF_OUT_MAX:
        raise DocError(f"만든 PDF 가 너무 큽니다({len(data) // (1024 * 1024)}MB, {PDF_OUT_MAX // (1024 * 1024)}MB 까지)", "too_big")
    src_hangul = bool(re.search(r"[\uac00-\ud7a3]", _html.unescape(re.sub(r"<[^>]+>", " ", doc_html))))
    out_hangul = bool(re.search(r"[\uac00-\ud7a3]", text_out))
    if src_hangul and not out_hangul:
        warnings.append("한글이 PDF 에 들어가지 않았습니다(글꼴 문제일 수 있습니다)")
    return {"pdf": data, "pages": n_pages, "bytes": len(data), "warnings": warnings, "font": label, "hangul": out_hangul}


# ────────────────────────────────────────────────────────
# 격리 실행 / isolated runs
# ────────────────────────────────────────────────────────

def _jsonable(func: str, result):
    if func == "render_pages":
        return [{"page": n, "b64": base64.b64encode(png).decode("ascii")} for n, png in result]
    if func == "load_image":
        mime, data = result
        return {"mime": mime, "b64": base64.b64encode(data).decode("ascii")}
    if func == "thumb":
        mime, b64 = result
        return {"mime": mime, "b64": b64}
    if func == "extract_text":
        text, cut = result
        return {"text": text, "truncated": cut}
    return result


def _back(func: str, out):
    if func == "render_pages":
        return [(int(x["page"]), base64.b64decode(x["b64"])) for x in out]
    if func == "load_image":
        return out["mime"], base64.b64decode(out["b64"])
    if func == "thumb":
        return out["mime"], out["b64"]
    if func == "extract_text":
        return out["text"], bool(out["truncated"])
    return out


_FUNCS = ("read_document", "extract_text", "render_pages", "load_image", "thumb", "make_pdf")


def _child_main() -> None:
    """자식 프로세스 입구: 표준 입력의 JSON {func, args} → 표준 출력의 JSON {ok, result | code, error} / the child's entry point"""
    try:
        import resource   # POSIX 만: 스스로 메모리 상한을 건다 / POSIX only: cap our own memory
        mb = int(os.environ.get("AI365_DOC_MEMORY_MB") or 0)
        if mb > 0:
            resource.setrlimit(resource.RLIMIT_AS, (mb * 1024 * 1024, mb * 1024 * 1024))
    except Exception:  # noqa: BLE001 (Windows 는 작업 개체가 건다 / Windows uses the job object)
        pass
    try:
        req = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        func = req["func"]
        if func not in _FUNCS:
            raise DocError("알 수 없는 작업입니다", "failed")
        args = dict(req.get("args") or {})
        if func == "make_pdf":
            assets = {}
            for name, path in (args.pop("asset_files", None) or {}).items():
                with open(path, "rb") as f:
                    assets[name] = f.read()
            args["assets"] = assets
            out_path = args.pop("out_path")
            res = make_pdf(**args)
            with open(out_path, "wb") as f:
                f.write(res.pop("pdf"))
            result = res
        else:
            if "data_path" in args:
                with open(args.pop("data_path"), "rb") as f:
                    data = f.read()
                if func in ("render_pages", "load_image", "thumb"):
                    args["source" if func != "thumb" else "data"] = data
                else:
                    args["data"] = data
            result = _jsonable(func, globals()[func](**args))
        out = {"ok": True, "result": result}
    except DocError as e:
        out = {"ok": False, "code": e.code, "error": str(e)}
    except MemoryError:
        out = {"ok": False, "code": "too_big", "error": "문서가 너무 커서 처리하지 못했습니다(메모리 부족)"}
    except Exception as e:  # noqa: BLE001 (예외 글은 싣지 않는다: 경로가 섞일 수 있다 / no exception text, paths may leak)
        out = {"ok": False, "code": "failed", "error": "문서를 처리하지 못했습니다", "type": type(e).__name__}
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
    sys.stdout.buffer.flush()


def call_isolated(func: str, timeout: float = CHILD_TIMEOUT_SEC, **args):
    """func(**args) 를 따로 띄운 파이썬에서 → 순수 함수와 같은 결과(바이트는 그대로 돌려준다). data(바이트)는 임시 파일로 넘긴다.
    ISOLATE 가 False 면 이 프로세스에서 바로 부른다(테스트). 실패는 DocError(timeout · crashed · too_big · 자식의 code).
    Run func(**args) in a separate Python → the same result as the pure function (bytes returned as bytes); data bytes travel
    through a temp file. With ISOLATE False it runs in-process (tests). Failures raise DocError."""
    if func not in _FUNCS:
        raise DocError("알 수 없는 작업입니다", "failed")
    if not ISOLATE:
        if func == "make_pdf":
            return make_pdf(**args)
        return globals()[func](**args)
    tmp = tempfile.mkdtemp(prefix="ai365-doc-")
    try:
        payload_args = dict(args)
        out_path = None
        if func == "make_pdf":
            files = {}
            for i, (name, data) in enumerate((payload_args.pop("assets", None) or {}).items()):
                p = os.path.join(tmp, f"a{i}")
                with open(p, "wb") as f:
                    f.write(bytes(data))
                files[name] = p
            payload_args["asset_files"] = files
            out_path = os.path.join(tmp, "out.pdf")
            payload_args["out_path"] = out_path
        else:
            key = "source" if func in ("render_pages", "load_image") else "data"
            val = payload_args.get(key)
            if isinstance(val, (bytes, bytearray)):
                p = os.path.join(tmp, "in.bin")
                with open(p, "wb") as f:
                    f.write(bytes(val))
                payload_args.pop(key)
                payload_args["data_path"] = p
            elif func in ("render_pages", "load_image", "thumb") and isinstance(val, str):
                payload_args.pop(key)
                payload_args["data_path"] = val
        req = json.dumps({"func": func, "args": payload_args}, ensure_ascii=False).encode("utf-8")
        from app import agentic_exec   # 지연 임포트(부모만) / lazy import, parent side only
        env = agentic_exec._child_env()   # noqa: SLF001 (비밀 변수 뺀 환경 / no secrets)
        env["PYTHONUTF8"] = "1"
        env["AI365_DOC_MEMORY_MB"] = str(CHILD_MEMORY_MB)
        rc, out, _err, timed_out = agentic_exec.run_contained([sys.executable, "-I", "-c", _CHILD_BOOT, REPO_ROOT], req,
                                                               timeout=timeout, cwd=tmp, env=env, mem_mb=CHILD_MEMORY_MB)
        if timed_out:
            raise DocError(f"문서 처리가 너무 오래 걸려 멈췄습니다({int(timeout)}초)", "timeout")
        try:
            res = json.loads((out or b"").decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            res = None
        if not isinstance(res, dict):
            logger.warning("문서 처리 자식 프로세스 실패 func=%s rc=%s", func, rc)
            raise DocError("문서를 처리하지 못했습니다(처리 프로그램이 멈췄습니다. 파일이 손상됐거나 너무 클 수 있습니다)", "crashed")
        if not res.get("ok"):
            if res.get("type"):
                logger.warning("문서 처리 실패 func=%s type=%s", func, res.get("type"))
            raise DocError(str(res.get("error") or "문서를 처리하지 못했습니다"), str(res.get("code") or "failed"))
        result = res.get("result")
        if func == "make_pdf":
            with open(out_path, "rb") as f:
                result["pdf"] = f.read()
            return result
        return _back(func, result)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def read_document_safe(path: str | None = None, data: bytes | None = None, name: str = "", pages=None, offset=None,
                       limit=None, max_chars: int = TEXT_MAX_CHARS) -> dict:
    """read_document 를 격리해서 / read_document in isolation"""
    if data is not None:
        return call_isolated("read_document", data=bytes(data), name=name, pages=pages, offset=offset, limit=limit,
                             max_chars=max_chars)
    return call_isolated("read_document", path=path, name=name, pages=pages, offset=offset, limit=limit, max_chars=max_chars)


def extract_text_safe(path: str | None = None, data: bytes | None = None, name: str = "",
                      max_chars: int = TEXT_MAX_CHARS * 4) -> tuple[str, bool]:
    if data is not None:
        return call_isolated("extract_text", data=bytes(data), name=name, max_chars=max_chars)
    return call_isolated("extract_text", path=path, name=name, max_chars=max_chars)


def render_pages_safe(source, pages=None, max_side: int = RENDER_SIDE, max_pages: int = RENDER_PAGES,
                      max_bytes: int = RENDER_BYTES) -> list[tuple[int, bytes]]:
    """render_pages 를 격리해서(source = 경로 또는 바이트) / render_pages in isolation"""
    return call_isolated("render_pages", source=source, pages=pages, max_side=max_side, max_pages=max_pages, max_bytes=max_bytes)


def load_image_safe(source, max_side: int = RENDER_SIDE, max_bytes: int = RENDER_BYTES) -> tuple[str, bytes]:
    """load_image 를 격리해서 / load_image in isolation"""
    return call_isolated("load_image", timeout=30, source=source, max_side=max_side, max_bytes=max_bytes)


def thumb_safe(data, side: int = THUMB_SIDE) -> tuple[str, str]:
    """thumb 를 격리해서 / thumb in isolation"""
    return call_isolated("thumb", timeout=20, data=data, side=side)


def make_pdf_safe(text: str, kind: str = "html", assets: dict | None = None, missing=(), title: str = "",
                  font: dict | None = None) -> dict:
    """make_pdf 를 격리해서 / make_pdf in isolation"""
    return call_isolated("make_pdf", timeout=PDF_TIMEOUT_SEC, text=text, kind=kind, assets=dict(assets or {}),
                         missing=list(missing or ()), title=title, font=font)


def pdf_available() -> bool:
    """PDF 만들기를 쓸 수 있는가(PyMuPDF 가 있다) / is PDF making available (PyMuPDF installed)"""
    try:
        import importlib.util
        return importlib.util.find_spec("fitz") is not None
    except (ImportError, ValueError):
        return False
