# 사용 설명서: 직접 돌려 보고 고장 내 보기

> 각 실험을 **왜** 했고 무엇과 맞바꿨는지는 [docs/decisions/09-replication.md](docs/decisions/09-replication.md)에 있다.

이 문서는 이 환경을 손으로 따라 하며 재현하는 순서다. 결과의 해설은 [docs/paper.md](docs/paper.md)와 [단계 문서](docs/stages/README.md)에 있고, 여기에는 **무엇을 치면, 얼마나 걸리고, 무엇이 보이면 정상인지**만 적는다.

처음이면 아래 순서(처음 한 시간 코스)대로 1부터 8까지 따라 한다. 상자마다 절 번호가 있다.

![처음 한 시간 코스](deliverables/figures/r5c-usage-route.png)

*처음 한 시간 코스. 검은 원은 하는 차례다. ⚠ 상자는 운영 DB를 실제로 멈춘다. 5와 6은 같은 장애(주 서버 고립)를 복제 방식만 바꿔 두 번 내는 것으로, 12/4에는 응답받은 주문의 손실이 83건에서 0건으로 바뀌었다. 시간은 재지 않은 어림값이다.*

- 모든 명령은 서버(192.168.0.12)의 `/home/ywlee/infra-failure-drill`에서 친다. 예외는 Grafana를 브라우저로 볼 때의 `ssh -L` 한 줄뿐이다([1절](#1-준비)).
- ⚠ 표시는 운영 DB나 서비스를 **실제로 멈추거나 데이터를 지우는** 명령이다. 돌리기 전에 [8. 되돌리기](#8-되돌리기)를 한 번 읽는다.
- **문법 한 줄.** `A=값 명령` = 그 명령 한 번에만 설정을 건넨다. 예: `SYNC=async chaos/failover-drill.sh partition`은 이번 실행만 비동기로 돌리고, 끝나면 스크립트가 운영값으로 되돌린다. 셸에 남지 않는다.
- 시간 열은 재지 않은 어림값이다. 측정값은 단계 문서에 있다.
- 2026-12-04 기준이다. DB는 두 대(Patroni, **동기 복제 + 강등 허용**, TTL 30)이고, 주문 데이터는 약 5GB(2,600만 행)다.

## 목차

1. [준비](#1-준비)
2. [5분 점검: 지금 정상인가](#2-5분-점검-지금-정상인가)
3. [기본 점검 도구](#3-기본-점검-도구)
4. [복제와 자동 전환(9단계)](#4-복제와-자동-전환9단계)
5. [백업과 복구](#5-백업과-복구)
6. [관측 · 알림 · 드리프트 · 패치](#6-관측--알림--드리프트--패치)
7. [일부러 고장 내 보기](#7-일부러-고장-내-보기)
8. [되돌리기](#8-되돌리기)
9. [처음부터 다시 만들기](#9-처음부터-다시-만들기)
10. [어디에 무엇이 있나](#10-어디에-무엇이-있나)

---

## 1. 준비

```bash
cd /home/ywlee/infra-failure-drill
id | grep -q libvirt && echo "libvirt 그룹 있음" || echo "없음 → Terraform·virsh 명령은 sg libvirt -c '...'로"
```

| 접속할 곳 | 방법 |
|---|---|
| VM | `ssh -i ~/.ssh/ti_ed25519 ops@<IP>` (서버에서. 주소는 아래 표) |
| 서비스(주문 API) | `curl http://192.168.80.51/healthz` (서버에서) |
| Grafana(대시보드) | 계정 `admin`, 비밀번호는 `ansible/.secrets/grafana_admin_password`. 서비스 대역(192.168.80.0/24) 안에만 있어 아래 그림처럼 본다 |

| VM | IP | 역할 |
|---|---|---|
| ti-lb-1 | 192.168.80.51 | HAProxy(:80 웹, :5432 DB 주 서버로) |
| ti-web-1, ti-web-2 | .11, .12 | Nginx + 주문 앱 |
| ti-db-1, ti-db-2 | .21, .22 | PostgreSQL 16 + Patroni + etcd. 어느 쪽이 주 서버인지는 바뀐다 |
| ti-backup-1 | .31 | Ceph(S3 저장소) |
| ti-obs-1 | .41 | 지표 · 로그 · 알림 · Grafana, etcd |

**Grafana를 브라우저로 보기.** `ssh -L`은 서버에서 치는 것이 아니라 **브라우저가 있는 기계에서 서버로** 거는 명령이다.

![Grafana를 보는 길](deliverables/figures/r5c-grafana-tunnel.png)

*Grafana를 보는 길. 브라우저가 있는 기계가 서버로 SSH 연결을 걸고(회색 꺾쇠), 브라우저의 `localhost:3000` 요청은 그 통로를 지나 서버에서 ti-obs-1:3000으로 간다.*

```bash
# 브라우저가 있는 기계에서 (창을 열어 둔다)
ssh -L 3000:192.168.80.41:3000 ywlee@192.168.0.12
# 그다음 브라우저에서 http://localhost:3000

# 서버 안에서 살아 있는지만 볼 때 (브라우저 없이)
curl -s http://192.168.80.41:3000/api/health     # "database": "ok"가 보이면 정상
```

---

## 2. 5분 점검: 지금 정상인가

```bash
make status        # VM이 모두 running인가
make smoke         # 마지막 줄이 "결과: 전부 통과"면 정상 (약 1분)
make alerts        # 최근 알림 30건(받은 시각과 함께)
```

DB 클러스터 상태(아무것도 바꾸지 않는 조회다):

```bash
ssh -i ~/.ssh/ti_ed25519 ops@192.168.80.21 'sudo -u postgres patronictl -c /etc/patroni/config.yml list'
# .21이 꺼져 있으면(실험 중 등) 주소만 .22로 바꿔 친다. 두 DB 어디서 쳐도 같은 표가 나온다.
```

정상 출력(2026-12-04 서버에서 받은 실제 출력, 오른쪽 `←` 꼬리표는 덧붙인 것):

```text
+ Cluster: ti-pg (7714495822472803309) --+-----------+----+-----------+
| Member  | Host          | Role         | State     | TL | Lag in MB |
+---------+---------------+--------------+-----------+----+-----------+
| ti-db-1 | 192.168.80.21 | Leader       | running   | 32 |           |   ← Leader = 주 서버(지금 열쇠를 쥔 쪽)
| ti-db-2 | 192.168.80.22 | Sync Standby | streaming | 32 |         0 |   ← Sync Standby = 동기 사본, streaming = 복제 중
+---------+---------------+--------------+-----------+----+-----------+       Lag in MB 0 = 밀린 WAL 없음
```

- 정상은 한 줄이 `Leader` `running`, 다른 줄이 `Sync Standby` `streaming`이고 `Lag in MB`가 0이다.
- 어느 쪽이 Leader인지는 실험마다 바뀐다. 둘 중 하나면 된다.
- `TL`(타임라인) = 승격·복구마다 +1, 실행마다 다름. 위의 32는 12/4의 값이고 실험을 할수록 커진다. 두 줄의 TL이 같으면 된다.
- `Sync Standby` 대신 `Replica`가 보이면 비동기로 내려간 상태다(실험 직후 잠깐은 정상, 계속 그러면 [8절](#8-되돌리기)).

스크립트에서 지금의 주 서버 주소가 필요하면:

```bash
. scripts/lib/pg-primary.sh; pg_primary_ip
```

---

## 3. 기본 점검 도구

| 명령 | 시간(어림) | 정상이면 | 결과 |
|---|---|---|---|
| `make check` | 약 6분 | 두 번째 적용에서 VM마다 `changed=0` | 화면 |
| `make drift` | 약 3분 | "어긋남 없음", 종료 코드 0 | `docs/reports/drift/` |
| `make lint` | 약 1분 | 종료 코드 0 | 화면 |

백업 복원 검증(`make restore-verify`)은 [5절](#5-백업과-복구)에 있다.

---

## 4. 복제와 자동 전환(9단계)

먼저 구성과 낱말을 본다. 그림의 차례는 캡션에 있다.

![9단계 클러스터](deliverables/figures/s9-cluster.png)

*9단계 클러스터. 검은 원은 차례다. 1 웹 서버의 쓰기가 DB 입구(HAProxy :5432)로 온다. 2 DB 입구는 1초마다 두 DB의 `/primary`를 물어(주 서버 200, 대기 서버 503) 3 주 서버로만 보낸다. 4 주 서버의 Patroni는 etcd(열쇠 장부를 든 관리인 3명)에 "주 서버 열쇠"를 10초마다 연장한다. 5 대기 서버는 복제로 사본을 받는다. 6 주 서버는 WAL을 백업 저장소에도 올리고 7 대기 서버는 복제로 못 받은 WAL을 거기서 받는다. 주황 테두리는 한계(etcd·Patroni REST 인증 없음)다.*

> **낱말 상자** (보고서 부록 D와 같은 비유)
>
> - **임대(열쇠)**: 주 서버가 쥔 "주 서버 열쇠". 10초마다 연장한다.
> - **TTL**: 열쇠의 유효 시간 30초. 그동안 연장이 없으면 대기 서버가 열쇠를 가져간다.
> - **etcd**: 열쇠 장부를 든 관리인 3명(db-1, db-2, obs-1). 2명이 같다고 해야 장부가 바뀐다(과반수). 그래서 한 대가 죽어도 남은 2명이 결정한다.
> - **승격**: 대기 서버가 열쇠를 가져가 쓰기를 받는 주 서버가 되는 것.
> - **동기 / 비동기**: 동기 = 사본(대기 서버)까지 적은 뒤 영수증(응답)을 준다. 비동기 = 영수증부터 준다(사본은 뒤따라감).
> - **강등 허용 / 엄격**: 동기일 때 대기 서버만 사라지면, 강등 허용은 장부에 적고 비동기로 바꾼다(강등). 엄격은 강등하지 않고 쓰기를 멈춘다.
> - **고립**: 주 서버는 살아 있는데 대기 서버·etcd와만 연결이 끊긴 상태. DB 입구 쪽 길은 열려 있어 주문을 계속 받는다.
> - **되붙기**: 장애가 풀린 옛 주 서버(또는 꺼졌던 대기 서버)가 새 주 서버의 대기 서버로 다시 붙는 것. 필요하면 pg_rewind로 갈라진 부분을 되감는다.
> - **switchover(계획된 전환)**: 사람이 명령으로 주 서버를 옮기는 것. 장애가 아니라서 손실 0이어야 한다.

실험마다 끊는 곳은 다음과 같다. 표의 모드 이름이 그림의 회색 이름이다.

![실험마다 끊는 곳](deliverables/figures/r6c-drill-cuts.png)

*실험마다 끊는 곳(`chaos/failover-drill.sh` 125~141행). (b)(c)는 VM 전원을 끈다. (d) 고립은 주 서버의 방화벽으로 대기 서버와 etcd만 막고 DB 입구 쪽은 열어 둔다(131~135행). 주 서버 안의 etcd 1명은 남지만 3명 중 1명이라 과반수가 아니다. (e)는 Patroni 프로세스만 멈추고 PostgreSQL은 둔다. (f)는 끊지 않고 주 서버의 패킷을 40% 버린다.*

모든 실험은 초당 20건의 주문을 요청 나눔(HAProxy :80)으로 넣으면서 장애를 내고, 끝나면 장애를 풀고 **운영값(동기 + 강등 허용, TTL 30)으로 되돌린다**. 한 번에 하나만 돌린다(겹치면 측정이 흐트러진다).

`SYNC` 값과 정책(근거 `chaos/failover-drill.sh` 11·27행):

| `SYNC=` | 정책 | 비고 |
|---|---|---|
| `async` | 비동기 | |
| `sync` | 동기 + 강등 허용 | **운영값.** `SYNC`를 안 주면 이 값이다 |
| `strict` | 동기 + 엄격(강등 없음) | 대기 서버가 없으면 쓰기가 멈춘다 |

`TTL=`을 안 주면 30이다. `TTL=10`이면 연장 간격도 3초로 줄인다(같은 파일 12행).

| 명령 | 시간(어림) | 무엇을 보나 | 12/4에 잰 값(각 1회) |
|---|---|---|---|
| `chaos/replication-drill.sh switchover` | 약 2분 | 계획된 전환. 손실 0이어야 한다 | 손실 0, 쓰기 중단 2.7 · 2.9 · 4.7초(3회) |
| ⚠ `SYNC=sync chaos/failover-drill.sh primary-crash` | 약 4분 | 주 서버 꺼짐 → 대기 서버 승격 → 다시 켜서 되붙는가 | 손실 0, 쓰기 중단 36.2초, 되붙기 25초 |
| ⚠ `SYNC=async TTL=10 chaos/failover-drill.sh primary-crash` | 약 4분 | TTL을 줄이면 빨라지는가 | 쓰기 중단 24.2초(TTL 30은 34.3초) |
| ⚠ `SYNC=sync chaos/failover-drill.sh replica-crash` | 약 4분 | 대기 서버 꺼짐에도 쓰기가 멈추는가(동기의 대가) | 쓰기 중단 43.5초 |
| ⚠ `SYNC=strict chaos/failover-drill.sh replica-crash` | 약 4분 | 엄격은 대기 서버가 돌아올 때까지 멈추는가 | 쓰기 중단 88.0초 |
| ⚠ `SYNC=async chaos/failover-drill.sh partition` | 약 4분 | 비동기는 주 서버 고립 때 응답한 주문을 잃는가 | **손실 83건**, 쓰기 중단 16.4초 |
| ⚠ `SYNC=sync chaos/failover-drill.sh partition` | 약 4분 | 동기로는 잃지 않는가 | **손실 0**, 쓰기 중단 34.8초 |
| ⚠ `chaos/failover-drill.sh patroni-freeze` | 아래 주의 | Patroni 멈춤 때 DB 두 대가 쓰기 가능해지는가(split-brain), 알림 `PostgresMultiplePrimaries`가 오는가 | 손실 0(DB 입구가 +3.2초에 옛 주 서버를 뺀 덕), 알림 약 78초 뒤(받은 시각 기준, 12/4는 비동기로 돌림) |
| ⚠ `TTL=10 LOSS=40 chaos/failover-drill.sh flaky` | 약 4분 | 패킷 손실 40%에서 전환이 일어나는가(`TTL=30`과 비교) | TTL 10은 전환(쓰기 중단 68.7초, 승격은 손실을 푼 뒤 +63.3초), TTL 30은 전환 없음(64.5초). 12/4는 비동기로 돌림 |
| `MODES="async sync" DELAYS="0 20" chaos/write-cost.sh` | 약 3분 | 거리(왕복 지연)에 따른 동기 복제의 커밋 비용 | 왕복 40ms에서 동기 커밋 42ms(같은 건물 0.3ms에서는 2.4ms) |
| ⚠ `chaos/replication-batch.sh` | 약 35분 | 위 장애 실험을 9회 차례로(동기 고립은 들어 있지 않아 따로 돌린다) | 9단계 문서 부록 |

- **`DELAYS`.** `DELAYS="0 20"` = DB VM마다 **송신** 지연 0ms·20ms. 두 VM이 서로 보내므로 왕복은 2배(재 보니 0.3ms, 40ms)다(`chaos/write-cost.sh` 9행).
- **patroni-freeze 주의.** 12/4 실행은 장애가 60초가 아니라 **약 16분**(장애 뒤 972초에 풀림) 이어졌다. `pkill`이 자기 명령줄까지 맞아 스스로 멈춘 도구 버그다(보고서 표 63). 스크립트는 고쳤지만 고친 뒤 다시 돌려 보지 않았다. 4분 안에 안 끝나면 [8절](#8-되돌리기)의 "실험이 중간에 끊겼다"를 따른다.

**읽는 법.** `손실` = 응답받았는데(201) 실험 뒤 DB에 없는 주문. `쓰기 중단` = 첫 실패 → 다시 성공까지의 시간. 장애 도중 실패한 요청은 손실이 아니다(사용자는 실패를 봤다).

**실험 끝에 볼 곳.** 화면 끝에 손실과 쓰기 중단이 나오고, 결과는 `docs/reports/replication/<실행 ID>-<모드>/`에 남는다. `report.md`가 요약이고, `result.json`에서는 네 값을 본다. 예: 동기 고립(`20261204-060535-partition/result.json`):

```text
"lost": 0,                        ← 손실(응답받았는데 없는 주문)
"write_outage_seconds": 34.75,    ← 쓰기 중단 = 다시 성공 − 첫 실패 (문서에는 34.8초로 적는다)
"first_failure_offset": -0.016,   ← 장애를 낸 시각 기준 첫 실패(초). 동기는 곧바로 멈췄다
"recovered_offset": 34.734,       ← 장애를 낸 시각 기준 다시 성공(초). 새 주 서버로 넘어간 뒤
```

비동기 고립(`20261204-052428-partition`)에서는 `first_failure_offset`이 17.599다. 고립된 주 서버가 17.6초 동안 계속 응답했다는 뜻이고(그동안 응답받은 주문 352건), 그중 마지막 약 4초(+13.5~+17.6초)에 응답받은 83건이 새 주 서버에 없었다. 쓰기 중단 16.4초는 그 뒤 첫 실패(+17.6초) → 다시 성공(+34.0초)이다.

데이터 크기 실험(디스크를 많이 쓴다. 호스트 디스크 85%를 넘기지 않는다):

```bash
df -h /                       # 먼저 여유 확인
scripts/seed-orders.sh 6      # ⚠ orders를 6GB까지 합성 주문으로 채운다(1GB당 약 2분, WAL이 많이 생긴다)
chaos/size-point.sh 6gb       # 백업·복원 검증·재복제·전환·디스크를 잰다(약 10분) → docs/reports/replication/size-curve/6gb.json
```

---

## 5. 백업과 복구

| 명령 | 시간(어림) | 무엇을 보나 |
|---|---|---|
| `make restore-verify` | 약 3~5분(5GB) | 최신 백업을 격리 VM에 복원해 6개 항목을 검사. 모두 "통과"면 정상. 결과 `docs/reports/restore-verify/` |
| `INJECT_FAULT=tamper_row backup/restore-verify.sh` | 약 3~5분 | **실패**가 정상(검증기가 훼손을 잡는가). "내용 일치", "행 무결성" 실패 |
| ⚠ `chaos/run-scenario.sh accidental-delete` | 약 5분 | **주문을 전부 지운다** → 대기 서버에도 번지는가(`replica-after-delete.txt`) → 삭제 직전 시점으로 복구. 12/4: 삭제 전 응답분 손실 0/153, 삭제 뒤 응답 389건은 설계상 함께 사라짐, RTO 110.5초, 서비스 중단 32.6초 |
| ⚠ `cd ansible && ansible-playbook pitr-restore.yml` | 약 2분(5GB) | 최신 시점 복구(클러스터 전체를 멈춘다). 결과를 남기려면 `-e result_file=$PWD/../x.json` |
| `chaos/osd-failure.sh` | 약 3분 | Ceph 디스크 하나가 죽어도 백업이 계속되는가 |
| ⚠ `chaos/backup-failure.sh` | 약 10분 | 저장소에 닿지 못하면 백업이 실패로 기록되는가(멈춰 있지 않은가) |

`make restore-verify`는 운영 DB를 멈추지 않는다. 격리 VM을 만들어 최신 백업을 복원하고, 검사한 뒤 VM을 지운다. 매일 04:30 KST에 스스로도 돈다.

백업 수동 실행과 목록(주 서버에서):

```bash
P=$(. scripts/lib/pg-primary.sh; pg_primary_ip)
ssh -i ~/.ssh/ti_ed25519 ops@$P 'sudo systemctl start ti-pg-backup@full; sudo -u postgres walg backup-list'
```

백업 정책: 일요일 02:00 전체, 월~토 02:00 변경분, 전체 2개 보관, zstd 압축(`ansible/group_vars/all/main.yml`의 `walg_retain_full`, `walg_full_schedule`, `walg_delta_schedule`). 12/4에 바꿨고, 이전 정책은 매일 전체 7개였다(근거: [9단계 문서 부록 "결정과 근거"](docs/stages/09-replication-failover.md#결정과-근거)).

12/3의 추가 시나리오(9단계 전 DB 한 대 구성에서 잰 것). 주 서버를 찾게 고쳤지만 **9단계 뒤 다시 돌려 보지 않았다**:

| 명령 | 비고 |
|---|---|
| ⚠ `chaos/timeline-branch-drill.sh` | 잘못된 시점으로 복구한 뒤 되돌아가기 |
| ⚠ `chaos/mid-restore-cut.sh replay` | 복원 도중 저장소를 끊으면 반쪽으로 올라오지 않는가 |
| ⚠ `chaos/etc-config-restore.sh lb` | 설정 파일을 지우고 Restic으로 되살리기(`db` 대상은 막혀 있다) |
| ⚠ `chaos/key-rotation-restore.sh` | **운영 백업 키를 실제로 바꾼다.** 되돌리지 않는다. 바꾸고 싶을 때만 |

막혀 있는 것: `chaos/run-scenario.sh disk-loss`(DB 한 대용. 복제 구성에서는 `failover-drill.sh primary-crash`가 대신한다).

---

## 6. 관측 · 알림 · 드리프트 · 패치

| 명령 | 시간(어림) | 무엇을 보나 |
|---|---|---|
| ⚠ `chaos/alert-drill.sh app-down` | 약 3분 | 장애를 내고 기대한 알림이 오는가. 시나리오 목록은 스크립트 머리말 |
| `make alerts` | 즉시 | 받은 알림(복제 실험 뒤에는 `PostgresNoPrimary`, `PostgresDown` 등이 보인다) |
| ⚠ `chaos/drift-drill.sh` | 약 5분 | 손으로 바꾼 설정 6건을 드리프트 점검이 잡는가(5건이 정상, 1건은 못 잡는 한계) |
| ⚠ `chaos/patch-drill.sh rolling` | 약 10분 | 웹 서버를 한 대씩 비우고 패치하면 실패 요청이 0인가 |
| ⚠ `chaos/patch-drill.sh naive` | 약 10분 | 비교용: 비우지 않고 재부팅하면 실패가 생기는가 |

---

## 7. 일부러 고장 내 보기

코드를 잠깐 망가뜨려 문제를 다시 일으켜 본다. 트러블슈팅 기록에 원래 현상이 있다.

**되돌리기 = `git checkout <고친 파일>` → `make config` → `make smoke`.** 이 순서를 지킨다. 템플릿을 고친 채로 `make config`를 돌리면 고친 상태가 다시 적용될 뿐 되돌아가지 않는다.

| 해 볼 것 | 어떻게 | 기대하는 현상 | 기록 |
|---|---|---|---|
| 대기 서버가 저장소에서 WAL을 못 받게 | `ansible/roles/patroni/templates/config.yml.j2`에서 `recovery_conf` 세 줄을 지우고 `make config`, 각 DB에서 `sudo systemctl restart patroni`(대기 서버부터), 그 뒤 `SYNC=sync chaos/failover-drill.sh primary-crash` | 옛 주 서버가 `starting`에서 멈추고 로그에 `has already been removed` | 018 |
| 비동기의 손실 | `SYNC=async chaos/failover-drill.sh partition` (코드 안 고침) | 응답받은 주문 손실 | 9단계 |
| DB 입구가 주 서버를 못 가리게 | `ansible/roles/haproxy/templates/haproxy.cfg.j2`의 `listen postgres` 안에서 `option httpchk GET /primary`와 `http-check expect status 200` 두 줄을 지우고(웹 쪽 `backend app`의 점검은 그대로) `make config`, `chaos/failover-drill.sh patroni-freeze` | DB 입구가 두 DB 모두로 보내 손실이 생길 수 있다 | 9단계 한계 |
| 검증기 속이기 | `INJECT_FAULT=tamper_row backup/restore-verify.sh` (코드 안 고침) | 검증 실패 | 3단계 |
| 재시작 뒤 WAL 미전송 | `ansible/roles/patroni/files/ti-patroni-callback` 10행(`nohup /usr/local/bin/ti-pg-wake-checkpointer ...`)을 주석 처리하고 `make config`, 주 서버에서 `sudo systemctl restart patroni`. 서버의 `/usr/local/bin/ti-patroni-callback`을 직접 고쳐도 되지만 다음 `make config`가 되돌린다 | 재시작 뒤 약 5분 WAL이 안 올라감 | 005 |

---

## 8. 되돌리기

| 상황 | 할 일 |
|---|---|
| 무엇을 바꿨는지 모르겠다 | `git status`, `git checkout <파일>` → `make config` → `make smoke` |
| 실험이 중간에 끊겼다(Ctrl-C 등) | VM 상태 `make status`, 꺼진 DB VM은 `sg libvirt -c 'virsh start ti-db-1'`. 각 DB에서 `sudo iptables -D INPUT -j TI_PART; sudo iptables -D OUTPUT -j TI_PART; sudo tc qdisc del dev eth0 root; sudo pkill -CONT -f '^/usr/bin/python3 /usr/bin/patroni'` → `make config`(동기·TTL 설정도 되돌린다) → [2절](#2-5분-점검-지금-정상인가)의 `patronictl list` |
| 대기 서버가 `streaming`으로 안 돌아온다 | 주 서버에서 `sudo -u postgres patronictl -c /etc/patroni/config.yml reinit ti-pg <대기 서버 이름> --force`(대기 서버의 데이터를 지우고 주 서버에서 다시 복사. 5GB에 약 30초) |
| 주 서버가 없다(`list`에 Leader 없음) | 각 DB에서 `sudo systemctl status patroni`, `sudo journalctl -u patroni -n 50`. 데이터가 망가졌으면 ⚠ `cd ansible && ansible-playbook pitr-restore.yml` |
| 서비스가 `Start request repeated too quickly` | `sudo systemctl reset-failed <유닛>; sudo systemctl restart <유닛>`(트러블슈팅 010) |
| 호스트 디스크가 찬다 | `df -h /`. DB에 옮겨 둔 디렉터리 `/var/lib/postgresql/16/main.before-restore-*`가 남아 있으면 지운다. 그 뒤 각 DB에서 `sudo fstrim -v /var/lib/postgresql`(discard가 켜진 VM은 호스트로 공간이 돌아온다) |

---

## 9. 처음부터 다시 만들기

> ⚠ **Patroni 구성(DB 두 대)을 빈 상태에서 처음부터 만든 적은 없다.** 아래의 기대 결과는 확인 전이다. 12/2의 빈 상태 재현은 DB 한 대 구성에서 했다.

⚠ **모든 VM과 데이터(주문, 백업, 지표·로그)가 사라진다.** `ansible/.secrets/`(키·비밀번호)는 남는다.

```bash
sg libvirt -c 'make down'
sg libvirt -c 'make up'        # 약 10~15분(DB 한 대 때의 값). 끝에 make smoke가 돈다
make check && make restore-verify
```

- 처음 만들면 DB는 빈 상태로 시작한다(첫 DB 서버가 Patroni로 initdb, 둘째가 그 복사본). 데이터를 키우려면 `scripts/seed-orders.sh <GB>`.
- 해 보면 결과를 `docs/stages/09-replication-failover.md`의 한계에 적는다.
- 호스트 준비가 안 된 새 서버라면 `make host-setup`(클라우드 이미지, SSH 키, AppArmor, xsltproc)과 `make restore-image`(복구 검증용 이미지)를 먼저 한다.

---

## 10. 어디에 무엇이 있나

| 경로 | 내용 |
|---|---|
| `Makefile` | `make help`로 목록 |
| `terraform/` | VM, 네트워크, 디스크(`variables.tf`의 `vms`, `discard_vms`) |
| `ansible/site.yml` | 전체 구성. 역할은 `ansible/roles/` |
| `ansible/group_vars/all/main.yml` | 모든 설정값(백업 주기, Patroni 동기 모드, TTL 등) |
| `ansible/pitr-restore.yml` | 운영 DB 시점 복구(Patroni용) |
| `chaos/` | 장애 실험 스크립트. 각 파일 머리말에 사용법 |
| `scripts/` | 시드, 키 교체, smoke, 드리프트 점검, 주 서버 찾기(`lib/pg-primary.sh`) |
| `observability/rules/ti.yml` | 알림 규칙 |
| `docs/reports/` | 모든 측정 결과(실행마다 디렉터리) |
| `docs/stages/` | 단계 문서 1~9(목표 · 결정 · 검증 · 한계 · 직접 해보기) |
| `docs/troubleshooting/` | 문제 기록 001~018 |
| `docs/paper.md` | 보고서(제출본). 9단계는 5.13절 |
| `deliverables/infra-failure-drill-slides.pptx` | 발표 자료(9단계는 "복제와 자동 전환" 구획) |
| `docs/HANDOFF.md` | 작업 인계 기록(지금 상태와 남은 일) |
