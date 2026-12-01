# 안전성 보완과 자동 위임 마일스톤 계획

## 상태와 기준

- 상태: Accepted (마일스톤 기반 진행 방향); 제품 receipt 계약 확정, 실제 host 연동은 미검증
- 작성일: 2026-10-07
- 최초 검토 기준: 로컬 `0.7.0.dev3`, schema 18; 당시 HEAD `38e4ec3` / v0.6.0
- 후속 구현: 로컬 unreleased `0.7.0.dev4`, schema 19 (운영 설치본 변경 없음)
- 로컬 체크포인트: `ebf5cb9`, `codex/dev4-checkpoint` (2026-10-13; 원격 미푸시)
- Mock/조사 체크포인트: `54f7e4c`. 제품 receipt는 `d650b19` (2026-10-14), 로컬 `0.7.0.dev5` / schema 20이며 미배포다.
- 목표: 등록된 Baton 업무를 기존 작업에 전달하고, claim과 완료 evidence를 확인하는 선택적 연동
- 계획 작성 뒤 사용자 승인으로 BATON-DEV-M1/M2의 source·테스트·가이드를 보완했다. 운영 DB,
  설치본, 실제 작업 및 원격 저장소는 변경하지 않는다.
- `BATON-DEV-M0`~`BATON-DEV-M5`는 개발 계획 ID다. 운영 DB의 `MS-...` milestone을 생성한 것이 아니다.
- 다른 프로젝트의 M0~M4 및 사용 예시와 혼동하지 않도록 프로젝트·개발 접두사를 사용한다.

## 먼저 읽을 문서

1. [실행 경계 모드 결정](../decisions/execution-boundary-modes.ko.md): milestone, finite shift, stop, late report 정책.
2. [단일 책임 agent 결정](../decisions/single-agent-role-boundaries.ko.md): identity, 선언 경로, reservation 보장 범위.
3. [Schema 18 구현 기록](single-agent-role-boundaries-v18.ko.md): 기존 로컬 구현과 인계받은 테스트 결과.
4. [최소 다중기기 설계](minimal-multi-device-executor.ko.md): 아직 구현하지 않은 executor/gateway/receipt 초안.
5. [Manager/client 책임 경계](manager-client-architecture.ko.md): 첫 Mac 연동과 후속 server/gateway 배치를 구분한 초안.
6. [위임 안전 계약](../decisions/delegation-safety-contracts.ko.md): D1/D2와 endpoint·upgrade 정책의 후속 승인.
7. [Mac host 조사](../decisions/mac-host-authorization-boundary.ko.md): 실제 read-only 결과, 도구 정의와 미확인 사항.
8. [M4 host-assisted 계획](host-assisted-delegation-m4.ko.md): mock·제품 receipt 구현과 남은 실제 host 검증 범위.
9. [Host-assisted Mock 계약](../decisions/host-assisted-mock-contracts.ko.md): 권장 세부 계약의 mock 구현 범위와 제품 적용 경계.
10. [제품 receipt 계약](../decisions/product-dispatch-receipts.ko.md)과 [직접 검증 기록](../verification/product-dispatch-receipts.ko.md): schema 20 CLI/DB 통합 및 실제 host 미검증 범위.
11. [Mac 실제 전송 시험 준비](mac-app-dispatch-trial.ko.md): 사용자가 확인할 대상표, 직접 승인 예시와 승인 이후 절차.

이 계획은 앞선 결정의 역할·실행 경계를 유지한다. 버전과 schema 변경은 해당 단계의 실제 diff와
migration 필요성을 확인한 뒤 정하며, 마일스톤 하나마다 버전을 올리지는 않는다.

## 진행 표

