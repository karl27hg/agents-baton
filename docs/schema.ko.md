# SQLite 스키마

[English (primary)](schema.md) | 한국어

이 문서는 SQLite 기반 Baton에서 사용하는 테이블 구조와 record의 용도를 설명합니다.

이 Baton workflow에서는 SQLite DB가 handoff runtime state의 기준입니다. Agent는 record를 직접 수정하지 말고 `baton` 명령을 사용해야 합니다.

## 개요

테이블:

- `schema_migrations`: 순서가 보장되는 DB migration 이력
- `database_metadata`: 생성 및 migration에 사용한 Baton package version 진단 정보
- `roles`: 표준 role 정의
- `role_aliases`: 표준 role로 변환되는 별칭
- `role_permissions`: role에 부여된 workflow 권한
- `role_boundaries`: one responsible agent per role and declared write scope
- `role_executions`: cooperative non-expiring role execution reservation
- `handoff_write_paths`: explicit handoff write declarations
- `handoff_cr_body_grants`: revision handoff grants scoped to one CR body
- `handoff_jobs`: handoff의 기본 작업 record
- `handoff_outcome_crs`: 완료 결과에 연결된 ordered CR 관계
- `handoff_evidence_corrections`: 완료 commit 증거의 append-only 정정 이력
- `handoff_dependencies`: handoff job 사이의 의존성
- `milestones`: 선택적인 프로젝트 완료 경계
- `milestone_handoffs`: milestone에 연결된 필수 handoff
- `milestone_events`: milestone lifecycle 및 연결 감사 로그
- `workflow_gates`: 미래 또는 수동 해제 workflow stage를 위한 named barrier
- `gate_owners`: 각 Gate를 해제하거나 이관할 수 있는 role
- `handoff_gate_dependencies`: handoff job에 연결된 Gate 요구사항
- `gate_events`: Gate 소유권 및 lifecycle 감사 로그
- `handoff_events`: 상태 변경과 운영 이벤트 감사 로그
- `handoff_failure_reviews`: 실패 handoff와 결정 CR 및 처리 결과의 연결
- `handoff_controls`: wait loop 중지/재개 제어
- `waiter_leases`: polling interval 자동 조절을 위한 handoff 및 CR waiter heartbeat
- `agent_sessions`: stable agent profile의 opt-in runtime host thread 및 model metadata
- `agent_workstreams`: role 내부의 세부 작업 라우팅 자격
- `handoff_notifications`: peer thread message 전달 결과 감사 기록
- `notification_observations`: host acceptance 이후 확인된 제한된 수신 측 결과
- `workspace_events`: handoff 전환의 선택적 Git commit provenance와 정책 결과
- `change_requests`: CR workflow 상태와 Markdown 파일 참조
- `cr_events`: CR 상태 변경 감사 로그
- `cr_handoffs`: CR과 revision/implementation handoff 연결
- `cr_handoff_supersessions`: 취소된 CR implementation의 감사 가능한 대체 관계

상태를 변경하는 CLI 명령은 `BEGIN IMMEDIATE` transaction을 사용해 write 작업을 직렬화합니다.

새 timestamp는 `YYYY-MM-DD HH:MM:SS.ffffff UTC` 형식을 사용합니다. Reader는 기존 초 단위 값도 읽으며, 과거 event의 timestamp가 같으면 audit report가 source별 event ID로 순서를 결정합니다.

## `schema_migrations`

용도:

- 적용된 DB migration을 정확히 한 번씩 기록합니다.
- 버전 정보가 없는 기존 Baton DB의 workflow record를 삭제하지 않고 현재 schema로 전환합니다.
- 구버전 Baton binary가 더 새로운 schema의 DB를 변경하지 못하게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `version` | `integer primary key` | 예 | 순서대로 증가하는 migration version입니다. |
| `name` | `text` | 예 | 변경되지 않는 migration 이름입니다. |
| `applied_at` | `text` | 예 | migration이 commit된 UTC 시각입니다. |

`baton migrate`는 검증된 SQLite backup을 먼저 만든 뒤 pending migration, 해당되는 seed 보강, `PRAGMA quick_check`, `PRAGMA foreign_key_check`를 하나의 transaction에서 실행합니다. 실패하면 schema 변경, seed 변경, migration record가 함께 rollback됩니다. 일반 workflow 명령은 pending migration을 자동 적용하지 않고 실패하며, waiter, active handoff, cancellation acknowledgement 또는 claimed submitted CR review가 남아 있으면 migration을 거부합니다. 전체 기본 권한은 신규 또는 무버전 DB에만 seed하며, 이후 migration은 그 migration에서 새로 도입한 권한만 추가하므로 프로젝트별 권한 철회가 보존됩니다.

현재 binary가 아는 migration:

```text
1 initial_schema
2 handoff_cancel_permission
3 named_gates
4 waiter_leases
5 database_metadata
6 workspace_provenance
7 handoff_failures
8 cr_body_integrity
9 plan_revision_controls
10 opt_in_thread_notifications
11 workstream_routing
12 retry_and_replacement_tracking
13 completion_evidence
14 notification_recovery
15 outcome_links_and_notification_observations
16 milestone_shift_boundaries
17 execution_boundary_modes
18 single_agent_role_boundaries
19 delegation_safety_contracts
20 durable_dispatch_receipts
```

`baton upgrade preflight`는 실행 파일 교체 전에 인식 가능한 구버전 schema도 검사할 수 있는 읽기 전용 운영 점검입니다. 명시적인 global stop을 요구하고 blocker object ID를 출력합니다. Migration 후에는 `baton migrate --check`로 DB가 현재 binary가 아는 최신 schema version인지 확인합니다.

## `database_metadata`

용도:

- 신규 versioned DB를 생성한 Baton package version을 알 수 있을 때 기록합니다.
- 최근 schema migration에 사용한 package version과 UTC 시각을 기록합니다.
- `baton project info` 진단에 사용하며 호환성 판단 기준은 아닙니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `key` | `text primary key` | 예 | 고정된 metadata key입니다. |
| `value` | `text` | 예 | 진단 값입니다. |
| `updated_at` | `text` | 예 | metadata 갱신 UTC 시각입니다. |

알려진 key는 `created_with_baton_version`, `last_migrated_with_baton_version`, `last_migrated_at`입니다. 과거 unversioned DB를 처음 migration하면 생성 version은 `unknown`으로 기록합니다. Schema 변경이 없는 package update는 이 table을 다시 쓰지 않습니다.

앞으로 schema를 변경할 때는 새 migration을 추가하고 `LATEST_SCHEMA_VERSION`을 증가시켜야 합니다. 이미 release된 migration을 직접 수정하면 안 됩니다.

## `workspace_events`

용도:

- Handoff register, claim, finish의 선택적 Git provenance를 기록합니다.
- Git history, diff 또는 source 본문을 복제하지 않고 workflow event와 commit ID를 연결합니다.
- `warn` 결과와 승인된 `strict` override를 감사 및 report에 제공합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `id` | `integer primary key` | 예 | 증가하는 workspace event ID입니다. |
| `entity_type` | `text` | 예 | `project`, `handoff` 또는 향후 `cr` provenance scope입니다. |
| `entity_id` | `text` | 아니오 | 해당되는 handoff 또는 CR ID입니다. |
| `operation` | `text` | 예 | `registered`, `claimed`, `finished` 같은 상태 전환입니다. |
| `policy` | `text` | 예 | 적용된 `warn` 또는 `strict` 정책입니다. `off`는 event를 만들지 않습니다. |
| `outcome` | `text` | 예 | `accepted`, `warning` 또는 승인된 `override`입니다. |
| `head_commit` | `text` | 아니오 | 전환 시점의 HEAD commit입니다. |
| `baseline_commit` | `text` | 아니오 | ancestry 비교에 사용한 이전 Baton commit입니다. |
| `branch` | `text` | 아니오 | 참고용 branch 이름 또는 `DETACHED`입니다. |
| `dirty` | `integer` | 예 | Git이 working tree 변경을 보고하면 `1`입니다. |
| `actor_role` | `text` | 아니오 | 전환 수행 또는 override 승인 role입니다. |
| `message` | `text` | 아니오 | 경고 상세 또는 override 사유입니다. |
| `created_at` | `text` | 예 | UTC event 시각입니다. |

