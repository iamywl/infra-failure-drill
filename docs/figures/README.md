# 그림 목록

모든 그림은 `gen_figures.py`가 배치를 정하고 [FigCraft](https://github.com/storytold/figcraft) CLI가 그린다.
`make figures`를 실행하면 그림마다 파일 세 개가 생긴다.

| 확장자 | 용도 |
|---|---|
| `.figcraft` | 편집 가능한 원본. FigCraft 앱에서 열어 손으로 다듬을 수 있다 |
| `.svg` | 문서와 웹용 벡터 |
| `.png` | 이력서와 발표 자료용 (2배 해상도) |

`make figures`를 다시 실행하면 세 파일을 모두 덮어쓴다. 앱에서 고친 내용을 남기려면 `gen_figures.py`에 반영한다.

## 읽는 법

- 실선 상자: 구현하고 검증한 부분. 검증하지 못한 것은 아래 "그림별 근거와 한계"에 적는다
- 점선 상자: 준비만 됐고 구성은 예정인 부분. 의사결정 그림(4, 11)에서는 검토했지만 택하지 않은 방안, 원인 추적 그림(16)에서는 확인하지 못한 추정
- 굵은 선: 결정적인 확인이나 선택한 방안
- 그림에 적힌 시각과 수치는 실제 실행 기록에서 가져왔다. 추정값은 넣지 않는다.
- 3단계 그림(12, 14, 15, 16)의 측정값은 `gen_figures.py`가 `docs/reports/` 아래 결과 파일에서 직접 읽는다. 결과 파일이 바뀌면 `make figures`로 그림도 바뀐다.
- 4단계 그림(17~20)의 포트, 주기, 규칙 이름과 식은 `gen_figures.py`가 설정 파일(`ansible/group_vars/all/main.yml`, `observability/rules/ti.yml`, `observability/alertmanager.yml` 등)에서 직접 읽는다. 그림 17에서는 실선이 지표, 점선이 로그, 굵은 선이 알림 경로다.
- 5단계 그림(21~23)의 통지 수와 감지 시간은 `gen_figures.py`가 `docs/reports/alerts/comparison.json`이 가리키는 실행들의 원자료(`scenarios.jsonl`, `notifications.jsonl`, `alerts-at-hold-end-*.json`)에서 다시 계산한다. 계산한 값이 `comparison.json`과 다르면 그림을 그리지 않고 멈춘다. 흰색은 전(기준선), 채운 것은 후다. 색과 빗금은 쓰지 않는다.
- 6단계 그림(24~26)의 강화 지수와 지적 항목은 `docs/reports/hardening/before.json`, `after.json`에서, 훈련 결과는 `docs/reports/drift/drill-*.json` 가운데 가장 최근 것에서 `gen_figures.py`가 직접 읽는다. 그림 24는 흰색이 전, 검정이 후다. 그림 26은 검은 원이 잡음·되돌림, ✕가 잡지 못함·남음이고, 회색 줄과 굵은 테두리가 점검이 놓친 주입이다.
- 7단계 그림(27, 28)의 점검 주기·재시도 횟수·확인 조건은 `ansible/rolling-patch.yml`과 `ansible/roles/haproxy/templates/haproxy.cfg.j2`에서, 요청 수와 시각은 `docs/reports/patch/*/`의 `result.json`, `patch.json`, `loadgen.jsonl`, `patch.log`에서 `gen_figures.py`가 직접 읽는다. `result.json`의 건수가 `loadgen.jsonl`에서 다시 센 값과 다르거나 플레이북의 작업 순서가 그림과 달라지면 그림을 그리지 않고 멈춘다. 그림 27의 굵은 테두리는 다음 단계로 넘어가는 확인 조건이다. 그림 28의 흰 구간은 재부팅 명령 전, 회색 구간은 그 뒤, 세로선은 502, ✕는 응답 없음이다.

## 전체

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 1](fig1-architecture.svg) | 구조도 | 호스트 1대 위의 VM 6대, 네트워크 2개, 운영 도구. 단계가 끝날 때마다 갱신한다 | 직접 다룬 환경과 본인의 역할 |

## 1단계: 프로비저닝과 기본 구성

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 2](fig2-provisioning-pipeline.svg) | 흐름도 | `make up`이 실행하는 5단계와 검증 명령 | 반복 업무를 발견하고 개선한 사례 |
| [그림 3](fig3-request-sequence.svg) | 순서도(시퀀스) | 로드밸런서를 거친 주문 생성 요청과 DB 중단 시 상태 점검의 처리 순서 | 각 도구로 무엇을 해결했는지 |
| [그림 4](fig4-troubleshooting-apparmor.svg) | 의사결정 흐름 | VM 시작 실패의 원인을 찾고 해결책을 고른 과정 | 장애나 기술적 문제를 해결한 경험 |
| [그림 5](fig5-failure-timeline.svg) | 시간순 사건 | DB를 직접 멈추고 감지·복구한 실습 | 시행착오에서 배운 것 |
| [그림 6](fig6-access-control.svg) | 접근 경로 | 허용한 경로와 차단한 경로 | 어느 수준까지 직접 다뤘는지 |
| [그림 7](fig7-storage-layout.svg) | 계층 구조 | 공유 원본, 얇은 복제, 분리된 데이터 디스크 | 처음 접한 기술을 학습하고 적용한 과정 |

