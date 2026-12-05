// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_report_html_tools_ui.cjs
// HTML 리포트(상태 v3)의 화면 도구(2026-12-05 사용자 결정): PDF 로 내보내기(잠깐 뜨는 인쇄 전용 iframe → 브라우저 인쇄 창) · 전체 화면 보기 ·
// 오른쪽 칸 [대화 | 데이터] 탭. 작은 HTTP 스텁 서버가 정적 파일과 /api/reports/dash* 를 흉내 낸다(앱 서버 · DB · LLM 없음).
// 브라우저 인쇄 창은 자동화할 수 없어, 인쇄 iframe 의 srcdoc 에 print 대역을 끼운다: 인쇄 직전 화면 사실을 부모에 알리고 beforeprint ·
// afterprint 를 낸다(막힌 인쇄는 beforeprint 없이 돌아온다). Playwright 의 addInitScript 는 샌드박스 srcdoc iframe 에 닿지 않는다.
// Run with Playwright on NODE_PATH: node --test tests/test_report_html_tools_ui.cjs
// The v3 screen tools (user decision 2026-12-05): export to PDF (a short-lived print-only iframe that opens the browser print
// dialog), full screen and the [Chat | Data] side tabs. A small HTTP stub serves the static files and /api/reports/dash*; no app
// server, DB or LLM. The print dialog cannot be automated, so a print double is spliced into the print frame's srcdoc: it reports
// the page facts at print time and fires beforeprint/afterprint (a blocked print returns without beforeprint). Playwright's
// addInitScript does not reach sandboxed srcdoc frames.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const P = require(path.join(ROOT, 'static', 'report_dash.js'));
const S1 = { id: 's1', name: 'Source 1', label: '지점 매출', columns: ['지점', '월', '매출'], rows: [['강남', '2025-01', 120], ['광주', '2025-01', 80], ['강남', '2025-02', 150]],
  types: { 지점: 'text', 월: 'text', 매출: 'number' }, periods: { 월: 'month' }, sql: 'SELECT 지점, 월, 매출 FROM sales', tables: ['sales'], fetched_at: '2026-12-05T10:00:00',
  origin: { kind: 'chat', note: '지점 매출 질문', chat_id: 'c1', clone_of: '' } };
const ROWS2 = [];
for (let i = 0; i < 250; i++) ROWS2.push(['품목' + (i + 1), '2025-' + String(1 + (i % 12)).padStart(2, '0'), 1000 + i]);
const S2 = { id: 's2', name: 'Source 2', label: '품목 상세', columns: ['품목', '월', '수량'], rows: ROWS2, types: { 품목: 'text', 월: 'text', 수량: 'number' },
  periods: { 월: 'month' }, sql: 'SELECT 품목, 월, 수량\nFROM items', tables: ['items'], fetched_at: '2026-12-05T10:05:00', origin: { kind: 'agent', note: '', chat_id: '', clone_of: '' } };
