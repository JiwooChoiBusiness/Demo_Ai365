// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_ai_agent_blank_ui.cjs
// 2026-12-26 사용자 지시 "Build칸은 아예 삭제, AI agent 칸은 비워줘 … 연결된 권한도 다 삭제하고 다시 시작하자":
// (a) 홈 알약은 Chat | Agentic 둘뿐이고 #viewBuild 가 없다. 모드는 저장하지 않아 다시 열면 늘 Chat 이다.
// (b) 홈 빠른 실행의 [AI Agent] 아이콘은 권한 없이 모두에게 보이고 열린다(메뉴 권한이 하나도 없는 보기 사용자 포함).
// (c) 옛 서버(GET /api/agents 404 · 깃발 features.agents 없음)에서 그 화면 #viewAgentPlat = 머리줄(‹ 홈으로 · AI Agent) + 빈 본문:
//     iframe 없음, /agent-platform · /api/agent-platform 요청 0건, 화면을 열 때마다 GET /api/agents 한 번뿐(같은 날 계약 5 J: AI Agent 모듈
//     static/ai_agent.js 가 실려 있어도 서버가 알리지 않으면 아무것도 그리지 않는다).
// (d) 뒤로 버튼으로 홈에 돌아가고, 들어가도 사이드바를 접지 않는다.
// (e) 관리 센터 › 접근 권한 설정 편집기 · 그룹 상세 · 실효 권한 조회에 'AI Agent 플랫폼' 카드 · 탭 · 칩 · 줄이 없다. 옛 m_aplat 메뉴가 남은 그룹을
//     저장하면 메뉴에서 빠지고 다른 부여는 그대로다.
// 목업 + 어댑터 + agentic.js + ai_agent.js 를 가짜 원점에 올린 격리 브라우저(네트워크 없음, API 는 스텁).
// Run with Playwright on NODE_PATH: node --test tests/test_ai_agent_blank_ui.cjs
// User request 2026-12-26 (delete Build, empty the AI Agent view, drop its permissions and start again):
// (a) the home pill is Chat | Agentic only and there is no #viewBuild; the mode is never stored, so a reload starts in Chat.
// (b) the home [AI Agent] icon shows and opens for everyone, a view-as user without any menu permission included.
// (c) on an older server (GET /api/agents answers 404 or carries no features.agents) its view #viewAgentPlat is a header (‹ back home,
//     AI Agent) over an empty body: no iframe, no /agent-platform or /api/agent-platform request, and one GET /api/agents per opening
//     (contract 5 J, same day: with the AI Agent module static/ai_agent.js loaded, nothing is drawn unless the server announces it).
// (d) the back button returns home, and entering never collapses the sidebar.
// (e) the access editor, the group detail and the effective-permission preview carry no 'AI Agent platform' card, tab, chip or row;
//     saving a group with a leftover m_aplat menu drops it and keeps the other grants.
// The mockup, adapter, agentic.js and ai_agent.js run on a fake origin with every API stubbed (no network).
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const mockup = fs.readFileSync(path.join(ROOT, 'frontend/ai365-mockup.html'), 'utf8').replace(/\r\n/g, '\n');
const adapter = fs.readFileSync(path.join(ROOT, 'static/adapter.js'), 'utf8').replace(/\r\n/g, '\n');
const agentic = fs.readFileSync(path.join(ROOT, 'static/agentic.js'), 'utf8').replace(/\r\n/g, '\n');
const aiAgent = fs.readFileSync(path.join(ROOT, 'static/ai_agent.js'), 'utf8').replace(/\r\n/g, '\n');
const ORIGIN = 'http://blank.test';
// app/main.py 처럼 adapter → agentic → ai_agent 순서로 싣는다 / loaded in app/main.py's order: adapter, agentic, ai_agent
const HTML = mockup.replace('</body>', '<script src="/static/adapter.js"></script><script src="/static/agentic.js"></script><script src="/static/ai_agent.js"></script></body>');
const SHOTS = process.env.AI365_SHOTS || '';
// 지금 카탈로그 모양(app/catalog.build_pv_tree, 플랫폼 메뉴 없음) / the current catalog shape (no platform menu)
const PVTREE = [
  { id: 'm_home', label: '홈', kind: 'menu' }, { id: 'm_chat', label: '채팅', kind: 'menu' }, { id: 'm_coll', label: '컬렉션', kind: 'menu' },
  { id: 'm_res', label: '리소스 센터', kind: 'menu', children: [{ id: 'p_know', label: '지식 관리', kind: 'page', children: [] },
    { id: 'p_data', label: '데이터 분석', kind: 'page', children: [] }, { id: 'p_gw', label: '그룹웨어 에이전트', kind: 'page' },
    { id: 'p_auto', label: '업무 자동화', kind: 'page', children: [] }] },
  { id: 'm_admin', label: '관리 센터', kind: 'menu' }, { id: 'm_agentic', label: 'Agentic', kind: 'menu' }];
