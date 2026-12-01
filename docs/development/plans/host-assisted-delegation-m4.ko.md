# M4 Host-assisted 위임 구현 초안

## 상태와 선행 조건

- 상태: Implementing (mock 및 제품 receipt 통합 검증 완료; 실제 host 연동은 미완료)
- 작성일: 2026-10-13
- 단계: BATON-DEV-M4 / D4; mock 및 제품 receipt 세부 계약은 승인·구현되었다.
- 사용자 확정 (2026-10-13): 첫 adapter 방향은 host-assisted + mock-first.
  후속 지시로 [Mock 계약 v1](../decisions/host-assisted-mock-contracts.ko.md)을 권장안으로 확정·구현했다.
  후속 지시로 제품 receipt/opt-in 계약도 확정·구현했다. 실제 App token/turn lifecycle과 대상 전송 승인은 별도다.
- 선행: [Mac host 조사](../decisions/mac-host-authorization-boundary.ko.md),
  [위임 안전 계약](../decisions/delegation-safety-contracts.ko.md),
  [Manager/client 초안](manager-client-architecture.ko.md).
- 첫 범위: 기존 local Codex 작업 간 opt-in 위임. 독립 CLI의 App 내부 도구 호출이나 daemon,
  gateway, 새 task 생성, remote 실행, 자동 shift 연장은 제외한다.

## 권장 구성

```text
App 도구가 제공되는 manager 작업
  |-- Baton CLI: 상태·권한·점유·계약 확인 및 dispatch 준비
  |-- Host adapter: 승인 범위 안에서 기존 local 작업에 최소 ID 전달
  `-- Read/wait + Baton evidence: 완료와 후속 ready 확인

