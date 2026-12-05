// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_eval_ui.cjs
// AI Agent 플랫폼 게시 관문 · UX '중'(2026-12-05 사용자 결정): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 · 실행 엔진(agent-chat SSE 대본)과
// 가짜 에이전트 저장소(tests/fixtures/agent_platform_fake_store.cjs, …/evaluate 채점은 st.judge)를 대신한다(네트워크 · Gemini · DB 없음).
// - 시험 칸 [전체 실행]: 시나리오마다 통과 · 실패 배지와 이유, 요약 줄, 저장소에 붙인 API 명세를 보낸다, 초안을 고치면 '지난 결과 · 다시 실행 필요'
// - 게시 서랍: '시험 시나리오' 카드(시험 n/n 통과) · 개발자는 모두 통과해야 게시 요청(막힘 안내), 통과하면 요청 → 스냅숏에 시험 요약
// - 관리자: 실패가 있으면 사유 칸(300자) → 사유와 함께 게시, 그 버전 기록(gate)에 남고 서랍이 알린다
// - [모두 승인]: 한 턴의 확인 카드 둘 → approvals 두 id 를 한 번에(한 번만), 에이전트 시험 · 에이전트 화면 대화 둘 다
// - 오른쪽 메뉴: 쓰기 · 만들기 · 관리 · 운영 네 묶음(제목 'AI Agent 플랫폼'), 실행 사용자는 쓰기 묶음만(운영 화면 잠금 · 실행 이력 단추 없음)
// - 개발 목록 카드 · [새 에이전트] 템플릿 3개(조회형 = 표 화면 · 지시문 · 시험 시나리오 3개)
// - 아래 시험 칸: 접힌 얇은 막대(마지막 결과 한 줄) · 입력 자리에 포커스 = 펼치고 입력창으로 · 시나리오 ▶ = 펼치고 보내기
// - 게시 대상: 기본 정보에서 빠지고 게시 서랍 카드로(바꾸면 초안에 자동 저장 · 서랍 유지)
// - 시나리오 시험 데이터(2026-12-05): 시드 배지 · [전체 실행]은 명세만 보냄 · JSON 칸 검사 · 적용 = 자동 저장 + 다시 실행 필요 · ▶ 실행에 그 데이터 · 지우기
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_eval_ui.cjs
// The publish gate and the 'medium' UX items (user decision 2026-12-05) against a fake server in this file (the page, the role, scripted
// agent-chat SSE) and the fake agent store (its evaluate judge is st.judge); no network, Gemini or DB. Covers the scenario run's badges,
// reasons and summary (the attached API specs are sent; an edit marks the result stale), the drawer's scenario card with the developer
// request gate and the passing request (the snapshot keeps the summary), an admin's reason for failures (kept in the version's gate),
// approve-all in both chats (two ids sent once), the four nav groups (runners get the use group only), development cards and the three
// templates, the collapsed test bar (input focus expands it, a scenario run sends), the publish target moved into the drawer, and the
// per-scenario test data (seed pills, the run sends only specs, the JSON box checks, applying autosaves and marks the run stale, the
// play button sends the data, clearing removes it).
// Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const { createFakeStore } = require('./fixtures/agent_platform_fake_store.cjs');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const SHOTS = process.env.AI365_SHOTS || '';
const ROLES = { '': 'operator', 5: 'developer', 7: 'runner', 8: 'admin' };
const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
const BANK1 = '12월 3일 입금 대사해 줘', BANK2 = '어제 입금 중 확인이 필요한 건 보여 줘';