| ID | 범위 | 현재 상태 | 선행 조건 | 완료 증거 |
| --- | --- | --- | --- | --- |
| BATON-DEV-M0 | 현재 변경과 기존 결정 대조 | 읽기 전용 검토 완료 | 현재 로컬 파일 | 아래 발견 사항 및 확인 범위 |
| BATON-DEV-M1 | Identity, shift, endpoint 검사 보완 | 로컬 구현·전체 회귀 검증 완료 (unreleased) | BATON-DEV-M0 | 아래 직접 검증 결과 |
| BATON-DEV-M2 | 쓰기 계약, migration 준비, 가이드 정비 | D1/D2 승인; 로컬 구현·전체 검증 완료 (unreleased) | BATON-DEV-M1 및 D1/D2 | 아래 migration·가이드·격리 설치 결과 |
| BATON-DEV-M3 | Mac 기존 Codex 작업의 연결 기능과 사용자 승인 계약 확인 | 읽기 조사 기록 완료; 실제 대상·승인 확인 대기 | BATON-DEV-M1/BATON-DEV-M2 | Mac host 조사; 별도 대상 read/wait·전송은 미검증 |
| BATON-DEV-M4 | 단일기기 opt-in 위임·완료 확인 | Mock 및 제품 receipt 통합 검증 완료; 실제 host 대기 | BATON-DEV-M3 및 D4 | 전체 39종, 제품 receipt 16개; 실제 전달은 미검증 |
| BATON-DEV-M5 | 다중기기 executor 확장 | 후속 계획 | BATON-DEV-M4 및 D5 | 별도 계약, 두 기기 장애·복구 시험 |

단계는 위 순서로 진행한다. 필수 검사 실패 또는 결정 문서와 구현의 모순이 있으면 다음 단계로
넘어가지 않고 결과와 수정 범위를 기록한다. 계획된 활동이 끝나면 불필요한 추가 작업을 만들지 않는다.

## BATON-DEV-M0: 검토 기준과 현재 발견 사항

2026-10-05 검토에서 아래 여섯 사항을 정적 코드 분석으로 확인했다. 2026-10-07에는 현재 git 상태와
기존 계획을 다시 확인했다. 이는 새 기능 실행 시험이나 운영 DB 검증 결과가 아니다.

| ID | 우선순위 | 발견 사항 | 후속 단계 |
| --- | --- | --- | --- |
| F1 | P1 | 일부 CR reviewer 명령이 호출자 identity를 전달하지 않고 bound owner로 대체함 | BATON-DEV-M1 |
| F2 | P1 | 신규 `cr claim-review`에 stop/shift 만료 검사가 없음; v0.6.0부터 있던 누락 | BATON-DEV-M1 |
| F3 | P2 | `session-end` 후 재등록으로 reservation 중 endpoint 교체 금지 조건을 피할 수 있음 | BATON-DEV-M1 |
| F4 | P2 | 자동 CR revision handoff에 쓰기 선언이 없고, 기본 CR 경로는 보호된 `.baton/` 안에 있음 | BATON-DEV-M2 / D1 |
| F5 | P2 | 이전 multi-role 설명, identity fallback 설명 및 쓰기 경로 없는 수정 예시가 가이드에 남아 있음 | BATON-DEV-M2 |
| F6 | P2 | upgrade preflight가 active reservation 및 새로운 identity migration 충돌을 충분히 안내하지 않음 | BATON-DEV-M2 / D2 |

근거 코드: [CLI](../../../src/agents_baton/cli.py), [경계 모듈](../../../src/agents_baton/boundaries.py).
F1은 `assert_reviewer_action`과 그 호출부, F2는 `command_cr_claim_review`, F3은
`command_agent_session_end/set`, F4는 `command_cr_request_revision`, F6은
`command_upgrade_preflight`와 `inspect_project_migration`을 기준으로 수정 전 재확인한다.

인계된 schema 18 shell test 36개와 통합 시나리오 7개 통과는 이전 작업의 보고다. 이번 계획 작성에서
재실행하지 않았다. 직접 확인한 가이드 원본/번들 일치와 whitespace 검사는 기능 무결성 증거와 구분한다.

