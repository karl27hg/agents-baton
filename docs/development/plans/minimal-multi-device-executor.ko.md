# 최소 다중기기 실행기 연동 설계안

## 상태

- 상태: Draft (단일 책임 agent 정책과 로컬 강제 부분은 후속 문서로 대체)
- 작성일: 2026-10-05
- 구현/배포 미승인; 제안 field/API는 현재 Baton 명령이나 schema가 아니다.
- 선행: `../decisions/multi-device-execution-review.ko.md`
- 기존 execution-boundary-modes 결정의 host adapter/scheduler 등 보류 항목을 확정하거나 덮어쓰지 않는다.

## 목표와 최소 구성

등록된 작업이 검증 완료되면 준비된 후속 handoff를 해당 기기의 역할별 Codex CLI에 전달한다. local Baton을 유지하고 실행 대기 비용을 기기별 가벼운 실행기로 제한한다. 최소 및 제품 정책은 role당 책임 agent 하나다. 기존 복수 agent 허용은 후속 승인으로 대체되며 workstream은 한 agent의 domain label로만 유지한다.

1. 프로젝트마다 authoritative Baton DB를 가진 owner device 하나를 명시한다. 프로젝트별 기존 local DB를 유지하며 모든 프로젝트를 중앙 DB로 통합하지 않는다.
2. 각 기기에 lightweight executor 하나를 두고 지정된 project/role/agent만 담당하게 한다. executor는 모델이 아니며 대기 중 Codex 호출을 반복하지 않는다.
3. 로컬 executor는 로컬 authority에 접근한다. 다른 기기는 인증된 제한적 gateway를 통해 owner DB의 workflow 연산을 요청한다. gateway는 새 설계 대상이며 지금 존재하지 않는다.
4. 원격 relay는 선택적 wake-up 전달에만 사용한다. 원격 기기의 authority 접근 경로가 확보되지 않으면 원격 실행을 보류한다. relay 없이 직접 연결할 수 있는 배치도 가능하다.
5. SQLite 파일을 네트워크 공유하거나 DB 복제본끼리 병합하지 않는다. 권위가 다른 프로젝트 DB 간 이동은 자동화하지 않는다.

## 매핑과 소유권

제안 설정: project_id, authority_device_id, role_id, agent_id, permitted_workstreams, executor_device_id, endpoint/session locator, allowed workspace, allowed revision, generation. 비밀값은 설정 문서/메시지/Baton audit에 저장하지 않는다.

authority가 원자적으로 실행 소유 lease를 발급하고 generation을 증가시킨다. 최소 배치 정책은 (project_id, role_id)의 active executor slot 하나를 요구하며 agent_id를 명시한다. slot key는 (project_id, role_id)이며 복수 agent 모드로 자동 확장하지 않는다. 한 agent의 handoff/CR capacity guard와 실제 claim 검사는 별도로 유지한다.

heartbeat 만료는 소유권 상실 후보일 뿐, 이전 CLI가 종료됐다는 증거가 아니다. 재배정 전 old process 종료/격리 또는 접근 차단을 확인한다. generation 검사는 gateway 쓰기에는 적용할 수 있지만 source 파일 쓰기를 막지는 못하므로 기기별 격리 workspace와 shared integration 단일 소유가 필요하다. partition 때 이전 프로세스의 안전한 종료를 증명하지 못하면 자동 takeover를 하지 않는다.

## 완료 검증과 다음 지시

1. executor가 알림 또는 bounded polling으로 후보 ID를 받는다.
2. authority에서 현재 handoff, attempt, role/workstream, Gate/dependency, shift, generation을 다시 확인한다. 알림은 claim 권한이 아니다.
3. 허용된 CLI capability와 workspace를 확인하고 작업 소유권을 확보한다. 실행 전후 crash를 복구할 실행 receipt를 남긴다. 현재 Baton에 receipt/lease schema가 있다고 가정하지 않는다.
4. CLI에는 저장된 objective, inputs, exit criteria, handoff/attempt ID와 보고 규칙을 전달한다. 임의 작업 생성이나 자동 shift 연장은 하지 않는다.
5. CLI 종료 코드는 transport/process 결과로 기록한다. 완료 evidence에는 기준 revision, 실제 artifact/commit reference, 요구 검사와 결과, 남은 blocker를 포함한다. 비밀과 원문 오류 dump는 전달하지 않는다.
6. 권한 있는 검증 역할이 등록된 exit criteria 및 evidence를 검토한다. 독립 검증이 필요한 workflow는 worker → validation handoff → successor로 모델링하여 worker finish만으로 후속 구현이 열리지 않게 한다. 불충분한 evidence는 승인하지 않는다.
7. 승인 완료 후 authority에서 ready 상태를 재확인하고 successor ID를 전달한다. Gate release/CR 결정/milestone close는 각 권한 있는 주체가 수행한다. 제품 인수·release 승인은 별개다.