/* 실행 엔진 대본: 쓰기 두 건 = 확인 카드 둘, 승인이 오면 실행 / the runtime script: two writes wait on two cards, approvals run them */
const SO = (id, sku, state) => ({ id, fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args: { customer: '다온전자', sku, quantity: 2 }, write: true, parallel: 1, batch_size: 2, state });
function twoWrites(body) {
  const end = (answer, stopped, pending, executed) => ev('say', { text: answer, final: true }) +
    ev('done', { answer, stopped, model: 'gemini-3.5-flash', models: ['gemini-3.5-flash'], rounds: 1, calls: 2, executed, pending, ms: 900 });
  if (body.approvals && body.approvals.length) {
    return ev('thinking', { round: 0, text: '승인한 쓰기 작업을 실행하는 중' }) + body.approvals.map((id, i) => ev('tool_call', SO('c' + (i + 1), i ? 'SSD-512' : 'DRAM-KIT', 'approved')) +
      ev('tool_result', { id: 'c' + (i + 1), ok: true, summary: '완료 · 예시 응답', preview: '{"status":"등록"}', truncated: false, source: 'sample' })).join('') + end('두 건을 등록했습니다.', 'end', [], body.approvals.length);
  }
  return ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }) +
    ev('tool_call', SO('c1', 'DRAM-KIT', 'confirm')) + ev('confirm', { id: 'ap1.one', call_id: 'c1', code: 'salesorder.create', name: '판매 주문 등록', args: SO('c1', 'DRAM-KIT').args, summary: '판매 주문 등록 · 품목 코드 DRAM-KIT · 주문 수량 2' }) +
    ev('tool_call', SO('c2', 'SSD-512', 'confirm')) + ev('confirm', { id: 'ap1.two', call_id: 'c2', code: 'salesorder.create', name: '판매 주문 등록', args: SO('c2', 'SSD-512').args, summary: '판매 주문 등록 · 품목 코드 SSD-512 · 주문 수량 2' }) +
    end('확인이 필요한 작업이 있습니다. 내용을 확인하고 승인하면 실행합니다.', 'confirm', ['ap1.one', 'ap1.two'], 0);
}
const echo = body => ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }) + ev('say', { text: '시험 답: ' + body.message, final: true }) +
  ev('done', { answer: '시험 답: ' + body.message, stopped: 'end', model: 'gemini-3.5-flash', models: ['gemini-3.5-flash'], rounds: 1, calls: 0, executed: 0, pending: [], ms: 700 });

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const fresh = () => ({ chat: echo, bodies: [], store: createFakeStore({ roles: ROLES }) });
before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: ROLES[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (st.store.http(req, res, u)) return;
    if (p === '/api/agent-platform/agent-chat' && req.method === 'POST') {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => {
        const body = JSON.parse(raw || '{}');
        st.bodies.push(body);
        res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8' });
        res.end(st.chat(body));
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
const shot = async (page, name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(150); await page.screenshot({ path: path.join(SHOTS, name) }); } };
async function open(t, url, prep) {
  st = fresh();
  if (prep) prep(st);
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + url);
  return page;
}
const hash = page => page.evaluate(() => location.hash);
const toastText = page => page.$eval('#toast', e => e.hidden ? '' : e.textContent);
const scenRows = page => page.$$eval('#cpSide .cp-scen', ss => ss.map(s => [s.querySelector('b').textContent, (s.querySelector('.ev-res .pill') || { textContent: '' }).textContent,
  (s.querySelector('.ev-res span:last-child') || { textContent: '' }).textContent]));
const pubBtn = page => page.$eval('#pubDlg [data-pub][data-act]', b => [b.textContent, b.disabled]);

test('[전체 실행]: 시나리오마다 배지 · 이유 · 요약, 개발자는 실패면 게시 요청이 막히고(안내), 초안을 고치면 다시 실행, 모두 통과하면 요청 → 스냅숏에 시험 요약 / the scenario run: badges, reasons and the summary; a developer request is blocked on failures (with the notice) and after edits, and a passing run lets the request through with the summary on the snapshot', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/bank-recon', s => {
    s.store.st.judge = (sc, a, i) => i === 1 ? { pass: false, reason: '확인 필요 건만 보여 주지 않았습니다', writes: [] } : { pass: true, reason: '기대와 같습니다' };
  });
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="tests"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#cpSide .cp-sh h2').textContent, document.getElementById('evSum').textContent,
    document.querySelector('#cpSide [data-act="ev-run"]').textContent, document.querySelector('#cpSide [data-act="ev-run"]').disabled]),
    ['시험 시나리오', '시나리오 2개 · 실행 전', '전체 실행', false]);
  await page.click('#cpSide [data-act="ev-run"]');
  await until(async () => (await page.$eval('#evSum', e => e.textContent)) === '1/2 통과 · 12-05 10:20', 'run done');
  assert.deepEqual(await scenRows(page), [[BANK1, '통과', '기대와 같습니다'], [BANK2, '실패', '확인 필요 건만 보여 주지 않았습니다']]);
  assert.deepEqual([st.store.st.evals.length, st.store.st.evals[0].body.specs.map(x => [x.code, typeof x.sample]), await toastText(page)],
    [1, [['bank.deposit.read', 'string']], '시험 1/2 통과 · 통과하지 못한 1개의 이유를 시험 칸에서 확인하세요.']);
  assert.equal(await page.$eval('#cpBLast', e => e.textContent), '전체 실행 · 1/2 통과 · 12-05 10:20');   // 접힌 막대도 / the collapsed bar too
  await shot(page, 'p7_eval_panel.png');
  // 서랍: 시험 카드 · 개발자 게시 요청 막힘 + 안내 / the drawer: the scenario card and the blocked developer request with its notice
  await page.click('.cp-head [data-act="cp-pub"]');
  await page.waitForSelector('#pubDlg[open] #sec-eval');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#sec-eval .pill').textContent, document.querySelector('#sec-eval > p').textContent,
    [...document.querySelectorAll('#sec-eval tbody tr')].map(tr => [...tr.cells].map(c => c.textContent))]),
    ['확인 필요', '시험 1/2 통과 · 12-05 10:20 · 실패 1개', [[BANK1, '일치 2건, 확인 필요 1건', '통과', '기대와 같습니다'], [BANK2, '확인 필요 건만 목록', '실패', '확인 필요 건만 보여 주지 않았습니다']]]);
  assert.deepEqual(await pubBtn(page), ['게시 승인 요청', true]);
  assert.match(await page.$eval('#pubBody', e => e.textContent), /시험 시나리오 2개 가운데 1개가 통과하지 못했습니다/);
  await shot(page, 'p7_eval_drawer_blocked.png');
  // 모두 통과로 다시 실행(서랍 안 [전체 실행]) → 요청할 수 있다 / run again from the drawer, all passing → the request opens
  st.store.st.judge = () => ({ pass: true, reason: '기대와 같습니다' });
  await page.click('#sec-eval [data-act="ev-run"]');
  await until(async () => (await page.$eval('#sec-eval > p', e => e.textContent)) === '시험 2/2 통과 · 12-05 10:20', 'second run');
  assert.deepEqual([await page.$eval('#sec-eval .pill', e => e.textContent), await pubBtn(page)], ['통과', ['게시 승인 요청', false]]);
  // 초안을 고치면(시나리오 추가) 지난 결과가 되어 다시 막힌다 / an edit (a new scenario) makes the result stale and blocks again
  await page.keyboard.press('Escape');
  await page.fill('#scAsk', '오늘 입금 없으면 알려 줘');
  await page.click('#cpSide [data-act="cp-scen-add"]');
  await until(async () => /^지난 결과 2\/2 통과 · 다시 실행 필요/.test(await page.$eval('#evSum', e => e.textContent)), 'stale');
  assert.deepEqual((await scenRows(page)).map(r => r.slice(0, 2)), [[BANK1, '통과'], [BANK2, '통과'], ['오늘 입금 없으면 알려 줘', '']]);
  await until(async () => st.store.find('bank-recon').scenarios.length === 3, 'saved');
  await page.click('.cp-head [data-act="cp-pub"]');
  await page.waitForSelector('#pubDlg[open] #sec-eval');
  assert.deepEqual([await pubBtn(page), /시험을 돌린 뒤 초안이 바뀌었습니다/.test(await page.$eval('#pubBody', e => e.textContent))], [['게시 승인 요청', true], true]);
  await page.click('#sec-eval [data-act="ev-run"]');
  await until(async () => (await page.$eval('#sec-eval > p', e => e.textContent)) === '시험 3/3 통과 · 12-05 10:20', 'third run');
  await until(async () => !(await pubBtn(page))[1], 'request enabled');
  await page.click('#pubDlg [data-pub][data-act="request-pub"]');
  await until(async () => /스냅숏으로 고객사 관리자에게 게시 승인을 요청했습니다/.test(await toastText(page)), 'requested');
  const a = st.store.find('bank-recon'), v = a.candidate;
  assert.deepEqual([a.pending, a.versions.find(x => x.v === v).eval], [true, { passed: 3, total: 3, all_pass: true, at: '12-05 10:20' }]);
  await page.keyboard.press('Escape');
  await page.click('.cp-head [data-act="cp-ver-menu"]');
  assert.match(await page.$eval('.cp-verp .menu [data-v="' + v + '"] small', e => e.textContent), /시험 3\/3 통과$/);
});

