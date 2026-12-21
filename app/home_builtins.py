"""기본 위젯 바꾸기(2026-12-07, 계약 = docs/widget-agent.md 18절) — 위젯 에이전트가 홈의 기본 위젯 8개를 사람마다 바꾼다.

사용자 결정(2026-12-07):
- 바꾸는 방법은 둘이다. (a) 설정: 그 위젯의 기능은 그대로 두고 정해 둔 항목만(아래 FIELDS) 바꾼다. (b) 통째로 바꾸기: 만든 위젯처럼
  정의 v2(데이터 + KPI 카드 · 차트 · 목록 · 글)로 다시 만든다 — 원래 기능(달력 넘기기 · 조직도 검색 …)은 되돌리기 전까지 사라진다.
  'AI 질문'(ask)은 홈의 입력창이라 설정만 된다(통째로 바꾸지 않는다).
- 바뀐 기본 위젯에는 카드 머리에 ↺(기본 위젯으로 되돌리기)가 늘 보인다. 누르면 확인 뒤 이 사람의 바꾼 것을 지운다.
- 사람마다만 바뀐다(만든 위젯처럼 owner = acting_user_id). 회사 전체 기본값은 없다.
저장 = home_builtin_overrides 표(app/home_widgets.init_home_widgets 가 만든다), 줄이 없거나 mode 'none'(되돌린 표식)이면 원래 기본
위젯이다. 설정은 기본값과 다른 것만 적는다(모두 기본값이면 원래대로 = 표식 줄 — ↺ 도 사라진다). 되돌려도 줄을 지우지 않는 까닭은 rev 가
줄지 않게 하려는 것이다(독립 검토 2026-12-07, ABA). 통째로 바꾼 정의는 만든 위젯과 같은 정규화 · 서명 규칙(home_widgets.normalize_spec ·
_trusted)을 거친다. 이 모듈은 DB 경로를 복사해 두지 않는다(db._conn 을 부를 때 쓴다).

Changing built-in widgets (2026-12-07; contract = docs/widget-agent.md section 18): the widget agent changes the home's eight
built-ins per person. User decisions of 2026-12-07: (a) settings change a fixed list of items (FIELDS below) and keep the widget's
own features; (b) a full replacement rebuilds the widget like a made one (a v2 definition: data plus KPI cards, a chart, a list or
text) and its own features (calendar navigation, org search, …) are gone until reset. 'AI ask' (ask) is the home's input box, so it
takes settings only. A changed built-in always shows a ↺ (restore the built-in) on its head; a click asks first and then removes
this person's change. Changes are per person only (owner = acting_user_id, like made widgets); there is no company-wide default.
Storage = the home_builtin_overrides table (created by app/home_widgets.init_home_widgets); no row, or a mode 'none' row (a reset
marker), means the original built-in. Settings keep non-default values only (all defaults mean the original, a marker row, and the ↺
goes with it). A reset keeps the row so the rev never drops (independent review 2026-12-07, an ABA). A replacing definition goes
through the made-widget normalization and signing rules (home_widgets.normalize_spec, _trusted). This module never copies the DB path
(it calls db._conn at call time).
"""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from app import db, kst, home_widgets as hw

MODES = ("settings", "replace")
NAMES = {b["key"]: b["name"] for b in hw.BUILTIN}

# ────────────────────────────────────────────────────────
# 설정 항목 / the settings schema
# ────────────────────────────────────────────────────────
# 강조 색 = 정해 둔 9색(카드 머리 위의 얇은 띠). 이름은 모델이 고르기 쉽게 한국어 뜻을 같이 둔다
# accent colours = a fixed set of nine (a thin band over the card head); Korean names help the model pick
PALETTE = {"blue": ("파랑", "#4450CE"), "sky": ("하늘색", "#2F80ED"), "teal": ("청록", "#0E9F8E"), "green": ("초록", "#1BA672"),
           "yellow": ("노랑", "#D99A1E"), "orange": ("주황", "#F06A2A"), "red": ("빨강", "#E35B62"), "violet": ("보라", "#7B5BD6"),
           "gray": ("회색", "#6B6D79")}
