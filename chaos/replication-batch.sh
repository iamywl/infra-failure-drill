#!/usr/bin/env bash
# 9단계 실험 T2~T5를 차례로 한 번씩 돌린다. 하나가 실패해도 다음으로 넘어간다. 겹치면 측정이 흐트러지므로 동시에 돌리지 않는다.
#   chaos/replication-batch.sh 2>&1 | tee docs/reports/replication/batch-<시각>.log
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
runs=(
  "T2|SYNC=async|primary-crash"
  "T2|SYNC=sync|primary-crash"
  "T2|SYNC=async TTL=10|primary-crash"
  "T3|SYNC=sync|replica-crash"
  "T3|SYNC=strict|replica-crash"
  "T4|SYNC=async|partition"
  "T4|SYNC=async|patroni-freeze"
  "T5|SYNC=async TTL=10 LOSS=40|flaky"
  "T5|SYNC=async TTL=30 LOSS=40|flaky"
)
for r in "${runs[@]}"; do
  IFS='|' read -r tag envs mode <<< "${r}"
  echo "===== ${tag} ${envs} ${mode} ($(date '+%H:%M:%S'))"
  # shellcheck disable=SC2086
  env ${envs} "${ROOT}/chaos/failover-drill.sh" "${mode}" 2>&1 | grep -v '^Authorized' | tail -n 9
  echo
done
