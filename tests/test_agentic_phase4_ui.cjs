// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test --test-concurrency=1 tests/test_agentic_phase4_ui.cjs
// Agentic 모드 4차(2026-12-22, 계약 4 의 F 몫 + 검토 후속, static/agentic.js + 관리 센터 Agentic 카드): 흘러나오는 답(이어 붙이기 · 한 프레임에
// 한 번 · reset · 끊기면 내려놓고 다시 붙은 snapshot 으로 되살리기 · 빈 snapshot · 같은 rid 의 assistant 로 바꾸기 · 늦은 조각 버림 · 스크롤 ·
// 턴 끝 정리 · 설정보다 먼저 연 세션), [다시 시도](마지막 턴 · 내장 명령은 턴을 열지 않음 · 줄을 다시 그리지 않음 · 누르면 바로 비활성 · retry_of
// 구분 줄과 그 ⟲ · 422), 생각 깊이(실제 서버의 efforts · PATCH · 응답 역순), 승인 미리보기(빈 diff 포함), 오류 문구와 언어 전환, 재접속 표시 ·
// 지워진 세션, 다시 붙으면 깃발 다시 읽기, 허용 규칙(초점 되돌리기 포함), 중단 사유 EN, 관리 카드 redacted · 동시 실행 칸, 깃발 없는 서버.
// 셸은 테스트마다 진짜 HTTP 스텁(127.0.0.1 임의 포트)에 올린다: SSE 연결이 실서버처럼 열린 채 이벤트를 만든 순서대로(라운드의 delta → 그
// assistant) 흘리고, 붙을 때 재생 뒤 흘리는 중인 라운드가 있으면 글이 없어도 snapshot 을 보낸다. 바깥 주소만 page.route 로 막는다.
// "아무 일도 없었다"는 단언 앞에는 양성 표지(context 이벤트의 % 표시)를 보내 그 앞의 것이 다 처리됐음을 먼저 확인한다.
// 관리 카드 테스트는 종전처럼 page.route 스텁이다. 앱 서버 · DB · LLM 없음. 캡처는 AI365_SHOTS 폴더(있을 때만).
// Run with Playwright on NODE_PATH: node --test --test-concurrency=1 tests/test_agentic_phase4_ui.cjs
// Agentic mode phase 4 (2026-12-22, the F part of contract 4 plus the review follow-up; static/agentic.js and the Admin Center Agentic
// card): the answer streaming in (append, one paint per frame, reset, put down on a drop and brought back by the reattach snapshot, an
// empty snapshot, replacement by the same-rid assistant event, late pieces ignored, scrolling, cleanup at the end of a turn, a session
// opened before the settings), [Retry] (last turn, built-in commands open no turn, the line is never redrawn, disabled at once, the
// retry_of divider and its restore button, 422), effort (the real server's efforts, PATCH, out-of-order answers), the approval preview
// (an empty diff too), error wording across a language switch, the reconnecting note and a deleted session, flags re-read on a reattach,
// allow rules (focus return included), stop reasons in English, the card's redacted lines and concurrency fields, and a flagless server.
// The shell runs on a real HTTP stub per test (127.0.0.1, any port): the SSE connection stays open like the real server and sends events
// in the order they are made (a round's deltas, then its assistant event); on attach, after the replay, a round in progress gets a
// snapshot even without text. Only foreign addresses are blocked through page.route. Every "nothing happened" assertion first sends a
// positive marker (a context event's percentage) and waits for it, so everything sent before it was handled. The card tests keep the
// page.route stub. No app server, DB or LLM. Screenshots go to AI365_SHOTS when set.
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
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script><script src="/static/agentic.js"></script></body>');
const ADMIN_HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>');
const ADMIN_ORIGIN = 'http://ag4.test';
const SHOTS = process.env.AI365_SHOTS || '';

