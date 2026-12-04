#!/usr/bin/env bash
# 복제 장애 실험 T2~T6(9단계). 부하를 건 채로 장애를 내고 손실, 쓰기 중단, 주 서버 수(split-brain), 되붙기를 잰다.
#
#   SYNC=async  chaos/failover-drill.sh primary-crash    # T2+T6: 주 서버 VM 강제 전원 끄기 → 자동 전환 → 다시 켜서 되붙기
#   SYNC=strict chaos/failover-drill.sh replica-crash    # T3: 대기 서버 VM 끄기(DOWN초) → 쓰기가 멈추는가
#   chaos/failover-drill.sh partition                    # T4: 주 서버를 클러스터(etcd, 대기 서버)에서만 끊는다(클라이언트 쪽은 열림)
#   chaos/failover-drill.sh patroni-freeze               # T4 변형: 주 서버의 Patroni만 멈춘다(SIGSTOP). PostgreSQL은 계속 돈다
#   TTL=10 LOSS=40 chaos/failover-drill.sh flaky         # T5: 주 서버에 패킷 손실(LOSS%)을 DOWN초 동안 → 잘못된 전환이 생기는가
#
# 환경 변수
#   SYNC   async(비동기) | sync(동기, 대기 서버가 없으면 비동기로 강등) | strict(동기, 강등 없음 = 대기 서버가 없으면 쓰기 멈춤)
#   TTL    주 서버 임대 시간(초). 10이면 loop_wait 3, retry_timeout 3. 비우면 30(10, 10)
#   DOWN   장애를 유지하는 시간(초, 기본 60). RATE(초당 주문, 기본 20). WARMUP(30). COOLDOWN(장애를 푼 뒤 부하 유지, 60)
# 결과: docs/reports/replication/<실행 ID>-<모드>/ (loadgen.jsonl, probe.tsv, events.json, result.json, report.md)
# 끝나면(실패해도) 장애를 풀고 운영값(동기 + 강등 허용, TTL 30)으로 되돌린다.
set -euo pipefail

mode="${1:-}"
case "${mode}" in
  primary-crash | replica-crash | partition | patroni-freeze | flaky) ;;
  *) echo "사용법: $0 primary-crash|replica-crash|partition|patroni-freeze|flaky" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "${ROOT}/scripts/lib/pg-primary.sh"
SYNC="${SYNC:-sync}"
TTL="${TTL:-}"
DOWN="${DOWN:-60}"
RATE="${RATE:-20}"
WARMUP="${WARMUP:-30}"
COOLDOWN="${COOLDOWN:-60}"
LOSS="${LOSS:-40}"
LB_IP="192.168.80.51"
OBS_IP="192.168.80.41"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }
now() { date +%s.%N; }
vm_name() { case "$1" in 192.168.80.21) echo ti-db-1 ;; 192.168.80.22) echo ti-db-2 ;; esac; }
virsh_() { sg libvirt -c "virsh $*"; }

run_id="$(date -u +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/replication/${run_id}-${mode}"
mkdir -p "${out}"

primary="$(pg_primary_ip)"
replica="$(pg_replica_ips | head -n 1)"
pctl() { on "$1" "sudo -u postgres patronictl -c /etc/patroni/config.yml ${*:2}"; }
any_db() { pg_primary_ip 2>/dev/null || echo "${PG_NODES[0]}"; }

apply_settings() {
  local ttl="${1}" sync="${2}" lw rt sm strict
  if [[ "${ttl}" == "10" ]]; then lw=3; rt=3; else ttl=30; lw=10; rt=10; fi
  case "${sync}" in
    async) sm=false; strict=false ;;
    sync) sm=true; strict=false ;;
    strict) sm=true; strict=true ;;
  esac
  pctl "$(any_db)" "edit-config --force -s ttl=${ttl} -s loop_wait=${lw} -s retry_timeout=${rt} \
    -s synchronous_mode=${sm} -s synchronous_mode_strict=${strict} -p synchronous_commit=on" >/dev/null
}

heal() {
  # 어떤 모드였든 장애를 푼다. 이미 풀려 있으면 아무것도 하지 않는다.
  local ip
  for ip in "${PG_NODES[@]}"; do
    if [[ "$(virsh_ "domstate $(vm_name "${ip}")" 2>/dev/null)" == "shut off" ]]; then
      virsh_ "start $(vm_name "${ip}")" >/dev/null || true
    fi
  done
  for ip in "${PG_NODES[@]}"; do
    on "${ip}" "sudo iptables -D INPUT -j TI_PART 2>/dev/null; sudo iptables -D OUTPUT -j TI_PART 2>/dev/null; \
      sudo iptables -F TI_PART 2>/dev/null; sudo iptables -X TI_PART 2>/dev/null; \
      sudo tc qdisc del dev eth0 root 2>/dev/null; sudo pkill -CONT -f '^/usr/bin/python3 /usr/bin/patroni'; sudo pkill -CONT -f '^sudo pkill' ; true" 2>/dev/null || true
  done
}

