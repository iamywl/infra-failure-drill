# 5단계. 알림 개선

- 완료일: 2026-12-01
- 관련 코드: `observability/rules/ti.yml`, `observability/alertmanager.yml`, `observability/baseline/`(바꾸기 전), `chaos/alert-drill.sh`, `chaos/alert_compare.py`
- 결과 파일: `docs/reports/alerts/`(실행 4개와 `comparison.md`)

## 1. 목표

알림이 **빠짐없이 오되, 장애 하나에 한 번만** 오게 한다.
4단계의 기준선에서 장애 하나에 통지가 최대 5건 나갔고, 30초만 기다리는 규칙도 감지에 87~99초가 걸렸다.
"줄였다"가 아니라 같은 장애를 다시 내서 **전후를 숫자로** 비교한다.

## 2. 구성

비교 방법: 같은 장애 시나리오 여섯 개를 설정을 바꾸기 전과 뒤에 실행하고, 알림 수신기가 받은 통지를 센다.

| 실행 | 설정 | 시나리오 |
|---|---|---|
| `20261201-120034-baseline` | 4단계 기준선 | app-down, db-down, osd-down, s3-block, verify-fail |
| `20261201-124303-baseline-restart` | 4단계 기준선 | app-restart |
| `20261201-124909-tuned` | 개선 1차 | 여섯 개 전부 |
| `20261201-132636-tuned-2` | 개선 2차(HighErrorRate 보정) | db-down, app-down |

각 실행 디렉터리에는 그때 쓴 규칙과 Alertmanager 설정이 함께 복사돼 있다(`rules-used.yml`, `alertmanager-used.yml`).

바꾼 것:

| 무엇 | 전 | 후 | 이유 |
|---|---|---|---|
| 질의 지연(`-search.latencyOffset`, vmalert `-rule.evalDelay`) | 기본값 30초 | 5초 | 수집한 값이 30초 뒤에야 규칙 평가에 보였다. 감지 시간에 그대로 더해지는 값이었다 |
| 억제 규칙(`inhibit_rules`) | 없음 | 3개 | 원인이 알려진 동안 증상은 따로 알리지 않는다 |
| 묶는 기준(`group_by`) | 알림 이름 + 호스트 | 알림 이름 | 웹 서버 2대에서 같은 알림이 나면 통지 하나로 |
| 첫 통지 전 대기(`group_wait`) | 10초 | 20초 | 원인 알림이 증상 통지보다 먼저 도착할 시간을 준다 |
| `PostgresDown`의 대기(`for`) | 30초 | 15초 | 원인 알림은 빨리, 증상 알림은 그보다 늦게 |
| `HighErrorRate`의 식 | 5xx 비율 > 5% | 같은 조건 + 최근 3분 안에 DB가 내려간 적이 없을 때만 | 2차에서 추가. 아래 "겪은 문제" |

억제 규칙 세 개:

| 원인 알림 | 억제되는 증상 알림 | 조건 |
|---|---|---|
| `PostgresDown` | `ServiceProbeFailed`, `HighErrorRate` | 없음(DB는 모든 웹 서버의 원인이다) |
| `ServiceProbeFailed` | `TargetDown`, `HighErrorRate` | 같은 호스트 |
| `CephOsdDown` | `CephNotHealthy` | 없음 |

## 3. 결정과 근거

