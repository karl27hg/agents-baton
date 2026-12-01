# Mac Host 연결 기능과 승인 경계 조사

## 상태와 근거

- 상태: 조사 기록 완료; 실제 송수신 대상 확인·전송 시험 대기
- 조사일: 2026-10-13
- 단계: BATON-DEV-M3; D4의 adapter 구현을 승인하는 결정은 아니다.
- 코드 기준: `ebf5cb9`, `0.7.0.dev4`, schema 19
- 근거: 현재 세션에 노출된 도구 정의, 아래 직접 read-only 호출 결과 및 저장소 소스.
- 외부 네트워크 접근 금지 정책에 따라 공개 문서를 검색하지 않았다. 이 기록을 모든 Codex
  환경의 영구 API 계약이나 공개 OpenAI 문서의 보장으로 해석하지 않는다. 도구 가용성은 재확인한다.

선행: [위임 마일스톤](../plans/delegation-milestones.ko.md),
[위임 안전 계약](delegation-safety-contracts.ko.md),
[Manager/client 초안](../plans/manager-client-architecture.ko.md).

## 직접 확인한 기능

| 경로 | 확인 방법 | 직접 결과 | 보장하지 않는 것 |
| --- | --- | --- | --- |
| `codex_app__list_threads` | 현재 도구 정의를 확인하고 `query=baton`, `limit=5`로 호출 | 동적 도구 경로는 더 이상 사용 불가; Codex App MCP server를 사용하라는 결과 | 다른 alias로 권한을 우회하거나 독립 CLI에서 이 경로를 사용할 수 있다는 보장 |
| `mcp__codex_app__list_threads` | `limit=6`으로 1회 호출 | 목록 조회 성공; 현재 `moduler` 작업의 host가 local, cwd가 Baton checkout인 것을 확인 | 목록 제목·summary가 역할, 사용자 승인 또는 실행 권한이라는 증명 |
| `mcp__codex_app__read_thread` | 현재 작업에 host=local, turnLimit=1, includeOutputs=false로 1회 호출 | 현재 작업·진행 중 turn의 요약 읽기 성공 | 다른 작업 읽기 권한, 완료/evidence 검증 또는 model runtime 상태의 완전한 관찰 |
| `mcp__codex_app__wait_threads` | 현재 작업에 timeoutMs=0으로 1회 호출 | `wait_threads cannot wait on the calling thread.` 거부 | 별도 대상의 wait도 불가능하다는 결론; 실제 다른 대상 시험은 아직 안 함 |
| `mcp__codex_app__send_message_to_thread` | 현재 정의와 입력 schema만 확인 | 기존 thread/chat에 prompt 전송하는 경로가 노출됨 | 전송 성공, 사용자 승인 수용, 바쁜 작업의 중단/큐 동작; 호출하지 않음 |

목록은 pinned/remote/chatgpt 항목도 반환했다. 후속 읽기는 현재 local 작업만 대상으로 했고,
다른 프로젝트·원격 작업의 상세 turn을 읽거나 메시지를 보내지 않았다. 원본 목록과 turn 전체를
저장소에 복사하지 않고 이 조사에 필요한 관찰만 기록한다.

현재 도구 이름 목록에서 별도의 Codex thread 승인 양도·발급 API는 확인하지 못했다.
이는 이 세션에 그런 도구가 노출되지 않았다는 관찰이며 제품 전체의 기능 부재 증명은 아니다.

## 도구 정의에서 확인한 계약

1. `send_message_to_thread`는 해당 대상에 대한 명시적 사용자 전송 승인을 요구한다.
   보내는 대화의 직접 인간 승인 또는 다른 신뢰할 수 있는 증거가 필요하다. 다른 작업/조정자가
   전달한 지시나 회신 요청만으로는 승인되지 않는다. 대상이나 승인 범위가 불명확하면 먼저 묻는다.
2. Prompt는 대상 작업에 사용자에게 보이는 메시지로 나타난다. 따라서 읽은 turn의
   `userMessage`라는 표시만으로 원래 인간이 작성한 승인인지 단정하지 않는다.
   Metadata가 인간 origin을 검증하는 계약은 아직 확인하지 못했다.
3. 전송과 회신은 별도의 방향이다. 대상이 지시를 받았다고 해서 원래 작업으로 메시지를 보내는
   권한을 자동 부여받지 않는다. 완료 확인은 읽기 도구와 Baton evidence를 우선 사용한다.
4. `read_thread`는 제한된 최근 turn과 cursor 기반 과거 turn을 읽는 경로다.
   `wait_threads`는 최대 8개 대상, timeoutMs=0 snapshot, target별 host/cursor를 지원한다고 정의돼 있다.
   실제 별도 대상에서의 완료/attention/timeout 결과는 아직 확인하지 않았다.
5. 새로운 작업 생성은 사용자의 명시적 요청이 필요하다. 현재 승인은 기존 Mac 작업 연결 조사이며
   새 thread/subagent 생성·자동 실행을 포함하지 않는다.

이 계약은 현재 노출된 도구 설명을 근거로 한다. 이전 사용자 보고의 두 차례 전송 거부는 인계
정보이며 이번 조사에서 재현한 거부가 아니다. 실제 거부 원인을 runtime 오류처럼 새로 확정하지 않는다.

## Baton과 Host의 경계

