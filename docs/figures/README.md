# 그림 목록

그림은 쓰는 곳에 따라 두 벌로 나뉜다.

| 구분 | 위치 | 쓰는 문서 | 수 |
|---|---|---|---|
| 공개 문서용 | `deliverables/figures/` | 보고서(`docs/paper.md`), 레포 첫 화면(`README.md`), 사용 설명서(`USAGE.md`) | 130 |
| 내부 문서용 | `docs/figures/internal/` | 단계 문서(`docs/stages/`), 트러블슈팅 기록(`docs/troubleshooting/`), 이 문서 | 105 |

`gen_paper_figures.py`가 `paper_parts/part_*.py`의 함수로 배치를 정하고 [FigCraft](https://github.com/storytold/figcraft) CLI가 그린다.
어느 그림이 어느 쪽에 들어가는지는 문서의 링크가 정한다(공개 문서가 가리키면 공개용, 내부 문서가 가리키면 내부용, 둘 다면 양쪽에 따로 그린다).
지금은 두 벌을 같은 함수로 그려 내용이 같다. 공개용에만 있는 그림은 열여섯 장이다: 1·3·5·6장의 개념도 아홉 장(`claim-vs-fact`, `ops-cycle`, `job-outcomes`, `handler-lost`, `inhibit-gap`, `two-owners`, `eval-loop`, `load-pacing`, `three-layers`. `paper_parts/part_k.py`, 읽는 값이 없고 시간 축의 간격은 실제 비율이 아니다), 네트워크 두 장(`network-topology`, `traffic-flows`), 개념도 세 장(`metric-absent`, `drift-coverage`, `healthcheck-gap`. 읽는 값이 없고 간격은 설정값이다), 재해 복구를 위에서 아래로 푼 두 장(`concept-dr-drill`, `failure-scope`. `paper_parts/part_j.py`, 읽는 값 없음).
`make figures`를 실행하면 그림마다 파일 세 개가 생긴다.

| 확장자 | 용도 |
|---|---|
| `.figcraft` | 편집 가능한 원본. FigCraft 앱에서 열어 손으로 다듬을 수 있다 |
| `.svg` | 문서와 웹용 벡터 |
| `.png` | 보고서와 발표 자료용 (2배 해상도. 폭 1640px는 두 단, 800px는 한 단) |

`make figures`를 다시 실행하면 세 파일을 모두 덮어쓴다. 앱에서 고친 내용을 남기려면 `paper_parts/`의 코드에 반영한다.

12/2까지는 단계 문서용으로 화면 폭에 맞춰 넓게 그린 그림(`fig1`~`fig35`)이 따로 있었다. 본문 폭으로 줄이면 글자가 읽히지 않아 지웠고, 단계 문서도 같은 도해를 쓰게 바꿨다. 아래 표의 번호(그림 1~35)는 단계 문서가 쓰던 번호를 그대로 둔 것이고, 보고서 안의 번호와는 다르다. 그림 18과 28은 한 장에 들어가지 않아 둘로 나뉘었다(`-1`, `-2`). `gen_figures.py`는 이제 그리는 데 쓰지 않고, 결과 파일과 설정을 읽는 함수와 그리기 기본 도구만 `paper_parts/`가 가져다 쓴다.

## 읽는 법

- 그림은 도해다. 상자 안에는 이름표만 있고 설명은 문서의 캡션과 본문에 있다. 규칙은 `paper_parts/style.py`의 맨 위에 있다.
- 모양: 사각형은 처리(서비스, VM), 원통은 저장(DB, 디스크, 버킷), 타원은 사람과 바깥, 귀를 접은 종이는 파일, 마름모는 판단, 가는 회색 테두리는 묶음(호스트, 네트워크)이다.
- 선: 실선은 요청과 데이터, 점선은 제어와 주기적 수집, 굵은 실선은 강조(채택한 경로, 알림 경로)다. 점선 끝의 ✕는 차단이다. 그림마다 아래에 범례가 있다.
- 순서는 ①②③으로 적고 뜻은 캡션에 있다.
- 측정값 그림은 축과 눈금이 있는 그래프다. 값은 `docs/reports/` 아래 결과 파일에서, 포트·주기·규칙 이름은 설정 파일에서 코드가 직접 읽는다. 결과 파일이 바뀌면 `make figures`로 그림도 바뀐다. 손으로 적은 시각이 남아 있는 그림은 아래 "그림별 근거와 한계"에 적었다.

## 전체

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 1](internal/architecture.svg) | 구조도 | 호스트 1대 위의 VM 7대(12/4 ti-db-2 추가), 네트워크 2개, 운영 도구. 단계가 끝날 때마다 갱신한다 | 직접 다룬 환경과 본인의 역할 |

## 1단계: 프로비저닝과 기본 구성

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 2](internal/provisioning-pipeline.svg) | 흐름도 | `make up`이 실행하는 5단계와 검증 명령 | 반복 업무를 발견하고 개선한 사례 |
| [그림 3](internal/request-sequence.svg) | 순서도(시퀀스) | 로드밸런서를 거친 주문 생성 요청과 DB 중단 시 상태 점검의 처리 순서 | 각 도구로 무엇을 해결했는지 |
| [그림 4](internal/troubleshooting-apparmor.svg) | 의사결정 흐름 | VM 시작 실패의 원인을 찾고 해결책을 고른 과정 | 장애나 기술적 문제를 해결한 경험 |
| [그림 5](internal/failure-timeline.svg) | 시간순 사건 | DB를 직접 멈추고 감지·복구한 실습 | 시행착오에서 배운 것 |
| [그림 6](internal/access-control.svg) | 접근 경로 | 허용한 경로와 차단한 경로 | 어느 수준까지 직접 다뤘는지 |
| [그림 7](internal/storage-layout.svg) | 계층 구조 | 공유 원본, 얇은 복제, 분리된 데이터 디스크 | 처음 접한 기술을 학습하고 적용한 과정 |
| [그림 36](internal/pr-two-networks.svg) | 도해 | 서비스망과 격리망의 분리 | — |
| [그림 37](internal/st12-prov-decisions.svg) | 도해 | 1단계의 설계 결정 | — |
| [그림 38](internal/st12-prov-checks.svg) | 도해 | 1단계 검증이 닿은 곳 | — |

## 2단계: 백업

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 8](internal/backup-flow.svg) | 데이터 흐름 | DB와 설정 파일이 암호화돼 Ceph S3에 3중 복제로 저장되는 경로 | 직접 다룬 환경, 각 도구로 무엇을 해결했는지 |
| [그림 9](internal/backup-schedule.svg) | 일정표 | 하루 백업 일정과 보관 정책(12/1~12/3 정책. 12/4 변경은 그림 39) | 반복 업무를 발견하고 개선한 사례 |
| [그림 10](internal/backup-sequence.svg) | 순서도(시퀀스) | DB 백업 한 번의 실행 순서와 실패 흐름 | 어느 수준까지 직접 다뤘는지 |
| [그림 11](internal/storage-decision.svg) | 의사결정 흐름 | MinIO 중단을 발견하고 Ceph로 교체한 과정 | 처음 접한 기술을 학습하고 적용한 과정 |
| [그림 39](internal/r5b-backup-events.svg) | 도해 | 백업의 이벤트 → 처리 → 저장(12/4 정책: 일요일 전체, 월~토 변경분, 2개 보관) | — |
| [그림 40](internal/ev-bucket-isolation.svg) | 도해 | 계정별 버킷 접근 | — |
| [그림 41](internal/st12-backup-decisions.svg) | 도해 | 2단계의 설계 결정 | — |
| [그림 42](internal/st12-backup-checks.svg) | 도해 | 2단계 검증이 닿은 곳(12/1, VM 5대) | — |

