#!/usr/bin/env bash
# 호스트에서 한 번만 실행하는 사전 준비. 여러 번 실행해도 결과가 같다.
#   1) Ubuntu 24.04 클라우드 이미지를 내려받고 SHA256을 검증한다.
#   2) VM 접속용 SSH 키를 만든다.
#   3) AppArmor에 이 프로젝트의 스토리지 풀 경로를 허용한다.
#   0) Terraform의 libvirt provider가 도메인 XML을 고칠 때(XSLT, 디스크 discard) 쓰는 xsltproc를 설치한다.
set -euo pipefail

# 없으면 provider가 옛 도메인을 지운 뒤 새 도메인을 만들지 못해 VM이 사라진 채 남는다(트러블슈팅 017).
if ! command -v xsltproc >/dev/null; then
  echo "[0/3] xsltproc 설치"
  sudo apt-get install -y -q xsltproc
fi

CACHE_DIR="${HOME}/.cache/ti"
IMAGE="noble-server-cloudimg-amd64.img"
IMAGE_URL="https://cloud-images.ubuntu.com/noble/current"
SSH_KEY="${HOME}/.ssh/ti_ed25519"
POOL_PATH="/var/lib/libvirt/images/ti"
AA_LOCAL="/etc/apparmor.d/local/abstractions/libvirt-qemu"
AA_RULE="  ${POOL_PATH}/** rwk,"

echo "[1/3] 클라우드 이미지"
mkdir -p "${CACHE_DIR}"
# 받은 파일은 임시 이름으로 두고, 검증을 통과한 뒤에만 제자리에 놓는다. 검증에 실패하거나 내려받기가 끊겨도
# 다음 실행이 반쯤 받은 파일을 "이미 있음"으로 넘기지 않는다. 검증한 해시는 옆 파일에 적어 두고 실행할 때마다 대조한다.
# (current 경로의 이미지는 주기적으로 갱신되므로, 예전에 받은 파일을 최신 SHA256SUMS와 다시 비교할 수는 없다.)
# 검증은 전송 중 손상을 걸러낼 뿐이다. SHA256SUMS를 같은 서버에서 받고 서명(GPG)은 확인하지 않는다.
SUM_FILE="${CACHE_DIR}/${IMAGE}.sha256"
if [[ ! -f "${CACHE_DIR}/${IMAGE}" ]]; then
  rm -f "${CACHE_DIR}/${IMAGE}.part" "${SUM_FILE}"
  curl -sSfL -o "${CACHE_DIR}/${IMAGE}.part" "${IMAGE_URL}/${IMAGE}"
  want="$(curl -sSfL "${IMAGE_URL}/SHA256SUMS" | awk -v f="${IMAGE}" '$2 == f || $2 == "*" f { print $1 }')"
  got="$(sha256sum "${CACHE_DIR}/${IMAGE}.part" | cut -d' ' -f1)"
  if [[ -z "${want}" || "${want}" != "${got}" ]]; then
    rm -f "${CACHE_DIR}/${IMAGE}.part"
    echo "  체크섬 불일치: 받은 파일을 지웠다(기대 ${want:-없음}, 실제 ${got})" >&2
    exit 1
  fi
  mv "${CACHE_DIR}/${IMAGE}.part" "${CACHE_DIR}/${IMAGE}"
  echo "${got}" > "${SUM_FILE}"
  echo "  내려받아 검증함: ${got}"
elif [[ -f "${SUM_FILE}" ]]; then
  [[ "$(sha256sum "${CACHE_DIR}/${IMAGE}" | cut -d' ' -f1)" == "$(cat "${SUM_FILE}")" ]] \
    || { echo "  캐시된 이미지가 검증 당시의 해시와 다르다: ${CACHE_DIR}/${IMAGE}" >&2; exit 1; }
  echo "  이미 있음(검증 당시의 해시와 일치): ${CACHE_DIR}/${IMAGE}"
else
  # 해시 기록이 생기기 전에 받은 파일이다. 지금의 SHA256SUMS와 같으면 기록을 남기고, 다르면 검증할 방법이 없다고 알린다.
  want="$(curl -sSfL --max-time 20 "${IMAGE_URL}/SHA256SUMS" | awk -v f="${IMAGE}" '$2 == f || $2 == "*" f { print $1 }' || true)"
  got="$(sha256sum "${CACHE_DIR}/${IMAGE}" | cut -d' ' -f1)"
  if [[ -n "${want}" && "${want}" == "${got}" ]]; then
    echo "${got}" > "${SUM_FILE}"
    echo "  이미 있음(현재 SHA256SUMS와 일치, 해시 기록함): ${CACHE_DIR}/${IMAGE}"
  else
    echo "  경고: 캐시된 이미지를 검증할 수 없다(해시 기록이 없고 현재 SHA256SUMS와 다르다). 지우고 다시 실행하면 새로 받아 검증한다." >&2
  fi
fi

echo "[2/3] SSH 키"
if [[ ! -f "${SSH_KEY}" ]]; then
  ssh-keygen -t ed25519 -N "" -C "ti-lab" -f "${SSH_KEY}" -q
  echo "  생성: ${SSH_KEY}"
else
  echo "  이미 있음: ${SSH_KEY}"
fi

# Terraform libvirt provider는 디스크를 <disk type='volume'>(풀/볼륨 이름 참조)으로 정의한다.
# virt-aa-helper는 이 형식에서 실제 파일 경로를 풀어내지 못해 VM별 프로필에 디스크가 빠지고,
# QEMU가 backing file을 열 때 Permission denied로 죽는다.
# AppArmor를 끄는 대신 이 프로젝트의 풀 디렉터리만 허용한다.
# 자세한 내용: docs/troubleshooting/001-apparmor-volume-disk.md
echo "[3/3] AppArmor 규칙"
if sudo grep -qsF "${AA_RULE}" "${AA_LOCAL}"; then
  echo "  이미 있음: ${AA_LOCAL}"
else
  sudo mkdir -p "$(dirname "${AA_LOCAL}")"
  echo "${AA_RULE}" | sudo tee -a "${AA_LOCAL}" >/dev/null
  # 이미 올라가 있는 libvirt 프로필들은 VM을 시작할 때 다시 생성·적재되므로 재시작이 필요 없다.
  echo "  추가: ${AA_LOCAL}"
fi

echo "완료"