test('관리자: 실패가 있으면 서랍에 사유 칸 → 사유와 함께 게시, 그 버전 기록(gate)에 남고 서랍 · 버전 목록이 알린다 / an admin publishes a failing version only with a reason, kept in its gate and shown by the drawer and the version list', async t => {
  const page = await open(t, '/agent-platform?as=8#dev/bank-recon', s => { s.store.st.judge = (sc, a, i) => ({ pass: i === 0, reason: i ? '목록이 아니라 한 줄로 답했습니다' : '기대와 같습니다' }); });
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="tests"]');
  await page.click('#cpSide [data-act="ev-run"]');
  await until(async () => (await page.$eval('#evSum', e => e.textContent)) === '1/2 통과 · 12-05 10:20', 'run done');
  await page.click('.cp-head [data-act="cp-pub"]');
  await page.waitForSelector('#pubDlg[open] #pubReason');
  assert.deepEqual([await pubBtn(page), await page.$eval('#pubDlg .pub-reason .note', e => e.textContent)],
    [['확인 후 게시', true], '시험 시나리오를 모두 통과하지 않은 버전입니다 (1/2 통과). 사유를 남기면 게시할 수 있고, 사유는 이 버전의 기록에 남습니다.']);
  await page.fill('#pubReason', '모의 응답 값 차이라 실제 데이터로 확인했습니다');
  await until(async () => !(await pubBtn(page))[1], 'enabled with a reason');
  await shot(page, 'p7_admin_reason.png');
  await page.click('#pubDlg [data-act="publish"]');
  await page.waitForSelector('#cfmDlg[open]');
  await page.click('#cfmOk');
  await until(async () => /게시를 마쳤습니다\. 사유를 기록에 남겼습니다\./.test(await toastText(page)), 'published');
  const pub = st.store.st.calls.filter(c => c.method === 'POST' && c.path.endsWith('/bank-recon/publish'));
  assert.deepEqual([pub.length, pub[0].body.reason, pub[0].body.v], [1, '모의 응답 값 차이라 실제 데이터로 확인했습니다', 1]);
  assert.deepEqual(st.store.find('bank-recon').versions[0].gate, { by: 'u3', at: pub[0].body.at, reason: '모의 응답 값 차이라 실제 데이터로 확인했습니다', eval: '시험 1/2 통과' });
  assert.match(await page.$eval('#sec-eval', e => e.textContent), /게시본 v1은 관리자가 사유를 남기고 게시했습니다 · 박지훈 .* · 시험 1\/2 통과 · 사유 모의 응답 값 차이라 실제 데이터로 확인했습니다/);
  await page.keyboard.press('Escape');
  await page.click('.cp-rail [data-v="versions"]');
  assert.match(await page.$eval('#cpSide [data-act="pv-ver"][data-v="1"] .lsub', e => e.textContent), /시험 1\/2 통과 · 사유를 남기고 게시$/);
});

