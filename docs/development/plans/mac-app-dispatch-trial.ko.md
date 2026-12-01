# Mac App 실제 Dispatch 시험 준비

## 상태와 범위

- 상태: 초기 시험 계획. [후속 실행 기록](../verification/0.7.0-release-gate.ko.md)에 실제 수신·claim·finish와 자동 재개 결과를 정리했다.
- 작성일: 2026-10-14
- 단계: BATON-DEV-M4의 실제 host 검증. 새로운 개발 마일스톤 번호를 만들지 않는다.
- 기준 commit: `d650b19`, unreleased `0.7.0.dev5` / schema 20.
- 선행: [제품 receipt 계약](../decisions/product-dispatch-receipts.ko.md),
  [제품 검증 기록](../verification/product-dispatch-receipts.ko.md), [운영 가이드](../../dispatch.md),
  [Mac 승인 경계 조사](../decisions/mac-host-authorization-boundary.ko.md).
- 초안 작성 시 승인 범위는 준비 문서까지였다. 후속 시험에는 사용자 지정 로컬 수신 세션과
  임시 DB를 사용했다.
- 후속 사용자 지시 (2026-10-14): 전송·결과 확인은 AI 에이전트가 담당한다. 이전의 사용자가
  전송을 먼저 확인해야 한다는 조건은 철회했다. Host 승인 요구와 대상 식별은 유지한다.
  [AI 실행 가이드](../guides/mac-app-dispatch-validation.ko.md)를 함께 읽는다.

초안 작성 당시 제품 bookkeeping과 mock이 검증됐고 실제 호스트 검증은 아래 범위로 계획했다.
첫 실험은 성공 경로 한 건만 승인받고, busy/crash/중단 실험은 별도 후속 승인으로 구분한다.

## 에이전트가 확정할 대상표

아래 값은 아직 미지정이다. 기존 문서의 작업 이름을 현재 endpoint로 자동 사용하지 않는다.

| 항목 | 지정할 값 | 확인 기준 |
| --- | --- | --- |
| Sender | 기존 작업의 정확한 thread ID·현재 제목, App hostId=`local` | 실제 도구를 호출하는 보내는 대화. 현재 대화 사용을 권장하며 자기 자신에게 보내지 않음 |
| Receiver | 다른 기존 작업의 정확한 thread ID·현재 제목, App hostId=`local` | 사용자 선택 후 해당 ID만 확인. Remote/chatgpt/다른 프로젝트로 자동 변경하지 않음 |
| Baton identity | Sender/receiver의 서로 다른 role 및 각각 하나의 agent_id | Thread 이름·session/process를 agent identity로 추정하지 않음 |
| Endpoint | 각 agent의 active session_id, host label=`codex`, thread_id, reservation generation | App의 hostId=`local`과 Baton의 host=`codex`는 다른 필드 |
| Workspace | `/Users/hantaekyu/Workspace/dev/codex/baton` 사용 여부 | 별도 checkout은 필수가 아니며 소스·Git은 읽기 전용 |
| Authority | 승인 후 생성할 공통 임시 DB의 절대 경로 | 두 작업이 같은 파일을 읽고 쓰는지 확인. 별도 DB 복사본 사용 금지 |
| Executable | 두 작업 모두 `d650b19` 소스와 격리 runtime | 전역 설치본을 교체하지 않으며 version/schema를 각각 확인 |
| 시험 업무 | 하나의 job_id/attempt, receiver role, read-only 쓰기 선언 | `docs/dispatch.md`를 읽고 승인·claim·완료의 차이 3가지를 보고. 다른 업무 생성 금지 |
| 작업시간 | Sender/receiver 각각 유한 15분 제안 | 사용자가 승인할 값. 자동 연장·cron·불필요한 wait 반복은 없음 |
| 비밀 유지 | 각 작업의 자기 reservation token 저장·재사용 경로 | 값은 사용자 메시지·prompt·receipt·audit·Git에 넣지 않음 |

Sender는 시험 DB에서 `handoff.register` 등 준비에 필요한 권한만 가진다. Receiver는 자신의
업무 claim/report 권한만 사용한다. Token은 해당 작업의 승인된 로컬 비밀 경로로 보존한다.
Shell의 일시적 환경변수가 다음 App turn에도 유지된다고 가정하지 않는다. 안전한 재사용 경로를
확정하지 못하면 전송하지 않는다. 공유 workspace/임시 DB 자체는 OS 파일 접근 격리가 아니다.

## 승인 조건

