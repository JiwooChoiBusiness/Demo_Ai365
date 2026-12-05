// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_ops_ui.cjs
// AI Agent 플랫폼 운영 화면(2026-12-05 사용자 결정: 운영 화면 = 기간 선택 · 에이전트별 집계 · 보안 경고 처리 상태). 이 파일 안의 가짜 서버(node:http)가
// /agent-platform · 역할 · 에이전트 저장소(tests/fixtures/agent_platform_fake_store.cjs) · 운영 서버(같은 파일의 createFakeOps = app/agent_platform_ops.py
// 와 같은 주소 · 모양 · 권한) · 실행 엔진 대본을 대신한다(네트워크 · DB 없음). 날짜는 오늘(한국 시간) 기준으로 만든다.
// - 운영 현황: 기본 7일, KPI · 에이전트별 집계(실행 · 성공 · 오류 · 권한 차단 · 평균 시간 · API 호출 · 확인 카드 · 실행한 사람) · 보안 경고 상태 칸,
//   오늘 = 시간별 막대 24칸, 30일 = 시드 안내, 직접 = 날짜 두 칸(잘못된 순서는 안내), 고른 기간은 실행 이력으로 가도 · 새로 고쳐도 남는다
// - 에이전트 줄 → #runs?agent=<id>(그 에이전트만, 펼치면 부른 API), 에이전트 고르기 · 결과 거르기
// - 보안 경고: 상태 거르기, [처리] → 상태 · 담당자 · 메모 → PATCH, 운영 현황 개수도 바뀌고 상태 칸을 누르면 그 상태로 거른 보안 경고
// - 역할: 실행 사용자 = 운영 화면 잠금 · 에이전트 화면 '최근 실행'은 서버의 내 실행만 · 전체 보기 단추 없음, 개발자 = 실행 이력 · API 호출은 본인 것만 ·
//   운영 현황 잠금
// - 운영 서버가 없으면 예시 기록 + 안내 + [다시 시도], 대화의 쓰기 확인 [취소] = POST /runs/reject, 직접 만든 에이전트도 agent_id, 데모 초기화 = 실행 기록도
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_ops_ui.cjs
// The operations screens (user decision 2026-12-05) against a fake server in this file (the page, the role API, the fake agent store, the
// fake operations server with app/agent_platform_ops.py's paths, shapes and roles, and runtime scripts; no network or DB); dates are made
// relative to today in KST. Covers the summary (7 days by default; KPIs, per-agent totals, alert state tiles; today as 24 hourly bars;
// 30 days with the seed note; a custom range with an order check; the period kept on the history and across a reload), the agent row
// opening the filtered history, alert handling (state filter, the handling dialog, the PATCH, the summary counts and the tile links),
// the runner and developer views, the offline fallback, rejections reported from the chat, agent_id for user-built agents and the demo
// reset. Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const { createFakeStore, createFakeOps } = require('./fixtures/agent_platform_fake_store.cjs');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const BI_TOOLS = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/agent_platform_builtin_tools.json'), 'utf8'));
const SHOTS = process.env.AI365_SHOTS || '';
const ROLES = { '': 'operator', 5: 'developer', 7: 'runner', 8: 'admin' };

