# 4단계. 관측성

- 완료일: 2026-12-01
- 관련 코드: `ansible/roles/{node_exporter,auditd,fluentbit,victoriametrics,alerting,opensearch,grafana}`, `observability/`, `chaos/alert-drill.sh`, `app/app.py`(지표)
- 결과 파일: `docs/reports/alerts/20261201-120034-baseline/`, `docs/reports/observability/`

## 1. 목표

장애가 났을 때 **사람이 알아채기 전에 시스템이 알려 주고**, 사고 뒤에 **무슨 일이 있었는지 되짚을 수 있게** 한다.
3단계에서 확인한 것(백업이 멈춰도 실패로 기록되지 않는다, 재시작 뒤 WAL이 올라가지 않는다, OSD는 스스로 돌아오지 않는다)을 사람이 기억하는 대신 지표와 알림이 감시하게 한다.

## 2. 구성

모든 것이 `ti-obs-1`(192.168.80.41) 한 대에 있다.

| 구성 요소 | 버전 | 포트 | 역할 |
|---|---|---|---|
| VictoriaMetrics(단일 노드) | v1.157.0 | 8428 | 지표 수집(15초 주기)과 저장(30일) |
| vmalert | v1.157.0 | 8880(로컬) | 알림 규칙 13개를 15초마다 평가 |
| Alertmanager | 0.26.0(Ubuntu 패키지) | 9093 | 알림을 이름과 호스트로 묶어 보냄 |
| 알림 수신기 `ti-alert-sink` | 직접 작성 | 9099(로컬) | 통지를 `/var/log/ti-alerts/notifications.jsonl`에 한 줄씩 기록. 사람이 읽는 `alerts.log`(받은 시각, 발생/해소, 이름, 대상)도 함께 남긴다 |
| blackbox exporter | 0.24.0(Ubuntu 패키지) | 9115(로컬) | 바깥에서 `/healthz`를 두드림 |
| OpenSearch(단일 노드) | 3.10.1 | 9200 | 로그 저장(14일 뒤 삭제) |
| Grafana | 13.3.2 | 3000 | 대시보드 2개(운영 현황, 로그) |

각 VM에 둔 수집기:

| 수집기 | 대상 | 내보내는 것 |
|---|---|---|
| node exporter 1.7.0 | 5대 | 시스템 지표 + textfile 지표(15초마다 갱신) |
| `ti-metrics-textfile` | 5대 | 백업 결과 파일 → `ti_backup_last_*`. DB에서는 WAL 보관 상태 → `ti_pg_*` |
| 앱 `/metrics` | web 2대 | 요청 수(경로·상태별), 응답 시간 히스토그램. Nginx가 관측 서버에만 열어 준다 |
| Ceph mgr 지표 모듈 | backup | 클러스터 상태, OSD up/down, PG, 용량 |
| auditd 3.1.2 | 5대 | 규칙 6종(계정·권한, sshd 설정, 백업 키 접근, 감사 설정, root 권한 명령, 시각 변경) |
| Fluent Bit 5.2.1 | 5대 | systemd 저널, 감사 로그, Nginx 접근 로그(web), PostgreSQL 로그(db) → OpenSearch |
| `backup/restore-verify.sh` | 호스트 | 복구 검증의 판정과 소요 시간을 VictoriaMetrics에 밀어 넣음 |

알림 규칙(`observability/rules/ti.yml`)과 대기 시간(`for`):

| 묶음 | 규칙 |
|---|---|
| 가용성 | `TargetDown`(1분), `ServiceProbeFailed`(30초), `HighErrorRate`(1분) |
| 데이터베이스 | `PostgresDown`(30초), `WalArchiveStuck`(2분) |
| 백업 | `BackupFailed`(즉시), `BackupStale`(5분), `RestoreVerifyFailed`(즉시), `RestoreVerifyStale`(5분) |
| 저장소 | `CephNotHealthy`(1분), `CephOsdDown`(30초) |
| 자원 | `DiskSpaceLow`(5분), `MemoryLow`(5분) |

수집 대상 목록은 Ansible 인벤토리에서 만든다. VM을 추가하고 `make config`를 돌리면 수집 대상에 들어간다.

## 3. 결정과 근거

