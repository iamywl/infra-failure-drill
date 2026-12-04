#!/usr/bin/env bash
# 알림 훈련. 장애를 하나씩 일부러 내고, 기대한 알림이 수신기까지 도착하는지와 걸린 시간을 잰다.
# 알림 규칙을 바꾼 뒤 같은 훈련을 다시 돌리면 전후를 비교할 수 있다(5단계).
#
#   chaos/alert-drill.sh                       # 전부
#   chaos/alert-drill.sh app-down db-down      # 고른 것만
#   LABEL=baseline chaos/alert-drill.sh        # 결과 디렉터리 이름에 꼬리표를 붙인다
#
# 시나리오: app-down, db-down, osd-down, s3-block, verify-fail, app-restart
#   app-restart는 반대 방향의 시험이다. 앱을 한 번 재시작하는 정도의 짧은 끊김에는 알림이 오지 않아야 한다.
# 결과: docs/reports/alerts/<실행 ID>[-꼬리표]/ (scenarios.jsonl, notifications.jsonl, result.json, report.md)
#
# 주의: 운영 서비스를 실제로 멈춘다. 이 실습 환경에서만 쓴다. 시나리오가 끝나면 원래대로 돌려놓는다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_IP="192.168.80.11"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
BACKUP_IP="192.168.80.31"
OBS_IP="192.168.80.41"
SINK_LOG="/var/log/ti-alerts/notifications.jsonl"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5)
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/alerts/${run_id}${LABEL:+-${LABEL}}"
mkdir -p "${out}"
S3_RULE="reject from ${DB_IP} to any port 8080 proto tcp"

firing() { curl -sf --max-time 5 "http://${OBS_IP}:9093/api/v2/alerts?active=true&silenced=false&inhibited=false" | jq -r '[.[].labels.alertname] | unique | join(",")'; }

# 시나리오 하나를 실행한다.
#   drill <이름> <유지 시간(초)> <기대하는 알림(쉼표로 구분)>
# 장애를 내는 함수 inject_<이름>과 되돌리는 함수 restore_<이름>이 있어야 한다.
drill() {
  local name="$1" hold="$2" expected="$3" fn="${1//-/_}"
  echo "===== ${name} (유지 ${hold}초, 기대: ${expected}) ====="
  local t_inject t_restore t_clear=""
  t_inject="$(date +%s.%N)"
  "inject_${fn}"
  sleep "${hold}"
  echo "  유지 시간 끝. 이때 통지 대상인 알림: $(firing)"
  # 억제된 알림까지 포함한 전체 상태를 남긴다. "오지 않은 알림"이 놓친 것인지 일부러 억제한 것인지 구분하는 근거다.
  curl -sf --max-time 5 "http://${OBS_IP}:9093/api/v2/alerts" \
    | jq '[.[] | {alertname: .labels.alertname, host: .labels.host, state: .status.state, inhibited_by: (.status.inhibitedBy | length)}]' \
    > "${out}/alerts-at-hold-end-${name}.json"
  echo "  억제된 알림: $(jq -r '[.[] | select(.state == "suppressed") | .alertname] | unique | join(",")' "${out}/alerts-at-hold-end-${name}.json")"
  t_restore="$(date +%s.%N)"
  "restore_${fn}"
  # 알림이 모두 해소될 때까지 기다린다. 다음 시나리오와 섞이지 않게 하기 위해서다.
  for _ in $(seq 1 60); do
    if [[ -z "$(firing)" ]]; then
      t_clear="$(date +%s.%N)"
      break
    fi
    sleep 5
  done
  [[ -n "${t_clear}" ]] || echo "  경고: 5분이 지나도 남은 알림이 있다: $(firing)"
  # 해소 통지가 수신기에 도착할 시간을 준다(Alertmanager가 묶음을 보내는 간격이 1분이다).
  sleep 75
  jq -cn --arg name "${name}" --arg expected "${expected}" --argjson hold "${hold}" \
    --argjson t_inject "${t_inject}" --argjson t_restore "${t_restore}" --argjson t_end "$(date +%s.%N)" \
    '{name: $name, expected: ($expected | split(",") | map(select(. != ""))), hold_seconds: $hold, t_inject: $t_inject, t_restore: $t_restore, t_end: $t_end}' \
    >> "${out}/scenarios.jsonl"
}

inject_app_down() { on "${WEB_IP}" "sudo systemctl stop tiapp"; }
restore_app_down() { on "${WEB_IP}" "sudo systemctl start tiapp"; }

# 배포나 패치 때 일어나는 수준의 짧은 끊김. 되돌릴 것이 없다.
inject_app_restart() { on "${WEB_IP}" "sudo systemctl restart tiapp"; }
restore_app_restart() { :; }

