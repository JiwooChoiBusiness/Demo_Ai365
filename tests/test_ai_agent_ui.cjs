// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test --test-concurrency=1 tests/test_ai_agent_ui.cjs
// AI Agent 화면(static/ai_agent.js, 2026-12-26 계약 5 G · H · J 의 F 몫): 옛 서버에서 빈 화면 · 목록(카드 · 내 것 · 회색 상태 · 검색 · 빈 줄 ·
// 이스케이프) · 에이전트 화면(머리 · 대화 목록 · 처음 화면 설명과 버튼 칩) · 버튼 칩은 prompt 를 그대로 보냄 · 흘러나오는 답(rid 교체) ·
// 작업 과정 한 줄(종류별 수 · 같은 경로는 한 번 · 걸린 시간 · 기본 접힘 · 펼침) · overwrite 승인 카드(미리보기 diff · [허용] [거부], 항상 허용 없음) ·
// 오류 줄 [다시 시도] · 내 폴더(꼭 필요면 입력을 막음 · [폴더 열기] → 새 대화 + PATCH browser_folder · 도구 요청을 agentic.js 의 대기열로
// 실행해 tool-results 로 답함 · 지원하지 않는 브라우저 안내) · 관리(버전 · 되돌리기 확인 · 내리기 · 삭제 확인) · 좁은 폭(한 열 · 대화 목록 서랍) ·
// EN 라벨 · Agentic 의 open() 으로 써 보기 대화 열기.
// 수정 라운드(2026-12-27): 실행 중 같은 이름 폴더 다시 열기(PATCH 없음) · 처음 보는 주소 · work_get · 이진 · 바깥 작업 승인 카드 · 거부/실패/승인 대기
// 따로 세기 · create_only · read_b64 · write_b64 · unsupported · 지난 대화(closed) 읽기 전용 + 안내 띠 · 내가 내린 에이전트 · 409 뒤 카드 다시 읽기 ·
// 다시 들어오면 마지막 대화 · 번호 목록 이어 세기 · EN. 스텁은 실서버처럼 대기 요청을 SSE 로 다시 보내지 않고, 실행 중 폴더 PATCH 는 409,
// 0판이 없는 써 보기는 404, 남의 지난 에이전트는 내 대화가 있을 때만 카드를 준다.
// 페이지는 테스트마다 진짜 HTTP 스텁(127.0.0.1 임의 포트)에 올린다: SSE 가 실서버처럼 열린 채 이벤트 · delta · tool_request 를 흘린다.
// File System Access 는 메모리 폴리필(tests/test_agentic_browser_ui.cjs 와 같은 것). 앱 서버 · DB · LLM 없음. 캡처는 AI365_SHOTS 폴더(있을 때만).
// Run with Playwright on NODE_PATH: node --test --test-concurrency=1 tests/test_ai_agent_ui.cjs
// The AI Agent view (static/ai_agent.js, the F part of contract 5 G, H and J, 2026-12-26): a blank view on an older server; the list
// (cards, mine, grey states, search, the empty line, escaping); the agent view (header, conversations, the intro with description and
// button chips); a chip sends its prompt as is; the streamed answer (rid swap); the work line (counts by kind, a path counted once, the
// time taken, collapsed, expanded); the overwrite approval card (preview diff, [Allow] [Deny], no always-allow); [Retry] on the error
// line; my folder (input blocked when required, [Open folder] creating the conversation and PATCHing browser_folder, tool requests run
// through agentic.js's queue and answered with tool-results, the unsupported-browser note); manage (versions, rollback confirmation,
// unpublish, delete confirmation); a narrow width (one column, the conversation drawer); English labels; open() from Agentic for a trial.
// Fix round (2026-12-27): reopening the same-named folder during a run (no PATCH); approval cards for a first-seen address, work_get,
// binaries and outside actions; denied, failed and awaiting counted apart; create_only, read_b64, write_b64, unsupported; past
// conversations (closed) read-only under a band; my unpublished agent; a card re-read after a 409; re-entry to the last chat; numbered
// lists that keep counting; English. Like the real server the stub never replays pending requests on the SSE, answers 409 to a folder
// PATCH during a run and 404 to a trial without version 0, and gives someone else's past agent as a card only while I have chats.
// Each test runs the page on a real HTTP stub (127.0.0.1, any port) whose SSE stays open like the real server and streams events,
// deltas and tool_request. File System Access is the in-memory polyfill of tests/test_agentic_browser_ui.cjs. No app server, DB or
// LLM. Screenshots go to AI365_SHOTS when set.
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
// app/main.py 처럼 adapter → agentic → ai_agent / app/main.py's order
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script><script src="/static/agentic.js"></script><script src="/static/ai_agent.js"></script></body>');
const SHOTS = process.env.AI365_SHOTS || '';
const X = n => '<img src=x onerror="window.__xss=' + n + '">';
const T0 = Date.UTC(2026, 11, 26, 1, 0, 0);
const W = { timeout: 15000 };
const sleep = ms => new Promise(r => setTimeout(r, ms));

// 메모리 File System Access 폴리필(tests/test_agentic_browser_ui.cjs 의 fsPolyfill 과 같은 동작) / the in-memory File System Access polyfill (same behaviour as in tests/test_agentic_browser_ui.cjs)
function fsPolyfill(cfg) {
  const err = (name, msg) => new DOMException(msg || name, name);
  window.__fsPerm = 'granted'; window.__fsRead = 'granted'; window.__fsGrant = 'granted';
  window.__fsPickQueue = []; window.__fsPicks = []; window.__fs = {};
  const dirNode = () => ({ t: 'd', c: {} }), fileNode = d => ({ t: 'f', d: d, m: cfg.t0 });
  window.__fsBuild = function (key, spec, name) {
    const build = s => {
      const n = dirNode();
      Object.keys(s || {}).forEach(k => { const v = s[k]; n.c[k] = typeof v === 'string' ? fileNode(v) : (v && Array.isArray(v.bytes) ? fileNode(new Uint8Array(v.bytes)) : build(v)); });
      return n;
    };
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
  const needRead = () => { if (!canRead()) throw err('NotAllowedError', 'The request is not allowed by the user agent.'); };
  const needWrite = () => { if (window.__fsPerm !== 'granted') throw err('NotAllowedError', 'The request is not allowed by the user agent.'); };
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
        close: async () => { node.d = buf; node.m = cfg.t0 + 60000; }, abort: async () => {} };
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
      if (!v) { if (!(o && o.create)) throw err('NotFoundError', 'A requested file or directory could not be found.'); needWrite(); v = node.c[k] = dirNode(); }
      if (v.t !== 'd') throw err('TypeMismatchError', 'The path supplied exists, but was not an entry of requested type.');
      return dirHandle(k, v);
    };
    h.getFileHandle = async (k, o) => {
      needRead();
      let v = node.c[k];
      if (!v) { if (!(o && o.create)) throw err('NotFoundError', 'A requested file or directory could not be found.'); needWrite(); v = node.c[k] = fileNode(''); }
      if (v.t !== 'f') throw err('TypeMismatchError', 'The path supplied exists, but was not an entry of requested type.');
      return fileHandle(k, v);
    };
    return h;
  };
  window.showDirectoryPicker = async function (opts) {
    window.__fsPicks.push(opts === undefined ? null : JSON.parse(JSON.stringify(opts)));
    const next = window.__fsPickQueue.shift();
    if (!next || next === 'abort') throw err('AbortError', 'The user aborted a request.');
    if (!window.__fs[next]) window.__fsBuild(next, {});
    window.__fsPerm = 'granted';
    const root = window.__fs[next];
    return dirHandle(root.name || next, root);
  };
}

/* ── 스텁 서버 / the stub server ── */
const BTN_A = [{ label: '경쟁사 조사', prompt: 'A사와 B사의 최근 분기 실적을 조사해 <표>로 정리해 줘 & 출처도 달아 줘' },
  { label: '시장 동향', prompt: '국내 시장 동향을 요약해 줘' }, { label: '뉴스 요약', prompt: '이번 주 업계 뉴스를 요약해 줘' }];
function agentRow(o) {
  return Object.assign({ id: '', name: '', description: '', owner_name: '', mine: false, status: 'published', version: 1, updated: '2026-12-26T09:00:00',
    buttons: [], folder: 'none', tools: { web: true, files: false, connectors: [], code: false } }, o);
}
// card(목록) = 버튼 수 · 연결 도구 수, 자세히 = card + manifest / card (list) = counts; detail = card plus manifest
function cardOf(a) {
  return { id: a.id, name: a.name, description: a.description, owner_name: a.owner_name, mine: a.mine, status: a.status, version: a.version, updated: a.updated,
    buttons: a.buttons.length, folder: a.folder, tools: { web: a.tools.web, files: a.tools.files, connectors: a.tools.connectors.length, code: a.tools.code } };
}
function manifestOf(a) { return { name: a.name, description: a.description, buttons: a.buttons, tools: a.tools, folder: a.folder, model: '', effort: 'auto' }; }

