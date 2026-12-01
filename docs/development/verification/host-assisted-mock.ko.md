# Host-assisted Mock 구현·검증 기록

## 범위

- 작성일: 2026-10-13
- 단계: BATON-DEV-M4 mock-first 검증 완료; 실제 App 연동과 제품 adapter 도입은 미완료
- 계약: [Mock 계약 v1](../decisions/host-assisted-mock-contracts.ko.md)
- 구현: [개발 예제](../../../examples/host_assisted_mock.py)
- 검사: [집중 시나리오](../../../tests/host-assisted-mock.py),
  [shell 진입점](../../../tests/host-assisted-mock.sh)
- 제품 소스 버전/schema는 `0.7.0.dev4` / 19를 유지한다. 새 예제는 설치 패키지의 CLI 기능이 아니다.

현재 workspace `/Users/hantaekyu/Workspace/dev/codex/baton`의 소스를 직접 사용했다.
별도 checkout/worktree를 만들지 않았으며 예제가 DB·HOME·TMPDIR를 매번 임시 경로에 만든다.
기존 DB를 입력받는 실행 옵션이 없고 `.baton/` 운영 자료에는 접근하지 않는다.

## 재실행

체크아웃 루트에서 실행한다. 추가 dependency나 pipx 설치가 필요 없다.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 examples/host_assisted_mock.py
```

전체 집중 검사는 다음 명령이다.

```bash
bash tests/host-assisted-mock.sh
```

제품에 제공된 명령을 이용하는 demo는 opt-in → durable pending → mock callback → 결과 기록 →
실제 CLI claim/finish 순서다. Coordinator의 상태 머신은 개발용 Python 코드이며 새로운 Baton
CLI 명령을 추가한 것이 아니다. Mock은 정상/거부/ACK 유실 및 단계별 crash fault를 주입한다.
실행 결과와 envelope에는 `mock_only: true`를 표시한다.

## 상태 전이와 내구성

```text
승인·opt-in·현재 workflow·identity·reservation·endpoint·shift 검사
  -> authority DB에 pending receipt commit (job/attempt당 하나)
  -> callback 직전 현재 상태 재검사
  -> mock host callback
  -> host_accepted / rejected / unknown

준비 후 crash 또는 전송 후 결과 기록 전 crash
  -> pending 유지 -> 재개 시 기존 receipt 반환, 재전송 없음

ACK 유실
  -> unknown 유지 -> 권한·token·사유를 확인한 명시적 reconciliation
