// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_report_html_ui.cjs
// HTML 리포트(상태 v3, 2026-12-05): 왼쪽 결과물(샌드박스 iframe · [미리보기 | 코드] · 버전) + 오른쪽 채팅. 작은 HTTP 스텁 서버가 정적 파일과
// /api/reports/dash* (SSE 포함)를 흉내 낸다 — 앱 서버 · DB · LLM 없음. setContent(about:blank) 페이지는 샌드박스 iframe 의 자기 이동에서 Edge 가
// 죽으므로 진짜 http origin 으로 띄운다.
// Run with Playwright on NODE_PATH: node --test tests/test_report_html_ui.cjs
// The HTML report (state v3): the result on the left (sandboxed iframe, preview/code, versions) and the chat on the right. A small
// HTTP stub serves the static files and /api/reports/dash* (SSE included); no app server, DB or LLM. Pages come from a real http
// origin because Edge crashes on a sandboxed iframe's self-navigation under setContent (about:blank).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const P = require(path.join(ROOT, 'static', 'report_dash.js'));
const SRC = { id: 's1', name: 'Source 1', label: '지점 매출', columns: ['지점', '월', '매출'], rows: [['강남', '2025-01', 120], ['광주', '2025-01', 80], ['강남', '2025-02', 150]],
  types: { 지점: 'text', 월: 'text', 매출: 'number' }, periods: { 월: 'month' }, sql: 'SELECT 1', tables: ['sales'], fetched_at: '2026-12-05T10:00:00',
  origin: { kind: 'chat', note: '', chat_id: '', clone_of: '' } };
const PAGE = '<!DOCTYPE html><html lang="ko"><head><title>지점 매출 보고서</title><style>body{padding:16px}.k{font-size:28px}</style></head>'
  + '<body><h1>지점 매출</h1><div class="k" id="total"></div><div style="position:relative;height:200px"><canvas id="c1"></canvas></div>'
  + '<script>AI365.render(function () { var rows = AI365.rows(\'s1\'); document.getElementById(\'total\').textContent = AI365.fmt(AI365.sum(rows, \'매출\'));'
  + ' var g = AI365.group(rows, \'지점\', \'매출\'); AI365.chart(\'c1\', { type: \'bar\', data: { labels: g.map(function (d) { return d.key; }),'
  + ' datasets: [{ data: g.map(function (d) { return d.value; }) }] }, options: { maintainAspectRatio: false, animation: false } }); });</script></body></html>';
const PAGE2 = PAGE.replace('<h1>지점 매출</h1>', '<h1>지점별 매출 현황</h1>');
const NORENDER = '<!DOCTYPE html><html><body><div id="n"></div><script>document.getElementById(\'n\').textContent = AI365.sum(AI365.rows(\'s1\'), \'매출\');</script></body></html>';

/* ── 순수 함수 / pure helpers ── */
test('the document builder puts the CSP first, escapes the data, keeps the runtime and drops the LLM doctype', () => {
  const doc = P.rhBuildDoc('<!-- note --><!DOCTYPE html><html><head><title>x</title></head><body><script>var a = 1;</script></body></html>',
    { title: 't', sources: [{ id: 's1', columns: ['a'], rows: [['</script><script>alert(1)</script>']] }] }, { chartJs: '/* chart */\n//# sourceMappingURL=chart.umd.min.js.map' });
  const csp = doc.indexOf('Content-Security-Policy'), script = doc.indexOf('<script');
  assert.ok(csp > 0 && csp < script, 'the CSP meta precedes every script');
  assert.equal((doc.match(/<!DOCTYPE/gi) || []).length, 1);
  assert.ok(doc.includes("default-src 'none'") && doc.includes("connect-src 'none'") && doc.includes("form-action 'none'") && doc.includes("base-uri 'none'"));
  assert.ok(!doc.includes('sourceMappingURL'));
  const json = /<script type="application\/json" id="ai365-data">([\s\S]*?)<\/script>/.exec(doc)[1];
  assert.ok(!json.includes('</script'));
  assert.equal(JSON.parse(json).sources[0].rows[0][0], '</script><script>alert(1)</script>');
  assert.equal(P.RH_SANDBOX, 'allow-scripts');
  assert.ok(!/allow-same-origin/.test(P.RH_SANDBOX));
});

