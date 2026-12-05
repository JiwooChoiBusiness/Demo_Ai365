// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_builtin_ui.cjs
// AI Agent 플랫폼 기본 제공 에이전트 4개의 전문 화면(2026-12-05 사용자 결정): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 · 서버 도구 목록
// (tests/fixtures/agent_platform_builtin_tools.json = 서버 /api/agent-platform/builtin-tools 의 답) · 실행 엔진 SSE 대본 · /email 자리 화면을 대신한다(네트워크 · Gemini · DB 없음).
// - 웹 주문 자동화: 틀 안 [주문 점검] = 실행 엔진(run · agent_id · output_example · output_note · 서버 도구 2개), 판정 · 건수는 화면 코드가 센다,
//   주문 줄 → 품목 판정 → [판매 주문 등록] = 쓰기(confirm → 플랫폼 확인 창 → 승인 한 번 → {written}) → 등록 완료, 같은 주문은 다시 쓰지 않음
// - 영업 수요 예측: [전망 실행] → 합계 · 매출 · 증감 · 막대(7개) · 품목 표 · 출하 위험(D-n)을 화면 코드가 계산, 모의(예시 데이터) 안내
// - 개인 업무 관리: [오늘 업무 정리] → 일정 · 빈 시간 합계 · 메일 · 할 일 제안, [일정 추가] = 쓰기(확인 창 → 승인 → 화면 안내), 비면 묻지 않고 안내
// - 이메일 주문 자동화: /email#view=order 임베드 · MCP 도구 11개 안내 · [새로 고침], 오른쪽 대화 = agent_id + MCP 도구, 승인한 쓰기 뒤 /email 다시 불러오기
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_builtin_ui.cjs
// The four built-in agents' screens (user decision 2026-12-05) against a fake server in this file (the page, the role, the server tool
// list fixture, scripted runtime SSE and a stand-in /email page; no network, Gemini or DB): web orders (the frame's check goes through
// the runtime with agent_id, output_example, output_note and the two server tools; verdicts and counts computed by the screen; a row
// opens the item verdicts and the register write goes confirm → platform dialog → one approval → {written}), demand (totals, revenue,
// changes, seven bars, the item table and at-risk D-n computed by the screen; the mock note), personal work (summary with the free-time
// total and suggestions; adding an event as a confirmed write) and email orders (the /email#view=order embed, the eleven MCP tools, the
// chat with agent_id, and a reload of /email after an approved write). Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const BI_TOOLS = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/agent_platform_builtin_tools.json'), 'utf8'));
const SHOTS = process.env.AI365_SHOTS || '';
const MOCK_NOTE = '이번 결과는 시험용 예시 응답 기준입니다. 실제 회사 API 는 부르지 않았습니다.';

const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
const done = (extra) => ev('done', Object.assign({ answer: '결과를 만들었습니다', stopped: 'end', model: 'gemini-3.5-flash', models: ['gemini-3.5-flash'], rounds: 2, calls: 1,
  executed: 1, pending: [], ms: 1800, result: null, mock: false }, extra || {}));
const think = n => ev('thinking', { round: n, text: n === 0 ? '승인한 쓰기 작업을 실행하는 중' : '요청을 살펴 쓸 도구를 고르는 중' });
const toolRun = (id, code, name, args, state, source, write) => [ev('tool_call', { id, fn: code.replace(/[^A-Za-z0-9_]+/g, '_'), code, name, args, write: !!write, parallel: 1, batch_size: 1, state }),
  ev('tool_result', { id, ok: true, summary: '완료', preview: '{}', truncated: false, source })];
const confirmOf = (id, code, name, args, summary) => [ev('tool_call', { id: 'c1', fn: code.replace(/[^A-Za-z0-9_]+/g, '_'), code, name, args, write: true, parallel: 1, batch_size: 1, state: 'confirm' }),
  ev('confirm', { id, call_id: 'c1', code, name, args, summary }), ev('say', { text: '확인이 필요한 작업이 있습니다.\n- ' + summary, final: true }),
  done({ stopped: 'confirm', answer: '확인이 필요한 작업이 있습니다.\n- ' + summary, pending: [id] })];