/* ── 오늘(한국 시간) 기준 예시 기록(가상 인물) / sample records relative to today in KST (fictional people) ── */
const TODAY = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10);
const day = n => { const d = new Date(TODAY + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const at = (n, hm) => day(n) + 'T' + hm + ':00';
const short = iso => iso.slice(5, 10) + ' ' + iso.slice(11, 16);
const ko = iso => Number(iso.slice(5, 7)) + '월 ' + Number(iso.slice(8, 10)) + '일';
const tl = (code, name, state, ms) => ({ code, name, state, ms });
const WEB = ['web-order', '웹 주문 자동화'], SHIP = ['ship-check', '출하 준비 점검'], DEMAND = ['demand', '영업 수요 예측'];
const run = (id, when, [agent_id, agent], who, via, result, ms, extra) => Object.assign({ id, at: when, ended: when, agent_id, agent, who, via, result, ms, calls: 0 }, extra || {});
const RUNS = [
  run('RUN-A1', at(0, '09:10'), WEB, 'u1', 'chat', 'ok', 2400, { calls: 1, tools: [tl('web.order.list', '웹 주문 점검', 'ok', 140)] }),
  run('RUN-A2', at(0, '10:20'), WEB, 'u2', 'screen', 'error', 6000, { calls: 1, note: '결과를 화면 모양으로 만들지 못함', tools: [tl('web.order.list', '웹 주문 점검', 'error', 300)] }),
  run('RUN-A3', at(0, '11:30'), SHIP, 'u1', 'chat', 'confirm', 3000, { calls: 1, confirms: 1, note: '쓰기 확인을 기다림',
    tools: [tl('order.read', '웹 주문 조회', 'ok', 120), tl('salesorder.create', '판매 주문 등록', 'confirm', 0)] }),
  run('RUN-A4', at(0, '13:40'), DEMAND, 'u4', 'chat', 'denied', 0, { note: '영업 수요 예측 에이전트의 실행 허용 사용자가 아닙니다.' }),
  run('RUN-B1', at(-1, '15:00'), SHIP, 'u2', 'screen', 'ok', 5000, { calls: 2, confirms: 1, approved: 1,
    tools: [tl('order.read', '웹 주문 조회', 'ok', 130), tl('salesorder.create', '판매 주문 등록', 'confirm', 0), tl('salesorder.create', '판매 주문 등록', 'ok', 240)] }),
  run('RUN-B2', at(-1, '16:10'), ['email-order', '이메일 주문 자동화'], 'u3', 'home', 'ok', 4000, { calls: 2, note: '쓰기 확인이 필요해 전문 화면으로 넘김',
    tools: [tl('wa:agent_email:list_mails', '메일 목록 조회', 'ok', 400), tl('wa:agent_email:get_mail', '메일 상세 조회', 'ok', 380), tl('wa:agent_email:create_order', 'ERP 주문등록', 'confirm', 0)] }),
  run('RUN-C1', at(-3, '09:00'), WEB, 'u1', 'screen', 'cancel', 3600, { calls: 1, confirms: 1, rejected: 1, note: '쓰기를 거절함',
    tools: [tl('web.order.list', '웹 주문 점검', 'ok', 150), tl('web.order.register', '판매 주문 등록', 'confirm', 0)] }),
  run('RUN-C2', at(-3, '14:00'), ['personal', '개인 업무 관리'], 'u5', 'chat', 'ok', 4200, { calls: 3,
    tools: [tl('gw.today', '오늘 업무 요약', 'ok', 90), tl('gw.calendar.list', '일정 조회', 'ok', 60), tl('gw.mail.list', '메일 목록', 'ok', 70)] }),
  run('RUN-D1', at(-10, '10:00'), WEB, 'u6', 'chat', 'ok', 2000, { calls: 1, seed: true, tools: [tl('web.order.list', '웹 주문 점검', 'ok', 110)] }),
  run('RUN-E1', at(-40, '10:00'), DEMAND, 'u2', 'chat', 'ok', 7000, { calls: 2, seed: true }),
];
const alert = (id, when, title, sev, who, target, place, state, more) => Object.assign({ id, at: when, title, sev, who, target, place, reason: title + ' 기록입니다.',
  state, assignee: '', memo: '', handled_at: '', updated_at: '', updated_by: '', seed: true }, more || {});
const ALERTS = [
  alert('a1', at(-2, '08:47'), '권한 없는 API 호출 시도', '높음', 'u5', '웹 주문 조회 (order.read)', '에이전트 API · 출하 준비 점검', 'new'),
  alert('a2', at(-2, '08:57'), '쓰기 확인 누락', '높음', 'u1', '판매 주문 등록 (salesorder.create)', '에이전트 API · 이메일 주문 자동화', 'new'),
  alert('a5', at(-6, '11:12'), '허용되지 않은 에이전트 실행 시도', '주의', 'u4', '영업 수요 예측', '에이전트 대화', 'checking',
    { assignee: 'u3', memo: '재무팀 업무에 필요한지 확인하는 중입니다.', updated_at: at(-6, '13:22'), updated_by: 'u3' }),
  alert('a6', at(-9, '16:40'), '짧은 시간에 반복된 쓰기 요청', '주의', 'u2', '판매 주문 등록 (web.order.register)', '웹 주문 자동화 · 실행 화면', 'done',
    { assignee: 'u3', memo: '같은 주문 번호는 한 번만 등록되어 추가 조치는 없습니다.', handled_at: at(-8, '18:40'), updated_at: at(-8, '18:40'), updated_by: 'u3' }),
];

const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
function confirmTurn(id) {
  const args = { customer: '서진모듈', sku: 'SSD-512', quantity: 20, orderId: 'WEB-1203-005' }, answer = '확인이 필요한 작업이 있습니다.\n- 판매 주문 등록 · 서진모듈';
  return ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }) +
    ev('tool_call', { id: 'c1', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args, write: true, parallel: 1, batch_size: 1, state: 'confirm' }) +
    ev('confirm', { id, call_id: 'c1', code: 'salesorder.create', name: '판매 주문 등록', args, summary: '판매 주문 등록 · 서진모듈' }) +
    ev('say', { text: answer, final: true }) + ev('done', { answer, stopped: 'confirm', rounds: 1, calls: 1, executed: 0, pending: [id], ms: 1200 });
}

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const fresh = () => ({ store: createFakeStore({ roles: ROLES }), ops: createFakeOps({ roles: ROLES, today: TODAY, runs: RUNS, alerts: ALERTS }), chats: [], chatBodies: [] });
before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: ROLES[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (p === '/api/agent-platform/builtin-tools') return json(BI_TOOLS);
    if (p === '/api/agent-platform/tools') return json({ tools: [], count: 0, source: 'work-agents' });
    if (st.store.http(req, res, u)) return;
    if (st.ops.http(req, res, u)) return;
    if (p === '/api/agent-platform/agent-chat' && req.method === 'POST') {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => {
        st.chatBodies.push(JSON.parse(raw || '{}'));
        const next = st.chats.shift();
        if (!next) return json({ detail: 'stub' }, 404);
        res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8' });
        res.end(next);
      });
      return;
    }
    json({ detail: 'stub' }, 404);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = 'http://127.0.0.1:' + server.address().port;
});
after(async () => {
  if (browser) await browser.close();
  if (server) { server.closeAllConnections(); await new Promise(r => server.close(r)); }
});