test('SSE frames split across chunks are read whole, and the stream preview starts at the document', () => {
  const a = P.rhParseSse('event: phase\ndata: {"stage":"html"}\n\nevent: html_delta\ndata: {"text":"<h');
  assert.deepEqual(a.events, [{ event: 'phase', data: { stage: 'html' } }]);
  const b = P.rhParseSse(a.rest + '1>"}\r\n\r\n');
  assert.deepEqual(b.events, [{ event: 'html_delta', data: { text: '<h1>' } }]);
  assert.equal(P.rhStreamDoc('<!-- summary: s -->\n<!DOCTYPE html><html><body><p>a'), '<!DOCTYPE html><html><body><p>a');
  assert.equal(P.rhStreamDoc('<!-- summary: 아직'), '');
});

/* ── 화면 / screen ── */
let browser, server, base;
const S = { mode: 'html', page: PAGE, events: null, versions: [], hold: false, refreshPage: null, closed: 0 };
function session(over) {
  return Object.assign({ id: 'd1', post_id: null, saved: false, kind: 'dashboard', origin: {}, messages: [], updated: '', can_undo: false, dirty: false, saved_at: '',
    versions: [], pending_auto: false, pending_html: false, state: { v: 3, title: '새 대시보드', sources: [SRC], html: '', summary: '' } }, over);
}
function sendSse(res, req, events, delay) {
  res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' });
  let i = 0, open = true;
  res.on('close', () => { if (!res.writableEnded) S.closed += 1; open = false; });   // 응답이 끝나기 전에 끊긴 것만 센다 / count only drops before the end
  const tick = () => {
    if (!open) return;
    if (i >= events.length) { res.end(); return; }
    const ev = events[i++];
    res.write('event: ' + ev[0] + '\ndata: ' + JSON.stringify(ev[1]) + '\n\n');
    setTimeout(tick, delay);
  };
  tick();
}
function chunks(text, n) { const out = []; for (let i = 0; i < text.length; i += n) out.push(['html_delta', { text: text.slice(i, i + n) }]); return out; }
before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    let body = '';
    req.on('data', c => { body += c; });
    req.on('end', () => {
      const url = req.url.split('?')[0];
      const json = (d, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(d)); };
      if (url === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end('<!DOCTYPE html><html><head><meta charset="utf-8"></head><body><div id="v"></div></body></html>'); return; }
      if (url.indexOf('/static/') === 0) {
        const file = path.join(ROOT, url);
        if (!file.startsWith(path.join(ROOT, 'static')) || !fs.existsSync(file)) { res.writeHead(404); res.end(); return; }
        res.writeHead(200, { 'content-type': file.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' });
        res.end(fs.readFileSync(file));
        return;
      }
      const b = body ? JSON.parse(body) : {};
      if (url === '/api/reports/dash') {
        if (S.mode === 'v2') return json({ session: session({ state: { v: 2, title: '옛 대시보드', sources: [SRC], charts: [], kpis: [] } }) });
        if (S.mode === 'foreign') return json({ session: session({ html_foreign: true, state: { v: 3, title: '남의 대시보드', sources: [SRC], html: PAGE, summary: '', author: '7', sig: 'x' },
          versions: [{ n: 1, label: '대시보드 생성', at: '' }] }) });
        S.lastCreate = b;
        return json({ session: session({ pending_html: true }) });
      }
      if (url === '/api/reports/dash/d1/stream') {
        S.lastStream = b;
        if (S.events) return sendSse(res, req, S.events(b), S.delay || 20);
        const done = session({ state: { v: 3, title: '지점 매출 보고서', sources: [SRC], html: S.page, summary: '요약' }, versions: [{ n: 1, label: '대시보드 생성', at: '2026-12-05T10:01:00' }],
          messages: [{ role: 'agent', text: '지점 매출을 정리했습니다.', trace: [{ agent: 'Visualize Agent', group: 'HTML', tool: 'write_html', label: 'HTML 작성', ok: true, detail: '', say: '' }], ts: '2026-12-05T10:01:00', ver: 1 }] });
        return sendSse(res, req, [['phase', { stage: 'html' }], ['html_start', { mode: 'doc' }]].concat(chunks('<!-- summary: 요약 -->\n' + S.page, 90))
          .concat([['phase', { stage: 'check' }], ['tool', { agent: 'Visualize Agent', group: 'HTML', tool: 'write_html', label: 'HTML 작성', ok: true, detail: '', say: '' }],
            ['done', Object.assign({ session: done, reply: '지점 매출을 정리했습니다.', trace: [], timing: { total: 1.2 } })]]), S.delay || 20);
      }
      if (url === '/api/reports/dash/d1/versions/1') return json({ version: { n: 1, label: '대시보드 생성', at: '2026-12-05T10:01:00' }, state: { v: 3, title: '처음 제목', sources: [SRC], html: PAGE.replace('지점 매출</h1>', 'V1 화면</h1>'), summary: '' } });
      if (url === '/api/reports/dash/d1/refresh') {
        const rows = [['강남', '2025-01', 500], ['광주', '2025-01', 300]];
        const html = S.refreshPage || S.page;
        return json({ session: session({ state: { v: 3, title: '지점 매출 보고서', sources: [Object.assign({}, SRC, { rows: rows, fetched_at: '2026-12-05T11:00:00' })], html: html, summary: '' }, dirty: true,
          versions: [{ n: 1, label: '대시보드 생성', at: '2026-12-05T10:01:00' }] }), refreshed: [{ id: 's1', ok: true, rows: 2 }] });
      }
      return json({ detail: 'no ' + url }, 404);
    });
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = 'http://127.0.0.1:' + server.address().port;
});
after(async () => { if (browser) await browser.close(); if (server) server.close(); });

