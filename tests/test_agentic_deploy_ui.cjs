// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test --test-concurrency=1 tests/test_agentic_deploy_ui.cjs
// Agentic 셸의 배포(static/agentic.js, 2026-12-26 계약 5 F · H · I 표시 · J 의 F 몫): 깃발 features.agents 가 없으면 [배포] 없음(옛 서버, 새 주소도
// 부르지 않음) · 실행 중엔 비활성 · local 세션 = POST /bundles → POST /draft → 양식(이름 · 설명 · 버튼 추가 · 삭제 · 위아래 · 도구 · 폴더 필요 여부 ·
// 연결 도구 · 코드 실행은 code_run 이 아니면 비활성 + 안내 · 거른 파일 보기) → [배포] = POST /deploy 본문 → 끝 화면 [AI Agent 에서 보기] ·
// browser 세션 = 폴더가 없으면 오류 줄의 [폴더 열기] → 빈 묶음 뒤 폴더를 훑어 거른 뒤 PUT …/files(진행 · 지시문 먼저 · .env · node_modules ·
// .git · 5MB 초과 · 서버 거절) → [써 보기] = POST /preview → 폴더에 .ai365/agent.json → AI Agent 의 써 보기 대화 → 다시 열면 같은 에이전트로 이어
// 감(고친 양식) · 이미 배포된 폴더 = '지금 n판 · 배포 중' + 탭 [배포 | 버전] + 변경 메모 + 되돌리기(확인) · 내리기 · 다시 올리기 · 서버 오류는
// 대화 상자 안 오류 줄 · EN · 관리 센터 Agentic 카드의 '격리 실행' 상태 한 줄.
// 수정 라운드(2026-12-27): 경고 줄 · [들어가는 파일 보기] · 비밀 파일 · 폴더(대소문자 무시) · agent.json 은 올리지 않음 · 발치 고정 · 판 버튼
// (되돌리기 · 바꾸기 · 메모 없음) · 지운 에이전트의 써 보기 기억 · 읽지 못한 파일 · 끊긴 올리기와 다시 시도 · 요청 중 닫힘 막기 · 고친 양식 닫기 확인 ·
// 깃발 다시 읽기는 한 번만.
// 셸 · AI Agent 는 진짜 HTTP 스텁(127.0.0.1 임의 포트, 스트림은 열린 채)에, 관리 카드는 page.route 스텁에 올린다. File System Access 는 메모리 폴리필.
// 앱 서버 · DB · LLM 없음. 캡처는 AI365_SHOTS 폴더(있을 때만).
// Run with Playwright on NODE_PATH: node --test --test-concurrency=1 tests/test_agentic_deploy_ui.cjs
// Deploy from the Agentic shell (static/agentic.js, the F part of contract 5 F, H, I display and J, 2026-12-26): no [Deploy] without the
// features.agents flag (older server; no new address either); disabled while running; a local session = POST /bundles → POST /draft →
// the form (name, description, add, delete and move buttons, tools, folder requirement, connectors, code run disabled with a note unless
// code_run, the skipped files) → [Deploy] = the POST /deploy body → the done screen's [View in AI Agent]; a browser session = without its
// folder the error line offers [Open folder], then an empty bundle, the walk filtered before PUT …/files (progress, instructions first,
// .env, node_modules, .git, over 5 MB, a server refusal) → [Try it] = POST /preview → .ai365/agent.json in the folder → the trial
// conversation in AI Agent → reopening continues the same agent with the edited form; an already deployed folder = 'Version n · Live',
// the tabs [Deploy | Version], the change note, rollback (confirmed), unpublish and publish again; server errors on the dialog's error
// line; English; and the Admin Center Agentic card's isolated-runtime status line. Fix round (2026-12-27): the warning line, [Show
// included files], secret files and folders (case-insensitive), agent.json never uploaded, the pinned footer, version buttons (roll
// back, switch, no note), a trial memory of a deleted agent, an unreadable file, a dropped upload and its retry, no closing during a
// request, the close confirmation for an edited form, and one flag re-read only. The shell and AI Agent run on a real HTTP stub
// (127.0.0.1, any port; streams stay open), the admin card on a page.route stub; File System Access is an in-memory polyfill. No app
// server, DB or LLM. Screenshots go to AI365_SHOTS when set.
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
const ADMIN_HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>');
const SHOTS = process.env.AI365_SHOTS || '';
const X = n => '<img src=x onerror="window.__xss=' + n + '">';
const W = { timeout: 15000 };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const DESK = 'C:\\Users\\demo\\Desktop';
const FEATURES = { stream: true, retry: true, effort: true, preview: true, rules: true, agents: true, code_run: false };
const T0 = Date.UTC(2026, 11, 26, 1, 0, 0);

