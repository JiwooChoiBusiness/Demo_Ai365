// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test --test-concurrency=1 tests/test_agentic_phase6_ui.cjs
// Agentic 모드 6차(2026-12-27, 계약 6 · 덧붙임 의 F 몫, static/agentic.js): 질문 카드(선택 · 직접 입력 · 초안 보존 · 400 · 409 다시 불러오기 · 닫힘 ·
// 새로 고침 뒤 복원 · 마크업은 글자로 · 상태 줄 '답을 기다리는 중' · ask_user 카드 숨김), 끝내기 전 확인 줄 4종 + 해결 못 함 + 서브에이전트 안,
// 답한 모델(fallback 글 · 툴팁) 과 다음 모델로 넘어가는 note 의 EN, agent_test 카드(접힌 진행 + 채점 표 · 만든 파일 열기), view_file 썸네일(형식
// 거르기), save_pdf 요약과 산출물 줄, 할 일 목록(갱신 · 접힘 · 세션 전환 · todo_write 요약), 그림 붙이기(붙여넣기 · 끌어다 놓기 · [+] · 4장 · 4MB ·
// 형식 · 빼기 · 보내면 칩 비움 · 본문 images · 실패면 남음 · 끼워 넣기 · 슬래시 명령엔 안 실음 · 말풍선 썸네일), 배포 ① 파일 고르기(local: 추천 기본
// 체크 · 폴더 중간 상태 · 거른 것 회색 · 한도 · 지시문 빠짐 경고 · include · 시험 결과 한 줄 · 이전 단계 / browser: 훑기 · /suggest 본문 · 고른
// 것만 올림 · agent.json 의 include), 서버 명령 목록의 /agent, 모르는 이벤트, 깃발 없는 옛 서버, EN.
// 셸은 테스트마다 진짜 HTTP 스텁(127.0.0.1 임의 포트, SSE 는 열린 채)에 올린다. File System Access 는 메모리 폴리필. 앱 서버 · DB · LLM 없음.
// "아무 일도 없었다"는 단언 앞에는 양성 표지(context 이벤트의 % 표시)를 먼저 기다린다. 캡처는 AI365_SHOTS 폴더(있을 때만).
// Run with Playwright on NODE_PATH: node --test --test-concurrency=1 tests/test_agentic_phase6_ui.cjs
// Agentic mode phase 6 (2026-12-27, the F part of contract 6 and its addenda; static/agentic.js): the question card (a choice, own text,
// the draft kept, a 400, a 409 reload, closed states, restored after a reload, markup shown as text, the 'waiting for your answer'
// status line, the hidden ask_user card); the four check lines plus an unresolved one and one inside a subagent; the answering model
// (fallback text and tooltip) and the fallback note in English; the agent_test card (folded progress plus the score table, opening a
// file it made); view_file thumbnails (types filtered); the save_pdf summary and its output row; the to-do list (updates, folding,
// session switches, the todo_write summary); image attachments (paste, drop, [+], 4 images, 4 MB, types, removal, chips cleared on
// send, images in the body, kept on a failure, steering, none with a slash command, thumbnails in the bubble); deploy step 1 (local:
// suggested files pre-checked, a folder's mixed state, greyed skipped files, the limits, the missing-instructions warning, include,
// the test line, [Back] / browser: the walk, the /suggest body, only the chosen files uploaded, include in agent.json); /agent from
// the server's command list; an unknown event; a flagless older server; English. The shell runs on a real HTTP stub per test
// (127.0.0.1, any port; SSE stays open). File System Access is an in-memory polyfill. No app server, DB or LLM. Every "nothing
// happened" assertion first waits for a positive marker (a context event's percentage). Screenshots go to AI365_SHOTS when set.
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
const SHOTS = process.env.AI365_SHOTS || '';
const X = n => '<img src=x onerror="window.__xss=' + n + '">';
const W = { timeout: 15000 };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const DESK = 'C:\\Users\\demo\\Desktop', PA = DESK + '\\주간보고';
const T0 = Date.UTC(2026, 11, 27, 1, 0, 0);
// 1x1 PNG(진짜 그림) / a real 1x1 PNG
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
const MODELS = [
  { id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', efforts: ['low', 'medium', 'high'] },
  { id: 'gemini-3.5-flash', label: 'Gemini 3.5 Flash', efforts: ['low', 'medium', 'high'] },
  { id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash-Lite', efforts: ['low', 'medium', 'high'] },
];
const NEW_FLAGS = { ask: true, checks: true, agent_test: true, file_pick: true, view: true, todo: true, pdf: true, attach_images: true };
const OLD_FLAGS = { stream: true, retry: true, effort: true, preview: true, rules: true, agents: true, code_run: false };

// 메모리 File System Access 폴리필(tests/test_agentic_deploy_ui.cjs 와 같은 동작) / the in-memory polyfill (as in tests/test_agentic_deploy_ui.cjs)
function fsPolyfill(cfg) {
  const err = (name, msg) => new DOMException(msg || name, name);
  window.__fsPerm = 'granted'; window.__fsRead = 'granted'; window.__fsGrant = 'granted';
  window.__fsPickQueue = []; window.__fs = {};
  const dirNode = () => ({ t: 'd', c: {} }), fileNode = d => ({ t: 'f', d: d, m: cfg.t0 });
  window.__fsBuild = function (key, spec, name) {
    const build = s => { const n = dirNode(); Object.keys(s || {}).forEach(k => { const v = s[k]; n.c[k] = typeof v === 'string' ? fileNode(v) : build(v); }); return n; };
    const root = build(spec);
    root.name = name || key;
    window.__fs[key] = root;
  };
  window.__fsGet = function (p) {
    let n = { t: 'd', c: window.__fs };
    for (const part of p.split('/')) { if (!n || n.t !== 'd') return undefined; n = n.c[part]; }
    return n && n.t === 'f' ? (typeof n.d === 'string' ? n.d : new TextDecoder().decode(n.d)) : (n ? Object.keys(n.c) : undefined);
  };
  const canRead = () => window.__fsPerm === 'granted' || window.__fsRead === 'granted';
  const needRead = () => { if (!canRead()) throw err('NotAllowedError', 'not allowed'); };
  const needWrite = () => { if (window.__fsPerm !== 'granted') throw err('NotAllowedError', 'not allowed'); };
  const perms = h => {
    h.queryPermission = async o => (o && o.mode === 'readwrite' ? window.__fsPerm : (canRead() ? 'granted' : window.__fsRead));
    h.requestPermission = async o => { if (o && o.mode === 'readwrite') { window.__fsPerm = window.__fsGrant; return window.__fsPerm; } return canRead() ? 'granted' : window.__fsRead; };
  };
  const fileHandle = (name, node) => {
    const h = { kind: 'file', name };
    perms(h);
    h.getFile = async () => { needRead(); return new File([node.d], name, { lastModified: node.m }); };
    h.createWritable = async () => {
      needWrite();
      let buf = '';
      return { write: async x => { buf = typeof x === 'string' ? x : (x instanceof Blob ? new Uint8Array(await x.arrayBuffer()) : new Uint8Array(x.buffer ? x.buffer.slice(x.byteOffset, x.byteOffset + x.byteLength) : x)); },
        close: async () => { node.d = buf; }, abort: async () => {} };
    };
    return h;
  };
  const dirHandle = (name, node) => {
    const h = { kind: 'directory', name };
    perms(h);
    h.entries = async function* () { needRead(); for (const k of Object.keys(node.c)) { const v = node.c[k]; yield [k, v.t === 'd' ? dirHandle(k, v) : fileHandle(k, v)]; } };
    h.values = async function* () { for await (const pair of h.entries()) yield pair[1]; };
    h.getDirectoryHandle = async (k, o) => {
      needRead();
      let v = node.c[k];
      if (!v) { if (!(o && o.create)) throw err('NotFoundError', 'not found'); needWrite(); v = node.c[k] = dirNode(); }
      if (v.t !== 'd') throw err('TypeMismatchError', 'type mismatch');
      return dirHandle(k, v);
    };
    h.getFileHandle = async (k, o) => {
      needRead();
      let v = node.c[k];
      if (!v) { if (!(o && o.create)) throw err('NotFoundError', 'not found'); needWrite(); v = node.c[k] = fileNode(''); }
      if (v.t !== 'f') throw err('TypeMismatchError', 'type mismatch');
      return fileHandle(k, v);
    };
    return h;
  };
  window.showDirectoryPicker = async function () {
    const next = window.__fsPickQueue.shift();
    if (!next || next === 'abort') throw err('AbortError', 'aborted');
    window.__fsPerm = 'granted';
    const root = window.__fs[next];
    return dirHandle(root.name || next, root);
  };
}

/* ── 스텁 서버 / the stub server ── */
function sess(o) {
  return Object.assign({ owner: '', kind: 'local', title: '', folder: PA, extra_folders: [], model: 'gemini-4-hydrogen', effort: 'auto', perm_mode: 'auto', status: 'idle',
    context_pct: 0, rules: [], steps: 0, last_seq: 0, created: '2026-12-27T00:00:00', updated: '2026-12-27T00:00:00',
    connectors: [], notify: false, seen_seq: 0, prev_perm: '', hooks_trust: '', compact_seq: 0 }, o);
}
const light = s => ({ id: s.id, kind: s.kind, title: s.title, folder: s.folder, model: s.model, perm_mode: s.perm_mode, status: s.status, updated: s.updated, created: s.created,
  steps: s.steps, notify: s.notify, seen_seq: s.seen_seq, last_seq: s.last_seq });
const Q_OPTS = [{ label: '양식 A(대표님 보고용)', description: '표 3개 ' + X(2) }, { label: '양식 B ' + X(3), description: '' }, { label: '둘 다', description: '각각 만들기' }];
// local 훑기 결과(덧붙임 2 의 8) / the local scan answer (addendum 2 item 8)
const SCAN_FILES = [
  { path: '.ai365/agent.md', bytes: 2100, skip: '', suggested: true },
  { path: '.ai365/skills/report/SKILL.md', bytes: 900, skip: '', suggested: true },
  { path: '.env', bytes: 40, skip: '비밀 파일은 넣지 않습니다', suggested: false },
  { path: 'node_modules/', bytes: 0, skip: '제외 폴더', suggested: false },
  { path: '자료/템플릿.pdf', bytes: 120000, skip: '', suggested: true },
  { path: '자료/예시 ' + X(4) + '.md', bytes: 3000, skip: '', suggested: false },
  { path: '자료/큰파일.bin', bytes: 6 * 1024 * 1024, skip: '5MB 초과', suggested: false },
  { path: 'notes/draft.md', bytes: 500, skip: '', suggested: false },
  { path: 'notes/old/a.md', bytes: 400, skip: '', suggested: false },
  { path: 'README.md', bytes: 1200, skip: '', suggested: false },
];
const TEST_RESULT = { at: '2026-12-27T01:20:00', model: 'gemini-4-hydrogen', tests: [{ name: '기본', passed: 3, failed: 0, unknown: 0 }, { name: '빈 폴더', passed: 2, failed: 0, unknown: 0 }, { name: '양식', passed: 1, failed: 0, unknown: 1 }] };
const DRAFT = { name: '주간보고 에이전트', description: '일일보고로 주간보고를 씁니다', buttons: [{ label: '주간보고', prompt: '이번 주 보고를 써 줘' }],
  tools: { web: false, files: true, connectors: [], code: false }, folder: 'optional', model: '', effort: 'auto' };

function makeDb(opts) {
  opts = opts || {};
  let clock = 0;
  const db = {
    calls: [], msgs: [], puts: [], n: 0, pct: 10, clients: {}, streams: [], fail: {}, hold: {}, release: null, bundles: {}, agents: {},
    changes: {}, git: {}, cpDetail: '', bundleExtra: null,   // 6차 마무리: git 끔 · 묶음 응답 덧붙임 / phase 6 wrap-up: git off and bundle-answer extras
    features: opts.flags === false ? null : Object.assign({}, OLD_FLAGS, opts.flags === 'old' ? {} : NEW_FLAGS),
    commands: [{ name: 'agent', args: '<요청>', description: '에이전트를 만들거나 고칩니다', source: 'builtin' }, { name: 'help', args: '', description: '도움말', source: 'builtin' }],
    now: () => { clock += 1; return '2026-12-27T01:' + String(10 + Math.floor(clock / 60)).padStart(2, '0') + ':' + String(clock % 60).padStart(2, '0'); },
    sessions: [
      sess({ id: 'ag_q1', title: '질문 세션', status: 'waiting', updated: '2026-12-27T00:59:00' }),
      sess({ id: 'ag_w1', title: '작업 세션', updated: '2026-12-27T00:58:00' }),
      sess({ id: 'ag_w2', title: '두 번째 세션', updated: '2026-12-27T00:57:00' }),
      sess({ id: 'ag_l1', title: '배포 폴더', updated: '2026-12-27T00:56:00' }),
      sess({ id: 'ag_b1', kind: 'browser', title: '내 폴더', folder: '내보고', updated: '2026-12-27T00:55:00' }),
    ],
    events: { ag_q1: [], ag_w1: [], ag_w2: [], ag_l1: [], ag_b1: [] },
    outputs: { ag_w1: [] },
  };
  db.sess = sid => db.sessions.find(s => s.id === sid);
  // store = DB 에만(스트림으로 흘리지 않는다: 409 뒤 다시 불러오기 확인용) / store only (not streamed: for the reload after a 409)
  db.store = (sid, kind, payload) => {
    const evs = db.events[sid], ev = { seq: evs.length + 1, ts: db.now(), kind, payload };
    evs.push(ev);
    const s = db.sess(sid);
    s.last_seq = evs.length;
    if (kind === 'status') s.status = payload.state;
    return ev;
  };
  db.push = (sid, kind, payload) => {
    const ev = db.store(sid, kind, payload);
    (db.clients[sid] || []).forEach(c => sendEv(c, ev));
    return ev.seq;
  };
  db.closeAll = () => Object.keys(db.clients).forEach(sid => { (db.clients[sid] || []).forEach(c => { try { c.res.end(); } catch (e) { /* 이미 닫힘 / already closed */ } }); db.clients[sid] = []; });

  // ag_q1: 기다리는 질문(ask_user 호출 → question) / a waiting question (the ask_user call, then the question)
  db.push('ag_q1', 'user', { text: '주간보고 에이전트를 만들어 줘' });
  db.push('ag_q1', 'status', { state: 'running', step: 1 });
  db.push('ag_q1', 'tool_call', { call_id: 'cq1', tool: 'ask_user', label: '질문', args: { question: '어느 양식?' }, group: 'ask' });
  db.push('ag_q1', 'question', { question_id: 'q1', call_id: 'cq1', question: '어느 양식에 맞출까요? ' + X(1), options: Q_OPTS, allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push('ag_q1', 'status', { state: 'waiting', step: 1 });
  db.sess('ag_q1').seen_seq = db.sess('ag_q1').last_seq;
  // ag_w1 · ag_w2: 지난 턴 하나 / one past turn
  ['ag_w1', 'ag_w2', 'ag_l1'].forEach(sid => {
    db.push(sid, 'user', { text: '지난 요청' });
    db.push(sid, 'assistant', { text: '지난 답', rid: 'r0', model: 'gemini-4-hydrogen' });
    db.push(sid, 'summary', { text: '끝', steps: 1, duration_ms: 900, tokens_est: 300 });
    db.push(sid, 'status', { state: 'idle' });
    db.sess(sid).seen_seq = db.sess(sid).last_seq;
  });
  db.push('ag_w2', 'todo', { items: [{ text: '두 번째 세션의 일', status: 'in_progress' }, { text: '마무리', status: 'pending' }] });
  db.sess('ag_w2').seen_seq = db.sess('ag_w2').last_seq;
  return db;
}
function sendEv(c, e) { if (e.seq <= c.last) return; c.last = e.seq; c.res.write('id: ' + e.seq + '\ndata: ' + JSON.stringify(e) + '\n\n'); }
function openStream(req, res, db, sid, after) {
  db.streams.push({ sid, after });
  res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache' });
  const c = { sid, res, last: after };
  (db.events[sid] || []).forEach(e => sendEv(c, e));
  res.write(': open\n\n');
  (db.clients[sid] || (db.clients[sid] = [])).push(c);
  req.on('close', () => { db.clients[sid] = (db.clients[sid] || []).filter(x => x !== c); });
}
function readRaw(req) { return new Promise(resolve => { const parts = []; req.on('data', c => parts.push(c)); req.on('end', () => resolve(Buffer.concat(parts))); }); }

async function handle(req, res, db) {
  const url = new URL(req.url, db.origin), p = decodeURIComponent(url.pathname), method = req.method, q = Object.fromEntries(url.searchParams);
  const raw = method === 'GET' || method === 'HEAD' ? null : await readRaw(req);
  let body = null;
  if (raw && raw.length && method !== 'PUT') { try { body = JSON.parse(raw.toString('utf8')); } catch (e) { body = null; } }
  body = body || {};
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  if (p === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (p === '/static/adapter.js') { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(adapter); return; }
  if (p === '/static/agentic.js') { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(agentic); return; }
  if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
  if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
  if (p.startsWith('/api/')) db.calls.push({ method, path: p, q, body, size: raw ? raw.length : 0 });
  const f = db.fail[method + ' ' + p];
  if (f) { if (!f.keep) delete db.fail[method + ' ' + p]; return json(f.body, f.status); }
  if (db.hold[method + ' ' + p]) { delete db.hold[method + ' ' + p]; await new Promise(r => { db.release = r; }); }
  // ── /api/agentic ──
  if (p === '/api/agentic/settings') {
    return json(Object.assign({ settings: { allowed_folders: [DESK], default_perm: 'auto', default_model: 'gemini-4-hydrogen', deny_commands: [], notify_default: false, commands: [], skills: [], hooks: [],
      budgets: { max_steps: 200 } }, host: 'DEMO-PC', shell: 'bash' }, db.features ? { features: db.features } : {}));
  }
  if (p === '/api/agentic/models') return json({ models: MODELS });
  if (p === '/api/agentic/connectors') return json({ connectors: [] });
  if (p === '/api/agentic/sessions' && method === 'GET') return json({ sessions: db.sessions.slice().sort((a, b) => b.updated.localeCompare(a.updated)).map(light) });
  const sm = /^\/api\/agentic\/sessions\/([^/]+)(\/.*)?$/.exec(p);
  if (sm) {
    const sid = sm[1], tail = sm[2] || '', s = db.sess(sid);
    if (!s) return json({ detail: '세션이 없습니다' }, 404);
    const evs = db.events[sid], busy = s.status === 'running' || s.status === 'waiting';
    if (!tail && method === 'GET') return json({ session: s, git: db.git[sid] || { repo: false } });
    if (tail === '/events') return json({ events: evs.filter(e => e.seq > Number(q.after || 0)).slice(0, Number(q.limit || 500)), last_seq: evs.length });
    if (tail === '/stream') return openStream(req, res, db, sid, Number(q.after || 0));
    if (tail === '/files') {
      if (s.kind === 'browser') return json({ detail: '브라우저가 직접 읽습니다' }, 409);
      if (q.path && /\.md$/.test(q.path)) return json({ kind: 'file', path: q.path, content: '# 시험이 만든 파일\n', size: 22, truncated: false, binary: false });
      return json({ kind: 'dir', path: q.path || s.folder, entries: [{ name: 'README.md', type: 'file', size: 12 }] });
    }
    if (tail === '/tasks') return json({ tasks: [] });
    if (tail === '/commands') return json({ commands: db.commands });
    if (tail === '/changes') return json(db.changes[sid] || { repo: false, branch: null, files: [], added: 0, removed: 0, count: 0, truncated: false, last_checkpoint: null });
    if (tail === '/outputs') return json({ outputs: db.outputs[sid] || [] });
    // 서버(6차 재검토): 저장소를 믿지 못하면 POST …/checkpoints = 422 + git 끔 알림 글 / the server: an untrusted repository = 422 with the git-off text
    if (tail === '/checkpoints' && method === 'POST' && db.cpDetail) return json({ detail: db.cpDetail }, 422);
    if (tail === '/checkpoints') return json({ checkpoints: [] });
    if (tail === '/tool-requests') return json({ requests: [] });
    if (tail === '/seen') return json({ session: s });
    if (tail === '/messages' && method === 'POST') {
      db.msgs.push(Object.assign({ sid }, body));
      const text = String(body.text || '').trim();
      if (!text) return json({ detail: '메시지가 비어 있습니다' }, 422);
      // failMsg = 상태 번호(문구는 고정) 또는 {status, detail}(서버 문구 그대로) / a status (fixed wording) or {status, detail} (the server's wording)
      if (db.failMsg) { const f = db.failMsg; db.failMsg = 0; return typeof f === 'object' ? json({ detail: f.detail }, f.status) : json({ detail: '잠시 뒤 다시 시도하세요' }, f); }
      const thumbs = Array.isArray(body.images) ? body.images.map(x => ({ name: x.name, mime: x.mime, thumb_b64: x.b64 })) : undefined;
      if (/^\//.test(text)) { db.push(sid, 'user', { text, command: text.slice(1).split(' ')[0] }); db.push(sid, 'assistant', { text: '명령을 처리했습니다', command: true }); return json({ command: 'x', queued: false, steered: false, session: s }); }
      if (busy && db.queueMode) return json({ queued: true, steered: false, session: s });   // 대기열로 받는 서버 / a server that queues it
      // 서버 D13(app/agentic_runner.start_turn): 직접 입력을 받는 질문이 기다리면(그림 없이) 그 글이 답이다 → {answered: 질문 id}, user 이벤트 없음
      // Server D13: while a free-text question waits (no images), the text is its answer → {answered: the question id}, no user event
      const lastQ = {};
      evs.filter(e => e.kind === 'question').forEach(e => { lastQ[e.payload.question_id] = e.payload; });
      const waitQ = busy && !thumbs && Object.values(lastQ).find(q => !q.answer && !q.closed && q.allow_text !== false);
      if (waitQ) {
        db.push(sid, 'question', Object.assign({}, waitQ, { answer: { choice: null, text: text.slice(0, 300), label: text.slice(0, 300) }, answered_at: '2026-12-27T01:35:00' }));
        s.status = 'running';
        db.push(sid, 'status', { state: 'running', step: 2, note: '답을 받아 이어서 진행합니다' });
        return json({ queued: false, steered: false, answered: waitQ.question_id, session: s });
      }
      if (busy) { db.push(sid, 'user', Object.assign({ text, steer: true }, thumbs ? { images: thumbs } : {})); return json({ queued: false, steered: true, session: s }); }
      db.push(sid, 'user', Object.assign({ text }, thumbs ? { images: thumbs } : {}));
      s.status = 'running';
      db.push(sid, 'status', { state: 'running', step: 1 });
      return json({ queued: false, steered: false, session: s });
    }
    const qm = /^\/questions\/([^/]+)$/.exec(tail);
    if (qm && method === 'POST') {   // 덧붙임 2 의 1 / addendum 2 item 1
      const qid = qm[1], last = evs.filter(e => e.kind === 'question' && e.payload.question_id === qid).pop();
      if (!last) return json({ detail: '질문이 없습니다' }, 404);
      if (last.payload.answer || last.payload.closed) return json({ detail: '이미 답했거나 닫힌 질문입니다' }, 409);
      const hasChoice = typeof body.choice === 'number', hasText = typeof body.text === 'string' && body.text.trim();
      if (!hasChoice && !hasText) return json({ detail: '답이 비어 있습니다' }, 400);
      if (db.qFail) { const st = db.qFail; db.qFail = 0; return json({ detail: '답을 받지 못했습니다(서버 시험)' }, st); }
      const label = hasChoice ? last.payload.options[body.choice].label : body.text.trim();
      db.push(sid, 'question', Object.assign({}, last.payload, { answer: { choice: hasChoice ? body.choice : null, text: hasChoice ? '' : body.text.trim(), label }, answered_at: '2026-12-27T01:30:00' }));
      s.status = 'running';
      db.push(sid, 'status', { state: 'running', step: 2 });
      return json({ session: s });
    }
    if (tail === '/stop' && method === 'POST') return json({ session: s });
    if (tail === '/retry' && method === 'POST') {   // 그 턴의 요청을 서버가 다시(그림도 서버가 다시 싣는다) / the server reruns that turn's request (its images too)
      const last = evs.filter(e => e.kind === 'user' && !e.payload.steer).pop();
      db.push(sid, 'user', Object.assign({ text: last.payload.text, retry_of: last.seq }, last.payload.images ? { images: last.payload.images } : {}));
      s.status = 'running';
      db.push(sid, 'status', { state: 'running', step: 1 });
      return json({ session: s });
    }
    return json({ detail: 'no route' }, 404);
  }
  // ── /api/agents ──
  if (p === '/api/agents/scan' && method === 'POST') {
    return json({ files: SCAN_FILES, linked_agent: db.scanLinked || null, warnings: db.scanWarn || [], test_result: TEST_RESULT, limits: { max_files: 6, max_bytes: 30 * 1024 * 1024, max_file_bytes: 5 * 1024 * 1024 } });
  }
  if (p === '/api/agents/suggest' && method === 'POST') {   // 서버 규칙 흉내: .ai365/ 아래 · 글에 이름이 나옴 · 지난 include / the server rule, imitated
    const texts = Object.values(body.texts || {}).join('\n'), inc = body.include || [];
    return json({ suggested: (body.paths || []).filter(x => x.indexOf('.ai365/') === 0 || texts.indexOf(x) >= 0 || inc.indexOf(x) >= 0) });
  }
  if (p === '/api/agents/bundles' && method === 'POST') {
    const s = db.sess(body.session_id), id = 'bnd_' + (++db.n);
    db.bundles[id] = { files: [] };
    if (s && s.kind === 'browser') return json({ bundle_id: id, files: 0, bytes: 0, skipped: [], included: [], linked_agent: null });
    const inc = (body.include || SCAN_FILES.filter(x => !x.skip).map(x => x.path)).map(x => ({ path: x, bytes: (SCAN_FILES.find(y => y.path === x) || { bytes: 10 }).bytes }));
    db.bundles[id].files = inc;
    return json(Object.assign({ bundle_id: id, files: inc.length, bytes: inc.reduce((a, x) => a + x.bytes, 0), skipped: [], included: inc, warnings: [], linked_agent: null }, db.bundleExtra || {}));
  }
  const bg = /^\/api\/agents\/bundles\/([^/]+)$/.exec(p);
  if (bg && method === 'GET') { const b = db.bundles[bg[1]]; return json({ bundle_id: bg[1], files: b.files.length, bytes: b.files.reduce((a, x) => a + x.bytes, 0), included: b.files, skipped: [], warnings: [] }); }
  const bf = /^\/api\/agents\/bundles\/([^/]+)\/files$/.exec(p);
  if (bf && method === 'PUT') { db.puts.push({ bundle: bf[1], path: q.path, size: raw.length }); db.bundles[bf[1]].files.push({ path: q.path, bytes: raw.length }); return json({ ok: true, bytes: raw.length }); }
  if (p === '/api/agents/draft' && method === 'POST') return json({ manifest: DRAFT, note: '', warnings: [] });
  if ((p === '/api/agents/deploy' || p === '/api/agents/preview') && method === 'POST') {
    const id = body.agent_id || 'agt_' + String(++db.n).padStart(10, '0');
    db.agents[id] = { id, name: body.manifest.name };
    return json({ agent: { id, name: body.manifest.name, status: 'published', current_version: 1, version: 1, mine: true } });
  }
  if (/^\/api\/agents\/[^/]+$/.test(p) && method === 'GET') {
    if (db.scanLinked && p === '/api/agents/' + db.scanLinked.id) return json({ agent: Object.assign({ mine: true, current_version: db.scanLinked.version }, db.scanLinked), versions: [{ n: 1, note: '처음', created: '2026-12-20T10:00:00', current: true }] });
    return json({ detail: '에이전트가 없습니다' }, 404);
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
  db.dialogs = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => { db.dialogs.push(d.message()); (db.acceptDialogs ? d.accept() : d.dismiss()).catch(() => {}); });
  t.after(async () => {
    await page.close();
    db.closeAll();
    server.closeAllConnections();
    await new Promise(r => server.close(r));
    assert.deepEqual(errors, []);
  });
  await page.addInitScript(fsPolyfill, { t0: T0 });
  await page.route(u => u.origin !== db.origin, route => route.abort());
  await page.goto(db.origin + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await page.evaluate(id => localStorage.setItem('ai365_ag_last', id), opts.last || 'ag_w1');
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
const streamOpen = (db, sid) => (db.clients[sid] || []).length > 0;
const st = page => page.evaluate(() => window.AI365_agentic.state());
const callsTo = (db, method, re) => db.calls.filter(c => c.method === method && re.test(c.path));
async function marker(page, db, sid) {
  const pct = ++db.pct;
  db.push(sid, 'context', { pct });
  await page.waitForFunction(v => (document.querySelector('[data-ag-ctx]') || {}).textContent === v + '%', pct, W);
}
const toastIs = (page, text) => page.waitForFunction(t => (document.getElementById('toast') || {}).textContent === t, text, W);
const clearToast = page => page.evaluate(() => { const t = document.getElementById('toast'); if (t) t.textContent = ''; });
const toEn = async page => { await page.click('#ai365-lang-toggle'); await page.waitForFunction(() => document.querySelector('[data-ag="new"]').textContent === 'New session', null, W); };
const shot = async (page, name) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => { document.scrollingElement.scrollTop = 0; });
  await page.waitForTimeout(250);
  await page.screenshot({ path: path.join(SHOTS, name) });
};
// 그림 파일(브라우저 안): 붙여넣기 · 끌어다 놓기 / image files inside the page: paste and drop
const pasteFiles = (page, specs, sel) => page.evaluate(([specs, sel, png]) => {
  const dt = new DataTransfer();
  specs.forEach(s => {
    const bytes = s.size ? new Uint8Array(s.size) : Uint8Array.from(atob(png), c => c.charCodeAt(0));
    dt.items.add(new File([bytes], s.name, { type: s.type || 'image/png' }));
  });
  const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
  document.querySelector(sel).dispatchEvent(ev);
  return ev.defaultPrevented;
}, [specs, sel || '#ai365AgInput', PNG]);
const dropFiles = (page, specs, sel) => page.evaluate(([specs, sel, png]) => {
  const dt = new DataTransfer();
  specs.forEach(s => dt.items.add(new File([Uint8Array.from(atob(png), c => c.charCodeAt(0))], s.name, { type: s.type || 'image/png' })));
  const el = document.querySelector(sel);
  el.dispatchEvent(new DragEvent('dragenter', { dataTransfer: dt, bubbles: true, cancelable: true }));
  const over = new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true });
  el.dispatchEvent(over);
  const lit = !!document.querySelector('.ai365-ag-comp.drop, .ai365-aa-comp.drop');
  const drop = new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true });
  el.dispatchEvent(drop);
  return { prevented: over.defaultPrevented && drop.defaultPrevented, lit, after: !!document.querySelector('.ai365-ag-comp.drop, .ai365-aa-comp.drop') };
}, [specs, sel, PNG]);

/* ── D 질문 카드 / the question card ── */
test('the question card: shown at once with its options and own-answer field, markup as text, the ask_user card hidden, status "waiting for your answer"; a choice posts {choice}, locks with a spinner and turns into the answered card; a reload restores it', async (t) => {
  const { page, db } = await app(t, { last: 'ag_q1' });
  await enter(page, 'ag_q1');
  await page.waitForSelector('[data-ag-question="q1"]:not([hidden])');
  const look = () => page.evaluate(() => {
    const c = document.querySelector('[data-ag-question="q1"]');
    return { state: c.dataset.state, hd: c.querySelector('.hd').textContent, q: c.querySelector('.qt').textContent,
      opts: [...c.querySelectorAll('[data-q-opt]')].map(b => [b.querySelector('.l').textContent, (b.querySelector('.d') || {}).textContent || '', b.disabled, b.getAttribute('aria-pressed')]),
      input: !!c.querySelector('[data-q-in]'), send: c.querySelector('[data-q-send]') ? c.querySelector('[data-q-send]').disabled : null,
      res: (c.querySelector('.res') || {}).textContent || '', status: document.querySelector('.ai365-ag-status .tx') ? document.querySelector('.ai365-ag-status .tx').textContent : '',
      toolCard: (el => el ? el.hidden : 'none')(document.querySelector('.ai365-ag-tool[data-call="cq1"]')), img: !!c.querySelector('img'), xss: window.__xss };
  });
  assert.deepEqual(await look(), {
    state: 'pending', hd: '에이전트가 묻습니다', q: '어느 양식에 맞출까요? ' + X(1),
    opts: [['양식 A(대표님 보고용)', '표 3개 ' + X(2), false, 'false'], ['양식 B ' + X(3), '', false, 'false'], ['둘 다', '각각 만들기', false, 'false']],
    input: true, send: true, res: '', status: '답을 기다리는 중', toolCard: true, img: false, xss: undefined,
  });
  assert.equal((await st(page)).questions, 1);
  await shot(page, 'ag6_question_pending.png');
  // 선택 → POST {choice: 1}, 보내는 동안 잠금 + 그 단추에 스피너 / a choice posts {choice: 1}; locked with a spinner on that button while sending
  db.hold['POST /api/agentic/sessions/ag_q1/questions/q1'] = true;
  await page.click('[data-q-opt="1"]');
  await waitFor(() => !!db.release);
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-ag-question="q1"]'); return [c.dataset.state, [...c.querySelectorAll('[data-q-opt]')].every(b => b.disabled), !!c.querySelector('[data-q-opt="1"] .ai365-ag-spin'), c.querySelector('[data-q-in]').disabled]; }),
    ['sending', true, true, true]);
  db.release(); db.release = null;
  await page.waitForFunction(() => document.querySelector('[data-ag-question="q1"]').dataset.state === 'answered', null, W);
  assert.deepEqual(callsTo(db, 'POST', /\/questions\/q1$/).map(c => c.body), [{ acting_user_id: '', choice: 1 }]);
  assert.deepEqual(await look(), {
    state: 'answered', hd: '에이전트가 묻습니다01:30', q: '어느 양식에 맞출까요? ' + X(1),
    opts: [['양식 A(대표님 보고용)', '표 3개 ' + X(2), true, 'false'], ['양식 B ' + X(3), '', true, 'true'], ['둘 다', '각각 만들기', true, 'false']],
    input: false, send: null, res: '답한 내용:양식 B ' + X(3), status: '작업 중…', toolCard: true, img: false, xss: undefined,
  });
  assert.equal((await st(page)).questions, 0);
  await shot(page, 'ag6_question_answered.png');
  // 새로 고침 뒤에도 답한 모양 그대로(이벤트로 복원) / after a reload it is restored as answered (from the events)
  await page.reload();
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await enter(page, 'ag_q1');
  await page.waitForSelector('[data-ag-question="q1"][data-state="answered"]');
  assert.equal(await page.$eval('[data-ag-question="q1"] .res .v', e => e.textContent), '양식 B ' + X(3));
  assert.equal(await page.evaluate(() => document.querySelectorAll('[data-ag-question]').length), 1);
});

