# Infra Failure Drill

호스트 한 대의 KVM 위에 작은 서비스를 올리고, **프로비저닝 → 데이터 보호와 복구 검증 → 관측 → 보안 → 무중단 패치**를 하나의 운영 사이클로 자동화한 실습 프로젝트다.
"구성했다"에서 멈추지 않고, 일부러 고장 내서 잰 숫자와 그 과정에서 틀렸던 것을 함께 남겼다.

![네트워크 구성](deliverables/figures/network-topology.png)

*네트워크 구성. 굵은 가로선은 호스트 안의 가상 스위치, VM 아래 숫자는 주소의 끝자리다. 실선은 허용된 연결, 점선과 ✕는 차단이다.*

![전체 구조](deliverables/figures/architecture.png)

*전체 구조. 호스트 한 대 위의 VM 7대와 네트워크 둘. DB는 두 대(Patroni가 etcd 3대의 임대로 주 서버를 정함, 동기 복제 + 강등 허용)이고 앱은 DB 입구(ti-lb-1의 HAProxy :5432)를 거쳐 그때의 주 서버에 붙는다. 실선은 요청·데이터·명령이 가는 방향(지표·로그·백업 포함), 점선 끝의 ✕는 막힌 길이다. ① Terraform이 만들고 ② Ansible이 구성한다.*

## 무엇을 확인했나

각 값의 출처와 측정 조건, 한계는 단계 문서의 "검증"과 "한계" 절에 있다. 실습 규모(초당 5~20건, 데이터 수천 건~5GB)에서 적은 횟수로 잰 값이다.

| 질문 | 확인한 것 | 문서 |
|---|---|---|
| 백업으로 정말 복구되는가 | 최신 백업을 격리 VM에 복원해 6개 항목을 자동 검증. 복원 시작부터 쓰기 가능까지 7.8~12.9초(정상 실행 11회 모두 통과) | [3단계](docs/stages/03-restore-verification.md) |
| 디스크를 잃으면 얼마나 잃는가 | WAL 보관 주기 60초일 때 측정 RPO 2.7~52.0초(4회), 10초일 때 2.3~8.9초(6회). RTO 11.5~13.6초 | [3단계](docs/stages/03-restore-verification.md) |
| 장애를 알아채는가 | 장애 5종을 내서 기대한 알림 8건(7종)이 모두 도착 | [4단계](docs/stages/04-observability.md) |
| 알림이 과하지 않은가 | 같은 장애에서 발생 통지 12건 → 6건, 원인 알림 누락 0건 | [5단계](docs/stages/05-alert-tuning.md) |
| 설정이 몰래 바뀌면 아는가 | 손으로 바꾼 6건 중 5건을 드리프트 점검이 탐지. 놓친 1건의 이유를 확인 | [6단계](docs/stages/06-hardening.md) |
| 패치할 때 서비스가 끊기는가 | 실제 보안 패치를 미리 비우고 올리면 2,409건 중 실패 0건. 재현 실행에서 그냥 재부팅하면 945건 중 58건 실패 | [7단계](docs/stages/07-rolling-patch.md) |
| DB가 죽으면 넘어가는가, 그 대가는 | 주 서버를 끄면 손실 없이 대기 서버가 넘겨받음(쓰기 중단 34.3 · 36.2초, 첫 실패 → 다시 성공). 비동기는 주 서버 고립 때 응답한 주문 83건(352건 중)을 잃어 동기 복제 + 강등 허용으로 바꾸고 0건 확인(대가: 쓰기 중단 16.4 → 34.8초, 대기 서버 꺼짐 때 43.5초 쓰기 정지). 왕복 40ms면 동기 커밋 42ms. 각 1회 | [9단계](docs/stages/09-replication-failover.md) |

## 하다가 틀렸던 것

측정과 시험이 드러낸 문제들이다. 각 기록은 현상 → 확인한 것 → 원인 → 해결 → 배운 점 순서다.