const DESK = 'C:\\Users\\demo\\Desktop', PA = DESK + '\\proj-a';
// 계약 4 E: 서버 agentic_store.MODELS 의 모양. 실제 서버는 세 모델 모두 low · medium · high 를 받는다(2026-12-26 3.5 Flash 확인).
// 이 스텁은 '생각 깊이를 받지 않는 모델에서는 select 를 숨긴다'를 시험하려고 3.5 Flash 만 빈 목록으로 둔다
// Contract 4 E: the shape of the server's agentic_store.MODELS. The real server accepts low, medium and high on all three models
// (3.5 Flash confirmed on 2026-12-26); this stub keeps 3.5 Flash empty to exercise hiding the select on a model with no efforts
const MODELS = [
  { id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', efforts: ['low', 'medium', 'high'] },
  { id: 'gemini-3.5-flash', label: 'Gemini 3.5 Flash', efforts: [] },
  { id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash-Lite', efforts: ['low', 'medium', 'high'] },
];
const FEATURES = { stream: true, retry: true, effort: true, preview: true, rules: true };
const BUILTIN = ['model', 'help', 'compact', 'cost'];   // 스텁이 아는 내장 명령 / built-in commands the stub knows
// 마크업이 든 서버 글(이스케이프 확인용) / server strings carrying markup (for the escaping checks)
const X = n => '<img src=x onerror="window.__xss=' + n + '">';
// 20줄 편집 미리보기(12줄을 넘어 접힌다) · 6줄 새 파일 · 결정된 미리보기 / a 20-line edit preview (folds past 12), a 6-line new file, a decided one
const LONG_DIFF = ['--- a/src/app.js', '+++ b/src/app.js', '@@ -1,9 +1,9 @@']
  .concat([1, 2, 3, 4, 5, 6, 7].map(i => '-const v' + i + ' = ' + i + ';')).concat(['-const tag = "old";'])
  .concat([1, 2, 3, 4, 5, 6, 7].map(i => '+const v' + i + ' = ' + (i * 10) + ';')).concat(['+const tag = \'' + X(5) + '\';'])
  .concat([' export default v1;']).join('\n') + '\n';
const NEW_DIFF = '--- /dev/null\n+++ b/docs/notes.md\n@@ -0,0 +1,3 @@\n+# 메모\n+\n+첫 줄\n';
const OLD_DIFF = '--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-teh\n+the\n';

function sess(o) {
  return Object.assign({ owner: '', title: '', folder: PA, extra_folders: [], model: 'gemini-4-hydrogen', effort: 'auto', perm_mode: 'auto', status: 'idle',
    context_pct: 0, rules: [], steps: 0, last_seq: 0, created: '2026-12-22T09:00:00', updated: '2026-12-22T09:00:00',
    connectors: [], notify: false, seen_seq: 0, prev_perm: '', hooks_trust: '', compact_seq: 0 }, o);
}
const light = s => ({ id: s.id, title: s.title, folder: s.folder, model: s.model, perm_mode: s.perm_mode, status: s.status, updated: s.updated, created: s.created,
  steps: s.steps, notify: s.notify, seen_seq: s.seen_seq, last_seq: s.last_seq });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const effortsOf = id => ((MODELS.find(m => m.id === id) || {}).efforts) || [];

// opts.flags === false: 깃발(features) 없는 옛 서버(다른 새 데이터는 그대로 준다) · opts.delaySettings: 설정 응답을 늦춘다(ms)
// opts.flags === false: an older server without feature flags (it still sends the other new data); opts.delaySettings: delay the settings answer (ms)
function makeDb(opts) {
  opts = opts || {};
  let clock = 0;
  const db = {
    host: 'DEMO-PC', n: 0, pct: 40, calls: [], steered: [], flags: opts.flags !== false, delaySettings: opts.delaySettings || 0,
    clients: {}, cur: {}, turn: {}, streams: [], fail: {}, noRetry: {}, deleted: {}, delayRetry: 0, delayRules: 0, patchDelay: null, lateSent: 0,
    cps: { ag_e1: [] },
    now: () => { clock += 1; return '2026-12-22T15:' + String(10 + Math.floor(clock / 60)).padStart(2, '0') + ':' + String(clock % 60).padStart(2, '0'); },
    settings: { allowed_folders: [DESK], default_perm: 'auto', default_model: 'gemini-4-hydrogen', deny_commands: [], notify_default: false, commands: [], skills: [], hooks: [],
      budgets: { max_steps: 200, max_minutes: 120, max_sessions: 3, max_sessions_total: 12, bash_timeout_sec: 120, max_output_chars: 20000, compact_pct: 80, max_subagents: 3, subagent_max_steps: 60 } },
    sessions: [
      sess({ id: 'ag_s1', title: '스트림 확인', updated: '2026-12-22T14:50:00' }),
      sess({ id: 'ag_e1', title: '오류 난 작업', status: 'error', updated: '2026-12-22T14:40:00' }),
      sess({ id: 'ag_t1', title: '중단한 작업', status: 'stopped', updated: '2026-12-22T14:30:00' }),
      sess({ id: 'ag_v1', title: '미리보기', status: 'waiting', perm_mode: 'ask', updated: '2026-12-22T14:20:00' }),
      sess({ id: 'ag_r1', title: '규칙 있는 세션', updated: '2026-12-22T14:10:00', rules: [
        { id: 'r1', tool: 'bash', label: 'python …' }, { id: 'r2', tool: 'mcp_tool', label: '사내 위키 검색' }, { id: 'r3', tool: 'bash', label: X(6) + ' …' }] }),
    ],
    events: { ag_s1: [], ag_e1: [], ag_t1: [], ag_v1: [], ag_r1: [] },
  };
  db.sess = sid => db.sessions.find(x => x.id === sid);
  db.snap = sid => JSON.parse(JSON.stringify(db.sess(sid)));
  // 이벤트 = DB 에 쓰고 열린 연결에 바로 흘린다(만든 순서 그대로) / an event is stored and sent to the open connections at once (in the order made)
  db.push = (sid, kind, payload, ts) => {
    const evs = db.events[sid], ev = { seq: evs.length + 1, ts: ts || db.now(), kind, payload };
    evs.push(ev);
    const s = db.sess(sid);
    if (s) s.last_seq = evs.length;
    const cur = db.cur[sid];
    if (cur && ((kind === 'assistant' && payload.rid === cur.rid && !payload.task_id) || (kind === 'status' && payload.state !== 'running'))) delete db.cur[sid];
    (db.clients[sid] || []).forEach(c => sendEv(c, ev));
    return ev.seq;
  };
  // 조각 = 흘리는 중인 라운드의 글을 서버가 기억하고(늦게 붙은 화면의 snapshot) 열린 연결에 흘린다(없으면 잃는다)
  // A piece: the server remembers the round's text (a late screen's snapshot) and sends it to open connections (lost when none)
  db.delta = (sid, list) => list.forEach(p => {
    const cur = db.cur[sid];
    if (p.reset) { if (cur && cur.rid === p.rid) cur.text = ''; } else if (!cur || cur.rid !== p.rid) db.cur[sid] = { rid: p.rid, text: p.text || '' }; else cur.text += p.text || '';
    (db.clients[sid] || []).forEach(c => sendDelta(c, p));
  });
  db.startRound = (sid, rid) => { db.cur[sid] = { rid, text: '' }; };   // 글이 아직 없는 라운드 / a round with no text yet
  db.closeStreams = sid => { (db.clients[sid] || []).forEach(c => { try { c.res.end(); } catch (e) { /* 이미 닫힘 / already closed */ } }); db.clients[sid] = []; };
  db.closeAll = () => Object.keys(db.clients).forEach(db.closeStreams);

  // ag_s1: 스크롤이 생기는 지난 턴 8개 / ag_s1: eight past turns so the transcript scrolls
  const para = n => Array.from({ length: 5 }, (_, i) => '문단 ' + (i + 1) + ': ' + '지난 답의 내용입니다. '.repeat(6) + '(' + n + ')').join('\n\n');
  for (let i = 1; i <= 8; i++) {
    db.push('ag_s1', 'user', { text: '지난 질문 ' + i });
    db.push('ag_s1', 'status', { state: 'running', step: 1 });
    db.push('ag_s1', 'assistant', { text: para(i), rid: 'old' + i });
    db.push('ag_s1', 'summary', { text: '끝', steps: 1, duration_ms: 900, tokens_est: 300 });
    db.push('ag_s1', 'status', { state: 'idle' });
  }
  db.sess('ag_s1').seen_seq = db.sess('ag_s1').last_seq;

  // ag_e1: 오류로 끝난 턴 둘(앞 턴의 오류에는 버튼이 없어야 한다) / ag_e1: two turns ending in errors (the earlier one gets no button)
  db.push('ag_e1', 'user', { text: '빌드를 고쳐 줘' });
  db.push('ag_e1', 'status', { state: 'running', step: 1 });
  db.push('ag_e1', 'error', { message: '앞 턴의 오류', retryable: true });
  db.push('ag_e1', 'status', { state: 'error' });
  db.push('ag_e1', 'user', { text: '테스트를 고쳐 줘' });
  db.push('ag_e1', 'status', { state: 'running', step: 1 });
  db.push('ag_e1', 'error', { message: 'Gemini 호출이 계속 실패했습니다 ' + X(7), retryable: true });
  db.push('ag_e1', 'status', { state: 'error' });
  db.sess('ag_e1').seen_seq = db.sess('ag_e1').last_seq;

  // ag_t1: 서버 재시작으로 중단된 턴(status 에 retryable, note 는 서버의 고정 문구) / ag_t1: a turn stopped by a restart (retryable status, the server's fixed note)
  db.push('ag_t1', 'user', { text: '로그를 정리해 줘' });
  db.push('ag_t1', 'status', { state: 'running', step: 1 });
  db.push('ag_t1', 'status', { state: 'stopped', note: '서버가 다시 시작되어 중단됨', retryable: true });
  db.sess('ag_t1').seen_seq = db.sess('ag_t1').last_seq;

  // ag_v1: 결정된 승인 하나 + 미리보기가 있는 대기 승인 셋(허용 폴더 밖 = 빈 diff) / ag_v1: one decided approval and three pending ones (outside = an empty diff)
  db.push('ag_v1', 'user', { text: 'README 오타를 고쳐 줘' });
  db.push('ag_v1', 'status', { state: 'running', step: 1 });
  db.push('ag_v1', 'tool_call', { call_id: 'c0', tool: 'edit_file', args: { path: 'README.md' }, label: 'README.md 편집', group: 'write' });
  db.push('ag_v1', 'approval', { approval_id: 'a0', call_id: 'c0', tool: 'edit_file', args: { path: 'README.md' }, label: 'README.md 편집', reason: 'ask_mode',
    decision: 'allow', decided_at: '2026-12-22T14:19:30', preview: { diff: OLD_DIFF, added: 1, removed: 1, new_file: false, truncated: false } });
  db.push('ag_v1', 'tool_result', { call_id: 'c0', tool: 'edit_file', ok: true, summary: '1줄 바뀜', detail: '', diff: { path: 'README.md', unified: OLD_DIFF }, duration_ms: 12 });
  db.push('ag_v1', 'assistant', { text: 'README 를 고쳤습니다.', rid: 'rv0' });
  db.push('ag_v1', 'summary', { text: '끝', steps: 1, duration_ms: 900, tokens_est: 300 });
  db.push('ag_v1', 'status', { state: 'idle' });
  db.push('ag_v1', 'user', { text: 'app.js 를 고치고 메모를 써 줘' });
  db.push('ag_v1', 'status', { state: 'running', step: 1 });
  db.push('ag_v1', 'tool_call', { call_id: 'c1', tool: 'edit_file', args: { path: 'src/app.js' }, label: 'src/app.js 편집', group: 'write' });
  db.push('ag_v1', 'approval', { approval_id: 'a1', call_id: 'c1', tool: 'edit_file', args: { path: 'src/app.js' }, label: 'src/app.js 편집', reason: 'ask_mode',
    decision: 'pending', rule: { tool: 'edit_file' }, preview: { diff: LONG_DIFF, added: 8, removed: 8, new_file: false, truncated: false } });
  db.push('ag_v1', 'tool_call', { call_id: 'c2', tool: 'write_file', args: { path: 'docs/notes.md' }, label: 'docs/notes.md 쓰기', group: 'write' });
  db.push('ag_v1', 'approval', { approval_id: 'a2', call_id: 'c2', tool: 'write_file', args: { path: 'docs/notes.md' }, label: 'docs/notes.md 쓰기', reason: 'ask_mode',
    decision: 'pending', preview: { diff: NEW_DIFF, added: 3, removed: 0, new_file: true, truncated: true } });
  db.push('ag_v1', 'tool_call', { call_id: 'c3', tool: 'write_file', args: { path: 'D:\\outside\\x.txt' }, label: 'x.txt 쓰기', group: 'write' });
  db.push('ag_v1', 'approval', { approval_id: 'a3', call_id: 'c3', tool: 'write_file', args: { path: 'D:\\outside\\x.txt' }, label: 'x.txt 쓰기', reason: 'outside',
    decision: 'pending', preview: { diff: '', added: 2, removed: 1, new_file: false, truncated: false } });
  db.push('ag_v1', 'status', { state: 'waiting', step: 2 });
  db.sess('ag_v1').seen_seq = db.sess('ag_v1').last_seq;

  // ag_r1: 지난 턴 하나 / ag_r1: one past turn
  db.push('ag_r1', 'user', { text: '테스트를 돌려 줘' });
  db.push('ag_r1', 'assistant', { text: '모두 통과했습니다.' });
  db.push('ag_r1', 'summary', { text: '끝', steps: 1, duration_ms: 900, tokens_est: 300 });
  db.push('ag_r1', 'status', { state: 'idle' });
  db.sess('ag_r1').seen_seq = db.sess('ag_r1').last_seq;
  return db;
}

function sendEv(c, e) { if (e.seq <= c.last) return; c.last = e.seq; c.res.write('id: ' + e.seq + '\ndata: ' + JSON.stringify(e) + '\n\n'); }
function sendDelta(c, p) { c.res.write('event: delta\ndata: ' + JSON.stringify(p) + '\n\n'); }   // 계약 4 A3: kind = SSE event 이름, id 없음 / kind as the event name, no id
// 실서버 stream 처럼: after 뒤를 재생하고, 흘리는 중인 라운드가 있으면 snapshot 한 번(글이 없어도), 그다음 열린 채 라이브로
// Like the real stream: replay after `after`, one snapshot while a round is in progress (even without text), then stay open and live
function openStream(req, res, db, sid, after) {
  db.streams.push({ sid, after });
  res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache' });
  const c = { sid, res, last: after };
  (db.events[sid] || []).forEach(e => sendEv(c, e));
  const cur = db.cur[sid];
  if (cur) sendDelta(c, { rid: cur.rid, text: cur.text, snapshot: true });
  res.write(': open\n\n');
  (db.clients[sid] || (db.clients[sid] = [])).push(c);
  req.on('close', () => { db.clients[sid] = (db.clients[sid] || []).filter(x => x !== c); });
}
function readBody(req) {
  return new Promise(resolve => {
    let s = '';
    req.setEncoding('utf8');
    req.on('data', ch => { s += ch; });
    req.on('end', () => { try { resolve(s ? JSON.parse(s) : null); } catch (e) { resolve(null); } });
  });
}

async function agenticRoute(req, res, db, url, p, body) {
  const method = req.method, q = Object.fromEntries(url.searchParams);
  db.calls.push({ method, path: p, q, body });
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  const rest = p.slice('/api/agentic'.length);
  // 한 번만 쓰는 HTTP 실패(G 확인용): raw = JSON 이 아닌 본문 / one-shot HTTP failures (for G): raw = a non-JSON body
  const f = db.fail[method + ' ' + rest];
  if (f) {
    if (!f.keep) delete db.fail[method + ' ' + rest];   // keep = 계속 실패 / keep = keeps failing
    if (f.raw !== undefined) { res.writeHead(f.status, { 'content-type': f.type || 'text/plain' }); res.end(f.raw); return; }
    return json(f.body, f.status);
  }
  if (rest === '/models') return json({ models: MODELS });   // 옛 서버도 efforts 를 준다고 해 본다(깃발만 다르다) / the older server sends efforts too (only the flag differs)
  if (rest === '/settings') {
    if (db.delaySettings) await sleep(db.delaySettings);
    return json(Object.assign({ settings: db.settings, host: db.host }, db.flags ? { features: FEATURES } : {}));
  }
  if (rest === '/connectors') return json({ connectors: [] });
  if (rest === '/sessions' && method === 'GET') return json({ sessions: db.sessions.filter(s => !db.deleted[s.id]).sort((a, b) => b.updated.localeCompare(a.updated)).map(light) });
  const m = /^\/sessions\/([^/]+)(\/.*)?$/.exec(rest);
  if (!m) return json({ detail: 'no route' }, 404);
  const sid = decodeURIComponent(m[1]), tail = m[2] || '', s = db.sess(sid);
  if (!s || db.deleted[sid]) return json({ detail: '세션이 없습니다' }, 404);
  const evs = db.events[sid] || (db.events[sid] = []);
  const busy = s.status === 'running' || s.status === 'waiting';
  if (!tail && method === 'GET') return json({ session: s, git: { repo: false } });
  if (!tail && method === 'PATCH') {
    if ('effort' in body) {   // 계약 4 E: 그 모델이 받지 않는 값은 422 / contract 4 E: a value the model does not take is a 422
      if (!['auto'].concat(effortsOf(s.model)).includes(body.effort)) return json({ detail: '이 모델은 그 생각 깊이를 받지 않습니다' }, 422);
      s.effort = body.effort;
    }
    if ('model' in body) {   // 새 모델이 지금 effort 를 받지 않으면 auto / auto when the new model does not take the current effort
      s.model = body.model;
      if (s.effort !== 'auto' && !effortsOf(s.model).includes(s.effort)) s.effort = 'auto';
    }
    ['title', 'perm_mode', 'extra_folders', 'connectors', 'notify'].forEach(k => { if (k in body) s[k] = body[k]; });
    s.updated = db.now();
    const snap = db.snap(sid), d = db.patchDelay, wait = d ? Math.max(0, ...Object.keys(body).map(k => d[k] || 0)) : 0;
    if (wait) { db.patchDelay = null; await sleep(wait); db.lateSent += 1; }   // 적용한 뒤 늦게 답한다(응답 역순 재현) / apply, then answer late (out-of-order answers)
    return json({ session: snap });
  }
  if (tail === '/events') {
    const from = Number(q.after || 0), lim = Number(q.limit || 500);
    return json({ events: evs.filter(e => e.seq > from).slice(0, lim), last_seq: evs.length });
  }
  if (tail === '/stream') return openStream(req, res, db, sid, Number(q.after || 0));
  if (tail === '/files') return json({ kind: 'dir', path: q.path || s.folder, entries: [{ name: 'README.md', type: 'file', size: 12 }] });
  if (tail === '/tasks') return json({ tasks: [] });
  if (tail === '/commands') return json({ commands: [] });
  if (tail === '/changes') return json({ repo: false, branch: null, files: [], added: 0, removed: 0, count: 0, truncated: false, last_checkpoint: null });
  if (tail === '/outputs') return json({ outputs: [] });
  if (tail === '/checkpoints' && method === 'GET') return json({ checkpoints: (db.cps[sid] || []).slice().reverse() });
  if (tail === '/seen' && method === 'POST') { s.seen_seq = Math.max(s.seen_seq, Math.min(Number(body.seq) || 0, s.last_seq)); return json({ session: s }); }
  if (tail === '/messages' && method === 'POST') {
    const text = String(body.text || '').trim(), sm = /^\s*\/([a-z0-9_-]+)(?:\s+([\s\S]*))?$/i.exec(text);
    if (sm && BUILTIN.includes(sm[1].toLowerCase())) {   // 내장 명령 = 턴을 열지 않는다(command 만, expanded 없음) / a built-in command opens no turn (command only, no expanded)
      if (busy) return json({ detail: '실행 중에는 명령을 쓸 수 없습니다' }, 409);
      const name = sm[1].toLowerCase(), arg = (sm[2] || '').trim();
      db.push(sid, 'user', { text, command: name });
      if (name === 'model' && arg) { s.model = arg; if (s.effort !== 'auto' && !effortsOf(arg).includes(s.effort)) s.effort = 'auto'; }
      db.push(sid, 'assistant', { text: '`/' + name + '` 명령을 처리했습니다.', command: true });
      s.updated = db.now();
      return json({ command: name, queued: false, steered: false, session: db.snap(sid) });
    }
    if (busy) { db.steered.push(text); return json({ queued: false, steered: true, session: s }); }
    db.push(sid, 'user', { text });
    s.status = 'running'; s.updated = db.now();
    db.push(sid, 'status', { state: 'running', note: '답을 쓰는 중', step: 1 });
    const rid = 'r' + (++db.n) + 'a2b3c4';
    db.turn[sid] = { rid };
    db.startRound(sid, rid);   // 글은 테스트가 delta 로 흘린다 / the test streams the text as deltas
    return json({ queued: false, steered: false, session: db.snap(sid) });
  }
  if (tail === '/stop' && method === 'POST') {
    db.push(sid, 'status', { state: 'stopped', note: '사용자가 중단했습니다', retryable: true });
    s.status = 'stopped'; s.updated = db.now();
    return json({ session: s });
  }
  if (tail === '/retry' && method === 'POST') {   // 계약 4 C(서버 retry_target 처럼 턴을 여는 마지막 user) / contract 4 C (the last turn-opening user, like retry_target)
    if (db.delayRetry) await sleep(db.delayRetry);
    if (busy) return json({ detail: '실행 중입니다' }, 409);
    const opens = e => e.kind === 'user' && !(e.payload.steer || e.payload.dropped || (e.payload.command && !e.payload.expanded));
    const last = evs.filter(opens).pop();
    if (db.noRetry[sid] || !last) return json({ detail: '다시 시도할 요청이 없습니다' }, 422);
    const us = db.push(sid, 'user', { text: last.payload.text, retry_of: last.seq });
    const cp = { id: 'cp_r' + us, seq: us, ref: 'refs/ai365/checkpoints/' + sid + '/' + us, commit: 'c0ffee1', label: '턴 시작 · ' + last.payload.text, files: 3, ts: db.now() };
    (db.cps[sid] || (db.cps[sid] = [])).push(cp);
    db.push(sid, 'checkpoint', { id: cp.id, ref: cp.ref, commit: cp.commit, label: cp.label, files: cp.files, action: 'create', seq: us });
    s.status = 'running'; s.updated = db.now();
    db.push(sid, 'status', { state: 'running', note: '다시 시도하는 중', step: 1 });
    return json({ session: db.snap(sid) });
  }
  const rm = /^\/rules\/([^/]+)$/.exec(tail);
  if (rm && method === 'DELETE') {   // 계약 4 H4
    if (db.delayRules) await sleep(db.delayRules);
    const id = decodeURIComponent(rm[1]), i = s.rules.findIndex(r => r.id === id);
    if (i < 0) return json({ detail: '규칙이 없습니다' }, 404);
    s.rules.splice(i, 1); s.updated = db.now();
    return json({ session: s });
  }
  const am = /^\/approvals\/([^/]+)$/.exec(tail);
  if (am && method === 'POST') {
    const aid = decodeURIComponent(am[1]);
    const last = evs.filter(e => e.kind === 'approval' && e.payload.approval_id === aid).pop();
    if (!last || last.payload.decision !== 'pending') return json({ detail: '이미 결정된 승인입니다' }, 409);
    db.push(sid, 'approval', Object.assign({}, last.payload, { decision: body.decision, decided_at: db.now() }));
    if (body.decision === 'always') s.rules.push({ id: 'r' + (++db.n), tool: last.payload.tool, label: last.payload.tool });
    s.updated = db.now();
    return json({ session: s });
  }
  return json({ detail: 'no route' }, 404);
}

async function handle(req, res, db) {
  const url = new URL(req.url, db.origin), p = decodeURIComponent(url.pathname);
  const body = req.method === 'GET' || req.method === 'HEAD' ? null : await readBody(req);
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  if (p === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (p === '/static/adapter.js') { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(adapter); return; }
  if (p === '/static/agentic.js') { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(agentic); return; }
  if (p.startsWith('/api/agentic/')) return agenticRoute(req, res, db, url, p, body);
  if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
  if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
  return json({ detail: 'stub' }, 404);
}

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function app(t, last, opts) {
  const db = makeDb(opts);
  const server = http.createServer((req, res) => { handle(req, res, db).catch(() => { try { res.writeHead(500); res.end(); } catch (e) { /* 이미 보냄 / already sent */ } }); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  db.origin = 'http://127.0.0.1:' + server.address().port;
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => {
    await page.close();
    db.closeAll();
    server.closeAllConnections();
    await new Promise(r => server.close(r));
    assert.deepEqual(errors, []);
  });
  // 바깥 주소만 막는다(같은 원점은 가로채지 않아 SSE 가 진짜로 흐른다) / only foreign addresses are blocked (same-origin requests are not intercepted, so SSE really streams)
  await page.route(u => u.origin !== db.origin, route => route.abort());
  await page.goto(db.origin + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  if (last) await page.evaluate(id => localStorage.setItem('ai365_ag_last', id), last);
  return { page, db };
}
async function enter(page, sid) {
  await page.click('#viewHome [data-ca="agentic"]');
  await page.waitForSelector('.ai365-ag-sess[data-id="' + sid + '"].on');
  await page.waitForSelector('.ai365-ag-tx .ai365-ag-status', { state: 'attached' });
}
async function openSess(page, sid) {
  await page.click('.ai365-ag-sess[data-id="' + sid + '"]');
  await page.waitForSelector('.ai365-ag-sess[data-id="' + sid + '"].on');
  await page.waitForFunction(() => !!document.querySelector('.ai365-ag-tx .ai365-ag-status') && !document.querySelector('.ai365-ag-tx > .ai365-ag-hint'));
}
async function waitFor(fn, ms) {
  const t0 = Date.now();
  while (Date.now() - t0 < (ms || 15000)) { if (await fn()) return; await sleep(30); }
  throw new Error('timed out waiting');
}
const callsTo = (db, method, tail) => db.calls.filter(c => c.method === method && c.path.endsWith(tail));
const st = page => page.evaluate(() => window.AI365_agentic.state());
const W = { timeout: 15000 };
const streamOpen = (db, sid) => (db.clients[sid] || []).length > 0;
const liveText = page => page.evaluate(() => ((document.querySelector('[data-ag-live]') || {}).textContent) || '');
// 양성 표지: context 이벤트를 흘리고 화면이 그 % 를 그린 것을 확인한다 → 같은 연결로 그 앞에 보낸 것은 다 처리됐다
// A positive marker: stream a context event and wait until the screen shows its percentage, so everything sent before it on the same connection was handled
async function marker(page, db, sid) {
  const pct = ++db.pct;
  db.push(sid, 'context', { pct });
  await page.waitForFunction(v => (document.querySelector('[data-ag-ctx]') || {}).textContent === v + '%', pct, W);
}
// 목업의 #agentFeature 가 문서를 화면보다 길게 만들어 Playwright 클릭이 html 을 스크롤한다 → 캡처 전에 되돌린다
// The mockup's #agentFeature makes the document taller than the window, so Playwright clicks scroll html; reset it before a capture
const shot = async (page, name) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => { document.scrollingElement.scrollTop = 0; });
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SHOTS, name) });
};
const clearToast = page => page.evaluate(() => { const t = document.getElementById('toast'); if (t) t.textContent = ''; });
const toastIs = (page, text) => page.waitForFunction(t => (document.getElementById('toast') || {}).textContent === t, text, W);
const toEn = async page => { await page.click('#ai365-lang-toggle'); await page.waitForFunction(() => document.querySelector('[data-ag="new"]').textContent === 'New session', null, W); };

