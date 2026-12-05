// 실행: Playwright 가 NODE_PATH 에 있을 때 node --test tests/test_agent_platform_store_ui.cjs
// AI Agent 플랫폼 에이전트 저장소 화면(2026-12-05 사용자 결정: 새로 고쳐도 남게): 이 파일 안의 가짜 서버(node:http)가 /agent-platform · 역할 API 와
// 가짜 에이전트 저장소(tests/fixtures/agent_platform_fake_store.cjs, app/agent_platform_store.py 와 같은 주소 · 규칙)를 대신한다(네트워크 · DB 없음).
// - 서버 시드 = 화면 내장 시드를 normAgent 로 채운 것(다르면 실패, AI365_WRITE_SEED=1 이면 app/agent_platform_seed.json 을 다시 쓴다)
// - 자동 저장 = 0.6초 모아 PUT 한 번(스냅숏 목록은 보내지 않음), 새로 고쳐도 남는다
// - 목록을 못 받으면 '저장되지 않는 미리보기 모드'(PUT 없음) + [다시 연결] → 서버 모드
// - 저장 실패 = 위 줄 '저장 실패 · 다시 시도' 단추(서버 문구는 title), 누르면 다시 보낸다
// - 권한별 단추: 개발자는 게시한 에이전트 지우기가 흐리고(누르면 이유, 요청 없음) · 데모 초기화 없음, 실행 사용자는 추가 · 초기화 없음,
//   관리자는 게시 승인 대기 목록에서 승인 → 게시(새로 고쳐도 남음), 운영자는 데모 초기화로 시드 복원
// Run with Playwright on NODE_PATH: node --test tests/test_agent_platform_store_ui.cjs
// The agent store on the page (user decision 2026-12-05: a reload keeps the agents) against a fake server in this file (the page, the
// role API) and a fake agent store with the real store's paths and rules (no network or DB). Covers the server seed matching the page's
// built-in seed filled by normAgent (AI365_WRITE_SEED=1 rewrites app/agent_platform_seed.json), the batched autosave PUT (no snapshot
// list sent) that survives a reload, the unsaved preview mode with reconnect, the save-failed retry button, and buttons per role
// (developers get a dimmed delete for published agents and no reset, runners neither add nor reset, admins approve from the queue,
// operators reset the demo). Screenshots go to AI365_SHOTS when set.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const { createFakeStore, SEED_FILE } = require('./fixtures/agent_platform_fake_store.cjs');

const ROOT = path.join(__dirname, '..');
const PLATFORM = fs.readFileSync(path.join(ROOT, 'frontend/ai365-agent-platform.html'), 'utf8');
const SHOTS = process.env.AI365_SHOTS || '';
const ROLES = { '': 'operator', 5: 'developer', 7: 'runner', 8: 'admin' };
const PREVIEW = '서버에 연결하지 못해 저장되지 않는 미리보기 모드입니다. 고친 내용은 새로 고치면 사라집니다.';

let browser, server, base, st;
const fresh = () => ({ store: createFakeStore({ roles: ROLES }) });

before(async () => {
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://local'), p = decodeURIComponent(u.pathname);
    const json = (d, s) => { res.writeHead(s || 200, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(d)); };
    if (p === '/agent-platform') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(PLATFORM); return; }
    if (p === '/api/agent-platform/role') return json({ role: ROLES[u.searchParams.get('acting_user_id') || ''] || 'none' });
    if (st.store.http(req, res, u)) return;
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
// keep = 같은 시험 안에서 저장소를 이어 쓴다(새로 고침 · 다른 역할) / keep the store within one test (reloads, other roles)
async function open(t, url, prep, keep) {
  if (!keep) st = fresh();
  if (prep) prep(st);
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss());
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(base + url);
  await page.waitForFunction(() => typeof S !== 'undefined' && (S.store.mode === 'server' || S.store.mode === 'offline'));
  return page;
}
const msg = page => page.$eval('#agFootMsg', e => e.textContent);
const saved = (page, text) => until(async () => (await msg(page)) === text, 'saved: ' + text);
const calls = (method, tail) => st.store.st.calls.filter(c => c.method === method && (!tail || c.path.endsWith(tail)));
const toastText = page => page.$eval('#toast', e => e.hidden ? '' : e.textContent);
const PURPOSE = '#sec-basic [data-inp="ag-f"][data-v="purpose"]';

