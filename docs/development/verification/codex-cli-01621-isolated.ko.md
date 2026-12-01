# Codex CLI 0.162.1 임시 설치·명령 검증

## 결과와 범위

- 검사일: 2026-10-14.
- 상태: 임시 설치 및 명령 검사 통과. 실제 세션 간 전달·Baton 연동은 미검증.
- 사용자 승인: 기존 전역 CLI·Baton에 영향 없이 임시 경로에 `0.162.1`을 내려받아 검증하고 문서화.
- 환경: macOS arm64, 기존 Node 경로의 npm 사용. 전역 package나 shell 설정을 변경하지 않았다.
- 임시 루트: `/tmp/baton-codex-cli-01621.bJWxXZ` (`/private/tmp`와 같은 경로).
- 관련: [초기 로컬 검사](codex-cli-local-preflight.ko.md),
  [AI 전송 가이드](../guides/mac-app-dispatch-validation.ko.md).

초기 로컬 `0.121.0` 설치의 실행 파일 누락과 이번 임시 `0.162.1` 성공을 구분한다.
USD Cloud GCP / Baton `0.6.0`의 실제 전달 사례는 사용자 제공 기록이며 이번 결과로 재현한 것이 아니다.

## 다운로드·설치

1. npm registry의 `@openai/codex/0.162.1` 메타데이터를 조회해 HTTP 200과 정확한 version을 확인했다.
2. 임시 prefix에 `@openai/codex@0.162.1`과 `0.162.1-darwin-arm64` 플랫폼 package를 설치했다.
   `--ignore-scripts --no-audit --no-fund`를 사용하고 global install을 실행하지 않았다.
3. `env -i`와 임시 HOME/TMPDIR/cache/userconfig/globalconfig로 기존 npm 설정·인증 환경을 분리했다.
   최초 user/global config를 모두 `/dev/null`로 지정한 시도는 npm의 중복 config 오류로 실패했다.
   서로 다른 임시 config 경로로 바꾼 뒤 package 2개 설치에 성공했다.
4. Native 실행 파일은 `vendor/aarch64-apple-darwin/bin/codex`에 있으며 Mach-O arm64로 확인했다.
   구 설치의 `vendor/.../codex/codex` 경로를 새 버전에 그대로 적용하지 않는다.

실행한 설치 명령의 구조는 다음과 같다. `$ROOT`는 위 임시 루트다. 이 문서는 기존 전역 설치를
교체하는 안내가 아니며, 재현 시에도 별도 임시 디렉터리와 명시적 version을 사용한다.

```bash
env -i HOME="$ROOT/home" TMPDIR="$ROOT/tmp" \
  PATH="/Users/hantaekyu/.nvm/versions/node/v22.17.0/bin:/usr/bin:/bin" \
  npm_config_cache="$ROOT/cache" \
  npm_config_userconfig="$ROOT/user.npmrc" \
  npm_config_globalconfig="$ROOT/global.npmrc" \
  npm install --prefix "$ROOT/install" --ignore-scripts --no-audit --no-fund \
  --registry=https://registry.npmjs.org @openai/codex@0.162.1
```

다운로드 출처는 npm의 `@openai/codex` package이며 lockfile에는 registry URL과 SRI가 기록됐다.
Native binary SHA-256:

```text
74c6a6d263f40d65f99c27a815275f5b4ed0bcc2baecc396b4cf3255498bdfc0
```

별도 서명/provenance 검증까지 수행한 결과는 아니다.

## 직접 실행한 검사

검사 harness는 임시 루트의 `check-cli.cjs`다. 모든 호출은 설치한 `.bin/codex` 절대 경로,
임시 work 디렉터리, 별도 HOME/CODEX_HOME/XDG_CONFIG_HOME/XDG_RUNTIME_DIR/TMPDIR와
명시적 PATH를 사용했다. 기존 사용자 인증·App 설정·운영 DB 환경변수는 주입하지 않았다.

