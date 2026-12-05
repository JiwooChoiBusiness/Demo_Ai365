// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_dev_ui.cjs
// AI Agent 플랫폼 코딩 플랫폼 2차(2026-12-04 사용자 승인 '상' 1 · 2 · 4 와 프로젝트 종류): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 ·
// 업무 자동화 API 목록 · 만들기 도우미(/api/agent-platform/screen-agent, SSE)를 대신한다(네트워크 · Gemini · DB 없음).
// - 프로젝트 종류: [새 에이전트] = 화면 + 지시문 · Dockerfile 프로젝트(언어 템플릿) → 고르는 즉시 초안. Dockerfile 은 파일 탭(Dockerfile · src/<main> · README.md)을
//   고치면 자동 저장, 위 줄 빌드 → 시험 → 게시(빌드는 준비 중 안내만), 아래 에이전트 시험 · 오른쪽 만들기 도우미는 안내만, 게시는 막힌다
// - 만들기 도우미: 요청에 files(instructions.md · tools.json) · catalog(붙인 것부터), done.files 를 초안에 반영(tools.json 은 허용 목록 안만),
//   step 의 file 표시, 변경 탭, 422 문구
// - 자동 저장 · 게시 스냅숏: 승인 대기 중에 고치면 안내 · 저장 상태 · 버전 이름이 말하고, [새 후보로 다시 요청] = 새 스냅숏(v4, 바뀐 곳 메모) + 앞 요청 거둠,
//   게시본(실행 쪽)은 그대로, 초안 버리기(스냅숏으로 되돌리기 · 요청한 적 없는 초안은 지우기)
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_dev_ui.cjs
// The coding platform, round two (approved UX items 1, 2 and 4 plus project types, 2026-12-04), against a fake server in this file standing in
// for the page, the role, the work-automation tool list and the build helper's SSE (no network, Gemini or DB). Covers the type choice and
// Dockerfile projects (template files that autosave, the build → test → publish strip with its not-ready notice, the blocked publish), the
// build helper (files and catalog in the request, done.files applied to the draft inside the allowed catalogue, step files, the changes tab,
// a 422), and autosave with publish snapshots (the pending notice, a new candidate snapshot that withdraws the old request, the published
// definition untouched, discarding a draft). Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const { createFakeStore } = require('./fixtures/agent_platform_fake_store.cjs');   // 서버 저장소 흉내(2026-12-05) / the fake agent store

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const SHOTS = process.env.AI365_SHOTS || '';
const BUILD_NOTE = '준비 중: Azure Container Apps · Container Registry 에서 빌드 · 실행 예정';
const PENDING = '승인 대기 중인 v3에는 이 변경이 들어가지 않습니다. 게시하려면 새 후보로 다시 요청하세요.';
// 서버(app/agent_platform_tools.py)가 주는 명세 모양 / the spec shape the server returns
const WA = [
  { code: 'wa:agent_demo01:erp_inventory', name: '재고 조회(가상 ERP)', group: '데모 MCP 에이전트', agent_id: 'agent_demo01', builtin: false, via: 'mcp', host: '', in_app: true,
    kind: 'read', write: false, params: [['sku', '문자', '필수', 'SKU-1001', '품목 코드']], omitted_params: 0, sample: { sku: 'SKU-1001', available: 42 },
    sample_from: 'registered', description: '품목 하나의 가용 재고를 조회합니다.', source: 'work-agents' },
  { code: 'wa:agent_demo01:erp_order_approve', name: '주문 승인', group: '데모 MCP 에이전트', agent_id: 'agent_demo01', builtin: false, via: 'mcp', host: '', in_app: true,
    kind: 'action', write: true, params: [['order_id', '문자', '필수', 'O-100231', '주문 번호']], omitted_params: 0, sample: { ok: true, order_id: 'O-100231' },
    sample_from: 'input_schema', description: '주문 한 건을 승인합니다.', source: 'work-agents' },
];
const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';

