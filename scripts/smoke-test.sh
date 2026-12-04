#!/usr/bin/env bash
# 배포 직후 서비스가 실제로 동작하는지 확인한다.
# 프로세스가 떠 있는지가 아니라, 주문을 쓰고 다른 서버에서 다시 읽히는지를 본다.
set -euo pipefail

WEB1="192.168.80.11"
WEB2="192.168.80.12"
# 9단계부터 DB는 두 대이고 주 서버가 바뀔 수 있다. 주 서버는 그때그때 찾는다.
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(dirname "${BASH_SOURCE[0]}")/lib/pg-primary.sh"
DB="$(pg_primary_ip || echo "${PG_NODES[0]}")"
fail=0

check() {
  local name="$1"
  shift
  if "$@" >/dev/null 2>&1; then
    echo "  통과  ${name}"
  else
    echo "  실패  ${name}"
    fail=1
  fi
}

# 구성 직후에는 아직 한 번도 수집되지 않은 대상이 있을 수 있다. 수집 주기(15초)를 몇 번 기다려 본다.
check_wait() {
  local name="$1" tries="$2"
  shift 2
  local i
  for ((i = 0; i < tries; i++)); do
    if "$@" >/dev/null 2>&1; then
      echo "  통과  ${name}"
      return
    fi
    sleep 5
  done
  echo "  실패  ${name}"
  fail=1
}

echo "[상태 점검]"
for ip in "${WEB1}" "${WEB2}"; do
  check "healthz ${ip}" bash -c "curl -sf --max-time 5 http://${ip}/healthz | jq -e '.status == \"ok\"'"
done

echo "[로드밸런서]"
LB="192.168.80.51"
check "로드밸런서를 거친 상태 점검" bash -c "curl -sf --max-time 5 http://${LB}/healthz | jq -e '.status == \"ok\"'"
# 여러 번 요청해 두 웹 서버가 모두 응답에 나타나는지 본다. 한쪽만 나오면 다른 쪽이 빠져 있는 것이다.
check "두 웹 서버가 모두 요청을 받음" bash -c "[[ \$(for _ in 1 2 3 4 5 6; do curl -sf --max-time 5 http://${LB}/healthz | jq -r .host; done | sort -u | wc -l) == 2 ]]"

echo "[쓰기와 읽기]"
item="smoke-$(date +%s)"
id="$(curl -sf --max-time 5 -X POST "http://${WEB1}/orders" \
  -H 'Content-Type: application/json' -d "{\"item\":\"${item}\",\"qty\":3}" | jq -r '.id' || true)"
if [[ "${id}" =~ ^[0-9]+$ ]]; then
  echo "  통과  web-1에 주문 생성 (id=${id})"
  # web-1에 쓴 주문이 web-2에서 읽히면 두 서버가 같은 DB를 보고 있다는 뜻이다.
  check "web-2에서 같은 주문 조회" bash -c "curl -sf --max-time 5 http://${WEB2}/orders/${id} | jq -e '.item == \"${item}\"'"
else
  echo "  실패  web-1에 주문 생성"
  fail=1
fi

echo "[입력 검증]"
check "잘못된 주문은 400" bash -c "[[ \$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -X POST http://${WEB1}/orders -H 'Content-Type: application/json' -d '{\"item\":\"x\",\"qty\":0}') == 400 ]]"

