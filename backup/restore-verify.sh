#!/usr/bin/env bash
# 복구 검증 파이프라인.
#   1) 격리 네트워크에 VM을 새로 만든다.
#   2) 운영 DB에 표식을 넣고 기준값을 기록한다.
#   3) 최신 백업을 VM에 복원하고 WAL을 재생한다.
#   4) 복원본을 기준값과 비교하고 구조를 검사한다.
#   5) 결과를 JSON과 Markdown 리포트로 남긴다.
#   6) VM을 지운다.
# 검증이 하나라도 실패하면 0이 아닌 값으로 끝난다.
#
#   backup/restore-verify.sh          # 실행
#   KEEP=1 backup/restore-verify.sh   # 끝난 뒤 VM을 남겨 둔다(직접 들어가 살펴볼 때)
#   INJECT_FAULT=tamper_row backup/restore-verify.sh
#                                     # 복원본을 일부러 훼손해 검증이 실패로 잡아내는지 시험한다
#   INJECT_FAULT=wrong_key backup/restore-verify.sh
#                                     # 틀린 암호화 키로 복원을 시도한다(복원 자체가 실패해야 한다)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF=(terraform "-chdir=${ROOT}/terraform/restore")
REPORT_DIR="${ROOT}/docs/reports/restore-verify"
RESTORE_IP="192.168.81.10"
KNOWN_HOSTS="${HOME}/.ssh/ti_known_hosts"

run_id="$(date +%Y%m%d-%H%M%S)"
result="${REPORT_DIR}/${run_id}.json"
report="${REPORT_DIR}/${run_id}.md"
log="${REPORT_DIR}/${run_id}.log"
mkdir -p "${REPORT_DIR}"

# 결과를 지표 저장소에 넣는다. 관측 서버가 내려가 있어도 검증 자체는 실패로 만들지 않는다.
#   push_metrics <통과 1|실패 0> [복원 소요 초] [파이프라인 전체 초]
METRICS_URL="${METRICS_URL:-http://192.168.80.41:8428/api/v1/import/prometheus}"
push_metrics() {
  {
    echo "ti_restore_verify_passed $1"
    echo "ti_restore_verify_last_run_timestamp_seconds $(date +%s)"
    [[ -n "${2:-}" ]] && echo "ti_restore_verify_restore_seconds $2"
    [[ -n "${3:-}" ]] && echo "ti_restore_verify_pipeline_seconds $3"
  } | curl -sf --max-time 5 --data-binary @- "${METRICS_URL}" \
    || echo "경고: 복구 검증 결과를 지표 저장소에 넣지 못했다 (${METRICS_URL})" >&2
}

forget_host_key() {
  # VM을 만들 때마다 호스트 키가 바뀐다. 예전 키가 남아 있으면 SSH가 접속을 거부한다.
  ssh-keygen -f "${KNOWN_HOSTS}" -R "${RESTORE_IP}" >/dev/null 2>&1 || true
}

# trap이 부르는 함수라 shellcheck는 닿지 않는 코드로 본다.
# shellcheck disable=SC2317
cleanup() {
  if [[ "${KEEP:-0}" == "1" ]]; then
    echo "KEEP=1: VM을 남겨 둔다 (ops@${RESTORE_IP}). 지우려면: terraform -chdir=terraform/restore destroy"
  else
    echo "[정리] 복구 검증 VM 삭제"
    "${TF[@]}" destroy -input=false -auto-approve >/dev/null
  fi
  forget_host_key
}
trap cleanup EXIT

echo "[1/4] 격리 VM 생성 (run_id=${run_id})"
"${TF[@]}" init -input=false >/dev/null
# 이전 실행의 VM이 남아 있으면 지운다. 매번 빈 VM에서 시작해야 검증이 의미가 있다.
"${TF[@]}" destroy -input=false -auto-approve >/dev/null
forget_host_key
t0="$(date +%s.%N)"
"${TF[@]}" apply -input=false -auto-approve >/dev/null
t1="$(date +%s.%N)"
vm_create="$(echo "${t1} - ${t0}" | bc)"

echo "[2/4] 복원과 검증"
rc=0
(cd "${ROOT}/ansible" && ansible-playbook restore-verify.yml \
  -e "run_id=${run_id}" -e "result_file=${result}" -e "vm_create_seconds=${vm_create}" \
  -e "inject_fault=${INJECT_FAULT:-}" -e "vm_created_at=${t1}") \
  > "${log}" 2>&1 || rc=$?
t2="$(date +%s.%N)"

if [[ ! -f "${result}" ]]; then
  echo "복구 검증이 결과 파일을 만들지 못하고 끝났다 (ansible exit ${rc}). 로그: ${log}" >&2
  tail -n 25 "${log}" >&2
  push_metrics 0
  exit 1
fi

echo "[3/4] 리포트 작성"
total="$(echo "${t2} - ${t0}" | bc)"
python3 "${ROOT}/backup/render_report.py" "${result}" "${total}" > "${report}"
cp "${report}" "${REPORT_DIR}/latest.md"

echo "[4/4] 결과"
python3 "${ROOT}/backup/render_report.py" --summary "${result}" "${total}"
echo "리포트: ${report}"

# 판정은 리포트 생성기가 내린다(기대값과 실제값이 모두 같아야 통과).
verdict=0
python3 "${ROOT}/backup/render_report.py" --check "${result}" "${total}" || verdict=$?
restore_seconds="$(jq -r '.timings_seconds.restore_start_to_writable' "${result}")"
push_metrics "$((verdict == 0 ? 1 : 0))" "${restore_seconds}" "${total}"
exit "${verdict}"
