// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_home_report_tab_ui.cjs
// 홈의 리포트 에이전트 탭(2026-12-04 사용자 지시): 홈 머리줄 알약 = [그룹웨어 에이전트 | 리포트 에이전트 | 보안 에이전트], 리포트 에이전트 = 부모 앱의 게시판.
// 목업 + 어댑터 + 홈 iframe(app/main.py 와 같은 주입)을 가짜 원점에 올리고 API 는 메모리 스텁으로 둔다. 본다: 홈 알약 → 부모 메시지 → 같은 머리줄의
// 게시판(HOME 은 켜진 채, 제목 · 알약 자리 · 모양이 홈과 같다) · 게시판 머리줄 알약 → 그 화면의 홈 · 사이드바 HOME 과 뷰애즈 재알림은 고른 화면을
// 그대로 둔다 · 다른 곳에서 온 같은 메시지는 듣지 않는다 · 새 글 수가 두 알약에 함께 뜬다 · 전자결재 위젯은 남고 › 단추는 연동 전 안내 · 영어.
// Run with Playwright on NODE_PATH: node --test tests/test_home_report_tab_ui.cjs
// The home's Report Agent tab (user request 2026-12-04): the home header pills are [Groupware Agent | Report Agent | Security Agent] and
// Report Agent is the parent app's boards. The mockup, the adapter and the home iframe (injected as app/main.py does) run on a fake
// origin with in-memory API stubs. Covered: home pill → parent message → the boards under the same header (HOME stays selected; title,
// pill position and look match the home); a boards header pill → the home on that screen; the sidebar HOME and a view-as
// re-announcement keep the picked screen; the same message from anywhere else is ignored; the new-post count shows on both pills; the
// e-Approval widget stays and its › button shows the pre-integration notice; English.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const ORIGIN = 'http://rt.test';
const MIME = { '.js': 'application/javascript', '.css': 'text/css', '.woff2': 'font/woff2' };
// = app/main.py 의 /home 주입 순서 / the injection order of /home in app/main.py
const INJECT = '<script src="/static/report_dash.js"></script><script src="/static/home_dash.js"></script><script src="/static/widget_agent.js"></script>' +
  '<script src="/static/home-live.js"></script></body>';
