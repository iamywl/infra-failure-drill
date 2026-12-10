# 드리프트 점검: 20261209-203024

- 판정: **어긋남 있음**

| 호스트 | 어긋난 작업 | 실패한 작업 |
|---|---|---|
| ti-backup-1 | 0 | 0 |
| ti-db-1 | 0 | 1 |
| ti-db-2 | 0 | 1 |
| ti-lb-1 | 0 | 0 |
| ti-obs-1 | 0 | 0 |
| ti-web-1 | 0 | 0 |
| ti-web-2 | 0 | 0 |

## ti-db-1: (실패) patroni : 노드가 실행 상태가 될 때까지 대기

The conditional check 'patroni_health.status == 200' failed. The error was: error while evaluating conditional (patroni_health.status == 200): 'dict object' has no attribute 'status'. 'dict object' has no attribute 'status'

## ti-db-2: (실패) patroni : 노드가 실행 상태가 될 때까지 대기

The conditional check 'patroni_health.status == 200' failed. The error was: error while evaluating conditional (patroni_health.status == 200): 'dict object' has no attribute 'status'. 'dict object' has no attribute 'status'