/* 서버 도구 값(app/agent_platform_builtin.py 예시 데이터와 같은 숫자) / the server tools' values (the same numbers as the example data) */
const ORDERS = [
  { id: 'WEB-1203-001', customer: '다온전자', received: '08:12', dueDate: '2026-12-09', so: '', items: [{ sku: 'DRAM-KIT', qty: 30, available: 128 }] },
  { id: 'WEB-1203-002', customer: '한성디바이스', received: '08:47', dueDate: '2026-12-10', so: '', items: [{ sku: 'DRAM-KIT', qty: 12, available: 128 }, { sku: 'PROBE-01', qty: 52, available: 50 }] },
  { id: 'WEB-1203-003', customer: '누리테크', received: '09:30', dueDate: '2026-12-12', so: '', items: [{ sku: 'NAND-BOARD', qty: 10, available: 15 }, { sku: 'SSD-512', qty: 8, available: 42 }] },
  { id: 'WEB-1203-004', customer: '미래정밀', received: '10:05', dueDate: '2026-12-07', so: '', items: [{ sku: 'SSD-EMPTY', qty: 5, available: 0 }] },
  { id: 'WEB-1203-005', customer: '서진모듈', received: '10:21', dueDate: '2026-12-08', so: '', items: [{ sku: 'SSD-512', qty: 20, available: 42 }] },
  { id: 'WEB-1203-006', customer: '다온전자', received: '11:02', dueDate: '2026-12-15', so: '', items: [{ sku: 'HBM-MOD', qty: 12, available: 8 }] }];
const DEMAND = { baseMonth: '2026-11', targetMonth: '2026-12', method: '최근 6개월 실적의 선형 추세(최소제곱)를 한 달 늘림', mape: 10.4,
  months: ['2026-06', '2026-07', '2026-08', '2026-09', '2026-10', '2026-11'],
  products: [{ sku: 'DRAM-KIT', name: 'DRAM 모듈 키트', history: [96, 104, 99, 112, 118, 124], forecast: 128, price: 185000 },
    { sku: 'SSD-512', name: 'SSD 512GB', history: [210, 198, 225, 240, 236, 252], forecast: 261, price: 96000 },
    { sku: 'PROBE-01', name: '테스트 프로브', history: [60, 72, 64, 70, 81, 78], forecast: 83, price: 42000 },
    { sku: 'NAND-BOARD', name: 'NAND 평가 보드', history: [12, 9, 14, 11, 15, 16], forecast: 16, price: 320000 },
    { sku: 'HBM-MOD', name: 'HBM 모듈', history: [4, 5, 5, 7, 6, 8], forecast: 8, price: 1250000 }],
  risks: [{ orderId: 'WEB-1203-004', customer: '미래정밀', dueDate: '2026-12-07', sku: 'SSD-EMPTY', short: 5 },
    { orderId: 'WEB-1203-002', customer: '한성디바이스', dueDate: '2026-12-10', sku: 'PROBE-01', short: 2 }] };
const DAY = { date: '2026-12-05', events: [{ time: '14:00~15:00', subject: '주간 제품 리뷰', location: '회의실 A' }, { time: '15:30~16:00', subject: '벤더 정기 콜', location: '온라인 회의' }],
  free: [{ timeRange: '09:00~12:00', minutes: 180 }, { timeRange: '13:00~14:00', minutes: 60 }, { timeRange: '16:00~17:00', minutes: 60 }], unread: 12, important: 2,
  mails: [{ id: 'm1', from: '재무팀', subject: '3분기 예산안 검토 요청', when: '오늘 10:42', important: true }, { id: 'm2', from: '인사팀', subject: '보안 교육 안내', when: '오늘 08:51', important: false }],
  actions: [{ title: '3분기 예산안 검토 회신', why: '중요 메일 · 금요일 마감' }, { title: '주간 제품 리뷰 준비', why: '14:00 회의' }] };

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const fresh = () => ({ roles: { '': 'operator', 5: 'developer', 7: 'runner' }, chats: [], bodies: [], emailLoads: 0 });
const play = steps => async (req, res) => {
  res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-cache' });
  for (const s of steps) { if (typeof s === 'number') await new Promise(r => setTimeout(r, s)); else if (!res.destroyed) res.write(s); }
  if (!res.destroyed) res.end();
};
const EMAIL_PAGE = '<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>이메일 에이전트</title></head><body><h1 id="em">M코스메틱 이메일 에이전트(시험 자리 화면)</h1></body></html>';

