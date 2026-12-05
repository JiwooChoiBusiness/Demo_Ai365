// 시험용 가짜 에이전트 저장소(2026-12-05): app/agent_platform_store.py 와 같은 주소 · 같은 규칙을 메모리로 흉내 낸다(시드 = app/agent_platform_seed.json).
// 화면 시험이 서버 없이 '서버 저장소 모드'를 돌리게 한다. 부른 기록(calls)과 실패 끼워 넣기(fail)를 둔다. 권한 판정의 원본 시험은 Python(tests/test_agent_platform_store.py).
// 게시 관문(2026-12-05): 시험 시나리오 [전체 실행](…/evaluate, SSE)은 st.judge(시나리오, 에이전트, 번호) 가 판정을 대신하고(기본 = 모두 통과),
// 결과를 evalRun 에 남긴다. 개발자 게시 요청 · 관리자 게시 사유 규칙은 서버(app/agent_platform_store.py)와 같다. 원본 시험은 tests/test_agent_platform_eval.py.
// A fake agent store for tests (2026-12-05): the same paths and rules as app/agent_platform_store.py, in memory (seeded from
// app/agent_platform_seed.json), so page tests run in store mode without a server. Keeps a call log (calls) and failure injection
// (fail); the authoritative permission tests are the Python ones (tests/test_agent_platform_store.py). The publish gate (2026-12-05):
// the scenario run (…/evaluate, SSE) asks st.judge(scenario, agent, index) for verdicts (default: all pass) and keeps them in evalRun;
// the developer request and admin reason rules match the server; the authoritative tests are tests/test_agent_platform_eval.py.
// 속도 계약(2026-12-05, docs/agent-platform-runtime.md 4장): 맨 아래 speed 도우미가 실행 엔진(agent-chat) · 홈 오케스트레이터(orchestrate) SSE 의 새 이벤트
// (step_time · say 조각 delta/reset · 최종 say · tool_result.ms · agent_result.ms · agent_call.direct · done.timeline · done.direct)를 서버와 같은 차례로 만든다.
// 중첩 에이전트 이벤트는 서버 Job.forward 처럼 감싼다(confirm 은 빼고 step_time 은 맨 위로, 말하는 에이전트의 조각도 맨 위로). 원본 시험은
// tests/test_agent_platform_runtime.py · tests/test_agent_platform_orchestrator.py.
// 운영 화면(2026-12-05): createFakeOps 가 app/agent_platform_ops.py 의 주소(ops · runs · runs/reject · alerts · ops/reset)를 메모리로 흉내 낸다.
// The operations screens (2026-12-05): createFakeOps fakes app/agent_platform_ops.py's paths in memory.
// The speed contract (2026-12-05, section 4): the speed helpers at the bottom build the runtime and orchestrator SSE's new events
// (step_time, say pieces with delta and reset, the final say, tool_result.ms, agent_result.ms, agent_call.direct, done.timeline,
// done.direct) in the server's order, and wrap nested agent events the way the server's Job.forward does (confirm dropped, step_time and
// a speaking agent's pieces at the top level). The authoritative tests are the Python runtime and orchestrator tests.
const fs = require('node:fs');
const path = require('node:path');

const SEED_FILE = path.join(__dirname, '..', '..', 'app', 'agent_platform_seed.json');
const ROLE_PEOPLE = { operator: 'u6', admin: 'u3', developer: 'u2', runner: 'u1' };
const ADMIN = ['admin', 'operator'];
const PROTECTED = ['id', 'owner', 'builtin', 'version', 'candidate', 'pending', 'status', 'versions', 'requested', 'evalRun'];
const DEF_KEYS = ['name', 'group', 'purpose', 'requests', 'inputs', 'steps', 'instructions', 'tools', 'confirmWrites', 'runtime', 'lang', 'files'];
const PUBLIC_META = ['id', 'builtin', 'status', 'owner', 'last', 'allowed', 'screen', 'brief', 'routeScores', 'updated'];
const clone = o => JSON.parse(JSON.stringify(o));
const seed = () => JSON.parse(fs.readFileSync(SEED_FILE, 'utf8')).agents;
// 서버와 같은 한국어 문구 / the server's Korean messages
const MSG = {
  noScenario: '시험 시나리오가 없습니다. 시험 칸에서 질문과 기대 결과를 만들고 [전체 실행]으로 모두 통과해야 게시를 요청할 수 있습니다.',
  notRun: '시험 시나리오를 [전체 실행]으로 돌려 모두 통과해야 게시를 요청할 수 있습니다.',
  stale: '시험을 돌린 뒤 초안이 바뀌었습니다. [전체 실행]으로 다시 돌려 모두 통과해야 게시를 요청할 수 있습니다.',
  failed: (total, failed) => '시험 시나리오 ' + total + '개 가운데 ' + failed + '개가 통과하지 못했습니다. 고친 뒤 [전체 실행]으로 다시 돌려 주세요.',
  otherSnap: '요청한 버전이 시험한 초안과 다릅니다. 지금 초안으로 다시 요청해 주세요.',
  needReason: '시험 시나리오를 모두 통과하지 않은 버전입니다. 게시하려면 사유를 적어 주세요(300자까지).',
  longReason: '게시 사유는 300자까지 쓸 수 있습니다.',
  evalNone: '시험 시나리오가 없습니다. 시험 칸에서 질문과 기대 결과를 하나 이상 만들어 주세요.',
};
// 지문(서버와 같은 규칙: since · fresh 는 빼고 키 순서와 무관, 정의 = DEF_KEYS, 초안 = 정의 + 초안 화면 + 시나리오) / fingerprints with the server's rules
function canon(v) {
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).filter(k => v[k] !== undefined).sort().map(k => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
  return JSON.stringify(v === undefined ? null : v);
}
// 단계 맨 위의 since · fresh 표시만 뺀다(서버 _step_core) / only a step's own since and fresh markers are dropped (the server's _step_core)
const stepCore = s => { if (!s || typeof s !== 'object' || Array.isArray(s)) return s; const o = Object.assign({ code: '', binds: {} }, s); delete o.since; delete o.fresh; return o; };
// 시나리오별 시험 데이터(2026-12-05)도 지문에 들어간다(서버 scenario_data 와 같은 모양 검사) / per-scenario test data is fingerprinted too (the server's scenario_data check)
const scenarioData = v => v && typeof v === 'object' && !Array.isArray(v) && Object.keys(v).length &&
  Object.entries(v).every(([k, x]) => k.trim() && x && typeof x === 'object' && !Array.isArray(x)) ? v : null;
