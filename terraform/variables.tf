variable "prefix" {
  description = "모든 libvirt 리소스 이름 앞에 붙는 접두사. 기존 환경과 이름이 겹치지 않게 한다."
  type        = string
  default     = "ti"
}

variable "pool_path" {
  description = "VM 디스크를 저장할 호스트 디렉터리"
  type        = string
  default     = "/var/lib/libvirt/images/ti"
}

variable "base_image_path" {
  description = "미리 내려받아 체크섬을 검증한 Ubuntu 24.04 클라우드 이미지 경로"
  type        = string
  default     = "/home/ywlee/.cache/ti/noble-server-cloudimg-amd64.img"
}

variable "restore_base_image_path" {
  description = "scripts/build-restore-image.sh가 만든 복구 검증용 이미지(PostgreSQL과 WAL-G 포함)"
  type        = string
  default     = "/home/ywlee/.cache/ti/restore-base.qcow2"
}

variable "ssh_public_key_path" {
  description = "VM의 ops 계정에 등록할 SSH 공개키"
  type        = string
  default     = "/home/ywlee/.ssh/ti_ed25519.pub"
}

variable "ssh_private_key_path" {
  description = "Ansible 인벤토리에 기록할 SSH 개인키 경로(키 내용은 읽지 않는다)"
  type        = string
  default     = "/home/ywlee/.ssh/ti_ed25519"
}

variable "svc_cidr" {
  description = "서비스 네트워크 대역(NAT)"
  type        = string
  default     = "192.168.80.0/24"
}

variable "restore_cidr" {
  description = "복구 검증 네트워크 대역(격리, 외부 통신 불가)"
  type        = string
  default     = "192.168.81.0/24"
}

variable "vms" {
  description = "생성할 VM 목록. host_octet은 서비스 대역의 마지막 자리, data_disk_gb가 0이면 데이터 디스크를 만들지 않는다. osd_disk_count는 Ceph OSD용으로 붙일 빈 디스크 개수다."
  type = map(object({
    group          = string
    host_octet     = number
    vcpu           = number
    memory_mb      = number
    disk_gb        = number
    data_disk_gb   = optional(number, 0)
    osd_disk_count = optional(number, 0)
    osd_disk_gb    = optional(number, 0)
    # 나중에 덧붙인 OSD 디스크. 기존 OSD의 크기를 바꾸면 Terraform이 볼륨을 다시 만들어 백업이 지워지므로,
    # 용량은 이 디스크를 더하는 방식으로만 늘린다(9단계, 2026-12-04).
    osd_extra_disk_count = optional(number, 0)
    osd_extra_disk_gb    = optional(number, 0)
  }))
  default = {
    "web-1"    = { group = "web", host_octet = 11, vcpu = 1, memory_mb = 1536, disk_gb = 10 }
    "web-2"    = { group = "web", host_octet = 12, vcpu = 1, memory_mb = 1536, disk_gb = 10 }
    "db-1"     = { group = "db", host_octet = 21, vcpu = 2, memory_mb = 4096, disk_gb = 10, data_disk_gb = 60 }
    "db-2"     = { group = "db", host_octet = 22, vcpu = 2, memory_mb = 4096, disk_gb = 10, data_disk_gb = 60 }
    "backup-1" = { group = "backup", host_octet = 31, vcpu = 2, memory_mb = 6144, disk_gb = 20, osd_disk_count = 3, osd_disk_gb = 15, osd_extra_disk_count = 3, osd_extra_disk_gb = 40 }
    "obs-1"    = { group = "obs", host_octet = 41, vcpu = 2, memory_mb = 8192, disk_gb = 40 }
    "lb-1"     = { group = "lb", host_octet = 51, vcpu = 1, memory_mb = 1024, disk_gb = 10 }
  }
}

variable "apt_mirror" {
  description = "첫 부팅(cloud-init) 때 쓰는 패키지 저장소. Ansible의 apt_mirror와 같은 값으로 둔다(트러블슈팅 008)"
  type        = string
  default     = "http://kr.archive.ubuntu.com/ubuntu"
}

variable "discard_vms" {
  description = "디스크에 discard(unmap)를 켤 VM. 게스트가 지운 공간을 호스트에 돌려준다(9단계)"
  type        = list(string)
  default     = ["db-1", "db-2", "backup-1"]
}
