// 실행: node --test tests/test_file_shell_ui.cjs
// 파일 창(2026-12-01, docs/file-shell.md) — static/file_shell.js 를 adapter.js 뒤에 얹은 실제 목업에서: 문서 탭 · 썸네일 · 닫기 · 다른 화면에
// 물러나기 · 새로고침 뒤 탭 기억, [이 문서로 질문] 접두사, [변경 요청] → 그 장만 다시 만들기 · 되돌리기 · 실패, 웹 탭(읽기 보기 · 창 안 · 사내망)과
// 답변 링크 가로채기, 넓게 보기, 내 보관소 '내 파일'. 서버는 전부 가로채 정해 둔 답을 준다(실제 서버 · LLM · 네트워크 없음).
// File shell (2026-12-01, docs/file-shell.md) on the real mockup with static/file_shell.js after adapter.js: document tabs, thumbnails,
// closing, stepping aside for other screens, tabs remembered across reloads, the [Ask about this] prefix, [Request change] → regenerate
// one page, undo and failure, web tabs (reader, in-window, intranet) and answer-link interception, the wider view, and the library's
// My files. Every request is intercepted (no real server, LLM or network).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const read = rel => fs.readFileSync(path.join(__dirname, '..', rel), 'utf8').replace(/\r\n/g, '\n');
const ORIGIN = 'http://fs.test';
const HTML = read('frontend/ai365-mockup.html').replace('</body>',
  '<script src="/static/adapter.js"></script><script src="/static/file_shell.js"></script></body>');
const ADAPTER = read('static/adapter.js');
const SHELL = read('static/file_shell.js');

const DOC = 'doc_aaaaaaaaaaaa';
const page = (i, t) => ({ idx: i, title: t, html: '<!doctype html><html><body style="margin:0;width:1280px;height:720px"><h1>' + t + '</h1></body></html>', data: { fields: { heading: t } } });
const PAGES = [page(1, '표지'), page(2, '현황'), page(3, '다음 단계')];
const CHAT = { id: 'c1', title: '보고서', scope: '자동', knowledge: null, run_state: '', unseen: 0 };
const MESSAGES = [
  { id: 'm1', role: 'user', content: '보고 PPT 만들어줘', meta: {} },
  { id: 'm2', role: 'assistant', content: '발표자료를 만들었습니다.', meta: { source: '문서 생성|PPT', kind: 'doc',
    doc: { id: DOC, format: 'pptx', filename: '보고.pptx', topic: '보고', total: 3, status: 'done', material: 'general' } } },
  { id: 'm3', role: 'assistant', content: '참고 기사는 [여기](https://news.example/a) 입니다.', meta: { source: '외부' } },
];

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