test('서버 시드 = 화면 내장 시드를 normAgent 로 채운 것(AI365_WRITE_SEED=1 이면 다시 쓴다), 목록을 못 받으면 미리보기 모드 안내 / the server seed equals the page seed filled by normAgent (AI365_WRITE_SEED=1 rewrites it); a failed list load shows the preview-mode notice', async t => {
  const page = await open(t, '/agent-platform#agents', s => { s.store.st.fail.push({ method: 'GET', status: 503, detail: '점검 중', times: 99 }); });
  assert.equal(await page.evaluate(() => S.store.mode), 'offline');
  const agents = await page.evaluate(() => JSON.parse(JSON.stringify(S.agents)));
  if (process.env.AI365_WRITE_SEED === '1') fs.writeFileSync(SEED_FILE, JSON.stringify({ version: 1, agents }, null, 1) + '\n', 'utf8');
  assert.deepEqual(JSON.parse(fs.readFileSync(SEED_FILE, 'utf8')).agents, agents, 'app/agent_platform_seed.json 이 화면 시드와 다릅니다. AI365_WRITE_SEED=1 로 다시 만드세요 / the seed file differs from the page seed; rerun with AI365_WRITE_SEED=1');
  assert.deepEqual(await page.evaluate(() => [document.querySelector('.store-note .note').textContent, !!document.querySelector('.store-note [data-act="store-retry"]'),
    !!document.querySelector('[data-act="store-reset"]')]), [PREVIEW, true, false]);
  await shot(page, 'p6_store_offline.png');
});

test('자동 저장 = 0.6초 모아 PUT 한 번(스냅숏 목록 없이), 새로 고쳐도 남고 후보는 그대로 / autosave batches one PUT (no snapshot list), a reload keeps it and the candidate stays', async t => {
  let page = await open(t, '/agent-platform#dev/ship-check');
  await page.waitForSelector('.cp .sa-frame');
  assert.equal(await msg(page), '저장됨');
  await page.click('.cp-rail [data-v="settings"]');
  await page.fill(PURPOSE, '');
  await page.type(PURPOSE, '새 목적', { delay: 20 });                              // 입력 여러 번 / several inputs
  assert.equal(await msg(page), '저장 중 · v3 승인 대기에는 없음');
  await saved(page, '저장됨 · 방금 · v3 승인 대기에는 없음');
  const puts = calls('PUT', '/ship-check');
  assert.equal(puts.length, 1);                                                    // 한 번에 모아서 / batched into one
  assert.deepEqual([puts[0].body.agent.purpose, 'versions' in puts[0].body.agent, puts[0].as], ['새 목적', false, '']);
  assert.deepEqual([st.store.find('ship-check').purpose, st.store.find('ship-check').candidate, st.store.find('ship-check').versions.length], ['새 목적', 3, 3]);
  // 새로 고침: 서버에서 다시 받는다 / reload: loaded from the server again
  page = await open(t, '/agent-platform#dev/ship-check', null, true);
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="settings"]');
  assert.deepEqual(await page.evaluate(sel => [document.querySelector(sel).value, document.querySelector('.cp-head .cp-ver').textContent, S.store.mode], PURPOSE),
    ['새 목적', '초안 · v3 이후 고침', 'server']);
  assert.match(await msg(page), /^저장됨 · (방금|\d\d:\d\d) · v3 승인 대기에는 없음$/);
});