| 결정 | 근거 | 택하지 않은 것 |
|---|---|---|
| 증상 알림을 지우지 않고 억제한다 | 원인 알림이 없는데 증상만 나타나는 장애가 있다(웹 서버 한 대만 죽는 경우). 그때는 증상 알림이 유일한 신호다 | 증상 규칙 삭제 |
| 억제가 걸리도록 원인 쪽을 빠르게 | 억제는 통지를 보내는 순간에 원인 알림이 발생 중이어야 걸린다. 원인 지표(textfile)는 갱신과 수집에 최대 30초가 걸려 증상보다 늦을 수 있다 | 증상 규칙의 대기 시간을 늘림(단독 장애의 감지가 느려진다) |
| 질의 지연을 5초로 | 수집을 VictoriaMetrics가 직접 한다. 여러 수집기가 늦게 보내는 구조가 아니라 30초를 기다릴 이유가 없다 | 기본값 유지, 0초(마지막 값이 덜 들어온 채 평가될 수 있다) |
| `BackupFailed`와 `WalArchiveStuck`은 서로 억제하지 않는다 | 저장소 장애에서는 4분 간격으로 둘 다 오지만, 백업은 다른 이유로도 실패한다. 묶으면 그 경우를 가린다 | WalArchiveStuck이 BackupFailed를 억제 |
| "알림이 오지 않아야 하는" 시나리오를 함께 잰다 | 통지를 줄이는 가장 쉬운 방법은 알림을 무디게 만드는 것이다. 반대 방향(짧은 재시작에 울리지 않는가)과 누락(원인 알림이 도착하는가)을 같이 봐야 한다 | 통지 수만 비교 |
| 기준선 설정을 `observability/baseline/`에 남긴다 | 전후 비교를 다시 재현할 수 있어야 한다 | 덮어씀 |

## 4. 검증

`docs/reports/alerts/comparison.md`에서 옮겼다. 시나리오마다 한 번(app-down, db-down의 "후"는 두 번) 실행한 값이다.

| 시나리오 | 발생 통지 전 | 후 | 통지된 알림 전 | 후 | 억제된 알림(후) |
|---|---|---|---|---|---|
| app-down | 2 | 1 | ServiceProbeFailed, TargetDown | ServiceProbeFailed | TargetDown |
| db-down | 5 | 1 | PostgresDown, ServiceProbeFailed, HighErrorRate | PostgresDown | ServiceProbeFailed |
| osd-down | 2 | 1 | CephOsdDown, CephNotHealthy | CephOsdDown | CephNotHealthy |
| s3-block | 2 | 2 | WalArchiveStuck, BackupFailed | 같음 | 없음 |
| verify-fail | 1 | 1 | RestoreVerifyFailed | 같음 | 없음 |
| app-restart | 0 | 0 | 없음 | 없음 | 없음 |
| **합계** | **12** | **6** | | | |

"후"의 app-down과 db-down은 2차 실행(`tuned-2`), 나머지 넷은 1차 실행(`tuned`)의 값이다. 1차 실행만으로 세면 합계는 7건이다(db-down이 2건).

- **도착하지 않은 원인 알림은 전후 모두 0건이다.** 통지를 줄이면서 놓친 장애는 없다.
- 짧은 재시작(앱을 한 번 재시작)에는 전후 모두 알림이 없었다.
- 억제된 알림은 유지 시간이 끝날 때 Alertmanager의 상태(`alerts-at-hold-end-*.json`)에 `suppressed`로 남아 있다. 발생하지 않은 것이 아니라 발생했지만 보내지 않은 것이다.

원인 알림의 감지 시간(초, 장애를 낸 시각부터 통지 도착까지):

| 시나리오 | 원인 알림 | 전 | 후 |
|---|---|---|---|
| app-down | ServiceProbeFailed | 98.9 | 78.3 / 92.7 |
| db-down | PostgresDown | 97.8 | 67.4 / 78.0 |
| osd-down | CephOsdDown | 96.7 | 81.2 |
| s3-block | WalArchiveStuck | 195.7 | 180.4 |
| s3-block | BackupFailed | 430.6 | 415.3 |
| verify-fail | RestoreVerifyFailed | 97.8 | 100.3 |

- verify-fail을 뺀 다섯 알림은 모두 줄었다(6~31초). 다만 **같은 설정에서 app-down을 두 번 쟀을 때 78.3초와 92.7초로 14초 차이가 났다.** 수집·평가 주기의 어느 시점에 장애가 걸리느냐에 따른 변동이다. 실행 수가 이 정도로는 "몇 초 줄었다"고 말할 수 없고, "늘지 않았고 대체로 줄었다"까지만 말할 수 있다.
- verify-fail은 줄지 않았다. 이 시간의 대부분은 복구 검증 한 번의 실행 시간이다.
- `group_wait`를 10초 늘렸는데도 감지가 늦어지지 않은 것은 질의 지연을 25초 줄인 것이 더 컸기 때문으로 보인다. 두 변경을 따로 재지는 않았다.

