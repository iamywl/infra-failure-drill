# 016. 운영 DB를 Patroni로 넘겨받을 때 만난 다섯 가지

- 날짜: 2026-12-04
- 단계: 9단계 복제와 자동 전환(ti-db-1 넘겨받기, ti-db-2 대기 서버 추가)
- 환경: PostgreSQL 16(데비안 배치), Patroni 3.2.2, etcd 3.4.30, WAL-G v3.0.10

## 현상

`ansible-playbook site.yml -l db,...`를 네 번 돌려서야 db-1이 주 서버, db-2가 대기 서버(streaming)가 됐다. 실패한 자리가 매번 달랐다. 실행 기록은 이 서버의 `docs/reports/replication/*-patroni-adopt.log`에 있다(.log는 레포에 올리지 않는다).

## 확인한 것과 원인

| # | 현상 | 원인 |
|---|---|---|
| 1 | `createcluster.d` 디렉터리가 없다는 오류 | Ubuntu 24.04의 `postgresql-common`은 `createcluster.conf` 한 파일만 읽는다(`pg_conftool ... show create_main_cluster`) |
| 2 | db-1에서 `Could not get lock /var/lib/dpkg/lock-frontend` | 자동 보안 업데이트(unattended-upgr)가 잠금을 쥐고 있었다. apt 작업의 기본 대기는 60초다 |
| 3 | db-2의 Patroni가 `'/var/lib/postgresql' ... the directory is not writable`로 시작하지 못함 | 새 데이터 디스크의 최상위가 root 소유였다. 그곳이 postgres 계정의 홈이라 Patroni가 `.pgpass`를 만든다. db-1은 예전 설치 순서 덕에 우연히 맞았다 |
| 4 | db-2가 처음 10초 동안 `replication slot "ti_db_2" does not exist` | 리더가 새 구성원의 슬롯을 다음 주기(loop_wait 10초)에 만든다. 그 뒤 스스로 풀렸다 |
| 5 | 넘겨받은 뒤 타임라인이 15 → 16 | Patroni는 기존 데이터를 대기 서버로 먼저 띄운 뒤 임대를 잡고 승격한다(`starting as a secondary` → `promoted self to leader`). 승격이라 타임라인이 오른다 |

실행 전에 코드를 읽다가 하나를 더 찾았다. WAL-G 저장 위치가 `pg-backups/<호스트 이름>`이라, 전환 뒤 새 주 서버의 WAL이 다른 곳에 쌓여 백업 이력이 둘로 갈라질 뻔했다.

## 해결

1. `postgresql-common`을 먼저 설치하고 `createcluster.conf`에 `create_main_cluster = false`를 넣은 뒤 PostgreSQL을 설치한다.
2. Patroni 설치에 `lock_timeout: 600`을 줬다.
3. 디스크 작업 끝에 마운트 지점의 소유자를 postgres로 맞췄다.
4. 그대로 두었다. `make smoke`의 복제 점검은 streaming과 뒤처짐을 본다.
5. 그대로 두었다. 넘겨받기 직전에 전체 백업을 받았고, 넘겨받은 뒤 `make restore-verify`가 타임라인 16에서 통과했다(복원 시작부터 쓰기 가능까지 8.0초, `docs/reports/restore-verify/20261204-023337.md`).
- 저장 위치: `walg_cluster_prefix: ti-db-1`로 고정했다. 이름은 옛것이지만 객체를 옮기지 않으려고 유지했다.

두 번째 전체 실행에서 7대 모두 changed=0, `make smoke` 전부 통과였다.

## 남은 한계

- 넘겨받는 동안 서비스가 몇 초 멈췄는지 재지 않았다. 부하 없이 했다.
- 데이터 체크섬이 꺼진 클러스터라 pg_rewind에 `wal_log_hints`를 켰다. 체크섬을 켜려면 클러스터를 멈추고 변환해야 한다(하지 않음).

## 배운 점

- 단일 서버에서 당연하던 것(호스트 이름별 백업 위치, 데비안 유닛, 패키지가 만드는 기본 클러스터)이 이중화에서는 모두 사고의 씨앗이다.
- 빈 노드가 먼저 뜨면 새 클러스터를 만들어 리더가 될 수 있다. "리더가 생긴 뒤에만 시작"을 순서로 강제했다.