const MEMBERS = [{ no: 7, name: '강수아', dept: '인사총무', grade: '사원', empno: 7, email: '' }, { no: 8, name: '한지후', dept: 'PMO파트', grade: '선임', empno: 8, email: '' }];
// 옛 플랫폼 값이 남은 그룹(메뉴 m_aplat · p_aplat 부여) / a group still carrying the old platform values (the m_aplat menu, a p_aplat grant)
const STALE_GROUP = { id: 'og1', name: '옛 플랫폼 그룹', desc: '검증', memberIds: [7], teams: [], menus: ['m_home', 'm_chat', 'm_res', 'm_aplat'],
  grants: [{ node: 'p_know', action: 'view' }, { node: 'p_aplat', action: 'manage' }], exceptions: [] };
const EFF = {   // 보기 사용자 전환용(8번 = 메뉴 권한이 하나도 없다) / for view-as switches (8 holds no menu permission at all)
  7: { super: false, menus: { m_home: true, m_chat: true, m_res: true, m_aplat: true }, nodes: { p_know: 1 }, mgmt: {}, read: { p_know: true } },
  8: { super: false, menus: {}, nodes: {}, mgmt: {}, read: {} },
};
const PREVIEW = {
  tree: PVTREE, teams: [],
  people: [{ no: 7, name: '강수아', dept: '인사총무', groups: ['옛 플랫폼 그룹'] }],
  eff: { 7: { menus: { m_home: true, m_chat: true, m_res: true, m_aplat: true }, nodes: { p_know: { lvl: 1, src: ['옛 플랫폼 그룹'] } }, mgmt: {}, read: { p_know: true } } },
};

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });
async function until(f, what) { for (let i = 0; i < 400; i++) { if (await f()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }

// opts.agents: GET /api/agents 의 답(없으면 404 = 옛 서버) / the GET /api/agents answer (404 = an older server when missing)
async function open(t, opts) {
  const o = Object.assign({ groups: [] }, opts || {});
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const errors = [], requests = [], puts = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  page.on('request', r => requests.push(r.url()));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route('**/*', route => {
    const req = route.request(), u = new URL(req.url()), p = decodeURIComponent(u.pathname), method = req.method();
    const json = (d, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(d) });
    const js = body => route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body });
    if (u.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: HTML });
    if (p === '/static/adapter.js') return js(adapter);
    if (p === '/static/agentic.js') return js(agentic);
    if (p === '/static/ai_agent.js') return js(aiAgent);
    if (p === '/api/agents' && o.agents) return json(o.agents);
    if (p === '/api/access/bootstrap') return json({ pvtree: PVTREE, groups: o.groups, members: MEMBERS, teams: ['인사총무', 'PMO파트'] });
    if (p === '/api/access/groups' && method === 'PUT') { puts.push(JSON.parse(req.postData())); return json({ ok: true }); }
    if (p === '/api/access/preview') return json(PREVIEW);
    const eff = /^\/api\/access\/effective\/(\d+)$/.exec(p);
    if (eff) return json(EFF[eff[1]] || { super: false, menus: {}, nodes: {}, mgmt: {}, read: {} });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  await page.goto(ORIGIN + '/');
  await page.waitForSelector('#viewHome.active .ai365-ca');
  await page.waitForSelector('#viewHome .quick-action[data-qa="agentplat"]');
  return { page, requests, puts };
}
const active = page => page.$$eval('main.main > .view.active', vs => vs.map(v => v.id));
const platformCalls = requests => requests.filter(u => /\/agent-platform|\/api\/agent-platform/.test(new URL(u).pathname));
const agentsCalls = requests => requests.filter(u => new URL(u).pathname === '/api/agents');
// 새 주소(/api/agents/… · 에이전트 대화)는 옛 서버에서 부르지 않는다 / new addresses (/api/agents/…) are never called on an older server
const deepCalls = requests => requests.filter(u => new URL(u).pathname.indexOf('/api/agents/') === 0);
const pillState = page => page.evaluate(() => ({
  labels: [...document.querySelectorAll('#viewHome .ai365-ca [data-ca]')].map(b => b.textContent),
  on: [...document.querySelectorAll('#viewHome .ai365-ca [data-ca].on')].map(b => b.dataset.ca),
  build: document.querySelectorAll('[data-ca="build"]').length, viewBuild: !!document.getElementById('viewBuild'),
}));
const icon = page => page.$eval('#viewHome .quick-action[data-qa="agentplat"]', b => ({
  shown: getComputedStyle(b).display !== 'none' && !!b.offsetParent, locked: b.classList.contains('qa-locked'), label: b.textContent.trim() }));