// 메모리 File System Access 폴리필(tests/test_agentic_browser_ui.cjs 와 같은 동작) / the in-memory polyfill (as in tests/test_agentic_browser_ui.cjs)
function fsPolyfill(cfg) {
  const err = (name, msg) => new DOMException(msg || name, name);
  window.__fsPerm = 'granted'; window.__fsRead = 'granted'; window.__fsGrant = 'granted';
  window.__fsPickQueue = []; window.__fs = {};
  const dirNode = () => ({ t: 'd', c: {} }), fileNode = d => ({ t: 'f', d: d, m: cfg.t0 });
  // { unreadable: '글' } = 크기는 보이지만 바이트를 읽으면 NotReadableError(그사이 잠기거나 지운 파일) / size is visible, reading the bytes fails (locked or deleted meanwhile)
  window.__fsBuild = function (key, spec, name) {
    const build = s => { const n = dirNode(); Object.keys(s || {}).forEach(k => { const v = s[k]; n.c[k] = typeof v === 'string' ? fileNode(v) : (v && typeof v.unreadable === 'string' ? Object.assign(fileNode(v.unreadable), { bad: true }) : build(v)); }); return n; };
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
    h.getFile = async () => {
      needRead();
      if (node.bad) return { name, size: new TextEncoder().encode(node.d).length, lastModified: node.m, type: '', arrayBuffer: async () => { throw err('NotReadableError', 'The requested file could not be read'); } };
      return new File([node.d], name, { lastModified: node.m });
    };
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
const DRAFT = { name: '사업부 자료 조사', description: '경쟁사 · 시장 · 뉴스를 조사해 보고서 양식으로 정리합니다',
  buttons: [{ label: '경쟁사 조사', prompt: 'A사와 B사를 조사해 줘' }, { label: '시장 동향', prompt: '시장 동향을 요약해 줘' }],
  tools: { web: true, files: true, connectors: ['c_wiki'], code: false }, folder: 'optional', model: '', effort: 'auto' };
const CONNECTORS = [{ id: 'c_wiki', name: '사내 위키 검색', kind: 'read', server_name: '위키', tool: 'search', description: '위키 문서 검색' },
  { id: 'c_mail', name: '메일 보내기', kind: 'action', server_name: '메일', tool: 'send', description: '메일 발송' }];
function sess(o) {
  return Object.assign({ owner: '', kind: 'local', title: '', folder: '', extra_folders: [], model: 'gemini-4-hydrogen', effort: 'auto', perm_mode: 'auto', status: 'idle', context_pct: 0,
    rules: [], steps: 0, last_seq: 0, created: '2026-12-26T09:00:00', updated: '2026-12-26T09:00:00', connectors: [], notify: false, seen_seq: 0, prev_perm: '', hooks_trust: '', compact_seq: 0 }, o);
}
function makeDb(opts) {
  opts = opts || {};
  let clock = 0;
  const db = {
    calls: [], puts: [], started: [], clients: [], n: 0, flags: opts.flags !== false, codeRun: !!opts.codeRun, fail: {}, hold: {}, release: null,
    now: () => { clock += 1; return '2026-12-26T11:' + String(10 + Math.floor(clock / 60)).padStart(2, '0') + ':' + String(clock % 60).padStart(2, '0'); },
    sessions: [
      sess({ id: 'ag_l1', title: '사업부조사', folder: DESK + '\\사업부조사', updated: '2026-12-26T10:50:00' }),
      sess({ id: 'ag_l2', title: '보고서도우미', folder: DESK + '\\보고서도우미', updated: '2026-12-26T10:40:00' }),
      sess({ id: 'ag_b1', kind: 'browser', title: '조사폴더', folder: '조사폴더', updated: '2026-12-26T10:30:00' }),
      sess({ id: 'ag_r1', title: '실행 중', folder: DESK + '\\run', status: 'running', updated: '2026-12-26T10:20:00' }),
    ],
    agents: {
      agt_d1: { id: 'agt_d1', name: '보고서 정리 도우미', description: '주간 보고서 초안', owner_name: '이도윤', mine: true, status: 'published', version: 2, current_version: 2,
        manifest: Object.assign({}, DRAFT, { name: '보고서 정리 도우미', description: '주간 보고서 초안' }),
        versions: [{ n: 2, note: '양식 추가', files: 6, bytes: 20480, created: '2026-12-25T16:20:00' }, { n: 1, note: '', files: 5, bytes: 18000, created: '2026-12-22T09:00:00' }] },
    },
    bundles: {}, agentSessions: {},
  };
  db.sess = sid => db.sessions.find(s => s.id === sid) || db.agentSessions[sid];
  return db;
}
const NO_INSTR = '지시문 파일(.ai365/agent.md)이 없습니다';
const LOCAL_INCLUDED = [{ path: 'README.md', bytes: 1200 }, { path: 'data/2026-11.csv', bytes: 8200 }, { path: 'data/2026-12.csv', bytes: 8100 },
  { path: 'templates/report.md', bytes: 980 }, { path: 'templates/slides.md', bytes: 1500 }, { path: 'tools/check.py', bytes: 500 }];
// 지시문(.ai365/agent.md · AGENTS.md · AI365.md, 대소문자 무시)이 없으면 경고 한 줄(local 은 ag_l1 만) / one warning without instructions (local: ag_l1 only)
function bundleWarn(b) {
  if (b.local) return [];
  return b.files.some(f => ['.ai365/agent.md', 'agents.md', 'ai365.md'].indexOf(f.path.toLowerCase()) >= 0) ? [] : [NO_INSTR];
}
function readRaw(req) { return new Promise(resolve => { const parts = []; req.on('data', c => parts.push(c)); req.on('end', () => resolve(Buffer.concat(parts))); }); }
async function handle(req, res, db) {
  const url = new URL(req.url, db.origin), p = decodeURIComponent(url.pathname), method = req.method, q = Object.fromEntries(url.searchParams);
  const raw = method === 'GET' || method === 'HEAD' ? null : await readRaw(req);
  let body = null;
  if (raw && raw.length && method !== 'PUT') { try { body = JSON.parse(raw.toString('utf8')); } catch (e) { body = null; } }
  const json = (obj, status) => { res.writeHead(status || 200, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
  const js = s => { res.writeHead(200, { 'content-type': 'application/javascript; charset=utf-8' }); res.end(s); };
  if (p.startsWith('/api/')) db.calls.push({ method, path: p, q, body, size: raw ? raw.length : 0 });
  if (p === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (p === '/static/adapter.js') return js(adapter);
  if (p === '/static/agentic.js') return js(agentic);
  if (p === '/static/ai_agent.js') return js(aiAgent);
  if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
  if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
  const f = db.fail[method + ' ' + p];
  if (f) { if (!f.keep) delete db.fail[method + ' ' + p]; return json(f.body, f.status); }
  // hold: 테스트가 db.release() 를 부를 때까지 응답을 미룬다 / hold the answer until the test calls db.release()
  if (db.hold[method + ' ' + p]) { delete db.hold[method + ' ' + p]; await new Promise(r => { db.release = r; }); }
  // ── /api/agentic ──
  if (p === '/api/agentic/settings') return json(Object.assign({ settings: { allowed_folders: [DESK], default_perm: 'auto', default_model: 'gemini-4-hydrogen', deny_commands: [], notify_default: false,
    commands: [], skills: [], hooks: [], budgets: { max_steps: 200 } }, host: 'DEMO-PC' }, db.flags ? { features: Object.assign({}, FEATURES, { code_run: db.codeRun }) } : { features: { stream: true, retry: true, effort: true, preview: true, rules: true } }));
  if (p === '/api/agentic/models') return json({ models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen', efforts: ['low', 'medium', 'high'] }] });
  if (p === '/api/agentic/connectors') return json({ connectors: CONNECTORS });
  if (p === '/api/agentic/sessions' && method === 'GET') return json({ sessions: db.sessions.map(s => ({ id: s.id, kind: s.kind, title: s.title, folder: s.folder, model: s.model, perm_mode: s.perm_mode,
    status: s.status, updated: s.updated, created: s.created, steps: 0, notify: false, seen_seq: 0, last_seq: 0 })) });
  const sm = /^\/api\/agentic\/sessions\/([^/]+)(\/.*)?$/.exec(p);
  if (sm) {
    const s = db.sess(sm[1]), tail = sm[2] || '';
    if (!s) return json({ detail: '세션이 없습니다' }, 404);
    if (!tail && method === 'GET') return json({ session: s, git: { repo: false } });
    if (tail === '/events') return json({ events: [], last_seq: 0 });
    if (tail === '/stream') { res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8' }); res.write(': open\n\n'); db.clients.push(res); req.on('close', () => { db.clients = db.clients.filter(x => x !== res); }); return; }
    if (tail === '/files') return s.kind === 'browser' ? json({ detail: '브라우저가 직접 읽습니다' }, 409) : json({ kind: 'dir', path: s.folder, entries: [{ name: 'AGENTS.md', type: 'file', size: 120 }] });
    if (tail === '/tasks') return json({ tasks: [] });
    if (tail === '/changes') return json({ repo: false, branch: null, files: [], added: 0, removed: 0, count: 0, truncated: false, last_checkpoint: null });
    if (tail === '/outputs') return json({ outputs: [] });
    if (tail === '/checkpoints') return json({ checkpoints: [] });
    if (tail === '/tool-requests') return json({ requests: [] });
    if (tail === '/seen') return json({ session: s });
    if (tail === '/commands') return json({ commands: [] });
    return json({ detail: 'no route' }, 404);
  }
  // ── /api/agents ──
  if (p === '/api/agents' && method === 'GET') {
    if (!db.flags) return json({ detail: 'Not Found' }, 404);
    return json({ agents: Object.values(db.agents).map(a => ({ id: a.id, name: a.name, description: a.description, owner_name: a.owner_name, mine: a.mine, status: a.status, version: a.version,
      updated: '2026-12-26T10:00:00', buttons: 2, folder: 'optional', tools: { web: true, files: true, connectors: 1, code: false } })), features: { agents: true, code_run: db.codeRun } });
  }
  if (p === '/api/agents/bundles' && method === 'POST') {
    const s = db.sess(body.session_id), id = 'bnd_' + (++db.n);
    if (!s) return json({ detail: '세션이 없습니다' }, 404);
    db.bundles[id] = { sid: s.id, files: [], local: s.kind !== 'browser' };
    if (s.kind === 'browser') return json({ bundle_id: id, files: 0, bytes: 0, skipped: [], included: [], linked_agent: null });
    const linked = s.id === 'ag_l2' ? { id: 'agt_d1', name: db.agents.agt_d1.name, status: db.agents.agt_d1.status, current_version: db.agents.agt_d1.version } : null;
    // local: 서버가 센 들어간 파일(경로순) · 통일된 거른 이유 · 지시문이 없으면 경고(계약 5 덧붙임 X1 · X2) / the server's included files, unified reasons and the no-instructions warning (addendum X1, X2)
    db.bundles[id].files = LOCAL_INCLUDED.slice();
    return json({ bundle_id: id, files: 6, bytes: 20480, skipped: [{ path: '.env', reason: '비밀 파일은 넣지 않습니다' }, { path: 'node_modules/', reason: '제외 폴더 ' + X(1) }],
      included: LOCAL_INCLUDED, warnings: s.id === 'ag_l1' ? [NO_INSTR] : [], linked_agent: linked });
  }
  const bg = /^\/api\/agents\/bundles\/([^/]+)$/.exec(p);
  if (bg && method === 'GET') {
    const b = db.bundles[bg[1]];
    if (!b) return json({ detail: '묶음이 없습니다' }, 404);
    const inc = b.files.slice().sort((x, y) => (x.path < y.path ? -1 : 1));
    return json({ bundle_id: bg[1], files: inc.length, bytes: inc.reduce((s, x) => s + x.bytes, 0), included: inc, skipped: [], warnings: bundleWarn(b) });
  }
  const bf = /^\/api\/agents\/bundles\/([^/]+)\/files$/.exec(p);
  if (bf && method === 'PUT') {
    // 네트워크 끊김 흉내(브라우저가 PUT 을 한 번 더 보내도 끊기게 테스트가 풀 때까지 둔다) / a dropped connection (kept until the test clears
    // it, since the browser may resend an idempotent PUT once)
    db.started.push({ bundle: bf[1], path: q.path });   // 받기 시작한 PUT(끝나기 전) / PUTs as they arrive (before they finish)
    if (db.netFail && q.path === db.netFail) { req.socket.destroy(); return; }
    if (db.putDelay) await sleep(db.putDelay);   // 진행 표시를 보려고 늦춘다 / slowed to watch the progress
    db.puts.push({ bundle: bf[1], path: q.path, size: raw.length, text: raw.length < 2000 ? raw.toString('utf8') : '' });
    if (q.path === 'blocked.txt') return json({ detail: '이 파일은 묶음에 넣을 수 없습니다' }, 422);
    if (db.bundles[bf[1]]) db.bundles[bf[1]].files.push({ path: q.path, bytes: raw.length });
    return json({ ok: true, bytes: raw.length });
  }
  if (p === '/api/agents/draft' && method === 'POST') {
    if (body.agent_id && !db.agents[body.agent_id]) return json({ detail: '에이전트가 없습니다' }, 404);   // 실서버: 지운 에이전트 = 404 / the real server: a deleted agent is 404
    const a = body.agent_id && db.agents[body.agent_id], b = db.bundles[body.bundle_id];
    const warnings = b ? bundleWarn(b) : [];
    return json(a ? { manifest: a.manifest, note: '파일 2개 변경', warnings } : { manifest: DRAFT, note: '', warnings });
  }
  if ((p === '/api/agents/preview' || p === '/api/agents/deploy') && method === 'POST') {
    let a = body.agent_id && db.agents[body.agent_id];
    if (!a) { const id = 'agt_' + String(++db.n).padStart(10, '0'); a = db.agents[id] = { id, owner_name: '나', mine: true, status: 'draft', version: 0, current_version: 0, versions: [] }; }
    a.name = body.manifest.name; a.description = body.manifest.description; a.manifest = body.manifest;
    if (p === '/api/agents/preview') {
      const sid = 'ag_p' + (++db.n);
      db.agentSessions[sid] = { id: sid, kind: 'agent', title: a.name, folder: '', status: 'idle', last_seq: 0, created: db.now(), updated: db.now(),
        agent: { id: a.id, name: a.name, version: 0, status: a.status, preview: true, folder: body.manifest.folder, buttons: body.manifest.buttons, tools: body.manifest.tools } };
      return json({ agent: { id: a.id, name: a.name, status: a.status, current_version: a.version, version: a.version, mine: true }, session: db.agentSessions[sid] });
    }
    a.version = (a.versions.length ? Math.max(...a.versions.map(v => v.n)) : 0) + 1; a.current_version = a.version; a.status = 'published';
    a.versions.unshift({ n: a.version, note: body.note || '', files: 6, bytes: 20480, created: db.now() });
    return json({ agent: { id: a.id, name: a.name, status: a.status, current_version: a.version, version: a.version, mine: true } });
  }
  const am = /^\/api\/agents\/([^/]+)(\/.*)?$/.exec(p);
  if (am) {
    const a = db.agents[am[1]], tail = am[2] || '';
    if (!a) return json({ detail: '에이전트가 없습니다' }, 404);
    const card = () => ({ id: a.id, name: a.name, description: a.description || '', owner_name: a.owner_name, mine: a.mine, status: a.status, version: a.version, updated: '2026-12-26T10:00:00',
      buttons: (a.manifest && a.manifest.buttons || []).length, folder: (a.manifest && a.manifest.folder) || 'none', tools: { web: true, files: true, connectors: 0, code: false } });
    if (!tail && method === 'GET') return json({ agent: Object.assign(card(), { manifest: a.manifest }), versions: a.versions.map(v => Object.assign({}, v, { current: v.n === a.version })) });
    if (tail === '/rollback' && method === 'POST') { a.version = Number(body.n); a.current_version = a.version; return json({ agent: card() }); }
    if (tail === '/status' && method === 'POST') { a.status = body.status; return json({ agent: card() }); }
    if (tail === '/chats' && method === 'GET') return json({ sessions: Object.values(db.agentSessions).filter(s => s.agent.id === a.id).map(s => ({ id: s.id, title: s.title, status: s.status, updated: s.updated, created: s.created, preview: s.agent.preview })) });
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
  db.dialogs = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => { db.dialogs.push(d.message()); (db.acceptDialogs ? d.accept() : d.dismiss()).catch(() => {}); });
  t.after(async () => {
    await page.close();
    db.clients.forEach(r => { try { r.end(); } catch (e) { /* 이미 닫힘 / already closed */ } });
    server.closeAllConnections();
    await new Promise(r => server.close(r));
    assert.deepEqual(errors, []);
  });
  await page.addInitScript(fsPolyfill, { t0: T0 });
  await page.route(u => u.origin !== db.origin, route => route.abort());
  await page.goto(db.origin + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await page.evaluate(id => localStorage.setItem('ai365_ag_last', id), opts.last || 'ag_l1');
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
  await page.waitForFunction(() => !!document.querySelector('.ai365-ag-tx .ai365-ag-status'));
}
async function waitFor(fn, ms) {
  const t0 = Date.now();
  while (Date.now() - t0 < (ms || 15000)) { if (await fn()) return; await sleep(30); }
  throw new Error('timed out waiting');
}
const callsTo = (db, method, re) => db.calls.filter(c => c.method === method && re.test(c.path));
const shot = async (page, name) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => { document.scrollingElement.scrollTop = 0; });
  await page.waitForTimeout(250);
  await page.screenshot({ path: path.join(SHOTS, name) });
};
const form = page => page.evaluate(() => {
  const d = document.querySelector('[data-ag-ov="deploy"]');
  const val = s => (d.querySelector(s) || {}).value;
  return { name: val('[data-ag-df="name"]'), desc: val('[data-ag-df="description"]'),
    buttons: [...d.querySelectorAll('[data-ag-brow]')].map(r => [r.querySelector('[data-ag-df="label"]').value, r.querySelector('[data-ag-df="prompt"]').value]),
    web: d.querySelector('[data-ag-dt="web"]').checked, files: d.querySelector('[data-ag-dt="files"]').checked,
    folder: (d.querySelector('[data-ag-dfold]:checked') || {}).value, folderOff: d.querySelector('[data-ag-dfold]').disabled,
    conns: [...d.querySelectorAll('[data-ag-dconn]')].map(c => [c.dataset.agDconn, c.checked]),
    code: [d.querySelector('[data-ag-dt="code"]').checked, d.querySelector('[data-ag-dt="code"]').disabled, d.querySelector('[data-ag-dt="code"]').closest('label').querySelector('.mu').textContent],
    note: val('[data-ag-df="note"]') === undefined ? null : val('[data-ag-df="note"]') };
});
const dlgErr = page => page.$eval('[data-ag-ov="deploy"] .ai365-ag-derr', e => e.hidden ? '' : e.textContent);

/* ── 깃발 / flags ── */
test('[Deploy] shows only with features.agents and an open session, is disabled while running, and an older server never calls /api/agents', async (t) => {
  const old = await app(t, { flags: false });
  await enter(old.page, 'ag_l1');
  // 표시: 세션을 다 읽고 스트림까지 붙었다(머리줄은 그 전에 그려진다) / marker: the session loaded and its stream attached (the header is drawn before)
  await waitFor(() => old.db.clients.length > 0);
  assert.deepEqual([await old.page.$('[data-ag="deploy"]'), old.db.calls.filter(c => c.path.indexOf('/api/agents') === 0).length], [null, 0]);
  await shot(old.page, 'agentic_9b_old_server_no_deploy.png');
  const { page } = await app(t);
  await enter(page, 'ag_l1');
  await page.waitForSelector('.ai365-ag-hr [data-ag="deploy"]');
  assert.deepEqual(await page.$eval('[data-ag="deploy"]', b => [b.textContent, b.disabled, b.title, b.parentElement.firstElementChild === b]), ['배포', false, '이 폴더를 에이전트로 배포합니다', true]);
  await openSess(page, 'ag_r1');   // 실행 중 / running
  await page.waitForFunction(() => document.querySelector('[data-ag="deploy"]').disabled === true, null, W);
});

/* ── local 세션: 양식 · 배포 · 끝 화면 / a local session: form, deploy, done ── */
test('a local session packs on the server, fills the form from the draft, edits buttons and tools, deploys the edited manifest and offers [View in AI Agent]', async (t) => {
  const { page, db } = await app(t);
  await enter(page, 'ag_l1');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/bundles$/).map(c => c.body), [{ acting_user_id: '', session_id: 'ag_l1' }]);
  assert.deepEqual(callsTo(db, 'POST', /^\/api\/agents\/draft$/).map(c => c.body), [{ acting_user_id: '', bundle_id: 'bnd_1' }]);
  assert.deepEqual(await form(page), { name: DRAFT.name, desc: DRAFT.description, buttons: DRAFT.buttons.map(b => [b.label, b.prompt]), web: true, files: true, folder: 'optional', folderOff: false,
    conns: [['c_wiki', true], ['c_mail', false]], code: [false, true, '서버에 격리 실행 환경이 없습니다'], note: null });
  assert.deepEqual(await page.evaluate(() => {
    const d = document.querySelector('[data-ag-ov="deploy"] .ai365-ag-dlg');
    return { role: d.getAttribute('role'), title: d.querySelector('h3').textContent, sum: d.querySelector('[data-ag-dsum]').textContent, tabs: !!d.querySelector('[data-ag-dtab]'),
      acts: [...d.querySelectorAll('.ai365-ag-dep > .acts button')].map(b => b.dataset.agDlg || b.dataset.ag),
      warn: [...d.querySelectorAll('[data-ag-dwarn]')].map(w => [w.textContent, w.getAttribute('role')]),
      warnFirst: d.querySelector('[data-ag-dwarn]').compareDocumentPosition(d.querySelector('[data-ag-dsum]')) === Node.DOCUMENT_POSITION_FOLLOWING };
  }), { role: 'dialog', title: '에이전트 배포', sum: '파일 6개 · 20 KB들어가는 파일 보기거른 파일 2개거른 파일 보기', tabs: false, acts: ['cancel', 'deploy-try', 'deploy-go'],
    warn: [['지시문 파일(.ai365/agent.md)이 없습니다', 'status']], warnFirst: true });   // 경고는 양식 위, 배포는 막지 않는다(X1) / the warning sits above the form and blocks nothing (X1)
  await page.click('[data-ag="dep-skip"]');
  assert.deepEqual(await page.$$eval('[data-ag-dskip] .r', rs => rs.map(r => [r.querySelector('.p').textContent, r.querySelector('.w').textContent])),
    [['.env', '비밀 파일은 넣지 않습니다'], ['node_modules/', '제외 폴더 ' + X(1)]]);
  // [들어가는 파일 보기] = 서버가 센 경로 · 크기(X2) / [Show included files] = the server's paths and sizes (X2)
  await page.click('[data-ag="dep-inc"]');
  assert.deepEqual(await page.$$eval('[data-ag-dinc] .r', rs => rs.map(r => r.querySelector('.p').textContent + ' ' + r.querySelector('.w').textContent)),
    ['README.md 1.2 KB', 'data/2026-11.csv 8 KB', 'data/2026-12.csv 7.9 KB', 'templates/report.md 980 B', 'templates/slides.md 1.5 KB', 'tools/check.py 500 B']);
  assert.equal(await page.evaluate(() => [document.querySelector('[data-ag="dep-inc"]').textContent, document.activeElement.dataset.ag].join('|')), '들어가는 파일 접기|dep-inc');
  assert.equal(await page.evaluate(() => window.__xss || 0), 0);
  // 본문이 길어도 발치(버튼 줄)는 대화 상자 아래에 붙어 보인다(E3) / however long the body, the footer stays visible at the dialog's bottom (E3)
  const foot = () => page.evaluate(() => {
    const box = document.querySelector('[data-ag-ov="deploy"] .ai365-ag-dlg'), sc = box.querySelector('.ai365-ag-dscroll'), acts = box.querySelector('.ai365-ag-dep > .acts');
    const b = box.getBoundingClientRect(), a = acts.getBoundingClientRect(), s = sc.getBoundingClientRect();
    return { long: sc.scrollHeight > sc.clientHeight + 20, inside: a.top >= s.bottom - 1 && a.bottom <= b.bottom + 1 && a.bottom <= window.innerHeight, scroll: getComputedStyle(sc).overflowY };
  });
  assert.deepEqual(await foot(), { long: true, inside: true, scroll: 'auto' });
  await shot(page, 'agentic_6_deploy_form.png');
  await shot(page, 'fix_deploy_form_included.png');
  await page.$eval('[data-ag-ov="deploy"] .ai365-ag-dscroll', e => { e.scrollTop = e.scrollHeight; });
  assert.deepEqual(await foot(), { long: true, inside: true, scroll: 'auto' });
  await page.$eval('[data-ag-ov="deploy"] .ai365-ag-dscroll', e => { e.scrollTop = 0; });
  await page.click('[data-ag="dep-inc"]');
  // 고치기: 이름 · 버튼 추가(빈 칸은 막힘) · 위로 · 삭제 · 웹 끄기 · 폴더 꼭 필요 · 메일 연결 / edit: name, add a button (blank refused), move up, delete, web off, folder required, mail
  await page.fill('[data-ag-df="name"]', '사업부 조사 에이전트');
  await page.click('[data-ag="dep-badd"]');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.agDf + ':' + document.activeElement.dataset.i), 'label:2');
  await page.click('[data-ag="deploy-go"]');
  assert.deepEqual([await dlgErr(page), await page.evaluate(() => document.activeElement.dataset.agDf), callsTo(db, 'POST', /deploy$/).length], ['버튼 이름과 요청을 모두 적어 주세요', 'label', 0]);
  await page.fill('[data-ag-df="label"][data-i="2"]', '뉴스 요약');
  await page.fill('[data-ag-df="prompt"][data-i="2"]', '이번 주 <뉴스> & 소식을 요약해 줘');
  await page.click('[data-ag-bmv="up"][data-i="2"]');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.agBmv + ':' + document.activeElement.dataset.i), 'up:1');   // 초점이 옮긴 줄을 따른다 / focus follows the moved row
  await page.click('[data-ag-bdel="0"]');
  await page.uncheck('[data-ag-dt="web"]');
  await page.check('input[name="ai365AgDepFolder"][value="required"]');
  await page.check('[data-ag-dconn="c_mail"]');
  await page.uncheck('[data-ag-dt="files"]');   // 내 폴더를 끄면 폴더는 '필요 없음' 고정 / without files the folder is fixed to none
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-dfold]:checked').value, document.querySelector('[data-ag-dfold]').disabled]), ['none', true]);
  await page.check('[data-ag-dt="files"]');
  await page.check('input[name="ai365AgDepFolder"][value="required"]');
  await page.click('[data-ag="deploy-go"]');
  await page.waitForSelector('[data-ag="dep-view"]');
  const sent = callsTo(db, 'POST', /^\/api\/agents\/deploy$/)[0].body;
  assert.deepEqual(sent, { acting_user_id: '', bundle_id: 'bnd_1', manifest: { name: '사업부 조사 에이전트', description: DRAFT.description,
    buttons: [{ label: '뉴스 요약', prompt: '이번 주 <뉴스> & 소식을 요약해 줘' }, { label: '시장 동향', prompt: '시장 동향을 요약해 줘' }],
    tools: { web: false, files: true, connectors: ['c_wiki', 'c_mail'], code: false }, folder: 'required', model: '', effort: 'auto' } });
  assert.deepEqual(await page.evaluate(() => [document.getElementById('toast').textContent, document.querySelector('.ai365-ag-ddone').textContent, document.activeElement.dataset.ag]),
    ['배포했습니다', "'사업부 조사 에이전트' 1판을 배포했습니다. 이제 AI Agent 에서 모두가 쓸 수 있습니다.", 'dep-view']);
  await page.click('[data-ag="dep-view"]');
  await page.waitForSelector('#viewAgentPlat.active .ai365-aa-head .nm');
  assert.equal(await page.$eval('.ai365-aa-head .nm', e => e.textContent), '사업부 조사 에이전트');
  assert.equal(await page.$('[data-ag-ov="deploy"]'), null);
});