// 탭 3개(ARIA 표시 · 패널은 hidden 으로만 숨김) + 필터 + 접힌 <details> + 숨은 탭의 차트 / three ARIA tabs, a filter, a closed details and a chart in a hidden tab
const TABS = '<!DOCTYPE html><html lang="ko"><head><title>탭 보고서</title><style>body{padding:16px}.panel{padding:8px}.card{border:1px solid #ddd;border-radius:8px;padding:12px}</style></head><body>'
  + '<h1>탭 보고서</h1><label>지점 <select id="f"><option value="">전체</option><option value="강남">강남</option><option value="광주">광주</option></select></label>'
  + '<div role="tablist"><button role="tab" id="t1" aria-controls="p1" aria-selected="true">요약</button><button role="tab" id="t2" aria-controls="p2" aria-selected="false">월별 추이</button>'
  + '<button role="tab" id="t3" aria-controls="p3" aria-selected="false">상세 표</button></div>'
  + '<section role="tabpanel" id="p1" aria-labelledby="t1" class="panel"><div class="card"><b id="total"></b></div><details><summary>설명</summary><p>자세한 설명</p></details></section>'
  + '<section role="tabpanel" id="p2" aria-labelledby="t2" class="panel" hidden><div class="card" style="position:relative;height:220px"><canvas id="c1"></canvas></div></section>'
  + '<section role="tabpanel" id="p3" aria-labelledby="t3" class="panel" hidden><table><thead><tr><th>지점</th><th>월</th><th>매출</th></tr></thead><tbody id="rows"></tbody></table></section>'
  + '<script>function draw() { var f = document.getElementById("f").value, rows = AI365.rows("s1").filter(function (r) { return !f || r["지점"] === f; });'
  + ' document.getElementById("total").textContent = AI365.fmt(AI365.sum(rows, "매출"));'
  + ' var g = AI365.group(rows, "월", "매출"); AI365.chart("c1", { type: "line", data: { labels: g.map(function (d) { return d.key; }), datasets: [{ data: g.map(function (d) { return d.value; }) }] }, options: { maintainAspectRatio: false } });'
  + ' document.getElementById("rows").innerHTML = rows.map(function (r) { return "<tr><td>" + AI365.esc(r["지점"]) + "</td><td>" + AI365.esc(r["월"]) + "</td><td>" + AI365.fmt(r["매출"]) + "</td></tr>"; }).join(""); }'
  + ' document.getElementById("f").addEventListener("change", draw);'
  + ' Array.prototype.forEach.call(document.querySelectorAll("[role=tab]"), function (t) { t.addEventListener("click", function () {'
  + ' Array.prototype.forEach.call(document.querySelectorAll("[role=tab]"), function (x) { var on = x === t; x.setAttribute("aria-selected", on ? "true" : "false"); document.getElementById(x.getAttribute("aria-controls")).hidden = !on; }); }); });'
  + ' AI365.render(draw);</script></body></html>';
// 탭 표시가 없는 페이지 / a page without tab markers
const PLAIN = '<!DOCTYPE html><html><head><title>단순 보고서</title></head><body><h1>단순 보고서</h1><div id="total"></div><details><summary>더 보기</summary><p>숨은 글</p></details>'
  + '<script>AI365.render(function () { document.getElementById("total").textContent = AI365.fmt(AI365.sum(AI365.rows("s1"), "매출")); });</script></body></html>';
const TRACE = [{ agent: 'Data Agent', group: '데이터', tool: 'query_data', label: '데이터 조회', ok: true, detail: '250행', say: '품목별 수량을 조회했습니다.', source: 's2' },
  { agent: 'Visualize Agent', group: 'HTML', tool: 'write_html', label: 'HTML 작성', ok: true, detail: '', say: '' }];
const FAIL = '인쇄 창을 열지 못했습니다. 브라우저에서 인쇄가 막혀 있지 않은지 확인하거나 .html 로 내려받아 인쇄해 주세요.';

// 인쇄 iframe 의 print 대역(srcdoc 에 끼운다) / the print double spliced into the print frame's srcdoc
const PRINT_STUB = String(function (cfg) {
  var W = window, D = document;
  W.print = function () {
    if (cfg.block) return;   // 막힌 인쇄 = beforeprint 없이 돌아온다 / a blocked print returns without beforeprint
    W.dispatchEvent(new Event('beforeprint'));
    var shown = function (el) { return W.getComputedStyle(el).display !== 'none'; };
    var lock = Object.getOwnPropertyDescriptor(W, 'alert'), chart = W.Chart ? W.Chart.getChart(D.getElementById('c1') || D.createElement('canvas')) : null;
    W.parent.postMessage({ type: 'test-print', facts: {
      panels: Array.prototype.map.call(D.querySelectorAll('[role="tabpanel"]'), function (p) { return p.id + (shown(p) ? ':on' : ':off'); }),
      heads: Array.prototype.map.call(D.querySelectorAll('h2.ai365-pr-h'), function (h) { return h.textContent + (h.classList.contains('brk') ? '|new page' : ''); }),
      details: Array.prototype.map.call(D.querySelectorAll('details'), function (d) { return d.open; }),
      tablists: Array.prototype.map.call(D.querySelectorAll('[role="tablist"]'), function (x) { return W.getComputedStyle(x).display; }),
      page: Array.prototype.some.call(D.querySelectorAll('style'), function (s) { return s.textContent.indexOf('@page{size:A4 landscape;margin:10mm;}') >= 0; }),
      filter: (D.getElementById('f') || {}).value || '', total: (D.getElementById('total') || {}).textContent || '',
      animation: W.Chart ? W.Chart.defaults.animation : null, width: W.innerWidth, chartW: chart ? chart.width : 0,
      locked: !!lock && lock.configurable === false && W.alert('x') === undefined && W.confirm('x') === false,
    } }, '*');
    if (!cfg.hold) W.dispatchEvent(new Event('afterprint'));
  };
});