Migration 6은 기본 `sm` role에 `workspace.override` 권한도 추가합니다. 기존 프로젝트 권한은 새로 도입된 이 권한 외에는 변경하지 않습니다.

## `roles`

용도:

- handoff job을 소유할 수 있는 표준 role을 정의합니다.
- 존재하지 않는 role로 handoff가 등록되는 것을 방지합니다.
- CLI 코드를 바꾸지 않고 role 구성을 변경할 수 있게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `role_id` | `text primary key` | 예 | 표준 role key입니다. 예: `frontend`, `qa`. |
| `display_name` | `text` | 예 | 사람이 읽기 쉬운 role 이름입니다. |
| `description` | `text` | 아니오 | 선택적 role 설명입니다. |
| `active` | `integer` | 예 | `1`이면 새 handoff가 이 role을 대상으로 할 수 있습니다. |
| `created_at` | `text` | 예 | UTC 생성 시각입니다. |
| `updated_at` | `text` | 예 | UTC 수정 시각입니다. |

기본 seed role:

```text
sm
planning
architecture
backend
frontend
qa
devops
ui-design
backend-design
```

## `role_aliases`

용도:

- 축약어 또는 과거 role 이름을 표준 role로 매핑합니다.
- Agent가 `fe` 같은 alias를 사용해도 record에는 `frontend`가 저장되도록 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `alias` | `text primary key` | 예 | 사용자나 agent가 입력하는 별칭입니다. |
| `role_id` | `text` | 예 | `roles.role_id`에 있는 표준 role입니다. |

예:

```text
alias=fe, role_id=frontend
```

## `role_permissions`

용도:

- role identity와 workflow action 권한을 분리해서 저장합니다.
- handoff 소유권 규칙을 바꾸지 않고 reviewer role을 설정할 수 있게 합니다.
- 심사 및 관리 권한과 구현 handoff를 claim할 수 있는 능력을 분리합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `role_id` | `text` | 예 | `roles.role_id`에 있는 표준 role입니다. |
| `permission` | `text` | 예 | 권한 key입니다. 예: `cr.review`, `cr.approve`. |

Primary key:

```text
(role_id, permission)
```

Seed 권한:

- `init` 또는 각 권한을 도입한 migration 시 `sm`은 모든 CR 권한, `handoff.cancel`, `handoff.register`, `handoff.evidence_correct`, `notification.observe`, `milestone.create`, `milestone.close`, `gate.manage`, `workspace.override`를 받습니다.
- 신규 프로젝트의 `planning`은 실패 및 blocking 완료 결과 결정에 필요한 CR 심사 권한과 `handoff.cancel`, `handoff.register`, `handoff.evidence_correct`, `notification.observe`, `milestone.create`, `milestone.close`를 받습니다.
- Migration 7은 기존 프로젝트의 등록 동작을 보존하기 위해 이미 존재하는 모든 active role에 `handoff.register`를 부여합니다. SM은 프로젝트 정책 검토 후 이 호환 권한을 철회할 수 있습니다.

알려진 권한:

```text
cr.admin
cr.review
cr.request_revision
cr.approve
cr.reject
cr.assign_implementation
cr.mark_implemented
handoff.cancel
handoff.register
handoff.evidence_correct
notification.observe
milestone.create
milestone.close
gate.manage
workspace.override
```

권한 부여와 철회는 `role permission-add`, `role permission-remove`를 사용합니다. 권한 철회는 프로젝트 정책 결정으로 취급하며, 반복 migration은 전체 기본 권한 집합을 다시 복원하지 않습니다.

## `handoff_jobs`

용도:

- handoff queue의 핵심 작업 record를 저장합니다.
- 파일 기반 구조의 `jobs/`, `blocked/`, `finished/` 같은 위치 상태를 대체합니다.
- `register`, `next`, `claim`, `finish`, `status` 명령이 사용하는 기본 데이터입니다.
- `fail`을 통해 실패 결과를 명시적으로 기록하면서 하위 작업이 풀리지 않게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `job_id` | `text primary key` | 예 | 안정적인 handoff ID입니다. 예: `HO-2026-06-02-001`. |
| `title` | `text` | 예 | 사람이 읽기 쉬운 짧은 제목입니다. |
| `status` | `text` | 예 | 현재 queue 상태입니다. |
| `target_role` | `text` | 예 | 이 job을 claim/finish할 수 있는 표준 role입니다. |
| `workstream` | `text` | 아니오 | claimant가 `target_role` 안에서 등록해야 하는 선택적 세부 작업 영역입니다. |
| `attempt` | `integer` | 예 | 1부터 시작하며 심사된 retry마다 증가하는 현재 실행 세대입니다. |
| `source_ref` | `text` | 아니오 | 원천 CR, QA report, 사용자 요청, 문서 참조입니다. |
| `objective` | `text` | 예 | target role이 완료해야 할 작업 목적입니다. |
| `exit_criteria` | `text` | 예 | 완료 판단 기준입니다. |
| `created_at` | `text` | 예 | UTC 생성 시각입니다. |
| `claimed_by` | `text` | 아니오 | claim 시 사용된 stable profile name 또는 명시적 claimant입니다. |
| `started_at` | `text` | 아니오 | claim된 UTC 시각입니다. |
| `finished_at` | `text` | 아니오 | 완료된 UTC 시각입니다. |
| `closure_evidence` | `text` | 아니오 | job 완료 시 필요한 증거입니다. |
| `related_commit` | `text` | 아니오 | 완료 시 기록한 원본 commit 증거입니다. 새 명시적 reference는 canonical full commit ID로 해석합니다. |
| `related_commit_resolution` | `text` | 예 | `not_provided`, `resolved`, `unresolved`, 또는 migration된 `legacy_unchecked`입니다. |
| `related_commit_resolution_reason` | `text` | 아니오 | 명시적으로 unresolved reference를 허용한 감사 사유입니다. |
| `completion_outcome` | `text` | 예 | `unspecified`, `pass`, `fail`, `conditional`, `inconclusive` 중 하나입니다. |
| `completion_blocking` | `integer` | 예 | non-pass 완료 결과가 성공 의존 작업 전에 planner/reviewer 판단을 요구하면 `1`입니다. |
| `outcome_cr_id` | `text` | 아니오 | 첫 outcome CR을 보존하는 호환성 projection입니다. 전체 관계는 `handoff_outcome_crs`를 사용합니다. |

허용되는 `status` 값:

```text
blocked
open
in_progress
cancel_requested
failed
finished
cancelled
```

상태 의미:

- `blocked`: 필수 upstream job이 완료되기를 기다리는 상태입니다.
- `open`: `target_role`이 claim할 수 있는 ready 상태입니다.
- `in_progress`: agent profile이 claim한 상태입니다.
- `cancel_requested`: 권한 있는 role이 취소를 요청했으며 원래 claimant가 작업을 멈춘 상태에서 검토 후 철회 또는 최종 취소 확인을 기다리는 상태입니다.
- `failed`: claim한 작업이 exit criteria를 충족하지 못해 실패 CR의 결정을 기다리거나 기록한 상태입니다.
- `finished`: closure evidence와 함께 완료된 상태입니다.
- `cancelled`: 단순 pause가 아니라 job 자체가 의도적으로 취소된 상태입니다.