test('own answers: the draft survives a failed post (400 on the card), Enter sends {text}; a 409 says so and reloads the missed events; stopped and timed-out questions show as closed', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'question', { question_id: 'q2', call_id: 'cq2', question: '보고서 제목은?', options: [], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push('ag_w1', 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('[data-ag-question="q2"] [data-q-in]');
  assert.equal(await page.$('[data-ag-question="q2"] [data-q-opt]'), null);   // 선택지 없는 질문 = 입력 칸만 / no options = the field only
  await page.fill('[data-ag-question="q2"] [data-q-in]', '12월 넷째 주 보고');
  assert.equal(await page.$eval('[data-ag-question="q2"] [data-q-send]', b => b.disabled), false);
  db.qFail = 400;
  await page.click('[data-ag-question="q2"] [data-q-send]');
  await page.waitForFunction(() => !!document.querySelector('[data-ag-question="q2"] .err'), null, W);
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-ag-question="q2"]'); return [c.dataset.state, c.querySelector('.err').textContent, c.querySelector('[data-q-in]').value, c.querySelector('[data-q-in]').disabled]; }),
    ['pending', '답을 받지 못했습니다(서버 시험)', '12월 넷째 주 보고', false]);
  // Enter = 보내기(글자는 앞뒤 공백을 벗긴다) / Enter sends (trimmed)
  await page.fill('[data-ag-question="q2"] [data-q-in]', '  12월 넷째 주 보고  ');
  await page.press('[data-ag-question="q2"] [data-q-in]', 'Enter');
  await page.waitForSelector('[data-ag-question="q2"][data-state="answered"]');
  assert.deepEqual(callsTo(db, 'POST', /\/questions\/q2$/).map(c => c.body), [{ acting_user_id: '', text: '12월 넷째 주 보고' }, { acting_user_id: '', text: '12월 넷째 주 보고' }]);
  assert.equal(await page.$eval('[data-ag-question="q2"] .res .v', e => e.textContent), '12월 넷째 주 보고');
  // 409: 다른 탭이 먼저 답했다(그 이벤트가 이 화면엔 아직 안 왔다) → 안내 + /events 다시 읽기 → 답한 모양 / a 409: another tab answered
  // first (its event has not reached this screen) → a note plus an /events re-read → the answered card
  db.push('ag_w1', 'question', { question_id: 'q3', call_id: 'cq3', question: '어느 폴더?', options: [{ label: '자료', description: '' }, { label: 'notes', description: '' }], allow_text: false, answer: null, answered_at: '', closed: '' });
  await page.waitForSelector('[data-ag-question="q3"] [data-q-opt="0"]');
  assert.equal(await page.$('[data-ag-question="q3"] [data-q-in]'), null);   // allow_text false = 입력 칸 없음 / no field
  const silent = db.store('ag_w1', 'question', { question_id: 'q3', call_id: 'cq3', question: '어느 폴더?', options: [{ label: '자료', description: '' }, { label: 'notes', description: '' }], allow_text: false,
    answer: { choice: 1, text: '', label: 'notes' }, answered_at: '2026-12-27T01:31:00', closed: '' });
  await page.click('[data-ag-question="q3"] [data-q-opt="0"]');
  await page.waitForFunction(() => document.querySelector('[data-ag-question="q3"]').dataset.state === 'answered', null, W);
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-ag-question="q3"]'); return [c.querySelector('.res .v').textContent, c.querySelector('[data-q-opt="1"]').getAttribute('aria-pressed'), (c.querySelector('.err') || {}).textContent]; }),
    ['notes', 'true', undefined]);   // 답이 오면 안내 줄은 걷힌다 / the note goes once the answer arrives
  assert.ok(callsTo(db, 'GET', /\/ag_w1\/events$/).some(c => Number(c.q.after) < silent.seq));
  // 닫힘: 중단 · 시간 초과 / closed: stopped and timed out
  db.push('ag_w1', 'question', { question_id: 'q4', call_id: 'cq4', question: '계속할까요?', options: [{ label: '예', description: '' }], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push('ag_w1', 'question', { question_id: 'q4', call_id: 'cq4', question: '계속할까요?', options: [{ label: '예', description: '' }], allow_text: true, answer: null, answered_at: '', closed: 'stopped' });
  db.push('ag_w1', 'question', { question_id: 'q5', call_id: 'cq5', question: '어느 쪽?', options: [{ label: '왼쪽', description: '' }], allow_text: true, answer: null, answered_at: '', closed: 'timeout' });
  await page.waitForSelector('[data-ag-question="q5"][data-state="closed"]');
  assert.deepEqual(await page.evaluate(() => ['q4', 'q5'].map(id => { const c = document.querySelector('[data-ag-question="' + id + '"]'); return [c.dataset.state, c.querySelector('.res').textContent, c.querySelector('[data-q-opt]').disabled, !!c.querySelector('[data-q-in]')]; })),
    [['closed', '중단되어 닫힌 질문입니다', true, false], ['closed', '답이 없어 닫힌 질문입니다', true, false]]);
  // 질문이 생기지 못한 ask_user(인자가 틀려 실패)는 보통 도구 카드로 보인다(실패가 숨지 않게) / an ask_user call that never made a question (bad arguments) shows as an ordinary tool card (the failure is not hidden)
  db.push('ag_w1', 'tool_call', { call_id: 'cqbad', tool: 'ask_user', label: '질문', args: { question: '?' } });
  await marker(page, db, 'ag_w1');
  assert.equal(await page.$eval('[data-call="cqbad"]', e => e.hidden), true);   // 결과 전 = 자리만 / before a result = a placeholder only
  db.push('ag_w1', 'tool_result', { call_id: 'cqbad', tool: 'ask_user', ok: false, summary: '실패', detail: 'options 는 2~4개여야 합니다' });
  await page.waitForFunction(() => { const e = document.querySelector('[data-call="cqbad"]'); return e && !e.hidden && e.dataset.state === 'fail'; }, null, W);
});