let browser, server, base;
const S = { page: TABS };
function session(over) {
  return Object.assign({ id: 'd1', post_id: null, saved: false, kind: 'dashboard', origin: {}, updated: '', can_undo: false, dirty: false, saved_at: '',
    pending_auto: false, pending_html: false, versions: [{ n: 1, label: '대시보드 생성', at: '2026-12-05T10:06:00' }],
    messages: [{ role: 'user', text: '품목 상세도 넣어 줘', ts: '2026-12-05T10:05:00' }, { role: 'agent', text: '품목 상세를 넣었습니다.', trace: TRACE, ts: '2026-12-05T10:06:00', ver: 1 }],
    state: { v: 3, title: '탭 보고서', sources: [S1, S2], html: S.page, summary: '요약' } }, over);
}
before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    req.on('data', () => {});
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
      if (url === '/api/reports/dash') return json({ session: session() });
      if (url === '/api/reports/dash/d1/refresh') {
        const at = '2026-12-05T11:00:00';
        return json({ session: session({ dirty: true, state: { v: 3, title: '탭 보고서', sources: [Object.assign({}, S1, { fetched_at: at }), Object.assign({}, S2, { fetched_at: at })], html: S.page, summary: '요약' } }),
          refreshed: [{ id: 's1', ok: true, rows: 3 }, { id: 's2', ok: true, rows: 250 }] });
      }
      if (url === '/api/reports/dash/d1/versions/1') {   // 미리보기 버전의 Source 는 이름이 다르다(데이터 탭은 지금 데이터를 보여야 한다) / the preview's sources differ on purpose
        return json({ version: { n: 1, label: '대시보드 생성', at: '2026-12-05T10:06:00' },
          state: { v: 3, title: 'V1 제목', sources: [Object.assign({}, S1, { label: '예전 이름' })], html: S.page.replace('탭 보고서</h1>', 'V1 화면</h1>'), summary: '' } });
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
  Object.assign(S, { page: TABS }, opts.state || {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + '/');
  await page.evaluate((args) => {
    window.toasts = []; window.toast = m => window.toasts.push(String(m));
    window.AI365_KO2EN = {}; window.AI365_EN2KO = {}; window.ai365CurrentLang = () => 'ko'; window.ai365T = ko => ko;
    // 인쇄 iframe 의 srcdoc 에 print 대역을 끼우고 원문 · 속성을 남긴다 / splice the print double into print frames, keeping the original and the attributes
    window.__printDocs = []; window.__printFrames = []; window.__prints = [];
    window.addEventListener('message', e => { if (e.data && e.data.type === 'test-print') window.__prints.push(e.data.facts); });
    const desc = Object.getOwnPropertyDescriptor(HTMLIFrameElement.prototype, 'srcdoc');
    Object.defineProperty(HTMLIFrameElement.prototype, 'srcdoc', { configurable: true, get: desc.get, set: function (v) {
      if (this.getAttribute('sandbox') === 'allow-scripts allow-modals') {
        const el = this;
        window.__printDocs.push(v);
        v = v.replace('<script type="application/json"', '<script>(' + args.stub + ')(' + JSON.stringify(args.cfg) + ');</script><script type="application/json"');
        Promise.resolve().then(() => {   // 부모에 붙은 뒤의 모습 / as attached
          const host = el.parentNode, r = host ? host.getBoundingClientRect() : null, viewer = document.querySelector('#ai365RhFrame iframe');
          window.__printFrames.push({ sandbox: el.getAttribute('sandbox'), ref: el.getAttribute('referrerpolicy'), host: host ? host.className : '', hidden: host ? host.getAttribute('aria-hidden') : '',
            left: r ? r.left : 0, width: r ? r.width : 0, inBody: !!host && host.parentNode === document.body, viewer: viewer ? viewer.getAttribute('sandbox') : '' });
        });
      }
      desc.set.call(this, v);
    } });
  }, { stub: PRINT_STUB, cfg: opts.print || {} });
  await page.addScriptTag({ url: base + '/static/report_dash.js' });
  await page.evaluate(() => window.AI365_reportDash.open({ sources: [], host: 'overlay' }));
  return page;
}
const finalFrame = async (page) => { const h = await page.waitForSelector('#ai365RhFrame iframe'); return h.contentFrame(); };
const facts = async (page, n) => { await page.waitForFunction(k => window.__prints.length >= k, n); return page.evaluate(k => window.__prints[k - 1], n); };
const printDone = (page) => page.waitForFunction(() => !document.querySelector('.ai365-rh-printhost') && !document.querySelector('#ai365RhTop [data-rh="pdf"]').disabled);
const pdfDialog = async (page) => { await page.click('#ai365RhTop [data-rh="pdf"]'); await page.waitForSelector('#ai365RhModal [role="dialog"]'); };
const focused = (page) => page.evaluate(() => (document.activeElement && document.activeElement.dataset && document.activeElement.dataset.rh) || '');

test('only the print frame adds allow-modals, and its document carries the print settings after the CSP', () => {
  assert.equal(P.RH_SANDBOX, 'allow-scripts');
  assert.equal(P.RH_SANDBOX_PRINT, 'allow-scripts allow-modals');
  const doc = P.rhBuildDoc(TABS, Object.assign(P.rhDocData({ title: 't', sources: [S1] }), { print: { mode: 'all', tabs: [0, 1, 2], controls: [{ i: 0, v: '강남' }] } }), {});
  assert.ok(doc.indexOf('Content-Security-Policy') > 0 && doc.indexOf('Content-Security-Policy') < doc.indexOf('<script'));
  const data = JSON.parse(/<script type="application\/json" id="ai365-data">([\s\S]*?)<\/script>/.exec(doc)[1]);
  assert.deepEqual(data.print, { mode: 'all', tabs: [0, 1, 2], controls: [{ i: 0, v: '강남' }] });
});

test('PDF with tabs: the dialog offers all, the visible tab or a pick, and the print frame expands the chosen panels in order', async (t) => {
  const page = await open(t);
  const f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('total') || {}).textContent === '350');
  // 보는 화면에서 둘째 탭 · 필터 '강남' / the viewer shows the second tab with the filter on 강남
  await f.evaluate(() => { document.getElementById('t2').click(); const s = document.getElementById('f'); s.value = '강남'; s.dispatchEvent(new Event('change')); });
  await f.waitForFunction(() => document.getElementById('total').textContent === '270');
  assert.equal(await page.$eval('#ai365RhTop [data-rh="pdf"]', e => e.getAttribute('title')), 'PDF로 내보내기');

  await pdfDialog(page);
  assert.deepEqual(await page.$$eval('#ai365RhModal [data-rh="pdftab"] + span', els => els.map(e => e.textContent)), ['요약', '월별 추이', '상세 표']);
  assert.deepEqual(await page.$$eval('#ai365RhModal [data-rh="pdfmode"]', els => els.map(e => [e.value, e.checked])), [['all', true], ['current', false], ['pick', false]]);
  assert.deepEqual(await page.$$eval('#ai365RhModal [data-rh="pdftab"]', els => els.map(e => e.disabled)), [true, true, true]);
  assert.equal(await focused(page), 'pdfgo');
  await page.click('#ai365RhModal [data-rh="pdfmode"][value="pick"]');
  assert.deepEqual(await page.$$eval('#ai365RhModal [data-rh="pdftab"]', els => els.map(e => e.disabled)), [false, false, false]);
  for (const i of [0, 1, 2]) await page.click('#ai365RhModal [data-rh="pdftab"][value="' + i + '"]');
  assert.equal(await page.$eval('#ai365RhModal [data-rh="pdfgo"]', e => e.disabled), true);   // 하나도 고르지 않으면 열 수 없다 / nothing picked, nothing to print
  await page.keyboard.press('Escape');
  assert.equal(await page.$('#ai365RhModal [role="dialog"]'), null);
  assert.equal(await focused(page), 'pdf');   // 초점은 연 버튼으로 / focus returns to the opener
  assert.equal(await page.evaluate(() => window.__printDocs.length), 0);

  // 탭 전부 / all tabs
  await pdfDialog(page);
  await page.click('#ai365RhModal [data-rh="pdfgo"]');
  const all = await facts(page, 1);
  assert.deepEqual(all.panels, ['p1:on', 'p2:on', 'p3:on']);
  assert.deepEqual(all.heads, ['요약', '월별 추이|new page', '상세 표|new page']);
  assert.deepEqual(all.details, [true]);
  assert.deepEqual(all.tablists, ['none']);
  assert.equal(all.page, true);
  assert.equal(all.filter, '강남');   // 지금 필터 값 그대로 / the current filter value
  assert.equal(all.total, '270');
  assert.equal(all.animation, false);
  assert.equal(all.width, 1047);   // A4 가로 인쇄 폭 / the A4 landscape print width
  assert.ok(all.chartW > 500, 'the chart of the hidden tab is re-sized: ' + all.chartW);
  assert.equal(all.locked, true);   // 결과물의 alert · confirm 은 묶인 빈 함수 / the page's alert and confirm are locked no-ops
  const fr = (await page.evaluate(() => window.__printFrames))[0];
  assert.deepEqual(fr, { sandbox: 'allow-scripts allow-modals', ref: 'no-referrer', host: 'ai365-rh-printhost', hidden: 'true', left: -20000, width: 1047, inBody: true, viewer: 'allow-scripts' });
  const doc = await page.evaluate(() => window.__printDocs[0]);
  assert.ok(/^<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy"/.test(doc));
  const data = JSON.parse(/<script type="application\/json" id="ai365-data">([\s\S]*?)<\/script>/.exec(doc)[1]);
  assert.deepEqual(data.print, { mode: 'all', tabs: [0, 1, 2], controls: [{ i: 0, v: '강남' }] });
  assert.deepEqual(data.sources.map(s => s.id), ['s1', 's2']);
  await printDone(page);   // afterprint 뒤 iframe 과 자리를 치운다 / removed after afterprint

  // 지금 보이는 탭만 / only the visible tab
  await pdfDialog(page);
  await page.click('#ai365RhModal [data-rh="pdfmode"][value="current"]');
  await page.click('#ai365RhModal [data-rh="pdfgo"]');
  const cur = await facts(page, 2);
  assert.deepEqual(cur.panels, ['p1:off', 'p2:on', 'p3:off']);
  assert.deepEqual(cur.heads, ['월별 추이']);
  await printDone(page);

  // 탭 골라서(요약 · 상세 표) / a pick
  await pdfDialog(page);
  await page.click('#ai365RhModal [data-rh="pdfmode"][value="pick"]');
  await page.click('#ai365RhModal [data-rh="pdftab"][value="1"]');
  await page.click('#ai365RhModal [data-rh="pdfgo"]');
  const pick = await facts(page, 3);
  assert.deepEqual(pick.panels, ['p1:on', 'p2:off', 'p3:on']);
  assert.deepEqual(pick.heads, ['요약', '상세 표|new page']);
  await printDone(page);
  assert.deepEqual(await page.evaluate(() => window.toasts), []);
  // 보는 화면은 그대로(인쇄는 따로 만든 iframe 에서만) / the viewer is untouched
  assert.equal(await f.evaluate(() => [document.getElementById('p1').hidden, document.getElementById('p2').hidden, !!document.querySelector('.ai365-pr-h')].join()), 'true,false,false');
});