test('(a) the home pill is Chat | Agentic with no Build and no #viewBuild, and a reload after Agentic starts in Chat again', async t => {
  const { page } = await open(t);
  const want = { labels: ['Chat', 'Agentic'], on: ['chat'], build: 0, viewBuild: false };
  assert.deepEqual([await pillState(page), await active(page)], [want, ['viewHome']]);
  await page.click('#viewHome [data-ca="agentic"]');
  assert.deepEqual([await active(page), (await pillState(page)).build, (await pillState(page)).viewBuild], [['viewWork'], 0, false]);
  // 모드는 저장하지 않는다: 다시 열면 늘 Chat(옛 'build' 가 되살아날 자리가 없다) / the mode is never stored, so a reload is always Chat
  await page.reload();
  await page.waitForSelector('#viewHome.active .ai365-ca');
  assert.deepEqual([await pillState(page), await active(page)], [want, ['viewHome']]);
});

test('(b) the [AI Agent] icon shows and opens for the super admin and for a view-as user with no menu permission at all', async t => {
  const { page } = await open(t);
  assert.deepEqual(await icon(page), { shown: true, locked: false, label: 'AI Agent' });   // 슈퍼관리자 / the super admin
  await page.evaluate(() => window.AI365_setActingUser(8));
  await until(() => page.evaluate(() => !!(window.AI365_EFFECTIVE && !window.AI365_EFFECTIVE.super && window.AI365_ACTING_USER && window.AI365_ACTING_USER.no === 8)), 'view-as 8');
  // 8번은 다른 분야 아이콘이 잠기지만(권한 없음) [AI Agent] 는 열려 있다 / user 8 gets the domain icons locked, the [AI Agent] icon stays open
  assert.equal(await page.$eval('#viewHome .quick-actions .quick-action', b => b.classList.contains('qa-locked')), true);
  assert.deepEqual(await icon(page), { shown: true, locked: false, label: 'AI Agent' });
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  assert.deepEqual(await active(page), ['viewAgentPlat']);
  await page.click('#viewAgentPlat [data-ap-back]');
  await page.evaluate(() => showView('agentplat'));                                   // 직접 가도 막지 않는다 / a direct entry is not refused
  assert.deepEqual(await active(page), ['viewAgentPlat']);
  await page.evaluate(() => window.AI365_setActingUser(7));                           // 다른 보기 사용자로 바꿔도 그대로 / switching user keeps it open
  await until(() => page.evaluate(() => !!(window.AI365_ACTING_USER && window.AI365_ACTING_USER.no === 7 && window.AI365_EFFECTIVE && window.AI365_EFFECTIVE.nodes && window.AI365_EFFECTIVE.nodes.p_know)), 'view-as 7');
  assert.deepEqual(await active(page), ['viewAgentPlat']);
});

