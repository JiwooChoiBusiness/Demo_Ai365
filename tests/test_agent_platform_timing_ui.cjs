// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_timing_ui.cjs
// AI Agent 플랫폼 속도 계약의 화면 쪽(2026-12-05 사용자 승인, docs/agent-platform-runtime.md 4장): 이 파일 안의 가짜 서버(node:http)가 /agent-platform ·
// 역할 · 업무 자동화 API 목록 · 실행 엔진(agent-chat) · 홈 오케스트레이터(orchestrate) SSE 를 대신한다(네트워크 · Gemini · DB 없음). 대본은
// tests/fixtures/agent_platform_fake_store.cjs 의 speed 도우미로 서버와 같은 차례(step_time · say 조각 · 최종 say · done.timeline)로 만든다.
// - 세 대화 모두 요청에 stream_answer: true, 생각 과정 줄(판단 · 도구 · 에이전트 · 고르기 · 정리) 끝에 'n.n초', 끝 요약 줄에 전체 시간, 모델 이름은 줄에 없음
// - 답 조각: 흘려 받는 칸에 이어 붙이고, reset 이면 버리고(도구 앞 설명은 설명 줄 하나로), 최종 say 가 오면 그 글로 바꾼다(조각과 달라도 최종 우선),
//   멈추면 받은 만큼 남긴다
// - 오케스트레이터: 고르기 · 정리 줄은 카드 사이에 받은 차례대로, 다른 모델로 넘겼으면 짧은 표시(이유 · 첫 응답은 title), 카드 머리 = 에이전트 전체 시간
// - @지정: 칩 · @ 메뉴로 고른 '@이름' 하나 = target_agent_id(그 에이전트를 목록 맨 앞에), @ 없는 이름 · 둘 이상 · API 이름은 보내지 않는다,
//   바로 부른 카드는 '@ 직접 선택', 확인 카드 · 승인 한 번만은 그대로, 에이전트를 부르기 전 오류는 조각이 왔어도 낱말 라우터로
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_timing_ui.cjs
// The page side of the speed contract (approved 2026-12-05, section 4) against a fake server in this file (the page, the role, the tool
// list, the runtime and the home orchestrator SSE; no network, Gemini or DB). Scripts come from the fixture's speed helpers in the server's
// order. Covers stream_answer on all three chats, the 'n.n s' at the end of each thought-process row and the total in the summary (no
// model names on the rows), answer pieces (appended, dropped on reset, replaced by the final say, kept on stop), the orchestrator's routing
// and composing rows between the cards with the fallback mark, card head times, and @-picks becoming target_agent_id (never for names
// without @, two mentions or API names), while confirm cards, approve-once and the pre-agent-error fallback keep working.
// Screenshots (p8_*) go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const { speed: sp } = require('./fixtures/agent_platform_fake_store.cjs');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const SHOTS = process.env.AI365_SHOTS || '';
const FALLBACK = '오케스트레이터에 연결하지 못해 낱말 규칙으로 답합니다.';
const ORCH_DOWN = '홈 오케스트레이터 모델이 지금 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요.';
const EXAMPLE = 'WEB-1203-005 출하 준비 점검하고 오늘 들어온 웹 주문도 같이 알려 줘';
const SHIP = { id: 'ship-check', name: '출하 준비 점검' }, WEB = { id: 'web-order', name: '웹 주문 자동화' };
const ORD = { id: 'c1', fn: 'order_read', code: 'order.read', name: '웹 주문 조회', args: { orderId: 'WEB-1203-005' }, write: false, parallel: 1, batch_size: 1 };

