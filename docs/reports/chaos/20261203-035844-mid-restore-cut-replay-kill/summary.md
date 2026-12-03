# 시나리오 B: 복원 도중 S3 단절 (replay) — 20261203-035844

- restore_command: `restore_command = '/usr/local/bin/ti-wal-restore "%f" "%p" {{ walg_wal_fetch_timeout }}'`
- 시작 타임라인 12, 기준점 주문 7882건(최대 id 7985), 부하가 응답받은 주문 450건
- 감시 루프 기록: `cut 1796270430.459214029 postgres:_16/main:_startup_waiting_for_0000000C00000000000000F2 kill 1796270450.606706872 0000000C00000000000000F6`

## 1차 복구(도중 차단)

| 항목 | 값 |
|---|---|
| 플레이북 종료 코드 | 2 |
| 차단 뒤 DB | 쓰기 가능이 되지 않았다(안전) |
| 멈춘 wal-fetch에 보낸 SIGTERM | 1번 0000000C00000000000000F6 (첫 번째는 차단 20.1초 뒤) |
| 첫 SIGTERM → 쓰기 가능 / PostgreSQL 사라짐 | None초 / 0.2초 |
| 차단 → 쓰기 가능 | None초 |
| 차단 → PostgreSQL 프로세스 사라짐 | 20.3초 |
| 차단 → 플레이북 끝 | 21.9초 |
| 1차 플레이북 전체 | 31.7초 |
| 1차 직후 DB 상태(pg_is_in_recovery) | down |
| 차단 중 마지막 startup 제목 | `postgres: 16/main: startup waiting for 0000000C00000000000000F6` |
| 1차가 옮겨 둔 원래 데이터 디렉터리(남아 있음) | /var/lib/postgresql/16/main.before-restore-20261203-040021 |
| 1차가 지운 이전 복구본 | 없음 |
| 1차가 쓰기 가능했다면 그때 없던 응답받은 주문 / 기준점 표식 | None / None |

차단을 풀고 20초 뒤 DB: `down`

## 2차 복구(차단 해제 뒤 재시도)

| 항목 | 값 |
|---|---|
| 종료 코드 | 0 |
| 목표 | 최신 시점, 타임라인 지정 안 함(latest) |
| 사용한 백업 | base_0000000C00000000000000F0 |
| 2차 시작 → 쓰기 가능 | 10.6초 |
| 1차 시작 → 최종 쓰기 가능 | 64.1초 |
| 단절로 늘어난 시간(1차 시작 → 2차 시작) | 53.5초 |
| 최종 손실(응답받았는데 없는 주문) / 기준점 표식 | 0건 / 1 |
| 최종 주문 수 | 7882 (기준점 7882) |
| 남은 차단 규칙 | 없음 |

근거: events.jsonl(호스트 시각), db-states.tsv(VM 1초 간격 상태), watcher.txt, restore-1.log, restore-2.log,
pglog-1-after-first.txt, loadgen.jsonl, present-2-after-second.txt. 한 번 실행한 값이다.
