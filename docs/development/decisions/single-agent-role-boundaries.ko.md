# 프로젝트별 단일 책임 agent와 역할 경계 결정

## 상태와 승인

- 상태: Accepted
- 결정일: 2026-10-05
- 대상: 로컬 unreleased `0.7.0.dev3`, schema 18
- 대체: `multi-device-execution-review.ko.md`의 기존 복수 agent 계약 보존 결정
- 사용자 근거: 경계 중첩 방지를 위해 role 1 = agent 1을 원하며, role별 단일 책임 agent와 작업 범위·수정 권한 명시 방향 및 로컬 구현을 승인했다.
- 제외: 원격 relay/gateway 전체 구현, 운영 DB migration/정리, credential/security 변경, 사용자 세션 제어, commit/push

## 결정

1. 한 프로젝트의 bound role 하나에는 책임 agent identity 하나만 연결한다. 같은 agent identity도 그 프로젝트에서 다른 role을 맡지 않는다. 비활성 role이나 아직 바인딩하지 않은 role을 억지로 활성화하지 않는다.
2. role은 권한과 작업 책임의 경계다. 병렬 처리가 필요하면 domain별로 별도 role과 서로 겹치지 않는 수정 경로를 정의한다. 같은 role에 두 번째 agent를 추가해 병렬화하지 않는다.
3. 기존 workstream schema/이력은 보존하지만, 앞으로는 같은 책임 agent가 처리하는 domain label/eligibility다. 여러 agent 사이 분배 기능이 아니다.
4. 실제 변경은 명시적 handoff로 전달한다. objective/inputs/exit criteria와 별도로 수정 경로를 선언하고 role 경로 안에 있는지 등록/claim 시 검사한다. 공통 integration 파일에는 하나의 role만 쓰기 범위를 부여한다. 다른 role의 변경이 필요하면 소유 role로 handoff한다.
5. 경로는 project-relative literal prefix다. 부모/자식 prefix를 포함한 role 간 중첩을 거부하고 traversal/glob/absolute/control 경로 선언도 거부한다. Empty paths는 read-only 선언이다. scope text는 작업 설명이며 코드 내용이나 읽기 권한을 기계적으로 판정하지 않는다.
6. 같은 authority DB 안에서 role별 실행 reservation 하나만 활성화한다. device/session/process 정보와 token/generation을 보관하고 execution 관련 전이에 matching token을 요구한다. 종료/인계는 drain 및 이전 process 중지에 대한 operator evidence가 필요하며 자동 만료/takeover를 하지 않는다.
7. agent identity는 책임/claim 주체다. session은 대화 문맥, process는 특정 OS 실행 instance, device는 실행 기기다. restart/resume/기기 이동은 같은 agent를 재개하는 것이며 두 번째 책임 agent를 만드는 일이 아니다.
8. endpoint는 메시지 주소다. 하나의 active endpoint 제약만으로 실제 중복 실행이 방지되는 것으로 취급하지 않는다. endpoint 교체와 process reservation을 분리한다.

## 구현된 강제와 한계

| 대상 | 구현된 강제 | 구현되지 않은 보장 |
| --- | --- | --- |
| role ↔ agent | PK/UNIQUE 및 transaction 내 identity 검사; session/workstream/claim/CR decision에서 다른 identity 거부 | direct DB 접근의 인증 또는 OS 사용자 권한 |
| 수정 범위 | role 경로 중첩 거부, register/cr create-handoff 선언 저장, claim 재검사 | shell/source 쓰기 차단, symlink/alias 실경로 격리, 내용 기반 scope 판정 |
| 실행 점유 | 같은 DB의 role slot 단일 acquire, active token 검사, stale token 거부, 명시적 release와 generation | 실제 프로세스 liveness 검사, kill, 분리 DB의 조정, CLI 자동 실행 |
| 완료 | 기존 evidence/Gate/CR/명시적 승인 workflow 유지 | CLI exit code만으로 품질 자동 승인 |

