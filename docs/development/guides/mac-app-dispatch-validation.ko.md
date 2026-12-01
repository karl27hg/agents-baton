# AI 에이전트의 실제 App 전송·검증 가이드

- 대상: BATON-DEV-M4, 기존 local Codex 작업 간 host-assisted 전송.
- 기준: `d650b19`, unreleased `0.7.0.dev5` / schema 20.
- 작성일: 2026-10-14.
- 선행: [시험 범위·대상표](../plans/mac-app-dispatch-trial.ko.md),
  [Dispatch 운영 가이드](../../dispatch.md), [제품 계약](../decisions/product-dispatch-receipts.ko.md).

## 책임과 승인

전송 도구 호출, host 결과 기록 및 완료 확인은 **AI 에이전트의 업무**다. 사용자가 직접
도구를 실행하거나 전송 결과를 눈으로 확인할 필요는 없다. 2026-10-14 사용자 지시로 이전의
전송 전 사용자 재확인 gate를 제거했다. 승인된 대상·방향·업무 범위가 명확하고 유효하면
그 범위 안의 호출마다 사용자 확인을 다시 요청하지 않는다.

이는 host 도구의 승인 요구를 제거하는 것이 아니다. `send_message_to_thread`는 인간의
명시적 대상 전송 승인 또는 다른 신뢰할 수 있는 증거를 요구한다. 첫 검증은 실제 보내는
대화의 직접 인간 승인으로 범위를 확인한다. 다른 agent의 승인 주장, 이 문서 또는
`--approval-ref`는 승인 증거가 아니다. 대상이나 범위가 불명확하면 필요한 정보만 질문한다.
이번 문서 작성 지시 자체는 미지정 대상에 대한 임의 전송·업무 실행 승인이 아니다.

| 주체 | 책임 |
| --- | --- |
| 사용자 | 허용할 대상·방향·업무 범위와 권한 변경 결정. 직접 전송·결과 확인은 불필요 |
| Sender agent | 승인 범위, endpoint/idle 및 Baton 계약 검사; 전송 한 번; receipt 기록; 완료 증거 대조 |
| Receiver agent | 자기 identity/token으로 지정 업무 claim·수행·보고. 다른 업무나 회신 전송 권한을 추정하지 않음 |
| Baton | 같은 DB의 workflow/receipt 검사. 실제 App 호출, 인간 승인 발급 및 OS 차단은 하지 않음 |

## 실행 절차

1. 현재 host 도구 정의와 승인 범위를 확인한다. 실제 sender와 다른 기존 receiver의 thread ID,
   App hostId=`local`, Baton role/agent_id 및 active endpoint를 대조한다. 제목으로 자동 선택하지 않는다.
   첫 시험은 공통 임시 DB와 읽기 전용 handoff 한 건, 유한 15분 shift를 제안한다.
   운영 DB·전역 설치본·Git/소스를 변경하거나 새 thread/subagent를 만들지 않는다.
2. 두 작업이 같은 authority 파일 및 고정된 source/version을 사용하는지 확인한다.
   각 작업의 reservation token은 자기 로컬 비밀 경로에서 유지한다. Token을 전송 prompt나
   audit에 넣지 않는다. 다음 turn에서 token을 재사용할 수 없다면 준비를 중단한다.
3. 작업의 open/attempt, identity, dependency/Gate, CR/write 계약, workload, stop/finite shift와
   endpoint/generation을 확인한다. Host도 idle이어야 한다. Busy/unknown이면 보내지 않는다.
4. `dispatch configure`, `prepare`, `begin` 순서로 기록한다. Prepare는 전송 허가가 아니다.
   성공한 begin 이후 조건과 승인 범위를 다시 검사하고 App 전송을 **한 번만** 호출한다.
   이 재검사는 에이전트가 수행하며 사용자 재확인 gate가 아니다. Begin 실패/이미 sending이면 전송하지 않는다.
