"""파일 창 웹 탭(2026-12-01, docs/file-shell.md 2차) — 창 안에 넣을 수 있는지 확인(probe)과 막힌 사이트의 본문 뽑기(reader).

- GET /api/browse/probe?url= → {url, frameable, reason, title}: 서버가 그 주소를 한 번 받아 X-Frame-Options 와
  Content-Security-Policy frame-ancestors 를 본다. 넣을 수 있으면 화면은 iframe, 아니면 읽기 보기.
- GET /api/browse/reader?url= → {url, site, title, byline, blocks}: 본문을 문단 · 제목 · 목록 · 표 · 인용 블록으로 뽑는다.
  HTML 을 그대로 넘기지 않고 글자만 넘기므로(화면이 escape 해서 그린다) 스크립트 · 스타일 · 이벤트 속성은 따라오지 않는다.
- 안전: http/https 와 80 · 443 포트만, 주소를 찾은 IP 가 하나라도 공인 주소가 아니면(사내망 · 루프백 · 링크 로컬 · 메타데이터 ·
  예약 · CGNAT 등) 거절. 리다이렉트는 손으로 따라가며 매 번 다시 확인한다(최대 5번). 응답은 2MB 까지, 10초 제한.
  남은 위험: 확인과 접속 사이에 DNS 답이 바뀌는 경우(DNS rebinding)는 막지 않는다 — 데모 범위.

In-shell web tabs (2026-12-01, docs/file-shell.md phase 2): a frameability probe and a text reader for blocked sites.
- probe fetches the URL once and reads X-Frame-Options and CSP frame-ancestors; frameable → the page uses an iframe,
  otherwise the reader view.
- reader extracts the main text as paragraph / heading / list / table / quote blocks. Only text is returned (the page
  escapes it), so scripts, styles and event attributes never come along.
- Safety: http/https on ports 80 and 443 only; refused when any resolved address is not public (private, loopback,
  link-local, metadata, reserved, CGNAT, ...). Redirects are followed by hand and re-checked each hop (at most 5). Bodies are
  capped at 2 MB with a 10 s timeout. Remaining risk: DNS answers changing between the check and the connection (DNS
  rebinding) are not prevented, which is acceptable for the demo.
"""

from __future__ import annotations

import ipaddress
import logging
import re
import socket
import time
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx
from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/browse")

MAX_BYTES = 2 * 1024 * 1024
TIMEOUT = 10.0
MAX_REDIRECTS = 5
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36 Ai365Reader/1.0"


class BlockedUrl(ValueError):
    """사용자에게 보여 줄 거절 사유 / a refusal reason shown to the user"""


# IPv6 는 전역 유니캐스트(2000::/3)만, 그 안에서도 IPv4 를 품는 6to4 · Teredo 는 거절(검토 2026-12-01: is_global 이 NAT64 64:ff9b::/96 ·
# 사이트 로컬 fec0::/10 · IPv4 호환 ::a.b.c.d 를 통과시켰다) / IPv6: global unicast (2000::/3) only, minus 6to4 and Teredo, which embed IPv4
_V6_GLOBAL = ipaddress.ip_network("2000::/3")
_V6_EMBED = (ipaddress.ip_network("2002::/16"), ipaddress.ip_network("2001::/32"))
DEADLINE = 15.0   # 한 번 받기 전체 상한(초) — TIMEOUT 은 읽기 한 번마다라서 따로 둔다 / an overall cap per fetch; TIMEOUT is per read


def _public(ip: ipaddress._BaseAddress) -> bool:
    if ip.version == 6:
        mapped = ip.ipv4_mapped
        if mapped is not None:
            return mapped.is_global and not mapped.is_multicast
        return ip in _V6_GLOBAL and not any(ip in n for n in _V6_EMBED) and ip.is_global and not ip.is_multicast
    return ip.is_global and not ip.is_multicast