test('a page without tab markers prints as it looks without the dialog, and a blocked print says so and cleans up', async (t) => {
  const page = await open(t, { state: { page: PLAIN } });
  const f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('total') || {}).textContent === '350');
  await page.click('#ai365RhTop [data-rh="pdf"]');
  const plain = await facts(page, 1);
  assert.equal(await page.$('#ai365RhModal [role="dialog"]'), null);   // 탭이 없으면 대화 상자 없이 / no tabs, no dialog
  assert.deepEqual(plain.heads, []);
  assert.deepEqual(plain.details, [false]);   // 보이는 그대로 / as it looks
  assert.equal(plain.page, true);
  assert.equal(plain.total, '350');
  const data = JSON.parse(/<script type="application\/json" id="ai365-data">([\s\S]*?)<\/script>/.exec(await page.evaluate(() => window.__printDocs[0]))[1]);
  assert.equal(data.print.mode, 'page');
  await printDone(page);

  const blocked = await open(t, { state: { page: PLAIN }, print: { block: true } });
  const g = await finalFrame(blocked);
  await g.waitForFunction(() => (document.getElementById('total') || {}).textContent === '350');
  await blocked.click('#ai365RhTop [data-rh="pdf"]');
  await blocked.waitForFunction(m => window.toasts.indexOf(m) >= 0, FAIL);
  await printDone(blocked);
  assert.equal(await blocked.evaluate(() => window.__printDocs.length), 1);
});