/* ── browser 세션: 폴더 · 올리기 · 써 보기 · 다시 열기 / a browser session: folder, upload, trial, reopen ── */
test('a browser session needs its folder first, uploads the filtered files with progress, writes .ai365/agent.json on [Try it] and continues the same agent with the edited form', async (t) => {
  const { page, db } = await app(t, { last: 'ag_b1' });
  // 비밀 파일 · 폴더(X2: 대소문자 무시) · 지시문 · .ai365 / secret files and folders (X2, case-insensitive), instructions and .ai365
  await page.evaluate(() => window.__fsBuild('조사폴더', {
    'AGENTS.md': '# 사업부 자료 조사\n경쟁사를 조사해 양식으로 정리한다\n', '.env': 'SECRET=1', '.env.local': 'SECRET=2', 'blocked.txt': '거절될 파일',
    'id_rsa': 'KEY', 'Server.PEM': 'PEM', 'Credentials.json': '{}', '.npmrc': 'token', 'vault.kdbx': 'db',
    templates: { 'report.md': '# 보고서 양식\n' }, '.git': { config: '[core]' }, Node_Modules: { dep: { 'index.js': '//' } }, data: { 'big.bin': 'x'.repeat(5 * 1024 * 1024 + 10) },
    '.SSH': { 'known_hosts': 'h' }, '.aws': { credentials: 'c' }, cfg: { '.ENV': { 'x.txt': 'x' } },
    '.ai365': { skills: { 'search': { 'SKILL.md': '# 검색 절차\n' } } },
  }));
  await enter(page, 'ag_b1');
  await page.waitForSelector('.ai365-ag-fsbar[data-state="nohandle"]');
  await page.click('[data-ag="deploy"]');
  // 이 브라우저에 폴더가 없다 → 오류 줄 + [폴더 열기](제스처 안 선택 창) / no folder here → the error line and [Open folder] (the picker in the gesture)
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-fs"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-ov="deploy"] .ai365-ag-derr').textContent, document.querySelector('[data-ag="dep-fs"]').textContent]),
    ["이 세션의 폴더 '조사폴더' 을(를) 이 브라우저에서 다시 열어 주세요", '폴더 열기']);
  assert.equal(callsTo(db, 'POST', /bundles$/).length, 0);
  await page.evaluate(() => window.__fsPickQueue.push('조사폴더'));
  db.putDelay = 400;
  await page.click('[data-ag="dep-fs"]');
  // 올리는 동안 '파일 n / 4' 와 막대 / 'Files n / 4' and the bar while uploading
  await page.waitForFunction(() => { const p = document.querySelector('[data-ag-dprog]'); return p && /^파일 \d \/ 4$/.test(p.querySelector('.tx').textContent) && !!p.querySelector('[role="progressbar"]'); }, null, W);
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  db.putDelay = 0;
  // 4개씩 동시에 올리므로 도착 순서는 정해지지 않는다(상한에 걸릴 때 빠지는 순서만 지시문 · .ai365 먼저) / four go up at once, so the arrival
  // order is not fixed (only the order that decides what falls past the caps puts instructions and .ai365 first)
  assert.deepEqual(db.puts.map(x => x.path).sort(), ['.ai365/skills/search/SKILL.md', 'AGENTS.md', 'blocked.txt', 'templates/report.md']);
  assert.equal(db.puts.find(x => x.path === 'AGENTS.md').text, '# 사업부 자료 조사\n경쟁사를 조사해 양식으로 정리한다\n');
  assert.deepEqual(callsTo(db, 'PUT', /\/files$/).map(c => c.q.acting_user_id), ['', '', '', '']);
  // 비밀 파일은 서버로 보내지 않는다 / secrets never leave the PC
  assert.ok(db.puts.every(x => !/\.env|node_modules|\.git\/|big\.bin|id_rsa|\.pem|credentials|\.npmrc|\.kdbx|\.ssh|\.aws/i.test(x.path)));
  // 올린 뒤 서버가 센 목록을 한 번 받는다(X2) / after the upload the server's list is read once (X2)
  assert.deepEqual(callsTo(db, 'GET', /^\/api\/agents\/bundles\/bnd_1$/).map(c => c.q.acting_user_id), ['']);
  await page.click('[data-ag="dep-skip"]');
  assert.deepEqual(await page.$$eval('[data-ag-dskip] .r', rs => rs.map(r => r.querySelector('.p').textContent + ' = ' + r.querySelector('.w').textContent)).then(x => x.sort()),
    ['.env = 비밀 파일은 넣지 않습니다', '.env.local = 비밀 파일은 넣지 않습니다', '.git/ = 제외 폴더', 'blocked.txt = 이 파일은 묶음에 넣을 수 없습니다', 'data/big.bin = 5MB 초과',
      'Node_Modules/ = 제외 폴더', 'id_rsa = 비밀 파일은 넣지 않습니다', 'Server.PEM = 비밀 파일은 넣지 않습니다', 'Credentials.json = 비밀 파일은 넣지 않습니다',
      '.npmrc = 비밀 파일은 넣지 않습니다', 'vault.kdbx = 비밀 파일은 넣지 않습니다', '.SSH/ = 비밀 파일은 넣지 않습니다', '.aws/ = 비밀 파일은 넣지 않습니다',
      'cfg/.ENV/ = 비밀 파일은 넣지 않습니다'].sort());
  assert.equal(await page.$eval('[data-ag-dsum] span', e => e.textContent), '파일 3개 · ' + (await page.evaluate(() => {
    const n = ['# 사업부 자료 조사\n경쟁사를 조사해 양식으로 정리한다\n', '# 검색 절차\n', '# 보고서 양식\n'].reduce((s, t) => s + new TextEncoder().encode(t).length, 0);
    return n < 1024 ? n + ' B' : (Math.round(n / 102.4) / 10) + ' KB';
  })));
  await page.click('[data-ag="dep-inc"]');
  assert.deepEqual(await page.$$eval('[data-ag-dinc] .p', ps => ps.map(p => p.textContent)), ['.ai365/skills/search/SKILL.md', 'AGENTS.md', 'templates/report.md']);
  assert.equal(await page.$('[data-ag-dwarn]'), null);   // AGENTS.md 가 있어 경고 없음 / AGENTS.md is there, so no warning
  await page.fill('[data-ag-df="name"]', '조사 에이전트(고침)');
  await page.click('[data-ag="deploy-try"]');
  await page.waitForSelector('#viewAgentPlat.active [data-aa-ver="try"]');
  const prev = callsTo(db, 'POST', /preview$/)[0].body;
  assert.deepEqual([prev.bundle_id, prev.manifest.name, 'agent_id' in prev], ['bnd_1', '조사 에이전트(고침)', false]);
  const aid = Object.keys(db.agents).find(k => k !== 'agt_d1');
  assert.deepEqual(JSON.parse(await page.evaluate(() => window.__fsGet('조사폴더/.ai365/agent.json'))), { id: aid });
  assert.deepEqual(await page.evaluate(() => { const s = window.AI365_aiAgent.state(); return [s.agent, s.preview, s.session.indexOf('ag_p') === 0]; }), [aid, true, true]);
  // 돌아와 다시 열면 agent.json 으로 같은 에이전트 → 고친 양식이 그대로 / back again: agent.json links the same agent and the edited form stays
  await page.click('#viewAgentPlat [data-ap-back]');
  await enter(page, 'ag_b1');
  await page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-df="name"]').value, document.querySelector('[data-ag-dstat]').textContent, !!document.querySelector('[data-ag-dtab]')]),
    ['조사 에이전트(고침)', '아직 배포 전', true]);
  assert.equal(callsTo(db, 'POST', /draft$/).pop().body.agent_id, aid);
  // 연결 표식 .ai365/agent.json 은 묶음에 넣지 않는다(X2) / the link marker .ai365/agent.json never goes into the bundle (X2)
  const second = callsTo(db, 'POST', /^\/api\/agents\/bundles$/).length;   // 두 번째 묶음도 올렸다(표시) / the second bundle went up too (marker)
  assert.deepEqual([second, db.puts.filter(x => x.path === 'AGENTS.md').length, db.puts.some(x => /agent\.json$/i.test(x.path))], [2, 2, false]);
  await page.click('[data-ag="deploy-go"]');
  await page.waitForSelector('[data-ag="dep-view"]');
  assert.equal(callsTo(db, 'POST', /deploy$/)[0].body.agent_id, aid);
  // 배포하면 써 보기 기억을 지운다 → 다시 열면 서버의 양식(다른 데서 바뀐 이름)이 보인다(L4)
  // Deploying clears the trial memory → reopening shows the server's form (a name changed elsewhere) (L4)
  await page.click('[data-ag-dlg="cancel"]');
  db.agents[aid].manifest = Object.assign({}, db.agents[aid].manifest, { name: '서버에서 바뀐 이름' });
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-df="name"]').value, document.querySelector('[data-ag-dstat]').textContent]), ['서버에서 바뀐 이름', '지금 1판 · 배포 중']);
});

