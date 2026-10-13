# 다중기기 실행 연동 검토 및 계약 보존 기록

## 상태와 승인 경계

- 상태: Superseded (role/agent 계약 보존 결정); 검토 근거와 유지/수정/보류 이력은 보존
- 검토일: 2026-10-05
- 기준: main 38e4ec3 (v0.6.0) + 현재 미커밋 0.7.0.dev2/schema 17
- 승인 범위: 유지/수정/보류 정리와 최소 연동 설계 문서 작성
- 제외: runtime 구현, migration 실행, 기존 변경 삭제/되돌리기, commit/push, 실제 세션 제어
- 사용자 조건: 복수 agent 정책이 미결정이면 role당 agent 하나로 결정하고, 명시적 기존 결정이 있으면 보존하며 충돌을 먼저 보고한다.

## 기존 role/agent 계약 확인

미결정 상태가 아니다. v0.6.0의 README Workstream Routing은 role을 권한 경계로 두고 같은 role의 agent들을 domain workstream으로 구분한다. 현재 문서에도 유지되어 있다.

근거:

- `git show 38e4ec3:README.md`: Workstream Routing 및 명시적 agent identity 사용 지침
- `README.md`: workstream 없는 작업은 target role의 모든 agent에 eligible; 명시적으로 허가된 multi-role operation도 허용
- `docs/agent-usage.md`: broad role 안의 여러 agent domain specialization
- `src/agents_baton/cli.py`: migration 10의 active endpoint unique index는 role_id가 아니라 agent_id 기준; migration 11의 agent_workstreams는 (agent_id, role_id, workstream) 기준
- `tests/workstream-routing.sh`: integration-api, integration-ui, integration-final을 같은 integration role에 두고 라우팅과 fan-in을 검증

결정: 기존 복수 agent/workstream 허용 계약을 보존한다. `role = agent 1개`를 제품 전체 불변 조건으로 새로 확정하지 않는다. 기존 runtime/schema/가이드도 변경하지 않는다. 별도 최소 배치에서 role당 active execution agent 하나를 사용하는 것은 후보 운영 정책이며, 제품 계약 변경이나 승인 완료로 간주하지 않는다.

제품 계약을 단일 agent로 바꾸려면 기존 endpoint/claim/workstream 데이터 처리, multi-role 권한, 병렬 검증과 fan-in 처리량, 호환성 및 migration을 별도 승인해야 한다.

## 용어

| 개념 | 의미 | 재시작/이동 시 |
| --- | --- | --- |
| project_id | workflow 상태의 안정적 namespace; 경로만으로 식별하지 않음 | 동일 프로젝트 유지 |
| role | 작업 범위 및 권한 경계 | 유지; 권한 재검증 |
| agent_id | claim의 안정적 논리 주체 | 같은 책임을 인계받으면 유지 |
| workstream | role 내부 domain routing | 기존 계약 보존 |
| device_id | executor가 실행되는 장치 식별 | 다른 기기 이동 시 변경 |
| session_id | Codex 대화/실행 문맥 식별; Baton endpoint session_id와 구분 | resume 성공이면 재사용 가능, 새 세션이면 변경 |
| process_id | 현재 OS CLI 프로세스 | 재시작마다 변경; 영구 identity로 쓰지 않음 |
| execution_generation | 오래된 실행기를 차단하는 fencing 값 (제안) | 소유권 이전마다 증가 |

agent 하나는 OS 프로세스 하나와 동치가 아니다. 같은 agent의 세션 resume/프로세스 재시작/기기 이동은 identity를 복제하는 일이 아니라 실행 소유권 이전이다. PID나 thread ID는 권한을 부여하지 않는다. 기존 claim 인계는 신규 claim으로 임의 치환하지 않고 소유자 및 작업 상태를 확인한 뒤 승인된 복구 절차를 따른다.

## 유지/수정/보류

| 판단 | 범위 | 이유 |
| --- | --- | --- |
| 유지 | local Baton, handoff/claim, Gate/CR, 감사 및 notification 사실 기록 | workflow 상태와 메시지를 분리하고 transaction으로 작업 소유권 결정 |
| 유지 | milestone readiness, 명시적 close, 유한 shift, late report | queue empty 오판과 무제한 실행 방지 |
| 수정 후보 | evidence 검증 계약 | finished/readiness는 제품 품질 승인과 다름; exit criteria와 기준 revision 확인 필요 |
| 수정 후보 | milestone global stop 범위 | 현재 close는 --end-shift all 필수; 병렬 단계 전체 종료가 의도인지 재결정 필요 |
| 수정 후보 | cancelled required handoff와 범위 축소 | 현 구현은 optional/unlink/milestone cancel이 없어 close 차단 해소 경로 제한 |
| 수정 후보 | shift actor 권한 및 read-only 조회 계약 | 기존 shift 권한 강화는 미결정; 일부 조회가 init_schema를 호출하므로 읽기만 한다고 가정하지 않음 |
| 보류 | hybrid 필수 채택, review queue, 중앙 daemon, 자동 연장 | 지시 전달의 필수 요소 아님; 기존 실행 경계 결정 기록 준수 |
| 보류 | role당 agent 하나의 제품 강제 | 기존 확정 복수 agent 계약과 충돌; 변경 승인 필요 |
| 보류 | check_crs.* 제품 포함 | 현재 docs/change-requests 부재와 subtools 경로 불일치; DB workflow와 별개 |

## 검토 증거와 한계

main 및 저장된 origin/main은 38e4ec3; fetch하지 않아 최신 원격 상태는 미확인이다. 추적 파일 39개에 1,284줄 추가/80줄 삭제가 있고 development 문서와 milestone test는 미추적이다. 별도 feature/baton-cr-workflow 브랜치의 upstream보다 앞선 두 커밋은 main의 조상으로 확인했다.

schema 16/17 계획의 주요 구현은 소스에서 확인했다. 계획의 34개 test 통과는 과거 기록이며 이번에 재실행하지 않았다. git diff --check만 read-only로 확인했다. 개발 문서의 Implemented 상태는 released commit/PR 참조 요구와 현재 local working tree 참조가 맞지 않으므로 향후 릴리스 전에 정리한다.

운영 DB/자격증명 및 실제 CLI 세션을 조사하거나 제어하지 않았다. 기존 설치 버전은 이번 조사에서 실행 확인하지 않았다. AGENTS.md/.agents/skills는 체크아웃과 확인한 상위 경로에서 발견하지 못했다.

후속 설계: `../plans/minimal-multi-device-executor.ko.md`

## 후속 사용자 승인에 따른 대체

2026-10-05 사용자가 경계 중첩 방지를 우선하여 role별 단일 책임 agent와 명시적 작업/수정 범위의 구현을 승인했다. 위 계약 보존 결론과 제품 강제 보류는 `single-agent-role-boundaries.ko.md`로 대체된다. 과거 문구는 당시 조사/결정 이력이며 현재 정책이 아니다.
