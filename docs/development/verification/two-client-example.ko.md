# 두 Client와 단일 Authority 검증 예제

## 상태와 목적

- 작성일: 2026-10-07
- 대상: 로컬 unreleased `0.7.0.dev4`, schema 19
- 범위: 한 Mac의 별도 client 프로세스 두 개와 임시 authority DB 하나
- 코드: [예제](../../../examples/two-clients.py), [회귀 검사 진입점](../../../tests/two-client-example.sh)
- 선행: [위임 안전 계약](../decisions/delegation-safety-contracts.ko.md),
  [다중기기 초안](../plans/minimal-multi-device-executor.ko.md),
  [위임 마일스톤](../plans/delegation-milestones.ko.md)

사용자가 승인한 첫 단계의 local simulation이다. 실제 두 기기, network gateway, 자동 위임 또는
Codex 모델 실행을 구현·검증한 것이 아니다. BATON-DEV-M3~M5 완료로 분류하지 않는다.

## 재실행

체크아웃 루트에서 실행한다. Python 표준 라이브러리만 사용하며 추가 패키지 설치는 필요 없다.

```bash
python3 examples/two-clients.py
```

같은 예제를 회귀 검사로 호출할 수 있다.

```bash
bash tests/two-client-example.sh
```

성공 시 `status: passed`, 소스 버전, UTC 검사 시각과 10개 검사 결과를 JSON으로 출력한다.
실패 시 0이 아닌 종료 코드를 반환한다. 오류 검사는 종료 코드와 기대한 거부 사유를 함께 확인하여
단순한 CLI 실행 실패를 안전성 검사의 성공으로 오인하지 않는다.

기존 DB나 프로젝트 경로를 입력받지 않는다. 매번 `TemporaryDirectory`에 DB·HOME·TMPDIR을 만들고,
모든 Baton 명령에 그 DB를 명시한다. client 환경은 새로 구성하고 책임 identity만 주입한다.
전역 설치본 대신 체크아웃의 `bin/baton`을 사용한다. 네트워크, credential, 실제 Codex thread,
운영 DB는 사용하지 않는다. 종료 시 child 프로세스를 정리하고 임시 DB를 제거한다.
출력에는 실행 token을 포함하지 않으며, token은 실행 중 coordinator 메모리와 임시 DB에만 둔다.
이 예제는 현재 개발 명령에 의존하므로 v0.6.0 설치본만으로 실행하는 예제가 아니다.

## 구성과 순서

```text
예제 coordinator (테스트 순서와 종료 확인)
  |-- client A (별도 OS process) -- Baton CLI --+
  |-- client B (별도 OS process) -- Baton CLI --+--> 임시 authority.sqlite3
  `-- 읽기·설정·명시적 해제 ----- Baton CLI --+