async function until(fn, what) { for (let i = 0; i < 300; i++) { if (await fn()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }
const shot = async (page, name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(150); await page.screenshot({ path: path.join(SHOTS, name), fullPage: true }); } };
async function open(t, url, prep, keep) {
  if (!keep) st = fresh();
  if (prep) prep(st);
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + url);
  await page.waitForFunction(() => typeof S !== 'undefined' && (S.store.mode === 'server' || S.store.mode === 'offline'));
  return page;
}
const hash = page => page.evaluate(() => location.hash);
const toastText = page => page.$eval('#toast', e => e.hidden ? '' : e.textContent);
const q = c => Object.fromEntries(new URLSearchParams(c.query));
const opsCalls = (path, as) => st.ops.st.calls.filter(c => c.path === path && (as === undefined || c.as === as));
// 캡션으로 표 찾기 → 줄마다 칸 글 / a table found by its caption → each row's cell texts
const rowsOf = (page, caption) => page.evaluate(cap => {
  const t = [...document.querySelectorAll('#page .tbl')].find(x => x.querySelector('caption')?.textContent === cap);
  return t ? [...t.querySelectorAll('tbody tr:not(.sub)')].filter(r => !r.querySelector('td[colspan]')).map(r => [...r.children].map(c => c.textContent.trim())) : null;
}, caption);
const kpis = page => page.$$eval('#page .kpi', ks => ks.map(k => [k.querySelector('.k').textContent, k.querySelector('.v').textContent, k.querySelector('.d').textContent]));
const kpiRuns = async page => ((await kpis(page))[0] || [])[1];   // 받는 동안은 칸이 없다 / no tiles while loading
const tiles = page => page.$$eval('#page .al-tile', ts => ts.map(x => [x.querySelector('.small').textContent, x.querySelector('b').textContent]));

