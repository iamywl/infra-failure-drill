#!/usr/bin/env bash
# 드리프트 점검. VM의 실제 상태가 코드(Ansible)가 선언한 상태와 어긋났는지 본다.
# 아무것도 바꾸지 않는다. Ansible을 점검 모드(--check --diff)로 돌려 "적용하면 바뀔 것"을 모은다.
#
#   scripts/drift-check.sh        # 어긋난 것이 있으면 종료 코드 1
#
# 결과: docs/reports/drift/<실행 ID>.json (호스트별로 어긋난 작업과 차이), latest.md
# 지표: ti_drift_changed_tasks{host}, ti_drift_failed_tasks{host} → 알림 ConfigDrift
#       ti_drift_last_run_timestamp_seconds → DriftCheckStale, ti_drift_ansible_exit_code → DriftCheckFailed
#
# 고치는 방법은 둘 중 하나다. 코드가 맞으면 make config로 되돌리고, VM 쪽 변경이 맞으면 코드에 반영한다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${ROOT}/docs/reports/drift"
METRICS_URL="${METRICS_URL:-http://192.168.80.41:8428/api/v1/import/prometheus}"
run_id="$(date +%Y%m%d-%H%M%S)"
mkdir -p "${OUT}"
raw="$(mktemp)"
trap 'rm -f "${raw}"' EXIT

rc=0
(cd "${ROOT}/ansible" && ANSIBLE_STDOUT_CALLBACK=json ANSIBLE_CALLBACKS_ENABLED="" \
  ansible-playbook site.yml --check --diff) > "${raw}" 2>/dev/null || rc=$?

python3 "${ROOT}/scripts/drift_report.py" "${raw}" "${run_id}" "${rc}" "${OUT}"

# 호스트별 어긋난 작업 수를 지표로 넣는다. 관측 서버에 닿지 못해도 점검 결과는 바꾸지 않는다.
jq -r '.hosts | to_entries[] | "ti_drift_changed_tasks{host=\"\(.key)\"} \(.value.changed | length)\nti_drift_failed_tasks{host=\"\(.key)\"} \(.value.failed | length)"' \
  "${OUT}/${run_id}.json" \
  | { cat; echo "ti_drift_last_run_timestamp_seconds $(date +%s)"; echo "ti_drift_ansible_exit_code ${rc}"; } \
  | curl -sf --max-time 5 --data-binary @- "${METRICS_URL}" \
  || echo "경고: 점검 결과를 지표 저장소에 넣지 못했다" >&2

jq -e '.drift == false' "${OUT}/${run_id}.json" >/dev/null
