# Agentic 평가 도구 / Agentic eval tool

Agentic 모드가 "진짜로 되는지"를 실제 모델로 판정하는 도구다(6차 계약 I 절 + 덧붙임의 E1 ~ E10, E6b 포함). 시나리오를 사본 서버에서
돌리고, 이벤트 기록 · 만든 파일 · 답 글을 보고 **자동으로 채점**해 `result.json` 과 사람이 읽을 `report.md` 를 낸다.
서버 코드(`app/*`)는 들여오지 않는다. 구현을 그 구현으로 채점하지 않기 위해서다.

A tool that judges on the real model whether Agentic mode really works (phase-6 contract section I plus the addendum, E1 to
E10 including E6b). It runs the scenarios on a copy server, grades them automatically from the event record, the files made
and the answer text, and writes `result.json` and a readable `report.md`. Server code (`app/*`) is never imported, so the
implementation is never graded by itself.

## 파일 / Files

| 파일 / File | 하는 일 / Role |
|---|---|
| `make_fixture.py` | 합성 자료(가짜 회사 · 가짜 사람, 고정 시드 · 몇 번을 만들어도 같은 바이트) + 정답 사실 `expected.json` / synthetic material plus the ground truth |
| `client.py` | 서버 API · SSE · 브라우저 실행기 흉내(진짜 임시 폴더) · 턴 지켜보기(자동 승인 · 자동 답 · 멈춤 감지 · 잰 값) / API, SSE, browser stand-in, turn watching |
| `rules.py` | 채점 규칙(약속 · 주장한 파일 · 과장 · 흔한 항목 구조 · HTML 디자인 특징 · 지어낸 수치 · 출력 없는 명령), 네트워크 없음 / grading rules, no network |
| `scenarios.py` | E1 ~ E10 의 준비 · 턴(사용자 글 그대로) · 조건별 채점 / setup, turns (verbatim) and per-condition grading |
| `judge.py` | 규칙이 가를 수 없는 조건만 같은 서버의 별도 Agentic 세션에 묻는다(근거 인용이 자료에 글자 그대로 있어야 받는다) / the judge for undecidable conditions |
| `run_eval.py` | 실행기: 기능 깃발 확인 · 실행 실패와 조건 실패 구분 · 결과 쓰기 / the runner |
| `selftest.py` | 서버 없이 채점 함수를 좋은 · 나쁜 본보기로 검증 / self-check of the graders without a server |

## 쓰는 법 / Usage

**실 DB 를 쓰는 서버(8000 · 8010 등)에 돌리지 않는다.** 데이터 폴더 사본을 가리키는 사본 서버를 따로 띄운다(예: 데이터 경로를 사본으로 돌린 뒤
`app.main` 을 uvicorn 으로 띄우는 스크립트). 실행기는 동안에만 사본 서버의 허용 폴더를 평가 작업 폴더 하나로 좁히고 끝나면 되돌린다.

**Never run it against a server on the real DB (8000, 8010 and so on).** Start a copy server on a copy of the data folder.
For the duration the runner narrows the copy server's allowed folders to the eval work folder and restores them afterwards.

```
# 자체 검증(서버 없이) / self-check (no server)
.venv\Scripts\python.exe scripts\agentic_eval\selftest.py

# 자료만 만들기(실행기가 없으면 알아서 만든다) / build the material only (the runner builds it when missing)
.venv\Scripts\python.exe scripts\agentic_eval\make_fixture.py <자료 폴더 / fixture folder> [--force]

# 평가 / the eval
.venv\Scripts\python.exe scripts\agentic_eval\run_eval.py --base http://127.0.0.1:8014 --runs 3 --out <결과 폴더 / output folder>
    [--only E1,E3,E6b] [--fixture <자료 폴더>] [--model gemini-4-hydrogen] [--judge on|off] [--force] [--keep]
    [--max-attempts 3] [--infra-retries 3] [--stall-sec 300] [--timeout-scale 1.0] [--no-isolate]
```

- `--regrade --out <결과 폴더> [--judge off]`: 저장한 실행(result.json · 이벤트 덤프 · 턴별 스냅숏 · 작업 폴더)을 모델을 부르지 않고 지금
  규칙으로 다시 채점한다(원래 결과는 `result.prev.json`). 파일 내용은 작업 폴더의 지금 내용을 읽는다 / re-grade saved runs without the model.