/* ── C 끝내기 전 확인 · E 모델 / checks and the answering model ── */
test('check lines: four kinds as small grey lines, attempt n, detail in the title, an unresolved one, one inside a subagent card; the summary chip names the models only after a fallback (tooltip otherwise); the fallback note is translated in English', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  db.push('ag_w1', 'user', { text: '보고서를 써 줘' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'check', { name: 'promise', detail: '다시 작성하겠습니다, 잠시만 기다려 주세요', attempt: 1, resolved: true });
  db.push('ag_w1', 'check', { name: 'claimed_files', detail: '주간보고.pdf ' + X(5), attempt: 2, resolved: true });
  db.push('ag_w1', 'check', { name: 'empty_evidence', detail: '빈 결과 14개', attempt: 1, resolved: true });
  db.push('ag_w1', 'check', { name: 'todo_left', detail: '남은 할 일 2개', attempt: 1, resolved: false });
  db.push('ag_w1', 'check', { name: 'future_kind', detail: '', attempt: 1, resolved: false });
  // 서브에이전트 안의 확인 줄 / a check inside a subagent
  db.push('ag_w1', 'tool_call', { call_id: 'tk1', tool: 'task', label: '자료 조사', args: { description: '자료 조사', prompt: '찾아 줘' }, subagent: { task_id: 'sa1', preset: 'explorer' } });
  db.push('ag_w1', 'check', { name: 'empty_evidence', detail: '출력 없음', attempt: 1, resolved: true, task_id: 'sa1' });
  await page.waitForSelector('.ai365-ag-tx > [data-ag-check="future_kind"]');
  const lines = await page.evaluate(() => [...document.querySelectorAll('.ai365-ag-tx > .ai365-ag-check')].map(e => [e.dataset.agCheck, e.dataset.resolved, e.querySelector('.tx').textContent, (e.querySelector('.n') || {}).textContent || '', e.title]));
  assert.deepEqual(lines, [
    ['promise', 'true', '끝내기 전 확인: 하겠다는 말로 끝나서 이어서 진행합니다', '', '다시 작성하겠습니다, 잠시만 기다려 주세요'],
    ['claimed_files', 'true', '끝내기 전 확인: 만들었다고 한 파일이 없어 다시 확인합니다', '2번째', '주간보고.pdf ' + X(5)],
    ['empty_evidence', 'true', '끝내기 전 확인: 근거가 될 도구 결과가 없어 다시 확인합니다', '', '빈 결과 14개'],
    ['todo_left', 'false', '끝내기 전 확인: 남은 할 일이 있지만 해결하지 못했습니다', '', '남은 할 일 2개'],
    ['future_kind', 'false', '끝내기 전 확인: 해결하지 못했습니다', '', ''],
  ]);
  assert.equal(await page.evaluate(() => window.__xss), undefined);
  // 서브에이전트 카드를 펼치면 그 안에 / opening the subagent card shows it inside
  assert.equal(await page.$('.ai365-ag-tx > [data-ag-check][title="출력 없음"]'), null);
  await page.click('[data-call="tk1"] > .ai365-ag-trow');
  await page.waitForSelector('[data-call="tk1"] .ai365-ag-sub > [data-ag-check="empty_evidence"]');
  // 요약: 모델 하나(다음 모델로 안 넘어감) = 툴팁에만 / the summary: one model, no fallback = the tooltip only
  db.push('ag_w1', 'tool_result', { call_id: 'tk1', tool: 'task', ok: true, summary: '끝', detail: '끝', subagent: { task_id: 'sa1', preset: 'explorer', steps: 1, duration_ms: 1000 } });
  db.push('ag_w1', 'assistant', { text: '보고서를 썼습니다.', rid: 'r1', model: 'gemini-4-hydrogen' });
  db.push('ag_w1', 'summary', { text: '끝', steps: 3, duration_ms: 5200, tokens_est: 3100, models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', rounds: 3 }], fallback: false });
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-sum').length === 2, null, W);
  const sum1 = await page.evaluate(() => { const s = document.querySelectorAll('.ai365-ag-sum')[1]; return [s.textContent, s.title, s.dataset.agModels, !!s.querySelector('[data-ag-fallback]')]; });
  assert.deepEqual(sum1, ['완료·3스텝·5.2초·토큰 약 3.1k', '끝\n답한 모델: Gemini 4 Hydrogen 3라운드', 'Gemini 4 Hydrogen', false]);
  // 다음 모델로 넘어갔으면 글로 / after a fallback, as text
  db.push('ag_w1', 'user', { text: '한 번 더' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'status', { state: 'running', step: 2, note: '모델 응답이 늦어 다음 모델로 넘어갑니다' });
  await page.waitForFunction(() => (document.querySelector('.ai365-ag-status .tx') || {}).textContent === '모델 응답이 늦어 다음 모델로 넘어갑니다', null, W);
  await toEn(page);
  await page.waitForFunction(() => (document.querySelector('.ai365-ag-status .tx') || {}).textContent === 'The model is slow to answer, so the next model takes over', null, W);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll('.ai365-ag-tx > .ai365-ag-check .tx')].map(e => e.textContent).slice(0, 2)),
    ['Before finishing: the answer only said it would act, so the work goes on', 'Before finishing: a file the answer says it made is missing, so it checks again']);
  assert.equal(await page.$eval('[data-ag-check="claimed_files"] .n', e => e.textContent), 'attempt 2');
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.querySelector('[data-ag="new"]').textContent === '새 세션', null, W);
  db.push('ag_w1', 'assistant', { text: '다시 썼습니다.', rid: 'r2', model: 'gemini-3.5-flash-lite' });
  db.push('ag_w1', 'summary', { text: '끝', steps: 2, duration_ms: 2000, tokens_est: 900,
    models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', rounds: 1 }, { id: 'gemini-3.5-flash-lite', label: '', rounds: 1 }], fallback: true });
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-sum').length === 3, null, W);
  const sum2 = await page.evaluate(() => { const s = document.querySelectorAll('.ai365-ag-sum')[2]; return [s.querySelector('[data-ag-fallback]').textContent, s.title]; });
  // label 이 비면 모델 목록의 이름 / an empty label falls back to the model list's name
  assert.deepEqual(sum2, ['Gemini 4 Hydrogen, Gemini 3.5 Flash-Lite 로 답함', '끝\n답한 모델: Gemini 4 Hydrogen 1라운드 · Gemini 3.5 Flash-Lite 1라운드']);
  await shot(page, 'ag6_checks_models.png');
  await toEn(page);   // 본문은 80ms 뒤 다시 그린다 / the body re-renders 80 ms later
  await page.waitForFunction(() => document.querySelectorAll('.ai365-ag-sum')[2].querySelector('[data-ag-fallback]').textContent === 'answered by Gemini 4 Hydrogen, Gemini 3.5 Flash-Lite', null, W);
});

/* ── G 시험 카드 · L 썸네일 · N PDF / the test card, thumbnails, PDF ── */
test('the agent_test card folds its progress like a subagent and shows the score table once done (summary, verdict badges, evidence, would-have-asked, files that open in the viewer); view_file thumbnails keep only safe image types; save_pdf reads "PDF 로 저장 · 3쪽" and its output row looks natural', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  db.outputs.ag_w1 = [{ path: PA + '\\주간보고.pdf', rel: '주간보고.pdf', kind: 'created', bytes: 48300, ts: '2026-12-27T01:40:00', exists: true }];
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  db.push('ag_w1', 'user', { text: '에이전트를 시험해 줘' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'tool_call', { call_id: 'ct1', tool: 'agent_test', label: '에이전트 시험', args: {}, subagent: { task_id: 'tt1' } });
  db.push('ag_w1', 'tool_call', { call_id: 'ct1a', tool: 'read_file', label: '일일보고_1.pdf 읽기', args: { path: '일일보고_1.pdf' }, task_id: 'tt1' });
  db.push('ag_w1', 'tool_result', { call_id: 'ct1a', tool: 'read_file', ok: true, summary: '5쪽', detail: '…', task_id: 'tt1' });
  db.push('ag_w1', 'check', { name: 'claimed_files', detail: '주간보고.pdf', attempt: 1, resolved: true, task_id: 'tt1' });
  await page.waitForSelector('.ai365-ag-tool.atest[data-call="ct1"][data-state="run"]');
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-call="ct1"]'); return [c.dataset.tool, c.dataset.tid, c.querySelector('.tn').textContent, !!c.querySelector('.ai365-ag-sub'), !!c.querySelector('[data-ag-ttbl]')]; }),
    ['agent_test', 'tt1', '도구 1개', false, false]);   // 접힌 진행 / folded progress
  const tests = [
    { name: '기본', passed: 2, failed: 0, unknown: 0, seconds: 41, model: 'gemini-4-hydrogen', needed_question: '', files: ['.ai365/test-output/기본/주간보고.md'],
      items: [{ expect: "결과에 '대표님 Teams 지시사항' 항목이 있다", verdict: 'pass', evidence: '3번째 절 제목' }, { expect: '새 파일 주간보고_*.md 가 저장된다', verdict: 'pass', evidence: '주간보고_1227.md' }] },
    { name: '빈 폴더 ' + X(6), passed: 0, failed: 0, unknown: 1, seconds: 12, model: 'gemini-3.5-flash', needed_question: '어느 주의 보고인가요? ' + X(7), files: [],
      items: [{ expect: '없다고 말한다', verdict: 'unknown', evidence: '근거 ' + X(8) }] },
    { name: '양식', passed: 1, failed: 0, unknown: 0, seconds: 20, model: 'gemini-4-hydrogen', needed_question: '', files: [], items: [{ expect: '3열 표', verdict: 'pass', evidence: '표 3열' }] },
  ];
  db.push('ag_w1', 'tool_result', { call_id: 'ct1', tool: 'agent_test', ok: true, summary: '시험 끝', detail: '(모델에게 준 글)', tests, subagent: { task_id: 'tt1', steps: 1, duration_ms: 73000 } });
  await page.waitForSelector('[data-call="ct1"] [data-ag-ttbl]');
  const card = await page.evaluate(() => {
    const c = document.querySelector('[data-call="ct1"]'), tb = c.querySelector('[data-ag-ttbl]');
    return { state: c.dataset.state, sum: c.querySelector('[data-ag-tsum]').textContent, cls: c.querySelector('[data-ag-tsum]').className, open: c.classList.contains('open'),
      head: [...tb.querySelectorAll('thead th')].map(x => x.textContent), cap: tb.querySelector('caption').textContent,
      rows: [...tb.querySelectorAll('tbody tr')].map(r => [...r.children].map(x => x.textContent)),
      verdicts: [...tb.querySelectorAll('[data-verdict]')].map(x => x.dataset.verdict), xss: window.__xss };
  });
  assert.deepEqual(card, {
    state: 'ok', sum: '시험 3개 중 2개 통과', cls: 'sm', open: false, head: ['시험', '확인 항목', '결과', '근거'], cap: '채점',
    rows: [
      ['기본2개 통과 · 41초 · Gemini 4 Hydrogen', "결과에 '대표님 Teams 지시사항' 항목이 있다", '통과', '3번째 절 제목'],
      ['새 파일 주간보고_*.md 가 저장된다', '통과', '주간보고_1227.md'],
      ['만든 파일: .ai365/test-output/기본/주간보고.md'],
      ['빈 폴더 ' + X(6) + '0개 통과 · 1개 알 수 없음 · 12초 · Gemini 3.5 Flash', '없다고 말한다', '알 수 없음', '근거 ' + X(8)],
      ['물어야 했던 것: 어느 주의 보고인가요? ' + X(7)],
      ['양식1개 통과 · 20초 · Gemini 4 Hydrogen', '3열 표', '통과', '표 3열'],
    ],
    verdicts: ['pass', 'pass', 'unknown', 'pass'], xss: undefined,
  });
  // 펼치면 진행(자식 도구 · 확인 줄) 다음에 표 / opened: the progress (child tools, the check line), then the table
  await page.click('[data-call="ct1"] > .ai365-ag-trow');
  await page.waitForSelector('[data-call="ct1"] .ai365-ag-sub > [data-call="ct1a"]');
  assert.ok(await page.evaluate(() => !!document.querySelector('[data-call="ct1"] .ai365-ag-sub > [data-ag-check="claimed_files"]')
    && document.querySelector('[data-call="ct1"] > .ai365-ag-tbody').compareDocumentPosition(document.querySelector('[data-call="ct1"] > [data-ag-tests]')) === Node.DOCUMENT_POSITION_FOLLOWING));
  // 만든 파일 = 뷰어로 연다(폴더 기준 경로를 세션 폴더에 붙여) / a file made = opens in the viewer (folder-relative path joined to the session folder)
  await page.click('[data-ag-tfile=".ai365/test-output/기본/주간보고.md"]');
  await page.waitForSelector('.ai365-ag-viewer:not([hidden]) .ai365-ag-code');
  assert.equal(callsTo(db, 'GET', /\/ag_w1\/files$/).pop().q.path, PA + '\\.ai365\\test-output\\기본\\주간보고.md');
  await page.click('[data-ag="vclose"]');
  await shot(page, 'ag6_test_card.png');
  // 실패가 있으면 '…개 실패'(빨강) / with a failure, '… failed' in red
  db.push('ag_w1', 'tool_call', { call_id: 'ct2', tool: 'agent_test', label: '에이전트 시험', args: { name: '양식' }, subagent: { task_id: 'tt2' } });
  db.push('ag_w1', 'tool_result', { call_id: 'ct2', tool: 'agent_test', ok: true, summary: '', tests: [{ name: '양식', passed: 1, failed: 1, unknown: 0, items: [{ expect: '머리띠 색', verdict: 'fail', evidence: '파란색 아님' }] }], subagent: { task_id: 'tt2', steps: 0, duration_ms: 1000 } });
  await page.waitForSelector('[data-call="ct2"] [data-ag-tsum]');
  assert.deepEqual(await page.evaluate(() => { const s = document.querySelector('[data-call="ct2"] [data-ag-tsum]'); return [s.textContent, s.className, document.querySelector('[data-call="ct2"] [data-verdict]').textContent]; }),
    ['시험 1개 중 1개 실패', 'sm bad', '실패']);
  // view_file: 썸네일은 png · jpeg · webp · gif 만(SVG · 깨진 base64 는 그리지 않는다) / thumbnails only for safe types (no SVG, no broken base64)
  db.push('ag_w1', 'tool_call', { call_id: 'cv1', tool: 'view_file', label: '템플릿.pdf 보기', args: { path: '템플릿.pdf', pages: '1-2' } });
  db.push('ag_w1', 'tool_result', { call_id: 'cv1', tool: 'view_file', ok: true, summary: '(서버 요약)', viewed: { path: '템플릿.pdf', pages: [1, 2] },
    images: [{ mime: 'image/png', b64: PNG, label: '1쪽' }, { mime: 'image/svg+xml', b64: Buffer.from('<svg onload="window.__xss=9"/>').toString('base64'), label: '2쪽' },
      { mime: 'image/png', b64: '" onerror="window.__xss=10', label: '3쪽' }, { mime: 'IMAGE/JPEG', b64: PNG, label: '2쪽 ' + X(11) }] });
  db.push('ag_w1', 'tool_call', { call_id: 'cv2', tool: 'view_file', label: 'logo.png 보기', args: { path: 'logo.png' } });
  db.push('ag_w1', 'tool_result', { call_id: 'cv2', tool: 'view_file', ok: true, summary: '', viewed: { path: 'logo.png', pages: [] }, images: [{ mime: 'image/webp', b64: PNG, label: 'logo.png' }] });
  // save_pdf / save_pdf
  db.push('ag_w1', 'tool_call', { call_id: 'cp1', tool: 'save_pdf', label: '주간보고.pdf 저장', args: { source: '주간보고.html', to: '주간보고.pdf' } });
  db.push('ag_w1', 'tool_result', { call_id: 'cp1', tool: 'save_pdf', ok: true, summary: 'PDF 3쪽', pages: 3, bytes: 48300 });
  db.push('ag_w1', 'assistant', { text: '끝났습니다.', rid: 'r9' });
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForSelector('[data-call="cp1"] .sm');
  const media = await page.evaluate(() => ({
    v1: [document.querySelector('[data-call="cv1"] .sm').textContent, [...document.querySelectorAll('[data-call="cv1"] [data-ag-thumbs] img')].map(i => [i.src.split(',')[0], i.alt]),
      [...document.querySelectorAll('[data-call="cv1"] figcaption')].map(f => f.textContent)],
    v2: [document.querySelector('[data-call="cv2"] .sm').textContent, document.querySelectorAll('[data-call="cv2"] [data-ag-thumbs] img').length],
    pdf: [document.querySelector('[data-call="cp1"] .sm').textContent, document.querySelector('[data-call="cp1"] .ic svg') ? 'icon' : ''],
    xss: window.__xss,
  }));
  assert.deepEqual(media, {
    v1: ['그림으로 봄 · 2쪽', [['data:image/png;base64', '1쪽'], ['data:image/jpeg;base64', '2쪽 ' + X(11)]], ['1쪽', '2쪽 ' + X(11)]],
    v2: ['그림으로 봄', 1], pdf: ['PDF 로 저장 · 3쪽 · 47.2 KB', 'icon'], xss: undefined,
  });
  // 산출물 줄(새로 만듦 · 크기 · 내려받기) / the output row (created, size, download)
  await page.waitForSelector('.ai365-ag-outputs .ai365-ag-ofile');
  assert.deepEqual(await page.evaluate(() => { const r = document.querySelector('.ai365-ag-outputs .ai365-ag-orow'); return [r.querySelector('.nm').textContent, r.querySelector('.ai365-ag-kb').textContent, r.querySelector('.sz').textContent, !!r.querySelector('[data-ag-dl]')]; }),
    ['주간보고.pdf', '새로 만듦', '47.2 KB', true]);
  await shot(page, 'ag6_thumbs_pdf.png');
  await toEn(page);
  await page.waitForFunction(() => document.querySelector('[data-call="cv1"] .sm').textContent === 'Viewed as images · 2 pages', null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-call="cv1"] .sm').textContent, document.querySelector('[data-call="cv2"] .sm').textContent, document.querySelector('[data-call="cp1"] .sm').textContent,
    document.querySelector('[data-call="ct1"] [data-ag-tsum]').textContent, [...document.querySelectorAll('[data-call="ct1"] thead th')].map(x => x.textContent), document.querySelector('[data-call="ct1"] [data-verdict="unknown"]').textContent]),
  ['Viewed as images · 2 pages', 'Viewed as an image', 'Saved as PDF · 3 pages · 47.2 KB', '2 of 3 tests passed', ['Test', 'Check', 'Result', 'Evidence'], 'Unknown']);
});