# 날씨 도시 = 좌표가 있는 국내 도시(좌표는 홈 파일 WX_CITIES 에 같은 차례로 — 화면이 Open-Meteo 를 부른다)
# weather cities = Korean cities with coordinates (the coordinates live in the home file's WX_CITIES in the same order; the screen calls Open-Meteo)
CITIES = ("서울", "부산", "인천", "대구", "대전", "광주", "울산", "세종", "수원", "춘천", "강릉", "청주", "전주", "포항", "창원", "제주")
CAL_FILTERS = {"all": "전체 일정", "teams": "Teams 회의", "offline": "대면 일정"}
TOK_ROWS = {"both": "내 사용량 + 팀 사용량", "mine": "내 사용량만", "team": "팀 사용량만"}
# 바로가기 = 지금 5개 + Microsoft 365 앱(공식 https 주소는 홈 파일 SC_TILES) + 직접 넣는 바로가기 하나
# shortcuts = today's five plus Microsoft 365 apps (official https URLs in the home file's SC_TILES) plus one custom tile
SC_TILES = {"mail": "Outlook 메일", "calendar": "Outlook 일정", "sharepoint": "SharePoint", "teams": "Teams", "todo": "Microsoft To Do",
            "onedrive": "OneDrive", "word": "Word", "excel": "Excel", "powerpoint": "PowerPoint", "onenote": "OneNote",
            "custom": "직접 넣은 바로가기"}
SC_DEFAULT = ("mail", "calendar", "sharepoint", "teams", "todo")
MAX_TILES = 9   # 3열 × 3줄 / three columns by three rows
# 조직도의 부서(잎) = 홈 파일 ORG 의 파트 이름 / the org chart's leaves = the part names of the home file's ORG
ORG_DEPTS = ("대표이사", "재무회계파트", "영업관리파트", "인사총무", "PMO파트", "기술운영파트", "AI 파트", "AI Agent 파트", "Front-End 파트")
EAP_COUNTS = {"pending": "결재 대기", "progress": "진행 중", "done": "완료", "rejected": "반려 문서"}
ASK_SCOPES = ("사내", "외부", "자동")
# 분야 칩 = 그룹웨어 · 지식 관리 · 데이터 분석 · 없음(업무 자동화는 따로 파는 상품이라 넣지 않는다)
# the field chip = groupware, knowledge, data analysis or none (task automation is a separate product and stays out)
ASK_FIELDS = {"groupware": "그룹웨어", "knowledge": "지식 관리", "data": "데이터 분석", "none": "없음"}

MAX_TITLE = 30
MAX_PLACEHOLDER = 40
MAX_TILE_NAME = 20
MAX_URL = 300

# 항목: type = text · enum · bool · int · tiles · set · url, label = 프롬프트 · 바뀐 점에 쓰는 이름 / type and the label used in prompts and notes
COMMON: dict[str, dict] = {
    "title": {"type": "text", "label": "제목", "max": MAX_TITLE},
    "accent": {"type": "enum", "label": "강조 색", "choices": {k: v[0] for k, v in PALETTE.items()}, "default": ""},
}
FIELDS: dict[str, dict[str, dict]] = {
    "wx": {"city": {"type": "enum", "label": "도시", "choices": {c: c for c in CITIES}, "default": "서울"}},
    "cal": {"filter": {"type": "enum", "label": "일정 목록", "choices": CAL_FILTERS, "default": "all"}},
    "tok": {"rows": {"type": "enum", "label": "보이는 줄", "choices": TOK_ROWS, "default": "both"},
            "limits": {"type": "bool", "label": "한도 표시", "default": True}},
    "ask": {"placeholder": {"type": "text", "label": "안내 문구", "max": MAX_PLACEHOLDER, "default": "어떤 업무를 도와드릴까요?"},
            "scope": {"type": "enum", "label": "검색 방식", "choices": {s: s for s in ASK_SCOPES}, "default": "사내"},
            "field": {"type": "enum", "label": "분야 칩", "choices": ASK_FIELDS, "default": "groupware"}},
    "sc": {"tiles": {"type": "tiles", "label": "바로가기 타일", "default": list(SC_DEFAULT)},
           "custom_name": {"type": "text", "label": "직접 넣은 바로가기 이름", "max": MAX_TILE_NAME, "default": ""},
           "custom_url": {"type": "url", "label": "직접 넣은 바로가기 주소", "default": ""}},
    "coll": {"limit": {"type": "int", "label": "보이는 컬렉션 수", "min": 1, "max": 12, "default": 0}},   # 0 = 모두 / all
    "org": {"dept": {"type": "enum", "label": "처음 여는 부서", "choices": {d: d for d in ORG_DEPTS}, "default": "재무회계파트"},
            "roman": {"type": "bool", "label": "영문 이름 표시", "default": True}},
    "eap": {"counts": {"type": "set", "label": "건수 칸", "choices": EAP_COUNTS, "default": list(EAP_COUNTS)},
            "docs": {"type": "int", "label": "결재할 문서 수", "min": 3, "max": 8, "default": 5}},
}
# 통째로 바꾸면 사라지는 기능(바꾸기 전 확인 카드에 보인다) / features that disappear when replaced (shown on the confirmation card)
FEATURES = {"wx": "실시간 날씨 · 도시 날씨", "cal": "달력 넘기기 · 날짜 고르기 · 일정 목록 고르기", "tok": "토큰 사용량과 한도 표시",
            "sc": "바로가기 타일", "coll": "컬렉션 열기 · 새 컬렉션 추가", "org": "조직도 검색 · 부서 고르기",
            "eap": "결재 건수 칸 · 결재할 문서 목록"}