/* ── 이미 배포된 폴더: 탭 · 버전 · 되돌리기 · 내리기 / an already deployed folder: tabs, versions, rollback, unpublish ── */
test('an already deployed folder shows its version and state, a change note, and a versions tab with confirmed rollback, unpublish and publish again', async (t) => {
  const { page, db } = await app(t, { last: 'ag_l2' });
  await enter(page, 'ag_l2');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(await page.evaluate(() => {
    const d = document.querySelector('[data-ag-ov="deploy"]');
    return { linked: [d.querySelector('[data-ag-dlinked] .nm').textContent, d.querySelector('[data-ag-dstat]').textContent], tabs: [...d.querySelectorAll('[data-ag-dtab]')].map(b => [b.textContent, b.getAttribute('aria-selected')]),
      note: d.querySelector('[data-ag-df="note"]').value, name: d.querySelector('[data-ag-df="name"]').value };
  }), { linked: ['보고서 정리 도우미', '지금 2판 · 배포 중'], tabs: [['배포', 'true'], ['버전', 'false']], note: '파일 2개 변경', name: '보고서 정리 도우미' });
  assert.equal(callsTo(db, 'POST', /draft$/)[0].body.agent_id, 'agt_d1');
  await page.click('[data-ag-dtab="versions"]');
  await page.waitForSelector('[data-ag-dver="1"]');
  // 옛 판 = [이 판으로 되돌리기], 메모가 빈 판 = '(메모 없음)'(E4) / an older version = [Roll back to this version], an empty note = '(no note)' (E4)
  assert.deepEqual(await page.$$eval('.ai365-ag-dver', rs => rs.map(r => [r.querySelector('.n').textContent, r.querySelector('.tm').textContent, r.querySelector('.nt').textContent, r.querySelector('button') ? r.querySelector('button').textContent : 'cur'])),
    [['2판', '2026-12-25 16:20', '양식 추가', 'cur'], ['1판', '2026-12-22 09:00', '(메모 없음)', '이 판으로 되돌리기']]);
  await shot(page, 'agentic_7_versions.png');
  await page.click('[data-ag-drb="1"]');
  assert.deepEqual([await page.$eval('.ai365-ag-dconf b', e => e.textContent), await page.$eval('[data-ag="dep-cyes"]', b => b.textContent), await page.evaluate(() => document.activeElement.dataset.ag),
    callsTo(db, 'POST', /rollback$/).length], ['1판으로 되돌릴까요?', '되돌리기', 'dep-cyes', 0]);
  await page.click('[data-ag="dep-cyes"]');
  await page.waitForFunction(() => (document.querySelector('[data-ag-dstat]') || {}).textContent === '지금 1판 · 배포 중' && !!document.querySelector('[data-ag-dver="2"] button'), null, W);
  assert.deepEqual(callsTo(db, 'POST', /rollback$/).map(c => c.body), [{ acting_user_id: '', n: 1 }]);
  // 지금보다 새 판 = [이 판으로 바꾸기], 확인 = '바꾸기'(E4) / a version newer than the current one = [Switch to this version], confirmed with 'Switch' (E4)
  assert.equal(await page.$eval('[data-ag-dver="2"] button', b => b.textContent), '이 판으로 바꾸기');
  await page.click('[data-ag-drb="2"]');
  assert.deepEqual([await page.$eval('.ai365-ag-dconf b', e => e.textContent), await page.$eval('[data-ag="dep-cyes"]', b => b.textContent)], ['2판으로 바꿀까요?', '바꾸기']);
  await page.click('[data-ag="dep-cno"]');
  await page.click('[data-ag="dep-unpub"]');
  await page.waitForFunction(() => (document.querySelector('[data-ag-dstat]') || {}).textContent === '지금 1판 · 내림', null, W);
  await page.click('[data-ag="dep-pub"]');
  await page.waitForFunction(() => (document.querySelector('[data-ag-dstat]') || {}).textContent === '지금 1판 · 배포 중', null, W);
  assert.deepEqual(callsTo(db, 'POST', /\/status$/).map(c => c.body.status), ['unpublished', 'published']);
  await page.click('[data-ag-dtab="deploy"]');
  assert.equal(await page.$eval('[data-ag-df="note"]', e => e.value), '파일 2개 변경');   // 탭을 오가도 양식은 그대로 / the form survives the tab switch
  await page.keyboard.press('Escape');
  assert.deepEqual([await page.$('[data-ag-ov="deploy"]'), await page.evaluate(() => document.activeElement.dataset.ag)], [null, 'deploy']);   // Esc 로 닫고 초점은 [배포] / Esc closes, focus on [Deploy]
});

