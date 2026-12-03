# 8단계. 추가 복구 시나리오 A~D

- 완료일: 2026-12-03 (일정표 밖, 사용자 요청으로 추가)
- 관련 코드: `chaos/timeline-branch-drill.sh`, `chaos/mid-restore-cut.sh`, `chaos/key-rotation-restore.sh`, `chaos/etc-config-restore.sh`, `scripts/rotate-walg-key.sh`, `ansible/pitr-restore.yml`, `ansible/key-restore-check.yml`, `ansible/roles/walg/files/ti-wal-restore`
- 결과 파일: `docs/reports/chaos/20261203-*-timeline-branch*`, `docs/reports/chaos/20261203-*-mid-restore-cut-*`, `docs/reports/key-rotation/`, `docs/reports/config-restore/`
- 커밋: A `d45bc2f`·`6dc7157`, B `3bf61d1`·`53f1957`, C `0a45fe1`, D `6c61daa`
- 이름: A~D는 작업 이름(스크립트·결과 파일의 제목)이다. 보고서 4.10절의 흐름 글자로는 D = h(추가), A = i(추가), B = j(추가), C = k(추가)다(보고서 4.10절, 발표 "추가 복구 시나리오" 묶음).

## 1. 목표

3단계의 처음 시나리오는 "한 번 복구하면 맞게 돌아온다"를 확인했다. 이 단계는 그 확인이 기대고 있던 가정 넷을 깨 본다. 잘못된 시점으로 복구하면 되돌릴 수 있나(A), 복원 도중 저장소가 끊기면 반쪽으로 올라오지 않나(B), 키를 바꾼 뒤에도 백업이 읽히나(C), 받기만 하던 `/etc` 백업으로 멈춘 서비스를 살릴 수 있나(D). 값은 모두 실측이고 대부분 1~2회다.

![그림 86](../figures/internal/s8-why-added.png)

*그림 86. 처음 시나리오와 무엇이 다른가. 왼쪽은 3단계(그림 43·49)와 2단계(그림 42 ⑦)가 확인한 것, 가운데는 그때 해 보지 않은 것, 오른쪽은 그것을 시험한 추가 시나리오와 스크립트다.*

## 2. 구성

시나리오마다 스크립트 하나가 장애를 내고, 복구 도구를 부르고, 결과를 `docs/reports/` 아래에 남긴다. A·B·D는 운영 DB나 운영 VM을 실제로 멈춘다. C는 운영 DB를 멈추지 않고 키만 실제로 바꾸며, 복원은 격리 VM에서 한다. 아래 흐름도는 칸 머리가 복구 단계 낱말이고, 위의 지도가 그 시나리오에서 단계를 지난 차례(검은 원)다.

### A. 잘못된 시점 복구 뒤 타임라인 분기 재복구

주문 전체를 지운 뒤 일부러 틀린 시각(T2, 사고 15.6초 뒤)으로 1차 복구하고, 그 위에 새 주문이 쌓인 다음 올바른 시각(T1)으로 2차 복구한다. 2차는 `pitr-restore.yml`에 새로 넣은 `target_timeline=2`로 처음 갈래를 지정했다.

![그림 87](../figures/internal/cz-i-timeline-branch.png)

*그림 87. A의 흐름(`20261203-024158-timeline-branch`). 위의 나무는 타임라인(가지) 2에서 T2로 갈라진 가지 3(틀린 복구)과 T1로 갈라진 가지 4(다시 복구)다. 1차 복구 뒤 조회한 T1 전 주문은 0건, 2차 뒤에는 지운 5214건이 돌아왔다. 오른쪽 결론 상자는 타임라인을 지정하지 않은 대조 실행(†)이 왜 같은 결과였는지 적는다.*

### B. 복원 도중 S3 단절

