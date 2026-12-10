# 020. 매일 드리프트 점검이 6일 동안 DB 서버에서 중간에 멈춤

- 날짜: 2026-12-10(발견·수정), 실패는 2026-12-04 20:30 UTC 실행부터 6회
- 발견: 포트폴리오 결과 보고를 쓰려고 `docs/reports/drift/`를 다시 읽다가
- 환경: Ansible 확인 모드(`--check --diff`)로 도는 매일 드리프트 점검(`scripts/drift-check.sh`), Patroni 역할

## 현상

`docs/reports/drift/20261204-203024.md`부터 6회 연속 판정이 "어긋남 있음"이었다. 어긋난 작업은 0이고, ti-db-1과 ti-db-2에서 작업 하나씩 실패했다.

```
patroni : 노드가 실행 상태가 될 때까지 대기
The conditional check 'patroni_health.status == 200' failed. ... 'dict object' has no attribute 'status'
```

알림 규칙 `ConfigDrift`, `DriftCheckFailed`는 2026-12-05 05:31(KST)부터 제대로 켜져 있었다(Alertmanager API로 확인). 하지만 알림 수신기가 파일에 적기만 해서 아무도 보지 않았다.

## 확인한 것

- 실패한 작업은 `ansible.builtin.uri`로 Patroni의 `/health`를 부르고 `until: patroni_health.status == 200`으로 기다린다.
- `uri` 모듈은 확인 모드에서 실행되지 않고 건너뛴다. 건너뛴 결과에는 `status`가 없어 `until` 조건을 계산하다 오류가 난다.
- 그 작업에 `check_mode: false`를 붙이고 다시 점검하자, 바로 다음 `uri` 작업(`/primary`로 역할 확인)에서 같은 오류가 났다. 거기에도 붙이자 점검이 끝까지 돌았다.
- 끝까지 돌자 그동안 가려져 있던 어긋남이 하나 드러났다. ti-db-1의 스키마 파일(`postgresql : 스키마 파일 복사`)이 코드와 달랐다. 6일 동안 DB 서버에서 이 작업 뒤의 모든 설정은 비교되지 않았다.

## 원인

9단계(12/4)에 Patroni 역할을 붙이면서, 실제로 설정을 적용하는 실행만 확인하고 확인 모드(드리프트 점검)로는 돌려 보지 않았다. `command` 작업에는 `check_mode: false`를 붙여 두었지만 `uri` 작업 둘에는 빠졌다.

알림을 사람이 받지 않아 6일 동안 몰랐다.

## 해결

- `ansible/roles/patroni/tasks/main.yml`의 `uri` 작업 둘에 `check_mode: false`를 붙였다. 둘 다 읽기만 하는 GET이라 확인 모드에서 실행해도 아무것도 바꾸지 않는다.
- 고친 상태 확인 작업은 Patroni가 내려가 있으면 최대 2시간(720회 × 10초) 기다린다. 점검 모드에서는 재시도를 1회로 줄였다(`retries: "{{ 1 if ansible_check_mode else 720 }}"`). 자체 모의 검토(SRE 관점)에서 지적받았다.
- `make config`로 스키마 파일 어긋남과 019의 제외 목록을 반영했다. 스키마 파일이 누가 언제 왜 달라졌는지는 추적하지 않고 맞췄다. 변경 통제 관점에서는 출처를 먼저 확인했어야 한다.
- `make drift`를 다시 돌려 모든 VM에서 어긋남 0, 실패 0을 확인했다(`docs/reports/drift/` 2026-12-10 실행).

## 배운 점

- 점검 도구를 바꾸는 단계에서는 점검 도구 자체도 다시 돌려 봐야 한다. 드리프트 점검은 "있다 ≠ 된다"를 확인하는 장치인데, 그 장치가 "있다"인 채로 6일을 보냈다.
- 알림 규칙이 울리는 것과 사람이 받는 것은 다르다. 수신기를 사람에게 닿는 곳(메신저·호출)으로 바꾸는 것이 다음 할 일이다.
