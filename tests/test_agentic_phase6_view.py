# -*- coding: utf-8 -*-
"""Agentic 6차 L · L2(2026-12-27, 2단계 A): 눈. view_file(서버 폴더 · 내 컴퓨터 폴더 · 에이전트 대화의 사용자 폴더)과 ref_view(에이전트 묶음)가
그림 · PDF 쪽을 모델에게 그림으로 보여 주고(tool_result 에 썸네일 images · viewed), 다음 턴 히스토리는 최근 8장만 그림으로 그 앞은 글로,
사용자가 메시지 · 끼워 넣기 · 대기열에 붙인 그림이 그 턴의 사용자 글과 함께 그림으로 가고(user 이벤트엔 썸네일), [다시 시도]는 저장해 둔
그림을 다시 싣고, 검사(4장 · 4MB · 형식 · base64 · 명령)는 422. llm 의 그림 싣기(함수 응답 뒤 user 파트 / 함수 응답 안 / 못 보는 모델은 글)와 깃발.
Agentic phase 6 L and L2 (2026-12-27, stage 2A): eyes. view_file and ref_view show images and PDF pages to the model as images
(thumbnails and viewed in tool_result), the next turn's history keeps only the latest eight as images, images attached to a message,
a steer or the queue go with that turn's user text (thumbnails in the user event), a retry re-sends the stored images, the checks
answer 422; llm's image placement (a user content after the responses, inside them, or text for a model that cannot see) and the flags."""
import base64
import os
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agentic6_helpers import Case6, H, F, png, pdf, write
from app import agentic_api, agentic_runner as runner, agentic_store, agentic_tools, agents_api, agents_chat, llm
from app.agentic_exec import ExecError


