# Codex CLI 두 세션·Baton 연동 검증 준비

- 날짜: 2026-10-14.
- 상태: 인증 미준비로 실제 E2E 실행 보류. 통과 결과가 아니다.
- 사용자 승인: 임시 CLI 세션 두 개, 메시지 전달 및 Baton claim/완료 검사. 기존 전역 설치·운영 DB는 제외.
- 선행: [CLI 0.162.1 명령 검증](codex-cli-01621-isolated.ko.md).
- 후속 사용자 의견: 인증된 다른 프로젝트의 에이전트에 검증을 요청하는 간접 증빙 경로도 검토한다.

## 직접 준비·확인한 내용

- 새 임시 루트 `/tmp/baton-cli-e2e.yO52Lj`와 workspace/HOME/CODEX_HOME/runtime/tmp/logs를 분리했다.
- Baton 소스는 `d650b19c06a303532b4bf90924e0561be09a6c19`, dev5/schema 20의 tracked 소스만 복사했다.
  기존 `.baton/`·미커밋 자료·인증은 가져오지 않았다. GCP의 Baton 0.6.0을 재현한 시험은 아니다.
- 새 DB는 `$ROOT/workspace/.baton/authority.sqlite3`다. Init과 role boundary 설정을 실제 CLI로 수행했다.
- Planning 책임 identity는 `planning-cli-e2e`, backend는 `backend-cli-e2e`이며 쓰기 선언은 각각 빈 목록이다.
- 읽기 전용 `task-input.md`를 준비했다. 실제 UUID가 없으므로 endpoint·reservation을 가짜 값으로 등록하지 않았다.
- DB를 읽기 전용으로 확인한 결과 schema 20, handoff 0건, agent session 0건, dispatch receipt 0건이다.
- 임시 CLI의 `login status`는 exit 1 / `Not logged in`이었다. 사용할 API/access-token 환경변수도 없었다.
  인증값을 출력하거나 기존 인증 파일을 읽지 않았다. 실제 모델 session·전송·claim·finish는 수행하지 않았다.
- 전역 CLI의 package.json/bin/codex.js와 Baton 진입 파일의 SHA-256은 앞선 검사와 동일하다.
  운영 DB 접근·migration, global install/update, commit/push는 하지 않았다.

## 인증과 검증 경계

AI가 모든 인증정보에 시스템상 접근 불가능하다는 의미는 아니다. 승인된 CLI 프로세스가 자신의
로그인 상태로 실행할 수는 있지만, 토큰을 대화·로그·문서로 가져올 필요는 없다. 이번 임시 환경은
기존 App/CLI 인증을 자동 상속하지 않았으며 사용자의 별도 로그인 없이는 실제 모델 실행을 진행하지 않는다.

임시 `codex-cli` wrapper는 임시 CODEX_HOME과 `cli_auth_credentials_store="file"`을 사용한다.
사용자가 이 환경에서 직접 로그인하려면 다음 명령을 실행한다. 아직 로그인 완료는 보고되지 않았다.

```bash
/tmp/baton-cli-e2e.yO52Lj/codex-cli login
```

File store는 CODEX_HOME에 인증을 저장하며 인증 파일은 비밀로 취급한다.
근거: [공식 인증 문서](https://learn.chatgpt.com/docs/auth#credential-storage).
기존 인증의 복사·keyring 접근·토큰 출력은 별도 승인 없이 하지 않는다.

## 간접 증빙 경로

이미 인증된 다른 프로젝트의 에이전트가 제한된 시험을 실행하고 비밀 없는 증거를 제공할 수 있다.
[검증 요청문](../guides/codex-cli-peer-verification-request.ko.md)을 사용한다. 대상 에이전트/작업을
지정하지 않았으므로 현재 단계에서는 메시지를 보내거나 다른 프로젝트의 작업을 시작하지 않았다.

그 결과는 **외부 환경의 직접 실행 보고를 인계받은 것**이며 이 Mac 임시 E2E의 통과 증거가 아니다.
수신 보고의 version/commit·명령·message-id·claim/finish 이력이 충분한지 별도로 검토한다.
문서만 읽고 답한 설명과 실제 실행·DB 증거를 분리한다. 실제 OS sandbox나 독립 DB 사이의 실행
차단을 검증했다고 일반화하지 않으며 환경별 미검증 범위를 남긴다.

현재 실행 체크리스트는 준비 완료지만 E2E 결과는 미완료다. Baton 제품 회귀 suite를 재실행하지 않았고,
원래 프로젝트의 운영 DB·전역 설치와 기존 미커밋 변경을 보존했다.