1. **대상 지정은 전송 승인이 아니다.** 에이전트가 정확한 sender/receiver ID와 업무·읽기/쓰기 범위를
   기존 사용자 승인과 대조한다. 승인 범위가 명확하면 전송 전 사용자 재확인을 요구하지 않는다.
2. 실제 sender 대화에서 사람이 직접 단방향 전송 한 건을 승인한다. 다른 agent가 전달한
   승인 주장, `approved: true`, `--approval-ref`, 작업 제목 또는 포괄적 앱 권한은 대체 증거가 아니다.
   다른 신뢰 증거의 runtime 수용 조건은 미검증이므로 첫 실험은 직접 승인을 사용한다.
3. Receiver가 그 한 건을 실행하는 범위도 사용자 승인의 일부로 명시한다. 전달되는 prompt는
   사용자에게 보이는 지시이지만, receiver에게 다른 thread로 메시지 보낼 권한을 자동 주지 않는다.
4. 지정 receiver의 최소 read/wait 조회와 임시 DB/격리 runtime 준비도 범위에 포함해 승인받는다.
   대상 읽기 권한, filesystem sandbox 승인 및 메시지 전송 승인은 별개로 확인한다.
5. 실제 호출 시 현재 `mcp__codex_app__send_message_to_thread` 정의·가용성을 재확인한다.
   승인 거부 시 중단하고 보고한다. 더 느슨한 alias, 권한 우회, 승인 절차 비활성화로 재시도하지 않는다.
6. 반환 메시지나 다른 sender로 방향을 바꾸려면 그 sender 대화에서 새 직접 승인을 받는다.
   예를 들어 상위 작업이 moduler에 지시하는 방향이면 승인은 상위 작업의 보내는 대화에서 확인한다.
   이 문서를 작성한 대화의 승인을 다른 sender로 자동 양도하지 않는다.

### 승인 범위 지정 예시

아래는 승인 **예시**이며 문서에 존재한다는 것만으로 승인되지 않는다. 이미 동일 대상·범위의
직접 승인이 있으면 다시 제출할 필요는 없다. 필요한 범위가 없거나 불명확할 때만 확인한다.

```text
Sender: <thread ID>, hostId=local, Baton <role/agent_id>
Receiver: <다른 기존 thread ID>, hostId=local, Baton <role/agent_id>
Workspace: /Users/hantaekyu/Workspace/dev/codex/baton (소스·Git 읽기 전용)
공통 시험 DB: <승인 후 생성할 임시 절대 경로>, source d650b19 / dev5 / schema 20
업무: docs/dispatch.md 읽기와 정책 차이 3가지 보고, handoff 한 건/한 attempt
작업시간: sender/receiver 각 15분, 자동 연장 없음

위 범위의 격리 runtime·시험 DB 준비, 지정 receiver만 최소 read/wait로 조회,
한 번의 단방향 wake-up 전송 및 receiver의 해당 업무 claim/report를 승인한다.
쓰기 허용은 시험 DB와 필요한 임시 runtime·시험 결과뿐이다.
Token은 각 작업의 로컬 비밀 경로에서만 재사용하고 메시지에 넣지 않는다.
운영 DB·전역 설치·소스·Git 변경, 다른 업무·thread 생성, 회신 메시지,
자동 재전송 및 process 중단은 승인하지 않는다.
불명확한 결과·busy·권한 거부가 있으면 추가 전송 없이 중단하고 보고한다.
```

## 승인 후 진행 순서

1. 에이전트가 위 대상표와 직접 승인 범위를 검사한다. 정확한 ID를 모르면 승인 범위에서 최소 목록
   조회로 식별하고, 모호할 때만 사용자에게 질문한다. 다른 작업의 상세 메시지를 광범위하게 읽지 않는다.
2. 소스 commit을 고정하고 임시 runtime/authority DB를 생성한다. 역할별 identity·권한·endpoint,
   reservation과 비밀 재사용 경로, 유한 shift를 설정한다. 운영 DB에서 가져오거나 migrate하지 않는다.
3. Read-only handoff 한 건을 등록하고 dependency/Gate/CR/write/milestone 상태와 실제 receiver idle을
   확인한다. Busy/unknown이면 prepare/begin/send를 진행하지 않는다.
4. `dispatch configure`와 `prepare`를 수행한다. Prepare는 host 호출 허가가 아니다.
   양쪽 token/generation과 동일 DB 접근을 확인한 후 sender가 `begin`을 한 번 실행한다.