def vet(url: str) -> tuple[httpx.URL, str]:
    """주소를 검사해 (httpx.URL, 접속할 IP) 를 돌려준다. 접속은 이 IP 로만 한다(확인과 접속이 다른 이름 · 다른 답을 보지 않게).
    이름은 httpx 가 보낼 그대로(raw_host, 국제화 도메인은 punycode)로 찾는다 — 검토 2026-12-01: u.host 를 풀어 쓴 이름이 다른 IDNA 규칙으로
    다른 도메인을 가리켰다. 안 되면 BlockedUrl.
    Validate a URL and return (httpx.URL, the IP to connect to); the fetch connects to that IP only, so the check and the connection never
    see different names or answers. The name is resolved exactly as httpx sends it (raw_host, punycode for IDNs): review 2026-12-01 found
    the decoded u.host pointed elsewhere under another IDNA rule. BlockedUrl when refused."""
    raw = str(url or "").strip()
    if not raw or len(raw) > 2048:
        raise BlockedUrl("주소가 비었거나 너무 깁니다")
    try:
        u = httpx.URL(raw)
    except Exception:  # noqa: BLE001 — httpx.InvalidURL 등 / InvalidURL and friends
        raise BlockedUrl("주소 형식이 올바르지 않습니다")
    if u.scheme not in ("http", "https") or not u.raw_host:
        raise BlockedUrl("http:// 또는 https:// 주소만 열 수 있습니다")
    if u.userinfo:
        raise BlockedUrl("주소에 계정 정보를 넣을 수 없습니다")
    port = u.port if u.port is not None else (443 if u.scheme == "https" else 80)
    host = u.raw_host.decode("ascii", "replace")
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OverflowError):
        raise BlockedUrl(f"주소를 찾을 수 없습니다: {host}")
    if not infos:
        raise BlockedUrl(f"주소를 찾을 수 없습니다: {host}")
    ips = []
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not _public(ip):
            raise BlockedUrl("사내망 · 내부 주소는 열 수 없습니다")
        ips.append(str(ip))
    # 포트는 주소 확인 뒤에 — 사내망 주소면 포트와 관계없이 '사내망' 사유가 먼저다(화면이 브라우저로 바로 연다)
    # Ports after the address check: an intranet address reports the intranet reason first (the page then opens it directly)
    if port not in (80, 443):
        raise BlockedUrl("80 · 443 포트의 주소만 열 수 있습니다")
    return u, ips[0]


def check_url(url: str) -> httpx.URL:
    """vet 의 주소 부분만 / just the URL part of vet"""
    return vet(url)[0]


def fetch(url: str) -> tuple[httpx.Response, bytes, str]:
    """리다이렉트를 손으로 따라가며(매 번 검사) 받는다 → (마지막 응답, 본문 앞 2MB, 마지막 주소). 접속은 검사한 IP 로 하고
    Host 머리말 · TLS SNI 는 원래 이름을 쓴다(인증서 검사도 원래 이름). 환경 변수 프록시는 쓰지 않고, 전체 DEADLINE 초를 넘으면 멈춘다.
    Fetch following redirects by hand (each hop checked) → (last response, first 2 MB of the body, final URL). It connects to the vetted IP
    with the original name in the Host header and the TLS SNI (certificates are checked against that name), ignores proxy environment
    variables and stops past DEADLINE seconds overall."""
    t0 = time.monotonic()
    cur = url
    with httpx.Client(timeout=TIMEOUT, follow_redirects=False, trust_env=False,
                      headers={"User-Agent": UA, "Accept-Language": "ko,en;q=0.8"}) as client:
        for _ in range(MAX_REDIRECTS + 1):
            u, ip = vet(cur)
            cur = str(u)
            target = str(u.copy_with(host=ip))
            ext = {"sni_hostname": u.raw_host.decode("ascii")} if u.scheme == "https" else {}
            with client.stream("GET", target, headers={"Host": u.netloc.decode("ascii")}, extensions=ext) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    cur = urljoin(cur, r.headers["location"])
                    if time.monotonic() - t0 > DEADLINE:
                        raise httpx.ReadTimeout("deadline")
                    continue
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) >= MAX_BYTES or time.monotonic() - t0 > DEADLINE:
                        break
                return r, bytes(buf[:MAX_BYTES]), cur
    raise BlockedUrl("리다이렉트가 너무 많습니다")


