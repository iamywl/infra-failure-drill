#!/usr/bin/env bash
# 시나리오 D: /etc 설정 파일 파손을 Restic 스냅샷으로 되살리고 서비스를 정상화한다(Config RTO).
#
#   chaos/etc-config-restore.sh lb    # ti-lb-1의 /etc/haproxy/haproxy.cfg를 지운다
#   chaos/etc-config-restore.sh db    # ti-db-1의 /etc/postgresql/16/main/pg_hba.conf에 깨진 줄을 넣는다
#
# 무엇을 망가뜨리는가: 운영 VM의 실제 설정 파일. 파일을 망가뜨린 뒤 운영자가 실수로 서비스를
# 다시 시작한(restart) 상황을 흉내 내, 서비스가 설정을 읽지 못해 뜨지 않는 실제 장애를 만든다.
# lb는 로드밸런서가, db는 PostgreSQL이 멈춘다. 둘 다 사용자 요청(로드밸런서 192.168.80.51)이 실패한다.
#
# 흐름: 사전 점검(smoke, 최신 스냅샷에 같은 파일이 있는지) → 부하 → 파손 → restart(장애)
#       → 감지(로드밸런서 상태 점검 실패를 관측한 시각) → restic restore → restart → 정상화 → 부하 종료
#       → (db) WAL 보관 재개 확인 → make smoke, make drift
#
# 환경 변수: WARMUP(파손 전 부하 시간, 기본 15초), OPERATOR_DELAY(파손 → restart, 기본 5초),
#            RATE(초당 주문 수, 기본 5), SKIP_POST=1(끝난 뒤 smoke·drift를 건너뛴다)
#
# 결과: docs/reports/config-restore/<실행 ID>-<대상>/ (result.json, summary.md, 근거 파일). 실행 ID는 UTC다.
#
# 안전장치: 파손 전에 원본을 VM의 /root에 복사해 둔다. 스크립트가 중간에 끝나 복원이 확인되지 않았으면
# 이 사본으로 되돌리고 서비스를 다시 시작한다. 사본은 정상 종료 때 지운다.
# 주의: 운영 서비스를 실제로 멈춘다. 이 실습 환경에서만 쓴다.
set -euo pipefail

target="${1:-}"
case "${target}" in
  lb)
    VM_IP="192.168.80.51"
    VM_HOST="ti-lb-1"
    FILE="/etc/haproxy/haproxy.cfg"
    UNIT="haproxy"
    # 파일을 지운다.
    BREAK_CMD="sudo rm -f ${FILE}"
    ;;
  db)
    # 9단계(2026-12-04)부터 PostgreSQL은 Patroni가 띄우고 데비안 유닛(postgresql@16-main)은 막혀 있다.
    # 이 시나리오는 그 유닛을 직접 재시작해 측정하므로 지금 구성에서는 다른 것을 잰다. 재설계 전까지 막는다.
    if [[ "${ALLOW_LEGACY_DB:-0}" != "1" ]]; then
      echo "db 대상은 9단계 이전(DB 한 대, 데비안 유닛) 구성용이다. 지금 구성에서는 실행하지 않는다." >&2
      exit 2
    fi
    VM_IP="192.168.80.21"
    VM_HOST="ti-db-1"
    FILE="/etc/postgresql/16/main/pg_hba.conf"
    UNIT="postgresql@16-main"
    # 연결 종류 자리에 없는 낱말을 넣는다. PostgreSQL은 시작할 때 pg_hba.conf를 읽지 못하면 뜨지 않는다.
    BREAK_CMD="echo 'hostbroken all all 192.168.80.0/24 scram-sha-256' | sudo tee -a ${FILE} >/dev/null"
    ;;
  *) echo "사용법: $0 lb|db" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LB="192.168.80.51"