권한이 있는 `cancel` 명령은 선택한 `blocked`, `open` 또는 심사가 끝난 `failed` job을 즉시 `cancelled`로 바꾸고 blocked 하위 job을 재귀적으로 취소합니다. `in_progress` job은 `cancel_requested`로 바뀝니다. claimant가 확인하기 전에 `handoff.cancel` 권한이 있는 role이 `cancel-withdraw`를 실행하면 검토 사유를 기록하면서 기존 `claimed_by`와 `started_at`을 유지한 채 `in_progress`로 돌아갑니다. 연결된 구현 CR이 이미 `cancelled` 또는 `superseded`이면 원 설계가 폐기되었으므로 철회를 거부합니다. 원래 claimant가 `cancel-ack`를 실행해야 최종 취소와 하위 전파가 확정됩니다. claimant가 확인할 수 없을 때만 감사되는 복구 경로인 `cancel --force`를 사용합니다. 실패 job은 먼저 연결된 실패 CR이 `rejected` 또는 `cancelled` 상태여야 합니다.

`fail`은 `in_progress` job만 `failed`로 바꾸고 연결된 실패 CR을 생성·제출하며, 하위 dependency는 `blocked`로 유지합니다. 실패 CR이 승인되면 reviewer가 `retry`로 `attempt`를 증가시키고 원래 job을 `open`으로 되돌릴 수 있습니다. 실패 CR이 거절되면 권한 있는 role이 해당 job과 하위 branch를 취소할 수 있습니다. 하위 작업은 재시도된 원래 job이 `finished`가 된 이후에만 ready 상태가 됩니다.

`finish`와 `completion_outcome`은 서로 다른 차원을 표현합니다. `finished`는 배정된 작업이 끝나 증거를 만들었다는 뜻이므로 완료된 검수는 `completion_outcome=fail`일 수 있습니다. handoff 자체가 exit criteria를 충족하지 못해 failure CR의 retry/cancel 판단이 필요하면 lifecycle `failed`를 사용합니다. `completion_blocking=1`은 `fail`, `conditional`, `inconclusive`에서만 허용됩니다.

Schema v15는 `completion_blocking`을 불변으로 유지하고 `handoff_outcome_crs`의 모든 ordered 관계에서 `open_cr`, `implemented_cr`, `terminal_unimplemented_cr`, `no_outcome_cr` context를 파생합니다. 하나라도 open CR이면 blocking context는 open으로 유지되며 모든 연결 CR이 implemented일 때만 implemented로 바뀝니다. 기존 `outcome.blocking`, report `blocking_outcomes`, 첫 link `outcome_cr_id`는 호환성 projection입니다. rejected/cancelled/superseded CR은 해결로 추론하지 않고 terminal-unimplemented로 분류합니다.

명시적 완료 commit은 로컬 Git commit으로 해석되어 canonical ID로 저장됩니다. unresolved reference는 명시적인 override와 사유가 필요합니다. Schema v13은 과거 완료 행을 `completion_outcome=unspecified`로 보존하고, 기존 commit reference는 검증 여부를 추측하지 않고 `legacy_unchecked`로 표시합니다.

최소 ready job 예:

```text
job_id=HO-2026-06-02-001
title=Frontend upload follow-up
status=open
target_role=frontend
source_ref=cr:CR-2026-06-02-example
objective=Implement the approved upload follow-up.
exit_criteria=The approved behavior is implemented and verified.
created_at=2026-06-02 09:00:00 UTC
```

## `handoff_outcome_crs`

하나의 완료 결과에 연결된 모든 CR을 순서대로 저장합니다. `(job_id, cr_id)`는 중복될 수 없고 `position`은 handoff 안에서 유일한 1-based 순서입니다. `link_source`는 `finish`, `post_completion`, `migration` 중 하나이며 actor, reason, 생성 시각을 함께 보존합니다.

초기 관계는 `finish --outcome-cr`를 반복해 기록합니다. 완료 후 추가 blocker가 발견되면 `handoff.evidence_correct` 권한 role만 finished blocking handoff에 `handoff outcome-cr-link`를 사용할 수 있습니다. 기존 link는 수정하지 않으며 중복을 거부합니다. Migration 15는 기존 non-null `handoff_jobs.outcome_cr_id`만 position 1, `link_source=migration`으로 백필하고 다른 관계를 추측하지 않습니다.

## `handoff_evidence_corrections`

목적:

- 원래 완료 행을 수정하지 않고 commit reference 정정을 추가합니다.
- 이전 유효 reference, actor, 사유, resolution 결과와 정정 순서를 보존합니다.

| Column | Type | Required | Purpose |
| --- | --- | --- | --- |
| `id` | `integer primary key` | 예 | 증가하는 correction ID입니다. |
| `job_id` | `text` | 예 | 정정할 finished handoff입니다. |
| `previous_commit` | `text` | 아니오 | 정정 전 유효 commit입니다. |
| `corrected_commit` | `text` | 아니오 | 새 canonical 또는 명시적 unresolved reference입니다. |
| `commit_resolution` | `text` | 예 | `resolved` 또는 `unresolved`입니다. |
| `reason` | `text` | 예 | 감사 가능한 정정 사유입니다. |
| `actor_role` | `text` | 예 | 정정을 수행한 role입니다. |
| `actor_id` | `text` | 예 | 정정을 수행한 구체 agent identity입니다. |
| `created_at` | `text` | 예 | UTC 정정 시각입니다. |

원 claimant가 target role로 수행하거나 `handoff.evidence_correct` 권한이 있는 role만 정정을 추가할 수 있습니다. `handoff show`는 원본과 전체 정정 이력을 보존하면서 가장 최근 정정으로 유효 commit을 계산합니다.

## `handoff_dependencies`

용도:

- job 사이의 의존성 edge를 저장합니다.
- `finish`, Gate release 및 reconciliation 명령이 `blocked` job을 언제 `open`으로 바꿀 수 있는지 판단하게 합니다.
- `handoff successors`가 하위 작업을 배정하지 않고 역방향으로 조회할 수 있게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `job_id` | `text` | 예 | 다른 job을 기다리는 dependent job입니다. |
| `depends_on_job_id` | `text` | 예 | 먼저 완료되어야 하는 upstream job입니다. |

Primary key:

```text
(job_id, depends_on_job_id)
```

예:

```text
job_id=HO-2026-06-02-003
depends_on_job_id=HO-2026-06-02-001
```

승격 규칙:

- `blocked` job은 모든 `depends_on_job_id`가 `finished` 상태일 때만 `open`으로 승격됩니다.
- 이는 after-completion edge이며 after-success edge가 아닙니다. 선행 작업이 `status=finished`, `completion_outcome=fail`이어도 dependency는 충족됩니다.
- 성공 결과가 필요한 작업은 named Gate에도 의존하게 하고 planner 또는 reviewer가 구조화된 결과를 수용한 뒤에만 Gate를 release해야 합니다.
- `finish`는 upstream 완료와 같은 transaction에서 조건을 충족한 직접 하위 job을 승격합니다.
- upstream이 `failed`이면 성공 완료가 아니므로 실패 CR 심사와 재시도 동안 하위 job은 `blocked`로 유지됩니다.
- 필수 upstream job 중 하나라도 `cancelled`가 되면 Baton은 이를 기다리는 blocked job을 재귀적으로 `cancelled`로 변경합니다.
- 전파된 각 상태 변경에는 직접적인 upstream job을 원인으로 기록한 `dependency_cancelled` handoff event가 한 번 남습니다.
- 이미 취소된 dependency를 지정해 새 handoff를 등록하면 `blocked`가 아니라 즉시 `cancelled` 상태로 생성됩니다.
- 선언한 dependency가 모두 이미 `finished`라면 새 handoff는 별도 승격 명령 없이 `open`으로 시작합니다.
- 중복 dependency ID는 job을 삽입하기 전에 거부합니다.
- `failed` dependency를 참조한 새 handoff는 `blocked`로 남고 경고를 출력합니다. 독립 remediation은 failed job을 실행 dependency로 두지 말고 `source_ref`로 인과관계를 기록해야 합니다.
- `promote-ready`는 취소된 dependency 뒤에 blocked job이 남아 있는 이전 DB record도 함께 정리합니다.
- 독립 job과 관련 없는 dependency branch는 이 전파로 취소되지 않습니다.

