// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_chat_ui.cjs
// AI Agent 플랫폼 코딩 플랫폼(#dev/<id>)의 API 칸과 시험 대화(2026-12-04): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 ·
// 업무 자동화 API 목록(/api/agent-platform/tools) · 실행 엔진(/api/agent-platform/agent-chat, SSE 를 조금씩 흘리거나 붙잡아 둔다)을 대신한다
// (네트워크 · Gemini · DB 없음).
// - API 칸: '업무 자동화 등록'(등록 에이전트별) 위, '데모 예시' 아래, 찾기는 둘 다, 붙이면 agent.json 과 시험 대화 요청 tools 에 서버 명세 그대로
// - 왕복: 병렬 묶음 · 응답 보기 · 확인 카드 · done 요약(모델 · 판단 · 도구 · 시간) · 추적 표(요청마다 묶음), [확인 후 실행] = approvals:[id] 한 번만
//   (누르는 즉시 막는다), 이전 대화 = 내 요청 + done.answer, [취소] = 요청 없이 카드만 닫고 다음 요청의 이전 대화에 적는다
// - 멈추기(서버 쪽 연결이 끊긴다, 바쁠 때 Enter 는 보내지 않는다), 422 승인 무효 → 카드 '승인 무효' + 처음 요청 다시 보내기, 403 문구,
//   목록 불러오기 실패 → 데모 예시만 + 다시 불러오기, 이전 대화 한도(20개 · 4,000자 · 30,000자)
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_chat_ui.cjs
// The coding platform's API panel and test chat (2026-12-04) against a fake server in this file (node:http) standing in for the page, the
// role, the work-automation tool list and the runtime (an SSE stream written in steps or held open); no network, Gemini or DB. Covers the
// two sources in the API panel, attached specs travelling as served, the live round trip (parallel batches, previews, confirm cards, the
// done summary, the per-request trace), approvals sent once and blocked on click, history, cancel without a request, stop (the server
// sees the drop; Enter while busy sends nothing), a 422 approval (void card, resend the original request), a 403 notice, the tool-list
// fallback with a retry, and the history caps. Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const SHOTS = process.env.AI365_SHOTS || '';
const MOCK = '등록된 예시 응답이 없어 입력값을 그대로 돌려주는 모의 응답입니다.';
// 서버(app/agent_platform_tools.py)가 주는 명세 모양 / the spec shape the server returns
const WA = [
  { code: 'wa:agent_demo01:erp_inventory', name: '재고 조회(가상 ERP)', group: '데모 MCP 에이전트', agent_id: 'agent_demo01', builtin: false, via: 'mcp', host: '', in_app: true,
    kind: 'read', write: false, params: [['sku', '문자', '필수', 'SKU-1001', '품목 코드']], omitted_params: 0, sample: { sku: 'SKU-1001', available: 42 },
    sample_from: 'registered', description: '품목 하나의 가용 재고를 조회합니다.', source: 'work-agents' },
  { code: 'wa:agent_demo01:erp_order_approve', name: '주문 승인', group: '데모 MCP 에이전트', agent_id: 'agent_demo01', builtin: false, via: 'mcp', host: '', in_app: true,
    kind: 'action', write: true, params: [['order_id', '문자', '필수', 'O-100231', '주문 번호']], omitted_params: 0, sample: { ok: true, mock: MOCK, order_id: 'O-100231' },
    sample_from: 'input_schema', description: '주문 한 건을 승인합니다.', source: 'work-agents' },
  { code: 'wa:agent_email:get_work_status', name: '업무 현황 조회', group: 'M코스메틱 이메일 에이전트', agent_id: 'agent_email', builtin: true, via: 'mcp', host: '', in_app: true,
    kind: 'read', write: false, params: [['target', '문자', '필수', 'inbox', '조회 대상 가능한 값: inbox, today']], omitted_params: 0, sample: { ok: true, mock: MOCK, target: 'inbox' },
    sample_from: 'input_schema', description: '업무 현황을 조회합니다.', source: 'work-agents' },
];
const DEMO = ['inventory.read', 'order.read', 'salesorder.create', 'bank.deposit.read', 'organization.read'];
const ASK = 'O-100231 주문 처리해 줘';
const ANSWER1 = '확인이 필요한 작업이 있습니다. 내용을 확인하고 승인하면 실행합니다.\n- 주문 승인 · 주문 번호 O-100231';
const BAD_APPROVAL = '승인 정보가 맞지 않습니다(서버가 다시 시작되었을 수 있습니다). 요청을 다시 보내 확인을 새로 받아 주세요.';
const NO_TEST = '시험 대화는 AI Agent 플랫폼의 개발자와 관리자만 쓸 수 있습니다. 관리 센터 › 접근 권한 설정에서 받을 수 있습니다.';

