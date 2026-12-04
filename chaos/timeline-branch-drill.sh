#!/usr/bin/env bash
# 시나리오 A: 잘못된 시점으로 한 번 복구한 뒤, 타임라인 분기를 넘어 올바른 시점으로 다시 복구한다.
#
#   chaos/timeline-branch-drill.sh            # 2차 복구에 처음 타임라인을 명시한다(target_timeline=<시작 번호>)
#   chaos/timeline-branch-drill.sh latest     # 대조 실험: 2차 복구에 타임라인을 지정하지 않는다(PostgreSQL 기본값 latest)
#
# 무엇을 망가뜨리는가: 운영 DB(ti-db-1)의 주문 전체를 지우고(DELETE FROM orders), 운영 DB를 두 번 멈추고
# 데이터 디렉터리를 갈아 끼운다(ansible/pitr-restore.yml 두 번). 사용자 요청(로드밸런서)이 두 번 실패한다.
#
# 흐름: 사전 점검(서비스, 시작 타임라인 N, 주문 수) → 부하 → T1 기록 직후 주문 전체 삭제(사고)
#       → 부하 조금 더 → T2 기록(사고 뒤) → 1차 복구를 잘못된 T2로(주문이 빈 채 돌아오고 타임라인 N+1)
#       → 새 타임라인에서 부하로 쓰기 → 2차 복구를 T1으로(타임라인 N을 명시하거나 latest)
#       → 결과 검증(T1 전에 응답받은 주문 중 사라진 것, 타임라인 N+2, wal-verify)
#
# 환경 변수: WARMUP(사고 전 부하 시간, 기본 40초), GAP(사고 → T2, 기본 15초),
#            BRANCH_WRITE(1차 복구 뒤 새 타임라인에서 쓰는 시간, 기본 25초), RATE(초당 주문 수, 기본 5)
#
# 결과: docs/reports/chaos/<실행 ID>-timeline-branch[-latest]/ (result.json, summary.md, 근거 파일). 실행 ID는 호스트 시각(UTC)이다.
#
# 중간에 실패하면: 운영 DB가 주문이 빈 상태로 남을 수 있다. 끝날 때 출력하는 명령(T1과 타임라인을 넣은
# pitr-restore.yml)으로 직접 되돌린다. 1차 복구 전의 데이터 디렉터리는 VM의 main.before-restore-*에 남아 있다.
# 주의: 운영 DB의 데이터를 실제로 지우고 되살린다. 이 실습 환경에서만 쓴다.
set -euo pipefail

mode="${1:-explicit}"
case "${mode}" in
  explicit | latest) ;;
  *) echo "사용법: $0 [explicit|latest]" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
LB="192.168.80.51"
WARMUP="${WARMUP:-40}"
GAP="${GAP:-15}"
BRANCH_WRITE="${BRANCH_WRITE:-25}"
RATE="${RATE:-5}"
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts"
  -o ConnectTimeout=5 -o BatchMode=yes -o LogLevel=ERROR "ops@${DB_IP}")
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
db() { "${SSH[@]}" "$@"; }
psql_q() { db "sudo -u postgres psql -X -q -At -d orders -c \"$1\""; }

run_id="$(date +%Y%m%d-%H%M%S)"
suffix="timeline-branch"
[[ "${mode}" == "latest" ]] && suffix="timeline-branch-latest"
out="${ROOT}/docs/reports/chaos/${run_id}-${suffix}"
mkdir -p "${out}"
events="${out}/events.jsonl"
: > "${events}"

now() { date +%s.%N; }
# 사건 기록: 이름, 호스트 시각(epoch), 덧붙일 값(선택)
mark() { printf '{"event":"%s","t":%s,"value":"%s"}\n' "$1" "${2:-$(now)}" "${3:-}" >> "${events}"; }
healthy() { curl -sf --max-time 2 "http://${LB}/healthz" >/dev/null; }
utc_now_sql="to_char(clock_timestamp() AT TIME ZONE 'utc', 'YYYY-MM-DD\\\"T\\\"HH24:MI:SS.US\\\"Z\\\"')"

