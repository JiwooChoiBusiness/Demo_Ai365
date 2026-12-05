// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_ui.cjs
// AI Agent 플랫폼 데모(frontend/ai365-agent-platform.html, 2026-12-04 사용자 결정): 홈에서 보내면 새 대화를 만들어 #chat/<id> 로 가고(홈엔 스레드 없음),
// 대화 화면은 머리줄 · 가운데 스레드 · 아래 고정 입력창, 오른쪽 메뉴 맨 위 '대화'(최근 5개 + 대화 모두 보기 → #chats 지우기), 에이전트로 넘기면
// 실행 화면에 [대화로 돌아가기]. 앱 안(?embed=1)에서는 자체 머리줄을 숨기고 경로를 부모에 보내 앱 머리줄 하나로 합치며(누르면 그 화면으로),
// 들어오면 사이드바를 접고 나갈 때 되돌린다. 목업 + 어댑터 + 플랫폼을 가짜 원점에 올리고 API 는 스텁(네트워크 · Gemini 없음).
// 2026-12-04 AI Agent 개발 및 등록 = 코딩 플랫폼: #dev 는 내 에이전트 목록(새 에이전트 = 빈 것 · 복사), #dev/<id> 는 메뉴 없이 폭 전체(위 줄 · 아이콘 줄과 옆 칸
// API · 파일 · 시험 · 버전 · 설정 · 가운데 탭 · 오른쪽 화면 코딩 에이전트 · 아래 시험 칸), API 붙이기 · 빼기가 agent.json 에, 지시문 · 초안 유지, 옛 #studio/<id> 는
// #dev/<id> 로, 실행 사용자 잠금, 시험 대화는 실행 엔진 스텁(SSE)의 답(화면 코딩 에이전트도 스텁, 업무 자동화 API 목록은 404 라 데모 예시만).
// 시험 대화 왕복 · 승인 · 멈추기 · 목록 불러오기는 tests/test_agent_platform_chat_ui.cjs(가짜 SSE 서버)가 본다.
// 같은 날 2차: [새 에이전트] = 종류(화면 + 지시문 · Dockerfile 언어) 또는 복사 → 바로 초안, 손댈 때마다 자동 저장([저장] · [되돌리기] 없음), 위 줄 = 상태 알약 하나 ·
// 버전 드롭다운 · 환경 글자, 아래 '에이전트 시험', 오른쪽 '만들기 도우미'(files · catalog 를 싣는다), 홈은 오케스트레이터(여기엔 스텁이 없어 404 → 낱말 라우터 폴백).
// 런타임 · 오케스트레이터 · 에이전트 화면 대화 · 게시 스냅숏은 tests/test_agent_platform_dev_ui.cjs · tests/test_agent_platform_run_ui.cjs 가 본다.
// Round two the same day: [새 에이전트] picks a type (screen plus instructions, or a Dockerfile language) or a copy and the draft exists at once;
// every edit autosaves (no [Save]/[Revert]); the top row has one status pill, a version dropdown and the environment as text; the bottom is
// the agent test and the right the build helper (sending files and the catalog); the home is the orchestrator (not stubbed here, so the
// 404 falls back to the keyword router). Runtimes, the orchestrator, the agent screen chat and publish snapshots live in
// tests/test_agent_platform_dev_ui.cjs and tests/test_agent_platform_run_ui.cjs.
// 2026-12-04 AI Agent development is a coding platform: #dev lists my agents (new = blank or copy) and #dev/<id> is full width without the nav
// (top row, icon rail and side panel, centre tabs, the screen agent on the right, the bottom test panel); attaching and detaching APIs shows in
// agent.json, instructions and drafts survive, the old #studio/<id> redirects, runners are locked out, and the test chat answers from a
// stubbed runtime stream (the screen agent is stubbed too; the work-automation tool list 404s, so only the demo examples show). The live
// round trip, approvals, stop and the tool list load are covered by tests/test_agent_platform_chat_ui.cjs (a fake SSE server).
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_ui.cjs
// The AI Agent platform demo (user decisions 2026-12-04): sending from the home opens a new conversation at #chat/<id> (no thread on the
// home); the chat screen has a header, a centred thread and a composer pinned to the bottom; the inner nav starts with '대화' (the five
// latest plus 'see all' → #chats with delete); an agent hand-off opens the run view with 'back to the conversation'. Embedded in the app
// (?embed=1) the platform hides its own top bar and posts its trail so the app header shows one trail (clicks navigate the frame), and the
// sidebar collapses on entering and is restored on leaving. Mockup, adapter and platform on a fake origin with stubbed APIs (no network,
// no Gemini). Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const { createFakeStore } = require('./fixtures/agent_platform_fake_store.cjs');   // 서버 저장소 흉내(2026-12-05) / the fake agent store

