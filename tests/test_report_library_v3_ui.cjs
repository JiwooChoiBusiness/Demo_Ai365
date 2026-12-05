// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_report_library_v3_ui.cjs
// 리소스 센터 › 내 리포트 보관소의 HTML 리포트(v3, 2026-12-05) — 카드는 서버가 데이터로 만든 미리보기라 ▲▼✕(순서 · 지우기)를 두지 않고 안내 한 줄을
// 보인다. 이름 바꾸기와 [리포트 에이전트에서 열기]는 그대로이고, 옛 타일 대시보드는 종전처럼 ▲▼✕ 로 고친다. 목업 전체 + 어댑터를 가짜 원점에 올린
// 격리 브라우저, 보관소 API 는 메모리 스텁(v3 에 타일이 바뀐 PATCH 는 서버처럼 422).
// Run with Playwright on NODE_PATH: node --test tests/test_report_library_v3_ui.cjs
// HTML reports (v3) in Resource Center › My report library: the cards are previews the server computed from the data, so there
// are no reorder or remove buttons, and a one-line note shows instead. Rename and [Open in report agent] stay; an old tile
// dashboard still edits with the buttons. The whole mockup and adapter on a fake origin; the library API is an in-memory stub
// (a v3 PATCH that changes the tiles gets 422, as on the server).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const mockup = fs.readFileSync(path.join(__dirname, '../frontend/ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
const adapter = fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8').replace(/\r\n/g, '\n');
const ORIGIN = 'http://lib.test';
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>');
const NOTE = 'HTML 리포트는 [리포트 에이전트에서 열기]에서 대화로 고칩니다. 아래 카드는 데이터로 만든 미리보기입니다.';
// 서버의 대체 타일 모양(report_html.thumb_items → report_dash.legacy_chart) / the server's stand-in tile shape
const BAR = (x, name, values) => ({ x, xLabel: '', yLabel: '', kind: 'bar', unit: '', stack: false, refs: [], series: [{ name, type: 'bar', values, yAxis: 0 }] });
const V3 = { id: 'p3', created: '2026-12-05T17:04:00', type: 'dashboard', v: 3, title: '지점 매출 보고서', summary: '지점별 매출을 한 장에 정리했습니다',
  html: '<!DOCTYPE html><html><body><h1>지점 매출</h1></body></html>', author: '7', sig: 'x', sources: [],
  items: [{ cid: '', title: '지점 매출', insight: '', chart: BAR(['강남', '광주'], '매출', [35801, 12221]) },
    { cid: '', title: '권역 매출', insight: '', chart: BAR(['수도권', '영남'], '매출', [9190, 5505]) }] };
const OLD = { id: 'p2', created: '2026-11-02T09:00:00', type: 'dashboard', title: '분기 대시보드',
  items: [{ title: '분기 매출', chart: BAR(['1Q', '2Q'], '매출', [9, 13]) }, { title: '월 매출', chart: BAR(['1월', '2월'], '매출', [3, 5]) }] };

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function app(t) {
  const srv = { reports: [JSON.parse(JSON.stringify(V3)), JSON.parse(JSON.stringify(OLD))], patches: [] };
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  t.after(() => page.close());
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  // 리포트 에이전트(static/report_dash.js) 대역 — [리포트 에이전트에서 열기]가 부르는 것만 / a stand-in for the report agent
  await page.addInitScript(() => {
    window.__rdOpened = [];
    window.AI365_reportDash = { isV2: () => false, isV3: d => !!d && d.v === 3, openPost: pid => window.__rdOpened.push(pid), viewer: { mount: () => ({ destroy() {} }) } };
  });
  await page.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), method = req.method(), p = decodeURIComponent(url.pathname);
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (url.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: adapter });
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    if (p === '/api/reports/personal' && method === 'GET') return json({ reports: srv.reports });
    const one = /^\/api\/reports\/personal\/([^/]+)$/.exec(p);
    if (one && method === 'PATCH') {
      const body = JSON.parse(req.postData() || '{}'), cur = srv.reports.find(x => x.id === one[1]);
      srv.patches.push({ id: one[1], report: body.report });
      // 서버 규칙 대역: v3 는 이름만 바꾼다(타일이 바뀌면 422) / the server rule: a v3 post takes a rename only
      if (cur.v === 3 && JSON.stringify(body.report.items) !== JSON.stringify(cur.items)) return json({ detail: 'HTML 대시보드의 구성은 리포트 에이전트에서 고칩니다' }, 422);
      Object.assign(cur, { title: body.report.title, items: body.report.items });
      return json({ report: cur });
    }
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ORIGIN + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => typeof window.AI365_renderWsList === 'function', null, { timeout: 10000 });
  return { page, errors, srv };
}