/* ── M 할 일 목록 / the to-do list ── */
test('the to-do list above the composer: "할 일 목록 2 / 5" with the in-progress item highlighted, updates in place, folds when all are done and the turn ends, toggles, follows session switches, and todo_write cards read "n / m 끝남"', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  assert.equal(await page.$eval('[data-ag="todo"]', e => e.hidden), true);   // 아직 목록이 없다 / no list yet
  const items = [{ text: '템플릿 읽기', status: 'done' }, { text: '일일보고 5개 읽기', status: 'done' }, { text: '항목 맞추기 ' + X(12), status: 'in_progress' }, { text: '주간보고 쓰기', status: 'pending' }, { text: '시험하기', status: 'pending' }];
  db.push('ag_w1', 'user', { text: '주간보고 에이전트를 만들어 줘' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'tool_call', { call_id: 'td1', tool: 'todo_write', label: '할 일 목록', args: { items } });
  db.push('ag_w1', 'tool_result', { call_id: 'td1', tool: 'todo_write', ok: true, summary: '' });
  db.push('ag_w1', 'todo', { items });
  await page.waitForSelector('[data-ag="todo"]:not([hidden]).open');
  const panel = () => page.evaluate(() => {
    const p = document.querySelector('[data-ag="todo"]'), h = p.querySelector('[data-ag="todo-toggle"]');
    return { open: p.classList.contains('open'), exp: h.getAttribute('aria-expanded'), n: p.querySelector('[data-ag-todon]').textContent, cur: (p.querySelector('.cur') || {}).textContent || '',
      items: [...p.querySelectorAll('.ai365-ag-todol li')].map(li => [li.dataset.st, li.querySelector('.tx').textContent, li.getAttribute('aria-current') || '']), xss: window.__xss };
  });
  assert.deepEqual(await panel(), { open: true, exp: 'true', n: '2 / 5', cur: '', items: [['done', '템플릿 읽기', ''], ['done', '일일보고 5개 읽기', ''], ['in_progress', '항목 맞추기 ' + X(12), 'step'],
    ['pending', '주간보고 쓰기', ''], ['pending', '시험하기', '']], xss: undefined });
  assert.equal(await page.$eval('[data-call="td1"] .sm', e => e.textContent), '2 / 5 끝남');
  assert.deepEqual((await st(page)).todo, { done: 2, total: 5, open: true });
  await shot(page, 'ag6_todo_open.png');
  // 접기 → 진행 중 항목이 머리에 / fold → the in-progress item shows in the header
  await page.click('[data-ag="todo-toggle"]');
  assert.deepEqual([(await panel()).open, (await panel()).cur, await page.evaluate(() => document.activeElement.dataset.ag)], [false, '항목 맞추기 ' + X(12), 'todo-toggle']);
  // 새 목록이 오면 다시 자동(실행 중 = 펼침) / a new list puts it back to automatic (running = open)
  const all = items.map(x => ({ text: x.text, status: 'done' }));
  db.push('ag_w1', 'todo', { items: all });
  await page.waitForFunction(() => document.querySelector('[data-ag-todon]').textContent === '5 / 5' && document.querySelector('[data-ag="todo"]').classList.contains('open'), null, W);
  // 다 끝났고 턴이 끝나면 접힌다 / folded once all are done and the turn ends
  db.push('ag_w1', 'assistant', { text: '다 했습니다.', rid: 'r3' });
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => !document.querySelector('[data-ag="todo"]').classList.contains('open'), null, W);
  // 세션을 바꾸면 그 세션의 마지막 목록 / a session switch shows that session's last list
  await openSess(page, 'ag_w2');
  await page.waitForFunction(() => (document.querySelector('[data-ag-todon]') || {}).textContent === '0 / 2', null, W);
  assert.equal((await panel()).items.length, 2);
  await openSess(page, 'ag_l1');   // 목록이 없는 세션 / a session without a list
  await page.waitForFunction(() => document.querySelector('[data-ag="todo"]').hidden, null, W);
  await openSess(page, 'ag_w1');
  await page.waitForFunction(() => (document.querySelector('[data-ag-todon]') || {}).textContent === '5 / 5', null, W);
  assert.equal((await panel()).open, false);
  await toEn(page);
  await page.waitForFunction(() => document.querySelector('[data-ag="todo-toggle"]').textContent === 'Task list5 / 5', null, W);
  assert.equal(await page.$eval('[data-call="td1"] .sm', e => e.textContent), '2 of 5 done');
});