const ROOT = path.join(__dirname, '..');
const ORIGIN = 'http://ap.test';
const SHOTS = process.env.AI365_SHOTS || '';
const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function until(fn, what) { for (let i = 0; i < 300; i++) { if (await fn()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }
const shot = async (page, name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(200); await page.screenshot({ path: path.join(SHOTS, name) }); } };
// 화면 코딩 에이전트 스텁(2026-12-04): 받은 screen.html 첫 줄 다음에 한 줄을 넣어 돌려준다 / the screen agent stub inserts one line after the first line of the screen it receives
const SA_LINE = '  <p class="small muted">합계 줄을 넣었습니다.</p>';
function saStream(body) {
  const scr = String(body.screen || ''), i = scr.indexOf('\n'), ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n';
  return ev('thinking', { round: 1 }) + ev('step', { tool: 'read_file', path: 'screen.html', ok: true, lines: scr.split('\n').length }) +
    ev('step', { tool: 'edit_file', path: 'screen.html', ok: true, added: 1, removed: 0 }) +
    ev('done', { changed: true, screen: scr.slice(0, i + 1) + SA_LINE + '\n' + scr.slice(i + 1), summary: '맨 위에 안내 줄을 넣었습니다.', added: 1, removed: 0 });
}
// 실행 엔진 스텁(2026-12-04): 도구 없이 받은 요청을 되돌려 답한다 / the runtime stub answers with the request it got, without tools
function acStream(body) {
  const ev = (e, d) => 'event: ' + e + '\ndata: ' + JSON.stringify(d) + '\n\n', answer = '시험 답: ' + (body.message || '');
  return ev('thinking', { round: 1, text: '요청을 살펴 쓸 도구를 고르는 중' }) + ev('say', { text: answer, final: true }) +
    ev('done', { answer, stopped: 'end', model: 'gemini-3.5-flash', models: ['gemini-3.5-flash'], rounds: 1, calls: 0, executed: 0, pending: [], ms: 1234 });
}

// url = '/agent-platform'(단독) 또는 '/'(앱) / url is '/agent-platform' (standalone) or '/' (the app)
async function open(t, url, opts) {
  opts = opts || {};
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  // 에이전트 저장소: 역할 표는 역할 API 와 같게(빈 값 = 운영자) / the agent store, with the same role table as the role API
  const store = opts.store || createFakeStore({ roles: Object.assign({ '': 'operator' }, opts.roles || {}) });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route('**/*', route => {
    const u = new URL(route.request().url()), p = decodeURIComponent(u.pathname);
    const json = (d, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(d) });
    if (u.origin !== ORIGIN) return route.abort();
    if (p === '/') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: read('frontend/ai365-mockup.html').replace(/\r\n/g, '\n').replace('</body>', '<script src="/static/adapter.js"></script></body>') });
    if (p === '/static/adapter.js') return route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body: read('static/adapter.js') });
    if (p === '/agent-platform') return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: read('frontend/ai365-agent-platform.html') });
    if (p === '/api/access/bootstrap') return json({ pvtree: [], groups: [], members: [], teams: [] });
    // 역할(2026-12-04): 보기 사용자 번호 없음 = 슈퍼관리자 = 플랫폼 운영자 / the role: no view-as number = the super admin = the platform operator
    if (p === '/api/agent-platform/role') return json({ role: (opts.roles || {})[u.searchParams.get('acting_user_id') || ''] || 'operator' });
    if (p === '/api/boards/notifications') return json({ unread: 0, notifications: [] });
    if (p === '/api/agent-platform/screen-agent' && route.request().method() === 'POST') {
      const b = JSON.parse(route.request().postData() || '{}');
      if (opts.saBodies) opts.saBodies.push(b);
      return route.fulfill({ status: 200, contentType: 'text/event-stream', body: saStream(b) });
    }
    if (p === '/api/agent-platform/agent-chat' && route.request().method() === 'POST') {
      const b = JSON.parse(route.request().postData() || '{}');
      if (opts.acBodies) opts.acBodies.push(b);
      return route.fulfill({ status: 200, contentType: 'text/event-stream', body: acStream(b) });
    }
    if (store.route(route)) return;
    return p.startsWith('/api/') ? json({ detail: 'stub' }, 404) : route.abort();
  });
  if (opts.lang) await page.addInitScript(lang => { try { localStorage.setItem('ai365_lang', lang); } catch (e) {} }, opts.lang);
  await page.goto(ORIGIN + url);
  return page;
}
// 앱을 열고 [AI Agent] 로 플랫폼 화면까지 / open the app and the platform view through [AI Agent]
async function openEmbedded(t, opts) {
  const page = await open(t, '/', opts);
  await page.waitForSelector('#viewHome.active .quick-action[data-qa="agentplat"]');
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  const fh = await page.waitForSelector('#viewAgentPlat .ai365-ap-frame');
  const fr = await fh.contentFrame();
  await fr.waitForSelector('#q');
  return { page, fr, fh };
}
const hash = fr => fr.evaluate(() => location.hash);
const replies = fr => fr.$$eval('.thread .msg-ai .who', e => e.length);
const thread = fr => fr.evaluate(() => ({
  users: [...document.querySelectorAll('.thread .msg-user')].map(e => e.textContent),
  lastAi: (document.querySelector('.thread .msg-ai:last-child') || { textContent: '' }).textContent,
}));
// 홈에서 보내고 그 대화의 첫 답까지 / send from the home and wait for the conversation's first reply
async function sendFromHome(fr, text) {
  if (await hash(fr) !== '#home') { await fr.evaluate(() => { location.hash = '#home'; }); await until(async () => !!(await fr.$('.home #q')), 'home'); }
  await fr.fill('#q', text);
  await fr.press('#q', 'Escape');   // @ 메뉴가 열렸으면 닫는다 / closes the @ menu if open
  await fr.press('#q', 'Enter');
  await until(async () => /^#chat\/c[a-z0-9]+$/.test(await hash(fr)) && await replies(fr) >= 1, 'chat ' + text);
  return (await hash(fr)).slice('#chat/'.length);
}
// 주소만 바뀌고 다시 그리기(hashchange) 전일 수 있어 대화 화면이 그려질 때까지 / the hash changes before the hashchange repaint, so wait for the chat screen itself
const onChat = (fr, id) => until(async () => await hash(fr) === '#chat/' + id && !!(await fr.$('.chat-head h1')) && !!(await fr.$('.thread .msg-user')), 'chat screen ' + id);
const navChats = fr => fr.$$eval('#inav [data-to^="#chat/"]', bs => bs.map(b => [b.textContent, b.getAttribute('aria-current') === 'page']));
const crumbs = page => page.$$eval('#viewAgentPlat .ai365-ap-crumbs > :not(.sep):not(.ai365-ap-back)', els => els.map(e => [e.className, e.textContent, e.getAttribute('data-ap-go') || '']));
const collapsed = page => page.$eval('#sidebar', e => e.classList.contains('collapsed'));
const active = page => page.$$eval('main.main > .view.active', vs => vs.map(v => v.id));

test('홈에서 보내면 #chat/<id> 대화 화면(머리줄 · 스레드 · 아래 고정 입력창), 홈엔 스레드가 없고, 두 번째 메시지는 같은 대화에 이어진다 / sending from the home opens the chat screen at #chat/<id>; the home keeps no thread and a second message continues the same conversation', async t => {
  const page = await open(t, '/agent-platform');
  await page.waitForSelector('.home #q');
  // 단독으로 열면 자체 머리줄(경로)이 그대로, 보기 역할 칸은 없다(2026-12-04 역할은 Ai365 가 정한다) / standalone keeps its own top bar; no role select (Ai365 sets the role)
  assert.deepEqual(await page.evaluate(() => [document.documentElement.classList.contains('embed'), getComputedStyle(document.querySelector('.top')).display, document.getElementById('crumbs').textContent, !!document.querySelector('#viewAs,#viewAsNav,[data-chg="viewas"]')]),
    [false, 'flex', '홈', false]);
  assert.equal(await page.$('.thread'), null);                                                         // 홈엔 스레드 없음 / no thread on the home
  await page.fill('#q', '현시점 재고 보여 주세요');
  await page.press('#q', 'Enter');
  await until(async () => /^#chat\/c[a-z0-9]+$/.test(await hash(page)), 'chat hash');
  const id = (await hash(page)).slice(6);
  await until(async () => await replies(page) === 1, 'first reply');
  const s1 = await page.evaluate(() => ({
    title: document.querySelector('.chat-head h1').textContent, crumbs: document.getElementById('crumbs').textContent,
    users: [...document.querySelectorAll('.thread .msg-user')].map(e => e.textContent),
    who: document.querySelector('.thread .msg-ai .who-name').textContent, chips: [...document.querySelectorAll('.thread .msg-ai [data-act="reply"]')].map(b => b.dataset.v),
    ph: document.getElementById('q').placeholder, footSticky: getComputedStyle(document.querySelector('.chat-foot')).position,
    footHasScope: !!document.querySelector('.chat-foot .scope-bar'), threadW: Math.round(document.querySelector('.chat-body').getBoundingClientRect().width),
  }));
  assert.deepEqual(s1, { title: '현시점 재고 보여 주세요', crumbs: '홈대화 목록현시점 재고 보여 주세요', users: ['현시점 재고 보여 주세요'], who: '재고 조회',
    chips: ['DRAM-KIT', 'SSD-512', 'PROBE-01'], ph: '품목 코드 입력', footSticky: 'sticky', footHasScope: true, threadW: 848 });
  await shot(page, 'ap_1_chat.png');
  // [새 대화] → 홈(스레드 없음, 입력창 비고 포커스) / [New chat] → the home (no thread, empty focused composer)
  await page.click('.chat-head [data-act="chat-new"]');
  await until(async () => await hash(page) === '#home' && await page.evaluate(() => document.activeElement && document.activeElement.id === 'q'), 'home focus');
  assert.deepEqual([await page.$('.thread'), await page.$eval('#q', e => e.value)], [null, '']);
  // 메뉴에서 다시 열고 두 번째 메시지 = 대기 단계의 답 / reopen from the nav; the second message answers the pending step
  await page.click('#inav [data-to="#chat/' + id + '"]');
  await onChat(page, id);
  await page.fill('#q', 'DRAM-KIT');
  await page.press('#q', 'Enter');
  await until(async () => await replies(page) === 2, 'second reply');
  const s2 = await thread(page);
  assert.deepEqual(s2.users, ['현시점 재고 보여 주세요', 'DRAM-KIT']);
  assert.match(s2.lastAi, /본사 창고의 DRAM-KIT 가용 수량은 128입니다\./);
  assert.equal(await page.$eval('#q', e => e.placeholder), '에이전트나 API에게 요청하세요 · @로 고르기');   // 대기 단계가 끝났다 / the pending step is done
  // 같은 대화 안의 답 칩(새 요청 → 칩으로 답) / a reply chip inside the same conversation (a new request, answered by a chip)
  await page.fill('#q', 'ORD-1001 수량 바꿔줘');
  await page.press('#q', 'Enter');
  await until(async () => await replies(page) === 3, 'qty ask');
  await page.click('.thread .msg-ai:last-child [data-act="reply"][data-v="5"]');
  await until(async () => !!(await page.$('.thread .msg-ai:last-child .confirm-box')), 'write confirm');
  assert.deepEqual(await page.$$eval('.thread .msg-ai:last-child [data-act="reply"]', bs => bs.map(b => [b.textContent, b.disabled])), [['확인 후 실행', false], ['취소', false]]);
  assert.equal(await page.evaluate(() => location.hash), '#chat/' + id);
});

test('오른쪽 메뉴 \'대화\' = 최근 5개(지금 대화 강조) + 대화 모두 보기 → #chats(제목 · 마지막 메시지 · 지우기), 새로 고쳐도 남는다 / the nav lists the five latest conversations (current highlighted) and see-all opens #chats with title, last message time and delete; a reload keeps them', async t => {
  const page = await open(t, '/agent-platform');
  await page.waitForSelector('.home #q');
  assert.deepEqual([await navChats(page), await page.$eval('#inav .inav-empty', e => e.textContent)], [[], '아직 대화가 없습니다.']);
  const texts = ['구매팀 구성원 알려 줘', '영업팀 팀장 누구야?', 'SSD-512 재고 얼마나 남았어?', 'WEB-1203-002 주문 내용 보여 줘', '오늘 입금 내역 보여 줘', 'DRAM-KIT 재고 얼마나 남았어?'];
  for (const x of texts) await sendFromHome(page, x);
  // 최근 5개, 마지막 메시지 순, 지금 대화만 강조 / the five latest by last message, only the current one highlighted
  assert.deepEqual(await navChats(page), texts.slice(1).reverse().map((x, i) => [x, i === 0]));
  assert.deepEqual(await page.$$eval('#inav .inav-label', ls => ls.map(l => l.textContent)), ['쓰기', '만들기', '관리', '운영']);   // 하는 일 기준 네 묶음, 대화는 '쓰기' 맨 위(2026-12-05) / four groups by job, chats on top of '쓰기'
  await shot(page, 'ap_2_nav.png');
  await page.click('#inav [data-to="#chats"]');
  await until(async () => await hash(page) === '#chats' && (await page.$$('#page tbody [data-act="chat-del"]')).length === 6, 'chats');
  const rows = () => page.$$eval('#page tbody tr', trs => trs.map(tr => [tr.cells[0].textContent, /^오늘 \d\d:\d\d$/.test(tr.cells[1].textContent), !!tr.querySelector('[data-act="chat-del"]')]));
  assert.deepEqual(await rows(), texts.slice().reverse().map(x => [x, true, true]));
  assert.equal(await page.$eval('#inav [data-to="#chats"]', b => b.getAttribute('aria-current')), 'page');
  // 지우기: 확인 창 → 지우기 / delete: confirm dialog → 지우기
  await page.click('#page tbody tr:first-child [data-act="chat-del"]');
  await page.waitForSelector('#cfmDlg[open]');
  assert.match(await page.$eval('#cfmBody', e => e.textContent), /DRAM-KIT 재고 얼마나 남았어\? 대화를 지웁니다/);
  await page.click('#cfmOk');
  await until(async () => (await rows()).length === 5, 'deleted');
  assert.deepEqual((await navChats(page)).map(r => r[0]), texts.slice(0, 5).reverse());
  // 새로 고침: 대화 · 메시지가 남는다 / reload: conversations and messages stay
  await page.reload();
  await page.waitForSelector('#page tbody tr');
  assert.deepEqual((await rows()).map(r => r[0]), texts.slice(0, 5).reverse());
  await page.click('#page tbody tr:last-child [data-act="go"]');
  await until(async () => /^#chat\//.test(await hash(page)) && await replies(page) === 1, 'restored chat');
  const s = await thread(page);
  assert.deepEqual(s.users, ['구매팀 구성원 알려 줘']);
  assert.match(s.lastAi, /구매팀 구성원은 7명이고 팀장은 김민준입니다\./);
  // 없는 대화 주소 / an unknown conversation address
  await page.evaluate(() => { location.hash = '#chat/cnope0000'; });
  await until(async () => (await page.$eval('#page h1', e => e.textContent)) === '대화를 찾을 수 없습니다', 'not found');
});

test('에이전트로 넘기면 실행 화면(from=<대화>)에 [대화로 돌아가기], 누르면 그 대화로 / an agent hand-off opens the run view with 대화로 돌아가기, which returns to that conversation', async t => {
  const page = await open(t, '/agent-platform');
  await page.waitForSelector('.home #q');
  // 2026-12-04 예시는 여러 에이전트 질문이라 직접 친다. 오케스트레이터 스텁이 없어(404) 낱말 라우터가 짧은 안내와 함께 답한다
  // the examples now ask several agents, so type it; the orchestrator is not stubbed (404), so the keyword router answers with a short note
  await page.fill('#q', '@출하 준비 점검 열어 줘');
  await page.press('#q', 'Escape');
  await page.press('#q', 'Enter');
  await until(async () => /^#chat\//.test(await hash(page)) && !!(await page.$('.thread .msg-ai:last-child [data-act="reply"][data-v="확인"]')), 'hand-off ask');
  const id = (await hash(page)).slice(6);
  assert.match((await thread(page)).lastAi, /이 에이전트의 실행 화면으로 이동할까요\?/);
  assert.equal(await page.$eval('.thread .msg-ai:last-child .fb-note', e => e.textContent), '오케스트레이터에 연결하지 못해 낱말 규칙으로 답합니다.');
  await page.click('.thread .msg-ai:last-child [data-act="reply"][data-v="확인"]');
  await until(async () => await hash(page) === '#agent/ship-check?view=run&from=' + id, 'run view');
  await page.waitForSelector('.run-frame');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.back-chat').textContent, document.querySelector('.back-chat').dataset.to, document.querySelector('#page h1').textContent]),
    ['대화로 돌아가기', '#chat/' + id, '출하 준비 점검']);
  await shot(page, 'ap_3_run.png');
  await page.click('.back-chat');
  await onChat(page, id);
  const s = await thread(page);
  assert.deepEqual(s.users, ['@출하 준비 점검 열어 줘', '확인']);
  assert.match(s.lastAi, /출하 준비 점검 실행 화면을 열었습니다\./);
  assert.equal(await page.$eval('.thread .msg-ai:last-child [data-act="go"]', b => b.dataset.to), '#agent/ship-check?view=run&from=' + id);   // 다시 열기 / open it again
  // 목록에서 연 실행 화면엔 돌아가기가 없다 / a run view opened from the list has no way back to a conversation
  await page.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  await page.waitForSelector('.run-frame');
  assert.equal(await page.$('.back-chat'), null);
});

test('앱 안: ?embed=1 · 사이드바 접기 · 자체 머리줄 숨김 · 메뉴 맨 아래는 내 역할(읽기 전용) · 플랫폼 경로가 앱 머리줄 하나로 합쳐지고 누르면 그 화면으로 / embedded: ?embed=1, sidebar collapsed, own top bar hidden, my role (read-only) at the nav bottom, and the platform trail drawn in the app header (a click navigates the frame)', async t => {
  const page = await open(t, '/');
  await page.waitForSelector('#viewHome.active .quick-action[data-qa="agentplat"]');
  assert.equal(await collapsed(page), false);
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  const fh = await page.waitForSelector('#viewAgentPlat .ai365-ap-frame');
  const fr = await fh.contentFrame();
  await fr.waitForSelector('#q');
  assert.deepEqual([await active(page), await collapsed(page), await fh.getAttribute('src')], [['viewAgentPlat'], true, '/agent-platform?embed=1']);
  assert.deepEqual(await fr.evaluate(() => [document.documentElement.classList.contains('embed'), getComputedStyle(document.querySelector('.top')).display, !!document.querySelector('#viewAs,#viewAsNav,[data-chg="viewas"]'), getComputedStyle(document.getElementById('inav')).display,
    document.querySelector('#inav .inav-foot').textContent]),
    [true, 'none', false, 'flex', '내 역할 · 플랫폼 운영자역할은 Ai365 관리 센터 › 접근 권한 설정에서 정합니다.']);   // 슈퍼관리자 = 플랫폼 운영자(숨긴 메뉴 없음) / the super admin is the platform operator (nothing hidden)
  await until(async () => JSON.stringify(await crumbs(page)) === JSON.stringify([['cur', 'AI Agent', '']]), 'home trail');
  // 머리줄 모양 = 앱 Breadcrumb(60 · 14/20 · #3E424B · 첫 ‹ 20) / the header looks like the app Breadcrumb
  assert.deepEqual(await page.evaluate(() => {
    const h = document.querySelector('#viewAgentPlat .ai365-ap-head'), n = h.querySelector('.ai365-ap-crumbs'), b = h.querySelector('.ai365-ap-back svg'), cs = getComputedStyle(n);
    return [Math.round(h.getBoundingClientRect().height), cs.fontSize, cs.lineHeight, cs.color, Math.round(b.getBoundingClientRect().width), getComputedStyle(h.querySelector('.cur')).fontWeight, h.querySelector('.ai365-ap-tag').textContent];
  }), [60, '14px', '20px', 'rgb(62, 66, 75)', 20, '600', '데모']);
  await shot(page, 'ap_4_embed_home.png');
  // 플랫폼 안에서 옮기면 머리줄이 따라온다 / moving inside the platform updates the header
  await fr.click('#inav [data-to="#agents"]');
  await until(async () => JSON.stringify(await crumbs(page)) === JSON.stringify([['lk', 'AI Agent', '#home'], ['lk', '쓰기', '#chats'], ['cur', 'AI Agent 리스트', '']]), 'agents trail');
  await fr.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  await until(async () => (await crumbs(page)).map(c => c[1]).join('>') === 'AI Agent>쓰기>AI Agent 리스트>출하 준비 점검', 'run trail');
  await page.click('#viewAgentPlat .ai365-ap-crumbs .lk:has-text("AI Agent 리스트")');   // 가운데 경로 누르기 / a middle crumb
  await until(async () => await hash(fr) === '#agents', 'crumb → #agents');
  await page.click('#viewAgentPlat .ai365-ap-crumbs [data-ap-go="#home"]');            // 'AI Agent' = 플랫폼 홈 / 'AI Agent' = the platform home
  await until(async () => await hash(fr) === '#home', 'crumb → #home');
  // 대화의 경로 / a conversation's trail
  const id = await sendFromHome(fr, '구매팀 구성원 알려 줘');
  await until(async () => JSON.stringify(await crumbs(page)) === JSON.stringify([['lk', 'AI Agent', '#home'], ['lk', '대화 목록', '#chats'], ['cur', '구매팀 구성원 알려 줘', '']]), 'chat trail');
  assert.deepEqual(await navChats(fr), [['구매팀 구성원 알려 줘', true]]);
  await shot(page, 'ap_5_embed_chat.png');
  await page.click('#viewAgentPlat .ai365-ap-crumbs [data-ap-go="#chats"]');
  await until(async () => await hash(fr) === '#chats' && !!(await fr.$('#page tbody [data-act="chat-del"]')), 'crumb → #chats');
  assert.equal(await fr.$eval('#page tbody tr:first-child [data-act="go"]', b => b.dataset.to), '#chat/' + id);
  // 칸으로 이동(?sec=)해도 앱 문서는 굴러가지 않는다(2026-12-04: 코딩 플랫폼에서는 그 칸이 든 '설정' 탭 안에서 굴린다)
  // a section jump (?sec=) does not scroll the app document (since 2026-12-04 it scrolls inside the coding platform's settings tab)
  await fr.evaluate(() => { location.hash = '#dev/ship-check?sec=flow'; });
  await fr.waitForSelector('#sec-flow details[open]');
  await until(async () => (await fr.$eval('#cpPane-settings', e => e.scrollTop)) > 0, 'settings pane scrolled');
  assert.deepEqual([await page.evaluate(() => document.scrollingElement.scrollTop), await fr.$eval('#scroll', e => e.scrollTop)], [0, 0]);
  // 역할 전환은 플랫폼에 없다: 수준은 관리 센터가 정하고(→ test_agent_platform_access_ui.cjs) 슈퍼관리자는 관리 화면까지 본다
  // no role switch inside the platform: the Admin Center sets the level (see test_agent_platform_access_ui.cjs) and the super admin sees the admin pages
  await fr.evaluate(() => { location.hash = '#users'; });
  await until(async () => (await fr.$eval('#page h1', e => e.textContent)) === '사용자 및 권한', 'users page');
  assert.doesNotMatch(await fr.$eval('#page', e => e.textContent), /보기 역할/);
});

test('머리줄은 그 iframe 이 보낸 경로만 듣고(이름표는 글로), 플랫폼은 부모가 보낸 \'#\' 주소만 따른다 / the header only listens to its own frame (labels as text) and the platform only follows # hashes from its parent', async t => {
  const { page, fr } = await openEmbedded(t);
  await until(async () => (await crumbs(page)).length === 1, 'home trail');
  // 앱 창 자신이 보낸 같은 모양의 메시지는 무시 / the same message from the app window itself is ignored
  await page.evaluate(() => window.postMessage({ type: 'ai365-ap-crumbs', items: [{ label: '가짜', hash: '#agents' }] }, '*'));
  await page.waitForTimeout(150);
  assert.deepEqual(await crumbs(page), [['cur', 'AI Agent', '']]);
  // iframe 이 보낸 이름표는 글로, '#' 아닌 주소는 버린다 / frame labels render as text and non-'#' hashes are dropped
  await fr.evaluate(() => parent.postMessage({ type: 'ai365-ap-crumbs', items: [{ label: '<img src=x onerror="window.__x=1">', hash: 'javascript:alert(1)' }, { label: '끝', hash: '' }] }, location.origin));
  await until(async () => (await crumbs(page)).length === 3, 'frame trail');
  assert.deepEqual(await crumbs(page), [['lk', 'AI Agent', '#home'], ['tx', '<img src=x onerror="window.__x=1">', ''], ['cur', '끝', '']]);
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('#viewAgentPlat .ai365-ap-crumbs img').length, window.__x || 0]), [0, 0]);
  // 플랫폼: 자기 자신이 보낸 이동 · '#' 아닌 주소는 무시, 부모의 '#' 주소는 따른다 / the platform ignores its own message and non-'#' hashes, follows the parent's '#' hash
  await fr.evaluate(() => window.postMessage({ type: 'ai365-ap-go', hash: '#agents' }, '*'));
  await page.evaluate(() => document.querySelector('#viewAgentPlat .ai365-ap-frame').contentWindow.postMessage({ type: 'ai365-ap-go', hash: 'javascript:alert(1)' }, location.origin));
  await page.waitForTimeout(150);
  assert.ok(['', '#home'].includes(await hash(fr)));
  await page.evaluate(() => document.querySelector('#viewAgentPlat .ai365-ap-frame').contentWindow.postMessage({ type: 'ai365-ap-go', hash: '#runs' }, location.origin));
  await until(async () => await hash(fr) === '#runs', 'parent → #runs');
  await until(async () => (await crumbs(page)).map(c => c[1]).join('>') === 'AI Agent>운영>실행 이력', 'runs trail');
});