| 기록 | 한 줄 |
|---|---|
| [001](docs/troubleshooting/001-apparmor-volume-disk.md) | AppArmor가 VM 디스크를 막아 VM이 뜨지 않음 |
| [002](docs/troubleshooting/002-minio-discontinued.md) | 계획한 저장소(MinIO)가 배포를 중단해 Ceph로 교체 |
| [003](docs/troubleshooting/003-restore-image-build-no-network.md) | 이미지 빌드 환경의 네트워크가 꺼져 있었는데 DNS부터 의심함 |
| [004](docs/troubleshooting/004-recovery-target-time-format.md) | 복구 목표 시각의 형식 오류로 운영 DB가 멈춤 |
| [005](docs/troubleshooting/005-archive-timeout-after-restart.md) | WAL 보관 주기를 줄였는데 손실이 늘어남: 재시작 뒤 약 5분간 WAL이 올라가지 않았다 |
| [006](docs/troubleshooting/006-backup-hangs-when-storage-unreachable.md) | 저장소에 닿지 못하면 백업이 실패하지 않고 멈춰 있음 |
| [007](docs/troubleshooting/007-audit-rules-not-loaded.md) | 감사 규칙 파일은 맞는데 커널에는 옛 규칙이 올라가 있었음 |
| [008](docs/troubleshooting/008-ubuntu-archive-outage.md) | 기본 패키지 저장소 장애로 새 VM 구성이 멈춤 |
| [014](docs/troubleshooting/014-terraform-volume-resize-replaces-disk.md) | 디스크 크기만 바꾼 Terraform 계획이 볼륨 교체(백업 삭제)였음 |
| [015](docs/troubleshooting/015-ceph-bulk-pool-pg-overflow.md) | OSD 교체 뒤 Ceph의 PG 수 초과 경고 |
| [016](docs/troubleshooting/016-patroni-adoption-pitfalls.md) | 운영 DB를 Patroni로 넘겨받을 때 만난 다섯 가지 |
| [017](docs/troubleshooting/017-vm-domain-gone-after-xslt-and-disk-bloat.md) | 디스크 공간을 돌려받으려다 백업 VM 정의가 사라짐, 얇은 볼륨의 부풀음 |
| [018](docs/troubleshooting/018-rewound-replica-needs-archive.md) | 장애 전환 뒤 옛 주 서버가 되붙지 못함(되감은 지점의 WAL이 없음) |
| [019](docs/troubleshooting/019-db-password-in-shared-file-backup.md) | DB 관리자 비밀번호가 모든 VM이 함께 쓰는 설정 백업에 들어감 |
| [020](docs/troubleshooting/020-drift-check-stopped-at-patroni-health.md) | 매일 드리프트 점검이 6일 동안 DB 서버에서 중간에 멈춤 |

## 교차 검토와 수정

12/2에 코드, 문서, 결과 파일, 실행 중인 시스템을 독립적으로 대조했다(작업 과정과 결론을 모르는 별도의 AI 검토 세션에게 다시 따지게 한 교차 검토이고, 제3자 감사는 아니다). 측정값은 원자료에서 다시 계산한 값과 일치했고, 문서에 없던 결함과 틀린 서술이 나왔다. 결함은 고쳤고, 대부분은 실패하는 조건을 만들어 확인했다. 예: DB 서버가 죽으면 원인 알림이 울리지 않았다(훈련으로 재현 → 규칙 수정 → 57.6초에 도착). 목록과 근거는 [docs/paper.md](docs/paper.md) 10.4·10.5절과 `docs/reports/audit/20261202-fixes/`에 있다.

## 구성

| 영역 | 선택 |
|---|---|
| 가상화 | KVM + libvirt, 호스트 1대, VM 7대 |
| 프로비저닝 | Terraform(`dmacvicar/libvirt`), cloud-init |
| 구성 관리 | Ansible |
| 서비스 | HAProxy → Nginx → Flask 주문 API → HAProxy(:5432) → PostgreSQL 16 두 대(Patroni + etcd, 동기 복제) |
| 백업 | WAL-G(시점 복구), Restic(설정 파일), Ceph RGW(S3 호환 저장소) |
| 관측 | VictoriaMetrics, vmalert, Alertmanager, OpenSearch, Fluent Bit, Grafana, auditd |

