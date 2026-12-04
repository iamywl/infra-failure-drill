# Infra Failure Drill — 에이전트 작업 지침

토스뱅크 Infrastructure Operations Engineer 공고를 겨냥한 포트폴리오 프로젝트.
오픈소스 프라이빗 클라우드(KVM) 위에서 **프로비저닝 → 데이터 보호·복구 검증 → 관측성**을
하나의 운영 사이클로 자동화한다. 제출 마감: **2026-12-14**.

## 절대 규칙

- **모든 작업은 이 서버(Ubuntu 24.04, 192.168.0.12)에서만 한다.** 사용자의 Mac에서는 어떤 명령도 실행하지 않는다.
- **AI/LLM 기능은 넣지 않는다.** 로컬 LLM, 외부 LLM API, AI 로그 분석 모두 범위 밖이다. GPU 드라이버도 건드리지 않는다.
- 기존 `macprod` libvirt 풀/네트워크/SSH 키는 이 프로젝트와 무관하다. 수정·삭제하지 않는다.
- 호스트 재부팅, 호스트 방화벽·네트워크 변경, 데이터 삭제는 실행 전에 사용자에게 확인받는다.
- 작업 하나가 끝날 때마다 커밋하고 푸시한다(2026-12-02 사용자 지시). 작업 중간의 미완성 상태는 올리지 않는다.
- 비밀값(비밀번호, 키)은 레포에 넣지 않는다. `ansible/.secrets/`(gitignore) 또는 `~/.ssh/`에 둔다.

## 작업 방식

- 에이전트가 구현하고, **단계가 끝날 때마다 무엇을 왜 그렇게 했는지 설명**한다. 사용자는 직접 실행하고 일부러 고장 내보며 익힌다.
- 큰 방향을 바꾸는 결정은 구현 전에 사용자와 먼저 논의한다.
- **사용자가 단계 진행을 위임했다.** 단계마다 묻지 않고 일정표의 순서대로 진행한다. 다만 절대 규칙에 걸리는 일과 합의한 방향을 바꾸는 일은 먼저 묻는다.
- **단계를 마칠 때마다 문서를 쓴다.** `docs/stages/NN-이름.md`에 목표, 구성, 결정과 근거, 검증, 겪은 문제, 한계, 직접 해보기, 그림 순서로 남기고 `docs/stages/README.md`의 표를 갱신한다. 검증에는 실제로 확인한 것만 쓰고, 확인하지 않은 것은 한계에 적는다.
- **단계를 마칠 때마다 그림을 그린다.** 그 단계의 구조, 데이터 흐름, 실행 순서, 의사결정 과정을 `docs/figures/paper_parts/`에 추가하고(양식은 같은 디렉터리의 `style.py`: 이름표만 쓰는 도해, 설명은 캡션. 공개 문서용은 `deliverables/figures/`, 내부 문서용은 `docs/figures/internal/`에 따로 생긴다), 이전 단계 그림 중 달라진 것(전체 구조도 등)을 함께 고친다. 흰 바탕, 흰 상자, 검은 선의 논문 스타일을 유지한다. 그리기와 내보내기는 FigCraft CLI(`~/.local/opt/figcraft`)가 맡는다.
- 문제를 만나면 `docs/troubleshooting/NNN-제목.md`에 **현상 → 확인한 것 → 원인 → 해결 → 배운 점** 형식으로 남긴다. 공고가 이 과정을 직접 평가하므로 산출물로 취급한다.
- 측정 수치(RPO, RTO, 알림 건수, 에러율)는 실제로 측정한 값만 문서에 쓴다. 추정치를 실측처럼 쓰지 않는다.
- 문서와 주석은 한국어로 쓴다.
- **모든 문서는 도해 위주로 쓴다(2026-12-03 사용자 지시).** 보고서, 단계 문서, 트러블슈팅 기록 모두 절마다 짧은 글(2~4문장)과 그림·캡션을 두고, 표와 긴 설명·세부 수치는 문서 끝의 부록(보고서는 부록 E, 그 밖은 `## 부록. 세부 기록`)으로 옮긴다. 발표 자료는 이름표만 쓰고 설명은 발표자 노트에 둔다.
- **문서와 발표 자료는 학부생이 이해할 수 있어야 한다(2026-12-03 사용자 지시).** 크게 고친 뒤에는 페르소나 검토(`docs/review/README.md`: `scripts/prepare-review.sh` → `lecture-persona-reviewer` 에이전트를 P1~P5로 → 반영 → 재검토)를 돌리고 회차 기록을 `docs/review/rounds/`에 남긴다. 이 과정은 저장된 워크플로 `persona-review-loop`로 한 번에 돌린다(인자는 `docs/review/README.md`).
- **제출물은 마크다운(.md)과 발표 자료(.pptx)로 만든다.** PDF와 Word(docx)는 만들지 않는다(2026-12-03 사용자 지시). 보고서는 `docs/paper.md`가 곧 제출본이다.