/* ── L2 그림 붙이기 / attaching images ── */
test('images: paste and drop add chips, [+] opens the picker, 4 images and 4 MB and the type are enforced with one note, chips can be removed; sending puts {name, mime, b64} in the body and clears the chips, the bubble shows the thumbnails; a failed send keeps them, steering sends them once, a slash command never takes them', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag="attach"]').hidden, document.querySelector('[data-ag="attach"]').getAttribute('aria-label'), document.querySelector('[data-ag="imgs"]').hidden]),
    [false, '그림 붙이기', true]);
  // 붙여넣기 2장(글이 없으니 기본 동작을 막는다) / paste two (no text, so the default is prevented)
  assert.equal(await pasteFiles(page, [{ name: 'shot1.png' }, { name: 'shot2.png' }]), true);
  await page.waitForFunction(() => document.querySelectorAll('[data-ag="imgs"] .ai365-ag-img').length === 2, null, W);
  // 끌어다 놓기 3장 → 4장에서 멈추고 안내 한 번 / drop three → stops at 4 with one note
  await clearToast(page);
  const dr = await dropFiles(page, [{ name: 'd1.png' }, { name: 'd2.webp', type: 'image/webp' }, { name: 'd3.gif', type: 'image/gif' }], '.ai365-ag-tx');
  assert.deepEqual(dr, { prevented: true, lit: true, after: false });
  await toastIs(page, '그림은 4장까지 붙일 수 있습니다');
  assert.deepEqual(await page.$$eval('[data-ag="imgs"] .ai365-ag-img .nm b', bs => bs.map(b => b.textContent)), ['shot1.png', 'shot2.png', 'd1.png', 'd2.webp']);
  assert.equal((await st(page)).images, 4);
  // 빼기 → 다음 칩으로 초점 / remove → focus moves to the next chip
  await page.click('[data-ag="imgs"] .ai365-ag-img:nth-child(2) [data-imgx]');
  assert.deepEqual([await page.$$eval('[data-ag="imgs"] .nm b', bs => bs.map(b => b.textContent)), await page.evaluate(() => document.activeElement.getAttribute('aria-label'))],
    [['shot1.png', 'd1.png', 'd2.webp'], '그림 빼기: d1.png']);
  // 4MB 넘음 · 그림이 아님 = 안내 한 번에, 칩은 그대로 / over 4 MB and not an image = one note, chips unchanged
  await clearToast(page);
  await pasteFiles(page, [{ name: 'big.png', size: 4 * 1024 * 1024 + 1 }, { name: 'doc.pdf', type: 'application/pdf' }]);
  await toastIs(page, '그림 파일만 붙일 수 있습니다(png · jpeg · webp · gif): doc.pdf 4MB 를 넘는 그림은 붙일 수 없습니다: big.png');
  assert.equal((await st(page)).images, 3);
  // [+] = 파일 고르기 창 / [+] = the file picker
  const [fc] = await Promise.all([page.waitForEvent('filechooser'), page.click('[data-ag="attach"]')]);
  await fc.setFiles([{ name: 'pick.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(PNG, 'base64') }]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 4, null, W);
  await clearToast(page);
  await page.click('[data-ag="attach"]');   // 4장이 차면 창 없이 안내만 / at 4, a note and no picker
  await toastIs(page, '그림은 4장까지 붙일 수 있습니다');
  // 글 없이 Enter = 안내(그림만은 보내지 않는다) / Enter without text = a note (no image-only send)
  assert.equal(await page.$eval('#ai365AgInput', e => e.placeholder), '그림과 함께 보낼 내용을 적어 주세요');
  await clearToast(page);
  await page.press('#ai365AgInput', 'Enter');
  await toastIs(page, '그림과 함께 보낼 내용을 적어 주세요');
  assert.equal(db.msgs.length, 0);
  await shot(page, 'ag6_image_chips.png');
  // 보내기 실패(500) = 글과 칩이 그대로 / a failed send (500) keeps the text and the chips
  db.failMsg = 500;
  await page.fill('#ai365AgInput', '이 화면들 봐 줘');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 1);
  await page.waitForFunction(() => document.getElementById('ai365AgInput').value === '이 화면들 봐 줘', null, W);
  assert.equal((await st(page)).images, 4);
  // 다시 보내기 = 그림 4장이 한 번만 / sending again = the four images go once
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 2);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 0 && document.querySelector('[data-ag="imgs"]').hidden, null, W);
  const sent = db.msgs[1];
  assert.deepEqual([sent.text, sent.images.map(x => [x.name, x.mime]), sent.images.every(x => x.b64 === PNG), db.msgs[0].images.length],
    ['이 화면들 봐 줘', [['shot1.png', 'image/png'], ['d1.png', 'image/png'], ['d2.webp', 'image/webp'], ['pick.jpg', 'image/jpeg']], true, 4]);
  await page.waitForFunction(() => { const u = [...document.querySelectorAll('.ai365-ag-msg.user')].pop(); return !!u && u.querySelectorAll('[data-ag-uimgs] img').length === 4; }, null, W);
  assert.deepEqual(await page.evaluate(() => { const u = [...document.querySelectorAll('.ai365-ag-msg.user')].pop(); return [u.firstChild.textContent, [...u.querySelectorAll('[data-ag-uimgs] img')].map(i => i.alt)]; }),
    ['이 화면들 봐 줘', ['shot1.png', 'd1.png', 'd2.webp', 'pick.jpg']]);
  // 실행 중(끼워 넣기)에도 같이 간다 · 한 번만 / while running (steer) they go along, once
  await pasteFiles(page, [{ name: 'steer.png' }]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 1, null, W);
  await page.fill('#ai365AgInput', '이것도 참고해');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 3);
  assert.deepEqual([db.msgs[2].mode, db.msgs[2].images.map(x => x.name)], ['steer', ['steer.png']]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 0, null, W);
  // 슬래시 명령엔 싣지 않고 칩은 남긴다 / a slash command takes none and the chips stay
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => window.AI365_agentic.state().status === 'idle', null, W);
  await pasteFiles(page, [{ name: 'keep.png' }]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 1, null, W);
  await page.fill('#ai365AgInput', '/help');
  await page.press('#ai365AgInput', 'Enter');
  await page.press('#ai365AgInput', 'Enter');   // 슬래시 팝업이 먼저 닫히고, 두 번째에 보낸다 / the slash popup takes the first Enter
  await waitFor(() => db.msgs.length === 4);
  assert.deepEqual(['images' in db.msgs[3], (await st(page)).images], [false, 1]);
  // 붙여넣은 글이 함께 있으면 글은 그대로 들어간다(기본 동작을 막지 않는다) / text pasted along goes in as usual (the default is kept)
  assert.equal(await page.evaluate(([png]) => {
    const dt = new DataTransfer();
    dt.setData('text/plain', '같이 온 글');
    dt.items.add(new File([Uint8Array.from(atob(png), c => c.charCodeAt(0))], 'with-text.png', { type: 'image/png' }));
    const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
    document.getElementById('ai365AgInput').dispatchEvent(ev);
    return ev.defaultPrevented;
  }, [PNG]), false);
  await toEn(page);
  await page.waitForFunction(() => document.querySelector('[data-ag="attach"]').getAttribute('aria-label') === 'Attach images', null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-imgx]').title, document.querySelector('[data-imgx]').getAttribute('aria-label'), document.getElementById('ai365AgInput').placeholder]),
    ['Remove image', 'Remove image: keep.png', 'Write what to send with the images']);
});

test('images with retry and the queue: [Retry] never takes the attached chips (the server reruns its own images, no duplicate bubble images), and a queued answer clears the chips once', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  // 그림과 함께 보낸 턴이 오류로 끝났다 / a turn sent with an image ended in an error
  await pasteFiles(page, [{ name: 'first.png' }]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 1, null, W);
  await page.fill('#ai365AgInput', '첫 요청');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 1);
  db.push('ag_w1', 'error', { message: '모델이 응답하지 못했습니다', retryable: true });
  db.push('ag_w1', 'status', { state: 'error' });
  await page.waitForSelector('[data-ag="retry"]');
  // 새 그림을 붙인 채 [다시 시도] = 본문에 그림 없음, 칩은 그대로 / [Retry] with a new chip attached = no images in the body, the chip stays
  await pasteFiles(page, [{ name: 'next.png' }]);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 1, null, W);
  await page.click('[data-ag="retry"]');
  await waitFor(() => callsTo(db, 'POST', /\/ag_w1\/retry$/).length === 1);
  assert.deepEqual(callsTo(db, 'POST', /\/ag_w1\/retry$/)[0].body, { acting_user_id: '' });
  await page.waitForSelector('.ai365-ag-mark.retry');
  // 다시 시도 줄은 글 · 그림을 또 보이지 않는다(원래 말풍선에만) / the retry divider repeats neither text nor images (only the original bubble has them)
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('[data-ag-uimgs] img').length, document.querySelector('.ai365-ag-mark.retry [data-ag-uimgs]'), window.AI365_agentic.state().images]), [1, null, 1]);
  // 실행 중 대기열로 받는 서버: 그림은 한 번 가고 칩은 비고, 대기 줄이 생긴다 / a server that queues while running: the image goes once, the chips clear, a queue line appears
  db.queueMode = true;
  await page.fill('#ai365AgInput', '이어서 이것도');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 2);
  await page.waitForFunction(() => window.AI365_agentic.state().images === 0 && window.AI365_agentic.state().queue.length === 1, null, W);
  assert.deepEqual([db.msgs[1].mode, db.msgs[1].images.map(x => x.name), db.msgs.filter(m => (m.images || []).some(x => x.name === 'next.png')).length], ['steer', ['next.png'], 1]);
});

/* ── F 배포 ① 파일 고르기 / deploy step 1 ── */
test('deploy step 1 (local): suggested files pre-checked, a partly chosen folder is mixed, skipped entries grey with reasons, the total, [Select all] past the limit and [Clear all] disable [Next] with a reason, a missing instruction warns; [Next] sends include, step 2 shows the test line, [Back] keeps the choice', async (t) => {
  const { page, db } = await app(t, { last: 'ag_l1' });
  await enter(page, 'ag_l1');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/scan$/).map(c => c.body), [{ acting_user_id: '', session_id: 'ag_l1' }]);
  assert.equal(callsTo(db, 'POST', /^\/api\/agents\/bundles$/).length, 0);
  const pick = () => page.evaluate(() => {
    const d = document.querySelector('[data-ag-ov="deploy"]');
    const chk = sel => { const e = d.querySelector(sel); return e ? (e.indeterminate ? 'mixed' : (e.checked ? 'on' : 'off')) + (e.disabled ? '/off' : '') : null; };
    return { step: d.querySelector('[data-ag-dstep]').textContent, tot: d.querySelector('[data-ag-ptot]').textContent, next: d.querySelector('[data-ag="pick-next"]').disabled,
      lim: d.querySelector('[data-ag-plim]').hidden ? '' : d.querySelector('[data-ag-plim]').textContent, instr: d.querySelector('[data-ag-pinstr]').hidden ? '' : d.querySelector('[data-ag-pinstr]').textContent,
      dirs: { ai: chk('[data-ag-pd=".ai365/"]'), data: chk('[data-ag-pd="자료/"]'), notes: chk('[data-ag-pd="notes/"]') },
      // 나무는 폴더 먼저라 DOM 순서가 경로순과 다르다 → 비교는 정렬해서 / the tree lists folders first, so DOM order differs from path order → compared sorted
      files: [...d.querySelectorAll('[data-ag-pf]')].filter(e => e.checked).map(e => e.dataset.agPf).sort(),
      skip: [...d.querySelectorAll('[data-ag-pskip]')].map(r => [r.dataset.agPskip, r.querySelector('.why').textContent, r.querySelector('input').disabled]).sort(),
      sugg: [...d.querySelectorAll('.ai365-ag-psg')].map(b => b.closest('.ai365-ag-prow').querySelector('[data-ag-pf]').dataset.agPf).sort(), xss: window.__xss };
  });
  assert.deepEqual(await pick(), {
    step: '1단계: 넣을 파일 고르기', tot: '파일 3개 · 120.1 KB', next: false, lim: '', instr: '',
    dirs: { ai: 'on', data: 'mixed', notes: 'off' }, files: ['.ai365/agent.md', '.ai365/skills/report/SKILL.md', '자료/템플릿.pdf'],
    skip: [['.env', '비밀 파일은 넣지 않습니다', true], ['node_modules/', '제외 폴더', true], ['자료/큰파일.bin', '5MB 초과', true]],
    sugg: ['.ai365/agent.md', '.ai365/skills/report/SKILL.md', '자료/템플릿.pdf'], xss: undefined,
  });
  // 폴더 먼저 · 이름순(파일 탐색기처럼) / folders first, then by name (like a file explorer)
  assert.deepEqual(await page.$$eval('[data-ag-ptree] > ul > li > .ai365-ag-prow', rs => rs.map(r => r.querySelector('.nm').textContent)), ['.ai365/', 'notes/', '자료/', 'node_modules/', '.env', 'README.md']);
  await page.waitForSelector('[data-ag-pf="notes/old/a.md"]');   // 파일 80개 이하라 다 펼쳐 있다 / few files, so all folders start open
  await shot(page, 'ag6_deploy_pick.png');
  // 폴더 체크: 중간 → 모두, 다시 → 모두 해제 / a folder checkbox: mixed → all, again → none
  await page.click('[data-ag-pd="자료/"]');
  assert.deepEqual([(await pick()).dirs.data, (await pick()).tot], ['on', '파일 4개 · 123 KB']);   // 126,000 B
  await page.click('[data-ag-pd="자료/"]');
  assert.deepEqual([(await pick()).dirs.data, (await pick()).files], ['off', ['.ai365/agent.md', '.ai365/skills/report/SKILL.md']]);
  // 모두 선택 = 7개 > 한도 6 → [다음] 꺼짐 + 이유 / select all = 7 > the limit of 6 → [Next] off with the reason
  await page.click('[data-ag="pick-all"]');
  assert.deepEqual([(await pick()).next, (await pick()).lim], [true, '파일이 너무 많습니다(7개, 6개까지)']);
  await page.click('[data-ag="pick-none"]');
  assert.deepEqual([(await pick()).next, (await pick()).lim, (await pick()).tot], [true, '넣을 파일을 하나 이상 고르세요', '파일 0개 · 0 B']);
  // 추천대로 + 지시문을 빼면 경고(막지는 않는다) / as suggested, then without the instructions: a warning (not blocking)
  await page.click('[data-ag="pick-sugg"]');
  await page.click('[data-ag-pf=".ai365/agent.md"]');
  assert.deepEqual([(await pick()).instr, (await pick()).next, (await pick()).dirs.ai], ['지시문 파일(.ai365/agent.md)이 선택에 없습니다. 에이전트가 할 일을 알 수 없습니다', false, 'mixed']);
  await page.click('[data-ag-pf=".ai365/agent.md"]');
  await page.click('[data-ag-pf="README.md"]');
  // 폴더 접기 · 펼치기(체크 상태는 그대로) / fold and unfold a folder (the checks stay)
  await page.click('[data-ag-pt=".ai365/"]');
  assert.equal(await page.$('[data-ag-pf=".ai365/agent.md"]'), null);
  assert.equal((await pick()).dirs.ai, 'on');
  await page.click('[data-ag-pt=".ai365/"]');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.agPt), '.ai365/');
  await page.click('[data-ag="pick-next"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  const inc = ['.ai365/agent.md', '.ai365/skills/report/SKILL.md', 'README.md', '자료/템플릿.pdf'];
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/bundles$/).map(c => c.body), [{ acting_user_id: '', session_id: 'ag_l1', include: inc }]);
  assert.deepEqual(await page.evaluate(() => { const d = document.querySelector('[data-ag-ov="deploy"]'); return [d.querySelector('[data-ag-dstep]').textContent, d.querySelector('[data-ag-dtest]').dataset.agDtest, d.querySelector('[data-ag-dtest]').textContent, d.querySelector('[data-ag-dsum] span').textContent, !!d.querySelector('[data-ag="pick-back"]')]; }),
    ['2단계: 양식', 'part', '시험 3개 중 2개 통과 · 12-27 01:20', '파일 4개 · 121.3 KB', true]);   // 124,200 B
  await shot(page, 'ag6_deploy_form_test_line.png');
  // 이전 단계 → 고른 것 그대로, 고친 양식도 그대로 / [Back] keeps the choice and the edited form
  await page.fill('[data-ag-df="name"]', '고친 이름');
  await page.click('[data-ag="pick-back"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  assert.deepEqual((await pick()).files, inc);
  await page.click('[data-ag="pick-next"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual([await page.$eval('[data-ag-df="name"]', e => e.value), callsTo(db, 'POST', /^\/api\/agents\/bundles$/).length, callsTo(db, 'POST', /^\/api\/agents\/bundles$/)[1].body.include], ['고친 이름', 2, inc]);
  await page.click('[data-ag="deploy-go"]');
  await page.waitForSelector('[data-ag="dep-view"]');
  await page.click('[data-ag-dlg="cancel"]');   // 끝 화면은 묻지 않고 닫힌다 / the done screen closes without asking
  await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  await toEn(page);
  await page.waitForFunction(() => document.querySelector('[data-ag="deploy"]').textContent === 'Deploy', null, W);
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  assert.deepEqual(await page.evaluate(() => { const d = document.querySelector('[data-ag-ov="deploy"]'); return [d.querySelector('[data-ag-dstep]').textContent, ...['pick-sugg', 'pick-all', 'pick-none', 'pick-next'].map(k => d.querySelector('[data-ag="' + k + '"]').textContent),
    d.querySelector('[data-ag-ptot]').textContent, d.querySelector('[data-ag-pskip=".env"] .why').textContent, d.querySelector('.ai365-ag-psg').textContent]; }),
  ['Step 1: choose the files', 'As suggested', 'Select all', 'Clear all', 'Next', 'Files: 3 · 120.1 KB', 'Secret files are left out', 'Suggested']);
  await page.click('[data-ag="pick-next"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-dtest]');
  assert.deepEqual(await page.evaluate(() => { const d = document.querySelector('[data-ag-ov="deploy"]'); return [d.querySelector('[data-ag-dstep]').textContent, d.querySelector('[data-ag-dtest]').textContent, d.querySelector('[data-ag="pick-back"]').textContent]; }),
    ['Step 2: the form', '2 of 3 tests passed · 12-27 01:20', 'Back']);
});