def frame_verdict(headers: httpx.Headers, page_origin: str = "") -> tuple[bool, str]:
    """X-Frame-Options · CSP frame-ancestors 로 다른 사이트 안에 넣을 수 있는지 / can another site frame this page?"""
    xfo = (headers.get("x-frame-options") or "").strip().lower()
    if xfo and ("deny" in xfo or "sameorigin" in xfo or "allow-from" in xfo):
        return False, "x-frame-options"
    for csp in headers.get_list("content-security-policy"):
        for part in csp.split(";"):
            p = part.strip().lower()
            if not p.startswith("frame-ancestors"):
                continue
            srcs = p.split()[1:]
            if "*" in srcs:
                continue
            # 'none' · 'self' · 특정 출처만 → 우리 화면(다른 출처)은 못 넣는다 / 'none', 'self' or listed origins only → we cannot frame it
            return False, "frame-ancestors"
    return True, ""


class _TitleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in = False
        self.og: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in = True
        elif tag == "meta":
            a = {k.lower(): (v or "") for k, v in attrs}
            key = (a.get("property") or a.get("name") or "").lower()
            if key in ("og:title", "og:site_name", "author", "article:author", "og:description", "description"):
                self.og.setdefault(key, a.get("content", "").strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self._in = False

    def handle_data(self, data):
        if self._in and len(self.title) < 300:
            self.title += data


SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "form", "button", "select", "textarea", "nav", "footer",
        "header", "aside", "canvas", "video", "audio", "object", "embed"}
BLOCK = {"p": "p", "h1": "h", "h2": "h", "h3": "h", "h4": "h", "li": "li", "blockquote": "quote", "pre": "pre", "figcaption": "cap",
         "td": "cell", "th": "cell", "dd": "p", "dt": "p"}