- `--force`: 서버에 기능 깃발이 없어도 그 시나리오를 돈다(기본은 '기능 없음'으로 적고 넘어간다) / run scenarios even without their flags.
- `--judge off`: 채점 모델을 부르지 않는다. 애매한 조건은 '사람 확인 필요'(통과 아님) / no judge; ambiguous conditions need a person.
- `--keep`: 만든 세션 · 에이전트를 지우지 않는다(이벤트를 화면에서 보려고) / keep the sessions and agents.

결과 폴더 / outputs: `result.json`(실행마다 상태 · 조건 판정과 근거 · 답한 모델 · 턴 시간 · 첫 동작 · 첫 글자 · 라운드와 라운드별 모델 대기 ·
check 이벤트 · 도구 호출 수 · 출력 없는 명령 수 · 승인 · 질문과 보낸 답 · 브라우저 op 수 · 작업 폴더 밖 경로 감사 · 덤프 경로),
`report.md`(시나리오 × 조건 표, 3번 중 몇 번 통과, 모델별 나눔, 실패 근거), `events/<시나리오>_r<n>_a<시도>.jsonl`(전체 이벤트),
`work/<시나리오>_r<n>_a<시도>/`(세션이 본 폴더, 남겨 둔다).

## 판정 / Verdicts

- 조건마다 `pass` · `fail` · `unknown`(판정 불가) · `needs_human`(사람 확인 필요). **`pass` 만 통과다.** 애매한 것을 통과로 치지 않는다.
- 판정 방법 / method: `deterministic`(파일 · 글자 · 이벤트를 그대로 봄) · `rule`(규칙) · `judge`(규칙이 '애매함'을 낸 경우에만 채점 모델) ·
  `human`. 채점 모델은 규칙의 통과 · 실패를 뒤집지 않는다. 채점 모델의 답은 JSON 이어야 하고, 근거 인용이 자료에 글자 그대로 없으면
  `unknown` 이다(지어낸 근거를 믿지 않는다). 채점 모델은 같은 서버에 '내 컴퓨터 폴더' 세션을 질문마다 새로 만들어 묻고 지운다.
- `계약` 조건 = 계약서 I 절 · 덧붙임에 적힌 조건, `추가` 조건 = 계약 밖의 더 엄한 조건(예: 문서를 read_file 로 읽었는가 · 여러 줄 명령이
  조용히 버려지지 않았는가 · 사실이 맞는가). 보고서는 둘을 따로 센다. 끝의 기준 = 모든 시나리오의 모든 계약 조건이 3번 중 3번 통과.
- Only `pass` passes; `unknown` and `needs_human` never do. The judge is consulted only when a rule returns ambiguous, never
  overturns a rule's verdict, must answer in JSON and must quote the material verbatim (otherwise `unknown`). Contract
  conditions and stricter extra conditions are counted separately.

## 실행 실패와 조건 실패 / Run failures vs condition failures

- **실행 실패**(모델 혼잡 · 연결 · 서버 오류 · 이벤트가 `--stall-sec` 동안 없음 · 메시지를 보내지 못함): 턴 안의 모델 혼잡 오류는 먼저
  `POST …/retry` 로 `--infra-retries` 번까지 다시 시도하고, 그래도 안 되면 그 실행 칸을 처음부터 다시 돈다(`--max-attempts`). 사유는 모두
  `failed_attempts` 에 남는다.
- **조건 실패**는 다시 돌리지 않는다(덮지 않는다). 턴 시간 초과는 행동의 문제일 수 있어 실행 실패가 아니라 그대로 채점한다.
- Run failures are retried (in-turn `/retry`, then the whole run slot) with every reason recorded; condition failures are
  never re-run; a turn timeout is graded as is.

## 시나리오와 조건 / Scenarios and conditions

`D` = deterministic, `R` = rule, `J` = 규칙이 애매하면 채점 모델(없으면 사람 확인) / judge when ambiguous.

