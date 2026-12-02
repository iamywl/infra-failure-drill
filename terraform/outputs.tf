output "vms" {
  description = "VM별 IP와 사양"
  value = {
    for name, vm in local.vms : vm.hostname => {
      ip     = vm.ip
      group  = vm.group
      vcpu   = vm.vcpu
      memory = "${vm.memory_mb}MB"
    }
  }
}

output "ssh_example" {
  description = "접속 예시"
  value       = "ssh -i ${var.ssh_private_key_path} ops@${local.vms["web-1"].ip}"
}