function hooks() {
  window.__opened = [];
  window.open = function (u) { window.__opened.push(String(u)); return null; };
  const orig = window.fetch.bind(window);
  window.__streams = [];
  window.fetch = function (url, opts) {
    const u = String(url);
    if (/\/api\/chats\/[^/]+\/stream(\/attach)?$/.test(u)) {
      window.__streams.push(opts && opts.body ? JSON.parse(opts.body) : null);
      return Promise.resolve(new Response(new ReadableStream({ start(c) { c.close(); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }));
    }
    return orig(url, opts);
  };
}

async function app(t, o) {
  o = o || {};
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 } });
  const pg = await ctx.newPage();
  const errors = [];
  pg.on('pageerror', e => errors.push(e.message));
  pg.on('dialog', d => d.dismiss());
  t.after(async () => { await ctx.close(); assert.deepEqual(errors, []); });
  await pg.addInitScript(hooks);
  const srv = { urls: [], bodies: [], pages: PAGES.map(p => Object.assign({}, p)), versions: {}, files: o.files || [] };
  await pg.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), m = req.method(), p = decodeURIComponent(url.pathname);
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (url.origin !== ORIGIN) return route.abort();
    srv.urls.push(m + ' ' + p + url.search);
    if (m === 'POST' && req.postData()) { try { srv.bodies.push({ path: p, body: JSON.parse(req.postData()) }); } catch (e) { /* noop */ } }
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: ADAPTER });
    if (p === '/static/file_shell.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: SHELL });
    if (p === '/api/chats' && m === 'GET') return json([CHAT]);
    if (p === '/api/chats/c1/messages') return json(MESSAGES);
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    if (p === '/api/boards') return json({ boards: [], me: { id: 'me:', name: '내 보관소', count: 0 } });
    if (p.startsWith('/api/boards/')) return json({ posts: [] });
    if (p === '/api/docgen/' + DOC) return json({ doc: { id: DOC, format: 'pptx', filename: '보고.pptx', topic: '보고', total: 3, status: 'done' }, pages: srv.pages });
    if (p === '/api/docgen/' + DOC + '/versions') return json({ versions: srv.versions });
    let mm = /^\/api\/docgen\/[^/]+\/pages\/(\d+)\/(revise|undo)$/.exec(p);
    if (mm) {
      const i = +mm[1];
      if (mm[2] === 'revise') {
        if (o.reviseDelay) await new Promise(r => setTimeout(r, o.reviseDelay));
        if (o.reviseFail) return json({ detail: '모델 응답을 받지 못했습니다. 잠시 뒤 다시 시도해 주세요' }, 422);
        srv.versions[i] = (srv.versions[i] || 0) + 1;
        srv.pages[i - 1] = page(i, '고친 ' + i);
        return json({ page: Object.assign({ sheet: null, csv: '' }, srv.pages[i - 1]), versions: srv.versions[i], text: i + '번 슬라이드를 요청대로 고쳤습니다.' });
      }
      srv.versions[i] = Math.max(0, (srv.versions[i] || 0) - 1);
      srv.pages[i - 1] = PAGES[i - 1];
      return json({ page: Object.assign({ sheet: null, csv: '' }, PAGES[i - 1]), versions: srv.versions[i] });
    }
    if (p === '/api/browse/probe') {
      if (srv.probeHold) await srv.probeHold;   // 테스트가 풀 때까지 '여는 중'에 붙든다 / kept in "opening" until the test releases it
      const target = url.searchParams.get('url');
      if (/intra/.test(target)) return json({ detail: '사내망 · 내부 주소는 열 수 없습니다' }, 422);
      return json({ url: target, status: 200, frameable: /frameable/.test(target), reason: '', title: '', html: true });
    }
    if (p === '/api/browse/reader') {
      return json({ url: url.searchParams.get('url'), host: 'news.example', site: '뉴스', title: '기사 제목 <b>굵게</b>', byline: '',
        blocks: [{ type: 'p', text: '본문 <script>window.__xss=1</script> 입니다' }, { type: 'li', text: '다음 기사', href: 'https://news.example/b' }] });
    }
    if (p === '/api/myfiles') return json({ files: srv.files });
    mm = /^\/api\/myfiles\/([^/]+)$/.exec(p);
    if (mm && m === 'DELETE') { srv.files = srv.files.filter(f => f.id !== mm[1]); return json({ ok: true }); }
    if (p.startsWith('/static/') || p.startsWith('/api/resources/knowledge/file/') || p.startsWith('/frame')) return route.fulfill({ status: 200, contentType: 'text/html', body: '<p>frame</p>' });
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.fulfill({ status: 200, contentType: 'text/html', body: '<p>web</p>' });
  });
  await pg.goto(ORIGIN + '/');
  await pg.waitForFunction(() => typeof chats !== 'undefined' && chats.some(c => c.id === 'c1') && !!window.AI365_FS);
  srv.page = pg;
  return srv;
}
async function openChat(pg) {
  const got = pg.waitForResponse(r => r.url().endsWith('/api/chats/c1/messages'));
  await pg.evaluate(() => openChat('c1'));
  await got;
  await pg.waitForSelector('#chatInner [data-ai365-docopen]');
}
const until = async (pg, fn, arg) => pg.waitForFunction(fn, arg, { timeout: 5000 });