test('미리보기 모드: 저장 상태 · PUT 없음, [다시 연결] 이면 서버 모드(서버 내용으로) · 운영자 데모 초기화 단추 / preview mode: its save state and no PUT; reconnect switches to the server (its content) and shows the operator reset', async t => {
  const page = await open(t, '/agent-platform#dev/ship-check', s => { s.store.st.fail.push({ method: 'GET', status: 500, detail: '잠시 끊김', times: 1 }); });
  await page.waitForSelector('.cp .sa-frame');
  assert.equal(await msg(page), '미리보기 모드 · 저장 안 됨');
  await page.click('.cp-rail [data-v="settings"]');
  await page.fill(PURPOSE, '미리보기에서 고침');
  await page.waitForTimeout(800);
  assert.deepEqual([await msg(page), calls('PUT').length], ['미리보기 모드 · 저장 안 됨 · v3 승인 대기에는 없음', 0]);
  await page.evaluate(() => { location.hash = '#agents'; });
  await page.waitForSelector('.store-note [data-act="store-retry"]');
  await page.click('.store-note [data-act="store-retry"]');
  await until(async () => await page.evaluate(() => S.store.mode === 'server' && !document.querySelector('.store-note')), 'reconnected');
  assert.deepEqual(await page.evaluate(() => [agentOf('ship-check').purpose === agentOf('ship-check').versions[2].def.purpose, !!document.querySelector('[data-act="store-reset"]')]), [true, true]);
});

test('저장 실패 = 위 줄 \'저장 실패 · 다시 시도\' 단추(서버 문구는 title), 누르면 다시 보낸다 / a failed save turns into a retry button (the server detail in its title) that sends again', async t => {
  const page = await open(t, '/agent-platform#dev/ship-check', s => { s.store.st.fail.push({ method: 'PUT', status: 500, detail: '저장소 점검 중', times: 1 }); });
  await page.waitForSelector('.cp .sa-frame');
  await page.click('.cp-rail [data-v="settings"]');
  await page.fill(PURPOSE, '실패 뒤 다시');
  await until(async () => await page.evaluate(() => { const b = document.getElementById('agFootMsg'); return b.tagName === 'BUTTON' && b.textContent === '저장 실패 · 다시 시도'; }), 'failed');
  assert.deepEqual(await page.evaluate(() => [document.getElementById('agFootMsg').title, document.getElementById('agFootMsg').dataset.act]), ['저장소 점검 중', 'ag-sync-retry']);
  await shot(page, 'p6_store_save_failed.png');
  await page.click('#agFootMsg');
  await saved(page, '저장됨 · 방금 · v3 승인 대기에는 없음');
  assert.deepEqual([st.store.find('ship-check').purpose, calls('PUT', '/ship-check').length], ['실패 뒤 다시', 2]);
});

test('권한별 단추: 개발자는 게시한 에이전트 지우기가 흐리고(이유만, 요청 없음) · 초기화 없음, 실행 사용자는 게시본만 · 추가 · 초기화 없음 / buttons per role: developers get a dimmed delete for published agents (a reason, no request) and no reset; runners see published agents only, without add or reset', async t => {
  const page = await open(t, '/agent-platform?as=5#dev/ship-check');
  await page.waitForSelector('.cp .sa-frame');
  assert.equal(await page.$eval('.cp-head [data-act="cp-pub"]', b => b.textContent), '게시 승인 대기 중');
  await page.click('.cp-head [data-act="cp-more"]');
  assert.deepEqual(await page.$$eval('.cp-head .menu [role="menuitem"]', bs => bs.map(b => [b.textContent, b.getAttribute('aria-disabled'), b.title])),
    [['초안 버리기 (v3로 되돌리기)', null, ''], ['에이전트 지우기', 'true', '게시한 적이 있는 에이전트는 관리자만 지울 수 있습니다.']]);
  await page.click('.cp-head [data-act="ag-delete"]', { force: true });   // aria-disabled 도 눌린다(이유를 알린다) / aria-disabled still clicks (it tells why)
  assert.deepEqual([await toastText(page), calls('DELETE').length], ['게시한 적이 있는 에이전트는 관리자만 지울 수 있습니다.', 0]);
  await page.evaluate(() => { location.hash = '#agents'; });
  await page.waitForSelector('#agTable tbody tr');
  assert.deepEqual(await page.evaluate(() => [!!document.querySelector('[data-act="ag-add"]'), !!document.querySelector('[data-act="store-reset"]')]), [true, false]);
  // 실행 사용자: 서버가 게시본 · 허용 사용자만 준다(게시본 보기) / runners: the server sends published, allowed agents only (published views)
  const run = await open(t, '/agent-platform?as=7#agents', null, true);
  await run.waitForSelector('#agTable tbody tr');
  assert.deepEqual(await run.evaluate(() => [S.agents.map(a => a.id), agentOf('ship-check').versions.map(v => v.v), agentOf('ship-check').pending,
    !!document.querySelector('[data-act="ag-add"]'), !!document.querySelector('[data-act="store-reset"]')]),
    [['email-order', 'web-order', 'personal', 'ship-check'], [2], false, false, false]);
  assert.equal(calls('GET').pop().as, '7');
});