## 3단계: 복구 검증과 장애 주입

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 12](internal/restore-pipeline.svg) | 흐름도 | `make restore-verify`의 8단계: 격리 VM 생성부터 6개 항목 검증, 판정, VM 삭제까지 | 반복 업무를 발견하고 개선한 사례 |
| [그림 13](internal/restore-isolation.svg) | 접근 경로 | 격리 VM이 역방향 포트 전달과 읽기 전용 계정으로만 S3에 닿는 구조 | 어느 수준까지 직접 다뤘는지 |
| [그림 14](internal/chaos-timeline.svg) | 시간순 사건 | 디스크 손실 실험의 순서와 측정 RPO·RTO가 가리키는 구간 | 각 도구로 무엇을 해결했는지 |
| [그림 15](internal/rpo-comparison.svg) | 측정값(실행별 점) | WAL 보관 주기 60초와 10초의 측정 RPO | 반복 업무를 발견하고 개선한 사례 |
| [그림 16](internal/archive-timeout-trace.svg) | 의사결정 흐름 | 주기를 줄였는데 손실이 늘어난 원인을 좁혀 간 과정 | 장애나 기술적 문제를 해결한 경험 |
| [그림 43](internal/ds-scope-recovery.svg) | 도해 | 망가지는 범위별로 남는 것, 되살리는 길, 확인한 정도 | — |
| [그림 44](internal/st3-tools-targets.svg) | 도해 | 도구마다 건드리는 곳과 남기는 결과 | — |
| [그림 45](internal/ds-verify-checks.svg) | 도해 | 검증 6개 항목 | — |
| [그림 46](internal/st3-settings-change.svg) | 도해 | 이 단계에서 바꾼 운영 설정 | — |
| [그림 47](internal/st3-decisions.svg) | 도해 | 지키려는 것별로 택한 것과 택하지 않은 것 | — |
| [그림 48](internal/st3-verify-runs.svg) | 그래프 | 복구 검증 정상 실행 4회의 구간별 시간(`docs/reports/restore-verify/<실행>.md`) | — |
| [그림 49](internal/st3-fault-tests.svg) | 도해 | 검증기를 속인 시험 | — |
| [그림 50](internal/ev-chaos-ranges.svg) | 그래프 | 장애 주입의 (a) | — |
| [그림 51](internal/st3-delete-loss.svg) | 그래프 | 주문 전체 삭제 시나리오에서 응답받고 사라진 주문 | — |
| [그림 52](internal/st3-storage-paths.svg) | 도해 | 저장소 장애 두 가지의 경로 | — |
| [그림 53](internal/ev-storage-faults.svg) | 그래프 | 저장소 장애 두 가지의 경과 시간 | — |
| [그림 54](internal/st3-problems.svg) | 도해 | 드러난 곳, 증상, 조치 | — |
| [그림 55](internal/st3-limits.svg) | 도해 | 확인한 범위와 확인하지 않은 것 | — |
| [그림 56](internal/st3-audit-fixes.svg) | 도해 | 결함, 고친 것, 다시 확인한 것 | — |