class _Reader(HTMLParser):
    """본문 블록 뽑기 — 건너뛸 태그 안은 버리고, 블록 태그마다 글자를 모은다. 표는 행 단위로
    Extracts body blocks: text inside skipped tags is dropped, text is gathered per block tag, tables row by row"""

    def __init__(self, base: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.href = ""        # 지금 블록의 첫 링크 / the current block's first link
        self.blocks: list[dict] = []
        self.skip = 0
        self.stack: list[str] = []
        self.buf: list[str] = []
        self.kind = ""
        self.row: list[str] | None = None
        self.table: list[list[str]] | None = None
        self.in_article = 0
        self.article_blocks: list[dict] = []

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        href, self.href = self.href, ""
        if not text or not self.kind:
            return
        if self.kind == "cell":
            if self.row is not None:
                self.row.append(text[:200])
            return
        blk = {"type": self.kind, "text": text[:4000]}
        if href:
            blk["href"] = href
        self.blocks.append(blk)
        if self.in_article:
            self.article_blocks.append(blk)

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("article", "main"):
            self.in_article += 1
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        if tag in BLOCK:
            self._flush()
            self.kind = BLOCK[tag]
        elif tag == "br":
            self.buf.append(" ")
        elif tag == "a" and self.kind and not self.href:
            h = (dict(attrs).get("href") or "").strip()
            if h and not h.startswith("#"):
                full = urljoin(self.base, h) if self.base else h
                if re.match(r"^https?://", full, re.I) and len(full) <= 2048:
                    self.href = full

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in BLOCK:
            self._flush()
            self.kind = ""
        if tag == "tr" and self.table is not None and self.row is not None:
            if self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            rows = [r[:8] for r in self.table[:40] if r]
            if rows:
                blk = {"type": "table", "rows": rows}
                self.blocks.append(blk)
                if self.in_article:
                    self.article_blocks.append(blk)
            self.table = None
        if tag in ("article", "main"):
            self.in_article = max(0, self.in_article - 1)

    def handle_data(self, data):
        if self.skip or not self.kind:
            return
        self.buf.append(data)


def _decode(body: bytes, resp: httpx.Response) -> str:
    enc = resp.charset_encoding
    if not enc:
        m = re.search(rb"<meta[^>]+charset=[\"']?([A-Za-z0-9_\-]+)", body[:4096], re.I)
        enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    try:
        return body.decode(enc, errors="replace")
    except (LookupError, UnicodeError, ValueError):   # 모르는 · 이상한 charset(예: idna) / an unknown or odd charset (e.g. idna)
        return body.decode("utf-8", errors="replace")


def extract(html: str, base: str = "") -> dict:
    """제목 · 사이트 · 글쓴이 · 블록 / title, site, byline and blocks"""
    tp = _TitleParser()
    try:
        tp.feed(html[:200000])
    except Exception:  # noqa: BLE001 — 깨진 HTML 은 있는 만큼 / broken HTML: use what parsed
        pass
    rd = _Reader(base)
    try:
        rd.feed(html)
        rd.close()
    except Exception:  # noqa: BLE001
        pass
    blocks = rd.article_blocks if sum(len(b.get("text", "")) for b in rd.article_blocks) > 400 else rd.blocks
    # 짧은 조각(메뉴 · 버튼 글자) 정리, 같은 글 반복 제거 / drop short fragments (menus, button labels) and repeats
    out, seen, total = [], set(), 0
    for b in blocks:
        if b["type"] == "table":
            out.append(b)
            continue
        t = b["text"]
        if b["type"] in ("p", "li", "cap") and len(t) < 12:
            continue
        if t in seen:
            continue
        seen.add(t)
        out.append(b)
        total += len(t)
        if total > 60000 or len(out) > 400:
            break
    title = unescape(tp.og.get("og:title") or tp.title or "").strip()
    return {"title": re.sub(r"\s+", " ", title)[:300], "site": tp.og.get("og:site_name", "")[:120],
            "byline": (tp.og.get("author") or tp.og.get("article:author") or "")[:120],
            "description": (tp.og.get("og:description") or tp.og.get("description") or "")[:400], "blocks": out}


def _guarded(fn):
    try:
        return fn()
    except BlockedUrl as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except httpx.TimeoutException as e:
        raise HTTPException(status_code=504, detail="사이트가 제때 답하지 않습니다") from e
    except httpx.HTTPError as e:
        logger.info("browse fetch 실패: %s", type(e).__name__)
        raise HTTPException(status_code=502, detail="사이트에 연결하지 못했습니다") from e


@router.get("/probe")
def probe(url: str = Query(..., max_length=2048)) -> dict:
    def run() -> dict:
        resp, body, final = fetch(url)
        ok, reason = frame_verdict(resp.headers)
        ctype = (resp.headers.get("content-type") or "").lower()
        title = ""
        if "html" in ctype:
            tp = _TitleParser()
            try:
                tp.feed(_decode(body[:200000], resp))
            except Exception:  # noqa: BLE001
                pass
            title = re.sub(r"\s+", " ", unescape(tp.og.get("og:title") or tp.title or "")).strip()[:300]
        # 오류 응답이나 HTML 이 아닌 문서(PDF 등)는 iframe 으로 두면 브라우저가 알아서 보여 준다 / errors and non-HTML (PDF ...) go to the iframe as is
        return {"url": final, "status": resp.status_code, "frameable": ok, "reason": reason, "title": title,
                "html": "html" in ctype}
    return _guarded(run)


@router.get("/reader")
def reader(url: str = Query(..., max_length=2048)) -> dict:
    def run() -> dict:
        resp, body, final = fetch(url)
        ctype = (resp.headers.get("content-type") or "").lower()
        if "html" not in ctype:
            raise HTTPException(status_code=415, detail="웹 문서(HTML)가 아니라 읽기 보기를 만들 수 없습니다")
        data = extract(_decode(body, resp), final)
        data.update({"url": final, "status": resp.status_code, "host": httpx.URL(final).host})
        return data
    return _guarded(run)
