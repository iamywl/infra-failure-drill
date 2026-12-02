#!/usr/bin/env bash
# 그림 생성에 쓰는 FigCraft CLI를 사용자 홈에 설치한다(시스템 경로는 건드리지 않는다).
# 여러 번 실행해도 결과가 같다. 버전을 올릴 때는 VERSION만 바꾼다.
set -euo pipefail

VERSION="0.19.0"
NAME="figcraft-${VERSION}-linux-x86_64"
BASE_URL="https://github.com/storytold/figcraft/releases/download/v${VERSION}"
DEST="${HOME}/.local/opt"

if [[ -x "${DEST}/${NAME}/bin/figcraft-cli" ]]; then
  echo "이미 설치됨: ${DEST}/${NAME}"
else
  work="$(mktemp -d)"
  trap 'rm -rf "${work}"' EXIT
  curl -sSfL -o "${work}/${NAME}.tar.gz" "${BASE_URL}/${NAME}.tar.gz"
  curl -sSfL -o "${work}/SHA256SUMS.txt" "${BASE_URL}/SHA256SUMS.txt"
  (cd "${work}" && grep " ${NAME}.tar.gz\$" SHA256SUMS.txt | sha256sum -c -)
  mkdir -p "${DEST}"
  tar -xzf "${work}/${NAME}.tar.gz" -C "${DEST}"
  echo "설치: ${DEST}/${NAME}"
fi

ln -sfn "${NAME}" "${DEST}/figcraft"
"${DEST}/figcraft/bin/figcraft-cli" --version