## `handoff_failure_reviews`

용도:

- 각 handoff 실패 시도를 자동 제출된 결정 CR과 연결합니다.
- 실패를 성공 완료로 취급하지 않으면서 재시도와 취소 결정을 감사 가능하게 기록합니다.
- 같은 handoff에서 여러 번 실패하고 재시도하는 흐름을 지원합니다.

각 row는 `job_id`, 고유 `cr_id`, 실패 role, 사유, 선택 evidence, 실패 시각과 선택적인 `retry` 또는 `cancelled` 처리 결과 및 결정 role·시각·메시지를 기록합니다. 처리 결과가 없는 row가 해당 job의 활성 실패 심사입니다. CR reviewer는 `handoff.register`와 필요한 CR 심사 권한을 보유해야 합니다. 기본 reviewer는 `planning`이며, planning 자체가 실패한 경우 자기 심사를 막기 위해 `sm`이 기본값입니다.

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `id` | `integer primary key` | 예 | 증가하는 실패 시도 식별자입니다. |
| `job_id` | `text` | 예 | 실패한 handoff입니다. |
| `cr_id` | `text unique` | 예 | 자동 제출된 실패 CR입니다. |
| `failed_by_role` | `text` | 예 | 실패를 보고한 target role입니다. |
| `reason` | `text` | 예 | 구체적인 실패 사유입니다. |
| `evidence` | `text` | 아니오 | Test output 등 보조 evidence입니다. |
| `failed_at` | `text` | 예 | 실패 UTC 시각입니다. |
| `resolution` | `text` | 아니오 | `retry`, `cancelled` 또는 심사 중일 때 null입니다. |
| `resolved_by_role` | `text` | 아니오 | 심사 결정을 적용한 role입니다. |
| `resolved_at` | `text` | 아니오 | 처리 UTC 시각입니다. |
| `resolution_message` | `text` | 아니오 | 필수 재시도 또는 취소 사유입니다. |

## Milestone 테이블

`milestones`는 선택적인 계획 활동 완료 경계를 저장합니다. Schema v16에서 테이블을 추가했고 schema v17에서 명시적인 실행 mode를 추가했습니다. 동시에 하나의 `open` milestone만 허용하고 완료된 milestone은 감사 이력으로 보존합니다.

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `milestone_id` | `text primary key` | 예 | `MS-YYYY-MM-DD-NNN` 형식의 안정적인 식별자입니다. |
| `title` | `text` | 예 | 사람이 읽는 milestone 범위입니다. |
| `status` | `text` | 예 | `open` 또는 `completed`입니다. |
| `execution_mode` | `text` | 예 | 프로젝트 hard deadline이 없는 `milestone` 또는 global shift deadline과 milestone 종료를 함께 쓰는 `hybrid`입니다. Schema 16 row는 `milestone`으로 migration됩니다. |
| `created_by_role` | `text` | 예 | `milestone.create` 권한으로 생성한 role입니다. |
| `completion_evidence` | `text` | 아니오 | 종료 시 입력한 명시적 계획 활동 완료 evidence입니다. |
| `completed_by_role` | `text` | 아니오 | `milestone.close` 권한으로 종료한 role입니다. |
| `created_at` | `text` | 예 | 생성 시각입니다. |
| `completed_at` | `text` | 아니오 | 완료 시각입니다. |

`milestone_handoffs`는 handoff 하나를 milestone 하나에 연결합니다. `job_id`는 전체 테이블에서 unique이고 모든 연결은 required(`required=1`)이며 양수 `position`을 갖습니다. Migration은 기존 handoff를 자동 연결하지 않습니다.

`milestone_events`는 actor, 상태 전환, message, timestamp와 함께 `created`, `handoff_linked`, `completed`를 기록합니다. `baton-report audit --milestone`으로 읽을 수 있습니다.

`status`, `close --check`, 실제 `close`는 같은 기계적 종료 진단을 사용합니다. 최소 하나의 linked handoff가 필요하고 모든 linked handoff가 `finished`여야 하며, Gate는 `released`, failure review는 resolved, 공식 implementation CR은 `implemented`여야 합니다. Blocking 완료 결과는 연결된 모든 outcome CR이 implemented일 때만 해소됩니다. Hybrid mode는 active finite `all` shift도 요구하므로 global deadline 만료나 명시적 global stop이 먼저면 권한 있는 재시작 또는 연장 전까지 일반 close를 막습니다. 준비 결과는 `READY_FOR_PLANNER_CLOSE`로 표시되며, 권한 있는 planner LLM이 등록된 계획 전체의 완료 여부를 별도로 확인합니다. 성공한 close는 계획 활동 완료와 `all` scope 중지를 같은 transaction에서 기록하지만 사용자 인수나 배포 승인을 기록하지는 않습니다. Shift 만료 자체는 milestone 상태를 변경하지 않습니다.

## Named Gate 테이블

`workflow_gates`는 실제 predecessor handoff가 생성되기 전에도 사용할 수 있는 안정적인 이름을 저장합니다.

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `gate_name` | `text primary key` | 예 | 정규화된 안정적인 Gate 이름입니다. |
| `status` | `text` | 예 | `pending`, `released`, `cancelled` 중 하나입니다. |
| `created_by_role` | `text` | 예 | Gate를 생성한 role입니다. |
| `created_at` | `text` | 예 | UTC 생성 시각입니다. |
| `resolved_at` | `text` | 아니오 | 해제 또는 취소된 UTC 시각입니다. |
| `resolution_evidence` | `text` | 아니오 | 필수 해제 evidence 또는 취소 사유입니다. |

`gate_owners`의 primary key는 `(gate_name, role_id)`입니다. `gate create`에 `--owner-role`이 없으면 생성 role이 기본 소유자가 되며, `--owner-role`을 반복하면 공동 소유가 됩니다.

`handoff_gate_dependencies`의 primary key는 `(job_id, gate_name)`입니다. 모든 handoff dependency가 `finished`이고 모든 Gate dependency가 `released`일 때만 handoff가 `open`으로 승격됩니다. 이미 취소된 Gate에 연결해 등록한 handoff는 즉시 `cancelled`가 됩니다.

`gate_events`는 actor role, status transition, 사유 또는 evidence, UTC 시각과 함께 `created`, `released`, `cancelled`, `ownership_transferred` 이벤트를 기록합니다.

Gate 권한 규칙:

- 소유자는 pending Gate를 해제, 취소 또는 이관할 수 있습니다.
- `gate.manage` 권한이 있는 role은 긴급 복구를 위해 소유권을 이관할 수 있지만, 소유하지 않은 Gate를 직접 해제하거나 취소할 수는 없습니다.
- `gate transfer`는 전체 소유자 집합을 교체하며 감사 사유가 필수입니다.
- Gate 해제와 조건을 충족한 handoff 승격은 같은 transaction에서 처리됩니다.
- Gate 취소는 직접 연결된 blocked handoff와 그 blocked 하위 handoff만 취소하며 관련 없는 queue branch는 유지합니다.
- Baton은 role 권한을 기록하지만 개별 사용자를 인증하지 않습니다.

## `handoff_events`

용도:

- workflow operation에 대한 감사 로그를 제공합니다.
- 누가, 언제, 어떤 상태를, 왜 변경했는지 기록합니다.
- Agent와 사람이 claim identity와 lifecycle history를 검증할 수 있게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `id` | `integer primary key autoincrement` | 예 | 이벤트 순번입니다. |
| `job_id` | `text` | 아니오 | 관련 job ID입니다. 없을 수도 있습니다. |
| `event_type` | `text` | 예 | 이벤트 이름입니다. 예: `registered`, `claimed`, `finished`. |
| `actor_role` | `text` | 아니오 | operation을 수행한 role입니다. |
| `actor_id` | `text` | 아니오 | stable profile name 또는 명시적 agent identity입니다. |
| `from_status` | `text` | 아니오 | 이전 상태입니다. |
| `to_status` | `text` | 아니오 | 변경된 상태입니다. |
| `message` | `text` | 아니오 | evidence, reason, event detail입니다. |
| `created_at` | `text` | 예 | UTC 이벤트 시각입니다. |

현재 이벤트 타입:

```text
role_added
role_alias_added
role_permission_added
role_permission_removed
agent_session_active
agent_session_replaced
agent_session_inactive
registered
claimed
finished
promoted
cancelled
cancellation_requested
cancellation_withdrawn
cancellation_acknowledged
cancellation_forced
dependency_cancelled
gate_cancelled
control_stopped
control_resumed
shift_started
shift_extended
shift_ended
notification_sent
notification_failed
```

Claim event 예:

```text
event_type=claimed
job_id=HO-2026-06-02-001
actor_role=frontend
actor_id=frontend-main
from_status=open
to_status=in_progress
created_at=2026-06-02 09:10:00 UTC
```

## `handoff_controls`

용도:

- wait loop의 중지/재개 제어를 저장합니다.
- role agent의 최대 작동 시간을 나타내는 optional shift deadline을 저장합니다.
- Baton SQLite workflow에서는 파일 flag check를 대체합니다.
- job status 자체는 변경하지 않습니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `scope` | `text primary key` | 예 | 제어 범위입니다. 예: `all`, `role:frontend`. |
| `stopped` | `integer` | 예 | `1`이면 matching wait loop를 중지시키고, `0`이면 허용합니다. |
| `reason` | `text` | 아니오 | 사람이 읽을 수 있는 중지 사유입니다. |
| `work_until` | `text` | 아니오 | UTC shift deadline입니다. 만료되면 Baton이 해당 scope를 stopped로 표시합니다. |
| `updated_at` | `text` | 예 | 마지막 제어 변경 UTC 시각입니다. |

Scope 예:

```text
all
role:frontend
role:qa
role:sm
```

Wait 동작:

1. `handoff_controls`에서 `all` 또는 `role:<role>`을 확인합니다.
2. `work_until`이 만료되었으면 해당 scope를 stopped로 표시합니다.
3. stopped 상태이면 exit code `3`으로 종료합니다.
4. stopped 상태가 아니면 promotion과 queue check를 실행합니다.

`cr wait-review`도 동일한 control scope와 exit code를 사용합니다.

Claim 동작:

- `claim`은 새 작업 착수 전에 같은 control을 확인합니다.
- `milestone_handoffs`로 연결된 작업은 미래 deadline이 있는 `all` 또는 target-role shift가 추가로 필요합니다. 해당 경계가 없으면 `next`와 notification 후보에서도 제외됩니다.
- 연결되지 않은 기존 handoff는 하위 호환을 위해 v16 이전 claim 동작을 유지합니다.
- `finish`는 shift control을 확인하지 않으므로 이미 claim한 작업은 shift 만료 후에도 완료 보고할 수 있습니다. 단, `cancel_requested` 작업은 거부하며 검토 결과에 따라 `cancel-withdraw`로 `in_progress`를 복구하거나 취소가 확정된 후 claimant가 `cancel-ack`를 사용해야 합니다.

## `waiter_leases`

용도:

- 같은 Baton DB를 공유하는 `wait`, `cr wait-review`, 통합 `watch` process를 추적합니다.
- 기본 자동 polling interval 계산에 사용하는 활성 waiter 수를 제공합니다.
- workflow 이력이나 감사 증거가 아닌 일시적인 조율 상태를 저장합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `waiter_id` | `text primary key` | 예 | wait 명령 시작 시 생성되는 process-local UUID입니다. |
| `wait_kind` | `text` | 예 | `handoff`, `cr_review` 또는 `watch`입니다. |
| `role_id` | `text` | 예 | waiter에 연결된 표준 role입니다. |
| `started_at` | `text` | 예 | wait 명령이 등록된 UTC 시각입니다. |
| `heartbeat_at` | `text` | 예 | 최근 polling heartbeat UTC 시각입니다. |
| `lease_expires_at` | `text` | 예 | heartbeat 만료 시각입니다. 자동 wait는 30초이고 긴 고정 interval에는 5초 여유가 추가됩니다. |

동작:

- 정상 timeout, stop, 작업 발견, 오류 종료 시 `finally` cleanup에서 lease를 제거합니다.
- process 또는 pipe가 cleanup 전에 끊기면 이후 waiter heartbeat가 만료된 lease를 제거합니다.
- 자동 모드는 `min(30초, 3초 × 활성 waiter 수)`를 목표로 하며 동시 polling 방지를 위한 작은 고정 jitter를 추가합니다.
- 숫자 `--interval`은 해당 process에 고정 적용되지만, 그 lease도 자동 waiter가 사용하는 활성 수에 포함됩니다.
- 25초를 초과하는 고정 interval은 정상 sleep 중인 process가 stale로 제거되지 않도록 `interval + 5초` lease를 사용합니다.
- Lease record는 `baton-report` 감사 또는 workflow summary에 포함되지 않습니다.

## `agent_sessions`

용도:

- peer 알림을 명시적으로 사용할 때 stable Baton agent profile을 하나의 active runtime endpoint와 연결합니다.
- 기존 Codex task를 선택하는 데 필요한 host, thread ID, role, model을 기록합니다.
- runtime ID를 권한 또는 영속 identity로 취급하지 않으면서 inactive endpoint 이력을 보존합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `session_id` | `text primary key` | 예 | Baton이 생성한 runtime session UUID입니다. |
| `agent_id` | `text` | 예 | `claimed_by`에도 사용하는 stable profile identity입니다. |
| `role_id` | `text` | 예 | session이 표시하는 canonical role입니다. |
| `host` | `text` | 예 | message host이며 초기 사용 값은 `codex`입니다. |
| `thread_id` | `text` | 예 | host별 기존 task 식별자입니다. |
| `model` | `text` | 예 | 등록 시 제공한 정확한 model metadata입니다. |
| `status` | `text` | 예 | `active` 또는 `inactive`입니다. |
| `created_at` | `text` | 예 | 최초 등록 시각입니다. |
| `updated_at` | `text` | 예 | 최근 등록 또는 lifecycle 변경 시각입니다. |
| `ended_at` | `text` | 아니오 | endpoint 비활성화 시각입니다. |
| `end_reason` | `text` | 아니오 | 비활성화 또는 교체 사유입니다. |

`unique(host, thread_id)`는 한 host thread가 두 profile을 나타내는 것을 방지하고 partial unique index는 `agent_id`마다 하나의 active endpoint만 허용합니다. session 교체에는 명시적 `--replace`가 필요합니다. `active`는 현재 실행 중이라는 뜻이 아니라 이후 follow-up을 받을 수 있다는 뜻입니다. Planner가 waiter lease 대신 이 addressability에 의존하려면 문서화된 push-first idle 조건을 모두 충족해야 하며, session row 자체는 완전한 알림 경로를 증명하지 않습니다.

## `agent_workstreams`

용도:

- role 권한과 세부 작업 라우팅 자격을 분리합니다.
- 하나의 넓은 role 안에서 `api-contract`, `ui-regression` 같은 안정적인 영역을 agent가 표시할 수 있게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `agent_id` | `text` | 예 | 안정적인 구체 agent profile입니다. |
| `role_id` | `text` | 예 | 세부 작업 영역이 적용되는 role입니다. |
| `workstream` | `text` | 예 | 정규화된 domain route입니다. |
| `created_at` | `text` | 예 | UTC 등록 시각입니다. |

복합 primary key는 `(agent_id, role_id, workstream)`입니다. Handoff 또는 CR의 workstream이 null이면 이전 role-only 라우팅을 유지합니다. Workstream 등록은 role 권한을 부여하지 않습니다.

## `handoff_notifications`

용도:

- agent가 기존 peer thread에 알림을 시도한 이후 실제 결과를 기록합니다.
- 감사용 sender/recipient profile 및 model metadata snapshot을 남깁니다.
- handoff ownership을 바꾸지 않으면서 성공 wake-up message의 반복을 막습니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `id` | `integer primary key autoincrement` | 예 | 전역 notification record ID입니다. |
| `job_id` | `text` | 예 | message에 포함된 ready handoff입니다. |
| `attempt` | `integer` | 예 | 이 전달 기록과 연결된 handoff 실행 세대입니다. |
| `delivery_attempt` | `integer` | 예 | `(job_id, attempt)` 내부의 단조 증가 host 전달 순서입니다. |
| `retry_of_notification_id` | `integer` | 아니오 | 제어된 recovery 전달이 참조하는 원본 host-accepted record입니다. |
| `recovery_reason` | `text` | 아니오 | Recovery 전달의 필수 사유입니다. |
| `sender_session_id` | `text` | 예 | 발신 runtime session입니다. |
| `recipient_session_id` | `text` | 예 | 선택한 기존 peer runtime session입니다. |
| `sender_agent_id` | `text` | 예 | stable sender profile snapshot입니다. |
| `sender_model` | `text` | 예 | sender model snapshot입니다. |
| `recipient_agent_id` | `text` | 예 | stable recipient profile snapshot입니다. |
| `recipient_thread_id` | `text` | 예 | 전달을 시도한 host task입니다. |
| `recipient_model` | `text` | 예 | recipient model snapshot입니다. |
| `transport` | `text` | 예 | 전달에 사용한 runtime host입니다. |
| `delivery_status` | `text` | 예 | 호환성 저장 값이며 `sent`(host가 수락함) 또는 `failed`입니다. |
| `message_ref` | `text` | 아니오 | 선택적 host delivery/message reference입니다. |
| `detail` | `text` | 아니오 | 결과 상세이며 CLI는 실패 시 필수로 요구합니다. |
| `created_at` | `text` | 예 | 전달 시도 시각입니다. |

Schema v14는 `(job_id, attempt)`마다 일반 host-accepted row를 하나만 유지하고 `retry_of_notification_id`로 연결된 recovery row를 추가로 최대 하나 허용합니다. Host acceptance 이후에는 명시적 recovery 경로를 우회할 수 없도록 일반 row 추가를 거부합니다. 실패를 포함한 모든 기록된 host 시도에는 다음 `delivery_attempt`가 부여되며 migration은 결과를 바꾸지 않고 legacy row를 ID 순서로 번호화합니다. CLI text는 저장된 `sent`를 `host_accepted`로 표시하며 recipient acknowledgement를 뜻하지 않습니다. `notify status`는 호환되는 기존 state field를 유지하면서 별도의 권위 lifecycle 상태를 만들지 않고 사실 기반 no-record context, 최신 delivery 정보 및 recovery 횟수를 추가합니다.

`notify targets`는 ready 직접 후속 작업을 처리하고 `notify candidates`는 선행 edge를 요구하거나 만들어내지 않고 이미 open인 handoff 하나를 처리합니다. 두 명령은 workstream, recipient capacity와 프로젝트 로컬 stop/shift control을 따릅니다. 성공 `notify record`도 이 control을 다시 확인합니다. `notify retry`는 최신 host-accepted record가 stale이고 handoff가 open/unclaimed이며 원 recipient session이 계속 active/eligible이고 target shift도 active일 때만 허용됩니다. 같은 recipient에 대한 recovery 결과를 한 번 기록하지만 host message를 직접 보내지는 않습니다. 실패 recovery도 recovery 한도를 소비하며 이후에는 영속 polling fallback을 사용합니다. 심사된 handoff `retry`는 계속 workflow attempt를 증가시키므로 수정 baseline에는 새로운 일반 알림 경계가 생깁니다. 어떤 notification 명령도 handoff를 claim하지 않습니다. 인증 token과 message 본문은 저장하지 않습니다.

## `notification_observations`

Host-accepted notification 이후 외부에서 확인된 terminal 수신 결과를 notification마다 최대 한 번 append-only로 기록합니다. `result`는 `execution_failed`, `execution_cancelled`, `recipient_unreachable` 중 하나이고 `reason_class`는 `policy_blocked`, `host_error`, `timeout`, `cancelled`, `unknown` 중 하나입니다. Actor role/id와 시각을 보존합니다.

`notify observe`는 `notification.observe` 권한이 필요하며 migration 15는 이 권한을 `sm`과 `planning`에만 부여합니다. 실패 delivery에는 관찰을 추가할 수 없고 free-form detail, 원문 host error, prompt, secret을 받지 않습니다. 관찰은 `notify list`, `notify status`, handoff event 감사에 표시되지만 delivery, recovery allowance, claim ownership, handoff state를 바꾸지 않습니다.

## `change_requests`

용도:

- CR workflow 상태와 metadata를 저장합니다.
- CR 본문을 담는 Markdown 파일을 가리킵니다.
- SQLite를 상태 기준으로 두고 Markdown frontmatter는 Baton이 관리하는 projection으로 취급합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `cr_id` | `text primary key` | 예 | 안정적인 CR ID입니다. 예: `CR-2026-06-02-001`. |
| `title` | `text` | 예 | 사람이 읽기 쉬운 짧은 제목입니다. |
| `status` | `text` | 예 | 현재 CR workflow 상태입니다. |
| `author_role` | `text` | 예 | CR 본문을 작성/보강하는 role입니다. |
| `reviewer_role` | `text` | 예 | 이 CR을 심사할 수 있는 role입니다. |
| `reviewer_workstream` | `text` | 아니오 | 구체 reviewer에게 요구되는 선택적 세부 작업 영역입니다. |
| `review_claimed_by` | `text` | 아니오 | 현재 review claim을 소유하거나 심사를 완료한 구체 agent입니다. |
| `review_started_at` | `text` | 아니오 | 최근 review claim의 UTC 시각입니다. |
| `file_path` | `text` | 예 | Markdown 본문 파일 경로입니다. |
| `created_at` | `text` | 예 | UTC 생성 시각입니다. |
| `updated_at` | `text` | 예 | UTC 수정 시각입니다. |
| `submitted_at` | `text` | 아니오 | 마지막 제출 시각입니다. |
| `approved_at` | `text` | 아니오 | 승인 시각입니다. |
| `rejected_at` | `text` | 아니오 | 최종 반려 시각입니다. |
| `implemented_at` | `text` | 아니오 | 구현 완료 시각입니다. |
| `revision_count` | `integer` | 예 | 보강 요청 횟수입니다. |
| `active_revision_job_id` | `text` | 아니오 | 진행 중인 보강 handoff입니다. |
| `submitted_body_hash` | `text` | 아니오 | 마지막 submit 또는 resubmit에서 캡처한 Markdown 본문의 SHA-256입니다. |
| `approved_body_hash` | `text` | 아니오 | reviewer가 승인한 불변 본문의 SHA-256입니다. null이면 migration된 과거 미봉인 승인입니다. |
| `superseded_by_cr_id` | `text` | 아니오 | `cr supersede`로 이 승인을 대체한 approved CR입니다. |
| `superseded_by_ref` | `text` | 아니오 | replacement CR 대신 사용한 불변 authoritative design reference입니다. |