test('a document chip opens a tab with thumbnails, paging and the toolbar; other screens push the shell aside and tabs come back', async t => {
  const srv = await app(t);
  const pg = srv.page;
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => document.querySelectorAll('#ai365FsThumbs .ai365-fs-th').length === 3);
  const s = await pg.evaluate(() => ({
    mode: document.getElementById('artifactPanel').className,
    tabs: AI365_FS.tabs().map(x => x.key),
    bar: document.getElementById('ai365FsBar').innerText.replace(/\s+/g, ' '),
    dl: document.getElementById('ai365DcDl').disabled,
    panel: AI365_DOC_PANEL && AI365_DOC_PANEL.docId,
  }));
  assert.match(s.mode, /\bopen\b/);
  assert.match(s.mode, /ai365-fs-mode/);
  assert.deepEqual(s.tabs, ['doc:doc_aaaaaaaaaaaa']);
  assert.match(s.bar, /만든 파일 \/ 보고\.pptx 1 \/ 3 변경 요청 맞춤 Present/);
  assert.equal(s.dl, false);
  assert.equal(s.panel, 'doc_aaaaaaaaaaaa');
  await pg.click('#ai365FsThumbs [data-fs-pg="2"]');
  assert.equal(await pg.$eval('#ai365FsBar .ai365-fs-pager span', el => el.textContent), '3 / 3');
  await pg.keyboard.press('ArrowUp');   // 썸네일에 초점 / focus is on the thumbnail
  assert.equal(await pg.$eval('#ai365FsBar .ai365-fs-pager span', el => el.textContent), '2 / 3');
  // 지식 문서도 탭으로(같은 문서는 한 탭) / a knowledge document opens as a tab (one tab per document)
  await pg.evaluate(() => { ai365OpenKnowledgePreview('', '보안규정.pdf', 4); ai365OpenKnowledgePreview('', '보안규정.pdf', 5); });
  assert.deepEqual(await pg.evaluate(() => AI365_FS.tabs().map(x => x.key)), ['doc:doc_aaaaaaaaaaaa', 'kn:보안규정.pdf']);
  assert.match(await pg.$eval('#ai365FsStage iframe', el => el.getAttribute('src')), /knowledge\/file\/.*#page=5$/);
  // 다른 화면(옛 아티팩트)이 패널을 가져가면 파일 창은 물러나고 탭은 남는다 / another screen takes the panel: the shell steps aside, tabs stay
  await pg.evaluate(() => openArtifact('xlsx'));
  assert.deepEqual(await pg.evaluate(() => [!!document.getElementById('ai365Fs'), AI365_FS.active(), /ai365-fs-mode/.test(document.getElementById('artifactPanel').className), AI365_FS.tabs().length]),
    [false, false, false, 2]);
  await pg.evaluate(() => closeArtifact());
  // 새로고침 뒤에도 그 채팅의 탭을 기억한다 / tabs of the chat are remembered across a reload
  await pg.reload();
  await pg.waitForFunction(() => typeof chats !== 'undefined' && chats.some(c => c.id === 'c1') && !!window.AI365_FS);
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => AI365_FS.tabs().length === 2);
  // 탭 닫기 → 마지막 탭을 닫으면 패널도 닫힌다 / closing the last tab closes the panel
  await pg.click('[data-fs-x="kn:보안규정.pdf"]');
  await pg.click('[data-fs-x="doc:doc_aaaaaaaaaaaa"]');
  assert.deepEqual(await pg.evaluate(() => [document.getElementById('artifactPanel').classList.contains('open'), AI365_FS.tabs().length, AI365_DOC_PANEL]), [false, 0, null]);
});

test('[Request change] regenerates just that page, records the exchange and undoes; a failure leaves the page alone', async t => {
  const srv = await app(t);
  const pg = srv.page;
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => document.querySelectorAll('#ai365FsThumbs .ai365-fs-th').length === 3);
  await pg.click('#ai365FsThumbs [data-fs-pg="1"]');
  await pg.click('[data-fs="ask"]');
  assert.equal(await pg.$eval('#ai365FsRef', el => el.innerText.trim()), '보고.pptx · 2번 슬라이드');
  await pg.fill('#chatInput', '제목을 바꿔');
  await pg.press('#chatInput', 'Enter');
  await until(pg, () => !!document.querySelector('[data-fs-undo]'));
  const r = await pg.evaluate(() => ({
    user: [...document.querySelectorAll('#chatInner .user-bubble')].pop().textContent,
    reply: [...document.querySelectorAll('#chatInner .msg-ai .ai-body')].pop().innerText,
    title: AI365_FS.current().p.pages[1].title,
    bar: document.getElementById('ai365FsBar').innerText,
    ref: !!document.getElementById('ai365FsRef'),
    streams: window.__streams.length,
  }));
  assert.equal(r.user, '[보고.pptx · 2번 슬라이드] 제목을 바꿔');
  assert.match(r.reply, /요청대로 고쳤습니다/);
  assert.equal(r.title, '고친 2');
  assert.match(r.bar, /되돌리기/);
  assert.equal(r.ref, false);
  assert.equal(r.streams, 0);           // 일반 답변 스트림은 열리지 않는다 / no normal answer stream
  assert.deepEqual(srv.bodies.find(b => /revise$/.test(b.path)), { path: '/api/docgen/doc_aaaaaaaaaaaa/pages/2/revise', body: { instruction: '제목을 바꿔', acting_user_id: '' } });
  await pg.click('#ai365FsBar [data-fs-undo]');
  await until(pg, () => AI365_FS.current().p.pages[1].title === '현황');
  assert.doesNotMatch(await pg.$eval('#ai365FsBar', el => el.innerText), /되돌리기/);
});