/* ── A4 흘러나오는 답 / the answer streaming in ── */
test('the answer streams into one live bubble: batched pieces, reset, a drop puts it down and the reattach snapshot brings it back, scrolling, the same-rid event takes the spot, a late piece is ignored, an empty snapshot waits, idle clears', async (t) => {
  const { page, db } = await app(t, 'ag_s1');
  await enter(page, 'ag_s1');
  await waitFor(() => streamOpen(db, 'ag_s1'));
  assert.deepEqual((await st(page)).features, ['effort', 'preview', 'retry', 'rules', 'stream']);
  await page.fill('#ai365AgInput', '스트림으로 답해 줘');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.turn.ag_s1);
  const rid = db.turn.ag_s1.rid;
  await page.waitForFunction(() => !document.querySelector('.ai365-ag-status').hidden, null, W);

  // 30 조각을 한 번에(굵게 표시가 조각 사이에 걸치고 마크업도 섞인다) / 30 pieces in one burst (bold spans a boundary; markup included)
  const full = '## 요약\n\n첫 문단은 **굵게 쓴 낱말** 을 담고 있습니다. ' + X(1) + '\n\n- 항목 하나\n- 항목 둘\n\n마지막 문단입니다.';
  const pieces = [];
  for (let i = 0; i < 30; i++) pieces.push(full.slice(Math.floor(i * full.length / 30), Math.floor((i + 1) * full.length / 30)));
  assert.equal(pieces.join(''), full);
  db.delta('ag_s1', pieces.map(text => ({ rid, text })));
  await page.waitForFunction(n => { const s = window.AI365_agentic.state(); return !!s.live && s.live.chars === n && !!document.querySelector('[data-ag-live]'); }, full.length, W);
  await marker(page, db, 'ag_s1');   // 그린 뒤의 상태를 본다 / look after the paint
  const live = await page.evaluate(() => {
    const el = document.querySelector('[data-ag-live]'), nx = el.nextElementSibling;
    return { n: document.querySelectorAll('[data-ag-live]').length, rid: el.dataset.agLive, cls: el.className, busy: el.getAttribute('aria-busy'),
      heading: (el.querySelector('.ai365-md-h') || {}).textContent, bold: (el.querySelector('b') || {}).textContent, items: [...el.querySelectorAll('li')].map(x => x.textContent),
      markup: el.textContent.includes('<img src=x onerror='), img: !!el.querySelector('img'), xss: window.__xss === undefined, next: nx ? nx.className : '' };
  });
  assert.deepEqual(live, { n: 1, rid, cls: 'ai365-ag-msg agent live', busy: 'true', heading: '요약', bold: '굵게 쓴 낱말',
    items: ['항목 하나', '항목 둘'], markup: true, img: false, xss: true, next: 'ai365-ag-status running' });
  const paints = (await st(page)).livePaints;
  assert.ok(paints >= 1 && paints < pieces.length, 'painted ' + paints + ' times for ' + pieces.length + ' pieces');   // 한 프레임에 한 번 / once per frame
  await shot(page, 'ag4_1_streaming.png');

  // reset = 그 rid 의 임시 글을 지운다 / reset clears that rid's text
  db.delta('ag_s1', [{ rid, reset: true }]);
  await page.waitForFunction(() => !document.querySelector('[data-ag-live]') && window.AI365_agentic.state().live === null, null, W);
  db.delta('ag_s1', [{ rid, text: '다시 받은 첫 줄' }]);
  await page.waitForFunction(() => (document.querySelector('[data-ag-live]') || {}).textContent === '다시 받은 첫 줄', null, W);

  // 끊기면 내려놓고(확정으로 두지 않는다) 다시 붙으면 서버의 snapshot 이 놓친 조각까지 되살린다 / a drop puts the text down (not final); the reattach snapshot restores it, missed pieces included
  const opened = db.streams.filter(x => x.sid === 'ag_s1').length;
  db.closeStreams('ag_s1');
  await page.waitForFunction(() => !window.AI365_agentic.state().streaming, null, W);
  assert.deepEqual([await page.$('[data-ag-live]'), (await st(page)).live], [null, null]);
  db.delta('ag_s1', [{ rid, text: '과 끊긴 사이에 놓친 둘째 줄' }]);   // 듣는 화면이 없다: 서버만 기억한다 / nobody listens: only the server remembers
  await page.waitForFunction(() => (document.querySelector('[data-ag-live]') || {}).textContent === '다시 받은 첫 줄과 끊긴 사이에 놓친 둘째 줄', null, W);
  assert.equal(db.streams.filter(x => x.sid === 'ag_s1').length, opened + 1);

  // 위로 올려 읽는 중이면 끌어내리지 않고(글이 먼저 늘어난 것을 확인), 바닥에 있으면 따라간다 / a scroll moved up stays (after the text grew); at the bottom it follows
  await page.evaluate(() => { document.querySelector('.ai365-ag-scroll').scrollTop = 0; });
  db.delta('ag_s1', [{ rid, text: '\n\n' + '셋째 문단이 이어집니다. '.repeat(30) }]);
  await page.waitForFunction(() => (((document.querySelector('[data-ag-live]') || {}).textContent) || '').includes('셋째 문단'), null, W);
  assert.equal(await page.evaluate(() => document.querySelector('.ai365-ag-scroll').scrollTop), 0);
  await page.evaluate(() => { const s = document.querySelector('.ai365-ag-scroll'); s.scrollTop = s.scrollHeight; });
  db.delta('ag_s1', [{ rid, text: '\n\n' + '넷째 문단도 이어집니다. '.repeat(30) }]);
  await page.waitForFunction(() => (((document.querySelector('[data-ag-live]') || {}).textContent) || '').includes('넷째 문단'), null, W);
  assert.ok(await page.evaluate(() => { const s = document.querySelector('.ai365-ag-scroll'); return s.scrollHeight - s.scrollTop - s.clientHeight < 4; }));

  // 같은 rid 의 assistant 이벤트 = 같은 자리에서 바뀐다(말풍선 수 그대로) / the same-rid assistant event takes the same spot (bubble count unchanged)
  const pre = await page.evaluate(() => { const el = document.querySelector('[data-ag-live]'); return { idx: [...el.parentNode.children].indexOf(el), agents: document.querySelectorAll('.ai365-ag-msg.agent').length }; });
  const aseq = db.push('ag_s1', 'assistant', { text: '최종 답입니다. **완료**', rid });
  await page.waitForFunction(s => !document.querySelector('[data-ag-live]') && !!document.querySelector('.ai365-ag-msg.agent[data-seq="' + s + '"]'), aseq, W);
  const post = await page.evaluate(s => { const el = document.querySelector('.ai365-ag-msg.agent[data-seq="' + s + '"]'); return { idx: [...el.parentNode.children].indexOf(el), agents: document.querySelectorAll('.ai365-ag-msg.agent').length, text: el.textContent, cls: el.className }; }, aseq);
  assert.deepEqual(post, { idx: pre.idx, agents: pre.agents, text: '최종 답입니다. 완료', cls: 'ai365-ag-msg agent' });
  // 확정된 rid 의 늦은 조각은 버린다(양성 표지가 처리된 뒤에 본다) / a late piece of the finalized rid is ignored (checked after a positive marker)
  db.delta('ag_s1', [{ rid, text: '늦게 온 조각' }]);
  await marker(page, db, 'ag_s1');
  assert.deepEqual([await page.$('[data-ag-live]'), (await st(page)).live], [null, null]);

  // 글이 아직 없는 다음 라운드에 다시 붙으면 빈 snapshot = 그 rid 를 비워 두고 다음 조각을 기다린다 / reattaching during a round with no text: the empty
  // snapshot keeps that rid empty and waits for the next piece
  db.startRound('ag_s1', 'r9next');
  db.closeStreams('ag_s1');
  await page.waitForFunction(() => { const s = window.AI365_agentic.state(); return !!s.live && s.live.rid === 'r9next' && s.live.chars === 0; }, null, W);
  assert.equal(await page.$('[data-ag-live]'), null);
  db.delta('ag_s1', [{ rid: 'r9next', text: '정리 중인 글' }]);
  await page.waitForFunction(() => (document.querySelector('[data-ag-live]') || {}).textContent === '정리 중인 글', null, W);
  // 턴이 끝나면(idle) 남은 임시 글을 걷는다 / the end of the turn (idle) drops what is left
  db.push('ag_s1', 'summary', { text: '끝', steps: 2, duration_ms: 3000, tokens_est: 900 });
  db.push('ag_s1', 'status', { state: 'idle' });
  db.sess('ag_s1').status = 'idle';
  await page.waitForFunction(() => !document.querySelector('[data-ag-live]') && document.querySelector('.ai365-ag-status').hidden, null, W);
  assert.deepEqual([(await st(page)).live, await page.evaluate(() => window.__xss)], [null, undefined]);
});