/* ── 대본 / scripts ── */
// 에이전트 시험: 1라운드 = 도구 앞 설명을 흘렸다가 버리고(reset) 설명 줄 + 조회 둘, 2라운드 = 답 조각(중간에 쉼) → 최종 say(조각과 다름)
// the agent test: round 1 streams narration then resets it (a narration row and two reads), round 2 streams the answer with a pause, then a different final say
const NARR = '주문부터 조회해 보겠습니다.';
const PART = 'WEB-1203-005 는 지금 출하할 수 있습니다. ', REST = '재고 64개로 충분합니다.';
const FINAL1 = PART + REST + ' (시험용 예시 응답 기준)';
function testTurn() {
  const inv = { id: 'c2', fn: 'inventory_read', code: 'inventory.read', name: '재고 조회', args: { sku: 'SSD-512' }, write: false, parallel: 1, batch_size: 2 };
  const evs = [
    ...sp.round(1, '요청을 살펴 쓸 도구를 고르는 중', '도구 고르기', 920, 380, sp.pieces(NARR, 2)),
    sp.reset(), sp.say(NARR, false),
    ...sp.tool(Object.assign({}, ORD, { batch_size: 2 }), 2, '완료 · 예시 응답 · 필드 5개', '{"orderId": "WEB-1203-005"}'),
    ...sp.tool(inv, 140, '완료 · 예시 응답 · 필드 3개'),
    ...sp.round(2, '도구 결과를 살펴 다음 단계를 정하는 중', '답 쓰기', 1340, 450, [...sp.pieces(PART, 2), 1500, ...sp.pieces(REST, 2)]),
    sp.say(FINAL1, true)];
  return sp.script(evs.concat([sp.done(FINAL1, 'end', evs, 2480)]));
}
// 에이전트 화면 대화: 조회 → 쓰기 확인 대기, 승인하면 승인 실행(시간) → 답 조각 → 최종 say / the agent screen chat: a read, a write waits; the approval runs it, then pieces and the final say
const SO_ARGS = { customer: '서진모듈', sku: 'DRAM-KIT', quantity: 2, orderId: 'WEB-1203-005' };
const SO = { id: 'c2', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args: SO_ARGS, write: true, parallel: 2, batch_size: 1 };
const CONFIRM_NOTE = '확인이 필요한 작업이 있습니다.\n- 판매 주문 등록 · 서진모듈 · WEB-1203-005';
function confirmTurn() {
  const evs = [
    ...sp.round(1, '요청을 살펴 쓸 도구를 고르는 중', '도구 고르기', 610, 300), ...sp.tool(ORD, 3, '완료 · 예시 응답 · 필드 5개'),
    ...sp.round(2, '도구 결과를 살펴 다음 단계를 정하는 중', '도구 고르기', 700, 320),
    ['tool_call', Object.assign({ state: 'confirm' }, SO)],
    ['confirm', { id: 'ap-s1', call_id: 'c2', code: SO.code, name: SO.name, args: SO_ARGS, summary: '판매 주문 등록 · 서진모듈 · WEB-1203-005' }],
    sp.say(CONFIRM_NOTE, true)];
  return sp.script(evs.concat([sp.done(CONFIRM_NOTE, 'confirm', evs, 1500, { pending: ['ap-s1'] })]));
}
const DONE2 = '판매 주문 SO-2026-1203-0101 을 등록했습니다.';
function approvedTurn() {
  const evs = [['thinking', { round: 0, text: '승인한 쓰기 작업을 실행하는 중' }],
    ...sp.tool(Object.assign({}, SO, { id: 'c1', parallel: 1, state: 'approved' }), 230, '완료 · 예시 응답 · 필드 3개'),
    ...sp.round(1, '도구 결과를 살펴 다음 단계를 정하는 중', '답 쓰기', 800, 260, sp.pieces(DONE2, 3)),
    sp.say(DONE2, true)];
  return sp.script(evs.concat([sp.done(DONE2, 'end', evs, 1240)]));
}
// 홈 오케스트레이터(고르기): 고르기(다른 모델로 넘김) → 두 에이전트 한 묶음 → 마무리 판단 → 정리 조각(중간에 쉼) → 최종 say
// the routed home orchestrator: routing (fell back), two agents in one batch, the finish decision, composing pieces with a pause, the final say
const A1 = 'WEB-1203-005 는 출하할 수 있습니다.', A2 = '오늘 웹 주문은 2건입니다.';
const OPART = 'WEB-1203-005 는 출하할 수 있고, ', OREST = '오늘 웹 주문은 2건입니다.';
const OFINAL = OPART + OREST;
function routedTurn() {
  const a1 = [...sp.round(1, '요청을 살펴 쓸 도구를 고르는 중', '도구 고르기', 600, 300), ...sp.tool(ORD, 2, '완료 · 예시 응답 · 필드 5개'),
    ...sp.round(2, '도구 결과를 살펴 다음 단계를 정하는 중', '답 쓰기', 700, 350), sp.say(A1, true)];
  const a2 = [...sp.round(1, '요청을 살펴 쓸 도구를 고르는 중', '답 쓰기', 900, 400), sp.say(A2, true)];
  const evs = [
    ['thinking', { round: 1, text: '요청을 살펴 맡길 에이전트를 고르는 중' }],
    sp.step('route', '에이전트 고르기', 2900, { round: 1, first_ms: 2600, model: sp.model, fallback: 'lite_slow' }),
    ['agent_call', { call_id: 'a1', agent_id: SHIP.id, name: SHIP.name, request: 'WEB-1203-005 출하 준비 점검해 줘', parallel: 1, batch_size: 2 }],
    ['agent_call', { call_id: 'a2', agent_id: WEB.id, name: WEB.name, request: '오늘 들어온 웹 주문 알려 줘', parallel: 1, batch_size: 2 }],
    ...sp.nest('a1', SHIP.id, a1, false), ...sp.settle('a1', SHIP, { answer: A1, ms: 1500 }),
    ...sp.nest('a2', WEB.id, a2, false), ...sp.settle('a2', WEB, { answer: A2, ms: 1100 }),
    ['thinking', { round: 2, text: '에이전트 답을 모아 다음 단계를 정하는 중' }],
    sp.step('route', '마무리 판단', 400, { round: 2, first_ms: 300, model: sp.model }),
    ...sp.pieces(OPART, 2), 1500, ...sp.pieces(OREST, 2),
    sp.step('compose', '답 정리', 1100, { first_ms: 400, model: sp.model }),
    sp.say(OFINAL, true)];
  return sp.script(evs.concat([sp.orchDone(OFINAL, evs, 5600)]));
}
// 바로 부르기(@지정): 고르기 없이 agent_call(direct) → 말하는 에이전트의 조각이 맨 위로 → 그 답이 최종 답 / a direct call: no routing, the speaking agent's pieces go to the top, its answer is final
const DA = 'WEB-1203-005 는 출하할 수 있습니다. 재고도 충분합니다.';
function directTurn(agent, message, answer, pause) {
  const inner = [...sp.round(1, '요청을 살펴 쓸 도구를 고르는 중', '도구 고르기', 500, 250), ...sp.tool(ORD, 3, '완료 · 예시 응답 · 필드 5개'),
    ['thinking', { round: 2, text: '도구 결과를 살펴 다음 단계를 정하는 중' }], pause || 0, ...sp.pieces(answer, 3),
    sp.step('model', '답 쓰기', 900, { round: 2, first_ms: 400, model: sp.model }), sp.say(answer, true)];
  const evs = [['agent_call', { call_id: 'a1', agent_id: agent.id, name: agent.name, request: message, parallel: 1, batch_size: 1, direct: true }],
    ...sp.nest('a1', agent.id, inner, true), ...sp.settle('a1', agent, { answer, ms: 1800 }), sp.say(answer, true)];
  return sp.script(evs.concat([sp.orchDone(answer, evs, 1840, { rounds: 0, direct: true })]));
}
// 고르기 모델이 글로 바로 답한 요청(에이전트 없음) / the routing model answered in text (no agents)
const plainOrch = text => sp.script([['thinking', { round: 1, text: '요청을 살펴 맡길 에이전트를 고르는 중' }], ...sp.pieces(text, 2),
  sp.step('compose', '바로 답하기', 700, { round: 1, first_ms: 350, model: sp.model }), sp.say(text, true),
  ['done', { answer: text, stopped: 'end', model: sp.model, rounds: 1, agent_calls: 0, ms: 720, timeline: [], direct: false }]]);

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const fresh = () => ({ roles: { '': 'operator', 5: 'developer' }, chats: [], orch: [], chatBodies: [], orchBodies: [], aborted: 0 });
// 대본: 글은 쓰고 숫자는 그만큼 쉰다, hold 면 끊길 때까지 열어 둔다 / a script writes text blocks and sleeps on numbers; hold keeps it open until dropped
const play = (steps, hold) => async (req, res) => {
  res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-cache' });
  res.on('close', () => { if (!res.writableEnded) st.aborted++; });
  for (const s of steps) { if (typeof s === 'number') await new Promise(r => setTimeout(r, s)); else if (!res.destroyed) res.write(s); }
  if (!hold && !res.destroyed) res.end();
};