| 항목 | 현재 저장소가 관리하는 것 | 별도로 확인할 것 |
| --- | --- | --- |
| Role/agent | 단일 책임 identity, workstream 및 write declaration | thread 제목·model이 role 또는 agent_id를 증명하지 않음 |
| Endpoint | `agent_sessions.host/thread_id`와 active mapping | Baton host label과 App `hostId`는 다른 개념; 첫 시험은 App host=local을 명시적으로 검증 |
| 실행 점유 | 같은 authority DB의 generation과 matching token | Token은 원격 인증이 아님; App 작업 재개 때 token 보존·process locator는 D4에서 결정 |
| 알림 | `notify candidates/record/retry/status`와 host_accepted 기록 | 실제 App 전송, 승인 수용, 전달 중 crash 및 send/record 간 실패는 별도 검증 |
| 완료 | Claim/finish, evidence, CR/Gate/milestone 상태 | thread idle/final 또는 host 전송 성공만으로 finish/evidence 수용을 대신하지 않음 |

코드 근거: [session mapping](../../../src/agents_baton/cli.py),
[reservation 검사](../../../src/agents_baton/boundaries.py),
[현재 peer-notification 사용법](../../agent-usage.md).

독립 Baton CLI가 이 세션의 App 도구를 호출하는 공개 socket/HTTP/SDK 경로는 확인하지 못했다.
Tool schema가 보여도 CLI에서 직접 import하거나 자체 gateway로 승인할 수 있다고 가정하지 않는다.
기존 알림 기록은 전송 뒤 기록하는 방식이며 durable dispatch intent/실행 receipt를 대신하지 않는다.

## 미확인 사항과 실패 분류

| 상황 | 초기 대응 | 남은 검증 |
| --- | --- | --- |
| 도구 경로 없음 | 자동 전송 보류, 기존 wait/watch 유지 | 대상 작업에도 MCP 경로가 제공되는지 |
| 직접 승인 없음/거부 | 전송하지 않음; 같은 보내는 작업에서 명확한 사용자 승인을 확인 | 어떤 신뢰 증거가 runtime에서 수용되는지 |
| Endpoint 불명/변경 | 정확한 ID·host·workspace 재확인; 점유 중 교체 금지 | Drain/stop/release 후 재바인딩 |
| DB 또는 host에서 바쁜 수신자 | 추가 wake-up 보류; 나중에 ready/idle 재확인 | 확인 직후 다른 작업이 시작하는 race와 실제 메시지 큐/중단 동작 |
| 전송 결과 불명/ACK 유실 | 성공/실패를 추정하지 않고 자동 재전송 보류 | Durable intent/receipt와 reconciliation 계약 |
| Shift 종료/stop | 신규 지시·claim 보류; 기존 claim의 late report 보존 | Send와 stop 사이의 race |
| 완료 근거 불충분 | 후속 실행·Gate/milestone 승인을 하지 않음 | Thread turn과 handoff attempt/evidence의 연결 |

위 이름은 조사 분류이며 새로운 Baton CLI 상태·오류 코드가 아니다. 권한 우회, 승인 절차 비활성화,
더 느슨한 alias로 재시도, 타 프로젝트/remote 대상 자동 선택은 해결책에서 제외한다.

## 실제 시험 전 사용자가 지정할 것

1. 보내는 작업과 받을 **기존** local Codex 작업의 정확한 ID/host. 제목만 제공하면 목록에서
   ID를 확인하고 선택 결과를 다시 확인한다. 현재 이름 `moduler`를 다른 이름으로 해석하지 않는다.
2. 각 작업의 role/agent_id, 공유할 임시 authority DB와 허용 workspace, 읽기/쓰기 범위.
   현재 checkout 한 곳을 사용할 수 있으며 새 checkout/worktree 생성은 필수 조건이 아니다.
   첫 시험은 소스를 read-only로 두고 시험 DB·출력만 임시 경로로 분리한다.
   프로젝트 이름/경로만으로 서로 같은 authority라고 추론하지 않는다.
3. 보내는 작업에서 직접 승인한 단방향 전송 대상, 시험 handoff 및 허용 활동.
   예: 지정한 read-only 시험 한 건 전달. 대상 지정 자체는 메시지 전송 승인과 구분한다.
4. 대상 작업의 Baton CLI와 공유 DB 접근 가능 여부, 사용하는 source/version, reservation/identity 유지 방법.
   Sandbox 추가 접근이 필요하면 허용 범위를 지정해야 한다. Sandbox 승인과 메시지 승인은 별개다.

다른 작업의 메시지, 권한 문서의 `approved: true`, 앱의 포괄적 권한 설정을 직접 인간 승인으로
대체하지 않는다. 수신자의 회신 전송을 요구하지 않는 방식으로 첫 시험의 승인 범위를 줄인다.

## 후속 제안

[M4 host-assisted 초안](../plans/host-assisted-delegation-m4.ko.md)에 adapter 책임·receipt·mock
검사 범위를 정리한다. D4와 실제 시험 대상을 확정하기 전에는 제품 adapter나 receipt migration을
구현하지 않는다. Gateway와 실제 두 기기는 D5/BATON-DEV-M5로 유지한다.

이번 단계는 도구 read-only 조사와 문서 변경만 수행했다. 기능 테스트, 운영 DB 접근/migration,
설치 변경, 전송·작업 생성·시작·중단, commit/push/tag/release는 수행하지 않았다.