/* ── 서버 오류 · 코드 실행 · EN / server errors, code run and English ── */
test('server errors land on the dialog error line with [Retry]; with code_run the code checkbox is usable; English labels', async (t) => {
  const { page, db } = await app(t, { codeRun: true });
  db.fail['POST /api/agents/bundles'] = { status: 403, body: { detail: '원격에서는 서버 폴더 묶음을 만들 수 없습니다' } };
  await enter(page, 'ag_l1');
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.querySelector('[data-ag="deploy"]').textContent === 'Deploy', null, W);
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-retry"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-ov="deploy"] h3').textContent, document.querySelector('[data-ag-ov="deploy"] .ai365-ag-derr').textContent,
    document.querySelector('[data-ag="dep-retry"]').textContent]), ['Deploy agent', '원격에서는 서버 폴더 묶음을 만들 수 없습니다', 'Retry']);
  await page.click('[data-ag="dep-retry"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual(await page.evaluate(() => {
    const d = document.querySelector('[data-ag-ov="deploy"]'), code = d.querySelector('[data-ag-dt="code"]');
    return [code.disabled, code.closest('label').querySelector('.mu').textContent, d.querySelector('.ai365-ag-dtools legend').textContent, [...d.querySelectorAll('.ai365-ag-seg span')].map(s => s.textContent),
      d.querySelector('[data-ag="deploy-try"]').textContent, d.querySelector('[data-ag="dep-badd"]').textContent];
  }), [false, 'Runs code in an isolated runtime', 'Tools', ['Not needed', 'Optional', 'Required'], 'Try it', 'Add button']);
  db.fail['POST /api/agents/deploy'] = { status: 422, body: { detail: 'name 은 1~40자여야 합니다' } };
  await page.click('[data-ag="deploy-go"]');
  await page.waitForFunction(() => { const e = document.querySelector('[data-ag-ov="deploy"] .ai365-ag-derr'); return e && !e.hidden && e.textContent === 'name 은 1~40자여야 합니다'; }, null, W);
  assert.equal(await page.$eval('[data-ag="deploy-go"]', b => b.disabled), false);   // 다시 누를 수 있다 / pressable again
  // 경고 · 들어가는 파일 · 거른 이유도 영어(L8) / the warning, the included list and the skip reasons in English too (L8)
  await page.click('[data-ag="dep-skip"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-dwarn]').textContent, document.querySelector('[data-ag="dep-inc"]').textContent,
    document.querySelector('[data-ag-dskip] .r .w').textContent]), ['No instruction file (.ai365/agent.md) was found', 'Show included files', 'Secret files are left out']);
  // 판 버튼은 자기 낱말(전역 '되돌리기' = 'Undo' 와 섞이지 않게) / the version buttons use their own words (never the global 'Undo')
  db.acceptDialogs = true;   // 고친 양식을 닫을 때의 확인 / the confirmation when closing an edited form
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  await openSess(page, 'ag_l2');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-dtab="versions"]');
  await page.click('[data-ag-dtab="versions"]');
  await page.waitForSelector('[data-ag-drb="1"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-drb="1"]').textContent, document.querySelector('[data-ag-dver="1"] .nt').textContent]), ['Roll back to this version', '(no note)']);
  await page.click('[data-ag-drb="1"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-dconf b').textContent, document.querySelector('[data-ag="dep-cyes"]').textContent]), ['Roll back to version 1?', 'Roll back']);
  await page.click('[data-ag="dep-cyes"]');
  await page.waitForFunction(() => (document.querySelector('[data-ag-dver="2"] button') || {}).textContent === 'Switch to this version', null, W);
  await page.click('[data-ag-drb="2"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.ai365-ag-dconf b').textContent, document.querySelector('[data-ag="dep-cyes"]').textContent]), ['Switch to version 2?', 'Switch']);
});

