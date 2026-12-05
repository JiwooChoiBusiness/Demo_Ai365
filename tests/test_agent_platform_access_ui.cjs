// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_access_ui.cjs
// AI Agent 플랫폼 접근 수준(2026-12-04 사용자 결정): 관리 센터 › 접근 권한 설정 'AI Agent 플랫폼' 카드(차단 / 사용자 / 개발자 / 관리자 = 메뉴 m_aplat · 축 p_aplat),
// 실효 권한 조회의 단계 표시, 홈 [AI Agent] 아이콘 잠금(m_aplat) · 보기 사용자 전환 때 다시 읽기, 플랫폼의 역할(서버 /api/agent-platform/role)에 따른 메뉴 ·
// 안내 · 읽기 전용 사용자 권한 · 화면 코딩 에이전트의 acting_user_id. 순수 함수(불러오기 · 저장 파생)는 node:vm 에서 서버 group_map 의 JS 판과 맞추고,
// 화면 흐름은 목업 + 어댑터 + 플랫폼을 가짜 원점에 올린 격리 브라우저에서 돌린다(네트워크 · Gemini 없음, API 는 전부 스텁).
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_access_ui.cjs
// The AI Agent platform access levels (user decision 2026-12-04): the 'AI Agent platform' card (blocked / user / developer / admin = the m_aplat
// menu and the p_aplat axis), the level in the effective-permission preview, the home [AI Agent] icon lock (m_aplat) and the reload on a
// view-as switch, and the platform's role-driven nav, notices, read-only user rights and the screen agent's acting_user_id. Pure functions
// run in node:vm against a JS port of the server's group_map; screen flows run the mockup, adapter and platform on a fake origin with every
// API stubbed (no network, no Gemini).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const mockup = fs.readFileSync(path.join(ROOT, 'frontend/ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
const adapter = fs.readFileSync(path.join(ROOT, 'static/adapter.js'), 'utf8').replace(/\r\n/g, '\n');
const platform = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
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

/* ── 편집기 카드의 순수 함수 / the editor card's pure functions ── */
function permContext() {
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext([
    "var PG_FLAT=[{key:'aplat', rows:[{lv:0, name:'AI Agent 플랫폼', node:'p_aplat', level:0}]}];",
    "var PG_MENUS=[{label:'관리 센터', node:'m_admin', on:false}, {label:'Agentic', node:'m_agentic', on:false}];",
    line(/^ {2}const isAplatNode = .*$/m).replace(/^ {2}const /, 'var '),
    ['levelsFor', 'aplatChainLevel', 'aplatStage', 'aplatCardStage', 'deriveAplatPerms', 'pgMenusFromToggles', 'pgCardSig'].map(fn).join('\n'),
    'function setStage(v){ PG_FLAT[0].rows[0].level=v; }',
  ].join('\n'), ctx);
  return ctx;
}
/* access.group_map + 메뉴 게이트의 JS 판(m_aplat › p_aplat, m_res › p_know) → 플랫폼 단계 0 차단 · 1 사용자 · 2 개발자 · 3 관리자
   a JS port of access.group_map and the menu gate → the platform stage */
const KIDS = { m_aplat: ['p_aplat'], m_res: ['p_know'] };
function descendants(n) { return [n].concat(...(KIDS[n] || []).map(descendants)); }
function groupMap(g) {
  const m = {};
  (g.grants || []).forEach(gr => { const l = gr.action === 'manage' ? 2 : 1; descendants(gr.node).forEach(n => { if ((m[n] || 0) < l) m[n] = l; }); });
  (g.exceptions || []).forEach(ex => {
    if (ex.type === 'exclude') descendants(ex.node).forEach(n => { m[n] = 0; });
    else if (ex.type === 'manage') m[ex.node] = 2;
    else if ((m[ex.node] || 0) < 1) m[ex.node] = 1;
  });
  return m;
}
function serverStage(groups) {   // 합집합 뒤 메뉴 게이트(access._effective_union) → access.platform_role / union, then the menu gate, then platform_role
  const menus = new Set();
  groups.forEach(g => (g.menus || []).forEach(x => menus.add(x)));
  if (!menus.has('m_aplat')) return 0;
  return 1 + Math.max(0, ...groups.map(g => groupMap(g).p_aplat || 0));
}

