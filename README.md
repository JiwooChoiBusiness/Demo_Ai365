# Ai365 Demo

Ai365 화면과 FastAPI 백엔드를 연결한 데모입니다. 채팅 · 위젯 · 리포트로 사내 데이터와 문서를 다루고, Agentic 모드에서 폴더를 열어 작업을 맡길 수 있습니다.

A demo that connects the Ai365 screens to a FastAPI backend. Chat, widgets and reports work with company data and documents, and Agentic mode takes on work in a folder you open.

## 실행 / Run

Python 3.12 환경에서 저장소 루트에서 실행합니다. / Run from the repository root with Python 3.12.

```shell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

브라우저에서 [localhost:8000](http://127.0.0.1:8000)을 엽니다. 외부 모델이 필요한 요청을 시험할 때는 본인의 키를 로컬 `.env`에 넣습니다. 화면과 기본 샘플 데이터는 키 없이도 볼 수 있습니다.

Open [localhost:8000](http://127.0.0.1:8000). Put your own keys in a local `.env` to try requests that need an external model; the screens and the sample data work without keys.

## 주요 기능 / Features

### 위젯 에이전트 / Widget agent

홈의 그룹웨어 화면에서 위젯 에이전트를 열고 원하는 숫자 · 차트 · 목록을 말로 요청합니다. 오케스트레이터가 사내 데이터, 문서, 웹, 로컬 지식, 업무 시스템 API 중 알맞은 하위 에이전트를 골라 내용을 가져오고, 완성한 위젯은 홈 격자에 바로 놓입니다. 크기와 위치는 배치 편집으로 바꿉니다. 날씨 · 일정 · 바로가기 같은 기본 위젯도 말로 바꿀 수 있습니다. 설정만 바꾸거나 통째로 다시 만들 수 있고, 바꾼 내용은 그 사람의 홈에만 적용되며 제목 옆 되돌리기 아이콘으로 원래 위젯으로 돌아갑니다.

Open the widget agent on the home groupware screen and ask for the numbers, charts or lists you want. An orchestrator picks the right sub-agent (company data, documents, the web, local knowledge or business-system APIs), and the finished widget lands on the home grid; layout editing changes its size and place. Built-in widgets such as weather, calendar and shortcuts can be changed by asking too: adjust their settings or rebuild one entirely. A change applies to that person's home only, and the reset icon next to the title restores the original widget.

- **내 API 연결 / Personal API connections**: 등록되지 않은 외부 API는 사용자가 연결 카드에 직접 넣습니다. 키는 서버에서 암호화해 보관하고 화면과 응답에 나오지 않습니다. 시험 호출 뒤 관리자 승인을 받아야 쓸 수 있습니다. / Users add unregistered external APIs in a connection card; keys are encrypted on the server and never shown. A connection is usable only after a test call and an admin's approval.
- **관리자 승인 / Admin approval**: 리소스 관리의 그룹웨어 화면에서 승인 대기 연결을 승인 · 반려하고, 승인한 연결을 켜고 끄거나 지웁니다. 화면에는 호스트만 보입니다. / In Resource Management › Groupware, admins approve or reject pending connections and switch or delete approved ones; only the host is shown.

### 리포트 에이전트 / Report agent

채팅 답변의 데이터로 대시보드와 보고서를 HTML 한 장(Pretendard)으로 만들고, 쓰는 동안 화면이 바로 채워집니다. 오른쪽 채팅으로 데이터를 더 조회하거나 화면을 고치고, 고칠 때마다 버전이 쌓입니다. 숫자는 조회한 데이터에서 화면의 스크립트가 계산하고, 결과물은 외부 통신이 막힌 격리 창에서 돕니다. 저장한 리포트는 홈의 **리포트 에이전트** 탭(내 보관소 · 내 그룹 · 전체 게시판)에 실제 화면 미리보기로 모이고, 그룹이나 메일로 공유하거나 HTML 파일로 내려받을 수 있습니다.

Turn a chat answer's data into one HTML page holding a dashboard and a report (Pretendard), filled in while it is written. The chat on the right fetches more data or edits the page, and every edit adds a version. Numbers are computed by the page from the fetched data, and the page runs in an isolated frame with no network access. Saved reports gather in the home **Report Agent** tab (my library, my groups, all-hands board) with live previews, and can be shared with a group, by mail or as an HTML file.

### Agentic 모드 / Agentic mode

로컬이나 브라우저에서 고른 폴더를 세션에 연결하면 에이전트가 파일을 찾아 읽고 고칩니다. 서브에이전트, 계획, 승인, Git 체크포인트와 되돌리기를 지원합니다. 답은 받는 대로 흘러나오고, 실패하거나 끊긴 턴은 다시 시도할 수 있습니다.

- **명령과 문서**: Windows 에서는 Git Bash 로 명령을 실행해 여러 줄 명령과 heredoc 이 그대로 돕니다. PDF · 워드 · 엑셀 · 파워포인트의 글을 읽고, 그림과 PDF 쪽을 그림으로 보고, HTML · 마크다운을 PDF 로 저장합니다. 메시지에 그림을 붙일 수 있습니다.
- **기억**: 앞 턴의 도구 결과를 원래 모양대로 다음 턴에 다시 싣고, 길어지면 오래된 턴부터 요약으로 접습니다.
- **끝내기 전 확인**: 약속만 하고 끝내는 답, 만들지 않은 파일을 만들었다고 하는 답, 빈 결과로 지어낸 답, 남은 할 일을 끝내기 직전에 잡아 모델에 되돌립니다. 애매한 말투는 가벼운 모델이 판정하고 근거 문장은 코드가 확인합니다. 요청의 조건(조회 · 분석 · 변경 · 시험 · 발송)을 실제 도구 결과와 대조해 완료 · 부분 완료 · 검증 미완료를 구분합니다.
- **되묻기와 할 일 목록**: 사용자만 아는 것은 선택지와 함께 묻고, 여러 단계의 일은 할 일 목록으로 진행을 보입니다.
- **안전**: 코드를 실행하는 명령은 자동 모드에서도 승인을 거칩니다. 승인 없이 도는 git 읽기 명령은 저장소 설정을 먼저 확인하고, 확인되지 않은 설정이 있으면 승인을 묻습니다.
- **모델**: 어떤 모델이 답했는지 턴마다 남기고, 할당량이 소진되면 다음 모델로 내려가며 그 사실을 알립니다.

Connect a folder picked locally or in the browser; the agent finds, reads and edits files, with sub-agents, plans, approvals, Git checkpoints and undo. Answers stream as they arrive and a failed or interrupted turn can be retried.

- **Commands and documents**: on Windows commands run in Git Bash, so multi-line commands and heredocs work as written. The agent reads text from PDF, Word, Excel and PowerPoint files, views images and PDF pages as images, and saves HTML or Markdown as PDF. Images can be attached to a message.
- **Memory**: tool results from earlier turns are replayed in their original shape, and older turns fold into a summary when the conversation grows.
- **Checks before finishing**: promise-only answers, files claimed but never written, answers built on empty results and unfinished to-dos are caught before the turn ends and sent back to the model. A light model judges ambiguous wording and the code verifies the quoted sentence. The request's conditions (read, analyze, change, test, send) are compared with actual tool results to tell completed, partial and unverified apart.
- **Questions and to-dos**: the agent asks with choices when only the user knows, and shows progress on multi-step work as a to-do list.
- **Safety**: commands that execute code ask for approval even in Auto mode. Git read commands that run without approval check the repository config first and ask when it has unverified entries.
- **Models**: each turn records which model answered; when a quota is spent the next model takes over and says so.

### AI Agent 화면 / AI Agent view

Agentic 모드에서 만든 에이전트를 배포해 쓰는 화면입니다. 에이전트는 지시문(`.ai365/agent.md`)과 스킬, 참고 자료로 이루어지고, 배포할 때 넣을 파일을 고릅니다. 쓰는 사람은 자기 PC 의 폴더를 열어 대화하거나 자주 쓰는 요청 버튼을 누릅니다. 배포본은 고정되고 새 판은 새 대화부터 적용됩니다.

- **만들기 절차와 시험**: `/agent` 명령이나 "에이전트를 만들어 줘" 요청은 내장 절차(자료 읽기 → 지시문 → 시험 정하기 → 시험 실행 → 고치기 → 보고)를 따릅니다. 시험은 지금 폴더의 지시문으로 에이전트를 배포된 대화와 같은 조건으로 돌리고, 기대 항목마다 통과 · 실패 · 알 수 없음을 근거와 함께 채점합니다. 시험에서는 웹과 연결 도구에 접속하지 않고, 묻기 모드에서는 시험을 돌리기 전에 승인을 묻습니다.
- **예시 에이전트**: 서버가 처음 켜질 때 예시 여섯 개(회의록 정리 · 문서 검토 · 매출 브리핑 · 자료 조사 · 주간 보고 · 문서 다듬기와 번역)를 넣습니다.

This view runs agents built in Agentic mode. An agent is its instructions (`.ai365/agent.md`), skills and reference material, and you pick the files to include when deploying. People open a folder on their own PC and chat, or press a button for a frequent request. A deployed version is pinned; a new version applies from the next conversation.

- **Building procedure and tests**: the `/agent` command or a "build me an agent" request follows a built-in procedure (read the material, write instructions, define tests, run them, fix, report). A test runs the agent from the folder's current instructions under deployed-chat conditions and grades each expectation as pass, fail or unknown with evidence. Tests never reach the web or connectors, and in ask mode an approval is asked before they run.
- **Sample agents**: six samples are added on first start (meeting minutes, document review, sales briefing, research, weekly report, polish and translate).

### 파일 창 / File shell

채팅에서 만든 문서와 파일을 오른쪽 탭 창에서 열어 보고, 한 장만 다시 만들거나 되돌릴 수 있습니다. 웹 페이지는 창 안 웹 탭에서 읽기 보기로 엽니다.

Files made in chat open in a tabbed panel on the right, where a single page can be regenerated or undone; web pages open in an in-panel reader tab.

### 관리 센터 / Admin center

접근 권한, 조직도, 금칙어, 토큰 정책, AI 감사 보고서, 로컬 LLM, 워크플로우, API 연결, M365 연동(메일 · 일정 · To Do · SharePoint 켜기/끄기), 사용 현황, 청구 현황을 관리합니다.

Manage access permissions, the org chart, banned words, token policy, the AI audit report, local LLM, workflows, API connections, M365 integration (mail, calendar, To Do and SharePoint switches), usage and billing.

## 코드 위치 / Code layout

서버 코드는 `app/`, 화면은 `frontend/`와 `static/`, 시험은 `tests/`에 있습니다. 샘플 데이터의 이메일 주소와 도메인은 공개용 예시 값으로 바꿔 두었습니다.

Server code is in `app/`, screens in `frontend/` and `static/`, tests in `tests/`. E-mail addresses and domains in the sample data are replaced with public example values.

## Contributor

Jiwoo Choi
