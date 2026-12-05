"""AI Agent 플랫폼 데모 · 기본 제공 에이전트 4개의 서버 도구(2026-12-05 사용자 결정: 기본 제공 에이전트를 각자 전문 화면이 있는 에이전트로).

플랫폼의 에이전트 실행 엔진(app/agent_platform_runtime.py)은 도구를 모의 실행한다. 기본 제공 에이전트 넷은 그 대신 이 모듈의 서버 도구를
실제로 부른다. 실행 엔진이 요청의 agent_id 로 기본 제공 에이전트를 run 모드로 부르면(에이전트 화면의 [실행] 단추 · 오른쪽 대화 · 홈
오케스트레이터의 중첩 호출) live_tools() 가 그 에이전트의 도구 코드마다 서버 도구를 붙인다. 명세(이름 · 쓰기 여부 · 매개변수)는 화면이
보낸 것이 아니라 여기 것을 쓰고, 쓰기 도구는 에이전트 설정과 상관없이 늘 확인 카드를 거친다.

  - 이메일 주문 자동화(email-order) = M코스메틱 이메일 에이전트 재사용: 도구 = 그 업무 자동화 MCP 도구(wa:agent_email:<도구>) 11개를
    app/mcmail_link.py(채팅과 같은 MCP 연결, 리소스 관리에서 고친 주소 · 인증 · 쓰지 않는 도구를 따른다)로 /mock/mcosmetic/mcp 에 부른다.
    전문 화면은 이미 있는 /email 을 임베드한다(이 모듈은 M코스메틱 파일을 고치지 않는다).
  - 웹 주문 자동화(web-order) = 플랫폼 시험용 예시 데이터(2026-12-03 접수 웹 주문 6건 · 가용 재고): 주문 점검(조회) · 판매 주문 등록(쓰기).
    등록하면 재고를 그만큼 잡고 판매 주문 번호를 매긴다(프로세스 메모리, 서버를 다시 켜면 처음 상태).
  - 영업 수요 예측(demand) = 플랫폼 시험용 예시 데이터(2026년 6~11월 품목별 월 판매량 · 계약 단가): 수요 전망(최근 6개월 선형 추세를 한 달
    늘림, 예상 매출 · 증감률 · 예측 오차 MAPE 를 모두 코드로 계산) · 출하 위험 주문(웹 주문 예시 데이터에서 납기 n일 안 · 재고 부족).
  - 개인 업무 관리(personal) = 우리 그룹웨어 일정 · 메일 데모 데이터(app/smart_seed.py, 그룹웨어 위젯 · @도구 조회와 같은 원천)를 읽는
    얇은 어댑터: 오늘 요약 · 일정 · 빈 시간 · 메일 목록 · 메일 읽기(조회), 일정 추가 · 메일 보내기(쓰기, 확인 뒤). 쓰기는 smart_seed 의
    calendar_add · mail_send 로 데모 데이터만 바꾼다(보낸 편지함에 남는 가상 발송). Teams 는 쓰지 않는다. 그룹웨어 기존 모듈은 고치지 않는다.
예시 데이터 도구(웹 주문 · 수요 예측)의 응답은 실행 엔진이 모의 응답처럼 '시험용 예시 응답 기준'으로 다루고(source example),
그룹웨어 · MCP 도구는 데모 시스템을 실제로 부른 것으로 다룬다(source live).

권한: 실행 엔진이 agent_id 로 부르면 저장소(app/agent_platform_store.py)의 기본 제공 기록에서 상태(활동 중)와 허용 사용자(역할의 예시 인물)를
서버가 다시 본다. agent-chat 은 막히면 403, 오케스트레이터는 그 에이전트만 서버 도구 없이 둔다(종전 모의).

The AI Agent platform demo's server tools for the four built-in agents (user decision 2026-12-05: each built-in agent gets its own
screen). The platform runtime mocks tools; the four built-ins call these server tools instead. When the runtime runs a built-in agent in
run mode with agent_id (the screen's run button, the agent chat, the home orchestrator's nested calls), live_tools() binds a server tool
to each of its tool codes; the specs (name, write flag, params) come from here, not from the page, and write tools always go through
a confirm card whatever the agent's setting.
  - email-order reuses the M Cosmetic Email Agent: its eleven work-automation MCP tools (wa:agent_email:<tool>) are called through
    app/mcmail_link.py (the chat's MCP link, honouring the URL, auth and disabled tools edited in Resource Management) at
    /mock/mcosmetic/mcp, and the screen embeds the existing /email page (no M Cosmetic file is changed).
  - web-order runs on platform test example data (six web orders received 2026-12-03 and available stock): an order check (read)
    and a sales order registration (write) that reserves the stock and numbers the order (process memory, reset on restart).
  - demand runs on platform test example data (monthly unit sales June to November 2026 and contract prices): a forecast (the
    six-month linear trend extended one month; revenue, change and the MAPE error all computed in code) and at-risk orders (due within
    n days with a shortage, from the web order example data).
  - personal is a thin adapter over our groupware calendar and mail demo data (app/smart_seed.py, the source of the groupware widgets
    and the @-tool reads): today's summary, events, free time, mail list and mail read; adding an event and sending mail are writes
    (after confirmation) through smart_seed's calendar_add and mail_send, so only demo data changes (a virtual send kept in Sent).
    No Teams. The groupware modules are not changed.
The example-data tools (web orders, demand) count as mock responses ('test example' wording, source example); the groupware and MCP
tools count as real calls to the demo systems (source live).
Permissions: with agent_id the server re-checks the built-in record in the store (app/agent_platform_store.py): status active and the
role's sample person among the allowed users. agent-chat answers 403; the orchestrator leaves that agent without server tools (mocked).

[계약 / Contract] GET /api/agent-platform/builtin-tools?acting_user_id= → {"tools": [...], "agents": {에이전트 id: [코드]}, "count": n}
  tools[] = {code, name, group, agent_id, builtin: true, write, kind(read|action), params, description, sample, sample_from, via(server|mcp),
             source: "builtin"} 실행 엔진 tools 모양(쓰지 않는 MCP 도구는 뺀다) / the runtime tool shape (disabled MCP tools left out)
  권한 / roles: 실행 사용자 이상(none = 403), 실행 사용자도 받는다(업무 자동화 API 목록 /api/agent-platform/tools 는 개발자 이상)
  runners and up (none 403); runners get it too, unlike the developer-only work-automation list
"""