## 기술 스택

| 영역 | 선택 |
|---|---|
| 가상화 | KVM + libvirt (호스트 1대) |
| 프로비저닝 | Terraform + `dmacvicar/libvirt` provider, Cloud-Init |
| 구성 관리 | Ansible (하드닝, 패치, 서비스 배포) |
| 로드밸런서 | HAProxy (상태 점검, 서버 비우기) |
| 샘플 서비스 | Nginx + Flask 앱 + PostgreSQL 16 |
| 백업 | WAL-G(PostgreSQL PITR), Restic(설정 파일), Ceph RGW(S3 호환 저장소, MicroCeph) |
| 관측성 | VictoriaMetrics, OpenSearch, Grafana, Alertmanager, auditd |

## 호스트 자원과 VM 배치

호스트: i5-8500 6코어, RAM 31GB, NVMe 여유 약 255GB.

| VM | IP | vCPU | RAM | 역할 |
|---|---|---|---|---|
| ti-web-1 | 192.168.80.11 | 1 | 1.5GB | Nginx + 앱 |
| ti-web-2 | 192.168.80.12 | 1 | 1.5GB | Nginx + 앱 |
| ti-db-1 | 192.168.80.21 | 2 | 4GB | PostgreSQL + WAL-G (Patroni, etcd) |
| ti-db-2 | 192.168.80.22 | 2 | 4GB | PostgreSQL 대기 서버 (Patroni, etcd), 데이터 디스크 60GB |
| ti-backup-1 | 192.168.80.31 | 2 | 6GB | Ceph(OSD 3개) + S3 게이트웨이 :8080 |
| ti-obs-1 | 192.168.80.41 | 2 | 8GB | 관측 스택 |
| ti-lb-1 | 192.168.80.51 | 1 | 1GB | HAProxy(웹 서버 2대 앞, DB :5432 → 주 서버) |
| ti-restore-* | 192.168.81.0/24 | 2 | 4GB | 복구 검증 때만 생성 후 삭제 |

- 서비스 네트워크 `ti-svc`: 192.168.80.0/24 (NAT)
- 복구 검증 네트워크 `ti-restore`: 192.168.81.0/24 (격리, 외부 통신 불가)
- 스토리지 풀 `ti-pool`: `/var/lib/libvirt/images/ti`
- VM 접속: `ssh -i ~/.ssh/ti_ed25519 ops@<IP>`

## 디렉터리

```
terraform/       VM, 네트워크, 풀 정의
ansible/         인벤토리, 플레이북, 역할
app/             샘플 서비스 소스
backup/          백업·복구 검증 스크립트
chaos/           장애 주입 시나리오
observability/   대시보드(생성기와 JSON), 알림 규칙, Alertmanager 설정
docs/            아키텍처, 측정 결과, 트러블슈팅 기록
```

## 자주 쓰는 명령

이 셸에 libvirt 그룹이 없으면(`id`로 확인) Terraform을 쓰는 명령은 `sg libvirt -c 'make ...'`로 실행한다.

```
make up        # VM 생성 + 전체 구성
make infra     # Terraform만
make config    # Ansible만
make restore-verify  # 최신 백업을 격리 VM에 복원해 검증
make smoke     # 서비스와 백업 상태 확인
make check     # 멱등성 확인(두 번째 실행에서 changed=0이어야 함)
make alerts    # 울린 알림을 받은 시각과 함께 보기(최근 30건)
make drift     # 드리프트 점검(아무것도 바꾸지 않는다). 어긋남이 있으면 종료 코드 1
make lint      # terraform fmt/validate, ansible-lint, yamllint
make figures   # 문서용 그림 다시 생성
make down      # VM 전체 삭제
```

## 일정

| 날짜 | 단계 |
|---|---|
| 12/1~2 | 1단계: VM 프로비저닝, 기본 구성, 샘플 서비스 |
| 12/3~4 | 2단계: Ceph S3, WAL-G, Restic 백업 (12/1에 구현 완료) |
| 12/5~6 | 3단계: 자동 복구 검증, 장애 주입, RPO/RTO 실측 (12/1에 완료, 12/2에 빈 상태 재현 확인) |
| 12/7~8 | 4단계: VictoriaMetrics, OpenSearch, Grafana, auditd (12/1에 완료) |
| 12/9 | 5단계: 알림 튜닝 전후 비교 (12/1에 완료) |
| 12/10 | 6단계: CIS 하드닝, 드리프트 점검 (12/1에 완료) |
| 12/11 | 7단계: 롤링 패치 무중단 검증 (12/1에 완료) |
| 12/12 | 예비일 |
| (12/4) | 9단계: 복제와 자동 전환(Patroni), 데이터 5GB, 트레이드오프 실험 T1~T5 (사용자 요청, 일정표 밖) |
| 12/13~14 | 문서, 이력서 문장 정리 |

