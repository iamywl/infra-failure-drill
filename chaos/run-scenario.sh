#!/usr/bin/env bash
# 장애 주입 시나리오 실행기. 부하를 건 채로 운영 DB에 장애를 내고, 복구한 뒤 손실과 중단 시간을 잰다.
#
#   chaos/run-scenario.sh disk-loss           # 데이터 디스크를 통째로 잃는다 → 최신 시점으로 복구
#   chaos/run-scenario.sh accidental-delete   # 주문을 전부 지운다 → 삭제 직전 시점으로 복구
#
# 환경 변수: WARMUP(장애 전 부하 시간, 기본 75초), RATE(초당 주문 수, 기본 5)
#
# 손실 건수는 장애 시점이 WAL 보관 주기의 어디에 걸리느냐에 따라 달라진다.
# 한 번의 결과로 판단하지 말고 chaos/run-batch.sh로 여러 번 돌려 분포를 본다.
#
# 주의: 운영 DB의 데이터를 실제로 망가뜨린다. 이 실습 환경에서만 쓴다.
set -euo pipefail

scenario="${1:-}"
case "${scenario}" in
  disk-loss | accidental-delete) ;;
  *) echo "사용법: $0 disk-loss|accidental-delete" >&2; exit 2 ;;
esac

# 9단계(2026-12-04)부터 DB는 Patroni 클러스터다. 디스크 손실은 대기 서버로의 자동 전환이 다루므로
# 시점 복구로 재는 이 시나리오는 맞지 않는다(chaos/replication-drill.sh가 다룬다). 데비안 유닛을 죽이는 방식이기도 하다.
if [[ "${scenario}" == "disk-loss" && "${ALLOW_LEGACY_DB:-0}" != "1" ]]; then
  echo "disk-loss는 DB 한 대 구성용이다. 복제 구성에서는 chaos/replication-drill.sh를 쓴다." >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
WEB_IP="192.168.80.11"
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 "ops@${DB_IP}")
WARMUP="${WARMUP:-75}"
RATE="${RATE:-5}"

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/chaos/${run_id}-${scenario}"
mkdir -p "${out}"

now() { date +%s.%N; }
healthy() { curl -sf --max-time 2 "http://${WEB_IP}/healthz" >/dev/null; }

echo "[1/7] 사전 점검"
healthy || { echo "서비스가 이미 비정상이다. 시나리오를 시작하지 않는다." >&2; exit 1; }
"${SSH[@]}" 'sudo -u postgres walg backup-list 2>/dev/null | grep -c base_' > "${out}/backups-before.txt"
echo "  저장소의 백업 $(cat "${out}/backups-before.txt")개"
archive_timeout="$("${SSH[@]}" 'sudo -u postgres psql -X -q -At -c "SHOW archive_timeout"')"
echo "  WAL 보관 주기(archive_timeout) ${archive_timeout}"

echo "[2/7] 부하 시작 (초당 ${RATE}건, 장애 전 ${WARMUP}초)"
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" \
  > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
trap 'kill "${loadgen_pid}" 2>/dev/null || true' EXIT
sleep "${WARMUP}"

echo "[3/7] 장애 주입: ${scenario}"
target_time=""
if [[ "${scenario}" == "disk-loss" ]]; then
  # 프로세스를 강제 종료하고, 디스크를 떼어 낸 뒤 앞부분을 지워 파일시스템을 알아볼 수 없게 만든다.
  # 장애 시각은 DB 서버에서, 종료 명령 바로 앞에서 찍는다. 호스트에서 찍으면 SSH 지연만큼 앞선다.
  t_fault="$("${SSH[@]}" 'date +%s.%N
               sudo systemctl kill -s KILL postgresql@16-main
               sudo umount -l /var/lib/postgresql
               sudo wipefs -a -f /dev/vdb >/dev/null
               sudo dd if=/dev/zero of=/dev/vdb bs=1M count=64 conv=fsync status=none')"
else
  # 삭제 직전의 DB 시각을 복구 목표로 잡는다. 실제 사고라면 로그나 감사 기록에서 찾아야 하는 값이다.
  # 목표 시각과 삭제를 한 번의 접속에서 잇달아 실행한다. 예전에는 따로 접속하고 그 사이에 1초를 쉬어서,
  # 그 1초 동안 응답받은 주문이 삭제 전의 주문인데도 복구에서 빠졌다(12/2 감사).
  # 첫 줄은 장애 시각(DB 서버의 시계), 둘째 줄은 복구 목표 시각이다.
  fault_out="$("${SSH[@]}" "date +%s.%N; sudo -u postgres psql -X -q -At -d orders \
      -c \"SELECT to_char(clock_timestamp() AT TIME ZONE 'utc', 'YYYY-MM-DD\\\"T\\\"HH24:MI:SS.US\\\"Z\\\"')\" \
      -c 'DELETE FROM orders'")"
  t_fault="$(sed -n 1p <<< "${fault_out}")"
  target_time="$(sed -n 2p <<< "${fault_out}")"
  [[ "${target_time}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z$ ]] || { echo "복구 목표 시각을 읽지 못했다: ${fault_out}" >&2; exit 1; }
  echo "  복구 목표 시각(UTC): ${target_time}"
  # 복제는 실수까지 복제한다. 삭제가 대기 서버에도 들어갔는지 남긴다(9단계).
  for rip in $(pg_replica_ips); do
    sleep 2
    rcount="$(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 \
      -o LogLevel=ERROR "ops@${rip}" "sudo -u postgres psql -X -q -At -d orders -c 'SELECT count(*) FROM orders'" || echo "?")"
    echo "  대기 서버 ${rip}의 주문 수: ${rcount}"
    echo "${rip} ${rcount}" >> "${out}/replica-after-delete.txt"
  done
fi

echo "[4/7] 복구"
t_recover_start="$(now)"
extra=(-e "result_file=${out}/restore.json")
[[ -n "${target_time}" ]] && extra+=(-e "target_time=${target_time}")
(cd "${ROOT}/ansible" && ansible-playbook pitr-restore.yml "${extra[@]}") > "${out}/restore.log" 2>&1 \
  || { echo "복구 플레이북이 실패했다. 로그: ${out}/restore.log" >&2; tail -n 30 "${out}/restore.log" >&2; exit 1; }
t_recover_end="$(now)"

echo "[5/7] 서비스 회복 확인"
for _ in $(seq 1 60); do healthy && break; sleep 1; done
healthy || { echo "복구 뒤에도 서비스가 정상이 아니다." >&2; exit 1; }
sleep 15
kill -TERM "${loadgen_pid}"
wait "${loadgen_pid}" || true
trap - EXIT
cat "${out}/loadgen.summary"

echo "[6/7] 분석"
"${SSH[@]}" "sudo -u postgres psql -X -q -At -d orders -c \"SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'\"" \
  > "${out}/present-items.txt"
python3 "${ROOT}/chaos/analyze.py" --scenario "${scenario}" --run-id "${run_id}" --dir "${out}" \
  --t-fault "${t_fault}" --t-recover-start "${t_recover_start}" --t-recover-end "${t_recover_end}" \
  --target-time "${target_time}" --archive-timeout "${archive_timeout}" --warmup "${WARMUP}"

echo "[7/7] 리포트: ${out}/report.md"