from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable

from fastapi import APIRouter, HTTPException

from app import agent_platform_runtime as rt
from app import agent_platform_screen as screen
from app import agent_platform_store as store
from app import agent_platform_tools as tools_mod
from app import builtin_agents, catalog, kst, mcmail, mcmail_link, smart_seed, work_agents

logger = logging.getLogger(__name__)
router = APIRouter()

ACTIVE = "활동 중"
TOOL_FAILED = "도구를 실행하지 못했습니다. 잠시 뒤 다시 시도해 주세요."


class ToolInputError(ValueError):
    """도구 입력이 맞지 않는다(문구는 모델과 화면에 그대로) / a bad tool input (the message goes to the model and the screen as is)"""


@dataclass(frozen=True)
class ServerTool:
    """서버 도구 하나: 실행 엔진 명세(dict) + 실행 함수 + 응답 출처(live · example) + 결과 요약 이름
    one server tool: the runtime spec (dict), the run function, the response source (live or example) and the summary label"""
    spec: dict
    run: Callable[[dict], Any]
    source: str
    label: str


def _safe(fn: Callable[[dict], Any]) -> Callable[[dict], Any]:
    """입력 오류는 {"error": 문구}, 그 밖 예외는 짧은 실패 문구로 / input errors become {"error": message}, other failures a short line"""
    def run(args: dict) -> Any:
        try:
            return fn(dict(args or {}))
        except ToolInputError as exc:
            return {"error": str(exc)}
        except Exception as exc:  # noqa: BLE001 - 데모 도구 하나의 실패가 턴을 깨지 않게 / one demo tool never breaks the turn
            logger.warning("기본 제공 에이전트 서버 도구 실패 / built-in server tool failed: %s", type(exc).__name__)
            return {"error": TOOL_FAILED}
    return run


def _spec(code: str, name: str, write: bool, params: list[list[str]], description: str, group: str, agent_id: str) -> dict:
    return {"code": code, "name": name, "group": group, "agent_id": agent_id, "builtin": True, "write": write,
            "kind": "action" if write else "read", "params": params, "description": description, "sample": None, "sample_from": "",
            "via": "server", "source": "builtin"}


def _text(value: Any, cap: int, label: str, required: bool = False) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value if value is not None else "")).strip()
    if required and not text:
        raise ToolInputError(f"{label}을(를) 넣어 주세요.")
    if len(text) > cap:
        raise ToolInputError(f"{label}은(는) {cap}자까지 쓸 수 있습니다.")
    return text


def _int(value: Any, label: str, default: int, lo: int, hi: int) -> int:
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    try:
        n = int(float(str(value).replace(",", "").strip()))
    except ValueError:
        raise ToolInputError(f"{label}은(는) 숫자로 넣어 주세요.") from None
    if not lo <= n <= hi:
        raise ToolInputError(f"{label}은(는) {lo}~{hi} 사이로 넣어 주세요.")
    return n


def _half_up(x: float) -> int:
    """반올림(0.5 는 올림, 파이썬 round 의 짝수 맞춤 대신) / round half up (not Python's banker's rounding)"""
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


# ── 웹 주문 자동화 · 플랫폼 시험용 예시 데이터 / web orders on platform test example data ───────────────────────
WEB_AGENT = "web-order"
WEB_GROUP = "플랫폼 예시 데이터"
WEB_DATE = "2026-12-03"     # 예시 데이터의 기준일(플랫폼 데모의 오늘) / the example data's base date (the platform demo's today)
SKU_NAMES = {"DRAM-KIT": "DRAM 모듈 키트", "SSD-512": "SSD 512GB", "PROBE-01": "테스트 프로브", "SSD-EMPTY": "SSD 1TB",
             "NAND-BOARD": "NAND 평가 보드", "HBM-MOD": "HBM 모듈"}