test('(c)(d) on an older server the view is a header over an empty body with no frame and no platform request; back returns home and the sidebar is left alone', async t => {
  const { page, requests } = await open(t);
  const sidebar = () => page.$eval('#sidebar', s => s.classList.contains('collapsed'));
  const before = await sidebar();
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  // AI Agent 모듈이 한 번 물어보고(404) 아무것도 그리지 않은 뒤에 본다 / look after the module asked once (404) and drew nothing
  await until(() => agentsCalls(requests).length === 1, 'GET /api/agents');
  await until(() => page.evaluate(() => !!(window.AI365_aiAgent && window.AI365_aiAgent.state().off)), 'module off');
  const s = await page.evaluate(() => {
    const v = document.getElementById('viewAgentPlat'), body = v.querySelector('.ai365-ap-body'), nav = v.querySelector('.ai365-ap-crumbs');
    return { kids: [...v.children].map(c => c.className), head: [...v.querySelector('.ai365-ap-head').children].map(c => c.tagName.toLowerCase() + '.' + c.className),
      crumbs: [...nav.children].map(c => c.className), text: nav.textContent.trim(), back: nav.querySelector('[data-ap-back]').getAttribute('aria-label'),
      nav: nav.getAttribute('aria-label'), body: body.childNodes.length, bodyText: body.textContent, frames: v.querySelectorAll('iframe').length };
  });
  assert.deepEqual(await active(page), ['viewAgentPlat']);
  assert.deepEqual(s, { kids: ['sub-header ai365-ap-head', 'ai365-ap-body'], head: ['nav.ai365-ap-crumbs'], crumbs: ['ai365-ap-back', 'cur'],
    text: 'AI Agent', back: '홈으로', nav: '위치', body: 0, bodyText: '', frames: 0 });
  assert.equal(await page.$('iframe[src*="agent-platform"]'), null);
  assert.equal(await sidebar(), before);                                              // 사이드바를 접지 않는다 / the sidebar is not collapsed
  // 표시는 위의 off(그 응답을 처리한 뒤로는 부를 길이 없다) / the marker is off above (nothing can be called after that answer)
  assert.deepEqual(platformCalls(requests), []);
  assert.deepEqual([agentsCalls(requests).length, deepCalls(requests)], [1, []]);   // 한 번만, 새 주소 없음 / once, no new addresses
  if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: path.join(SHOTS, 'ai_agent_9_old_server_blank.png') }); }
  await page.click('#viewAgentPlat [data-ap-back]');
  assert.deepEqual([await active(page), await sidebar()], [['viewHome'], before]);
  assert.equal(await page.evaluate(() => window.AI365_aiAgent.state().on), false);   // 떠나면 해제 / unmounted on leaving
  // 영어: 'AI Agent' 는 그대로, 뒤로 버튼 · 위치 이름표는 영어 / English: 'AI Agent' stays, the back and nav labels turn English
  await page.click('#ai365-lang-toggle');
  await page.waitForFunction(() => document.getElementById('homeInput').placeholder === 'How can I help you?');
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#viewAgentPlat .ai365-ap-crumbs').textContent.trim(),
    document.querySelector('#viewAgentPlat [data-ap-back]').getAttribute('aria-label'), document.querySelector('#viewAgentPlat .ai365-ap-crumbs').getAttribute('aria-label'),
    document.querySelector('#viewHome .quick-action[data-qa="agentplat"]').textContent.trim()]), ['AI Agent', 'Back to Home', 'Location', 'AI Agent']);
  assert.deepEqual(platformCalls(requests), []);
  // 다시 열어도 한 번씩만 묻고 본문은 비어 있다 / opening again asks once more and the body stays empty
  await until(() => agentsCalls(requests).length === 2, 'second GET /api/agents');
  // 표시: 다시 마운트하면 off 가 꺼졌다가 그 404 를 처리하며 다시 켜진다 / marker: a remount clears off and the 404 sets it again
  await until(() => page.evaluate(() => { const s = window.AI365_aiAgent.state(); return s.on && s.off; }), 'module off again');
  assert.deepEqual([agentsCalls(requests).length, await page.$eval('#viewAgentPlat .ai365-ap-body', b => b.childNodes.length), deepCalls(requests)], [2, 0, []]);
});

