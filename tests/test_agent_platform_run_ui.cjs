// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_run_ui.cjs
// AI Agent 플랫폼 실행 쪽 2차(2026-12-04 사용자 승인 '상' 3 · 5): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 · 업무 자동화 API 목록 ·
// 실행 엔진(/api/agent-platform/agent-chat) · 홈 오케스트레이터(/api/agent-platform/orchestrate) SSE 를 대신한다(네트워크 · Gemini · DB 없음).
// - 에이전트 화면 대화: 전문 화면 오른쪽, mode run · 게시본 정의(초안을 고쳐도 그대로) · 내가 부를 수 있는 API 만(callCheck), 확인 카드 · 승인 한 번만,
//   기본 제공 에이전트도 대화, 부를 API 가 없으면 안내, 게시본 없음 · 중지는 막힘, 대화 칸 접기
// - 홈 오케스트레이터: 에이전트 칩(@ 대상), 여러 에이전트 예시, 요청(대화 · 이전 대화 · 에이전트 정의와 내 도구), 이벤트 = 에이전트별 접히는 카드(병렬 묶음 ·
//   끝나는 대로 온 결과는 call_id 로) · 중간 설명 · 최종 답 · 끝 요약, handoff 카드 → 전문 화면 대화에 요청을 채움 → 거기서 확인 카드
// - 폴백: 서버 없음(404) · 에이전트를 부르기 전 오류 = 낱말 라우터 + 짧은 안내, 부른 뒤 오류 · 422 는 문구 그대로, 멈추기
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_run_ui.cjs
// The run side, round two (approved UX items 3 and 5, 2026-12-04), against a fake server in this file standing in for the page, the role,
// the work-automation tool list, the runtime and the home orchestrator SSE (no network, Gemini or DB). Covers the agent screen chat (mode
// run, the published definition even after draft edits, only the APIs I may call, confirm cards with approve-once, built-ins, the no-tools
// notice, blocked unpublished or stopped agents, collapsing) and the home orchestrator (agent chips, multi-agent examples, the request
// shape, per-agent collapsible cards with parallel batches and results matched by call_id, narration, the final answer and summary, and
// the hand-off card that prefills the agent screen chat where the confirm card then appears), plus the fallbacks (404 or an error before
// any agent call → keyword router with a note; later errors and a 422 shown as they are; stop). Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
// 기본 제공 에이전트 4개의 서버 도구 목록(2026-12-05, 서버 /api/agent-platform/builtin-tools 의 답, tests/test_agent_platform_builtin.py 가 같은지 본다)
// the built-in agents' server tool list (the server's /api/agent-platform/builtin-tools answer, checked by the Python test)
const BI_TOOLS = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/agent_platform_builtin_tools.json'), 'utf8'));
const SHOTS = process.env.AI365_SHOTS || '';
const FALLBACK = '오케스트레이터에 연결하지 못해 낱말 규칙으로 답합니다.';
const ORCH_DOWN = '홈 오케스트레이터 모델이 지금 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요.';
const EXAMPLE = 'WEB-1203-005 출하 준비 점검하고 오늘 들어온 웹 주문도 같이 알려 줘';
const REASON = '쓰기 확인이 필요해 전문 화면에서 확인해야 합니다.\n- 판매 주문 등록 · 서진모듈 · WEB-1203-005';
const HAND_REQ = 'WEB-1203-005 판매 주문 등록해 줘';
const FINAL = 'WEB-1203-005 는 출하할 수 있고, 오늘 웹 주문은 2건입니다. 판매 주문 등록은 출하 준비 점검 화면에서 확인해 주세요.';