STOCK = {"DRAM-KIT": 128, "SSD-512": 42, "PROBE-01": 50, "SSD-EMPTY": 0, "NAND-BOARD": 15, "HBM-MOD": 8}
# 고객사 이름은 모두 가상이다(플랫폼 화면의 예시와 같은 이름) / all customer names are fictional (the page's sample names)
WEB_ORDERS = (
    {"id": "WEB-1203-001", "customer": "다온전자", "received": "08:12", "dueDate": "2026-12-09", "items": (("DRAM-KIT", 30),)},
    {"id": "WEB-1203-002", "customer": "한성디바이스", "received": "08:47", "dueDate": "2026-12-10", "items": (("DRAM-KIT", 12), ("PROBE-01", 52))},
    {"id": "WEB-1203-003", "customer": "누리테크", "received": "09:30", "dueDate": "2026-12-12", "items": (("NAND-BOARD", 10), ("SSD-512", 8))},
    {"id": "WEB-1203-004", "customer": "미래정밀", "received": "10:05", "dueDate": "2026-12-07", "items": (("SSD-EMPTY", 5),)},
    {"id": "WEB-1203-005", "customer": "서진모듈", "received": "10:21", "dueDate": "2026-12-08", "items": (("SSD-512", 20),)},
    {"id": "WEB-1203-006", "customer": "다온전자", "received": "11:02", "dueDate": "2026-12-15", "items": (("HBM-MOD", 12),)},
)
SO_FIRST = 101
_WEB_LOCK = threading.Lock()
_WEB: dict = {}


def reset_examples() -> None:
    """예시 데이터(재고 · 등록한 판매 주문)를 처음으로(시험 · 서버 시작) / back to the initial example data (tests, server start)"""
    with _WEB_LOCK:
        _WEB.clear()
        _WEB.update(stock=dict(STOCK), registered={}, seq=SO_FIRST - 1)


reset_examples()


def _order(order_id: Any) -> dict:
    oid = str(order_id or "").strip().upper()
    found = next((o for o in WEB_ORDERS if o["id"] == oid), None)
    if found is None:
        known = ", ".join(o["id"] for o in WEB_ORDERS)
        raise ToolInputError(f"{oid or '(빈 값)'} 주문을 찾을 수 없습니다. 예시 데이터의 주문 번호: {known}")
    return found


def _order_view(o: dict) -> dict:
    """주문 하나: 품목마다 요청 · 가용 · 부족(등록한 주문은 이미 재고를 잡아 부족 0) / one order with per-item request, stock and shortage"""
    so = _WEB["registered"].get(o["id"], "")
    items = []
    for sku, qty in o["items"]:
        avail = _WEB["stock"].get(sku, 0)
        items.append({"sku": sku, "name": SKU_NAMES.get(sku, sku), "qty": qty, "available": avail,
                      "short": 0 if so else max(0, qty - avail)})
    short = sum(x["short"] for x in items)
    status = "등록 완료" if so else ("재고 부족" if short else "출하 가능")
    return {"id": o["id"], "customer": o["customer"], "received": o["received"], "dueDate": o["dueDate"], "status": status, "so": so,
            "items": items}


def web_order_list(args: dict) -> dict:
    """웹 주문 점검(조회): 한 건(orderId) 또는 전부 / the order check: one order or all of them"""
    with _WEB_LOCK:
        picked = [_order(args.get("orderId"))] if str(args.get("orderId") or "").strip() else list(WEB_ORDERS)
        orders = [_order_view(o) for o in picked]
    count = {"ready": 0, "short": 0, "registered": 0}
    for o in orders:
        count[{"출하 가능": "ready", "재고 부족": "short", "등록 완료": "registered"}[o["status"]]] += 1
    return {"date": WEB_DATE, "count": len(orders), "orders": orders, "summary": count}


def web_order_register(args: dict) -> dict:
    """판매 주문 등록(쓰기): 고객사 · 품목 · 수량은 주문서 그대로, 부족 · 이미 등록이면 하지 않는다
    register a sales order: customer, items and quantities come from the order; refused on a shortage or a repeat"""
    with _WEB_LOCK:
        o = _order(args.get("orderId"))
        so = _WEB["registered"].get(o["id"])
        if so:
            raise ToolInputError(f"{o['id']} 주문은 이미 판매 주문 {so}로 등록했습니다. 같은 주문 번호로는 한 번만 등록합니다.")
        view = _order_view(o)
        short = [f"{x['sku']} {x['short']}개 부족" for x in view["items"] if x["short"]]
        if short:
            raise ToolInputError(f"{o['id']} 주문은 부족 품목이 있어 등록하지 않았습니다 · " + ", ".join(short))
        _WEB["seq"] += 1
        so = f"SO-2026-1203-0{_WEB['seq']}"
        for sku, qty in o["items"]:
            _WEB["stock"][sku] = _WEB["stock"].get(sku, 0) - qty
        _WEB["registered"][o["id"]] = so
    return {"orderId": o["id"], "so": so, "customer": o["customer"], "status": "등록 완료",
            "lines": [{"sku": sku, "qty": qty} for sku, qty in o["items"]]}


# ── 영업 수요 예측 · 플랫폼 시험용 예시 데이터 / demand forecast on platform test example data ─────────────────────
DEMAND_AGENT = "demand"
SALES_MONTHS = ("2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11")
TARGET_MONTH = "2026-12"
METHOD = "최근 6개월 실적의 선형 추세(최소제곱)를 한 달 늘림"
# (품목, 계약 단가 원, 6~11월 판매 수량) 가상의 예시 / (sku, contract unit price in won, June to November units), fictional
SALES = (
    ("DRAM-KIT", 185_000, (96, 104, 99, 112, 118, 124)),
    ("SSD-512", 96_000, (210, 198, 225, 240, 236, 252)),
    ("PROBE-01", 42_000, (60, 72, 64, 70, 81, 78)),
    ("NAND-BOARD", 320_000, (12, 9, 14, 11, 15, 16)),
    ("HBM-MOD", 1_250_000, (4, 5, 5, 7, 6, 8)),
)