WARMUP="${WARMUP:-15}"
OPERATOR_DELAY="${OPERATOR_DELAY:-5}"
RATE="${RATE:-5}"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts"
  -o ConnectTimeout=5 -o BatchMode=yes -o LogLevel=ERROR)
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
vm() { ssh "${SSH_OPTS[@]}" "ops@${VM_IP}" "$@"; }

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/config-restore/${run_id}-${target}"
mkdir -p "${out}"
SAFETY="/root/ti-config-drill-${run_id}.bak"

now() { date +%s.%N; }
# 사건 시각을 남긴다. 두 번째 인자가 있으면 그 시각(VM에서 찍은 것)을 쓴다.
mark() {
  local t="${2:-$(now)}"
  jq -nc --arg e "$1" --arg t "${t}" '{event: $e, t: ($t | tonumber)}' >> "${out}/events.jsonl"
  echo "  [$(date +%T)] $1"
}
# 사용자 요청이 들어오는 길(로드밸런서 → 웹 → DB)의 상태 점검. 200이면 정상이다.
probe_code() { curl -s -o /dev/null -w '%{http_code}' --max-time 1 "http://${LB}/healthz" || true; }
# 상태 점검을 0.2초 간격으로 계속 돌려 probes.txt에 "시각 코드"를 남긴다. 복원·재기동 명령이 도는 동안에도
# 끊기지 않아야 정상화 시각을 놓치지 않는다(처음 만든 판은 명령 사이에만 점검해 정상화가 늦게 잡혔다).
prober() { while :; do echo "$(now) $(probe_code)" >> "${out}/probes.txt"; sleep 0.2; done; }
# 주어진 시각 뒤 처음으로 200이 아닌 점검의 시각
first_fail_after() { awk -v t="$1" '$1 > t && $2 != "200" {print $1; exit}' "${out}/probes.txt"; }
# 주어진 시각 뒤 200이 5번 연달아(약 1초) 나온 연속의 첫 시각
first_stable_ok_after() {
  awk -v t="$1" '$1 > t { if ($2 == "200") { if (n == 0) f = $1; n++; if (n >= 5) {print f; exit} } else n = 0 }' "${out}/probes.txt"
}
file_sha() { vm "sudo sha256sum ${FILE} 2>/dev/null | cut -d' ' -f1"; }
file_stat() { vm "sudo stat -c '%U:%G %a %s' ${FILE} 2>/dev/null"; }
snap_sha() { vm "sudo ti-restic dump latest --host ${VM_HOST} ${FILE} 2>/dev/null | sha256sum | cut -d' ' -f1"; }
archiver() {
  vm "sudo -u postgres psql -X -q -At -c \"SELECT json_build_object('archived_count', archived_count, 'failed_count', failed_count, 'last_archived_wal', last_archived_wal, 'last_archived_time', extract(epoch from last_archived_time), 'ready_files', (SELECT count(*) FROM pg_ls_archive_statusdir() WHERE name LIKE '%.ready')) FROM pg_stat_archiver\""
}

loadgen_pid=""
prober_pid=""
broken=0
restored=0
cleanup() {
  if [[ -n "${loadgen_pid}" ]]; then kill "${loadgen_pid}" 2>/dev/null || true; fi
  if [[ -n "${prober_pid}" ]]; then kill "${prober_pid}" 2>/dev/null || true; fi
  # 파손 전에 끝났으면 되돌릴 것이 없다. 사본만 지운다.
  if [[ "${broken}" -ne 1 ]]; then
    vm "sudo rm -f ${SAFETY}" 2>/dev/null || true
  elif [[ "${restored}" -ne 1 ]] && vm "sudo test -f ${SAFETY}" 2>/dev/null; then
    echo "복원이 확인되지 않은 채 끝났다. 파손 전 사본으로 되돌린다." >&2
    vm "sudo cp -a ${SAFETY} ${FILE} && sudo systemctl reset-failed ${UNIT}; sudo systemctl restart ${UNIT}" || true
    echo "  되돌린 뒤 상태: $(vm "systemctl is-active ${UNIT}" || true). 사본은 ${VM_HOST}:${SAFETY}에 남겨 둔다." >&2
  fi
}
trap cleanup EXIT

