# 알림 훈련 결과: 20261201-124909-tuned

| 시나리오 | 유지(초) | 기대한 알림과 감지 시간(초) | 놓친 알림 | 기대하지 않은 알림 | 통지 수(발생/해소) |
|---|---|---|---|---|---|
| app-down | 120 | ServiceProbeFailed 78.3 | 없음 | 없음 | 1 / 1 |
| db-down | 120 | PostgresDown 67.4, ServiceProbeFailed — | ServiceProbeFailed | HighErrorRate | 2 / 2 |
| osd-down | 150 | CephOsdDown 81.2, CephNotHealthy — | CephNotHealthy | 없음 | 1 / 1 |
| s3-block | 400 | WalArchiveStuck 180.4, BackupFailed 415.3 | 없음 | 없음 | 2 / 2 |
| verify-fail | 60 | RestoreVerifyFailed 100.3 | 없음 | 없음 | 1 / 1 |
| app-restart | 150 |  | 없음 | 없음 | 0 / 0 |

- 통지 합계: 14건(발생 7건)
- 놓친 알림 합계: 2건

감지 시간은 장애를 낸 시각(호스트 시계)부터 통지가 수신기에 도착한 시각(관측 서버 시계)까지다.
규칙의 대기 시간(for), 지표 갱신과 수집 주기(각 15초), 평가 주기 15초, Alertmanager의 묶음 대기 10초가 모두 들어 있다.
사용한 규칙과 Alertmanager 설정은 같은 디렉터리의 `rules-used.yml`, `alertmanager-used.yml`이다.