async function open(t, opts) {
  opts = opts || {};
  Object.assign(S, { mode: 'html', page: PAGE, events: null, refreshPage: null, delay: 20, closed: 0, lastCreate: null }, opts.state || {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + '/');
  await page.evaluate(() => {
    window.toasts = []; window.toast = m => window.toasts.push(String(m));
    window.AI365_KO2EN = {}; window.AI365_EN2KO = {}; window.ai365CurrentLang = () => 'ko'; window.ai365T = ko => ko;
  });
  await page.addScriptTag({ url: base + '/static/report_dash.js' });
  await page.evaluate(() => window.AI365_reportDash.open({ sources: [], host: 'overlay' }));
  return page;
}
const finalFrame = async (page) => { const h = await page.waitForSelector('#ai365RhFrame iframe'); return h.contentFrame(); };
const settled = (page) => page.waitForFunction(() => !document.querySelector('[data-rh="stop"]') && document.querySelector('#ai365RhFrame iframe'));

test('a new report asks for html, streams into a live preview, then swaps in the sandboxed frame that draws from the data', async (t) => {
  const page = await open(t, { state: { delay: 160 } });   // 미리보기가 본문을 보인 뒤에도 잠시 흐르게 / keep streaming a while after the preview shows
  await page.waitForSelector('#ai365RhLive:not([hidden]) iframe');
  assert.equal(await page.$eval('#ai365RhLive iframe', f => f.getAttribute('sandbox')), 'allow-scripts');
  const live = await (await page.$('#ai365RhLive iframe')).contentFrame();
  await live.waitForFunction(() => /지점 매출/.test(document.body.textContent));
  assert.equal(await live.evaluate(() => document.querySelectorAll('script').length), 1);   // 미리보기에는 런타임 하나뿐(결과물 스크립트 없음) / only its own runtime, no page scripts
  assert.ok(/stop/.test(await page.$eval('#ai365RhSide .ai365-rd-send', b => b.className)));
  await settled(page);
  assert.equal(S.lastCreate.format, 'html');   // 새 리포트는 HTML 로 만든다 / a new report asks for html
  const f = await finalFrame(page);
  await f.waitForFunction(() => document.getElementById('total') && document.getElementById('total').textContent === '350');
  const info = await f.evaluate(() => ({ charts: Object.keys(window.Chart.instances).length, origin: location.origin, fetch: typeof window.fetch, rtc: typeof window.RTCPeerConnection,
    parent: (() => { try { return String(!!parent.document); } catch (e) { return e.name; } })(), cookie: (() => { try { return document.cookie; } catch (e) { return e.name; } })() }));
  assert.deepEqual(info, { charts: 1, origin: 'null', fetch: 'undefined', rtc: 'undefined', parent: 'SecurityError', cookie: 'SecurityError' });
  await f.waitForFunction(() => document.fonts.check('16px Pretendard'));
  const attrs = await page.$eval('#ai365RhFrame iframe', el => ({ sandbox: el.getAttribute('sandbox'), ref: el.getAttribute('referrerpolicy'), head: el.srcdoc.slice(0, 200) }));
  assert.equal(attrs.sandbox, 'allow-scripts');
  assert.equal(attrs.ref, 'no-referrer');
  assert.ok(/^<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy"/.test(attrs.head));
  assert.equal(await page.$('#ai365RhLive:not([hidden]) iframe'), null);   // 미리보기는 치운다 / the live preview is gone
  assert.equal(await page.$eval('#ai365RhTop h2', e => e.textContent), '지점 매출 보고서');
  assert.deepEqual(await page.$$eval('#ai365RdChat .ai365-rd-tree .tn.leaf .lb', els => els.map(e => e.textContent)), ['HTML 작성']);   // 도구 트리는 답 아래 / the tool tree under the answer
  assert.equal(await page.$eval('#ai365RhSide', e => getComputedStyle(e).width), '380px');
});

test('the code tab is read-only with a copy button, and the version menu previews V1 read-only and goes back', async (t) => {
  const page = await open(t);
  await settled(page);
  await page.click('[data-rh-tab="code"]');
  assert.equal(await page.$eval('#ai365RhFrame', e => e.hidden), true);
  const code = await page.$eval('#ai365RhCode pre', e => e.textContent);
  assert.equal(code, PAGE);
  assert.equal(await page.$('#ai365RhCode textarea, #ai365RhCode [contenteditable]'), null);
  assert.ok(await page.$('#ai365RhCode [data-rh="copy"]'));
  await page.click('[data-rh-tab="preview"]');
  await page.click('[data-rh="vermenu"]');
  assert.deepEqual(await page.$$eval('[data-rh-vmenu] button b', els => els.map(e => e.textContent)), ['현재 작업본', 'V1 · 대시보드 생성']);
  await page.click('[data-rh-ver="1"]');
  await page.waitForSelector('.ai365-rd-pvbar');
  const f = await finalFrame(page);
  await f.waitForFunction(() => /V1 화면/.test(document.body.textContent));
  assert.equal(await page.$eval('#ai365RdInput', e => e.disabled), true);   // 미리보기 중에는 보낼 수 없다 / nothing is sent while previewing
  assert.ok(/V1/.test(await page.$eval('[data-rh="vermenu"]', e => e.textContent)));
  await page.click('[data-rd="pvx"]');
  const back = await finalFrame(page);
  await back.waitForFunction(() => /지점 매출/.test(document.body.textContent) && !/V1 화면/.test(document.body.textContent));
});

test('folding the chat keeps the frame alive, and refresh posts only the data when the page registered a render function', async (t) => {
  const page = await open(t);
  await settled(page);
  const f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('total') || {}).textContent === '350');
  await f.evaluate(() => { window.__mark = 42; });
  await page.click('#ai365RhSide [data-rh="side"]');
  assert.equal(await page.$eval('[data-rh-root]', e => e.classList.contains('side-off')), true);
  assert.ok(await page.$('#ai365RhTop [data-rh="side"]'));
  assert.equal(await f.evaluate(() => window.__mark), 42);   // 다시 만들지 않았다 / not rebuilt
  await page.click('#ai365RhTop [data-rh="side"]');
  await page.click('#ai365RhTop [data-rd="refresh"]');
  await f.waitForFunction(() => (document.getElementById('total') || {}).textContent === '800');   // 500 + 300
  assert.equal(await f.evaluate(() => window.__mark), 42);   // HTML 은 그대로, 데이터만 / same page, new data only
});

