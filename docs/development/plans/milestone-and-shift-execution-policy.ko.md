# Milestone과 Shift 결합 실행 정책 계획

## 문서 상태

- 상태: Implemented
- 대상 기준 버전: Baton `0.6.0`, schema 15
- 작성일: 2026-09-15
- 구현 대상: Baton `0.7.0.dev1`, schema 16
- 검증 완료일: 2026-09-16
- 구현 참조: local working tree, commit/tag 미생성
- 배포 상태: 사용자 설치 Baton `0.6.0` 유지

이 문서는 stable 이후 기능 추가를 구현하기 전에 정책, 데이터 모델, CLI, migration, agent 행동 규칙과
검증 범위를 확정하고, 구현 결과를 같은 기준으로 추적하기 위한 개발 문서다. 사용자용 현재 동작은
README와 설치된 guide를 따른다.

## 결정 요약

시간 방식과 milestone 방식을 상호 배타적인 실행 모드로 만들지 않는다.

- 모든 작업 실행에는 유한한 shift를 적용한다.
- milestone은 선택적인 작업 범위 및 조기 종료 조건이다.
- milestone이 없는 프로젝트는 shift 만료를 실행 경계로 사용한다.
- milestone이 있는 프로젝트는 milestone 승인 완료와 shift 만료 중 먼저 발생한 사건을 실행 경계로 사용한다.
- milestone-only 무기한 실행과 자동 shift 연장은 허용하지 않는다.

핵심 식은 다음과 같다.

```text
execution boundary = min(approved milestone closure, shift deadline, explicit stop)
```

## 해결하려는 문제

현재 Baton에는 milestone 엔터티와 milestone 완료 판정이 없다. queue가 비어도 활성 shift 동안 agent는
`wait` 또는 `watch`로 복귀해야 한다. 이 원칙은 동적 작업 등록에는 적합하지만 프로젝트 단계가 실제로
끝났을 때 다음 문제가 생길 수 있다.

1. agent가 빈 queue를 milestone 완료로 오인하고 너무 일찍 종료할 수 있다.
2. 반대로 남은 shift 시간을 채우기 위해 등록되지 않은 테스트, 검수, 정리 또는 개선을 수행할 수 있다.
3. milestone 완료를 기다리는 방식만 사용하면 agent가 장시간 또는 24시간 이상 계속 순환할 수 있다.
4. 최종 승인 주체와 작업 종료 시점이 감사 기록으로 남지 않는다.

## 목표

- queue가 비어 있는 상태와 milestone 완료를 구분한다.
- agent가 claim한 handoff 밖의 테스트나 개선을 자의적으로 수행하지 못하도록 정책을 명확히 한다.
- milestone 작업에도 반드시 유한한 shift 제한을 적용한다.
- shift 만료 시 작업을 실패시키지 않고 안전하게 일시 정지한다.
- 승인된 milestone 완료 시 남은 shift 시간이 있어도 작업 수신을 종료할 수 있게 한다.
- 기존 handoff, CR, Gate, notification 및 shift 기록을 손실 없이 유지한다.
- milestone 종료와 shift 종료의 결정 주체 및 근거를 감사 가능하게 남긴다.

## 비목표

- Baton이 source code나 테스트 결과를 해석해 milestone 성공을 자동 판정하지 않는다.
- queue가 비었다는 사실만으로 milestone을 자동 완료하지 않는다.
- shift를 자동 연장하지 않는다.
- 진행되지 않은 임의의 테스트나 품질 개선을 자동 생성하지 않는다.
- 기존 `finished`, `failed`, `cancelled` lifecycle 의미를 변경하지 않는다.
- 설치된 Baton이 모든 프로젝트의 milestone이나 shift를 전역 탐색하지 않는다.

## 실행 프로필

### 1. Time-boxed 실행

활성 milestone을 사용하지 않는 프로젝트에 적용한다.

- role 또는 global shift를 시작한다.
- 기본 시작 시간은 현재와 같이 `4h`다.
- 필요한 경우 사용자 또는 승인된 SM/Planner가 명시적으로 `1h`씩 연장한다.
- shift 만료 또는 명시적 stop 시 새 claim, wait, watch 및 notification delivery를 중지한다.
- 이미 claim된 작업의 안전한 완료 보고는 현재 호환 정책에 따라 허용한다.