test('처음 들어오면 플랫폼 홈(2026-12-04): 앱 안은 다시 들어오면 #home, 새로 읽는 틀도 마지막 주소를 되살리지 않고(대화 목록은 그대로), 단독 실행은 되살린다 / entering starts at the platform home: embedded re-entry goes to #home, a freshly loaded frame does not restore the last address (conversations stay), standalone still restores it', async t => {
  const { page, fr } = await openEmbedded(t);
  const id = await sendFromHome(fr, '구매팀 구성원 알려 줘');
  assert.equal(await page.evaluate(() => JSON.parse(sessionStorage.getItem('ai365-agent-platform')).hash), '#chat/' + id);
  // 나갔다 다시 들어오면(이미 읽힌 틀) 홈으로 / leaving and entering again (the frame is already loaded) lands on the home
  await page.click('#viewAgentPlat [data-ap-back]');
  await page.waitForSelector('#viewHome.active');
  await page.click('#viewHome .quick-action[data-qa="agentplat"]');
  await until(async () => await hash(fr) === '#home' && !!(await fr.$('.home #q')), 're-entry home');
  assert.deepEqual(await navChats(fr), [['구매팀 구성원 알려 줘', false]]);
  // 새로 읽는 틀: 저장된 마지막 주소(#runs)가 있어도 홈에서 시작, 대화 목록은 남는다 / a frame loading anew starts at the home despite the saved #runs; conversations stay
  await fr.evaluate(() => { location.hash = '#runs'; });
  await until(async () => (await fr.$eval('#page h1', e => e.textContent).catch(() => '')) === '실행 이력', 'runs');
  assert.equal(await page.evaluate(() => JSON.parse(sessionStorage.getItem('ai365-agent-platform')).hash), '#runs');
  await fr.goto(ORIGIN + '/agent-platform?embed=1');
  await fr.waitForSelector('.home #q');
  assert.deepEqual([await hash(fr), await navChats(fr)], ['', [['구매팀 구성원 알려 줘', false]]]);
  // 단독 실행은 마지막 주소를 되살린다 / standalone restores the last address
  const solo = await open(t, '/agent-platform#runs');
  await until(async () => (await solo.$eval('#page h1', e => e.textContent).catch(() => '')) === '실행 이력', 'standalone runs');
  await solo.goto(ORIGIN + '/agent-platform');
  await until(async () => await hash(solo) === '#runs' && (await solo.$eval('#page h1', e => e.textContent).catch(() => '')) === '실행 이력', 'standalone restore');
});

