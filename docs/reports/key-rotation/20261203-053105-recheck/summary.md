# 시나리오 C: 키 교체 뒤 복구 (20261203-053105, 고친 뒤 다시 보기)

1차 실행(`docs/reports/key-rotation/20261203-050413`)에서 드러난 문제(c5: V2 전체 백업 뒤에도 V2 키만으로는 복원되지 않음, 트러블슈팅 013)를 고친 뒤,
키는 바꾸지 않고 운영과 같은 구성(V2 키 + 옛 키 목록 /etc/wal-g/keyring)으로 격리 VM에 다시 복원했다. 각 경우 1회 실행.
아래 '키 교체' 절은 1차 실행의 교체 기록을 옮긴 것이다.

## 키 교체

- 옛 키 보관: `ansible/.secrets/walg_encryption_key.v1` (지문 e7257c06602e), 새 키 지문 f06055adccd7 (SHA-256 앞 12자. 키 값은 남기지 않는다)
- DB 서버 반영(site.yml --limit db): 56.2초. 반영 확인 때 새 키로 보관한 WAL 0000000F000000010000001F
- WAL 보관 실패 횟수(pg_stat_archiver.failed_count): 시작 0 → 끝 0

## 기준점(운영 DB, 주문 테이블을 잠그고 읽은 값)

| 기준점 | 시각(UTC) | 주문 수 | 최대 id |
|---|---|---|---|
| p1 | 2026-12-03T05:05:00.853383Z | 8312 | 8491 |
| p4 | 2026-12-03T05:31:07.882931Z | 9109 | 9288 |

## 복원 결과

| 경우 | 키 | 백업 | 목표 | 가설 | 결과 | 가설 맞음 | 내려받기 종료 코드 | 내려받기 초 | 복원 초 | 복원본 주문 수(기준) |
|---|---|---|---|---|---|---|---|---|---|---|
| r1-v2-keyring-latest | V2 + 옛 키 목록 | LATEST | latest(저장소의 마지막 WAL까지) | 옛 키 목록이 있으면 V1으로 암호화된 이력 파일도 읽혀 최신까지 복원된다 | 복원됨(기준과 일치) | 예 | 0 | 5.6 | 9.6 | 9109(9109) |
| r2-v2-keyring-v1-backup | V2 + 옛 키 목록 | base_0000000F0000000100000014 | 2026-12-03T05:05:00.853383Z | 옛 키 목록은 WAL에만 쓰인다. V1 전체 백업 내려받기는 V2 키로 실패한다(남은 한계) | 내려받기 실패 | 예 | 137 | 330.3 | 330.3 | -(8312) |

복원 초: 백업 내려받기 시작부터 쓰기 가능(또는 실패 확정)까지. 내려받기 종료 코드 124는 제한 시간(300초)에 끝난 것, 137은 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료(SIGKILL)한 것이다.

## 근거(경우별 WAL-G·PostgreSQL 출력에서 원인 줄)

- r1-v2-keyring-latest
  - `ERROR: 2026/12/03 14:32:06.414955 Archive '0000000F0000000100000030' does not exist.`
  - `2026-12-03 05:32:06.419 UTC [1673] LOG:  redo done at 1/2F000148 system usage: CPU: user: 0.00 s, system: 0.01 s, elapsed: 0.37 s`
  - `ERROR: 2026/12/03 14:32:06.606898 Archive '00000010.history' does not exist.`
  - `ERROR: 2026/12/03 14:32:06.701735 corrupted chunk`
  - `ti-wal-restore: 0000000F.history 를 보관된 옛 키로 내려받았다.`
  - `2026-12-03 05:32:06.775 UTC [1673] LOG:  archive recovery complete`
- r2-v2-keyring-v1-backup
  - `ERROR: 2026/12/03 14:32:15.781670 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:33:15.879327 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:35:15.922528 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`

## 부하(로드밸런서로 넣은 주문)

- 이번 실행은 부하를 넣지 않았다.

파일: `case-*.json`(경우별 결과), `case-*.log`(Ansible 기록, 레포에는 올리지 않음), `snap-*.json`, `backup-*.json`, `backups-*.json`(저장소의 백업 목록), `rotate.out`·`rotate.json`(교체 스크립트 출력), `events.jsonl`.