## 전송 계약

제안 envelope: protocol_version, project_id, event_id, handoff_id, attempt, target_role, target_agent, target_device, generation, expires_at, correlation_id. 메시지에는 최소 ID만 담고 본문 계약은 authority에서 읽는다.

at-least-once 전달을 전제로 수신자가 (project_id, handoff_id, attempt, generation) 기준 중복을 제거한다. 전송 accepted, receiver received, claim committed, process started, completion reported, evidence accepted를 구분한다. ACK 소실은 재전송 대상일 수 있지만 실행 재시작의 근거가 아니다. 중복 이벤트에는 기존 receipt를 반환한다. expiry/shift 종료/세대 불일치는 거부하고 audit에 이유만 남긴다. 기존 notify record의 host_accepted를 실행 성공으로 재해석하지 않는다.

## 재시작·resume·기기 이동

| 상황 | 복구 |
| --- | --- |
| executor 재시작 | authority claim/receipt와 로컬 process를 대조; 신규 실행 전에 기존 실행 여부 확인 |
| CLI 정상 종료 후 후속 작업 | capability가 검증된 경우 동일 session resume 가능; 불가능하면 명시적 새 session과 저장된 계약 사용 |
| CLI 비정상 종료 | 자동 finish 금지; 실제 결과/evidence 확인 후 fail 또는 승인된 retry |
| 기기 연결 단절 | 새 claim/전달 중지; 기존 실행은 협력적 stop 경계를 적용하고 partition 시 takeover 금지 |
| 기기 이동 | 기존 실행 중지/격리 확인 → endpoint 교체 및 generation 증가 → 새 기기 workspace/revision 검증 → 같은 agent 책임 재개 |
| 보고 전 crash | artifact 및 process 결과를 복구하고 같은 attempt에 보고; 확인 불가이면 운영 검토 요청 |
| authority 장애 | 모든 신규 작업 중지; DB 복구 후 state/receipt 일치 확인; relay를 authority로 승격하지 않음 |

Codex CLI resume/입력/출력/승인/종료 방식은 설치 버전의 capability를 별도 확인해야 한다. 지금은 특정 CLI command나 실행 중 세션 입력이 가능하다고 확정하지 않는다.

## 대기와 부하

기기별 executor 하나가 poll/backoff/jitter 또는 wake-up을 담당한다. 대기할 때 CLI/모델 호출을 새로 만들지 않는다. 기존 wait/watch를 이용한다면 lease DB 쓰기를 수반하고 여러 장기 waiter의 메모리가 늘어나는 점을 측정한다. 기존 benchmark는 Baton v0.5.0 Python waiter만 측정했으며 Codex CLI와 gateway/relay 비용은 미측정이다.

초기 단계에서는 중앙 scheduler와 모델 기반 dispatcher를 두지 않는다. poll interval, 동시 역할 수, CLI process 종료/보존 선택은 목표 latency, CPU/RSS, DB lock, network 요청량, 재개 신뢰도 측정 후 정한다. process 종료와 대화 session 보존은 별도 capability다.

## 구현 전 결정 및 검증 단계

1. role당 단일 책임 agent 제품 정책은 승인됐다. 별도 역할 분할과 실제 workspace 격리 정책을 검토한다.
2. authority device, 직접 연결/gateway 경로, 인증·권한과 허용 workspace, partition stop/takeover 정책을 결정한다.
3. CLI capability 조사와 evidence 검증 역할, receipt/lease 저장 위치 및 migration 필요성을 결정한다.
4. 임시 isolated 프로젝트에서 단일 기기 실행기 시험 후 두 기기 시험을 한다. 실제 세션에는 시험하지 않는다.
5. 중복 전달, ACK 소실, stale generation, claim 직후 crash, 실행 직후 crash, late report, partition, authority 복구, shift 종료를 검증한다.
6. no duplicate execution, no unauthorized claim, no next job before required validation, audit preservation을 통과하고 idle resource 측정 결과를 확보한 뒤 구현/배포 승인을 요청한다.

이번 문서 작성은 이 단계의 구현·시험을 승인하거나 수행한 것이 아니다.

## 로컬 구현 경계 업데이트

`../decisions/single-agent-role-boundaries.ko.md`와 `single-agent-role-boundaries-v18.ko.md`가 role/identity 및 로컬 점유/선언 경로 강제의 현재 authority다. schema 18 슬롯은 만료/heartbeat 없는 명시적 점유이며 자동 takeover를 하지 않는다. gateway, executor, CLI capability, 실제 파일 접근 격리와 evidence 자동 검증은 여전히 미구현이다.
