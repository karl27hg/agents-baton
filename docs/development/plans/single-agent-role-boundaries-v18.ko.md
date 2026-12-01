# Schema 18 단일 책임 agent 경계 로컬 구현

## 상태

- 상태: Implemented locally (unreleased; release 완료 의미가 아님)
- 대상: `0.7.0.dev3`, schema 18
- 작성일: 2026-10-05
- 구현 참조: local working tree; commit/tag/push 없음
- 정책 authority: `../decisions/single-agent-role-boundaries.ko.md`
- 후속 executor 초안: `minimal-multi-device-executor.ko.md`

## 실제 구현 범위

1. `boundaries.py`에 role 책임 mapping, literal write prefix normalization/중첩 검사, handoff 쓰기 선언 검증, cooperative reservation 로직을 분리했다.
2. `cli.py`에 append-only migration 18과 `role boundary-set/list`, `agent execution-acquire/release/list`, global `--execution-token`/`BATON_EXECUTION_TOKEN`을 추가했다.
3. role/agent binding은 프로젝트 DB마다 일대일이다. explicit scope 선언이 없으면 첫 성공한 identity use에 바인딩하고 쓰기 경로는 비워둔다. workstream을 두 번째 agent에 추가하거나 endpoint를 다른 role identity로 등록할 수 없다.
4. `register` 및 `cr create-handoff --write-path`는 target role의 write grant를 확인하고 저장한다. handoff show에 declaration 및 filesystem enforcement 부재를 출력한다. claim은 현재 grant로 재검사한다.
5. reservation 활성 중 claim, finish/fail, cancel acknowledgement, CR claim/release/decision, session-set/workstream-add에 matching token을 요구한다. control-plane stop/cancel, notification record 등은 OS 실행과 구분하여 기존 권한 경로를 유지한다.
6. acquire는 role당 하나만 commit하며 기존 active work가 있으면 새 reservation을 거부한다. release는 matching token, drained work 및 operator stop evidence를 요구한다. 자동 expiry/heartbeat/takeover는 없다. acquire generation은 release 후에도 이어진다.
7. canonical/bundled guides, README/한국어 README, schema/upgrade/changelog와 tests를 동기화했다. 이전 계획과 보존 결정은 이력으로 남기고 superseding 관계를 명시했다.

## migration 및 검증 기준

- 신규 empty DB: schema 18 생성, unbound role 유지, first-use binding에 빈 write grants.
- 이전 released schema: 기존 migration을 수정하지 않고 18을 뒤에 적용; 원래 workflow/control/evidence 보존.
- schema 17 unique live identity: 같은 owner 유지, active endpoint/historical handoff 보존, write grant 추론 없음.
- schema 17 conflict: role/agent 충돌 출력, schema와 원래 session rows 유지, 새 boundary table commit 없음.
- concurrency: 두 기기의 동시 acquire 중 하나만 성공; 같은 identity의 handoff/CR claim 경쟁도 하나만 성공.
- boundaries: prefix 부모/자식 중첩, traversal/glob/absolute/control 선언, 다른 owner, scope 밖 register 및 scope 변경 뒤 claim 거부.
- execution: missing/stale token, active work 중 release, 다른 기기 acquire 및 오래된 token 재사용 거부; release/reacquire 후 generation 증가.
- CR handoff: write grant 확인 및 review reservation의 token 검사.
- package: 임시 pipx install/synthetic update/uninstall, consumer DB 보존 및 canonical/bundled byte equality.

## 남은 한계

실제 executor/gateway/relay와 CLI capability probe는 만들지 않았다. 같은 DB를 공유하는 cooperative 호출만 fence하며 독립 DB에는 효력이 없다. reservation은 OS process가 아니라 운영 기록이며 stop evidence는 operator 선언이다. schema grant 검사와 control path 선언 거부는 파일쓰기 sandbox가 아니고 symlink/별도 경로 alias도 해결하지 않는다.

scope의 자연어 목적, exit criteria 만족 및 제품 품질은 자동 판정하지 않는다. 기존 evidence/validation handoff/Gate/CR 승인 구조를 사용한다. 역사적 작업에 쓰기 범위를 부여하거나 conflict를 해결하는 destructive migration도 없다. 모든 운영 DB migration, 실제 session 이동/프로세스 제어, 설치 교체, commit/push는 미수행이다.

## 검증 결과

- Python 3.12.7 격리 환경에서 `tests/*.sh` 36개가 모두 통과했다. 새 `role-boundaries.sh`는 CLI integration 시나리오 7개를 포함한다.
- 신규 테스트는 owner 충돌, prefix/case overlap, invalid path, scope 변경 후 claim, CR write handoff, missing/stale token, device 이동 generation, 동시 acquire 단일 성공, schema 17 migration 보존 및 충돌 rollback을 검증한다.
- 기존 migration 및 milestone/deadline/late-report/CR/notification/workspace/concurrent-claim 회귀 검사를 통과했다.
- 임시 PIPX_HOME/PIPX_BIN_DIR와 offline local wheel로 install/synthetic update/uninstall 및 consumer DB 보존을 통과했다. 사용자 전역 executable과 운영 DB는 변경하지 않았다.
- canonical/bundled guide byte equality와 CLI help 검사가 통과했다. 최종 Python compile/whitespace 확인도 수행한다.
- 검증 log는 검토 workspace의 `baton-review/test-results/`에 있으며 source repository에는 임시 로그를 넣지 않는다. 테스트 전용 DB와 source build만 생성했다.