test('refresh rebuilds a page without a render function, and a page that navigates itself is removed with a notice', async (t) => {
  const page = await open(t, { state: { page: NORENDER } });
  await settled(page);
  let f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('n') || {}).textContent === '350');
  const old = await page.$('#ai365RhFrame iframe');
  await page.click('#ai365RhTop [data-rd="refresh"]');
  await page.waitForFunction(el => !el.isConnected, old);   // 그리는 함수가 없으면 iframe 을 다시 만든다 / rebuilt without a render function
  f = await finalFrame(page);
  await f.waitForFunction(() => document.getElementById('n') && document.getElementById('n').textContent === '800');
  const page2 = await open(t, { state: { page: '<!DOCTYPE html><html><body><p id="p">x</p><script>setTimeout(function () { location.href = "http://127.0.0.1:9/leak?d=1"; }, 400);</script></body></html>' } });
  await page2.waitForSelector('#ai365RhFrame .ai365-rh-blocked', { timeout: 15000 });
  assert.equal(await page2.$('#ai365RhFrame iframe'), null);
  assert.ok(/닫았습니다/.test(await page2.$eval('#ai365RhOver', e => e.textContent)));   // 이동은 막지 못하고 감지해 닫는다 / detected and closed
});

test('stop aborts the stream, changes nothing and puts the request back', async (t) => {
  const page = await open(t);
  await settled(page);
  S.delay = 120;
  S.events = () => [['phase', { stage: 'plan' }], ['phase', { stage: 'html', mode: 'edit' }], ['html_start', { mode: 'edit' }]].concat(chunks('<<<<<<< SEARCH\n' + 'x'.repeat(4000), 40));
  await page.fill('#ai365RdInput', '제목을 바꿔 줘');
  await page.press('#ai365RdInput', 'Enter');
  await page.waitForSelector('#ai365RhOver.veil:not([hidden])');   // 고치는 동안 미리보기 위에 베일 / a veil over the page while editing
  assert.ok(/HTML 을 고치는 중/.test(await page.$eval('#ai365RdChat', e => e.textContent)));
  await page.click('[data-rh="stop"]');
  await page.waitForFunction(() => document.querySelector('#ai365RhSide [data-rd="send"]'));
  assert.equal(await page.$eval('#ai365RdInput', e => e.value), '제목을 바꿔 줘');
  assert.ok((await page.evaluate(() => window.toasts)).some(m => /멈췄습니다/.test(m)));
  for (let i = 0; i < 60 && !S.closed; i++) await new Promise(r => setTimeout(r, 50));
  assert.ok(S.closed >= 1, 'the server saw the stream dropped');
});

