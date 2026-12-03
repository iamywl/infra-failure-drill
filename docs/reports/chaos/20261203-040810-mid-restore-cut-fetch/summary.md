# 시나리오 B: 복원 도중 S3 단절 (fetch) — 20261203-040810

- restore_command: `restore_command = '/usr/local/bin/ti-wal-restore "%f" "%p" {{ walg_wal_fetch_timeout }}'`
- 시작 타임라인 14, 기준점 주문 8082건(최대 id 8229), 부하가 응답받은 주문 100건
- 감시 루프 기록: `cut 1796270921.789972183 fetch-running 1MB-on-disk`

## 1차 복구(도중 차단)

| 항목 | 값 |
|---|---|
| 플레이북 종료 코드 | 2 |
| 차단 뒤 DB | 쓰기 가능이 되지 않았다(안전) |
| 멈춘 wal-fetch에 보낸 SIGTERM | 0번  (첫 번째는 차단 None초 뒤) |
| 첫 SIGTERM → 쓰기 가능 / PostgreSQL 사라짐 | None초 / None초 |
| 차단 → 쓰기 가능 | None초 |
| 차단 → PostgreSQL 프로세스 사라짐 | None초 |
| 차단 → 플레이북 끝 | 300.1초 |
| 1차 플레이북 전체 | 305.0초 |
| 1차 직후 DB 상태(pg_is_in_recovery) | down |
| 차단 중 마지막 startup 제목 | `` |
| 1차가 옮겨 둔 원래 데이터 디렉터리(남아 있음) | /var/lib/postgresql/16/main.before-restore-20261203-040837 |
| 1차가 지운 이전 복구본 | 없음 |
| 1차가 쓰기 가능했다면 그때 없던 응답받은 주문 / 기준점 표식 | None / None |

차단을 풀고 20초 뒤 DB: `down`

## 2차 복구(차단 해제 뒤 재시도)

| 항목 | 값 |
|---|---|
| 종료 코드 | 0 |
| 목표 | 최신 시점, 타임라인 지정 안 함(latest) |
| 사용한 백업 | base_0000000E0000000100000002 |
| 2차 시작 → 쓰기 가능 | 10.1초 |
| 1차 시작 → 최종 쓰기 가능 | 337.2초 |
| 단절로 늘어난 시간(1차 시작 → 2차 시작) | 327.1초 |
| 최종 손실(응답받았는데 없는 주문) / 기준점 표식 | 0건 / 1 |
| 최종 주문 수 | 8082 (기준점 8082) |
| 남은 차단 규칙 | 없음 |

근거: events.jsonl(호스트 시각), db-states.tsv(VM 1초 간격 상태), watcher.txt, restore-1.log, restore-2.log,
pglog-1-after-first.txt, loadgen.jsonl, present-2-after-second.txt. 한 번 실행한 값이다.