const scenariosOf = a => (a.scenarios || []).filter(s => s && typeof s.ask === 'string' && s.ask.trim()).map(s =>
  Object.assign({ ask: s.ask.trim(), expect: typeof s.expect === 'string' ? s.expect.trim() : '' }, scenarioData(s.test_data) ? { test_data: s.test_data } : {}));
const defHash = d => canon(DEF_KEYS.map(k => { const v = (d || {})[k]; return k === 'steps' && Array.isArray(v) ? v.map(stepCore) : v; }));
const specHash = L => canon((Array.isArray(L) ? L.filter(s => s && typeof s === 'object') : []).slice().sort((x, y) => String(x.code).localeCompare(String(y.code))));
const draftHash = a => canon({ def: defHash(a), screen: a.screenDraft === undefined ? null : a.screenDraft, scenarios: scenariosOf(a) });
const evalCurrent = a => !!a.evalRun && a.evalRun.draft_hash === draftHash(a);
// 서버가 아는 초안 화면: screenDraft, 없으면 마지막 스냅숏 화면, 없으면 null(화면 기본본) / the draft screen as the server knows it
function draftScreen(a) {
  if (typeof a.screenDraft === 'string') return a.screenDraft;
  const L = (a.versions || []).filter(s => typeof s.screen === 'string').sort((x, y) => y.v - x.v);
  return L.length ? L[0].screen : null;
}
const sse = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';

