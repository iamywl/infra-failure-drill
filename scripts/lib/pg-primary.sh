# shellcheck shell=bash
# 지금 주 서버인 DB의 IP를 찾는다(9단계). 스크립트가 DB 주소를 하드코딩하던 것을 대신한다.
# 각 DB 서버 안에서 Patroni REST의 /primary를 물어본다(8008은 호스트에 열려 있지 않다). 200이면 주 서버다.
#   . scripts/lib/pg-primary.sh; DB_IP="$(pg_primary_ip)"
read -r -a PG_NODES <<< "${PG_NODES:-192.168.80.21 192.168.80.22}"

pg_primary_ip() {
  local ip code
  for ip in "${PG_NODES[@]}"; do
    code="$(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" \
      -o ConnectTimeout=5 -o LogLevel=ERROR "ops@${ip}" \
      "curl -s -o /dev/null -w '%{http_code}' --max-time 2 http://127.0.0.1:8008/primary" 2>/dev/null || true)"
    if [[ "${code}" == "200" ]]; then
      echo "${ip}"
      return 0
    fi
  done
  echo "주 서버를 찾지 못했다(${PG_NODES[*]})" >&2
  return 1
}

# 대기 서버 IP 목록(주 서버가 아닌 DB 서버)
pg_replica_ips() {
  local primary ip
  primary="$(pg_primary_ip)" || return 1
  for ip in "${PG_NODES[@]}"; do
    # `[[ ]] && echo`로 쓰면 마지막 노드가 주 서버일 때 함수가 1로 끝나 set -e 스크립트가 말없이 멈춘다(9단계에서 겪음).
    if [[ "${ip}" != "${primary}" ]]; then
      echo "${ip}"
    fi
  done
  return 0
}