// 리소스 센터의 [내 리포트 보관소] 카드를 눌러 보관소 창을 연다 / open the library from its Resource Center card
async function openLibrary(page) {
  await page.evaluate(() => { window.AI365_renderWsList(); document.querySelector('[data-myreports]').click(); });
  await page.waitForSelector('#rcMyRepBody [data-myrepopen="p3"]');
}

test('a v3 post shows its data previews without the reorder and remove buttons, with a note, and still renames and opens in the report agent', async t => {
  const { page, errors, srv } = await app(t);
  await openLibrary(page);
  // 목록 카드: 타일 수 대신 'HTML 리포트' / the list card says 'HTML 리포트' instead of a tile count
  const cards = await page.$$eval('#rcMyRepBody > div', els => els.map(e => e.textContent));
  assert.ok(cards[0].includes('HTML 리포트') && !cards[0].includes('타일 2개'), cards[0]);
  assert.ok(cards[1].includes('타일 2개'), cards[1]);
  await page.click('[data-myrepopen="p3"]');
  await page.waitForSelector('[data-myrephtmlnote]');
  assert.equal(await page.$$eval('#rcMyRepBody [data-mydashup], #rcMyRepBody [data-mydashdown], #rcMyRepBody [data-mydashrm]', els => els.length), 0);
  assert.equal(await page.textContent('[data-myrephtmlnote]'), NOTE);
  assert.ok(await page.$$eval('#rcMyRepBody svg', els => els.length) >= 2);           // 미리보기 차트 / the preview charts
  // 이름 바꾸기는 그대로 — 타일은 받은 그대로 보낸다 / rename works and sends the tiles back unchanged
  page.once('dialog', d => d.accept('바꾼 보고서'));
  await page.click('[data-mydashrename="p3"]');
  await page.waitForFunction(() => /바꾼 보고서/.test(document.getElementById('rcMyRepBody').textContent));
  assert.deepEqual(srv.patches.map(x => [x.id, x.report.title, JSON.stringify(x.report.items) === JSON.stringify(V3.items)]), [['p3', '바꾼 보고서', true]]);
  assert.ok(await page.$('[data-myrephtmlnote]'));                                     // 다시 그려도 안내는 그대로 / the note survives the redraw
  // 고치는 길은 [리포트 에이전트에서 열기] / the way to edit it
  await page.click('#rcMyRepBody [data-myrepagent="p3"]');
  assert.deepEqual(await page.evaluate(() => window.__rdOpened), ['p3']);
  assert.deepEqual(errors, []);
});

test('an old tile dashboard keeps the reorder and remove buttons and shows no note', async t => {
  const { page, errors, srv } = await app(t);
  await openLibrary(page);
  await page.click('[data-myrepopen="p2"]');
  await page.waitForSelector('#rcMyRepBody [data-mydashdown="0"]');
  assert.equal(await page.$('[data-myrephtmlnote]'), null);
  assert.equal(await page.$$eval('#rcMyRepBody [data-mydashrm]', els => els.length), 2);
  await page.click('#rcMyRepBody [data-mydashdown="0"]');
  await page.waitForFunction(() => /월 매출[\s\S]*분기 매출/.test(document.getElementById('rcMyRepBody').textContent));
  assert.deepEqual(srv.patches.map(x => [x.id, x.report.items.map(i => i.title)]), [['p2', ['월 매출', '분기 매출']]]);
  assert.deepEqual(errors, []);
});
