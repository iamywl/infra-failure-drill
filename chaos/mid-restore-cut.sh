#!/usr/bin/env bash
# 시나리오 B: 운영 DB를 복구하는 도중에 백업 저장소(S3, ti-backup-1:8080) 연결이 끊기면
# 복구 절차가 안전하게 멈추는가(반쪽 데이터로 쓰기 가능이 되지 않는가), 그리고 다시 이어지는가.
#
#   chaos/mid-restore-cut.sh fetch    # 백업 내려받기(wal-g backup-fetch) 도중에 끊는다
#   chaos/mid-restore-cut.sh replay   # PostgreSQL이 WAL을 재생하는 도중(일관된 상태에 이른 직후)에 끊는다
#
# 무엇을 망가뜨리는가: 운영 DB(ti-db-1)를 ansible/pitr-restore.yml(최신 시점)로 복구하게 하고, 그 도중에
# ti-db-1 안의 iptables로 S3 게이트웨이로 가는 패킷을 버린다(-j DROP). 복구가 끝나거나 실패하면 규칙을 지우고
# 같은 플레이북을 한 번 더 실행한다. 그동안 운영 DB는 내려가 있어 사용자 요청(로드밸런서)이 실패한다.
#
# 흐름: 사전 점검 → 부하(주문을 쌓아 WAL을 만든다) → 부하 멈추고 WAL 전환, 보관 확인(기준점)
#       → DB VM 안에 감시 루프를 띄움(정한 순간에 차단) → 1차 복구 → 차단 해제 → 2차 복구(재시도)
#       → 기준점까지 응답받은 주문이 모두 있는지 확인
#
# 손실을 깔끔하게 세려고 복구 전에 부하를 멈추고 기준점의 WAL까지 저장소에 올린다. 따라서 정상이라면
# 손실은 0이어야 하고, 0이 아니면 그만큼이 단절 탓이다.
#
# 환경 변수: WARMUP(부하 시간, 기본 fetch 20초, replay 90초), RATE(초당 주문 수, 기본 5)
#            KILL_AFTER(초, 선택): 차단하고 이만큼 뒤에 멈춰 있는 wal-g wal-fetch에 SIGTERM을 보낸다.
#              운영자가 멈춘 내려받기를 끊는 경우, 또는 restore_command에 제한 시간을 단순히 씌운 경우를 흉내 낸다.
#            PLAYBOOK(기본 pitr-restore.yml): 고치기 전 판과 비교할 때 ansible/ 안의 다른 파일 이름을 준다.
#
# 결과: docs/reports/chaos/<실행 ID>-mid-restore-cut-<단계>/ (result.json, summary.md, 근거 파일).
#
# 중간에 끊기면: 끝날 때 iptables 규칙을 지운다. 운영 DB가 복구 중이거나 멈춘 채일 수 있으니
# 출력되는 명령(pitr-restore.yml)으로 다시 복구한다. 원래 데이터 디렉터리는 VM의 main.before-restore-*에 있다.
# 주의: 운영 DB를 실제로 멈추고 갈아 끼운다. 이 실습 환경에서만 쓴다.
set -euo pipefail

phase="${1:-}"
case "${phase}" in
  fetch) WARMUP="${WARMUP:-20}" ;;
  replay) WARMUP="${WARMUP:-90}" ;;
  *) echo "사용법: $0 fetch|replay" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
S3_IP="192.168.80.31"
LB="192.168.80.51"
RATE="${RATE:-5}"
KILL_AFTER="${KILL_AFTER:-}"
PLAYBOOK="${PLAYBOOK:-pitr-restore.yml}"
[[ -z "${KILL_AFTER}" || "${KILL_AFTER}" =~ ^[0-9]+$ ]] || { echo "KILL_AFTER는 초(정수)다" >&2; exit 2; }
[[ -f "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/ansible/${PLAYBOOK}" ]] || { echo "플레이북이 없다: ${PLAYBOOK}" >&2; exit 2; }
PGLOG="/var/log/postgresql/postgresql-16-main.log"
RULE="OUTPUT -d ${S3_IP} -p tcp --dport 8080 -j DROP"
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts"
  -o ConnectTimeout=5 -o BatchMode=yes -o LogLevel=ERROR "ops@${DB_IP}")
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
db() { "${SSH[@]}" "$@"; }
psql_q() { db "sudo -u postgres psql -X -q -At -d orders -c \"$1\""; }

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/chaos/${run_id}-mid-restore-cut-${phase}${KILL_AFTER:+-kill}"
mkdir -p "${out}"
events="${out}/events.jsonl"
: > "${events}"

