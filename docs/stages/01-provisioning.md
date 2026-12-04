# 1단계. 프로비저닝과 기본 구성

- 완료일: 2026-12-01
- 관련 코드: `terraform/`, `ansible/roles/{common,postgresql,app,nginx}`, `scripts/`, `Makefile`

## 1. 목표

빈 호스트에서 명령 한 줄로 가상 머신, Virtual Machine(VM)과 네트워크, 샘플 서비스가 올라오고, 같은 명령을 다시 실행해도 아무것도 바뀌지 않는 상태. 이후 단계(백업, 복구 검증, 관측)가 올라설 기반이다.

## 2. 구성

호스트 한 대(Ubuntu 24.04, i5-8500 6코어, RAM 31GB) 위에 Kernel-based Virtual Machine(KVM)과 libvirt로 VM을 띄운다. 12/1 기준 VM은 다섯 대(web 2, db 1, backup 1, obs 1)이고 로드밸런서는 7단계에서 더해졌다(그림 1). 샘플 서비스는 Nginx → gunicorn/Flask 주문 API → PostgreSQL 16이다.

![그림 1](../figures/internal/architecture.png)

*그림 1. 전체 구조(현재). 호스트 한 대 위의 VM과 네트워크 둘. 점선 상자의 ti-restore-1은 복구 검증 때만 생긴다. 9단계(12/4)에 DB가 두 대(Patroni, etcd)가 되고 앱은 로드밸런서의 5432를 거쳐 주 서버에 붙는다(9단계 문서 그림 96).*

망은 처음부터 둘로 나눴다. 서비스망 `ti-svc`(192.168.80.0/24, Network Address Translation(NAT))에는 운영 VM과 운영 Database(DB)가, 격리망 `ti-restore`(192.168.81.0/24, libvirt `mode=none`)에는 복구 검증 때만 생기는 VM과 복원 DB가 있다. 두 망을 잇는 길은 복구 검증 중 호스트의 Secure Shell(SSH) 역방향 포트 전달 하나뿐이다(그림 36).

![그림 36](../figures/internal/pr-two-networks.png)

*그림 36. 서비스망과 격리망의 분리. 운영 DB(ti-db-1)와 복원 DB(ti-restore-1)는 서로 다른 망에 있다. 굵은 선이 두 망을 잇는 유일한 길로, 검증 VM의 `127.0.0.1:18080`으로 들어온 것을 호스트가 받아 `192.168.80.31:8080`으로 넘긴다. SSH 연결이 끊기면 길도 사라진다. 격리망은 인터넷에도 서비스망에도 닿지 않는다(✕). 격리망의 쓰임은 3단계 문서.*

실행은 `make up` 하나로 묶었다: 호스트 준비 → Terraform → cloud-init → Ansible → 동작 확인(그림 2). 모든 VM에 키 인증 SSH, root 로그인 차단, 방화벽 기본 차단, 시간 동기화를 공통으로 건다.

![그림 2](../figures/internal/provisioning-pipeline.png)

*그림 2. `make up`이 실행하는 다섯 단계와 각 단계가 만드는 것. 인벤토리는 Terraform이 만든다.*

![그림 7](../figures/internal/storage-layout.png)

*그림 7. 디스크 구성. OS 디스크는 공유 기본 이미지의 얇은 복제이고, DB 데이터 디스크는 따로 붙였다.*

## 3. 결정과 근거

요구마다 한 가지를 고르고 대안을 버렸다(그림 37). 중심은 두 가지다. VM을 지웠다 만들어도 같은 모습이 되게 하는 것(고정 주소, 생성된 인벤토리, 레포 밖 비밀값), 그리고 뒤 단계의 장애 주입과 복구 검증을 미리 가능하게 하는 것(데이터 디스크 분리, 행 체크섬, 격리망). 결정마다의 근거는 부록 표.

![그림 37](../figures/internal/st12-prov-decisions.png)

*그림 37. 1단계의 설계 결정. 왼쪽은 요구, 가운데 회색은 채택한 것, 오른쪽 점선 상자는 택하지 않은 것이다. Proxmox 중첩 가상화는 6코어/31GB에서 서비스 VM에 쓸 자원이 모자라 버렸다.*

