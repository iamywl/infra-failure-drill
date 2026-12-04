#!/usr/bin/env bash
# T1 쓰기 비용(9단계). 복제 방식 × DB 서버 사이 지연마다 주 서버의 커밋 지연과 처리량을 잰다.
#
#   chaos/write-cost.sh                       # 전체 조합(방식 3 × 지연 3)
#   MODES="async sync" DELAYS="0 5" chaos/write-cost.sh
#
# 방식: async(비동기), sync(동기, synchronous_commit=on: 대기 서버가 WAL을 디스크에 쓸 때까지 기다림),
#       remote_apply(대기 서버가 재생까지 마칠 때까지 기다림 — 대기 서버에서 바로 읽어도 보임)
# 지연: 두 DB VM의 eth0 송신에 netem 지연(ms)을 건다. 서로 오가는 왕복 시간은 지연 × 2만큼 는다.
#       같은 호스트의 VM끼리라 그대로 두면 왕복이 0.2ms 안팎이어서 "동기 복제도 공짜"처럼 보인다. 다른 건물을 흉내 낸다.
# 재는 법: 주 서버 안에서 pgbench(유닉스 소켓, 4 클라이언트, DURATION초)로 작은 INSERT를 계속한다. 앱·로드밸런서를 빼고
#          커밋만 본다. 트랜잭션마다 지연을 기록해 p50/p99를 낸다. 대상은 별도 DB(bench)라 주문 데이터에 섞이지 않는다.
# 끝나면(실패해도) netem을 지우고 운영값(동기)으로 되돌린다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "${ROOT}/scripts/lib/pg-primary.sh"
MODES="${MODES:-async sync remote_apply}"
DELAYS="${DELAYS:-0 5 20}"
DURATION="${DURATION:-30}"
CLIENTS="${CLIENTS:-4}"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }
pctl() { on "${primary}" "sudo -u postgres patronictl -c /etc/patroni/config.yml $*"; }

run_id="$(date -u +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/replication/${run_id}-write-cost"
mkdir -p "${out}"
primary="$(pg_primary_ip)"

set_delay() {
  local d="$1" ip
  for ip in "${PG_NODES[@]}"; do
    if [[ "${d}" == "0" ]]; then
      on "${ip}" "sudo tc qdisc del dev eth0 root 2>/dev/null || true"
    else
      on "${ip}" "sudo tc qdisc replace dev eth0 root netem delay ${d}ms"
    fi
  done
}

set_mode() {
  local m="$1"
  case "${m}" in
    async) pctl "edit-config --force -s synchronous_mode=false -p synchronous_commit=on" >/dev/null ;;
    sync) pctl "edit-config --force -s synchronous_mode=true -p synchronous_commit=on" >/dev/null ;;
    remote_apply) pctl "edit-config --force -s synchronous_mode=true -p synchronous_commit=remote_apply" >/dev/null ;;
  esac
  # Patroni가 반영할 때까지(다음 주기, 최대 loop_wait) 기다린다. 동기면 대기 서버가 Sync Standby로 보여야 한다.
  local want="async"; [[ "${m}" != "async" ]] && want="sync"
  for _ in $(seq 1 60); do
    got="$(on "${primary}" "sudo -u postgres psql -X -At -c \"SELECT coalesce(max(sync_state), 'none') FROM pg_stat_replication\"")"
    sc="$(on "${primary}" "sudo -u postgres psql -X -At -c 'SHOW synchronous_commit'")"
    want_sc="on"; [[ "${m}" == "remote_apply" ]] && want_sc="remote_apply"
    if [[ "${got}" == "${want}" && "${sc}" == "${want_sc}" ]]; then return 0; fi
    sleep 2
  done
  echo "방식 ${m}이 반영되지 않았다(sync_state=${got}, synchronous_commit=${sc})" >&2
  return 1
}

cleanup() {
  set_delay 0 || true
  set_mode sync || true
}
trap cleanup EXIT

echo "준비: 측정용 DB(bench)와 테이블"
on "${primary}" "sudo -u postgres psql -X -q -c 'CREATE DATABASE bench' 2>/dev/null || true"
on "${primary}" "sudo -u postgres psql -X -q -d bench -c 'CREATE TABLE IF NOT EXISTS t (id bigserial PRIMARY KEY, v text, at timestamptz DEFAULT now())'"
on "${primary}" "echo 'INSERT INTO t (v) VALUES (md5(random()::text));' | sudo -u postgres tee /tmp/ti-bench.sql >/dev/null"

for mode in ${MODES}; do
  set_mode "${mode}"
  for delay in ${DELAYS}; do
    set_delay "${delay}"
    # 실제 왕복 시간(주 서버 → 대기 서버)을 함께 남긴다
    replica="$(pg_replica_ips | head -n 1)"
    rtt="$(on "${primary}" "ping -c 5 -q ${replica} | awk -F/ '/rtt/ {print \$5}'")"
    echo "[${mode}, 지연 ${delay}ms, 왕복 ${rtt}ms] pgbench ${DURATION}초"
    res="$(on "${primary}" "cd /tmp && sudo rm -f /tmp/pgb* && sudo -u postgres pgbench -n -c ${CLIENTS} -j 2 -T ${DURATION} -f /tmp/ti-bench.sql -l --log-prefix=/tmp/pgb bench 2>/dev/null | grep -E 'tps|latency average' ; \
      sudo sh -c 'cat /tmp/pgb*' | awk '{print \$3/1000}' | sort -n | awk '{a[NR]=\$1} END {printf \"p50=%.3f p99=%.3f n=%d\n\", a[int(NR*0.5)], a[int(NR*0.99)], NR}'")"
    tps="$(echo "${res}" | awk '/^tps/ {print $3; exit}')"
    p50="$(echo "${res}" | sed -n 's/.*p50=\([0-9.]*\).*/\1/p')"
    p99="$(echo "${res}" | sed -n 's/.*p99=\([0-9.]*\).*/\1/p')"
    n="$(echo "${res}" | sed -n 's/.*n=\([0-9]*\).*/\1/p')"
    echo "  tps=${tps} p50=${p50}ms p99=${p99}ms (n=${n})"
    jq -nc --arg mode "${mode}" --argjson delay "${delay}" --arg rtt "${rtt}" --arg tps "${tps}" \
      --arg p50 "${p50}" --arg p99 "${p99}" --arg n "${n}" --argjson clients "${CLIENTS}" --argjson dur "${DURATION}" \
      '{mode: $mode, delay_ms: $delay, rtt_ms: ($rtt | tonumber? // null), tps: ($tps | tonumber), p50_ms: ($p50 | tonumber),
        p99_ms: ($p99 | tonumber), transactions: ($n | tonumber), clients: $clients, duration_s: $dur}' >> "${out}/results.jsonl"
  done
done
set_delay 0
echo "결과: ${out}/results.jsonl"