function makeDb(opts) {
  opts = opts || {};
  let clock = 0;
  const db = {
    calls: [], clients: {}, cur: {}, n: 0, rn: 0, turn: {}, results: [], reqs: {},
    features: opts.features === undefined ? { agents: true, code_run: false } : opts.features,
    old: !!opts.old,
    now: () => { clock += 1; return '2026-12-26T10:' + String(10 + Math.floor(clock / 60)).padStart(2, '0') + ':' + String(clock % 60).padStart(2, '0'); },
    agents: opts.agents || [
      agentRow({ id: 'agt_a1', name: '사업부 자료 조사', description: '경쟁사 · 시장 · 뉴스를 조사해 보고서 양식으로 정리합니다', owner_name: '김하늘', version: 2, buttons: BTN_A, folder: 'optional',
        tools: { web: true, files: true, connectors: [], code: false }, updated: '2026-12-26T09:50:00' }),
      agentRow({ id: 'agt_m1', name: '보고서 정리 도우미', description: '내 폴더의 메모를 읽어 주간 보고서 초안을 만듭니다', owner_name: '이도윤', mine: true, version: 3, folder: 'required',
        buttons: [{ label: '주간 보고서', prompt: '이번 주 메모로 주간 보고서를 만들어 줘' }], tools: { web: false, files: true, connectors: [], code: false }, updated: '2026-12-26T09:40:00' }),
      agentRow({ id: 'agt_m2', name: '회의록 요약', description: '써 보기만 한 에이전트', owner_name: '이도윤', mine: true, status: 'draft', version: 0, v0: true, updated: '2026-12-26T09:30:00' }),
      agentRow({ id: 'agt_m3', name: '견적 비교', description: '배포를 내린 에이전트', owner_name: '이도윤', mine: true, status: 'unpublished', version: 1, updated: '2026-12-26T09:20:00',
        buttons: [{ label: '견적 비교', prompt: '두 견적서를 비교해 줘' }] }),
      agentRow({ id: 'agt_x1', name: '이름 ' + X(1), description: '설명 ' + X(2), owner_name: '박서연 ' + X(3), version: 1, updated: '2026-12-26T09:10:00',
        buttons: [{ label: '칩 ' + X(4), prompt: '요청 ' + X(5) }] }),
      // 남의 것 · 내림 · 내 대화가 있음 → 목록의 '지난 대화'(closed) / someone else's, unpublished, with my chats → the list's past conversations (closed)
      agentRow({ id: 'agt_c1', name: '출장비 정산', description: '지금은 내려간 에이전트', owner_name: '최민준', status: 'unpublished', version: 2, updated: '2026-12-20T09:00:00',
        buttons: [{ label: '정산', prompt: '이번 달 출장비를 정산해 줘' }] }),
    ],
    versions: { agt_m1: [{ n: 3, note: '양식 파일 추가', files: 6, bytes: 20480, created: '2026-12-26T09:40:00' }, { n: 2, note: '지시문 다듬기', files: 5, bytes: 18000, created: '2026-12-24T15:02:00' },
      { n: 1, note: '', files: 4, bytes: 12000, created: '2026-12-22T11:30:00' }] },
    sessions: {}, events: {}, chats: { agt_a1: [], agt_m1: [], agt_m2: [], agt_m3: [], agt_x1: [], agt_c1: [] },
  };
  db.agent = id => db.agents.find(a => a.id === id);
  db.sess = sid => db.sessions[sid];
  db.mkSession = (a, preview, extra) => {
    const id = 'ag_s' + (++db.n), now = db.now();
    const s = Object.assign({ id, kind: 'agent', title: a.name, folder: '', status: 'idle', model: 'gemini-4-hydrogen', effort: 'auto', perm_mode: 'agent', last_seq: 0,
      created: now, updated: now, agent_id: a.id, agent_version: preview ? 0 : a.version,
      agent: { id: a.id, name: a.name, version: preview ? 0 : a.version, status: a.status, preview: !!preview, folder: a.folder, buttons: a.buttons, tools: a.tools } }, extra || {});
    db.sessions[id] = s; db.events[id] = [];
    db.chats[a.id] = [id].concat(db.chats[a.id] || []);
    return s;
  };
  db.light = s => ({ id: s.id, title: s.title, folder: s.folder, status: s.status, updated: s.updated, created: s.created, last_seq: s.last_seq, preview: !!s.agent.preview, kind: 'agent' });
  db.push = (sid, kind, payload) => {
    const evs = db.events[sid], ev = { seq: evs.length + 1, ts: db.now(), kind, payload };
    evs.push(ev);
    const s = db.sess(sid);
    s.last_seq = evs.length; s.updated = ev.ts;
    if (kind === 'status') s.status = payload.state;
    const cur = db.cur[sid];
    if (cur && ((kind === 'assistant' && payload.rid === cur.rid) || (kind === 'status' && payload.state !== 'running'))) delete db.cur[sid];
    (db.clients[sid] || []).forEach(c => sendEv(c, ev));
    return ev.seq;
  };
  db.delta = (sid, list) => list.forEach(p => {
    const cur = db.cur[sid];
    if (!cur || cur.rid !== p.rid) db.cur[sid] = { rid: p.rid, text: p.text || '' }; else cur.text += p.text || '';
    (db.clients[sid] || []).forEach(c => sendNamed(c, 'delta', p));
  });
  // 서버 루프가 브라우저 폴더에 도구 요청(계약 B1 · E) / the server loop asks the browser folder for a tool (contract B1, E)
  db.ask = (sid, op, args) => {
    const id = 'br' + String(++db.rn).padStart(10, '0');
    db.reqs[id] = { sid, op, args, answered: false };
    (db.clients[sid] || []).forEach(c => sendNamed(c, 'tool_request', { request_id: id, session_id: sid, op, args, ts: db.now() }));
    return id;
  };
  db.closeAll = () => Object.keys(db.clients).forEach(sid => { (db.clients[sid] || []).forEach(c => { try { c.res.end(); } catch (e) { /* 이미 닫힘 / already closed */ } }); db.clients[sid] = []; });
  // 지난 대화 하나씩(제목 = 에이전트 이름이면 화면은 만든 시각으로) / one past conversation each (a title equal to the agent name shows by its time)
  const past = (id, created, q, a, title) => {
    if (!db.agent(id)) return;
    const old = db.mkSession(db.agent(id), false, Object.assign({ created, updated: created }, title ? { title } : {}));
    db.push(old.id, 'user', { text: q });
    db.push(old.id, 'assistant', { text: a, rid: 'r0' });
    db.push(old.id, 'summary', { text: '끝', steps: 1, duration_ms: 3000 });
    db.push(old.id, 'status', { state: 'idle' });
  };
  past('agt_a1', '2026-12-25T14:05:00', '지난주 뉴스 요약해 줘', '지난주 요약입니다.');
  past('agt_c1', '2026-12-19T10:00:00', '11월 출장비 정산해 줘', '11월 출장비는 **3건**, 합계 412,000원입니다.', '11월 출장비 정산해 줘');
  past('agt_m3', '2026-12-21T16:30:00', '두 견적서를 비교해 줘', 'A안이 8% 쌉니다.', '두 견적서를 비교해 줘');
  return db;
}
// 실서버처럼(계약 5 덧붙임 X6): 남의 · 배포 중이 아닌 에이전트는 내 대화가 있을 때만 보인다 / like the real server (addendum X6): someone
// else's agent that is not published is visible only while I have chats with it
const hiddenFor = (db, a) => !a.mine && a.status !== 'published' && !(db.chats[a.id] || []).length;
function sendEv(c, e) { if (e.seq <= c.last) return; c.last = e.seq; c.res.write('id: ' + e.seq + '\ndata: ' + JSON.stringify(e) + '\n\n'); }
function sendNamed(c, name, p) { c.res.write('event: ' + name + '\ndata: ' + JSON.stringify(p) + '\n\n'); }
function openStream(req, res, db, sid, after) {
  res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache' });
  const c = { sid, res, last: after };
  (db.events[sid] || []).forEach(e => sendEv(c, e));
  const cur = db.cur[sid];
  if (cur) sendNamed(c, 'delta', { rid: cur.rid, text: cur.text, snapshot: true });
  // 실서버처럼 열 때 대기 중인 tool_request 를 다시 보내지 않는다(화면이 GET …/tool-requests 로 맞춘다, 수정 라운드 T1)
  // Like the real server, pending tool_request events are not replayed on open (the view syncs with GET …/tool-requests, fix round T1)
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
async function handle(req, res, db) {
  const url = new URL(req.url, db.origin), p = decodeURIComponent(url.pathname), method = req.method, q = Object.fromEntries(url.searchParams);
  const body = method === 'GET' || method === 'HEAD' ? null : await readBody(req);
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  const js = s => { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(s); };
  if (p.startsWith('/api/')) db.calls.push({ method, path: p, q, body });
  if (p === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (p === '/static/adapter.js') return js(adapter);
  if (p === '/static/agentic.js') return js(agentic);
  if (p === '/static/ai_agent.js') return js(aiAgent);
  if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
  if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
  if (p === '/api/agents' && method === 'GET') {
    if (db.old) return json({ detail: 'Not Found' }, 404);
    // closed = 남의 · 배포 중이 아닌데 내 대화가 남은 에이전트(카드, status unpublished · mine false, X6) / someone else's unusable agents with my chats left (X6)
    const closed = db.agents.filter(a => !a.mine && a.status !== 'published' && (db.chats[a.id] || []).length).map(a => Object.assign(cardOf(a), { status: 'unpublished', mine: false }));
    return json(Object.assign({ agents: db.agents.filter(a => a.status === 'published' || a.mine).map(cardOf), closed }, db.features ? { features: db.features } : {}));
  }
  const am = /^\/api\/agents\/([^/]+)(\/.*)?$/.exec(p);
  if (am) {
    const a = db.agent(am[1]), tail = am[2] || '';
    if (!a || hiddenFor(db, a)) return json({ detail: '에이전트가 없습니다' }, 404);
    const closed = !a.mine && a.status !== 'published';
    if (!tail && method === 'GET') {
      if (closed) return json({ agent: cardOf(a) });   // 카드만(manifest 없음) / the card only (no manifest)
      return json(Object.assign({ agent: Object.assign(cardOf(a), { manifest: manifestOf(a) }) }, a.mine ? { versions: (db.versions[a.id] || []).map(v => Object.assign({}, v, { current: v.n === a.version })) } : {}));
    }
    if (!tail && method === 'DELETE') { if (!a.mine) return json({ detail: '만든 사람만 지울 수 있습니다' }, 403); db.agents = db.agents.filter(x => x !== a); return json({ ok: true }); }
    if (tail === '/chats' && method === 'GET') return json({ sessions: (db.chats[a.id] || []).map(id => db.light(db.sess(id))) });
    if (tail === '/chats' && method === 'POST') {
      const preview = !!(body && body.preview);
      if (preview && !a.mine) return json({ detail: '만든 사람만 써 볼 수 있습니다' }, 403);
      if (preview && !a.v0) return json({ detail: '써 볼 판이 없습니다' }, 404);   // 실서버: 0판이 없으면 404(T3) / the real server: 404 without version 0 (T3)
      if (!preview && a.status !== 'published') return json({ detail: '이 에이전트는 지금 쓸 수 없습니다' }, 409);
      return json({ session: db.mkSession(a, preview) });
    }
    if (tail === '/rollback' && method === 'POST') { a.version = Number(body.n); a.updated = db.now(); return json({ agent: cardOf(a) }); }
    if (tail === '/status' && method === 'POST') { a.status = body.status; return json({ agent: cardOf(a) }); }
    return json({ detail: 'no route' }, 404);
  }
  const sm = /^\/api\/agentic\/sessions\/([^/]+)(\/.*)?$/.exec(p);
  if (sm) {
    const sid = sm[1], tail = sm[2] || '', s = db.sess(sid);
    if (!s) return json({ detail: '세션이 없습니다' }, 404);
    const evs = db.events[sid];
    if (!tail && method === 'GET') return json({ session: s });
    if (!tail && method === 'PATCH') {
      if (body && 'browser_folder' in body) {
        // 실서버처럼 실행 중엔 폴더를 바꿀 수 없다(T2) / like the real server, no folder change during a run (T2)
        if (s.status === 'running' || s.status === 'waiting') return json({ detail: '실행 중에는 폴더를 바꿀 수 없습니다' }, 409);
        s.folder = String(body.browser_folder || '');
      }
      s.updated = db.now();
      return json({ session: s });
    }
    if (tail === '/events') return json({ events: evs.filter(e => e.seq > Number(q.after || 0)).slice(0, Number(q.limit || 500)), last_seq: evs.length });
    if (tail === '/stream') return openStream(req, res, db, sid, Number(q.after || 0));
    if (tail === '/messages' && method === 'POST') {
      const ag = db.agent(s.agent_id);
      if (!s.agent.preview && (!ag || ag.status !== 'published')) return json({ detail: '이 에이전트는 지금 쓸 수 없습니다' }, 409);   // T5
      if (s.agent.folder === 'required' && !s.folder) return json({ detail: '폴더를 먼저 열어 주세요' }, 422);
      const text = String(body.text || '');
      if (s.status === 'running' || s.status === 'waiting') { db.push(sid, 'user', { text, steer: true }); return json({ queued: false, steered: true, session: s }); }
      // 서버가 첫 메시지 앞 40자로 제목을 붙인다(X6) / the server titles the chat with the first message's first 40 characters (X6)
      if (!evs.some(e => e.kind === 'user')) s.title = text.replace(/\s+/g, ' ').trim().slice(0, 40);
      db.push(sid, 'user', { text });
      db.push(sid, 'status', { state: 'running', step: 1 });
      const rid = 'rr' + (++db.n);
      db.turn[sid] = { rid, text };
      return json({ queued: false, steered: false, session: s });
    }
    if (tail === '/stop' && method === 'POST') { db.push(sid, 'status', { state: 'stopped', note: '사용자가 중단했습니다', retryable: true }); return json({ session: s }); }
    if (tail === '/retry' && method === 'POST') {
      const last = evs.filter(e => e.kind === 'user' && !e.payload.steer).pop();
      if (!last) return json({ detail: '다시 시도할 요청이 없습니다' }, 422);
      db.push(sid, 'user', { text: last.payload.text, retry_of: last.seq });
      db.push(sid, 'status', { state: 'running', step: 1 });
      return json({ session: s });
    }
    const ap = /^\/approvals\/([^/]+)$/.exec(tail);
    if (ap && method === 'POST') {
      const last = evs.filter(e => e.kind === 'approval' && e.payload.approval_id === ap[1]).pop();
      if (!last || last.payload.decision !== 'pending') return json({ detail: '이미 결정된 승인입니다' }, 409);
      db.push(sid, 'approval', Object.assign({}, last.payload, { decision: body.decision, decided_at: db.now() }));
      db.push(sid, 'status', { state: 'running', step: 3 });
      return json({ session: s });
    }
    if (tail === '/tool-requests') return json({ requests: Object.keys(db.reqs).filter(k => db.reqs[k].sid === sid && !db.reqs[k].answered).map(k => ({ request_id: k, op: db.reqs[k].op, args: db.reqs[k].args })) });
    if (tail === '/tool-results' && method === 'POST') {
      const r = db.reqs[body.request_id];
      if (!r || r.sid !== sid) return json({ detail: '요청이 없습니다' }, 404);
      if (r.answered) return json({ detail: '이미 답한 요청입니다' }, 409);
      r.answered = true; r.answer = body; db.results.push(body);
      (db.clients[sid] || []).forEach(c => sendNamed(c, 'tool_request', { request_id: body.request_id, done: true }));
      return json({ accepted: true });
    }
    return json({ detail: 'no route' }, 404);
  }
  return json({ detail: 'stub' }, 404);
}

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

// opts: old · features · agents(db) · noFs · width
async function app(t, opts) {
  opts = opts || {};
  const db = makeDb(opts);
  const server = http.createServer((req, res) => { handle(req, res, db).catch(() => { try { res.writeHead(500); res.end(); } catch (e) { /* 이미 보냄 / already sent */ } }); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  db.origin = 'http://127.0.0.1:' + server.address().port;
  const page = await browser.newPage({ viewport: { width: opts.width || 1440, height: opts.height || 900 }, reducedMotion: 'reduce' });
  const errors = [], dialogs = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => { dialogs.push(d.message()); (db.acceptDialogs ? d.accept() : d.dismiss()).catch(() => {}); });
  t.after(async () => {
    await page.close();
    db.closeAll();
    server.closeAllConnections();
    await new Promise(r => server.close(r));
    assert.deepEqual(errors, []);
  });
  // 127.0.0.1 은 보안 원점이라 Edge 에 진짜 showDirectoryPicker 가 있다 → noFs 는 지워서 지원하지 않는 브라우저를 흉내 낸다
  // 127.0.0.1 is a secure origin, so Edge has the real showDirectoryPicker → noFs removes it to mimic an unsupported browser
  if (opts.noFs) await page.addInitScript(() => { try { Object.defineProperty(window, 'showDirectoryPicker', { value: undefined, configurable: true, writable: true }); } catch (e) { window.showDirectoryPicker = undefined; } });
  else await page.addInitScript(fsPolyfill, { t0: T0 });
  await page.route(u => u.origin !== db.origin, route => route.abort());
  await page.goto(db.origin + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  db.dialogs = dialogs;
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
const xss = page => page.evaluate(() => window.__xss || 0);
async function enterAi(page) {
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await page.waitForSelector('#viewAgentPlat.active .ai365-aa');
}
async function openAgent(page, id) {
  await page.click('[data-aa-card="' + id + '"]');
  await page.waitForSelector('.ai365-aa-head .nm');
  await page.waitForFunction(() => !document.querySelector('.ai365-aa-tx .ai365-aa-load'), null, W);
}
const shot = async (page, name) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => { document.scrollingElement.scrollTop = 0; });
  await page.waitForTimeout(250);
  await page.screenshot({ path: path.join(SHOTS, name) });
};
// 보내고 서버 턴이 열리기까지 / send and wait until the server opened the turn
async function sendText(page, db, text) {
  await page.fill('#ai365AaInput', text);
  await page.press('#ai365AaInput', 'Enter');
  await waitFor(() => Object.keys(db.turn).some(sid => db.turn[sid].text === text));
  const sid = Object.keys(db.turn).find(k => db.turn[k].text === text);
  await waitFor(() => streamOpen(db, sid));
  return sid;
}

/* ── 옛 서버 / an older server ── */
test('on an older server (404, or no features.agents) the view stays blank and nothing but one GET /api/agents is asked', async (t) => {
  for (const o of [{ old: true }, { features: null }]) {
    const { page, db } = await app(t, o);
    await page.click('#viewHome .quick-action[data-qa="agentplat"]');
    // off 가 켜진 그 응답 처리 뒤로는 더 부를 길이 없다(그 자리를 표시로 삼는다) / once off is set nothing else can be called (that is the marker)
    await waitFor(() => page.evaluate(() => window.AI365_aiAgent.state().off));
    assert.deepEqual([await page.$eval('#viewAgentPlat .ai365-ap-body', b => b.childNodes.length), db.calls.filter(c => c.path.indexOf('/api/agents') === 0).map(c => c.method + ' ' + c.path)],
      [0, ['GET /api/agents']]);
  }
});

/* ── 목록 / the list ── */
test('the list shows cards with name, description, creator, version and a mine tag; my draft and unpublished agents are grey with their state; past conversations sit in their own grey group; search filters both; server text stays text', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  const cards = await page.$$eval('.ai365-aa-grid:not([aria-labelledby]) .ai365-aa-card', els => els.map(e => ({ id: e.dataset.aaCard, name: e.querySelector('.nm').textContent, mine: !!e.querySelector('.ai365-aa-tag.mine'),
    off: e.classList.contains('off'), st: (e.querySelector('[data-aa-st]') || {}).textContent || '', ver: [...e.querySelectorAll('.ft .ai365-aa-tag')].map(x => x.textContent).join('|'),
    owner: e.querySelector('.ow').textContent, desc: e.querySelector('.ds').textContent })));
  assert.deepEqual(cards.map(c => [c.id, c.mine, c.off, c.st, c.ver]), [
    ['agt_a1', false, false, '', '2판'], ['agt_m1', true, false, '', '3판'], ['agt_m2', true, true, '배포 전', '배포 전'], ['agt_m3', true, true, '배포 내림', '1판|배포 내림'], ['agt_x1', false, false, '', '1판']]);
  assert.deepEqual([cards[0].name, cards[0].owner, cards[0].desc], ['사업부 자료 조사', '김하늘', '경쟁사 · 시장 · 뉴스를 조사해 보고서 양식으로 정리합니다']);
  assert.deepEqual([cards[4].name, cards[4].owner, cards[4].desc, await xss(page)], ['이름 ' + X(1), '박서연 ' + X(3), '설명 ' + X(2), 0]);   // 이스케이프 / escaped
  assert.deepEqual(await page.$eval('.ai365-aa-card[data-aa-card="agt_m2"]', b => [getComputedStyle(b).backgroundColor !== getComputedStyle(document.querySelector('[data-aa-card="agt_a1"]')).backgroundColor, b.tagName]), [true, 'BUTTON']);
  // 지난 대화(closed): 목록 아래 제목 · 설명 + 회색 카드 '쓸 수 없음' / past conversations (closed): a heading and note under the list, grey cards marked unavailable
  const past = await page.evaluate(() => { const g = document.querySelector('[data-aa-past]'); return { h: g.querySelector('h3').textContent, p: g.querySelector('p').textContent,
    cards: [...document.querySelectorAll('.ai365-aa-grid[aria-labelledby="ai365AaPastH"] .ai365-aa-card')].map(c => [c.dataset.aaCard, c.classList.contains('off'), c.querySelector('[data-aa-st]').textContent, c.querySelector('[data-aa-st]').dataset.aaSt, !!c.querySelector('.mine')]),
    below: g.getBoundingClientRect().top > document.querySelector('[data-aa-card="agt_x1"]').getBoundingClientRect().bottom }; });
  assert.deepEqual(past, { h: '지난 대화', p: '더는 쓸 수 없는 에이전트와 나눈 대화입니다. 읽기만 할 수 있습니다.', cards: [['agt_c1', true, '쓸 수 없음', 'closed', false]], below: true });
  await shot(page, 'ai_agent_1_list.png');
  await shot(page, 'fix_list_past_group.png');
  await page.fill('[data-aa="search"]', '보고서');   // 이름 · 설명 / name and description
  assert.deepEqual(await page.$$eval('.ai365-aa-card', els => els.map(e => e.dataset.aaCard)), ['agt_a1', 'agt_m1']);
  await page.fill('[data-aa="search"]', '출장비');   // 지난 대화에서만 찾음 → 위 격자는 비고 묶음만 / found only in the past group: the grid above stays empty
  assert.deepEqual([await page.$eval('.ai365-aa-grid', g => g.textContent.trim()), await page.$$eval('.ai365-aa-card', els => els.map(e => e.dataset.aaCard))], ['', ['agt_c1']]);
  await page.fill('[data-aa="search"]', '없는 낱말');
  assert.deepEqual([await page.$eval('.ai365-aa-grid', g => g.textContent.trim()), await page.$('[data-aa-past]')], ['찾는 에이전트가 없습니다', null]);
  assert.equal(await page.evaluate(() => document.activeElement.dataset.aa), 'search');   // 다시 그려도 검색칸 초점 유지 / the search keeps focus
  // 하나도 없으면 한 줄 / nothing deployed = one line
  const empty = await app(t, { agents: [] });
  await enterAi(empty.page);
  await empty.page.waitForFunction(() => (document.querySelector('.ai365-aa-grid') || {}).textContent === '아직 배포된 에이전트가 없습니다', null, W);
  assert.deepEqual(callsTo(db, 'GET', /^\/api\/agents$/).length, 1);
});

/* ── 대화: 처음 화면 · 버튼 칩 · 흘러나오는 답 · 작업 과정 / the conversation: intro, chips, the streamed answer, the work line ── */
test('an agent opens on its intro with the description and chips; a chip sends its prompt exactly; the answer streams and the work line counts tools by kind, collapsed until opened', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const head = await page.evaluate(() => ({ name: document.querySelector('.ai365-aa-head .nm').textContent, ver: document.querySelector('[data-aa-ver]').textContent,
    manage: !!document.querySelector('[data-aa="manage"]'), back: document.querySelector('[data-aa="back"]').getAttribute('aria-label'),
    chats: [...document.querySelectorAll('.ai365-aa-chat')].map(b => [b.querySelector('.tt').textContent, b.getAttribute('aria-current')]),
    intro: [document.querySelector('[data-aa-intro] h2').textContent, document.querySelector('[data-aa-intro] p').textContent],
    chips: [...document.querySelectorAll('[data-aa-intro] [data-aa-btn]')].map(b => [b.textContent, b.title, b.disabled]),
    fold: [document.querySelector('[data-aa-fold]').dataset.state, document.querySelector('[data-aa-fold] [data-aa="folder"]').textContent],
    input: [document.getElementById('ai365AaInput').disabled, document.getElementById('ai365AaInput').placeholder, document.getElementById('ai365AaInput').getAttribute('aria-label')] }));
  assert.deepEqual(head, { name: '사업부 자료 조사', ver: '2판', manage: false, back: '목록으로 돌아가기',
    chats: [['12-25 14:05', null]],   // 제목이 에이전트 이름이면 만든 시각 / a title equal to the agent name shows the creation time
    intro: ['사업부 자료 조사', '경쟁사 · 시장 · 뉴스를 조사해 보고서 양식으로 정리합니다'],
    chips: BTN_A.map(b => [b.label, b.prompt, false]), fold: ['open', '폴더 열기'], input: [false, '에이전트에게 요청할 내용을 적어 주세요', '보낼 내용'] });
  await shot(page, 'ai_agent_2_empty_chat.png');

  // 칩 = 그 prompt 를 그대로(HTML 로 넣지 않는다) / a chip = its prompt as is (never as HTML)
  await page.click('[data-aa-intro] [data-aa-btn="0"]');
  await waitFor(() => Object.keys(db.turn).length === 1);
  const sid = Object.keys(db.turn)[0];
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/agt_a1\/chats$/).map(c => c.body), [{ acting_user_id: '' }]);   // 써 보기 아님 / not a trial
  assert.deepEqual(callsTo(db, 'POST', /\/messages$/).map(c => c.body.text), [BTN_A[0].prompt]);
  await waitFor(() => streamOpen(db, sid));
  await page.waitForSelector('.ai365-aa-turn .ai365-ag-msg.user');
  assert.equal(await page.$eval('.ai365-aa-turn .ai365-ag-msg.user', e => e.textContent), BTN_A[0].prompt);
  // 새 대화가 목록 맨 위에, 제목은 서버가 붙인 것(첫 메시지 40자, 브라우저에 따로 적지 않는다) / the new conversation tops the list with the
  // server's title (the first message, 40 characters; nothing stored in the browser)
  await page.waitForFunction(id => (document.querySelector('.ai365-aa-chat') || {}).dataset && document.querySelector('.ai365-aa-chat').dataset.aaChat === id, sid, W);
  await page.waitForFunction(t => (document.querySelector('.ai365-aa-chat.on .tt') || {}).textContent === t, BTN_A[0].prompt.slice(0, 40), W);
  assert.deepEqual(await page.evaluate(() => Object.keys(localStorage).filter(k => /^ai365_aa_title:/.test(k))), []);

  // 도구: 웹 검색 2 · 페이지 1 · 묶음 읽기 3(같은 경로 둘) / tools: two web searches, one page, three bundle reads (two on the same path)
  const tool = (id, name, args, label, summary, ms) => {
    db.push(sid, 'tool_call', { call_id: id, tool: name, args, label, group: '' });
    db.push(sid, 'tool_result', { call_id: id, tool: name, ok: true, summary, duration_ms: ms });
  };
  tool('c1', 'ref_read', { path: 'AGENTS.md' }, 'AGENTS.md 읽기', '지시문 40줄', 12);
  tool('c2', 'web_search', { query: 'A사 3분기 실적' }, '웹 검색', '결과 8개', 900);
  tool('c3', 'web_search', { query: 'B사 3분기 실적' }, '웹 검색', '결과 6개', 850);
  tool('c4', 'fetch_page', { url: 'https://example.com/a' }, 'example.com 읽기', '본문 3,200자', 600);
  tool('c5', 'ref_read', { path: 'templates/report.md' }, 'templates/report.md 읽기', '양식 12줄', 8);
  tool('c6', 'ref_read', { path: 'templates/report.md' }, 'templates/report.md 읽기', '양식 12줄', 7);
  const proc = () => page.evaluate(() => { const p = document.querySelector('.ai365-aa-turn [data-aa-proc]'); return p && !p.hidden ? { tx: p.querySelector('.tx').textContent,
    open: p.querySelector('[data-aa-proct]').getAttribute('aria-expanded'), list: !!p.querySelector('.ai365-aa-procl'), state: p.dataset.state } : null; });
  await page.waitForFunction(() => { const p = document.querySelector('.ai365-aa-turn [data-aa-proc] .tx'); return p && /파일 2개 읽음/.test(p.textContent) && /웹 페이지 1개/.test(p.textContent); }, null, W);
  assert.deepEqual(await proc(), { tx: '파일 2개 읽음 · 웹 검색 2번 · 웹 페이지 1개 읽음', open: 'false', list: false, state: 'run' });
  // 흘러나오는 답 → 같은 rid 의 assistant 가 그 자리를 차지 / the streamed answer, then the same-rid assistant takes its place
  const rid = db.turn[sid].rid, full = '## 결과\n\n- **A사**: 매출 12% 늘어남\n- **B사**: 매출 3% 줄어듦 ' + X(6) + '\n\n출처는 아래에 적었습니다.';
  db.delta(sid, [{ rid, text: full.slice(0, 20) }, { rid, text: full.slice(20, 45) }]);
  await page.waitForFunction(() => !!document.querySelector('[data-aa-live]'), null, W);
  db.delta(sid, [{ rid, text: full.slice(45) }]);
  await page.waitForFunction(n => { const s = window.AI365_aiAgent.state(); return s.live && s.live.chars === n; }, full.length, W);
  db.push(sid, 'assistant', { text: full, rid });
  db.push(sid, 'summary', { text: '끝', steps: 4, duration_ms: 12000 });
  db.push(sid, 'status', { state: 'idle' });
  await page.waitForFunction(() => !document.querySelector('[data-aa-live]') && document.querySelector('.ai365-ag-status').hidden, null, W);
  const ans = await page.evaluate(() => {
    const turn = document.querySelector('.ai365-aa-turn'), kids = [...turn.children].map(k => k.className.split(' ').slice(0, 3).join(' '));
    const a = turn.querySelector('.ai365-ag-msg.agent');
    return { kids, h: (a.querySelector('.ai365-md-h') || {}).textContent, items: [...a.querySelectorAll('li')].map(x => x.textContent), live: document.querySelectorAll('[data-aa-live]').length };
  });
  assert.deepEqual(ans, { kids: ['ai365-ag-msg user', 'ai365-aa-proc', 'ai365-ag-msg agent'], h: '결과', items: ['A사: 매출 12% 늘어남', 'B사: 매출 3% 줄어듦 ' + X(6)], live: 0 });
  assert.equal(await xss(page), 0);
  assert.deepEqual(await proc(), { tx: '파일 2개 읽음 · 웹 검색 2번 · 웹 페이지 1개 읽음', open: 'false', list: false, state: 'ok' });
  assert.equal(await page.$eval('[data-aa-proc] [data-aa-du]', e => e.textContent), '12초');
  assert.ok((await st(page)).livePaints >= 1);
  // 진행 중에는 칩이 입력줄 위 작은 줄로 / during a conversation the chips sit in a small row above the composer
  assert.deepEqual(await page.$$eval('[data-aa-chips] [data-aa-btn]', bs => bs.map(b => [b.textContent, b.disabled])), BTN_A.map(b => [b.label, false]));
  await shot(page, 'ai_agent_3_answer.png');
  await page.click('[data-aa-proct]');
  const open = await page.evaluate(() => ({ exp: document.querySelector('[data-aa-proct]').getAttribute('aria-expanded'), focus: document.activeElement.hasAttribute('data-aa-proct'),
    rows: [...document.querySelectorAll('.ai365-aa-procl .ai365-aa-prow')].map(r => [r.dataset.tool, r.querySelector('.lb').textContent, r.querySelector('.sm').textContent, r.querySelector('.st').className]) }));
  assert.deepEqual(open, { exp: 'true', focus: true, rows: [['ref_read', 'AGENTS.md 읽기', '지시문 40줄', 'st ok'], ['web_search', '웹 검색', '결과 8개', 'st ok'], ['web_search', '웹 검색', '결과 6개', 'st ok'],
    ['fetch_page', 'example.com 읽기', '본문 3,200자', 'st ok'], ['ref_read', 'templates/report.md 읽기', '양식 12줄', 'st ok'], ['ref_read', 'templates/report.md 읽기', '양식 12줄', 'st ok']] });
  await shot(page, 'ai_agent_4_process_open.png');
  await page.keyboard.press('Enter');   // 키보드로 접기 / collapse with the keyboard
  assert.equal(await page.$eval('[data-aa-proct]', b => b.getAttribute('aria-expanded')), 'false');
});