운영 DB를 최신 시점으로 복구하는 도중, DB 서버 안에서 S3 게이트웨이로 가는 패킷을 버린다(`iptables -j DROP`). 손실을 깔끔하게 세려고 복구 전에 부하를 멈추고 기준점의 WAL까지 저장소에 올린다. 그림은 고친 뒤의 실행이다.

![그림 88](../figures/internal/s8-b-flow.png)

*그림 88. B의 흐름(`20261203-035439-mid-restore-cut-replay`, 고친 뒤, 단절을 그대로 둠). WAL 재생 중 단절 → restore_command 래퍼가 60초 뒤 126을 돌려줌 → PostgreSQL이 복구를 멈추고 내려감(단절 60.9초 뒤) → 플레이북이 로그 줄과 함께 실패(61.3초 뒤) → 규칙을 지우고 같은 명령으로 재시도해 10.3초 만에 쓰기 가능, 기준점 7432건과 일치. 오른쪽 † 상자는 고치기 전 같은 실험이다.*

### C. 키 교체 뒤 복구

운영 WAL-G 키를 V1에서 V2로 실제로 바꾸고(05:05~05:06 UTC, 되돌리지 않음) V2로 전체 백업을 받은 뒤, 격리 VM에서 키·백업·목표 시점을 바꿔 가며 여덟 번 복원했다(c1~c6, r1·r2). 그림은 그 가운데 운영 구성과 같은 두 경우다.

![그림 89](../figures/internal/s8-c-flow.png)

*그림 89. C의 흐름(`20261203-050413` c5, `20261203-053105-recheck` r1). V2 키만으로는 백업은 받았지만(2.7초) 교체 전에 V1으로 올라간 타임라인 이력 파일 `0000000F.history`를 읽지 못해 재생 전에 중단됐다(트러블슈팅 013). 옛 키 목록(`/etc/wal-g/keyring`)을 배포한 뒤 r1은 9.6초 만에 9109건이 기준점과 일치했다. 교체 중 로드밸런서로 넣은 주문 1025건은 모두 성공했다. V2 전체 백업은 실제로는 c1~c4 뒤(05:19:49)에 받았다.*

### D. `/etc` 설정 파손 → Restic 복원

설정 파일을 망가뜨리고(lb는 `haproxy.cfg` 삭제, db는 `pg_hba.conf`에 깨진 한 줄) 서비스를 다시 시작해 실제로 멈추게 한 뒤, 전날 03:00 스냅샷에서 그 파일만 되살린다.

![그림 90](../figures/internal/cz-h-config-restore.png)

*그림 90. D의 흐름(`20261203-023014-db`). 파손 → 5.7초 뒤 재시작(일부러 넣은 운영자 지연) → 기동 실패 → `restic restore` 1.3초 → sha256 대조 → 재기동 2.6초 → 상태 점검 두 번 통과 뒤 정상화. 파손부터 정상화까지 12.2초, 503 응답 32건. 알림은 울리지 않았다(중단이 규칙 대기 시간보다 짧다).*

## 3. 결정과 근거

가장 큰 결정은 B에서 나왔다. PostgreSQL은 restore_command가 0이 아니면 "그 WAL은 없다"로 보고 거기서 승격한다. 그래서 "저장소에 없다"와 "저장소에 닿지 못했다"를 래퍼(`ti-wal-restore`)가 나눠, 모르는 실패는 모두 126(복구 중단)으로 바꾼다. C에서 같은 래퍼에 옛 키 재시도를 더했다. 나머지 결정(키 V2 유지, 교체 직후 전체 백업, 옛 키 보관 기간, 운영 DB에서 직접 훈련)은 부록의 표에 있다.

![그림 91](../figures/internal/s8-wal-restore.png)