## 4단계: 관측성

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 17](internal/observability-stack.svg) | 구조도 · 데이터 흐름 | VM 6대의 수집기에서 관측 서버의 지표 저장소, 알림 경로, 로그 저장소, 대시보드까지 | 직접 다룬 환경, 각 도구로 무엇을 해결했는지 |
| [그림 18](internal/alert-sequence-1.svg) · [그림 18-2](internal/alert-sequence-2.svg) | 순서도(시퀀스) | 알림 한 건이 수신기에 도착하기까지의 순서와 단계별 대기(설정값) | 어느 수준까지 직접 다뤘는지 |
| [그림 19](internal/signal-decision.svg) | 의사결정 흐름 | 종료 코드와 오류 횟수가 놓치는 실패, 그래서 택한 신호, 그 신호로 만든 규칙 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |
| [그림 20](internal/alert-drill.svg) | 측정값(알림별 점) | 알림 훈련의 시나리오별 감지 시간과 놓친 알림. 훈련 결과 파일이 있을 때만 생성된다 | 장애나 기술적 문제를 해결한 경험 |
| [그림 57](internal/ds-obs-events.svg) | 도해 | 세 가지 사건이 처리되는 길 | — |
| [그림 58](internal/st45-rules.svg) | 도해 | 알림 규칙 17개와 대기 시간(`for`, 규칙 파일 `observability/rules/ti.yml`에서 읽은 값) | — |
| [그림 59](internal/st45-choices.svg) | 도해 | 4단계에서 택하지 않은 것(점선)과 택한 것 | — |
| [그림 60](internal/st45-targets.svg) | 그래프 | 12/1에 `up`이었던 수집 대상 17개의 종류별 수 | — |
| [그림 61](internal/st45-drill-notices.svg) | 그래프 | 기준선 알림 훈련에서 시나리오마다 수신기가 받은 발생 통지 수(`notifications.jsonl`을 시나리오 구간으로 … | — |
| [그림 62](internal/st45-log-checks.svg) | 도해 | 일부러 일으킨 사건과 그 기록이 검색된 인덱스 | — |
| [그림 63](internal/st45-problems.svg) | 도해 | 4단계에서 부딪힌 문제의 증상, 원인, 해결 | — |
| [그림 64](internal/handler-lost.svg) | 도해 | 감사 규칙이 커널에 올라가지 않은 경과(개념도) | — |
| [그림 65](internal/metric-absent.svg) | 도해 | 지표가 0이 되는 것과 사라지는 것(개념도) | — |

## 5단계: 알림 개선

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 21](internal/alert-before-after.svg) | 측정값(막대 · 실행별 점) | 시나리오별 발생 통지 수와 원인 알림의 감지 시간, 개선 전후. 합계와 실행별 값 | 반복 업무를 발견하고 개선한 사례 |
| [그림 22](internal/db-down-timeline.svg) | 시간순 사건 | db-down 한 번에 나간 통지를 기준선, 개선 1차, 개선 2차로 나란히. 통지된 알림과 억제된 알림 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |
| [그림 23](internal/inhibition.svg) | 구조도 | 원인 알림이 증상 알림을 억제하는 규칙 세 개와 규칙 식 안에서 막은 한 가지, 억제가 걸리기 위한 설정값 | 각 도구로 무엇을 해결했는지 |
| [그림 66](internal/ds-alert-criteria.svg) | 도해 | 알림 설정 변경을 채택하는 기준 | — |
| [그림 67](internal/st45-runs.svg) | 도해 | 전후 비교에 쓴 실행 4개(`docs/reports/alerts/20261201-*`)와 각 실행이 돌린 시나리오(채운 원) | — |
| [그림 68](internal/st45-changes.svg) | 도해 | 알림 설정에서 바꾼 것 | — |
| [그림 69](internal/pr-detect-delay.svg) | 그래프 | `for: 30s` 규칙의 통지까지 걸린 시간(기준선 app-down 한 건의 통지 기록) | — |
| [그림 70](internal/st45-notify-lag.svg) | 그래프 | 발생 상태(`startsAt`)에서 통지 도착까지, app-down 한 건씩(기준선 `20261201-120034-base… | — |
| [그림 71](internal/inhibit-gap.svg) | 도해 | 억제가 풀린 뒤 증상 알림이 나가는 구간(개념도 | — |
| [그림 72](internal/st45-masking.svg) | 도해 | 억제가 별개의 장애를 가리는 경우(개념도, 시험하지 않음) | — |

그림 21~23은 `docs/reports/alerts/comparison.json`이 있을 때만 생성된다.

## 6단계: 보안 하드닝과 드리프트 점검

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 24](internal/hardening-lynis.svg) | 측정값(막대 · 전후) | VM별 Lynis 강화 지수의 전후, 전후로 사라진 지적 ID와 남은 지적 수 | 각 도구로 무엇을 해결했는지 |
| [그림 25](internal/drift-check-flow.svg) | 흐름도 · 의사결정 | `make drift`에서 Ansible 점검 모드, 리포트, 지표, ConfigDrift 알림, 사람의 판단까지 | 반복 업무를 발견하고 개선한 사례 |
| [그림 26](internal/drift-drill.svg) | 결과 표 | 손으로 주입한 어긋남 6가지를 드리프트 점검, 동작 확인, `make config`가 각각 잡거나 되돌렸는지 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |
| [그림 73](internal/ds-hardening-select.svg) | 도해 | 하드닝 항목의 선별 | — |
| [그림 74](internal/drift-coverage.svg) | 도해 | 드리프트 점검이 보는 범위 | — |
| [그림 75](internal/st67-hardening-issues.svg) | 도해 | 6단계에서 겪은 문제 셋 | — |
| [그림 76](internal/ds-ufw-fix.svg) | 도해 | ufw 충돌의 해결 | — |
| [그림 77](internal/st67-fixes-hardening.svg) | 도해 | 12/2 감사에서 드러난 6단계 결함과 조치 | — |
| [그림 78](internal/st67-sysctl-scope.svg) | 도해 | 네트워크 커널 매개변수가 `eth0`에 걸리는 범위 | — |

그림 24는 `before.json`과 `after.json`이 모두 있을 때, 그림 26은 훈련 결과 파일이 있을 때만 생성된다.

## 7단계: 로드밸런서와 롤링 패치

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 27](internal/rolling-patch-sequence.svg) | 순서도(시퀀스) | 웹 서버 한 대를 로드밸런서에서 비우고 패치·재부팅·확인한 뒤 되돌리는 순서와 단계별 확인 조건(세션 0, /healthz 200, UP) | 반복 업무를 발견하고 개선한 사례, 어느 수준까지 직접 다뤘는지 |
| [그림 28](internal/patch-comparison-1.svg) · [그림 28-2](internal/patch-comparison-2.svg) | 측정값(실행별 막대) · 시간순 사건 | 그냥 패치·재부팅한 실행과 롤링 패치 실행의 보낸 요청·실패한 요청(실행 4개 각각), 두 실행의 서버별 작업 구간과 실패한 요청의 시각 | 장애나 기술적 문제를 해결한 경험, 각 도구로 무엇을 해결했는지 |
| [그림 79](internal/st67-lb-components.svg) | 도해 | 로드밸런서와 주변 | — |
| [그림 80](internal/ds-rolling-flow.svg) | 도해 | 웹 서버 한 대의 롤링 패치 판단 흐름(`serial: 1`) | — |
| [그림 81](internal/healthcheck-gap.svg) | 도해 | 상태 점검의 빈틈(개념도 | — |
| [그림 82](internal/load-pacing.svg) | 도해 | 부하 도구가 요청을 보내는 두 방식(개념도 | — |
| [그림 83](internal/st67-real-patch.svg) | 그래프 | 실제 패키지 갱신을 올린 두 실행에서 서버별 작업 구간과 실패한 요청의 시각 | — |
| [그림 84](internal/st67-run-history.svg) | 도해 | 패치 훈련 여섯 번의 순서와 조건(이름은 실행 시각 UTC) | — |
| [그림 85](internal/st67-precheck.svg) | 도해 | 롤링 패치 사전 점검의 정정(`rolling-patch-precheck.txt`) | — |

그림 28은 `docs/reports/patch/*/result.json`이 있을 때만 생성된다.

## 8단계: 추가 복구 시나리오 h~k

h~k는 흐름 글자다. 작업 이름(스크립트 · 결과 파일의 제목)과의 대응은 h = D, i = A, j = B, k = C다. 흐름도 h·i(87, 88)는 `paper_parts/part_r4c.py`(보고서 cz-h·cz-i와 같은 내용을 4회차 번호 약속으로 다시 그림), 나머지는 `paper_parts/part_s8.py`가 그린다. 그림 이름의 s8-a~d는 작업 이름에서 온 것이다(s8-a = i, s8-b = j, s8-c = k, s8-d = h).

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 86](internal/s8-why-added.svg) | 도해 | 처음 시나리오(3단계)가 확인한 것, 비어 있던 곳, 그것을 시험한 추가 시나리오 h~k | 반복 업무를 발견하고 개선한 사례 |
| [그림 87](internal/r4c-h-config-restore.svg) | 흐름도(스윔레인) | h: `/etc` 설정 파손 → Restic 복원 | 각 도구로 무엇을 해결했는지 |
| [그림 88](internal/r4c-i-timeline-branch.svg) | 흐름도(스윔레인) | i: 잘못된 시점 복구 뒤 타임라인(TL) 분기 재복구 | 장애나 기술적 문제를 해결한 경험 |
| [그림 89](internal/s8-b-flow.svg) | 흐름도(스윔레인) | j: 복원 도중 S3 단절(실행 034022 → 035844) | 장애나 기술적 문제를 해결한 경험 |
| [그림 90](internal/s8-c-flow.svg) | 흐름도(스윔레인) | k: 키 교체 뒤 복원(k5 중단, r1 통과) | 시행착오에서 배운 것 |
| [그림 91](internal/s8-wal-restore.svg) | 의사결정 흐름 | restore_command 래퍼(`ti-wal-restore`): 받은 값(wal-g) → 돌려준 값(PostgreSQL) | 장애나 기술적 문제를 해결한 경험 |
| [그림 92](internal/s8-d-result.svg) | 측정값(실행별 구간) | h: 파손부터 정상화까지의 구간(4회) | 어느 수준까지 직접 다뤘는지 |
| [그림 93](internal/s8-a-result.svg) | 측정값(구역별 막대) | i: 응답받은 주문이 1차·2차 복구 뒤 남은 수(지정 · 대조 실행) | 어느 수준까지 직접 다뤘는지 |
| [그림 94](internal/s8-b-result.svg) | 측정값(실행별 구간) | j: 1차 복구 시작부터 최종 쓰기 가능까지(자동 6회, 멈춤 기준 = 차단 → PG 내려감) | 장애나 기술적 문제를 해결한 경험 |
| [그림 95](internal/s8-c-result.svg) | 측정값(경우별 막대) | k: 경우 8개(k1~k6 = 결과 파일 c1~c6, r1·r2)의 복원 시간과 결과 | 시행착오에서 배운 것 |

## 9단계: 복제와 자동 전환, 데이터 규모

9단계 실험은 낱말 이름(쓰기 비용, 주 서버 꺼짐, 대기 서버 꺼짐, 주 서버 고립, Patroni 멈춤, 패킷 손실 40%)으로 쓴다. 스크립트 안의 코드 T1~T5와의 대응은 9단계 문서 부록 표의 "스크립트 코드" 열에만 있다. 96~102는 `paper_parts/part_s9.py`가 처음 그렸고, 5회차에 `part_r5b.py`가 s9-cluster·s9-failover·s9-write-cost·s9-policy·s9-rewind-gap을 같은 이름으로 바꿔 그린다(검은 원 차례, 낱말 이름, 주황 글씨 정리). 103~106은 `part_r5b.py`, 107은 `part_r5c.py`다. 6회차에 102와 107을 `part_r6c.py`가 새 이름(r6c-rewind-gap: 위치 셋 8/BC · 8/D5 · 8/D7, r6c-drill-cuts: DB 입구 이름표)으로 다시 그렸다.

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 96](internal/s9-cluster.svg) | 구조도 | DB 두 대, Patroni, etcd 3대, HAProxy :5432와 주고받는 차례(검은 원 1~7) | 직접 다룬 환경과 본인의 역할 |
| [그림 97](internal/s9-policy.svg) | 의사결정 흐름 | 측정 → 판단 → 정한 것(동기 + 강등 허용, TTL 30) | 기술을 선택한 이유 |
| [그림 98](internal/s9-size-curve.svg) | 측정값(막대) | 데이터 크기(1.2 · 5.4GB)별 백업 · 복원 · 재복제 · 전환 시간 | 어느 수준까지 직접 다뤘는지 |
| [그림 99](internal/s9-disk.svg) | 측정값 | 호스트 디스크 사용량과 정리 | 장애나 기술적 문제를 해결한 경험 |
| [그림 100](internal/s9-write-cost.svg) | 측정값(막대) | 쓰기 비용: 복제 방식 × 왕복 지연의 커밋 지연과 처리량 | 기술을 선택한 이유 |
| [그림 101](internal/s9-failover.svg) | 측정값(막대) | 장애 실험 10회의 쓰기 중단(첫 실패 → 다시 성공)과 손실 | 어느 수준까지 직접 다뤘는지 |
| [그림 102](internal/r6c-rewind-gap.svg) | 도해 | 트러블슈팅 018: 되감은 지점의 WAL이 저장소에만 있음 | 장애나 기술적 문제를 해결한 경험 |
| [그림 103](internal/r5b-lease.svg) | 개념도 | 임대 = 주 서버 열쇠(10초마다 연장, TTL 30), etcd 3대 과반수 | 직접 다룬 환경과 본인의 역할 |
| [그림 104](internal/r5b-sync-degrade.svg) | 도해 | 동기의 강등 허용과 엄격(대기 서버 꺼짐 43.5 · 88.0초, 고립 34.8초) | 기술을 선택한 이유 |
| [그림 105](internal/r5b-failover-lane.svg) | 흐름도(스윔레인) | 주 서버 꺼짐: 열쇠 만료 → 승격 → 로드밸런서 전환(`050827`) | 장애나 기술적 문제를 해결한 경험 |
| [그림 106](internal/r5b-partition-lane.svg) | 흐름도(스윔레인) | 주 서버 고립: 비동기(응답 17.6초, 352건 중 83건 손실, 쓰기 중단 16.4초)와 동기(손실 0, 34.8초) | 장애나 기술적 문제를 해결한 경험 |
| [그림 107](internal/r6c-drill-cuts.svg) | 도해 | 실험마다 끊는 곳(전원, 방화벽, Patroni 멈춤, 패킷 손실) | 어느 수준까지 직접 다뤘는지 |

## 트러블슈팅 기록

트러블슈팅 기록(`docs/troubleshooting/`)은 문서마다 그림 번호를 1부터 따로 매긴다. 첫 열은 기록 번호와 그 문서 안의 번호다.

| 기록 · 그림 | 이름 | 보여주는 것 |
|---|---|---|
| [001 그림 1](internal/troubleshooting-apparmor.svg) | `troubleshooting-apparmor` | 원인을 좁히고 해결책을 고른 과정 |
| [002 그림 1](internal/storage-decision.svg) | `storage-decision` | MinIO 중단을 발견하고 Ceph로 교체한 과정 |
| [003 그림 1](internal/ts-dns-detour.svg) | `ts-dns-detour` | 증상의 층과 원인의 층 |
| [004 그림 1](internal/ts-pitr-timeline.svg) | `ts-pitr-timeline` | 목표 시각 값의 흐름과 DB가 멈춘 구간 |
| [005 그림 1](internal/ts-archive-hypotheses.svg) | `ts-archive-hypotheses` | 손실이 늘어난 원인의 가설과 확인 |
| [005 그림 2](internal/archive-timeout-trace.svg) | `archive-timeout-trace` | 보관 주기를 줄였는데 손실이 늘어난 원인의 추적 |
| [006 그림 1](internal/ts-hang-trace.svg) | `ts-hang-trace` | 끝나지 않는 백업의 추적 |
| [007 그림 1](internal/ts-audit-layers.svg) | `ts-audit-layers` | 감사 규칙 누락의 추적과 고친 확인 |
| [007 그림 2](internal/handler-lost.svg) | `handler-lost` | 세 번의 실행에서 규칙 파일, 적재, 커널의 규칙 |
| [008 그림 1](internal/ts-repo-trace.svg) | `ts-repo-trace` | cloud-init 대기의 원인을 좁힌 과정 |
| [008 그림 2](internal/pr-wait-chain.svg) | `pr-wait-chain` | 상한 없는 기다림의 사슬 |
| [009 그림 1](internal/ts-rename-deps.svg) | `ts-rename-deps` | 옛 경로를 쥔 것과 조치 순서 |

## 그림별 근거와 한계

그림마다 세 가지를 적는다. **읽는 값**은 코드가 결과 파일이나 설정 파일에서 직접 읽어 그리는 것이다. **적어 둔 값**은 그림 코드에 손으로 적은 것이라 원본이 바뀌어도 따라 바뀌지 않는다. **한계**는 그림이 보여 주는 것 가운데 확인하지 못한 것이다.
이름표만 있는 구조도는 읽는 값이 없다. 그런 그림은 무엇을 보고 그렸는지를 적는다.

### 전체와 1단계

- **그림 1** 전체 구조
  - 읽는 값: 없다. VM 이름과 대역은 `terraform/variables.tf`, 역할은 `ansible/site.yml`을 보고 그렸다.
  - "사용자"는 이 환경에서는 호스트의 curl, 부하 생성기(`chaos/loadgen.py`), 관측 서버의 탐침이다. 서비스 네트워크가 NAT라 외부 사용자는 없다.
  - `ti-restore-1`은 복구 검증 때만 생겼다 지워져서 점선으로 그렸다.
- **그림 2** 구축 순서
  - 적어 둔 값: 단계 다섯, 산출물, 역할 이름 7개, 동작 확인 항목 4개. Ansible 역할은 지금 16개인데 그림에는 1·2단계의 7개만 있다. 동작 확인도 지금은 백업 상태와 지표 수집까지 보지만 그림에는 1단계의 4개만 있다.
  - 확인: 빈 상태에서 `make down && make up`으로 전체가 다시 만들어지는 것은 12/2에 한 번 확인했다(약 10분. 실행 로그는 남기지 않았고 `docs/HANDOFF.md`에만 있다).
- **그림 3** 요청 처리 순서
  - 읽는 값: (b)의 점검 경로와 주기, 연속 실패 횟수(`ansible/roles/haproxy/templates/haproxy.cfg.j2`).
  - 적어 둔 값: (a)의 단계와 `roundrobin`, `201`, `503`.
  - 확인: (b)의 503은 1단계에서 웹 서버에 직접 요청해 본 것이다.
  - 한계: DB가 멈춰 두 웹 서버가 함께 빠졌을 때 로드밸런서가 사용자에게 무엇을 돌려주는지는 확인하지 않았다.
- **그림 4** AppArmor 문제 해결
  - 읽는 값: 없다. 과정은 `docs/troubleshooting/001-apparmor-volume-disk.md`에 있다.
  - 채택하지 않은 두 방안(`security_driver = none`, XSLT 변환)을 고르지 않은 이유도 그 문서에 있다.
- **그림 5** DB 중단 실습
  - 적어 둔 값: 시각 셋. 16:31:31과 16:32:28은 `ti-db-1`의 systemd 기록, 16:32:13은 Ansible 실행 출력의 시작 시각이다.
  - 한계: ② 감지와 ⑤ 확인(`make smoke`)은 시각을 기록하지 않아 흰 점으로 순서만 놓았다. 축 위의 위치에는 뜻이 없다. 한 번 한 실습이다.
- **그림 6** 접근 통제
  - 읽는 값: 로드밸런서의 지표 포트(`haproxy_metrics_port`).
  - 적어 둔 값: 나머지 포트와 경로. 각 역할의 방화벽 작업과 `haproxy.cfg.j2`를 보고 그렸다.
  - 확인: "호스트 → 5432 차단"은 `scripts/smoke-test.sh`가 매번 확인한다. 드리프트 훈련에서 DB 서버에 5432 규칙을 더했을 때 이 확인이 실패로 잡았다(그림 26).
  - 한계: "외부 네트워크 → VM 차단"은 libvirt NAT의 동작에 따른 것이고, 외부 장비에서 접속해 보지 않았다. 지표 포트가 관측 서버 밖에서 막혀 있는지, 관리 소켓을 root가 아닌 계정이 쓸 수 없는지도 시도해 보지 않았다.
  - 그림에 없는 것: 웹 서버의 80은 서비스 대역 전체에 열려 있어 로드밸런서를 거치지 않고도 닿는다. 관측 서버와 백업 서버의 포트는 그림 17과 보고서 4.1절의 그림(용도별 통신)에 있다.
- **그림 7** 디스크 구성
  - 적어 둔 값: 디스크 크기와 개수. 12/2에 `terraform/variables.tf`의 `vms`와 대조했고 같았다. 그 파일을 바꾸면 그림 코드도 고쳐야 한다.

### 2단계

- **그림 8** 백업 데이터 흐름
  - 읽는 값: 없다.
  - 확인: 3중 복제 설정, 계정 사이의 접근 거부, 암호문 저장은 2단계에서 직접 확인했다. OSD 하나를 내린 채 백업과 복구 검증이 되는 것은 3단계에서 확인했다(`docs/reports/storage/`).
- **그림 9** 백업 일정
  - 적어 둔 값: 실행 시각. 12/2에 `ansible/group_vars/all/main.yml`(`walg_full_schedule`, `walg_delta_schedule`, `restic_schedule`, `restic_maintenance_schedule`)과 대조했고 같았다.
  - 한계: 타이머가 그 시각에 실제로 돈 기록을 모아 그린 것이 아니라 설정을 그린 것이다.
- **그림 10** 백업 실행 순서
  - 적어 둔 값: 제한 시간 300과 보관 개수 7. 12/2에 `walg_backup_timeout`, `walg_retain_full`과 대조했고 같았다.
  - 확인: (a)는 실제로 실행해 본 흐름이다. (b)는 DB에서 저장소로 가는 연결을 막고 확인했다(`docs/reports/storage/20261201-111340-backup-failure/`, 트러블슈팅 006).
- **그림 11** 저장소 교체 판단
  - 읽는 값: 없다. 과정은 `docs/troubleshooting/002-minio-discontinued.md`에 있다.
  - 한계: Garage와 SeaweedFS의 기각 사유는 문서에서 읽은 것이고 이 환경에서 돌려 비교하지 않았다.

### 3단계

- **그림 12** 복구 검증 파이프라인
  - 읽는 값: 가장 최근에 통과한 실행(`docs/reports/restore-verify/*.json`)의 검증 항목 수. 6개가 아니면 그리지 않고 멈춘다.
  - 적어 둔 값: 단계 ①~⑧과 항목 이름. `backup/restore-verify.sh`와 `ansible/restore-verify.yml`을 보고 그렸다.
  - 그림에 없는 것: 단계별 소요 시간(결과 파일에 있다)과 검증기 시험(`tamper_row`) 결과(보고서 5.5절의 표).
- **그림 13** 격리 구조
  - 읽는 값: 없다.
  - 한계: 격리 VM에서 운영 DB(192.168.80.21)와 인터넷(1.1.1.1)에 닿지 않는 것, 읽기 전용 계정의 쓰기·삭제가 거부되는 것은 작업 기록(`docs/HANDOFF.md`)에 확인했다고 적힌 내용이다. 그때의 명령 출력은 저장돼 있지 않다.
- **그림 14** 장애 주입의 시간 순서
  - 읽는 값: 조건이 붙지 않은 10초 주기 디스크 손실 실행 6회 가운데 측정 RPO가 중앙값인 실행의 `result.json`(각 시각, 측정 RPO, 측정 RTO).
  - 가로축은 실제 시간 비율이다. ③ 장애 주입과 ④ 복구 시작은 1초 안쪽이라 한 점으로 그렸다.
  - 한계: ② 첫 손실 주문의 위치는 기록된 시각이 아니라 "장애 시각 − 측정 RPO"로 계산한 것이다. 실행 하나를 예로 든 그림이다.
- **그림 15** 보관 주기별 측정 RPO
  - 읽는 값: 조건(`condition`)이 빈 디스크 손실 실행의 `measured_rpo_seconds`. 60초 주기 4회, 10초 주기 6회다. 점선은 설정한 주기이지 측정값이 아니다.
  - 한계: 횟수가 적어 분포가 아니라 범위를 가늠하는 정도다. 두 묶음은 부하 시간의 무작위 범위가 다르다(`chaos/run-batch.sh`의 `WARMUP_SPAN`).
- **그림 16** 보관 주기를 줄였는데 손실이 늘어난 원인
  - 읽는 값: (a)의 응답받은 주문 수와 손실 건수(실행 `20261201-101539`, `20261201-102329`의 `result.json`).
  - 적어 둔 값: (b)의 시각 전부(재시작 두 번, 장애, 첫 자동 전환, 10초 간격의 전환 다섯 번). `docs/troubleshooting/005-archive-timeout-after-restart.md`의 작업 기록에서 옮겼다. `checkpoint_timeout` 300초는 PostgreSQL 기본값이다(설정 파일에서 바꾸지 않았다).
  - 한계: (b)의 시각은 작업 기록에만 있고 원본 로그를 저장하지 않았다. 작업 기록의 장애 시각은 `result.json`과 1초쯤 어긋난다(005에 적었다). 점선으로 그린 구간(재시작부터 `checkpoint_timeout`까지 전환이 없다)은 추정이다. 5분 1초 뒤에 첫 전환이 일어난 것과 맞아떨어진다는 것까지가 근거다.

### 4단계

- **그림 17** 관측 스택
  - 읽는 값: 수집 주기, 보관 기간, node exporter·Ceph·HAProxy의 지표 포트(`ansible/group_vars/all/main.yml`), 규칙 수(`observability/rules/ti.yml`, 지금 17개), 대시보드 수(`observability/dashboards/`). `scrape.yml.j2`에 HAProxy 수집과 로드밸런서 경유 탐침이 없으면 그리지 않고 멈춘다.
  - 적어 둔 값: Fluent Bit의 2020과 탐침 대상의 80(템플릿에 적힌 값), 구성 요소와 선. `ansible/site.yml`, 관측 역할 7개, `scrape.yml.j2`, `fluent-bit.yaml.j2`를 보고 그렸다.
  - 한계: 설정 파일을 근거로 그렸다. 그림을 그리면서 VM에서 포트가 열려 있는지, 수집 대상이 모두 정상인지를 조회하지는 않았다(수집 상태는 `make smoke`가 본다).
  - 그림에 없는 것: vmalert가 알림 상태를 VictoriaMetrics에 다시 쓰는 경로, 관측 스택이 자기 자신을 수집하는 경로, vmalert(8880)와 blackbox exporter(9115)의 포트. 호스트의 "점검 스크립트"는 복구 검증과 드리프트 점검 둘을 묶은 것이다.
- **그림 18** 알림 한 건이 도착하기까지 (두 장)
  - 18은 순서도다. 읽는 값은 없고, 질의 지연 설정(`-search.latencyOffset`과 `-rule.evalDelay`가 같은 변수를 쓰는지)이 없으면 ④가 성립하지 않으므로 그리지 않고 멈춘다.
  - 18-2가 읽는 값: 지표 갱신 주기(`node_exporter` 역할의 타이머), 수집 주기(`vm_scrape_interval`), 평가 주기(`vmalert.service.j2`), 질의 지연(`vm_latency_offset`), 묶음 대기(`observability/alertmanager.yml`), 규칙마다의 `for`(`observability/rules/ti.yml`).
  - 한계: 전부 설정값이다. (a)의 흰 막대는 "0부터 그 주기까지"의 범위이고 가로축의 누적값은 단계별 상한을 그대로 더한 것이다. 측정한 지연이 아니다. 단계들이 실제로 그대로 더해지는지, 드러나지 않은 지연이 더 있는지는 따로 재지 않았다. 실제 감지 시간은 그림 20과 21이 보여 준다.
- **그림 19** 무엇을 신호로 삼을 것인가
  - 읽는 값: 규칙 다섯 개의 `for`와 심각도(규칙 파일).
  - 적어 둔 값: "놓치는 실패" 넷과 "택한 신호" 넷. 앞의 둘(끝나지 않는 백업, 돌아오지 않는 WAL 보관 명령)은 `docs/troubleshooting/006-backup-hangs-when-storage-unreachable.md`에서 확인한 사실이고, 셋째는 1단계 실습(그림 3, 5), 넷째는 3단계 복구 검증의 동기다.
  - 한계: `BackupStale`은 26시간이 지나야 울려서 훈련 시나리오에 없다. 실제로 울리는 것은 확인하지 않았다.
- **그림 20** 알림 훈련의 감지 시간
  - 읽는 값: `docs/reports/alerts/*-baseline/result.json` 가운데 가장 최근 것(지금은 `20261201-120034-baseline`)의 시나리오별 감지 시간과 장애 유지 시간.
  - 감지 시간의 정의(`chaos/alert_report.py`): 장애를 낸 시각(호스트 시계)부터 기대한 알림이 담긴 첫 통지가 수신기에 도착한 시각(관측 서버 시계)까지.
  - 한계: 두 시계의 차이는 보정하지 않았다. 시나리오마다 한 번 실행한 값이라 편차는 알 수 없다. `verify-fail`은 장애 주입이 복구 검증 한 번을 끝까지 돌리는 것이라 그 실행 시간이 감지 시간에 들어 있고, `s3-block`의 `BackupFailed`는 백업이 제한 시간에 끊긴 뒤에야 생긴다.
  - 그림에 없는 것: 규칙의 `for` + 묶음 대기를 나타내는 짧은 세로선은 훈련에 쓴 설정(`rules-used.yml`, `alertmanager-used.yml`)이 지금 설정과 같을 때만 그린다. 5단계에서 설정을 바꾼 뒤로는 그려지지 않는다. 파일 선택이 `*-baseline/`으로 고정돼 있어 그 뒤의 실행(`-tuned`, `dbvm-*`, `after-fixes`)은 이 그림에 들어오지 않는다.

### 5단계

- **그림 21** 알림 개선 전후
  - 읽는 값: `docs/reports/alerts/comparison.json`이 가리키는 실행들의 원자료(`scenarios.jsonl`, `notifications.jsonl`). 전은 `20261201-120034-baseline`과 `20261201-124303-baseline-restart`, 후는 `20261201-124909-tuned`(개선 1차)와 `20261201-132636-tuned-2`(개선 2차)다.
  - 정의(`chaos/alert_compare.py`와 같다): 발생 통지 수는 시나리오 창(`t_inject`~`t_end`) 안에 수신기가 받은 firing 통지의 수, 감지 시간은 `t_inject`부터 원인 알림이 담긴 첫 firing 통지의 `received_at`까지.
  - 그림에 없는 것: 합계. `comparison.json`의 합계는 12건 → 6건이고, 후에 두 번 잰 시나리오(app-down, db-down)는 마지막 실행을 센 값이다. 개선 1차만으로 세면 후는 7건이다.
  - 한계: 시나리오마다 전 1회, 후 1~2회뿐이다. app-down을 후에 두 번 잰 값이 78.3초와 92.7초로 14.4초 벌어졌는데, 이는 전후 차이(대부분 15~20초, verify-fail은 오히려 2.5초 늘었다)와 같은 크기다. 그래서 감지 시간이 줄었다고는 이 그림으로 말할 수 없다. 전후 사이에 PostgresDown의 `for`, `group_wait`, 질의 지연을 함께 바꿨고 변경 하나하나의 효과는 따로 재지 않았다. 통지 수도 반복해 확인한 값이 아니다. 두 시계의 차이는 보정하지 않았다.
- **그림 22** db-down의 통지 타임라인
  - 읽는 값: 세 실행의 `scenarios.jsonl`(`t_inject`, `t_restore`)과 `notifications.jsonl`(`received_at`, `status`, `alerts[].labels`). 검은 점은 firing 통지 한 건, 흰 점은 `alerts-at-hold-end-db-down.json`에 `suppressed`로 남은 알림이다.
  - 한계: 흰 점의 파일은 장애를 되돌리기 직전의 한 시점만 기록한다(`chaos/alert-drill.sh`). 억제가 언제 시작되고 풀렸는지는 그림에 없고, 흰 점의 가로 위치도 "되돌리기 직전"이라는 뜻일 뿐이다. 기준선 실행에는 이 파일이 없다. 개선 1차에서 HighErrorRate가 되돌린 뒤에 통지된 것을 "억제가 풀려서"라고 읽는 것은 해석이며 Alertmanager 로그로 확인하지 않았다. 해소 통지는 그리지 않았다. 실행마다 한 번씩이다.
- **그림 23** 억제 구조
  - 읽는 값: 억제 규칙의 원인·증상·`equal`(`observability/alertmanager.yml`), 알림마다의 `for`와 HighErrorRate의 `unless` 절(`observability/rules/ti.yml`). 억제 규칙이 그림의 배치(다섯 쌍)와 달라지면 그리지 않고 멈춘다.
  - `unless` 절에는 12/2부터 조건이 둘인데(DB 지표가 0, 또는 DB 서버의 수집 상태) 그림의 마름모에는 첫 조건만 있다.
  - 한계: 억제가 실제로 걸린 근거는 훈련 실행에 남은 스냅샷(`alerts-at-hold-end-*.json`)이다. PostgresDown이 건 억제는 개선 뒤 db-down 2회에, 나머지 두 규칙의 억제는 app-down과 osd-down의 스냅샷에 남아 있다. 그 이상 반복해 확인하지 않았다. 원인 알림이 증상보다 먼저 도착해야 억제가 걸리는데, 두 쪽 지표가 갱신·수집되는 시점의 차이나 `group_wait`를 줄였을 때 증상이 새는지는 시험하지 않았다. `unless on ()`은 호스트를 가리지 않아, DB가 내려갔던 뒤 3분 동안은 DB와 무관한 5xx 증가도 HighErrorRate로 알리지 않는다. 이 부작용은 측정하지 않았다.

### 6단계

- **그림 24** 하드닝 전후
  - 읽는 값: `docs/reports/hardening/before.json`과 `after.json`의 `hardening_index`와 `suggestions[]`의 건수. 형식은 `ansible/security-audit.yml`이 Lynis의 `/var/log/lynis-report.dat`에서 뽑아 만든 것이다.
  - 한계: 강화 지수는 Lynis라는 도구 하나의 채점이며 CIS 벤치마크 준수율이 아니다. 전후를 한 번씩 잰 값이다. VM은 5대다(로드밸런서를 더하기 전에 쟀다). "전"은 1단계 기본 설정과 4단계 auditd가 이미 들어간 상태다. 사라진 지적이 하드닝의 어느 작업 때문인지는 하나씩 확인하지 않았고, 남은 지적 33~35건은 검토하지 않았다. ti-backup-1만 70인 이유도 알아보지 않았다.
  - 그림에 없는 것: 지적 ID별 내역. 6단계 문서(`docs/stages/06-hardening.md`)에 있다.
- **그림 25** 드리프트 점검의 흐름
  - 읽는 값: 타이머 시각(`backup/systemd/ti-drift-check.timer`), 타이머가 켜져 있는지(호스트의 `systemctl --user show ti-drift-check.timer`. 꺼져 있으면 점선 상자가 된다. 12/2에는 켜져 있다). `scripts/drift-check.sh`가 `--check --diff`를 쓰지 않거나 ConfigDrift의 식이 이 스크립트의 지표를 쓰지 않게 되면 그리지 않고 멈춘다.
  - 적어 둔 값: 단계 ①~⑦. `scripts/drift-check.sh`와 `scripts/drift_report.py`를 보고 그렸다.
  - 한계: ⑤~⑥(ConfigDrift 알림이 도착하고 되돌린 뒤 해소되는 것)은 6단계 문서의 검증 절에 확인했다고 적혀 있으나, 그 통지 기록은 `docs/reports/drift/`에 남아 있지 않다. ⑦과 그 아래의 두 갈래는 사람이 하는 절차이지 자동화가 아니다. 훈련에서 실제로 밟은 것은 "코드가 맞다 → make config" 쪽뿐이고, "VM 쪽이 맞다 → 역할 수정"은 해 보지 않았다. 타이머가 예정 시각에 스스로 도는 것은 아직 보지 못했다.
  - 그림에 없는 것: 점검이 돌지 않게 된 경우를 잡는 규칙(`DriftCheckStale`). 규칙 파일에는 있다.
- **그림 26** 드리프트 훈련
  - 읽는 값: `docs/reports/drift/drill-*.json` 가운데 가장 최근 것(지금은 `drill-20261201-140921.json`)의 `injected[]`, `first_check.found[]`, `smoke_while_drifted`, `after_make_config`, `second_check`.
  - 판정 방법: 훈련 파일에는 "어느 주입을 어느 작업이 잡았는지"가 없다. 그래서 주입마다 그 설정을 관리하는 Ansible 작업 이름의 일부를 `gen_figures.py`의 `DRIFT_TASK_HINT`에 적어 두고, 같은 호스트에서 그 작업이 잡혔을 때만 탐지로 본다. 어느 주입에도 잇지 못한 작업이나 실패 항목이 있으면 그리지 않고 멈춘다. "make config 복구"는 적용 기록(`drill-<실행 ID>-config.log`)에서 그 작업이 `changed`였는지로 보고, 커널 매개변수와 방화벽 규칙은 `after_make_config`의 값으로 본다.
  - 한계: 주입은 여섯 가지뿐이고, 코드에 없는 것이 더해진 경우는 방화벽 규칙 하나만 넣어 봤다(계정, 패키지, 서비스, cron 작업은 넣지 않았다). 훈련은 두 번 돌렸고 결과가 같았다(`drill-20261201-135908.json`). 훈련이 보여 준 것은 "점검과 make config 뒤에도 그 규칙이 남아 있었다"는 사실까지이고, 왜 놓치는지(코드에 없는 것은 보지 않는다)는 Ansible의 동작에 대한 설명이다.

### 7단계

- **그림 27** 롤링 패치의 실행 순서
  - 읽는 값: 점검 경로(`haproxy.cfg.j2`). `ansible/rolling-patch.yml`의 작업 이름·순서·명령(`show servers state app`, `state drain`, `show stat`의 5번째·18번째 열, `/healthz`의 200, `state ready`)과 `serial: 1`, `any_errors_fatal`이 그림과 다르면 그리지 않고 멈춘다.
  - "서비스 재시작"은 시험용 작업이다(패치가 일으키는 재시작을 재현한다). 실제 패치에서는 건너뛴다.
  - 한계: 설정을 근거로 그린 순서도다. "비운 구간 동안 웹 서버 2가 모든 요청을 받는다"는 HAProxy의 drain 동작에 대한 설명이며, 서버별 요청 분포를 기록해 확인하지 않았다(`loadgen.jsonl`에는 응답한 서버가 남지 않는다). 근거는 미리 비운 실행 3회에서 실패가 0건이었다는 것까지다. `show stat`의 5번째 열이 현재 세션 수, 18번째 열이 상태라는 것은 HAProxy의 CSV 형식에 따른 것이다. 어느 단계에서 실패해 멈추는 경우는 일부러 만들어 보지 않았다. 멈추면 그 서버는 비운 상태로 남는데 되돌리는 절차는 플레이북에 없다.
- **그림 28** 패치 방식 비교 (두 장)
  - 28이 읽는 값: 실행 6개의 `docs/reports/patch/*/result.json`(`requests_total`, `requests_failed`, `failed_by_status`, `servers`)과 `patch.json`의 `packages_changed`, `patch.log`에 시험용 재시작이 `changed`로 남았는지.
  - 28-2가 읽는 값: 조건이 같은 재현 실행 가운데 방식별 첫 실행(`20261201-145444-naive`, `20261201-145647-rolling`)의 `patch.json`(`t_begin`, `t_reboot`, `t_end`)과 `loadgen.jsonl`에서 `ok`가 false인 줄의 `t_send`(응답 없음은 `t_done`까지 선).
  - 한계: 패키지를 실제로 올린 실행은 방식마다 한 번이다(12/1 그냥 재부팅 2,639건 중 11건 실패, 12/2 미리 비움 2,409건 중 0건). 나머지 넷은 올릴 패키지가 없어 재시작과 재부팅만 재현했다. 미리 비운 실행의 0건은 "이 세 번에서 실패가 없었다"는 뜻이지 실패율이 0이라는 뜻이 아니다.
  - 한계: 실행끼리 실패 건수를 곧바로 견줄 수 없다. 걸린 시간이 달라 보낸 요청 수가 다르고(842~2,639건), 부하 생성기가 12/2부터 정해진 시각에 보내게 바뀌어 12/1의 실행은 장애 중 실패가 적게 잡혔다(같은 조건의 그냥 재부팅이 12/1에 9건, 12/2에 58건). 28-2의 두 실행은 모두 12/1의 것이라 이 영향을 받는다.
  - 한계: 부하는 주문 생성 한 종류이고 오래 걸리는 요청은 없었다. 실패의 원인(재시작 중인 서버로 간 요청인지 등)은 요청별로 확인하지 못했다. 시각은 모두 호스트 시계다.

### 8단계

- **그림 86** 처음 시나리오와의 차이: 읽는 값 없음. 3단계 문서의 그림 43·49와 2단계 그림 42(⑦ 파일 1개 손 복원)를 보고 그렸다.
- **그림 87·88** h·i 흐름도: `part_r4c.py`의 `r4c-h-config-restore`, `r4c-i-timeline-branch`. 근거와 적어 둔 값은 `part_z.py`(cz-h, cz-i) 머리말과 같다. 상자는 일이 일어난 차례로 만들어 검은 원이 그 차례가 되게 했다. i는 TL 표기로 고치고 복구 막대를 "DB 상태: TL 2 → 3 / 3 → 4"와 "재생한 길: TL 2" 두 줄로 나눴다(`20261203-024158-timeline-branch/summary.md`: 두 복구 모두 TL 2의 백업을 씀).
- **그림 89** j 흐름도
  - 읽는 값: `docs/reports/chaos/20261203-034022-mid-restore-cut-replay-kill/`(고치기 전)과 `20261203-035844-mid-restore-cut-replay-kill/`(고친 뒤)의 `result.json`(SIGTERM 횟수, 차단 → 쓰기 가능·PG 내려감·플레이북 끝, 재시도 시간, 최종 주문 수, 손실), `events.jsonl`(축의 시각, SIGTERM 시각), `state-1-after-first.json`(반쪽 승격의 TL). 오른쪽 † 상자는 `20261203-035439-mid-restore-cut-replay/result.json`과 `20261203-032636-mid-restore-cut-replay-kill/summary.md`·`restore-3-manual.json`.
  - 적어 둔 값: TL 번호(결과의 `start_timeline`과 WAL 파일 이름 앞 8자리에서 계산), 칸 순서, "SIGTERM 5번 = 스크립트 1 + 손 4"(032636 `summary.md`).
  - 한계: 조건마다 1회. DROP 규칙의 위치(DB 서버의 iptables)는 `chaos/mid-restore-cut.sh`에서 옮겼다.
- **그림 90** k 흐름도
  - 읽는 값: `key-rotation/20261203-050413/result.json`(키 지문, 반영 시간, 부하), `case-c5-*.json`, `20261203-053105-recheck/case-r1-*.json`, 두 `events.jsonl`(축의 시각).
  - 적어 둔 값: 이력 파일 이름 `0000000F.history`(트러블슈팅 013), 칸 순서(보고서 ad-k와 같음), 사후 칸의 복구 검증 8.4초(`restore-verify/20261203-053807.md`). V2 전체 백업을 키 교체와 한 칸에 두었지만 실제로는 k1~k4 뒤(05:19:49)다.
- **그림 91** 래퍼의 판단: 읽는 값 없음. `ansible/roles/walg/files/ti-wal-restore`의 분기를 받은 값 → 돌려준 값 두 칸으로 옮겼다. 옛 키 갈래는 커밋 0a45fe1(k)에서 더한 것이라 j 실행 때는 1이 바로 126이었다. 고치기 전 동작은 트러블슈팅 012와 PostgreSQL 16 문서(restore_command)에 따른 설명이다.
- **그림 92** 읽는 값: 네 실행의 `events.jsonl`(`break`, `restart_issued`, `restore_start`, `restore_end`, `service_end`, `normal`)과 `result.json`(Config RTO, 실패 요청). 첫 판 3회는 넣지 않았다(트러블슈팅 011).
- **그림 93** 읽는 값: 두 실행 `result.json`의 `loadgen.zones`, `timeline`, `orders_deleted_at_fault`. 구역 경계는 스크립트가 정한 것이다(C와 D의 경계 = 2차 복구 시작 뒤 첫 실패 요청의 보낸 시각).
- **그림 94** 읽는 값: 자동 여섯 실행의 `events.jsonl`(`attempt1_start`, `cut`, `attempt1_end`, `attempt2_start`)과 `result.json`(`seconds_cut_to_postmaster_gone`, `seconds_cut_to_attempt_end`, `seconds_cut_to_writable`, `seconds_start_to_writable`, `seconds_attempt1_start_to_final_writable`, 손실). 멈춤의 기준점은 차단 → PG 내려감이고, 플레이북 끝은 "플레이북 끝 기준" 꼬리표를 단다. 수동 실행 `032636`은 시각을 자동으로 기록하지 않아 막대에 넣지 않고 그래프 아래 † 상자에 둔다. 고치기 전 SIGTERM 실행의 합계는 결과 파일의 446.5초다.
- **그림 95** 읽는 값: `key-rotation/*/case-*.json`의 `restore_seconds`, `matches_expected`, `writable`, `fetch.exit_code`, `restored.total_rows`. 경우 설명 문구는 적어 둔 값이다. 경우 이름 k1~k6은 결과 파일 c1~c6이다.

### 9단계

- **그림 96~102** 근거는 `paper_parts/part_s9.py`와 `part_r5b.py` 머리말에 있다. 장애 실험 값은 `docs/reports/replication/<실행 ID>-<모드>/result.json`을 소수 첫째 자리(`f"{x:.1f}"`)로 적는다(24.25 → 24.2, 88.05 → 88.0, 34.75 → 34.8).
- **그림 103~106** 근거는 `part_r5b.py` 머리말. 비동기 고립의 352건 · 83건은 `20261204-052428-partition`의 `loadgen.jsonl`과 `present-items.txt` 대조, +17.6초는 옛 주 서버 Patroni 로그("demoting self because DCS is not accessible")다. "강등은 etcd 기록이 필요"는 Patroni 동작 설명 기준이고 로그로 확인하지 않았다.
- **그림 102(6회차)** 근거는 `part_r6c.py` 머리말. 8/BC = 다시 켤 때 요청한 조각(트러블슈팅 018), 8/D5 = 공통 체크포인트, 8/D7 = 갈라진 곳(`20261204-043524-primary-crash/patroni-log-ti-db-1.txt` 12~13행). 되붙기 범위는 고친 뒤 10회 `events.json`의 `t_rejoin − t_heal`.
- **그림 107** 읽는 값 없음. `chaos/failover-drill.sh` 125~141행에서 모드마다 거는 장애를 옮겼다(고립 = 131~135행의 iptables: 대기 서버 전체와 관측 서버 etcd 2379·2380만 막음).

## 사용 설명서(USAGE.md)의 그림

공개 문서용으로 그린다(`deliverables/figures/`). `part_r5c.py`가 그린다. 읽는 값이 없다.

| 그림 | 보여주는 것 |
|---|---|
| `r5c-usage-route` | 처음 한 시간 코스: 준비 → 5분 점검 → 복원 검증 → 계획된 전환 → ⚠ 고립(비동기) → ⚠ 고립(동기) → 되돌리기 → 끝 확인. 검은 원 차례, 시간은 어림값 |
| `r6c-drill-cuts` | 실험마다 끊는 곳(9단계 그림 107과 같음). 6회차에 r5c-drill-cuts의 이름표를 "DB 입구 / HAProxy :5432"로 |
| `r5c-grafana-tunnel` | Grafana를 보는 길: 브라우저가 있는 기계 → `ssh -L` → 서버 → ti-obs-1:3000 |
| `s9-cluster` | 9단계 클러스터(그림 96과 같음) |

## 결정 기록(docs/decisions/09-replication.md)의 그림

내부 문서용으로 그린다(`internal/`). `part_r6c.py`가 그린다. 근거는 그 파일 머리말에 있다.

| 그림 | 보여주는 것 |
|---|---|
| [결정 지도](internal/r6c-decision-map.svg) | 결정 1~13마다 문제 → 택한 것(청록) → 대가(주황 테두리) → 근거(실행 ID) |
| [고립의 맞바꿈](internal/r6c-partition-tradeoff.svg) | 주 서버 고립: 비동기(16.4초, 83건) · 동기(34.8초, 0건). `052428` · `060535` result.json |

## 보고서에만 있는 그림과 양식

- 5회차(12/4)에 보고서 그림을 `part_r5a.py`(r5a-, 초록~2.3절: 개념 지도, 동기와 비동기, 도구 범위, SSH 역방향, 역할 이름, 도구 지도, 실험 환경)와 `part_r5b.py`(r5b-, 3장~부록: 임대, 장애 전환 흐름, 고립 흐름, 강등, 복구 범위, 복원 격리, 백업 이벤트)로 다시 그렸다. 목록과 근거는 두 파일의 머리말에 있다.

- `part_g.py`의 두 장(`network-topology`, `traffic-flows`)은 단계 문서에 없던 그림이다(paper.md 4.1절). 주소, 스위치 이름, 포트는 12/2에 호스트(`virsh net-dumpxml`, `ip addr`, `nft list ruleset`)와 각 VM(`ufw status`, `ss -ltn`)에서 조회한 값이다.
- `part_h.py`는 전체 구조, `part_i.py`는 배경 개념 7장을 그린다(한 단 폭 400인 그림이 있다).
- 파일 이름에는 번호가 없다(`restore-pipeline.png`). 보고서 안의 번호는 paper.md에 나오는 순서로 정해진다.
- 캡션은 그림 안에 그리지 않는다. 문서가 단다.

## 배경 개념 (paper.md 2.1절)

측정값이 없는 개념도다. 결과 파일을 읽지 않는다. 한 단 폭(캔버스 400)에 맞춰 그렸고 `concept-observability`만 두 단 폭(820)이다.

| 그림 | 보여주는 것 |
|---|---|
| [그림 29](internal/concept-virtualization.svg) | 가상화의 계층: 호스트, KVM, QEMU 프로세스인 VM, libvirt, AppArmor |
| [그림 30](internal/concept-iac.svg) | 코드로 만드는 순서, 멱등성, 드리프트 |
| [그림 31](internal/concept-wal-pitr.svg) | WAL 보관과 시점 복구 |
| [그림 32](internal/concept-rpo-rto.svg) | RPO와 RTO의 구간 |
| [그림 33](internal/concept-object-storage.svg) | S3 API와 Ceph의 3중 복제 |
| [그림 34](internal/concept-observability.svg) | 지표, 로그, 알림의 흐름과 억제 |
| [그림 35](internal/concept-rolling-patch.svg) | 한 대씩 비우고 패치하는 순서 |