| 검사 | 결과 | 확인 범위 |
| --- | --- | --- |
| `--version` | exit 0, `codex-cli 0.162.1` | 실제 실행 version |
| `queue --help` | exit 0 | `--thread`, `--message` 및 기존 session 대상 명령 존재 |
| `queue -h` | exit 0 | 간단 도움말 경로 |
| `--help` | exit 0 | 최상위 명령 목록의 queue 항목 |
| `queue` (필수 인자 없음) | 기대한 exit 2 | thread/message 누락 거부; 실제 전송 호출이 아님 |

**5개 검사 모두 통과**했다. 추가로 같은 격리 환경의 `/bin/zsh -fi`와 별도 PTY에서도
`queue --help`가 exit 0으로 실행됐다. 최초 CODEX_HOME 디렉터리 미생성 경고는 임시 디렉터리를
생성한 뒤 사라졌다. 위험한 approval/sandbox/hook bypass 옵션은 사용하지 않았다.

Help는 UUID 또는 정확한 session name을 thread 인자로 허용한다고 표시한다.
운영 가이드는 잘못된 대상 선택을 줄이기 위해 검증된 UUID를 우선한다. `--remote` 옵션도
표시되지만 원격 연결·인증·server 기능은 이번에 검증하지 않았다.

## 기존 환경 보존과 한계

- 전역 CLI의 package.json/bin/codex.js SHA-256은 다운로드 전후 동일했다.
- Harness 전후 위 두 파일과 기존 `.local/bin/baton` 진입 파일의 SHA-256도 동일했다.
  이 비교는 모든 전역 파일이나 OS 상태를 감사한 것은 아니다.
- Global npm/pipx install/update, 기존 Codex 로그인·설정 변경, 기존 세션 조회·재개,
  프로젝트 운영 DB 접근·migration 및 Baton 명령 실행은 하지 않았다.
- 실제 receiver UUID를 넣은 전송, 새 AI 세션 생성, 모델 호출·로그인·토큰 공유는 하지 않았다.
- 따라서 실제 `Queued message` 반환, receiver 읽음/claim/완료, 전달 중 crash/중복,
  process 유지와 Baton `0.6.0` 또는 dev5 통합은 아직 미검증이다.
- CLI 검사 외에 Baton 제품 테스트는 재실행하지 않았다. 기존 미커밋 자료를 보존했고 commit/push는 하지 않았다.

임시 로그는 `$ROOT/logs/result.json`과 각 명령의 `.txt`에 있다. 임시 경로의 영구 보관은
보장되지 않으므로 이 문서를 요약 근거로 사용한다.

## 다음 실제 전송 시험의 조건

후속 사용자 지시로 [두 세션 E2E 준비](codex-cli-two-session-e2e.ko.md)를 진행했다.
새 시험 DB와 책임 identity를 준비했지만 임시 CLI는 인증되지 않아 실제 세션/전송은 실행하지 않았다.
아래는 명령 검사 당시의 범위 설명이며, 이후 두 세션 생성 승인은 준비 기록에서 별도로 구분한다.

정확한 sender/receiver UUID, 사용할 CLI 설정·인증/로컬 실행 경로, 동일 authority DB 및
시험 범위가 필요하다. 기존 인증을 복사하거나 실제 세션을 임의 생성하는 것은 이번 승인에
포함된 것으로 해석하지 않는다. 사용자가 별도 세션 생성을 원하면 임시 환경과 허용 활동을 정한다.

Baton `0.6.0` 프로젝트에는 기존 `notify candidates/status/record` 절차를 사용한다.
Dev5 opt-in dispatch-owned attempt에는 제품 `dispatch` 계약을 사용하고 legacy record/retry를
섞지 않는다. Host accepted는 작업 배정·claim·착수·완료·shift 재개를 대신하지 않는다.
이번 명령 검증만으로 App host adapter, 자동 연장, remote executor 또는 개발 마일스톤 완료를 선언하지 않는다.