*그림 91. restore_command 래퍼(`ansible/roles/walg/files/ti-wal-restore`)의 판단. wal-g 종료 코드 0은 받음, 74(저장소에 없음)는 1로 바꿔 정상적인 WAL의 끝으로 넘긴다. 1(키가 다를 때 wal-g가 내는 값)이면 옛 키 목록으로 한 번씩 다시 받는다. 시간 초과(124), 강제 종료(137), 옛 키도 모두 실패한 경우는 126으로 바꿔 PostgreSQL이 복구를 멈추게 한다. 고치기 전에는 0이 아닌 값이 모두 "없다"였다.*

## 4. 검증

응답받은 주문의 최종 손실은 모든 실행에서 0건이었다(B의 고치기 전 수동 실행은 반쪽 승격으로 2건을 잃었다가 다시 복구해 되살렸다. 부록). C는 운영 DB를 멈추지 않았으므로 복원본이 기준점과 같은지로 판정했다. B와 C는 고치기 전 실행에서 문제를 드러냈고, 고친 뒤의 확인은 각 1회다.

![그림 92](../figures/internal/s8-a-result.png)

*그림 92. A의 결과: 구역별로 응답받은 주문이 1차·2차 복구 뒤 몇 건 남았나. T1 전에 응답받은 203건은 1차 뒤 0건, 2차 뒤 203건(손실 0). 1차 갈래에 쓴 주문(196건, 194건)은 2차 뒤 사라졌다. 버린 갈래이므로 맞는 결과다. (b) 타임라인을 지정하지 않은 대조 실행도 같았다. 멈춤 → 쓰기 가능은 (a) 15.0초·12.7초, (b) 10.8초·10.8초.*

![그림 93](../figures/internal/s8-b-result.png)

*그림 93. B의 결과: 1차 복구 시작부터 최종 쓰기 가능까지의 구간(각 1회). 재생 중 단절을 그대로 두면 고치기 전 752.1초 멈춘 뒤 실패, 고친 뒤 61.3초에 실패해 전체 103.7초. 멈춘 내려받기를 끊으면(SIGTERM) 고치기 전에는 단절 43.3초 뒤 반쪽 데이터로 승격했고, 고친 뒤에는 SIGTERM 0.2초 뒤 복구가 멈췄다. 백업 내려받기 중 단절은 고치기 전후 모두 300초 제한에서 실패했다.*

![그림 94](../figures/internal/s8-c-result.png)

*그림 94. C의 결과: 경우별 복원 시간과 결과(각 1회). 교체 직후의 변경분 백업은 어느 키로도 복원되지 않았다(c2, c3). V2 전체 백업 뒤에도 V2 키만으로는 복구가 중단됐다(c5, 가설과 다름). 옛 키 목록을 둔 뒤 r1은 통과했고, 교체 전 백업을 옛 키 목록만으로 내려받는 것(r2)은 여전히 실패한다. 137은 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료한 것이다.*

![그림 95](../figures/internal/s8-d-result.png)

*그림 95. D의 결과: 파손부터 정상화까지의 구간(대상마다 2회, 상태 점검을 계속 돌린 판). lb 9.6초·9.6초, db 12.2초·12.1초. 앞의 약 5.7초는 스크립트가 일부러 넣은 운영자 지연이다. db가 긴 것은 로드밸런서가 웹 서버 두 대를 이미 뺀 뒤 점검 두 번(2초 × 2)을 더 기다렸기 때문이다. 복원한 파일은 sha256·소유자·권한이 파손 전과 같았다.*

시나리오를 마칠 때마다 운영 상태를 다시 확인했다. D 뒤 `make smoke` 21개 전부 통과·`make drift` 어긋남 0, B 뒤 `make restore-verify` 통과(8.0초)·`make drift` 6대 0, C 뒤 `make restore-verify` 통과(8.4초)와 V2 전체 백업 성공. 세부는 부록에 있다.

## 5. 겪은 문제