허용되는 `status` 값:

```text
draft
submitted
revision_requested
approved
rejected
implemented
superseded
cancelled
```

상태 규칙:

- `draft -> submitted`는 author role이 수행합니다.
- `submitted -> revision_requested`, `approved`, `rejected`는 reviewer role이 수행합니다.
- Workstream으로 라우팅된 submitted review는 자격이 있는 구체 agent가 먼저 claim해야 하며, 해당 claimant만 심사 결정을 할 수 있습니다.
- Resubmit과 reviewer 재지정은 이전 review claim을 해제합니다. `cr release-review`는 결정하지 않은 submitted review claim을 감사 사유와 함께 해제합니다.
- CLI와 managed Markdown은 submitted CR의 현재 소유권만 `active_review_claimed_by`로 표시하고 역사적 attribution은 `last_review_claimed_by`로 보존합니다. Frontmatter의 기존 `review_claimed_by` alias는 active 값을 따르며, SQLite와 JSON에서는 호환용 역사 값으로 유지됩니다.
- `revision_requested -> submitted`는 Markdown 본문 보강 후 author role이 수행합니다.
- 승인은 현재 본문이 `submitted_body_hash`와 일치해야 하며 `approved_body_hash`를 기록합니다.
- implementation handoff 생성, claim, finish와 최종 구현 완료 처리는 승인 본문 hash가 유지돼야 합니다.
- hash 없이 migration된 과거 approved CR은 새 구현 전에 reviewer가 명시적으로 `cr seal`해야 합니다.
- `approved -> implemented`는 연결된 implementation handoff가 최소 1개 있어야 합니다. 모든 implementation은 finished이면서 non-blocking이거나, 명시적인 replacement chain이 finished non-blocking implementation에 도달하는 `cancelled` 상태여야 합니다.
- `approved -> superseded`는 `cr.admin`과 approved replacement CR 또는 `handoff.register` 권한을 가진 role의 불변 authoritative design reference가 필요합니다. 연결된 queued 구현 작업은 취소되고 active 작업은 `cancel_requested`가 되며 finished 작업은 보존됩니다.
- `cancelled`는 `cr.admin` 권한을 가진 role이 수행하고 연결된 미완료 구현 작업을 같은 취소 규칙으로 정리하며 audit event를 남깁니다.
- `reviewer_role`은 terminal review 전까지 `cr.admin` 권한을 가진 role이 재지정할 수 있습니다.

## `cr_events`

용도:

- CR workflow operation에 대한 감사 로그를 제공합니다.
- 심사 결정, 작성자의 재제출, 구현 handoff 연결을 기록합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `id` | `integer primary key autoincrement` | 예 | 이벤트 순번입니다. |
| `cr_id` | `text` | 예 | 관련 CR ID입니다. |
| `event_type` | `text` | 예 | 이벤트 이름입니다. 예: `submitted`, `approved`. |
| `actor_role` | `text` | 아니오 | operation을 수행한 role입니다. |
| `from_status` | `text` | 아니오 | 이전 CR 상태입니다. |
| `to_status` | `text` | 아니오 | 변경된 CR 상태입니다. |
| `message` | `text` | 아니오 | evidence, reason, 연결된 job ID입니다. |
| `created_at` | `text` | 예 | UTC 이벤트 시각입니다. |

현재 CR 이벤트 타입:

```text
created
submitted
resubmitted
revision_requested
approved
body_sealed
rejected
reviewer_reassigned
cancelled
superseded
supersedes
implementation_handoff_created
implementation_handoff_linked
implementation_handoff_superseded
implemented
```

## `cr_handoffs`

용도:

- CR과 생성되었거나 명시적으로 채택된 handoff job을 연결합니다.
- revision handoff와 implementation handoff를 구분합니다.
- `cr mark-implemented`가 구현 완료 여부를 검증할 수 있게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `cr_id` | `text` | 예 | 관련 CR ID입니다. |
| `job_id` | `text` | 예 | 관련 handoff job ID입니다. |
| `kind` | `text` | 예 | `revision` 또는 `implementation`입니다. |
| `created_at` | `text` | 예 | 연결 생성 UTC 시각입니다. |

Primary key:

```text
(cr_id, job_id)
```

`cr link-handoff`는 지정 reviewer의 `cr.review` 및 `cr.assign_implementation` 권한, 정확한 `cr:<CR-ID>` source reference, finished non-blocking 완료, 검증 가능한 effective commit evidence를 확인한 뒤에만 implementation 연결을 추가합니다. `implementation_handoff_linked` event를 기록하고 동일 연결은 idempotent하게 처리하며, 여러 CR에서 implementation을 재사용하는 것을 거부합니다. Schema migration은 이 관계를 추론하거나 자동 backfill하지 않습니다.

기본 CR 조회는 CR이 approved이고 공식 implementation 연결이 없을 때만 기계적으로 유효한 `implementation_adoption_candidate`를 표시합니다. `--include-related-handoffs`는 후보 대신 중립적인 `related_handoff_unlinked` 기록을 표시합니다. Source reference만으로 implementation 목적을 확정하지 않습니다.

`cr mark-implemented`는 감사된 replacement chain을 포함한 모든 implementation 경로가 `completion_blocking=0`인 finished 결과에 도달해야 허용됩니다.

## `cr_handoff_supersessions`

용도:

- 같은 approved CR에서 취소된 implementation handoff가 명시적으로 대체됐음을 기록합니다.
- 폐기된 job과 event를 보존하면서 replacement chain이 끝난 뒤에만 CR 종료를 허용합니다.
- migration 또는 `mark-implemented`가 무관한 취소를 완료로 추측하지 못하게 합니다.

컬럼:

| 컬럼 | 타입 | 필수 | 용도 |
| --- | --- | --- | --- |
| `cr_id` | `text` | 예 | 폐기 및 대체 implementation handoff가 공유하는 approved CR입니다. |
| `retired_job_id` | `text` | 예 | 취소된 implementation handoff입니다. |
| `replacement_job_id` | `text` | 예 | 폐기된 경로를 대체하는 유효한 implementation handoff입니다. |
| `actor_role` | `text` | 예 | 대체 관계를 기록한 지정 reviewer role입니다. |
| `reason` | `text` | 예 | 감사되는 대체 사유입니다. |
| `created_at` | `text` | 예 | 관계 생성 UTC 시각입니다. |

Primary key는 `(cr_id, retired_job_id)`입니다. `cr supersede-handoff`는 두 job이 같은 approved CR의 implementation으로 연결돼 있어야 하고, old job은 `cancelled`여야 하며, failed 또는 cancelled replacement는 거부합니다.

## Index

Index:

```sql
idx_handoff_jobs_status_role on handoff_jobs(status, target_role)
idx_handoff_dependencies_job on handoff_dependencies(job_id)
idx_handoff_dependencies_dep on handoff_dependencies(depends_on_job_id)
idx_handoff_events_job on handoff_events(job_id)
idx_handoff_evidence_corrections_job on handoff_evidence_corrections(job_id, id)
idx_handoff_outcome_crs_cr on handoff_outcome_crs(cr_id, job_id)
idx_handoff_gate_dependencies_job on handoff_gate_dependencies(job_id)
idx_handoff_gate_dependencies_gate on handoff_gate_dependencies(gate_name)
idx_gate_events_gate on gate_events(gate_name)
idx_agent_sessions_active_agent on agent_sessions(agent_id) where status = 'active'
idx_agent_sessions_role_status on agent_sessions(role_id, status, updated_at)
idx_handoff_notifications_job on handoff_notifications(job_id, id)
idx_handoff_notifications_delivery_attempt on handoff_notifications(job_id, attempt, delivery_attempt)
idx_handoff_notifications_initial_sent on handoff_notifications(job_id, attempt) where delivery_status = 'sent' and retry_of_notification_id is null
idx_handoff_notifications_recovery on handoff_notifications(job_id, attempt) where retry_of_notification_id is not null
idx_handoff_notifications_recipient on handoff_notifications(recipient_agent_id, created_at)
idx_cr_status_reviewer on change_requests(status, reviewer_role)
idx_cr_handoffs_cr on cr_handoffs(cr_id)
idx_cr_handoff_supersessions_replacement on cr_handoff_supersessions(cr_id, replacement_job_id)
```

