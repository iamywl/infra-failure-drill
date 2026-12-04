# 018. 장애 전환 뒤 옛 주 서버가 되붙지 못함(되감은 지점의 WAL이 새 주 서버에 없음)

- 날짜: 2026-12-04
- 단계: 9단계 "주 서버 꺼짐" 실험(주 서버 VM 강제 전원 끄기, 비동기 복제), 실행 `20261204-043524-primary-crash`
- 환경: Patroni 3.2.2(`use_pg_rewind: true`, `use_slots: true`), PostgreSQL 16, WAL-G

## 현상

주 서버 ti-db-1을 `virsh destroy`로 끄자 36.3초 뒤 ti-db-2가 승격했다(타임라인 24 → 25). 60초 뒤 ti-db-1을 켰는데 10분 넘게 `starting`에서 멈췄다. 로그는 `requested WAL segment 0000001800000008000000BC has already been removed`를 되풀이했다.

## 확인한 것

- ti-db-1의 `pg_controldata`: 타임라인 25, 상태 `in archive recovery`. Patroni가 이미 pg_rewind를 한 상태였다.
- 요청한 세그먼트는 옛 타임라인(0x18 = 24)의 `...08000000BC`였다. 승격 지점(`00000019.history`: 24 → 25, `8/D700A270`)보다 한참 앞이다.
- 새 주 서버의 `ti_db_1` 슬롯은 `restart_lsn 8/D700A648`. 승격한 뒤에 만들어져서 그 앞의 WAL을 붙잡지 않았다.
- 대기 서버의 `postgresql.conf`에 `restore_command`가 없었다. 그 세그먼트는 WAL-G 저장소에는 있었다(ti-db-1이 주 서버일 때 올림).

## 원인

pg_rewind는 두 갈래가 갈라지기 전의 마지막 체크포인트로 되감는다. 되감은 서버는 그 체크포인트부터 옛 타임라인의 WAL을 다시 재생해야 한다. 그 WAL을 줄 수 있는 곳은 새 주 서버의 `pg_wal`이나 보관 저장소뿐이다. 새 주 서버는 대기 서버이던 동안 그 WAL을 이미 재활용했다(슬롯은 승격 뒤에 생겼다). 대기 서버에는 저장소에서 받는 길(`restore_command`)이 없었다.

## 해결

- Patroni 설정에 `postgresql.recovery_conf.restore_command`로 `ti-wal-restore "%f" "%p" 60 standby`를 넣었다.
- 래퍼에 `standby` 모드: 저장소에서 받지 못하면 1(없음)을 돌려준다. 시점 복구 때처럼 126(복구 중단)을 돌려주면 대기 서버의 PostgreSQL이 내려가 Patroni가 다시 띄우기를 되풀이한다.
- 복구 매개변수는 PostgreSQL을 다시 띄울 때 반영돼서 ti-db-1의 Patroni를 재시작했다. 저장소에서 `0000001800000008000000BC` 등을 받아 25초 만에 streaming이 됐다.
- 이 실행의 되붙기 시간은 사람이 개입한 값이라 측정에 쓰지 않는다. 손실(0건)과 쓰기 중단(36.3초)은 개입 전에 끝난 값이다.

## 남은 한계

- 저장소가 내려가 있을 때 장애 전환이 일어나면 같은 문제가 다시 생긴다. 그때는 `patronictl reinit`(전체 다시 복사)뿐이다.
- `wal_keep_size`(256MB)나 슬롯 유지(Patroni의 permanent slots)로 새 주 서버가 WAL을 더 오래 갖게 하는 방법은 시험하지 않았다.

## 배운 점

- 장애 전환의 끝은 승격이 아니라 "옛 주 서버가 다시 대기 서버가 될 때"다. 그 전까지는 다음 장애를 막을 대기 서버가 없다.
- 대기 서버에도 보관 저장소가 필요하다. 백업 저장소는 복구만이 아니라 복제의 빈틈도 메운다.
