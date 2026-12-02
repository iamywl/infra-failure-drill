# Infra Failure Drill

호스트 한 대의 KVM 위에 작은 서비스를 올리고, **프로비저닝 → 데이터 보호와 복구 검증 → 관측 → 보안 → 무중단 패치**를 하나의 운영 사이클로 자동화한 실습 프로젝트다.
"구성했다"에서 멈추지 않고, 일부러 고장 내서 잰 숫자와 그 과정에서 틀렸던 것을 함께 남겼다.

![네트워크 구성](deliverables/figures/network-topology.png)

*네트워크 구성. 굵은 가로선은 호스트 안의 가상 스위치, VM 아래 숫자는 주소의 끝자리다. 실선은 허용된 연결, 점선과 ✕는 차단이다.*

![전체 구조](deliverables/figures/architecture.png)

*전체 구조. 호스트 한 대 위의 VM 6대와 네트워크 둘. 실선은 사용자 요청과 데이터, 점선은 제어·백업·수집이다. ① Terraform이 만들고 ② Ansible이 구성한다.*

## 무엇을 확인했나

각 값의 출처와 측정 조건, 한계는 단계 문서의 "검증"과 "한계" 절에 있다. 실습 규모(초당 5~10건, 데이터 수천 건)에서 적은 횟수로 잰 값이다.

| 질문 | 확인한 것 | 문서 |
|---|---|---|
| 백업으로 정말 복구되는가 | 최신 백업을 격리 VM에 복원해 6개 항목을 자동 검증. 복원 시작부터 쓰기 가능까지 7.8~12.9초(정상 실행 11회 모두 통과) | [3단계](docs/stages/03-restore-verification.md) |
| 디스크를 잃으면 얼마나 잃는가 | WAL 보관 주기 60초일 때 측정 RPO 2.7~52.0초(4회), 10초일 때 2.3~8.9초(6회). RTO 11.5~13.6초 | [3단계](docs/stages/03-restore-verification.md) |
| 장애를 알아채는가 | 장애 5종을 내서 기대한 알림 8건(7종)이 모두 도착 | [4단계](docs/stages/04-observability.md) |
| 알림이 과하지 않은가 | 같은 장애에서 발생 통지 12건 → 6건, 원인 알림 누락 0건 | [5단계](docs/stages/05-alert-tuning.md) |
| 설정이 몰래 바뀌면 아는가 | 손으로 바꾼 6건 중 5건을 드리프트 점검이 탐지. 놓친 1건의 이유를 확인 | [6단계](docs/stages/06-hardening.md) |
| 패치할 때 서비스가 끊기는가 | 실제 보안 패치를 미리 비우고 올리면 2,409건 중 실패 0건. 재현 실행에서 그냥 재부팅하면 945건 중 58건 실패 | [7단계](docs/stages/07-rolling-patch.md) |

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

## 교차 검토와 수정

12/2에 코드, 문서, 결과 파일, 실행 중인 시스템을 독립적으로 대조했다(작업 과정과 결론을 모르는 별도의 AI 검토 세션에게 다시 따지게 한 교차 검토이고, 제3자 감사는 아니다). 측정값은 원자료에서 다시 계산한 값과 일치했고, 문서에 없던 결함과 틀린 서술이 나왔다. 결함은 고쳤고, 대부분은 실패하는 조건을 만들어 확인했다. 예: DB 서버가 죽으면 원인 알림이 울리지 않았다(훈련으로 재현 → 규칙 수정 → 57.6초에 도착). 목록과 근거는 [docs/paper.md](docs/paper.md) 10.4·10.5절과 `docs/reports/audit/20261202-fixes/`에 있다.

## 구성

| 영역 | 선택 |
|---|---|
| 가상화 | KVM + libvirt, 호스트 1대, VM 6대 |
| 프로비저닝 | Terraform(`dmacvicar/libvirt`), cloud-init |
| 구성 관리 | Ansible |
| 서비스 | HAProxy → Nginx → Flask 주문 API → PostgreSQL 16 |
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

장애를 내 보는 스크립트는 `chaos/`에 있다. 각 단계 문서의 "직접 해보기"에 쓰는 법이 있다.

## 문서

- **한 편으로 읽기: [docs/paper.md](docs/paper.md)** (초록, 배경 개념, 배경 지식 → 문제 인식 → 솔루션 → 평가의 순서, 참고 문헌, 부록. 그림 53개와 표 65개)
- 제출용 보고서: [PDF](deliverables/infra-failure-drill-report.pdf) · [Word](deliverables/infra-failure-drill-report.docx) (두 단 논문 조판. `deliverables/gen_docx.py`가 paper.md에서 만든다. 직접 고치지 않는다)
- 발표 자료: [deliverables/infra-failure-drill-slides.pptx](deliverables/infra-failure-drill-slides.pptx) (28장. `docs/slides/gen_slides.js`가 결과 파일에서 수치를 읽어 만든다)
- 단계별 기록: [docs/stages/](docs/stages/README.md)
- 트러블슈팅: `docs/troubleshooting/`
- 그림(생성 코드 포함): [docs/figures/](docs/figures/README.md)
- 측정 결과 원자료: `docs/reports/`

## 알려진 한계

단계 문서마다 "한계와 확인하지 않은 것"이 있다. 큰 것만 적는다.

- 호스트가 한 대다. 호스트가 죽으면 서비스, 백업, 관측이 함께 죽는다. DB, 저장소, 관측 서버, 로드밸런서도 각 한 대다.
- 백업 사본은 Ceph 한 곳뿐이다. S3와 OpenSearch 통신에 TLS가 없다.
- 알림은 파일에 기록될 뿐 사람에게 가지 않는다(`ti-obs-1`의 `/var/log/ti-alerts/alerts.log`, `make alerts`로 본다).
- 빈 상태에서의 재현은 한 번 확인했다(12/2). `make down` 뒤 `make up`이 약 10분에 끝났고, 이어서 `make check`, `make drift`, `make restore-verify`, `make smoke`가 통과했다. 다만 첫 `make up`의 마지막 동작 확인은 한 항목이 실패했다. 수집기가 맨 마지막에 설치돼 첫 수집 전에 확인이 돌았기 때문이고, 그 항목이 최대 60초 기다리게 고쳤다. 고친 뒤의 빈 상태 재실행은 하지 않았다.
- 구성하는 동안 수집기가 아직 없어 `TargetDown` 알림이 울린다(관측 서버가 수집기보다 먼저 올라온다).
- 야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/2에 켰고 유닛을 손으로 한 번씩 돌려 성공을 확인했다. 예정 시각에 스스로 도는 것은 아직 보지 못했다.