before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: st.roles[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (p === '/api/agent-platform/tools') return json({ tools: [], count: 0, source: 'work-agents' });
    const sse = (queue, bodies) => {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => {
        const body = JSON.parse(raw || '{}');
        bodies.push(body);
        const next = queue.shift();
        if (!next) return json({ detail: 'stub' }, 404);   // 대본이 없으면 서버가 없는 것처럼 / no script behaves like no server
        next(req, res, body);
      });
    };
    if (p === '/api/agent-platform/agent-chat' && req.method === 'POST') return sse(st.chats, st.chatBodies);
    if (p === '/api/agent-platform/orchestrate' && req.method === 'POST') return sse(st.orch, st.orchBodies);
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
const replies = page => page.$$eval('.thread > .msg-ai', e => e.length);
const lastAi = page => page.$eval('.thread > .msg-ai:last-child', e => e.textContent);
const idle = page => page.$eval('#q', e => !e.disabled).catch(() => false);
async function homeSend(page, text) {
  await page.fill('#q', text);
  await page.press('#q', 'Escape');   // @ 메뉴가 열렸으면 닫는다 / closes the @ menu if open
  await page.press('#q', 'Enter');
}
// 대화 칸(.tc) 줄마다 [글, 시간] / per chat row: [text, time]
const tcRows = (page, scope) => page.$$eval(scope + ' #tcLog .tc-row', rs => rs.map(r => [r.querySelector('span').textContent, (r.querySelector('.tc-ms') || { textContent: '' }).textContent]));