const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
const call = (id, tool, args, parallel, size, state) => ({ id, fn: tool.code.replace(/[^A-Za-z0-9_]+/g, '_'), code: tool.code, name: tool.name, args, write: !!tool.write, parallel, batch_size: size, state });
const result = (id, summary, preview) => ev('tool_result', { id, ok: true, summary, preview: preview || '', truncated: false, source: 'sample' });
const done = (answer, stopped, rounds, calls, ms, pending) => ev('done', { answer, stopped, model: 'gemini-3.5-flash', models: Array(rounds).fill('gemini-3.5-flash'), rounds, calls, executed: calls, pending: pending || [], ms });
// 첫 요청: 조회 두 개를 한 묶음으로, 다음 라운드에 쓰기 하나 → 확인 대기 / the first request: two reads in one batch, then a write waiting for confirmation
function confirmTurn(id) {
  return [ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }),
    ev('tool_call', call('c1', WA[0], { sku: 'SKU-1001' }, 1, 2, 'run')), ev('tool_call', call('c2', { code: 'order.read', name: '웹 주문 조회' }, { orderId: 'WEB-1203-005' }, 1, 2, 'run')),
    result('c1', '완료 · 예시 응답 · 필드 2개', '{"sku": "SKU-1001", "available": 42}'), result('c2', '완료 · 예시 응답 · 필드 5개', '{"orderId": "WEB-1203-005"}'),
    ev('thinking', { round: 2, text: '도구 결과를 살펴 다음 단계를 정하는 중' }), ev('say', { text: '재고가 충분해 주문 승인을 요청합니다.', final: false }),
    ev('tool_call', call('c3', WA[1], { order_id: 'O-100231' }, 2, 1, 'confirm')),
    ev('confirm', { id, call_id: 'c3', code: WA[1].code, name: '주문 승인', args: { order_id: 'O-100231' }, summary: '주문 승인 · 주문 번호 O-100231' }),
    ev('say', { text: ANSWER1, final: true }), done(ANSWER1, 'confirm', 2, 3, 4210, [id])];
}
const plain = (text, ms) => [ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }), ev('say', { text, final: true }), done(text, 'end', 1, 0, ms || 900)];

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const fresh = () => ({ roles: { '': 'operator', 5: 'developer' }, tools: [], chats: [], bodies: [], toolCalls: [], aborted: 0 });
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
    if (p === '/api/agent-platform/tools') {
      st.toolCalls.push(u.searchParams.get('acting_user_id'));
      const r = st.tools.shift() || { status: 200, body: { tools: WA, count: WA.length, source: 'work-agents' } };
      return json(r.body, r.status);
    }
    if (p === '/api/agent-platform/agent-chat' && req.method === 'POST') {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => {
        const body = JSON.parse(raw || '{}');
        st.bodies.push(body);
        const next = st.chats.shift();
        if (!next) return json({ detail: '대본 없음' }, 500);
        next(req, res, body);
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
  // 아래 시험 칸은 접힌 막대로 시작한다(2026-12-05): 위 줄 [시험 실행] 으로 펼친다 / the test panel starts collapsed; the top-row [시험 실행] expands it
  await page.waitForSelector('.cp-head [data-act="cp-test"]');
  await page.click('.cp-head [data-act="cp-test"]');
  await page.waitForSelector('.cp #tcIn');
  return page;
}
const logText = page => page.$eval('#tcLog', e => e.textContent);
const waitDone = (page, n, what) => until(async () => (await page.$$('#tcLog .tc-done')).length === n && (await page.$eval('#tcGo', b => b.textContent)) === '보내기', what);
async function send(page, text) { await page.fill('#tcIn', text); await page.press('#tcIn', 'Enter'); }
const traceRows = page => page.$$eval('#tcTrace tbody tr', trs => trs.map(tr => [...tr.cells].map(td => td.textContent)));

test('API 칸: 업무 자동화 등록(등록 에이전트별) 위 · 데모 예시 아래, 찾기는 둘 다, 붙이면 agent.json 과 시험 대화 요청 tools 에 서버 명세 그대로 / the API panel lists the work-automation registrations above the demo examples, search covers both, and an attached one travels in agent.json and the request as served', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await until(async () => !!(await page.$('#cpApiList [data-v="wa:agent_email:get_work_status"]')), 'tool list');
  assert.deepEqual(st.toolCalls, ['5']);                                                        // 보기 사용자 번호를 싣는다 / carries the view-as number
  const panel = () => page.evaluate(() => ({
    srcs: [...document.querySelectorAll('#cpApiList .cp-src-h')].map(h => h.textContent),
    grps: [...document.querySelectorAll('#cpApiList .cp-grp-h')].map(h => h.textContent),
    apis: [...document.querySelectorAll('#cpApiList .cp-api')].map(b => b.dataset.v),
  }));
  assert.deepEqual(await panel(), { srcs: ['업무 자동화 등록 3', '데모 예시 5'],
    grps: ['데모 MCP 에이전트 · MCP', 'M코스메틱 이메일 에이전트 · MCP · 기본 제공', 'ERP', '은행', '그룹웨어'], apis: WA.map(x => x.code).concat(DEMO) });
  assert.deepEqual(await page.$eval('#cpApiList [data-v="wa:agent_demo01:erp_order_approve"]', b => [...b.querySelectorAll('.pill')].map(p => p.textContent)), ['쓰기']);
  await shot(page, 'p4_fake_1_api_panel.png');
  // 찾기는 두 출처 모두 / search covers both sources
  await page.fill('#cpSide [data-inp="cp-q"]', '승인');
  await until(async () => (await panel()).apis.join() === 'wa:agent_demo01:erp_order_approve', 'search');
  assert.equal(await page.$eval('#cpApiList .cp-src:last-child .lc-empty', e => e.textContent), '찾는 API가 없습니다.');
  await page.fill('#cpSide [data-inp="cp-q"]', '');
  // 명세 탭: 출처 · 연결(호스트만) · 모의 응답 출처 · 붙이기 / the spec tab: source, connection (host only), the sample's origin, attach
  const pane = '#cpPane-api_wa_agent_demo01_erp_order_approve';
  await page.click('#cpSide [data-act="cp-open-api"][data-v="wa:agent_demo01:erp_order_approve"]');
  await page.waitForSelector(pane + ' [data-act="cp-attach"]');
  assert.deepEqual(await page.evaluate(p => {
    const el = document.querySelector(p);
    return [el.querySelector('h2').textContent, [...el.querySelectorAll('.cp-spec-head .pill')].map(x => x.textContent), [...el.querySelectorAll('.facts dd')].map(d => d.textContent).slice(0, 2),
      [...el.querySelectorAll('tbody td:first-child')].map(td => td.textContent), /입력 명세로 만든 모의 응답/.test(el.textContent), JSON.parse(el.querySelector('pre.json').textContent).order_id];
  }, pane), ['주문 승인', ['쓰기', '업무 자동화'], ['리소스 관리 › 업무 자동화 · 데모 MCP 에이전트', 'MCP · 이 앱 안의 데모 서버'], ['order_id'], true, 'O-100231']);
  await page.click(pane + ' [data-act="cp-attach"]');
  await page.click('#cpSide [data-act="cp-open-api"][data-v="wa:agent_demo01:erp_inventory"]');
  await page.click('#cpPane-api_wa_agent_demo01_erp_inventory [data-act="cp-attach"]');
  await until(async () => (await page.$$('#cpApiList .cp-api .pill')).length >= 5, 'attached pills');
  const json = await page.$eval('#cpJson pre', e => JSON.parse(e.textContent.replace(/^\d+/gm, '')));
  assert.deepEqual(json.tools.slice(3), [{ api: 'wa:agent_demo01:erp_order_approve', name: '주문 승인', mode: 'WRITE', source: '리소스 관리 › 업무 자동화 · 데모 MCP 에이전트' },
    { api: 'wa:agent_demo01:erp_inventory', name: '재고 조회(가상 ERP)', mode: 'READ', source: '리소스 관리 › 업무 자동화 · 데모 MCP 에이전트' }]);
  await page.click('.cp-rail [data-v="settings"]');
  await page.waitForSelector('#sec-tools .cp-tool');
  assert.deepEqual(await page.$$eval('#sec-tools .cp-tool .sub-line', e => e.map(x => x.textContent)).then(L => L.slice(3)),
    ['업무 자동화 · 데모 MCP 에이전트 · 주문 한 건을 승인합니다.', '업무 자동화 · 데모 MCP 에이전트 · 품목 하나의 가용 재고를 조회합니다.']);
  // 시험 대화 요청: mode test · 보기 사용자 번호 · 초안 정의 · 붙인 명세 그대로 / the request: mode test, the view-as number, the draft and the attached specs as served
  st.chats.push(play(plain('확인했습니다.')));
  await send(page, '재고 확인해 줘');
  await waitDone(page, 1, 'first answer');
  const b = st.bodies[0];
  assert.deepEqual([b.mode, b.acting_user_id, b.message, b.history, 'approvals' in b, b.agent.name, b.agent.confirm_writes], ['test', '5', '재고 확인해 줘', [], false, '출하 준비 점검', true]);
  assert.deepEqual(b.agent.inputs, [{ name: '주문 번호', type: '문자', required: true }, { name: '출하 예정일', type: '날짜', required: false }, { name: '메모', type: '문자', required: false }]);
  assert.deepEqual(b.agent.tools.map(x => x.code), ['order.read', 'inventory.read', 'salesorder.create', 'wa:agent_demo01:erp_order_approve', 'wa:agent_demo01:erp_inventory']);
  const w = b.agent.tools[3];   // sample_from 도 서버가 준 그대로(모델이 '시험용 예시 응답 기준'으로 말한다) / sample_from travels as served too
  assert.deepEqual({ ...w, sample: JSON.parse(w.sample) }, { code: WA[1].code, name: WA[1].name, write: true, params: WA[1].params, sample: WA[1].sample, description: WA[1].description, sample_from: 'input_schema' });
  const inv = b.agent.tools[1];   // 데모 예시: 대본으로 만든 예시 응답 · 설명 = desc + task / a demo API: the scripted sample, description = desc + task
  assert.deepEqual([JSON.parse(inv.sample).sku, JSON.parse(inv.sample).available, inv.params[0], /품목 코드로 창고별 가용 재고/.test(inv.description), /사용자에게 먼저 묻습니다/.test(inv.description)],
    ['DRAM-KIT', 128, ['sku', '문자', '필수', 'DRAM-KIT', '품목 코드'], true, true]);
});

