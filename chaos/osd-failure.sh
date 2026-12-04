#!/usr/bin/env bash
# 백업 저장소(Ceph)의 디스크 1개 장애 시험.
# OSD 3개 중 하나를 강제 종료한 채로(2/3) 백업과 복구 검증이 되는지,
# OSD를 되살린 뒤 HEALTH_OK로 돌아오는지 본다.
#
#   chaos/osd-failure.sh        # osd.1을 죽인다
#   OSD_ID=2 chaos/osd-failure.sh
#
# 결과: docs/reports/storage/<실행 ID>-osd-failure/ (events.jsonl, 단계별 ceph 상태, result.json)
#
# 주의: 백업 저장소의 복제본 하나를 실제로 내린다. 시험 중 디스크가 하나 더 죽으면 저장소가 멈춘다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OSD_ID="${OSD_ID:-1}"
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
out="${ROOT}/docs/reports/storage/${run_id}-osd-failure"
mkdir -p "${out}"
events="${out}/events.jsonl"

# 사건 하나를 시각과 함께 기록한다. 값은 JSON 조각으로 넘긴다.
event() { printf '{"t": %s, "event": "%s", "data": %s}\n' "$(date +%s.%N)" "$1" "${2:-null}" >> "${events}"; }
osd_up() { bk "sudo ceph osd dump --format json" | jq -e ".osds[] | select(.osd == ${OSD_ID}) | .up == 1" >/dev/null; }
osd_pid() { bk "pgrep -f 'ceph-osd --cluster ceph --id ${OSD_ID}\$'" || true; }
health() { bk "sudo ceph health" | awk '{print $1}'; }
snapshot() { bk "sudo ceph -s; echo; sudo ceph osd tree" > "${out}/ceph-$1.txt"; }

echo "[1/6] 사전 점검"
h="$(health)"
[[ "${h}" == "HEALTH_OK" ]] || { echo "시작 전 상태가 ${h}다. 시험하지 않는다." >&2; exit 1; }
pid_before="$(osd_pid)"
[[ -n "${pid_before}" ]] || { echo "osd.${OSD_ID} 프로세스를 찾지 못했다." >&2; exit 1; }
snapshot before
event start "{\"osd\": ${OSD_ID}, \"pid\": ${pid_before}}"

echo "[2/6] osd.${OSD_ID} 강제 종료 (pid ${pid_before})"
t_kill="$(bk "date +%s.%N; sudo kill -KILL ${pid_before}")"
event osd_killed "{\"t_on_host\": ${t_kill}}"

echo "[3/6] 60초 동안 관찰: Ceph가 down을 알아채는가, 프로세스가 스스로 다시 뜨는가"
t_down=""
respawned="false"
for _ in $(seq 1 30); do
  if [[ -z "${t_down}" ]] && ! osd_up; then
    t_down="$(date +%s.%N)"
    event osd_marked_down null
    echo "  down으로 표시됨 (종료 후 $(echo "${t_down} - ${t_kill}" | bc)초)"
  fi
  if [[ -n "$(osd_pid)" ]]; then
    respawned="true"
    event osd_respawned_by_itself null
    echo "  프로세스가 스스로 다시 떴다"
    break
  fi
  sleep 2
done
snapshot degraded
health_degraded="$(health)"
echo "  상태: ${health_degraded}, 스스로 재시작: ${respawned}"

delta_rc="skipped"
verify_rc="skipped"
restic_rc="skipped"
if [[ "${respawned}" == "false" ]]; then
  echo "[4/6] 2/3 상태에서 백업과 복구 검증"
  delta_rc=0
  db "sudo systemctl start ti-pg-backup@delta" || delta_rc=$?
  db "cat /var/lib/ti-backup/pg-backup-delta.json" > "${out}/pg-backup-delta.json"
  event delta_backup "{\"systemctl_rc\": ${delta_rc}, \"status\": $(cat "${out}/pg-backup-delta.json")}"
  echo "  DB 변경분 백업: systemctl 종료 코드 ${delta_rc}"

  restic_rc=0
  db "sudo systemctl start ti-file-backup" || restic_rc=$?
  db "cat /var/lib/ti-backup/file-backup.json" > "${out}/file-backup.json"
  event file_backup "{\"systemctl_rc\": ${restic_rc}, \"status\": $(cat "${out}/file-backup.json")}"
  echo "  파일 백업: systemctl 종료 코드 ${restic_rc}"

  verify_rc=0
  "${ROOT}/backup/restore-verify.sh" > "${out}/restore-verify.txt" 2>&1 || verify_rc=$?
  event restore_verify "{\"rc\": ${verify_rc}}"
  echo "  복구 검증: 종료 코드 ${verify_rc}"
  grep -E "판정|통과|실패|리포트" "${out}/restore-verify.txt" | sed 's/^/    /' || true
  snapshot degraded-after-io
else
  echo "[4/6] 건너뜀: OSD가 스스로 돌아와 2/3 상태를 유지할 수 없었다"
fi

echo "[5/6] OSD 되살리기"
recovery_method="self"
t_revive="$(date +%s.%N)"
if [[ -z "$(osd_pid)" ]]; then
  # osd.start는 SIGHUP을 받으면 떠 있지 않은 OSD만 다시 띄운다. 다른 OSD를 건드리지 않는 방법부터 쓴다.
  recovery_method="systemctl reload snap.microceph.osd"
  bk "sudo systemctl reload snap.microceph.osd.service" || true
  sleep 10
  if [[ -z "$(osd_pid)" ]]; then
    recovery_method="snap restart microceph.osd"
    echo "  reload로 뜨지 않았다. OSD 서비스 전체를 재시작한다."
    bk "sudo snap restart microceph.osd"
  fi
fi
event osd_revive "{\"method\": \"${recovery_method}\"}"
echo "  방법: ${recovery_method}"

echo "[6/6] HEALTH_OK 회복 대기 (최대 10분)"
t_ok=""
for _ in $(seq 1 120); do
  if [[ "$(health)" == "HEALTH_OK" ]]; then
    t_ok="$(date +%s.%N)"
    break
  fi
  sleep 5
done
snapshot after
event finished "{\"health\": \"$(health)\"}"

jq -n \
  --arg run_id "${run_id}" --argjson osd "${OSD_ID}" \
  --arg respawned "${respawned}" --arg health_degraded "${health_degraded}" \
  --arg delta_rc "${delta_rc}" --arg restic_rc "${restic_rc}" --arg verify_rc "${verify_rc}" \
  --arg method "${recovery_method}" \
  --arg down_after "$([[ -n "${t_down}" ]] && echo "${t_down} - ${t_kill}" | bc || echo "")" \
  --arg degraded_for "$(echo "${t_revive} - ${t_kill}" | bc)" \
  --arg ok_after "$([[ -n "${t_ok}" ]] && echo "${t_ok} - ${t_revive}" | bc || echo "")" \
  '{run_id: $run_id, osd: $osd, respawned_by_itself: ($respawned == "true"),
    seconds_until_marked_down: ($down_after | tonumber? // null),
    health_while_degraded: $health_degraded,
    delta_backup_rc: $delta_rc, file_backup_rc: $restic_rc, restore_verify_rc: $verify_rc,
    revive_method: $method,
    seconds_degraded: ($degraded_for | tonumber | . * 10 | round / 10),
    seconds_revive_to_health_ok: ($ok_after | tonumber? // null)}' > "${out}/result.json"
cat "${out}/result.json"
[[ -n "${t_ok}" ]] || { echo "10분 안에 HEALTH_OK로 돌아오지 않았다." >&2; exit 1; }