test('a session opened before the settings answer hears the stream once the flags arrive (the delta listener is always attached)', async (t) => {
  const { page, db } = await app(t, '', { delaySettings: 1500 });
  await page.click('#viewHome [data-ca="agentic"]');
  await page.waitForSelector('.ai365-ag');
  await page.evaluate(() => window.AI365_agentic.open('ag_s1'));
  await waitFor(() => streamOpen(db, 'ag_s1'));
  assert.deepEqual((await st(page)).features, []);   // 붙은 때는 깃발이 아직 없었다 / no flags yet when it attached
  await page.waitForFunction(() => window.AI365_agentic.state().features.includes('stream'), null, W);
  assert.equal(db.streams.filter(x => x.sid === 'ag_s1').length, 1);   // 다시 붙지 않았다 / no reattach
  db.startRound('ag_s1', 'rlate');
  db.delta('ag_s1', [{ rid: 'rlate', text: '설정보다 먼저 연 세션의 답' }]);
  await page.waitForFunction(() => (document.querySelector('[data-ag-live]') || {}).textContent === '설정보다 먼저 연 세션의 답', null, W);
});

/* ── C 다시 시도 / retry ── */
test('[Retry] stays on the last turn\'s error line through a built-in command, goes in and out without redrawing the line, disables at once, and the retried turn\'s divider carries its restore button', async (t) => {
  const { page, db } = await app(t, 'ag_e1');
  await enter(page, 'ag_e1');
  await waitFor(() => streamOpen(db, 'ag_e1'));
  const look = () => page.evaluate(() => ({
    errs: [...document.querySelectorAll('.ai365-ag-err')].map(e => [e.querySelector('.tx').textContent, !!e.querySelector('[data-ag="retry"]')]),
    marks: [...document.querySelectorAll('.ai365-ag-mark.error')].map(e => !!e.querySelector('[data-ag="retry"]')),
    btn: (b => b ? [b.textContent, b.getAttribute('aria-label'), b.disabled, b.tabIndex] : null)(document.querySelector('[data-ag="retry"]')),
    users: [...document.querySelectorAll('.ai365-ag-msg.user')].map(e => e.textContent),
  }));
  assert.deepEqual(await look(), {
    errs: [['앞 턴의 오류', false], ['Gemini 호출이 계속 실패했습니다 ' + X(7), true]], marks: [false, false],
    btn: ['다시 시도', '마지막 요청 다시 시도', false, 0], users: ['빌드를 고쳐 줘', '테스트를 고쳐 줘'],
  });
  assert.equal(await page.evaluate(() => window.__xss), undefined);
  await shot(page, 'ag4_2_retry.png');
  await page.evaluate(() => { window.__errLine = document.querySelector('.ai365-ag-err[data-seq="7"]'); });   // 줄 노드가 끝까지 그대로인지 본다 / watch that the line node stays the same

  // 내장 명령(/model)은 턴을 열지 않는다: 버튼이 그 오류 줄에 남는다 / a built-in command (/model) opens no turn: the button stays on that error line
  await page.fill('#ai365AgInput', '/model gemini-3.5-flash-lite');
  await page.press('#ai365AgInput', 'Enter');
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-msg.agent.cmd')].some(e => e.textContent.includes('/model')), null, W);
  await marker(page, db, 'ag_e1');
  assert.deepEqual(await page.evaluate(() => [!!window.__errLine.querySelector('[data-ag="retry"]'), document.querySelector('.ai365-ag-err[data-seq="7"]') === window.__errLine,
    document.querySelectorAll('[data-ag="retry"]').length]), [true, true, 1]);

  db.delayRetry = 700;
  await page.click('[data-ag="retry"]');
  assert.equal(await page.$eval('[data-ag="retry"]', b => b.disabled), true);   // 누르면 바로 비활성 / disabled at once
  await waitFor(() => callsTo(db, 'POST', '/ag_e1/retry').length === 1);
  assert.deepEqual(callsTo(db, 'POST', '/ag_e1/retry').map(c => c.body), [{ acting_user_id: '' }]);
  // 실행 중엔 [다시 시도]가 없고, 줄은 다시 그리지 않고 버튼 노드만 빠졌다 / no [Retry] while running; only the button node left, the line was not redrawn
  await page.waitForFunction(() => !!document.querySelector('.ai365-ag-mark.retry') && !document.querySelector('[data-ag="retry"]') && !document.querySelector('.ai365-ag-status').hidden, null, W);
  assert.equal(await page.evaluate(() => document.querySelector('.ai365-ag-err[data-seq="7"]') === window.__errLine), true);
  const div = await page.evaluate(() => { const d = document.querySelector('.ai365-ag-mark.retry'); return [d.textContent, d.title, d.dataset.retryOf, document.querySelectorAll('.ai365-ag-msg.user').length]; });
  assert.deepEqual(div, ['다시 시도', '테스트를 고쳐 줘', '5', 3]);   // 같은 글을 두 번 보이지 않는다(말풍선 셋 = 두 요청 + /model) / the text is not shown twice (three bubbles = two requests and /model)
  // 다시 시도한 턴도 실패하면 버튼은 그 턴의 오류 줄로, 구분 줄에는 그 턴의 체크포인트 ⟲ / when the retried turn fails too the button moves to
  // its error line, and the divider carries that turn's checkpoint restore button
  db.push('ag_e1', 'error', { message: '또 실패했습니다', retryable: true });
  db.push('ag_e1', 'status', { state: 'error' });
  db.sess('ag_e1').status = 'error';
  await page.waitForFunction(() => { const b = document.querySelector('[data-ag="retry"]'); return b && b.closest('.ai365-ag-err').querySelector('.tx').textContent === '또 실패했습니다'; }, null, W);
  const cpId = db.cps.ag_e1[0].id;
  await page.waitForFunction(id => !!document.querySelector('.ai365-ag-mark.retry [data-ag-restore="' + id + '"]'), cpId, W);
  assert.deepEqual(await page.evaluate(id => [document.querySelectorAll('[data-ag="retry"]').length, document.querySelector('[data-ag-restore="' + id + '"]').getAttribute('aria-label'),
    document.querySelector('.ai365-ag').classList.contains('busy'), document.querySelector('.ai365-ag-mark.retry').textContent], cpId), [1, '이 시점으로 되돌리기', false, '다시 시도']);
});

