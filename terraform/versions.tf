terraform {
  required_version = ">= 1.6"

  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "~> 0.8.3"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

# 호스트의 시스템 libvirt 데몬에 연결한다. 사용자가 libvirt 그룹에 속해 있어 sudo가 필요 없다.
provider "libvirt" {
  uri = "qemu:///system"
}