test('사이드바: 들어오면 접고, 나갈 때는 들어오기 전에 펼쳐져 있었고 그사이 사용자가 펼치지 않았을 때만 다시 편다 / sidebar: collapsed on entering; leaving restores it only if it was expanded before and the user did not expand it meanwhile', async t => {
  const page = await open(t, '/');
  await page.waitForSelector('#viewHome.active .quick-action[data-qa="agentplat"]');
  const enter = async () => { await page.click('#viewHome .quick-action[data-qa="agentplat"]'); await page.waitForSelector('#viewAgentPlat.active'); };
  const leave = async () => { await page.click('#viewAgentPlat [data-ap-back]'); await page.waitForSelector('#viewHome.active'); };
  const userExpand = () => page.evaluate(() => document.getElementById('sidebar').click());   // 목업: 접힌 사이드바를 누르면 편다 / the mockup expands a collapsed sidebar on click
  // 1) 펼침 → 들어오면 접힘 → 나가면 다시 펼침 / expanded → collapsed inside → expanded again after leaving
  assert.equal(await collapsed(page), false);
  await enter(); assert.equal(await collapsed(page), true);
  await leave(); assert.equal(await collapsed(page), false);
  // 2) 안에서 사용자가 폈다가 다시 접었으면 그 선택(접힘)을 둔다 / the user expanded and collapsed again inside: their choice (collapsed) stays
  await enter(); await userExpand(); assert.equal(await collapsed(page), false);
  await page.click('#collapseBtn'); assert.equal(await collapsed(page), true);
  await leave(); assert.equal(await collapsed(page), true);
  // 3) 들어오기 전부터 접혀 있었으면 나가도 접힘 / collapsed before entering: still collapsed after leaving
  await enter(); assert.equal(await collapsed(page), true);
  await leave(); assert.equal(await collapsed(page), true);
  // 4) 펼침 → 안에서 사용자가 펼침 → 나가도 펼친 그대로 / expanded → the user expands inside → stays expanded after leaving
  await userExpand(); assert.equal(await collapsed(page), false);
  await enter(); assert.equal(await collapsed(page), true);
  await userExpand(); assert.equal(await collapsed(page), false);
  await leave(); assert.equal(await collapsed(page), false);
  // 5) 다른 화면으로 나가도(showView) 되돌린다 / leaving for another view (showView) restores too
  await enter(); assert.equal(await collapsed(page), true);
  await page.evaluate(() => showView('resource'));
  assert.deepEqual([await active(page), await collapsed(page)], [['viewResource'], false]);
});

test('영어: 머리줄 고정 글(데모 · 홈으로)은 언어를 따르고 플랫폼 경로는 플랫폼 글 그대로 / English: the header fixed labels follow the language, the platform crumbs stay as sent', async t => {
  const { page, fr } = await openEmbedded(t, { lang: 'en' });
  await fr.click('#inav [data-to="#agents"]');
  await until(async () => (await crumbs(page)).length === 3, 'agents trail');
  const fixed = () => page.evaluate(() => [document.querySelector('#viewAgentPlat .ai365-ap-tag').textContent, document.querySelector('#viewAgentPlat [data-ap-back]').getAttribute('aria-label'),
    document.querySelector('#viewAgentPlat .ai365-ap-crumbs').getAttribute('aria-label')]);
  assert.deepEqual(await fixed(), ['Demo', 'Back to Home', 'Location']);
  assert.deepEqual((await crumbs(page)).map(c => c[1]), ['AI Agent', '쓰기', 'AI Agent 리스트']);
  await page.click('#ai365-lang-toggle');                                              // → 한국어 / → Korean
  await until(async () => (await fixed())[0] === '데모', 'repaint after toggle');
  assert.deepEqual(await fixed(), ['데모', '홈으로', '위치']);
});

// agent.json 탭(줄 번호 보기)을 JSON 으로 / reads the agent.json tab (a line-numbered view) back as JSON
const agentJsonOf = page => page.$eval('#cpJson pre', e => JSON.parse(e.textContent.replace(/^\d+/gm, '')));