test('full screen shows only the report through the Fullscreen API, keeps the frame, and falls back to a fixed overlay', async (t) => {
  const page = await open(t);
  const f = await finalFrame(page);
  await f.waitForFunction(() => (document.getElementById('total') || {}).textContent === '350');
  await f.evaluate(() => { window.__mark = 7; });
  const ifr = await page.$('#ai365RhFrame iframe');
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.hidden), true);
  await page.click('[data-rh-tab="code"]');
  await page.click('#ai365RhTop [data-rh="full"]');
  await page.waitForFunction(() => document.fullscreenElement && document.fullscreenElement.id === 'ai365RhStage');
  assert.equal(await page.$eval('#ai365RhFrame', e => e.hidden), false);   // 코드 탭이었어도 결과물을 보인다 / the result shows even from the code tab
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.hidden), false);
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.textContent), '전체 화면 끝내기');
  assert.equal(await f.evaluate(() => window.__mark), 7);
  assert.equal(await ifr.evaluate(el => el.isConnected), true);
  await page.click('.ai365-rh-fsx');
  await page.waitForFunction(() => !document.fullscreenElement);
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.hidden), true);

  // Fullscreen API 가 거절되면 CSS 고정 겹침, Esc 로 돌아온다(패널은 닫히지 않는다) / a refused API falls back to a fixed overlay; Esc returns, the panel stays
  await page.evaluate(() => { Element.prototype.requestFullscreen = function () { return Promise.reject(new Error('denied')); }; });
  await page.click('#ai365RhTop [data-rh="full"]');
  await page.waitForSelector('#ai365RhStage.ai365-rh-fs');
  assert.deepEqual(await page.$eval('#ai365RhStage', e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }), [0, 0, 1440, 900]);
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.hidden), false);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('#ai365RhStage.ai365-rh-fs'));
  assert.equal(await page.$eval('.ai365-rh-fsx', e => e.hidden), true);
  assert.ok(await page.$('[data-rh-root]'));
  assert.equal(await f.evaluate(() => window.__mark), 7);   // 다시 불러오지 않았다 / never reloaded
  assert.equal(await ifr.evaluate(el => el.isConnected), true);
});

