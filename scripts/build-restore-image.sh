#!/usr/bin/env bash
# 복구 검증용 이미지를 만든다.
# 복구 검증 VM은 격리 네트워크에 있어 인터넷에서 패키지를 받을 수 없으므로,
# PostgreSQL과 WAL-G를 미리 넣은 이미지를 준비해 둔다. 복구를 시작할 때 설치 시간이 들지 않는다.
# 여러 번 실행해도 결과가 같다. 다시 만들려면 FORCE=1을 준다.
set -euo pipefail

CACHE_DIR="${HOME}/.cache/ti"
BASE="${CACHE_DIR}/noble-server-cloudimg-amd64.img"
OUT="${CACHE_DIR}/restore-base.qcow2"
PG_VERSION="16"
WALG_VERSION="v3.0.10"
WALG_ASSET="wal-g-pg-24.04-amd64"
WALG_SHA256="03ead332e08282be8e57dc10762fd2c418ba6a38262f6e3d096252ef45339fd5"

if [[ -f "${OUT}" && "${FORCE:-0}" != "1" ]]; then
  echo "이미 있음: ${OUT}"
  exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

echo "[1/3] WAL-G 내려받기"
curl -sSfL -o "${work}/walg.tar.gz" \
  "https://github.com/wal-g/wal-g/releases/download/${WALG_VERSION}/${WALG_ASSET}.tar.gz"
echo "${WALG_SHA256}  ${work}/walg.tar.gz" | sha256sum -c -
tar -xzf "${work}/walg.tar.gz" -C "${work}"

# 디스크 크기는 여기서 키우지 않는다. VM을 만들 때 Terraform이 크기를 정하고 cloud-init이 파티션을 늘린다.
echo "[2/3] 기본 이미지 복사"
cp "${BASE}" "${work}/image.qcow2"

echo "[3/3] 패키지 설치"
# libguestfs는 호스트 커널 파일을 읽어야 하는데 Ubuntu에서는 root만 읽을 수 있어 sudo로 실행한다.
# 클러스터는 설치하면서 자동으로 만들어지지만, 복구할 때 지우고 백업으로 채운다.
#
# 네트워크: 이 호스트(Ubuntu 24.04)에서는 빌드 환경의 eth0가 꺼진 채로 시작한다.
# 주소를 받아오는 단계가 돌지 않기 때문이다. 그래서 설치 스크립트 안에서 장치를 직접 켜고,
# libguestfs 내장 네트워크의 주소(게이트웨이 169.254.2.2, DNS 169.254.2.3)를 손으로 지정한다.
# (docs/troubleshooting/003-restore-image-build-no-network.md)
cat > "${work}/install.sh" <<SCRIPT
#!/bin/sh
set -e
export DEBIAN_FRONTEND=noninteractive
ip link set eth0 up
ip addr add 169.254.2.10/16 dev eth0
ip route add default via 169.254.2.2
rm -f /etc/resolv.conf
echo "nameserver 169.254.2.3" > /etc/resolv.conf
apt-get -q -y update
apt-get -q -y install postgresql-${PG_VERSION} postgresql-contrib-${PG_VERSION} python3-psycopg2 acl jq
systemctl disable postgresql
apt-get clean
# 클라우드 이미지의 원래 상태(부팅 후 systemd-resolved가 채우는 링크)로 되돌린다.
ln -sf ../run/systemd/resolve/stub-resolv.conf /etc/resolv.conf
SCRIPT

sudo virt-customize -a "${work}/image.qcow2" \
  --run "${work}/install.sh" \
  --upload "${work}/${WALG_ASSET}:/usr/local/bin/wal-g" \
  --chmod 0755:/usr/local/bin/wal-g \
  --quiet
sudo chown "$(id -u):$(id -g)" "${work}/image.qcow2"

mv "${work}/image.qcow2" "${OUT}"
echo "완료: ${OUT} ($(du -h "${OUT}" | cut -f1))"