def _trend(values: tuple | list) -> int:
    """최소제곱 추세선(x = 1..n)을 다음 달(n + 1)로 늘린 값, 0 아래는 0 / the least-squares trend line extended one month, floored at 0"""
    n = len(values)
    mx, my = (n + 1) / 2, sum(values) / n
    sxx = sum((x - mx) ** 2 for x in range(1, n + 1))
    slope = sum((x - mx) * (y - my) for x, y in zip(range(1, n + 1), values)) / sxx if sxx else 0.0
    return max(0, _half_up(my + slope * (n + 1 - mx)))


def _pct(new: float, old: float) -> float:
    return round((new - old) / old * 100, 1) if old else 0.0


def _errors(history: tuple) -> list[float]:
    """순차 검증: 4~6번째 달을 그 앞 달들의 추세로 예측했을 때의 절대 백분율 오차 / backtest: absolute percentage errors of months 4 to 6"""
    return [abs(history[i] - _trend(history[:i])) / history[i] * 100 for i in range(3, len(history)) if history[i]]


def demand_forecast(args: dict) -> dict:
    """품목별 수요 전망(조회): 숫자는 모두 여기서 계산한다 / the per-item forecast; every number is computed here"""
    sku = str(args.get("sku") or "").strip().upper()
    rows = [r for r in SALES if not sku or r[0] == sku]
    if not rows:
        raise ToolInputError(f"{sku} 품목의 판매 실적이 없습니다. 예시 데이터의 품목: " + ", ".join(r[0] for r in SALES))
    products, errs = [], []
    for code, price, history in rows:
        fc = _trend(history)
        errs += _errors(history)
        products.append({"sku": code, "name": SKU_NAMES.get(code, code), "history": list(history), "forecast": fc, "price": price,
                         "revenue": fc * price, "last": history[-1], "change": _pct(fc, history[-1])})
    total_fc = sum(p["forecast"] for p in products)
    total_last = sum(p["last"] for p in products)
    return {"baseMonth": SALES_MONTHS[-1], "targetMonth": TARGET_MONTH, "months": list(SALES_MONTHS), "method": METHOD,
            "mape": round(sum(errs) / len(errs), 1) if errs else 0.0, "products": products,
            "total": {"forecast": total_fc, "revenue": sum(p["revenue"] for p in products), "last": total_last,
                      "change": _pct(total_fc, total_last)}}


def demand_risk(args: dict) -> dict:
    """출하 위험 주문(조회): 기준일부터 납기가 n일 안인데 가용 재고가 모자란 웹 주문(예시 데이터) / orders due within n days and short"""
    days = _int(args.get("days"), "기준 일수", 7, 1, 30)
    base = date.fromisoformat(WEB_DATE)
    rows = []
    with _WEB_LOCK:
        for o in WEB_ORDERS:
            left = (date.fromisoformat(o["dueDate"]) - base).days
            if left > days:
                continue
            for x in _order_view(o)["items"]:
                if x["short"]:
                    rows.append({"orderId": o["id"], "customer": o["customer"], "dueDate": o["dueDate"], "daysLeft": left, "sku": x["sku"],
                                 "qty": x["qty"], "available": x["available"], "short": x["short"]})
    rows.sort(key=lambda r: (r["daysLeft"], r["orderId"]))
    return {"baseDate": WEB_DATE, "days": days, "count": len(rows), "orders": rows}


# ── 개인 업무 관리 · 그룹웨어 일정 · 메일 데모 데이터(app/smart_seed.py 읽기 어댑터) / personal work over the groupware demo data ──
PERSONAL_AGENT = "personal"
GW_GROUP = "그룹웨어 데모"
GW_LABEL = "그룹웨어 데모 데이터"
_GW_LOCK = threading.Lock()
_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _day(value: Any, label: str) -> date:
    text = str(value or "").strip()
    if not text:
        return kst.today()
    try:
        d = date.fromisoformat(text[:10])
    except ValueError:
        raise ToolInputError(f"{label}은(는) 2026-12-05 처럼 YYYY-MM-DD 로 넣어 주세요.") from None
    off = (d - kst.today()).days
    if not -31 <= off <= 90:
        raise ToolInputError(f"{label}은(는) 오늘부터 31일 전 ~ 90일 뒤 사이로 넣어 주세요.")
    return d


def _off(d: date) -> int:
    return (d - kst.today()).days


def _hhmm(value: Any, label: str) -> str:
    m = _HHMM.match(str(value or "").strip())
    if not m:
        raise ToolInputError(f"{label}은(는) 15:00 처럼 HH:MM 으로 넣어 주세요.")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _event(e: dict) -> dict:
    """일정 한 건(이름만, 주소는 싣지 않는다). 온라인 회의 장소는 '온라인 회의'로(Teams 는 쓰지 않는다, 2026-12-05 사용자 결정)
    one event, names only (no addresses); online meeting places read '온라인 회의' (no Teams, user decision)"""
    online = bool(e["isOnlineMeeting"])
    place = "온라인 회의" if online and "Teams" in (e["location"] or "") else e["location"]
    return {"id": e["id"], "date": e["start"][:10], "time": e["timeRange"], "subject": e["subject"], "location": place,
            "online": online, "organizer": e["organizer"]["name"], "attendees": len(e["attendees"])}