now() { date +%s.%N; }
mark() { printf '{"event":"%s","t":%s,"value":"%s"}\n' "$1" "${2:-$(now)}" "${3:-}" >> "${events}"; }
healthy() { curl -sf --max-time 2 "http://${LB}/healthz" >/dev/null; }
utc_now_sql="to_char(clock_timestamp() AT TIME ZONE 'utc', 'YYYY-MM-DD\\\"T\\\"HH24:MI:SS.US\\\"Z\\\"')"
rule_present() { db "sudo iptables -C ${RULE} 2>/dev/null" && echo yes || echo no; }
asides() { db "ls -d /var/lib/postgresql/16/main.before-restore-* 2>/dev/null || true"; }

poller_pid=""
watcher_pid=""
finished=0
on_exit() {
  db "while sudo iptables -C ${RULE} 2>/dev/null; do sudo iptables -D ${RULE}; done" || true
  for p in "${poller_pid}" "${watcher_pid}"; do
    if [[ -n "${p}" ]]; then kill "${p}" 2>/dev/null || true; fi
  done
  db "sudo pkill -f ti-cut-watc[h].sh; sudo pkill -f ti-cut-pol[l].sh; true" || true
  if [[ "${finished}" -ne 1 ]]; then
    echo "" >&2
    echo "!! 훈련이 끝나지 않았다. 차단 규칙은 지웠다. 운영 DB 상태를 확인하고 필요하면 다시 복구한다:" >&2
    echo "   (cd ${ROOT}/ansible && ansible-playbook pitr-restore.yml)" >&2
    echo "   1차가 반쪽 데이터로 승격했다면 기준점 시각과 원래 타임라인을 지정한다(target_time, target_timeline)." >&2
  fi
}
trap on_exit EXIT

echo "[1/8] 사전 점검"
healthy || { echo "서비스가 이미 비정상이다. 시작하지 않는다." >&2; exit 1; }
[[ "$(rule_present)" == "no" ]] || { echo "차단 규칙이 이미 있다. 시작하지 않는다." >&2; exit 1; }
start_walfile="$(psql_q "SELECT pg_walfile_name(pg_current_wal_lsn())")"
start_tl="$((16#${start_walfile:0:8}))"
# 이번 실행의 플레이북이 쓰는 restore_command(고치기 전·뒤 구분용)
grep -o "restore_command = .*" "${ROOT}/ansible/${PLAYBOOK}" | head -n 1 > "${out}/restore-command.txt"
asides > "${out}/asides-0-before.txt"
echo "  타임라인 ${start_tl}, restore_command: $(cat "${out}/restore-command.txt")"

echo "[2/8] 부하 (로드밸런서, 초당 ${RATE}건, ${WARMUP}초)"
mark loadgen_start
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" \
  --duration "${WARMUP}" --targets "http://${LB}" > "${out}/loadgen.summary" 2>&1
mark loadgen_stop
cat "${out}/loadgen.summary"

echo "[3/8] 기준점: 표식 기록, WAL 전환 후 저장소 보관 확인"
# 기준점 시각(utc)을 먼저 읽고 표식을 넣는다. 1차가 반쪽으로 승격해 기준점으로 되돌릴 때, 목표 시각 뒤에
# 커밋이 하나는 있어야 PostgreSQL이 "목표에 닿았다"고 본다(없으면 목표 전에 WAL이 끝났다며 기동을 거부한다).
ref="$(psql_q "SELECT json_build_object('orders', count(*), 'max_id', max(id), 'utc', ${utc_now_sql}) FROM orders")"
psql_q "INSERT INTO backup_canary (token) VALUES ('mrc-${run_id}')" >/dev/null
switched="$(psql_q "SELECT pg_walfile_name(pg_switch_wal())")"
for _ in $(seq 1 60); do
  [[ "$(psql_q "SELECT last_archived_wal >= '${switched}' FROM pg_stat_archiver")" == "t" ]] && break
  sleep 1
done
echo "${ref}" > "${out}/reference.json"
db 'sudo -u postgres walg st ls wal_005/ 2>/dev/null' | grep -o '[0-9A-F]\{24\}\.[a-z0-9]*' | sort > "${out}/storage-wal-before.txt"
mark reference "$(now)" "${switched}"
echo "  기준점 ${ref}, 마지막으로 보관한 WAL ${switched}, 저장소 WAL $(wc -l < "${out}/storage-wal-before.txt")개"