```

같은 결과의 반복 기록은 멱등적이고, 확정 결과를 다른 값으로 덮어쓰지 않는다.
실패·불명확 상태를 timer나 host final로 성공 처리하지 않는다. 재전송은 구현하지 않았으며
같은 attempt의 거부 결과에도 기본 wait/watch fallback을 사용해야 한다.

Mock의 opt-in/receipt/event는 같은 임시 authority DB의 `mock_*` 테이블에 저장한다.
Coordinator 객체를 다시 생성해도 기록이 보존되는 것을 확인했다. 실제 OS coordinator process kill이나
전원 장애 실험은 아니며 fault injection이다. Tokens도 기존 sandbox 메모리에 보존한 상태로 재개한다.
Temp DB는 예제/검사 종료 시 삭제하므로 운영 이력 보관이나 실사용 DB 복구 실험이 아니다.

## 검증한 시나리오

| 항목 | 직접 결과 |
| --- | --- |
| Default off·disable, 승인 없음·forwarded-agent 승인 | Receipt 준비/전송 거부 |
| 다른 authority·sender identity/권한·receiver endpoint | 거부; host callback 없음 |
| 점유 없음·세대 변경·sender token 및 receiver의 이전 token | Prepare/claim 거부; role identity 유지 |
| Host active 및 receiver의 handoff/CR 심사 busy | 전송하지 않음 |
| Sender role stop | 신규 전송 거부; 기존 receipt의 늦은 결과 기록 허용 |
| Callback 직전 host busy race | Mock host가 거부; 실제 App의 race 보장은 미검증 |
| Prepare 이후 stop/endpoint 변경 | 재검사에서 거부; callback 없음 |
| Deadline·finite shift 없음·inactive milestone | 전송하지 않음 |
| Dependency/Gate 대기 및 변경된 write declaration | 거부; 실제 권한 담당자의 Gate release 뒤에만 준비 가능 |
| 다른 attempt·비local snapshot | 이전 opt-in을 재사용하지 않음; 거부 |
| 두 coordinator 동시 준비·중복 요청 | Receipt 하나, host callback 한 번 |
| Prepare 후 crash·host accepted 후 crash | Pending 보존; 새 coordinator에서 재전송 없음 |
| ACK 유실·명시적 reconciliation·중복/충돌 결과 | Unknown 유지, 이유 있는 단일 reconciliation; 결과 덮어쓰기 거부 |
| Claim 후 재개·중복 claim·shift 이후 보고 | 중복 claim 거부; 기존 claim의 late report와 late host fact 보존 |
| Host final 및 worker finish와 검수 | Host 상태로 finish하지 않음; 별도 QA handoff 완료 전 successor claim 거부 |
| Token과 schema | Envelope/receipt/event/status에 token 없음; metadata에 알려진 token 삽입 거부; 공식 schema 19 유지 |

일부 부정 시나리오는 새 attempt, inactive milestone 및 잘못된 write declaration을 임시 DB fixture에
직접 주입했다. 이는 허용된 운영 명령이라고 주장하는 것이 아니며, 다른 fixture는 실제 CLI로 구성했다.
Dependency/Gate readiness는 Baton의 등록·release·promotion 상태를 사용하고 임의로 해제하지 않는다.

## 직접 실행 결과 (2026-10-13)

- 별도 venv: `/tmp/baton-m4-current.pQOkWU/venv`, Python 3.12.7. 소스는 현재 checkout에서 실행했다.
  외부 다운로드나 새 dependency를 사용하지 않았다. `env -i`, `PYTHONDONTWRITEBYTECODE=1`, UTC를 적용했다.
- 초기 fixture INSERT의 placeholder 수 불일치로 15개가 실패했고 이를 수정했다. 이후 milestone
  생성의 text 출력에서 ID를 잘못 해석한 1개 실패를 JSON list 기반 조회로 수정했다.
  제품 검사를 완화하거나 제품 소스에 수정하지 않았다.
- 이후 19개 통과를 확인하고 token metadata 보호를 보강한 **최종 20개 시나리오 모두 통과**했다.
  최종 집중 검사 시간은 30.195초다.
- 관련 `tests/role-boundaries.sh`의 **16개 integration 시나리오도 통과**했다 (17.790초).
  전체 shell suite나 pipx lifecycle을 이번 단계에서 재실행한 것은 아니다.
- 별도 demo 실행은 `host_callback_count: 1`, `workflow_state: finished`,
  `completion_reported: true`, `evidence_accepted: false`를 반환했다.
- 새 Python 파일의 구문 컴파일(캐시는 임시 경로), shell의 `bash -n`, 기존 diff와 새 파일의
  whitespace 검사도 통과했다. `src/agents_baton`에는 체크포인트 이후 제품 소스 변경이 없다.
- 로그: `/tmp/baton-m4-current.pQOkWU/focused.log`, `role-boundaries.log`, `demo.json`.
  임시 파일의 영구 보관을 가정하지 않도록 결과는 이 문서에 남긴다.
- 운영 DB migration, 전역 설치본 교체, 실제 App 전송/작업 생성·시작·중단, commit/push/tag는 하지 않았다.

## 제품 적용 전 남은 조건

1. 실제 기존 local sender/receiver 작업 지정과 직접 인간 승인, 별도 대상 read/wait·전송 결과 검증.
2. App turn/process locator와 token 보존·중단·재개 경로 확인. Mock label은 실제 process 종료 증명이 아니다.
3. 제품 opt-in과 durable receipt의 append-only migration, 권한/audit 및 기존 notify 중복 경로 통합.
   Mock table만 운영 DB에 복사하거나 schema 번호만 올리는 방식은 사용하지 않는다.
4. 실제 App의 busy/interrupt/queue와 send-result-record 사이 race 검증, unknown의 운영 복구 절차.
5. 명시적 validation/evidence 승인 연결, 제품 문서·bundled guide gap 검토 및 필요한 호환성 회귀 검사.

MockApproval은 실제 사용자 승인 credential이 아니다. SQLite 원자성 검사는 같은 DB의 협력적 경로에
한정되며 독립 DB, OS 파일 접근, 네트워크 partition, 원격 인증 또는 실제 두 기기를 보장하지 않는다.
BATON-DEV-M5 및 제품 release 완료로 분류하지 않는다.