test('an edit turn shows its steps live, then the new page and version; a script error offers a fix request', async (t) => {
  const page = await open(t, { state: { page: PAGE.replace('AI365.fmt(', 'AI365.nope(') } });
  await settled(page);
  await page.waitForSelector('#ai365RhErr .ai365-rh-err');
  assert.ok(/결과물 스크립트 오류/.test(await page.$eval('#ai365RhErr', e => e.textContent)));
  S.delay = 30;
  S.events = (b) => [['phase', { stage: 'plan' }], ['tool', { agent: 'Data Agent', group: '데이터', tool: 'query_data', label: '데이터 조회', ok: true, detail: '', say: '' }],
    ['phase', { stage: 'html', mode: 'edit' }], ['html_start', { mode: 'edit' }]].concat(chunks('<<<<<<< SEARCH\n<h1>지점 매출</h1>\n=======\n<h1>지점별 매출 현황</h1>\n>>>>>>> REPLACE', 20))
    .concat([['done', { session: session({ state: { v: 3, title: '지점 매출 보고서', sources: [SRC], html: PAGE2, summary: '' }, dirty: true,
      versions: [{ n: 1, label: '대시보드 생성', at: '' }, { n: 2, label: 'HTML 수정', at: '2026-12-05T10:05:00' }],
      messages: [{ role: 'user', text: b.message, ts: '' }, { role: 'agent', text: '제목을 바꿨습니다.', trace: [{ agent: 'Visualize Agent', group: 'HTML', tool: 'edit_html', label: 'HTML 수정', ok: true, detail: '', say: '' }], ts: '', ver: 2 }] }),
      reply: '제목을 바꿨습니다.', trace: [], timing: {} }]]);
  await page.click('#ai365RhErr [data-rh="fixerr"]');
  await page.waitForFunction(() => /데이터 조회/.test((document.getElementById('ai365RdChat') || {}).textContent || ''));
  const sent = await page.$eval('#ai365RdChat .ai365-rd-msg.user', e => e.textContent);
  assert.ok(/스크립트 오류/.test(sent) && /고쳐 줘/.test(sent));
  await settled(page);
  const f = await finalFrame(page);
  await f.waitForFunction(() => /지점별 매출 현황/.test(document.body.textContent));
  assert.ok(/V2 · HTML 수정/.test(await page.$eval('[data-rh="vermenu"]', e => e.textContent)));
  assert.equal(await page.$eval('#ai365RhTop [data-rd="save"]', e => e.dataset.rdSst), 'dirty');
});

