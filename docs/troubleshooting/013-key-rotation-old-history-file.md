# 013. 키 교체 뒤 새 전체 백업이 있어도 새 키만으로는 복원되지 않음(옛 키로 암호화된 타임라인 이력 파일)

- 날짜: 2026-12-03
- 단계: 추가 복구 시나리오 k 키 교체 뒤 복구(작업 C). 8단계 문서 그림 90, 보고서 4.10절 흐름 k
- 경우 이름: 이 기록의 k1~k6은 결과 파일의 c1~c6이다(`docs/reports/key-rotation/20261203-050413/case-c*.json`). 흐름 글자 c와 겹치지 않게 k로 부른다.
- 환경: PostgreSQL 16, WAL-G v3.0.10(libsodium 암호화), `chaos/key-rotation-restore.sh`, `scripts/rotate-walg-key.sh`

> 시각 표기: WAL-G 로그의 시각은 VM 기준 **KST**, PostgreSQL 로그와 결과 디렉터리 이름은 **UTC**다.

## 현상

운영 WAL-G 암호화 키를 V1에서 V2로 바꾸고(`scripts/rotate-walg-key.sh`) V2로 전체 백업(`base_0000000F000000010000002B`)을 받은 뒤, 격리 VM에서 **V2 키만으로** 최신 백업을 복원했다(경우 k5 = 결과 파일 c5). 백업 내려받기는 2.7초 만에 성공했지만 PostgreSQL이 WAL 재생을 시작하기도 전에 멈췄다.

```
ERROR: ... corrupted chunk
ti-wal-restore: 0000000F.history 를 내려받지 못했다(wal-g 종료 코드 1, ...). ... 복구를 중단한다.
FATAL:  could not restore file "0000000F.history" from archive: command not executable
```

근거: `docs/reports/key-rotation/20261203-050413/case-c5-v2-latest-after-full.json`(`pg_log_tail`). 1회 실행.

야간 복구 검증(`make restore-verify`)과 운영 시점 복구(`ansible/pitr-restore.yml`)도 같은 키(V2)와 같은 restore_command를 쓴다. 고치지 않았다면 **키를 바꾼 다음 날부터 복구 검증이 매일 실패하고, 실제 장애 때 운영 DB를 복구하지 못했을 것**이다.

## 확인한 것

- 운영 DB는 타임라인(TL) 15에 있다. 앞 시나리오(i·j)의 복구가 TL을 늘려 왔고, 그 이력 파일 `0000000F.history`는 교체 전에(V1 키로) 저장소에 올라갔다(`walg st ls wal_005/`, 12/3 04:14 UTC).
- PostgreSQL은 아카이브 복구를 시작할 때 백업의 타임라인 이력 파일(`0000000F.history`)을 restore_command로 먼저 받는다. 복구를 마치고 새 타임라인을 고를 때도 다시 받는다(r1 로그에서 두 번 받는 것을 확인했다).
- WAL-G는 키가 맞지 않는 파일을 "corrupted chunk"로 보고 **바로 종료 코드 1**로 끝난다(재시도 없음). 트러블슈팅 012의 래퍼(`ti-wal-restore`)는 74(파일 없음) 말고는 모두 126으로 바꿔 복구를 멈춘다. 그래서 반쪽 데이터로 올라오지는 않았고 "멈춤"으로 끝났다.
- 같은 실행의 k4(결과 파일 c4, V1 키, V1 전체 백업, 최신까지 재생)에서도 교체 뒤 첫 WAL `0000000F000000010000001C`에서 같은 방식(wal-g 1 → 래퍼 126)으로 멈췄다. **래퍼가 없었다면** PostgreSQL은 종료 코드 1을 "그 WAL은 없다"로 받아 교체 시점에서 조용히 승격했을 것이다(PostgreSQL 문서의 restore_command 규칙에서 추론, 래퍼 없이 실행해 보지는 않았다).
- 같은 이력 파일을 V2로 다시 올리는 방법도 검토했다. 그러면 교체 전 백업(V1)을 V1 키로 복원할 때 같은 파일에서 똑같이 막힌다. 저장소에는 두 키로 암호화된 파일이 섞여 있을 수밖에 없으므로, 한 키로 맞추는 방법으로는 풀리지 않는다.

## 원인

키를 바꿔도 저장소의 파일은 그대로다. 교체 전에 올라간 타임라인 이력 파일은 교체 뒤의 복원에도 쓰이는데, 복원하는 쪽은 키를 하나(`WALG_LIBSODIUM_KEY`)만 갖는다. "새 키로 전체 백업을 받으면 새 키만으로 복원된다"는 가정이 틀렸다. 전체 백업은 데이터 파일만 새로 쓰고, 타임라인 이력은 새로 쓰지 않는다.

## 해결

- **옛 키 목록을 두고, WAL을 읽지 못하면 옛 키로 다시 시도한다.**
  - `ansible/roles/walg/files/ti-wal-restore`: 지금 키로 wal-fetch가 1로 끝나면 `/etc/wal-g/keyring`의 키(한 줄에 하나)로 한 번씩 다시 받는다. 모두 실패하면 이전처럼 126으로 복구를 멈춘다. 키는 명령줄이 아니라 환경 변수로만 넘긴다. 저장소에 닿지 못한 경우(124, 137)는 옛 키로 다시 해 보지 않는다.
  - `ansible/roles/walg/tasks/main.yml`, `ansible/group_vars/all/main.yml`: `ansible/.secrets/walg_encryption_key.v*`를 모아 DB 서버의 `/etc/wal-g/keyring`(root:postgres 0640)으로 배포한다. `ansible/restore-verify.yml`도 격리 VM에 같은 파일을 둔다.
- 확인(1회): 고친 구성(V2 키 + 옛 키 목록)으로 최신 백업을 복원하자 `0000000F.history 를 보관된 옛 키로 내려받았다`가 두 번 찍히고 쓰기 가능이 됐다. 복원 9.6초, 주문 9109건과 요약값이 운영 기준점과 같았다(`docs/reports/key-rotation/20261203-053105-recheck/`, 경우 r1). 이어서 `make restore-verify`도 통과했다(복원 8.4초, `docs/reports/restore-verify/20261203-053807.md`).

## 배운 점

- 키 교체의 완료 조건은 "새 키로 백업이 된다"가 아니라 "**지금 운영 구성 그대로 복원이 된다**"다. 교체 절차 안에 복원 확인을 넣어야 한다.
- 저장소에는 옛 키로 쓴 파일이 보관 기간 동안 남는다. 백업뿐 아니라 WAL과 이력 파일도 그렇다. 옛 키는 "교체 전 백업을 위해" 보관하는 것이 아니라 **교체 뒤의 복원에도** 필요하다.
- 실패의 모양이 다르다. 백업 내려받기는 틀린 키를 15번 다시 시도하며 제한 시간까지 끈다(이번에 330초, 종료 코드 137). WAL 내려받기는 바로 1로 끝난다. 앞의 것은 시간을, 뒤의 것은 "없다"로 오인될 위험을 만든다. 어느 쪽도 "키가 틀렸다"고 말하지 않고 "corrupted chunk"라고만 한다.
- 남은 한계: 옛 키 목록은 WAL에만 쓰인다. 교체 전 전체 백업으로 시점 복구하려면 백업 내려받기에 옛 키를 직접 줘야 한다(r2: V2 키 + 옛 키 목록으로 V1 전체 백업을 내려받자 330.3초 뒤 종료 코드 137로 실패, 결과 요약은 `docs/reports/key-rotation/README.md`).