/* ── 승인 카드 · 다시 시도 / approval cards and retry ── */
test('an overwrite approval is an always-open card with the preview diff, [Allow] and [Deny] only; allowing posts the decision and the card turns decided; a retryable error gets [Retry]', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const sid = await sendText(page, db, '보고서 양식에 결과를 채워 줘');
  const DIFF = '--- a/report.md\n+++ b/report.md\n@@ -1,4 +1,5 @@\n # 주간 보고\n-작성자: \n+작성자: 이도윤\n+기간: 12-22 ~ 12-26\n 요약 ' + X(7) + '\n';
  db.push(sid, 'tool_call', { call_id: 'w1', tool: 'write_file', args: { path: 'out/new.md' }, label: 'out/new.md 쓰기', group: 'write' });
  db.push(sid, 'tool_result', { call_id: 'w1', tool: 'write_file', ok: true, summary: '새 파일 · 3줄', duration_ms: 20 });   // 새 파일은 묻지 않는다 / new files never ask
  db.push(sid, 'tool_call', { call_id: 'e1', tool: 'edit_file', args: { path: 'report.md' }, label: 'report.md 고치기', group: 'write' });
  db.push(sid, 'approval', { approval_id: 'ap1', call_id: 'e1', tool: 'edit_file', args: { path: 'report.md' }, label: 'report.md 고치기', reason: 'overwrite', decision: 'pending',
    preview: { diff: DIFF, added: 2, removed: 1, new_file: false, truncated: false } });
  db.push(sid, 'status', { state: 'waiting', step: 2 });
  await page.waitForSelector('[data-aa-appr="ap1"] [data-aa-dec]');
  const card = await page.evaluate(() => {
    const c = document.querySelector('[data-aa-appr="ap1"]');
    return { title: c.querySelector('.hd b').textContent, path: c.querySelector('.ar').textContent, rs: !!c.querySelector('.rs'), stat: c.querySelector('.ai365-ag-apvh').textContent,
      lines: [...c.querySelectorAll('.ai365-ag-diff .l')].map(l => l.className.replace('l', '').trim() + ':' + l.querySelector('span').textContent),
      btns: [...c.querySelectorAll('[data-aa-dec]')].map(b => [b.dataset.aaDec, b.textContent]), role: c.getAttribute('role'), label: c.getAttribute('aria-label'),
      status: document.querySelector('.ai365-ag-status .tx').textContent, proc: document.querySelector('[data-aa-proc] .tx').textContent, wait: document.querySelector('[data-aa-proc] .wt').textContent };
  });
  // 저장은 성공한 쓰기만 센다(승인을 기다리는 고치기는 따로, L2) / saved counts successful writes only (the edit awaiting approval is apart, L2)
  assert.deepEqual(card, { title: '원래 있던 파일을 고칩니다', path: 'report.md', rs: false, stat: '+2 −1',
    lines: ['h:--- a/report.md', 'h:+++ b/report.md', 'k:@@ -1,4 +1,5 @@', ': # 주간 보고', 'd:-작성자: ', 'a:+작성자: 이도윤', 'a:+기간: 12-22 ~ 12-26', ': 요약 ' + X(7)],
    btns: [['allow', '허용'], ['deny', '거부']], role: 'group', label: '원래 있던 파일을 고칩니다', status: '승인을 기다리는 중', proc: '파일 1개 저장', wait: '승인 대기 1' });
  assert.equal(await xss(page), 0);
  await shot(page, 'ai_agent_5_overwrite.png');
  await page.click('[data-aa-appr="ap1"] [data-aa-dec="allow"]');
  await waitFor(() => callsTo(db, 'POST', /\/approvals\/ap1$/).length === 1);
  assert.deepEqual(callsTo(db, 'POST', /\/approvals\/ap1$/)[0].body, { acting_user_id: '', decision: 'allow' });
  await page.waitForSelector('[data-aa-appr="ap1"].done');
  assert.deepEqual(await page.$eval('[data-aa-appr="ap1"]', c => [c.dataset.dec, c.querySelector('.res').textContent.replace(/\d{2}:\d{2}$/, ''), c.querySelectorAll('[data-aa-dec]').length, c.querySelectorAll('.ai365-ag-diff').length]),
    ['allow', '허용함', 0, 0]);   // 결정 뒤엔 한 줄 / once decided, one line
  db.push(sid, 'tool_result', { call_id: 'e1', tool: 'edit_file', ok: true, summary: '3줄 바뀜', duration_ms: 15 });
  await page.waitForFunction(() => document.querySelector('[data-aa-proc] .tx').textContent === '파일 2개 저장' && !document.querySelector('[data-aa-proc] .wt'), null, W);
  // 오류로 끝난 턴 → [다시 시도] / a turn ending in an error → [Retry]
  db.push(sid, 'error', { message: '모델이 응답하지 못했습니다', retryable: true });
  db.push(sid, 'status', { state: 'error' });
  await page.waitForSelector('.ai365-ag-err [data-aa="retry"]');
  assert.deepEqual(await page.$eval('.ai365-ag-err', e => [e.querySelector('.tx').textContent, e.querySelector('[data-aa="retry"]').getAttribute('aria-label')]),
    ['모델이 응답하지 못했습니다', '마지막 요청 다시 시도']);
  await page.click('.ai365-ag-err [data-aa="retry"]');
  await waitFor(() => callsTo(db, 'POST', /\/retry$/).length === 1);
  await page.waitForSelector('.ai365-aa-turn .ai365-ag-mark.retry');
  assert.equal(await page.$('.ai365-ag-err [data-aa="retry"]'), null);   // 다시 시도 뒤엔 버튼이 없다 / no button once retried
  // 실행 중 [중단] → 중단 구분선 / [Stop] while running → the stop divider
  assert.equal(await page.$eval('[data-aa="stop"]', b => b.hidden), false);
  await page.click('[data-aa="stop"]');
  await page.waitForSelector('.ai365-ag-mark.stopped');
  assert.equal(await page.$eval('.ai365-ag-mark.stopped', e => e.textContent.replace(/\s+/g, ' ').trim()), '실행을 중단했습니다 · 사용자가 중단했습니다다시 시도');
});

