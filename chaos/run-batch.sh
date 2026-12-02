#!/usr/bin/env bash
# 같은 시나리오를 여러 번 실행한다. 장애 전 부하 시간을 매번 무작위로 바꿔서,
# 장애 시점이 WAL 보관 주기의 여러 위치에 걸리게 한다.
#
#   chaos/run-batch.sh disk-loss 5
#   WARMUP_SPAN=60 chaos/run-batch.sh disk-loss 4    # 보관 주기가 60초일 때
set -euo pipefail

scenario="${1:?사용법: run-batch.sh <시나리오> <횟수>}"
count="${2:?사용법: run-batch.sh <시나리오> <횟수>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for i in $(seq 1 "${count}"); do
  # 부하 시간을 WARMUP_MIN에서 WARMUP_MIN+WARMUP_SPAN 사이에서 무작위로 고른다.
  # 범위(SPAN)는 WAL 보관 주기보다 길게 잡아야 주기 전체에 고르게 걸린다.
  warmup="$(python3 -c "import random; print(round(${WARMUP_MIN:-40} + random.random() * ${WARMUP_SPAN:-20}, 1))")"
  echo "===== ${scenario} ${i}/${count} (장애 전 부하 ${warmup}초) ====="
  WARMUP="${warmup}" "${ROOT}/chaos/run-scenario.sh" "${scenario}" | grep -E "손실|측정|실패했다|정상이 아니다" || true
done
python3 "${ROOT}/chaos/summarize.py"
