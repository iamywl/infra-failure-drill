#!/usr/bin/env bash
# 시나리오 C: 운영 WAL-G 암호화 키를 교체(V1 → V2)한 뒤, 옛 키·새 키로 만든 백업이 실제로 복원되는가.
#
#   chaos/key-rotation-restore.sh                       # 1차: 키 교체부터 복원 여섯 가지까지
#   chaos/key-rotation-restore.sh recheck <1차 결과 디렉터리>
#                                                       # 고친 뒤 다시 보기(키는 바꾸지 않는다). 운영과 같은 구성
#                                                       # (V2 키 + 옛 키 목록)으로 r1 최신, r2 1차의 교체 전 시점
#
# 무엇을 바꾸는가: 운영 DB(ti-db-1)의 WAL-G 암호화 키를 실제로 새 키(V2)로 바꾸고 되돌리지 않는다
# (scripts/rotate-walg-key.sh --skip-full-backup). 옛 키(V1)는 ansible/.secrets/walg_encryption_key.v<N>에 남는다.
# 운영 DB를 멈추지 않는다. 복원은 모두 격리 VM(ti-restore-1, 192.168.81.10)에서 하고, 끝나면 VM을 지운다.
# 부하 생성기가 로드밸런서로 주문을 넣는다(사용자 요청은 실패하지 않아야 한다).
#
# 흐름
#   1) 사전 점검(서비스, 백업 목록, 보관 실패 횟수)
#   2) 부하 시작 → V1로 전체 백업 → 기준점 P1(교체 전 시점)
#   3) 키 교체(V2). 1차 실험이라 "즉시 전체 백업"을 일부러 빼고, 대신 변경분(delta) 백업을 받는다
#   4) 부하 멈추고 기준점 P2(교체 뒤 최신)
#   5) 격리 VM 생성, 복원 네 가지
#        c1 V1 키, V1 전체 백업, 목표 시각 P1        가설: 성공
#        c2 V2 키, 최신 백업(V1 전체 위의 V2 변경분)  가설: 실패(전체 백업 부분이 V1)
#        c3 V1 키, 최신 백업(같은 변경분)             가설: 실패(변경분 부분이 V2)
#        c4 V1 키, V1 전체 백업, 최신까지 재생         가설: 교체 뒤 WAL(V2)에서 복구가 중단(조용히 성공하면 안 된다)
#   6) 부하 다시 → V2로 전체 백업(정식 절차의 마지막 단계) → 부하 멈추고 기준점 P3
#   7) 복원 두 가지
#        c5 V2 키, 최신 백업(V2 전체), 최신까지       가설: 성공
#        c6 엉뚱한 32자 키, 최신 백업                가설: 제한 시간(walg_fetch_timeout) 안에 실패
#   8) VM 삭제, 리포트
#
# 기준점(P1~P3)은 운영 DB에서 주문 테이블을 잠깐 잠근 채 시각·건수·최대 id·요약값(MD5)을 함께 읽고,
# 그 WAL을 저장소에 올린 것까지 확인한 값이다. 복원본이 같은 시점에서 같은 값을 내면 맞게 복원된 것이다.
#
# 결과: docs/reports/key-rotation/<실행 ID>/ (result.json, summary.md, 경우별 case-*.json, 근거 파일).
# 실행 ID는 호스트 시각(UTC)이다.
set -euo pipefail

mode="${1:-full}"
prev=""
case "${mode}" in
  full) ;;
  recheck)
    prev="${2:-}"
    [[ -f "${prev}/snap-p1.json" && -f "${prev}/rotate.json" ]] || { echo "사용법: $0 recheck <1차 결과 디렉터리>" >&2; exit 2; }
    prev="$(cd "${prev}" && pwd)" ;;
  *) echo "사용법: $0 [recheck <1차 결과 디렉터리>]" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
LB="192.168.80.51"
RESTORE_IP="192.168.81.10"
RATE="${RATE:-5}"
KEY_V2="${ROOT}/ansible/.secrets/walg_encryption_key"
KNOWN_HOSTS="${HOME}/.ssh/ti_known_hosts"
TF=(terraform "-chdir=${ROOT}/terraform/restore")
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${KNOWN_HOSTS}"
  -o ConnectTimeout=5 -o BatchMode=yes -o LogLevel=ERROR "ops@${DB_IP}")
