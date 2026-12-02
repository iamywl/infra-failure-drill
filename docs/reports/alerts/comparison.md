# 알림 개선 전후 비교

- 전: `20261201-120034-baseline`, `20261201-124303-baseline-restart`
- 후: `20261201-124909-tuned`, `20261201-132636-tuned-2` (같은 시나리오가 여러 번이면 마지막 실행)

`chaos/alert_compare.py`가 각 실행의 `scenarios.jsonl`과 `notifications.jsonl`에서 계산했다. 시나리오마다 한 번씩 실행한 값이다.

| 시나리오 | 원인 알림의 감지 시간(초) 전 | 후 | 발생 통지 전 | 후 | 통지된 알림 전 | 후 | 후: 억제된 알림 |
|---|---|---|---|---|---|---|---|
| app-down (tuned-2) | ServiceProbeFailed 98.9 | ServiceProbeFailed 92.7 | 2 | 1 | ServiceProbeFailed, TargetDown | ServiceProbeFailed | TargetDown |
| db-down (tuned-2) | PostgresDown 97.8 | PostgresDown 78.0 | 5 | 1 | HighErrorRate, PostgresDown, ServiceProbeFailed | PostgresDown | ServiceProbeFailed |
| osd-down | CephOsdDown 96.7 | CephOsdDown 81.2 | 2 | 1 | CephNotHealthy, CephOsdDown | CephOsdDown | CephNotHealthy |
| s3-block | WalArchiveStuck 195.7, BackupFailed 430.6 | WalArchiveStuck 180.4, BackupFailed 415.3 | 2 | 2 | BackupFailed, WalArchiveStuck | BackupFailed, WalArchiveStuck | 없음 |
| verify-fail | RestoreVerifyFailed 97.8 | RestoreVerifyFailed 100.3 | 1 | 1 | RestoreVerifyFailed | RestoreVerifyFailed | 없음 |
| app-restart | (알림이 없어야 함) | (알림이 없어야 함) | 0 | 0 | 없음 | 없음 | 없음 |

- 발생 통지 합계: 12건 → 6건
- 도착하지 않은 원인 알림: 0건 → 0건