| 결정 | 근거 | 택하지 않은 것 |
|---|---|---|
| 지표는 VictoriaMetrics 단일 노드가 수집까지 | VM 5대 규모에서 수집기를 따로 둘 이유가 없다. 프로세스 하나, 설정은 Prometheus와 같은 형식 | Prometheus, vmagent 분리 |
| node exporter·Alertmanager·blackbox는 Ubuntu 패키지 | 보안 업데이트를 apt로 받는다. 최신 기능이 필요하지 않다 | 업스트림 바이너리 |
| 백업 상태는 textfile 지표로 | 백업 스크립트가 이미 결과 파일을 남긴다(2단계). 읽어서 형식만 바꾸면 된다 | 백업 스크립트가 직접 지표를 밀어 넣음(관측 서버가 죽으면 백업이 영향받는다) |
| 종료 코드와 함께 **마지막으로 끝난 시각**을 내보냄 | 끝나지 않는 백업은 실패로 기록되지 않는다(006) | 종료 코드만 |
| WAL 보관은 **대기 파일 수**로 감시 | 저장소에 닿지 못하면 보관 명령이 돌아오지 않아 `failed_count`가 오르지 않는다(006) | `failed_count` 증가 |
| 서비스는 바깥에서 `/healthz`를 두드림 | 프로세스가 떠 있어도 DB에 닿지 못하면 장애다 | 프로세스 생존 여부 |
| 복구 검증 결과를 지표로 | "백업이 있다"가 아니라 "복구된다"가 깨졌을 때 알림이 와야 한다 | 리포트 파일만 남김 |
| 알림은 파일에 적는 수신기로 | 외부 서비스로 보내지 않는 환경에서 "사람에게 갔을 통지가 몇 건인가"를 셀 수 있다. 5단계 비교의 근거 | 메일, 메신저 연동 |
| 대시보드와 데이터 소스는 파일로 배포 | 화면에서 손으로 만든 것은 VM을 다시 만들면 사라진다 | Grafana 화면에서 작성 |
| 대시보드 JSON은 생성기(`observability/gen_dashboards.py`)로 | JSON을 직접 고치면 비교와 검토가 어렵다 | JSON 직접 편집 |
| 감사 규칙은 "사고 뒤에 물어볼 질문"에서 거꾸로 고름 | 전부 남기면 양에 묻힌다. 백업 키 읽기는 사람이 로그인한 세션 것만 남긴다 | CIS 규칙 전체(6단계에서 검토) |
| 감사 규칙 적재는 핸들러가 아니라 상태 확인으로 | 핸들러는 실패한 실행에서 사라져 커널에 옛 규칙이 남았다(007) | 파일이 바뀌면 적재 |
| OpenSearch 보안 플러그인을 끄고 방화벽으로 제한 | 패키지의 데모 인증서는 개인키가 공개돼 있다. 제대로 된 인증서 체계는 범위 밖이다 | 데모 인증서로 TLS |

## 4. 검증

### 수집과 저장

| 확인 | 결과 |
|---|---|
| 수집 대상 | 17개 모두 `up`(node 5, fluentbit 5, app 2, probe 2, ceph 1, alertmanager 1, vmalert 1) |
| 로그 인덱스 | `ti-journal`, `ti-audit`, `ti-nginx`, `ti-postgres` 생성. 클러스터 상태 `green` |
| Grafana | 대시보드 2개 적재, 데이터 소스 상태 점검 `OK`(VictoriaMetrics, 감사 로그, Nginx 로그) |
| `make smoke` | 관측 스택 5개 항목 포함 전부 통과 |
| `make check`, `make lint` | 5대 모두 `changed=0`, 검사 통과 |

### 알림 훈련 (`docs/reports/alerts/20261201-120034-baseline/result.json`)

장애 다섯 가지를 차례로 내고, 기대한 알림이 수신기에 도착하는지와 걸린 시간을 쟀다(`chaos/alert-drill.sh`). 시나리오마다 한 번씩만 실행했다.

| 시나리오 | 낸 장애 | 기대한 알림과 감지 시간(초) | 기대하지 않은 알림 | 통지(발생/해소) |
|---|---|---|---|---|
| app-down | web-1의 앱 중지, 120초 | ServiceProbeFailed 98.9 | TargetDown | 2 / 2 |
| db-down | PostgreSQL 중지, 120초 | ServiceProbeFailed 86.7, PostgresDown 97.8 | HighErrorRate | 5 / 5 |
| osd-down | OSD 1개 강제 종료, 150초 | CephOsdDown 96.7, CephNotHealthy 126.7 | 없음 | 2 / 2 |
| s3-block | DB → 저장소 연결 차단, 400초 | WalArchiveStuck 195.7, BackupFailed 430.6 | 없음 | 2 / 2 |
| verify-fail | 복원본을 훼손한 복구 검증 | RestoreVerifyFailed 97.8 | 없음 | 1 / 1 |