test('[모두 승인]: 확인 카드 둘 → 두 승인 id 를 한 번에 · 한 번만(에이전트 시험), 에이전트 화면 대화도 같다 / approve-all sends both approval ids at once and only once, in the agent test and the agent screen chat', async t => {
  const page = await open(t, '/agent-platform#dev/ship-check', s => { s.chat = twoWrites; });
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-head [data-act="cp-test"]');
  await page.fill('#tcIn', 'DRAM-KIT 와 SSD-512 두 건 등록해 줘');
  await page.press('#tcIn', 'Enter');
  await until(async () => !!(await page.$('#tcLog [data-act="tc-approve-all"]')), 'two cards');
  assert.deepEqual(await page.evaluate(() => { const cs = [...document.querySelectorAll('#tcLog .tc-cfm')];
    return [cs.length, document.querySelector('#tcLog .tc-allbar').textContent, cs[cs.length - 1].nextElementSibling.className]; }),
    [2, '확인 카드 2개 · 내용을 모두 확인했으면 한 번에 승인합니다모두 승인 (2개)', 'tc-allbar']);   // 마지막 카드 바로 아래 / right under the last card
  await shot(page, 'p7_approve_all.png');
  await page.click('#tcLog [data-act="tc-approve-all"]');
  await until(async () => /두 건을 등록했습니다\./.test(await page.$eval('#tcLog', e => e.textContent)), 'approved');
  assert.deepEqual([st.bodies.length, st.bodies[1].approvals, st.bodies[1].message], [2, ['ap1.one', 'ap1.two'], '']);
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('#tcLog [data-act="tc-approve-all"]').length, [...document.querySelectorAll('#tcLog .tc-cfm .pill')].map(p => p.textContent),
    document.querySelector('#tcLog .tc-u.ok').textContent]),
    [0, ['승인함', '승인함'], '모두 승인 · 2건 · 판매 주문 등록 · 품목 코드 DRAM-KIT · 주문 수량 2 · 판매 주문 등록 · 품목 코드 SSD-512 · 주문 수량 2']);
  assert.equal(st.bodies[1].history.length, 2);   // 앞 턴(요청 · 확인 안내)만 이전 대화로 / the earlier turn only
  // 에이전트 화면 대화(게시본, mode run) / the agent screen chat (published, run mode)
  await page.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  await page.waitForSelector('.ag-chat #tcIn');
  await page.fill('.ag-chat #tcIn', '두 건 등록해 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await until(async () => !!(await page.$('.ag-chat [data-act="tc-approve-all"]')), 'run chat cards');
  await page.click('.ag-chat [data-act="tc-approve-all"]');
  await until(async () => /두 건을 등록했습니다\./.test(await page.$eval('.ag-chat .tc-log', e => e.textContent)), 'run chat approved');
  assert.deepEqual([st.bodies.length, st.bodies[2].mode, st.bodies[3].mode, st.bodies[3].approvals], [4, 'run', 'run', ['ap1.one', 'ap1.two']]);
});