test('왕복: 병렬 묶음 · 응답 보기 · 확인 카드 · done 요약 · 추적, [확인 후 실행] 은 approvals:[id] 를 한 번만(누르는 즉시 막음), 이전 대화는 내 요청 + done.answer / the round trip: parallel batch, previews, confirm card, done summary and trace; approval sent once and blocked on click; history = my request + done.answer', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await until(async () => !!(await page.$('#cpApiList [data-v="wa:agent_demo01:erp_order_approve"]')), 'tool list');
  await page.click('#cpSide [data-act="cp-open-api"][data-v="wa:agent_demo01:erp_order_approve"]');
  await page.click('#cpPane-api_wa_agent_demo01_erp_order_approve [data-act="cp-attach"]');
  st.chats.push(play(confirmTurn('ap1.TEST.one')));
  await send(page, ASK);
  await waitDone(page, 1, 'confirm turn');
  const s1 = await page.evaluate(() => ({
    grp: [...document.querySelectorAll('#tcLog .tc-grp')].map(g => g.textContent), pills: [...document.querySelectorAll('#tcLog .tc-row .pill')].map(p => p.textContent),
    btns: [...document.querySelectorAll('#tcLog .tc-cfm button')].map(b => [b.textContent, b.disabled]), done: document.querySelector('#tcLog .tc-done').textContent,
    answer: document.querySelector('#tcLog .tc-a').textContent, previews: document.querySelectorAll('#tcLog details.tc-pre').length,
    narr: [...document.querySelectorAll('#tcLog .tc-row span')].some(s => s.textContent === '재고가 충분해 주문 승인을 요청합니다.'),
  }));
  assert.deepEqual(s1, { grp: ['묶음 1', '묶음 1'], pills: ['확인 대기'], btns: [['확인 후 실행', false], ['취소', false]],
    done: '확인을 기다립니다 · 판단 2번 · 도구 3번 · 4.2초', answer: ANSWER1, previews: 2, narr: true });   // 모델 이름은 숨긴다(2026-12-05) / no model name
  await page.click('#tcLog details.tc-pre summary');
  assert.match(await page.$eval('#tcLog details.tc-pre[open] pre', e => e.textContent), /"available": 42/);
  await shot(page, 'p4_fake_2_confirm.png');
  await page.click('#cpB-trace');
  assert.deepEqual((await traceRows(page)).map(r => [r[0], r[1], r[2], r[3], r[4]]), [
    ['1', '1', '재고 조회(가상 ERP) wa:agent_demo01:erp_inventory', 'sku SKU-1001', '완료'], ['1', '1', '웹 주문 조회 order.read', 'orderId WEB-1203-005', '완료'],
    ['1', '2', '주문 승인 wa:agent_demo01:erp_order_approve', 'order_id O-100231', '확인 대기']]);
  await page.click('#cpB-chat');
  // [확인 후 실행]: 누르면 바로 막히고, 같은 승인은 다시 보내지 않는다 / blocked at once, the same approval is never resent
  st.chats.push(play([ev('thinking', { round: 0, text: '승인한 쓰기 작업을 실행하는 중' }), ev('tool_call', call('c1', WA[1], { order_id: 'O-100231' }, 1, 1, 'approved')), 400,
    result('c1', '완료 · 예시 응답 · 필드 3개', '{"ok": true}'), ev('thinking', { round: 1, text: '도구 결과를 살펴 다음 단계를 정하는 중' }),
    ev('say', { text: '주문 O-100231 을 승인했습니다.', final: true }), done('주문 O-100231 을 승인했습니다.', 'end', 1, 1, 2100)]));
  await page.click('#tcLog [data-act="tc-approve"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('#tcLog [data-act="tc-approve"]:not(:disabled)').length, document.querySelector('#tcLog .tc-cfm .pill').textContent,
    document.getElementById('tcGo').textContent]), [0, '승인함', '멈추기']);
  const again = () => page.evaluate(() => { const t = tcSt(curAg), i = t.msgs.findIndex(m => m.ev === 'confirm'); ACT['tc-approve']({ dataset: { v: String(i) }, disabled: false }); });
  await again();                                                                                  // 기다리는 동안 다시 눌러도 / pressed again while waiting
  await waitDone(page, 2, 'approved turn');
  await again();                                                                                  // 끝난 뒤 다시 눌러도 / and again afterwards
  await page.waitForTimeout(150);
  assert.equal(st.bodies.length, 2);
  assert.deepEqual(st.bodies.map(x => x.approvals || []), [[], ['ap1.TEST.one']]);
  const b2 = st.bodies[1];
  assert.deepEqual([b2.mode, b2.acting_user_id, b2.message, b2.history], ['test', '5', '', [{ role: 'user', content: ASK }, { role: 'assistant', content: ANSWER1 }]]);
  const s2 = await page.evaluate(() => ({
    bubble: document.querySelector('#tcLog .tc-u.ok').textContent, pills: [...document.querySelectorAll('#tcLog .pill')].map(p => p.textContent),
    answers: [...document.querySelectorAll('#tcLog .tc-a')].map(a => a.textContent), done: [...document.querySelectorAll('#tcLog .tc-done')].map(d => d.textContent).pop(),
  }));
  assert.deepEqual(s2, { bubble: '확인 후 실행 · 주문 승인 · 주문 번호 O-100231', pills: ['확인 대기', '승인함', '승인 실행'], answers: [ANSWER1, '주문 O-100231 을 승인했습니다.'],
    done: '끝 · 판단 1번 · 도구 1번 · 2.1초' });
  // 화면 어디에도(글 · title) 모델 이름이 없다(2026-12-05 사용자 결정) / no model name anywhere on the page, titles included
  assert.equal(await page.evaluate(() => { const b = document.body.cloneNode(true); b.querySelectorAll('script, template').forEach(x => x.remove()); return /gemini/i.test(b.innerHTML); }), false);
  await shot(page, 'p4_fake_3_approved.png');
  await page.click('#cpB-trace');
  assert.deepEqual((await traceRows(page)).map(r => [r[0], r[1], r[4]]), [['1', '1', '완료'], ['1', '1', '완료'], ['1', '2', '확인 대기'], ['2', '1', '완료']]);
  // 다음 요청의 이전 대화: 승인 턴은 '승인합니다. <요약>' + 그 답 / the next request's history: the approval turn as '승인합니다. <summary>' plus its answer
  await page.click('#cpB-chat');
  st.chats.push(play(plain('네, 처리했습니다.')));
  await send(page, '처리 결과 알려 줘');
  await waitDone(page, 3, 'third turn');
  assert.deepEqual(st.bodies[2].history.map(h => [h.role, h.content]), [['user', ASK], ['assistant', ANSWER1], ['user', '승인합니다. 주문 승인 · 주문 번호 O-100231'], ['assistant', '주문 O-100231 을 승인했습니다.']]);
});