## 4. 검증

여섯 가지를 실제로 실행해 확인했고 모두 기대대로 나왔다(그림 38). web-1에 쓴 주문이 web-2에서 읽혔고, 재실행에서 VM 다섯 대 모두 `changed=0`, DB 5432 포트는 웹 서버 2대에서만 열렸다. DB를 직접 멈추자 상태 점검이 503으로 실패했고 Ansible이 되살리기까지 중단은 57초였다(그림 5).

![그림 38](../figures/internal/st12-prov-checks.png)

*그림 38. 1단계 검증이 닿은 곳. ① `make smoke`: 6개 항목 통과, web-1에 쓴 주문을 web-2에서 읽음. ② `make check`(재실행): 모든 VM `changed=0`. ③ `make lint`: terraform, yamllint, ansible-lint(production 프로필), shellcheck 통과. ④ 접근 통제: 호스트에서 DB :5432 차단. ⑤ `make down && make up`: `결과: 전부 통과`. ⑥ DB 중지 → 상태 점검 503 → `make config`로 재시작, 중단 57초.*

![그림 5](../figures/internal/failure-timeline.png)

*그림 5. DB를 직접 멈추고 감지·복구한 실습의 시간 순서.*

![그림 6](../figures/internal/access-control.png)

*그림 6. 허용한 접근 경로와 차단한 경로.*

![그림 3](../figures/internal/request-sequence.png)

*그림 3. 로드밸런서를 거친 주문 생성 요청과 DB 중단 때 상태 점검의 처리 순서(로드밸런서는 7단계에서 더한 것).*

## 5. 겪은 문제

VM이 "Permission denied"로 시작하지 못했다. AppArmor 프로필에 디스크가 빠진 것이 원인이었고, AppArmor를 끄지 않고 이 프로젝트의 풀 디렉터리만 허용해 풀었다(그림 4, [001](../troubleshooting/001-apparmor-volume-disk.md)).

![그림 4](../figures/internal/troubleshooting-apparmor.png)

*그림 4. VM 시작 실패의 원인을 좁히고 해결책을 고른 과정.*

## 6. 한계와 확인하지 않은 것

"외부 네트워크에서 VM에 직접 닿을 수 없다"는 libvirt NAT의 동작에 근거하며, 외부 장비에서 접속을 시도해 확인하지 않았다. 12/1 시점의 한계였던 두 가지는 뒤 단계에서 다뤘다. 웹 서버 앞 로드밸런서는 7단계에서 더했고, 손으로 바꾼 설정을 되돌리는 드리프트 점검은 6단계에서 자동화했다.

## 7. 직접 해보기

```
make up          # 처음부터 구축
make check       # 다시 실행해도 바뀌는 것이 없는지
make smoke       # 서비스 동작
ssh -i ~/.ssh/ti_ed25519 -o UserKnownHostsFile=~/.ssh/ti_known_hosts ops@192.168.80.11
```

## 12/2 감사 뒤 정정

`make check`가 플레이북이 돌지 않아도 통과를 냈고, 기본 이미지의 체크섬 검증이 한 번 실패하면 다음 실행이 검증 없이 지나갔다. 둘 다 고쳤고 고친 판정이 실패를 내는 것을 확인했다. 세부는 부록.

## 8. 그림

- 그림 1. 전체 구조
- 그림 36. 서비스망과 격리망의 분리
- 그림 2. `make up` 실행 순서
- 그림 7. 디스크 구성
- 그림 37. 1단계의 설계 결정
- 그림 38. 1단계 검증이 닿은 곳
- 그림 5. DB 중단 실습
- 그림 6. 접근 통제
- 그림 3. 요청 처리 순서
- 그림 4. AppArmor 문제 해결 과정

## 부록. 세부 기록

**표. 구성(12/1 기준)**

| 구분 | 내용 |
|---|---|
| 호스트 | Ubuntu 24.04, i5-8500 6코어, RAM 31GB, KVM + libvirt |
| 네트워크 | `ti-svc` 192.168.80.0/24(NAT), `ti-restore` 192.168.81.0/24(격리) |
| VM | web 2대, db 1대, backup 1대, obs 1대. 모두 Ubuntu 24.04 클라우드 이미지 기반 |
| 샘플 서비스 | Nginx → gunicorn/Flask 주문 API → PostgreSQL 16 |
| 공통 구성 | 키 인증 SSH, root 로그인 차단, 방화벽 기본 차단, 시간 동기화 |

