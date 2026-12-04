// 그룹웨어 에이전트 축 · API 연결 승인 화면(2026-12-04, docs/widget-agent.md 17절) — 목업의 접근 권한 카드(요청자 · 관리자, p_gw)와
// 리소스 관리 › 그룹웨어 에이전트 오른쪽 칸(승인 대기 · 승인한 연결 · 반려한 연결, 액션 모드 카드는 관리 센터로 옮겨 감). 순수 함수(권한 불러오기 ·
// 저장 파생)는 node:vm 에서 서버 group_map 의 JS 판과 맞추고, 화면 흐름은 목업 전체 + 어댑터를 가짜 원점에 올린 격리 브라우저에서 돌린다
// (네트워크는 전부 스텁). / The groupware agent axis and the API connection approval screen (2026-12-04): the access card (requester and
// admin, p_gw) and the Resource Management › Groupware right pane (pending, approved, rejected; the action-mode card moved to the Admin
// Center). Pure functions run in node:vm against a JS port of the server's group_map; screen flows run the whole mockup + adapter on a
// fake origin in an isolated browser with every request stubbed.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { chromium } = require('playwright');
const mockup = fs.readFileSync(path.join(__dirname, '../frontend/ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
const adapter = fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8').replace(/\r\n/g, '\n');
function fn(name) {   // 목업 IIFE 안의 2칸 들여쓰기 함수 / a two-space indented function inside the mockup IIFE
  const start = mockup.indexOf('  function ' + name + '(');
  assert.ok(start >= 0, name);
  const end = mockup.indexOf('\n', start);
  return /}\s*$/.test(mockup.slice(start, end)) ? mockup.slice(start, end) : mockup.slice(start, mockup.indexOf('\n  }', start) + 4);
}
function line(rx) { const m = mockup.match(rx); assert.ok(m, String(rx)); return m[0]; }
function plain(v) { return JSON.parse(JSON.stringify(v)); }
function rng(seed) {   // 결정적 난수(mulberry32) / deterministic PRNG
  return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

/* ── 권한 카드 순수 함수 / the access card's pure functions ── */
function permContext() {
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext([
    "var PG_FLAT=[{key:'groupware', rows:[{lv:0, name:'그룹웨어 에이전트', node:'p_gw', level:0}]}];",
    line(/^ {2}const isGwNode = .*$/m).replace(/^ {2}const /, 'var '),
    ['levelsFor', 'gwChainLevel', 'deriveGwPerms', 'pgCardSig'].map(fn).join('\n'),
    'function setLevel(v){ PG_FLAT[0].rows[0].level=v; }',
  ].join('\n'), ctx);
  return ctx;
}
/* access.group_map 의 JS 판(m_res › p_gw, 그 밖 노드는 무관) / a JS port of access.group_map on m_res › p_gw */
const KIDS = { m_res: ['p_know', 'p_gw'] };
function descendants(n) { return [n].concat(...(KIDS[n] || []).map(descendants)); }
function serverLevel(g) {
  const m = {};
  (g.grants || []).forEach(gr => { const l = gr.action === 'manage' ? 2 : 1; descendants(gr.node).forEach(n => { if ((m[n] || 0) < l) m[n] = l; }); });
  (g.exceptions || []).forEach(ex => {
    if (ex.type === 'exclude') descendants(ex.node).forEach(n => { m[n] = 0; });
    else if (ex.type === 'manage') m[ex.node] = 2;
    else if ((m[ex.node] || 0) < 1) m[ex.node] = 1;
  });
  return m.p_gw || 0;
}

test('the groupware card offers requester/admin, the RM tab gate is p_gw, and load/derive round-trip through group_map', () => {
  const c = permContext();
  assert.deepEqual(Array.from(c.levelsFor(c.PG_FLAT[0], c.PG_FLAT[0].rows[0])), ['요청자', '관리자']);
  assert.ok(line(/const RM_TAB_DOM=\{[^}]*\}/).includes("groupware:'p_gw'"));
  assert.ok(c.isGwNode('p_gw') && !c.isGwNode('p_auto') && !c.isGwNode('m_res'));
  // 고정 경우 / fixed cases
  c.setLevel(1);
  assert.deepEqual(plain(c.deriveGwPerms([], [])), { grants: [{ node: 'p_gw', action: 'manage' }], exceptions: [] });
  assert.deepEqual(plain(c.deriveGwPerms([{ node: 'm_res', action: 'manage' }], [])), { grants: [], exceptions: [] });   // 이미 내려온다 / already inherited
  assert.deepEqual(plain(c.deriveGwPerms([{ node: 'm_res', action: 'manage' }], [{ node: 'm_res', type: 'exclude' }])),
    { grants: [], exceptions: [{ node: 'p_gw', type: 'manage' }] });   // 차단 예외 아래 = 예외로만 / under an exclude, only an exception lifts it
  c.setLevel(0);
  assert.deepEqual(plain(c.deriveGwPerms([{ node: 'm_res', action: 'manage' }], [])), { grants: [], exceptions: [{ node: 'p_gw', type: 'exclude' }] });
  assert.deepEqual(plain(c.deriveGwPerms([{ node: 'p_gw', action: 'manage' }], [])), { grants: [], exceptions: [] });   // 옛 p_gw grant 는 저장 필터가 걷는다 / the save filter strips it
  // 무작위 그룹 400개: 불러온 등급 = group_map, 저장 파생 뒤 서버 등급 = 고른 등급 / 400 random groups: load = group_map, derive → the chosen level
  const r = rng(20261204), nodes = ['m_res', 'p_gw', 'p_know'], pick = a => a[Math.floor(r() * a.length)];
  for (let i = 0; i < 400; i++) {
    const grants = [], exceptions = [];
    for (let k = Math.floor(r() * 3); k > 0; k--) grants.push({ node: pick(nodes), action: pick(['view', 'manage']) });
    for (let k = Math.floor(r() * 3); k > 0; k--) exceptions.push({ node: pick(nodes), type: pick(['exclude', 'manage', 'view']) });
    assert.equal(c.gwChainLevel(grants, exceptions), serverLevel({ grants, exceptions }));
    const want = r() < 0.5 ? 1 : 0;
    c.setLevel(want);
    const d = c.deriveGwPerms(grants, exceptions);
    const saved = { grants: grants.filter(g => g.node !== 'p_gw').concat(plain(d.grants)), exceptions: exceptions.filter(e => e.node !== 'p_gw').concat(plain(d.exceptions)) };
    assert.equal(serverLevel(saved) >= 2 ? 1 : 0, want, JSON.stringify({ grants, exceptions, want }));
  }
});

test('the action-mode card is gone from the groupware pane and every new label has an EN entry', () => {
  const body = fn('renderRmGwSettings');
  assert.ok(!/data-rmgwtoggle|smart-actions|sm-grid/.test(body));   // 화면의 '액션 모드' 글이 없는지는 화면 흐름에서 / the rendered text is checked in the flow test
  assert.ok(body.includes('rmGwApHtml()'));
  assert.ok(!/rmGwLoad\(|RM_GW_ICONS|data-rmgwtoggle/.test(mockup));   // 옮겨 간 액션 모드 코드가 남지 않았다 / no leftover action-mode code
  const a = adapter.indexOf('const AI365_KO2EN = {'), b = adapter.indexOf('\n};', a);
  const en = vm.runInNewContext('(' + adapter.slice(a + 'const AI365_KO2EN = '.length, b + 2) + ')');
  ['요청자', '관리자', 'API 연결 승인', '승인 대기', '승인한 연결', '반려한 연결', '승인 대기 중인 연결이 없습니다', '승인한 연결이 없습니다', '요청 시각', '사유',
    '적지 않음', '승인한 사람', '승인 시각', '반려한 사람', '반려 시각', '반려 사유', '반려 사유(선택)', '반려하기', '마지막 호출', '자동 승인', '사용 중', '꺼짐',
    '다시 연결 필요', '인증 없음', '승인', '반려', '그룹웨어 에이전트', '승인 목록을 불러오는 중…', '승인 목록을 불러오지 못했습니다',
    '그룹웨어 사용은 모두 가능합니다. 관리자는 리소스 관리의 그룹웨어 화면을 보고 API 연결 요청을 승인합니다.']
    .forEach(k => assert.ok(k in en, 'EN key for ' + k));
});

/* ── 화면 흐름 / screen flows ── */
const ORIGIN = 'http://gw.test';
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>');
const PEND = { id: 'pc_aaaaaaaaaaaa', name: 'ERP 매출', owner: '7', host: 'erp.example.com', auth_type: 'bearer', description: '지점별 매출 위젯', reason: '매출 위젯에 씁니다',
  requested_at: '2026-12-04T09:10:00', state: 'pending', decided_by: '', decided_at: '', auto: false, reject_reason: '', status: 'ok', last_ok_at: '2026-12-04T09:10:00',
  last_error: '', requester: { name: '강수아', dept: '인사총무' } };
const APPR = Object.assign({}, PEND, { id: 'pc_bbbbbbbbbbbb', name: '날씨 API', host: 'weather.example.com:8443', state: 'active', decided_by: '김관리', decided_at: '2026-12-03T15:00:00', reason: '' });
const AUTO = Object.assign({}, APPR, { id: 'pc_cccccccccccc', name: '슈퍼 연결', owner: '', auto: true, decided_by: '', requester: { name: '슈퍼관리자', dept: '' }, status: 'auth' });
const REJ = Object.assign({}, PEND, { id: 'pc_dddddddddddd', name: '반려 API', state: 'rejected', decided_by: '김관리', decided_at: '2026-12-04T08:00:00', reject_reason: '외부 반출 금지' });
const PVTREE = [{ id: 'm_res', label: '리소스 센터', kind: 'menu', children: [{ id: 'p_know', label: '지식 관리', kind: 'page', children: [] },
  { id: 'p_data', label: '데이터 분석', kind: 'page', children: [] }, { id: 'p_gw', label: '그룹웨어 에이전트', kind: 'page' },
  { id: 'p_auto', label: '업무 자동화', kind: 'page', children: [] }] }, { id: 'm_admin', label: '관리 센터', kind: 'menu', children: [] }];
let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });
async function app(t, opts) {
  const o = Object.assign({ groups: [], members: [], teams: [], effective: {}, lists: { pending: [PEND], approved: [APPR, AUTO], rejected: [REJ] } }, opts || {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  t.after(() => page.close());
  const errors = [], calls = [], puts = [], dialogs = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => { dialogs.push(d.message()); d.accept(); });
  await page.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), method = req.method(), p = url.pathname;
    const json = (obj, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(obj) });
    if (url.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: adapter });
    if (p === '/api/access/bootstrap') return json({ pvtree: PVTREE, groups: o.groups, members: o.members, teams: o.teams });
    if (p === '/api/access/groups' && method === 'PUT') { puts.push(JSON.parse(req.postData())); return json({ ok: true }); }
    const eff = /^\/api\/access\/effective\/(\d+)$/.exec(p);
    if (eff) return json(o.effective[eff[1]] || { super: false, menus: {}, nodes: {}, mgmt: {}, read: {} });
    if (p.indexOf('/api/groupware/api-connections') === 0) {
      const body = req.postData() ? JSON.parse(req.postData()) : null;
      calls.push({ method: method, path: p, query: url.search, body: body });
      if (method === 'GET') return json(o.lists);
      return json({ ok: true, connection: {} });
    }
    if (p.startsWith('/api/')) return json({ detail: 'stub' }, 404);
    return route.abort();
  });
  await page.goto(ORIGIN + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => Array.isArray(window.AI365_ORG_GROUPS) && typeof window.AI365_setActingUser === 'function', null, { timeout: 10000 });
  return { page, errors, calls, puts, dialogs };
}
async function until(fn) { for (let i = 0; i < 400 && !(await fn()); i++) await new Promise(r => setTimeout(r, 50)); assert.ok(await fn()); }
async function rmGroupware(page) {   // 리소스 관리 → 그룹웨어 에이전트 탭 / Resource management → the groupware tab
  await page.evaluate(() => { openResourceCenter(); document.getElementById('rcManageBtn').click(); });
  await page.click('#rmTabs [data-rmtab="groupware"]');
  await page.waitForSelector('#rmGwSettings .gwap-sec');
}