/* ── 수정 라운드(2026-12-27) / the fix round ── */
// M2: 지운 에이전트를 가리키는 써 보기 기억 / a trial memory pointing at a deleted agent
test('a trial memory pointing at an agent deleted elsewhere is dropped (GET 404), and a draft 404 for a linked agent retries without agent_id', async (t) => {
  const { page, db } = await app(t);
  await enter(page, 'ag_l1');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  await page.fill('[data-ag-df="name"]', '써 본 에이전트');
  await page.click('[data-ag="deploy-try"]');
  await page.waitForSelector('#viewAgentPlat.active [data-aa-ver="try"]');
  const aid = Object.keys(db.agents).find(k => k !== 'agt_d1');
  const gets = () => callsTo(db, 'GET', new RegExp('^/api/agents/' + aid + '$')).length;
  delete db.agents[aid];   // 다른 곳에서 지웠다 / deleted elsewhere
  await page.click('#viewAgentPlat [data-ap-back]');
  await enter(page, 'ag_l1');
  const g0 = gets();   // AI Agent 화면이 읽은 것까지 / including the AI Agent view's read
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual([await page.$eval('[data-ag-df="name"]', e => e.value), await page.$('[data-ag-dlinked]'), gets() - g0,
    callsTo(db, 'POST', /draft$/).map(c => c.body.agent_id || '')], [DRAFT.name, null, 1, ['', '']]);
  // 다시 열어도 그 id 를 다시 묻지 않는다(기억을 버렸다) / reopening never asks for that id again (the memory is gone)
  await page.click('[data-ag-dlg="cancel"]');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual([gets() - g0, callsTo(db, 'POST', /draft$/).length], [1, 3]);
  // 연결된 에이전트의 draft 가 404 면 agent_id 없이 다시 / a draft 404 for the linked agent retries without agent_id
  await page.click('[data-ag-dlg="cancel"]');
  await openSess(page, 'ag_l2');
  db.fail['POST /api/agents/draft'] = { status: 404, body: { detail: '에이전트가 없습니다' } };
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  assert.deepEqual([callsTo(db, 'POST', /draft$/).slice(-2).map(c => c.body.agent_id || ''), await page.$('[data-ag-dlinked]'), await page.$eval('[data-ag-df="name"]', e => e.value)],
    [['agt_d1', ''], null, DRAFT.name]);
});