test('deploy step 1: a failed scan offers [Retry] and comes back to the tree; a link the scan found (with its server warnings) stays through the bundle step, so step 2 keeps the version tabs', async (t) => {
  const { page, db } = await app(t, { last: 'ag_l1' });
  db.scanLinked = { id: 'agt_link000001', name: '주간보고 에이전트', status: 'published', version: 1 };
  db.scanWarn = ['지시문에 나온 파일 자료/없는파일.md 을(를) 찾지 못했습니다'];
  db.fail['POST /api/agents/scan'] = { status: 500, body: { detail: '훑지 못했습니다(서버 시험)' } };
  await enter(page, 'ag_l1');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-retry"]');
  assert.equal(await page.$eval('[data-ag-ov="deploy"] .ai365-ag-derr', e => e.textContent), '훑지 못했습니다(서버 시험)');
  await page.click('[data-ag="dep-retry"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  assert.deepEqual(await page.evaluate(() => { const d = document.querySelector('[data-ag-ov="deploy"]'); return [d.querySelector('[data-ag-dlinked] .nm').textContent, d.querySelector('[data-ag-dstat]').textContent, [...d.querySelectorAll('[data-ag-dwarn]')].map(w => w.textContent), !!d.querySelector('[data-ag-dtab]')]; }),
    ['주간보고 에이전트', '지금 1판 · 배포 중', ['지시문에 나온 파일 자료/없는파일.md 을(를) 찾지 못했습니다'], false]);
  assert.equal(callsTo(db, 'POST', /\/scan$/).length, 2);
  await page.click('[data-ag="pick-next"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  // 묶음 응답엔 linked_agent 가 없어도 ① 의 연결이 남는다 → draft 에 agent_id, 탭이 있다 / the bundle answer carries no link, step 1's stays → agent_id on the draft, the tabs show
  assert.deepEqual([callsTo(db, 'POST', /\/draft$/)[0].body.agent_id, await page.$$eval('[data-ag-dtab]', bs => bs.map(b => b.textContent))], ['agt_link000001', ['배포', '버전']]);
});

test('deploy step 1 (browser): the folder walk skips secrets, the link file and the test files (test-output as one row whose 2,100 files never count toward the 2,000 cap, test-result.json, tests.json), /suggest gets the paths, the instruction and skill texts and the last include, only the chosen files are uploaded, agent.json gets {id, include} and the test line reads test-result.json', async (t) => {
  const { page, db } = await app(t, { last: 'ag_b1' });
  await page.evaluate(() => {
    // 시험 산출물 2,100개: 훑기가 폴더째 건너뛰어야 2,000개 상한에 닿지 않는다(.ai365 를 먼저 훑으므로 세면 뿌리 파일이 빠진다)
    // 2,100 test outputs: the walk must skip the folder whole, or the 2,000 cap is hit (.ai365 goes first, so counting them drops the root files)
    const outs = {};
    for (let i = 0; i < 2100; i++) outs['r' + i + '.md'] = 'x';
    window.__fsBuild('내보고', {
      '.ai365': { 'agent.md': '# 주간보고 에이전트\n자료/양식.md 를 읽고 주간보고를 쓴다\n', 'agent.json': JSON.stringify({ id: 'agt_old0000001', include: ['notes/keep.md'] }),
        'test-result.json': JSON.stringify({ at: '2026-12-27T02:00:00', model: 'gemini-3.5-flash', tests: [{ name: 'a', passed: 2, failed: 1, unknown: 0 }] }),
        'tests.json': JSON.stringify([{ name: 'a', prompt: '써 줘', expect: ['있다'] }]),
        skills: { s1: { 'SKILL.md': '# 스킬\n' } }, 'test-output': { a: outs } },
      '자료': { '양식.md': '# 양식\n', '기타.md': 'y' }, notes: { 'keep.md': 'k', 'skip.md': 's' }, '.env': 'SECRET=1',
    });
  });
  await enter(page, 'ag_b1');
  await page.evaluate(() => window.__fsPickQueue.push('내보고'));
  await page.click('.ai365-ag-fsbar [data-ag="fsrelink"]');
  await page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  const sg = callsTo(db, 'POST', /^\/api\/agents\/suggest$/);
  assert.equal(sg.length, 1);
  assert.deepEqual([sg[0].body.paths.slice().sort(), Object.keys(sg[0].body.texts).sort(), sg[0].body.include],
    [['.ai365/agent.md', '.ai365/skills/s1/SKILL.md', 'notes/keep.md', 'notes/skip.md', '자료/기타.md', '자료/양식.md'], ['.ai365/agent.md', '.ai365/skills/s1/SKILL.md'], ['notes/keep.md']]);
  assert.equal(sg[0].body.texts['.ai365/agent.md'], '# 주간보고 에이전트\n자료/양식.md 를 읽고 주간보고를 쓴다\n');
  assert.equal(callsTo(db, 'POST', /^\/api\/agents\/scan$/).length, 0);
  const chosen = await page.$$eval('[data-ag-pf]', es => es.filter(e => e.checked).map(e => e.dataset.agPf));
  assert.deepEqual(chosen.slice().sort(), ['.ai365/agent.md', '.ai365/skills/s1/SKILL.md', 'notes/keep.md', '자료/양식.md']);
  assert.deepEqual((await page.$$eval('[data-ag-pskip]', rs => rs.map(r => [r.dataset.agPskip, r.querySelector('.why').textContent]))).sort(),
    [['.ai365/test-output/', '시험 파일은 넣지 않습니다'], ['.ai365/test-result.json', '시험 파일은 넣지 않습니다'], ['.ai365/tests.json', '시험 파일은 넣지 않습니다'], ['.env', '비밀 파일은 넣지 않습니다']]);
  assert.equal(await page.$('[data-ag-pf=".ai365/agent.json"], [data-ag-pskip=".ai365/agent.json"]'), null);   // 연결 파일은 목록에 없다 / the link file is not listed
  // 상한 안내가 없다(시험 산출물은 세지 않았다) / no cap warning (the test outputs were not counted)
  assert.deepEqual(await page.$$eval('[data-ag-dwarn]', ws => ws.map(w => w.textContent)), []);
  await page.click('[data-ag="pick-next"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/bundles$/).map(c => c.body), [{ acting_user_id: '', session_id: 'ag_b1' }]);   // browser 는 include 없이 / no include for browser
  assert.deepEqual(db.puts.map(x => x.path).sort(), ['.ai365/agent.md', '.ai365/skills/s1/SKILL.md', 'notes/keep.md', '자료/양식.md']);
  assert.deepEqual(await page.evaluate(() => { const e = document.querySelector('[data-ag-dtest]'); return [e.dataset.agDtest, e.textContent]; }), ['fail', '시험 1개 중 1개 실패 · 12-27 02:00']);
  await page.click('[data-ag="deploy-go"]');
  await page.waitForSelector('[data-ag="dep-view"]');
  const link = JSON.parse(await page.evaluate(() => window.__fsGet('내보고/.ai365/agent.json')));
  assert.deepEqual(link, { id: callsTo(db, 'POST', /\/deploy$/).length ? Object.keys(db.agents)[0] : '', include: ['.ai365/agent.md', '.ai365/skills/s1/SKILL.md', 'notes/keep.md', '자료/양식.md'] });
  // 추천을 못 받으면 경고 한 줄 + 아무것도 고르지 않은 채(직접 고른다), [다음]은 꺼짐 / without a suggestion: one warning, nothing pre-checked (the user picks), [Next] off
  await page.click('[data-ag-dlg="cancel"]');
  await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  db.fail['POST /api/agents/suggest'] = { status: 500, body: { detail: '추천 실패(서버 시험)' } };
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  assert.deepEqual(await page.evaluate(() => { const d = document.querySelector('[data-ag-ov="deploy"]'); return [[...d.querySelectorAll('[data-ag-dwarn]')].map(w => w.textContent), [...d.querySelectorAll('[data-ag-pf]')].filter(e => e.checked).length, d.querySelector('[data-ag="pick-next"]').disabled, d.querySelector('[data-ag-plim]').textContent]; }),
    [['추천을 받지 못했습니다. 넣을 파일을 직접 고르세요'], 0, true, '넣을 파일을 하나 이상 고르세요']);
});

/* ── 6차 마무리(2026-12-27): 서버 글 · git 안전 · 질문 답 · 거르는 규칙 / phase 6 wrap-up: server text, git safety, answers, filter rules ── */
// 서버 글(app/ 의 상수 · f-string 그대로, 표본 값을 채웠다) / server text (the app/ constants and f-strings as written, sample values filled in)
const SV = {
  unavailable: '모델을 쓸 수 없어 다음 모델로 넘어갑니다',
  quota: 'Gemini 4 Hydrogen 의 무료 할당량이 소진되어 Gemini 3.5 Flash-Lite 로 답합니다',
  busyWait: '모델이 혼잡해 기다리는 중입니다 (다시 시도 2번째)',
  busyGiveUp: '모델이 계속 혼잡합니다. 잠시 뒤 다시 시도하세요',
  quotaSpent: '모델의 사용 할당량이 소진됐습니다. 14:05 뒤에 다시 시도하세요',
  undeclared: 'save_pdf 은(는) 지금 쓸 수 있는 도구가 아닙니다(이번 요청에 선언되지 않았습니다). 선언된 도구만 부르세요',
  turnQ: '이번 턴에는 더 물을 수 없습니다. 지금까지의 답으로 진행하거나 가정을 적으세요',
  fallback: '모델이 답 글 없이 멈췄습니다(도구 3회 실행). 실제로 된 일은 위 실행 기록에서 확인해 주세요.',
  answered: '답을 받아 이어서 진행합니다',
  gitConfig: '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다(filter.fx.clean, core.fsmonitor)',
  gitLayout: '이 저장소가 허용 폴더 밖을 가리키는 부분이 있어 묻습니다(core.worktree, 저장소 맨 위 폴더)',
  gitUnknown: '이 저장소의 설정을 확인하지 못해 묻습니다',
  gitOff: '이 폴더의 git 저장소에 확인되지 않은 설정이 있어(include) 이 세션에서는 체크포인트 · 변경 목록 · 되돌리기 · 커밋을 끕니다. git 명령은 실행할 때마다 승인을 받습니다.',
  bodyTooBig: '보낸 내용이 너무 큽니다(그림은 4장까지, 한 장 4MB 까지)',
  pixels: 'photo.png: 그림이 너무 큽니다(12,000×9,000픽셀, 4,000만 픽셀까지)',
  remoteNoScan: '원격에서는 서버 폴더 세션을 살펴볼 수 없습니다',
  includeBad: '넣을 수 없는 파일입니다(비밀 파일은 넣지 않습니다): cfg/.env',
  dropped: '고른 파일 2개를 넣지 못했습니다. 거른 파일에서 이유를 보세요',
};
const STEER_HINT = '실행 중에도 보낼 수 있습니다. 다음 단계 사이에 끼워 넣습니다';
const statusIs = (page, text) => page.waitForFunction(v => (document.querySelector('.ai365-ag-status .tx') || {}).textContent === v, text, W);
const toKo = async page => { await page.click('#ai365-lang-toggle'); await page.waitForFunction(() => document.querySelector('[data-ag="new"]').textContent === '새 세션', null, W); };

test('server text on the transcript: status notes (unavailable, quota, busy wait), the error line (quota spent with its time, still busy), refusal cards (an undeclared tool, the question cap), the stand-in answer, the new check names (empty_answer, untested; "by" ignored), a long detail that keeps the phrase on one line, a bounced interim answer, a quota fallback on the summary chip, send errors (413, a too-large image); Korean as sent, English translated', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  db.push('ag_w1', 'user', { text: '보고서를 써 줘' });
  db.push('ag_w1', 'status', { state: 'running', step: 1, note: SV.unavailable });
  await statusIs(page, SV.unavailable);
  db.push('ag_w1', 'status', { state: 'running', step: 1, note: SV.busyWait });
  await statusIs(page, SV.busyWait);
  // 거절 카드: 선언 밖 도구 · 질문 상한(질문이 생기지 않은 ask_user 는 보통 카드) / refusal cards (an ask_user without a question is an ordinary card)
  db.push('ag_w1', 'tool_call', { call_id: 'cu1', tool: 'save_pdf', label: '보고서.pdf 저장', args: { source: '보고서.html', to: '보고서.pdf' } });
  db.push('ag_w1', 'tool_result', { call_id: 'cu1', tool: 'save_pdf', ok: false, summary: '실행하지 않음', detail: SV.undeclared });
  db.push('ag_w1', 'tool_call', { call_id: 'ca1', tool: 'ask_user', label: '질문', args: { question: '또 물어도 될까요?' } });
  db.push('ag_w1', 'tool_result', { call_id: 'ca1', tool: 'ask_user', ok: false, summary: '질문하지 못함', detail: SV.turnQ });
  // 되돌린 중간 답(bounced) + 새 검사 이름 둘 + 문장으로 온 긴 detail(160자) / a bounced interim answer, the two new names, a long sentence detail (160 chars)
  const longQuote = ('자료에서 확인한 사실처럼 쓴 문장이 길게 이어집니다 ' + X(14) + ' ').repeat(6).slice(0, 160);
  db.push('ag_w1', 'assistant', { text: '다 만들었습니다(중간 답)', rid: 'rb1', bounced: true, model: 'gemini-4-hydrogen' });
  db.push('ag_w1', 'check', { name: 'empty_answer', detail: '답 글이 비었습니다', attempt: 1, resolved: true, by: 'rule' });
  db.push('ag_w1', 'check', { name: 'untested', detail: '시험 없이 끝내려 함: 이제 배포하세요', attempt: 2, resolved: false, by: 'rule' });
  db.push('ag_w1', 'check', { name: 'empty_evidence', detail: longQuote, attempt: 1, resolved: true, by: 'judge' });
  db.push('ag_w1', 'status', { state: 'running', step: 3, note: SV.quota });
  await statusIs(page, SV.quota);
  db.push('ag_w1', 'assistant', { text: SV.fallback, rid: 'r2', model: 'gemini-3.5-flash-lite' });
  // 할당량으로 바닥 아래 모델이 답했다(round_log 의 quota: true 는 표시에 쓰지 않는다) / a model below the floor answered for a quota (round_log's quota: true is not shown)
  db.push('ag_w1', 'summary', { text: '도구 3회 · 4.0초', steps: 3, duration_ms: 4000, tokens_est: 900, fallback: true,
    models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', rounds: 1 }, { id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash-Lite', rounds: 1 }],
    round_log: [{ rid: 'rb1', model: 'gemini-4-hydrogen', first_ms: 900, ms: 2000, skipped: [], waits: 0 },
      { rid: 'r2', model: 'gemini-3.5-flash-lite', first_ms: 700, ms: 1500, skipped: [{ model: 'gemini-4-hydrogen', reason: '429' }, { model: 'gemini-3.5-flash', reason: '429' }], waits: 0, quota: true }] });
  db.push('ag_w1', 'status', { state: 'idle' });
  // 다음 턴: 할당량 소진(시각) 오류 / the next turn: a spent-quota error with its time
  db.push('ag_w1', 'user', { text: '한 번 더' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'error', { message: SV.quotaSpent, retryable: true, models: [], round_log: [{ rid: 'r3', model: '', skipped: [{ model: 'gemini-3.5-flash-lite', reason: '429' }], quota: true }] });
  db.push('ag_w1', 'status', { state: 'error', note: '모델이 응답하지 못했습니다', retryable: true });
  await page.waitForSelector('.ai365-ag-err');
  await page.click('[data-call="cu1"] > .ai365-ag-trow');
  await page.click('[data-call="ca1"] > .ai365-ag-trow');
  const look = () => page.evaluate(() => {
    const q = s => document.querySelector(s), txt = s => (q(s) || {}).textContent;
    return {
      cu1: [txt('[data-call="cu1"] .sm'), txt('[data-call="cu1"] pre.ai365-ag-out')], ca1: [q('[data-call="ca1"]').hidden, txt('[data-call="ca1"] .sm'), txt('[data-call="ca1"] pre.ai365-ag-out')],
      checks: [...document.querySelectorAll('.ai365-ag-tx > .ai365-ag-check')].map(e => [e.dataset.agCheck, e.dataset.resolved, e.querySelector('.tx').textContent, (e.querySelector('.n') || {}).textContent || '']),
      answers: [...document.querySelectorAll('.ai365-ag-tx > .ai365-ag-msg.agent')].map(e => e.textContent).slice(-2),
      chip: [...document.querySelectorAll('.ai365-ag-sum')].pop().querySelector('[data-ag-fallback]').textContent,
      err: txt('.ai365-ag-err .tx'), mark: [...document.querySelectorAll('.ai365-ag-mark.error')].pop().textContent, xss: window.__xss,
    };
  });
  assert.deepEqual(await look(), {
    cu1: ['실행하지 않음', SV.undeclared], ca1: [false, '질문하지 못함', SV.turnQ],
    checks: [['empty_answer', 'true', '끝내기 전 확인: 답 글이 비어 다시 확인합니다', ''], ['untested', 'false', '끝내기 전 확인: 시험 없이 끝내려 했지만 해결하지 못했습니다', '2번째'],
      ['empty_evidence', 'true', '끝내기 전 확인: 근거가 될 도구 결과가 없어 다시 확인합니다', '']],
    answers: ['다 만들었습니다(중간 답)', SV.fallback], chip: 'Gemini 4 Hydrogen, Gemini 3.5 Flash-Lite 로 답함',
    err: SV.quotaSpent, mark: '오류로 멈췄습니다 · 모델이 응답하지 못했습니다', xss: undefined,
  });
  // 되돌린 중간 답은 여느 답 말풍선이고 그 뒤에 확인 줄이 온다 / the bounced interim answer is an ordinary answer bubble followed by its check line
  assert.ok(await page.evaluate(() => { const b = [...document.querySelectorAll('.ai365-ag-tx > .ai365-ag-msg.agent')].find(e => e.textContent === '다 만들었습니다(중간 답)');
    return !!b && !b.classList.contains('pend') && b.nextElementSibling.matches('[data-ag-check="empty_answer"]'); }));
  // 긴 detail: 한 줄 그대로, 문구는 잘리지 않고 detail 만 말줄임(전체는 툴팁) / a long detail: one line, the phrase never cut, only the detail ellipsised (the whole in the tooltip)
  assert.deepEqual(await page.evaluate(() => {
    const l = document.querySelector('[data-ag-check="empty_evidence"]'), s = document.querySelector('[data-ag-check="empty_answer"]'), tx = l.querySelector('.tx'), dt = l.querySelector('.dt');
    return [Math.round(l.getBoundingClientRect().height) === Math.round(s.getBoundingClientRect().height), tx.scrollWidth <= tx.clientWidth, dt.scrollWidth > dt.clientWidth, l.title.length];
  }), [true, true, true, 160]);
  await shot(page, 'ag6w_server_text_ko.png');
  // EN / English
  await toEn(page);
  await page.waitForFunction(() => (document.querySelector('[data-call="cu1"] .sm') || {}).textContent === 'Not run', null, W);
  assert.deepEqual(await look(), {
    cu1: ['Not run', 'save_pdf is not a tool available now (it was not declared for this request). Call only declared tools'],
    ca1: [false, 'Could not ask', 'No more questions can be asked in this turn. Carry on with the answers so far or write down the assumptions'],
    checks: [['empty_answer', 'true', 'Before finishing: the answer was empty, so it checks again', ''], ['untested', 'false', 'Before finishing: it tried to finish without a test, and this was not resolved', 'attempt 2'],
      ['empty_evidence', 'true', 'Before finishing: no tool result backs the answer, so it checks again', '']],
    answers: ['다 만들었습니다(중간 답)', 'The model stopped without writing an answer (3 tool runs). Check what was actually done in the run record above.'],
    chip: 'answered by Gemini 4 Hydrogen, Gemini 3.5 Flash-Lite',
    err: "The model's usage quota is used up. Try again after 14:05", mark: 'Stopped by an error · The model did not respond', xss: undefined,
  });
  // EN 의 status note · 다른 오류 줄 / English status notes and another error line
  db.push('ag_w1', 'user', { text: '마지막' });
  db.push('ag_w1', 'status', { state: 'running', step: 1, note: SV.quota });
  await statusIs(page, 'The free quota of Gemini 4 Hydrogen is used up, so Gemini 3.5 Flash-Lite answers');
  db.push('ag_w1', 'status', { state: 'running', step: 1, note: SV.busyWait });
  await statusIs(page, 'The model is busy, so it waits to retry (attempt 2)');
  db.push('ag_w1', 'status', { state: 'running', step: 1, note: SV.unavailable });
  await statusIs(page, 'The model is unavailable, so the next model takes over');
  db.push('ag_w1', 'error', { message: SV.busyGiveUp, retryable: true });
  db.push('ag_w1', 'status', { state: 'error', note: '모델이 응답하지 못했습니다', retryable: true });
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-err .tx')].pop().textContent === 'The model is still busy. Try again in a moment', null, W);
  await shot(page, 'ag6w_server_text_en.png');
  // 보내기 오류: api() 의 detail 가운데 아는 서버 글만 EN / send errors: of api()'s details only known server text turns English
  await clearToast(page);
  db.failMsg = { status: 413, detail: SV.bodyTooBig };
  await page.fill('#ai365AgInput', '큰 그림 보냄');
  await page.press('#ai365AgInput', 'Enter');
  await toastIs(page, 'Too much was sent (up to 4 images, 4 MB each)');
  await clearToast(page);
  db.failMsg = { status: 422, detail: SV.pixels };
  await page.press('#ai365AgInput', 'Enter');
  await toastIs(page, 'photo.png: the image is too large (12,000×9,000 pixels; up to 40,000,000 pixels)');
  await clearToast(page);
  db.failMsg = { status: 422, detail: '알 수 없는 서버 글 ' + X(15) };   // 모르는 글은 그대로 / unknown text stays as it is
  await page.press('#ai365AgInput', 'Enter');
  await toastIs(page, '알 수 없는 서버 글 ' + X(15));
  await toKo(page);
  await clearToast(page);
  db.failMsg = { status: 413, detail: SV.bodyTooBig };
  await page.press('#ai365AgInput', 'Enter');
  await toastIs(page, SV.bodyTooBig);   // KO 는 서버 글 그대로 / Korean shows the server text as sent
  assert.equal(await page.evaluate(() => window.__xss), undefined);
});