test('오른쪽 메뉴: 쓰기 · 만들기 · 관리 · 운영(제목 AI Agent 플랫폼), 실행 사용자는 쓰기 묶음만 · 운영 화면 잠금 · 실행 이력 단추 없음 / the nav: four groups under the AI Agent 플랫폼 title; runners get the use group only, a locked operations page and no run-history button', async t => {
  const navOf = page => page.evaluate(() => [document.querySelector('#inav .inav-head').textContent, document.getElementById('inav').getAttribute('aria-label'),
    [...document.querySelectorAll('#inav .inav-label')].map(l => l.textContent + ':' + (() => { const out = []; let n = l.nextElementSibling;
      while (n && !n.classList.contains('inav-label') && !n.classList.contains('inav-foot')) { if (n.matches('.inav-item:not(.sub)')) out.push(n.textContent); n = n.nextElementSibling; } return out.join('|'); })())]);
  {
    const page = await open(t, '/agent-platform#agents');
    await page.waitForSelector('#inav .inav-foot');
    assert.deepEqual(await navOf(page), ['AI Agent 플랫폼', 'AI Agent 플랫폼 메뉴', ['쓰기:대화|AI Agent 리스트', '만들기:AI Agent 개발 및 등록|API 서비스 요청',
      '관리:API 리스트|API 권한|사용자 및 권한|보안 경고|API 시뮬레이션', '운영:운영 현황|실행 이력|API 호출|실행 오류|사용량']]);
    assert.equal(await page.$eval('#inav .inav-empty', e => e.previousElementSibling.dataset.to), '#chats');   // 최근 대화는 '대화' 바로 아래 / recent chats sit right under '대화'
    assert.doesNotMatch(await page.$eval('#inav', e => e.textContent), /Service|에이전트 설정/);
    await shot(page, 'p7_nav_operator.png');
  }
  {
    const page = await open(t, '/agent-platform?as=5#agents');
    await page.waitForSelector('#inav .inav-foot');
    assert.deepEqual((await navOf(page))[2], ['쓰기:대화|AI Agent 리스트', '만들기:AI Agent 개발 및 등록|API 서비스 요청', '관리:API 리스트|API 시뮬레이션', '운영:실행 이력|API 호출|실행 오류']);
  }
  {
    const page = await open(t, '/agent-platform?as=7#agents');
    await page.waitForSelector('#inav .inav-foot');
    assert.deepEqual((await navOf(page))[2], ['쓰기:대화|AI Agent 리스트']);
    assert.match(await page.$eval('#inav .inav-foot', e => e.textContent), /이 역할에서 숨긴 메뉴 12개/);
    await page.evaluate(() => { location.hash = '#runs'; });
    await until(async () => /이 화면은 에이전트 개발자와 고객사 관리자 · 플랫폼 운영자만 볼 수 있습니다/.test(await page.$eval('#page', e => e.textContent)), 'runs locked');
    await page.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
    await page.waitForSelector('.run-frame');
    assert.equal(await page.$('[data-act="run-all"]'), null);
    await shot(page, 'p7_nav_runner.png');
  }
});