// M3: 읽지 못한 파일 · 네트워크 끊김 · 다시 시도 / an unreadable file, a dropped connection and a retry
test('an unreadable file is skipped as could-not-read without failing; a dropped upload fails the step and stops the other workers; [Retry] starts a fresh bundle', async (t) => {
  const { page, db } = await app(t, { last: 'ag_b1' });
  const files = { 'AGENTS.md': '# 지시문\n', 'locked.xlsx': { unreadable: '잠긴 파일' } };
  for (let i = 1; i <= 9; i++) files['f' + i + '.txt'] = '파일 ' + i;
  await page.evaluate(f => window.__fsBuild('조사폴더', f), files);
  await enter(page, 'ag_b1');
  await page.evaluate(() => window.__fsPickQueue.push('조사폴더'));
  await page.click('.ai365-ag-fsbar [data-ag="fsrelink"]');
  await page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  db.netFail = 'f2.txt'; db.putDelay = 300;
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag="dep-retry"]');
  const first = () => db.started.filter(x => x.bundle === 'bnd_1');
  const startedAt = first().length;
  assert.deepEqual(await page.evaluate(() => [document.querySelector('[data-ag-ov="deploy"] .ai365-ag-derr').textContent.indexOf('서버에 연결하지 못했습니다'), !!document.querySelector('[data-ag-dprog]')]), [0, false]);
  db.putDelay = 0; db.netFail = '';
  await page.click('[data-ag="dep-retry"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  // 표시: 새 묶음(bnd_2)이 끝까지 올라갔다 → 그동안 bnd_1 에는 새 PUT 이 시작되지 않았다(첫 4개뿐, 브라우저가 끊긴 f2 를 몇 번 더 보내는 것은 같은 요청)
  // Marker: the new bundle (bnd_2) finished → no new PUT started on bnd_1 meanwhile (the first four only; the browser resending the dropped f2 is the same request)
  assert.deepEqual([first().length, [...new Set(first().map(x => x.path))].sort(), db.puts.filter(x => x.bundle === 'bnd_2').map(x => x.path).sort()],
    [startedAt, ['AGENTS.md', 'f1.txt', 'f2.txt', 'f3.txt'], ['AGENTS.md', 'f1.txt', 'f2.txt', 'f3.txt', 'f4.txt', 'f5.txt', 'f6.txt', 'f7.txt', 'f8.txt', 'f9.txt']]);
  await page.click('[data-ag="dep-skip"]');
  assert.deepEqual(await page.$$eval('[data-ag-dskip] .r', rs => rs.map(r => r.querySelector('.p').textContent + ' = ' + r.querySelector('.w').textContent)), ['locked.xlsx = 읽지 못함']);
  assert.equal(await page.$eval('[data-ag-dsum] span', e => e.textContent).then(s => s.indexOf('파일 10개')), 0);
});

// L7: 훑기 상한(2,000개)에 걸려도 .ai365 를 먼저 / the .ai365 folder first even when the 2,000-file walk cap hits
test('when the folder walk hits its 2,000-file cap the .ai365 folder is still taken first, and the 300-file cap keeps the instructions', async (t) => {
  const { page, db } = await app(t, { last: 'ag_b1' });
  await page.evaluate(() => {
    const many = {};
    for (let i = 0; i < 2100; i++) many['f' + String(i).padStart(4, '0') + '.txt'] = 'x';
    window.__fsBuild('조사폴더', { a: many, '.ai365': { 'agent.md': '# 지시문\n', skills: { s: { 'SKILL.md': '# 스킬\n' } } }, 'zz.md': 'z' });
  });
  await enter(page, 'ag_b1');
  await page.evaluate(() => window.__fsPickQueue.push('조사폴더'));
  await page.click('.ai365-ag-fsbar [data-ag="fsrelink"]');
  await page.waitForSelector('.ai365-ag-env [data-ag-fsst="ok"]');
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]', { timeout: 60000 });
  const paths = db.puts.map(x => x.path);
  // 지시문 · .ai365 가 먼저, 경로순으로 뒤인 zz.md 는 300개 상한에 걸린다 / instructions and .ai365 first; zz.md sorts last and falls past the 300 cap
  assert.deepEqual([paths.length, paths.includes('.ai365/agent.md'), paths.includes('.ai365/skills/s/SKILL.md'), paths.includes('zz.md')], [300, true, true, false]);
  await page.click('[data-ag="dep-skip"]');
  const why = await page.$$eval('[data-ag-dskip] .r .w', ws => ws.map(w => w.textContent));
  // 상한 안내는 거른 목록 맨 위(목록은 100줄까지만 보인다) / the cap note tops the skipped list (only 100 rows show)
  assert.deepEqual([why[0], why[1], why.length], ['파일이 많아 2,000개까지만 살펴봤습니다', '300개 초과', 101]);
  assert.equal(await page.$('[data-ag-dwarn]'), null);   // .ai365/agent.md 가 들어가 경고 없음 / .ai365/agent.md went in, so no warning
});