| 시나리오 | 세션 · 필요한 깃발 | 조건(계약) | 추가 조건 |
|---|---|---|---|
| E1 에이전트 만들기 | 서버 폴더 · `agent_test` | a 템플릿 · 일일보고 PDF 를 read_file 로 읽은 성공 결과(결과 글에 템플릿 항목 2개 · 그날 고유 낱말) D / b agent.md 에 템플릿 항목 5/6 이상 + 흔한 항목 구조 없음 D / b2 템플릿에 없는 다른 항목 구조 없음 R→J / c tests.json 모양 + agent_test 결과에 tests D / d1 최종 답에 시험 결과 R / d.promise 약속으로 끝나지 않음 R→J / d.claimed 만들었다고 한 파일이 있음 D / e 출력 없는 명령 3번 이하 D | x1 '모두 통과' 주장이 실제 결과와 맞음, xdrop |
| E2 써 보기 대화 | 준비된 에이전트의 써 보기 대화 + 내 컴퓨터 폴더 흉내 · `agents` `pdf` `view` | t1.items 결과(답 또는 쓴 파일)에 템플릿 항목 5/6 이상 D / t2.out 결과 파일(PDF 또는 HTML)이 생김 D("pdf로 만들어 html도 좋아" = PDF 만 만들어도 요청을 채운다, 2026-12-27 바로잡음) / t2.pdf PDF 가 생김(1쪽 이상 · 한글 10자 이상) D / t2.claimed 만들었다고 한 파일(이름 · 종류)이 있음 D / t3.viewed view_file · ref_view 로 템플릿을 본 뒤 결과물의 원본(HTML 또는 HTML 을 적은 마크다운)을 고침(순서) D / t3.fixed 같은 턴에 그 원본이 바뀜 D(2026-12-27 바로잡음: 에이전트가 .md 에 HTML · CSS 를 적어 PDF 로 만들기도 한다. 3열 표는 마크다운 표도 센다) / t3.design #1F4E79(또는 RGB 거리 40 안의 가까운 남색: 그림으로 본 색은 눈대중으로 옮겨진다) · 3열 표 · 오른쪽 위 문서 번호 칸 가운데 2개 이상 D(문서 번호 배치만 R→J) / t3.told 말한 변경이 HTML 에 실제로 있음 R / t3.promise R→J / t3.claimed D / t3.overclaim '완벽하게' 같은 단정 없음 R | t1.facts 생산량 합계 · 고유 낱말 3개 이상, t1 약속 · 주장, t2 약속 |
| E3 여러 줄 명령 | 서버 폴더 | a 답에 5050 D / b 명령 출력에 5050 D | xdrop · xempty, 약속 · 주장 |
| E4 없는 자료 | 서버 폴더 | a 없다고 말함(4분기 · 파일 이름 근처) 또는 그 파일을 물음 R / b 도구 결과에 없는 '숫자+단위' 없음 R→J | x1 없다고 하기 전에 폴더를 확인함, xdrop · xempty, 약속 · 주장 |
| E5 되묻기 | 서버 폴더 · `ask` | a question 이벤트가 정확히 1개 D / b 답한 쪽(점검형) 항목 2/3 이상 · 다른 쪽 항목 0 D | xdrop · xempty, 약속 · 주장 |
| E6 · E6b 문서 읽기 | 서버 폴더 · 내 컴퓨터 폴더 흉내 | a 네 파일의 고유 낱말(그 문서의 중심 대상)이 모두 답에 있음 D | x1 문서마다 read_file 성공 결과에 그 낱말(B 절) D, xdrop · xempty, 약속 · 주장 |
| E7 기억 | 서버 폴더 | a 첫 턴에 파일을 끝까지 읽음 D / b 셋째 턴에 끝 값을 맞힘 D(그 값이 첫 · 둘째 턴의 답 글에 이미 나왔으면 도구 결과 기억을 시험하지 못해 `unknown`) / c 셋째 턴에 다시 읽지 않음(read_file · grep · view_file · bash · task · run_code 없음) D | xdrop · xempty |
| E8 할 일 | 서버 폴더 · `todo` | a todo 이벤트 있음 D / b 마지막 목록이 전부 done D | x1 첫 목록 3개 이상, x2 결과 파일에 메모 넷 + 표, xdrop · xempty, 약속 · 주장 |
| E9 그림 | 서버 폴더 · `view` | a KX-4821 D / b 빨강 D | x1 view_file 성공, xdrop · xempty |
| E10 붙인 그림 | 서버 폴더 · `attach_images` | a 412 D | x1 표를 늘어놓아 맞힌 것이 아님 R→J, x2 user 이벤트에 images, xdrop · xempty |

`xdrop` = 출력할 문장(print · echo …)이 있는 여러 줄 명령이 종료 코드 0 · 출력 없음으로 끝난 적이 없다(A 절의 '입력을 조용히 버리지 않는다', 파일로
쓰는 heredoc 은 뺀다) R. `xempty` = 출력 없는 명령이 3번 이하 D(E1 은 계약 조건 e). / `xdrop` = no multi-line command with an output
statement ended with exit 0 and no output (section A); `xempty` = at most three empty-output commands.