### 2. Milestone-bound 실행

명시적인 단계 완료가 필요한 프로젝트에 적용한다.

- milestone을 등록하더라도 반드시 유한한 global 또는 role shift를 시작한다.
- milestone에 포함된 handoff는 명시적으로 연결한다.
- 모든 필수 결과가 준비되면 Planner/SM의 최종 인수 handoff 또는 close 절차에서 완료를 승인한다.
- 승인 완료 시 남은 shift 시간과 관계없이 연결된 실행 scope를 종료한다.
- shift가 먼저 만료되면 milestone은 열린 상태로 유지하고 실행만 일시 정지한다.
- 재개 또는 연장은 사용자 또는 승인된 SM/Planner의 명시적 행위가 있어야 한다.

## 공통 불변 조건

1. 활성 shift가 없으면 milestone 작업을 새로 claim하지 않는다.
2. milestone 등록은 shift deadline을 만들거나 연장하지 않는다.
3. queue empty는 milestone complete와 동치가 아니다.
4. milestone 완료는 권한 있는 role의 명시적 승인과 evidence가 필요하다.
5. agent는 claim한 handoff의 objective와 exit criteria에 포함된 테스트만 수행한다.
6. 추가 테스트, 검수, cleanup 또는 개선은 새 handoff 등록 없이는 수행하지 않는다.
7. shift 만료는 failure, cancellation 또는 milestone rejection으로 기록하지 않는다.
8. shift는 자동 연장하지 않는다.
9. milestone 완료 후에는 명시적으로 재개되기 전까지 새 작업을 등록, claim 또는 실행하지 않는다.
10. 이미 claim된 작업의 늦은 완료 보고는 보존하되, 그것이 종료된 milestone을 자동 재개하지 않는다.

## 상태별 동작

| 조건 | Milestone 상태 | Shift 상태 | Agent 동작 |
| --- | --- | --- | --- |
| 작업이 남아 있고 deadline 전 | open | active | claim 후 등록된 범위만 수행 |
| queue가 일시적으로 비어 있음 | open | active | 추가 일을 만들지 않고 `wait`/`watch` |
| deadline 도달 | open | stopped/expired | 새 작업을 받지 않고 승인된 재개를 기다림 |
| 이미 claim된 작업이 deadline 후 완료 | open | stopped/expired | 완료 보고만 허용하고 다시 대기하지 않음 |
| 필수 작업 완료, 계획 검토 전 | closing 후보 | active | Planner/SM이 등록된 계획 활동 완료 여부를 판단 |
| 계획 활동 완료 승인 | completed | stopped | 모든 일반 agent 실행 종료, 사용자 검수는 별도 |
| 사용자 명시 stop | 변경 없음 | stopped | milestone 상태를 추측하지 않고 실행만 종료 |

## Milestone 완료 판정 원칙

자동 판정은 완료 가능성에 대한 read-only 진단까지만 제공한다. 최종 완료는 명시적인 승인 명령으로
수행한다.

완료 전 진단은 최소한 다음을 확인해야 한다.

- milestone에 연결된 필수 handoff에 `open`, `blocked`, `in_progress`, `cancel_requested`, `failed`가 없는가.
- finished validation 결과 중 해결되지 않은 blocking outcome이 없는가.
- milestone 작업이 기다리는 Gate가 모두 적절히 release 또는 terminal 처리됐는가.
- 연결된 failure CR 또는 outcome CR에 미결정 상태가 남아 있지 않은가.
- 최종 인수 handoff가 요구하는 evidence와 commit reference가 준비됐는가.
- 별도 workstream에서 누락된 필수 handoff가 없는지 Planner가 확인했는가.

Baton은 위 조건을 통과하면 `READY_FOR_PLANNER_CLOSE`를 출력하지만 제품 품질을 자동 승인하지 않는다.
close 권한을 가진 planner LLM은 진단 결과, 등록된 계획과 실제 evidence를 검토해 계획 활동 완료 여부를
결정한다. 사용자 인수와 배포 승인은 별도 판단으로 남긴다.

## 구현 CLI

다음 명령을 `0.7.0.dev1` source에 구현한다.