## BATON-DEV-M1: 실행 경계 보완

할 일:

1. 모든 reviewer-action 호출부에서 explicit identity, 환경변수/identity file, bound-owner fallback을
   동일한 순서로 해석한다. 다른 identity가 제출되면 owner로 덮어쓰지 않고 거부한다.
2. 신규 CR review claim의 transaction 안에서 global/role stop과 deadline을 검사한다. 이미 claim된
   작업의 late report 및 필요한 review release를 막지 않는다.
3. Endpoint 종료와 재등록을 함께 검토하여 active reservation을 유지한 채 주소를 교체하지 못하게 한다.
   동일 endpoint 갱신과 실제 교체는 구분하며, 자동 takeover는 추가하지 않는다.

완료 조건: 다른 identity의 CR 연산, stop/expiry 뒤 심사 claim, endpoint 종료 후 교체 및 stale token을
검증한다. 기존 milestone 조기 close, deadline-first, late completion과 같은 owner 재개가 유지되어야 한다.
최초 바인딩 경쟁 및 같은 identity의 handoff/CR claim 경쟁에서 active 업무가 중복되지 않는지도 확인한다.

## BATON-DEV-M2: 쓰기 계약과 업그레이드 준비

할 일:

1. D1을 먼저 확정한다. CR 본문과 managed frontmatter/DB를 구분하며 `.baton/` 전체 쓰기 허용으로
   문제를 해결하지 않는다. 자동 revision handoff가 실제 수정 권한을 설명할 수 있어야 한다.
2. 과거 미선언 handoff와 신규 read-only 선언을 어떻게 구분하고 재개할지 D2에서 정한다.
   과거 objective로 쓰기 권한을 추론하거나 자동 부여하지 않는다.
3. 기존 `project migrate --check`의 메모리 복사본 rehearsal을 업그레이드 사전 검사에 활용한다.
   Active reservation의 표시 및 READY 판정 범위를 문서와 구현에서 맞춘다.
4. Multi-role/workstream 설명, identity 우선순위, 수정 예시를 갱신하고 canonical/bundled guide를 동기화한다.

완료 조건: unique identity migration의 데이터 보존, role/agent 충돌 rollback, legacy 수정 작업의 재개
계약을 확인한다. CLI help, README, worker/planner/bootstrap/upgrade guide 사이의 모순을 해소한다.

## BATON-DEV-M3: 연결 기능과 승인 조건

초기 대상은 현재 Mac의 기존 Codex 작업 간 지시·완료 확인이다. 사용자가 2026-10-07에 D3를
확정했다. Codex CLI 및 다중기기 연동은 첫 범위에서 제외하고 BATON-DEV-M5의 후속 설계로 다룬다.
도구가 존재한다는 사실과 실제 해당 작업에서 호출 가능하다는 사실을 구분한다.

조사 항목:

1. 보내는 작업/받는 작업의 정확한 ID와 host, role, agent identity, authority DB 및 허용 workspace.
2. `send_message_to_thread`, `read_thread`, `wait_threads`의 실제 사용 가능 범위와 사용자 승인 조건.
3. 사용자가 보내는 작업에서 직접 승인한 범위와, 다른 작업이 단순 전달한 승인 주장 사이의 차이.
4. Host acceptance, receiver claim, completion report 및 evidence acceptance를 확인하는 경로.
5. 도구 거부, stale endpoint, shift 만료 및 전달 실패의 fallback.

완료 조건: 지원된 사실, 미확인 가설, 사용자 설정을 분리한 결정 기록을 남긴다. 승인 전달 전용 API나
credential이 있다고 추정하지 않는다. 권한 우회와 승인 절차 비활성화는 대상에서 제외한다.
실제 메시지 전송이나 시험 작업 시작은 별도 지정된 격리 대상과 직접 사용자 승인 아래에서만 진행한다.

## BATON-DEV-M4: 단일기기 선택적 자동 위임

