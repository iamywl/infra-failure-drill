#!/usr/bin/env bash
# 운영 WAL-G 암호화 키 교체(PostgreSQL 백업과 WAL을 저장소에 올리기 전에 암호화하는 키).
#
#   scripts/rotate-walg-key.sh                       # 정식 절차: 교체하고 바로 전체 백업
#   scripts/rotate-walg-key.sh --skip-full-backup    # 실험용(시나리오 C 1차): 전체 백업을 건너뛴다
#
# 절차
#   1) 지금 키를 ansible/.secrets/walg_encryption_key.v<N>으로 복사해 보관한다(N은 1부터 비어 있는 번호).
#      복사본이 원본과 같은지 확인한 뒤에만 다음으로 간다.
#   2) 새 키(영문·숫자 32자)를 만들어 ansible/.secrets/walg_encryption_key에 쓴다. 옛 키와 다른지 확인한다.
#   3) DB 서버에 반영한다(ansible-playbook site.yml --limit db). WAL-G는 실행될 때마다 /etc/wal-g/env를 읽으므로
#      PostgreSQL을 다시 시작하지 않아도 다음 WAL부터 새 키로 올라간다. 같은 실행에서 보관된 옛 키들이
#      /etc/wal-g/keyring으로 간다. 복구 때 옛 키로 암호화된 WAL·타임라인 이력 파일을 읽는 데 쓴다(트러블슈팅 013).
#   4) DB 서버의 키가 새 키와 같은지(해시 비교), WAL 하나가 새 키로 올라가는지 확인한다.
#   5) 바로 전체 백업을 받는다. 이유(시나리오 C에서 확인): 교체 직후의 변경분 백업은 옛 키로 암호화된 전체 백업
#      위에 쌓여 어느 한 키로도 복원되지 않았다. 새 키로 내려받을 수 있는 첫 백업이 이 전체 백업이다.
#   6) (손으로) make restore-verify로 운영 구성 그대로 복원되는지 확인한다. 새 키로 백업이 된다고 복원이 되는 것은
#      아니었다(트러블슈팅 013).
#
# 옛 키로 암호화된 백업과 WAL은 옛 키로만 읽힌다. 보관 기간(전체 백업 7개, 매일 1개라 약 7일)이 지나
# 저장소에서 지워질 때까지 .v<N> 파일을 지우지 않는다. ansible/.secrets/는 레포에 올리지 않는다(gitignore).
#
# 무엇을 바꾸는가: ansible/.secrets/의 키 파일, 운영 DB 서버의 /etc/wal-g/env. 운영 DB를 멈추지 않는다.
set -euo pipefail

skip_full=0
case "${1:-}" in
  "") ;;
  --skip-full-backup) skip_full=1 ;;
  *) echo "사용법: $0 [--skip-full-backup]" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SECRETS="${ROOT}/ansible/.secrets"
KEY="${SECRETS}/walg_encryption_key"
# Ansible 실행 기록. ansible/.ansible/은 레포에 올리지 않는다(gitignore).
LOG="${ROOT}/ansible/.ansible/rotate-walg-key.log"
# 9단계부터 DB는 두 대다. 지금의 주 서버를 찾는다(scripts/lib/pg-primary.sh).
# shellcheck source=scripts/lib/pg-primary.sh disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/lib/pg-primary.sh"
DB_IP="$(pg_primary_ip)"
SSH=(ssh -i "${HOME}/.ssh/ti_ed25519" -o "UserKnownHostsFile=${HOME}/.ssh/ti_known_hosts"
  -o ConnectTimeout=5 -o BatchMode=yes -o LogLevel=ERROR "ops@${DB_IP}")
# shellcheck disable=SC2029
db() { "${SSH[@]}" "$@"; }
psql_q() { db "sudo -u postgres psql -X -q -At -c \"$1\""; }
# 키 값은 화면에도 결과에도 남기지 않는다. 비교와 기록에는 해시 앞 12자만 쓴다.
fp() { sha256sum | cut -c1-12; }

[[ -s "${KEY}" ]] || { echo "지금 키 파일이 없다: ${KEY}" >&2; exit 1; }

echo "[1/5] 지금 키 보관"
n=1
while [[ -e "${KEY}.v${n}" ]]; do n=$((n + 1)); done
old_copy="${KEY}.v${n}"
cp -p "${KEY}" "${old_copy}"
chmod 0600 "${old_copy}"
cmp -s "${KEY}" "${old_copy}" || { echo "보관본이 원본과 다르다. 멈춘다: ${old_copy}" >&2; exit 1; }
old_fp="$(tr -d '\n' < "${KEY}" | fp)"
echo "  옛 키 → ${old_copy} (지문 ${old_fp})"

