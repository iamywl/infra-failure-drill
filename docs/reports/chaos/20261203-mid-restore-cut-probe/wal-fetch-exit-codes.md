# wal-g wal-fetch 종료 코드 확인(시나리오 B 사전 확인, 2026-12-03, ti-db-1, WAL-G v3.0.10)

복구 중 restore_command가 돌려주는 값에 따라 PostgreSQL의 행동이 갈린다. 그래서 wal-g가 상황별로 무엇을
돌려주는지 먼저 쟀다. 모두 ti-db-1에서 postgres 계정으로 직접 실행했다. 각 1회.

| 상황 | 명령 | 결과 |
|---|---|---|
| 저장소에 없는 WAL | `walg wal-fetch 0000000600000099000000FF /tmp/x.wal` | 즉시 종료 코드 **74**, `Archive '...' does not exist.` |
| 패킷 버림(DROP), 제한 150초 | `iptables -I OUTPUT -d 192.168.80.31 -p tcp --dport 8080 -j DROP` 뒤 `timeout 150 walg wal-fetch <있는 WAL>` | 스스로 끝나지 않음. `timeout` 종료 코드 124, 끝나기까지 300.5초(150초에 SIGTERM을 받고도 바로 끝나지 않았다) |
| 연결 거부(REJECT tcp-reset), 제한 280초 | 같은 방식, `-j REJECT --reject-with tcp-reset`, `timeout -k 5 280` | 스스로 끝나지 않음. 종료 코드 124, 280.7초 |
| 연결 거부, 제한 없음, 418초 뒤 SIGTERM | 같은 차단, `pkill -f "wal-g wal-fetch ..."` | 418초 동안 스스로 끝나지 않음. SIGTERM을 받자 **종료 코드 1**, `failed to head s3 object ... context canceled` |

읽는 법:
- PostgreSQL은 restore_command가 0이 아닌 값으로 끝나면 "그 파일은 없다"로 본다. 예외는 시그널로 죽었거나
  종료 코드가 125보다 큰 경우(셸 오류)로, 이때는 복구를 중단한다(PostgreSQL 16 문서, restore_command).
- wal-g는 저장소에 닿지 못하면 스스로 끝내지 않는다(관찰한 최장 418초). 그런데 SIGTERM을 받으면 시그널로 죽지 않고
  **종료 코드 1로 정상 종료**한다. `timeout`으로 감싸면 124가 된다. 둘 다 PostgreSQL에는 "그 WAL은 없다"로 보인다.
- 즉 멈춘 내려받기를 사람이 끊거나, restore_command에 제한 시간을 그냥 씌우면 최신 시점 복구가 거기서 끝나고 승격한다.
- 차단 중에는 같은 DB의 WAL 보관(wal-push)도 막혔다. 시험이 끝나고 규칙을 지운 뒤 밀린 WAL이 올라간 것을 `make smoke`로 확인했다.
