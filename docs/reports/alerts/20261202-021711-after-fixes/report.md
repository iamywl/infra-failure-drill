# 알림 훈련 결과: 20261202-021711-after-fixes

| 시나리오 | 유지(초) | 기대한 알림과 감지 시간(초) | 놓친 알림 | 기대하지 않은 알림 | 통지 수(발생/해소) |
|---|---|---|---|---|---|
| app-down | 120 | ServiceProbeFailed 77.2 | 없음 | 없음 | 1 / 2 |
| db-down | 120 | PostgresDown 71.0, ServiceProbeFailed — | ServiceProbeFailed | 없음 | 1 / 1 |

- 통지 합계: 5건(발생 2건)
- 놓친 알림 합계: 1건 (억제 규칙이 있으면 증상 알림은 일부러 보내지 않는다. 원인 알림 기준의 판정은 chaos/alert_compare.py)

감지 시간은 장애를 낸 시각(호스트 시계)부터 통지가 수신기에 도착한 시각(관측 서버 시계)까지다.
규칙의 대기 시간(for), 지표 갱신과 수집 주기, 평가 주기, 질의 지연, Alertmanager의 묶음 대기가 모두 들어 있다.
사용한 규칙과 Alertmanager 설정은 같은 디렉터리의 `rules-used.yml`, `alertmanager-used.yml`이다.