before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/email') { st.emailLoads++; res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(EMAIL_PAGE); return; }
    if (p === '/api/agent-platform/role') return json({ role: st.roles[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (p === '/api/agent-platform/builtin-tools') return json(BI_TOOLS);
    if (p === '/api/agent-platform/tools') return json({ tools: [], count: 0, source: 'work-agents' });
    if (p === '/api/agent-platform/agent-chat' && req.method === 'POST') {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => { st.bodies.push(JSON.parse(raw || '{}')); const next = st.chats.shift(); if (!next) return json({ detail: 'stub' }, 404); next(req, res); });
      return;
    }
    json({ detail: 'stub' }, 404);   // 저장소 없음 = 화면 내장 시드(미리보기 모드) / no store = the page's built-in seed
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  base = 'http://127.0.0.1:' + server.address().port;
});
after(async () => {
  if (browser) await browser.close();
  if (server) { server.closeAllConnections(); await new Promise(r => server.close(r)); }
});

async function until(fn, what) { for (let i = 0; i < 300; i++) { if (await fn()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }
const shot = async (page, name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(200); await page.screenshot({ path: path.join(SHOTS, name), fullPage: true }); } };
async function open(t, url) {
  st = fresh();
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + url);
  return page;
}
async function frame(page) {
  const fh = await page.waitForSelector('.run-frame');
  const fr = await fh.contentFrame();
  await fr.waitForSelector('#runBtn');
  return fr;
}
// 틀 안 단추는 DOM click 으로 누른다(내용이 바뀌면 틀 높이가 따라 바뀌어 좌표 클릭이 빗나갈 수 있다) / DOM clicks inside the frame (its height follows the content, so coordinate clicks can miss)
const tap = (fr, sel) => fr.$eval(sel, b => b.click());