/* ── 내 폴더 / my folder ── */
test('a required folder blocks the input until [Open folder]; opening creates the conversation, PATCHes browser_folder and answers tool requests through agentic.js', async (t) => {
  const { page, db } = await app(t);
  await page.evaluate(() => window.__fsBuild('주간메모', { 'notes.md': '# 메모\n- 월: 기획 회의\n- 화: 고객 미팅\n', old: { 'plan.txt': '계획' } }));
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  const blocked = await page.evaluate(() => ({ dis: document.getElementById('ai365AaInput').disabled, ph: document.getElementById('ai365AaInput').placeholder,
    fold: document.querySelector('[data-aa-fold]').dataset.state, tx: document.querySelector('[data-aa-fold] .tx').textContent, chip: document.querySelector('[data-aa-intro] [data-aa-btn]').disabled,
    manage: !!document.querySelector('[data-aa="manage"]') }));
  assert.deepEqual(blocked, { dis: true, ph: '폴더를 먼저 열어 주세요', fold: 'need', tx: '폴더를 먼저 열어 주세요', chip: true, manage: true });
  assert.equal(callsTo(db, 'POST', /\/chats$/).length, 0);   // 열기 전엔 대화를 만들지 않는다 / no conversation before opening
  await page.evaluate(() => window.__fsPickQueue.push('주간메모'));
  await page.click('[data-aa-fold] [data-aa="folder"]');
  await page.waitForFunction(() => (document.querySelector('[data-aa-fold]') || {}).dataset && document.querySelector('[data-aa-fold]').dataset.state === 'ready', null, W);
  const sid = Object.keys(db.sessions).find(k => db.sessions[k].agent_id === 'agt_m1');
  assert.deepEqual([db.sess(sid).folder, callsTo(db, 'PATCH', /\/api\/agentic\/sessions\//).map(c => c.body)], ['주간메모', [{ acting_user_id: '', browser_folder: '주간메모' }]]);
  const ready = await page.evaluate(() => ({ tx: document.querySelector('[data-aa-fold] .tx').textContent, btn: document.querySelector('[data-aa-fold] button').textContent,
    hint: document.querySelector('[data-aa-fold] .hint').textContent, dis: document.getElementById('ai365AaInput').disabled }));
  assert.deepEqual(ready, { tx: '주간메모', btn: '바꾸기', hint: '새 파일은 바로 저장하고, 원래 있던 파일을 고칠 때만 먼저 묻습니다', dis: false });
  // 도구 요청: 읽기 · 새 파일 쓰기(agentic.js 의 실행과 대기열) / tool requests: a read and a new-file write (agentic.js's execution and queue)
  await sendText(page, db, '이번 주 메모로 주간 보고서를 만들어 줘');
  const r1 = db.ask(sid, 'read', { path: 'notes.md' });
  const r2 = db.ask(sid, 'write', { path: 'out/weekly.md', text: '# 주간 보고서\n' });
  await waitFor(() => db.reqs[r1].answered && db.reqs[r2].answered);
  assert.deepEqual([db.reqs[r1].answer.ok, db.reqs[r1].answer.result.text, db.reqs[r2].answer.ok, db.reqs[r2].answer.result.created],
    [true, '# 메모\n- 월: 기획 회의\n- 화: 고객 미팅\n', true, true]);
  assert.equal(await page.evaluate(() => window.__fsGet('주간메모/out/weekly.md')), '# 주간 보고서\n');
  assert.deepEqual((await st(page)).fs, { handle: true, name: '주간메모', perm: 'granted', waiting: 0, running: 0, unsent: 0 });
  // 권한이 풀리면(Agentic 과 같은 규칙) 그 요청은 denied 로 답하고 줄이 [허용]을 묻는다 → 다음 요청은 기다렸다가 허용 뒤에 실행
  // A lost permission (the Agentic rules): that request answers denied and the row asks [Allow]; the next one waits and runs after the grant
  await page.evaluate(() => { window.__fsPerm = 'prompt'; window.__fsRead = 'prompt'; });
  const r3 = db.ask(sid, 'read', { path: 'old/plan.txt' });
  await waitFor(() => db.reqs[r3].answered);
  assert.deepEqual([db.reqs[r3].answer.ok, db.reqs[r3].answer.code], [false, 'denied']);
  await page.waitForFunction(() => document.querySelector('[data-aa-fold]').dataset.state === 'prompt', null, W);
  const r4 = db.ask(sid, 'read', { path: 'old/plan.txt' });
  await page.waitForFunction(() => /에이전트가 폴더를 기다리고 있습니다\(1\)/.test(document.querySelector('[data-aa-fold] .tx').textContent), null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-fold] .tx').textContent, document.querySelector('[data-aa-fold] button').textContent]),
    ["폴더 '주간메모' 접근을 허용해 주세요 · 에이전트가 폴더를 기다리고 있습니다(1)", '허용']);
  assert.equal(db.reqs[r4].answered, false);
  await page.evaluate(() => { window.__fsGrant = 'granted'; });
  await page.click('[data-aa-fold] [data-aa="grant"]');
  await waitFor(() => db.reqs[r4].answered);
  assert.deepEqual([db.reqs[r4].answer.ok, db.reqs[r4].answer.result.text], [true, '계획']);
  await page.waitForFunction(() => document.querySelector('[data-aa-fold]').dataset.state === 'ready', null, W);
});

test('without showDirectoryPicker the folder row explains where it works and a required folder keeps the input blocked', async (t) => {
  const { page } = await app(t, { noFs: true });
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-fold]').dataset.state, document.querySelector('[data-aa-fold] .tx').textContent,
    !!document.querySelector('[data-aa-fold] button'), document.getElementById('ai365AaInput').disabled]),
  ['off', '이 브라우저 · 주소에서는 내 컴퓨터 폴더 열기를 쓸 수 없습니다(Edge · Chrome 의 https 또는 localhost 에서만)', false, true]);
});