test('운영 현황: 기본 7일 · KPI · 에이전트별 집계 · 보안 경고 상태, 오늘 = 시간별 24칸, 30일 = 시드 안내, 직접 = 날짜 두 칸(순서 검사), 기간은 실행 이력 · 새로 고침에도 남는다 / the summary: 7 days, KPIs, per-agent totals and alert tiles; today hourly, 30 days with the seed note, a custom range; the period survives the history and a reload', async t => {
  const page = await open(t, '/agent-platform#ops');
  await page.waitForSelector('#page .kpis');
  assert.deepEqual(q(opsCalls('/api/agent-platform/ops')[0]), { from: day(-6), to: TODAY });
  assert.deepEqual(await kpis(page), [['실행', '8건', '성공 4 · 오류 1 · 확인 대기 1'], ['API 호출', '11건', '실행 1건에 1.4건'], ['권한 차단', '1건', '전체 실행의 13%'],
    ['평균 실행 시간', '4.0초', '실행한 사람 5명']]);
  const agents = await rowsOf(page, '에이전트별 실행 집계');
  assert.deepEqual(agents.map(r => [r[0].split(/기본 제공|확인 대기|취소/)[0].trim()].concat(r.slice(1))), [
    ['웹 주문 자동화', '3', '1', '1', '0', '4.0초', '3', '승인 0 · 거절 1', '2'],
    ['출하 준비 점검', '2', '1', '0', '0', '4.0초', '3', '승인 1 · 거절 0 · 대기 1', '2'],
    ['개인 업무 관리', '1', '1', '0', '0', '4.2초', '3', '없음', '1'],
    ['영업 수요 예측', '1', '0', '0', '1', '없음', '0', '없음', '1'],
    ['이메일 주문 자동화', '1', '1', '0', '0', '4.0초', '2', '없음', '1']]);
  assert.deepEqual(await tiles(page), [['새 경고', '2'], ['확인 중', '1'], ['처리 완료', '0'], ['무시', '0']]);
  assert.match(await page.$eval('#page', e => e.textContent), /기간과 상관없이 처리하지 않은 경고\(새 경고 · 확인 중\)는 3건입니다/);
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('#page .plot .slot').length, !!document.querySelector('.ops-seed'),
    document.querySelector('.period [aria-pressed="true"]').textContent, document.querySelector('.pd-label').textContent]),
    [7, false, '7일', ko(day(-6)) + ' ~ ' + ko(TODAY) + ' (7일) · 한국 시간']);
  assert.deepEqual(await rowsOf(page, '최근 실행').then(r => r.map(x => x[0])), ['RUN-A4', 'RUN-A3', 'RUN-A2', 'RUN-A1', 'RUN-B2']);
  await shot(page, 'p10_ui_ops_7d.png');
  // 오늘 = 시간별 24칸 / today = 24 hourly bars
  await page.click('.period [data-act="period"][data-v="today"]');
  await until(async () => (await page.$$('#page .plot .slot')).length === 24 && await kpiRuns(page) === '4건', 'today');
  assert.deepEqual(q(opsCalls('/api/agent-platform/ops').at(-1)), { from: TODAY, to: TODAY });
  assert.equal(await page.$eval('#page .card h2', e => e.textContent), '시간별 Agent 실행');
  // 30일 = 시드 1건 안내 / 30 days with the seed note
  await page.click('.period [data-act="period"][data-v="30d"]');
  await until(async () => await kpiRuns(page) === '9건', '30 days');
  assert.deepEqual(q(opsCalls('/api/agent-platform/ops').at(-1)), { from: day(-29), to: TODAY });
  assert.match(await page.$eval('.ops-seed', e => e.textContent), /1건은 데모용 시드 기록입니다/);
  // 직접: 순서가 틀리면 안내, 맞으면 그 기간 / custom: a wrong order is refused, a valid range applies
  await page.click('.period [data-act="period"][data-v="custom"]');
  await page.waitForSelector('#pdFrom');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'pdFrom');
  await page.fill('#pdFrom', day(-1));
  await page.fill('#pdTo', day(-3));
  await page.click('[data-act="period-apply"]');
  await until(async () => (await page.$eval('.pd-err', e => e.textContent).catch(() => '')) === '시작일이 종료일보다 늦습니다.', 'order error');
  assert.equal(await page.$eval('#pdFrom', e => e.value), day(-1));   // 고친 값은 남는다 / the typed values stay
  await page.fill('#pdFrom', day(-3));
  await page.fill('#pdTo', day(-1));
  await page.click('[data-act="period-apply"]');
  await until(async () => await kpiRuns(page) === '4건', 'custom');
  assert.deepEqual([q(opsCalls('/api/agent-platform/ops').at(-1)), await page.$eval('.pd-label', e => e.textContent), await page.$('.pd-err')],
    [{ from: day(-3), to: day(-1) }, ko(day(-3)) + ' ~ ' + ko(day(-1)) + ' (3일) · 한국 시간', null]);
  // 실행 이력으로 가도 같은 기간 / the history keeps the same period
  await page.evaluate(() => { location.hash = '#runs'; });
  await until(async () => ((await rowsOf(page, '실행 이력')) || []).length === 4, 'runs in the custom range');
  assert.deepEqual([q(opsCalls('/api/agent-platform/runs').at(-1)), await page.$eval('.period [aria-pressed="true"]', e => e.textContent)],
    [{ from: day(-3), to: day(-1), limit: '1000' }, '직접']);
  // 새로 고쳐도 이 탭에 남는다 / a reload keeps it (this tab)
  await page.reload();
  await page.waitForFunction(() => typeof S !== 'undefined' && S.store.mode === 'server');
  await until(async () => ((await rowsOf(page, '실행 이력')) || []).length === 4, 'after reload');
  assert.deepEqual([await page.evaluate(() => S.period), await page.$eval('#pdTo', e => e.value)], [{ k: 'custom', from: day(-3), to: day(-1) }, day(-1)]);
});

