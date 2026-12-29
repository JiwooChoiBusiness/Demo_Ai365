// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test --test-concurrency=1 tests/test_ai_agent_phase6_ui.cjs
// AI Agent 화면 6차(2026-12-27, 계약 6 · 덧붙임 의 F 몫, static/ai_agent.js): 질문 카드([data-aa-question]: 선택 · 직접 입력 · 409 다시 불러오기 ·
// 상태 줄 '답을 기다리는 중' · 새로 고침 뒤 복원 · 마크업은 글자로), 작업 과정 펼친 곳(맨 위 할 일 목록 · 끝내기 전 확인 줄 · 답한 모델 · ref_view
// 썸네일 · save_pdf 요약, 할 일 갱신은 세지 않음, 새 종류 수), 그림 붙이기(붙여넣기 · 끌어다 놓기 · [+] · 4장 · 4MB · 보내면 칩 비움 · 본문 images ·
// 실패면 남음 · 말풍선 썸네일), 깃발 없는 서버(새 요소 없음), EN. 진짜 HTTP 스텁(127.0.0.1 임의 포트, SSE 는 열린 채) 위에서 돈다.
// 앱 서버 · DB · LLM 없음. 캡처는 AI365_SHOTS 폴더(있을 때만).
// Run with Playwright on NODE_PATH: node --test --test-concurrency=1 tests/test_ai_agent_phase6_ui.cjs
// The AI Agent view, phase 6 (2026-12-27, the F part of contract 6 and its addenda; static/ai_agent.js): the question card
// ([data-aa-question]: a choice, own text, a 409 reload, the 'waiting for your answer' status line, restored after a reload, markup
// as text); the expanded work line (the to-do list on top, check rows, the answering model, ref_view thumbnails, the save_pdf
// summary; to-do updates not counted; the new kinds counted); image attachments (paste, drop, [+], 4 images, 4 MB, chips cleared on
// send, images in the body, kept on a failure, thumbnails in the bubble); a flagless server (no new pieces); English. Runs on a real
// HTTP stub (127.0.0.1, any port; SSE stays open). No app server, DB or LLM. Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const read = rel => fs.readFileSync(path.join(__dirname, '..', rel), 'utf8').replace(/\r\n/g, '\n');
const mockup = read('frontend/ai365-mockup.html');
const adapter = read('static/adapter.js');
const agentic = read('static/agentic.js');
const aiAgent = read('static/ai_agent.js');
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script><script src="/static/agentic.js"></script><script src="/static/ai_agent.js"></script></body>');
const SHOTS = process.env.AI365_SHOTS || '';
const X = n => '<img src=x onerror="window.__xss=' + n + '">';
const W = { timeout: 15000 };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
const NEW_FLAGS = { ask: true, checks: true, agent_test: true, file_pick: true, view: true, todo: true, pdf: true, attach_images: true };
const AGENT = { id: 'agt_w1', name: '주간보고 도우미', description: '일일보고로 주간보고 초안을 씁니다', owner_name: '이도윤', mine: false, status: 'published', version: 2,
  updated: '2026-12-27T00:00:00', buttons: [{ label: '이번 주 보고', prompt: '이번 주 보고를 써 줘' }], folder: 'none', tools: { web: false, files: false, connectors: [], code: false } };
const card = a => ({ id: a.id, name: a.name, description: a.description, owner_name: a.owner_name, mine: a.mine, status: a.status, version: a.version, updated: a.updated,
  buttons: a.buttons.length, folder: a.folder, tools: { web: false, files: false, connectors: 0, code: false } });