def _mail(m: dict) -> dict:
    return {"id": m["id"], "from": m["from"]["name"], "subject": m["subject"], "when": m["when"], "unread": not m["isRead"],
            "important": m["importance"] == "high", "preview": m["bodyPreview"]}


def gw_today(args: dict) -> dict:
    """오늘 업무 요약(조회): 그날 일정 · 30분 이상 빈 시간 · 안 읽은 메일(건수는 코드로 센다) / one day's events, free time and unread mail"""
    d = _day(args.get("date"), "날짜")
    off = _off(d)
    with _GW_LOCK:
        events = [_event(e) for e in smart_seed.calendar_list(off, off, top=20)]
        free = [{"timeRange": s["timeRange"], "minutes": s["minutes"]} for s in smart_seed.calendar_free(off, 30)]
        unread = smart_seed.mail_list("inbox", unread_only=True, top=50)
    return {"date": d.isoformat(), "weekday": "월화수목금토일"[d.weekday()], "events": events, "free": free,
            "freeMinutes": sum(s["minutes"] for s in free),
            "mail": {"unread": len(unread), "important": sum(1 for m in unread if m["importance"] == "high"),
                     "items": [_mail(m) for m in unread[:8]]}}


def gw_calendar_list(args: dict) -> dict:
    """기간 일정(조회, 31일까지) / events in a range (up to 31 days)"""
    start = _day(args.get("from"), "시작 날짜")
    end = _day(args.get("to"), "끝 날짜") if str(args.get("to") or "").strip() else start
    if end < start:
        start, end = end, start
    if (end - start).days > 31:
        raise ToolInputError("일정은 31일 범위까지 조회할 수 있습니다.")
    with _GW_LOCK:
        rows = [_event(e) for e in smart_seed.calendar_list(_off(start), _off(end), top=60)]
    return {"from": start.isoformat(), "to": end.isoformat(), "count": len(rows), "events": rows}


def gw_calendar_free(args: dict) -> dict:
    """빈 시간 찾기(조회): 업무 시간 09:00~18:00, 점심 제외 / free time within 09:00 to 18:00, lunch excluded"""
    d = _day(args.get("date"), "날짜")
    minutes = _int(args.get("minutes"), "필요한 길이", 60, 15, 240)
    with _GW_LOCK:
        slots = smart_seed.calendar_free(_off(d), minutes)
    return {"date": d.isoformat(), "minutes": minutes, "slots": [{"timeRange": s["timeRange"], "minutes": s["minutes"]} for s in slots]}


def gw_mail_list(args: dict) -> dict:
    """메일 목록(조회) / the mail list"""
    folder = str(args.get("folder") or "inbox").strip().lower()
    if folder not in ("inbox", "sent"):
        raise ToolInputError("folder 는 inbox(받은 편지함) 또는 sent(보낸 편지함)입니다.")
    unread = args.get("unread_only") in (True, "true", "True", "1", 1)
    q = _text(args.get("q"), 40, "검색어") or None
    top = _int(args.get("top"), "가져올 개수", 10, 1, 20)
    with _GW_LOCK:
        rows = smart_seed.mail_list(folder, unread_only=unread, q=q, top=top)
    return {"folder": folder, "count": len(rows), "mails": [_mail(m) for m in rows]}


def gw_mail_read(args: dict) -> dict:
    """메일 한 건 읽기(조회) / read one mail"""
    mid = _text(args.get("id"), 20, "메일 ID", required=True)
    with _GW_LOCK:
        m = smart_seed.mail_get(mail_id=mid)
    if m is None:
        raise ToolInputError(f"{mid} 메일을 찾을 수 없습니다. 메일 목록의 id 를 넣어 주세요.")
    return {"id": m["id"], "from": m["from"]["name"], "to": [p["name"] for p in m["to"]], "cc": [p["name"] for p in m["cc"]],
            "subject": m["subject"], "when": m["when"], "important": m["importance"] == "high", "body": m["body"],
            "attachments": [a.get("name") if isinstance(a, dict) else str(a) for a in m["attachments"]]}


def gw_calendar_add(args: dict) -> dict:
    """일정 추가(쓰기, 확인 뒤): 그룹웨어 데모 일정에만 / add an event to the groupware demo calendar only"""
    subject = _text(args.get("subject"), 80, "일정 제목", required=True)
    d = _day(args.get("date"), "날짜")
    start, end = _hhmm(args.get("start"), "시작 시각"), _hhmm(args.get("end"), "끝 시각")
    if end <= start:
        raise ToolInputError("끝 시각은 시작 시각보다 뒤여야 합니다.")
    location = _text(args.get("location"), 60, "장소")
    people = [x.strip() for x in re.split(r"[,;\n]+", _text(args.get("attendees"), 200, "참석자")) if x.strip()][:10]
    with _GW_LOCK:
        row = smart_seed.calendar_add(subject, day=_off(d), start=start, end=end, loc=location, online=False, attendees=people)
    # 참석자는 넣은 사람만(데모 계정은 그룹웨어가 늘 더한다) / only the attendees given (the groupware always adds the demo account)
    return {"id": row["id"], "subject": row["subject"], "date": d.isoformat(), "time": row["timeRange"], "location": row["location"],
            "attendees": [p["name"] for p in row["attendees"] if p["name"] != smart_seed.DEMO_USER], "status": "추가함"}


