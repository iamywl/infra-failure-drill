# 017. 디스크 공간을 돌려받으려다 백업 VM이 사라짐(xsltproc 없음), 얇은 볼륨의 부풀음

- 날짜: 2026-12-04
- 단계: 9단계(데이터 5GB 시드와 복구 실험 뒤 호스트 디스크 73%, df 표시 77%)
- 환경: `dmacvicar/libvirt` 0.8.3, qcow2 얇은 볼륨, MicroCeph BlueStore

## 현상

1. 5GB 시드, 재복제, 시점 복구를 몇 번 되풀이하자 호스트 디스크가 35.7%에서 73%(286GiB 중 208GiB, `df` 표시 77%)가 됐다. DB 데이터는 노드마다 약 5.5GB였는데 데이터 볼륨은 23GB, 39GB였다.
2. 지운 공간을 돌려받으려고 `ti-backup-1` 도메인에 디스크 discard를 넣는 Terraform을 적용하자, 옛 도메인은 지워지고 새 도메인은 `exec: "xsltproc": executable file not found`로 만들어지지 않았다. VM 정의가 사라져 백업 저장소가 몇 분 멈췄다.

## 확인한 것

- 볼륨: `virsh vol-list --details`의 할당 크기(23.01GiB, 39.31GiB)와 게스트 `du`(5.2GB, 5.5GB) 차이. 게스트 안에서 지워도 할당은 그대로였다.
- 도메인 XML의 디스크 `driver`에 `discard` 속성이 없었다(libvirt 기본값 ignore). 게스트의 `lsblk -D`도 discard 미지원이었다.
- Ceph 저장 15GiB 중 백업은 2.3GB, 나머지는 WAL 1,650개였다. 시드로 데이터 약 4GB를 넣는 동안 압축 전 WAL이 약 26GB 생겼다(생성 시각을 무작위로 흩어 둔 색인 → 체크포인트마다 전체 페이지 쓰기).
- 적용 실패 직후 `virsh domstate ti-backup-1` → `failed to get domain`. 볼륨은 남아 있었다.

## 원인

- 얇은 볼륨은 게스트가 블록을 지웠다고 알리지(discard/TRIM) 않으면 호스트 공간을 돌려주지 않는다. 재복제와 복구는 매번 새 블록에 쓰므로 할당이 쌓이기만 했다.
- provider는 `xml { xslt }`가 있으면 호스트의 `xsltproc`로 XML을 바꾼다. 도메인 교체는 "지우고 만들기"라 만들기 단계에서 실패하면 VM이 없는 상태로 남는다. 첫 시도는 `sg libvirt -c '...'` 안에서 `-target`의 따옴표가 벗겨져 apply 자체가 안 됐고(VM은 꺼진 채 남음), 두 번째가 위 실패였다.

## 해결

- 호스트에 `xsltproc` 설치, `scripts/host-setup.sh`에 추가. 다시 적용해 도메인을 만들었다(Ceph HEALTH_OK까지 확인).
- Terraform `discard_vms`(db-1, db-2, backup-1)에 `templates/disk-discard.xsl`로 `discard='unmap'`. Ceph 역할에 `bdev_enable_discard`, `bdev_async_discard`.
- DB는 대기 서버부터 한 대씩: 정상 종료 → 도메인 교체 → streaming 확인 → `fstrim`. 사이에 계획된 전환으로 주 서버를 옮겼다(손실 없음).
- 옮겨 둔 데이터 디렉터리(`main.before-restore-*`, 각 6.1GB)를 지웠다(사용자 지시).
- 결과: 데이터 볼륨 23.0 → 5.5GiB, 39.3 → 5.8GiB, 호스트 디스크 73% → 53%(`df` 표시 77% → 56%). 비율은 사용량 ÷ 파티션 크기다.

## 남은 한계

- OSD 볼륨(각 약 17.5GiB)은 거의 줄지 않았다. BlueStore는 discard를 켠 뒤에 지우는 공간만 알린다. 이미 비어 있던 공간은 돌려주지 않았다.
- 시점 복구 뒤 Ceph의 WAL이 많이 늘었다. `wal_log_hints=on`에서 복구본을 처음 읽을 때 힌트 비트가 전체 페이지 쓰기를 만든 것으로 추정한다(확인하지 않음).
- 웹·로드밸런서·관측 VM에는 discard를 켜지 않았다.

## 배운 점

- 도메인 교체가 있는 Terraform 변경은 대상 하나로 먼저 해 본다. 실패하면 VM이 "없는" 상태가 될 수 있다.
- 얇은 볼륨에서 복구 훈련을 되풀이하면 호스트 디스크가 조용히 찬다. 용량은 게스트가 아니라 호스트에서 잰다.
- 데이터를 키울 때 늘어나는 것은 데이터보다 WAL이 크다. 백업 저장소 용량은 데이터가 아니라 WAL 생성량으로 잡는다.
