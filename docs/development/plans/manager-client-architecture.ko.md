# Manager와 Client의 책임 경계 초안

## 상태와 범위

- 상태: Draft
- 작성일: 2026-10-07
- 목적: 자동 위임에서 논리적 manager와 실제 server를 구분한다.
- 구현, daemon 도입, 통신 API, 인증 방식은 아직 확정하지 않는다.
- 선행: [위임 마일스톤](delegation-milestones.ko.md),
  [단일 책임 agent 결정](../decisions/single-agent-role-boundaries.ko.md).

## 권장 방향

Manager/client의 책임 분리는 권장하지만, 첫 Mac 연동에 별도 상시 server를 필수로 두지는 않는다.
현재 Mac의 기존 Codex 작업 간 연결을 먼저 확인하고, 이후 다중기기에서 단일 authority에 접근하는
gateway를 검토한다. 기존 프로젝트 로컬 CLI 사용은 계속 지원하는 방향이다.

여기서 manager는 조정 책임의 이름이지 새 Baton role이나 승인 권한이 아니다. Planner, reviewer,
worker의 권한을 manager에 자동 부여하지 않는다. 논리적 구조와 process 배치는 별도 결정이다.

## 첫 Mac 연동: BATON-DEV-M3 / BATON-DEV-M4

```text
지시하는 기존 Codex 작업 (manager 책임)
  |-- Baton CLI --> 프로젝트 authority DB
  |-- 지원되는 host adapter --> 대상 기존 Codex 작업 (client 책임)
  `-- 읽기 도구와 Baton evidence --> claim 및 완료 확인

대상 Codex 작업 --> Baton CLI --> 같은 프로젝트 authority DB
```

| 구성 | 책임 | 하지 않는 일 |
| --- | --- | --- |
| Manager | 승인된 대상·업무 식별, 현재 상태 확인, 전달 요청, 완료 근거 확인 | 임의 업무 생성, 권한 없는 CR 승인, 자동 시간 연장 |
| Host adapter | 지원된 host 기능으로 메시지 전달 및 상태 읽기, 실패 분류 | 사용자 승인 대신 발급, 메시지 성공을 업무 완료로 변경 |
| Baton CLI/DB | 역할·identity·선언·의존성·shift 및 실행 점유 검사, 업무 상태 기록 | OS 파일 접근 차단, Codex 도구 직접 제공 |
| Client 작업 | 계약 읽기, claim, 선언된 업무 수행, evidence 보고 | 알림만 받고 claim 없이 실행 |

독립 실행형 Baton CLI가 이 대화에 제공된 Codex 도구를 직접 호출할 수 있다고 가정하지 않는다.
Adapter는 실제 지원되는 host 실행 환경과 승인 계약을 확인한 뒤 설계한다. 별도 server를 만들어도
다른 작업이 전달한 승인 주장을 직접 사용자 승인으로 바꿀 수는 없다.

메시지 전송 성공, 수신 확인, claim, 결과 보고, evidence 수용을 구분한다. 완료 확인은 읽기 경로와
DB 기록을 대조한다. 필요한 검수 handoff/Gate를 통과하기 전 다음 업무를 승인하지 않는다.
Adapter를 사용할 수 없거나 승인이 없으면 기존 Baton wait/watch 경로로 돌아간다.

## 다중기기 연동: BATON-DEV-M5

```text
다른 기기의 client/executor
  --> 인증·권한 검사를 하는 제한적 gateway
  --> owner 기기의 프로젝트 authority DB
```

[최소 다중기기 초안](minimal-multi-device-executor.ko.md)을 이어서 사용한다. 원격 기기가 같은
authority에 workflow 연산을 요청하려면 gateway 또는 이에 준하는 지원된 접근 경로가 필요하다.
SQLite 파일을 네트워크 공유하거나 독립 DB 복제본을 동시에 실행하는 방식은 사용하지 않는다.

프로젝트별 DB는 유지한다. 기기 단위 서비스가 여러 프로젝트를 처리하도록 정하더라도 프로젝트를
명시적으로 식별하고 각각의 권한과 DB 경계를 지켜야 한다. 프로젝트별 daemon인지 기기별 daemon인지는
아직 결정하지 않는다. 전역 DB 병합이나 프로젝트 자동 탐색을 이 설계로 도입하지 않는다.

## 상위·하위 프로젝트 관리 (후속 구체화)

상위 프로젝트 manager가 여러 하위 프로젝트 client를 관리할 수 있는 방향은 후속 설계로 남긴다.
안정적인 프로젝트 식별자, 부모·자식 관계, role/agent namespace, authority 선택, 허용 명령과
완료 확인 범위를 결정해야 한다. 프로젝트 이름이나 디렉터리 경로만으로 동일성을 판단하지 않는다.
이동·복사 시 식별 처리와 중복 authority 방지도 미결정이다. 부모 관계는 하위 프로젝트 권한이나
메시지 전송 승인을 자동 부여하지 않는다. 프로젝트별 DB를 중앙 DB로 병합하는 승인이 아니다.

## 보장의 한계

- Schema 18의 실행 점유는 같은 authority DB를 사용하는 협력적 실행에서만 검사된다.
- Matching token은 DB 점유 검사용이며 원격 인증 credential이 아니다.
- 경로 선언 검사는 Baton 계약 검사다. OS 파일 접근이나 다른 DB에서 시작한 작업을 차단하지 않는다.
- 자동 만료·takeover는 추가하지 않는다. 연결 단절만으로 이전 실행 종료를 증명할 수 없다.
- 원격 인증, workspace 격리, 중복 전달 처리, crash 복구 및 partition 중단은 별도 설계·검증 대상이다.
- Authority 장애 시 새 업무를 중단한다. Adapter/relay가 authority를 대신하지 않는다.

## 구현 전 남은 결정

1. BATON-DEV-M3에서 현재 Mac의 도구 사용 가능 범위와 직접 사용자 승인 조건을 확인한다.
2. D4에서 adapter 위치·인터페이스, 승인 근거와 receipt 저장 계약을 결정한다.
3. BATON-DEV-M4에서 mock adapter와 지정된 격리 작업으로 중복·중단·완료를 검증한다.
4. D5에서 다중기기 gateway, 인증·권한, 서비스 배치·수명 및 장애 정책을 확정한다.

이 초안은 실제 메시지 전송, 작업 시작·중단, 운영 DB 변경이나 설치 교체를 승인하지 않는다.