## 2단계: 백업

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 8](fig8-backup-flow.svg) | 데이터 흐름 | DB와 설정 파일이 암호화돼 Ceph S3에 3중 복제로 저장되는 경로 | 직접 다룬 환경, 각 도구로 무엇을 해결했는지 |
| [그림 9](fig9-backup-schedule.svg) | 일정표 | 하루 백업 일정과 보관 정책 | 반복 업무를 발견하고 개선한 사례 |
| [그림 10](fig10-backup-sequence.svg) | 순서도(시퀀스) | DB 백업 한 번의 실행 순서와 실패 흐름 | 어느 수준까지 직접 다뤘는지 |
| [그림 11](fig11-storage-decision.svg) | 의사결정 흐름 | MinIO 중단을 발견하고 Ceph로 교체한 과정 | 처음 접한 기술을 학습하고 적용한 과정 |

## 3단계: 복구 검증과 장애 주입

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 12](fig12-restore-pipeline.svg) | 흐름도 | `make restore-verify`의 8단계: 격리 VM 생성부터 6개 항목 검증, 판정, VM 삭제까지 | 반복 업무를 발견하고 개선한 사례 |
| [그림 13](fig13-restore-isolation.svg) | 접근 경로 | 격리 VM이 역방향 포트 전달과 읽기 전용 계정으로만 S3에 닿는 구조 | 어느 수준까지 직접 다뤘는지 |
| [그림 14](fig14-chaos-timeline.svg) | 시간순 사건 | 디스크 손실 실험의 순서와 측정 RPO·RTO가 가리키는 구간 | 각 도구로 무엇을 해결했는지 |
| [그림 15](fig15-rpo-comparison.svg) | 측정값(실행별 점) | WAL 보관 주기 60초와 10초의 측정 RPO | 반복 업무를 발견하고 개선한 사례 |
| [그림 16](fig16-archive-timeout-trace.svg) | 의사결정 흐름 | 주기를 줄였는데 손실이 늘어난 원인을 좁혀 간 과정 | 장애나 기술적 문제를 해결한 경험 |

## 4단계: 관측성

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 17](fig17-observability-stack.svg) | 구조도 · 데이터 흐름 | VM 6대의 수집기에서 관측 서버의 지표 저장소, 알림 경로, 로그 저장소, 대시보드까지 | 직접 다룬 환경, 각 도구로 무엇을 해결했는지 |
| [그림 18](fig18-alert-sequence.svg) | 순서도(시퀀스) | 알림 한 건이 수신기에 도착하기까지의 순서와 단계별 대기(설정값) | 어느 수준까지 직접 다뤘는지 |
| [그림 19](fig19-signal-decision.svg) | 의사결정 흐름 | 종료 코드와 오류 횟수가 놓치는 실패, 그래서 택한 신호, 그 신호로 만든 규칙 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |
| [그림 20](fig20-alert-drill.svg) | 측정값(알림별 점) | 알림 훈련의 시나리오별 감지 시간과 놓친 알림. 훈련 결과 파일이 있을 때만 생성된다 | 장애나 기술적 문제를 해결한 경험 |

## 5단계: 알림 개선

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 21](fig21-alert-before-after.svg) | 측정값(막대 · 실행별 점) | 시나리오별 발생 통지 수와 원인 알림의 감지 시간, 개선 전후. 합계와 실행별 값 | 반복 업무를 발견하고 개선한 사례 |
| [그림 22](fig22-db-down-timeline.svg) | 시간순 사건 | db-down 한 번에 나간 통지를 기준선, 개선 1차, 개선 2차로 나란히. 통지된 알림과 억제된 알림 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |
| [그림 23](fig23-inhibition.svg) | 구조도 | 원인 알림이 증상 알림을 억제하는 규칙 세 개와 규칙 식 안에서 막은 한 가지, 억제가 걸리기 위한 설정값 | 각 도구로 무엇을 해결했는지 |

그림 21~23은 `docs/reports/alerts/comparison.json`이 있을 때만 생성된다. 5단계에서 그림 17(묶는 기준), 18(질의 지연 단계), 19(아래 문장)도 함께 고쳤다.

## 6단계: 보안 하드닝과 드리프트 점검

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 24](fig24-hardening-lynis.svg) | 측정값(막대 · 전후) | VM별 Lynis 강화 지수의 전후, 전후로 사라진 지적 ID와 남은 지적 수 | 각 도구로 무엇을 해결했는지 |
| [그림 25](fig25-drift-check-flow.svg) | 흐름도 · 의사결정 | `make drift`에서 Ansible 점검 모드, 리포트, 지표, ConfigDrift 알림, 사람의 판단까지 | 반복 업무를 발견하고 개선한 사례 |
| [그림 26](fig26-drift-drill.svg) | 결과 표 | 손으로 주입한 어긋남 6가지를 드리프트 점검, 동작 확인, `make config`가 각각 잡거나 되돌렸는지 | 장애나 기술적 문제를 해결한 경험, 시행착오에서 배운 것 |

그림 24는 `before.json`과 `after.json`이 모두 있을 때, 그림 26은 훈련 결과 파일이 있을 때만 생성된다. 6단계에서 그림 1(역할 수, 공통 구성, 드리프트 점검 문장), 6(sshd 상자), 17(호스트가 밀어 넣는 지표, 규칙 수)도 함께 고쳤다.

