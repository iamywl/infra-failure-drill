# 008. 기본 패키지 저장소가 응답하지 않아 새 VM 구성이 멈춤

- 날짜: 2026-12-01
- 단계: 7단계(로드밸런서 VM 추가)
- 환경: Ubuntu 24.04 클라우드 이미지, cloud-init 26.1, Ansible core 2.16

> 시각은 호스트 기준 UTC다.

## 현상

로드밸런서 VM(`ti-lb-1`)을 Terraform으로 만들고 `make config`를 실행했다. 첫 작업인 "Cloud-init 완료 대기"에서 멈춰 18분이 지나도 넘어가지 않았다. VM은 떠 있었고 SSH도 됐다. 다른 VM 5대는 같은 작업을 바로 통과했다.

## 확인한 것

"새것만 안 된다"는 모양이라 처음에는 새 VM의 문제로 보였다(그림 1). `cloud-init`은 `apt-get update`를 기다리는 중이었고, 로그에는 `archive.ubuntu.com` 항목마다 `Ign:`이 찍혀 있었다. 원인을 가른 것은 **기존 VM(ti-web-1)과 호스트에서 같은 주소로 `curl`을 해 본 한 번의 확인**이다. 똑같이 응답이 없었다. 다른 주소(`github.com`, `kr.archive.ubuntu.com` 등)는 정상이었고, 저장소의 IP별 80번 포트는 `archive.ubuntu.com`이 9개 중 2개만 열려 있었다. 확인 전체는 부록.

![그림 1](../figures/internal/ts-repo-trace.png)

*그림 1. cloud-init 대기의 원인을 좁힌 과정. ①~④는 확인한 순서다. 가지 위의 이름은 각 확인이 시험한 가설이다. 새 VM 가설은 기존 VM과 호스트도 같이 실패해, 우리 네트워크 가설은 다른 주소가 모두 정상이라 기각했다(✕). 굵은 선은 채택한 원인과 해결이고 회색은 원인이다.*

기존 VM들이 멀쩡해 보인 것은 패키지 목록을 1시간 동안 다시 받지 않게 해 둔 덕분에(`cache_valid_time`) 그동안 저장소에 갈 일이 없었기 때문이다.

## 원인

Ubuntu 기본 저장소 쪽의 장애였다. 우리 네트워크나 VM 설정의 문제가 아니었다. 새 VM은 첫 부팅 때 cloud-init이 `apt-get update`와 패키지 설치를 한다(`package_update: true`). 이 단계가 **우리가 통제하지 못하는 외부 서비스 하나**에 묶여 있었고, 기다리는 쪽 어디에도 상한이 없었다(그림 2).

![그림 2](../figures/internal/pr-wait-chain.png)

*그림 2. 상한 없는 기다림의 사슬. Ansible은 cloud-init을, cloud-init은 apt를 기다렸고 apt는 응답 없는 저장소의 IP를 하나씩 시도하며 시간 초과를 기다렸다. 기존 VM 5대는 목록 갱신을 1시간 동안 생략하게 해 둬 저장소에 가지 않았다(회색 점선).*

같은 의존은 다른 곳에도 있었다. 이날 저장소가 계속 죽어 있었다면 7단계의 롤링 패치(`apt dist-upgrade`)도, 새 패키지를 까는 모든 역할도 멈췄을 것이다.

## 해결

1. **저장소를 국내 미러로 돌렸다.** `common` 역할의 첫 작업이 `/etc/apt/sources.list.d/ubuntu.sources`의 주소를 `apt_mirror`(`http://kr.archive.ubuntu.com/ubuntu`)로 바꾼다. 보안 업데이트 저장소도 같은 미러를 쓴다.
2. **cloud-init에 기대는 범위를 줄였다.** cloud-init이 오류로 끝나도 구성을 계속한다. cloud-init에 기대는 것은 접속 계정뿐이고, 패키지(`qemu-guest-agent` 포함)는 Ansible이 보장한다.
3. `ti-lb-1`은 손으로 풀었다. 저장소 주소를 미러로 바꾸고 멈춰 있던 `apt-get update`를 끊었다. cloud-init은 `status: error`(`qemu-guest-agent` 설치 실패)로 끝났고, 이어서 `make config`가 그 패키지를 설치했다.