test('a stop marker carries [Retry] when its status is retryable; a 422 takes the button away; the server\'s fixed stop note reads in English', async (t) => {
  const { page, db } = await app(t, 'ag_t1');
  await enter(page, 'ag_t1');
  assert.deepEqual(await page.evaluate(() => { const m = document.querySelector('.ai365-ag-mark.stopped'); return [m.textContent, !!m.querySelector('[data-ag="retry"]')]; }),
    ['실행을 중단했습니다 · 서버가 다시 시작되어 중단됨다시 시도', true]);
  db.noRetry.ag_t1 = true;
  await clearToast(page);
  await page.click('[data-ag="retry"]');
  await toastIs(page, '다시 시도할 요청이 없습니다');
  await page.waitForFunction(() => !document.querySelector('[data-ag="retry"]'), null, W);
  assert.equal((await st(page)).retryAt, 0);
  await toEn(page);
  await page.waitForFunction(() => document.querySelector('.ai365-ag-mark.stopped').textContent === 'Run stopped · Stopped by a server restart', null, W);
  await openSess(page, 'ag_v1');   // 승인 대기(실행 중) 세션에는 버튼이 없다 / a waiting (busy) session shows none
  assert.equal(await page.$('[data-ag="retry"]'), null);
});

/* ── E 생각 깊이 / effort ── */
test('the effort select follows the real models\' efforts, PATCHes at once, reverts on failure, hides for 3.5 Flash, ignores an answer that arrives after a newer one, and is not in the new-session dialog', async (t) => {
  const { page, db } = await app(t, 'ag_s1');
  await enter(page, 'ag_s1');
  const eff = () => page.evaluate(() => {
    const s = document.querySelector('[data-ag="effort"]');
    return { hidden: s.hidden, value: s.value, opts: [...s.options].map(o => [o.value, o.textContent]), label: s.getAttribute('aria-label'), afterModel: s.previousElementSibling.hasAttribute('data-ag-model'), disabled: s.disabled };
  });
  const ALL = [['auto', '자동'], ['low', '낮음'], ['medium', '보통'], ['high', '높음']];
  assert.deepEqual(await eff(), { hidden: false, value: 'auto', opts: ALL, label: '생각 깊이', afterModel: true, disabled: false });
  await page.focus('[data-ag-model]');   // Tab 으로 닿는다(모델 다음) / reachable with Tab (after the model)
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('data-ag')), 'effort');
  await page.selectOption('[data-ag="effort"]', 'medium');
  await waitFor(() => callsTo(db, 'PATCH', '/sessions/ag_s1').length === 1);
  assert.deepEqual(callsTo(db, 'PATCH', '/sessions/ag_s1').map(c => c.body), [{ acting_user_id: '', effort: 'medium' }]);
  await page.waitForFunction(() => document.querySelector('[data-ag="effort"]').value === 'medium');
  if (SHOTS) {   // 열린 모습(네이티브 목록은 캡처되지 않아 size 로 펼쳐 찍는다) / the open look (a native list cannot be captured, so size spreads it)
    await page.evaluate(() => { const s = document.querySelector('[data-ag="effort"]'); s.size = s.options.length; s.style.height = 'auto'; s.style.borderRadius = '12px'; s.style.padding = '4px 8px'; s.style.backgroundImage = 'none'; s.focus(); });
    await shot(page, 'ag4_3_effort.png');
    await page.evaluate(() => { const s = document.querySelector('[data-ag="effort"]'); s.removeAttribute('size'); s.removeAttribute('style'); });
  }
  // 실패하면 되돌린다 / a failure reverts
  db.fail['PATCH /sessions/ag_s1'] = { status: 422, body: { detail: '이 모델은 그 생각 깊이를 받지 않습니다' } };
  await clearToast(page);
  await page.selectOption('[data-ag="effort"]', 'high');
  await toastIs(page, '이 모델은 그 생각 깊이를 받지 않습니다');
  await page.waitForFunction(() => document.querySelector('[data-ag="effort"]').value === 'medium');
  // 3.5 Flash = 받는 깊이 없음 → 숨기고 서버는 auto 로 / 3.5 Flash takes no levels → hidden, the server falls back to auto
  await page.selectOption('[data-ag-model]', 'gemini-3.5-flash');
  await page.waitForFunction(() => document.querySelector('[data-ag="effort"]').hidden, null, W);
  assert.equal(db.sess('ag_s1').effort, 'auto');
  await page.selectOption('[data-ag-model]', 'gemini-3.5-flash-lite');
  await page.waitForFunction(() => !document.querySelector('[data-ag="effort"]').hidden, null, W);
  assert.deepEqual(await eff(), { hidden: false, value: 'auto', opts: ALL, label: '생각 깊이', afterModel: true, disabled: false });
  // 응답 역순: 앞 요청(모델)의 응답이 뒤 요청(effort)의 응답보다 늦게 와도 마지막 요청의 값이 남는다 / out of order: the model answer landing after the
  // effort answer does not bring the old effort back
  db.patchDelay = { model: 900 };
  const late = page.waitForResponse(r => r.request().method() === 'PATCH' && (r.request().postData() || '').includes('"model"'), W);
  await page.selectOption('[data-ag-model]', 'gemini-4-hydrogen');
  await page.selectOption('[data-ag="effort"]', 'high');
  await late;   // 늦은(앞 요청의) 응답이 화면에 닿았다 / the late answer (of the earlier request) reached the page
  assert.equal(db.lateSent, 1);
  await marker(page, db, 'ag_s1');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag="effort"]').value, document.querySelector('[data-ag-model]').value]), ['high', 'gemini-4-hydrogen']);
  assert.deepEqual([db.sess('ag_s1').effort, db.sess('ag_s1').model], ['high', 'gemini-4-hydrogen']);
  // 새 세션 대화 상자에는 없다 / not in the new-session dialog
  await page.click('[data-ag="new"]');
  await page.waitForSelector('.ai365-ag-ov[data-ag-ov="new"]');
  assert.deepEqual(await page.$$eval('.ai365-ag-ov select', els => els.map(e => e.dataset.agF)), ['model', 'perm']);
  await page.keyboard.press('Escape');
});