cleanup() {
  if [[ -n "${probe_pid:-}" ]]; then kill "${probe_pid}" 2>/dev/null || true; fi
  if [[ -n "${loadgen_pid:-}" ]]; then kill "${loadgen_pid}" 2>/dev/null || true; fi
  heal
  # 노드가 다 돌아올 때까지 기다린 뒤 설정을 되돌린다
  for _ in $(seq 1 60); do pg_primary_ip >/dev/null 2>&1 && break; sleep 5; done
  # 운영값(동기 + 강등 허용, TTL 30, group_vars의 patroni_*)으로 되돌린다
  apply_settings 30 sync || true
}
trap cleanup EXIT

echo "[1/6] 사전 점검과 설정(SYNC=${SYNC}, TTL=${TTL:-30})"
pctl "${primary}" "list -f json" > "${out}/patroni-before.json"
jq -e '[.[] | select(.State == "streaming")] | length >= 1' "${out}/patroni-before.json" >/dev/null \
  || { echo "streaming 중인 대기 서버가 없다." >&2; exit 1; }
apply_settings "${TTL:-30}" "${SYNC}"
want="async"; [[ "${SYNC}" != "async" ]] && want="sync"
for _ in $(seq 1 30); do
  got="$(on "${primary}" "sudo -u postgres psql -X -At -c \"SELECT coalesce(max(sync_state), 'none') FROM pg_stat_replication\"")"
  [[ "${got}" == "${want}" ]] && break
  sleep 2
done
pctl "${primary}" "show-config" > "${out}/patroni-config.txt"
echo "  주 서버 ${primary}, 대기 서버 ${replica}, sync_state=${got}"

echo "[2/6] 관찰 시작(로드밸런서 VM에서 0.5초마다 /primary와 HAProxy 상태)"
# 함수(on)를 백그라운드로 돌리면 $!가 서브셸을 가리켜 끝낼 때 ssh가 남는다. ssh를 직접 띄운다.
# shellcheck disable=SC2029
ssh "${SSH_OPTS[@]}" "ops@${LB_IP}" "while :; do
  t=\$(date +%s.%N)
  a=\$(curl -s -o /dev/null -w '%{http_code}' --max-time 0.4 http://${PG_NODES[0]}:8008/primary)
  b=\$(curl -s -o /dev/null -w '%{http_code}' --max-time 0.4 http://${PG_NODES[1]}:8008/primary)
  h=\$(echo 'show servers state postgres' | sudo socat stdio /run/haproxy/admin.sock | awk 'NR>2 && NF {printf \"%s=%s \", \$4, \$6}')
  echo \"\${t}	\${a}	\${b}	\${h}\"
  sleep 0.5
done" > "${out}/probe.tsv" 2>/dev/null &
probe_pid=$!

echo "[3/6] 부하 시작(초당 ${RATE}건, 로드밸런서 경유) 후 ${WARMUP}초"
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" \
  --targets "http://${LB_IP}" > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
sleep "${WARMUP}"

echo "[4/6] 장애: ${mode} (${DOWN}초)"
case "${mode}" in
  primary-crash)
    t_fault="$(now)"; virsh_ "destroy $(vm_name "${primary}")" >/dev/null ;;
  replica-crash)
    t_fault="$(now)"; virsh_ "destroy $(vm_name "${replica}")" >/dev/null ;;
  partition)
    # 주 서버에서 대기 서버와 etcd(관측 서버 포함)로 오가는 것만 막는다. 로드밸런서·웹·호스트(SSH)와는 계속 통한다.
    t_fault="$(on "${primary}" "sudo iptables -N TI_PART && \
      sudo iptables -A TI_PART -s ${replica} -j DROP && sudo iptables -A TI_PART -d ${replica} -j DROP && \
      sudo iptables -A TI_PART -s ${OBS_IP} -p tcp --dport 2379:2380 -j DROP && sudo iptables -A TI_PART -d ${OBS_IP} -p tcp --dport 2379:2380 -j DROP && \
      sudo iptables -A TI_PART -s ${OBS_IP} -p tcp --sport 2379:2380 -j DROP && sudo iptables -A TI_PART -d ${OBS_IP} -p tcp --sport 2379:2380 -j DROP && \
      date +%s.%N && sudo iptables -I INPUT -j TI_PART && sudo iptables -I OUTPUT -j TI_PART")" ;;
  patroni-freeze)
    # 패턴을 명령 맨 앞(^/usr/bin/python3)에 묶는다. 'bin/patroni'만 쓰면 sudo pkill 자신의 명령줄도 맞아 자기를 멈춘다
    # (9단계 첫 실행에서 그래서 장애가 60초가 아니라 16분 이어졌다).
    t_fault="$(on "${primary}" "date +%s.%N; sudo pkill -STOP -f '^/usr/bin/python3 /usr/bin/patroni'")" ;;
  flaky)
    t_fault="$(on "${primary}" "date +%s.%N; sudo tc qdisc replace dev eth0 root netem loss ${LOSS}%")" ;;