test('git safety: a git_config approval shows its note on the reason line (English translates only the part before the parenthesis), without a note the reason phrase, unknown reasons the generic phrase, never [Always allow]; the one-time git-off notice reads as a command reply; a stale [Create checkpoint] gets the 422 notice as a toast; once the server says repo false, Changes reads "not a git repository" with no buttons', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  db.git.ag_w1 = { repo: true, branch: 'main' };
  db.changes.ag_w1 = { repo: true, branch: 'main', files: [{ path: 'a.md', status: 'M', added: 1, removed: 0 }], added: 1, removed: 0, count: 1, truncated: false, last_checkpoint: null };
  db.cpDetail = SV.gitOff;
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  await page.waitForSelector('.ai365-ag-changes [data-ag="checkpoint"]:not([disabled])');
  await clearToast(page);
  await page.click('.ai365-ag-changes [data-ag="checkpoint"]');
  await toastIs(page, SV.gitOff);
  await toEn(page);
  await page.waitForSelector('.ai365-ag-changes [data-ag="checkpoint"]:not([disabled])');
  await clearToast(page);
  await page.click('.ai365-ag-changes [data-ag="checkpoint"]');
  await toastIs(page, "This folder's git repository has unverified settings (include), so checkpoints, the change list, restore and commit are off in this session. Every git command asks for approval.");
  assert.equal(callsTo(db, 'POST', /\/ag_w1\/checkpoints$/).length, 2);
  // 승인 카드 / approval cards
  const appr = (id, reason, note) => Object.assign({ approval_id: id, call_id: 'c' + id, tool: 'bash', args: { command: 'git status' }, label: 'git status 실행', reason, decision: 'pending', decided_at: '' },
    note === undefined ? {} : { note });
  db.push('ag_w1', 'user', { text: 'git 상태 봐 줘' });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'assistant', { text: SV.gitOff, command: true, git_off: true });
  const ids = ['g1', 'g2', 'g3', 'g4', 'g5', 'g6', 'g7'];
  ids.forEach(id => db.push('ag_w1', 'tool_call', { call_id: 'c' + id, tool: 'bash', label: 'git status 실행', args: { command: 'git status' } }));
  db.push('ag_w1', 'approval', appr('g1', 'git_config', SV.gitConfig));
  db.push('ag_w1', 'approval', appr('g2', 'git_config'));
  db.push('ag_w1', 'approval', appr('g3', 'git_config', SV.gitLayout));
  db.push('ag_w1', 'approval', appr('g4', 'git_config', SV.gitUnknown));
  db.push('ag_w1', 'approval', appr('g5', 'future_reason'));
  db.push('ag_w1', 'approval', appr('g6', 'constructor'));
  db.push('ag_w1', 'approval', appr('g7', 'git_config', X(16)));   // 글로 그린다 / drawn as text
  db.push('ag_w1', 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('.ai365-ag-approval[data-aid="g7"]');
  const reasons = () => page.$$eval('.ai365-ag-approval', as => as.map(a => [a.dataset.aid, a.querySelector('.rs').textContent, !!a.querySelector('[data-ag-dec="always"]')]));
  const notice = () => page.evaluate(() => { const b = [...document.querySelectorAll('.ai365-ag-msg.agent.cmd')].pop(); return b ? b.textContent : null; });
  assert.deepEqual(await reasons(), [
    ['g1', "Asking because this repository's config has unverified entries (filter.fx.clean, core.fsmonitor)", false],
    ['g2', "Asking because this repository's config has unverified entries", false],
    ['g3', 'Asking because parts of this repository point outside the allowed folders (core.worktree, 저장소 맨 위 폴더)', false],
    ['g4', "Asking because this repository's config could not be checked", false],
    ['g5', 'Approval needed', false], ['g6', 'Approval needed', false], ['g7', X(16), false]]);
  assert.equal(await notice(), "This folder's git repository has unverified settings (include), so checkpoints, the change list, restore and commit are off in this session. Every git command asks for approval.");
  await statusIs(page, 'Waiting for approval');
  await shot(page, 'ag6w_git_en.png');
  await toKo(page);
  await page.waitForFunction(() => document.querySelector('.ai365-ag-approval[data-aid="g2"] .rs').textContent === '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다', null, W);
  assert.deepEqual(await reasons(), [['g1', SV.gitConfig, false], ['g2', '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다', false], ['g3', SV.gitLayout, false],
    ['g4', SV.gitUnknown, false], ['g5', '승인이 필요합니다', false], ['g6', '승인이 필요합니다', false], ['g7', X(16), false]]);
  assert.equal(await notice(), SV.gitOff);
  assert.equal(await page.evaluate(() => window.__xss), undefined);
  // 턴이 끝나면 서버는 저장소가 아니라고 한다(믿지 못하는 저장소) → 저장소가 아닌 폴더의 표시 / at the turn end the server reports no repository → the not-a-repository look
  ids.forEach(id => db.push('ag_w1', 'approval', Object.assign(appr(id, 'git_config'), { decision: 'deny', decided_at: '2026-12-27T01:40:00' })));
  delete db.changes.ag_w1;
  db.git.ag_w1 = { repo: false };
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-changes .ai365-ag-none')].some(e => e.textContent === 'git 저장소가 아닙니다'), null, W);
  assert.equal(await page.evaluate(() => document.querySelectorAll('.ai365-ag-changes [data-ag]').length), 0);
});

