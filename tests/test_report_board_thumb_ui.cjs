// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_report_board_thumb_ui.cjs
// 게시판 카드의 HTML 리포트(v3, 2026-12-05) 미리보기 — 대체 타일 대신 실제 화면을 작게 그린다: 뷰어와 같은 샌드박스 iframe(report_dash.js thumb.mount),
// 가상 폭 1200px 을 카드에 맞게 줄이고 누를 수 없게, 보일 때만 붙이고 동시에 둘까지, 그려지기 전에는 뼈대, 처음 그리다 오류가 나거나 런타임이 없으면
// 종전 대체 타일. 목업 전체 + 어댑터 + report_dash.js 를 가짜 원점에 올린 격리 브라우저, 게시판 API 는 메모리 스텁(정적 파일은 저장소에서).
// Run with Playwright on NODE_PATH: node --test tests/test_report_board_thumb_ui.cjs
// v3 board cards preview the real page instead of the stand-in tiles: the viewer's sandboxed iframe (report_dash.js thumb.mount),
// rendered 1200px wide and scaled to the card without pointer events, mounted only when visible and two at a time, a skeleton until
// drawn, and the former stand-in tiles when the first draw errors or the runtime is missing. The whole mockup, adapter and
// report_dash.js on a fake origin; the board API is an in-memory stub (static files come from the repository).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const mockup = fs.readFileSync(path.join(ROOT, 'frontend/ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
const ORIGIN = 'http://thumb.test';
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script><script src="/static/report_dash.js"></script></body>');
const SRC = { id: 's1', label: '지점 매출', columns: ['지점', '매출'], rows: [['강남', 120], ['광주', 80]], types: { 지점: 'text', 매출: 'number' }, sql: 'SELECT 1',
  tables: ['sales'], fetched_at: '2026-12-05T10:00:00', origin: { kind: 'chat', note: '', chat_id: '', clone_of: '' } };
const TILE = { cid: '', title: '지점 매출', insight: '', chart: { x: ['강남', '광주'], xLabel: '지점', yLabel: '', kind: 'bar', unit: '', stack: false, refs: [],
  series: [{ name: '매출', type: 'bar', values: [120, 80], yAxis: 0 }] } };
const PAGE = '<!DOCTYPE html><html lang="ko"><head><title>지점 매출 보고서</title><style>body{padding:24px}h1{font-size:40px}</style></head><body>'
  + '<h1 id="h">지점 매출 보고서</h1><div id="total"></div><div style="position:relative;height:300px"><canvas id="c1"></canvas></div>'
  + '<script>AI365.render(function () { var rows = AI365.rows(\'s1\'); document.getElementById(\'total\').textContent = AI365.fmt(AI365.sum(rows, \'매출\'));'
  + ' AI365.chart(\'c1\', { type: \'bar\', data: { labels: rows.map(function (r) { return r[\'지점\']; }), datasets: [{ data: rows.map(function (r) { return r[\'매출\']; }) }] },'
  + ' options: { maintainAspectRatio: false, animation: false } }); });</script></body></html>';
