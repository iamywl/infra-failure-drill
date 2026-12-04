# 복구 검증용 VM. 검증할 때 만들고 끝나면 지운다.
# 운영 VM과 상태 파일을 분리해 두어, 여기서 destroy를 해도 운영 환경에는 영향이 없다.
# 네트워크, 스토리지 풀, 원본 이미지는 상위 구성(terraform/)이 이미 만들어 둔 것을 이름으로 참조한다.

terraform {
  required_version = ">= 1.6"

  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "~> 0.8.3"
    }
  }
}

provider "libvirt" {
  uri = "qemu:///system"
}

variable "prefix" {
  description = "상위 구성과 같은 접두사"
  type        = string
  default     = "ti"
}

variable "name" {
  description = "VM 이름(접두사 제외)"
  type        = string
  default     = "restore-1"
}

variable "ip" {
  description = "격리 네트워크에서 쓸 고정 IP"
  type        = string
  default     = "192.168.81.10"
}

variable "ssh_public_key_path" {
  description = "ops 계정에 등록할 SSH 공개키"
  type        = string
  default     = "/home/ywlee/.ssh/ti_ed25519.pub"
}

locals {
  hostname = "${var.prefix}-${var.name}"
  mac      = "52:54:00:81:00:10"
}

resource "libvirt_volume" "root" {
  name             = "${local.hostname}-root.qcow2"
  pool             = "${var.prefix}-pool"
  base_volume_name = "${var.prefix}-restore-base.qcow2"
  base_volume_pool = "${var.prefix}-pool"
  # 운영 DB를 20GB로 키운 뒤(9단계) 복원본과 WAL이 들어가도록 늘렸다. 검증 때마다 새로 만들고 지우는 볼륨이다.
  size             = 64 * 1024 * 1024 * 1024
  format           = "qcow2"
}

resource "libvirt_cloudinit_disk" "seed" {
  name = "${local.hostname}-seed.iso"
  pool = "${var.prefix}-pool"

  user_data = templatefile("${path.module}/templates/user-data.tftpl", {
    hostname       = local.hostname
    ssh_public_key = trimspace(file(var.ssh_public_key_path))
  })

  # 게이트웨이와 DNS를 주지 않는다. 이 VM은 호스트 말고는 어디에도 닿을 수 없다.
  network_config = templatefile("${path.module}/templates/network-config.tftpl", {
    mac = local.mac
    ip  = var.ip
  })
}

resource "libvirt_domain" "vm" {
  name      = local.hostname
  vcpu      = 2
  memory    = 4096
  cloudinit = libvirt_cloudinit_disk.seed.id

  cpu {
    mode = "host-passthrough"
  }

  network_interface {
    network_name = "${var.prefix}-restore"
    mac          = local.mac
  }

  disk {
    volume_id = libvirt_volume.root.id
  }

  console {
    type        = "pty"
    target_type = "serial"
    target_port = "0"
  }
}

output "ip" {
  value = var.ip
}