적용 후 `make config`가 6대 모두 `failed=0`으로 끝났고 `make smoke`가 통과했다. 웹 서버의 패키지 91개 갱신(7단계의 첫 패치 훈련)도 미러에서 받았다.

## 남은 한계

- **새 VM의 첫 부팅은 12/2부터 미러를 쓴다.** 처음에는 cloud-init 설정(`terraform/templates/user-data.tftpl`)을 고치지 않았다. 고치면 Terraform이 기존 VM 전부의 cloud-init 디스크를 다시 만들려 하기 때문이다. 12/2에 전체를 지우고 다시 만들면서 `apt` 절을 넣었고, 새로 만든 `ti-lb-1`의 저장소 주소가 첫 부팅부터 미러인 것을 확인했다. 기본 저장소가 죽은 상태에서 첫 부팅이 되는지는 시험하지 않았다(12/2에는 장애 여부를 확인하지 않았다).
- `ti-lb-1`의 cloud-init 상태는 `error`로 남아 있다. 동작에는 영향이 없지만 `cloud-init status`는 계속 오류를 말한다.
- 미러는 원본보다 늦게 갱신될 수 있다. 보안 패치가 미러에 도착하는 지연을 재지 않았다. 미러 자체가 죽는 경우의 대비(두 번째 미러)도 없다.
- Grafana, OpenSearch, Fluent Bit, WAL-G, VictoriaMetrics는 각자의 외부 저장소에서 받는다. 그쪽이 죽으면 새로 구성할 수 없다. 내려받은 파일을 내부에 보관하는 저장소는 만들지 않았다.
- 복구 검증용 이미지는 패키지를 미리 넣어 두어(3단계) 이 문제와 무관했다. 같은 방식(패키지를 미리 넣은 이미지)을 일반 VM에 적용하는 것은 검토하지 않았다.
- 외부 장애가 왜 일어났고 언제 끝났는지는 확인하지 않았다.

## 배운 점

- **"다른 것은 다 되는데 새것만 안 된다"면 새것의 문제라고 단정하기 전에, 기존 것이 같은 일을 하고 있었는지부터 본다.** 기존 VM은 저장소에 갈 일이 없어서 멀쩡해 보였을 뿐이다. 기존 VM에서 같은 `curl`을 해 본 것이 원인을 가른 한 번의 확인이었다.
- 프로비저닝 경로에 있는 외부 의존은 평소에는 보이지 않다가 가장 필요한 순간(새 서버를 급히 올려야 할 때)에 드러난다. 의존을 목록으로 적어 두고, 대체 경로를 갖거나 미리 받아 둔다.
- 기다리는 단계에는 상한을 둔다. 3단계의 백업(006)과 같은 모양의 문제다. 끝나지 않는 작업은 실패보다 다루기 어렵다.
- 격리 환경용으로 만든 "패키지를 미리 넣은 이미지"가 외부 장애에도 강했다. 설계 의도와 다른 곳에서 효과가 났다.

## 부록. 세부 기록

**표. 확인한 것**

| 확인 | 결과 |
|---|---|
| `cloud-init status --long` (ti-lb-1) | `status: running`. 부팅 17분째 |
| 무엇을 기다리나 (`systemctl list-jobs`, `pgrep`) | `cloud-final.service`가 `apt-get update`를 돌리는 중 |
| cloud-init 출력 로그 | `archive.ubuntu.com` 항목마다 `Ign:`(받지 못하고 넘어감) |
| VM에서 `curl http://archive.ubuntu.com/…`, `security.ubuntu.com` | 8초 안에 응답 없음 |
| **기존 VM(ti-web-1)과 호스트에서 같은 주소** | 똑같이 응답 없음. 새 VM의 문제가 아니다 |
| 호스트에서 다른 곳 | `github.com`, `apt.grafana.com`, `kr.archive.ubuntu.com`, `1.1.1.1` 모두 정상 |
| 저장소의 IP별 80번 포트 | `archive.ubuntu.com`은 9개 중 2개, `security.ubuntu.com`은 9개 중 1개만 열려 있었다 |
| 5분 동안 40초 간격으로 다시 시도(14:37~14:42) | 6번 모두 응답 없음. 약 25분 뒤(15:03)에도 같았다 |

apt는 IP를 하나씩 시도하며 시간 초과를 기다리고, cloud-init은 그것이 끝나기를 기다리고, Ansible은 cloud-init이 끝나기를 기다렸다.
