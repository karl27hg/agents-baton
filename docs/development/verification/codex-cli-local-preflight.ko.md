# Codex CLI 로컬 전송 경로 사전 검사

- 검사일: 2026-10-14.
- 상태: 기존 전역 설치 검사는 실행 단계에서 중단. 후속 임시 0.162.1 명령 검사는 통과했으며 실제 전송은 미검증.
- 범위: 별도 대화형 zsh/PTY에서 실행 경로, version/help 확인. 새 AI 세션은 생성하지 않았다.
- 관련: [AI 전송 가이드](../guides/mac-app-dispatch-validation.ko.md),
  [Mac App 시험 계획](../plans/mac-app-dispatch-trial.ko.md).

## 사용자 제공 운영 기록

USD Cloud GCP의 Codex CLI `0.162.1` / Baton `0.6.0`에서 기존 독립 세션으로
`codex queue --thread <UUID> --message '<내용>'` 전송과 message-id 접수가 확인됐다는 기록을 받았다.
이는 사용자 제공 근거이며 이번 Mac 검사에서 재현한 결과가 아니다. Host 접수와 claim/완료는 별개다.
독립 세션 UUID를 subagent followup 도구에 넘기지 않는다는 운영 구분도 유지한다.

후속 [2026-11-18 보고](usd-cloud-host-messaging-report.ko.md)는 실제 호출을 host MCP 도구로 명시했다.
앞선 queue 안내와 같은 실행 건인지 미확인이다. 위 문단은 당시 제공된 설명을 보존한 것이며,
USD Cloud의 실제 전송이 반드시 CLI queue였다고 확정하는 근거로 사용하지 않는다.

## 직접 확인한 결과

다음 명령을 `/bin/zsh -lic`와 별도 PTY로 실행했다. 아래 내부 명령은 실제 실행한 내용이다.

```bash
type -a codex
codex --version
codex queue --help
```

- 대화형 shell에서도 `/Users/hantaekyu/.nvm/versions/node/v22.17.0/bin/codex` 하나가 확인됐다.
- 해당 symlink는 npm `@openai/codex/bin/codex.js`를 가리킨다.
- 설치 package.json의 version은 `0.121.0`이다. CLI 실행이 실패했으므로 실행 binary의 version을
  확인한 것은 아니며 GCP의 `0.162.1`과 같은 설치라고 해석하지 않는다.
- Version/help 모두 `spawn .../vendor/aarch64-apple-darwin/codex/codex ENOENT`로 종료 코드 1을 반환했다.
- 플랫폼 패키지의 위 실행 파일이 실제로 없음을 확인했다. Vendor 파일 조회에서는 `path/rg`만 확인됐다.
- 일반 shell과 별도 대화형 terminal 모두 같은 설치를 선택했다. 현재 실패는 App에서 작업 중이라는
  사실만으로 설명되지 않으며, 선택된 설치본의 실행 파일 누락으로 설명된다.

## 남은 조건

사용자 후속 승인으로 [임시 0.162.1 검증](codex-cli-01621-isolated.ko.md)을 진행했다.
Version/queue help 등 5개 검사와 별도 PTY help가 통과했다. 기존 전역 설치는 변경하지 않았다.
아래 내용은 초기 검사 당시의 판단이며, 현재 명령 지원 근거는 후속 기록을 따른다.

Queue 명령이 없는 것인지, 해당 버전에서 지원되는지까지는 이 오류로 판단할 수 없다.
먼저 정상 실행 가능한 CLI가 필요하다. 기존 전역 설치를 바꾸기보다 별도 임시 경로에 검증 대상
`0.162.1`을 준비하는 방향을 제안한다. 해당 플랫폼 배포물의 가용성 및 지원 명령도 확인해야 한다.
외부 다운로드·설치 변경은 수행하지 않았으며 필요하면 별도 승인을 받는다.

이후 version/help가 통과하면 승인 범위 안의 기존 sender/receiver UUID와 authority DB를 확인해
별도 전송 시험을 설계한다. 두 실제 AI 세션 생성, 메시지 전송, 운영 DB 접근·migration, Baton 설치
변경, 제품 테스트, commit/push는 이번 검사에서 수행하지 않았다. 기존 미커밋 변경을 보존했다.