const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
const done = (answer, stopped, rounds, calls, ms) => ev('done', { answer, stopped, model: 'gemini-3.5-flash', models: Array(rounds).fill('gemini-3.5-flash'), rounds, calls, executed: calls, pending: [], ms });
const plain = (text, ms) => [ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }), ev('say', { text, final: true }), done(text, 'end', 1, 0, ms || 900)];
// 실행 대화의 확인 턴: 조회 하나 → 판매 주문 등록 확인 대기 / a run-chat confirm turn: one read, then the sales order write waits
function confirmTurn(id) {
  const args = { customer: '서진모듈', sku: 'DRAM-KIT', quantity: 2, orderId: 'WEB-1203-005' }, answer = '확인이 필요한 작업이 있습니다.\n- 판매 주문 등록 · 서진모듈 · WEB-1203-005';
  return [ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }),
    ev('tool_call', { id: 'c1', fn: 'order_read', code: 'order.read', name: '웹 주문 조회', args: { orderId: 'WEB-1203-005' }, write: false, parallel: 1, batch_size: 1, state: 'run' }),
    ev('tool_result', { id: 'c1', ok: true, summary: '완료 · 예시 응답 · 필드 5개', preview: '{"orderId": "WEB-1203-005"}', truncated: false, source: 'sample' }),
    ev('tool_call', { id: 'c2', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args, write: true, parallel: 2, batch_size: 1, state: 'confirm' }),
    ev('confirm', { id, call_id: 'c2', code: 'salesorder.create', name: '판매 주문 등록', args, summary: '판매 주문 등록 · 서진모듈 · WEB-1203-005' }),
    ev('say', { text: answer, final: true }), ev('done', { answer, stopped: 'confirm', model: 'gemini-3.5-flash', models: ['gemini-3.5-flash', 'gemini-3.5-flash'], rounds: 2, calls: 2, executed: 1, pending: [id], ms: 2100 })];
}
// 홈 오케스트레이터 대본(계약 docs/agent-platform-runtime.md 2장): 두 에이전트를 한 묶음으로, 결과는 끝나는 대로(a2 먼저), a1 은 쓰기 확인 → handoff
// the home orchestrator script (contract section 2): two agents in one batch, results as they end (a2 first), a1 stops at a write → hand-off
const ORCH1 = [
  ev('thinking', { round: 1, text: '요청을 나눠 맡길 에이전트를 고르는 중' }),
  ev('say', { text: '출하 점검은 출하 준비 점검에게, 웹 주문은 웹 주문 자동화에게 묻겠습니다.', final: false }),
  ev('agent_call', { call_id: 'a1', agent_id: 'ship-check', name: '출하 준비 점검', request: 'WEB-1203-005 출하 준비 점검해 줘', parallel: 1, batch_size: 2 }),
  ev('agent_call', { call_id: 'a2', agent_id: 'web-order', name: '웹 주문 자동화', request: '오늘 들어온 웹 주문 알려 줘', parallel: 1, batch_size: 2 }),
  ev('agent_event', { call_id: 'a2', agent_id: 'web-order', event: 'thinking', data: { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' } }),
  ev('agent_event', { call_id: 'a1', agent_id: 'ship-check', event: 'tool_call', data: { id: 'c1', fn: 'order_read', code: 'order.read', name: '웹 주문 조회', args: { orderId: 'WEB-1203-005' }, write: false, parallel: 1, batch_size: 1, state: 'run' } }),
  ev('agent_event', { call_id: 'a1', agent_id: 'ship-check', event: 'tool_result', data: { id: 'c1', ok: true, summary: '완료 · 예시 응답 · 필드 5개', preview: '{"orderId": "WEB-1203-005"}', truncated: false, source: 'sample' } }),
  ev('agent_event', { call_id: 'a2', agent_id: 'web-order', event: 'say', data: { text: '오늘 웹 주문은 2건입니다.', final: true } }),
  ev('agent_result', { call_id: 'a2', agent_id: 'web-order', ok: true, answer: '오늘 웹 주문은 2건입니다.', pending: [] }),
  700,   // 화면이 진행 중 모습을 보이는 사이 / the page shows the live state meanwhile
  ev('agent_event', { call_id: 'a1', agent_id: 'ship-check', event: 'tool_call', data: { id: 'c2', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록',
    args: { customer: '서진모듈', orderId: 'WEB-1203-005' }, write: true, parallel: 2, batch_size: 1, state: 'confirm' } }),
  ev('handoff', { call_id: 'a1', agent_id: 'ship-check', name: '출하 준비 점검', reason: REASON, request: HAND_REQ }),
  ev('agent_result', { call_id: 'a1', agent_id: 'ship-check', ok: true, answer: REASON, pending: [{ code: 'salesorder.create', name: '판매 주문 등록', summary: '판매 주문 등록 · 서진모듈 · WEB-1203-005' }] }),
  ev('thinking', { round: 2, text: '에이전트 결과를 모아 답하는 중' }),
  ev('say', { text: FINAL, final: true }),
  ev('done', { answer: FINAL, stopped: 'end', model: 'gemini-3.5-flash', rounds: 2, agent_calls: 2, ms: 3200 }),
];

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
const fail = (status, detail) => (req, res) => { res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify({ detail })); };

before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: st.roles[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (p === '/api/agent-platform/tools') return json({ tools: [], count: 0, source: 'work-agents' });
    if (p === '/api/agent-platform/builtin-tools') return json(BI_TOOLS);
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
const replies = page => page.$$eval('.thread > .msg-ai', e => e.length);
const chatLog = page => page.$eval('.ag-chat #tcLog', e => e.textContent);
const chatDone = (page, n, what) => until(async () => (await page.$$('.ag-chat #tcLog .tc-done')).length === n && (await page.$eval('.ag-chat #tcGo', b => b.textContent)) === '보내기', what);
async function homeSend(page, text) {
  await page.fill('#q', text);
  await page.press('#q', 'Escape');   // @ 메뉴가 열렸으면 닫는다 / closes the @ menu if open
  await page.press('#q', 'Enter');
}
const lastAi = page => page.$eval('.thread > .msg-ai:last-child', e => e.textContent);

test('에이전트 화면 대화: mode run · 게시본 정의 · 내가 부를 수 있는 API 만(개발자는 판매 주문 등록 빠짐), 초안을 고쳐도 게시본 그대로, 접기 / the agent screen chat: mode run with the published definition and only my callable APIs (a developer loses the sales order write); draft edits do not leak; collapsing', async t => {
  const page = await open(t, '/agent-platform?as=5#agent/ship-check?view=run');
  await page.waitForSelector('.ag-chat .tc #tcIn');
  assert.deepEqual(await page.evaluate(() => ({
    head: document.querySelector('.ag-chat-head').textContent, key: document.querySelector('.ag-chat .tc').dataset.tc, blocked: document.querySelector('.ag-chat .ag-chat-note').textContent,
    empty: document.querySelector('.ag-chat .tc-empty').textContent, ph: document.querySelector('.ag-chat #tcIn').placeholder, main: !!document.querySelector('.ag-split .ag-main .run-frame'),
  })), { head: '출하 준비 점검과 대화게시 v2', key: 'run:u2:ship-check', blocked: '내 권한으로 부를 수 없는 API 1개는 빼고 대화합니다 · 판매 주문 등록',
    empty: '출하 준비 점검에게 업무를 말로 요청하세요. 게시본 v2의 지시문과 내가 부를 수 있는 API로 답하고, 쓰기 작업은 확인을 받은 뒤에 실행합니다.', ph: '출하 준비 점검에게 요청하세요', main: true });
  // 초안을 고쳐도(지시문 · 도구) 실행 대화는 게시본 v2 를 쓴다 / draft edits (instructions, tools) never reach the run chat, which uses v2
  const v2 = await page.evaluate(() => { const a = agentOf('ship-check'), d = snapOf(a, 2).def; a.instructions = '초안에서 바꾼 지시문'; a.tools = ['order.read']; return d.instructions; });
  st.chats.push(play(plain('WEB-1203-005 는 출하할 수 있습니다.')));
  await page.fill('.ag-chat #tcIn', 'WEB-1203-005 출하 가능해?');
  await page.press('.ag-chat #tcIn', 'Enter');
  await chatDone(page, 1, 'run answer');
  const b = st.chatBodies[0];
  assert.deepEqual([b.mode, b.acting_user_id, b.message, b.history, 'approvals' in b, b.agent.name, b.agent.instructions === v2, b.agent.confirm_writes, b.agent.tools.map(x => x.code),
    b.agent.inputs, Object.keys(b.agent.tools[0]).sort().join()],
    ['run', '5', 'WEB-1203-005 출하 가능해?', [], false, '출하 준비 점검', true, true, ['order.read', 'inventory.read'],
      [{ name: '주문 번호', type: '문자', required: true }, { name: '출하 예정일', type: '날짜', required: false }, { name: '메모', type: '문자', required: false }], 'code,description,name,params,sample,write']);
  assert.match(await chatLog(page), /WEB-1203-005 는 출하할 수 있습니다\.끝 · 판단 1번 · 도구 0번 · 0\.9초/);   // 모델 이름은 숨긴다(2026-12-05) / no model name
  assert.equal(await page.evaluate(() => { const b = document.body.cloneNode(true); b.querySelectorAll('script, template').forEach(x => x.remove()); return /gemini/i.test(b.innerHTML); }), false);                       // title 까지 / titles included
  // 두 번째 요청은 이전 대화를 싣는다 / the second request carries the history
  st.chats.push(play(plain('네, 같은 주문입니다.')));
  await page.fill('.ag-chat #tcIn', '같은 주문 맞지?');
  await page.press('.ag-chat #tcIn', 'Enter');
  await chatDone(page, 2, 'second answer');
  assert.deepEqual(st.chatBodies[1].history, [{ role: 'user', content: 'WEB-1203-005 출하 가능해?' }, { role: 'assistant', content: 'WEB-1203-005 는 출하할 수 있습니다.' }]);
  await shot(page, 'p5_run_chat.png');
  // 접기 · 펼치기 / collapse and expand
  await page.click('[data-act="ag-chat-tog"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('agChatBody').hidden, document.querySelector('.ag-split').classList.contains('chat-closed'), document.querySelector('[data-act="ag-chat-tog"]').getAttribute('aria-expanded')]),
    [true, true, 'false']);
  await page.click('[data-act="ag-chat-tog"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('agChatBody').hidden, (document.querySelectorAll('.ag-chat #tcLog .tc-u')).length]), [false, 2]);   // 대화는 남는다 / the chat stays
});

test('에이전트 화면 대화: 쓰기는 확인 카드 → [확인 후 실행] 은 approvals:[id] 를 한 번만, 기본 제공도 대화, 부를 API 가 없으면 안내, 게시본 없음 · 중지는 막힘 / the agent screen chat: a write waits on a confirm card and the approval is sent once; built-ins chat too; a no-tools notice; unpublished and stopped agents are blocked', async t => {
  const page = await open(t, '/agent-platform#agent/ship-check?view=run');
  await page.waitForSelector('.ag-chat .tc #tcIn');
  assert.equal(await page.$('.ag-chat .ag-chat-note'), null);                                    // 운영자는 세 API 모두 / the operator may call all three
  st.chats.push(play(confirmTurn('ap-1')));
  await page.fill('.ag-chat #tcIn', 'WEB-1203-005 판매 주문 등록해 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await chatDone(page, 1, 'confirm turn');
  assert.deepEqual(st.chatBodies[0].agent.tools.map(x => x.code), ['order.read', 'inventory.read', 'salesorder.create']);
  assert.deepEqual(await page.$$eval('.ag-chat .tc-cfm [data-act]', bs => bs.map(b => [b.textContent, b.disabled])), [['확인 후 실행', false], ['취소', false]]);
  st.chats.push(play(plain('판매 주문을 등록했습니다.')));
  await page.click('.ag-chat .tc-cfm [data-act="tc-approve"]');
  await chatDone(page, 2, 'approved');
  assert.deepEqual([st.chatBodies.length, st.chatBodies[1].approvals, st.chatBodies[1].message, st.chatBodies[1].mode], [2, ['ap-1'], '', 'run']);
  // 같은 승인은 다시 보내지 않는다 / the same approval is never sent again
  await page.evaluate(() => { const i = tcSt(runChatKey(agentOf('ship-check'))).msgs.findIndex(m => m.ev === 'confirm'); ACT['tc-approve']({ dataset: { v: String(i) }, disabled: false, closest: () => document.querySelector('.ag-chat .tc') }); });
  await new Promise(r => setTimeout(r, 300));
  assert.deepEqual([st.chatBodies.length, await page.$eval('.ag-chat .tc-cfm', e => e.textContent.includes('승인함'))], [2, true]);
  // 기본 제공 에이전트도 대화(게시 버전 표시 없음), 그 에이전트 정의 그대로 + agent_id(서버 도구, 2026-12-05) / built-ins chat too, with their own definition and agent_id
  await page.evaluate(() => { location.hash = '#agent/web-order'; });
  await until(async () => (await page.$eval('.ag-chat-head', e => e.textContent).catch(() => '')) === '웹 주문 자동화와 대화', 'built-in chat');
  st.chats.push(play(plain('오늘 웹 주문은 2건입니다.')));
  await page.fill('.ag-chat #tcIn', '오늘 웹 주문 알려 줘');
  await page.press('.ag-chat #tcIn', 'Enter');
  await chatDone(page, 1, 'built-in answer');
  assert.deepEqual([st.chatBodies[2].mode, st.chatBodies[2].agent.name, st.chatBodies[2].agent.tools.map(x => x.code), /# 웹 주문 자동화/.test(st.chatBodies[2].agent.instructions),
    st.chatBodies[2].agent_id, st.chatBodies[0].agent_id],
    // 직접 만든 것도 agent_id 를 보낸다(2026-12-05 실행 기록용, 서버 도구는 기본 제공만) / user-built agents send it too (for the run record; server tools stay built-in only)
    ['run', '웹 주문 자동화', ['web.order.list', 'web.order.register'], true, 'web-order', 'ship-check']);
  // 부를 API 가 없으면 지시문만으로 답한다고 알린다 / with no callable API the chat says it answers from the instructions alone
  await page.evaluate(() => { agentOf('demand').tools = []; location.hash = '#agent/demand'; });
  await until(async () => /이 에이전트에서 내가 부를 수 있는 API가 없습니다\. 지시문만으로 답합니다\./.test(await page.$eval('.ag-chat', e => e.textContent).catch(() => '')), 'no tools');
  assert.ok(await page.$('.ag-chat #tcIn'));
  // 게시본 없음 · 중지 = 대화 막힘 / no published version or stopped = no chat
  await page.evaluate(() => { location.hash = '#agent/bank-recon?view=run'; });
  await until(async () => (await page.$eval('.ag-chat .note', e => e.textContent).catch(() => '')) === '은행 입금 대사 에이전트는 아직 게시본이 없어 대화할 수 없습니다.', 'unpublished');
  assert.equal(await page.$('.ag-chat #tcIn'), null);
  await page.evaluate(() => { agentOf('personal').status = '중지'; location.hash = '#agent/personal'; });   // 2026-12-05 부터 개인 업무 관리는 활동 중 / personal is active since 2026-12-05
  await until(async () => /^지금은 이 에이전트와 대화할 수 없습니다 · /.test(await page.$eval('.ag-chat .note', e => e.textContent).catch(() => '')), 'stopped');
  assert.equal(await page.$('.ag-chat #tcIn'), null);
});

test('홈 오케스트레이터: 에이전트 칩(@) · 여러 에이전트 예시, 요청 모양, 에이전트별 접히는 카드(병렬 묶음 · call_id 로 결과) · 중간 설명 · 최종 답 · 끝 요약, 이전 대화, handoff → 전문 화면 대화에 채움 → 확인 카드 / the home orchestrator: agent chips and multi-agent examples, the request shape, per-agent cards (parallel batch, results by call_id), narration, the final answer and summary, history, and the hand-off that prefills the agent screen chat where the confirm card appears', async t => {
  const page = await open(t, '/agent-platform#home');
  await page.waitForSelector('.home #q');
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('.ag-chips [data-act="mention"]')].map(b => b.textContent), [...document.querySelectorAll('.examples [data-act="example"]')].map(b => b.dataset.v),
    [...document.querySelectorAll('.home .hpill')].every(b => b.dataset.act === 'mention')]),   // 메뉴 단추 셋 대신 칩만 / chips only, no menu buttons
    [['이메일 주문 자동화', '웹 주문 자동화', '영업 수요 예측', '개인 업무 관리', '출하 준비 점검'], [EXAMPLE, '주문 메일을 정리하고 부족한 재고가 있는지 확인해 줘', '다음 달 수요 전망과 출하 위험 주문을 함께 정리해 줘'], true]);
  await page.click('.ag-chips [data-act="mention"][data-v="출하 준비 점검"]');                // 칩 = @ 대상 / a chip @-mentions
  assert.deepEqual(await page.evaluate(() => [document.getElementById('q').value, document.activeElement.id]), ['@출하 준비 점검 ', 'q']);
  await page.fill('#q', '');
  st.orch.push(play(ORCH1));
  await page.click('.examples [data-act="example"][data-v="' + EXAMPLE + '"]');
  // 진행 중: a2 는 끝났고 a1 은 펼쳐진 채 진행, 멈추기 단추 / live: a2 done, a1 open and running, with a stop button
  await until(async () => (await page.$$('.oc-card')).length === 2 && /에이전트에게 나눠 묻는 중 · 1번째 판단/.test(await lastAi(page).catch(() => '')), 'live');
  const id = (await hash(page)).slice('#chat/'.length);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll('.oc-card')].map(c => [c.querySelector('summary b').textContent, c.querySelector('summary .pill').textContent, c.open])),
    [['출하 준비 점검', '진행 중', true], ['웹 주문 자동화', '완료', false]]);
  assert.ok(await page.$('.thread > .msg-ai:last-child [data-act="oc-stop"]'));
  await shot(page, 'p5_orch_live.png');
  await until(async () => /끝 · 판단 2번 · 에이전트 2번 · 3\.2초/.test(await lastAi(page)), 'done');   // 모델 이름은 숨긴다(2026-12-05) / no model name
  assert.equal(await page.evaluate(() => { const b = document.body.cloneNode(true); b.querySelectorAll('script, template').forEach(x => x.remove()); return /gemini/i.test(b.innerHTML); }), false);
  const s = await page.evaluate(() => {
    const m = document.querySelector('.thread > .msg-ai:last-child'), cards = [...m.querySelectorAll('.oc-card')];
    return {
      say: [...m.querySelectorAll('.oc-say')].map(p => p.textContent),
      cards: cards.map(c => [c.querySelector('summary b').textContent, c.querySelector('summary .pill').textContent, c.querySelector('summary .tc-grp').textContent, c.querySelector('.oc-req').textContent, c.open]),
      a1rows: [...cards[0].querySelectorAll('.oc-body .tc-row')].map(r => r.textContent), a1answer: cards[0].querySelector('.tc-a').textContent, a1pend: cards[0].querySelector('.oc-pend').textContent,
      a2answers: [...cards[1].querySelectorAll('.tc-a')].map(x => x.textContent),
      hand: [m.querySelector('.oc-hand h3').textContent, m.querySelector('.oc-why').textContent, getComputedStyle(m.querySelector('.oc-why')).whiteSpace, m.querySelector('.oc-hand .small.muted').textContent,
        m.querySelector('.oc-hand [data-act="handoff"]').textContent],
      answer: m.querySelector('.oc-answer').textContent, stop: !!m.querySelector('[data-act="oc-stop"]'), fb: !!m.querySelector('.fb-note'),
    };
  });
  assert.deepEqual(s, {
    say: ['출하 점검은 출하 준비 점검에게, 웹 주문은 웹 주문 자동화에게 묻겠습니다.'],
    cards: [['출하 준비 점검', '확인 필요', '묶음 1', 'WEB-1203-005 출하 준비 점검해 줘', false], ['웹 주문 자동화', '완료', '묶음 1', '오늘 들어온 웹 주문 알려 줘', false]],
    a1rows: ['웹 주문 조회 order.read 호출 · orderId WEB-1203-005', '결과 · 완료 · 예시 응답 · 필드 5개', '판매 주문 등록 salesorder.create 호출 · customer 서진모듈 · orderId WEB-1203-005확인 대기'],
    a1answer: REASON, a1pend: '확인 필요 · 판매 주문 등록 · 서진모듈 · WEB-1203-005', a2answers: ['오늘 웹 주문은 2건입니다.'],
    hand: ['쓰기 확인이 필요합니다 · 출하 준비 점검', REASON, 'pre-line', '요청 · ' + HAND_REQ, '전문 화면에서 열기'], answer: FINAL, stop: false, fb: false,
  });
  // 요청: 대화 · 이전 대화 · 부를 수 있는 에이전트(게시본 · 기본 제공)와 내 도구 / the request: message, history, the agents I may run with my tools
  const b = st.orchBodies[0];
  assert.deepEqual([b.message, b.history, 'acting_user_id' in b, b.agents.map(a => a.id), b.agents.map(a => Object.keys(a).join()), b.agents.find(a => a.id === 'ship-check').tools.map(x => x.code),
    b.agents.find(a => a.id === 'ship-check').inputs.length, b.agents.every(a => a.instructions.length > 0 && a.purpose.length > 0)],
    [EXAMPLE, [], false, ['email-order', 'web-order', 'demand', 'personal', 'ship-check'], Array(5).fill('id,name,purpose,instructions,inputs,tools'), ['order.read', 'inventory.read', 'salesorder.create'], 3, true]);
  await shot(page, 'p5_orch_done.png');
  // 같은 대화의 다음 요청은 이전 대화(내 요청 + 최종 답)를 싣는다 / the next request in the conversation carries the history
  st.orch.push(play([ev('thinking', { round: 1, text: '' }), ev('say', { text: '네, 이어서 보겠습니다.', final: true }), ev('done', { answer: '네, 이어서 보겠습니다.', stopped: 'end', model: 'gemini-3.5-flash', rounds: 1, agent_calls: 0, ms: 800 })]));
  await homeSend(page, 'WEB-1203-002 도 같이 봐 줘');
  await until(async () => await replies(page) === 2 && /네, 이어서 보겠습니다\./.test(await lastAi(page)), 'second turn');
  assert.deepEqual(st.orchBodies[1].history, [{ role: 'user', content: EXAMPLE }, { role: 'assistant', content: FINAL }]);
  // handoff → 전문 화면(실행 화면) 대화에 요청을 채운다(보내기는 사용자가 한 번) / the hand-off prefills the agent screen chat (the person presses send once)
  await page.click('.thread .oc-hand [data-act="handoff"]');
  await until(async () => await hash(page) === '#agent/ship-check?view=run&from=' + id && !!(await page.$('.ag-chat #tcIn')), 'agent screen');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ag-chat #tcIn').value, document.activeElement.id, document.querySelector('.back-chat').dataset.to]), [HAND_REQ, 'tcIn', '#chat/' + id]);
  assert.equal(st.chatBodies.length, 0);                                                         // 저절로 보내지 않는다 / nothing is sent by itself
  st.chats.push(play(confirmTurn('ap-9')));
  await page.click('.ag-chat #tcGo');
  await chatDone(page, 1, 'confirm on the agent screen');
  assert.deepEqual([st.chatBodies[0].mode, st.chatBodies[0].message, st.chatBodies[0].agent.tools.map(x => x.code)], ['run', HAND_REQ, ['order.read', 'inventory.read', 'salesorder.create']]);
  assert.ok(await page.$('.ag-chat .tc-cfm [data-act="tc-approve"]'));
  await shot(page, 'p5_orch_handoff.png');
});