const sz = a => ({ w: a[0], h: a[1], min_w: a[2], max_w: a[3], min_h: a[4], max_h: a[5] });
// 홈 격자: 날씨 · 조직도 · 전자결재(서버 크기 = app/home_widgets.SIZES; 그룹웨어 게시판 위젯은 2026-12-04 에 없앴다)
// the home grid: weather, org chart, e-Approval (the server's sizes; the groupware board widget went on 2026-12-04)
const WIDGETS = [
  { key: 'wx', kind: 'builtin', name: '오늘의 날씨', locked: true, size: sz([1, 1, 1, 2, 1, 1]) },
  { key: 'org', kind: 'builtin', name: '조직도', size: sz([1, 2, 1, 3, 2, 3]) },
  { key: 'eap', kind: 'builtin', name: '전자결재', size: sz([1, 2, 1, 2, 1, 3]) },
];
const CONFIG = { saved: true, layout_type: '1:1:1', items: [{ widget_key: 'wx', x: 0, y: 0, w: 1, h: 1 }, { widget_key: 'org', x: 1, y: 0, w: 1, h: 2 }, { widget_key: 'eap', x: 2, y: 0, w: 1, h: 2 }] };

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function until(fn, what) { for (let i = 0; i < 300; i++) { if (await fn()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }

// 앱(목업 + 어댑터)을 열고 사이드바 HOME 으로 홈 iframe 까지 / open the app (mockup + adapter) and the home iframe through the sidebar HOME
async function app(t, opts) {
  opts = opts || {};
  const srv = { unread: opts.unread || 0, homeReads: 0 };
  const mockup = fs.readFileSync(path.join(ROOT, 'frontend', 'ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route('**/*', route => {
    const req = route.request(), u = new URL(req.url()), p = decodeURIComponent(u.pathname);
    const json = (d, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(d) });
    if (u.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>') });
    if (p === '/home') {
      const html = fs.readFileSync(path.join(ROOT, 'frontend', 'ai365-home.html'), 'utf8').replace(/<head>/, '<head><script src="/static/kst.js"></script>').replace('</body>', INJECT);
      return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html });
    }
    if (p.startsWith('/static/')) {
      const f = path.join(ROOT, p);
      return fs.existsSync(f) ? route.fulfill({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) }) : route.fulfill({ status: 404, body: '' });
    }
    if (p === '/api/home/dashboard') { srv.homeReads++; return json({ layout_options: [], config: JSON.parse(JSON.stringify(CONFIG)), widgets: WIDGETS }); }
    if (p.startsWith('/api/access/effective/')) return json({ super: true });
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    if (p === '/api/boards/notifications') return json({ unread: srv.unread, notifications: [] });
    if (p === '/api/boards') return json({ boards: [{ id: 'all', name: '전체 게시판', count: 0, mine: true, canManage: true, canPost: false }], me: { id: 'me:', name: '내 보관소', count: 0 } });
    if (p === '/api/boards/feed') return json({ posts: [] });
    if (p === '/api/collections') return json({ collections: [] });
    if (p.startsWith('/api/security')) return json({});
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.addInitScript(lang => { try { localStorage.setItem('ai365_lang', lang); } catch (e) {} }, opts.lang || 'ko');
  await page.goto(ORIGIN + '/');
  await page.waitForFunction(() => typeof window.AI365_openHome === 'function' && typeof window.AI365_openBoard === 'function' && !!document.getElementById('navHome'));
  await page.click('#navHome');
  const frame = await (await page.waitForSelector('#ai365GwFrame')).contentFrame();
  await frame.waitForFunction(() => window.AI365_homeDash && window.AI365_homeDash.state() && document.body.classList.contains('entry-tab'));
  // 부모는 iframe 이 다 뜬 뒤 진입을 알리고 홈은 그때 배치를 다시 읽는다(처음 + 알림 = 두 번) / the parent announces after load and the home re-reads (first + notice = two reads)
  await until(() => srv.homeReads >= 2, 'entry notice');
  return { page, frame, srv };
}
const pills = (loc) => loc.evaluateAll(bs => bs.map(b => [b.childNodes[0].nodeValue.trim(), b.dataset.seg || b.dataset.bdSeg, b.classList.contains('on')]));
const active = page => page.$$eval('main.main > .view.active', vs => vs.map(v => v.id));
const selected = page => page.$$eval('.nav-item.selected', es => es.map(e => e.id));

test('홈 알약 [리포트 에이전트] → 같은 머리줄의 게시판(HOME 선택 그대로, 제목 · 알약 자리와 모양이 홈과 같다), 게시판 머리줄 알약 → 그 화면의 홈 / the home pill opens the boards under the same header (HOME kept; title, pills placed and drawn like the home) and the boards pills go back to the home on that screen', async t => {
  const { page, frame } = await app(t);
  // 사이드바에 [게시판] 없음, HOME 선택 / no boards item in the sidebar; HOME selected
  assert.equal(await page.$('#ai365BoardNav'), null);
  assert.deepEqual(await selected(page), ['navHome']);
  assert.deepEqual(await pills(frame.locator('#agentSeg .seg-btn')), [['그룹웨어 에이전트', 'gw', true], ['리포트 에이전트', 'report', false], ['보안 에이전트', 'sec', false]]);
  // 홈 머리줄의 자리 · 모양(iframe 좌표 = 앱 본문 좌표) / the home header's place and look (iframe coordinates = the app body's)
  const homeGeo = await frame.evaluate(() => {
    const r = el => { const b = el.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.height)]; };
    const cs = (el, ps) => ps.map(p => getComputedStyle(el).getPropertyValue(p));
    const P = ['height', 'padding-left', 'font-size', 'line-height', 'font-weight', 'background-color', 'color', 'border-top-left-radius'];
    return { title: r(document.getElementById('homeTitle')), seg: r(document.getElementById('agentSeg')), width: innerWidth,
      track: cs(document.getElementById('agentSeg'), ['background-color', 'padding-top', 'column-gap', 'border-top-left-radius']),
      on: cs(document.querySelector('#agentSeg .seg-btn.on'), P), off: cs(document.querySelector('#agentSeg .seg-btn:not(.on)'), P),
      h1: cs(document.getElementById('homeTitle'), ['font-size', 'line-height', 'font-weight', 'color']), sub: cs(document.getElementById('homeSub'), ['font-size', 'line-height', 'color']) };
  });
  await frame.click('#agentSeg [data-seg="report"]');
  await page.waitForSelector('#ai365BoardView.active');
  assert.deepEqual(await active(page), ['ai365BoardView']);
  assert.deepEqual(await selected(page), ['navHome']);                              // HOME 은 켜진 채 / HOME stays selected
  assert.deepEqual([await page.$eval('.ai365-bd-ph h1', e => e.textContent), await page.$eval('.ai365-bd-ph .sub', e => e.textContent)],
    ['리포트 에이전트', '리포트와 대시보드를 게시판에서 공유하고 모아 봅니다.']);
  assert.deepEqual(await pills(page.locator('.ai365-bd-seg .ai365-bd-segbtn')), [['그룹웨어 에이전트', 'gw', false], ['리포트 에이전트', 'report', true], ['보안 에이전트', 'sec', false]]);
  assert.equal(await page.$('.ai365-bd-hubhead'), null);                             // 큰 '게시판' 제목은 없다 / no big '게시판' heading
  const bdGeo = await page.evaluate(() => {
    const v = document.getElementById('ai365BoardView').getBoundingClientRect();
    const r = el => { const b = el.getBoundingClientRect(); return [Math.round(b.left - v.left), Math.round(b.top - v.top), Math.round(b.right - v.left), Math.round(b.height)]; };
    const cs = (el, ps) => ps.map(p => getComputedStyle(el).getPropertyValue(p));
    const P = ['height', 'padding-left', 'font-size', 'line-height', 'font-weight', 'background-color', 'color', 'border-top-left-radius'];
    return { title: r(document.querySelector('.ai365-bd-ph h1')), seg: r(document.querySelector('.ai365-bd-seg')), width: Math.round(v.width),
      track: cs(document.querySelector('.ai365-bd-seg'), ['background-color', 'padding-top', 'column-gap', 'border-top-left-radius']),
      on: cs(document.querySelector('.ai365-bd-segbtn.on'), P), off: cs(document.querySelector('.ai365-bd-segbtn:not(.on)'), P),
      h1: cs(document.querySelector('.ai365-bd-ph h1'), ['font-size', 'line-height', 'font-weight', 'color']), sub: cs(document.querySelector('.ai365-bd-ph .sub'), ['font-size', 'line-height', 'color']) };
  });
  assert.equal(bdGeo.width, homeGeo.width);
  assert.deepEqual(bdGeo.title.slice(0, 2), homeGeo.title.slice(0, 2));              // 제목 왼쪽 · 위가 같다 / the title starts at the same spot
  assert.deepEqual([bdGeo.seg[1], bdGeo.seg[3]], [homeGeo.seg[1], homeGeo.seg[3]]);   // 알약 묶음의 높이 · 세로 자리 / the pill track's height and top
  assert.ok(Math.abs(bdGeo.seg[2] - homeGeo.seg[2]) <= 6, JSON.stringify([bdGeo.seg, homeGeo.seg]));   // 오른쪽 끝(스크롤 막대 6px 차이까지) / the right end, within a 6px scrollbar
  for (const k of ['track', 'on', 'off', 'h1', 'sub']) assert.deepEqual(bdGeo[k], homeGeo[k], k);
  // 게시판 머리줄 [보안 에이전트] → 홈(보안 화면), HOME 선택 / the boards header's [Security Agent] → the home on the security screen, HOME selected
  await page.click('.ai365-bd-segbtn[data-bd-seg="sec"]');
  await frame.waitForFunction(() => document.body.classList.contains('sec-on'));
  assert.deepEqual([await active(page), await selected(page), await frame.$eval('#homeTitle', e => e.textContent)], [['ai365GwView'], ['navHome'], '보안 에이전트']);
  assert.deepEqual(await pills(frame.locator('#agentSeg .seg-btn')), [['그룹웨어 에이전트', 'gw', false], ['리포트 에이전트', 'report', false], ['보안 에이전트', 'sec', true]]);
  // 다시 리포트 에이전트 → [그룹웨어 에이전트] → 홈(그룹웨어 화면) / Report Agent again, then [Groupware Agent] → the home on the groupware screen
  await frame.click('#agentSeg [data-seg="report"]');
  await page.waitForSelector('#ai365BoardView.active');
  await page.click('.ai365-bd-segbtn[data-bd-seg="gw"]');
  await frame.waitForFunction(() => !document.body.classList.contains('sec-on') && document.getElementById('homeTitle').textContent === '그룹웨어 에이전트');
  assert.deepEqual([await active(page), await selected(page)], [['ai365GwView'], ['navHome']]);
  // 리포트 에이전트 알약을 눌러도 홈 쪽 선택은 그대로(홈은 화면을 바꾸지 않는다) / the home's own pick stays when Report Agent is pressed
  assert.equal(await frame.$eval('#agentSeg .seg-btn.on', e => e.dataset.seg), 'gw');
});

test('사이드바 HOME · 뷰애즈 재알림은 홈에서 고른 화면을 그대로 두고, 다른 곳에서 온 같은 메시지는 듣지 않는다 / the sidebar HOME and a view-as re-announcement keep the screen picked in the home, and the same messages from anywhere else are ignored', async t => {
  const { page, frame, srv } = await app(t);
  await frame.click('#agentSeg [data-seg="sec"]');
  await page.click('#navHome');                                                        // 탭 진입, 화면 지정 없음 / a tab entry without a view
  await until(() => srv.homeReads >= 3, 'HOME re-entry');
  assert.equal(await frame.evaluate(() => document.body.classList.contains('sec-on')), true);
  // 뷰애즈로 신원이 바뀌면 홈에 다시 알린다. 그래도 고른 화면은 그대로 / a view-as change re-announces to the home; the picked screen stays
  await page.evaluate(() => { window.AI365_ACTING_USER = { no: 12, name: '#12', dept: '' }; window.AI365_applyEffective(); });
  await until(() => srv.homeReads >= 4, 'view-as re-entry');
  assert.equal(await frame.evaluate(() => document.body.classList.contains('sec-on')), true);
  await page.evaluate(() => { window.AI365_ACTING_USER = null; window.AI365_applyEffective(); });
  // 부모 창이 스스로 보낸 '리포트 열기'는 무시(홈 iframe 이 보낸 것만) / an 'open report' posted by the parent itself is ignored (only the home iframe counts)
  await page.evaluate(() => window.postMessage({ type: 'ai365-home-open', target: 'report' }, location.origin));
  await page.waitForTimeout(200);
  assert.deepEqual(await active(page), ['ai365GwView']);
  // 홈 iframe 안에서 스스로 보낸 진입 · 새 글 수 알림도 무시(부모 창에서 온 것만) / entry and count messages the iframe posts to itself are ignored too (parent only)
  await frame.evaluate(() => { window.postMessage({ type: 'ai365-home-entry', entry: 'resource' }, location.origin); window.postMessage({ type: 'ai365-home-badge', report: 9 }, location.origin); });
  await page.waitForTimeout(200);
  assert.deepEqual([await frame.evaluate(() => document.body.classList.contains('entry-tab')), await frame.$eval('#segReportCnt', e => e.hidden)], [true, true]);
});

test('새 글 수 = 리포트 에이전트 알약(홈 · 게시판 머리줄 둘 다, 사이드바 배지 대신), 전자결재 위젯은 남고 › 단추는 연동 전 안내 / the new-post count sits on the Report Agent pill (home and boards header, instead of the sidebar badge); the e-Approval widget stays and its › button shows the pre-integration notice', async t => {
  const { page, frame, srv } = await app(t, { unread: 3 });
  await until(async () => (await frame.$eval('#segReportCnt', e => e.hidden ? '' : e.textContent)) === '3', 'home pill count');
  assert.deepEqual(await frame.$eval('#segReportCnt', e => [getComputedStyle(e).backgroundColor, getComputedStyle(e).color]), ['rgb(68, 80, 206)', 'rgb(255, 255, 255)']);
  assert.deepEqual(await pills(frame.locator('#agentSeg .seg-btn')), [['그룹웨어 에이전트', 'gw', true], ['리포트 에이전트', 'report', false], ['보안 에이전트', 'sec', false]]);
  // 전자결재 위젯: 홈에 그대로, › 단추 · 건수 칸 = 안내, 화면은 그대로 / the widget stays; › and the counts show the notice and the screen stays
  assert.equal(await frame.locator('.wg[data-wg="eap"]').isVisible(), true);
  await frame.click('#eapOpen');
  await frame.waitForSelector('#toast.show');
  assert.equal(await frame.$eval('#toast', e => e.textContent), '전자결재 연동 후 이용할 수 있습니다');
  await frame.click('#eapKpis [data-eapk="progress"]');
  assert.deepEqual([await frame.$eval('#toast', e => e.textContent), await frame.$eval('#homeTitle', e => e.textContent), await active(page)],
    ['전자결재 연동 후 이용할 수 있습니다', '그룹웨어 에이전트', ['ai365GwView']]);
  // 게시판 머리줄의 같은 알약에도 같은 수 / the same count on the boards header pill
  await frame.click('#agentSeg [data-seg="report"]');
  await page.waitForSelector('#ai365BoardView.active');
  assert.equal(await page.$eval('#ai365BdUnread', e => e.hidden ? '' : e.textContent), '3');
  // 수가 0 이 되면 둘 다 숨는다(신원 전환 = 다시 묻기) / both hide at zero (a view-as switch asks again)
  srv.unread = 0;
  await page.evaluate(() => window.AI365_setActingUser(null));
  await until(async () => page.$eval('#ai365BdUnread', e => e.hidden), 'boards pill hidden');
  await until(async () => frame.$eval('#segReportCnt', e => e.hidden), 'home pill hidden');
});

test('영어: 홈 알약과 게시판 머리줄이 같은 이름(Report Agent) / English: the home pills and the boards header use the same names (Report Agent)', async t => {
  const { page, frame } = await app(t, { lang: 'en' });
  await until(async () => JSON.stringify(await frame.locator('#agentSeg .seg-btn').allInnerTexts()) === JSON.stringify(['Groupware Agent', 'Report Agent', 'Security Agent']), 'home pills in English');
  await frame.click('#agentSeg [data-seg="report"]');
  await page.waitForSelector('#ai365BoardView.active');
  await until(async () => (await page.$eval('.ai365-bd-ph h1', e => e.textContent)) === 'Report Agent', 'boards header in English');
  assert.deepEqual([await page.$eval('.ai365-bd-ph .sub', e => e.textContent), await page.locator('.ai365-bd-seg .ai365-bd-segbtn').allInnerTexts()],
    ['Share reports and dashboards on boards and keep them in one place.', ['Groupware Agent', 'Report Agent', 'Security Agent']]);
});