- **놓친 알림은 0건이다.** 기대한 8건(7종)이 모두 도착했고, 장애를 되돌린 뒤 모두 해소 통지가 왔다.
- 통지는 모두 24건(발생 12, 해소 12)이었다.
- `for`가 30초인 규칙도 감지에 87~99초가 걸렸다. 대기 시간 외에 수집·평가·묶음 주기가 더해진 값인데, 어디서 얼마가 걸리는지는 나눠 재지 않았다. 5단계에서 다룬다.
- db-down 한 번에 발생 통지가 5건 나갔다(PostgresDown 1, ServiceProbeFailed 2, HighErrorRate 2). 원인은 하나다. 5단계에서 줄일 대상이다.
- BackupFailed의 430.6초는 백업 제한 시간 300초가 지나야 실패가 기록되기 때문이다. 그 전에 WalArchiveStuck이 195.7초에 먼저 알린다.
- verify-fail의 시간에는 복구 검증 한 번의 실행 시간(약 61초)이 들어 있다.

### 로그와 감사 (`docs/reports/observability/20261201-log-check.json`)

| 확인 | 결과 |
|---|---|
| 백업 키 읽기가 기록되는가 | DB 서버에서 `ops`가 `sudo cat /etc/wal-g/env` → OpenSearch에서 `key="ti-backup-secret"`, `comm="cat"`, `AUID="ops"` 1건 검색. **처음에는 0건이었다**(007) |
| db-down 동안의 Nginx 5xx | 503 응답 17건(web-1 8건, web-2 9건) 검색 |
| db-down 때의 PostgreSQL 종료 로그 | `shutting down` 1건 검색 |
| 백업 유닛의 저널 | `ti-pg-backup@delta` 유닛 로그 31건 검색 |

## 5. 겪은 문제

- [007. 감사 규칙 파일은 맞는데 커널에는 옛 규칙이 올라가 있었음](../troubleshooting/007-audit-rules-not-loaded.md): 감사 기록을 실제로 일으켜 보고서야 드러났다.
- 템플릿의 `${#files[@]}`(bash 배열 길이)가 Jinja의 주석 시작(`{#`)으로 읽혀 배포가 실패했다. `${files[*]}`가 비었는지로 바꿨다.
- 없는 디렉터리에 감사 규칙을 걸면 `augenrules --load`가 그 줄에서 멈춘다. 규칙 파일을 VM 역할별 템플릿으로 바꾸고, 감시할 디렉터리가 만들어진 뒤에 적용하도록 순서를 옮겼다.
- Grafana 13에서 `grafana-cli`가 설정 경로를 찾지 못했다. `grafana cli --homepath /usr/share/grafana`로 바꿨다.
- OpenSearch가 `yellow`에 머물렀다. 보관 정책 플러그인의 내부 인덱스가 복제본 1로 만들어지는데 노드가 하나라 둘 곳이 없었다. 복제본 수를 0으로 맞췄다. `make smoke`가 이를 잡았다.
- 호스트가 한 번 밀어 넣는 복구 검증 지표는 5분 뒤 조회에서 사라진다. 규칙과 대시보드에서 `last_over_time()`으로 마지막 값을 거슬러 읽게 했다.

## 6. 한계와 확인하지 않은 것

- **관측 서버가 한 대다.** `ti-obs-1`이 죽으면 지표, 로그, 알림이 함께 사라지고, 그 사실을 알려 줄 것이 없다. 관측 스택을 바깥에서 감시하는 장치는 만들지 않았다.
- **알림은 사람에게 가지 않는다.** 수신기는 파일에 적을 뿐이다. 실제 호출 수단(메일, 메신저)은 연결하지 않았다.
- 알림 훈련은 시나리오마다 한 번씩만 돌렸다. 감지 시간은 범위가 아니라 한 번의 관측값이다.
- 감지 시간은 호스트 시계(장애 시각)와 관측 서버 시계(통지 도착)의 차이다. 두 시계의 차이를 재지 않았다(둘 다 chrony로 동기화한다).
- 훈련하지 않은 규칙: `BackupStale`, `RestoreVerifyStale`, `DiskSpaceLow`, `MemoryLow`. `HighErrorRate`와 `TargetDown`은 다른 시나리오에서 딸려 나온 것만 봤다.
- 복구 검증을 한 번도 돌리지 않은 환경에서는 `RestoreVerifyStale`이 울리지 않는다(지표가 아예 없다). 야간 타이머가 아직 꺼져 있어, 지금은 26시간 뒤 이 알림이 울린다.
- 감사 규칙은 백업 키 읽기 한 가지만 실제로 일으켜 확인했다. `ti-root-cmd`는 Ansible 실행까지 전부 기록해 양이 많다.
- OpenSearch와 VictoriaMetrics, Grafana(로그인 제외)에 인증과 TLS가 없다. 서비스 대역(192.168.80.0/24)에서만 닿도록 방화벽으로 막았을 뿐이다.
- 로그 보관 14일, 지표 보관 30일은 설정만 했다. 기간이 지나 실제로 지워지는 것은 보지 못했다.
- 관측 서버가 내려갔다 돌아올 때 Fluent Bit가 쌓아 둔 로그를 다시 보내는지 시험하지 않았다.
- 대시보드는 Grafana가 오류 없이 적재한 것과 데이터 소스 상태만 확인했다. 패널을 화면으로 열어 보지 않았다(이 서버에 브라우저가 없다).
- Mac에서 Grafana를 보려면 SSH 포트 전달이 필요하다(7절). 호스트 방화벽은 건드리지 않았다.