const BROKEN = '<!DOCTYPE html><html><body><h1>깨진 화면</h1><script>AI365.render(function () { throw new Error(\'boom\'); });</script></body></html>';
function v3(id, title, html) {
  return { id, board: 'me:', kind: 'dashboard', title, summary: '지점별 매출을 한 장에 정리했습니다', author: { id: '', name: '' }, created: '2026-12-05T10:00:00',
    data: { type: 'dashboard', v: 3, title, html, summary: '', author: '7', sig: 'x', sources: [SRC], items: [TILE] } };
}
const OLD = { id: 'old', board: 'me:', kind: 'dashboard', title: '옛 대시보드', summary: '', author: { id: '', name: '' }, created: '2026-11-01T10:00:00',
  data: { type: 'dashboard', items: [TILE, TILE] } };

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function app(t, posts, init) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  t.after(() => page.close());
  const errors = [], urls = [];
  page.on('pageerror', e => errors.push(e.message));
  if (init) await page.addInitScript(init);
  await page.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), p = decodeURIComponent(url.pathname);
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (url.origin !== ORIGIN) return route.abort();   // 바깥으로는 아무것도 / nothing leaves
    urls.push(req.method() + ' ' + p);
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p.indexOf('/static/') === 0) {
      const file = path.join(ROOT, p);
      if (!file.startsWith(path.join(ROOT, 'static')) || !fs.existsSync(file)) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ status: 200, contentType: p.endsWith('.js') ? 'application/javascript; charset=utf-8' : 'application/octet-stream', body: fs.readFileSync(file) });
    }
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    if (p === '/api/boards') return json({ boards: [{ id: 'all', name: '전체 게시판', count: 0, mine: true, canManage: true, canPost: false }], me: { id: 'me:', name: '내 보관소', count: posts.length } });
    if (p === '/api/boards/feed') return json({ posts: url.searchParams.get('scope') === 'recent' ? posts.slice(0, 3) : [] });
    if (/^\/api\/boards\/me:[^/]*\/posts$/.test(p)) return json({ posts });
    const one = /^\/api\/boards\/posts\/([^/]+)$/.exec(p);
    if (one) return json({ post: posts.find((x) => x.id === one[1]), canManage: true, own: true, board_name: '내 보관소' });
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ORIGIN + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => typeof window.AI365_openBoard === 'function' && window.AI365_reportDash && window.AI365_reportDash.thumb, null, { timeout: 15000 });
  return { page, errors, urls };
}
async function openLibrary(page) {
  await page.evaluate(() => window.AI365_openBoard());
  await page.waitForSelector('#ai365BdRecent .ai365-bd-card');
  await page.click('[data-bd-go="me"]');
  await page.waitForSelector('#ai365BdList .ai365-bd-card');
}
const thumbFrame = async (page, id) => (await page.waitForSelector('[data-bd-rh="' + id + '"].ai365-rht-ok iframe', { timeout: 15000 })).contentFrame();

test('a v3 card shows the real page scaled down in the sandboxed frame; a broken page and an old dashboard keep the stand-in tiles', async (t) => {
  const { page, errors, urls } = await app(t, [v3('v3ok', '지점 매출 보고서', PAGE), v3('v3bad', '깨진 보고서', BROKEN), OLD]);
  await openLibrary(page);
  // 그려지기 전에는 뼈대 / a skeleton until it draws
  assert.ok(await page.$('[data-bd-rh="v3ok"] .ai365-bd-rhsk'));
  const frame = await thumbFrame(page, 'v3ok');
  await frame.waitForFunction(() => /지점 매출 보고서/.test((document.getElementById('h') || {}).textContent || '') && /200/.test(document.getElementById('total').textContent));
  const info = await page.$eval('[data-bd-rh="v3ok"]', (el) => {
    const box = el.querySelector('.ai365-rht-box'), ifr = el.querySelector('iframe');
    return { sandbox: ifr.getAttribute('sandbox'), pe: getComputedStyle(ifr).pointerEvents, boxW: box.style.width, scale: box.style.transform,
      tab: ifr.getAttribute('tabindex'), sk: getComputedStyle(el.querySelector('.ai365-bd-rhsk')).display, card: el.closest('.ai365-bd-card') !== null };
  });
  assert.equal(info.sandbox, 'allow-scripts');                        // 뷰어와 같은 샌드박스(allow-same-origin 없음) / the viewer's sandbox
  assert.equal(info.pe, 'none');
  assert.equal(info.boxW, '1200px');
  assert.ok(/^scale\(0\.\d+\)$/.test(info.scale), info.scale);         // 카드 폭에 맞게 줄였다 / scaled to the card
  assert.deepEqual([info.tab, info.sk, info.card], ['-1', 'none', true]);
  // 처음 그리다 오류 → 대체 타일, 옛 대시보드 → 대체 타일 그대로 / a first-draw error falls back; the old dashboard is unchanged
  await page.waitForFunction(() => !document.querySelector('[data-bd-rh="v3bad"]'));
  const cards = await page.$$eval('#ai365BdList .ai365-bd-card', (els) => els.map((c) => ({ id: c.getAttribute('data-bd-open'), stand: !!c.querySelector('.ai365-bd-thumb.dash svg'), frames: c.querySelectorAll('iframe').length })));
  assert.deepEqual(cards, [{ id: 'v3ok', stand: false, frames: 1 }, { id: 'v3bad', stand: true, frames: 0 }, { id: 'old', stand: true, frames: 0 }]);
  // 미리보기는 데이터를 새로 받지 않는다(새로고침 · 조회 요청 없음) / the preview never fetches data
  assert.deepEqual(urls.filter((u) => /\/api\/reports/.test(u)), []);
  // 카드를 누르면 그대로 상세가 열린다(미리보기는 누를 수 없다) / clicking the card still opens the detail
  await page.click('[data-bd-open="v3ok"]', { position: { x: 120, y: 120 } });
  await page.waitForSelector('#ai365BdRdv');
  assert.equal(await page.$('[data-bd-rh]'), null);                    // 목록의 미리보기는 치웠다 / the list previews are gone
  assert.deepEqual(errors, []);
});