test('[취소] 는 요청 없이 카드만 닫고, 다음 요청의 이전 대화에 취소를 적는다. 추적의 결과는 같은 요청 안에서만 잇는다 / cancel closes the card without a request and the next history notes it; trace results join within their own request', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await until(async () => !!(await page.$('#cpApiList [data-v="wa:agent_demo01:erp_order_approve"]')), 'tool list');
  await page.click('#cpSide [data-act="cp-open-api"][data-v="wa:agent_demo01:erp_order_approve"]');
  await page.click('#cpPane-api_wa_agent_demo01_erp_order_approve [data-act="cp-attach"]');
  st.chats.push(play(confirmTurn('ap1.TEST.two')));
  await send(page, ASK);
  await waitDone(page, 1, 'confirm turn');
  await page.click('#tcLog [data-act="tc-cancel"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#tcLog .tc-cfm .pill').textContent, document.querySelector('#tcLog .tc-sys').textContent,
    document.querySelectorAll('#tcLog [data-act="tc-approve"]').length]), ['취소함', '취소했습니다 · 주문 승인 · 주문 번호 O-100231. 이 쓰기는 실행하지 않습니다.', 0]);
  await page.waitForTimeout(150);
  assert.equal(st.bodies.length, 1);                                                             // 취소는 요청이 없다 / no request for a cancel
  // 다음 요청: 조회 셋(c1 ~ c3). 첫 요청의 확인 대기 c3 에 둘째 요청의 c3 결과가 붙지 않는다 / three reads; request 2's c3 result never lands on request 1's waiting c3
  const r = { code: 'organization.read', name: '조직 조회' };
  st.chats.push(play([ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }), ev('tool_call', call('c1', r, { department: '구매팀' }, 1, 3, 'run')),
    ev('tool_call', call('c2', r, { department: '영업팀' }, 1, 3, 'run')), ev('tool_call', call('c3', r, { department: 'IT팀' }, 1, 3, 'run')),
    result('c1', '완료 · 1'), result('c2', '완료 · 2'), result('c3', '완료 · 3'), ev('say', { text: '세 부서를 조회했습니다.', final: true }), done('세 부서를 조회했습니다.', 'end', 2, 3, 1500)]));
  await send(page, '부서만 조회해 줘');
  await waitDone(page, 2, 'second turn');
  assert.deepEqual(st.bodies[1].history, [{ role: 'user', content: ASK },
    { role: 'assistant', content: ANSWER1 + '\n(사용자가 다음 쓰기를 취소해 실행하지 않았습니다: 주문 승인 · 주문 번호 O-100231)' }]);
  assert.equal(await page.$eval('#tcLog .tc-cfm .pill', e => e.textContent), '취소함');
  await page.click('#cpB-trace');
  assert.deepEqual((await traceRows(page)).map(r => [r[0], r[1], r[4], r[5]]), [['1', '1', '완료', '완료 · 예시 응답 · 필드 2개'], ['1', '1', '완료', '완료 · 예시 응답 · 필드 5개'],
    ['1', '2', '확인 대기', ''], ['2', '1', '완료', '완료 · 1'], ['2', '1', '완료', '완료 · 2'], ['2', '1', '완료', '완료 · 3']]);
});

