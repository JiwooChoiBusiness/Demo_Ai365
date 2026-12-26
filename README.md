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

로컬이나 브라우저에서 고른 폴더를 세션에 연결하면 에이전트가 파일을 찾아 읽고 고칩니다. 서브에이전트, 계획, 승인, Git 체크포인트와 되돌리기를 지원합니다. 답은 받는 대로 흘러나오고, 실패하거나 끊긴 턴은 다시 시도할 수 있으며, 앞 턴에서 읽은 파일과 명령 결과를 다음 턴이 이어받습니다. 생각 깊이를 고를 수 있고, 파일을 고치는 승인에는 바뀔 내용이 미리 보입니다. 코드를 실행하는 명령은 자동 모드에서도 승인을 거칩니다.

Connect a folder picked locally or in the browser; the agent finds, reads and edits files, with sub-agents, plans, approvals, Git checkpoints and undo. Answers stream as they arrive, a failed or interrupted turn can be retried, and the next turn keeps the files and command results of earlier turns. You can pick a thinking depth, approvals for file edits preview the change, and commands that execute code ask for approval even in Auto mode.

### AI Agent 플랫폼 데모 / AI Agent platform demo

업무 API를 붙인 LLM 에이전트(지시문 + 허용 API + 쓰기 전 확인 + 선택 화면)를 만들고, 시나리오를 AI가 채점하는 게시 관문을 거쳐 게시하는 데모입니다. 홈 대화가 게시된 에이전트를 골라 부르고 단계마다 걸린 시간을 보여 줍니다. 기본 제공 에이전트 4개(주문 메일 · 웹 주문 · 수요 예측 · 개인 업무)와 운영 화면(실행 기록 · 에이전트별 집계 · 사용량 · 보안 경고 처리)이 있고, 실행 권한은 서버가 확인합니다. 에이전트 화면은 코딩 에이전트에게 말로 요청해 고치고 격리된 미리보기에서 바로 실행해 봅니다.

Build LLM agents on business APIs (instructions, allowed APIs, confirm-before-write and an optional screen) and publish them through a gate where AI grades each scenario. The home chat picks and calls published agents and shows how long each step took. Four built-in agents (order mail, web orders, demand forecast, personal work) and operations screens (run history, per-agent totals, usage, security-alert handling) are included, and the server checks who may run each agent. Agent screens are edited by asking a coding agent and run right away in an isolated preview.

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
