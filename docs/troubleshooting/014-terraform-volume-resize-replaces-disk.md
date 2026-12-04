# 014. 디스크 크기만 바꿨는데 Terraform이 볼륨을 다시 만들려 함(백업·DB 삭제 직전)

- 날짜: 2026-12-04
- 단계: 9단계 복제와 자동 전환(데이터 20GB로 키우기 준비)
- 환경: Terraform 1.x, `dmacvicar/libvirt` 0.8.3

## 현상

데이터를 20GB로 키우려고 `terraform/variables.tf`에서 `db-1`의 `data_disk_gb`(20 → 60)와 `backup-1`의 `osd_disk_gb`(15 → 40)만 바꾸고 `terraform plan`을 했다. 계획에 `libvirt_volume.data["db-1"] must be replaced`와 OSD 볼륨 3개의 `must be replaced`가 나왔다(`size ... # forces replacement`). 적용했다면 운영 DB의 데이터 디스크와 Ceph의 백업 전체가 지워졌다.

## 확인한 것

- `plan`은 아무것도 바꾸지 않는다. 바꾼 변수 파일을 따로 두고 `-var-file`로만 계획을 봤다.
- 교체 사유는 `size` 한 줄뿐이었다. 이 provider 버전은 볼륨 크기를 제자리에서 늘리지 않는다.
- 디스크를 새로 덧붙이면 볼륨은 새로 생기고, 도메인(VM 정의)만 교체된다. 기존 디스크 줄의 차이는 `wwn` 표시뿐이고 `volume_id`는 같았다.

## 원인

`libvirt_volume`의 `size`는 바꾸면 새 자원을 만들어야 하는 속성(ForceNew)이다. 변수 하나로 "늘리기"처럼 보이는 변경이 실제로는 "지우고 빈 디스크 만들기"다.

## 해결

크기를 바꾸지 않는 방법으로 돌아갔다.

- Ceph: 40GB 디스크 3개를 새 자원(`osd_extra`)으로 덧붙였다. 데이터를 옮긴 뒤 옛 15GB OSD 3개를 Ceph에서 뺐다(옛 디스크는 VM에 붙은 채 남음). 원시 용량 45GiB → 120GiB.
- `backup-1` 도메인 교체 전에 `virsh shutdown`으로 정상 종료했다. provider는 도메인을 지울 때 전원을 강제로 끈다.
- DB: 새 VM `ti-db-2`(데이터 60GB)를 만들고 복제한 뒤 주 서버를 옮긴다. 그 다음에 `db-1`의 데이터 디스크를 다시 만든다(사용자 승인).

## 남은 한계

- 옛 OSD 디스크 3개(각 15GB, 비어 있음)가 `backup-1`에 남아 있다.
- 다른 속성(메모리, vCPU)이 도메인을 교체하는지 하나하나 확인하지 않았다. 바꿀 때마다 `plan`을 본다.

## 배운 점

- 상태를 지닌 자원(DB, 백업)이 걸린 Terraform 변경은 `plan`의 `must be replaced`를 먼저 찾는다.
- "늘리기"는 "새로 더하고 옮긴 뒤 옛것 빼기"로 바꾸면 데이터를 잃지 않는다. 복제가 있으면 디스크 교체도 무중단이 된다.
