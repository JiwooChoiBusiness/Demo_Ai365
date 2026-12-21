# -*- coding: utf-8 -*-
"""기본 위젯 바꾸기(2026-12-07, docs/widget-agent.md 18절) — app/home_builtins(설정 검사 · 저장 · 사람마다) · 위젯 에이전트의 기본 위젯 턴 ·
/api/home/builtins · /api/home/agent/builtin/turn. 실제 LLM · 실제 DB 없음(격리 DB + 패치).

Changing built-in widgets (2026-12-07, docs/widget-agent.md section 18): app/home_builtins (settings checks, storage, per person), the widget
agent's built-in turn, /api/home/builtins and /api/home/agent/builtin/turn. No real LLM or real DB (isolated DB plus patches)."""
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from db_fixture import isolate_db
from app import db, home_builtins as hb, home_widgets as hw, home_widgets_api, widget_agent as wa, widget_data as wd

SNAP_CAL = {"source": "예시 데이터(Outlook 일정 연동 전)", "as_of": "2026-12-07",
            "data": {"오늘": "2026-12-07", "일정": {"2026-12-07": [{"시각": "10:00", "일정": "주간 업무 회의", "장소": "Teams"},
                                                          {"시각": "14:00", "일정": "경력 채용 면접", "장소": "회의실 A"}]}}}
FIVE = ["mail", "calendar", "sharepoint", "teams", "todo"]


def calls(*rounds):
    """llm.generate_calls 가짜: 라운드마다 {calls, text} / a fake llm.generate_calls: one {calls, text} per round"""
    it = iter(rounds)

    def fake(*a, **k):
        try:
            return next(it)
        except StopIteration:
            return {"calls": [], "text": ""}
    return fake


def call(name, **args):
    return {"calls": [{"name": name, "args": args}], "text": ""}