/* ── F 승인 미리보기 / approval preview ── */
test('approval cards show +n −m and the diff, folded past 12 lines; a new file gets its tag; an empty diff (outside) shows the counts only; a decided card keeps one line; markup stays text', async (t) => {
  const { page, db } = await app(t, 'ag_v1');
  await enter(page, 'ag_v1');
  await page.waitForSelector('.ai365-ag-approval[data-aid="a3"] [data-ag-preview]');
  const card = aid => page.evaluate(a => {
    const c = document.querySelector('.ai365-ag-approval[data-aid="' + a + '"]'), pv = c.querySelector('[data-ag-preview]'), b = pv && pv.querySelector('[data-ag-pv]');
    return pv ? { head: pv.querySelector('.ai365-ag-apvh').textContent, diff: !!pv.querySelector('.ai365-ag-diff'), lines: pv.querySelectorAll('.ai365-ag-diff .l').length, btn: b ? [b.textContent, b.getAttribute('aria-expanded')] : null } : null;
  }, aid);
  assert.deepEqual(await card('a1'), { head: '+8 −8', diff: true, lines: 12, btn: ['펼치기 (20줄)', 'false'] });
  assert.deepEqual(await card('a2'), { head: '+3 −0새 파일변경 내용이 길어 앞부분만 보여 줍니다', diff: true, lines: 6, btn: null });
  assert.deepEqual(await card('a3'), { head: '+2 −1', diff: false, lines: 0, btn: null });   // 허용 폴더 밖 = 내용 없이 줄 수만 / outside = counts only
  assert.deepEqual(await card('a0'), { head: '+1 −1', diff: false, lines: 0, btn: null });   // 결정한 뒤 = 한 줄 / once decided = one line
  if (SHOTS) await page.evaluate(() => document.querySelector('.ai365-ag-tool[data-call="c1"]').scrollIntoView({ block: 'start' }));
  await shot(page, 'ag4_4_preview.png');
  await page.click('.ai365-ag-approval[data-aid="a1"] [data-ag-pv]');   // [펼치기] → 20줄, 초점은 그 버튼에 / [Expand] → 20 lines, focus stays
  assert.deepEqual(await card('a1'), { head: '+8 −8', diff: true, lines: 20, btn: ['접기', 'true'] });
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('data-ag-pv')), 'a1');
  const last = await page.$$eval('.ai365-ag-approval[data-aid="a1"] .ai365-ag-diff .l', ls => ls.slice(-2).map(l => [l.className, l.querySelector('span').textContent]));
  assert.deepEqual(last, [['l a', '+const tag = \'' + X(5) + '\';'], ['l', ' export default v1;']]);
  assert.deepEqual([await page.evaluate(() => window.__xss), await page.$$eval('.ai365-ag-approval img', els => els.length)], [undefined, 0]);
  await page.keyboard.press('Enter');   // 키보드로 접기 / fold with the keyboard
  assert.deepEqual(await card('a1'), { head: '+8 −8', diff: true, lines: 12, btn: ['펼치기 (20줄)', 'false'] });
  // '항상 허용' → 카드는 한 줄로, 서버가 만든 규칙이 Environment 에 보인다 / 'Always allow' → one line, and the server's rule shows in Environment
  await page.click('.ai365-ag-approval[data-aid="a1"] [data-ag-dec="always"]');
  await page.waitForSelector('.ai365-ag-approval[data-aid="a1"][data-dec="always"]', W);
  assert.deepEqual(await card('a1'), { head: '+8 −8', diff: false, lines: 0, btn: null });
  await page.waitForSelector('.ai365-ag-env .ai365-ag-rules', W);
  assert.equal(await page.textContent('.ai365-ag-rulesh'), '허용 규칙1');
});

/* ── G 오류 문구 · 재접속 · 지워진 세션 / error wording, reconnecting and a deleted session ── */
test('api errors read as people would say them (no connection, an unknown address, a 5xx without a detail); a server detail stays as it is; English too', async (t) => {
  const { page, db } = await app(t, 'ag_s1');
  await enter(page, 'ag_s1');
  const sendFail = async (failure, expect) => {
    if (failure === 'net') await page.route(u => u.pathname.endsWith('/sessions/ag_s1/messages'), r => r.abort(), { times: 1 });
    else db.fail['POST /sessions/ag_s1/messages'] = failure;
    await clearToast(page);
    await page.fill('#ai365AgInput', '실패해 볼 요청');
    await page.press('#ai365AgInput', 'Enter');
    await toastIs(page, expect);
    assert.equal(await page.inputValue('#ai365AgInput'), '실패해 볼 요청');   // 글은 되돌려 둔다 / the text is put back
  };
  await sendFail('net', '서버에 연결하지 못했습니다. 서버가 켜져 있는지 확인해 주세요.');
  await sendFail({ status: 404, body: { detail: 'Not Found' } }, '서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.');
  await sendFail({ status: 404, raw: '' }, '서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.');
  await sendFail({ status: 500, raw: 'Internal Server Error' }, '서버에서 오류가 났습니다. 잠시 뒤 다시 시도해 주세요.');
  await sendFail({ status: 502, body: {} }, '서버에서 오류가 났습니다. 잠시 뒤 다시 시도해 주세요.');
  await sendFail({ status: 503, body: { detail: '모델이 바빠 지금은 답할 수 없습니다' } }, '모델이 바빠 지금은 답할 수 없습니다');
  await sendFail({ status: 404, body: { detail: '세션이 없습니다' } }, '세션이 없습니다');
  await sendFail({ status: 409, body: {} }, 'HTTP 409');   // 그 밖의 detail 없는 4xx 는 종전 그대로 / other 4xx without a detail stay as before
  await toEn(page);
  await sendFail('net', 'Could not reach the server. Check that the server is running.');
  await sendFail({ status: 404, body: { detail: 'Not Found' } }, 'The server does not know this feature yet. Restart the server and try again.');
  await sendFail({ status: 500, raw: 'oops' }, 'The server ran into an error. Try again in a moment.');
  // 서버 detail 은 사전 키와 우연히 같아도 번역하지 않는다('세션이 없습니다' ≠ 'No sessions yet') / a server detail is never translated, even when it matches a dictionary key
  await sendFail({ status: 404, body: { detail: '세션이 없습니다' } }, '세션이 없습니다');
});

test('a stored error phrase follows a later language switch: it is kept as the Korean key and translated when drawn', async (t) => {
  const { page, db } = await app(t, 'ag_s1');
  await enter(page, 'ag_s1');
  db.fail['GET /sessions/ag_r1/changes'] = { status: 404, body: { detail: 'Not Found' }, keep: true };
  await openSess(page, 'ag_r1');
  const chg = t => page.waitForFunction(x => (document.querySelector('.ai365-ag-changes .ai365-ag-none') || {}).textContent === x, t, W);
  await chg('서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.');
  await page.click('#ai365-lang-toggle');
  await chg('The server does not know this feature yet. Restart the server and try again.');
  await page.click('#ai365-lang-toggle');
  await chg('서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.');
});

test('two drops in a row show reconnecting and a reattach clears it; when the session was deleted elsewhere the third drop stops reattaching and says so, in English too', async (t) => {
  const { page, db } = await app(t, 'ag_r1');
  await enter(page, 'ag_r1');
  await waitFor(() => streamOpen(db, 'ag_r1'));
  assert.deepEqual([await page.$('[data-ag="reconn"]'), await page.$eval('.ai365-ag-status', e => e.hidden)], [null, true]);
  let aborted = 0;
  const down = u => u.pathname.endsWith('/sessions/ag_r1/stream');
  const refuse = route => { aborted += 1; return route.abort(); };
  await page.route(down, refuse);
  db.closeStreams('ag_r1');   // 끊김 1, 다시 붙기는 거절된다(2, 3, …) / drop 1; reattaches are refused (2, 3, ...)
  await page.waitForFunction(() => (document.querySelector('[data-ag="reconn"]') || {}).textContent === '연결이 끊겨 다시 연결하는 중…', null, { timeout: 20000 });
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-status').hidden, document.querySelector('.ai365-ag-status').className,
    window.AI365_agentic.state().reconnFails >= 2]), [false, 'ai365-ag-status reconn', true]);
  await page.unroute(down, refuse);
  await page.waitForFunction(() => !document.querySelector('[data-ag="reconn"]') && document.querySelector('.ai365-ag-status').hidden, null, { timeout: 20000 });
  assert.equal((await st(page)).reconnFails, 0);   // 실서버처럼 열린 채라 0 / open like the real server, so 0
  // 다른 탭에서 지워진 세션 / a session deleted in another tab
  db.deleted.ag_r1 = true;
  aborted = 0;
  await page.route(down, refuse);
  db.closeStreams('ag_r1');
  await page.waitForFunction(() => (document.querySelector('[data-ag="reconn"]') || {}).textContent === '이 세션은 지워졌습니다', null, { timeout: 25000 });
  const n = aborted;
  await page.waitForTimeout(4000);
  assert.deepEqual([aborted, (await st(page)).gone, await page.$eval('.ai365-ag-status', e => e.className), await page.$('.ai365-ag-status .ai365-ag-spin')],
    [n, true, 'ai365-ag-status reconn gone', null]);   // 더는 다시 붙지 않는다 / no more reattaches
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => (document.querySelector('[data-ag="reconn"]') || {}).textContent === 'This session was deleted', null, W);
  await page.unroute(down, refuse);
});