## 실행

```
make up               # VM 생성부터 구성, 동작 확인까지
make smoke            # 서비스, 백업 상태, 관측 스택 확인
make check            # 멱등성: 다시 적용해도 바뀌는 것이 없어야 한다
make drift            # 실제 상태가 코드와 어긋났는지 점검(아무것도 바꾸지 않는다)
make restore-verify   # 최신 백업을 격리 VM에 복원해 검증
make alerts           # 울린 알림을 받은 시각과 함께 보기
make down             # 전부 삭제
```

장애를 내 보는 스크립트는 `chaos/`에 있다. **직접 따라 하며 재현하는 순서는 [USAGE.md](USAGE.md)**에 있다(처음 한 시간 코스 그림, 명령, 걸리는 시간, 정상 출력 예시, 되돌리는 법).

## 문서

처음 읽는다면 **이야기(docs/story) → 보고서(docs/paper.md) → 단계 문서** 순서가 쉽다. 발표 자료는 결과 보고부터 본다.

### 처음 읽을 것

| 문서 | 내용 |
|---|---|
| **[docs/story/](docs/story/README.md)** | 이야기로 읽기. 배경 → 문제의식 → 인프라 선택 → 고장 낸 시나리오와 부딪힌 문제 18건 → 해결 → 남은 것. 그림 27개, 세부 표는 부록 |
| **[docs/paper.md](docs/paper.md)** | 제출 보고서. 배경 지식 → 문제 인식 → 솔루션 → 평가의 순서. 본문에 그림 129개, 세부 표와 설명은 부록 E |
| [USAGE.md](USAGE.md) | 사용 설명서. 직접 돌려 보고 고장 내 보기 |

### 발표 자료

| 문서 | 내용 |
|---|---|
| [**포트폴리오 v2.1**](deliverables/report/infra-failure-drill-report-v2.1.pptx) | 처음 보는 사람용 27장. 배경(가정한 상황 · 문제의식 · 개념 4장) → 인프라(구조 · 기술마다 맡은 일 · 고른 것과 버린 것 · 평상시 흐름) → 재해 복구(범위별 대응과 잰 구성 · 자동 전환과 시점 복구의 실제 흐름 · 매일 복구 검증 · 키와 권한) → 고장 내서 찾은 것(결함 5건 · 동기 복제 판단) → 공고 대응 · 한계. 면접관 페르소나 검토 반영(`docs/review/rounds/11-20261210.md`). 이전 판과 버전 규칙은 [VERSIONS.md](deliverables/report/VERSIONS.md) |
| [**외부 소개용**](deliverables/external/) | 처음 보는 사람용 24장. 다섯 관점: 왜 → 배경 개념 5개 → 왜 이 인프라인가(고른 기준, 고른 것과 버린 것, 고려한 점) → 검증 결과와 사례 3개 → 트레이드오프 · 한계 |
| [초기편 1~7단계(12/1~2)](deliverables/infra-failure-drill-portfolio-early.pptx) | 포트폴리오 요약 18장. 개념 장 2개(백업과 손실, 감시와 알림), 문제 장 ①~⑥, 키 위치 장, 재해 복구 장(R1~R9), 장마다 용어 띠 |
| [후기편 8·9단계(12/3~4)](deliverables/infra-failure-drill-portfolio-late.pptx) | 포트폴리오 요약 17장. 개념 장 3개(복구와 승격, 복제 방식, 자동 전환), 문제 장 ①~⑦, 키 위치 장, 재해 복구 장(R1~R9), 장마다 용어 띠 |
| [상세 발표 자료](deliverables/infra-failure-drill-slides.pptx) | 76장 |
| `docs/slides/` | 발표 자료 생성기(`gen_report.js`, `gen_external.js`, `gen_portfolio.js`, `gen_slides.js`, `build_portfolio.sh`). 수치는 결과 파일·보고서에서 읽는다 |

### 단계 문서

목표 → 구성 → 결정과 근거 → 검증 → 겪은 문제 → 한계 → 직접 해보기 → 그림의 같은 틀로 쓴다. 표와 상태는 [docs/stages/README.md](docs/stages/README.md).