function makeDb(opts) {
  opts = opts || {};
  let clock = 0;
  const db = {
    calls: [], msgs: [], clients: {}, n: 0, sessions: {}, events: {}, chats: { agt_w1: [] }, fail: {},
    features: Object.assign({ agents: true, code_run: false }, opts.old ? {} : NEW_FLAGS),
    now: () => { clock += 1; return '2026-12-27T02:' + String(10 + Math.floor(clock / 60)).padStart(2, '0') + ':' + String(clock % 60).padStart(2, '0'); },
  };
  db.sess = sid => db.sessions[sid];
  db.mk = (extra) => {
    const id = 'ag_s' + (++db.n), now = db.now();
    const s = Object.assign({ id, kind: 'agent', title: AGENT.name, folder: '', status: 'idle', model: 'gemini-4-hydrogen', effort: 'auto', perm_mode: 'agent', last_seq: 0, created: now, updated: now,
      agent_id: AGENT.id, agent_version: 2, agent: { id: AGENT.id, name: AGENT.name, version: 2, status: 'published', preview: false, folder: 'none', buttons: AGENT.buttons, tools: AGENT.tools } }, extra || {});
    db.sessions[id] = s; db.events[id] = [];
    db.chats.agt_w1.unshift(id);
    return s;
  };
  db.store = (sid, kind, payload) => {
    const evs = db.events[sid], ev = { seq: evs.length + 1, ts: db.now(), kind, payload };
    evs.push(ev);
    const s = db.sess(sid);
    s.last_seq = evs.length; s.updated = ev.ts;
    if (kind === 'status') s.status = payload.state;
    return ev;
  };
  db.push = (sid, kind, payload) => { const ev = db.store(sid, kind, payload); (db.clients[sid] || []).forEach(c => sendEv(c, ev)); return ev.seq; };
  db.closeAll = () => Object.keys(db.clients).forEach(sid => { (db.clients[sid] || []).forEach(c => { try { c.res.end(); } catch (e) { /* 이미 닫힘 / already closed */ } }); db.clients[sid] = []; });
  // 지난 대화 하나: 할 일 · ref_view · 확인 · save_pdf · 답한 질문 · 다음 모델로 넘어간 요약 / one past chat
  const s = db.mk({ title: '지난주 보고서를 써 줘', created: '2026-12-26T09:00:00' });
  const items = [{ text: '양식 보기', status: 'done' }, { text: '보고서 쓰기 ' + X(1), status: 'in_progress' }, { text: 'PDF 저장', status: 'pending' }];
  db.push(s.id, 'user', { text: '지난주 보고서를 써 줘', images: [{ name: '화면.png', mime: 'image/png', thumb_b64: PNG }, { name: 'bad.svg', mime: 'image/svg+xml', thumb_b64: PNG }] });
  db.push(s.id, 'status', { state: 'running', step: 1 });
  db.push(s.id, 'tool_call', { call_id: 'td1', tool: 'todo_write', label: '할 일 목록', args: { items } });
  db.push(s.id, 'tool_result', { call_id: 'td1', tool: 'todo_write', ok: true, summary: '' });
  db.push(s.id, 'todo', { items });
  db.push(s.id, 'tool_call', { call_id: 'rv1', tool: 'ref_view', label: '양식.pdf 보기', args: { path: '양식.pdf', pages: '1' } });
  db.push(s.id, 'tool_result', { call_id: 'rv1', tool: 'ref_view', ok: true, summary: '(서버 요약)', viewed: { path: '양식.pdf', pages: [1] },
    images: [{ mime: 'image/png', b64: PNG, label: '1쪽' }, { mime: 'image/svg+xml', b64: PNG, label: 'svg' }] });
  db.push(s.id, 'check', { name: 'claimed_files', detail: '보고서.pdf', attempt: 1, resolved: true });
  db.push(s.id, 'tool_call', { call_id: 'sp1', tool: 'save_pdf', label: '보고서.pdf 저장', args: { source: '보고서.html', to: '보고서.pdf' } });
  db.push(s.id, 'tool_result', { call_id: 'sp1', tool: 'save_pdf', ok: true, summary: 'PDF', pages: 2, bytes: 20480 });
  db.push(s.id, 'tool_call', { call_id: 'aq1', tool: 'ask_user', label: '질문', args: {} });
  db.push(s.id, 'question', { question_id: 'q1', call_id: 'aq1', question: '어느 주? ' + X(2), options: [{ label: '지난주', description: '' }, { label: '이번 주', description: '' }], allow_text: false,
    answer: { choice: 0, text: '', label: '지난주' }, answered_at: '2026-12-26T09:01:00', closed: '' });
  db.push(s.id, 'tool_result', { call_id: 'aq1', tool: 'ask_user', ok: true, summary: '사용자의 답: 지난주' });
  db.push(s.id, 'assistant', { text: '지난주 보고서를 썼습니다.', rid: 'r1', model: 'gemini-3.5-flash' });
  // 옛 서버의 요약에는 models · fallback 이 없다(E 는 깃발 없이 이 값이 있을 때만 그린다) / an older server's summary carries no models or
  // fallback (E has no flag and draws only when these are present)
  db.push(s.id, 'summary', Object.assign({ text: '끝', steps: 4, duration_ms: 12000 }, opts.old ? {}
    : { models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', rounds: 2 }, { id: 'gemini-3.5-flash', label: 'Gemini 3.5 Flash', rounds: 1 }], fallback: true }));
  db.push(s.id, 'status', { state: 'idle' });
  db.past = s.id;
  return db;
}
function sendEv(c, e) { if (e.seq <= c.last) return; c.last = e.seq; c.res.write('id: ' + e.seq + '\ndata: ' + JSON.stringify(e) + '\n\n'); }
function openStream(req, res, db, sid, after) {
  res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache' });
  const c = { sid, res, last: after };
  (db.events[sid] || []).forEach(e => sendEv(c, e));
  res.write(': open\n\n');
  (db.clients[sid] || (db.clients[sid] = [])).push(c);
  req.on('close', () => { db.clients[sid] = (db.clients[sid] || []).filter(x => x !== c); });
}
function readBody(req) {
  return new Promise(resolve => { let s = ''; req.setEncoding('utf8'); req.on('data', ch => { s += ch; }); req.on('end', () => { try { resolve(s ? JSON.parse(s) : {}); } catch (e) { resolve({}); } }); });
}
const light = s => ({ id: s.id, title: s.title, folder: s.folder, status: s.status, updated: s.updated, created: s.created, last_seq: s.last_seq, preview: false, kind: 'agent' });
async function handle(req, res, db) {
  const url = new URL(req.url, db.origin), p = decodeURIComponent(url.pathname), method = req.method, q = Object.fromEntries(url.searchParams);
  const body = method === 'GET' || method === 'HEAD' ? {} : await readBody(req);
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  const js = s => { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(s); };
  if (p === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (p === '/static/adapter.js') return js(adapter);
  if (p === '/static/agentic.js') return js(agentic);
  if (p === '/static/ai_agent.js') return js(aiAgent);
  if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
  if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
  if (p.startsWith('/api/')) db.calls.push({ method, path: p, q, body });
  const f = db.fail[method + ' ' + p];
  if (f) { delete db.fail[method + ' ' + p]; return json(f.body, f.status); }
  if (p === '/api/agents' && method === 'GET') return json({ agents: [card(AGENT)], closed: [], features: db.features });
  if (p === '/api/agents/agt_w1' && method === 'GET') return json({ agent: Object.assign(card(AGENT), { manifest: { name: AGENT.name, description: AGENT.description, buttons: AGENT.buttons, tools: AGENT.tools, folder: 'none' } }) });
  if (p === '/api/agents/agt_w1/chats' && method === 'GET') return json({ sessions: db.chats.agt_w1.map(id => light(db.sess(id))) });
  if (p === '/api/agents/agt_w1/chats' && method === 'POST') return json({ session: db.mk() });
  const sm = /^\/api\/agentic\/sessions\/([^/]+)(\/.*)?$/.exec(p);
  if (sm) {
    const sid = sm[1], tail = sm[2] || '', s = db.sess(sid);
    if (!s) return json({ detail: '세션이 없습니다' }, 404);
    const evs = db.events[sid];
    if (!tail && method === 'GET') return json({ session: s });
    if (tail === '/events') return json({ events: evs.filter(e => e.seq > Number(q.after || 0)).slice(0, Number(q.limit || 500)), last_seq: evs.length });
    if (tail === '/stream') return openStream(req, res, db, sid, Number(q.after || 0));
    if (tail === '/tool-requests') return json({ requests: [] });
    if (tail === '/messages' && method === 'POST') {
      db.msgs.push(Object.assign({ sid }, body));
      if (db.failMsg) { const st = db.failMsg; db.failMsg = 0; return json({ detail: '잠시 뒤 다시 시도하세요' }, st); }
      const thumbs = Array.isArray(body.images) ? body.images.map(x => ({ name: x.name, mime: x.mime, thumb_b64: x.b64 })) : undefined;
      // 서버 D13(app/agentic_runner.start_turn): 직접 입력을 받는 질문이 기다리면(그림 없이) 그 글이 답 → {answered: 질문 id}, user 이벤트 없음
      // Server D13: while a free-text question waits (no images) the text is its answer → {answered: the question id}, no user event
      const lastQ = {};
      evs.filter(e => e.kind === 'question').forEach(e => { lastQ[e.payload.question_id] = e.payload; });
      const waitQ = (s.status === 'running' || s.status === 'waiting') && !thumbs && Object.values(lastQ).find(x => !x.answer && !x.closed && x.allow_text !== false);
      if (waitQ) {
        const v = String(body.text || '').trim().slice(0, 300);
        db.push(sid, 'question', Object.assign({}, waitQ, { answer: { choice: null, text: v, label: v }, answered_at: '2026-12-27T02:35:00' }));
        db.push(sid, 'status', { state: 'running', step: 2, note: '답을 받아 이어서 진행합니다' });
        return json({ queued: false, steered: false, answered: waitQ.question_id, session: s });
      }
      if (!evs.some(e => e.kind === 'user')) s.title = String(body.text || '').slice(0, 40);
      db.push(sid, 'user', Object.assign({ text: body.text }, thumbs ? { images: thumbs } : {}));
      db.push(sid, 'status', { state: 'running', step: 1 });
      return json({ queued: false, steered: false, session: s });
    }
    const qm = /^\/questions\/([^/]+)$/.exec(tail);
    if (qm && method === 'POST') {
      const qid = qm[1], last = evs.filter(e => e.kind === 'question' && e.payload.question_id === qid).pop();
      if (!last) return json({ detail: '질문이 없습니다' }, 404);
      if (last.payload.answer || last.payload.closed) return json({ detail: '이미 답했거나 닫힌 질문입니다' }, 409);
      const hasChoice = typeof body.choice === 'number', text = String(body.text || '').trim();
      if (!hasChoice && !text) return json({ detail: '답이 비어 있습니다' }, 400);
      db.push(sid, 'question', Object.assign({}, last.payload, { answer: { choice: hasChoice ? body.choice : null, text: hasChoice ? '' : text, label: hasChoice ? last.payload.options[body.choice].label : text }, answered_at: '2026-12-27T02:30:00' }));
      db.push(sid, 'status', { state: 'running', step: 2 });
      return json({ session: s });
    }
    return json({ detail: 'no route' }, 404);
  }
  return json({ detail: 'stub' }, 404);
}

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function app(t, opts) {
  opts = opts || {};
  const db = makeDb(opts);
  const server = http.createServer((req, res) => { handle(req, res, db).catch(() => { try { res.writeHead(500); res.end(); } catch (e) { /* 이미 보냄 / already sent */ } }); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  db.origin = 'http://127.0.0.1:' + server.address().port;
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss().catch(() => {}));
  t.after(async () => {
    await page.close();
    db.closeAll();
    server.closeAllConnections();
    await new Promise(r => server.close(r));
    assert.deepEqual(errors, []);
  });
  await page.route(u => u.origin !== db.origin, route => route.abort());
  await page.goto(db.origin + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  return { page, db };
}
async function waitFor(fn, ms) {
  const t0 = Date.now();
  while (Date.now() - t0 < (ms || 15000)) { if (await fn()) return; await sleep(30); }
  throw new Error('timed out waiting');
}
const st = page => page.evaluate(() => window.AI365_aiAgent.state());
const callsTo = (db, method, re) => db.calls.filter(c => c.method === method && re.test(c.path));
const streamOpen = (db, sid) => (db.clients[sid] || []).length > 0;
const toastIs = (page, text) => page.waitForFunction(t => (document.getElementById('toast') || {}).textContent === t, text, W);
const clearToast = page => page.evaluate(() => { const t = document.getElementById('toast'); if (t) t.textContent = ''; });
async function enterAi(page) {
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await page.waitForSelector('#viewAgentPlat.active .ai365-aa');
}
async function openPast(page, db) {
  await page.click('[data-aa-card="agt_w1"]');
  await page.waitForSelector('[data-aa-chat="' + db.past + '"]');
  await page.click('[data-aa-chat="' + db.past + '"]');
  await page.waitForSelector('[data-aa-proct]');
  await waitFor(() => streamOpen(db, db.past));
}
const shot = async (page, name) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => { document.scrollingElement.scrollTop = 0; });
  await page.waitForTimeout(250);
  await page.screenshot({ path: path.join(SHOTS, name) });
};
const pasteFiles = (page, specs) => page.evaluate(([specs, png]) => {
  const dt = new DataTransfer();
  specs.forEach(s => dt.items.add(new File([s.size ? new Uint8Array(s.size) : Uint8Array.from(atob(png), c => c.charCodeAt(0))], s.name, { type: s.type || 'image/png' })));
  const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
  document.getElementById('ai365AaInput').dispatchEvent(ev);
  return ev.defaultPrevented;
}, [specs, PNG]);

/* ── 작업 과정 · 질문 카드 / the work line and the question card ── */
test('the expanded work line shows the to-do list on top, ref_view thumbnails, the save_pdf summary, the check row and the answering model (after a fallback); to-do updates are not counted; the answered question card is restored; markup stays text', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await openPast(page, db);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-proc] .tx').textContent, document.querySelector('[data-aa-proc] .du').textContent]),
    ['그림으로 1번 봄 · PDF 1개 저장 · 질문 1번', '12초']);   // todo_write 는 세지 않는다 / todo_write is not counted
  await page.click('[data-aa-proct]');
  await page.waitForSelector('.ai365-aa-procl [data-aa-todo]');
  const look = await page.evaluate(() => {
    const l = document.querySelector('.ai365-aa-procl');
    return { first: l.firstElementChild.hasAttribute('data-aa-todo'), todo: [l.querySelector('[data-aa-todo] .hd').textContent, [...l.querySelectorAll('[data-aa-todo] li')].map(li => [li.dataset.st, li.querySelector('.tx').textContent])],
      rows: [...l.querySelectorAll('.ai365-aa-prow')].map(r => [r.dataset.tool, r.querySelector('.sm').textContent, r.querySelectorAll('[data-aa-thumbs] img').length]),
      check: [l.querySelector('[data-aa-check] [data-aa-chk]').dataset.aaChk, l.querySelector('[data-aa-check] .tx').textContent],
      model: [l.querySelector('[data-aa-model] .tx').textContent, l.querySelector('[data-aa-model]').title, l.querySelector('[data-aa-model]').classList.contains('fb')],
      q: [document.querySelector('[data-aa-question="q1"]').dataset.state, document.querySelector('[data-aa-question="q1"] .qt').textContent, document.querySelector('[data-aa-question="q1"] .res .v').textContent],
      bubble: [...document.querySelectorAll('.ai365-ag-msg.user [data-aa-uimgs] img')].map(i => i.alt), xss: window.__xss };
  });
  assert.deepEqual(look, {
    first: true, todo: ['할 일 목록1 / 3', [['done', '양식 보기'], ['in_progress', '보고서 쓰기 ' + X(1)], ['pending', 'PDF 저장']]],
    rows: [['ref_view', '그림으로 봄 · 1쪽', 1], ['save_pdf', 'PDF 로 저장 · 2쪽 · 20 KB', 0], ['ask_user', '사용자의 답: 지난주', 0]],
    check: ['claimed_files', '끝내기 전 확인: 만들었다고 한 파일이 없어 다시 확인합니다'],
    model: ['답한 모델: Gemini 4 Hydrogen, Gemini 3.5 Flash (다음 모델로 넘어감)', 'Gemini 4 Hydrogen 2라운드 · Gemini 3.5 Flash 1라운드', true],
    q: ['answered', '어느 주? ' + X(2), '지난주'], bubble: ['화면.png'], xss: undefined,
  });
  // 썸네일 줄이 다음 줄과 겹치지 않는다(높이 상한이 있는 세로 목록에서 줄이 줄어들지 않게) / the thumbnail row never overlaps the next row
  assert.ok(await page.evaluate(() => { const r = document.querySelector('.ai365-aa-prow[data-tool="ref_view"]'), n = r.nextElementSibling, img = r.querySelector('img');
    return r.getBoundingClientRect().bottom <= n.getBoundingClientRect().top + 1 && img.getBoundingClientRect().bottom <= r.getBoundingClientRect().bottom + 1 && img.getBoundingClientRect().height >= 90; }));
  await shot(page, 'aa6_work_line.png');
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => (document.querySelector('.ai365-aa-procl [data-aa-model] .tx') || {}).textContent === 'Answered by: Gemini 4 Hydrogen, Gemini 3.5 Flash (fell back to the next model)', null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-proc] .tx').textContent, document.querySelector('[data-aa-todo] .hd').textContent,
    document.querySelector('.ai365-aa-prow[data-tool="ref_view"] .sm').textContent, document.querySelector('[data-aa-question="q1"] .hd').textContent]),
  ['Viewed as images: 1 · PDFs saved: 1 · Questions: 1', 'Task list1 / 3', 'Viewed as images · 1 page', 'The agent asks09:01']);
});