test('멈추기: 서버 쪽 연결이 끊기고 화면은 멈춤 안내, 바쁠 때 Enter 는 보내지 않으며, 멈춘 요청은 이전 대화에 넣지 않는다 / stop drops the server connection and shows the note; Enter while busy sends nothing; a stopped request stays out of the history', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  st.chats.push(play([ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }), ev('tool_call', call('c1', { code: 'order.read', name: '웹 주문 조회' }, { orderId: 'WEB-1203-005' }, 1, 1, 'run'))], true));
  await send(page, 'WEB-1203-005 출하 준비 점검해 줘');
  await until(async () => /웹 주문 조회/.test(await logText(page)) && (await page.$eval('#tcGo', b => b.textContent)) === '멈추기', 'streaming');
  assert.match(await page.$eval('#tcLog .tc-run', e => e.textContent), /판단하는 중 · 1번째/);
  await page.fill('#tcIn', '이건 보내지 않는다');
  await page.press('#tcIn', 'Enter');                                                            // 바쁠 때 Enter / Enter while busy
  await page.waitForTimeout(150);
  assert.deepEqual([st.bodies.length, await page.$eval('#tcIn', e => e.value)], [1, '이건 보내지 않는다']);
  await shot(page, 'p4_fake_4_running.png');
  await page.click('#tcGo');
  await until(async () => (await page.$eval('#tcGo', b => b.textContent)) === '보내기' && /멈췄습니다\./.test(await logText(page)), 'stopped');
  await until(async () => st.aborted === 1, 'server saw the drop');
  assert.equal(await page.$('#tcLog .tc-run'), null);
  st.chats.push(play(plain('다시 점검했습니다.')));
  await send(page, '다시 점검해 줘');
  await waitDone(page, 1, 'after stop');
  assert.deepEqual(st.bodies[1].history, []);
});

