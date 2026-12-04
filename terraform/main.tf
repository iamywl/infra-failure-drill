locals {
  gateway = cidrhost(var.svc_cidr, 1)
  prefix  = split("/", var.svc_cidr)[1]

  # VM마다 IP와 MAC을 계산해 둔다. MAC을 고정해야 cloud-init이 NIC를 정확히 찾아 고정 IP를 건다.
  vms = {
    for name, vm in var.vms : name => merge(vm, {
      hostname = "${var.prefix}-${name}"
      ip       = cidrhost(var.svc_cidr, vm.host_octet)
      mac      = format("52:54:00:80:00:%02x", vm.host_octet)
    })
  }
}

# ---------------------------------------------------------------------------
# 스토리지 풀과 기본 이미지
# ---------------------------------------------------------------------------
resource "libvirt_pool" "this" {
  name = "${var.prefix}-pool"
  type = "dir"

  target {
    path = var.pool_path
  }
}

# 모든 VM이 공유하는 읽기 전용 원본. VM 디스크는 이 이미지를 backing file로 쓰는 얇은 복제본이다.
resource "libvirt_volume" "base" {
  name   = "${var.prefix}-base-noble.qcow2"
  pool   = libvirt_pool.this.name
  source = var.base_image_path
  format = "qcow2"
}

# 복구 검증 VM의 원본. 검증 때마다 terraform/restore가 이 이미지의 얇은 복제본으로 VM을 만든다.
resource "libvirt_volume" "restore_base" {
  name   = "${var.prefix}-restore-base.qcow2"
  pool   = libvirt_pool.this.name
  source = var.restore_base_image_path
  format = "qcow2"
}

# ---------------------------------------------------------------------------
# 네트워크
# ---------------------------------------------------------------------------
resource "libvirt_network" "svc" {
  name      = "${var.prefix}-svc"
  mode      = "nat"
  domain    = "${var.prefix}.lab"
  addresses = [var.svc_cidr]
  autostart = true

  dhcp {
    enabled = false
  }

  dns {
    enabled    = true
    local_only = true
  }
}

# 복구 검증 전용. mode가 none이면 호스트 밖으로 라우팅되지 않아,
# 복원한 DB가 운영 대역이나 인터넷으로 접속을 시도해도 나갈 수 없다.
resource "libvirt_network" "restore" {
  name      = "${var.prefix}-restore"
  mode      = "none"
  domain    = "restore.${var.prefix}.lab"
  addresses = [var.restore_cidr]
  autostart = true

  dhcp {
    enabled = true
  }
}

# ---------------------------------------------------------------------------
# VM
# ---------------------------------------------------------------------------
resource "libvirt_volume" "root" {
  for_each = local.vms

  name           = "${each.value.hostname}-root.qcow2"
  pool           = libvirt_pool.this.name
  base_volume_id = libvirt_volume.base.id
  size           = each.value.disk_gb * 1024 * 1024 * 1024
  format         = "qcow2"
}

# 데이터 디스크를 OS 디스크와 분리한다. 디스크 손상 장애를 주입할 때 OS는 살려 두고 데이터만 망가뜨릴 수 있다.
resource "libvirt_volume" "data" {
  for_each = { for name, vm in local.vms : name => vm if vm.data_disk_gb > 0 }

  name   = "${each.value.hostname}-data.qcow2"
  pool   = libvirt_pool.this.name
  size   = each.value.data_disk_gb * 1024 * 1024 * 1024
  format = "qcow2"
}

# Ceph OSD용 빈 디스크. 디스크 하나가 OSD 하나가 되므로, 3개를 붙이면 한 VM 안에서도 3중 복제가 된다.
resource "libvirt_volume" "osd" {
  for_each = merge([
    for name, vm in local.vms : {
      for i in range(vm.osd_disk_count) : "${name}-${i}" => { hostname = vm.hostname, index = i, size_gb = vm.osd_disk_gb }
    }
  ]...)

  name   = "${each.value.hostname}-osd-${each.value.index}.qcow2"
  pool   = libvirt_pool.this.name
  size   = each.value.size_gb * 1024 * 1024 * 1024
  format = "qcow2"
}