/* ── 관리 / manage ── */
test('[Manage] lists the versions with the current one, rolls back after a confirmation, unpublishes, and deletes after a confirmation', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  await page.click('[data-aa="manage"]');
  await page.waitForSelector('[data-aa-ov="manage"] .ai365-ag-dver');
  const dlg = () => page.evaluate(() => {
    const d = document.querySelector('[data-aa-ov="manage"] .ai365-ag-dlg');
    return { role: d.getAttribute('role'), title: d.querySelector('h3').textContent, badge: d.querySelector('[data-aa-dstat]').textContent,
      rows: [...d.querySelectorAll('.ai365-ag-dver')].map(r => [r.querySelector('.n').textContent, r.querySelector('.nt').textContent, r.querySelector('button') ? r.querySelector('button').textContent : r.querySelector('.ai365-ag-dst').textContent]) };
  });
  // 옛 판 = [이 판으로 되돌리기], 메모가 빈 판 = '(메모 없음)'(E4) / older versions = [Roll back to this version], an empty note = '(no note)' (E4)
  assert.deepEqual(await dlg(), { role: 'dialog', title: '에이전트 관리', badge: '지금 3판 · 배포 중',
    rows: [['3판', '양식 파일 추가', '현재'], ['2판', '지시문 다듬기', '이 판으로 되돌리기'], ['1판', '(메모 없음)', '이 판으로 되돌리기']] });
  await page.click('[data-aa-drb="2"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-ov="manage"] .ai365-ag-dconf b').textContent, document.querySelector('[data-aa-m="rollback"]').textContent]),
    ['2판으로 되돌릴까요?', '되돌리기']);
  assert.equal(callsTo(db, 'POST', /rollback$/).length, 0);   // 확인 전엔 부르지 않는다 / not before the confirmation
  await page.click('[data-aa-m="rollback"]');
  await waitFor(() => callsTo(db, 'POST', /rollback$/).length === 1);
  assert.deepEqual(callsTo(db, 'POST', /rollback$/)[0].body, { acting_user_id: '', n: 2 });
  await page.waitForFunction(() => (document.querySelector('[data-aa-dstat]') || {}).textContent === '지금 2판 · 배포 중', null, W);
  // 지금보다 새 판 = [이 판으로 바꾸기], 확인도 '바꾸기'(E4) / a version newer than the current one = [Switch to this version], confirmed with 'Switch' (E4)
  await page.waitForFunction(() => (document.querySelector('[data-aa-dver="3"] button') || {}).textContent === '이 판으로 바꾸기', null, W);
  await page.click('[data-aa-drb="3"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-dconf b').textContent, document.querySelector('[data-aa-m="rollback"]').textContent]), ['3판으로 바꿀까요?', '바꾸기']);
  await page.click('[data-aa-m="cno"]');
  await page.click('[data-aa-m="unpub"]');
  await page.waitForFunction(() => (document.querySelector('[data-aa-dstat]') || {}).textContent === '지금 2판 · 내림', null, W);
  assert.deepEqual(callsTo(db, 'POST', /\/status$/).map(c => c.body.status), ['unpublished']);
  assert.ok(await page.$('[data-aa-m="pub"]'));
  // Esc 로 닫히고 초점은 [관리]로 / Esc closes and focus returns to [Manage]
  await page.keyboard.press('Escape');
  assert.deepEqual(await page.evaluate(() => [!!document.querySelector('[data-aa-ov]'), document.activeElement.dataset.aa]), [false, 'manage']);
  await page.click('[data-aa="manage"]');
  await page.waitForSelector('[data-aa-m="ask-delete"]');
  await page.click('[data-aa-m="ask-delete"]');
  assert.equal(await page.$eval('.ai365-ag-dconf b', e => e.textContent), '이 에이전트를 삭제할까요?');
  await page.click('[data-aa-m="delete"]');
  await page.waitForSelector('.ai365-aa-grid [data-aa-card="agt_a1"]');
  assert.deepEqual([callsTo(db, 'DELETE', /\/api\/agents\/agt_m1$/).length, await page.$('[data-aa-card="agt_m1"]')], [1, null]);
});