# 원격에서 실행할 명령 문자열을 이쪽에서 조립해 넘긴다(의도한 동작).
# shellcheck disable=SC2029
db() { "${SSH[@]}" "$@"; }
psql_q() { db "sudo -u postgres psql -X -q -At -c \"$1\""; }

run_id="$(date +%Y%m%d-%H%M%S)"
out="${ROOT}/docs/reports/key-rotation/${run_id}${prev:+-recheck}"
mkdir -p "${out}"
events="${out}/events.jsonl"
: > "${events}"

now() { date +%s.%N; }
mark() { printf '{"event":"%s","t":%s,"value":"%s"}\n' "$1" "${2:-$(now)}" "${3:-}" >> "${events}"; }
healthy() { curl -sf --max-time 2 "http://${LB}/healthz" >/dev/null; }
backups() { db 'sudo -u postgres walg backup-list --detail --json 2>/dev/null'; }
archiver() { psql_q "SELECT json_build_object('archived', archived_count, 'failed', failed_count, 'last_archived_wal', last_archived_wal, 'last_failed_wal', last_failed_wal) FROM pg_stat_archiver"; }
forget_host_key() { ssh-keygen -f "${KNOWN_HOSTS}" -R "${RESTORE_IP}" >/dev/null 2>&1 || true; }