def gw_mail_send(args: dict) -> dict:
    """메일 보내기(쓰기, 확인 뒤): 보낸 편지함에 남는 가상 발송 / a virtual send kept in Sent"""
    to = [x.strip() for x in re.split(r"[,;\n]+", _text(args.get("to"), 300, "받는 사람", required=True)) if x.strip()]
    if len(to) > 5:
        raise ToolInputError("받는 사람은 5명까지 넣을 수 있습니다.")
    subject = _text(args.get("subject"), 120, "제목", required=True)
    body = str(args.get("body") if args.get("body") is not None else "").strip()
    if not body:
        raise ToolInputError("본문을 넣어 주세요.")
    if len(body) > 4_000:
        raise ToolInputError("본문은 4,000자까지 쓸 수 있습니다.")
    with _GW_LOCK:
        row = smart_seed.mail_send(to, subject, body)
    return {"id": row["id"], "to": [p["name"] for p in row["to"]], "subject": row["subject"], "sentAt": row["when"],
            "folder": "보낸 편지함", "status": "보냄"}


# ── 이메일 주문 자동화 · M코스메틱 이메일 에이전트의 MCP 도구 / email orders through the M Cosmetic MCP tools ───────────
EMAIL_AGENT = "email-order"
EMAIL_WORK_AGENT = "agent_email"      # 업무 자동화의 기본 제공 에이전트 id / the work-automation built-in id
EMAIL_LABEL = "M코스메틱 MCP"
# 주문 메일 처리에 쓰는 도구만(실행 엔진 한도 16개 안) / only the tools for order mail (within the runtime's 16-tool cap)
EMAIL_TOOLS = ("get_work_status", "list_mails", "get_mail", "get_case", "search", "list_errors",
               "run_erp", "create_order", "update_entity", "draft_reply", "send_reply")


def email_code(name: str) -> str:
    """wa:agent_email:<도구>(업무 자동화 API 목록과 같은 코드) / the same code as the work-automation tool list"""
    return tools_mod._code(EMAIL_WORK_AGENT, name)  # noqa: SLF001 - 같은 플랫폼의 코드 규칙 / the platform's code rule


def _email_agent() -> dict | None:
    """리소스 관리에서 고친 값까지 반영한 M코스메틱 에이전트(없으면 None) / the M Cosmetic agent with Resource Management edits"""
    try:
        e = builtin_agents.effective(EMAIL_WORK_AGENT)
    except Exception:  # noqa: BLE001 - 표가 없거나 읽지 못하면 도구 없음 / no table or unreadable: no tools
        return None
    if not isinstance(e.get("config"), dict) or not e.get("method"):
        return None
    label = dict(catalog.WORK_AGENTS).get(EMAIL_WORK_AGENT, "M코스메틱 이메일 에이전트")
    return {"id": EMAIL_WORK_AGENT, "name": label, "method": e["method"], "enabled": True, "config": e["config"]}


def _email_run(name: str, schema: dict) -> Callable[[dict], Any]:
    """MCP 도구 한 번(채팅과 같은 연결). 객체 · 목록 입력은 JSON 글로 오므로 풀어서 보낸다
    one MCP call over the chat's link; object and list inputs arrive as JSON text and are parsed"""
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}

    def run(args: dict) -> Any:
        clean: dict = {}
        for k, v in args.items():
            kind = (props.get(k) or {}).get("type")
            if kind in ("object", "array") and isinstance(v, str):
                if not v.strip():
                    continue
                try:
                    v = json.loads(v)
                except ValueError:
                    raise ToolInputError(f"{k} 는 JSON {'객체' if kind == 'object' else '배열'} 글로 보내야 합니다.") from None
            clean[k] = v
        try:
            with mcmail_link.Session() as s:
                return s.call(name, clean)
        except mcmail.MailValidationError as exc:      # 도구 오류 · 쓰지 않는 도구(403) / tool errors and disabled tools
            return {"error": str(exc)}
        except mcmail_link.Unavailable as exc:        # 연결 실패(키는 가려진 문구) / unreachable (masked wording)
            return {"error": exc.user_message}
    return run


def email_tools() -> list[tuple[ServerTool, bool]]:
    """(서버 도구, 사용 중) 목록: 쓰지 않는 도구도 서버 도구로 두어(부르면 MCP 연결이 거절) 모의로 빠지지 않게 한다
    (server tool, enabled) pairs; disabled tools stay server tools (the MCP link refuses them) so they never fall back to a mock"""
    agent = _email_agent()
    if agent is None:
        return []
    extras = {t["name"]: {"title": t.get("title")} for t in agent["config"].get("tools") or [] if isinstance(t, dict) and t.get("name")}
    by_name = {t["name"]: t for t in work_agents.tools_of(agent)}
    out = []
    for name in EMAIL_TOOLS:
        tool = by_name.get(name)
        if tool is None:
            continue
        spec = tools_mod._spec(agent, tool, extras.get(name, {}), builtin=True)  # noqa: SLF001 - 같은 명세 변환 / the same conversion
        spec.update(agent_id=EMAIL_AGENT, builtin=True, source="builtin")
        out.append((ServerTool(spec=spec, run=_safe(_email_run(name, tool.get("input_schema") or {})), source="live", label=EMAIL_LABEL),
                    bool(tool.get("enabled", True))))
    return out