test('422 승인 무효(서버 재시작) → 카드는 승인 무효, [처음 요청 다시 보내기] 로 확인을 새로 받고 새 승인만 보낸다, 403 은 문구 그대로 / a 422 approval voids the card, resending the original request gets a fresh confirmation and only the new id is sent; a 403 shows its detail', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await until(async () => !!(await page.$('#cpApiList [data-v="wa:agent_demo01:erp_order_approve"]')), 'tool list');
  await page.click('#cpSide [data-act="cp-open-api"][data-v="wa:agent_demo01:erp_order_approve"]');
  await page.click('#cpPane-api_wa_agent_demo01_erp_order_approve [data-act="cp-attach"]');
  st.chats.push(play(confirmTurn('ap1.TEST.old')));
  await send(page, ASK);
  await waitDone(page, 1, 'confirm turn');
  st.chats.push(fail(422, BAD_APPROVAL));
  await page.click('#tcLog [data-act="tc-approve"]');
  await until(async () => !!(await page.$('#tcLog [data-act="tc-retry"]')), 'retry offered');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#tcLog .tc-err .note').textContent, document.querySelector('#tcLog .tc-cfm .pill').textContent,
    document.querySelector('#tcLog [data-act="tc-retry"]').textContent]), [BAD_APPROVAL, '승인 무효', '처음 요청 다시 보내기']);
  await shot(page, 'p4_fake_5_void.png');
  st.chats.push(play(confirmTurn('ap1.TEST.fresh')));
  await page.click('#tcLog [data-act="tc-retry"]');
  await waitDone(page, 2, 'fresh confirmation');
  const b3 = st.bodies[2];
  assert.deepEqual([b3.message, 'approvals' in b3, b3.history], [ASK, false, [{ role: 'user', content: ASK }, { role: 'assistant', content: ANSWER1 }]]);
  assert.deepEqual(await page.$$eval('#tcLog .tc-cfm .pill', ps => ps.map(p => p.textContent)), ['승인 무효']);   // 새 카드는 열려 있다 / the new card is open
  assert.equal(await page.$$eval('#tcLog [data-act="tc-retry"]', bs => bs.length), 0);                          // 지난 요청의 다시 보내기는 사라진다 / the old retry is gone
  st.chats.push(play([ev('thinking', { round: 0, text: '승인한 쓰기 작업을 실행하는 중' }), ev('tool_call', call('c1', WA[1], { order_id: 'O-100231' }, 1, 1, 'approved')),
    result('c1', '완료 · 예시 응답 · 필드 3개'), ev('say', { text: '승인했습니다.', final: true }), done('승인했습니다.', 'end', 1, 1, 800)]));
  await page.click('#tcLog [data-act="tc-approve"]');
  await waitDone(page, 3, 'approved');
  assert.deepEqual(st.bodies.map(b => b.approvals || []), [[], ['ap1.TEST.old'], [], ['ap1.TEST.fresh']]);
  // 403: 서버 문구 그대로, 다시 보내기 없음 / a 403 shows the server's words, no retry
  st.chats.push(fail(403, NO_TEST));
  await send(page, '하나 더');
  await until(async () => (await page.$$eval('#tcLog .tc-err .note', ns => ns.map(n => n.textContent))).includes(NO_TEST), '403 notice');
  assert.equal(await page.$$eval('#tcLog [data-act="tc-retry"]', bs => bs.length), 0);
});

