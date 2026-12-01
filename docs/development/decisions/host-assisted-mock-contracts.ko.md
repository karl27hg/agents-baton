# Host-assisted Mock 계약 v1

## 상태와 승인 범위

- 상태: Accepted for mock implementation
- 결정일: 2026-10-13
- 승인: 현재 workspace에서 mock 검증을 진행하고 세부 계약은 권장안으로 정리·구현·기록한다.
- 단계: BATON-DEV-M4의 mock-first 부분. 실제 host 전송, 운영 DB, 설치본 교체·배포는 제외한다.
- 제품 기준은 `0.7.0.dev4` / schema 19를 유지한다. 이번 prototype은 개발 예제이며 설치된 CLI 기능이 아니다.

선행: [M4 초안](../plans/host-assisted-delegation-m4.ko.md),
[Mac host 조사](mac-host-authorization-boundary.ko.md),
[위임 안전 계약](delegation-safety-contracts.ko.md).

## 권장 세부 계약

1. Opt-in은 기본 off이며 한 authority의 handoff/attempt, sender role/agent, receiver role/agent,
   local endpoint와 reservation generation에 한정한다. 첫 coordinator는 `handoff.register` 권한을
   가진 역할로 제한한다. worker 간 기존 수동 notify는 변경하지 않는다.
2. 승인 reference는 감사용 label이지 credential이 아니다. Mock은 별도의 simulated-direct-user
   승인 객체를 매 준비·전송 재확인에 요구한다. Forwarded-agent 승인과 opt-in reference만으로는
   준비하지 않는다. 실제 인간 승인 provenance는 실제 App 도구의 조건을 그대로 적용해야 한다.
3. Sender와 receiver는 각각 등록된 책임 identity와 명시적 reservation을 사용한다. Sender 연산은
   matching token으로 검사하고 receiver의 claim/report는 기존 Baton CLI가 검사한다.
   Token은 메모리에서 유지하고 prompt/envelope/receipt/event/report에 넣지 않는다.
   프로토타입 재개는 같은 sandbox authority와 보존된 token으로만 한다. Token 유실·실제 App
   turn/process lifecycle 자동 복구를 구현했다고 주장하지 않는다.
4. Receipt와 opt-in은 **같은 임시 authority SQLite DB**에 durable하게 둔다. 개발용
   `mock_*` 테이블은 이 예제만 사용하며 schema migration 또는 설치 패키지에는 추가하지 않는다.
   DB를 받는 CLI 옵션은 만들지 않고 매 실행 새 임시 DB를 생성하여 기본 실행 경로에서 운영 DB를 사용하지 않는다.
   Python 코드의 임의 변경·직접 DB 접근을 차단하는 보안 경계는 아니다.
   제품 도입 시 별도 append-only migration과 권한·audit 통합을 확정해야 한다.
5. Receipt는 `(job_id, attempt)`당 하나다. Host 전송 전 `pending`을 commit하고,
   `host_accepted`, `rejected`, `unknown`을 구분한다. 모든 결과에서 같은 attempt의 자동 재전송을
   금지한다. Pending/unknown은 reconciliation 대상이며 timer만으로 성공/실패·재점유를 추정하지 않는다.
6. 같은 결과의 반복 보고는 멱등적이다. 확정 결과를 다른 값으로 덮어쓰지 않는다. Unknown의
   명시적 reconciliation은 권한 있는 같은 sender identity와 사유를 요구하고 기록만 수정한다.
   사유는 operator assertion이며 실제 전송 증명이 아니다. 재전송·claim·finish를 수행하지 않는다.
7. Prepare와 host callback 직전에는 authority/attempt/identity/endpoint/generation, 선언 경로,
   CR integrity, 현재 open 상태·capacity, stop과 finite shift·milestone을 재확인한다.
   Host snapshot도 local/idle/동일 endpoint여야 한다. Snapshot과 실제 host 동작을 원자적으로
   묶을 수는 없으며 마지막 race는 mock의 busy rejection으로 시험한다.
8. Host accepted 후 DB 기록에 실패하거나 coordinator가 죽으면 receipt를 pending으로 남긴다.
   재시작은 기존 receipt를 반환하고 자동 재전송하지 않는다. Shift가 종료된 후에도 실제 host
   결과 기록과 기존 claim의 늦은 보고는 허용하며 신규 지시는 허용하지 않는다.
9. Host final/idle은 업무 완료가 아니다. Status는 같은 attempt·책임 agent의 finished/evidence가
   있는지 기계적으로 보고할 뿐 evidence를 승인하지 않는다. 별도 validation handoff/Gate/CR와
   planner milestone close는 기존 권한 주체만 수행한다.
10. DB·host·승인 불명확, busy, stale generation, token 불일치, stop/deadline이면 전송하지 않는다.
    실제 transport는 구현하지 않으며 새 작업 생성, 권한 우회, 자동 shift 연장도 하지 않는다.

## 검증과 제품 도입 경계

현재 checkout의 Python 소스와 실제 Baton CLI/helper를 사용하고 DB·HOME·TMPDIR만 임시 경로에 둔다.
Fixture만 새 authority를 만들며 mock endpoint는 실제 App thread가 아니다. Mock schema/version과
생성 출력에는 `mock_only`를 명시한다. 실제 사람이 승인했거나 메시지가 전달됐다는 증거로 재사용하지 않는다.

동시 coordinator, 중복 전달, opt-in/승인·권한 실패, busy/endpoint/generation/shift 변화,
claim 전후 crash, accepted 뒤 crash·ACK 유실, token 재개와 late report, 완료 오인 방지를 검사한다.
실제 callback/OS process/네트워크 장애·인증·approval 수용, 독립 DB fencing과 파일 접근 차단은 미검증이다.

Prototype의 상태 머신과 테스트는 M4 제품 adapter를 설계할 근거이지 production rollout 승인이 아니다.
제품 opt-in/receipt schema, legacy notify와의 중복 방지 통합, App token 보존 경로와 실제 대상 승인·검증은
후속 결정에 남긴다. 이를 검증되지 않은 API 호출이나 `.baton/` 운영 DB 변경으로 대신하지 않는다.