test('the data tab lists the sources, opens one from the tool tree, and shows kinds, read-only SQL with copy and a 200-row table', async (t) => {
  const page = await open(t);
  await finalFrame(page);
  assert.deepEqual(await page.$$eval('#ai365RhSide [data-rh-stab]', els => els.map(e => [e.textContent, e.getAttribute('aria-selected')])), [['대화', 'true'], ['데이터', 'false']]);
  await page.fill('#ai365RdInput', '초안 요청');
  // 도구 트리의 '데이터 조회' 줄만 링크(write_html 줄은 아니다) / only the data row of the tool tree is a link
  assert.deepEqual(await page.$$eval('#ai365RdChat .tn.leaf', els => els.map(e => [e.querySelector('.lb').textContent, e.classList.contains('lk'), e.getAttribute('data-rh-src')])),
    [['데이터 조회', true, 's2'], ['HTML 작성', false, null]]);
  await page.click('#ai365RdChat .tn.leaf.lk');
  await page.waitForSelector('#ai365RhData');
  assert.equal(await page.$eval('[data-rh-stab="data"]', e => e.getAttribute('aria-selected')), 'true');
  assert.deepEqual(await page.$$eval('.ai365-rh-dsrc .hd', els => els.map(e => e.getAttribute('aria-expanded'))), ['false', 'true']);
  assert.ok(/마지막 조회\s*10:05/.test(await page.$eval('.ai365-rh-dhead', e => e.textContent)));
  assert.ok(await page.$('.ai365-rh-dhead [data-rd="refresh"]:not([disabled])'));
  const heads = await page.$$eval('.ai365-rh-dsrc .hd', els => els.map(e => e.textContent));
  assert.ok(/^지점 매출3행· 3열· 2026-12-05 10:00채팅 답변 · 지점 매출 질문$/.test(heads[0]), heads[0]);
  assert.ok(/^품목 상세250행· 3열· 2026-12-05 10:05리포트 에이전트 조회$/.test(heads[1]), heads[1]);
  assert.deepEqual(await page.$$eval('[data-rh-srcbox="s2"] .col', els => els.map(e => e.textContent)), ['품목글자', '월기간(월)', '수량숫자']);
  assert.ok(/원본 테이블\s*items/.test(await page.$eval('[data-rh-srcbox="s2"] .tbls', e => e.textContent)));
  assert.equal(await page.$eval('[data-rh-srcbox="s2"] pre', e => e.textContent), 'SELECT 품목, 월, 수량\nFROM items');
  assert.equal(await page.$('#ai365RhData textarea, #ai365RhData [contenteditable]'), null);   // SQL 은 읽기 전용 / the SQL is read-only
  await page.click('[data-rh-srcbox="s2"] [data-rh="sqlcopy"]');
  await page.waitForFunction(() => window.toasts.indexOf('복사했습니다.') >= 0);

  // [표 보기] = 넓은 대화 상자, 처음 200행 + 안내 / the wide table dialog: the first 200 rows and a note
  await page.click('[data-rh-srcbox="s2"] [data-rh="srctable"]');
  await page.waitForSelector('#ai365RhModal .ai365-rh-mbox.wide');
  assert.equal(await page.$$eval('#ai365RhModal tbody tr', els => els.length), 200);
  assert.ok(/처음 200행만 보입니다/.test(await page.$eval('#ai365RhModal .note', e => e.textContent)));
  assert.ok(await page.$eval('#ai365RhModal .ai365-rh-mbox', e => e.getBoundingClientRect().width) > 1000);
  await page.keyboard.press('Escape');
  assert.equal(await page.$('#ai365RhModal .ai365-rh-mbox'), null);
  assert.equal(await focused(page), 'srctable');
  await page.click('[data-rh-srcbox="s1"] .hd');
  await page.click('[data-rh-srcbox="s1"] [data-rh="srctable"]');
  assert.equal(await page.$$eval('#ai365RhModal tbody tr', els => els.length), 3);
  assert.equal(await page.$('#ai365RhModal .note'), null);
  // 안에서 끌어 바깥에서 놓으면 닫히지 않는다 → ✕ 로 닫고, 다시 열어 바깥을 누르면 닫힌다 / a drag out of the box keeps it; ✕ closes; a backdrop click closes
  const backdrop = await page.$eval('#ai365RhModal .ai365-rh-modal', e => { const r = e.getBoundingClientRect(); return { x: r.x + 6, y: r.y + 6 }; });
  const cell = await page.$eval('#ai365RhModal tbody td', e => { const r = e.getBoundingClientRect(); return { x: r.x + 5, y: r.y + 5 }; });
  await page.mouse.move(cell.x, cell.y);
  await page.mouse.down();
  await page.mouse.move(backdrop.x, backdrop.y);
  await page.mouse.up();
  assert.ok(await page.$('#ai365RhModal .ai365-rh-mbox'));
  await page.click('#ai365RhModal [data-rh="tablex"]');
  assert.equal(await page.$('#ai365RhModal .ai365-rh-mbox'), null);
  await page.click('[data-rh-srcbox="s1"] [data-rh="srctable"]');
  await page.mouse.click(backdrop.x, backdrop.y);
  assert.equal(await page.$('#ai365RhModal .ai365-rh-mbox'), null);

  // 데이터 탭의 새로고침 = 머리줄 새로고침과 같다, 펼친 것은 그대로 / the data tab's refresh matches the header one; opened sources stay open
  await page.click('.ai365-rh-dhead [data-rd="refresh"]');
  await page.waitForFunction(() => /11:00/.test(document.querySelector('.ai365-rh-dhead').textContent));
  assert.deepEqual(await page.$$eval('.ai365-rh-dsrc .hd', els => els.map(e => e.getAttribute('aria-expanded'))), ['true', 'true']);
  assert.ok(await page.$('#ai365RhTop [data-rd="refresh"]'));   // 머리줄 새로고침도 남는다 / the header refresh stays

  // 대화로 돌아가면 쓰던 글이 남아 있고, 그 줄은 Enter 로도 열린다 / back in the chat the draft is kept; Enter opens the row too
  await page.click('[data-rh-stab="chat"]');
  assert.equal(await page.$eval('#ai365RdInput', e => e.value), '초안 요청');
  await page.focus('#ai365RdChat .tn.leaf.lk');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#ai365RhData');

  // 버전 미리보기 중에도 데이터 탭은 지금 데이터 / during a version preview the data tab shows the current data
  await page.click('[data-rh="vermenu"]');
  await page.click('[data-rh-ver="1"]');
  await page.waitForSelector('.ai365-rd-pvbar');
  assert.deepEqual(await page.$$eval('.ai365-rh-dsrc .tx b', els => els.map(e => e.textContent)), ['지점 매출', '품목 상세']);
  assert.ok(await page.$('.ai365-rh-dhead [data-rd="refresh"][disabled]'));   // 미리보기 중에는 새로고침 없음 / no refresh while previewing

  // 폭 380px 와 접기는 그대로 / the 380px width and folding stay
  assert.equal(await page.$eval('#ai365RhSide', e => getComputedStyle(e).width), '380px');
  await page.click('#ai365RhSide [data-rh="side"]');
  assert.equal(await page.$eval('[data-rh-root]', e => e.classList.contains('side-off')), true);
  await page.click('#ai365RhTop [data-rh="side"]');
  assert.equal(await page.$eval('[data-rh-stab="data"]', e => e.getAttribute('aria-selected')), 'true');
});