test('after a drop and a reattach the flags are read again: a server that came back with them turns the new UI on without leaving the screen', async (t) => {
  const { page, db } = await app(t, 'ag_e1', { flags: false });
  await enter(page, 'ag_e1');
  await waitFor(() => streamOpen(db, 'ag_e1'));
  await marker(page, db, 'ag_e1');
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('.ai365-ag-tx [data-ag="retry"]').length, document.querySelector('[data-ag="effort"]').hidden,
    window.AI365_agentic.state().features]), [0, true, []]);
  const settingsReads = callsTo(db, 'GET', '/api/agentic/settings').length;
  db.flags = true;   // 서버가 새 코드로 다시 켜졌다 / the server came back on new code
  db.closeStreams('ag_e1');
  await page.waitForSelector('.ai365-ag-err [data-ag="retry"]', W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag="effort"]').hidden, window.AI365_agentic.state().features]),
    [false, ['effort', 'preview', 'retry', 'rules', 'stream']]);
  assert.equal(callsTo(db, 'GET', '/api/agentic/settings').length, settingsReads + 1);
  assert.equal(await page.$eval('.ai365-ag-sess[data-id="ag_e1"]', b => b.classList.contains('on')), true);   // 화면을 떠나지 않았다 / never left the screen
});

/* ── H4 허용 규칙 / allow rules ── */
test('Environment ends with "Allow rules n"; [Cancel] = DELETE, busy at once, focus moves on; a repaint keeps the focus on the same rule; a 404 re-reads; no rules hides the row', async (t) => {
  const { page, db } = await app(t, 'ag_r1');
  await enter(page, 'ag_r1');
  await waitFor(() => streamOpen(db, 'ag_r1'));
  await page.waitForSelector('.ai365-ag-info .ai365-ag-rules', W);
  assert.deepEqual(await page.evaluate(() => { const r = document.querySelector('.ai365-ag-rules'), h = r.querySelector('[data-ag-rules]');
    return [h.textContent, h.getAttribute('aria-expanded'), h.getAttribute('aria-label'), !!r.querySelector('.ai365-ag-rlist'), r.closest('[data-sec]').dataset.sec, r.previousElementSibling.tagName]; }),
  ['허용 규칙3', 'false', '허용 규칙 3', false, 'env', 'DL']);
  await page.click('[data-ag-rules]');
  const rows = () => page.$$eval('.ai365-ag-rule', els => els.map(e => [e.dataset.agRuleRow, e.querySelector('code').textContent, e.querySelector('button').textContent, e.querySelector('button').getAttribute('aria-label')]));
  assert.deepEqual(await rows(), [['r1', 'python …', '취소', '이 규칙 취소: python …'], ['r2', '사내 위키 검색', '취소', '이 규칙 취소: 사내 위키 검색'],
    ['r3', X(6) + ' …', '취소', '이 규칙 취소: ' + X(6) + ' …']]);
  assert.deepEqual([await page.evaluate(() => window.__xss), await page.$$eval('.ai365-ag-rules img', els => els.length), await page.getAttribute('[data-ag-rules]', 'aria-expanded')], [undefined, 0, 'true']);
  await shot(page, 'ag4_5_rules.png');
  // 초점이 r3 의 [취소]에 있을 때 Environment 가 다시 그려져도 같은 버튼으로 / with the focus on r3's [Cancel], a repaint of Environment keeps it there
  await page.focus('[data-ag-rule="r3"]');
  await page.evaluate(() => { document.querySelector('.ai365-ag-rules').__old = true; });
  db.push('ag_r1', 'status', { state: 'running', step: 1 });
  db.push('ag_r1', 'status', { state: 'idle' });   // 턴 끝 → 세션을 다시 읽어 Environment 를 그린다 / turn end → the session is re-read and Environment redrawn
  await page.waitForFunction(() => { const r = document.querySelector('.ai365-ag-rules'); return !!r && !r.__old; }, null, W);
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('data-ag-rule')), 'r3');
  db.delayRules = 600;
  await page.click('[data-ag-rule="r1"]');
  assert.deepEqual(await page.$eval('[data-ag-rule="r1"]', b => [b.disabled, !!b.querySelector('.ai365-ag-spin')]), [true, true]);
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-rule').length === 2, null, W);
  assert.deepEqual(callsTo(db, 'DELETE', '/ag_r1/rules/r1').map(c => c.q), [{ acting_user_id: '' }]);
  assert.deepEqual([await page.textContent('[data-ag-rules]'), await page.evaluate(() => document.activeElement.getAttribute('data-ag-rule'))], ['허용 규칙2', 'r2']);
  // 그새 서버에서 지워진 규칙 → 404 토스트 + 목록 다시 읽기 / a rule removed on the server meanwhile → a 404 toast and a re-read
  db.delayRules = 0;
  db.sess('ag_r1').rules.splice(0, 1);
  await clearToast(page);
  await page.click('[data-ag-rule="r2"]');
  await toastIs(page, '규칙이 없습니다');
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-rule').length === 1, null, W);
  await page.click('[data-ag-rule="r3"]');
  await page.waitForFunction(() => !document.querySelector('.ai365-ag-rules'), null, W);   // 규칙이 없으면 줄을 숨긴다 / no rules hides the row
});

/* ── 깃발 없는 서버 / a server without feature flags ── */
test('on a server without features none of the new UI shows and no new address is called, even when it sends deltas, retryable errors, previews, rule ids and efforts', async (t) => {
  const { page, db } = await app(t, 'ag_e1', { flags: false });
  await enter(page, 'ag_e1');
  await waitFor(() => streamOpen(db, 'ag_e1'));
  const none = () => page.evaluate(() => ({
    live: document.querySelectorAll('[data-ag-live]').length, retry: document.querySelectorAll('.ai365-ag-tx [data-ag="retry"]').length,
    effort: getComputedStyle(document.querySelector('[data-ag="effort"]')).display, preview: document.querySelectorAll('[data-ag-preview]').length,
    rules: document.querySelectorAll('.ai365-ag-rules').length, reconn: document.querySelectorAll('[data-ag="reconn"]').length,
  }));
  const ZERO = { live: 0, retry: 0, effort: 'none', preview: 0, rules: 0, reconn: 0 };
  await marker(page, db, 'ag_e1');
  assert.deepEqual(await none(), ZERO);
  assert.deepEqual(await page.$$eval('.ai365-ag-err', els => els.map(e => e.textContent)), ['앞 턴의 오류', 'Gemini 호출이 계속 실패했습니다 ' + X(7)]);
  assert.deepEqual((await st(page)).features, []);
  await shot(page, 'ag4_7_noflags_error.png');
  await openSess(page, 'ag_v1');
  await page.waitForSelector('.ai365-ag-approval[data-aid="a3"]');
  assert.deepEqual(await none(), ZERO);
  assert.deepEqual(await page.$$eval('.ai365-ag-approval[data-aid="a1"] [data-ag-dec]', bs => bs.map(b => b.dataset.agDec)), ['allow', 'deny', 'always']);
  if (SHOTS) await page.evaluate(() => document.querySelector('.ai365-ag-tool[data-call="c1"]').scrollIntoView({ block: 'start' }));
  await shot(page, 'ag4_7b_noflags_approval.png');
  await openSess(page, 'ag_r1');
  assert.deepEqual(await none(), ZERO);
  await openSess(page, 'ag_s1');
  await waitFor(() => streamOpen(db, 'ag_s1'));
  await page.fill('#ai365AgInput', '스트림으로 답해 줘');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.turn.ag_s1);
  db.delta('ag_s1', [{ rid: db.turn.ag_s1.rid, text: '이 글은 보이면 안 됩니다' }]);
  await marker(page, db, 'ag_s1');   // 조각은 표지보다 먼저 왔다 / the piece came before the marker
  assert.deepEqual(await none(), ZERO);
  assert.deepEqual([(await st(page)).live, (await st(page)).livePaints], [null, 0]);
  assert.deepEqual(db.calls.filter(c => /\/retry$|\/rules\//.test(c.path) || (c.body && 'effort' in c.body)), []);
});

/* ── EN ── */
test('English labels for [Retry], the divider, the effort options, the preview and the allow rules (the [Cancel] name carries its visible text)', async (t) => {
  const { page, db } = await app(t, 'ag_e1');
  await enter(page, 'ag_e1');
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.querySelector('[data-ag="new"]').textContent === 'New session' && (document.querySelector('[data-ag="retry"]') || {}).textContent === 'Retry', null, W);
  assert.equal(await page.getAttribute('[data-ag="retry"]', 'aria-label'), 'Retry the last request');
  await page.click('[data-ag="retry"]');
  await page.waitForFunction(() => (document.querySelector('.ai365-ag-mark.retry') || {}).textContent === 'Retry', null, W);
  assert.deepEqual(await page.evaluate(() => { const s = document.querySelector('[data-ag="effort"]'); return [s.getAttribute('aria-label'), [...s.options].map(o => o.textContent)]; }),
    ['Thinking depth', ['Auto', 'Low', 'Medium', 'High']]);
  await openSess(page, 'ag_v1');
  await page.waitForSelector('.ai365-ag-approval[data-aid="a2"] [data-ag-preview]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-approval[data-aid="a1"] [data-ag-pv]').textContent, document.querySelector('.ai365-ag-approval[data-aid="a2"] .ai365-ag-apvh').textContent,
    document.querySelector('.ai365-ag-approval[data-aid="a1"] [data-ag-preview]').getAttribute('aria-label')]),
  ['Expand (20 lines)', '+3 −0New fileLong diff, showing the beginning only', 'Change preview']);
  await page.click('.ai365-ag-approval[data-aid="a1"] [data-ag-pv]');
  assert.deepEqual(await page.$eval('.ai365-ag-approval[data-aid="a1"] [data-ag-pv]', b => [b.textContent, b.getAttribute('aria-label')]), ['Collapse', 'Collapse the preview']);
  await openSess(page, 'ag_r1');
  await page.waitForSelector('[data-ag-rules]');
  await page.click('[data-ag-rules]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-rules]').textContent, document.querySelector('[data-ag-rules]').getAttribute('aria-label'),
    document.querySelector('[data-ag-rule="r1"]').textContent, document.querySelector('[data-ag-rule="r1"]').getAttribute('aria-label')]),
  ['Allow rules3', 'Allow rules 3', 'Cancel', 'Cancel this rule: python …']);
  await page.click('#ai365-lang-toggle');   // 한국어로 되돌리면 다시 그린다 / back to Korean re-renders
  await page.waitForFunction(() => (document.querySelector('[data-ag-rules]') || {}).textContent === '허용 규칙3', null, W);
});

