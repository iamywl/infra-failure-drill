# 001. Terraform으로 만든 VM이 "Permission denied"로 시작하지 못함

- 날짜: 2026-12-01
- 단계: 1단계(VM 프로비저닝)
- 환경: Ubuntu 24.04, libvirt 10.0, QEMU 8.2, terraform-provider-libvirt 0.8.x

## 현상

`terraform apply`에서 네트워크, 풀, 디스크는 만들어졌지만 VM 5대가 모두 시작에 실패했다.

```
Error: error creating libvirt domain: internal error: process exited while connecting to monitor:
qemu-system-x86_64: -blockdev {"driver":"file","filename":"/var/lib/libvirt/images/ti/ti-base-noble.qcow2",...}:
Could not open '/var/lib/libvirt/images/ti/ti-base-noble.qcow2': Permission denied
```

열지 못한 파일은 VM 자신의 디스크가 아니라, 모든 VM이 공유하는 **기본 이미지(backing file)** 였다.

## 확인한 것

| 가설 | 확인 방법 | 결과 |
|---|---|---|
| 파일 권한(DAC) 문제 | `ls -la`, `namei -l`로 경로 전체 권한 확인 | 파일 `0644`, 상위 디렉터리 모두 `x` 있음 |
| qemu 계정이 못 읽음 | `sudo -u libvirt-qemu head -c 4 <파일>` | 정상적으로 읽힘. 기각 |
| 5대 동시 시작의 경합 | `virsh start ti-web-1`로 한 대만 시작 | 똑같이 실패. 기각 |
| AppArmor(MAC) 차단 | `dmesg`, `journalctl`에서 `DENIED` 검색 | 관련 로그 없음. 이 시점에는 판단 불가 |
| AppArmor 프로필 내용 | `virsh dumpxml ti-web-1 \| sudo /usr/lib/libvirt/virt-aa-helper -d -r -u libvirt-<UUID>` | 허용 경로에 `seed.iso`만 있고 디스크 이미지가 없음 |

마지막 확인이 결정적이었다. libvirt는 VM을 시작할 때 `virt-aa-helper`로 VM별 AppArmor 프로필을 만들고,
그 VM이 써도 되는 파일 경로를 적어 넣는다. 그런데 이 목록에 디스크가 빠져 있었다.

VM 정의를 보면 이유가 드러난다.

```xml
<disk type='volume' device='disk'>
  <source pool='ti-pool' volume='ti-web-1-root.qcow2'/>   <!-- 경로가 아니라 풀/볼륨 이름 -->
</disk>
<disk type='file' device='cdrom'>
  <source file='/var/lib/libvirt/images/ti/ti-web-1-seed.iso'/>   <!-- 경로 -->
</disk>
```

## 원인

terraform-provider-libvirt는 디스크를 `type='volume'`(풀과 볼륨 이름 참조)로 정의한다.
`virt-aa-helper`는 `type='file'`처럼 경로가 직접 적힌 디스크만 프로필에 넣고, `type='volume'`은 실제 경로로 풀어내지 못한다.
그 결과 디스크와 그 backing file이 허용 목록에서 빠졌고, QEMU가 backing file을 여는 순간 AppArmor가 막았다.

Unix 권한은 정상이어서 `ls`만 봐서는 원인을 알 수 없었다. 차단 로그도 남지 않아 "권한 문제가 아닌데 Permission denied"라는 혼란스러운 상태가 됐다.

## 해결

AppArmor를 끄지 않고, 이 프로젝트의 풀 디렉터리만 QEMU에 허용했다.

```
# /etc/apparmor.d/local/abstractions/libvirt-qemu
  /var/lib/libvirt/images/ti/** rwk,
```

`scripts/host-setup.sh`가 이 규칙을 넣는다(이미 있으면 건너뛴다). `make infra`가 이 스크립트를 먼저 실행하므로 새 호스트에서도 같은 문제가 재발하지 않는다.

### 고르지 않은 방법

- `/etc/libvirt/qemu.conf`에 `security_driver = "none"`: 검색하면 가장 많이 나오는 해결책이지만 **모든 VM의 격리를 끈다.** VM이 탈취됐을 때 호스트 파일에 접근하는 것을 막는 장치를 없애는 것이라 택하지 않았다.
- XSLT로 디스크 정의를 `type='file'`로 바꾸기: 동작은 하지만 provider 내부 동작에 의존하는 우회라 유지보수가 어렵다.

### 부수 문제

VM 시작은 실패했지만 **VM 정의는 libvirt에 남았고 Terraform 상태에는 기록되지 않았다.**
규칙을 고친 뒤 다시 `apply`하자 `domain 'ti-web-1' already exists`로 실패했다.
`virsh undefine`으로 남은 정의 5개를 지운 뒤 다시 적용해 실제 상태와 Terraform 상태를 맞췄다.

## 배운 점

- "Permission denied"는 Unix 권한만 뜻하지 않는다. DAC(소유자/모드)가 정상이면 MAC(AppArmor, SELinux)을 의심한다.
- 차단 로그가 없다고 AppArmor가 아니라고 단정할 수 없다. 로그 대신 **실제로 생성되는 프로필 내용**을 확인하는 편이 확실했다.
- 가설을 하나씩 실험으로 기각했다. 특히 "한 대만 시작해 보기"로 경합 가설을 1분 만에 지울 수 있었다.
- 보안 기능을 끄는 해결책은 빠르지만, 허용 범위를 최소로 여는 방법을 먼저 찾는다.
- 선언형 도구라도 작업이 중간에 실패하면 실제 상태와 기록된 상태가 어긋날 수 있다. 실패 후에는 양쪽을 대조한다.