test('웹 주문 자동화: [주문 점검] = 실행 엔진(agent_id · output_example · 서버 도구), 판정 · 건수는 화면 코드, 줄 → 품목 판정 → [판매 주문 등록] 쓰기 확인 → 승인 한 번 → 등록 완료 / web orders: the check through the engine, verdicts in code, a row, then the confirmed register write', async t => {
  const page = await open(t, '/agent-platform#agent/web-order');
  const fr = await frame(page);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ag-main .card-head h2').textContent, document.querySelector('.ag-chat-head').textContent]),
    ['실행 화면', '웹 주문 자동화와 대화']);
  st.chats.push(play([think(1), ...toolRun('c1', 'web.order.list', '웹 주문 점검', {}, 'run', 'example'), 300, done({ result: { date: '2026-12-03', orders: ORDERS }, mock: true })]));
  await fr.click('#runBtn');
  await fr.waitForSelector('#result .wo-row');
  const b = st.bodies[0];
  assert.deepEqual([b.mode, b.agent_id, b.message, b.agent.tools.map(x => x.code), b.agent.confirm_writes, typeof b.output_note, 'stream_answer' in b],
    ['run', 'web-order', '실행 입력: {"할 일":"주문 점검","주문 번호":""}', ['web.order.list', 'web.order.register'], true, 'string', false]);
  assert.deepEqual(b.output_example, await page.evaluate(() => sampleOf(agentOf('web-order')).result));
  assert.deepEqual(await fr.evaluate(() => [[...document.querySelectorAll('#result .kpi .v')].map(v => v.textContent),
    [...document.querySelectorAll('#result .wo-row')].map(r => r.cells[0].textContent + ':' + r.cells[4].textContent)]),
    [['6건', '3건', '3건', '0건'], ['WEB-1203-001:출하 가능', 'WEB-1203-002:재고 부족', 'WEB-1203-003:출하 가능', 'WEB-1203-004:재고 부족', 'WEB-1203-005:출하 가능', 'WEB-1203-006:재고 부족']]);
  await until(async () => (await page.$eval('#runMock', e => e.textContent)) === MOCK_NOTE, 'mock note');
  // 부족한 주문은 등록 단추가 막힌다 / a short order cannot be registered
  await tap(fr, '#result .wo-row[data-id="WEB-1203-002"]');
  assert.deepEqual(await fr.evaluate(() => [[...document.querySelectorAll('.wo-detail tbody td:last-child')].map(td => td.textContent), document.getElementById('registerBtn').disabled]),
    [['충분', '2개 부족'], true]);
  await tap(fr, '#result .wo-row[data-id="WEB-1203-005"]');
  assert.equal(await fr.$eval('#registerBtn', e => e.disabled), false);
  const args = { orderId: 'WEB-1203-005' };
  st.chats.push(play([think(1), ...confirmOf('ap-wo', 'web.order.register', '판매 주문 등록', args, '판매 주문 등록 · 웹 주문 번호 WEB-1203-005')]));
  st.chats.push(play([think(0), ...toolRun('c1', 'web.order.register', '판매 주문 등록', args, 'approved', 'example', true),
    done({ result: { written: { orderId: 'WEB-1203-005', so: 'SO-2026-1203-0101' } }, mock: true })]));
  await tap(fr, '#registerBtn');
  await page.waitForSelector('#cfmDlg[open]');
  assert.match(await page.$eval('#cfmBody', e => e.textContent), /판매 주문 등록 web\.order\.register.*orderIdWEB-1203-005/);
  await shot(page, 'p9_t_weborder_confirm.png');
  await page.click('#cfmOk');
  await until(async () => /판매 주문을 등록했습니다 · SO-2026-1203-0101/.test(await fr.$eval('#result', e => e.textContent)), 'registered');
  const [w1, w2] = st.bodies.slice(1);
  assert.deepEqual([w1.message, w1.output_example, 'output_note' in w1, w2.approvals, w2.agent_id, w2.output_example],
    ['실행 입력: {"할 일":"판매 주문 등록","주문 번호":"WEB-1203-005"}\n쓰기 단계까지 실행', { written: { orderId: 'WEB-1203-005', so: 'SO-2026-1203-0101' } }, false,
      ['ap-wo'], 'web-order', w1.output_example]);
  assert.deepEqual(await fr.evaluate(() => [document.querySelector('.wo-row[data-id="WEB-1203-005"]').cells[4].textContent, document.querySelectorAll('#result .kpi .v')[3].textContent]),
    ['등록 완료', '1건']);
  // 같은 주문 번호는 다시 쓰지 않는다(엔진을 부르지 않음) / the same order never writes twice (no engine call)
  const n = st.bodies.length;
  assert.match((await page.evaluate(async () => (await runViaEngine(agentOf('web-order'), { '할 일': '판매 주문 등록', '주문 번호': 'WEB-1203-005' }, true, me())).error)),
    /이미 등록했습니다 \(판매 주문 SO-2026-1203-0101\)/);
  assert.equal(st.bodies.length, n);
  await shot(page, 'p9_t_weborder.png');
});