test('AI Agent 개발 및 등록 = 코딩 플랫폼(2026-12-04): #dev 는 내 에이전트 목록, 행을 누르면 #dev/<id>(오른쪽 메뉴 숨김 · 폭 전체 · 정리한 위 줄(상태 알약 하나 · 버전 드롭다운 · 환경 글자) · 아이콘 칸 · 가운데 탭 · 오른쪽 만들기 도우미 · 아래 에이전트 시험), 옛 #studio/<id> 는 넘어온다 / AI Agent development is a coding platform: #dev lists my agents, a row opens the full-width platform at #dev/<id> (a tidied top row with one status pill, a version dropdown and the environment as text), and the old #studio/<id> redirects', async t => {
  const page = await open(t, '/agent-platform#dev');
  await page.waitForSelector('#page .dev-card');
  // 목록 = 카드(2026-12-05): 이름 · 상태 · 종류 · 버전 · 도구 수 · 시험 · 마지막 수정(보통 화면, 메뉴 보임) / the list is cards: name, status, type, version, tools, scenarios, last edit
  assert.deepEqual(await page.$$eval('#page .dev-card', cs => cs.map(c => [c.querySelector('.name-btn').textContent, [...c.querySelectorAll('.dev-card-top .pill')].map(p => p.textContent).join(),
    [...c.querySelectorAll('.chips .pill')].map(p => p.textContent).join(), [...c.querySelectorAll('.dev-facts div')].map(d => d.querySelector('dt').textContent + ' ' + d.querySelector('dd').textContent)])),
    [['출하 준비 점검', '활동 중,v3 승인 대기', '화면 + 지시문', ['버전 게시 v2 · 후보 v3', '도구 3개', '시험 시나리오 3개 · 실행 전', '마지막 수정 12-02 16:40']],
      ['은행 입금 대사', '초안', '화면 + 지시문', ['버전 게시본 없음 · 후보 v1', '도구 1개', '시험 시나리오 2개 · 실행 전', '마지막 수정 12-01 10:20']],
      ['재고 예측 계산기', '초안', 'Dockerfile · Python', ['버전 게시본 없음', '도구 1개', '시험 시나리오 없음', '마지막 수정 12-03 18:20']]]);
  assert.equal(await page.evaluate(() => getComputedStyle(document.getElementById('inav')).display), 'flex');
  await shot(page, 'ap_6_dev_list.png');
  await page.click('#page .dev-card:first-child .dev-facts');                         // 카드 어디를 눌러도 / anywhere on the card
  await until(async () => await hash(page) === '#dev/ship-check' && !!(await page.$('.cp .sa-frame')), 'platform');
  const s = await page.evaluate(() => ({
    nav: getComputedStyle(document.getElementById('inav')).display, full: Math.round(document.getElementById('cp').getBoundingClientRect().width) === window.innerWidth,
    crumbs: document.getElementById('crumbs').textContent, h1: document.querySelector('#page h1').textContent, focus: document.activeElement.tagName,
    rail: [...document.querySelectorAll('.cp-rail [data-act="cp-side"]')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? ' *' : '')),
    tabs: [...document.querySelectorAll('.cp-tabs [role=tab]')].map(b => b.textContent + (b.getAttribute('aria-selected') === 'true' ? ' *' : '')),
    btabs: [...document.querySelectorAll('.cp-btabs [role=tab]')].map(b => b.textContent),
    // 위 줄 정리(2026-12-04): 상태 알약 하나 · 버전 드롭다운 하나 · 환경은 글자만 · 저장 상태 · [에이전트 시험] / the tidied top row
    pills: [...document.querySelectorAll('.cp-head .pill')].map(p => p.textContent), ver: document.querySelector('.cp-head .cp-ver').textContent,
    env: document.querySelector('.cp-head .cp-envt').textContent, envChips: document.querySelectorAll('.cp-head .cp-env, .cp-head .cp-vers').length,
    save: document.getElementById('agFootMsg').textContent, test: document.querySelector('.cp-head [data-act="cp-test"]').textContent, pub: document.querySelector('.cp-head [data-act="cp-pub"]').textContent,
    widths: ['.cp-side', '#cpRight'].map(x => Math.round(document.querySelector(x).getBoundingClientRect().width)), right: !!document.querySelector('#cpRight #saIn'),
    helper: document.querySelector('#cpRight .sa-head b').textContent,
  }));
  assert.deepEqual(s, { nav: 'none', full: true, crumbs: '홈만들기AI Agent 개발 및 등록출하 준비 점검', h1: '출하 준비 점검', focus: 'H1',
    rail: ['API *', '파일', '시험', '버전', '설정'], tabs: ['미리보기 *', 'agent.json', '지시문.md', 'screen.html', '변경'], btabs: ['에이전트 시험', '추적', '로그', '문제 0'],
    pills: ['활동 중'], ver: 'v3 · 승인 대기', env: '환경 · 개발', envChips: 0, save: '저장됨', test: '시험 실행', pub: '확인 후 게시', widths: [260, 360], right: true, helper: '만들기 도우미' });
  // 버전 드롭다운 = 왼쪽 버전 칸과 같은 동작(고르면 그 스냅숏을 보기 전용으로) / the version dropdown works like the versions panel (a snapshot opens read-only)
  await page.click('.cp-head [data-act="cp-ver-menu"]');
  assert.deepEqual(await page.$$eval('.cp-verp .menu [role="menuitemradio"]', bs => bs.map(b => [b.querySelector('b').textContent, (b.querySelector('small') || { textContent: '' }).textContent, b.getAttribute('aria-checked')])),
    [['초안', '고치는 중 · 자동 저장', 'true'], ['v3 · 승인 대기', '판매 주문 등록 단계 추가', 'false'], ['v2 · 게시', '재고 판정 추가', 'false'], ['v1 · 주문 조회만', '', 'false']]);
  await page.click('.cp-verp .menu [data-v="2"]');
  await until(async () => (await page.$eval('.cp-head .cp-ver', e => e.textContent)) === 'v2 · 게시 보기' && !(await page.$('.cp-verp .menu')), 'v2 view');
  assert.equal(await page.$eval('.sa-frame', f => f.dataset.v), '2');
  await page.click('.cp-head [data-act="cp-ver-menu"]');
  await page.click('.cp-verp .menu [data-v="draft"]');
  await until(async () => (await page.$eval('.cp-head .cp-ver', e => e.textContent)) === 'v3 · 승인 대기', 'back to the draft');
  // API 칸: 업무 자동화 관리자가 허용한 API, 그룹별, 상태(붙음 · 쓰기 · 내 호출 권한) / the API panel: allowed APIs by group with status pills
  assert.match(await page.$eval('#cpSide .cp-sh', e => e.textContent), /리소스 관리 › 업무 자동화에서 업무 자동화 관리자가 허용한 API만 붙일 수 있습니다/);
  assert.deepEqual(await page.$$eval('#cpSide .cp-api', bs => bs.map(b => [b.dataset.v, [...b.querySelectorAll('.pill')].map(p => p.textContent).join(',')])),
    [['inventory.read', '붙음'], ['order.read', '붙음'], ['salesorder.create', '붙음,쓰기'], ['bank.deposit.read', '권한 없음'], ['organization.read', '']]);
  await shot(page, 'ap_7_dev_platform.png');
  // 옛 #studio/<id> 는 #dev/<id> 로 / the old #studio/<id> lands on #dev/<id>
  await page.evaluate(() => { location.hash = '#studio/bank-recon'; });
  await until(async () => await hash(page) === '#dev/bank-recon' && (await page.$eval('#page h1', e => e.textContent)) === '은행 입금 대사', 'studio redirect');
});