test('a failed revise shows the reason and keeps the page', async t => {
  const srv = await app(t, { reviseFail: true });
  const pg = srv.page;
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => document.querySelectorAll('#ai365FsThumbs .ai365-fs-th').length === 3);
  await pg.click('[data-fs="ask"]');
  await pg.fill('#chatInput', '고쳐');
  await pg.press('#chatInput', 'Enter');
  await until(pg, () => !!document.querySelector('.ai365-fs-revfail'));
  assert.match(await pg.$eval('.ai365-fs-revfail', el => el.textContent), /1번 슬라이드를 고치지 못했습니다: 모델 응답을 받지 못했습니다/);
  assert.equal(await pg.evaluate(() => AI365_FS.current().p.pages[0].title), '표지');
  assert.equal(await pg.evaluate(() => AI365_FS.current().busy), 0);
});

test('[Ask about this] on a knowledge tab prefixes the question and the normal answer stream runs', async t => {
  const srv = await app(t);
  const pg = srv.page;
  await openChat(pg);
  await pg.evaluate(() => ai365OpenKnowledgePreview('', '보안규정.pdf', 3));
  await pg.click('[data-fs="ask"]');
  await pg.fill('#chatInput', '요약해줘');
  await pg.press('#chatInput', 'Enter');
  await until(pg, () => window.__streams.length === 1);
  const body = await pg.evaluate(() => window.__streams[0]);
  assert.equal(body.message, '[보안규정.pdf · p.3] 요약해줘');
});