test('영업 수요 예측: [전망 실행] → 합계 · 매출 · 증감 · 막대 · 품목 표 · 출하 위험을 화면 코드가 계산, 모의 안내 / demand: totals, revenue, changes, bars, the table and risks computed by the screen, with the mock note', async t => {
  const page = await open(t, '/agent-platform#agent/demand');
  const fr = await frame(page);
  st.chats.push(play([think(1), ...toolRun('c1', 'demand.forecast', '품목별 수요 전망', {}, 'run', 'example'), ...toolRun('c2', 'demand.risk', '출하 위험 주문', {}, 'run', 'example'),
    done({ result: DEMAND, mock: true })]));
  await fr.click('#runBtn');
  await fr.waitForSelector('#result .dm-chart');
  const b = st.bodies[0];
  assert.deepEqual([b.agent_id, b.message, b.agent.tools.map(x => x.code)], ['demand', '실행 입력: {"품목 코드":""}', ['demand.forecast', 'demand.risk']]);
  assert.deepEqual(b.output_example, await page.evaluate(() => sampleOf(agentOf('demand')).result));
  const s = await fr.evaluate(() => {
    const cards = [...document.querySelectorAll('#result > .card')];   // 막대 · 품목 표 · 출하 위험 / chart, table, risks
    return {
      kpi: [...document.querySelectorAll('#result .kpi')].map(k => k.querySelector('.k').textContent + '=' + k.querySelector('.v').textContent),
      bars: document.querySelectorAll('#result .dm-chart rect').length, last: [...document.querySelectorAll('#result .dm-chart text')].slice(-2).map(x => x.textContent),
      rows: cards[1].querySelectorAll('tbody tr').length, dram: cards[1].querySelector('tbody tr').textContent,
      risks: [...cards[2].querySelectorAll('tbody tr')].map(r => r.textContent), basis: cards[1].querySelector('p.small').textContent,
    };
  });
  assert.deepEqual(s.kpi, ['12월 예상 수량=496개', '12월 예상 매출=6,734만 원', '11월 대비=+3.8%', '출하 위험=2건']);
  assert.deepEqual([s.bars, s.last], [7, ['496', '12월 전망']]);
  assert.equal(s.rows, 5);
  assert.match(s.dram, /^DRAM-KIT.*112118124128\+3\.2%185,0002,368만 원$/);
  assert.deepEqual(s.risks, ['WEB-1203-004미래정밀2026-12-07 D-4SSD-EMPTY5개', 'WEB-1203-002한성디바이스2026-12-10 D-7PROBE-012개']);
  assert.match(s.basis, /근거: 2026-06~2026-11 월별 판매 실적 · 방식: 최근 6개월 실적의 선형 추세\(최소제곱\)를 한 달 늘림 · 예측 오차 ±10\.4%/);
  await until(async () => (await page.$eval('#runMock', e => e.textContent)) === MOCK_NOTE, 'mock note');
  await shot(page, 'p9_t_demand.png');
});

test('개인 업무 관리: [오늘 업무 정리] → 일정 · 빈 시간 합계 · 메일 · 할 일 제안, [일정 추가] = 쓰기 확인 → 승인 → 화면 안내, 빈 칸은 묻지 않고 안내 / personal work: the summary, then adding an event as a confirmed write', async t => {
  const page = await open(t, '/agent-platform?as=7#agent/personal');   // 실행 사용자도 쓴다 / runners use it too
  const fr = await frame(page);
  st.chats.push(play([think(1), ...toolRun('c1', 'gw.today', '오늘 업무 요약', {}, 'run', 'live'), done({ result: DAY })]));
  await fr.click('#runBtn');
  await fr.waitForSelector('#result .pp-acts');
  const b = st.bodies[0];
  assert.deepEqual([b.acting_user_id, b.agent_id, b.agent.tools.map(x => x.code), /"할 일":"오늘 업무 정리"/.test(b.message)],
    ['7', 'personal', ['gw.today', 'gw.calendar.list', 'gw.calendar.free', 'gw.mail.list', 'gw.mail.read', 'gw.calendar.add', 'gw.mail.send'], true]);
  assert.deepEqual(await fr.evaluate(() => [[...document.querySelectorAll('#result .kpi .v')].map(v => v.textContent), [...document.querySelectorAll('.pp-acts li b')].map(x => x.textContent),
    document.querySelectorAll('.pp-free .pill').length]),
    [['2건', '12건', '2건', '5시간'], ['3분기 예산안 검토 회신', '주간 제품 리뷰 준비'], 3]);
  assert.equal(await page.$eval('#runMock', e => e.textContent), '');      // 그룹웨어 데모 데이터 = 모의 아님 / live demo data, not a mock
  // 빈 칸이면 엔진을 부르지 않는다 / blanks never reach the engine
  const n = st.bodies.length;
  await tap(fr, '#calBtn');
  assert.equal(await fr.$eval('#writeMsg', e => e.textContent), '일정 제목 · 날짜 · 시작 · 끝을 넣어 주세요.');
  assert.equal(st.bodies.length, n);
  await fr.fill('#calForm [data-f="subject"]', '고객사 미팅');
  const args = { subject: '고객사 미팅', date: '2026-12-05', start: '16:00', end: '16:30' };
  st.chats.push(play([think(1), ...confirmOf('ap-cal', 'gw.calendar.add', '일정 추가', args, '일정 추가 · 일정 제목 고객사 미팅 · 시작 시각 16:00')]));
  st.chats.push(play([think(0), ...toolRun('c1', 'gw.calendar.add', '일정 추가', args, 'approved', 'live', true),
    done({ result: { written: { kind: '일정', id: 'e17', title: '고객사 미팅', detail: '2026-12-05 16:00~16:30' } } })]));
  await tap(fr, '#calBtn');
  await page.waitForSelector('#cfmDlg[open]');
  assert.match(await page.$eval('#cfmBody', e => e.textContent), /일정 추가 gw\.calendar\.add.*subject고객사 미팅/);
  await page.click('#cfmOk');
  await until(async () => (await fr.$eval('#writeMsg', e => e.textContent)) === '일정을 추가했습니다 · 고객사 미팅 · 2026-12-05 16:00~16:30 · e17', 'written');
  const [w1, w2] = st.bodies.slice(n);
  assert.deepEqual([JSON.parse(w1.message.split('\n')[0].slice('실행 입력: '.length))['제목'], w1.output_example, w2.approvals, w2.agent_id],
    ['고객사 미팅', { written: { kind: '일정', id: 'e17', title: '고객사 미팅', detail: '2026-12-05 16:00~16:30' } }, ['ap-cal'], 'personal']);
  await shot(page, 'p9_t_personal.png');
});