test('the board viewer mounts a v3 post in the same sandbox, and an old v2 session still opens the chart grid', async (t) => {
  const page = await open(t, { state: { mode: 'v2' } });
  await page.waitForSelector('#ai365RdRoot .ai365-rd-empty, #ai365RdRoot .ai365-rd-grid');
  assert.equal(await page.$('[data-rh-root]'), null);   // 옛 v2 는 옛 화면 / v2 keeps the old screen
  assert.ok(await page.$('.ai365-rd-top [data-rd="more"]'));
  await page.evaluate(({ src, html }) => {
    const el = document.createElement('div'); el.id = 'bv'; document.body.appendChild(el);
    window.__bv = window.AI365_reportDash.viewer.mount(el, { type: 'dashboard', v: 3, title: '게시판 글', html: html, sources: [src], items: [] });
  }, { src: SRC, html: PAGE });
  assert.equal(await page.evaluate(() => window.AI365_reportDash.isV3({ v: 3, html: '' })), true);
  const h = await page.waitForSelector('#bv .ai365-rhv-frame iframe');
  assert.equal(await h.getAttribute('sandbox'), 'allow-scripts');
  const f = await h.contentFrame();
  await f.waitForFunction(() => document.getElementById('total') && document.getElementById('total').textContent === '350');
  assert.ok(/sales/.test(await page.$eval('#bv [data-rdv-src]', e => e.textContent)));
  await page.evaluate(() => window.__bv.destroy());
  assert.equal(await page.$('#bv iframe'), null);
});

test('a page someone else made shows a notice, keeps refresh off, and rebuilds as my page from the data', async (t) => {
  const page = await open(t, { state: { mode: 'foreign' } });
  await page.waitForSelector('#ai365RhPv .ai365-rh-foreign');
  assert.equal(await page.$eval('#ai365RhTop [data-rd="refresh"]', b => b.disabled), true);   // 남의 화면에는 새 데이터를 넣지 않는다 / no fresh data into it
  const f = await finalFrame(page);
  await f.waitForFunction(() => document.getElementById('total') && document.getElementById('total').textContent === '350');
  await page.click('#ai365RhPv [data-rh="rebuild"]');
  await page.waitForFunction(() => !document.querySelector('#ai365RhPv .ai365-rh-foreign'));
  assert.equal(S.lastStream.auto, true);
  await settled(page);
  assert.equal(await page.$eval('#ai365RhTop [data-rd="refresh"]', b => b.disabled), false);
});