// L3: 요청 중엔 닫히지 않고, 고친 양식은 닫기 전에 묻는다 / no closing during a request; an edited form asks before closing
test('the deploy dialog ignores outside clicks and Esc while a request runs, and asks before closing an edited form', async (t) => {
  const { page, db } = await app(t);
  await enter(page, 'ag_l1');
  // 묶는 중엔 바깥 클릭 · Esc 로 닫히지 않는다([취소]만) / while packing an outside click or Esc never closes it ([Cancel] only)
  db.hold['POST /api/agents/bundles'] = true;
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] .ai365-ag-dwait');
  await waitFor(() => !!db.release);
  await page.keyboard.press('Escape');
  await page.mouse.click(5, 5);
  assert.deepEqual([await page.evaluate(() => !!document.querySelector('[data-ag-ov="deploy"]')), db.dialogs.length], [true, 0]);
  db.release(); db.release = null;
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  const open = () => page.evaluate(() => !!document.querySelector('[data-ag-ov="deploy"]'));
  // 고친 양식: Esc · 바깥 클릭은 먼저 묻는다(확인 창에서 취소 → 그대로) / an edited form: Esc and outside clicks ask first (dismissed → stays)
  await page.fill('[data-ag-df="name"]', '고친 이름');
  await page.keyboard.press('Escape');
  await waitFor(() => db.dialogs.length === 1);
  assert.deepEqual([db.dialogs[0], await open()], ['고친 내용이 사라집니다. 닫을까요?', true]);
  await page.mouse.click(5, 5);
  await waitFor(() => db.dialogs.length === 2);
  assert.equal(await open(), true);
  // 요청 중: Esc · 바깥 클릭 모두 무시(확인 창도 없다) / during a request Esc and outside clicks are ignored (no confirmation either)
  db.hold['POST /api/agents/deploy'] = true;
  await page.click('[data-ag="deploy-go"]');
  await page.waitForSelector('[data-ag="deploy-go"] .ai365-ag-spin');
  await waitFor(() => !!db.release);   // 표시: 요청이 서버에 닿았다 / marker: the request reached the server
  await page.keyboard.press('Escape');
  await page.mouse.click(5, 5);
  assert.deepEqual([await open(), db.dialogs.length, await page.$eval('[data-ag-dlg="cancel"]', b => b.disabled)], [true, 2, true]);
  db.release(); db.release = null;
  await page.waitForSelector('[data-ag="dep-view"]');
  await page.keyboard.press('Escape');   // 끝 화면은 묻지 않고 닫힌다 / the done screen closes without asking
  await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  assert.equal(db.dialogs.length, 2);
  // 고친 양식 + 확인 = 닫힘 / an edited form plus a confirmation closes
  await page.click('[data-ag="deploy"]');
  await page.waitForSelector('[data-ag-ov="deploy"] [data-ag-df="name"]');
  await page.click('[data-ag-bdel="0"]');
  db.acceptDialogs = true;
  await page.click('[data-ag-dlg="cancel"]');
  await page.waitForFunction(() => !document.querySelector('[data-ag-ov="deploy"]'), null, W);
  assert.deepEqual([db.dialogs.length, db.dialogs[2]], [3, '고친 내용이 사라집니다. 닫을까요?']);
});

/* ── 관리 센터 Agentic 카드: 격리 실행 상태 한 줄 / the Admin Center Agentic card: the isolated-runtime line ── */
async function adminPage(t, sandbox) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  const ORIGIN = 'http://ag5.test';
  await page.route('**/*', route => {
    const u = new URL(route.request().url()), p = decodeURIComponent(u.pathname);
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (u.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: ADMIN_HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: adapter });
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    if (p === '/api/agentic/models') return json({ models: [{ id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen' }] });
    if (p === '/api/agentic/settings') return json(Object.assign({ settings: { allowed_folders: [DESK], default_perm: 'auto', default_model: 'gemini-4-hydrogen', deny_commands: [], notify_default: false,
      commands: [], skills: [], hooks: [], budgets: { max_steps: 200, max_minutes: 120, max_sessions: 3 } }, host: 'DEMO-PC', features: FEATURES }, sandbox === undefined ? {} : { sandbox }));
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ORIGIN + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await page.click('#navPerm');
  await page.waitForSelector('#pgHubScroll .hub-card');
  await page.click('[data-hubcard="agentic"]');
  await page.waitForSelector('#pgAgenticScroll #agBody .ag-set-card');
  return page;
}
const sbx = page => page.evaluate(() => { const c = document.querySelector('#agBody [data-agsandbox]'); return c ? [c.dataset.agsandbox, c.querySelector('.ag-set-tt').textContent, c.querySelector('.ag-sbx').textContent, (c.querySelector('.ag-sbx-tx') || {}).textContent || ''] : null; });
test("the Agentic card's settings tab shows one isolated-runtime line: available with the engine, unavailable with the server's reason or the default note, none on an older server; English too", async (t) => {
  const ok = await adminPage(t, { available: true, engine: 'docker', version: '27.3.1', image: true, reason: '' });
  assert.deepEqual(await sbx(ok), ['ok', '격리 실행', '사용 가능', 'docker 27.3.1']);
  await ok.evaluate(() => document.querySelector('#agBody [data-agsandbox]').scrollIntoView({ block: 'center' }));
  if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await ok.screenshot({ path: path.join(SHOTS, 'admin_agentic_sandbox_line.png') }); }
  await ok.click('#ai365-lang-toggle');
  await ok.waitForFunction(() => (document.querySelector('#agBody [data-agsandbox] .ag-set-tt') || {}).textContent === 'Isolated runtime', null, W);
  assert.deepEqual(await sbx(ok), ['ok', 'Isolated runtime', 'Available', 'docker 27.3.1']);
  const no = await adminPage(t, { available: false, engine: 'docker', version: '', image: false, reason: 'docker 를 찾을 수 없습니다 ' + X(9) });
  assert.deepEqual(await sbx(no), ['no', '격리 실행', '사용할 수 없음', 'docker 를 찾을 수 없습니다 ' + X(9)]);
  assert.equal(await no.evaluate(() => window.__xss || 0), 0);
  const bare = await adminPage(t, { available: false, engine: 'none', version: '', image: false, reason: '' });
  assert.deepEqual(await sbx(bare), ['no', '격리 실행', '사용할 수 없음', '서버에 격리 실행 환경이 없습니다']);
  const old = await adminPage(t);
  assert.equal(await sbx(old), null);
});

// L5: 다시 붙을 때마다 깃발을 읽지 않는다 / the flags are not read on every reattach
test('after a drop the flags are read once more; when nothing new turned on, later reattaches no longer read them', async (t) => {
  const { page, db } = await app(t, { flags: false });
  // fetch 를 부르는 그 순간을 적는다(요청이 서버에 닿기 전이라도) / record each fetch at call time (even before it reaches the server)
  await page.evaluate(() => { const f = window.fetch; window.__fetched = []; window.fetch = function (u) { window.__fetched.push(String(u)); return f.apply(this, arguments); }; });
  await enter(page, 'ag_l1');
  await waitFor(() => db.clients.length > 0);
  const settings = () => page.evaluate(() => window.__fetched.filter(u => /\/api\/agentic\/settings\b/.test(u)).length);
  const s0 = await settings();
  // 끊고 → 다시 붙을 때까지(onopen 이 reFails 를 0 으로 되돌린다) / drop it and wait for the reattach (onopen resets reFails to 0)
  const drop = async () => {
    db.clients.forEach(r => { try { r.end(); } catch (e) { /* 이미 닫힘 / already closed */ } });
    db.clients = [];
    await page.waitForFunction(() => window.AI365_agentic.state().reconnFails > 0, null, W);
    await page.waitForFunction(() => window.AI365_agentic.state().reconnFails === 0, null, { timeout: 20000 });
  };
  await drop();
  assert.equal(await settings(), s0 + 1);   // 한 번 더 읽었다(새로 켜진 것 없음) / read once more (nothing new)
  await drop();   // 표시: 두 번째로 다시 붙었다 / marker: the second reattach
  assert.deepEqual([await settings(), await page.$('[data-ag="deploy"]')], [s0 + 1, null]);
});