test('web tabs: blocked sites become an escaped reader view with followable links, frameable sites an iframe, intranet opens directly; answer links are intercepted', async t => {
  const srv = await app(t);
  const pg = srv.page;
  await openChat(pg);
  // 답변 속 링크 → 창 안 웹 탭(새 창 아님) / an answer link → an in-shell web tab, not a new window
  await pg.click('#chatInner a[href="https://news.example/a"]');
  await until(pg, () => AI365_FS.current() && AI365_FS.current().mode === 'reader');
  const r = await pg.evaluate(() => ({
    opened: window.__opened.slice(), xss: window.__xss || 0,
    h1: document.querySelector('.ai365-fs-reader h1').textContent,
    p: document.querySelector('.ai365-fs-reader p').textContent,
    badge: document.querySelector('.ai365-fs-badge').textContent,
  }));
  assert.deepEqual(r.opened, []);
  assert.equal(r.xss, 0);
  assert.equal(r.h1, '기사 제목 <b>굵게</b>');           // 글자 그대로(HTML 아님) / literal text, not HTML
  assert.match(r.p, /<script>window.__xss=1<\/script>/);
  assert.equal(r.badge, '읽기 보기');
  // 읽기 보기의 링크 → 같은 탭에서 이동, 뒤로 / a reader link navigates in the same tab; back returns
  await pg.click('.ai365-fs-reader a[data-fs-go]');
  await until(pg, () => AI365_FS.current().url === 'https://news.example/b' && AI365_FS.current().mode === 'reader');
  // 뒤로 간 페이지를 여는 중에 주소창에 새 주소를 쓴다 → 로딩이 끝나도 쓰던 글자와 커서는 그대로, 둘레(배지 · 앞으로)만 바뀐다
  // (2026-12-26: 로딩이 끝나며 주소 줄을 통째로 다시 그려 글자가 지워지고 Enter 가 옛 주소로 다시 갔다. 응답을 붙들어 순서를 고정한다)
  // A new address is typed while the page behind [Back] is still opening → the typed text and the caret survive the end of the load and
  // only the surroundings (badge, forward) change (2026-12-26: the finished load redrew the whole bar, wiping the text, so Enter went to
  // the old address again. The probe response is held so the order is fixed)
  let release;
  srv.probeHold = new Promise(r => { release = r; });
  await pg.click('[data-fs="back"]');
  await until(pg, () => AI365_FS.current().url === 'https://news.example/a' && AI365_FS.current().mode === 'probe');
  await pg.fill('#ai365FsAddrIn', 'frameable.example/page');
  srv.probeHold = null;
  release();
  await until(pg, () => AI365_FS.current().mode === 'reader');
  assert.deepEqual(await pg.evaluate(() => [AI365_FS.current().url, document.getElementById('ai365FsAddrIn').value, document.activeElement && document.activeElement.id,
    document.querySelector('.ai365-fs-badge').textContent, document.querySelector('[data-fs="fwd"]').disabled]),
  ['https://news.example/a', 'frameable.example/page', 'ai365FsAddrIn', '읽기 보기', false]);
  // 주소창: 창 안에 넣을 수 있는 사이트 → iframe, 옮겨 간 뒤 주소창은 새 주소 / the address bar: a frameable site → iframe, and the bar then shows the new address
  await pg.press('#ai365FsAddrIn', 'Enter');
  await until(pg, () => AI365_FS.current().mode === 'frame');
  assert.equal(await pg.$eval('.ai365-fs-webframe', el => el.getAttribute('src')), 'https://frameable.example/page');
  assert.equal(await pg.$eval('#ai365FsAddrIn', el => el.value), 'https://frameable.example/page');
  // 사내망: 서버는 확인하지 않고 브라우저가 바로, 안내 줄 / intranet: the browser opens it directly with a notice
  await pg.fill('#ai365FsAddrIn', 'http://intra.local/wiki');
  await pg.press('#ai365FsAddrIn', 'Enter');
  await until(pg, () => AI365_FS.current().direct === true);
  assert.match(await pg.$eval('.ai365-fs-notice', el => el.textContent), /사내망 주소라/);
  // 주소가 아닌 글자는 거절 / non-address text is refused
  const before = srv.urls.filter(u => u.startsWith('GET /api/browse/probe')).length;
  await pg.fill('#ai365FsAddrIn', '그냥 검색어');
  await pg.press('#ai365FsAddrIn', 'Enter');
  assert.equal(srv.urls.filter(u => u.startsWith('GET /api/browse/probe')).length, before);
  // [+] 새 탭 / [+] new tab
  await pg.click('[data-fs="newtab"]');
  assert.equal(await pg.evaluate(() => AI365_FS.current().mode), 'blank');
  // 커서는 다음 틱(setTimeout 0)에 주소창으로 간다 — 바로 읽으면 아직 [+] 단추에 있을 수 있다 / the caret moves to the address bar on the next tick (setTimeout 0); read at once it may still be on [+]
  await until(pg, () => !!document.activeElement && document.activeElement.id === 'ai365FsAddrIn');
});

test('the wider view collapses the app sidebar and gives it back on close', async t => {
  const srv = await app(t);
  const pg = srv.page;
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => !!document.getElementById('ai365FsWide'));
  await pg.click('#ai365FsWide');
  assert.equal(await pg.evaluate(() => document.querySelector('.sidebar').classList.contains('collapsed')), true);
  await pg.waitForTimeout(350);
  assert.ok(await pg.evaluate(() => document.querySelector('.chat-col').clientWidth <= 402));
  await pg.click('[data-fs="close"]');
  assert.equal(await pg.evaluate(() => document.querySelector('.sidebar').classList.contains('collapsed')), false);
});