/* ── 관리 센터 Agentic 카드(H3 · H5) / the Admin Center Agentic card (H3, H5) ── */
const MEMBER = { no: 7, name: '강수아', dept: '인사총무', grade: '사원', empno: 7, email: '' };
const ADMIN_SETTINGS = { allowed_folders: [DESK], default_perm: 'auto', default_model: 'gemini-4-hydrogen', deny_commands: ['rm\\s+-rf', '\\bformat\\b'],
  notify_default: false, commands: [], skills: [], hooks: [{ event: 'pre_tool', matcher: 'bash', command: 'python hooks/check.py', timeout_sec: 30 }],
  budgets: { max_steps: 200, max_minutes: 120, max_sessions: 3, max_sessions_total: 12, bash_timeout_sec: 120, max_output_chars: 20000, compact_pct: 80, max_subagents: 3, subagent_max_steps: 60 } };
// opts.old: max_sessions_total 이 없는 옛 서버 · opts.redactAll: 슈퍼에게도 redacted(있어서는 안 되는 경우의 방어 확인)
// opts.old: an older server without max_sessions_total; opts.redactAll: redacted even for the super admin (checks the guard for a case that must not happen)
async function adminApp(t, opts) {
  opts = opts || {};
  const base = JSON.parse(JSON.stringify(ADMIN_SETTINGS));
  if (opts.old) delete base.budgets.max_sessions_total;
  const srv = { settings: base, puts: [], gets: [] };
  const page = await browser.newPage({ viewport: { width: 1440, height: opts.tall ? 1500 : 1000 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), p = decodeURIComponent(url.pathname), method = req.method();
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (url.origin !== ADMIN_ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: ADMIN_HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: adapter });
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [MEMBER], teams: [] });
    if (p === '/api/access/effective/7') return json({ super: false, menus: { m_home: true, m_chat: true, m_admin: true, m_agentic: true }, nodes: {}, mgmt: {}, read: {} });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    if (p === '/api/agentic/models') return json({ models: MODELS });
    if (p === '/api/agentic/settings' && method === 'GET') {
      const acting = url.searchParams.get('acting_user_id') || '';
      srv.gets.push(acting);
      // 계약 4 H3: 슈퍼가 아니면 hooks · deny_commands 를 비우고 redacted 를 싣는다(옛 서버는 하지 않는다) / non-super: hooks and deny_commands empty plus redacted (older servers do not)
      if (!opts.old && (acting !== '' || opts.redactAll)) {
        return json({ settings: Object.assign({}, srv.settings, { hooks: [], deny_commands: [] }), host: 'DEMO-PC', features: FEATURES, redacted: ['hooks', 'deny_commands'] });
      }
      return json(Object.assign({ settings: srv.settings, host: 'DEMO-PC' }, opts.old ? {} : { features: FEATURES }));
    }
    if (p === '/api/agentic/settings' && method === 'PUT') { const b = JSON.parse(req.postData()); srv.puts.push(b); srv.settings = b.settings; return json({ settings: srv.settings, host: 'DEMO-PC', features: FEATURES }); }
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ADMIN_ORIGIN + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  page.srv = srv;
  return page;
}
const openCard = async page => {
  await page.click('#navPerm');
  await page.waitForSelector('#pgHubScroll .hub-card');
  await page.click('[data-hubcard="agentic"]');
  await page.waitForSelector('#pgAgenticScroll #agBody .ag-set-card');
};
const budgets = page => page.$$eval('#agBody [data-agb]', els => els.map(e => [e.dataset.agb, e.closest('.ag-set-row').querySelector('.ag-set-lb').textContent, e.min, e.max, e.value]));
const foot = page => page.evaluate(() => [document.querySelector('#agFoot .ag-set-st').textContent, document.querySelector('#agFoot [data-agsave]').disabled]);

test('the budgets card names max_sessions per user and adds the server-wide field (1..100) that goes out with Save; an older server keeps the old label without the new field', async (t) => {
  const page = await adminApp(t);
  await openCard(page);
  assert.deepEqual((await budgets(page)).slice(0, 4), [['max_steps', '세션당 최대 스텝', '1', '10000', '200'], ['max_minutes', '세션당 최대 시간(분)', '1', '1440', '120'],
    ['max_sessions', '사용자당 동시 실행 세션', '1', '20', '3'], ['max_sessions_total', '서버 전체 동시 실행 세션', '1', '100', '12']]);
  const f = '#agBody [data-agb="max_sessions_total"]';   // 범위 밖은 되돌리고, 안이면 저장된다 / out of range snaps back, in range is saved
  await page.fill(f, '101');
  await page.locator(f).blur();
  assert.deepEqual([await page.inputValue(f), await page.$eval(f + ' + [data-agnumtip]', e => e.hidden ? '' : e.textContent)], ['12', '1~100 사이로 입력하세요']);
  await page.fill(f, '40');
  await page.locator(f).blur();
  assert.deepEqual(await foot(page), ['저장하지 않은 변경', false]);
  await page.click('#agFoot [data-agsave]');
  await page.waitForFunction(() => document.querySelector('#agFoot .ag-set-st').textContent === '저장됨');
  assert.deepEqual([page.srv.puts.length, page.srv.puts[0].settings.budgets.max_sessions_total, page.srv.puts[0].settings.budgets.max_sessions], [1, 40, 3]);
  const old = await adminApp(t, { old: true });   // 옛 서버 / an older server
  await openCard(old);
  const ob = await budgets(old);
  assert.deepEqual([ob.length, ob[2], ob.some(x => x[0] === 'max_sessions_total')], [8, ['max_sessions', '동시 실행 세션', '1', '20', '3'], false]);
  assert.deepEqual([await old.$$eval('#agBody [data-agredacted]', els => els.length), await old.$eval('#agBody [data-agf="deny_commands"]', e => e.value)], [0, 'rm\\s+-rf\n\\bformat\\b']);
});

test('a non-super viewer sees one line instead of the denied commands and the hooks, the footer stays read-only, and a redacted answer never saves', async (t) => {
  const page = await adminApp(t, { tall: true });
  await page.evaluate(() => AI365_setActingUser(7));
  await page.waitForFunction(() => window.AI365_EFFECTIVE && window.AI365_EFFECTIVE.menus && window.AI365_EFFECTIVE.menus.m_admin === true);
  await openCard(page);
  assert.equal(page.srv.gets.pop(), '7');
  const deny = await page.evaluate(() => { const c = [...document.querySelectorAll('#agBody .ag-set-card')].find(x => x.querySelector('.ag-set-tt').textContent.startsWith('차단 명령'));
    return [c.querySelector('[data-agredacted]').textContent, !!c.querySelector('textarea'), c.querySelectorAll('.ag-set-hint').length]; });
  assert.deepEqual(deny, ['슈퍼 관리자만 볼 수 있습니다', false, 1]);
  assert.deepEqual((await budgets(page)).slice(2, 4).map(x => x.slice(0, 2)), [['max_sessions', '사용자당 동시 실행 세션'], ['max_sessions_total', '서버 전체 동시 실행 세션']]);
  assert.deepEqual(await foot(page), ['슈퍼 관리자만 저장할 수 있습니다.', true]);
  await shot(page, 'ag4_6_admin_redacted.png');
  await page.click('#agTabs [data-agtab="hooks"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#agHookBody [data-agredacted="hooks"]').textContent, document.querySelectorAll('#agHookBody [data-aghook]').length,
    !!document.querySelector('#agHookBody [data-aghadd]'), !!document.querySelector('#agHookBody .ag-hook-head')]), ['슈퍼 관리자만 볼 수 있습니다', 0, false, false]);
  await shot(page, 'ag4_6b_admin_hooks_redacted.png');
  // 슈퍼에게 redacted 가 와도(있어서는 안 되는 경우) 저장하지 않는다 / even if the super admin got redacted (must not happen), nothing is saved
  const guard = await adminApp(t, { redactAll: true });
  await openCard(guard);
  await guard.selectOption('#agBody [data-agf="default_perm"]', 'ask');
  assert.deepEqual(await foot(guard), ['슈퍼 관리자만 저장할 수 있습니다.', true]);
  await guard.evaluate(() => { const b = document.querySelector('#agFoot [data-agsave]'); b.disabled = false; b.click(); });   // 꺼진 버튼을 억지로 눌러도 / even forcing the disabled button
  await guard.waitForTimeout(300);
  assert.equal(guard.srv.puts.length, 0);
  await page.click('#ai365-lang-toggle');   // EN / English
  await page.waitForFunction(() => document.querySelector('#agTabs [data-agtab="settings"]').textContent === 'Settings');
  await page.click('#agTabs [data-agtab="settings"]');
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('#agBody [data-agredacted], #agHookBody [data-agredacted]')].map(e => e.textContent),
    [...document.querySelectorAll('#agBody .ag-set-lb')].map(e => e.textContent).filter(x => /Concurrent sessions/.test(x))]),
  [['Only the super admin can view this', 'Only the super admin can view this'], ['Concurrent sessions per user', 'Concurrent sessions on the whole server']]);
});