def view(path: str, **extra) -> dict:
    return {"name": "view_file", "args": {"path": path, **extra}}


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class ViewFileTests(Case6):
    def setUp(self):
        super().setUp()
        write(os.path.join(self.folder, "logo.png"), png(800, 500))
        write(os.path.join(self.folder, "doc.pdf"), pdf(5))

    async def test_a_png_and_pdf_pages_reach_the_model_as_images_with_thumbnails_in_the_events(self):
        fake = self.script({"model": H, "calls": [view("logo.png")]}, {"model": H, "calls": [view("doc.pdf", pages="2-3")]},
                           {"model": H, "text": "봤습니다."})
        await self.turn("그림 봐")
        res = self.of("tool_result")
        self.assertEqual((res[0]["ok"], res[0]["summary"], res[0]["viewed"]), (True, "그림으로 봄", {"path": "logo.png", "pages": []}))
        self.assertEqual((res[1]["summary"], res[1]["viewed"]), ("그림으로 봄 · 2쪽", {"path": "doc.pdf", "pages": [2, 3]}))
        self.assertEqual([i["label"] for i in res[1]["images"]], ["2쪽", "3쪽"])
        for r in res:
            for im in r["images"]:
                self.assertIn(im["mime"], ("image/png", "image/jpeg"))
                self.assertTrue(im["b64"] and "\n" not in im["b64"] and len(im["b64"]) <= 2_000_000)
                base64.b64decode(im["b64"], validate=True)
        # 모델은 그 라운드 뒤에 원본(긴 변 1,600px 안)을 그림으로 받는다 / the model gets the originals right after
        sent = fake.top()[1]["messages"][-1]["results"][0]
        self.assertEqual((sent["name"], len(sent["images"]), sent["images"][0]["mime"]), ("view_file", 1, "image/png"))
        self.assertIsInstance(sent["images"][0]["data"], bytes)
        self.assertNotIn("_images", sent["response"])
        pdf_sent = fake.top()[2]["messages"][-1]["results"][0]
        self.assertEqual([i["label"] for i in pdf_sent["images"]], ["2쪽", "3쪽"])
        # 기억에 그림 파일이 남는다(다음 턴용) / the images are kept for later turns
        mem = agentic_store.get_memory(self.sid)
        refs = [i for row in mem.values() for i in row["images"]]
        self.assertEqual([r["label"] for r in refs], ["logo.png", "doc.pdf · 2쪽", "doc.pdf · 3쪽"])
        self.assertTrue(all(agentic_store.read_attachment(self.sid, r["file"]) for r in refs))
        # 다음 턴의 히스토리에도 그림으로(8장 안) / the next turn's history carries them as images (within eight)
        fake2 = self.script({"model": H, "text": "기억합니다"})
        await self.turn("아까 그림 색은?")
        results = [r for m in fake2.top()[0]["messages"] if m["role"] == "tool" for r in m["results"]]
        self.assertEqual([[i["label"] for i in r.get("images", [])] for r in results],
                         [["logo.png"], ["doc.pdf · 2쪽", "doc.pdf · 3쪽"]])

    async def test_formats_it_cannot_see_are_refused_clearly(self):
        write(os.path.join(self.folder, "a.docx"), b"PK\x03\x04 not really")
        write(os.path.join(self.folder, "a.tif"), b"II*\x00")
        session = agentic_store.get_session(self.sid)
        st = agentic_store.get_settings()
        ex = agentic_tools.make_executor(session, st)

        def run(args):
            return agentic_tools.run_tool(session, "view_file", args, ex, st)
        self.assertEqual(run({"path": "a.docx"})[2], agentic_tools.VIEW_DOC_REFUSAL)
        self.assertEqual(run({"path": "README.md"})[2], agentic_tools.VIEW_TEXT_REFUSAL)
        self.assertIn("이 그림 형식(.tif)은 볼 수 없습니다", run({"path": "a.tif"})[2])
        ok, _s, detail, _e = run({"path": "doc.pdf", "pages": "1-5"})
        self.assertFalse(ok)
        self.assertIn("4쪽까지", detail)
        ok, _s, detail, _e = run({"path": "없는.png"})
        self.assertFalse(ok)
        # 허용 폴더 밖은 승인(outside) · 읽기 도구라 플랜 모드에서도 된다 / outside asks; it is a read tool, so plan mode keeps it
        self.assertEqual(agentic_tools.classify(session, "view_file", {"path": os.path.join(os.path.dirname(self.root), "x.png")}, st),
                         "outside")
        self.assertIsNone(agentic_tools.classify({**session, "perm_mode": "plan"}, "view_file", {"path": "logo.png"}, st))
        names = [s["name"] for s in agentic_tools.specs_for({**session, "perm_mode": "plan"}, st)]
        self.assertIn("view_file", names)
        self.assertIn("view_file", [s["name"] for s in agentic_tools.specs_for(session, st, "explorer")])
        self.assertEqual(agentic_tools.label("view_file", {"path": "a/b/logo.png"}), "logo.png 그림으로 보기")

    def test_the_browser_executor_path_reads_bytes_like_read_file(self):
        class Ex:   # 내 컴퓨터 폴더 실행기 흉내(read_bytes = read_b64) / a browser-executor stand-in
            def __init__(self, data):
                self.data = data
                self.asked = []

            def read_bytes(self, path, max_bytes=0, allow_outside=False):
                self.asked.append((path, max_bytes))
                return {"path": f"내폴더/{path}", "rel": path, "data": self.data, "size": len(self.data)}
        ex = Ex(png(40, 40))
        ok, summary, _detail, extra = agentic_tools._t_view({"path": "sub/x.png"}, ex, {}, False)   # noqa: SLF001
        self.assertEqual((ok, summary, extra["viewed"], ex.asked), (True, "그림으로 봄", {"path": "sub/x.png", "pages": []},
                                                                    [("sub/x.png", agentic_tools.agentic_docs.IMAGE_MAX_BYTES)]))

    def test_agent_chat_ref_view_reads_the_bundle_and_ref_read_points_to_it(self):
        write(os.path.join(self.root, "bundle", "양식.pdf"), pdf(2))
        write(os.path.join(self.root, "bundle", "로고.png"), png(30, 30))
        ctx = {"bundle": os.path.join(self.root, "bundle")}
        ok, summary, _d, extra = agents_chat._ref(ctx, "ref_view", {"path": "양식.pdf", "pages": "1"}, {})   # noqa: SLF001
        self.assertEqual((ok, summary, extra["viewed"]), (True, "그림으로 봄 · 1쪽", {"path": "양식.pdf", "pages": [1]}))
        with self.assertRaises(ExecError) as cm:
            agents_chat._ref(ctx, "ref_read", {"path": "로고.png"}, {})   # noqa: SLF001
        self.assertIn("ref_view", str(cm.exception))
        with self.assertRaises(ExecError) as cm:
            agents_chat._ref(ctx, "ref_view", {"path": "../밖.png"}, {})   # noqa: SLF001
        self.assertIn("참고 자료 밖", str(cm.exception))
        self.assertIn("ref_view", [s["name"] for s in agents_chat.REF_SPECS])
        self.assertIn("view_file", agents_chat.USER_SPECS)
        self.assertEqual(agents_chat.USER_SPECS["view_file"]["parameters"]["properties"]["path"]["description"], agents_chat._USER_PATH)