**표. 결정과 근거**

| 결정 | 근거 | 택하지 않은 것 |
|---|---|---|
| KVM + libvirt + Terraform | 호스트에 이미 설치돼 있고 가볍다 | Proxmox 중첩 가상화: 6코어/31GB에서는 서비스 VM에 쓸 자원이 부족해진다 |
| 고정 IP를 cloud-init으로 설정 | VM을 지웠다 만들어도 주소가 같아 인벤토리와 방화벽 규칙이 유지된다 | DHCP 예약 |
| Ansible 인벤토리를 Terraform이 생성 | VM 정보를 사람이 옮겨 적다 틀리는 일을 없앤다 | 손으로 관리하는 인벤토리 |
| DB 데이터 디스크 분리 | OS는 살려 둔 채 데이터 디스크만 망가뜨리는 장애를 주입할 수 있다 | 단일 디스크 |
| 주문 행마다 체크섬 저장 | 복구 후 데이터가 원본과 같은지 행 단위로 확인한다 | 건수만 비교 |
| 격리 네트워크를 미리 생성 | 복원한 DB가 운영 대역에 접속하는 사고를 막는다 | 운영 대역에서 복구 검증 |
| 비밀번호는 실행 시 생성해 레포 밖에 저장 | 레포가 공개돼도 비밀값이 새지 않는다 | 변수 파일에 직접 기록 |
| 앱을 127.0.0.1에만 바인딩, systemd 권한 축소 | 앱이 탈취돼도 영향 범위를 줄인다 | 기본 설정 |

**표. 검증**

| 확인 | 방법 | 결과 |
|---|---|---|
| 서비스 동작 | `make smoke` | 6개 항목 통과. web-1에 쓴 주문이 web-2에서 읽힘 |
| 멱등성 | `make check` (재실행) | VM 5대 모두 `changed=0` |
| 정적 검사 | `make lint` | terraform, yamllint, ansible-lint(production 프로필), shellcheck 통과 |
| 접근 통제 | 동작 확인 스크립트 | DB 5432 포트는 웹 서버 2대에서만 열림. 호스트에서는 차단 |
| 처음부터 재현 | `make down && make up` | `결과: 전부 통과` |
| 장애 감지와 복구 | DB를 직접 중지 후 `make smoke`, `make config` | 상태 점검이 503으로 실패, Ansible이 재시작. 중단 57초 |

**12/1 시점의 한계(원문)**

- 웹 서버 2대 앞에 로드밸런서가 없다(7단계에서 추가 예정).
- "외부 네트워크에서 VM에 직접 접근할 수 없다"는 libvirt NAT의 동작에 근거하며, 외부 장비에서 접속을 시도해 확인하지 않았다.
- 설정을 손으로 바꾼 뒤 Ansible이 되돌리는 드리프트 실습은 아직 하지 않았다(6단계에서 자동 점검으로 다룬다).

**12/2 감사 뒤 정정(세부)**

- `make check`가 플레이북이 돌지 않아도 통과를 냈다(종료 코드를 버리고 요약 줄만 검색). 종료 코드를 보고 요약에 모든 호스트가 있어야 통과하게 고쳤다. 플레이북이 시작하지 못하는 조건에서 옛 판정식은 통과, 고친 것은 실패를 냈다(`docs/reports/audit/20261202-fixes/make-check-failure-path.txt`).
- 기본 이미지의 체크섬 검증이 실패하면 받은 파일이 남아 다음 실행이 검증 없이 지나갔다. 임시 이름으로 받아 검증한 뒤에만 제자리에 두고, 검증한 해시를 기록해 실행할 때마다 대조하게 고쳤다. 기록과 이미지가 다르면 종료 코드 1로 멈추는 것을 확인했다(`host-setup-image-check.txt`). 내려받기부터 다시 하는 경로는 시험하지 않았다. 서명(GPG)은 확인하지 않는다.