# 지금 타임라인을 두 가지로 읽는다. 체크포인트 기록은 승격 직후 잠깐 이전 값일 수 있어,
# 지금 쓰는 WAL 파일 이름의 앞 8자리(타임라인)도 함께 남긴다.
db_state() {
  psql_q "SELECT json_build_object('checkpoint_timeline', (SELECT timeline_id FROM pg_control_checkpoint()), \
'walfile', pg_walfile_name(pg_current_wal_lsn()), 'orders', (SELECT count(*) FROM orders), \
'max_created_at', (SELECT max(created_at) FROM orders))"
}
wal_verify() { db 'sudo -u postgres walg wal-verify integrity timeline 2>&1 | grep -v "Could not parse the timeline Id"'; }
history_files() { db 'sudo -u postgres walg st ls wal_005/ 2>/dev/null | grep -o "[0-9A-F]*\.history[.a-z0-9]*" || true'; }

t1=""
start_tl=""
loadgen_pid=""
finished=0
on_exit() {
  if [[ -n "${loadgen_pid}" ]]; then kill "${loadgen_pid}" 2>/dev/null || true; fi
  if [[ "${finished}" -ne 1 && -n "${t1}" ]]; then
    echo "" >&2
    echo "!! 훈련이 끝나지 않았다. 운영 DB가 사고 뒤 상태일 수 있다. 상태를 확인하고 필요하면 다음으로 되돌린다:" >&2
    echo "   (cd ${ROOT}/ansible && ansible-playbook pitr-restore.yml -e target_time=${t1} -e target_timeline=${start_tl})" >&2
  fi
}
trap on_exit EXIT

echo "[1/9] 사전 점검"
healthy || { echo "서비스가 이미 비정상이다. 시작하지 않는다." >&2; exit 1; }
db_state > "${out}/state-0-before.json"
start_tl="$(python3 -c 'import json,sys; print(int(json.load(open(sys.argv[1]))["walfile"][:8],16))' "${out}/state-0-before.json")"
db 'sudo -u postgres walg backup-list --detail --json 2>/dev/null' > "${out}/backups-0-before.json"
history_files > "${out}/history-0-before.txt"
wal_verify > "${out}/wal-verify-0-before.txt" || true
archive_timeout="$(psql_q "SHOW archive_timeout")"
echo "  시작 타임라인 ${start_tl}, 주문 $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["orders"])' "${out}/state-0-before.json")건, archive_timeout ${archive_timeout}"

echo "[2/9] 부하 시작 (로드밸런서, 초당 ${RATE}건, 사고 전 ${WARMUP}초)"
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" \
  --targets "http://${LB}" > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
mark loadgen_start
sleep "${WARMUP}"

echo "[3/9] 사고: T1을 찍고 바로 주문 전체 삭제"
# T1(DB 시계)과 삭제를 한 접속에서 잇달아 실행한다(run-scenario.sh accidental-delete와 같은 방식).
fault_out="$(db "date +%s.%N; sudo -u postgres psql -X -q -At -d orders \
    -c \"SELECT ${utc_now_sql}\" \
    -c 'WITH d AS (DELETE FROM orders RETURNING 1) SELECT count(*) FROM d'")"