// roles = {보기 사용자 번호: 역할}, judge = (시나리오, 에이전트, 번호) → {pass, reason, state?, writes?} / roles = {view-as number: role}; judge decides verdicts
function createFakeStore(opts) {
  opts = opts || {};
  const st = { agents: seed(), seq: 100, calls: [], fail: [], roles: opts.roles || { '': 'operator' }, evals: [],
    judge: opts.judge || (() => ({ pass: true, reason: '기대 결과와 같습니다.' })) };
  const err = (status, detail) => ({ status, body: { detail } });
  const ok = body => ({ status: 200, body });
  const full = (a, role, me) => ADMIN.includes(role) || (!a.builtin && a.owner === me);
  const published = a => !!a.builtin || (a.version || 0) > 0;
  const withEval = a => { const o = clone(a); if (o.evalRun) o.evalRun.current = evalCurrent(a); return o; };
  function pubView(a) {
    if (a.builtin) { const o = clone(a); delete o.requested; return o; }
    const snap = (a.versions || []).find(s => s.v === a.version);
    if (!snap) return null;
    const o = {}, shown = clone(snap);
    delete shown.gate;   // 관리자 게시 사유는 게시본 보기에서 뺀다 / the admin's reason stays out
    PUBLIC_META.forEach(k => { if (k in a) o[k] = clone(a[k]); });
    DEF_KEYS.forEach(k => { if (snap.def && k in snap.def) o[k] = clone(snap.def[k]); });
    Object.assign(o, { version: a.version, candidate: a.version, pending: false, versions: [shown], screenDraft: snap.screen, scenarios: [], tests: [], compare: [], diffAck: false,
      apis: [...new Set((o.tools || []).concat((o.steps || []).map(s => s.code).filter(Boolean)))] });
    return o;
  }
  function view(a, role, me) {
    if (full(a, role, me)) return withEval(a);
    if (!published(a)) return null;
    if (role === 'runner' && !(a.allowed || []).includes(me)) return null;
    return pubView(a);
  }
  function canEdit(a, role, me) {
    if (!a) return err(404, '에이전트를 찾을 수 없습니다.');
    if (role === 'runner') return err(403, '실행 사용자는 에이전트를 만들거나 고칠 수 없습니다.');
    if (a.builtin) return ADMIN.includes(role) ? null : err(403, '기본 제공 에이전트는 플랫폼 운영자 · 관리자만 고칠 수 있습니다.');
    if (ADMIN.includes(role) || a.owner === me) return null;
    return view(a, role, me) ? err(403, '이 에이전트의 주인 또는 관리자만 고칠 수 있습니다.') : err(404, '에이전트를 찾을 수 없습니다.');
  }
  function merge(a, incoming) {
    const o = clone(incoming);
    PROTECTED.forEach(k => { if (k in a) o[k] = clone(a[k]); else delete o[k]; });
    o.id = a.id;
    return o;
  }
  function pickVersion(a, body) {
    if (body.snapshot) {
      const v = Math.max(0, ...(a.versions || []).map(s => s.v)) + 1, n = { v };
      ['label', 'note', 'at', 'screen', 'def'].forEach(k => { if (k in body.snapshot) n[k] = clone(body.snapshot[k]); });
      a.versions = (a.versions || []).concat([n]);
      return v;
    }
    if ('v' in body) return (a.versions || []).some(s => s.v === body.v) ? body.v : -1;
    return 0;
  }
  // 게시 관문(서버 eval_block · _stamp_eval · tested 와 같다) / the gate, as the server's eval_block, _stamp_eval and tested
  // 지금 기록이 이 스냅숏을 시험했나: 정의 · 도구 명세가 같고, 아는 초안 화면이면 화면도(서버 covers) / does the current run cover this snapshot
  function covers(a, snap, screen) {
    const r = a.evalRun, d = snap.def || {};
    if (!r || !evalCurrent(a) || r.def_hash !== defHash(d) || r.spec_hash !== specHash(d.specs)) return false;
    return screen == null || snap.screen === screen;
  }
  function evalBlock(a, snap, screen) {
    const r = a.evalRun;
    if (!scenariosOf(a).length) return MSG.noScenario;
    if (!r) return MSG.notRun;
    if (!evalCurrent(a)) return MSG.stale;
    if (!r.all_pass || !r.total) return MSG.failed(r.total, Math.max(1, r.total - r.passed));
    if (!covers(a, snap, screen)) return MSG.otherSnap;
    return '';
  }
  function stampEval(a, snap, screen) {
    const r = a.evalRun;
    if (covers(a, snap, screen)) snap.eval = { passed: r.passed, total: r.total, all_pass: !!r.all_pass, at: r.at };
  }
  const tested = snap => !!(snap.eval && snap.eval.all_pass && snap.eval.total > 0);
  function gateNote(a, snap) {
    if (snap.eval) return '시험 ' + snap.eval.passed + '/' + snap.eval.total + ' 통과';
    if (!scenariosOf(a).length) return '시험 시나리오 없음';
    if (!a.evalRun) return '시험 실행 전';
    if (!evalCurrent(a)) return '초안이 바뀐 뒤 다시 돌리지 않음(지난 결과 ' + a.evalRun.passed + '/' + a.evalRun.total + ' 통과)';
    return '시험한 초안과 다른 버전';
  }
  // [전체 실행]: st.judge 로 시나리오마다 판정 → evalRun 저장 → SSE 글 / the scenario run: st.judge per scenario → evalRun → SSE text
  function evaluate(a, me, body) {
    const scen = scenariosOf(a);
    if (a.builtin) return err(409, '기본 제공 에이전트는 게시 관문 시험이 없습니다.');
    if (a.runtime === 'docker') return err(409, 'Dockerfile 프로젝트는 빌드한 뒤에 시험합니다(빌드 · 실행은 준비 중).');
    if (!scen.length) return err(409, MSG.evalNone);
    if (scen.length > 10) return err(409, '시험 시나리오는 10개까지 한 번에 돌릴 수 있습니다(지금 ' + scen.length + '개). 줄인 뒤 다시 실행해 주세요.');
    const specs = Array.isArray(body && body.specs) ? body.specs : [], codes = specs.map(s => s && s.code), want = a.tools || [];
    const missing = want.filter(c => !codes.includes(c));
    if (missing.length) return err(422, '도구 명세가 없는 API 가 있습니다: ' + missing.join(', ') + '. API 목록을 다시 불러온 뒤 실행해 주세요.');
    st.evals.push({ id: a.id, body: clone(body) });
    let text = sse('start', { total: scen.length, scenarios: scen.map((s, i) => ({ i, ask: s.ask, expect: s.expect })), budget_s: 600 });
    const results = scen.map((s, i) => {
      const v = st.judge(s, a, i) || {};
      const row = { i, ask: s.ask, expect: s.expect, pass: !!v.pass, state: v.state || (v.pass ? 'pass' : 'fail'), reason: v.reason || '', answer: v.answer || '시험 답',
        writes: v.writes || [], calls: v.calls == null ? 1 : v.calls, stopped: v.stopped || 'end', ms: 120, mock: true, judge_model: 'gemini-3.5-flash-lite' };
      text += sse('scenario', { i, state: 'run' }) + sse('step', { i, text: '재고 조회 부르는 중' }) + sse('scenario', { i, state: 'judge' }) + sse('result', row);
      return row;
    });
    if (st.evalError) return { status: 200, sse: text.split('event: result')[0] + sse('error', { detail: st.evalError }) };
    const passed = results.filter(r => r.pass).length;
    a.evalRun = { draft_hash: draftHash(a), def_hash: defHash(a), spec_hash: specHash(specs), at: '12-05 10:20', by: me, total: results.length, passed,
      all_pass: passed === results.length, results, ms: 600, stopped: 'end' };
    return { status: 200, sse: text + sse('done', { evalRun: withEval(a).evalRun, saved: true }) };
  }
  // 한 요청 처리: method, pathname, query(acting_user_id), body → {status, body} 또는 {status, sse} / handles one request
  function handle(method, pathname, query, body) {
    const aid = (query && (query.get ? query.get('acting_user_id') : query.acting_user_id)) || '';
    st.calls.push({ method, path: pathname, as: aid, body: body === undefined ? undefined : clone(body) });
    const f = st.fail.find(x => (!x.method || x.method === method) && (!x.path || pathname.endsWith(x.path)) && x.times > 0);
    if (f) { f.times--; return err(f.status, f.detail || '실패'); }
    const role = st.roles[aid] || 'none', me = ROLE_PEOPLE[role];
    if (!me) return err(403, 'AI Agent 플랫폼을 쓸 수 없습니다. 관리 센터 › 접근 권한 설정에서 수준을 받을 수 있습니다.');
    const rest = pathname.replace(/^\/api\/agent-platform\/agents\/?/, ''), parts = rest ? rest.split('/').map(decodeURIComponent) : [];
    const find = id => st.agents.find(a => a.id === id);
    const list = () => st.agents.map(a => view(a, role, me)).filter(Boolean);
    if (!parts.length && method === 'GET') return ok({ agents: list(), role, me, count: list().length });
    if (!parts.length && method === 'POST') {
      if (role === 'runner') return err(403, '실행 사용자는 에이전트를 만들거나 고칠 수 없습니다.');
      const inc = body && body.agent;
      if (!inc || typeof inc.name !== 'string' || !inc.name.trim()) return err(422, '에이전트 이름은 1~80자 글이어야 합니다.');
      let id = inc.id;
      if (id && find(id)) return err(409, '같은 id 의 에이전트가 이미 있습니다.');
      if (!id) id = 'draft-' + (++st.seq);
      const a = clone(inc);
      PROTECTED.forEach(k => delete a[k]);
      Object.assign(a, { id, owner: me, builtin: false, status: '초안', version: 0, candidate: 0, pending: false, versions: [] });
      st.agents.push(a);
      return ok({ agent: clone(a) });
    }
    if (parts[0] === 'reset' && method === 'POST' && parts.length === 1) {
      if (role !== 'operator') return err(403, '데모 초기화는 플랫폼 운영자(슈퍼관리자)만 할 수 있습니다.');
      st.agents = seed(); st.seq = 100;
      return ok({ agents: list(), role, me, count: st.agents.length });
    }
    const a = find(parts[0]);
    if (parts.length === 1 && method === 'PUT') {
      const e = canEdit(a, role, me); if (e) return e;
      if (!body || !body.agent || typeof body.agent.name !== 'string' || !body.agent.name.trim()) return err(422, '에이전트 이름은 1~80자 글이어야 합니다.');
      const m = merge(a, body.agent);
      st.agents[st.agents.indexOf(a)] = m;
      return ok({ agent: view(m, role, me) });
    }
    if (parts.length === 1 && method === 'DELETE') {
      if (a && a.builtin) return err(403, '기본 제공 에이전트는 지울 수 없습니다.');
      const e = canEdit(a, role, me); if (e) return e;
      if ((a.version || 0) > 0 && !ADMIN.includes(role)) return err(403, '게시한 적이 있는 에이전트는 관리자만 지울 수 있습니다.');
      st.agents = st.agents.filter(x => x !== a);
      return ok({ ok: true, id: a.id });
    }
    if (parts.length === 2 && parts[1] === 'evaluate' && method === 'POST') {
      const e = canEdit(a, role, me); if (e) return e;
      return evaluate(a, me, body);
    }
    if (parts.length === 2 && method === 'POST') {
      const kind = parts[1];
      if ((kind === 'publish' || kind === 'reject') && !ADMIN.includes(role)) return err(403, '게시 · 승인 · 반려는 관리자만 할 수 있습니다.');
      const e = canEdit(a, role, me); if (e) return e;
      let rec = a;
      if (kind === 'reject') {
        if (!rec.pending) return err(409, '승인을 기다리는 게시 요청이 없습니다.');
        rec.pending = false; if (rec.status === '게시 승인 대기') rec.status = '초안'; delete rec.requested;
        return ok({ agent: view(rec, role, me) });
      }
      body = body || {};
      const reason = typeof body.reason === 'string' ? body.reason.trim() : '';
      if (kind === 'publish' && reason.length > 300) return err(422, MSG.longReason);
      // 막히면 아무것도 바꾸지 않는다(서버의 트랜잭션처럼 사본에서 고친다) / a refusal changes nothing (work on a copy like the server's transaction)
      rec = body.agent ? merge(a, body.agent) : clone(a);
      const screen = draftScreen(rec);   // 스냅숏을 붙이기 전의 초안 화면 / the draft screen before the snapshot is appended
      const v = pickVersion(rec, body);
      if (v === 0) return err(422, '새 스냅숏(snapshot)이나 스냅숏 번호(v)가 필요합니다.');
      if (v < 0) return err(404, '스냅숏이 없습니다.');
      const snap = rec.versions.find(s => s.v === v);
      if (kind === 'request') {
        if (v <= (rec.version || 0)) return err(409, 'v' + v + ' 는 이미 게시했거나 지난 버전입니다.');
        if (role === 'developer') { const why = evalBlock(rec, snap, screen); if (why) return err(409, why); }
        stampEval(rec, snap, screen);
        Object.assign(rec, { candidate: v, pending: true });
        if (rec.status === '초안') rec.status = '게시 승인 대기';
        rec.requested = { by: me, at: body.at || '', change: body.change || '첫 게시' };
      } else {
        stampEval(rec, snap, screen);
        if (!tested(snap)) {
          if (!reason) return err(409, MSG.needReason);
          snap.gate = { by: me, at: body.at || '', reason, eval: gateNote(rec, snap) };
        }
        Object.assign(rec, { version: v, candidate: v, pending: false, status: '활동 중', diffAck: false });
        delete rec.requested;
      }
      st.agents[st.agents.indexOf(a)] = rec;
      return ok({ agent: view(rec, role, me) });
    }
    return err(404, 'stub');
  }
  // node:http 요청에 붙이기: 처리했으면 true / plug into a node:http request; true when handled
  function http(req, res, url) {
    if (!url.pathname.startsWith('/api/agent-platform/agents')) return false;
    let raw = '';
    req.setEncoding('utf8');
    req.on('data', c => { raw += c; });
    req.on('end', () => {
      let body;
      try { body = raw ? JSON.parse(raw) : undefined; } catch (e) { body = undefined; }
      const r = handle(req.method, url.pathname, url.searchParams, body);
      if (r.sse != null) { res.writeHead(r.status, { 'Content-Type': 'text/event-stream; charset=utf-8' }); res.end(r.sse); return; }
      res.writeHead(r.status, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify(r.body));
    });
    return true;
  }
  // Playwright page.route 에 붙이기: 처리했으면 true / plug into a Playwright route; true when handled
  function route(r) {
    const req = r.request(), url = new URL(req.url());
    if (!decodeURIComponent(url.pathname).startsWith('/api/agent-platform/agents')) return false;
    let body;
    try { body = req.postData() ? JSON.parse(req.postData()) : undefined; } catch (e) { body = undefined; }
    const out = handle(req.method(), decodeURIComponent(url.pathname), url.searchParams, body);
    if (out.sse != null) r.fulfill({ status: out.status, contentType: 'text/event-stream', body: out.sse });
    else r.fulfill({ status: out.status, contentType: 'application/json', body: JSON.stringify(out.body) });
    return true;
  }
  return { st, handle, http, route, find: id => st.agents.find(a => a.id === id) };
}