test('(c2) a server that answers GET /api/agents without features.agents is an older server too: the body stays empty and nothing else is asked', async t => {
  const { page, requests } = await open(t, { agents: { agents: [{ id: 'agt_0000000001', name: '보이면 안 됨', status: 'published', version: 1 }] } });
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await until(() => page.evaluate(() => !!(window.AI365_aiAgent && window.AI365_aiAgent.state().off)), 'module off');   // 표시 / the marker
  assert.deepEqual([await page.$eval('#viewAgentPlat .ai365-ap-body', b => [b.childNodes.length, b.className]), agentsCalls(requests).length, deepCalls(requests)],
    [[0, 'ai365-ap-body'], 1, []]);
});

test('(e) no AI Agent platform card, tab, chip or row in the access settings, and saving a group with a leftover m_aplat menu drops it', async t => {
  const { page, puts, requests } = await open(t, { groups: [JSON.parse(JSON.stringify(STALE_GROUP))] });
  await page.waitForFunction(() => Array.isArray(window.AI365_ORG_GROUPS) && window.AI365_ORG_GROUPS.length === 1, null, { timeout: 10000 });
  await page.evaluate(() => { document.getElementById('navPerm').click(); document.querySelector('[data-hubcard="access"]').click(); });
  await page.click('#pgGroupList [data-gid="og1"]');
  const tabs = await page.$$eval('#pgDetailTabs [data-tab]', bs => bs.map(b => b.dataset.tab));
  assert.ok(tabs.includes('그룹웨어 에이전트') && tabs.includes('업무 자동화') && tabs.includes('API'), tabs.join(','));
  assert.equal(tabs.some(x => /AI Agent|플랫폼/.test(x)), false, tabs.join(','));
  await page.click('#pgEditBtn');
  await page.click('#pgNext');
  const cards = await page.$$eval('#pgStep2 .pg-acc .pg-acc-title', es => es.map(e => e.textContent.trim()));
  assert.ok(cards.includes('그룹웨어 에이전트') && cards.includes('업무 자동화') && cards.includes('API'), cards.join(','));
  assert.equal(cards.some(x => /AI Agent|플랫폼/.test(x)), false, cards.join(','));
  // 바꾸지 않고 저장: 옛 메뉴 m_aplat 은 빠지고(편집기는 아는 메뉴만 다시 짓는다) 다른 부여는 그대로 / an untouched save drops the old menu, other grants stay
  await page.click('#pgNext');
  await page.click('#pgNext');
  await until(() => puts.length > 0, 'PUT');
  const g = puts[puts.length - 1].groups.find(x => x.id === 'og1');
  assert.deepEqual([g.menus, g.grants, g.exceptions], [['m_home', 'm_chat', 'm_res'], STALE_GROUP.grants, []]);   // 남은 p_aplat 부여는 서버 부팅 정리가 걷는다 / the server's boot sanitize prunes the leftover grant
  // 실효 권한 조회: 남은 m_aplat 메뉴가 있어도 칩은 트리의 메뉴만, 리소스 기준에도 플랫폼 줄이 없다 / the preview: chips follow the tree only, no platform row
  await page.evaluate(() => { document.getElementById('navPerm').click(); document.querySelector('[data-hubcard="preview"]').click(); });
  await page.waitForSelector('#pvPlist [data-pvperson="7"]');
  await page.click('#pvPlist [data-pvperson="7"]');
  await until(async () => (await page.$eval('#pvMainHead', e => e.textContent)).includes('강수아'), 'person 7');
  assert.deepEqual(await page.$$eval('#pvMain .pv-menu', es => es.map(e => e.textContent.trim())), ['홈', '채팅', '컬렉션', '리소스 센터', '관리 센터', 'Agentic']);
  assert.deepEqual([await page.$('#pvMain [data-pvaplat]'), await page.$('#pvMain .pv-menu-stage')], [null, null]);
  await page.click('#pgPreviewScroll [data-pvmode="resource"]');
  assert.equal(await page.$('#pvResTree [data-pvnode="p_aplat"]'), null);
  assert.deepEqual(platformCalls(requests), []);
});