우선순위는 복구 검증(3단계)이 가장 높다. 일정이 밀리면 6·7단계를 줄인다.

## 백업 구성 요약

| 대상 | 도구 | 주기 | 보관 |
|---|---|---|---|
| PostgreSQL WAL | WAL-G `wal-push` | 계속, 최소 10초마다 | 가장 오래된 전체 백업 이후분 |
| PostgreSQL 전체 | `ti-pg-backup@full` | 일요일 02:00 (9단계부터, zstd) | 2개 |
| PostgreSQL 변경분 | `ti-pg-backup@delta` | 월~토 02:00 | 해당 전체 백업과 함께 |
| 각 VM의 `/etc` | `ti-file-backup` (Restic) | 매일 03:00 | 일간 7, 주간 4 |
| Restic 저장소 정리·검사 | `ti-restic-maintenance` (ti-backup-1) | 일요일 04:00 | — |

- 백업 결과는 각 VM의 `/var/lib/ti-backup/*.json`에 남는다(성공·실패 모두). 4단계에서 모니터링이 이 파일을 읽는다.
- VM 디스크는 백업하지 않는다. VM은 `make up`으로 다시 만들 수 있고, 지켜야 할 상태는 DB뿐이다.
- WAL-G와 Restic 모두 보내기 전에 암호화한다. 키는 `ansible/.secrets/`에 있고, **이 디렉터리를 잃으면 백업을 복구할 수 없다.**
- S3 계정은 용도별로 나뉜다(`walg` → `pg-backups`, `restic` → `file-backups`). 서로의 버킷에 접근할 수 없다.
- 알려진 한계: S3 통신은 TLS 없이 HTTP다. 백업 사본은 Ceph 한 곳뿐이다(Ceph 안에서는 3중 복제).
- 백업과 백업 내려받기에는 제한 시간(9단계부터 각 3600초, 전에는 300초)이 있다. 넘기면 종료 코드 124로 실패가 기록된다(트러블슈팅 006).
- PostgreSQL이 시작될 때마다 `ti-pg-wake-checkpointer`가 체크포인트를 한 번 일으킨다. 없으면 재시작 뒤 약 5분간 WAL이 올라가지 않는다(트러블슈팅 005).
- DB 서버에서 수동 실행: `sudo systemctl start ti-pg-backup@full`, 목록: `sudo -u postgres walg backup-list`
- WAL-G 키 교체는 `scripts/rotate-walg-key.sh`(옛 키 보관 → 새 키 반영 → 즉시 전체 백업 → `make restore-verify`)로 한다. 12/3에 V1 → V2로 바꿨고 V1은 `ansible/.secrets/walg_encryption_key.v1`에 있다. 교체 전 백업·WAL은 저장소에서 지워질 때까지(전체 7개) V1로만 읽히고, 교체 뒤 복원에도 옛 이력 파일 때문에 필요하다(`/etc/wal-g/keyring`, 트러블슈팅 013). 지우지 않는다.

## 복제 요약 (9단계, 2026-12-04~)

- PostgreSQL은 Patroni가 띄운다. 데비안 유닛 `postgresql@16-main`은 막혀(mask) 있다. 재시작·다시 읽기는 `ti-pg-ctl` 또는 `patronictl`로 한다.
- etcd 3대(db-1, db-2, obs-1). 상태: DB 서버에서 `sudo -u postgres patronictl -c /etc/patroni/config.yml list`.
- 앱은 `ti-lb-1:5432`로 붙고, HAProxy가 Patroni `/primary`(8008)로 주 서버를 찾는다. 스크립트에서 주 서버 찾기는 `scripts/lib/pg-primary.sh`.
- WAL-G 저장 위치는 클러스터 하나(`pg-backups/ti-db-1`, 이름은 옛것)다. 백업 타이머는 두 DB 서버에 있고 주 서버에서만 실제로 돈다.
- 넘겨받을 때 타임라인이 15 → 16으로 올랐다(트러블슈팅 016).
- `pitr-restore.yml`은 Patroni용이다(대기 서버부터 멈춤 → etcd 기록 삭제 → 복원 → 넘겨받기 → 재복제). 복구 한 번에 타임라인이 둘 오른다.
- 대기 서버도 `restore_command`(`ti-wal-restore ... standby`)로 저장소 WAL을 받는다. 없으면 장애 전환 뒤 옛 주 서버가 되붙지 못한다(트러블슈팅 018).
- 장애 실험: `chaos/failover-drill.sh`(끝나면 운영값으로 되돌림), 전체 묶음 `chaos/replication-batch.sh`. **운영은 동기 복제 + 강등 허용, TTL 30**이다(group_vars `patroni_synchronous_mode`, 12/4 실험 뒤 적용).
- `chaos/run-scenario.sh disk-loss`와 `chaos/etc-config-restore.sh db`는 DB 한 대용이라 막혀 있다.
- DB·백업 VM 디스크는 discard가 켜져 있다(Terraform `discard_vms`). 도메인 교체에는 호스트의 `xsltproc`가 필요하다(트러블슈팅 017).
- 운영 DB는 시드 데이터로 약 5GB(2,600만 행, `created_by = 'seed'`)다.