test('the streaming preview moves the cleaned nodes instead of re-reading innerHTML, so math, table and xmp cannot revive a handler (mXSS)', async (t) => {
  // 4차 검토: 정리한 DOM 을 innerHTML 로 다시 읽으면 이름공간이 바뀌어 지운 on* 가 되살아났다 / round 4: re-reading the cleaned DOM revived a removed handler
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.goto(base + '/');
  const payloads = ['<math><mtext><table><mglyph><xmp><img src=x onerror="parent.postMessage({hit:\'mxss-xmp\'},\'*\')">',
    '<math><mtext><table><mglyph><noembed><img src=x onerror="parent.postMessage({hit:\'mxss-noembed\'},\'*\')">',
    '<img src=x onerror="parent.postMessage({hit:\'control\'},\'*\')"><p id="ok">미리보기</p>'];
  const hits = await page.evaluate(([shell, list]) => new Promise((resolve) => {
    const got = [], f = document.createElement('iframe');
    f.setAttribute('sandbox', 'allow-scripts');
    window.addEventListener('message', (e) => { if (e.source === f.contentWindow) got.push(e.data && e.data.hit); });
    f.onload = () => { list.forEach((html) => f.contentWindow.postMessage({ type: 'ai365-stream', html }, '*')); setTimeout(() => resolve(got), 900); };
    f.srcdoc = shell;
    document.body.appendChild(f);
  }), [P.rhStreamShell(), payloads]);
  assert.deepEqual(hits, []);
  const preview = page.frames().find((fr) => fr !== page.mainFrame());
  assert.equal(await preview.evaluate(() => (document.getElementById('ok') || {}).textContent), '미리보기');   // 정리한 내용은 그대로 보인다 / the cleaned content still shows
});

test('a link click inside the page does not navigate the frame away (the runtime cancels it)', async (t) => {
  // svg 의 a(xlink:href)도 막는다(2차 검토) / an svg link (xlink:href) is held too (round-2 review)
  const page = await open(t, { state: { page: '<!DOCTYPE html><html><body><a id="l" href="http://127.0.0.1:9/leak">x</a>'
    + '<svg width="40" height="20"><a id="s" xlink:href="http://127.0.0.1:9/leak2"><text x="0" y="15">y</text></a></svg><p id="p">ok</p>'
    + '<script>setTimeout(function () { document.getElementById(\'l\').click();'
    + ' document.getElementById(\'s\').dispatchEvent(new MouseEvent(\'click\', { bubbles: true, cancelable: true }));'
    + ' document.getElementById(\'p\').textContent = \'clicked\'; }, 200);</script></body></html>' } });
  await settled(page);
  const f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('p') || {}).textContent === 'clicked');
  await page.waitForTimeout(1200);
  assert.ok(await page.$('#ai365RhFrame iframe'), 'the frame is still there');   // 이동했다면 지워졌다 / a navigation would have removed it
  assert.equal(await page.$('#ai365RhFrame .ai365-rh-blocked'), null);
});

test('the .html download is one self-contained page: CSP first, the data, Chart.js and Pretendard inlined', async (t) => {
  const page = await open(t);
  await settled(page);
  const [dl] = await Promise.all([page.waitForEvent('download'), page.click('#ai365RhTop [data-rh="download"]')]);
  assert.equal(dl.suggestedFilename(), '지점 매출 보고서.html');
  const file = await dl.path();
  const doc = fs.readFileSync(file, 'utf8');
  assert.ok(doc.indexOf('Content-Security-Policy') > 0 && doc.indexOf('Content-Security-Policy') < doc.indexOf('<script'));
  assert.ok(/<script type="application\/json" id="ai365-data">[^<]*"rows"/.test(doc));
  assert.ok(/@font-face\{font-family:"Pretendard";font-style:normal;font-weight:400;font-display:swap;src:url\(data:font\/woff2;base64,/.test(doc));
  assert.ok(doc.includes('Chart.js v4'));
  assert.ok(doc.includes('<h1>지점 매출</h1>'));
  assert.ok(!/(src|href)\s*=\s*["']?\s*https?:/i.test(doc) && !/url\(\s*["']?\s*https?:/i.test(doc), 'nothing loads from outside');   // Chart.js 주석의 주소는 불러오는 것이 아니다 / URLs in Chart.js comments are not loads
});