// ── 속도 계약 대본 도우미(2026-12-05) / speed-contract script helpers ──
// 대본 = [이벤트, 데이터] 쌍과 숫자(그만큼 쉬는 ms)의 목록, script() 가 SSE 글로 바꾼다 / a script is [event, data] pairs and numbers (ms to wait); script() turns it into SSE text
const SPEED_MODEL = 'gemini-3.5-flash';
const speed = {
  model: SPEED_MODEL,
  // 단계 하나가 끝났다 / one step ended
  step: (scope, label, ms, extra) => ['step_time', Object.assign({ scope, label, ms }, extra || {})],
  // 답 글을 n 조각으로(누적 아님, 서버 say delta) / the answer text in n pieces (not cumulative, the server's say delta)
  pieces(text, n) {
    const L = [...String(text)], k = Math.max(1, n || 1), size = Math.ceil(L.length / k), out = [];
    for (let i = 0; i < L.length; i += size) out.push(['say', { text: L.slice(i, i + size).join(''), final: false, delta: true }]);
    return out;
  },
  reset: () => ['say', { text: '', final: false, delta: true, reset: true }],
  say: (text, final) => ['say', { text, final: !!final }],
  // 실행 엔진 라운드 하나: 판단 시작 → (조각) → step_time model / one runtime round: thinking, (pieces), the model step
  round: (n, text, label, ms, first, pieces) => [['thinking', { round: n, text }]].concat(pieces || [],
    [['step_time', { scope: 'model', round: n, label, ms, first_ms: first, model: SPEED_MODEL }]]),
  // 도구 하나 실행(서버 ran()): tool_call → tool_result(ms) → step_time tool / one tool run as the server's ran()
  tool: (call, ms, summary, preview) => [['tool_call', Object.assign({ state: 'run' }, call)],
    ['tool_result', { id: call.id, ok: true, summary: summary || '완료 · 예시 응답', preview: preview || '', truncated: false, source: 'sample', ms }],
    ['step_time', { scope: 'tool', id: call.id, label: call.name, ms }]],
  // 실행 엔진 done(timeline = 이 턴의 step_time 목록) / the runtime's done, timeline = this turn's step_time entries
  done(answer, stopped, events, ms, extra) {
    const steps = events.filter(x => Array.isArray(x) && x[0] === 'step_time').map(x => x[1]);
    return ['done', Object.assign({ answer, stopped, model: SPEED_MODEL, models: steps.filter(s => s.scope === 'model').map(() => SPEED_MODEL),
      rounds: steps.filter(s => s.scope === 'model').length, calls: steps.filter(s => s.scope === 'tool').length,
      executed: steps.filter(s => s.scope === 'tool').length, pending: [], ms, result: null, mock: true, timeline: steps }, extra || {})];
  },
  // 중첩 에이전트 이벤트 → 오케스트레이터가 보내는 모양(서버 Job.forward): confirm 은 빼고, step_time 은 맨 위(call_id · agent_id),
  // 조각은 speaking 일 때만 맨 위 say, 확인 대기 턴의 최종 say 는 빼고, 나머지는 agent_event / nested events as the orchestrator forwards them
  nest(callId, agentId, events, speaking) {
    let confirms = 0, sent = false;
    const out = [];
    events.forEach(x => {
      if (typeof x === 'number') { out.push(x); return; }
      const [kind, data] = x;
      if (kind === 'confirm') { confirms++; return; }
      if (kind === 'step_time') { out.push(['step_time', Object.assign({}, data, { call_id: callId, agent_id: agentId })]); return; }
      if (kind === 'say' && data.delta) {
        if (!speaking) return;
        if (data.reset) { if (sent) out.push(['say', { text: '', final: false, delta: true, reset: true }]); sent = false; } else if (data.text) { sent = true; out.push(['say', data]); }
        return;
      }
      if (kind === 'say' && data.final && confirms) return;
      out.push(['agent_event', { call_id: callId, agent_id: agentId, event: kind, data }]);
    });
    return out;
  },
  // 중첩 호출 하나가 끝남(서버 Job.settle): (handoff) → agent_result(ms) → step_time agent / one nested call settles as the server's Job.settle
  settle(callId, agent, r) {
    const out = [];
    if (r.pending && r.pending.length) out.push(['handoff', { call_id: callId, agent_id: agent.id, name: agent.name, reason: r.answer, request: r.request || '' }]);
    out.push(['agent_result', { call_id: callId, agent_id: agent.id, ok: r.ok !== false, answer: r.answer, pending: r.pending || [], ms: r.ms }]);
    out.push(['step_time', { scope: 'agent', call_id: callId, agent_id: agent.id, label: agent.name, ms: r.ms }]);
    return out;
  },
  // 오케스트레이터 done(timeline = route · compose · agent 만) / the orchestrator's done, timeline = route, compose and agent steps only
  orchDone(answer, events, ms, extra) {
    const steps = events.filter(x => Array.isArray(x) && x[0] === 'step_time' && ['route', 'compose', 'agent'].includes(x[1].scope)).map(x => x[1]);
    return ['done', Object.assign({ answer, stopped: 'end', model: SPEED_MODEL, rounds: steps.filter(s => s.scope === 'route').length,
      agent_calls: steps.filter(s => s.scope === 'agent').length, ms, timeline: steps, direct: false }, extra || {})];
  },
  // [이벤트, 데이터] · 숫자 목록 → play 대본(글과 쉬는 ms) / pairs and numbers → a play script of SSE text and waits
  script: events => events.map(x => typeof x === 'number' ? x : sse(x[0], x[1])),
};

