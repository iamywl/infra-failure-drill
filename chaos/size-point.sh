#!/usr/bin/env bash
# 데이터 크기 한 지점에서 복구 관련 시간을 잰다(9단계, 크기별 RTO 곡선).
#
#   chaos/size-point.sh 1gb      # 지금 크기에서 측정하고 docs/reports/replication/size-curve/1gb.json에 남긴다
#
# 재는 것: (1) 전체 백업 시간과 압축 크기 (2) 격리 VM 복원 검증의 단계별 시간(make restore-verify)
#          (3) 대기 서버를 처음부터 다시 복제하는 시간(patronictl reinit) (4) 계획된 전환의 쓰기 중단(replication-drill.sh)
#          (5) 호스트 디스크와 Ceph 사용량
# 측정은 한 번에 하나씩 차례로 한다(호스트 6코어. 겹치면 값이 흐트러진다).
set -euo pipefail

label="${1:?사용법: $0 <이름, 예: 1gb>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "${ROOT}/scripts/lib/pg-primary.sh"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
# 원격 명령은 완성된 문자열로 넘긴다.
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }
now() { date +%s.%N; }
out_dir="${ROOT}/docs/reports/replication/size-curve"
mkdir -p "${out_dir}"
out="${out_dir}/${label}.json"
tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

primary="$(pg_primary_ip)"
replica="$(pg_replica_ips | head -n 1)"
replica_name="$(on "${primary}" "sudo -u postgres patronictl -c /etc/patroni/config.yml list -f json" \
  | jq -r --arg ip "${replica}" '.[] | select(.Host == $ip) | .Member')"
echo "[${label}] 주 서버 ${primary}, 대기 서버 ${replica_name}(${replica})"

echo "[1/5] 크기"
on "${primary}" "sudo -u postgres psql -X -At -d orders -c \"SELECT json_build_object('orders_bytes', pg_total_relation_size('orders'), 'db_bytes', pg_database_size('orders'), 'rows', (SELECT reltuples::bigint FROM pg_class WHERE relname = 'orders'))\"" > "${tmp}/size.json"
cat "${tmp}/size.json"

echo "[2/5] 전체 백업"
t0="$(now)"
on "${primary}" "sudo systemctl start ti-pg-backup@full"
t1="$(now)"
on "${primary}" "sudo cat /var/lib/ti-backup/pg-backup-full.json" > "${tmp}/backup.json"
on "${primary}" "sudo -u postgres walg backup-list --detail --json 2>/dev/null" | jq '.[-1]' > "${tmp}/backup-detail.json"
jq -c '{exit_code, duration_seconds, latest_backup}' "${tmp}/backup.json"

echo "[3/5] 격리 VM 복원 검증"
make -C "${ROOT}" restore-verify > "${tmp}/restore.log" 2>&1 || true
rv="$(printf '%s\n' "${ROOT}"/docs/reports/restore-verify/2*.json | sort | tail -n 1)"
jq -c '{run_id, passed: ([.checks[]? | .actual == .expected] | all), timings_seconds}' "${rv}" | tee "${tmp}/restore.json"

echo "[4/5] 대기 서버 다시 복제(reinit)"
t2="$(now)"
on "${primary}" "sudo -u postgres patronictl -c /etc/patroni/config.yml reinit ti-pg ${replica_name} --force --wait" > "${tmp}/reinit.txt" 2>&1 || true
# reinit이 끝나도 streaming이 될 때까지 기다린다
for _ in $(seq 1 1440); do
  st="$(on "${primary}" "sudo -u postgres patronictl -c /etc/patroni/config.yml list -f json" | jq -r --arg n "${replica_name}" '.[] | select(.Member == $n) | .State')"
  [[ "${st}" == "streaming" ]] && break
  sleep 5
done
t3="$(now)"
echo "  ${replica_name}: ${st}, $(echo "${t3} - ${t2}" | bc | cut -c1-6)초"

echo "[5/5] 계획된 전환과 디스크 사용량"
WARMUP=20 COOLDOWN=30 "${ROOT}/chaos/replication-drill.sh" switchover > "${tmp}/switchover.log" 2>&1 || true
sw="$(printf '%s\n' "${ROOT}"/docs/reports/replication/*-switchover | sort | tail -n 1)"
host_used="$(df -B1 --output=used / | tail -n 1 | tr -d ' ')"
host_size="$(df -B1 --output=size / | tail -n 1 | tr -d ' ')"
ceph_raw_used="$(on 192.168.80.31 "sudo ceph df -f json" | jq '.stats.total_used_raw_bytes')"
ceph_data_stored="$(on 192.168.80.31 "sudo ceph df -f json" | jq '.pools[] | select(.name == "default.rgw.buckets.data") | .stats.stored')"

jq -n --arg label "${label}" --slurpfile size "${tmp}/size.json" --slurpfile backup "${tmp}/backup.json" \
  --slurpfile detail "${tmp}/backup-detail.json" --slurpfile restore "${tmp}/restore.json" \
  --slurpfile sw "${sw}/result.json" \
  --argjson backup_wall "$(echo "${t1} - ${t0}" | bc)" --argjson reinit_seconds "$(echo "${t3} - ${t2}" | bc)" \
  --arg reinit_state "${st}" --argjson host_used "${host_used}" --argjson host_size "${host_size}" \
  --argjson ceph_raw_used "${ceph_raw_used}" --argjson ceph_data_stored "${ceph_data_stored}" \
  '{label: $label, measured_at: (now | todate), size: $size[0],
    backup: {duration_seconds: $backup[0].duration_seconds, exit_code: $backup[0].exit_code, wall_seconds: $backup_wall,
             name: $backup[0].latest_backup, compressed_size: $detail[0].compressed_size, uncompressed_size: $detail[0].uncompressed_size},
    restore_verify: $restore[0],
    reinit: {seconds: $reinit_seconds, final_state: $reinit_state},
    switchover: {run_id: $sw[0].run_id, lost: $sw[0].lost, write_outage_seconds: $sw[0].write_outage_seconds,
                 latency_ms_before: $sw[0].latency_ms_before},
    disk: {host_used_bytes: $host_used, host_size_bytes: $host_size, host_used_ratio: ($host_used / $host_size),
           ceph_raw_used_bytes: $ceph_raw_used, ceph_backup_stored_bytes: $ceph_data_stored}}' > "${out}"
jq . "${out}"