test('a waiting question in an agent chat: the card is open with its options, the status line says "waiting for your answer", a choice posts {choice}, own text posts {text}, a 409 reloads, and a reload restores the chat with its answered cards', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await openPast(page, db);
  const sid = db.past;
  db.push(sid, 'user', { text: '이번 주 보고도 써 줘' });
  db.push(sid, 'status', { state: 'running', step: 1 });
  db.push(sid, 'question', { question_id: 'q2', call_id: 'aq2', question: '양식은? ' + X(3), options: [{ label: '대표님용 ' + X(4), description: '표 3개' }, { label: '팀 공유용', description: '' }], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push(sid, 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('[data-aa-question="q2"][data-state="pending"]');
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-aa-question="q2"]'); return [c.querySelector('.qt').textContent, [...c.querySelectorAll('[data-q-opt] .l')].map(x => x.textContent), !!c.querySelector('[data-q-in]'), document.querySelector('.ai365-ag-status .tx').textContent, window.__xss]; }),
    ['양식은? ' + X(3), ['대표님용 ' + X(4), '팀 공유용'], true, '답을 기다리는 중', undefined]);
  assert.equal((await st(page)).questions, 1);
  await shot(page, 'aa6_question.png');
  await page.click('[data-aa-question="q2"] [data-q-opt="1"]');
  await page.waitForSelector('[data-aa-question="q2"][data-state="answered"]');
  assert.deepEqual(callsTo(db, 'POST', /\/questions\/q2$/).map(c => c.body), [{ acting_user_id: '', choice: 1 }]);
  assert.equal(await page.$eval('[data-aa-question="q2"] .res .v', e => e.textContent), '팀 공유용');
  // 직접 입력 / own text
  db.push(sid, 'question', { question_id: 'q3', call_id: 'aq3', question: '제목은?', options: [], allow_text: true, answer: null, answered_at: '', closed: '' });
  await page.waitForSelector('[data-aa-question="q3"] [data-q-in]');
  await page.fill('[data-aa-question="q3"] [data-q-in]', '넷째 주 보고');
  await page.press('[data-aa-question="q3"] [data-q-in]', 'Enter');
  await page.waitForSelector('[data-aa-question="q3"][data-state="answered"]');
  assert.deepEqual(callsTo(db, 'POST', /\/questions\/q3$/).map(c => c.body), [{ acting_user_id: '', text: '넷째 주 보고' }]);
  // 409: 그 답 이벤트는 아직 안 왔다 → 다시 불러와 답한 모양 / a 409 while the answered event has not arrived → reloaded into the answered card
  db.push(sid, 'question', { question_id: 'q4', call_id: 'aq4', question: '보낼까요?', options: [{ label: '예', description: '' }, { label: '아니오', description: '' }], allow_text: false, answer: null, answered_at: '', closed: '' });
  await page.waitForSelector('[data-aa-question="q4"] [data-q-opt="0"]');
  db.store(sid, 'question', { question_id: 'q4', call_id: 'aq4', question: '보낼까요?', options: [{ label: '예', description: '' }, { label: '아니오', description: '' }], allow_text: false,
    answer: { choice: 1, text: '', label: '아니오' }, answered_at: '2026-12-27T02:40:00', closed: '' });
  await page.click('[data-aa-question="q4"] [data-q-opt="0"]');
  await page.waitForFunction(() => document.querySelector('[data-aa-question="q4"]').dataset.state === 'answered', null, W);
  assert.equal(await page.$eval('[data-aa-question="q4"] .res .v', e => e.textContent), '아니오');
  // 새로 고침 → 마지막 대화로 돌아와 답한 카드 그대로 / a reload → back to the last chat with the answered cards
  await page.reload();
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await enterAi(page);
  await page.waitForSelector('[data-aa-question="q4"][data-state="answered"]');
  assert.deepEqual(await page.$$eval('[data-aa-question]', cs => cs.map(c => [c.dataset.aaQuestion, c.dataset.state])), [['q1', 'answered'], ['q2', 'answered'], ['q3', 'answered'], ['q4', 'answered']]);
});

