#!/usr/bin/env bash
# 운영 DB의 orders 테이블을 목표 크기(GB)까지 합성 주문으로 채운다(9단계, 데이터 규모 실험).
#
#   scripts/seed-orders.sh 5        # orders(색인 포함)가 5GB가 될 때까지
#
# - 행 형식은 앱과 같다. checksum = sha256("<item>|<qty>")라 복원 검증의 행 무결성 검사를 그대로 통과한다.
#   created_by = 'seed', 생성 시각은 지난 1년에 흩어 둔다(시각 색인이 실제처럼 흩어진다).
# - 묶음(BATCH행)마다 주 서버의 보관 대기 WAL 수를 보고, MAX_READY개를 넘으면 줄 때까지 기다린다.
#   WAL이 저장소에 올라가는 속도보다 빨리 만들면 그동안 디스크를 잃었을 때의 손실(RPO)이 커진다.
# - 크기와 진행은 docs/reports/replication/seed-<시각>.jsonl에 남긴다.
set -euo pipefail

target_gb="${1:?사용법: $0 <목표 GB>}"
BATCH="${BATCH:-1000000}"
MAX_READY="${MAX_READY:-32}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "${ROOT}/scripts/lib/pg-primary.sh"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
DB="$(pg_primary_ip)"
psql_db() { ssh "${SSH_OPTS[@]}" "ops@${DB}" "sudo -u postgres psql -X -q -At -v ON_ERROR_STOP=1 -d orders" ; }

run="$(date -u +%Y%m%d%H%M%S)"
log="${ROOT}/docs/reports/replication/seed-${run}.jsonl"
target_bytes="$(python3 -c "print(int(float('${target_gb}') * 1024**3))")"
echo "주 서버 ${DB}, 목표 ${target_gb}GB(${target_bytes}B), 묶음 ${BATCH}행, 보관 대기 상한 ${MAX_READY}"

batch=0
while :; do
  size="$(echo "SELECT pg_total_relation_size('orders')" | psql_db)"
  if (( size >= target_bytes )); then
    echo "목표 도달: $(numfmt --to=iec "${size}")"
    break
  fi
  # 보관이 밀려 있으면 기다린다.
  while :; do
    ready="$(echo "SELECT count(*) FROM pg_ls_archive_statusdir() WHERE name LIKE '%.ready'" | psql_db)"
    (( ready <= MAX_READY )) && break
    sleep 5
  done
  t0="$(date +%s.%N)"
  psql_db <<SQL
INSERT INTO orders (item, qty, checksum, created_by, created_at)
SELECT 'seed-${run}-${batch}-' || g, (g % 9) + 1,
       encode(sha256(convert_to('seed-${run}-${batch}-' || g || '|' || ((g % 9) + 1)::text, 'UTF8')), 'hex'),
       'seed', now() - make_interval(secs => (random() * 31536000)::int)
FROM generate_series(1, ${BATCH}) AS g;
SQL
  t1="$(date +%s.%N)"
  printf '{"batch": %d, "t": %.3f, "seconds": %.3f, "size_before": %d, "ready_before": %d}\n' \
    "${batch}" "${t1}" "$(echo "${t1} - ${t0}" | bc)" "${size}" "${ready}" >> "${log}"
  echo "  묶음 ${batch}: $(numfmt --to=iec "${size}") → +${BATCH}행 ($(echo "${t1} - ${t0}" | bc | cut -c1-5)초, 보관 대기 ${ready})"
  batch=$((batch + 1))
done
echo "VACUUM ANALYZE orders" | psql_db
echo "기록: ${log}"