용도:

- `status, target_role`: `next --role`과 status filtering을 빠르게 처리합니다.
- `dependencies.job_id`: 특정 job의 dependency 조회를 빠르게 처리합니다.
- `dependencies.depends_on_job_id`: reverse dependency 분석을 빠르게 처리합니다.
- `events.job_id`: 특정 job의 event history 조회를 빠르게 처리합니다.
- `handoff_evidence_corrections`: 유효 증거 조회와 순서가 보장된 감사 출력을 빠르게 처리합니다.
- `handoff_outcome_crs`: CR에서 완료 결과로의 역방향 조회를 빠르게 처리합니다.
- `handoff_gate_dependencies`: job별 Gate 확인과 Gate별 dependent job 조회를 빠르게 처리합니다.
- `gate_events.gate_name`: Gate 감사 이력 조회를 빠르게 처리합니다.
- `agent_sessions`: profile별 active endpoint uniqueness와 role별 후보 조회를 처리합니다.
- `handoff_notifications`: job/recipient별 감사 조회, 순서가 있는 전달 시도, job attempt별 단일 초기 성공 전달과 최대 1회의 통제된 복구 전달을 처리합니다.
- `cr.status, reviewer_role`: `cr wait-review` 조회를 빠르게 처리합니다.
- `cr_handoffs.cr_id`: implementation 완료 검사를 빠르게 처리합니다.
- `cr_handoff_supersessions`: CR 종료 시 replacement chain 검증을 빠르게 처리합니다.

## Identity Model

DB는 `handoff_jobs.claimed_by`, `handoff_events.actor_id`, 그리고 opt-in `agent_sessions`와 `handoff_notifications`에 runtime/model metadata를 기록합니다.

정책:

- long-lived identity로 stable profile name을 사용합니다.
- 예: `frontend-main`, `qa-regression`, `sm`.
- Codex thread ID, turn ID, 임시 파일만을 long-lived identity로 의존하지 않습니다.
- thread ID와 model name은 알림 metadata이며 routing 권한 또는 permission 판단 입력이 아닙니다.

CLI identity 결정 순서:

1. `--claimed-by`
2. `BATON_AGENT_ID`
3. `--agent-id-file` 또는 `BATON_AGENT_ID_FILE`
4. bound responsible agent, or the role name only while the role is unbound

## Lifecycle 예

Register:

```text
handoff_jobs.status=open
handoff_events.event_type=registered
```

Claim:

```text
handoff_jobs.status=in_progress
handoff_jobs.claimed_by=frontend-main
handoff_jobs.started_at=<utc>
handoff_events.event_type=claimed
```

Finish:

```text
handoff_jobs.status=finished
handoff_jobs.finished_at=<utc>
handoff_jobs.closure_evidence=<evidence>
handoff_jobs.completion_outcome=pass
handoff_jobs.completion_blocking=0
handoff_jobs.related_commit_resolution=resolved
handoff_events.event_type=finished
```

Blocked dependency flow:

```text
handoff_jobs.status=blocked
handoff_dependencies records dependency edges
finish updates eligible direct successors to open after dependencies are finished
promote-ready reconciles older or externally restored state
handoff_events.event_type=promoted
```

Named Gate 흐름:

```text
workflow_gates.status=pending
gate_owners에 하나 이상의 해제 role 기록
handoff_gate_dependencies가 blocked job과 Gate 연결
gate release가 released 전환과 eligible job 승격을 transaction으로 처리
gate cancel이 cancelled 전환과 영향받는 blocked branch만 취소
gate_events가 모든 소유권 및 lifecycle 결정을 기록
```

## Schema 18: single_agent_role_boundaries (0.7.0.dev3)

- `role_boundaries`: role_id PRIMARY KEY/FK, agent_id UNIQUE, scope text, write_paths JSON text, created_at/updated_at. Exactly one responsible identity per bound role and one role per identity. First use binds an unbound role; writable paths default to empty.
- `role_executions`: role_id PRIMARY KEY/FK, generation, nullable UNIQUE token, device_id/session_id/process_id, acquired_at/released_at. An active token is a non-expiring cooperative reservation; release clears only token and retains generation/runtime metadata. Not an OS process lease or security credential.
- `handoff_write_paths`: job_id PRIMARY KEY/FK, write_paths JSON text. No historical write grant is inferred. Schema 19 distinguishes missing declarations from explicit empty read-only declarations.
- Migration rejects conflicting live/routing identities transactionally and preserves all historical workflow/session rows. No automatic merge/deletion. Same DB authority is required for concurrency guarantees.

## Schema 20: durable_dispatch_receipts (0.7.0.dev5)

- `dispatch_scopes`: 기본 off인 job/attempt별 opt-in. Sender/receiver identity, local endpoint/session, generation과 감사 reference를 기록한다. PK는 (job_id, attempt)다.
- `dispatch_receipts`: UUID PK와 unique(job_id, attempt). Prepared/sending/host_accepted/rejected/unknown 상태, 비밀이 아닌 reference/reason, notification_id와 timestamp를 기록한다.
- `dispatch_events`: 설정·receipt 상태 변경과 actor의 append-only audit. 설정 이벤트는 receipt_id가 null이다.
- `handoff_notifications.dispatch_receipt_id`: 호환 sent projection을 연결하는 nullable FK. 기존 기록을 삭제하지 않는다.
- Prepare/begin과 legacy notify 기록은 직렬화한다. Begin은 한 번만 소비하며 자동 재전송·claim·finish·evidence 승인을 하지 않는다.
- 미확정 receipt는 role 점유 해제·교체·boundary 변경, upgrade/migration apply를 막는다. Reference와 host-state 선언은 인간 승인이나 OS 보안이 아니다.
- [Dispatch 가이드](dispatch.md)를 참고한다. Migration 1~19는 유지하며 기존 테이블명 충돌은 데이터를 대체하지 않고 거부한다.

## Schema 19: delegation_safety_contracts (0.7.0.dev4)

- `handoff_cr_body_grants`: job_id PK/FK, cr_id NOT NULL/FK. 해당 CR의 본문만 대상으로 하며 managed header·DB·일반 쓰기 경로 권한은 아니다.
- 새 테이블만 추가한다. 과거 migration 1~18과 workflow 이력은 변경하지 않고 권한을 추론하지 않는다.
- 선언 행이 없으면 `legacy_undeclared`, 빈 행이면 `read_only`, 별도 CR 권한이 있으면 `cr_body_only`다. 새 revision handoff는 빈 일반 선언과 CR-ID 권한을 갖는다.
- Claim은 author role, revision link, revision_requested 상태와 현재 active revision ID를 확인한다. resubmit 뒤 기존 claim의 완료 보고는 유지한다.
- `handoff declare-writes`는 handoff.register 권한, 사유, 명시적인 경로/read-only/현재 CR 본문 선택을 요구하고 audit를 남긴다. open/blocked/failed 계약만 변경할 수 있다. 과거 미선언 작업의 새 claim은 거부한다.
- Preflight는 메모리 복사본 migration 검사와 non-expiring 점유 검사를 수행한다. active reservation이면 migration apply도 거부한다. token은 preflight에 출력하지 않는다. OS 격리나 독립 DB 사이 중복 실행 차단은 아니다.