test('홈 오케스트레이터 폴백과 오류: 서버 없음(404) · 부르기 전 오류 = 낱말 라우터 + 짧은 안내, 부른 뒤 오류 · 422 는 문구 그대로, 개발자 도구 거르기, 멈추기 / orchestrator fallback and errors: 404 or an error before any agent call → keyword router with a note; later errors and a 422 as they are; a developer\'s tools filtered; stop', async t => {
  const page = await open(t, '/agent-platform?as=5#home');
  await page.waitForSelector('.home #q');
  // 404: 낱말 라우터가 답하고 짧게 알린다 / 404: the keyword router answers with a short note
  await homeSend(page, '현시점 재고 보여 주세요');
  await until(async () => await replies(page) === 1 && !!(await page.$('.thread > .msg-ai .fb-note')), 'fallback reply');   // 기다리는 말풍선도 .msg-ai 라 안내까지 / the typing bubble is a .msg-ai too
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.thread > .msg-ai .fb-note').textContent, document.querySelector('.thread > .msg-ai .who-name').textContent, !!document.querySelector('.oc-card')]),
    [FALLBACK, '재고 조회', false]);
  // 개발자: 에이전트 정의의 도구는 내가 부를 수 있는 것만(데모 예시 API 는 호출 권한으로, 기본 제공 서버 도구는 그 에이전트의 허용 사용자로, 2026-12-05)
  // a developer: only callable tools travel (demo APIs by call rights; the built-ins' server tools by that agent's allowed users)
  const b0 = st.orchBodies[0];
  assert.deepEqual([b0.acting_user_id, b0.agents.find(a => a.id === 'ship-check').tools.map(x => x.code), b0.agents.find(a => a.id === 'email-order').tools.map(x => x.code)],
    ['5', ['order.read', 'inventory.read'], BI_TOOLS.agents['email-order']]);
  // 에이전트를 부르기 전의 오류(모델 장애) = 낱말 라우터 + 이유 / an error before any agent call (a model outage) → keyword router with the reason
  st.orch.push(play([ev('thinking', { round: 1, text: '요청을 나눠 맡길 에이전트를 고르는 중' }), ev('error', { detail: ORCH_DOWN })]));
  await page.evaluate(() => { location.hash = '#home'; });
  await page.waitForSelector('.home #q');
  await homeSend(page, 'DRAM-KIT 재고 얼마나 남았어?');
  await until(async () => /^#chat\//.test(await hash(page)) && await replies(page) === 1 && /DRAM-KIT/.test(await lastAi(page)), 'outage fallback');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.thread > .msg-ai .fb-note').textContent, !!document.querySelector('.oc-card'), document.querySelectorAll('.thread > .msg-ai').length]),
    [FALLBACK + ' (' + ORCH_DOWN + ')', false, 1]);
  // 부른 뒤의 오류 = 카드 + 오류 문구(폴백 없음) / an error after an agent call shows the card and the error (no fallback)
  st.orch.push(play([ev('thinking', { round: 1, text: '' }), ev('agent_call', { call_id: 'a1', agent_id: 'demand', name: '영업 수요 예측', request: '다음 달 수요 전망', parallel: 1, batch_size: 1 }), ev('error', { detail: ORCH_DOWN })]));
  await homeSend(page, '다음 달 수요 전망 알려 줘');
  await until(async () => await replies(page) === 2 && !!(await page.$('.thread > .msg-ai:last-child .note.bad')), 'late error');
  assert.deepEqual(await page.evaluate(() => { const m = document.querySelector('.thread > .msg-ai:last-child');
    return [m.querySelector('.note.bad').textContent, m.querySelectorAll('.oc-card').length, !!m.querySelector('.fb-note'), !!m.querySelector('[data-act="oc-stop"]')]; }), [ORCH_DOWN, 1, false, false]);
  // 422 = 문구 그대로 / a 422 shows its detail
  st.orch.push(fail(422, '이전 대화가 너무 깁니다(31,000자, 최대 30,000자). 최근 대화만 보내 주세요.'));
  await homeSend(page, '다시 정리해 줘');
  await until(async () => await replies(page) === 3 && !!(await page.$('.thread > .msg-ai:last-child .note.bad')), '422');
  assert.deepEqual(await page.evaluate(() => { const m = document.querySelector('.thread > .msg-ai:last-child'); return [m.querySelector('.note.bad').textContent, !!m.querySelector('.fb-note')]; }),
    ['이전 대화가 너무 깁니다(31,000자, 최대 30,000자). 최근 대화만 보내 주세요.', false]);
  // 멈추기: 서버 쪽 연결이 끊기고 '멈췄습니다' / stop drops the server connection and says so
  st.orch.push(play([ev('thinking', { round: 1, text: '' }), ev('agent_call', { call_id: 'a1', agent_id: 'demand', name: '영업 수요 예측', request: '전망', parallel: 1, batch_size: 1 })], true));
  await homeSend(page, '수요 전망 다시');
  await until(async () => !!(await page.$('.thread > .msg-ai:last-child [data-act="oc-stop"]')), 'stoppable');
  await page.click('.thread > .msg-ai:last-child [data-act="oc-stop"]');
  await until(async () => /멈췄습니다\./.test(await lastAi(page)) && st.aborted === 1, 'stopped');
  assert.equal(await page.$('.thread > .msg-ai:last-child [data-act="oc-stop"]'), null);
});

