# 실행 경계 모드 결정 기록

## 문서 상태

- 상태: Accepted
- 결정일: 2026-09-22
- 적용 대상: Baton `0.7.0.dev2`, schema 17
- 선행 결정: `../plans/milestone-and-shift-execution-policy.ko.md`

## 목적

프로젝트가 시간을 기준으로 실행되는 경우, milestone을 기준으로 실행되는 경우, 두 조건을
함께 사용하는 경우의 종료 의미를 고정한다. 프로젝트 종료 조건과 agent가 장시간 무제한으로
실행되지 않도록 제한하는 운영 shift를 구분한다.

## 결정 사항

### 1. Time-only

- 활성 milestone 없이 global 또는 role shift를 실행 경계로 사용한다.
- shift 만료 또는 명시적 stop 이후에는 새 claim, wait, watch 및 notification delivery를 중지한다.
- 이미 claim된 작업의 완료 보고는 허용하지만 후속 작업을 시작하지 않는다.
- 모든 계획 활동이 일찍 끝났다는 자동 판정은 하지 않는다. 권한 있는 운영자가 명시적으로 shift를
  종료할 수 있다.

### 2. Milestone-only

- milestone 승인 완료가 프로젝트 완료 조건이며 프로젝트 hard deadline은 없다.
- 무제한 agent 실행은 허용하지 않는다. 모든 milestone 작업은 유한한 global 또는 role shift 안에서만
  새로 claim할 수 있다.
- 운영 shift 만료는 milestone 실패나 완료가 아니라 pause다. milestone은 `open`으로 유지한다.
- 승인된 연장 또는 재시작 후 같은 milestone을 계속할 수 있다.
- milestone이 승인 완료되면 남은 운영 shift 시간과 관계없이 global stop을 기록한다.

### 3. Hybrid

- milestone 승인 완료와 global shift deadline을 함께 사용한다.
- 실행 경계는 `min(approved milestone close, global shift deadline, explicit stop)`이다.
- milestone close가 먼저 commit되면 milestone을 `completed`로 기록하고 global shift를 종료한다.
- global deadline이 먼저 도달하면 새 실행을 중지하고 milestone은 `open`으로 유지한다.
- deadline 이후 이미 claim된 작업의 완료 보고는 저장하지만 milestone을 자동 완료하거나 작업을
  자동 재개하지 않는다.
- deadline 이후 일반 milestone close는 허용하지 않는다. 명시적으로 global shift를 연장하거나
  재시작한 후 다시 판단한다.

### 4. 공통 종료 규칙

- queue empty는 milestone complete와 동치가 아니다.
- 기계적 readiness는 Planner/SM의 판단을 요청할 뿐 자동 close하지 않는다.
- milestone close에는 권한, evidence, 모든 required handoff 완료, Gate/CR/failure blocker 해소가 필요하다.
- close와 global stop은 하나의 `BEGIN IMMEDIATE` transaction에서 처리한다.
- 동시에 close와 deadline 검사가 경쟁하면 같은 transaction에서 먼저 유효하게 commit된 경계가 이긴다.
- 사용자 검수, 제품 승인 및 release 승인은 planned-activity milestone 완료와 별개다.

### 5. 전달 원칙

- Baton DB의 workflow 상태가 원본이다. host 메시지는 wake-up 힌트이며 claim이나 권한을 부여하지 않는다.
- 메시지를 보낼 수 없으면 Planner/SM은 Baton의 polling 경로로 상태를 확인한다.
- Planner가 readiness를 확인하면 남은 시간을 채우기 위한 임의 작업을 만들지 않고 즉시 close 여부를
  판단한다.

## 구현에서 확정한 CLI 호환 방식

- 기존 time-only 사용법인 `shift start`를 유지한다.
- `milestone create`의 기본 mode는 기존 호출과 호환되는 `milestone`이다.
- `milestone create --mode hybrid --duration <duration>`은 milestone과 유한한 global shift를 같은
  transaction에서 시작한다.
- hybrid milestone의 deadline 연장과 재시작은 기존 `shift extend --all` 또는 `shift start --all`을
  사용한다.
- milestone-only도 작업 claim을 위해 별도의 유한 shift가 필요하다.

## 미결정 및 후속 결정 사항

다음 항목은 schema 17 실행 경계 구현을 막지 않으며 이번 구현 범위에서 제외한다.

1. Planner readiness와 종료 10분 전 검토를 위한 전용 `review_request` queue의 schema 및 우선순위.
2. Codex App push, Codex CLI `exec resume`, 외부 scheduler를 연결하는 host capability/adapter 계약.
3. scheduler를 Baton daemon으로 제공할지 cron/systemd/CI integration으로만 제공할지 여부.
4. `review_pending` 동안 milestone 외 작업까지 project-wide로 막을지 여부.
5. 기존 shift 명령에 actor role과 `shift.manage` 권한을 강제하면서 이전 CLI 호출을 호환하는 방법.
6. deadline 이후 shift를 재개하지 않고 milestone만 사후 확정하는 별도 override가 필요한지 여부.

이 항목들은 별도 decision record에서 승인하기 전까지 구현하지 않는다. 현재는 명시적인 planning
handoff, `watch`, 기존 opt-in notification과 수동 shift 연장을 사용한다.

## 변경 조건

이 결정을 변경하려면 세 mode의 상태표, migration 영향, deadline/close 경쟁 조건, 기존 프로젝트
호환성을 함께 검토하는 새 decision record가 필요하다.