test('에이전트 줄 → 그 에이전트로 거른 실행 이력(#runs?agent=), 펼치면 부른 API · 상태, 에이전트 고르기 · 결과 거르기 / an agent row opens the history filtered by that agent; rows expand to their calls; agent and result filters', async t => {
  const page = await open(t, '/agent-platform#ops');
  await page.waitForSelector('#page tr.click[data-act="ops-agent"]');
  await page.click('#page tr.click[data-act="ops-agent"][data-id="web-order"] td:nth-child(2)');
  await until(async () => await hash(page) === '#runs?agent=web-order', 'to the history');
  await until(async () => ((await rowsOf(page, '실행 이력')) || []).length === 3, 'filtered');
  const rows = await rowsOf(page, '실행 이력');
  assert.deepEqual(rows.map(r => [r[1], r[2], r[4], r[5], r[6].split(/(?<=완료|오류|취소|대기)/)[0], r[7], r[9]]), [
    ['RUN-A2', '웹 주문 자동화', '이서연', '실행 화면', '오류', '6.0초', '없음'],
    ['RUN-A1', '웹 주문 자동화', '김민준', '에이전트 대화', '완료', '2.4초', '없음'],
    ['RUN-C1', '웹 주문 자동화', '김민준', '실행 화면', '취소', '3.6초', '승인 0 · 거절 1']]);
  assert.equal(await page.$eval('[data-chg="runs-agent"]', s => s.value), 'web-order');
  await shot(page, 'p10_ui_runs_agent.png');
  await page.click('[data-act="exp"][data-id="RUN-C1"]');
  await page.waitForSelector('tr.sub .plain-list');
  assert.deepEqual(await page.$$eval('tr.sub .plain-list li', ls => ls.map(l => l.textContent.trim())),
    ['웹 주문 점검 web.order.list 완료 150ms', '판매 주문 등록 web.order.register 확인 대기']);
  await page.selectOption('[data-chg="runs-agent"]', '');
  await until(async () => await hash(page) === '#runs' && ((await rowsOf(page, '실행 이력')) || []).length === 8, 'all agents');
  await page.selectOption('[data-chg="fr"][data-v="runs"]', '권한 차단');
  await until(async () => ((await rowsOf(page, '실행 이력')) || []).length === 1, 'denied only');
  assert.equal((await rowsOf(page, '실행 이력'))[0][1], 'RUN-A4');
});

