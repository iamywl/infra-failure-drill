#!/usr/bin/env bash
# 드리프트 훈련. VM의 설정을 손으로 여섯 군데 어긋나게 만들고, 점검이 무엇을 잡고 무엇을 놓치는지 본다.
# 그다음 make config로 되돌리고 다시 점검한다.
#
#   chaos/drift-drill.sh
#
# 결과: docs/reports/drift/drill-<실행 ID>.json
#
# 주의: 실제로 보안 설정을 느슨하게 만든다. 끝나면 전부 되돌리고, 점검이 놓친 것은 스크립트가 직접 지운다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${ROOT}/docs/reports/drift"
SSH_OPTS=(-i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts" -o ConnectTimeout=5 -o LogLevel=ERROR)
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
on() { local ip="$1"; shift; ssh "${SSH_OPTS[@]}" "ops@${ip}" "$@"; }
run_id="$(date +%Y%m%d-%H%M%S)"
mkdir -p "${OUT}"

latest_json() { find "${OUT}" -maxdepth 1 -name '2*.json' | sort | tail -n 1; }
# 열어 둔 DB 포트를 닫는다. make config가 되돌리지 못하는 유일한 주입이라 정상 흐름에서도 부른다.
# shellcheck disable=SC2317
cleanup() { on 192.168.80.21 "sudo ufw delete allow 5432/tcp" >/dev/null 2>&1 || true; }
# 중간에 죽으면 주입한 여섯 가지를 직접 되돌린다. 예전에는 방화벽 규칙만 닫아서,
# 훈련이 make config 전에 끊기면 느슨해진 보안 설정 다섯 가지가 남았다(12/2 감사).
# shellcheck disable=SC2317
restore_all() {
  echo "훈련이 중간에 끝났다. 주입한 설정을 직접 되돌린다." >&2
  on 192.168.80.11 "sudo sed -i '/^PermitRootLogin yes\$/d' /etc/ssh/sshd_config.d/10-ti-hardening.conf" || true
  on 192.168.80.12 "sudo chmod 600 /etc/crontab" || true
  on 192.168.80.21 "sudo systemctl start ti-pg-backup-full.timer" || true
  on 192.168.80.41 "sudo augenrules --load >/dev/null" || true
  on 192.168.80.31 "sudo sysctl -q -w net.ipv4.conf.all.send_redirects=0" || true
  cleanup
}
trap restore_all EXIT

echo "[1/5] 어긋나게 만들기"
# 이름 | 호스트 | 종류 | 명령
drifts=(
  "sshd-file|ti-web-1|192.168.80.11|관리하는 파일의 내용|echo 'PermitRootLogin yes' | sudo tee -a /etc/ssh/sshd_config.d/10-ti-hardening.conf >/dev/null"
  "crontab-mode|ti-web-2|192.168.80.12|파일 권한|sudo chmod 644 /etc/crontab"
  "timer-stopped|ti-db-1|192.168.80.21|서비스 상태|sudo systemctl stop ti-pg-backup-full.timer"
  "audit-rules|ti-obs-1|192.168.80.41|커널에 적재된 감사 규칙|sudo auditctl -D >/dev/null"
  "sysctl-runtime|ti-backup-1|192.168.80.31|커널 매개변수의 실행 중 값(파일은 그대로)|sudo sysctl -q -w net.ipv4.conf.all.send_redirects=1"
  "extra-fw-rule|ti-db-1|192.168.80.21|코드에 없는 방화벽 규칙 추가|sudo ufw allow 5432/tcp >/dev/null"
)
for d in "${drifts[@]}"; do
  IFS='|' read -r _ host ip kind cmd <<< "${d}"
  on "${ip}" "${cmd}"
  echo "  ${host}: ${kind}"
done

echo "[2/5] 점검 (어긋난 상태)"
"${ROOT}/scripts/drift-check.sh" > "${OUT}/drill-${run_id}-check1.txt" 2>&1 && rc1=0 || rc1=$?
first="$(latest_json)"
echo "  종료 코드 ${rc1}, 결과 ${first##*/}"

echo "[3/5] 같은 상태에서 동작 확인(smoke)이 잡는 것"
"${ROOT}/scripts/smoke-test.sh" > "${OUT}/drill-${run_id}-smoke.txt" 2>&1 && smoke_rc=0 || smoke_rc=$?
grep "실패" "${OUT}/drill-${run_id}-smoke.txt" | sed 's/^/  /' || echo "  (실패 항목 없음)"

echo "[4/5] 되돌리기 (make config)"
(cd "${ROOT}/ansible" && ansible-playbook site.yml) > "${OUT}/drill-${run_id}-config.log" 2>&1
remaining_fw="$(on 192.168.80.21 "sudo ufw status | grep -c '^5432/tcp .*Anywhere' || true")"
remaining_sysctl="$(on 192.168.80.31 "sysctl -n net.ipv4.conf.all.send_redirects")"
cleanup
trap - EXIT

echo "[5/5] 다시 점검"
"${ROOT}/scripts/drift-check.sh" > "${OUT}/drill-${run_id}-check2.txt" 2>&1 && rc2=0 || rc2=$?
second="$(latest_json)"
echo "  종료 코드 ${rc2}, 결과 ${second##*/}"

# 주입한 것마다, 그 호스트에서 점검이 무엇이든 잡았는지 본다.
injected="$(printf '%s\n' "${drifts[@]}" | jq -R 'split("|") | {name: .[0], host: .[1], kind: .[3]}' | jq -s .)"
jq -n --arg run_id "${run_id}" --argjson injected "${injected}" \
  --slurpfile a "${first}" --slurpfile b "${second}" \
  --argjson rc1 "${rc1}" --argjson rc2 "${rc2}" --argjson smoke_rc "${smoke_rc}" \
  --arg smoke_failed "$(grep '실패 ' "${OUT}/drill-${run_id}-smoke.txt" | sed 's/^ *실패 *//' | paste -sd';' || true)" \
  --arg remaining_fw "${remaining_fw}" --arg remaining_sysctl "${remaining_sysctl}" \
  '{run_id: $run_id, injected: $injected,
    first_check: {file: $a[0].run_id, exit_code: $rc1,
      found: ($a[0].hosts | to_entries | map({host: .key, changed: [.value.changed[].task], failed: [.value.failed[].task]}) | map(select((.changed + .failed) | length > 0)))},
    smoke_while_drifted: {exit_code: $smoke_rc, failed_checks: ($smoke_failed | split(";") | map(select(. != "")))},
    after_make_config: {extra_firewall_rule_still_present: ($remaining_fw != "0"), send_redirects_runtime_value: $remaining_sysctl},
    second_check: {file: $b[0].run_id, exit_code: $rc2, drift: $b[0].drift}}' > "${OUT}/drill-${run_id}.json"
cat "${OUT}/drill-${run_id}.json"
