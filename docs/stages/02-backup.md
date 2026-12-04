# 2단계. 백업

- 완료일: 2026-12-01
- 관련 코드: `ansible/roles/{ceph,walg,restic}`, `terraform/`(백업 VM 사양)

## 1. 목표

지켜야 할 데이터(PostgreSQL)를 임의 시점으로 되돌릴 수 있게 백업하고, 설정 파일의 이력을 남기는 것. 백업은 사람 손 없이 일정대로 돌고, 성공과 실패가 기록으로 남아야 한다.

## 2. 구성

백업은 시각이나 데이터 변화라는 이벤트에서 시작해, 각 VM 안에서 암호화된 뒤 `ti-backup-1`의 Ceph 저장소에 3중 복제로 쌓인다(그림 39). DB는 WAL-G가 Write-Ahead Log(WAL)를 계속 보내고 전체·변경분 백업을 올려 시점 복구, Point-In-Time Recovery(PITR)를 가능하게 하고, 각 VM의 `/etc`는 Restic이 스냅샷으로 남긴다. 저장소는 MicroCeph의 Object Storage Daemon(OSD) 3개와 RADOS Gateway(RGW)의 Simple Storage Service(S3) 호환 주소(:8080)다.

![그림 39](../figures/internal/r5b-backup-events.png)

*그림 39. 백업의 이벤트 → 처리 → 저장(현재 값). WAL은 데이터가 바뀌면 최소 10초마다(12/1에는 60초, 3단계에서 변경), DB 전체 백업은 일요일 02:00(2개 보관), 변경분은 월~토 02:00(해당 전체 백업과 함께 보관. 12/4 변경, 그 전에는 전체 매일 02:00 · 7개, 변경분 08·14·20시), 각 VM의 `/etc`는 매일 03:00(일간 7, 주간 4 보관), 일요일 04:00에 저장소 정리·검사. 화살표 위의 walg, restic은 S3 계정이다. 12/1에는 VM이 5대였고 지금은 7대다.*

![그림 9](../figures/internal/backup-schedule.png)

*그림 9. 하루 백업 일정과 보관 정책(12/1~12/3 정책). 12/4부터 DB 전체 백업은 일요일 02:00에만, 변경분은 월~토 02:00에 한 번이고 전체 2개를 보관한다(`ansible/group_vars/all/main.yml`의 `walg_full_schedule`, `walg_delta_schedule`, `walg_retain_full`, 근거는 9단계 문서 부록).*

S3 계정은 용도별로 셋이다. `walg`는 `pg-backups`, `restic`은 `file-backups`를 소유하고, `restore`는 `pg-backups`를 읽고 목록만 볼 수 있다(3단계 복구 검증용). 서로의 버킷에는 닿지 못한다(그림 40).

![그림 8](../figures/internal/backup-flow.png)

*그림 8. 백업이 저장되는 경로. DB와 설정 파일이 VM 안에서 암호화돼 S3 게이트웨이로 가고, 객체는 서로 다른 OSD 3개에 사본으로 저장된다.*

![그림 10](../figures/internal/backup-sequence.png)

*그림 10. DB 백업 한 번의 실행 순서. 오래된 백업 삭제는 백업이 성공했을 때만 실행된다.*

## 3. 결정과 근거

VM 디스크는 백업하지 않는다. VM은 `make up`으로 다시 만들 수 있고 재현할 수 없는 것은 DB 데이터뿐이다. 나머지 결정은 두 갈래다. 실패를 감추지 않는 것(systemd 타이머, 결과 파일, 성공한 날에만 삭제)과 키나 저장소가 새도 피해를 좁히는 것(VM 안 암호화, 용도별 계정, 비밀 파일 제외)이다(그림 41). 저장소는 MinIO 커뮤니티판 배포가 중단돼 Ceph RGW로 바꿨다(그림 11).

![그림 41](../figures/internal/st12-backup-decisions.png)