test('the groupware pane lists pending, approved and rejected (host only) and sends approve, reject with a reason, on/off and a confirmed delete', async t => {
  const { page, errors, calls, dialogs } = await app(t);
  await rmGroupware(page);
  const pane = page.locator('#rmGwSettings');
  assert.equal(await pane.getByText('액션 모드').count(), 0);
  const secs = await page.$$eval('#rmGwSettings .gwap-sec-t', els => els.map(e => e.textContent.replace(/\s+/g, ' ').trim()));
  assert.deepEqual(secs, ['승인 대기1', '승인한 연결2', '반려한 연결1']);
  const pend = pane.locator('[data-gwap-row="pc_aaaaaaaaaaaa"]');
  for (const s of ['ERP 매출', 'erp.example.com', '강수아 · 인사총무', '12/04 09:10', '매출 위젯에 씁니다', '지점별 매출 위젯']) assert.match(await pend.textContent(), new RegExp(s));
  const auto = pane.locator('[data-gwap-row="pc_cccccccccccc"]');
  assert.match(await auto.textContent(), /자동 승인/);
  assert.match(await auto.textContent(), /다시 연결 필요/);
  assert.match(await pane.locator('[data-gwap-row="pc_bbbbbbbbbbbb"]').textContent(), /김관리.*12\/03 15:00/);
  assert.equal(await pane.locator('[data-gwap-row="pc_dddddddddddd"]').count(), 0);   // 반려한 연결은 접혀 있다 / folded
  await page.click('[data-gwap-fold]');
  assert.match(await pane.locator('[data-gwap-row="pc_dddddddddddd"]').textContent(), /외부 반출 금지/);
  // 승인 / approve
  await page.click('[data-gwap-approve="pc_aaaaaaaaaaaa"]');
  await until(() => calls.some(c => c.method === 'POST' && /approve$/.test(c.path)));
  assert.deepEqual(calls.find(c => /approve$/.test(c.path)).body, { acting_user_id: '' });
  // 반려(사유) / reject with a reason
  await page.waitForSelector('[data-gwap-reject="pc_aaaaaaaaaaaa"]:not([disabled])');
  await page.click('[data-gwap-reject="pc_aaaaaaaaaaaa"]');
  await page.fill('#gwapRejIn', '보안 검토가 필요합니다');
  await page.click('[data-gwap-rejgo="pc_aaaaaaaaaaaa"]');
  await until(() => calls.some(c => /reject$/.test(c.path)));
  assert.deepEqual(calls.find(c => /reject$/.test(c.path)).body, { acting_user_id: '', reason: '보안 검토가 필요합니다' });
  // 끄기 / switch off
  await page.waitForSelector('[data-gwap-toggle="pc_bbbbbbbbbbbb"]:not([disabled])');
  await page.click('[data-gwap-row="pc_bbbbbbbbbbbb"] .sm-sw');
  await until(() => calls.some(c => /toggle$/.test(c.path)));
  assert.deepEqual(calls.find(c => /toggle$/.test(c.path)).body, { acting_user_id: '', enabled: false });
  // 삭제(확인) / delete (confirmed)
  await page.waitForSelector('[data-gwap-del="pc_bbbbbbbbbbbb"]:not([disabled])');
  await page.click('[data-gwap-del="pc_bbbbbbbbbbbb"]');
  await until(() => calls.some(c => c.method === 'DELETE'));
  assert.equal(calls.find(c => c.method === 'DELETE').path, '/api/groupware/api-connections/pc_bbbbbbbbbbbb');
  assert.match(dialogs[0], /날씨 API/);
  assert.ok(calls.filter(c => c.method === 'GET').length >= 5);   // 결정마다 다시 읽는다 / reloaded after each decision
  assert.deepEqual(errors, []);
});

