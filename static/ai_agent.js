/* =====================================================================
   AI Agent 화면(2026-12-26, 계약 5 의 G 몫): Agentic 에서 만든 에이전트를 배포해 일반 직원이 쓰는 곳.
   adapter.js 의 ai365AgentPlatform 블록이 만든 #viewAgentPlat 의 빈 본문(.ai365-ap-body)에 마운트한다(화면이 보일 때
   window.AI365_aiAgent.mount(el), 떠날 때 unmount()). GET /api/agents 가 404 거나 features.agents 가 없으면(옛 서버) 아무것도 그리지 않아
   빈 화면 그대로다. 그 밖에는 새 주소를 부르지 않는다.
   - 목록: 카드 격자(이름 · 설명 · 만든 사람 · n판 · 내 것, 내 배포 전 · 내림은 회색 + 상태 글), 이름 · 설명 검색, 없으면 한 줄.
   - 에이전트 화면: 머리(← 목록 · 이름 · n판 또는 써 보기 · 내 것이면 [관리]) + 왼쪽 [새 대화] · 내 대화 목록 + 가운데 대화.
     대화는 서버에서 Agentic 세션(kind agent)이라 /api/agentic/sessions/{sid}/… 를 그대로 쓰고, 이벤트 규칙(seq 중복 버리기 · rid 교체 ·
     status 로 임시 글 걷기 · retryable)은 Agentic 셸과 같다.
   - 답이 중심: 턴마다 사용자 말풍선 아래 작업 과정 한 줄([data-aa-proc], 도구 수를 종류별로 + 걸린 시간, 기본 접힘, 펼치면 도구 줄과 결과
     요약), 승인 카드는 늘 펼쳐 보임(overwrite = 원래 있던 파일을 고침 + 미리보기 diff + [허용] [거부]), 오류 줄 + [다시 시도], 중단 구분선.
   - 내 폴더: 폴더 줄([data-aa="folder"])에서 사용자 PC 폴더를 열어 대화에 붙이고(PATCH browser_folder), 서버의 파일 도구 요청은
     static/agentic.js 가 내놓은 내 컴퓨터 폴더 실행(window.AI365_agenticFs: 선택 창 · 권한 · 핸들 보관 · 원시 op · 대기열)으로 답한다.
   - 요청 함수 · 마크다운 · diff 그리기도 agentic.js 의 것(window.AI365_agenticUi)을 쓴다(복사본 없음). agentic.js 는 권한과 무관하게
     모든 사용자의 페이지에 실리고 셸만 권한으로 숨는다. 없으면 이 화면도 빈 채로 둔다.
   The AI Agent view (2026-12-26, the G part of contract 5): where ordinary employees use agents built and deployed in Agentic.
   It mounts into the empty body (.ai365-ap-body) of #viewAgentPlat made by the adapter's ai365AgentPlatform block
   (window.AI365_aiAgent.mount(el) when the view shows, unmount() when it leaves). When GET /api/agents answers 404 or carries no
   features.agents (an older server) nothing is drawn, so the view stays blank, and no other new address is called.
   - List: a card grid (name, description, creator, version, mine; my drafts and unpublished agents grey with a status word), a name
     and description search, one line when there is nothing.
   - Agent view: a header (back to the list, name, version or the trial mark, [Manage] when it is mine), [New conversation] and my
     conversations on the left, the conversation in the middle. A conversation is an Agentic session (kind agent) on the server, so
     /api/agentic/sessions/{sid}/… is used as it is and the event rules (drop repeated seq, replace by rid, clear live text on
     status, retryable) are the Agentic shell's.
   - The answer comes first: under each user bubble one work line ([data-aa-proc]: tool counts by kind plus the time taken, collapsed,
     expanding to the tool rows with their result summaries); approval cards always open (overwrite = an existing file is changed, with
     the preview diff and [Allow] [Deny]); the error line with [Retry]; the stop divider.
   - My folder: the folder row ([data-aa="folder"]) opens a folder on the user's PC and attaches it to the conversation (PATCH
     browser_folder); the server's file tool requests are answered by the browser-folder execution static/agentic.js exposes
     (window.AI365_agenticFs: picker, permission, handle storage, primitive ops, the queue).
   - The request function, markdown and diff renderer come from agentic.js too (window.AI365_agenticUi; no copy). agentic.js loads on
     every user's page whatever the permission and only its shell hides; without it this view stays blank as well.
   수정 라운드(2026-12-27, 계약 5 덧붙임 X3 · X5 · X6): 대화 제목은 서버의 것(첫 메시지 40자)만 쓴다. 목록 아래 '지난 대화'(closed: 더는 쓸 수
   없는 남의 에이전트와 나눈 대화) 회색 카드, 쓸 수 없는 에이전트(남의 지난 대화 · 내가 내린 것)는 읽기만 하고 입력줄 위에 안내 띠를 둔다.
   마지막으로 본 에이전트 · 대화를 기억해(localStorage, 사람별) 다시 들어오면 그곳을 연다(없어졌으면 목록). 대화를 열 때 · 새 대화 · 409 에서
   에이전트 카드를 다시 읽는다. 승인 카드: 처음 보는 주소(fetch_url) · work_get 은 가져올 곳(args.to) · 미리보기 없는 이진 파일.
   Fix round (2026-12-27, addendum X3, X5, X6): conversation titles come from the server only (the first message, 40 characters).
   Under the list, 'Past conversations' (closed: chats with someone else's agent that can no longer be used) as grey cards; an
   unusable agent (someone else's past chats, or one I unpublished) is read-only with a notice band above the composer. The last
   agent and conversation are remembered (localStorage, per person) and reopened on re-entry (the list when gone). The agent card
   is read again on opening a conversation, on a new conversation and on a 409. Approval cards: a first-seen address (fetch_url),
   work_get showing its destination (args.to) and binary files without a preview.
   6차(2026-12-27, 계약 6 · 덧붙임 의 F 몫, 깃발은 GET /api/agents 의 features): 질문 카드([data-aa-question], 늘 펼침 · 답하면 잠금 · 409 면 다시
   불러오기, 상태 줄 '답을 기다리는 중') · 작업 과정을 펼친 곳 맨 위의 할 일 목록 · 끝내기 전 확인 줄 · 답한 모델 · ref_view · view_file 의 '그림으로
   봄' 과 썸네일 · save_pdf 요약 · 입력줄 그림 붙이기([+] · 붙여넣기 · 끌어다 놓기, 칩, 보낸 말풍선의 작은 그림). 질문 카드 · 쟁반 · 썸네일 · 할 일 ·
   모델 글은 agentic.js 의 것(AI365_agenticUi)을 쓴다.
   Phase 6 (2026-12-27, the F part of contract 6 and its addenda; flags from GET /api/agents features): the question card
   ([data-aa-question]: always open, locked once answered, a 409 reloads, the status line says 'waiting for your answer'), the to-do
   list at the top of the expanded work line, the check lines, the answering model, 'viewed as images' with thumbnails for ref_view
   and view_file, the save_pdf summary, and image attachments in the composer ([+], paste, drop, chips, small images in the sent
   bubble). The question card, tray, thumbnails, to-dos and model wording come from agentic.js (AI365_agenticUi).
   6차 마무리(2026-12-27): 질문이 기다릴 때 입력줄의 글 = 그 답(서버 응답 {answered}, 안내 글 '질문에 답을 입력하세요') · 서버 글의 EN(오류 줄 ·
   중단 줄 · 서버가 모델 대신 낸 답 · 실패 요약, agentic.js 의 srvT · noteT · ansT).
   Phase 6 wrap-up (2026-12-27): composer text answering a waiting question (the server's {answered} reply, the hint 'Type your answer
   to the question') and English for server text (error lines, stop markers, the server's stand-in answers, failed summaries; via
   agentic.js's srvT, noteT and ansT).
===================================================================== */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (window.AI365_aiAgent) return;   // 두 번 실리면 처음 것만 / when loaded twice, the first copy wins

  const API = '/api/agents', AG = '/api/agentic';
  const VIEW = 'agentplat';
  const RETRY_MS = 3000, RETRY_SLOW_MS = 15000, EVENT_PAGE = 500, LIST_POLL_MS = 10000, TICK_MS = 1000;
  const BUSY = { running: true, waiting: true };
  const FOLDER_OK = { none: true, optional: true, required: true };
  const LAST_KEY = 'ai365_aa_last:';   // localStorage + 사람 id: 마지막으로 본 {agent, chat}(다시 들어오면 연다) / plus the person's id: the last {agent, chat} seen (reopened on re-entry)
  // 서버가 status note 로 쓰는 고정 문구는 agentic.js 사전이 번역한다. mcp_action 은 이 화면의 쓰는 사람 말로(E5, Agentic 셸 문구는 그대로)
  // agentic.js's dictionary translates the server's fixed status notes; mcp_action reads in this view's user words (E5; the shell keeps its own)
  const REASON = { mcp_action: '외부 시스템에 작업을 요청합니다. 계속하려면 허용해 주세요', budget: '스텝 또는 시간 예산을 다 썼습니다', outside: '허용 폴더 밖의 경로입니다' };
  // 폴더 안내 줄 중 '세션' 이 들어간 글은 이 화면에서 '이 대화' 로(E2). 그 밖(허용 · 거부)은 agentic.js 의 글 그대로
  // Folder bar texts that say 'session' read 'this conversation' here (E2); the rest (allow, denied) are agentic.js's as they are
  const BAR_NOHANDLE = "이 대화의 폴더 '{name}' 을(를) 이 브라우저에서 다시 열어 주세요";
  const RELINK = "이 대화의 폴더 '{folder}' 과 이름이 다른 폴더입니다: {name}. 이 폴더를 연결할까요?";
  // 판 확인 버튼의 [한국어, 영어](전역 사전의 '되돌리기' 는 다른 모듈이 먼저 'Undo' 로 넣어 두므로 자기 짝을 쓴다, L8)
  // [KO, EN] of the version confirm buttons (another module registers the global '되돌리기' as 'Undo' first, so these pairs stand alone, L8)
  const ROLL_WORD = { back: ['되돌리기', 'Roll back'], fwd: ['바꾸기', 'Switch'] };
  const TOOL_STATE = { ok: '성공', fail: '실행 실패', run: '실행 중…', wait: '승인을 기다리는 중', stop: '중단됨' };
  // 도구 → 묶음(아이콘) · 작업 과정 한 줄의 종류(같은 경로는 한 번만 세는 종류) / tool → group (icon) and the work line's kinds (some count a path once)
  const GROUP_OF = { read_file: 'read', list_dir: 'read', ref_read: 'read', ref_list: 'read', glob: 'search', grep: 'search', ref_search: 'search',
    write_file: 'write', edit_file: 'write', work_get: 'write', web_search: 'web', fetch_page: 'web', mcp_tool: 'mcp', skill: 'read',
    run_code: 'run', work_list: 'run', work_put: 'run',
    view_file: 'view', ref_view: 'view', save_pdf: 'pdf', ask_user: 'ask', todo_write: 'plan' };   // 6차 / phase 6
  const GROUP_ICON = { read: 'read', write: 'write', search: 'find', web: 'web', mcp: 'mcp', run: 'run', view: 'eye', pdf: 'pdf', ask: 'ask', plan: 'plan' };
  // 6차: 할 일 갱신은 작업 수에 세지 않는다(목록이 따로 보인다) / phase 6: to-do updates are not counted as work (the list shows on its own)
  const UNCOUNTED = { todo_write: true };
  const KINDS = [
    { k: 'read', tools: ['read_file', 'ref_read'], ko: '파일 {n}개 읽음', uniq: 'path' },
    { k: 'list', tools: ['list_dir', 'glob', 'ref_list', 'work_list'], ko: '목록 {n}번 확인' },
    { k: 'search', tools: ['grep', 'ref_search'], ko: '검색 {n}번' },
    { k: 'web', tools: ['web_search'], ko: '웹 검색 {n}번' },
    { k: 'page', tools: ['fetch_page'], ko: '웹 페이지 {n}개 읽음', uniq: 'url' },
    { k: 'write', tools: ['write_file', 'edit_file', 'work_get'], ko: '파일 {n}개 저장', uniq: 'path', uniqOf: { work_get: 'to' } },   // work_get 은 가져온 곳(to)으로 센다(M4) / work_get counts by its destination (to, M4)
    { k: 'mcp', tools: ['mcp_tool'], ko: '연결 도구 {n}번' },
    { k: 'skill', tools: ['skill'], ko: '스킬 {n}번' },
    { k: 'code', tools: ['run_code'], ko: '코드 {n}번 실행' },
    // 6차 / phase 6
    { k: 'view', tools: ['view_file', 'ref_view'], ko: '그림으로 {n}번 봄' },
    { k: 'pdf', tools: ['save_pdf'], ko: 'PDF {n}개 저장', uniq: 'to' },
    { k: 'ask', tools: ['ask_user'], ko: '질문 {n}번' },
  ];

  /* ── 도우미 / helpers ── */
  const esc = (typeof ai365Esc === 'function') ? ai365Esc : function (s) {
    return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  };
  function E(s) { return esc(s === null || s === undefined ? '' : s); }
  function T(ko) { return (typeof ai365T === 'function') ? ai365T(ko) : ko; }
  function isEn() { return typeof ai365CurrentLang === 'function' && ai365CurrentLang() === 'en'; }
  function acting() { return (typeof ai365ActingId === 'function') ? ai365ActingId() : ''; }
  function UI() { return window.AI365_agenticUi || null; }
  function FS() { return window.AI365_agenticFs || null; }
  // 6차 깃발(GET /api/agents 의 features, 덧붙임 2 의 9): 없으면 새 요소를 그리지 않는다. 공용 조각이 없는 옛 agentic.js 와도 꺼진다
  // Phase 6 flags (GET /api/agents features, addendum 2 item 9): no new pieces without them; also off with an older agentic.js lacking the shared pieces
  function feat(name) { const u = UI(); return !!(A.features && A.features[name] === true && u && typeof u.questionHtml === 'function'); }
  function api(url, method, body) { return UI().api(url, method, body); }
  function errT(m) { const u = UI(); return u && m ? u.errT(m) : (m || ''); }
  // 6차 마무리: 서버 글의 EN(agentic.js 의 공용 함수, 없는 옛 agentic.js 면 글 그대로) / phase 6 wrap-up: English for server text
  // (agentic.js's shared functions; an older agentic.js without them keeps the text as is)
  function srvT(s) { const u = UI(); s = s === null || s === undefined ? '' : String(s); return u && u.srvT ? u.srvT(s) : s; }
  function noteT(s) { const u = UI(); s = s === null || s === undefined ? '' : String(s); return u && u.noteT ? u.noteT(s) : T(s); }
  function ansT(s) { const u = UI(); s = s === null || s === undefined ? '' : String(s); return u && u.ansT ? u.ansT(s) : s; }
  function md(t) { return UI().md(t || ''); }
  function icon(n) { const u = UI(); return u ? u.icon(n) : ''; }
  function fmtT(ko, vars) {
    vars = vars || {};
    return T(ko).replace(/\{(\w+)\}/g, function (m, k) { return Object.prototype.hasOwnProperty.call(vars, k) ? String(vars[k]) : m; });
  }
  function fmtDur(ms) { const u = UI(); return u ? u.fmtDur(ms) : ''; }
  function say(msg) { if (msg && typeof toast === 'function') toast(errT(msg)); }
  function sayOk(msg) { if (msg && typeof toast === 'function') toast(msg, 'ok'); }
  function noop() { /* 일부러 비움 / intentionally empty */ }
  function cssq(s) { return (window.CSS && CSS.escape) ? CSS.escape(String(s)) : String(s).replace(/["\\]/g, '\\$&'); }
  function qs(params) {
    const parts = ['acting_user_id=' + encodeURIComponent(acting())];
    Object.keys(params || {}).forEach(function (k) { parts.push(k + '=' + encodeURIComponent(params[k] === null || params[k] === undefined ? '' : String(params[k]))); });
    return '?' + parts.join('&');
  }
  function sessUrl(id, tail) { return AG + '/sessions/' + encodeURIComponent(id) + (tail || ''); }
  function agentUrl(id, tail) { return API + '/' + encodeURIComponent(id) + (tail || ''); }
  function withActing(extra) { return Object.assign({ acting_user_id: acting() }, extra || {}); }
  function hm(s) { const m = /[T ](\d{2}:\d{2})/.exec(String(s || '')); return m ? m[1] : ''; }
  function when(s) { const m = /^\d{4}-(\d{2})-(\d{2})[T ](\d{2}:\d{2})/.exec(String(s || '')); return m ? m[1] + '-' + m[2] + ' ' + m[3] : ''; }
  function msOf(s) { const u = UI(), d = u && s ? u.parseTs(s) : null; return d ? d.getTime() : NaN; }
  function pieces(t) { return String(t || '').split(/\n\s*\n/).map(function (x) { return x.trim(); }).filter(Boolean); }
  function fromLangToggle(e) {
    const path = (e && typeof e.composedPath === 'function') ? e.composedPath() : [];
    for (let i = 0; i < path.length; i++) if (path[i] && path[i].id === 'ai365-lang-toggle') return true;
    return !!(e && e.target && e.target.closest && e.target.closest('#ai365-lang-toggle'));
  }
  function word(p) { return p[isEn() ? 1 : 0]; }
  // 마지막으로 본 에이전트 · 대화(사람별) / the last agent and conversation seen (per person)
  function lastKey() { return LAST_KEY + (acting() || '-'); }
  function saveLast(agent, chat) {
    try { if (agent) localStorage.setItem(lastKey(), JSON.stringify({ agent: String(agent), chat: String(chat || '') })); } catch (e) { /* 저장소 없음 / no storage */ }
  }
  function readLast() {
    let j = null;
    try { j = JSON.parse(localStorage.getItem(lastKey()) || 'null'); } catch (e) { j = null; }
    return j && typeof j.agent === 'string' && j.agent ? { agent: j.agent, chat: typeof j.chat === 'string' ? j.chat : '' } : null;
  }
  function forgetLast() { try { localStorage.removeItem(lastKey()); } catch (e) { /* 저장소 없음 / no storage */ } }

  /* ── EN 사전(정확히 일치하는 고정 문구, 정방향만 · 이미 있는 키는 그대로) / EN dictionary (fixed strings, forward only; existing keys stay) ──
     {n} 등은 그리는 때 채운다. 셸과 같은 낱말(허용 · 거부 · 다시 시도 · 폴더 열기 · {n}판 · 써 보기 …)은 agentic.js 사전이 이미 넣었다.
     Placeholders are filled when drawn; words shared with the shell (allow, deny, retry, open folder, version n, try it, …) come from agentic.js. */
  const DICT = {
    '배포된 에이전트를 골라 대화하세요': 'Pick a deployed agent and start a conversation', '에이전트 검색': 'Search agents',
    '아직 배포된 에이전트가 없습니다': 'No agents have been deployed yet', '찾는 에이전트가 없습니다': 'No agents match your search',
    '에이전트 목록을 불러오지 못했습니다': 'Could not load the agents', '내 것': 'Mine', '배포 전': 'Not deployed', '배포 내림': 'Unpublished',
    '새 대화': 'New conversation', '대화 목록': 'Conversations', '아직 대화가 없습니다': 'No conversations yet', '에이전트 관리': 'Manage agent',
    '에이전트를 찾을 수 없습니다': 'The agent could not be found', '에이전트를 불러오지 못했습니다': 'Could not load the agent',
    '대화를 불러오지 못했습니다': 'Could not load the conversation', '대화를 만들지 못했습니다': 'Could not start the conversation',
    '이 대화는 지워졌습니다': 'This conversation was deleted', '자주 쓰는 요청': 'Quick requests',
    '에이전트에게 요청할 내용을 적어 주세요': 'Tell the agent what you need', '보낼 내용': 'Message',
    '이 에이전트는 지금 쓸 수 없습니다': 'This agent is not available right now', '폴더를 먼저 열어 주세요': 'Open a folder first',
    '내 폴더를 열면 에이전트가 그 안의 파일을 읽고 씁니다': 'Open a folder and the agent reads and writes the files in it',
    '새 파일은 바로 저장하고, 원래 있던 파일을 고칠 때만 먼저 묻습니다': 'New files are saved at once; changing an existing file asks first',
    '바꾸기': 'Change',
    '원래 있던 파일을 고칩니다': 'An existing file will be changed', '작업 과정': 'Work steps',
    '파일 {n}개 읽음': 'Files read: {n}', '목록 {n}번 확인': 'Listings: {n}', '검색 {n}번': 'Searches: {n}', '웹 검색 {n}번': 'Web searches: {n}',
    '웹 페이지 {n}개 읽음': 'Web pages read: {n}', '파일 {n}개 저장': 'Files saved: {n}', '연결 도구 {n}번': 'Connector calls: {n}',
    '스킬 {n}번': 'Skills used: {n}', '코드 {n}번 실행': 'Code runs: {n}', '도구 {n}번': 'Other tools: {n}', '실패 {n}': 'Failed: {n}',
    '이 대화는 {n}판으로 이어집니다. 새 대화부터 {m}판입니다.': 'This conversation stays on version {n}. New conversations use version {m}.',
    '이 에이전트를 삭제할까요?': 'Delete this agent?',
    '모든 판과 대화가 함께 지워지고 되돌릴 수 없습니다.': 'Every version and conversation is deleted too, and this cannot be undone.',
    '에이전트를 삭제했습니다': 'Agent deleted', '에이전트 삭제': 'Delete agent', '목록으로 돌아가기': 'Back to the agent list',
    // 수정 라운드(2026-12-27) / the fix round
    '외부 시스템에 작업을 요청합니다. 계속하려면 허용해 주세요': 'This asks an outside system to act. Allow it to continue',
    '처음 보는 주소에 접속하려 합니다': 'The agent wants to open an address it has not seen in this chat',
    '미리보기를 만들 수 없는 파일입니다': 'No preview is available for this file',
    "이 대화의 폴더 '{name}' 을(를) 이 브라우저에서 다시 열어 주세요": "Open this conversation's folder '{name}' again in this browser",
    "이 대화의 폴더 '{folder}' 과 이름이 다른 폴더입니다: {name}. 이 폴더를 연결할까요?": "This folder's name differs from this conversation's folder '{folder}': {name}. Connect this folder?",
    '실행이 끝난 뒤 바꿀 수 있습니다': 'You can change it after the run ends',
    '거부 {n}': 'Denied: {n}', '승인 대기 {n}': 'Awaiting approval: {n}',
    '지난 대화': 'Past conversations', '더는 쓸 수 없는 에이전트와 나눈 대화입니다. 읽기만 할 수 있습니다.': 'Conversations with agents that can no longer be used. They are read-only.',
    '쓸 수 없음': 'No longer available', '지난 대화는 읽을 수 있습니다.': 'Past conversations can still be read.',
    '관리에서 다시 올리면 새 대화를 시작할 수 있습니다.': 'Publish it again from Manage to start new conversations.',
    // 6차(2026-12-27). 질문 카드 · 그림 · 할 일 · 확인 줄 · 모델 문구는 agentic.js 사전에 있다 / phase 6; the question card, image, to-do,
    // check-line and model wording lives in agentic.js's dictionary
    '그림으로 {n}번 봄': 'Viewed as images: {n}', 'PDF {n}개 저장': 'PDFs saved: {n}', '질문 {n}번': 'Questions: {n}',
    '다음 모델로 넘어감': 'fell back to the next model',
  };
  if (typeof AI365_KO2EN !== 'undefined') {
    Object.keys(DICT).forEach(function (k) { if (!(k in AI365_KO2EN)) AI365_KO2EN[k] = DICT[k]; });
  }

  /* ── 스타일 / styles ──
     앱 토큰(DS 변수, adapter.js ai365DsTokens 와 같은 기본값)만 쓴다. 버튼 · 말풍선 · 승인 카드 · 오류 줄 · diff · 대화 상자 · 상태 줄은
     agentic.js 의 같은 클래스(.ai365-ag-*)를 그대로 써서 Agentic 셸과 같은 모양이 된다.
     App tokens only (DS variables with the adapter.js ai365DsTokens fallbacks). Buttons, bubbles, approval cards, error lines, diffs,
     dialogs and the status line reuse agentic.js's classes (.ai365-ag-*), so they look exactly like the Agentic shell's. */
  (function style() {
    const D = function (name, value) { return 'var(--ds-' + name + ',' + value + ')'; };
    const FONT = '"Pretendard",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR","Segoe UI",sans-serif';
    const TY = function (role, w, size) { return D('type-' + role, w + ' ' + size + ' ' + FONT); };
    const FG1 = D('fg-1', '#21242C'), FG2 = D('fg-2', '#3E424B'), FG3 = D('fg-3', '#5D616A'), FG4 = D('fg-4', '#6C707A'), FG_DIS = D('fg-disabled', '#B9BDC8');
    const FG_ON = D('fg-on-brand', '#FFFFFF'), FGB2 = D('fg-brand-2', '#3940BD'), FG2_BH = D('fg-2-brand-hover', '#4450CE');
    const BG1 = D('bg-1', '#FFFFFF'), BG1_H = D('bg-1-hover', '#F6F8FD'), BG2 = D('bg-2', '#FAFCFF'), BG3 = D('bg-3', '#F6F8FD'), BG4 = D('bg-4', '#EFF2FA'), BG5 = D('bg-5', '#E7EBF6');
    const BG_DIS = D('bg-disabled', '#EFF2FA'), SUB_H = D('subtle-bg-hover', '#F6F8FD'), SUB_P = D('subtle-bg-pressed', '#DCE0EB');
    const BRAND = D('brand-bg', '#4450CE'), BRAND_H = D('brand-bg-hover', '#3940BD'), BRAND_P = D('brand-bg-pressed', '#1D008B'), BRAND2 = D('brand-bg-2', '#E4EDFF');
    const BRAND2_H = D('brand-bg-2-hover', '#CCDAFF'), CB = D('compound-brand', '#4450CE'), BSTROKE2 = D('brand-stroke-2', '#B4C6FF');
    const ST1 = D('stroke-1', '#CDD1DC'), ST1_H = D('stroke-1-hover', '#C3C7D2'), ST2 = D('stroke-2', '#DCE0EB'), ST_DIS = D('stroke-disabled', '#DCE0EB');
    const WARN_IC = D('warning-fg-1', '#BC4B09'), WARN_FG = D('warning-fg-2', '#8A3707'), WARN_BG = D('warning-bg-1', '#FFF9F5'), WARN_BD = D('warning-border-1', '#FDCFB4');
    const BAD = D('danger-fg-1', '#C50F1F'), BAD_BG = D('danger-bg-1', '#FDF3F4'), BAD_BD = D('danger-border-1', '#EEACB2');
    const SH12 = D('shadow-12', '0 0 2px #15135208, 0 8px 16px #15135214'), SH16 = D('shadow-16', '0 0 2px #1513520F, 0 8px 16px #15135224');
    const RING = D('focus-ring', '0 0 0 1px #FFFFFF, 0 0 0 3px #000000');
    const R_BTN = D('radius-button', '8px'), R_CARD = D('radius-card', '8px'), R_NAV = D('radius-nav-item', '4px'), R_BADGE = D('radius-badge', '4px');
    const R_MB = D('radius-message-bar', '8px'), R_COMP = D('radius-composer', '24px'), R2 = D('radius-2', '2px'), R8 = D('radius-8', '8px'), R12 = D('radius-12', '12px'), R_FULL = D('radius-full', '9999px');
    const CAP1 = TY('caption-1', 400, '12px/16px'), CAP1S = TY('caption-1-strong', 600, '12px/16px'), CAP2S = TY('caption-2-strong', 600, '10px/14px');
    const B1 = TY('body-1', 400, '14px/20px'), B2 = TY('body-2', 400, '16px/22px'), SUB2 = TY('subtitle-2', 600, '16px/22px'), SUB1 = TY('subtitle-1', 600, '20px/28px');
    const s = document.createElement('style');
    s.id = 'ai365AaStyle';
    s.textContent = [
      // 본문을 세로 flex 로(옛 서버에서는 비어 있어 보이는 변화가 없다) / the body as a column flex (empty, so no visible change on older servers)
      '#viewAgentPlat .ai365-ap-body{display:flex;flex-direction:column;}',
      '.ai365-aa{flex:1;min-height:0;display:flex;flex-direction:column;container-type:inline-size;container-name:aa;color:' + FG1 + ';font:' + B1 + ';border-top:1px solid ' + ST2 + ';position:relative;}',
      '.ai365-aa [hidden]{display:none !important;}',
      '.ai365-aa button,.ai365-aa-ov button{font-family:inherit;cursor:pointer;}',
      '.ai365-aa button:disabled{cursor:default;}',
      '.ai365-aa :is(button,[tabindex]):focus-visible{outline:none;box-shadow:' + RING + ';}',
      '.ai365-aa-tag{flex:none;display:inline-flex;align-items:center;height:20px;padding:0 6px;border-radius:' + R_BADGE + ';font:' + CAP2S + ';background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';white-space:nowrap;}',
      '.ai365-aa-tag.mine{background:' + BRAND2 + ';color:' + FGB2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';}',
      '.ai365-aa-tag.try{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-aa-none{padding:20px 4px;font:' + B1 + ';color:' + FG3 + ';}',
      '.ai365-aa-none.bad{color:' + BAD + ';}',
      '.ai365-aa-load{display:flex;align-items:center;gap:8px;padding:24px 4px;font:' + B1 + ';color:' + FG3 + ';}',
      /* 목록 = 카드 격자(좁으면 한 열) / the list = a card grid (one column when narrow) */
      '.ai365-aa-list{flex:1;min-height:0;overflow-y:auto;}',
      '.ai365-aa-lin{max-width:1120px;margin:0 auto;padding:24px 28px 40px;display:flex;flex-direction:column;gap:16px;}',
      '.ai365-aa-ltop{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;}',
      '.ai365-aa-ltop p{font:' + B1 + ';color:' + FG3 + ';}',
      '.ai365-aa-search{position:relative;display:flex;align-items:center;width:min(320px,100%);color:' + FG3 + ';}',
      '.ai365-aa-search svg{position:absolute;left:10px;pointer-events:none;}',
      '.ai365-aa-search input{width:100%;height:32px;border:0;border-radius:' + R8 + ';background:' + BG4 + ';padding:0 10px 0 32px;font:' + B1 + ';color:' + FG1 + ';outline:0;}',
      '.ai365-aa-search input::placeholder{color:' + FG4 + ';}',
      '.ai365-aa-search input:focus{box-shadow:inset 0 -2px 0 ' + CB + ';}',
      '.ai365-aa-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;}',
      '.ai365-aa-grid > div{display:flex;min-width:0;}',
      '.ai365-aa-card{flex:1;min-width:0;display:flex;flex-direction:column;gap:8px;padding:16px;border:1px solid ' + ST2 + ';border-radius:' + R12 + ';background:' + BG1 + ';text-align:left;color:' + FG1 + ';transition:background .12s,border-color .12s,box-shadow .12s;}',
      '.ai365-aa-card:hover{background:' + BG1_H + ';border-color:' + ST1_H + ';box-shadow:' + SH12 + ';}',
      '.ai365-aa-card .top{display:flex;align-items:center;gap:10px;min-width:0;}',
      '.ai365-aa-card .ic{flex:none;width:36px;height:36px;border-radius:' + R8 + ';background:' + BRAND2 + ';color:' + CB + ';display:flex;align-items:center;justify-content:center;}',
      '.ai365-aa-card .nm{flex:1;min-width:0;font:' + SUB2 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-card .ds{font:' + B1 + ';color:' + FG3 + ';display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:40px;overflow-wrap:anywhere;}',
      '.ai365-aa-card .ft{display:flex;align-items:center;gap:8px;margin-top:auto;min-width:0;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-aa-card .ow{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      // 내 배포 전 · 내림 = 회색 / my not-deployed and unpublished agents = grey
      '.ai365-aa-card.off{background:' + BG3 + ';}',
      '.ai365-aa-card.off .nm,.ai365-aa-card.off .ds{color:' + FG4 + ';}',
      '.ai365-aa-card.off .ic{background:' + BG5 + ';color:' + FG3 + ';}',
      // '지난 대화' 묶음(남의 쓸 수 없는 에이전트와 나눈 대화) / the 'Past conversations' group (chats with someone else's unusable agent)
      '.ai365-aa-pastw{display:flex;flex-direction:column;gap:12px;}',
      '.ai365-aa-pastw:empty{display:none;}',
      '.ai365-aa-sec{display:flex;flex-direction:column;gap:4px;margin-top:12px;padding-top:16px;border-top:1px solid ' + ST2 + ';}',
      '.ai365-aa-sec h3{font:' + SUB2 + ';color:' + FG1 + ';}',
      '.ai365-aa-sec p{font:' + CAP1 + ';color:' + FG3 + ';}',
      // 쓸 수 없는 에이전트의 안내 띠(DS 메시지 바, 경고 틴트) / the unusable-agent notice band (a DS message bar, warning tint)
      '.ai365-aa-band{display:flex;align-items:flex-start;gap:8px;padding:10px 12px;border:1px solid ' + WARN_BD + ';border-radius:' + R_MB + ';background:' + WARN_BG + ';font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-aa-band .ic{display:flex;flex:none;margin-top:2px;color:' + WARN_IC + ';}',
      '.ai365-aa-band .tx{display:flex;flex-direction:column;gap:2px;min-width:0;}',
      '.ai365-aa-band b{font-weight:600;}',
      '.ai365-aa-band .sub{font:' + CAP1 + ';color:' + FG3 + ';}',
      /* 에이전트 화면 / the agent view */
      '.ai365-aa-agent{flex:1;min-height:0;display:flex;flex-direction:column;}',
      '.ai365-aa-head{flex:none;display:flex;align-items:center;gap:6px;min-height:52px;padding:8px 16px 8px 10px;border-bottom:1px solid ' + ST2 + ';min-width:0;}',
      '.ai365-aa-ib{flex:none;width:32px;height:32px;display:flex;align-items:center;justify-content:center;border:0;border-radius:' + R_BTN + ';background:none;color:' + FG2 + ';}',
      '.ai365-aa-ib:hover:not(:disabled){background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-aa-ib:active:not(:disabled){background:' + SUB_P + ';}',
      '.ai365-aa-ib[aria-expanded="true"]{background:' + SUB_H + ';color:' + FG2_BH + ';}',
      // ← 목록 = DS Subtle 버튼 M(32 · r8, 아이콘 + 글) / ← List = a DS Subtle button M (32, r8, icon and text)
      '.ai365-aa-back{flex:none;height:32px;display:inline-flex;align-items:center;gap:2px;padding:0 10px 0 4px;border:0;border-radius:' + R_BTN + ';background:none;font:' + B1 + ';color:' + FG2 + ';}',
      '.ai365-aa-back:hover{background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-aa-back:active{background:' + SUB_P + ';}',
      '.ai365-aa-head .ai365-aa-hname{margin-left:4px;padding-left:10px;border-left:1px solid ' + ST2 + ';}',
      '.ai365-aa-hname{display:flex;align-items:center;gap:8px;min-width:0;}',
      '.ai365-aa-hname .nm{font:' + SUB2 + ';color:' + FG1 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-head .sp{flex:1;}',
      '.ai365-aa-chatsbtn{display:none !important;}',
      '.ai365-aa-main{flex:1;min-height:0;display:flex;position:relative;}',
      '.ai365-aa-side{flex:none;width:248px;display:flex;flex-direction:column;gap:6px;padding:12px 10px 0;border-right:1px solid ' + ST2 + ';background:' + BG3 + ';min-height:0;}',
      '.ai365-aa-side > .ai365-ag-btn{justify-content:flex-start;}',
      '.ai365-aa-chats{flex:1;min-height:0;overflow-y:auto;margin:0 -4px;padding:2px 4px 12px;display:flex;flex-direction:column;gap:2px;}',
      '.ai365-aa-chat{width:100%;height:40px;display:flex;align-items:center;gap:8px;padding:0 10px;border:0;border-radius:' + R_NAV + ';background:none;font:' + B1 + ';color:' + FG2 + ';text-align:left;position:relative;}',
      '.ai365-aa-chat:hover{color:' + FG2_BH + ';background:' + BG2 + ';}',
      '.ai365-aa-chat.on{color:' + FG1 + ';font-weight:600;}',
      '.ai365-aa-chat.on::before{content:"";position:absolute;left:0;top:12px;width:4px;height:16px;border-radius:' + R2 + ';background:' + CB + ';}',
      '.ai365-aa-chat .tt{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-chat .tm{flex:none;font:' + CAP1 + ';color:' + FG4 + ';font-weight:400;}',
      '.ai365-aa-chat .dot{flex:none;width:8px;height:8px;border-radius:50%;background:transparent;}',
      '.ai365-aa-conv{flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;}',
      '.ai365-aa-scroll{flex:1;min-height:0;overflow-y:auto;}',
      '.ai365-aa-tx{max-width:820px;margin:0 auto;padding:24px 28px 16px;display:flex;flex-direction:column;gap:8px;}',
      '.ai365-aa-turn{display:flex;flex-direction:column;gap:8px;}',
      '.ai365-aa-turn > *{animation:ai365AgIn .16s ease;}',
      // 처음 화면: 설명 + 버튼 칩 / the empty conversation: the description and the button chips
      '.ai365-aa-intro{margin:48px auto 0;max-width:560px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:10px;}',
      '.ai365-aa-intro .ic{width:56px;height:56px;border-radius:' + R12 + ';background:' + BRAND2 + ';color:' + CB + ';display:flex;align-items:center;justify-content:center;margin-bottom:4px;}',
      '.ai365-aa-intro h2{font:' + SUB1 + ';color:' + FG1 + ';overflow-wrap:anywhere;}',
      '.ai365-aa-intro p{font:' + B1 + ';color:' + FG3 + ';white-space:pre-wrap;overflow-wrap:anywhere;}',
      '.ai365-aa-btns{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:10px;}',
      // 버튼 칩 = DS Interaction tag Brand(32 알약) / button chips = DS Interaction tags, brand, 32px pills
      '.ai365-aa-chip{height:32px;max-width:280px;display:inline-flex;align-items:center;padding:0 14px;border:1px solid ' + BSTROKE2 + ';border-radius:' + R_FULL + ';background:' + BRAND2 + ';font:' + B1 + ';color:' + FGB2 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:background .12s;}',
      '.ai365-aa-chip:hover:not(:disabled){background:' + BRAND2_H + ';}',
      '.ai365-aa-chip:disabled{background:' + BG_DIS + ';border-color:' + ST_DIS + ';color:' + FG_DIS + ';}',
      '.ai365-aa-chip.sm{height:28px;padding:0 10px;font:' + CAP1 + ';flex:none;}',
      '.ai365-aa-chiprow{display:flex;gap:6px;overflow-x:auto;padding:0 4px 2px;}',
      // 작업 과정 한 줄(기본 접힘) / the work line (collapsed by default)
      '.ai365-aa-proc{align-self:flex-start;max-width:100%;display:flex;flex-direction:column;}',
      '.ai365-aa-proch{align-self:flex-start;display:inline-flex;align-items:center;gap:8px;max-width:100%;min-height:28px;padding:4px 10px;border:1px solid ' + ST2 + ';border-radius:' + R_FULL + ';background:' + BG2 + ';font:' + CAP1 + ';color:' + FG2 + ';text-align:left;}',
      '.ai365-aa-proch:hover{background:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-aa-proch .tx{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-proch .bad{flex:none;color:' + BAD + ';font-weight:600;}',
      '.ai365-aa-proch .wt{flex:none;color:' + WARN_FG + ';font-weight:600;}',
      '.ai365-aa-proch .du{flex:none;color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      // '파일 3개 읽음 · 거부 1 · 12초' 처럼 앞에 조각이 있는 조각마다 가운뎃점(성공 · 거부 · 실패 · 승인 대기 · 시간) / a middle dot before each piece that follows another
      '.ai365-aa-proch :is(.tx,.bad,.wt) ~ :is(.bad,.wt,.du:not(:empty))::before{content:"·";margin-right:8px;color:' + FG4 + ';font-weight:400;}',
      '.ai365-aa-proch .cv{flex:none;display:flex;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-aa-proc.open .ai365-aa-proch .cv{transform:rotate(90deg);}',
      '.ai365-aa-procl{list-style:none;margin:6px 0 2px;padding:6px;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG1 + ';display:flex;flex-direction:column;gap:2px;max-height:320px;overflow:auto;}',
      '.ai365-aa-prow{display:flex;align-items:center;gap:8px;min-height:28px;padding:2px 6px;font:' + CAP1 + ';color:' + FG2 + ';min-width:0;}',
      '.ai365-aa-prow .ic{display:flex;color:' + FG3 + ';flex:none;}',
      '.ai365-aa-prow .lb{flex:0 1 auto;min-width:0;font-weight:600;color:' + FG1 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-prow .sm{flex:1 1 auto;min-width:0;color:' + FG3 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-prow .du{flex:none;color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      // 입력줄 = 제품 시트 입력 카드(Agentic 과 같은 모양) / the composer = the product-sheet input card (as in Agentic)
      '.ai365-aa-foot{flex:none;padding:6px 24px 16px;}',
      '.ai365-aa-foot-in{max-width:820px;margin:0 auto;display:flex;flex-direction:column;gap:8px;}',
      '.ai365-aa-fold{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;min-height:36px;padding:6px 8px 6px 12px;border:1px solid ' + ST2 + ';border-radius:' + R_MB + ';background:' + BG2 + ';font:' + CAP1 + ';color:' + FG2 + ';}',
      '.ai365-aa-fold .ic{display:flex;flex:none;color:' + FG3 + ';}',
      '.ai365-aa-fold .lb{flex:none;font:' + CAP1S + ';color:' + FG1 + ';}',
      '.ai365-aa-fold .tx{flex:1 1 160px;min-width:0;overflow-wrap:anywhere;}',
      '.ai365-aa-fold .ai365-ag-btn{flex:none;}',
      '.ai365-aa-fold .hint{flex-basis:100%;color:' + FG3 + ';padding-left:22px;}',
      '.ai365-aa-fold:is([data-state="need"],[data-state="prompt"],[data-state="nohandle"]){border-color:' + WARN_BD + ';background:' + WARN_BG + ';}',
      '.ai365-aa-fold:is([data-state="need"],[data-state="prompt"],[data-state="nohandle"]) .ic{color:' + WARN_IC + ';}',
      '.ai365-aa-fold[data-state="denied"]{border-color:' + BAD_BD + ';background:' + BAD_BG + ';}',
      '.ai365-aa-fold[data-state="denied"] .ic{color:' + BAD + ';}',
      '.ai365-aa-comp{display:flex;align-items:flex-end;gap:8px;border:1px solid ' + ST2 + ';border-radius:' + R_COMP + ';background:' + BG1 + ';box-shadow:' + SH12 + ';padding:10px 10px 10px 18px;transition:border-color .12s;}',
      '.ai365-aa-comp:focus-within{border-color:' + ST1 + ';}',
      '#ai365AaInput{flex:1;min-width:0;display:block;min-height:40px;max-height:200px;border:0;outline:0;resize:none;background:transparent;font:' + B2 + ';color:' + FG1 + ';padding:9px 2px;overflow-y:auto;}',
      '#ai365AaInput::placeholder{color:' + FG4 + ';}',
      '#ai365AaInput:disabled{cursor:not-allowed;}',
      '.ai365-aa-send,.ai365-aa-stop{flex:none;width:40px;height:40px;border:0;border-radius:50%;display:flex;align-items:center;justify-content:center;color:' + FG_ON + ';background:' + BRAND + ';transition:background .12s;}',
      '.ai365-aa-send:hover:not(:disabled),.ai365-aa-stop:hover:not(:disabled){background:' + BRAND_H + ';}',
      '.ai365-aa-send:active:not(:disabled),.ai365-aa-stop:active:not(:disabled){background:' + BRAND_P + ';}',
      '.ai365-aa-send:disabled,.ai365-aa-stop:disabled{background:' + BG_DIS + ';color:' + FG_DIS + ';}',
      /* 6차: 작업 과정 펼친 곳의 할 일 · 확인 · 모델 줄, 그 줄의 썸네일, 입력줄 [+] · 그림 칩(모양은 agentic.js 의 .ai365-ag-* 를 쓴다)
         phase 6: the to-do, check and model rows in the expanded work line, thumbnails on a row, the composer's [+] and image chips (looks from agentic.js's .ai365-ag-*) */
      '.ai365-aa-ptodo{list-style:none;margin:0 0 4px;padding:4px 6px 6px;border-bottom:1px solid ' + ST2 + ';}',
      '.ai365-aa-ptodo .ai365-ag-todol{padding:2px 0 0;max-height:none;}',
      '.ai365-aa-ptodo .hd{display:flex;align-items:center;gap:6px;font:' + CAP1S + ';color:' + FG2 + ';}',
      '.ai365-aa-ptodo .hd .n{font-weight:400;color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-aa-pnote{list-style:none;display:flex;align-items:center;gap:6px;min-height:24px;padding:2px 6px;font:' + CAP1 + ';color:' + FG3 + ';min-width:0;}',
      '.ai365-aa-pnote .ic{display:flex;flex:none;color:' + FG4 + ';}',
      '.ai365-aa-pnote .tx{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-aa-pnote.fb .tx{color:' + WARN_FG + ';}',
      '.ai365-aa-pnote .ai365-ag-check{padding:0;}',
      // 높이 상한이 있는 세로 목록이라 줄이 줄어들지 않게(썸네일 줄이 다음 줄과 겹치지 않게) / a height-capped column, so rows never shrink (a thumbnail row never overlaps the next)
      '.ai365-aa-procl > li{flex-shrink:0;}',
      '.ai365-aa-prow.has-thumbs{flex-wrap:wrap;}',
      '.ai365-aa-prow .ai365-ag-thumbs{flex-basis:100%;padding:2px 0 4px 23px;}',
      '.ai365-aa-foot-in > .ai365-ag-imgs{padding:0;}',
      '.ai365-aa-comp .ai365-ag-attach{align-self:flex-end;}',
      /* 좁은 폭: 대화 목록은 머리의 [대화 목록]으로 여는 서랍 / narrow: the conversation list becomes a drawer opened from the header */
      '@container aa (max-width:760px){'
        + '.ai365-aa-side{display:none;}'
        + '.ai365-aa.side .ai365-aa-side{display:flex;position:absolute;left:0;top:0;bottom:0;z-index:6;width:min(280px,86%);box-shadow:' + SH16 + ';}'
        + '.ai365-aa-chatsbtn{display:flex !important;}'
        + '.ai365-aa-tx{padding:16px 14px 12px;}'
        + '.ai365-aa-foot{padding:6px 12px 12px;}'
        + '.ai365-aa-lin{padding:16px 14px 32px;}'
        + '.ai365-aa-head{padding:6px 10px 6px 6px;}'
        + '.ai365-aa-intro{margin-top:24px;}'
        + '}',
    ].join('\n');
    document.head.appendChild(s);
  })();

  /* ── 상태 / state ── */
  const A = {
    on: false, el: null, root: null, tok: 0, actor: undefined, off: false,
    features: {}, agents: [], closed: [], listLoading: false, listErr: '', q: '', view: 'list', pending: null,
    agentId: '', agent: null, versions: null, agentLoading: false, agentErr: '', agentTok: 0, chats: [], preview: false, side: false,
    cur: null, curLoading: false, curErr: '', chatTok: 0, creating: null,
    events: [], lastSeq: 0, turns: [], tmap: {}, calls: {}, approvals: {}, deciding: {}, procOpen: {}, pvOpen: {},
    live: null, liveRaf: null, liveDone: {}, livePaints: 0,
    retryAt: 0, retrying: false, retryGone: {}, lastTurnSeq: 0,
    pend: '', steer: [], sending: false, stopping: false,
    es: null, reTimer: null, reFails: 0, gone: '', tick: null, listTimer: null,
    fq: null, fs: {}, fsBusy: false, fsChk: '', dlg: null,
    // 6차: 질문 id → 질문 · 보내는 중인 답 · 그 오류 · 직접 입력 초안 · 그림 쟁반 · 보내는 중인 그림 수
    // Phase 6: question id → question, the answer being sent, its error, own-answer drafts, the image tray, the image count being sent
    questions: {}, asking: {}, qErr: {}, qDraft: {}, tray: null, pendN: 0,
  };
  const R = {};   // 끼운 DOM 참조 / references to the inserted DOM
  function isBusy() { return !!(A.cur && BUSY[A.cur.status]); }
  function resetTranscript() {
    liveStop();
    A.events = []; A.lastSeq = 0; A.turns = []; A.tmap = {}; A.calls = {}; A.approvals = {}; A.deciding = {}; A.lastTs = ''; A.lastAt = 0;
    A.procOpen = {}; A.pvOpen = {}; A.live = null; A.liveDone = {};
    A.retryAt = 0; A.retrying = false; A.retryGone = {}; A.lastTurnSeq = 0;
    A.pend = ''; A.steer = []; A.sending = false; A.stopping = false; A.reFails = 0; A.gone = '';
    A.questions = {}; A.asking = {}; A.qErr = {}; A.qDraft = {}; A.pendN = 0;   // 6차(그림 쟁반은 입력줄 몫이라 둔다) / phase 6 (the image tray belongs to the composer and stays)
  }
  // 지금 대화(없으면 에이전트)의 정보: 세션의 agent 객체가 먼저, 새 대화는 GET /api/agents/{id} 의 카드 + manifest
  // The current conversation's info (the agent's for a new one): the session's agent object first, else the card plus manifest of GET /api/agents/{id}
  function info() {
    const s = A.cur && A.cur.agent && typeof A.cur.agent === 'object' ? A.cur.agent : null, a = A.agent || {};
    const man = a.manifest && typeof a.manifest === 'object' ? a.manifest : a;
    const raw = s && Array.isArray(s.buttons) ? s.buttons : (Array.isArray(man.buttons) ? man.buttons : (Array.isArray(a.buttons) ? a.buttons : []));
    const folder = String((s && s.folder) || man.folder || a.folder || 'none');
    const av = Number(a.version !== undefined && a.version !== null ? a.version : a.current_version) || 0;
    return {
      // 대화가 있으면 그 판의 설명(서버가 agent.description 을 실어 줄 때), 없으면 에이전트의 것 / the conversation version's description when the server sends it, else the agent's
      name: String((s && s.name) || a.name || man.name || ''), description: String((s && s.description) || a.description || man.description || ''),
      // 상태는 방금 다시 읽은 카드가 먼저(대화를 연 뒤 내렸거나 다시 올렸을 수 있다) / the status from the freshly read card first (it may have changed since the chat opened)
      version: s && s.version !== undefined ? Number(s.version) || 0 : av, current: av,
      status: String(a.status || (s && s.status) || ''), preview: s ? s.preview === true : A.preview,
      folder: FOLDER_OK[folder] ? folder : 'none',
      buttons: raw.filter(function (b) { return b && typeof b === 'object' && String(b.label || '').trim() && String(b.prompt || '').trim(); }),
    };
  }
  function curFolder() { return A.cur && A.cur.folder ? String(A.cur.folder) : ''; }
  // 지금 쓸 수 없는 에이전트(남의 지난 대화 · 내가 내린 것): 써 보기 대화가 아니고 배포 중이 아님 → 읽기만 + 안내 띠(L1 · X6)
  // An agent that cannot be used now (someone else's past chats, or one I unpublished): not a trial and not published → read-only plus the band (L1, X6)
  function unavailable() {
    if (!A.agent || A.agentLoading || A.agentErr) return false;
    const inf = info();
    return !inf.preview && !!inf.status && inf.status !== 'published';
  }

  /* ── 마운트 · 해제 / mount and unmount ── */
  function mount(el) {
    if (!el) return;
    if (A.on && A.el === el) { if (A.pending && A.root) applyPending(); return; }
    if (A.on) unmount();
    if (!UI()) return;   // agentic.js 가 없으면 빈 화면 그대로 / blank without agentic.js
    A.on = true; A.el = el; A.tok += 1; A.off = false; A.actor = acting();
    A.view = 'list'; A.side = false;
    if (!A.fq && FS()) A.fq = FS().queue({ ready: fqReady, changed: function () { paintFolder(); }, denied: fsRecheck });
    if (!A.tray && UI() && typeof UI().imageTray === 'function') A.tray = UI().imageTray(paintImgs, say);   // 6차 L2 / phase 6 L2
    loadList();
  }
  function unmount() {
    if (!A.on) return;
    A.on = false; A.tok += 1; A.agentTok += 1; A.chatTok += 1;
    closeStream(); stopTick(); stopListPoll(); closeDlg(true);
    if (A.cur && A.fq) A.fq.forget(true);
    if (A.tray) A.tray.clear();   // 6차: 입력줄 글처럼 나가면 버린다 / phase 6: dropped on leaving, like the composer text
    resetTranscript();
    if (A.root) A.root.remove();
    A.root = null; A.el = null; A.cur = null; A.agent = null; A.agentId = ''; A.chats = []; A.versions = null; A.creating = null;
    A.fsBusy = false; A.fsChk = '';
    Object.keys(R).forEach(function (k) { delete R[k]; });
  }
  // 옛 서버 · agentic.js 없음 = 아무것도 그리지 않는다(빈 본문 그대로) / older server or no agentic.js: nothing is drawn (the body stays empty)
  function ensureRoot() {
    if (A.root || !A.el) return;
    A.root = document.createElement('div');
    A.root.className = 'ai365-aa';
    A.root.addEventListener('click', onClick);
    A.root.addEventListener('input', onInput);
    A.root.addEventListener('keydown', onKey);
    A.root.addEventListener('change', onChange);   // 6차 L2: [+] 로 고른 그림 / phase 6 L2: images picked with [+]
    A.el.appendChild(A.root);
  }
  // AI Agent 화면의 그 에이전트 · 대화로(Agentic 배포 대화 상자의 [써 보기] · [AI Agent 에서 보기]) / to that agent and conversation (from the deploy dialog)
  function open(target) {
    target = target || {};
    A.pending = { agent: String(target.agent || ''), session: String(target.session || ''), preview: target.preview === true };
    if (A.on && A.root) { applyPending(); return; }
    if (A.on) return;   // 목록을 읽는 중: 끝나면 이어서 / the list is loading; continued once it lands
    if (typeof window.showView === 'function') window.showView(VIEW);
  }
  function applyPending() {
    const p = A.pending;
    A.pending = null;
    if (!p) return;
    if (p.agent) openAgent(p.agent, { session: p.session, preview: p.preview }); else showList(true, true);
  }

  /* ── 목록 / the list ── */
  function loadList() {
    if (!A.on) return;
    const tok = A.tok;
    A.listLoading = true; A.listErr = '';
    if (A.root && A.view === 'list') paintGrid();
    api(API + qs()).then(function (d) {
      if (tok !== A.tok || !A.on) return;
      const f = d && d.features;
      if (!f || typeof f !== 'object' || f.agents !== true) { A.off = true; return; }   // 깃발 없음 = 옛 서버 / no flag = an older server
      A.features = f;
      A.agents = Array.isArray(d.agents) ? d.agents.filter(function (a) { return a && a.id; }) : [];
      A.closed = Array.isArray(d.closed) ? d.closed.filter(function (a) { return a && a.id; }) : [];
      A.listLoading = false;
      if (!A.root) {
        ensureRoot();
        if (A.pending) { applyPending(); return; }
        // 다시 들어오면 마지막으로 본 에이전트 · 대화로(없어졌으면 목록으로 돌아온다) / re-entry opens the last agent and chat (back to the list when gone)
        const last = readLast();
        if (last) { openAgent(last.agent, { session: last.chat, restore: true }); return; }
        paintList();
        ensureListPoll();
        return;
      }
      if (A.pending) { applyPending(); return; }
      if (A.view === 'list') paintGrid();
    }).catch(function (err) {
      if (tok !== A.tok || !A.on) return;
      A.listLoading = false;
      // 처음 읽기가 404 = 옛 서버(빈 화면 그대로). 그 밖의 실패는 새 서버의 오류라 다시 시도 줄을 보인다
      // A first answer of 404 = an older server (stays blank); other failures come from a new server and show a retry line
      if (!A.root) {
        if (err && err.status === 404) { A.off = true; return; }
        ensureRoot();
        A.listErr = (err && err.message) || T('에이전트 목록을 불러오지 못했습니다');
        A.pending = null;
        paintList();
        return;
      }
      A.listErr = (err && err.message) || T('에이전트 목록을 불러오지 못했습니다');
      if (A.view === 'list') paintGrid();
    });
  }
  // forget = 다시 들어와도 목록부터(← 목록 · 에이전트가 없어짐) / forget = re-entry starts at the list (back button, agent gone)
  function showList(reload, forget) {
    if (forget) forgetLast();
    A.agentTok += 1; A.chatTok += 1;
    closeStream(); stopTick(); closeDlg(true);
    if (A.cur && A.fq) A.fq.forget(true);
    resetTranscript();
    A.view = 'list'; A.agent = null; A.agentId = ''; A.cur = null; A.chats = []; A.versions = null; A.side = false; A.preview = false; A.creating = null;
    A.fsChk = '';
    paintList();
    if (reload) loadList();
    const s = A.root && A.root.querySelector('[data-aa="search"]');
    if (s) { try { s.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  function paintList() {
    if (!A.root) return;
    Object.keys(R).forEach(function (k) { delete R[k]; });
    A.root.classList.remove('side');
    A.root.innerHTML = '<div class="ai365-aa-list"><div class="ai365-aa-lin">'
      + '<div class="ai365-aa-ltop"><p>' + E(T('배포된 에이전트를 골라 대화하세요')) + '</p>'
      + '<label class="ai365-aa-search">' + icon('search') + '<input type="search" data-aa="search" placeholder="' + E(T('에이전트 검색')) + '" aria-label="' + E(T('에이전트 검색')) + '" value="' + E(A.q) + '" autocomplete="off" data-i18n-skip></label></div>'
      + '<div class="ai365-aa-grid" role="list" aria-label="AI Agent"></div><div class="ai365-aa-pastw" data-aa-pastw></div></div></div>';
    R.grid = A.root.querySelector('.ai365-aa-grid');
    R.past = A.root.querySelector('[data-aa-pastw]');
    paintGrid();
  }
  function paintGrid() {
    if (!R.grid) return;
    if (R.past && !A.closed.length) R.past.innerHTML = '';
    if (A.listLoading && !A.agents.length) { R.grid.innerHTML = '<div class="ai365-aa-load"><span class="ai365-ag-spin" aria-hidden="true"></span>' + E(T('불러오는 중…')) + '</div>'; return; }
    if (A.listErr && !A.agents.length) {
      R.grid.innerHTML = '<div class="ai365-aa-none bad" role="alert"><span data-i18n-skip>' + E(errT(A.listErr)) + '</span> <button type="button" class="ai365-ag-btn sm" data-aa="reload">' + E(T('다시 시도')) + '</button></div>';
      return;
    }
    const q = A.q.trim().toLowerCase();
    const hit = function (a) { return !q || String(a.name || '').toLowerCase().indexOf(q) >= 0 || String(a.description || '').toLowerCase().indexOf(q) >= 0; };
    const list = A.agents.filter(hit), past = A.closed.filter(hit);
    // 지난 대화(closed): 목록 아래 회색 카드 묶음, 검색도 같이 거른다 / past conversations (closed): a grey card group under the list, filtered by the search too
    const pastHtml = past.length ? '<div class="ai365-aa-sec" role="group" aria-labelledby="ai365AaPastH" data-aa-past><h3 id="ai365AaPastH">' + E(T('지난 대화')) + '</h3>'
      + '<p>' + E(T('더는 쓸 수 없는 에이전트와 나눈 대화입니다. 읽기만 할 수 있습니다.')) + '</p></div>'
      + '<div class="ai365-aa-grid" role="list" aria-labelledby="ai365AaPastH">' + past.map(function (a) { return cardHtml(a, true); }).join('') + '</div>' : '';
    const none = function (ko) { return '<div class="ai365-aa-none">' + E(T(ko)) + '</div>'; };
    // 지난 대화에서만 찾았으면 위 격자는 비워 둔다 / when only past conversations match, the grid above stays empty
    R.grid.innerHTML = !A.agents.length ? none('아직 배포된 에이전트가 없습니다')
      : (list.length ? list.map(function (a) { return cardHtml(a, false); }).join('') : (past.length ? '' : none('찾는 에이전트가 없습니다')));
    if (R.past) R.past.innerHTML = pastHtml;
  }
  function cardHtml(a, closed) {
    const off = closed || a.status !== 'published', v = Number(a.version !== undefined && a.version !== null ? a.version : a.current_version) || 0;
    const st = closed ? '쓸 수 없음' : (off ? (a.status === 'unpublished' ? '배포 내림' : '배포 전') : '');
    return '<div role="listitem"><button type="button" class="ai365-aa-card' + (off ? ' off' : '') + '" data-aa-card="' + E(a.id) + '" data-status="' + E(a.status || '') + '"' + (closed ? ' data-aa-closed' : '') + '>'
      + '<span class="top"><span class="ic">' + icon('agent') + '</span><span class="nm" data-i18n-skip>' + E(a.name || '') + '</span>'
      + (a.mine ? '<span class="ai365-aa-tag mine">' + E(T('내 것')) + '</span>' : '') + '</span>'
      + '<span class="ds" data-i18n-skip>' + E(a.description || '') + '</span>'
      + '<span class="ft"><span class="ow" data-i18n-skip>' + E(a.owner_name || '') + '</span>'
      + (v ? '<span class="ai365-aa-tag" data-i18n-skip>' + E(fmtT('{n}판', { n: v })) + '</span>' : '')
      + (st ? '<span class="ai365-aa-tag st" data-aa-st="' + E(closed ? 'closed' : a.status) + '">' + E(T(st)) + '</span>' : '') + '</span></button></div>';
  }
  // 다른 대화가 돌고 있으면 목록을 10초마다 다시 읽는다(점 갱신) / re-read the conversations every 10 s while another one runs (dots)
  function ensureListPoll() {
    const need = A.on && A.view === 'agent' && A.chats.some(function (c) { return BUSY[c.status] && !(A.cur && A.cur.id === c.id); });
    if (need && !A.listTimer) A.listTimer = setInterval(refreshChats, LIST_POLL_MS);
    else if (!need) stopListPoll();
  }
  function stopListPoll() { if (A.listTimer) { clearInterval(A.listTimer); A.listTimer = null; } }

  /* ── 에이전트 화면 / the agent view ── */
  function openAgent(id, opts) {
    opts = opts || {};
    if (!A.on || !A.root || !id) return;
    const tok = ++A.agentTok;
    A.chatTok += 1;
    closeStream(); stopTick(); closeDlg(true);
    if (A.cur && A.fq) A.fq.forget(true);
    resetTranscript();
    const card = A.agents.concat(A.closed).filter(function (a) { return a.id === id; })[0] || null;
    A.view = 'agent'; A.agentId = id; A.agent = card ? Object.assign({}, card) : null; A.versions = null; A.agentLoading = true; A.agentErr = '';
    A.chats = []; A.cur = null; A.curErr = ''; A.curLoading = !!opts.session; A.preview = opts.preview === true; A.side = false; A.creating = null;
    saveLast(id, opts.session || '');
    paintAgent();
    Promise.all([api(agentUrl(id) + qs()), api(agentUrl(id, '/chats') + qs()).catch(function () { return null; })]).then(function (res) {
      if (tok !== A.agentTok || !A.on) return;
      const a = res[0] && res[0].agent;
      if (!a || !a.id) throw new Error(T('에이전트를 불러오지 못했습니다'));
      A.agent = a;
      A.versions = Array.isArray(res[0].versions) ? res[0].versions : null;
      A.chats = res[1] && Array.isArray(res[1].sessions) ? res[1].sessions : [];
      A.agentLoading = false;
      // 아직 배포 전(draft)인 내 것은 써 보기 대화뿐이다. 내가 내린 것은 써 보기로 바꾸지 않고 지난 대화를 읽기만 한다(L1)
      // My draft (never deployed) only has trial chats; one I unpublished is not switched to trials, its past chats are read-only (L1)
      if (a.mine && a.status === 'draft') A.preview = true;
      paintAgent();
      // 쓸 수 없는 에이전트는 가장 최근 대화부터 보여 준다(빈 새 대화 대신) / an unusable agent shows its latest chat (instead of an empty new one)
      const sid = opts.session || (unavailable() && A.chats[0] ? String(A.chats[0].id) : '');
      if (sid) openChat(sid, { fresh: true, restore: !!opts.restore }); else newChat(true, true);
      ensureListPoll();
    }).catch(function (err) {
      if (tok !== A.agentTok || !A.on) return;
      if (err && err.status === 404) { if (!opts.restore) say(T('에이전트를 찾을 수 없습니다')); showList(true, true); return; }
      A.agentLoading = false; A.curLoading = false; A.agentErr = (err && err.message) || T('에이전트를 불러오지 못했습니다');
      paintAgent();
    });
  }
  // 카드 다시 읽기(대화를 열 때 · 새 대화 · 409): 내렸거나 다시 올렸으면 안내 띠 · 입력줄이 따라 바뀐다, 없어졌으면 목록으로
  // Re-read the card (on opening a chat, a new chat or a 409): an unpublish or re-publish updates the band and composer; gone = the list
  function refreshAgent() {
    if (!A.on || !A.agentId) return;
    const tok = A.agentTok, id = A.agentId;
    api(agentUrl(id) + qs()).then(function (r) {
      if (tok !== A.agentTok || !r || !r.agent) return;
      A.agent = r.agent;
      A.versions = Array.isArray(r.versions) ? r.versions : A.versions;
      const i = A.agents.map(function (a) { return a.id; }).indexOf(id);
      if (i >= 0) A.agents[i] = Object.assign({}, A.agents[i], r.agent);
      paintHead(); paintFoot();
      // 처음 화면이면 다시 그린다(쓸 수 없게 됐으면 칩이 빠진다) / the intro is redrawn (its chips go when the agent became unusable)
      if (R.tx && R.tx.querySelector('[data-aa-intro]')) paintTranscript(); else syncIntroChips();
      if (A.dlg) paintDlg();
    }).catch(function (err) {
      if (tok !== A.agentTok || !A.on || !err || err.status !== 404) return;
      say(T('에이전트를 찾을 수 없습니다'));
      showList(true, true);
    });
  }
  function refreshChats() {
    if (!A.on || !A.agentId) return;
    const tok = A.agentTok;
    api(agentUrl(A.agentId, '/chats') + qs()).then(function (d) {
      if (tok !== A.agentTok || !d || !Array.isArray(d.sessions)) return;
      const cur = A.cur;
      A.chats = d.sessions.map(function (s) { return cur && s.id === cur.id ? Object.assign({}, s, { status: cur.status }) : s; });
      if (cur && cur.id && !A.chats.some(function (s) { return s.id === cur.id; })) A.chats.unshift(lightOf(cur));
      paintChats(); ensureListPoll();
    }).catch(noop);
  }
  function lightOf(s) { return { id: s.id, title: s.title, status: s.status, updated: s.updated, created: s.created, preview: !!(s.agent && s.agent.preview), folder: s.folder }; }
  function paintAgent() {
    if (!A.root) return;
    Object.keys(R).forEach(function (k) { delete R[k]; });
    A.root.classList.toggle('side', !!A.side);
    A.root.innerHTML = '<div class="ai365-aa-agent">'
      + '<div class="ai365-aa-head" data-aa-head></div>'
      + '<div class="ai365-aa-main"><aside class="ai365-aa-side" id="ai365AaSide" aria-label="' + E(T('대화 목록')) + '">'
      + '<button type="button" class="ai365-ag-btn" data-aa="new">' + icon('plus') + '<span>' + E(T('새 대화')) + '</span></button>'
      + '<div class="ai365-aa-chats" role="list" aria-label="' + E(T('대화 목록')) + '"></div></aside>'
      + '<section class="ai365-aa-conv"><div class="ai365-aa-scroll"><div class="ai365-aa-tx"></div></div>'
      + '<div class="ai365-aa-foot"><div class="ai365-aa-foot-in">'
      + '<div class="ai365-aa-band" data-aa-band role="status" hidden></div>'
      // 폴더 줄은 상태 글이 바뀌면 읽어 준다(L8) / the folder row announces its state changes (L8)
      + '<div class="ai365-aa-fold" data-aa-fold role="status" aria-live="polite" hidden></div>'
      + '<div class="ai365-aa-chiprow" data-aa-chips hidden role="group" aria-label="' + E(T('자주 쓰는 요청')) + '"></div>'
      + '<div class="ai365-ag-imgs" data-aa="imgs" role="group" hidden></div>'   // 6차 L2: 보내기 전 그림 칩 / phase 6 L2: image chips before sending
      + '<div class="ai365-aa-comp">'
      // 6차 L2: [+] = 그림 붙이기(첨부 메뉴가 따로 없어 바로 고르기 창) / phase 6 L2: [+] attaches images (no attach menu exists, so it opens the picker)
      + '<button type="button" class="ai365-ag-attach" data-aa="attach" hidden>' + icon('plus') + '</button>'
      + '<input type="file" data-aa="imgfile" accept="image/png,image/jpeg,image/webp,image/gif" multiple hidden tabindex="-1" aria-hidden="true">'
      + '<textarea id="ai365AaInput" rows="1" aria-label="' + E(T('보낼 내용')) + '" data-i18n-skip></textarea>'
      + '<button type="button" class="ai365-aa-send" data-aa="send" disabled>' + icon('send') + '</button>'
      + '<button type="button" class="ai365-aa-stop" data-aa="stop" hidden>' + icon('stop') + '</button></div>'
      + '</div></div></section></div></div>';
    R.head = A.root.querySelector('[data-aa-head]');
    R.chats = A.root.querySelector('.ai365-aa-chats');
    R.scroll = A.root.querySelector('.ai365-aa-scroll');
    R.tx = A.root.querySelector('.ai365-aa-tx');
    R.fold = A.root.querySelector('[data-aa-fold]');
    R.band = A.root.querySelector('[data-aa-band]');
    R.newBtn = A.root.querySelector('.ai365-aa-side [data-aa="new"]');
    R.chips = A.root.querySelector('[data-aa-chips]');
    R.input = A.root.querySelector('#ai365AaInput');
    R.send = A.root.querySelector('[data-aa="send"]');
    R.stop = A.root.querySelector('[data-aa="stop"]');
    // 6차 L2: 그림 칩 줄 · [+] · 숨은 파일 칸 · 입력 카드 · 대화 칸(끌어다 놓는 곳) / phase 6 L2: the chip row, [+], the hidden file input, the composer card and the conversation (the drop area)
    R.imgs = A.root.querySelector('[data-aa="imgs"]');
    R.attach = A.root.querySelector('[data-aa="attach"]');
    R.imgIn = A.root.querySelector('[data-aa="imgfile"]');
    R.comp = A.root.querySelector('.ai365-aa-comp');
    R.conv = A.root.querySelector('.ai365-aa-conv');
    R.input.addEventListener('paste', onPaste);
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(function (n) { R.conv.addEventListener(n, onDrag); });
    paintHead(); paintChats(); paintTranscript(); paintFoot();
  }
  function paintHead() {
    if (!R.head) return;
    const a = A.agent || {}, inf = info(), mine = a.mine === true;
    const ae = document.activeElement, keep = ae && R.head.contains(ae) && ae.getAttribute ? ae.getAttribute('data-aa') : '';   // 다시 그려도 초점은 같은 버튼에 / the focus stays on the same button
    paintHeadHtml(a, inf, mine);
    const back = keep && R.head.querySelector('[data-aa="' + cssq(keep) + '"]');
    if (back) { try { back.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  function paintHeadHtml(a, inf, mine) {
    const older = !inf.preview && inf.version && inf.current && inf.version < inf.current;
    const badge = !A.agent ? '' : (inf.preview ? '<span class="ai365-aa-tag try" data-aa-ver="try">' + E(T('써 보기')) + '</span>'
      : (inf.version ? '<span class="ai365-aa-tag" data-aa-ver="' + inf.version + '" data-i18n-skip' + (older ? ' title="' + E(fmtT('이 대화는 {n}판으로 이어집니다. 새 대화부터 {m}판입니다.', { n: inf.version, m: inf.current })) + '"' : '') + '>'
        + E(fmtT('{n}판', { n: inf.version })) + '</span>' : ''));
    // ← 목록(글이 있는 버튼이라 머리줄의 '홈으로' 화살표와 구별된다) / ← List (a labelled button, told apart from the header's back-home arrow)
    R.head.innerHTML = '<button type="button" class="ai365-aa-back" data-aa="back" aria-label="' + E(T('목록으로 돌아가기')) + '" title="' + E(T('목록으로')) + '">' + icon('left') + '<span>' + E(T('목록')) + '</span></button>'
      + '<div class="ai365-aa-hname"><span class="nm" data-i18n-skip title="' + E(inf.name) + '">' + E(inf.name) + '</span>' + badge + '</div><span class="sp"></span>'
      + '<button type="button" class="ai365-aa-ib ai365-aa-chatsbtn" data-aa="chats" aria-controls="ai365AaSide" aria-expanded="' + (A.side ? 'true' : 'false') + '" aria-label="' + E(T('대화 목록')) + '" title="' + E(T('대화 목록')) + '">' + icon('transcript') + '</button>'
      + (mine ? '<button type="button" class="ai365-ag-btn" data-aa="manage" aria-haspopup="dialog">' + E(T('관리')) + '</button>' : '');
  }
  // 대화 제목 = 서버의 title(첫 메시지 앞 40자). 아직 메시지가 없어 에이전트 이름이면 만든 때로(X6)
  // A conversation's title = the server's title (the first message's first 40 characters); still the agent name (no message yet) = when it was made (X6)
  function chatTitle(s) {
    const t = String(s.title || ''), name = String((A.agent && A.agent.name) || '');
    if (t && t !== name) return t;
    return when(s.created || s.updated) || t || s.id;
  }
  function paintChats() {
    if (!R.chats) return;
    if (A.agentLoading && !A.chats.length) { R.chats.innerHTML = '<div class="ai365-aa-load"><span class="ai365-ag-spin sm" aria-hidden="true"></span>' + E(T('불러오는 중…')) + '</div>'; return; }
    if (!A.chats.length) { R.chats.innerHTML = '<div class="ai365-aa-none">' + E(T('아직 대화가 없습니다')) + '</div>'; return; }
    const ago = UI().ago;
    R.chats.innerHTML = A.chats.map(function (s) {
      const on = !!(A.cur && A.cur.id === s.id), st = s.status || 'idle', dot = (BUSY[st] || st === 'error') ? st : '', title = chatTitle(s);
      return '<div role="listitem"><button type="button" class="ai365-aa-chat' + (on ? ' on' : '') + '" data-aa-chat="' + E(s.id) + '"' + (on ? ' aria-current="true"' : '') + ' title="' + E(title) + '">'
        + '<span class="dot ' + dot + '" aria-hidden="true"></span><span class="tt" data-i18n-skip>' + E(title) + '</span>'
        + (s.preview ? '<span class="ai365-aa-tag try">' + E(T('써 보기')) + '</span>' : '')
        + '<span class="tm" data-i18n-skip>' + E(ago(s.updated)) + '</span></button></div>';
    }).join('');
  }
  function upsertChat(s) {
    if (!s || !s.id) return;
    const row = lightOf(s), i = A.chats.map(function (c) { return c.id; }).indexOf(s.id);
    if (i >= 0) A.chats[i] = Object.assign({}, A.chats[i], row); else A.chats.unshift(row);
    paintChats();
  }

  /* ── 대화 / conversations ── */
  // fresh = 방금 openAgent 가 카드를 읽었다(다시 읽지 않는다) / fresh = openAgent has just read the card (no second read)
  function newChat(quiet, fresh) {
    if (!A.on) return;
    A.chatTok += 1;
    closeStream(); stopTick();
    if (A.cur && A.fq) A.fq.forget(true);
    resetTranscript();
    A.cur = null; A.curErr = ''; A.curLoading = false; A.creating = null; A.fsChk = '';
    A.side = false; if (A.root) A.root.classList.remove('side');
    saveLast(A.agentId, '');
    paintHead(); paintChats(); paintTranscript(); paintFoot();
    if (!fresh) refreshAgent();
    if (!quiet && R.input && !R.input.disabled) { try { R.input.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  // opts.fresh = 카드를 다시 읽지 않는다, opts.restore = 다시 들어와 연 대화(없어졌으면 조용히 새 대화로)
  // opts.fresh = no card re-read; opts.restore = reopened on re-entry (quietly a new chat when it is gone)
  function openChat(sid, opts) {
    opts = opts || {};
    if (!A.on || !sid) return;
    const tok = ++A.chatTok;
    closeStream(); stopTick();
    if (A.cur && A.fq) A.fq.forget(true);
    resetTranscript();
    A.cur = { id: sid, status: 'idle', folder: '' }; A.curLoading = true; A.curErr = ''; A.creating = null; A.fsChk = '';
    A.side = false; if (A.root) A.root.classList.remove('side');
    saveLast(A.agentId, sid);
    paintHead(); paintChats(); paintTranscript(); paintFoot();
    if (!opts.fresh) refreshAgent();
    api(sessUrl(sid) + qs()).then(function (d) {
      if (tok !== A.chatTok) return false;
      A.cur = Object.assign({}, d && d.session ? d.session : { id: sid });
      return loadEvents(sid, tok);
    }).then(function (ok) {
      if (ok === false || tok !== A.chatTok) return;
      A.curLoading = false;
      paintHead(); paintChats(); paintTranscript(); paintFoot();
      scrollBottom();
      connect();
      fsAttach();
      ensureTick();
      const ae = document.activeElement;
      if (R.input && !R.input.disabled && (!ae || ae === document.body)) { try { R.input.focus(); } catch (e) { /* 무시 / ignore */ } }
    }).catch(function (err) {
      if (tok !== A.chatTok) return;
      if (opts.restore && err && err.status === 404) { newChat(true, true); return; }   // 기억한 대화가 없어졌다 / the remembered chat is gone
      A.curLoading = false; A.curErr = (err && err.message) || T('대화를 불러오지 못했습니다');
      paintTranscript(); paintFoot();
    });
  }
  function loadEvents(sid, tok) {
    let pages = 0;
    function step() {
      return api(sessUrl(sid, '/events') + qs({ after: A.lastSeq, limit: EVENT_PAGE })).then(function (d) {
        if (tok !== A.chatTok) return false;
        const evs = (d && d.events) || [];
        evs.forEach(function (ev) { ingest(ev); });
        const last = (d && typeof d.last_seq === 'number') ? d.last_seq : A.lastSeq;
        if (evs.length >= EVENT_PAGE && A.lastSeq < last && ++pages < 40) return step();
        if (!evs.length && last > A.lastSeq) A.lastSeq = last;
        return true;
      });
    }
    return step();
  }
  // 새 대화는 첫 보내기 · 폴더 열기 때 만든다(써 보기면 preview) / a new conversation is created on the first send or folder open (preview for trials)
  function ensureSession() {
    if (A.cur && A.cur.id) return Promise.resolve(A.cur);
    if (A.creating) return A.creating;
    const id = A.agentId, tok = A.chatTok;
    const p = api(agentUrl(id, '/chats'), 'POST', withActing(A.preview ? { preview: true } : {})).then(function (d) {
      if (A.creating === p) A.creating = null;
      const s = d && d.session;
      if (!s || !s.id) throw new Error(T('대화를 만들지 못했습니다'));
      if (tok !== A.chatTok || A.agentId !== id || !A.on) { const e = new Error(''); e.stale = true; throw e; }
      A.cur = Object.assign({}, s);
      saveLast(id, s.id);
      upsertChat(s);
      paintHead();
      connect();
      return A.cur;
    }, function (err) {
      if (A.creating === p) A.creating = null;
      if (err && err.status === 409) { refreshAgent(); err.carded = true; }   // 그사이 내렸다 → 안내 띠(보내기에서 또 읽지 않게) / unpublished meanwhile → the band (send does not read again)
      throw err;
    });
    A.creating = p;
    return p;
  }
  function upsertCur(s) {
    if (!s || !A.cur || s.id !== A.cur.id) return;
    const fresh = typeof s.last_seq !== 'number' || s.last_seq >= A.lastSeq;
    const was = A.cur.status, next = Object.assign({}, A.cur, s);
    if (!fresh) next.status = A.cur.status;
    A.cur = next;
    upsertChat(A.cur);
    paintHead(); paintFoot();
    if (next.status !== was) onStatus(next.status, was);
  }

  /* ── 이벤트 → 턴 모델 / events → the turn model ──
     턴 = 턴을 여는 user 이벤트(스티어링 · 전달되지 않은 글 · 내장 명령은 열지 않는다)부터 다음 것까지. 도구 호출은 턴의 작업 과정 한 줄에,
     글 · 승인 · 오류 · 중단 구분선은 턴 본문에 이벤트 순서대로 / a turn runs from a turn-opening user event (steers, undelivered texts
     and built-in commands open none) to the next; tool calls go into the turn's work line, texts, approvals, errors and stop markers
     into its body in event order */
  function opensTurn(p) { return !(p.steer || p.dropped || (p.command && !p.expanded)); }
  function lastTurn() { return A.turns.length ? A.turns[A.turns.length - 1] : null; }
  function addTurn(ev, seq) {
    // 6차: 끝내기 전 확인 · 마지막 할 일 목록 · 답한 모델(요약의 models · fallback) / phase 6: checks, the last to-do list, the answering models (the summary's models and fallback)
    const t = { key: ev ? String(ev.seq) : 'x' + seq, ev: ev, tools: [], body: [], t0: ev ? ev.ts : '', t1: '', dur: null, checks: [], todo: null, models: null, fallback: false };
    A.turns.push(t); A.tmap[t.key] = t;
    return t;
  }
  function ingest(ev) {
    if (!ev || typeof ev.seq !== 'number' || ev.seq <= A.lastSeq) return null;
    A.lastSeq = ev.seq;
    A.events.push(ev);
    if (ev.ts) { A.lastTs = ev.ts; A.lastAt = Date.now(); }   // 걸린 시간 계산용 / for the elapsed time
    const p = ev.payload || {}, r = {};
    let t = lastTurn();
    const host = function () { if (!t) { t = addTurn(null, ev.seq); r.turn = t; } return t; };
    const body = function (it) { const tt = host(); tt.body.push(it); if (r.turn !== tt) r.add = { turn: tt, it: it }; };
    switch (ev.kind) {
      case 'user': {
        const text = String(p.text || '').trim(), parts = pieces(text), cand = parts.length > 1 ? [text].concat(parts) : [text];
        let hit = false;
        cand.forEach(function (x) { const i = A.steer.indexOf(x); if (i >= 0) { A.steer.splice(i, 1); hit = true; } });
        if (hit) r.pend = true;
        if (!hit && A.pend && !p.steer && !p.dropped) { A.pend = ''; r.pend = true; }
        if (opensTurn(p)) { t = addTurn(ev, ev.seq); r.turn = t; A.lastTurnSeq = ev.seq; }
        else body({ k: 'user', ev: ev });
        break;
      }
      case 'assistant':
        if (p.rid !== undefined && p.rid !== null) A.liveDone[String(p.rid)] = true;   // 이 라운드는 확정됐다 / this round is final
        body({ k: 'agent', ev: ev });
        break;
      case 'tool_call': case 'tool_result': {
        const id = String(p.call_id || ('s' + ev.seq)), isCall = ev.kind === 'tool_call';
        if (A.calls[id]) { if (isCall) A.calls[id].call = p; else A.calls[id].result = p; }
        else {
          const tt = host();
          A.calls[id] = { call: isCall ? p : { call_id: id, tool: p.tool, label: p.tool, args: {} }, result: isCall ? null : p, turn: tt.key };
          tt.tools.push(id);
        }
        r.proc = A.calls[id].turn;
        break;
      }
      case 'approval': {
        const aid = String(p.approval_id || ('s' + ev.seq)), had = A.approvals[aid];
        A.approvals[aid] = Object.assign({}, had || {}, p);   // 같은 id 의 새 이벤트 = 결정 / a newer event with the same id = the decision
        if ((A.approvals[aid].decision || 'pending') !== 'pending') delete A.deciding[aid];
        if (had) r.appr = aid; else body({ k: 'appr', id: aid });
        if (p.call_id && A.calls[p.call_id]) r.proc = A.calls[p.call_id].turn;
        break;
      }
      case 'status': {
        const st = p.state || 'idle';
        r.prev = A.cur ? A.cur.status || '' : '';
        if (A.cur) A.cur.status = st;
        if (st === 'stopped' || st === 'error') body({ k: 'mark', ev: ev });
        if (!BUSY[st] && A.steer.length) { A.steer = []; r.pend = true; }   // 남은 끼워 넣기는 서버가 새 턴으로 잇는다 / leftover steers become the server's next turn
        if (!BUSY[st] && t) { t.t1 = ev.ts || ''; r.proc = t.key; }
        r.status = st;
        break;
      }
      case 'summary':
        if (t) {
          if (p.duration_ms !== undefined && p.duration_ms !== null) t.dur = Number(p.duration_ms);
          if (Array.isArray(p.models)) { t.models = p.models; t.fallback = p.fallback === true; }   // 6차 E / phase 6 E
          r.proc = t.key;
        }
        break;
      case 'error': body({ k: 'err', ev: ev }); break;
      // 6차 D: 질문(같은 id 의 새 이벤트 = 답 · 닫힘) / phase 6 D: a question (a newer event with the same id = the answer or the close)
      case 'question': {
        const qid = String(p.question_id || ('s' + ev.seq)), had = A.questions[qid];
        A.questions[qid] = Object.assign({}, had || {}, p);
        if (UI() && UI().qDone && UI().qDone(A.questions[qid])) { delete A.asking[qid]; delete A.qErr[qid]; }
        if (had) r.ask = qid; else body({ k: 'ask', id: qid });
        r.line = true;
        break;
      }
      // 6차 C · M: 끝내기 전 확인 · 할 일 목록은 그 턴의 작업 과정(펼친 곳)에 / phase 6 C and M: checks and the to-do list go to the turn's work line (expanded part)
      case 'check': { const tt = host(); tt.checks.push(p); r.proc = tt.key; break; }
      case 'todo': { const tt = host(); tt.todo = p.items; r.proc = tt.key; break; }
      default: break;   // context · hook · compact · checkpoint · notify 는 그리지 않는다 / not drawn here
    }
    return r;
  }

  /* ── 그리기 / drawing ── */
  function nearBottom() { const s = R.scroll; return !s || s.scrollHeight - s.scrollTop - s.clientHeight < 80; }
  function scrollBottom() { const s = R.scroll; if (s) s.scrollTop = s.scrollHeight; }
  function introHtml() {
    const inf = info(), off = !canSend().ok || A.sending;
    return '<div class="ai365-aa-intro" data-aa-intro><div class="ic">' + svgAgent() + '</div>'
      + '<h2 data-i18n-skip>' + E(inf.name) + '</h2>'
      + (inf.description ? '<p data-i18n-skip>' + E(inf.description) + '</p>' : '')
      + (inf.preview ? '<span class="ai365-aa-tag try">' + E(T('써 보기')) + '</span>' : '')
      + (inf.buttons.length && !unavailable() ? '<div class="ai365-aa-btns" role="group" aria-label="' + E(T('자주 쓰는 요청')) + '">' + inf.buttons.map(function (b, i) { return chipHtml(b, i, off, false); }).join('') + '</div>' : '')
      + '</div>';
  }
  function svgAgent() {
    return '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
      + '<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 7V4"/><circle cx="12" cy="3.2" r="1"/><circle cx="9" cy="12.5" r="1.1" fill="currentColor" stroke="none"/>'
      + '<circle cx="15" cy="12.5" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16h5"/><path d="M2 12v3M22 12v3"/></svg>';
  }
  // 버튼 칩: 누르면 그 prompt 를 그대로 보낸다(prompt 는 상태에서 읽고 HTML 로 넣지 않는다, title 은 이스케이프한 글)
  // A button chip sends its prompt as is (read from the state, never inserted as HTML; the title is escaped text)
  function chipHtml(b, i, off, small) {
    return '<button type="button" class="ai365-aa-chip' + (small ? ' sm' : '') + '" data-aa-btn="' + i + '" title="' + E(b.prompt) + '"' + (off ? ' disabled' : '') + ' data-i18n-skip>' + E(b.label) + '</button>';
  }
  function paintTranscript() {
    if (!R.tx) return;
    R.status = null;
    if (A.agentErr) { R.tx.innerHTML = '<div class="ai365-aa-none bad" role="alert"><span data-i18n-skip>' + E(errT(A.agentErr)) + '</span> <button type="button" class="ai365-ag-btn sm" data-aa="reagent">' + E(T('다시 시도')) + '</button></div>'; return; }
    if (A.agentLoading || A.curLoading) { R.tx.innerHTML = '<div class="ai365-aa-load"><span class="ai365-ag-spin" aria-hidden="true"></span>' + E(T('불러오는 중…')) + '</div>'; return; }
    if (A.curErr) { R.tx.innerHTML = '<div class="ai365-aa-none bad" role="alert" data-i18n-skip>' + E(errT(A.curErr)) + '</div>'; return; }
    if (!A.turns.length && !A.pend && !A.live && !A.steer.length) { R.tx.innerHTML = introHtml(); return; }
    A.retryAt = retryTarget();
    R.tx.innerHTML = A.turns.map(turnHtml).join('') + pendHtml() + '<div class="ai365-ag-status" role="status" aria-live="polite" hidden></div>';
    R.status = R.tx.querySelector('.ai365-ag-status');
    if (A.live && A.live.text) livePaint();
    paintStatus();
  }
  function turnHtml(t) {
    return '<section class="ai365-aa-turn" data-aa-turn="' + E(t.key) + '">' + (t.ev ? userHtml(t.ev, t.ev.payload || {}) : '') + procHtml(t)
      + t.body.map(itemHtml).join('') + '</section>';
  }
  function turnEl(key) { return R.tx ? R.tx.querySelector('.ai365-aa-turn[data-aa-turn="' + cssq(key) + '"]') : null; }
  function userHtml(ev, p) {
    const text = String(p.text || '');
    if (p.retry_of !== undefined && p.retry_of !== null) {   // 다시 시도로 연 턴 = 작은 구분 줄(글은 title) / a turn opened by retry = a small divider (text in the title)
      return '<div class="ai365-ag-mark retry" data-seq="' + E(ev.seq) + '" title="' + E(text) + '" data-i18n-skip><span class="ln"></span>' + icon('retry') + '<span>' + E(T('다시 시도')) + '</span><span class="ln"></span></div>';
    }
    return '<div class="ai365-ag-msg user' + (p.steer ? ' steer' : '') + (p.dropped ? ' dropped' : '') + '" data-seq="' + E(ev.seq) + '" data-i18n-skip>'
      + (p.dropped ? '<span class="tg">' + E(T('전달되지 않음')) + '</span>' : (p.steer ? '<span class="tg">' + E(T('끼워 넣음')) + '</span>' : '')) + E(text)
      + (feat('attach_images') ? UI().thumbsHtml(p.images, 'user', 'data-aa-uimgs') : '') + '</div>';   // 6차 L2: 보낸 그림 / phase 6 L2: the images sent
  }
  // 6차 D: 질문 카드(agentic.js 의 공용 카드, 깃발 ask 가 없으면 빈 자리) / phase 6 D: the question card (agentic.js's shared card; an empty spot without the ask flag)
  function askCardHtml(qid) {
    const q = A.questions[qid];
    if (!q || !feat('ask')) return '<div class="ai365-ag-qcard" data-aa-question="' + E(qid) + '" hidden></div>';
    return UI().questionHtml(q, { busy: A.asking[qid] || '', err: A.qErr[qid] || '', draft: A.qDraft[qid] || '' }, 'data-aa-question');
  }
  function repaintAsk(qid) {
    const el = R.tx && R.tx.querySelector('[data-aa-question="' + cssq(qid) + '"]');
    if (!el) return;
    const a = document.activeElement, inp = a && el.contains(a) && a.matches && a.matches('[data-q-in]') ? a : null;
    const s = inp ? inp.selectionStart : null, e = inp ? inp.selectionEnd : null;
    el.outerHTML = askCardHtml(qid);
    if (!inp) return;
    const n = R.tx.querySelector('[data-aa-question="' + cssq(qid) + '"] [data-q-in]');
    if (n && !n.disabled) { try { n.focus(); n.setSelectionRange(s, e); } catch (x) { /* 무시 / ignore */ } }
  }
  function pendingQuestion() {
    if (!feat('ask')) return false;
    const u = UI();
    return Object.keys(A.questions).some(function (k) { return u.qPending(A.questions[k]); });
  }
  // 6차 마무리: 직접 입력을 받는 질문(allow_text, 없으면 받는다)이 기다리는 중인가(대화가 waiting 일 때만) / phase 6 wrap-up: does a
  // question taking free text wait (allow_text, absent = allowed; only while the chat is waiting)
  function textQuestion() {
    const u = UI();
    if (!feat('ask') || !u || !A.cur || A.cur.status !== 'waiting') return false;
    return Object.keys(A.questions).some(function (k) { const q = A.questions[k]; return u.qPending(q) && q.allow_text !== false; });
  }
  // 답 보내기: POST …/questions/{id}. 409 = 이미 답했거나 닫힘 → 안내 + 이벤트 다시 읽기(Agentic 셸과 같은 규칙)
  // Send an answer: POST …/questions/{id}; a 409 (answered or closed already) = a note plus an events re-read (the Agentic shell's rules)
  function answerQ(qid, choice, text) {
    const q = A.questions[qid];
    if (!A.cur || !A.cur.id || !q || !feat('ask') || A.asking[qid] || UI().qDone(q)) return;
    const sid = A.cur.id, body = {};
    if (choice !== null && choice !== undefined) body.choice = choice; else body.text = String(text || '').trim().slice(0, 300);
    if (body.text === '') return;
    A.asking[qid] = 'choice' in body ? 'c' + body.choice : 't';
    A.qErr[qid] = '';
    repaintAsk(qid);
    api(sessUrl(sid, '/questions/' + encodeURIComponent(qid)), 'POST', withActing(body)).then(function (d) {
      if (d && d.session) upsertCur(d.session);
      kick();
    }).catch(function (err) {
      if (!A.cur || A.cur.id !== sid) { say(err && err.message); return; }
      delete A.asking[qid];
      if (err && err.status === 409) { A.qErr[qid] = T('이미 답했거나 닫힌 질문입니다. 최신 상태를 불러왔습니다'); catchUp(); }
      else A.qErr[qid] = (err && err.message) || UI().text.SERVER_FAIL;
      repaintAsk(qid);
      kick();
    });
  }
  function catchUp() {
    if (!A.cur || !A.cur.id) return;
    const sid = A.cur.id, tok = A.chatTok;
    api(sessUrl(sid, '/events') + qs({ after: A.lastSeq, limit: EVENT_PAGE })).then(function (d) {
      if (tok !== A.chatTok || !A.cur || A.cur.id !== sid) return;
      ((d && d.events) || []).forEach(onLive);
    }).catch(noop);
  }
  function itemHtml(it) {
    const p = (it.ev && it.ev.payload) || {};
    switch (it.k) {
      case 'user': return userHtml(it.ev, p);
      // 6차 마무리: 서버가 모델 대신 낸 답(답 없이 멈춤)은 EN 으로, 되돌린 중간 답(bounced)도 여느 답처럼 / phase 6 wrap-up: the server's
      // stand-in answer (an answer-less stop) turns English; a bounced interim answer draws like any answer
      case 'agent': return '<div class="ai365-ag-msg agent" data-seq="' + E(it.ev.seq) + '" data-i18n-skip>' + md(ansT(p.text)) + '</div>';
      case 'appr': return apprHtml(it.id);
      case 'ask': return askCardHtml(it.id);   // 6차 D / phase 6 D
      case 'err': return '<div class="ai365-ag-err" role="alert" data-seq="' + E(it.ev.seq) + '">' + icon('alert') + '<span class="tx" data-i18n-skip>' + E(p.message ? srvT(p.message) : T('오류')) + '</span>' + retryBtnHtml(it.ev.seq) + '</div>';
      case 'mark': return '<div class="ai365-ag-mark ' + E(p.state || '') + '" data-seq="' + E(it.ev.seq) + '"><span class="ln"></span><span>' + E(T(p.state === 'error' ? '오류로 멈췄습니다' : '실행을 중단했습니다'))
        + (p.note ? ' · </span><span data-i18n-skip>' + E(noteT(p.note)) : '') + '</span>' + retryBtnHtml(it.ev.seq) + '<span class="ln"></span></div>';
      default: return '';
    }
  }
  function pendHtml() {
    return A.steer.map(function (t) { return '<div class="ai365-ag-msg pend steer" data-i18n-skip><span class="tg">' + E(T('전달 대기')) + '</span>' + E(t) + '</div>'; }).join('')
      + (A.pend ? '<div class="ai365-ag-msg pend" data-i18n-skip>' + E(A.pend)
        + (A.pendN ? '<span class="ai365-ag-ptag">' + icon('image') + E(fmtT('그림 {n}장', { n: A.pendN })) + '</span>' : '') + '</div>' : '');   // 6차 L2 / phase 6 L2
  }
  function paintPend() {
    if (!R.tx) return;
    if (!R.status) { paintTranscript(); return; }   // 처음 화면 → 트랜스크립트 / the intro becomes the transcript
    R.tx.querySelectorAll('.ai365-ag-msg.pend').forEach(function (el) { el.remove(); });
    if (A.pend || A.steer.length) R.status.insertAdjacentHTML('beforebegin', pendHtml());
    if (!A.turns.length && !A.pend && !A.steer.length && !A.live) paintTranscript();
  }
  function appendTurn(t) {
    if (!R.tx || !R.status) { paintTranscript(); return; }
    (R.tx.querySelector('.ai365-ag-msg.pend') || R.status).insertAdjacentHTML('beforebegin', turnHtml(t));
  }
  // 턴 본문 끝에(흘러나오는 답보다 앞에) / at the end of the turn body (before the live answer)
  function appendItem(add) {
    const el = turnEl(add.turn.key);
    if (!el) { paintTranscript(); return; }
    const live = el.querySelector(':scope > [data-aa-live]');
    if (live) live.insertAdjacentHTML('beforebegin', itemHtml(add.it)); else el.insertAdjacentHTML('beforeend', itemHtml(add.it));
  }
  function repaintAppr(aid) {
    const el = R.tx && R.tx.querySelector('[data-aa-appr="' + cssq(aid) + '"]');
    if (el && A.approvals[aid]) el.outerHTML = apprHtml(aid);
  }

  /* 작업 과정 한 줄 / the work line */
  function liveTurn(t) { return t === lastTurn() && isBusy(); }
  function toolState(c) {
    if (c.result) return c.result.ok === false ? 'fail' : 'ok';
    const wait = Object.keys(A.approvals).some(function (k) { const a = A.approvals[k]; return a.call_id === c.call.call_id && (a.decision || 'pending') === 'pending'; });
    if (wait) return 'wait';
    return isBusy() ? 'run' : 'stop';
  }
  // 그 호출의 승인이 거부됐나 / was this call's approval denied
  function denied(c) {
    const cid = c.call && c.call.call_id;
    return !!cid && Object.keys(A.approvals).some(function (k) { const a = A.approvals[k]; return a.call_id === cid && a.decision === 'deny'; });
  }
  // 성공한 호출만 '읽음 · 저장' 등으로 세고, 거부 · 실패 · 승인 대기는 따로 센다(실행 중 · 중단된 호출은 세지 않는다, L2)
  // Only successful calls count as read, saved and so on; denied, failed and awaiting approval are counted apart (running and stopped calls are not counted, L2)
  function procSummary(t) {
    const counts = {}, seen = {};
    let other = 0, failed = 0, no = 0, wait = 0;
    t.tools.forEach(function (id) {
      const c = A.calls[id];
      if (!c) return;
      if (UNCOUNTED[String((c.call && c.call.tool) || '')]) return;   // 6차: 할 일 갱신은 세지 않는다 / phase 6: to-do updates are not counted
      const st = toolState(c);
      if (st === 'wait') { wait += 1; return; }
      if (denied(c)) { no += 1; return; }
      if (st === 'fail') { failed += 1; return; }
      if (st !== 'ok') return;
      const call = c.call || {}, tool = String(call.tool || (c.result && c.result.tool) || ''), args = call.args || {};
      const kind = KINDS.filter(function (x) { return x.tools.indexOf(tool) >= 0; })[0];
      if (!kind) { other += 1; return; }
      const field = (kind.uniqOf && kind.uniqOf[tool]) || kind.uniq, u = field ? String(args[field] || '') : '';
      if (u) { const key = kind.k + '|' + u; if (seen[key]) return; seen[key] = true; }
      counts[kind.k] = (counts[kind.k] || 0) + 1;
    });
    const parts = KINDS.filter(function (x) { return counts[x.k]; }).map(function (x) { return fmtT(x.ko, { n: counts[x.k] }); });
    if (other) parts.push(fmtT('도구 {n}번', { n: other }));
    return { text: parts.join(' · '), failed: failed, denied: no, waiting: wait };
  }
  // 끝난 턴 = summary 의 duration_ms(없으면 서버 시각 차). 도는 턴 = 서버 시각으로 잰 '시작 → 마지막 이벤트' + 이 화면 시계로 잰 '마지막 이벤트 뒤'
  // (서버 · PC 시계가 어긋나도 엉뚱한 시간이 나오지 않게) / a finished turn = the summary's duration_ms (else the server-time span); a running
  // turn = 'start → last event' on the server clock plus 'since the last event' on this screen's clock (no odd values when the clocks disagree)
  function procDur(t) {
    if (t.dur !== null && t.dur !== undefined && isFinite(t.dur)) return fmtDur(t.dur);
    const a = msOf(t.t0);
    if (liveTurn(t)) {
      const b = msOf(A.lastTs), base = isFinite(a) && isFinite(b) ? Math.max(0, b - a) : 0;
      return fmtDur(base + Math.max(0, Date.now() - (A.lastAt || Date.now())));
    }
    const b = msOf(t.t1);
    return isFinite(a) && isFinite(b) ? fmtDur(Math.max(0, b - a)) : '';
  }
  function procState(t) {
    if (liveTurn(t)) return 'run';
    let st = 'ok';
    t.tools.forEach(function (id) { const c = A.calls[id]; if (!c) return; const s = toolState(c); if (s === 'wait') st = 'wait'; else if (s === 'fail' && st !== 'wait') st = 'fail'; else if (s === 'stop' && st === 'ok') st = 'stop'; });
    return st;
  }
  function procHtml(t) {
    if (!t.tools.length) return '<div class="ai365-aa-proc" data-aa-proc="' + E(t.key) + '" hidden></div>';
    const open = !!A.procOpen[t.key], st = procState(t), sum = procSummary(t), dur = procDur(t), lid = 'ai365AaProc' + E(t.key.replace(/[^A-Za-z0-9_-]/g, ''));
    const extra = [];   // [클래스, 글] / [class, text]
    if (sum.denied) extra.push(['bad', fmtT('거부 {n}', { n: sum.denied })]);
    if (sum.failed) extra.push(['bad', fmtT('실패 {n}', { n: sum.failed })]);
    if (sum.waiting) extra.push(['wt', fmtT('승인 대기 {n}', { n: sum.waiting })]);
    const label = T('작업 과정') + ': ' + [sum.text].concat(extra.map(function (x) { return x[1]; })).concat([dur]).filter(Boolean).join(' · ');
    // 목록은 펼쳤을 때만 있으므로 aria-controls 도 그때만(없는 id 를 가리키지 않게, L8) / the list exists only when open, so aria-controls too (never a missing id, L8)
    return '<div class="ai365-aa-proc' + (open ? ' open' : '') + '" data-aa-proc="' + E(t.key) + '" data-state="' + st + '">'
      + '<button type="button" class="ai365-aa-proch" data-aa-proct="' + E(t.key) + '" aria-expanded="' + (open ? 'true' : 'false') + '"' + (open ? ' aria-controls="' + lid + '"' : '') + ' aria-label="' + E(label) + '">'
      + (st === 'run' ? '<span class="ai365-ag-spin sm" aria-hidden="true"></span>' : '<span class="st ' + st + '" aria-hidden="true"></span>')
      + (sum.text ? '<span class="tx" data-i18n-skip>' + E(sum.text) + '</span>' : '')
      + extra.map(function (x) { return '<span class="' + x[0] + '" data-i18n-skip>' + E(x[1]) + '</span>'; }).join('')
      + '<span class="du" data-aa-du data-i18n-skip>' + E(dur) + '</span><span class="cv">' + icon('chevR') + '</span></button>'
      + (open ? '<ul class="ai365-aa-procl" id="' + lid + '">' + procTodoHtml(t) + t.tools.filter(function (id) { return !procHidden(id); }).map(procRow).join('') + procNotesHtml(t) + '</ul>' : '')
      + '</div>';
  }
  // 6차 M: 펼친 곳 맨 위의 할 일 목록(그 턴의 마지막 todo) / phase 6 M: the to-do list at the top of the expanded part (the turn's last todo)
  function procTodoHtml(t) {
    const u = UI();
    if (!feat('todo') || !t.todo) return '';
    const items = u.todoItems(t.todo);
    if (!items.length) return '';
    const n = u.todoCount(items);
    return '<li class="ai365-aa-ptodo" data-aa-todo><div class="hd">' + icon('plan') + '<span>' + E(T('할 일 목록')) + '</span><span class="n" data-i18n-skip>' + n.done + ' / ' + n.total + '</span></div>'
      + u.todoListHtml(items) + '</li>';
  }
  // 할 일 갱신 줄은 목록이 대신 보여 준다(깃발 todo 가 있을 때) / to-do update rows are shown by the list instead (with the todo flag)
  function procHidden(id) { const c = A.calls[id]; return !!(c && c.call && c.call.tool === 'todo_write' && feat('todo')); }
  // 6차 C · E: 끝내기 전 확인 줄 · 답한 모델(fallback 이면 '다음 모델로 넘어감') / phase 6 C and E: the check rows and the answering model ('fell back' after a fallback)
  function procNotesHtml(t) {
    const u = UI();
    let h = '';
    if (feat('checks')) h += t.checks.map(function (p) { return '<li class="ai365-aa-pnote" data-aa-check>' + u.checkLineHtml(p, null, 'data-aa-chk') + '</li>'; }).join('');
    const mi = u && typeof u.modelInfo === 'function' ? u.modelInfo(t.models, t.fallback) : null;
    if (mi) {
      h += '<li class="ai365-aa-pnote' + (mi.fallback ? ' fb' : '') + '" data-aa-model title="' + E(mi.tip) + '"><span class="ic">' + icon('agent') + '</span>'
        + '<span class="tx" data-i18n-skip>' + E(T('답한 모델') + ': ' + mi.text + (mi.fallback ? ' (' + T('다음 모델로 넘어감') + ')' : '')) + '</span></li>';
    }
    return h;
  }
  function procRow(id) {
    const c = A.calls[id];
    if (!c) return '';
    const call = c.call || {}, r = c.result, st = toolState(c), grp = call.group || GROUP_OF[call.tool] || '', u = UI();
    // 6차 L · N: ref_view · view_file = '그림으로 봄 · n쪽' + 썸네일, save_pdf = 'PDF 로 저장 · n쪽' / phase 6 L and N: viewed-as-images plus thumbnails, saved-as-PDF
    const view = r && r.ok !== false && feat('view') && (call.tool === 'ref_view' || call.tool === 'view_file');
    let sm = r && r.ok === false ? srvT(r.summary) : ((r && r.summary) || '');   // 6차 마무리: 실패 요약의 서버 글은 EN 으로 / phase 6 wrap-up: server text in a failed summary turns English
    if (view) sm = u.viewSummary(r);
    else if (r && r.ok !== false && call.tool === 'save_pdf' && feat('pdf')) sm = u.pdfSummary(r) || sm;
    const thumbs = view ? u.thumbsHtml(r.images, 'tool', 'data-aa-thumbs') : '';
    return '<li class="ai365-aa-prow' + (thumbs ? ' has-thumbs' : '') + '" data-call="' + E(id) + '" data-tool="' + E(call.tool || '') + '"><span class="ic">' + icon(GROUP_ICON[grp] || 'tool') + '</span>'
      + '<span class="lb" data-i18n-skip>' + E(call.label || call.tool || '') + '</span>'
      + '<span class="sm" data-i18n-skip>' + E(sm) + '</span>'
      + '<span class="st ' + st + '" title="' + E(T(TOOL_STATE[st])) + '"></span>'
      + (r && r.duration_ms !== undefined && r.duration_ms !== null ? '<span class="du" data-i18n-skip>' + E(fmtDur(r.duration_ms)) + '</span>' : '') + thumbs + '</li>';
  }
  // 그 턴의 한 줄만 다시(펼침 상태 · 초점 유지) / repaint that turn's line only (open state and focus kept)
  function repaintProc(key) {
    const t = A.tmap[key], el = R.tx && R.tx.querySelector('[data-aa-proc="' + cssq(key) + '"]');
    if (!t || !el) return;
    const had = document.activeElement && el.contains(document.activeElement);
    el.outerHTML = procHtml(t);
    if (had) { const b = R.tx.querySelector('[data-aa-proct="' + cssq(key) + '"]'); if (b) { try { b.focus(); } catch (e) { /* 무시 / ignore */ } } }
  }
  // 실행 중인 턴의 걸린 시간만 1초마다 / the running turn's elapsed time, once a second
  function ensureTick() {
    const need = A.on && isBusy() && !!lastTurn();
    if (need && !A.tick) A.tick = setInterval(tickDur, TICK_MS);
    else if (!need) stopTick();
  }
  function stopTick() { if (A.tick) { clearInterval(A.tick); A.tick = null; } }
  function tickDur() {
    const t = lastTurn();
    if (!t || !R.tx || !isBusy()) { stopTick(); return; }
    const el = R.tx.querySelector('[data-aa-proc="' + cssq(t.key) + '"] [data-aa-du]');
    if (el) el.textContent = procDur(t);
  }

  /* 승인 카드(늘 펼침) / approval cards (always open) */
  // 덮어쓰기 = 원래 있던 파일을 고침(work_get 은 가져올 곳 args.to, X5) · fetch_url = 처음 보는 주소(전체 주소를 글로, 링크 아님, X3) ·
  // 이진 파일 = 미리보기 대신 안내 한 줄(X5) / overwrite = an existing file changes (work_get shows its destination args.to, X5);
  // fetch_url = a first-seen address (the full URL as text, not a link, X3); binary files = one note instead of a preview (X5)
  function apprHtml(aid) {
    const a = A.approvals[aid] || {}, args = a.args || {}, dec = a.decision || 'pending', pend = dec === 'pending';
    const budget = a.reason === 'budget' || a.tool === 'continue', ow = a.reason === 'overwrite', fu = a.reason === 'fetch_url', busy = A.deciding[aid] || '';
    const fixed = budget || ow || fu;   // 제목이 이 화면의 고정 문구(번역 대상) / the title is this view's fixed wording (translated)
    const title = budget ? T('계속할까요?') : (ow ? T('원래 있던 파일을 고칩니다') : (fu ? T('처음 보는 주소에 접속하려 합니다') : String(a.label || a.tool || T('승인이 필요합니다'))));
    const reason = ow || fu ? '' : T(REASON[a.reason] || '승인이 필요합니다');
    const target = budget ? '' : (ow ? String((a.tool === 'work_get' ? args.to || args.path : args.path) || '') : (fu ? String(args.url || '') : UI().argsSummary(args)));
    const binary = a.binary === true || !!(a.preview && a.preview.binary === true);
    let h = '<div class="ai365-ag-approval' + (pend ? '' : ' done') + '" data-aa-appr="' + E(aid) + '" data-dec="' + E(dec) + '" data-reason="' + E(a.reason || '') + '" role="group" aria-label="' + E(title) + '">'
      + '<div class="hd"><span class="ic">' + icon(budget ? 'clock' : (fu ? 'web' : 'shield')) + '</span><b' + (fixed ? '' : ' data-i18n-skip') + ' title="' + E(title) + '">' + E(title) + '</b></div>'
      + (reason ? '<div class="rs">' + E(reason) + '</div>' : '')
      + (target ? '<div class="ar" data-i18n-skip' + (fu ? ' data-aa-url' : '') + '>' + E(target) + '</div>' : '')
      + (binary ? '<div class="rs" data-aa-binary>' + E(T('미리보기를 만들 수 없는 파일입니다')) + '</div>'
        : UI().previewBlock(a.preview, pend, !!A.pvOpen[aid], 'data-aa-preview', 'data-aa-pv="' + E(aid) + '"'));
    if (pend) {
      const b = function (d, label, cls) {
        return '<button type="button" class="ai365-ag-btn' + (cls ? ' ' + cls : '') + '" data-aa-dec="' + d + '"' + (busy ? ' disabled' : '') + '>'
          + (busy === d ? '<span class="ai365-ag-spin sm" aria-hidden="true"></span>' : '') + E(T(label)) + '</button>';
      };
      h += '<div class="acts">' + b('allow', budget ? '계속' : '허용', 'pri') + b('deny', budget ? '멈추기' : '거부') + '</div>';
    } else {
      const label = budget ? (dec === 'deny' ? '멈춤' : '계속함') : (dec === 'deny' ? '거부함' : '허용함');
      h += '<div class="res ' + E(dec) + '">' + icon(dec === 'deny' ? 'x' : 'check') + '<span>' + E(T(label)) + '</span>'
        + (a.decided_at ? '<span class="at" data-i18n-skip>' + E(hm(a.decided_at)) + '</span>' : '') + '</div>';
    }
    return h + '</div>';
  }

  /* 다시 시도(Agentic 4차 C 와 같은 규칙) / retry (the rules of Agentic phase 4 C) */
  function turnAnswered(seq) {
    const after = A.events.filter(function (ev) { return ev.seq > seq; });
    let last = -1;
    for (let i = 0; i < after.length; i++) {
      const p = after[i].payload || {};
      if (after[i].kind === 'summary' && !p.task_id) return true;
      if (after[i].kind === 'assistant' && !p.task_id && !p.command) last = i;
    }
    if (last < 0) return false;
    for (let j = last + 1; j < after.length; j++) if (after[j].kind === 'tool_call' && !('task_id' in (after[j].payload || {}))) return false;
    return true;
  }
  function retryTarget() {
    if (!A.cur || !A.cur.id || !A.lastTurnSeq || isBusy() || A.curLoading || A.curErr || turnAnswered(A.lastTurnSeq)) return 0;
    let err = 0, mark = 0;
    A.turns.forEach(function (t) {
      t.body.forEach(function (it) {
        const ev = it.ev, p = (ev && ev.payload) || {};
        if (!ev || ev.seq <= A.lastTurnSeq || p.retryable !== true || A.retryGone[ev.seq]) return;
        if (it.k === 'err') err = ev.seq; else if (it.k === 'mark') mark = ev.seq;
      });
    });
    return err || mark;
  }
  function retryBtnHtml(seq) {
    if (!seq || seq !== A.retryAt) return '';
    return '<button type="button" class="ai365-ag-btn sm" data-aa="retry" aria-label="' + E(T('마지막 요청 다시 시도')) + '"' + (A.retrying ? ' disabled' : '') + '>' + icon('retry') + '<span>' + E(T('다시 시도')) + '</span></button>';
  }
  function markerEl(seq) { return R.tx ? R.tx.querySelector('.ai365-ag-err[data-seq="' + cssq(seq) + '"], .ai365-ag-mark[data-seq="' + cssq(seq) + '"]') : null; }
  function placeRetry(seq) {   // 줄은 다시 그리지 않고 버튼만 넣고 뺀다 / only the button goes in or out, the line is never redrawn
    const el = markerEl(seq);
    if (!el) return;
    const old = el.querySelector(':scope > [data-aa="retry"]');
    if (seq !== A.retryAt) { if (old) old.remove(); return; }
    if (old) { old.disabled = A.retrying; return; }
    const tail = el.classList.contains('ai365-ag-mark') ? el.querySelector(':scope > .ln:last-child') : null;
    if (tail) tail.insertAdjacentHTML('beforebegin', retryBtnHtml(seq)); else el.insertAdjacentHTML('beforeend', retryBtnHtml(seq));
  }
  function syncRetry() {
    if (!R.tx) return;
    const want = retryTarget(), had = A.retryAt;
    if (want === had) return;
    A.retryAt = want;
    if (had) placeRetry(had);
    if (want) placeRetry(want);
  }
  function retryTurn(btn) {
    if (!A.cur || !A.cur.id || A.retrying || isBusy()) return;
    const sid = A.cur.id, at = A.retryAt;
    A.retrying = true;
    if (btn) btn.disabled = true;
    api(sessUrl(sid, '/retry'), 'POST', withActing()).then(function (d) {
      if (!A.cur || A.cur.id !== sid) return;
      A.retrying = false;
      if (d && d.session) upsertCur(d.session);
      if (at && at === A.retryAt) placeRetry(at);
      kick();
    }).catch(function (err) {
      if (A.cur && A.cur.id === sid) {
        A.retrying = false;
        if (err && err.status === 422 && at) A.retryGone[at] = true;   // 다시 시도할 것이 없다 / nothing to retry
        const had = A.retryAt;
        syncRetry();
        if (had && had === A.retryAt) placeRetry(had);
      }
      say(err && err.message);
    });
  }

  /* 상태 줄 · 입력줄 · 칩 · 폴더 줄 / the status line, composer, chips and folder row */
  function paintStatus() {
    if (!R.status) return;
    const st = A.cur && A.cur.status, re = A.reFails >= 2 && !A.curLoading && !A.curErr;
    if (A.gone && A.cur && A.gone === A.cur.id) {
      R.status.hidden = false; R.status.className = 'ai365-ag-status reconn gone';
      R.status.innerHTML = icon('alert') + '<span class="ai365-ag-reconn" data-aa="reconn">' + E(T('이 대화는 지워졌습니다')) + '</span>';
      return;
    }
    const reH = re ? '<span class="ai365-ag-reconn" data-aa="reconn">' + E(T('연결이 끊겨 다시 연결하는 중…')) + '</span>' : '';
    if (!BUSY[st]) {
      if (!re) { R.status.hidden = true; R.status.className = 'ai365-ag-status'; R.status.innerHTML = ''; return; }
      R.status.hidden = false; R.status.className = 'ai365-ag-status reconn';
      R.status.innerHTML = '<span class="ai365-ag-spin" aria-hidden="true"></span>' + reH;
      return;
    }
    const waiting = st === 'waiting';
    const budget = waiting && Object.keys(A.approvals).some(function (k) { const a = A.approvals[k]; return (a.decision || 'pending') === 'pending' && (a.reason === 'budget' || a.tool === 'continue'); });
    R.status.hidden = false;
    R.status.className = 'ai365-ag-status ' + st;
    // 6차 D: 질문이 기다리면 '답을 기다리는 중' / phase 6 D: 'waiting for your answer' while a question waits
    R.status.innerHTML = '<span class="ai365-ag-spin" aria-hidden="true"></span><span class="tx">' + E(T(waiting ? (budget ? '계속할지 기다리는 중' : (pendingQuestion() ? '답을 기다리는 중' : '승인을 기다리는 중')) : '작업 중…')) + '</span>' + reH;
  }
  // 보낼 수 있나(+ 막힌 이유) / can it send (and why not)
  function canSend() {
    if (!A.agent || A.agentLoading || A.agentErr || A.curLoading || A.curErr) return { ok: false, why: '' };
    if (A.gone && A.cur && A.gone === A.cur.id) return { ok: false, why: '' };
    if (unavailable()) return { ok: false, why: '이 에이전트는 지금 쓸 수 없습니다' };
    if (info().folder === 'required' && !curFolder()) return { ok: false, why: '폴더를 먼저 열어 주세요' };
    return { ok: true, why: '' };
  }
  function autosize() { const t = R.input; if (!t) return; t.style.height = 'auto'; t.style.height = Math.min(200, t.scrollHeight) + 'px'; }
  function paintFoot() { paintBand(); paintComposer(); paintChips(); paintFolder(); paintImgs(); }
  // 쓸 수 없는 에이전트: 입력줄 위 안내 띠 + [새 대화] 끔(입력줄 안내 글만으로는 잘 안 보인다, L1)
  // An unusable agent: a band above the composer and [New conversation] off (the placeholder alone is easy to miss, L1)
  function paintBand() {
    const off = unavailable();
    if (R.newBtn) R.newBtn.disabled = off;
    if (!R.band) return;
    if (!off) { R.band.hidden = true; R.band.innerHTML = ''; return; }
    const mine = !!(A.agent && A.agent.mine === true);
    R.band.innerHTML = '<span class="ic">' + icon('alert') + '</span><span class="tx"><b>' + E(T('이 에이전트는 지금 쓸 수 없습니다')) + '</b>'
      + '<span class="sub">' + E(T(mine ? '관리에서 다시 올리면 새 대화를 시작할 수 있습니다.' : '지난 대화는 읽을 수 있습니다.')) + '</span></span>';
    R.band.hidden = false;
  }
  function paintComposer() {
    if (!R.input) return;
    const can = canSend(), busy = isBusy(), imgs = feat('attach_images') && A.tray ? A.tray.count() : 0;
    R.input.disabled = !can.ok;
    // 쓸 수 없는 에이전트는 위의 안내 띠가 말하므로 입력칸은 비워 둔다(같은 글 두 번 없이) / for an unusable agent the band above speaks, so the field stays blank (no repeat)
    // 6차 L2: 그림만 붙어 있으면 함께 보낼 글을 적으라고 한다 / phase 6 L2: with images but no text, ask for the text to go with them
    // 6차 마무리: 직접 입력을 받는 질문이 기다리면 입력줄의 글이 그 답이다(그림이 붙으면 서버는 끼워 넣기로 받는다) / phase 6 wrap-up: while a
    // free-text question waits, the composer's text is its answer (with images the server steers instead)
    R.input.placeholder = busy ? T(!imgs && textQuestion() ? '질문에 답을 입력하세요' : '실행 중에도 보낼 수 있습니다. 다음 단계 사이에 끼워 넣습니다')
      : (unavailable() ? '' : T(can.why || (imgs ? '그림과 함께 보낼 내용을 적어 주세요' : '에이전트에게 요청할 내용을 적어 주세요')));
    if (R.attach) {   // 6차 L2: [+] / phase 6 L2: [+]
      R.attach.hidden = !feat('attach_images');
      R.attach.disabled = !can.ok;
      R.attach.title = T('그림 붙이기'); R.attach.setAttribute('aria-label', T('그림 붙이기'));
    }
    R.send.hidden = busy; R.stop.hidden = !busy;
    R.send.disabled = !can.ok || A.sending || !R.input.value.trim();
    R.stop.disabled = A.stopping;
    R.send.title = T('보내기'); R.send.setAttribute('aria-label', T('보내기'));
    R.stop.title = T('중단'); R.stop.setAttribute('aria-label', T('중단'));
  }
  // 대화가 시작되면 버튼 칩은 입력줄 위 작은 줄로(실행 중엔 쓸 수 없다) / once a conversation starts the chips move above the composer (unusable while running)
  function paintChips() {
    if (!R.chips) return;
    const inf = info(), started = A.turns.length > 0 || !!A.pend;
    // 쓸 수 없는 에이전트는 읽기만이라 칩을 두지 않는다 / an unusable agent is read-only, so no chips
    if (!started || !inf.buttons.length || !A.agent || unavailable()) { R.chips.hidden = true; R.chips.innerHTML = ''; return; }
    const off = !canSend().ok || isBusy() || A.sending;
    R.chips.hidden = false;
    R.chips.innerHTML = inf.buttons.map(function (b, i) { return chipHtml(b, i, off, true); }).join('');
  }
  function syncIntroChips() {   // 처음 화면의 칩만 켜고 끈다 / enable or disable the intro chips only
    if (!R.tx) return;
    const off = !canSend().ok || A.sending;
    R.tx.querySelectorAll('[data-aa-intro] [data-aa-btn]').forEach(function (b) { b.disabled = off; });
  }

  /* ── 내 폴더(static/agentic.js 의 내 컴퓨터 폴더 실행을 쓴다) / my folder (using static/agentic.js's browser-folder execution) ── */
  function fqReady(sid) { const f = A.fs[sid]; return (A.cur && A.cur.id === sid && f && f.handle && f.perm === 'granted') ? f.handle : null; }
  function fsRecheck(sid) {
    const f = A.fs[sid], fsx = FS();
    if (!f || !f.handle || !fsx) return;
    fsx.perm(f.handle, false).then(function (perm) {
      const g = A.fs[sid];
      if (!g || g.handle !== f.handle || g.perm === perm) return;
      g.perm = perm;
      if (A.cur && A.cur.id === sid) fsChanged();
    });
  }
  // 대화를 열 때: 그 대화 id 의 핸들(IndexedDB)을 찾고 권한을 창 없이 묻는다 / on open: find this conversation's handle (IndexedDB) and query the permission without a prompt
  function fsAttach() {
    const c = A.cur, fsx = FS();
    if (!c || !c.id || !c.folder || !fsx) { A.fsChk = ''; paintFolder(); return; }
    const sid = c.id, tok = A.chatTok;
    A.fsChk = sid;
    paintFolder();
    fsx.find(sid).then(function (h) {
      if (tok !== A.chatTok) return null;
      if (!h) { delete A.fs[sid]; return null; }
      const old = A.fs[sid];
      A.fs[sid] = { handle: h, name: String(h.name || ''), perm: old && old.handle === h ? old.perm : '' };
      return fsx.perm(h, false).then(function (perm) { const f = A.fs[sid]; if (f && f.handle === h) f.perm = perm; });
    }).catch(noop).then(function () {
      if (tok !== A.chatTok) return;
      if (A.fsChk === sid) A.fsChk = '';
      fsChanged();
    });
  }
  function fsChanged() {
    paintFolder(); paintComposer(); paintChips(); syncIntroChips();
    if (A.cur && A.cur.id && A.fq && fqReady(A.cur.id)) { A.fq.pump(A.cur.id); fqSync(); }
  }
  function fqSync() {
    const c = A.cur;
    if (!A.on || !c || !c.id || !c.folder || !A.fq) return;
    const tok = A.chatTok;
    A.fq.sync(c.id, function () { return tok !== A.chatTok; });
  }
  function onToolRequest(p) {
    if (!p || !p.request_id || !A.cur || !A.cur.id || !A.fq) return;
    if (!p.done && p.session_id && String(p.session_id) !== A.cur.id) return;
    A.fq.take(p.done ? A.cur.id : (curFolder() ? A.cur.id : ''), p);
  }
  // 폴더 줄 상태: off(지원 안 함) · open · need(꼭 필요) · check · nohandle · prompt · denied · ready / the folder row state
  function folderState() {
    const inf = info(), fsx = FS(), name = curFolder(), sid = A.cur && A.cur.id;
    if (!A.agent || inf.folder === 'none') return null;
    if (unavailable() && !isBusy()) return null;   // 읽기만 하는 대화엔 폴더 줄이 필요 없다(도는 중이면 둔다) / a read-only chat needs no folder row (kept while it runs)
    if (!fsx || !fsx.supported()) return { st: 'off', text: T(fsx ? fsx.text.NO : '이 브라우저 · 주소에서는 내 컴퓨터 폴더 열기를 쓸 수 없습니다(Edge · Chrome 의 https 또는 localhost 에서만)') };
    if (!name) return inf.folder === 'required' ? { st: 'need', text: T('폴더를 먼저 열어 주세요'), btn: '폴더 열기', act: 'folder' }
      : { st: 'open', text: T('내 폴더를 열면 에이전트가 그 안의 파일을 읽고 씁니다'), btn: '폴더 열기', act: 'folder' };
    if (A.fsChk === sid) return { st: 'check', text: name };
    const f = A.fs[sid];
    if (!f || !f.handle) return { st: 'nohandle', text: fmtT(BAR_NOHANDLE, { name: name }), btn: fsx.text.bar.nohandle[1], act: 'folder' };
    if (f.perm !== 'granted') { const k = f.perm === 'denied' ? 'denied' : 'prompt'; return { st: k, text: fmtT(fsx.text.bar[k][0], { name: name }), btn: fsx.text.bar[k][1], act: 'grant' }; }
    return { st: 'ready', text: name, btn: '바꾸기', act: 'folder-change' };
  }
  // 같은 상태면 글 · 버튼만 제자리에서(눌린 버튼을 떼지 않게) / the same state updates the text and button in place (never detaching a pressed button)
  function paintFolder() {
    if (!R.fold) return;
    const s = folderState();
    if (!s) { R.fold.hidden = true; R.fold.removeAttribute('data-state'); R.fold.innerHTML = ''; return; }
    const fsx = FS(), sid = A.cur && A.cur.id, n = sid && A.fq ? A.fq.waiting(sid) : 0;
    const key = s.st + '|' + (s.act || '');
    if (R.fold.getAttribute('data-state') !== s.st || R.fold.getAttribute('data-key') !== key || !R.fold.querySelector('.tx')) {
      R.fold.setAttribute('data-state', s.st);
      R.fold.setAttribute('data-key', key);
      R.fold.innerHTML = '<span class="ic">' + icon(s.st === 'ready' ? 'folder' : 'laptop') + '</span><span class="lb">' + E(T('내 폴더')) + '</span>'
        + '<span class="tx" data-i18n-skip></span>'
        // 꼭 해야 할 때만 Primary(꼭 필요 · 다시 열기 · 허용), 열 수 있음 · 바꾸기는 Secondary / Primary only when needed (required, reopen, allow); optional and change are Secondary
        + (s.act ? '<button type="button" class="ai365-ag-btn sm' + (s.st === 'ready' || s.st === 'open' ? '' : ' pri') + '" data-aa="' + s.act + '"></button>' : '')
        + (s.st === 'ready' ? '<span class="hint">' + E(T('새 파일은 바로 저장하고, 원래 있던 파일을 고칠 때만 먼저 묻습니다')) + '</span>' : '');
    }
    R.fold.querySelector('.tx').textContent = s.text + (n && fsx ? ' · ' + fmtT(fsx.text.WAIT, { n: n }) : '');
    const b = R.fold.querySelector('button');
    // 실행 중엔 바꾸기 · 처음 열기를 막는다(다시 열기는 된다, M1) / during a run change and a first open are off (reopening works, M1)
    if (b) { b.textContent = T(s.btn); b.disabled = A.fsBusy || (isBusy() && (s.act === 'folder-change' || s.st === 'open')); }
    R.fold.hidden = false;
  }
  // 폴더 열기 · 다시 열기 · 바꾸기: 사용자 제스처(이 클릭) 안에서 선택 창 → (새 대화면 만들고) PATCH browser_folder → 핸들 보관.
  // 이 대화의 폴더와 이름이 같으면 서버에 묻지 않고 핸들만 잇는다(Agentic fsRelink 처럼, 실행 중에도, M1). 이름이 다르면 실행 중엔
  // 바꿀 수 없고(서버 409), 다시 열기라면 연결할지 먼저 묻는다
  // Open, reopen or change the folder: the picker inside this click, then (creating a new conversation if needed) PATCH browser_folder
  // and keep the handle. The same name as this conversation's folder just relinks the handle without asking the server (like
  // Agentic's fsRelink, also while running, M1); a different name cannot change during a run (the server's 409), and a reopen asks first
  function folderPick(change) {
    const fsx = FS();
    if (!fsx || !fsx.supported() || A.fsBusy) return;
    const reopen = !change && !!curFolder();
    A.fsBusy = true;
    const picked = fsx.pick();   // 제스처 안 / inside the gesture
    paintFolder();
    picked.then(function (h) {
      A.fsBusy = false;
      if (!h) { paintFolder(); return null; }   // 취소 / cancelled
      const old = curFolder(), name = String(h.name || '');
      if (old && name === old && A.cur && A.cur.id) { relinkFolder(h); return null; }
      if (isBusy()) { paintFolder(); say(T('실행이 끝난 뒤 바꿀 수 있습니다')); return null; }
      if (reopen && old && !window.confirm(fmtT(RELINK, { folder: old, name: name }))) { paintFolder(); return null; }
      return attachFolder(h);
    }, function () { A.fsBusy = false; paintFolder(); say(T(fsx.text.PICK_ERR)); });
  }
  // 같은 이름의 폴더: 이 대화의 핸들만 바꿔 저장하고 권한을 본다(서버는 그대로) / the same name: only this conversation's handle is replaced and stored (the server is untouched)
  function relinkFolder(h) {
    const fsx = FS(), sid = A.cur.id, name = String(h.name || '');
    A.fs[sid] = { handle: h, name: name, perm: '' };
    fsx.save(sid, name, h);
    fsx.perm(h, false).then(function (perm) {
      const f = A.fs[sid];
      if (f && f.handle === h) f.perm = perm;
      if (A.cur && A.cur.id === sid) fsChanged(); else paintFolder();
    });
  }
  function attachFolder(h) {
    const fsx = FS(), name = String(h.name || '');
    A.fsBusy = true;
    paintFolder();
    return ensureSession().then(function (s) {
      return api(sessUrl(s.id), 'PATCH', withActing({ browser_folder: name })).then(function (d) { return { s: s, d: d }; });
    }).then(function (x) {
      A.fsBusy = false;
      if (!A.cur || A.cur.id !== x.s.id) return null;
      if (x.d && x.d.session) upsertCur(x.d.session);
      if (!A.cur.folder) A.cur.folder = name;
      A.fs[x.s.id] = { handle: h, name: name, perm: '' };
      fsx.save(x.s.id, name, h);
      return fsx.perm(h, false).then(function (perm) { const f = A.fs[x.s.id]; if (f && f.handle === h) f.perm = perm; fsChanged(); });
    }).catch(function (err) {
      A.fsBusy = false;
      paintFolder();
      if (!(err && err.stale)) say(err && err.message);
    });
  }
  function folderGrant() {
    const c = A.cur, fsx = FS(), f = c && A.fs[c.id];
    if (!f || !f.handle || A.fsBusy || !fsx) return;
    const sid = c.id, h = f.handle;
    A.fsBusy = true;
    const asked = fsx.perm(h, true);   // 제스처 안 / inside the gesture
    paintFolder();
    asked.then(function (perm) {
      A.fsBusy = false;
      const g = A.fs[sid];
      if (g && g.handle === h) g.perm = perm;
      if (A.cur && A.cur.id === sid) fsChanged(); else paintFolder();
    });
  }

  /* ── 보내기 · 중단 · 승인 / send, stop and approvals ── */
  function userSince(text, seq) {
    for (let i = A.events.length - 1; i >= 0 && A.events[i].seq > seq; i--) {
      const ev = A.events[i];
      if (ev.kind !== 'user') continue;
      const t = String((ev.payload || {}).text || '').trim();
      if (t === text || pieces(t).indexOf(text) >= 0) return true;
    }
    return false;
  }
  function send(text, fromInput) {
    // 6차 L2: 그림을 읽는 중이면 다 읽은 뒤에(방금 붙인 그림이 빠지지 않게) / phase 6 L2: while images are being read, send once they are
    if (fromInput && A.tray && A.tray.adding()) { A.tray.ready().then(function () { if (A.on && R.input) send(R.input.value, true); }); return; }
    text = String(text || '').replace(/^\s+|\s+$/g, '');
    if (!text && fromInput && feat('attach_images') && A.tray && A.tray.count()) { say(T('그림과 함께 보낼 내용을 적어 주세요')); return; }
    if (!text || A.sending || !A.on) return;
    const can = canSend();
    if (!can.ok) { if (can.why) say(T(can.why)); return; }
    const wasBusy = isBusy(), seqAt = A.lastSeq, isNew = !(A.cur && A.cur.id), tok = A.agentTok;
    // 6차 L2: 입력줄에서 보낼 때만 붙인 그림을 싣고, 성공해야 보낸 칩만 걷는다(실패면 글과 함께 남는다) / phase 6 L2: images go only with a
    // composer send; only a success removes the chips sent (a failure keeps them with the text)
    const imgs = fromInput && feat('attach_images') && A.tray ? A.tray.list() : [];
    if (fromInput && R.input) { R.input.value = ''; autosize(); }
    A.sending = true;
    if (!wasBusy) { A.pend = text; A.pendN = imgs.length; paintPend(); scrollBottom(); }
    paintComposer(); paintChips(); syncIntroChips();
    let sid = '';
    ensureSession().then(function (s) {
      sid = s.id;
      const body = wasBusy ? { text: text, mode: 'steer' } : { text: text };
      if (imgs.length) body.images = imgs.map(function (x) { return { name: x.name, mime: x.mime, b64: x.b64 }; });
      return api(sessUrl(s.id, '/messages'), 'POST', withActing(body));
    }).then(function (d) {
      A.sending = false;
      if (imgs.length && A.tray) A.tray.drop(imgs.map(function (x) { return x.id; }));
      if (tok !== A.agentTok || !A.cur || A.cur.id !== sid) return;
      if (d && d.steered) {   // 다음 단계 사이에 끼워 넣음 / steered between the next steps
        if (A.pend === text) A.pend = '';
        if (!userSince(text, seqAt)) A.steer.push(text);
        paintPend(); scrollBottom();
      } else if (d && d.queued) {
        if (A.pend === text) { A.pend = ''; paintPend(); }
        say(T('대기열에 넣었습니다. 지금 작업이 끝나면 이어서 처리합니다.'));
      } else if (d && d.answered) {
        // 6차 마무리(서버 D13): 기다리던 질문의 답으로 들어갔다({answered: 질문 id}). 카드는 question 이벤트로 잠기고 말풍선은 없다
        // Phase 6 wrap-up (server D13): taken as the waiting question's answer ({answered: the question id}); the card locks through the
        // question event and no bubble appears
        if (A.pend === text) { A.pend = ''; paintPend(); }
      }
      if (d && d.session) upsertCur(d.session); else { paintComposer(); paintChips(); }
      if (isNew) refreshChats();   // 서버가 첫 메시지로 붙인 제목(X6) / the title the server made from the first message (X6)
      kick();
    }).catch(function (err) {
      A.sending = false;
      if (tok !== A.agentTok) return;
      if (A.pend === text) { A.pend = ''; paintPend(); }
      if (fromInput && R.input && !R.input.value) { R.input.value = text; autosize(); }
      if (err && err.status === 409 && !err.carded) refreshAgent();   // 그사이 내렸다 → 안내 띠 / unpublished meanwhile → the band
      paintComposer(); paintChips(); syncIntroChips();
      if (!(err && err.stale)) say(err && err.message);
    });
  }
  /* ── 6차 L2: 그림 붙이기(쟁반은 agentic.js 의 imageTray) / phase 6 L2: attaching images (the tray is agentic.js's imageTray) ── */
  function canAttach() { return !!(A.on && feat('attach_images') && A.tray && R.input && !R.input.disabled); }
  function paintImgs() {
    const el = R.imgs;
    if (!el) return;
    const on = feat('attach_images') && A.tray && A.tray.count() > 0;
    el.hidden = !on;
    el.innerHTML = on ? A.tray.html() : '';
    el.setAttribute('aria-label', T('붙인 그림'));
    paintComposer();
  }
  function onPaste(e) {
    if (!canAttach()) return;
    const dt = e.clipboardData, files = UI().imgFilesOf(dt);
    if (!files.length) return;
    if (!(dt && dt.getData && dt.getData('text/plain'))) e.preventDefault();
    A.tray.add(files);
  }
  // 대화 칸 어디에 놓아도 붙인다(브라우저가 그 그림을 열지 않게 막는다) / a drop anywhere over the conversation attaches (the browser never opens the image)
  function onDrag(e) {
    const dt = e.dataTransfer, types = dt && dt.types ? Array.prototype.slice.call(dt.types) : [];
    if (types.indexOf('Files') < 0 || !A.on || !feat('attach_images')) return;
    e.preventDefault();
    const ok = canAttach();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      try { dt.dropEffect = ok ? 'copy' : 'none'; } catch (x) { /* 무시 / ignore */ }
      if (R.comp) R.comp.classList.toggle('drop', ok);
      return;
    }
    if (e.type === 'dragleave') { if (R.comp && (!e.relatedTarget || !R.conv.contains(e.relatedTarget))) R.comp.classList.remove('drop'); return; }
    if (R.comp) R.comp.classList.remove('drop');
    if (ok) A.tray.add(UI().imgFilesOf(dt));
  }
  function pickImages() {
    if (!canAttach() || !R.imgIn) return;
    if (A.tray.count() >= UI().IMG_MAX) { say(T('그림은 4장까지 붙일 수 있습니다')); return; }
    try { R.imgIn.value = ''; } catch (e) { /* 무시 / ignore */ }
    R.imgIn.click();
  }
  function onChange(e) {
    const t = e.target;
    if (!t || !t.matches || !t.matches('[data-aa="imgfile"]')) return;
    if (canAttach()) A.tray.add(t.files);
    try { t.value = ''; } catch (x) { /* 무시 / ignore */ }
  }

  function stop() {
    if (!A.cur || !A.cur.id || A.stopping) return;
    const sid = A.cur.id;
    A.stopping = true; paintComposer();
    api(sessUrl(sid, '/stop'), 'POST', withActing()).then(function (d) {
      A.stopping = false;
      if (d && d.session) upsertCur(d.session); else paintComposer();
      kick();
    }).catch(function (err) { A.stopping = false; paintComposer(); say(err && err.message); });
  }
  function decide(aid, dec) {
    if (!A.cur || !A.cur.id || A.deciding[aid] || ['allow', 'deny'].indexOf(dec) < 0) return;
    const a = A.approvals[aid];
    if (!a || (a.decision || 'pending') !== 'pending') return;
    const sid = A.cur.id;
    A.deciding[aid] = dec; repaintAppr(aid);
    api(sessUrl(sid, '/approvals/' + encodeURIComponent(aid)), 'POST', withActing({ decision: dec })).then(function (d) {
      if (d && d.session) upsertCur(d.session);
      kick();
    }).catch(function (err) {
      if (A.deciding[aid] === dec) { delete A.deciding[aid]; repaintAppr(aid); }
      say(err && err.message);
      kick();
    });
  }
  // 상태가 실제로 바뀔 때만 목록 · 칩을 다시 그린다(실행 중 스텝마다 오는 running 은 줄 · 버튼 상태만) / the list and chips repaint only on a
  // real change (the running status sent at every step only touches the lines and button states)
  function onStatus(st, prev) {
    const changed = prev === undefined || prev !== st;
    if (st !== 'running') liveEnd();   // 턴 끝 · 승인 대기 = 남은 임시 글을 걷는다 / a turn end or an approval wait drops the live text
    paintStatus(); paintComposer(); syncRetry(); ensureTick();
    const t = lastTurn();
    if (t) repaintProc(t.key);
    if (changed) {
      if (A.cur) {
        const i = A.chats.map(function (c) { return c.id; }).indexOf(A.cur.id);
        if (i >= 0) A.chats[i] = Object.assign({}, A.chats[i], { status: st });
      }
      paintChips(); paintChats();
    }
    if (!BUSY[st] && changed) {
      if (A.cur && A.cur.id && A.fq) A.fq.drop(A.cur.id);   // 턴이 끝나면 서버가 남은 요청을 정리했다 / the server dropped what was left at the end of the turn
      paintFolder();
      refreshChats();
    }
    ensureListPoll();
  }

  /* ── 스트림(SSE) · 흘러나오는 답 / the stream (SSE) and the live answer ── */
  function connect() {
    closeStream();
    if (!A.on || !A.cur || !A.cur.id || typeof window.EventSource !== 'function') return;
    if (A.gone === A.cur.id) return;
    const sid = A.cur.id, tok = A.chatTok;
    let es;
    try { es = new EventSource(sessUrl(sid, '/stream') + qs({ after: A.lastSeq })); } catch (e) { liveDrop(); A.reFails += 1; paintStatus(); retry(sid, tok); return; }
    A.es = es;
    es.onopen = function () {
      if (A.es !== es) return;
      A.reFails = 0;
      paintStatus();
      if (curFolder()) fqSync();   // 다시 붙을 때마다 대기 요청을 맞춘다 / re-sync the waiting requests on every (re)connect
    };
    es.onmessage = function (m) {
      if (A.es !== es || tok !== A.chatTok) return;
      let ev = null;
      try { ev = JSON.parse(m.data); } catch (err) { return; }
      onLive(ev);
    };
    es.addEventListener('tool_request', function (m) {
      if (A.es !== es || tok !== A.chatTok) return;
      let p = null;
      try { p = JSON.parse(m.data); } catch (err) { return; }
      onToolRequest(p);
    });
    es.addEventListener('delta', function (m) {
      if (A.es !== es || tok !== A.chatTok) return;
      let p = null;
      try { p = JSON.parse(m.data); } catch (err) { return; }
      onDelta(p);
    });
    es.onerror = function () {
      if (A.es !== es) return;
      es.close();
      A.es = null;
      liveDrop();   // 임시 글은 내려놓고 다시 붙은 뒤의 snapshot 으로 / the live text goes down; the snapshot after the reattach brings it back
      A.reFails += 1;
      paintStatus();
      if (A.reFails % 3 === 0) checkGone(sid, tok);
      retry(sid, tok);
    };
  }
  function checkGone(sid, tok) {
    api(sessUrl(sid) + qs()).then(noop, function (err) {
      if (!err || err.status !== 404 || tok !== A.chatTok || !A.cur || A.cur.id !== sid) return;
      A.gone = sid;
      closeStream();
      paintStatus(); paintComposer();
    });
  }
  function retry(sid, tok) {
    clearTimeout(A.reTimer);
    A.reTimer = setTimeout(function () {
      A.reTimer = null;
      if (A.on && A.cur && A.cur.id === sid && tok === A.chatTok && A.gone !== sid) connect();
    }, A.reFails > 5 ? RETRY_SLOW_MS : RETRY_MS);
  }
  function closeStream() {
    clearTimeout(A.reTimer); A.reTimer = null;
    if (A.es) { try { A.es.close(); } catch (e) { /* 이미 닫힘 / already closed */ } A.es = null; }
  }
  function kick() { if (A.on && A.cur && A.cur.id && !A.es) connect(); }
  function onLive(ev) {
    const r = ingest(ev);
    if (!r || !A.on || !R.tx) return;
    const near = nearBottom();
    if (!R.status) paintTranscript();   // 처음 화면 → 트랜스크립트 / the intro becomes the transcript
    else {
      if (r.pend) paintPend();
      if (r.turn) appendTurn(r.turn);
      if (r.add && !liveSwap(r.add)) appendItem(r.add);
      if (r.proc !== undefined) repaintProc(r.proc);
      if (r.appr) repaintAppr(r.appr);
      if (r.ask) repaintAsk(r.ask);      // 6차 D / phase 6 D
      if (r.line) { paintStatus(); paintComposer(); }   // 6차 D: '답을 기다리는 중' + 입력줄 안내 / phase 6 D: 'waiting for your answer' plus the composer hint
    }
    if (r.add || r.turn) syncRetry();
    if (r.turn && !r.status) paintChips();
    if (r.status) onStatus(r.status, r.prev);
    if (near) scrollBottom();
  }
  // SSE 'delta'(transient): {rid, text} 이어 붙이기 · {rid, reset} 지우기 · {rid, text, snapshot} 바꾸기. 확정된 rid 의 늦은 조각은 버린다
  // SSE 'delta' (transient): {rid, text} appends, {rid, reset} clears, {rid, text, snapshot} replaces; late pieces of a final rid are ignored
  function onDelta(p) {
    if (!p || p.rid === undefined || p.rid === null || !A.on || !A.cur) return;
    const rid = String(p.rid);
    if (!rid || A.liveDone[rid]) return;
    if (p.reset) { if (A.live && A.live.rid === rid) liveDrop(); return; }
    if (A.live && A.live.rid !== rid) liveEnd();
    if (!A.live) A.live = { rid: rid, text: '' };
    const text = typeof p.text === 'string' ? p.text : '';
    if (p.snapshot) A.live.text = text; else A.live.text += text;
    liveSchedule();
  }
  function liveSchedule() {   // 한 프레임에 한 번 / once per frame
    if (A.liveRaf) return;
    const tick = function () { A.liveRaf = null; livePaint(); };
    A.liveRaf = typeof window.requestAnimationFrame === 'function' ? { raf: window.requestAnimationFrame(tick) } : { to: setTimeout(tick, 16) };
  }
  function liveStop() {
    const r = A.liveRaf;
    if (!r) return;
    A.liveRaf = null;
    if (r.raf !== undefined) window.cancelAnimationFrame(r.raf); else clearTimeout(r.to);
  }
  // 임시 말풍선 하나만 다시 그린다(마지막 턴 끝). 읽느라 위로 올린 스크롤은 끌어내리지 않는다
  // Redraw the one live bubble only (at the end of the last turn); a scroll moved up for reading is not pulled down
  function livePaint() {
    if (!A.on || !R.tx) return;
    if (!R.status) { paintTranscript(); return; }
    const L = A.live, el = R.tx.querySelector('[data-aa-live]');
    if (!L || !L.text) { if (el) el.remove(); return; }
    const near = nearBottom();
    if (el && el.getAttribute('data-aa-live') === L.rid) el.innerHTML = md(L.text);
    else {
      if (el) el.remove();
      const html = '<div class="ai365-ag-msg agent live" data-aa-live="' + E(L.rid) + '" aria-busy="true" data-i18n-skip>' + md(L.text) + '</div>';
      const t = lastTurn(), host = t && turnEl(t.key);
      if (host) host.insertAdjacentHTML('beforeend', html);
      else (R.tx.querySelector('.ai365-ag-msg.pend') || R.status).insertAdjacentHTML('beforebegin', html);
    }
    A.livePaints += 1;
    if (near) scrollBottom();
  }
  function liveDrop() {
    liveStop();
    A.live = null;
    const el = R.tx && R.tx.querySelector('[data-aa-live]');
    if (el) el.remove();
  }
  function liveEnd() { if (A.live) { A.liveDone[A.live.rid] = true; liveDrop(); } }
  function liveSwap(add) {
    const L = A.live, it = add.it, p = (it && it.ev && it.ev.payload) || {};
    if (!L || it.k !== 'agent' || p.rid === undefined || p.rid === null || String(p.rid) !== L.rid) return false;
    liveStop();
    A.live = null;
    const el = R.tx && R.tx.querySelector('[data-aa-live]');
    if (!el) return false;
    el.outerHTML = itemHtml(it);
    return true;
  }

  /* ── 관리 대화 상자(내 것: 버전 · 되돌리기 · 내리기/올리기 · 삭제) / the manage dialog (mine: versions, rollback, unpublish/publish, delete) ── */
  function openDlg() {
    closeDlg(true);
    const ov = document.createElement('div');
    ov.className = 'ai365-ag-ov ai365-aa-ov';
    ov.setAttribute('data-aa-ov', 'manage');
    ov.innerHTML = '<div class="ai365-ag-dlg" role="dialog" aria-modal="true" aria-labelledby="ai365AaDlgT" tabindex="-1"></div>';
    document.body.appendChild(ov);
    A.dlg = { el: ov, box: ov.firstChild, opener: document.activeElement, busy: false, err: '', confirm: null, loading: false, vErr: '' };
    ov.addEventListener('mousedown', function (e) { if (e.target === ov && A.dlg && !A.dlg.busy) closeDlg(); });
    ov.addEventListener('click', onDlgClick);
    paintDlg();
    const first = ov.querySelector('button:not(:disabled)');
    try { (first || A.dlg.box).focus(); } catch (e) { /* 무시 / ignore */ }
    if (!A.versions) loadVersions();
  }
  // 닫으면 초점은 연 버튼으로(머리를 다시 그려 그 노드가 바뀌었으면 새 [관리]로) / on close the focus returns to the opener (the new [Manage] when the header was redrawn)
  function closeDlg(quiet) {
    const d = A.dlg;
    if (!d) return;
    A.dlg = null;
    d.el.remove();
    if (quiet) return;
    const back = d.opener && d.opener.isConnected ? d.opener : (R.head && R.head.querySelector('[data-aa="manage"]'));
    if (back) { try { back.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  function loadVersions() {
    const d = A.dlg, id = A.agentId;
    if (!d || !id) return;
    d.loading = true; d.vErr = '';
    paintDlg();
    api(agentUrl(id) + qs()).then(function (r) {
      if (A.dlg !== d) return;
      d.loading = false;
      if (r && r.agent) A.agent = r.agent;
      A.versions = r && Array.isArray(r.versions) ? r.versions : [];
      paintDlg(); paintHead();
    }).catch(function (err) { if (A.dlg !== d) return; d.loading = false; d.vErr = (err && err.message) || T('버전을 불러오지 못했습니다'); paintDlg(); });
  }
  function dlgBtn(attr, label, cls, extra) { return '<button type="button" class="ai365-ag-btn' + (cls ? ' ' + cls : '') + '" ' + attr + (extra || '') + '>' + E(T(label)) + '</button>'; }
  function paintDlg() {
    const d = A.dlg;
    if (!d) return;
    const a = A.agent || {}, n = Number(a.version !== undefined && a.version !== null ? a.version : a.current_version) || 0, st = a.status;
    const kind = n && st === 'published' ? 'published' : (n && st === 'unpublished' ? 'unpublished' : 'draft');
    const badge = kind === 'published' ? fmtT('지금 {n}판 · 배포 중', { n: n }) : (kind === 'unpublished' ? fmtT('지금 {n}판 · 내림', { n: n }) : T('아직 배포 전'));
    const keep = document.activeElement && d.el.contains(document.activeElement) && document.activeElement.getAttribute ? document.activeElement : null;
    const keepSel = keep ? ['data-aa-drb', 'data-aa-m'].map(function (k) { return keep.hasAttribute(k) ? '[' + k + '="' + cssq(keep.getAttribute(k)) + '"]' : ''; }).filter(Boolean)[0] : '';
    let h = '<h3 id="ai365AaDlgT">' + E(T('에이전트 관리')) + '</h3>'
      + '<div class="ai365-ag-dhd"><span class="nm" data-i18n-skip title="' + E(a.name || '') + '">' + E(a.name || '') + '</span><span class="ai365-ag-dst ' + kind + '" data-aa-dstat="' + kind + '">' + E(badge) + '</span></div>';
    const vs = (A.versions || []).filter(function (v) { return v && Number(v.n) > 0; });
    if (d.loading && !A.versions) h += '<div class="ai365-aa-load"><span class="ai365-ag-spin" aria-hidden="true"></span>' + E(T('불러오는 중…')) + '</div>';
    else if (!A.versions) h += '<div class="ai365-aa-none bad" data-i18n-skip>' + E(errT(d.vErr) || T('버전을 불러오지 못했습니다')) + '</div>';
    else if (!vs.length) h += '<div class="ai365-aa-none">' + E(T('배포한 판이 없습니다')) + '</div>';
    else {
      // 지금 판보다 새 판 = [이 판으로 바꾸기], 옛 판 = [이 판으로 되돌리기], 메모가 빈 판 = '(메모 없음)'(E4)
      // Newer than the current version = [Switch to this version], older = [Roll back to this version], an empty note = '(no note)' (E4)
      h += '<div class="ai365-ag-dvers" role="list" aria-label="' + E(T('버전')) + '">' + vs.map(function (v) {
        const vn = Number(v.n) || 0, cur = v.current === true || vn === n, lb = vn > n ? '이 판으로 바꾸기' : '이 판으로 되돌리기';
        return '<div class="ai365-ag-dver' + (cur ? ' cur' : '') + '" role="listitem" data-aa-dver="' + vn + '"><span class="n" data-i18n-skip>' + E(fmtT('{n}판', { n: vn })) + '</span>'
          + '<span class="tm" data-i18n-skip>' + E(String(v.created || '').replace('T', ' ').slice(0, 16)) + '</span>'
          + (v.note ? '<span class="nt" data-i18n-skip title="' + E(v.note) + '">' + E(v.note) + '</span>' : '<span class="nt mu">' + E(T('(메모 없음)')) + '</span>')
          + (cur ? '<span class="ai365-ag-dst published">' + E(T('현재')) + '</span>' : dlgBtn('data-aa-drb="' + vn + '"', lb, 'sm', ' aria-label="' + E(T(lb) + ' ' + fmtT('{n}판', { n: vn })) + '"')) + '</div>';
      }).join('') + '</div>';
    }
    const c = d.confirm;
    if (c && c.kind === 'rollback') {
      const q = fmtT(c.up ? '{n}판으로 바꿀까요?' : '{n}판으로 되돌릴까요?', { n: c.n });
      h += '<div class="ai365-ag-dconf" role="group" aria-label="' + E(q) + '"><b>' + E(q) + '</b><span>' + E(T('새 대화부터 이 판을 씁니다. 이미 시작한 대화는 그 판 그대로입니다.')) + '</span>'
        + '<div class="acts">' + dlgBtn('data-aa-m="cno"', '취소')
        + '<button type="button" class="ai365-ag-btn pri" data-aa-m="rollback" data-i18n-skip>' + E(word(c.up ? ROLL_WORD.fwd : ROLL_WORD.back)) + '</button></div></div>';
    } else if (c && c.kind === 'delete') {
      h += '<div class="ai365-ag-dconf" role="group" aria-label="' + E(T('이 에이전트를 삭제할까요?')) + '"><b>' + E(T('이 에이전트를 삭제할까요?')) + '</b><span>' + E(T('모든 판과 대화가 함께 지워지고 되돌릴 수 없습니다.')) + '</span>'
        + '<div class="acts">' + dlgBtn('data-aa-m="cno"', '취소') + dlgBtn('data-aa-m="delete"', '삭제', 'danger') + '</div></div>';
    }
    h += '<div class="ai365-ag-dacts2">' + (n > 0 ? (st === 'published' ? dlgBtn('data-aa-m="unpub"', '배포 내리기') : dlgBtn('data-aa-m="pub"', '다시 올리기')) : '')
      + dlgBtn('data-aa-m="ask-delete"', '에이전트 삭제', 'danger') + '</div>'
      + '<div class="ai365-ag-derr" role="alert"' + (d.err ? '' : ' hidden') + ' data-i18n-skip>' + E(errT(d.err)) + '</div>'
      + '<div class="acts">' + dlgBtn('data-aa-m="close"', '닫기') + '</div>';
    d.box.innerHTML = h;
    if (d.busy) d.box.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
    const back = keepSel && d.box.querySelector(keepSel);
    if (back) { try { back.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  function dlgFocus(sel) { const el = A.dlg && A.dlg.box.querySelector(sel); if (el) { try { el.focus(); } catch (e) { /* 무시 / ignore */ } } }
  function dlgRun(promise, done) {
    const d = A.dlg;
    d.busy = true; d.err = '';
    paintDlg();
    promise.then(function (r) {
      if (A.dlg !== d) return;
      d.busy = false;
      done(r);
    }).catch(function (err) {
      if (A.dlg !== d) return;
      d.busy = false; d.err = (err && err.message) || '';
      paintDlg();
    });
  }
  function onDlgClick(e) {
    const d = A.dlg;
    if (!d) return;
    const t = e.target.closest('[data-aa-m], [data-aa-drb]');
    if (!t || t.disabled || d.busy) return;
    const id = A.agentId;
    if (t.hasAttribute('data-aa-drb')) {
      const vn = Number(t.getAttribute('data-aa-drb')), a = A.agent || {}, cur = Number(a.version !== undefined && a.version !== null ? a.version : a.current_version) || 0;
      d.confirm = { kind: 'rollback', n: vn, up: vn > cur };
      paintDlg(); dlgFocus('[data-aa-m="rollback"]');
      return;
    }
    const m = t.getAttribute('data-aa-m');
    if (m === 'close') { closeDlg(); return; }
    if (m === 'cno') { d.confirm = null; paintDlg(); dlgFocus('[data-aa-m="close"]'); return; }
    if (m === 'ask-delete') { d.confirm = { kind: 'delete' }; paintDlg(); dlgFocus('[data-aa-m="cno"]'); return; }
    if (m === 'rollback' && d.confirm) {
      const n = d.confirm.n, up = !!d.confirm.up;
      dlgRun(api(agentUrl(id, '/rollback'), 'POST', withActing({ n: n })), function (r) {
        d.confirm = null;
        if (r && r.agent) A.agent = r.agent;
        sayOk(fmtT(up ? '{n}판으로 바꿨습니다' : '{n}판으로 되돌렸습니다', { n: n }));
        A.versions = null;
        loadVersions(); paintHead();
      });
      return;
    }
    if (m === 'unpub' || m === 'pub') {
      const st = m === 'pub' ? 'published' : 'unpublished';
      dlgRun(api(agentUrl(id, '/status'), 'POST', withActing({ status: st })), function (r) {
        if (r && r.agent) A.agent = r.agent; else if (A.agent) A.agent.status = st;
        sayOk(T(st === 'published' ? '다시 올렸습니다' : '배포를 내렸습니다'));
        paintDlg(); paintHead(); paintFoot();
        dlgFocus('[data-aa-m="' + (st === 'published' ? 'unpub' : 'pub') + '"]');
      });
      return;
    }
    if (m === 'delete' && d.confirm && d.confirm.kind === 'delete') {
      dlgRun(api(agentUrl(id) + qs(), 'DELETE'), function () {
        closeDlg(true);
        sayOk(T('에이전트를 삭제했습니다'));
        A.agents = A.agents.filter(function (a) { return a.id !== id; });
        showList(true, true);
      });
    }
  }

  /* ── 이벤트 연결 / event wiring ── */
  function onClick(e) {
    const t = e.target.closest('[data-aa], [data-aa-card], [data-aa-chat], [data-aa-btn], [data-aa-proct], [data-aa-dec], [data-aa-pv], [data-q-opt], [data-q-send], [data-imgx]');
    if (!t || !A.root || !A.root.contains(t) || t.disabled) return;
    // 6차 / phase 6
    if (t.hasAttribute('data-q-opt')) {   // 질문의 선택지 / a question option
      const card = t.closest('[data-aa-question]');
      if (card) answerQ(card.getAttribute('data-aa-question'), Number(t.getAttribute('data-q-opt')), null);
      return;
    }
    if (t.hasAttribute('data-q-send')) {   // 직접 입력 [보내기] / [Send] for the own answer
      const card = t.closest('[data-aa-question]'), inp = card && card.querySelector('[data-q-in]');
      if (card && inp && inp.value.trim()) answerQ(card.getAttribute('data-aa-question'), null, inp.value);
      return;
    }
    if (t.hasAttribute('data-imgx')) {   // 그림 빼기 → 다음 칩, 없으면 입력줄 / remove an image → the next chip, else the composer
      const chips = R.imgs ? Array.prototype.slice.call(R.imgs.querySelectorAll('[data-imgx]')) : [], at = chips.indexOf(t);
      A.tray.remove(t.getAttribute('data-imgx'));
      const next = R.imgs && R.imgs.querySelectorAll('[data-imgx]')[Math.min(at, A.tray.count() - 1)];
      try { (next || R.input).focus(); } catch (x) { /* 무시 / ignore */ }
      return;
    }
    if (t.hasAttribute('data-aa-card')) { openAgent(t.getAttribute('data-aa-card')); return; }
    if (t.hasAttribute('data-aa-chat')) { const id = t.getAttribute('data-aa-chat'); if (!A.cur || A.cur.id !== id) openChat(id); else { A.side = false; A.root.classList.remove('side'); paintHead(); } return; }
    if (t.hasAttribute('data-aa-btn')) {   // 버튼 칩: 상태의 prompt 를 그대로 보낸다 / a chip sends the prompt from the state as is
      const b = info().buttons[Number(t.getAttribute('data-aa-btn'))];
      if (b) send(String(b.prompt), false);
      return;
    }
    if (t.hasAttribute('data-aa-proct')) {
      const k = t.getAttribute('data-aa-proct');
      A.procOpen[k] = !A.procOpen[k];
      repaintProc(k);
      const b = R.tx && R.tx.querySelector('[data-aa-proct="' + cssq(k) + '"]');
      if (b) { try { b.focus(); } catch (err) { /* 무시 / ignore */ } }
      return;
    }
    if (t.hasAttribute('data-aa-dec')) { const card = t.closest('[data-aa-appr]'); if (card) decide(card.getAttribute('data-aa-appr'), t.getAttribute('data-aa-dec')); return; }
    if (t.hasAttribute('data-aa-pv')) {
      const aid = t.getAttribute('data-aa-pv');
      A.pvOpen[aid] = !A.pvOpen[aid];
      repaintAppr(aid);
      const b = R.tx && R.tx.querySelector('[data-aa-pv="' + cssq(aid) + '"]');
      if (b) { try { b.focus(); } catch (err) { /* 무시 / ignore */ } }
      return;
    }
    const ag = t.getAttribute('data-aa');
    if (ag === 'back') showList(true, true);
    else if (ag === 'new') newChat(false);
    else if (ag === 'chats') { A.side = !A.side; A.root.classList.toggle('side', A.side); paintHead(); if (A.side) { const c = A.root.querySelector('.ai365-aa-side [data-aa="new"]'); if (c) { try { c.focus(); } catch (err) { /* 무시 / ignore */ } } } }
    else if (ag === 'manage') openDlg();
    else if (ag === 'send') { if (R.input) send(R.input.value, true); }
    else if (ag === 'stop') stop();
    else if (ag === 'retry') { if (t.closest('.ai365-ag-err, .ai365-ag-mark')) retryTurn(t); }
    else if (ag === 'folder') folderPick(false);   // 선택 창은 이 클릭 안에서 / the picker opens inside this click
    else if (ag === 'folder-change') folderPick(true);
    else if (ag === 'grant') folderGrant();
    else if (ag === 'reload') loadList();
    else if (ag === 'reagent') { if (A.agentId) openAgent(A.agentId, { preview: A.preview }); }
    else if (ag === 'attach') pickImages();   // 6차 L2: 고르기 창은 이 클릭 안에서 / phase 6 L2: the picker opens inside this click
  }
  function onInput(e) {
    const t = e.target;
    if (t && t.matches && t.matches('[data-aa="search"]')) { A.q = t.value; paintGrid(); return; }
    if (t === R.input) { autosize(); if (R.send) R.send.disabled = !canSend().ok || A.sending || !R.input.value.trim(); return; }
    if (t && t.matches && t.matches('[data-q-in]')) {   // 6차 D: 질문의 직접 입력 초안 / phase 6 D: the question's own-answer draft
      const card = t.closest('[data-aa-question]');
      if (!card) return;
      const qid = card.getAttribute('data-aa-question');
      A.qDraft[qid] = t.value;
      const b = card.querySelector('[data-q-send]');
      if (b) b.disabled = !t.value.trim() || !!A.asking[qid];
    }
  }
  function onKey(e) {
    const qi = e.target && e.target.matches && e.target.matches('[data-q-in]') ? e.target : null;   // 6차 D: 직접 입력의 Enter = 보내기 / phase 6 D: Enter in the own answer sends it
    if (qi) {
      if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
      e.preventDefault();
      const card = qi.closest('[data-aa-question]');
      if (card && qi.value.trim()) answerQ(card.getAttribute('data-aa-question'), null, qi.value);
      return;
    }
    if (e.target !== R.input) return;
    // Enter = 보내기, Shift+Enter = 줄바꿈, 한글 조합 중 Enter 는 무시 / Enter sends, Shift+Enter breaks the line, Enter while composing Hangul is ignored
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); send(R.input.value, true); }
  }
  // 다시 그리기(언어 전환) / a full repaint (language switch)
  function repaintAll() {
    if (!A.on || !A.root) return;
    const near = nearBottom();
    if (A.view === 'list') paintList();
    else {
      const draft = R.input ? R.input.value : '';
      paintAgent();
      if (R.input && draft) { R.input.value = draft; autosize(); paintComposer(); }
    }
    if (A.dlg) paintDlg();
    if (near) scrollBottom();
  }
  document.addEventListener('keydown', function (e) {
    if (!A.on || e.key !== 'Escape') return;
    if (A.dlg) { if (!A.dlg.busy) { e.preventDefault(); closeDlg(); } return; }
    if (A.side && A.root) { A.side = false; A.root.classList.remove('side'); paintHead(); }
  });
  document.addEventListener('click', function (e) {
    if (!A.on) return;
    if (fromLangToggle(e)) setTimeout(repaintAll, 80);
    // 뷰애즈로 사용자가 바뀌면 목록부터 다시(대화 · 내 것은 사람마다 다르다) / a view-as user switch restarts from the list (conversations and ownership are per person)
    setTimeout(function () {
      if (!A.on || A.off || A.actor === undefined || A.actor === acting()) return;   // 옛 서버(off)는 다시 묻지 않는다 / an older server (off) is not asked again
      A.actor = acting();
      A.agents = [];
      if (A.root) showList(true); else loadList();
    }, 150);
  });

  window.AI365_aiAgent = {
    mount: mount,
    unmount: unmount,
    open: open,
    isOn: function () { return A.on; },
    state: function () {   // 점검용 요약(테스트 · 콘솔) / a summary for checks (tests and the console)
      const sid = A.cur && A.cur.id ? A.cur.id : '', f = sid ? A.fs[sid] : null, n = A.fq ? A.fq.counts() : { running: 0, unsent: 0 };
      return { on: A.on, off: A.off, drawn: !!A.root, view: A.view, agent: A.agentId, session: sid, status: A.cur ? A.cur.status || '' : '',
        preview: info().preview, unavailable: unavailable(), closed: A.closed.length, lastSeq: A.lastSeq, events: A.events.length, turns: A.turns.length, streaming: !!A.es,
        live: A.live ? { rid: A.live.rid, chars: A.live.text.length } : null, livePaints: A.livePaints, retryAt: A.retryAt, reconnFails: A.reFails,
        features: Object.keys(A.features || {}).filter(function (k) { return A.features[k] === true; }).sort(),
        // 6차: 기다리는 질문 수 · 붙인 그림 수 / phase 6: waiting questions and attached images
        questions: Object.keys(A.questions).filter(function (k) { const u = UI(); return u && u.qPending && u.qPending(A.questions[k]); }).length,
        images: A.tray ? A.tray.count() : 0,
        fs: { handle: !!(f && f.handle), name: (f && f.name) || '', perm: (f && f.perm) || '', waiting: sid && A.fq ? A.fq.waiting(sid) : 0, running: n.running, unsent: n.unsent } };
    },
  };

  // 이미 AI Agent 화면이 열려 있으면 바로(늦게 실린 경우) / mount at once when the AI Agent view is already open (late load)
  const view = document.getElementById('viewAgentPlat');
  if (view && view.classList.contains('active')) mount(view.querySelector('.ai365-ap-body'));
})();