D4의 mock 및 제품 receipt 계약을 확정하고 로컬 구현·검증했다. 실제 host 연동에 적용할 흐름은 다음과 같다.

[Manager/client 초안](manager-client-architecture.ko.md)은 책임 분리를 제안한다. 별도 상시 server를
첫 Mac 연동의 필수 조건으로 두지 않으며, 실제 배치와 승인 계약은 아직 미결정이다.

```text
등록된 ready handoff
  -> authority DB에서 role/identity/dependency/Gate/shift 재확인
  -> 승인된 기존 작업에 handoff ID 전달
  -> 수신 작업이 계약을 읽고 claim
  -> evidence와 결과 보고
  -> 읽기 도구와 Baton 기록으로 완료 확인
  -> 필요한 검증/승인 후 후속 handoff
```

메시지는 wake-up 힌트다. 전달 성공 또는 host 작업 종료만으로 `finish`, Gate release, milestone close를
기록하지 않는다. 완료 확인은 읽기 경로를 우선 사용하여 회신 메시지 권한을 불필요하게 요구하지 않는다.
승인 부재나 전달 실패 시 작업은 Baton에 남기고 기존 `wait/watch` 경로를 사용한다.

완료 조건: 중복 알림, ACK 소실, claim 전/후 crash, token 불일치, 바쁜 수신자, stop/deadline,
late report 및 사용자 중단을 격리 환경에서 검증한다. 불필요한 반복 메시지나 모델 호출을 만들지 않는다.
검증 증거가 부족하면 다음 업무 실행과 milestone 완료를 승인하지 않는다.

## BATON-DEV-M5: 다중기기 확장

[기존 executor 초안](minimal-multi-device-executor.ko.md)을 이어서 사용한다. D5를 확정하기 전에는
gateway/relay, 원격 실행, DB 이동이나 복제를 구현하지 않는다.

완료 조건: 단일 authority, 제한된 원격 연산, 인증/권한, workspace 경계, receipt 중복 제거,
partition/authority 장애 복구와 old-process stop 확인을 두 기기에서 검증한다. SQLite 파일을 네트워크
공유하거나 독립된 두 workflow DB를 동시에 쓰는 구조로 실행 점유를 보장하지 않는다.

## 구현 전에 남은 결정

| ID | 결정할 내용 | 필요한 시점 | 현재 상태 |
| --- | --- | --- | --- |
| D1 | CR 본문 보강에 대한 제한적 수정 권한과 자동 revision handoff의 선언 방식 | BATON-DEV-M2 | Accepted: 위임 안전 계약 |
| D2 | Legacy handoff 쓰기 계약 재선언 절차, reservation drain 및 preflight READY 범위 | BATON-DEV-M2 | Accepted: 위임 안전 계약 |
| D3 | 최초 대상은 현재 Mac의 기존 Codex 작업 간 지시·완료 확인; CLI/다중기기는 후속 범위 | BATON-DEV-M3 | 사용자 확정 (2026-10-07) |
| D4 | Opt-in 설정, adapter 위치/인터페이스, 승인 근거와 실행 receipt 저장 계약 | BATON-DEV-M4 | 제품 CLI/receipt/migration 계약·검증 완료; 실제 host 승인·token lifecycle은 후속 |
| D5 | Authority device, gateway 인증/권한, 원격 workspace와 partition 복구 | BATON-DEV-M5 | 후속 결정 |

각 결정은 별도 decision record로 확정한 뒤 해당 마일스톤에 연결한다. 사양이 없는 항목을 편의상
구현하지 않는다. Schema 17에서 보류한 planner review queue, scheduler, 자동 시간 연장 등은
이 계획으로 승인된 기능이 되지 않는다.

상위 프로젝트의 하위 프로젝트 관리에 필요한 식별·authority 선택·권한 비상속은 D5의 후속
구체화 항목이다. 현재 작업에 server/client 구현이나 프로젝트 DB 병합을 포함하지 않는다.