// ── 운영 화면 가짜 서버(2026-12-05) / the fake operations server ──
// app/agent_platform_ops.py 와 같은 주소 · 응답 모양 · 권한: 운영 현황 = 관리자 · 운영자, 실행 이력 = 실행 사용자 이상(실행 사용자 · 개발자는 본인 것만),
// 보안 경고 보기 · 바꾸기 = 관리자 이상, 데모 초기화 = 운영자. 집계 규칙도 같다(평균 시간은 권한 차단 · 0ms 를 빼고, 실행한 사람 = who 수, 하루면 시간별,
// 에이전트는 실행 많은 차례 · 같으면 이름 차례). runs = 서버 run_view 모양(pending 은 여기서 센다), alerts = alert_view 모양. st.off = true 면 모든
// 주소가 404(운영 서버가 없는 것처럼). 원본 시험은 tests/test_agent_platform_ops.py.
// The fake operations server (2026-12-05): the same paths, shapes and roles as app/agent_platform_ops.py and the same aggregation rules
// (average time without denials and 0 ms, people = distinct who, hourly for one day, agents by runs then name). runs use the server's
// run_view shape (pending counted here), alerts the alert_view shape; st.off = true answers 404 everywhere (no operations server). The
// authoritative tests are tests/test_agent_platform_ops.py.
const WEEK_KO = ['일', '월', '화', '수', '목', '금', '토'];   // getUTCDay 차례 / getUTCDay order
function createFakeOps(opts) {
  opts = opts || {};
  const first = { runs: clone(opts.runs || []), alerts: clone(opts.alerts || []) };
  const st = { runs: clone(first.runs), alerts: clone(first.alerts), roles: opts.roles || { '': 'operator' }, today: opts.today || '', calls: [], rejects: [],
    patches: [], resets: 0, off: false };
  const err = (status, detail) => ({ status, body: { detail } });
  const ok = body => ({ status: 200, body });
  const isDay = s => /^\d{4}-\d{2}-\d{2}$/.test(s || '');
  const add = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const runView = r => Object.assign({ via: 'chat', ms: 0, calls: 0, confirms: 0, approved: 0, rejected: 0, note: '', tools: [], seed: false }, clone(r),
    { pending: Math.max(0, (r.confirms || 0) - (r.approved || 0) - (r.rejected || 0)) });
  function period(q) {
    const f = q.get('from') || '', t = q.get('to') || '';
    if ((f && !isDay(f)) || (t && !isDay(t))) return { e: err(422, '기간은 YYYY-MM-DD 모양의 날짜여야 합니다.') };
    const b = t || st.today, a = f || add(b, -6);
    if (a > b) return { e: err(422, '시작일이 종료일보다 늦습니다.') };
    return { a, b, lo: a + 'T00:00:00', hi: add(b, 1) + 'T00:00:00' };
  }
  const blank = () => ({ runs: 0, ok: 0, error: 0, denied: 0, confirm: 0, cancel: 0, calls: 0, confirms: 0, approved: 0, rejected: 0, pending: 0, ms_sum: 0, ms_n: 0, people: new Set() });
  function addRun(acc, r) {
    acc.runs++; if (acc[r.result] !== undefined) acc[r.result]++;
    ['calls', 'confirms', 'approved', 'rejected', 'pending'].forEach(k => { acc[k] += r[k] || 0; });
    if (r.result !== 'denied' && r.ms > 0) { acc.ms_sum += r.ms; acc.ms_n++; }
    if (r.who) acc.people.add(r.who);
  }
  function close(acc) {
    const o = Object.assign({}, acc);
    delete o.ms_sum; delete o.ms_n;
    o.avg_ms = acc.ms_n ? Math.round(acc.ms_sum / acc.ms_n) : 0; o.people = acc.people.size;
    return o;
  }
  function aggregate(rows, a, b) {
    const hourly = a === b, keys = [], labels = {};
    if (hourly) for (let h = 0; h < 24; h++) { const k = String(h).padStart(2, '0'); keys.push(k); labels[k] = h + '시'; }
    else for (let d = a; d <= b; d = add(d, 1)) { const x = new Date(d + 'T00:00:00Z'); keys.push(d); labels[d] = (x.getUTCMonth() + 1) + '/' + x.getUTCDate() + ' ' + WEEK_KO[x.getUTCDay()]; }
    const series = {}; keys.forEach(k => { series[k] = { key: k, label: labels[k], runs: 0, calls: 0, ok: 0, error: 0, denied: 0 }; });
    const totals = blank(), agents = new Map(), apis = new Map(), users = new Map();
    rows.forEach(r => {
      addRun(totals, r);
      // 사용량(2026-12-05): 실제로 부른 API(완료 · 오류)와 실행한 사람(예시 인물) / usage: calls actually made and people
      (r.tools || []).forEach(x => {
        if (x.state !== 'ok' && x.state !== 'error') return;
        if (!apis.has(x.code)) apis.set(x.code, { code: x.code, name: x.name || x.code, calls: 0, ok: 0, error: 0 });
        const ap = apis.get(x.code); ap.calls++; ap[x.state]++;
      });
      if (r.who) { if (!users.has(r.who)) users.set(r.who, { who: r.who, runs: 0, calls: 0 }); const u = users.get(r.who); u.runs++; u.calls += r.calls || 0; }
      const s = series[hourly ? r.at.slice(11, 13) : r.at.slice(0, 10)];
      if (s) { s.runs++; s.calls += r.calls || 0; if (['ok', 'error', 'denied'].includes(r.result)) s[r.result]++; }
      if (!agents.has(r.agent_id)) agents.set(r.agent_id, Object.assign({ agent_id: r.agent_id, name: r.agent, last_at: r.at }, blank()));
      addRun(agents.get(r.agent_id), r);
    });
    const cmp = (x, y) => (x < y ? -1 : x > y ? 1 : 0);
    const per = [...agents.values()].map(close).sort((x, y) => y.runs - x.runs || cmp(x.name, y.name));
    return { bucket: hourly ? 'hour' : 'day', totals: close(totals), series: keys.map(k => series[k]), agents: per,
      apis: [...apis.values()].sort((x, y) => y.calls - x.calls || cmp(x.code, y.code)), users: [...users.values()].sort((x, y) => y.runs - x.runs || cmp(x.who, y.who)) };
  }
  const inRange = (p, at) => at >= p.lo && at < p.hi;
  const newest = L => L.slice().sort((x, y) => (y.at < x.at ? -1 : y.at > x.at ? 1 : 0));
  function handle(method, pathname, query, body) {
    const aid = (query && (query.get ? query.get('acting_user_id') : query.acting_user_id)) || '';
    st.calls.push({ method, path: pathname, as: aid, query: query && query.toString ? query.toString() : '', body: body === undefined ? undefined : clone(body) });
    if (st.off) return err(404, 'Not Found');
    const role = st.roles[aid] || 'none', me = ROLE_PEOPLE[role], admin = ADMIN.includes(role);
    if (!me) return err(403, 'AI Agent 플랫폼을 쓸 수 없습니다. 관리 센터 › 접근 권한 설정에서 수준을 받을 수 있습니다.');
    if (pathname === '/api/agent-platform/ops' && method === 'GET') {
      if (!admin) return err(403, '운영 현황은 고객사 관리자와 플랫폼 운영자만 볼 수 있습니다.');
      const p = period(query); if (p.e) return p.e;
      const rows = newest(st.runs.filter(r => inRange(p, r.at))).map(runView);
      const alerts = { new: 0, checking: 0, done: 0, ignored: 0 };
      st.alerts.filter(x => inRange(p, x.at)).forEach(x => { alerts[x.state]++; });
      alerts.total = alerts.new + alerts.checking + alerts.done + alerts.ignored;
      alerts.open_all = st.alerts.filter(x => x.state === 'new' || x.state === 'checking').length;
      const days = Math.round((Date.parse(p.b + 'T00:00:00Z') - Date.parse(p.a + 'T00:00:00Z')) / 864e5) + 1;
      return ok(Object.assign(aggregate(rows, p.a, p.b), { from: p.a, to: p.b, days, today: st.today, role, scope: 'all', alerts, recent: rows.slice(0, 5),
        seed_runs: rows.filter(r => r.seed).length }));
    }
    if (pathname === '/api/agent-platform/runs' && method === 'GET') {
      let L = st.runs.slice(), span = null;
      if (query.get('from') || query.get('to')) { const p = period(query); if (p.e) return p.e; L = L.filter(r => inRange(p, r.at)); span = p; }
      if (query.get('agent')) L = L.filter(r => r.agent_id === query.get('agent'));
      if (!admin) L = L.filter(r => r.who === me);
      const cap = Number(query.get('limit') || 500);
      return ok({ runs: newest(L).slice(0, cap).map(runView), total: L.length, limit: cap, scope: admin ? 'all' : 'mine', role, from: span ? span.a : '', to: span ? span.b : '' });
    }
    if (pathname === '/api/agent-platform/runs/reject' && method === 'POST') {
      const ids = body && Array.isArray(body.ids) ? body.ids : null;
      if (!ids || !ids.length || ids.length > 10) return err(422, 'ids 는 승인 id 글 목록(1~10개)이어야 합니다.');
      st.rejects.push({ as: aid, ids: clone(ids) });
      return ok({ ok: true, updated: ids.length });
    }
    if (pathname === '/api/agent-platform/alerts' && method === 'GET') {
      if (!admin) return err(403, '보안 경고는 고객사 관리자와 플랫폼 운영자만 보고 처리할 수 있습니다.');
      const counts = { new: 0, checking: 0, done: 0, ignored: 0 }; st.alerts.forEach(x => { counts[x.state]++; });
      counts.total = st.alerts.length;
      return ok({ alerts: newest(st.alerts).map(clone), counts });
    }
    const m = /^\/api\/agent-platform\/alerts\/([^/]+)$/.exec(pathname);
    if (m && method === 'PATCH') {
      if (!admin) return err(403, '보안 경고는 고객사 관리자와 플랫폼 운영자만 보고 처리할 수 있습니다.');
      const x = st.alerts.find(a => a.id === decodeURIComponent(m[1]));
      if (!x) return err(404, '보안 경고를 찾을 수 없습니다.');
      if (!body || !['new', 'checking', 'done', 'ignored'].includes(body.state)) return err(422, '상태는 new(새 경고) · checking(확인 중) · done(처리 완료) · ignored(무시) 가운데 하나여야 합니다.');
      st.patches.push({ id: x.id, as: aid, body: clone(body) });
      const closed = s => s === 'done' || s === 'ignored', now = st.today + 'T10:20:00';
      const handled = closed(body.state) ? (closed(x.state) && x.handled_at ? x.handled_at : now) : '';
      Object.assign(x, { state: body.state, handled_at: handled, updated_at: now, updated_by: me }, typeof body.assignee === 'string' ? { assignee: body.assignee } : {},
        typeof body.memo === 'string' ? { memo: body.memo.trim() } : {});
      return ok({ alert: clone(x) });
    }
    if (pathname === '/api/agent-platform/ops/reset' && method === 'POST') {
      if (role !== 'operator') return err(403, '데모 초기화는 플랫폼 운영자(슈퍼관리자)만 할 수 있습니다.');
      st.resets++; st.runs = clone(first.runs); st.alerts = clone(first.alerts);
      return ok({ ok: true, runs: st.runs.length, alerts: st.alerts.length });
    }
    return err(404, 'stub');
  }
  const mine = p => p === '/api/agent-platform/ops' || p === '/api/agent-platform/ops/reset' || p.startsWith('/api/agent-platform/runs') || p.startsWith('/api/agent-platform/alerts');
  // node:http 요청에 붙이기: 처리했으면 true / plug into a node:http request; true when handled
  function http(req, res, url) {
    if (!mine(url.pathname)) return false;
    let raw = '';
    req.setEncoding('utf8');
    req.on('data', c => { raw += c; });
    req.on('end', () => {
      let body;
      try { body = raw ? JSON.parse(raw) : undefined; } catch (e) { body = undefined; }
      const r = handle(req.method, url.pathname, url.searchParams, body);
      res.writeHead(r.status, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify(r.body));
    });
    return true;
  }
  return { st, handle, http, aggregate };
}

module.exports = { createFakeStore, createFakeOps, SEED_FILE, MSG, speed };
