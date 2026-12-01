# 제품 Dispatch Receipt 통합 검증

## 기준과 결과

- 작성일: 2026-10-13
- 선행 commit: `54f7e4c` (검증된 mock·M3/M4 조사 기록), branch `codex/dev4-checkpoint`
- 이번 제품 소스: unreleased `0.7.0.dev5`, schema 20; 설치본·운영 DB·main은 변경하지 않았다.
- 계약: [제품 receipt 결정](../decisions/product-dispatch-receipts.ko.md)
- 사용법: [Dispatch 가이드](../../dispatch.md), `baton help dispatch`, `baton guide show dispatch`
- 상태: 로컬 CLI/DB 통합 및 격리 회귀 검증 완료. 실제 App 전송·승인·turn/process lifecycle은 미검증.

## 구현 범위

1. Migration 20: default-off scopes, unique job/attempt receipts, append-only events, nullable legacy link.
   기존 workflow·endpoint·declaration·audit를 보존하며 table-name/PK/unique 충돌은 대체하지 않고 거부한다.
2. Configure/prepare/begin/record/status: 권한·identity·token·endpoint/generation 및 현재 workflow 검사.
   Prepare는 전송 권한이 아니며 begin은 prepared를 sending으로 한 번만 전환한다.
3. 늦은 host facts와 explicit unknown reconciliation, 동일 결과의 멱등성, immutable final result.
   타이머·host final로 성공/실패·finish를 추정하지 않고 자동 재전송하지 않는다.
4. Legacy notify와 같은 immediate transaction에서 경쟁을 검사한다. Accepted는 sent notification과
   같은 transaction으로 연결하고 record/retry의 이중 경로를 막는다.
5. Unresolved receipt는 두 role의 점유 해제/재점유·boundary/endpoint 변경과 upgrade/migration을 막는다.
   Sender token 유실이나 실제 process stop을 자동 복구하지 않는다.
6. Receiver capacity를 준비·전송·unknown 및 accepted-but-unclaimed 작업에 고정한다.
   다른 handoff/CR claim과 peer 후보는 보류하며 next/watch가 이 작업을 선택하도록 한다.
7. Receipt status와 baton-report audit/summary 제공. Completion은 기계적 보고 상태이며 evidence 승인,
   validation/Gate/CR 결정과 milestone close는 기존 권한 workflow로 유지한다.
8. Canonical README, bootstrap/worker/planner/upgrade/schema 및 새 dispatch 가이드를 실제 구현과 맞췄다.
   Bundled guide와 help·guide list를 동기화하고 한국어 schema 목록의 오래된 중복 migration을 수정했다.

## 직접 검증 (2026-10-13)

- Python 3.12.7, macOS 26.7.1. 소스 복사본 `/tmp/baton-dev5.YbdHW9/source`와 별도 venv,
  HOME/TMPDIR/pipx 경로를 사용했다. `.git`, `.baton`, 기존 venv/build와 check_crs 자료는 제외했다.
- `env -i`로 이전 DB/identity/token 환경을 비우고 `PIP_NO_INDEX=1`로 외부 다운로드 없이 실행했다.
- 제품 receipt 집중 검사 최초 13개 중 migration fixture 1개가 실패했다. 신 binary로 old schema에서
  stop을 호출한 순서를 수정했다. 실제 업그레이드도 old compatible binary로 stop/drain한 뒤 교체한다.
- 이후 receipt 초기 15개가 통과했고, 전체 첫 검사에서 guide/help 기대값 2개가 실패했다.
  Dev5 header와 추가 dispatch guide 목록을 반영한 후 전체 39종이 통과했다.
- 추가 검토에서 미확정/미claim receipt와 다른 업무 claim이 교차할 수 있음을 발견해 capacity,
  next/watch 및 후보 필터를 보강했다. 보강한 최종 소스로 **39종 shell 검사 모두 통과, 실패 0종**.
- 전체 suite에는 **제품 receipt 16개**, **mock 20개**, **role-boundaries 16개** 시나리오가 포함된다.
  제품 receipt 검사에서 migration 19→20 보존·충돌 rollback, 동시 prepare/begin·legacy 경쟁,
  token 미노출, shift/busy/CR/write/Gate 검사, late facts, capacity pin과 audit를 확인했다.
- Pipx 검사도 통과했다: 로컬 wheel 설치, dispatch guide 제공, 합성 버전 교체, 제거 후 소비자 DB 보존.
  합성 버전 교체는 같은 schema의 9999.0.0 wheel이며 실제 GitHub 버전 간 업그레이드와 구분한다.
- 로그는 `/tmp/baton-dev5.YbdHW9/logs/`에 있으며 임시 파일의 영구 보관을 가정하지 않는다.
  소스 복사본의 Python compileall, canonical/bundled guide 일치 및 whitespace 검사를 확인한다.

## 실제 적용 전 조건

- 2026-10-13 검증 당시 receipt 통합은 미커밋이었다. 2026-10-14 사용자 지시로 `d650b19`에 커밋했다.
  현재 코드·테스트가 검증 복사본과 일치함을 확인했으며 기능 테스트는 재실행하지 않았다.
  Push·tag·설치·실제 App 전송은 하지 않았다. [실제 시험 준비](../plans/mac-app-dispatch-trial.ko.md)는 승인 대기다.
- 배포 전 문서/guide gap 재검토와 배포 승인이 필요하다. 운영 DB는 이전 executable로 stop/drain,
  unresolved receipt 확인·reconciliation, process stop 확인·release, backup/preflight, software 교체,
  명시적 migrate/check, AGENTS.md 재검토 및 명시적 resume 순서로 진행한다.
- 실제 기존 Mac sender/receiver와 direct human approval을 정해 전달·read/wait·busy race·token 보존을 검증한다.
- Authority_db는 locator이며 signed identity가 아니다. CLI reference/host-state는 assertion이지 App approval이 아니다.
  같은 DB의 cooperative guard를 OS sandbox, independent-DB fencing 또는 physical exactly-once로 해석하지 않는다.
- 실제 전송, daemon/server, remote executor, 상위·하위 프로젝트 gateway 및 M5는 아직 구현하지 않았다.