/* ── 6차 마무리: 입력줄로 답하기 · 서버 글 / phase 6 wrap-up: answering from the composer, server text ── */
test('answering from the composer in an agent chat: the hint while a free-text question waits, {answered} leaves no bubble, the card locks and the box clears; the stand-in answer and a still-busy error show as sent in Korean and translated in English', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await openPast(page, db);
  const sid = db.past, HINT = '질문에 답을 입력하세요', STEER = '실행 중에도 보낼 수 있습니다. 다음 단계 사이에 끼워 넣습니다';
  db.push(sid, 'user', { text: '이번 주 보고도 써 줘' });
  db.push(sid, 'status', { state: 'running', step: 1 });
  db.push(sid, 'question', { question_id: 'q5', call_id: 'aq5', question: '제목은?', options: [{ label: '넷째 주', description: '' }], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push(sid, 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('[data-aa-question="q5"][data-state="pending"]');
  await page.waitForFunction(h => document.getElementById('ai365AaInput').placeholder === h, HINT, W);
  await clearToast(page);
  await page.fill('#ai365AaInput', '12월 넷째 주 보고');
  await page.press('#ai365AaInput', 'Enter');
  await page.waitForSelector('[data-aa-question="q5"][data-state="answered"]');
  assert.deepEqual(db.msgs.map(m => [m.text, m.mode]), [['12월 넷째 주 보고', 'steer']]);
  assert.deepEqual(await page.evaluate(() => ({ input: document.getElementById('ai365AaInput').value, ans: document.querySelector('[data-aa-question="q5"] .res .v').textContent,
    bubbles: [...document.querySelectorAll('.ai365-ag-msg.user, .ai365-ag-msg.pend')].filter(e => e.textContent.indexOf('12월 넷째 주') >= 0).length,
    toast: (document.getElementById('toast') || {}).textContent || '' })), { input: '', ans: '12월 넷째 주 보고', bubbles: 0, toast: '' });
  await page.waitForFunction(h => document.getElementById('ai365AaInput').placeholder === h, STEER, W);
  // 서버가 모델 대신 낸 답 · 계속 혼잡 오류 / the server's stand-in answer and a still-busy error
  const STAND_IN = '모델이 답 글 없이 멈췄습니다(도구 2회 실행). 실제로 된 일은 위 실행 기록에서 확인해 주세요.', BUSY = '모델이 계속 혼잡합니다. 잠시 뒤 다시 시도하세요';
  db.push(sid, 'assistant', { text: STAND_IN, rid: 'rz' });
  db.push(sid, 'summary', { text: '끝', steps: 2, duration_ms: 3000 });
  db.push(sid, 'status', { state: 'idle' });
  db.push(sid, 'user', { text: '한 번 더' });
  db.push(sid, 'status', { state: 'running', step: 1 });
  db.push(sid, 'error', { message: BUSY, retryable: true });
  db.push(sid, 'status', { state: 'error', note: '모델이 응답하지 못했습니다', retryable: true });
  await page.waitForSelector('.ai365-ag-err');
  const look = () => page.evaluate(() => ({ answer: [...document.querySelectorAll('.ai365-ag-msg.agent')].map(e => e.textContent).filter(x => /멈췄습니다|stopped without/.test(x)),
    err: [...document.querySelectorAll('.ai365-ag-err .tx')].pop().textContent, mark: [...document.querySelectorAll('.ai365-ag-mark.error')].pop().textContent }));
  assert.deepEqual(await look(), { answer: [STAND_IN], err: BUSY, mark: '오류로 멈췄습니다 · 모델이 응답하지 못했습니다' });
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-err .tx')].pop().textContent === 'The model is still busy. Try again in a moment', null, W);
  assert.deepEqual(await look(), { answer: ['The model stopped without writing an answer (2 tool runs). Check what was actually done in the run record above.'],
    err: 'The model is still busy. Try again in a moment', mark: 'Stopped by an error · The model did not respond' });
  // EN 의 안내 / the English hint
  db.push(sid, 'user', { text: '하나 더' });
  db.push(sid, 'status', { state: 'running', step: 1 });
  db.push(sid, 'question', { question_id: 'q6', call_id: 'aq6', question: '언제까지?', options: [], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push(sid, 'status', { state: 'waiting', step: 1 });
  await page.waitForFunction(() => document.getElementById('ai365AaInput').placeholder === 'Type your answer to the question', null, W);
});

/* ── 그림 붙이기 / attaching images ── */
test('images in an agent chat: paste, drop and [+] add chips with the 4-image and 4 MB limits, a failed send keeps them, a send puts them in the body once and clears the chips, the bubble shows the thumbnails; English labels', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.click('[data-aa-card="agt_w1"]');
  await page.waitForSelector('[data-aa-intro]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa="attach"]').hidden, document.querySelector('[data-aa="attach"]').getAttribute('aria-label')]), [false, '그림 붙이기']);
  assert.equal(await pasteFiles(page, [{ name: 'a.png' }, { name: 'b.png' }]), true);
  await page.waitForFunction(() => window.AI365_aiAgent.state().images === 2, null, W);
  // 대화 칸에 놓기(표시가 켜졌다 꺼진다) / a drop on the conversation (the highlight turns on, then off)
  const dr = await page.evaluate(([png]) => {
    const dt = new DataTransfer();
    ['c.webp', 'd.gif', 'e.png'].forEach((n, i) => dt.items.add(new File([Uint8Array.from(atob(png), c => c.charCodeAt(0))], n, { type: ['image/webp', 'image/gif', 'image/png'][i] })));
    const el = document.querySelector('.ai365-aa-tx');
    el.dispatchEvent(new DragEvent('dragenter', { dataTransfer: dt, bubbles: true, cancelable: true }));
    const lit = document.querySelector('.ai365-aa-comp').classList.contains('drop');
    const drop = new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true });
    el.dispatchEvent(drop);
    return [lit, drop.defaultPrevented, document.querySelector('.ai365-aa-comp').classList.contains('drop')];
  }, [PNG]);
  assert.deepEqual(dr, [true, true, false]);
  await toastIs(page, '그림은 4장까지 붙일 수 있습니다');
  assert.deepEqual(await page.$$eval('[data-aa="imgs"] .nm b', bs => bs.map(b => b.textContent)), ['a.png', 'b.png', 'c.webp', 'd.gif']);
  await page.click('[data-aa="imgs"] .ai365-ag-img:nth-child(4) [data-imgx]');
  await clearToast(page);
  await pasteFiles(page, [{ name: 'huge.png', size: 4 * 1024 * 1024 + 1 }]);
  await toastIs(page, '4MB 를 넘는 그림은 붙일 수 없습니다: huge.png');
  const [fc] = await Promise.all([page.waitForEvent('filechooser'), page.click('[data-aa="attach"]')]);
  await fc.setFiles([{ name: 'f.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(PNG, 'base64') }]);
  await page.waitForFunction(() => window.AI365_aiAgent.state().images === 4, null, W);
  assert.equal(await page.$eval('#ai365AaInput', e => e.placeholder), '그림과 함께 보낼 내용을 적어 주세요');
  await shot(page, 'aa6_image_chips.png');
  // 실패(500) = 칩과 글이 남는다 / a failure (500) keeps the chips and the text
  db.failMsg = 500;
  await page.fill('#ai365AaInput', '이 화면 정리해 줘');
  await page.press('#ai365AaInput', 'Enter');
  await waitFor(() => db.msgs.length === 1);
  await page.waitForFunction(() => document.getElementById('ai365AaInput').value === '이 화면 정리해 줘' && window.AI365_aiAgent.state().images === 4, null, W);
  await page.press('#ai365AaInput', 'Enter');
  await waitFor(() => db.msgs.length === 2);
  await page.waitForFunction(() => window.AI365_aiAgent.state().images === 0 && document.querySelector('[data-aa="imgs"]').hidden, null, W);
  assert.deepEqual(db.msgs.map(m => [m.text, (m.images || []).map(x => x.name)]), [['이 화면 정리해 줘', ['a.png', 'b.png', 'c.webp', 'f.jpg']], ['이 화면 정리해 줘', ['a.png', 'b.png', 'c.webp', 'f.jpg']]]);
  assert.ok(db.msgs[1].images.every(x => x.b64 === PNG && /^image\//.test(x.mime)));
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-msg.user [data-aa-uimgs] img').length === 4, null, W);
  await pasteFiles(page, [{ name: 'g.png' }]);
  await page.waitForFunction(() => window.AI365_aiAgent.state().images === 1, null, W);
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.querySelector('[data-aa="attach"]').getAttribute('aria-label') === 'Attach images', null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-imgx]').getAttribute('aria-label'), document.querySelector('[data-aa="imgs"]').getAttribute('aria-label')]), ['Remove image: g.png', 'Attached images']);
});

/* ── 깃발 없는 서버 / a flagless server ── */
test('without the phase-6 flags the agent chat shows none of the new pieces: no [+], the question card stays hidden and the status line keeps its wording, no to-do, check or model rows, the server summaries and no thumbnails', async (t) => {
  const { page, db } = await app(t, { old: true });
  await enterAi(page);
  await openPast(page, db);
  await page.click('[data-aa-proct]');
  await page.waitForSelector('.ai365-aa-procl');
  db.push(db.past, 'user', { text: '하나 더' });
  db.push(db.past, 'status', { state: 'running', step: 1 });
  db.push(db.past, 'question', { question_id: 'qx', call_id: 'aqx', question: '보이면 안 됨', options: [{ label: '예', description: '' }], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push(db.past, 'status', { state: 'waiting', step: 1 });
  await page.waitForFunction(() => (document.querySelector('.ai365-ag-status .tx') || {}).textContent === '승인을 기다리는 중', null, W);
  assert.deepEqual(await page.evaluate(() => ({
    attach: document.querySelector('[data-aa="attach"]').hidden, q: [...document.querySelectorAll('[data-aa-question]')].filter(e => !e.hidden).length,
    todo: document.querySelectorAll('[data-aa-todo]').length, notes: document.querySelectorAll('.ai365-aa-pnote').length, thumbs: document.querySelectorAll('[data-aa-thumbs], [data-aa-uimgs]').length,
    rows: [...document.querySelectorAll('.ai365-aa-prow')].map(r => [r.dataset.tool, r.querySelector('.sm').textContent]),
  })), { attach: true, q: 0, todo: 0, notes: 0, thumbs: 0, rows: [['todo_write', ''], ['ref_view', '(서버 요약)'], ['save_pdf', 'PDF'], ['ask_user', '사용자의 답: 지난주']] });
  assert.equal(await pasteFiles(page, [{ name: 'x.png' }]), false);
  assert.equal((await st(page)).images, 0);
});