test('코딩 플랫폼: 아이콘 칸 바꾸기 · API 붙이기/빼기가 agent.json 에 · 지시문 편집과 초안 유지 · 아래 칸 접기와 [에이전트 시험](실행 엔진 스텁의 답) · 시험 질문 · 자동 저장(승인 대기 후보는 그대로) / the platform: icon panels, attach and detach reflected in agent.json, instructions and drafts survive, the bottom panel collapses and the agent test answers from the runtime stub, test questions, and autosave (the pending candidate stays)', async t => {
  const acBodies = [];
  const page = await open(t, '/agent-platform#dev/ship-check', { acBodies });
  await page.waitForSelector('.cp .sa-frame');
  await page.evaluate(() => { document.querySelector('.sa-frame').dataset.mark = 'keep'; });
  const side = async v => { await page.click('.cp-rail [data-v="' + v + '"]'); return page.$eval('#cpSide', e => e.getAttribute('aria-label')); };
  // 아이콘 칸: 파일 · 시험 · 버전은 옆 칸만 바꾼다(미리보기 틀 그대로) / files, tests and versions only swap the side panel (the preview frame stays)
  assert.equal(await side('files'), '파일');
  assert.deepEqual(await page.$$eval('#cpSide [data-act="cp-file"] .lname', e => e.map(x => x.textContent)), ['agent.json', '지시문.md', 'screen.html', 'tests.json']);
  assert.equal(await side('tests'), '시험 시나리오');
  assert.deepEqual(await page.$$eval('#cpSide .cp-scen-q b', e => e.map(x => x.textContent)), ['WEB-1203-005 출하 준비 점검하고 출하할 수 있으면 판매 주문까지 등록해 줘', 'WEB-1203-002 출하 가능한지 확인해 줘', '출하 점검해 줘']);
  assert.equal(await side('versions'), '버전');
  // 버전 칸 = 초안 + 게시 요청 때 만든 스냅숏(보기 전용) / the versions panel: the draft plus the snapshots made on publish requests
  assert.deepEqual(await page.$$eval('#cpSide [data-act="pv-ver"]', e => e.map(x => [x.querySelector('.lname').textContent, x.querySelector('.lsub').textContent])),
    [['초안', 'v3와 같음'], ['v3 · 승인 대기', '판매 주문 등록 단계 추가'], ['v2 · 게시', '재고 판정 추가'], ['v1 · 주문 조회만', '']]);
  assert.equal(await page.$eval('.sa-frame', f => f.dataset.mark), 'keep');
  // 설정 = 코드 없이 만드는 양식(가운데 '설정' 탭), 절차(선택)는 접혀 있다 / settings: the no-code form as a centre tab, the procedure folded
  assert.equal(await side('settings'), '설정');
  await until(async () => (await page.$eval('#cpTab-settings', b => b.getAttribute('aria-selected')).catch(() => '')) === 'true', 'settings tab');
  assert.deepEqual(await page.$$eval('#cpPane-settings .secs > section', e => e.map(x => x.id)), ['sec-basic', 'sec-input', 'sec-instr', 'sec-tools', 'sec-confirm', 'sec-flow']);
  assert.equal(await page.$eval('#sec-flow details', d => d.open), false);
  // API 붙이기 · 빼기 → agent.json / attach and detach show in agent.json
  await side('api');
  await page.click('#cpSide [data-act="cp-open-api"][data-v="organization.read"]');
  await page.waitForSelector('#cpPane-api_organization_read [data-act="cp-attach"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cpTab-api_organization_read').getAttribute('aria-selected'), document.querySelector('#cpPane-api_organization_read h2').textContent,
    [...document.querySelectorAll('#cpPane-api_organization_read tbody td:first-child')].map(td => td.textContent), /"department"/.test(document.querySelector('#cpPane-api_organization_read pre.json').textContent)]),
    ['true', '조직 조회', ['department'], true]);
  assert.deepEqual((await agentJsonOf(page)).tools.map(x => x.api), ['order.read', 'inventory.read', 'salesorder.create']);
  await page.click('#cpPane-api_organization_read [data-act="cp-attach"]');
  await until(async () => (await agentJsonOf(page)).tools.some(x => x.api === 'organization.read'), 'attached');
  // 자동 저장: 붙이는 즉시 초안(에이전트 기록)에 저장, 승인 대기 중인 v3 에는 없다고 저장 상태 · 버전 이름 · 안내가 말한다
  // autosave: saved into the draft at once; the save state, the version label and a notice say the pending v3 lacks it
  // 서버 저장소에 0.6초 모아 PUT(2026-12-05) / a batched PUT to the store
  await until(async () => (await page.$eval('#agFootMsg', e => e.textContent)) === '저장됨 · 방금 · v3 승인 대기에는 없음', 'saved');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('agFootMsg').textContent, document.activeElement.dataset.act,
    [...document.querySelectorAll('#cpSide .cp-api[data-v="organization.read"] .pill')].map(p => p.textContent), [...document.querySelectorAll('#sec-tools .cp-tool b')].map(b => b.textContent),
    agentOf('ship-check').tools.join(), document.querySelector('.cp-head .cp-ver').textContent]),
    ['저장됨 · 방금 · v3 승인 대기에는 없음', 'cp-detach', ['붙음'], ['웹 주문 조회', '재고 조회', '판매 주문 등록', '조직 조회'], 'order.read,inventory.read,salesorder.create,organization.read', '초안 · v3 이후 고침']);
  await until(async () => (await page.$eval('#toast', e => e.hidden ? '' : e.textContent)) === '승인 대기 중인 v3에는 이 변경이 들어가지 않습니다. 게시하려면 새 후보로 다시 요청하세요.', 'pending notice');
  await page.click('#cpPane-api_organization_read [data-act="cp-detach"]');
  await until(async () => !(await agentJsonOf(page)).tools.some(x => x.api === 'organization.read'), 'detached');
  await page.click('[data-act="cp-tab-close"][data-v="api:organization.read"]');        // 연 탭 닫기 / close the opened tab
  await until(async () => !(await page.$('#cpTab-api_organization_read')) && (await page.$eval('.cp-tabs [aria-selected="true"]', b => b.dataset.v)) === 'settings', 'tab closed');
  // 지시문.md: 설정의 지시문과 같은 글, 탭을 바꾸고 목록에 다녀와도(뒤로) 남는다 / 지시문.md shares the settings text and survives tab switches and a trip to the list
  const TEXT = '# 출하 준비 점검\n\n## 할 일\n- 시험 문장';
  await page.click('#cpTab-instr');
  await page.fill('#cpInstr', TEXT);
  assert.deepEqual(await page.evaluate(() => [document.querySelector('#sec-instr textarea').value, document.querySelector('#cpPane-instr [data-instr-n]').textContent, document.getElementById('cpInstr').value.length]),
    [TEXT, TEXT.length + '자 · 초안에 자동 저장', TEXT.length]);
  assert.equal(await page.$eval('#cpInstr', e => e.maxLength), 6000);   // 실행 엔진 · 만들기 도우미의 지시문 한도 / the runtime's and the build helper's cap
  assert.match((await agentJsonOf(page)).instructions, /^지시문\.md$/);
  await page.click('#cpTab-preview');
  await page.click('#cpTab-instr');
  assert.equal(await page.$eval('#cpInstr', e => e.value), TEXT);
  await page.click('.cp-head [data-to="#dev"]');
  await until(async () => await hash(page) === '#dev' && !!(await page.$('#page .dev-card .name-btn')), 'list');
  // 목록: 게시 전 변경 표시 · 마지막 수정이 바뀐다(자동 저장) / the list marks unpublished changes and the last-modified time moved (autosave)
  assert.deepEqual(await page.$$eval('#page .dev-card:first-child .chips .pill', ps => ps.map(p => p.textContent)), ['화면 + 지시문', '게시 전 변경']);
  assert.match(await page.$eval('#page .dev-card:first-child .dev-facts div:last-child dd', e => e.textContent), /^12-03 \d\d:\d\d$/);
  await page.goBack();
  await until(async () => await hash(page) === '#dev/ship-check' && !!(await page.$('#cpInstr')), 'back');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cpInstr').value, document.querySelector('.cp-tabs [aria-selected="true"]').dataset.v, agentOf('ship-check').instructions]), [TEXT, 'instr', TEXT]);
  // 아래 칸(2026-12-05): 처음엔 접힌 얇은 막대(마지막 결과 한 줄), [시험 실행] = 펼치고 입력창으로, 모양 예시, 보내면 실행 엔진(스텁)의 답과 done 요약
  // the bottom panel starts as a thin collapsed bar (the last result in one line); [시험 실행] expands it; the shape preview and the runtime stub's answer
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cp').classList.contains('b-closed'), getComputedStyle(document.getElementById('cpBp-chat')).display, document.querySelector('[data-act="cp-bottom"]').getAttribute('aria-expanded'),
    document.getElementById('cpBLast').textContent, getComputedStyle(document.querySelector('.cp-btabs')).display, document.querySelector('.cp-bottom').getBoundingClientRect().height < 50]),
    [true, 'none', 'false', '아직 시험하지 않았습니다. 펼쳐서 에이전트에게 요청해 보세요.', 'none', true]);
  await page.click('.cp-head [data-act="cp-test"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('cp').classList.contains('b-closed'), document.activeElement.id]), [false, 'tcIn']);
  await page.click('#cpBp-chat details summary');
  // 모양 예시 = 계약(docs/agent-platform-runtime.md) 모양: 조회 두 개는 같은 묶음, 쓰기는 '확인 대기' 호출 + 확인 카드 / the contract-shaped preview
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll('#tcLog .tc-row').length, !!document.querySelector('#tcLog .tc-cfm'), [...document.querySelectorAll('#tcLog .tc-grp')].map(g => g.textContent),
    [...document.querySelectorAll('#tcLog .tc-row .pill')].map(p => p.textContent)]), [6, true, ['묶음 1', '묶음 1'], ['확인 대기']]);
  await page.fill('#tcIn', 'WEB-1203-005 출하 준비 점검해 줘');
  await page.press('#tcIn', 'Enter');
  await until(async () => /끝 · 판단 1번 · 도구 0번 · 1\.2초/.test(await page.$eval('#tcLog', e => e.textContent)), 'engine answer');   // 모델 이름은 숨긴다(2026-12-05) / no model name
  assert.deepEqual(await page.$$eval('#tcLog .tc-u', e => e.map(x => x.textContent)), ['WEB-1203-005 출하 준비 점검해 줘']);
  assert.deepEqual([await page.$eval('#tcLog .tc-a', e => e.textContent), await page.$eval('#tcGo', b => [b.textContent, b.dataset.act].join(':'))],
    ['시험 답: WEB-1203-005 출하 준비 점검해 줘', '보내기:tc-send']);
  assert.deepEqual([acBodies.length, acBodies[0].mode, acBodies[0].message, 'acting_user_id' in acBodies[0], acBodies[0].agent.tools.map(x => x.code)],
    [1, 'test', 'WEB-1203-005 출하 준비 점검해 줘', false, ['order.read', 'inventory.read', 'salesorder.create']]);   // 슈퍼관리자는 acting_user_id 를 뺀다 / left out for the super admin
  await page.click('#cpB-trace');
  assert.match(await page.$eval('#cpBp-trace', e => e.textContent), /에이전트 시험을 실행하면 도구 호출 순서가 여기에 나옵니다/);
  await shot(page, 'ap_8_dev_bottom.png');
  // 시험 대화 시나리오: 누르면 입력창으로, 추가 · 지우기 / scenarios: a click fills the composer, add and delete
  await side('tests');
  await page.click('#cpSide [data-act="cp-scen-use"][data-v="1"]');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('tcIn').value, document.querySelector('.cp-btabs [aria-selected="true"]').dataset.v]), ['WEB-1203-002 출하 가능한지 확인해 줘', 'chat']);
  await page.fill('#scAsk', '오늘 주문 점검해 줘');
  await page.click('[data-act="cp-scen-add"]');
  await until(async () => (await page.$$('#cpSide .cp-scen')).length === 4, 'scenario added');
  await page.click('#cpSide [data-act="cp-scen-del"][data-v="3"]');
  await until(async () => (await page.$$('#cpSide .cp-scen')).length === 3, 'scenario deleted');
  // 자동 저장(2026-12-04): [저장] · [되돌리기] 없이 시험 질문도 초안에 바로, 승인 대기 중인 v3 후보는 그대로(새 스냅숏은 게시 요청 때)
  // autosave: no [Save]/[Revert]; scenarios land in the draft at once and the pending v3 candidate stays as it was (a new snapshot comes with a request)
  assert.deepEqual(await page.evaluate(() => {
    const a = agentOf('ship-check');
    return [!!document.querySelector('.cp-head [data-act="ag-save"], .cp-head [data-act="ag-cancel"]'), a.scenarios.length, a.versions.length, a.candidate, a.pending,
      snapOf(a, 3).def.instructions === a.instructions, document.getElementById('cpInstr').value === a.instructions];
  }), [false, 3, 3, 3, true, false, true]);
  await page.click('.cp-head [data-to="#dev"]');
  await until(async () => await hash(page) === '#dev' && !!(await page.$('#page .dev-card .name-btn')), 'list after edits');
  assert.match(await page.$eval('#page .dev-card:first-child .dev-facts div:last-child dd', e => e.textContent), /^12-03 \d\d:\d\d$/);
});