# ── 도구 목록 · 에이전트 연결 / the tool list and the agent binding ─────────────────────────────────────────────
def _static_tools() -> dict[str, ServerTool]:
    w, d, p = WEB_AGENT, DEMAND_AGENT, PERSONAL_AGENT
    ex = "플랫폼 예시 데이터"

    def make(code, name, write, params, desc, group, agent, fn, source, label):
        return code, ServerTool(spec=_spec(code, name, write, params, desc, group, agent), run=_safe(fn), source=source, label=label)
    rows = [
        make("web.order.list", "웹 주문 점검", False, [["orderId", "문자", "선택", "WEB-1203-002", "웹 주문 번호 (비우면 접수한 주문 전부)"]],
             "플랫폼 시험용 예시 데이터의 웹 주문(2026-12-03 접수 6건)을 품목별 요청 수량 · 가용 재고 · 부족 수량 · 등록 상태(출하 가능 · 재고 부족 · "
             "등록 완료)와 함께 돌려줍니다.", WEB_GROUP, w, web_order_list, "example", ex),
        make("web.order.register", "판매 주문 등록", True, [["orderId", "문자", "필수", "WEB-1203-005", "웹 주문 번호"]],
             "웹 주문 한 건을 판매 주문으로 등록합니다(예시 데이터). 고객사 · 품목 · 수량은 주문서에서 그대로 가져오고, 부족 품목이 있거나 이미 등록한 "
             "주문은 등록하지 않습니다. 쓰기 작업이라 사용자 확인 뒤 한 번만 실행합니다.", WEB_GROUP, w, web_order_register, "example", ex),
        make("demand.forecast", "품목별 수요 전망", False, [["sku", "문자", "선택", "DRAM-KIT", "품목 코드 (비우면 전체)"]],
             "2026년 6~11월 품목별 월 판매 수량(예시 데이터)으로 12월 판매 수량을 6개월 선형 추세(최소제곱)를 한 달 늘려 전망합니다. "
             "계약 단가 · 예상 매출 · 11월 대비 증감률 · 예측 오차(MAPE)와 합계도 코드로 계산해 돌려줍니다.", WEB_GROUP, d, demand_forecast, "example", ex),
        make("demand.risk", "출하 위험 주문", False, [["days", "숫자", "선택", "7", "납기까지 남은 일수 기준 (1~30, 기본 7)"]],
             "기준일(2026-12-03)부터 납기가 n일 안인데 가용 재고가 모자란 웹 주문을 품목별 부족 수량과 함께 돌려줍니다(예시 데이터).",
             WEB_GROUP, d, demand_risk, "example", ex),
        make("gw.today", "오늘 업무 요약", False, [["date", "날짜", "선택", "2026-12-05", "날짜 (비우면 오늘)"]],
             "그룹웨어 데모 일정 · 메일에서 그날 일정, 30분 이상 빈 시간, 안 읽은 메일 수 · 중요 메일 수와 안 읽은 메일 목록을 모아 돌려줍니다.",
             GW_GROUP, p, gw_today, "live", GW_LABEL),
        make("gw.calendar.list", "일정 조회", False, [["from", "날짜", "선택", "2026-12-05", "시작 날짜 (비우면 오늘)"],
                                                    ["to", "날짜", "선택", "2026-12-12", "끝 날짜 (비우면 시작 날짜, 31일 범위까지)"]],
             "그룹웨어 데모 일정에서 기간 안의 일정(시각 · 제목 · 장소 · 주최자 · 참석자 수)을 돌려줍니다.", GW_GROUP, p, gw_calendar_list, "live", GW_LABEL),
        make("gw.calendar.free", "빈 시간 찾기", False, [["date", "날짜", "선택", "2026-12-05", "날짜 (비우면 오늘)"],
                                                     ["minutes", "숫자", "선택", "60", "필요한 길이 (분, 15~240, 기본 60)"]],
             "업무 시간(09:00~18:00, 점심 12:00~13:00 제외) 안에서 일정이 없는 시간을 찾습니다.", GW_GROUP, p, gw_calendar_free, "live", GW_LABEL),
        make("gw.mail.list", "메일 목록", False, [["folder", "문자", "선택", "inbox", "inbox 받은 편지함 · sent 보낸 편지함"],
                                              ["unread_only", "참거짓", "선택", "true", "안 읽은 메일만"],
                                              ["q", "문자", "선택", "예산", "제목 · 본문 검색어"],
                                              ["top", "숫자", "선택", "10", "가져올 개수 (1~20)"]],
             "그룹웨어 데모 메일함의 메일(보낸 사람 · 제목 · 받은 시각 · 중요 · 안 읽음 · 미리 보기)을 돌려줍니다.", GW_GROUP, p, gw_mail_list, "live", GW_LABEL),
        make("gw.mail.read", "메일 읽기", False, [["id", "문자", "필수", "m1", "메일 ID (메일 목록의 id)"]],
             "그룹웨어 데모 메일 한 건의 본문 · 받는 사람 · 첨부 이름을 돌려줍니다.", GW_GROUP, p, gw_mail_read, "live", GW_LABEL),
        make("gw.calendar.add", "일정 추가", True, [["subject", "문자", "필수", "고객사 미팅", "일정 제목"],
                                                ["date", "날짜", "필수", "2026-12-05", "날짜"],
                                                ["start", "문자", "필수", "15:00", "시작 시각 (HH:MM)"],
                                                ["end", "문자", "필수", "15:30", "끝 시각 (HH:MM)"],
                                                ["location", "문자", "선택", "회의실 B", "장소"],
                                                ["attendees", "문자", "선택", "인사팀, 재무팀", "참석자 이름 (쉼표로 구분)"]],
             "그룹웨어 데모 일정에 새 일정을 추가합니다. 쓰기 작업이라 사용자 확인 뒤 한 번만 실행합니다.", GW_GROUP, p, gw_calendar_add, "live", GW_LABEL),
        make("gw.mail.send", "메일 보내기", True, [["to", "문자", "필수", "인사팀", "받는 사람 이름 또는 주소 (쉼표로 여러 명, 5명까지)"],
                                              ["subject", "문자", "필수", "보안 교육 참석 회신", "제목"],
                                              ["body", "문자", "필수", "목요일 보안 교육에 참석하겠습니다.", "본문"]],
             "그룹웨어 데모 메일함에서 메일을 보냅니다(보낸 편지함에 남는 가상 발송이라 실제 메일은 나가지 않습니다). 쓰기 작업이라 사용자 확인 뒤 한 번만 "
             "실행합니다.", GW_GROUP, p, gw_mail_send, "live", GW_LABEL),
    ]
    return dict(rows)


