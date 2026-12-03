# 시나리오 C: 키 교체 뒤 복구 (20261203-050413)

운영 WAL-G 암호화 키를 V1에서 V2로 바꾼 뒤(되돌리지 않음), 격리 VM에서 키·백업·목표 시점을 바꿔 가며 복원했다.
1차(c1~c4)는 교체 직후 전체 백업 없이 변경분 백업만 받은 상태, 2차(c5~c6)는 V2 전체 백업을 받은 뒤다. 각 경우 1회 실행.

## 키 교체

- 옛 키 보관: `ansible/.secrets/walg_encryption_key.v1` (지문 e7257c06602e), 새 키 지문 f06055adccd7 (SHA-256 앞 12자. 키 값은 남기지 않는다)
- DB 서버 반영(site.yml --limit db): 56.2초. 반영 확인 때 새 키로 보관한 WAL 0000000F000000010000001F
- 백업 delta-v2: 종료 코드 0, base_0000000F0000000100000023_D_0000000F0000000100000014, 4초
- 백업 full-v1: 종료 코드 0, base_0000000F0000000100000014, 4초
- 백업 full-v2: 종료 코드 0, base_0000000F000000010000002B, 4초
- WAL 보관 실패 횟수(pg_stat_archiver.failed_count): 시작 0 → 끝 0

## 기준점(운영 DB, 주문 테이블을 잠그고 읽은 값)

| 기준점 | 시각(UTC) | 주문 수 | 최대 id |
|---|---|---|---|
| p1 | 2026-12-03T05:05:00.853383Z | 8312 | 8491 |
| p2 | 2026-12-03T05:07:00.070389Z | 8906 | 9085 |
| p3 | 2026-12-03T05:20:09.678972Z | 9109 | 9288 |

## 복원 결과

| 경우 | 키 | 백업 | 목표 | 가설 | 결과 | 가설 맞음 | 내려받기 종료 코드 | 내려받기 초 | 복원 초 | 복원본 주문 수(기준) |
|---|---|---|---|---|---|---|---|---|---|---|
| c1-v1-before-rotation | V1 | base_0000000F0000000100000014 | 2026-12-03T05:05:00.853383Z | 교체 전 시점은 V1 키만으로 복원된다 | 복원됨(기준과 일치) | 예 | 0 | 4.8 | 8.7 | 8312(8312) |
| c2-v2-latest | V2 | LATEST | latest(저장소의 마지막 WAL까지) | V1 전체 백업 위의 V2 변경분은 V2 키로 복원되지 않는다 | 내려받기 실패 | 예 | 137 | 330.2 | 330.3 | -(8906) |
| c3-v1-latest | V1 | LATEST | latest(저장소의 마지막 WAL까지) | 같은 변경분은 V1 키로도 복원되지 않는다 | 내려받기 실패 | 예 | 137 | 330.3 | 330.3 | -(8906) |
| c4-v1-full-to-latest | V1 | base_0000000F0000000100000014 | latest(저장소의 마지막 WAL까지) | V1 키로 최신까지 재생하면 교체 뒤 WAL(V2)에서 복구가 중단된다(조용한 성공이 아님) | WAL 재생 중단 | 예 | 0 | 3.4 | 5.9 | -(8906) |
| c5-v2-latest-after-full | V2 | LATEST | latest(저장소의 마지막 WAL까지) | V2 전체 백업 뒤에는 V2 키만으로 최신까지 복원된다 | WAL 재생 중단 | 아니오 | 0 | 2.7 | 4.1 | -(9109) |
| c6-wrong-key | WRONG | LATEST | latest(저장소의 마지막 WAL까지) | 틀린 키는 제한 시간(walg_fetch_timeout) 안에 실패로 끝난다 | 내려받기 실패 | 예 | 137 | 330.3 | 330.3 | -(9109) |

복원 초: 백업 내려받기 시작부터 쓰기 가능(또는 실패 확정)까지. 내려받기 종료 코드 124는 제한 시간(300초)에 끝난 것, 137은 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료(SIGKILL)한 것이다.

## 근거(경우별 WAL-G·PostgreSQL 출력에서 원인 줄)

- c1-v1-before-rotation
  - `ERROR: 2026/12/03 14:07:59.016705 Archive '00000010.history' does not exist.`
  - `2026-12-03 05:07:59.471 UTC [1637] LOG:  recovery stopping before commit of transaction 9079, time 2026-12-03 05:05:00.92088+00`
  - `2026-12-03 05:07:59.471 UTC [1637] LOG:  redo done at 1/17001B80 system usage: CPU: user: 0.00 s, system: 0.00 s, elapsed: 0.28 s`
  - `ERROR: 2026/12/03 14:07:59.609213 Archive '00000010.history' does not exist.`
  - `2026-12-03 05:07:59.729 UTC [1637] LOG:  archive recovery complete`
- c2-v2-latest
  - `ERROR: 2026/12/03 14:08:08.608354 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:09:08.645439 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:11:08.663520 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
- c3-v1-latest
  - `ERROR: 2026/12/03 14:13:49.008385 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:14:49.029595 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:16:49.040083 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
- c4-v1-full-to-latest
  - `ERROR: 2026/12/03 14:19:25.489884 Archive '00000010.history' does not exist.`
  - `ERROR: 2026/12/03 14:19:26.277690 corrupted chunk`
  - `ti-wal-restore: 0000000F000000010000001C 를 내려받지 못했다(wal-g 종료 코드 1, 124는 60초 초과). 저장소에 없는 것인지 닿지 못한 것인지 알 수 없어 복구를 중단한다.`
  - `2026-12-03 05:19:26.282 UTC [2604] FATAL:  could not restore file "0000000F000000010000001C" from archive: command not executable`
- c5-v2-latest-after-full
  - `ERROR: 2026/12/03 14:20:19.270339 Archive '00000010.history' does not exist.`
  - `ERROR: 2026/12/03 14:20:19.342183 corrupted chunk`
  - `ti-wal-restore: 0000000F.history 를 내려받지 못했다(wal-g 종료 코드 1, 124는 60초 초과). 저장소에 없는 것인지 닿지 못한 것인지 알 수 없어 복구를 중단한다.`
  - `2026-12-03 05:20:19.344 UTC [3086] FATAL:  could not restore file "0000000F.history" from archive: command not executable`
- c6-wrong-key
  - `ERROR: 2026/12/03 14:20:26.214925 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:21:26.231549 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`
  - `ERROR: 2026/12/03 14:23:26.263775 Extraction error in part_001.tar.lz4: extractOne: tar extract failed: corrupted chunk`

## 부하(로드밸런서로 넣은 주문)

- 구간 a: 보냄 822, 성공 822, 실패 0
- 구간 b: 보냄 203, 성공 203, 실패 0

파일: `case-*.json`(경우별 결과), `case-*.log`(Ansible 기록, 레포에는 올리지 않음), `snap-*.json`, `backup-*.json`, `backups-*.json`(저장소의 백업 목록), `rotate.out`·`rotate.json`(교체 스크립트 출력), `events.jsonl`.