/* ── 가짜 서버 / the fake server ── */
let browser, server, base, st;
const ROLES = { '': 'operator', 5: 'developer' };
const fresh = () => ({ roles: ROLES, sa: [], saBodies: [], store: createFakeStore({ roles: ROLES }) });
// 대본 = 본문을 받아 SSE 글을 돌려주는 함수, fail() 은 그대로 응답하는 처리기(handler 표시) / a script maps the body to SSE text; fail() is a raw handler
const fail = (status, detail) => Object.assign((req, res) => { res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify({ detail })); }, { handler: true });

before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: st.roles[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (p === '/api/agent-platform/tools') return json({ tools: WA, count: WA.length, source: 'work-agents' });
    if (st.store.http(req, res, u)) return;   // 에이전트 저장소(GET · PUT · POST · DELETE) / the agent store
    if (p === '/api/agent-platform/screen-agent' && req.method === 'POST') {
      let raw = '';
      req.setEncoding('utf8');
      req.on('data', c => { raw += c; });
      req.on('end', () => {
        const body = JSON.parse(raw || '{}');
        st.saBodies.push(body);
        const next = st.sa.shift();
        if (!next) return json({ detail: '대본 없음' }, 500);
        if (next.handler) return next(req, res, body);
        res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8' });
        res.end(next(body));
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
  return page;
}
const hash = page => page.evaluate(() => location.hash);
const agentJsonOf = page => page.$eval('#cpJson pre', e => JSON.parse(e.textContent.replace(/^\d+/gm, '')));
const toastText = page => page.$eval('#toast', e => e.hidden ? '' : e.textContent);
const saved = (page, text) => until(async () => (await page.$eval('#agFootMsg', e => e.textContent)) === text, 'saved: ' + text);   // 0.6초 모아 PUT / a batched PUT
const head = page => page.evaluate(() => ({
  pills: [...document.querySelectorAll('.cp-head .pill')].map(p => p.textContent), ver: document.querySelector('.cp-head .cp-ver').textContent,
  save: document.getElementById('agFootMsg').textContent, pub: document.querySelector('.cp-head [data-act="cp-pub"]').textContent,
}));

test('프로젝트 종류: [새 에이전트] › Dockerfile 프로젝트 › 언어 = 바로 초안, 파일 탭(Dockerfile · src/<main> · README.md)은 자동 저장, 빌드 → 시험 → 게시 줄과 준비 중 안내, 시험 · 도우미 · 게시는 막힘 / project types: a Dockerfile project picked by language becomes a draft at once; its template files autosave; the build → test → publish strip shows the not-ready notice; test, helper and publish stay blocked', async t => {
  const page = await open(t, '/agent-platform?as=5#agents');
  // AI Agent 리스트의 [AI Agent 추가] = 개발 목록의 [새 에이전트] 메뉴(종류부터) / the list's add button opens the new-agent menu (type first)
  await page.waitForSelector('#page [data-act="ag-add"]');
  await page.click('#page [data-act="ag-add"]');
  await until(async () => await hash(page) === '#dev' && !!(await page.$('.dev-menu')), 'add → type menu');
  assert.deepEqual(await page.evaluate(() => [document.activeElement.dataset.act, document.activeElement.dataset.rt, document.querySelector('#page [data-act="pick"]').getAttribute('aria-expanded')]), ['dev-new', 'nocode', 'true']);
  await page.keyboard.press('Escape');
  await until(async () => !(await page.$('.dev-menu')), 'menu closed');
  // 예시 Dockerfile 프로젝트(재고 예측 계산기 · Python), 목록은 카드(2026-12-05) / the seeded Dockerfile sample; the list is cards
  assert.deepEqual(await page.$$eval('#page .dev-card', cs => cs.map(c => [c.querySelector('.name-btn').textContent, [...c.querySelectorAll('.chips .pill')].map(p => p.textContent).join()])),
    [['출하 준비 점검', '화면 + 지시문'], ['은행 입금 대사', '화면 + 지시문'], ['재고 예측 계산기', 'Dockerfile · Python']]);
  await page.click('#page [data-act="pick"]');
  await page.click('.dev-menu [data-act="dev-docker"]');
  assert.deepEqual(await page.$$eval('.dev-menu [data-act="dev-new"]', bs => bs.map(b => [b.dataset.lang, b.querySelector('b').textContent, b.querySelector('small').textContent])),
    [['python', 'Python', 'Dockerfile · src/main.py · README.md'], ['node', 'Node.js', 'Dockerfile · src/index.js · README.md'], ['dotnet', '.NET', 'Dockerfile · src/Program.cs · README.md'],
      ['go', 'Go', 'Dockerfile · src/main.go · README.md'], ['custom', '직접 작성', 'Dockerfile · src/README.txt · README.md']]);
  await page.click('.dev-menu [data-act="dev-pick-back"]');                      // 종류 다시 고르기 / back to the types
  assert.equal(await page.$eval('.dev-menu .menu-label', e => e.textContent), '종류 고르기');
  await page.click('.dev-menu [data-act="dev-docker"]');
  await page.click('.dev-menu [data-act="dev-new"][data-lang="node"]');
  await until(async () => /^#dev\/draft-[a-z0-9]+$/.test(await hash(page)) && !!(await page.$('.cp .cp-stages')), 'docker draft');
  const id = (await hash(page)).slice(5);
  assert.equal(await toastText(page), 'Node.js Dockerfile 프로젝트를 만들었습니다. 고칠 때마다 자동 저장됩니다.');
  // 위 줄: 상태 · 종류 알약, 빌드 → 시험 → 게시(빌드만 누를 수 있음), [에이전트 시험] 없음 / the top row: status and type pills, the build strip, no agent test button
  assert.deepEqual(await page.evaluate(() => ({
    h1: document.querySelector('.cp-title h1').textContent, pills: [...document.querySelectorAll('.cp-head .pill')].map(p => p.textContent),
    stages: [...document.querySelectorAll('.cp-stages li:not(.cp-stage-arr)')].map(li => [li.textContent, !!li.querySelector('button')]),
    test: !!document.querySelector('.cp-head [data-act="cp-test"]'), save: document.getElementById('agFootMsg').textContent,
    tabs: [...document.querySelectorAll('.cp-tabs [role=tab]')].map(b => b.textContent + (b.getAttribute('aria-selected') === 'true' ? ' *' : '')),
    secs: [...document.querySelectorAll('#cpSide [data-act="cp-sec"] .lname')].map(x => x.textContent),
    runtime: [...document.querySelectorAll('#cpSide [data-act="cp-sec"]')].map(x => x.querySelector('.lsub').textContent)[2],
  })), { h1: 'Node.js 프로젝트', pills: ['초안', 'Dockerfile · Node.js'], stages: [['빌드', true], ['시험', false], ['게시', false]], test: false, save: '저장됨 · 방금',
    tabs: ['미리보기', 'Dockerfile', 'src/index.js', 'README.md', 'agent.json', '설정 *'], secs: ['기본 정보', '실행 입력', '런타임', '도구'], runtime: 'Dockerfile · Node.js' });
  // 언어 템플릿: 화면 주소 = 같은 도메인 /agents/<id>/ (Teams 탭도 같은 주소) / the template files carry the /agents/<id>/ address
  const files = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('[data-inp="ag-file"]')].map(x => [x.dataset.v, x.value])));
  assert.deepEqual(Object.keys(files), ['Dockerfile', 'src/index.js', 'README.md']);
  assert.match(files.Dockerfile, /^# Node\.js 프로젝트 · Node\.js 에이전트 컨테이너\n/);
  assert.ok(files.Dockerfile.includes('FROM node:22-slim\n') && files.Dockerfile.includes('ENV AGENT_BASE_PATH=/agents/' + id + '\n'), files.Dockerfile);
  assert.ok(files['src/index.js'].includes('process.env.AGENT_BASE_PATH') && files['README.md'].includes('`/agents/' + id + '/`'));
  const j = await agentJsonOf(page);
  assert.deepEqual([j.runtime, j.lang, j.files, j.entry, 'instructions' in j, 'screen' in j], ['docker', 'node', ['Dockerfile', 'src/index.js', 'README.md'], '/agents/' + id + '/', false, false]);
  // 파일 편집 = 자동 저장(줄 수 · 저장 상태), 목록에 다녀와도 남는다 / editing a file autosaves (line count, save state) and survives a trip to the list
  await page.click('#cpTab-file1');
  const CODE = '// 재고 계산\nconsole.log("ok");\n';
  await page.fill('[data-inp="ag-file"][data-v="src/index.js"]', CODE);
  assert.equal(await page.$eval('#agFootMsg', e => e.textContent), '저장 중');
  await saved(page, '저장됨 · 방금');
  assert.deepEqual(await page.evaluate(i => [agentOf(i).files['src/index.js'], document.querySelector('[data-file-n="1"]').textContent], id), [CODE, '2줄 · 초안에 자동 저장']);
  assert.equal(st.store.find(id).files['src/index.js'], CODE);   // 서버 저장소에 들어갔다 / it reached the store
  assert.deepEqual(st.store.st.calls.filter(c => c.method === 'POST' && c.path === '/api/agent-platform/agents').map(c => [c.as, c.body.agent.runtime, c.body.agent.lang, c.body.agent.id === id]), [['5', 'docker', 'node', true]]);
  await shot(page, 'p5_dev_docker.png');
  // 빌드 = 준비 중 안내(실제 빌드 없음), 미리보기 · 아래 시험 · 오른쪽 도우미도 안내만 / build only says it is not ready; the preview, test and helper are notices
  await page.click('.cp-stages [data-act="cp-build"]');
  assert.equal(await toastText(page), BUILD_NOTE);
  await page.click('#cpTab-preview');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#cpPane-preview .cp-dock .note').textContent, /^빌드 요청 \d\d:\d\d · 지금은 실제로 빌드하지 않습니다\.$/.test(document.getElementById('cpBuildAsk').textContent),
    document.querySelector('#cpBp-chat').textContent, !!document.querySelector('#cpBp-chat #tcIn'), document.querySelector('#cpRight .sa-log').textContent, !!document.querySelector('#saIn')]),
    [BUILD_NOTE + '빌드하면 이 자리에서 컨테이너 화면 /agents/' + id + '/ 를 미리 봅니다. Teams 탭에서도 같은 주소로 열립니다.', true,
      'Dockerfile 프로젝트는 빌드한 뒤에 시험합니다. ' + BUILD_NOTE + '.', false, 'Dockerfile 프로젝트는 가운데 파일 탭에서 직접 고칩니다. 만들기 도우미가 코드 파일을 고치는 기능은 준비 중입니다.', false]);
  // 게시: 빌드가 준비 중이라 막힌다 / publishing is blocked while building is not ready
  await page.click('.cp-head [data-act="cp-pub"]');
  await page.waitForSelector('#pubDlg[open] #sec-publish');
  assert.deepEqual(await page.evaluate(() => [/빌드가 준비 중이라 아직 게시할 수 없습니다/.test(document.getElementById('pubBody').textContent), document.querySelector('#pubDlg [data-pub][data-act]').textContent,
    document.querySelector('#pubDlg [data-pub][data-act]').disabled]), [true, '게시 승인 요청', true]);
  await page.keyboard.press('Escape');
  await page.click('.cp-head [data-to="#dev"]');
  await until(async () => await hash(page) === '#dev' && (await page.$$('#page .dev-card .name-btn')).length === 4, 'list');
  await page.goBack();
  await until(async () => !!(await page.$('[data-inp="ag-file"][data-v="src/index.js"]')), 'back');
  assert.equal(await page.$eval('[data-inp="ag-file"][data-v="src/index.js"]', e => e.value), CODE);
  // 예시 Python 프로젝트 / the seeded Python project
  await page.evaluate(() => { location.hash = '#dev/stock-forecast'; });
  await until(async () => (await page.$eval('.cp-title h1', e => e.textContent).catch(() => '')) === '재고 예측 계산기', 'python sample');
  assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('.cp-tabs [role=tab]')].map(b => b.textContent).slice(1, 4),
    /FROM python:3\.12-slim/.test(document.querySelector('[data-inp="ag-file"][data-v="Dockerfile"]').value), /\/agents\/stock-forecast/.test(document.querySelector('[data-inp="ag-file"][data-v="Dockerfile"]').value)]),
    [['Dockerfile', 'src/main.py', 'README.md'], true, true]);
});

