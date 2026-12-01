# Dev4 로컬 체크포인트

## 기준과 목적

- 작성일: 2026-10-13
- 소스 버전: `0.7.0.dev4`, schema 19
- 기준 commit: `38e4ec3` (v0.6.0)
- 체크포인트 branch: `codex/dev4-checkpoint`
- 목적: 누적 개발 변경을 하나의 로컬 commit으로 보존하고 BATON-DEV-M3 조사 전 기준점을 만든다.
- 사용자 승인 범위: 변경 범위 정리와 로컬 commit. 원격 push, tag, release, 운영 migration,
  설치본 교체 및 실제 agent 메시지 전송은 포함하지 않는다.

## 포함하는 변경

| 묶음 | 구현·문서 범위 |
| --- | --- |
| 마일스톤·유한 shift | Schema 16/17, milestone/hybrid 모드, finite shift 경계, planner의 명시적 조기 close와 audit/summary |
| 책임·실행 경계 | Schema 18, role당 책임 agent 하나, agent당 role 하나, 선언 경로 검사, 같은 authority DB의 token 기반 실행 점유 |
| 위임 안전장치 | Schema 19, CR 본문 한정 grant, legacy handoff 재선언, reviewer/author identity와 stop/deadline 검사, endpoint drain, migration preflight/rehearsal |
| 문서·검증 | Canonical/bundled guide, schema/upgrade/README, 개발 decision/plan/index, 회귀 fixture 및 두 client local 예제 |

`.gitignore`의 `.baton/blog/` 제외도 포함한다. 기존에 결정한 로컬 전용 블로그 자료가 개발 코드와
함께 commit되지 않게 하기 위한 변경이다.

## 제외하는 자료와 보장

- `.baton/`의 운영 DB, token/config, 피드백, 블로그 및 백업을 staging하지 않는다.
- 루트의 미추적 `check_crs.md`, `check_crs.sh`는 별도 조사 자료이므로 포함하지 않고 그대로 남긴다.
- 아직 Draft인 gateway, executor, server/client 계층과 adapter 계약은 계획만 기록한다.
  이 commit이 자동 위임·다중기기 제품 기능을 구현하거나 승인한 것은 아니다.
- 실행 점유는 같은 DB의 협력적 CLI 상태 전이 검사이며 OS sandbox, 원격 인증 또는 독립 DB 간
  중복 실행 방지로 해석하지 않는다. 실제 host 연동과 사용자 승인 조사는 BATON-DEV-M3에 남긴다.

## 이번 직접 검증

- 환경: macOS 26.7.1, Python 3.12.7. 소스 복사본
  `/tmp/baton-dev4-checkpoint.kstVAN/source`와 별도 venv/HOME/TMPDIR/pipx 경로를 사용했다.
- `.git`, `.baton`, 기존 venv/build와 `check_crs.*`를 복사하지 않았다. `env -i`로 기존 환경을 제거하고
  `PIP_NO_INDEX=1`, `PIP_CONFIG_FILE=/dev/null`로 외부 다운로드를 막았다. 운영 DB는 접근하지 않았다.
- `tests/*.sh` **37종 모두 통과, 실패 0종**. 여기에는 16개 role-boundary integration 시나리오,
  10개 two-client 예제 검사, milestone/shift, migration/rollback, 동시 claim, 다중 프로젝트 분리,
  pipx 설치·합성 버전 교체·제거 후 프로젝트 DB 보존 및 guide 일치 검사가 포함된다.
- 소스 복사본의 `src`와 `examples`에 대한 `compileall`도 통과했다.
- 각 shell 로그는 `/tmp/baton-dev4-checkpoint.kstVAN/logs/`에 있다. 임시 경로는 영구 보관 위치가
  아니므로 이 문서에 결과를 남긴다. 이전 2026-10-07 실행 기록과 이번 재실행 결과를 구분한다.
- 커밋 준비 대상에서 GitHub/OpenAI token과 개인키의 대표 형식 문자열은 발견되지 않았다.
  이는 제한된 패턴 검사이며 비밀정보 부재에 대한 포괄적 보장은 아니다.

## 후속 순서

1. [위임 마일스톤](../plans/delegation-milestones.ko.md)의 BATON-DEV-M3 읽기 전용 연결·승인 조사.
2. 지정된 격리 대상과 직접 사용자 승인 아래에서 실제 Mac host 연동 검증.
3. D4 확정 후 opt-in adapter 구현, D5 확정 후 gateway와 실제 두 기기 검증.

이 체크포인트는 stable release나 운영 배포가 아니다. 배포 전에는 구현·help·문서 gap 검토와
해당 배포 승인을 별도로 수행한다.