reservation 없이 수동 local workflow를 사용하는 기존 경로는 유지한다. 이미 slot이 활성화돼 있으면 token 없는 execution 관련 전이는 거부한다. 따라서 협력적 executor protocol의 중복 점유를 막지만 임의의 모든 CLI process를 통제하는 hard isolation은 아니다. process/session/device 값 및 stopped evidence는 caller/operator 선언이고 token은 인증 credential이 아니다. 실제 기기별 executor가 authority, reservation, workspace isolation을 모두 지키는 별도 구현이 필요하다.

## 최초 바인딩과 운영 변경

명시적 `role boundary-set`을 권장한다. 바인딩하지 않은 role은 첫 성공한 session/workstream 등록 또는 작업 claim/CR 검토에서 identity를 고정한다. 자동 바인딩은 쓰기 권한을 추가하지 않는다. role-only 호출은 identity flag/file가 없을 때 bound owner를 기본값으로 사용하며, 명시적으로 다른 identity를 제출하면 거부한다.

`boundary-set`은 다른 agent로 책임을 자동 교체하지 않는다. active handoff/review/reservation이 있으면 scope 변경도 거부한다. 원치 않는 최초 바인딩, identity rename/transfer, scope 분할에 대한 별도 운영 도구는 이번 구현에 없다. 기존 데이터를 직접 수정하라는 절차를 제공하지 않으며 승인된 후속 migration/인계 설계가 필요하다.

## 기존 데이터 호환성

append-only migration 18을 추가한다. workstream registration, active endpoint, active handoff 및 submitted review claimant에서 role별 identity를 확인한다. 한 role에 복수 identity 또는 한 identity의 복수 role이면 전체 migration을 transactionally 거부하고 충돌 role/agent를 출력한다. 자동 삭제/병합/소유권 재배정하지 않는다.

충돌이 없으면 유일한 live/routing identity를 보존하여 boundary에 옮기되 write paths는 빈 값으로 시작한다. inactive historical endpoint와 완료 이력은 수정하지 않는다. 과거 handoff는 새로운 쓰기 권한을 추론하지 않으므로 수정 작업 재개 전에 operator가 계약을 검토해야 한다. scope 변경 때문에 기존 open handoff 선언이 맞지 않게 되면 claim이 거부된다.

운영 DB에는 실행하지 않았다. migration 실패 시 이전 호환 CLI와 프로젝트 담당자가 기록을 검토하고, 승인된 데이터 전환 계획을 먼저 마련해야 한다. dev3/schema 18은 stable v0.6.0에서 열 수 없으며 downgrade를 지원하지 않는다.

## 유지/수정/보류 결론

- 유지: local authoritative Baton, handoff/claim/Gate/CR/audit, milestone readiness와 명시적 close, finite shift 및 late report.
- 수정 완료: 기존 복수 agent 및 multi-role 운영 계약, 역할 책임 mapping, 선언 쓰기 범위, cooperative execution reservation.
- 후속 검토: global milestone stop 범위, cancelled required handoff/범위 축소, shift actor 권한, 검증 evidence acceptance 및 실제 executor 계약.
- 보류: 중앙 daemon, remote relay/gateway 배포, review queue, 자동 shift 연장, 실제 filesystem sandbox. 이번 승인으로 무관한 새 시스템을 만들지 않는다.

구현·검증 참조: `../plans/single-agent-role-boundaries-v18.ko.md`.

2026-10-07 후속: [위임 안전 계약](delegation-safety-contracts.ko.md)이 CR 본문 전용 권한,
과거 미선언 작업의 재선언, author/reviewer identity 검사, active reservation 중 endpoint 종료 거부와
upgrade rehearsal 정책을 추가한다. Schema 18 구현 기록은 당시의 범위이며 현재 dev4/schema 19
보완 결과는 [위임 계획](../plans/delegation-milestones.ko.md)을 따른다.