echo "[2/5] 새 키 생성"
tmp="$(mktemp "${SECRETS}/.walg_key.XXXXXX")"
chmod 0600 "${tmp}"
# 기존 키와 같은 형식(Ansible password 조회가 만드는 영문·숫자 32자와 줄바꿈 하나).
# head가 먼저 끝나 tr이 SIGPIPE를 받는 것은 정상이라 파이프 종료 코드를 보지 않는다.
(set +o pipefail; LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 32 > "${tmp}")
[[ "$(wc -c < "${tmp}")" -eq 32 ]] || { rm -f "${tmp}"; echo "새 키 길이가 32자가 아니다" >&2; exit 1; }
new_fp="$(fp < "${tmp}")"
[[ "${new_fp}" != "${old_fp}" ]] || { rm -f "${tmp}"; echo "새 키가 옛 키와 같다" >&2; exit 1; }
echo >> "${tmp}"
mv "${tmp}" "${KEY}"
echo "  새 키 지문 ${new_fp}"

echo "[3/5] DB 서버에 반영 (site.yml --limit db)"
mkdir -p "$(dirname "${LOG}")"
t_apply_start="$(date +%s.%N)"
if ! (cd "${ROOT}/ansible" && ansible-playbook site.yml --limit db > "${LOG}" 2>&1); then
  echo "반영에 실패했다. 로그: ${LOG}" >&2
  echo "되돌리려면: cp -p ${old_copy} ${KEY} && (cd ansible && ansible-playbook site.yml --limit db)" >&2
  exit 1
fi
t_apply_end="$(date +%s.%N)"

echo "[4/5] 반영 확인"
remote_fp="$(db 'sudo sed -n "s/^WALG_LIBSODIUM_KEY=//p" /etc/wal-g/env' | tr -d '\n' | fp)"
[[ "${remote_fp}" == "${new_fp}" ]] || { echo "DB 서버의 키(${remote_fp})가 새 키(${new_fp})와 다르다" >&2; exit 1; }
failed_before="$(psql_q "SELECT failed_count FROM pg_stat_archiver")"
seg="$(psql_q "SELECT pg_walfile_name(pg_switch_wal())")"
ok=0
for _ in $(seq 1 45); do
  [[ "$(psql_q "SELECT last_archived_wal >= '${seg}' FROM pg_stat_archiver")" == "t" ]] && { ok=1; break; }
  sleep 2
done
failed_after="$(psql_q "SELECT failed_count FROM pg_stat_archiver")"
[[ "${ok}" -eq 1 && "${failed_after}" == "${failed_before}" ]] \
  || { echo "새 키로 WAL을 올리지 못했다(세그먼트 ${seg}, 실패 횟수 ${failed_before} → ${failed_after})" >&2; exit 1; }
echo "  DB 서버 키 지문 ${remote_fp}, WAL ${seg} 새 키로 보관 완료(보관 실패 증가 없음)"

full_backup=""
if [[ "${skip_full}" -eq 1 ]]; then
  echo "[5/5] 전체 백업 건너뜀(--skip-full-backup). 다음 전체 백업 전까지는 새 키만으로 복원할 수 있는 백업이 없다."
else
  echo "[5/5] 전체 백업(새 키)"
  db 'sudo systemctl start ti-pg-backup@full'
  rc="$(db 'jq -r .exit_code /var/lib/ti-backup/pg-backup-full.json')"
  full_backup="$(db 'jq -r .latest_backup /var/lib/ti-backup/pg-backup-full.json')"
  [[ "${rc}" == "0" ]] || { echo "전체 백업이 실패했다(종료 코드 ${rc})" >&2; exit 1; }
  echo "  전체 백업 ${full_backup}"
fi

# 부르는 쪽(시나리오 스크립트)이 읽을 수 있게 마지막 줄에 요약을 JSON으로 낸다.
printf '{"old_key_file":"%s","old_fingerprint":"%s","new_fingerprint":"%s","apply_started":%s,"apply_finished":%s,"wal_segment_after":"%s","full_backup":"%s"}\n' \
  "${old_copy#"${ROOT}/"}" "${old_fp}" "${new_fp}" "${t_apply_start}" "${t_apply_end}" "${seg}" "${full_backup}"
echo "완료. 옛 키로 암호화된 백업은 저장소에서 지워질 때까지 ${old_copy#"${ROOT}/"}로만 복원된다." >&2
echo "다음: make restore-verify 로 지금 구성 그대로 복원되는지 확인한다." >&2