test('에이전트 시험: stream_answer · 판단 · 도구 줄 끝 시간 · 끝 요약 전체 시간, 조각은 흘려 받는 칸 → reset 이면 설명 줄 하나 → 최종 say 가 덮어씀, 멈추면 받은 만큼 남김 / the agent test: stream_answer, round and tool times, the total in the summary; pieces stream, a reset leaves one narration row, the final say overwrites, a stop keeps what arrived', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await page.waitForSelector('.cp-head [data-act="cp-test"]');
  await page.click('.cp-head [data-act="cp-test"]');
  await page.waitForSelector('.cp #tcIn');
  st.chats.push(play(testTurn()));
  await page.fill('#tcIn', 'WEB-1203-005 출하 준비 점검해 줘');
  await page.press('#tcIn', 'Enter');
  // 흘려 받는 중: 답 조각만 보이고, 도구 앞 설명은 조각이 아니라 설명 줄 하나 / streaming: only the answer pieces show, the narration is one row
  await until(async () => (await page.$eval('#tcLog', e => (e.querySelector('.tc-stream') || { textContent: '' }).textContent)) === PART, 'streaming answer');
  const live = await page.evaluate(n => ({
    stream: document.querySelector('#tcLog .tc-stream').textContent, answers: document.querySelectorAll('#tcLog .tc-a:not(.tc-stream)').length,
    narr: [...document.querySelectorAll('#tcLog .tc-row span')].filter(s => s.textContent === n).length, busy: document.querySelector('#tcLog .tc-run').textContent,
    times: [...document.querySelectorAll('#tcLog .tc-ms')].map(e => e.textContent),
  }), NARR);
  assert.deepEqual(live, { stream: PART, answers: 0, narr: 1, busy: '답을 쓰는 중', times: ['0.9초', '0.1초 미만', '0.1초'] });   // 2라운드 시간은 아직 / round 2 not yet
  await shot(page, 'p8_1_agent_test_streaming.png');
  await until(async () => (await page.$$('#tcLog .tc-done')).length === 1 && (await page.$eval('#tcGo', b => b.textContent)) === '보내기', 'done');
  const b = st.chatBodies[0];
  assert.deepEqual([b.mode, b.stream_answer, b.acting_user_id, 'target_agent_id' in b], ['test', true, '5', false]);
  assert.deepEqual(await tcRows(page, '.cp'), [
    ['판단하는 중 · 1번째 · 요청을 살펴 쓸 도구를 고르는 중', '0.9초'], [NARR, ''],
    ['웹 주문 조회 order.read 호출 · orderId WEB-1203-005', '0.1초 미만'], ['결과 · 완료 · 예시 응답 · 필드 5개', ''],
    ['재고 조회 inventory.read 호출 · sku SSD-512', '0.1초'], ['결과 · 완료 · 예시 응답 · 필드 3개', ''],
    ['판단하는 중 · 2번째 · 도구 결과를 살펴 다음 단계를 정하는 중', '1.3초'], [await page.$eval('#tcLog .tc-done span', e => e.textContent), '']]);
  const s = await page.evaluate(() => ({
    answers: [...document.querySelectorAll('#tcLog .tc-a')].map(a => a.textContent), stream: !!document.querySelector('#tcLog .tc-stream'),
    done: document.querySelector('#tcLog .tc-done').textContent, tip: document.querySelector('#tcLog .tc-row .tc-ms').title,
    model: [...document.querySelectorAll('#tcLog .tc-ms')].some(e => /gemini/i.test(e.textContent + e.title)),
  }));
  assert.deepEqual([s.answers, s.stream, /판단 2번 · 도구 2번 · 2\.5초$/.test(s.done), s.tip, s.model], [[FINAL1], false, true, '첫 응답 0.4초', false]);   // 최종 say 우선 / the final say wins
  // 시험 칸은 260px 라 생각 과정 앞 · 뒤를 두 장으로 / the 260px panel needs two shots for the start and the end
  await page.$eval('#tcLog', e => { e.scrollTop = 0; });
  await shot(page, 'p8_2_agent_test_times_top.png');
  await page.$eval('#tcLog', e => { e.scrollTop = e.scrollHeight; });
  await shot(page, 'p8_2_agent_test_times_end.png');
  // 멈추기: 받은 조각은 답 칸으로 남고 '멈췄습니다' / stop: the pieces so far stay as the answer box, then '멈췄습니다'
  st.chats.push(play(sp.script([['thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }], ...sp.pieces('부분 답입니다', 1)]), true));
  await page.fill('#tcIn', '하나 더 알려 줘');
  await page.press('#tcIn', 'Enter');
  await until(async () => !!(await page.$('#tcLog .tc-stream')), 'partial');
  await page.click('#tcGo');
  await until(async () => (await page.$eval('#tcGo', b => b.textContent)) === '보내기' && st.aborted === 1, 'stopped');
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('#tcLog .tc-a')].map(a => a.textContent).pop(), !!document.querySelector('#tcLog .tc-stream'),
    [...document.querySelectorAll('#tcLog .tc-sys')].map(x => x.textContent).pop()]), ['부분 답입니다', false, '멈췄습니다.']);
});