// ── 실행 화면 [실행] = LLM 에이전트(2026-12-05, 계약 '구조화된 결과') / the run screen's ai365.run through the LLM engine ──
const SHIP_RESULT = { order: { id: 'WEB-1203-005', customer: '서진모듈', dueDate: '2026-12-08' }, items: [{ sku: 'SSD-512', qty: 20, available: 64 }] };
const runDone = (result, extra) => ev('done', Object.assign({ answer: '결과를 만들었습니다: 주문 WEB-1203-005 · 목록 1건 (시험용 예시 응답 기준)', stopped: 'end', model: 'gemini-3.5-flash',
  models: ['gemini-3.5-flash'], rounds: 2, calls: 1, executed: 1, pending: [], ms: 2100, result, mock: true }, extra || {}));
async function runFrame(page) {
  const fh = await page.waitForSelector('.run-frame');
  const fr = await fh.contentFrame();
  await fr.waitForSelector('#runBtn');
  return fr;
}

test('실행 화면 [점검 실행] = 실행 엔진(run · output_example = sample.result · 실행 입력 글 · 내 도구), done.result 를 화면에 · 모의면 아래 안내 · 실행 이력 / the run screen goes through the engine (run mode, output_example = sample.result, the inputs as text, my tools); done.result reaches the screen, a mock note below, a run record', async t => {
  const page = await open(t, '/agent-platform#agent/ship-check?view=run');
  const fr = await runFrame(page);
  st.chats.push(play([ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }),
    ev('tool_call', { id: 'c1', fn: 'order_read', code: 'order.read', name: '웹 주문 조회', args: { orderId: 'WEB-1203-005' }, write: false, parallel: 1, batch_size: 1, state: 'run' }),
    ev('tool_result', { id: 'c1', ok: true, summary: '완료 · 예시 응답 · 필드 5개', preview: '{}', truncated: false, source: 'sample' }), 400,
    ev('say', { text: '결과를 만들었습니다', final: true }), runDone(SHIP_RESULT)]));
  await fr.fill('#orderId', 'WEB-1203-005');
  await fr.click('#runBtn');
  await until(async () => (await page.$eval('#runLive', e => e.textContent)) === '웹 주문 조회 부르는 중', 'live line');
  await fr.waitForSelector('#result.card');
  assert.deepEqual(await fr.evaluate(() => [document.querySelector('#result .card-title').textContent, [...document.querySelectorAll('#result tbody td')].map(td => td.textContent)]),
    ['WEB-1203-005 · 서진모듈', ['SSD-512', '20', '64', '출하 가능']]);
  const b = st.chatBodies[0];
  assert.deepEqual([b.mode, b.message, b.history, 'acting_user_id' in b, 'approvals' in b, b.agent.tools.map(x => x.code), b.agent.confirm_writes, b.agent.name],
    ['run', '실행 입력: {"주문 번호":"WEB-1203-005","출하 예정일":"2026-12-10"}', [], false, false, ['order.read', 'inventory.read', 'salesorder.create'], true, '출하 준비 점검']);
  assert.deepEqual(b.output_example, await page.evaluate(() => sampleOf(agentOf('ship-check')).result));   // 화면 sample.result 모양 / the screen's sample.result shape
  await until(async () => (await page.$eval('#runMock', e => e.textContent)) === '이번 결과는 시험용 예시 응답 기준입니다. 실제 회사 API 는 부르지 않았습니다.', 'mock note');
  assert.deepEqual(await page.evaluate(() => { const r = S.runs[0]; return [r.agent, r.result, r.calls.map(c => c[0] + ':' + c[1]), document.getElementById('runLive').textContent]; }),
    ['ship-check', '완료', ['order.read:완료'], '']);
  await shot(page, 'p6_run_engine_result.png');
});