test('the platform card offers four levels and load/derive round-trip through group_map, the menu gate and the union', () => {
  const c = permContext();
  assert.deepEqual(Array.from(c.levelsFor(c.PG_FLAT[0], c.PG_FLAT[0].rows[0])), ['차단', '사용자', '개발자', '관리자']);
  assert.ok(c.isAplatNode('m_aplat') && c.isAplatNode('p_aplat') && !c.isAplatNode('p_gw') && !c.isAplatNode('m_admin'));
  // 고정 경우 / fixed cases
  const base = ['m_home', 'm_chat', 'm_res'];
  assert.equal(c.aplatStage(base, [{ node: 'p_aplat', action: 'manage' }], []), 0);                 // 메뉴 없는 부여 = 차단 / a grant without the menu
  assert.equal(c.aplatStage(base.concat('m_aplat'), [], []), 1);
  assert.equal(c.aplatStage(base.concat('m_aplat'), [{ node: 'p_aplat', action: 'view' }], []), 2);
  assert.equal(c.aplatStage(base.concat('m_aplat'), [{ node: 'm_aplat', action: 'manage' }], []), 3);
  assert.equal(c.aplatStage(base.concat('m_aplat'), [{ node: 'p_aplat', action: 'manage' }], [{ node: 'm_aplat', type: 'exclude' }]), 1);
  c.setStage(0); assert.deepEqual(plain(c.deriveAplatPerms()), { grants: [], exceptions: [] }); assert.deepEqual(Array.from(c.pgMenusFromToggles(base)), base);
  c.setStage(1); assert.deepEqual(plain(c.deriveAplatPerms()), { grants: [], exceptions: [] }); assert.deepEqual(Array.from(c.pgMenusFromToggles(base)), base.concat('m_aplat'));
  c.setStage(2); assert.deepEqual(plain(c.deriveAplatPerms()), { grants: [{ node: 'p_aplat', action: 'view' }], exceptions: [] });
  c.setStage(3); assert.deepEqual(plain(c.deriveAplatPerms()), { grants: [{ node: 'p_aplat', action: 'manage' }], exceptions: [] });
  // 무작위 그룹 500개: 불러온 단계 = 서버, 저장 뒤 서버 단계 = 고른 단계, 차단으로 저장한 그룹은 다른 그룹의 메뉴와 합쳐도 단계를 올리지 않는다
  // 500 random groups: load = server; after the save the server stage is the chosen one; a group saved as blocked never raises another group's stage
  const r = rng(20261204), nodes = ['m_aplat', 'p_aplat', 'm_res', 'p_know'], pick = a => a[Math.floor(r() * a.length)];
  const runnerOnly = { menus: base.concat('m_aplat'), grants: [], exceptions: [] };
  for (let i = 0; i < 500; i++) {
    const menus = r() < 0.5 ? base.concat('m_aplat') : base.slice(), grants = [], exceptions = [];
    if (r() < 0.3) menus.push('m_coll');
    for (let k = Math.floor(r() * 3); k > 0; k--) grants.push({ node: pick(nodes), action: pick(['view', 'manage']) });
    for (let k = Math.floor(r() * 3); k > 0; k--) exceptions.push({ node: pick(nodes), type: pick(['exclude', 'manage', 'view']) });
    const g = { menus, grants, exceptions };
    assert.equal(c.aplatStage(menus, grants, exceptions), serverStage([g]), JSON.stringify(g));
    const want = Math.floor(r() * 4);
    c.setStage(want);
    const d = c.deriveAplatPerms();
    const saved = { menus: Array.from(c.pgMenusFromToggles(menus)), grants: grants.filter(x => !c.isAplatNode(x.node)).concat(plain(d.grants)),
      exceptions: exceptions.filter(x => !c.isAplatNode(x.node)).concat(plain(d.exceptions)) };
    assert.equal(serverStage([saved]), want, JSON.stringify({ g, want }));
    assert.equal(c.aplatStage(saved.menus, saved.grants, saved.exceptions), want);                   // 다시 열어도 같은 단계 / reopening shows the same stage
    assert.equal(serverStage([saved, runnerOnly]), Math.max(want, 1), JSON.stringify({ g, want }));   // 합집합 = 최대 / the union is the max
    assert.equal(saved.menus.includes('m_coll'), menus.includes('m_coll'));                           // 다른 메뉴는 그대로 / other menus are kept
  }
});