test('에이전트 화면 대화: stream_answer · 판단 · 도구 시간, 확인 카드(시간 없음) → [확인 후 실행] approvals 한 번 → 승인 실행 시간 · 답 조각 · 최종 답 / the agent screen chat: stream_answer, round and tool times, the confirm card (no time), approve once, then the approved run time, pieces and the final answer', async t => {
  const page = await open(t, '/agent-platform#agent/ship-check?view=run');
  await page.waitForSelector('.ag-chat .tc #tcIn');
  st.chats.push(play(confirmTurn()));
  await page.fill('.ag-chat #tcIn', 'WEB-1203-005 판매 주문 등록해 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await until(async () => (await page.$$('.ag-chat #tcLog .tc-done')).length === 1 && (await page.$eval('.ag-chat #tcGo', b => b.textContent)) === '보내기', 'confirm turn');
  assert.deepEqual([st.chatBodies[0].mode, st.chatBodies[0].stream_answer], ['run', true]);
  assert.deepEqual((await tcRows(page, '.ag-chat')).map(r => r[1]), ['0.6초', '0.1초 미만', '', '0.7초', '', '']);   // 확인 대기 줄 · 끝 요약 줄은 시간 없음 / no time on the waiting write or the summary row
  assert.deepEqual(await page.$$eval('.ag-chat .tc-cfm [data-act]', bs => bs.map(x => [x.textContent, x.disabled])), [['확인 후 실행', false], ['취소', false]]);
  st.chats.push(play(approvedTurn()));
  await page.click('.ag-chat .tc-cfm [data-act="tc-approve"]');
  await until(async () => (await page.$$('.ag-chat #tcLog .tc-done')).length === 2 && (await page.$eval('.ag-chat #tcGo', b => b.textContent)) === '보내기', 'approved turn');
  await page.evaluate(() => { const i = tcSt(runChatKey(agentOf('ship-check'))).msgs.findIndex(m => m.ev === 'confirm'); ACT['tc-approve']({ dataset: { v: String(i) }, disabled: false, closest: () => document.querySelector('.ag-chat .tc') }); });
  await page.waitForTimeout(200);
  const b2 = st.chatBodies[1];
  assert.deepEqual([st.chatBodies.length, b2.approvals, b2.message, b2.stream_answer], [2, ['ap-s1'], '', true]);   // 같은 승인은 다시 보내지 않는다 / never resent
  const rows = await tcRows(page, '.ag-chat');
  assert.deepEqual(rows.slice(6).map(r => r[1]), ['', '0.2초', '', '0.8초', '']);   // 승인 실행 · 승인한 쓰기 0.23초 · 결과 · 판단 0.8초 · 끝 / round 0, the approved write, its result, round 1, the summary
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('.ag-chat .tc-a')].map(a => a.textContent), [...document.querySelectorAll('.ag-chat .tc-done')].pop().textContent.endsWith('1.2초')]),
    [[CONFIRM_NOTE, DONE2], true]);
  await shot(page, 'p8_3_agent_chat_times.png');
});