ASK_NO_REPLACE = "AI 질문 위젯은 홈의 입력창이라 통째로 바꿀 수 없습니다. 안내 문구 · 검색 방식 · 분야 칩 같은 설정은 바꿀 수 있습니다"
NOT_BUILTIN = "기본 위젯이 아닙니다"
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


class BuiltinError(ValueError):
    """기본 위젯 바꾸기 오류(메시지 = 사용자 · 모델에 보일 문장) / a change error (the message is user- and model-facing)."""


class Conflict(Exception):
    """그 사이 다른 곳에서 바뀌었다(턴이 덮어쓰지 않는다) / changed elsewhere meanwhile (a turn never overwrites it)."""


def fields_of(key: str) -> dict[str, dict]:
    """그 기본 위젯의 설정 항목(공통 제목 · 강조 색 + 위젯별) / the built-in's settings: the common title and accent plus its own"""
    if key not in hw.BUILTIN_KEYS:
        raise BuiltinError(NOT_BUILTIN)
    title = {**COMMON["title"], "default": NAMES[key]}
    return {"title": title, "accent": COMMON["accent"], **FIELDS.get(key, {})}


def _choice(f: dict, value) -> str:
    """고를 수 있는 값 — id 또는 한국어 이름을 받는다 / an id or its Korean name"""
    text = str(value).strip() if isinstance(value, (str, int)) and not isinstance(value, bool) else ""
    for cid, label in f["choices"].items():
        if text.lower() == cid.lower() or text == label:
            return cid
    return ""


def _choices_text(f: dict) -> str:
    return ", ".join(cid if cid == label else f"{cid}({label})" for cid, label in f["choices"].items())