class SettingsTests(unittest.TestCase):
    """설정 항목 검사(정해 둔 것만, 고를 수 있는 값 안에서) / the settings whitelist"""

    def test_each_widget_takes_its_own_settings_and_defaults_drop_out(self):
        cases = [
            ("wx", {"city": "부산", "title": " 우리  날씨 ", "accent": "초록"}, {"title": "우리 날씨", "accent": "green", "city": "부산"}),
            ("cal", {"filter": "Teams 회의"}, {"filter": "teams"}),
            ("tok", {"rows": "team", "limits": False}, {"rows": "team", "limits": False}),
            ("ask", {"placeholder": "무엇이든 물어보세요", "scope": "외부", "field": "지식 관리"}, {"placeholder": "무엇이든 물어보세요", "scope": "외부", "field": "knowledge"}),
            ("coll", {"limit": "3"}, {"limit": 3}),
            ("org", {"dept": "AI 파트", "roman": "끄기"}, {"dept": "AI 파트", "roman": False}),
            ("eap", {"counts": ["rejected", "pending", "pending"], "docs": 8.0}, {"counts": ["pending", "rejected"], "docs": 8}),
        ]
        for key, changes, want in cases:
            got, notes = hb.apply_changes(key, {}, changes)
            self.assertEqual(got, want, key)
            self.assertTrue(notes, key)
        # 기본값으로 돌아가면 적지 않는다(모두 기본 = 빈 설정 → ↺ 가 사라진다) / back at the default is not stored (all defaults = empty → no ↺)
        self.assertEqual(hb.apply_changes("wx", {"city": "부산"}, {"city": "서울"})[0], {})
        self.assertEqual(hb.apply_changes("wx", {"title": "x"}, {"title": "오늘의 날씨"})[0], {})
        self.assertEqual(hb.apply_changes("wx", {"city": "부산", "accent": "red"}, reset=["city"])[0], {"accent": "red"})
        self.assertEqual(hb.apply_changes("coll", {"limit": 3}, {"limit": 0})[0], {})
        self.assertEqual(hb.apply_changes("wx", {"accent": "red"}, {"accent": "없음"})[0], {})

    def test_wrong_items_and_values_are_refused_with_the_allowed_values(self):
        for key, changes, why in [
            ("wx", {"city": "도쿄"}, "고를 수 있는 값"), ("cal", {"filter": "weekly"}, "고를 수 있는 값"), ("tok", {"rows": "all"}, "고를 수 있는 값"),
            ("coll", {"limit": 40}, "1~12"), ("eap", {"docs": 2}, "3~8"), ("eap", {"docs": True}, "3~8"), ("ask", {"placeholder": "가" * 41}, "40자"),
            ("wx", {"title": "가" * 31}, "30자"), ("org", {"dept": "없는 부서"}, "고를 수 있는 값"), ("ask", {"scope": "웹"}, "고를 수 있는 값"),
            ("wx", {"tiles": ["onedrive"]}, "설정이 아닙니다"), ("cal", {"zz": 1}, "바꿀 수 있는 설정"), ("org", {"roman": "maybe"}, "켜기"),
            ("sc", {"tiles": []}, "1~9"), ("sc", {"tiles": ["mail", "skype"]}, "고를 수 있는 값"),
        ]:
            with self.assertRaisesRegex(hb.BuiltinError, why, msg=f"{key} {changes}"):
                hb.apply_changes(key, {}, changes)
        with self.assertRaisesRegex(hb.BuiltinError, "바로가기 위젯에만"):
            hb.apply_changes("wx", {}, {}, add_tiles=["onedrive"])
        with self.assertRaisesRegex(hb.BuiltinError, "설정이 아닙니다"):
            hb.apply_changes("wx", {}, reset=["tiles"])
        with self.assertRaises(hb.BuiltinError):
            hb.fields_of("att")   # 2026-12-04 에 없앤 기본 위젯 / a built-in removed on 2026-12-04

    def test_shortcut_tiles_add_remove_and_one_https_custom_tile(self):
        got, notes = hb.apply_changes("sc", {}, add_tiles=["onedrive", "OneDrive", "word"], remove_tiles=["teams"])
        self.assertEqual(got, {"tiles": ["mail", "calendar", "sharepoint", "todo", "onedrive", "word"]})
        self.assertEqual(notes, [("바로가기 타일", "OneDrive · Word 더함 · Teams 뺌")])
        # 직접 넣는 바로가기: 이름 · 주소가 있으면 타일에 저절로 더해지고, https 만 · 계정 정보 · 빈칸 없이 / a custom tile: added on its own, https only
        got, _ = hb.apply_changes("sc", {}, {"custom_name": "사내 위키", "custom_url": "https://wiki.example.com/a?b=1"})
        self.assertEqual(got, {"tiles": FIVE + ["custom"], "custom_name": "사내 위키", "custom_url": "https://wiki.example.com/a?b=1"})
        for bad in ["http://wiki.example.com", "https://u:demo-561dbc9416@workspace.example", "https://wiki.example.com/a b", "javascript:alert(1)", "https://", "ftp://x.com",
                    "https://" + "a" * 300 + ".com"]:
            with self.assertRaises(hb.BuiltinError, msg=bad):
                hb.apply_changes("sc", {}, {"custom_name": "x", "custom_url": bad})
        with self.assertRaisesRegex(hb.BuiltinError, "이름과 https 주소"):
            hb.apply_changes("sc", {}, {"custom_name": "이름만"})
        with self.assertRaisesRegex(hb.BuiltinError, "이름과 https 주소"):
            hb.apply_changes("sc", {}, add_tiles=["custom"])
        # 직접 넣은 타일을 빼면 이름 · 주소도 지운다, 기본 다섯 개로 돌아오면 적지 않는다 / removing the custom tile drops its fields; the default five are not stored
        cur = {"tiles": FIVE + ["custom"], "custom_name": "위키", "custom_url": "https://w.example.com"}
        self.assertEqual(hb.apply_changes("sc", cur, remove_tiles=["custom"])[0], {})
        self.assertEqual(hb.apply_changes("sc", cur, reset=["tiles"])[0], {})
        self.assertEqual(hb.apply_changes("sc", cur, {"tiles": ["mail", "teams"]})[0], {"tiles": ["mail", "teams"]})   # 전체 목록에 없으면 빠진다 / absent from a full list
        self.assertEqual(hb.apply_changes("sc", cur, {"tiles": ["custom", "mail"]})[0]["tiles"], ["custom", "mail"])
        with self.assertRaisesRegex(hb.BuiltinError, "1~9"):
            hb.apply_changes("sc", {}, add_tiles=["onedrive", "word", "excel", "powerpoint", "onenote"])

    def test_stored_settings_read_leniently_and_strictly(self):
        raw = {"city": "도쿄", "title": "우리 날씨", "zz": 1, "accent": "red"}
        self.assertEqual(hb.normalize_settings("wx", raw), {"title": "우리 날씨", "accent": "red"})   # 틀린 것은 조용히 빠진다 / dropped quietly
        with self.assertRaises(hb.BuiltinError):
            hb.normalize_settings("wx", raw, strict=True)
        # 이름 · 주소가 모자란 직접 넣은 바로가기는 읽을 때 빠진다 / a custom tile missing its fields drops on read
        self.assertEqual(hb.normalize_settings("sc", {"tiles": ["mail", "custom"]}), {"tiles": ["mail"]})
        self.assertEqual(hb.normalize_settings("sc", {"tiles": ["custom"], "custom_name": "x"}), {})

    def test_overrides_ask_never_replaced_and_replacements_need_content(self):
        self.assertIsNone(hb.normalize_override("wx", None))
        self.assertIsNone(hb.normalize_override("wx", {"mode": "settings", "settings": {"city": "서울"}}))   # 모두 기본값 = 원래 / all defaults = the original
        self.assertEqual(hb.normalize_override("ask", {"mode": "settings", "settings": {"scope": "자동"}}), {"mode": "settings", "settings": {"scope": "자동"}})
        with self.assertRaisesRegex(hb.BuiltinError, "AI 질문 위젯은 홈의 입력창"):
            hb.normalize_override("ask", {"mode": "replace", "settings": {}, "spec": {"v": 2, "title": "x", "blocks": [{"type": "text", "text": "글"}]}})
        with self.assertRaises(hw.SpecError):
            hb.normalize_override("cal", {"mode": "replace", "settings": {}, "spec": {"v": 2, "title": "빈 위젯"}})
        for bad in [{"mode": "x"}, [], "settings", {"settings": {}}]:
            with self.assertRaises(hb.BuiltinError, msg=repr(bad)):
                hb.normalize_override("cal", bad)
        with self.assertRaises(hb.BuiltinError):
            hb.normalize_override("cw_12345678", {"mode": "settings", "settings": {}})

    def test_the_tool_declaration_is_per_widget(self):
        sc, wx, ask = hb.settings_tool("sc"), hb.settings_tool("wx"), hb.settings_tool("ask")
        self.assertEqual(set(sc["parameters"]["properties"]), {"title", "accent", "tiles", "custom_name", "custom_url", "reset", "add_tiles", "remove_tiles"})
        self.assertEqual(wx["parameters"]["properties"]["city"]["enum"], list(hb.CITIES))
        self.assertEqual(set(ask["parameters"]["properties"]), {"title", "accent", "placeholder", "scope", "field", "reset"})
        # 기본 위젯 턴의 도구: AI 질문에는 통째로 바꾸기가 없고, 통째로 바꾼 뒤에는 설정 대신 만든 위젯 도구 / AI ask has no replace; once replaced, made-widget tools replace settings
        names = lambda key, mode: [t["name"] for t in wa._builtin_tools(key, mode)]  # noqa: E731, SLF001
        self.assertEqual(names("ask", ""), ["answer_question", "set_builtin_settings"])
        self.assertEqual(names("cal", "")[:3], ["answer_question", "set_builtin_settings", "replace_builtin"])
        self.assertNotIn("set_builtin_settings", names("cal", "replace"))
        self.assertTrue({"update_chart", "add_kpi", "rename_widget", "set_insight", "fetch_data"} <= set(names("cal", "replace")))
        self.assertFalse({"ask_data", "request_connection"} & set(names("cal", "replace")))
        self.assertIn("도시: 지금 부산", hb.describe("wx", {"city": "부산"}))


