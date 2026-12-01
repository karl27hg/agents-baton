# 자동 위임 준비를 위한 안전 계약

## 상태

- 상태: Accepted
- 결정일: 2026-10-07
- 사용자 승인: 권장안으로 진행하고 사용 피드백을 통해 후속 보완한다.
- 범위: BATON-DEV-M1/M2의 로컬 안전성 보완. 실제 메시지 전송, 운영 DB migration,
  설치 교체 및 배포는 포함하지 않는다.

## 결정 사항

1. D1: 자동 revision handoff는 해당 CR의 본문에만 수정 권한을 갖는다. 일반 role write prefix와
   분리된 CR-ID 권한이며 managed header와 DB는 Baton만 관리한다. `.baton/` 전체를 허용하지 않는다.
   등록과 claim에서 author role, revision link, 현재 CR 상태와 active revision ID를 확인한다.
   resubmit 뒤 이미 claim된 revision handoff의 완료 보고는 허용한다.
2. D2: 선언 행이 없는 과거 handoff는 `legacy_undeclared`, 빈 일반 경로 선언은 `read_only`다.
   과거 작업의 새 claim 전 `handoff.register` 권한 담당자가 경로나 read-only를 명시적으로 재선언한다.
   기존 claim의 보고는 유지하며 완료/진행 중 업무의 계약은 변경하지 않는다. 경로는 현재 role grant로
   검사하고 자동 권한 추론은 하지 않는다. 재선언에는 사유와 audit를 남긴다.
3. Endpoint: active reservation이 있으면 session-end와 endpoint 교체를 거부한다. 같은 endpoint의
   갱신은 matching token으로 가능하다. drain, 이전 process 중지 확인, release 후 변경한다.
4. Reviewer: explicit identity, identity 환경변수/file, bound-owner fallback 순서를 유지한다.
   다른 identity를 owner로 덮어쓰지 않는다. 새 review claim은 stop/shift 만료를 검사한다.
   종료 이후 미claim 심사를 직접 결정하는 우회도 거부한다. 기존 claim의 결정 및 release는
   종료 이후에도 허용한다. author submit/resubmit에도 같은 identity와 token 검사를 적용한다.
5. Upgrade: active reservation이 있거나 메모리 복사본 migration rehearsal이 실패하면 preflight는
   NOT READY다. 예약 token을 출력하지 않는다. migration apply도 active reservation을 거부한다.
   기존 복수 identity 충돌은 자동 삭제·병합·재배정하지 않는다.
6. 후속 D4의 자동 위임은 reservation과 matching token을 필수로 한다. 수동 CLI의 reservation 없는
   호환 경로는 유지한다. 이는 실제 adapter 구현 승인이나 OS 실행 차단 보장은 아니다.

## 미구현·후속 설계

상위 프로젝트가 하위 프로젝트를 관리하는 server/client 구조는 향후 구체화한다. 프로젝트 식별,
부모·자식 관계, 역할·agent namespace, 프로젝트별 authority DB 선택과 위임 권한을 별도로 결정한다.
상위 프로젝트라는 이유로 하위 권한을 자동 상속하지 않으며, 경로나 이름만으로 프로젝트를 동일시하지 않는다.
프로젝트 이동·복사, 독립 DB와 공통 authority의 구분 및 완료 확인 범위도 설계 대상이다.

서버/adapter 배치와 직접 사용자 승인 계약은 D4/D5에서 조사 후 결정한다. manager를 새 권한 role로
자동 부여하거나 서버가 메시지 승인 절차를 대체하게 하지 않는다.

## 구현 기록

Append-only schema 19와 unreleased 0.7.0.dev4로 구현한다. 과거 migration 1~18은 변경하지 않는다.
격리 실행 결과는 위임 마일스톤 계획에 기록하며, 정책 변경이 필요하면 새 결정으로 남긴다.