class HistoryImageTests(Case6):
    async def test_only_the_latest_eight_history_images_go_as_images(self):
        for n in range(10):
            write(os.path.join(self.folder, f"p{n}.png"), png(20 + n, 20))
        fake = self.script({"model": H, "calls": [view(f"p{n}.png") for n in range(4)]}, {"model": H, "text": "1"},
                           {"model": H, "calls": [view(f"p{n}.png") for n in range(4, 8)]}, {"model": H, "text": "2"},
                           {"model": H, "calls": [view(f"p{n}.png") for n in range(8, 10)]}, {"model": H, "text": "3"},
                           {"model": H, "text": "4"})
        for t in ("a", "b", "c"):
            await self.turn(t)
        await self.turn("d")
        results = [r for m in fake.top()[-1]["messages"] if m["role"] == "tool" for r in m["results"]]
        self.assertEqual(len(results), 10)
        as_images = [bool(r.get("images")) for r in results]
        self.assertEqual(as_images, [False, False] + [True] * 8)                         # 가장 최근 8장 / the newest eight
        self.assertIn("(그림: p0.png)", results[0]["response"]["detail"])
        self.assertIn("(그림: p1.png)", results[1]["response"]["detail"])
        self.assertTrue(all("image_refs" not in r for r in results))


class AttachTests(Case6):
    def img(self, name="화면.png", mime="image/png", data=None):
        return {"name": name, "mime": mime, "b64": b64(data if data is not None else png(300, 200))}

    async def post(self, text, images=None, mode="auto"):
        body = {"acting_user_id": "", "text": text, "mode": mode}
        if images is not None:
            body["images"] = images
        return await self.req("POST", f"/api/agentic/sessions/{self.sid}/messages", body)

    async def test_attached_images_reach_the_model_and_the_user_event_carries_thumbnails(self):
        fake = self.script({"model": H, "text": "412 입니다"}, {"model": H, "text": "기억"})
        r = await self.post("이 표의 2분기 B 값은?", [self.img("표.png"), self.img("둘.jpg", "image/jpeg")])
        self.assertEqual(r.status_code, 200, r.text)
        await self.finish()
        user = self.of("user")[0]
        self.assertEqual(user["text"], "이 표의 2분기 B 값은?")
        self.assertEqual([(i["name"], i["mime"] in ("image/jpeg", "image/png"), bool(i["thumb_b64"])) for i in user["images"]],
                         [("표.png", True, True), ("둘.jpg", True, True)])
        first = fake.top()[0]["messages"][0]
        self.assertEqual((first["content"], [i["label"] for i in first["images"]]), ("이 표의 2분기 B 값은?", ["표.png", "둘.jpg"]))
        self.assertTrue(all(isinstance(i["data"], bytes) for i in first["images"]))
        seq = next(e["seq"] for e in self.events() if e["kind"] == "user")
        refs = agentic_store.get_memory(self.sid)[f"u{seq}"]["images"]
        self.assertEqual([r["label"] for r in refs], ["표.png", "둘.jpg"])
        # 다음 턴: 그 요청의 그림이 히스토리에 그림으로 / the next turn: the request's images ride in the history
        r = await self.post("아까 표 다시")
        await self.finish()
        hist = fake.top()[1]["messages"]
        self.assertEqual([i["label"] for i in hist[0]["images"]], ["표.png", "둘.jpg"])

    async def test_bad_attachments_are_refused_with_422(self):
        self.script({"model": H, "text": "끝"})
        big = b"\x89PNG\r\n\x1a\n" + b"0" * (4 * 1024 * 1024 + 10)
        cases = [([self.img()] * 5, "4장까지"), ([self.img(mime="image/svg+xml")], "png · jpeg · webp · gif"),
                 ([{"name": "x.png", "mime": "image/png", "b64": "!!!"}], "base64"),
                 ([{"name": "x.png", "mime": "image/png", "b64": b64(big)}], "4MB"),
                 ([{"name": "x.png", "mime": "image/png", "b64": b64(b"not an image")}], "x.png")]
        for images, word in cases:
            r = await self.post("봐", images)
            self.assertEqual(r.status_code, 422, (word, r.text))
            self.assertIn(word, r.json()["detail"])
        self.assertEqual((await self.post("봐", "not a list")).status_code, 422)          # 목록이 아니면 본문 검사가 막는다 / not a list
        with self.assertRaises(ValueError):
            runner.prepare_images("not a list")
        r = await self.post("/help", [self.img()])
        self.assertEqual((r.status_code, r.json()["detail"]), (422, runner.IMAGES_NO_COMMAND))
        r = await self.post("", [self.img()])
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.kinds(), [])                                               # 아무 턴도 열리지 않았다 / no turn opened

    async def test_images_ride_along_with_steers_and_the_queue_and_a_retry_reloads_them(self):
        release, entered = threading.Event(), threading.Event()
        self.gates.append(release)

        def held():
            entered.set()
            release.wait(10)
            return {"model": H, "calls": [{"name": "list_dir", "args": {}}]}
        fake = self.script(held, {"model": H, "text": "끼워 넣은 그림 봄"}, {"model": H, "text": "대기열 그림 봄"})
        r = await self.post("시작")
        await self.until(entered.is_set)
        r = await self.post("이것도 봐", [self.img("steer.png")])
        self.assertTrue(r.json()["steered"])
        r = await self.post("다음에 이것", [self.img("queue.png")], mode="queue")
        self.assertTrue(r.json()["queued"])
        release.set()
        await self.finish()
        users = self.of("user")
        self.assertEqual([(u["text"], u.get("steer", False), [i["name"] for i in u.get("images", [])]) for u in users],
                         [("시작", False, []), ("이것도 봐", True, ["steer.png"]), ("다음에 이것", False, ["queue.png"])])
        steer_msg = fake.top()[1]["messages"][-1]
        self.assertEqual((steer_msg["content"], [i["label"] for i in steer_msg["images"]]),
                         (runner.STEER_PREFIX + "이것도 봐", ["steer.png"]))
        queued_first = fake.top()[2]["messages"][-1]
        self.assertEqual([i["label"] for i in queued_first["images"]], ["queue.png"])
        # 다시 시도: 도구 결과 없이 끊긴 턴은 그 요청과 그림을 다시 싣는다 / a retry of a cut turn without results resends text and images
        fake2 = self.script(llm.ModelBusyError("전 키 실패"), {"model": H, "text": "다시 봤습니다"})
        r = await self.post("그림 설명해", [self.img("retry.png")])
        await self.finish()
        self.assertIs(self.of("error")[-1]["retryable"], True)
        r = await self.req("POST", f"/api/agentic/sessions/{self.sid}/retry", {"acting_user_id": ""})
        self.assertEqual(r.status_code, 200)
        await self.finish()
        last = fake2.top()[-1]["messages"][-1]
        self.assertEqual((last["content"], [i["label"] for i in last["images"]]), ("그림 설명해", ["retry.png"]))
        retry_user = self.of("user")[-1]
        self.assertEqual(([i["name"] for i in retry_user["images"]], bool(retry_user.get("retry_of"))), (["retry.png"], True))