test('개발 목록 카드 · [새 에이전트] 템플릿(조회형 = 표 화면 · 지시문 · 시험 시나리오 3개), 시험 칸 막대: 입력 자리 포커스 = 펼치고 입력창, 시나리오 ▶ = 펼치고 보내기 / development cards, the lookup template (table screen, instructions, three scenarios), and the test bar: focusing its input stand-in expands it, the play button of a scenario expands and sends', async t => {
  const page = await open(t, '/agent-platform?as=5#dev');
  await page.waitForSelector('#page .dev-card');
  assert.deepEqual(await page.$$eval('#page .dev-card .name-btn', bs => bs.map(b => b.textContent)), ['출하 준비 점검', '은행 입금 대사', '재고 예측 계산기']);
  await shot(page, 'p7_dev_cards.png');
  await page.click('#page [data-act="pick"]');
  assert.deepEqual(await page.$$eval('.dev-menu [data-tpl]', bs => bs.map(b => [b.dataset.tpl, b.querySelector('b').textContent, b.querySelector('small').textContent])),
    [['lookup', '조회형', '조회 API 묶음 · 표 화면 · 예: 재고 · 주문 조회 도우미'], ['approve', '승인형', '조회 + 쓰기 전 확인 · 예: 판매 주문 등록 도우미'], ['report', '보고서형', '여러 조회 + 요약 · 예: 일일 업무 요약 보고']]);
  await shot(page, 'p7_dev_templates.png');
  await page.click('.dev-menu [data-tpl="lookup"]');
  await until(async () => /^#dev\/draft-[a-z0-9]+$/.test(await hash(page)) && !!(await page.$('.cp .sa-frame')), 'template draft');
  const id = (await hash(page)).slice(5), made = st.store.find(id);
  assert.deepEqual([made.name, made.tools, made.screen, made.scenarios.length, /^# 재고 · 주문 조회 도우미/.test(made.instructions), made.owner, made.allowed],
    ['재고 · 주문 조회 도우미', ['inventory.read', 'order.read'], 'table', 3, true, 'u2', ['u2']]);
  assert.equal(await toastText(page), '조회형 템플릿으로 새 초안을 만들었습니다. 시험 시나리오 3개도 넣어 두었습니다. 고칠 때마다 자동 저장됩니다.');
  assert.match(await page.$eval('.sa-frame', f => f.getAttribute('srcdoc')), /조회하는 중입니다\.[\s\S]*항목/);   // 표 화면 / the table screen
  // 시험 칸 막대: 처음엔 접힘(마지막 결과 한 줄), 입력 자리에 포커스 → 펼치고 진짜 입력창으로 / the bar starts collapsed; focusing its input stand-in expands to the real composer
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cp').classList.contains('b-closed'), document.getElementById('cpBLast').textContent]),
    [true, '아직 시험하지 않았습니다. 펼쳐서 에이전트에게 요청해 보세요.']);
  await page.focus('#cpBq');
  await until(async () => await page.evaluate(() => !document.getElementById('cp').classList.contains('b-closed') && document.activeElement.id === 'tcIn'), 'expanded on focus');
  await page.click('[data-act="cp-bottom"]');
  assert.equal(await page.evaluate(() => document.getElementById('cp').classList.contains('b-closed')), true);
  // 시나리오 ▶ = 펼치고 아래 시험 칸에서 바로 보낸다 / a scenario's play button expands and sends it
  await page.click('.cp-rail [data-v="tests"]');
  await page.click('#cpSide [data-act="cp-scen-run"][data-v="0"]');
  await until(async () => /시험 답: DRAM-KIT 재고 얼마나 남았어\?/.test(await page.$eval('#tcLog', e => e.textContent)), 'scenario sent');
  assert.deepEqual([st.bodies.length, st.bodies[0].message, st.bodies[0].agent.tools.map(x => x.code), await page.evaluate(() => document.getElementById('cp').classList.contains('b-closed'))],
    [1, 'DRAM-KIT 재고 얼마나 남았어?', ['inventory.read', 'order.read'], false]);
  await page.click('[data-act="cp-bottom"]');
  assert.equal(await page.$eval('#cpBLast', e => e.textContent), '최근 시험 · DRAM-KIT 재고 얼마나 남았어? → 시험 답: DRAM-KIT 재고 얼마나 남았어?');
  await shot(page, 'p7_test_bar.png');
  // 목록 카드에 새 초안(시나리오 3개 · 실행 전) / the new draft's card
  await page.click('.cp-head [data-to="#dev"]');
  await until(async () => (await page.$$('#page .dev-card')).length === 4, 'four cards');
  assert.deepEqual(await page.$eval('#page .dev-card:last-child', c => [c.querySelector('.name-btn').textContent, [...c.querySelectorAll('.dev-facts dd')].map(d => d.textContent)]),
    ['재고 · 주문 조회 도우미', ['게시본 없음', '2개', '시나리오 3개 · 실행 전', made.updated]]);
});

test('게시 대상: 기본 정보에서 빠지고 게시 서랍 카드로, 빼고 더하면 초안에 자동 저장되고 서랍은 열린 채 / the publish target leaves the basic info for a drawer card; removing and adding users autosaves and keeps the drawer open', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/bank-recon');
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="settings"]');
  await page.waitForSelector('#sec-basic');
  assert.deepEqual(await page.evaluate(() => [!!document.querySelector('#sec-basic [data-chg="ag-allow-add"], #sec-basic [data-act="ag-allow-del"]'), /허용 사용자/.test(document.getElementById('sec-basic').textContent)]), [false, false]);
  await page.click('#sec-basic [data-act="pub-target"]');
  await page.waitForSelector('#pubDlg[open] #sec-target');
  const chips = () => page.$$eval('#sec-target .pchip', ps => ps.map(p => p.firstChild.textContent.trim()));
  assert.deepEqual([await chips(), await page.$eval('#sec-target h4', e => e.textContent), await page.evaluate(() => document.activeElement.dataset.chg)], [['이서연', '박지훈', '최유진'], '게시 대상', 'ag-allow-add']);
  await page.click('#sec-target [data-act="ag-allow-del"][data-v="u4"]');
  await until(async () => (await chips()).length === 2, 'removed');
  await page.selectOption('#sec-target [data-chg="ag-allow-add"]', 'u5');
  await until(async () => (await chips()).join() === '이서연,박지훈,정도윤', 'added');
  await until(async () => st.store.find('bank-recon').allowed.join() === 'u2,u3,u5', 'saved');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('pubDlg').open, [...document.querySelectorAll('#pubDlg .chk h4')].map(h => h.textContent).slice(0, 3)]),
    [true, ['시험 시나리오', '게시 대상', '변경 비교']]);
  await shot(page, 'p7_publish_target.png');
});