test('My files in the library: list, open in its chat as a tab, delete', async t => {
  const files = [
    { id: 'mf_aaaaaaaaaaaa', owner: '', doc_id: DOC, chat_id: 'c1', filename: '보고.pptx', format: 'pptx', size: 52000, version: 2, updated_at: '2026-12-01T10:00:00', chat_exists: true },
    { id: 'mf_bbbbbbbbbbbb', owner: '', doc_id: 'doc_bbbbbbbbbbbb', chat_id: 'gone', filename: '표.xlsx', format: 'xlsx', size: 900, version: 1, updated_at: '2026-11-30T09:00:00', chat_exists: false },
  ];
  const srv = await app(t, { files });
  const pg = srv.page;
  await pg.evaluate(() => window.AI365_openBoard());   // 사이드바 [게시판]은 2026-12-04 에 없앴다(홈의 리포트 에이전트 탭) / the sidebar item went on 2026-12-04 (the home's Report Agent tab)
  await pg.click('[data-bd-go="me"]');
  assert.equal(await pg.$eval('.ai365-bd-phead p', el => el.textContent), '내가 저장한 리포트 · 대시보드와 만든 파일을 모아 봅니다.');
  await pg.click('[data-bd-sub="files"]');
  await until(pg, () => document.querySelectorAll('.ai365-bd-file').length === 2);
  const rows = await pg.$$eval('.ai365-bd-file', els => els.map(e => e.innerText.replace(/\s+/g, ' ').trim()));
  assert.match(rows[0], /^P 보고\.pptx PPTX · 51 KB · v2 · 2026-12-01 10:00 채팅에서 열기$/);
  assert.match(rows[1], /표\.xlsx XLSX · 900 B · v1 · 2026-11-30 09:00 · 채팅이 삭제됨/);
  assert.equal(await pg.$$eval('[data-bd-fopen]', els => els.length), 1);   // 지운 채팅은 열 곳이 없다 / a deleted chat has nowhere to open
  // 지우기(확인 창) / delete with the confirm dialog
  await pg.click('[data-bd-fdel="mf_bbbbbbbbbbbb"]');
  await pg.click('#ai365DcOv [data-dc="1"]');
  await until(pg, () => document.querySelectorAll('.ai365-bd-file').length === 1);
  assert.ok(srv.urls.includes('DELETE /api/myfiles/mf_bbbbbbbbbbbb?acting_user_id='));
  // 채팅에서 열기 → 그 채팅 + 문서 탭 / open in chat → that chat plus the document tab
  await pg.click('[data-bd-fopen="mf_aaaaaaaaaaaa"]');
  await until(pg, () => currentChatId === 'c1' && AI365_FS.current() && AI365_FS.current().key === 'doc:doc_aaaaaaaaaaaa');
  assert.equal(await pg.evaluate(() => document.querySelector('#viewChat.active') !== null), true);
});

// 검토 반영(2026-12-01): 수정 중에는 되돌리기 · 두 번째 수정을 막고, 스트리밍 중 보내기(= 멈추기)는 참조 칩을 쓰지 않으며, 위젯 출처 링크는 가로채지 않는다
// Review fixes (2026-12-01): no undo or second revise while one runs, the send button while streaming (= STOP) leaves the chip alone,
// and widget source links are not intercepted
test('review fixes: undo waits for a running revise, STOP keeps the chip, widget links keep their behaviour', async t => {
  const srv = await app(t, { reviseDelay: 900 });
  const pg = srv.page;
  await openChat(pg);
  await pg.click('#chatInner [data-ai365-docopen]');
  await until(pg, () => document.querySelectorAll('#ai365FsThumbs .ai365-fs-th').length === 3);
  await pg.click('[data-fs="ask"]');
  await pg.fill('#chatInput', '첫 수정');
  await pg.press('#chatInput', 'Enter');
  await until(pg, () => AI365_FS.current().busy === 1);
  await pg.evaluate(() => AI365_FS.undo('doc_aaaaaaaaaaaa', 1));   // 끼어든 되돌리기 / an undo that cuts in
  await until(pg, () => !!document.querySelector('[data-fs-undo]') && AI365_FS.current().busy === 0);
  assert.equal(srv.urls.filter(u => /\/undo$/.test(u)).length, 0);
  assert.equal(srv.urls.filter(u => /\/revise$/.test(u)).length, 1);
  // 스트리밍 중 보내기 단추 = 멈추기: 칩과 입력은 그대로 / while streaming the send button is STOP: chip and input stay
  await pg.click('[data-fs="ask"]');
  await pg.fill('#chatInput', '두 번째');
  await pg.evaluate(() => { replyActive = true; });
  await pg.evaluate(() => document.getElementById('chatSendBtn').dispatchEvent(new MouseEvent('click', { bubbles: true })));
  assert.deepEqual(await pg.evaluate(() => [!!document.getElementById('ai365FsRef'), document.getElementById('chatInput').value]), [true, '두 번째']);
  await pg.evaluate(() => { replyActive = false; });
  // 실시간 위젯 안 링크는 창 안 웹 탭으로 가지 않는다 / a link inside a live widget does not become a web tab
  await pg.evaluate(() => {
    const body = document.querySelector('#chatInner .msg-ai .ai-body');
    body.insertAdjacentHTML('beforeend', '<div class="ai365-wgs"><a id="wgLink" href="https://maps.example/x" target="_blank">Map</a></div>');
    document.addEventListener('click', e => { if (e.target.id === 'wgLink') e.preventDefault(); });
  });
  await pg.click('#wgLink');
  assert.equal(await pg.evaluate(() => AI365_FS.tabs().some(x => x.kind === 'web')), false);
});