## 7단계: 로드밸런서와 롤링 패치

| 그림 | 종류 | 보여주는 것 | 공고의 이력서 가이드 항목 |
|---|---|---|---|
| [그림 27](fig27-rolling-patch-sequence.svg) | 순서도(시퀀스) | 웹 서버 한 대를 로드밸런서에서 비우고 패치·재부팅·확인한 뒤 되돌리는 순서와 단계별 확인 조건(세션 0, /healthz 200, UP) | 반복 업무를 발견하고 개선한 사례, 어느 수준까지 직접 다뤘는지 |
| [그림 28](fig28-patch-comparison.svg) | 측정값(실행별 막대) · 시간순 사건 | 그냥 패치·재부팅한 실행과 롤링 패치 실행의 보낸 요청·실패한 요청(실행 4개 각각), 두 실행의 서버별 작업 구간과 실패한 요청의 시각 | 장애나 기술적 문제를 해결한 경험, 각 도구로 무엇을 해결했는지 |

그림 28은 `docs/reports/patch/*/result.json`이 있을 때만 생성된다. 7단계에서 그림 1(VM 6대, `ti-lb-1`, 사용자 요청이 로드밸런서로 들어옴, 역할 수), 2·7·8·9(VM 수), 3(로드밸런서가 앞에 있음), 6(로드밸런서의 80·지표 포트·관리 소켓), 17(haproxy 수집, 로드밸런서 경유 탐침)도 함께 고쳤다. 그림 4의 "VM 5대가 모두 시작에 실패"와 그림 24의 VM 5대는 그때의 사실이라 그대로 뒀다.

## 그림별 근거와 한계

- **그림 2**: "VM 6대 시작"은 `terraform/variables.tf`의 `vms`(7단계에서 `lb-1`이 더해졌다)를 따른 것이다. 6대로 늘어난 뒤 `make down && make up`이나 `make check`를 처음부터 다시 돌려 확인했는지는 그림을 그리며 알 수 없었다. 1단계 구성(역할 4개)은 `make down && make up`으로 처음부터 재현되는 것을 확인했다.
  2단계 역할(ceph, walg, restic)을 포함한 전체 재현은 아직 처음부터 돌려보지 않았다. 동작 확인 스크립트도 아직 백업을 검사하지 않는다.