test('검토 반영: 지문 밖(게시 대상)을 고쳐도 저장 답이 오면 서랍이 스스로 풀린다, 자동 저장이 단계 키 순서를 바꿔도 v3 와 같은 초안이고 통과한 v3 승인에는 사유 칸이 없다 / review fixes: an edit outside the fingerprint unblocks the open drawer once the save replies; key reordering by autosave keeps the draft equal to v3, and approving a passing v3 asks for no reason', async t => {
  {
    const page = await open(t, '/agent-platform?as=5#dev/bank-recon');
    await page.waitForSelector('.cp .sa-frame');
    await page.click('.cp-head [data-act="cp-pub"]');
    await page.waitForSelector('#pubDlg[open] #sec-eval');
    await page.click('#sec-eval [data-act="ev-run"]');
    await until(async () => !(await pubBtn(page))[1], 'request enabled after the run');
    await page.click('#sec-target [data-act="ag-allow-del"][data-v="u4"]');     // 지문 밖 편집 / an edit outside the fingerprint
    await until(async () => st.store.find('bank-recon').allowed.join() === 'u2,u3', 'saved');
    await until(async () => !(await pubBtn(page))[1] && (await page.$eval('#sec-eval > p', e => e.textContent)) === '시험 2/2 통과 · 12-05 10:20', 'drawer unblocked by the save reply');
    assert.equal(await page.evaluate(() => document.getElementById('pubDlg').open), true);
  }
  {
    const page = await open(t, '/agent-platform#dev/ship-check');
    await page.waitForSelector('.cp .sa-frame');
    await page.click('.cp-rail [data-v="tests"]');
    await page.fill('#scAsk', 'WEB-1203-009 출하 점검해 줘');
    await page.click('#cpSide [data-act="cp-scen-add"]');
    await until(async () => (st.store.find('ship-check').scenarios || []).length === 4, 'saved scenario');
    // 자동 저장이 단계 키 순서를 바꿔도 정의는 v3 와 같다(새 스냅숏 아님) / autosave reorders step keys, yet the definition still equals v3
    assert.deepEqual(await page.evaluate(() => [Object.keys(agentOf('ship-check').steps[1]).join(), Object.keys(snapOf(agentOf('ship-check'), 3).def.steps[1]).join(),
      pubPlan(agentOf('ship-check')).kind, document.querySelector('.cp-head .cp-ver').textContent]), ['name,code,binds,each', 'name,code,each,binds', 'existing', 'v3 · 승인 대기']);
    await page.click('#cpSide [data-act="ev-run"]');
    await until(async () => (await page.$eval('#evSum', e => e.textContent)) === '4/4 통과 · 12-05 10:20', 'run done');
    await page.evaluate(() => { location.hash = '#users'; });
    await page.waitForSelector('[data-act="q-approve"][data-id="ship-check"]');
    await page.click('[data-act="q-approve"][data-id="ship-check"]');
    await page.waitForSelector('#cfmDlg[open]');
    assert.deepEqual(await page.evaluate(() => [!!document.getElementById('cfmReason'), /v3 · 시험 4\/4 통과/.test(document.getElementById('cfmBody').textContent)]), [false, true]);
    await page.click('#cfmOk');
    await until(async () => (await toastText(page)) === '출하 준비 점검 v3 게시 완료', 'approved without a reason');
    const pub = st.store.st.calls.filter(c => c.method === 'POST' && c.path.endsWith('/ship-check/publish'));
    const v3 = st.store.find('ship-check').versions.find(x => x.v === 3);
    assert.deepEqual([pub.length, 'reason' in pub[0].body, v3.eval, 'gate' in v3], [1, false, { passed: 4, total: 4, all_pass: true, at: '12-05 10:20' }, false]);
  }
});

