#!/usr/bin/env bash
# 호스트에서 매일 돌릴 사용자 systemd 타이머 두 개를 설치한다: 복구 검증(04:30 KST), 드리프트 점검(05:30 KST).
# 호스트 설정을 바꾸는 일이므로 `make`의 다른 목표에 묶지 않았다. 사람이 직접 실행한다.
#
#   scripts/install-restore-verify-timer.sh            # 설치하고 타이머를 켠다
#   scripts/install-restore-verify-timer.sh --remove   # 타이머를 끄고 유닛을 지운다
#
# 로그아웃한 동안에도 타이머가 돌려면 linger가 켜져 있어야 한다. 이 스크립트는 켜지 않고 안내만 한다.
#   sudo loginctl enable-linger "$USER"
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UNIT_DIR="${HOME}/.config/systemd/user"
NAMES=(ti-restore-verify ti-drift-check)

if [[ "${1:-}" == "--remove" ]]; then
  for name in "${NAMES[@]}"; do
    systemctl --user disable --now "${name}.timer" 2>/dev/null || true
    rm -f "${UNIT_DIR}/${name}.service" "${UNIT_DIR}/${name}.timer"
  done
  systemctl --user daemon-reload
  echo "제거함"
  exit 0
fi

mkdir -p "${UNIT_DIR}"
for name in "${NAMES[@]}"; do
  sed "s|@ROOT@|${ROOT}|g" "${ROOT}/backup/systemd/${name}.service" > "${UNIT_DIR}/${name}.service"
  cp "${ROOT}/backup/systemd/${name}.timer" "${UNIT_DIR}/${name}.timer"
done
systemctl --user daemon-reload
for name in "${NAMES[@]}"; do
  systemctl --user enable --now "${name}.timer"
done
systemctl --user list-timers 'ti-*' --no-pager

if [[ "$(loginctl show-user "${USER}" -p Linger --value)" != "yes" ]]; then
  echo
  echo "주의: linger가 꺼져 있다. 로그아웃하면 사용자 타이머가 멈춘다."
  echo "      켜려면: sudo loginctl enable-linger ${USER}"
fi