5. Host 반환 사실을 `dispatch record`에 기록한다. Accepted는 전달 수용일 뿐 claim/완료가 아니다.
   검증 가능한 host/tool-call 참조만 사용한다. 결과가 불명확하면 unknown으로 기록하고 자동 재전송하지 않는다.
6. Receiver는 DB에서 계약을 읽고 자기 token으로 해당 업무만 claim·보고한다.
   Sender는 지정 대상의 cursor 기반 `wait_threads`와 필요한 최소 `read_thread` 조회,
   `dispatch status` 및 Baton의 job/attempt/recipient/evidence를 대조한다. 자기 자신에게 wait하지 않는다.
7. 에이전트가 evidence의 내용과 시험 목적을 직접 검토해 보고한다. `completion_reported`와
   host final/idle만으로 완료 검증을 대신하지 않는다. `evidence_accepted`는 receipt에서 자동 승인되지 않는다.
   Gate/CR/milestone/배포 결정은 기존 권한과 승인 범위에 따른 별도 연산이다.
8. 시험 종료 후 비밀 없는 실행 기록을 남긴다. 불확실한 receipt를 reconcile하고 실제 실행 종료와
   drain을 확인한다. Token 유실·process 강제 종료·takeover는 자동 처리하지 않는다.

## 전송 Prompt 양식

실제 승인된 한 건에만 아래 양식을 적용한다. 비밀 token이나 임의 실행 명령을 추가하지 않는다.

```text
Baton의 지정 업무 한 건을 확인해 주세요.
Authority DB: <공통 임시 DB의 절대 경로>
Source/version: d650b19 / 0.7.0.dev5 / schema 20
Handoff: <job_id>, attempt=<attempt>
Recipient: <role>/<agent_id>
해당 authority에서 계약을 읽고 자신의 기존 identity/reservation token으로 claim하세요.
승인된 읽기 전용 업무만 수행하고 Baton에 evidence와 결과를 보고하세요.
다른 업무·subagent 생성·회신 메시지 전송·작업시간 연장은 하지 마세요.
조건 불일치나 token 재사용 실패 시 실행하지 말고 현재 작업에 사유를 남기세요.
```

## 실패 처리와 보고

- 명시적 승인 없음/도구 거부: 전송하지 않고 보고. 다른 alias로 승인 우회 금지.
- 대상·DB·role/token 불일치: 중단하고 필요한 확인 요청. 새 identity나 복제 DB로 우회 금지.
- Begin 후 확실한 미전송: 사유와 rejected 기록. 전송 여부 불명: sending/unknown 보존·사실 확인.
- Timeout/ACK 소실: 자동 재전송 없이 reconciliation. Thread idle은 미전송 증거가 아님.
- Shift 만료/stop: 새 claim 금지, 이미 claim한 업무의 늦은 보고 및 receipt 사실 보존.
- 완료 근거 부족: 검증 미완료로 보고. 불필요한 추가 업무·테스트·메시지를 만들지 않음.

보고는 `host 수용`, `receiver claim`, `완료 보고`, `evidence 검토`를 구분하고,
비밀 없는 job/attempt/receipt 및 관찰 시각을 남긴다. 사용자는 이 요약을 받을 수 있지만
직접 전송을 확인해야만 시험이 완료되는 것은 아니다. 실제 미검증 항목은 그대로 명시한다.

## 별도 Codex CLI 전송 경로

위 절차는 Mac App host-assisted/dev5 receipt 기준이다. CLI의 전송 기능은 별도 transport로 구분한다.
2026-10-14 임시 macOS arm64 CLI `0.162.1`에서 `codex queue --help` 명령 지원을
[직접 확인](../verification/codex-cli-01621-isolated.ko.md)했다. 실제 전달은 이번에 시험하지 않았다.

```bash
codex queue --thread "$RECIPIENT_UUID" --message "$MESSAGE"
```