test('시나리오 시험 데이터: 시드 배지, [전체 실행]은 명세만 보내고, JSON 칸 검사 · 적용 = 초안 자동 저장 + 다시 실행 필요, ▶ 실행에 그 데이터, 지우기 / per-scenario test data: seed pills, the run sends only specs, the JSON box checks, applying autosaves and marks the run stale, the play button sends the data, clearing removes it', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="tests"]');
  const pills = () => page.$$eval('#cpSide .cp-scen', ss => ss.map(s => (s.querySelector('.lsub .pill') || { textContent: '' }).textContent));
  assert.deepEqual(await pills(), ['시험 데이터 2개', '시험 데이터 2개', '']);
  // [전체 실행]: 화면은 명세만 보낸다(시험 데이터는 저장된 초안에서 서버가 붙인다) / the page sends only the specs; the server adds the stored data
  await page.click('#cpSide [data-act="ev-run"]');
  await until(async () => (await page.$eval('#evSum', e => e.textContent)) === '3/3 통과 · 12-05 10:20', 'run done');
  assert.deepEqual(Object.keys(st.store.st.evals[0].body), ['specs']);
  // 셋째 시나리오의 JSON 칸: 비어 있고 쓸 수 있는 코드를 알린다 / the third scenario's box: empty, naming the usable codes
  await page.click('#cpSide [data-act="cp-scen-data"][data-v="2"]');
  await until(async () => page.evaluate(() => !!document.activeElement && document.activeElement.id === 'scDataIn-2'), 'box focused');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('scDataIn-2').value, document.querySelector('[data-act="cp-scen-data"][data-v="2"]').getAttribute('aria-expanded'),
    /쓸 수 있는 코드 · order\.read, inventory\.read, salesorder\.create/.test(document.getElementById('scData-2').textContent), !!document.querySelector('#scData-2 [data-act="cp-scen-data-clear"]')]),
    ['', 'true', true, false]);
  // 검사: 모양 · 붙이지 않은 코드 · 객체가 아닌 응답(칸의 글은 그대로) / checks: the shape, unattached codes, non-object responses (the text stays)
  const tryApply = async text => {
    await page.fill('#scDataIn-2', text);
    await page.click('#scData-2 [data-act="cp-scen-data-save"]');
    return page.evaluate(() => [document.querySelector('#scData-2 .dlg-err').textContent, document.getElementById('scDataIn-2').value]);
  };
  assert.deepEqual(await tryApply('{bad'), ['JSON 모양이 올바르지 않습니다. {"API 코드": {응답}} 모양으로 써 주세요.', '{bad']);
  assert.equal((await tryApply('{"bank.deposit.read": {"rows": []}}'))[0], '붙이지 않은 API 코드가 있습니다: bank.deposit.read');
  assert.equal((await tryApply('{"order.read": [1]}'))[0], '응답은 JSON 객체여야 합니다: order.read');
  assert.equal('test_data' in st.store.find('ship-check').scenarios[2], false);
  // 적용 → 칸이 닫히고 배지, 초안 자동 저장, 지난 결과(다시 실행 필요) / apply: the box closes with a pill, the draft autosaves, the run turns stale
  const DATA = { 'order.read': { orderId: 'WEB-1203-009', customer: '가상 고객', items: [{ sku: 'SSD-512', qty: 3 }] } };
  await page.fill('#scDataIn-2', JSON.stringify(DATA));
  await page.click('#scData-2 [data-act="cp-scen-data-save"]');
  await until(async () => /^시험 데이터를 적용했습니다/.test(await toastText(page)), 'applied');
  assert.deepEqual([await pills(), await page.evaluate(() => [!!document.getElementById('scData-2'), document.activeElement.dataset.act, document.activeElement.dataset.v])],
    [['시험 데이터 2개', '시험 데이터 2개', '시험 데이터 1개'], [false, 'cp-scen-data', '2']]);
  await until(async () => JSON.stringify(st.store.find('ship-check').scenarios[2].test_data) === JSON.stringify(DATA), 'saved');
  await until(async () => /^지난 결과 3\/3 통과 · 다시 실행 필요/.test(await page.$eval('#evSum', e => e.textContent)), 'stale');
  // ▶ = 그 시나리오의 시험 데이터로 보낸다(시드 데이터도) / the play button sends that scenario's data (the seeded one too)
  const idle = () => until(async () => page.evaluate(() => !tcSt(testKey(curAg)).busy), 'test chat idle');
  await page.click('#cpSide [data-act="cp-scen-run"][data-v="2"]');
  await until(async () => st.bodies.length === 1, 'first sent');
  await idle();
  await page.click('#cpSide [data-act="cp-scen-run"][data-v="1"]');
  await until(async () => st.bodies.length === 2, 'second sent');
  await idle();
  assert.deepEqual(st.bodies.map(b => [b.mode, b.message, Object.keys(b.test_data || {})]),
    [['test', '출하 점검해 줘', ['order.read']], ['test', 'WEB-1203-002 출하 가능한지 확인해 줘', ['order.read', 'inventory.read']]]);
  assert.deepEqual([st.bodies[0].test_data, st.bodies[1].test_data['inventory.read'].stock.map(x => [x.sku, x.available])], [DATA, [['DRAM-KIT', 128], ['PROBE-01', 50]]]);
  // 다시 열면 적용한 JSON, [시험 데이터 지우기] → 배지 없음 · 저장에서도 빠진다 / reopening shows the JSON; clearing drops the pill and the saved data
  await page.click('#cpSide [data-act="cp-scen-data"][data-v="2"]');
  assert.deepEqual(JSON.parse(await page.$eval('#scDataIn-2', e => e.value)), DATA);
  await shot(page, 'p9_scen_data.png');
  await page.click('#scData-2 [data-act="cp-scen-data-clear"]');
  await until(async () => (await toastText(page)) === '시험 데이터를 지웠습니다.', 'cleared');
  assert.deepEqual(await pills(), ['시험 데이터 2개', '시험 데이터 2개', '']);
  await until(async () => !('test_data' in st.store.find('ship-check').scenarios[2]), 'saved without');
});
