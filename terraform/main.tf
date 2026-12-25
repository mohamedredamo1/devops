terraform {
  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "0.8.3"
    }
  }
}

variable "libvirt_uri" { default = "qemu:///system" }
variable "vm_name" { default = "hw-nginx" }
variable "ssh_public_key_file" { default = "~/.ssh/id_ed25519.pub" }
# name of an image already in the "default" pool; set to "" to download one
variable "base_volume_name" { default = "" }

provider "libvirt" {
  uri = var.libvirt_uri
}

resource "libvirt_volume" "base" {
  count  = var.base_volume_name == "" ? 1 : 0
  name   = "${var.vm_name}-base.qcow2"
  pool   = "default"
  source = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
  format = "qcow2"
}

resource "libvirt_volume" "disk" {
  name             = "${var.vm_name}.qcow2"
  pool             = "default"
  base_volume_id   = var.base_volume_name == "" ? libvirt_volume.base[0].id : null
  base_volume_name = var.base_volume_name == "" ? null : var.base_volume_name
  base_volume_pool = var.base_volume_name == "" ? null : "default"
  size             = 10 * 1024 * 1024 * 1024
}

resource "libvirt_cloudinit_disk" "init" {
  name      = "${var.vm_name}-init.iso"
  pool      = "default"
  user_data = <<-EOT
    #cloud-config
    hostname: ${var.vm_name}
    users:
      - name: ubuntu
        sudo: ALL=(ALL) NOPASSWD:ALL
        shell: /bin/bash
        ssh_authorized_keys:
          - ${jsonencode(trimspace(file(pathexpand(var.ssh_public_key_file))))}
  EOT
}

resource "libvirt_domain" "vm" {
  name      = var.vm_name
  memory    = 1024
  vcpu      = 1
  cloudinit = libvirt_cloudinit_disk.init.id

  disk {
    volume_id = libvirt_volume.disk.id
  }

  network_interface {
    network_name   = "default"
    wait_for_lease = true
  }

  console {
    type        = "pty"
    target_port = "0"
  }
}

output "ip" {
  value = libvirt_domain.vm.network_interface[0].addresses[0]
}