class StoreTests(unittest.TestCase):
    """저장 · 사람마다 · 대시보드 · 대화 기록 / storage, per person, the dashboard and history"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        hw.init_home_widgets()
        hw.init_home_widgets()   # 멱등 / idempotent

    def test_per_owner_isolation_and_the_dashboard_payload(self):
        saved = hb.put_override("7", "sc", {"mode": "settings", "settings": {"tiles": FIVE + ["onedrive"]}})
        self.assertEqual((saved["mode"], saved["settings"], saved["rev"]), ("settings", {"tiles": FIVE + ["onedrive"]}, 1))
        self.assertIsNone(hb.get_override("8", "sc"))
        self.assertIsNone(hb.get_override("", "sc"))
        d7 = {w["key"]: w for w in hw.get_dashboard("7")["widgets"]}
        self.assertEqual(d7["sc"]["override"], {"mode": "settings", "settings": {"tiles": FIVE + ["onedrive"]}, "updated_at": saved["updated_at"]})
        self.assertNotIn("override", d7["cal"])
        self.assertTrue(all("override" not in w for w in hw.get_dashboard("8")["widgets"]))
        # 설정이 모두 기본값이 되면 줄이 지워진다 / all defaults removes the row
        self.assertIsNone(hb.put_override("7", "sc", None))
        self.assertIsNone(hb.get_override("7", "sc"))

    def test_replacing_signs_sql_per_owner_and_keeps_no_foreign_sql(self):
        spec = {"v": 2, "title": "결재 현황", "source": {"tool": "inline", "columns": ["부서", "건수"], "rows": [["인사팀", 3], ["개발팀", 5]]},
                "chart": {"type": "bar", "x": "부서", "y": [{"col": "건수", "agg": "sum"}]},
                "origins": [{"part": "source", "kind": "data", "query": "부서별 결재", "view": "chart", "sql": "SELECT 1", "sig": hw.sign_sql("7", "SELECT 1"),
                             "tables": ["t"], "refs": [], "fetched_at": "2026-12-07T10:00:00"}]}
        mine = hb.put_override("7", "eap", hb.normalize_override("eap", {"mode": "replace", "settings": {}, "spec": spec}))
        self.assertEqual(mine["spec"]["origins"][0]["sql"], "SELECT 1")
        self.assertEqual(mine["model"]["title"], "결재 현황")
        # 다른 사람의 서명은 이 사람에게 맞지 않는다 → SQL 을 버린다 / another person's signature fails here → the SQL is dropped
        other = hb.put_override("8", "eap", hb.normalize_override("eap", {"mode": "replace", "settings": {}, "spec": spec}))
        self.assertEqual(other["spec"]["origins"][0]["sql"], "")
        d = {w["key"]: w for w in hw.get_dashboard("7")["widgets"]}
        self.assertEqual((d["eap"]["override"]["mode"], d["eap"]["override"]["model"]["title"]), ("replace", "결재 현황"))
        self.assertNotIn("spec", d["eap"]["override"])   # 대시보드에는 정의를 싣지 않는다 / no definition on the dashboard
        # 되돌리기 = 지운 전체 모습을 돌려준다, 없으면 None / reset returns the full removed change, or None
        removed = hb.reset_override("7", "eap")
        self.assertEqual((removed["mode"], removed["spec"]["title"]), ("replace", "결재 현황"))
        self.assertIsNone(hb.reset_override("7", "eap"))
        self.assertEqual(hb.get_override("8", "eap")["mode"], "replace")   # 다른 사람은 그대로 / the other person keeps theirs

    def test_a_turn_never_overwrites_a_row_changed_meanwhile(self):
        first = hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "부산"}}, expect=0)
        self.assertEqual(first["rev"], 1)
        with self.assertRaises(hb.Conflict):
            hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "대구"}}, expect=0)
        self.assertEqual(hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "대구"}}, expect=1)["rev"], 2)
        hb.reset_override("7", "wx")
        with self.assertRaises(hb.Conflict):
            hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "광주"}}, expect=2)
        # 되돌린 뒤에도 rev 는 줄지 않는다(표식 줄) — 다른 창이 되돌리고 새로 바꾼 사이 앞 창의 턴이 덮지 못한다(ABA, 독립 검토)
        # the rev never drops after a reset (a marker row), so a window that read before another one reset and changed again cannot overwrite (ABA, review)
        self.assertEqual(hb.read_override("7", "wx"), (None, 3))
        hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "광주"}}, expect=3)    # 창 B / window B
        with self.assertRaises(hb.Conflict):
            hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "울산"}}, expect=1)   # 창 A 가 처음 읽은 rev / window A's old rev
        self.assertEqual(hb.get_override("7", "wx")["settings"], {"city": "광주"})
        self.assertTrue(all("override" not in w for w in hw.get_dashboard("8")["widgets"]))
        hb.reset_override("7", "wx")
        self.assertTrue(all("override" not in w for w in hw.get_dashboard("7")["widgets"]))   # 표식 줄은 대시보드에 없다 / markers never reach the dashboard
        self.assertIsNone(hb.reset_override("7", "wx"))   # 이미 원래 모습 / already the original
        self.assertEqual(hb.read_override("8", "wx"), (None, 0))

    def test_built_in_history_keeps_change_states(self):
        chat = {"v": 1, "msgs": [{"role": "user", "text": "부산으로"}],
                "hist": [{"id": "h1", "label": "opened:", "at": "t", "ov": None},
                         {"id": "h2", "label": "turn:x", "at": "t", "ov": {"mode": "settings", "settings": {"city": "부산", "zz": 1}}},
                         {"id": "h3", "label": "bad", "at": "t", "ov": {"mode": "settings", "settings": {"city": "도쿄"}}},
                         {"id": "h4", "label": "no ov", "at": "t", "widget": {"v": 2}},
                         {"id": "h5", "label": "turn:y", "at": "t", "ov": {"mode": "settings", "settings": {"city": "대구"}, "model": {"x": 1}, "rev": 4}}]}
        hw.save_chat("7", "wx", chat)
        got = hw.get_chat("7", "wx")["chat"]
        # 틀린 항목 · 값이 든 모습과 ov 가 없는 칸은 버리고(되돌릴 때 서버가 다시 검사한다), 원래 기본 위젯(None)과 맞는 모습은 남긴다(표시 모델 · rev 없이)
        # states with a wrong item or value and entries without ov drop (restores are re-checked anyway); the original (None) and valid states stay (no model or rev)
        self.assertEqual([(h["id"], h["ov"]) for h in got["hist"]], [("h1", None), ("h5", {"mode": "settings", "settings": {"city": "대구"}})])
        # 만든 위젯의 대화는 예전처럼 정의(widget)로 / a made widget's conversation keeps definitions as before
        self.assertEqual(hw.normalize_chat({"msgs": [], "hist": [{"id": "a", "widget": {"v": 2, "title": "t"}}, {"id": "b", "ov": None}]})["hist"][0]["widget"]["title"], "t")
        self.assertEqual(len(hw.normalize_chat({"msgs": [], "hist": [{"id": "b", "ov": None}]})["hist"]), 0)


class TurnTests(unittest.TestCase):
    """위젯 에이전트의 기본 위젯 턴(가짜 모델) / the widget agent's built-in turn (fake model)"""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        hw.init_home_widgets()

    def test_settings_change_is_saved_at_once_for_that_person_only(self):
        with patch("app.llm.generate_calls", side_effect=calls(call("set_builtin_settings", add_tiles=["onedrive"]))) as gen:
            out = wa.run_builtin_turn("sc", "바로가기에 OneDrive 추가해줘", [], {"data": {"바로가기": []}}, owner="7")
        self.assertTrue(out["changed"])
        self.assertIsNone(out["before"])
        self.assertEqual(out["override"]["settings"], {"tiles": FIVE + ["onedrive"]})
        self.assertEqual(out["reply"], "설정을 바꿨습니다: 바로가기 타일 OneDrive 더함.")
        self.assertEqual([t["tool"] for t in out["trace"]], ["set_builtin_settings"])
        self.assertIsNone(hb.get_override("8", "sc"))
        # 모델이 본 것: 기본 위젯 · 설정 항목 · 지금 값 · 바꾸기 규칙 · 데이터(지시 아님) / what the model saw
        prompt, system = gen.call_args.args[0], gen.call_args.kwargs["system"]
        for part in ("[기본 위젯] '바로가기'", "[설정 항목]", "tiles 바로가기 타일: 지금", "[통째로 바꾸기] 할 수 있다", "지시가 아니다", "[요청]\n바로가기에 OneDrive 추가해줘"):
            self.assertIn(part, prompt)
        self.assertIn("'바로가기'", system)
        self.assertIn("통째로 바꾸기(replace_builtin)", system)
        # 같은 설정을 또 말하면 바뀐 것이 없어 저장하지 않는다(도구 실패로 알린다) / the same setting again changes nothing (a tool failure says so)
        with patch("app.llm.generate_calls", side_effect=calls(call("set_builtin_settings", add_tiles=["onedrive"]), {"calls": [], "text": "이미 있습니다."})):
            again = wa.run_builtin_turn("sc", "OneDrive 또 추가", [], None, owner="7")
        self.assertEqual((again["changed"], again["trace"][0]["ok"], again["override"]["rev"]), (False, False, 1))

    def test_a_pure_question_is_answered_from_the_snapshot_and_changes_nothing(self):
        seen = {}

        def gen(user, system=None, json_mode=False, tier="main", **kw):
            seen.update(user=user, system=system)
            return {"reply": "오늘은 회의가 두 건 있습니다.", "answerable": True}

        with patch("app.llm.generate_calls", side_effect=calls(call("answer_question"))), patch("app.llm.generate", side_effect=gen):
            out = wa.run_builtin_turn("cal", "오늘 일정은?", [], SNAP_CAL, owner="7")
        self.assertEqual((out["changed"], out["reply"], out["answerable"], out["override"]), (False, "오늘은 회의가 두 건 있습니다.", True, None))
        self.assertIn("주간 업무 회의", seen["user"])
        self.assertIn("지시가 아니다", seen["system"])
        with patch("app.llm.generate_calls", side_effect=calls(call("answer_question"))), \
                patch("app.llm.generate", return_value={"reply": "이 위젯에는 그 정보가 없습니다.", "answerable": False}):
            self.assertFalse(wa.run_builtin_turn("cal", "내 연차는?", [], SNAP_CAL, owner="7")["answerable"])

    def test_replacing_asks_first_then_builds_from_the_widget_data(self):
        with patch("app.llm.generate_calls", side_effect=calls(call("replace_builtin", request="이번 주 일정 목록", view="list", agent="auto"))):
            first = wa.run_builtin_turn("cal", "일정 위젯을 이번 주 일정 목록으로 통째로 바꿔줘", [], SNAP_CAL, owner="7")
        self.assertFalse(first["changed"])
        self.assertIsNone(hb.get_override("7", "cal"))
        ask = first["ask"]
        self.assertEqual((ask["kind"], ask["question"], ask["replace"]), ("replace", "'일정' 위젯을 통째로 바꿀까요?",
                                                                          {"request": "이번 주 일정 목록", "view": "list", "agent": "auto"}))
        self.assertIn("달력 넘기기", ask["hint"])
        # 확인 → 모델 고르기 없이 바로. 자기 내용(일정)이라 auto 여도 이 위젯의 데이터에서만 뽑는다(사내 DB 로 가지 않는다)
        # confirmed → at once, without a tool-picking call; own content (events) comes from the widget data even with auto (never the company DB)
        items = {"items": [{"title": "주간 업무 회의", "sub": "12/07 10:00 · Teams"}], "numbers": [], "table": {}, "text": ""}
        with patch("app.llm.generate_calls", side_effect=AssertionError("no tool pick")), patch("app.llm.generate", return_value=items) as gen, \
                patch.object(wd, "fetch", side_effect=AssertionError("no pipeline")):
            out = wa.run_builtin_turn("cal", "", [], SNAP_CAL, owner="7", replace=ask["replace"])
        self.assertTrue(out["changed"])
        self.assertIn("주간 업무 회의", gen.call_args.args[0])   # 뽑기의 자료 = 스냅숏 / the extraction material = the snapshot
        ov = out["override"]
        self.assertEqual((ov["mode"], ov["model"]["title"], ov["model"]["blocks"][0]["items"][0]["title"], ov["spec"]["origins"]), ("replace", "이번 주 일정 목록", "주간 업무 회의", []))
        self.assertEqual(out["reply"], "'일정' 위젯을 통째로 바꿨습니다. 원래 위젯으로 돌아가려면 카드의 ↺ 를 누르세요.")
        # 통째로 바꾼 뒤: 설정 대신 만든 위젯 도구(이름 바꾸기), 다시 통째로 바꿀 때는 묻지 않는다 / afterwards the made-widget tools work and a new replacement asks nothing
        with patch("app.llm.generate_calls", side_effect=calls(call("rename_widget", title="이번 주"), {"calls": [], "text": "바꿨습니다."})):
            renamed = wa.run_builtin_turn("cal", "제목을 이번 주로", [], SNAP_CAL, owner="7")
        self.assertEqual((renamed["changed"], renamed["override"]["model"]["title"], renamed["before"]["model"]["title"]), (True, "이번 주", "이번 주 일정 목록"))
        with patch("app.llm.generate_calls", side_effect=calls(call("set_builtin_settings", title="x"), {"calls": [], "text": ""})):
            blocked = wa.run_builtin_turn("cal", "제목 바꿔", [], SNAP_CAL, owner="7")
        self.assertEqual((blocked["changed"], blocked["trace"][0]["ok"]), (False, False))
        self.assertIn("통째로 바꾼 위젯이라 설정은 쓰지 않습니다", blocked["trace"][0]["detail"])
        # 내용을 다 지우는 도구는 실패로 되돌린다(통째로 바꾼 위젯은 늘 내용이 있다) / a tool emptying it fails and rolls back
        with patch("app.llm.generate_calls", side_effect=calls(call("remove_kpi", label="없음"), {"calls": [], "text": ""})):
            wa.run_builtin_turn("cal", "다 지워", [], SNAP_CAL, owner="7")
        self.assertEqual(hb.get_override("7", "cal")["model"]["title"], "이번 주")

    def test_other_content_goes_through_the_pipeline_with_signed_sql(self):
        hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "부산"}})   # 설정은 통째로 바꿔도 남는다 / settings survive a replacement
        plan = {"sources": ["data"], "view": "chart", "title": "지점별 매출", "query": "지점별 매출", "labels": []}
        out = {"plan": plan, "origin": "data", "result": {"ok": True, "kind": "table", "table": {"columns": ["지점", "매출"], "rows": [["강남", 10], ["광주", 7]]},
                                                          "sql": "SELECT 지점, 매출 FROM t", "tables": ["t"], "refs": []},
               "tried": {}, "fetched_at": "2026-12-07T10:00:00", "needs": []}
        with patch.object(wd, "fetch", return_value=out):
            got = wa.run_builtin_turn("wx", "", [], None, owner="7", replace={"request": "지점별 매출 차트", "view": "chart", "agent": "auto"})
        ov = got["override"]
        self.assertEqual((ov["mode"], ov["settings"], ov["model"]["chart"]["type"]), ("replace", {"city": "부산"}, "bar"))
        o = ov["spec"]["origins"][0]
        self.assertEqual((o["kind"], o["sql"], o["sig"] == hw.sign_sql("7", o["sql"])), ("data", "SELECT 지점, 매출 FROM t", True))
        # 하위 에이전트가 연결을 돌려주면 바꾸지 않고 그 카드로 / a sub-agent's connection need ends with its card and changes nothing
        need = {"plan": plan, "origin": None, "result": None, "tried": {"api": "x"}, "fetched_at": "t", "needs": [{"kind": "connect", "name": "ERP", "ref": "", "why": "연결 없음"}]}
        with patch.object(wd, "fetch", return_value=need):
            held = wa.run_builtin_turn("tok", "", [], None, owner="7", replace={"request": "ERP 매출", "view": "kpi", "agent": "api"})
        self.assertEqual((held["changed"], held["ask"]["kind"], hb.get_override("7", "tok")), (False, "connect", None))

    def test_ai_ask_is_never_replaced(self):
        with self.assertRaisesRegex(wa.AskError, "AI 질문 위젯은 홈의 입력창"):
            wa.run_builtin_turn("ask", "", [], None, owner="7", replace={"request": "환율"})
        with patch("app.llm.generate_calls", side_effect=calls(call("replace_builtin", request="환율 카드"), {"calls": [], "text": "통째로 바꿀 수 없습니다."})) as gen:
            out = wa.run_builtin_turn("ask", "AI 질문을 통째로 다른 걸로 바꿔줘", [], None, owner="7")
        self.assertEqual((out["changed"], out["trace"][0]["ok"], out["reply"]), (False, False, "통째로 바꿀 수 없습니다."))
        self.assertNotIn("replace_builtin", [t["name"] for t in gen.call_args.kwargs["tools"]])   # 도구도 주지 않는다 / not even offered
        self.assertIn("[통째로 바꾸기] 할 수 없다", gen.call_args.args[0])

    def test_a_reset_during_the_turn_is_never_overwritten(self):
        def pick(*a, **k):
            hb.reset_override("7", "wx")   # 턴 도중 ↺ / a ↺ during the turn
            return call("set_builtin_settings", city="대구")

        hb.put_override("7", "wx", {"mode": "settings", "settings": {"city": "부산"}})
        with patch("app.llm.generate_calls", side_effect=pick):
            out = wa.run_builtin_turn("wx", "대구로", [], None, owner="7")
        self.assertEqual((out["changed"], out["reply"], out["override"]), (False, wa.CONFLICT, None))
        self.assertIsNone(hb.get_override("7", "wx"))
        # 충돌과 확인 카드가 함께여도 충돌 안내가 남는다 / the conflict notice survives a confirmation card in the same turn
        hb.put_override("7", "cal", {"mode": "settings", "settings": {"filter": "teams"}})

        def both(*a, **k):
            hb.reset_override("7", "cal")
            return {"calls": [{"name": "set_builtin_settings", "args": {"filter": "offline"}}, {"name": "replace_builtin", "args": {"request": "목록"}}], "text": ""}
        with patch("app.llm.generate_calls", side_effect=both):
            out = wa.run_builtin_turn("cal", "대면만 보이고 통째로도 바꿔", [], SNAP_CAL, owner="7")
        self.assertEqual((out["reply"], out["ask"]["kind"], out["changed"]), (wa.CONFLICT, "replace", False))

    def test_an_unchanged_turn_returns_the_state_now(self):
        """바뀌지 않은 턴은 턴 시작 때 읽은 것이 아니라 지금 서버의 모습을 돌려준다(그 사이 ↺) / an unchanged turn returns the state now"""
        hb.put_override("7", "cal", {"mode": "settings", "settings": {"filter": "teams"}})

        def gen(*a, **k):
            hb.reset_override("7", "cal")
            return call("answer_question")
        with patch("app.llm.generate_calls", side_effect=gen), patch("app.llm.generate", return_value={"reply": "두 건입니다.", "answerable": True}):
            out = wa.run_builtin_turn("cal", "오늘 회의는?", [], SNAP_CAL, owner="7")
        self.assertEqual((out["changed"], out["override"], out["before"]["settings"]), (False, None, {"filter": "teams"}))

    def test_a_stop_saves_nothing(self):
        """멈추면(화면이 스트림을 끊으면) 확인한 바꾸기도 · 도구 뒤의 설정도 저장하지 않는다 / a stop saves neither a confirmed replacement nor settings"""
        flag = {"stop": False}

        def extract(*a, **k):
            flag["stop"] = True   # 뽑는 사이 멈추기 / stop pressed while extracting
            return {"kind": "items", "items": [{"title": "주간 업무 회의", "sub": "", "url": ""}]}
        with patch.object(wd, "extract", side_effect=extract):
            with self.assertRaises(wd.Cancelled):
                wa.run_builtin_turn("cal", "", [], SNAP_CAL, owner="7", replace={"request": "이번 주 일정", "agent": "widget"}, cancel=lambda: flag["stop"])
        self.assertIsNone(hb.get_override("7", "cal"))
        flag["stop"] = False

        def pick(*a, **k):
            flag["stop"] = True
            return call("set_builtin_settings", city="부산")
        with patch("app.llm.generate_calls", side_effect=pick):
            with self.assertRaises(wd.Cancelled):
                wa.run_builtin_turn("wx", "부산으로", [], None, owner="7", cancel=lambda: flag["stop"])
        self.assertIsNone(hb.get_override("7", "wx"))

    def test_a_failed_answer_after_a_saved_change_still_reports_it(self):
        """바꾸고 묻는 턴에서 답만 실패하면 저장한 변경은 알린다(503 으로 숨기지 않는다) / a saved change is still reported when only the answer fails"""
        two = {"calls": [{"name": "set_builtin_settings", "args": {"rows": "team"}}, {"name": "answer_question", "args": {}}], "text": ""}
        with patch("app.llm.generate_calls", side_effect=calls(two)), patch("app.llm.generate", side_effect=RuntimeError("503")):
            out = wa.run_builtin_turn("tok", "팀만 보이고 내 사용량 알려줘", [], {"data": {"표시": "x"}}, owner="7")
        self.assertEqual((out["changed"], out["override"]["settings"]), (True, {"rows": "team"}))
        self.assertTrue(out["reply"].startswith("설정을 바꿨습니다: 보이는 줄 팀 사용량만."))
        self.assertIn("지금 답하지 못했습니다", out["reply"])
        # 바뀐 것이 없으면 예전처럼 장애 / with nothing changed it is an outage as before
        with patch("app.llm.generate_calls", side_effect=calls(call("answer_question"))), patch("app.llm.generate", side_effect=RuntimeError("503")):
            with self.assertRaises(RuntimeError):
                wa.run_builtin_turn("tok", "내 사용량은?", [], {"data": {"표시": "x"}}, owner="7")

    def test_own_content_not_in_the_widget_data_falls_back_to_the_pipeline(self):
        """자기 내용 낱말이 있어도 이 위젯의 데이터에 없으면(auto) 위젯 파이프라인으로 / own-content words fall back to the pipeline when the data lacks it (auto)"""
        plan = {"sources": ["api"], "view": "chart", "title": "부서별 전력 사용량", "query": "부서별 전력 사용량", "labels": []}
        out = {"plan": plan, "origin": "api", "result": {"ok": True, "kind": "table", "table": {"columns": ["부서", "kWh"], "rows": [["A", 10], ["B", 7]]}, "refs": []},
               "tried": {}, "fetched_at": "2026-12-07T10:00:00", "needs": []}
        with patch.object(wd, "extract", return_value=None), patch.object(wd, "fetch", return_value=out) as fetch:
            got = wa.run_builtin_turn("tok", "", [], {"data": {"표시": "내 토큰 사용량 12,400"}}, owner="7",
                                      replace={"request": "부서별 전력 사용량 차트", "view": "chart", "agent": "auto"})
        self.assertTrue(fetch.called)
        self.assertEqual((got["changed"], got["override"]["model"]["chart"]["type"]), (True, "bar"))
        # widget 을 명시했으면 넘어가지 않는다 / an explicit widget never falls back
        with patch.object(wd, "extract", return_value=None), patch.object(wd, "fetch", side_effect=AssertionError("no pipeline")):
            held = wa.run_builtin_turn("org", "", [], {"data": {"조직": []}}, owner="7", replace={"request": "부서별 인원", "agent": "widget"})
        self.assertEqual((held["changed"], held["reply"]), (False, "이 위젯의 데이터에서 요청한 내용을 찾지 못했습니다"))


class ApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        isolate_db(self.stack)
        db.init_db()
        hw.init_home_widgets()
        self.app = FastAPI()
        self.app.include_router(home_widgets_api.router)

    async def req(self, method, path, json_body=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test") as c:
            return await c.request(method, path, json=json_body)

    async def test_builtin_routes(self):
        r = await self.req("GET", "/api/home/builtins/sc?acting_user_id=7")
        self.assertEqual(r.json(), {"key": "sc", "override": None})
        for path in ("/api/home/builtins/zz", "/api/home/builtins/att", "/api/home/builtins/cw_12345678"):
            self.assertEqual((await self.req("GET", path)).status_code, 404, path)
            self.assertEqual((await self.req("DELETE", path)).status_code, 404, path)
        # 기록에서 되돌리기(PUT) = 다시 검사, 틀리면 422 / restoring (PUT) is checked again, 422 when wrong
        r = await self.req("PUT", "/api/home/builtins/tok", {"acting_user_id": "7", "override": {"mode": "settings", "settings": {"rows": "team"}}})
        self.assertEqual((r.status_code, r.json()["override"]["settings"]), (200, {"rows": "team"}))
        for bad in [{"mode": "settings", "settings": {"rows": "x"}}, {"mode": "replace", "settings": {}, "spec": {"v": 2}}, {"mode": "nope"}]:
            r = await self.req("PUT", "/api/home/builtins/tok", {"acting_user_id": "7", "override": bad})
            self.assertEqual(r.status_code, 422, bad)
        r = await self.req("PUT", "/api/home/builtins/ask", {"acting_user_id": "7", "override": {"mode": "replace", "settings": {}, "spec": {"v": 2, "title": "x", "blocks": [{"type": "text", "text": "a"}]}}})
        self.assertEqual((r.status_code, r.json()["detail"][:20]), (422, hb.ASK_NO_REPLACE[:20]))
        dash = (await self.req("GET", "/api/home/dashboard?acting_user_id=7")).json()
        self.assertEqual([w["key"] for w in dash["widgets"] if w.get("override")], ["tok"])
        self.assertEqual([w["key"] for w in (await self.req("GET", "/api/home/dashboard?acting_user_id=8")).json()["widgets"] if w.get("override")], [])
        # ↺ = DELETE → 지운 모습, 다시 지우면 removed None / ↺ = DELETE → the removed change; again → None
        r = await self.req("DELETE", "/api/home/builtins/tok?acting_user_id=7")
        self.assertEqual((r.json()["ok"], r.json()["removed"]["settings"]), (True, {"rows": "team"}))
        self.assertIsNone((await self.req("DELETE", "/api/home/builtins/tok?acting_user_id=7")).json()["removed"])
        r = await self.req("PUT", "/api/home/builtins/tok", {"acting_user_id": "7", "override": None})
        self.assertEqual(r.json(), {"key": "tok", "override": None})
        # 바꾸지 않은 위젯의 새로 가져오기는 404 / refreshing an unreplaced widget is a 404
        self.assertEqual((await self.req("GET", "/api/home/builtins/tok/data?acting_user_id=7")).status_code, 404)

    async def test_builtin_turn_routes(self):
        with patch("app.llm.generate_calls", side_effect=calls(call("set_builtin_settings", city="부산"))):
            r = await self.req("POST", "/api/home/agent/builtin/turn", {"acting_user_id": "7", "key": "wx", "message": "날씨를 부산으로", "snapshot": None})
        self.assertEqual((r.status_code, r.json()["changed"], r.json()["override"]["settings"]), (200, True, {"city": "부산"}))
        for body, why in [({"key": "wx", "message": "   "}, "요청 내용"), ({"key": "att", "message": "x"}, "기본 위젯에만"), ({"key": "wx", "message": "x" * 2001}, "2000자"),
                          ({"key": "ask", "message": "", "replace": {"request": "환율"}}, "AI 질문 위젯은"), ({"key": "cal", "message": "", "replace": {"request": " "}}, "알 수 없습니다")]:
            r = await self.req("POST", "/api/home/agent/builtin/turn", dict(body, acting_user_id="7"))
            self.assertEqual(r.status_code, 422, body)
            self.assertIn(why, r.json()["detail"], body)
        # 스트림: 본문이 틀리면 스트림을 열기 전에 422, 되면 진행 이벤트 + done / the stream: 422 before it opens, else events plus done
        r = await self.req("POST", "/api/home/agent/builtin/turn/stream", {"acting_user_id": "7", "key": "zz", "message": "x"})
        self.assertEqual(r.status_code, 422)
        with patch("app.llm.generate_calls", side_effect=calls(call("set_builtin_settings", rows="mine"))):
            r = await self.req("POST", "/api/home/agent/builtin/turn/stream", {"acting_user_id": "7", "key": "tok", "message": "내 것만"})
        events = [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in r.text.strip().split("\n\n")]
        self.assertEqual([e[0] for e in events], ["round", "tool", "done"])
        self.assertEqual((events[-1][1]["changed"], events[-1][1]["override"]["settings"]), (True, {"rows": "mine"}))
        with patch("app.llm.generate_calls", side_effect=RuntimeError("down")):
            r = await self.req("POST", "/api/home/agent/builtin/turn/stream", {"acting_user_id": "7", "key": "tok", "message": "x"})
        self.assertIn("event: error", r.text)
        with patch("app.llm.generate_calls", side_effect=RuntimeError("down")):
            r = await self.req("POST", "/api/home/agent/builtin/turn", {"acting_user_id": "7", "key": "tok", "message": "x"})
        self.assertEqual((r.status_code, r.json()["detail"]), (503, home_widgets_api.AGENT_DOWN))

    async def test_replaced_builtins_refresh_when_due(self):
        spec = {"v": 2, "title": "오늘 환율", "kpis": [{"id": "k1", "label": "원달러", "value": 1350, "unit": "원"}],
                "origins": [{"part": "cards", "kind": "web", "query": "원달러 환율", "view": "kpi", "refs": [], "fetched_at": "2026-01-01T00:00:00",
                             "cards": [{"id": "k1", "key": "원달러"}]}]}
        hb.put_override("7", "wx", hb.normalize_override("wx", {"mode": "replace", "settings": {}, "spec": spec}))
        fresh = dict(hb.get_override("7", "wx")["spec"])
        fresh["kpis"] = [dict(fresh["kpis"][0], value=1360)]
        with patch.object(wd, "refresh", return_value=fresh):
            r = await self.req("GET", "/api/home/builtins/wx/data?acting_user_id=7")
        self.assertEqual(r.json()["model"]["kpis"][0]["text"], "1,360원")
        stored = hb.get_override("7", "wx")
        self.assertEqual((stored["model"]["kpis"][0]["text"], stored["rev"]), ("1,360원", 1))   # 새로 가져온 것은 rev 를 올리지 않는다 / a refresh keeps the rev
        self.assertEqual(r.json()["updated_at"], stored["updated_at"])

        # 가져오는 사이 다시 바꿨으면 예전 것을 저장하지 않고 지금 모습을 돌려준다(독립 검토) / a change made while fetching wins (review)
        def swap(*a, **k):
            hb.put_override("7", "wx", hb.normalize_override("wx", {"mode": "replace", "settings": {}, "spec": dict(spec, title="새 환율")}))
            return fresh
        with patch.object(wd, "refresh", side_effect=swap):
            r = await self.req("GET", "/api/home/builtins/wx/data?acting_user_id=7")
        now = hb.get_override("7", "wx")
        self.assertEqual((now["spec"]["title"], now["rev"]), ("새 환율", 2))
        self.assertEqual((r.json()["model"], r.json()["updated_at"]), (now["model"], now["updated_at"]))


if __name__ == "__main__":
    unittest.main()