*그림 41. 2단계의 설계 결정. 왼쪽은 요구, 가운데 회색은 채택한 것, 오른쪽 점선 상자는 택하지 않은 것이다. 비밀 파일 제외는 모든 VM이 저장소 하나를 같이 쓰므로 한 VM에서 다른 VM의 키를 꺼내 볼 수 없게 한 것이다. 결정마다의 근거는 부록 표.*

![그림 11](../figures/internal/storage-decision.png)

*그림 11. MinIO 중단을 발견하고 Ceph로 교체한 과정.*

복구 시점 목표, Recovery Point Objective(RPO)는 60초로 잡았다. WAL을 최소 60초마다 내보내므로 이론상 잃을 수 있는 데이터가 그만큼이다. 실제 값은 3단계에서 쟀다.

## 4. 검증

백업이 만들어지고 저장소가 건강하며 계정이 서로 막혀 있는 것까지 확인했다(그림 42). Ceph는 `HEALTH_OK`에 풀 6개 모두 `size 3 min_size 2`, WAL 연속성 검사는 `OK`, 저장된 객체는 평문이 아니었다. 다른 계정의 버킷에 대한 읽기·쓰기·목록 조회는 모두 `AccessDenied`였고 `restore` 계정은 읽기와 목록 조회만 됐다(그림 40). `make check`에서 5대 모두 `changed=0`, `make lint` 통과.

![그림 42](../figures/internal/st12-backup-checks.png)

*그림 42. 2단계 검증이 닿은 곳(12/1, VM 5대). ① `ti-pg-backup@full`: 성공, 결과 파일 `exit_code 0`. ② 주문 5건 추가 뒤 `ti-pg-backup@delta`: 이름에 `_D_`가 붙은 변경분 백업. ③ `wal-g wal-verify integrity timeline`: 둘 다 `OK`. ④ 저장된 객체의 앞 4바이트: 압축 형식 표식(`04224d18`)과 다름. ⑤ VM 5대 파일 백업: 스냅샷 5개, `restic check` 오류 없음. ⑥ db-1 스냅샷에서 `/etc/wal-g`, `/etc/restic`, `/etc/shadow` 검색: 0건. ⑦ web-1의 Nginx 설정 1개 복원: 내용 일치. ⑧ `ceph -s`: `HEALTH_OK`, OSD 3개 `up/in`, 모든 PG(Placement Group) `active+clean`. ⑨ `ceph osd pool ls detail`: 풀 6개 모두 `size 3 min_size 2`.*

![그림 40](../figures/internal/ev-bucket-isolation.png)

*그림 40. 계정별 버킷 접근. 실선은 허용, 점선 끝의 ✕는 `AccessDenied`가 난 시도다. `restore` 계정은 `pg-backups`를 읽고 목록을 볼 수만 있고 쓰기와 삭제는 거부된다.*

## 5. 겪은 문제

계획한 저장소 MinIO를 설치할 수 없어 Ceph로 바꿨다(그림 11, [002](../troubleshooting/002-minio-discontinued.md)). Ansible 핸들러를 찾지 못하는 오류도 있었다. `common` 역할에 둔 핸들러를 다른 플레이의 `walg` 역할에서 불렀는데, 핸들러는 같은 플레이 안에서만 보여 해당 역할 안으로 옮겼다.

## 6. 한계와 확인하지 않은 것

12/1에는 백업이 만들어지는 것만 확인했다. 복원, 키 없는 복호화, 일부러 낸 백업 실패, OSD 장애는 3단계에서 시험했다([3단계 문서](03-restore-verification.md)). 빈 상태에서 `make down && make up`으로 백업까지 다시 만들어지는 것은 12/2에 확인했다. 남은 한계는 셋이다. 백업 사본은 Ceph 한 곳뿐이라 백업 VM이 통째로 죽으면 OSD 3개가 함께 죽고, S3 통신에 전송 계층 보안, Transport Layer Security(TLS)가 없으며, `ansible/.secrets/`를 잃으면 백업을 복구할 수 없는데 그 보관 방법을 정하지 않았다. 12/1 시점의 목록은 부록.