- **그림 3**: 7단계에서 HAProxy를 앞에 넣었다. (가)의 "정상인 서버로 · roundrobin"과 (나)의 점검 주기·실패 횟수·복귀 횟수는 `haproxy.cfg.j2`(`balance roundrobin`, `option httpchk GET /healthz`, `default-server inter 2s fall 2 rise 2`)에서 읽는다. (나)의 503 응답은 1단계에서 웹 서버에 직접 요청해 확인한 것이다. **한계**: DB가 멈춰 두 웹 서버가 함께 빠졌을 때 로드밸런서가 사용자에게 무엇을 돌려주는지는 확인하지 않았고 그림에도 그렇게 적었다. HAProxy가 서버를 실제로 빼는 것은 7단계 훈련의 naive 실행에서 간접적으로만 보인다(그림 28).
- **그림 4**: 전체 과정은 `docs/troubleshooting/001-apparmor-volume-disk.md`에 있다.
- **그림 5**: 16:31:31과 16:32:28은 `ti-db-1`의 systemd 기록, 16:32:13은 Ansible 실행 출력의 시작 시각이다. 두 번의 `make smoke` 실행 시각은 기록하지 않았다.
- **그림 6**: "호스트 → 5432 차단"은 `scripts/smoke-test.sh`가 매번 확인한다. "외부 네트워크에서 직접 접근 불가"는 libvirt NAT의 동작에 따른 것이며, 외부 장비에서 접속을 시도해 확인하지는 않았다. sshd 상자의 "포트 · 에이전트 전달 금지"는 6단계의 `11-ti-hardening-cis.conf`(`AllowTcpForwarding no`, `AllowAgentForwarding no`)에 있는 설정이며, 전달을 실제로 시도해 거부되는지는 확인하지 않았다. 드리프트 훈련에서 DB 서버에 5432 규칙을 더했을 때 이 그림의 "호스트 → 5432 차단" 확인이 실패로 잡아냈다(그림 26). 7단계에서 더한 로드밸런서 구역은 `ansible/roles/haproxy/tasks/main.yml`의 방화벽 작업(80은 서비스 대역, 지표 포트는 관측 서버 IP)과 `haproxy.cfg.j2`(관리 소켓 경로와 mode, 지표 포트)를 읽고 그린 것이다. 지표 포트가 관측 서버 밖에서 막혀 있는지, 관리 소켓을 root가 아닌 계정이 쓸 수 없는지는 시도해 확인하지 않았다. 웹 서버의 80은 여전히 서비스 대역 전체에 열려 있어 로드밸런서를 거치지 않고도 닿는다(그림 아래에 적었다).
- **그림 7**: `ti-lb-1`의 OS 디스크 10GB는 `terraform/variables.tf`의 값이다.
- **그림 8**: 3중 복제 설정, 계정 간 접근 거부, 암호문 저장은 직접 확인했다. OSD 하나를 내린 채 백업과 복구 검증이 되는 것은 3단계에서 확인했다(`docs/reports/storage/`).
- **그림 10**: (가)는 실제로 실행해 확인한 흐름이다. (나)는 DB에서 저장소로 가는 연결을 막고 확인한 흐름이다(`docs/reports/storage/20261201-111340-backup-failure/`).
- **그림 11**: 전체 과정은 `docs/troubleshooting/002-minio-discontinued.md`에 있다. Garage와 SeaweedFS의 특성은 문서 지식에 근거하며 이 환경에서 돌려 비교하지 않았다.
- **그림 12**: 단계와 검증 항목은 `backup/restore-verify.sh`와 `ansible/restore-verify.yml`을 따른다. 소요 시간은 `docs/reports/restore-verify/`에서 가장 최근에 통과한 실행의 JSON에서, 검증기 시험 결과는 `tamper_row`를 넣은 실행의 JSON에서 읽는다. 틀린 암호화 키(`wrong_key`)로 돌린 결과 파일은 없어 그림에 넣지 않았다.
- **그림 13**: 운영 대역(192.168.80.21)과 인터넷(1.1.1.1)에 닿지 않는 것, 읽기 전용 계정의 쓰기·삭제가 거부되는 것은 작업 기록(`docs/HANDOFF.md`)에 확인했다고 적힌 내용이다. 확인 당시의 명령 출력은 저장돼 있지 않다.
- **그림 14**: 시각과 값은 조건이 붙지 않은 10초 주기 디스크 손실 실행 가운데 측정 RPO가 중앙값인 실행의 `result.json`에서 읽는다. ②의 위치는 "장애 시각 − 측정 RPO"로만 알 수 있어 시각을 적지 않았다. 눈금 간격은 실제 시간 비율이 아니다.
- **그림 15**: 조건(`condition`)이 빈 디스크 손실 실행의 `measured_rpo_seconds`만 찍는다. 60초 주기 4회, 10초 주기 6회뿐이라 분포가 아니라 범위를 가늠하는 정도다. 두 묶음은 부하 시간의 무작위 범위가 다르다(`chaos/run-batch.sh`의 `WARMUP_SPAN`).
- **그림 16**: 손실 건수와 측정 RPO는 `result.json`에서 읽는다. ①~④와 "확인" 첫 줄의 시각·건수는 작업 기록에만 있고 원본 로그는 저장하지 않았다. 근본 원인은 추정이며 그림에도 추정으로 표시했다. 전체 과정은 `docs/troubleshooting/005-archive-timeout-after-restart.md`에 있다.
- **그림 1**: `ti-obs-1`의 구성 요소 이름은 `ansible/site.yml`의 관측 스택 역할(victoriametrics, alerting, opensearch, grafana)을 따른다. 역할 수는 `ansible/site.yml`이 쓰는 역할을 `gen_figures.py`가 세어 적는다(6단계에서 hardening이 더해져 15개, 그 가운데 관측 7개). 7단계에서 `ti-lb-1`과 "로드밸런서" 플레이의 haproxy 역할을 그림에 넣고, 역할 수에서 그 플레이를 빼던 임시 조건을 지웠다(지금 16개, 그 가운데 관측 7개). `ti-lb-1`의 사양은 `terraform/variables.tf`, 상태 점검 주기는 `haproxy.cfg.j2`에서 읽는다. "사용자 요청"은 이 환경에서는 호스트의 curl, 부하 생성기(`chaos/loadgen.py`), 관측 서버의 탐침이다. 서비스 네트워크가 NAT라 외부 사용자는 없다. 4단계가 끝나 점선(구성 예정) 상자는 없어졌다. 6단계에서 넣은 "커널 매개변수와 SSH 하드닝"은 `ansible/roles/hardening/tasks/main.yml`의 작업을 가리키고, 드리프트 점검 문장의 야간 타이머 부분은 그림 25와 같은 조회 결과를 따른다(12/2부터 "야간 타이머도 매일 돌린다").
- **그림 17**: 구성 요소와 경로는 `ansible/site.yml`과 관측 역할 7개, `scrape.yml.j2`(수집 대상), `fluent-bit.yaml.j2`(로그 입력과 출력), 각 역할의 방화벽 작업을 읽고 그렸다. 포트와 보관 기간은 `ansible/group_vars/all/main.yml`에서, 규칙 수는 `observability/rules/ti.yml`에서, 대시보드 수는 `observability/dashboards/`에서 읽는다. 변수로 빠져 있지 않은 2020(Fluent Bit), 8880(vmalert), 9115(blackbox exporter)는 템플릿에 적힌 값이다. **설정 파일을 근거로 그린 것이며, 그림을 그리면서 VM에서 포트가 실제로 열려 있는지나 수집 대상이 모두 정상인지를 조회해 확인하지는 않았다.** Alertmanager 상자의 "통지를 묶는 기준"은 `observability/alertmanager.yml`의 `group_by`에서 읽는다(5단계에서 알림 이름 + 호스트에서 알림 이름으로 바뀌었다). 호스트 상자의 드리프트 점검은 6단계에서 더했다(`scripts/drift-check.sh`가 복구 검증과 같은 주소로 지표를 넣는다). 규칙 수는 ConfigDrift가 더해져 14개다. 7단계에서 HAProxy 상자, 지표 수집(`haproxy` 작업, 포트는 `haproxy_metrics_port`), 로드밸런서의 `/healthz`를 두드리는 탐침(`probe` 작업의 `groups['lb']` 대상)을 더했다. 둘 다 `scrape.yml.j2`에 있는지 확인하고 없으면 그림을 그리지 않고 멈춘다. HAProxy 지표를 쓰는 알림 규칙이나 대시보드가 있는지는 이 그림이 다루지 않는다. vmalert가 알림 상태를 VictoriaMetrics에 다시 써 두는 경로(remoteWrite)와 관측 스택이 자기 자신을 수집하는 경로(alertmanager, vmalert 작업)는 그림에서 뺐다.
- **그림 18**: 주기와 대기 시간은 모두 설정값이다. 수집 주기는 `vm_scrape_interval`, 평가 주기는 `vmalert.service.j2`의 `-evaluationInterval`, textfile 갱신은 `node_exporter` 역할의 타이머(`OnUnitActiveSec`), 묶음 대기와 재전송·반복 간격은 `observability/alertmanager.yml`, `for`는 규칙 파일에서 읽는다. ④ 질의 지연은 5단계에서 넣은 단계다. `victoriametrics.service.j2`의 `-search.latencyOffset`과 `vmalert.service.j2`의 `-rule.evalDelay`가 같은 변수(`vm_latency_offset`)를 쓰는지 확인하고 그 값을 읽는다. 두 옵션의 기본값이 30초라는 것은 VictoriaMetrics 문서의 내용이며 그림에서는 설정 파일로 대조할 수 없는 유일한 숫자다. "다음 실행까지 0~15초"는 주기에서 따져 본 범위이지 측정값이 아니다. 단계별 값을 더한 합계는 넣지 않았다. 두 옵션이 겹쳐서 더해지는지, 그 밖에 드러나지 않은 지연이 있는지를 따로 재지 않았기 때문이다. 실제 감지 시간은 그림 20(기준선)과 그림 21(전후)이 보여준다.
- **그림 19**: "놓치는 실패"의 위 두 줄은 `docs/troubleshooting/006-backup-hangs-when-storage-unreachable.md`에서 확인한 사실이다(10분 넘게 끝나지 않은 백업, 차단 6분 동안 0이던 `failed_count`). 세 번째 줄은 1단계 실습(그림 3, 5), 네 번째 줄은 3단계 복구 검증의 동기다. 규칙 이름, 식, `for`, 심각도는 규칙 파일에서 읽는다. 지표 이름은 `ti-metrics-textfile.sh.j2`와 `backup/restore-verify.sh`의 `push_metrics`에 있는 것이다. 네 규칙이 실제 장애에서 울리는지는 알림 훈련(그림 20)이 다루는데, `BackupStale`은 26시간이 지나야 해서 훈련 시나리오에 없다. 이 규칙이 실제로 울리는 것은 확인하지 않았다. 아래쪽 문장은 네 규칙의 식·`for`·심각도를 `observability/baseline/ti.yml`과 지금 규칙 파일에서 비교해, 같으면 "4단계에서 정한 그대로"라고 적는다.
- **그림 20**: `docs/reports/alerts/*-baseline/result.json` 가운데 가장 최근 것을 읽는다. 파일이 없으면 이 그림만 건너뛴다. 감지 시간은 `chaos/alert_report.py`의 정의대로 장애를 낸 시각(호스트 시계)부터 기대한 알림이 담긴 첫 통지가 수신기에 도착한 시각(관측 서버 시계)까지이며, 두 시계의 차이는 보정하지 않았다. 시나리오마다 한 번 실행한 값이라 편차는 알 수 없다. `verify-fail`은 장애 주입이 복구 검증 한 번을 끝까지 돌리는 것이라 그 실행 시간이 감지 시간에 들어 있고, `s3-block`의 `BackupFailed`는 백업이 제한 시간에 끊긴 뒤에야 생긴다. 짧은 세로선(규칙의 `for` + 묶음 대기)은 훈련에 쓴 설정(`rules-used.yml`, `alertmanager-used.yml`)이 지금 설정과 같을 때만 그린다. 5단계에서 설정을 바꾼 뒤로는 그리지 않는다. 파일 선택이 `*-baseline/`로 고정돼 있어 `-baseline-restart`나 `-tuned` 실행은 이 그림에 들어오지 않는다.
- **그림 21**: 전은 `20261201-120034-baseline`과 `20261201-124303-baseline-restart`, 후는 `20261201-124909-tuned`와 `20261201-132636-tuned-2`다(`comparison.json`의 `before_runs`, `after_runs`). 발생 통지 수는 시나리오 창(`t_inject`~`t_end`) 안에 수신기가 받은 firing 통지의 수, 감지 시간은 `t_inject`부터 원인 알림이 담긴 첫 firing 통지의 `received_at`까지다(`chaos/alert_compare.py`와 같은 정의). 합계(12 → 6)는 `comparison.json`의 값이고, 후에 두 번 잰 시나리오(app-down, db-down)는 마지막 실행(tuned-2)을 센다. tuned 한 번만으로 세면 후는 7건이다(db-down 2건). **한계**: 시나리오마다 전 1회, 후 1~2회뿐이다. app-down을 후에 두 번 잰 값이 78.3초와 92.7초로 14.4초 벌어졌는데(두 실행의 Alertmanager 설정은 같고 규칙은 HighErrorRate만 다르다), 이는 전후 차이(대부분 15~20초, verify-fail은 오히려 2.5초 늘었다)와 같은 크기다. 그래서 감지 시간이 줄었다고는 이 그림으로 말할 수 없다. 전후 사이에 PostgresDown의 `for`, `group_wait`, 질의 지연을 함께 바꿨고 변경 하나하나의 효과는 따로 재지 않았다. 통지 수도 반복해 확인한 값이 아니다. 두 시계(호스트, 관측 서버)의 차이는 보정하지 않았다.
- **그림 22**: 세 실행의 db-down을 `scenarios.jsonl`(`t_inject`, `t_restore`)과 `notifications.jsonl`(`received_at`, `status`, `alerts[].labels`)에서 계산해 그린다. 검은 원은 firing 통지 한 건, 흰 원은 `alerts-at-hold-end-db-down.json`에 `suppressed`로 남은 알림이다. 이 파일은 장애를 되돌리기 직전의 한 시점만 기록하므로(`chaos/alert-drill.sh`), 그 전후로 억제가 언제 시작되고 풀렸는지는 그림에 없다. 기준선 실행에는 이 파일이 없다. 왼쪽의 묶는 기준·`group_wait`·억제 규칙 수·`unless` 절 유무는 각 실행 디렉터리의 `alertmanager-used.yml`, `rules-used.yml`에서 읽는다. "억제가 풀린 뒤에 통지됐다"는 것은 개선 1차에서 HighErrorRate가 장애를 되돌리기 직전에 억제돼 있었고 되돌린 뒤 40.3초에 통지된 것에서 읽은 해석이며, Alertmanager의 로그로 확인한 것은 아니다. 해소 통지는 그리지 않았다. 실행마다 한 번씩이다.
- **그림 23**: 억제 규칙 세 개(원인, 증상, `equal`)와 규칙 위의 설명 문장은 `observability/alertmanager.yml`에서, `for`와 심각도, HighErrorRate의 `unless` 절은 `observability/rules/ti.yml`에서 읽는다. 오른쪽의 "먼저 도착하기 위한 설정값"은 설정값을 나란히 적은 것일 뿐이고, 원인 쪽 지표와 증상 쪽 지표가 갱신·수집되는 시점의 차이는 들어 있지 않다. 억제가 실제로 걸린 근거는 개선 뒤 db-down 2회의 스냅샷뿐이다. `group_wait`를 줄였을 때 억제가 늦어 증상이 새는지는 시험하지 않았다. `unless on ()`은 호스트를 가리지 않아, DB가 내려갔던 뒤 3분 동안은 DB와 무관한 5xx 증가도 HighErrorRate로 알리지 않는다. 이 부작용은 측정하지 않았다. 규칙 2(ServiceProbeFailed → TargetDown)는 app-down에서, 규칙 3은 osd-down에서 억제된 것이 각 실행의 스냅샷에 남아 있으나 이 그림에는 넣지 않았다.
- **그림 24**: 값은 모두 `docs/reports/hardening/before.json`과 `after.json`에서 읽는다(`hardening_index`, `suggestions[]`, `warnings[]`, `tests_performed`, `lynis_version`). 형식은 `ansible/security-audit.yml`이 Lynis의 `/var/log/lynis-report.dat`에서 뽑아 만든 것이다. "사라진 지적"은 전의 `suggestions[]`에 있고 후에는 없는 ID, "건수가 준 지적"은 같은 ID의 줄 수가 준 것이다(SSH-7408이 6건에서 3건). **한계**: 강화 지수는 Lynis라는 도구 하나의 채점이며 CIS 벤치마크 준수율이 아니다. 전후를 한 번씩 잰 값이다. 결과 파일에는 ID만 있어, 그림에 적은 ID의 뜻(코어 덤프 설정 등)은 Lynis 검사 목록의 이름을 `gen_figures.py`의 `LYNIS_ID_KO`에 줄여 옮긴 것이고 이 VM들에서 Lynis가 낸 문장과 대조하지 않았다. 사라진 ID가 하드닝의 어느 작업 때문인지도 하나씩 확인하지 않았다. 경고문을 넣었는데도 BANN-7126, BANN-7130이 남아 있는 이유, ti-backup-1만 70인 이유는 알아보지 않았다. 남은 지적 33~35건은 검토하지 않았다. "전"은 1단계 기본 설정과 4단계 auditd가 이미 들어간 상태다.
- **그림 25**: 순서는 `scripts/drift-check.sh`와 `scripts/drift_report.py`를 따른다. 지표 이름은 `drift-check.sh`에서, 규칙의 식·`for`·심각도는 `observability/rules/ti.yml`의 ConfigDrift에서, 타이머 시각은 `backup/systemd/ti-drift-check.timer`에서, 포트는 `ansible/group_vars/all/main.yml`에서 읽는다. 스크립트가 `--check --diff`를 쓰지 않거나 규칙이 이 지표를 쓰지 않게 되면 그림을 그리지 않고 멈춘다. 타이머 상자는 `gen_figures.py`가 호스트의 사용자 systemd를 조회해(`systemctl --user show ti-drift-check.timer`) 그린다. 켜져 있지 않으면 점선에 "설치 전", 켜져 있으면 실선에 예정 시각 실행 여부(`LastTriggerUSec`)를 적는다. 12/2에 그린 그림은 "설치함 · 예정 실행은 아직 없음"이다. **한계**: ⑤~⑥(ConfigDrift 알림이 수신기에 도착하고, 되돌린 뒤 해소되는 것)은 6단계 문서의 검증 절에 확인했다고 적혀 있으나, 그 통지 기록은 `docs/reports/drift/`에 남아 있지 않아 그림을 그리며 대조하지 못했다. ⑦과 그 아래의 두 갈래는 운영 절차이지 자동화가 아니다. 훈련에서 실제로 밟은 것은 "코드가 맞다 → make config" 쪽뿐이고, "VM 쪽 변경이 맞다 → 코드에 반영"은 해 보지 않았다. `ti_drift_last_run_timestamp_seconds`를 쓰는 규칙이 없어 점검이 돌지 않게 된 것은 알림으로 드러나지 않는다(규칙 파일에서 읽어 그림 아래에 적는다).
- **그림 26**: `docs/reports/drift/drill-*.json` 가운데 가장 최근 것(지금은 `drill-20261201-140921.json`)의 `injected[]`, `first_check.found[]`, `smoke_while_drifted`, `after_make_config`, `second_check`를 읽는다. `first_check.found`는 점검 결과 파일(`20261201-140925.json`)과 같은지 대조한다. 훈련 파일에는 "어느 주입을 어느 작업이 잡았는지"가 적혀 있지 않아, 주입마다 그 설정을 관리하는 Ansible 작업 이름에 든 말을 `gen_figures.py`의 `DRIFT_TASK_HINT`에 적어 두고 같은 호스트에서 그 작업이 잡혔을 때만 잡은 것으로 본다(ti-db-1의 두 건을 가르는 근거는 그 표 위의 주석에 있다). 잡힌 작업이나 smoke 실패 항목 가운데 어느 주입에도 잇지 못한 것이 있으면 그림을 그리지 않고 멈춘다. "make config가 되돌렸나"는 같은 실행의 적용 기록(`drill-<실행 ID>-config.log`)에서 그 호스트의 그 작업이 `changed`였는지로 판단하고, 커널 매개변수는 `after_make_config.send_redirects_runtime_value`, 방화벽 규칙은 `extra_firewall_rule_still_present`를 쓴다. 적용 기록이 없으면 재점검 결과로 대신하고 칸에 그렇게 적는다. `smoke_while_drifted.failed_checks`에는 항목이 아닌 마지막 줄("결과: 실패 항목 있음")이 섞여 있어 그림에서는 뺐다(`chaos/drift-drill.sh`의 grep이 그 줄까지 잡는다). **한계**: 주입은 여섯 가지뿐이고, 코드에 없는 것이 더해진 경우는 방화벽 규칙 하나만 넣어 봤다(계정, 패키지, 서비스, cron 작업은 넣지 않았다). 훈련은 두 번 돌렸고 결과가 같았다(`drill-20261201-135908.json`). "놓친 이유"의 문장은 Ansible ufw 작업의 동작에 대한 설명이며, 훈련이 보여 준 것은 "점검과 make config 뒤에도 규칙이 남아 있었다"는 사실까지다. ti-web-1은 잡힌 작업이 둘(파일과 핸들러)이라 지표와 알림의 "작업 수"는 주입 건수와 다르다.
- **그림 27**: 단계 ①~⑧과 시험용 재시작은 `ansible/rolling-patch.yml`의 작업을 순서대로 옮긴 것이고, `gen_figures.py`가 작업 이름·순서·명령(`show servers state app`, `state drain`, `show stat`의 5번째·18번째 열, `/healthz`의 200, `state ready`)·`serial: 1`·`any_errors_fatal`을 플레이북에서 확인한다. 재시도 횟수와 간격(`retries`, `delay`), 재부팅 제한 시간도 거기서 읽는다. 상태 점검 주기와 `fall`·`rise`·`retries`·`redispatch`는 `haproxy.cfg.j2`에서 읽는다. "②·③·⑦을 건너뛴다"는 그 세 작업에만 `when: drain | bool`이 붙어 있는지 확인해 적는다. **한계**: 설정을 근거로 그린 순서도다. "②~⑦ 동안 ti-web-2가 요청을 혼자 받는다"와 "새 요청을 ti-web-1에 보내지 않는다"는 HAProxy의 drain 동작에 대한 설명이며, 훈련 중 서버별 요청 분포를 기록해 확인한 것은 아니다(`loadgen.jsonl`에는 응답한 서버가 남지 않는다). 근거는 rolling 실행 2회에서 실패가 0건이었다는 것까지다. `show stat`의 5번째 열이 현재 세션 수, 18번째 열이 상태라는 것은 HAProxy의 CSV 형식에 따른 것이다. ①의 "정상"은 `show servers state`의 6번째 열이 2인지로 본다. 어느 단계에서 실패해 멈추는 경우(`any_errors_fatal`)는 일부러 만들어 보지 않았다. 멈추면 그 서버는 drain 상태로 남는데 되돌리는 절차는 플레이북에 없다.
- **그림 28**: 실행 4개의 값은 `docs/reports/patch/*/result.json`(`requests_total`, `requests_failed`, `failed_by_status`, `servers`)에서 읽고, `loadgen.jsonl`에서 다시 센 값과 대조한다. "패키지를 실제로 올림"은 `patch.json`의 `packages_changed`, "서비스 재시작 재현"은 `patch.log`에 시험용 재시작 작업이 `changed`로 남았는지, 작업 구간은 `patch.json`의 `t_begin`·`t_reboot`·`t_end`, 실패한 요청의 시각은 `loadgen.jsonl`에서 `ok`가 false인 줄의 `t_send`(응답 없음은 `t_done`까지 선)다. 타임라인의 두 실행은 조건이 같은 재현 실행 가운데 방식별 첫 실행이다(`20261201-145444-naive`, `20261201-145647-rolling`). **한계**: 패키지를 실제로 올린 실행은 naive 한 번뿐이고(`20261201-144950-naive`), 그 뒤로는 올릴 패키지가 없어 나머지 세 번은 앱·Nginx 재시작과 재부팅만 재현했다. 실제 패치를 rolling으로 올린 측정은 없다. 방식마다 2회뿐이라 rolling의 0건은 "이 두 번에서 실패가 없었다"는 뜻이지 실패율이 0이라는 뜻이 아니다. 실행마다 걸린 시간이 달라 보낸 요청 수가 다르므로(2,639건 대 842~972건) 실패 건수를 실행끼리 곧바로 견줄 수 없다. 부하는 초당 10건의 주문 생성 한 종류이고 오래 걸리는 요청은 없었다. 실패의 원인(재시작 중인 서버로 간 요청인지 등)은 `loadgen.jsonl`에 응답한 서버가 남지 않아 요청별로 확인하지 못했다. 실제 패치 실행에서 올라간 패키지 수는 결과 파일에 없어 그림에 넣지 않았다. 시각은 모두 호스트 시계다.