test('코딩 플랫폼 권한과 새 에이전트: 실행 사용자는 #dev/<id> 도 옛 #studio 도 잠금 안내, 기본 제공 · 없는 에이전트도 잠금, [새 에이전트] 는 종류부터, 복사는 지시문 · 도구 · 화면을 이어 받아 고르는 즉시 새 초안 / platform access and new agents: runners get the lock notice, built-in and unknown agents too, [새 에이전트] asks for the type first and a copy carries instructions, tools and the screen into a draft that exists at once', async t => {
  {
    const page = await open(t, '/agent-platform?as=7#dev/ship-check', { roles: { 7: 'runner' } });
    await page.waitForSelector('#page .note.warn');
    assert.deepEqual(await page.evaluate(() => [document.documentElement.classList.contains('at-cp'), !!document.querySelector('.cp, #saIn, .sa-frame'),
      getComputedStyle(document.getElementById('inav')).display, document.querySelector('#page .note.warn').textContent]),
      [false, false, 'flex', '이 화면은 개발 권한이 있는 사용자만 볼 수 있습니다. 지금 내 역할은 실행 사용자입니다. Ai365 관리 센터 › 접근 권한 설정에서 수준을 받을 수 있습니다.']);
    await page.evaluate(() => { location.hash = '#studio/ship-check'; });              // 옛 주소도 같은 안내 / the old address too
    await until(async () => await hash(page) === '#dev/ship-check', 'redirect');
    assert.equal(await page.$('.cp'), null);
    await shot(page, 'ap_9_dev_runner.png');
  }
  {
    const page = await open(t, '/agent-platform#dev/email-order');                      // 기본 제공은 설정하지 않는다 / built-ins are not set up here
    await page.waitForSelector('#page .note.warn');
    assert.deepEqual(await page.evaluate(() => [document.documentElement.classList.contains('at-cp'), document.querySelector('#page .note.warn').textContent, document.querySelector('#inav [aria-current="page"]').dataset.to]),
      [false, '내 역할에서는 이 에이전트를 설정할 수 없습니다.', '#dev']);
    await page.evaluate(() => { location.hash = '#dev/nope'; });
    await until(async () => (await page.$eval('#page .note.warn', e => e.textContent).catch(() => '')) === '에이전트를 찾을 수 없습니다.', 'unknown agent');
    // [새 에이전트] › 출하 준비 점검 복사 / new agent from a copy
    await page.evaluate(() => { location.hash = '#dev'; });
    await page.waitForSelector('#page [data-act="pick"]');
    await page.click('#page [data-act="pick"]');
    // 2026-12-04: 먼저 종류(화면 + 지시문 · Dockerfile 프로젝트), 2026-12-05 템플릿 3개, 아래에 복사해서 시작 / the type first, three templates, then start from a copy
    assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('.dev-menu .menu-label')].map(l => l.textContent),
      [...document.querySelectorAll('.dev-menu [role="menuitem"]')].map(b => b.dataset.act + ':' + (b.querySelector('b') || b).textContent)]),
      [['종류 고르기', '템플릿으로 시작', '복사해서 시작'], ['dev-new:화면 + 지시문', 'dev-docker:Dockerfile 프로젝트', 'dev-new:조회형', 'dev-new:승인형', 'dev-new:보고서형',
        'dev-new:출하 준비 점검', 'dev-new:은행 입금 대사', 'dev-new:재고 예측 계산기']]);
    await page.click('.menu [data-act="dev-new"][data-v="ship-check"]');
    // 고르는 즉시 초안이 생긴다(자동 저장 모델, 저장 단추 없음) / the draft exists the moment it is chosen (autosave, no save button)
    await until(async () => /^#dev\/draft-[a-z0-9]+$/.test(await hash(page)) && !!(await page.$('.cp .sa-frame')), 'new from a copy');
    const j = await agentJsonOf(page);
    assert.deepEqual([j.name, j.tools.map(x => x.api), j.confirmWrites, /# 출하 준비 점검/.test(await page.$eval('#cpInstr', e => e.value))],
      ['출하 준비 점검 복사본', ['order.read', 'inventory.read', 'salesorder.create'], true, true]);
    assert.deepEqual(await page.evaluate(() => [document.querySelector('#page h1').textContent, document.querySelector('.cp-tabs [aria-selected="true"]').dataset.v,
      document.querySelector('.cp-head [data-act="cp-pub"]').textContent, document.getElementById('agFootMsg').textContent, document.querySelector('.cp-head .cp-ver').textContent,
      [...document.querySelectorAll('.cp-head .pill')].map(p => p.textContent), !!document.querySelector('.cp-head [data-act="ag-save"]'),
      /id="orderId"/.test(document.querySelector('.sa-frame').getAttribute('srcdoc')), document.activeElement.dataset.v]),
      ['출하 준비 점검 복사본', 'settings', '확인 후 게시', '저장됨 · 방금', '초안', ['초안'], false, true, 'name']);
    await page.click('.cp-rail [data-v="versions"]');
    assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll('#cpSide [data-act="pv-ver"] .lname')].map(x => x.textContent), document.querySelector('#cpSide .lc-empty').textContent]),
      [['초안'], '게시를 요청하면 v1 스냅숏이 생깁니다.']);
  }
});