esac
t_fault="$(head -n 1 <<< "${t_fault}")"
sleep "${DOWN}"

echo "[5/6] 장애 풀기와 회복 관찰(${COOLDOWN}초)"
t_heal="$(now)"
heal
# 꺼졌던 VM이 다시 대기 서버로 붙을 때까지(최대 10분)
t_rejoin=""
for _ in $(seq 1 600); do
  st="$(pctl "$(any_db)" "list -f json" 2>/dev/null | jq -r '[.[] | select(.Role != "Leader" and .State == "streaming")] | length' || echo 0)"
  if [[ "${st}" -ge 1 ]]; then t_rejoin="$(now)"; break; fi
  sleep 1
done
sleep "${COOLDOWN}"
kill -TERM "${loadgen_pid}"; wait "${loadgen_pid}" || true
kill "${probe_pid}" 2>/dev/null || true
loadgen_pid=""; probe_pid=""

echo "[6/6] 남은 주문 확인과 분석"
final_primary="$(pg_primary_ip)"
pctl "${final_primary}" "list -f json" > "${out}/patroni-after.json"
on "${final_primary}" "sudo -u postgres psql -X -At -d orders -c \"SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'\"" \
  > "${out}/present-items.txt"
# 되붙을 때 pg_rewind를 썼는지(옛 주 서버의 Patroni 로그)
for ip in "${PG_NODES[@]}"; do
  on "${ip}" "sudo journalctl -u patroni --since '@${t_fault%.*}' --no-pager | grep -E 'pg_rewind|rewind|reinitializ|demot|promot|acquir|lock' | cut -c1-220" \
    > "${out}/patroni-log-$(vm_name "${ip}").txt" 2>/dev/null || true
done
# 주 서버가 동시에 둘(로드밸런서가 둘 다 살아 있다고 본 표본)
dual="$(awk -F'\t' '$2 == 200 && $3 == 200' "${out}/probe.tsv" | wc -l)"
dual_lb="$(grep -c 'ti-db-1=2 .*ti-db-2=2\|ti-db-2=2 .*ti-db-1=2' "${out}/probe.tsv" || true)"
# 장애 뒤 처음으로 다른 노드가 /primary 200을 준 시각
t_new_primary="$(awk -F'\t' -v t="${t_fault}" -v p="${primary}" -v n0="${PG_NODES[0]}" \
  '$1 > t && ((p == n0 && $3 == 200) || (p != n0 && $2 == 200)) {print $1; exit}' "${out}/probe.tsv")"
jq -n --arg mode "${mode}" --arg run_id "${run_id}" --argjson t_fault "${t_fault}" --argjson t_heal "${t_heal}" \
  --argjson t_rejoin "${t_rejoin:-null}" --argjson t_new_primary "${t_new_primary:-null}" \
  --arg sync "${SYNC}" --arg ttl "${TTL:-30}" --argjson down "${DOWN}" --argjson rate "${RATE}" --arg loss "${LOSS}" \
  --arg old "$(vm_name "${primary}")" --arg final "$(vm_name "${final_primary}")" \
  --argjson dual "${dual}" --argjson dual_lb "${dual_lb}" \
  '{mode: $mode, run_id: $run_id, t_fault: $t_fault, t_new_primary: $t_new_primary, t_heal: $t_heal, t_rejoin: $t_rejoin,
    conditions: {sync: $sync, ttl: ($ttl | tonumber), down_s: $down, rate: $rate, loss_pct: (if $mode == "flaky" then ($loss | tonumber) else null end),
                 old_primary: $old, final_primary: $final},
    split_brain_samples: {both_primary_api: $dual, both_up_in_haproxy: $dual_lb}}' > "${out}/events.json"
python3 "${ROOT}/chaos/replication_analyze.py" --dir "${out}"
echo "  /primary가 둘 다 200인 표본: ${dual}, HAProxy가 둘 다 살아 있다고 본 표본: ${dual_lb}"
echo "결과: ${out}"