## 7. 직접 해보기

```
# DB 서버(192.168.80.21)에서
sudo -u postgres walg backup-list
sudo systemctl start ti-pg-backup@delta
cat /var/lib/ti-backup/pg-backup-delta.json
systemctl list-timers 'ti-*'

# 백업 서버(192.168.80.31)에서
sudo microceph.ceph -s
sudo ti-restic snapshots
```

## 12/2 감사 뒤 정정

2절과 4절의 값은 12/1에 이 단계를 마친 시점의 것이다. 뒤 단계에서 WAL 보관 주기는 60초에서 10초로(3단계), VM은 5대에서 6대로(7단계), 다시 7대로(9단계, ti-db-2), Ceph 풀은 6개에서 7개로 늘었다(12/2 조회, 모두 `size 3 min_size 2`). DB 백업 정책은 12/4에 바꿨다(9단계, 위 표).

## 8. 그림

- 그림 39. 백업의 이벤트 → 처리 → 저장
- 그림 9. 하루 백업 일정과 보관 정책
- 그림 8. 백업 데이터 흐름
- 그림 10. DB 백업 한 번의 실행 순서
- 그림 41. 2단계의 설계 결정
- 그림 11. MinIO에서 Ceph로 교체한 과정
- 그림 42. 2단계 검증이 닿은 곳
- 그림 40. 계정별 버킷 접근

## 부록. 세부 기록

**표. 구성 요소(12/1 기준)**

| 구성 요소 | 위치 | 내용 |
|---|---|---|
| Ceph (MicroCeph) | `ti-backup-1` | OSD 3개, 모든 풀 3중 복제, S3 게이트웨이 8080 포트 |
| WAL-G | `ti-db-1` | WAL 연속 보관, 전체 백업, 변경분 백업 |
| Restic | VM 5대 | `/etc` 스냅샷 |

**표. 작업 주기와 보관(지금 값, 괄호는 12/1 값)**

| 작업 | 주기 | 보관 |
|---|---|---|
| WAL 보관 | 계속, 최소 10초마다(60초) | 가장 오래된 전체 백업 이후분 |
| DB 전체 백업 | 일요일 02:00(매일 02:00) | 2개(7개). 12/4 변경 |
| DB 변경분 백업 | 월~토 02:00(08, 14, 20시) | 해당 전체 백업과 함께 |
| 설정 파일 백업 | 매일 03:00 | 일간 7, 주간 4 |
| 저장소 정리와 검사 | 일요일 04:00 | — |

**표. S3 계정**

| 계정 | 권한 | 쓰는 곳 |
|---|---|---|
| `walg` | `pg-backups` 버킷 소유 | DB 서버 |
| `restic` | `file-backups` 버킷 소유 | 모든 VM |
| `restore` | `pg-backups` 읽기와 목록 조회만 | 복구 검증 VM (3단계) |

**표. 결정과 근거**