test('관리자: 게시 승인 대기 목록에서 승인 → 게시(새로 고쳐도 남음), 운영자: 데모 초기화로 시드 복원 / admins approve from the queue and the publish survives a reload; operators restore the seed with the demo reset', async t => {
  const adm = await open(t, '/agent-platform?as=8#users');
  await adm.waitForSelector('[data-act="q-approve"][data-id="ship-check"]');
  await adm.click('[data-act="q-approve"][data-id="ship-check"]');
  await adm.waitForSelector('#cfmDlg[open]');
  // 게시 관문(2026-12-05): 시드의 v3 은 시험 기록이 없어 사유를 적어야 승인된다(비우면 창이 닫히지 않는다) / the seeded v3 has no run, so a reason is required
  assert.match(await adm.$eval('#cfmBody', e => e.textContent), /v3은 시험 시나리오를 모두 통과하지 않았습니다 \(시험 기록 없음\)/);
  await adm.click('#cfmOk');
  assert.deepEqual(await adm.evaluate(() => [document.getElementById('cfmDlg').open, document.querySelector('#cfmBody .dlg-err').textContent, document.activeElement.id]), [true, '사유를 적어 주세요.', 'cfmReason']);
  await adm.fill('#cfmReason', '급한 출하 건이라 먼저 게시합니다');
  await adm.click('#cfmOk');
  await until(async () => (await toastText(adm)) === '출하 준비 점검 v3 게시 완료 · 사유를 기록에 남겼습니다', 'approved');
  const pub = calls('POST', '/ship-check/publish');
  assert.deepEqual([pub.length, pub[0].body, pub[0].as], [1, { at: pub[0].body.at, reason: '급한 출하 건이라 먼저 게시합니다', v: 3 }, '8']);   // 후보 번호 + 사유(초안은 보내지 않음) / the candidate number and the reason (no draft)
  assert.deepEqual([st.store.find('ship-check').version, st.store.find('ship-check').pending, 'requested' in st.store.find('ship-check')], [3, false, false]);
  assert.deepEqual(st.store.find('ship-check').versions[2].gate, { by: 'u3', at: pub[0].body.at, reason: '급한 출하 건이라 먼저 게시합니다', eval: '시험 실행 전' });
  assert.equal(await adm.evaluate(() => S.queue.length), 0);
  const again = await open(t, '/agent-platform?as=8#users', null, true);
  await again.waitForSelector('#page .card');
  assert.deepEqual(await again.evaluate(() => [agentOf('ship-check').version, S.queue.length]), [3, 0]);
  // 운영자 데모 초기화 / the operator's demo reset
  const op = await open(t, '/agent-platform#agents', null, true);
  await op.waitForSelector('[data-act="store-reset"]');
  await shot(op, 'p6_store_reset_button.png');
  await op.click('[data-act="store-reset"]');
  await op.waitForSelector('#cfmDlg[open]');
  assert.match(await op.$eval('#cfmBody', e => e.textContent), /처음 예시 상태로 되돌립니다/);
  await op.click('#cfmOk');
  await until(async () => (await toastText(op)) === '에이전트를 처음 예시 상태로 되돌렸습니다.', 'reset');
  assert.deepEqual([calls('POST', '/reset').length, st.store.find('ship-check').version, await op.evaluate(() => [agentOf('ship-check').version, S.queue.map(q => q.agent + ' v' + q.version)])],
    [1, 2, [2, ['ship-check v3']]]);
});