# 용량을 늘리려고 덧붙인 OSD 디스크. 이름이 기존 OSD와 겹치지 않게 x를 붙인다.
resource "libvirt_volume" "osd_extra" {
  for_each = merge([
    for name, vm in local.vms : {
      for i in range(vm.osd_extra_disk_count) : "${name}-x${i}" => { hostname = vm.hostname, index = i, size_gb = vm.osd_extra_disk_gb }
    }
  ]...)

  name   = "${each.value.hostname}-osd-x${each.value.index}.qcow2"
  pool   = libvirt_pool.this.name
  size   = each.value.size_gb * 1024 * 1024 * 1024
  format = "qcow2"
}

resource "libvirt_cloudinit_disk" "seed" {
  for_each = local.vms

  name = "${each.value.hostname}-seed.iso"
  pool = libvirt_pool.this.name

  user_data = templatefile("${path.module}/templates/user-data.tftpl", {
    hostname       = each.value.hostname
    domain         = libvirt_network.svc.domain
    ssh_public_key = trimspace(file(var.ssh_public_key_path))
    apt_mirror     = var.apt_mirror
  })

  network_config = templatefile("${path.module}/templates/network-config.tftpl", {
    mac     = each.value.mac
    ip      = each.value.ip
    prefix  = local.prefix
    gateway = local.gateway
  })
}

resource "libvirt_domain" "vm" {
  for_each = local.vms

  name      = each.value.hostname
  vcpu      = each.value.vcpu
  memory    = each.value.memory_mb
  autostart = true
  cloudinit = libvirt_cloudinit_disk.seed[each.key].id

  # 호스트 CPU 기능을 그대로 노출한다. 호스트가 1대라 마이그레이션 호환성을 고려할 필요가 없다.
  cpu {
    mode = "host-passthrough"
  }

  network_interface {
    network_id = libvirt_network.svc.id
    mac        = each.value.mac
  }

  disk {
    volume_id = libvirt_volume.root[each.key].id
  }

  dynamic "disk" {
    for_each = each.value.data_disk_gb > 0 ? [1] : []
    content {
      volume_id = libvirt_volume.data[each.key].id
    }
  }

  dynamic "disk" {
    for_each = range(each.value.osd_disk_count)
    content {
      volume_id = libvirt_volume.osd["${each.key}-${disk.value}"].id
    }
  }

  dynamic "disk" {
    for_each = range(each.value.osd_extra_disk_count)
    content {
      volume_id = libvirt_volume.osd_extra["${each.key}-x${disk.value}"].id
    }
  }

  # 쓰고 지우기를 되풀이하는 VM(DB, 백업 저장소)만 디스크 discard를 켠다(9단계, templates/disk-discard.xsl).
  dynamic "xml" {
    for_each = contains(var.discard_vms, each.key) ? [1] : []
    content {
      xslt = file("${path.module}/templates/disk-discard.xsl")
    }
  }

  # 그래픽 카드 없이 시리얼 콘솔만 둔다. `virsh console <이름>`으로 접속한다.
  console {
    type        = "pty"
    target_type = "serial"
    target_port = "0"
  }
}

# ---------------------------------------------------------------------------
# Ansible 인벤토리 생성: Terraform이 만든 VM 정보를 사람이 옮겨 적지 않도록 한다.
# ---------------------------------------------------------------------------
resource "local_file" "inventory" {
  filename        = "${path.module}/../ansible/inventory/hosts.yml"
  file_permission = "0644"

  content = templatefile("${path.module}/templates/inventory.tftpl", {
    vms         = local.vms
    groups      = distinct([for vm in local.vms : vm.group])
    private_key = var.ssh_private_key_path
  })
}