감지 시간이 어디서 드는지는 기준선의 app-down 한 건으로 따져 봤다(`20261201-120034-baseline/notifications.jsonl`):
장애 뒤 55.6초에 알림이 발생 상태가 됐고(통지의 `startsAt`), 98.9초에 통지가 도착했다.
앞의 55.6초는 수집 주기 15초, 평가 주기 15초, `for` 30초가 겹친 구간이다. `startsAt`은 `for`를 다 채우고 발생 상태가 된 시각이므로 `for`는 이 앞 구간에 들어 있다.
뒤의 43.3초는 질의 지연 30초(vmalert가 평가 시각을 그만큼 과거로 잡는다. 통지는 그만큼 늦게 나간다)와 묶음 대기 10초, 나머지 약 3초로 설명된다.
개선 뒤 같은 구간(도착 − `startsAt`)은 28.3초였다(`20261201-124633-tuned`의 app-down). 질의 지연을 5초로 줄이고 묶음 대기를 20초로 늘린 것과 맞는다.
(12/2 감사 전에는 이 문단이 뒤 구간을 "`for` 30초와 묶음 대기 10초"로, 앞 구간에 질의 지연이 든 것으로 잘못 설명했다. 수치는 그대로이고 구간의 해석만 고쳤다.)

## 5. 겪은 문제

- **억제가 풀린 뒤 증상 알림이 뒤늦게 나갔다.** 1차 개선에서 db-down의 발생 통지가 5건에서 2건으로만 줄었다. 남은 한 건은 DB를 되살리고 40초 뒤에 나간 `HighErrorRate`였다.
  `PostgresDown`이 해소되자 억제가 풀렸는데, 오류율은 1분 평균이라 그때까지 임계치를 넘고 있었다. Alertmanager에는 "원인이 해소된 뒤 얼마 동안 더 억제"하는 기능이 없다.
  규칙 식에 "최근 3분 안에 DB가 내려간 적이 없을 때만"을 넣어 고쳤고, db-down을 다시 돌려 1건이 된 것을 확인했다(`20261201-132636-tuned-2`).
  기준선에서도 `HighErrorRate` 2건은 DB를 되살린 뒤(10.7초, 25.8초 뒤)에 나갔다. 새로 생긴 현상이 아니라 원래 있던 뒤늦은 통지가 억제 때문에 더 뒤로 밀린 것이다.
- **감지 시간의 숨은 30초.** `for: 30s`인 규칙이 99초 만에 울리는 이유를 통지의 `startsAt`과 도착 시각을 대조해 찾았다. 발생 상태가 된 뒤 통지가 도착하기까지 43초가 걸렸고, 그 가운데 30초가 vmalert의 기본 질의 지연값이었다.
- 훈련 스크립트의 "기대한 알림" 목록이 기준선에 맞춰져 있어, 억제된 증상 알림이 "놓친 알림"으로 집계됐다. 전후 비교는 시나리오별 **원인 알림**을 기준으로 다시 계산하는 스크립트(`chaos/alert_compare.py`)를 따로 두었다.

## 6. 한계와 확인하지 않은 것