```bash
# milestone 생성과 조회
baton milestone create --title "M4 Media provenance" --role planning
baton milestone list
baton milestone show MS-...
baton milestone status MS-...

# handoff 등록 시 milestone 연결
baton register ... --milestone MS-...

# 완료 가능성만 검사하며 상태를 변경하지 않음
baton milestone close --check MS-...

# evidence를 남기고 milestone 완료 및 global shift 종료
baton milestone close MS-... \
  --role planning \
  --evidence "All registered planned activities and required checks completed." \
  --end-shift all
```

`close --check`와 실제 `close`는 같은 검증 로직을 사용해야 한다. 실제 close는 milestone 상태 변경,
감사 event 기록과 지정된 shift 종료를 하나의 transaction으로 처리해야 한다.

## 권한 계획

milestone 완료는 전체 agent 실행을 끝낼 수 있으므로 일반 worker 권한과 분리한다.

권한:

```text
milestone.create
milestone.close
```

- 신규 프로젝트와 schema 16 migration에서는 `planning`과 `sm`에 두 milestone 권한을 부여한다.
- custom planner 역할에는 migration이 권한을 추측해 부여하지 않는다.
- `milestone.close` 없이 `shift end --all`을 우회 실행할 수 있는 현재 shift 제어 권한 모델도 함께 검토한다.
- concrete agent 단위 인증은 Baton의 현재 범위 밖이므로 프로젝트 `AGENTS.md`에서 승인 주체를 제한한다.

## 데이터 모델 및 마이그레이션 계획

구현 시 released schema를 수정하지 않고 새 migration을 추가한다.

추가 테이블:

```text
milestones
  milestone_id
  title
  status
  created_by_role
  completion_evidence
  completed_by_role
  created_at
  completed_at

milestone_handoffs
  milestone_id
  job_id
  required
  position

milestone_events
  milestone_id
  event_type
  actor_role
  from_status
  to_status
  message
  created_at
```

마이그레이션 원칙:

- 기존 handoff를 milestone에 자동 연결하지 않는다.
- 기존 shift와 control 상태를 변경하지 않는다.
- 기존 프로젝트는 milestone 미사용 상태로 완전히 호환된다.
- 새 permission은 seeded role에만 명시적으로 추가하고 custom role은 변경하지 않는다.
- migration 전 backup, transaction, quick check와 foreign-key check를 기존 절차대로 수행한다.

## Agent 가이드 변경 계획

구현 시 canonical 문서와 bundled guide를 동시에 갱신한다.

추가할 핵심 규칙:

```markdown
## Milestone Closure
- An empty Baton queue does not mean the milestone is complete.
- While the shift is active, return to `wait` or `watch` without inventing work.
- Perform only tests and validation explicitly required by the claimed handoff.
- Additional testing, cleanup, review, or improvement requires a new Baton handoff.
- `READY_FOR_PLANNER_CLOSE` asks the authorized planner LLM to review whether every registered planned activity is complete.
- Planning and SM roles receive milestone create/close permission by default; custom roles require explicit grants.
- Planned-activity completion is separate from user validation, product acceptance, and release approval.
- A milestone never removes the finite shift deadline and never extends it automatically.
- After approved milestone closure ends the shift, do not claim, register, test, or modify anything until explicitly resumed.
```

대상 문서:

- `README.md`와 한국어 대응 문서
- `docs/agent-prompt.md`
- `docs/planner-prompt.md`
- `docs/agent-bootstrap.md`
- `docs/agent-usage.md`
- `docs/schema.md`와 `docs/schema.ko.md`
- `docs/upgrade-guide.md`
- bundled guide 복사본
- consuming project의 `AGENTS.md` 검토 예시

## 테스트 계획

구현 후 다음을 최소 검증한다.

1. milestone 없이 기존 shift workflow가 그대로 동작한다.
2. milestone이 있어도 shift 없이 새 claim을 허용하지 않는다.
3. queue empty가 milestone을 자동 완료하지 않는다.
4. unresolved required handoff, blocking outcome, pending Gate 또는 CR이 close를 막는다.
5. `close --check`는 read-only이며 실제 close와 동일한 blocker를 출력한다.
6. 승인된 close가 milestone event와 shift 종료를 원자적으로 기록한다.
7. shift가 먼저 만료돼도 milestone은 open으로 보존된다.
8. deadline 이후 기존 claimant의 완료 보고는 저장되지만 새 claim은 거부된다.
9. milestone close 이후 임의의 notification 후보를 반환하지 않는다.
10. 권한 없는 role의 create와 close를 거부한다.
11. migration이 기존 schema 15 데이터와 control 상태를 보존한다.
12. 여러 프로젝트의 milestone과 shift가 서로 영향을 주지 않는다.
13. 동시 close 요청에서 하나만 성공하고 감사 event가 중복되지 않는다.
14. CLI help, README, schema, agent guide와 실제 동작이 일치한다.