수신 작업: 같은 authority 계약 읽기 -> reservation/token 확인 -> claim -> evidence 보고
```

첫 adapter 방향은 사용자 승인으로 host-assisted를 선택했다. 모델 작업이 이미 제공된 App 도구를 호출하고 Baton은
workflow 검사를 담당한다. Baton이 App tool API나 사용자 승인을 자체 생성하지 않는다.
실제 host callback이 없는 테스트에서는 mock adapter를 사용한다. Mock의 승인·전송 성공은 실제
App 승인 수용이나 전달 성공을 증명하지 않는다.

## Workspace와 시험 데이터 분리

별도 checkout/worktree는 필수 조건이 아니다. 현재 Baton checkout 한 곳의 소스를 사용하면서
테스트 DB와 생성 출력물만 매 실행의 임시 경로에 분리할 수 있다. 여기서 격리는 시험 데이터와
허용된 작업 범위를 운영 상태에서 분리한다는 뜻이며 OS sandbox 보장을 의미하지 않는다.

- Mock: 현재 checkout에서 실행하고 모든 CLI 연산에 임시 authority DB를 명시한다.
  운영 `.baton/` DB, 전역 설치, Git branch/checkout은 시험 과정에서 변경하지 않는다.
- 실제 App 연결: 서로 다른 기존 sender/receiver 작업이 같은 workspace를 사용할 수 있다.
  첫 시험은 소스 read-only, 공통 임시 DB 보고만 허용하고 실제 전송은 직접 승인 범위에서 수행한다.
- 소스 수정이 필요한 후속 시험은 역할별 비중첩 경로와 실행 순서를 먼저 지정한다.
  같은 파일 수정이나 branch 전환이 겹칠 경우에만 별도 workspace/worktree 등 분리 방식을 검토한다.

같은 workspace라는 이유로 같은 role의 책임 agent를 둘 만들지 않으며, 하나의 authority에서
등록된 서로 다른 역할의 작업 경계를 유지한다. 다른 작업을 조회/전송할 정확한 endpoint는 여전히
필요하다. Mock에는 실제 receiver thread를 지정할 필요가 없다.

## 계약과 남은 검증

| 항목 | 권장안 | 남은 결정/한계 |
| --- | --- | --- |
| Opt-in | Schema 20의 job/attempt scope에 sender·receiver·local host를 명시하고 기본 off | 실제 caller의 직접 승인 확인은 host 책임 |
| 승인 근거 | Host 호출자가 직접 사용자 승인 범위를 확인; Baton은 감사용 reference만 보관 | Reference/JSON을 실행 승인을 증명하는 credential로 해석하지 않음 |
| 실행 점유 | 수신자의 reservation과 matching token 필수; role당 하나 | App turn 재개/중단 시 token 보존, logical execution locator와 실제 process의 구분 |
| Endpoint | 실제 thread ID와 local host를 검증하고 title 기반 자동 routing 금지 | Mapping 변경은 drain/stop/release 후에만 허용 |
| Receipt | Schema 20 scopes/receipts/events와 prepare/begin/record/status로 구현 | 실제 host 결과 기록과 unknown reconciliation 시험 필요 |
| 중복 | 같은 handoff attempt와 대상 generation의 active dispatch 하나 | Claim과 transport는 원자적이지 않으므로 send 직전 재확인 및 unknown 결과 reconciliation 필요 |
| 완료 | Baton job/attempt/claim/evidence를 기준으로 host turn과 대조 | Host final/idle만으로 finish/approval을 만들지 않음 |

`handoff_notifications`와 `notification_observations`는 기존 host 결과·복구 기록이다.
제품 schema 20은 별도 durable intent를 추가하고 accepted 결과를 legacy sent와 원자적으로 연결한다.
Receipt로 process-started 또는 evidence acceptance를 추정하지 않는다.
Mock v1은 같은 임시 authority DB의 개발 전용 `mock_*` 테이블로 이 상태 머신을 검증했다.
Mock 자체는 제품 schema나 실제 approval credential을 확정하지 않았다. 후속 제품 계약이 schema 20과
CLI 명령을 확정했으며, approval reference는 여전히 credential이 아니다.

Token은 prompt, receipt payload, message reference 또는 일반 audit에 넣지 않는다.
동일 local agent가 재개하는 신뢰 경로에서 점유값을 유지하는 방식을 결정하고, token이 유실됐으면
자동 takeover나 새로운 agent identity 생성으로 복구하지 않는다.

## 전달·완료 확인 흐름 제안

1. Sender identity/role/notification 권한과 명시적 opt-in 범위를 검사한다.
2. Authority에서 open handoff, attempt, write contract, CR integrity, dependency/Gate, finite shift,
   target identity/endpoint, 현재 workload를 확인한다. Host에서도 대상이 idle인지 읽기 경로로 확인한다.
3. 확정된 receipt 계약으로 dispatch intent를 기록한다. Host 호출 직전 상태를 다시 확인한다.
4. 허용된 sender가 실제 사용자 승인 범위에서 최소 handoff/attempt/authority locator를 전달한다.
   계약은 수신자가 authority에서 읽는다. 비밀, 임의 shell command 또는 권한 변경 지시는 전송하지 않는다.
5. Host accepted, rejected 또는 unknown을 구분한다. 성공으로 기록하려다 shift가 종료되거나 DB 기록에
   실패하면 전달 자체를 없던 일로 보지 않고 reconciliation 대상으로 남긴다.
6. Receiver가 자신의 점유/token과 현재 상태를 재검사한 뒤 claim하고 보고한다. 알림은 claim 권한이 아니다.
7. Manager는 별도 대상 read/wait와 Baton 기록을 대조한다. 필요한 validation/Gate/CR 권한 주체가
   evidence를 수용한 뒤에만 후속 ready를 전달한다. 회신 메시지는 첫 범위에서 요구하지 않는다.

이는 순서 제안이다. 실제 send와 SQL transaction을 하나로 묶을 수 있다고 가정하지 않는다.
여러 sender의 경쟁, 조회 직후 host가 busy로 바뀌는 경우 및 모델 호출 중 사용자 중단은 mock과
실제 지정된 시험에서 분리하여 검증한다.

## Mock-first 검증 항목

- Opt-in off, 승인 없음, 다른 authority/role/agent/host 및 stale endpoint에서 전송하지 않음.
- Busy receiver, blocked dependency/Gate, stop/deadline 및 inactive milestone에서 전송하지 않음.
- 동시 sender와 중복 delivery, intent 기록 직후 crash, host accepted 뒤 기록 실패, ACK 소실에서
  무조건 재전송하지 않고 unknown/reconciliation을 유지함.
- Reservation 없음/다른 token, claim 직후 crash, 재개, 늦은 보고와 operator-confirmed release.
- Host final/idle이지만 미claim/미보고 또는 evidence 부족이면 후속 handoff를 승인하지 않음.
- Receiver의 검수 역할·권한과 다른 실행 결과가 섞이지 않음. Busy queue로 인해 이미 하던 일을
  놓치는 실제 App 동작은 mock으로 증명하지 않음.
- 비밀/token 출력 없음, 기존 DB migration과 v0.6.0 호환/명시적 legacy 재선언 검사.

새 dependency 없이 제품 코드와 focused tests를 구현했다. 실제 시험은 지정된 격리 작업과
직접 사용자 승인 아래에서 진행한다.

## 착수 조건과 현재 상태

Host-assisted + mock 방향과 권장 세부 계약의 mock-first 구현은 사용자 지시로 확정했다.
별도 workspace를 만들지 않고 개발 예제의 coordinator/MockHost, opt-in/receipt/event 상태 머신을 구현했다.
[직접 실행 기록](../verification/host-assisted-mock.ko.md): 집중 20개 및 관련 역할 경계 16개 통과.

후속 사용자 지시로 [제품 receipt 계약](../decisions/product-dispatch-receipts.ko.md)을 확정하고
dev5/schema 20 CLI/DB migration, legacy notify 중복 방지와 capacity pin을 구현·검증했다.
[제품 검증 결과](../verification/product-dispatch-receipts.ko.md): 전체 39종 통과, 제품 receipt 시나리오 16개 포함.
실제 receiver endpoint와 전송 범위는 아직 지정되지 않았다. App token/turn lifecycle과 실제 동작 검증은
후속으로 남는다. 운영 migration·설치 교체, 실제 adapter 전송, scheduler/daemon은 수행하지 않았다.

제품 통합은 2026-10-14 `d650b19`로 커밋했다. [실제 App 시험 체크리스트](mac-app-dispatch-trial.ko.md)에
대상 지정·승인 조건을 정리했다. 후속 사용자 지시로 전송 전 사용자 재확인 gate를 제거했으며,
전송·결과 확인은 [AI 실행 가이드](../guides/mac-app-dispatch-validation.ko.md)에 따른다.
정확한 대상·host 승인 범위는 여전히 필요하고, 이번 문서 정리 단계에서는 전송하지 않는다.