test('previews load at most two at a time, and without the runtime the v3 card keeps the stand-in tiles', async (t) => {
  const posts = [1, 2, 3, 4, 5].map((i) => v3('p' + i, '보고서 ' + i, PAGE));
  const { page, errors } = await app(t, posts, () => {
    // thumb.mount 를 감싸 동시에 그리는 수를 센다 / wrap thumb.mount to count concurrent loads
    window.__thumb = { now: 0, max: 0, done: 0 };
    const wrap = () => {
      const R = window.AI365_reportDash;
      if (!R || !R.thumb || R.thumb.__wrapped) return;
      const orig = R.thumb.mount;
      R.thumb.mount = function (el, data, o) {
        const s = window.__thumb; s.now++; s.max = Math.max(s.max, s.now);
        let open = true;
        const end = (f) => function () { if (open) { open = false; s.now--; s.done++; } if (f) f(); };
        const h = orig(el, data, { onReady: end(o.onReady), onFail: end(o.onFail) });
        // 그리던 중에 내리면(첫 화면에서 목록으로 옮김) 그 자리도 끝난 것으로 / a mount dropped while loading frees its slot too
        return { destroy: function () { if (open) { open = false; s.now--; } h.destroy(); } };
      };
      R.thumb.__wrapped = true;
    };
    document.addEventListener('DOMContentLoaded', wrap);
    window.addEventListener('load', wrap);
  });
  await openLibrary(page);
  // 첫 화면의 최근 항목도 먼저 그리기 시작하므로, 목록의 다섯 장이 다 그려질 때까지 기다린다 / the hub's recent cards start first, so wait for all five list previews
  await page.waitForFunction(() => document.querySelectorAll('#ai365BdList .ai365-rht-ok iframe').length === 5, null, { timeout: 30000 });
  const max = await page.evaluate(() => window.__thumb.max);
  assert.ok(max >= 1 && max <= 2, 'at most two previews load at once: ' + max);
  // 런타임이 없으면(미리보기 기능이 없는 옛 report_dash) 대체 타일 / without the runtime's thumb the stand-in tiles stay
  await page.evaluate(() => { delete window.AI365_reportDash.thumb; window.AI365_openBoard(); });
  await page.click('[data-bd-go="me"]');
  await page.waitForFunction(() => document.querySelectorAll('#ai365BdList .ai365-bd-card').length === 5 && !document.querySelector('#ai365BdList iframe'));
  assert.equal(await page.$$eval('#ai365BdList .ai365-bd-thumb.dash svg', (els) => els.length), 5);
  assert.deepEqual(errors, []);
});