## 검증과 결과 기록

- 소스만 임시 디렉터리로 복사하고 `.git`, `.baton`, 기존 가상환경 및 운영 파일을 제외한다.
- 별도 가상환경과 임시 DB를 사용하며 Baton identity/DB/token 환경변수를 비운다.
- BATON-DEV-M1/BATON-DEV-M2는 `tests/role-boundaries.py`, `tests/shift.sh`, `tests/milestone-shift.sh`, migration 관련 검사를
  변경 위험에 맞게 실행한다. 기존 assertion의 단순 실패 여부만으로 다른 실패 원인을 숨기지 않는다.
- BATON-DEV-M3/BATON-DEV-M4는 먼저 mock host adapter로 검사한다. 실제 시험은 지정된 격리 작업과 승인 범위 안에서 진행한다.
- 문서만 수정할 때 기능 테스트를 실행하지 않는다. 코드 변경 뒤에는 직접 실행 결과와 인계 정보를 구분한다.
- 단계 완료 시 이 문서의 상태표, 해당 decision/plan, 검사 결과와 남은 항목을 갱신한다.
- 배포 직전에 구현과 CLI help/README/bundled guide의 gap을 다시 검사한다. 운영 migration,
  설치 교체, commit/push/tag/release는 해당 시점의 사용자 지시에 따라 별도로 진행한다.

### 현재 결과

- BATON-DEV-M0 읽기 전용 검토와 본 계획 작성 완료.
- D3 확정: 첫 자동 위임 범위는 현재 Mac의 기존 Codex 작업 간 연동.
- BATON-DEV-M1/M2를 로컬 dev4/schema 19로 구현하고 아래 선택 회귀 및 전체 격리 검증을 완료했다.
- BATON-DEV-M3의 읽기 전용 도구 조사와 승인 경계 기록을 완료했다. 별도 시험 대상의 실제 read/wait와
  메시지 전송은 미검증이며 대상 지정·직접 전송 승인 확인이 남았다.
- BATON-DEV-M4의 mock 계약·prototype 검증 후, 사용자 지시로 제품 receipt 통합을 dev5/schema 20으로
  구현하고 전체 격리 39종을 검증했다. 운영 DB·설치본은 변경하지 않았다.
- 다음 단계: 실제 시험 대상/전송 승인과 App token/turn lifecycle 계약을 확인한 뒤 실제 연동 시험.
  Source/DB bookkeeping 완료를 M4 실제 전송 완료로 해석하지 않는다. M5는 미완료다.

### 1차 직접 검증 결과 (2026-10-07)

- 소스 복사본 `/tmp/baton-dev4.ZO5zhC/source`, 별도 venv의 Python 3.12.7을 사용했다.
  `.git`, `.baton`, 기존 venv와 build 출력은 제외하고 DB/identity/token/workspace 환경변수를 제거했다.
- `bash tests/role-boundaries.sh`: 16개 integration 시나리오 통과. 서로 다른 identity,
  stop/expiry 이후 신규 심사 및 미claim 결정 거부, 늦은 결정/release, 예약 중 endpoint 종료/교체,
  legacy 재선언, CR 본문 권한, 읽기 전용 preflight, schema 17/18 migration, 동시 바인딩·점유·claim을 검사했다.
- 추가 통과: `cr-flow.sh`, `migrate.sh`, `project-migrate.sh`, `shift.sh`, `milestone-shift.sh`,
  `rc4-operations.sh`, `workstream-routing.sh`, `help.sh`, `guides.sh` (총 10종 shell 검사).
- Migration 검사는 workflow 보존, 충돌 rollback, 구버전부터의 migration 및 과거 미선언 작업의
  명시적 read-only 재선언 후 claim을 확인했다. 버전 이력 없는 DB의 재검사를 위해 migration 19
  테이블 생성을 멱등적으로 유지한다. 과거 migration 1~18은 수정하지 않았다.