- [010](../troubleshooting/010-haproxy-start-limit-after-config-restore.md): D에서 haproxy가 `Restart=always`로 실패를 거듭해 systemd 시작 횟수 제한에 걸렸다. 복원 뒤 첫 재시작이 실패하면 `reset-failed` 뒤 한 번 더 시도하게 했다(lb 네 번 모두 이 길로 떴다).
- [011](../troubleshooting/011-recovery-time-probe-gap.md): D의 첫 판은 정상화를 명령 사이에만 확인해 늦게 잡았다. 상태 점검을 뒤에서 계속 돌리게 고치고 첫 판 3회를 표에서 뺐다.
- [012](../troubleshooting/012-restore-command-cannot-tell-missing-from-unreachable.md): B에서 "WAL이 없다"와 "닿지 못했다"를 PostgreSQL이 구분하지 못해, 그대로 두면 12분 넘게 멈추고 멈춘 내려받기를 끊으면 반쪽 데이터로 승격했다. 래퍼와 플레이북의 두 방어선으로 고쳤다.
- [013](../troubleshooting/013-key-rotation-old-history-file.md): C에서 새 전체 백업이 있어도 새 키만으로는 복원되지 않았다. 교체 전 키로 올라간 타임라인 이력 파일 때문이다. 옛 키 목록으로 다시 시도하게 고쳤다.
- A에서 손실을 처음에 10건으로 잘못 셌다. 경계를 플레이북 시작으로 잡았기 때문이고, DB가 실제로 멈춘 시각으로 고치자 0건이었다.

## 6. 한계와 확인하지 않은 것

- **횟수.** A는 지정·대조 각 1회, B는 조건마다 고치기 전후 각 1회, C는 경우마다 1회, D는 대상마다 2회다. 범위가 아니라 한 번의 값이다.
- **감지는 스크립트가 했다.** 네 시나리오 모두 사람이 알아채고 판단하는 시간은 재지 않았다. D는 중단이 4~7초라 알림(15초·30초 대기)이 울리지 않았다.
- **A.** 잘못된 목표 시각이 T1보다 앞이면 latest가 틀린 갈래를 따라간다. 해 보지 않았다(PostgreSQL 문서에서 추론). 플레이북은 백업의 타임라인을 보지 않고 고르므로 다른 갈래의 백업이 뽑힐 수 있다(미시험). 1차 복구가 받은 후속 전체 백업이 버린 갈래의 백업으로 남아 보관 개수(7)를 차지할 수 있는데 정리하지 않았다.
- **B.** 차단은 DB 서버 쪽 DROP만 시험했다(저장소가 5xx를 빠르게 주는 경우는 안 봄). 저장소 마지막 WAL 확인은 승격 뒤라 그 사이 이력 파일이 올라갈 수 있다(미시험). 내려받기 중 단절은 여전히 300초를 기다린다. 60초 제한은 지금 WAL 크기에 맞춘 값이다. PostgreSQL 로그는 126을 `command not executable`로 적는다. 버린 갈래의 백업·이력 파일(타임라인 8, 10)을 정리하지 않았다.
- **C.** 옛 키 목록은 WAL 내려받기에만 쓰인다. 교체 전 백업으로 운영 DB를 되살리려면 백업 내려받기에 V1을 직접 줘야 하는데 `pitr-restore.yml`에는 그 선택지가 없다(r2). `scripts/rotate-walg-key.sh`의 정식 경로(교체 뒤 바로 전체 백업)를 한 번에 돌려 보지 않았다(1차는 `--skip-full-backup`). 고친 래퍼로 운영 DB의 `pitr-restore.yml`을 돌려 보지 않았다(격리 VM 복원만). 래퍼가 없을 때 c4가 조용히 승격하는지는 실행하지 않았다.
- **D.** 망가진 파일을 미리 알았다. 기준 sha256은 스크립트가 파손 전에 기록한 값이라 실제 사고 때는 없다. 스냅샷 뒤에 바뀐 설정은 잃는다(`make config`로 다시 만드는 길은 재지 않음). `restic restore --include`가 상위 디렉터리의 수정 시각도 되돌린다. VM 6대가 Restic 계정·암호를 함께 써서 `--host`는 출처를 보증하지 않는다.
- 트러블슈팅 012의 표는 고치기 전 SIGTERM 실행의 "1차 시작 → 최종 쓰기 가능"을 436.8초로 적었는데, 결과 파일(`20261203-034022-.../result.json`)은 446.5초다. 이 문서와 그림 93은 결과 파일의 값을 썼다.