test('the groupware tab follows p_gw: a requester never sees it, an admin of p_gw only enters Resource management on that tab', async t => {
  const gwOnly = { super: false, menus: { m_res: true }, nodes: { p_gw: 2 }, mgmt: { p_gw: true }, read: { p_gw: true } };
  const autoOnly = { super: false, menus: { m_res: true }, nodes: { p_auto: 2 }, mgmt: { p_auto: true }, read: { p_auto: true } };
  const { page, errors, calls } = await app(t, { effective: { 5: gwOnly, 6: autoOnly } });
  const tabs = () => page.$$eval('#rmTabs .rm-tab', els => els.filter(e => e.style.display !== 'none').map(e => e.dataset.rmtab));
  await page.evaluate(() => window.AI365_setActingUser(6));   // 업무 자동화 관리자 = 그룹웨어 탭 없음 / an automation manager: no groupware tab
  await until(() => page.evaluate(() => !!window.AI365_EFFECTIVE && window.AI365_EFFECTIVE.mgmt && window.AI365_EFFECTIVE.mgmt.p_auto));
  await page.evaluate(() => { openResourceCenter(); document.getElementById('rcManageBtn').click(); });
  assert.deepEqual(await tabs(), ['auto']);
  await page.evaluate(() => window.AI365_setActingUser(5));   // 그룹웨어 관리자 = 그 탭만, 승인 목록을 새 신원으로 / a groupware admin: that tab only, reloaded as them
  await until(() => page.evaluate(() => !!window.AI365_EFFECTIVE && window.AI365_EFFECTIVE.mgmt && window.AI365_EFFECTIVE.mgmt.p_gw));
  await until(async () => JSON.stringify(await tabs()) === '["groupware"]');
  await until(() => calls.some(c => c.method === 'GET' && c.query === '?acting_user_id=5'));
  await page.evaluate(() => window.AI365_setActingUser(7));   // 요청자 = 리소스 관리 버튼도 없다 / a requester: no Resource management at all
  await until(() => page.evaluate(() => !!window.AI365_EFFECTIVE && !window.AI365_EFFECTIVE.super));
  await until(() => page.evaluate(() => getComputedStyle(document.getElementById('rcManageBtn')).display === 'none'));
  assert.deepEqual(errors, []);
});