test('API 목록을 못 받으면 데모 예시만 + 짧은 안내, [다시 불러오기] 로 받는다. 이전 대화는 20개 · 한 개 4,000자 · 모두 30,000자 / a failed tool list shows the demo examples with a short notice and a retry; history caps hold', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check', s => { s.tools.push({ status: 500, body: { detail: '목록 서버 오류' } }); });
  await until(async () => !!(await page.$('#cpApiList [data-act="wa-retry"]')), 'fallback');
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('#cpApiList .cp-src-h')].map(h => h.textContent), document.querySelector('#cpApiList .note').textContent,
    [...document.querySelectorAll('#cpApiList .cp-api')].map(b => b.dataset.v)]),
    [['업무 자동화 등록', '데모 예시 5'], '업무 자동화 등록 API를 불러오지 못해 데모 예시 API만 보입니다. (목록 서버 오류)', DEMO]);
  await shot(page, 'p4_fake_6_fallback.png');
  await page.click('#cpApiList [data-act="wa-retry"]');
  await until(async () => (await page.$$('#cpApiList .cp-api')).length === WA.length + DEMO.length, 'retried');
  assert.deepEqual([st.toolCalls, await page.$('#cpApiList .note')], [['5', '5'], null]);
  const caps = await page.evaluate(() => {
    const t = { msgs: [], turn: 0, cfm: {} };
    for (let n = 1; n <= 12; n++) { t.turn = n; t.msgs.push({ role: 'user', text: 'q' + n, hist: 'q' + n, turn: n }, { role: 'ev', ev: 'done', d: { stopped: 'end', answer: 'a'.repeat(9000) }, turn: n }); }
    const h = tcHistory(t);
    return [h.length, Math.max(...h.map(x => x.content.length)), h.reduce((s, x) => s + x.content.length, 0) <= 30000, h[0].role, h[0].content, h[h.length - 1].role];
  });
  assert.deepEqual(caps, [14, 4000, true, 'user', 'q6', 'assistant']);
});