echo "[4/8] DB VM 안에 감시 루프와 상태 기록 루프를 띄운다"
# 원격 스크립트는 VM의 /tmp에 써 두고 실행한다(따옴표를 겹겹이 쌓지 않으려고).
# 상태 기록: 1초마다 VM 시각, 복구 중 여부(t/f, 접속 불가면 down), postmaster 생존, 차단 여부, startup 프로세스 제목
db "cat > /tmp/ti-cut-poll.sh" <<'REMOTE'
rule=(OUTPUT -d "$1" -p tcp --dport 8080 -j DROP)
while true; do
  t=$(date +%s.%N)
  s=$(sudo -u postgres psql -X -q -At -c "SELECT pg_is_in_recovery()" 2>/dev/null) || s=down
  pgrep -u postgres -x postgres >/dev/null && pm=up || pm=gone
  iptables -C "${rule[@]}" 2>/dev/null && rl=blocked || rl=open
  st=$(ps -u postgres -o args= | grep -m1 'startup' || true)
  printf '%s\t%s\t%s\t%s\t%s\n' "$t" "${s:-down}" "$pm" "$rl" "$st"
  sleep 1
done
REMOTE
# 감시 루프. fetch: backup-fetch 프로세스가 보이는 즉시 차단하고, 그 순간 프로세스가 살아 있었는지 남긴다.
# replay: 재생이 일관된 상태에 이른 직후 차단한다. 그 전에 끊기면 PostgreSQL은 원래 기동을 거부한다
# (백업이 끝난 위치까지 재생하지 못하면 FATAL). 우리가 보려는 것은 그 뒤, "어디서 끝내도 기동은 되는" 구간이다.
db "cat > /tmp/ti-cut-watch.sh" <<'REMOTE'
rule=(OUTPUT -d "$1" -p tcp --dport 8080 -j DROP)
if [ "$2" = fetch ]; then
  until pgrep -f 'wal-g backup-fetch' >/dev/null; do sleep 0.02; done
  iptables -I "${rule[@]}"; t=$(date +%s.%N)
  pgrep -f 'wal-g backup-fetch' >/dev/null && alive=fetch-running || alive=fetch-already-done
  echo "cut $t $alive $(du -sm /var/lib/postgresql/16/main 2>/dev/null | cut -f1)MB-on-disk"
else
  # 파이프라인으로 이으면 grep이 끝나도 tail이 다음 줄을 쓸 때까지 기다린다. 프로세스 치환으로 바로 넘어간다.
  grep -m1 'consistent recovery state reached' < <(tail -F -n0 "$3" 2>/dev/null) >/dev/null
  iptables -I "${rule[@]}"; t=$(date +%s.%N)
  echo "cut $t $(ps -u postgres -o args= | grep -m1 startup | tr ' ' '_')"
fi
# KILL_AFTER: 차단 N초 뒤부터, 5초 넘게 멈춰 있는 wal-fetch를 보이는 대로 SIGTERM으로 끊는다(최대 10번).
# PostgreSQL이 쓰기 가능이 되거나 내려가면 멈춘다. 한 번 끊어서는 PostgreSQL이 같은 파일을 다시 청해서,
# 사람이 멈춘 내려받기를 거듭 끊는 상황을 흉내 낸다.
if [ -n "$4" ]; then
  sleep "$4"
  n=0
  for _ in $(seq 1 600); do
    [ "$n" -ge 10 ] && break
    pgrep -u postgres -x postgres >/dev/null || break
    [ "$(sudo -u postgres psql -X -q -At -c 'SELECT pg_is_in_recovery()' 2>/dev/null)" = f ] && break
    victim=$(ps -o pid=,etimes=,args= -C wal-g | awk '$4 == "wal-fetch" && $2 >= 5 {print $1 " " $5; exit}')
    if [ -n "$victim" ]; then
      kill -TERM "${victim%% *}" && n=$((n + 1))
      echo "kill $(date +%s.%N) ${victim#* }"
    fi
    sleep 1
  done
fi
REMOTE
db "sudo bash /tmp/ti-cut-poll.sh ${S3_IP}" > "${out}/db-states.tsv" 2>/dev/null &
poller_pid=$!
db "sudo timeout 1800 bash /tmp/ti-cut-watch.sh ${S3_IP} ${phase} ${PGLOG} ${KILL_AFTER}" > "${out}/watcher.txt" 2>&1 &
watcher_pid=$!
sleep 2

echo "[5/8] 1차 복구 (최신 시점, 도중에 차단${KILL_AFTER:+, 차단 ${KILL_AFTER}초 뒤 wal-fetch에 SIGTERM})"
t_a1="$(now)"
mark attempt1_start "${t_a1}"
rc1=0
(cd "${ROOT}/ansible" && ansible-playbook "${PLAYBOOK}" -e "result_file=${out}/restore-1.json") \
  > "${out}/restore-1.log" 2>&1 || rc1=$?