test('앱 안 코딩 플랫폼: 경로 \'AI Agent 관리 › AI Agent 개발 및 등록 › 출하 준비 점검\', 메뉴 없이 넓게, 만들기 도우미로 고치면 초안 · 변경 탭(요청에 files · catalog), 숨은 미리보기 오류는 \'문제\'로, 게시 단추는 검증 서랍(승인 대기 후보에 없는 변경 안내) / embedded platform: the trail, full width, a build-helper edit lands in the draft and the changes tab (the request carries files and the catalog), hidden preview errors count under 문제, and the publish button opens the checks drawer (with the notice that the pending candidate lacks the edit)', async t => {
  const saBodies = [];
  const { page, fr } = await openEmbedded(t, { saBodies });
  await fr.evaluate(() => { location.hash = '#dev/ship-check'; });
  await fr.waitForSelector('.cp .sa-frame');
  await until(async () => (await crumbs(page)).length === 4, 'trail');
  assert.deepEqual(await crumbs(page), [['lk', 'AI Agent', '#home'], ['lk', '만들기', '#dev'], ['lk', 'AI Agent 개발 및 등록', '#dev'], ['cur', '출하 준비 점검', '']]);
  const w = await fr.evaluate(() => [getComputedStyle(document.getElementById('inav')).display, getComputedStyle(document.querySelector('.top')).display, Math.round(document.querySelector('.sa-frame').getBoundingClientRect().width)]);
  assert.deepEqual(w.slice(0, 2), ['none', 'none']);
  assert.ok(w[2] > 600, 'embedded preview width ' + w[2]);
  await shot(page, 'ap_10_embed_platform.png');
  // 오른쪽 만들기 도우미 → 초안에 반영 · 변경 탭(2026-12-04 버전은 게시 요청 때 스냅숏) / the build helper on the right → the draft and the changes tab (versions are snapshots made on requests)
  await fr.fill('#saIn', '맨 위에 안내 줄을 넣어 줘');
  await fr.press('#saIn', 'Enter');
  await until(async () => /미리보기 실행 · 오류 없음/.test(await fr.$eval('#saLog', e => e.textContent)), 'edited and checked');
  assert.deepEqual([saBodies.length, saBodies[0].message, saBodies[0].acting_user_id], [1, '맨 위에 안내 줄을 넣어 줘', '']);
  // 요청에 지시문 · 붙인 API(files)와 붙일 수 있는 API(catalog, 붙인 것부터) / the request carries the instructions, the attached APIs and the catalog (attached first)
  const sb = saBodies[0];
  assert.deepEqual([Object.keys(sb.files), /^# 출하 준비 점검/.test(sb.files['instructions.md']), JSON.parse(sb.files['tools.json']), sb.catalog.slice(0, 3).map(c => c.code),
    sb.catalog.every(c => Object.keys(c).join() === 'code,name,write,description'), sb.catalog.find(c => c.code === 'salesorder.create').write],
    [['instructions.md', 'tools.json'], true, ['order.read', 'inventory.read', 'salesorder.create'], ['inventory.read', 'order.read', 'salesorder.create'], true, true]);
  assert.deepEqual(await fr.evaluate(() => [document.querySelector('.cp-head .cp-ver').textContent, agentOf('ship-check').versions.length]), ['초안 · v3 이후 고침', 3]);
  await fr.click('#cpTab-diff');
  assert.deepEqual(await fr.evaluate(() => [document.querySelector('#cpPane-diff .cp-diff-head').textContent, [...document.querySelectorAll('#cpPane-diff .sa-diff span.add')].map(x => x.textContent)]),
    ['마지막으로 고친 내용screen.html +1 −0', ['+ ' + SA_LINE]]);
  // 숨은 미리보기 틀의 오류도 '문제' 숫자로, 거기서 [만들기 도우미에게 고쳐 달라고 하기] / errors from the hidden preview count under '문제', with the existing fix
  const pf = await (await fr.$('.sa-frame')).contentFrame();
  await pf.evaluate(() => console.error('result 칸을 찾지 못했습니다'));
  await until(async () => await fr.$eval('#saErrN', e => e.textContent) === '1', 'problem count');
  // 아래 칸이 접혀 있어도(2026-12-05 기본) 막대에 '문제 1' 이 보이고, 누르면 펼쳐 '문제' 탭으로 / the collapsed bar shows '문제 1' and opens that tab
  assert.deepEqual(await fr.evaluate(() => [document.getElementById('cp').classList.contains('b-closed'), document.getElementById('cpBProb').hidden, document.getElementById('cpBProb').textContent]), [true, false, '문제 1']);
  await fr.click('#cpBProb');
  await until(async () => await fr.evaluate(() => !document.getElementById('cp').classList.contains('b-closed') && document.getElementById('cpB-problems').getAttribute('aria-selected') === 'true'), 'problems tab');
  assert.deepEqual(await fr.evaluate(() => [[...document.querySelectorAll('#saErr li')].map(l => l.textContent), document.querySelector('#saErr [data-act="sa-fix"]').textContent, document.getElementById('saErrN').className]),
    [['result 칸을 찾지 못했습니다'], '만들기 도우미에게 고쳐 달라고 하기', 'cp-n bad']);
  // 게시 단추 = 검증 서랍(기존 체크리스트 + 게시 동작), 승인 대기 v3 에 없는 변경이라 맨 위에 안내 / the drawer, topped by the notice that the pending v3 lacks this edit
  await fr.click('.cp-head [data-act="cp-pub"]');
  await fr.waitForSelector('#pubDlg[open] #sec-publish');
  assert.deepEqual(await fr.evaluate(() => [document.getElementById('pubTitle').textContent, [...document.querySelectorAll('#pubDlg .chk h4')].map(h => h.textContent), document.querySelector('#pubDlg [data-pub][data-act]').textContent,
    document.querySelector('#sec-publish > div:first-child .note').textContent]),
    ['검증 · 게시 · 출하 준비 점검', ['시험 시나리오', '게시 대상', '변경 비교', '사용자별 권한 시험', '대표 질문 라우팅 시험', '회귀 시험', '게시'], '확인 후 게시',
      '승인 대기 중인 v3 이후 고친 내용이 있습니다. 이 변경은 v3에 들어 있지 않습니다. 게시하려면 [확인 후 게시]로 초안을 새 버전 v4로 게시하세요.']);
  await shot(page, 'ap_11_embed_publish.png');
  await fr.click('#pubDlg [data-act="dlg-close"]');
  await until(async () => !(await fr.evaluate(() => document.getElementById('pubDlg').open)), 'drawer closed');
  await page.click('#viewAgentPlat .ai365-ap-crumbs [data-ap-go="#dev"]');
  await until(async () => await hash(fr) === '#dev' && !!(await fr.$('#page .dev-card')), 'crumb → list');
});

test('좁은 창: 1180px 미만은 오른쪽 만들기 도우미가 접혀서 시작하고 단추로 열며, 1023px 이하는 한 줄로 쌓인다 / narrow windows: below 1180px the build helper starts collapsed and opens from its button; at 1023px and below everything stacks', async t => {
  const page = await open(t, '/agent-platform#dev/ship-check');
  await page.waitForSelector('.cp .sa-frame');
  await page.setViewportSize({ width: 1100, height: 900 });
  await until(async () => await page.evaluate(() => getComputedStyle(document.getElementById('cpRight')).display === 'none'), 'collapsed below 1180');
  await until(async () => await page.$eval('[data-act="cp-right"]', b => b.getAttribute('aria-expanded')) === 'false', 'toggle follows');
  await page.click('[data-act="cp-right"]');
  assert.deepEqual(await page.evaluate(() => [getComputedStyle(document.getElementById('cpRight')).display, document.querySelector('[data-act="cp-right"]').getAttribute('aria-expanded')]), ['flex', 'true']);
  await page.setViewportSize({ width: 900, height: 900 });
  await until(async () => await page.evaluate(() => { const r = x => document.querySelector(x).getBoundingClientRect();
    return r('.cp-side').bottom <= r('.cp-main').top + 1 && r('.cp-main').bottom <= r('#cpRight').top + 1 && Math.round(r('.cp-main').width) === Math.round(r('.cp-side').width); }), 'stacked');
  await shot(page, 'ap_12_platform_900.png');
});

test('게시 서랍: ?sec=publish 는 서랍을 바로 열고, 서랍 안 회귀 시험 확인 체크(다시 그려도 포커스 유지) → [확인 후 게시] → 확인 창 → v3 스냅숏 게시, 서랍은 \'게시할 새 내용이 없습니다\' / the publish drawer: ?sec=publish opens it, the regression acknowledgement keeps focus across repaints, then the v3 snapshot is published through the confirm dialog and the drawer says there is nothing new', async t => {
  const page = await open(t, '/agent-platform#dev/ship-check?sec=publish');
  await page.waitForSelector('#pubDlg[open] #sec-publish');
  const off = () => page.$eval('#pubDlg [data-pub][data-act="publish"]', b => b.disabled);
  assert.equal(await off(), true);                                                       // 회귀 시험 다른 1건을 확인하기 전 / before the regression difference is acknowledged
  await page.check('#pubDlg [data-chg="ack"]');
  // 게시 관문(2026-12-05): v3 은 시험 기록이 없어 회귀 확인 뒤에도 사유를 적어야 게시된다 / the gate: v3 has no run, so a reason is still needed after the ack
  await until(async () => !!(await page.$('#pubDlg #pubReason')), 'reason box');
  assert.deepEqual(await page.evaluate(() => [document.activeElement.getAttribute('data-chg'), document.querySelector('#pubDlg [data-pub][data-act="publish"]').disabled,
    document.querySelector('#pubDlg .pub-reason .note').textContent]),
    ['ack', true, '시험 시나리오를 모두 통과하지 않은 버전입니다 (시나리오 3개 · 실행 전). 사유를 남기면 게시할 수 있고, 사유는 이 버전의 기록에 남습니다.']);
  await page.fill('#pubReason', '데모 시연용으로 먼저 게시합니다');
  await until(async () => !(await off()), 'enabled after the reason');
  assert.equal(await page.$eval('#pubReasonN', e => e.textContent), '데모 시연용으로 먼저 게시합니다'.length + '/300');
  await page.click('#pubDlg [data-act="publish"]');
  await page.waitForSelector('#cfmDlg[open]');
  assert.match(await page.$eval('#cfmBody', e => e.textContent), /적은 사유를 함께 남깁니다 · 데모 시연용으로 먼저 게시합니다/);
  await page.click('#cfmOk');
  await until(async () => /게시할 새 내용이 없습니다/.test(await page.$eval('#pubBody', e => e.textContent)), 'published');
  // 초안이 승인 대기 v3 와 같았으므로 새 스냅숏 없이 v3 를 게시 / the draft equalled the pending v3, so v3 itself is published (no new snapshot)
  assert.deepEqual(await page.evaluate(() => { const a = agentOf('ship-check'); return [document.getElementById('pubDlg').open, a.version, a.pending, a.versions.length,
    document.querySelector('.cp-head .cp-ver').textContent, document.querySelector('.cp-head [data-act="cp-pub"]').textContent]; }), [true, 3, false, 3, 'v3 · 게시', '확인 후 게시']);
  // 사유는 그 버전의 기록(gate)에 남고 서랍 시험 카드가 알린다 / the reason is kept in that version's gate and the drawer's scenario card says so
  assert.deepEqual(await page.evaluate(() => [snapOf(agentOf('ship-check'), 3).gate.reason, /게시본 v3은 관리자가 사유를 남기고 게시했습니다 · 한서윤 .* · 시험 실행 전 · 사유 데모 시연용으로 먼저 게시합니다/.test(document.querySelector('#sec-eval').textContent)]),
    ['데모 시연용으로 먼저 게시합니다', true]);
  await page.keyboard.press('Escape');
  await until(async () => !(await page.evaluate(() => document.getElementById('pubDlg').open)), 'drawer closed');
  await page.click('.cp-head [data-act="cp-ver-menu"]');
  assert.deepEqual(await page.$$eval('.cp-verp .menu [role="menuitemradio"] b', bs => bs.map(b => b.textContent)), ['초안', 'v3 · 게시', 'v2 · 재고 판정 추가', 'v1 · 주문 조회만']);
});