def _text(f: dict, name: str, value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise BuiltinError(f"{f['label']}은(는) 글자여야 합니다")
    text = re.sub(r"\s+", " ", _CTRL.sub(" ", value)).strip()
    if len(text) > f["max"]:
        raise BuiltinError(f"{f['label']}은(는) {f['max']}자까지 쓸 수 있습니다")
    return text


def check_url(value) -> str:
    """직접 넣는 바로가기 주소: https 만, 계정 정보 · 빈칸 없이, 300자까지 / a custom tile URL: https only, no credentials or spaces"""
    if not isinstance(value, str) or not value.strip():
        return ""
    url = value.strip()
    if len(url) > MAX_URL or _CTRL.search(url) or re.search(r"\s", url):
        raise BuiltinError("바로가기 주소가 올바르지 않습니다(https 주소, 300자까지)")
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        raise BuiltinError("바로가기 주소가 올바르지 않습니다(https 주소, 300자까지)") from None
    if parts.scheme.lower() != "https" or not host or "@" in parts.netloc or parts.username or parts.password:
        raise BuiltinError("바로가기 주소는 https:// 로 시작하는 주소만 쓸 수 있습니다")
    return url


def _value(f: dict, name: str, value):
    """항목 하나의 값 검사 → 정리한 값(틀리면 BuiltinError) / checks one value → the cleaned value (BuiltinError when wrong)"""
    kind = f["type"]
    if kind == "text":
        return _text(f, name, value)
    if kind == "url":
        return check_url(value)
    if kind == "enum":
        if value in (None, "") or (isinstance(value, str) and value.strip().lower() in ("기본", "기본값", "default", "none", "없음")
                                   and not _choice(f, value)):
            return f["default"]
        cid = _choice(f, value)
        if not cid:
            raise BuiltinError(f"{f['label']}에 쓸 수 없는 값입니다: {str(value)[:30]}. 고를 수 있는 값: {_choices_text(f)}")
        return cid
    if kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower() if isinstance(value, str) else ""
        if text in ("true", "on", "켜기", "켬", "보이기", "예"):
            return True
        if text in ("false", "off", "끄기", "끔", "숨기기", "아니오"):
            return False
        raise BuiltinError(f"{f['label']}은(는) 켜기(true) 또는 끄기(false)입니다")
    if kind == "int":
        n = None
        if isinstance(value, int) and not isinstance(value, bool):
            n = value
        elif isinstance(value, float) and value.is_integer():   # 모델은 정수를 3.0 처럼 줄 때가 있다 / models sometimes send 3.0
            n = int(value)
        elif isinstance(value, str) and re.fullmatch(r"\s*\d{1,3}\s*", value):
            n = int(value)
        if n == 0 and f["default"] == 0:
            return 0   # 0 = 기본(모두) / 0 = the default (all)
        if n is None or not f["min"] <= n <= f["max"]:
            raise BuiltinError(f"{f['label']}은(는) {f['min']}~{f['max']} 사이의 숫자입니다")
        return n
    if kind in ("tiles", "set"):
        items = value if isinstance(value, list) else [value] if isinstance(value, str) else None
        if items is None:
            raise BuiltinError(f"{f['label']}은(는) 목록이어야 합니다")
        choices = SC_TILES if kind == "tiles" else f["choices"]
        out: list[str] = []
        for it in items:
            cid = _choice({"choices": choices}, it)
            if not cid:
                raise BuiltinError(f"{f['label']}에 쓸 수 없는 값입니다: {str(it)[:30]}. 고를 수 있는 값: {_choices_text({'choices': choices})}")
            if cid not in out:
                out.append(cid)
        if kind == "set":   # 건수 칸은 늘 같은 차례 / count tiles keep the fixed order
            return [c for c in choices if c in out]
        if not 1 <= len(out) <= MAX_TILES:
            raise BuiltinError(f"바로가기 타일은 1~{MAX_TILES}개여야 합니다")
        return out
    raise BuiltinError(f"알 수 없는 설정입니다: {name}")


def _unknown(key: str, name) -> BuiltinError:
    return BuiltinError(f"'{str(name)[:30]}'은(는) {NAMES.get(key, key)} 위젯의 설정이 아닙니다. 바꿀 수 있는 설정: {', '.join(fields_of(key))}")


def _ordered(key: str, settings: dict) -> dict:
    """정해진 차례로(같은 설정은 늘 같은 JSON) / in schema order, so equal settings give equal JSON"""
    return {name: settings[name] for name in fields_of(key) if name in settings}


def _fix_tiles(out: dict, add=None, remove=None) -> None:
    """바로가기 타일 정리: 더하기 · 빼기, 직접 넣는 바로가기는 이름 · 주소가 둘 다 있을 때만, 기본 목록이면 적지 않는다
    tidies the shortcut tiles: adds and removals, a custom tile only with both a name and an address, nothing stored for the default list"""
    f = {"choices": SC_TILES}
    tiles = list(out.get("tiles") or SC_DEFAULT)
    for item in (add if isinstance(add, list) else [add] if add else []):
        cid = _choice(f, item)
        if not cid:
            raise BuiltinError(f"더할 수 없는 바로가기입니다: {str(item)[:30]}. 고를 수 있는 값: {_choices_text(f)}")
        if cid not in tiles:
            tiles.append(cid)
    removed = set()
    for item in (remove if isinstance(remove, list) else [remove] if remove else []):
        cid = _choice(f, item)
        removed.add(cid)
        tiles = [t for t in tiles if t != cid]
    if "custom" in removed:   # 직접 넣은 바로가기를 뺐다 = 이름 · 주소도 지운다 / removing the custom tile drops its name and address
        out.pop("custom_name", None)
        out.pop("custom_url", None)
    elif (out.get("custom_name") or out.get("custom_url")) and "custom" not in tiles:   # 이름 · 주소만 주면 타일도 더한다 / a name and address add the tile
        tiles.append("custom")
    if "custom" in tiles:
        if not out.get("custom_name") or not out.get("custom_url"):
            raise BuiltinError("직접 넣는 바로가기에는 이름과 https 주소가 둘 다 필요합니다")
    else:
        out.pop("custom_name", None)
        out.pop("custom_url", None)
    if not 1 <= len(tiles) <= MAX_TILES:
        raise BuiltinError(f"바로가기 타일은 1~{MAX_TILES}개여야 합니다")
    if tiles == list(SC_DEFAULT):
        out.pop("tiles", None)
    else:
        out["tiles"] = tiles


def value_text(key: str, name: str, value) -> str:
    """바뀐 점 · 프롬프트에 쓰는 값 글 / the value as text for notes and prompts"""
    f = fields_of(key)[name]
    if f["type"] == "enum":
        return f["choices"].get(value, "없음") if value else "없음"
    if f["type"] == "bool":
        return "켬" if value else "끔"
    if f["type"] == "int":
        return "모두" if value == 0 else str(value)
    if f["type"] in ("tiles", "set"):
        labels = SC_TILES if f["type"] == "tiles" else f["choices"]
        return " · ".join(labels.get(v, v) for v in value) if value else "없음"
    return f"'{value}'" if value else "없음"


def apply_changes(key: str, current: dict | None, changes: dict | None = None, reset=None, add_tiles=None, remove_tiles=None) -> tuple[dict, list[tuple[str, str]]]:
    """설정 바꾸기 → (새 설정, 바뀐 점 [(이름, 값 글)]). 모르는 항목 · 틀린 값은 BuiltinError(고를 수 있는 값을 알려 준다). 기본값이 된 항목은
    지운다(설정 = 기본값과 다른 것만). reset = 기본값으로 돌릴 항목들. add_tiles · remove_tiles = 바로가기 타일 더하기 · 빼기(바로가기만).
    Changes settings → (new settings, notes [(label, value text)]). Unknown items or wrong values raise BuiltinError naming the allowed
    values. Items back at their default are dropped (settings hold non-defaults only). reset = items to restore; add_tiles and
    remove_tiles add or remove shortcut tiles (shortcuts only)."""
    fields = fields_of(key)
    out = normalize_settings(key, current or {})
    notes: list[tuple[str, str]] = []
    names = reset if isinstance(reset, list) else [reset] if reset else []
    for name in names:
        if name not in fields:
            raise _unknown(key, name)
        out.pop(name, None)
        if name == "tiles":   # 기본 타일로 = 직접 넣은 바로가기도 뺀다 / default tiles drop the custom one too
            out.pop("custom_name", None)
            out.pop("custom_url", None)
        notes.append((fields[name]["label"], "기본값"))
    for name, value in (changes or {}).items():
        if name not in fields:
            raise _unknown(key, name)
        f = fields[name]
        v = _value(f, name, value)
        if v == f["default"] or (f["type"] in ("text", "url") and not v):
            out.pop(name, None)
        else:
            out[name] = v
        notes.append((f["label"], value_text(key, name, v if v != "" else f["default"])))
    if key == "sc":
        given = changes or {}
        if "tiles" in given and "custom" not in (out.get("tiles") or SC_DEFAULT) and not ({"custom_name", "custom_url"} & set(given)):
            out.pop("custom_name", None)   # 직접 넣은 바로가기가 빠진 전체 목록 = 그 타일을 뺀다 / a full list without the custom tile removes it
            out.pop("custom_url", None)
        before = list(out.get("tiles") or SC_DEFAULT)
        _fix_tiles(out, add_tiles, remove_tiles)
        after = list(out.get("tiles") or SC_DEFAULT)
        if after != before and not any(label == fields["tiles"]["label"] for label, _ in notes):
            # 더하기 · 빼기만 했으면 바뀐 타일만 말한다(전체 목록 대신) / for adds and removals only the changed tiles are named
            added = [SC_TILES[t] for t in after if t not in before]
            gone = [SC_TILES[t] for t in before if t not in after]
            text = " · ".join(([" · ".join(added) + " 더함"] if added else []) + ([" · ".join(gone) + " 뺌"] if gone else [])) or value_text(key, "tiles", after)
            notes.append((fields["tiles"]["label"], text))
    elif add_tiles or remove_tiles:
        raise BuiltinError("바로가기 타일은 바로가기 위젯에만 있습니다")
    return _ordered(key, out), notes


def normalize_settings(key: str, raw, strict: bool = False) -> dict:
    """저장된 · 보낸 설정 정리(기본값과 다른 것만, 정해진 차례). strict 이면 틀린 항목 · 값은 BuiltinError, 아니면 조용히 버린다.
    Cleans stored or sent settings (non-defaults, schema order); strict raises BuiltinError on a wrong item or value, otherwise it is dropped."""
    fields = fields_of(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        if strict:
            raise BuiltinError("설정 형식이 올바르지 않습니다")
        return {}
    out: dict = {}
    for name, value in raw.items():
        if name not in fields:
            if strict:
                raise _unknown(key, name)
            continue
        f = fields[name]
        try:
            v = _value(f, name, value)
        except BuiltinError:
            if strict:
                raise
            continue
        if v != f["default"] and not (f["type"] in ("text", "url") and not v):
            out[name] = v
    if key == "sc":
        try:
            _fix_tiles(out)
        except BuiltinError:
            if strict:
                raise
            # 이름 · 주소가 모자란 직접 넣은 바로가기는 뺀다 / a custom tile missing its name or address is dropped
            out.pop("custom_name", None)
            out.pop("custom_url", None)
            out["tiles"] = [t for t in out.get("tiles") or SC_DEFAULT if t != "custom"] or list(SC_DEFAULT)
            _fix_tiles(out)
    return _ordered(key, out)


def normalize_override(key: str, raw) -> dict | None:
    """바꾼 모습 {mode, settings, spec?} 정리(엄격, 되돌리기 · 변경 기록용). None = 원래 기본 위젯. 설정 모드인데 설정이 모두 기본값이면 None.
    통째로 바꾸기는 만든 위젯과 같은 정의 검사(내용이 있어야 한다), AI 질문은 통째로 바꿀 수 없다. 서명은 저장할 때 본다(put_override).
    Cleans a change {mode, settings, spec?} strictly (for restores and history). None = the original built-in; settings that are all
    defaults also give None. A replacement passes the made-widget definition check (it needs content); AI ask cannot be replaced.
    Signatures are checked on save (put_override)."""
    if key not in hw.BUILTIN_KEYS:
        raise BuiltinError(NOT_BUILTIN)
    if raw is None:
        return None
    if not isinstance(raw, dict) or raw.get("mode") not in MODES:
        raise BuiltinError("바꾼 모습의 형식이 올바르지 않습니다")
    settings = normalize_settings(key, raw.get("settings"), strict=True)
    if raw["mode"] == "replace":
        if key == "ask":
            raise BuiltinError(ASK_NO_REPLACE)
        return {"mode": "replace", "settings": settings, "spec": hw.normalize_spec(raw.get("spec"))}
    return {"mode": "settings", "settings": settings} if settings else None


# ────────────────────────────────────────────────────────
# 저장소 / store
# ────────────────────────────────────────────────────────

def _full(r) -> dict:
    """저장된 줄 → 전체 모습 {key, mode, settings, spec?, model?, rev, updated_at} / a stored row → the full change"""
    out = {"key": r["key"], "mode": r["mode"], "settings": hw._loads(r["settings"], {}), "rev": r["rev"], "updated_at": r["updated_at"]}  # noqa: SLF001
    if r["mode"] == "replace":
        out["spec"] = hw._loads(r["spec"], {})  # noqa: SLF001
        out["model"] = hw._loads(r["model"], {})  # noqa: SLF001
    return out


def read_override(owner, key: str) -> tuple[dict | None, int]:
    """(이 사람의 그 기본 위젯 바꾼 모습 또는 None, 지금 rev). 되돌린 뒤에는 줄이 mode 'none' 표식으로 남아 rev 가 계속 커진다(독립 검토 2026-12-07:
    줄을 지우면 rev 가 1 부터 다시 시작해 다른 창의 턴이 그 사이 변경을 덮었다 — ABA). 줄이 처음부터 없으면 rev 0.
    (this person's change of that built-in or None, the current rev). A reset keeps the row as a mode 'none' marker so the rev only grows
    (independent review: deleting the row restarted the rev at 1 and another window's turn overwrote the change made meanwhile, an ABA);
    no row at all gives rev 0."""
    if key not in hw.BUILTIN_KEYS:
        raise BuiltinError(NOT_BUILTIN)
    with db._conn() as conn:  # noqa: SLF001
        r = conn.execute("SELECT * FROM home_builtin_overrides WHERE owner = ? AND key = ?", (hw._own(owner), key)).fetchone()  # noqa: SLF001
    if r is None:
        return None, 0
    return (_full(r) if r["mode"] in MODES else None), r["rev"]


def get_override(owner, key: str) -> dict | None:
    """이 사람의 그 기본 위젯 바꾼 모습(없으면 None = 원래 기본 위젯) / this person's change of that built-in (None = original)"""
    return read_override(owner, key)[0]


_ANY = object()


def put_override(owner, key: str, change: dict | None, expect=_ANY) -> dict | None:
    """바꾼 모습 저장(change = normalize_override 의 결과, None = 원래대로) → 전체 모습(원래대로면 None). 통째로 바꾼 정의는 이 사람의 서명이
    맞는 SQL 만 남기고 표시 모델을 계산한다. expect = 읽은 rev(read_override, 0 = 줄이 없었다) — 다르면 Conflict(그 사이 ↺ · 다른 창이 바꿨다).
    원래대로는 줄을 지우지 않고 mode 'none' 표식으로 남긴다(rev 가 줄지 않게).
    Saves a change (normalize_override's result; None = back to the original) → the full change (None for the original). A replacing
    definition keeps only SQL signed for this person and gets its display model. expect = the rev read (read_override; 0 = no row); a
    different one raises Conflict (a ↺ or another window changed it meanwhile). The original keeps the row as a mode 'none' marker (the rev
    never drops)."""
    owner = hw._own(owner)  # noqa: SLF001
    if key not in hw.BUILTIN_KEYS:
        raise BuiltinError(NOT_BUILTIN)
    spec = model = None
    if change is not None:
        if change["mode"] == "replace":
            spec = dict(change["spec"])
            spec["origins"] = hw._trusted(owner, spec["origins"])  # noqa: SLF001
            model = hw.model_of(spec)
        elif not change["settings"]:
            change = None
    now = kst.now_iso()
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("BEGIN IMMEDIATE")   # 읽은 rev 확인과 쓰기를 한 번에 / check the rev and write at once
        r = conn.execute("SELECT mode, rev FROM home_builtin_overrides WHERE owner = ? AND key = ?", (owner, key)).fetchone()
        rev = r["rev"] if r is not None else 0
        if expect is not _ANY and rev != expect:
            raise Conflict()
        if change is None:
            if r is not None and r["mode"] in MODES:   # 원래대로 = 표식만 남긴다 / back to the original: only the marker stays
                conn.execute("UPDATE home_builtin_overrides SET mode = 'none', settings = '{}', spec = NULL, model = NULL, rev = ?, updated_at = ?"
                             " WHERE owner = ? AND key = ?", (rev + 1, now, owner, key))
        else:
            conn.execute("INSERT OR REPLACE INTO home_builtin_overrides(owner, key, mode, settings, spec, model, rev, updated_at)"
                         " VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                         (owner, key, change["mode"], hw._dumps(change["settings"]), hw._dumps(spec) if spec is not None else None,  # noqa: SLF001
                          hw._dumps(model) if model is not None else None, rev + 1, now))  # noqa: SLF001
    return get_override(owner, key) if change is not None else None


def reset_override(owner, key: str) -> dict | None:
    """되돌리기 = 이 사람의 바꾼 모습을 지운다(줄은 mode 'none' 표식으로, rev + 1) → 지운 전체 모습(없었으면 None)
    reset: removes this person's change (the row stays as a mode 'none' marker, rev + 1) → the removed change, or None"""
    owner = hw._own(owner)  # noqa: SLF001
    if key not in hw.BUILTIN_KEYS:
        raise BuiltinError(NOT_BUILTIN)
    with db._conn() as conn:  # noqa: SLF001
        conn.execute("BEGIN IMMEDIATE")
        r = conn.execute("SELECT * FROM home_builtin_overrides WHERE owner = ? AND key = ?", (owner, key)).fetchone()
        if r is None or r["mode"] not in MODES:
            return None
        conn.execute("UPDATE home_builtin_overrides SET mode = 'none', settings = '{}', spec = NULL, model = NULL, rev = ?, updated_at = ?"
                     " WHERE owner = ? AND key = ?", (r["rev"] + 1, kst.now_iso(), owner, key))
    return _full(r)


def store_refresh(owner, key: str, spec: dict, read: dict) -> dict | None:
    """통째로 바꾼 기본 위젯의 새로 가져온 내용 저장(rev · updated_at 은 그대로 — 사람이 바꾼 것이 아니다). 그 사이 바뀌었으면(rev · 정의가 다르면)
    쓰지 않고 None. 반환 = 새 모델. / stores refreshed content of a replaced built-in (rev and updated_at stay; no person changed it); None
    when it changed meanwhile (another rev or definition). Returns the new model."""
    clean = hw.normalize_spec(spec)
    model = hw.model_of(clean)
    with db._conn() as conn:  # noqa: SLF001
        cur = conn.execute("UPDATE home_builtin_overrides SET spec = ?, model = ? WHERE owner = ? AND key = ? AND mode = 'replace' AND rev = ? AND spec = ?",
                           (hw._dumps(clean), hw._dumps(model), hw._own(owner), key, read["rev"], hw._dumps(read["spec"])))  # noqa: SLF001
    return model if cur.rowcount else None


# ────────────────────────────────────────────────────────
# 위젯 에이전트용 글 · 도구 선언 / prompt text and the tool declaration for the widget agent
# ────────────────────────────────────────────────────────

def describe(key: str, settings: dict) -> str:
    """[설정 항목]: 항목마다 이름 · 지금 값 · 기본값 · 고를 수 있는 값 / each item with its current value, default and choices"""
    lines = []
    for name, f in fields_of(key).items():
        cur = settings.get(name, f.get("default", ""))
        now = value_text(key, name, cur) + (" (기본)" if name not in settings else "")
        if f["type"] == "enum":
            more = "고를 수 있는 값: " + _choices_text(f)
        elif f["type"] == "bool":
            more = "true 켬 · false 끔"
        elif f["type"] == "int":
            more = f"{f['min']}~{f['max']}" + (" (0 = 모두)" if f["default"] == 0 else "")
        elif f["type"] == "tiles":
            more = f"차례대로 1~{MAX_TILES}개 · 고를 수 있는 값: " + _choices_text({"choices": SC_TILES}) + " · custom 은 custom_name · custom_url 과 함께"
        elif f["type"] == "set":
            more = "0~4개 · 고를 수 있는 값: " + _choices_text(f)
        elif f["type"] == "url":
            more = "https:// 주소만"
        else:
            more = f"{f['max']}자까지 글" + (f", 기본 '{f['default']}'" if f.get("default") else "")
        lines.append(f"- {name} {f['label']}: 지금 {now} · {more}")
    return "\n".join(lines)


def _prop(key: str, name: str, f: dict) -> dict:
    """설정 항목 → 함수 선언의 인자 / a settings item → a function-declaration argument"""
    desc = f"{f['label']}"
    if f["type"] == "enum":
        return {"type": "STRING", "enum": list(f["choices"]), "description": desc + ": " + _choices_text(f)}
    if f["type"] == "bool":
        return {"type": "BOOLEAN", "description": desc + " (true 켬 · false 끔)"}
    if f["type"] == "int":
        return {"type": "INTEGER", "description": desc + f" ({f['min']}~{f['max']}" + (", 0 = 모두)" if f["default"] == 0 else ")")}
    if f["type"] == "tiles":
        return {"type": "ARRAY", "items": {"type": "STRING", "enum": list(SC_TILES)},
                "description": desc + " 전체 목록(차례대로). 하나만 더하거나 뺄 때는 add_tiles · remove_tiles 를 쓴다"}
    if f["type"] == "set":
        return {"type": "ARRAY", "items": {"type": "STRING", "enum": list(f["choices"])}, "description": desc + " 보일 칸 목록: " + _choices_text(f)}
    if f["type"] == "url":
        return {"type": "STRING", "description": desc + " (https:// 주소만, 사용자가 말한 주소 그대로)"}
    return {"type": "STRING", "description": desc + f" ({f['max']}자까지)"}


def settings_tool(key: str) -> dict:
    """그 기본 위젯의 set_builtin_settings 선언(항목 · 고를 수 있는 값이 위젯마다 다르다) / the per-widget set_builtin_settings declaration"""
    fields = fields_of(key)
    props = {name: _prop(key, name, f) for name, f in fields.items()}
    props["reset"] = {"type": "ARRAY", "items": {"type": "STRING", "enum": list(fields)}, "description": "기본값으로 돌릴 설정 이름들"}
    if key == "sc":
        props["add_tiles"] = {"type": "ARRAY", "items": {"type": "STRING", "enum": list(SC_TILES)}, "description": "더할 바로가기(끝에 붙는다)"}
        props["remove_tiles"] = {"type": "ARRAY", "items": {"type": "STRING", "enum": list(SC_TILES)}, "description": "뺄 바로가기"}
    return {"name": "set_builtin_settings",
            "description": (f"'{NAMES[key]}' 기본 위젯의 설정을 바꾼다(이 사용자의 홈에서만). 바꿀 항목만 준다. 위젯의 원래 기능은 그대로 남는다. "
                            "고를 수 있는 값만 쓰고, 사용자가 말하지 않은 항목은 바꾸지 않는다."),
            "parameters": {"type": "OBJECT", "properties": props}}


def slim(change: dict | None) -> dict | None:
    """대시보드 · 홈 캐시에 싣는 모양(정의 없이) / the shape for the dashboard and the home cache (no definition)"""
    if not change:
        return None
    out = {"mode": change["mode"], "settings": dict(change["settings"]), "updated_at": change.get("updated_at", "")}
    if change["mode"] == "replace":
        out["model"] = change.get("model") or hw.model_of(change["spec"])
    return out


def signature(change: dict | None) -> str:
    """바뀌었는지 견주는 글(모드 · 설정 · 정의) / text to compare changes by (mode, settings, definition)"""
    if not change:
        return ""
    return json.dumps([change["mode"], change.get("settings") or {}, change.get("spec") if change["mode"] == "replace" else None],
                      ensure_ascii=False, sort_keys=True, default=str)