| 결정 | 근거 | 택하지 않은 것 |
|---|---|---|
| VM 디스크는 백업하지 않는다 | VM은 `make up`으로 다시 만들 수 있다. 재현할 수 없는 것은 DB 데이터뿐이다 | VM 이미지 전체 백업 |
| 저장소는 Ceph RGW | 오픈소스 프라이빗 클라우드에서 사실상 표준이다 | MinIO(커뮤니티판 중단), Garage, SeaweedFS |
| 디스크 3개로 OSD 3개 | 단일 VM에서도 3중 복제가 동작한다 | OSD 1개에 복제 없음 |
| cron 대신 systemd 타이머 | 실행 기록이 남고, 놓친 실행을 켜진 뒤 보충한다 | cron |
| 성공·실패 모두 결과 파일로 기록 | "백업이 N시간째 성공하지 않음"을 감지할 재료가 된다 | 로그만 남김 |
| 오래된 백업 삭제는 성공한 날에만 | 실패한 날에 지우면 복구 가능한 지점이 줄어든다 | 무조건 삭제 |
| 보내기 전에 VM에서 암호화 | 저장소가 유출돼도 내용을 읽을 수 없다 | 저장소 쪽 암호화만 |
| 계정과 버킷을 용도별로 분리 | 한 서버의 키가 유출돼도 다른 백업에 닿지 못한다 | 계정 하나를 공유 |
| 비밀 파일은 파일 백업에서 제외 | 모든 VM이 저장소 하나를 같이 쓰므로, 다른 VM의 키를 꺼내 볼 수 없게 한다 | `/etc` 전체 |
| Ceph 자동 업데이트 보류 | 스토리지가 예고 없이 재시작되면 안 된다 | snap 기본 동작 |

**표. 검증**

| 확인 | 방법 | 결과 |
|---|---|---|
| Ceph 상태 | `ceph -s` | `HEALTH_OK`, OSD 3개 `up/in`, 모든 PG `active+clean` |
| 복제 설정 | `ceph osd pool ls detail` | 풀 6개 모두 `size 3 min_size 2` |
| 계정 격리 | 다른 계정의 버킷에 읽기·쓰기·목록 조회 시도 | 모두 `AccessDenied` |
| 읽기 전용 계정 | `restore` 계정으로 읽기, 쓰기, 삭제 시도 | 읽기와 목록 조회만 성공. 쓰기와 삭제는 `AccessDenied` |
| DB 전체 백업 | `ti-pg-backup@full` 실행 | 성공, 결과 파일 `exit_code 0` |
| DB 변경분 백업 | 주문 5건 추가 후 `ti-pg-backup@delta` | 성공, 이름에 `_D_`가 붙은 변경분 백업 생성 |
| WAL 연속성 | `wal-g wal-verify integrity timeline` | 둘 다 `OK` |
| 암호화 | 저장된 객체의 앞 4바이트 확인 | 압축 형식 표식(`04224d18`)과 다름 |
| 파일 백업 | VM 5대에서 실행 | 스냅샷 5개, `restic check` 오류 없음 |
| 파일 복원 | web-1의 Nginx 설정 1개 복원 | 내용 일치 |
| 비밀 파일 제외 | db-1 스냅샷에서 `/etc/wal-g`, `/etc/restic`, `/etc/shadow` 검색 | 0건 |
| 멱등성과 정적 검사 | `make check`, `make lint` | 5대 모두 `changed=0`, 검사 통과 |

**12/1 시점의 한계(원문)**

> 아래 중 복원, 키 없는 복호화, 백업 실패 동작, OSD 장애는 3단계에서 시험했다([3단계 문서](03-restore-verification.md)). WAL 보관 주기도 3단계에서 10초로 바꿨다.

- **복원은 아직 해보지 않았다.** 백업이 만들어지는 것만 확인했다. 실제로 되살릴 수 있는지는 3단계에서 확인한다.
- 암호화는 저장된 파일이 평문이 아니라는 것만 확인했다. 키 없이 복호화가 실패하는지는 시험하지 않았다.
- 백업 실패 시의 동작(삭제 건너뜀, 실패 기록)은 구현했지만 일부러 실패시켜 확인하지 않았다.
- OSD 하나가 죽었을 때의 동작을 시험하지 않았다.
- 백업 사본은 Ceph 한 곳뿐이다. VM이 통째로 죽으면 OSD 3개가 함께 죽는다.
- S3 통신에 TLS가 없다.
- 2단계까지 포함해 처음부터 `make up`으로 재현되는지 확인하지 않았다.
- `ansible/.secrets/`를 잃으면 백업을 복구할 수 없다. 이 디렉터리의 보관 방법은 정하지 않았다.