from test_agents_chat import BASE as AGENT_BASE, FOLDER as AGENT_FOLDER, ChatCase  # noqa: E402
from agentic6_helpers import Script  # noqa: E402
from app import agentic_docs  # noqa: E402


class AgentChatViewTests(ChatCase):
    async def test_agent_chats_see_the_user_folder_and_the_bundle_and_remember_both(self):
        self.stack.enter_context(patch.object(agentic_docs, "ISOLATE", False))
        ag = self.publish({"AGENTS.md": "양식을 보고 검토한다\n", "양식.pdf": pdf(2)}, {**AGENT_BASE})
        s = self.chat(ag, folder=AGENT_FOLDER)
        self.browser(s["id"], **{"logo.png": png(60, 40)})
        fake = Script({"model": H, "calls": [view("logo.png"), {"name": "ref_view", "args": {"path": "양식.pdf", "pages": "1"}}]},
                      {"model": H, "text": "둘 다 봤습니다"}, {"model": H, "text": "기억합니다"})
        self.stack.enter_context(patch("app.llm.stream", fake.stream))
        self.stack.enter_context(patch("app.llm.generate_calls", fake.generate_calls))
        names = [t["name"] for t in agentic_tools.specs_for(agentic_store.get_session(s["id"]), agentic_store.get_settings())]
        self.assertTrue({"view_file", "ref_view"} <= set(names))
        runner.start_turn(s["id"], "그림과 양식 봐")
        await self.finish(s["id"])
        res = [e["payload"] for e in self.events(s["id"]) if e["kind"] == "tool_result"]
        self.assertEqual([(r["tool"], r["ok"], r["viewed"]) for r in res],
                         [("view_file", True, {"path": "logo.png", "pages": []}), ("ref_view", True, {"path": "양식.pdf", "pages": [1]})])
        self.assertTrue(all(len(r["images"]) == 1 for r in res))
        self.assertEqual(len(agentic_store.get_memory(s["id"])), 2)                      # 에이전트 대화도 기억한다 / agent chats remember too
        runner.start_turn(s["id"], "아까 그림?")
        await self.finish(s["id"])
        results = [r for m in fake.top()[-1]["messages"] if m["role"] == "tool" for r in m["results"]]
        self.assertEqual([[i["label"] for i in r.get("images", [])] for r in results], [["logo.png"], ["양식.pdf · 1쪽"]])