test('실행 화면 쓰기 = confirm → 플랫폼 확인 창 → 승인(같은 output_example · approvals 한 번 · 이전 대화) → {written:{so}} 를 화면에, 같은 주문은 다시 쓰지 않음, 취소는 바뀌는 것 없음 / a write: confirm → the platform dialog → approve (same output_example, approvals once, history) → {written:{so}} to the screen; the same order never writes twice; cancel changes nothing', async t => {
  const page = await open(t, '/agent-platform#agents');
  await page.waitForSelector('#agTable');
  await page.evaluate(() => { const a = agentOf('ship-check'); a.candidate = 3; publishAgent(a); location.hash = '#agent/ship-check?view=run'; });   // v3(쓰기 단계 있음) 게시 / publish v3 (with the write)
  let fr = await runFrame(page);
  st.chats.push(play([ev('thinking', { round: 1, text: '' }), ev('say', { text: 'ok', final: true }), runDone(SHIP_RESULT)]));
  await fr.fill('#orderId', 'WEB-1203-005');
  await fr.click('#runBtn');
  await fr.waitForSelector('#registerBtn:not([disabled])');
  const args = { customer: '서진모듈', sku: 'SSD-512', quantity: 20, orderId: 'WEB-1203-005' };
  st.chats.push(play([ev('thinking', { round: 1, text: '' }),
    ev('tool_call', { id: 'c9', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args, write: true, parallel: 1, batch_size: 1, state: 'confirm' }),
    ev('confirm', { id: 'ap-w1', call_id: 'c9', code: 'salesorder.create', name: '판매 주문 등록', args, summary: '판매 주문 등록 · 서진모듈 · SSD-512 20개' }),
    ev('say', { text: '확인이 필요한 작업이 있습니다.', final: true }), runDone(null, { stopped: 'confirm', answer: '확인이 필요한 작업이 있습니다.', pending: ['ap-w1'] })]));
  st.chats.push(play([ev('thinking', { round: 0, text: '승인한 쓰기 작업을 실행하는 중' }),
    ev('tool_call', { id: 'c9', fn: 'salesorder_create', code: 'salesorder.create', name: '판매 주문 등록', args, write: true, parallel: 1, batch_size: 1, state: 'approved' }),
    ev('tool_result', { id: 'c9', ok: true, summary: '완료', preview: '{}', truncated: false, source: 'sample' }), runDone({ written: { so: 'SO-2026-1203-0777' } })]));
  await fr.click('#registerBtn');
  await page.waitForSelector('#cfmDlg[open]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cfmTitle').textContent, /판매 주문 등록 salesorder\.create/.test(document.getElementById('cfmBody').textContent),
    /서진모듈/.test(document.getElementById('cfmBody').textContent), document.getElementById('cfmOk').textContent]), ['쓰기 확인', true, true, '확인 후 실행']);
  await shot(page, 'p6_run_engine_confirm.png');
  await page.click('#cfmOk');
  await until(async () => /판매 주문을 등록했습니다 · SO-2026-1203-0777/.test(await fr.$eval('#result', e => e.textContent)), 'written');
  const [w1, w2] = st.chatBodies.slice(1);
  assert.deepEqual([w1.message, w1.output_example, w2.message, w2.approvals, w2.output_example, w2.history],
    ['실행 입력: {"주문 번호":"WEB-1203-005","출하 예정일":"2026-12-10"}\n쓰기 단계까지 실행', { written: { so: 'SO-2026-1203-0101' } }, '', ['ap-w1'], w1.output_example,
      [{ role: 'user', content: w1.message }, { role: 'assistant', content: '확인이 필요한 작업이 있습니다.' }]]);
  // 같은 주문 번호는 한 번만(엔진을 부르지 않는다) / the same order number writes once (no engine call)
  const n = st.chatBodies.length;
  assert.deepEqual(await page.evaluate(async () => (await runViaEngine(agentOf('ship-check'), { '주문 번호': 'WEB-1203-005' }, true, me())).error),
    'WEB-1203-005 주문은 이미 등록했습니다 (판매 주문 SO-2026-1203-0777). 같은 주문 번호로는 한 번만 등록합니다.');
  assert.equal(st.chatBodies.length, n);
  // 취소: 확인 창을 닫으면 바뀌는 것 없이 화면에 안내 / cancel: closing the dialog changes nothing and the screen says so
  await page.evaluate(() => { location.hash = '#agents'; });
  await page.waitForSelector('#agTable');
  await page.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  fr = await runFrame(page);
  st.chats.push(play([ev('thinking', { round: 1, text: '' }), ev('say', { text: 'ok', final: true }), runDone(Object.assign({}, SHIP_RESULT, { order: { id: 'WEB-1203-002', customer: '한성디바이스', dueDate: '2026-12-10' } }))]));
  await fr.click('#runBtn');
  await fr.waitForSelector('#registerBtn:not([disabled])');
  st.chats.push(play([ev('thinking', { round: 1, text: '' }), ev('confirm', { id: 'ap-w2', call_id: 'c1', code: 'salesorder.create', name: '판매 주문 등록', args, summary: '판매 주문 등록' }),
    runDone(null, { stopped: 'confirm', answer: '확인이 필요한 작업이 있습니다.', pending: ['ap-w2'] })]));
  const before = st.chatBodies.length;
  await fr.click('#registerBtn');
  await page.waitForSelector('#cfmDlg[open]');
  await page.keyboard.press('Escape');
  await until(async () => /쓰기를 취소했습니다\. 바뀐 내용은 없습니다\./.test(await fr.$eval('#result', e => e.textContent)), 'cancelled');
  assert.equal(st.chatBodies.length, before + 1);                                        // 승인 요청은 보내지 않았다 / no approval was sent
});