t_fault="$(sed -n 1p <<< "${fault_out}")"
t1="$(sed -n 2p <<< "${fault_out}")"
deleted="$(sed -n 3p <<< "${fault_out}")"
[[ "${t1}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z$ ]] || { echo "T1을 읽지 못했다: ${fault_out}" >&2; exit 1; }
mark fault "${t_fault}" "${t1}"
mark deleted "${t_fault}" "${deleted}"
echo "  T1(UTC) ${t1}, 지운 주문 ${deleted}건"

echo "[4/9] 사고 뒤 부하 ${GAP}초, 그리고 T2 기록"
sleep "${GAP}"
t2="$(psql_q "SELECT ${utc_now_sql}")"
[[ "${t2}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z$ ]] || { echo "T2를 읽지 못했다: ${t2}" >&2; exit 1; }
mark t2 "$(now)" "${t2}"
echo "  T2(UTC) ${t2}  <- 1차 복구에 잘못 쓸 시각(사고 뒤)"

echo "[5/9] 1차 복구: 잘못된 시각 T2로"
t_r1_start="$(now)"
mark r1_start "${t_r1_start}"
(cd "${ROOT}/ansible" && ansible-playbook pitr-restore.yml -e "target_time=${t2}" -e "result_file=${out}/restore-1.json") \
  > "${out}/restore-1.log" 2>&1 \
  || { echo "1차 복구가 실패했다. 로그: ${out}/restore-1.log" >&2; tail -n 30 "${out}/restore-1.log" >&2; exit 1; }
mark r1_end
for _ in $(seq 1 60); do healthy && break; sleep 1; done
db_state > "${out}/state-1-after-first.json"
# 1차 복구 직후 남아 있는 이번 부하의 주문(T1 전에 응답받은 것이 하나라도 있으면 사고 전 데이터가 살아 있는 것)
psql_q "SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'" > "${out}/present-1-after-first.txt"
psql_q "SELECT count(*) FROM orders WHERE created_at <= '${t1}'::timestamptz" > "${out}/orders-before-t1-after-first.txt"
history_files > "${out}/history-1-after-first.txt"
wal_verify > "${out}/wal-verify-1-after-first.txt" || true
echo "  1차 뒤: $(cat "${out}/state-1-after-first.json")"
echo "  T1 이전에 만든 주문 $(cat "${out}/orders-before-t1-after-first.txt")건, 저장소의 이력 파일: $(tr '\n' ' ' < "${out}/history-1-after-first.txt")"

echo "[6/9] 새 타임라인에서 ${BRANCH_WRITE}초 동안 쓰기(부하 계속)"
sleep "${BRANCH_WRITE}"
db_state > "${out}/state-1b-branch.json"

echo "[7/9] 2차 복구: T1으로 ($([[ "${mode}" == explicit ]] && echo "target_timeline=${start_tl}" || echo "타임라인 지정 안 함"))"
extra=(-e "target_time=${t1}" -e "result_file=${out}/restore-2.json")
[[ "${mode}" == "explicit" ]] && extra+=(-e "target_timeline=${start_tl}")
db 'sudo -u postgres walg backup-list --detail --json 2>/dev/null' > "${out}/backups-1-before-second.json"
t_r2_start="$(now)"
mark r2_start "${t_r2_start}"
(cd "${ROOT}/ansible" && ansible-playbook pitr-restore.yml "${extra[@]}") > "${out}/restore-2.log" 2>&1 \
  || { echo "2차 복구가 실패했다. 로그: ${out}/restore-2.log" >&2; tail -n 30 "${out}/restore-2.log" >&2; exit 1; }
mark r2_end

echo "[8/9] 서비스 회복 확인과 부하 종료"
for _ in $(seq 1 60); do healthy && break; sleep 1; done
healthy || { echo "2차 복구 뒤에도 서비스가 정상이 아니다." >&2; exit 1; }
sleep 15
kill -TERM "${loadgen_pid}"
wait "${loadgen_pid}" || true
loadgen_pid=""
mark loadgen_stop
cat "${out}/loadgen.summary"

echo "[9/9] 2차 뒤 상태와 분석"
db_state > "${out}/state-2-after-second.json"
psql_q "SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'" > "${out}/present-2-after-second.txt"
psql_q "SELECT count(*) FROM orders WHERE created_at <= '${t1}'::timestamptz" > "${out}/orders-before-t1-after-second.txt"
history_files > "${out}/history-2-after-second.txt"
db 'sudo -u postgres walg backup-list --detail --json 2>/dev/null' > "${out}/backups-2-after.json"
# 2차 복구 직후 받은 후속 전체 백업의 WAL이 올라갈 시간을 조금 준 뒤 검사한다.
sleep 15
wal_verify > "${out}/wal-verify-2-after-second.txt" || true
finished=1

python3 "${ROOT}/chaos/timeline_report.py" "${out}" "${run_id}" "${mode}" "${start_tl}" "${t1}" "${t2}" \
  "${deleted}" "${archive_timeout}"
echo "리포트: ${out}/summary.md"