test('answering from the composer: while a free-text question waits the hint says so, the text goes as {text, mode: steer}, the reply {answered} leaves no bubble, the card locks through its event and the box clears; an options-only question and attached images keep the steering hint and path; English hint', async (t) => {
  const { page, db } = await app(t, { last: 'ag_q1' });
  await enter(page, 'ag_q1');
  await waitFor(() => streamOpen(db, 'ag_q1'));
  await page.waitForSelector('[data-ag-question="q1"][data-state="pending"]');
  await page.waitForFunction(() => document.getElementById('ai365AgInput').placeholder === '질문에 답을 입력하세요', null, W);
  await clearToast(page);
  await page.fill('#ai365AgInput', '양식 A 로 해 주세요');
  await page.press('#ai365AgInput', 'Enter');
  await page.waitForSelector('[data-ag-question="q1"][data-state="answered"]');
  await statusIs(page, SV.answered);
  assert.deepEqual(db.msgs.map(m => [m.text, m.mode]), [['양식 A 로 해 주세요', 'steer']]);
  assert.deepEqual(await page.evaluate(() => ({
    input: document.getElementById('ai365AgInput').value, ans: document.querySelector('[data-ag-question="q1"] .res .v').textContent,
    bubbles: [...document.querySelectorAll('.ai365-ag-msg.user, .ai365-ag-msg.pend')].filter(e => e.textContent.indexOf('양식 A 로') >= 0).length,
    toast: (document.getElementById('toast') || {}).textContent || '', hint: document.getElementById('ai365AgInput').placeholder, st: window.AI365_agentic.state().steer,
  })), { input: '', ans: '양식 A 로 해 주세요', bubbles: 0, toast: '', hint: STEER_HINT, st: 0 });
  // 선택지만 있는 질문(allow_text false): 입력줄의 글은 답이 아니라 끼워 넣기 / an options-only question: the composer text steers, it is no answer
  db.push('ag_q1', 'question', { question_id: 'q9', call_id: 'cq9', question: '어느 폴더?', options: [{ label: '자료', description: '' }, { label: 'notes', description: '' }], allow_text: false, answer: null, answered_at: '', closed: '' });
  db.push('ag_q1', 'status', { state: 'waiting', step: 2 });
  await page.waitForSelector('[data-ag-question="q9"][data-state="pending"]');
  await marker(page, db, 'ag_q1');
  assert.equal(await page.$eval('#ai365AgInput', e => e.placeholder), STEER_HINT);
  await page.click('[data-ag-question="q9"] [data-q-opt="0"]');
  await page.waitForSelector('[data-ag-question="q9"][data-state="answered"]');
  // 직접 입력을 받는 질문 + 그림: 서버는 답이 아니라 끼워 넣기로 받는다 → 안내도 끼워 넣기 / a free-text question plus an image: the server steers → so does the hint
  db.push('ag_q1', 'question', { question_id: 'q10', call_id: 'cq10', question: '참고할 화면이 있나요?', options: [], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push('ag_q1', 'status', { state: 'waiting', step: 3 });
  await page.waitForFunction(() => document.getElementById('ai365AgInput').placeholder === '질문에 답을 입력하세요', null, W);
  await pasteFiles(page, [{ name: 'shot.png' }]);
  await page.waitForFunction(h => window.AI365_agentic.state().images === 1 && document.getElementById('ai365AgInput').placeholder === h, STEER_HINT, W);
  await page.fill('#ai365AgInput', '이 화면 참고');
  await page.press('#ai365AgInput', 'Enter');
  await waitFor(() => db.msgs.length === 2);
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-msg.user.steer')].some(e => e.textContent.indexOf('이 화면 참고') >= 0), null, W);
  assert.deepEqual([db.msgs[1].mode, (db.msgs[1].images || []).map(x => x.name), await page.$eval('[data-ag-question="q10"]', e => e.dataset.state)], ['steer', ['shot.png'], 'pending']);
  await page.waitForFunction(() => document.getElementById('ai365AgInput').placeholder === '질문에 답을 입력하세요', null, W);
  await toEn(page);
  await page.waitForFunction(() => document.getElementById('ai365AgInput').placeholder === 'Type your answer to the question', null, W);
  // 옛 서버(answered 키 없이 끼워 넣기로 받음)도 깨지지 않는다는 것은 위 끼워 넣기 경로가 보인다 / an older server (steering, no answered key) is the steer path above
  assert.equal(await page.evaluate(() => window.__xss), undefined);
});

test('deploy dialog wording: a scan refused remotely, an include the filter refuses, the dropped-files warning and the new skip reasons show the server text in Korean and English sentences in English', async (t) => {
  const { page, db } = await app(t, { last: 'ag_l1' });
  await enter(page, 'ag_l1');
  // 같은 흐름을 KO 한 번 · EN 한 번(언어는 대화 상자를 닫은 뒤에 바꾼다) / the same flow once in Korean and once in English (the language changes with the dialog closed)
  const run = async (want) => {
    db.fail['POST /api/agents/scan'] = { status: 403, body: { detail: SV.remoteNoScan } };
    await page.click('[data-ag="deploy"]');
    await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-retry"]');
    const got = [await page.$eval('[data-ag-ov="deploy"] .ai365-ag-derr', e => e.textContent)];
    await page.click('[data-ag="dep-retry"]');
    await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
    db.fail['POST /api/agents/bundles'] = { status: 422, body: { detail: SV.includeBad } };
    await page.click('[data-ag="pick-next"]');
    await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-retry"]');
    got.push(await page.$eval('[data-ag-ov="deploy"] .ai365-ag-derr', e => e.textContent));
    db.bundleExtra = { warnings: [SV.dropped], skipped: [{ path: 'notes/old/a.md', reason: '없는 파일' }, { path: '.ai365/tests.json', reason: '시험 파일은 넣지 않습니다' }] };
    await page.click('[data-ag="dep-retry"]');
    await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
    await page.click('[data-ag="dep-skip"]');
    got.push(await page.evaluate(() => [[...document.querySelectorAll('[data-ag-ov="deploy"] [data-ag-dwarn]')].map(w => w.textContent),
      [...document.querySelectorAll('[data-ag-dskip] .r')].map(r => r.querySelector('.p').textContent + ' = ' + r.querySelector('.w').textContent)]));
    assert.deepEqual(got, want);
    db.bundleExtra = null;
    await page.click('[data-ag-dlg="cancel"]');
    await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  };
  await run([SV.remoteNoScan, SV.includeBad, [[SV.dropped], ['notes/old/a.md = 없는 파일', '.ai365/tests.json = 시험 파일은 넣지 않습니다']]]);
  await toEn(page);
  await run(['A server folder session cannot be looked through remotely', 'This file cannot go in (Secret files are left out): cfg/.env',
    [['2 chosen files could not go in. See the skipped files for the reasons'], ['notes/old/a.md = Missing file', '.ai365/tests.json = Test files are left out']]]);
});

// 서버 시험(tests/test_agents_phase6_pick.py 의 test_common_secret_names_are_left_out_and_lookalikes_stay)의 두 목록 그대로
// The two lists of the server test (test_common_secret_names_are_left_out_and_lookalikes_stay in tests/test_agents_phase6_pick.py) as they are
const SECRET_NAMES = ['id_ecdsa', 'id_ecdsa.pub', 'id_dsa', 'id_ed25519_sk', '.git-credentials', '_netrc', '.netrc', 'token.json', 'Token.JSON',
  'service-account.json', 'service-account-prod.json', 'service_account.json', 'gcp-credentials.json',
  'application_default_credentials.json', 'client_secret_123.apps.googleusercontent.com.json', 'secrets.yaml',
  'secrets.json', 'keystore.jks', 'app.keystore', 'putty.ppk', 'AuthKey_ABC.p8', '.pgpass', '.my.cnf', '.htpasswd',
  '.azure/accessTokens.json', '.kube/config', '.docker/config.json', 'sub/.docker/config.json', 'cert.pfx', 'cert.p12',
  '.aws/credentials', '.npmrc', '.pypirc', 'id_rsa', 'credentials.json'];
const LOOKALIKES = ['tokenizer.json', 'tokens.json', 'token_count.md', 'keyboard.md', 'secret_santa.md', 'secrets_guide.md',
  'service.json', 'account-service.json', 'client_secret_guide.md', 'docker-compose.yml', '.dockerignore',
  'config.json', 'docker/config.json', '.docker/Dockerfile', 'id_card.png', 'kube_notes.md', 'netrc_guide.md',
  'pgpass.md', 'my.cnf.example', 'service-account.md', 'monkey.txt', 'my.pem.md'];
const treeOf = (paths, extra) => {
  const root = extra || {};
  paths.forEach(p => { const parts = p.split('/'); let n = root; parts.slice(0, -1).forEach(k => { n = n[k] = n[k] || {}; }); n[parts[parts.length - 1]] = 'x'; });
  return root;
};
const SECRET_SKIP = '비밀 파일은 넣지 않습니다';
// 비밀 경로는 그 파일 줄이나 들어가지 않은 위 폴더 줄로 거른다 / a secret path is skipped by its own row or by a parent folder row the walk never entered
const caught = (skip, p) => skip[p] === SECRET_SKIP || p.split('/').slice(0, -1).some((_, i, a) => skip[a.slice(0, i + 1).join('/') + '/'] === SECRET_SKIP);

test('secret files: the browser folder walk (step 1) and the one-step upload of an older server use the server rules: every name of the server test\'s secret list is skipped before anything leaves the PC, every look-alike stays choosable and goes up', async (t) => {
  const tree = () => treeOf(SECRET_NAMES.concat(LOOKALIKES), { '.ai365': { 'agent.md': '# 비밀 거르기\n' } });
  // ① 고르기(깃발 file_pick) / step 1 (flag file_pick)
  const a = await app(t, { last: 'ag_b1' });
  await a.page.evaluate(spec => window.__fsBuild('내보고', spec), tree());
  await enter(a.page, 'ag_b1');
  await a.page.evaluate(() => window.__fsPickQueue.push('내보고'));
  await a.page.click('.ai365-ag-fsbar [data-ag="fsrelink"]');
  await a.page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  await a.page.click('[data-ag="deploy"]');
  await a.page.waitForSelector('[data-ag-ov="deploy"] [data-ag-ptree]');
  const pick = await a.page.evaluate(() => ({
    skip: Object.fromEntries([...document.querySelectorAll('[data-ag-pskip]')].map(r => [r.dataset.agPskip, r.querySelector('.why').textContent])),
    open: [...document.querySelectorAll('[data-ag-pf]')].filter(e => !e.disabled).map(e => e.dataset.agPf),
  }));
  assert.deepEqual(SECRET_NAMES.filter(p => !caught(pick.skip, p)), []);
  assert.deepEqual(LOOKALIKES.filter(p => pick.open.indexOf(p) < 0), []);
  assert.deepEqual(Object.keys(pick.skip).filter(k => pick.skip[k] !== SECRET_SKIP), []);   // 거른 것은 모두 비밀 파일 / everything skipped is a secret
  const sent = callsTo(a.db, 'POST', /^\/api\/agents\/suggest$/)[0].body.paths;
  assert.deepEqual([SECRET_NAMES.filter(p => sent.indexOf(p) >= 0), LOOKALIKES.filter(p => sent.indexOf(p) < 0)], [[], []]);
  // 옛 서버의 한 단계 배포(깃발 file_pick 없음): 올리기 전에 거른다 / an older server's one-step deploy (no file_pick): filtered before the upload
  const b = await app(t, { last: 'ag_b1', flags: 'old' });
  await b.page.evaluate(spec => window.__fsBuild('내보고', spec), tree());
  await enter(b.page, 'ag_b1');
  await b.page.evaluate(() => window.__fsPickQueue.push('내보고'));
  await b.page.click('.ai365-ag-fsbar [data-ag="fsrelink"]');
  await b.page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  await b.page.click('[data-ag="deploy"]');
  await b.page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  const puts = b.db.puts.map(x => x.path);
  assert.deepEqual([SECRET_NAMES.filter(p => puts.indexOf(p) >= 0), LOOKALIKES.filter(p => puts.indexOf(p) < 0)], [[], []]);
  await b.page.click('[data-ag="dep-skip"]');
  const skipped = Object.fromEntries(await b.page.$$eval('[data-ag-dskip] .r', rs => rs.map(r => [r.querySelector('.p').textContent, r.querySelector('.w').textContent])));
  assert.deepEqual(SECRET_NAMES.filter(p => !caught(skipped, p)), []);
});

/* ── /agent · 모르는 이벤트 · 깃발 없는 옛 서버 / /agent, an unknown event, a flagless older server ── */
test('/agent comes from the server command list as is; an unknown event kind breaks nothing', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  await page.fill('#ai365AgInput', '/ag');
  await page.waitForSelector('.ai365-ag-scmd[data-ag-cmd="agent"]');
  assert.deepEqual(await page.$eval('.ai365-ag-scmd[data-ag-cmd="agent"]', e => [e.querySelector('.nm').textContent, e.querySelector('.ar').textContent, e.querySelector('.ds').textContent]),
    ['/agent', '<요청>', '에이전트를 만들거나 고칩니다']);
  await page.fill('#ai365AgInput', '');
  db.push('ag_w1', 'future_kind', { x: 1, text: X(13) });
  db.push('ag_w1', 'assistant', { text: '다음 글', rid: 'r7' });
  await page.waitForFunction(() => [...document.querySelectorAll('.ai365-ag-msg.agent')].some(e => e.textContent === '다음 글'), null, W);
  await marker(page, db, 'ag_w1');
  assert.equal(await page.evaluate(() => window.__xss), undefined);
});

test('an older server without the phase-6 flags shows none of the new pieces: no [+], no to-do list, no question card, no check lines, no thumbnails, no test table, a one-step deploy dialog without /scan', async (t) => {
  const { page, db } = await app(t, { last: 'ag_w1', flags: 'old' });
  await enter(page, 'ag_w1');
  await waitFor(() => streamOpen(db, 'ag_w1'));
  db.push('ag_w1', 'user', { text: '옛 서버', images: [{ name: 'a.png', mime: 'image/png', thumb_b64: PNG }] });
  db.push('ag_w1', 'status', { state: 'running', step: 1 });
  db.push('ag_w1', 'question', { question_id: 'qx', call_id: 'cqx', question: '보이면 안 됨', options: [{ label: '예', description: '' }], allow_text: true, answer: null, answered_at: '', closed: '' });
  db.push('ag_w1', 'check', { name: 'promise', detail: '', attempt: 1, resolved: true });
  db.push('ag_w1', 'todo', { items: [{ text: '보이면 안 됨', status: 'pending' }] });
  db.push('ag_w1', 'tool_call', { call_id: 'cv', tool: 'view_file', label: 'a.pdf 보기', args: { path: 'a.pdf' } });
  db.push('ag_w1', 'tool_result', { call_id: 'cv', tool: 'view_file', ok: true, summary: '(서버 요약)', viewed: { path: 'a.pdf', pages: [1] }, images: [{ mime: 'image/png', b64: PNG, label: '1쪽' }] });
  db.push('ag_w1', 'tool_call', { call_id: 'ct', tool: 'agent_test', label: '에이전트 시험', args: {}, subagent: { task_id: 'tz' } });
  db.push('ag_w1', 'tool_result', { call_id: 'ct', tool: 'agent_test', ok: true, summary: '(서버 요약)', tests: [{ name: 'a', passed: 1, failed: 0, unknown: 0, items: [] }], subagent: { task_id: 'tz' } });
  db.push('ag_w1', 'status', { state: 'waiting', step: 1 });
  await marker(page, db, 'ag_w1');
  assert.deepEqual(await page.evaluate(() => ({
    attach: document.querySelector('[data-ag="attach"]').hidden, todo: document.querySelector('[data-ag="todo"]').hidden,
    q: [...document.querySelectorAll('[data-ag-question]')].filter(e => !e.hidden).length, checks: document.querySelectorAll('[data-ag-check]').length,
    thumbs: document.querySelectorAll('[data-ag-thumbs], [data-ag-uimgs]').length, table: document.querySelectorAll('[data-ag-ttbl]').length,
    view: document.querySelector('[data-call="cv"] .sm').textContent, test: document.querySelector('[data-call="ct"] .sm').textContent, status: document.querySelector('.ai365-ag-status .tx').textContent,
    feats: window.AI365_agentic.state().features,
  })), { attach: true, todo: true, q: 0, checks: 0, thumbs: 0, table: 0, view: '(서버 요약)', test: '(서버 요약)', status: '승인을 기다리는 중', feats: ['agents', 'effort', 'preview', 'retry', 'rules', 'stream'] });
  // 붙여넣기도 그림으로 받지 않는다 / a paste is not taken as an image either
  assert.equal(await pasteFiles(page, [{ name: 'x.png' }]), false);
  assert.equal((await st(page)).images, 0);
  db.push('ag_w1', 'status', { state: 'idle' });
  await page.waitForFunction(() => !document.querySelector('[data-ag="deploy"]').disabled, null, W);
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual([callsTo(db, 'POST', /\/scan$/).length, await page.$('[data-ag-dstep]'), await page.$('[data-ag-dtest]'), await page.$('[data-ag="pick-back"]')], [0, null, null, null]);
});