test('실행 화면 오류: result_invalid · result_unavailable 은 화면에 오류로(옛 reject 처럼), 실행 엔진이 없으면(404) 옛 절차로 / run errors: result_invalid and result_unavailable reach the screen as errors (like the old reject); without the engine (404) the old procedure runs', async t => {
  const page = await open(t, '/agent-platform#agent/ship-check?view=run');
  const fr = await runFrame(page);
  st.chats.push(play([ev('thinking', { round: 1, text: '' }), ev('error', { detail: '결과를 화면 모양의 JSON 으로 만들지 못했습니다.', code: 'result_invalid' })]));
  await fr.click('#runBtn');
  await until(async () => await fr.$eval('#result', e => e.className === 'note bad' && e.textContent === '결과를 화면 모양의 JSON 으로 만들지 못했습니다.'), 'invalid');
  st.chats.push(play([ev('thinking', { round: 1, text: '' }), ev('error', { detail: 'WEB-9999-999 주문을 찾을 수 없습니다.', code: 'result_unavailable' })]));
  await fr.fill('#orderId', 'WEB-9999-999');
  await fr.click('#runBtn');
  await until(async () => (await fr.$eval('#result', e => e.textContent)) === 'WEB-9999-999 주문을 찾을 수 없습니다.', 'unavailable');
  assert.deepEqual(await page.evaluate(() => [S.runs[0].result, S.runs[1].result, document.getElementById('runMock').textContent]), ['오류', '오류', '']);
  // 대본이 없으면 가짜 서버가 404 = 실행 엔진 없음 → 옛 절차(WEB_ORDERS) / no script → 404 = no engine → the old procedure
  await fr.fill('#orderId', 'WEB-1203-002');
  await fr.click('#runBtn');
  await fr.waitForSelector('#result.card');
  assert.deepEqual(await fr.evaluate(() => document.querySelector('#result .card-title').textContent), 'WEB-1203-002 · 한성디바이스');
  assert.equal(await page.$eval('#runMock', e => e.textContent), '');
});