- 초기 테스트 fixture의 timestamp 형식·구버전 전환 순서와 author identity 혼용을 수정한 후 재검증했다.
  과거 작업 자동 claim을 기대하던 fixture는 승인된 명시적 재선언 흐름을 검증하도록 바꿨다.
- Canonical/bundled guide 일치와 `git diff --check`를 확인했다. 1차 검증에서는 전체 36종 suite,
  pipx 설치 lifecycle, 실제 Codex 메시지 전송과 다중기기 시험을 실행하지 않았다.
- 운영 DB 접근/migration, 설치본 교체, 실제 agent 작업 시작·중단, commit/push/tag는 수행하지 않았다.
  이전 작업에서 인계된 테스트 결과와 위 직접 실행 결과를 구분한다.

### 2차 전체 격리 검증 결과 (2026-10-07)

- 사용자가 로컬 agent 작업 종료를 알리고 필요한 테스트 실행을 승인한 뒤 검증 범위를 넓혔다.
  운영 DB와 전역 설치본은 여전히 검증 대상에서 제외했다.
- 환경: macOS 26.7.1, Python 3.12.7, pipx 1.17.1. 소스 복사본은
  `/tmp/baton-dev4-full.TwvVaj/source`, venv와 HOME/TMPDIR/pipx 경로도 같은 임시 루트에 격리했다.
  `.git`, `.baton`, 기존 venv와 build 출력은 복사하지 않았다. `env -i`로 기존 identity/DB/token
  환경변수를 제거하고 `PIP_NO_INDEX=1` 및 `PIP_CONFIG_FILE=/dev/null`로 외부 다운로드를 막았다.
- `tests/*.sh` 36종을 순차 실행했다. 최초 실행은 35개 통과, 1개 실패였다.
  `plan-revision.sh`의 CR 제출은 기본 identity `backend`, 후속 claim은 `backend-main`을 사용했다.
  제출에도 `--claimed-by backend-main`을 명시하여 책임 agent 계약에 맞춘 뒤 전체를 재실행했고,
  최종 결과는 **36개 통과, 실패 0개**였다. 제품의 identity 검사를 완화하지 않았다.
- `pipx-install.sh`, `project-root.sh`, `rc5-evidence-outcomes.sh`에 남아 있던 schema 18 기대값을
  현재 schema 19로 갱신했다. 이번 추가 검증에서 제품 소스는 변경하지 않았다.
- `role-boundaries.sh`에 포함된 16개 integration 시나리오도 통과했다. Migration 보존·충돌 rollback,
  같은 DB의 동시 바인딩·실행 점유·claim, CR identity와 shift 경계, 선언 경로와 CR 본문 권한을 검사했다.
  `multi-project.sh`는 독립 프로젝트 DB, stop 상태와 동시 waiter의 분리를 확인했다.
- 격리 pipx 검사에서 로컬 wheel 설치, bundled guide 제공, legacy 디렉터리 DB migration,
  패키지 교체 후 DB/sentinel 보존, 제거 후 두 프로젝트의 DB/marker 보존을 확인했다.
  패키지 교체는 같은 schema의 임시 버전 `9999.0.0`으로 수행한 lifecycle 시험이며,
  GitHub 배포 버전 간 실제 업그레이드 시험과는 구분한다. 구 schema migration은 별도 suite에서 검사했다.
- 소스 복사본 `compileall`, canonical/bundled guide 일치 검사 및 원본 `git diff --check`도 통과했다.
  Shell별 로그는 `/tmp/baton-dev4-full.TwvVaj/logs/`에 남겼다.
- 실제 Codex 메시지 승인·전달, 다중기기 gateway, OS 파일 접근 차단, 독립 DB 간 중복 실행 방지는
  검증하지 않았다. 다른 OS/Python 버전 호환성이나 stable 배포 준비 완료를 이 결과만으로 선언하지 않는다.
