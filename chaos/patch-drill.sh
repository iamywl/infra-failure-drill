#!/usr/bin/env bash
# 패치 훈련. 로드밸런서를 거쳐 부하를 건 채 웹 서버를 한 대씩 패치·재부팅하고, 실패한 요청을 센다.
#
#   chaos/patch-drill.sh naive      # 비교용: 로드밸런서와 맞추지 않고 그냥 패치하고 재부팅
#   chaos/patch-drill.sh rolling    # 무중단 절차: 미리 비우고 → 패치 → 재부팅 → 확인 → 복귀
#
# 환경 변수: RATE(초당 요청 수, 기본 10), FORCE_REBOOT(기본 true. 패치가 재부팅을 요구하지 않아도 재부팅한다),
#            SIMULATE_RESTART(기본 false. true면 올릴 패키지가 없어도 앱과 Nginx를 다시 시작해 패치 상황을 재현한다)
# 결과: docs/reports/patch/<실행 ID>-<방식>/ (loadgen.jsonl, patch.json, result.json, report.md)
#
# 주의: 웹 서버를 실제로 재부팅한다.
set -euo pipefail

mode="${1:-}"
case "${mode}" in
  naive) drain=false ;;
  rolling) drain=true ;;
  *) echo "사용법: $0 naive|rolling" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LB="http://192.168.80.51"
RATE="${RATE:-10}"
run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/patch/${run_id}-${mode}"
mkdir -p "${out}"

curl -sf --max-time 3 "${LB}/healthz" >/dev/null || { echo "로드밸런서가 응답하지 않는다. 시작하지 않는다." >&2; exit 1; }

echo "[1/4] 부하 시작 (초당 ${RATE}건, 로드밸런서 경유)"
python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}" --out "${out}/loadgen.jsonl" --rate "${RATE}" --targets "${LB}" \
  > "${out}/loadgen.summary" 2>&1 &
loadgen_pid=$!
trap 'kill "${loadgen_pid}" 2>/dev/null || true' EXIT
sleep 20

echo "[2/4] 패치 (${mode}, drain=${drain})"
t0="$(date +%s.%N)"
(cd "${ROOT}/ansible" && ansible-playbook rolling-patch.yml -e "drain=${drain}" \
  -e "force_reboot=${FORCE_REBOOT:-true}" -e "simulate_restart=${SIMULATE_RESTART:-false}" \
  -e "result_file=${out}/patch.json") > "${out}/patch.log" 2>&1 \
  || { echo "패치 플레이북이 실패했다. 로그: ${out}/patch.log" >&2; tail -n 30 "${out}/patch.log" >&2; exit 1; }
t1="$(date +%s.%N)"

echo "[3/4] 마무리 관찰 20초"
sleep 20
kill -TERM "${loadgen_pid}"
wait "${loadgen_pid}" || true
trap - EXIT
cat "${out}/loadgen.summary"

echo "[4/4] 분석"
python3 "${ROOT}/chaos/patch_report.py" "${out}" "${mode}" "${RATE}" "${t0}" "${t1}"