echo "[1/8] 사전 점검 (${VM_HOST}:${FILE})"
smoke_before_rc=0
make -s -C "${ROOT}" smoke > "${out}/smoke-before.txt" 2>&1 || smoke_before_rc=$?
if [[ "${smoke_before_rc}" -ne 0 ]]; then
  echo "시작 전 smoke가 실패했다. 시나리오를 시작하지 않는다(${out}/smoke-before.txt)." >&2
  exit 1
fi
echo "  smoke 통과 ($(grep -c '^  통과' "${out}/smoke-before.txt")개 항목)"

sha_before="$(file_sha)"
stat_before="$(file_stat)"
[[ -n "${sha_before}" ]] || { echo "${FILE}를 읽지 못했다." >&2; exit 1; }
# 최신 스냅샷의 파일이 지금 파일과 같아야 복원 결과를 원본과 비교할 수 있다.
# 없거나 다르면(마지막 백업 뒤에 설정이 바뀌었으면) 지금 백업을 한 번 만든다.
fresh_backup="false"
if [[ "$(snap_sha)" != "${sha_before}" ]]; then
  echo "  최신 스냅샷에 지금과 같은 파일이 없다. ti-file-backup으로 스냅샷을 새로 만든다."
  vm "sudo systemctl start ti-file-backup"
  fresh_backup="true"
  [[ "$(snap_sha)" == "${sha_before}" ]] || { echo "새 스냅샷에서도 파일이 지금과 다르다. 중단한다." >&2; exit 1; }
fi
vm "sudo ti-restic snapshots --host ${VM_HOST} --latest 1 --json" | jq -c '.[0] | {short_id, time, paths}' > "${out}/snapshot.json"
echo "  스냅샷 $(jq -r .short_id "${out}/snapshot.json") ($(jq -r .time "${out}/snapshot.json"))에 같은 파일이 있다. 새로 만듦: ${fresh_backup}"
jq -n --arg sha "${sha_before}" --arg stat "${stat_before}" --arg fresh "${fresh_backup}" \
  '{sha256: $sha, stat: $stat, fresh_backup_taken: ($fresh == "true")}' > "${out}/file-before.json"
vm "sudo cp -a ${FILE} ${SAFETY}"
[[ "${target}" == "db" ]] && archiver > "${out}/archiver-before.json"

echo "[2/8] 부하 시작 (로드밸런서로 초당 ${RATE}건, 파손 전 ${WARMUP}초)"
python3 "${ROOT}/chaos/loadgen.py" --run-id "cfg-${run_id}" --out "${out}/loadgen.jsonl" \
  --targets "http://${LB}" --rate "${RATE}" > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
prober &
prober_pid=$!
sleep "${WARMUP}"
[[ "$(probe_code)" == "200" ]] || { echo "부하 중 상태 점검이 이미 실패한다. 중단한다." >&2; exit 1; }

echo "[3/8] 파손"
broken=1
# 시각은 VM에서, 명령 바로 앞에서 찍는다. 호스트에서 찍으면 SSH 지연만큼 앞선다.
mark break "$(vm "date +%s.%N; ${BREAK_CMD}" | head -n 1)"
file_stat > "${out}/file-broken-stat.txt" || echo "(파일 없음)" > "${out}/file-broken-stat.txt"

echo "[4/8] ${OPERATOR_DELAY}초 뒤 운영자가 ${UNIT}을 restart (실수)"
sleep "${OPERATOR_DELAY}"
# 장애는 restart 도중부터 시작될 수 있다. 상태 점검은 뒤에서 계속 돌고 있다.
t_launch="$(now)"
restart_broken_rc=0
vm "date +%s.%N > /tmp/ti-cfg-restart-t; sudo systemctl restart ${UNIT}" > "${out}/restart-broken.txt" 2>&1 \
  || restart_broken_rc=$?