- 운영 DB 접근/migration, 전역 설치 교체, 실제 agent 작업 시작·중단/메시지 전송,
  commit/push/tag/release는 수행하지 않았다. BATON-DEV-M3~M5의 남은 범위는 변경하지 않는다.

### 다중기기 검증 준비용 local 예제

사용자 승인으로 두 local client process와 단일 임시 authority DB를 사용하는 재실행 예제를 추가했다.
[구성과 실행 기록](../verification/two-client-example.ko.md)을 참고한다. 같은 DB의 점유·claim 경쟁,
client 종료 후 명시적 reconciliation, token 갱신 및 shift 경계를 검증하는 첫 단계다.
새 예제는 3회 실행하여 매번 10개 검사를 통과했다. 제품 소스나 schema는 변경하지 않았다.
이는 gateway 구현, 실제 두 기기 시험 또는 BATON-DEV-M3~M5 완료가 아니다.
앞선 36종 전체 suite 결과와 새 예제의 직접 실행 결과는 각각 구분하여 기록한다.

### 로컬 commit 준비 재검증 (2026-10-13)

[Dev4 체크포인트 범위와 결과](../verification/dev4-checkpoint.ko.md)를 기록했다.
새 격리 소스/venv에서 two-client 예제를 포함한 전체 37종 shell 검사를 다시 실행하여 모두 통과했다.
운영 DB·설치본과 원격 저장소는 변경하지 않았으며, 실제 host 연동 조사는 BATON-DEV-M3에 남아 있다.

### BATON-DEV-M3 직접 조사 (2026-10-13)

현재 도구 정의와 read-only 호출을 대조했다. 동적 `codex_app` 목록 경로는 사용 불가였고,
MCP 목록과 현재 local 작업 read는 성공했다. Self-wait는 명시적으로 거부됐으므로 다른 대상의
wait 결과로 일반화하지 않는다. 전송/승인 수용은 도구 정의만 확인하고 실행하지 않았다.
외부 문서 검색, 운영 DB 접근, 기능 테스트, 설치 교체, 실제 메시지 전송·작업 생성/시작/중단은 하지 않았다.
기록과 후속 결정은 위 Mac host 조사 및 M4 초안에 연결한다. 문서만 바뀌었으므로 기능 테스트를 실행하지 않는다.

### BATON-DEV-M4 Mock 구현·검증 (2026-10-13)

후속 사용자 지시로 권장 mock 계약 v1을 확정하고 현재 workspace에서 구현·검증했다.
[실행 방법과 결과](../verification/host-assisted-mock.ko.md)를 참고한다. 최종 집중 20개,
관련 역할 경계 16개가 통과했고 demo의 중복 요청은 host callback 한 번만 발생했다.
Claim/finish에는 실제 CLI를 사용하지만 host callback과 승인, 단계별 crash는 모의 처리한다.
운영 DB·설치본·제품 schema/버전은 그대로이며 실제 App 전송이나 새로운 작업 생성은 하지 않았다.

### 제품 Receipt 통합 (2026-10-13)

검증된 mock은 `54f7e4c`로 커밋했다. 제품 통합은 별도 로컬 dev5/schema 20으로 진행했으며,
[제품 실행 기록](../verification/product-dispatch-receipts.ko.md)에 migration·legacy notify·capacity·guide
검증을 기록했다. 최종 전체 39종 통과. 실제 App 전송·운영 migration·설치·push/tag는 하지 않았다.

2026-10-14 제품 통합을 `d650b19`로 커밋했다. 코드·테스트는 위 검증 복사본과 일치하며 기능 테스트를
재실행하지 않았다. [실제 전송 준비](mac-app-dispatch-trial.ko.md)는 정확한 대상·승인 범위 확정이 남았다.
후속 사용자 지시로 전송 전 사용자 재확인 gate를 제거했다. 에이전트가 전송·완료 확인을 담당하며
[실행 가이드](../guides/mac-app-dispatch-validation.ko.md)의 host 승인·범위 검사는 유지한다.