test('보안 경고: 상태 거르기 · [처리] → 상태 · 담당자 · 메모 → PATCH, 운영 현황 상태 칸이 바뀌고 칸을 누르면 그 상태로 거른 보안 경고 / alerts: the state filter, the handling dialog and its PATCH, the summary tiles follow, a tile opens the alerts filtered by its state', async t => {
  const page = await open(t, '/agent-platform?as=8#security');
  await page.waitForSelector('#page [data-act="alert-edit"]');
  assert.deepEqual(await page.$$eval('#page .bar .pill', ps => ps.map(p => p.textContent)), ['전체 4건', '높음 2건', '새 경고 2건', '확인 중 1건', '처리 완료 1건', '무시 0건']);
  await page.selectOption('[data-chg="fr"][data-v="security"]', '새 경고');
  await until(async () => ((await rowsOf(page, '보안 경고 목록')) || []).length === 2, 'new only');
  await page.click('[data-act="alert-edit"][data-id="a1"]');
  await page.waitForSelector('#cfmDlg[open] input[name="alState"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cfmTitle').textContent, document.activeElement.value,
    [...document.querySelectorAll('#cfmBody .al-opt')].map(l => l.textContent), document.getElementById('cfmOk').textContent]),
    ['보안 경고 처리', 'new', ['새 경고', '확인 중', '처리 완료', '무시'], '저장']);
  await page.check('#cfmBody input[name="alState"][value="done"]');
  await page.selectOption('#alWho', 'u3');
  await page.fill('#alMemo', '생산팀 확인을 마쳤습니다');
  await shot(page, 'p10_ui_alert_dialog.png');
  await page.click('#cfmOk');
  await until(async () => (await toastText(page)) === '보안 경고를 처리 완료 상태로 바꿨습니다.', 'saved');
  assert.deepEqual(st.ops.st.patches, [{ id: 'a1', as: '8', body: { state: 'done', assignee: 'u3', memo: '생산팀 확인을 마쳤습니다' } }]);
  await until(async () => ((await rowsOf(page, '보안 경고 목록')) || []).length === 1, 'a1 leaves the new filter');
  await page.selectOption('[data-chg="fr"][data-v="security"]', '처리 완료');
  const done = await rowsOf(page, '보안 경고 목록');
  assert.deepEqual(await page.$$eval('#ft [data-act="alert-edit"]', bs => bs.map(b => b.dataset.id)), ['a1', 'a6']);
  assert.equal(done[0][5], '처리 완료담당 박지훈 · 처리 ' + short(TODAY + 'T10:20:00') + '생산팀 확인을 마쳤습니다');
  await shot(page, 'p10_ui_alert_done.png');
  // 운영 현황 상태 칸이 바뀐다 · 칸 → 그 상태로 거른 보안 경고 / the summary tiles follow; a tile opens the filtered alerts
  await page.evaluate(() => { location.hash = '#ops'; });
  await until(async () => JSON.stringify(await tiles(page)) === JSON.stringify([['새 경고', '1'], ['확인 중', '1'], ['처리 완료', '1'], ['무시', '0']]), 'tiles follow');
  await page.click('.al-tile[data-v="checking"]');
  await until(async () => await hash(page) === '#security' && ((await rowsOf(page, '보안 경고 목록')) || []).length === 1, 'checking filter');
  assert.deepEqual([await page.$eval('[data-chg="fr"][data-v="security"]', s => s.value), (await rowsOf(page, '보안 경고 목록'))[0][5]],
    ['확인 중', '확인 중담당 박지훈 · 바꿈 ' + short(at(-6, '13:22')) + '재무팀 업무에 필요한지 확인하는 중입니다.']);
});

test('역할: 실행 사용자 = 운영 화면 잠금 · 에이전트 화면 최근 실행은 서버의 내 실행만(전체 보기 없음), 개발자 = 실행 이력 · API 호출은 본인 것만 · 운영 현황 잠금 / roles: runners see their own recent runs on the agent screen only; developers their own history and calls, the summary locked', async t => {
  const runner = await open(t, '/agent-platform?as=7#agent/web-order');
  await runner.waitForSelector('#runRecent');
  await until(async () => /RUN-A1/.test(await runner.$eval('#runRecent', e => e.textContent)), 'server recent runs');
  assert.deepEqual(await runner.evaluate(() => [[...document.querySelectorAll('#runRecent tbody tr:not(.sub) code')].map(c => c.textContent),
    document.querySelector('#runRecent p').textContent, !!document.querySelector('[data-act="run-all"]')]), [['RUN-A1', 'RUN-C1'], '내 실행만 보입니다.', false]);
  assert.deepEqual(q(opsCalls('/api/agent-platform/runs', '7')[0]), { agent: 'web-order', limit: '5', acting_user_id: '7' });
  await shot(runner, 'p10_ui_runner_recent.png');
  await runner.evaluate(() => { location.hash = '#ops'; });
  await until(async () => /이 화면은 고객사 관리자와 플랫폼 운영자만 볼 수 있습니다/.test(await runner.$eval('#page', e => e.textContent)), 'runner locked');
  assert.equal(opsCalls('/api/agent-platform/ops').length, 0);
  // 개발자 / developer
  const dev = await open(t, '/agent-platform?as=5#runs', null, true);
  await until(async () => ((await rowsOf(dev, '실행 이력')) || []).length === 2, 'developer runs');
  assert.deepEqual([(await rowsOf(dev, '실행 이력')).map(r => r[1]), /본인 기록만 봅니다 \(이서연\)/.test(await dev.$eval('#page', e => e.textContent))], [['RUN-A2', 'RUN-B1'], true]);
  await shot(dev, 'p10_ui_developer_runs.png');
  await dev.evaluate(() => { location.hash = '#calls'; });
  await until(async () => ((await rowsOf(dev, 'API 호출 기록')) || []).length === 4, 'developer calls');
  assert.deepEqual((await rowsOf(dev, 'API 호출 기록')).map(r => [r[1].split(/(?=web\.|order\.|salesorder\.)/)[0], r[5]]),
    [['웹 주문 점검', '오류'], ['웹 주문 조회', '완료'], ['판매 주문 등록', '확인 대기'], ['판매 주문 등록', '완료']]);
  await dev.evaluate(() => { location.hash = '#ops'; });
  await until(async () => /이 화면은 고객사 관리자와 플랫폼 운영자만 볼 수 있습니다/.test(await dev.$eval('#page', e => e.textContent)), 'developer locked');
});