| 단계 | 문서 | 날짜 |
|---|---|---|
| 1 | [프로비저닝과 기본 구성](docs/stages/01-provisioning.md) | 12/1 |
| 2 | [백업](docs/stages/02-backup.md) | 12/1 |
| 3 | [복구 검증과 장애 주입](docs/stages/03-restore-verification.md) | 12/1(12/2 재현 확인) |
| 4 | [관측성](docs/stages/04-observability.md) | 12/1 |
| 5 | [알림 개선](docs/stages/05-alert-tuning.md) | 12/1 |
| 6 | [보안 하드닝과 드리프트 점검](docs/stages/06-hardening.md) | 12/1 |
| 7 | [롤링 패치 무중단 검증](docs/stages/07-rolling-patch.md) | 12/1 |
| 8 | [추가 복구 시나리오 h~k](docs/stages/08-additional-recovery-scenarios.md) | 12/3 |
| 9 | [복제와 자동 전환, 데이터 규모](docs/stages/09-replication-failover.md) | 12/4 |

### 결정 기록

| 문서 | 내용 |
|---|---|
| [docs/decisions/09-replication.md](docs/decisions/09-replication.md) | 9단계 결정 13개: 문제 → 선택지 → 택한 것과 이유 → 대가 → 근거 |

### 트러블슈팅 기록

현상 → 확인한 것 → 원인 → 해결 → 배운 점의 순서로 쓴다.

| 번호 | 날짜 | 제목 |
|---|---|---|
| [001](docs/troubleshooting/001-apparmor-volume-disk.md) | 12/1 | Terraform으로 만든 VM이 "Permission denied"로 시작하지 못함 |
| [002](docs/troubleshooting/002-minio-discontinued.md) | 12/1 | 계획한 백업 저장소(MinIO)를 설치할 수 없어 Ceph로 교체 |
| [003](docs/troubleshooting/003-restore-image-build-no-network.md) | 12/1 | 복구용 이미지 빌드에서 패키지를 받지 못함 |
| [004](docs/troubleshooting/004-recovery-target-time-format.md) | 12/1 | 시점 복구가 `recovery_target_time` 형식 때문에 실패해 운영 DB가 약 45초 멈춤 |
| [005](docs/troubleshooting/005-archive-timeout-after-restart.md) | 12/1 | PostgreSQL 재시작 후 약 5분간 WAL 자동 전환이 일어나지 않음 |
| [006](docs/troubleshooting/006-backup-hangs-when-storage-unreachable.md) | 12/1 | 저장소에 닿지 못하거나 키가 틀리면 WAL-G가 실패하지 않고 멈춰 있음 |
| [007](docs/troubleshooting/007-audit-rules-not-loaded.md) | 12/1 | 감사 규칙 파일은 맞는데 커널에는 옛 규칙이 올라가 있었음 |
| [008](docs/troubleshooting/008-ubuntu-archive-outage.md) | 12/1 | 기본 패키지 저장소가 응답하지 않아 새 VM 구성이 멈춤 |
| [009](docs/troubleshooting/009-rename-working-directory-in-use.md) | 12/2 | 실행 중인 세션이 쓰고 있는 작업 디렉터리의 이름 변경 |
| [010](docs/troubleshooting/010-haproxy-start-limit-after-config-restore.md) | 12/3 | 설정 파일을 되살렸는데 HAProxy가 다시 뜨지 않음(systemd 시작 횟수 제한) |
| [011](docs/troubleshooting/011-recovery-time-probe-gap.md) | 12/3 | 정상화 시각이 늦게 잡힘(상태 점검을 명령 사이에만 돌림) |
| [012](docs/troubleshooting/012-restore-command-cannot-tell-missing-from-unreachable.md) | 12/3 | 복구 중 저장소와 끊기면 "WAL이 없다"와 "닿지 못했다"를 구분하지 못함 |
| [013](docs/troubleshooting/013-key-rotation-old-history-file.md) | 12/3 | 키 교체 뒤 새 키만으로는 복원되지 않음(옛 키로 암호화된 이력 파일) |
| [014](docs/troubleshooting/014-terraform-volume-resize-replaces-disk.md) | 12/4 | 디스크 크기만 바꿨는데 Terraform이 볼륨을 다시 만들려 함 |
| [015](docs/troubleshooting/015-ceph-bulk-pool-pg-overflow.md) | 12/4 | OSD를 교체한 뒤 Ceph가 HEALTH_WARN(OSD당 PG 수 초과) |
| [016](docs/troubleshooting/016-patroni-adoption-pitfalls.md) | 12/4 | 운영 DB를 Patroni로 넘겨받을 때 만난 다섯 가지 |
| [017](docs/troubleshooting/017-vm-domain-gone-after-xslt-and-disk-bloat.md) | 12/4 | 디스크 공간을 돌려받으려다 백업 VM이 사라짐, 얇은 볼륨의 부풀음 |
| [018](docs/troubleshooting/018-rewound-replica-needs-archive.md) | 12/4 | 장애 전환 뒤 옛 주 서버가 되붙지 못함 |
| [019](docs/troubleshooting/019-db-password-in-shared-file-backup.md) | 12/10 | DB 관리자 비밀번호가 공용 설정 백업에 들어감(면접관 검토에서 발견) |
| [020](docs/troubleshooting/020-drift-check-stopped-at-patroni-health.md) | 12/10 | 매일 드리프트 점검이 6일 동안 DB 서버에서 멈춤(알림은 파일에만) |