inject_db_down() { on "${DB_IP}" "sudo systemctl stop postgresql@16-main"; }
restore_db_down() { on "${DB_IP}" "sudo systemctl start postgresql@16-main"; }

# DB 서버(VM) 자체가 죽는 경우. 프로세스만 멈춘 db-down과 달리 DB 서버 안의 수집기도 함께 사라진다.
# 전원을 뽑은 것과 같다(virsh destroy). 다시 켜면 PostgreSQL이 충돌 복구를 거쳐 올라온다.
virsh_do() { if id -nG | grep -qw libvirt; then virsh -c qemu:///system "$@"; else sg libvirt -c "virsh -c qemu:///system $*"; fi; }
inject_db_vm_down() { virsh_do destroy ti-db-1 >/dev/null; }
restore_db_vm_down() {
  virsh_do start ti-db-1 >/dev/null
  for _ in $(seq 1 60); do curl -sf --max-time 2 "http://${WEB_IP}/healthz" >/dev/null && return 0; sleep 2; done
  echo "  경고: DB 서버를 다시 켠 뒤 2분 안에 서비스가 돌아오지 않았다" >&2
}

inject_osd_down() { on "${BACKUP_IP}" "sudo pkill -KILL -f 'ceph-osd --cluster ceph --id 1\$'"; }
restore_osd_down() { on "${BACKUP_IP}" "sudo systemctl reload snap.microceph.osd.service"; }

inject_s3_block() {
  on "${BACKUP_IP}" "sudo ufw insert 1 ${S3_RULE}" >/dev/null
  # WAL이 생기도록 주문 하나를 넣고, 백업도 하나 시작한다(제한 시간 300초 뒤 실패로 끝난다).
  curl -sf --max-time 5 -X POST "http://${WEB_IP}/orders" -H 'Content-Type: application/json' \
    -d "{\"item\":\"drill-${run_id}\",\"qty\":1}" >/dev/null
  on "${DB_IP}" "sudo systemctl start --no-block ti-pg-backup@delta"
}
restore_s3_block() {
  on "${BACKUP_IP}" "sudo ufw delete ${S3_RULE}" >/dev/null
  # 실패로 남은 백업 기록은 다음 성공이 덮어써야 알림이 풀린다.
  for _ in $(seq 1 40); do
    [[ "$(on "${DB_IP}" "systemctl show -p ActiveState --value ti-pg-backup@delta")" == "activating" ]] || break
    sleep 5
  done
  on "${DB_IP}" "sudo systemctl start ti-pg-backup@delta"
}

inject_verify_fail() { INJECT_FAULT=tamper_row "${ROOT}/backup/restore-verify.sh" > "${out}/verify-fail.txt" 2>&1 || true; }
restore_verify_fail() { "${ROOT}/backup/restore-verify.sh" > "${out}/verify-ok.txt" 2>&1; }

# 어떻게 끝나든 저장소 차단 규칙은 남기지 않는다.
# shellcheck disable=SC2317
cleanup() { on "${BACKUP_IP}" "sudo ufw delete ${S3_RULE}" >/dev/null 2>&1 || true; }
trap cleanup EXIT

before="$(firing)"
[[ -z "${before}" ]] || { echo "시작 전에 이미 발생 중인 알림이 있다: ${before}. 훈련하지 않는다." >&2; exit 1; }

scenarios=("$@")
[[ "${#scenarios[@]}" -gt 0 ]] || scenarios=(app-down db-down osd-down s3-block verify-fail)
t_start="$(date +%s.%N)"
for s in "${scenarios[@]}"; do
  case "${s}" in
    app-down) drill app-down 120 ServiceProbeFailed ;;
    db-down) drill db-down 120 PostgresDown,ServiceProbeFailed ;;
    db-vm-down) drill db-vm-down 150 PostgresDown ;;
    osd-down) drill osd-down 150 CephOsdDown,CephNotHealthy ;;
    s3-block) drill s3-block 400 WalArchiveStuck,BackupFailed ;;
    verify-fail) drill verify-fail 60 RestoreVerifyFailed ;;
    app-restart) drill app-restart 150 "" ;;
    *) echo "모르는 시나리오: ${s}" >&2; exit 2 ;;
  esac
done

on "${OBS_IP}" "cat ${SINK_LOG}" | jq -c --argjson t "${t_start}" 'select(.received_at >= $t)' > "${out}/notifications.jsonl"
cp "${ROOT}/observability/rules/ti.yml" "${out}/rules-used.yml"
cp "${ROOT}/observability/alertmanager.yml" "${out}/alertmanager-used.yml"
python3 "${ROOT}/chaos/alert_report.py" "${out}"