test('every new label has an EN entry and the platform page carries no role switch and no dashes', () => {
  const a = adapter.indexOf('const AI365_KO2EN = {'), b = adapter.indexOf('\n};', a);
  const en = vm.runInNewContext('(' + adapter.slice(a + 'const AI365_KO2EN = '.length, b + 2) + ')');
  ['AI Agent 플랫폼', '차단', '사용자', '개발자', '관리자', '메뉴',
    '정하지 않은 사람은 들어가지 못합니다. 사용자는 허용된 에이전트를 실행하고, 개발자는 에이전트를 만들고, 관리자는 API와 권한을 관리합니다.',
    'AI Agent 플랫폼에 들어갈 수 있는 사용자가 없습니다.', '(정하지 않은 사람은 들어가지 못합니다)'].forEach(k => assert.ok(k in en, 'EN key for ' + k));
  assert.equal(en['AI Agent 플랫폼'], 'AI Agent platform');
  assert.equal(en['개발자'], 'Developer');
  assert.ok(!/viewAs|VIEWERS|ROLE_WHERE|data-chg="viewas"|보기 역할을|에서 바꿔 보세요/.test(platform));
  assert.ok(!/[–—]/.test(platform));   // 줄표 없음 / no en or em dash
  assert.ok(!/data-chg="right"|data-chg="role"|CHG\.right|CHG\.role/.test(platform));   // 사람별 세부 스위치 없음 / no per-person switches
});

/* ── 화면 흐름 / screen flows ── */
const ORIGIN = 'http://aplat.test';
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script></body>');
const PVTREE = [
  { id: 'm_home', label: '홈', kind: 'menu' }, { id: 'm_chat', label: '채팅', kind: 'menu' },
  { id: 'm_res', label: '리소스 센터', kind: 'menu', children: [{ id: 'p_know', label: '지식 관리', kind: 'page', children: [] },
    { id: 'p_data', label: '데이터 분석', kind: 'page', children: [] }, { id: 'p_gw', label: '그룹웨어 에이전트', kind: 'page' },
    { id: 'p_auto', label: '업무 자동화', kind: 'page', children: [] }] },
  { id: 'm_admin', label: '관리 센터', kind: 'menu' }, { id: 'm_agentic', label: 'Agentic', kind: 'menu' },
  { id: 'm_aplat', label: 'AI Agent 플랫폼', kind: 'menu', children: [{ id: 'p_aplat', label: 'AI Agent 플랫폼', kind: 'page' }] }];
