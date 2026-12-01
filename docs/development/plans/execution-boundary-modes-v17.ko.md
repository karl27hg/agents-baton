# Schema 17 실행 경계 모드 구현 계획

## 문서 상태

- 상태: Implemented
- 기준 버전: Baton `0.7.0.dev1`, schema 16
- 구현 대상: Baton `0.7.0.dev2`, schema 17
- 작성일: 2026-09-22
- 검증 완료일: 2026-09-22
- 구현 참조: local working tree, commit/tag 미생성
- 배포 상태: 사용자 설치 Baton 변경 없음
- 정책 authority: `../decisions/execution-boundary-modes.ko.md`

## 범위

schema 16 milestone/shift 구현에 명시적인 milestone 실행 mode를 추가하고 hybrid mode에서 global
deadline과 milestone close의 선후관계를 transaction 안에서 강제한다. 전용 scheduler, host message
adapter 및 review queue는 이번 범위에 포함하지 않는다.

## 단계 1: Schema와 migration

1. `milestones.execution_mode`을 `milestone|hybrid` 값으로 추가한다.
2. schema 16의 기존 milestone은 `milestone`으로 migration한다. 기존 shift/control 상태는 변경하지 않는다.
3. schema version을 17로 올리고 migration check 및 기존 데이터 보존을 검증한다.

완료 조건:

- schema 16 DB가 row 손실 없이 schema 17로 올라간다.
- 기존 open/completed milestone, handoff link, event 및 shift control이 보존된다.
- 재실행한 migration이 idempotent하다.

## 단계 2: CLI 생성 계약

1. `milestone create --mode milestone`을 기본값으로 제공한다.
2. `--mode milestone`에서는 `--duration`을 거부한다.
3. `--mode hybrid`에서는 양수 duration을 요구한다.
4. hybrid create는 milestone 생성과 global shift start를 같은 transaction에 기록한다.
5. 이미 active global shift가 있으면 암묵적으로 덮어쓰지 않고 생성 요청을 거부한다.

완료 조건:

- time-only 기존 `shift start` 흐름이 바뀌지 않는다.
- milestone-only create는 hard deadline을 만들지 않는다.
- hybrid create 실패 시 milestone과 shift 어느 쪽에도 부분 row가 남지 않는다.

## 단계 3: 실행 및 종료 강제

1. milestone-only handoff는 기존처럼 유한한 global 또는 target-role shift에서만 claim한다.
2. hybrid handoff는 반드시 active global shift가 있어야 claim 및 성공 notification 대상이 된다.
3. hybrid close는 `BEGIN IMMEDIATE` 이후 global shift를 만료 처리하고 active 여부를 확인한다.
4. deadline 또는 explicit global stop이 먼저면 일반 close를 거부하고 milestone을 `open`으로 보존한다.
5. close가 먼저면 milestone completion과 global stop을 같은 transaction에 commit한다.
6. deadline 이후 이미 claim된 handoff의 `finish`/`fail` 보고 호환성은 유지한다.

완료 조건:

- 조기 milestone close는 남은 global 시간을 즉시 종료한다.
- deadline-first 시 새 claim과 close가 모두 거부된다.
- deadline 이후 완료 보고가 milestone을 자동 완료하지 않는다.
- milestone-only shift expiry는 pause로 동작하고 승인된 shift 재시작 후 계속할 수 있다.

## 단계 4: Agent와 Planner 계약

1. Planner guide에 세 mode의 선택 기준과 hybrid의 global deadline 요구를 기록한다.
2. `READY_FOR_PLANNER_CLOSE`는 자동 완료가 아니며 즉시 검토 신호임을 유지한다.
3. deadline-first에서는 milestone을 open으로 두고 명시적 연장/재시작 전까지 대기하도록 기록한다.
4. worker guide에 late completion report 이후 다시 wait하지 않는 규칙을 유지한다.
5. canonical guide와 package bundled guide를 byte-identical하게 동기화한다.

## 단계 5: 검증과 문서 gap review

최소 검증 시나리오:

1. time-only deadline 만료가 기존처럼 새 claim을 막는다.
2. milestone-only는 shift 없이 claim되지 않고, shift expiry 후에도 milestone이 open이다.
3. hybrid milestone을 deadline 전에 close하면 global stop과 함께 completed가 된다.
4. hybrid deadline이 먼저면 close가 실패하고 milestone이 open이다.
5. deadline 이후 기존 claimant의 완료 보고는 저장된다.
6. concurrent close에서 한 요청만 성공한다.
7. schema 16 migration이 기존 milestone과 controls를 보존한다.
8. CLI help, README, schema, upgrade guide, changelog와 구현이 일치한다.
9. development index가 decision, 기반 plan, schema 17 plan을 올바른 순서로 연결한다.

완료 후 이 문서를 `Implemented`로 바꾸고 실제 version/schema, 테스트 결과 및 남은 미결정 항목을
다시 확인한다. Release/tag/설치 여부는 별도 사용자 승인 범위다.

## 구현 결과

- Baton source version을 `0.7.0.dev2`, latest schema를 17로 올렸다.
- Migration 17은 `milestones.execution_mode`을 추가하고 schema-16 row를 `milestone`으로 보존한다.
- `milestone create`에 `--mode milestone|hybrid`와 hybrid 전용 `--duration`을 추가했다.
- Hybrid create는 milestone과 global shift를 한 transaction에서 시작하며 기존 active global shift를
  암묵적으로 덮어쓰지 않는다.
- `next`, `watch`, `claim`, notification 후보/기록과 milestone close가 실행 mode에 맞는 shift 경계를
  사용한다.
- Hybrid deadline이 먼저면 `hybrid_global_shift_inactive` blocker로 close를 막고 milestone을 open으로
  유지한다. 명시적인 global shift 연장 또는 재시작 후 다시 판단할 수 있다.
- Milestone-only는 project hard deadline 없이 기존 유한 shift lease를 사용하며 control-plane close는
  운영 shift 만료 후에도 가능하다.
- README, 한국어 README, schema, upgrade, bootstrap, worker/planner/project guide, CLI help 및 changelog를
  구현과 동기화했다.

## 검증 결과

- `tests/*.sh` 34개 source test를 실행했고 모두 통과했다. `milestone-shift.sh`는 세 mode, deadline-first,
  early-close, late completion report, explicit extension 및 schema 16 migration 보존을 검증한다.
- 별도 임시 `PIPX_HOME`에서 `pipx-install.sh`를 실행해 wheel 설치, synthetic update, uninstall과 project
  DB 보존을 통과했다. 사용자 전역 Baton executable은 변경하지 않았다.
- Python compile, canonical/bundled guide byte equality와 `git diff --check`를 통과했다.
- 문서 gap review에서 개발 decision/plan index, CLI help, README, schema, upgrade guide 및 bundled guide의
  version/mode 설명을 다시 대조했다.

## 남은 미결정 항목

정책 decision record의 여섯 항목은 그대로 미결정이다. 특히 전용 planner review queue, host capability
adapter, Codex CLI scheduler/wakeup, `review_pending` claim 차단 범위, shift actor permission migration 및
deadline 후 사후 close override는 이번 schema 17에 포함하지 않았다.
