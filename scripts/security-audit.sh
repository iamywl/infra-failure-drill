#!/usr/bin/env bash
# 모든 VM에서 Lynis 보안 점검을 돌리고 강화 지수(hardening index)와 지적 사항을 모은다.
# 하드닝을 적용하기 전과 후에 한 번씩 돌려 비교한다.
#
#   scripts/security-audit.sh before
#   scripts/security-audit.sh after
#
# 결과: docs/reports/hardening/<꼬리표>.json
set -euo pipefail

label="${1:?사용법: security-audit.sh <꼬리표>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="${ROOT}/docs/reports/hardening"
mkdir -p "${out}"

(cd "${ROOT}/ansible" && ansible-playbook security-audit.yml -e "result_file=${out}/${label}.json") > "${out}/${label}.log" 2>&1 \
  || { echo "점검 플레이북이 실패했다. 로그: ${out}/${label}.log" >&2; tail -n 20 "${out}/${label}.log" >&2; exit 1; }

jq -r 'to_entries[] | "  \(.key): 강화 지수 \(.value.hardening_index), 경고 \(.value.warnings | length)건, 제안 \(.value.suggestions | length)건"' "${out}/${label}.json"