## 관측 스택 요약

모두 `ti-obs-1`(192.168.80.41)에 있다. 서비스 대역에서만 닿는다.

| 구성 요소 | 주소 | 비고 |
|---|---|---|
| VictoriaMetrics | :8428 | 수집 15초, 보관 30일. 수집 대상은 인벤토리에서 만든다 |
| Alertmanager | :9093 | 규칙은 `observability/rules/ti.yml`, vmalert가 평가 |
| 알림 수신기 | `/var/log/ti-alerts/notifications.jsonl` | 통지를 파일에 적는다. 알림 건수를 세는 근거. 같은 디렉터리의 `alerts.log`는 받은 시각을 붙인 사람이 읽는 기록(`make alerts`) |
| OpenSearch | :9200 | 인덱스 `ti-journal`, `ti-audit`, `ti-nginx`, `ti-postgres`. 보관 14일. 인증 없음 |
| Grafana | :3000 | 계정 admin, 비밀번호는 `ansible/.secrets/grafana_admin_password` |

- 대시보드는 `observability/gen_dashboards.py`를 고치고 다시 생성한다. JSON을 직접 고치지 않는다.
- 알림 규칙을 바꾸면 `chaos/alert-drill.sh`로 실제 장애를 내서 확인한다. 결과는 `docs/reports/alerts/`.
- 백업은 종료 코드와 함께 마지막으로 끝난 시각을, WAL 보관은 대기 파일 수를 본다. 실패 횟수는 믿지 않는다(트러블슈팅 006).
- 감사 규칙처럼 커널이나 프로세스에 적재해야 하는 설정은 핸들러에 맡기지 않고 실제 상태를 조회해 확인한다(트러블슈팅 007).
- VM의 SSH는 접속할 때 경고문을 낸다. 스크립트에서는 `-o LogLevel=ERROR`를 준다.
- 드리프트 점검은 코드가 관리하는 것만 본다. 코드에 없는 것이 생긴 경우(추가된 방화벽 규칙 등)는 놓친다(6단계 문서).
- 같은 커널 매개변수를 ufw(`/etc/ufw/sysctl.conf`)도 관리한다. 하드닝 값과 다르면 ufw가 덮어쓴다.
- 패키지 저장소는 국내 미러(`apt_mirror`)다. 기본 저장소 장애로 구성이 멈춘 적이 있다(트러블슈팅 008). 새 VM의 첫 부팅(cloud-init)도 같은 미러를 쓴다(Terraform 변수 `apt_mirror`).
- 웹 서버 패치는 `ansible/rolling-patch.yml`로 한다(한 대씩, 미리 비우고, 확인한 뒤 복귀). 부하를 건 측정은 `chaos/patch-drill.sh rolling`.
- 사용자 요청이 들어오는 주소는 로드밸런서(192.168.80.51)다.
- 웹 서버는 자동 보안 업데이트를 끈다(목록 갱신만 한다). 웹 서버의 패치는 `rolling-patch.yml`로만 올린다. 나머지 서버는 자동 적용(재부팅 없음)이다.
- 지표가 0이 되는 것과 사라지는 것은 다르다. DB 서버가 죽으면 `ti_pg_up`은 사라진다. 규칙을 쓸 때 수집 상태(`up`)도 함께 본다(`PostgresDown`, 12/2 훈련 `dbvm-*`).
- `conf.all`·`conf.default` 커널 매개변수만으로는 이미 있는 인터페이스(eth0)에 다 걸리지 않는다. 인터페이스 이름으로도 넣는다(hardening 역할).
- 부하 생성기(`chaos/loadgen.py`)는 12/2부터 정해진 시각에 보낸다. 그 전의 결과(12/1의 실패 건수)는 차례로 보내던 때의 값이라 장애 중 실패 수가 적게 잡혔다.
- 고친 것의 확인 근거는 `docs/reports/audit/20261202-fixes/`에 있다.