test('the access card loads and saves requester/admin on p_gw (grant, or an exclude under an inherited m_res manage)', async t => {
  const autoMgr = { id: 'og7', name: '팀장', desc: '검증', memberIds: [7], teams: [], menus: ['m_home', 'm_chat', 'm_res'],
    grants: [{ node: 'p_auto', action: 'manage' }, { node: 'p_gw', action: 'manage' }], exceptions: [] };
  const ceo = { id: 'og8', name: '대표 그룹', desc: '검증', memberIds: [7], teams: [], menus: ['m_home', 'm_chat', 'm_res'], grants: [{ node: 'm_res', action: 'manage' }], exceptions: [] };
  const plainGroup = { id: 'og9', name: '요청자 그룹', desc: '검증', memberIds: [7], teams: [], menus: ['m_home', 'm_chat', 'm_res'], grants: [{ node: 'p_know', action: 'view' }], exceptions: [] };
  const { page, errors, puts } = await app(t, { groups: [autoMgr, ceo, plainGroup], members: [{ no: 7, name: '강수아', dept: '인사총무', grade: '사원', empno: 7, email: '' }], teams: ['인사총무'] });
  const card = '#pgStep2 .pg-acc:has(.pg-acc-title:text-is("그룹웨어 에이전트"))';
  const openEdit = async gid => {
    await page.evaluate(() => { document.getElementById('navPerm').click(); document.querySelector('[data-hubcard="access"]').click(); });
    await page.click('#pgGroupList [data-gid="' + gid + '"]');
    await page.click('#pgEditBtn');
    await page.click('#pgNext');
    await page.click(card + ' [data-acc-head]');
  };
  const level = () => page.$eval(card + ' .pg-lvopt.is-on', e => e.textContent);
  const save = async () => {
    const n = puts.length;
    await page.click('#pgNext'); await page.click('#pgNext');
    await until(() => puts.length > n);
  };
  const gwOf = (gid) => { const g = puts[puts.length - 1].groups.find(x => x.id === gid); return { grants: g.grants.filter(x => x.node === 'p_gw'), exceptions: g.exceptions.filter(x => x.node === 'p_gw'), all: g.grants }; };
  // 이관된 팀장 = 관리자, 요청자로 내리면 p_gw grant 가 빠지고 업무 자동화는 그대로 / the migrated lead is admin; lowering drops only p_gw
  await openEdit('og7');
  assert.equal(await level(), '관리자');
  assert.match(await page.textContent(card), /그룹웨어 사용은 모두 가능합니다/);
  await page.click(card + ' [data-lvl="0"]');
  await save();
  let g = gwOf('og7');
  assert.deepEqual([g.grants, g.exceptions, g.all], [[], [], [{ node: 'p_auto', action: 'manage' }]]);
  // 요청자 그룹 → 관리자 = p_gw manage grant / a requester group made admin
  await openEdit('og9');
  assert.equal(await level(), '요청자');
  await page.click(card + ' [data-lvl="1"]');
  await save();
  assert.deepEqual(gwOf('og9').grants, [{ node: 'p_gw', action: 'manage' }]);
  // m_res 관리 그룹 = 관리자로 보이고, 요청자로 = p_gw 차단 예외 / an m_res manager loads as admin; requester = a p_gw exclude
  await openEdit('og8');
  assert.equal(await level(), '관리자');
  await page.click(card + ' [data-lvl="0"]');
  await save();
  g = gwOf('og8');
  assert.deepEqual([g.grants, g.exceptions], [[], [{ node: 'p_gw', type: 'exclude' }]]);
  // 바꾸지 않은 저장은 p_gw 를 건드리지 않는다 / an untouched save leaves p_gw alone
  await openEdit('og9');
  await save();
  assert.deepEqual(gwOf('og9').grants, [{ node: 'p_gw', action: 'manage' }]);
  assert.deepEqual(errors, []);
});