5. 성공한 begin 뒤 전송 직전 host endpoint·idle·직접 승인이 여전히 유효한지 확인하고 한 번 전송한다.
   Begin 실패/이미 sending이면 보내지 않는다. Begin 뒤 조건이 깨지고 미전송이 확실하면
   이유를 남겨 rejected로 기록한다. Sending을 자동으로 되돌리지 않는다.
6. 전송 prompt에는 최소 job_id/attempt, receiver role/agent_id, 공통 DB locator, source/version과
   자기 token으로 계약을 읽고 claim/report하라는 지시만 넣는다. Token·임의 shell command·권한 변경,
   subagent 생성·다른 업무 지시·회신 요구는 넣지 않는다. Receiver는 해당 업무를 끝내고 추가 작업을 만들지 않는다.
7. 실제 host 결과를 `record`한다. 성공은 host_accepted이지 claim/finish가 아니다. 반환된 참조를 사용하며,
   메시지 ID가 없으면 검증 가능한 tool-call/실행 기록 locator를 사용하고 host 메시지 ID로 위장하지 않는다.
   수용 사실 또는 참조를 확인할 수 없으면 unknown으로 기록한다. 비밀을 원문 로그에 저장하지 않는다.
8. Receiver는 자신의 비밀 token과 authority 상태를 확인해 해당 handoff만 claim하고 비밀 없는 evidence와
   결과를 보고한다. Sender는 지정 대상 `wait_threads`의 cursor 기반 compact snapshot과 필요시 제한된
   `read_thread`를 사용해 확인한다. 자기 자신에게 wait하지 않으며 보고 메시지 회신을 요구하지 않는다.
9. Receipt의 job/attempt/recipient와 Baton claim/finish/evidence를 대조하고 승인된 읽기 업무의 결과를
   sender agent가 검토한다. 사용자의 직접 전송·결과 확인은 요구하지 않는다.
   `completion_reported`는 기계적 보고 상태이고 `evidence_accepted`는 자동 승인하지 않는다.
   Host final/idle만으로 Gate release, milestone close, 배포 또는 다음 업무 실행을 결정하지 않는다.
10. 불확실한 기록을 reconcile한 뒤 종료한다. Baton stop과 App process stop은 다르다. 자동 kill/archive/
    takeover하지 않는다. Reservation release나 시험 DB 정리는 실제 실행 종료와 drain을 확인하고 별도
    허용 범위에서 진행한다. Token 유실은 operator 검토로 넘기며 새 identity로 우회하지 않는다.

## 중단 조건과 결과 기록

| 관찰 | 조치 |
| --- | --- |
| 직접 승인 없음/거부, 대상/권한/DB/token 불일치 | 전송하지 않고 필요한 확인을 사용자에게 요청 |
| Busy 또는 shift/stop 조건 변경 | 신규 전송·claim 보류. Begin 뒤 확실한 미전송이면 rejected 기록 |
| Timeout/ACK 소실/전송 뒤 record 실패 | Sending 또는 unknown을 보존, 추가 메시지 없이 사실 확인·reconciliation |
| Host accepted지만 미claim/미보고 | 성공 완료로 간주하지 않음. 읽기 경로로 확인, 자동 재전송 없음 |
| 기존 업무가 중단되거나 다른 업무가 시작됨 | 실험 확대 중단, 관찰만 기록. App 업무 강제 중단하지 않음 |
| 늦은 완료 보고 | 기존 claim의 보고/receipt 사실 보존. 만료된 shift의 새 claim은 허용하지 않음 |

실행 후 별도 verification 기록에 날짜, source commit, host/tool 경로, 비밀 없는 대상 참조,
job/attempt/receipt, 결과별 타임라인, receiver token 재사용 성공 여부, read/wait 결과,
Baton evidence 대조와 실패/미확인 범위를 남긴다. 원문 token·다른 프로젝트 turn은 기록하지 않는다.
첫 성공 경로가 통과해도 busy/interrupt race, 다중기기, independent DB fencing,
physical exactly-once 및 승인 양도까지 검증되었다고 주장하지 않는다.

## 이번에 확인한 근거

2026-10-14 현재 노출된 MCP 도구 정의에서 직접 사용자 전송 승인 요구, read_thread 및
wait_threads의 대상/cursor 인터페이스를 재확인했다. 이 확인은 도구 **정의** 확인이며 실제
대상 조회·전송 성공 증거가 아니다. 외부 네트워크 금지로 공개 OpenAI 문서는 검색하지 않았다.
승인 이전에는 실제 App 호출이나 새로운 기능 테스트가 필요하지 않으며 이번 변경은 문서뿐이다.