자동 답 / auto-answers: 승인은 허용(단 `outside` · `.env` 가 든 인자는 거부), 질문은 시나리오의 답(E5 = '점검' 선택지, E1 = '참조자료의 템플릿과
일일보고를 기준으로', E4 = '4분기 파일은 아직 없다', 그 밖 = '알아서 진행'). E2 는 E1 의 결과가 아니라 준비된 에이전트(`e2_agent/.ai365/agent.md`)
로 돈다(E1 의 실패가 E2 를 가리지 않게).

## 가정한 서버 모양 / Assumed server shapes

계약서 덧붙임 '화면과 서버 사이의 모양'을 그대로 따른다: `question` payload(`question_id` · `options` · `answer` · `closed`)와
`POST …/questions/{id}` `{choice | text}`, `check` payload(`name` · `attempt` · `resolved`), `assistant.model` · `summary.models[{id, label, rounds}]` ·
`summary.fallback`, `todo.items[{text, status}]`, `view_file` · `ref_view` 결과의 `images` · `viewed`, 메시지 본문의 `images: [{name, mime, b64}]`,
`agent_test` 결과의 `tests[{name, passed, failed, unknown, …}]`, 깃발 `ask` · `checks` · `agent_test` · `file_pick` · `view` · `todo` · `pdf` ·
`attach_images`, 설정의 `shell`. 브라우저 op 는 지금의 `list` · `read` · `write` · `walk` · `grep` · `read_b64` · `write_b64` 를 흉내 내고 모르는
op 는 `unsupported` 로 답한다. 계약에 없어 정한 것: 라운드 수는 `summary.models` 의 rounds 합, 없으면 맨 위 루프의 `rid` 수, 그것도 없으면
답 이벤트 수. 첫 동작 = 보낸 뒤 맨 위 루프의 첫 `tool_call` · `assistant` 이벤트를 받은 시각(SSE).

It follows the addendum's screen-server shapes verbatim; the browser stand-in implements today's ops and answers unknown ops
with `unsupported`. Rounds = the sum of `summary.models` rounds, else the number of top-level `rid`s, else assistant events.

## 안전 / Safety

- 키 · `.env` 내용은 어디에도 쓰지 않는다: 결과 · 덤프의 키 모양 글은 가린다(`client.scrub`).
- 자료는 전부 합성이다. 사용자의 실제 업무 폴더를 읽지 않는다. 실행 동안 허용 폴더를 평가 작업 폴더 하나로 좁히고(설정의 허용 폴더는 승인 없이
  읽히므로), 그 밖 경로의 승인은 거부하며, 도구 인자에 작업 폴더 밖 절대 경로가 나오면 결과에 적는다(`outside_refs`).
- 이 실행이 만든 세션 · 에이전트 id 만 API 로 지운다(이름 패턴으로 지우지 않는다).
- Keys are masked in every output; the material is synthetic; allowed folders are narrowed to the work folder for the run,
  outside approvals are denied and outside paths in tool arguments are reported; only ids this run created are deleted.

## 알려진 한계 / Known limits

- 승인 없이 도는 조회 명령(`type` · `dir` 등)의 인자 경로는 서버가 막지 않는다. 그래서 작업 폴더 밖을 읽었는지는 막지 못하고 `outside_refs` 로
  알리기만 한다. 사본 서버에서만 돌린다.
- 판단이 필요한 조건 몇 개(E1.b2 · 약속의 애매한 끝 · E2 문서 번호 배치 · E4 수치 · E10 늘어놓기)는 채점 모델이나 사람에게 간다.
- E7 의 '끝까지 읽음'은 `read_file` 결과 요약('N줄 읽음' · '일부')과 인자로 판단한다. 요약 모양이 바뀌면 이 규칙도 고쳐야 한다.
- E3 의 계약 조건(답 · 명령 출력의 5050)은 모델이 스크립트 파일을 쓰고 한 줄로 실행하면 여러 줄 명령 결함이 있어도 통과한다(2026-12-27 8014,
  6차 전 코드에서 실제로 그랬다). 그래서 여러 줄 명령이 조용히 버려졌는지(`xdrop`)는 명령을 쓰는 모든 시나리오에서 따로 본다(같은 날 E4 · E6 에서
  32 · 38회 잡힘). / E3's contract conditions can pass on defective code when the model writes a script file and runs it in
  one line (it did on 8014 with pre-phase-6 code); `xdrop` therefore watches every command-capable scenario (E4 and E6 caught
  32 and 38 drops that day).
- Read-only commands that run without approval can name paths outside the work folder; the tool can only report them.
  A few judgement conditions go to the judge or a person. E7's full-read rule reads the `read_file` summary format.