const MEMBERS = [{ no: 7, name: '강수아', dept: '인사총무', grade: '사원', empno: 7, email: '' }, { no: 5, name: '윤하람', dept: 'AI 파트', grade: '선임', empno: 5, email: '' }];
const MENUS = ['m_home', 'm_chat', 'm_res'];
const EFF = {   // 보기 사용자 전환용 서버 실효 권한(스텁) / stubbed server effective permissions for view-as switches
  7: { super: false, menus: { m_home: true, m_chat: true, m_res: true, m_aplat: true }, nodes: {}, mgmt: {}, read: {} },
  5: { super: false, menus: { m_home: true, m_chat: true, m_res: true, m_aplat: true }, nodes: { p_aplat: 1 }, mgmt: {}, read: {} },
  8: { super: false, menus: { m_home: true, m_chat: true, m_res: true }, nodes: {}, mgmt: {}, read: {} },
};
const ROLES = { '': 'operator', 7: 'runner', 5: 'developer', 9: 'admin', 8: 'none' };   // 스텁 서버의 역할 / the stub server's roles
const PREVIEW = {
  tree: PVTREE, teams: [],
  people: [{ no: 7, name: '강수아', dept: '인사총무', groups: ['실행 그룹'] }, { no: 5, name: '윤하람', dept: 'AI 파트', groups: ['개발 그룹'] },
    { no: 9, name: '서도윤', dept: '기술운영파트', groups: ['관리 그룹'] }, { no: 8, name: '한지후', dept: 'PMO파트', groups: ['차단 그룹'] }],
  eff: {
    7: { menus: { m_home: true, m_res: true, m_aplat: true }, nodes: {}, mgmt: {}, read: {} },
    5: { menus: { m_home: true, m_res: true, m_aplat: true }, nodes: { p_aplat: { lvl: 1, src: ['개발 그룹'] } }, mgmt: {}, read: {} },
    9: { menus: { m_home: true, m_res: true, m_aplat: true }, nodes: { p_aplat: { lvl: 2, src: ['관리 그룹'] } }, mgmt: {}, read: {} },
    8: { menus: { m_home: true, m_res: true }, nodes: {}, mgmt: {}, read: {} },
  },
};
let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });
async function until(f, what) { for (let i = 0; i < 400; i++) { if (await f()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }

async function open(t, url, opts) {
  const o = Object.assign({ groups: [], roleFails: 0 }, opts || {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  const errors = [], puts = [], roleCalls = [], saBodies = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route('**/*', route => {
    const req = route.request(), u = new URL(req.url()), p = decodeURIComponent(u.pathname), method = req.method();
    const json = (d, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(d) });
    if (u.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: adapter });
    if (p === '/agent-platform') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: platform });
    if (p === '/api/access/bootstrap') return json({ pvtree: PVTREE, groups: o.groups, members: MEMBERS, teams: ['인사총무', 'AI 파트'] });
    if (p === '/api/access/groups' && method === 'PUT') { puts.push(JSON.parse(req.postData())); return json({ ok: true }); }
    if (p === '/api/access/preview') return json(PREVIEW);
    const eff = /^\/api\/access\/effective\/(\d+)$/.exec(p);
    if (eff) return json(EFF[eff[1]] || { super: false, menus: {}, nodes: {}, mgmt: {}, read: {} });
    if (p === '/api/agent-platform/role') {
      const aid = u.searchParams.get('acting_user_id') || '';
      roleCalls.push(aid);
      if (o.roleFails > 0) { o.roleFails--; return json({ detail: 'down' }, 500); }
      return json({ role: ROLES[aid] || 'none' });
    }
    if (p === '/api/agent-platform/screen-agent' && method === 'POST') {
      saBodies.push(JSON.parse(req.postData()));
      return route.fulfill({ status: 200, contentType: 'text/event-stream', body: 'event: thinking\ndata: {"round":1}\n\nevent: done\ndata: {"changed":false,"screen":"","summary":"바꾼 내용이 없습니다.","added":0,"removed":0}\n\n' });
    }
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ORIGIN + url);
  return { page, errors, puts, roleCalls, saBodies };
}
// 메뉴 순서 = 쓰기 · 만들기 · 관리 · 운영(2026-12-05 사용자 결정, '대화'(#chats)는 따로 본다) / the nav order: use, build, manage, operate ('#chats' checked apart)
const NAV_ROUTES = ['agents', 'dev', 'api-requests', 'apis', 'api-perm', 'users', 'security', 'sim', 'ops', 'runs', 'calls', 'denied', 'usage'];
const navRoutes = fr => fr.$$eval('#inav [data-act="go"]', (bs, all) => bs.map(b => (b.dataset.to || '').slice(1)).filter(x => all.includes(x)), NAV_ROUTES);

test('the editor card loads each level from menus and grants, saves menus plus one p_aplat grant, leaves an untouched card alone and starts new groups blocked', async t => {
  const grp = (id, name, platformMenu, grants) => ({ id, name, desc: '검증', memberIds: [7], teams: [], menus: MENUS.concat(platformMenu ? ['m_aplat'] : []),
    grants: [{ node: 'p_know', action: 'view' }].concat(grants), exceptions: [] });
  const groups = [grp('og1', '실행 그룹', true, []), grp('og2', '개발 그룹', true, [{ node: 'p_aplat', action: 'view' }]),
    grp('og3', '관리 그룹', true, [{ node: 'm_aplat', action: 'manage' }]), grp('og4', '차단 그룹', false, [{ node: 'p_aplat', action: 'manage' }])];
  const { page, puts } = await open(t, '/', { groups });
  await page.waitForFunction(() => Array.isArray(window.AI365_ORG_GROUPS) && window.AI365_ORG_GROUPS.length === 4, null, { timeout: 10000 });
  const card = '#pgStep2 .pg-acc:has(.pg-acc-title:text-is("AI Agent 플랫폼"))';
  const toList = async () => { await page.evaluate(() => { document.getElementById('navPerm').click(); document.querySelector('[data-hubcard="access"]').click(); }); };
  const openEdit = async gid => {
    await toList();
    await page.click('#pgGroupList [data-gid="' + gid + '"]');
    await page.click('#pgEditBtn');
    await page.click('#pgNext');
    await page.click(card + ' [data-acc-head]');
  };
  const level = () => page.$eval(card + ' .pg-lvopt.is-on', e => e.textContent);
  const save = async () => { const n = puts.length; await page.click('#pgNext'); await page.click('#pgNext'); await until(() => puts.length > n, 'PUT'); };
  const saved = gid => { const g = puts[puts.length - 1].groups.find(x => x.id === gid);
    return { menu: g.menus.includes('m_aplat'), aplat: g.grants.filter(x => /^[mp]_aplat$/.test(x.node)), ex: g.exceptions.filter(x => /^[mp]_aplat$/.test(x.node)), know: g.grants.filter(x => x.node === 'p_know') }; };
  // 불러오기: 메뉴만 = 사용자, 열람 = 개발자, 메뉴 노드 관리 = 관리자, 메뉴 없는 부여 = 차단 / load: menu only, view, menu-node manage, grant without the menu
  const loaded = {};
  for (const gid of ['og1', 'og2', 'og3', 'og4']) { await openEdit(gid); loaded[gid] = await level(); await page.click('#pgClose'); }
  assert.deepEqual(loaded, { og1: '사용자', og2: '개발자', og3: '관리자', og4: '차단' });
  await openEdit('og1');
  assert.match(await page.textContent(card), /정하지 않은 사람은 들어가지 못합니다/);
  assert.deepEqual(await page.$$eval(card + ' .pg-lvopt', bs => bs.map(b => b.textContent)), ['차단', '사용자', '개발자', '관리자']);
  // 사용자 → 관리자 = 메뉴 + p_aplat 관리 하나, 다른 축은 그대로 / user → admin: the menu plus one p_aplat manage, other axes kept
  await page.click(card + ' [data-lvl="3"]');
  await save();
  assert.deepEqual(saved('og1'), { menu: true, aplat: [{ node: 'p_aplat', action: 'manage' }], ex: [], know: [{ node: 'p_know', action: 'view' }] });
  // 그룹 상세(읽기 전용) 탭에도 단계 / the read-only group detail tab shows the level too
  await page.click('#pgDetailTabs [data-tab="AI Agent 플랫폼"]');
  assert.equal(await page.$eval('#pgDetailPerm .pg-lvpill', e => e.textContent), '관리자');
  // 관리자(메뉴 노드 관리) → 개발자 = 옛 m_aplat 부여를 걷고 p_aplat 열람 / admin via the menu node → developer: the old grant goes, one p_aplat view
  await openEdit('og3');
  await page.click(card + ' [data-lvl="2"]');
  await save();
  assert.deepEqual(saved('og3'), { menu: true, aplat: [{ node: 'p_aplat', action: 'view' }], ex: [], know: [{ node: 'p_know', action: 'view' }] });
  // 개발자 → 차단 = 메뉴와 부여를 모두 뺀다 / developer → blocked: the menu and the grant both go
  await openEdit('og2');
  await page.click(card + ' [data-lvl="0"]');
  await save();
  assert.deepEqual(saved('og2'), { menu: false, aplat: [], ex: [], know: [{ node: 'p_know', action: 'view' }] });
  // 바꾸지 않은 저장은 남은 부여도 메뉴도 건드리지 않는다 / an untouched save leaves the leftover grant and the menus alone
  await openEdit('og4');
  await save();
  assert.deepEqual(saved('og4'), { menu: false, aplat: [{ node: 'p_aplat', action: 'manage' }], ex: [], know: [{ node: 'p_know', action: 'view' }] });
  // 차단(남은 부여) → 사용자 = 메뉴만, 남은 부여는 걷는다 / blocked with a leftover grant → user: the menu only, the leftover goes
  await openEdit('og4');
  await page.click(card + ' [data-lvl="1"]');
  await save();
  assert.deepEqual(saved('og4'), { menu: true, aplat: [], ex: [], know: [{ node: 'p_know', action: 'view' }] });
  // 새 그룹은 차단으로 시작한다(정하지 않은 사람은 못 들어감), 개발자로 고르면 메뉴 + 열람 / a new group starts blocked; picking developer gives the menu and view
  for (const [name, pickLevel, want] of [['새 그룹 하나', null, { menu: false, aplat: [] }], ['새 그룹 둘', 2, { menu: true, aplat: [{ node: 'p_aplat', action: 'view' }] }]]) {
    await toList();
    await page.click('#pgListNewBtn');
    await page.fill('#pgName', name);
    await page.click('#pgNext');
    await page.click(card + ' [data-acc-head]');
    assert.equal(await level(), '차단');
    if (pickLevel != null) await page.click(card + ' [data-lvl="' + pickLevel + '"]');
    await page.click('#pgNext');
    await page.click('#pgStep3 .pg-u-row[data-uid="7"]');
    const n = puts.length;
    await page.click('#pgNext');
    await until(() => puts.length > n, 'PUT new group');
    const g = puts[puts.length - 1].groups.find(x => x.name === name);
    assert.deepEqual({ menu: g.menus.includes('m_aplat'), aplat: g.grants.filter(x => /^[mp]_aplat$/.test(x.node)) }, want, name);
  }
});

test('the effective-permission preview shows each person\'s platform level in the menu chip and lists who may enter', async t => {
  const { page } = await open(t, '/');
  await page.waitForFunction(() => typeof window.PV_render === 'function', null, { timeout: 10000 });
  await page.evaluate(() => { document.getElementById('navPerm').click(); document.querySelector('[data-hubcard="preview"]').click(); });
  await page.waitForSelector('#pvPlist [data-pvperson="5"]');
  const chip = () => page.$eval('#pvMain [data-pvaplat]', e => ({ off: e.classList.contains('off'), label: e.firstChild.nextSibling.textContent, stage: (e.querySelector('.pv-menu-stage') || { textContent: '' }).textContent }));
  const seen = {};
  for (const no of ['7', '5', '9', '8']) {
    await page.click('#pvPlist [data-pvperson="' + no + '"]');
    await until(async () => (await page.$eval('#pvMainHead', e => e.textContent)).includes(PREVIEW.people.find(p => String(p.no) === no).name), 'person ' + no);
    seen[no] = await chip();
  }
  assert.deepEqual(seen, { 7: { off: false, label: 'AI Agent 플랫폼', stage: '사용자' }, 5: { off: false, label: 'AI Agent 플랫폼', stage: '개발자' },
    9: { off: false, label: 'AI Agent 플랫폼', stage: '관리자' }, 8: { off: true, label: 'AI Agent 플랫폼', stage: '' } });
  // 리소스 기준: 'AI Agent 플랫폼' 한 줄(메뉴) → 들어갈 수 있는 사람과 단계, 정하지 않은 사람은 없다 / resource view: the platform row lists who may enter, with levels
  await page.click('#pgPreviewScroll [data-pvmode="resource"]');
  await page.click('#pvResTree [data-pvnode="p_aplat"]');
  assert.deepEqual(await page.$eval('#pvResTree [data-pvnode="p_aplat"]', b => [b.querySelector('.pv-nname').textContent, b.querySelector('.pv-kind').textContent]), ['AI Agent 플랫폼', '메뉴']);
  const rows = await page.$$eval('#pvResRight [data-pvaplatacc]', rs => rs.map(r => [r.dataset.pvaplatacc, r.querySelector('.pv-pill').textContent, (r.querySelector('.pv-acc-via') || { textContent: '' }).textContent]));
  assert.deepEqual(rows, [['7', '사용자', ''], ['5', '개발자', '개발 그룹'], ['9', '관리자', '관리 그룹']]);
  assert.equal(await page.$eval('#pvResRight .pv-resnode-path', e => e.textContent), 'AI Agent 플랫폼');
});

test('the home [AI Agent] icon follows m_aplat: a view-as switch reloads the open platform with as=, losing access goes home and blanks the frame', async t => {
  const { page, roleCalls } = await open(t, '/');
  await page.waitForSelector('#viewHome.active .quick-action[data-qa="agentplat"]');
  const locked = () => page.$eval('#viewHome .quick-action[data-qa="agentplat"]', b => b.classList.contains('qa-locked'));
  const src = () => page.$eval('#viewAgentPlat .ai365-ap-frame', f => f.getAttribute('src'));
  const activeView = () => page.$$eval('main.main > .view.active', vs => vs.map(v => v.id).join(','));
  const switchTo = async no => {
    await page.evaluate(n => window.AI365_setActingUser(n), no);
    await until(() => page.evaluate(n => n == null ? !!(window.AI365_EFFECTIVE && window.AI365_EFFECTIVE.super) : !!(window.AI365_EFFECTIVE && !window.AI365_EFFECTIVE.super && window.AI365_ACTING_USER && window.AI365_ACTING_USER.no === n), no), 'switch ' + no);
  };
  // 슈퍼관리자 = 열림, 주소에 as 없음, 플랫폼 운영자 / the super admin: open, no as=, the platform operator
  assert.equal(await locked(), false);
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  const fr = await (await page.waitForSelector('#viewAgentPlat .ai365-ap-frame')).contentFrame();
  await fr.waitForSelector('#inav .inav-foot');
  assert.equal(await src(), '/agent-platform?embed=1');
  assert.match(await fr.$eval('#inav .inav-foot', e => e.textContent), /내 역할 · 플랫폼 운영자/);
  assert.ok((await navRoutes(fr)).includes('users'));
  // 열어 둔 채 실행 사용자(7)로 → 새 번호로 다시 읽고 메뉴가 준다 / switching to a runner (7) while open reloads with the new number and trims the nav
  await switchTo(7);
  await until(async () => await src() === '/agent-platform?embed=1&as=7', 'src as=7');
  await until(async () => /실행 사용자/.test(await fr.$eval('#inav .inav-foot', e => e.textContent).catch(() => '')), 'runner nav');
  assert.deepEqual(await navRoutes(fr), ['agents']);   // 실행 사용자 = 쓰기 묶음만(2026-12-05) / runners: the use group only
  assert.equal(await activeView(), 'viewAgentPlat');
  // 정하지 않은 사람(8) → 아이콘 잠금, 홈으로, iframe 비움, 눌러도 · 직접 가도 안 열린다 / no level (8): locked, home, blank frame, neither a click nor a direct showView opens it
  await switchTo(8);
  await until(async () => await locked() && await activeView() === 'viewHome', 'locked + home');
  assert.equal(await src(), 'about:blank');
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await page.evaluate(() => showView('agentplat'));
  assert.equal(await activeView(), 'viewHome');
  assert.equal(await src(), 'about:blank');
  // 개발자(5) → 풀리고, 닫혀 있던 플랫폼은 열 때 새 번호로 / a developer (5): unlocked, and the closed platform opens with the new number
  await switchTo(5);
  await until(async () => !(await locked()), 'unlocked');
  assert.equal(await src(), 'about:blank');
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await until(async () => await src() === '/agent-platform?embed=1&as=5', 'src as=5');
  await until(async () => /에이전트 개발자/.test(await fr.$eval('#inav .inav-foot', e => e.textContent).catch(() => '')), 'developer nav');
  assert.deepEqual(await navRoutes(fr), ['agents', 'dev', 'api-requests', 'apis', 'sim', 'runs', 'calls', 'denied']);
  // 슈퍼관리자로 돌아오면 as 없이 / back to the super admin: no as=
  await switchTo(null);
  await until(async () => await src() === '/agent-platform?embed=1', 'src super');
  assert.equal(await locked(), false);
  assert.deepEqual(roleCalls.filter((x, i, a) => a.indexOf(x) === i), ['', '7', '5']);   // 8 은 플랫폼을 부르지 않았다 / 8 never loaded the platform
});

test('the platform follows the role from the server: menus per role, read-only rights, one notice for none, fail-closed on errors, and the screen agent sends acting_user_id', async t => {
  // 역할별 메뉴 · 맨 아래 내 역할 / the nav and the foot per role
  const want = {
    '': ['플랫폼 운영자', NAV_ROUTES], 9: ['고객사 관리자', NAV_ROUTES],
    5: ['에이전트 개발자', ['agents', 'dev', 'api-requests', 'apis', 'sim', 'runs', 'calls', 'denied']],
    7: ['실행 사용자', ['agents']],   // 쓰기 묶음만(2026-12-05) / the use group only
  };
  for (const [as, [roleName, routes]] of Object.entries(want)) {
    const { page, roleCalls } = await open(t, '/agent-platform' + (as ? '?as=' + as : ''));
    await page.waitForSelector('#inav .inav-foot');
    assert.deepEqual(await navRoutes(page), routes, as);
    assert.match(await page.$eval('#inav .inav-foot', e => e.textContent), new RegExp('내 역할 · ' + roleName));
    assert.equal(await page.$('#viewAs,#viewAsNav,[data-chg="viewas"]'), null);
    assert.deepEqual(roleCalls, [as]);
    if (as === '7') {   // 실행 사용자가 관리 화면으로 가면 관리 센터 안내 / a runner on an admin page is pointed at the Admin Center
      await page.evaluate(() => { location.hash = '#users'; });
      await until(async () => /수준을 받을 수 있습니다/.test(await page.$eval('#page', e => e.textContent)), 'no-access');
      const txt = await page.$eval('#page', e => e.textContent);
      assert.match(txt, /지금 내 역할은 실행 사용자입니다\. Ai365 관리 센터 › 접근 권한 설정에서 수준을 받을 수 있습니다\./);
      assert.doesNotMatch(txt, /보기 역할/);
      assert.equal(await page.evaluate(() => JSON.parse(sessionStorage.getItem('ai365-agent-platform')).viewer), undefined);   // 역할은 저장하지 않는다 / the role is never stored
    }
    if (as === '9') {   // 관리자: 사용자 권한은 읽기 전용(역할 기본값) / admin: user rights are read-only role defaults
      await page.evaluate(() => { location.hash = '#users'; });
      await page.waitForSelector('[data-act="user-sel"][data-id="u2"]');
      await page.click('[data-act="user-sel"][data-id="u2"]');
      await page.waitForSelector('[data-role-facts]');
      assert.deepEqual(await page.$$eval('[data-role-facts] dd', ds => ds.map(d => d.textContent)), ['에이전트 개발자', '개발 · 실행 · 조회 · 등록 · 수정 · 삭제', '게시 승인']);
      assert.match(await page.$eval('#page', e => e.textContent), /역할은 Ai365 관리 센터 › 접근 권한 설정에서 정합니다/);
      assert.equal(await page.$('#page [data-chg="right"], #page [data-chg="role"], #page input.sw[data-v="publish"]'), null);
    }
    await page.close();
  }
  // 정하지 않은 사람 = 안내 하나(메뉴 · 입력창 없음), 주소를 바꿔도 그대로 / no level: one notice, no nav or composer, even after a hash change
  {
    const { page } = await open(t, '/agent-platform?as=8');
    await page.waitForSelector('.gate[data-gate="none"]');
    assert.deepEqual(await page.evaluate(() => [document.querySelector('.gate h1').textContent, document.querySelector('.gate p').textContent, document.getElementById('inav').hidden, !!document.getElementById('q')]),
      ['AI Agent 플랫폼 접근 권한이 없습니다', 'Ai365 관리 센터 › 접근 권한 설정에서 받을 수 있습니다.', true, false]);
    await page.evaluate(() => { location.hash = '#agents'; });
    await page.waitForTimeout(150);
    assert.ok(await page.$('.gate[data-gate="none"]'));
    assert.equal(await page.$('#inav .inav-item'), null);
    await page.close();
  }
  // 역할을 못 받으면 막고(다시 시도 → 받으면 연다) / a failed lookup stays closed until a retry succeeds
  {
    const { page, roleCalls } = await open(t, '/agent-platform?as=7', { roleFails: 1 });
    await page.waitForSelector('.gate[data-gate="error"]');
    assert.deepEqual(await page.evaluate(() => [document.querySelector('.gate h1').textContent, document.getElementById('inav').hidden, !!document.getElementById('q')]),
      ['AI Agent 플랫폼 접근 권한을 확인하지 못했습니다', true, false]);
    await page.click('[data-act="role-retry"]');
    await page.waitForSelector('#inav .inav-foot');
    assert.match(await page.$eval('#inav .inav-foot', e => e.textContent), /실행 사용자/);
    assert.deepEqual(roleCalls, ['7', '7']);
    await page.close();
  }
  // 숫자가 아닌 as 는 서버에 묻지 않고 막는다(서버 공용 규약에서 숫자 아님 = 슈퍼관리자) / a non-numeric as is refused without asking the server
  {
    const { page, roleCalls } = await open(t, '/agent-platform?as=7abc');
    await page.waitForSelector('.gate[data-gate="error"]');
    assert.deepEqual([roleCalls, await page.evaluate(() => document.getElementById('inav').hidden)], [[], true]);
    await page.close();
  }
  // 개발자의 화면 코딩 에이전트 호출에 보기 사용자 번호가 실린다(2026-12-04 부터 코딩 플랫폼 #dev/<id> 의 오른쪽 칸)
  // the developer's screen agent call carries the view-as number (since 2026-12-04 the right panel of the coding platform #dev/<id>)
  {
    const { page, saBodies } = await open(t, '/agent-platform?as=5#dev/ship-check');
    await page.waitForSelector('#saIn');
    await page.fill('#saIn', '합계 줄을 넣어 줘');
    await page.click('#saGo');
    await until(() => saBodies.length === 1, 'screen agent call');
    assert.equal(saBodies[0].acting_user_id, '5');
    assert.equal(saBodies[0].message, '합계 줄을 넣어 줘');
    await until(async () => /바꾼 내용이 없습니다/.test(await page.$eval('#saLog', e => e.textContent)), 'done');
  }
});