t_detect=""
for _ in $(seq 1 300); do
  t_detect="$(first_fail_after "${t_launch}")"
  [[ -n "${t_detect}" ]] && break
  sleep 0.2
done
mark restart_issued "$(vm "cat /tmp/ti-cfg-restart-t; rm -f /tmp/ti-cfg-restart-t")"
mark restart_returned
if [[ -n "${t_detect}" ]]; then
  mark detected "${t_detect}"
  echo "  상태 점검 실패 관측 (HTTP $(awk -v t="${t_detect}" '$1 == t {print $2}' "${out}/probes.txt")), restart 종료 코드 ${restart_broken_rc}"
else
  echo "  60초 동안 상태 점검이 실패하지 않았다. 장애가 나지 않은 채 복원을 계속한다." >&2
fi
vm "systemctl is-active ${UNIT}; sudo journalctl -u ${UNIT} --since '-2min' --no-pager -o short-iso | tail -n 25" \
  > "${out}/journal-broken.txt" 2>&1 || true

echo "[5/8] Restic으로 ${FILE} 복원"
mark restore_start
restore_rc=0
vm "sudo ti-restic restore latest --host ${VM_HOST} --include ${FILE} --target /" > "${out}/restore.txt" 2>&1 || restore_rc=$?
mark restore_end
sha_after="$(file_sha)"
stat_after="$(file_stat)"
echo "  restore 종료 코드 ${restore_rc}, sha256 일치: $([[ "${sha_after}" == "${sha_before}" ]] && echo 예 || echo 아니오)"
jq -n --arg sha "${sha_after}" --arg stat "${stat_after}" --argjson rc "${restore_rc}" \
  '{sha256: $sha, stat: $stat, restore_exit_code: $rc}' > "${out}/file-after.json"
[[ "${restore_rc}" -eq 0 && "${sha_after}" == "${sha_before}" ]] \
  || { echo "복원한 파일이 원본과 다르다. 안전 사본으로 되돌린다." >&2; exit 1; }

echo "[6/8] ${UNIT} 다시 시작"
mark service_start
restart_rc=0
vm "sudo systemctl restart ${UNIT}" > "${out}/restart-restored.txt" 2>&1 || restart_rc=$?
retry_after_reset="false"
if [[ "${restart_rc}" -ne 0 ]]; then
  # 실패한 restart가 여러 번 이어지면 systemd의 시작 횟수 제한에 걸려 있을 수 있다. 풀고 한 번 더 한다.
  echo "  restart 실패(${restart_rc}). reset-failed 뒤 다시 시도한다."
  retry_after_reset="true"
  vm "sudo systemctl reset-failed ${UNIT}; sudo systemctl restart ${UNIT}" >> "${out}/restart-restored.txt" 2>&1
fi
mark service_end
# 복원 뒤 재기동이 어떻게 됐는지(시작 횟수 제한 등) 근거로 남긴다. 요청 기록 줄은 뺀다.
vm "sudo journalctl -u ${UNIT} --since '-30s' --no-pager -o short-iso-precise | grep -v 'GET /\\|POST /' | tail -n 30" \
  > "${out}/journal-restored.txt" 2>&1 || true
jq -n --argjson rc "${restart_rc}" --arg retry "${retry_after_reset}" --argjson brc "${restart_broken_rc}" \
  '{restart_while_broken_rc: $brc, first_restart_after_restore_rc: $rc, retried_after_reset_failed: ($retry == "true")}' \
  > "${out}/restart.json"

# 정상화: 복원을 시작한 뒤 상태 점검이 5번 연달아(약 1초) 200이면, 그 연속의 첫 성공 시각을 정상화로 본다.
t_restore_start="$(jq -r 'select(.event == "restore_start") | .t' "${out}/events.jsonl")"
t_normal=""
for _ in $(seq 1 600); do
  t_normal="$(first_stable_ok_after "${t_restore_start}")"
  [[ -n "${t_normal}" ]] && break
  sleep 0.2
