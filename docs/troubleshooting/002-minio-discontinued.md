# 002. 계획한 백업 저장소(MinIO)를 설치할 수 없어 Ceph로 교체

- 날짜: 2026-12-01
- 단계: 2단계(백업 저장소)

## 현상

백업 저장소로 MinIO를 쓰기로 계획했다. 설치 전에 배포 파일과 체크섬 주소를 확인하자 공식 다운로드 서버가 `410 Gone`을 돌려줬다. 응답 본문은 오픈소스 MinIO 서버와 클라이언트가 보관(archived) 처리됐고 보안 업데이트도 없다고 안내했다(원문은 부록).

## 확인한 것

클라이언트(`mc`)도 같은 `410 Gone`이었고, Ubuntu 24.04 저장소에도 패키지가 없었다. 함께 쓸 WAL-G(v3.0.10)는 문제없이 받을 수 있었다. 설치할 방법이 없다는 것보다 **보안 업데이트가 끊겼다**는 점이 더 큰 문제였다. 백업 저장소는 모든 데이터의 사본이 모이는 곳이라, 취약점이 고쳐지지 않는 소프트웨어를 둘 수 없다.

## 대안 검토와 결정: Ceph (MicroCeph)

S3 호환 API를 유지하면 WAL-G와 Restic 쪽 설계는 그대로 두고 저장소만 바꿀 수 있다. 후보 셋(Garage, SeaweedFS, Ceph RGW) 가운데 실무에서 만날 가능성이 가장 높은 Ceph 객체 게이트웨이(RADOS Gateway, RGW)를 골랐고, 단점 셋은 구성으로 줄였다(그림 1).

![그림 1](../figures/internal/storage-decision.png)

*그림 1. MinIO 중단을 발견하고 Ceph로 교체한 과정. 굵은 선은 채택, 점선은 기각이다. 아래 세 상자는 Ceph의 단점(무거움, 단일 노드, 자동 업데이트)과 각각을 줄인 구성이다. 후보 비교와 구성의 세부는 부록.*

## 결과

`ceph -s`가 `HEALTH_OK`, 디스크마다 하나씩 둔 객체 저장 데몬(Object Storage Daemon, OSD) 3개 모두 `up/in`, 풀 6개 모두 3중 복제였다. S3 계정은 서로의 버킷에 접근하지 못했고(`AccessDenied`), WAL-G와 Restic의 백업과 검사가 모두 통과했다. 직접 확인한 항목 전체는 부록.

## 남은 한계

- VM 한 대가 통째로 죽으면 OSD 3개가 같이 죽는다. 디스크 한 개의 장애만 견딘다.
- OSD 한 개를 일부러 죽였을 때 실제로 서비스가 유지되고 복구되는지는 아직 시험하지 않았다(3단계 장애 주입에서 할 것).
- S3 통신에 TLS가 없다.

## 배운 점

- 도구를 고르기 전에 **지금도 유지보수되는지**부터 확인한다. 예전에 널리 쓰였다는 사실이 현재 상태를 보장하지 않는다.
- 인터페이스(S3 API)에 맞춰 설계해 두면 구현체가 사라져도 한 계층만 바꾸면 된다.
- 단점을 그대로 받아들이기 전에, 구성으로 줄일 수 있는지 먼저 따져본다(디스크 3개로 복제 확보).

## 부록. 세부 기록

### 다운로드 서버의 응답

```
$ curl -sI https://dl.min.io/server/minio/release/linux-amd64/minio
HTTP/2 410
```

> The open-source MinIO Server, MinIO Client (mc) and MinIO KES projects are archived and no longer maintained.
> MinIO does not provide product support, security updates, or security advisories for them (...)
> These files are no longer served from this site.

**표. 설치 가능 여부 확인**

| 확인 | 결과 |
|---|---|
| 클라이언트(`mc`) 다운로드 | 같은 `410 Gone` |
| Ubuntu 24.04 저장소에 패키지가 있는지 (`apt-cache policy minio`) | 없음 |
| WAL-G는 받을 수 있는지 | v3.0.10, Ubuntu 24.04용 파일과 SHA256 제공. 문제없음 |

### 후보 비교

**표. S3 호환 저장소 후보**

| 후보 | 장점 | 단점 |
|---|---|---|
| Garage | 프로세스 1개, 가볍다 | 버전 관리와 객체 잠금이 없다. AGPL |
| SeaweedFS | S3 기능 범위가 넓다. Apache 2.0 | 볼륨 크기 조정과 메타데이터 저장소 관리가 필요하다 |
| **Ceph RGW** | 오픈소스 프라이빗 클라우드에서 사실상 표준 | 무겁고 개념이 많다. 단일 노드로는 복제를 보여주기 어렵다 |

각 후보의 최신 안정 버전과 다운로드 가능 여부는 직접 확인했다(Garage v2.6.0, SeaweedFS 4.56). SeaweedFS와 Garage의 세부 특성은 문서 지식에 근거한 것이고, 이 환경에서 돌려 비교하지는 않았다.

### 단점을 줄인 구성

- **무겁다** → Ubuntu의 간소화 배포판 MicroCeph를 쓰고, `ti-backup-1` 메모리를 2GB에서 6GB로 늘렸다. OSD 메모리 목표치를 기본 4GB에서 1GB로 낮췄다.
- **단일 노드는 복제를 못 보여준다** → VM에 디스크 3개를 붙여 OSD를 3개로 만들었다. MicroCeph는 노드가 하나일 때 장애 단위를 "호스트"가 아니라 "OSD"로 잡는 규칙(`microceph_auto_osd`)을 쓰므로, 한 VM 안에서도 모든 풀이 3중 복제(`size 3, min_size 2`)로 동작한다.
- **snap이 스스로 업데이트한다** → `snap refresh --hold`로 막았다. 스토리지가 예고 없이 재시작되면 안 된다.

### 결과 (직접 확인한 것)

- `ceph -s`: `HEALTH_OK`, OSD 3개 모두 `up/in`, 모든 PG `active+clean`
- 풀 6개 모두 `replicated size 3 min_size 2`
- S3 계정 격리: `restic` 계정으로 `pg-backups` 버킷을 읽거나 목록을 보려 하면 `AccessDenied`. 반대 방향도 같다.
- WAL-G 전체·변경분 백업 성공, `wal-verify integrity` 결과 `OK`
- Restic으로 VM 5대 스냅샷 생성, `restic check`에서 오류 없음, 파일 하나를 복원해 내용 확인
