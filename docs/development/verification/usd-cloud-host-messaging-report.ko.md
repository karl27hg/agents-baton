# USD Cloud 기존 세션 Host Messaging 운영 기록 검토

- 수령·검토일: 2026-11-18. 실제 운영 시각은 이번 자료만으로 확정하지 않는다.
- 상태: 사용자 제공 외부 실행 보고 검토. 현재 Mac의 직접 E2E 재현 결과가 아니다.
- Baton 기준: 보고된 사용 버전 `0.6.0`; Codex 실행물의 정확한 version/commit은 이번 자료에 없다.
- 관련: [외부 검증 요청문](../guides/codex-cli-peer-verification-request.ko.md),
  [Mac 임시 E2E 준비](codex-cli-two-session-e2e.ko.md), [CLI 명령 검사](codex-cli-01621-isolated.ko.md).

## 보고에서 명시한 사실

1. Planning/Backend/QA/Ops의 기존 세션이 Git 이력과 하나의 Baton DB를 공유했다.
   동시 편집은 별도 worktree에서 진행했다. 공유 디렉터리만으로 메시지가 전달되지는 않았다.
2. 실제 호출 경로는 `mcp__codex_app__send_message_to_thread`이며 threadId와 prompt를 전달했다.
   이는 셸의 `codex queue` 실행이 아니라 해당 실행 호스트가 제공한 도구 호출이다.
3. 호스트의 접수, receiver의 Baton claim, 실제 완료를 분리했다.
   `host_accepted_unclaimed`는 접수됐지만 claim되지 않은 상태를 표현했다.
4. 반환값이 threadId뿐인 경우 이를 messageId로 사용하지 않았다.
   별도 message ID가 실제 반환된 경우에만 그 값을 message ID 증거로 사용했다.
5. 메시지에는 기존 Job, 전체 commit SHA, 산출물/검증 경로, 검증 한계와 다음 행동을 넣었다.
   비밀은 넣지 않았고 기존 작업의 보완을 위해 불필요한 새 Job을 만들지 않았다.
6. 프로젝트 정책에 따라 약 10초 뒤 Baton 상태를 한 번 확인한 경우가 있었다.
   이후 사용자가 지속 wait/watch가 필요 없다고 지시했다. 이는 당시 프로젝트의 운영 선택이다.
7. 짧은 미claim만으로 재전송·대리 claim·중복 세션 생성을 하지 않았다.
   공유 파일 메시징, 상대 stdin 조작, SQLite 직접 INSERT는 사용하지 않았다고 보고했다.

보고의 실제 UUID를 공통 예제로 복사하지 않는다. 새 환경에서는 승인 범위 안의 실제 대상과
필요한 hostId를 다시 확인해야 한다. 큐의 저장 위치·내부 구현·일반 CLI의 도구 가용성은 확인되지 않았다.

## 앞선 자료와의 구분

2026-10-14 제공된 안내는 CLI `0.162.1`의 `codex queue` 경로를 기술했다.
2026-11-18 보고는 실제 사용한 경로를 호스트 MCP 도구로 특정했다. 같은 실행 건에 대한
정정인지 서로 다른 사례인지는 아직 확인되지 않았다. 두 설명을 같은 호출이었다고 합치지 않는다.

현재 Mac에서 직접 확인한 것은 임시 CLI `0.162.1`의 version/help/인자 검사뿐이다.
그 결과는 queue 명령의 존재를 증명하지만 USD Cloud에서 해당 명령을 호출했다는 증거가 아니다.
이번 보고는 host-assisted 구조의 운영 사례이며 CLI queue E2E나 dev5 receipt의 통과 증거가 아니다.

## Baton 0.6.0 소스 대조

검토 명령: `git show v0.6.0:src/agents_baton/cli.py`.

- `command_notify_record`: sender/recipient active session과 role/workstream, shift/capacity 및
  job 상태를 검사한다. 동일 job/attempt의 성공 기록이 있으면 일반 record를 거부한다.
- `--message-ref` 기본값은 빈 문자열이며 sent에서도 필수 검사하지 않는다.
  Message ID가 없다는 이유만으로 실제 호스트 접수를 전송 실패로 바꿀 필요는 없다.
- `notify status`는 호스트 접수와 job 상태를 조합해 `host_accepted_unclaimed` 등을 표시한다.

이는 tagged source의 정적 확인이다. 외부 설치물의 동일 commit 여부나 당시 원본 로그·DB 이벤트를
직접 확인한 것은 아니다. 기존 승인·role·claim·shift 정책을 바꾸는 결정도 아니다.

## 가이드에 적용할 해석

- Transport를 먼저 구분한다: host tool / CLI queue / 그 밖의 미검증 경로.
- v0.6.0에서 호스트 접수가 실제 확인됐고 record의 다른 조건도 충족하면 message-ref 없이 sent를
  기록할 수 있다. Detail에 전송 경로·ID 미반환·미claim을 명시한다. ThreadId를 messageId로 꾸미지 않는다.
- ThreadId만 있다는 사실 자체를 접수 성공 증거로 일반화하지 않는다. 접수 결과가 불명확하면
  불명확하다고 보고하며 failed 또는 sent를 추정하지 않는다. Native unknown 상태가 있는 dev5와 혼동하지 않는다.
- 이미 기록된 Job의 보완 대화는 새로운 최초 알림으로 강제 기록하거나 retry 규칙을 우회하지 않는다.
  일반 대화 증거와 기존 Job 연결을 보존하고, 중복 Job·SQLite 직접 수정을 만들지 않는다.
- Record가 shift/session 검사로 거부돼도 호스트 접수 사실 자체를 실패로 덮어쓰지 않는다.
  실제 결과와 Baton 기록 거부를 분리해 보고한다.
- 메시징 모드의 전달/claim 검증에 지속 wait/watch는 필수 조건이 아니다. 유한 shift·stop은 그대로 적용한다.
  약 10초 확인은 프로젝트 사례이지 Baton의 기본 polling/retry 정책이 아니다.
- 별도 worktree라도 동일 authority DB를 쓰는지 명시적 DB 경로/설정을 확인한다.
  산출물은 전체 SHA와 저장소 내 경로로 식별하며 다른 세션의 branch를 임의 checkout하지 않는다.

이번 변경은 기록·가이드 정리뿐이다. 실제 전송·세션 생성·인증 접근·운영 DB 접근·제품 변경·테스트·
설치·commit/push는 수행하지 않았다. Host 도구의 현재 가용성과 권한 수용은 실제 연결 시 다시 확인한다.
