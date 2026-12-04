#!/usr/bin/env bash
# 복제·전환 실험(9단계). 부하를 건 채로 주 서버에 사건을 일으키고, 손실과 쓰기 중단 시간을 잰다.
#
#   chaos/replication-drill.sh switchover   # 계획된 전환: 주 서버 → 대기 서버(patronictl switchover)
#
# 환경 변수: WARMUP(사건 전 부하 시간, 기본 30초), COOLDOWN(사건 뒤 부하 시간, 기본 40초), RATE(초당 주문 수, 기본 20)
# 결과: docs/reports/replication/<실행 ID>-<모드>/ (loadgen.jsonl, events.json, patroni-*.json, result.json, report.md)
set -euo pipefail

mode="${1:-}"
case "${mode}" in
  switchover) ;;
  *) echo "사용법: $0 switchover" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "${ROOT}/scripts/lib/pg-primary.sh"
WARMUP="${WARMUP:-30}"
COOLDOWN="${COOLDOWN:-40}"
RATE="${RATE:-20}"
LB="http://192.168.80.51"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
# 원격 명령은 호출하는 쪽에서 완성된 문자열로 넘긴다(클라이언트 쪽 확장이 의도다).
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }
patronictl_on() { on "$1" "sudo -u postgres patronictl -c /etc/patroni/config.yml $2"; }
now() { date +%s.%N; }

run_id="$(date -u +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/replication/${run_id}-${mode}"
mkdir -p "${out}"

echo "[1/5] 사전 점검"
primary="$(pg_primary_ip)"
replica="$(pg_replica_ips | head -n 1)"
patronictl_on "${primary}" "list -f json" > "${out}/patroni-before.json"
jq -e '[.[] | select(.State == "streaming")] | length >= 1' "${out}/patroni-before.json" >/dev/null \
  || { echo "streaming 중인 대기 서버가 없다. 시작하지 않는다." >&2; exit 1; }
leader_name="$(jq -r '.[] | select(.Role == "Leader") | .Member' "${out}/patroni-before.json")"
candidate_name="$(jq -r --arg ip "${replica}" '.[] | select(.Host == $ip) | .Member' "${out}/patroni-before.json")"
sync_mode="$(patronictl_on "${primary}" "show-config" | awk '/^synchronous_mode:/ {print $2}')"
echo "  주 서버 ${leader_name}(${primary}) → 후보 ${candidate_name}(${replica}), synchronous_mode=${sync_mode}"

echo "[2/5] 부하 시작(초당 ${RATE}건, 로드밸런서 경유) 후 ${WARMUP}초"
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" \
  --targets "${LB}" > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
trap 'kill "${loadgen_pid}" 2>/dev/null || true' EXIT
sleep "${WARMUP}"

echo "[3/5] 사건: ${mode}"
t_fault="$(now)"
case "${mode}" in
  switchover)
    patronictl_on "${primary}" "switchover --leader ${leader_name} --candidate ${candidate_name} --force" \
      > "${out}/action.txt" 2>&1
    ;;
esac
t_action_done="$(now)"
# 새 주 서버가 /primary에 200을 줄 때까지(최대 120초)
t_new_primary=""
for _ in $(seq 1 240); do
  if [[ "$(on "${replica}" "curl -s -o /dev/null -w '%{http_code}' --max-time 1 http://127.0.0.1:8008/primary")" == "200" ]]; then
    t_new_primary="$(now)"; break
  fi
  sleep 0.5
done

echo "[4/5] 사건 뒤 ${COOLDOWN}초 부하 유지"
sleep "${COOLDOWN}"
kill -TERM "${loadgen_pid}"; wait "${loadgen_pid}" || true
trap - EXIT

echo "[5/5] 남은 주문 확인과 분석"
new_primary="$(pg_primary_ip)"
patronictl_on "${new_primary}" "list -f json" > "${out}/patroni-after.json"
on "${new_primary}" "sudo -u postgres psql -X -At -d orders -c \"SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'\"" \
  > "${out}/present-items.txt"
jq -n --arg mode "${mode}" --arg run_id "${run_id}" \
  --argjson t_fault "${t_fault}" --argjson t_action_done "${t_action_done}" \
  --argjson t_new_primary "${t_new_primary:-null}" \
  --arg old "${leader_name}" --arg new "${candidate_name}" --arg sync "${sync_mode}" --argjson rate "${RATE}" \
  '{mode: $mode, run_id: $run_id, t_fault: $t_fault, t_action_done: $t_action_done, t_new_primary: $t_new_primary,
    conditions: {old_primary: $old, candidate: $new, synchronous_mode: $sync, rate: $rate}}' > "${out}/events.json"
python3 "${ROOT}/chaos/replication_analyze.py" --dir "${out}"
echo "결과: ${out}"