/* ── 좁은 폭 · EN · Agentic 의 open() / narrow width, EN and open() from Agentic ── */
test('at 390px the cards fall into one column and the conversation list becomes a drawer from the header', async (t) => {
  const { page, db } = await app(t, { width: 390, height: 844 });
  await page.evaluate(() => { const s = document.getElementById('sidebar'); if (s) s.classList.add('collapsed'); });
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  const cols = await page.$$eval('.ai365-aa-grid > div', ds => new Set(ds.map(d => Math.round(d.getBoundingClientRect().left))).size);
  assert.equal(cols, 1);
  await shot(page, 'ai_agent_8_narrow_list.png');
  await openAgent(page, 'agt_a1');
  const side = () => page.evaluate(() => { const s = document.querySelector('.ai365-aa-side'); return [getComputedStyle(s).display, document.querySelector('[data-aa="chats"]').getAttribute('aria-expanded')]; });
  assert.deepEqual(await side(), ['none', 'false']);
  await page.click('[data-aa="chats"]');
  assert.deepEqual(await side(), ['flex', 'true']);
  await page.keyboard.press('Escape');
  assert.deepEqual(await side(), ['none', 'false']);
  const sid = await sendText(page, db, '오늘 뉴스 요약해 줘');
  db.push(sid, 'tool_call', { call_id: 'n1', tool: 'web_search', args: { query: '업계 뉴스' }, label: '웹 검색', group: 'web' });
  db.push(sid, 'tool_result', { call_id: 'n1', tool: 'web_search', ok: true, summary: '결과 5개', duration_ms: 700 });
  db.push(sid, 'assistant', { text: '오늘의 업계 뉴스 세 가지입니다.\n\n1. 신제품 발표\n2. 공급망 회복\n3. 금리 동결', rid: db.turn[sid].rid });
  db.push(sid, 'summary', { text: '끝', steps: 2, duration_ms: 5200 });
  db.push(sid, 'status', { state: 'idle' });
  await page.waitForSelector('.ai365-aa-turn .ai365-ag-msg.agent');
  const w = await page.evaluate(() => [document.querySelector('.ai365-aa-conv').getBoundingClientRect().width, document.documentElement.scrollWidth <= window.innerWidth + 1]);
  assert.ok(w[0] > 250 && w[1], JSON.stringify(w));
  await shot(page, 'ai_agent_8b_narrow_chat.png');
});

test('English labels for the list, the agent view, the work line and the folder row; Agentic open() starts a trial conversation marked as such', async (t) => {
  const { page, db } = await app(t);
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.getElementById('homeInput').placeholder === 'How can I help you?');
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-aa-ltop p').textContent, document.querySelector('[data-aa="search"]').placeholder,
    document.querySelector('[data-aa-card="agt_m1"] .ai365-aa-tag.mine').textContent, document.querySelector('[data-aa-card="agt_m3"] [data-aa-st]').textContent,
    document.querySelector('[data-aa-card="agt_a1"] .ft .ai365-aa-tag').textContent]),
  ['Pick a deployed agent and start a conversation', 'Search agents', 'Mine', 'Unpublished', 'v2']);
  await openAgent(page, 'agt_a1');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa="new"]').textContent, document.querySelector('[data-aa-fold] .lb').textContent,
    document.querySelector('[data-aa-fold] button').textContent, document.getElementById('ai365AaInput').placeholder]),
  ['New conversation', 'My folder', 'Open folder', 'Tell the agent what you need']);
  const sid = await sendText(page, db, 'hello');
  db.push(sid, 'tool_call', { call_id: 'q1', tool: 'web_search', args: { query: 'x' }, label: 'Web search', group: 'web' });
  db.push(sid, 'tool_result', { call_id: 'q1', tool: 'web_search', ok: false, summary: 'failed', duration_ms: 100 });
  // 실패한 호출은 '웹 검색 n번' 에 세지 않고 '실패 n' 으로만(L2) / a failed call is not counted as a web search, only as failed (L2)
  await page.waitForFunction(() => (document.querySelector('[data-aa-proc] .bad') || {}).textContent === 'Failed: 1', null, W);
  assert.deepEqual(await page.evaluate(() => [!!document.querySelector('[data-aa-proc] .tx'), document.querySelector('[data-aa-proct]').getAttribute('aria-label').replace(/ · [^·]*$/, '')]),
    [false, 'Work steps: Failed: 1']);
  // Agentic 배포 대화 상자의 [써 보기]가 부르는 open() / the open() that the deploy dialog's [Try it] calls
  const trial = db.mkSession(db.agent('agt_m2'), true);
  await page.evaluate(id => window.AI365_aiAgent.open({ agent: 'agt_m2', session: id, preview: true }), trial.id);
  await page.waitForFunction(id => { const s = window.AI365_aiAgent.state(); return s.agent === 'agt_m2' && s.session === id && !document.querySelector('.ai365-aa-tx .ai365-aa-load'); }, trial.id, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-ver]').dataset.aaVer, document.querySelector('[data-aa-ver]').textContent,
    document.querySelector('.ai365-aa-chat.on .ai365-aa-tag.try').textContent, window.AI365_aiAgent.state().preview]), ['try', 'Try it', 'Try it', true]);
  // 새 대화도 써 보기(배포 전 에이전트) / a new conversation is a trial too (a not-deployed agent)
  await page.click('[data-aa="new"]');
  await page.fill('#ai365AaInput', '써 보기 질문');
  await page.press('#ai365AaInput', 'Enter');
  await waitFor(() => callsTo(db, 'POST', /\/api\/agents\/agt_m2\/chats$/).length === 1);
  assert.deepEqual(callsTo(db, 'POST', /\/api\/agents\/agt_m2\/chats$/)[0].body, { acting_user_id: '', preview: true });
});

/* ── 수정 라운드(2026-12-27) / the fix round ── */
const loaded = page => page.waitForFunction(() => !document.querySelector('.ai365-aa-tx .ai365-aa-load'), null, W);

