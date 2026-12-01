# 인증된 외부 에이전트에 보낼 세션 메시징 검증 요청문

- 용도: Codex CLI가 이미 인증된 환경의 에이전트에게 실행 증거를 요청한다.
- 범위: CLI 두 세션 전송 및 같은 시험 DB의 Baton claim/완료. 문서 검토만으로 통과를 선언하지 않는다.
- 경계: 기존 인증정보를 전달받지 않고, 운영 DB와 진행 중인 실제 세션은 시험에 사용하지 않는다.
- 관련: [현재 Mac 준비 기록](../verification/codex-cli-two-session-e2e.ko.md).
- 보충: [USD Cloud host-tool 보고 검토](../verification/usd-cloud-host-messaging-report.ko.md).
  Host tool 경로와 CLI queue 경로를 같은 실행으로 간주하지 않는다.

아래는 요청문 양식이다. 실제 대상·허용 활동·인증 사용 범위가 지정된 뒤 전송한다.
이 문서 자체는 다른 작업에 메시지를 보낼 승인이나 실행 권한이 아니다. 전송된 지시가 원래 인간
승인을 자동 양도하는 것으로 해석되면 안 된다. Receiver는 필요한 권한이 불명확하면 사용자에게 확인한다.

## 요청문

```text
역할: 인증된 Codex CLI 환경의 제한된 E2E 검증 담당.
입력: 해당 환경의 CLI/Baton 설치, 명시적으로 허용된 기존 인증 사용,
      새로운 임시 workspace 및 공통 시험 DB. 운영 자료·인증 내용은 입력에 포함하지 않습니다.
출력: 아래 실행 증거와 검증 한계를 담은 비밀 없는 Markdown 보고서.

1. 먼저 실제 transport를 host tool 또는 CLI queue로 구분하고 baton --version을 확인하세요.
   CLI queue 시험이면 codex --version / codex queue --help를 확인하세요.
   목표 CLI는 0.162.1입니다. 다르면 차이를 보고하고 목표 버전 검증으로 표현하지 마세요.
   Host tool 시험이면 노출된 도구명/허용 대상과 반환 결과를 확인하고 CLI queue 실행으로 표현하지 마세요.
   Baton도 실제 버전과 source 전체 commit SHA(확인 가능할 때)를 기록하세요.
2. 별도 임시 workspace와 새로운 DB를 만드세요. 기존 운영 DB를 열거나 복사하지 마세요.
   승인된 시험용 CLI 세션 두 개만 사용하고, 진행 중인 실제 업무의 세션을 깨우지 마세요.
   인증정보는 현재 허용된 로컬 경로에서만 사용하세요. Token·키·auth.json을 보고서에 넣지 마세요.
3. Sender/receiver를 구분하고 실제 thread UUID, Baton role/agent_id 및 동일 DB 사용을 확인하세요.
   두 세션은 부모/자식 subagent가 아니라 독립 세션이어야 합니다.
   각 role의 유한 15분 shift를 사용하고 자동 연장·새 업무·추가 에이전트 생성은 하지 마세요.
4. 읽기 전용 handoff 한 건을 등록하고 실제 준비 상태와 세션/shift를 확인하세요.
   Sender가 승인된 host tool 또는 CLI queue 경로 하나로 한 번 전송하세요.
   CLI 경로는 codex queue --thread <receiver UUID> --message <메시지>입니다.
   Host tool 경로는 실제 노출된 send_message_to_thread에 threadId/prompt와 필요한 hostId를 지정합니다.
   Shell 인자는 안전하게 인용하고 기존 job/attempt, 전체 source SHA, 산출물/DB 경로,
   역할·실행 범위·선행 조건을 전달하세요. 비밀정보는 포함하지 마세요.
5. Baton 0.6.0이면 notify candidates/status/record를 사용하세요. 실제 message-id가 반환됐을 때만
   해당 ID를 message-ref로 넣으세요. 호스트 접수가 확인됐지만 ID가 없다면 message-ref를 생략하고
   detail에 전송 경로와 ID 미반환을 명시할 수 있습니다. ThreadId를 새 messageId로 쓰지 마세요.
   반환 threadId만으로 접수 성공을 추정하지 말고 불명확하면 그 상태를 보고하세요.
   Dev5 opt-in dispatch-owned attempt이면 해당 dispatch 계약을 사용하고 legacy record/retry를 섞지 마세요.
   알림과 무관한 메시지를 가짜 job 알림으로 기록하지 마세요.
6. Receiver가 실제 전달 내용을 읽고 자기 identity로 해당 job을 claim하고,
   시험 입력의 SHA-256과 판독 결과를 evidence로 finish하는지 확인하세요.
   Dev5 execution slot을 사용하는 경우 자기 matching token을 로컬에서 유지하며 메시지로 전달하지 마세요.
   Sender가 receiver 대신 claim/finish를 수행해 성공을 꾸미지 마세요.
7. 실제 호스트 접수, receiver 관찰, claim, finish, evidence 검토를 각각 구분해 기록하세요.
   queued/host_accepted나 thread idle만으로 완료를 판단하지 마세요.
   실패/불확실 결과는 자동 재전송하지 말고 원인·중단 지점을 기록하세요.
8. 비밀 없는 도구 경로·접수 응답(또는 CLI 명령/종료 코드), 실제 message-id 또는 ID 미반환 사실,
   job/attempt, claim/finish 이벤트와
   입력 checksum, 실행 시각·환경, 설치·운영 DB 비변경 범위 및 남은 한계를 보고하세요.
   원문 로그가 비밀을 포함한다면 그대로 공유하지 말고 필요한 부분만 제거·발췌하세요.
   검증 종료 후 시험 프로세스/DB 정리는 허용 범위에서만 수행하세요.

시험이 불가능하면 확인한 사실과 미실행 부분을 구분해 보고하세요.
전달/claim 확인을 위해 지속 Baton wait/watch를 돌릴 필요는 없습니다. 유한 shift·stop은 유지하세요.
짧은 미claim을 자동 재전송 근거로 삼지 말고, 이미 알린 Job의 보완 대화를 중복 작업으로 만들지 마세요.
결과 보고를 위해 다른 thread로 회신할 권한을 자동 추정하지 마세요.
읽기 권한이 있는 검토자가 보고서/진행 기록을 조회하는 경로를 우선 사용합니다.
```

## 보고서 검토 기준

- CLI 도움말만 확인한 보고: 명령 지원 증거이며 실제 전송/연동 증거가 아니다.
- Message-id만 있는 보고: 호스트 접수 증거이며 receiver claim/완료 증거가 아니다.
- Message-id가 없어도 명확한 접수 응답은 별도 근거가 될 수 있다. ThreadId와 messageId를 구분한다.
- Receiver claim/finish와 evidence까지 대조한 보고: 해당 외부 환경의 E2E 증거로 기록한다.
- 외부 보고를 이 Mac의 직접 재현 결과로 바꾸거나 서로 다른 Baton 버전의 결과를 합치지 않는다.
