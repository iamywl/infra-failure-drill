#!/usr/bin/env bash
# 백업 실패 경로 시험.
# DB 서버에서 S3 게이트웨이로 가는 새 연결을 잠깐 막고 백업을 실행해,
# 실패가 조용히 묻히지 않는지 본다. 확인하는 것:
#   - 결과 파일(/var/lib/ti-backup/*.json)에 0이 아닌 exit_code가 남는가
#   - systemd 유닛이 failed가 되는가
#   - 실패한 날에는 오래된 백업 삭제를 건너뛰는가(백업 목록이 그대로인가)
#   - 차단하는 동안 밀린 WAL이 차단을 풀면 저장소로 따라 올라가는가
#
#   chaos/backup-failure.sh
#
# 결과: docs/reports/storage/<실행 ID>-backup-failure/
#
# 차단은 ti-backup-1의 방화벽(ufw)에 거부 규칙 하나를 넣는 방식이다. 호스트 방화벽은 건드리지 않는다.
# 스크립트가 어떻게 끝나든 규칙을 지운다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_IP="192.168.80.31"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5)
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
bk() { ssh "${SSH_OPTS[@]}" "ops@${BACKUP_IP}" "$@"; }
# shellcheck disable=SC2029
db() { ssh "${SSH_OPTS[@]}" "ops@${DB_IP}" "$@"; }

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/storage/${run_id}-backup-failure"
mkdir -p "${out}"

# 연결을 조용히 버리지(deny) 않고 거부(reject)한다. 버리면 클라이언트가 시간 초과까지 기다려 시험이 길어진다.
RULE="reject from ${DB_IP} to any port 8080 proto tcp"
unblock() { bk "sudo ufw delete ${RULE}" >/dev/null 2>&1 || true; }
trap unblock EXIT

backups() { db "sudo -u postgres walg backup-list 2>/dev/null | grep base_ | awk '{print \$1}'"; }
unit_state() { db "systemctl show -p ActiveState -p Result -p ExecMainStatus --value $1 | paste -sd' '"; }
archiver() { db "sudo -u postgres psql -X -q -At -c \"SELECT json_build_object('archived_count', archived_count, 'failed_count', failed_count, 'last_archived_wal', last_archived_wal, 'last_failed_wal', last_failed_wal, 'ready_files', (SELECT count(*) FROM pg_ls_archive_statusdir() WHERE name LIKE '%.ready')) FROM pg_stat_archiver\""; }

echo "[1/5] 차단 전 상태"
backups > "${out}/backups-before.txt"
archiver > "${out}/archiver-before.json"
echo "  백업 $(wc -l < "${out}/backups-before.txt")개, 보관기: $(cat "${out}/archiver-before.json")"

echo "[2/5] DB → S3 연결 차단"
bk "sudo ufw insert 1 ${RULE}" >/dev/null
t_block="$(date +%s.%N)"
db "curl -s -o /dev/null --max-time 5 http://${BACKUP_IP}:8080" \
  && { echo "차단했는데도 DB에서 S3에 닿는다. 시험을 중단한다." >&2; exit 1; }
echo "  DB에서 S3 접속 불가 확인"

echo "[3/5] 차단된 채로 백업 실행 (제한 시간에 걸려 끝날 때까지 기다린다)"
# WAL 보관도 막히는지 보려면 쓰기가 있어야 한다. 주문 하나를 넣는다.
curl -sf --max-time 5 -X POST "http://192.168.80.11/orders" -H 'Content-Type: application/json' \
  -d "{\"item\":\"bkfail-${run_id}\",\"qty\":1}" >/dev/null
t0="$(date +%s.%N)"
# 두 백업을 동시에 시작한다. 차례로 돌리면 제한 시간만큼 두 번 기다려야 한다.
db "sudo systemctl start --no-block ti-pg-backup@delta ti-file-backup"
for unit in ti-pg-backup@delta ti-file-backup; do
  for _ in $(seq 1 120); do
    [[ "$(db "systemctl show -p ActiveState --value ${unit}")" == "activating" ]] || break
    sleep 5
  done
  took="$(echo "$(date +%s.%N) - ${t0}" | bc)"
  state="$(unit_state "${unit}")"
  echo "  ${unit}: 유닛 상태 '${state}', 시작 후 ${took}초에 확인"
  jq -n --arg unit "${unit}" --arg state "${state}" --arg took "${took}" \
    '{unit: $unit, unit_state: $state, seconds_until_observed_done: ($took | tonumber | . * 10 | round / 10)}' \
    > "${out}/unit-${unit%%@*}.json"
  db "sudo journalctl -u ${unit} --since '-12min' --no-pager -o short-iso | tail -n 20" > "${out}/journal-${unit%%@*}.txt"