mark attempt1_end "$(now)" "${rc1}"
cut_line="$(grep '^cut ' "${out}/watcher.txt" 2>/dev/null || true)"
while read -r _ kt kf; do mark kill "${kt}" "${kf}"; done < <(grep '^kill ' "${out}/watcher.txt" 2>/dev/null || true)
echo "  1차 복구 종료 코드 ${rc1}, 감시 루프: ${cut_line:-차단 안 함}"
[[ -n "${cut_line}" ]] && mark cut "$(awk '{print $2}' <<< "${cut_line}")" "$(cut -d' ' -f3- <<< "${cut_line}")"
grep -E "FAILED|fatal:|msg" "${out}/restore-1.log" | tail -n 5 || true

echo "[6/8] 1차 뒤 상태 기록, 차단 해제"
db_after1="$(db "sudo -u postgres psql -X -q -At -c 'SELECT pg_is_in_recovery()' 2>/dev/null || echo down")"
mark after1_state "$(now)" "${db_after1}"
asides > "${out}/asides-1-after-first.txt"
db "sudo tail -n 60 ${PGLOG}" > "${out}/pglog-1-after-first.txt" || true
if [[ "${db_after1}" == "f" ]]; then
  # 쓰기 가능하게 올라왔다면 지금 남은 주문을 센다(조용한 성공 여부).
  psql_q "SELECT json_build_object('orders', count(*), 'max_id', max(id), 'walfile', pg_walfile_name(pg_current_wal_lsn())) FROM orders" \
    > "${out}/state-1-after-first.json"
  psql_q "SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'" > "${out}/present-1-after-first.txt"
  psql_q "SELECT count(*) FROM backup_canary WHERE token = 'mrc-${run_id}'" > "${out}/canary-1-after-first.txt"
fi
db "sudo iptables -D ${RULE}" || true
mark unblock
echo "  1차 뒤 DB: ${db_after1}, 차단 해제"
# 차단을 푼 뒤 PostgreSQL이 스스로 무엇을 하는지 잠깐 본다.
sleep 20
mark after_unblock_state "$(now)" "$(db "sudo -u postgres psql -X -q -At -c 'SELECT pg_is_in_recovery()' 2>/dev/null || echo down")"

echo "[7/8] 2차 복구 (재시도)"
extra=(-e "result_file=${out}/restore-2.json")
if [[ "${db_after1}" == "f" ]]; then
  # 1차가 반쪽 데이터로 승격했다면 새 타임라인과 그 뒤 받은 전체 백업이 저장소에 생겼다.
  # 최신 시점으로 다시 하면 그 갈래를 따라가므로, 원래 타임라인과 기준점 시각을 지정한다.
  # 시각도 주는 것은 1차가 새 갈래에서 받은 전체 백업을 고르지 않게 하려는 것이다(기준점 전에 시작한 백업만 후보).
  ref_utc="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["utc"])' "${out}/reference.json")"
  extra+=(-e "target_time=${ref_utc}" -e "target_timeline=${start_tl}")
  echo "  1차가 승격했으므로 기준점 ${ref_utc}, 타임라인 ${start_tl}을 지정한다"
fi
t_a2="$(now)"
mark attempt2_start "${t_a2}"
rc2=0
(cd "${ROOT}/ansible" && ansible-playbook "${PLAYBOOK}" "${extra[@]}") > "${out}/restore-2.log" 2>&1 || rc2=$?
mark attempt2_end "$(now)" "${rc2}"
[[ "${rc2}" -eq 0 ]] || { echo "2차 복구가 실패했다. 로그: ${out}/restore-2.log" >&2; tail -n 30 "${out}/restore-2.log" >&2; exit 1; }
for _ in $(seq 1 60); do healthy && break; sleep 1; done
healthy || { echo "2차 복구 뒤에도 서비스가 정상이 아니다." >&2; exit 1; }
mark healthy

echo "[8/8] 결과 확인"
kill "${poller_pid}" 2>/dev/null || true
db "sudo pkill -f ti-cut-pol[l].sh; true" || true
poller_pid=""
psql_q "SELECT json_build_object('orders', count(*), 'max_id', max(id), 'walfile', pg_walfile_name(pg_current_wal_lsn())) FROM orders" \
  > "${out}/state-2-after-second.json"
psql_q "SELECT item FROM orders WHERE item LIKE 'lg-${run_id}-%'" > "${out}/present-2-after-second.txt"
psql_q "SELECT count(*) FROM backup_canary WHERE token = 'mrc-${run_id}'" > "${out}/canary-2-after-second.txt"
asides > "${out}/asides-2-after-second.txt"
[[ "$(rule_present)" == "no" ]] && echo "no" > "${out}/rule-after.txt" || echo "yes" > "${out}/rule-after.txt"
finished=1

python3 "${ROOT}/chaos/mid_restore_report.py" "${out}" "${run_id}" "${phase}" "${start_tl}"
echo "리포트: ${out}/summary.md"