```

두 client는 책임 agent `example-backend`와 role `backend`를 동일하게 사용하고
device/session/process locator는 구분한다. agent identity는 client 재시작으로 바뀌지 않는다.
`simulated-device-a/b`는 기기 이름을 모사하는 문자열일 뿐 실제 기기 식별·인증이 아니다.
OS process 간 Pipe는 예제 제어용으로만 사용하며 제품의 전송 프로토콜이나 receipt 계약이 아니다.

| 순서 | 검사 | 기대 결과 |
| --- | --- | --- |
| 1 | 두 client가 같은 role의 execution-acquire를 경쟁 | 성공은 하나; 다른 요청은 automatic takeover 금지로 거부 |
| 2 | Token 없이 또는 잘못된 token으로 claim | 거부; handoff는 open 유지 |
| 3 | Matching token으로 claim 후 같은 claim 반복 | 최초 claim만 성공; 반복은 not-open으로 거부 |
| 4 | 기존 작업 진행 중 두 번째 작업 claim 및 execution-release | Capacity guard와 active-workflow drain 검사로 거부 |
| 5 | Claim 확정 후 client 종료·재시작 및 상대 client의 acquire | in_progress와 점유 유지; 재점유·자동 인계 거부 |
| 6 | 재시작 client가 보존한 token으로 기존 작업 보고 | 완료 보고 가능; child 종료를 확인한 뒤 coordinator가 명시적으로 해제 |
| 7 | 다른 client가 점유 후 이전 token 사용 | Generation 증가; 이전 token은 거부, 새 token만 claim 가능 |
| 8 | 1초 shift의 실제 시간 만료 | 신규 claim 거부·open 유지; 이미 claim한 작업의 늦은 완료 보고 허용 |
| 9 | 명시적으로 shift 1시간 연장 | 대기 중 작업을 claim·완료 가능 |
| 10 | Child 종료 확인·점유 해제·execution-list | Active 점유 없음; 실행 목록에 token 없음 |

## 보장 범위와 한계

- 검사하는 것은 **같은 authority DB의 협력적 CLI 연산**이다. 독립 DB 둘의 중복 실행을 막지 않는다.
- Client wrapper와 일회성 CLI 프로세스를 실행한다. 모델, 실제 개발 작업, source artifact의
  정확성이나 exit criteria의 의미를 자동 검수하는 실험이 아니다.
- Client 종료는 claim transaction이 끝난 뒤 idle wrapper에서 수행한다. SQL transaction 도중 crash,
  orphan 모델 process, ACK 유실이나 source 파일 쓰기 중 crash를 검증하지 않았다.
- Coordinator가 원래 token을 메모리에 보존해 재시작 client에 전달한다. 잃어버린 token을 Baton이
  자동 복구하거나 원격으로 안전하게 전달한다고 주장하지 않는다.
- `--stopped-evidence`는 operator assertion이다. 이 예제는 직접 생성한 child의 `join`으로 종료를
  확인하지만, Baton 자체가 OS process를 조회하거나 다른 기기의 종료를 증명하는 것은 아니다.
- Matching token은 점유 검사값이지 원격 인증 credential이 아니다. Token을 아는 다른 로컬 process가
  같은 identity로 실행하는 것을 OS 차원에서 차단하지 않는다.
- 쓰기 경로는 read-only 선언으로 둔다. 파일 접근 차단, credential 격리, 원격 권한, Codex 메시지
  사용자 승인, 네트워크 partition 및 authority 복구는 이 예제로 보장하지 않는다.
- 중복 claim은 거부되는 상태 전이로 확인했다. 향후 at-least-once 전송의 event deduplication이나
  idempotent receipt 반환 계약을 구현한 것이 아니다.

## 직접 실행 기록 (2026-10-07)

- 소스 복사본 `/tmp/baton-two-client-verification.4OSNAR/source`와 독립 venv를 사용했다.
  운영 파일·`.git`·`.baton`·기존 venv/build는 복사하지 않았고, 호출 환경도 `env -i`로 초기화했다.
- 환경은 macOS 26.7.1, Python 3.12.7이다. 다른 OS/Python 버전에서의 직접 실행 결과는 없다.
- 예제 최초 실행은 harness의 `finish --claimed-by` 사용으로 실패했다. 현재 finish 명령에 없는
  옵션을 제거하고 client의 `BATON_AGENT_ID`로 책임 identity를 제공했다. 제품 소스는 변경하지 않았다.
- 수정 후 총 3회 실행했고, 매 실행에서 10개 검사 모두 통과했다. 종료 시각(UTC)은
  `08:18:43`, `08:19:15`, `08:19:20`이며 모두 `status: passed`, `baton 0.7.0.dev4`를 반환했다.
  첫 성공은 shell 회귀 진입점, 추가 2회는 Python 예제 직접 실행으로 확인했다.
- 이번 단계에서는 새 예제를 집중 검증했다. 앞서 통과한 전체 36종 suite를 다시 실행한 것은 아니다.
- 소스 복사본의 Python 구문 컴파일, shell 진입점의 `bash -n`, 기존 diff와 새 파일의 whitespace 검사도 통과했다.
- 운영 DB migration, 설치본 교체, 실제 agent 메시지·작업 제어, commit/push/tag는 수행하지 않았다.

## 후속 단계에서 재사용할 내용

1. 같은 상태 전이와 거부 조건을 gateway 요청으로 수행하도록 예제의 client 전송부를 교체한다.
   Gateway 인증·role 권한·project/authority 식별·receipt 계약을 먼저 결정해야 한다.
2. Localhost에서 응답 유실, 재전송, 지연, stale endpoint와 authority 불가를 검증한다.
   새 schema나 서버를 이 예제만으로 승인하지 않는다.
3. 실제 두 기기에 각각 격리 workspace를 준비하고 같은 시나리오를 반복한다.
   Partition 시 신규 claim 중단과 이전 실행 종료/격리 확인 없는 takeover 금지를 추가한다.
4. Host transport accepted, claim committed, process started, completion reported, evidence accepted를
   각각 기록한다. 메시지나 process 성공만으로 finish/Gate/milestone 완료를 자동 승인하지 않는다.

2·3단계는 아직 구현·검증하지 않았다. 각 단계의 결과를 별도 기록하여 이 local simulation 결과와
실제 다중기기 안전성 증거를 혼합하지 않는다.