# 기준점: 주문 쓰기를 잠깐 막고 시각·건수·요약값을 한 트랜잭션에서 읽는다(restore-verify.yml과 같은 방식).
# 그 뒤 WAL을 전환하고 저장소에 올라갈 때까지 기다린다.
snapshot() {
  local name="$1" seg ok=0
  db "sudo -u postgres psql -X -q -At -v ON_ERROR_STOP=1 -d orders" > "${out}/snap-${name}.json" <<'SQL'
BEGIN;
LOCK TABLE orders IN SHARE MODE;
SELECT json_build_object(
  't', to_char(clock_timestamp() AT TIME ZONE 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
  'count', count(*),
  'max_id', coalesce(max(id), 0),
  'digest', coalesce(sum(('x' || substr(md5(id || ':' || item || ':' || qty || ':' || checksum), 1, 15))::bit(60)::bigint), 0)::text
) FROM orders;
COMMIT;
SQL
  seg="$(psql_q "SELECT pg_walfile_name(pg_switch_wal())")"
  for _ in $(seq 1 45); do
    [[ "$(psql_q "SELECT last_archived_wal >= '${seg}' FROM pg_stat_archiver")" == "t" ]] && { ok=1; break; }
    sleep 2
  done
  [[ "${ok}" -eq 1 ]] || { echo "기준점 ${name}의 WAL(${seg})이 저장소에 올라가지 않았다" >&2; exit 1; }
  mark "snapshot_${name}" "$(now)" "${seg}"
  echo "  기준점 ${name}: $(cat "${out}/snap-${name}.json"), WAL ${seg} 보관됨"
}

# 백업 하나를 받고 결과 파일의 종료 코드와 백업 이름을 돌려준다.
pg_backup() {
  local kind="$1"
  db "sudo systemctl start ti-pg-backup@${kind}" || true
  db "cat /var/lib/ti-backup/pg-backup-${kind}.json" > "${out}/backup-${kind}-$2.json"
  mark "backup_${kind}_$2" "$(now)" "$(jq -r '"\(.exit_code) \(.latest_backup)"' "${out}/backup-${kind}-$2.json")"
  echo "  ${kind} 백업($2): 종료 코드 $(jq -r .exit_code "${out}/backup-${kind}-$2.json"), $(jq -r .latest_backup "${out}/backup-${kind}-$2.json")"
}

loadgen_pid=""
start_load() {
  python3 "${ROOT}/chaos/loadgen.py" --run-id "${run_id}-$1" --out "${out}/loadgen-$1.jsonl" --rate "${RATE}" \
    --targets "http://${LB}" > "${out}/loadgen-$1.summary" 2>&1 &
  loadgen_pid=$!
  mark "loadgen_start_$1"
}
stop_load() {
  kill -TERM "${loadgen_pid}"
  wait "${loadgen_pid}" || true
  loadgen_pid=""
  mark "loadgen_stop_$1"
  tail -n 3 "${out}/loadgen-$1.summary" | sed 's/^/  /'
}

# 경우 하나: 이름, 키 이름, 키 파일, 백업 이름, 목표 시각(빈 값이면 최신), 기준점 이름[, 옛 키 목록도 둘지 true]
run_case() {
  local name="$1" label="$2" keyfile="$3" backup="$4" target="$5" snap="$6" keyring="${7:-false}" rc=0
  local extra=(-e "case_name=${name}" -e "key_label=${label}" -e "key_file=${keyfile}" -e "backup_name=${backup}"
    -e "expected_file=${out}/snap-${snap}.json" -e "result_file=${out}/case-${name}.json")
  [[ -n "${target}" ]] && extra+=(-e "target_time=${target}")
  extra+=(-e "use_keyring=${keyring}")
  echo "  [${name}] 키 ${label}, 백업 ${backup}, 목표 ${target:-최신}, 기준점 ${snap}"
  mark "case_start_${name}"
  (cd "${ROOT}/ansible" && ansible-playbook key-restore-check.yml "${extra[@]}") > "${out}/case-${name}.log" 2>&1 || rc=$?
  mark "case_end_${name}" "$(now)" "${rc}"
  if [[ "${rc}" -ne 0 || ! -f "${out}/case-${name}.json" ]]; then
    echo "실험 장치가 실패했다(경우 ${name}, ansible 종료 코드 ${rc}). 로그: ${out}/case-${name}.log" >&2
    tail -n 25 "${out}/case-${name}.log" >&2
    exit 1
  fi
  jq -r '"    내려받기 종료 코드 \(.fetch.exit_code)(\(.fetch.seconds)초), 쓰기 가능 \(.writable), 복원 \(.restore_seconds)초, 기준과 일치 \(.matches_expected), 복원본 \(.restored)"' \
    "${out}/case-${name}.json"
}

wrong_key=""
vm_made=0
finished=0
on_exit() {
  if [[ -n "${loadgen_pid}" ]]; then kill "${loadgen_pid}" 2>/dev/null || true; fi
  if [[ -n "${wrong_key}" ]]; then rm -f "${wrong_key}"; fi
  if [[ "${vm_made}" -eq 1 ]]; then
    echo "[정리] 격리 VM 삭제"
    "${TF[@]}" destroy -input=false -auto-approve >/dev/null || echo "격리 VM 삭제 실패: terraform -chdir=terraform/restore destroy" >&2
    forget_host_key
  fi
  if [[ "${finished}" -ne 1 ]]; then
    echo "" >&2
    echo "!! 훈련이 끝나지 않았다. 운영 DB는 멈추지 않았다. 키가 이미 바뀌었는지 확인한다:" >&2
    echo "   ls ansible/.secrets/walg_encryption_key*   (v<N> 파일이 있으면 교체됨, 운영은 새 키로 백업 중)" >&2
    echo "   새 키만으로 복원할 수 있게 하려면: ssh ops@${DB_IP} sudo systemctl start ti-pg-backup@full" >&2
  fi
}
trap on_exit EXIT

make_vm() {
  "${TF[@]}" init -input=false >/dev/null
  "${TF[@]}" destroy -input=false -auto-approve >/dev/null
  forget_host_key
  vm_made=1
  local t0
  t0="$(now)"
  "${TF[@]}" apply -input=false -auto-approve >/dev/null
  mark vm_created "$(now)" "$(echo "$(now) - ${t0}" | bc)"
}

if [[ "${mode}" == "recheck" ]]; then
  # 키는 바꾸지 않는다. 고친 구성(ti-wal-restore가 옛 키 목록으로 다시 시도)으로 1차에서 실패한 c5와 같은 복원,
  # 그리고 운영 구성 그대로(V2 키 + 옛 키 목록) 교체 전 백업으로 시점 복구가 되는지 본다.
  echo "[1/4] 사전 점검과 기준점 P4 (run_id=${run_id}, 1차 ${prev##*/})"
  healthy || { echo "서비스가 이미 비정상이다. 시작하지 않는다." >&2; exit 1; }
  cp "${prev}/snap-p1.json" "${out}/snap-p1.json"
  cp "${prev}/rotate.json" "${out}/rotate.json"
  echo "${prev#"${ROOT}/"}" > "${out}/previous-run.txt"
  backups > "${out}/backups-0-before.json"
  archiver > "${out}/archiver-0-before.json"
  snapshot p4
  echo "[2/4] 격리 VM 생성"
  make_vm
  echo "[3/4] 복원 두 가지(운영과 같은 구성: V2 키 + 옛 키 목록)"
  run_case r1-v2-keyring-latest V2 "${KEY_V2}" LATEST "" p4 true
  v1_full="$(jq -r .latest_backup "${prev}/backup-full-v1.json")"
  run_case r2-v2-keyring-v1-backup V2 "${KEY_V2}" "${v1_full}" "$(jq -r .t "${prev}/snap-p1.json")" p1 true
  echo "[4/4] 리포트"
  archiver > "${out}/archiver-2-after.json"
  finished=1
  python3 "${ROOT}/chaos/key_rotation_report.py" "${out}" "${run_id}"
  echo "리포트: ${out}/summary.md"
  exit 0
fi

echo "[1/8] 사전 점검 (run_id=${run_id})"
healthy || { echo "서비스가 이미 비정상이다. 시작하지 않는다." >&2; exit 1; }
backups > "${out}/backups-0-before.json"
archiver > "${out}/archiver-0-before.json"
echo "  백업 $(jq length "${out}/backups-0-before.json")개, 보관 상태 $(cat "${out}/archiver-0-before.json")"

echo "[2/8] 부하 시작(초당 ${RATE}건) → V1 전체 백업 → 기준점 P1"
start_load a
sleep 20
pg_backup full v1
v1_full="$(jq -r .latest_backup "${out}/backup-full-v1.json")"
[[ "$(jq -r .exit_code "${out}/backup-full-v1.json")" == "0" ]] || { echo "V1 전체 백업이 실패했다" >&2; exit 1; }
sleep 20
snapshot p1
sleep 15

echo "[3/8] 키 교체(V1 → V2, 전체 백업 없이)"
mark rotate_start
"${ROOT}/scripts/rotate-walg-key.sh" --skip-full-backup > "${out}/rotate.out" 2> "${out}/rotate.err" \
  || { echo "키 교체가 실패했다" >&2; cat "${out}/rotate.out" "${out}/rotate.err" >&2; exit 1; }
mark rotate_end
tail -n 1 "${out}/rotate.out" > "${out}/rotate.json"
sed '$d' "${out}/rotate.out" | sed 's/^/  /'
key_v1="${ROOT}/$(jq -r .old_key_file "${out}/rotate.json")"
[[ -s "${key_v1}" ]] || { echo "옛 키 보관본이 없다: ${key_v1}" >&2; exit 1; }
sleep 20
pg_backup delta v2
sleep 20

echo "[4/8] 부하 멈춤 → 기준점 P2(교체 뒤 최신)"
stop_load a
snapshot p2
backups > "${out}/backups-1-after-rotation.json"
archiver > "${out}/archiver-1-after-rotation.json"

echo "[5/8] 격리 VM 생성과 복원 네 가지"
make_vm
run_case c1-v1-before-rotation V1 "${key_v1}" "${v1_full}" "$(jq -r .t "${out}/snap-p1.json")" p1
run_case c2-v2-latest V2 "${KEY_V2}" LATEST "" p2
run_case c3-v1-latest V1 "${key_v1}" LATEST "" p2
run_case c4-v1-full-to-latest V1 "${key_v1}" "${v1_full}" "" p2

echo "[6/8] 부하 다시 → V2 전체 백업 → 기준점 P3"
start_load b
sleep 15
pg_backup full v2
[[ "$(jq -r .exit_code "${out}/backup-full-v2.json")" == "0" ]] || { echo "V2 전체 백업이 실패했다" >&2; exit 1; }
sleep 20
stop_load b
snapshot p3
backups > "${out}/backups-2-after-v2-full.json"

echo "[7/8] 복원 두 가지"
run_case c5-v2-latest-after-full V2 "${KEY_V2}" LATEST "" p3
wrong_key="$(mktemp)"
(set +o pipefail; LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 32 > "${wrong_key}")
run_case c6-wrong-key WRONG "${wrong_key}" LATEST "" p3

echo "[8/8] 운영 상태와 리포트"
archiver > "${out}/archiver-2-after.json"
healthy || echo "경고: 끝난 뒤 서비스가 비정상이다" >&2
finished=1
python3 "${ROOT}/chaos/key_rotation_report.py" "${out}" "${run_id}"
echo "리포트: ${out}/summary.md"