## 7. 직접 해보기

모두 운영 VM을 실제로 멈추거나 키를 바꾼다. 실습 환경에서만, 한 번에 하나씩 돌린다(호스트 6코어).

```
# 호스트에서 (/home/ywlee/infra-failure-drill)

# D: /etc 설정 파손 → Restic 복원. lb(haproxy.cfg 삭제) 또는 db(pg_hba.conf 깨진 줄)
chaos/etc-config-restore.sh lb
chaos/etc-config-restore.sh db
OPERATOR_DELAY=30 chaos/etc-config-restore.sh db       # 사람이 늦게 알아챘다고 치면 알림이 오는가

# A: 잘못된 시점 복구 뒤 재복구. 기본은 2차에 타임라인 지정, latest는 대조 실험
chaos/timeline-branch-drill.sh
chaos/timeline-branch-drill.sh latest

# B: 복원 도중 S3 단절. fetch(백업 내려받기 중) 또는 replay(WAL 재생 중)
chaos/mid-restore-cut.sh replay
KILL_AFTER=20 chaos/mid-restore-cut.sh replay          # 멈춘 wal-fetch를 사람이 끊는 경우
chaos/mid-restore-cut.sh fetch

# C: 키 교체 뒤 복원 여섯 가지(운영 키를 실제로 바꾼다. 되돌리지 않는다)
chaos/key-rotation-restore.sh
chaos/key-rotation-restore.sh recheck docs/reports/key-rotation/<1차 디렉터리>

# 키 교체만(정식 절차: 옛 키 보관 → 새 키 → 반영·WAL 확인 → 바로 전체 백업). 끝나면 make restore-verify
scripts/rotate-walg-key.sh
ls ansible/.secrets/walg_encryption_key.v*             # 옛 키. 지우면 교체 전 백업과 이력 파일을 못 읽는다

# 고장 내 볼 것
#  - DB 서버 /etc/wal-g/keyring 을 비우고 make restore-verify → 013이 재현되는가(0000000F.history에서 중단)
#    (끝나면 make config로 되돌린다)
#  - ansible/group_vars/all/main.yml의 walg_wal_fetch_timeout을 5로 줄이고 make config 뒤 make restore-verify
#    → 저장소가 정상인데도 복구가 중단되는가(60초 제한의 근거)
#  - pitr-restore.yml에서 restore_command를 wal-g wal-fetch로 되돌린 사본을 PLAYBOOK=<사본>으로 주고
#    KILL_AFTER=20 chaos/mid-restore-cut.sh replay → 반쪽 승격이 재현되는가(사본은 끝나면 지운다)
#  - chaos/etc-config-restore.sh의 reset-failed 재시도(복원 뒤 restart가 실패할 때)를 지운 사본으로 lb를 돌리면
#    → 010이 재현되는가(haproxy가 시작 횟수 제한에 걸려 남는다)
```

## 8. 그림

| 그림 | 이름 | 보여주는 것 |
|---|---|---|
| 86 | `s8-why-added` | 처음 시나리오가 확인한 것과 비어 있던 곳, 추가 시나리오 |
| 87 | `cz-i-timeline-branch` | A의 흐름(보고서 그림과 같은 파일) |
| 88 | `s8-b-flow` | B의 흐름(고친 뒤, 단절을 그대로 둠) |
| 89 | `s8-c-flow` | C의 흐름(c5와 r1) |
| 90 | `cz-h-config-restore` | D의 흐름(보고서 그림과 같은 파일) |
| 91 | `s8-wal-restore` | restore_command 래퍼의 판단 |
| 92 | `s8-a-result` | A의 구역별 주문 |
| 93 | `s8-b-result` | B의 실행별 구간 |
| 94 | `s8-c-result` | C의 경우별 복원 시간과 결과 |
| 95 | `s8-d-result` | D의 실행별 구간 |