test('만들기 도우미: 요청에 files(instructions.md · tools.json) · catalog(붙인 것부터), done.files 의 지시문 · 붙인 API 를 초안에(허용 목록 밖은 빼고 알림), step 의 file · 변경 탭, 422 는 문구 그대로 / the build helper: files and the catalog (attached first) in the request; done.files lands in the draft (codes outside the catalogue are dropped with a note); step files, the changes tab; a 422 shows its detail', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await until(async () => !!(await page.$('#cpApiList [data-v="wa:agent_demo01:erp_inventory"]')), 'tool list');
  const RULE = '- 쓰기 전에는 꼭 확인을 받는다.\n';
  // 대본: 지시문을 읽고 고친 뒤 tools.json 을 다시 쓴다(허용 목록 밖 코드 하나 섞임) / the script reads and edits the instructions, then rewrites tools.json (one unknown code)
  st.sa.push(body => {
    const codes = JSON.parse(body.files['tools.json']);
    return ev('thinking', { round: 1 }) + ev('step', { tool: 'read_file', path: 'instructions.md', file: 'instructions.md', ok: true, lines: body.files['instructions.md'].split('\n').length }) +
      ev('step', { tool: 'edit_file', path: 'instructions.md', file: 'instructions.md', ok: true, added: 1, removed: 0 }) +
      ev('step', { tool: 'write_file', path: 'tools.json', file: 'tools.json', ok: true, added: 2, removed: 1 }) +
      ev('done', { changed: false, screen: body.screen, summary: '지시문에 확인 규칙을 더하고 조직 조회를 붙였습니다.', added: 3, removed: 1,
        files: { 'instructions.md': body.files['instructions.md'] + RULE, 'tools.json': JSON.stringify(codes.concat(['organization.read', 'made.up'])) } });
  });
  await page.fill('#saIn', '지시문에 쓰기 전에 꼭 확인을 받는다는 규칙을 더하고 조직 조회도 붙여 줘');
  await page.press('#saIn', 'Enter');
  await until(async () => /초안에 반영/.test(await page.$eval('#saLog', e => e.textContent)), 'applied');
  const b = st.saBodies[0];
  assert.deepEqual([b.acting_user_id, Object.keys(b.files), JSON.parse(b.files['tools.json']), /^# 출하 준비 점검/.test(b.files['instructions.md']), b.catalog.map(c => c.code),
    b.catalog.every(c => Object.keys(c).join() === 'code,name,write,description'), b.catalog.find(c => c.code === WA[1].code)],
    ['5', ['instructions.md', 'tools.json'], ['order.read', 'inventory.read', 'salesorder.create'], true,
      ['inventory.read', 'order.read', 'salesorder.create', WA[0].code, WA[1].code, 'organization.read', 'bank.deposit.read'], true,
      { code: WA[1].code, name: '주문 승인', write: true, description: '주문 한 건을 승인합니다.' }]);
  // 초안에 반영: 지시문 · 붙인 API(허용 목록 안만), 저장 상태 · 승인 대기 안내 / applied to the draft (inside the catalogue), the save state and the pending notice
  assert.deepEqual(await page.evaluate(() => {
    const a = agentOf('ship-check');
    return [a.instructions.endsWith('- 쓰기 전에는 꼭 확인을 받는다.\n'), a.tools, [...document.querySelectorAll('#saLog .sa-step > span')].map(s => s.textContent),
      document.querySelector('#saLog .sa-res').textContent, [...document.querySelectorAll('#saLog .sa-a > p.small.muted')].map(p => p.textContent),
      document.getElementById('agFootMsg').textContent, document.querySelector('.cp-head .cp-ver').textContent, document.getElementById('cpInstr').value === a.instructions];
  }), [true, ['order.read', 'inventory.read', 'salesorder.create', 'organization.read'],
    ['instructions.md 읽음 · 13줄', 'instructions.md 수정 +1 −0', 'tools.json 다시 씀 +2 −1'], '초안에 반영지시문.md · tools.json변경 보기',
    ['허용 목록에 없는 API 1개는 붙이지 않았습니다 · made.up'], '저장 중 · v3 승인 대기에는 없음', '초안 · v3 이후 고침', true]);
  await saved(page, '저장됨 · 방금 · v3 승인 대기에는 없음');
  assert.deepEqual(st.store.find('ship-check').tools, ['order.read', 'inventory.read', 'salesorder.create', 'organization.read']);   // 서버 저장소에도 / in the store too
  await until(async () => await toastText(page) === PENDING, 'pending notice');
  assert.deepEqual((await agentJsonOf(page)).tools.map(x => x.api), ['order.read', 'inventory.read', 'salesorder.create', 'organization.read']);
  await page.click('#cpTab-diff');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#cpPane-diff .cp-diff-head').textContent, [...document.querySelectorAll('#cpPane-diff .cp-diff-file')].map(h => h.textContent),
    [...document.querySelectorAll('#cpPane-diff .sa-diff span.add')].map(x => x.textContent)]),
    ['마지막으로 고친 내용지시문.md +1 −0 · tools.json +2 −1', ['지시문.md', 'tools.json'], ['+ - 쓰기 전에는 꼭 확인을 받는다.', '+   "salesorder.create",', '+   "organization.read"']]);
  await shot(page, 'p5_builder_files.png');
  // 다음 요청은 고친 초안을 싣는다 · 422 는 문구 그대로 / the next request carries the edited draft; a 422 shows its detail
  st.sa.push(fail(422, 'catalog 가 너무 큽니다(최대 40,000자).'));
  await page.fill('#saIn', '하나 더 고쳐 줘');
  await page.press('#saIn', 'Enter');
  await until(async () => /catalog 가 너무 큽니다\(최대 40,000자\)\./.test(await page.$eval('#saLog', e => e.textContent)), '422');
  assert.deepEqual([JSON.parse(st.saBodies[1].files['tools.json']), st.saBodies[1].files['instructions.md'].endsWith(RULE), st.saBodies[1].catalog.slice(0, 4).map(c => c.code)],
    [['order.read', 'inventory.read', 'salesorder.create', 'organization.read'], true, ['inventory.read', 'order.read', 'salesorder.create', 'organization.read']]);
});