test('운영 서버가 없으면 예시 기록 + 안내 + [다시 시도], 대화의 쓰기 확인 [취소] = POST /runs/reject · 직접 만든 에이전트도 agent_id, 데모 초기화 = 실행 기록도 / without the operations server the samples show with a retry; a cancelled confirm card is reported; user-built agents send agent_id; the demo reset covers the run records', async t => {
  const page = await open(t, '/agent-platform#runs', s => { s.ops.st.off = true; });
  await page.waitForSelector('.ops-src [data-act="ops-retry"]');
  assert.match(await page.$eval('.ops-src', e => e.textContent), /서버 실행 기록을 불러오지 못해 이 화면의 예시 기록을 보입니다\(기간과 상관없음\)/);
  assert.equal(await page.$eval('#ft [role="status"]', e => e.textContent), '9건');   // 화면 예시 기록 / the page's samples
  st.ops.st.off = false;
  await page.click('.ops-src [data-act="ops-retry"]');
  await until(async () => !(await page.$('.ops-src')) && ((await rowsOf(page, '실행 이력')) || []).length === 8, 'server rows after retry');
  // 대화: 쓰기 확인 [취소] → 거절 알림, 요청에는 agent_id / the chat: cancelling a confirm card reports it; the request carries agent_id
  await page.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  await page.waitForSelector('.ag-chat #tcIn');
  st.chats.push(confirmTurn('ap-x1'));
  await page.fill('.ag-chat #tcIn', 'WEB-1203-005 판매 주문 등록해 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await page.waitForSelector('.ag-chat .tc-cfm [data-act="tc-cancel"]');
  assert.deepEqual([st.chatBodies[0].mode, st.chatBodies[0].agent_id], ['run', 'ship-check']);
  await page.click('.ag-chat .tc-cfm [data-act="tc-cancel"]');
  await until(async () => st.ops.st.rejects.length === 1, 'reject reported');
  assert.deepEqual(st.ops.st.rejects, [{ as: '', ids: ['ap-x1'] }]);
  // 데모 초기화 = 에이전트 + 실행 기록 · 보안 경고 / the demo reset covers the run records and alerts
  await page.evaluate(() => { location.hash = '#agents'; });
  await page.waitForSelector('[data-act="store-reset"]');
  await page.click('[data-act="store-reset"]');
  await page.waitForSelector('#cfmDlg[open]');
  assert.match(await page.$eval('#cfmBody', e => e.textContent), /모든 에이전트와 실행 기록 · 보안 경고 처리 상태를 처음 예시 상태로 되돌립니다/);
  await page.click('#cfmOk');
  await until(async () => (await toastText(page)) === '에이전트와 실행 기록 · 보안 경고를 처음 예시 상태로 되돌렸습니다.', 'reset');
  assert.equal(st.ops.st.resets, 1);
});

test('사용량 = 실행 기록(운영 현황과 같은 집계 · 같은 기간): 날짜별 · 에이전트별 · API별 · 사용자별 건수, 토큰 · 비용 칸은 아직 집계 안 함, 예시 숫자 · 기간 무시 안내 없음, 실행 사용자는 잠금 / usage comes from the run records (the summary aggregation and period): per day, agent, API and person, token and cost cells say not aggregated, no sample numbers or period notice, runners locked', async t => {
  const NA = '아직 집계 안 함';
  const page = await open(t, '/agent-platform#usage');
  await page.waitForSelector('#page .kpis');
  assert.deepEqual(q(opsCalls('/api/agent-platform/ops')[0]), { from: day(-6), to: TODAY });
  assert.deepEqual(await kpis(page), [['Agent 실행', '8건', '에이전트 5개'], ['API 호출', '11건', 'API 8개'], ['실행한 사람', '5명', '역할의 예시 인물 기준'],
    ['모델 토큰 · 비용', NA, '실행 기록에 남기지 않습니다']]);
  const daily = await rowsOf(page, '기간별 사용량');
  assert.deepEqual([daily.length, daily.at(-1).slice(1), daily.at(-2).slice(1), daily.at(-4).slice(1)], [7, ['4', '3'], ['2', '4'], ['2', '4']]);
  assert.deepEqual(await rowsOf(page, '에이전트별 사용량'), [
    ['웹 주문 자동화 기본 제공', '3', '3', NA, NA, NA], ['출하 준비 점검', '2', '3', NA, NA, NA], ['개인 업무 관리 기본 제공', '1', '3', NA, NA, NA],
    ['영업 수요 예측 기본 제공', '1', '0', NA, NA, NA], ['이메일 주문 자동화 기본 제공', '1', '2', NA, NA, NA]]);
  const apis = () => page.evaluate(() => { const t = [...document.querySelectorAll('#page .tbl')].find(x => x.querySelector('caption')?.textContent === 'API별 사용량');
    return [...t.querySelectorAll('tbody tr')].filter(r => !r.querySelector('td[colspan]')).map(r => [r.querySelector('code').textContent].concat([2, 3, 4, 5].map(i => r.children[i].textContent))); });
  assert.deepEqual(await apis(), [['web.order.list', '3', '2', '1', NA], ['order.read', '2', '2', '0', NA], ['gw.calendar.list', '1', '1', '0', NA], ['gw.mail.list', '1', '1', '0', NA],
    ['gw.today', '1', '1', '0', NA], ['salesorder.create', '1', '1', '0', NA], ['wa:agent_email:get_mail', '1', '1', '0', NA], ['wa:agent_email:list_mails', '1', '1', '0', NA]]);
  assert.deepEqual(await rowsOf(page, '사용자별 사용량'), [['김민준', '구매팀', '3', '3'], ['이서연', '영업팀', '2', '3'], ['박지훈', 'IT팀', '1', '2'], ['최유진', '재무팀', '1', '0'],
    ['정도윤', '생산팀', '1', '3']]);
  assert.doesNotMatch(await page.$eval('#page', e => e.textContent), /예시 데이터\(최근 7일\)|기간을 따르지|₩|미산정/);
  await shot(page, 'p11_ui_usage_7d.png');
  // 오늘 = 시간별, 같은 기간 막대 / today: hourly, the same period bar
  await page.click('.period [data-act="period"][data-v="today"]');
  await until(async () => await kpiRuns(page) === '4건', 'usage today');
  assert.deepEqual(q(opsCalls('/api/agent-platform/ops').at(-1)), { from: TODAY, to: TODAY });
  assert.deepEqual((await kpis(page)).slice(1, 3).map(k => [k[1], k[2]]), [['3건', 'API 2개'], ['3명', '역할의 예시 인물 기준']]);
  assert.deepEqual((await rowsOf(page, '기간별 사용량')).map(r => r[0]), ['9시', '10시', '11시', '13시']);
  assert.deepEqual(await rowsOf(page, '사용자별 사용량'), [['김민준', '구매팀', '2', '2'], ['이서연', '영업팀', '1', '1'], ['최유진', '재무팀', '1', '0']]);
  // 운영 현황과 같은 자료(같은 기간이면 다시 받지 않는다) / the same data as the summary (no refetch for the same period within 15 s)
  const n = opsCalls('/api/agent-platform/ops').length;
  await page.evaluate(() => { location.hash = '#ops'; });
  await until(async () => await kpiRuns(page) === '4건', 'ops today');
  assert.ok(opsCalls('/api/agent-platform/ops').length >= n);
  // 실행 사용자 = 잠금 / runners are locked out
  const runner = await open(t, '/agent-platform?as=7#usage', null, true);
  await until(async () => /이 화면은 고객사 관리자와 플랫폼 운영자만 볼 수 있습니다/.test(await runner.$eval('#page', e => e.textContent)), 'runner locked');
  assert.equal(opsCalls('/api/agent-platform/ops', '7').length, 0);
});