_STATIC = _static_tools()
# 기본 제공 에이전트 → 서버 도구 코드(에이전트 정의의 tools 와 같은 차례) / built-in agent → server tool codes (the definition's order)
AGENTS: dict[str, list[str]] = {
    EMAIL_AGENT: [email_code(n) for n in EMAIL_TOOLS],
    WEB_AGENT: ["web.order.list", "web.order.register"],
    DEMAND_AGENT: ["demand.forecast", "demand.risk"],
    PERSONAL_AGENT: ["gw.today", "gw.calendar.list", "gw.calendar.free", "gw.mail.list", "gw.mail.read", "gw.calendar.add", "gw.mail.send"],
}


def server_tools() -> dict[str, tuple[ServerTool, bool]]:
    """코드 → (서버 도구, 목록에 보일지). 이메일 도구는 부를 때마다 리소스 관리 설정을 읽는다
    code → (server tool, listed); the email tools re-read the Resource Management settings on every call"""
    out = {code: (t, True) for code, t in _STATIC.items()}
    for t, enabled in email_tools():
        out[t.spec["code"]] = (t, enabled)
    return out


def run_block(rec: dict, role: str) -> str:
    """기본 제공 에이전트를 이 역할이 실행할 수 없는 이유('' = 실행 가능, 화면 runBlock 과 같은 규칙)
    why this role may not run the built-in agent ('' = it may; the page's runBlock rule)"""
    name = str(rec.get("name") or rec.get("id") or "")
    if rec.get("status") != ACTIVE:
        return f"{name} 에이전트는 {rec.get('status') or '중지'} 상태라 실행할 수 없습니다."
    if store.ROLE_PEOPLE.get(role) not in (rec.get("allowed") or []):
        return f"{name} 에이전트의 실행 허용 사용자가 아닙니다. 고객사 관리자에게 실행 허용을 요청하세요."
    return ""


def live_tools(agent_id: str, role: str, mode: str = "run", strict: bool = True) -> dict[str, ServerTool]:
    """실행 엔진이 붙일 서버 도구(코드 → 서버 도구). 기본 제공 에이전트를 run 모드로 부를 때만, 그 에이전트 정의의 도구 가운데.
    실행할 수 없으면 strict 는 403, 아니면 빈 표(모의 그대로) / the server tools the runtime binds; built-ins in run mode only;
    a person who may not run it gets a 403 when strict, otherwise an empty map (mocked as before)"""
    if not agent_id or agent_id not in AGENTS or mode != "run":
        return {}
    rec = store.record(agent_id)
    if rec is None or not rec.get("builtin"):
        return {}
    why = run_block(rec, role)
    if why:
        if strict:
            raise HTTPException(403, why)
        return {}
    have = set(rec.get("tools") or [])
    pool = server_tools()
    return {code: pool[code][0] for code in AGENTS[agent_id] if code in have and code in pool}


def live_for(agents: list, role: str) -> dict[str, dict[str, ServerTool]]:
    """오케스트레이터용: 보낸 에이전트 가운데 기본 제공 것마다 서버 도구(실행할 수 없으면 비움) / per built-in agent for the orchestrator"""
    out = {}
    for a in agents:
        aid = getattr(a, "id", "")
        if aid in AGENTS:
            out[aid] = live_tools(aid, role, "run", strict=False)
    return out


@router.get("/api/agent-platform/builtin-tools")
def builtin_tools(acting_user_id: str = "") -> dict:
    """기본 제공 에이전트 4개의 도구 명세(맨 위 계약). 실행 사용자 이상, 쓰지 않는 MCP 도구는 뺀다
    the four built-in agents' tool specs (contract at the top); runners and up, disabled MCP tools left out"""
    actor = screen._actor(acting_user_id)  # noqa: SLF001 - 같은 플랫폼의 보기 사용자 규칙 / the platform's view-as rule
    if actor is None:
        raise HTTPException(422, screen.BAD_ACTOR)
    if screen.role_of(actor) not in rt.RUN_ROLES:
        raise HTTPException(403, rt.NO_PLATFORM)
    pool = server_tools()
    specs, agents = [], {}
    for aid, codes in AGENTS.items():
        agents[aid] = [c for c in codes if c in pool and pool[c][1]]
        specs += [dict(pool[c][0].spec) for c in agents[aid]]
    return {"tools": specs, "agents": agents, "count": len(specs)}