test('자동 저장 · 게시 스냅숏: 승인 대기 중에 고치면 [새 후보로 다시 요청] · 서랍 안내, 요청 = 새 스냅숏 v4(바뀐 곳 메모) + v3 요청 거둠, 게시본은 그대로, 초안 버리기 / autosave and snapshots: editing during a pending approval switches to a new-candidate request with a drawer notice; the request snapshots v4 with its change note and withdraws v3; the published version is untouched; discarding a draft', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await page.waitForSelector('.cp .sa-frame');
  assert.deepEqual(await head(page), { pills: ['활동 중'], ver: 'v3 · 승인 대기', save: '저장됨', pub: '게시 승인 대기 중' });
  const PURPOSE = '웹 주문 번호로 재고를 확인하고 출하 가능하면 판매 주문 등록을 제안합니다.';
  const before = await page.evaluate(() => agentOf('ship-check').purpose);
  await page.click('.cp-rail [data-v="settings"]');
  await page.fill('#sec-basic [data-inp="ag-f"][data-v="purpose"]', PURPOSE);
  // 손대는 즉시 초안(기록)에 저장, 위 줄이 승인 대기 후보에 없다고 말한다 / saved into the record at once; the top row says the pending candidate lacks it
  await saved(page, '저장됨 · 방금 · v3 승인 대기에는 없음');
  assert.deepEqual(await head(page), { pills: ['활동 중'], ver: '초안 · v3 이후 고침', save: '저장됨 · 방금 · v3 승인 대기에는 없음', pub: '새 후보로 다시 요청' });
  assert.deepEqual([st.store.find('ship-check').purpose, st.store.find('ship-check').candidate], [PURPOSE, 3]);   // 저장소의 초안만 바뀌고 후보는 그대로 / only the draft changed in the store
  await until(async () => await toastText(page) === PENDING, 'pending notice');
  assert.deepEqual(await page.evaluate(() => [agentOf('ship-check').purpose, snapOf(agentOf('ship-check'), 3).def.purpose === agentOf('ship-check').purpose]), [PURPOSE, false]);
  // 게시본(실행 쪽)은 v2 그대로 / the published definition (the run side) stays v2
  assert.equal(await page.evaluate(() => runDef(agentOf('ship-check')).purpose), before);
  // 서랍: 맨 위 안내 · 변경 비교(v2 게시본 → v4 새 스냅숏) · 회귀 시험 확인 전에는 막힘 / the drawer: notice, change list, blocked until the regression ack
  await page.click('.cp-head [data-act="cp-pub"]');
  await page.waitForSelector('#pubDlg[open] #sec-publish');
  const card = title => `[...document.querySelectorAll('#pubDlg .chk')].find(s => s.querySelector('h4').textContent === ${JSON.stringify(title)})`;
  assert.deepEqual(await page.evaluate(c => { const ch = eval(c); return [document.querySelector('#sec-publish > div:first-child .note').textContent, ch.querySelector('p').textContent,
    [...ch.querySelectorAll('li')].map(l => l.textContent), document.querySelector('#pubDlg [data-pub][data-act]').textContent, document.querySelector('#pubDlg [data-pub][data-act]').disabled]; }, card('변경 비교')),
    ['승인 대기 중인 v3 이후 고친 내용이 있습니다. 이 변경은 v3에 들어 있지 않습니다. 게시하려면 [새 후보로 다시 요청]으로 새 후보 v4를 요청하세요 (v3 요청은 거둡니다).',
      'v2 게시본 → v4 새 스냅숏 · 바뀐 곳 3개', ['기본 정보 · 수정', '절차 · 단계 2개 → 3개', '화면 · 수정'], '새 후보로 다시 요청', true]);   // 게시본 v2 와 견준다(v3 의 단계 · 화면 포함) / against the published v2 (v3's step and screen included)
  await page.check('#pubDlg [data-chg="ack"]');
  // 게시 관문(2026-12-05): 회귀 확인 뒤에도 시험 시나리오를 돌리기 전에는 막힌다 → 서랍의 [전체 실행] → 3/3 통과 → 요청할 수 있다
  // the gate: still blocked after the ack until the scenarios run → [전체 실행] in the drawer → 3/3 → the request opens
  await until(async () => /시험 시나리오를 \[전체 실행\]으로 돌려 모두 통과해야 게시를 요청할 수 있습니다/.test(await page.$eval('#pubBody', e => e.textContent)), 'gate notice');
  assert.equal(await page.$eval('#pubDlg [data-pub][data-act]', b => b.disabled), true);
  await page.click('#pubDlg #sec-eval [data-act="ev-run"]');
  await until(async () => (await page.$eval('#sec-eval p', e => e.textContent)) === '시험 3/3 통과 · 12-05 10:20', 'eval done');
  assert.deepEqual([st.store.st.evals.length, st.store.st.evals[0].body.specs.map(x => x.code)], [1, ['order.read', 'inventory.read', 'salesorder.create']]);
  await until(async () => !(await page.$eval('#pubDlg [data-pub][data-act]', b => b.disabled)), 'ack + eval');
  await page.click('#pubDlg [data-pub][data-act="request-pub"]');
  await until(async () => await toastText(page) === 'v4 스냅숏으로 고객사 관리자에게 게시 승인을 요청했습니다. v3 요청은 거두었습니다.', 'requested');
  assert.deepEqual(await page.evaluate(() => {
    const a = agentOf('ship-check'), s = snapOf(a, 4);
    return [a.versions.length, a.candidate, a.pending, a.version, s.label, s.note, s.def.purpose === a.purpose, s.def.specs.map(x => x.code), S.queue.filter(q => q.agent === 'ship-check').map(q => q.version)];
  }), [4, 4, true, 2, '게시 요청', '기본 정보 · 수정 · 절차 · 단계 2개 → 3개 · 화면 · 수정', true, ['order.read', 'inventory.read', 'salesorder.create'], [4]]);
  await page.keyboard.press('Escape');
  assert.deepEqual(await head(page), { pills: ['활동 중'], ver: 'v4 · 승인 대기', save: '저장됨 · 방금', pub: '게시 승인 대기 중' });
  await page.click('.cp-head [data-act="cp-ver-menu"]');
  assert.deepEqual(await page.$$eval('.cp-verp .menu [role="menuitemradio"]', bs => bs.map(b => [b.querySelector('b').textContent, (b.querySelector('small') || { textContent: '' }).textContent])),
    [['초안', '고치는 중 · 자동 저장'], ['v4 · 승인 대기', '기본 정보 · 수정 · 절차 · 단계 2개 → 3개 · 화면 · 수정 · 시험 3/3 통과'], ['v3 · 거둔 후보', '판매 주문 등록 단계 추가'], ['v2 · 게시', '재고 판정 추가'], ['v1 · 주문 조회만', '']]);
  await page.keyboard.press('Escape');
  await shot(page, 'p5_snapshot_v4.png');
  // 초안 버리기: 다시 고친 뒤 [⋯] › 초안 버리기 = v4 로 되돌리기 / discard: after another edit, [⋯] › discard returns to v4
  await page.fill('#sec-basic [data-inp="ag-f"][data-v="purpose"]', '잠깐 고친 목적');
  assert.equal((await head(page)).ver, '초안 · v4 이후 고침');
  await page.click('.cp-head [data-act="cp-more"]');
  assert.equal(await page.$eval('.cp-head [data-act="ag-discard"]', b => b.textContent), '초안 버리기 (v4로 되돌리기)');
  await page.click('.cp-head [data-act="ag-discard"]');
  await page.waitForSelector('#cfmDlg[open]');
  await page.click('#cfmOk');
  await until(async () => (await head(page)).ver === 'v4 · 승인 대기', 'discarded');
  assert.deepEqual(await page.evaluate(() => [agentOf('ship-check').purpose, document.querySelector('#sec-basic [data-inp="ag-f"][data-v="purpose"]').value]), [PURPOSE, PURPOSE]);
  // 요청한 적 없는 새 초안의 버리기 = 에이전트 지우기 / discarding a never-requested draft deletes it
  await page.evaluate(() => { location.hash = '#dev'; });
  await page.waitForSelector('#page [data-act="pick"]');
  await page.click('#page [data-act="pick"]');
  await page.click('.dev-menu [data-act="dev-new"][data-rt="nocode"]');
  await until(async () => /^#dev\/draft-[a-z0-9]+$/.test(await hash(page)) && !!(await page.$('.cp .sa-frame')), 'blank draft');
  const id = (await hash(page)).slice(5);
  assert.deepEqual(await head(page), { pills: ['초안'], ver: '초안', save: '저장됨 · 방금', pub: '게시 승인 요청' });
  await page.click('.cp-head [data-act="cp-more"]');
  assert.equal(await page.$eval('.cp-head [data-act="ag-discard"]', b => b.textContent), '초안 버리기 (에이전트 지우기)');
  await page.click('.cp-head [data-act="ag-discard"]');
  await page.waitForSelector('#cfmDlg[open]');
  await page.click('#cfmOk');
  await until(async () => await hash(page) === '#dev' && !!(await page.$('#page .dev-card .name-btn')), 'deleted');
  assert.deepEqual([await page.evaluate(i => !!agentOf(i), id), await page.$$eval('#page .dev-card', cs => cs.length), !!st.store.find(id)], [false, 3, false]);   // 저장소에서도 지웠다 / gone from the store too
});