done
[[ -n "${t_normal}" ]] || { echo "복원 뒤 120초 안에 정상화되지 않았다." >&2; exit 1; }
mark normal "${t_normal}"
restored=1
vm "sudo rm -f ${SAFETY}"

echo "[7/8] 부하 10초 더 본 뒤 종료"
sleep 10
kill "${loadgen_pid}" "${prober_pid}" 2>/dev/null || true
wait "${loadgen_pid}" 2>/dev/null || true
loadgen_pid=""
prober_pid=""
cat "${out}/loadgen.summary"

if [[ "${target}" == "db" ]]; then
  echo "  WAL 보관 재개 확인"
  vm "pg_isready -q" && echo "  pg_isready 정상"
  archiver > "${out}/archiver-restored.json"
  # 다시 뜬 뒤의 WAL이 실제로 저장소에 올라가야 한다. 세그먼트를 넘기고 그 파일이 보관되기를 기다린다.
  t_service_start="$(jq -r 'select(.event == "service_start") | .t' "${out}/events.jsonl")"
  switched="$(vm "sudo -u postgres psql -X -q -At -c 'SELECT pg_walfile_name(pg_switch_wal())'")"
  t_switch="$(now)"
  t_archived=""
  for _ in $(seq 1 120); do
    a="$(archiver)"
    if jq -e --arg w "${switched}" --argjson t "${t_service_start}" \
      '.last_archived_wal >= $w and .last_archived_time > $t' <<< "${a}" >/dev/null; then
      t_archived="$(now)"
      echo "${a}" > "${out}/archiver-after.json"
      break
    fi
    sleep 1
  done
  [[ -n "${t_archived}" ]] || archiver > "${out}/archiver-after.json"
  jq -n --arg w "${switched}" --arg ts "${t_switch}" --arg ta "${t_archived}" \
    '{switched_wal: $w, archived: ($ta != ""),
      seconds_switch_to_archived: (if $ta == "" then null else (($ta | tonumber) - ($ts | tonumber)) * 10 | round / 10 end)}' \
    > "${out}/wal-resume.json"
  echo "  $(cat "${out}/wal-resume.json")"
fi

echo "[8/8] 끝난 뒤 점검"
smoke_after_rc=""
drift_after_rc=""
if [[ "${SKIP_POST:-0}" != "1" ]]; then
  smoke_after_rc=0
  make -s -C "${ROOT}" smoke > "${out}/smoke-after.txt" 2>&1 || smoke_after_rc=$?
  echo "  smoke 종료 코드 ${smoke_after_rc} (통과 $(grep -c '^  통과' "${out}/smoke-after.txt") / 실패 $(grep -c '^  실패' "${out}/smoke-after.txt" || true))"
  drift_after_rc=0
  make -s -C "${ROOT}" drift > "${out}/drift-after.txt" 2>&1 || drift_after_rc=$?
  latest_drift="$(find "${ROOT}/docs/reports/drift" -maxdepth 1 -name '2*.json' -newer "${out}/events.jsonl" | sort | tail -n 1)"
  [[ -n "${latest_drift}" ]] && cp "${latest_drift}" "${out}/drift-after.json"
  echo "  drift 종료 코드 ${drift_after_rc}"
fi
# 이 실행 동안 받은 알림(받은 시각 기준). 외부로 보내지 않고 관측 서버의 파일에만 남는다.
ssh "${SSH_OPTS[@]}" ops@192.168.80.41 "sudo tail -n 200 /var/log/ti-alerts/alerts.log 2>/dev/null" > "${out}/alerts-tail.txt" || true

jq -n --arg smoke "${smoke_after_rc}" --arg drift "${drift_after_rc}" \
  '{smoke_after_rc: ($smoke | tonumber? // null), drift_after_rc: ($drift | tonumber? // null)}' > "${out}/post.json"
python3 "${ROOT}/chaos/config_restore_report.py" "${out}" "${target}" "${VM_HOST}" "${FILE}" "${UNIT}" "${OPERATOR_DELAY}"
echo "결과: ${out}"
