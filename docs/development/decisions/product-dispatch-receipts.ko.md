# 제품 Dispatch Receipt 통합 계약

- 상태: Accepted for local implementation
- 결정일: 2026-10-13
- 승인: 검증된 mock을 커밋하고 제품 receipt 통합을 권장안으로 진행한다.
- 기준: `54f7e4c`, `0.7.0.dev4` / schema 19. 구현은 unreleased `0.7.0.dev5` / schema 20.
- 범위: 프로젝트 로컬 CLI/DB 통합과 임시 DB 검사. 실제 App 전송·운영 migration·설치·배포는 제외한다.

## 결정

1. Append-only migration 20으로 `dispatch_scopes`, `dispatch_receipts`, `dispatch_events`를 추가한다.
   기존 workflow와 identity, declaration, notification 및 audit를 삭제·재배정하지 않는다.
   `handoff_notifications`에는 nullable `dispatch_receipt_id`를 추가해 호환 projection을 연결한다.
   개발 예제의 `mock_*` 테이블을 운영 schema로 승격하거나 import하지 않는다.
2. `dispatch configure/prepare/begin/record/status`를 제공한다. 기본 off, 한 job/attempt의 local
   recipient endpoint·identity·reservation generation에만 opt-in한다. Mutating caller는
   `handoff.register`, 자신의 책임 identity·active endpoint·matching execution token을 요구한다.
   Receiver도 active reservation이 필요하다. 수동 notify의 no-slot 호환 경로는 유지한다.
3. 승인 reference는 audit label이다. JSON이나 reference를 실제 App 승인으로 변환하지 않는다.
   CLI는 App 도구를 호출하지 않는다. Host caller는 실제 전송 시 직접 사용자 승인과 실제 endpoint,
   host idle을 확인한다. `--host-state`는 caller assertion이며 App 검증을 대체하지 않는다.
4. Prepare는 `(job_id, attempt)`당 receipt 하나를 `prepared`로 commit한다. Begin은 현재 상태를
   재검사한 뒤 정확히 한 번 `sending`으로 전환한다. Begin이 실패하거나 이미 sending이면
   host callback을 실행하지 않는다. 두 SQL commit 사이 및 host send와 DB record 사이는 원자적이지 않다.
5. `sending -> host_accepted/rejected/unknown`. Prepared는 확인된 미전송 사유로 rejected 처리만
   가능하다. Unknown의 명시적 reconciliation은 같은 sender identity와 사유를 요구한다.
   동일 결과·reference·reason의 반복 보고는 멱등적이며 확정 결과 덮어쓰기와 자동 재전송은 금지한다.
   Prepared/sending crash는 미확정 기록으로 유지하며 timer로 성공/실패·takeover를 추정하지 않는다.
6. Configure/prepare/begin과 legacy notify mutation이 같은 immediate transaction 경계를 사용한다.
   Existing successful notify는 새 prepare를 막고, receipt가 있으면 legacy record/retry를 막는다.
   Candidate에는 dispatch 상태를 표시해 host caller가 별도 wake-up을 하지 않도록 한다.
   Host accepted 기록은 legacy sent row와 같은 transaction에서 연결하며 notify status/list/observation
   호환성을 유지한다. 실패·unknown은 명시적 receipt 기록과 wait/watch fallback으로 관리한다.
7. Configure는 identity/endpoint와 active 점유를 검증하며 아직 blocked인 작업의 opt-in도 설정할 수 있다.
   신규 prepare/begin은 sender와 target의 stop·finite shift, job/attempt, dependency/Gate, milestone,
   identity, CR/write 계약, workload, endpoint/session 및 generation을 확인한다. 늦은 결과 record는
   실제 전달 사실을 보존하므로 deadline/stop 뒤에도 가능하다. Claim/report는 기존 CLI가 검사한다.
8. Status의 completion_reported는 해당 attempt·receiver의 finished/evidence 유무만 나타낸다.
   Prepared/sending/unknown 및 host_accepted지만 open/unclaimed인 handoff는 receiver capacity를 고정한다.
   다른 handoff/CR claim·peer 후보는 보류하고 next/watch도 해당 작업을 선택한다. 기존에 실제 busy인
   receiver로는 준비할 수 없으며, 아직 시작하지 않은 opt-in 할당의 CR-priority보다 이 할당을 우선한다.
   Evidence 승인, Gate release, CR 결정, milestone close 및 다음 작업 자동 실행은 수행하지 않는다.
9. Token은 CLI envelope, receipt, event, message-ref/approval-ref/reason에 넣지 않는다. 현재 active
   reservation token을 metadata에 포함하면 거부한다. 이는 모든 비밀값을 탐지하는 DLP가 아니다.
   Token 유지·실제 App turn/process lifecycle은 host integration에서 별도로 검증한다.
    Prepared/sending/unknown receipt는 두 역할의 점유 해제·재점유·boundary/session 종료와
    upgrade/migration을 막는다. 먼저 전송 사실을 확인해 record/reconcile하고 실제 process stop을 확인한다.
10. Scope/receipt는 같은 DB에 한정된다. Envelope의 authority_db 경로는 local routing locator이지
    project identity나 원격 credential이 아니다. Copy된 독립 DB, OS 파일 접근, 원격 인증, 실제
    send exactly-once 및 human approval provenance는 이 통합으로 보장하지 않는다.

## 검증·문서

Schema 19→20 데이터 보존·rollback, 구버전 migration, 동시 prepare/begin·legacy notify 경쟁,
stop/shift/endpoint/generation race, unknown/crash·late record, idempotence와 token 미노출을 검사한다.
공개 README·help·worker/planner/bootstrap/upgrade/schema와 bundled guides를 실제 CLI에 맞춘다.
배포 전 전체 회귀와 설치 lifecycle 및 실제 host 시험은 별도 승인과 증거가 필요하다.