그림 코드는 `docs/figures/paper_parts/part_s8.py`(s8-)와 `part_z.py`(cz-)에 있다. 흐름도의 표기(낱말 칸 머리, 검은 원, 선 세 가지, † 참고 상자)는 `docs/figures/README.md`와 3회차 검토 기록을 따른다.

## 부록. 세부 기록

### 결정과 근거

| 결정 | 근거 | 택하지 않은 것 |
|---|---|---|
| A·B·D는 운영 DB·운영 VM에서 직접 훈련 | 실제 서비스가 멈추고 돌아오는 시간을 재야 했다. 격리 VM은 사용자 요청과 로드밸런서가 없다 | 격리 VM에서만 훈련 |
| A의 2차 복구에 `target_timeline` 선택지 추가 | PostgreSQL 기본값(latest)은 가장 최근 갈래를 따른다. 틀린 갈래가 T1보다 앞에서 갈라지면 틀린 길을 따라간다 | 늘 latest에 맡기기. 대조 실행(latest)도 이번에는 성공했지만 갈라진 지점이 T1 뒤였기 때문이다 |
| B의 래퍼: 74 → 1, 그 밖 → 126 | PostgreSQL은 0이 아니면 "없다"로 보고 승격한다. 125보다 큰 값만 복구를 중단시킨다 | restore_command에 `timeout`만 씌우기(124도 "없다"라 반쪽 승격을 자동화한다) |
| B의 두 번째 방어선: 최신 시점 복구면 저장소의 마지막 WAL을 미리 적고, 승격 위치가 그보다 앞이면 실패 | 성공 판정이 "쓰기 가능"뿐이면 반쪽 복구도 성공이다 | 쓰기 가능만 확인 |
| B: wal-fetch 제한 60초(`walg_wal_fetch_timeout`) | 지금 WAL은 압축 뒤 수십 KB다. 저장소가 끊기면 wal-g가 스스로 끝내지 않는다(418초까지 봄) | 제한 없음(12분 넘게 멈춤) |
| C: 운영 키를 V2로 바꾸고 유지 | 실험용 키가 아니라 실제 운영 키로 교체해야 "교체 뒤 운영 구성 그대로 복원되나"를 확인할 수 있다 | 실험 뒤 V1로 되돌리기 |
| C: 옛 키 V1은 `ansible/.secrets/walg_encryption_key.v1`에 보관(레포 밖, gitignore) | 교체 전 백업·WAL·이력 파일은 V1로만 읽힌다. 교체 뒤의 복원에도 쓰인다(c5). 전체 백업 7개 보관이라 약 7일 뒤 교체 전 백업이 지워질 때까지 지우지 않는다 | 교체 즉시 V1 삭제 |
| C: 래퍼가 키 다름(1)이면 `/etc/wal-g/keyring`의 옛 키로 다시 시도 | 저장소에는 두 키로 암호화된 파일이 섞일 수밖에 없다. 한 키로 다시 올리면 반대쪽 복원이 막힌다 | 이력 파일을 V2로 다시 올리기 |
| C: 교체 절차에 "바로 전체 백업"(`rotate-walg-key.sh` 기본 동작) | 교체 직후의 변경분 백업은 V1 전체 위에 V2가 쌓여 어느 한 키로도 복원되지 않았다(c2, c3) | 다음 날 02:00 전체 백업까지 기다리기 |
| D: 운영자 지연 5초를 일부러 넣음 | "파일이 망가진 뒤 누군가 재시작해서 멈춘다"는 실제 순서를 흉내 낸다. Config RTO에서 떼어 볼 수 있게 따로 잰다 | 파손과 재시작을 한 번에 |