// M1 · E2 · L8 · T1 · T2
test('a running conversation whose folder is not open here: the same-named folder relinks without a PATCH and the waiting request runs; another name waits for the run to end', async (t) => {
  const { page, db } = await app(t);
  await page.evaluate(() => { window.__fsBuild('주간메모', { 'notes.md': '# 메모\n' }); window.__fsBuild('다른폴더', { 'a.txt': 'a' }); });
  const s = db.mkSession(db.agent('agt_m1'), false, { folder: '주간메모' });
  db.push(s.id, 'user', { text: '이번 주 메모 정리해 줘' });
  db.push(s.id, 'status', { state: 'running', step: 1 });
  const req = db.ask(s.id, 'read', { path: 'notes.md' });   // 화면이 열리기 전의 요청(SSE 로 다시 오지 않는다, T1) / sent before the view opened (never replayed on the SSE, T1)
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  await page.click('[data-aa-chat="' + s.id + '"]');
  // GET …/tool-requests 로 받은 요청이 폴더를 기다린다 / the request fetched with GET …/tool-requests waits for the folder
  await page.waitForFunction(() => /에이전트가 폴더를 기다리고 있습니다\(1\)/.test((document.querySelector('[data-aa-fold] .tx') || {}).textContent || ''), null, W);
  assert.deepEqual(await page.evaluate(() => { const f = document.querySelector('[data-aa-fold]'), b = f.querySelector('button');
    return [f.dataset.state, f.querySelector('.tx').textContent, b.textContent, b.disabled, f.getAttribute('role'), f.getAttribute('aria-live'), window.AI365_aiAgent.state().status]; }),
  ['nohandle', "이 대화의 폴더 '주간메모' 을(를) 이 브라우저에서 다시 열어 주세요 · 에이전트가 폴더를 기다리고 있습니다(1)", '폴더 열기', false, 'status', 'polite', 'running']);
  assert.ok(callsTo(db, 'GET', new RegExp(s.id + '/tool-requests$')).length >= 1);
  // 이름이 다른 폴더: 실행 중엔 묻지도 PATCH 하지도 않는다(서버도 409) / another name: no question and no PATCH during the run (the server 409s too)
  await page.evaluate(() => window.__fsPickQueue.push('다른폴더'));
  await page.click('[data-aa-fold] [data-aa="folder"]');
  await page.waitForFunction(() => document.getElementById('toast').textContent === '실행이 끝난 뒤 바꿀 수 있습니다', null, W);
  assert.deepEqual([callsTo(db, 'PATCH', /\/api\/agentic\/sessions\//).length, db.dialogs.length, db.reqs[req].answered, (await st(page)).fs.handle], [0, 0, false, false]);
  // 같은 이름 = PATCH 없이 핸들만 잇고 기다리던 요청이 실행된다 / the same name relinks the handle without a PATCH and the waiting request runs
  await page.evaluate(() => window.__fsPickQueue.push('주간메모'));
  await page.click('[data-aa-fold] [data-aa="folder"]');
  await waitFor(() => db.reqs[req].answered);
  assert.deepEqual([db.reqs[req].answer.ok, db.reqs[req].answer.result.text, callsTo(db, 'PATCH', /\/api\/agentic\/sessions\//).length], [true, '# 메모\n', 0]);
  await page.waitForFunction(() => document.querySelector('[data-aa-fold]').dataset.state === 'ready', null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-fold] [data-aa="folder-change"]').disabled, window.AI365_aiAgent.state().fs.name]), [true, '주간메모']);   // 실행 중 [바꾸기] 막힘 / [Change] off while running
});

// M4 · X3 · X5 · E5 · L2
test('approval cards: a first-seen address shows the full URL as text; work_get shows where the file lands with a binary note; an outside action reads in plain words; denied and failed calls are counted apart', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const sid = await sendText(page, db, '실적 파일을 가져와 정리해 줘');
  const URL1 = 'https://new.example.com/report?q=<b>&x=1';
  db.push(sid, 'tool_call', { call_id: 'f1', tool: 'fetch_page', args: { url: URL1 }, label: 'new.example.com 접속', group: 'web' });
  db.push(sid, 'approval', { approval_id: 'apf', call_id: 'f1', tool: 'fetch_page', args: { url: URL1 }, label: 'new.example.com 접속', reason: 'fetch_url', decision: 'pending' });
  db.push(sid, 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('[data-aa-appr="apf"] [data-aa-dec]');
  const card = id => page.evaluate(i => { const c = document.querySelector('[data-aa-appr="' + i + '"]');
    return { title: c.querySelector('.hd b').textContent, ar: (c.querySelector('.ar') || {}).textContent || '', rs: [...c.querySelectorAll('.rs')].map(r => r.textContent),
      diff: !!c.querySelector('.ai365-ag-diff, [data-aa-preview]'), links: c.querySelectorAll('a').length, btns: [...c.querySelectorAll('[data-aa-dec]')].map(b => b.textContent) }; }, id);
  assert.deepEqual(await card('apf'), { title: '처음 보는 주소에 접속하려 합니다', ar: URL1, rs: [], diff: false, links: 0, btns: ['허용', '거부'] });   // 항상 허용 없음 · 링크 아님 / no always-allow, not a link
  assert.equal(await xss(page), 0);
  await shot(page, 'fix_fetch_url_card.png');
  await page.click('[data-aa-appr="apf"] [data-aa-dec="deny"]');
  await waitFor(() => callsTo(db, 'POST', /\/approvals\/apf$/).length === 1);
  db.push(sid, 'tool_result', { call_id: 'f1', tool: 'fetch_page', ok: false, summary: '거부됨', duration_ms: 1 });
  // work_get 두 번(같은 to) = 파일 1개, 덮어쓰는 work_get(이진) 승인 · 바깥 MCP 승인 / two work_get calls to one destination = one file; an overwriting binary work_get and an outside MCP action
  for (const id of ['g1', 'g2']) {
    db.push(sid, 'tool_call', { call_id: id, tool: 'work_get', args: { path: '/work/out/실적.xlsx', to: 'reports/실적.xlsx' }, label: 'reports/실적.xlsx 로 가져오기', group: 'write' });
    db.push(sid, 'tool_result', { call_id: id, tool: 'work_get', ok: true, summary: '12 KB', duration_ms: 30 });
  }
  db.push(sid, 'tool_call', { call_id: 'g3', tool: 'work_get', args: { path: '/work/out/차트.png', to: 'reports/차트.png' }, label: 'reports/차트.png 로 가져오기', group: 'write' });
  db.push(sid, 'approval', { approval_id: 'apg', call_id: 'g3', tool: 'work_get', args: { path: '/work/out/차트.png', to: 'reports/차트.png' }, label: 'reports/차트.png 로 가져오기',
    reason: 'overwrite', decision: 'pending', binary: true });
  db.push(sid, 'tool_call', { call_id: 'm1', tool: 'mcp_tool', args: { tool: 'send' }, label: '메일 보내기', group: 'mcp' });
  db.push(sid, 'approval', { approval_id: 'apm', call_id: 'm1', tool: 'mcp_tool', args: { tool: 'send' }, label: '메일 보내기', reason: 'mcp_action', decision: 'pending' });
  db.push(sid, 'status', { state: 'waiting', step: 4 });
  await page.waitForSelector('[data-aa-appr="apm"] [data-aa-dec]');
  assert.deepEqual(await card('apg'), { title: '원래 있던 파일을 고칩니다', ar: 'reports/차트.png', rs: ['미리보기를 만들 수 없는 파일입니다'], diff: false, links: 0, btns: ['허용', '거부'] });
  assert.deepEqual((await card('apm')).rs, ['외부 시스템에 작업을 요청합니다. 계속하려면 허용해 주세요']);
  const line = () => page.evaluate(() => { const h = document.querySelector('[data-aa-proct]');
    return [(h.querySelector('.tx') || {}).textContent || '', [...h.querySelectorAll('.bad, .wt')].map(x => x.className + ':' + x.textContent), h.hasAttribute('aria-controls')]; });
  assert.deepEqual(await line(), ['파일 1개 저장', ['bad:거부 1', 'wt:승인 대기 2'], false]);   // 접힌 동안 aria-controls 없음 / no aria-controls while collapsed (L8)
  await page.click('[data-aa-appr="apg"] [data-aa-dec="allow"]');
  await waitFor(() => callsTo(db, 'POST', /\/approvals\/apg$/).length === 1);
  db.push(sid, 'tool_result', { call_id: 'g3', tool: 'work_get', ok: true, summary: '40 KB', duration_ms: 50 });
  await page.click('[data-aa-appr="apm"] [data-aa-dec="allow"]');
  await waitFor(() => callsTo(db, 'POST', /\/approvals\/apm$/).length === 1);
  db.push(sid, 'tool_result', { call_id: 'm1', tool: 'mcp_tool', ok: false, summary: '메일 서버 오류', duration_ms: 400 });
  await page.waitForFunction(() => (document.querySelector('[data-aa-proct] .tx') || {}).textContent === '파일 2개 저장' && !document.querySelector('[data-aa-proct] .wt'), null, W);
  assert.deepEqual(await line(), ['파일 2개 저장', ['bad:거부 1', 'bad:실패 1'], false]);
  await page.click('[data-aa-proct]');
  assert.deepEqual(await page.evaluate(() => { const h = document.querySelector('[data-aa-proct]'); return [h.getAttribute('aria-controls') === document.querySelector('.ai365-aa-procl').id, !!document.querySelector('.ai365-aa-procl').id]; }), [true, true]);
});

// L9 · X4
test('folder ops: write with create_only refuses an existing file, read_b64 and write_b64 carry bytes (too_big with the size), and an unknown op answers unsupported', async (t) => {
  const { page, db } = await app(t);
  await page.evaluate(() => window.__fsBuild('작업', { 'notes.md': '원래 글' }));
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  await page.evaluate(() => window.__fsPickQueue.push('작업'));
  await page.click('[data-aa-fold] [data-aa="folder"]');
  await page.waitForFunction(() => document.querySelector('[data-aa-fold]').dataset.state === 'ready', null, W);
  const sid = Object.keys(db.sessions).find(k => db.sessions[k].agent_id === 'agt_m1');
  await waitFor(() => streamOpen(db, sid));
  const ans = async (op, args) => { const id = db.ask(sid, op, args); await waitFor(() => db.reqs[id].answered); return db.reqs[id].answer; };
  const a1 = await ans('write', { path: 'notes.md', text: '덮어씀', create_only: true });
  assert.deepEqual([a1.ok, a1.code, await page.evaluate(() => window.__fsGet('작업/notes.md'))], [false, 'exists', '원래 글']);
  const a2 = await ans('write', { path: 'new.md', text: '새 글', create_only: true });
  assert.deepEqual([a2.ok, a2.result.created, await page.evaluate(() => window.__fsGet('작업/new.md'))], [true, true, '새 글']);
  const B64 = Buffer.from([0, 1, 2, 250, 255, 0x80]).toString('base64');
  const a3 = await ans('write_b64', { path: 'bin/a.bin', b64: B64 });
  assert.deepEqual([a3.ok, a3.result.bytes, a3.result.created], [true, 6, true]);
  const a4 = await ans('read_b64', { path: 'bin/a.bin' });
  assert.deepEqual([a4.ok, a4.result.b64, a4.result.size], [true, B64, 6]);
  const a5 = await ans('read_b64', { path: 'bin/a.bin', max_bytes: 4 });
  assert.deepEqual([a5.ok, a5.code, a5.size, a5.result.size], [false, 'too_big', 6, 6]);
  const a6 = await ans('write_b64', { path: 'bin/a.bin', b64: B64, create_only: true });
  assert.deepEqual([a6.ok, a6.code], [false, 'exists']);
  const a7 = await ans('zip', { path: '.' });
  assert.deepEqual([a7.ok, a7.code], [false, 'unsupported']);
});

// L1 · X6 · T4 · T5
test('a past conversation with an agent that can no longer be used opens read-only under a notice band; my unpublished agent stays readable, is not switched to trials and [Manage] publishes it again', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_c1"]');
  await page.click('[data-aa-card="agt_c1"]');
  await page.waitForFunction(() => { const s = window.AI365_aiAgent.state(); return s.agent === 'agt_c1' && !!s.session; }, null, W);
  await loaded(page);
  const view = () => page.evaluate(() => { const b = document.querySelector('[data-aa-band]');
    return { band: b.hidden ? null : [b.querySelector('b').textContent, b.querySelector('.sub').textContent, b.getAttribute('role')], input: document.getElementById('ai365AaInput').disabled,
      newBtn: document.querySelector('.ai365-aa-side [data-aa="new"]').disabled, chips: document.querySelector('[data-aa-chips]').hidden, fold: document.querySelector('[data-aa-fold]').hidden,
      manage: !!document.querySelector('[data-aa="manage"]'), msgs: [...document.querySelectorAll('.ai365-aa-turn .ai365-ag-msg')].map(m => m.textContent),
      title: (document.querySelector('.ai365-aa-chat.on .tt') || {}).textContent, s: [window.AI365_aiAgent.state().unavailable, window.AI365_aiAgent.state().preview] }; });
  assert.deepEqual(await view(), { band: ['이 에이전트는 지금 쓸 수 없습니다', '지난 대화는 읽을 수 있습니다.', 'status'], input: true, newBtn: true, chips: true, fold: true, manage: false,
    msgs: ['11월 출장비 정산해 줘', '11월 출장비는 3건, 합계 412,000원입니다.'], title: '11월 출장비 정산해 줘', s: [true, false] });
  assert.deepEqual([callsTo(db, 'POST', /\/chats$/).length, callsTo(db, 'GET', /^\/api\/agents\/agt_c1$/).length], [0, 1]);
  await shot(page, 'fix_unpublished_band.png');
  // 내가 내린 에이전트: 써 보기로 바꾸지 않고 지난 대화를 읽는다 → [관리] › 다시 올리기 → 띠가 걷히고 보낼 수 있다
  // My unpublished agent: not switched to trials, its past chat is read → [Manage] › Publish again → the band goes and sending works
  await page.click('[data-aa="back"]');
  await page.waitForSelector('[data-aa-card="agt_m3"]');
  await page.click('[data-aa-card="agt_m3"]');
  await page.waitForFunction(() => { const s = window.AI365_aiAgent.state(); return s.agent === 'agt_m3' && !!s.session; }, null, W);
  await loaded(page);
  const mine = await view();
  assert.deepEqual([mine.band, mine.input, mine.newBtn, mine.manage, mine.s], [['이 에이전트는 지금 쓸 수 없습니다', '관리에서 다시 올리면 새 대화를 시작할 수 있습니다.', 'status'], true, true, true, [true, false]]);
  await page.click('[data-aa="manage"]');
  await page.waitForSelector('[data-aa-m="pub"]');
  await page.click('[data-aa-m="pub"]');
  await page.waitForFunction(() => document.querySelector('[data-aa-band]').hidden && !document.getElementById('ai365AaInput').disabled, null, W);
  await page.keyboard.press('Escape');
  assert.equal(await page.$eval('.ai365-aa-side [data-aa="new"]', b => b.disabled), false);
  await sendText(page, db, '견적을 다시 비교해 줘');
  assert.deepEqual(callsTo(db, 'POST', /\/api\/agents\/agt_m3\/chats$/).length, 0);   // 써 보기 대화를 만들지 않았다 / no trial chat was made
  // 보던 중 다른 곳에서 내려가면 새 대화 만들기가 409 → 카드를 다시 읽고 띠 / unpublished elsewhere while open: a new chat gets 409, the card is read again and the band shows
  await page.click('[data-aa="back"]');
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const reads = callsTo(db, 'GET', /^\/api\/agents\/agt_a1$/).length;
  db.agent('agt_a1').status = 'unpublished';
  await page.fill('#ai365AaInput', '이번 주 뉴스');
  await page.press('#ai365AaInput', 'Enter');
  await page.waitForFunction(() => !document.querySelector('[data-aa-band]').hidden, null, W);
  assert.deepEqual([callsTo(db, 'POST', /\/api\/agents\/agt_a1\/chats$/).length, callsTo(db, 'GET', /^\/api\/agents\/agt_a1$/).length - reads, await page.$eval('#toast', e => e.textContent),
    await page.$eval('#ai365AaInput', e => [e.disabled, e.value])], [1, 1, '이 에이전트는 지금 쓸 수 없습니다', [true, '이번 주 뉴스']]);
});

// L6 · X6
test('re-entering AI Agent reopens the last agent and conversation, even after a reload; a remembered conversation that is gone opens a new one; the back button forgets it', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const old = db.chats.agt_a1[0];
  await page.click('[data-aa-chat="' + old + '"]');
  const at = (agent, sid) => page.waitForFunction(x => { const s = window.AI365_aiAgent.state(); return s.view === 'agent' && s.agent === x[0] && s.session === x[1] && !document.querySelector('.ai365-aa-tx .ai365-aa-load'); }, [agent, sid], W);
  await at('agt_a1', old);
  const leave = async () => { await page.click('#viewAgentPlat [data-ap-back]'); await page.waitForSelector('#viewHome.active'); };
  await leave();
  await enterAi(page);
  await at('agt_a1', old);
  assert.deepEqual([await page.$eval('.ai365-aa-chat.on', b => b.dataset.aaChat), await page.$$eval('.ai365-aa-turn .ai365-ag-msg.user', m => m.map(x => x.textContent))], [old, ['지난주 뉴스 요약해 줘']]);
  await page.reload();
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await enterAi(page);
  await at('agt_a1', old);
  // 기억한 대화가 없어졌으면 그 에이전트의 새 대화로(오류 없이) / a remembered chat that is gone opens a new chat of that agent (no error)
  delete db.sessions[old];
  db.chats.agt_a1 = db.chats.agt_a1.filter(x => x !== old);
  await leave();
  await enterAi(page);
  await at('agt_a1', '');
  assert.deepEqual(await page.evaluate(() => [!!document.querySelector('[data-aa-intro]'), !!document.querySelector('.ai365-aa-tx [role="alert"]')]), [true, false]);
  // ← 목록 = 잊는다 / back to the list forgets it
  await page.click('[data-aa="back"]');
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await leave();
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  assert.equal((await st(page)).view, 'list');
  // 기억한 에이전트가 없어졌으면 알림 없이 목록 / a remembered agent that is gone → the list without a toast
  await openAgent(page, 'agt_x1');
  db.agents = db.agents.filter(a => a.id !== 'agt_x1');
  await leave();
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  assert.deepEqual([(await st(page)).view, await page.$eval('#toast', e => e.textContent).catch(() => '')].map(String), ['list', '']);
});

// E1
test('a numbered list split by bullets keeps counting (2., 3.) instead of restarting at 1; a plain numbered list stays one list', async (t) => {
  const { page, db } = await app(t);
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const sid = await sendText(page, db, '분기 실적을 세 가지로 정리해 줘');
  db.push(sid, 'assistant', { text: '세 가지로 정리했습니다.\n\n1. 매출\n- 3분기 12% 늘어남\n2. 비용\n- 인건비 4% 줄어듦\n3. 이익\n- 흑자 전환\n\n다음 순서:\n\n1. 보고서 초안\n2. 팀장 검토\n3. 게시',
    rid: db.turn[sid].rid });
  db.push(sid, 'summary', { text: '끝', steps: 1, duration_ms: 2100 });
  db.push(sid, 'status', { state: 'idle' });
  await page.waitForSelector('.ai365-aa-turn .ai365-ag-msg.agent ol');
  const ols = await page.$$eval('.ai365-aa-turn .ai365-ag-msg.agent ol', os => os.map(o => [o.getAttribute('start'), o.start, [...o.children].map(li => li.textContent)]));
  assert.deepEqual(ols, [[null, 1, ['매출']], ['2', 2, ['비용']], ['3', 3, ['이익']], [null, 1, ['보고서 초안', '팀장 검토', '게시']]]);
  // 메인 채팅과 같은 렌더러(ai365MnMd) / the same renderer as the main chat (ai365MnMd)
  assert.deepEqual(await page.evaluate(() => [ai365MnMd('5. 다섯\n6. 여섯').match(/<ol[^>]*>/g), ai365MnMd('1. 하나\n2. 둘').match(/<ol[^>]*>/g)]),
    [['<ol class="ai365-mn-ol" start="5">'], ['<ol class="ai365-mn-ol">']]);
  await shot(page, 'fix_numbered_list.png');
});

// L8 · EN
test('English for the fix round: the past group, the band, the first-seen address card and the version buttons use their own words (Roll back, Switch)', async (t) => {
  const { page, db } = await app(t);
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.getElementById('homeInput').placeholder === 'How can I help you?');
  await enterAi(page);
  await page.waitForSelector('[data-aa-card="agt_c1"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-past] h3').textContent, document.querySelector('[data-aa-past] p').textContent,
    document.querySelector('[data-aa-card="agt_c1"] [data-aa-st]').textContent]),
  ['Past conversations', 'Conversations with agents that can no longer be used. They are read-only.', 'No longer available']);
  await page.click('[data-aa-card="agt_c1"]');
  await page.waitForFunction(() => !document.querySelector('[data-aa-band]').hidden, null, W);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-band] b').textContent, document.querySelector('[data-aa-band] .sub').textContent]),
    ['This agent is not available right now', 'Past conversations can still be read.']);
  await page.click('[data-aa="back"]');
  await page.waitForSelector('[data-aa-card="agt_a1"]');
  await openAgent(page, 'agt_a1');
  const sid = await sendText(page, db, 'open it');
  db.push(sid, 'tool_call', { call_id: 'f1', tool: 'fetch_page', args: { url: 'https://n.example.com/' }, label: 'n.example.com', group: 'web' });
  db.push(sid, 'approval', { approval_id: 'apf', call_id: 'f1', tool: 'fetch_page', args: { url: 'https://n.example.com/' }, label: 'n.example.com', reason: 'fetch_url', decision: 'pending' });
  db.push(sid, 'status', { state: 'waiting', step: 1 });
  await page.waitForSelector('[data-aa-appr="apf"] [data-aa-dec]');
  assert.deepEqual(await page.evaluate(() => { const c = document.querySelector('[data-aa-appr="apf"]'); return [c.querySelector('.hd b').textContent, [...c.querySelectorAll('[data-aa-dec]')].map(b => b.textContent)]; }),
    ['The agent wants to open an address it has not seen in this chat', ['Allow', 'Deny']]);
  await page.click('[data-aa="back"]');
  await page.waitForSelector('[data-aa-card="agt_m1"]');
  await openAgent(page, 'agt_m1');
  await page.click('[data-aa="manage"]');
  await page.waitForSelector('[data-aa-drb="1"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-aa-drb="2"]').textContent, document.querySelector('[data-aa-dver="1"] .nt').textContent]), ['Roll back to this version', '(no note)']);
  await page.click('[data-aa-drb="2"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-dconf b').textContent, document.querySelector('[data-aa-m="rollback"]').textContent]), ['Roll back to version 2?', 'Roll back']);
  await page.click('[data-aa-m="rollback"]');
  await page.waitForFunction(() => (document.querySelector('[data-aa-dver="3"] button') || {}).textContent === 'Switch to this version', null, W);
  await page.click('[data-aa-drb="3"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-dconf b').textContent, document.querySelector('[data-aa-m="rollback"]').textContent]), ['Switch to version 3?', 'Switch']);
});