class LlmImageTests(unittest.TestCase):
    MSGS = [{"role": "user", "content": "봐", "images": [{"mime": "image/png", "data": b"U", "label": "u.png"}]},
            {"role": "assistant", "content": "", "calls": [{"name": "view_file", "args": {"path": "a.png"}}]},
            {"role": "tool", "results": [{"name": "view_file", "response": {"ok": True, "detail": "붙였습니다"},
                                          "images": [{"mime": "image/png", "data": b"V", "label": "a.png"}]}]}]

    def test_default_puts_view_images_in_a_user_content_right_after_the_responses(self):
        cs = llm._to_contents(self.MSGS, "m-x")   # noqa: SLF001
        self.assertEqual([c.role for c in cs], ["user", "model", "user", "user"])
        self.assertEqual([p.inline_data.data for p in cs[0].parts if p.inline_data], [b"U"])
        self.assertIsNone(cs[2].parts[0].function_response.parts)
        self.assertEqual([p.inline_data.data for p in cs[3].parts if p.inline_data], [b"V"])
        self.assertIn("a.png", cs[3].parts[0].text)
        self.assertTrue(llm._model_dependent(self.MSGS))   # noqa: SLF001

    def test_models_that_take_them_get_images_inside_the_response_and_blind_models_get_the_note(self):
        with patch.dict(llm.IMAGE_IN_RESPONSE, {"m-in": True}):
            cs = llm._to_contents(self.MSGS, "m-in")   # noqa: SLF001
        self.assertEqual([c.role for c in cs], ["user", "model", "user"])
        self.assertEqual(cs[2].parts[0].function_response.parts[0].inline_data.data, b"V")
        with patch.object(llm, "NO_VISION", frozenset({"m-blind"})):
            cs = llm._to_contents(self.MSGS, "m-blind")   # noqa: SLF001
        self.assertEqual([c.role for c in cs], ["user", "model", "user"])
        self.assertFalse(any(p.inline_data for c in cs for p in c.parts))
        self.assertEqual(cs[2].parts[0].function_response.response["note"], llm.NO_VISION_NOTE)
        self.assertIn(llm.NO_VISION_NOTE, cs[0].parts[1].text)


class FlagTests(Case6):
    async def test_the_view_and_attach_flags_are_on(self):
        got = (await self.req("GET", "/api/agentic/settings?acting_user_id=")).json()
        self.assertIs(got["features"]["view"], True)
        self.assertIs(got["features"]["attach_images"], True)
        self.assertIs(agents_api.features()["view"], True)
        self.assertIs(agents_api.features()["attach_images"], True)


if __name__ == "__main__":
    unittest.main()