done
db "cat /var/lib/ti-backup/pg-backup-delta.json" > "${out}/pg-backup-delta.failed.json"
db "cat /var/lib/ti-backup/file-backup.json" > "${out}/file-backup.failed.json"
echo "  결과 파일: delta exit_code=$(jq .exit_code "${out}/pg-backup-delta.failed.json"), file exit_code=$(jq .exit_code "${out}/file-backup.failed.json")"

archiver > "${out}/archiver-blocked.json"
echo "  차단 중 보관기: $(cat "${out}/archiver-blocked.json")"

echo "[4/5] 차단 해제"
unblock
trap - EXIT
t_unblock="$(date +%s.%N)"
bk "sudo ufw status numbered" > "${out}/ufw-after.txt"
backups > "${out}/backups-after-failure.txt"

# 밀린 WAL이 다 올라갈 때까지 기다린다. 보관기는 실패하면 최대 60초 쉬었다 다시 시도한다.
t_caught_up=""
for _ in $(seq 1 60); do
  if [[ "$(archiver | jq .ready_files)" == "0" ]]; then
    t_caught_up="$(date +%s.%N)"
    break
  fi
  sleep 3
done
archiver > "${out}/archiver-after.json"
echo "  해제 후 보관기: $(cat "${out}/archiver-after.json")"

echo "[5/5] 해제 후 백업 재실행"
rerun_rc=0
for unit in ti-pg-backup@delta ti-file-backup; do
  db "sudo systemctl start ${unit}" || rerun_rc=$?
done
db "cat /var/lib/ti-backup/pg-backup-delta.json" > "${out}/pg-backup-delta.recovered.json"
db "cat /var/lib/ti-backup/file-backup.json" > "${out}/file-backup.recovered.json"
backups > "${out}/backups-after-recovery.txt"

same_list="false"
cmp -s "${out}/backups-before.txt" "${out}/backups-after-failure.txt" && same_list="true"
jq -n \
  --arg run_id "${run_id}" \
  --slurpfile pg "${out}/unit-ti-pg-backup.json" --slurpfile file "${out}/unit-ti-file-backup.json" \
  --slurpfile pgf "${out}/pg-backup-delta.failed.json" --slurpfile ff "${out}/file-backup.failed.json" \
  --slurpfile pgr "${out}/pg-backup-delta.recovered.json" --slurpfile fr "${out}/file-backup.recovered.json" \
  --slurpfile a0 "${out}/archiver-before.json" --slurpfile a1 "${out}/archiver-blocked.json" --slurpfile a2 "${out}/archiver-after.json" \
  --arg same_list "${same_list}" --argjson rerun_rc "${rerun_rc}" \
  --arg blocked "$(echo "${t_unblock} - ${t_block}" | bc)" \
  --arg caught "$([[ -n "${t_caught_up}" ]] && echo "${t_caught_up} - ${t_unblock}" | bc || echo "")" \
  '{run_id: $run_id,
    blocked_seconds: ($blocked | tonumber | . * 10 | round / 10),
    pg_backup: {unit: $pg[0], status_file: $pgf[0]},
    file_backup: {unit: $file[0], status_file: $ff[0]},
    backup_list_unchanged_after_failure: ($same_list == "true"),
    archiver: {before: $a0[0], blocked: $a1[0], after: $a2[0]},
    seconds_unblock_to_wal_caught_up: ($caught | tonumber? // null | if . then (. * 10 | round / 10) else null end),
    rerun: {systemctl_rc: $rerun_rc, pg_exit_code: $pgr[0].exit_code, file_exit_code: $fr[0].exit_code}}' \
  > "${out}/result.json"
cat "${out}/result.json"