## 논문용 그림 (paper/)

`docs/paper.md`와 제출용 보고서는 `paper/` 아래의 그림을 쓴다. `gen_paper_figures.py`가 만든다(`make figures`에 포함).

- 위의 그림 1~28은 화면 폭에 맞춰 넓게 그려, 종이의 본문 폭에 넣으면 글자가 4~5pt가 된다. 그래서 같은 내용을 지면 폭(캔버스 820, 글자 13 이상)에 맞춰 다시 배치했다. 코드는 `paper_parts/part_a.py`~`part_g.py`에 있다.
- `part_g.py`의 두 장(`network-topology`, `traffic-flows`)은 논문에만 있는 그림이다(paper.md 4.2절). 주소, 스위치 이름, 포트는 12/2에 호스트(`virsh net-dumpxml`, `ip addr`, `nft list ruleset`)와 각 VM(`ufw status`, `ss -ltn`)에서 조회한 값을 손으로 옮긴 것이다. 네트워크나 방화벽 규칙을 바꾸면 그림도 고쳐야 한다(코드에서 자동으로 읽지 않는다).
- 논문용 그림은 도해 양식으로 그린다(12/2에 전부 다시 그림). 규칙과 공통 도형은 `paper_parts/style.py`에 있다: 상자 안에 문장을 쓰지 않고 이름표만 둔다(설명은 캡션), 종류마다 모양이 다르다(처리=사각형, 저장=원통, 사람·바깥=타원, 파일=종이, 판단=마름모), 선은 실선·점선·굵은 실선 셋과 범례, 순서는 ①②③, 측정값은 축과 눈금이 있는 그래프. `part_h.py`는 전체 구조, `part_i.py`는 배경 개념 7장을 이 양식으로 덮어 그린다(한 단 폭 400인 그림이 있다).
- 값과 설정을 읽는 함수는 `gen_figures.py`의 것을 그대로 쓴다. 손으로 옮겨 적은 수치는 없다.
- 파일 이름에는 번호가 없다(`paper/restore-pipeline.png`). 번호는 paper.md에 나오는 순서로 정해지고, 그림 안에서 다른 그림을 가리키는 번호도 그 순서를 따른다. paper.md에서 그림의 순서를 바꾸면 다시 생성한다.
- 캡션은 그림 안에 그리지 않는다. 본문이 단다.
- `alert-sequence`와 `patch-comparison`은 한 장에 들어가지 않아 둘로 나눴다(`-1`, `-2`).
- 원본 그림 아래에 있던 긴 설명 문단은 뺐다. 범례에 해당하는 것은 본문의 캡션으로 옮겼다.

## 배경 개념 (paper.md 2.1절)

논문용 그림으로도 그대로 쓴다(`paper/concept-*.png`).

측정값이 없는 개념도다. 결과 파일을 읽지 않는다. 본문 폭에 그대로 넣어도 읽히도록 좁은 캔버스(820)에 큰 글자로 그렸다.

| 그림 | 보여주는 것 |
|---|---|
| [그림 29](fig29-concept-virtualization.svg) | 가상화의 계층: 호스트, KVM, QEMU 프로세스인 VM, libvirt, AppArmor |
| [그림 30](fig30-concept-iac.svg) | 코드로 만드는 순서, 멱등성, 드리프트 |
| [그림 31](fig31-concept-wal-pitr.svg) | WAL 보관과 시점 복구 |
| [그림 32](fig32-concept-rpo-rto.svg) | RPO와 RTO의 구간 |
| [그림 33](fig33-concept-object-storage.svg) | S3 API와 Ceph의 3중 복제 |
| [그림 34](fig34-concept-observability.svg) | 지표, 로그, 알림의 흐름과 억제 |
| [그림 35](fig35-concept-rolling-patch.svg) | 한 대씩 비우고 패치하는 순서 |