echo "[복제]"
patroni_json() {
  ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR \
    "ops@${DB}" "sudo -u postgres patronictl -c /etc/patroni/config.yml list -f json"
}
one_leader() { patroni_json | jq -e '[.[] | select(.Role == "Leader" and .State == "running")] | length == 1'; }
# 대기 서버가 한 대 이상이고, 모두 streaming이며 뒤처짐이 1MB 미만이어야 한다.
replicas_streaming() {
  patroni_json | jq -e '[.[] | select(.Role != "Leader")] as $r
    | ($r | length) >= 1 and all($r[]; .State == "streaming" and ((.["Lag in MB"] // 0) < 1))'
}
# 앱은 로드밸런서의 5432로 붙는다. 웹 서버에서 닿아야 한다.
lb_pg_reachable() {
  ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR \
    "ops@${WEB1}" "timeout 3 bash -c '</dev/tcp/192.168.80.51/5432'"
}
check "주 서버 1대(${DB})" one_leader
check "대기 서버 전부 streaming, 뒤처짐 1MB 미만" replicas_streaming
check "웹 서버 → 로드밸런서 5432" lb_pg_reachable

echo "[접근 통제]"
# 호스트(192.168.80.1)는 웹 서버가 아니므로 DB 포트에 닿으면 안 된다.
# DB 서버에 아예 닿지 못해도 5432 접속은 실패하므로, 같은 서버의 22번에 닿는 것을 함께 확인한다.
check "호스트에서 DB 5432 차단" bash -c "timeout 3 bash -c '</dev/tcp/${DB}/22' && ! timeout 3 bash -c '</dev/tcp/${DB}/5432'"

echo "[백업 상태]"
# 각 VM이 남긴 마지막 백업 결과를 읽는다. 백업과 보관 정리가 모두 성공(0)이고,
# 일간 백업은 26시간(하루 + 여유) 안에 끝난 것이어야 한다. 실패한 백업도, 멈춘 백업도 여기서 걸린다.
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o BatchMode=yes)
backup_ok() {
  local ip="$1" file="$2" max_age="$3"
  "${SSH[@]}" "ops@${ip}" "cat /var/lib/ti-backup/${file}" \
    | jq -e --argjson max "${max_age}" \
      '.exit_code == 0 and .retention_exit_code == 0 and (now - .finished_at) < $max'
}
for ip in "${WEB1}" "${WEB2}" "${PG_NODES[@]}" 192.168.80.31 192.168.80.41 192.168.80.51; do
  check "파일 백업 ${ip}" backup_ok "${ip}" file-backup.json 93600
done
# DB 백업은 그 시각의 주 서버에서만 돈다. DB 서버들의 결과 중 가장 최근 것을 본다.
db_backup_ok() {
  local file="$1" max_age="$2" ip
  for ip in "${PG_NODES[@]}"; do
    "${SSH[@]}" "ops@${ip}" "cat /var/lib/ti-backup/${file} 2>/dev/null" || true
  done | jq -s -e --argjson max "${max_age}" \
    'length > 0 and (max_by(.finished_at) | .exit_code == 0 and .retention_exit_code == 0 and (now - .finished_at) < $max)'
}
check "DB 전체 백업(가장 최근)" db_backup_ok pg-backup-full.json 93600
# 변경분 백업은 하루 세 번이지만 02시 전체 백업과 08시 사이가 가장 길다. 새로 만든 환경에는 아직 없을 수 있다.
# 파일이 없는 것(종료 코드 1)과 접속하지 못한 것(255 등)을 가른다. 접속하지 못했으면 실패다.
delta_rc=0
"${SSH[@]}" "ops@${DB}" "test -f /var/lib/ti-backup/pg-backup-delta.json" 2>/dev/null || delta_rc=$?
if [[ "${delta_rc}" -eq 0 ]]; then
  check "DB 변경분 백업 ${DB}" backup_ok "${DB}" pg-backup-delta.json 93600
elif [[ "${delta_rc}" -eq 1 ]]; then
  echo "  없음  DB 변경분 백업(아직 실행된 적 없음)"
else
  echo "  실패  DB 변경분 백업 ${DB}(DB 서버에 접속하지 못했다)"
  fail=1
fi

echo "[관측 스택]"
OBS="192.168.80.41"
# 수집 대상이 하나라도 내려가 있으면 실패다. 대상 수가 0이어도(수집 자체가 안 됨) 실패다.
# make up 직후에는 마지막에 설치된 수집기가 아직 수집되지 않았을 수 있어 최대 60초 기다린다.
check_wait "지표 수집 대상 전부 up" 12 bash -c "curl -sf --max-time 5 'http://${OBS}:8428/api/v1/query' --data-urlencode 'query=count(up == 1) and on() (count(up == 0) or vector(0)) == 0' | jq -e '.data.result | length == 1'"
check "알림 규칙 평가기와 Alertmanager" bash -c "curl -sf --max-time 5 'http://${OBS}:8428/api/v1/query' --data-urlencode 'query=sum(up{job=~\"vmalert|alertmanager\"})' | jq -e '.data.result[0].value[1] == \"2\"'"
check "로그 저장소 상태 green" bash -c "curl -sf --max-time 5 http://${OBS}:9200/_cluster/health | jq -e '.status == \"green\"'"
# 저장소가 떠 있는 것과 로그가 들어오는 것은 다르다. 최근 5분 안에 들어온 문서가 있어야 한다.
check "최근 5분 안에 들어온 로그 있음" bash -c "curl -sf --max-time 5 'http://${OBS}:9200/ti-*/_count?q=@timestamp:%5Bnow-5m%20TO%20now%5D' | jq -e '.count > 0'"
check "Grafana" bash -c "curl -sf --max-time 5 http://${OBS}:3000/api/health | jq -e '.database == \"ok\"'"

if [[ "${fail}" -ne 0 ]]; then
  echo "결과: 실패 항목 있음"
  exit 1
fi
echo "결과: 전부 통과"
