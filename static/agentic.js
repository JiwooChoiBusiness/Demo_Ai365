/* =====================================================================
   Agentic 모드 셸(2026-10-19, 1차 프런트) - Claude Code 데스크톱 화면을 우리 밝은 테마로 옮긴 작업 환경.
   adapter.js 의 ai365ChatAgentic 블록이 모드를 바꿀 때 보내는 'ai365:agentic' 신호({on})로 마운트 · 해제한다.
   on: body.ai365-ag-on + 사이드바 첫 자식 .ai365-ag-side(목업 사이드바 자식은 CSS 로만 숨긴다, 노드는 옮기지 않는다)
       + #viewWork .ai365-ca-blank 안 3단 레이아웃(.ai365-ag: 트랜스크립트 · 입력줄 | 환경 패널) + 머리줄(← → · 세션 제목 ˅ · 오른쪽 아이콘).
   off: 끼운 것을 모두 걷고 EventSource · 타이머를 닫는다. 트랜스크립트의 원본은 서버 이벤트(seq)이고, 처음엔 /events 로 그리고
   그 뒤엔 /stream?after=last_seq(SSE)로 이어 받는다(끊기면 3초 뒤 재접속). API 모양은 내부 계약 F, 셀렉터는 계약 G 그대로다.
   Agentic mode shell (2026-10-19, phase-1 front end): the Claude Code desktop screen moved onto our light theme.
   Mounted and unmounted on the 'ai365:agentic' signal ({on}) that the adapter's ai365ChatAgentic block sends on a mode change.
   on: body.ai365-ag-on, a .ai365-ag-side first child in the sidebar (the mockup's sidebar children are hidden by CSS only, never
       moved), a three-pane layout inside #viewWork .ai365-ca-blank (.ai365-ag: transcript and composer | environment panel) and the
       sub-header pieces (back/forward, session title menu, icons on the right).
   off: everything inserted is removed and the EventSource and timers are closed. The transcript's source is the server's event list
   (seq): drawn from /events first, then followed over /stream?after=last_seq (SSE, reconnect after 3 s). API shapes follow the
   internal contract F and the selectors follow contract G as written.

   2차 · 3차(2026-10-19, 내부 계약 2 의 H 절): 입력줄 슬래시 팝업 · 실행 중 스티어링(mode steer) · 플랜 모드와 [계획대로 실행] ·
   서브에이전트 task 카드 중첩(자식 = 같은 task_id 의 이벤트) · 훅 줄 · 압축 칩 · 체크포인트 ⟲ 되돌리기 · 완료 알림 줄 ·
   환경 패널 Connectors · Changes(diff · 체크포인트 · 커밋) · Outputs · 서브에이전트 서랍 행 · 머리줄 산출물 아이콘 · 세션 메뉴 완료 알림 ·
   사이드바 미확인 점과 seen 보고. 2차 UI 는 서버가 2차 모양(세션의 notify · seen_seq · connectors, 설정의 notify_default 등)을 줄 때만
   보인다(v2()): 1차 서버(와 1차 테스트 스텁)에는 1차 화면을 그대로 보여 준다.
   Phases 2 and 3 (2026-10-19, section H of the internal contract 2): the composer's slash popup, steering while running (mode
   steer), plan mode with [Run the plan], nested subagent task cards (children = events with the same task_id), hook lines, the
   compact chip, checkpoint restore, the completion-notice line, the environment panel's Connectors, Changes (diff, checkpoint,
   commit) and Outputs, subagent rows in the drawer, the outputs icon, the notify menu item, and the sidebar's unseen dot with seen
   reports. The phase-2 UI shows only when the server sends phase-2 shapes (notify, seen_seq, connectors on a session, notify_default
   and the like in the settings; v2()): a phase-1 server (and the phase-1 test stub) keeps the phase-1 screen as it was.

   폴더 고르기(2026-10-19): 새 세션 대화 상자의 [찾아보기…](POST /pick-folder = 서버 PC 의 폴더 선택 창, 503 · 네트워크 실패면
   앱 안 탐색기 [data-ag-ov="browse"] = GET /browse) · "서버 폴더에서 고르기" · 세션 메뉴 "추가 폴더…"(extra_folders PATCH).
   서버가 설정 응답에 folder_picker 를 알릴 때만 보인다(그 전 서버 · 테스트 스텁은 화면 그대로). 승인 카드의 [이 세션에서 항상 허용]은
   서버가 실어 준 payload.rule 의 범위를 붙인다(예: (python …)).
   Folder picking (2026-10-19): [Browse…] in the new-session dialog (POST /pick-folder = the server PC's folder window; 503 or a
   network failure opens the in-app explorer [data-ag-ov="browse"] over GET /browse), "Pick from server folders" and the session menu's
   "Extra folders…" (an extra_folders PATCH). They show only when the server's settings answer carries folder_picker (older servers and
   test stubs keep their screen). The approval card's [Always allow in this session] names the scope of payload.rule, e.g. (python …).

   내 컴퓨터 폴더(2026-10-20, docs/agentic-browser-folder-contract.md F 절): 브라우저의 File System Access API(showDirectoryPicker)로
   사용자 PC 의 폴더를 열어 세션(kind 'browser', folder = 폴더 이름)을 만들고, 서버 루프가 보내는 파일 도구 요청(SSE 'tool_request' ·
   GET …/tool-requests)을 이 화면이 그 폴더에서 대신 실행해 POST …/tool-results 로 답한다(list · read · write · walk · grep, 문서는
   POST /extract 로 본문). 핸들은 IndexedDB(ai365_agentic_fs / handles)에 세션별로 두고, 권한이 없으면 트랜스크립트 위 안내 줄
   (.ai365-ag-fsbar)의 [허용] · [폴더 열기] · [다시 시도]가 사용자 제스처 안에서 다시 묻는다. 서버 설정과 무관하게
   window.showDirectoryPicker 가 있을 때만 켠다. 명령 실행 · 훅 · git 은 없다(Changes · Terminal 숨김).
   Folders on my computer (2026-10-20, section F of docs/agentic-browser-folder-contract.md): the browser's File System Access API
   (showDirectoryPicker) opens a folder on the user's PC and creates a session (kind 'browser', folder = the folder name); the file
   tool requests the server loop sends (SSE 'tool_request', GET …/tool-requests) run here against that folder and are answered with
   POST …/tool-results (list, read, write, walk, grep; documents go through POST /extract). Handles live per session in IndexedDB
   (ai365_agentic_fs / handles); without permission the bar above the transcript (.ai365-ag-fsbar) asks again inside a user
   gesture ([Allow], [Open folder], [Retry]). On only when window.showDirectoryPicker exists, whatever the server settings say.
   No commands, hooks or git there (Changes and Terminal are hidden).

   4차(2026-12-22, 계약 4 의 F 몫): 새 화면 요소는 GET /settings 의 features 가 켠 것만 보인다(feat(); features 가 없는 옛 서버 · 1~3차
   스텁은 화면이 그대로, 새 주소도 부르지 않는다). stream = SSE 'delta' 로 흘러나오는 답(임시 말풍선 [data-ag-live], 한 프레임에 한 번 그리기,
   같은 rid 의 assistant 이벤트가 그 자리를 차지) · retry = 마지막 턴의 오류 줄 · 중단 구분선의 [다시 시도](POST …/retry)와 retry_of 구분 줄 ·
   effort = 입력줄의 생각 깊이 select(모델의 efforts, PATCH effort) · preview = 승인 카드의 편집 미리보기([data-ag-preview]) · rules = Environment
   끝의 '허용 규칙 n'과 [취소](DELETE …/rules/{id}). 깃발과 무관하게: api() 의 오류 문구(네트워크 실패 · 모르는 주소 · detail 없는 5xx)와
   연속 2번 이상 끊긴 SSE 의 '다시 연결하는 중' 표시([data-ag="reconn"]).
   Phase 4 (2026-12-22, the F part of contract 4): new screen pieces show only for the names GET /settings turns on in features
   (feat(); an older server without features and the phase 1-3 stubs keep their screen and new addresses are never called).
   stream = the answer flowing in over SSE 'delta' (a live bubble [data-ag-live], painted once per frame, replaced in place by the
   assistant event with the same rid); retry = [Retry] on the last turn's error line or stop marker (POST …/retry) and the retry_of
   divider; effort = the effort select in the composer (the model's efforts, PATCH effort); preview = the edit preview in approval
   cards ([data-ag-preview]); rules = 'Allow rules n' with [Cancel] at the end of Environment (DELETE …/rules/{id}). Regardless of the
   flags: api()'s error wording (network failure, unknown address, 5xx without a detail) and the 'reconnecting' note after two or
   more SSE drops in a row ([data-ag="reconn"]).
   4차 후속(2026-12-22 검토): SSE 가 끊기면 임시 글을 내려놓고 다시 붙은 뒤의 snapshot(빈 글 = 그 rid 비우기)으로 되살린다 · 3번 끊길 때마다
   세션을 확인해 404 면 다시 붙지 않고 '이 세션은 지워졌습니다' · 끊겼다 붙으면 깃발을 다시 읽어 새로 켜진 UI 를 그린다 · 오류 문구는 한국어
   키로 담고 그리는 때 번역 · 입력줄 PATCH 는 마지막 요청의 응답만 · [다시 시도]는 줄을 다시 그리지 않고 버튼만 넣고 뺀다.
   Phase 4 follow-up (review 2026-12-22): an SSE drop puts the live text down and the snapshot after the reattach brings it back (an
   empty one clears that rid); every third drop checks the session and a 404 stops reattaching with 'This session was deleted'; a
   reattach after a drop re-reads the flags and draws newly enabled UI; error phrases are stored as Korean keys and translated when
   drawn; composer PATCHes apply only the latest answer; [Retry] goes in and out as a button without redrawing its line.
   5차(2026-12-26, 계약 5 의 F · G 몫): 머리줄 [배포]([data-ag="deploy"], 깃발 features.agents) → 배포 대화 상자([data-ag-ov="deploy"]: 묶음 ·
   양식 · [써 보기] · [배포] · 버전 탭, 아래 '에이전트 배포' 절). AI Agent 화면(static/ai_agent.js)이 같은 코드를 쓰도록 요청 함수 · 마크다운 ·
   diff · 내 컴퓨터 폴더 실행(도구 요청 대기열 fsQueue 포함)을 window.AI365_agenticUi · window.AI365_agenticFs 로 내놓는다.
   Phase 5 (2026-12-26, the F and G parts of contract 5): the header [Deploy] ([data-ag="deploy"], flag features.agents) opens the deploy
   dialog ([data-ag-ov="deploy"]: bundle, form, [Try it], [Deploy], versions tab; see the 'agent deploy' section). The request function,
   markdown, diff and browser-folder execution (including the tool-request queue fsQueue) are exposed as window.AI365_agenticUi and
   window.AI365_agenticFs so the AI Agent view (static/ai_agent.js) uses the same code.
   6차(2026-12-27, 계약 6 · 덧붙임 의 F 몫): 새 요소는 깃발이 켤 때만(ask · checks · agent_test · file_pick · view · todo · pdf · attach_images).
   check = 끝내기 전 확인 한 줄([data-ag-check], 서브에이전트 · 시험 안의 것은 그 카드 안) · question = 질문 카드([data-ag-question], 선택지 ·
   직접 입력 · 답한 뒤 잠금 · 닫힘 · 409 면 다시 불러오기, 기다리는 동안 상태 줄 '답을 기다리는 중', 그 ask_user 도구 카드는 숨긴다) · 요약
   칩의 답한 모델(fallback 이면 글로, 아니면 툴팁) · agent_test 카드(서브에이전트처럼 접힌 진행 + 채점 표) · view_file · ref_view 의 썸네일 ·
   save_pdf · todo_write 한 줄 요약 · 입력줄 위 할 일 목록([data-ag="todo"]) · 그림 붙이기([+] · 붙여넣기 · 끌어다 놓기, 보내기 전 칩, 말풍선의
   작은 그림) · 배포 대화 상자 ① 넣을 파일 고르기(POST /api/agents/scan 또는 폴더 훑기 + /suggest) → ② 양식(+ 시험 결과 한 줄). 질문 카드 ·
   그림 쟁반 · 할 일 목록 · 썸네일 · 모델 글은 AI365_agenticUi 로 AI Agent 화면과 함께 쓴다.
   Phase 6 (2026-12-27, the F part of contract 6 and its addenda): new pieces show only with their flags (ask, checks, agent_test,
   file_pick, view, todo, pdf, attach_images). check = a 'before finishing' line ([data-ag-check]; inside a subagent or test card when
   it belongs there); question = the question card ([data-ag-question]: options, own text, locked once answered, closed states, a 409
   reloads, the status line says 'waiting for your answer', its ask_user tool card is hidden); the answering model on the summary chip
   (as text on a fallback, else in the tooltip); the agent_test card (folded progress like a subagent plus the score table); thumbnails
   for view_file and ref_view; one-line summaries for save_pdf and todo_write; the to-do list above the composer ([data-ag="todo"]);
   image attachments ([+], paste, drop, chips before sending, small images in the bubble); and the deploy dialog's step 1, picking the
   files (POST /api/agents/scan or a folder walk plus /suggest), before step 2, the form (with the test result line). The question
   card, image tray, to-do list, thumbnails and model wording are shared with the AI Agent view through AI365_agenticUi.
   6차 마무리(2026-12-27, 완성된 서버에 맞춤): 서버 글의 EN(SRV · SRV_PAT · ANS_PAT, 그리는 때만 · 괄호 안 이름은 그대로) · 배포의 거르는 규칙을
   서버와 같게(비밀 파일 · 시험 파일 .ai365/tests.json, test-output 폴더는 들어가지 않아 2,000개 상한에 세지 않는다) · 승인 사유 git_config 와
   payload.note · git 끔 알림(git_off) · 질문이 기다릴 때 입력줄 글 = 그 답({answered}, 안내 글) · 검사 이름 empty_answer · untested.
   Phase 6 wrap-up (2026-12-27, aligned with the finished server): English for server text (SRV, SRV_PAT, ANS_PAT; on drawing only,
   names in parentheses kept), the deploy filter rules made equal to the server's (secret files, the test file .ai365/tests.json; the
   test-output folder is never entered, so it never counts toward the 2,000 cap), the approval reason git_config with payload.note,
   the git-off notice (git_off), composer text answering a waiting question ({answered} and the hint) and the check names
   empty_answer and untested.
===================================================================== */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (window.AI365_agentic) return;   // 두 번 실리면 처음 것만 / when loaded twice, the first copy wins

  const BASE = '/api/agentic';
  const LAST_KEY = 'ai365_ag_last';
  const RETRY_MS = 3000, RETRY_SLOW_MS = 15000, TASK_POLL_MS = 5000, LIST_POLL_MS = 10000, EVENT_PAGE = 500;
  const SEEN_MS = 1000, SEEN_MAX_MS = 5000, TASKS_KICK_MS = 250, SUB_ROWS = 20, LIST_CAP = 200;
  const BUSY = { running: true, waiting: true };
  const FALLBACK_MODELS = [
    { id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen' },
    { id: 'gemini-3.5-flash', label: 'Gemini 3.5 Flash' },
    { id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash-Lite' },
  ];
  // 도구 이름 → 묶음(이벤트에 group 이 없을 때) / tool name → group, used when an event carries no group
  const GROUP_OF = { read_file: 'read', list_dir: 'read', glob: 'search', grep: 'search', write_file: 'write', edit_file: 'write',
    bash: 'run', task_output: 'run', web_search: 'web', fetch_page: 'web', task: 'agent', skill: 'read', mcp_tool: 'mcp',
    // 6차 / phase 6
    view_file: 'view', ref_view: 'view', save_pdf: 'pdf', todo_write: 'plan', ask_user: 'ask', agent_test: 'test' };
  // 6차(계약 6 C · 덧붙임 2 의 2): 끝내기 전 확인 문구([이어 가는 때, 해결하지 못한 때]) / phase 6 (contract 6 C, addendum 2 item 2):
  // the 'before finishing' phrases ([when it carries on, when it gave up])
  const CHECK_TEXT = {
    promise: ['하겠다는 말로 끝나서 이어서 진행합니다', '하겠다는 말로 끝났지만 해결하지 못했습니다'],
    claimed_files: ['만들었다고 한 파일이 없어 다시 확인합니다', '만들었다고 한 파일이 없지만 해결하지 못했습니다'],
    empty_evidence: ['근거가 될 도구 결과가 없어 다시 확인합니다', '근거가 될 도구 결과가 없지만 해결하지 못했습니다'],
    todo_left: ['남은 할 일이 있어 이어서 진행합니다', '남은 할 일이 있지만 해결하지 못했습니다'],
    // 6차 마무리: 서버의 검사 이름(app/agentic_checks.py EMPTY_ANSWER · UNTESTED) / phase 6 wrap-up: the server's check names
    empty_answer: ['답 글이 비어 다시 확인합니다', '답 글이 비었지만 해결하지 못했습니다'],
    untested: ['시험 없이 끝내려 해서 시험부터 합니다', '시험 없이 끝내려 했지만 해결하지 못했습니다'],
    // 과장 표현('완벽하게' 같은 자기 평가, app/agentic_checks.py OVERCLAIM) / self-assessments such as 'perfectly'
    overclaim: ['근거 없는 단정이 있어 답을 다시 씁니다', '근거 없는 단정이 있지만 해결하지 못했습니다'],
    // 목표 루프(app/agentic_verification.py, 검사 이름 goal_verification): 요청 조건을 도구 결과와 대조 / the goal loop's check
    goal_verification: ['요청한 조건이 다 확인되지 않아 이어서 진행합니다', '요청한 조건을 모두 확인하지 못했습니다'],
  };
  const CHECK_OTHER = ['다시 확인합니다', '해결하지 못했습니다'];
  // 6차 L · L2: 그림으로 받는 형식(SVG 는 받지 않는다) · 붙이는 그림 상한 · 서버 썸네일 base64 상한
  // Phase 6 L and L2: the image types taken (never SVG), the attachment caps and the server thumbnail base64 cap
  const IMG_MIME = { 'image/png': true, 'image/jpeg': true, 'image/webp': true, 'image/gif': true };
  const IMG_MAX = 4, IMG_BYTES = 4 * 1024 * 1024, IMG_B64_MAX = 2 * 1024 * 1024, B64_RE = /^[A-Za-z0-9+/]+={0,2}$/;
  const TODO_ST = { pending: true, in_progress: true, done: true };
  const REASON = { deny_cmd: '차단 목록에 있는 명령입니다', outside: '허용 폴더 밖의 경로입니다', ask_mode: '묻기 모드라 승인이 필요합니다',
    auto_cmd: 'Auto 모드에서는 안전 목록 밖의 명령이라 승인이 필요합니다', budget: '스텝 또는 시간 예산을 다 썼습니다',   // auto_cmd: 2026-10-19 적대 검토 반영(안전 목록 밖 명령은 Auto 에서도 승인) / commands outside the safe list ask even in Auto
    mcp_action: 'Auto 모드에서도 바깥으로 보내는 MCP 도구는 승인이 필요합니다', hooks: '이 폴더의 훅(.ai365/hooks.json)을 이 세션에서 실행해도 될지 확인합니다',   // 2차 계약 C / contract 2, section C
    // 6차 재검토(app/agentic_tools.classify): 저장소를 믿지 못한 git 명령. 까닭은 payload.note(있으면 사유 줄이 그 글) / phase 6 re-review: a git
    // command in an untrusted repository; the why is payload.note (when present the reason line shows it)
    git_config: '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다' };
  const TOOL_STATE = { ok: '성공', fail: '실행 실패', run: '실행 중…', wait: '승인을 기다리는 중', stop: '중단됨' };
  const SESS_STATE = { running: '실행 중', waiting: '승인 대기', error: '오류' };
  const PERM_HINT = { auto: 'Auto: 읽기 · 검색 · 편집과 안전 목록의 명령은 바로 하고, 그 밖의 명령 · 삭제 · 폴더 밖 경로는 묻습니다', ask: '묻기: 편집과 명령을 모두 먼저 묻습니다',
    plan: '플랜: 읽기 · 조사만 하고 파일은 고치지 않습니다. 끝에 단계별 계획을 냅니다' };
  const PERM_LABEL = { ask: '묻기', plan: '플랜' };   // auto 는 두 언어 모두 'Auto' / 'Auto' in both languages
  const SECTIONS = [   // 환경 패널 섹션(제목은 두 언어 모두 영어, v2 = 2차 서버에서만) / environment panel sections (English titles in both languages, v2 = phase-2 servers only)
    { key: 'env', title: 'Environment', cls: 'ai365-ag-info' },
    { key: 'ctx', title: 'Context', cls: 'ai365-ag-ctxs' },
    { key: 'connectors', title: 'Connectors', cls: 'ai365-ag-conns', v2: true },
    { key: 'files', title: 'Files', cls: 'ai365-ag-files' },
    { key: 'changes', title: 'Changes', cls: 'ai365-ag-changes', v2: true },
    { key: 'outputs', title: 'Outputs', cls: 'ai365-ag-outputs', v2: true },
    { key: 'term', title: 'Terminal', cls: 'ai365-ag-term' },
    { key: 'tasks', title: 'Background tasks', cls: 'ai365-ag-tasks' },
  ];
  const HOOK_EVENT = { session_start: '세션 시작', user_prompt: '요청 받음', pre_tool: '도구 실행 전', post_tool: '도구 실행 뒤', stop: '턴 끝' };
  const TASK_ST = { running: 'run', done: 'ok', error: 'fail', stopped: 'stop' };   // 작업 행 상태 → 상태 점 / task-row status → state dot
  const CHANGE_CLS = { M: 'm', A: 'a', D: 'd', R: 'r', '?': 'u', '!': 'i' };   // git 상태 글자 → 클래스 / git status letter → class
  // 명령 출처 배지([한국어, 영어]; 전역 사전의 '스킬'은 복수형 Skills 라 짝으로 둔다. 훅 줄의 '훅'도 같은 이유로 Hook 짝을 쓴다(전역 '훅' = 관리 센터 탭 Hooks))
  // Command source badges ([KO, EN]; the global '스킬' maps to plural Skills, so pairs live here; the hook line's '훅' uses a Hook pair for the same reason, the global '훅' being the Admin Center tab 'Hooks')
  const SRC_LABEL = { builtin: ['내장', 'Built-in'], folder: ['폴더', 'Folder'], global: ['전역', 'Global'], skill: ['스킬', 'Skill'] };
  // 내 컴퓨터 폴더(계약 B2 · F): 상한은 서버 agentic_exec 와 같은 값 / folders on my computer (contract B2, F): caps match the server's agentic_exec
  const FS_DB = 'ai365_agentic_fs', FS_STORE = 'handles';
  const FS_MAX_BYTES = 10 * 1024 * 1024, FS_LIST_MAX = 500, FS_SCAN_MAX = 50000, FS_GREP_FILE = 5 * 1024 * 1024, FS_GREP_LINE = 300;
  const FS_GREP_DEFAULT = 200, FS_GREP_MAX = 1000, FS_GREP_MS = 30000, FS_VIEW_BYTES = 512 * 1024, FS_VIEW_CHARS = 100000, FS_PAR = 16;
  const FS_DOC = { pdf: true, docx: true, pptx: true, xlsx: true };   // 브라우저가 /extract 로 본문을 뽑는 문서 / documents the browser extracts through /extract
  // 4차(2026-12-22, 계약 4): 생각 깊이 라벨([한국어, 영어]; '자동'은 예약 범위 사전이 맡은 낱말이라 전역 사전에 넣지 않고 SRC_LABEL 처럼 짝으로 둔다) ·
  // 낱말 순서 · 승인 미리보기를 접는 줄 수 / Phase 4 (2026-12-22, contract 4): effort labels ([KO, EN]; '자동' belongs to the schedule-scoped
  // map, so the pairs live here like SRC_LABEL instead of the global dictionary), their order, and the line count past which a preview folds
  const EFFORT_LABEL = { auto: ['자동', 'Auto'], low: ['낮음', 'Low'], medium: ['보통', 'Medium'], high: ['높음', 'High'] };
  const EFFORT_ORDER = ['low', 'medium', 'high'];
  const PV_LINES = 12;
  // 4차 G: api() 가 보여 주는 문구(EN 은 사전) / phase 4 G: the wording api() shows (EN in the dictionary)
  const NET_FAIL = '서버에 연결하지 못했습니다. 서버가 켜져 있는지 확인해 주세요.';
  const NO_ROUTE = '서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.';
  const SERVER_FAIL = '서버에서 오류가 났습니다. 잠시 뒤 다시 시도해 주세요.';

  /* ── 도우미 / helpers ── */
  const esc = (typeof ai365Esc === 'function') ? ai365Esc : function (s) {
    return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  };
  function E(s) { return esc(s === null || s === undefined ? '' : s); }
  function own(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }   // 'constructor' 같은 이름이 걸리지 않게 / names like 'constructor' never match
  function T(ko) { return (typeof ai365T === 'function') ? ai365T(ko) : ko; }
  function isEn() { return typeof ai365CurrentLang === 'function' && ai365CurrentLang() === 'en'; }
  function acting() { return (typeof ai365ActingId === 'function') ? ai365ActingId() : ''; }
  // 4차: api() 의 세 문구(한국어 키로 담는다)만 보여 주는 때 번역한다. 서버 detail 은 사전과 우연히 같아도 그대로 둔다
  // Phase 4: only api()'s three phrases (stored as Korean keys) are translated on display; a server detail stays as it is even if it matches a dictionary key
  // 6차 마무리: 서버 detail 가운데 아는 서버 글(SRV · SRV_PAT)만 EN 에서 바꾼다(srvT) / phase 6 wrap-up: of the server details, only
  // known server text (SRV, SRV_PAT) changes on the English screen (srvT)
  function errT(m) { return (m === NET_FAIL || m === NO_ROUTE || m === SERVER_FAIL) ? T(m) : srvT(m); }
  function say(msg) { if (msg && typeof toast === 'function') toast(errT(msg)); }
  function noop() { /* 일부러 비움 / intentionally empty */ }
  // 이 클릭이 언어 토글에서 왔는지(전달 시점 경로 우선) / whether this click came from the language toggle (dispatch-time path first)
  function fromLangToggle(e) {
    const path = (e && typeof e.composedPath === 'function') ? e.composedPath() : [];
    for (let i = 0; i < path.length; i++) if (path[i] && path[i].id === 'ai365-lang-toggle') return true;
    const t = e && e.target;
    return !!(t && t.closest && t.closest('#ai365-lang-toggle'));
  }
  function cssq(s) { return (window.CSS && CSS.escape) ? CSS.escape(String(s)) : String(s).replace(/["\\]/g, '\\$&'); }

  function qs(params) {
    const parts = ['acting_user_id=' + encodeURIComponent(acting())];
    Object.keys(params || {}).forEach(function (k) { parts.push(k + '=' + encodeURIComponent(params[k] === null || params[k] === undefined ? '' : String(params[k]))); });
    return '?' + parts.join('&');
  }
  function sessUrl(id, tail) { return BASE + '/sessions/' + encodeURIComponent(id) + (tail || ''); }
  function withActing(extra) { return Object.assign({ acting_user_id: acting() }, extra || {}); }
  function detailOf(d) {
    if (!d) return '';
    if (typeof d.detail === 'string') return d.detail;
    if (Array.isArray(d.detail) && d.detail[0] && d.detail[0].msg) return String(d.detail[0].msg);   // FastAPI 검증 오류 / FastAPI validation errors
    return '';
  }
  // 4차 G: 모르는 주소(404 에 detail 이 없거나 'Not Found' = 옛 서버) · detail 없는 5xx 는 사람이 읽을 문구로, 서버가 준 detail 은 그대로
  // Phase 4 G: an unknown address (a 404 without a detail or with 'Not Found' = an older server) and a 5xx without a detail get readable
  // wording; a detail from the server stays as it is
  // 세 문구는 한국어 키 그대로 담고 그리는 때 T() 로 바꾼다(실패한 순간의 언어로 굳지 않게) / the three phrases stay Korean keys and are translated when drawn (not frozen in the language of the moment)
  function httpMsg(status, detail) {
    if (status === 404 && (!detail || detail === 'Not Found')) return NO_ROUTE;
    if (status >= 500 && !detail) return SERVER_FAIL;
    return detail || ('HTTP ' + status);
  }
  // 네트워크 실패(fetch 가 던짐)는 우리 문구로, status 없이 던진다(폴더 고르기 · 내 컴퓨터 폴더의 다시 보내기가 status 로 가른다)
  // A network failure (fetch threw) gets our wording and no status (folder picking and the browser-folder resend tell it apart by the status)
  function apiDone(res) {
    return res.json().catch(function () { return {}; }).then(function (d) {
      if (!res.ok) { const err = new Error(httpMsg(res.status, detailOf(d))); err.status = res.status; throw err; }
      return d;
    });
  }
  function apiFail() { throw new Error(NET_FAIL); }
  function api(url, method, body) {
    return fetch(url, { method: method || 'GET', headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined }).then(apiDone, apiFail);
  }
  // 5차(2026-12-26, 계약 5 C): 파일 바이트를 그대로 보낸다(배포 묶음 올리기). 응답 · 오류 문구는 api() 와 같다
  // Phase 5 (2026-12-26, contract 5 C): send file bytes as they are (the deploy bundle upload); answers and error wording as in api()
  function apiBytes(url, method, blob) {
    return fetch(url, { method: method || 'PUT', headers: { 'Content-Type': 'application/octet-stream' }, body: blob }).then(apiDone, apiFail);
  }

  // 서버 시각은 오프셋 없는 KST 벽시계 문자열이다(kst.js 가 있으면 그것을 쓴다) / server times are naive KST strings (kst.js when present)
  function parseTs(s) {
    if (!s) return null;
    if (typeof window.ai365KstParse === 'function') return window.ai365KstParse(s);
    const t = String(s), m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?/.exec(t);
    if (m && !/(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(t)) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0)) - 9 * 3600 * 1000);
    const d = new Date(t);
    return isNaN(d.getTime()) ? null : d;
  }
  function ago(s) {
    const d = parseTs(s);
    if (!d) return '';
    const en = isEn(), sec = Math.max(0, Math.round((Date.now() - d.getTime()) / 1000));
    if (sec < 60) return en ? 'now' : '방금';
    const min = Math.floor(sec / 60);
    if (min < 60) return en ? min + 'm' : min + '분';
    const h = Math.floor(min / 60);
    if (h < 24) return en ? h + 'h' : h + '시간';
    const day = Math.floor(h / 24);
    if (day < 7) return en ? day + 'd' : day + '일';
    return String(s).slice(5, 10);   // MM-DD(KST 문자열 그대로) / MM-DD straight from the KST string
  }
  function hm(s) { const m = /[T ](\d{2}:\d{2})/.exec(String(s || '')); return m ? m[1] : ''; }
  function fmtDur(ms) {
    ms = Number(ms);
    if (!isFinite(ms) || ms < 0) return '';
    const en = isEn();
    if (ms < 1000) return Math.round(ms) + 'ms';
    const s = ms / 1000;
    if (s < 10) return (Math.round(s * 10) / 10) + (en ? 's' : '초');
    if (s < 60) return Math.round(s) + (en ? 's' : '초');
    const m = Math.floor(s / 60), r = Math.round(s % 60);
    return en ? m + 'm ' + r + 's' : m + '분 ' + r + '초';
  }
  function fmtTokens(n) { n = Number(n); if (!isFinite(n) || n <= 0) return ''; return n >= 1000 ? (Math.round(n / 100) / 10) + 'k' : String(Math.round(n)); }
  function fmtSize(n) {
    n = Number(n);
    if (!isFinite(n) || n < 0) return '';
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (Math.round(n / 102.4) / 10) + ' KB';
    return (Math.round(n / 104857.6) / 10) + ' MB';
  }
  function baseName(p) { const s = String(p || '').replace(/[\\/]+$/, ''); const i = Math.max(s.lastIndexOf('\\'), s.lastIndexOf('/')); return i >= 0 ? s.slice(i + 1) : s; }
  function joinPath(dir, name) {
    const d = String(dir || ''), sep = (d.indexOf('\\') >= 0 || /^[A-Za-z]:/.test(d)) ? '\\' : '/';
    return d.replace(/[\\/]+$/, '') + sep + name;
  }
  function folderKey(f) { return String(f || '').replace(/[\\/]+$/, '').toLowerCase(); }
  // 긴 경로는 구분자 뒤에서만 줄을 바꾼다 / long paths wrap only after a separator
  function pathHtml(p) { return E(p).replace(/([\\/])/g, '$1<wbr>'); }
  function initial(t) { const ch = Array.from(String(t || '').trim())[0]; return ch ? ch.toUpperCase() : '?'; }
  function titleOf(s) { return (s && (s.title || baseName(s.folder) || s.id)) || ''; }

  /* ── EN 사전(정확히 일치하는 고정 문구만) / EN dictionary (fixed strings, exact match) ──
     정방향(KO→EN)만 넣는다: 이 셸은 언어 토글 때 스스로 다시 그리므로 역방향이 필요 없고, 흔한 영어 낱말(Model · Branch 등)을
     역방향에 넣으면 다른 화면의 영어 라벨이 한국어로 뒤집힐 수 있다. 이미 있는 키는 건드리지 않는다.
     Forward entries (KO→EN) only: the shell re-renders itself on a language toggle, so no reverse entry is needed, and putting
     common English words (Model, Branch, ...) into the reverse map could flip English labels on other screens. Existing keys stay. */
  const DICT = {
    '새 세션': 'New session', '세션 검색': 'Search sessions', '세션이 없습니다': 'No sessions yet', '검색 결과가 없습니다': 'No matching sessions',
    '승인 대기': 'Waiting for approval', '이전 세션': 'Previous session', '다음 세션': 'Next session', '세션 메뉴': 'Session menu',
    '폴더 보기': 'Show folder', '트랜스크립트': 'Transcript', '터미널': 'Terminal', '패널 접기': 'Hide panel', '패널 펴기': 'Show panel',
    '작업 폴더를 골라 새 세션을 시작하세요': 'Pick a working folder to start a new session',
    '에이전트가 작업 폴더 안에서 파일을 읽고 고치고 명령을 실행합니다.': 'The agent reads and edits files and runs commands inside the working folder.',
    '아직 대화가 없습니다. 아래 입력창에 맡길 작업을 적어 보세요.': 'No messages yet. Describe a task in the box below.',
    '세션 목록을 불러오지 못했습니다': 'Could not load the sessions', '세션을 불러오지 못했습니다': 'Could not load the session',
    '에이전트에게 맡길 작업을 적어 주세요': 'Describe a task for the agent',
    '실행 중에도 보낼 수 있습니다. 지금 작업이 끝나면 이어서 처리합니다': 'You can send while it runs. It is handled after the current task',
    '권한 모드': 'Permission mode', '모델': 'Model', '대기 중': 'Queued',
    '대기열에 넣었습니다. 지금 작업이 끝나면 이어서 처리합니다.': 'Queued. It runs after the current task.',
    '실행 중…': 'Running…', '승인을 기다리는 중': 'Waiting for approval', '계속할지 기다리는 중': 'Waiting for you to continue',
    '실행 실패': 'Failed', '작업 중…': 'Working…', '실행을 중단했습니다': 'Run stopped', '오류로 멈췄습니다': 'Stopped by an error',
    '출력이 길어 가운데를 줄였습니다': 'The output was long, so the middle was trimmed', '내용이 길어 앞부분만 보여 줍니다': 'Long content, showing the beginning only',
    '백그라운드 작업': 'Background task', '출력 없음': 'No output',
    '거부': 'Deny', '이 세션에서 항상 허용': 'Always allow in this session', '계속': 'Continue', '멈추기': 'Stop here', '계속할까요?': 'Continue?',
    '허용함': 'Allowed', '거부함': 'Denied', '이 세션에서 항상 허용함': 'Always allowed in this session', '계속함': 'Continued', '멈춤': 'Stopped',
    '차단 목록에 있는 명령입니다': 'This command is on the deny list', '허용 폴더 밖의 경로입니다': 'This path is outside the allowed folders',
    '묻기 모드라 승인이 필요합니다': 'Ask mode needs your approval', '스텝 또는 시간 예산을 다 썼습니다': 'The step or time budget is used up',
    'Auto 모드에서는 안전 목록 밖의 명령이라 승인이 필요합니다': 'Auto mode asks for commands outside the safe list',
    '승인이 필요합니다': 'Approval needed',
    '작업 폴더': 'Working folder', '추가 폴더': 'Extra folders', '브랜치': 'Branch', 'git 저장소 아님': 'Not a git repository',
    '컨텍스트 사용률': 'Context used', '세션을 고르면 여기에 표시됩니다': 'Shown here once a session is open',
    '폴더를 불러오지 못했습니다': 'Could not load the folder', '빈 폴더': 'Empty folder', '폴더가 아닙니다': 'Not a folder',
    '이 세션에서 실행한 명령이 없습니다': 'No commands run in this session yet', '실행 중인 작업이 없습니다': 'No running tasks',
    '트랜스크립트로': 'Back to transcript', '이진 파일이라 미리 볼 수 없습니다': 'Binary file, no preview', '파일을 불러오지 못했습니다': 'Could not load the file',
    '허용 폴더 안의 경로만 쓸 수 있습니다': 'Only paths inside the allowed folders can be used', '제목 (선택)': 'Title (optional)',
    '비우면 폴더 이름을 씁니다': 'Leave blank to use the folder name', '작업 폴더를 적어 주세요': 'Enter a working folder',
    'Auto: 읽기 · 검색 · 편집과 안전 목록의 명령은 바로 하고, 그 밖의 명령 · 삭제 · 폴더 밖 경로는 묻습니다': 'Auto: reads, searches, edits and safe-list commands run at once; other commands, deletions and outside paths ask first',
    '묻기: 편집과 명령을 모두 먼저 묻습니다': 'Ask: every edit and command asks first',
    '세션 이름 바꾸기': 'Rename session', '이름을 적어 주세요': 'Enter a name', '세션 삭제': 'Delete session',
    '이 세션을 삭제할까요? 트랜스크립트도 함께 지워집니다.': 'Delete this session? Its transcript is deleted too.',
    '실행 중이면 먼저 중단합니다.': 'A running session is stopped first.', '세션을 삭제했습니다.': 'Session deleted.',
    // 2차 · 3차(계약 2 H 절) / phases 2 and 3 (contract 2, section H)
    '실행 중에도 보낼 수 있습니다. 다음 단계 사이에 끼워 넣습니다': 'You can send while it runs. It goes in before the next step',
    '일치하는 명령이 없습니다': 'No matching commands', '명령을 불러오지 못했습니다': 'Could not load the commands',
    '끼워 넣음': 'Steered', '전달 대기': 'Pending', '플랜': 'Plan',
    '플랜: 읽기 · 조사만 하고 파일은 고치지 않습니다. 끝에 단계별 계획을 냅니다': 'Plan: reads and researches only, never edits files; ends with a step-by-step plan',
    'Auto 모드에서도 바깥으로 보내는 MCP 도구는 승인이 필요합니다': 'Outward MCP tools ask even in Auto mode',
    '이 폴더의 훅(.ai365/hooks.json)을 이 세션에서 실행해도 될지 확인합니다': "Confirm running this folder's hooks (.ai365/hooks.json) in this session",
    '이 시점으로 되돌리기': 'Restore to this point', '이 시점으로 되돌릴까요?': 'Restore to this point?', '되돌리기': 'Restore',
    '이 메시지를 보내기 전 상태로 작업 폴더의 파일을 되돌립니다. 그 뒤에 바뀐 내용은 사라집니다(무시된 파일은 그대로 둡니다).': 'The working folder goes back to how it was before this message. Changes made after it are lost (ignored files stay as they are).',
    '체크포인트로 되돌렸습니다': 'Restored to the checkpoint',
    '플랜 모드': 'Plan mode', '계획대로 실행': 'Run the plan', '플랜 모드 유지': 'Stay in plan mode', '위 계획대로 진행해줘': 'Go ahead with the plan above',
    '지시 내용': 'Prompt', '서브에이전트 결과': 'Subagent result', '아직 도구를 쓰지 않았습니다': 'No tool calls yet',
    '세션 시작': 'Session start', '요청 받음': 'Prompt received', '도구 실행 전': 'Before a tool', '도구 실행 뒤': 'After a tool', '턴 끝': 'Turn end',
    '차단함': 'Blocked', '시간 초과': 'Timed out', '이유': 'Reason',
    '컨텍스트 압축': 'Context compacted', '대화 기록': 'History', '이번 작업': 'This task',
    '완료 알림을 보냈습니다': 'Completion notice sent', '완료 알림을 보내지 못했습니다': 'Could not send the completion notice',
    '관리 센터 › API · MCP 연결에 등록된 MCP 도구가 없습니다': 'No MCP tools are registered in Admin Center › API · MCP connections',
    '연결 도구를 불러오지 못했습니다': 'Could not load the connectors', '읽기 전용': 'Read only', '외부 실행': 'Action',
    '고른 도구만 이 세션의 에이전트가 씁니다': 'The agent in this session uses only the checked tools',
    'git 저장소가 아닙니다': 'Not a git repository', '변경 사항이 없습니다': 'No changes', '변경 사항을 불러오지 못했습니다': 'Could not load the changes',
    '체크포인트 만들기': 'Create checkpoint', '커밋': 'Commit', '마지막 체크포인트': 'Last checkpoint', '이진': 'Binary',
    '체크포인트를 만들었습니다': 'Checkpoint created', '실행 중에는 쓸 수 없습니다': 'Not available while running',
    '변경 사항 커밋': 'Commit changes', '작업 폴더의 변경 사항을 모두 스테이징해 커밋합니다.': 'Stages every change in the working folder and commits it.',
    '커밋 메시지': 'Commit message', '커밋 메시지(한국어 / English)': 'Commit message (Korean / English)', '메시지 제안': 'Suggest a message',
    '커밋 메시지를 적어 주세요': 'Enter a commit message', '커밋했습니다': 'Committed', '제안을 받지 못했습니다': 'Could not get a suggestion',
    '이진 파일이라 비교할 수 없습니다': 'Binary file, no diff', '변경 내용이 길어 앞부분만 보여 줍니다': 'Long diff, showing the beginning only',
    '표시할 변경이 없습니다': 'No changes to show', '변경을 불러오지 못했습니다': 'Could not load the diff',
    '이 세션이 만든 파일이 없습니다': 'No files from this session yet', '새로 만듦': 'Created', '수정됨': 'Modified', '지워짐': 'Deleted',
    '내려받기': 'Download', '산출물을 불러오지 못했습니다': 'Could not load the outputs', '산출물': 'Outputs',
    '완료 알림 켜기': 'Turn on completion notices', '완료 알림 끄기': 'Turn off completion notices',
    '완료 알림을 켰습니다': 'Completion notices on', '완료 알림을 껐습니다': 'Completion notices off', '새 활동': 'New activity',
    // 적대 검토 반영(2026-10-19) / adversarial review fixes (2026-10-19)
    '이미 정리된 체크포인트입니다': 'This checkpoint has already been cleaned up', '전달되지 않음': 'Not delivered',
    '사용할 수 없음': 'Unavailable', '관리 센터에서 지웠거나 끈 도구입니다. 이 세션 설정에는 그대로 남겨 둡니다': 'Removed or turned off in the Admin Center; kept in this session as is',
    '내려받지 못했습니다': 'Could not download', '슬래시 명령': 'Slash commands',
    // 폴더 고르기 · 규칙 범위(2026-10-19) / folder picking and rule scopes (2026-10-19)
    '찾아보기…': 'Browse…', '서버 폴더에서 고르기': 'Pick from server folders',
    '폴더 선택 창을 열었습니다. 창이 보이지 않으면 작업 표시줄을 확인하세요': 'The folder window is open. If you cannot see it, check the taskbar',
    '허용 폴더 밖입니다. 관리 센터 › Agentic 설정에서 추가하세요': 'Outside the allowed folders. Add it in Admin Center › Agentic settings',
    '이미 폴더 선택 창이 열려 있습니다': 'A folder window is already open',
    '폴더 고르기': 'Choose a folder', '이 폴더 선택': 'Select this folder', '위로': 'Up', '처음으로': 'Top', '드라이브': 'Drives',
    '하위 폴더가 없습니다': 'No subfolders', '폴더가 많아 500개까지만 보여 줍니다': 'Showing the first 500 folders',
    '작업 폴더 선택': 'Choose a working folder', '추가 폴더 선택': 'Choose an extra folder', '추가 폴더…': 'Extra folders…',
    '에이전트가 작업 폴더 밖에서도 읽고 고칠 수 있는 폴더입니다. 허용 폴더 안에서만 고를 수 있습니다.': 'Folders the agent may also read and edit outside the working folder. Only folders inside the allowed folders can be chosen.',
    '추가 폴더가 없습니다': 'No extra folders', '이미 목록에 있는 폴더입니다': 'This folder is already in the list',
    // 내 컴퓨터 폴더(2026-10-20, 계약 F4). {name} · {n} 은 그리는 때 채운다 / folders on my computer (contract F4); {name} and {n} are filled when drawn
    '내 컴퓨터 폴더 열기…': 'Open a folder on my computer…', '내 컴퓨터 폴더 열기': 'Open a folder on my computer',
    '브라우저로 내 컴퓨터의 폴더를 고릅니다. 에이전트가 그 폴더 안의 파일을 읽고 고칩니다(명령 실행 없음).': 'Pick a folder on your computer in the browser. The agent reads and edits the files in it (no commands).',
    '또는 서버 폴더': 'Or a server folder', '서버 폴더로 새 세션': 'New session on a server folder',
    // 원인은 대개 비보안 http 원점이다(적대 검토 2026-10-20) / usually an insecure http origin (review 2026-10-20)
    '이 브라우저 · 주소에서는 내 컴퓨터 폴더 열기를 쓸 수 없습니다(Edge · Chrome 의 https 또는 localhost 에서만)': 'Folders on your computer cannot be opened in this browser or at this address (Edge or Chrome over https or localhost only)',
    '이 서버에서는 내 컴퓨터 폴더 세션을 쓸 수 없습니다': 'This server does not allow sessions on a folder on your computer',
    '내 컴퓨터': 'My computer', '내 컴퓨터(브라우저)': 'My computer (browser)', '연결됨': 'Connected', '연결 안 됨': 'Not connected', '허용 필요': 'Permission needed',
    '폴더 다시 연결…': 'Reconnect folder…',
    "세션 폴더 '{folder}' 과 이름이 다른 폴더입니다: {name}. 이 폴더를 연결할까요?": "This folder's name differs from the session folder '{folder}': {name}. Connect this folder?",
    "이 세션의 폴더 '{name}' 을(를) 이 브라우저에서 다시 열어 주세요": "Open this session's folder '{name}' again in this browser",
    "폴더 '{name}' 접근을 허용해 주세요": "Allow access to the folder '{name}'", '폴더 접근이 거부되었습니다': 'Folder access was denied',
    '에이전트가 폴더를 기다리고 있습니다({n})': 'The agent is waiting for the folder ({n})', '폴더 열기': 'Open folder',
    '미리 볼 수 없습니다': 'No preview', '폴더 선택 창을 열지 못했습니다': 'Could not open the folder window',
    // 4차(2026-12-22, 계약 4). '다시 시도' · '취소' · '접기'는 전역 사전에 이미 있다(Retry · Cancel · Collapse). {n} 은 그리는 때 채운다
    // Phase 4 (2026-12-22, contract 4). '다시 시도', '취소' and '접기' already exist globally (Retry, Cancel, Collapse); {n} is filled when drawn
    '서버에 연결하지 못했습니다. 서버가 켜져 있는지 확인해 주세요.': 'Could not reach the server. Check that the server is running.',
    '서버가 이 기능을 아직 모릅니다. 서버를 다시 켠 뒤 시도해 주세요.': 'The server does not know this feature yet. Restart the server and try again.',
    '서버에서 오류가 났습니다. 잠시 뒤 다시 시도해 주세요.': 'The server ran into an error. Try again in a moment.',
    '연결이 끊겨 다시 연결하는 중…': 'Connection lost. Reconnecting…',
    '마지막 요청 다시 시도': 'Retry the last request', '생각 깊이': 'Thinking depth',
    '변경 미리보기': 'Change preview', '새 파일': 'New file', '펼치기 ({n}줄)': 'Expand ({n} lines)', '미리보기 접기': 'Collapse the preview',
    // '이 규칙 취소'의 EN 은 보이는 버튼 글(Cancel)을 담는다(이름에 보이는 글이 들어가게) / the EN carries the visible button text (Cancel), so the name contains it
    '허용 규칙': 'Allow rules', '이 규칙 취소': 'Cancel this rule', '이 세션은 지워졌습니다': 'This session was deleted',
    // 서버가 status 의 note 로 쓰는 고정 문구(app/agentic_runner.py · app/agentic_store.py). 모르는 note 는 그대로 보인다
    // Fixed phrases the server writes as a status note (app/agentic_runner.py, app/agentic_store.py); an unknown note shows as it is
    '사용자가 중단했습니다': 'Stopped by the user', '서버가 다시 시작되어 중단됨': 'Stopped by a server restart', '예산 한도에서 멈췄습니다': 'Stopped at the budget limit',
    '거절된 호출이 반복되어 멈췄습니다': 'Stopped after repeated refused calls', '모델이 응답하지 못했습니다': 'The model did not respond',
    // 5차(2026-12-26, 계약 5 F): 배포 대화 상자. {n} · {name} · {done} · {total} · {size} 는 그리는 때 채운다. '이름' · '설명' · '삭제' · '위로' · '버전' ·
    // '웹 검색' · '닫기' 는 전역 사전에 이미 있다 / phase 5 (contract 5 F): the deploy dialog; placeholders are filled when drawn and the
    // shared words (name, description, delete, up, version, web search, close) already exist globally
    '배포': 'Deploy', '이 폴더를 에이전트로 배포합니다': 'Deploy this folder as an agent', '에이전트 배포': 'Deploy agent',
    '이 폴더를 에이전트로 묶어 AI Agent 에 배포합니다. 배포한 판은 고정되고, 다시 배포해야 바뀝니다.': 'Packs this folder as an agent and deploys it to AI Agent. A deployed version stays fixed until you deploy again.',
    '묶음을 만드는 중…': 'Packing the folder…', '파일 {done} / {total}': 'Files {done} / {total}', '양식을 채우는 중…': 'Filling in the form…',
    '파일 {n}개 · {size}': 'Files: {n} · {size}', '거른 파일 {n}개': 'Skipped: {n}', '거른 파일 보기': 'Show skipped files', '거른 파일 접기': 'Hide skipped files',
    '제외 폴더': 'Excluded folder', '5MB 초과': 'Over 5 MB', '300개 초과': 'Over 300 files', '전체 30MB 초과': 'Over 30 MB in total',
    '읽지 못함': 'Could not read', '파일이 많아 2,000개까지만 살펴봤습니다': 'Too many files; only the first 2,000 were checked',
    // 수정 라운드(2026-12-27): 거른 이유 통일 문구 · 들어가는 파일 · 경고 줄 · 닫기 확인 · 새 판으로 바꾸기 / the fix round: the unified skip
    // reason, the included list, warning lines, the close confirmation and switching to a newer version
    '비밀 파일은 넣지 않습니다': 'Secret files are left out', '그 밖 {n}개': '{n} more',
    '들어가는 파일 보기': 'Show included files', '들어가는 파일 접기': 'Hide included files',
    '지시문 파일(.ai365/agent.md)이 없습니다': 'No instruction file (.ai365/agent.md) was found',
    '고친 내용이 사라집니다. 닫을까요?': 'Your edits will be lost. Close anyway?',
    '이 판으로 바꾸기': 'Switch to this version', '{n}판으로 바꿀까요?': 'Switch to version {n}?', '{n}판으로 바꿨습니다': 'Switched to version {n}',
    '(메모 없음)': '(no note)',
    '지금 {n}판 · 배포 중': 'Version {n} · Live', '지금 {n}판 · 내림': 'Version {n} · Unpublished', '아직 배포 전': 'Not deployed yet',
    '배포 탭': 'Deploy tab', '버전 탭': 'Versions tab',
    '자주 쓰는 요청 버튼': 'Quick request buttons', '버튼 이름': 'Button label', '누르면 보낼 요청': 'Request sent on click', '버튼 추가': 'Add button',
    '아래로': 'Down', '버튼 {i} 위로': 'Move button {i} up', '버튼 {i} 아래로': 'Move button {i} down', '버튼 {i} 삭제': 'Delete button {i}',
    '쓸 도구': 'Tools', '웹 검색과 웹 페이지 읽기': 'Searches the web and reads web pages', '내 폴더': 'My folder',
    '쓰는 사람이 연 폴더의 파일을 읽고 씁니다': 'Reads and writes files in the folder the user opens', '폴더가 필요한가요': 'Folder requirement',
    '필요 없음': 'Not needed', '열 수 있음': 'Optional', '꼭 필요': 'Required', '연결 도구': 'Connectors', '코드 실행': 'Run code',
    '서버에 격리 실행 환경이 없습니다': 'The server has no isolated runtime', '격리된 실행 환경에서 코드를 실행합니다': 'Runs code in an isolated runtime',
    '변경 메모': 'Change note', '이번 판에서 바뀐 점': 'What changed in this version', '써 보기': 'Try it',
    '버튼 이름과 요청을 모두 적어 주세요': 'Fill in both the label and the request of every button',
    '배포했습니다': 'Deployed', "'{name}' {n}판을 배포했습니다. 이제 AI Agent 에서 모두가 쓸 수 있습니다.": "Deployed version {n} of '{name}'. Everyone can use it in AI Agent now.",
    'AI Agent 에서 보기': 'View in AI Agent', '{n}판': 'v{n}', '현재': 'Current', '이 판으로 되돌리기': 'Roll back to this version',
    '{n}판으로 되돌릴까요?': 'Roll back to version {n}?', '새 대화부터 이 판을 씁니다. 이미 시작한 대화는 그 판 그대로입니다.': 'New conversations use this version. Conversations already started keep their version.',
    '{n}판으로 되돌렸습니다': 'Rolled back to version {n}', '배포 내리기': 'Unpublish', '다시 올리기': 'Publish again',
    '배포를 내렸습니다': 'Unpublished', '다시 올렸습니다': 'Published again', '배포한 판이 없습니다': 'No deployed versions yet',
    '버전을 불러오지 못했습니다': 'Could not load the versions', '써 보기 대화를 만들지 못했습니다': 'Could not start the trial conversation',
    // 6차(2026-12-27, 계약 6 · 덧붙임). {n} · {k} · {label} · {names} · {path} · {size} · {max} 는 그리는 때 채운다. '보내기' · '다음' · '모두 해제' ·
    // '결과' · '진행 중' 은 전역 사전에 이미 있다 / phase 6 (contract 6 and its addenda); placeholders are filled when drawn, and '보내기',
    // '다음', '모두 해제', '결과' and '진행 중' already exist globally
    '끝내기 전 확인': 'Before finishing', '{n}번째': 'attempt {n}',
    '하겠다는 말로 끝나서 이어서 진행합니다': 'the answer only said it would act, so the work goes on',
    '하겠다는 말로 끝났지만 해결하지 못했습니다': 'the answer only said it would act, and this was not resolved',
    '만들었다고 한 파일이 없어 다시 확인합니다': 'a file the answer says it made is missing, so it checks again',
    '만들었다고 한 파일이 없지만 해결하지 못했습니다': 'a file the answer says it made is missing, and this was not resolved',
    '근거가 될 도구 결과가 없어 다시 확인합니다': 'no tool result backs the answer, so it checks again',
    '근거가 될 도구 결과가 없지만 해결하지 못했습니다': 'no tool result backs the answer, and this was not resolved',
    '남은 할 일이 있어 이어서 진행합니다': 'to-dos are left, so the work goes on', '남은 할 일이 있지만 해결하지 못했습니다': 'to-dos are left, and this was not resolved',
    '다시 확인합니다': 'it checks again', '해결하지 못했습니다': 'this was not resolved',
    '에이전트가 묻습니다': 'The agent asks', '선택지': 'Options', '직접 입력': 'Your own answer', '답한 내용': 'Your answer',
    '중단되어 닫힌 질문입니다': 'Closed because the run stopped', '답이 없어 닫힌 질문입니다': 'Closed without an answer',
    '이미 답했거나 닫힌 질문입니다. 최신 상태를 불러왔습니다': 'This question was already answered or closed. The latest state was loaded',
    '답을 기다리는 중': 'Waiting for your answer', '{label} 로 답함': 'answered by {label}', '답한 모델': 'Answered by',
    '모델 응답이 늦어 다음 모델로 넘어갑니다': 'The model is slow to answer, so the next model takes over',
    '시험 {n}개 중 {k}개 통과': '{k} of {n} tests passed', '시험 {n}개 중 {k}개 실패': '{k} of {n} tests failed', '아직 시험하지 않았습니다': 'Not tested yet',
    '채점': 'Scores', '시험': 'Test', '확인 항목': 'Check', '근거': 'Evidence', '물어야 했던 것': 'Would have asked', '만든 파일': 'Files made',
    '확인 항목이 없습니다': 'No checks', '시험 결과': 'Test result',
    '{done} / {total} 끝남': '{done} of {total} done',   // '할 일 목록' 은 전역 사전(Task list) / '할 일 목록' is in the global dictionary (Task list)
    '그림 붙이기': 'Attach images', '그림 빼기': 'Remove image', '붙인 그림': 'Attached images', '보낸 그림': 'Sent images', '그림 {n}장': 'Images: {n}',
    '그림은 4장까지 붙일 수 있습니다': 'Up to 4 images can be attached', '4MB 를 넘는 그림은 붙일 수 없습니다: {names}': 'Images over 4 MB cannot be attached: {names}',
    '그림 파일만 붙일 수 있습니다(png · jpeg · webp · gif): {names}': 'Only image files can be attached (png, jpeg, webp, gif): {names}',
    '그림을 읽지 못했습니다: {names}': 'Could not read the images: {names}', '그림과 함께 보낼 내용을 적어 주세요': 'Write what to send with the images',
    '1단계: 넣을 파일 고르기': 'Step 1: choose the files', '2단계: 양식': 'Step 2: the form', '파일을 살펴보는 중…': 'Looking through the files…',
    '추천대로': 'As suggested', '모두 선택': 'Select all', '이전 단계': 'Back', '추천': 'Suggested',
    '넣을 파일을 하나 이상 고르세요': 'Choose at least one file', '파일이 너무 많습니다({n}개, {max}개까지)': 'Too many files ({n}; up to {max})',
    '전체 크기가 너무 큽니다({size}, {max}까지)': 'Too large in total ({size}; up to {max})',
    '지시문 파일({path})이 선택에 없습니다. 에이전트가 할 일을 알 수 없습니다': 'The instruction file ({path}) is not selected. The agent will not know its job',
    '추천을 받지 못했습니다. 넣을 파일을 직접 고르세요': 'No suggestion came back. Choose the files yourself',
    '{name} 펼치기': 'Expand {name}', '{name} 접기': 'Collapse {name}',
    '시험 결과는 넣지 않습니다': 'Test results are left out',   // 6차 G 후속 전 서버의 거른 이유(지금은 '시험 파일은 넣지 않습니다') / an older server's reason
    // 6차 마무리(2026-12-27): 검사 이름 둘 · 질문이 기다릴 때 입력줄 안내 / phase 6 wrap-up: two check names and the composer hint while a question waits
    '답 글이 비어 다시 확인합니다': 'the answer was empty, so it checks again', '답 글이 비었지만 해결하지 못했습니다': 'the answer was empty, and this was not resolved',
    '시험 없이 끝내려 해서 시험부터 합니다': 'it tried to finish without a test, so the test comes first',
    '시험 없이 끝내려 했지만 해결하지 못했습니다': 'it tried to finish without a test, and this was not resolved',
    '근거 없는 단정이 있어 답을 다시 씁니다': 'the answer made an unsupported claim, so it is rewritten',
    '근거 없는 단정이 있지만 해결하지 못했습니다': 'the answer made an unsupported claim, and this was not resolved',
    '질문에 답을 입력하세요': 'Type your answer to the question',
    // 승인 사유 git_config(REASON) / the approval reason git_config (REASON)
    '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다': "Asking because this repository's config has unverified entries",
  };

  /* ── 6차 마무리(2026-12-27): 서버가 보내는 글의 EN / phase 6 wrap-up: English for the text the server sends ──
     서버 글은 한국어로 와서 그대로 담고, EN 화면에서 그리는 때만 바꾼다(KO 화면은 서버 글 그대로). SRV = 서버의 고정 문구와 {자리}가 있는
     문구(사전에도 넣는다, 글자는 app/ 의 상수 그대로), SRV_PAT = 숫자 · 이름이 채워져 오는 서버 글을 알아보는 정규식 → SRV 의 {자리} 문구 + 값
     (fmtT), ANS_PAT = 답 말풍선에서 알아보는 서버 글(모델 대신 낸 글 · git 끔 알림 · 시험 줄)만. 알아보지 못한 글은 그대로 보인다.
     쓰는 곳: status note · 중단 줄 note · 배포 경고 · 거른 이유(noteT, 종전처럼 사전 전체 + 서버 글), 오류 줄 · api 오류 · 실패한 도구 결과 ·
     승인 카드 note(srvT, SRV 에 있는 서버 글만), 답 말풍선(ansT). 괄호 안의 이름(키 · 경로 · 모델 이름)은 번역하지 않는다.
     Server text arrives in Korean, is kept as is and only changes when drawn on the English screen (the Korean screen shows the
     server's text). SRV = the server's fixed phrases and its phrases with {slots} (also added to the dictionary; the wording is the
     app/ constants as written); SRV_PAT = regexes that recognise server text arriving with numbers or names filled in → an SRV
     phrase with slots plus values (fmtT); ANS_PAT = the server texts recognised inside answer bubbles only (stand-ins for a model
     answer, the git-off notice, test lines). Anything not recognised shows as it is. Used by status notes, stop-marker notes, deploy
     warnings and skip reasons (noteT: the whole dictionary as before plus server text), error lines, api errors, failed tool
     results and approval-card notes (srvT: server text in SRV only) and answer bubbles (ansT). Names inside parentheses (keys,
     paths, model names) are never translated. */
  const SRV_HINT = '모양: [{"name": "시험 이름", "prompt": "요청 한 문장", "files": ["이 폴더 기준 경로"], "expect": ["확인할 것 한 줄", …]}] (시험 1~3개, expect 는 시험마다 1~10줄)';
  const SRV = {
    // 모델 · 턴 끝(app/agentic_runner.py) / models and turn ends
    '모델을 쓸 수 없어 다음 모델로 넘어갑니다': 'The model is unavailable, so the next model takes over',
    '{floor} 의 무료 할당량이 소진되어 {model} 로 답합니다': 'The free quota of {floor} is used up, so {model} answers',
    '모델이 혼잡해 기다리는 중입니다 (다시 시도 {n}번째)': 'The model is busy, so it waits to retry (attempt {n})',
    '모델이 계속 혼잡합니다. 잠시 뒤 다시 시도하세요': 'The model is still busy. Try again in a moment',
    '모델의 사용 할당량이 소진됐습니다. {at} 뒤에 다시 시도하세요': "The model's usage quota is used up. Try again after {at}",
    '모델의 사용 할당량이 소진됐습니다. 나중에 다시 시도하세요': "The model's usage quota is used up. Try again later",
    '거절된 호출이 반복되어 멈췄습니다': 'Stopped after repeated refused calls',   // 사전과 같은 글(오류 줄에도 온다) / as in the dictionary (error lines too)
    '실행하지 않음': 'Not run',
    '{name} 은(는) 지금 쓸 수 있는 도구가 아닙니다(이번 요청에 선언되지 않았습니다). 선언된 도구만 부르세요': '{name} is not a tool available now (it was not declared for this request). Call only declared tools',
    '모델이 답 글 없이 멈췄습니다(도구 {n}회 실행). 실제로 된 일은 위 실행 기록에서 확인해 주세요.': 'The model stopped without writing an answer ({n} tool runs). Check what was actually done in the run record above.',
    '답을 만들지 못했습니다. 요청을 조금 더 구체적으로 적어 주세요.': 'No answer was made. Try writing the request a little more specifically.',
    '보는 화면이 없어 승인을 닫았습니다': 'Closed because no screen was watching',
    // 되묻기(app/agentic_ask.py) / asking the user
    '답을 받아 이어서 진행합니다': 'Got the answer, carrying on', '답을 받지 못했습니다': 'No answer came back', '질문하지 못함': 'Could not ask',
    '이번 턴에는 더 물을 수 없습니다. 지금까지의 답으로 진행하거나 가정을 적으세요': 'No more questions can be asked in this turn. Carry on with the answers so far or write down the assumptions',
    '질문은 한 번에 하나만 할 수 있습니다. 앞 질문의 답을 본 뒤 필요하면 다시 물으세요': 'Only one question can be asked at a time. Ask again after seeing the answer to the previous one if needed',
    '서브에이전트에서는 쓸 수 없는 도구입니다(사용자에게 묻기 · 할 일 목록은 맨 위 에이전트만 씁니다). 필요한 것은 결과 글에 적으세요': 'This tool is not available in a subagent (only the top-level agent asks the user and keeps the to-do list). Write what you need in the result text',
    // git(app/agentic_git.py ask_note · off_note, agentic_tools.py git_verdict, agentic_runner.py _ask · _git_off_notice)
    '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다{keys}': "Asking because this repository's config has unverified entries {keys}",
    '이 저장소가 허용 폴더 밖을 가리키는 부분이 있어 묻습니다{keys}': 'Asking because parts of this repository point outside the allowed folders {keys}',
    '이 저장소의 설정을 확인하지 못해 묻습니다': "Asking because this repository's config could not be checked",
    '이 폴더의 git 저장소에 확인되지 않은 설정이 있어({names}) 이 세션에서는 체크포인트 · 변경 목록 · 되돌리기 · 커밋을 끕니다. git 명령은 실행할 때마다 승인을 받습니다.': "This folder's git repository has unverified settings ({names}), so checkpoints, the change list, restore and commit are off in this session. Every git command asks for approval.",
    // 메시지 보내기(app/agentic_api.py · agentic_runner.prepare_images · agentic_docs) / sending a message
    '보낸 내용이 너무 큽니다(그림은 4장까지, 한 장 4MB 까지)': 'Too much was sent (up to 4 images, 4 MB each)',
    'Content-Length 가 올바르지 않습니다': 'The Content-Length is not valid', '명령에는 그림을 붙일 수 없습니다': 'Images cannot be attached to a command',
    '그림 형식은 png · jpeg · webp · gif 만 붙일 수 있습니다: {name}': 'Only png, jpeg, webp and gif images can be attached: {name}',
    '그림 내용이 비어 있습니다: {name}': 'The image is empty: {name}', '그림 하나는 4MB 까지입니다: {name}': 'Each image can be up to 4 MB: {name}',
    '그림 내용(base64)이 올바르지 않습니다: {name}': 'The image data (base64) is not valid: {name}',
    '{name}: 그림이 너무 큽니다({w}×{h}픽셀, {max}만 픽셀까지)': '{name}: the image is too large ({w}×{h} pixels; up to {max} pixels)',
    '{name}: 그림이 너무 큽니다({max}만 픽셀까지)': '{name}: the image is too large (up to {max} pixels)',
    '{name}: 그림 파일이 아니거나 지원하지 않는 형식입니다(png · jpg · gif · webp · bmp)': '{name}: not an image file, or not a supported type (png, jpg, gif, webp, bmp)',
    '{name}: 그림 크기를 알 수 없습니다(손상된 파일일 수 있습니다)': '{name}: the image size is unknown (the file may be damaged)',
    '{name}: 그림을 열 수 없습니다(손상된 파일일 수 있습니다)': '{name}: the image cannot be opened (the file may be damaged)',
    '{name}: 그림을 줄여도 너무 큽니다': '{name}: the image is too large even when shrunk',
    // 배포(app/agents_api.py · agents_store.py) / deploying
    '시험 파일은 넣지 않습니다': 'Test files are left out', '없는 파일': 'Missing file',
    '내 컴퓨터 폴더 세션은 화면이 폴더를 살펴봅니다': 'For a folder on your computer, this screen looks through the folder',
    '원격에서는 서버 폴더 세션을 살펴볼 수 없습니다': 'A server folder session cannot be looked through remotely',
    '세션 폴더가 없습니다': 'The session folder does not exist', '서버의 데이터 폴더는 에이전트로 묶을 수 없습니다': "The server's data folder cannot be packed as an agent",
    '에이전트 대화는 묶을 수 없습니다': 'An agent conversation cannot be packed',
    '고른 파일을 하나도 넣지 못했습니다. 폴더가 바뀌었으면 닫고 다시 살펴보세요': 'None of the chosen files could go in. If the folder changed, close this and look through it again',
    '고른 파일 {n}개를 넣지 못했습니다. 거른 파일에서 이유를 보세요': '{n} chosen files could not go in. See the skipped files for the reasons',
    '넣을 수 없는 파일입니다({why}): {path}': 'This file cannot go in ({why}): {path}',
    '폴더는 넣을 수 없습니다. 파일 경로를 고르세요: {path}': 'A folder cannot go in. Choose file paths: {path}',
    // 에이전트 시험(app/agentic_agent_test.py) / the agent test
    '에이전트 시험 중: {name} ({i}/{n})': 'Testing the agent: {name} ({i}/{n})', '에이전트 시험을 마쳤습니다': 'The agent test is done',
    '시험 정의 없음': 'No test definitions', '시험 정의 오류': 'Test definition error', '없는 시험': 'No such test', '시험 실행 오류': 'Test run error',
    '시간 한도': 'Time limit', '시험 시간 한도에 닿아 멈췄습니다': 'Stopped at the test time limit',
    '예산 한도에서 멈췄습니다': 'Stopped at the budget limit', '플랜 모드': 'Plan mode',   // 사전과 같은 글 / as in the dictionary
    '플랜 모드에서는 시험을 돌릴 수 없습니다(시험은 결과 파일을 만듭니다). Auto 모드로 바꾼 뒤 다시 부르세요': 'Tests cannot run in plan mode (a test makes result files). Switch to Auto mode and call it again',
    '시험 {n}개 중 {k}개 통과 · {m}개 통과하지 못함': '{k} of {n} tests passed · {m} did not pass',
    '{file} 이 없습니다. agent-builder 절차 5단계대로 시험을 1~3개 정해 이 모양으로 쓴 뒤 다시 부르세요:\n{shape}': '{file} is missing. Following step 5 of the agent-builder steps, write one to three tests in this shape, then call it again:\n{shape}',
    '{file} 이 올바른 JSON 이 아닙니다({where}). {hint}': '{file} is not valid JSON ({where}). {hint}', '{n}번째 줄': 'line {n}',
    '{file} 은 시험들의 JSON 배열([…])이어야 합니다. {hint}': '{file} must be a JSON array of tests ([…]). {hint}',
    '시험은 {min}~{max}개로 정하세요(지금 {n}개). {hint}': 'Define {min} to {max} tests (now {n}). {hint}',
    '{file} 을 고치세요: {problems}. {hint}': 'Fix {file}: {problems}. {hint}',
    '{file} 이 너무 큽니다({n}KB 까지)': '{file} is too large (up to {n} KB)', '{file} 을 UTF-8 로 저장하세요': 'Save {file} as UTF-8',
    '{file} 이 글 파일이 아닙니다': '{file} is not a text file',
    '그런 시험이 없습니다: {want}. 있는 시험: {names}': 'No such test: {want}. Tests: {names}', '시험을 돌리지 못했습니다({type})': 'Could not run the tests ({type})',
    '시험 {i}/{n} · {name}\n요청: {prompt}': 'Test {i}/{n} · {name}\nRequest: {prompt}',
    '시험 {i}/{n} · {name}: 시험 파일이 없어 돌리지 않았습니다({why})': 'Test {i}/{n} · {name}: not run because test files are missing ({why})',
  };
  SRV[SRV_HINT] = 'Shape: [{"name": "test name", "prompt": "a one-sentence request", "files": ["a path relative to this folder"], "expect": ["one line to check", …]}] (1 to 3 tests, 1 to 10 expect lines each)';
  Object.keys(SRV).forEach(function (k) { if (!own(DICT, k)) DICT[k] = SRV[k]; });
  if (typeof AI365_KO2EN !== 'undefined') {
    Object.keys(DICT).forEach(function (k) { if (!(k in AI365_KO2EN)) AI365_KO2EN[k] = DICT[k]; });
  }
  // 서버 글 알아보기: [정규식, SRV 문구, 자리 이름들] 또는 [정규식, (m) → [문구, 값]]. 자리 이름이 없으면 정규식이 고정 문구 하나를 알아본다
  // Recognising server text: [regex, SRV phrase, slot names] or [regex, (m) → [phrase, values]]; no slot names = one fixed phrase
  function hintT(h) { return h === SRV_HINT ? T(h) : h; }
  function manPx(s) { return (Number(String(s).replace(/,/g, '')) * 10000).toLocaleString('en-US'); }   // '4,000' 만 → 40,000,000
  const P_GIT_OFF = [/^이 폴더의 git 저장소에 확인되지 않은 설정이 있어\(([\s\S]*)\) 이 세션에서는 체크포인트 · 변경 목록 · 되돌리기 · 커밋을 끕니다\. git 명령은 실행할 때마다 승인을 받습니다\.$/,
    '이 폴더의 git 저장소에 확인되지 않은 설정이 있어({names}) 이 세션에서는 체크포인트 · 변경 목록 · 되돌리기 · 커밋을 끕니다. git 명령은 실행할 때마다 승인을 받습니다.', ['names']];
  const SRV_PAT = [
    [/^(.+) 의 무료 할당량이 소진되어 (.+) 로 답합니다$/, '{floor} 의 무료 할당량이 소진되어 {model} 로 답합니다', ['floor', 'model']],
    [/^모델이 혼잡해 기다리는 중입니다 \(다시 시도 (\d+)번째\)$/, '모델이 혼잡해 기다리는 중입니다 (다시 시도 {n}번째)', ['n']],
    [/^모델의 사용 할당량이 소진됐습니다\. (.+) 뒤에 다시 시도하세요$/, '모델의 사용 할당량이 소진됐습니다. {at} 뒤에 다시 시도하세요', ['at']],
    [/^([\s\S]+) 은\(는\) 지금 쓸 수 있는 도구가 아닙니다\(이번 요청에 선언되지 않았습니다\)\. 선언된 도구만 부르세요$/,
      '{name} 은(는) 지금 쓸 수 있는 도구가 아닙니다(이번 요청에 선언되지 않았습니다). 선언된 도구만 부르세요', ['name']],
    // git 승인 카드의 까닭: 괄호부터 끝까지(서버가 300자로 자를 수 있다)는 그대로 / the git card's why: from the parenthesis on (the server may cut it at 300) stays
    [/^이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다(\([\s\S]*)$/, '이 저장소의 설정에 확인되지 않은 항목이 있어 묻습니다{keys}', ['keys']],
    [/^이 저장소가 허용 폴더 밖을 가리키는 부분이 있어 묻습니다(\([\s\S]*)$/, '이 저장소가 허용 폴더 밖을 가리키는 부분이 있어 묻습니다{keys}', ['keys']],
    P_GIT_OFF,
    [/^그림 형식은 png · jpeg · webp · gif 만 붙일 수 있습니다: ([\s\S]+)$/, '그림 형식은 png · jpeg · webp · gif 만 붙일 수 있습니다: {name}', ['name']],
    [/^그림 내용이 비어 있습니다: ([\s\S]+)$/, '그림 내용이 비어 있습니다: {name}', ['name']],
    [/^그림 하나는 4MB 까지입니다: ([\s\S]+)$/, '그림 하나는 4MB 까지입니다: {name}', ['name']],
    [/^그림 내용\(base64\)이 올바르지 않습니다: ([\s\S]+)$/, '그림 내용(base64)이 올바르지 않습니다: {name}', ['name']],
    [/^([\s\S]+): 그림이 너무 큽니다\(([\d,]+)×([\d,]+)픽셀, ([\d,]+)만 픽셀까지\)$/, function (m) {
      return ['{name}: 그림이 너무 큽니다({w}×{h}픽셀, {max}만 픽셀까지)', { name: m[1], w: m[2], h: m[3], max: manPx(m[4]) }];
    }],
    [/^([\s\S]+): 그림이 너무 큽니다\(([\d,]+)만 픽셀까지\)$/, function (m) { return ['{name}: 그림이 너무 큽니다({max}만 픽셀까지)', { name: m[1], max: manPx(m[2]) }]; }],
    [/^([\s\S]+): 그림 파일이 아니거나 지원하지 않는 형식입니다\(png · jpg · gif · webp · bmp\)$/, '{name}: 그림 파일이 아니거나 지원하지 않는 형식입니다(png · jpg · gif · webp · bmp)', ['name']],
    [/^([\s\S]+): 그림 크기를 알 수 없습니다\(손상된 파일일 수 있습니다\)$/, '{name}: 그림 크기를 알 수 없습니다(손상된 파일일 수 있습니다)', ['name']],
    [/^([\s\S]+): 그림을 열 수 없습니다\(손상된 파일일 수 있습니다\)$/, '{name}: 그림을 열 수 없습니다(손상된 파일일 수 있습니다)', ['name']],
    [/^([\s\S]+): 그림을 줄여도 너무 큽니다$/, '{name}: 그림을 줄여도 너무 큽니다', ['name']],
    [/^고른 파일 (\d+)개를 넣지 못했습니다\. 거른 파일에서 이유를 보세요$/, '고른 파일 {n}개를 넣지 못했습니다. 거른 파일에서 이유를 보세요', ['n']],
    [/^넣을 수 없는 파일입니다\(([^()]*)\): ([\s\S]+)$/, function (m) { return ['넣을 수 없는 파일입니다({why}): {path}', { why: T(m[1]), path: m[2] }]; }],
    [/^폴더는 넣을 수 없습니다\. 파일 경로를 고르세요: ([\s\S]+)$/, '폴더는 넣을 수 없습니다. 파일 경로를 고르세요: {path}', ['path']],
    [/^파일이 너무 많습니다\((\d+)개, (\d+)개까지\)$/, '파일이 너무 많습니다({n}개, {max}개까지)', ['n', 'max']],
    [/^에이전트 시험 중: ([\s\S]+) \((\d+)\/(\d+)\)$/, '에이전트 시험 중: {name} ({i}/{n})', ['name', 'i', 'n']],
    [/^시험 (\d+)개 중 (\d+)개 통과(?: · (\d+)개 통과하지 못함)?$/, function (m) {
      return m[3] ? ['시험 {n}개 중 {k}개 통과 · {m}개 통과하지 못함', { n: m[1], k: m[2], m: m[3] }] : ['시험 {n}개 중 {k}개 통과', { n: m[1], k: m[2] }];
    }],
    [/^(\S+) 이 없습니다\. agent-builder 절차 5단계대로 시험을 1~3개 정해 이 모양으로 쓴 뒤 다시 부르세요:\n([\s\S]*)$/,
      '{file} 이 없습니다. agent-builder 절차 5단계대로 시험을 1~3개 정해 이 모양으로 쓴 뒤 다시 부르세요:\n{shape}', ['file', 'shape']],
    [/^(\S+) 이 올바른 JSON 이 아닙니다\(([\s\S]*)\)\. (모양: \[[\s\S]*)$/, function (m) {
      const ln = /^(\d+)번째 줄 ?([\s\S]*)$/.exec(m[2]);
      const where = ln ? fmtT('{n}번째 줄', { n: ln[1] }) + (ln[2] ? ': ' + ln[2] : '') : m[2].trim();
      return ['{file} 이 올바른 JSON 이 아닙니다({where}). {hint}', { file: m[1], where: where, hint: hintT(m[3]) }];
    }],
    [/^(\S+) 은 시험들의 JSON 배열\(\[…\]\)이어야 합니다\. (모양: \[[\s\S]*)$/, function (m) { return ['{file} 은 시험들의 JSON 배열([…])이어야 합니다. {hint}', { file: m[1], hint: hintT(m[2]) }]; }],
    [/^시험은 (\d+)~(\d+)개로 정하세요\(지금 (\d+)개\)\. (모양: \[[\s\S]*)$/, function (m) {
      return ['시험은 {min}~{max}개로 정하세요(지금 {n}개). {hint}', { min: m[1], max: m[2], n: m[3], hint: hintT(m[4]) }];
    }],
    [/^(\S+) 을 고치세요: ([\s\S]*)\. (모양: \[[\s\S]*)$/, function (m) { return ['{file} 을 고치세요: {problems}. {hint}', { file: m[1], problems: m[2], hint: hintT(m[3]) }]; }],
    [/^(\S+) 이 너무 큽니다\((\d+)KB 까지\)$/, '{file} 이 너무 큽니다({n}KB 까지)', ['file', 'n']],
    [/^(\S+) 을 UTF-8 로 저장하세요$/, '{file} 을 UTF-8 로 저장하세요', ['file']],
    [/^(\S+) 이 글 파일이 아닙니다$/, '{file} 이 글 파일이 아닙니다', ['file']],
    [/^그런 시험이 없습니다: ([\s\S]*)\. 있는 시험: ([\s\S]*)$/, '그런 시험이 없습니다: {want}. 있는 시험: {names}', ['want', 'names']],
    [/^시험을 돌리지 못했습니다\(([^()]*)\)$/, '시험을 돌리지 못했습니다({type})', ['type']],
  ];
  // 답 말풍선에서만 알아보는 서버 글 / server text recognised inside answer bubbles only
  const ANS_PAT = [
    [/^모델이 답 글 없이 멈췄습니다\(도구 (\d+)회 실행\)\. 실제로 된 일은 위 실행 기록에서 확인해 주세요\.$/, '모델이 답 글 없이 멈췄습니다(도구 {n}회 실행). 실제로 된 일은 위 실행 기록에서 확인해 주세요.', ['n']],
    [/^답을 만들지 못했습니다\. 요청을 조금 더 구체적으로 적어 주세요\.$/, '답을 만들지 못했습니다. 요청을 조금 더 구체적으로 적어 주세요.', []],
    P_GIT_OFF,
    [/^시험 (\d+)\/(\d+) · ([^\n]*)\n요청: ([\s\S]*)$/, '시험 {i}/{n} · {name}\n요청: {prompt}', ['i', 'n', 'name', 'prompt']],
    [/^시험 (\d+)\/(\d+) · ([\s\S]*): 시험 파일이 없어 돌리지 않았습니다\(([\s\S]*)\)$/, '시험 {i}/{n} · {name}: 시험 파일이 없어 돌리지 않았습니다({why})', ['i', 'n', 'name', 'why']],
  ];
  // EN 화면에서만: 알아본 서버 글 → 번역, 못 알아보면 null / English screen only: a recognised server text → its translation, else null
  function srvFill(s, pats) {
    if (!s || !isEn()) return null;
    for (let i = 0; i < pats.length; i++) {
      const p = pats[i], m = p[0].exec(s);
      if (!m) continue;
      if (typeof p[1] === 'function') { const r = p[1](m); return fmtT(r[0], r[1]); }
      const v = {};
      p[2].forEach(function (k, j) { v[k] = m[j + 1]; });
      return fmtT(p[1], v);
    }
    return null;
  }
  function textOf(s) { return s === null || s === undefined ? '' : String(s); }
  // status note · 중단 줄 note · 배포 경고 · 거른 이유: 종전처럼 사전 전체(T) + 서버 글 / notes, deploy warnings and skip reasons: the whole dictionary as before plus server text
  function noteT(s) { s = textOf(s); const f = srvFill(s, SRV_PAT); return f !== null ? f : T(s); }
  // 오류 줄 · api 오류 · 실패한 도구 결과 · 승인 note: SRV 의 서버 글만(그 밖의 글은 사전과 우연히 같아도 그대로) / error lines, api errors,
  // failed tool results and approval notes: server text in SRV only (anything else stays, even when it happens to match the dictionary)
  function srvT(s) { s = textOf(s); const f = srvFill(s, SRV_PAT); return f !== null ? f : (own(SRV, s) ? T(s) : s); }
  // 답 말풍선: 서버가 모델 대신 낸 글만(모델의 답은 사전과 같아도 그대로) / answer bubbles: only the server's stand-in texts (model answers stay)
  function ansT(s) { s = textOf(s); const f = srvFill(s, ANS_PAT); return f !== null ? f : s; }

  /* ── 아이콘 / icons ── */
  function svg(w, body, sw) {
    return '<svg width="' + w + '" height="' + w + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (sw || 1.9)
      + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + '</svg>';
  }
  const IC = {
    plus: svg(13, '<path d="M12 5v14M5 12h14"/>', 2.4),
    search: svg(14, '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>'),
    sidebar: svg(17, '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9.5 4v16"/>', 2),
    agentic: svg(18, '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="m7.5 9.5 3 2.5-3 2.5"/><path d="M12.5 15h4"/>'),
    left: svg(17, '<path d="m15 18-6-6 6-6"/>', 2.1),
    right: svg(17, '<path d="m9 18 6-6-6-6"/>', 2.1),
    chev: svg(14, '<path d="m6 9 6 6 6-6"/>', 2.1),
    chevR: svg(13, '<path d="m9 6 6 6-6 6"/>', 2.2),
    transcript: svg(17, '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12.5h5"/>'),
    terminal: svg(17, '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="m7 9 3 3-3 3"/><path d="M12.5 15H17"/>'),
    files: svg(17, '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'),
    panel: svg(17, '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M15 4v16"/>'),
    folder: svg(14, '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'),
    file: svg(14, '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'),
    read: svg(15, '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>'),
    write: svg(15, '<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z"/>'),
    run: svg(15, '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="m7 9 3 3-3 3"/><path d="M12.5 15H17"/>'),
    find: svg(15, '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>'),
    web: svg(15, '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z"/>'),
    mcp: svg(15, '<path d="M9 7V3M15 7V3"/><path d="M6 7h12v4a6 6 0 0 1-12 0z"/><path d="M12 17v4"/>'),
    tool: svg(15, '<path d="M14.7 6.3a4.5 4.5 0 0 0-6 5.6L3 17.6V21h3.4l5.7-5.7a4.5 4.5 0 0 0 5.6-6L14.5 12l-2.5-2.5 2.7-3.2z"/>'),
    shield: svg(16, '<path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z"/><path d="M12 8v4.5"/><path d="M12 15.5h.01"/>', 2),
    clock: svg(16, '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', 2),
    check: svg(12, '<path d="m5 12.5 4.5 4.5L19 7.5"/>', 2.6),
    x: svg(14, '<path d="M6 6l12 12M18 6 6 18"/>', 2.2),
    alert: svg(15, '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5"/><path d="M12 16h.01"/>', 2),
    send: svg(16, '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>', 2.4),
    stop: '<svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3" fill="currentColor"/></svg>',
    edit: svg(15, '<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z"/>'),
    trash: svg(15, '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'),
    branch: svg(13, '<circle cx="6" cy="5" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="8" r="2.2"/><path d="M6 7.2v9.6"/><path d="M18 10.2c0 4-6 3.5-11.2 7"/>'),
    // 2차 / phase 2
    agent: svg(15, '<rect x="4.5" y="8" width="15" height="11" rx="3"/><path d="M12 8V4.6"/><circle cx="12" cy="3.6" r="1"/><path d="M9.5 13.2h.01M14.5 13.2h.01"/><path d="M2.5 12.5v2.5M21.5 12.5v2.5"/>'),
    hook: svg(14, '<path d="M7 4v8.5a5 5 0 0 0 10 0V9"/><path d="m14 12 3-3 3 3"/>'),
    compact: svg(14, '<path d="M4 12h16"/><path d="m9 4 3 3 3-3"/><path d="m9 20 3-3 3 3"/>'),
    restore: svg(15, '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3.5 4.5v4.2h4.2"/>', 2),
    bell: svg(15, '<path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 21h4"/>'),
    outputs: svg(17, '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 11v6"/><path d="m9.5 14.5 2.5 2.5 2.5-2.5"/>'),
    download: svg(14, '<path d="M12 4v11"/><path d="m7 11 5 5 5-5"/><path d="M5 20h14"/>', 2.1),
    commit: svg(14, '<circle cx="12" cy="12" r="3.2"/><path d="M3 12h5.8M15.2 12H21"/>', 2.1),
    plan: svg(15, '<path d="M10 6h10M10 12h10M10 18h10"/><path d="m3.5 6 1.3 1.3L7.5 4.6M3.5 12l1.3 1.3 2.7-2.7M3.5 18l1.3 1.3 2.7-2.7"/>'),
    flag: svg(14, '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>', 2),
    // 폴더 고르기(2026-10-19) / folder picking
    up: svg(14, '<path d="M12 19V6"/><path d="m6 11.5 6-6 6 6"/>', 2.2),
    home: svg(14, '<path d="M4 11.5 12 5l8 6.5"/><path d="M6.5 10v9.5h11V10"/>', 2),
    drive: svg(14, '<rect x="3" y="13" width="18" height="7" rx="2"/><path d="M5.2 13 7.6 5h8.8l2.4 8"/><path d="M16.5 16.5h.01"/>', 2),
    // 내 컴퓨터 폴더(2026-10-20): 노트북 / folders on my computer: a laptop
    laptop: svg(15, '<rect x="4" y="5" width="16" height="10.5" rx="1.6"/><path d="M2.5 19h19"/>'),
    // 4차: 다시 시도(시계 방향 화살표) / phase 4: retry (a clockwise arrow)
    retry: svg(14, '<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1"/><path d="M20.5 4.5v4.2h-4.2"/>', 2),
    // 5차: 배포(올리기) · 아래로 / phase 5: deploy (upload) and down
    deploy: svg(15, '<path d="M12 15V4"/><path d="m7.5 8.5 4.5-4.5 4.5 4.5"/><path d="M5 14v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/>', 2),
    down: svg(14, '<path d="M12 5v13"/><path d="m6 12.5 6 6 6-6"/>', 2.2),
    // 6차: 질문(말풍선 + 물음표) · 보기(눈) · 시험(플라스크) · PDF 저장 · 끝내기 전 확인(돌아가는 화살표) · 그림
    // Phase 6: question (a bubble with a question mark), view (an eye), test (a flask), PDF save, the check (a looping arrow), image
    ask: svg(15, '<path d="M4 5h16v11H9l-5 4z"/><path d="M9.8 9a2.2 2.2 0 1 1 3 2c-.5.3-.8.6-.8 1.2v.3"/><path d="M12 15h.01"/>'),
    eye: svg(15, '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>'),
    test: svg(15, '<path d="M9 3h6"/><path d="M10 3v6.2L4.6 18.4A1.8 1.8 0 0 0 6.2 21h11.6a1.8 1.8 0 0 0 1.6-2.6L14 9.2V3"/><path d="M7.4 15h9.2"/>'),
    pdf: svg(15, '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 11.5v5.5"/><path d="m9.6 14.8 2.4 2.4 2.4-2.4"/>'),
    loop: svg(13, '<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1"/><path d="M20.5 4.5v4.2h-4.2"/>', 2.1),
    image: svg(14, '<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-9 9"/>'),
  };
  const GROUP_ICON = { read: IC.read, write: IC.write, run: IC.run, search: IC.find, web: IC.web, mcp: IC.mcp, agent: IC.agent,
    view: IC.eye, pdf: IC.pdf, plan: IC.plan, ask: IC.ask, test: IC.test };   // 6차 / phase 6

  /* ── 스타일 / styles ── */
  (function style() {
    const MONO = 'ui-monospace,Consolas,"Cascadia Mono","Courier New",monospace';
    // Figma DS 적용(2026-10-28, docs/figma-design-system-spec.md 6 · 7절, 사용자 지시 "모두 디자인 시스템대로"): 버튼 = DS 코어 직사각 r8(Secondary ·
    // Primary · Subtle 아이콘 · 위험 채움, hover · pressed · selected · disabled 단계), 세션 목록 = DS Nav(40 · r4 · 선택 막대 4×16 · hover 글자 브랜드),
    // 메뉴 · 슬래시 팝업 = DS Menu(r12 · 안쪽 4 · Shadow 16, 항목 32 · r6), 대화 상자 = DS Dialog(600 · r16 · 안쪽 24 · Shadow 64 · 제목 Subtitle 1 ·
    // CTA 36 알약), 입력칸 = DS Outline 입력(32 · r8, 포커스 = 아래 2px 브랜드), 입력줄 = 제품 시트 입력 카드(r24 · Stroke 2 · Shadow 12, 모델 ·
    // 권한 = 알약 40, 보내기 = 원 40), 승인 · 오류 · 폴더 안내 = DS 메시지 바(경고 · 오류), 배지 = DS Badge r4 틴트, 상태 색 = DS 램프,
    // 글자 = DS 글자 단계(500 → 400, 800 → 700). 모든 DS 토큰에 adapter.js ai365DsTokens 와 같은 값을 기본값으로 함께 적는다.
    // Figma DS applied (2026-10-28, sections 6 and 7 of docs/figma-design-system-spec.md; the user's "apply the design system everywhere"):
    // DS core r8 buttons (Secondary, Primary, Subtle icon, danger fill; hover, pressed, selected and disabled steps), the session list as
    // DS Nav (40, r4, a 4x16 selection bar, brand text on hover), menus and the slash popup as DS Menu (r12, 4 padding, Shadow 16; 32px r6
    // items), dialogs as DS Dialog (600, r16, 24 padding, Shadow 64, Subtitle 1 title, 36px pill CTAs), DS Outline inputs (32, r8; focus = a
    // 2px brand bottom bar), the input row as the product-sheet composer (r24, Stroke 2, Shadow 12; model and permission pills 40, a 40px
    // round send), approval, error and folder notices as DS message bars (warning, error), DS r4 tint badges, the DS status ramps and the
    // DS type ramp (500 → 400, 800 → 700). Every DS token carries the adapter.js ai365DsTokens value as its fallback.
    const D = function (name, value) { return 'var(--ds-' + name + ',' + value + ')'; };
    const FONT = '"Pretendard",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR","Segoe UI",sans-serif';
    const TY = function (role, w, size) { return D('type-' + role, w + ' ' + size + ' ' + FONT); };
    const FG1 = D('fg-1', '#21242C'), FG2 = D('fg-2', '#3E424B'), FG3 = D('fg-3', '#5D616A'), FG4 = D('fg-4', '#6C707A'), FG_DIS = D('fg-disabled', '#B9BDC8');
    const FG_ON = D('fg-on-brand', '#FFFFFF'), FG_BRAND = D('fg-brand-1', '#4450CE'), FG_LINK = D('fg-link', '#3940BD'), FGB2 = D('fg-brand-2', '#3940BD');
    const FG2_H = D('fg-2-hover', '#21242C'), FG2_BH = D('fg-2-brand-hover', '#4450CE'), FG2_BP = D('fg-2-brand-pressed', '#3940BD'), FG2_BS = D('fg-2-brand-selected', '#4450CE');
    const BG1 = D('bg-1', '#FFFFFF'), BG1_H = D('bg-1-hover', '#F6F8FD'), BG1_P = D('bg-1-pressed', '#DCE0EB'), BG1_S = D('bg-1-selected', '#E7EBF6');
    const BG2 = D('bg-2', '#FAFCFF'), BG3 = D('bg-3', '#F6F8FD'), BG3_H = D('bg-3-hover', '#E7EBF6'), BG3_P = D('bg-3-pressed', '#D2D6E1'), BG4 = D('bg-4', '#EFF2FA');
    const BG4_H = D('bg-4-hover', '#FAFCFF'), BG5 = D('bg-5', '#E7EBF6'), BG_DIS = D('bg-disabled', '#EFF2FA');
    const SUB_H = D('subtle-bg-hover', '#F6F8FD'), SUB_P = D('subtle-bg-pressed', '#DCE0EB'), SUB_S = D('subtle-bg-selected', '#E7EBF6');
    const BRAND = D('brand-bg', '#4450CE'), BRAND_H = D('brand-bg-hover', '#3940BD'), BRAND_P = D('brand-bg-pressed', '#1D008B');
    const BRAND2 = D('brand-bg-2', '#E4EDFF'), BRAND2_H = D('brand-bg-2-hover', '#CCDAFF'), CB = D('compound-brand', '#4450CE');
    const B110 = D('brand-110', '#7186FF'), B170 = D('brand-170', '#F2F6FF'), BSTROKE2 = D('brand-stroke-2', '#B4C6FF');
    const ST1 = D('stroke-1', '#CDD1DC'), ST1_H = D('stroke-1-hover', '#C3C7D2'), ST1_P = D('stroke-1-pressed', '#AFB3BE'), ST2 = D('stroke-2', '#DCE0EB');
    const ACC = D('stroke-accessible', '#5D616A'), ACC_H = D('stroke-accessible-hover', '#535760'), ST_DIS = D('stroke-disabled', '#DCE0EB');
    const OK = D('success-fg-1', '#0E700E'), OK_BG = D('success-bg-1', '#F1FAF1'), OK_FILL = D('success-bg-3', '#359B35'), OK_BD = D('success-border-1', '#9FD89F');
    const WARN_IC = D('warning-fg-1', '#BC4B09'), WARN_FG = D('warning-fg-2', '#8A3707'), WARN_BG = D('warning-bg-1', '#FFF9F5'), WARN_FILL = D('warning-bg-3', '#F87528');
    const WARN_BD = D('warning-border-1', '#FDCFB4');
    const BAD = D('danger-fg-1', '#C50F1F'), BAD_BG = D('danger-bg-1', '#FDF3F4'), BAD_FILL = D('danger-bg-3', '#CC2635'), BAD_BD = D('danger-border-1', '#EEACB2');
    const BAD_SHADE = D('cranberry-shade-20', '#960B18');
    const SH12 = D('shadow-12', '0 0 2px #15135208, 0 8px 16px #15135214'), SH16 = D('shadow-16', '0 0 2px #1513520F, 0 8px 16px #15135224');
    const SH64 = D('shadow-64', '0 0 8px #1513521F, 0 32px 64px #1513523D'), RING = D('focus-ring', '0 0 0 1px #FFFFFF, 0 0 0 3px #000000');
    const R_BTN = D('radius-button', '8px'), R_IN = D('radius-input', '8px'), R_CARD = D('radius-card', '8px'), R_TAG = D('radius-tag', '8px'), R_NAV = D('radius-nav-item', '4px');
    const R_MENU = D('radius-menu', '12px'), R_ITEM = D('radius-menu-item', '6px'), R_BADGE = D('radius-badge', '4px'), R_DLG = D('radius-dialog', '16px'), R_MB = D('radius-message-bar', '8px');
    const R_CHK = D('radius-checkbox', '2px'), R_COMP = D('radius-composer', '24px'), R2 = D('radius-2', '2px'), R4 = D('radius-4', '4px'), R8 = D('radius-8', '8px');
    const R12 = D('radius-12', '12px'), R_FULL = D('radius-full', '9999px');
    const CAP2 = TY('caption-2', 400, '10px/14px'), CAP2S = TY('caption-2-strong', 600, '10px/14px'), CAP1 = TY('caption-1', 400, '12px/16px'), CAP1S = TY('caption-1-strong', 600, '12px/16px');
    const B1 = TY('body-1', 400, '14px/20px'), B1S = TY('body-1-strong', 600, '14px/20px'), B2 = TY('body-2', 400, '16px/22px'), SUB2 = TY('subtitle-2', 600, '16px/22px');
    const SUB1 = TY('subtitle-1', 600, '20px/28px');
    // 셀렉트 화살표(색 = NeutralForeground3 #5D616A) / the select arrow (colour = NeutralForeground3)
    const CHEV = 'url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2712%27 height=%2712%27 viewBox=%270 0 24 24%27 fill=%27none%27 stroke=%27%235D616A%27 stroke-width=%272.4%27 stroke-linecap=%27round%27 stroke-linejoin=%27round%27%3E%3Cpath d=%27m6 9 6 6 6-6%27/%3E%3C/svg%3E")';
    // 체크 표시(흰색) · 오류 아이콘(Danger foreground 1) / the check mark (white) and the error icon (Danger foreground 1)
    const CHECK = 'url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 12 12%27 fill=%27none%27 stroke=%27white%27 stroke-width=%271.6%27 stroke-linecap=%27round%27 stroke-linejoin=%27round%27%3E%3Cpath d=%27m2.5 6.2 2.3 2.3 4.7-4.9%27/%3E%3C/svg%3E")';
    // 6차: 일부만 고른 폴더(중간 상태)의 흰 가로줄 / phase 6: the white dash of a partly selected folder (the mixed state)
    const DASH = 'url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 12 12%27 fill=%27none%27 stroke=%27white%27 stroke-width=%271.8%27 stroke-linecap=%27round%27%3E%3Cpath d=%27M3 6h6%27/%3E%3C/svg%3E")';
    const ERR_IC = 'url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 20 20%27%3E%3Ccircle cx=%2710%27 cy=%2710%27 r=%278%27 fill=%27%23C50F1F%27/%3E%3Cpath d=%27m7.2 7.2 5.6 5.6M12.8 7.2l-5.6 5.6%27 stroke=%27white%27 stroke-width=%271.6%27 stroke-linecap=%27round%27/%3E%3C/svg%3E")';
    // DS 체크박스(16 · r2 · 1px Stroke accessible, 켜짐 = 브랜드 채움 + 흰 체크) / the DS checkbox (16, r2; on = brand fill and a white check)
    const CHK = 'appearance:none;-webkit-appearance:none;flex:none;width:16px;height:16px;border:1px solid ' + ACC + ';border-radius:' + R_CHK + ';background:' + BG1 + ' center/12px no-repeat;';
    const CHK_ON = 'background-color:' + CB + ';background-image:' + CHECK + ';border-color:' + CB + ';';
    const s = document.createElement('style');
    s.id = 'ai365AgStyle';
    s.textContent = [
      /* 셸 켜짐: 목업 사이드바 자식은 숨기기만 한다 / shell on: the mockup's sidebar children are only hidden */
      'body.ai365-ag-on aside.sidebar > :not(.ai365-ag-side){display:none !important;}',
      '.ai365-ag [hidden],.ai365-ag-side [hidden],.ai365-ag-ov [hidden],.ai365-ag-hl [hidden],.ai365-ag-hr [hidden]{display:none !important;}',
      '.ai365-ag button,.ai365-ag-side button,.ai365-ag-ov button,.ai365-ag-hl button,.ai365-ag-hr button,.ai365-ag-menu button{font-family:inherit;cursor:pointer;}',
      // 포커스 = DS(Fluent) 링(입력칸은 아래 2px 브랜드 막대) / focus = the DS (Fluent) ring (inputs use the 2px brand bottom bar)
      ':is(.ai365-ag,.ai365-ag-side,.ai365-ag-ov,.ai365-ag-hl,.ai365-ag-hr,.ai365-ag-menu) :is(button,[tabindex]):focus-visible{outline:none;box-shadow:' + RING + ';}',
      '@keyframes ai365AgSpin{to{transform:rotate(360deg);}}',
      '@keyframes ai365AgPulse{0%,100%{opacity:1;transform:scale(1);}50%{opacity:.35;transform:scale(.78);}}',
      '@keyframes ai365AgFlash{0%{background:' + BRAND2 + ';}100%{background:transparent;}}',
      '@keyframes ai365AgIn{from{opacity:0;transform:translateY(4px);}to{opacity:1;transform:none;}}',
      /* 사이드바 = DS Nav(제품 시트): 위 48px · 항목 40 · r4 · 간격 8, hover = 글자 브랜드, 선택 = Foreground 1 semibold + 왼쪽 4×16 막대 /
         sidebar = DS Nav (product sheet): a 48px top, 40px r4 rows with an 8 gap; hover = brand text; selected = Foreground 1 semibold and a 4x16 bar */
      '.ai365-ag-side{display:flex;flex-direction:column;flex:1;min-height:0;}',
      '.ai365-ag-stop{flex:none;display:flex;align-items:center;gap:8px;height:48px;padding:8px 4px 0 16px;}',
      '.ai365-ag-stop .lg{display:flex;color:' + CB + ';}',
      '.ai365-ag-stop .nm{font:' + SUB2 + ';color:' + FG1 + ';}',
      '.ai365-ag-stop .sp{flex:1;}',
      '.sidebar.collapsed .ai365-ag-stop{justify-content:center;padding:8px 0 0;}',
      '.ai365-ag-sbody{flex:1;min-height:0;display:flex;flex-direction:column;padding:4px 10px 0;}',
      '.sidebar.collapsed .ai365-ag-sbody{padding:4px 10px 0;}',
      // 세션 검색 = DS SearchBox(Filled darker = Background 4 · r8 · 32, 앞 검색 아이콘, 포커스 = 아래 2px 브랜드) / session search = a DS SearchBox
      '.ai365-ag-ssearch{position:relative;display:flex;align-items:center;margin:6px 0 4px;color:' + FG3 + ';}',
      '.ai365-ag-ssearch svg{position:absolute;left:10px;pointer-events:none;}',
      '.ai365-ag-ssearch input{width:100%;height:32px;border:0;border-radius:' + R_IN + ';background:' + BG4 + ';padding:0 10px 0 32px;font:' + B1 + ';color:' + FG1 + ';outline:0;transition:background .12s,box-shadow .12s;}',
      '.ai365-ag-ssearch input:hover{background:' + BG4_H + ';}',
      '.ai365-ag-ssearch input::placeholder{color:' + FG4 + ';}',
      '.ai365-ag-ssearch input:focus{background:' + BG4 + ';box-shadow:inset 0 -2px 0 ' + CB + ';}',
      '.ai365-ag-slist{flex:1;min-height:0;overflow-y:auto;margin:0 -4px;padding:2px 4px 16px;}',
      '.ai365-ag-slist::-webkit-scrollbar{width:6px;}',
      '.ai365-ag-slist::-webkit-scrollbar-thumb{background:' + D('grey-90', '#E2E6F1') + ';border-radius:' + R_FULL + ';}',
      '.ai365-ag-sgrp{margin-top:10px;}',
      '.sidebar.collapsed .ai365-ag-sgrp{margin-top:6px;}',
      '.ai365-ag-sgh{display:flex;align-items:center;gap:6px;height:32px;padding:0 10px;font:' + CAP1S + ';color:' + FG3 + ';min-width:0;}',
      '.ai365-ag-sgh span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-sess{width:100%;height:40px;display:flex;align-items:center;gap:8px;padding:0 10px;border-radius:' + R_NAV + ';font:' + B1 + ';color:' + FG2 + ';text-align:left;position:relative;transition:color .12s,background .12s;}',
      '.ai365-ag-sess:hover{color:' + FG2_BH + ';}',
      '.ai365-ag-sess:active{color:' + FG2_BP + ';}',
      '.ai365-ag-sess.on{background:none;color:' + FG1 + ';font-weight:600;}',
      '.ai365-ag-sess.on::before{content:"";position:absolute;left:0;top:12px;width:4px;height:16px;border-radius:' + R2 + ';background:' + CB + ';}',
      '.ai365-ag-sess .tt{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-sess .tm{flex:none;font:' + CAP1 + ';color:' + FG4 + ';}',
      '.ai365-ag-sess .dot{flex:none;width:8px;height:8px;border-radius:50%;background:transparent;}',
      '.ai365-ag-sess .av{display:none;position:relative;width:32px;height:32px;border-radius:' + R_BTN + ';background:' + BG5 + ';color:' + FG2 + ';font:' + CAP1S + ';align-items:center;justify-content:center;}',
      '.ai365-ag-sess.on .av{background:' + BRAND2 + ';color:' + CB + ';}',
      '.ai365-ag-sess .av .dot{position:absolute;top:-2px;right:-2px;border:2px solid ' + BG3 + ';width:10px;height:10px;}',
      '.sidebar.collapsed .ai365-ag-sess{justify-content:center;padding:0;}',
      '.sidebar.collapsed .ai365-ag-sess.on::before{display:none;}',
      '.sidebar.collapsed .ai365-ag-sess.on{background:transparent;}',
      '.sidebar.collapsed .ai365-ag-sess .av{display:flex;}',
      // 상태 점 = DS 상태 채움 색(성공 · 위험 · 경고 Background 3, 실행 = 브랜드) / state dots = the DS status fills (success, danger, warning Background 3; running = brand)
      '.dot.running{background:' + CB + ' !important;animation:ai365AgPulse 1.1s ease-in-out infinite;}',
      '.dot.waiting{background:' + WARN_FILL + ' !important;}',
      '.dot.error{background:' + BAD_FILL + ' !important;}',
      '.ai365-ag-snone{padding:12px 10px;font:' + CAP1 + ';color:' + FG3 + ';}',
      /* 머리줄(아이콘 버튼 = DS Subtle 아이콘 버튼 M 32 · r8, 오른쪽 120px = 우상단 고정 묶음 #hdrFixed 자리) / sub-header (DS Subtle icon buttons M; the right 120px belongs to #hdrFixed) */
      // 셸이 켜진 동안 #viewWork 머리줄은 가로 한 줄(flex)로 두고 오른쪽 여백은 .ai365-ag-hr 의 120px 하나로 센다(목업 머리줄의 오른쪽 padding 과 겹쳐 세지 않게,
      // 다른 머리줄처럼 화면 오른쪽 끝에서 120px)
      // While the shell is on, #viewWork's sub-header stays one flex row and the right gap is .ai365-ag-hr's 120px alone (not added on top of
      // the mockup header's right padding; 120px from the right edge like the other headers)
      'body.ai365-ag-on #viewWork > .sub-header{display:flex;align-items:center;padding-right:0;}',
      '.ai365-ag-hl{display:flex;align-items:center;gap:2px;min-width:0;max-width:calc(50% - 128px);}',
      '.ai365-ag-hr{margin-left:auto;margin-right:120px;display:flex;align-items:center;gap:2px;}',
      '.ai365-ag-nav{width:32px;height:32px;border-radius:' + R_BTN + ';display:flex;align-items:center;justify-content:center;color:' + FG2 + ';flex:none;transition:background .12s,color .12s;}',
      '.ai365-ag-nav:hover{background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-ag-nav:active{background:' + SUB_P + ';color:' + FG2_BP + ';}',
      '.ai365-ag-nav:disabled{color:' + FG_DIS + ';background:none;cursor:default;}',
      // 세션 제목 = 제품 시트 머리줄 제목(Subtitle 2 · Foreground 1), 누르면 메뉴(DS Subtle 버튼 단계) / the session title = the product-sheet header title (Subtitle 2); a Subtle button opening the menu
      '.ai365-ag-title{display:flex;align-items:center;gap:6px;min-width:0;height:32px;margin-left:4px;padding:0 8px 0 10px;border-radius:' + R_BTN + ';font:' + SUB2 + ';color:' + FG1 + ';transition:background .12s;}',
      '.ai365-ag-title:hover{background:' + SUB_H + ';}',
      '.ai365-ag-title:active{background:' + SUB_P + ';}',
      '.ai365-ag-title[aria-expanded="true"]{background:' + SUB_S + ';}',
      '.ai365-ag-title .t{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-title svg{color:' + FG3 + ';}',
      '.ai365-ag-hb{width:32px;height:32px;border-radius:' + R_BTN + ';display:flex;align-items:center;justify-content:center;color:' + FG2 + ';transition:background .12s,color .12s;}',
      '.ai365-ag-hb:hover{background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-ag-hb:active{background:' + SUB_P + ';color:' + FG2_BP + ';}',
      '.ai365-ag-hb.on{color:' + FG2_BS + ';background:' + SUB_S + ';}',
      /* 세션 메뉴 = DS Menu(r12 · 안쪽 4 · Shadow 16, 항목 32 · r6 · Body 1 Foreground 2 → hover Foreground 1, 구분선 전폭) / the session menu is a DS Menu */
      '.ai365-ag-menu{position:absolute;top:46px;z-index:60;background:' + BG1 + ';border:0;border-radius:' + R_MENU + ';box-shadow:' + SH16 + ';padding:4px;min-width:200px;display:flex;flex-direction:column;gap:2px;}',
      '.ai365-ag-mi{width:100%;min-height:32px;display:flex;align-items:center;gap:8px;padding:6px;border-radius:' + R_ITEM + ';font:' + B1 + ';color:' + FG2 + ';text-align:left;}',
      '.ai365-ag-mi:hover{background:' + SUB_H + ';color:' + FG2_H + ';}',
      '.ai365-ag-mi:active{background:' + SUB_P + ';}',
      '.ai365-ag-mi.danger{color:' + BAD + ';}',
      '.ai365-ag-mi.danger:hover{background:' + BAD_BG + ';color:' + BAD + ';}',
      '.ai365-ag-menu .sep{height:1px;background:' + ST2 + ';margin:2px -4px;}',
      /* 3단 레이아웃 / three-pane layout */
      'body.ai365-ag-on #viewWork .ai365-ca-blank{display:flex;flex-direction:column;min-height:0;}',
      '.ai365-ag{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) 300px;border-top:1px solid ' + ST2 + ';color:' + FG1 + ';font:' + B1 + ';}',
      '.ai365-ag.noenv{grid-template-columns:minmax(0,1fr);}',
      '.ai365-ag.noenv > .ai365-ag-env{display:none;}',
      '@media (max-width:1100px){.ai365-ag{grid-template-columns:minmax(0,1fr) 260px;}}',
      '.ai365-ag-main{position:relative;display:flex;flex-direction:column;min-width:0;min-height:0;}',
      '.ai365-ag-scroll{flex:1;min-height:0;overflow-y:auto;}',
      '.ai365-ag-tx{max-width:820px;margin:0 auto;padding:24px 28px 16px;display:flex;flex-direction:column;gap:8px;}',
      '.ai365-ag-tx > *{animation:ai365AgIn .16s ease;}',
      /* 사용자 말풍선(Background 3 · r12 · Body 2 · 80%) · 에이전트 글(Body 2 · Foreground 2) / user bubbles (Background 3, r12, Body 2, 80%) and agent text (Body 2, Foreground 2) */
      '.ai365-ag-msg.user,.ai365-ag-msg.pend{align-self:flex-end;max-width:80%;margin:10px 0 4px;background:' + BG3 + ';border-radius:' + R12 + ';padding:12px;white-space:pre-wrap;word-break:break-word;font:' + B2 + ';color:' + FG2 + ';}',
      '.ai365-ag-msg.pend{opacity:.55;}',
      '.ai365-ag-msg.agent{margin:4px 0;font:' + B2 + ';color:' + FG2 + ';word-break:break-word;}',
      '.ai365-ag-msg.agent p{margin:8px 0;}',
      '.ai365-ag-msg.agent > :first-child{margin-top:0;}',
      '.ai365-ag-hint{margin:40px auto;max-width:420px;text-align:center;font:' + B1 + ';color:' + FG3 + ';}',
      /* 도구 카드(r8 · 1px Stroke 2 · 흰 바탕, 줄 hover = Subtle) / tool cards (r8, a 1px Stroke 2, white; rows hover Subtle) */
      '.ai365-ag-tool{border:1px solid ' + ST2 + ';border-radius:' + R_CARD + ';background:' + BG1 + ';overflow:hidden;}',
      '.ai365-ag-trow{width:100%;min-height:32px;display:flex;align-items:center;gap:8px;padding:6px 12px;font:' + B1 + ';color:' + FG2 + ';text-align:left;transition:background .12s;}',
      '.ai365-ag-trow:hover{background:' + SUB_H + ';}',
      '.ai365-ag-trow:active{background:' + SUB_P + ';}',
      '.ai365-ag-tool .ic{display:flex;color:' + FG3 + ';flex:none;}',
      '.ai365-ag-tool .lb{flex:0 1 auto;min-width:0;font-weight:600;color:' + FG1 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-tool .sm{flex:1 1 auto;min-width:0;color:' + FG3 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-tool .ds{flex:none;font:' + CAP1 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-tool .ds .a{color:' + OK + ';font-weight:700;}',
      '.ai365-ag-tool .ds .d{color:' + BAD + ';font-weight:700;}',
      '.ai365-ag-tool .du,.ai365-ag-tih .du{flex:none;font:' + CAP1 + ';color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-tool .cv{flex:none;display:flex;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-ag-tool.open .cv{transform:rotate(90deg);}',
      /* 상태 점(DS 상태 채움: 성공 · 위험 · 경고 Background 3, 멈춤 = 회색, 실행 = 브랜드) / state dots (DS status fills; stopped = grey; running = brand) */
      '.st{flex:none;width:8px;height:8px;border-radius:50%;background:' + ST1 + ';}',
      '.st.ok{background:' + OK_FILL + ';}',
      '.st.fail{background:' + BAD_FILL + ';}',
      '.st.wait{background:' + WARN_FILL + ';}',
      '.st.stop{background:' + D('grey-66', '#A4A8B2') + ';}',
      '.st.run{background:' + CB + ';animation:ai365AgPulse 1.1s ease-in-out infinite;}',
      '.ai365-ag-tbody{border-top:1px solid ' + ST2 + ';padding:10px 12px 12px;background:' + BG2 + ';display:flex;flex-direction:column;gap:8px;}',
      '.ai365-ag-fp{display:flex;align-items:center;gap:6px;font:' + CAP1 + ';color:' + FG2 + ';word-break:break-all;}',
      '.ai365-ag-fp svg{color:' + FG3 + ';}',
      '.ai365-ag-note{font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-meta code{font-family:' + MONO + ';font-size:12px;}',
      // 종료 코드 = DS Badge M 20 · r4 틴트 / exit codes = DS Badges M 20, r4, tint
      '.ex{flex:none;display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 6px;}',
      '.ex.ok{color:' + OK + ';background:' + OK_BG + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ex.bad{color:' + BAD + ';background:' + BAD_BG + ';box-shadow:inset 0 0 0 1px ' + BAD_BD + ';}',
      '.ai365-ag-out{margin:0;font-family:' + MONO + ';font-size:12px;line-height:1.55;white-space:pre-wrap;word-break:break-word;color:' + FG1 + ';background:' + BG1 + ';border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:10px 12px;max-height:360px;overflow:auto;}',
      '.ai365-ag-out .pr{color:' + FG_BRAND + ';font-weight:600;}',
      '.ai365-ag-out.bad{color:' + BAD + ';}',
      '.ai365-ag-diff{font-family:' + MONO + ';font-size:12px;line-height:1.55;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG1 + ';overflow:auto;max-height:440px;}',
      '.ai365-ag-diff .in{display:inline-block;min-width:100%;padding:4px 0;}',
      '.ai365-ag-diff .l{display:flex;white-space:pre;color:' + FG1 + ';}',
      '.ai365-ag-diff .l i{flex:none;width:44px;padding-right:10px;text-align:right;font-style:normal;color:' + FG4 + ';user-select:none;}',
      '.ai365-ag-diff .l span{padding-right:14px;}',
      // 더한 줄 = 성공 연한 바탕 + Success foreground 1, 지운 줄 = 위험 연한 바탕 + Danger foreground 1 / added lines = the light success ground, removed = the light danger ground
      '.ai365-ag-diff .l.a{background:' + OK_BG + ';color:' + OK + ';}',
      '.ai365-ag-diff .l.d{background:' + BAD_BG + ';color:' + BAD + ';}',
      '.ai365-ag-diff .l.a i{color:' + OK + ';opacity:.75;}',
      '.ai365-ag-diff .l.d i{color:' + BAD + ';opacity:.75;}',
      '.ai365-ag-diff .l.k{background:' + B170 + ';color:' + FG_BRAND + ';}',
      '.ai365-ag-diff .l.h{color:' + FG3 + ';font-weight:600;}',
      /* 승인 카드 = DS 메시지 바(경고: Warning background 1 · 1px Warning border 1 · r8, 아이콘 Warning foreground 1) · 상태 줄 · 요약 칩 · 오류 줄 /
         the approval card = a DS message bar (warning), the status line, the summary chip and the error line */
      '.ai365-ag-approval{border:1px solid ' + WARN_BD + ';background:' + WARN_BG + ';border-radius:' + R_MB + ';padding:12px;display:flex;flex-direction:column;gap:8px;}',
      '.ai365-ag-approval .hd{display:flex;align-items:center;gap:8px;font:' + B1 + ';color:' + FG1 + ';min-width:0;}',
      '.ai365-ag-approval .hd .ic{display:flex;color:' + WARN_IC + ';flex:none;}',
      '.ai365-ag-approval .hd b{font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-approval .rs{font:' + CAP1 + ';color:' + WARN_FG + ';}',
      '.ai365-ag-approval .ar{font-family:' + MONO + ';font-size:12px;line-height:1.5;color:' + FG1 + ';background:' + BG1 + ';border:1px solid ' + WARN_BD + ';border-radius:' + R8 + ';padding:6px 10px;white-space:pre-wrap;word-break:break-all;max-height:160px;overflow:auto;}',
      '.ai365-ag-approval .acts{display:flex;flex-wrap:wrap;gap:8px;}',
      '.ai365-ag-approval.done{border-color:' + ST2 + ';background:' + BG2 + ';}',
      '.ai365-ag-approval.done .hd .ic{color:' + FG3 + ';}',
      '.ai365-ag-approval.done .rs{color:' + FG3 + ';}',
      '.ai365-ag-approval .res{display:flex;align-items:center;gap:6px;font:' + CAP1S + ';}',
      '.ai365-ag-approval .res.allow,.ai365-ag-approval .res.always{color:' + OK + ';}',
      '.ai365-ag-approval .res.deny{color:' + BAD + ';}',
      '.ai365-ag-approval .res .at{font-weight:400;color:' + FG3 + ';}',
      /* 버튼 = DS 코어 버튼 M(r8 · 32 · Body 1 Strong): 기본 Secondary, .pri = Primary, .danger = 위험 채움(Danger background 3) / buttons = DS core buttons M: Secondary, .pri Primary, .danger the danger fill */
      '.ai365-ag-btn{height:32px;padding:0 12px;display:inline-flex;align-items:center;justify-content:center;gap:6px;border:1px solid ' + ST1 + ';border-radius:' + R_BTN + ';background:' + BG1 + ';font:' + B1S + ';color:' + FG1 + ';white-space:nowrap;transition:background .12s,border-color .12s,color .12s;}',
      '.ai365-ag-btn:hover:not(:disabled){background:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-ag-btn:active:not(:disabled){background:' + BG1_P + ';border-color:' + ST1_P + ';}',
      '.ai365-ag-btn.pri{min-width:96px;background:' + BRAND + ';border-color:transparent;color:' + FG_ON + ';}',
      '.ai365-ag-btn.pri:hover:not(:disabled){background:' + BRAND_H + ';border-color:transparent;}',
      '.ai365-ag-btn.pri:active:not(:disabled){background:' + BRAND_P + ';border-color:transparent;}',
      '.ai365-ag-btn.danger{min-width:96px;background:' + BAD_FILL + ';border-color:transparent;color:' + FG_ON + ';}',
      '.ai365-ag-btn.danger:hover:not(:disabled){background:' + BAD + ';border-color:transparent;}',
      '.ai365-ag-btn.danger:active:not(:disabled){background:' + BAD_SHADE + ';border-color:transparent;}',
      '.ai365-ag-btn:disabled{cursor:default;background:' + BG_DIS + ';border-color:' + ST_DIS + ';color:' + FG_DIS + ';}',
      '.ai365-ag-btn.pri:disabled,.ai365-ag-btn.danger:disabled{background:' + BG_DIS + ';border-color:transparent;color:' + FG_DIS + ';}',
      // 스피너 = 브랜드 머리 + Brand stroke 2 트랙 / the spinner = a brand head on a Brand stroke 2 track
      '.ai365-ag-spin{flex:none;width:14px;height:14px;border:2px solid ' + BSTROKE2 + ';border-top-color:' + CB + ';border-radius:50%;animation:ai365AgSpin .8s linear infinite;}',
      '.ai365-ag-spin.sm{width:12px;height:12px;}',
      '.ai365-ag-btn.pri .ai365-ag-spin{border-color:rgba(255,255,255,.45);border-top-color:' + FG_ON + ';}',
      '.ai365-ag-btn.pri:disabled .ai365-ag-spin{border-color:' + BSTROKE2 + ';border-top-color:' + CB + ';}',
      '.ai365-ag-status{display:flex;align-items:center;gap:8px;padding:6px 2px;font:' + B1 + ';color:' + FG2 + ';}',
      '.ai365-ag-status .stp{color:' + FG3 + ';font:' + CAP1 + ';}',
      '.ai365-ag-status.waiting .ai365-ag-spin{border-color:' + WARN_BD + ';border-top-color:' + WARN_FILL + ';}',
      '.ai365-ag-status.waiting{color:' + WARN_FG + ';}',
      // 요약 칩 = DS Tag Filled S(24 · r8) / the summary chip = a DS Tag Filled S
      '.ai365-ag-sum{align-self:flex-start;display:inline-flex;align-items:center;gap:6px;max-width:100%;min-height:24px;margin:2px 0 6px;font:' + CAP1 + ';color:' + FG3 + ';background:' + BG3 + ';border-radius:' + R_TAG + ';padding:4px 8px;}',
      '.ai365-ag-sum svg{color:' + OK + ';}',
      '.ai365-ag-sum .sep{color:' + FG4 + ';}',
      // 오류 줄 = DS 메시지 바(오류: Danger background 1 · 1px Danger border 1 · r8, 아이콘 Danger foreground 1) / the error line = a DS message bar (error)
      '.ai365-ag-err{display:flex;align-items:flex-start;gap:8px;color:' + FG1 + ';background:' + BAD_BG + ';border:1px solid ' + BAD_BD + ';border-radius:' + R_MB + ';padding:8px 12px;font:' + B1 + ';}',
      '.ai365-ag-err svg{margin-top:2px;color:' + BAD + ';flex:none;}',
      '.ai365-ag-mark{display:flex;align-items:center;gap:10px;margin:4px 0;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-mark .ln{flex:1;height:1px;background:' + ST2 + ';}',
      '.ai365-ag-mark.error{color:' + BAD + ';}',
      /* 입력줄 = 제품 시트 입력 카드(r24 · 1px Stroke 2 · Shadow 12 · 안쪽 16, 글자 Body 2, placeholder Foreground 4) / the composer = the product-sheet input card */
      '.ai365-ag-foot{padding:6px 24px 16px;}',
      '.ai365-ag-foot-in{max-width:820px;margin:0 auto;}',
      '.ai365-ag-queue{display:flex;flex-direction:column;gap:4px;margin:0 6px 8px;}',
      '.ai365-ag-qi{display:flex;align-items:center;gap:8px;font:' + B1 + ';color:' + FG2 + ';background:' + BG3 + ';border:1px dashed ' + ST1 + ';border-radius:' + R8 + ';padding:6px 12px;}',
      '.ai365-ag-qi .b{flex:none;display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';color:' + FGB2 + ';background:' + BRAND2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';border-radius:' + R_BADGE + ';padding:0 6px;}',
      '.ai365-ag-qi .t{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-comp{border:1px solid ' + ST2 + ';border-radius:' + R_COMP + ';background:' + BG1 + ';box-shadow:' + SH12 + ';padding:16px;transition:border-color .12s;}',
      '.ai365-ag-comp:focus-within{border-color:' + ST1 + ';}',
      '#ai365AgInput{display:block;width:100%;min-height:32px;max-height:200px;border:0;outline:0;resize:none;background:transparent;font:' + B2 + ';color:' + FG1 + ';padding:2px 2px 6px;overflow-y:auto;}',
      '#ai365AgInput::placeholder{color:' + FG4 + ';}',
      '.ai365-ag-crow{display:flex;align-items:center;gap:8px;padding-top:4px;}',
      '.ai365-ag-crow .sp{flex:1;}',
      // 권한 모드 · 모델 = 제품 시트 모델 알약(40 · 알약 · 1px Stroke 1 · Subtitle 2 + 셰브런 Foreground 3) / permission mode and model = the product-sheet model pill (40, pill, a 1px Stroke 1, Subtitle 2, a Foreground 3 chevron)
      '.ai365-ag-sel{appearance:none;-webkit-appearance:none;field-sizing:content;height:40px;max-width:240px;border:1px solid ' + ST1 + ';border-radius:' + R_FULL + ';padding:0 32px 0 16px;font:' + SUB2 + ';color:' + FG1 + ';background-color:' + BG1 + ';background-image:' + CHEV + ';background-repeat:no-repeat;background-position:right 14px center;cursor:pointer;transition:background-color .12s,border-color .12s;}',
      '.ai365-ag-sel:hover{background-color:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-ag-sel:active{background-color:' + BG1_P + ';border-color:' + ST1_P + ';}',
      '.ai365-ag-sel:focus{outline:0;}',
      '.ai365-ag-sel:focus-visible{box-shadow:' + RING + ';}',
      '.ai365-ag-sel:disabled{cursor:default;background-color:' + BG_DIS + ';border-color:' + ST_DIS + ';color:' + FG_DIS + ';}',
      // 보내기 · 멈춤 = 제품 시트 보내기(40 원 · 브랜드) / send and stop = the product-sheet send (a 40px brand circle)
      '.ai365-ag-send,.ai365-ag-stopb{flex:none;width:40px;height:40px;margin-left:4px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:' + FG_ON + ';background:' + BRAND + ';transition:background .12s;}',
      '.ai365-ag-send:hover:not(:disabled),.ai365-ag-stopb:hover:not(:disabled){background:' + BRAND_H + ';}',
      '.ai365-ag-send:active:not(:disabled),.ai365-ag-stopb:active:not(:disabled){background:' + BRAND_P + ';}',
      '.ai365-ag-send:disabled{background:' + BG_DIS + ';color:' + FG_DIS + ';cursor:default;}',
      '.ai365-ag-stopb:disabled{background:' + BG_DIS + ';color:' + FG_DIS + ';cursor:default;}',
      /* 빈 화면 · 오류 / empty and error states */
      '.ai365-ag-empty{margin:72px auto 0;max-width:460px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:10px;}',
      '.ai365-ag-empty .ic{width:48px;height:48px;border-radius:' + R12 + ';background:' + BRAND2 + ';color:' + CB + ';display:flex;align-items:center;justify-content:center;margin-bottom:6px;}',
      '.ai365-ag-empty h2{font:' + SUB1 + ';color:' + FG1 + ';}',
      '.ai365-ag-empty p{font:' + B1 + ';color:' + FG3 + ';}',
      '.ai365-ag-empty .ai365-ag-btn{margin-top:8px;}',
      '.ai365-ag-empty.bad h2{color:' + BAD + ';}',
      /* 파일 보기 / file viewer */
      '.ai365-ag-viewer{flex:1;min-height:0;display:flex;flex-direction:column;}',
      '.ai365-ag-vh{display:flex;align-items:center;gap:8px;padding:8px 10px 8px 8px;border-bottom:1px solid ' + ST2 + ';font:' + B1 + ';min-width:0;}',
      '.ai365-ag-vh > svg{color:' + FG3 + ';}',
      '.ai365-ag-vh b{font-weight:600;color:' + FG1 + ';white-space:nowrap;}',
      '.ai365-ag-vh .p{flex:1;min-width:0;font:' + CAP1 + ';color:' + FG3 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-vh .sz{font:' + CAP1 + ';color:' + FG3 + ';white-space:nowrap;}',
      '.ai365-ag-x{width:32px;height:32px;border-radius:' + R_BTN + ';display:flex;align-items:center;justify-content:center;color:' + FG2 + ';flex:none;}',
      '.ai365-ag-x:hover{background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-ag-x:active{background:' + SUB_P + ';color:' + FG2_BP + ';}',
      '.ai365-ag-vb{flex:1;min-height:0;overflow:auto;}',
      '.ai365-ag-vnote{padding:12px 16px;font:' + B1 + ';color:' + FG3 + ';}',
      '.ai365-ag-vnote.bad{color:' + BAD + ';}',
      '.ai365-ag-code{display:inline-block;min-width:100%;padding:10px 0 24px;font-family:' + MONO + ';font-size:12px;line-height:1.65;color:' + FG1 + ';}',
      '.ai365-ag-code .r{display:flex;white-space:pre;}',
      '.ai365-ag-code .r i{flex:none;width:52px;padding-right:14px;text-align:right;font-style:normal;color:' + FG4 + ';user-select:none;}',
      '.ai365-ag-code .r span{padding-right:18px;}',
      /* 환경 패널(바탕 Background 3, 줄 hover = 더 밝은 Background 2(DS Nav 서랍 방식), 선택 = Subtle selected, 개수 = DS Badge 브랜드 틴트) /
         environment panel (Background 3; row hover = the lighter Background 2, as in the DS Nav drawer; selected = Subtle selected; counts = brand tint badges) */
      '.ai365-ag-env{min-height:0;overflow-y:auto;border-left:1px solid ' + ST2 + ';background:' + BG3 + ';}',
      '.ai365-ag-sec{border-bottom:1px solid ' + ST2 + ';}',
      '.ai365-ag-sec.flash{animation:ai365AgFlash 1s ease;}',
      '.ai365-ag-sech{width:100%;display:flex;align-items:center;gap:8px;padding:12px 12px 10px 16px;font:' + B1S + ';color:' + FG1 + ';text-align:left;transition:background .12s;}',
      '.ai365-ag-sech:hover{background:' + BG2 + ';}',
      '.ai365-ag-sech:active{background:' + BG3_P + ';}',
      '.ai365-ag-sech .cnt{display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';color:' + FGB2 + ';background:' + BRAND2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';border-radius:' + R_BADGE + ';padding:0 6px;}',
      '.ai365-ag-sech .cv{margin-left:auto;display:flex;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-ag-sec.shut .ai365-ag-sech .cv{transform:rotate(-90deg);}',
      '.ai365-ag-sec.shut .ai365-ag-secb{display:none;}',
      '.ai365-ag-secb{padding:0 12px 12px 16px;font:' + CAP1 + ';color:' + FG2 + ';}',
      '.ai365-ag-kv{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:8px 16px;margin:0;}',
      '.ai365-ag-kv dt{color:' + FG3 + ';font-weight:400;}',
      '.ai365-ag-kv dd{margin:0;min-width:0;color:' + FG1 + ';overflow-wrap:anywhere;}',
      '.ai365-ag-kv dd .ln{display:block;}',
      '.ai365-ag-kv .mu,.ai365-ag-mu{color:' + FG3 + ';}',
      '.ai365-ag-kv .br{display:inline-flex;align-items:center;gap:4px;font-weight:600;}',
      '.ai365-ag-kv .br svg{color:' + FG3 + ';}',
      '.ai365-ag-ctx{display:flex;align-items:center;gap:10px;}',
      '.ai365-ag-ctx .bar{flex:1;height:6px;border-radius:' + R_FULL + ';background:' + BG5 + ';overflow:hidden;}',
      '.ai365-ag-ctx .bar i{display:block;height:100%;border-radius:' + R_FULL + ';background:' + CB + ';transition:width .3s;}',
      '.ai365-ag-ctx.mid .bar i{background:' + WARN_FILL + ';}',
      '.ai365-ag-ctx.hi .bar i{background:' + BAD_FILL + ';}',
      '.ai365-ag-ctx .v{min-width:36px;text-align:right;font:' + CAP1S + ';color:' + FG1 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-mu{margin-top:6px;font:' + CAP1 + ';}',
      '.ai365-ag-none{padding:2px 0;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-ftree{max-height:340px;overflow:auto;margin:0 -6px;padding:0 6px;}',
      '.ai365-ag-froot{display:flex;align-items:center;gap:6px;padding:2px 2px 6px;font:' + CAP1 + ';color:' + FG1 + ';min-width:0;}',
      '.ai365-ag-froot svg{color:' + FG3 + ';flex:none;}',
      '.ai365-ag-froot b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      // 파일 나무 줄 = DS Nav 항목 S 모양(24 · r4) / file-tree rows shaped like DS Nav items S (24, r4)
      '.ai365-ag-fnode{width:100%;height:24px;display:flex;align-items:center;gap:4px;padding-right:6px;border-radius:' + R_NAV + ';font:' + CAP1 + ';color:' + FG2 + ';text-align:left;white-space:nowrap;transition:background .1s;}',
      '.ai365-ag-fnode:hover{background:' + BG2 + ';color:' + FG2_H + ';}',
      '.ai365-ag-fnode:active{background:' + BG3_P + ';}',
      '.ai365-ag-fnode.on{background:' + SUB_S + ';color:' + FG1 + ';font-weight:600;}',
      '.ai365-ag-fnode .cv{flex:none;width:13px;display:flex;color:' + FG3 + ';transition:transform .12s;}',
      '.ai365-ag-fnode.open .cv{transform:rotate(90deg);}',
      '.ai365-ag-fnode > svg{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-fnode .nm{min-width:0;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-fnode .sz{margin-left:auto;padding-left:8px;font:' + CAP2 + ';color:' + FG4 + ';}',
      '.ai365-ag-fnote{height:24px;display:flex;align-items:center;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-fnote.bad{color:' + BAD + ';}',
      '.ai365-ag-tlist{display:flex;flex-direction:column;gap:6px;max-height:300px;overflow:auto;}',
      '.ai365-ag-titem{flex:none;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG1 + ';overflow:hidden;}',
      '.ai365-ag-tih{width:100%;display:flex;align-items:center;gap:6px;padding:6px 8px;font:' + CAP1 + ';text-align:left;}',
      '.ai365-ag-tih:hover{background:' + BG1_H + ';}',
      '.ai365-ag-tih .cmd{flex:1;min-width:0;font-family:' + MONO + ';color:' + FG1 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-titem .ai365-ag-out{border:0;border-top:1px solid ' + ST2 + ';border-radius:0;max-height:220px;font-size:12px;}',
      '.ai365-ag-task{display:flex;align-items:center;gap:8px;padding:4px 0;font:' + CAP1 + ';}',
      '.ai365-ag-task .lb{flex:1;min-width:0;color:' + FG1 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-task .du{font:' + CAP1 + ';color:' + FG3 + ';}',
      /* 대화 상자 = DS Dialog(600 · r16 · 안쪽 24 · Shadow 64, 제목 Subtitle 1, 제목 → 본문 16, 본문 → 버튼 20, CTA 36 알약), 입력칸 = DS Outline 입력 /
         dialogs = DS Dialog (600, r16, 24 padding, Shadow 64; Subtitle 1 title; 16 title-to-body, 20 body-to-buttons; 36px pill CTAs); fields = DS Outline inputs */
      '.ai365-ag-ov{position:fixed;inset:0;z-index:150;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;padding:20px;}',
      '.ai365-ag-dlg{width:600px;max-width:100%;max-height:calc(100vh - 40px);overflow:auto;background:' + BG1 + ';border-radius:' + R_DLG + ';box-shadow:' + SH64 + ';padding:24px;display:flex;flex-direction:column;gap:16px;color:' + FG1 + ';}',
      '.ai365-ag-dlg h3{font:' + SUB1 + ';}',
      '.ai365-ag-dlg .ds{margin-top:0;font:' + B1 + ';color:' + FG1 + ';}',
      // 필드 = DS Field(라벨 Body 1 · Foreground 1, 라벨 → 칸 2px, 칸 → 안내 4px) / fields = DS Field (Body 1 Foreground 1 labels, 2px label-to-control, 4px control-to-message)
      '.ai365-ag-fld{display:flex;flex-direction:column;gap:2px;min-width:0;font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-fld > .ai365-ag-fsub{margin-top:2px;}',
      '.ai365-ag-in{width:100%;height:32px;' + 'border:1px solid ' + ST1 + ';border-bottom-color:' + ACC + ';border-radius:' + R_IN + ';padding:0 10px;font:' + B1 + ';color:' + FG1 + ';background-color:' + BG1 + ';outline:0;transition:border-color .12s,box-shadow .12s;}',
      '.ai365-ag-in::placeholder{color:' + FG4 + ';}',
      '.ai365-ag-in:hover{border-color:' + ST1_H + ';border-bottom-color:' + ACC_H + ';}',
      '.ai365-ag-in:focus{border-bottom-color:' + CB + ';box-shadow:inset 0 -1px 0 ' + CB + ';}',
      '.ai365-ag-in[readonly]{background-color:transparent;}',
      '.ai365-ag-in:disabled{background-color:transparent;border-color:' + ST_DIS + ';color:' + FG_DIS + ';cursor:not-allowed;}',
      'select.ai365-ag-in{appearance:none;-webkit-appearance:none;padding-right:32px;background-image:' + CHEV + ';background-repeat:no-repeat;background-position:right 12px center;cursor:pointer;}',
      '.ai365-ag-row2{display:grid;grid-template-columns:1fr 1fr;gap:12px;}',
      '.ai365-ag-chips{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:-8px;}',
      '.ai365-ag-chips .lb{margin-right:2px;font:' + CAP1 + ';color:' + FG3 + ';}',
      // 추천 폴더 칩 = DS Interaction tag Brand S(24 · r8) / suggestion chips = DS Interaction tags Brand S (24, r8)
      '.ai365-ag-chip{height:24px;display:inline-flex;align-items:center;gap:4px;max-width:220px;padding:0 8px;border:0;border-radius:' + R_TAG + ';background:' + BRAND2 + ';font:' + CAP1 + ';color:' + FGB2 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-chip:hover{color:' + D('fg-brand-2-hover', '#2E2FAC') + ';background:' + BRAND2_H + ';}',
      '.ai365-ag-hint2{margin-top:-12px;font:' + CAP1 + ';color:' + FG3 + ';}',
      // 대화 상자 오류 = DS 메시지 바(오류, 아이콘 포함) / dialog errors = a DS message bar (error, with its icon)
      '.ai365-ag-derr{font:' + CAP1 + ';color:' + FG1 + ';background:' + BAD_BG + ' ' + ERR_IC + ' no-repeat 12px 10px/16px;border:1px solid ' + BAD_BD + ';border-radius:' + R_MB + ';padding:10px 12px 10px 36px;}',
      '.ai365-ag-dlg .acts{display:flex;justify-content:flex-end;gap:8px;margin-top:4px;}',
      '.ai365-ag-dlg .acts .ai365-ag-btn{height:36px;border-radius:' + R_FULL + ';padding:0 16px;font:' + SUB2 + ';}',
      '.ai365-ag-dname{font:' + B1S + ';background:' + BG3 + ';border-radius:' + R8 + ';padding:8px 12px;word-break:break-all;}',
      /* ── 2차 · 3차 / phases 2 and 3 ── */
      '@keyframes ai365AgRing{0%{box-shadow:0 0 0 3px ' + B110 + ';}100%{box-shadow:0 0 0 0 transparent;}}',
      '.ai365-ag-ring{animation:ai365AgRing 1.4s ease;}',
      '.dot.unseen{background:transparent !important;border:2px solid ' + CB + ';}',
      '.ai365-ag-sess > .dot.unseen{width:8px;height:8px;}',
      '.ai365-ag-sess .av .dot.unseen{background:' + BG1 + ' !important;border-color:' + CB + ';}',
      /* 슬래시 팝업 = DS Menu(r12 · 안쪽 4 · Shadow 16, 항목 32 · r6, 고른 항목 = Subtle selected) / slash popup = a DS Menu */
      '.ai365-ag-comp{position:relative;}',
      '.ai365-ag-slash{position:absolute;left:0;right:0;bottom:calc(100% + 8px);z-index:40;max-height:300px;overflow-y:auto;background:' + BG1 + ';border:0;border-radius:' + R_MENU + ';box-shadow:' + SH16 + ';padding:4px;}',
      '.ai365-ag-scmd{display:flex;align-items:center;gap:8px;min-width:0;min-height:32px;padding:6px;border-radius:' + R_ITEM + ';font:' + B1 + ';color:' + FG2 + ';cursor:pointer;}',
      '.ai365-ag-scmd:hover{background:' + SUB_H + ';color:' + FG2_H + ';}',
      '.ai365-ag-scmd.on{background:' + SUB_S + ';color:' + FG1 + ';}',
      '.ai365-ag-scmd .nm{flex:none;font-family:' + MONO + ';font-size:13px;font-weight:600;color:' + FG1 + ';}',
      '.ai365-ag-scmd.on .nm{color:' + FG_BRAND + ';}',
      '.ai365-ag-scmd .ar{flex:none;font-family:' + MONO + ';font-size:12px;color:' + FG3 + ';}',
      '.ai365-ag-scmd .ds{flex:1;min-width:0;font:' + CAP1 + ';color:' + FG3 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      // 범위 배지 = DS Badge M 20 · r4 틴트(기본 = informative, 폴더 = success, 전역 = brand, 스킬 = warning) / scope badges = DS Badges M 20, r4, tint
      '.ai365-ag-sb{flex:none;display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 6px;background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      '.ai365-ag-sb.folder{background:' + OK_BG + ';color:' + OK + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ai365-ag-sb.global{background:' + BRAND2 + ';color:' + FGB2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';}',
      '.ai365-ag-sb.skill{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-ag-snote{padding:8px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-sel.plan{color:' + FG_BRAND + ';}',
      /* 사용자 말풍선: 스티어링 태그 · 명령 · ⟲ 되돌리기 / user bubbles: steer tag, commands, restore */
      '.ai365-ag-msg.user,.ai365-ag-msg.pend{position:relative;}',
      '.ai365-ag-msg .tg{display:block;width:max-content;margin:0 0 4px;font:' + CAP2S + ';color:' + FGB2 + ';background:' + BRAND2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';border-radius:' + R_BADGE + ';padding:3px 6px;}',
      '.ai365-ag-msg.user.steer,.ai365-ag-msg.pend.steer{background:' + B170 + ';border:1px dashed ' + B110 + ';}',
      '.ai365-ag-msg.user .cn{font-family:' + MONO + ';font-weight:600;color:' + FG_BRAND + ';}',
      '.ai365-ag-msg.user.dropped{opacity:.62;background:' + BG3 + ';border:1px dashed ' + ST1 + ';}',
      '.ai365-ag-msg.user.dropped .tg{color:' + FG3 + ';background:' + BG4 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      '.ai365-ag-msg.user.has-cp::before{content:"";position:absolute;right:100%;top:0;bottom:0;width:46px;}',
      // ⟲ = DS Secondary 아이콘 버튼 M(32 · r8) / restore = a DS Secondary icon button M (32, r8)
      '.ai365-ag-rst{position:absolute;right:calc(100% + 8px);top:50%;transform:translateY(-50%);width:32px;height:32px;border-radius:' + R_BTN + ';display:flex;align-items:center;justify-content:center;color:' + FG2 + ';background:' + BG1 + ';border:1px solid ' + ST1 + ';opacity:0;transition:opacity .12s,color .12s,background .12s;}',
      '.ai365-ag-msg.user:hover .ai365-ag-rst,.ai365-ag-rst:focus-visible{opacity:1;}',
      '.ai365-ag-rst:hover{color:' + FG2_BH + ';background:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-ag.busy .ai365-ag-rst{display:none;}',
      /* 플랜 = 브랜드 옅은 카드(Brand 170 · 1px Brand stroke 2 · r8) · 명령 결과 카드(Background 2 · Stroke 2) / the plan = a light brand card; command results = a Background 2 card */
      '.ai365-ag-msg.agent.plan{border:1px solid ' + BSTROKE2 + ';background:' + B170 + ';border-radius:' + R_CARD + ';padding:12px 16px;}',
      '.ai365-ag-msg.agent.plan .ph{display:flex;align-items:center;gap:6px;margin-bottom:6px;font:' + B1S + ';color:' + FG_BRAND + ';}',
      '.ai365-ag-msg.agent.plan .pa{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;padding-top:10px;border-top:1px solid ' + BRAND2 + ';}',
      '.ai365-ag-msg.agent.cmd{border:1px solid ' + ST2 + ';background:' + BG2 + ';border-radius:' + R_CARD + ';padding:10px 14px;font:' + B1 + ';}',
      /* 서브에이전트 카드(프로필 배지 = DS Badge 틴트: explorer = brand · worker = success · reviewer = warning) / subagent cards (profile badges = DS tint badges) */
      '.ai365-ag-tool.task > .ai365-ag-trow .ic{color:' + CB + ';}',
      '.ai365-ag-pr{flex:none;display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 6px;background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      '.ai365-ag-pr.explorer{background:' + BRAND2 + ';color:' + FGB2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';}',
      '.ai365-ag-pr.worker{background:' + OK_BG + ';color:' + OK + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ai365-ag-pr.reviewer{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-ag-tool .tn{flex:none;font:' + CAP1 + ';color:' + FG3 + ';white-space:nowrap;}',
      '.ai365-ag-tlb{font:' + CAP1S + ';color:' + FG3 + ';}',
      '.ai365-ag-tprompt{max-height:150px;}',
      '.ai365-ag-sub{display:flex;flex-direction:column;gap:6px;padding-left:10px;border-left:2px solid ' + ST2 + ';}',
      '.ai365-ag-sub > .ai365-ag-note{padding:2px 0;}',
      '.ai365-ag-stext{font:' + B1 + ';color:' + FG2 + ';word-break:break-word;}',
      '.ai365-ag-stext p{margin:2px 0;}',
      '.ai365-ag-tres{font:' + B1 + ';color:' + FG1 + ';background:' + BG1 + ';border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:8px 12px;word-break:break-word;max-height:360px;overflow:auto;}',
      '.ai365-ag-tres.bad{color:' + BAD + ';}',
      /* 훅 줄 / hook lines */
      '.ai365-ag-hook{border:1px dashed ' + ST1 + ';border-radius:' + R8 + ';background:' + BG2 + ';}',
      '.ai365-ag-hook[data-decision="block"]{border-color:' + BAD_BD + ';background:' + BAD_BG + ';}',
      '.ai365-ag-hrow{width:100%;display:flex;align-items:center;gap:8px;min-height:32px;padding:4px 10px;font:' + CAP1 + ';color:' + FG2 + ';text-align:left;}',
      '.ai365-ag-hrow .ic{display:flex;color:' + FG3 + ';flex:none;}',
      '.ai365-ag-hrow .ev{flex:none;font-weight:600;color:' + FG2 + ';}',
      '.ai365-ag-hrow .cm{flex:1;min-width:0;font-family:' + MONO + ';font-size:12px;color:' + FG3 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-hrow .du{flex:none;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-hrow .cv{flex:none;display:flex;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-ag-hook.open .ai365-ag-hrow .cv{transform:rotate(90deg);}',
      '.ex.block{color:' + BAD + ';background:' + BAD_BG + ';box-shadow:inset 0 0 0 1px ' + BAD_BD + ';}',
      '.ex.to{color:' + WARN_FG + ';background:' + WARN_BG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-ag-hbody{padding:0 10px 10px;display:flex;flex-direction:column;gap:6px;}',
      /* 압축 칩 = DS Interaction tag Filled S(24 · r8) / the compact chip = a DS Interaction tag Filled S */
      '.ai365-ag-compact{display:flex;flex-direction:column;align-items:center;gap:6px;margin:4px 0;}',
      '.ai365-ag-cphd{display:inline-flex;align-items:center;gap:6px;max-width:100%;min-height:24px;font:' + CAP1 + ';color:' + FG2 + ';background:' + BG3 + ';border:0;border-radius:' + R_TAG + ';padding:4px 8px;}',
      '.ai365-ag-cphd:hover{background:' + BG3_H + ';color:' + FG2_H + ';}',
      '.ai365-ag-cphd .ic{display:flex;color:' + CB + ';}',
      '.ai365-ag-cphd .sc{display:inline-flex;align-items:center;height:16px;font:' + CAP2S + ';color:' + FGB2 + ';background:' + BRAND2 + ';border-radius:' + R_BADGE + ';padding:0 4px;}',
      '.ai365-ag-cbody{align-self:stretch;font:' + B1 + ';color:' + FG2 + ';background:' + BG2 + ';border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:10px 14px;word-break:break-word;}',
      '.ai365-ag-mark.checkpoint{color:' + FG_BRAND + ';}',
      '.ai365-ag-mark.checkpoint svg{flex:none;}',
      /* 완료 알림 줄 / completion-notice line */
      '.ai365-ag-notify{display:flex;align-items:center;gap:6px;padding:2px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-notify svg{flex:none;color:' + OK + ';}',
      '.ai365-ag-notify.bad{color:' + BAD + ';}',
      '.ai365-ag-notify.bad svg{color:' + BAD + ';}',
      /* 환경 패널: Connectors · Changes · Outputs · 서브에이전트 행 / environment panel: connectors, changes, outputs, subagent rows */
      '.ai365-ag-clist{display:flex;flex-direction:column;gap:2px;}',
      '.ai365-ag-conn{display:flex;align-items:flex-start;gap:8px;padding:4px 2px;border-radius:' + R_NAV + ';font:' + CAP1 + ';color:' + FG2 + ';cursor:pointer;}',
      '.ai365-ag-conn:hover{background:' + BG2 + ';}',
      // 체크박스 = DS 체크박스 / checkboxes = the DS checkbox
      '.ai365-ag-conn input{' + CHK + 'margin:0;cursor:pointer;}',
      '.ai365-ag-conn input:hover{border-color:' + ACC_H + ';}',
      '.ai365-ag-conn input:checked{' + CHK_ON + '}',
      '.ai365-ag-conn input:disabled{border-color:' + ST_DIS + ';background-color:' + BG_DIS + ';}',
      '.ai365-ag-conn .tx{min-width:0;display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;}',
      '.ai365-ag-conn .nm{font-weight:600;color:' + FG1 + ';overflow-wrap:anywhere;}',
      '.ai365-ag-conn .sv{flex-basis:100%;font:' + CAP1 + ';color:' + FG3 + ';overflow-wrap:anywhere;}',
      // 종류 배지 = DS Badge S 16 · r4 틴트 / kind badges = DS Badges S 16, r4, tint
      '.ai365-ag-kd{flex:none;display:inline-flex;align-items:center;height:16px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 4px;background:' + BRAND2 + ';color:' + FGB2 + ';}',
      '.ai365-ag-kd.action{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-ag-kd.gone{background:' + BG4 + ';color:' + FG3 + ';}',
      '.ai365-ag-conn.gone{cursor:default;opacity:.75;}',
      '.ai365-ag-conn.gone:hover{background:none;}',
      '.ai365-ag-conn.gone input{cursor:default;}',
      '.ai365-ag-chs{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-bottom:6px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-chs .br{display:inline-flex;align-items:center;gap:4px;font-weight:600;color:' + FG2 + ';}',
      '.ai365-ag-chs .a,.ai365-ag-chf .a{color:' + OK + ';font-weight:700;}',
      '.ai365-ag-chs .d,.ai365-ag-chf .d{color:' + BAD + ';font-weight:700;}',
      '.ai365-ag-chl{max-height:260px;overflow:auto;margin:0 -6px;padding:0 6px;}',
      '.ai365-ag-chf{width:100%;height:24px;display:flex;align-items:center;gap:6px;padding:0 6px;border-radius:' + R_NAV + ';font:' + CAP1 + ';color:' + FG2 + ';text-align:left;white-space:nowrap;}',
      '.ai365-ag-chf:hover{background:' + BG2 + ';color:' + FG2_H + ';}',
      '.ai365-ag-chf.on{background:' + SUB_S + ';color:' + FG1 + ';font-weight:600;}',
      '.ai365-ag-chf .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-chf .ds,.ai365-ag-chf .bn{flex:none;font:' + CAP1 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-chf .bn{color:' + FG3 + ';}',
      // git 상태 글자: 더함 · 새것 = 성공, 지움 = 위험, 이름 바꿈 = 브랜드, 고침 = 경고 / git letters: added and untracked = success, deleted = danger, renamed = brand, modified = warning
      '.ai365-ag-cs{flex:none;width:16px;text-align:center;font-family:' + MONO + ';font-size:12px;font-weight:700;color:' + FG3 + ';}',
      '.ai365-ag-cs.m{color:' + WARN_IC + ';}',
      '.ai365-ag-cs.a,.ai365-ag-cs.u{color:' + OK + ';}',
      '.ai365-ag-cs.d{color:' + BAD + ';}',
      '.ai365-ag-cs.r{color:' + FG_BRAND + ';}',
      '.ai365-ag-acts2{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;}',
      // 작은 버튼 = DS 버튼 S(24 · Caption 1) / small buttons = DS buttons S (24, Caption 1)
      '.ai365-ag-btn.sm{height:24px;padding:0 8px;font:' + CAP1 + ';gap:4px;}',
      '.ai365-ag-olist{display:flex;flex-direction:column;gap:2px;max-height:260px;overflow:auto;margin:0 -6px;padding:0 6px;}',
      '.ai365-ag-orow{display:flex;align-items:center;gap:2px;}',
      '.ai365-ag-ofile{flex:1;min-width:0;height:24px;display:flex;align-items:center;gap:6px;padding:0 6px;border-radius:' + R_NAV + ';font:' + CAP1 + ';color:' + FG2 + ';text-align:left;white-space:nowrap;}',
      '.ai365-ag-ofile:hover{background:' + BG2 + ';color:' + FG2_H + ';}',
      '.ai365-ag-ofile:disabled{color:' + FG_DIS + ';cursor:default;background:none;}',
      '.ai365-ag-ofile > svg{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-ofile .nm{min-width:0;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-ofile .sz,.ai365-ag-ofile .tm{flex:none;font:' + CAP2 + ';color:' + FG4 + ';}',
      '.ai365-ag-ofile .sz{margin-left:auto;}',
      '.ai365-ag-kb{flex:none;display:inline-flex;align-items:center;height:16px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 4px;background:' + OK_BG + ';color:' + OK + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ai365-ag-kb.modified{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      '.ai365-ag-kb.gone{background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      // 내려받기 = DS Subtle 아이콘 버튼 S(24 · r8, 패널 위 hover = Background 2) / download = a DS Subtle icon button S (24, r8; Background 2 hover on the panel)
      '.ai365-ag-dl{flex:none;width:24px;height:24px;display:flex;align-items:center;justify-content:center;border-radius:' + R_BTN + ';color:' + FG2 + ';}',
      '.ai365-ag-dl:hover{background:' + BG2 + ';color:' + FG2_BH + ';}',
      '.ai365-ag-dl:active{background:' + BG3_P + ';color:' + FG2_BP + ';}',
      'button.ai365-ag-task{width:100%;border-radius:' + R_NAV + ';text-align:left;padding:4px;color:' + FG2 + ';}',
      'button.ai365-ag-task:hover{background:' + BG2 + ';}',
      '.ai365-ag-task .ic{display:flex;color:' + CB + ';flex:none;}',
      /* 뷰어의 diff · 대화 상자 textarea / the viewer diff and the dialog textarea */
      '.ai365-ag-vb > .ai365-ag-diff{max-height:none;border:0;border-radius:0;}',
      '.ai365-ag-vh .ai365-ag-cs{width:auto;padding:0 6px;border-radius:' + R_BADGE + ';background:' + BG5 + ';}',
      // 여러 줄 입력 = DS Textarea(입력과 같은 토큰, 위 6 · 좌우 12) / the multi-line field = a DS Textarea (the input tokens; 6 top, 12 sides)
      'textarea.ai365-ag-in{height:auto;min-height:84px;padding:6px 12px;resize:vertical;}',
      '.ai365-ag-fldh{display:flex;align-items:center;justify-content:space-between;gap:8px;}',
      /* ── 폴더 고르기(2026-10-19): [찾아보기…] · 앱 안 탐색기 · 추가 폴더 대화 상자 · 규칙 범위 / folder picking: Browse, the in-app explorer, extra folders, rule scopes ── */
      '.ai365-ag-frow{display:flex;align-items:center;gap:8px;min-width:0;}',
      '.ai365-ag-frow .ai365-ag-in{flex:1;min-width:0;}',
      '.ai365-ag-frow > .ai365-ag-btn{flex:none;height:32px;}',
      '.ai365-ag-fsub{display:flex;align-items:flex-start;gap:10px;min-width:0;}',
      '.ai365-ag-fsub.mid{align-items:center;}',
      '.ai365-ag-pickhint{flex:1;min-width:0;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-pickhint.bad{color:' + WARN_FG + ';}',
      // 글자 링크 = DS 링크(Brand foreground link) / text links = the DS link colour
      '.ai365-ag-link{flex:none;margin-left:auto;padding:0;border:0;background:none;font:' + CAP1S + ';color:' + FG_LINK + ';}',
      '.ai365-ag-link:hover{text-decoration:underline;}',
      '.ai365-ag-link:disabled{color:' + FG_DIS + ';cursor:default;text-decoration:none;}',
      '.ai365-ag-ov.ai365-ag-ov2{z-index:151;background:rgba(0,0,0,.2);}',
      '.ai365-ag-bdlg{width:600px;}',   // 아래 새 세션 대화 상자(600px)를 가로로 덮는다 / covers the 600px dialog below it
      '.ai365-ag-bcrumbs{display:flex;flex-wrap:wrap;align-items:center;gap:2px;min-width:0;margin-top:-8px;font:' + CAP1 + ';}',
      // 경로 조각 = DS Subtle 버튼 S(24 · r8), 지금 위치 = Foreground 1 semibold / crumbs = DS Subtle buttons S; the current one in Foreground 1 semibold
      '.ai365-ag-bc{max-width:200px;height:24px;display:inline-flex;align-items:center;padding:0 8px;border-radius:' + R_BTN + ';color:' + FG2 + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ai365-ag-bc:hover{background:' + SUB_H + ';color:' + FG2_H + ';}',
      '.ai365-ag-bc.on{color:' + FG1 + ';font-weight:600;}',
      '.ai365-ag-bsep{display:flex;color:' + FG4 + ';}',
      '.ai365-ag-blist{height:300px;overflow-y:auto;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:4px;}',
      '.ai365-ag-bgrp{padding:6px 8px 2px;font:' + CAP1S + ';color:' + FG3 + ';}',
      '.ai365-ag-brow{width:100%;height:32px;display:flex;align-items:center;gap:8px;padding:0 8px;border-radius:' + R_ITEM + ';font:' + B1 + ';color:' + FG2 + ';text-align:left;}',
      '.ai365-ag-brow:hover{background:' + SUB_H + ';color:' + FG2_H + ';outline:0;}',
      '.ai365-ag-brow:active{background:' + SUB_P + ';}',
      '.ai365-ag-brow > svg{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-brow .nm{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-bnote{padding:12px 8px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-bnote.bad{color:' + BAD + ';}',
      '.ai365-ag-bdlg .acts .sp{flex:1;}',
      '.ai365-ag-xlist{display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto;}',
      '.ai365-ag-xrow{display:flex;align-items:center;gap:8px;min-width:0;}',
      '.ai365-ag-xrow code{flex:1;min-width:0;font-family:' + MONO + ';font-size:12px;color:' + FG2 + ';background:' + BG3 + ';border-radius:' + R8 + ';padding:8px 12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-xnone{padding:2px 0;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-approval .ai365-ag-btn .sc{display:inline-block;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom;}',
      '.ai365-ag-approval .ai365-ag-btn .sc.code{font-family:' + MONO + ';font-size:12px;}',
      /* ── 내 컴퓨터 폴더(2026-10-20): 사이드바 태그 · 안내 줄(DS 메시지 바: 경고, 거부 = 오류) · 대화 상자 블록 · 연결 상태 · 빈 화면 버튼 둘 ──
         folders on my computer: the sidebar tag, the bar (a DS message bar: warning; denied = error), the dialog block, the state badge, two empty-state buttons */
      '.ai365-ag-sgh .tag{flex:none;display:inline-flex;align-items:center;height:16px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 4px;background:' + BRAND2 + ';color:' + FGB2 + ';}',
      '.ai365-ag-fsbar{flex:none;display:flex;align-items:center;gap:10px;box-sizing:border-box;width:calc(100% - 56px);max-width:764px;margin:12px auto 0;padding:6px 8px 6px 12px;min-height:36px;border:1px solid ' + WARN_BD + ';background:' + WARN_BG + ';border-radius:' + R_MB + ';font:' + CAP1 + ';color:' + FG1 + ';}',
      '.ai365-ag-fsbar .ic{display:flex;flex:none;color:' + WARN_IC + ';}',
      '.ai365-ag-fsbar .tx{flex:1;min-width:0;overflow-wrap:anywhere;}',
      '.ai365-ag-fsbar .ai365-ag-btn{flex:none;}',
      '.ai365-ag-fsbar[data-state="denied"]{border-color:' + BAD_BD + ';background:' + BAD_BG + ';color:' + FG1 + ';}',
      '.ai365-ag-fsbar[data-state="denied"] .ic{color:' + BAD + ';}',
      '.ai365-ag-fsnew{display:flex;flex-direction:column;align-items:flex-start;gap:6px;}',
      '.ai365-ag-fsnew .ai365-ag-hint2{margin-top:0;}',
      '.ai365-ag-or{display:flex;align-items:center;gap:10px;margin:2px 0 -2px;font:' + CAP1S + ';color:' + FG3 + ';}',
      '.ai365-ag-or::before,.ai365-ag-or::after{content:"";flex:1;height:1px;background:' + ST2 + ';}',
      '.ai365-ag-dlg .ai365-ag-or + .ds{margin-top:0;}',   // 구분선 아래 = 서버 폴더 설명 / below the divider it describes server folders
      '.ai365-ag-fsst{display:inline-flex;align-items:center;height:16px;margin-left:6px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 4px;vertical-align:1px;white-space:nowrap;}',
      '.ai365-ag-fsst.ok{background:' + OK_BG + ';color:' + OK + ';}',
      '.ai365-ag-fsst.no{background:' + BG4 + ';color:' + FG3 + ';}',
      '.ai365-ag-fsst.ask{background:' + WARN_BG + ';color:' + WARN_FG + ';}',
      '.ai365-ag-empty .acts{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:8px;}',
      '.ai365-ag-empty .acts .ai365-ag-btn{margin-top:0;}',
      /* ── 4차(2026-12-22): 흘러나오는 답 · [다시 시도] · 다시 연결하는 중 · 승인 미리보기 · 허용 규칙 ──
         phase 4: the live answer, [Retry], reconnecting, the approval preview and allow rules */
      '.ai365-ag-msg.agent.live{min-height:22px;}',
      '.ai365-ag-err .tx{flex:1;min-width:0;}',
      '.ai365-ag-err .ai365-ag-btn{flex:none;align-self:center;margin:-4px 0;}',
      '.ai365-ag-mark .ai365-ag-btn{flex:none;}',
      '.ai365-ag-mark.retry svg{flex:none;color:' + FG3 + ';}',
      // 구분 줄의 ⟲ 는 줄 안에 놓고, 줄에 올리거나 초점이 가면 보인다(실행 중엔 .busy 규칙이 숨긴다) / the divider's restore button sits inline and shows on hover or focus (.busy hides it while running)
      '.ai365-ag-mark.retry .ai365-ag-rst{position:static;transform:none;width:28px;height:28px;}',
      '.ai365-ag-mark.retry:hover .ai365-ag-rst{opacity:1;}',
      '.ai365-ag-mark.retry .ai365-ag-rst svg{color:inherit;}',
      '.ai365-ag-status .ai365-ag-reconn{font:' + CAP1 + ';color:' + WARN_FG + ';}',
      '.ai365-ag-status.reconn .ai365-ag-spin{border-color:' + WARN_BD + ';border-top-color:' + WARN_FILL + ';}',
      '.ai365-ag-status.gone svg{flex:none;color:' + BAD + ';}',
      '.ai365-ag-status.gone .ai365-ag-reconn{color:' + BAD + ';}',
      '.ai365-ag-apv{display:flex;flex-direction:column;gap:6px;min-width:0;}',
      '.ai365-ag-apvh{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-apvh .ds{font-variant-numeric:tabular-nums;}',
      '.ai365-ag-apvh .ds .a{color:' + OK + ';font-weight:700;}',
      '.ai365-ag-apvh .ds .d{color:' + BAD + ';font-weight:700;}',
      '.ai365-ag-apv .ai365-ag-diff{max-height:320px;border-color:' + WARN_BD + ';}',
      '.ai365-ag-apv .ai365-ag-link{align-self:flex-start;margin-left:0;}',
      '.ai365-ag-rules{margin-top:10px;padding-top:8px;border-top:1px solid ' + ST2 + ';}',
      '.ai365-ag-rulesh{width:100%;height:24px;display:flex;align-items:center;gap:6px;padding:0 4px;border-radius:' + R_NAV + ';font:' + CAP1S + ';color:' + FG2 + ';text-align:left;transition:background .12s;}',
      '.ai365-ag-rulesh:hover{background:' + BG2 + ';color:' + FG2_H + ';}',
      '.ai365-ag-rulesh .cv{display:flex;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-ag-rules.open .ai365-ag-rulesh .cv{transform:rotate(90deg);}',
      '.ai365-ag-rulesh .cnt{display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';color:' + FGB2 + ';background:' + BRAND2 + ';box-shadow:inset 0 0 0 1px ' + BSTROKE2 + ';border-radius:' + R_BADGE + ';padding:0 6px;}',
      '.ai365-ag-rlist{display:flex;flex-direction:column;gap:4px;margin-top:6px;max-height:220px;overflow:auto;}',
      '.ai365-ag-rule{display:flex;align-items:center;gap:8px;min-width:0;}',
      '.ai365-ag-rule code{flex:1;min-width:0;font-family:' + MONO + ';font-size:12px;color:' + FG2 + ';background:' + BG1 + ';border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:3px 8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      /* ── 5차(2026-12-26, 계약 5 F): 머리줄 [배포] · 배포 대화 상자(양식 · 진행 · 탭 · 버전 · 확인) ──
         phase 5 (contract 5 F): the header [Deploy] and the deploy dialog (form, progress, tabs, versions, confirmations) */
      // 머리줄 [배포] = DS Secondary 버튼 M(32 · r8), 아이콘 버튼 줄 왼쪽 / the header [Deploy] = a DS Secondary button M, left of the icon buttons
      '.ai365-ag-hr .ai365-ag-hdep{margin-right:6px;}',
      '.ai365-ag-hdep svg{flex:none;}',
      // 본문만 스크롤되고 발치(버튼 줄)는 아래에 붙는다(수정 라운드 E3): 상자는 넘침을 숨기고 안쪽 .ai365-ag-dscroll 이 스크롤
      // Only the body scrolls and the footer (button row) stays at the bottom (fix round E3): the box hides overflow, .ai365-ag-dscroll scrolls
      '.ai365-ag-dlg.ai365-ag-ddlg{width:660px;padding:0;gap:0;overflow:hidden;}',
      '.ai365-ag-dep{flex:1 1 auto;min-height:0;display:flex;flex-direction:column;min-width:0;}',
      '.ai365-ag-dscroll{flex:1 1 auto;min-height:0;overflow:auto;padding:24px 24px 16px;display:flex;flex-direction:column;gap:16px;min-width:0;}',
      '.ai365-ag-dep > .acts{flex:none;margin:0;padding:12px 24px;border-top:1px solid ' + ST2 + ';background:' + BG1 + ';}',
      '.ai365-ag-dscroll > [role="tabpanel"]{display:flex;flex-direction:column;gap:12px;min-width:0;}',
      // 본문 칸이 줄어들지 않게(줄면 스크롤 대신 목록 상자가 납작해진다) / body items never shrink (else the list boxes flatten instead of scrolling)
      '.ai365-ag-dscroll > *,.ai365-ag-dscroll > [role="tabpanel"] > *{flex-shrink:0;}',
      // 경고 줄(지시문 파일이 없다 등, 배포는 막지 않는다) / warning lines (a missing instruction file and the like; deploying is not blocked)
      '.ai365-ag-dwarn{display:flex;align-items:flex-start;gap:8px;padding:8px 12px;border:1px solid ' + WARN_BD + ';background:' + WARN_BG + ';border-radius:' + R8 + ';font:' + CAP1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dwarn svg{flex:none;width:16px;height:16px;margin-top:1px;color:' + WARN_FG + ';}',
      '.ai365-ag-dhd{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:-6px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-dhd .nm{font:' + B1S + ';color:' + FG1 + ';min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%;}',
      // 상태 배지 = DS Badge M 20 · r4 틴트(배포 중 = success, 내림 = 회색, 배포 전 = warning) / status badges: live = success, unpublished = grey, not deployed = warning
      '.ai365-ag-dst{flex:none;display:inline-flex;align-items:center;height:20px;font:' + CAP2S + ';border-radius:' + R_BADGE + ';padding:0 6px;background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      '.ai365-ag-dst.published{background:' + OK_BG + ';color:' + OK + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ai365-ag-dst.draft{background:' + WARN_BG + ';color:' + WARN_FG + ';box-shadow:inset 0 0 0 1px ' + WARN_BD + ';}',
      // 탭 = DS Tab list(32 · 글 Body 1, 고른 탭 = 브랜드 글 + 아래 2px 막대) / tabs = a DS tab list (32, Body 1; the selected tab = brand text and a 2px bar below)
      '.ai365-ag-dtabs{display:flex;gap:4px;border-bottom:1px solid ' + ST2 + ';margin-top:-4px;}',
      '.ai365-ag-dtab{position:relative;height:36px;padding:0 12px;border:0;background:none;font:' + B1 + ';color:' + FG2 + ';}',
      '.ai365-ag-dtab:hover{color:' + FG2_BH + ';}',
      '.ai365-ag-dtab[aria-selected="true"]{color:' + FG_BRAND + ';font-weight:600;}',
      '.ai365-ag-dtab[aria-selected="true"]::after{content:"";position:absolute;left:8px;right:8px;bottom:-1px;height:2px;border-radius:' + R2 + ';background:' + CB + ';}',
      // 진행 = 상태 줄 + 막대(브랜드) / progress = a status line and a brand bar
      '.ai365-ag-dwait{display:flex;flex-direction:column;gap:10px;padding:18px 0 6px;}',
      '.ai365-ag-dwait .ln{display:flex;align-items:center;gap:8px;font:' + B1 + ';color:' + FG2 + ';}',
      '.ai365-ag-dbar{height:6px;border-radius:' + R_FULL + ';background:' + BG5 + ';overflow:hidden;}',
      '.ai365-ag-dbar i{display:block;height:100%;background:' + CB + ';border-radius:' + R_FULL + ';transition:width .2s;}',
      '.ai365-ag-dsum{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-dsum .warn{color:' + WARN_FG + ';font-weight:600;}',
      // 요약 줄의 두 링크는 글 바로 뒤에(전역 링크의 margin-left:auto 를 끈다), 두 묶음 사이에 가운뎃점 / both summary links sit right after
      // their text (the global link's margin-left:auto is off), with a middle dot between the two groups
      '.ai365-ag-dsum .ai365-ag-link{margin-left:0;}',
      '.ai365-ag-dsum .ai365-ag-link + .warn::before{content:"·";margin-right:8px;color:' + FG3 + ';font-weight:400;}',
      '.ai365-ag-dskip{max-height:160px;overflow:auto;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:6px 10px;display:flex;flex-direction:column;gap:2px;font:' + CAP1 + ';}',
      '.ai365-ag-dskip .r{display:flex;gap:8px;min-width:0;}',
      '.ai365-ag-dskip .p{flex:1;min-width:0;font-family:' + MONO + ';font-size:12px;color:' + FG2 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-dskip .w{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-dform{display:flex;flex-direction:column;gap:14px;}',
      '.ai365-ag-dform .mu{font:' + CAP1 + ';color:' + FG3 + ';}',
      'textarea.ai365-ag-in.sm{min-height:52px;}',
      // 버튼 목록: 이름 칸 | 요청 칸 | 위 · 아래 · 삭제(DS Subtle 아이콘 버튼 S) / button rows: label | request | up, down, delete (DS Subtle icon buttons S)
      '.ai365-ag-dbtns{display:flex;flex-direction:column;gap:8px;}',
      '.ai365-ag-dbtn{display:grid;grid-template-columns:150px minmax(0,1fr) auto;gap:8px;align-items:start;padding:8px;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG2 + ';}',
      '.ai365-ag-dbtn .ops{display:flex;gap:2px;}',
      '.ai365-ag-ib{width:28px;height:28px;display:flex;align-items:center;justify-content:center;border:0;border-radius:' + R_BTN + ';background:none;color:' + FG2 + ';}',
      '.ai365-ag-ib:hover:not(:disabled){background:' + SUB_H + ';color:' + FG2_BH + ';}',
      '.ai365-ag-ib:disabled{color:' + FG_DIS + ';cursor:default;}',
      '.ai365-ag-ib.danger:hover:not(:disabled){background:' + BAD_BG + ';color:' + BAD + ';}',
      '.ai365-ag-dbtns > .ai365-ag-btn{align-self:flex-start;}',
      // 도구: 체크박스 줄 + 설명, 폴더 필요 여부 = 분할 버튼(라디오), 연결 도구 목록 / tools: checkbox rows with a note, the folder requirement as a segmented radio, the connector list
      '.ai365-ag-dtools{margin:0;padding:0;border:0;display:flex;flex-direction:column;gap:10px;min-width:0;}',
      '.ai365-ag-dtools legend{padding:0;margin-bottom:6px;font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dtool{display:flex;align-items:flex-start;gap:8px;min-width:0;font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dtool > span{display:flex;flex-direction:column;gap:2px;min-width:0;}',
      '.ai365-ag-dtool .mu{font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-dtool.off{color:' + FG_DIS + ';}',
      '.ai365-ag-chk{' + CHK + 'margin:2px 0 0;cursor:pointer;}',
      '.ai365-ag-chk:hover{border-color:' + ACC_H + ';}',
      '.ai365-ag-chk:checked{' + CHK_ON + '}',
      '.ai365-ag-chk:disabled{border-color:' + ST_DIS + ';background-color:' + BG_DIS + ';cursor:default;}',
      '.ai365-ag-seg{align-self:flex-start;display:inline-flex;margin:-2px 0 0 24px;border:1px solid ' + ST1 + ';border-radius:' + R_BTN + ';overflow:hidden;}',
      '.ai365-ag-seg label{position:relative;display:inline-flex;}',
      '.ai365-ag-seg input{position:absolute;opacity:0;width:1px;height:1px;margin:0;}',
      '.ai365-ag-seg span{display:inline-flex;align-items:center;height:30px;padding:0 12px;font:' + B1 + ';color:' + FG2 + ';background:' + BG1 + ';cursor:pointer;border-left:1px solid ' + ST1 + ';}',
      '.ai365-ag-seg label:first-child span{border-left:0;}',
      '.ai365-ag-seg input:checked + span{background:' + BRAND2 + ';color:' + FGB2 + ';font-weight:600;}',
      '.ai365-ag-seg input:focus-visible + span{box-shadow:inset 0 0 0 2px ' + CB + ';}',
      '.ai365-ag-seg input:disabled + span{color:' + FG_DIS + ';background:' + BG_DIS + ';cursor:default;}',
      '.ai365-ag-dconns{display:flex;flex-direction:column;gap:4px;margin-left:24px;}',
      '.ai365-ag-dconns .ai365-ag-conn{padding:2px;}',
      // 버전 목록 · 확인 블록 · 끝 화면 / the version list, the confirmation block and the done screen
      '.ai365-ag-dvers{display:flex;flex-direction:column;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';overflow:hidden;}',
      '.ai365-ag-dver{display:flex;align-items:center;gap:10px;min-height:44px;padding:6px 12px;border-top:1px solid ' + ST2 + ';font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dver:first-child{border-top:0;}',
      '.ai365-ag-dver .n{flex:none;font-weight:600;min-width:44px;}',
      '.ai365-ag-dver .tm{flex:none;font:' + CAP1 + ';color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-dver .nt{flex:1;min-width:0;font:' + CAP1 + ';color:' + FG2 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-dver .nt.mu{color:' + FG3 + ';}',
      '.ai365-ag-dver.cur{background:' + B170 + ';}',
      '.ai365-ag-dacts2{display:flex;flex-wrap:wrap;gap:8px;}',
      '.ai365-ag-dconf{display:flex;flex-direction:column;gap:10px;border:1px solid ' + WARN_BD + ';background:' + WARN_BG + ';border-radius:' + R_MB + ';padding:12px;font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dconf b{font-weight:600;}',
      '.ai365-ag-dconf .acts{display:flex;justify-content:flex-end;gap:8px;}',
      '.ai365-ag-ddone{display:flex;align-items:flex-start;gap:10px;font:' + B1 + ';color:' + FG1 + ';}',
      '.ai365-ag-ddone .ic{flex:none;width:32px;height:32px;border-radius:50%;background:' + OK_BG + ';color:' + OK + ';display:flex;align-items:center;justify-content:center;}',
      '@media (max-width:640px){.ai365-ag-dbtn{grid-template-columns:minmax(0,1fr) auto;}.ai365-ag-dbtn textarea{grid-column:1 / -1;grid-row:2;}}',
      /* ── 6차(2026-12-27): 끝내기 전 확인 · 질문 카드 · 모델 · 시험 카드 · 썸네일 · 그림 붙이기 · 할 일 목록 · 파일 고르기 ──
         phase 6: the check line, the question card, the model, the test card, thumbnails, image attachments, the to-do list, file picking */
      // 끝내기 전 확인 = 작은 회색 한 줄(해결 못 함은 경고 아이콘) / the check = one small grey line (a warning icon when unresolved)
      '.ai365-ag-check{display:flex;align-items:center;gap:6px;min-width:0;padding:1px 2px;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-check .ic{display:flex;flex:none;color:' + FG4 + ';}',
      '.ai365-ag-check .tx{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      // 6차 마무리: detail(empty_evidence 는 답의 한 문장, 160자까지)은 남는 자리만 쓰고 말줄임, 문구 · n번째는 줄지 않는다(전체는 툴팁)
      // Phase 6 wrap-up: the detail (a sentence of the answer for empty_evidence, up to 160 chars) takes only the space left and ends in an
      // ellipsis; the phrase and the attempt never shrink for it (the whole text is in the tooltip)
      '.ai365-ag-check .n{flex:none;color:' + FG4 + ';white-space:nowrap;}',
      '.ai365-ag-check .dt{flex:1 1 0;min-width:0;color:' + FG4 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-check :is(.n,.dt)::before{content:"·";margin-right:6px;}',
      '.ai365-ag-check[data-resolved="false"] .ic{color:' + WARN_IC + ';}',
      // 질문 카드 = 승인 카드와 같은 틀(r8 · 안쪽 12 · 머리 · 버튼 줄 · 끝나면 회색), 색은 브랜드 옅은 바탕 / the question card = the approval
      // card's frame (r8, 12 padding, a head, a button row, grey when done) on the light brand ground
      '.ai365-ag-qcard{border:1px solid ' + BSTROKE2 + ';background:' + B170 + ';border-radius:' + R_MB + ';padding:12px;display:flex;flex-direction:column;gap:8px;min-width:0;}',
      '.ai365-ag-qcard .hd{display:flex;align-items:center;gap:8px;font:' + CAP1S + ';color:' + FG_BRAND + ';}',
      '.ai365-ag-qcard .hd .ic{display:flex;flex:none;color:' + CB + ';}',
      '.ai365-ag-qcard .hd .at{margin-left:auto;font:' + CAP1 + ';color:' + FG3 + ';}',
      '.ai365-ag-qcard .qt{font:' + B1S + ';color:' + FG1 + ';white-space:pre-wrap;overflow-wrap:anywhere;}',
      '.ai365-ag-qcard .opts{display:flex;flex-direction:column;gap:6px;}',
      '.ai365-ag-qopt{width:100%;min-height:36px;display:flex;align-items:center;gap:8px;padding:7px 12px;border:1px solid ' + ST1 + ';border-radius:' + R_BTN + ';background:' + BG1 + ';font:' + B1S + ';color:' + FG1 + ';text-align:left;transition:background .12s,border-color .12s;}',
      '.ai365-ag-qopt .tx{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;}',
      '.ai365-ag-qopt .l{overflow-wrap:anywhere;}',
      '.ai365-ag-qopt .d{font:' + CAP1 + ';color:' + FG3 + ';overflow-wrap:anywhere;}',
      '.ai365-ag-qopt:hover:not(:disabled){background:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-ag-qopt:active:not(:disabled){background:' + BG1_P + ';}',
      '.ai365-ag-qopt:disabled{cursor:default;}',
      '.ai365-ag-qopt.on{border-color:' + CB + ';background:' + BRAND2 + ';box-shadow:inset 0 0 0 1px ' + CB + ';color:' + FG1 + ';}',
      '.ai365-ag-qopt.on .ck{display:flex;color:' + CB + ';}',
      '.ai365-ag-qopt .ck{display:none;flex:none;}',
      '.ai365-ag-qtext{display:flex;align-items:center;gap:8px;min-width:0;}',
      '.ai365-ag-qtext .ai365-ag-in{flex:1;min-width:0;}',
      '.ai365-ag-qcard .res{display:flex;align-items:flex-start;gap:6px;min-width:0;font:' + CAP1S + ';color:' + OK + ';}',
      '.ai365-ag-qcard .res svg{flex:none;margin-top:2px;}',
      '.ai365-ag-qcard .res .v{font-weight:400;color:' + FG1 + ';white-space:pre-wrap;overflow-wrap:anywhere;}',
      '.ai365-ag-qcard.done,.ai365-ag-qcard.closed{border-color:' + ST2 + ';background:' + BG2 + ';}',
      '.ai365-ag-qcard.done .hd,.ai365-ag-qcard.closed .hd,.ai365-ag-qcard.done .hd .ic,.ai365-ag-qcard.closed .hd .ic{color:' + FG3 + ';}',
      '.ai365-ag-qcard:is(.done,.closed) .ai365-ag-qopt:not(.on){background:' + BG2 + ';color:' + FG3 + ';border-color:' + ST2 + ';}',
      '.ai365-ag-qcard.closed .res{color:' + FG3 + ';}',
      '.ai365-ag-qcard .err{font:' + CAP1 + ';color:' + BAD + ';overflow-wrap:anywhere;}',
      // 요약 칩의 '… 로 답함'(다음 모델로 넘어갔을 때) / the summary chip's 'answered by …' (after a fallback)
      '.ai365-ag-sum .mdl{color:' + WARN_FG + ';}',
      // 시험 카드 = 서브에이전트 카드 + 채점 표(카드를 접어도 보인다) / the test card = a subagent card plus the score table (visible when folded)
      '.ai365-ag-tool.atest > .ai365-ag-trow .ic{color:' + CB + ';}',
      '.ai365-ag-tool .sm.ok{color:' + OK + ';font-weight:600;}',
      '.ai365-ag-tool .sm.bad{color:' + BAD + ';font-weight:600;}',
      '.ai365-ag-tests{border-top:1px solid ' + ST2 + ';padding:8px 12px 12px;display:flex;flex-direction:column;gap:8px;background:' + BG1 + ';}',
      '.ai365-ag-ttbl{width:100%;border-collapse:collapse;table-layout:fixed;font:' + CAP1 + ';color:' + FG2 + ';}',
      '.ai365-ag-ttbl caption{text-align:left;font:' + CAP1S + ';color:' + FG3 + ';padding:0 0 6px;}',
      '.ai365-ag-ttbl th{text-align:left;font:' + CAP1S + ';color:' + FG3 + ';padding:6px 8px;background:' + BG2 + ';border-bottom:1px solid ' + ST2 + ';}',
      '.ai365-ag-ttbl td{padding:6px 8px;border-bottom:1px solid ' + ST2 + ';vertical-align:top;overflow-wrap:anywhere;}',
      '.ai365-ag-ttbl tr:last-child td{border-bottom:0;}',
      '.ai365-ag-ttbl .t-name{font-weight:600;color:' + FG1 + ';}',
      '.ai365-ag-ttbl .t-meta{display:block;margin-top:2px;font-weight:400;color:' + FG3 + ';}',
      '.ai365-ag-ttbl .t-note td{background:' + BG2 + ';color:' + FG3 + ';}',
      '.ai365-ag-vd{display:inline-flex;align-items:center;height:20px;padding:0 6px;border-radius:' + R_BADGE + ';font:' + CAP2S + ';white-space:nowrap;background:' + BG4 + ';color:' + FG3 + ';box-shadow:inset 0 0 0 1px ' + ST2 + ';}',
      '.ai365-ag-vd.pass{background:' + OK_BG + ';color:' + OK + ';box-shadow:inset 0 0 0 1px ' + OK_BD + ';}',
      '.ai365-ag-vd.fail{background:' + BAD_BG + ';color:' + BAD + ';box-shadow:inset 0 0 0 1px ' + BAD_BD + ';}',
      '.ai365-ag-tfile{padding:0;border:0;background:none;font:' + CAP1 + ';color:' + FG_LINK + ';text-align:left;overflow-wrap:anywhere;}',
      '.ai365-ag-tfile:hover{text-decoration:underline;}',
      // 썸네일(도구 카드: 줄 아래 · 접혀도 보인다, 말풍선: 글 아래) / thumbnails (tool cards: under the row, visible when folded; bubbles: under the text)
      '.ai365-ag-thumbs{display:flex;flex-wrap:wrap;gap:8px;padding:0 12px 10px 35px;}',
      // 크기는 원본과 무관하게 같은 높이(긴 쪽 비율은 지킨다) / one height whatever the source size (the aspect ratio is kept)
      '.ai365-ag-thumb{display:flex;flex-direction:column;gap:2px;max-width:160px;margin:0;font:' + CAP2 + ';color:' + FG3 + ';}',
      '.ai365-ag-thumb img{display:block;height:96px;width:auto;max-width:160px;min-width:48px;border:1px solid ' + ST2 + ';border-radius:' + R4 + ';background:' + BG1 + ';object-fit:contain;}',
      '.ai365-ag-thumb figcaption{max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-uimgs{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;white-space:normal;}',
      '.ai365-ag-uimgs img{display:block;height:80px;width:auto;max-width:140px;min-width:40px;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG1 + ';object-fit:cover;}',
      '.ai365-ag-ptag{display:inline-flex;align-items:center;gap:4px;margin-left:8px;font:' + CAP1 + ';color:' + FG3 + ';vertical-align:1px;}',
      // 그림 붙이기: [+](40 원) · 칩(48 · r8, 빼기 = DS Subtle 아이콘 버튼 XS) · 끌어다 놓는 중(브랜드 테두리)
      // Attachments: [+] (a 40px circle), chips (48, r8; remove = a DS Subtle icon button XS), dragging over (a brand outline)
      '.ai365-ag-attach{flex:none;width:40px;height:40px;border:1px solid ' + ST1 + ';border-radius:50%;display:flex;align-items:center;justify-content:center;background:' + BG1 + ';color:' + FG2 + ';transition:background .12s,border-color .12s;}',
      '.ai365-ag-attach:hover:not(:disabled){background:' + BG1_H + ';border-color:' + ST1_H + ';}',
      '.ai365-ag-attach:disabled{background:' + BG_DIS + ';border-color:' + ST_DIS + ';color:' + FG_DIS + ';cursor:default;}',
      '.ai365-ag-imgs{display:flex;flex-wrap:wrap;gap:8px;padding:0 0 10px;}',
      '.ai365-ag-img{position:relative;display:flex;align-items:center;gap:8px;max-width:220px;height:48px;padding:4px 30px 4px 4px;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG2 + ';font:' + CAP1 + ';color:' + FG2 + ';}',
      '.ai365-ag-img img{flex:none;width:40px;height:40px;border-radius:' + R4 + ';object-fit:cover;background:' + BG1 + ';}',
      '.ai365-ag-img .nm{min-width:0;display:flex;flex-direction:column;}',
      '.ai365-ag-img .nm b{font-weight:600;color:' + FG1 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-img .nm i{font-style:normal;color:' + FG3 + ';}',
      '.ai365-ag-img .x{position:absolute;top:4px;right:4px;width:22px;height:22px;display:flex;align-items:center;justify-content:center;border:0;border-radius:' + R_BTN + ';background:none;color:' + FG3 + ';}',
      '.ai365-ag-img .x:hover{background:' + SUB_H + ';color:' + BAD + ';}',
      '.ai365-ag-comp.drop,.ai365-aa-comp.drop{border-color:' + CB + ';box-shadow:0 0 0 2px ' + BRAND2 + ',' + SH12 + ';}',
      // 할 일 목록(입력줄 위, 접을 수 있다, 진행 중 = 브랜드 고리 + 굵게, 끝남 = 초록 체크 + 줄 긋기)
      // The to-do list (above the composer, collapsible; in progress = a brand ring and bold, done = a green check and a strike)
      '.ai365-ag-todo{margin:0 6px 8px;border:1px solid ' + ST2 + ';border-radius:' + R12 + ';background:' + BG1 + ';overflow:hidden;}',
      '.ai365-ag-todoh{width:100%;min-height:36px;display:flex;align-items:center;gap:8px;padding:6px 12px;border:0;background:none;font:' + CAP1S + ';color:' + FG2 + ';text-align:left;}',
      '.ai365-ag-todoh:hover{background:' + SUB_H + ';}',
      '.ai365-ag-todoh .cv{display:flex;flex:none;color:' + FG3 + ';transition:transform .15s;}',
      '.ai365-ag-todo.open .ai365-ag-todoh .cv{transform:rotate(90deg);}',
      '.ai365-ag-todoh .ic{display:flex;flex:none;color:' + CB + ';}',
      '.ai365-ag-todoh .n{flex:none;font-weight:400;color:' + FG3 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-todoh .cur{flex:1;min-width:0;font-weight:400;color:' + FG_BRAND + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-todol{list-style:none;margin:0;padding:2px 12px 10px;display:flex;flex-direction:column;gap:4px;max-height:220px;overflow:auto;}',
      '.ai365-ag-todol li{flex-shrink:0;display:flex;align-items:flex-start;gap:8px;font:' + B1 + ';color:' + FG2 + ';}',
      '.ai365-ag-todol .bx{flex:none;width:16px;height:16px;margin-top:2px;border:1px solid ' + ACC + ';border-radius:50%;display:flex;align-items:center;justify-content:center;color:' + FG_ON + ';}',
      '.ai365-ag-todol .bx svg{width:10px;height:10px;}',
      '.ai365-ag-todol li[data-st="done"] .bx{background:' + OK_FILL + ';border-color:' + OK_FILL + ';}',
      '.ai365-ag-todol li[data-st="done"] .tx{color:' + FG3 + ';text-decoration:line-through;}',
      '.ai365-ag-todol li[data-st="in_progress"] .bx{border:2px solid ' + CB + ';}',
      '.ai365-ag-todol li[data-st="in_progress"] .bx::after{content:"";width:6px;height:6px;border-radius:50%;background:' + CB + ';animation:ai365AgPulse 1.1s ease-in-out infinite;}',
      '.ai365-ag-todol li[data-st="in_progress"] .tx{color:' + FG1 + ';font-weight:600;}',
      '.ai365-ag-todol .tx{min-width:0;overflow-wrap:anywhere;}',
      // 배포 ① 파일 고르기: 단계 표시 · 단추 줄 · 폴더 나무(체크 상자, 중간 상태) · 거른 파일 회색 · 한도 · 시험 결과 한 줄
      // Deploy step 1: the step mark, the button row, the folder tree (checkboxes, mixed state), greyed skipped files, the limits, the test line
      '.ai365-ag-dstep{margin-top:-8px;font:' + CAP1S + ';color:' + FG_BRAND + ';}',
      '.ai365-ag-pbar{display:flex;flex-wrap:wrap;align-items:center;gap:6px;}',
      '.ai365-ag-pbar .tot{margin-left:auto;font:' + CAP1 + ';color:' + FG2 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-ptree{max-height:330px;min-height:120px;overflow:auto;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';padding:4px;}',
      '.ai365-ag-ptree ul{list-style:none;margin:0;padding:0;}',
      '.ai365-ag-prow{display:flex;align-items:center;gap:4px;min-height:28px;padding-right:8px;border-radius:' + R_NAV + ';font:' + CAP1 + ';color:' + FG2 + ';}',
      '.ai365-ag-prow:hover{background:' + BG2 + ';}',
      '.ai365-ag-prow .tg{flex:none;width:20px;height:20px;padding:0;display:flex;align-items:center;justify-content:center;border:0;border-radius:' + R4 + ';background:none;color:' + FG3 + ';}',
      '.ai365-ag-prow .tg:hover{background:' + SUB_H + ';}',
      '.ai365-ag-prow .tg svg{transition:transform .12s;}',
      '.ai365-ag-prow .tg[aria-expanded="true"] svg{transform:rotate(90deg);}',
      '.ai365-ag-prow label{flex:1;min-width:0;display:flex;align-items:center;gap:6px;cursor:pointer;}',
      '.ai365-ag-prow label > svg{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-prow .ai365-ag-chk{margin:0;}',
      '.ai365-ag-prow .nm{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-prow .sz{flex:none;font:' + CAP2 + ';color:' + FG4 + ';font-variant-numeric:tabular-nums;}',
      '.ai365-ag-prow .why{flex:0 1 auto;min-width:0;font:' + CAP1 + ';color:' + FG3 + ';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
      '.ai365-ag-prow.skip{color:' + FG_DIS + ';}',
      '.ai365-ag-prow.skip label{cursor:default;}',
      '.ai365-ag-psg{flex:none;display:inline-flex;align-items:center;height:16px;padding:0 4px;border-radius:' + R_BADGE + ';font:' + CAP2S + ';background:' + BRAND2 + ';color:' + FGB2 + ';}',
      '.ai365-ag-chk:indeterminate{background-color:' + CB + ';background-image:' + DASH + ';border-color:' + CB + ';}',
      '.ai365-ag-plim{font:' + CAP1 + ';color:' + BAD + ';}',
      '.ai365-ag-dtest{display:flex;align-items:center;gap:8px;padding:8px 12px;border:1px solid ' + ST2 + ';border-radius:' + R8 + ';background:' + BG2 + ';font:' + CAP1 + ';color:' + FG1 + ';}',
      '.ai365-ag-dtest svg{flex:none;color:' + FG3 + ';}',
      '.ai365-ag-dtest[data-ag-dtest="pass"]{border-color:' + OK_BD + ';background:' + OK_BG + ';}',
      '.ai365-ag-dtest[data-ag-dtest="pass"] svg{color:' + OK + ';}',
      '.ai365-ag-dtest[data-ag-dtest="fail"],.ai365-ag-dtest[data-ag-dtest="part"]{border-color:' + WARN_BD + ';background:' + WARN_BG + ';}',
      '.ai365-ag-dtest[data-ag-dtest="fail"] svg,.ai365-ag-dtest[data-ag-dtest="part"] svg{color:' + WARN_IC + ';}',
      '.ai365-ag-dep > .acts .sp{flex:1;}',
    ].join('\n');
    document.head.appendChild(s);
  })();

  /* ── 상태 / state ── */
  const S = {
    on: false, mountTok: 0, openTok: 0,
    settings: null, host: '', models: FALLBACK_MODELS.slice(), sessions: [], listLoading: false, listErr: '',
    cur: null, git: null, sessLoading: false, sessErr: '',
    events: [], lastSeq: 0, items: [], calls: {}, approvals: {}, lastStatus: null,
    open: {}, termOpen: {}, deciding: {},
    es: null, reTimer: null, reFails: 0, taskTimer: null, listTimer: null,
    tasks: [], tree: null, viewer: null,
    pend: '', queue: [], sending: false, stopping: false,
    hist: [], hpos: -1,
    env: true, shut: {}, search: '', menu: false, dlg: null,
    actor: undefined,   // 불러온 때의 acting_user_id / the acting_user_id at load time
    // 2차 트랜스크립트 모델(resetTranscript 가 비운다) / the phase-2 transcript model (cleared by resetTranscript)
    steer: [],                      // 끼워 넣기로 보냈고 아직 user 이벤트로 안 온 글 / steered texts not yet echoed as user events
    cps: {}, userIt: {},            // user seq → 체크포인트(create) · 말풍선 항목 / user seq → its checkpoint (create) and bubble item
    lastUserSeq: 0, lastPlanSeq: 0, planDone: {}, planIt: {},
    sub: {}, tids: [], taskCalls: [], bash: [],   // task_id → {items, tools} · 처음 본 순서 · task 카드 call id · bash call id / subagent children, first-seen order, task cards, bash calls
    fixed: {}, linkT: {}, linkC: {}, orph: {},    // 결과로 확정된 연결 · 지금 연결(tid→call, call→tid) · 부모 없는 tid / links fixed by a result, current links, parentless tids
    hookOpen: {}, compOpen: {},
    // 2차 패널 데이터 / phase-2 panel data
    conns: null, connBusy: false, cpBusy: false, changes: null, outputs: null, chSeq: 0, outSeq: 0,
    cmdCache: null, slash: null,
    seenTimer: null, seenFirst: 0, seenPosted: 0, tasksKick: null,
    cpLive: null, cpKick: null, cpSeq: 0,   // 서버에 살아 있는 체크포인트 id(null = 아직 모름) / checkpoint ids alive on the server (null = unknown yet)
    // 폴더 고르기(2026-10-19): 서버가 설정 응답에 folder_picker 를 알릴 때만 · 폴더 선택 창 대기 중 · 앱 안 탐색기(두 번째 오버레이)
    // Folder picking: only when the server's settings answer carries folder_picker; a folder window in progress; the in-app explorer (a second overlay)
    picker: false, picking: false, browse: null,
    // 내 컴퓨터 폴더(계약 F1): 기능 유무 · 세션 id → {handle, name, perm} · 선택 창 · 권한 창 진행 중 · request_id → 요청 · 지금 안내 줄 상태
    // ('' | 'nohandle' | 'prompt' | 'denied') · 답했거나 끝난 request_id · 핸들을 찾는 중인 세션 · 셸이 마운트된 뒤 만들 세션(+ 메뉴) ·
    // 첫 불러오기가 끝났는가 · 그 세션을 만드는 중
    // Folders on my computer (contract F1): support, session id → {handle, name, perm}, a picker or permission prompt in progress,
    // request_id → request, the bar state ('' | 'nohandle' | 'prompt' | 'denied'), answered or finished request ids, the session whose
    // handle is being looked up, the session to create once the shell is mounted (the + menu), whether the first load finished,
    // and that session being created
    // (요청 · 답한 id · 보내지 못한 답은 2026-12-26 부터 대기열 FQ 가 들고 있다 / since 2026-12-26 the queue FQ holds the requests, answered ids and undelivered answers)
    fsOk: typeof window.showDirectoryPicker === 'function', fs: {}, fsBusy: false, fsBar: '', fsChk: '',
    fsPend: null, ready: false, fsMaking: false, fsDb: null,
    // 서버가 내 컴퓨터 폴더를 명시적으로 껐나(browser_folders === false) · 원격 클라이언트인가(설정 응답 remote: 서버 폴더 UI 를 숨긴다, 2026-10-20 서버 결정)
    // Whether the server explicitly turned browser folders off (browser_folders === false), and whether this is a remote client
    // (settings remote: hide the server-folder UI; server decision 2026-10-20)
    bfOff: false, remote: false,
    // 5차(2026-12-26, 계약 5 F): 배포 대화 상자의 상태(null = 닫힘) · 세션 id → 마지막으로 써 보기 · 배포한 {agentId, manifest}(이 탭 메모리)
    // Phase 5 (2026-12-26, contract 5 F): the deploy dialog's state (null = closed) and session id → the last tried or deployed {agentId, manifest} (this tab's memory)
    dep: null, depMemo: {},
    // 4차(2026-12-22, 계약 4): 서버가 GET /settings 의 features 로 알린 기능(I, 없으면 전부 꺼짐) · 흘러나오는 답 {rid, text}(A4) ·
    // 그리기 예약 · assistant 로 확정됐거나 턴이 끝난 rid · 임시 말풍선을 그린 횟수(점검용) · [다시 시도]를 단 항목의 seq(C) · 그 요청 중 ·
    // 서버가 422 로 거절한 seq · 미리보기를 펼친 approval id(F) · 허용 규칙 목록 펼침과 취소 중인 규칙 id(H4)
    // Phase 4 (2026-12-22, contract 4): the features the server announced in GET /settings (I; all off when missing), the answer
    // streaming in {rid, text} (A4), its scheduled paint, rids finalized by an assistant event or the end of a turn, the live bubble's
    // paint count (for checks), the seq of the item carrying [Retry] (C), that request in flight, seqs the server refused with 422,
    // approval ids whose preview is expanded (F), the allow-rule list's open state and the rule ids being revoked (H4)
    features: {},
    live: null, liveRaf: null, liveDone: {}, livePaints: 0,
    retryAt: 0, retrying: false, retryGone: {}, lastTurnSeq: 0,   // lastTurnSeq = 턴을 여는 마지막 user 이벤트(서버 opens_turn 과 같다) / the last turn-opening user event (the server's opens_turn)
    pvOpen: {}, rulesOpen: false, ruleBusy: {},
    gone: '',      // 다른 데서 지워진 세션 id(다시 붙지 않는다) / the id of a session deleted elsewhere (never reattached)
    compSeq: 0,    // 입력줄 PATCH 일련번호(마지막 요청의 응답만 반영) / the composer PATCH serial (only the latest request's answer applies)
    // 6차(계약 6 · 덧붙임): 질문 id → 질문(같은 id 의 새 이벤트로 덮는다) · 보내는 중인 답('c<번호>' | 't') · 그 오류 · 직접 입력 초안 ·
    // 마지막 할 일 목록 {seq, items} · 그 펼침(null = 자동) · 그림 쟁반(입력줄 몫이라 세션을 바꿔도 남는다) · 보내는 중인 그림 수
    // Phase 6 (contract 6 and its addenda): question id → question (a newer event with the same id replaces it), the answer being sent
    // ('c<index>' | 't'), its error, the own-answer drafts, the last to-do list {seq, items}, its open state (null = automatic), the image
    // tray (it belongs to the composer, so it stays across sessions) and the image count of the message being sent
    questions: {}, asking: {}, qErr: {}, qDraft: {}, todo: null, todoOpen: null, tray: null, pendN: 0,
  };
  const R = {};   // 끼운 DOM 참조 / references to the inserted DOM

  // 2차 서버인가: 세션(light · 전체)이나 설정에 2차 키가 있으면(계약 2 A 절). 아니면 1차 화면 그대로(1차 서버 · 1차 테스트 스텁)
  // A phase-2 server: phase-2 keys on the session (light or full) or in the settings (contract 2, section A); otherwise the phase-1 screen
  function v2() {
    const c = S.cur, st = S.settings;
    if (c && ('notify' in c || 'seen_seq' in c || 'connectors' in c)) return true;
    return !!(st && ('notify_default' in st || 'hooks' in st || 'commands' in st));
  }
  function isBusy() { return !!(S.cur && BUSY[S.cur.status]); }
  // 4차 기능 깃발(계약 4 I): features 에 true 로 온 것만 켠다. 옛 서버(와 1~3차 테스트 스텁)는 features 가 없어 화면이 지금 그대로다
  // Phase-4 feature flags (contract 4, I): only names sent as true are on. Older servers (and the phase 1-3 test stubs) send no
  // features, so their screen stays exactly as it was
  function feat(name) { return !!(S.features && S.features[name] === true); }
  // 내 컴퓨터 폴더 세션인가(세션 행의 kind, 계약 A) / a browser-folder session (the row's kind, contract A)
  function isBrowser(s) { s = s === undefined ? S.cur : s; return !!(s && s.kind === 'browser'); }
  // 내 컴퓨터 폴더를 열 수 있나: 브라우저가 지원하고 서버가 끄지 않았다 / can a folder on this computer be opened: the browser supports it and the server did not turn it off
  function fsAvail() { return S.fsOk && !S.bfOff; }
  const FS_NO = '이 브라우저 · 주소에서는 내 컴퓨터 폴더 열기를 쓸 수 없습니다(Edge · Chrome 의 https 또는 localhost 에서만)';
  const FS_OFF = '이 서버에서는 내 컴퓨터 폴더 세션을 쓸 수 없습니다';
  // 안내 줄 상태 → [글, 버튼, 셸의 동작](AI Agent 화면도 같은 글을 쓴다, 계약 5 G) / bar state → [text, button, the shell's action] (the AI Agent view uses the same text, contract 5 G)
  const FS_BAR = { nohandle: ["이 세션의 폴더 '{name}' 을(를) 이 브라우저에서 다시 열어 주세요", '폴더 열기', 'fsrelink'],
    prompt: ["폴더 '{name}' 접근을 허용해 주세요", '허용', 'fsgrant'], denied: ['폴더 접근이 거부되었습니다', '다시 시도', 'fsgrant'] };
  const FS_WAIT = '에이전트가 폴더를 기다리고 있습니다({n})';
  const FS_RELINK = "세션 폴더 '{folder}' 과 이름이 다른 폴더입니다: {name}. 이 폴더를 연결할까요?";
  const FS_PICK_ERR = '폴더 선택 창을 열지 못했습니다';
  function idxSess(id) { for (let i = 0; i < S.sessions.length; i++) if (S.sessions[i].id === id) return i; return -1; }
  function sortSessions() { S.sessions.sort(function (a, b) { return String(b.updated || '').localeCompare(String(a.updated || '')); }); }
  function lastId() { try { return localStorage.getItem(LAST_KEY) || ''; } catch (e) { return ''; } }
  function saveLast(id) { try { if (id) localStorage.setItem(LAST_KEY, id); else localStorage.removeItem(LAST_KEY); } catch (e) { /* 저장소 없음 / no storage */ } }
  function resetTranscript() {
    S.events = []; S.lastSeq = 0; S.items = []; S.calls = {}; S.approvals = {}; S.lastStatus = null;
    S.open = {}; S.termOpen = {}; S.deciding = {}; S.pend = ''; S.queue = [];
    S.steer = []; S.cps = {}; S.userIt = {}; S.lastUserSeq = 0; S.lastPlanSeq = 0; S.planDone = {}; S.planIt = {};
    S.sub = {}; S.tids = []; S.taskCalls = []; S.bash = []; S.fixed = {}; S.linkT = {}; S.linkC = {}; S.orph = {};
    S.hookOpen = {}; S.compOpen = {}; S.cpLive = null;
    // 4차: 임시 말풍선 · 다시 시도 · 미리보기 펼침 · 취소 중인 규칙(세션마다 새로) / phase 4: the live bubble, retry, preview state and rule revokes (fresh per session)
    liveStop(); S.live = null; S.liveDone = {};
    S.retryAt = 0; S.retrying = false; S.retryGone = {}; S.lastTurnSeq = 0; S.pvOpen = {}; S.ruleBusy = {};
    // 6차: 질문 · 할 일은 세션마다 새로(그 세션의 이벤트를 다시 읽어 채운다). 그림 쟁반은 입력줄 몫이라 두고, 보내는 중인 그림 수만 비운다
    // Phase 6: questions and the to-do list start fresh per session (refilled from its events); the image tray belongs to the
    // composer and stays, only the count of images being sent is cleared
    S.questions = {}; S.asking = {}; S.qErr = {}; S.qDraft = {}; S.todo = null; S.todoOpen = null; S.pendN = 0;
  }

  /* ── 마운트 · 해제 / mount and unmount ── */
  function mount() {
    if (S.on) return;
    const work = document.getElementById('viewWork');
    const blank = work && work.querySelector('.ai365-ca-blank');
    const head = work && work.querySelector('.sub-header');
    const side = document.getElementById('sidebar') || document.querySelector('aside.sidebar');
    if (!blank || !head || !side) return;
    S.on = true;
    S.mountTok += 1;
    document.body.classList.add('ai365-ag-on');
    R.sidebar = side;
    R.side = document.createElement('div');
    R.side.className = 'ai365-ag-side';
    side.insertBefore(R.side, side.firstChild);
    R.side.addEventListener('click', onSideClick);
    R.side.addEventListener('input', onSideInput);
    R.head = head;
    R.hl = document.createElement('div'); R.hl.className = 'ai365-ag-hl';
    R.hr = document.createElement('div'); R.hr.className = 'ai365-ag-hr';
    head.insertBefore(R.hl, head.firstChild);
    head.appendChild(R.hr);
    R.hl.addEventListener('click', onHeadClick);
    R.hr.addEventListener('click', onHeadClick);
    R.blank = blank;
    blank.innerHTML = shellHtml();
    R.shell = blank.querySelector('.ai365-ag');
    R.scroll = R.shell.querySelector('.ai365-ag-scroll');
    R.tx = R.shell.querySelector('.ai365-ag-tx');
    R.viewer = R.shell.querySelector('.ai365-ag-viewer');
    R.foot = R.shell.querySelector('.ai365-ag-foot');
    R.queue = R.shell.querySelector('.ai365-ag-queue');
    R.input = R.shell.querySelector('#ai365AgInput');
    R.send = R.shell.querySelector('[data-ag="send"]');
    R.stop = R.shell.querySelector('[data-ag="stop"]');
    R.perm = R.shell.querySelector('[data-ag-perm]');
    R.model = R.shell.querySelector('[data-ag-model]');
    R.effort = R.shell.querySelector('[data-ag="effort"]');   // 4차 E: 생각 깊이(깃발 · 모델의 efforts 가 있을 때만 보인다) / phase 4 E: effort (shown only with the flag and the model's efforts)
    R.env = R.shell.querySelector('.ai365-ag-env');
    R.slash = R.shell.querySelector('.ai365-ag-slash');
    R.fsbar = R.shell.querySelector('.ai365-ag-fsbar');
    // 6차: 할 일 목록 · 그림 칩 줄 · [+] · 숨은 파일 고르기 칸 · 입력 카드(끌어다 놓는 곳의 표시) / phase 6: the to-do list, the image chip
    // row, [+], the hidden file input and the composer card (the drop highlight)
    R.todo = R.shell.querySelector('[data-ag="todo"]');
    R.imgs = R.shell.querySelector('[data-ag="imgs"]');
    R.attach = R.shell.querySelector('[data-ag="attach"]');
    R.imgIn = R.shell.querySelector('[data-ag="imgfile"]');
    R.comp = R.shell.querySelector('.ai365-ag-comp');
    R.main = R.shell.querySelector('.ai365-ag-main');
    if (!S.tray) S.tray = imageTray(paintImgs, say);
    S.fsOk = typeof window.showDirectoryPicker === 'function';   // 늦게 실린 폴리필도 / a polyfill loaded late too
    S.ready = false; S.fsBar = ''; S.fsChk = '';
    S.features = {}; S.reFails = 0; S.gone = '';   // 4차: 깃발은 설정 응답이 오면 채운다 · 지난 마운트의 끊김 수 · 지워진 세션 표시는 버린다 / phase 4: flags come with the settings answer; the last mount's drops and deleted mark go
    R.shell.addEventListener('click', onShellClick);
    R.shell.addEventListener('change', onShellChange);
    R.shell.addEventListener('mousedown', onShellDown);
    R.shell.addEventListener('input', onShellInput);     // 6차: 질문의 직접 입력 / phase 6: the question's own answer
    R.shell.addEventListener('keydown', onShellKey);     // 6차 / phase 6
    R.input.addEventListener('keydown', onInputKey);
    R.input.addEventListener('input', onInputInput);
    R.input.addEventListener('blur', closeSlash);
    R.input.addEventListener('paste', onPaste);          // 6차 L2: 그림 붙여넣기 / phase 6 L2: pasting images
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(function (n) { R.main.addEventListener(n, onDrag); });   // 6차 L2 / phase 6 L2
    S.cur = null; S.git = null; S.sessErr = ''; S.viewer = null; S.tree = null; S.tasks = []; S.menu = false;
    S.changes = null; S.outputs = null; S.slash = null; S.seenPosted = 0;
    resetTranscript();
    renderAll();
    load();
  }

  function unmount() {
    if (!S.on) return;
    flushSeen();   // 본 데까지 알리고 나간다 / report what was seen before leaving
    S.on = false;
    S.mountTok += 1; S.openTok += 1;
    closeStream();
    stopTaskPoll();
    if (S.listTimer) { clearInterval(S.listTimer); S.listTimer = null; }
    clearTimeout(S.tasksKick); S.tasksKick = null;
    clearTimeout(S.cpKick); S.cpKick = null;
    S.slash = null;
    closeDialog();
    S.menu = false;
    const m = R.head && R.head.querySelector('.ai365-ag-menu');
    if (m) m.remove();
    if (R.side) R.side.remove();
    if (R.hl) R.hl.remove();
    if (R.hr) R.hr.remove();
    if (R.blank) R.blank.innerHTML = '';
    document.body.classList.remove('ai365-ag-on');
    Object.keys(R).forEach(function (k) { delete R[k]; });
    S.cur = null; S.git = null; S.viewer = null; S.tree = null; S.tasks = []; S.sending = false; S.stopping = false;
    S.changes = null; S.outputs = null; S.connBusy = false;
    // 아직 만들지 못한 + 메뉴 세션은 취소로 끝낸다. 대기 요청은 서버가 시간 초과로 정리한다(답하던 것은 끝까지 보낸다)
    // A + menu session not created yet ends as cancelled; waiting requests are left to the server's timeout (ones in flight still answer)
    S.ready = false; S.fsBar = ''; S.fsChk = ''; S.fsMaking = false;
    if (S.fsPend) { const p = S.fsPend; S.fsPend = null; p.resolve(null); }
    FQ.forget(false);
    if (S.tray) S.tray.clear();   // 6차: 입력줄 글처럼 그림도 나가면 버린다(미리보기 주소도 푼다) / phase 6: like the composer text, the images go (their preview URLs are released)
    resetTranscript();
  }

  function shellHtml() {
    return '<div class="ai365-ag' + (S.env ? '' : ' noenv') + '">'
      + '<section class="ai365-ag-main">'
      + '<div class="ai365-ag-fsbar" role="status" aria-live="polite" hidden></div>'   // 내 컴퓨터 폴더 안내 줄(계약 F4) / the browser-folder bar (contract F4)
      + '<div class="ai365-ag-scroll"><div class="ai365-ag-tx"></div></div>'
      + '<div class="ai365-ag-viewer" hidden></div>'
      + '<div class="ai365-ag-foot" hidden><div class="ai365-ag-foot-in">'
      + '<div class="ai365-ag-todo" data-ag="todo" hidden></div>'   // 6차 M: 할 일 목록 / phase 6 M: the to-do list
      + '<div class="ai365-ag-queue" hidden></div>'
      + '<div class="ai365-ag-comp">'
      + '<div class="ai365-ag-slash" id="ai365AgSlash" role="listbox" hidden></div>'
      + '<div class="ai365-ag-imgs" data-ag="imgs" role="group" hidden></div>'   // 6차 L2: 보내기 전 그림 칩 / phase 6 L2: image chips before sending
      // 슬래시 팝업과 묶인 콤보박스(적대 검토 L10) / a combobox tied to the slash popup (review L10)
      + '<textarea id="ai365AgInput" rows="1" role="combobox" aria-autocomplete="list" aria-haspopup="listbox" aria-controls="ai365AgSlash" aria-expanded="false" data-i18n-skip></textarea>'
      + '<div class="ai365-ag-crow">'
      // 6차 L2: [+] = 그림 붙이기(첨부 메뉴가 따로 없어 바로 고르기 창), 숨은 파일 칸 / phase 6 L2: [+] attaches images (no attach menu exists, so it opens the picker), the hidden file input
      + '<button type="button" class="ai365-ag-attach" data-ag="attach" hidden>' + IC.plus + '</button>'
      + '<input type="file" data-ag="imgfile" accept="image/png,image/jpeg,image/webp,image/gif" multiple hidden tabindex="-1" aria-hidden="true">'
      + '<select class="ai365-ag-sel" data-ag-perm data-i18n-skip></select>'
      + '<span class="sp"></span>'
      + '<select class="ai365-ag-sel" data-ag-model data-i18n-skip></select>'
      + '<select class="ai365-ag-sel" data-ag="effort" data-i18n-skip hidden></select>'   // 4차 E / phase 4 E
      + '<button type="button" class="ai365-ag-send" data-ag="send" disabled>' + IC.send + '</button>'
      + '<button type="button" class="ai365-ag-stopb" data-ag="stop" hidden>' + IC.stop + '</button>'
      + '</div></div></div></div>'
      + '</section>'
      + '<aside class="ai365-ag-env"></aside>'
      + '</div>';
  }

  /* ── 불러오기 / loading ── */
  function load() {
    if (!S.on) return;
    const tok = ++S.mountTok;   // 겹친 불러오기는 마지막 것만 / overlapping loads: only the latest applies
    const openAt = S.openTok;   // 불러오는 동안 사용자가 세션을 열었는지 / whether the user opens a session while this load runs
    S.actor = acting();
    S.listLoading = true; S.listErr = '';
    renderSideList(); paintTranscript();
    Promise.all([
      api(BASE + '/settings' + qs()).catch(function () { return null; }),
      api(BASE + '/models' + qs()).catch(function () { return null; }),
      api(BASE + '/sessions' + qs()),
    ]).then(function (res) {
      if (tok !== S.mountTok || !S.on) return;
      const st = res[0], md = res[1], ss = res[2];
      // 4차 I: 기능 깃발(설정을 못 읽었거나 features 가 없으면 전부 꺼짐) / phase 4 I: feature flags (all off when the settings failed or carry no features)
      S.features = (st && st.features && typeof st.features === 'object' && !Array.isArray(st.features)) ? st.features : {};
      if (st) {
        S.settings = st.settings || {}; S.host = st.host || ''; S.picker = !!st.folder_picker;
        // browser_folders 는 명시적으로 false 일 때만 끈다(값이 없는 서버 · 스텁은 켠 채), remote 면 서버 폴더 UI 를 숨긴다
        // browser_folders turns the feature off only when explicitly false (servers and stubs without it keep it on); remote hides the server-folder UI
        S.bfOff = st.browser_folders === false; S.remote = !!st.remote;
        window.AI365_agenticOpenFolder.off = S.bfOff;   // 컴포저 + 항목도 숨긴다(adapter G) / hides the composer + item too (adapter G)
      }
      if (md && Array.isArray(md.models) && md.models.length) S.models = md.models;
      S.sessions = (ss && ss.sessions) || [];
      // 목록이 늦게 오는 동안 사용자가 세션을 열었으면(대화 상자로 막 만든 세션 등) 그것을 지킨다: 목록에 없으면 넣고 다시 열지 않는다
      // (느린 첫 응답 뒤 마지막 세션을 다시 열어 막 만든 세션을 버리던 경합, 2026-10-20 실서버 점검)
      // Keep a session the user opened while the list was slow (one just made in the dialog, say): add it when missing and do not
      // reopen another (a race where a slow first answer reopened the last session over the new one; real-server check, 2026-10-20)
      const mine = S.openTok !== openAt && S.cur ? S.cur : null;
      if (mine && idxSess(mine.id) < 0) S.sessions.push(Object.assign({}, mine));
      sortSessions();
      S.listLoading = false; S.ready = true;
      if (v2() || S.sessions.some(function (s) { return 'notify' in s || 'seen_seq' in s; })) loadConns();   // 2차 서버만 / phase-2 servers only
      // + 메뉴에서 고른 내 컴퓨터 폴더가 기다리면 마지막 세션 대신 그 세션을 만든다(계약 F2) / a folder picked from the + menu: create that session instead of reopening the last one
      if (fsRunPend()) { ensureListPoll(); return; }
      if (mine) { renderAll(); ensureListPoll(); return; }
      let id = lastId();
      if (idxSess(id) < 0) id = S.sessions[0] ? S.sessions[0].id : '';
      if (id) openSession(id); else renderAll();
      ensureListPoll();
    }).catch(function (err) {
      if (tok !== S.mountTok || !S.on) return;
      S.listLoading = false; S.ready = true; S.listErr = err.message || T('세션 목록을 불러오지 못했습니다');
      if (fsRunPend()) return;   // 목록만 실패했을 수 있다 → 만들기는 해 본다 / only the list may have failed, so creation is still tried
      renderAll();
    });
  }

  function refreshList() {
    if (!S.on) return;
    const tok = S.mountTok;
    api(BASE + '/sessions' + qs()).then(function (d) {
      if (tok !== S.mountTok || !S.on) return;
      const cur = S.cur;
      S.sessions = ((d && d.sessions) || []).map(function (s) { return (cur && s.id === cur.id) ? Object.assign({}, s, { status: cur.status }) : s; });
      sortSessions();
      renderSideList(); renderHead(); ensureListPoll();
    }).catch(noop);   // 다음 주기에 다시 / retried on the next round
  }
  // 다른 세션이 실행 중일 때만 목록을 주기적으로 다시 읽는다(지금 세션은 스트림이 알려 준다)
  // Re-read the list periodically only while another session runs (the open session is followed by its stream)
  function ensureListPoll() {
    const need = S.on && S.sessions.some(function (s) { return BUSY[s.status] && !(S.cur && s.id === S.cur.id); });
    if (need && !S.listTimer) S.listTimer = setInterval(refreshList, LIST_POLL_MS);
    else if (!need && S.listTimer) { clearInterval(S.listTimer); S.listTimer = null; }
  }

  function openSession(id, opts) {
    opts = opts || {};
    if (!S.on || !id) return;
    flushSeen();   // 떠나는 세션의 본 데까지 먼저 / report the leaving session first
    closeStream();
    stopTaskPoll();
    const tok = ++S.openTok;
    const brief = S.sessions[idxSess(id)];
    S.cur = Object.assign({ id: id, title: '', folder: '', status: 'idle', extra_folders: [] }, brief || {});
    S.git = null; S.sessErr = ''; S.sessLoading = true; S.viewer = null; S.tasks = []; S.menu = false;
    S.tree = null; S.changes = null; S.outputs = null; S.slash = null; S.seenPosted = 0;
    clearTimeout(S.tasksKick); S.tasksKick = null;
    clearTimeout(S.cpKick); S.cpKick = null;
    resetTranscript();
    // 내 컴퓨터 폴더: 안내 줄 · 다른 세션의 대기 요청은 새로(답하던 것은 끝까지 보낸다) / browser folders: a fresh bar; other sessions' waiting requests dropped (ones in flight still answer)
    S.fsBar = ''; S.fsChk = '';
    FQ.forget(true);
    if (!opts.hist) pushHist(id);
    saveLast(id);
    renderAll();
    let row = null;
    api(sessUrl(id) + qs()).then(function (d) {
      if (tok !== S.openTok) return false;
      S.cur = Object.assign({}, S.cur, d.session || {});
      S.git = d.git || null;
      row = { status: S.cur.status, ctx: S.cur.context_pct, seq: typeof S.cur.last_seq === 'number' ? S.cur.last_seq : -1 };
      const i = idxSess(id);
      if (i >= 0) S.sessions[i] = Object.assign({}, S.sessions[i], d.session || {});
      return loadEvents(id, tok);
    }).then(function (ok) {
      if (ok === false || tok !== S.openTok) return;
      S.sessLoading = false;
      // 다시 읽은 이벤트가 세션 행보다 새것이 아니면 상태 · 컨텍스트는 행이 원본이다 / unless the replayed events are newer, the row owns status and context
      if (row && row.seq >= S.lastSeq) { S.cur.status = row.status; if (row.ctx !== undefined) S.cur.context_pct = row.ctx; }
      // 내 컴퓨터 폴더 세션의 파일 트리는 폴더 기준 상대 경로('' = 폴더 자체)로 핸들에서 읽는다(계약 F4)
      // A browser-folder session's tree uses folder-relative paths ('' = the folder itself) read from the handle (contract F4)
      const br = isBrowser();
      S.tree = br ? { root: '', nodes: {}, open: {}, browser: true } : { root: S.cur.folder, nodes: {}, open: {} };
      S.seenPosted = Number(S.cur.seen_seq) || 0;
      if (br) S.fsChk = id;   // 핸들을 찾는 동안 안내 줄을 띄우지 않는다 / no bar while the handle is looked up
      renderAll();
      scrollBottom();
      connect();
      loadTasks();
      if (br) { loadDir(''); fsAttach(); fsSync(); }   // 핸들 · 권한 → 대기 요청(새로고침 · 다른 탭 보완, 계약 F3) / handle and permission, then the waiting requests (contract F3)
      else if (S.cur.folder) loadDir(S.cur.folder);
      ensureTaskPoll();
      if (v2()) {   // 2차 패널 · 미확인 점 · 살아 있는 체크포인트 / phase-2 panels, the unseen dot and the live checkpoints
        if (!br) { loadChanges(); loadCheckpoints(); }   // 내 컴퓨터 폴더엔 git 이 없다 / no git for browser folders
        loadOutputs();
        if (!S.conns) loadConns();
        scheduleSeen();
      }
      const ae = document.activeElement;   // 다른 입력칸에 있지 않으면 입력줄로 / focus the composer unless another field has focus
      if (R.input && !R.input.disabled && (!ae || ae === document.body)) { try { R.input.focus(); } catch (e) { /* 무시 / ignore */ } }
    }).catch(function (err) {
      if (tok !== S.openTok) return;
      S.sessLoading = false; S.sessErr = err.message || T('세션을 불러오지 못했습니다');
      renderAll();
    });
  }

  // 이벤트를 처음부터 쪽 단위로 읽는다(limit 500) / read the events from the start, page by page (limit 500)
  function loadEvents(id, tok) {
    let pages = 0;
    function step() {
      return api(sessUrl(id, '/events') + qs({ after: S.lastSeq, limit: EVENT_PAGE })).then(function (d) {
        if (tok !== S.openTok) return false;
        const evs = (d && d.events) || [];
        evs.forEach(function (ev) { ingest(ev); });
        const last = (d && typeof d.last_seq === 'number') ? d.last_seq : S.lastSeq;
        if (evs.length >= EVENT_PAGE && S.lastSeq < last && ++pages < 40) return step();
        if (!evs.length && last > S.lastSeq) S.lastSeq = last;
        return true;
      });
    }
    return step();
  }

  /* ── 이벤트 → 모델 / events → model ── */
  function pushItem(it) { S.items.push(it); return it; }
  // 이벤트 하나를 모델에 넣고, 화면에 무엇을 고칠지 돌려준다(이미 본 seq 는 null) / fold one event in and report what to repaint (null for a seen seq)
  function ingest(ev) {
    if (!ev || typeof ev.seq !== 'number' || ev.seq <= S.lastSeq) return null;
    S.lastSeq = ev.seq;
    S.events.push(ev);
    const p = ev.payload || {}, r = {};
    const tid = p.task_id ? String(p.task_id) : '';
    switch (ev.kind) {
      case 'user': {
        // 끼워 넣은 글 → 대기열 글 → 보내는 중인 글 순으로 짝을 찾는다. 턴 끝에 남은 끼워 넣기 여러 개는 "\n\n" 으로 합쳐 새 턴이 되므로
        // 조각도 맞춰 본다(적대 검토 L11) / match steered texts, then queued ones, then the one being sent; leftover steers merged with
        // "\n\n" into a new turn are matched piece by piece too (review L11)
        const t = String(p.text || '').trim(), parts = pieces(t), cand = parts.length > 1 ? [t].concat(parts) : [t];
        let hitS = false, hitQ = false;
        cand.forEach(function (x) {
          const si = S.steer.indexOf(x), qi = S.queue.indexOf(x);
          if (si >= 0) { S.steer.splice(si, 1); hitS = true; }
          if (qi >= 0) { S.queue.splice(qi, 1); hitQ = true; }
        });
        if (hitS) r.pend = true;
        if (hitQ) r.queue = true;
        if (!hitS && !hitQ && S.pend && !p.steer && !p.dropped) { S.pend = ''; r.pend = true; }
        const it = pushItem({ k: 'user', ev: ev });
        if (p.dropped) { r.add = it; break; }   // 턴이 오류 · 예산으로 끝나 전달되지 않은 글(서버 변경 1) / a text never delivered because the turn ended in an error or budget stop
        S.userIt[ev.seq] = it;
        if (S.lastPlanSeq && S.lastPlanSeq > S.lastUserSeq) r.plan = S.lastPlanSeq;   // 뒤에 글이 왔으니 계획 버튼을 거둔다 / a later message retires the plan buttons
        S.lastUserSeq = ev.seq;
        if (opensTurn(p)) S.lastTurnSeq = ev.seq;   // 4차 C: 스티어링 · 내장 명령은 턴을 열지 않는다 / phase 4 C: steers and built-in commands open no turn
        r.add = it;
        break;
      }
      case 'assistant': {
        if (tid) { addChild(r, tid, { k: 'stext', ev: ev }); break; }   // 서브에이전트의 글 / a subagent's text
        if (p.rid !== undefined && p.rid !== null) S.liveDone[String(p.rid)] = true;   // 4차 A4: 이 라운드는 확정됐다(늦은 조각은 버린다) / phase 4 A4: this round is final (late pieces are dropped)
        const it = pushItem({ k: 'agent', ev: ev });
        if (p.plan) { if (S.lastPlanSeq && S.lastPlanSeq > S.lastUserSeq) r.plan = S.lastPlanSeq; S.lastPlanSeq = ev.seq; S.planIt[ev.seq] = it; }
        if (p.command && !isBusy()) r.changes = true;   // /commit · /checkpoint 같은 내장 명령은 턴 끝이 없다 / built-in commands such as /commit have no turn end
        r.add = it;
        break;
      }
      case 'tool_call': case 'tool_result': {
        const id = String(p.call_id || ('s' + ev.seq)), isCall = ev.kind === 'tool_call';
        // 서브에이전트 카드인가는 처음 본 때 정해 둔다(적대 검토 L5: 서브에이전트 안에서 거절된 task 호출은 그 카드의 자식)
        // Whether this is a subagent card is fixed when first seen (review L5: a task call refused inside a subagent is that card's child)
        const own = S.calls[id] ? !!S.calls[id].own : ownTask(p, tid, id);
        const child = own ? '' : tid;
        if (S.calls[id]) { if (isCall) S.calls[id].call = p; else S.calls[id].result = p; r.tool = id; }
        else {
          S.calls[id] = { call: isCall ? p : { call_id: id, tool: p.tool, label: p.tool, args: {} }, result: isCall ? null : p, task: child, own: own };
          if ((S.calls[id].call.tool || p.tool) === 'bash') S.bash.push(id);
          if (child) addChild(r, child, { k: 'tool', id: id });
          else { r.add = pushItem({ k: 'tool', id: id }); if (own) S.taskCalls.push(id); }
        }
        const c = S.calls[id];
        if (c.call.tool === 'bash' || p.tool === 'bash') r.term = true;
        if (c.task && S.linkT[c.task]) r.prow = S.linkT[c.task];
        if (own) {   // 호출 · 결과의 subagent.task_id(또는 task_id)가 오면 확정 연결 / subagent.task_id (or task_id) on the call or the result fixes the link
          const st = (p.subagent && p.subagent.task_id) ? String(p.subagent.task_id) : tid;
          if (st && S.fixed[id] !== st) { S.fixed[id] = st; r.relink = true; }
          if (!isCall) r.tasks = true;   // 서랍의 서브에이전트 행 / the drawer's subagent row
        }
        break;
      }
      case 'approval': {
        const aid = String(p.approval_id || ('s' + ev.seq)), had = S.approvals[aid];
        S.approvals[aid] = Object.assign({}, had || {}, p);   // 같은 approval_id 의 새 이벤트 = 결정 / a newer event with the same id = the decision
        if ((S.approvals[aid].decision || 'pending') !== 'pending') delete S.deciding[aid];
        if (had) r.appr = aid; else r.add = pushItem({ k: 'appr', id: aid });   // 서브에이전트의 승인도 본문에 / subagent approvals stay in the body
        if (p.call_id && S.calls[p.call_id]) {
          r.tool = String(p.call_id);
          const ct = S.calls[p.call_id].task;
          if (ct && S.linkT[ct]) r.prow = S.linkT[ct];
        }
        break;
      }
      case 'status': {
        const st = p.state || 'idle';
        S.lastStatus = p;
        if (S.cur) S.cur.status = st;
        if (st === 'stopped' || st === 'error') r.add = pushItem({ k: 'mark', ev: ev });
        if (!BUSY[st] && S.queue.length) { S.queue = []; r.queue = true; }
        if (!BUSY[st] && S.steer.length) { S.steer = []; r.pend = true; }   // 남은 끼워 넣기는 서버가 새 턴으로 잇는다 / leftover steers become the server's next turn
        r.status = st;
        break;
      }
      case 'summary': r.add = pushItem({ k: 'sum', ev: ev }); break;
      case 'context': if (S.cur && typeof p.pct === 'number') S.cur.context_pct = p.pct; r.ctx = true; break;
      case 'error': r.add = pushItem({ k: 'err', ev: ev }); break;
      case 'hook':
        if (tid) addChild(r, tid, { k: 'hook', ev: ev }); else r.add = pushItem({ k: 'hook', ev: ev });
        break;
      case 'compact':   // 서브에이전트 턴 안 압축은 그 카드 안에(적대 검토 L6) / a compaction inside a subagent's turn goes into its card (review L6)
        if (tid) addChild(r, tid, { k: 'compact', ev: ev }); else r.add = pushItem({ k: 'compact', ev: ev });
        break;
      case 'checkpoint':
        if (p.action === 'restore') { r.add = pushItem({ k: 'cpmark', ev: ev }); r.git = true; }   // 파일이 바뀌었다(/undo 포함) / the files changed (/undo too)
        else {
          if (p.id && S.cpLive) S.cpLive[String(p.id)] = true;   // 막 만든 것은 살아 있다(정리 여부는 아래 다시 읽기로) / a fresh one is alive; trimming shows on the re-read below
          if (p.seq !== undefined && p.seq !== null && p.id) { S.cps[p.seq] = p; r.user = p.seq; }   // ⟲ 는 그 user 말풍선에 / the restore button goes on that user bubble
          if (!isBusy()) r.changes = true;   // 턴 밖(명령 · 버튼)의 체크포인트 / a checkpoint outside a turn (command or button)
        }
        r.cps = true;   // 서버가 50개 넘는 것을 정리했을 수 있다 → GET …/checkpoints(적대 검토 M2) / the server may have trimmed past 50 → GET …/checkpoints (review M2)
        break;
      case 'notify': r.add = pushItem({ k: 'notify', ev: ev }); break;
      // 6차 D(덧붙임 2 의 1): 질문. 같은 question_id 의 새 이벤트 = 답 · 닫힘(승인과 같은 방식). 그리기는 깃발(ask)이 맡고 모델은 늘 담는다
      // Phase 6 D (addendum 2 item 1): a question; a newer event with the same question_id = the answer or the close (like approvals).
      // Drawing waits for the flag (ask); the model always keeps it
      case 'question': {
        const qid = String(p.question_id || ('s' + ev.seq)), had = S.questions[qid];
        S.questions[qid] = Object.assign({}, had || {}, p);
        if (qDone(S.questions[qid])) { delete S.asking[qid]; delete S.qErr[qid]; }
        if (had) r.ask = qid; else r.add = pushItem({ k: 'ask', id: qid });
        if (p.call_id && S.calls[p.call_id]) r.tool = String(p.call_id);   // 그 ask_user 카드는 이 카드가 대신한다 / this card stands in for its ask_user card
        r.line = true;   // 상태 줄 글('답을 기다리는 중')만 다시 / repaint only the status line wording ('waiting for your answer')
        break;
      }
      // 6차 C(덧붙임 2 의 2): 끝내기 전 확인 한 줄. 서브에이전트 · 시험 안의 것(task_id)은 그 카드 안에
      // Phase 6 C (addendum 2 item 2): the 'before finishing' line; one inside a subagent or test (task_id) goes into that card
      case 'check':
        if (tid) addChild(r, tid, { k: 'check', ev: ev }); else r.add = pushItem({ k: 'check', ev: ev });
        break;
      // 6차 M(덧붙임 2 의 4): 할 일 목록(늘 전체). 맨 위 것만 입력줄 위 목록이 된다, 새 목록이 오면 펼침은 다시 자동으로
      // Phase 6 M (addendum 2 item 4): the to-do list (always whole); only top-level ones feed the list above the composer, and a new
      // list puts its open state back to automatic
      case 'todo':
        if (!tid) { S.todo = { seq: ev.seq, items: todoItems(p.items) }; S.todoOpen = null; r.todo = true; }
        break;
      default: break;   // 모르는 종류는 건너뛴다 / unknown kinds are skipped
    }
    if (r.relink) r.relink = fixLinks();   // 바뀐 부모 카드 목록 / the parent cards whose children changed
    return r;
  }

  /* ── 서브에이전트 자식 ↔ task 카드 연결 / linking subagent children to task cards ──
     자식 이벤트에는 task_id 만 있고 부모 task 호출에는 없을 수 있다. 연결 순서: 결과의 subagent.task_id(확정) →
     /tasks 행의 label(= description) 일치 → 결과가 아직 없는 가장 이른 task 카드(잠정). 잠정 연결은 /tasks 를 읽을 때마다 다시 맞춘다.
     부모 카드를 못 찾으면 그 자식은 일반 카드로 본문에 그린다.
     Child events carry a task_id the parent task call may lack. Linking order: the result's subagent.task_id (fixed), then a /tasks
     row whose label (= description) matches, then the earliest task card still without a result (tentative). Tentative links are
     rematched on every /tasks read. A child without any parent card is drawn as an ordinary card in the body. */
  // 서브에이전트 카드가 될 task 호출인가: subagent.task_id 가 있거나 task_id 가 없거나(맨 위), task_id 가 아직 다른 카드에 묶이지 않았을 때.
  // 이미 다른 카드에 묶인 task_id 를 단 task 호출 = 그 서브에이전트 안에서 거절된 호출(깊이 1) → 일반 자식 카드(적대 검토 L5)
  // Is this task call a subagent card: it carries subagent.task_id, or no task_id (top level), or a task_id not bound to another card yet.
  // A task call whose task_id is already bound to another card was refused inside that subagent (depth one) → an ordinary child card (review L5)
  // 6차 G: agent_test 도 서브에이전트처럼 자식(task_id)을 품는 카드다(덧붙임 2 의 7) / phase 6 G: agent_test is a card holding children (task_id) like a subagent (addendum 2 item 7)
  function cardTool(tool) { return tool === 'task' || tool === 'agent_test'; }
  function ownTask(p, tid, id) {
    if (!cardTool(p.tool)) return false;
    if (p.subagent && p.subagent.task_id) return true;
    if (!tid) return true;
    const bound = S.linkT[tid];
    return !(bound && bound !== id);
  }
  // "\n\n" 으로 이어 붙인 글의 조각 / the pieces of a text joined with "\n\n"
  function pieces(t) { return String(t || '').split(/\n\s*\n/).map(function (x) { return x.trim(); }).filter(Boolean); }
  function descOf(cid) { const c = S.calls[cid]; return c ? String((c.call.args || {}).description || '') : ''; }
  function taskRow(tid) { for (let i = 0; i < S.tasks.length; i++) if (String(S.tasks[i].id) === tid) return S.tasks[i]; return null; }
  function freeCalls(taken) { return S.taskCalls.filter(function (c) { return !taken[c]; }); }
  function guessParent(tid) {
    const free = freeCalls(S.linkC), row = taskRow(tid);
    if (row && row.label) { const m = free.filter(function (c) { return descOf(c) === String(row.label); })[0]; if (m) return m; }
    return free.filter(function (c) { return !S.calls[c].result; })[0] || '';
  }
  function addChild(r, tid, it) {
    it.task = tid;
    if (S.tids.indexOf(tid) < 0) S.tids.push(tid);
    let pc = S.linkT[tid];
    if (!pc && !S.orph[tid]) {
      pc = guessParent(tid);
      if (pc) { S.linkT[tid] = pc; S.linkC[pc] = tid; } else S.orph[tid] = true;
      r.tasks = true;   // /tasks 로 맞춰 본다 / confirm against /tasks
    }
    if (S.orph[tid]) { r.add = pushItem(it); return; }
    const sub = S.sub[tid] || (S.sub[tid] = { items: [], tools: 0 });
    sub.items.push(it);
    if (it.k === 'tool') sub.tools += 1;
    r.sub = { parent: pc, it: it };
  }
  // 확정 연결은 두고 나머지를 /tasks label → 지금 연결 → 순서로 다시 맞춘다 → 자식이 바뀐 부모 카드 call id 목록
  // Keep the fixed links, rematch the rest by /tasks label, then the current link, then order → call ids of parents whose children changed
  function fixLinks() {
    const before = Object.assign({}, S.linkC), nextT = {}, nextC = {};
    Object.keys(S.fixed).forEach(function (c) { const t = S.fixed[c]; if (!nextT[t] && !nextC[c]) { nextT[t] = c; nextC[c] = t; } });
    const pending = S.tids.filter(function (t) { return !nextT[t] && !S.orph[t]; });
    pending.forEach(function (t) {
      const row = taskRow(t);
      if (!row || !row.label) return;
      const c = freeCalls(nextC).filter(function (x) { return descOf(x) === String(row.label); })[0];
      if (c) { nextT[t] = c; nextC[c] = t; }
    });
    pending.forEach(function (t) {
      if (nextT[t]) return;
      const old = S.linkT[t];
      const c = (old && !nextC[old]) ? old : freeCalls(nextC).filter(function (x) { return !S.calls[x].result; })[0];
      if (c) { nextT[t] = c; nextC[c] = t; }
      else {   // 둘 곳이 없다 → 본문의 일반 카드로 / nowhere to go → ordinary cards in the body
        S.orph[t] = true;
        const sub = S.sub[t];
        if (sub) { sub.items.forEach(function (it) { pushItem(it); if (S.on && R.tx) appendItem(it); }); delete S.sub[t]; }
      }
    });
    S.linkT = nextT; S.linkC = nextC;
    const changed = {};
    Object.keys(before).forEach(function (c) { if (before[c] !== nextC[c]) changed[c] = true; });
    Object.keys(nextC).forEach(function (c) { if (before[c] !== nextC[c]) changed[c] = true; });
    return Object.keys(changed);
  }
  function repaintParents(list) { (list || []).forEach(function (c) { repaintTool(c); }); }
  // 처음 보는 task_id 는 /tasks 를 곧 다시 읽어 label 로 맞춘다(묶어서 한 번) / an unseen task_id re-reads /tasks soon to match labels (batched)
  function kickTasks() {
    if (S.tasksKick || !S.on || !S.cur) return;
    S.tasksKick = setTimeout(function () { S.tasksKick = null; loadTasks(); }, TASKS_KICK_MS);
  }

  /* ── 살아 있는 체크포인트(적대 검토 M2) / live checkpoints (review M2) ──
     ⟲ 는 이벤트 재생만으로 붙이지 않는다: 서버가 50개를 넘겨 정리한 체크포인트는 GET …/checkpoints 에 없으니 그 id 에만 붙인다.
     세션을 열 때와 checkpoint 이벤트 뒤에 다시 읽는다. The restore button is not attached from the replay alone: checkpoints the
     server trimmed past 50 are missing from GET …/checkpoints, so only listed ids get one. Re-read on open and after checkpoint events. */
  function cpShown(cp) { return !!(cp && cp.id && S.cpLive && S.cpLive[String(cp.id)]); }
  function repaintCp(cid) { Object.keys(S.cps).forEach(function (seq) { if (S.cps[seq] && String(S.cps[seq].id) === String(cid)) repaintUser(Number(seq)); }); }
  function loadCheckpoints() {
    if (!S.on || !S.cur || !v2() || isBrowser()) return;   // 내 컴퓨터 폴더엔 체크포인트가 없다 / no checkpoints for browser folders
    const tok = S.openTok, sid = S.cur.id, my = (S.cpSeq = (S.cpSeq || 0) + 1);
    api(sessUrl(sid, '/checkpoints') + qs()).then(function (d) {
      if (tok !== S.openTok || my !== S.cpSeq) return;
      const live = {}, old = S.cpLive || {};
      ((d && d.checkpoints) || []).forEach(function (c) { if (c && c.id) live[String(c.id)] = true; });
      S.cpLive = live;
      Object.keys(S.cps).forEach(function (seq) { const id = String(S.cps[seq].id); if (!!old[id] !== !!live[id]) repaintUser(Number(seq)); });
    }).catch(noop);   // 못 읽으면 지금 표시를 둔다 / keep the current marks when the read fails
  }
  function kickCheckpoints() {
    if (S.cpKick || !S.on || !S.cur) return;
    S.cpKick = setTimeout(function () { S.cpKick = null; loadCheckpoints(); }, TASKS_KICK_MS);
  }

  // 스트림으로 온 이벤트 하나 → 필요한 곳만 다시 그림 / one streamed event → repaint only what changed
  function onLive(ev) {
    const r = ingest(ev);
    if (!r || !S.on || !R.tx) return;
    const near = nearBottom();
    if (r.pend) paintPend();
    if (r.add && !liveSwap(r.add)) appendItem(r.add);   // 4차 A4: 같은 rid 의 답은 임시 말풍선 자리에 / phase 4 A4: an answer with the live rid takes the bubble's place
    if (r.add) syncRetry();   // 4차 C: 새 턴 · 오류 줄 · 구분선이 [다시 시도] 자리를 바꾼다 / phase 4 C: a new turn, error line or marker moves [Retry]
    if (r.sub) appendSub(r.sub.parent, r.sub.it);
    if (r.relink && r.relink.length) repaintParents(r.relink);
    if (r.tool) repaintTool(r.tool);
    if (r.prow) repaintTaskRow(r.prow);
    if (r.appr) repaintAppr(r.appr);
    if (r.ask) repaintAsk(r.ask);          // 6차 D / phase 6 D
    if (r.todo) paintTodo();               // 6차 M / phase 6 M
    if (r.line) { paintStatus(); syncComposer(); }   // 6차 D: '답을 기다리는 중' + 입력줄 안내 / phase 6 D: 'waiting for your answer' plus the composer hint
    if (r.user !== undefined) repaintUser(r.user);
    if (r.plan) repaintPlan(r.plan);
    if (r.status) onStatusChange(r.status, ev.ts);
    if (r.ctx) paintSec('ctx');
    if (r.term) paintSec('term');
    if (r.queue) paintQueue();
    if (r.tasks) kickTasks();
    if (r.cps) kickCheckpoints();
    if (r.git) afterGit(); else if (r.changes) loadChanges();
    if (near) scrollBottom();
    scheduleSeen();
  }

  function onStatusChange(st, ts) {
    if (!S.cur) return;
    if (st !== 'running') liveEnd();   // 4차 A4: 턴 끝(idle · stopped · error) · 승인 대기 = 남은 임시 글을 걷는다 / phase 4 A4: a turn end or an approval wait drops the live text
    const i = idxSess(S.cur.id);
    if (i >= 0) { S.sessions[i] = Object.assign({}, S.sessions[i], { status: st }, ts ? { updated: ts } : {}); sortSessions(); }
    renderSideList(); paintStatus(); syncComposer(); repaintPendingTools();
    paintTodo();   // 6차 M: 다 끝났고 턴이 끝나면 접는다 / phase 6 M: folded once all are done and the turn ended
    ensureTaskPoll();
    // 상태로 바뀌는 것(버튼 disabled)만 제자리에서 토글한다: 다시 그리면 패널 스크롤이 처음으로 가고 펼친 카드가 깜빡인다(적대 검토 L7)
    // Toggle only the state-driven bits (disabled buttons) in place: a repaint resets panel scroll and flickers open cards (review L7)
    syncPlanBtns(); syncChangesBtns(); syncRetry();   // 4차 C: [다시 시도]는 쉬는 동안만 / phase 4 C: [Retry] only while not running
    if (!BUSY[st]) {
      loadTasks(); refreshMeta(); refreshTree(); refreshViewer();
      if (v2()) { loadChanges(); loadOutputs(); }   // 턴 끝 / the end of a turn
      fsDropWaiting();   // 턴이 끝나면 서버가 남은 브라우저 요청을 정리했다 / the server dropped any browser request left at the end of the turn
    }
    ensureListPoll();
  }

  // 서버 응답의 세션으로 갱신 - last_seq 가 스트림보다 오래됐으면 상태 · 컨텍스트는 스트림 쪽을 믿는다
  // Update from a session in an API reply; when its last_seq is older than the stream, status and context keep the stream's values
  function upsert(s) {
    if (!s || !s.id) return;
    const isCur = !!(S.cur && S.cur.id === s.id);
    let changed = '';
    if (isCur) {
      const fresh = typeof s.last_seq !== 'number' || s.last_seq >= S.lastSeq;
      const next = Object.assign({}, S.cur, s);
      if (!fresh) { next.status = S.cur.status; next.context_pct = S.cur.context_pct; }
      if (next.status !== S.cur.status) changed = next.status;
      S.cur = next;
    }
    const i = idxSess(s.id);
    const entry = Object.assign({}, i >= 0 ? S.sessions[i] : {}, s, isCur ? { status: S.cur.status } : {});
    if (i >= 0) S.sessions[i] = entry; else S.sessions.push(entry);
    sortSessions();
    renderSideList(); renderHead(); syncComposer();
    if (isCur) {
      paintSec('env'); paintSec('ctx'); paintSec('connectors');
      syncPlanBtns();
      if (changed) onStatusChange(changed);
    }
    ensureListPoll();
  }

  function refreshMeta() {
    if (!S.cur) return;
    const tok = S.openTok, sid = S.cur.id;
    api(sessUrl(sid) + qs()).then(function (d) {
      if (tok !== S.openTok || !S.cur) return;
      if (d && d.git) S.git = d.git;
      if (d && d.session) upsert(d.session); else paintSec('env');
    }).catch(noop);
  }

  /* ── 스트림(SSE) / the stream (SSE) ── */
  function connect() {
    closeStream();
    if (!S.on || !S.cur || typeof window.EventSource !== 'function') return;
    if (S.gone === S.cur.id) return;   // 4차 G: 다른 데서 지워진 세션엔 다시 붙지 않는다 / phase 4 G: never reattach to a session deleted elsewhere
    const sid = S.cur.id, tok = S.openTok;
    let es;
    try { es = new EventSource(sessUrl(sid, '/stream') + qs({ after: S.lastSeq })); } catch (e) { liveDrop(); S.reFails += 1; paintReconn(); retry(sid, tok); return; }
    S.es = es;
    es.onopen = function () {
      if (S.es !== es) return;
      const was = S.reFails;
      S.reFails = 0;
      paintReconn();   // 4차 G: 다시 붙었으면 '다시 연결하는 중' 을 걷는다 / phase 4 G: reattached, so the reconnecting note goes
      if (was > 0) refreshFlags();   // 4차: 끊겼다 붙음 = 서버가 새 코드로 다시 켜졌을 수 있다 / phase 4: a reattach after a drop may mean a server back on new code
      if (isBrowser()) fsSync();   // 다시 붙을 때마다 대기 요청을 맞춰 본다(계약 F3) / re-sync the waiting requests on every (re)connect (contract F3)
    };
    es.onmessage = function (m) {
      if (S.es !== es || tok !== S.openTok) return;
      let ev = null;
      try { ev = JSON.parse(m.data); } catch (err) { return; }
      onLive(ev);
    };
    // 내 컴퓨터 폴더의 도구 요청(seq 없는 transient, 계약 E) / browser-folder tool requests (transient, no seq; contract E)
    es.addEventListener('tool_request', function (m) {
      if (S.es !== es || tok !== S.openTok) return;
      let p = null;
      try { p = JSON.parse(m.data); } catch (err) { return; }
      onToolRequest(p);
    });
    // 4차 A4: 흘러나오는 답(transient, seq 없음). 리스너는 늘 붙이고 깃발은 onDelta 가 본다(설정이 오기 전에 연 세션도 듣게)
    // Phase 4 A4: the answer streaming in (transient, no seq). The listener is always attached and onDelta checks the flag (so a
    // session opened before the settings arrived still hears it)
    es.addEventListener('delta', function (m) {
      if (S.es !== es || tok !== S.openTok) return;
      let p = null;
      try { p = JSON.parse(m.data); } catch (err) { return; }
      onDelta(p);
    });
    es.onerror = function () {   // 끊김(서버 재시작 · 응답 끝) → 닫고 3초 뒤 after 를 새로 해서 다시 / dropped → close, reconnect in 3 s with a fresh after
      if (S.es !== es) return;
      es.close();
      S.es = null;
      // 4차 A4: 임시 글은 내려놓는다(확정으로 두지 않는다). 다시 붙으면 서버의 snapshot 이 되살린다
      // Phase 4 A4: the live text is put down (not finalized); after the reattach the server's snapshot brings it back
      liveDrop();
      S.reFails += 1;
      paintReconn();
      if (S.reFails % 3 === 0) checkGone(sid, tok);   // 4차 G: 3번마다 세션이 아직 있는지 / phase 4 G: every third drop, is the session still there
      retry(sid, tok);
    };
  }
  // 4차 G: 붙지 못하고 연속 2번 이상 끊기면 상태 줄에 '다시 연결하는 중', 붙으면 걷는다(깃발과 무관). 응답이 끝나 끊기는 것은 바로 다시 붙으므로
  // 1번에서 멈춘다. 세션이 다른 데서 지워졌으면(GET 404) 다시 붙기를 멈추고 '이 세션은 지워졌습니다'
  // Phase 4 G: two or more drops in a row without an open show 'reconnecting' in the status line, an open clears it (no flag needed).
  // A stream that simply ends reattaches at once, so it stops at one. A session deleted elsewhere (GET 404) stops reattaching and says so
  function reconnShown() { return S.reFails >= 2 && !!S.cur && !S.sessLoading && !S.sessErr; }
  function goneShown() { return !!(S.cur && S.gone && S.gone === S.cur.id); }
  function reconnMode() { return goneShown() ? 'gone' : (reconnShown() ? 're' : ''); }
  function paintReconn() { if (R.status && (R.status.getAttribute('data-reconn') || '') !== reconnMode()) paintStatus(); }
  function checkGone(sid, tok) {
    api(sessUrl(sid) + qs()).then(noop, function (err) {
      if (!err || err.status !== 404 || tok !== S.openTok || !S.cur || S.cur.id !== sid) return;
      S.gone = sid;
      closeStream();   // 다시 붙기를 멈춘다 / stop reattaching
      paintStatus();
    });
  }
  function retry(sid, tok) {
    clearTimeout(S.reTimer);
    S.reTimer = setTimeout(function () {
      S.reTimer = null;
      if (S.on && S.cur && S.cur.id === sid && tok === S.openTok && S.gone !== sid) connect();
    }, S.reFails > 5 ? RETRY_SLOW_MS : RETRY_MS);
  }
  // 4차: 끊겼다 다시 붙으면 깃발을 다시 읽는다(켜지는 방향만). 새로 켜진 것이 있으면 모델 목록 · 세션을 다시 읽고 깃발에 걸린 곳을 다시 그린다
  // Phase 4: after a drop and a reattach the flags are read again (turning on only). Newly on flags re-read the models and the
  // session and repaint what depends on them
  // agents = 5차 [배포], 그 뒤 = 6차(계약 6 J · 덧붙임 2 의 9) / agents = phase 5 [Deploy]; the rest = phase 6 (contract 6 J, addendum 2 item 9)
  const FLAG_NAMES = ['stream', 'retry', 'effort', 'preview', 'rules', 'agents',
    'ask', 'checks', 'agent_test', 'file_pick', 'view', 'todo', 'pdf', 'attach_images'];
  // 수정 라운드 L5: 다시 붙을 때마다 읽지 않는다. 한 번 더 읽어 새로 켜진 것이 없으면 이 페이지에서는 그만 읽는다(같은 서버),
  // 켜진 것이 있으면(새 서버) 다음 재접속 때 한 번 더 본다 / fix round L5: not on every reattach. One more read; when nothing new is on,
  // reading stops for this page (the same server); when something turned on (a new server) the next reattach looks once more
  let flagsQuiet = false, flagsBusy = false;
  function refreshFlags() {
    if (!S.on || flagsQuiet || flagsBusy || FLAG_NAMES.every(feat)) return;
    const tok = S.mountTok;
    flagsBusy = true;
    Promise.all([api(BASE + '/settings' + qs()).catch(function () { return null; }), api(BASE + '/models' + qs()).catch(function () { return null; })]).then(function (res) {
      flagsBusy = false;
      if (tok !== S.mountTok || !S.on) return;
      const next = res[0] && res[0].features;
      if (!next || typeof next !== 'object' || Array.isArray(next)) return;
      const gained = Object.keys(next).filter(function (k) { return next[k] === true && !feat(k); });
      if (!gained.length) { flagsQuiet = true; return; }
      S.features = Object.assign({}, S.features);
      gained.forEach(function (k) { S.features[k] = true; });
      if (res[1] && Array.isArray(res[1].models) && res[1].models.length) S.models = res[1].models;
      if (!S.cur || S.sessLoading || S.sessErr) { renderAll(); return; }
      const near = nearBottom();
      paintTranscript(); renderHead(); renderEnv(); syncComposer();   // renderHead = 5차 [배포] / phase 5 [Deploy]
      paintTodo(); paintImgs();   // 6차 / phase 6
      if (near) scrollBottom();
      refreshMeta();   // 새 서버의 세션 모양(규칙 id · effort) / the new server's session shape (rule ids, effort)
    });
  }
  function closeStream() {
    clearTimeout(S.reTimer); S.reTimer = null;
    if (S.es) { try { S.es.close(); } catch (e) { /* 이미 닫힘 / already closed */ } S.es = null; }
  }
  // 보내기 · 승인 · 중단 뒤 스트림이 쉬고 있으면 기다리지 않고 바로 다시 붙는다 / after send, approve or stop, reattach at once when the stream is idle
  function kick() { if (S.on && S.cur && !S.es) connect(); }

  /* ── 흘러나오는 답(4차 A4, features.stream) / the answer streaming in (phase 4 A4, features.stream) ──
     SSE 'delta'(transient, seq 없음): {rid, text} = 이어 붙이기, {rid, reset} = 그 rid 의 임시 글 지우기(다시 받는 중), {rid, text, snapshot}
     = 지금까지 전체로 바꾸기(다시 붙은 직후). 트랜스크립트 맨 끝(대기 말풍선 · 상태 줄 앞)에 임시 답변 말풍선 하나([data-ag-live])를 두고
     조각마다가 아니라 한 프레임에 한 번 그 말풍선만 마크다운 렌더러로 다시 그린다. 같은 rid 의 assistant 이벤트가 오면 그 자리를 그 이벤트가
     차지하고, 턴이 끝나거나(idle · stopped · error) 승인 대기로 가면 남은 임시 글을 걷는다. 확정된 rid 의 늦은 조각은 버린다.
     SSE 'delta' (transient, no seq): {rid, text} appends, {rid, reset} clears that rid's text (it is being received again), {rid, text,
     snapshot} replaces it with everything so far (right after a reattach). One live bubble ([data-ag-live]) sits at the end of the
     transcript (before the pending bubbles and the status line); only that bubble is redrawn through the markdown renderer, once per
     frame rather than once per piece. An assistant event with the same rid takes its place; the end of a turn (idle, stopped, error) or
     a wait for approval drops what is left. Late pieces of a finalized rid are ignored. */
  function onDelta(p) {
    if (!p || p.rid === undefined || p.rid === null || !S.on || !S.cur || !feat('stream')) return;
    const rid = String(p.rid);
    if (!rid || S.liveDone[rid]) return;   // 확정된(또는 끝난) 라운드의 늦은 조각 / a late piece of a finalized (or ended) round
    if (p.reset) { if (S.live && S.live.rid === rid) liveDrop(); return; }
    if (S.live && S.live.rid !== rid) liveEnd();   // 새 라운드: 앞 라운드의 임시 글은 확정으로 두고 걷는다(그 이벤트는 따로 온다) / a new round finalizes and drops the previous round's text (its event comes on its own)
    if (!S.live) S.live = { rid: rid, text: '' };
    const text = typeof p.text === 'string' ? p.text : '';
    if (p.snapshot) S.live.text = text; else S.live.text += text;
    liveSchedule();
  }
  // 한 프레임에 한 번(requestAnimationFrame, 없으면 16ms) / once per frame (requestAnimationFrame, else 16 ms)
  function liveSchedule() {
    if (S.liveRaf) return;
    const tick = function () { S.liveRaf = null; livePaint(); };
    S.liveRaf = typeof window.requestAnimationFrame === 'function' ? { raf: window.requestAnimationFrame(tick) } : { to: setTimeout(tick, 16) };
  }
  function liveStop() {
    const r = S.liveRaf;
    if (!r) return;
    S.liveRaf = null;
    if (r.raf !== undefined) window.cancelAnimationFrame(r.raf); else clearTimeout(r.to);
  }
  // 글은 마크다운 렌더러가 이스케이프한다 / the markdown renderer escapes the text
  function liveHtml() {
    const L = S.live;
    return L && L.text ? '<div class="ai365-ag-msg agent live" data-ag-live="' + E(L.rid) + '" aria-busy="true" data-i18n-skip>' + md(L.text) + '</div>' : '';
  }
  // 임시 말풍선만 다시 그린다(없으면 맨 끝에 넣는다). 읽느라 위로 올려 둔 스크롤은 끌어내리지 않는다
  // Redraw the live bubble only (inserted at the end when missing); a scroll moved up for reading is not pulled down
  function livePaint() {
    if (!S.on || !R.tx || !R.status) return;
    const L = S.live;
    const el = R.tx.querySelector('[data-ag-live]');
    if (!L || !L.text) { if (el) el.remove(); return; }
    const near = nearBottom();
    if (el && el.getAttribute('data-ag-live') === L.rid) el.innerHTML = md(L.text);
    else {
      if (el) el.remove();
      const hint = R.tx.querySelector('.ai365-ag-hint');
      if (hint) hint.remove();
      (R.tx.querySelector('.ai365-ag-msg.pend') || R.status).insertAdjacentHTML('beforebegin', liveHtml());
    }
    S.livePaints += 1;
    if (near) scrollBottom();
  }
  function liveDrop() {
    liveStop();
    S.live = null;
    const el = R.tx && R.tx.querySelector('[data-ag-live]');
    if (el) el.remove();
  }
  // 턴 끝 · 승인 대기: 지금 rid 를 확정된 것으로 두고 걷는다(늦은 조각이 다시 띄우지 않게) / end of a turn or an approval wait: mark the rid finalized and drop it
  function liveEnd() { if (S.live) { S.liveDone[S.live.rid] = true; liveDrop(); } }
  // 같은 rid 의 assistant 항목 → 임시 말풍선 자리에 그 항목을 그린다(깜빡임 없이 같은 자리, 그렸으면 true)
  // An assistant item with the same rid takes the live bubble's place (same spot, no flicker; true when drawn)
  function liveSwap(it) {
    const L = S.live, p = (it && it.ev && it.ev.payload) || {};
    if (!L || it.k !== 'agent' || p.rid === undefined || p.rid === null || String(p.rid) !== L.rid) return false;
    liveStop();
    S.live = null;
    const el = R.tx && R.tx.querySelector('[data-ag-live]');
    if (!el) return false;
    el.outerHTML = itemHtml(it);
    return true;
  }

  /* ── 백그라운드 작업 / background tasks ── */
  function loadTasks() {
    if (!S.on || !S.cur) return;
    const tok = S.openTok, sid = S.cur.id;
    api(sessUrl(sid, '/tasks') + qs()).then(function (d) {
      if (tok !== S.openTok) return;
      S.tasks = (d && d.tasks) || [];
      if (S.tids.length) repaintParents(fixLinks());   // label 로 서브에이전트 연결을 다시 맞춘다 / rematch subagent links by label
      paintSec('tasks');
      ensureTaskPoll();
    }).catch(noop);
  }
  // 세션이 실행 중이거나 백그라운드 작업이 돌고 있는 동안 5초마다 / every 5 s while the session runs or a background task is running
  function ensureTaskPoll() {
    const need = S.on && !!S.cur && !S.sessLoading && (isBusy() || S.tasks.some(function (t) { return t.status === 'running'; }));
    if (need && !S.taskTimer) S.taskTimer = setInterval(loadTasks, TASK_POLL_MS);
    else if (!need) stopTaskPoll();
  }
  function stopTaskPoll() { if (S.taskTimer) { clearInterval(S.taskTimer); S.taskTimer = null; } }

  /* ── 2차 패널 데이터 · 미확인 보고 / phase-2 panel data and seen reports ── */
  // MCP 도구 커넥터(전역 목록, 마운트마다 한 번) / MCP tool connectors (a global list, once per mount)
  function loadConns() {
    if (!S.on) return;
    const tok = S.mountTok;
    S.conns = { loading: true, list: (S.conns && S.conns.list) || null, err: '' };
    paintSec('connectors');
    api(BASE + '/connectors' + qs()).then(function (d) {
      if (tok !== S.mountTok || !S.on) return;
      S.conns = { loading: false, list: (d && Array.isArray(d.connectors)) ? d.connectors : [], err: '' };
      paintSec('connectors');
      // 목록이 승인 카드보다 늦게 오면 커넥터 규칙 범위(id)를 이름으로 다시 그린다 / when the list arrives after the cards, connector scopes switch from ids to names
      Object.keys(S.approvals).forEach(function (aid) {
        const a = S.approvals[aid];
        if ((a.decision || 'pending') === 'pending' && a.rule && a.rule.tool === 'mcp_tool') repaintAppr(aid);
      });
    }).catch(function (err) {
      if (tok !== S.mountTok || !S.on) return;
      S.conns = { loading: false, list: null, err: err.message || T('연결 도구를 불러오지 못했습니다') };
      paintSec('connectors');
    });
  }
  // 세션 열 때 · 턴 끝 · 복원 · 커밋 뒤(계약 2 H). 다시 읽는 동안 지금 목록을 둔다 / on open, turn end, restore and commit (contract 2 H); the current list stays while re-reading
  // 겹친 요청은 마지막 것만 적용한다(늦게 온 옛 응답이 새 목록을 덮지 않게) / overlapping reads: only the latest applies, so a late old reply never overwrites a newer list
  function loadChanges() {
    if (!S.on || !S.cur || !v2() || isBrowser()) return;   // 내 컴퓨터 폴더엔 git 이 없다(서버 409) / no git for browser folders (the server answers 409)
    const tok = S.openTok, sid = S.cur.id, old = S.changes, my = (S.chSeq = (S.chSeq || 0) + 1);
    S.changes = { loading: true, data: old && old.data, err: '' };
    if (!old || !old.data) paintSec('changes');
    api(sessUrl(sid, '/changes') + qs()).then(function (d) {
      if (tok !== S.openTok || my !== S.chSeq) return;
      S.changes = { loading: false, data: d || { repo: false, files: [] }, err: '' };
      paintSec('changes');
    }).catch(function (err) {
      if (tok !== S.openTok || my !== S.chSeq) return;
      S.changes = { loading: false, data: old && old.data, err: (old && old.data) ? '' : (err.message || T('변경 사항을 불러오지 못했습니다')) };
      paintSec('changes');
    });
  }
  function loadOutputs() {
    if (!S.on || !S.cur || !v2()) return;
    const tok = S.openTok, sid = S.cur.id, old = S.outputs, my = (S.outSeq = (S.outSeq || 0) + 1);
    S.outputs = { loading: true, list: old && old.list, err: '' };
    if (!old || !old.list) paintSec('outputs');
    api(sessUrl(sid, '/outputs') + qs()).then(function (d) {
      if (tok !== S.openTok || my !== S.outSeq) return;
      S.outputs = { loading: false, list: (d && Array.isArray(d.outputs)) ? d.outputs : [], err: '' };
      paintSec('outputs');
    }).catch(function (err) {
      if (tok !== S.openTok || my !== S.outSeq) return;
      S.outputs = { loading: false, list: old && old.list, err: (old && old.list) ? '' : (err.message || T('산출물을 불러오지 못했습니다')) };
      paintSec('outputs');
    });
  }
  // 열린 세션의 이벤트를 받으면 1초 디바운스(최대 5초)로 POST /seen(문서가 보일 때만) / on events in the open session, POST /seen after a 1 s debounce (5 s at most), only while the page is visible
  function visible() { return document.visibilityState === 'visible'; }
  function scheduleSeen() {
    if (!S.on || !S.cur || !v2() || !visible() || S.sessLoading) return;
    if (S.lastSeq <= Math.max(S.seenPosted, Number(S.cur.seen_seq) || 0)) return;
    const now = Date.now();
    if (!S.seenTimer) S.seenFirst = now;
    clearTimeout(S.seenTimer);
    S.seenTimer = setTimeout(postSeen, Math.max(0, Math.min(SEEN_MS, S.seenFirst + SEEN_MAX_MS - now)));
  }
  function flushSeen() { if (S.seenTimer) { clearTimeout(S.seenTimer); postSeen(); } }
  function postSeen() {
    clearTimeout(S.seenTimer); S.seenTimer = null;
    if (!S.on || !S.cur || !v2() || !visible()) return;
    const sid = S.cur.id, seq = S.lastSeq;
    if (!seq || seq <= Math.max(S.seenPosted, Number(S.cur.seen_seq) || 0)) return;
    S.seenPosted = seq;
    const mark = function (s, v) { if (s && (Number(s.seen_seq) || 0) < v) s.seen_seq = v; };
    mark(S.cur, seq);
    const i = idxSess(sid);
    if (i >= 0) { S.sessions[i] = Object.assign({}, S.sessions[i]); mark(S.sessions[i], seq); if (typeof S.sessions[i].last_seq !== 'number' || S.sessions[i].last_seq < seq) S.sessions[i].last_seq = seq; }
    api(sessUrl(sid, '/seen'), 'POST', withActing({ seq: seq })).then(function (d) {
      const s = d && d.session;
      if (!s || typeof s.seen_seq !== 'number') return;
      const j = idxSess(sid);
      if (j >= 0) mark(S.sessions[j], s.seen_seq);
      if (S.cur && S.cur.id === sid) mark(S.cur, s.seen_seq);
    }).catch(noop);
  }

  /* ── 그리기 / rendering ── */
  function renderAll() {
    if (!S.on) return;
    renderSide(); renderHead(); paintTranscript(); paintViewer(); syncComposer(); renderEnv(); paintSlash(); paintFsBar();
    paintTodo(); paintImgs();   // 6차 / phase 6
  }

  function renderSide() {
    if (!R.side) return;
    R.side.innerHTML = '<div class="ai365-ag-stop"><span class="lg">' + IC.agentic + '</span>'
      + '<span class="nm hide-on-collapse" data-i18n-skip>Agentic</span><span class="sp hide-on-collapse"></span>'
      + '<button type="button" class="icon-btn hide-on-collapse" data-ag="collapse" title="' + E(T('사이드바 접기')) + '" aria-label="' + E(T('사이드바 접기')) + '">' + IC.sidebar + '</button></div>'
      + '<div class="ai365-ag-sbody">'
      + '<button type="button" class="nav-item new-chat ai365-ag-snew" data-ag="new" title="' + E(T('새 세션')) + '"><span class="nav-icon-circle">' + IC.plus + '</span><span class="hide-on-collapse">' + E(T('새 세션')) + '</span></button>'
      + '<label class="ai365-ag-ssearch hide-on-collapse">' + IC.search + '<input type="search" data-ag="search" placeholder="' + E(T('세션 검색')) + '" aria-label="' + E(T('세션 검색')) + '" value="' + E(S.search) + '" autocomplete="off" data-i18n-skip></label>'
      + '<div class="ai365-ag-slist" role="list"></div></div>';
    R.slist = R.side.querySelector('.ai365-ag-slist');
    renderSideList();
  }

  function renderSideList() {
    if (!R.slist) return;
    if (S.listLoading && !S.sessions.length) { R.slist.innerHTML = '<div class="ai365-ag-snone hide-on-collapse">' + E(T('불러오는 중…')) + '</div>'; return; }
    if (S.listErr && !S.sessions.length) { R.slist.innerHTML = '<div class="ai365-ag-snone hide-on-collapse" data-i18n-skip>' + E(errT(S.listErr)) + '</div>'; return; }
    const q = S.search.trim().toLowerCase();
    const list = S.sessions.filter(function (s) { return !q || String(s.title || '').toLowerCase().indexOf(q) >= 0 || String(s.folder || '').toLowerCase().indexOf(q) >= 0; });
    if (!list.length) { R.slist.innerHTML = '<div class="ai365-ag-snone hide-on-collapse">' + E(T(S.sessions.length ? '검색 결과가 없습니다' : '세션이 없습니다')) + '</div>'; return; }
    const groups = [], by = {};
    list.forEach(function (s) {   // 작업 폴더별 묶음, 묶음 순서 = 가장 최근 활동 순 / grouped by working folder, groups ordered by latest activity
      // 내 컴퓨터 폴더(이름만)는 서버 폴더와 따로 묶는다 / browser folders (names only) group apart from server folders
      const br = isBrowser(s), k = (br ? 'b|' : '') + folderKey(s.folder);
      if (!by[k]) { by[k] = { folder: s.folder, browser: br, items: [] }; groups.push(by[k]); }
      by[k].items.push(s);
    });
    R.slist.innerHTML = groups.map(function (g) {
      return '<div class="ai365-ag-sgrp" role="group"' + (g.browser ? ' data-kind="browser"' : '') + '><div class="ai365-ag-sgh hide-on-collapse" title="' + E(g.folder) + '">' + IC.folder
        + '<span data-i18n-skip>' + E(g.browser ? g.folder : (baseName(g.folder) || g.folder)) + '</span>'
        + (g.browser ? '<span class="tag" data-i18n-skip>' + E(T('내 컴퓨터')) + '</span>' : '') + '</div>' + g.items.map(sessHtml).join('') + '</div>';
    }).join('');
  }

  function sessHtml(s) {
    const on = !!(S.cur && S.cur.id === s.id), st = s.status || 'idle', title = titleOf(s);
    // 미확인 = 실행 중이 아니고 last_seq > seen_seq(열려 있는 세션은 보고 있으니 빼고, 실행 · 오류 점이 먼저)
    // Unseen = not running and last_seq > seen_seq (never the open session; the running and error dots win)
    const unseen = !on && typeof s.last_seq === 'number' && typeof s.seen_seq === 'number' && s.last_seq > s.seen_seq;
    const dot = SESS_STATE[st] ? st : (unseen ? 'unseen' : '');
    const dotTip = dot ? ' title="' + E(T(dot === 'unseen' ? '새 활동' : SESS_STATE[dot])) + '"' : '';
    return '<button type="button" class="ai365-ag-sess' + (on ? ' on' : '') + '" data-id="' + E(s.id) + '" role="listitem" title="' + E(title) + '"' + (on ? ' aria-current="true"' : '') + '>'
      + '<span class="av" aria-hidden="true" data-i18n-skip>' + E(initial(title)) + (dot ? '<i class="dot ' + dot + '"></i>' : '') + '</span>'
      + '<span class="dot ' + dot + ' hide-on-collapse"' + dotTip + '></span>'
      + '<span class="tt hide-on-collapse" data-i18n-skip>' + E(title) + '</span>'
      + '<span class="tm hide-on-collapse" data-i18n-skip>' + E(ago(s.updated)) + '</span></button>';
  }

  function renderHead() {
    if (!R.hl) return;
    const cur = S.cur, viewer = !!S.viewer;
    R.hl.innerHTML = '<button type="button" class="ai365-ag-nav tip" data-ag="back" data-tip="' + E(T('이전 세션')) + '" aria-label="' + E(T('이전 세션')) + '"' + (canHist(-1) ? '' : ' disabled') + '>' + IC.left + '</button>'
      + '<button type="button" class="ai365-ag-nav tip" data-ag="fwd" data-tip="' + E(T('다음 세션')) + '" aria-label="' + E(T('다음 세션')) + '"' + (canHist(1) ? '' : ' disabled') + '>' + IC.right + '</button>'
      + (cur ? '<button type="button" class="ai365-ag-title" data-ag="title" aria-haspopup="menu" aria-expanded="' + (S.menu ? 'true' : 'false') + '" aria-label="' + E(T('세션 메뉴')) + '" title="' + E(cur.folder || '') + '">'
        + '<span class="t" data-i18n-skip>' + E(titleOf(cur)) + '</span>' + IC.chev + '</button>' : '');
    // 5차(계약 5 F): [배포]는 깃발 features.agents 가 있고 세션이 열려 있을 때만, 실행 중 · 불러오는 중엔 비활성(syncComposer 가 맞춘다)
    // Phase 5 (contract 5 F): [Deploy] only with features.agents and an open session; disabled while running or loading (syncComposer keeps it in step)
    R.hr.innerHTML = (cur && feat('agents') && !S.sessErr ? '<button type="button" class="ai365-ag-btn ai365-ag-hdep" data-ag="deploy" title="' + E(T('이 폴더를 에이전트로 배포합니다')) + '"'
        + (isBusy() || S.sessLoading ? ' disabled' : '') + '>' + IC.deploy + '<span>' + E(T('배포')) + '</span></button>' : '')
      + hb('transcript', IC.transcript, '트랜스크립트', !viewer)
      + (isBrowser(cur) ? '' : hb('terminal', IC.terminal, '터미널', false))   // 내 컴퓨터 폴더엔 명령이 없다 / no commands for browser folders
      + (v2() ? hb('outputs', IC.outputs, '산출물', false) : '')   // 2차: 산출물(설계 1절 순서) / phase 2: outputs, in the design's order
      + hb('files', IC.files, '파일', viewer)
      + hb('panel', IC.panel, S.env ? '패널 접기' : '패널 펴기', S.env);
    paintMenu();
  }
  function hb(name, icon, label, on) {
    return '<button type="button" class="ai365-ag-hb tip' + (on ? ' on' : '') + '" data-ag-view="' + name + '" data-tip="' + E(T(label)) + '" aria-label="' + E(T(label)) + '"'
      + (name === 'panel' ? ' aria-pressed="' + (on ? 'true' : 'false') + '"' : '') + '>' + icon + '</button>';
  }
  function paintMenu() {
    if (!R.head) return;
    let m = R.head.querySelector('.ai365-ag-menu');
    const btn = R.hl && R.hl.querySelector('[data-ag="title"]');
    if (!S.menu || !S.cur || !btn) { if (m) m.remove(); if (btn) btn.setAttribute('aria-expanded', 'false'); return; }
    if (!m) { m = document.createElement('div'); m.className = 'ai365-ag-menu'; m.setAttribute('role', 'menu'); R.head.appendChild(m); m.addEventListener('click', onHeadClick); }
    m.style.left = Math.max(8, btn.offsetLeft) + 'px';
    m.innerHTML = menuItem('rename', IC.edit, '이름 바꾸기') + menuItem('folder', IC.folder, '폴더 보기')
      // 폴더 고르기(2026-10-19): 추가 폴더 대화 상자. 내 컴퓨터 폴더 세션은 그 대신 '폴더 다시 연결…'(계약 F4)
      // Folder picking: the extra folders dialog; a browser-folder session gets 'Reconnect folder…' instead (contract F4)
      + (isBrowser() ? (fsAvail() ? menuItem('fsrelink', IC.laptop, '폴더 다시 연결…') : '') : (S.picker ? menuItem('folders', IC.plus, '추가 폴더…') : ''))
      + (v2() ? menuItem('notify', IC.bell, S.cur.notify ? '완료 알림 끄기' : '완료 알림 켜기') : '')   // 2차: 완료 알림 / phase 2: completion notices
      + '<div class="sep"></div>' + menuItem('delete', IC.trash, '삭제', 'danger');
    btn.setAttribute('aria-expanded', 'true');
  }
  function menuItem(act, icon, label, cls) {
    return '<button type="button" class="ai365-ag-mi' + (cls ? ' ' + cls : '') + '" role="menuitem" data-ag-menu="' + act + '">' + icon + '<span>' + E(T(label)) + '</span></button>';
  }
  function setMenu(on) { S.menu = !!on; paintMenu(); }

  function paintTranscript() {
    if (!R.tx) return;
    R.status = null;
    if (!S.cur) {
      if (S.listLoading || S.fsMaking) R.tx.innerHTML = '<div class="ai365-ag-hint">' + E(T('불러오는 중…')) + '</div>';
      else if (S.listErr) R.tx.innerHTML = stateHtml(T('세션 목록을 불러오지 못했습니다'), errT(S.listErr), 'retry', '다시 시도', true);
      else if (fsAvail() || S.remote) R.tx.innerHTML = emptyFsHtml();   // 내 컴퓨터 폴더 + 서버 폴더(계약 F2, 원격은 내 컴퓨터만) / my-computer and server folders (contract F2; remote: my computer only)
      else R.tx.innerHTML = stateHtml(T('작업 폴더를 골라 새 세션을 시작하세요'), T('에이전트가 작업 폴더 안에서 파일을 읽고 고치고 명령을 실행합니다.'), 'newc', '새 세션', false);
      return;
    }
    if (S.sessLoading) { R.tx.innerHTML = '<div class="ai365-ag-hint">' + E(T('불러오는 중…')) + '</div>'; return; }
    if (S.sessErr) { R.tx.innerHTML = stateHtml(T('세션을 불러오지 못했습니다'), errT(S.sessErr), '', '', true); return; }
    S.retryAt = retryTarget();   // 4차 C: [다시 시도]를 달 항목 / phase 4 C: the item that carries [Retry]
    // 4차 A4: 흘러나오는 답은 항목 뒤 · 대기 말풍선 앞(다시 그려도 남는다) / phase 4 A4: the live answer after the items, before the pending bubbles (kept across a repaint)
    R.tx.innerHTML = (S.items.length || S.live ? S.items.map(itemHtml).join('') : '<div class="ai365-ag-hint">' + E(T('아직 대화가 없습니다. 아래 입력창에 맡길 작업을 적어 보세요.')) + '</div>')
      + liveHtml() + pendHtml() + '<div class="ai365-ag-status" role="status" aria-live="polite" hidden></div>';
    R.status = R.tx.querySelector('.ai365-ag-status');
    paintStatus();
  }
  function stateHtml(title, text, act, label, bad) {
    return '<div class="ai365-ag-empty' + (bad ? ' bad' : '') + '"><div class="ic">' + (bad ? IC.alert : IC.agentic) + '</div><h2>' + E(title) + '</h2>'
      + (text ? '<p' + (bad ? ' data-i18n-skip' : '') + '>' + E(text) + '</p>' : '')
      + (act ? '<button type="button" class="ai365-ag-btn' + (bad ? '' : ' pri') + '" data-ag="' + act + '">' + (bad ? '' : IC.plus) + E(T(label)) + '</button>' : '') + '</div>';
  }
  // 세션이 없을 때(브라우저가 폴더 열기를 지원하면): [내 컴퓨터 폴더 열기](선택 창 → 설정 기본값으로 생성) + [서버 폴더로 새 세션](종전
  // 대화 상자, 원격 클라이언트는 없음). 원격인데 폴더를 열 수 없으면 버튼 없이 안내만
  // No sessions yet, on a browser that can open folders: [Open a folder on my computer] (picker → created with the default settings)
  // plus [New session on a server folder] (the existing dialog; not for remote clients). Remote without folder access: the note only
  function emptyFsHtml() {
    const ok = fsAvail();
    return '<div class="ai365-ag-empty"><div class="ic">' + IC.agentic + '</div><h2>' + E(T('작업 폴더를 골라 새 세션을 시작하세요')) + '</h2>'
      + '<p>' + E(T(ok ? '브라우저로 내 컴퓨터의 폴더를 고릅니다. 에이전트가 그 폴더 안의 파일을 읽고 고칩니다(명령 실행 없음).' : (S.fsOk ? FS_OFF : FS_NO))) + '</p>'
      + (ok || !S.remote ? '<div class="acts">'
        + (ok ? '<button type="button" class="ai365-ag-btn pri" data-ag="fsopen"' + (S.fsBusy ? ' disabled' : '') + '>' + IC.laptop + E(T('내 컴퓨터 폴더 열기')) + '</button>' : '')
        + (S.remote ? '' : '<button type="button" class="ai365-ag-btn" data-ag="newc">' + IC.plus + E(T('서버 폴더로 새 세션')) + '</button>') + '</div>' : '')
      + '</div>';
  }
  // 보내는 중인 글 + 끼워 넣기로 보내 아직 user 이벤트가 안 온 글(흐린 말풍선) / the text being sent plus steered texts not yet echoed (faded bubbles)
  function pendHtml() {
    return S.steer.map(function (t) {
      return '<div class="ai365-ag-msg pend steer" data-i18n-skip><span class="tg">' + E(T('전달 대기')) + '</span>' + E(t) + '</div>';
    }).join('') + (S.pend ? '<div class="ai365-ag-msg pend" data-i18n-skip>' + E(S.pend)
      + (S.pendN ? '<span class="ai365-ag-ptag">' + IC.image + E(fmtT('그림 {n}장', { n: S.pendN })) + '</span>' : '') + '</div>' : '');   // 6차 L2 / phase 6 L2
  }
  function paintPend() {
    if (!R.tx) return;
    R.tx.querySelectorAll('.ai365-ag-msg.pend').forEach(function (el) { el.remove(); });
    if ((S.pend || S.steer.length) && R.status) R.status.insertAdjacentHTML('beforebegin', pendHtml());
  }
  // 새 항목은 흘러나오는 답(4차) · 대기 말풍선보다 앞에: 화면 순서 = seq 순서 / new items go before the live answer (phase 4) and the pending bubbles, so screen order = seq order
  function appendItem(it) {
    if (!R.tx || !R.status) return;
    const hint = R.tx.querySelector('.ai365-ag-hint');
    if (hint) hint.remove();
    const at = R.tx.querySelector('[data-ag-live]') || R.tx.querySelector('.ai365-ag-msg.pend');
    (at || R.status).insertAdjacentHTML('beforebegin', itemHtml(it));
  }
  function repaintTool(id) {
    const el = R.tx && R.tx.querySelector('.ai365-ag-tool[data-call="' + cssq(id) + '"]');
    if (el && S.calls[id]) el.outerHTML = toolHtml(id);
  }
  function repaintAppr(aid) {
    const el = R.tx && R.tx.querySelector('.ai365-ag-approval[data-aid="' + cssq(aid) + '"]');
    if (el && S.approvals[aid]) el.outerHTML = apprHtml(aid);
  }
  // 결과가 없는 호출(자식 포함)만 상태를 제자리에서 바꾼다(펼친 본문 · 스크롤을 지킨다, 적대 검토 L7)
  // Only calls without a result (children included) get their state updated in place, keeping open bodies and scroll (review L7)
  function repaintPendingTools() {
    const rows = {};
    Object.keys(S.calls).forEach(function (id) {
      const c = S.calls[id];
      if (c.result) return;
      if (cardTool(c.call.tool) && !c.task) rows[id] = true; else refreshToolState(id);   // 6차: 시험 카드도 / phase 6: test cards too
      if (c.call.tool === 'bash') refreshTermState(id);
      if (c.task && S.linkT[c.task]) rows[S.linkT[c.task]] = true;
    });
    Object.keys(rows).forEach(repaintTaskRow);
  }
  function refreshToolState(id) {
    const c = S.calls[id], el = c && R.tx && R.tx.querySelector('.ai365-ag-tool[data-call="' + cssq(id) + '"]');
    if (!el) return;
    const st = toolState(c);
    if (el.getAttribute('data-state') === st) return;
    el.setAttribute('data-state', st);
    const dot = el.querySelector(':scope > .ai365-ag-trow > .st');
    if (dot) { dot.className = 'st ' + st; dot.title = T(TOOL_STATE[st]); }
    const note = el.querySelector(':scope > .ai365-ag-tbody > [data-ag-stnote]');
    if (note) note.textContent = T(TOOL_STATE[st]);
  }
  function refreshTermState(id) {
    const c = S.calls[id], el = c && R.env && R.env.querySelector('[data-ag-term="' + cssq(id) + '"]');
    if (!el) return;
    const st = toolState(c), dot = el.querySelector('.ai365-ag-tih > .st'), note = el.querySelector('[data-ag-stnote]');
    if (dot) dot.className = 'st ' + st;
    if (note) note.textContent = T(TOOL_STATE[st]);
  }
  // 계획 버튼 · Changes 버튼의 사용 가능 여부만 / only whether the plan buttons and the Changes buttons are usable
  function syncPlanBtns() {
    const el = S.lastPlanSeq ? bySeq('ai365-ag-msg.agent.plan', S.lastPlanSeq) : null, b = el && el.querySelector('[data-ag="plan-run"]');
    if (b) b.disabled = isBusy() || S.sending;
  }
  function syncChangesBtns() {
    const sec = R.env && R.env.querySelector('[data-sec="changes"]');
    if (!sec) return;
    const busy = isBusy(), d = S.changes && S.changes.data, files = d && Array.isArray(d.files) ? d.files : [], tip = busy ? T('실행 중에는 쓸 수 없습니다') : '';
    const cp = sec.querySelector('[data-ag="checkpoint"]'), cm = sec.querySelector('[data-ag="commit"]');
    if (cp) { cp.disabled = busy || S.cpBusy; cp.title = tip; }
    if (cm) { cm.disabled = busy || !files.length; cm.title = tip; }
  }
  function bySeq(cls, seq) { return R.tx ? R.tx.querySelector('.' + cls + '[data-seq="' + cssq(seq) + '"]') : null; }
  // 사용자 말풍선, 또는 다시 시도로 연 턴의 구분 줄(4차) / a user bubble, or the divider of a turn opened by retry (phase 4)
  function repaintUser(seq) { const it = S.userIt[seq], el = bySeq('ai365-ag-msg.user', seq) || bySeq('ai365-ag-mark.retry', seq); if (it && el) el.outerHTML = itemHtml(it); }
  function repaintPlan(seq) { const it = S.planIt[seq], el = bySeq('ai365-ag-msg.agent.plan', seq); if (it && el) el.outerHTML = itemHtml(it); }
  function repaintSeqItem(cls, seq) {   // 훅 줄 · 압축 칩(본문이나 task 카드 안) / a hook line or compact chip (body or inside a task card)
    const el = bySeq(cls, seq), it = findSeqItem(seq);
    if (el && it) el.outerHTML = it.task && !S.orph[it.task] ? subItemHtml(it) : itemHtml(it);
  }
  function findSeqItem(seq) {
    let hit = null;
    S.items.forEach(function (x) { if (x.ev && x.ev.seq === seq) hit = x; });
    if (!hit) Object.keys(S.sub).forEach(function (t) { S.sub[t].items.forEach(function (x) { if (x.ev && x.ev.seq === seq) hit = x; }); });
    return hit;
  }
  // 서브에이전트 자식 하나를 부모 카드에 붙인다(펼쳐 있을 때만 DOM) + 부모 줄 갱신 / append one subagent child to its parent card (DOM only while open) and refresh the parent row
  function appendSub(parent, it) {
    const el = R.tx && R.tx.querySelector('.ai365-ag-tool[data-call="' + cssq(parent) + '"]');
    if (!el) return;
    const box = S.open[parent] && el.querySelector(':scope > .ai365-ag-tbody > .ai365-ag-sub');
    if (box) {
      const empty = box.querySelector(':scope > .ai365-ag-note');
      if (empty) empty.remove();
      box.insertAdjacentHTML('beforeend', subItemHtml(it));
    }
    repaintTaskRow(parent);
  }
  function repaintTaskRow(cid) {
    const el = R.tx && R.tx.querySelector('.ai365-ag-tool[data-call="' + cssq(cid) + '"]'), c = S.calls[cid];
    if (!el || !c || !cardTool(c.call.tool) || c.task) return;
    const row = el.querySelector(':scope > .ai365-ag-trow'), st = taskState(cid), tid = S.linkC[cid];
    if (row) row.outerHTML = taskRowHtml(cid, st);
    el.setAttribute('data-state', st);
    if (tid) el.setAttribute('data-tid', tid); else el.removeAttribute('data-tid');   // 처음 묶인 카드도 / a card linked just now too
  }

  /* ── 다시 시도(4차 C, features.retry) / retry (phase 4 C, features.retry) ──
     마지막 턴(턴을 여는 마지막 user 이벤트 뒤, 서버 retry_target 과 같은 규칙)이 답 없이 끝났을 때 그 턴의 retryable 오류 줄, 없으면 retryable
     중단 구분선 하나에만 [다시 시도]([data-ag="retry"])를 단다. 스티어링 · 전달되지 않은 글 · 내장 명령(command 만 있고 expanded 없음)은 턴을
     열지 않는다(실패한 턴 뒤 /model 을 쳐도 버튼이 남는다). 세션이 실행 · 승인 대기 중이 아닐 때만 보이고, 누르면 바로 비활성 → POST …/retry.
     서버가 422(다시 시도할 것이 없음)로 답한 자리는 걷는다. 줄은 다시 그리지 않고 버튼 노드만 넣고 뺀다(role="alert" 를 또 읽히지 않게).
     [Retry] ([data-ag="retry"]) sits on one item of the last turn (after the last turn-opening user event, the server's retry_target
     rule) when that turn ended without an answer: its retryable error line, else its retryable stop marker. Steers, undelivered texts and
     built-in commands (command without expanded) open no turn, so /model after a failed turn keeps the button. It shows only while the
     session is neither running nor waiting, disables at once on a click and posts …/retry; a spot the server answers with 422 (nothing
     to retry) loses it. The line is never redrawn: only the button node goes in or out (so role="alert" is not read again). */
  function opensTurn(p) { return !(p.steer || p.dropped || (p.command && !p.expanded)); }
  // 서버 turn_answered 와 같다: 요약이 있거나, 맨 위 마지막 답(명령 답 아님) 뒤에 맨 위 도구 호출이 없으면 답이 났다
  // The server's turn_answered: answered when a summary exists, or no top-level tool call follows the last top-level answer (not a command reply)
  function turnAnswered(seq) {
    const after = S.events.filter(function (ev) { return ev.seq > seq; });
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
    if (!feat('retry') || !S.cur || !S.lastTurnSeq || isBusy() || S.sessLoading || S.sessErr || turnAnswered(S.lastTurnSeq)) return 0;
    let err = 0, mark = 0;
    S.items.forEach(function (it) {
      const ev = it.ev, p = (ev && ev.payload) || {};
      if (!ev || ev.seq <= S.lastTurnSeq || p.retryable !== true || S.retryGone[ev.seq]) return;
      if (it.k === 'err') err = ev.seq; else if (it.k === 'mark') mark = ev.seq;
    });
    return err || mark;
  }
  function markerEl(seq) { return R.tx ? R.tx.querySelector('.ai365-ag-err[data-seq="' + cssq(seq) + '"], .ai365-ag-mark[data-seq="' + cssq(seq) + '"]') : null; }
  // 그 줄의 [다시 시도] 노드만 맞춘다: 달 자리면 넣거나 disabled 만 고치고, 아니면 뺀다 / fix only that line's [Retry] node: insert it
  // (or just update disabled) where it belongs, remove it elsewhere
  function placeRetry(seq) {
    const el = markerEl(seq);
    if (!el) return;
    const old = el.querySelector(':scope > [data-ag="retry"]');
    if (seq !== S.retryAt) { if (old) old.remove(); return; }
    if (old) { old.disabled = S.retrying; return; }
    const tail = el.classList.contains('ai365-ag-mark') ? el.querySelector(':scope > .ln:last-child') : null;
    if (tail) tail.insertAdjacentHTML('beforebegin', retryBtnHtml(seq)); else el.insertAdjacentHTML('beforeend', retryBtnHtml(seq));
  }
  // 상태 · 새 항목이 바뀔 때 [다시 시도] 자리를 맞춘다 / move [Retry] on status and item changes
  function syncRetry() {
    if (!R.tx) return;
    const want = retryTarget(), had = S.retryAt;
    if (want === had) return;
    S.retryAt = want;
    if (had) placeRetry(had);
    if (want) placeRetry(want);
  }
  function retryBtnHtml(seq) {
    if (!seq || seq !== S.retryAt) return '';
    return '<button type="button" class="ai365-ag-btn sm" data-ag="retry" aria-label="' + E(T('마지막 요청 다시 시도')) + '"' + (S.retrying ? ' disabled' : '') + '>'
      + IC.retry + '<span>' + E(T('다시 시도')) + '</span></button>';
  }
  function retryTurn(btn) {
    if (!S.cur || S.retrying || isBusy() || !feat('retry')) return;
    const sid = S.cur.id, at = S.retryAt;
    S.retrying = true;
    if (btn) btn.disabled = true;   // 누르면 바로 비활성 / disabled at once
    api(sessUrl(sid, '/retry'), 'POST', withActing()).then(function (d) {
      if (!S.cur || S.cur.id !== sid) return;
      S.retrying = false;
      if (d && d.session) upsert(d.session);
      if (at && at === S.retryAt) placeRetry(at);   // 아직 쉬는 중이면 다시 누를 수 있게 / still idle: clickable again
      kick();
    }).catch(function (err) {
      if (S.cur && S.cur.id === sid) {
        S.retrying = false;
        if (err.status === 422 && at) S.retryGone[at] = true;   // 서버: 다시 시도할 요청이 없다 / the server: nothing to retry
        const had = S.retryAt;
        syncRetry();
        if (had && had === S.retryAt) placeRetry(had);   // 같은 자리면 버튼만 다시 켠다 / same spot: re-enable the button
        // 비활성 동안 떨어진 초점은 그 버튼으로(키보드로 다시 누를 수 있게) / a focus lost while disabled returns to the button (keyboard users can press again)
        const nb = R.tx && R.tx.querySelector('[data-ag="retry"]');
        if (nb && (!document.activeElement || document.activeElement === document.body)) { try { nb.focus(); } catch (e) { /* 무시 / ignore */ } }
      }
      say(err.message);
    });
  }

  function itemHtml(it) {
    const p = (it.ev && it.ev.payload) || {};
    switch (it.k) {
      case 'user': return userHtml(it.ev, p);
      case 'agent':
        if (p.plan) return planHtml(it.ev, p);
        // 6차 마무리: 서버가 모델 대신 낸 글(답 없이 멈춤 · git 끔 알림 git_off)은 EN 에서 번역(ansT). 턴 끝 검사가 되돌린 중간 답(bounced)도
        // 여느 답처럼 그린다(뒤에 확인 줄 · 이어지는 답이 온다) / phase 6 wrap-up: the server's stand-in texts (an answer-less stop, the git-off
        // notice) are translated on the English screen (ansT); an interim answer bounced by the turn-end check (bounced) draws like any answer
        // (the check line and the rest of the turn follow it)
        return '<div class="ai365-ag-msg agent' + (p.command ? ' cmd' : '') + '" data-seq="' + E(it.ev.seq) + '" data-i18n-skip>' + md(ansT(p.text)) + '</div>';
      case 'tool': return toolHtml(it.id);
      case 'appr': return apprHtml(it.id);
      case 'sum': return sumHtml(p);
      // 오류 줄 · 중단 구분선(data-seq = [다시 시도]를 옮겨 다는 자리, 4차 C) / the error line and the stop marker (data-seq lets [Retry] move, phase 4 C)
      // 6차 마무리: 오류 글은 아는 서버 글(srvT)만 EN 으로 / phase 6 wrap-up: only known server text in the message turns English (srvT)
      case 'err': return '<div class="ai365-ag-err" role="alert" data-seq="' + E(it.ev.seq) + '">' + IC.alert + '<span class="tx" data-i18n-skip>' + E(p.message ? srvT(p.message) : T('오류')) + '</span>'
        + retryBtnHtml(it.ev.seq) + '</div>';
      // note 는 서버의 고정 문구면 사전으로, 숫자 · 이름이 낀 서버 글은 SRV_PAT 로 번역한다(모르는 note 는 그대로) / a note that is one of the
      // server's fixed phrases goes through the dictionary, server text with numbers or names through SRV_PAT (unknown notes stay)
      case 'mark': return '<div class="ai365-ag-mark ' + E(p.state || '') + '" data-seq="' + E(it.ev.seq) + '"><span class="ln"></span><span>' + E(T(p.state === 'error' ? '오류로 멈췄습니다' : '실행을 중단했습니다'))
        + (p.note ? ' · </span><span data-i18n-skip>' + E(noteT(p.note)) : '') + '</span>' + retryBtnHtml(it.ev.seq) + '<span class="ln"></span></div>';
      case 'stext': case 'hook': return subItemHtml(it);   // 부모 카드가 없는 서브에이전트 자식 · 본문의 훅 / a parentless subagent child, or a hook in the body
      case 'compact': return compactHtml(it.ev, p);
      case 'cpmark': return '<div class="ai365-ag-mark checkpoint" data-seq="' + E(it.ev.seq) + '"><span class="ln"></span>' + IC.restore + '<span>' + E(T('체크포인트로 되돌렸습니다'))
        + (p.label ? ' · </span><span data-i18n-skip>' + E(p.label) : '') + '</span><span class="ln"></span></div>';
      case 'notify': return notifyHtml(p);
      case 'ask': return askCardHtml(it.id);                                      // 6차 D / phase 6 D
      case 'check': return feat('checks') ? checkHtml(it.ev, p) : '';             // 6차 C / phase 6 C
      default: return '';
    }
  }
  // 사용자 말풍선: 끼워 넣기 태그 · 전달되지 않은 글(dropped) · 슬래시 명령(이름 강조, expanded 는 title) · 체크포인트 ⟲(서버에 살아 있는 것만,
  // 실행 중엔 CSS 로 숨김) / A user bubble: the steer tag, an undelivered text (dropped), a slash command (name highlighted, expanded in the
  // title), the checkpoint restore button (only for checkpoints alive on the server; hidden by CSS while running)
  function userHtml(ev, p) {
    const cp = cpShown(S.cps[ev.seq]) ? S.cps[ev.seq] : null, text = String(p.text || '');
    // 4차 C: 다시 시도로 연 턴(retry_of)은 같은 글을 또 보이지 않고 작은 구분 줄 '다시 시도'(글은 title). 그 턴의 체크포인트 ⟲ 도
    // 평소 말풍선과 같은 조건으로 단다 / phase 4 C: a turn opened by retry (retry_of) shows a small 'Retry' divider instead of the same
    // text again (the text sits in the title), with that turn's checkpoint restore button on the same terms as a normal bubble
    if (p.retry_of !== undefined && p.retry_of !== null) {
      return '<div class="ai365-ag-mark retry' + (cp ? ' has-cp' : '') + '" data-seq="' + E(ev.seq) + '" data-retry-of="' + E(p.retry_of) + '" title="' + E(text) + '" data-i18n-skip><span class="ln"></span>'
        + IC.retry + '<span>' + E(T('다시 시도')) + '</span>'
        + (cp ? '<button type="button" class="ai365-ag-rst" data-ag-restore="' + E(cp.id) + '" title="' + E(T('이 시점으로 되돌리기')) + '" aria-label="' + E(T('이 시점으로 되돌리기')) + '">' + IC.restore + '</button>' : '')
        + '<span class="ln"></span></div>';
    }
    let body = E(text);
    if (p.command || p.skill) {
      const raw = /^\s*\//.test(text) ? text : '/' + (p.command || p.skill) + (text ? ' ' + text : '');
      const m = /^(\s*\/\S+)([\s\S]*)$/.exec(raw);
      body = m ? '<span class="cn">' + E(m[1]) + '</span>' + E(m[2]) : E(raw);
    }
    const tip = p.expanded ? ' title="' + E(p.expanded) + '"' : '';
    return '<div class="ai365-ag-msg user' + (p.steer ? ' steer' : '') + (p.dropped ? ' dropped' : '') + (p.command || p.skill ? ' cmd' : '') + (cp ? ' has-cp' : '') + '" data-seq="' + E(ev.seq) + '" data-i18n-skip' + tip + '>'
      + (p.dropped ? '<span class="tg">' + E(T('전달되지 않음')) + '</span>' : (p.steer ? '<span class="tg">' + E(T('끼워 넣음')) + '</span>' : '')) + body
      + (feat('attach_images') ? thumbsHtml(p.images, 'user') : '')   // 6차 L2: 보낸 그림(서버 썸네일) / phase 6 L2: the images sent (server thumbnails)
      + (cp ? '<button type="button" class="ai365-ag-rst" data-ag-restore="' + E(cp.id) + '" title="' + E(T('이 시점으로 되돌리기')) + '" aria-label="' + E(T('이 시점으로 되돌리기')) + '">' + IC.restore + '</button>' : '')
      + '</div>';
  }
  // 플랜 모드의 최종 답: [계획대로 실행] · [플랜 모드 유지]는 가장 최근 계획이고 뒤에 글이 없고 닫지 않았을 때만
  // The plan-mode answer: [Run the plan] and [Stay in plan mode] only on the latest plan with nothing after it, until dismissed
  function planHtml(ev, p) {
    const seq = ev.seq, live = seq === S.lastPlanSeq && seq > S.lastUserSeq && !S.planDone[seq], off = isBusy() || S.sending ? ' disabled' : '';
    // 머리표 = '플랜 모드'(본문에는 모델이 쓴 '계획' 제목이 따로 있다) / the header says 'Plan mode' (the model writes its own '계획' heading in the body)
    return '<div class="ai365-ag-msg agent plan" data-seq="' + E(seq) + '"><div class="ph">' + IC.plan + '<span>' + E(T('플랜 모드')) + '</span></div>'
      + '<div class="pb" data-i18n-skip>' + md(ansT(p.text)) + '</div>'
      + (live ? '<div class="pa"><button type="button" class="ai365-ag-btn pri" data-ag="plan-run" data-seq="' + E(seq) + '"' + off + '>' + E(T('계획대로 실행')) + '</button>'
        + '<button type="button" class="ai365-ag-btn" data-ag="plan-stay" data-seq="' + E(seq) + '">' + E(T('플랜 모드 유지')) + '</button></div>' : '')
      + '</div>';
  }
  function fmtChars(n) {
    n = Number(n);
    if (!isFinite(n) || n < 0) return '?';
    if (isEn()) return n >= 1000 ? (Math.round(n / 100) / 10) + 'k' : String(Math.round(n));
    return n >= 10000 ? (Math.round(n / 1000) / 10) + '만' : String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  // 압축 칩("컨텍스트 압축 · 12.3만 → 2.1만 자" + 범위), 누르면 요약 글 / the compact chip ("Context compacted · 123k → 21k chars" and the scope); a click shows the summary
  function compactHtml(ev, p) {
    const open = !!S.compOpen[ev.seq], scope = p.scope === 'turn' ? 'turn' : 'history';
    return '<div class="ai365-ag-compact' + (open ? ' open' : '') + '" data-seq="' + E(ev.seq) + '" data-scope="' + scope + '"' + (p.task_id ? ' data-task="' + E(p.task_id) + '"' : '') + '>'
      + '<button type="button" class="ai365-ag-cphd" data-ag-compact="' + E(ev.seq) + '" aria-expanded="' + (open ? 'true' : 'false') + '"><span class="ic">' + IC.compact + '</span>'
      + '<span class="tx">' + E(T('컨텍스트 압축')) + ' · <span data-i18n-skip>' + E(fmtChars(p.chars_before) + ' → ' + fmtChars(p.chars_after) + (isEn() ? ' chars' : ' 자')) + '</span></span>'
      + '<span class="sc">' + E(T(scope === 'turn' ? '이번 작업' : '대화 기록')) + '</span></button>'
      + (open ? '<div class="ai365-ag-cbody" data-i18n-skip>' + md(p.text || '') + '</div>' : '') + '</div>';
  }
  function notifyHtml(p) {
    const ok = p.ok !== false;
    const tail = ok ? [p.backend, (Array.isArray(p.to) ? p.to.join(', ') : '')].filter(Boolean).join(' · ') : String(p.error || '');
    return '<div class="ai365-ag-notify' + (ok ? '' : ' bad') + '" role="status">' + (ok ? IC.bell : IC.alert) + '<span>' + E(T(ok ? '완료 알림을 보냈습니다' : '완료 알림을 보내지 못했습니다'))
      + (tail ? '<span data-i18n-skip>' + E((ok ? ' · ' : ': ') + tail) + '</span>' : '') + '</span></div>';
  }
  // 훅 줄: 이벤트 · 명령 · exit · 결정, 누르면 출력 / a hook line: event, command, exit code and decision; a click shows the output
  function hookHtml(ev, p) {
    const seq = ev.seq, open = !!S.hookOpen[seq], dec = p.decision || '';
    const exit = p.exit_code !== undefined && p.exit_code !== null ? '<span class="ex ' + (Number(p.exit_code) === 0 ? 'ok' : 'bad') + '" data-i18n-skip>exit ' + E(p.exit_code) + '</span>' : '';
    let body = '';
    if (open) {
      body = '<div class="ai365-ag-hbody">'
        + (p.reason ? '<div class="ai365-ag-note"><b>' + E(T('이유')) + '</b> · <span data-i18n-skip>' + E(p.reason) + '</span></div>' : '')
        + '<pre class="ai365-ag-out" data-i18n-skip><span class="pr">$ ' + E(p.command || '') + '</span>' + (p.output ? '\n' + E(p.output) : '') + '</pre>'
        + (!p.output ? '<div class="ai365-ag-note">' + E(T('출력 없음')) + '</div>' : '') + '</div>';
    }
    return '<div class="ai365-ag-hook' + (open ? ' open' : '') + '" data-seq="' + E(seq) + '" data-hook-event="' + E(p.event || '') + '" data-decision="' + E(dec) + '"' + (ev.payload && ev.payload.task_id ? ' data-task="' + E(ev.payload.task_id) + '"' : '') + '>'
      + '<button type="button" class="ai365-ag-hrow" data-ag-hook="' + E(seq) + '" aria-expanded="' + (open ? 'true' : 'false') + '"'
      + ' title="' + E([p.source ? srcLabel(p.source) : '', p.matcher ? 'matcher: ' + p.matcher : ''].filter(Boolean).join(' · ')) + '"><span class="ic">' + IC.hook + '</span>'
      + '<span class="ev">' + E(isEn() ? 'Hook' : '훅') + ' · ' + E(T(HOOK_EVENT[p.event] || String(p.event || ''))) + '</span>'
      + '<code class="cm" data-i18n-skip title="' + E(p.command || '') + '">' + E(p.command || '') + '</code>' + exit
      + (dec === 'block' ? '<span class="ex block">' + E(T('차단함')) + '</span>' : '')
      + (p.timed_out ? '<span class="ex to">' + E(T('시간 초과')) + '</span>' : '')
      + (p.duration_ms !== undefined && p.duration_ms !== null ? '<span class="du" data-i18n-skip>' + E(fmtDur(p.duration_ms)) + '</span>' : '')
      + '<span class="cv">' + IC.chevR + '</span></button>' + body + '</div>';
  }
  // 서브에이전트 카드 안의 자식(또는 부모 없는 자식) / a child inside a subagent card (or a parentless one)
  function subItemHtml(it) {
    if (it.k === 'tool') return toolHtml(it.id);
    if (it.k === 'hook') return hookHtml(it.ev, it.ev.payload || {});
    if (it.k === 'compact') return compactHtml(it.ev, it.ev.payload || {});
    // 시험 카드 안의 '시험 i/n · 이름' 줄도 서버 글이다(ansT) / the 'test i/n · name' lines inside a test card are server text too (ansT)
    if (it.k === 'stext') return '<div class="ai365-ag-stext" data-seq="' + E(it.ev.seq) + '" data-task="' + E(it.task || '') + '" data-i18n-skip>' + md(ansT((it.ev.payload || {}).text)) + '</div>';
    if (it.k === 'check') return feat('checks') ? checkHtml(it.ev, it.ev.payload || {}) : '';   // 6차 C: 서브에이전트 · 시험 안 / phase 6 C: inside a subagent or test
    return '';
  }

  /* ── 6차(2026-12-27, 계약 6 · 덧붙임): 끝내기 전 확인 · 질문 카드 · 모델 · 썸네일 · 할 일 · 시험 / phase 6: checks, questions, model, thumbnails, to-dos, tests ──
     서버가 보낸 글(질문 · 선택지 · 답 · 근거 · 파일 이름 · 할 일)은 모두 E() 로 이스케이프한다. 그림은 IMG_MIME 의 형식과 base64 글자만 data: 주소로
     그리고 그 밖(SVG 포함)은 그리지 않는다. 질문 카드 · 확인 줄 · 할 일 목록 · 썸네일 · 모델 글은 AI Agent 화면도 같은 함수를 쓴다.
     Server text (questions, options, answers, evidence, file names, to-dos) is always escaped with E(). Images become data: URLs only
     for the IMG_MIME types with base64 characters; anything else (SVG included) is not drawn. The question card, the check line, the
     to-do list, thumbnails and the model wording are the same functions in the AI Agent view. */
  function wordOf(p) { return p[isEn() ? 1 : 0]; }
  // 끝내기 전 확인 한 줄: '끝내기 전 확인: <이름별 문구>' · n번째 · detail(툴팁에 전체) / the check line: 'Before finishing: <the phrase>', attempt n, detail (whole in the tooltip)
  function checkLineHtml(p, seq, attr) {
    const name = String(p.name || ''), done = p.resolved !== false, pair = CHECK_TEXT[name] || CHECK_OTHER;
    const n = Math.trunc(Number(p.attempt)), detail = String(p.detail || '');
    return '<div class="ai365-ag-check" ' + (attr || 'data-ag-check') + '="' + E(name) + '" data-resolved="' + (done ? 'true' : 'false') + '"'
      + (seq !== undefined && seq !== null ? ' data-seq="' + E(seq) + '"' : '') + (detail ? ' title="' + E(detail) + '"' : '') + ' role="note">'
      + '<span class="ic">' + (done ? IC.loop : IC.alert) + '</span>'
      + '<span class="tx">' + E(T('끝내기 전 확인')) + ': ' + E(T(pair[done ? 0 : 1])) + '</span>'
      + (isFinite(n) && n > 1 ? '<span class="n">' + E(fmtT('{n}번째', { n: n })) + '</span>' : '')
      + (detail ? '<span class="dt" data-i18n-skip>' + E(detail) + '</span>' : '') + '</div>';
  }
  function checkHtml(ev, p) { return checkLineHtml(p, ev && ev.seq); }

  // 질문: 답했나 · 닫혔나 · 보여 줄 답 / a question: answered, closed, the answer to show
  function qDone(q) { return !!(q && ((q.answer && typeof q.answer === 'object') || q.closed)); }
  function qOptions(q) {
    return (Array.isArray(q.options) ? q.options : []).filter(function (o) { return o && typeof o === 'object'; })
      .map(function (o) { return { label: String(o.label || ''), description: String(o.description || '') }; });
  }
  function qAnswerLabel(q) {
    const a = q.answer && typeof q.answer === 'object' ? q.answer : null;
    if (!a) return '';
    if (a.label) return String(a.label);
    const o = qOptions(q)[Number(a.choice)];
    return a.choice !== null && a.choice !== undefined && o ? o.label : String(a.text || '');
  }
  function qPending(q) { return !!q && !qDone(q); }
  /* 질문 카드(공용). q = 합친 question payload, st = { busy: '' | 'c<번호>' | 't', err, draft }, attr = 'data-ag-question' | 'data-aa-question'.
     안쪽 단추 · 칸의 속성(data-q-opt · data-q-in · data-q-send)은 두 화면이 같은 이름으로 듣는다. 늘 펼쳐 보이고, 답하면 고른 것을 표시한 채 잠근다.
     The shared question card; q = the merged question payload, st = { busy: '' | 'c<index>' | 't', err, draft }, attr = 'data-ag-question'
     | 'data-aa-question'. Both views listen for the inner attributes (data-q-opt, data-q-in, data-q-send). Always open; once answered
     the choice stays marked and everything locks. */
  function questionHtml(q, st, attr) {
    q = q || {}; st = st || {};
    const qid = String(q.question_id || ''), key = qid.replace(/[^A-Za-z0-9_-]/g, '') || 'q', opts = qOptions(q), a = q.answer && typeof q.answer === 'object' ? q.answer : null;
    const closed = !a && (q.closed === 'stopped' || q.closed === 'timeout' || !!q.closed), done = !!a, locked = done || closed || !!st.busy;
    const chosen = a && a.choice !== null && a.choice !== undefined ? Number(a.choice) : (st.busy && st.busy.charAt(0) === 'c' ? Number(st.busy.slice(1)) : -1);
    const spin = '<span class="ai365-ag-spin sm" aria-hidden="true"></span>';
    let h = '<div class="ai365-ag-qcard' + (done ? ' done' : (closed ? ' closed' : '')) + '" ' + attr + '="' + E(qid) + '" data-state="' + (done ? 'answered' : (closed ? 'closed' : (st.busy ? 'sending' : 'pending'))) + '"'
      + ' role="group" aria-labelledby="ai365Qt' + E(key) + '"' + (st.busy ? ' aria-busy="true"' : '') + '>'
      + '<div class="hd"><span class="ic">' + IC.ask + '</span><span>' + E(T('에이전트가 묻습니다')) + '</span>'
      + (done && q.answered_at ? '<span class="at" data-i18n-skip>' + E(hm(q.answered_at)) + '</span>' : '') + '</div>'
      + '<div class="qt" id="ai365Qt' + E(key) + '" data-i18n-skip>' + E(q.question || '') + '</div>';
    if (opts.length) {
      h += '<div class="opts" role="group" aria-label="' + E(T('선택지')) + '">' + opts.map(function (o, i) {
        const on = i === chosen;
        return '<button type="button" class="ai365-ag-qopt' + (on ? ' on' : '') + '" data-q-opt="' + i + '" aria-pressed="' + (on ? 'true' : 'false') + '"' + (locked ? ' disabled' : '') + '>'
          + '<span class="tx"><span class="l" data-i18n-skip>' + E(o.label) + '</span>' + (o.description ? '<span class="d" data-i18n-skip>' + E(o.description) + '</span>' : '') + '</span>'
          + (st.busy === 'c' + i ? spin : '<span class="ck">' + IC.check + '</span>') + '</button>';
      }).join('') + '</div>';
    }
    if (!done && !closed && q.allow_text !== false) {
      const draft = String(st.draft || '');
      h += '<div class="ai365-ag-qtext"><input class="ai365-ag-in" data-q-in maxlength="300" value="' + E(draft) + '" placeholder="' + E(T('직접 입력')) + '" aria-label="' + E(T('직접 입력')) + '" autocomplete="off" data-i18n-skip'
        + (st.busy ? ' disabled' : '') + '>'
        + '<button type="button" class="ai365-ag-btn pri" data-q-send' + (st.busy || !draft.trim() ? ' disabled' : '') + '>' + (st.busy === 't' ? spin : '') + E(T('보내기')) + '</button></div>';
    }
    if (done) h += '<div class="res">' + IC.check + '<span>' + E(T('답한 내용')) + ':</span><span class="v" data-i18n-skip>' + E(qAnswerLabel(q)) + '</span></div>';
    else if (closed) h += '<div class="res">' + IC.x + '<span>' + E(T(q.closed === 'timeout' ? '답이 없어 닫힌 질문입니다' : '중단되어 닫힌 질문입니다')) + '</span></div>';
    if (st.err) h += '<div class="err" role="alert" data-i18n-skip>' + E(errT(st.err)) + '</div>';
    return h + '</div>';
  }
  // 깃발(ask)이 없으면 그리지 않는다(옛 서버는 질문을 보내지 않는다) / nothing without the flag (older servers never send questions)
  function askCardHtml(qid) {
    const q = S.questions[qid];
    if (!q || !feat('ask')) return '<div class="ai365-ag-qcard" data-ag-question="' + E(qid) + '" hidden></div>';
    return questionHtml(q, { busy: S.asking[qid] || '', err: S.qErr[qid] || '', draft: S.qDraft[qid] || '' }, 'data-ag-question');
  }
  // 그 ask_user 호출의 질문(있으면) / the question of that ask_user call (when any)
  function questionOfCall(cid) {
    let hit = null;
    Object.keys(S.questions).forEach(function (k) { if (String(S.questions[k].call_id || '') === String(cid)) hit = S.questions[k]; });
    return hit;
  }
  function pendingQuestion() {
    if (!feat('ask')) return false;
    return Object.keys(S.questions).some(function (k) { return qPending(S.questions[k]); });
  }
  // 6차 마무리: 직접 입력을 받는 질문(allow_text, 없으면 받는다 = 서버 기본값)이 기다리는 중인가(세션이 waiting 일 때만)
  // Phase 6 wrap-up: does a question taking free text wait (allow_text, absent = allowed as on the server; only while waiting)
  function textQuestion() {
    if (!feat('ask') || !S.cur || S.cur.status !== 'waiting') return false;
    return Object.keys(S.questions).some(function (k) { const q = S.questions[k]; return qPending(q) && q.allow_text !== false; });
  }

  // 모델(덧붙임 2 의 3): summary 의 models · fallback → 보일 이름들 · 툴팁 / the model (addendum 2 item 3): summary models and fallback → labels and a tooltip
  function modelLabel(id) {
    const all = (S.models || []).concat(FALLBACK_MODELS), m = all.filter(function (x) { return x && x.id === id; })[0];
    return m && m.label ? String(m.label) : String(id || '');
  }
  function modelInfo(models, fallback) {
    const list = (Array.isArray(models) ? models : []).filter(function (m) { return m && typeof m === 'object' && (m.id || m.label); });
    if (!list.length) return null;
    const en = isEn();
    const labels = list.map(function (m) { return String(m.label || modelLabel(m.id)); });
    const tip = list.map(function (m, i) {
      const n = Math.trunc(Number(m.rounds));
      return labels[i] + (isFinite(n) && n > 0 ? ' ' + (en ? n + (n === 1 ? ' round' : ' rounds') : n + '라운드') : '');
    }).join(' · ');
    // 보일 글은 쉼표로(요약 칩의 '·' 구분과 섞이지 않게), 툴팁은 라운드 수와 함께 / the visible text uses commas (not mixing with the
    // summary chip's '·' separators); the tooltip carries the round counts
    return { labels: labels, text: labels.join(', '), tip: tip, fallback: fallback === true };
  }

  // 썸네일(덧붙임 2 의 5 · 6): 형식이 맞는 것만 data: 주소로(4개까지) / thumbnails (addendum 2 items 5 and 6): only valid types become data: URLs (4 at most)
  function imgSrc(mime, b64) {
    const m = String(mime || '').trim().toLowerCase(), b = typeof b64 === 'string' ? b64 : '';
    if (!IMG_MIME[m] || !b || b.length > IMG_B64_MAX || !B64_RE.test(b)) return '';
    return 'data:' + m + ';base64,' + b;
  }
  // list = [{mime, b64 | thumb_b64, label | name}], kind = 'tool'(도구 카드, 이름 아래 글) | 'user'(말풍선)
  // list = [{mime, b64 | thumb_b64, label | name}]; kind = 'tool' (a tool card, captions below) | 'user' (a bubble)
  function thumbsHtml(list, kind, attr) {
    const ok = (Array.isArray(list) ? list : []).filter(function (x) { return x && typeof x === 'object'; }).map(function (x) {
      return { src: imgSrc(x.mime, typeof x.b64 === 'string' ? x.b64 : x.thumb_b64), label: String(x.label || x.name || '') };
    }).filter(function (x) { return !!x.src; }).slice(0, IMG_MAX);
    if (!ok.length) return '';
    if (kind === 'user') {
      return '<div class="ai365-ag-uimgs" ' + (attr || 'data-ag-uimgs') + ' role="group" aria-label="' + E(T('보낸 그림')) + '">' + ok.map(function (x) {
        return '<img src="' + E(x.src) + '" alt="' + E(x.label) + '" title="' + E(x.label) + '" loading="lazy" decoding="async">';
      }).join('') + '</div>';
    }
    return '<div class="ai365-ag-thumbs" ' + (attr || 'data-ag-thumbs') + '>' + ok.map(function (x) {
      return '<figure class="ai365-ag-thumb"><img src="' + E(x.src) + '" alt="' + E(x.label) + '" loading="lazy" decoding="async">'
        + (x.label ? '<figcaption data-i18n-skip title="' + E(x.label) + '">' + E(x.label) + '</figcaption>' : '') + '</figure>';
    }).join('') + '</div>';
  }
  // 쪽 수 글: '3쪽' / '3 pages' / a page count: '3쪽' / '3 pages'
  function pagesText(n) { return isEn() ? n + (n === 1 ? ' page' : ' pages') : n + '쪽'; }
  // view_file · ref_view: '그림으로 봄 · 2쪽'(쪽이 없으면 그림 파일) / '그림으로 봄 · 2쪽' (an image file has no pages)
  function viewSummary(r) {
    const pages = r && r.viewed && Array.isArray(r.viewed.pages) ? r.viewed.pages.length : 0;
    if (isEn()) return pages ? 'Viewed as images · ' + pagesText(pages) : 'Viewed as an image';
    return '그림으로 봄' + (pages ? ' · ' + pagesText(pages) : '');
  }
  // save_pdf: 'PDF 로 저장 · 3쪽'(pages 가 숫자일 때만, 아니면 서버 요약) / save_pdf: 'Saved as PDF · 3 pages' (only with a numeric pages, else the server summary)
  function pdfSummary(r) {
    const n = Math.trunc(Number(r && r.pages));
    if (!isFinite(n) || n <= 0) return '';
    return (isEn() ? 'Saved as PDF' : 'PDF 로 저장') + ' · ' + pagesText(n) + (Number(r.bytes) > 0 ? ' · ' + fmtSize(r.bytes) : '');
  }

  // 할 일(덧붙임 2 의 4): 항목 정리 · 수 · 목록 그리기(공용) / to-dos (addendum 2 item 4): normalise, count, draw the list (shared)
  function todoItems(list) {
    return (Array.isArray(list) ? list : []).filter(function (x) { return x && typeof x === 'object'; }).slice(0, 50)
      .map(function (x) { return { text: String(x.text || ''), status: TODO_ST[x.status] ? x.status : 'pending' }; });
  }
  function todoCount(items) {
    const done = items.filter(function (x) { return x.status === 'done'; }).length;
    const cur = items.filter(function (x) { return x.status === 'in_progress'; })[0];
    return { done: done, total: items.length, cur: cur ? cur.text : '', all: items.length > 0 && done === items.length };
  }
  function todoListHtml(items, id) {
    return '<ol class="ai365-ag-todol"' + (id ? ' id="' + E(id) + '"' : '') + '>' + items.map(function (x) {
      return '<li data-st="' + E(x.status) + '"' + (x.status === 'in_progress' ? ' aria-current="step"' : '') + '><span class="bx" aria-hidden="true">' + (x.status === 'done' ? IC.check : '') + '</span>'
        + '<span class="tx" data-i18n-skip>' + E(x.text) + '</span></li>';
    }).join('') + '</ol>';
  }
  // todo_write 카드의 한 줄(라벨이 이미 '할 일 …' 이라 수만) / the todo_write card's line (the label already says to-dos, so just the count)
  function todoSummary(items) { const n = todoCount(todoItems(items)); return n.total ? fmtT('{done} / {total} 끝남', { done: n.done, total: n.total }) : ''; }

  // 시험(덧붙임 2 의 7): 시험 하나가 통과 = 실패 · 알 수 없음 없이 통과가 있다 / tests (addendum 2 item 7): a test passes with passes and no failure or unknown
  function testList(tests) {
    return (Array.isArray(tests) ? tests : []).filter(function (x) { return x && typeof x === 'object'; }).map(function (x) {
      const num = function (v) { const n = Math.trunc(Number(v)); return isFinite(n) && n > 0 ? n : 0; };
      return { name: String(x.name || ''), passed: num(x.passed), failed: num(x.failed), unknown: num(x.unknown), seconds: Number(x.seconds),
        model: String(x.model || ''), needed: String(x.needed_question || ''), files: (Array.isArray(x.files) ? x.files : []).map(String).filter(Boolean).slice(0, 20),
        items: (Array.isArray(x.items) ? x.items : []).filter(function (y) { return y && typeof y === 'object'; })
          .map(function (y) { return { expect: String(y.expect || ''), verdict: y.verdict === 'pass' || y.verdict === 'fail' ? y.verdict : 'unknown', evidence: String(y.evidence || '') }; }) };
    });
  }
  function testPassed(x) { return x.failed === 0 && x.unknown === 0 && x.passed > 0; }
  // '시험 3개 중 2개 통과' 또는 실패가 있으면 '시험 3개 중 1개 실패' → [글, 'ok' | 'bad' | 'part'] / → [text, 'ok' | 'bad' | 'part']
  function testSummary(tests) {
    const list = testList(tests), n = list.length;
    if (!n) return null;
    const failed = list.filter(function (x) { return x.failed > 0; }).length, passed = list.filter(testPassed).length;
    if (failed) return [fmtT('시험 {n}개 중 {k}개 실패', { n: n, k: failed }), 'bad'];
    return [fmtT('시험 {n}개 중 {k}개 통과', { n: n, k: passed }), passed === n ? 'ok' : 'part'];
  }
  const VERDICT = { pass: ['통과', 'Pass'], fail: ['실패', 'Fail'], unknown: ['알 수 없음', 'Unknown'] };
  // 채점 표: 시험 · 확인 항목 · 결과 · 근거(시험 이름 칸은 항목 수만큼 세로로 합친다), 물어야 했던 것 · 만든 파일은 그 시험 아래 한 줄
  // The score table: test, check, result, evidence (the test name cell spans its items); a would-have-asked line and the files made under each test
  function testTableHtml(tests) {
    const list = testList(tests);
    if (!list.length) return '';
    const en = isEn();
    let h = '<table class="ai365-ag-ttbl" data-ag-ttbl><caption>' + E(T('채점')) + '</caption>'
      + '<colgroup><col style="width:22%"><col style="width:34%"><col style="width:12%"><col style="width:32%"></colgroup>'
      + '<thead><tr><th scope="col">' + E(T('시험')) + '</th><th scope="col">' + E(T('확인 항목')) + '</th><th scope="col">' + E(T('결과')) + '</th><th scope="col">' + E(T('근거')) + '</th></tr></thead><tbody>';
    list.forEach(function (x) {
      const rows = x.items.length ? x.items : [null], span = rows.length;
      const meta = [x.passed + (en ? ' passed' : '개 통과') + (x.failed ? ' · ' + x.failed + (en ? ' failed' : '개 실패') : '') + (x.unknown ? ' · ' + x.unknown + (en ? ' unknown' : '개 알 수 없음') : ''),
        isFinite(x.seconds) && x.seconds > 0 ? fmtDur(x.seconds * 1000) : '', x.model ? modelLabel(x.model) : ''].filter(Boolean).join(' · ');
      rows.forEach(function (y, i) {
        h += '<tr data-ag-tst="' + E(x.name) + '">'
          + (i === 0 ? '<th scope="row" class="t-name" rowspan="' + span + '"><span data-i18n-skip>' + E(x.name) + '</span><span class="t-meta" data-i18n-skip>' + E(meta) + '</span></th>' : '')
          + (y ? '<td data-i18n-skip>' + E(y.expect) + '</td><td><span class="ai365-ag-vd ' + y.verdict + '" data-verdict="' + y.verdict + '">' + E(wordOf(VERDICT[y.verdict])) + '</span></td><td data-i18n-skip>' + E(y.evidence) + '</td>'
            : '<td colspan="3">' + E(T('확인 항목이 없습니다')) + '</td>') + '</tr>';
      });
      if (x.needed) h += '<tr class="t-note"><td colspan="4">' + E(T('물어야 했던 것')) + ': <span data-i18n-skip>' + E(x.needed) + '</span></td></tr>';
      if (x.files.length) {
        h += '<tr class="t-note"><td colspan="4">' + E(T('만든 파일')) + ': ' + x.files.map(function (f) {
          return '<button type="button" class="ai365-ag-tfile" data-ag-tfile="' + E(f) + '" data-i18n-skip>' + E(f) + '</button>';
        }).join(', ') + '</td></tr>';
      }
    });
    return h + '</tbody></table>';
  }

  // 마크다운: adapter 의 ai365MnMd 가 있으면 그것, 없으면 최소 렌더러 / markdown: the adapter's ai365MnMd when present, else a minimal renderer
  function md(text) {
    if (typeof ai365MnMd === 'function') { try { return ai365MnMd(text); } catch (e) { /* 아래 최소 렌더러로 / fall through to the minimal one */ } }
    const out = [];
    let code = null;
    const inline = function (s) { return E(s).replace(/`([^`\n]+)`/g, '<code class="ai365-md-c">$1</code>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>'); };
    String(text || '').split('\n').forEach(function (line) {
      if (/^\s*```/.test(line)) {
        if (code === null) code = []; else { out.push('<pre class="ai365-md-pre"><code>' + E(code.join('\n')) + '</code></pre>'); code = null; }
        return;
      }
      if (code !== null) { code.push(line); return; }
      if (!line.trim()) return;
      const li = /^\s*[-*]\s+(.*)$/.exec(line);
      out.push(li ? '<p>• ' + inline(li[1]) + '</p>' : '<p>' + inline(line.trim()) + '</p>');
    });
    if (code !== null) out.push('<pre class="ai365-md-pre"><code>' + E(code.join('\n')) + '</code></pre>');
    return out.join('');
  }

  function toolName(id) { const c = S.calls[id]; return c ? (c.call.tool || (c.result && c.result.tool) || '') : ''; }
  function pendingApprovalFor(callId) {
    return Object.keys(S.approvals).some(function (k) { const a = S.approvals[k]; return a.call_id === callId && (a.decision || 'pending') === 'pending'; });
  }
  function toolState(c) {
    if (c.result) return c.result.ok === false ? 'fail' : 'ok';
    if (pendingApprovalFor(c.call.call_id)) return 'wait';
    return isBusy() ? 'run' : 'stop';
  }
  function argsSummary(args) {
    args = args || {};
    if (args.command) return '$ ' + args.command;
    if (args.path && args.pattern) return args.pattern + '   ' + args.path;
    if (args.path) return String(args.path);
    if (args.pattern) return String(args.pattern);
    if (args.query) return String(args.query);
    if (args.url) return String(args.url);
    if (args.task_id) return String(args.task_id);
    if (args.name) return String(args.name);   // skill / the skill tool
    if (Array.isArray(args.hooks)) {   // 폴더 훅 신뢰 승인 / the folder-hook trust approval
      return args.hooks.map(function (h) { return T(HOOK_EVENT[h && h.event] || String((h && h.event) || '')) + ' · ' + String((h && h.command) || ''); }).join('\n');
    }
    try { const s = JSON.stringify(args); return s === '{}' ? '' : s.slice(0, 300); } catch (e) { return ''; }
  }

  function diffStat(u) {
    if (!u) return null;
    const lines = String(u).replace(/\r\n/g, '\n').split('\n'), hasHunk = lines.some(function (l) { return l.indexOf('@@') === 0; });
    let a = 0, d = 0, hunk = !hasHunk;
    lines.forEach(function (l) {
      if (l.indexOf('@@') === 0) { hunk = true; return; }
      if (!hunk) return;
      if (!hasHunk && (l.indexOf('+++') === 0 || l.indexOf('---') === 0)) return;
      if (l[0] === '+') a += 1; else if (l[0] === '-') d += 1;
    });
    return (a || d) ? { a: a, d: d } : null;
  }
  // unified diff → 줄마다 색 · 줄 번호(추가 · 문맥 = 새 번호, 삭제 = 옛 번호) / per-line colours and numbers (added and context = new, deleted = old)
  function diffHtml(u) {
    const lines = String(u).replace(/\r\n/g, '\n').split('\n');
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    const hasHunk = lines.some(function (l) { return l.indexOf('@@') === 0; });
    let hunk = !hasHunk, on = 0, nn = 0;
    return '<div class="ai365-ag-diff" data-i18n-skip><div class="in">' + lines.map(function (l) {
      let c = '', num = '';
      const m = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(l);
      if (l.indexOf('@@') === 0) { hunk = true; c = 'k'; if (m) { on = +m[1]; nn = +m[2]; } }
      else if (!hunk) c = 'h';
      else if (!hasHunk && (l.indexOf('+++') === 0 || l.indexOf('---') === 0)) c = 'h';
      else if (l[0] === '+') { c = 'a'; num = nn ? nn++ : ''; }
      else if (l[0] === '-') { c = 'd'; num = on ? on++ : ''; }
      else if (l[0] === '\\') c = 'h';
      else { num = nn ? nn : ''; if (nn) nn += 1; if (on) on += 1; }
      return '<div class="l' + (c ? ' ' + c : '') + '"><i>' + E(num) + '</i><span>' + (E(l) || ' ') + '</span></div>';
    }).join('') + '</div></div>';
  }

  function toolHtml(id) {
    const c = S.calls[id];
    if (!c) return '';
    const call = c.call || {};
    if (cardTool(call.tool) && !c.task) return taskHtml(id);   // 서브에이전트 · 6차 시험 카드 / a subagent card or a phase-6 test card
    const r = c.result, st = toolState(c), open = !!S.open[id];
    // 6차 D: 질문 카드가 ask_user 호출을 대신한다. 질문이 없고 결과가 실패면(잘못된 인자 등) 보통 카드로 보인다(자리는 숨긴 채 둔다)
    // Phase 6 D: the question card stands in for the ask_user call; with no question and a failed result (bad arguments, say) the
    // ordinary card shows (the spot stays as a hidden placeholder until then)
    if (call.tool === 'ask_user' && feat('ask') && !c.task && (questionOfCall(id) || !r || r.ok !== false)) {
      return '<div class="ai365-ag-tool" data-call="' + E(id) + '" data-state="' + st + '" data-tool="ask_user" hidden></div>';
    }
    const grp = call.group || GROUP_OF[call.tool] || '';
    const ds = r && r.diff && r.diff.unified ? diffStat(r.diff.unified) : null;
    const sm = toolSummary(c);
    // 6차 L: view_file · ref_view 의 썸네일은 줄 아래(접혀도 보인다) / phase 6 L: view_file and ref_view thumbnails under the row (visible when folded)
    const thumbs = r && r.ok !== false && feat('view') && (call.tool === 'view_file' || call.tool === 'ref_view') ? thumbsHtml(r.images, 'tool') : '';
    return '<div class="ai365-ag-tool' + (open ? ' open' : '') + '" data-call="' + E(id) + '" data-state="' + st + '" data-tool="' + E(call.tool || '') + '"'
      + (c.task ? ' data-task="' + E(c.task) + '"' : '') + '>'
      + '<button type="button" class="ai365-ag-trow" data-ag-tool="' + E(id) + '" aria-expanded="' + (open ? 'true' : 'false') + '">'
      + '<span class="ic">' + (GROUP_ICON[grp] || IC.tool) + '</span>'
      + '<span class="lb" data-i18n-skip>' + E(call.label || call.tool || '') + '</span>'
      + '<span class="sm" data-i18n-skip>' + E(sm) + '</span>'
      + (ds ? '<span class="ds" data-i18n-skip><b class="a">+' + ds.a + '</b> <b class="d">-' + ds.d + '</b></span>' : '')
      + '<span class="st ' + st + '" title="' + E(T(TOOL_STATE[st])) + '"></span>'
      + (r && r.duration_ms !== undefined && r.duration_ms !== null ? '<span class="du" data-i18n-skip>' + E(fmtDur(r.duration_ms)) + '</span>' : '')
      + '<span class="cv">' + IC.chevR + '</span></button>'
      + thumbs
      + (open ? '<div class="ai365-ag-tbody">' + toolBody(c, st) + '</div>' : '')
      + '</div>';
  }
  // 6차: 새 도구의 한 줄 요약은 화면이 만든다(두 언어), 그 밖은 서버의 summary / phase 6: the new tools' one-line summaries are made here
  // (both languages); everything else shows the server's summary
  function toolSummary(c) {
    const call = c.call || {}, r = c.result, tool = call.tool;
    if (tool === 'todo_write' && feat('todo')) { const s = todoSummary((call.args || {}).items); if (s) return s; }
    if (!r) return '';
    if (r.ok !== false) {
      if ((tool === 'view_file' || tool === 'ref_view') && feat('view')) return viewSummary(r);
      if (tool === 'save_pdf' && feat('pdf')) { const s = pdfSummary(r); if (s) return s; }
    }
    // 6차 마무리: 실패 결과의 요약이 아는 서버 글(거절 · 질문하지 못함 …)이면 EN 으로 / phase 6 wrap-up: a failed result's summary that is
    // known server text (refusals, could not ask …) turns English
    return r.ok === false ? srvT(r.summary) : (r.summary || '');
  }
  // 결과의 task_id: 1차 = 백그라운드 명령 작업, 2차 = 서브에이전트 안의 호출(카드의 c.task 와 같다). 서브에이전트 안의 백그라운드 명령은
  // 서버가 제 작업 id 를 bg_task_id 로 옮긴다 → bg_task_id 먼저, 아니면 task_id 가 카드의 서브에이전트와 다를 때만 백그라운드
  // A result's task_id means a background command (phase 1) or a call inside a subagent (phase 2, equal to the card's c.task); inside a
  // subagent the server moves a background command's own id to bg_task_id → bg_task_id first, else task_id only when it differs
  function bgTask(c) {
    const r = c.result;
    if (!r) return '';
    if (r.bg_task_id) return String(r.bg_task_id);
    return r.task_id && String(r.task_id) !== String(c.task || '') ? String(r.task_id) : '';
  }
  // 6차 마무리: 실패 결과의 detail 이 아는 서버 글이면 EN 으로(srvT), 출력 · 파일 내용은 그대로 / phase 6 wrap-up: a failed result's detail
  // that is known server text turns English (srvT); output and file contents stay as they are
  function toolBody(c, st) {
    const call = c.call || {}, r = c.result, a = call.args || {}, bg = bgTask(c);
    let h = '';
    if (call.tool === 'bash') {
      const out = r ? (r.output || (r.ok === false ? srvT(r.detail) : '') || '') : '';
      h += '<pre class="ai365-ag-out" data-i18n-skip><span class="pr">$ ' + E(a.command || '') + '</span>' + (out ? '\n' + E(out) : '') + '</pre>';
      const meta = [];
      if (r && r.exit_code !== undefined && r.exit_code !== null) meta.push('<span class="ex ' + (r.exit_code === 0 ? 'ok' : 'bad') + '" data-i18n-skip>exit ' + E(r.exit_code) + '</span>');
      if (bg) meta.push('<span>' + E(T('백그라운드 작업')) + ' <code data-i18n-skip>' + E(bg) + '</code></span>');
      if (r && r.truncated) meta.push('<span>' + E(T('출력이 길어 가운데를 줄였습니다')) + '</span>');
      if (r && r.ok !== false && !out && !bg) meta.push('<span>' + E(T('출력 없음')) + '</span>');
      if (meta.length) h += '<div class="ai365-ag-meta">' + meta.join('') + '</div>';
    } else if (r && r.diff && r.diff.unified) {
      h += '<div class="ai365-ag-fp" data-i18n-skip>' + IC.file + E(r.diff.path || a.path || '') + '</div>' + diffHtml(r.diff.unified);
      if (r.ok === false && r.detail) h += '<pre class="ai365-ag-out bad" data-i18n-skip>' + E(srvT(r.detail)) + '</pre>';
    } else if (call.tool === 'todo_write' && feat('todo') && todoItems(a.items).length) {   // 6차 M: 그때의 목록 / phase 6 M: the list at that point
      h += todoListHtml(todoItems(a.items));
      if (r && r.ok === false && r.detail) h += '<pre class="ai365-ag-out bad" data-i18n-skip>' + E(srvT(r.detail)) + '</pre>';
    } else {
      const target = argsSummary(a);
      if (target) h += '<div class="ai365-ag-fp" data-i18n-skip>' + E(target) + '</div>';
      const raw = r ? (r.detail || r.output || '') : '', body = r && r.ok === false ? srvT(raw) : raw;
      if (body) h += '<pre class="ai365-ag-out' + (r.ok === false ? ' bad' : '') + '" data-i18n-skip>' + E(body) + '</pre>';
      if (r && r.truncated) h += '<div class="ai365-ag-note">' + E(T('내용이 길어 앞부분만 보여 줍니다')) + '</div>';
    }
    if (!r) h += '<div class="ai365-ag-note" data-ag-stnote>' + E(T(TOOL_STATE[st])) + '</div>';   // 상태가 바뀌면 제자리에서 / updated in place on a state change
    return h;
  }

  /* ── 서브에이전트(task) 카드 / subagent (task) cards ──
     접힌 줄 = 아이콘 · label · 프리셋 배지 · 결과 요약 · 자식 도구 수 · 상태 점 · 소요 시간, 펼치면 지시 내용 · 자식(.ai365-ag-sub) · 최종 글.
     The collapsed row: icon, label, preset badge, result summary, child tool count, state dot, duration; open: the prompt, the children (.ai365-ag-sub) and the final text. */
  function taskSub(cid) { const t = S.linkC[cid]; return t ? S.sub[t] : null; }
  function taskState(cid) {
    const c = S.calls[cid], sub = taskSub(cid);
    if (c.result) return c.result.ok === false ? 'fail' : 'ok';
    const waiting = sub && sub.items.some(function (it) { return it.k === 'tool' && S.calls[it.id] && !S.calls[it.id].result && pendingApprovalFor(it.id); });
    if (waiting) return 'wait';
    return isBusy() ? 'run' : 'stop';
  }
  function presetOf(cid) {
    const c = S.calls[cid], r = c.result, a = c.call.args || {}, cs = c.call.subagent || {};
    return String((r && r.subagent && r.subagent.preset) || cs.preset || a.preset || '');
  }
  // 6차 G: agent_test 카드 = 서브에이전트 카드와 같은 틀(접힌 진행) + 끝나면 채점 표. 깃발(agent_test)이 없으면 서브에이전트 카드 모양 그대로
  // Phase 6 G: the agent_test card = the subagent card's frame (folded progress) plus the score table once done; without the flag
  // (agent_test) it keeps the plain subagent look
  function isTest(c) { return !!(c && c.call && c.call.tool === 'agent_test' && feat('agent_test')); }
  function taskRowHtml(cid, st) {
    const c = S.calls[cid], call = c.call || {}, r = c.result, open = !!S.open[cid], sub = taskSub(cid), test = isTest(c);
    const n = sub ? sub.tools : ((r && r.subagent && r.subagent.steps) || 0), pr = test ? '' : presetOf(cid), en = isEn();
    const dur = r && r.subagent && r.subagent.duration_ms !== undefined && r.subagent.duration_ms !== null ? r.subagent.duration_ms : (r ? r.duration_ms : null);
    const ts = test && r && r.ok !== false ? testSummary(r.tests) : null;   // ['시험 3개 중 2개 통과', 'ok' | 'bad' | 'part']
    // 6차 마무리: agent_test 의 요약(시험 정의 없음 · 결과 요약 줄 …)과 실패 요약은 아는 서버 글이면 EN 으로 / phase 6 wrap-up: agent_test
    // summaries (no test definitions, the result line …) and failed summaries turn English when they are known server text
    const sm = r ? (call.tool === 'agent_test' || r.ok === false ? srvT(r.summary) : (r.summary || '')) : '';
    return '<button type="button" class="ai365-ag-trow" data-ag-tool="' + E(cid) + '" aria-expanded="' + (open ? 'true' : 'false') + '">'
      + '<span class="ic">' + (test ? IC.test : IC.agent) + '</span>'
      + '<span class="lb" data-i18n-skip>' + E(call.label || call.tool || '') + '</span>'
      + (pr ? '<span class="ai365-ag-pr ' + (/^(explorer|worker|reviewer)$/.test(pr) ? pr : '') + '" data-i18n-skip>' + E(pr) + '</span>' : '')
      + '<span class="sm' + (ts && ts[1] !== 'part' ? ' ' + ts[1] : '') + '" data-i18n-skip' + (ts ? ' data-ag-tsum' : '') + '>' + E(ts ? ts[0] : sm) + '</span>'
      + '<span class="tn" data-i18n-skip>' + E(en ? n + (n === 1 ? ' tool' : ' tools') : '도구 ' + n + '개') + '</span>'
      + '<span class="st ' + st + '" title="' + E(T(TOOL_STATE[st])) + '"></span>'
      + (dur !== undefined && dur !== null ? '<span class="du" data-i18n-skip>' + E(fmtDur(dur)) + '</span>' : '')
      + '<span class="cv">' + IC.chevR + '</span></button>';
  }
  function taskHtml(cid) {
    const c = S.calls[cid], r = c.result, a = c.call.args || {}, open = !!S.open[cid], st = taskState(cid), tid = S.linkC[cid] || '', sub = taskSub(cid);
    const test = isTest(c), table = test && r && r.ok !== false ? testTableHtml(r.tests) : '';
    let body = '';
    if (open) {
      const kids = sub ? sub.items.map(subItemHtml).join('') : '';
      body = '<div class="ai365-ag-tbody">'
        + (a.prompt ? '<div class="ai365-ag-tlb">' + E(T('지시 내용')) + '</div><pre class="ai365-ag-out ai365-ag-tprompt" data-i18n-skip>' + E(a.prompt) + '</pre>' : '')
        + '<div class="ai365-ag-sub" data-sub="' + E(cid) + '">' + (kids || (r ? '' : '<div class="ai365-ag-note">' + E(T('아직 도구를 쓰지 않았습니다')) + '</div>')) + '</div>'
        // 시험 카드는 채점 표가 결과다(표가 없을 때만 결과 글) / for a test card the score table is the result (the text only without a table)
        // 6차 마무리: agent_test 의 결과 글(tests.json 없음 · 깨짐 …)은 서버 글이라 EN 으로(srvT), 서브에이전트의 글은 그대로 / phase 6 wrap-up:
        // agent_test's result text (tests.json missing or broken …) is server text, so it turns English (srvT); a subagent's text stays
        + (r && !table ? '<div class="ai365-ag-tlb">' + E(T(test ? '시험 결과' : '서브에이전트 결과')) + '</div><div class="ai365-ag-tres' + (r.ok === false ? ' bad' : '') + '" data-i18n-skip>'
          + md(c.call.tool === 'agent_test' ? srvT(r.detail || r.summary) : (r.detail || r.summary || '')) + '</div>' : '')
        + '</div>';
    }
    return '<div class="ai365-ag-tool task' + (test ? ' atest' : '') + (open ? ' open' : '') + '" data-call="' + E(cid) + '" data-state="' + st + '" data-tool="' + E(c.call.tool || 'task') + '"' + (tid ? ' data-tid="' + E(tid) + '"' : '') + '>'
      + taskRowHtml(cid, st) + body + (table ? '<div class="ai365-ag-tests" data-ag-tests>' + table + '</div>' : '') + '</div>';
  }
  // 서랍 행 → 그 task 카드로 스크롤하고 펼친다 / a drawer row → scroll to its task card and open it
  function openTaskCard(tid) {
    const cid = S.linkT[tid];
    if (!cid || !R.tx) return;
    if (S.viewer) closeViewer();
    if (!S.open[cid]) { S.open[cid] = true; repaintTool(cid); }
    const el = R.tx.querySelector('.ai365-ag-tool[data-call="' + cssq(cid) + '"]');
    if (!el || !R.scroll) return;
    R.scroll.scrollTop += el.getBoundingClientRect().top - R.scroll.getBoundingClientRect().top - 16;
    el.classList.remove('ai365-ag-ring'); void el.offsetWidth; el.classList.add('ai365-ag-ring');
  }

  function apprHtml(aid) {
    const a = S.approvals[aid] || {}, dec = a.decision || 'pending', pend = dec === 'pending';
    const budget = a.reason === 'budget' || a.tool === 'continue', busyDec = S.deciding[aid] || '';
    const title = budget ? T('계속할까요?') : (a.label || a.tool || T('승인이 필요합니다'));
    // 6차 재검토: payload.note(git_config 의 까닭, 서버 글)가 있으면 사유 줄은 그 글(EN 은 괄호 앞 고정 부분만 번역), 없으면 사유 이름의 문구,
    // 모르는 이름은 '승인이 필요합니다' / phase 6 re-review: with payload.note (git_config's why, server text) the reason line shows it (English
    // translates only the fixed part before the parenthesis); otherwise the reason name's phrase; unknown names read 'Approval needed'
    const note = typeof a.note === 'string' && a.note.trim() ? a.note : '';
    let h = '<div class="ai365-ag-approval' + (pend ? '' : ' done') + '" data-aid="' + E(aid) + '" data-dec="' + E(dec) + '" data-reason="' + E(a.reason || '') + '">'
      + '<div class="hd"><span class="ic">' + (budget ? IC.clock : IC.shield) + '</span><b' + (budget ? '' : ' data-i18n-skip') + ' title="' + E(title) + '">' + E(title) + '</b></div>'
      + '<div class="rs"' + (note ? ' data-i18n-skip' : '') + '>' + E(note ? srvT(note) : T(own(REASON, a.reason) ? REASON[a.reason] : '승인이 필요합니다')) + '</div>';
    const sum = budget ? '' : argsSummary(a.args);
    if (sum) h += '<div class="ar" data-i18n-skip>' + E(sum) + '</div>';
    h += previewHtml(aid, a, pend);   // 4차 F / phase 4 F
    if (pend) {
      // 범위가 있으면 라벨 전체를 한 span 으로(버튼의 flex 간격이 괄호 사이에 끼지 않게), 명령 · 도구 이름만 고정폭 글꼴
      // With a scope the whole label is one span (so the button's flex gap stays out of the parentheses); only commands and tool names are monospace
      const b = function (d, label, cls, scope, code) {
        return '<button type="button" class="ai365-ag-btn' + (cls ? ' ' + cls : '') + '" data-ag-dec="' + d + '"' + (busyDec ? ' disabled' : '') + '>'
          + (busyDec === d ? '<span class="ai365-ag-spin sm"></span>' : '')
          + (scope ? '<span>' + E(T(label)) + ' (<span class="sc' + (code ? ' code' : '') + '" data-i18n-skip title="' + E(scope) + '">' + E(scope) + '</span>)</span>' : E(T(label)))
          + '</button>';
      };
      // '항상 허용'은 규칙이 실제로 건너뛸 수 있는 묻기 모드 승인에만 둔다(폴더 밖 · 차단 명령은 규칙이 있어도 늘 묻는다, 계약 C)
      // 'Always allow' only on ask-mode approvals, the only ones a rule can skip (outside paths and denied commands always ask, contract C)
      // 2차: mcp_action 도 커넥터 규칙으로 건너뛴다(계약 2 C) / phase 2: mcp_action is skipped by a connector rule too (contract 2 C)
      // 2026-10-19: 서버가 실어 준 규칙(payload.rule)의 범위를 버튼에 붙인다(예: 이 세션에서 항상 허용 (python …))
      // 2026-10-19: the button names the scope of the rule the server sent (payload.rule), e.g. Always allow in this session (python …)
      const always = a.reason === 'ask_mode' || a.reason === 'auto_cmd' || a.reason === 'mcp_action';   // auto_cmd 도 규칙으로 건너뛸 수 있다 / auto_cmd can be skipped by a rule too
      h += '<div class="acts">' + b('allow', budget ? '계속' : '허용', 'pri') + b('deny', budget ? '멈추기' : '거부')
        + (always ? b('always', '이 세션에서 항상 허용', '', ruleScope(a.rule), !!(a.rule && a.rule.tool !== 'mcp_tool')) : '') + '</div>';
    } else {
      const label = budget ? (dec === 'deny' ? '멈춤' : '계속함') : ({ allow: '허용함', deny: '거부함', always: '이 세션에서 항상 허용함' }[dec] || dec);
      h += '<div class="res ' + E(dec) + '">' + (dec === 'deny' ? IC.x : IC.check) + '<span>' + E(T(label)) + '</span>'
        + (a.decided_at ? '<span class="at" data-i18n-skip>' + E(hm(a.decided_at)) + '</span>' : '') + '</div>';
    }
    return h + '</div>';
  }
  // 4차 F: write_file · edit_file 승인의 미리보기(features.preview 그리고 payload.preview 가 있을 때). 기다리는 동안 = +n −m · 새 파일 표시 ·
  // diff(12줄 넘으면 접고 [펼치기]), 결정한 뒤 = +n −m 한 줄(실제 diff 는 그 도구 카드에 있다). diff 는 diffHtml 이 이스케이프한다
  // Phase 4 F: the preview of a write_file or edit_file approval (features.preview and payload.preview). While pending = +n −m, the
  // new-file tag and the diff (folded past 12 lines with [Expand]); once decided = the +n −m line only (the real diff is in the tool
  // card). diffHtml escapes the diff
  function previewHtml(aid, a, pend) {
    if (!feat('preview')) return '';
    return previewBlock(a.preview, pend, !!S.pvOpen[aid], 'data-ag-preview', 'data-ag-pv="' + E(aid) + '"');
  }
  // 미리보기 한 덩어리(5차: AI Agent 승인 카드도 쓴다). box = 덩어리의 속성 이름, btn = [펼치기] 버튼의 속성(이미 이스케이프한 글)
  // One preview block (phase 5: the AI Agent approval card uses it too); box = the block's attribute name, btn = the [Expand] button's attribute (already escaped)
  function previewBlock(pv, pend, open, box, btn) {
    if (!pv || typeof pv !== 'object') return '';
    const lines = String(pv.diff || '').replace(/\r\n/g, '\n').split('\n');
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    const head = '<div class="ai365-ag-apvh"><span class="ds" data-i18n-skip>' + plusMinus(pv.added, pv.removed) + '</span>'
      + (pv.new_file ? '<span class="ai365-ag-kb">' + E(T('새 파일')) + '</span>' : '')
      + (pv.truncated && pend ? '<span class="mu">' + E(T('변경 내용이 길어 앞부분만 보여 줍니다')) + '</span>' : '') + '</div>';
    if (!pend || !lines.length) return '<div class="ai365-ag-apv" ' + box + '>' + head + '</div>';
    const long = lines.length > PV_LINES, more = fmtT('펼치기 ({n}줄)', { n: lines.length });
    open = long && !!open;
    return '<div class="ai365-ag-apv' + (open ? ' open' : '') + '" ' + box + ' role="group" aria-label="' + E(T('변경 미리보기')) + '">' + head
      + diffHtml((long && !open ? lines.slice(0, PV_LINES) : lines).join('\n'))
      + (long ? '<button type="button" class="ai365-ag-link" ' + btn + ' aria-expanded="' + (open ? 'true' : 'false') + '" aria-label="'
        + E(open ? T('미리보기 접기') : more) + '">' + E(open ? T('접기') : more) + '</button>' : '')
      + '</div>';
  }
  // 규칙의 범위 글: bash = prefix + ' …', mcp_tool = 커넥터 이름(모르면 id), 그 밖 = 도구 이름. 규칙이 없거나 비면 ''
  // The rule's scope text: bash = its prefix plus ' …', mcp_tool = the connector name (its id when unknown), others = the tool name; '' without a rule
  function ruleScope(r) {
    if (!r || typeof r !== 'object' || !r.tool) return '';
    if (r.tool === 'bash') return r.prefix ? String(r.prefix) + ' …' : '';
    if (r.tool === 'mcp_tool') {
      const id = String(r.connector || '');
      if (!id) return '';
      const c = ((S.conns && S.conns.list) || []).filter(function (x) { return String(x.id) === id; })[0];
      return (c && c.name) ? String(c.name) : id;
    }
    return String(r.tool);
  }

  function sumHtml(p) {
    const en = isEn(), parts = [];
    if (p.steps !== undefined && p.steps !== null) parts.push(en ? p.steps + (Number(p.steps) === 1 ? ' step' : ' steps') : p.steps + '스텝');
    if (p.duration_ms !== undefined && p.duration_ms !== null) parts.push(fmtDur(p.duration_ms));
    const tk = fmtTokens(p.tokens_est);
    if (tk) parts.push(en ? '~' + tk + ' tokens' : '토큰 약 ' + tk);
    // 6차 E: 답한 모델. 다음 모델로 넘어갔으면(fallback) 답한 모델들을 글로, 아니면 툴팁에만(라운드 수와 함께). 모델이 없는 옛 요약은 그대로
    // Phase 6 E: the answering models; after a fallback they show as text, otherwise only in the tooltip (with round counts). An older
    // summary without models stays as it was
    const mi = modelInfo(p.models, p.fallback);
    const tip = [p.text ? String(p.text) : '', mi ? T('답한 모델') + ': ' + mi.tip : ''].filter(Boolean).join('\n');
    return '<div class="ai365-ag-sum" data-i18n-skip' + (tip ? ' title="' + E(tip) + '"' : '') + (mi ? ' data-ag-models="' + E(mi.labels.join('|')) + '"' : '') + '>' + IC.check + '<span>' + E(T('완료')) + '</span>'
      + parts.map(function (x) { return '<span class="sep">·</span><span>' + E(x) + '</span>'; }).join('')
      + (mi && mi.fallback ? '<span class="sep">·</span><span class="mdl" data-ag-fallback>' + E(fmtT('{label} 로 답함', { label: mi.text })) + '</span>' : '') + '</div>';
  }

  function paintStatus() {
    if (!R.status) return;
    const st = S.cur && S.cur.status, mode = reconnMode(), re = mode === 're';
    R.status.setAttribute('data-reconn', mode);
    // 4차 G: 다른 데서 지워진 세션 = 다시 붙지 않고 이 줄만 / phase 4 G: a session deleted elsewhere = no reattach, this line only
    if (mode === 'gone') {
      R.status.hidden = false;
      R.status.className = 'ai365-ag-status reconn gone';
      R.status.innerHTML = IC.alert + '<span class="ai365-ag-reconn" data-ag="reconn">' + E(T('이 세션은 지워졌습니다')) + '</span>';
      return;
    }
    // 4차 G: 다시 연결하는 중(쉬는 세션에서도 이 줄만 보인다) / phase 4 G: reconnecting (on an idle session this line alone shows)
    const reH = re ? '<span class="ai365-ag-reconn" data-ag="reconn">' + E(T('연결이 끊겨 다시 연결하는 중…')) + '</span>' : '';
    if (!BUSY[st]) {
      if (!re) { R.status.hidden = true; R.status.className = 'ai365-ag-status'; R.status.innerHTML = ''; return; }
      R.status.hidden = false;
      R.status.className = 'ai365-ag-status reconn';
      R.status.innerHTML = '<span class="ai365-ag-spin" aria-hidden="true"></span>' + reH;
      return;
    }
    const p = S.lastStatus || {}, waiting = st === 'waiting';
    const budget = waiting && Object.keys(S.approvals).some(function (k) { const a = S.approvals[k]; return (a.decision || 'pending') === 'pending' && (a.reason === 'budget' || a.tool === 'continue'); });
    // 6차: 서버의 고정 문구 note(예: '모델 응답이 늦어 다음 모델로 넘어갑니다')는 사전으로, 숫자 · 이름이 낀 note(할당량 · 혼잡 기다림 ·
    // 시험 진행)는 SRV_PAT 로 번역한다(모르는 note 는 그대로) / Phase 6: a note that is one of the server's fixed phrases (such as the
    // fallback note) goes through the dictionary, one with numbers or names (quota, busy wait, test progress) through SRV_PAT; unknown notes stay
    const note = !waiting && p.state === 'running' && p.note ? noteT(p.note) : '';
    // 6차 D: 질문이 기다리면 '답을 기다리는 중' / phase 6 D: 'waiting for your answer' while a question waits
    const text = waiting ? T(budget ? '계속할지 기다리는 중' : (pendingQuestion() ? '답을 기다리는 중' : '승인을 기다리는 중')) : (note || T('작업 중…'));
    const step = !waiting && p.state === 'running' && p.step ? (isEn() ? 'Step ' : '스텝 ') + p.step : '';
    R.status.hidden = false;
    R.status.className = 'ai365-ag-status ' + st;
    R.status.innerHTML = '<span class="ai365-ag-spin" aria-hidden="true"></span><span class="tx"' + (note ? ' data-i18n-skip' : '') + '>' + E(text) + '</span>'
      + (step ? '<span class="stp" data-i18n-skip>' + E(step) + '</span>' : '') + reH;
  }

  function syncComposer() {
    if (!R.input) return;
    const cur = S.cur, busy = isBusy(), off = !cur || S.sessLoading || !!S.sessErr;
    R.foot.hidden = !cur;
    R.send.hidden = busy;
    R.stop.hidden = !busy;
    R.send.disabled = off || S.sending || !R.input.value.trim();
    R.stop.disabled = S.stopping;
    R.send.title = T('보내기'); R.send.setAttribute('aria-label', T('보내기'));
    R.stop.title = T('중단'); R.stop.setAttribute('aria-label', T('중단'));
    // 2차 서버는 실행 중 글을 다음 단계 사이에 끼워 넣는다(mode steer), 1차는 대기열 / a phase-2 server steers a message sent while running, phase 1 queues it
    // 6차 L2: 그림만 붙어 있으면 함께 보낼 글을 적으라고 한다(글 없는 메시지는 서버가 받지 않는다) / phase 6 L2: with images but no text,
    // ask for the text to go with them (the server refuses a message without text)
    const imgs = feat('attach_images') && S.tray ? S.tray.count() : 0;
    // 6차 마무리: 직접 입력을 받는 질문이 기다리면 입력줄의 글이 그 답이 된다(그림을 붙이면 서버는 답이 아니라 끼워 넣기로 받는다)
    // Phase 6 wrap-up: while a free-text question waits, the composer's text becomes its answer (with images the server steers instead)
    const answer = busy && !imgs && textQuestion();
    R.input.placeholder = T(answer ? '질문에 답을 입력하세요'
      : busy ? (v2() ? '실행 중에도 보낼 수 있습니다. 다음 단계 사이에 끼워 넣습니다' : '실행 중에도 보낼 수 있습니다. 지금 작업이 끝나면 이어서 처리합니다')
      : (imgs ? '그림과 함께 보낼 내용을 적어 주세요' : '에이전트에게 맡길 작업을 적어 주세요'));
    R.input.disabled = off;
    if (R.attach) {   // 6차 L2: [+] 그림 붙이기 / phase 6 L2: [+] attach images
      R.attach.hidden = !feat('attach_images');
      R.attach.disabled = off;   // 4장이 차면 누를 때 안내만(고르기 창을 열지 않는다) / at 4 images a click only explains (no picker)
      R.attach.title = T('그림 붙이기'); R.attach.setAttribute('aria-label', T('그림 붙이기'));
    }
    R.shell.classList.toggle('busy', busy);   // 실행 중엔 ⟲ 되돌리기를 숨긴다 / hides the restore buttons while running
    setOptions(R.perm, permOpts((cur && cur.perm_mode) || 'auto'));
    R.perm.value = (cur && cur.perm_mode) || 'auto';
    R.perm.classList.toggle('plan', R.perm.value === 'plan');
    R.perm.title = T('권한 모드'); R.perm.setAttribute('aria-label', T('권한 모드'));
    setOptions(R.model, modelOpts(cur && cur.model));
    R.model.value = (cur && cur.model) || (S.models[0] && S.models[0].id) || '';
    R.model.title = T('모델'); R.model.setAttribute('aria-label', T('모델'));
    R.perm.disabled = R.model.disabled = off;
    syncEffort(off);
    paintQueue();
    const dep = R.hr && R.hr.querySelector('[data-ag="deploy"]');   // 5차: [배포]는 쉬는 동안만 / phase 5: [Deploy] only while idle
    if (dep) dep.disabled = off || busy;
  }
  // 4차 E: 생각 깊이 select = 자동 + 세션 모델의 efforts(서버 GET /models), 비면 숨긴다. 깃발 없는 서버에서는 늘 숨김
  // Phase 4 E: the effort select = Auto plus the session model's efforts (from GET /models), hidden when empty; always hidden without the flag
  function effortList(cur) {
    if (!feat('effort') || !cur) return [];
    const m = S.models.filter(function (x) { return x && x.id === cur.model; })[0];
    const ok = m && Array.isArray(m.efforts) ? m.efforts.map(String) : [];
    const list = EFFORT_ORDER.filter(function (v) { return ok.indexOf(v) >= 0; });
    if (!list.length) return [];
    const now = String(cur.effort || 'auto');   // 지금 값이 목록 밖이면 그것도 보여 준다(서버가 정리한다) / a current value outside the list still shows (the server sorts it out)
    return ['auto'].concat(EFFORT_ORDER.filter(function (v) { return list.indexOf(v) >= 0 || v === now; }));
  }
  function effortLabel(v) { const p = EFFORT_LABEL[v]; return p ? p[isEn() ? 1 : 0] : String(v); }
  function syncEffort(off) {
    if (!R.effort) return;
    const cur = S.cur, list = effortList(cur);
    R.effort.hidden = !list.length;
    if (!list.length) return;
    const now = list.indexOf(String(cur.effort || 'auto')) >= 0 ? String(cur.effort || 'auto') : 'auto';
    setOptions(R.effort, list.map(function (v) { return '<option value="' + E(v) + '"' + (v === now ? ' selected' : '') + '>' + E(effortLabel(v)) + '</option>'; }).join(''));
    R.effort.value = now;
    R.effort.title = T('생각 깊이'); R.effort.setAttribute('aria-label', T('생각 깊이'));
    R.effort.disabled = off;
  }
  // 바뀐 때만 옵션을 다시 쓴다(열린 목록이 닫히지 않게) / rewrite options only when they change, so an open list stays open
  function setOptions(sel, html) { if (sel && sel.__agOpts !== html) { sel.innerHTML = html; sel.__agOpts = html; } }
  // 플랜(2차)은 2차 서버에서만(또는 이미 plan 일 때) / plan (phase 2) only on a phase-2 server, or when the mode already is plan
  function permOpts(cur) {
    const modes = (v2() || cur === 'plan') ? ['auto', 'ask', 'plan'] : ['auto', 'ask'];
    return modes.map(function (v) { return '<option value="' + v + '"' + (v === cur ? ' selected' : '') + '>' + (v === 'auto' ? 'Auto' : E(T(PERM_LABEL[v]))) + '</option>'; }).join('');
  }
  function modelOpts(cur) {
    const list = S.models.slice();
    if (cur && !list.some(function (m) { return m.id === cur; })) list.push({ id: cur, label: cur });
    return list.map(function (m) { return '<option value="' + E(m.id) + '"' + (m.id === cur ? ' selected' : '') + '>' + E(m.label || m.id) + '</option>'; }).join('');
  }
  function paintQueue() {
    if (!R.queue) return;
    R.queue.hidden = !S.queue.length;
    R.queue.innerHTML = S.queue.map(function (t) { return '<div class="ai365-ag-qi"><span class="b">' + E(T('대기 중')) + '</span><span class="t" data-i18n-skip title="' + E(t) + '">' + E(t) + '</span></div>'; }).join('');
  }

  /* ── 환경 패널 / environment panel ── */
  // 내 컴퓨터 폴더 세션은 Changes(git) · Terminal(명령)을 숨긴다(계약 F4) / browser-folder sessions hide Changes (git) and Terminal (commands), contract F4
  const FS_HIDE = { changes: true, term: true };
  function shownSections() { const two = v2(), br = isBrowser(); return SECTIONS.filter(function (x) { return (!x.v2 || two) && !(br && FS_HIDE[x.key]); }); }
  function renderEnv() {
    if (!R.env) return;
    R.shell.classList.toggle('noenv', !S.env);
    const fsel = ruleFocusSel();
    R.env.innerHTML = shownSections().map(secHtml).join('');
    refocusEnv(fsel);
  }
  // 4차 H4: 허용 규칙 줄 · [취소]에 초점이 있었으면 Environment 를 다시 그린 뒤 같은 곳으로 돌려준다 / phase 4 H4: a focus on the allow-rule
  // row or a [Cancel] returns to the same spot after Environment is redrawn
  function ruleFocusSel() {
    const a = document.activeElement;
    if (!a || !R.env || !R.env.contains(a) || !a.closest) return '';
    const r = a.closest('[data-ag-rule]');
    if (r) return '[data-ag-rule="' + cssq(r.getAttribute('data-ag-rule')) + '"]';
    return a.closest('[data-ag-rules]') ? '[data-ag-rules]' : '';
  }
  function refocusEnv(sel) {
    const n = sel && R.env ? R.env.querySelector(sel) : null;
    if (n) { try { n.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  // 머리줄 숫자: 서랍 = 실행 중 작업 수, Connectors = 고른 수, Changes = 바뀐 파일 수, Outputs = 파일 수 / header counts: running tasks, checked connectors, changed files, outputs
  function secCount(key) {
    if (key === 'tasks') return S.tasks.filter(function (t) { return t.status === 'running'; }).length;
    if (key === 'connectors') { const sh = connShown(); return connSel().filter(function (id) { return sh[id]; }).length; }   // 보이는 목록 ∩ 세션(적대 검토 L9) / visible list ∩ session (review L9)
    if (key === 'changes') { const d = S.changes && S.changes.data; return d && d.repo ? (Number(d.count) || (d.files || []).length) : 0; }
    if (key === 'outputs') return (S.outputs && S.outputs.list) ? S.outputs.list.length : 0;
    return 0;
  }
  function secHtml(sec) {
    const shut = !!S.shut[sec.key], n = secCount(sec.key);
    return '<section class="ai365-ag-sec ' + sec.cls + (shut ? ' shut' : '') + '" data-sec="' + sec.key + '">'
      + '<button type="button" class="ai365-ag-sech" data-ag-sec="' + sec.key + '" aria-expanded="' + (shut ? 'false' : 'true') + '"><span data-i18n-skip>' + sec.title + '</span>'
      + (n ? '<span class="cnt" data-i18n-skip>' + n + '</span>' : '') + '<span class="cv">' + IC.chev + '</span></button>'
      + '<div class="ai365-ag-secb">' + secBody(sec.key) + '</div></section>';
  }
  // 섹션을 다시 그려도 안쪽 목록의 스크롤은 지킨다(적대 검토 L7) / a section repaint keeps its inner lists' scroll (review L7)
  const SCROLLERS = '.ai365-ag-ftree,.ai365-ag-chl,.ai365-ag-olist,.ai365-ag-tlist,.ai365-ag-clist,.ai365-ag-out,.ai365-ag-rlist';
  function paintSec(key) {
    if (!R.env) return;
    const el = R.env.querySelector('[data-sec="' + key + '"]'), sec = SECTIONS.filter(function (x) { return x.key === key; })[0];
    if (!el || !sec) return;
    const marks = [], fsel = key === 'env' ? ruleFocusSel() : '';
    el.querySelectorAll(SCROLLERS).forEach(function (x, i) { if (x.scrollTop) marks.push([i, x.scrollTop]); });
    el.outerHTML = secHtml(sec);
    refocusEnv(fsel);   // 4차 H4 / phase 4 H4
    if (!marks.length) return;
    const now = R.env.querySelector('[data-sec="' + key + '"]'), list = now ? now.querySelectorAll(SCROLLERS) : [];
    marks.forEach(function (m) { if (list[m[0]]) list[m[0]].scrollTop = m[1]; });
  }
  function none(ko) { return '<div class="ai365-ag-none">' + E(T(ko)) + '</div>'; }
  function secBody(key) {
    const c = S.cur;
    if (!c) return none('세션을 고르면 여기에 표시됩니다');
    if (key === 'env') {
      const extra = c.extra_folders || [], g = S.git;
      const kv = function (k, v) { return '<dt>' + E(T(k)) + '</dt><dd>' + v + '</dd>'; };
      if (isBrowser(c)) {   // 호스트 = 내 컴퓨터(브라우저), 작업 폴더 = 이름 + 연결 상태, 추가 폴더 · 브랜치 없음(계약 F4) / host, folder name with its state; no extra folders or branch
        const st = fsStateLabel();
        return '<dl class="ai365-ag-kv">'
          + kv('호스트', '<span>' + E(T('내 컴퓨터(브라우저)')) + '</span>')
          + kv('작업 폴더', '<span data-i18n-skip title="' + E(c.folder || '') + '">' + E(c.folder || '-') + '</span>'
            + (st ? '<span class="ai365-ag-fsst ' + st[0] + '" data-ag-fsst="' + st[0] + '">' + E(T(st[1])) + '</span>' : ''))
          + '</dl>' + rulesHtml(c);
      }
      return '<dl class="ai365-ag-kv">'
        + kv('호스트', '<span data-i18n-skip>' + E(S.host || '-') + '</span>')
        + kv('작업 폴더', '<span data-i18n-skip title="' + E(c.folder || '') + '">' + pathHtml(c.folder || '-') + '</span>')
        + kv('추가 폴더', extra.length ? extra.map(function (f) { return '<span class="ln" data-i18n-skip>' + pathHtml(f) + '</span>'; }).join('') : '<span class="mu">' + E(T('없음')) + '</span>')
        + kv('브랜치', !g ? '<span class="mu" data-i18n-skip>-</span>' : (g.repo ? '<span class="br" data-i18n-skip>' + IC.branch + E(g.branch || 'HEAD') + '</span>' : '<span class="mu">' + E(T('git 저장소 아님')) + '</span>'))
        + '</dl>' + rulesHtml(c);   // 4차 H4: 허용 규칙(Environment 끝) / phase 4 H4: allow rules (end of Environment)
    }
    if (key === 'ctx') {
      const pct = Math.max(0, Math.min(100, Math.round(Number(c.context_pct) || 0)));
      return '<div class="ai365-ag-ctx' + (pct >= 80 ? ' hi' : (pct >= 60 ? ' mid' : '')) + '"><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '" aria-label="' + E(T('컨텍스트 사용률')) + '"><i style="width:' + pct + '%"></i></div>'
        + '<span class="v" data-ag-ctx="' + pct + '" data-i18n-skip>' + (pct === 0 && S.lastSeq > 0 ? '<1%' : pct + '%') + '</span></div><div class="ai365-ag-mu">' + E(T('컨텍스트 사용률')) + '</div>';
    }
    if (key === 'files') {
      if (!S.tree) return none(S.sessLoading ? '불러오는 중…' : '세션을 고르면 여기에 표시됩니다');
      if (S.tree.browser && !fsReady()) {   // 핸들 · 권한이 없으면 연결 상태만 / without a handle or permission, only the state
        const st = fsStateLabel();
        return '<div class="ai365-ag-ftree" role="tree">' + dirHtml(S.tree.root, 0, true, true)
          + '<div class="ai365-ag-fnote" style="padding-left:6px">' + E(T(st ? st[1] : '불러오는 중…')) + '</div></div>';
      }
      return '<div class="ai365-ag-ftree" role="tree">' + dirHtml(S.tree.root, 0, true) + '</div>';
    }
    if (key === 'term') {   // 서브에이전트 안의 명령도 포함 / commands inside subagents included
      const ids = S.bash.filter(function (id) { return !!S.calls[id]; });
      if (!ids.length) return none('이 세션에서 실행한 명령이 없습니다');
      return '<div class="ai365-ag-tlist">' + ids.slice(-30).map(termRow).join('') + '</div>';
    }
    if (key === 'tasks') {
      // 백그라운드 명령은 실행 중만(1차), 서브에이전트는 상태와 함께 최근 20개(2차) / background commands while running (phase 1), subagents with their status, latest 20 (phase 2)
      const run = S.tasks.filter(function (t) { return t.status === 'running' && t.kind !== 'subagent'; });
      const subs = S.tasks.filter(function (t) { return t.kind === 'subagent'; }).sort(function (a, b) {
        if ((a.status === 'running') !== (b.status === 'running')) return a.status === 'running' ? -1 : 1;
        return String(b.started || '').localeCompare(String(a.started || ''));
      }).slice(0, SUB_ROWS);
      if (!run.length && !subs.length) return none('실행 중인 작업이 없습니다');
      return run.map(function (t) {
        return '<div class="ai365-ag-task" data-ag-task="' + E(t.id) + '"><span class="st run"></span><span class="lb" data-i18n-skip title="' + E(t.label || '') + '">' + E(t.label || t.kind || t.id)
          + '</span><span class="du" data-i18n-skip>' + E(ago(t.started)) + '</span></div>';
      }).join('') + subs.map(function (t) {
        const st = TASK_ST[t.status] || 'stop';
        return '<button type="button" class="ai365-ag-task sub" data-ag-task="' + E(t.id) + '" data-kind="subagent" title="' + E(t.label || '') + '"><span class="st ' + st + '"></span>'
          + '<span class="ic">' + IC.agent + '</span><span class="lb" data-i18n-skip>' + E(t.label || t.id) + '</span><span class="du" data-i18n-skip>' + E(ago(t.ended || t.started)) + '</span></button>';
      }).join('');
    }
    if (key === 'connectors') return connBody();
    if (key === 'changes') return changesBody();
    if (key === 'outputs') return outputsBody();
    return '';
  }
  /* ── '항상 허용' 규칙(4차 H4, features.rules) / always-allow rules (phase 4 H4, features.rules) ──
     Environment 섹션 끝 '허용 규칙 n' 줄(규칙이 없으면 숨김) → 펼치면 행마다 [취소] = DELETE …/rules/{id}(실행 중에도 된다). 규칙 id · label 은
     서버가 만든다(label 은 데이터라 번역하지 않는다). An 'Allow rules n' row at the end of the Environment section (hidden without
     rules); opened, each row has [Cancel] = DELETE …/rules/{id} (fine while running). The server makes the rule ids and labels (labels
     are data and stay untranslated). */
  function rulesOf(c) {
    if (!feat('rules') || !c || !Array.isArray(c.rules)) return [];
    return c.rules.filter(function (r) { return r && typeof r === 'object' && (typeof r.id === 'string' || typeof r.id === 'number') && String(r.id) !== ''; });
  }
  function rulesHtml(c) {
    const list = rulesOf(c);
    if (!list.length) return '';
    const open = !!S.rulesOpen;
    return '<div class="ai365-ag-rules' + (open ? ' open' : '') + '">'
      + '<button type="button" class="ai365-ag-rulesh" data-ag-rules aria-expanded="' + (open ? 'true' : 'false') + '"' + (open ? ' aria-controls="ai365AgRules"' : '')
      + ' aria-label="' + E(T('허용 규칙') + ' ' + list.length) + '">'
      + '<span class="cv">' + IC.chevR + '</span><span>' + E(T('허용 규칙')) + '</span><span class="cnt" data-i18n-skip>' + list.length + '</span></button>'
      + (open ? '<div class="ai365-ag-rlist" id="ai365AgRules">' + list.map(ruleRowHtml).join('') + '</div>' : '') + '</div>';
  }
  function ruleRowHtml(r) {
    const id = String(r.id), label = String(r.label || r.tool || id), tool = String(r.tool || ''), busy = !!S.ruleBusy[id];
    return '<div class="ai365-ag-rule" data-ag-rule-row="' + E(id) + '"><code data-i18n-skip title="' + E(tool && tool !== label ? tool + ' · ' + label : label) + '">' + E(label) + '</code>'
      + '<button type="button" class="ai365-ag-btn sm" data-ag-rule="' + E(id) + '" aria-label="' + E(T('이 규칙 취소') + ': ' + label) + '"' + (busy ? ' disabled' : '') + '>'
      + (busy ? '<span class="ai365-ag-spin sm"></span>' : '') + E(T('취소')) + '</button></div>';
  }
  function revokeRule(id) {
    if (!S.cur || !id || S.ruleBusy[id] || !feat('rules')) return;
    const sid = S.cur.id;
    S.ruleBusy[id] = true; paintSec('env'); focusIn('[data-ag-rule="' + cssq(id) + '"]');
    api(sessUrl(sid, '/rules/' + encodeURIComponent(id)) + qs(), 'DELETE').then(function (d) {
      if (!S.cur || S.cur.id !== sid) return;
      delete S.ruleBusy[id];
      if (d && d.session) upsert(d.session); else paintSec('env');
      if (!focusIn('[data-ag-rule]')) focusIn('[data-ag-rules]');   // 다음 규칙, 없으면 줄 / the next rule, else the row
    }).catch(function (err) {
      if (S.cur && S.cur.id === sid) {
        delete S.ruleBusy[id];
        paintSec('env');
        if (err.status === 404) refreshMeta();   // 이미 없는 규칙 → 지금 목록을 다시 읽는다 / already gone → re-read the current list
        focusIn('[data-ag-rule="' + cssq(id) + '"]');
      }
      say(err.message);
    });
  }
  // 다시 그린 환경 패널 안으로 초점을 돌려준다: 초점이 패널 안이었거나(다시 그려 떨어졌거나) 아무 데도 없을 때만(입력 중인 칸은 뺏지 않는다)
  // Return the focus into the repainted panel, only when it was there (and fell off with the repaint) or nowhere (a field being typed in keeps it)
  function focusIn(sel) {
    const a = document.activeElement;
    if (a && a !== document.body && a.isConnected && !(R.env && R.env.contains(a))) return false;
    const el = R.env && R.env.querySelector(sel);
    if (!el) return false;
    try { el.focus(); } catch (e) { return false; }
    return true;
  }
  // Connectors: 관리 센터 MCP 도구 중 이 세션이 쓸 것. 세션에 있는데 목록에 없는 id(지웠거나 끈 도구)는 '사용할 수 없음' 줄로 보이고
  // 다른 체크를 바꿔도 PATCH 에서 빠지지 않는다(적대 검토 L9) / the Admin Center MCP tools this session may use; session ids missing from the
  // list (removed or turned off) show as 'Unavailable' rows and stay in the PATCH when other boxes change (review L9)
  function connSel() { return ((S.cur && Array.isArray(S.cur.connectors)) ? S.cur.connectors : []).map(String); }
  function connShown() { const sh = {}; ((S.conns && S.conns.list) || []).forEach(function (c) { sh[String(c.id)] = true; }); return sh; }
  function connBody() {
    const cs = S.conns;
    if (!cs || (cs.loading && !cs.list)) return none('불러오는 중…');
    if (!cs.list) return '<div class="ai365-ag-none" data-i18n-skip>' + E(errT(cs.err) || T('연결 도구를 불러오지 못했습니다')) + '</div>';
    const on = {}, sh = connShown(), missing = connSel().filter(function (id) { return !sh[id]; });
    connSel().forEach(function (id) { on[id] = true; });
    const rows = cs.list.map(function (c) {
      const id = String(c.id), act = c.kind === 'action';
      return '<label class="ai365-ag-conn" title="' + E(c.description || '') + '"><input type="checkbox" data-ag-conn="' + E(id) + '"' + (on[id] ? ' checked' : '') + (S.connBusy ? ' disabled' : '') + '>'
        + '<span class="tx"><span class="nm" data-i18n-skip>' + E(c.name || id) + '</span><span class="ai365-ag-kd' + (act ? ' action' : '') + '">' + E(T(act ? '외부 실행' : '읽기 전용')) + '</span>'
        + (c.server_name || c.tool ? '<span class="sv" data-i18n-skip>' + E([c.server_name, c.tool].filter(Boolean).join(' · ')) + '</span>' : '') + '</span></label>';
    }).concat(missing.map(function (id) {
      return '<div class="ai365-ag-conn gone" data-ag-conn-missing="' + E(id) + '" title="' + E(T('관리 센터에서 지웠거나 끈 도구입니다. 이 세션 설정에는 그대로 남겨 둡니다')) + '">'
        + '<input type="checkbox" checked disabled aria-hidden="true"><span class="tx"><span class="nm" data-i18n-skip>' + E(id) + '</span>'
        + '<span class="ai365-ag-kd gone">' + E(T('사용할 수 없음')) + '</span></span></div>';
    })).join('');
    return (cs.list.length ? '' : none('관리 센터 › API · MCP 연결에 등록된 MCP 도구가 없습니다'))
      + (rows ? '<div class="ai365-ag-clist">' + rows + '</div>' : '')
      + (cs.list.length ? '<div class="ai365-ag-mu">' + E(T('고른 도구만 이 세션의 에이전트가 씁니다')) + '</div>' : '');
  }
  function plusMinus(a, d) { return '<b class="a">+' + E(Number(a) || 0) + '</b> <b class="d">−' + E(Number(d) || 0) + '</b>'; }
  // Changes: HEAD 대비 바뀐 파일 · diff 보기 · 체크포인트 · 커밋(실행 중엔 버튼 비활성) / files changed since HEAD, diff view, checkpoint and commit (buttons disabled while running)
  function changesBody() {
    const ch = S.changes;
    if (!ch || (ch.loading && !ch.data)) return none('불러오는 중…');
    if (!ch.data) return '<div class="ai365-ag-none" data-i18n-skip>' + E(errT(ch.err) || T('변경 사항을 불러오지 못했습니다')) + '</div>';
    const d = ch.data;
    if (!d.repo) return none('git 저장소가 아닙니다');
    const files = Array.isArray(d.files) ? d.files : [], en = isEn(), busy = isBusy();
    const cnt = Number(d.count) || files.length;
    let h = '<div class="ai365-ag-chs"><span class="br" data-i18n-skip>' + IC.branch + E(d.branch || 'HEAD') + '</span>'
      + (files.length ? '<span data-i18n-skip>· ' + E(en ? cnt + (cnt === 1 ? ' file' : ' files') : '파일 ' + cnt + '개') + ' · </span><span data-i18n-skip>' + plusMinus(d.added, d.removed) + '</span>' : '') + '</div>';
    if (!files.length) h += none('변경 사항이 없습니다');
    else {
      const sel = S.viewer && S.viewer.kind === 'diff' ? S.viewer.path : null;
      h += '<div class="ai365-ag-chl">' + files.slice(0, LIST_CAP).map(function (f) {
        const st = String(f.status || 'M'), p = String(f.path || '');
        return '<button type="button" class="ai365-ag-chf' + (sel === p ? ' on' : '') + '" data-ag-change="' + E(p) + '" title="' + E(p) + '">'
          + '<span class="ai365-ag-cs ' + (CHANGE_CLS[st] || '') + '" data-i18n-skip>' + E(st) + '</span><span class="nm" data-i18n-skip>' + E(p) + '</span>'
          + (f.binary ? '<span class="bn">' + E(T('이진')) + '</span>' : '<span class="ds" data-i18n-skip>' + plusMinus(f.added, f.removed) + '</span>') + '</button>';
      }).join('') + (files.length > LIST_CAP ? '<div class="ai365-ag-fnote" data-i18n-skip>+' + (files.length - LIST_CAP) + '</div>' : '') + '</div>';
      if (d.truncated) h += '<div class="ai365-ag-mu">' + E(T('내용이 길어 앞부분만 보여 줍니다')) + '</div>';   // 서버가 목록을 줄였다 / the server cut the list
    }
    const lc = d.last_checkpoint;
    if (lc) h += '<div class="ai365-ag-mu">' + E(T('마지막 체크포인트')) + ' · <span data-i18n-skip>' + E([lc.label, ago(lc.ts)].filter(Boolean).join(' · ')) + '</span></div>';
    const tip = busy ? ' title="' + E(T('실행 중에는 쓸 수 없습니다')) + '"' : '';
    h += '<div class="ai365-ag-acts2"><button type="button" class="ai365-ag-btn sm" data-ag="checkpoint"' + (busy || S.cpBusy ? ' disabled' : '') + tip + '>' + IC.flag + E(T('체크포인트 만들기')) + '</button>'
      + '<button type="button" class="ai365-ag-btn sm" data-ag="commit"' + (busy || !files.length ? ' disabled' : '') + tip + '>' + IC.commit + E(T('커밋')) + '</button></div>';
    return h;
  }
  // Outputs: 이 세션이 만들거나 고친 파일 · 미리보기 · 내려받기 / files this session created or modified: preview and download
  function outputsBody() {
    const o = S.outputs;
    if (!o || (o.loading && !o.list)) return none('불러오는 중…');
    if (!o.list) return '<div class="ai365-ag-none" data-i18n-skip>' + E(errT(o.err) || T('산출물을 불러오지 못했습니다')) + '</div>';
    if (!o.list.length) return none('이 세션이 만든 파일이 없습니다');
    const sid = S.cur ? S.cur.id : '', br = isBrowser();   // 내 컴퓨터 폴더는 목록만(파일은 그 컴퓨터에 있다, 계약 F4) / browser folders list only (the files are on that computer)
    return '<div class="ai365-ag-olist">' + o.list.slice(0, LIST_CAP).map(function (f) {
      const p = String(f.path || ''), gone = f.exists === false, kind = f.kind === 'modified' ? 'modified' : 'created';
      const href = sessUrl(sid, '/outputs/download') + qs({ path: p });
      return '<div class="ai365-ag-orow' + (gone ? ' gone' : '') + '">'
        + '<button type="button" class="ai365-ag-ofile" data-ag-output="' + E(p) + '" title="' + E(p) + '"' + (gone ? ' disabled' : '') + '>' + IC.file
        + '<span class="nm" data-i18n-skip>' + E(baseName(f.rel || p) || p) + '</span>'
        + '<span class="ai365-ag-kb ' + (gone ? 'gone' : kind) + '">' + E(T(gone ? '지워짐' : (kind === 'modified' ? '수정됨' : '새로 만듦'))) + '</span>'
        + (f.bytes !== undefined && f.bytes !== null ? '<span class="sz" data-i18n-skip>' + E(fmtSize(f.bytes)) + '</span>' : '')
        + '<span class="tm" data-i18n-skip>' + E(ago(f.ts)) + '</span></button>'
        + (gone || br ? '' : '<a class="ai365-ag-dl" data-ag-dl="' + E(p) + '" href="' + E(href) + '" target="_blank" rel="noopener" title="' + E(T('내려받기')) + '" aria-label="' + E(T('내려받기')) + '">' + IC.download + '</a>')
        + '</div>';
    }).join('') + '</div>';
  }
  function termRow(id) {
    const c = S.calls[id], a = c.call.args || {}, r = c.result, st = toolState(c), open = !!S.termOpen[id], bg = bgTask(c);
    const out = r ? (bg && !r.output ? T('백그라운드 작업') + ' ' + bg : (r.output || (r.ok === false ? r.detail : '') || '')) : '';
    return '<div class="ai365-ag-titem' + (open ? ' open' : '') + '" data-ag-term="' + E(id) + '">'
      + '<button type="button" class="ai365-ag-tih" data-ag-termt="' + E(id) + '" aria-expanded="' + (open ? 'true' : 'false') + '"><span class="st ' + st + '"></span>'
      + '<span class="cmd" data-i18n-skip title="' + E(a.command || '') + '">$ ' + E(a.command || c.call.label || '') + '</span>'
      + (r && r.exit_code !== undefined && r.exit_code !== null ? '<span class="ex ' + (r.exit_code === 0 ? 'ok' : 'bad') + '" data-i18n-skip>exit ' + E(r.exit_code) + '</span>' : '')
      + (r && r.duration_ms !== undefined && r.duration_ms !== null ? '<span class="du" data-i18n-skip>' + E(fmtDur(r.duration_ms)) + '</span>' : '') + '</button>'
      + (open ? '<pre class="ai365-ag-out" data-i18n-skip' + (!r && !out ? ' data-ag-stnote' : '') + '>' + E(out || T(r ? '출력 없음' : TOOL_STATE[st])) + '</pre>' : '') + '</div>';
  }

  /* ── 파일 트리(지연 로딩) · 파일 보기 / file tree (lazy) and file viewer ── */
  function sortEntries(list) {
    return (list || []).slice().sort(function (a, b) {
      if ((a.type === 'dir') !== (b.type === 'dir')) return a.type === 'dir' ? -1 : 1;
      return String(a.name).localeCompare(String(b.name), undefined, { sensitivity: 'base' });
    });
  }
  // 내 컴퓨터 폴더 트리는 폴더 기준 상대 경로('/' 구분), 뿌리 라벨 = 폴더 이름(계약 F4) / a browser-folder tree uses folder-relative '/' paths; the root label is the folder name
  function treePath(dir, name) { return S.tree && S.tree.browser ? (dir ? dir + '/' + name : name) : joinPath(dir, name); }
  function dirHtml(path, depth, isRoot, labelOnly) {
    const n = S.tree.nodes[path] || {}, open = isRoot || !!S.tree.open[path];
    const rootName = S.tree.browser ? ((S.cur && S.cur.folder) || '') : (baseName(path) || path);
    let h = isRoot ? '<div class="ai365-ag-froot" title="' + E(S.tree.browser ? rootName : path) + '">' + (S.tree.browser ? IC.laptop : IC.folder) + '<b data-i18n-skip>' + E(rootName) + '</b></div>' : '';
    if (!open || labelOnly) return h;
    const pad = 'padding-left:' + (6 + depth * 14) + 'px';
    if (n.err && !n.entries) return h + '<div class="ai365-ag-fnote bad" style="' + pad + '" data-i18n-skip>' + E(errT(n.err)) + '</div>';
    if (!n.entries) return h + '<div class="ai365-ag-fnote" style="' + pad + '">' + E(T('불러오는 중…')) + '</div>';
    if (!n.entries.length) return h + '<div class="ai365-ag-fnote" style="' + pad + '">' + E(T('빈 폴더')) + '</div>';
    n.entries.forEach(function (en) {
      const p = treePath(path, en.name);
      if (en.type === 'dir') {
        const o = !!S.tree.open[p];
        h += '<button type="button" class="ai365-ag-fnode dir' + (o ? ' open' : '') + '" data-ag-dir="' + E(p) + '" style="' + pad + '" role="treeitem" aria-expanded="' + (o ? 'true' : 'false') + '" title="' + E(p) + '">'
          + '<span class="cv">' + IC.chevR + '</span>' + IC.folder + '<span class="nm" data-i18n-skip>' + E(en.name) + '</span></button>';
        if (o) h += dirHtml(p, depth + 1, false);
      } else {
        h += '<button type="button" class="ai365-ag-fnode file' + (S.viewer && S.viewer.kind !== 'diff' && S.viewer.path === p ? ' on' : '') + '" data-ag-file="' + E(p) + '" style="' + pad + '" role="treeitem" title="' + E(p) + '">'
          + '<span class="cv"></span>' + IC.file + '<span class="nm" data-i18n-skip>' + E(en.name) + '</span>'
          + (en.size !== undefined && en.size !== null ? '<span class="sz" data-i18n-skip>' + E(fmtSize(en.size)) + '</span>' : '') + '</button>';
      }
    });
    return h;
  }
  // refresh = 지금 목록을 둔 채 조용히 다시 읽기(턴이 끝난 뒤) / refresh = re-read quietly, keeping the current entries (after a turn)
  function loadDir(path, refresh) {
    if (!S.tree || !S.cur) return;
    const n = S.tree.nodes[path] || (S.tree.nodes[path] = { entries: null, err: '', loading: false });
    if (n.loading || (n.entries && !refresh)) return;
    if (S.tree.browser) { fsLoadDir(path, n); return; }   // 내 컴퓨터 폴더 = 핸들에서(서버 /files 는 409) / browser folders read the handle (the server's /files answers 409)
    n.loading = true;
    if (!n.entries) paintSec('files');
    const tok = S.openTok, sid = S.cur.id;
    api(sessUrl(sid, '/files') + qs({ path: path })).then(function (d) {
      if (tok !== S.openTok || !S.tree) return;
      n.loading = false;
      if (d && d.kind === 'dir') { n.entries = sortEntries(d.entries); n.err = ''; } else { n.entries = n.entries || []; n.err = T('폴더가 아닙니다'); }
      paintSec('files');
    }).catch(function (err) {
      if (tok !== S.openTok || !S.tree) return;
      n.loading = false;
      if (!n.entries) n.err = err.message || T('폴더를 불러오지 못했습니다');
      paintSec('files');
    });
  }
  function refreshTree() {
    if (!S.tree) return;
    Object.keys(S.tree.nodes).forEach(function (p) { if (p === S.tree.root || S.tree.open[p]) loadDir(p, true); else delete S.tree.nodes[p]; });
  }
  function openFile(path, quiet) {
    if (!S.cur) return;
    if (isBrowser()) { fsOpenFile(path, quiet); return; }   // 내 컴퓨터 폴더 = 핸들에서 / browser folders read the handle
    const tok = S.openTok, sid = S.cur.id;
    if (!quiet) { S.viewer = { path: path, loading: true, data: null, err: '' }; paintViewer(); renderHead(); paintSec('files'); }
    api(sessUrl(sid, '/files') + qs({ path: path })).then(function (d) {
      if (tok !== S.openTok || !S.viewer || S.viewer.path !== path) return;
      if (d && d.kind === 'dir') { S.viewer = null; S.tree.open[path] = true; loadDir(path); paintViewer(); renderHead(); paintSec('files'); return; }
      S.viewer.loading = false; S.viewer.err = ''; S.viewer.data = d || {};
      paintViewer();
    }).catch(function (err) {
      if (tok !== S.openTok || !S.viewer || S.viewer.path !== path) return;
      if (quiet && S.viewer.data) return;
      S.viewer.loading = false; S.viewer.err = err.message || T('파일을 불러오지 못했습니다');
      paintViewer();
    });
  }
  function refreshViewer() { if (S.viewer && !S.viewer.loading) { if (S.viewer.kind === 'diff') openDiff(S.viewer.path, true); else openFile(S.viewer.path, true); } }
  // Changes 의 파일 → 가운데 뷰어에 diff(1차 diffHtml 재사용) / a Changes file → its diff in the centre viewer (phase-1 diffHtml reused)
  function openDiff(path, quiet) {
    if (!S.cur) return;
    const tok = S.openTok, sid = S.cur.id;
    if (!quiet) { S.viewer = { kind: 'diff', path: path, loading: true, data: null, err: '' }; paintViewer(); renderHead(); paintSec('files'); paintSec('changes'); }
    api(sessUrl(sid, '/changes/diff') + qs({ path: path })).then(function (d) {
      if (tok !== S.openTok || !S.viewer || S.viewer.kind !== 'diff' || S.viewer.path !== path) return;
      S.viewer.loading = false; S.viewer.err = ''; S.viewer.data = d || {};
      paintViewer();
    }).catch(function (err) {
      if (tok !== S.openTok || !S.viewer || S.viewer.kind !== 'diff' || S.viewer.path !== path) return;
      if (quiet && S.viewer.data) return;
      S.viewer.loading = false; S.viewer.err = err.message || T('변경을 불러오지 못했습니다');
      paintViewer();
    });
  }
  function closeViewer() {
    if (!S.viewer) return;
    const wasDiff = S.viewer.kind === 'diff';
    S.viewer = null;
    paintViewer(); renderHead(); paintSec('files');
    if (wasDiff) paintSec('changes');
  }
  function paintViewer() {
    if (!R.viewer) return;
    const v = S.viewer;
    R.viewer.hidden = !v;
    R.scroll.hidden = !!v;
    if (!v) { R.viewer.innerHTML = ''; R.viewer.removeAttribute('data-path'); R.viewer.removeAttribute('data-kind'); return; }
    const d = v.data || {};
    let body;
    if (v.loading) body = '<div class="ai365-ag-vnote">' + E(T('불러오는 중…')) + '</div>';
    else if (v.err) body = '<div class="ai365-ag-vnote bad" data-i18n-skip>' + E(errT(v.err)) + '</div>';
    else if (v.kind === 'diff') {
      if (d.binary) body = '<div class="ai365-ag-vnote">' + E(T('이진 파일이라 비교할 수 없습니다')) + '</div>';
      else if (!d.unified) body = '<div class="ai365-ag-vnote">' + E(T('표시할 변경이 없습니다')) + '</div>';
      else body = (d.truncated ? '<div class="ai365-ag-vnote">' + E(T('변경 내용이 길어 앞부분만 보여 줍니다')) + '</div>' : '') + diffHtml(d.unified);
    }
    else if (d.nopreview) body = '<div class="ai365-ag-vnote">' + E(T('미리 볼 수 없습니다')) + '</div>';   // 내 컴퓨터 폴더의 문서(pdf · docx 등) / a document in a browser folder
    else if (d.binary) body = '<div class="ai365-ag-vnote">' + E(T('이진 파일이라 미리 볼 수 없습니다')) + '</div>';
    else {
      const lines = String(d.content || '').replace(/\r\n/g, '\n').split('\n');
      if (lines.length > 1 && lines[lines.length - 1] === '') lines.pop();
      body = (d.truncated ? '<div class="ai365-ag-vnote">' + E(T('내용이 길어 앞부분만 보여 줍니다')) + '</div>' : '')
        + '<div class="ai365-ag-code" data-i18n-skip>' + lines.map(function (l, i) { return '<div class="r"><i>' + (i + 1) + '</i><span>' + (E(l) || ' ') + '</span></div>'; }).join('') + '</div>';
    }
    // 같은 파일을 다시 그릴 때(턴 뒤 새로 읽기)는 스크롤 위치를 지킨다 / keep the scroll position when the same file is redrawn (re-read after a turn)
    const kind = v.kind === 'diff' ? 'diff' : 'file';
    const oldVb = R.viewer.querySelector('.ai365-ag-vb'), keep = R.viewer.getAttribute('data-path') === v.path && R.viewer.getAttribute('data-kind') === kind && oldVb ? oldVb.scrollTop : 0;
    R.viewer.setAttribute('data-path', v.path);
    R.viewer.setAttribute('data-kind', kind);
    const stl = kind === 'diff' && d.status ? String(d.status) : '';
    R.viewer.innerHTML = '<div class="ai365-ag-vh"><button type="button" class="ai365-ag-nav" data-ag="vclose" title="' + E(T('트랜스크립트로')) + '" aria-label="' + E(T('트랜스크립트로')) + '">' + IC.left + '</button>'
      + (kind === 'diff' ? IC.commit : IC.file) + '<b data-i18n-skip>' + E(baseName(v.path)) + '</b><span class="p" data-i18n-skip title="' + E(v.path) + '">' + E(v.path) + '</span>'
      + (stl ? '<span class="ai365-ag-cs ' + (CHANGE_CLS[stl] || '') + '" data-i18n-skip>' + E(stl) + '</span>' : '')
      + (kind === 'diff' && d.unified ? (function () { const s = diffStat(d.unified); return s ? '<span class="sz" data-i18n-skip>' + plusMinus(s.a, s.d) + '</span>' : ''; })() : '')
      + (d.size !== undefined && d.size !== null ? '<span class="sz" data-i18n-skip>' + E(fmtSize(d.size)) + '</span>' : '')
      + '<button type="button" class="ai365-ag-x" data-ag="vclose" title="' + E(T('닫기')) + '" aria-label="' + E(T('닫기')) + '">' + IC.x + '</button></div>'
      + '<div class="ai365-ag-vb">' + body + '</div>';
    if (keep) R.viewer.querySelector('.ai365-ag-vb').scrollTop = keep;
  }

  /* ── 동작 / actions ── */
  function nearBottom() { const s = R.scroll; return !s || s.scrollHeight - s.scrollTop - s.clientHeight < 80; }
  function scrollBottom() { const s = R.scroll; if (s) s.scrollTop = s.scrollHeight; }
  function autosize() { const t = R.input; if (!t) return; t.style.height = 'auto'; t.style.height = Math.min(200, t.scrollHeight) + 'px'; }

  function send() {
    if (!S.cur || !R.input || S.sending) return;
    // 6차 L2: 그림을 읽는 중이면 다 읽은 뒤에 보낸다(방금 붙인 그림이 빠지지 않게) / phase 6 L2: while images are being read, send once they are (a just-attached image is never left out)
    if (S.tray && S.tray.adding()) { S.tray.ready().then(function () { if (S.on) send(); }); return; }
    const text = R.input.value.replace(/^\s+|\s+$/g, '');
    if (!text) {
      if (feat('attach_images') && S.tray && S.tray.count()) say(T('그림과 함께 보낼 내용을 적어 주세요'));
      return;
    }
    closeSlash();
    R.input.value = '';
    autosize();
    post(text, true).catch(noop);   // 오류 안내는 post 가 한다 / post already reported the error
  }
  // 이 seq 뒤에 같은 글의 user 이벤트가 이미 왔는가(스트림이 응답보다 빠를 때) / has a user event with this text arrived after this seq (the stream beat the reply)
  function userSince(text, seq) {
    for (let i = S.events.length - 1; i >= 0 && S.events[i].seq > seq; i--) {
      const ev = S.events[i];
      if (ev.kind !== 'user') continue;
      const t = String((ev.payload || {}).text || '').trim();
      if (t === text || pieces(t).indexOf(text) >= 0) return true;   // 합쳐진 새 턴의 조각도 / a piece of a merged new turn too
    }
    return false;
  }
  // 세션 하나를 끝까지 본 것으로(지금 last_seq 를 읽어 seen 으로, /clear 뒤 옛 세션용, 적대 검토 L12)
  // Mark a session as seen to its end (read its last_seq, report it; for the old session after /clear, review L12)
  function seenAll(sid) {
    if (!S.on || !v2()) return Promise.resolve(null);
    return api(sessUrl(sid) + qs()).then(function (d) {
      const s = d && d.session, seq = s && typeof s.last_seq === 'number' ? s.last_seq : 0;
      if (!seq) return null;
      return api(sessUrl(sid, '/seen'), 'POST', withActing({ seq: seq })).then(function (res) {
        const ss = (res && res.session) || s, i = idxSess(sid);
        if (i >= 0) S.sessions[i] = Object.assign({}, S.sessions[i], { last_seq: ss.last_seq, seen_seq: Math.max(Number(ss.seen_seq) || 0, seq) });
        return ss;
      });
    }).catch(noop);
  }
  // 메시지 보내기(입력줄 · [계획대로 실행] 공용). 실행 중이면 mode steer(계약 2 F · E2), 슬래시 명령은 서버가 가른다(E9)
  // Send a message (the composer and [Run the plan]). While running it goes as mode steer (contract 2 F, E2); the server splits out slash commands (E9)
  function post(text, fromInput) {
    if (!S.cur || S.sending) return Promise.resolve(null);
    const sid = S.cur.id, wasBusy = isBusy(), seqAt = S.lastSeq;
    // 6차 L2: 입력줄에서 보낼 때만 붙인 그림을 싣는다(슬래시 명령은 그림을 받지 않으니 그림은 칩에 남긴다). 실행 중(끼워 넣기 · 대기열)에도
    // 같이 보낸다. 성공해야 보낸 칩만 걷고, 실패하면 글과 함께 그대로 남아 다시 보낼 수 있다(사라지거나 두 번 가지 않게)
    // Phase 6 L2: the attached images go only with a composer send (slash commands take none, so they stay as chips); they go along
    // while running too (steer or queue). Only a success removes the chips that were sent; a failure keeps them with the text for
    // another try (never lost, never sent twice)
    const imgs = fromInput && feat('attach_images') && S.tray && !/^\s*\//.test(text) ? S.tray.list() : [];
    S.sending = true;
    if (!wasBusy) { S.pend = text; S.pendN = imgs.length; paintPend(); scrollBottom(); }
    syncComposer();
    const body = { text: text };
    if (wasBusy) body.mode = 'steer';
    if (imgs.length) body.images = imgs.map(function (x) { return { name: x.name, mime: x.mime, b64: x.b64 }; });
    return api(sessUrl(sid, '/messages'), 'POST', withActing(body)).then(function (d) {
      S.sending = false;
      if (imgs.length && S.tray) S.tray.drop(imgs.map(function (x) { return x.id; }));
      if (!S.cur || S.cur.id !== sid) return d;
      if (d && d.command === 'clear' && d.session && d.session.id && d.session.id !== sid) {   // /clear = 같은 설정의 새 세션 / /clear opens a new session with the same settings
        if (S.pend === text) S.pend = '';
        fsCarry(sid, d.session);   // 내 컴퓨터 폴더: 같은 세션의 폴더 핸들을 새 세션으로 / browser folders: carry the same session's handle over
        upsert(d.session);
        openSession(d.session.id);
        // 옛 세션의 /clear 이벤트까지 본 것으로 알린 뒤 목록을 다시 읽는다('새 활동' 점이 생기지 않게)
        // Report the old session as seen through its /clear events, then re-read the list (so no 'new activity' dot appears)
        seenAll(sid).then(refreshList, refreshList);
        return d;
      }
      if (d && d.steered) {   // 다음 단계 사이에 끼워 넣음 → 스트림의 user steer 이벤트가 말풍선이 된다 / steered → the stream's user steer event becomes the bubble
        if (S.pend === text) S.pend = '';
        if (!userSince(text, seqAt)) S.steer.push(text);
        paintPend(); scrollBottom();   // 방금 보낸 글이 보이게 / keep the text just sent in view
      } else if (d && d.queued) {   // 실행 중이라 대기열로 / queued behind the running turn
        if (S.pend === text) { S.pend = ''; paintPend(); }
        S.queue.push(text);
        say(T('대기열에 넣었습니다. 지금 작업이 끝나면 이어서 처리합니다.'));
      } else if (d && d.answered) {
        // 6차 마무리(서버 D13): 직접 입력을 받는 질문이 기다리는 동안 보낸 글은 그 질문의 답이다({answered: 질문 id}). 질문 카드는 question
        // 이벤트로 잠기고, 말풍선은 생기지 않는다(보내는 중 말풍선이 있으면 걷는다) / phase 6 wrap-up (server D13): text sent while a
        // free-text question waits is its answer ({answered: the question id}); the card locks through the question event and no
        // bubble appears (a sending bubble, if any, is removed)
        if (S.pend === text) { S.pend = ''; paintPend(); }
      }
      if (d && d.session) upsert(d.session); else syncComposer();
      kick();
      return d;
    }).catch(function (err) {
      S.sending = false;
      if (S.cur && S.cur.id === sid) {
        if (S.pend === text) { S.pend = ''; paintPend(); }
        if (fromInput && R.input && !R.input.value) { R.input.value = text; autosize(); }
        syncComposer();
      }
      say(err.message);
      throw err;
    });
  }

  function stop() {
    if (!S.cur || S.stopping) return;
    const sid = S.cur.id;
    S.stopping = true; syncComposer();
    api(sessUrl(sid, '/stop'), 'POST', withActing()).then(function (d) {
      S.stopping = false;
      if (d && d.session) upsert(d.session); else syncComposer();
      kick();
    }).catch(function (err) { S.stopping = false; syncComposer(); say(err.message); });
  }

  function decide(aid, dec) {
    if (!S.cur || S.deciding[aid] || ['allow', 'deny', 'always'].indexOf(dec) < 0) return;
    const a = S.approvals[aid];
    if (!a || (a.decision || 'pending') !== 'pending') return;
    const sid = S.cur.id;
    S.deciding[aid] = dec; repaintAppr(aid);
    api(sessUrl(sid, '/approvals/' + encodeURIComponent(aid)), 'POST', withActing({ decision: dec })).then(function (d) {
      if (d && d.session) upsert(d.session);
      kick();
    }).catch(function (err) {
      if (S.deciding[aid] === dec) { delete S.deciding[aid]; repaintAppr(aid); }
      say(err.message);
      kick();
    });
  }

  /* ── 6차 D: 질문에 답하기 / phase 6 D: answering a question ──
     POST …/questions/{question_id} {acting_user_id, choice | text} → {session}(덧붙임 2 의 1). 보내는 동안 카드 전체를 잠그고, 답이 채워진
     question 이벤트가 오면(스트림) 그 모양으로 바뀐다. 409(이미 답했거나 닫힘) = 안내 한 줄 + 그 뒤 이벤트를 다시 불러온다. 400 · 그 밖 = 카드
     안 오류 줄, 다시 할 수 있다. 직접 입력 초안은 다시 그려도 남는다(S.qDraft).
     POST …/questions/{question_id} {acting_user_id, choice | text} → {session} (addendum 2 item 1). While sending the whole card locks;
     the question event carrying the answer (from the stream) turns it into that shape. A 409 (already answered or closed) = one note
     plus a reload of the events after it; a 400 or anything else = the card's error line, retryable. Own-answer drafts survive repaints
     (S.qDraft). */
  function answerQ(qid, choice, text) {
    const q = S.questions[qid];
    if (!S.cur || !q || !feat('ask') || S.asking[qid] || qDone(q)) return;
    const sid = S.cur.id, body = {};
    if (choice !== null && choice !== undefined) body.choice = choice; else body.text = String(text || '').trim().slice(0, 300);
    if (body.text === '') return;
    S.asking[qid] = 'choice' in body ? 'c' + body.choice : 't';
    S.qErr[qid] = '';
    repaintAsk(qid);
    api(sessUrl(sid, '/questions/' + encodeURIComponent(qid)), 'POST', withActing(body)).then(function (d) {
      if (d && d.session) upsert(d.session);
      kick();
    }).catch(function (err) {
      if (!S.cur || S.cur.id !== sid) { say(err && err.message); return; }
      delete S.asking[qid];
      if (err && err.status === 409) { S.qErr[qid] = T('이미 답했거나 닫힌 질문입니다. 최신 상태를 불러왔습니다'); catchUp(); }
      else S.qErr[qid] = (err && err.message) || SERVER_FAIL;
      repaintAsk(qid);
      kick();
    });
  }
  // 놓친 이벤트를 지금 다시 읽어 그린다(409 뒤, 스트림이 그 이벤트를 아직 주지 않았을 때) / read and draw the events missed so far (after a 409, when the stream has not delivered them yet)
  function catchUp() {
    if (!S.cur) return;
    const sid = S.cur.id, tok = S.openTok;
    api(sessUrl(sid, '/events') + qs({ after: S.lastSeq, limit: EVENT_PAGE })).then(function (d) {
      if (tok !== S.openTok || !S.cur || S.cur.id !== sid) return;
      ((d && d.events) || []).forEach(onLive);
    }).catch(noop);
    refreshMeta();
  }
  // 그 질문 카드만 다시(직접 입력 칸의 초점 · 글자 위치를 지킨다) / repaint that question card only (the own-answer field keeps its focus and caret)
  function repaintAsk(qid) {
    const el = R.tx && R.tx.querySelector('[data-ag-question="' + cssq(qid) + '"]');
    if (!el) return;
    const a = document.activeElement, inp = a && el.contains(a) && a.matches && a.matches('[data-q-in]') ? a : null;
    const s = inp ? inp.selectionStart : null, e = inp ? inp.selectionEnd : null;
    el.outerHTML = askCardHtml(qid);
    if (!inp) return;
    const n = R.tx.querySelector('[data-ag-question="' + cssq(qid) + '"] [data-q-in]');
    if (n && !n.disabled) { try { n.focus(); n.setSelectionRange(s, e); } catch (x) { /* 무시 / ignore */ } }
  }

  /* ── 6차 M: 입력줄 위 할 일 목록 [data-ag="todo"] / phase 6 M: the to-do list above the composer ──
     마지막 todo 이벤트(세션을 바꾸면 그 세션의 마지막 것). '할 일 목록 3 / 5', 접으면 진행 중 항목 글을 옆에. 펼침: 사용자가 누르면 그대로,
     아니면 자동(다 끝났고 턴이 끝나면 접힘, 그 밖엔 펼침). The last todo event (the switched-to session's last one); 'Task list 3 / 5',
     folded with the in-progress item's text beside it. Open state: as the user set it, else automatic (folded once all are done and the
     turn ended, open otherwise). */
  function todoOpenNow() {
    if (S.todoOpen !== null) return S.todoOpen;
    const n = todoCount((S.todo && S.todo.items) || []);
    return !(n.all && !isBusy());
  }
  function paintTodo() {
    const el = R.todo;
    if (!el) return;
    const items = (S.todo && S.todo.items) || [];
    if (!feat('todo') || !S.cur || S.sessLoading || S.sessErr || !items.length) { el.hidden = true; el.innerHTML = ''; el.classList.remove('open'); return; }
    const open = todoOpenNow(), n = todoCount(items), had = document.activeElement && el.contains(document.activeElement);
    el.classList.toggle('open', open);
    el.setAttribute('data-done', n.all ? 'true' : 'false');
    el.innerHTML = '<button type="button" class="ai365-ag-todoh" data-ag="todo-toggle" aria-expanded="' + (open ? 'true' : 'false') + '"' + (open ? ' aria-controls="ai365AgTodoList"' : '') + '>'
      + '<span class="cv">' + IC.chevR + '</span><span class="ic">' + IC.plan + '</span><span>' + E(T('할 일 목록')) + '</span>'
      + '<span class="n" data-i18n-skip data-ag-todon>' + n.done + ' / ' + n.total + '</span>'
      + (!open && n.cur ? '<span class="cur" data-i18n-skip title="' + E(n.cur) + '">' + E(n.cur) + '</span>' : '') + '</button>'
      + (open ? todoListHtml(items, 'ai365AgTodoList') : '');
    el.hidden = false;
    if (had) { const b = el.querySelector('[data-ag="todo-toggle"]'); if (b) { try { b.focus(); } catch (x) { /* 무시 / ignore */ } } }
  }

  /* ── 6차 L2: 그림 붙이기 / phase 6 L2: attaching images ──
     쟁반(imageTray)은 AI Agent 화면과 같이 쓰는 공장 함수다: 형식(png · jpeg · webp · gif) · 4장 · 한 장 4MB 를 붙일 때 보고, 넘치면 한 번에
     안내한다. 미리보기는 그 파일의 blob 주소(빼거나 비우면 푼다), 보낼 글은 base64. [+](숨은 파일 칸) · 붙여넣기(Ctrl+V) · 끌어다 놓기(본문
     어디든, 입력 카드에 표시). The tray (imageTray) is a factory shared with the AI Agent view: type (png, jpeg, webp, gif), 4 images
     and 4 MB each are checked on add with one combined note; previews use the file's blob URL (released on remove or clear) and the
     payload is base64. [+] (a hidden file input), paste (Ctrl+V) and drop (anywhere over the main area, highlighted on the composer). */
  function imageTray(onChange, note) {
    let items = [], seq = 0, busy = 0, waiters = [];
    const url = function (f) { try { return (window.URL && URL.createObjectURL) ? URL.createObjectURL(f) : ''; } catch (e) { return ''; } };
    const free = function (x) { if (x && x.url && x.url.indexOf('blob:') === 0) { try { URL.revokeObjectURL(x.url); } catch (e) { /* 무시 / ignore */ } } };
    const settle = function () { if (busy) return; const w = waiters; waiters = []; w.forEach(function (fn) { fn(); }); };
    function add(fileList) {
      const files = Array.prototype.slice.call(fileList || []).filter(function (f) { return f && typeof f === 'object' && typeof f.size === 'number'; });
      if (!files.length) return Promise.resolve(0);
      busy += 1;
      const bad = { type: [], big: [], read: [] };
      let many = false, added = 0;
      return files.reduce(function (p, f) {
        return p.then(function () {
          const name = String(f.name || 'image').slice(0, 200), mime = String(f.type || '').toLowerCase();
          if (!IMG_MIME[mime]) { bad.type.push(name); return; }
          if (items.length >= IMG_MAX) { many = true; return; }
          if (f.size > IMG_BYTES) { bad.big.push(name); return; }
          return f.arrayBuffer().then(function (buf) {
            if (items.length >= IMG_MAX) { many = true; return; }   // 다른 붙이기가 그사이 채웠다 / another add filled it meanwhile
            const bytes = new Uint8Array(buf);
            if (bytes.length > IMG_BYTES) { bad.big.push(name); return; }
            const b64 = b64Of(bytes);
            items.push({ id: 'im' + (++seq), name: name, mime: mime, size: bytes.length, b64: b64, url: url(f) || ('data:' + mime + ';base64,' + b64) });
            added += 1;
            onChange();
          }, function () { bad.read.push(name); });
        });
      }, Promise.resolve()).catch(noop).then(function () {   // 뜻밖의 오류에도 끝맺는다(보내기가 ready() 를 영영 기다리지 않게) / always settles, so a send never waits on ready() forever
        const msgs = [];
        if (bad.type.length) msgs.push(fmtT('그림 파일만 붙일 수 있습니다(png · jpeg · webp · gif): {names}', { names: bad.type.join(', ') }));
        if (bad.big.length) msgs.push(fmtT('4MB 를 넘는 그림은 붙일 수 없습니다: {names}', { names: bad.big.join(', ') }));
        if (many) msgs.push(T('그림은 4장까지 붙일 수 있습니다'));
        if (bad.read.length) msgs.push(fmtT('그림을 읽지 못했습니다: {names}', { names: bad.read.join(', ') }));
        if (msgs.length) note(msgs.join(' '));
        busy -= 1; settle();
        return added;
      });
    }
    function remove(id) { const x = items.filter(function (i) { return i.id === id; })[0]; if (!x) return; free(x); items = items.filter(function (i) { return i !== x; }); onChange(); }
    function drop(ids) {
      const gone = {};
      (ids || []).forEach(function (id) { gone[id] = true; });
      const keep = [];
      items.forEach(function (x) { if (gone[x.id]) free(x); else keep.push(x); });
      if (keep.length !== items.length) { items = keep; onChange(); }
    }
    function clear() { if (!items.length) return; items.forEach(free); items = []; onChange(); }
    // 칩(미리보기 · 이름 · 크기 · 빼기): 빼기 단추는 두 화면이 data-imgx 로 듣는다 / chips (preview, name, size, remove); both views listen for data-imgx on the remove buttons
    function html() {
      return items.map(function (x) {
        return '<div class="ai365-ag-img" data-img="' + E(x.id) + '" title="' + E(x.name) + '"><img src="' + E(x.url) + '" alt="' + E(x.name) + '">'
          + '<span class="nm" data-i18n-skip><b>' + E(x.name) + '</b><i>' + E(fmtSize(x.size)) + '</i></span>'
          + '<button type="button" class="x" data-imgx="' + E(x.id) + '" aria-label="' + E(T('그림 빼기') + ': ' + x.name) + '" title="' + E(T('그림 빼기')) + '">' + IC.x + '</button></div>';
      }).join('');
    }
    return {
      add: add, remove: remove, drop: drop, clear: clear, html: html,
      list: function () { return items.slice(); }, count: function () { return items.length; },
      adding: function () { return busy > 0; },
      ready: function () { return new Promise(function (res) { if (!busy) res(); else waiters.push(res); }); },
    };
  }
  // 칩 줄을 그린다(빼기를 누른 뒤엔 다음 칩 · 없으면 입력줄로 초점) / draw the chip row (after a remove the focus goes to the next chip, else the composer)
  function paintImgs() {
    const el = R.imgs;
    if (!el) return;
    const on = feat('attach_images') && S.tray && S.tray.count() > 0;
    el.hidden = !on;
    el.innerHTML = on ? S.tray.html() : '';
    el.setAttribute('aria-label', T('붙인 그림'));
    syncComposer();
  }
  function imgFilesOf(dt) {
    const out = [];
    if (!dt) return out;
    Array.prototype.forEach.call(dt.items || [], function (it) { if (it && it.kind === 'file') { const f = it.getAsFile(); if (f) out.push(f); } });
    if (!out.length) Array.prototype.forEach.call(dt.files || [], function (f) { out.push(f); });
    return out;
  }
  function canAttach() { return !!(S.on && S.cur && feat('attach_images') && S.tray && R.input && !R.input.disabled); }
  // 붙여넣기: 파일이 있으면 그림으로(글이 같이 없을 때만 기본 동작을 막는다) / paste: files become images (the default is prevented only when no text comes along)
  function onPaste(e) {
    if (!canAttach()) return;
    const dt = e.clipboardData, files = imgFilesOf(dt);
    if (!files.length) return;
    if (!(dt && dt.getData && dt.getData('text/plain'))) e.preventDefault();
    S.tray.add(files);
  }
  // 끌어다 놓기: 파일을 끄는 동안 입력 카드에 표시, 놓으면 붙인다(본문에 놓아도 브라우저가 그림을 열지 않게 막는다)
  // Drop: while files are dragged the composer is highlighted; a drop attaches them (a drop on the transcript never lets the browser open the image)
  function onDrag(e) {
    const dt = e.dataTransfer, types = dt && dt.types ? Array.prototype.slice.call(dt.types) : [];
    if (types.indexOf('Files') < 0 || !S.on || !feat('attach_images')) return;
    e.preventDefault();   // 붙일 수 없는 때(불러오는 중 등)에도 브라우저가 그 파일을 열지 않게 / even when attaching is not possible (loading, say) the browser never opens the file
    const ok = canAttach();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      try { dt.dropEffect = ok ? 'copy' : 'none'; } catch (x) { /* 무시 / ignore */ }
      if (R.comp) R.comp.classList.toggle('drop', ok);
      return;
    }
    if (e.type === 'dragleave') { if (R.comp && (!e.relatedTarget || !R.main.contains(e.relatedTarget))) R.comp.classList.remove('drop'); return; }
    if (R.comp) R.comp.classList.remove('drop');
    if (ok) S.tray.add(imgFilesOf(dt));
  }
  function pickImages() {
    if (!canAttach() || !R.imgIn) return;
    if (S.tray.count() >= IMG_MAX) { say(T('그림은 4장까지 붙일 수 있습니다')); return; }
    try { R.imgIn.value = ''; } catch (e) { /* 무시 / ignore */ }
    R.imgIn.click();
  }
  // 질문 카드의 직접 입력: 초안 보관 · [보내기] 켜고 끄기 / the question card's own answer: keep the draft, enable or disable [Send]
  function onShellInput(e) {
    const t = e.target;
    if (!t || !t.matches || !t.matches('[data-q-in]')) return;
    const card = t.closest('[data-ag-question]');
    if (!card) return;
    S.qDraft[card.getAttribute('data-ag-question')] = t.value;
    const b = card.querySelector('[data-q-send]');
    if (b) b.disabled = !t.value.trim() || !!S.asking[card.getAttribute('data-ag-question')];
  }
  function onShellKey(e) {
    const t = e.target;
    if (!t || !t.matches || !t.matches('[data-q-in]') || e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    const card = t.closest('[data-ag-question]');
    if (card && t.value.trim()) answerQ(card.getAttribute('data-ag-question'), null, t.value);
  }

  // 4차: 입력줄의 권한 · 모델 · 생각 깊이 PATCH 는 일련번호를 달아 마지막 요청의 응답만 반영한다(응답이 역순으로 와도 옛 값으로 돌아가지
  // 않게). 마지막 요청이 실패하면 고른 값을 되돌리고 세션을 다시 읽는다(그사이 버린 응답의 몫까지 맞춘다)
  // Phase 4: the composer's mode, model and effort PATCHes carry a serial and only the latest request's answer applies (an answer
  // arriving out of order never brings an old value back). When the latest fails, the pick reverts and the session is re-read
  // (covering any answer dropped meanwhile)
  function patchComposer(fields) {
    if (!S.cur) return;
    const sid = S.cur.id, my = ++S.compSeq;
    api(sessUrl(sid), 'PATCH', withActing(fields)).then(function (d) {
      if (my !== S.compSeq || !S.cur || S.cur.id !== sid) return;   // 더 새 요청이 있다 / a newer request exists
      if (d && d.session) upsert(d.session);
    }).catch(function (err) {
      say(err.message);
      if (my !== S.compSeq || !S.cur || S.cur.id !== sid) return;
      syncComposer();
      refreshMeta();
    });
  }
  function patch(fields, quiet) {
    if (!S.cur) return Promise.resolve(null);
    const sid = S.cur.id;
    return api(sessUrl(sid), 'PATCH', withActing(fields)).then(function (d) {
      if (d && d.session) upsert(d.session);
      return d;
    }).catch(function (err) {
      if (!quiet) say(err.message);
      if (S.cur && S.cur.id === sid) syncComposer();   // 고른 값을 되돌린다 / revert the picked value
      throw err;
    });
  }

  /* ── 2차 동작 / phase-2 actions ── */
  // [계획대로 실행]: 아직 플랜 모드면 들어오기 전 모드(prev_perm, 없으면 auto)로 바꾸고 "위 계획대로 진행해줘" 를 보낸다
  // [Run the plan]: when still in plan mode, switch back to the mode before it (prev_perm, else auto), then send the follow-up
  function planRun(seq) {
    if (!S.cur || isBusy() || S.sending || S.planDone[seq]) return;
    S.planDone[seq] = true; repaintPlan(seq);
    const undo = function () { delete S.planDone[seq]; repaintPlan(seq); };
    const go = function () { return post(T('위 계획대로 진행해줘'), false).catch(undo); };
    if (S.cur.perm_mode === 'plan') {
      const prev = S.cur.prev_perm === 'ask' ? 'ask' : 'auto';
      patch({ perm_mode: prev }).then(go, undo);
    } else go();
  }
  function planStay(seq) { S.planDone[seq] = true; repaintPlan(seq); }

  function cpOf(cid) {
    let hit = null;
    Object.keys(S.cps).forEach(function (k) { if (S.cps[k] && S.cps[k].id === cid) hit = S.cps[k]; });
    return hit;
  }
  // 이전 내용 다시 읽기(복원 · 커밋 뒤) / re-read what a restore or commit changed
  function afterGit() { loadChanges(); loadOutputs(); refreshTree(); refreshViewer(); refreshMeta(); }
  function openRestoreDialog(cid) {
    const c = S.cur, cp = cpOf(cid);
    if (!c || !cp || isBusy()) return;
    const en = isEn(), files = Number(cp.files);
    const meta = [cp.commit ? String(cp.commit).slice(0, 7) : '', isFinite(files) && cp.files !== undefined && cp.files !== null ? (en ? files + ' files' : '파일 ' + files + '개') : ''].filter(Boolean).join(' · ');
    openDialog('restore', '<h3 id="ai365AgDlgT">' + E(T('이 시점으로 되돌릴까요?')) + '</h3>'
      + '<p class="ds">' + E(T('이 메시지를 보내기 전 상태로 작업 폴더의 파일을 되돌립니다. 그 뒤에 바뀐 내용은 사라집니다(무시된 파일은 그대로 둡니다).')) + '</p>'
      + '<div class="ai365-ag-dname" data-i18n-skip>' + E(cp.label || cid) + (meta ? '<div class="ai365-ag-mu">' + E(meta) + '</div>' : '') + '</div>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>' + actsHtml('되돌리기', 'danger'), function (d) {
      const sid = c.id;
      dlgErr(d, ''); dlgBusy(d, true);
      api(sessUrl(sid, '/checkpoints/' + encodeURIComponent(cid) + '/restore'), 'POST', withActing()).then(function (r) {
        if (S.dlg === d) closeDialog();
        if (!S.cur || S.cur.id !== sid) return;
        say(T('체크포인트로 되돌렸습니다'));
        if (r && r.session) upsert(r.session);
        afterGit();
        kick();
      }).catch(function (err) {
        if (S.dlg !== d) return;
        if (err.status === 404) {   // 그새 서버가 정리했다 → ⟲ 를 걷고 안내(적대 검토 M2) / the server trimmed it meanwhile → drop the button and say so (review M2)
          closeDialog();
          if (S.cpLive) delete S.cpLive[String(cid)];
          repaintCp(cid);
          say(T('이미 정리된 체크포인트입니다'));
          kickCheckpoints();
          return;
        }
        dlgBusy(d, false); dlgErr(d, err.message);
      });
    });
  }
  function createCheckpoint() {
    if (!S.cur || isBusy() || S.cpBusy) return;
    const sid = S.cur.id;
    S.cpBusy = true; paintSec('changes');
    api(sessUrl(sid, '/checkpoints'), 'POST', withActing()).then(function () {
      S.cpBusy = false;
      if (!S.cur || S.cur.id !== sid) return;
      say(T('체크포인트를 만들었습니다'));
      loadChanges();
      kick();
    }).catch(function (err) { S.cpBusy = false; paintSec('changes'); say(err.message); });
  }
  function openCommitDialog() {
    const c = S.cur, data = S.changes && S.changes.data;
    if (!c || isBusy() || !data || !data.repo) return;
    const en = isEn(), n = Number(data.count) || (data.files || []).length;
    openDialog('commit', '<h3 id="ai365AgDlgT">' + E(T('변경 사항 커밋')) + '</h3>'
      + '<p class="ds">' + E(T('작업 폴더의 변경 사항을 모두 스테이징해 커밋합니다.')) + ' <span data-i18n-skip>' + E((data.branch || 'HEAD') + ' · ' + (en ? n + (n === 1 ? ' file' : ' files') : '파일 ' + n + '개')) + '</span></p>'
      + '<div class="ai365-ag-fld"><div class="ai365-ag-fldh"><span>' + E(T('커밋 메시지')) + '</span>'
      + '<button type="button" class="ai365-ag-btn sm" data-ag="suggest">' + E(T('메시지 제안')) + '</button></div>'
      + '<textarea class="ai365-ag-in" data-ag-f="message" rows="3" placeholder="' + E(T('커밋 메시지(한국어 / English)')) + '" spellcheck="false" data-i18n-skip></textarea></div>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>' + actsHtml('커밋'), function (d) {
      const ta = d.el.querySelector('[data-ag-f="message"]'), message = ta ? ta.value.trim() : '', sid = c.id;
      if (!message) { dlgErr(d, T('커밋 메시지를 적어 주세요')); return; }
      dlgErr(d, ''); dlgBusy(d, true);
      api(sessUrl(sid, '/commit'), 'POST', withActing({ message: message })).then(function (r) {
        if (S.dlg === d) closeDialog();
        if (!S.cur || S.cur.id !== sid) return;
        const k = Number(r && r.files);
        say([T('커밋했습니다'), r && r.commit ? String(r.commit) : '', isFinite(k) && r && r.files !== undefined ? (isEn() ? k + (k === 1 ? ' file' : ' files') : '파일 ' + k + '개') : ''].filter(Boolean).join(' · '));
        afterGit();
      }).catch(function (err) { if (S.dlg === d) { dlgBusy(d, false); dlgErr(d, err.message); } });
    }, function (e, d) {   // [메시지 제안] / [Suggest a message]
      const b = e.target.closest('[data-ag="suggest"]');
      if (!b || d.busy || b.disabled) return;
      b.disabled = true;
      b.insertAdjacentHTML('afterbegin', '<span class="ai365-ag-spin sm"></span>');
      dlgErr(d, '');
      api(sessUrl(c.id, '/commit/suggest') + qs()).then(function (r) {
        if (S.dlg !== d) return;
        const ta = d.el.querySelector('[data-ag-f="message"]'), msg = r && r.message ? String(r.message).trim() : '';
        if (!msg) { dlgErr(d, T('제안을 받지 못했습니다')); return; }   // 빈 제안(적대 검토 L8) / an empty suggestion (review L8)
        if (ta) { ta.value = msg; try { ta.focus(); } catch (err) { /* 무시 / ignore */ } }
      }).catch(function (err) {
        if (S.dlg === d) dlgErr(d, err.message || T('제안을 받지 못했습니다'));
      }).then(function () {
        if (S.dlg !== d) return;
        b.disabled = false;
        const sp = b.querySelector('.ai365-ag-spin');
        if (sp) sp.remove();
      });
    });
  }
  // Connectors 체크 → 고른 목록 전체를 PATCH(그동안 체크박스 잠금) / a Connectors checkbox → PATCH the whole checked list (checkboxes locked meanwhile)
  function toggleConn() {
    if (!S.cur || !R.env || S.connBusy) return;
    const ids = [], sid = S.cur.id, prev = (S.cur.connectors || []).slice(), sh = connShown();
    R.env.querySelectorAll('[data-ag-conn]').forEach(function (el) { if (el.checked) ids.push(el.getAttribute('data-ag-conn')); });
    connSel().forEach(function (id) { if (!sh[id]) ids.push(id); });   // 목록에 없는 세션 id 는 그대로 / session ids missing from the list are kept (review L9)
    S.cur.connectors = ids;   // 고른 대로 먼저 보여 주고 실패하면 되돌린다 / show the choice at once, revert on failure
    S.connBusy = true; paintSec('connectors');
    const done = function () { S.connBusy = false; paintSec('connectors'); };
    patch({ connectors: ids }).then(done, function () { if (S.cur && S.cur.id === sid) S.cur.connectors = prev; done(); });
  }
  // 산출물 내려받기: 서버는 산출물 목록에 있는 경로만 200, 그 밖은 404 → 받아 본 뒤 파일로 저장, 실패는 토스트(서버 변경 4)
  // Download an output: the server answers 200 only for paths in the outputs list, else 404 → fetch first, save as a file, toast on failure (server change 4)
  function fileNameOf(cd) {
    const star = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(cd || '');
    if (star) { try { return decodeURIComponent(star[1].trim().replace(/^"|"$/g, '')); } catch (e) { /* 아래 / below */ } }
    const plain = /filename\s*=\s*"?([^";]+)"?/.exec(cd || '');
    return plain ? plain[1].trim() : '';
  }
  function downloadOutput(path, href) {
    if (!href) return;
    fetch(href).then(function (res) {
      if (!res.ok) return res.json().catch(function () { return {}; }).then(function (d) { throw new Error(detailOf(d) || T('내려받지 못했습니다')); });
      const name = fileNameOf(res.headers.get('content-disposition')) || baseName(path) || 'download';
      return res.blob().then(function (b) { return { blob: b, name: name }; });
    }).then(function (x) {
      const url = URL.createObjectURL(x.blob), a = document.createElement('a');
      a.href = url; a.download = x.name; a.style.display = 'none';
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
    }).catch(function (err) { say(err instanceof TypeError || !(err && err.message) ? T('내려받지 못했습니다') : err.message); });   // 네트워크 오류는 우리 문구로 / network errors use our wording
  }
  function toggleNotify() {
    if (!S.cur) return;
    const next = !S.cur.notify;
    patch({ notify: next }).then(function () { say(T(next ? '완료 알림을 켰습니다' : '완료 알림을 껐습니다')); }, noop);
  }

  /* ── 슬래시 명령 팝업 / the slash-command popup ──
     입력 전체가 "/이름앞부분" 일 때만 연다(열 때마다 GET …/commands 를 새로 읽는다). ↑↓ 이동 · Tab/Enter 채우기 · Esc 닫기,
     이미 꼭 맞는 이름에서 Enter 면 닫고 보낸다. Opens only while the whole input is "/name-prefix" (each open re-reads GET …/commands).
     Arrows move, Tab or Enter fills, Esc closes; Enter on an exact name closes and sends. */
  function slashQuery() {
    if (!R.input || !S.cur || !v2() || S.sessLoading || S.sessErr) return null;
    const m = /^\/([^\s/]*)$/.exec(R.input.value);
    return m ? m[1].toLowerCase() : null;
  }
  function updateSlash() {
    const q = slashQuery();
    if (q === null) { closeSlash(); return; }
    if (!S.slash) {
      S.slash = { q: q, sel: 0, items: (S.cmdCache && S.cmdCache.sid === S.cur.id) ? S.cmdCache.items : null, err: '' };
      fetchCmds(S.slash);
    } else if (S.slash.q !== q) { S.slash.q = q; S.slash.sel = 0; }
    paintSlash();
  }
  function fetchCmds(sl) {
    const sid = S.cur.id, tok = S.openTok;
    api(sessUrl(sid, '/commands') + qs()).then(function (d) {
      const items = (d && Array.isArray(d.commands)) ? d.commands.filter(function (c) { return c && c.name; }) : [];
      S.cmdCache = { sid: sid, items: items };
      if (tok !== S.openTok || S.slash !== sl) return;
      const keep = slashList()[sl.sel];
      sl.items = items; sl.err = '';
      const list = slashList(), at = keep ? list.map(function (c) { return c.name; }).indexOf(keep.name) : -1;
      sl.sel = at >= 0 ? at : 0;
      paintSlash();
    }).catch(function (err) {
      if (tok !== S.openTok || S.slash !== sl) return;
      if (!sl.items) { sl.err = err.message || T('명령을 불러오지 못했습니다'); paintSlash(); }
    });
  }
  // 이름이 입력으로 시작하는 것 먼저, 그다음 이름 안에 들어 있는 것(서버 순서 = 내장 먼저 · 이름순) / prefix matches first, then substring matches (server order: built-ins first, by name)
  function slashList() {
    const sl = S.slash;
    if (!sl || !sl.items) return [];
    const a = [], b = [];
    sl.items.forEach(function (c) {
      const n = String(c.name).toLowerCase();
      if (!sl.q || n.indexOf(sl.q) === 0) a.push(c); else if (n.indexOf(sl.q) > 0) b.push(c);
    });
    return a.concat(b);
  }
  function srcLabel(src) { const p = SRC_LABEL[src]; return p ? p[isEn() ? 1 : 0] : String(src || ''); }
  // 콤보박스 ARIA: textarea 의 aria-expanded · aria-activedescendant 가 목록(listbox)과 고른 항목(option id)을 가리킨다(적대 검토 L10)
  // Combobox ARIA: the textarea's aria-expanded and aria-activedescendant point at the listbox and the selected option id (review L10)
  function paintSlash() {
    if (!R.slash) return;
    const sl = S.slash;
    R.slash.setAttribute('aria-label', T('슬래시 명령'));
    if (!sl) {
      R.slash.hidden = true; R.slash.innerHTML = '';
      if (R.input) { R.input.setAttribute('aria-expanded', 'false'); R.input.removeAttribute('aria-activedescendant'); }
      return;
    }
    const list = slashList();
    if (sl.sel >= list.length) sl.sel = Math.max(0, list.length - 1);
    let h;
    if (!sl.items) h = '<div class="ai365-ag-snote"' + (sl.err ? ' data-i18n-skip' : '') + '>' + E(errT(sl.err) || T('불러오는 중…')) + '</div>';
    else if (!list.length) h = '<div class="ai365-ag-snote">' + E(T('일치하는 명령이 없습니다')) + '</div>';
    else h = list.map(function (c, i) {
      const src = String(c.source || 'builtin');
      return '<div class="ai365-ag-scmd' + (i === sl.sel ? ' on' : '') + '" id="ai365AgCmd' + i + '" role="option" aria-selected="' + (i === sl.sel ? 'true' : 'false') + '" data-ag-cmd="' + E(c.name) + '">'
        + '<span class="nm" data-i18n-skip>/' + E(c.name) + '</span>' + (c.args ? '<span class="ar" data-i18n-skip>' + E(c.args) + '</span>' : '')
        + '<span class="ds" data-i18n-skip title="' + E(c.description || '') + '">' + E(c.description || '') + '</span>'
        + '<span class="ai365-ag-sb ' + E(src) + '">' + E(srcLabel(src)) + '</span></div>';
    }).join('');
    R.slash.innerHTML = h;
    R.slash.hidden = false;
    if (R.input) {
      R.input.setAttribute('aria-expanded', 'true');
      if (list.length) R.input.setAttribute('aria-activedescendant', 'ai365AgCmd' + sl.sel); else R.input.removeAttribute('aria-activedescendant');
    }
    const on = R.slash.querySelector('.ai365-ag-scmd.on');   // 고른 항목이 보이게 / keep the selection in view
    if (on) {
      const top = on.offsetTop, bot = top + on.offsetHeight;
      if (top < R.slash.scrollTop) R.slash.scrollTop = top - 6;
      else if (bot > R.slash.scrollTop + R.slash.clientHeight) R.slash.scrollTop = bot - R.slash.clientHeight + 6;
    }
  }
  function closeSlash() { if (!S.slash) return; S.slash = null; paintSlash(); }
  function fillCmd(c) {
    if (!c || !R.input) return;
    R.input.value = '/' + c.name + ' ';
    closeSlash();
    autosize();
    onInputInput();
    try { const n = R.input.value.length; R.input.focus(); R.input.setSelectionRange(n, n); } catch (e) { /* 무시 / ignore */ }
  }
  // 팝업이 키를 썼으면 true / true when the popup consumed the key
  function slashKey(e) {
    const sl = S.slash;
    if (!sl) return false;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeSlash(); return true; }
    const list = slashList();
    if (!list.length) return false;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      sl.sel = (sl.sel + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length;
      paintSlash();
      return true;
    }
    if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); fillCmd(list[sl.sel]); return true; }
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault();
      const c = list[sl.sel];
      if (R.input.value.trim().toLowerCase() === '/' + String(c.name).toLowerCase()) { closeSlash(); send(); }
      else fillCmd(c);
      return true;
    }
    return false;
  }

  function pushHist(id) {
    if (S.hist[S.hpos] === id) return;
    S.hist = S.hist.slice(0, S.hpos + 1);
    S.hist.push(id);
    S.hpos = S.hist.length - 1;
  }
  function histTarget(dir) {
    let p = S.hpos + dir;
    while (p >= 0 && p < S.hist.length && idxSess(S.hist[p]) < 0) p += dir;
    return (p >= 0 && p < S.hist.length) ? p : -1;
  }
  function canHist(dir) { return histTarget(dir) >= 0; }
  function goHist(dir) { const p = histTarget(dir); if (p < 0) return; S.hpos = p; openSession(S.hist[p], { hist: true }); }

  function showSec(key) {
    if (!R.env) return;
    if (!S.env) { S.env = true; R.shell.classList.remove('noenv'); renderHead(); }
    if (S.shut[key]) { delete S.shut[key]; paintSec(key); }
    const el = R.env.querySelector('[data-sec="' + key + '"]');
    if (el) {
      R.env.scrollTop = Math.max(0, el.offsetTop - 4);
      el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
    }
  }

  /* ── 대화 상자 / dialogs ── */
  // onClick(e, d) = 그 밖의 버튼(커밋 대화 상자의 [메시지 제안] 등) / onClick(e, d) handles other buttons (such as [Suggest a message] in the commit dialog)
  function openDialog(kind, html, onOk, onClick) {
    closeDialog();
    const ov = document.createElement('div');
    ov.className = 'ai365-ag-ov';
    ov.setAttribute('data-ag-ov', kind);
    ov.innerHTML = '<div class="ai365-ag-dlg" role="dialog" aria-modal="true" aria-labelledby="ai365AgDlgT">' + html + '</div>';
    document.body.appendChild(ov);
    const d = { kind: kind, el: ov, ok: onOk, busy: false };
    S.dlg = d;
    ov.addEventListener('mousedown', function (e) { if (e.target === ov) userClose('outside'); });   // 바깥을 누르면 닫는다 / a press outside closes
    ov.addEventListener('click', function (e) {
      const b = e.target.closest('[data-ag-dlg]');
      if (b) { if (b.dataset.agDlg === 'cancel') userClose('cancel'); else submitDialog(); return; }
      const pk = e.target.closest('[data-ag-pick]');
      if (pk) { const inp = ov.querySelector('[data-ag-f="folder"]'); if (inp) { inp.value = pk.dataset.agPick; inp.focus(); } clearBadHint(ov); return; }
      if (onClick) onClick(e, d);
    });
    ov.addEventListener('change', function (e) {
      if (e.target.matches('[data-ag-f="perm"]')) { const h = ov.querySelector('[data-ag-permhint]'); if (h) h.textContent = T(PERM_HINT[e.target.value] || ''); }
    });
    // 폴더 칸을 고치면 '허용 폴더 밖' 안내를 걷는다 / editing the folder field drops the 'outside the allowed folders' note
    ov.addEventListener('input', function (e) { if (e.target.matches('[data-ag-f="folder"]')) clearBadHint(ov); });
    ov.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
      // 입력칸의 Enter, textarea 는 Ctrl/⌘+Enter 가 확인 / Enter in an input, or Ctrl/Cmd+Enter in a textarea, confirms
      if (e.target.matches('input') || (e.target.matches('textarea') && (e.ctrlKey || e.metaKey))) { e.preventDefault(); submitDialog(); }
    });
    // 입력칸(textarea 포함)이 먼저, 없으면 첫 버튼(적대 검토 L8: 커밋 대화 상자는 [메시지 제안]보다 메시지 칸)
    // A field (textarea included) first, else the first button (review L8: the commit dialog focuses the message, not [Suggest])
    const first = ov.querySelector('input, select, textarea') || ov.querySelector('button');
    if (first) { try { first.focus(); if (first.select && first.value) first.select(); } catch (e) { /* 포커스 실패 무시 / ignore focus errors */ } }
    return d;
  }
  // 탐색기는 대화 상자에 딸린다. 배포 대화 상자를 닫으면 그 상태도 버린다(늦게 온 응답은 S.dep 를 보고 그리지 않는다)
  // The explorer belongs to the dialog; closing the deploy dialog drops its state too (late answers check S.dep and draw nothing)
  function closeDialog() {
    closeBrowse(true);
    if (S.dlg) {
      const opener = S.dlg.kind === 'deploy' && R.hr ? R.hr.querySelector('[data-ag="deploy"]') : null;
      S.dlg.el.remove(); S.dlg = null;
      if (opener && !opener.disabled && (!document.activeElement || document.activeElement === document.body)) { try { opener.focus(); } catch (e) { /* 무시 / ignore */ } }
    }
    S.dep = null;
  }
  // 사용자가 닫을 때(바깥 · [취소] · Esc): 대화 상자에 guard 가 있으면 먼저 묻는다(배포 대화 상자, 수정 라운드 L3)
  // A user close (outside, [Cancel], Esc): a dialog with a guard is asked first (the deploy dialog, fix round L3)
  function userClose(how) { const d = S.dlg; if (d && typeof d.guard === 'function' && !d.guard(how)) return; closeDialog(); }
  function submitDialog() { const d = S.dlg; if (d && !d.busy && d.ok) d.ok(d); }
  function dlgErr(d, msg) { const el = d.el.querySelector('.ai365-ag-derr'); if (el) { el.hidden = !msg; el.textContent = msg ? errT(msg) : ''; } }
  function dlgBusy(d, on) {
    d.busy = on;
    d.el.querySelectorAll('[data-ag-dlg], input, select, textarea, [data-ag]').forEach(function (el) { el.disabled = on; });
  }
  function actsHtml(okLabel, okCls) {
    return '<div class="acts"><button type="button" class="ai365-ag-btn" data-ag-dlg="cancel">' + E(T('취소')) + '</button>'
      + '<button type="button" class="ai365-ag-btn ' + (okCls || 'pri') + '" data-ag-dlg="ok">' + E(T(okLabel)) + '</button></div>';
  }

  function openNewDialog() {
    if (!S.on) return;
    const st = S.settings || {}, allowed = Array.isArray(st.allowed_folders) ? st.allowed_folders : [];
    const folder = (S.sessions[0] && S.sessions[0].folder) || allowed[0] || '';   // 가장 최근 세션의 폴더부터 / start from the latest session's folder
    const model = st.default_model || (S.models[0] && S.models[0].id) || '';
    const perm = st.default_perm === 'ask' || (st.default_perm === 'plan' && v2()) ? st.default_perm : 'auto';
    // 폴더 칸 옆 [찾아보기…] = 서버 PC 의 폴더 선택 창, 그 아래 "서버 폴더에서 고르기" = 앱 안 탐색기(서버가 folder_picker 를 알릴 때만)
    // [Browse…] next to the folder field opens the server PC's folder window; "Pick from server folders" opens the in-app explorer (only with folder_picker)
    const pk = S.picker;
    // 내 컴퓨터 폴더(계약 F2): 쓸 수 있으면 맨 위에 [내 컴퓨터 폴더 열기…] + 설명 + "또는 서버 폴더" 구분선(종전 설명 줄은 그 아래로
    // 옮겨 서버 폴더 설명이 된다). 브라우저 · 주소가 지원하지 않으면 안내 한 줄, 서버가 껐으면(browser_folders false) 아무것도 없다.
    // 원격 클라이언트(remote)는 서버 폴더 구역(설명 · 칸 · 찾아보기 · 칩 · 안내 · 구분선 · [만들기])이 없고, Enter 도 선택 창을 연다.
    // 서버 폴더 칸 · 버튼 · 칩 · 제목 · 모델 · 권한 모드 · [만들기]의 셀렉터는 종전 그대로
    // Folders on my computer (contract F2): when available, [Open a folder on my computer…] with a note and an "Or a server folder"
    // divider at the very top (the old description line moves below it and describes server folders). A browser or address without
    // support gets one note line; a server that turned it off (browser_folders false) gets nothing. Remote clients get no
    // server-folder section (description, field, Browse, chips, note, divider, [Create]) and Enter opens the picker too. The
    // selectors of the server-folder field, buttons, chips, title, model, mode and [Create] stay as they were
    const avail = fsAvail(), remote = S.remote;
    const fsBlock = avail
      ? '<div class="ai365-ag-fsnew"><button type="button" class="ai365-ag-btn pri" data-ag="fsopen">' + IC.laptop + E(T('내 컴퓨터 폴더 열기…')) + '</button>'
        + '<div class="ai365-ag-hint2">' + E(T('브라우저로 내 컴퓨터의 폴더를 고릅니다. 에이전트가 그 폴더 안의 파일을 읽고 고칩니다(명령 실행 없음).')) + '</div></div>'
        + (remote ? '' : '<div class="ai365-ag-or" role="separator"><span>' + E(T('또는 서버 폴더')) + '</span></div>')
      : (!S.fsOk ? '<div class="ai365-ag-hint2" data-ag-fsno>' + E(T(FS_NO)) + '</div>' : (remote ? '<div class="ai365-ag-hint2" data-ag-fsno>' + E(T(FS_OFF)) + '</div>' : ''));
    const server = remote ? '' : '<p class="ds">' + E(T('에이전트가 작업 폴더 안에서 파일을 읽고 고치고 명령을 실행합니다.')) + '</p>'
      + '<div class="ai365-ag-fld"><label for="ai365AgFolder">' + E(T('작업 폴더')) + '</label>'
      + '<div class="ai365-ag-frow"><input class="ai365-ag-in" id="ai365AgFolder" data-ag-f="folder" list="ai365AgFolders" value="' + E(folder) + '" spellcheck="false" autocomplete="off" data-i18n-skip>'
      + (pk ? '<button type="button" class="ai365-ag-btn" data-ag="pick">' + E(T('찾아보기…')) + '</button>' : '') + '</div>'
      + (pk ? '<div class="ai365-ag-fsub"><span class="ai365-ag-pickhint" data-ag-pickhint role="status" hidden></span>'
        + '<button type="button" class="ai365-ag-link" data-ag="browse">' + E(T('서버 폴더에서 고르기')) + '</button></div>' : '')
      + '</div>'
      + '<datalist id="ai365AgFolders">' + allowed.map(function (f) { return '<option value="' + E(f) + '"></option>'; }).join('') + '</datalist>'
      + (allowed.length ? '<div class="ai365-ag-chips"><span class="lb">' + E(T('허용 폴더')) + '</span>' + allowed.map(function (f) {
        return '<button type="button" class="ai365-ag-chip" data-ag-pick="' + E(f) + '" title="' + E(f) + '" data-i18n-skip>' + IC.folder + E(baseName(f) || f) + '</button>';
      }).join('') + '</div>' : '')
      + '<div class="ai365-ag-hint2">' + E(T('허용 폴더 안의 경로만 쓸 수 있습니다')) + '</div>';
    const html = '<h3 id="ai365AgDlgT">' + E(T('새 세션')) + '</h3>' + fsBlock + server
      + '<label class="ai365-ag-fld"><span>' + E(T('제목 (선택)')) + '</span><input class="ai365-ag-in" data-ag-f="title" placeholder="' + E(T('비우면 폴더 이름을 씁니다')) + '" autocomplete="off"></label>'
      + '<div class="ai365-ag-row2"><label class="ai365-ag-fld"><span>' + E(T('모델')) + '</span><select class="ai365-ag-in" data-ag-f="model" data-i18n-skip>' + modelOpts(model) + '</select></label>'
      + '<label class="ai365-ag-fld"><span>' + E(T('권한 모드')) + '</span><select class="ai365-ag-in" data-ag-f="perm" data-i18n-skip>' + permOpts(perm) + '</select></label></div>'
      + '<div class="ai365-ag-hint2" data-ag-permhint>' + E(T(PERM_HINT[perm])) + '</div>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>'
      + (remote ? '<div class="acts"><button type="button" class="ai365-ag-btn" data-ag-dlg="cancel">' + E(T('취소')) + '</button></div>' : actsHtml('만들기'));
    // 원격의 확인(Enter) = 선택 창(키 입력도 사용자 제스처다) / for remote clients, confirming (Enter) opens the picker (a key press is a user gesture too)
    const onOk = !remote ? submitNew : function (d) { const b = d.el.querySelector('[data-ag="fsopen"]'); if (b && !b.disabled && !d.busy) fsDialogOpen(d, b); };
    openDialog('new', html, onOk, function (e, d) {
      const fo = e.target.closest('[data-ag="fsopen"]');   // 선택 창은 이 클릭(제스처) 안에서 바로 연다 / the picker opens right inside this click (gesture)
      if (fo) { if (!d.busy && !fo.disabled) fsDialogOpen(d, fo); return; }
      const t = e.target.closest('[data-ag="pick"], [data-ag="browse"]');
      if (!t || d.busy || t.disabled) return;
      const inp = d.el.querySelector('[data-ag-f="folder"]'), hint = d.el.querySelector('[data-ag-pickhint]');
      // 고른 폴더를 칸에 채운다. 허용 폴더 밖이면 안내(만들기는 서버가 422 로 막는다) / fill the field; outside the allowed folders shows a note (the server refuses creation with 422)
      const fill = function (p, ok) {
        if (S.dlg !== d || !inp) return;
        inp.value = p;
        setHint(hint, ok ? '' : '허용 폴더 밖입니다. 관리 센터 › Agentic 설정에서 추가하세요', true);
        dlgErr(d, '');
        try { inp.focus(); } catch (err) { /* 무시 / ignore */ }
      };
      const browse = function () { openBrowse(inp ? inp.value.trim() : '', fill, t); };
      if (t.getAttribute('data-ag') === 'browse') browse();
      else pickFolder(d, t, hint, inp ? inp.value.trim() : '', T('작업 폴더 선택'), fill, browse);
    });
  }
  function submitNew(d) {
    const val = function (f) { const el = d.el.querySelector('[data-ag-f="' + f + '"]'); return el ? el.value.trim() : ''; };
    const folder = val('folder'), title = val('title');
    if (!folder) { dlgErr(d, T('작업 폴더를 적어 주세요')); return; }
    const payload = withActing({ folder: folder, model: val('model'), perm_mode: val('perm') || 'auto' });
    if (title) payload.title = title;
    dlgErr(d, ''); dlgBusy(d, true);
    api(BASE + '/sessions', 'POST', payload).then(function (r) {
      if (S.dlg !== d) return;
      closeDialog();
      const s = r && r.session;
      if (!s || !S.on) return;
      upsert(s);
      openSession(s.id);
    }).catch(function (err) {
      if (S.dlg !== d) return;
      dlgBusy(d, false); dlgErr(d, err.message);
    });
  }

  /* ── 폴더 고르기(2026-10-19) / folder picking ──
     [찾아보기…] = POST /pick-folder: 서버 PC 에 운영체제 폴더 선택 창을 띄우고 고를 때까지 기다린다. 409(이미 열림) = 토스트,
     503 · 네트워크 실패 = 앱 안 탐색기(GET /browse 로 하위 폴더만 걷는 두 번째 오버레이 [data-ag-ov="browse"]).
     [Browse…] = POST /pick-folder shows the operating system's folder window on the server PC and waits for the choice. 409 (already
     open) = a toast; 503 or a network failure = the in-app explorer (a second overlay [data-ag-ov="browse"] walking subfolders through GET /browse). */
  // 안내 줄: 글이 비면 숨긴다, bad = 경고색 / the note line: hidden when empty, bad = warning colour
  function setHint(el, ko, bad) {
    if (!el) return;
    el.textContent = ko ? T(ko) : '';
    el.hidden = !ko;
    el.classList.toggle('bad', !!(ko && bad));
  }
  function clearBadHint(root) { const h = root && root.querySelector('[data-ag-pickhint].bad'); if (h) setHint(h, ''); }
  // 대화 상자 d 의 [찾아보기…](btn): 기다리는 동안 스피너와 안내, path 가 오면 onPath(path, allowed), 503 · 네트워크 실패면 onBrowse()
  // [Browse…] (btn) in dialog d: a spinner and a note while waiting; a path calls onPath(path, allowed); 503 or a network failure calls onBrowse()
  function pickFolder(d, btn, hint, start, title, onPath, onBrowse) {
    if (S.picking || !S.on) return;
    S.picking = true;
    if (btn) { btn.disabled = true; btn.insertAdjacentHTML('afterbegin', '<span class="ai365-ag-spin sm"></span>'); }
    setHint(hint, '폴더 선택 창을 열었습니다. 창이 보이지 않으면 작업 표시줄을 확인하세요');
    api(BASE + '/pick-folder', 'POST', withActing({ start: start || '', title: title || '' })).then(function (r) {
      if (S.dlg !== d) return;
      setHint(hint, '');
      if (r && !r.cancelled && r.path) onPath(String(r.path), r.allowed !== false);   // cancelled = 아무것도 안 함 / a cancel does nothing
    }).catch(function (err) {
      if (S.dlg !== d) return;
      setHint(hint, '');
      if (err.status === 409) say(T(err.message));
      else if (err.status === 503 || !err.status) onBrowse();   // 창을 띄울 수 없음 · 네트워크 실패 → 앱 안 탐색기 / no window or no network → the in-app explorer
      else say(err.message);
    }).then(function () {
      S.picking = false;
      if (!btn) return;
      const sp = btn.querySelector('.ai365-ag-spin');
      if (sp) sp.remove();
      btn.disabled = !!(S.dlg && S.dlg.busy);
    });
  }

  // 앱 안 탐색기: 열린 대화 상자 위에 겹치는 두 번째 오버레이. 줄을 누르면 들어가고 [이 폴더 선택]이 onPick(path, allowed).
  // ret = 닫을 때 초점을 돌려줄 버튼 / The in-app explorer: a second overlay above the open dialog. A row click enters it;
  // [Select this folder] calls onPick(path, allowed); ret = the button that gets the focus back on close
  function openBrowse(start, onPick, ret) {
    if (!S.on) return;
    closeBrowse(true);
    const ov = document.createElement('div');
    ov.className = 'ai365-ag-ov ai365-ag-ov2';
    ov.setAttribute('data-ag-ov', 'browse');
    ov.innerHTML = '<div class="ai365-ag-dlg ai365-ag-bdlg" role="dialog" aria-modal="true" aria-labelledby="ai365AgBrT">'
      + '<h3 id="ai365AgBrT">' + E(T('폴더 고르기')) + '</h3>'
      + '<nav class="ai365-ag-bcrumbs" data-ag-bcrumbs aria-label="' + E(T('폴더 고르기')) + '"></nav>'
      + '<div class="ai365-ag-blist" data-ag-blist></div>'
      + '<div class="acts"><button type="button" class="ai365-ag-btn" data-ag="browse-up">' + IC.up + E(T('위로')) + '</button><span class="sp"></span>'
      + '<button type="button" class="ai365-ag-btn" data-ag="browse-cancel">' + E(T('취소')) + '</button>'
      + '<button type="button" class="ai365-ag-btn pri" data-ag="browse-ok">' + E(T('이 폴더 선택')) + '</button></div></div>';
    document.body.appendChild(ov);
    const b = { el: ov, onPick: onPick, data: null, loading: false, err: '', tok: 0, ret: ret || document.activeElement };
    S.browse = b;
    ov.addEventListener('mousedown', function (e) { if (e.target === ov) closeBrowse(); });   // 바깥 = 탐색기만 닫는다 / outside closes the explorer only
    ov.addEventListener('click', onBrowseClick);
    loadBrowse(start || '', true);
  }
  function closeBrowse(quiet) {
    const b = S.browse;
    if (!b) return;
    S.browse = null;
    b.el.remove();
    if (!quiet && b.ret && b.ret.isConnected) { try { b.ret.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  // fallback = 시작 경로를 못 열면(밖 · 없음) 처음 목록으로 / fallback: when the start path fails (outside, missing), go to the top list
  function loadBrowse(path, fallback) {
    const b = S.browse;
    if (!b) return;
    const my = ++b.tok;
    b.loading = true; b.err = '';
    paintBrowse();
    api(BASE + '/browse' + qs({ path: path || '' })).then(function (d) {
      if (S.browse !== b || my !== b.tok) return;
      b.loading = false; b.data = d || { path: '', entries: [] };
      paintBrowse(); focusBrowse(b);
    }).catch(function (err) {
      if (S.browse !== b || my !== b.tok) return;
      if (fallback && path) { loadBrowse('', false); return; }
      b.loading = false; b.err = err.message || T('폴더를 불러오지 못했습니다');
      paintBrowse(); focusBrowse(b);
    });
  }
  // 초점이 탐색기 밖이거나(처음 열 때) 다시 그린 줄과 함께 사라졌으면 첫 줄(없으면 [이 폴더 선택] · [취소])로: 키보드로도 이어서 고른다
  // When the focus is outside the explorer (first open) or went with the repainted rows, move it to the first row (else Select or
  // Cancel) so the keyboard can keep going
  function focusBrowse(b) {
    const a = document.activeElement;
    if (a && a.isConnected && b.el.contains(a)) return;
    const f = b.el.querySelector('.ai365-ag-brow') || b.el.querySelector('[data-ag="browse-ok"]:not(:disabled)') || b.el.querySelector('[data-ag="browse-cancel"]');
    try { f.focus(); } catch (e) { /* 무시 / ignore */ }
  }
  function browseRow(x, icon) {
    return '<button type="button" class="ai365-ag-brow" data-ag-bdir="' + E(x.path) + '" title="' + E(x.path) + '" data-i18n-skip>' + icon + '<span class="nm">' + E(x.name || x.path) + '</span></button>';
  }
  function paintBrowse() {
    const b = S.browse;
    if (!b) return;
    const d = b.data, path = (d && d.path) || '', top = !path;
    const crumbs = b.el.querySelector('[data-ag-bcrumbs]'), list = b.el.querySelector('[data-ag-blist]');
    crumbs.innerHTML = '<button type="button" class="ai365-ag-bc' + (top ? ' on' : '') + '" data-ag-bcrumb="" title="' + E(T('처음으로')) + '" aria-label="' + E(T('처음으로')) + '">' + IC.home + '</button>'
      + ((d && d.crumbs) || []).map(function (c, i, all) {
        return '<span class="ai365-ag-bsep" aria-hidden="true">' + IC.chevR + '</span><button type="button" class="ai365-ag-bc' + (i === all.length - 1 ? ' on' : '') + '" data-ag-bcrumb="' + E(c.path) + '" title="' + E(c.path) + '" data-i18n-skip>' + E(c.name || c.path) + '</button>';
      }).join('');
    let body = '';
    if (b.err) body = '<div class="ai365-ag-bnote bad" data-i18n-skip>' + E(errT(b.err)) + '</div>';
    else if (!d) body = '<div class="ai365-ag-bnote">' + E(T('불러오는 중…')) + '</div>';
    else if (top) {
      const entries = d.entries || [], drives = d.drives || [];
      body = (entries.length ? '<div class="ai365-ag-bgrp">' + E(T('허용 폴더')) + '</div>' + entries.map(function (x) { return browseRow(x, IC.folder); }).join('') : '')
        + (drives.length ? '<div class="ai365-ag-bgrp">' + E(T('드라이브')) + '</div>' + drives.map(function (x) { return browseRow(x, IC.drive); }).join('') : '');
      if (!body) body = '<div class="ai365-ag-bnote">' + E(T('허용 폴더가 없으면 세션을 만들 수 없습니다.')) + '</div>';   // 허용 폴더도 드라이브도 없음 / neither allowed folders nor drives
    } else {
      const entries = d.entries || [];
      body = entries.length ? entries.map(function (x) { return browseRow(x, IC.folder); }).join('') : '<div class="ai365-ag-bnote">' + E(T('하위 폴더가 없습니다')) + '</div>';
      if (d.truncated) body += '<div class="ai365-ag-bnote">' + E(T('폴더가 많아 500개까지만 보여 줍니다')) + '</div>';
    }
    list.innerHTML = body;
    list.scrollTop = 0;
    list.setAttribute('aria-busy', b.loading ? 'true' : 'false');
    const up = b.el.querySelector('[data-ag="browse-up"]'), ok = b.el.querySelector('[data-ag="browse-ok"]');
    up.disabled = top;
    ok.disabled = top || b.loading || !!b.err;
  }
  function onBrowseClick(e) {
    const b = S.browse;
    if (!b) return;
    let t;
    if ((t = e.target.closest('[data-ag-bdir]'))) { loadBrowse(t.getAttribute('data-ag-bdir')); return; }
    if ((t = e.target.closest('[data-ag-bcrumb]'))) { loadBrowse(t.getAttribute('data-ag-bcrumb')); return; }
    if (!(t = e.target.closest('[data-ag]')) || t.disabled) return;
    const ag = t.getAttribute('data-ag');
    if (ag === 'browse-up') { if (b.data && b.data.path) loadBrowse(b.data.parent || ''); }
    else if (ag === 'browse-cancel') closeBrowse();
    else if (ag === 'browse-ok') {
      const p = b.data && b.data.path;
      if (!p) return;
      const fn = b.onPick, ok = b.data.allowed !== false;
      closeBrowse();
      if (fn) fn(String(p), ok);
    }
  }

  // 세션 메뉴 "추가 폴더…": 지금 extra_folders 를 고치는 대화 상자([찾아보기…] · 서버 폴더에서 고르기 · [삭제] → [저장] = PATCH)
  // The session menu's "Extra folders…": a dialog editing extra_folders ([Browse…], pick from server folders, [Delete] → [Save] = PATCH)
  function openFoldersDialog() {
    const c = S.cur;
    if (!c || !S.picker || S.sessLoading || S.sessErr) return;   // 전체 세션을 읽기 전(목록의 가벼운 모양)에는 열지 않는다 / not before the full session is loaded
    const draft = (c.extra_folders || []).slice(), sid = c.id;
    const rows = function () {
      return draft.length ? draft.map(function (f, i) {
        return '<div class="ai365-ag-xrow" data-ag-xf="' + i + '"><code title="' + E(f) + '" data-i18n-skip>' + E(f) + '</code>'
          + '<button type="button" class="ai365-ag-btn sm" data-ag-xfrm="' + i + '">' + E(T('삭제')) + '</button></div>';
      }).join('') : '<div class="ai365-ag-xnone">' + E(T('추가 폴더가 없습니다')) + '</div>';
    };
    const d = openDialog('folders', '<h3 id="ai365AgDlgT">' + E(T('추가 폴더')) + '</h3>'
      + '<p class="ds">' + E(T('에이전트가 작업 폴더 밖에서도 읽고 고칠 수 있는 폴더입니다. 허용 폴더 안에서만 고를 수 있습니다.')) + '</p>'
      + '<div class="ai365-ag-xlist" data-ag-xlist>' + rows() + '</div>'
      + '<div class="ai365-ag-fsub mid"><button type="button" class="ai365-ag-btn sm" data-ag="pick">' + IC.plus + E(T('찾아보기…')) + '</button>'
      + '<button type="button" class="ai365-ag-link" data-ag="browse">' + E(T('서버 폴더에서 고르기')) + '</button></div>'
      + '<div class="ai365-ag-pickhint" data-ag-pickhint role="status" hidden></div>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>' + actsHtml('저장'), function (dd) {
      if (!S.cur || S.cur.id !== sid) { closeDialog(); return; }
      dlgErr(dd, ''); dlgBusy(dd, true);
      patch({ extra_folders: draft.slice() }, true).then(function () { if (S.dlg === dd) closeDialog(); })
        .catch(function (err) { if (S.dlg === dd) { dlgBusy(dd, false); dlgErr(dd, err.message); } });
    }, function (e, dd) {
      if (dd.busy) return;
      const hint = dd.el.querySelector('[data-ag-pickhint]'), list = dd.el.querySelector('[data-ag-xlist]');
      let t;
      if ((t = e.target.closest('[data-ag-xfrm]'))) {
        draft.splice(Number(t.getAttribute('data-ag-xfrm')), 1);
        list.innerHTML = rows(); setHint(hint, '');
        return;
      }
      if (!(t = e.target.closest('[data-ag="pick"], [data-ag="browse"]')) || t.disabled) return;
      // 허용 폴더 밖 · 이미 있는 폴더는 넣지 않고 안내한다(밖은 저장 때 서버도 422) / outside or duplicate folders are refused with a note (the server answers 422 for outside ones too)
      const add = function (p, ok) {
        if (S.dlg !== dd) return;
        if (!ok) { setHint(hint, '허용 폴더 밖입니다. 관리 센터 › Agentic 설정에서 추가하세요', true); return; }
        if (draft.some(function (f) { return folderKey(f) === folderKey(p); })) { setHint(hint, '이미 목록에 있는 폴더입니다', true); return; }
        draft.push(p);
        list.innerHTML = rows(); setHint(hint, ''); dlgErr(dd, '');
      };
      const browse = function () { openBrowse(c.folder || '', add, t); };
      if (t.getAttribute('data-ag') === 'browse') browse();
      else pickFolder(dd, t, hint, c.folder || '', T('추가 폴더 선택'), add, browse);
    });
    const pb = d.el.querySelector('[data-ag="pick"]');   // 입력칸이 없으니 [찾아보기…]에 초점 / no field here, so focus [Browse…]
    if (pb) { try { pb.focus(); } catch (e) { /* 무시 / ignore */ } }
  }

  function openRenameDialog() {
    const c = S.cur;
    if (!c) return;
    openDialog('rename', '<h3 id="ai365AgDlgT">' + E(T('세션 이름 바꾸기')) + '</h3>'
      + '<label class="ai365-ag-fld"><span>' + E(T('제목')) + '</span><input class="ai365-ag-in" data-ag-f="title" value="' + E(c.title || titleOf(c)) + '" autocomplete="off" data-i18n-skip></label>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>' + actsHtml('저장'), function (d) {
      const inp = d.el.querySelector('[data-ag-f="title"]'), title = inp ? inp.value.trim() : '';
      if (!title) { dlgErr(d, T('이름을 적어 주세요')); return; }
      dlgErr(d, ''); dlgBusy(d, true);
      patch({ title: title }, true).then(function () { if (S.dlg === d) closeDialog(); })
        .catch(function (err) { if (S.dlg === d) { dlgBusy(d, false); dlgErr(d, err.message); } });
    });
  }

  function openDeleteDialog() {
    const c = S.cur;
    if (!c) return;
    openDialog('delete', '<h3 id="ai365AgDlgT">' + E(T('세션 삭제')) + '</h3>'
      + '<p class="ds">' + E(T('이 세션을 삭제할까요? 트랜스크립트도 함께 지워집니다.')) + (isBusy() ? ' ' + E(T('실행 중이면 먼저 중단합니다.')) : '') + '</p>'
      + '<div class="ai365-ag-dname" data-i18n-skip>' + E(titleOf(c)) + '</div>'
      + '<div class="ai365-ag-derr" role="alert" hidden></div>' + actsHtml('삭제', 'danger'), function (d) {
      const sid = c.id;
      dlgErr(d, ''); dlgBusy(d, true);
      api(sessUrl(sid) + qs(), 'DELETE').then(function () {
        if (S.dlg === d) closeDialog();
        if (!S.on) return;
        S.sessions = S.sessions.filter(function (s) { return s.id !== sid; });
        if (isBrowser(c)) { delete S.fs[sid]; idbDel(sid); }   // 그 세션의 폴더 핸들도 지운다 / drop that session's folder handle too
        S.hist = S.hist.filter(function (h) { return h !== sid; });
        S.hpos = S.hist.length - 1;
        if (lastId() === sid) saveLast('');
        say(T('세션을 삭제했습니다.'));
        if (S.cur && S.cur.id === sid) {
          if (S.sessions[0]) openSession(S.sessions[0].id);
          else { closeStream(); stopTaskPoll(); S.cur = null; S.git = null; S.tree = null; S.viewer = null; S.tasks = []; resetTranscript(); renderAll(); }
        } else { renderSideList(); renderHead(); }
        ensureListPoll();
      }).catch(function (err) { if (S.dlg === d) { dlgBusy(d, false); dlgErr(d, err.message); } });
    });
  }

  /* ── 5차(2026-12-26, 계약 5 F): 에이전트 배포 대화 상자 [data-ag-ov="deploy"] / the agent deploy dialog ──
     1) 묶음: POST /api/agents/bundles {session_id}. local = 서버가 폴더를 복사한다. browser = 빈 묶음을 받은 뒤 이 화면이 폴더를 훑어
        PUT /api/agents/bundles/{id}/files?path=…(본문 = 바이트)로 올리고, 다 올린 뒤 GET /api/agents/bundles/{id} 로 들어간 파일 목록을 받는다.
        서버와 같은 규칙으로 먼저 거른다(app/agents_store.py 의 제외 폴더 · 비밀 폴더 · 비밀 파일 · 시험 파일 규칙 = 아래 depDirWhy · depFileWhy,
        하나 5MB · 전체 30MB · 300개; 이름은 대소문자 무시; 비밀 파일은 서버로 보내지 않는다; .ai365/agent.json 은 연결 표식이라 넣지 않는다).
        진행 '파일 12 / 40', [들어가는 파일 보기] · 거른 파일 수와 이유 보기, 지시문 파일이 없다는 등의 경고 줄(warnings).
     2) POST /api/agents/draft → 양식(이름 · 설명 · 버튼 목록 · 도구 · 폴더 필요 여부 · 연결 도구 · 코드 실행 · 다시 배포면 변경 메모).
     3) [써 보기] = POST /preview → AI Agent 화면의 그 대화(써 보기 표시), [배포] = POST /deploy → 토스트 '배포했습니다' + 끝 화면의
        [AI Agent 에서 보기](앱 토스트에는 버튼 자리가 없어 버튼은 대화 상자 끝 화면에 둔다). 발치(버튼 줄)는 대화 상자 아래에 붙어 늘 보인다.
     4) 이미 배포된 폴더(linked_agent; browser 세션은 이 화면이 폴더의 .ai365/agent.json 을 읽어 GET /api/agents/{id} 로 내 것인지 본다):
        위쪽 '지금 n판 · 배포 중/내림' + 탭 [배포 | 버전]. 버전 = 판 목록 + 옛 판 [이 판으로 되돌리기] · 새 판 [이 판으로 바꾸기](확인 뒤
        POST /rollback) + [배포 내리기] · [다시 올리기](POST /status).
     preview · deploy 뒤 browser 세션은 폴더 핸들로 .ai365/agent.json 을 적는다(쓰기 권한이 없거나 실패하면 조용히 건너뜀, local 은 서버가
     적는다). 써 보기한 {agentId, manifest} 는 이 탭 메모리(S.depMemo)에 폴더(세션 + 폴더 이름)별로 두고, 연결된 에이전트가 같을 때만 고친 양식을
     이어 쓴다. 배포 · 되돌리기가 끝나면 지우고, 가리키는 에이전트가 지워졌거나(404) 남의 것이면 버린다(수정 라운드 2026-12-27 M2 · L4).
     요청 중에는 바깥 클릭 · Esc 로 닫히지 않고, 양식을 고친 뒤 닫으려 하면 확인을 묻는다(L3).
     1) Bundle: POST /api/agents/bundles {session_id}. local = the server copies the folder. browser = an empty bundle, then this view
        walks the folder and uploads with PUT /api/agents/bundles/{id}/files?path=… (body = bytes), then GET /api/agents/bundles/{id}
        returns the included list. Filtered first by the server's rules (the excluded-folder, secret-folder, secret-file and test-file
        rules of app/agents_store.py = depDirWhy and depFileWhy below; 5 MB each, 30 MB and 300 files in all; names case-insensitive;
        secrets never leave the PC; .ai365/agent.json is only the link marker and stays out). Progress 'Files 12 / 40', [Show included files], the skipped files with
        reasons, and warning lines (warnings, such as a missing instruction file).
     2) POST /api/agents/draft → the form (name, description, buttons, tools, folder requirement, connectors, code run, a change note on a re-deploy).
     3) [Try it] = POST /preview → that conversation in the AI Agent view (marked as a trial); [Deploy] = POST /deploy → the toast
        'Deployed' and [View in AI Agent] on the dialog's done screen. The footer (button row) is pinned to the dialog's bottom.
     4) An already deployed folder (linked_agent; for a browser session this view reads the folder's .ai365/agent.json and asks GET
        /api/agents/{id} whether it is mine): 'Version n · Live/Unpublished' on top and the tabs [Deploy | Version]; versions list each
        version with [Roll back to this version] (older) or [Switch to this version] (newer), confirmed before POST /rollback, plus
        [Unpublish] / [Publish again] (POST /status).
     After preview and deploy a browser session writes .ai365/agent.json through its handle (quietly skipped without write access or on a
     failure; the server writes it for local sessions). A tried {agentId, manifest} stays in this tab's memory (S.depMemo) per folder
     (session plus folder name) and refills the form only for the same linked agent; deploy and rollback clear it, and it is dropped when
     its agent is gone (404) or someone else's (fix round 2026-12-27 M2, L4). While a request runs, an outside click or Esc never closes
     the dialog, and closing an edited form asks first (L3). */
  const AGENTS = '/api/agents';
  /* 거르는 규칙(6차 마무리, 2026-12-27): app/agents_store.py 와 같은 표 · 같은 순서다(서버가 바뀌면 함께 바꾼다). 폴더 = SKIP_DIRS · SECRET_DIRS ·
     시험 산출물(_dir_reason), 파일 = 시험 파일 → 비밀 파일(이름 · 앞머리 · 확장자 · 앞머리와 끝) · 경로 끝(_file_check · skip_reason). 이름은
     파이썬 casefold 처럼(소문자 + ß · ſ · 합자), 시험 파일 경로는 lower 처럼 견준다. 링크 · 서버 데이터 폴더는 서버만 안다.
     The filter rules (phase 6 wrap-up): the same tables in the same order as app/agents_store.py (change both together). Folders =
     SKIP_DIRS, SECRET_DIRS and test outputs (_dir_reason); files = test files, then secret files (names, heads, extensions, head-and-tail
     pairs) and path tails (_file_check, skip_reason). Names compare like Python's casefold (lower case plus ß, ſ and ligatures), test
     paths like lower. Links and the server data folder are known to the server only. */
  const DEP_SECRET = '비밀 파일은 넣지 않습니다', DEP_EXCLUDED = '제외 폴더';
  const DEP_TEST_SKIP = '시험 파일은 넣지 않습니다';   // = REASON_TEST(6차 G 후속, 종전 '시험 결과는 넣지 않습니다') / the server's REASON_TEST
  const DEP_SKIP_DIRS = { '.git': 1, node_modules: 1, '.venv': 1, __pycache__: 1 };
  const DEP_SECRET_DIRS = { '.ssh': 1, '.aws': 1, '.gnupg': 1, '.env': 1, '.azure': 1, '.kube': 1 };
  const DEP_SECRET_NAMES = { '.npmrc': 1, '.pypirc': 1, '.netrc': 1, '_netrc': 1, '.git-credentials': 1, '.pgpass': 1, '.my.cnf': 1, '.htpasswd': 1, 'token.json': 1 };
  const DEP_SECRET_HEADS = ['.env', 'id_rsa', 'id_ed25519', 'id_ecdsa', 'id_dsa', 'credentials', 'secrets.'];
  const DEP_SECRET_EXTS = ['.pem', '.key', '.pfx', '.p12', '.jks', '.kdbx', '.keystore', '.ppk', '.p8'];
  const DEP_SECRET_WRAPS = [['service-account', '.json'], ['service_account', '.json'], ['serviceaccount', '.json'], ['client_secret', '.json'],
    ['', '-credentials.json'], ['', '_credentials.json']];   // [앞머리, 끝] / [head, tail]
  const DEP_SECRET_PATHS = ['.docker/config.json'];         // 경로 끝(그 폴더의 다른 파일은 그대로) / path tails (other files there stay)
  const DEP_TEST_DIR = '.ai365/test-output', DEP_TEST_FILES = ['.ai365/test-result.json', '.ai365/tests.json'];
  const DEP_LINK_FILE = '.ai365/agent.json';
  const FOLD = { '\u00df': 'ss', '\u017f': 's', '\ufb00': 'ff', '\ufb01': 'fi', '\ufb02': 'fl', '\ufb03': 'ffi', '\ufb04': 'ffl', '\ufb05': 'st', '\ufb06': 'st' };
  function fold(s) { return String(s || '').toLowerCase().replace(/[\u00df\u017f\ufb00-\ufb06]/g, function (c) { return FOLD[c]; }); }
  function endsWith(s, t) { return s.length >= t.length && s.slice(s.length - t.length) === t; }
  // 시험 파일인가(is_test_output): .ai365/test-output 과 그 아래 · test-result.json · tests.json / a test file (is_test_output)
  function depIsTest(rel) {
    const low = String(rel || '').toLowerCase().replace(/\/+$/, '');
    return DEP_TEST_FILES.indexOf(low) >= 0 || low === DEP_TEST_DIR || low.indexOf(DEP_TEST_DIR + '/') === 0;
  }
  function depSecretFile(name) {   // secret_file
    const n = fold(name);
    return own(DEP_SECRET_NAMES, n) || DEP_SECRET_HEADS.some(function (h) { return n.indexOf(h) === 0; })
      || DEP_SECRET_EXTS.some(function (x) { return endsWith(n, x); })
      || DEP_SECRET_WRAPS.some(function (w) { return n.indexOf(w[0]) === 0 && endsWith(n, w[1]); });
  }
  function depSecretPath(rel) { const low = fold(rel); return DEP_SECRET_PATHS.some(function (p) { return low === p || endsWith(low, '/' + p); }); }   // secret_path
  // 폴더 하나를 거르는 이유(없으면 '') = _dir_reason 의 이름 규칙 / why one folder is skipped ('' when kept) = _dir_reason's name rules
  function depDirWhy(name, rel) {
    const k = fold(name);
    if (own(DEP_SKIP_DIRS, k)) return DEP_EXCLUDED;
    if (own(DEP_SECRET_DIRS, k)) return DEP_SECRET;
    return depIsTest(rel) ? DEP_TEST_SKIP : '';
  }
  // 파일 하나를 거르는 이유(없으면 '') = skip_reason(시험 → 폴더 조각의 제외 · 비밀 → 비밀 파일 · 경로 끝, 서버의 put_file 이 쓰는 규칙) / why
  // one file is skipped ('' when kept) = skip_reason (test, folder pieces excluded or secret, secret file, path tail; what put_file applies)
  function depFileWhy(rel) {
    rel = String(rel || '');
    if (depIsTest(rel)) return DEP_TEST_SKIP;
    const parts = rel.split('/');
    for (let i = 0; i < parts.length - 1; i++) {
      const k = fold(parts[i]);
      if (own(DEP_SKIP_DIRS, k)) return DEP_EXCLUDED;
      if (own(DEP_SECRET_DIRS, k)) return DEP_SECRET;
    }
    return depSecretFile(parts[parts.length - 1]) || depSecretPath(rel) ? DEP_SECRET : '';
  }
  const DEP_FILE_MAX = 5 * 1024 * 1024, DEP_TOTAL_MAX = 30 * 1024 * 1024, DEP_COUNT_MAX = 300, DEP_SCAN_MAX = 2000, DEP_PAR = 4, DEP_SKIP_ROWS = 100, DEP_INC_ROWS = 300;
  const DEP_NAME_MAX = 40, DEP_DESC_MAX = 200, DEP_BTN_MAX = 8, DEP_LABEL_MAX = 20, DEP_PROMPT_MAX = 1000, DEP_NOTE_MAX = 200;
  const DEP_FOLDER = ['none', 'optional', 'required'];
  const DEP_FOLDER_LABEL = { none: '필요 없음', optional: '열 수 있음', required: '꼭 필요' };
  // 판 확인 버튼의 [한국어, 영어](전역 사전의 '되돌리기' 는 다른 모듈이 먼저 'Undo' 로 넣어 두므로 자기 짝을 쓴다, L8)
  // [KO, EN] of the version confirm buttons (another module registers the global '되돌리기' as 'Undo' first, so these pairs stand alone, L8)
  const DEP_WORD = { back: ['되돌리기', 'Roll back'], fwd: ['바꾸기', 'Switch'] };
  function word(p) { return p[isEn() ? 1 : 0]; }
  function toastOk(msg) { if (msg && typeof toast === 'function') toast(msg, 'ok'); }
  function depMine(dep, d) { return !!(dep && d && S.dep === dep && S.dlg === d && d.kind === 'deploy'); }
  function depFocus(sel) { const el = S.dlg && S.dlg.el.querySelector(sel); if (el) { try { el.focus(); } catch (e) { /* 무시 / ignore */ } } }
  // 내 컴퓨터 폴더 세션의 폴더 상태(안내 줄 상태와 같은 낱말, '' = 준비됨) / a browser session's folder state (the bar's words; '' = ready)
  function depFsState(dep) { const f = S.fs[dep.sid]; if (!f || !f.handle) return 'nohandle'; return f.perm === 'granted' ? '' : (f.perm === 'denied' ? 'denied' : 'prompt'); }
  function depLinkOf(x) {
    return x && x.id ? { id: String(x.id), name: String(x.name || ''), status: String(x.status || ''),
      current_version: Number(x.current_version !== undefined && x.current_version !== null ? x.current_version : x.version) || 0 } : null;
  }
  function depLinkFrom(dep, a) { const l = depLinkOf(a); if (l) dep.linked = l; }
  // 써 보기 기억: 폴더(세션 + 폴더 이름)에 묶는다 / the trial memory, bound to the folder (session plus folder name)
  function memoKey(dep) { return dep.sid + '\n' + dep.folder; }
  function memoOf(dep) { return S.depMemo[memoKey(dep)] || null; }
  function memoDrop(dep) { delete S.depMemo[memoKey(dep)]; }
  function depAgentId(dep) { const m = memoOf(dep); return dep.linked ? dep.linked.id : ((m && m.agentId) || ''); }
  // 서버의 경고(지시문 파일이 없다 등, 5차 덧붙임 X1)를 겹치지 않게 모은다 / gather the server's warnings without repeats (addendum X1)
  function depWarn(dep, list) {
    (Array.isArray(list) ? list : []).forEach(function (w) { const s = String(w || '').trim(); if (s && dep.warnings.indexOf(s) < 0) dep.warnings.push(s); });
  }
  // 들어간 파일 [{path, bytes}](경로순, 300개까지) / the included files, by path, up to 300
  function depIncluded(list) {
    return (Array.isArray(list) ? list : []).filter(function (x) { return x && typeof x === 'object' && x.path; })
      .map(function (x) { return { path: String(x.path), bytes: Number(x.bytes) || 0 }; })
      .sort(function (a, b) { return a.path < b.path ? -1 : (a.path > b.path ? 1 : 0); }).slice(0, DEP_INC_ROWS);
  }
  // 거른 이유: 화면의 것과 서버의 통일 문구는 사전으로, '그 밖 n개' 는 숫자를 채워서 / skip reasons: ours and the server's unified wording go through the dictionary; 'n more' fills its number
  function depReason(s) {
    const m = !s.ko && /^그 밖 (\d+)개$/.exec(s.reason);
    return m ? fmtT('그 밖 {n}개', { n: m[1] }) : noteT(s.reason);   // 6차 마무리: 서버 글(SRV_PAT)도 / phase 6 wrap-up: server text too
  }

  function depOpen() {
    const c = S.cur;
    if (!S.on || !c || !feat('agents') || isBusy() || S.sessLoading || S.sessErr) return;
    // 확인(onOk)은 두지 않는다: 입력칸의 Enter 가 배포하지 않게 / no onOk, so Enter in a field never deploys
    const d = openDialog('deploy', '<div class="ai365-ag-dep" data-ag-dep></div>', null, depClick);
    const box = d.el.querySelector('.ai365-ag-dlg');
    box.classList.add('ai365-ag-ddlg');
    box.setAttribute('tabindex', '-1');
    d.guard = depGuard;
    S.dep = { sid: c.id, browser: isBrowser(c), title: titleOf(c), folder: c.folder || '', step: 'bundle', up: null, upGen: 0, bundle: null, linked: null, form: null,
      note: '', conns: null, tab: 'deploy', versions: null, vErr: '', vLoading: false, err: '', errStep: '', errFs: '', confirm: null, result: null,
      showSkip: false, showInc: false, included: null, warnings: [], dirty: false, busy: '',
      // 6차 F: 두 단계(깃발 file_pick) · 고르기 모델 · 고른 목록(묶음에 넣은 것) · 시험 결과(undefined = 모름)
      // Phase 6 F: two steps (flag file_pick), the pick model, the chosen list (what went into the bundle), the test result (undefined = unknown)
      wizard: feat('file_pick'), pick: null, include: null, test: undefined };
    d.el.addEventListener('input', depInput);
    d.el.addEventListener('change', depInput);
    try { box.focus(); } catch (e) { /* 무시 / ignore */ }
    if (S.dep.wizard) depScan(); else depBundle();
  }
  // 닫아도 되나(L3): 요청 중엔 안 된다, 묶음 · 양식 준비 중엔 [취소]로만, 고친 양식은 확인 뒤에 / may it close (L3): never during a request,
  // only via [Cancel] while bundling or drafting, an edited form after a confirmation
  function depGuard(how) {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d) return true;
    if (d.busy) return false;
    if ((dep.step === 'scan' || dep.step === 'bundle' || dep.step === 'draft') && how !== 'cancel') return false;   // 6차: 훑는 중도 / phase 6: scanning too
    // 고친 양식은 ① 로 돌아가 있어도 지킨다(6차) / an edited form is kept even back on step 1 (phase 6)
    if (dep.dirty && dep.form && (dep.step === 'form' || dep.step === 'pick') && !window.confirm(T('고친 내용이 사라집니다. 닫을까요?'))) return false;
    return true;
  }
  function depFail(step, msg) {
    const dep = S.dep;
    if (!dep) return;
    dep.step = 'error'; dep.errStep = step; dep.err = msg || SERVER_FAIL;
    depPaint();
    depFocus('[data-ag="dep-fs"], [data-ag="dep-retry"], [data-ag-dlg="cancel"]');
  }
  // 1) 묶음 만들기(+ browser 면 올리기) → 연결된 내 에이전트 찾기 → 2) draft / 1) the bundle (plus the upload for a browser session) → the linked agent → 2) draft
  function depBundle() {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d) return;
    // 세대 표식: 다시 시도하면 앞선 묶음 · 올리기의 늦은 응답과 작업자는 아무것도 바꾸지 않는다(M3)
    // The generation mark: after a retry, late answers and workers of the earlier bundle and upload change nothing (M3)
    const gen = ++dep.upGen, live = function () { return gen === dep.upGen && depMine(dep, d); };
    dep.step = 'bundle'; dep.err = ''; dep.errFs = ''; dep.up = null; dep.bundle = null; dep.included = null; dep.warnings = [];
    if (dep.browser) {   // 폴더가 열려 있어야 훑는다(안내 줄과 같은 문구 · 버튼) / the folder must be open to walk (the bar's wording and buttons)
      if (!fsAvail()) { dep.errFs = 'off'; depFail('bundle', T(S.fsOk ? FS_OFF : FS_NO)); return; }
      const fst = depFsState(dep);
      if (fst) { dep.errFs = fst; depFail('bundle', fmtT(FS_BAR[fst][0], { name: dep.folder })); return; }
    }
    depPaint();
    // 6차 F: 두 단계면 고른 목록을 include 로(local), browser 는 고른 파일만 올린다(depUpload) / phase 6 F: with two steps the chosen
    // list goes as include (local); a browser session uploads only the chosen files (depUpload)
    const body = { session_id: dep.sid };
    if (dep.wizard && !dep.browser && Array.isArray(dep.include)) body.include = dep.include.slice();
    api(AGENTS + '/bundles', 'POST', withActing(body)).then(function (b) {
      if (!live()) return false;
      if (!b || !b.bundle_id) throw new Error(SERVER_FAIL);
      dep.bundle = { id: String(b.bundle_id), files: Number(b.files) || 0, bytes: Number(b.bytes) || 0,
        skipped: Array.isArray(b.skipped) ? b.skipped.filter(function (x) { return x && typeof x === 'object'; }).map(function (x) { return { path: String(x.path || ''), reason: String(x.reason || ''), ko: false }; }) : [] };
      if (Array.isArray(b.included)) dep.included = depIncluded(b.included);
      depWarn(dep, b.warnings);
      // 6차: 두 단계면 ① 의 훑기가 찾은 연결을 묶음 응답이 비워도 지킨다 / phase 6: with two steps the link step 1's scan found survives a bundle answer without one
      dep.linked = depLinkOf(b.linked_agent) || (dep.wizard ? dep.linked : null);
      return dep.browser ? depUpload(dep, d, gen) : true;
    }).then(function (ok) {
      if (!ok || !live()) return false;
      return dep.linked ? true : depFindLinked(dep, d);
    }).then(function (ok) {
      if (ok && live()) depDraft(false);
    }).catch(function (err) {
      if (!live()) return;
      if (err && err.fsCode === 'denied') {   // 훑다가 권한이 풀렸다 → 안내 줄도 다시 확인 / the permission went while walking → re-check the bar too
        fsRecheck(dep.sid);
        dep.errFs = depFsState(dep) || 'denied';
        depFail('bundle', fmtT(FS_BAR[dep.errFs][0], { name: dep.folder }));
        return;
      }
      depFail('bundle', err && err.message);
    });
  }
  // 상한에 걸려도 남길 순서: .ai365/agent.md → AGENTS.md → AI365.md → .ai365/ → 나머지(경로순) / the order kept under the caps
  function depRank(rel) {
    const r = rel.toLowerCase();
    return r === '.ai365/agent.md' ? 0 : (r === 'agents.md' ? 1 : (r === 'ai365.md' ? 2 : (r.indexOf('.ai365/') === 0 ? 3 : 4)));
  }
  function depOrder(a, b) {
    const x = depRank(a.rel), y = depRank(b.rel);
    if (x !== y) return x - y;
    const p = a.rel.toLowerCase(), q = b.rel.toLowerCase();
    return p < q ? -1 : (p > q ? 1 : 0);
  }
  // 묶음 훑기: .ai365 를 먼저(훑기 상한 2,000개에 걸려도 지시문 · 스킬이 들어가게), 제외 · 비밀 폴더와 시험 산출물 폴더(.ai365/test-output,
  // 6차 마무리: 그 아래 파일은 2,000개 상한에 세지 않는다)는 들어가지 않고 거른 파일에 한 줄 / The bundle walk: .ai365 first (so
  // instructions and skills make it past the 2,000-file scan cap); excluded and secret folders and the test-output folder (phase 6
  // wrap-up: its files never count toward the 2,000 cap) are not entered and get one skipped row
  async function depCollect(root, out, st) {
    let ai = null;
    try { await fsEach(root, function (n, h) { if (h.kind === 'directory' && n.toLowerCase() === '.ai365') { ai = [n, h]; return false; } return true; }); }
    catch (e) { if (fsDenied(e)) throw fsMap(e); }
    if (ai) await depWalk(ai[1], ai[0] + '/', out, st, '');
    if (!st.capped) await depWalk(root, '', out, st, ai ? ai[0] : '');
  }
  async function depWalk(dir, prefix, out, st, skipName) {
    const subs = [];
    try {
      await fsEach(dir, function (n, h) {
        if (h.kind === 'directory') {
          if (skipName && n === skipName) return true;   // 먼저 훑은 .ai365 / the .ai365 walked first
          const why = depDirWhy(n, prefix + n);
          if (why) { st.skipped.push({ path: prefix + n + '/', reason: why, ko: true }); return true; }
          subs.push([n, h]);
          return true;
        }
        if (out.length >= DEP_SCAN_MAX) { st.capped = true; return false; }
        out.push({ rel: prefix + n, h: h });
        return true;
      });
    } catch (e) { if (fsDenied(e)) throw fsMap(e); return; }
    for (let i = 0; i < subs.length && !st.capped; i++) await depWalk(subs[i][1], prefix + subs[i][0] + '/', out, st, '');
  }
  // browser 세션의 묶음 올리기: 거르기 → 4개씩 PUT → GET 으로 들어간 목록. 파일을 못 읽거나 서버가 하나를 거절하면 '거른 파일'로, 네트워크
  // 실패만 이 단계 실패다. 작업자는 세대 표식(upGen)을 보고, 하나가 실패하거나 다시 시도하면 나머지가 멈춘다(M3)
  // A browser session's upload: filter → PUT four at a time → GET the included list. An unreadable file or one refusal becomes a skipped
  // row; only a network failure fails the step. Workers watch a generation mark (upGen): a failure or a retry stops the rest (M3)
  async function depUpload(dep, d, gen) {
    const f = S.fs[dep.sid];
    if (!f || !f.handle || f.perm !== 'granted') throw fsErr('denied', '');
    let dead = false;   // 작업자 하나가 이 단계를 실패시키면 나머지도 멈춘다 / one worker failing the step stops the rest
    const live = function () { return !dead && gen === dep.upGen && depMine(dep, d); };
    const found = [], st = { capped: false, skipped: [] };
    if (dep.wizard && dep.pick && Array.isArray(dep.include)) {   // 6차 F: ① 에서 고른 파일만(다시 훑지 않는다) / phase 6 F: only the files chosen in step 1 (no second walk)
      dep.include.forEach(function (rel) { const h = dep.pick.handles && dep.pick.handles[rel]; if (h) found.push({ rel: rel, h: h }); });
    } else await depCollect(f.handle, found, st);
    if (!live()) return false;
    found.sort(depOrder);
    const skipped = st.skipped;
    const infos = await fsPool(found, async function (x) {
      try { return { rel: x.rel, file: await x.h.getFile() }; } catch (e) { if (fsDenied(e)) throw fsMap(e); return { rel: x.rel, file: null }; }
    });
    if (!live()) return false;
    const plan = [];
    let total = 0;
    infos.forEach(function (x) {
      if (x.rel.toLowerCase() === DEP_LINK_FILE) return;   // 연결 표식은 넣지 않는다(X2) / the link marker never goes in (X2)
      // 시험 파일 · 비밀 파일(서버 규칙, 6차 마무리)은 올리지 않는다 / test and secret files (the server's rules, phase 6 wrap-up) never go up
      const why = depFileWhy(x.rel) || (!x.file ? '읽지 못함' : (x.file.size > DEP_FILE_MAX ? '5MB 초과'
        : (plan.length >= DEP_COUNT_MAX ? '300개 초과' : (total + x.file.size > DEP_TOTAL_MAX ? '전체 30MB 초과' : ''))));
      if (why) { skipped.push({ path: x.rel, reason: why, ko: true }); return; }
      plan.push(x);
      total += x.file.size;
    });
    // 상한 안내는 맨 위에(거른 목록은 100줄까지만 보인다) / the cap note goes on top (the skipped list shows 100 rows)
    if (st.capped) skipped.unshift({ path: '', reason: '파일이 많아 2,000개까지만 살펴봤습니다', ko: true });
    dep.up = { done: 0, total: plan.length };
    depProgress(dep, d);
    const url = AGENTS + '/bundles/' + encodeURIComponent(dep.bundle.id) + '/files', went = [];
    let next = 0, sent = 0, bytes = 0;
    const worker = async function () {
      while (next < plan.length) {
        if (!live()) return;
        const x = plan[next++];
        let buf = null;
        try { buf = await x.file.arrayBuffer(); } catch (e) {   // 그사이 지웠거나 잠긴 파일 = 거른 파일(서버 탓이 아니다) / deleted or locked meanwhile = skipped (not the server's fault)
          if (fsDenied(e)) { dead = true; throw fsMap(e); }
        }
        if (!live()) return;
        if (buf === null) skipped.push({ path: x.rel, reason: '읽지 못함', ko: true });
        else {
          try {
            const r = await apiBytes(url + qs({ path: x.rel }), 'PUT', buf);
            if (!live()) return;
            if (r && r.ok === false) skipped.push({ path: x.rel, reason: String(r.reason || r.detail || ''), ko: false });
            else { const n = Number(r && r.bytes) || buf.byteLength; sent += 1; bytes += n; went.push({ path: x.rel, bytes: n }); }
          } catch (e) {
            if (!e || !e.status) { dead = true; throw e; }   // 네트워크 실패 = 이 단계 실패, 다른 작업자도 멈춘다 / a network failure fails the step and stops the others
            if (!live()) return;
            skipped.push({ path: x.rel, reason: e.message, ko: false });
          }
        }
        if (!live() || !dep.up) return;
        dep.up.done = Math.min(dep.up.total, dep.up.done + 1);
        depProgress(dep, d);
      }
    };
    const ws = [];
    for (let w = 0; w < Math.min(DEP_PAR, plan.length); w++) ws.push(worker());
    await Promise.all(ws);
    if (!live()) return false;
    dep.bundle.files = sent; dep.bundle.bytes = bytes;
    dep.bundle.skipped = dep.bundle.skipped.concat(skipped);
    dep.included = depIncluded(went);
    // 서버가 센 목록(X2): 옛 서버(404) · 실패면 화면이 센 것 그대로 / the server's count (X2); ours stays on an older server (404) or a failure
    try {
      const g = await api(AGENTS + '/bundles/' + encodeURIComponent(dep.bundle.id) + qs());
      if (live() && g && typeof g === 'object') {
        if (Array.isArray(g.included)) dep.included = depIncluded(g.included);
        if (typeof g.files === 'number') dep.bundle.files = g.files;
        if (typeof g.bytes === 'number') dep.bundle.bytes = g.bytes;
        depWarn(dep, g.warnings);
      }
    } catch (e) { /* 화면이 센 것 그대로 / keep our own count */ }
    return live();
  }
  // 올리는 동안 진행 글 · 막대만 제자리에서 / while uploading, only the progress text and bar change in place
  function depProgress(dep, d) {
    if (!depMine(dep, d) || dep.step !== 'bundle' || !dep.up) return;
    const box = d.el.querySelector('[data-ag-dprog]');
    if (!box) { depPaint(); return; }
    const u = dep.up, pct = u.total ? Math.round(Math.min(u.done, u.total) * 100 / u.total) : 0;
    box.querySelector('.tx').textContent = fmtT('파일 {done} / {total}', { done: Math.min(u.done, u.total), total: u.total });
    const bar = box.querySelector('.ai365-ag-dbar');
    if (bar) { bar.setAttribute('aria-valuenow', String(pct)); bar.querySelector('i').style.width = pct + '%'; }
  }
  // browser 세션: 폴더의 .ai365/agent.json 이 가리키는 id(없으면 ''). 그 id(없으면 이 폴더에 써 보기한 id)가 내 것이면 연결,
  // 지워졌거나(404) 남의 것이면 기억을 버린다(M2) / Browser sessions: the id .ai365/agent.json points at; that id (else this folder's
  // trial id) links when it is mine, and the memory is dropped when the agent is gone (404) or someone else's (M2)
  function depReadLink(dep) {
    const f = S.fs[dep.sid];
    if (!dep.browser || !f || !f.handle || f.perm !== 'granted') return Promise.resolve('');
    return fsRead(f.handle, { path: DEP_LINK_FILE }).then(function (r) {
      let j = null;
      try { j = JSON.parse(String((r && r.text) || '')); } catch (e) { j = null; }
      const id = j && typeof j.id === 'string' ? j.id.trim() : '';
      return /^agt_[A-Za-z0-9]{4,40}$/.test(id) ? id : '';
    }, function () { return ''; });
  }
  function depFindLinked(dep, d) {
    return depReadLink(dep).then(function (id) {
      const m = memoOf(dep);
      if (id && m && m.agentId !== id) memoDrop(dep);   // 다른 에이전트의 기억 / a memory of another agent
      const fromMemo = !id && !!(m && m.agentId), want = id || (fromMemo ? m.agentId : '');
      if (!want || !depMine(dep, d)) return true;
      return api(AGENTS + '/' + encodeURIComponent(want) + qs()).then(function (r) {
        const a = r && r.agent;
        if (a && a.id && a.mine === true) dep.linked = depLinkOf(a);
        else if (fromMemo) memoDrop(dep);
        return true;
      }, function (err) {
        if (fromMemo && err && (err.status === 404 || err.status === 403)) memoDrop(dep);   // 지운 에이전트 · 남의 것 / deleted or someone else's
        return true;
      });
    });
  }
  // 2) 양식 값: 같은 에이전트로 써 보기한 양식이 있으면 그것, 아니면 서버 draft. 가리킨 에이전트가 없으면(404) 기억 · 연결을 버리고 새로(M2)
  // Form values: the trial form for the same agent, else the server draft; when the agent is gone (404) the memory and link go and it asks again (M2)
  function depDraft(noAgent) {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || !dep.bundle) return;
    dep.step = 'draft'; dep.err = '';
    depPaint();
    const agentId = noAgent ? '' : depAgentId(dep);
    Promise.all([
      api(AGENTS + '/draft', 'POST', withActing(Object.assign({ bundle_id: dep.bundle.id }, agentId ? { agent_id: agentId } : {}))),
      api(BASE + '/connectors' + qs()).catch(function () { return null; }),
    ]).then(function (res) {
      if (!depMine(dep, d)) return;
      const r = res[0] || {}, m = memoOf(dep);
      // 6차 F: ① 로 돌아갔다 온 고친 양식은 그대로 둔다 / phase 6 F: an edited form survives a trip back to step 1
      const keep = !!(dep.wizard && dep.form && dep.dirty);
      if (!keep) {
        dep.form = depNorm(m && agentId && m.agentId === agentId && m.manifest ? m.manifest : r.manifest);
        dep.note = typeof r.note === 'string' ? r.note : '';
      }
      depWarn(dep, r.warnings);
      dep.conns = res[1] && Array.isArray(res[1].connectors) ? res[1].connectors : null;
      dep.step = 'form'; dep.tab = 'deploy'; dep.dirty = keep;
      depPaint();
      depFocus('[data-ag-df="name"]');
    }).catch(function (err) {
      if (!depMine(dep, d)) return;
      if (agentId && err && err.status === 404) { memoDrop(dep); dep.linked = null; depDraft(true); return; }
      depFail('draft', err && err.message);
    });
  }
  // 서버 manifest(계약 B) → 고칠 수 있는 양식 / the server manifest (contract B) → an editable form
  function depNorm(m) {
    m = m && typeof m === 'object' ? m : {};
    const t = m.tools && typeof m.tools === 'object' ? m.tools : {}, files = t.files === true;
    return {
      name: String(m.name || '').slice(0, DEP_NAME_MAX), description: String(m.description || '').slice(0, DEP_DESC_MAX),
      buttons: (Array.isArray(m.buttons) ? m.buttons : []).filter(function (b) { return b && typeof b === 'object'; }).slice(0, DEP_BTN_MAX)
        .map(function (b) { return { label: String(b.label || '').slice(0, DEP_LABEL_MAX), prompt: String(b.prompt || '').slice(0, DEP_PROMPT_MAX) }; }),
      tools: { web: t.web === true, files: files, connectors: (Array.isArray(t.connectors) ? t.connectors : []).map(String), code: t.code === true },
      folder: files ? (DEP_FOLDER.indexOf(m.folder) >= 0 ? m.folder : 'optional') : 'none',
      model: typeof m.model === 'string' ? m.model : '', effort: typeof m.effort === 'string' && m.effort ? m.effort : 'auto',
    };
  }
  function depManifest(f) {
    return { name: f.name.trim(), description: f.description.trim(),
      buttons: f.buttons.map(function (b) { return { label: b.label.trim(), prompt: b.prompt.trim() }; }),
      tools: { web: !!f.tools.web, files: !!f.tools.files, connectors: f.tools.connectors.slice(), code: !!f.tools.code },
      folder: f.tools.files ? f.folder : 'none', model: f.model, effort: f.effort };
  }
  function depCheck(f) {
    if (!f.name.trim()) return { msg: '이름을 적어 주세요', sel: '[data-ag-df="name"]' };
    for (let i = 0; i < f.buttons.length; i++) {
      const b = f.buttons[i];
      if (!b.label.trim()) return { msg: '버튼 이름과 요청을 모두 적어 주세요', sel: '[data-ag-df="label"][data-i="' + i + '"]' };
      if (!b.prompt.trim()) return { msg: '버튼 이름과 요청을 모두 적어 주세요', sel: '[data-ag-df="prompt"][data-i="' + i + '"]' };
    }
    return null;
  }
  // 3) [써 보기] · [배포]: 써 보기는 그 양식을 기억하고, 배포가 끝나면 기억을 지운다(L4) / [Try it] and [Deploy]: a trial keeps the form, a deploy clears it (L4)
  function depSubmit(kind) {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || dep.step !== 'form' || d.busy || !dep.form) return;
    const bad = depCheck(dep.form);
    if (bad) { dlgErr(d, T(bad.msg)); depFocus(bad.sel); return; }
    const man = depManifest(dep.form), agentId = depAgentId(dep), body = { bundle_id: dep.bundle.id, manifest: man };
    if (agentId) body.agent_id = agentId;
    if (kind === 'go' && dep.linked && dep.linked.current_version > 0 && dep.note.trim()) body.note = dep.note.trim();
    dep.busy = kind; d.busy = true;
    depPaint(); dlgBusy(d, true); dlgErr(d, '');
    api(AGENTS + (kind === 'try' ? '/preview' : '/deploy'), 'POST', withActing(body)).then(function (r) {
      const a = r && r.agent;
      if (!a || !a.id || (kind === 'try' && !(r.session && r.session.id))) throw new Error(kind === 'try' ? T('써 보기 대화를 만들지 못했습니다') : SERVER_FAIL);
      if (kind === 'try') S.depMemo[memoKey(dep)] = { agentId: String(a.id), manifest: man }; else memoDrop(dep);
      return depWriteLink(dep, String(a.id)).then(function () { return r; });
    }).then(function (r) {
      dep.dirty = false;
      if (kind === 'try') {
        if (S.dlg === d) closeDialog();
        depGo({ agent: String(r.agent.id), session: String(r.session.id), preview: true });
        return;
      }
      toastOk(T('배포했습니다'));
      if (!depMine(dep, d)) return;
      dep.busy = ''; d.busy = false;
      dep.result = r.agent; depLinkFrom(dep, r.agent);
      dep.step = 'done';
      depPaint();
      depFocus('[data-ag="dep-view"]');
      if (dep.browser) refreshTree();   // .ai365/agent.json 이 생겼다 / .ai365/agent.json appeared
    }).catch(function (err) {
      if (!depMine(dep, d)) { say(err && err.message); return; }
      dep.busy = ''; d.busy = false;
      if (agentId && err && err.status === 404) { memoDrop(dep); dep.linked = null; }   // 그사이 지운 에이전트 → 다음 시도는 새 에이전트 / deleted meanwhile → the next try makes a new one
      depPaint();
      dlgErr(d, err && err.message);
    });
  }
  // browser 세션: 폴더에 .ai365/agent.json(같은 폴더에서 다시 배포하면 같은 에이전트의 다음 판) / browser sessions: write .ai365/agent.json (a re-deploy from the same folder continues that agent)
  function depWriteLink(dep, id) {
    const f = S.fs[dep.sid];
    if (!dep.browser || !f || !f.handle || f.perm !== 'granted') return Promise.resolve(null);
    // 6차 F: 두 단계면 고른 목록도 include 로 적는다(다음 배포의 추천에 쓴다, 덧붙임 2 의 8) / phase 6 F: with two steps the chosen list
    // goes in as include too (the next deploy's suggestion uses it, addendum 2 item 8)
    const link = dep.wizard && Array.isArray(dep.include) ? { id: id, include: dep.include.slice() } : { id: id };
    return fsWrite(f.handle, { path: DEP_LINK_FILE, text: JSON.stringify(link, null, 2) + '\n' }).then(noop, noop);
  }
  // AI Agent 화면으로(모듈이 없으면 화면만) / to the AI Agent view (just the view without the module)
  function depGo(target) {
    const m = window.AI365_aiAgent;
    if (m && typeof m.open === 'function') { m.open(target || {}); return; }
    if (typeof window.showView === 'function') window.showView('agentplat');
  }
  // 4) 버전 탭 / the versions tab
  function depLoadVersions() {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || !dep.linked) return;
    dep.vLoading = true; dep.vErr = '';
    depPaint();
    api(AGENTS + '/' + encodeURIComponent(dep.linked.id) + qs()).then(function (r) {
      if (!depMine(dep, d)) return;
      dep.vLoading = false;
      depLinkFrom(dep, r && r.agent);
      dep.versions = (r && Array.isArray(r.versions)) ? r.versions.filter(function (v) { return v && Number(v.n) > 0; }) : [];
      depPaint();
    }).catch(function (err) {
      if (!depMine(dep, d)) return;
      dep.vLoading = false; dep.vErr = (err && err.message) || T('버전을 불러오지 못했습니다');
      depPaint();
    });
  }
  function depRollback() {
    const dep = S.dep, d = S.dlg, c = dep && dep.confirm;
    if (!dep || !d || !c || !dep.linked || d.busy) return;
    d.busy = true; dlgBusy(d, true); dlgErr(d, '');
    api(AGENTS + '/' + encodeURIComponent(dep.linked.id) + '/rollback', 'POST', withActing({ n: c.n })).then(function (r) {
      toastOk(fmtT(c.up ? '{n}판으로 바꿨습니다' : '{n}판으로 되돌렸습니다', { n: c.n }));
      memoDrop(dep);   // 되돌린 판이 서버의 기준이다(L4) / the server's version is the reference now (L4)
      if (!depMine(dep, d)) return;
      d.busy = false; dep.confirm = null;
      depLinkFrom(dep, r && r.agent);
      if (!(r && r.agent)) dep.linked.current_version = c.n;
      depLoadVersions();
      depFocus('[data-ag-dtab="versions"]');
    }).catch(function (err) {
      if (!depMine(dep, d)) return;
      d.busy = false;
      depPaint(); dlgErr(d, err && err.message);
    });
  }
  function depStatus(st) {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || !dep.linked || d.busy) return;
    d.busy = true; dlgBusy(d, true); dlgErr(d, '');
    api(AGENTS + '/' + encodeURIComponent(dep.linked.id) + '/status', 'POST', withActing({ status: st })).then(function (r) {
      toastOk(T(st === 'published' ? '다시 올렸습니다' : '배포를 내렸습니다'));
      if (!depMine(dep, d)) return;
      d.busy = false;
      if (r && r.agent) depLinkFrom(dep, r.agent); else dep.linked.status = st;
      depPaint();
      depFocus('[data-ag="' + (dep.linked.status === 'published' ? 'dep-unpub' : 'dep-pub') + '"]');
    }).catch(function (err) {
      if (!depMine(dep, d)) return;
      d.busy = false;
      depPaint(); dlgErr(d, err && err.message);
    });
  }
  // 폴더 연결 · 허용(제스처 안) 뒤 묶음부터 다시 / reconnect or allow the folder (inside the gesture), then the bundle again
  function depFsFix(dep, d) {
    const p = dep.errFs === 'nohandle' ? fsRelink() : fsGrant();
    p.then(function () { if (!depMine(dep, d)) return; if (!depFsState(dep)) depResume(); else depPaint(); });
  }
  // 실패한 단계부터 다시(6차: 훑기 · 묶음 · 양식) / resume from the failed step (phase 6: scan, bundle, form)
  function depResume() {
    const dep = S.dep;
    if (!dep) return;
    if (dep.wizard && (dep.errStep === 'scan' || !dep.pick)) depScan();
    else if (dep.errStep === 'draft' && dep.bundle) depDraft(false);
    else depBundle();
  }

  /* ── 6차 F: ① 넣을 파일 고르기(덧붙임 2 의 8) / phase 6 F: step 1, choosing the files (addendum 2 item 8) ──
     local = POST /api/agents/scan {session_id} → {files:[{path, bytes, skip, suggested}], linked_agent, warnings, test_result, limits}.
     browser = 이 화면이 같은 규칙으로 훑고(제외 · 비밀 폴더, 비밀 파일, 5MB, .ai365/agent.json 은 목록에 없음, 시험 파일 .ai365/test-output/ ·
     .ai365/test-result.json · .ai365/tests.json 은 거른 것, test-output 폴더는 들어가지 않고 한 줄) 지시문 · 스킬 글과 지난 include 를
     POST /api/agents/suggest 로 보내 suggested 를 받는다(규칙은 서버에만,
     실패하면 추천 없이 직접 고르게 한다). 폴더 나무: 폴더 체크 = 아래 전부, 일부만이면 중간 상태, 거른 것은 회색 + 이유, 합계 '파일 n개 · 크기',
     [추천대로] [모두 선택] [모두 해제], 한도를 넘거나 아무것도 없으면 [다음] 이 꺼지고 이유가 보인다. 지시문 파일이 있는데 고르지 않았으면 경고.
     local = POST /api/agents/scan {session_id} → {files, linked_agent, warnings, test_result, limits}. browser = this view walks the folder
     by the same rules (excluded and secret folders, secret files, 5 MB; .ai365/agent.json is left off the list; the test files
     .ai365/test-output/, .ai365/test-result.json and .ai365/tests.json are skipped, the test-output folder as one row without entering it)
     and sends the instruction and skill texts plus the last include to POST /api/agents/suggest
     for the suggested list (the rule lives on the server only; on a failure the user picks without suggestions). The folder tree: a
     folder checkbox covers everything below, a partial selection is the mixed state, skipped entries are grey with their reason, the
     total 'Files n · size', [As suggested] [Select all] [Clear all]; past the limits or with nothing chosen [Next] is off with the
     reason shown. A warning appears when an instruction file exists but is not chosen. */
  const DEP_INSTR = ['.ai365/agent.md', 'agents.md', 'ai365.md'];
  const DEP_NO_INSTR = '지시문 파일(.ai365/agent.md)이 없습니다';
  function depIsInstr(rel) { return DEP_INSTR.indexOf(String(rel).toLowerCase()) >= 0; }
  function depIsSkill(rel) { return /^\.ai365\/skills\/[^/]+\/skill\.md$/i.test(String(rel)); }
  function depLimits(l) {
    const num = function (v, d) { const n = Number(v); return isFinite(n) && n > 0 ? n : d; };
    l = l && typeof l === 'object' ? l : {};
    return { files: num(l.max_files, DEP_COUNT_MAX), bytes: num(l.max_bytes, DEP_TOTAL_MAX), file: num(l.max_file_bytes, DEP_FILE_MAX) };
  }
  function depScan() {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d) return;
    const gen = ++dep.upGen, live = function () { return gen === dep.upGen && depMine(dep, d); };
    dep.step = 'scan'; dep.err = ''; dep.errFs = ''; dep.warnings = []; dep.pick = null; dep.bundle = null; dep.included = null; dep.up = null;
    if (dep.browser) {
      if (!fsAvail()) { dep.errFs = 'off'; depFail('scan', T(S.fsOk ? FS_OFF : FS_NO)); return; }
      const fst = depFsState(dep);
      if (fst) { dep.errFs = fst; depFail('scan', fmtT(FS_BAR[fst][0], { name: dep.folder })); return; }
    }
    depPaint();
    const run = dep.browser ? depScanBrowser(dep, live) : api(AGENTS + '/scan', 'POST', withActing({ session_id: dep.sid })).then(function (r) {
      if (!live()) return false;
      if (!r || !Array.isArray(r.files)) throw new Error(SERVER_FAIL);
      depWarn(dep, r.warnings);
      if (r.linked_agent) dep.linked = depLinkOf(r.linked_agent);
      dep.test = r.test_result && typeof r.test_result === 'object' ? r.test_result : null;
      dep.pick = pickModel(r.files, depLimits(r.limits), null);
      return true;
    });
    run.then(function (ok) {
      if (!ok || !live()) return;
      dep.step = 'pick';
      depPaint();
      depFocus('[data-ag="pick-next"]:not(:disabled), [data-ag="pick-sugg"]');
    }).catch(function (err) {
      if (!live()) return;
      if (err && err.fsCode === 'denied') {
        fsRecheck(dep.sid);
        dep.errFs = depFsState(dep) || 'denied';
        depFail('scan', fmtT(FS_BAR[dep.errFs][0], { name: dep.folder }));
        return;
      }
      depFail('scan', err && err.message);
    });
  }
  // browser 세션 훑기: 크기 · 거른 이유 → 지시문 · 스킬 글 · 연결 파일(지난 include) · 시험 결과를 읽고 → /suggest / a browser session's scan:
  // sizes and skip reasons → read the instruction and skill texts, the link file (the last include) and the test result → /suggest
  async function depScanBrowser(dep, live) {
    const f = S.fs[dep.sid];
    if (!f || !f.handle || f.perm !== 'granted') throw fsErr('denied', '');
    const found = [], st = { capped: false, skipped: [] };
    await depCollect(f.handle, found, st);
    if (!live()) return false;
    const infos = await fsPool(found, async function (x) {
      try { const file = await x.h.getFile(); return { rel: x.rel, h: x.h, size: file.size }; } catch (e) { if (fsDenied(e)) throw fsMap(e); return { rel: x.rel, h: x.h, size: -1 }; }
    });
    if (!live()) return false;
    const list = [], handles = {}, texts = {}, root = f.handle;
    let link = null, testText = '';
    // 거른 폴더(제외 · 비밀 · 시험 산출물)는 훑기가 들어가지 않고 한 줄씩 남겼다 / skipped folders (excluded, secret, test outputs) were not entered, one row each
    st.skipped.forEach(function (s) { list.push({ path: s.path, bytes: 0, skip: s.reason, suggested: false }); });
    for (let i = 0; i < infos.length; i++) {
      const x = infos[i], low = x.rel.toLowerCase();
      if (low === DEP_LINK_FILE) {   // 연결 파일은 목록에 없다(지난 include 만 읽는다) / the link file stays off the list (only its last include is read)
        try { link = JSON.parse(String((await fsRead(root, { path: x.rel })).text || '')); } catch (e) { if (fsDenied(e)) throw fsMap(e); link = null; }
        continue;
      }
      if (low === '.ai365/test-result.json') {   // 시험 결과는 ② 의 한 줄로 읽는다(묶지 않는다) / the test result feeds step 2's line (never bundled)
        try { testText = String((await fsRead(root, { path: x.rel })).text || ''); } catch (e) { if (fsDenied(e)) throw fsMap(e); }
      }
      // 시험 파일 · 비밀 파일(서버와 같은 규칙) → 읽지 못함 → 5MB / test and secret files (the server's rules), then unreadable, then 5 MB
      const skip = depFileWhy(x.rel) || (x.size < 0 ? '읽지 못함' : (x.size > DEP_FILE_MAX ? '5MB 초과' : ''));
      list.push({ path: x.rel, bytes: Math.max(0, x.size), skip: skip, suggested: false });
      if (skip) continue;
      handles[x.rel] = x.h;
      if ((depIsInstr(x.rel) || depIsSkill(x.rel)) && x.size <= 1024 * 1024) {   // 추천에 쓰는 글(100,000자까지) / the texts the suggestion uses (100,000 characters each)
        try { texts[x.rel] = String((await fsRead(root, { path: x.rel })).text || '').slice(0, 100000); } catch (e) { if (fsDenied(e)) throw fsMap(e); }
      }
      if (!live()) return false;
    }
    if (st.capped) depWarn(dep, ['파일이 많아 2,000개까지만 살펴봤습니다']);
    if (!list.some(function (x) { return depIsInstr(x.path) && !x.skip; })) depWarn(dep, [DEP_NO_INSTR]);
    let test = null;
    try { test = JSON.parse(testText || 'null'); } catch (e) { test = null; }
    dep.test = test && typeof test === 'object' && !Array.isArray(test) ? test : null;
    const prev = link && Array.isArray(link.include) ? link.include.map(String).filter(Boolean).slice(0, 2000) : [];
    const paths = list.filter(function (x) { return !x.skip; }).map(function (x) { return x.path; });
    let suggested = null;
    try {
      const r = await api(AGENTS + '/suggest', 'POST', withActing({ paths: paths, texts: texts, include: prev }));
      suggested = r && Array.isArray(r.suggested) ? r.suggested.map(String) : [];
    } catch (e) {
      if (!live()) return false;
      depWarn(dep, ['추천을 받지 못했습니다. 넣을 파일을 직접 고르세요']);
      suggested = [];
    }
    if (!live()) return false;
    const sg = {};
    suggested.forEach(function (p) { sg[p] = true; });
    list.forEach(function (x) { x.suggested = !x.skip && !!sg[x.path]; });
    dep.pick = pickModel(list, depLimits(null), handles);
    return true;
  }
  // 고르기 모델: 경로 정리 · 나무 · 처음 고른 것(추천) · 처음 펼침 · 지시문 파일 / the pick model: paths, the tree, the first selection (suggested), the first open folders, the instruction file
  function pickModel(raw, limits, handles) {
    const files = [], by = {};
    (Array.isArray(raw) ? raw : []).forEach(function (x) {
      if (!x || typeof x !== 'object') return;
      const path = String(x.path || '').replace(/\\/g, '/').replace(/^(\.\/)+/, '');
      if (!path || by[path] || path.toLowerCase() === DEP_LINK_FILE) return;
      const skip = String(x.skip || ''), dir = /\/$/.test(path);
      const e = { path: path, bytes: Math.max(0, Number(x.bytes) || 0), skip: dir && !skip ? '제외 폴더' : skip, suggested: x.suggested === true && !skip && !dir, dir: dir };
      files.push(e); by[path] = e;
    });
    const cmp = function (a, b) { const p = a.toLowerCase(), q = b.toLowerCase(); return p < q ? -1 : (p > q ? 1 : 0); };
    const root = { name: '', path: '', dirs: {}, files: [], skips: [], all: [], count: 0 }, dirs = { '': root };
    const dirOf = function (path) {   // 'a/b/' → 그 노드(없으면 만든다) / that node (made when missing)
      if (dirs[path]) return dirs[path];
      const parts = path.replace(/\/$/, '').split('/'), name = parts.pop(), parent = dirOf(parts.length ? parts.join('/') + '/' : '');
      const n = { name: name, path: path, dirs: {}, files: [], skips: [], all: [], count: 0, parent: parent };
      parent.dirs[name] = n; dirs[path] = n;
      return n;
    };
    files.slice().sort(function (a, b) { return cmp(a.path, b.path); }).forEach(function (e) {
      const cut = e.path.replace(/\/$/, ''), i = cut.lastIndexOf('/'), parent = dirOf(i >= 0 ? cut.slice(0, i + 1) : '');
      if (e.dir) { parent.skips.push(e); return; }
      parent.files.push(e);
      for (let n = parent; n; n = n.parent) { n.count += 1; if (!e.skip) n.all.push(e.path); }
    });
    const sel = {}, open = {};
    files.forEach(function (e) { if (e.suggested) sel[e.path] = true; });
    const small = root.count <= 80;
    Object.keys(dirs).forEach(function (p) {
      const n = dirs[p];
      if (p && (small || n.all.some(function (x) { return sel[x]; }))) open[p] = true;
    });
    const instr = DEP_INSTR.map(function (k) { return files.filter(function (e) { return !e.skip && !e.dir && e.path.toLowerCase() === k; })[0]; }).filter(Boolean)[0];
    return { files: files, by: by, dirs: dirs, root: root, sel: sel, open: open, limits: limits, handles: handles || null, instr: instr ? instr.path : '' };
  }
  // 지금 고른 것: 경로 · 수 · 크기 · 막는 이유(없으면 '') · 지시문이 빠졌나 / the current choice: paths, count, size, the blocking reason ('' when none), a missing instruction file
  function pickSum(pk) {
    const paths = Object.keys(pk.sel).filter(function (p) { return pk.sel[p] && pk.by[p] && !pk.by[p].skip && !pk.by[p].dir; });
    const bytes = paths.reduce(function (s, p) { return s + pk.by[p].bytes; }, 0), L = pk.limits;
    let block = '';
    if (!paths.length) block = T('넣을 파일을 하나 이상 고르세요');
    else if (paths.length > L.files) block = fmtT('파일이 너무 많습니다({n}개, {max}개까지)', { n: paths.length, max: L.files });
    else if (bytes > L.bytes) block = fmtT('전체 크기가 너무 큽니다({size}, {max}까지)', { size: fmtSize(bytes), max: fmtSize(L.bytes) });
    return { paths: paths, n: paths.length, bytes: bytes, block: block, noInstr: !!(pk.instr && !pk.sel[pk.instr]) };
  }
  function pickNodeHtml(pk, node, depth) {
    const pad = ' style="padding-left:' + (2 + depth * 18) + 'px"';
    const names = function (o) { return Object.keys(o).sort(function (a, b) { const p = a.toLowerCase(), q = b.toLowerCase(); return p < q ? -1 : (p > q ? 1 : 0); }); };
    let h = '<ul>';
    names(node.dirs).forEach(function (k) {
      const n = node.dirs[k], open = !!pk.open[n.path];
      h += '<li><div class="ai365-ag-prow dir"' + pad + '>'
        + '<button type="button" class="tg" data-ag-pt="' + E(n.path) + '" aria-expanded="' + (open ? 'true' : 'false') + '" aria-label="' + E(fmtT(open ? '{name} 접기' : '{name} 펼치기', { name: n.name })) + '">' + IC.chevR + '</button>'
        + '<label><input type="checkbox" class="ai365-ag-chk" data-ag-pd="' + E(n.path) + '"' + (n.all.length ? '' : ' disabled') + '>' + IC.folder
        + '<span class="nm" data-i18n-skip title="' + E(n.path) + '">' + E(n.name) + '/</span></label>'
        + '<span class="sz" data-i18n-skip>' + E(isEn() ? n.count + (n.count === 1 ? ' file' : ' files') : n.count + '개') + '</span></div>'
        + (open ? pickNodeHtml(pk, n, depth + 1) : '') + '</li>';
    });
    node.skips.forEach(function (e) {   // 들어가지 않은 폴더(제외 · 비밀 · 시험 결과) / folders never entered (excluded, secret, test outputs)
      const name = e.path.replace(/\/$/, '').split('/').pop();
      h += '<li><div class="ai365-ag-prow dir skip" data-ag-pskip="' + E(e.path) + '"' + pad + '><span class="tg"></span>'
        + '<label><input type="checkbox" class="ai365-ag-chk" disabled aria-label="' + E(name) + '">' + IC.folder + '<span class="nm" data-i18n-skip title="' + E(e.path) + '">' + E(name) + '/</span></label>'
        + '<span class="why" data-i18n-skip>' + E(T(e.skip)) + '</span></div></li>';
    });
    node.files.forEach(function (e) {
      const name = e.path.slice(e.path.lastIndexOf('/') + 1);
      h += '<li><div class="ai365-ag-prow file' + (e.skip ? ' skip' : '') + '"' + (e.skip ? ' data-ag-pskip="' + E(e.path) + '"' : '') + pad + '><span class="tg"></span>'
        + '<label><input type="checkbox" class="ai365-ag-chk" data-ag-pf="' + E(e.path) + '"' + (e.skip ? ' disabled' : (pk.sel[e.path] ? ' checked' : '')) + '>' + IC.file
        + '<span class="nm" data-i18n-skip title="' + E(e.path) + '">' + E(name) + '</span></label>'
        + (e.suggested ? '<span class="ai365-ag-psg">' + E(T('추천')) + '</span>' : '')
        + (e.skip ? '<span class="why" data-i18n-skip title="' + E(T(e.skip)) + '">' + E(T(e.skip)) + '</span>' : '<span class="sz" data-i18n-skip>' + E(fmtSize(e.bytes) || '0 B') + '</span>')
        + '</div></li>';
    });
    return h + '</ul>';
  }
  function depPickHtml(dep) {
    const pk = dep.pick;
    const warn = function (w, attr, hide) { return '<div class="ai365-ag-dwarn" role="status" ' + attr + (hide ? ' hidden' : '') + '>' + IC.alert + '<span data-i18n-skip>' + E(noteT(w)) + '</span></div>'; };
    return dep.warnings.map(function (w) { return warn(w, 'data-ag-dwarn', false); }).join('')
      + warn(pk.instr ? fmtT('지시문 파일({path})이 선택에 없습니다. 에이전트가 할 일을 알 수 없습니다', { path: pk.instr }) : '', 'data-ag-pinstr', true)
      + '<div class="ai365-ag-pbar">'
      + '<button type="button" class="ai365-ag-btn sm" data-ag="pick-sugg">' + E(T('추천대로')) + '</button>'
      + '<button type="button" class="ai365-ag-btn sm" data-ag="pick-all">' + E(T('모두 선택')) + '</button>'
      + '<button type="button" class="ai365-ag-btn sm" data-ag="pick-none">' + E(T('모두 해제')) + '</button>'
      + '<span class="tot" data-ag-ptot role="status" aria-live="polite" data-i18n-skip></span></div>'
      + '<div class="ai365-ag-ptree" data-ag-ptree>' + (pk.files.length ? pickNodeHtml(pk, pk.root, 0) : '<div class="ai365-ag-none">' + E(T('빈 폴더')) + '</div>') + '</div>'
      + '<div class="ai365-ag-plim" data-ag-plim role="alert" hidden data-i18n-skip></div>';
  }
  // 체크 상자 · 합계 · 경고 · [다음]을 제자리에서 맞춘다(다시 그리지 않아 스크롤 · 초점이 그대로) / sync checkboxes, the total, the
  // warning and [Next] in place (no repaint, so scroll and focus stay)
  function pickSync() {
    const dep = S.dep, d = S.dlg, pk = dep && dep.pick;
    if (!pk || !d || dep.step !== 'pick') return;
    const box = d.el;
    box.querySelectorAll('[data-ag-pf]').forEach(function (el) { el.checked = !!pk.sel[el.getAttribute('data-ag-pf')]; });
    box.querySelectorAll('[data-ag-pd]').forEach(function (el) {
      const n = pk.dirs[el.getAttribute('data-ag-pd')], all = n ? n.all.length : 0;
      const k = n ? n.all.filter(function (p) { return pk.sel[p]; }).length : 0;
      el.checked = all > 0 && k === all;
      el.indeterminate = k > 0 && k < all;
    });
    const s = pickSum(pk);
    const tot = box.querySelector('[data-ag-ptot]');
    if (tot) tot.textContent = fmtT('파일 {n}개 · {size}', { n: s.n, size: fmtSize(s.bytes) || '0 B' });
    const lim = box.querySelector('[data-ag-plim]');
    if (lim) { lim.hidden = !s.block; lim.textContent = s.block; }
    const ins = box.querySelector('[data-ag-pinstr]');
    if (ins) ins.hidden = !s.noInstr;
    const next = box.querySelector('[data-ag="pick-next"]');
    if (next) { next.disabled = !!s.block || !!d.busy; next.title = s.block; }
  }
  function pickSet(paths, on) { const pk = S.dep && S.dep.pick; if (!pk) return; paths.forEach(function (p) { if (on) pk.sel[p] = true; else delete pk.sel[p]; }); pickSync(); }
  // 펼침을 바꾸면 나무만 다시 그린다(나무의 스크롤 · 그 단추의 초점은 지킨다) / toggling a folder redraws the tree only (its scroll and the button's focus stay)
  function pickToggle(path) {
    const dep = S.dep, d = S.dlg, pk = dep && dep.pick, tree = d && d.el.querySelector('[data-ag-ptree]');
    if (!pk || !tree) return;
    if (pk.open[path]) delete pk.open[path]; else pk.open[path] = true;
    const top = tree.scrollTop;
    tree.innerHTML = pickNodeHtml(pk, pk.root, 0);
    tree.scrollTop = top;
    pickSync();
    const b = tree.querySelector('[data-ag-pt="' + cssq(path) + '"]');
    if (b) { try { b.focus(); } catch (e) { /* 무시 / ignore */ } }
  }
  function depNext() {
    const dep = S.dep, d = S.dlg, pk = dep && dep.pick;
    if (!pk || !d || d.busy || dep.step !== 'pick') return;
    const s = pickSum(pk);
    if (s.block) { pickSync(); return; }
    dep.include = s.paths.slice().sort();
    depBundle();
  }
  // ② → ①: 고른 것 · 고친 양식은 둔다, 만든 묶음은 버린다(다음에 새로) / step 2 → 1: the choice and the edited form stay, the bundle is dropped (made anew next time)
  function depBack() {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || d.busy || !dep.pick) return;
    dep.upGen += 1;
    dep.step = 'pick'; dep.bundle = null; dep.included = null; dep.err = ''; dep.confirm = null; dep.showSkip = false; dep.showInc = false;
    depPaint();
    depFocus('[data-ag="pick-next"]');
  }
  // ② 위의 시험 결과 한 줄(알림일 뿐 배포를 막지 않는다) / the test result line above step 2 (a notice only, it never blocks a deploy)
  function depTestHtml(t) {
    let text = T('아직 시험하지 않았습니다'), kind = 'none';
    const s = t && typeof t === 'object' && Array.isArray(t.tests) && t.tests.length ? testSummary(t.tests) : null;
    if (s) {
      const when = depWhen(t.at);
      text = s[0] + (when ? ' · ' + when.slice(5) : '');
      kind = s[1] === 'ok' ? 'pass' : (s[1] === 'bad' ? 'fail' : 'part');
    }
    const tip = t && t.model ? ' title="' + E(modelLabel(t.model)) + '"' : '';
    return '<div class="ai365-ag-dtest" data-ag-dtest="' + kind + '" role="status"' + tip + '>' + (kind === 'pass' ? IC.check : (kind === 'none' ? IC.test : IC.alert))
      + '<span data-i18n-skip>' + E(text) + '</span></div>';
  }

  /* 그리기: 본문(.ai365-ag-dscroll)은 스크롤되고 발치(.acts)는 아래에 붙는다(E3) / drawing: the body scrolls, the footer stays at the bottom (E3) */
  function depPaint() {
    const dep = S.dep, d = S.dlg;
    if (!dep || !d || d.kind !== 'deploy') return;
    const box = d.el.querySelector('[data-ag-dep]');
    if (!box) return;
    const keep = depKeep(box), sc = box.querySelector('.ai365-ag-dscroll'), top = sc ? sc.scrollTop : 0;
    const tr = box.querySelector('[data-ag-ptree]'), ttop = tr ? tr.scrollTop : 0;   // 6차: 나무의 스크롤 / phase 6: the tree's scroll
    box.innerHTML = depHtml(dep);
    const sc2 = box.querySelector('.ai365-ag-dscroll');
    if (sc2 && top) sc2.scrollTop = top;   // 다시 그려도 읽던 자리 / keep the reading position across a repaint
    const tr2 = box.querySelector('[data-ag-ptree]');
    if (tr2 && ttop) tr2.scrollTop = ttop;
    if (dep.step === 'pick') pickSync();   // 6차: 중간 상태 · 합계 · [다음](속성이 아니라 그린 뒤에 맞춘다) / phase 6: mixed state, total and [Next] (set after drawing, not as attributes)
    depRestore(box, keep);
    if (d.busy) dlgBusy(d, true);
  }
  // 다시 그려도 초점 · 글자 위치를 같은 칸에 / keep the focus and caret on the same field across a repaint
  function depKeep(box) {
    const a = document.activeElement;
    if (!a || !box.contains(a) || !a.getAttribute) return null;
    let sel = '';
    ['data-ag-df', 'data-ag-dt', 'data-ag-dconn', 'data-ag-dtab', 'data-ag-bmv', 'data-ag-bdel', 'data-ag-drb', 'data-ag-pf', 'data-ag-pd', 'data-ag-pt', 'data-ag'].forEach(function (k) {
      if (!sel && a.hasAttribute(k)) sel = '[' + k + '="' + cssq(a.getAttribute(k)) + '"]';
    });
    if (sel && a.hasAttribute('data-i')) sel += '[data-i="' + cssq(a.getAttribute('data-i')) + '"]';
    if (a.name === 'ai365AgDepFolder') sel = 'input[name="ai365AgDepFolder"][value="' + cssq(a.value) + '"]';
    if (!sel) return null;
    const text = a.tagName === 'TEXTAREA' || (a.tagName === 'INPUT' && /^(text|search)?$/.test(a.getAttribute('type') || ''));
    return { sel: sel, s: text ? a.selectionStart : null, e: text ? a.selectionEnd : null };
  }
  function depRestore(box, k) {
    if (!k) return;
    const el = box.querySelector(k.sel);
    if (!el) return;
    try { el.focus(); if (k.s !== null && typeof el.setSelectionRange === 'function') el.setSelectionRange(k.s, k.e); } catch (e) { /* 무시 / ignore */ }
  }
  function depBadge(L) {
    const n = Number(L.current_version) || 0, st = L.status;
    const kind = n && st === 'published' ? 'published' : (n && st === 'unpublished' ? 'unpublished' : 'draft');
    const txt = kind === 'published' ? fmtT('지금 {n}판 · 배포 중', { n: n }) : (kind === 'unpublished' ? fmtT('지금 {n}판 · 내림', { n: n }) : T('아직 배포 전'));
    return '<span class="ai365-ag-dst ' + kind + '" data-ag-dstat="' + kind + '">' + E(txt) + '</span>';
  }
  function depHtml(dep) {
    const L = dep.linked, tabs = !!(L && dep.step === 'form');
    let h = '<h3 id="ai365AgDlgT">' + E(T('에이전트 배포')) + '</h3>'
      + '<p class="ds">' + E(T('이 폴더를 에이전트로 묶어 AI Agent 에 배포합니다. 배포한 판은 고정되고, 다시 배포해야 바뀝니다.')) + '</p>';
    if (L) h += '<div class="ai365-ag-dhd" data-ag-dlinked="' + E(L.id) + '"><span class="nm" data-i18n-skip title="' + E(L.name || dep.title) + '">' + E(L.name || dep.title) + '</span>' + depBadge(L) + '</div>';
    if (tabs) h += '<div class="ai365-ag-dtabs" role="tablist" aria-label="' + E(T('에이전트 배포')) + '">' + depTabBtn(dep, 'deploy', '배포', '배포 탭') + depTabBtn(dep, 'versions', '버전', '버전 탭') + '</div>';
    // 6차 F: 두 단계면 지금 단계 표시(버전 탭 · 끝 화면 · 오류는 빼고) / phase 6 F: with two steps, the current step (not on the versions tab, the done screen or an error)
    const stepNo = !dep.wizard || dep.step === 'done' || dep.step === 'error' || (tabs && dep.tab === 'versions') ? 0 : (dep.step === 'scan' || dep.step === 'pick' ? 1 : 2);
    if (stepNo) h += '<div class="ai365-ag-dstep" data-ag-dstep="' + stepNo + '">' + E(T(stepNo === 1 ? '1단계: 넣을 파일 고르기' : '2단계: 양식')) + '</div>';
    const close = function (label) { return '<button type="button" class="ai365-ag-btn" data-ag-dlg="cancel">' + E(T(label)) + '</button>'; };
    const wrap = function (body, acts) { return '<div class="ai365-ag-dscroll">' + h + body + '</div><div class="acts">' + acts + '</div>'; };
    const derr = '<div class="ai365-ag-derr" role="alert" hidden></div>';
    if (dep.step === 'scan' || dep.step === 'bundle' || dep.step === 'draft') return wrap(depWaitHtml(dep) + derr, close('취소'));
    if (dep.step === 'pick') {   // 6차 F ① / phase 6 F, step 1
      return wrap(depPickHtml(dep) + derr, close('취소') + '<button type="button" class="ai365-ag-btn pri" data-ag="pick-next">' + E(T('다음')) + '</button>');
    }
    if (dep.step === 'error') {
      const fsa = dep.errFs && FS_BAR[dep.errFs];
      return wrap('<div class="ai365-ag-derr" role="alert" data-i18n-skip>' + E(errT(dep.err)) + '</div>', close('닫기')
        + (fsa ? '<button type="button" class="ai365-ag-btn pri" data-ag="dep-fs">' + E(T(fsa[1])) + '</button>'
          : (dep.errFs === 'off' ? '' : '<button type="button" class="ai365-ag-btn pri" data-ag="dep-retry">' + IC.retry + E(T('다시 시도')) + '</button>')));
    }
    if (dep.step === 'done') return depDoneHtml(dep, wrap);
    if (tabs && dep.tab === 'versions') return wrap('<div role="tabpanel" aria-label="' + E(T('버전 탭')) + '">' + depVersionsHtml(dep) + '</div>' + derr, close('닫기'));
    const spin = function (k) { return dep.busy === k ? '<span class="ai365-ag-spin sm" aria-hidden="true"></span>' : ''; };
    // 6차 F: ② 위의 시험 결과 한 줄(깃발 agent_test 와 함께) · [이전 단계] / phase 6 F: the test line above step 2 (with the agent_test flag) and [Back]
    const testLine = dep.wizard && feat('agent_test') ? depTestHtml(dep.test) : '';
    return wrap((tabs ? '<div role="tabpanel" aria-label="' + E(T('배포 탭')) + '">' : '') + testLine + depFormHtml(dep) + (tabs ? '</div>' : '') + derr,
      (dep.wizard && dep.pick ? '<button type="button" class="ai365-ag-btn" data-ag="pick-back">' + IC.left + E(T('이전 단계')) + '</button><span class="sp"></span>' : '')
      + close('취소')
      + '<button type="button" class="ai365-ag-btn" data-ag="deploy-try">' + spin('try') + E(T('써 보기')) + '</button>'
      + '<button type="button" class="ai365-ag-btn pri" data-ag="deploy-go">' + spin('go') + E(T('배포')) + '</button>');
  }
  function depTabBtn(dep, k, label, aria) {
    return '<button type="button" class="ai365-ag-dtab" role="tab" data-ag-dtab="' + k + '" aria-selected="' + (dep.tab === k ? 'true' : 'false') + '" aria-label="' + E(T(aria)) + '">' + E(T(label)) + '</button>';
  }
  function depWaitHtml(dep) {
    const up = dep.step === 'bundle' ? dep.up : null, done = up ? Math.min(up.done, up.total) : 0, pct = up && up.total ? Math.round(done * 100 / up.total) : 0;
    return '<div class="ai365-ag-dwait" role="status" aria-live="polite"' + (up ? ' data-ag-dprog' : '') + '>'
      + '<div class="ln"><span class="ai365-ag-spin" aria-hidden="true"></span><span class="tx">'
      + E(up ? fmtT('파일 {done} / {total}', { done: done, total: up.total }) : T(dep.step === 'draft' ? '양식을 채우는 중…' : (dep.step === 'scan' ? '파일을 살펴보는 중…' : '묶음을 만드는 중…'))) + '</span></div>'
      + (up ? '<div class="ai365-ag-dbar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '" aria-label="' + E(T('묶음을 만드는 중…')) + '"><i style="width:' + pct + '%"></i></div>' : '')
      + '</div>';
  }
  function depFormHtml(dep) {
    const f = dep.form, b = dep.bundle || { files: 0, bytes: 0, skipped: [] }, skips = b.skipped || [], inc = dep.included || [];
    const re = !!(dep.linked && dep.linked.current_version > 0);
    let h = dep.warnings.map(function (w) {   // 경고 줄(지시문 파일이 없다 등, 배포는 막지 않는다, X1) / warning lines (a missing instruction file and the like; deploying is not blocked, X1)
      return '<div class="ai365-ag-dwarn" role="status" data-ag-dwarn>' + IC.alert + '<span data-i18n-skip>' + E(noteT(w)) + '</span></div>';   // 6차 마무리: '고른 파일 n개를 넣지 못했습니다' 등 / phase 6 wrap-up: 'n chosen files could not go in' and the like
    }).join('');
    h += '<div class="ai365-ag-dsum" data-ag-dsum><span data-i18n-skip>' + E(fmtT('파일 {n}개 · {size}', { n: b.files, size: fmtSize(b.bytes) || '0 B' })) + '</span>'
      + (inc.length ? '<button type="button" class="ai365-ag-link" data-ag="dep-inc" aria-expanded="' + (dep.showInc ? 'true' : 'false') + '">' + E(T(dep.showInc ? '들어가는 파일 접기' : '들어가는 파일 보기')) + '</button>' : '')
      + (skips.length ? '<span class="warn" data-i18n-skip>' + E(fmtT('거른 파일 {n}개', { n: skips.length })) + '</span>'
        + '<button type="button" class="ai365-ag-link" data-ag="dep-skip" aria-expanded="' + (dep.showSkip ? 'true' : 'false') + '">' + E(T(dep.showSkip ? '거른 파일 접기' : '거른 파일 보기')) + '</button>' : '')
      + '</div>';
    if (inc.length && dep.showInc) {
      h += '<div class="ai365-ag-dskip" data-ag-dinc>' + inc.map(function (x) {
        return '<div class="r"><span class="p" data-i18n-skip title="' + E(x.path) + '">' + E(x.path) + '</span><span class="w" data-i18n-skip>' + E(fmtSize(x.bytes) || '0 B') + '</span></div>';
      }).join('') + '</div>';
    }
    if (skips.length && dep.showSkip) {
      h += '<div class="ai365-ag-dskip" data-ag-dskip>' + skips.slice(0, DEP_SKIP_ROWS).map(function (s) {
        return '<div class="r"><span class="p" data-i18n-skip title="' + E(s.path) + '">' + E(s.path || '…') + '</span><span class="w" data-i18n-skip>' + E(depReason(s)) + '</span></div>';
      }).join('') + (skips.length > DEP_SKIP_ROWS ? '<div class="r"><span class="w">…</span></div>' : '') + '</div>';
    }
    // textarea 여는 태그 바로 뒤 줄바꿈 하나는 파서가 버리므로 하나를 먼저 넣는다(글 첫 줄바꿈 보존) / the parser drops one newline right after the tag, so one goes first
    return h + '<div class="ai365-ag-dform">'
      + '<label class="ai365-ag-fld"><span>' + E(T('이름')) + '</span><input class="ai365-ag-in" data-ag-df="name" maxlength="' + DEP_NAME_MAX + '" value="' + E(f.name) + '" autocomplete="off" spellcheck="false" data-i18n-skip></label>'
      + '<label class="ai365-ag-fld"><span>' + E(T('설명')) + '</span><textarea class="ai365-ag-in sm" data-ag-df="description" maxlength="' + DEP_DESC_MAX + '" rows="2" data-i18n-skip>\n' + E(f.description) + '</textarea></label>'
      + depButtonsHtml(f) + depToolsHtml(dep)
      + (re ? '<label class="ai365-ag-fld"><span>' + E(T('변경 메모')) + '</span><input class="ai365-ag-in" data-ag-df="note" maxlength="' + DEP_NOTE_MAX + '" value="' + E(dep.note) + '" placeholder="' + E(T('이번 판에서 바뀐 점')) + '" autocomplete="off" data-i18n-skip></label>' : '')
      + '</div>';
  }
  function depButtonsHtml(f) {
    const n = f.buttons.length;
    return '<div class="ai365-ag-fld" role="group" aria-labelledby="ai365AgDepBtns"><div class="ai365-ag-fldh"><span id="ai365AgDepBtns">' + E(T('자주 쓰는 요청 버튼')) + '</span>'
      + '<span class="mu" data-i18n-skip>' + n + ' / ' + DEP_BTN_MAX + '</span></div><div class="ai365-ag-dbtns" data-ag-dbtns>'
      + f.buttons.map(function (b, i) {
        const k = i + 1;
        return '<div class="ai365-ag-dbtn" data-ag-brow="' + i + '">'
          + '<input class="ai365-ag-in" data-ag-df="label" data-i="' + i + '" maxlength="' + DEP_LABEL_MAX + '" value="' + E(b.label) + '" placeholder="' + E(T('버튼 이름')) + '" aria-label="' + E(T('버튼 이름') + ' ' + k) + '" autocomplete="off" data-i18n-skip>'
          + '<textarea class="ai365-ag-in sm" data-ag-df="prompt" data-i="' + i + '" maxlength="' + DEP_PROMPT_MAX + '" rows="2" placeholder="' + E(T('누르면 보낼 요청')) + '" aria-label="' + E(T('누르면 보낼 요청') + ' ' + k) + '" data-i18n-skip>\n' + E(b.prompt) + '</textarea>'
          + '<div class="ops">'
          + '<button type="button" class="ai365-ag-ib" data-ag-bmv="up" data-i="' + i + '" aria-label="' + E(fmtT('버튼 {i} 위로', { i: k })) + '" title="' + E(T('위로')) + '"' + (i === 0 ? ' disabled' : '') + '>' + IC.up + '</button>'
          + '<button type="button" class="ai365-ag-ib" data-ag-bmv="down" data-i="' + i + '" aria-label="' + E(fmtT('버튼 {i} 아래로', { i: k })) + '" title="' + E(T('아래로')) + '"' + (i === n - 1 ? ' disabled' : '') + '>' + IC.down + '</button>'
          + '<button type="button" class="ai365-ag-ib danger" data-ag-bdel="' + i + '" aria-label="' + E(fmtT('버튼 {i} 삭제', { i: k })) + '" title="' + E(T('삭제')) + '">' + IC.trash + '</button>'
          + '</div></div>';
      }).join('')
      + '<button type="button" class="ai365-ag-btn sm" data-ag="dep-badd"' + (n >= DEP_BTN_MAX ? ' disabled' : '') + '>' + IC.plus + '<span>' + E(T('버튼 추가')) + '</span></button></div></div>';
  }
  function depToolsHtml(dep) {
    const f = dep.form, t = f.tools, codeOk = feat('code_run'), list = dep.conns;
    const on = {}, shown = {};
    t.connectors.forEach(function (id) { on[id] = true; });
    (list || []).forEach(function (c) { shown[String(c.id)] = true; });
    const chk = function (key, label, note, checked, off) {
      return '<label class="ai365-ag-dtool' + (off ? ' off' : '') + '"><input type="checkbox" class="ai365-ag-chk" data-ag-dt="' + key + '"' + (checked ? ' checked' : '') + (off ? ' disabled' : '') + '>'
        + '<span><span>' + E(T(label)) + '</span>' + (note ? '<span class="mu">' + E(T(note)) + '</span>' : '') + '</span></label>';
    };
    const seg = '<div class="ai365-ag-seg" role="radiogroup" aria-label="' + E(T('폴더가 필요한가요')) + '">' + DEP_FOLDER.map(function (v) {
      return '<label><input type="radio" name="ai365AgDepFolder" value="' + v + '" data-ag-dfold' + (f.folder === v ? ' checked' : '') + (t.files ? '' : ' disabled') + '><span>' + E(T(DEP_FOLDER_LABEL[v])) + '</span></label>';
    }).join('') + '</div>';
    const rows = (list || []).map(function (c) {
      const id = String(c.id), act = c.kind === 'action';
      return '<label class="ai365-ag-conn" title="' + E(c.description || '') + '"><input type="checkbox" data-ag-dconn="' + E(id) + '"' + (on[id] ? ' checked' : '') + '>'
        + '<span class="tx"><span class="nm" data-i18n-skip>' + E(c.name || id) + '</span><span class="ai365-ag-kd' + (act ? ' action' : '') + '">' + E(T(act ? '외부 실행' : '읽기 전용')) + '</span>'
        + (c.server_name || c.tool ? '<span class="sv" data-i18n-skip>' + E([c.server_name, c.tool].filter(Boolean).join(' · ')) + '</span>' : '') + '</span></label>';
    }).concat(list ? t.connectors.filter(function (id) { return !shown[id]; }).map(function (id) {   // 목록에 없는 id 는 남겨 두고 체크를 풀면 뺀다 / ids missing from the list stay until unchecked
      return '<label class="ai365-ag-conn gone"><input type="checkbox" data-ag-dconn="' + E(id) + '" checked><span class="tx"><span class="nm" data-i18n-skip>' + E(id) + '</span>'
        + '<span class="ai365-ag-kd gone">' + E(T('사용할 수 없음')) + '</span></span></label>';
    }) : []).join('');
    const connBody = !list ? '<div class="ai365-ag-none">' + E(T('연결 도구를 불러오지 못했습니다')) + '</div>'
      : (rows || '<div class="ai365-ag-none">' + E(T('관리 센터 › API · MCP 연결에 등록된 MCP 도구가 없습니다')) + '</div>');
    return '<fieldset class="ai365-ag-dtools"><legend>' + E(T('쓸 도구')) + '</legend>'
      + chk('web', '웹 검색', '웹 검색과 웹 페이지 읽기', t.web, false)
      + chk('files', '내 폴더', '쓰는 사람이 연 폴더의 파일을 읽고 씁니다', t.files, false) + seg
      + '<div class="ai365-ag-dtool"><span><span>' + E(T('연결 도구')) + '</span></span></div>'
      + '<div class="ai365-ag-dconns" data-ag-dconns>' + connBody + '</div>'
      // 서버에 격리 실행이 없으면 바꿀 수 없다(값은 그대로 보낸다: 저장은 되고 도구만 선언되지 않는다, 계약 B) / without an isolated runtime it cannot change (the value goes out as is: stored, just not declared, contract B)
      + chk('code', '코드 실행', codeOk ? '격리된 실행 환경에서 코드를 실행합니다' : '서버에 격리 실행 환경이 없습니다', t.code, !codeOk)
      + '</fieldset>';
  }
  function depWhen(ts) { const s = String(ts || ''); return /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(s) ? s.slice(0, 10) + ' ' + s.slice(11, 16) : s; }
  // 판 목록: 지금 판보다 새 판 = [이 판으로 바꾸기], 옛 판 = [이 판으로 되돌리기], 메모가 빈 판 = '(메모 없음)'(E4)
  // The version list: newer than the current one = [Switch to this version], older = [Roll back to this version], an empty note = '(no note)' (E4)
  function depVersionsHtml(dep) {
    const L = dep.linked, n = Number(L.current_version) || 0;
    let h = '';
    if (dep.vLoading && !dep.versions) h += '<div class="ai365-ag-dwait"><div class="ln"><span class="ai365-ag-spin" aria-hidden="true"></span><span>' + E(T('불러오는 중…')) + '</span></div></div>';
    else if (!dep.versions) h += '<div class="ai365-ag-none" data-i18n-skip>' + E(errT(dep.vErr) || T('버전을 불러오지 못했습니다')) + '</div>';
    else if (!dep.versions.length) h += '<div class="ai365-ag-none">' + E(T('배포한 판이 없습니다')) + '</div>';
    else {
      h += '<div class="ai365-ag-dvers" role="list">' + dep.versions.map(function (v) {
        const vn = Number(v.n) || 0, cur = v.current === true || vn === n, lb = vn > n ? '이 판으로 바꾸기' : '이 판으로 되돌리기';
        return '<div class="ai365-ag-dver' + (cur ? ' cur' : '') + '" role="listitem" data-ag-dver="' + vn + '"><span class="n" data-i18n-skip>' + E(fmtT('{n}판', { n: vn })) + '</span>'
          + '<span class="tm" data-i18n-skip>' + E(depWhen(v.created)) + '</span>'
          + (v.note ? '<span class="nt" data-i18n-skip title="' + E(v.note) + '">' + E(v.note) + '</span>' : '<span class="nt mu">' + E(T('(메모 없음)')) + '</span>')
          + (cur ? '<span class="ai365-ag-dst published">' + E(T('현재')) + '</span>'
            : '<button type="button" class="ai365-ag-btn sm" data-ag-drb="' + vn + '" aria-label="' + E(T(lb) + ' ' + fmtT('{n}판', { n: vn })) + '">' + E(T(lb)) + '</button>') + '</div>';
      }).join('') + '</div>';
    }
    const c = dep.confirm;
    if (c && c.kind === 'rollback') {
      const q = fmtT(c.up ? '{n}판으로 바꿀까요?' : '{n}판으로 되돌릴까요?', { n: c.n });
      h += '<div class="ai365-ag-dconf" role="group" aria-label="' + E(q) + '"><b>' + E(q) + '</b>'
        + '<span>' + E(T('새 대화부터 이 판을 씁니다. 이미 시작한 대화는 그 판 그대로입니다.')) + '</span>'
        + '<div class="acts"><button type="button" class="ai365-ag-btn" data-ag="dep-cno">' + E(T('취소')) + '</button>'
        + '<button type="button" class="ai365-ag-btn pri" data-ag="dep-cyes" data-i18n-skip>' + E(word(c.up ? DEP_WORD.fwd : DEP_WORD.back)) + '</button></div></div>';
    }
    if (n > 0) h += '<div class="ai365-ag-dacts2">' + (L.status === 'published'
      ? '<button type="button" class="ai365-ag-btn" data-ag="dep-unpub">' + E(T('배포 내리기')) + '</button>'
      : '<button type="button" class="ai365-ag-btn" data-ag="dep-pub">' + E(T('다시 올리기')) + '</button>') + '</div>';
    return h;
  }
  function depDoneHtml(dep, wrap) {
    const a = dep.result || {}, n = Number(a.current_version !== undefined && a.current_version !== null ? a.current_version : a.version) || 0;
    return wrap('<div class="ai365-ag-ddone" role="status"><span class="ic">' + IC.check + '</span><span data-i18n-skip>'
      + E(fmtT("'{name}' {n}판을 배포했습니다. 이제 AI Agent 에서 모두가 쓸 수 있습니다.", { name: a.name || (dep.form && dep.form.name) || '', n: n })) + '</span></div>',
    '<button type="button" class="ai365-ag-btn" data-ag-dlg="cancel">' + E(T('닫기')) + '</button>'
      + '<button type="button" class="ai365-ag-btn pri" data-ag="dep-view">' + E(T('AI Agent 에서 보기')) + '</button>');
  }

  /* 입력 · 클릭: 양식을 고치면 dirty(닫을 때 확인, L3) / input and clicks: an edit marks the form dirty (closing asks, L3) */
  function depInput(e) {
    const dep = S.dep, t = e.target;
    // 6차 F ①: 파일 · 폴더 체크(폴더 = 아래 전부: 다 골라져 있으면 모두 빼고, 아니면 모두 넣는다) / phase 6 F step 1: file and folder
    // checkboxes (a folder covers everything below: when all are chosen it clears them, else it chooses them all)
    if (dep && dep.pick && dep.step === 'pick' && t && t.matches && e.type === 'change') {
      const pk = dep.pick;
      if (t.matches('[data-ag-pf]')) { pickSet([t.getAttribute('data-ag-pf')], t.checked); return; }
      if (t.matches('[data-ag-pd]')) {
        const n = pk.dirs[t.getAttribute('data-ag-pd')];
        if (n) pickSet(n.all, !n.all.every(function (p) { return pk.sel[p]; }));
        return;
      }
    }
    if (!dep || !dep.form || !t || !t.matches) return;
    const f = dep.form;
    if (t.matches('[data-ag-df]')) {
      const k = t.getAttribute('data-ag-df'), i = Number(t.getAttribute('data-i'));
      if (k === 'name' || k === 'description') f[k] = t.value;
      else if (k === 'note') dep.note = t.value;
      else if ((k === 'label' || k === 'prompt') && f.buttons[i]) f.buttons[i][k] = t.value;
      dep.dirty = true;
      return;
    }
    if (e.type !== 'change') return;
    if (t.matches('[data-ag-dt]')) {
      const k = t.getAttribute('data-ag-dt');
      if (!(k in f.tools)) return;
      f.tools[k] = !!t.checked; dep.dirty = true;
      if (k === 'files') { f.folder = t.checked ? (f.folder === 'none' ? 'optional' : f.folder) : 'none'; depPaint(); }   // 내 폴더를 끄면 폴더는 '필요 없음'으로 고정 / without files the folder is fixed to none
      return;
    }
    if (t.matches('[data-ag-dfold]')) { if (t.checked && DEP_FOLDER.indexOf(t.value) >= 0) { f.folder = t.value; dep.dirty = true; } return; }
    if (t.matches('[data-ag-dconn]')) {
      const id = t.getAttribute('data-ag-dconn'), at = f.tools.connectors.indexOf(id);
      if (t.checked && at < 0) f.tools.connectors.push(id); else if (!t.checked && at >= 0) f.tools.connectors.splice(at, 1);
      dep.dirty = true;
    }
  }
  function depClick(e, d) {
    const dep = S.dep;
    if (!dep || S.dlg !== d) return;
    const t = e.target.closest('[data-ag], [data-ag-dtab], [data-ag-bmv], [data-ag-bdel], [data-ag-drb], [data-ag-pt]');
    if (!t || t.disabled || d.busy) return;
    const f = dep.form;
    if (t.hasAttribute('data-ag-pt')) { pickToggle(t.getAttribute('data-ag-pt')); return; }   // 6차 F: 폴더 펼치기 · 접기 / phase 6 F: expand or fold a folder
    const pk = dep.pick, pag = t.getAttribute('data-ag');
    if (pk && dep.step === 'pick') {   // 6차 F ① 단추 / phase 6 F step-1 buttons
      if (pag === 'pick-sugg') { pk.sel = {}; pk.files.forEach(function (x) { if (x.suggested) pk.sel[x.path] = true; }); pickSync(); return; }
      if (pag === 'pick-all') { pk.sel = {}; pk.root.all.forEach(function (p) { pk.sel[p] = true; }); pickSync(); return; }
      if (pag === 'pick-none') { pk.sel = {}; pickSync(); return; }
      if (pag === 'pick-next') { depNext(); return; }
    }
    if (pag === 'pick-back') { depBack(); return; }
    if (t.hasAttribute('data-ag-dtab')) {
      const k = t.getAttribute('data-ag-dtab');
      if (dep.tab === k) return;
      dep.tab = k; dep.confirm = null;
      depPaint(); depFocus('[data-ag-dtab="' + k + '"]');
      if (k === 'versions' && !dep.vLoading) depLoadVersions();
      return;
    }
    if (t.hasAttribute('data-ag-bmv') && f) {   // 위 · 아래로 옮기고 초점은 옮긴 줄의 같은 버튼(끝이면 반대 버튼) / move; focus follows the row's same button (the other one at an edge)
      const i = Number(t.getAttribute('data-i')), dir = t.getAttribute('data-ag-bmv') === 'up' ? -1 : 1, j = i + dir;
      if (j < 0 || j >= f.buttons.length) return;
      const x = f.buttons[i]; f.buttons[i] = f.buttons[j]; f.buttons[j] = x;
      dep.dirty = true;
      depPaint();
      const same = S.dlg.el.querySelector('[data-ag-bmv="' + (dir < 0 ? 'up' : 'down') + '"][data-i="' + j + '"]');
      depFocus(same && !same.disabled ? '[data-ag-bmv="' + (dir < 0 ? 'up' : 'down') + '"][data-i="' + j + '"]' : '[data-ag-bmv="' + (dir < 0 ? 'down' : 'up') + '"][data-i="' + j + '"]');
      return;
    }
    if (t.hasAttribute('data-ag-bdel') && f) {
      const i = Number(t.getAttribute('data-ag-bdel'));
      f.buttons.splice(i, 1);
      dep.dirty = true;
      depPaint();
      depFocus(f.buttons.length ? '[data-ag-df="label"][data-i="' + Math.min(i, f.buttons.length - 1) + '"]' : '[data-ag="dep-badd"]');
      return;
    }
    if (t.hasAttribute('data-ag-drb')) {
      const vn = Number(t.getAttribute('data-ag-drb'));
      dep.confirm = { kind: 'rollback', n: vn, up: !!(dep.linked && vn > (Number(dep.linked.current_version) || 0)) };
      depPaint(); depFocus('[data-ag="dep-cyes"]');
      return;
    }
    const ag = t.getAttribute('data-ag');
    if (ag === 'dep-badd' && f) {
      if (f.buttons.length >= DEP_BTN_MAX) return;
      f.buttons.push({ label: '', prompt: '' });
      dep.dirty = true;
      depPaint(); depFocus('[data-ag-df="label"][data-i="' + (f.buttons.length - 1) + '"]');
    } else if (ag === 'dep-skip') { dep.showSkip = !dep.showSkip; depPaint(); depFocus('[data-ag="dep-skip"]'); }
    else if (ag === 'dep-inc') { dep.showInc = !dep.showInc; depPaint(); depFocus('[data-ag="dep-inc"]'); }
    else if (ag === 'deploy-try') depSubmit('try');
    else if (ag === 'deploy-go') depSubmit('go');
    else if (ag === 'dep-retry') depResume();   // 6차: 훑기 · 묶음 · 양식 중 실패한 곳부터 / phase 6: from the failed step (scan, bundle or form)
    else if (ag === 'dep-fs') depFsFix(dep, d);   // 선택 창 · 권한 창은 이 클릭 안에서 / the picker or prompt opens inside this click
    else if (ag === 'dep-cno') { dep.confirm = null; depPaint(); depFocus('[data-ag-drb]'); }
    else if (ag === 'dep-cyes') depRollback();
    else if (ag === 'dep-unpub') depStatus('unpublished');
    else if (ag === 'dep-pub') depStatus('published');
    else if (ag === 'dep-view') { const a = dep.result; closeDialog(); depGo({ agent: a && a.id ? String(a.id) : '' }); }
  }

  /* ── 내 컴퓨터 폴더(브라우저) 세션(2026-10-20, 계약 F) / browser-folder sessions (2026-10-20, contract F) ──
     핸들 저장(IndexedDB) · 권한 · 선택 창 · 세션 만들기 · 서버의 도구 요청 실행(원시 op, 계약 B2) · 안내 줄 · 파일 트리와 뷰어.
     선택 창(showDirectoryPicker)과 권한 창(requestPermission)은 사용자 제스처 안에서만 열리므로 클릭 처리기에서 await 없이 바로 부른다.
     Handle storage (IndexedDB), permissions, the picker, session creation, running the server's tool requests (primitive ops,
     contract B2), the bar, and the file tree and viewer. The picker (showDirectoryPicker) and the permission prompt
     (requestPermission) open only inside a user gesture, so click handlers call them at once, before any await. */

  // IndexedDB ai365_agentic_fs / handles(key = 세션 id, value = {name, handle, ts}). 실패(저장소 없음 · 복제할 수 없는 가짜 핸들)는 조용히 null
  // IndexedDB ai365_agentic_fs / handles (key = session id, value = {name, handle, ts}); failures (no storage, uncloneable fake handles) quietly give null
  function idb() {
    if (!S.fsDb) {
      S.fsDb = new Promise(function (resolve) {
        let req;
        try { req = window.indexedDB.open(FS_DB, 1); } catch (e) { resolve(null); return; }
        req.onupgradeneeded = function () { try { req.result.createObjectStore(FS_STORE); } catch (e) { /* 이미 있음 / already there */ } };
        req.onsuccess = function () { resolve(req.result); };
        req.onerror = req.onblocked = function () { resolve(null); };
      });
    }
    return S.fsDb;
  }
  function idbRun(mode, fn) {
    return idb().then(function (db) {
      if (!db) return null;
      return new Promise(function (resolve) {
        let tx, req;
        try { tx = db.transaction(FS_STORE, mode); req = fn(tx.objectStore(FS_STORE)); } catch (e) { resolve(null); return; }
        tx.oncomplete = function () { resolve(req ? req.result : null); };
        tx.onerror = tx.onabort = function () { resolve(null); };
      });
    }).catch(function () { return null; });
  }
  function idbDel(sid) { return idbRun('readwrite', function (st) { return st.delete(sid); }); }
  function fsHandleOk(h) { return !!(h && h.kind === 'directory' && typeof h.getDirectoryHandle === 'function' && typeof h.getFileHandle === 'function'); }
  function fsSave(sid, name, h) {
    if (sid && fsHandleOk(h)) idbRun('readwrite', function (st) { return st.put({ name: String(name || h.name || ''), handle: h, ts: Date.now() }, sid); });
  }
  // 세션의 핸들: 그 세션 id 의 것만(메모리 → IndexedDB). 이름이 같은 다른 세션의 핸들은 빌리지 않는다: 이름이 같은 다른 폴더를 조용히
  // 연결하던 문제(적대 검토 2026-10-20 HIGH). 없으면 안내 줄 nohandle + [폴더 열기]. /clear 의 새 세션은 fsCarry 가 명시적으로 옮긴다
  // A session's handle: only that session id's (memory, then IndexedDB). Another session's handle is never borrowed by name, which
  // silently connected a different folder with the same name (review 2026-10-20, HIGH); without one the bar shows nohandle and
  // [Open folder]. fsCarry moves the handle explicitly to the new session made by /clear
  function fsFind(s) {
    const mem = S.fs[s.id];
    if (mem && fsHandleOk(mem.handle)) return Promise.resolve(mem.handle);
    return idbRun('readonly', function (st) { return st.get(s.id); }).then(function (rec) { return rec && fsHandleOk(rec.handle) ? rec.handle : null; });
  }
  // /clear 응답을 받은 탭: 옛 세션의 핸들(같은 세션의 폴더)을 새 세션으로 옮겨 저장한다. 옛 세션의 핸들은 그대로 둔다
  // The tab that got the /clear answer carries the old session's handle (the same session's folder) to the new one and stores it;
  // the old session keeps its handle
  function fsCarry(oldId, s) {
    const f = S.fs[oldId];
    if (!s || !s.id || !isBrowser(s) || !f || !fsHandleOk(f.handle)) return;
    S.fs[s.id] = { handle: f.handle, name: f.name, perm: f.perm };
    fsSave(s.id, f.name, f.handle);
  }
  // 읽기 · 쓰기 권한: 'granted' | 'prompt' | 'denied'. ask = requestPermission(제스처 안). 메서드가 없는 브라우저는 허용으로 본다
  // Read-write permission: 'granted' | 'prompt' | 'denied'; ask = requestPermission (inside a gesture). Browsers without the method count as granted
  function fsPerm(h, ask) {
    const fn = h && (ask ? h.requestPermission : h.queryPermission);
    if (typeof fn !== 'function') return Promise.resolve('granted');
    let p;
    try { p = fn.call(h, { mode: 'readwrite' }); } catch (e) { return Promise.resolve('prompt'); }
    return Promise.resolve(p).then(function (st) { return st === 'granted' || st === 'denied' ? st : 'prompt'; }, function () { return 'prompt'; });
  }
  function fsEnt() { return S.cur ? S.fs[S.cur.id] || null : null; }
  function fsReady() { const f = fsEnt(); return !!(f && f.handle && f.perm === 'granted'); }
  // 안내 줄 상태: '' = 숨김(준비됨 · 서버 폴더 · 핸들 찾는 중) | 'nohandle' | 'prompt' | 'denied'
  // The bar state: '' hides it (ready, a server folder, or the handle still being looked up) | 'nohandle' | 'prompt' | 'denied'
  function fsBarState() {
    const c = S.cur;
    if (!c || !isBrowser(c) || S.sessLoading || S.sessErr || S.fsChk === c.id) return '';
    const f = S.fs[c.id];
    if (!f || !f.handle) return 'nohandle';
    if (f.perm === 'granted') return '';
    return f.perm === 'denied' ? 'denied' : 'prompt';
  }
  // 환경 패널 · 트리의 연결 상태 [클래스, 글](찾는 중이면 null) / the connection state for the panel and the tree [class, text] (null while looking up)
  function fsStateLabel() {
    const c = S.cur;
    if (!c || !isBrowser(c) || S.fsChk === c.id) return null;
    const f = S.fs[c.id];
    if (!f || !f.handle) return ['no', '연결 안 됨'];
    return f.perm === 'granted' ? ['ok', '연결됨'] : ['ask', '허용 필요'];
  }
  function fsWaiting() { return S.cur ? FQ.waiting(S.cur.id) : 0; }
  // 사전 문구의 {name} · {n} 등을 한 번에 채운다(넣은 값 안의 {…}는 다시 바꾸지 않는다) / fill {name}, {n} and the like in one pass (inserted values are not rescanned)
  function fmtT(ko, vars) {
    vars = vars || {};
    return T(ko).replace(/\{(\w+)\}/g, function (m, k) { return Object.prototype.hasOwnProperty.call(vars, k) ? String(vars[k]) : m; });
  }
  // 안내 줄(계약 F4). 같은 상태면 글 · 버튼만 제자리에서 바꾼다(눌린 버튼을 떼지 않게). 지원하지 않는 브라우저는 버튼 없이 안내만
  // The bar (contract F4); the same state updates the text and button in place (never detaching a pressed button). Unsupported browsers get the note only
  function paintFsBar() {
    const st = fsBarState(), bar = R.fsbar;
    S.fsBar = st;
    if (!bar) return;
    if (!st) { bar.hidden = true; bar.removeAttribute('data-state'); bar.innerHTML = ''; return; }
    const name = (S.cur && S.cur.folder) || '', n = fsWaiting(), can = fsAvail();
    const spec = !can ? [S.fsOk ? FS_OFF : FS_NO, '', ''] : (FS_BAR[st] || FS_BAR.denied);
    const key = st + (can ? '' : '!');
    if (bar.getAttribute('data-state') !== st || bar.getAttribute('data-key') !== key || !bar.querySelector('.tx')) {
      bar.setAttribute('data-state', st);
      bar.setAttribute('data-key', key);
      bar.innerHTML = '<span class="ic">' + IC.laptop + '</span><span class="tx" data-i18n-skip></span>'
        + (spec[2] ? '<button type="button" class="ai365-ag-btn sm pri" data-ag="' + spec[2] + '"></button>' : '');
    }
    bar.querySelector('.tx').textContent = fmtT(spec[0], { name: name }) + (n ? ' · ' + fmtT(FS_WAIT, { n: n }) : '');
    const b = bar.querySelector('button');
    if (b) { b.textContent = T(spec[1]); b.disabled = S.fsBusy; }
    bar.hidden = false;
  }

  // 세션을 열 때: 핸들을 찾고 권한을 (창 없이) 물어 안내 줄 · 환경 패널 · 트리를 맞춘다 / on open: find the handle, query the permission without a prompt, then sync the bar, panel and tree
  function fsAttach() {
    const c = S.cur;
    if (!c || !isBrowser(c)) return;
    const sid = c.id, tok = S.openTok;
    S.fsChk = sid;
    fsFind(c).then(function (h) {
      if (tok !== S.openTok) return null;
      if (!h) { delete S.fs[sid]; return null; }
      const old = S.fs[sid];
      S.fs[sid] = { handle: h, name: String(h.name || ''), perm: old && old.handle === h ? old.perm : '' };   // name = 실제 폴더 이름 / the real folder name
      return fsPerm(h, false).then(function (perm) { const f = S.fs[sid]; if (f && f.handle === h) f.perm = perm; });
    }).catch(noop).then(function () {
      if (tok !== S.openTok) return;
      if (S.fsChk === sid) S.fsChk = '';
      fsChanged(true);
    });
  }
  // 핸들 · 권한이 바뀐 뒤: 안내 줄 · 환경 패널 · 트리 · 뷰어 · 대기 요청(reset = 트리를 새 핸들에서 다시) / after a handle or permission change (reset = reload the tree from the new handle)
  function fsChanged(reset) {
    if (!S.on || !S.cur || !isBrowser()) return;
    paintFsBar(); paintSec('env');
    if (fsReady()) {
      if (S.tree && S.tree.browser) {
        if (reset || !S.tree.nodes[''] || !S.tree.nodes[''].entries) {
          S.tree.nodes = {};
          loadDir('');
          Object.keys(S.tree.open).forEach(function (p) { if (S.tree.open[p]) loadDir(p); });
        } else refreshTree();
      }
      refreshViewer();
      fsPump(); fsSync();
    }
    paintSec('files');
  }
  // 권한 오류(denied) 뒤 다시 물어 본다(창 없이) / re-query after a denied answer (no prompt)
  function fsRecheck(sid) {
    const f = S.fs[sid];
    if (!f || !f.handle) return;
    fsPerm(f.handle, false).then(function (perm) {
      const g = S.fs[sid];
      if (!g || g.handle !== f.handle || g.perm === perm) return;
      g.perm = perm;
      if (S.cur && S.cur.id === sid) fsChanged(false);
    });
  }

  // 선택 창: 제스처 안에서 바로 부른다. mode 를 모르는 브라우저(TypeError)는 인자 없이 다시. 취소(AbortError) = null
  // The picker, called at once inside the gesture; a browser that rejects the options (TypeError) is retried without them; a cancel (AbortError) gives null
  function fsPick() {
    let p;
    try { p = window.showDirectoryPicker({ id: 'ai365-agentic', mode: 'readwrite', startIn: 'desktop' }); } catch (e) { p = Promise.reject(e); }
    return Promise.resolve(p).catch(function (err) {
      if (err && (err.name === 'TypeError' || err instanceof TypeError)) return window.showDirectoryPicker();
      throw err;
    }).then(function (h) { return fsHandleOk(h) ? h : null; }, function (err) {
      if (err && err.name === 'AbortError') return null;
      throw err;
    });
  }
  function fsPickErr() { say(T(FS_PICK_ERR)); }
  function fsDefaults() {
    const st = S.settings || {};
    return { model: st.default_model || (S.models[0] && S.models[0].id) || '',
      perm_mode: st.default_perm === 'ask' || (st.default_perm === 'plan' && v2()) ? st.default_perm : 'auto' };
  }
  // POST /sessions {kind:'browser', folder: 핸들 이름, …}(계약 E) → 핸들을 메모리 · IndexedDB 에 / … then keep the handle in memory and IndexedDB
  function fsCreate(h, fields) {
    return api(BASE + '/sessions', 'POST', withActing(Object.assign({ kind: 'browser', folder: h.name }, fields || {}))).then(function (r) {
      const s = r && r.session;
      if (!s || !s.id) throw new Error(T('세션을 불러오지 못했습니다'));
      S.fs[s.id] = { handle: h, name: String(h.name || ''), perm: '' };
      fsSave(s.id, h.name, h);
      return s;
    });
  }
  function fsOpenNew(s) { if (!s || !S.on) return; upsert(s); openSession(s.id); }
  // 새 세션 대화 상자의 [내 컴퓨터 폴더 열기…]: 고른 폴더 + 대화 상자의 제목 · 모델 · 권한 모드로 만든다(계약 F2)
  // [Open a folder on my computer…] in the new-session dialog: create with the picked folder and the dialog's title, model and mode (contract F2)
  function fsDialogOpen(d, btn) {
    if (S.fsBusy) return;
    S.fsBusy = true;
    const picked = fsPick();   // 제스처 안 / inside the gesture
    btn.disabled = true;
    picked.then(function (h) {
      S.fsBusy = false;
      if (S.dlg !== d) return null;
      btn.disabled = false;
      if (!h) return null;   // 취소 = 아무것도 안 함 / a cancel does nothing
      const val = function (f) { const el = d.el.querySelector('[data-ag-f="' + f + '"]'); return el ? el.value.trim() : ''; };
      const fields = { model: val('model'), perm_mode: val('perm') || 'auto' }, title = val('title');
      if (title) fields.title = title;
      dlgErr(d, ''); dlgBusy(d, true);
      return fsCreate(h, fields).then(function (s) {
        if (S.dlg !== d) { if (S.on) upsert(s); return; }
        closeDialog();
        fsOpenNew(s);
      }, function (err) {
        if (S.dlg !== d) return;
        dlgBusy(d, false); dlgErr(d, err.message);
      });
    }, function () {
      S.fsBusy = false;
      if (S.dlg === d) btn.disabled = false;
      fsPickErr();
    });
  }
  // 빈 화면의 [내 컴퓨터 폴더 열기]: 선택 창 → 설정 기본 모델 · 권한으로 만든다 / the empty state's button: picker, then create with the default model and mode
  function fsQuickOpen() {
    if (S.fsBusy || !S.on) return;
    S.fsBusy = true;
    const picked = fsPick();   // 제스처 안 / inside the gesture
    const b = R.tx && R.tx.querySelector('[data-ag="fsopen"]');
    if (b) b.disabled = true;   // 제자리에서(눌린 버튼을 떼지 않게) / in place, never detaching the pressed button
    picked.then(function (h) {
      S.fsBusy = false;
      if (!h || !S.on) { if (S.on && !S.cur) paintTranscript(); return null; }
      S.fsMaking = true;
      if (!S.cur) paintTranscript();
      return fsCreate(h, fsDefaults()).then(function (s) { S.fsMaking = false; fsOpenNew(s); }, function (err) {
        S.fsMaking = false;
        if (S.on && !S.cur) paintTranscript();
        say(err.message);
      });
    }, function () { S.fsBusy = false; if (S.on && !S.cur) paintTranscript(); fsPickErr(); });
  }
  // 채팅 컴포저 + 메뉴(adapter G 절): 제스처 안에서 선택 창 → showView('work') 로 셸 마운트 → 첫 불러오기가 끝나면 만들어 연다
  // The chat composer's + menu (adapter, section G): picker inside the gesture, showView('work') mounts the shell, then create and open once loaded
  function fsOpenFromComposer() {
    if (typeof window.showDirectoryPicker !== 'function' || S.fsBusy) return Promise.resolve(null);
    S.fsOk = true;
    S.fsBusy = true;
    return fsPick().then(function (h) {
      S.fsBusy = false;
      if (!h) return null;
      return new Promise(function (resolve) {
        if (S.fsPend) S.fsPend.resolve(null);   // 앞서 기다리던 것은 새것으로 바꾼다 / an older pending pick is replaced
        S.fsPend = { handle: h, resolve: resolve };
        if (!S.on && typeof window.showView === 'function') window.showView('work');   // 마운트 → load() 끝에서 fsRunPend / mount; load() ends with fsRunPend
        if (!S.on) { S.fsPend = null; resolve(null); return; }   // 메뉴 권한이 없어 셸이 열리지 않았다 / the shell did not open (no menu permission)
        if (S.ready) fsRunPend();
      });
    }, function () { S.fsBusy = false; fsPickErr(); return null; });
  }
  // 셸이 마운트되고 첫 불러오기(설정 · 세션 목록)가 끝나면 기다리던 + 메뉴 세션을 만든다 → 기다리던 것이 있었으면 true
  // Once mounted and loaded (settings and the session list), create the waiting + menu session → true when one was waiting
  function fsRunPend() {
    const p = S.fsPend;
    if (!p || !S.on) return false;
    S.fsPend = null;
    if (S.bfOff) { say(T(FS_OFF)); p.resolve(null); return false; }   // 서버가 껐다 → 만들지 않고 셸만 / turned off by the server: no session, just the shell
    S.fsMaking = true;
    renderAll();
    fsCreate(p.handle, fsDefaults()).then(function (s) { S.fsMaking = false; fsOpenNew(s); p.resolve(s); }, function (err) {
      S.fsMaking = false;
      if (S.on) renderAll();
      say(err.message);
      p.resolve(null);
    });
    return true;
  }
  // 메뉴 '폴더 다시 연결…' · 안내 줄 [폴더 열기]: 선택 창 → 세션 폴더와 이름이 다르면 window.confirm 으로 확인받은 뒤에만 연결하고(적대 검토
  // 2026-10-20, 종전 계약 F4 의 토스트 대신), 저장 이름은 실제 폴더 이름(세션 제목 · 폴더 이름은 그대로)
  // The menu's 'Reconnect folder…' and the bar's [Open folder]: picker; a folder named unlike the session folder connects only after
  // a window.confirm (review 2026-10-20, replacing contract F4's toast), stored under its real name (the session title and folder stay)
  // 끝나면 풀리는 약속을 돌려준다(배포 대화 상자가 연결된 뒤 이어서 한다, 5차) / returns a promise settled when done (the deploy dialog continues after it, phase 5)
  function fsRelink() {
    const c = S.cur;
    if (!c || !isBrowser(c) || !fsAvail() || S.fsBusy) return Promise.resolve(null);
    const sid = c.id;
    S.fsBusy = true;
    const picked = fsPick();   // 제스처 안 / inside the gesture
    paintFsBar();
    return picked.then(function (h) {
      S.fsBusy = false;
      if (!h) { paintFsBar(); return null; }   // 취소 / cancelled
      if (h.name !== c.folder && !window.confirm(fmtT(FS_RELINK, { folder: c.folder, name: h.name }))) {
        paintFsBar();
        return null;
      }
      S.fs[sid] = { handle: h, name: String(h.name || ''), perm: '' };
      fsSave(sid, h.name, h);
      return fsPerm(h, false).then(function (perm) {
        const f = S.fs[sid];
        if (f && f.handle === h) f.perm = perm;
        if (S.cur && S.cur.id === sid) fsChanged(true); else paintFsBar();
      });
    }, function () { S.fsBusy = false; paintFsBar(); fsPickErr(); });
  }
  // 안내 줄 [허용] · [다시 시도]: 제스처 안에서 requestPermission / the bar's [Allow] and [Retry]: requestPermission inside the gesture
  function fsGrant() {
    const c = S.cur, f = c && S.fs[c.id];
    if (!f || !f.handle || S.fsBusy) return Promise.resolve(null);
    const sid = c.id, h = f.handle;
    S.fsBusy = true;
    const asked = fsPerm(h, true);   // 제스처 안 / inside the gesture
    paintFsBar();
    return asked.then(function (perm) {
      S.fsBusy = false;
      const g = S.fs[sid];
      if (g && g.handle === h) g.perm = perm;
      if (S.cur && S.cur.id === sid) fsChanged(false); else paintFsBar();
    });
  }

  /* 도구 요청(계약 F3): 스트림의 tool_request · GET …/tool-requests 로 받아 핸들이 준비되면 실행하고 POST …/tool-results 로 답한다.
     409(다른 탭이 먼저 답함) · 404(이미 끝남)는 무시한다. Tool requests (contract F3): received from the stream's tool_request and
     GET …/tool-requests, run once the handle is ready and answered with POST …/tool-results; 409 (another tab answered first)
     and 404 (already finished) are ignored.
     5차(2026-12-26, 계약 5 G): AI Agent 화면(static/ai_agent.js)도 같은 대기열을 쓰도록 공장 함수 fsQueue(host)로 묶었다(복사본 없음).
     host = { ready(sid) → 그 세션의 허용된 폴더 핸들 | null, changed() → 대기 수를 보이는 곳을 다시 그림, denied(sid) → 권한 다시 확인 }.
     셸은 FQ 하나를 만들어 아래 얇은 함수들(onToolRequest · fsSync · fsPump · fsDropWaiting · fsWaiting)로 쓴다.
     Phase 5 (2026-12-26, contract 5 G): bundled into the factory fsQueue(host) so the AI Agent view (static/ai_agent.js) uses the same
     queue (no copy). host = { ready(sid) → that session's granted folder handle | null, changed() → repaint what shows the waiting
     count, denied(sid) → re-check the permission }. The shell makes one FQ and uses it through the thin functions below. */
  /* 답 보내기(적대 검토 2026-10-20 MEDIUM): 2xx · 404(모름) · 409(이미 끝남) · 그 밖 4xx 면 끝, HTTP 상태가 없는 실패(네트워크 ·
     서버 재시작)와 5xx 는 답을 보관하고 1 · 2 · 4 · 4초 뒤 다시(모두 5번). 그래도 못 보내면 보관해 두고 재접속(sync) 때 먼저 다시 보낸다.
     Sending an answer (review 2026-10-20, MEDIUM): 2xx, 404 (unknown), 409 (finished) and other 4xx settle it; a failure without
     an HTTP status (network, server restart) and 5xx keep the answer and retry after 1, 2, 4 and 4 s (five tries in all). Still
     undelivered, it stays stored and goes out first on the next reconnect (sync). */
  const FS_SEND_TRIES = 5, FS_SEND_WAIT = [1000, 2000, 4000, 4000];
  function fsQueue(host) {
    const req = {}, seen = {}, out = {};   // request_id → 요청 · 답했거나 끝난 id · 보내지 못한 답 / requests, answered or finished ids, undelivered answers
    function add(sid, r) {
      const id = String(r.request_id);
      if (req[id] || seen[id]) return false;
      req[id] = { id: id, sid: sid, op: String(r.op || ''), args: (r.args && typeof r.args === 'object') ? r.args : {}, at: Date.now(), running: false };
      return true;
    }
    // 스트림의 tool_request 하나: done = 누군가 답했거나 시간 초과 · 중단 · 삭제로 끝났다, 아니면 sid 세션의 새 요청('' = 받지 않음)
    // One stream tool_request: done = answered by someone or ended by a timeout, stop or delete; otherwise a new request of session sid ('' = not taken)
    function take(sid, p) {
      if (!p || !p.request_id) return;
      const id = String(p.request_id);
      if (p.done) {
        seen[id] = true;
        if (out[id]) settle(id);   // 아직 보내던 답은 그만 보낸다 / stop retrying an undelivered answer
        else if (req[id] && !req[id].running) delete req[id];
        host.changed();
        return;
      }
      if (sid && add(sid, p)) { host.changed(); pump(sid); }
    }
    // 대기 요청을 서버 목록과 맞춘다: 새것은 넣고, 이 GET 보다 먼저 받았는데 목록에 없는 것은 끝난 것이라 뺀다(stale() = 화면이 바뀌어 버릴 답)
    // Sync with the server's list: add new ones; ones received before this GET but missing from the list are finished and dropped (stale() = an answer to discard)
    function sync(sid, stale) {
      const t0 = Date.now();
      resend(sid);   // 보관한 답 먼저 / the stored answers first
      api(sessUrl(sid, '/tool-requests') + qs()).then(function (d) {
        if (stale && stale()) return;
        const live = {};
        ((d && Array.isArray(d.requests)) ? d.requests : []).forEach(function (r) { if (r && r.request_id) { live[String(r.request_id)] = true; add(sid, r); } });
        Object.keys(req).forEach(function (k) { const q = req[k]; if (q.sid === sid && !q.running && q.at < t0 && !live[k]) delete req[k]; });
        host.changed(); pump(sid);
      }).catch(noop);   // 다음 접속 때 다시 / retried on the next connect
    }
    function pump(sid) {
      const h = sid ? host.ready(sid) : null;
      if (!h) { host.changed(); return; }
      Object.keys(req).forEach(function (k) { const q = req[k]; if (q.sid === sid && !q.running) run(q, h); });
    }
    function run(q, h) {
      q.running = true;
      fsExec(h, q.op, q.args).then(function (result) { return { ok: true, result: result, error: '', code: '' }; }, function (err) {
        const e = fsMap(err, 'exec', (q.args || {}).path);
        const ans = { ok: false, result: null, error: e.message, code: e.fsCode };
        // too_big 은 크기도 싣는다(계약 5 덧붙임 X4: 맨 위 size, 같은 값을 result 에도) / too_big carries the size (addendum X4: top-level size, mirrored in result)
        if (typeof e.size === 'number') { ans.size = e.size; ans.result = { size: e.size }; }
        return ans;
      }).then(function (ans) {
        if (ans.code === 'denied') host.denied(q.sid);
        send(q, withActing(Object.assign({ request_id: q.id }, ans)));
      });
    }
    function send(q, body) {
      const o = out[q.id] || (out[q.id] = { q: q, body: body, tries: 0, timer: null, busy: false });
      if (o.busy) return;
      clearTimeout(o.timer); o.timer = null;
      o.busy = true; o.tries += 1;
      api(sessUrl(q.sid, '/tool-results'), 'POST', o.body).then(function () { settle(q.id); }, function (err) {
        o.busy = false;
        if (out[q.id] !== o) return;   // 그사이 done 으로 끝났다 / finished meanwhile by a done notice
        if (err && err.status && err.status < 500) { settle(q.id); return; }
        if (o.tries < FS_SEND_TRIES) o.timer = setTimeout(function () { send(q, o.body); }, FS_SEND_WAIT[Math.min(o.tries, FS_SEND_WAIT.length) - 1]);
      });
    }
    // 끝난 요청: 보관한 답 · 대기 줄을 걷고 다시 받지 않는다 / a finished request: drop the stored answer and the entry, never take it again
    function settle(id) {
      const o = out[id];
      if (o) { clearTimeout(o.timer); delete out[id]; }
      delete req[id];
      seen[id] = true;
      host.changed();
    }
    // 재접속 때 보관한 답을 먼저 보낸다(시도 횟수는 새로) / on a reconnect, send the stored answers first (tries start over)
    function resend(sid) {
      Object.keys(out).forEach(function (k) { const o = out[k]; if (o.q.sid === sid && !o.busy) { o.tries = 0; send(o.q, o.body); } });
    }
    // 턴이 끝나면(서버가 남은 요청을 정리했다) 기다리던 것을 걷는다 / at the end of a turn (the server dropped what was left) clear the waiting ones
    function drop(sid) {
      let n = 0;
      Object.keys(req).forEach(function (k) { const q = req[k]; if (q.sid === sid && !q.running) { delete req[k]; n += 1; } });
      if (n) host.changed();
      return n;
    }
    function waiting(sid) { return Object.keys(req).filter(function (k) { const q = req[k]; return q.sid === sid && !q.running; }).length; }
    // 다른 세션으로 · 떠날 때: 기다리던 것만 걷는다(답하던 것은 끝까지 보낸다), clearSeen = 끝난 id 기억도 새로
    // Switching sessions or leaving: drop the waiting ones only (ones in flight still answer); clearSeen also forgets the finished ids
    function forget(clearSeen) {
      if (clearSeen) Object.keys(seen).forEach(function (k) { delete seen[k]; });
      Object.keys(req).forEach(function (k) { if (!req[k].running) delete req[k]; });
    }
    function counts() { return { running: Object.keys(req).filter(function (k) { return req[k].running; }).length, unsent: Object.keys(out).length }; }
    return { take: take, sync: sync, pump: pump, drop: drop, waiting: waiting, forget: forget, counts: counts };
  }
  // 셸의 대기열 / the shell's queue
  const FQ = fsQueue({
    ready: function (sid) { const f = S.fs[sid]; return (S.cur && S.cur.id === sid && fsReady() && f) ? f.handle : null; },
    changed: function () { paintFsBar(); },
    denied: function (sid) { fsRecheck(sid); },
  });
  function onToolRequest(p) {
    if (!p || !p.request_id || !S.cur) return;
    if (!p.done && (!isBrowser() || (p.session_id && String(p.session_id) !== S.cur.id))) return;
    FQ.take(S.cur.id, p);
  }
  function fsSync() {
    const c = S.cur;
    if (!S.on || !c || !isBrowser(c)) return;
    const tok = S.openTok;
    FQ.sync(c.id, function () { return tok !== S.openTok; });
  }
  function fsPump() { FQ.pump(S.cur ? S.cur.id : ''); }
  function fsDropWaiting() { FQ.drop(S.cur ? S.cur.id : ''); }

  /* 원시 op(계약 B2): 경로는 폴더 기준 상대('/' 구분, '' = 폴더). 오류 = fsErr(code): outside · notfound · isdir · notdir · toolarge ·
     denied · exec. 결과 모양 · 상한은 서버 LocalExecutor 와 같게 맞춘다(목록 500 · 훑기 50,000 · 검색 파일당 5MB · 줄 300자).
     Primitive ops (contract B2): folder-relative paths ('/'-separated, '' = the folder); errors carry a contract code; result shapes
     and caps follow the server's LocalExecutor (500 entries, 50,000 files scanned, 5 MB per searched file, 300-character lines). */
  function fsErr(code, msg) { const e = new Error(msg || code); e.fsCode = code; return e; }
  // DOMException → 계약 오류 코드. kind: dir(대상이 폴더) · file(대상이 파일) · path(중간 조각: 다른 종류 = 없음) · mkdir(만들며 내려감)
  // DOMException → a contract code; kind: dir (the target is a folder), file (a file), path (a middle segment: wrong type = missing), mkdir (creating on the way)
  function fsMap(e, kind, path) {
    if (e && e.fsCode) return e;
    const n = e && e.name, p = String(path === null || path === undefined ? '' : path);
    if (n === 'NotAllowedError' || n === 'SecurityError') return fsErr('denied', '브라우저가 폴더 접근을 거부했습니다');
    if (n === 'NotFoundError') return fsErr('notfound', (kind === 'dir' ? '폴더가 없습니다: ' : '파일이 없습니다: ') + p);
    if (n === 'TypeMismatchError') {
      if (kind === 'file') return fsErr('isdir', '폴더입니다: ' + p);
      if (kind === 'path') return fsErr('notfound', '파일이 없습니다: ' + p);
      return fsErr('notdir', '폴더가 아닙니다: ' + p);
    }
    return fsErr('exec', (e && e.message) ? String(e.message) : String(e || '실행하지 못했습니다'));
  }
  // 경로 규칙(계약 F3): '\'→'/', 앞 './' 제거, 빈 값 = 폴더, 절대 경로('/', 'X:') · '..' = outside. 폴더 이름 접두는 벗기지 않는다:
  // 서버가 보내는 도구 요청 경로는 이미 정규화 · 접두 제거가 끝난 값이라(계약 변경 기록 2026-10-20) 한 번 더 벗기면 같은 이름의
  // 하위 폴더('경동/경동/a.txt')에서 다른 파일을 연다. 화면의 "<이름>/<rel>"(산출물)은 fsOutRel 이 벗긴다
  // Path rules (contract F3): '\' becomes '/', a leading './' goes, empty = the folder, absolute ('/', 'X:') or '..' = outside. The
  // folder-name prefix is not stripped: tool-request paths arrive normalized with it already removed (contract change log,
  // 2026-10-20), and stripping again would open another file under a same-named subfolder; fsOutRel strips the screen's "<name>/<rel>"
  function fsParts(path) {
    let p = String(path === null || path === undefined ? '' : path).replace(/\\/g, '/');
    if (p.charAt(0) === '/' || /^[A-Za-z]:/.test(p)) throw fsErr('outside', '폴더 밖 경로는 쓸 수 없습니다: ' + path);
    while (p.indexOf('./') === 0) p = p.slice(2);
    const parts = p.split('/').filter(function (x) { return x !== '' && x !== '.'; });
    if (parts.indexOf('..') >= 0) throw fsErr('outside', '폴더 밖 경로는 쓸 수 없습니다: ' + path);
    return parts;
  }
  async function fsDir(root, parts, create, kind, path) {
    let d = root;
    for (let i = 0; i < parts.length; i++) {
      try { d = await d.getDirectoryHandle(parts[i], create ? { create: true } : undefined); } catch (e) { throw fsMap(e, kind, path); }
    }
    return d;
  }
  async function fsFileAt(root, parts, path) {
    const dir = await fsDir(root, parts.slice(0, -1), false, 'path', path);
    try { return await dir.getFileHandle(parts[parts.length - 1]); } catch (e) { throw fsMap(e, 'file', path); }
  }
  // 폴더 항목을 하나씩(fn 이 false 면 멈춤) / each folder entry in turn (stops when fn returns false)
  async function fsEach(dir, fn) {
    if (typeof dir.entries === 'function') {
      for await (const pair of dir.entries()) { if (fn(pair[0], pair[1]) === false) return; }
    } else if (typeof dir.values === 'function') {
      for await (const h of dir.values()) { if (fn(h.name, h) === false) return; }
    }
  }
  // 순서를 지키며 동시에 FS_PAR 개씩 / FS_PAR at a time, order kept
  async function fsPool(items, fn) {
    const out = new Array(items.length);
    let i = 0;
    const worker = async function () { while (i < items.length) { const k = i++; out[k] = await fn(items[k]); } };
    const ws = [];
    for (let w = 0; w < Math.min(FS_PAR, items.length); w++) ws.push(worker());
    await Promise.all(ws);
    return out;
  }
  function fsDenied(e) { return !!(e && (e.name === 'NotAllowedError' || e.name === 'SecurityError' || e.fsCode === 'denied')); }
  function fsClamp(v, lo, hi, def) { const n = Math.trunc(Number(v)); return Math.max(lo, Math.min(hi, isFinite(n) ? n : def)); }
  function fsSkip(list) { const o = {}; (Array.isArray(list) ? list : []).forEach(function (x) { o[String(x)] = true; }); return o; }
  function extOf(name) { const m = /\.([^./\\]+)$/.exec(String(name || '')); return m ? m[1].toLowerCase() : ''; }
  // 수정 시각 = File.lastModified(밀리초 숫자, 모르면 null). 서버가 숫자를 받아 바꾼다(시간대 없는 ISO 글의 함정을 피한다, 적대 검토 2026-10-20)
  // mtime = File.lastModified (milliseconds, null when unknown); the server converts the number (avoiding the naive-ISO time-zone trap; review 2026-10-20)
  function fsMtime(f) { const n = Number(f && f.lastModified); return isFinite(n) && n > 0 ? n : null; }
  // 바이트 → {text, enc} 또는 null(이진). 서버 _decode_text 와 같은 순서: BOM → 앞 8KB 의 NUL → UTF-8 → cp949 → 대체 문자.
  // partial = 앞부분만 읽음(잘린 마지막 UTF-8 글자를 뺀다) / Bytes → {text, enc} or null (binary), in the server's order; partial drops a cut last UTF-8 character
  function fsDecode(buf, partial) {
    const dec = function (label, fatal, b) { try { return new TextDecoder(label, { fatal: !!fatal }).decode(b || buf); } catch (e) { return null; } };
    if (buf.length >= 3 && buf[0] === 0xEF && buf[1] === 0xBB && buf[2] === 0xBF) return { text: dec('utf-8', false) || '', enc: 'utf-8-sig' };
    if (buf.length >= 2 && ((buf[0] === 0xFF && buf[1] === 0xFE) || (buf[0] === 0xFE && buf[1] === 0xFF))) {
      const le = buf[0] === 0xFF, u = dec(le ? 'utf-16le' : 'utf-16be', true);
      if (u !== null) return { text: u, enc: 'utf-16', le: le };   // le = 바이트 순서(쓸 때 그대로) / the byte order, kept on write
    }
    if (buf.subarray(0, 8192).indexOf(0) >= 0) return null;
    if (partial) {
      for (let k = 0; k < 4 && k < buf.length; k++) { const c = dec('utf-8', true, buf.subarray(0, buf.length - k)); if (c !== null) return { text: c, enc: 'utf-8' }; }
    }
    let t = dec('utf-8', true);
    if (t !== null) return { text: t, enc: 'utf-8' };
    t = dec('euc-kr', true);
    if (t !== null) return { text: t, enc: 'cp949' };
    return { text: dec('utf-8', false) || '', enc: 'utf-8' };
  }
  // glob → 정규식(서버 agentic_exec._glob_body 와 같은 규칙: ** · * · ? · [...] · {a,b}, 대소문자 무시)
  // glob → regex (the server's agentic_exec._glob_body rules: **, *, ?, [...], {a,b}; case-insensitive)
  function fsGlobBody(pat) {
    let out = '', i = 0;
    while (i < pat.length) {
      const c = pat.charAt(i);
      if (c === '*') {
        if (pat.substr(i, 2) === '**') {
          if (pat.charAt(i + 2) === '/') { out += '(?:.*/)?'; i += 3; continue; }
          out += '.*'; i += 2; continue;
        }
        out += '[^/]*';
      } else if (c === '?') out += '[^/]';
      else if (c === '[') {
        const j = pat.indexOf(']', i + 1);
        if (j < 0) out += '\\[';
        else {
          let cls = pat.slice(i + 1, j);
          if (cls.charAt(0) === '!') cls = '^' + cls.slice(1);
          out += '[' + cls.replace(/\\/g, '\\\\') + ']';
          i = j + 1;
          continue;
        }
      } else if (c === '{') {
        const j = pat.indexOf('}', i + 1);
        if (j < 0) out += '\\{';
        else { out += '(?:' + pat.slice(i + 1, j).split(',').map(fsGlobBody).join('|') + ')'; i = j + 1; continue; }
      } else out += c.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&');
      i += 1;
    }
    return out;
  }
  function fsGlobRx(g) {
    try { return new RegExp('^' + fsGlobBody(g) + '$', 'i'); } catch (e) { throw fsErr('exec', 'glob 이 올바르지 않습니다: ' + (e && e.message ? e.message : e)); }
  }
  // 문서(pdf · docx · pptx · xlsx) 본문: POST /api/agentic/extract(multipart file + acting_user_id) → {text, truncated}
  // Document text: POST /api/agentic/extract (multipart file plus acting_user_id) → {text, truncated}
  function fsExtract(file, fname) {
    const fd = new FormData();
    fd.append('file', file, fname);
    fd.append('acting_user_id', acting());
    return fetch(BASE + '/extract' + qs(), { method: 'POST', body: fd }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (d) {
        if (res.status === 413) throw fsErr('toolarge', detailOf(d) || '파일이 너무 큽니다');
        if (!res.ok) throw fsErr('exec', detailOf(d) || ('문서 본문을 읽지 못했습니다(HTTP ' + res.status + ')'));
        return { text: String((d && d.text) || ''), truncated: !!(d && d.truncated) };
      });
    }, function () { throw fsErr('exec', '문서 본문을 읽지 못했습니다(네트워크 오류)'); });
  }
  // 모르는 op = unsupported(옛 화면 호환: 서버가 '새로고침해 주세요'로 바꾼다, 계약 5 덧붙임 X4) / an unknown op = unsupported (addendum X4)
  function fsExec(root, op, args) {
    const fn = { list: fsList, read: fsRead, write: fsWrite, walk: fsWalk, grep: fsGrep, read_b64: fsReadB64, write_b64: fsWriteB64 }[op];
    if (!fn) return Promise.reject(fsErr('unsupported', '알 수 없는 요청입니다: ' + op));
    return Promise.resolve().then(function () { return fn(root, args && typeof args === 'object' ? args : {}); });
  }
  /* 5차 덧붙임 X4(2026-12-27): 글이 아닌 파일(xlsx · png · pdf 등)의 바이트를 base64 로 오간다(work_put · work_get), 한 파일 5MB.
     read_b64 {path, max_bytes} → {b64, size}(크면 too_big + size), write_b64 {path, b64, create_only?} → {bytes, created}.
     Addendum X4 (2026-12-27): bytes of non-text files (xlsx, png, pdf, …) travel as base64 (work_put, work_get), 5 MB per file. */
  const FS_B64_MAX = 5 * 1024 * 1024;
  function b64Of(bytes) {
    let s = '';
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(s);
  }
  function bytesOfB64(b64) {
    let bin;
    try { bin = atob(String(b64 || '').replace(/\s+/g, '')); } catch (e) { throw fsErr('exec', 'base64 가 올바르지 않습니다'); }
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function tooBig(size) { const e = fsErr('too_big', '파일이 너무 큽니다(5MB 초과)'); e.size = size; return e; }
  async function fsReadB64(root, args) {
    const path = String(args.path || ''), parts = fsParts(args.path);
    if (!parts.length) throw fsErr('isdir', '폴더입니다: ' + path);
    const fh = await fsFileAt(root, parts, path);
    let file;
    try { file = await fh.getFile(); } catch (e) { throw fsMap(e, 'file', path); }
    const max = Math.min(FS_B64_MAX, Number(args.max_bytes) > 0 ? Number(args.max_bytes) : FS_B64_MAX);
    if (file.size > max) throw tooBig(file.size);
    let buf;
    try { buf = new Uint8Array(await file.arrayBuffer()); } catch (e) { throw fsMap(e, 'file', path); }
    return { b64: b64Of(buf), size: buf.length };
  }
  async function fsWriteB64(root, args) {
    const path = String(args.path || ''), parts = fsParts(args.path);
    if (!parts.length) throw fsErr('isdir', '폴더입니다: ' + path);
    const data = bytesOfB64(args.b64);
    if (data.length > FS_B64_MAX) throw tooBig(data.length);
    const dir = await fsDir(root, parts.slice(0, -1), true, 'mkdir', path), leaf = parts[parts.length - 1];
    let fh = null, created = false, w = null;
    try { fh = await dir.getFileHandle(leaf); } catch (e) {
      if (!e || e.name !== 'NotFoundError') throw fsMap(e, 'file', path);
      created = true;
    }
    if (fh && args.create_only) throw fsErr('exists', '이미 있는 파일입니다: ' + path);
    if (!fh) { try { fh = await dir.getFileHandle(leaf, { create: true }); } catch (e) { throw fsMap(e, 'file', path); } }
    try {
      w = await fh.createWritable();
      await w.write(data);
      await w.close();
    } catch (e) {
      if (w && typeof w.abort === 'function') { try { await w.abort(); } catch (x) { /* 이미 닫힘 / already closed */ } }
      throw fsMap(e, 'file', path);
    }
    return { bytes: data.length, created: created };
  }
  // list {path} → {entries:[{name, type, size, mtime}], truncated, total}: 폴더 먼저 · 이름순 500개(정렬은 서버도 한다)
  // list → the first 500 entries, folders first then by name (the server sorts too)
  async function fsList(root, args) {
    const path = String(args.path || ''), dir = await fsDir(root, fsParts(args.path), false, 'dir', path), all = [];
    try { await fsEach(dir, function (n, h) { all.push({ name: n, h: h, d: h.kind === 'directory' }); }); } catch (e) { throw fsMap(e, 'dir', path); }
    all.sort(function (a, b) {
      if (a.d !== b.d) return a.d ? -1 : 1;
      const x = a.name.toLowerCase(), y = b.name.toLowerCase();
      return x < y ? -1 : (x > y ? 1 : 0);
    });
    const entries = await fsPool(all.slice(0, FS_LIST_MAX), async function (x) {
      if (x.d) return { name: x.name, type: 'dir', size: 0, mtime: null };
      try { const f = await x.h.getFile(); return { name: x.name, type: 'file', size: f.size, mtime: fsMtime(f) }; }
      catch (e) { if (fsDenied(e)) throw fsMap(e); return { name: x.name, type: 'file', size: 0, mtime: null }; }
    });
    return { entries: entries, truncated: all.length > FS_LIST_MAX, total: all.length };
  }
  // read {path, max_bytes} → {text, size, binary, extracted, truncated, encoding}: 문서는 /extract, 이진(앞 8KB 의 NUL)은 빈 글
  // read → documents through /extract, binaries (a NUL in the first 8 KB) with empty text
  async function fsRead(root, args) {
    const path = String(args.path || ''), parts = fsParts(args.path);
    if (!parts.length) throw fsErr('isdir', '폴더입니다: ' + path);
    const fh = await fsFileAt(root, parts, path);
    let file, buf;
    try { file = await fh.getFile(); } catch (e) { throw fsMap(e, 'file', path); }
    const max = Number(args.max_bytes) > 0 ? Number(args.max_bytes) : FS_MAX_BYTES, leaf = parts[parts.length - 1];
    if (file.size > max) throw fsErr('toolarge', '파일이 너무 큽니다(10MB 초과)');
    if (FS_DOC[extOf(leaf)]) {
      const x = await fsExtract(file, leaf);
      return { text: x.text, size: file.size, binary: false, extracted: true, truncated: x.truncated };
    }
    try { buf = new Uint8Array(await file.arrayBuffer()); } catch (e) { throw fsMap(e, 'file', path); }
    const d = fsDecode(buf, false);
    if (!d) return { text: '', size: file.size, binary: true, extracted: false, truncated: false };
    return { text: d.text, size: file.size, binary: false, extracted: false, truncated: false, encoding: d.enc };
  }
  // UTF-8 BOM · UTF-16(바이트 순서 그대로) 바이트. null = BOM 없는 UTF-8(문자열을 그대로 쓴다). TextEncoder 는 UTF-8 만이라 UTF-16 은
  // 손으로 만든다(JS 문자열 = UTF-16 코드 단위) / bytes for UTF-8 with a BOM or UTF-16 (byte order kept); null = UTF-8 without a BOM
  // (the string is written as is). TextEncoder is UTF-8 only, so UTF-16 is built by hand (JS strings are UTF-16 code units)
  function fsEncode(text, enc) {
    if (enc === 'utf-8-sig') {
      const b = new TextEncoder().encode(text), out = new Uint8Array(b.length + 3);
      out.set([0xEF, 0xBB, 0xBF]); out.set(b, 3);
      return out;
    }
    if (enc === 'utf-16le' || enc === 'utf-16be') {
      const le = enc === 'utf-16le', out = new Uint8Array(2 + text.length * 2);
      out[0] = le ? 0xFF : 0xFE; out[1] = le ? 0xFE : 0xFF;
      for (let i = 0; i < text.length; i++) {
        const c = text.charCodeAt(i), j = 2 + i * 2;
        out[le ? j : j + 1] = c & 0xFF;
        out[le ? j + 1 : j] = c >> 8;
      }
      return out;
    }
    return null;
  }
  // write {path, text} → {created, bytes, old_text}: 빠진 상위 폴더는 만든다. old_text = 있던 글 파일(10MB 이하)의 이전 본문,
  // 새 파일 · 이진이면 null(서버 LocalExecutor 처럼 diff 없음). 있던 글 파일의 인코딩은 지킨다(서버 폴더의 LocalExecutor.edit 처럼,
  // 적대 검토 2026-10-20): UTF-8 BOM · UTF-16 LE/BE 는 BOM 째로, cp949 는 브라우저가 인코딩할 수 없어 쓰지 않고 exec 오류. 새 파일 ·
  // 이진 덮어쓰기는 UTF-8. bytes = 실제로 쓴 바이트 수(BOM 포함)
  // write → missing parent folders are created; old_text is the previous text of an existing text file (10 MB or less), null for a
  // new or binary file (no diff, as in the server's LocalExecutor). An existing text file keeps its encoding (like LocalExecutor.edit
  // for server folders; review 2026-10-20): UTF-8 with a BOM and UTF-16 LE/BE keep their BOM, cp949 cannot be encoded by a browser
  // and is refused with an exec error; new files and binary overwrites are UTF-8. bytes = the bytes actually written (BOM included)
  async function fsWrite(root, args) {
    const path = String(args.path || ''), parts = fsParts(args.path);
    if (!parts.length) throw fsErr('isdir', '폴더입니다: ' + path);
    const text = args.text === null || args.text === undefined ? '' : String(args.text), utf8 = new TextEncoder().encode(text).length;
    if (utf8 > FS_MAX_BYTES) throw fsErr('toolarge', '내용이 너무 큽니다(10MB 초과)');
    const dir = await fsDir(root, parts.slice(0, -1), true, 'mkdir', path), leaf = parts[parts.length - 1];
    let fh = null, created = false, old = null, enc = 'utf-8', w = null;
    try { fh = await dir.getFileHandle(leaf); } catch (e) {
      if (!e || e.name !== 'NotFoundError') throw fsMap(e, 'file', path);
      created = true;
    }
    // create_only(5차 덧붙임 X4): 서버가 '새 파일'로 보고 승인 없이 쓰는 요청 → 그사이 생겼으면 쓰지 않고 exists(서버가 덮어쓰기 승인을 묻는다)
    // create_only (addendum X4): the server judged it a new file and writes unasked → if it appeared meanwhile, nothing is written (exists; the server asks for overwrite)
    if (fh && args.create_only) throw fsErr('exists', '이미 있는 파일입니다: ' + path);
    if (fh) {
      try {
        const f = await fh.getFile();
        if (f.size <= FS_MAX_BYTES) {
          const d = fsDecode(new Uint8Array(await f.arrayBuffer()), false);
          if (d) { old = d.text; enc = d.enc === 'utf-16' ? (d.le ? 'utf-16le' : 'utf-16be') : d.enc; }
        }
      } catch (e) { if (fsDenied(e)) throw fsMap(e); old = null; }
    }
    if (enc === 'cp949') throw fsErr('exec', 'cp949 파일은 브라우저 세션에서 다시 쓸 수 없습니다. UTF-8 로 바꿔 두세요');
    const data = fsEncode(text, enc), bytes = data ? data.length : utf8;
    if (bytes > FS_MAX_BYTES) throw fsErr('toolarge', '내용이 너무 큽니다(10MB 초과)');
    if (!fh) { try { fh = await dir.getFileHandle(leaf, { create: true }); } catch (e) { throw fsMap(e, 'file', path); } }
    try {
      w = await fh.createWritable();
      await w.write(data || text);
      await w.close();
    } catch (e) {
      if (w && typeof w.abort === 'function') { try { await w.abort(); } catch (x) { /* 이미 닫힘 / already closed */ } }
      throw fsMap(e, 'file', path);
    }
    return { created: created, bytes: bytes, old_text: old };
  }
  // 폴더 아래 파일을 깊이 우선으로 모은다(skip 이름의 폴더는 들어가지 않는다, max 개 넘으면 capped). 읽지 못한 하위 폴더는 건너뛴다
  // Collect the files under a folder depth first (folders named in skip are not entered; capped past max); unreadable subfolders are skipped
  async function fsCollect(dir, prefix, skip, max, out, st) {
    const subs = [];
    try {
      await fsEach(dir, function (n, h) {
        if (h.kind === 'directory') { if (!skip[n]) subs.push([n, h]); return true; }
        if (out.length >= max) { st.capped = true; return false; }
        out.push({ rel: prefix + n, h: h });
        return true;
      });
    } catch (e) { if (fsDenied(e)) throw fsMap(e); return; }
    for (let i = 0; i < subs.length && !st.capped; i++) await fsCollect(subs[i][1], prefix + subs[i][0] + '/', skip, max, out, st);
  }
  // walk {path, skip, max} → {files:[{rel, size, mtime}], capped}. rel = path 기준 상대(서버 LocalExecutor._walk 와 같다)
  // walk → rel is relative to `path` (as the server's LocalExecutor._walk yields it)
  async function fsWalk(root, args) {
    const path = String(args.path || ''), dir = await fsDir(root, fsParts(args.path), false, 'dir', path);
    const files = [], st = { capped: false };
    await fsCollect(dir, '', fsSkip(args.skip), fsClamp(args.max, 1, FS_SCAN_MAX, FS_SCAN_MAX), files, st);
    const out = await fsPool(files, async function (x) {
      try { const f = await x.h.getFile(); return { rel: x.rel, size: f.size, mtime: fsMtime(f) }; }
      catch (e) { if (fsDenied(e)) throw fsMap(e); return { rel: x.rel, size: 0, mtime: null }; }
    });
    return { files: out, capped: st.capped };
  }
  // grep {path, pattern, flags, glob, glob_re, by_path, max_results, skip} → {matches:["rel:line:text"], count, files, truncated}.
  // rel = 세션 폴더 기준, glob = 이름(by_path 면 path 기준 경로) 글롭, 파일당 5MB · 50,000개 · 30초 · 줄 300자. flags = 서버가 패턴 앞의
  // (?i) 같은 묶음을 옮긴 것(i · m · s), glob_re = 서버가 만든 글롭 정규식(있으면 그것, 없으면 glob 을 스스로 바꾼다). 둘 다 u 플래그 없이
  // (glob_re 에 파이썬 re.escape 의 \- 같은 이스케이프가 있다, 계약 변경 기록 2026-10-20)
  // grep → rel is session-relative; glob matches the name (the path relative to `path` with by_path); 5 MB per file, 50,000 files,
  // 30 s, 300-character lines. flags carries a leading inline-flag group the server moved (i, m, s); glob_re is the server's glob regex
  // (used when present, else glob is converted here). Both are built without the u flag (glob_re holds Python re.escape escapes such
  // as \-; contract change log, 2026-10-20)
  async function fsGrep(root, args) {
    const pat = String(args.pattern === null || args.pattern === undefined ? '' : args.pattern);
    if (!pat) throw fsErr('exec', 'pattern 이 비어 있습니다');
    const flags = String(args.flags || '').replace(/[^ims]/g, '').split('').filter(function (c, i, a) { return a.indexOf(c) === i; }).join('');
    let rx, grx = null;
    try { rx = new RegExp(pat, flags); } catch (e) { throw fsErr('exec', '정규식 오류: ' + (e && e.message ? e.message : e)); }
    const path = String(args.path || ''), parts = fsParts(args.path), skip = fsSkip(args.skip);
    const mx = fsClamp(args.max_results, 1, FS_GREP_MAX, FS_GREP_DEFAULT);
    const g = String(args.glob || '').trim().replace(/\\/g, '/');
    const byPath = args.by_path === undefined || args.by_path === null ? g.indexOf('/') >= 0 : !!args.by_path;
    if (args.glob_re) {
      try { grx = new RegExp(String(args.glob_re), 'i'); } catch (e) { throw fsErr('exec', 'glob 이 올바르지 않습니다: ' + (e && e.message ? e.message : e)); }
    } else if (g) grx = fsGlobRx(g);
    const files = [], st = { capped: false };
    let prefix = '';
    if (!parts.length) await fsCollect(root, '', skip, FS_SCAN_MAX, files, st);
    else {
      const parent = await fsDir(root, parts.slice(0, -1), false, 'path', path), leaf = parts[parts.length - 1];
      let dir = null;
      try { dir = await parent.getDirectoryHandle(leaf); } catch (e) {
        if (!e || e.name !== 'TypeMismatchError') throw fsMap(e, 'path', path);
        let fh;
        try { fh = await parent.getFileHandle(leaf); } catch (x) { throw fsMap(x, 'file', path); }
        files.push({ rel: leaf, h: fh, shown: parts.join('/') });   // 파일 하나(서버 _walk 처럼 이름으로 맞춘다) / a single file, matched by its name like the server's _walk
      }
      if (dir) { prefix = parts.join('/') + '/'; await fsCollect(dir, '', skip, FS_SCAN_MAX, files, st); }
    }
    const matches = [], deadline = Date.now() + FS_GREP_MS;
    let hitFiles = 0, truncated = st.capped;
    for (let i = 0; i < files.length && matches.length < mx; i++) {
      if (Date.now() > deadline) { truncated = true; break; }
      const f = files[i];
      if (grx && !grx.test(byPath ? f.rel : f.rel.slice(f.rel.lastIndexOf('/') + 1))) continue;
      let d = null;
      try {
        const file = await f.h.getFile();
        if (file.size > FS_GREP_FILE) continue;
        d = fsDecode(new Uint8Array(await file.arrayBuffer()), false);
      } catch (e) { if (fsDenied(e)) throw fsMap(e); continue; }
      if (!d) continue;   // 이진 / binary
      const lines = d.text.split(/\r\n|\r|\n/), shown = f.shown || prefix + f.rel;
      if (lines.length && lines[lines.length - 1] === '') lines.pop();   // 파이썬 splitlines 처럼 끝 빈 줄 없음 / no trailing empty line, like Python's splitlines
      let hit = false;
      for (let j = 0; j < lines.length; j++) {
        if (!rx.test(lines[j])) continue;
        matches.push(shown + ':' + (j + 1) + ':' + lines[j].slice(0, FS_GREP_LINE));
        hit = true;
        if (matches.length >= mx) { truncated = true; break; }
      }
      if (hit) hitFiles += 1;
    }
    return { matches: matches, count: matches.length, files: hitFiles, truncated: truncated };
  }

  /* 파일 트리 · 뷰어(계약 F4): 서버 /files 대신 핸들에서 읽는다. 문서 · 이진은 미리 보지 않는다.
     The file tree and viewer (contract F4) read the handle instead of the server's /files; documents and binaries get no preview. */
  function fsLoadDir(path, n) {
    const f = fsEnt();
    if (!fsReady()) { n.loading = false; paintSec('files'); return; }   // 준비되면 fsChanged 가 다시 읽는다 / fsChanged re-reads once ready
    n.loading = true;
    if (!n.entries) paintSec('files');
    const tok = S.openTok;
    fsList(f.handle, { path: path }).then(function (d) {
      if (tok !== S.openTok || !S.tree) return;
      n.loading = false; n.entries = sortEntries(d.entries); n.err = '';
      paintSec('files');
    }, function (err) {
      if (tok !== S.openTok || !S.tree) return;
      const e = fsMap(err, 'dir', path);
      n.loading = false;
      if (!n.entries) n.err = T(e.fsCode === 'notdir' ? '폴더가 아닙니다' : '폴더를 불러오지 못했습니다');
      if (e.fsCode === 'denied' && S.cur) fsRecheck(S.cur.id);
      paintSec('files');
    });
  }
  // 산출물 경로("<이름>/<rel>")를 폴더 기준으로 / an output path ("<name>/<rel>") made folder-relative
  function fsOutRel(p) {
    const s = String(p || '').replace(/\\/g, '/'), pre = ((S.cur && S.cur.folder) || '') + '/';
    return pre.length > 1 && s.indexOf(pre) === 0 ? s.slice(pre.length) : s;
  }
  async function fsPreview(rel) {
    const f = fsEnt();
    if (!fsReady()) throw fsErr('denied', '');
    const parts = rel ? rel.split('/') : [];
    if (!parts.length) return { dir: true };
    const parent = await fsDir(f.handle, parts.slice(0, -1), false, 'path', rel), leaf = parts[parts.length - 1];
    let fh, file;
    try { fh = await parent.getFileHandle(leaf); } catch (e) { if (e && e.name === 'TypeMismatchError') return { dir: true }; throw fsMap(e, 'file', rel); }
    try { file = await fh.getFile(); } catch (e) { throw fsMap(e, 'file', rel); }
    if (FS_DOC[extOf(leaf)]) return { nopreview: true, size: file.size };
    const partial = file.size > FS_VIEW_BYTES;
    const d = fsDecode(new Uint8Array(await (partial ? file.slice(0, FS_VIEW_BYTES) : file).arrayBuffer()), partial);
    if (!d) return { binary: true, size: file.size };
    const text = d.text.replace(/\r\n/g, '\n');
    return { content: text.slice(0, FS_VIEW_CHARS), truncated: partial || text.length > FS_VIEW_CHARS, size: file.size };
  }
  function fsOpenFile(path, quiet) {
    let rel = null;
    try { rel = fsParts(path).join('/'); } catch (e) { rel = null; }
    const shown = rel === null ? String(path || '') : rel, tok = S.openTok;
    if (!quiet) { S.viewer = { path: shown, loading: true, data: null, err: '' }; paintViewer(); renderHead(); paintSec('files'); }
    const mine = function () { return tok === S.openTok && S.viewer && S.viewer.kind !== 'diff' && S.viewer.path === shown; };
    (rel === null ? Promise.reject(fsErr('outside', '')) : fsPreview(rel)).then(function (d) {
      if (!mine()) return;
      if (d.dir) { S.viewer = null; if (S.tree) { S.tree.open[rel] = true; loadDir(rel); } paintViewer(); renderHead(); paintSec('files'); return; }
      S.viewer.loading = false; S.viewer.err = ''; S.viewer.data = d;
      paintViewer();
    }, function () {
      if (!mine() || (quiet && S.viewer.data)) return;
      const st = fsStateLabel();
      S.viewer.loading = false; S.viewer.err = T(!fsReady() && st ? st[1] : '파일을 불러오지 못했습니다');
      paintViewer();
    });
  }

  /* ── 이벤트 연결 / event wiring ── */
  function onSideClick(e) {
    const sb = R.sidebar, collapsed = !!(sb && sb.classList.contains('collapsed'));
    const t = e.target.closest('[data-ag], .ai365-ag-sess');
    if (!t || !R.side || !R.side.contains(t)) return;   // 빈 곳은 목업 핸들러가 접힌 사이드바를 편다 / empty spots: the mockup handler expands a collapsed sidebar
    const ag = t.getAttribute('data-ag');
    if (ag === 'collapse') { e.stopPropagation(); sb.classList.add('collapsed'); return; }
    if (ag === 'search') return;
    // 접힌 상태의 아이콘도 바로 동작한다(펼치지 않는다) / icons work in the collapsed rail too, without expanding it
    if (ag === 'new') { if (collapsed) e.stopPropagation(); openNewDialog(); return; }
    if (t.classList.contains('ai365-ag-sess')) { if (collapsed) e.stopPropagation(); if (!S.cur || S.cur.id !== t.dataset.id) openSession(t.dataset.id); }
  }
  function onSideInput(e) {
    if (e.target && e.target.matches('[data-ag="search"]')) { S.search = e.target.value; renderSideList(); }
  }
  function onHeadClick(e) {
    const t = e.target.closest('[data-ag], [data-ag-view], [data-ag-menu]');
    if (!t) return;
    const menu = t.getAttribute('data-ag-menu'), view = t.getAttribute('data-ag-view');
    if (menu) {
      setMenu(false);
      if (menu === 'rename') openRenameDialog();
      else if (menu === 'folder') showSec('files');
      else if (menu === 'folders') openFoldersDialog();
      else if (menu === 'fsrelink') fsRelink();   // 선택 창은 이 클릭 안에서 / the picker opens inside this click
      else if (menu === 'notify') toggleNotify();
      else if (menu === 'delete') openDeleteDialog();
      return;
    }
    if (view) {
      if (view === 'panel') { S.env = !S.env; if (R.shell) R.shell.classList.toggle('noenv', !S.env); renderHead(); }
      else if (view === 'transcript') { if (S.viewer) closeViewer(); else scrollBottom(); }
      else if (view === 'terminal') showSec('term');
      else if (view === 'outputs') showSec('outputs');
      else if (view === 'files') showSec('files');
      return;
    }
    const ag = t.getAttribute('data-ag');
    if (ag === 'back') goHist(-1);
    else if (ag === 'fwd') goHist(1);
    else if (ag === 'title') setMenu(!S.menu);
    else if (ag === 'deploy') { if (!t.disabled) depOpen(); }   // 5차 F / phase 5 F
  }
  function onShellClick(e) {
    let t;
    if ((t = e.target.closest('[data-ag-tool]'))) { const id = t.getAttribute('data-ag-tool'); S.open[id] = !S.open[id]; repaintTool(id); return; }
    if ((t = e.target.closest('[data-ag-pv]'))) {   // 4차 F: 미리보기 펼치기 · 접기(초점은 그 버튼에 남긴다) / phase 4 F: expand or fold the preview (focus stays on the button)
      const aid = t.getAttribute('data-ag-pv');
      S.pvOpen[aid] = !S.pvOpen[aid];
      repaintAppr(aid);
      const b = R.tx && R.tx.querySelector('[data-ag-pv="' + cssq(aid) + '"]');
      if (b) { try { b.focus(); } catch (err) { /* 무시 / ignore */ } }
      return;
    }
    if ((t = e.target.closest('[data-ag-rules]'))) { S.rulesOpen = !S.rulesOpen; paintSec('env'); focusIn('[data-ag-rules]'); return; }   // 4차 H4 / phase 4 H4
    if ((t = e.target.closest('[data-ag-rule]'))) { if (!t.disabled) revokeRule(t.getAttribute('data-ag-rule')); return; }
    if ((t = e.target.closest('[data-ag-dec]'))) { const card = t.closest('[data-aid]'); if (card) decide(card.getAttribute('data-aid'), t.getAttribute('data-ag-dec')); return; }
    if ((t = e.target.closest('[data-ag-sec]'))) { const k = t.getAttribute('data-ag-sec'); S.shut[k] = !S.shut[k]; paintSec(k); return; }
    if ((t = e.target.closest('[data-ag-dir]'))) {
      const p = t.getAttribute('data-ag-dir');
      if (!S.tree) return;
      S.tree.open[p] = !S.tree.open[p];
      if (S.tree.open[p]) loadDir(p);
      paintSec('files');
      return;
    }
    if ((t = e.target.closest('[data-ag-file]'))) { openFile(t.getAttribute('data-ag-file')); return; }
    if ((t = e.target.closest('[data-ag-termt]'))) { const id = t.getAttribute('data-ag-termt'); S.termOpen[id] = !S.termOpen[id]; paintSec('term'); return; }
    // 2차 / phase 2
    if ((t = e.target.closest('[data-ag-dl]'))) {   // 보조 키 클릭은 브라우저 그대로(새 탭) / modifier clicks stay native (new tab)
      if (e.button === 0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) { e.preventDefault(); downloadOutput(t.getAttribute('data-ag-dl'), t.getAttribute('href')); }
      return;
    }
    if ((t = e.target.closest('[data-ag-cmd]'))) { const c = slashList().filter(function (x) { return x.name === t.getAttribute('data-ag-cmd'); })[0]; if (c) fillCmd(c); return; }
    if ((t = e.target.closest('[data-ag-restore]'))) { openRestoreDialog(t.getAttribute('data-ag-restore')); return; }
    if ((t = e.target.closest('[data-ag-hook]'))) { const s = Number(t.getAttribute('data-ag-hook')); S.hookOpen[s] = !S.hookOpen[s]; repaintSeqItem('ai365-ag-hook', s); return; }
    if ((t = e.target.closest('[data-ag-compact]'))) { const s = Number(t.getAttribute('data-ag-compact')); S.compOpen[s] = !S.compOpen[s]; repaintSeqItem('ai365-ag-compact', s); return; }
    if ((t = e.target.closest('[data-ag-task]'))) { openTaskCard(t.getAttribute('data-ag-task')); return; }
    if ((t = e.target.closest('[data-ag-change]'))) { openDiff(t.getAttribute('data-ag-change')); return; }
    if ((t = e.target.closest('[data-ag-output]'))) {   // 내 컴퓨터 폴더 산출물 경로 = "<이름>/<rel>" / a browser folder's output path is "<name>/<rel>"
      if (!t.disabled) { const op = t.getAttribute('data-ag-output'); openFile(isBrowser() ? fsOutRel(op) : op); }
      return;
    }
    // 6차 / phase 6
    if ((t = e.target.closest('[data-q-opt]'))) {   // 질문의 선택지 / a question option
      const card = t.closest('[data-ag-question]');
      if (card && !t.disabled) answerQ(card.getAttribute('data-ag-question'), Number(t.getAttribute('data-q-opt')), null);
      return;
    }
    if ((t = e.target.closest('[data-q-send]'))) {   // 직접 입력 [보내기] / [Send] for the own answer
      const card = t.closest('[data-ag-question]'), inp = card && card.querySelector('[data-q-in]');
      if (card && inp && !t.disabled && inp.value.trim()) answerQ(card.getAttribute('data-ag-question'), null, inp.value);
      return;
    }
    if ((t = e.target.closest('[data-imgx]'))) {   // 그림 빼기 → 초점은 다음 칩, 없으면 입력줄 / remove an image → focus the next chip, else the composer
      const id = t.getAttribute('data-imgx'), chips = R.imgs ? Array.prototype.slice.call(R.imgs.querySelectorAll('[data-imgx]')) : [];
      const at = chips.indexOf(t);
      S.tray.remove(id);
      const next = R.imgs && R.imgs.querySelectorAll('[data-imgx]')[Math.min(at, S.tray.count() - 1)];
      try { (next || R.input).focus(); } catch (x) { /* 무시 / ignore */ }
      return;
    }
    if ((t = e.target.closest('[data-ag-tfile]'))) {   // 시험이 만든 파일(폴더 기준 경로) / a file a test made (folder-relative)
      const rel = t.getAttribute('data-ag-tfile');
      if (S.cur && rel) openFile(isBrowser() ? rel : joinPath(S.cur.folder, rel.replace(/\//g, /\\/.test(S.cur.folder || '') ? '\\' : '/')));
      return;
    }
    if ((t = e.target.closest('[data-ag]'))) {
      const ag = t.getAttribute('data-ag');
      if (ag === 'send') send();
      else if (ag === 'stop') stop();
      else if (ag === 'vclose') closeViewer();
      else if (ag === 'newc') openNewDialog();
      else if (ag === 'fsopen') { if (!t.disabled) fsQuickOpen(); }   // 빈 화면의 [내 컴퓨터 폴더 열기] / the empty state's button
      else if (ag === 'fsgrant') { if (!t.disabled) fsGrant(); }      // 안내 줄 [허용] · [다시 시도] / the bar's [Allow] and [Retry]
      else if (ag === 'fsrelink') { if (!t.disabled) fsRelink(); }    // 안내 줄 [폴더 열기] / the bar's [Open folder]
      // 4차 C: 오류 줄 · 구분선의 [다시 시도] = 그 턴 다시, 목록 오류 화면의 [다시 시도] = 목록 다시 읽기 / phase 4 C: [Retry] on an
      // error line or marker retries the turn; [Retry] on the list-error screen re-reads the list
      else if (ag === 'retry') { if (t.closest('.ai365-ag-err, .ai365-ag-mark')) { if (!t.disabled) retryTurn(t); } else load(); }
      else if (ag === 'plan-run') planRun(Number(t.getAttribute('data-seq')));
      else if (ag === 'plan-stay') planStay(Number(t.getAttribute('data-seq')));
      else if (ag === 'checkpoint') createCheckpoint();
      else if (ag === 'commit') openCommitDialog();
      else if (ag === 'attach') { if (!t.disabled) pickImages(); }   // 6차 L2: 고르기 창은 이 클릭 안에서 / phase 6 L2: the picker opens inside this click
      else if (ag === 'todo-toggle') { S.todoOpen = !todoOpenNow(); paintTodo(); }   // 6차 M / phase 6 M
    }
  }
  // 슬래시 팝업을 눌러도 입력줄이 포커스를 잃지 않게 / keep the composer focused while the slash popup is clicked
  function onShellDown(e) { if (e.target.closest && e.target.closest('.ai365-ag-slash')) e.preventDefault(); }
  function onShellChange(e) {
    if (e.target.matches('[data-ag-perm]')) patchComposer({ perm_mode: e.target.value });
    else if (e.target.matches('[data-ag-model]')) patchComposer({ model: e.target.value });
    else if (e.target.matches('[data-ag="effort"]')) { if (feat('effort')) patchComposer({ effort: e.target.value }); }   // 4차 E: 바꾸면 바로 / phase 4 E: at once
    else if (e.target.matches('[data-ag-conn]')) toggleConn();
    else if (e.target.matches('[data-ag="imgfile"]')) {   // 6차 L2: [+] 로 고른 그림(목록을 먼저 옮긴 뒤 칸을 비운다) / phase 6 L2: images picked with [+] (copied before the input is reset)
      if (canAttach()) S.tray.add(e.target.files);
      try { e.target.value = ''; } catch (x) { /* 무시 / ignore */ }
    }
  }
  function onInputKey(e) {
    if (slashKey(e)) return;   // 슬래시 팝업이 먼저 / the slash popup first
    // Enter = 보내기, Shift+Enter = 줄바꿈, 한글 조합 중 Enter 는 무시 / Enter sends, Shift+Enter breaks the line, Enter while composing Hangul is ignored
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); send(); }
  }
  function onInputInput() {
    autosize();
    if (R.send) R.send.disabled = !S.cur || S.sessLoading || !!S.sessErr || S.sending || !R.input.value.trim();
    updateSlash();
  }

  document.addEventListener('ai365:agentic', function (e) { if (e && e.detail && e.detail.on) mount(); else unmount(); });
  document.addEventListener('keydown', function (e) {
    if (!S.on || e.key !== 'Escape') return;
    if (S.browse) { e.preventDefault(); closeBrowse(); return; }   // 위에 겹친 탐색기부터 / the explorer on top first
    if (S.dlg) { e.preventDefault(); userClose('esc'); return; }
    if (S.slash) { closeSlash(); return; }
    if (S.menu) { setMenu(false); return; }
    if (S.viewer) closeViewer();
  });
  // 다시 보이면 그동안 받은 이벤트를 본 것으로 / once visible again, the events received meanwhile count as seen
  document.addEventListener('visibilitychange', function () { if (S.on && visible()) scheduleSeen(); });
  document.addEventListener('click', function (e) {
    if (!S.on) return;
    const t = e.target;
    if (S.menu && !(t.closest && t.closest('.ai365-ag-menu, [data-ag="title"]'))) setMenu(false);
    // 언어 토글: 사전 왕복 대신 다시 그린다(T 가 그 시점 언어를 고른다). 토글은 눌린 순간 안쪽 글("KO ˅")을 다시 그려 e.target 이
    // 문서에서 떨어질 수 있으므로 전달 시점의 경로(composedPath)로 찾는다(2026-10-20 DEV 정렬의 새 토글 모양)
    // Language toggle: re-render instead of a dictionary round trip. The toggle repaints its inner label ("KO ˅") during the click,
    // which can detach e.target, so it is looked up in the dispatch-time path (composedPath; the 2026-10-20 DEV-aligned toggle)
    if (fromLangToggle(e)) setTimeout(function () { if (S.on) { renderAll(); depPaint(); } }, 80);   // depPaint = 5차 배포 대화 상자 / phase 5 deploy dialog
    // 뷰애즈로 사용자가 바뀌면(세션은 소유자 것만 보인다) 목록부터 다시 / a view-as user switch reloads from the list (sessions are per owner)
    setTimeout(function () {
      if (!S.on || S.actor === undefined || S.actor === acting()) return;
      S.hist = []; S.hpos = -1; S.openTok += 1;
      closeStream(); stopTaskPoll();
      clearTimeout(S.seenTimer); S.seenTimer = null; clearTimeout(S.tasksKick); S.tasksKick = null;
      S.cur = null; S.git = null; S.tree = null; S.viewer = null; S.tasks = []; S.sessions = [];
      S.changes = null; S.outputs = null; S.conns = null; S.slash = null; S.cmdCache = null;
      resetTranscript();
      load();
    }, 150);
  });

  /* ── 5차(2026-12-26, 계약 5 G): AI Agent 화면(static/ai_agent.js)에 내놓는 것 / what the AI Agent view (static/ai_agent.js) uses ──
     agentic.js 는 Agentic 권한과 무관하게 모든 사용자의 페이지에 실린다(app/main.py 가 파일이 있으면 늘 붙이고, 셸만 메뉴 권한 m_agentic 으로
     숨는다). 그래서 요청 함수(4차 오류 문구) · 마크다운 · diff 그리기 · 내 컴퓨터 폴더 실행(선택 창 · 권한 · 핸들 보관 · 원시 op · 도구 요청
     대기열)을 여기서 내놓고 AI Agent 는 이것을 쓴다(복사해 두 벌로 만들지 않는다). 함수는 셸 상태(S)를 건드리지 않는 것만 내놓는다.
     agentic.js loads on every user's page whatever the Agentic permission (app/main.py always adds it when the file exists; only the
     shell hides behind the m_agentic menu permission). So the request function (phase-4 error wording), the markdown renderer, the diff
     renderer and the browser-folder execution (picker, permission, handle storage, primitive ops, the tool-request queue) are exposed here
     and the AI Agent view uses them instead of a copy. Only functions that never touch the shell state (S) are exposed. */
  window.AI365_agenticUi = {
    api: api,              // (url, method, body) → JSON 약속, 오류는 4차 문구 / → a JSON promise; errors carry the phase-4 wording
    apiBytes: apiBytes,    // (url, method, blob) → JSON 약속 / → a JSON promise
    errT: errT,            // 저장해 둔 api() 문구를 그리는 때의 언어로 / an api() phrase stored earlier, in the language of the moment
    md: md,                // 마크다운(이스케이프 포함) / markdown (escaping included)
    diffHtml: diffHtml, diffStat: diffStat,
    previewBlock: previewBlock,   // (preview, pending, open, boxAttr, btnAttr) → 승인 카드의 편집 미리보기 / the approval card's edit preview
    argsSummary: argsSummary,     // 도구 인자 한 줄 요약 / a one-line tool-argument summary
    fmtDur: fmtDur, fmtSize: fmtSize, ago: ago, parseTs: parseTs, fmtT: fmtT,
    icon: function (name) { return IC[name] || ''; },
    text: { NET_FAIL: NET_FAIL, NO_ROUTE: NO_ROUTE, SERVER_FAIL: SERVER_FAIL },
    // 6차(계약 6 · 덧붙임): 질문 카드 · 끝내기 전 확인 줄 · 모델 글 · 썸네일 · 보기 · PDF 요약 · 할 일 목록 · 그림 쟁반(셸 상태 S 를 바꾸지 않는다)
    // Phase 6: the question card, the check line, the model wording, thumbnails, the view and PDF summaries, the to-do list and the
    // image tray (none of them change the shell state S)
    questionHtml: questionHtml, qDone: qDone, qPending: qPending, qAnswerLabel: qAnswerLabel,
    checkLineHtml: checkLineHtml, modelInfo: modelInfo, thumbsHtml: thumbsHtml, imgSrc: imgSrc,
    viewSummary: viewSummary, pdfSummary: pdfSummary, todoItems: todoItems, todoCount: todoCount, todoListHtml: todoListHtml,
    imageTray: imageTray, imgFilesOf: imgFilesOf, IMG_MAX: IMG_MAX,
    // 6차 마무리: 서버 글의 EN(그리는 때, KO 화면은 그대로) / phase 6 wrap-up: English for server text (when drawn; the Korean screen keeps it)
    srvT: srvT,    // 오류 줄 · 실패한 도구 결과(SRV 의 서버 글만) / error lines and failed tool results (server text in SRV only)
    noteT: noteT,  // 중단 줄 note(사전 전체 + 서버 글) / stop-marker notes (the whole dictionary plus server text)
    ansT: ansT,    // 답 말풍선(서버가 모델 대신 낸 글만) / answer bubbles (the server's stand-in texts only)
  };
  window.AI365_agenticFs = {
    supported: function () { return typeof window.showDirectoryPicker === 'function'; },
    pick: fsPick,          // 사용자 제스처 안에서 → 핸들 | null(취소), 창을 못 열면 거절 / inside a user gesture → a handle | null (cancel); rejects when no window opens
    perm: fsPerm,          // (handle, ask) → 'granted' | 'prompt' | 'denied'
    handleOk: fsHandleOk,
    save: fsSave,          // (key, name, handle) → IndexedDB ai365_agentic_fs / handles(key = 세션 id / the session id)
    find: function (key) {   // key 의 핸들(IndexedDB, 없으면 null) / the handle stored under key (IndexedDB, null when none)
      return idbRun('readonly', function (st) { return st.get(String(key)); }).then(function (rec) { return rec && fsHandleOk(rec.handle) ? rec.handle : null; });
    },
    forget: idbDel,        // (key)
    exec: fsExec,          // (root, op, args) → 계약 B2 의 원시 op 결과 / the contract-B2 primitive op result
    mapErr: fsMap,
    queue: fsQueue,        // (host) → 도구 요청 대기열(위 fsQueue 주석) / the tool-request queue (see fsQueue above)
    // 안내 문구(한국어 키, 그리는 때 번역): 지원 안 함 · 서버가 끔 · 안내 줄 상태별 [글, 버튼] · 기다리는 요청 · 다른 이름 확인 · 선택 창 실패
    // Notes (Korean keys, translated when drawn): unsupported, turned off, [text, button] per bar state, waiting requests, the different-name confirm, picker failure
    text: { NO: FS_NO, OFF: FS_OFF, WAIT: FS_WAIT, RELINK: FS_RELINK, PICK_ERR: FS_PICK_ERR,
      bar: { nohandle: FS_BAR.nohandle.slice(0, 2), prompt: FS_BAR.prompt.slice(0, 2), denied: FS_BAR.denied.slice(0, 2) } },
  };

  window.AI365_agentic = {
    mount: mount,
    unmount: unmount,
    isOn: function () { return S.on; },
    open: function (id) { openSession(id); },
    reload: function () { load(); },
    state: function () {   // 점검용 요약(테스트 · 콘솔) / a summary for checks (tests and the console)
      return { on: S.on, session: S.cur ? S.cur.id : '', status: S.cur ? S.cur.status : '', lastSeq: S.lastSeq, events: S.events.length,
        streaming: !!S.es, reconnecting: !!S.reTimer, taskPolling: !!S.taskTimer, listPolling: !!S.listTimer, queue: S.queue.slice(), env: S.env,
        // 2차: 끼워 넣기 대기 수 · 대기 중 승인 수 · 열린(접히지 않은) 환경 패널 섹션 / phase 2: pending steers, pending approvals, open (not collapsed) panel sections
        steer: S.steer.length,
        // 4차: 켠 기능 · 흘러나오는 답(rid · 글자 수) · 임시 말풍선을 그린 횟수 · [다시 시도]를 단 seq · 붙지 못하고 끊긴 횟수
        // Phase 4: the features on, the live answer (rid, length), live-bubble paints, the seq carrying [Retry], drops in a row without an open
        features: Object.keys(S.features || {}).filter(function (k) { return S.features[k] === true; }).sort(),
        live: S.live ? { rid: S.live.rid, chars: S.live.text.length } : null, livePaints: S.livePaints, retryAt: S.retryAt, reconnFails: S.reFails,
        gone: goneShown(),   // 지금 세션이 다른 데서 지워졌다고 확인됐나 / whether the open session was found deleted elsewhere
        pendingApprovals: Object.keys(S.approvals).filter(function (k) { return (S.approvals[k].decision || 'pending') === 'pending'; }).length,
        sections: R.env ? shownSections().filter(function (x) { return !S.shut[x.key]; }).map(function (x) { return x.key; }) : [],
        // 내 컴퓨터 폴더: 지원 · 안내 줄 · 핸들 · 그 실제 폴더 이름 · 권한 · 기다리는 요청 수 · 처리 중 요청 수 · 아직 못 보낸 답 수 · 원격 · 서버가 껐나
        // Browser folders: support, bar, handle, its real folder name, permission, waiting and running requests, undelivered answers, remote, turned off
        fs: (function () {
          const f = S.cur ? S.fs[S.cur.id] : null, n = FQ.counts();
          return { ok: S.fsOk, bar: S.fsBar, handle: !!(f && f.handle), name: (f && f.name) || '', perm: (f && f.perm) || '', waiting: fsWaiting(),
            running: n.running, unsent: n.unsent, remote: S.remote, off: S.bfOff };
        })(),
        // 5차: 배포 대화 상자의 단계(없으면 '') / phase 5: the deploy dialog's step ('' when closed)
        deploy: S.dep ? S.dep.step : '',
        // 6차: 기다리는 질문 수 · 할 일(끝남 / 전체 · 펼침) · 붙인 그림 수 · 배포 ① 에서 고른 수 / phase 6: waiting questions, to-dos
        // (done / total, open), attached images, the count chosen in deploy step 1
        questions: Object.keys(S.questions).filter(function (k) { return qPending(S.questions[k]); }).length,
        todo: S.todo ? (function () { const n = todoCount(S.todo.items); return { done: n.done, total: n.total, open: todoOpenNow() }; })() : null,
        images: S.tray ? S.tray.count() : 0,
        picked: S.dep && S.dep.pick ? pickSum(S.dep.pick).n : 0 };
    },
  };
  // 채팅 컴포저 + 메뉴의 [내 컴퓨터 폴더 열기](adapter G 절)가 부른다: 제스처 안에서 선택 창 → Agentic 화면 → 세션 생성 · 열기(계약 F2)
  // Called by [Open a folder on my computer] in the chat composer's + menu (adapter, section G): picker in the gesture → the Agentic
  // view → create and open the session (contract F2). Resolves with the session, or null when cancelled or refused.
  window.AI365_agenticOpenFolder = function () { return fsOpenFromComposer(); };

  // 이미 Agentic 화면이 열려 있으면 바로 마운트(늦게 실린 경우) / mount at once when the Agentic view is already open (late load)
  const work = document.getElementById('viewWork');
  if (work && work.classList.contains('active')) mount();
})();