## 7. 직접 해보기

```
# Mac에서 Grafana 보기(포트 전달). 브라우저에서 http://localhost:3000, 계정 admin
ssh -L 3000:192.168.80.41:3000 ywlee@192.168.0.12
# 비밀번호(서버에서): cat ~/project/ansible/.secrets/grafana_admin_password

# 호스트에서
curl -s 'http://192.168.80.41:8428/api/v1/query?query=up' | jq '.data.result[] | {job: .metric.job, host: .metric.host, up: .value[1]}'
curl -s http://192.168.80.41:9093/api/v2/alerts | jq '.[].labels.alertname'
curl -s 'http://192.168.80.41:9200/_cat/indices/ti-*?v'
chaos/alert-drill.sh app-down          # 앱을 멈추고 알림이 오는지 본다(약 5분)
python3 observability/gen_dashboards.py && make config   # 대시보드를 고친 뒤

# 관측 서버(192.168.80.41)에서
tail -f /var/log/ti-alerts/notifications.jsonl | jq -c '{status, alerts: [.alerts[].labels.alertname]}'

# 고장 내 볼 것
#  - web-1에서 sudo systemctl stop tiapp → 약 1분 반 뒤 수신기 파일에 ServiceProbeFailed
#  - DB 서버에서 sudo cat /etc/wal-g/env → Grafana "Infra Failure Drill 로그" 대시보드의 감사 기록 패널
#  - 아무 VM에서 sudo auditctl -D (규칙 전부 삭제) 뒤 make config → auditd 역할이 다시 적재하는가
```

## 12/2 감사 뒤 정정

- 2절의 구성 표는 12/1에 이 단계를 마친 시점의 값이다. 지금은 VM이 6대이고(로드밸런서 추가), 알림 규칙은 17개다.
- **DB 서버 자체가 죽으면 `PostgresDown`이 울리지 않았다.** `ti_pg_up`은 DB 서버 안의 수집기가 내므로 서버가 죽으면 0이 되지 않고 사라진다. 규칙이 DB 서버의 수집 상태(`up`)도 보게 고쳤다. DB VM의 전원을 끊는 훈련(`chaos/alert-drill.sh db-vm-down`)에서 고치기 전에는 `PostgresDown`이 오지 않고 발생 통지 3건, 고친 뒤에는 57.6초에 도착하고 발생 통지 2건이었다(`reports/alerts/20261202-014259-dbvm-before`, `-020041-dbvm-after-2`).
- 백업 결과 지표가 없는 서버, 돌지 않거나 오류로 끝난 드리프트 점검을 알리는 규칙 셋을 넣었다(`BackupMetricMissing`, `DriftCheckStale`, `DriftCheckFailed`). 적재만 확인했고 실제로 울려 보지는 않았다.
- Fluent Bit이 큰 묶음 응답을 실패로 처리해 같은 로그를 다시 보내고 있었다. 문서 ID를 내용에서 만들고 응답 버퍼를 키웠다. 적용 뒤 6대에서 해당 경고는 0건이다. 중복 문서 수를 전후로 세지는 않았다.

근거: `docs/reports/audit/20261202-fixes/`와 표에 적은 결과 디렉터리. 전체 목록은 [paper.md](../paper.md) 10.4·10.5절.

## 8. 그림

| 그림 | 내용 |
|---|---|
| [그림 17](../figures/internal/observability-stack.png) | 관측 스택의 구조와 데이터 흐름 |
| [그림 18](../figures/internal/alert-sequence-1.png) · [그림 18-2](../figures/internal/alert-sequence-2.png) | 알림 한 건이 수신기에 도착하기까지의 순서 |
| [그림 19](../figures/internal/signal-decision.png) | 무엇을 신호로 삼을 것인가: 놓치는 실패 → 택한 신호 → 규칙 |
| [그림 20](../figures/internal/alert-drill.png) | 알림 훈련의 시나리오별 감지 시간(실측) |
| [그림 1](../figures/internal/architecture.png) | (수정) 관측 서버를 구현된 것으로 표시 |