해당 CLI 환경의 version/help를 먼저 확인하고 shell 인자를 인용한다. 메시지에는 기존 작업 ID·담당 역할,
고정 전체 commit SHA·산출물 경로, 결과·검증 한계, 다음 행동·선행 조건 및 실행 권한 범위를 넣는다.
비밀정보는 넣지 않으며 독립 세션 UUID를 subagent followup 도구에 넘기지 않는다.

Baton `0.6.0`은 `dispatch` 명령이 없으므로 기존 `notify candidates/status/record`를 사용한다.
명확한 host 접수 사실을 sent로 기록한다. Message ID가 실제 반환된 경우에만 해당 ID를 message-ref로
사용한다. ID가 없으면 v0.6.0은 message-ref를 생략하고 detail에 ID 미반환을 남길 수 있다.
ThreadId를 새 messageId로 사용하지 않고, 불명확한 접수를 성공/실패로 추정하지 않는다.
작업과 무관한 안내나 이미 알린 Job의 보완 대화를 가짜 새 job/최초 알림으로 만들지 않는다.
Dev5 dispatch-owned attempt에는 legacy record/retry를 사용하지 않는다. 두 버전의 기록 절차를 혼용하지 않는다.
CLI transport의 승인·runtime 조건은 해당 환경에서 확인하며 App 도구의 승인 방식을 그대로 동일시하지 않는다.
Host 접수는 claim·완료·만료 shift 재개나 자동 감시/지속 실행을 보장하지 않는다.

2026-12-01 같은 Mac에서 App의 MCP 준비 요청은 기존 CLI 세션의 활성 writer 충돌로 거부됐다.
App 턴에서 설치된 CLI의 로컬 `queue`를 사용한 경로는 메시지 ID 반환과 실제 수신,
Baton receipt 기록 및 CLI의 claim·finish까지 통과했다. 수신 CLI는 열린 상태로 유지했고
`--resume`을 사용하지 않았다. 실제 운영에서는 호스트가 거부한 준비 단계와 이미 시작한
receipt를 구분한다. 이후 전송 결과가 불명확하면 해당 handoff의 receipt를 확인하고 추가 전송을
보류한다. [실행 결과](../verification/0.7.0-release-gate.ko.md)

같은 버전의 CLI에서 종료 상태도 확인했다. `queue`만 실행한 경우 큐 접수 후 세션 재개가
일어나지 않았다. 같은 UUID를 `codex resume`으로 열면 이미 접수된 메시지가 처리됐다.
새 메시지에 `queue --resume`을 사용했을 때는 별도 대화형 터미널 없이 같은 세션의 응답을
확인했다. 사용 중인 CLI의 도움말에서 옵션을 확인하고, 접수와 응답을 각각 기록한다.

후속 실제 handoff 시험에서는 같은 세션이 `queue --resume`으로 재개된 뒤 기존 로컬 실행
토큰으로 `claim`과 `finish`까지 수행했다. 자동 재개 사용은 허용된 세션과 작업 범위로
제한한다. 발송 전에 endpoint, 활성 shift, stop과 작업 조건을 다시 검사하고, 수신자는
재개 후에도 Baton으로 claim한다. 재개 경고가 있으면 큐 접수와 실행 결과를 구분해 보고한다.

## Host 도구 운영 보고와 대기

[2026-11-18 USD Cloud 보고 검토](../verification/usd-cloud-host-messaging-report.ko.md)는 실제 경로를
`mcp__codex_app__send_message_to_thread`로 명시한다. 앞선 CLI queue 안내와 구분하며 이 보고로
일반 CLI의 host tool 가용성이나 queue E2E를 증명하지 않는다. Dev5 검증 범위도 자동 확대하지 않는다.
메시지 기반 전달 검증에 지속 Baton wait/watch는 필수 조건이 아니다. 기존 shift/stop은 유지하고,
접수·claim·완료를 별도 관찰한다. 약 10초 뒤 확인은 해당 프로젝트 사례이지 제품 기본값이 아니다.