### 검증 (A. 타임라인 분기 재복구)

| 항목 | 지정 `20261203-024158` | 대조 latest `20261203-024519` |
|---|---|---|
| 타임라인 | 2 → 3 → 4 | 4 → 5 → 6 |
| 사고 때 지운 주문 | 5214 | 5519 |
| T1 전 응답받은 주문 / 2차 뒤 남음 | 203 / 203 | 203 / 203 |
| 1차·2차 멈춤 → 쓰기 가능(초) | 15.0 / 12.7 | 10.8 / 10.8 |
| 1차·2차 서비스 중단(초) | 12.0 / 11.2 | 9.0 / 9.4 |
| 2차가 쓴 백업 | 타임라인 2(T1 전) | 타임라인 4 |
| `wal-g wal-verify` | 세 시점 모두 integrity·timeline OK | — |

### 검증 (B. 복원 도중 S3 단절)

| 실행 | 조건 | 단절 → 1차 끝(초) | 쓰기 가능이 됐나 | 재시도(초) | 1차 시작 → 최종 쓰기 가능(초) | 손실 |
|---|---|---|---|---|---|---|
| `030304` | 고치기 전, 재생 중 그대로 | 752.1 | 아니오(멈춤) | 10.9 | 794.4 | 0 |
| `034022` | 고치기 전, 재생 중 SIGTERM | 404.3 | **예, 단절 43.3초 뒤(반쪽)** | 10.4(기준점 시각·타임라인 9 지정) | 446.5 | 0(표식만) |
| `035439` | 고친 뒤, 재생 중 그대로 | 61.3 | 아니오(PG 내려감 60.9초) | 10.3 | 103.7 | 0 |
| `035844` | 고친 뒤, 재생 중 SIGTERM | 21.9 | 아니오(SIGTERM 0.2초 뒤 내려감) | 10.6 | 64.1 | 0 |
| `040147` | 고치기 전, 내려받기 중 | 300.1 | 아니오 | 9.7 | 335.9 | 0 |
| `040810` | 고친 뒤, 내려받기 중 | 300.1 | 아니오 | 10.1 | 337.2 | 0 |

수동 실행 `032636`(고치기 전, SIGTERM을 손으로 다섯 번)은 반쪽 승격으로 주문 2건을 잃었고, 고친 플레이북에 `target_timeline=7`을 줘 450건 모두 되살렸다. 그림 93에는 넣지 않았다. wal-g 종료 코드 사전 측정은 `docs/reports/chaos/20261203-mid-restore-cut-probe/wal-fetch-exit-codes.md`. B 뒤 확인: `make lint`, `make config`, `make check` 6대 changed=0, `make drift` 어긋남 0(`docs/reports/drift/20261203-041601.md`), `make restore-verify` 통과 8.0초(`docs/reports/restore-verify/20261203-041429.md`).

### 검증 (C. 키 교체 뒤 복구)

결과 표는 `docs/reports/key-rotation/README.md`. 키 지문(SHA-256 앞 12자) V1 `e7257c06602e`, V2 `f06055adccd7`. DB 서버 반영 56.2초, 교체 중 주문 1025건 실패 0, WAL 보관 실패 횟수 0 → 0. 고친 뒤 `make restore-verify` 통과 8.4초(`docs/reports/restore-verify/20261203-053807.md`).

### 검증 (D. 설정 파손)

결과 표와 첫 판 3회의 사정은 `docs/reports/config-restore/README.md`. 복원에 쓴 스냅샷은 매일 03:00 KST 백업(lb `ec7dc509`, db `e9b65ab8`)이다. db는 두 번 모두 재기동 뒤 WAL 보관이 다시 돌았다(전환한 세그먼트가 0.4초 뒤 보관). 일곱 번 모두 끝난 뒤 `make smoke` 21개 통과, `make drift` 어긋남 0.