test('홈 오케스트레이터: stream_answer(target 없음), 고르기 · 정리 줄은 카드 사이 받은 차례대로(다른 모델로 넘김 표시), 카드 머리 = 에이전트 시간, 카드 안 판단 · 도구 시간, 정리 조각 → 최종 답, 끝 요약 전체 시간 / the home orchestrator: stream_answer without a target, routing and composing rows in arrival order between the cards (with the fallback mark), card head times, nested round and tool times, composing pieces then the final answer, the total in the summary', async t => {
  const page = await open(t, '/agent-platform#home');
  await page.waitForSelector('.home #q');
  st.orch.push(play(routedTurn()));
  await page.click('.examples [data-act="example"][data-v="' + EXAMPLE + '"]');
  // 정리 조각을 받는 중 / while composing pieces arrive
  await until(async () => (await page.$eval('.thread', e => (e.querySelector('.msg-ai:last-child .oc-stream') || { textContent: '' }).textContent).catch(() => '')) === OPART, 'composing pieces');
  assert.deepEqual(await page.evaluate(() => { const m = document.querySelector('.thread > .msg-ai:last-child');
    return [[...m.querySelectorAll('.oc-step > span:first-of-type')].map(x => x.textContent), m.querySelector('.sa-run').textContent]; }),
    [['에이전트 고르기', '마무리 판단'], '답을 쓰는 중멈추기']);
  await until(async () => /끝 · /.test(await lastAi(page)) && await idle(page), 'done');
  const b = st.orchBodies[0];
  assert.deepEqual([b.message, b.stream_answer, 'target_agent_id' in b, b.agents.map(a => a.id)], [EXAMPLE, true, false, ['email-order', 'web-order', 'demand', 'personal', 'ship-check']]);   // 개인 업무 관리 = 활동 중(2026-12-05) / personal is active
  await page.click('.thread > .msg-ai:last-child .oc-card:first-child > summary');   // a1 펼치기 / open a1
  const s = await page.evaluate(() => {
    const m = document.querySelector('.thread > .msg-ai:last-child'), cards = [...m.querySelectorAll('.oc-card')];
    const order = [...m.children].map(e => e.classList.contains('oc-step') ? 'step:' + e.querySelector('span').textContent : e.classList.contains('oc-cards') ? 'cards:' + e.querySelectorAll('.oc-card').length :
      e.classList.contains('oc-answer') ? 'answer' : e.classList.contains('tc-done') ? 'done' : e.classList.contains('oc-say') ? 'say' : '').filter(Boolean);
    return {
      order, steps: [...m.querySelectorAll('.oc-step .tc-ms')].map(e => e.textContent), fb: [m.querySelector('.oc-step .tc-fb').textContent, m.querySelector('.oc-step .tc-ms').title],
      heads: cards.map(c => [c.querySelector('summary b').textContent, c.querySelector('summary .pill').textContent, c.querySelector('summary .tc-grp').textContent, c.querySelector('summary .tc-ms').textContent]),
      a1: [...cards[0].querySelectorAll('.oc-body .tc-row')].map(r => [r.querySelector('span').textContent, (r.querySelector('.tc-ms') || { textContent: '' }).textContent]),
      answer: m.querySelector('.oc-answer').textContent, stream: !!m.querySelector('.oc-stream'), done: m.querySelector('.tc-done').textContent,
      model: [...m.querySelectorAll('.tc-ms, .oc-step')].some(e => /gemini/i.test(e.textContent + (e.title || ''))),
    };
  });
  assert.deepEqual(s.order, ['step:에이전트 고르기', 'cards:2', 'step:마무리 판단', 'step:답 정리', 'answer', 'done']);
  assert.deepEqual(s.steps, ['다른 모델로 넘김 · 2.9초', '0.4초', '1.1초']);
  assert.deepEqual(s.fb, ['다른 모델로 넘김', '첫 응답이 늦어 다른 모델로 넘겼습니다 · 첫 응답 2.6초']);
  assert.deepEqual(s.heads, [['출하 준비 점검', '완료', '묶음 1', '1.5초'], ['웹 주문 자동화', '완료', '묶음 1', '1.1초']]);
  assert.deepEqual(s.a1, [['판단하는 중 · 1번째 · 요청을 살펴 쓸 도구를 고르는 중', '0.6초'], ['웹 주문 조회 order.read 호출 · orderId WEB-1203-005', '0.1초 미만'],
    ['결과 · 완료 · 예시 응답 · 필드 5개', ''], ['판단하는 중 · 2번째 · 도구 결과를 살펴 다음 단계를 정하는 중', '0.7초']]);
  assert.deepEqual([s.answer, s.stream, /에이전트 2번 · 5\.6초$/.test(s.done), s.model], [OFINAL, false, true, false]);
  await shot(page, 'p8_4_orch_times.png');
});