### 측정 원자료와 작업 기록

| 위치 | 내용 |
|---|---|
| `docs/reports/` | 실험별 결과 파일(`alerts`, `audit`, `chaos`, `config-restore`, `drift`, `hardening`, `key-rotation`, `observability`, `patch`, `replication`, `restore-verify`, `storage`). 요약: [config-restore](docs/reports/config-restore/README.md), [key-rotation](docs/reports/key-rotation/README.md) |
| [docs/figures/](docs/figures/README.md) | 그림 목록과 생성 코드(`make figures`) |
| [docs/review/](docs/review/README.md) | 학부생 페르소나 검토 절차, [페르소나](docs/review/personas.md), 회차 기록(`docs/review/rounds/`) |
| [docs/HANDOFF.md](docs/HANDOFF.md) | 인계 문서(지금 상태와 다음 할 일) |

## 알려진 한계

단계 문서마다 "한계와 확인하지 않은 것"이 있다. 큰 것만 적는다.

- 호스트가 한 대다. 호스트가 죽으면 서비스, 백업, 관측이 함께 죽는다. DB는 두 대(12/4~)지만 저장소, 관측 서버, 로드밸런서는 각 한 대다.
- 백업 사본은 Ceph 한 곳뿐이다. S3와 OpenSearch 통신에 TLS가 없다. etcd와 Patroni REST(:8008)도 인증과 TLS가 없다(서비스 대역 안에서만 열림).
- 알림은 파일에 기록될 뿐 사람에게 가지 않는다(`ti-obs-1`의 `/var/log/ti-alerts/alerts.log`, `make alerts`로 본다).
- 빈 상태에서의 재현은 한 번 확인했다(12/2). `make down` 뒤 `make up`이 약 10분에 끝났고, 이어서 `make check`, `make drift`, `make restore-verify`, `make smoke`가 통과했다. 다만 첫 `make up`의 마지막 동작 확인은 한 항목이 실패했다. 수집기가 맨 마지막에 설치돼 첫 수집 전에 확인이 돌았기 때문이고, 그 항목이 최대 60초 기다리게 고쳤다. 고친 뒤의 빈 상태 재실행은 하지 않았다. DB 두 대(Patroni) 구성을 빈 상태에서 처음부터 만든 적도 아직 없다.
- 구성하는 동안 수집기가 아직 없어 `TargetDown` 알림이 울린다(관측 서버가 수집기보다 먼저 올라온다).
- 야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/2에 켰고 유닛을 손으로 한 번씩 돌려 성공을 확인했다. 예정 시각에 스스로 도는 것은 아직 보지 못했다.