- 시나리오마다 한두 번 실행했다. 감지 시간의 전후 차이는 주기에 따른 변동(같은 설정에서 14초)과 뚜렷이 구분되지 않는다. 통지 수의 차이(12 → 6)는 구조에서 나온 것이라 반복해도 같을 것으로 보지만, 반복해 확인하지는 않았다.
- **억제는 원인이 틀리면 장애를 가린다.** DB가 내려간 동안 웹 서버 한 대가 별개의 이유로 죽으면 그 알림은 DB가 돌아올 때까지 오지 않는다. 이 경우를 시험하지 않았다.
- `HighErrorRate`의 예외 조건은 호스트를 가리지 않는다. DB가 내려갔다 돌아온 뒤 3분 동안은 DB와 무관한 5xx 증가도 알리지 않는다. 이 부작용을 재지 않았다.
- 억제됐다는 근거는 장애를 되돌리기 직전 한 시점의 Alertmanager 상태다. "억제가 풀린 뒤 통지됐다"는 통지 시각에서 읽은 해석이고 Alertmanager 로그로 확인하지 않았다.
- 기준선 실행 당시의 질의 지연 값은 결과 디렉터리에 남아 있지 않다. 그때는 옵션을 주지 않았고, 30초는 `-help` 출력에 적힌 기본값이다.
- `HighErrorRate`가 DB와 무관한 5xx(앱 버그 등)에 실제로 울리는지 시험하지 않았다. 훈련에서 이 알림은 DB 장애의 부산물로만 나타났다.
- 질의 지연을 5초로 줄인 것의 부작용(마지막 값이 덜 들어온 채 평가돼 생기는 헛알림)을 확인하지 않았다. 관찰한 시간은 훈련 약 1시간이 전부이고, 그동안 헛알림은 없었다.
- 평상시의 헛알림 비율을 재지 않았다. 며칠 돌려 봐야 알 수 있다.
- 알림에 대응 절차(런북) 링크가 없다. 요약 문장만 있다.
- 심각도(`severity`) 라벨을 붙였지만 심각도에 따라 경로를 나누지 않았다. 수신기가 하나뿐이다.

## 7. 직접 해보기

```
# 전후 비교표 다시 만들기
chaos/alert_compare.py \
  docs/reports/alerts/20261201-120034-baseline,docs/reports/alerts/20261201-124303-baseline-restart \
  docs/reports/alerts/20261201-124909-tuned,docs/reports/alerts/20261201-132636-tuned-2

# 한 시나리오만 다시 재기(약 5분)
LABEL=try chaos/alert-drill.sh db-down

# 기준선으로 되돌려 비교해 보기
cp observability/baseline/ti.yml observability/rules/ti.yml
cp observability/baseline/alertmanager.yml observability/alertmanager.yml
make config && LABEL=baseline-again chaos/alert-drill.sh db-down
git checkout observability/   # 커밋해 둔 뒤라면

# 고장 내 볼 것
#  - observability/alertmanager.yml에서 group_wait를 5s로 줄이고 db-down: 억제가 늦어 ServiceProbeFailed가 새는가
#  - HighErrorRate의 unless 절을 지우고 db-down: 복구 뒤 뒤늦은 통지가 다시 나오는가
```

## 12/2 감사 뒤 정정

- 4절의 감지 시간 구간 설명을 고쳤다(본문에 표시).
- 규칙을 고친 뒤(4단계 문서의 정정 절) 기존 시나리오를 다시 돌렸다. app-down은 `ServiceProbeFailed` 77.2초, db-down은 `PostgresDown` 71.0초에 도착했고 발생 통지는 각 1건이었다(`reports/alerts/20261202-021711-after-fixes`). 전후 비교표의 값은 12/1 실행 그대로 두었다.
- DB VM 정지 훈련의 첫 재실행에서 VM을 되살린 78초 뒤에 `HighErrorRate`가 나갔다. 5절의 "억제가 풀린 뒤 증상 알림이 뒤늦게 나갔다"와 같은 문제가 지표가 사라지는 경로에 남아 있었다. `unless` 절에 DB 서버의 수집 상태를 더해 고쳤고 다시 돌려 통지가 3건에서 2건이 된 것을 확인했다(`-015324-dbvm-after`, `-020041-dbvm-after-2`).

근거: `docs/reports/audit/20261202-fixes/`와 표에 적은 결과 디렉터리. 전체 목록은 [paper.md](../paper.md) 10.4·10.5절.

## 8. 그림

| 그림 | 내용 |
|---|---|
| [그림 21](../figures/internal/alert-before-after.png) | 시나리오별 발생 통지 수와 감지 시간의 전후 비교 |
| [그림 22](../figures/internal/db-down-timeline.png) | db-down의 통지 타임라인: 기준선, 개선 1차, 개선 2차 |
| [그림 23](../figures/internal/inhibition.png) | 억제 구조: 원인 알림과 증상 알림 |
| [그림 18](../figures/internal/alert-sequence-1.png) · [그림 18-2](../figures/internal/alert-sequence-2.png) | (수정) 알림 순서에 질의 지연 단계를 반영 |