test('@지정 → target_agent_id: 칩 · @ 메뉴로 고른 하나만(그 에이전트를 맨 앞에), @ 없는 이름 · 둘 이상 · API 이름은 보내지 않음, 바로 부른 카드는 @ 직접 선택 · 고르기 줄 없음 / @-picks become target_agent_id only for one chip or @-menu pick (that agent first); names without @, two mentions and API names send none; a direct card says so and has no routing row', async t => {
  const page = await open(t, '/agent-platform#home');
  await page.waitForSelector('.home #q');
  // 칩 → '@출하 준비 점검 ' + 요청 / a chip, then the request
  await page.click('.ag-chips [data-act="mention"][data-v="출하 준비 점검"]');
  await page.keyboard.type('WEB-1203-005 출하 점검해 줘');
  const msg = await page.$eval('#q', e => e.value);
  assert.equal(msg, '@출하 준비 점검 WEB-1203-005 출하 점검해 줘');
  st.orch.push(play(directTurn(SHIP, msg, DA, 900)));
  await page.press('#q', 'Enter');
  await until(async () => /출하 준비 점검에게 바로 묻는 중/.test(await lastAi(page).catch(() => '')), 'direct live');
  await until(async () => /끝 · /.test(await lastAi(page)) && await idle(page), 'direct done');
  const b = st.orchBodies[0];
  assert.deepEqual([b.target_agent_id, b.stream_answer, b.agents[0].id, b.agents.length, b.message], [SHIP.id, true, SHIP.id, 5, msg]);   // 개인 업무 관리 포함(2026-12-05) / personal included
  assert.deepEqual(await page.evaluate(() => { const m = document.querySelector('.thread > .msg-ai:last-child'), c = m.querySelector('.oc-card');
    return [[...c.querySelectorAll('summary .tc-grp')].map(x => x.textContent), c.querySelector('summary .tc-ms').textContent, m.querySelectorAll('.oc-step').length,
      m.querySelector('.oc-answer').textContent, /· 바로 부름 · 에이전트 1번 · 1\.8초$/.test(m.querySelector('.tc-done').textContent)]; }),
    [['@ 직접 선택'], '1.8초', 0, DA, true]);
  await page.click('.thread > .msg-ai:last-child .oc-card > summary');   // 안의 판단 · 도구 시간도 보이게 / show the nested times too
  await shot(page, 'p8_5_orch_direct.png');
  // @ 없는 이름(낱말이 같아도) · 둘 이상 · API 이름 = target 없음 / a name without @, two mentions and an API name send no target
  const asks = ['출하 준비 점검 한 번 더 해 줘', '@출하 준비 점검 와 @웹 주문 자동화 둘 다 봐 줘', '@웹 주문 조회 WEB-1203-005 보여 줘'];
  for (const [i, text] of asks.entries()) {
    st.orch.push(play(plainOrch('네, 확인했습니다. ' + (i + 1))));
    await homeSend(page, text);
    await until(async () => await replies(page) === i + 2 && new RegExp('네, 확인했습니다\\. ' + (i + 1)).test(await lastAi(page)) && await idle(page), 'plain ' + i);
  }
  assert.deepEqual(st.orchBodies.slice(1).map(x => ['target_agent_id' in x, x.stream_answer, x.agents[0].id]),
    [[false, true, 'email-order'], [false, true, 'email-order'], [false, true, 'email-order']]);
  assert.deepEqual(await page.evaluate(() => [...document.querySelector('.thread > .msg-ai:last-child').querySelectorAll('.oc-step')].map(r => r.textContent)), ['바로 답하기0.7초']);
  // @ 메뉴로 고르기 → 그 에이전트 / picking from the @ menu
  await page.fill('#q', '@웹');
  await page.waitForSelector('#atMenu:not([hidden]) [data-v="웹 주문 자동화"]');
  await page.click('#atMenu [data-v="웹 주문 자동화"]');
  await page.keyboard.type('오늘 주문 알려 줘');
  const msg2 = await page.$eval('#q', e => e.value);
  assert.equal(msg2, '@웹 주문 자동화 오늘 주문 알려 줘');
  st.orch.push(play(directTurn(WEB, msg2, A2)));
  await page.press('#q', 'Enter');
  await until(async () => await replies(page) === 5 && /끝 · /.test(await lastAi(page)) && await idle(page), 'menu pick');
  assert.deepEqual([st.orchBodies[4].target_agent_id, st.orchBodies[4].agents[0].id], [WEB.id, WEB.id]);
});

test('에이전트를 부르기 전 오류는 답 조각 · 버리기가 먼저 와도 낱말 라우터 + 짧은 안내 / an error before any agent call still falls back to the keyword router with a note even after answer pieces and a reset', async t => {
  const page = await open(t, '/agent-platform?as=5#home');
  await page.waitForSelector('.home #q');
  st.orch.push(play(sp.script([['thinking', { round: 1, text: '요청을 살펴 맡길 에이전트를 고르는 중' }], ...sp.pieces('잠시만 기다려 주세요', 1), sp.reset(), ['error', { detail: ORCH_DOWN }]])));
  await homeSend(page, '현시점 재고 보여 주세요');
  await until(async () => await replies(page) === 1 && !!(await page.$('.thread > .msg-ai .fb-note')), 'fallback');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.thread > .msg-ai .fb-note').textContent, document.querySelector('.thread > .msg-ai .who-name').textContent,
    !!document.querySelector('.oc-card, .oc-answer')]), [FALLBACK + ' (' + ORCH_DOWN + ')', '재고 조회', false]);
  assert.equal(st.orchBodies[0].stream_answer, true);
});
