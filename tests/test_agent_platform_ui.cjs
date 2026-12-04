// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_ui.cjs
// AI Agent 플랫폼 데모(frontend/ai365-agent-platform.html, 2026-12-04 사용자 결정): 홈에서 보내면 새 대화를 만들어 #chat/<id> 로 가고(홈엔 스레드 없음),
// 대화 화면은 머리줄 · 가운데 스레드 · 아래 고정 입력창, 오른쪽 메뉴 맨 위 '대화'(최근 5개 + 대화 모두 보기 → #chats 지우기), 에이전트로 넘기면
// 실행 화면에 [대화로 돌아가기]. 앱 안(?embed=1)에서는 자체 머리줄을 숨기고 경로를 부모에 보내 앱 머리줄 하나로 합치며(누르면 그 화면으로),
// 들어오면 사이드바를 접고 나갈 때 되돌린다. 목업 + 어댑터 + 플랫폼을 가짜 원점에 올리고 API 는 스텁(네트워크 · Gemini 없음).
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

const ROOT = path.join(__dirname, '..');
const ORIGIN = 'http://ap.test';
const SHOTS = process.env.AI365_SHOTS || '';
const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');

let browser;
before(async () => { browser = await chromium.launch({ channel: 'msedge', headless: true }); });
after(async () => { if (browser) await browser.close(); });

async function until(fn, what) { for (let i = 0; i < 300; i++) { if (await fn()) return; await new Promise(r => setTimeout(r, 30)); } assert.fail('timed out: ' + (what || '')); }
const shot = async (page, name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(200); await page.screenshot({ path: path.join(SHOTS, name) }); } };

// url = '/agent-platform'(단독) 또는 '/'(앱) / url is '/agent-platform' (standalone) or '/' (the app)
async function open(t, url, opts) {
  opts = opts || {};
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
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
  assert.deepEqual(await page.$$eval('#inav .inav-label', ls => ls.map(l => l.textContent)).then(l => l[0]), '대화');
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
  await page.click('.examples [data-act="example"][data-v="@출하 준비 점검 열어 줘"]');
  await until(async () => /^#chat\//.test(await hash(page)) && !!(await page.$('.thread .msg-ai:last-child [data-act="reply"][data-v="확인"]')), 'hand-off ask');
  const id = (await hash(page)).slice(6);
  assert.match((await thread(page)).lastAi, /이 에이전트의 실행 화면으로 이동할까요\?/);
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
  await until(async () => JSON.stringify(await crumbs(page)) === JSON.stringify([['lk', 'AI Agent', '#home'], ['lk', 'AI Agent 관리', '#agents'], ['cur', 'AI Agent 리스트', '']]), 'agents trail');
  await fr.evaluate(() => { location.hash = '#agent/ship-check?view=run'; });
  await until(async () => (await crumbs(page)).map(c => c[1]).join('>') === 'AI Agent>AI Agent 관리>AI Agent 리스트>출하 준비 점검', 'run trail');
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
  // 칸으로 이동(?sec=)해도 앱 문서는 굴러가지 않는다 / a section jump (?sec=) does not scroll the app document
  await fr.evaluate(() => { location.hash = '#dev/ship-check?sec=publish'; });
  await fr.waitForSelector('#sec-publish');
  assert.deepEqual([await page.evaluate(() => document.scrollingElement.scrollTop), (await fr.$eval('#scroll', e => e.scrollTop)) > 0], [0, true]);
  // 역할 전환은 플랫폼에 없다: 수준은 관리 센터가 정하고(→ test_agent_platform_access_ui.cjs) 슈퍼관리자는 관리 화면까지 본다
  // no role switch inside the platform: the Admin Center sets the level (see test_agent_platform_access_ui.cjs) and the super admin sees the admin pages
  await fr.evaluate(() => { location.hash = '#users'; });
  await until(async () => (await fr.$eval('#page h1', e => e.textContent)) === '사용자 및 권한 관리', 'users page');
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
  await until(async () => (await crumbs(page)).map(c => c[1]).join('>') === 'AI Agent>운영 관리>실행 이력', 'runs trail');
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
  assert.deepEqual((await crumbs(page)).map(c => c[1]), ['AI Agent', 'AI Agent 관리', 'AI Agent 리스트']);
  await page.click('#ai365-lang-toggle');                                              // → 한국어 / → Korean
  await until(async () => (await fixed())[0] === '데모', 'repaint after toggle');
  assert.deepEqual(await fixed(), ['데모', '홈으로', '위치']);
});