test('이메일 주문 자동화: /email#view=order 임베드 · MCP 도구 11개 · [새로 고침], 오른쪽 대화 = agent_id + MCP 도구, 승인한 쓰기 뒤 /email 다시 불러오기 / email orders: the /email embed, the MCP tools, the chat with agent_id and a reload after an approved write', async t => {
  const page = await open(t, '/agent-platform#agent/email-order');
  const fh = await page.waitForSelector('.email-frame');
  await until(async () => st.emailLoads === 1, 'email loaded');
  const ef = await fh.contentFrame();
  await ef.waitForSelector('#em');
  const codes = BI_TOOLS.agents['email-order'];
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.email-frame').getAttribute('src'), document.querySelector('.bi-tools').textContent.startsWith('대화가 쓰는 MCP 도구 11개 · 업무 현황 조회'),
    !!document.querySelector('.run-frame'), document.querySelector('.ag-head .meta').textContent.includes('연결 API 11개')]), ['/email#view=order', true, false, true]);
  await page.click('[data-act="email-reload"]');
  await until(async () => st.emailLoads === 2, 'reload button');
  // 대화: agent_id + MCP 도구 11개, 쓰기는 확인 카드 → 승인 → /email 다시 불러오기 / the chat: agent_id and the MCP tools; an approved write reloads /email
  const args = { email_id: 'E-1001' };
  st.chats.push(play([think(1), ...toolRun('c1', codes[2], '메일 상세 조회', args, 'run', 'live'), ...confirmOf('ap-em', codes[7], 'ERP 주문등록', args, 'ERP 주문등록 · 메일 ID E-1001')]));
  await page.fill('.ag-chat #tcIn', 'E-1001 주문 등록해 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await page.waitForSelector('.ag-chat .tc-cfm [data-act="tc-approve"]');
  const b = st.bodies[0];
  assert.deepEqual([b.mode, b.agent_id, b.agent.tools.map(x => x.code), b.agent.tools.every(x => x.code.startsWith('wa:agent_email:'))], ['run', 'email-order', codes, true]);
  st.chats.push(play([think(0), ...toolRun('c1', codes[7], 'ERP 주문등록', args, 'approved', 'live', true), ev('say', { text: 'Sales Order 를 등록했습니다.', final: true }),
    done({ answer: 'Sales Order 를 등록했습니다.' })]));
  await page.click('.ag-chat .tc-cfm [data-act="tc-approve"]');
  await until(async () => st.emailLoads === 3, 'reload after the approved write');
  assert.deepEqual([st.bodies[1].approvals, st.bodies[1].agent_id], [['ap-em'], 'email-order']);
  await shot(page, 'p9_t_email.png');
});