## 단계별 구현 순서

1. 아래 초기 구현 결정을 계획에 고정한다.
2. schema 및 permission migration을 설계하고 migration 검사를 먼저 추가한다.
3. milestone read-only 조회와 `close --check`를 구현한다.
4. create, handoff 연결, close와 audit event를 구현한다.
5. shift 종료와 milestone close의 transaction 경계를 검증한다.
6. agent 및 planner guide에 scope 제한과 종료 규칙을 반영한다.
7. focused test, 전체 test, pipx lifecycle, 다중 프로젝트 검사를 수행한다.
8. 버전 승인 직전에 구현, CLI help, README, schema, upgrade guide와 bundled guide의 gap을 재검토한다.

## 확정된 초기 구현 사항

1. 한 프로젝트에서 동시에 하나의 `open` milestone만 허용한다.
2. 초기 버전의 모든 milestone handoff는 required이며 `cancelled` handoff는 close를 차단한다.
3. 실제 close는 `--end-shift all`을 반드시 명시해야 하며 milestone 완료와 global shift 종료를 원자적으로 기록한다.
4. `milestone.create`와 `milestone.close`는 기본적으로 `planning`과 `sm`에 부여한다. 다른 role은 프로젝트가 명시적으로 권한을 추가한다.
5. 초기 버전에는 optional handoff와 milestone cancel을 포함하지 않는다.
6. milestone에 연결되지 않은 기존 handoff는 명시적 active shift가 없어도 기존 호환 동작을 유지한다.

## 구현 결과

- Baton source version을 `0.7.0.dev1`, latest schema를 16으로 올렸다.
- Migration 16은 기존 row와 control을 변경하지 않고 milestone table과 `planning`/`sm` 초기 권한을 추가한다.
- 한 프로젝트에 하나의 open milestone, required handoff 연결, read-only blocker 진단을 구현했다.
- 연결 작업은 유한한 global 또는 target-role shift가 있을 때만 `next`, `claim`, 성공 notification 대상이 된다.
- 실제 close는 권한, evidence, `--end-shift all`을 요구하고 milestone 완료와 global stop을 같은 transaction에 기록한다.
- Read-only 준비 결과를 `READY_FOR_PLANNER_CLOSE`로 표시하고 planner LLM이 등록된 계획 활동 완료 여부를 판단하도록 가이드했다. 사용자 검수와 배포 승인은 별도다.
- `baton-report audit --milestone`과 summary milestone count를 추가했다.
- README, 한국어 개요, schema, worker/planner/bootstrap/upgrade guide와 changelog를 실제 CLI에 맞게 갱신했다.
- 기존 unlinked handoff의 claim 동작은 하위 호환을 위해 유지한다.

## 검증 결과

- `/tmp` 임시 virtualenv의 Python 3.12.7로 source 기반 test 34개를 실행했고 모두 통과했다.
- `tests/milestone-shift.sh`에서 권한 분리, 하나의 open milestone, unlinked 호환, finite shift 강제,
  empty queue blocker, Gate 및 blocking CR blocker, shift 만료 보존, 동시 close 단일 성공, schema 15에서
  16 migration과 custom 권한 보존을 검증했다.
- `tests/pipx-install.sh`는 사용자 pipx와 분리된 임시 `PIPX_HOME`, `PIPX_BIN_DIR`, consumer project에서
  install, synthetic update, uninstall, DB 보존을 통과했다.
- canonical agent guide와 bundled guide의 byte equality, CLI help, Python compile 및 `git diff --check`를
  통과했다.
- 검증 후 `/Users/hantaekyu/.local/bin/baton --version`은 계속 `0.6.0`으로 확인되어 사용자 설치본과
  기존 프로젝트 DB에는 변경이 없다.
